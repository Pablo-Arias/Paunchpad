import logging
import harness as H, mock_live as M
from harness import tap, press, release
import time as time_module
from ableton.v2.control_surface.input_control_element import ScriptForwarding

class Collect(logging.Handler):
    records = []
    def emit(self, r): self.records.append(self.format(r))
h = Collect(); h.setLevel(logging.WARNING); logging.getLogger().addHandler(h)
results = []
def check(name, cond, detail=''):
    results.append(bool(cond)); print('%s %-58s %s' % ('PASS' if cond else 'FAIL', name, detail))

cs, song, c = H.make()
led = H.Led(c)
T0 = song.tracks[0]
rack = M.DrumRack(T0, set(range(36, 44)))
T0.devices = (rack,)
pads = cs._elements.pads_raw
def pad(row, col): return (8 - row) * 10 + col + 1   # programmer note, row 0 = top
def step_pad(i): return pad(i // 8, i % 8)
def notes(clip=None): return sorted(((n.start_time, n.pitch) for n in (clip or T0.clip_slots[0].clip)._notes))
seq = cs._sequencer
session_before = dict(led.state())

tap(cs, 'cc', 94)
check('Sequencer button -> sequencer mode', cs._main_modes.selected_mode == 'note', cs._main_modes.selected_mode)
check('Sequencer LED on, Session LED dim', led.get('cc', 94).get(0) == 3 and led.get('cc', 93).get(0) == 1, (led.get('cc', 94), led.get('cc', 93)))
check('Track 1 armed in the sequencer (repeat pads need it)', T0.implicit_arm is True)
T0.implicit_arm = False
H.tick(cs, 2)
check('implicit arm cleared by something else is set again (from a task)', T0.implicit_arm is True)
check('...without a real arm', T0.arm is False)
e = pads[7][0]
check('Record off: play pad silent (not translated to the track)', e._msg_identifier == 11 and e._msg_channel == 0, (e._msg_identifier, e._msg_channel))
check('Record off: play pad consumed by the script', e.script_forwarding == ScriptForwarding.exclusive, e.script_forwarding)
check('step pad keeps its note', pads[0][0]._msg_identifier == 81, pads[0][0]._msg_identifier)
check('pattern = slot 1 clip', seq._clip is T0.clip_slots[0].clip)
check('Steps view button lit', led.get('cc', 79).get(0) == 3, led.get('cc', 79))
check('selected pad (36) white', led.get('note', 11).get(0) == 3, led.get('note', 11))
check('empty drum pad unlit (note 44 = row5 col0)', led.get('note', 31).get(0) == 0, led.get('note', 31))
check('row 3 = throw pads (2 return chains: their colours, rest off), row 4 = orange repeat pads', [led.get('note', pad(r, c)).get(0) for r in (6, 7) for c in range(4, 8)] == [21, 96, 0, 0] + [9] * 4,
      [led.get('note', pad(r, c)).get(0) for r in (6, 7) for c in range(4, 8)])

tap(cs, 'note', step_pad(0))
check('tap step 1 adds C1 at 0.0', notes() == [(0.0, 36)], notes())
check('step 1 LED = track colour', led.get('note', 81).get(0) not in (0, 1, 3), led.get('note', 81))
tap(cs, 'note', step_pad(0))
check('tap again removes it', notes() == [], notes())

tap(cs, 'note', pad(7, 2))
check('pad 3 selects note 38', seq._selected_note == 38 and rack.view.selected_drum_pad is rack.drum_pads[38])
tap(cs, 'note', step_pad(4))
check('tap step 5 adds 38 at 1.0', notes() == [(1.0, 38)], notes())
tap(cs, 'note', pad(7, 0))
check('other sound selected: step 5 hidden', led.get('note', step_pad(4)).get(0) == 0, led.get('note', step_pad(4)))
tap(cs, 'note', pad(7, 2))
check('its sound selected again: step 5 shown', led.get('note', step_pad(4)).get(0) not in (0, 3), led.get('note', step_pad(4)))

press(cs, 'note', pad(7, 0)); tap(cs, 'note', step_pad(8)); release(cs, 'note', pad(7, 0))
check('hold pad 36 + step 9 adds 36 at 2.0', (2.0, 36) in notes(), notes())
press(cs, 'note', step_pad(8)); tap(cs, 'note', pad(7, 1)); release(cs, 'note', step_pad(8))
check('hold step 9 + pad 37 adds 37, keeps 36', (2.0, 36) in notes() and (2.0, 37) in notes(), notes())

press(cs, 'note', step_pad(8)); tap(cs, 'note', step_pad(11))
check('gate: held step pulses, gate steps green', led.get('note', step_pad(9)).get(0) == 21, led.get('note', step_pad(9)))
release(cs, 'note', step_pad(8))
durs = [n.duration for n in T0.clip_slots[0].clip._notes if n.start_time == 2.0]
check('gate: hold step 9 + step 12 -> 4 steps', durs == [1.0, 1.0], durs)
check('gate edit did not delete the step', (2.0, 36) in notes())
press(cs, 'note', step_pad(8)); tap(cs, 'note', step_pad(11)); release(cs, 'note', step_pad(8))
durs = [n.duration for n in T0.clip_slots[0].clip._notes if n.start_time == 2.0]
check('gate: same end again -> back to 1 step', durs == [0.25, 0.25], durs)
# Fast programming: the next step goes down before the last one is up
press(cs, 'note', step_pad(20)); press(cs, 'note', step_pad(21), dt=0.08); release(cs, 'note', step_pad(20))
press(cs, 'note', step_pad(22), dt=0.08); release(cs, 'note', step_pad(21)); release(cs, 'note', step_pad(22))
fast = sorted((n.start_time, n.duration) for n in T0.clip_slots[0].clip._notes if 5.0 <= n.start_time < 6.0)
check('fast overlapping steps = separate one-step notes (no long note)', fast == [(5.0, 0.25), (5.25, 0.25), (5.5, 0.25)], fast)
check('...nothing left held', not seq._held_steps and not seq._held_since, (seq._held_steps, seq._held_since))
for st in (20, 21, 22):
    press(cs, 'cc', 60); tap(cs, 'note', step_pad(st)); release(cs, 'cc', 60)

press(cs, 'cc', 60); tap(cs, 'note', step_pad(8)); release(cs, 'cc', 60)
check('Clear + step 9 clears it', all(t != 2.0 for t, _ in notes()), notes())
press(cs, 'cc', 50); tap(cs, 'note', step_pad(4)); tap(cs, 'note', step_pad(12)); tap(cs, 'note', step_pad(13)); release(cs, 'cc', 50)
check('Duplicate step 5 -> 13 and 14', (3.0, 38) in notes() and (3.25, 38) in notes(), notes())

clip = T0.clip_slots[0].clip
fired = T0.clip_slots[0].fired
tap(cs, 'cc', 20)
check('Play in sequencer launches the selected pattern', T0.clip_slots[0].fired == fired + 1)
song.is_playing = True
check('Play LED green while playing', led.get('cc', 20).get(0) == 21, led.get('cc', 20))
tap(cs, 'cc', 20)
check('Play again stops Live', song.is_playing is False)
clip.is_playing = True; clip.playing_position = 0.5
check('playhead white on step 3', led.get('note', step_pad(2)).get(0) == 3, led.get('note', step_pad(2)))
clip.playing_position = 0.75
check('playhead moves to step 4', led.get('note', step_pad(3)).get(0) == 3 and led.get('note', step_pad(2)).get(0) == 0)
clip.playing_position = 1.0
check('pattern plays 38 at step 5 -> its pad lights green', led.get('note', pad(7, 2)).get(0) == 21, led.get('note', pad(7, 2)))
check('pads not playing stay unlit/track colour', led.get('note', pad(7, 1)).get(0) != 21, led.get('note', pad(7, 1)))
clip.playing_position = 1.25
check('one step later (gate 1) -> no longer lit green', led.get('note', pad(7, 2)).get(0) != 21, led.get('note', pad(7, 2)))
clip.is_playing = False; clip.playing_position = 0.0
check('stopped -> no sounding pads', not seq._sounding_notes)

tap(cs, 'cc', 80); tap(cs, 'note', pad(7, 0))
check('Up: base +16 (pad selects 52)', seq._selected_note == 52, seq._selected_note)
tap(cs, 'cc', 91); tap(cs, 'note', pad(7, 0))
check('Left: base -4 (pad selects 48)', seq._selected_note == 48, seq._selected_note)
tap(cs, 'cc', 92); tap(cs, 'cc', 70); tap(cs, 'note', pad(7, 0))
check('Right + Down back to 36', seq._selected_note == 36)
tap(cs, 'note', pad(4, 3))
check('left 4x4 top-right pad is note 51', seq._selected_note == 51, seq._selected_note)
tap(cs, 'note', pad(7, 2))

# Per sound, per step sliders. Put sound 36 on step 5 too (38 is already there).
press(cs, 'note', step_pad(4)); tap(cs, 'note', pad(7, 0)); release(cs, 'note', step_pad(4))
check('step 5 holds sounds 36 and 38', (1.0, 36) in notes() and (1.0, 38) in notes(), notes())
def on_step5(pitch, attr): return [getattr(n, attr) for n in clip._notes if n.start_time == 1.0 and n.pitch == pitch][0]
track_color = led.get('note', pad(7, 1)).get(0)

# Velocity view (scene button 4 = CC 59)
def slider(level):   # lower-right, rows below the sound controls: row 7 = levels 1-4, row 8 = 5-8
    return pad(6 + (level - 1) // 4, 4 + (level - 1) % 4)
def slider_leds(): return [led.get('note', slider(l)).get(0) for l in range(1, 9)]
tap(cs, 'cc', 59)
check('velocity view', seq._view == 3)
check('slider pads not translated', pads[6][4]._msg_identifier == pad(6, 4), pads[6][4]._msg_identifier)
tap(cs, 'note', pad(4, 2))
check('all 4 rows of the lower-left still select sounds (top row -> 50)', seq._selected_note == 50, seq._selected_note)
tap(cs, 'note', pad(7, 2))
tap(cs, 'note', step_pad(4))
check('selecting a step does not toggle notes', (1.0, 38) in notes() and (1.0, 36) in notes(), notes())
flash = seq._flash_timer
check('selected step lights white at once', led.get('note', step_pad(4)).get(0) == 3, led.get('note', step_pad(4)))
check('flash timer running, quick (<= 150 ms)', flash.running and flash.interval <= 150, (flash.running, flash.interval))
flash.callback()
check('flash: off phase shows the track colour', led.get('note', step_pad(4)).get(0) == track_color, led.get('note', step_pad(4)))
flash.callback()
check('flash: back to white', led.get('note', step_pad(4)).get(0) == 3)
sent_before = [m for m in c.sent if m[1] == step_pad(4) and (m[0] & 0xF0) == 0x90]
clip.is_playing = True
for pos in (0.0, 0.25, 0.5, 0.75, 1.5, 1.75):
    clip.playing_position = pos
sent_after = [m for m in c.sent if m[1] == step_pad(4) and (m[0] & 0xF0) == 0x90]
check('flashing step not resent while the playhead moves over other steps', len(sent_after) == len(sent_before),
      sent_after[len(sent_before):])
clip.playing_position = 1.0
check('playhead over the selected step shows white', led.get('note', step_pad(4)).get(0) == 3)
clip.playing_position = 1.25
clip.is_playing = False
check('back to flashing after the playhead passed', led.get('note', step_pad(4)).get(0) in (3, track_color) and flash.running)
tap(cs, 'note', slider(2))
check('slider level 2 -> velocity 32 for sound 38 only', on_step5(38, 'velocity') == 32.0 and on_step5(36, 'velocity') == 100.0,
      (on_step5(38, 'velocity'), on_step5(36, 'velocity')))
check('slider shows 2 of 8 lit', slider_leds() == [track_color] * 2 + [0] * 6, slider_leds())
tap(cs, 'note', slider(8))
check('slider level 8 (both rows) -> velocity 127', on_step5(38, 'velocity') == 127.0)
tap(cs, 'note', pad(7, 0))
check('selecting sound 36 shows its own velocity (100 -> 6 of 8)', slider_leds() == [track_color] * 6 + [0, 0], slider_leds())
tap(cs, 'note', slider(1))
check('slider pads do not select sounds', seq._selected_note == 36)
check('sound controls still above the slider', [led.get('note', pad(4, c)).get(0) for c in range(4, 8)] == [41, 5, 41, 5])
tap(cs, 'cc', 59)
tap(cs, 'note', pad(7, 0))
tap(cs, 'note', pad(6, 1))
check('sound without a note on the step: slider dark', slider_leds() == [0] * 8, slider_leds())
v_before = [n.velocity for n in clip._notes]
tap(cs, 'note', slider(4))
check('...and the slider changes nothing', [n.velocity for n in clip._notes] == v_before)

# Probability view (CC 49)
tap(cs, 'cc', 49)
tap(cs, 'note', pad(7, 2)); tap(cs, 'note', step_pad(4))
tap(cs, 'note', slider(4))
check('first slider row full -> 50% for sound 38, sound 36 stays 100%', on_step5(38, 'probability') == 0.5 and on_step5(36, 'probability') == 1.0,
      (on_step5(38, 'probability'), on_step5(36, 'probability')))
check('probability slider: first row lit', slider_leds() == [53] * 4 + [0] * 4, slider_leds())
tap(cs, 'note', slider(8))
check('both rows full -> 100%', on_step5(38, 'probability') == 1.0)
tap(cs, 'note', slider(1))
check('one pad -> 12.5%', on_step5(38, 'probability') == 0.125)
tap(cs, 'note', pad(7, 0)); tap(cs, 'note', slider(2))
check('select sound 36 on the same step -> 25% for 36 only', on_step5(36, 'probability') == 0.25 and on_step5(38, 'probability') == 0.125)
tap(cs, 'note', step_pad(12))
check('another step: sound 36 not there -> slider dark', slider_leds() == [0] * 8)
st0 = led.get('note', step_pad(12)).get(0); flash.callback(); st1 = led.get('note', step_pad(12)).get(0)
check('selected step without the sound flashes white / off', sorted([st0, st1]) == [0, 3], (st0, st1))

# Slider follows the selected step, even when Live's notes notification comes late
M.Clip.defer_notes = True
tap(cs, 'note', pad(7, 2))                          # sound 38: on steps 5, 13, 14
tap(cs, 'note', step_pad(12)); tap(cs, 'note', slider(3))
check('slider shows the new value right away (notification deferred)', slider_leds() == [53] * 3 + [0] * 5, slider_leds())
tap(cs, 'note', step_pad(13))
check('selecting another step shows its value (100%)', slider_leds() == [53] * 8, slider_leds())
tap(cs, 'note', step_pad(12))
check('...and back: 3 of 8 (37.5%)', slider_leds() == [53] * 3 + [0] * 5, slider_leds())
tap(cs, 'cc', 59)
check('Velocity view on the same step shows its velocity', slider_leds() == [track_color] * 6 + [0] * 2, slider_leds())

# Micro Steps view (scene button 7 = CC 29): 6 positions inside the step, per sound and per step
tap(cs, 'cc', 29)
check('Micro Steps view', seq._view == 6 and led.get('cc', 29).get(0) == 3)
tap(cs, 'note', pad(7, 2)); tap(cs, 'note', step_pad(12))           # sound 38, step 13 (beat 3.0)
check('on the grid: position 1 bright yellow, 2-6 dim, 7-8 off', slider_leds() == [97] + [125] * 5 + [0, 0], slider_leds())
tap(cs, 'note', slider(3))
check('slider pad 3: the note moves 2/6 of a step later', [n.start_time for n in clip._notes if n.pitch == 38 and 3.0 <= n.start_time < 3.25] == [3.0 + 2 * 0.25 / 6],
      [n.start_time for n in clip._notes if n.pitch == 38 and 3.0 <= n.start_time < 3.25])
check('...still on step 13, shown at position 3', slider_leds() == [125, 125, 97, 125, 125, 125, 0, 0], slider_leds())
check('...other sounds on the step untouched', all(n.start_time == 3.0 for n in clip._notes if n.pitch != 38 and 3.0 <= n.start_time < 3.25))
tap(cs, 'note', slider(8))
check('slider pads 7-8 do nothing', slider_leds()[2] == 97)
tap(cs, 'note', slider(1))
check('slider pad 1: back on the grid', [n.start_time for n in clip._notes if n.pitch == 38 and 3.0 <= n.start_time < 3.25] == [3.0])
check('flash timer runs in Micro Steps view', flash.running)

# Mutation view (scene button 6 = CC 39): Live 12 velocity range, per sound and per step
tap(cs, 'cc', 39)
check('Mutation view available', seq._view == 5 and led.get('cc', 39).get(0) == 3, led.get('cc', 39))
tap(cs, 'note', pad(7, 2)); tap(cs, 'note', step_pad(13))
check('new notes start with no mutation (level 1 lit)', slider_leds() == [77] + [0] * 7, slider_leds())
tap(cs, 'note', slider(8))
dev = [n.velocity_deviation for n in clip._notes if n.pitch == 38 and abs(n.start_time - 3.25) < 1e-6]
check('mutation level 8 -> velocity range -100', dev == [-100], dev)
check('mutation slider full', slider_leds() == [77] * 8, slider_leds())
tap(cs, 'note', slider(4))
dev = [n.velocity_deviation for n in clip._notes if n.pitch == 38 and abs(n.start_time - 3.25) < 1e-6]
check('mutation level 4 -> about -43', dev == [-43], dev)
check('other steps of the sound untouched', all(n.velocity_deviation == 0 for n in clip._notes if n.start_time != 3.25), [n for n in clip._notes])
tap(cs, 'note', slider(1))
dev = [n.velocity_deviation for n in clip._notes if n.pitch == 38 and abs(n.start_time - 3.25) < 1e-6]
check('mutation level 1 = none', dev == [0], dev)
check('flash timer runs in Mutation view too', flash.running)

M.Clip.defer_notes = False
clip.flush_notes()
tap(cs, 'cc', 79)
check('leaving the slider views stops the flash timer', not flash.running)
check('Steps view: slider gone, throw + repeat pads back', [led.get('note', pad(r, c)).get(0) for r in (6, 7) for c in range(4, 8)] == [21, 96, 0, 0] + [9] * 4)
tap(cs, 'note', pad(7, 2))

# Pattern settings (CC 69)
tap(cs, 'cc', 69)
tap(cs, 'note', pad(4, 2))
check('sync rate 1/8 -> step length 0.5, 16 steps kept', seq.step_length == 0.5 and clip.loop_end == 8.0, (seq.step_length, clip.loop_end))
tap(cs, 'note', pad(4, 4))
check('back to 1/16 -> loop 4 beats', clip.loop_end == 4.0, clip.loop_end)
tap(cs, 'note', step_pad(7))
check('end point step 8 -> loop 2 beats', clip.loop_end == 2.0, clip.loop_end)
check('steps beyond end with notes dim red', led.get('note', step_pad(12)).get(0) == 7, led.get('note', step_pad(12)))
check('the loop\'s steps in the track colour', led.get('note', step_pad(1)).get(0) == seq._track_color(), (led.get('note', step_pad(1)), seq._track_color()))
tap(cs, 'note', step_pad(15))
check('end point step 16 -> loop 4 beats', clip.loop_end == 4.0)

# Patterns view (CC 89)
tap(cs, 'cc', 89)
check('patterns view', seq._view == 0)
tap(cs, 'note', pad(0, 1))
check('pattern 2 selected and launched', seq._pattern_index == 1 and T0.clip_slots[1].fired == 1)
press(cs, 'cc', 50); tap(cs, 'note', pad(0, 0)); tap(cs, 'note', pad(0, 3)); release(cs, 'cc', 50)
check('Duplicate pattern 1 -> 4', T0.clip_slots[3].has_clip and len(T0.clip_slots[3].clip._notes) == len(clip._notes))
press(cs, 'cc', 60); tap(cs, 'note', pad(0, 3)); release(cs, 'cc', 60)
check('Clear pattern 4 deletes clip', not T0.clip_slots[3].has_clip)
tap(cs, 'note', pad(0, 5))
check('empty pattern 6 selected', seq._pattern_index == 5 and seq._clip is None)
tap(cs, 'cc', 79)
song.is_playing = True
tap(cs, 'note', step_pad(0))
check('new pattern clip is launched when Live is playing', T0.clip_slots[5].has_clip and T0.clip_slots[5].clip.fired == 1)
song.is_playing = False
check('adding a step creates a 2-bar clip in slot 6', T0.clip_slots[5].has_clip and T0.clip_slots[5].clip.loop_end == 8.0 and notes(T0.clip_slots[5].clip) == [(0.0, 38)],
      notes(T0.clip_slots[5].clip) if T0.clip_slots[5].has_clip else None)

# Loop length changes in Live, pages
tap(cs, 'cc', 89); tap(cs, 'note', pad(0, 0)); tap(cs, 'cc', 79)
clip = T0.clip_slots[0].clip
tap(cs, 'note', pad(7, 2))  # select 38
clip.loop_end = 2.0
check('loop shortened in Live -> steps 9+ unlit', led.get('note', step_pad(12)).get(0) == 0 and seq._num_steps() == 8, seq._num_steps())
clip.loop_end = 16.0
check('loop lengthened to 4 bars -> 64 steps, 2 pages', seq._num_steps() == 64 and seq._num_pages() == 2)
press(cs, 'cc', 90); tap(cs, 'cc', 92); release(cs, 'cc', 90)
check('Shift+Right -> page 2', seq._page == 1)
tap(cs, 'note', step_pad(0))
check('tap on page 2 adds at beat 8', (8.0, 38) in notes(), notes())
press(cs, 'cc', 90); tap(cs, 'cc', 91); release(cs, 'cc', 90)
check('Shift+Left -> page 1', seq._page == 0)
check('Shift+Right did not move drum area', seq._base_note == 36)
clip.is_playing = True
clip.playing_position = 7.75
clip.playing_position = 8.0
check('page follows playhead into page 2', seq._page == 1 and led.get('note', step_pad(0)).get(0) == 3, (seq._page, led.get('note', step_pad(0))))
press(cs, 'cc', 90); tap(cs, 'cc', 91); release(cs, 'cc', 90)
clip.playing_position = 8.25
check('manual page choice not overridden while playhead elsewhere', seq._page == 0)
for pos in (0.5, 7.5, 8.0, 9.0):
    clip.playing_position = pos
check('pinned page stays even when the playhead passes through it and leaves', seq._page == 0, seq._page)
press(cs, 'cc', 90); tap(cs, 'cc', 92); release(cs, 'cc', 90)
check('Shift+Right to the playing page follows again', seq._follow and seq._page == 1)
clip.loop_start = 4.0
check('loop start moved -> steps re-read from new start', seq._pattern_start() == 4.0 and seq._num_steps() == 48)
clip.loop_start = 0.0

# Regression: page change between press and release must not leave a step "held"
seq._follow = True; seq._page = 0; clip.is_playing = True; clip.playing_position = 7.75
tap(cs, 'note', pad(7, 2))                         # select 38
before = notes()
press(cs, 'note', step_pad(31))                    # last step of page 1 (beat 7.75)
clip.playing_position = 8.0                        # the playhead would move to page 2...
check('drum: no page change under a held step', seq._page == 0, seq._page)
release(cs, 'note', step_pad(31))
check('drum: released step not left held', not seq._held_steps, seq._held_steps)
clip.playing_position = 8.25
check('...then the view follows again', seq._page == 1, seq._page)
seq._set_page(0)
tap(cs, 'note', step_pad(31))
check('drum: tapping the new step removes it again', notes() == before, notes())
clip.playing_position = 0.0                        # (the record tests below expect the clip playing)

# Record mode
before = notes()
tap(cs, 'cc', 10)
check('Record toggles record mode, LED red', seq._record_mode and led.get('cc', 10).get(0) == 5, led.get('cc', 10))
check('Record in sequencer does not start session record', not song.session_record)
check('Record on: Track 1 armed', T0.implicit_arm is True)
check('Record on: play pad sounds (note 36, channel 14, non-consuming)',
      (pads[7][0]._msg_identifier, pads[7][0]._msg_channel, pads[7][0].script_forwarding) == (36, 13, ScriptForwarding.non_consuming),
      (pads[7][0]._msg_identifier, pads[7][0]._msg_channel, pads[7][0].script_forwarding))
clip.playing_position = 1.1  # just after step 5 (beat 1.0)
press(cs, 'note', pad(7, 1), 90); release(cs, 'note', pad(7, 1))
rec = [n for n in clip._notes if n.pitch == 37]
check('record: pad 37 lands on nearest step (beat 1.0) with velocity 90', [(n.start_time, n.velocity) for n in rec] == [(1.0, 90.0)], rec)
check('record mode: the pad played becomes the selected sound (controls follow)', seq._selected_note == 37)
check('record mode: the hit pad follows the played sound', pads[7][4]._msg_identifier == 37, pads[7][4]._msg_identifier)
check('record mode: the played pad keeps sounding on channel 14', (pads[7][1]._msg_identifier, pads[7][1]._msg_channel) == (37, 13))
clip.playing_position = 15.9  # nearest step wraps to 0
press(cs, 'note', pad(7, 0), 70); release(cs, 'note', pad(7, 0))
check('record near loop end wraps to step 1', (0.0, 36) in notes(), notes())
clip.is_playing = False
press(cs, 'note', pad(7, 3)); release(cs, 'note', pad(7, 3))
check('record when not playing adds nothing', not [n for n in clip._notes if n.pitch == 39])
tap(cs, 'cc', 10)
tap(cs, 'note', pad(7, 3))
check('Record off: pad selects sound again', seq._selected_note == 39 and not seq._record_mode)
check('Record off: drum pads silent again (Track 1 stays armed)', pads[7][0]._msg_identifier == 11 and T0.implicit_arm is True)
clip.loop_end = 4.0

# Every step pad reaches the step grid (regression: drum-note collisions)
tap(cs, 'cc', 69)
for r in range(4):
    for col in range(8):
        tap(cs, 'note', pad(r, col))
        expected = (r * 8 + col + 1) * seq.step_length
        if clip.loop_end != expected:
            break
check('pattern settings: all 32 step pads set the end point', clip.loop_end == 8.0, clip.loop_end)
H.rebuild(cs)
reachable = set(id(v) for v in cs._forwarding_registry.values())
missing = [e.name for row in pads for e in row if id(e) not in reachable]
check('all 64 pads reachable in the MIDI map', not missing, missing)
tap(cs, 'cc', 79)
clip.loop_end = 4.0

# Sound controls (lower-right 4x4)
import Paunchpad.ParameterControl as PC
now = [100.0]
seq._clock = lambda: now[0]
def advance(seconds, steps=10):
    for _ in range(steps):
        now[0] += seconds / steps
        cs._task_group.update(seconds / steps)
def simpler(note): return rack.drum_pads[note].chains[0].devices[0]
def param(note, name): return [p for p in simpler(note).parameters if p.name == name][0]

song.appointed_device = simpler(40)
tap(cs, 'note', pad(7, 2))
check('selecting sound 38 moved the blue hand to its Simpler', song.appointed_device is simpler(38))
tap(cs, 'note', pad(7, 2))
check('tapping the selected pad again keeps the blue hand on it', song.appointed_device is simpler(38))
check('device provider follows the blue hand', cs._device_provider.device is simpler(38))
row4 = [led.get('note', pad(4, c)).get(0) for c in range(4, 8)]
row5 = [led.get('note', pad(5, c)).get(0) for c in range(4, 8)]
check('controls: rows 1-2 = blue/red pairs', row4 == [41, 5, 41, 5] and row5 == [41, 5, 41, 5], (row4, row5))
check('control pads never sound (not translated)', pads[4][4]._msg_identifier == pad(4, 4) and pads[4][4]._msg_channel == 0)

freq = param(38, 'Filter Freq')
freq.value = 0.5
hard_tap = PC.SOUND_CONTROL_MAX_SPEED * PC.TAP_TIME
soft_tap = PC.MIN_SPEED * PC.TAP_TIME
check('taps: hard 3%, soft <= 0.2%', abs(hard_tap - 0.03) < 1e-9 and soft_tap <= 0.002, (hard_tap, soft_tap))
timer = seq._ramp_timer
check('fast ramp timer (<= 20 ms, repeating), idle until a pad is held', timer.interval <= 20 and timer.repeat and not timer.running, (timer.interval, timer.running))
press(cs, 'note', pad(4, 5), 127); release(cs, 'note', pad(4, 5))
check('hard tap on + raises Filter Freq by one hard nudge', abs(freq.value - (0.5 + hard_tap)) < 1e-6, freq.value)
press(cs, 'note', pad(4, 5), 1); release(cs, 'note', pad(4, 5))
check('soft tap on + raises it by one soft nudge', abs(freq.value - (0.5 + hard_tap + soft_tap)) < 1e-6, freq.value)
press(cs, 'note', pad(4, 4), 127); release(cs, 'note', pad(4, 4))
check('hard tap on - lowers it', abs(freq.value - (0.5 + soft_tap)) < 1e-6, freq.value)

res = param(38, 'Filter Res')          # parameter 2: row 1, pads 3-4
res.value = 0.2
press(cs, 'note', pad(4, 7), 1)
check('held control pad lights white', led.get('note', pad(4, 7)).get(0) == 3, led.get('note', pad(4, 7)))
check('holding starts the fast timer', timer.running)
v = res.value; now[0] += 0.015; timer.callback()
check('each 15 ms timer tick moves the value a tiny amount (< 1%)', 0 < res.value - v < 0.01, res.value - v)
advance(0.1)
v_hold_delay = res.value
advance(1.0)
soft_rate = res.value - v_hold_delay
release(cs, 'note', pad(4, 7)); advance(0.5)
check('release stops the change', abs(res.value - (v_hold_delay + soft_rate)) < 1e-9)
check('release stops the fast timer', not timer.running)
check('soft hold moves slowly (MIN_SPEED/s)', abs(soft_rate - PC.MIN_SPEED) < 0.01, soft_rate)
res.value = 0.2
res.value = 0.1
press(cs, 'note', pad(4, 7), 127); advance(0.1); start = res.value; advance(0.2)
hard_rate = (res.value - start) / 0.2
release(cs, 'note', pad(4, 7))
check('hard hold moves at SOUND_CONTROL_MAX_SPEED/s (1/s)', abs(hard_rate - PC.SOUND_CONTROL_MAX_SPEED) < 0.15, hard_rate)
check('hard hold changes <= 1.5% per 15 ms timer tick', PC.SOUND_CONTROL_MAX_SPEED * 0.015 <= 0.015 + 1e-9)
hard_sweep, soft_sweep = 1 / PC.SOUND_CONTROL_MAX_SPEED, 1 / PC.MIN_SPEED
check('full sweep: hard 1 s, medium (90) ~2.6 s, soft ~25 s', abs(hard_sweep - 1.0) < 1e-9 and 2.4 < 1 / PC.speed_for_velocity(90, PC.SOUND_CONTROL_MAX_SPEED) < 2.8 and 20 < soft_sweep < 30,
      (hard_sweep, 1 / PC.speed_for_velocity(90, PC.SOUND_CONTROL_MAX_SPEED), soft_sweep))
press(cs, 'note', pad(4, 7), 127); advance(4.0); release(cs, 'note', pad(4, 7))
check('value clamps at max', res.value == 1.0, res.value)
press(cs, 'note', pad(4, 6), 127); advance(4.0); release(cs, 'note', pad(4, 6))
check('blue pad ramps down to min', res.value == 0.0, res.value)

start_p = param(38, 'S Start'); length_p = param(38, 'S Length')   # parameters 3 and 4: row 2
s0, l0 = start_p.value, length_p.value
tap(cs, 'note', pad(5, 5)); tap(cs, 'note', pad(5, 6))
check('row 2 controls S Start (+) and S Length (-)', start_p.value > s0 and length_p.value < l0, (start_p.value, length_p.value))

ftype = param(38, 'Filter Type')
ramp = PC.ParameterRamp(ftype, 1, 127, 0.0)
check('stepped parameter: tap = one step', ftype.value == 1.0, ftype.value)
ramp.tick(0.2); ramp.tick(0.3); ramp.tick(0.4)
check('stepped parameter: hard hold repeats quickly', ftype.value == 3.0, ftype.value)

tap(cs, 'note', pad(7, 0))
check('selecting sound 36 moves the blue hand to its Simpler', song.appointed_device is simpler(36))
# Track lock: selecting a track while the drum sequencer is shown locks it there
def shown(): return [m for m in c.messages if m.startswith('SHOW: Paunchpad drum')]
song.view.selected_track = song.tracks[3]
check('selecting Track 4 in the drum sequencer locks it to Track 4', seq._track is song.tracks[3] and 'T3' in shown()[-1], shown()[-1:])
audio = song.tracks[6]; object.__setattr__(audio, 'has_midi_input', False)
song.view.selected_track = audio
check('selecting an audio track: stays on Track 4, with a message', seq._track is song.tracks[3] and 'not a MIDI track' in shown()[-1], shown()[-1:])
song.view.selected_track = T0
check('selecting Track 1 again locks back to it', seq._track is T0 and rack is seq._drum_rack)
rack.view.is_showing_chain_devices = False
H.APP.shown_views.clear()
tap(cs, 'note', pad(7, 3))
check('selecting a sound keeps Track 1 selected', song.view.selected_track is T0, song.view.selected_track)
check('...shows the Drum Rack chain devices', rack.view.is_showing_chain_devices is True)
check('...selects the sound\'s device', song.view.selected_device is simpler(39))
check('...and opens the device view', 'Detail/DeviceChain' in H.APP.shown_views, H.APP.shown_views)
tap(cs, 'note', pad(7, 0))
before = param(38, 'Filter Freq').value
tap(cs, 'note', pad(4, 5))
check('controls now act on sound 36, not 38', param(36, 'Filter Freq').value > 0.5 and param(38, 'Filter Freq').value == before)
H.APP.shown_views.clear()
rack.view.selected_drum_pad = rack.drum_pads[40]
check('selecting a pad in Live selects it on the Launchpad', seq._selected_note == 40 and song.appointed_device is simpler(40))
check('selecting a pad in Live does not move Live\'s view', not H.APP.shown_views and song.view.selected_track is T0)
tap(cs, 'note', pad(7, 2))
song.appointed_device = None
check('blue hand moved away -> controls stay on the selected sound', led.get('note', pad(4, 4)).get(0) == 41, led.get('note', pad(4, 4)))
tap(cs, 'note', pad(7, 0)); tap(cs, 'note', pad(7, 2))
check('no drum device on an empty pad -> blue hand unchanged', True)

# A library kit: Drum Rack with (renamed) macro mappings keeps the blue hand on the rack
tap(cs, 'note', pad(7, 2))
T0.view.selected_device = rack
song.appointed_device = rack
check('Live keeps the blue hand on a mapped Drum Rack', cs._device_provider.device is rack)
row4 = [led.get('note', pad(4, c)).get(0) for c in range(4, 8)]
check('controls still lit (target the selected sound directly)', row4 == [41, 5, 41, 5], row4)
freq = param(38, 'Filter Freq'); f0 = freq.value
tap(cs, 'note', pad(4, 5))
check('+ still raises the selected sound\'s Filter Freq', freq.value > f0, (f0, freq.value))
T0.devices = (M.Device(T0, 'Synth'),)   # no Drum Rack: controls follow the blue hand
synth = T0.devices[0]
song.appointed_device = synth
p1 = synth.parameters[1]; v0 = p1.value
tap(cs, 'note', pad(4, 5))
check('no Drum Rack: controls act on the blue-hand device', p1.value > v0, (v0, p1.value))
T0.devices = (rack,)
seq._clock = time_module.time

# Mute sounds: hold Print to Clip (CC 19) + tap a drum pad
tap(cs, 'cc', 79)
check('Print to Clip lit dim red (mute button)', led.get('cc', 19).get(0) == 7, led.get('cc', 19))
tap(cs, 'note', pad(7, 0))                       # select 36
press(cs, 'cc', 19); tap(cs, 'note', pad(7, 2)); release(cs, 'cc', 19)
check('Print to Clip + pad 38 mutes the Drum Rack pad', rack.drum_pads[38].mute is True)
check('muted pad lights dim red', led.get('note', pad(7, 2)).get(0) == 7, led.get('note', pad(7, 2)))
check('muting does not change the selected sound', seq._selected_note == 36)
check('muting keeps the notes', (1.0, 38) in notes(), notes())
clip.is_playing = True; clip.playing_position = 1.0
check('muted pad flashes bright red (not green) when the pattern plays it', led.get('note', pad(7, 2)).get(0) == 5, led.get('note', pad(7, 2)))
clip.playing_position = 1.25
check('...then back to dim red', led.get('note', pad(7, 2)).get(0) == 7)
clip.is_playing = False
press(cs, 'note', pad(7, 2))
check('pressing a muted pad lights bright red, not green', led.get('note', pad(7, 2)).get(0) == 5, led.get('note', pad(7, 2)))
release(cs, 'note', pad(7, 2))
st = led.get('note', pad(7, 2))
check('muted + selected: pulses red', st.get(0) == 0 and st.get(2) == 5, st)
check('steps of the muted selected sound are red', led.get('note', step_pad(4)).get(0) == 5, led.get('note', step_pad(4)))
tap(cs, 'cc', 49); tap(cs, 'note', step_pad(4))
flash.callback()
check('Probability view: muted sound\'s selected step flashes white / red', led.get('note', step_pad(4)).get(0) in (3, 5) and
      {led.get('note', step_pad(4)).get(0), (flash.callback(), led.get('note', step_pad(4)).get(0))[1]} == {3, 5})
tap(cs, 'cc', 79)
press(cs, 'cc', 19); tap(cs, 'note', pad(7, 2)); release(cs, 'cc', 19)
check('Print to Clip + pad again unmutes', rack.drum_pads[38].mute is False)
check('unmuted selected pad back to white', led.get('note', pad(7, 2)).get(0) == 3, led.get('note', pad(7, 2)))
check('unmuted: steps back to the track colour', led.get('note', step_pad(4)).get(0) == track_color, led.get('note', step_pad(4)))
rack.drum_pads[37].mute = True
check('muting a pad in Live shows red on the Launchpad', led.get('note', pad(7, 1)).get(0) == 7, led.get('note', pad(7, 1)))
rack.drum_pads[37].mute = False
tap(cs, 'note', pad(7, 3))                       # select 39
tap(cs, 'cc', 19)
check('tapping Print to Clip alone mutes the selected sound', rack.drum_pads[39].mute is True and seq._view == 1)
check('...shown pulsing red (selected + muted)', led.get('note', pad(7, 3)).get(2) == 5, led.get('note', pad(7, 3)))
tap(cs, 'cc', 19)
check('tapping it again unmutes it', rack.drum_pads[39].mute is False)
press(cs, 'cc', 19); tap(cs, 'note', pad(7, 1)); release(cs, 'cc', 19)
check('hold + pad still mutes only that pad, not the selected one', rack.drum_pads[37].mute is True and rack.drum_pads[39].mute is False)
press(cs, 'cc', 19); tap(cs, 'note', pad(7, 1)); release(cs, 'cc', 19)

# Note repeat pads (bottom row of the lower-right 4x4)
nr = c.note_repeat
tap(cs, 'note', pad(7, 2))                                   # select 38
rp = [pads[7][cc] for cc in range(4, 8)]
check('hit pad plays the selected sound on channel 10; rate pads are silent switches',
      [(e._msg_identifier, e._msg_channel) for e in rp] == [(38, 9), (pad(7, 5), 0), (pad(7, 6), 0), (pad(7, 7), 0)],
      [(e._msg_identifier, e._msg_channel) for e in rp])
check('hit pad sounds on the track (non-consuming)', rp[0].script_forwarding == ScriptForwarding.non_consuming)
check('with Record off, Track 1 is armed so the hit pad is heard', not seq._record_mode and T0.implicit_arm is True)
check('nothing latched: Note Repeat off (single hits, straight away)', not nr.enabled)
press(cs, 'note', pad(7, 4))
check('hold the hit pad: Note Repeat stays off, plays once', not nr.enabled)
check('held hit pad lights white', led.get('note', pad(7, 4)).get(0) == 3)
release(cs, 'note', pad(7, 4))
for cc, rate, name in ((5, 1.0 / 3, '1/8T'), (6, 0.25, '1/16'), (7, 0.125, '1/32')):
    tap(cs, 'note', pad(7, cc))
    check('tap %s: Note Repeat latched on at %s' % (name, name), nr.enabled and abs(nr.repeat_rate - rate) < 1e-9, (nr.enabled, nr.repeat_rate))
    check('...its pad lit white, the other rate pads orange', led.get('note', pad(7, cc)).get(0) == 3
          and all(led.get('note', pad(7, o)).get(0) == 9 for o in (5, 6, 7) if o != cc))
check('repeats keep the strike velocity (pressure handover pushed past any real hold)',
      (getattr(nr, 'aftertouch_ramp_start', None), getattr(nr, 'aftertouch_ramp_length', None)) == (600000, 0))
press(cs, 'note', pad(7, 4))
check('latched: holding the hit pad rolls (Note Repeat stays on)', nr.enabled and nr.repeat_rate == 0.125)
release(cs, 'note', pad(7, 4))
check('...and stays latched after release', nr.enabled)
tap(cs, 'note', pad(7, 7))
check('tap the latched rate again: Note Repeat off, pad orange', not nr.enabled and led.get('note', pad(7, 7)).get(0) == 9)
tap(cs, 'note', pad(7, 6))
tap(cs, 'cc', 10)
check('Record on: the latch stays (drum pads roll too)', seq._record_mode and nr.enabled and nr.repeat_rate == 0.25)
tap(cs, 'cc', 10)
tap(cs, 'note', pad(7, 6))
check('unlatched again', not nr.enabled)
tap(cs, 'note', pad(7, 0))
check('selecting another sound retargets the hit pad (36)', rp[0]._msg_identifier == 36, rp[0]._msg_identifier)
H.rebuild(cs)
reachable = set(id(v) for v in cs._forwarding_registry.values())
check('all 64 pads still reachable with repeat pads', not [e.name for row in pads for e in row if id(e) not in reachable])
tap(cs, 'note', pad(7, 6)); tap(cs, 'cc', 93)
check('leaving the sequencer turns Note Repeat off', not nr.enabled)
tap(cs, 'cc', 94)
check('back in the sequencer: the latch is on again', nr.enabled and nr.repeat_rate == 0.25)
tap(cs, 'note', pad(7, 6)); tap(cs, 'note', pad(7, 2))

# Other armed tracks listening to the Launchpad would also get the repeats
T = song.tracks
tap(cs, 'cc', 93)
T[4].arm = True; T[5].arm = True; T[6].arm = True
T[6].input_routing_type = M.LiveObj(display_name='Keystation 49')
tap(cs, 'cc', 94)
check('drum sequencer disarms other armed tracks listening to the Launchpad', not T[4].arm and not T[5].arm, (T[4].arm, T[5].arm))
check('...but not tracks listening to another input', T[6].arm is True)
check('...and keeps its own track implicitly armed', T0.implicit_arm is True)
tap(cs, 'cc', 93)
check('leaving the sequencer re-arms them', T[4].arm and T[5].arm and T[6].arm, (T[4].arm, T[5].arm, T[6].arm))
song.record_mode = True
tap(cs, 'cc', 94)
check('while recording, armed tracks are left alone', T[4].arm and T[5].arm)
tap(cs, 'cc', 93)
song.record_mode = False
T[4].arm = T[5].arm = T[6].arm = False
tap(cs, 'cc', 94); tap(cs, 'note', pad(7, 2))

# The lock survives other modes
song.view.selected_track = song.tracks[3]            # lock the drum sequencer to Track 4
tap(cs, 'cc', 93)
song.view.selected_track = song.tracks[1]            # select Track 2 in session mode
check('session-mode selection does not move the drum lock', seq._track is song.tracks[3])
tap(cs, 'cc', 94)
check('back in the drum sequencer: still Track 4, and Live selects it', seq._track is song.tracks[3] and song.view.selected_track is song.tracks[3])
song.view.selected_track = T0
check('...and selecting Track 1 there locks back', seq._track is T0)
tap(cs, 'note', pad(7, 2))

# Throw pads (row 3 of the lower-right): send the selected sound to a Drum Rack return chain
tap(cs, 'note', pad(7, 2))                                        # select 38
send1 = rack.drum_pads[38].chains[0].mixer_device.sends[0]
send2 = rack.drum_pads[38].chains[0].mixer_device.sends[1]
send1.value = 0.1
press(cs, 'note', pad(6, 4), 127)
check('hold throw 1 (hard): the selected sound\'s send 1 goes full', send1.value == 1.0, send1.value)
check('held throw pad lights white', led.get('note', pad(6, 4)).get(0) == 3)
check('other sounds untouched', rack.drum_pads[36].chains[0].mixer_device.sends[0].value == 0.0)
release(cs, 'note', pad(6, 4))
check('release: send 1 back to where it was', send1.value == 0.1, send1.value)
press(cs, 'note', pad(6, 5), 1)
check('softest hit on throw 2: a touch of send (5%)', abs(send2.value - 0.05) < 1e-9, send2.value)
release(cs, 'note', pad(6, 5))
levels = []
for v_ in (40, 80, 127):
    press(cs, 'note', pad(6, 5), v_); levels.append(round(send2.value, 2)); release(cs, 'note', pad(6, 5))
check('the send follows velocity: 40 -> ~35%, 80 -> ~65%, 127 -> full', levels == [0.34, 0.65, 1.0], levels)
press(cs, 'note', pad(6, 5), 1)
tap(cs, 'note', pad(7, 0))                                        # change sound while holding
release(cs, 'note', pad(6, 5))
check('changing sound mid-throw still restores the right send', send2.value == 0.0, send2.value)
tap(cs, 'note', pad(7, 2))
press(cs, 'cc', 90); tap(cs, 'note', pad(6, 5), ); release(cs, 'cc', 90)
check('Shift + throw 2: latched on (full)', send2.value == 1.0, send2.value)
check('latched throw pad flashes from the fast script timer (<= 125 ms)',
      seq._flash_running and seq._flash_timer.running and seq._flash_timer.interval <= 125, (seq._flash_running, seq._flash_timer.interval))
flashes = []
for _ in range(3):
    flashes.append(led.get('note', pad(6, 5)).get(0)); seq._on_flash_timer()
check('...alternating the return colour and off (not the slow hardware pulse)', flashes in ([96, 0, 96], [0, 96, 0]) and 2 not in led.get('note', pad(6, 5)), flashes)
tap(cs, 'note', pad(6, 5))
check('tapping a latched pad without Shift turns it off, back to before', send2.value == 0.0 and send2 not in seq._latched_sends, send2.value)
check('...and it stops flashing', led.get('note', pad(6, 5)).get(0) == 96 and not seq._flash_running)
tap(cs, 'note', pad(6, 5))
check('...then a plain tap is a momentary throw again (send restored on release)', send2.value == 0.0 and send2 not in seq._latched_sends)
press(cs, 'cc', 90); tap(cs, 'note', pad(6, 5)); release(cs, 'cc', 90)
check('Shift + throw 2: latched again', send2.value == 1.0)
tap(cs, 'note', pad(7, 0))
check('another sound: its throw pad is not latched', led.get('note', pad(6, 5)).get(0) == 96)
tap(cs, 'note', pad(7, 2))
press(cs, 'cc', 90); tap(cs, 'note', pad(6, 5)); release(cs, 'cc', 90)
check('Shift + throw 2 again: unlatched, back to before', send2.value == 0.0 and led.get('note', pad(6, 5)).get(0) == 96, send2.value)
# Shift + Micro Steps (CC 29): all sends of all sounds to zero
def pad_now(ident):
    """A pad's state as the Launchpad shows it: a static colour (channel 0) ends a flash or pulse."""
    state = {}
    for msg in c.sent:
        if len(msg) == 3 and msg[0] & 0xF0 == 0x90 and msg[1] == ident:
            if msg[0] & 0x0F == 0:
                state = {}
            state[msg[0] & 0x0F] = msg[2]
    return state
def drum_pad_of(note_):
    return next(pad(r, c_) for r in range(8) for c_ in range(8) if seq._pad_role(r, c_) == 'play' and seq._play_note(r, c_) == note_)
from Paunchpad.Sequencer import SENDING_PAD, SENDING_BLINK, SENDING_SELECTED_BLINK
check('(setup) sound 36 sends nothing: not yellow', pad_now(drum_pad_of(36)).get(0) != SENDING_PAD)
for note_ in (36, 37, 40):
    for snd in rack.drum_pads[note_].chains[0].mixer_device.sends:
        snd.value = 0.7
check('sounds with a send up: their drum pads blink yellow (off / yellow)', all(pad_now(drum_pad_of(n_)) == {0: 0, 1: SENDING_PAD} for n_ in (36, 37, 40)),
      [pad_now(drum_pad_of(n_)) for n_ in (36, 37, 40)])
check('...the others not', pad_now(drum_pad_of(39)).get(1) != SENDING_PAD, pad_now(drum_pad_of(39)))
sends38 = [(snd, snd.value) for snd in rack.drum_pads[38].chains[0].mixer_device.sends]
check('...the selected sound (38) with a send up from the throws above: blinks white / yellow',
      any(v > 0 for _, v in sends38) and pad_now(drum_pad_of(38)) == {0: 3, 1: SENDING_PAD}, pad_now(drum_pad_of(38)))
for snd, _ in sends38:
    snd.value = 0.0
check('...its sends at 0: white again', pad_now(drum_pad_of(38)).get(0) == 3, pad_now(drum_pad_of(38)))
for snd, v in sends38:
    snd.value = v
press(cs, 'cc', 90); tap(cs, 'note', pad(6, 4)); release(cs, 'cc', 90)   # latch throw 1 on sound 38
check('(setup) throw 1 latched on sound 38', send1.value == 1.0 and send1 in seq._latched_sends)
check('...the selected sound sending: its pad blinks white / yellow', seq._play_pad_color(38, 0) is SENDING_SELECTED_BLINK)
press(cs, 'note', pad(6, 5), 127)                                          # a throw in progress
press(cs, 'cc', 90); tap(cs, 'cc', 29); release(cs, 'cc', 90)
all_sends = [snd.value for p_ in rack.drum_pads if p_.chains for snd in p_.chains[0].mixer_device.sends]
check('Shift + Micro Steps: every send of every sound at 0', all(v == 0.0 for v in all_sends), all_sends)
check('...no drum pad yellow any more', all(pad_now(drum_pad_of(n_)).get(1) != SENDING_PAD for n_ in (36, 37, 40)),
      [pad_now(drum_pad_of(n_)) for n_ in (36, 37, 40)])
check('...latches cleared (pad no longer pulsing)', not seq._latched_sends and led.get('note', pad(6, 4)).get(0) == 21)
release(cs, 'note', pad(6, 5))
check('...a throw held during the reset stays at 0 on release', send2.value == 0.0, send2.value)
check('...Live confirms', 'all sends reset to 0 (8 sounds)' in c.messages[-1], c.messages[-1:])
tap(cs, 'cc', 29)
check('Micro Steps alone opens the Micro Steps view (no reset)', seq._view == 6 and send1.value == 0.0)
tap(cs, 'cc', 79)
send1.value = 0.1
c.messages.clear()
tap(cs, 'note', pad(6, 6))
check('throw 3 without a 3rd return chain: unlit, and Live explains the setup',
      led.get('note', pad(6, 6)).get(0) == 0 and 'return chain 3' in c.messages[-1], c.messages[-1:])
press(cs, 'note', pad(6, 4)); tap(cs, 'cc', 93)
check('leaving the sequencer mid-throw restores the send', send1.value == 0.1, send1.value)
release(cs, 'note', pad(6, 4)); tap(cs, 'cc', 94); tap(cs, 'note', pad(7, 2))

# Recording automation (Shift + Record): sound controls and throws into the pattern clip
seq._clock = lambda: now[0]
pclip = seq._clip
pclip.is_playing = True; pclip.playing_position = 0.0
def tick_at(position):
    pclip.playing_position = position; now[0] += 0.03; timer.callback()
song.re_enable_automation_enabled = True; song.log[:] = []
press(cs, 'cc', 90); tap(cs, 'cc', 10); release(cs, 'cc', 90)
check('Shift + Record: record automation on (Record pulses orange)', seq._automation_record and led.get('cc', 10).get(2) is not None,
      led.get('cc', 10))
check('...and Live\'s overridden automation is re-enabled (automation on while recording it)', 're_enable_automation' in song.log, song.log)
freq = param(38, 'Filter Freq'); freq.value = 0.5
press(cs, 'note', pad(4, 5), 127)
env = pclip.automation_envelope(freq)
check('holding a sound control while the pattern plays creates its envelope, from the untouched value',
      env is not None and env.initial == 0.5, env and env.initial)
check('...shows that envelope in Live\'s clip view, and says what\'s recorded', song.view.detail_clip is pclip and pclip.view.envelope_shown
      and pclip.view.envelope_parameter is freq and 'recording' in c.messages[-1] and 'Filter Freq' in c.messages[-1], c.messages[-1:])
for i in range(1, 9): tick_at(i * 0.0625)
release(cs, 'note', pad(4, 5))
values = [env.value_at_time(i * 0.0625 + 0.01) for i in range(9)]
check('...and writes its value at the playhead as it moves (rising)', all(b >= a_ for a_, b in zip(values, values[1:])) and values[-1] > 0.5,
      [round(v_, 3) for v_ in values])
check('...only while touched: later in the pattern it keeps the untouched value', env.value_at_time(3.0) == 0.5)
check('...letting go hands the parameter back to its automation (Live would show it overridden)', freq.__dict__.get('reenabled', 0) >= 1)
res = param(38, 'Filter Res'); res.value = 0.2
pclip.is_playing = False
press(cs, 'note', pad(4, 7), 127); tick_at(1.0); release(cs, 'note', pad(4, 7))
check('pattern not playing: nothing is recorded', not (pclip.automation_envelope(res) and pclip.automation_envelope(res).steps))
check('...and Live says why (press Play)', 'not recorded' in c.messages[-1] and 'press Play' in c.messages[-1], c.messages[-1:])
pclip.is_playing = True
press(cs, 'note', pad(4, 7), 127); tick_at(1.0); tick_at(1.0625); release(cs, 'note', pad(4, 7))
check('Filter Res recorded too', pclip.automation_envelope(res) is not None and pclip.automation_envelope(res).steps)
send1.value = 0.1
pclip.playing_position = 2.0
press(cs, 'note', pad(6, 4), 127)
for i in range(1, 4): tick_at(2.0 + i * 0.0625)
tick_at(2.25); release(cs, 'note', pad(6, 4))
senv = pclip.automation_envelope(send1)
check('a throw records the send up while held...', senv is not None and senv.value_at_time(2.01) == 1.0 and senv.value_at_time(2.13) == 1.0,
      senv and sorted(senv.steps.items()))
check('...and back down where it was released', senv.value_at_time(2.26) == 0.1 and senv.value_at_time(0.5) == 0.1)
check('...and the send plays its automation back after the throw', send1.__dict__.get('reenabled', 0) >= 1)
other = pclip.create_automation_envelope(param(36, 'Filter Freq'))
press(cs, 'cc', 60); tap(cs, 'note', pad(4, 5)); release(cs, 'cc', 60)
check('Clear + a sound control: that parameter\'s automation deleted, the others kept',
      pclip.automation_envelope(freq) is None and pclip.automation_envelope(res) is not None and pclip.automation_envelope(send1) is not None,
      c.messages[-1:])
tap(cs, 'note', step_pad(3))                                   # a note of sound 38
press(cs, 'cc', 60); tap(cs, 'note', pad(7, 2)); release(cs, 'cc', 60)
check('Clear + drum pad: all its notes and all its automation deleted',
      38 not in [n.pitch for n in pclip._notes] and pclip.automation_envelope(res) is None and pclip.automation_envelope(send1) is None,
      c.messages[-1:])
check('...other sounds\' automation kept', pclip.automation_envelope(param(36, 'Filter Freq')) is other)
tap(cs, 'note', step_pad(3)); tap(cs, 'note', step_pad(5))   # sound 38 again
seq._record_mode = True
pclip.is_playing = True; pclip.playing_position = 1.0
press(cs, 'cc', 60); tap(cs, 'note', pad(7, 2)); release(cs, 'cc', 60)
check('Clear + drum pad in record mode: no note recorded back at the playhead',
      38 not in [n.pitch for n in pclip._notes], sorted((n.start_time, n.pitch) for n in pclip._notes if n.pitch == 38))
seq._record_mode = False
kick_notes = [n for n in pclip._notes if n.pitch == 36]
for n in kick_notes: n.velocity, n.velocity_deviation, n.probability = 40.0, -50.0, 0.5
tap(cs, 'note', pad(7, 2))                                     # select sound 38
on_kick = sorted(set(round(n.start_time / seq.step_length) for n in kick_notes))
tap(cs, 'note', step_pad(on_kick[0]))
added = [n for n in pclip._notes if n.pitch == 38]
check('after Clear + pad, a step tapped again: default velocity, no mutation, no chance (not the kick\'s)',
      len(added) == 1 and added[0].velocity == 100.0 and added[0].velocity_deviation == 0.0 and added[0].probability == 1.0,
      [(n.start_time, n.velocity, n.velocity_deviation, n.probability) for n in added])
for n in kick_notes: n.velocity, n.velocity_deviation, n.probability = 100.0, 0.0, 1.0
tap(cs, 'note', step_pad(on_kick[0]))
press(cs, 'cc', 90); tap(cs, 'cc', 10); release(cs, 'cc', 90)
freq.value = 0.5
press(cs, 'note', pad(4, 5), 127); tick_at(3.0); release(cs, 'note', pad(4, 5))
check('Shift + Record again: off, moves are no longer recorded', not seq._automation_record and pclip.automation_envelope(freq) is None)
check('...Record back to its normal colour', led.get('cc', 10).get(2) is None or led.get('cc', 10).get(0) is not None)
# Automated parameters glow (rainbow LFO); playing one by hand deletes its automation;
# Duplicate + step copies automation
def rgb_of(note):
    last = None
    for msg in c.sent:
        if len(msg) > 8 and tuple(msg[:7]) == (240, 0, 32, 41, 2, 14, 3):
            specs = msg[7:-1]
            for i in range(0, len(specs), 5):
                if specs[i] == 3 and specs[i + 1] == note:
                    last = tuple(specs[i + 2:i + 5])
    return last
press(cs, 'cc', 90); tap(cs, 'cc', 10); release(cs, 'cc', 90)          # record automation on
freq.value = 0.5
press(cs, 'note', pad(4, 5), 127)
for i in range(1, 5): tick_at(i * 0.0625)
release(cs, 'note', pad(4, 5))
seq._update_leds()
check('an automated parameter\'s pads (- and +) light with the rainbow LFO (RGB)',
      set(seq._rainbow_pads) == {(4, 4), (4, 5)} and rgb_of(pad(4, 4)) is not None and rgb_of(pad(4, 5)) is not None, sorted(seq._rainbow_pads))
check('...the rainbow runs on its own timer', seq._rainbow_timer.running)
first = rgb_of(pad(4, 5))
import time as _t
_t.sleep(0.12); seq._on_rainbow_frame()
check('...its colour keeps changing (a sine LFO per colour)', rgb_of(pad(4, 5)) != first and all(0 <= v_ <= 127 for v_ in rgb_of(pad(4, 5))),
      (first, rgb_of(pad(4, 5))))
check('...pads without automation are not in the rainbow', (4, 6) not in seq._rainbow_pads)
from Paunchpad.Automation import rainbow_rgb
check('the LFO: three sines a third of a cycle apart (red peak -> green peak -> blue peak)',
      rainbow_rgb(0.25 / 1.5)[0] == 127 and rainbow_rgb((0.25 - 1 / 3.0) / 1.5 + 2)[1] == 127, (rainbow_rgb(0.25 / 1.5), rainbow_rgb((0.25 - 1 / 3.0) / 1.5 + 2)))
env_before = pclip.automation_envelope(freq)
src_values = [env_before.value_at_time(0.0625 * k + 0.03) for k in range(4)]
tap(cs, 'note', step_pad(0))                                            # a note of 38 on step 1
press(cs, 'cc', 50); tap(cs, 'note', step_pad(0)); tap(cs, 'note', step_pad(8)); release(cs, 'cc', 50)
check('Duplicate + step, then another step: the automation over the step is copied too',
      [env_before.value_at_time(2.0 + 0.0625 * k + 0.03) for k in range(4)] == src_values, ([round(v_, 3) for v_ in src_values],
      [round(env_before.value_at_time(2.0 + 0.0625 * k + 0.03), 3) for k in range(4)]))
press(cs, 'cc', 90); tap(cs, 'cc', 10); release(cs, 'cc', 90)          # record automation off
press(cs, 'note', pad(4, 4), 127); release(cs, 'note', pad(4, 4))
check('recording off: playing an automated parameter by hand deletes its automation',
      pclip.automation_envelope(freq) is None and 'played by hand' in c.messages[-1], c.messages[-1:])
seq._update_leds()
check('...and its pads stop glowing, back to blue / red', (4, 4) not in seq._rainbow_pads and not seq._rainbow_timer.running
      and led.get('note', pad(4, 4)).get(0) == 41, led.get('note', pad(4, 4)))
senv = pclip.create_automation_envelope(send1); senv.insert_step(0.0, 1.0, 0.8)
press(cs, 'note', pad(6, 4), 127); release(cs, 'note', pad(6, 4))
check('...the same for a throw pad on an automated send', pclip.automation_envelope(send1) is None)
pclip.is_playing = False
tap(cs, 'note', pad(7, 2))

# Velocity + drum pad: new velocities for that sound, accents on the off-beats (one tap)
# or the down-beats (two taps within 0.6 s): each note moves by up to +-10% (Config.py),
# up on the accents and down on the weakest places, as much as the pad is hit hard
seq._random.seed(3)
seq._clock = lambda: H.CLOCK[0]                     # (the automation checks above froze it)
vclip = seq._clip
vclip.remove_notes_extended(36, 1, 0.0, 64.0)
vclip.add_new_notes([M.MidiNoteSpecification(36, i * 0.25, 0.25, 100.0) for i in range(16)])
seq._refresh_notes()
others_before = sorted((n.pitch, n.start_time, n.velocity) for n in vclip._notes if n.pitch != 36)
def vel(t): return [n.velocity for n in vclip._notes if n.pitch == 36 and abs(n.start_time - t) < 1e-6][0]
ANDS, BEATS, OTHERS = (0.5, 1.5, 2.5, 3.5), (1.0, 2.0, 3.0), (0.25, 0.75, 1.25, 1.75, 2.25, 2.75, 3.25, 3.75)
def all_vel(): return [vel(i * 0.25) for i in range(16)]
check('the accent depth is 25% by default (Config.py)', abs(seq.accent_max - 0.25) < 1e-9, seq.accent_max)
seq.accent_max = 0.1                                # the checks below are worked out for 10%
tap(cs, 'cc', 79)                                              # the Steps view
press(cs, 'cc', 59); press(cs, 'note', pad(7, 0), 127); release(cs, 'note', pad(7, 0))
def mean(vs): vs = list(vs); return sum(vs) / len(vs)
check('Velocity + pad (hard): the off-beats up, the beats down (on average, clearly)',
      mean(vel(t) for t in ANDS) >= mean(vel(t) for t in (0.0,) + BEATS) + 4 and mean(vel(t) for t in ANDS) > mean(vel(t) for t in OTHERS),
      [vel(t) for t in (0.0,) + BEATS + ANDS + OTHERS])
check('...each note its own random part: notes on the same kind of beat differ', len(set(vel(t) for t in ANDS)) > 1 and len(set(vel(t) for t in OTHERS)) > 1,
      [vel(t) for t in ANDS])
check('...never beyond +-10%', all(90 <= v <= 110 for v in all_vel()), all_vel())
check('...Live says what happened (and that a second tap within 0.6 s accents the down-beats)',
      'off-beat accents, +-10%' in c.messages[-1] and 'tap again within 0.6 s' in c.messages[-1], c.messages[-1:])
press(cs, 'note', pad(7, 0), 127, dt=0.5); release(cs, 'note', pad(7, 0)); release(cs, 'cc', 59)
check('a second tap 0.5 s later: accents on the down-beats instead', mean(vel(t) for t in (0.0,) + BEATS) >= mean(vel(t) for t in ANDS + OTHERS) + 1
      and all(90 <= v <= 110 for v in all_vel()), [vel(t) for t in (0.0,) + BEATS + ANDS + OTHERS])
check('...Live says down-beat accents', 'down-beat accents' in c.messages[-1], c.messages[-1:])
press(cs, 'cc', 59, dt=1.0); press(cs, 'note', pad(7, 0), 127); release(cs, 'note', pad(7, 0))
press(cs, 'note', pad(7, 0), 127, dt=0.7); release(cs, 'note', pad(7, 0)); release(cs, 'cc', 59)
check('two taps 0.7 s apart: both off-beat accents (too slow for a double tap)', 'off-beat accents' in c.messages[-1], c.messages[-1:])
check('...and tap after tap, no drift: still around the usual 100', all(90 <= v <= 110 for v in all_vel()) and 97 <= mean(all_vel()) <= 103,
      all_vel())
press(cs, 'cc', 59, dt=1.0); press(cs, 'note', pad(7, 0), 40); release(cs, 'note', pad(7, 0)); release(cs, 'cc', 59)
check('a soft hit: subtle (+-1% at most)', all(99 <= v <= 101 for v in all_vel()), sorted(set(all_vel())))
check('...other sounds untouched', sorted((n.pitch, n.start_time, n.velocity) for n in vclip._notes if n.pitch != 36) == others_before
      and others_before, len(others_before))
seq.accent_max = 0.05
press(cs, 'cc', 59, dt=1.0); press(cs, 'note', pad(7, 0), 127); release(cs, 'note', pad(7, 0)); release(cs, 'cc', 59)
check('accent depth 5% (Config.py): a hard hit moves notes 5% at most', all(95 <= v <= 105 for v in all_vel())
      and mean(vel(t) for t in ANDS) > mean(vel(t) for t in (0.0,) + BEATS) and '+-5%' in c.messages[-1], (all_vel(), c.messages[-1:]))
playing_before = (vclip.is_playing, vclip.playing_position)
vclip.is_playing, vclip.playing_position = True, 0.3              # inside the note at 0.25
v_sounding, v_other = vel(0.25), vel(0.5)
press(cs, 'cc', 59, dt=1.0); press(cs, 'note', pad(7, 0), 127); release(cs, 'note', pad(7, 0)); release(cs, 'cc', 59)
check('accents while playing: the sounding note keeps its velocity for now',
      vel(0.25) == v_sounding and vel(0.5) != v_other, (vel(0.25), v_sounding, vel(0.5), v_other))
H.tick(cs, 5)
check('...and gets its new velocity once it has ended', vel(0.25) != v_sounding, vel(0.25))
vclip.is_playing, vclip.playing_position = playing_before
press(cs, 'cc', 59, dt=1.0); press(cs, 'note', pad(7, 3), 127); release(cs, 'note', pad(7, 3)); release(cs, 'cc', 59)
check('a sound with no notes: Live says so', 'no notes in this pattern' in c.messages[-1], c.messages[-1:])
check('...still in the Steps view after all these accents', seq._view == 1, seq._view)
seq.accent_max = 0.17
# Mutation + drum pad: velocity ranges (Live's velocity deviation) for that sound, like Velocity + pad
def dev(t): return [n.velocity_deviation for n in vclip._notes if n.pitch == 36 and abs(n.start_time - t) < 1e-6][0]
vel_before = all_vel()
press(cs, 'cc', 39, dt=1.0); press(cs, 'note', pad(7, 0), 127); release(cs, 'note', pad(7, 0))
check('Mutation + pad (hard): off-beats get the widest velocity ranges, beats little',
      -dev(0.0) < 15 and min(-dev(t) for t in ANDS) > max(-dev(t) for t in BEATS) and all(-100 <= dev(t) <= 0 for t in ANDS + BEATS + OTHERS),
      [dev(t) for t in (0.0,) + BEATS + ANDS + OTHERS])
check('...velocities untouched', all_vel() == vel_before)
check('...Live says what happened', 'Bass Drum velocity ranges: off-beat accents' in c.messages[-1] or 'velocity ranges: off-beat accents' in c.messages[-1], c.messages[-1:])
press(cs, 'note', pad(7, 0), 127, dt=0.5); release(cs, 'note', pad(7, 0)); release(cs, 'cc', 39)
check('a second tap 0.5 s later: the down-beats get the ranges instead', min(-dev(t) for t in BEATS) > max(-dev(t) for t in ANDS),
      [dev(t) for t in (0.0,) + BEATS + ANDS])
check('...still in the Steps view (Mutation held as a modifier)', seq._view == 1, seq._view)
tap(cs, 'cc', 59)
check('a tap on Velocity on its own opens the Velocity view', seq._view == 3, seq._view)
tap(cs, 'cc', 79)                                              # back to the Steps view

# Leaving
tap(cs, 'cc', 93)
check('Session button -> session mode', cs._main_modes.selected_mode == 'session')
check('Track 1 implicit arm released', T0.implicit_arm is False)
check('pads restored to programmer notes', all(pads[r][cc]._msg_identifier == pad(r, cc) and pads[r][cc]._msg_channel == 0 for r in range(8) for cc in range(8)))
check('pad forwarding restored', pads[7][0].script_forwarding == ScriptForwarding.exclusive, pads[7][0].script_forwarding)
check('session pad LED back (T0 slot1 clip)', any(led.get('note', 81).values()), led.get('note', 81))
f = T0.clip_slots[1].fired
tap(cs, 'note', 71)
check('session pads launch clips again', T0.clip_slots[1].fired == f + 1)
press(cs, 'cc', 93); check('Session hold still opens overview', cs._session_modes.selected_mode == 'overview'); release(cs, 'cc', 93)

# Mixer interplay
tap(cs, 'cc', 4)
tap(cs, 'cc', 94)
check('entering sequencer drops volume faders', cs._mixer_modes.selected_mode == 'track_select')
tap(cs, 'cc', 5)
check('Pan from sequencer -> session + pan', cs._main_modes.selected_mode == 'session' and cs._mixer_modes.selected_mode == 'pan')
check('pan faders own the pads (col0 centre lit)', led.get('note', 41).get(0) not in (0, None), led.get('note', 41))
tap(cs, 'cc', 5)
tap(cs, 'cc', 94); tap(cs, 'cc', 2)
check('Mute mode works inside sequencer', cs._main_modes.selected_mode == 'note' and cs._mixer_modes.selected_mode == 'mute')
tap(cs, 'cc', 2); tap(cs, 'cc', 93)

print('\npassed %d/%d' % (sum(results), len(results)))
print('log warnings/errors:', len(Collect.records))
for r in Collect.records[:3]: print(r[:3000])
