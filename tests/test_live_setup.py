# The live setup: five independent sequencers on the top-row buttons.
import logging
import harness as H, mock_live as M
from harness import tap, press, release

class Collect(logging.Handler):
    records = []
    def emit(self, r): self.records.append(self.format(r))
h = Collect(); h.setLevel(logging.WARNING); logging.getLogger().addHandler(h)
results = []
def check(name, cond, detail=''):
    results.append(bool(cond)); print('%s %-66s %s' % ('PASS' if cond else 'FAIL', name, detail))

cs, song, c = H.make()
led = H.Led(c)
T = song.tracks
for i in (0, 1):
    T[i].devices = (M.DrumRack(T[i], set(range(36, 44))),)
def pad(row, col): return (8 - row) * 10 + col + 1
def step_pad(i): return pad(i // 8, i % 8)
BUTTONS = ((94, 'note', 0), (95, 'chord', 1), (96, 'custom', 2), (97, 'sequencer', 3), (98, 'projects', 4))

for cc, mode, index in BUTTONS:
    tap(cs, 'cc', cc)
    comp = cs._drum_sequencers.get(mode) or cs._melodic_sequencers.get(mode)
    check('%-9s button -> its sequencer on Track %d (selected in Live)' % (mode, index + 1),
          cs._main_modes.selected_mode == mode and comp._track is T[index] and song.view.selected_track is T[index],
          (cs._main_modes.selected_mode, comp._track, song.view.selected_track))
    check('%-9s LED on, the others dim' % mode,
          [led.get('cc', b).get(0) for b, _, _ in BUTTONS] == [3 if b == cc else 1 for b, _, _ in BUTTONS])

check('two drum and three melodic sequencers',
      sorted(cs._drum_sequencers) == ['chord', 'note'] and sorted(cs._melodic_sequencers) == ['custom', 'projects', 'sequencer'])

# Drum A and drum B write to their own tracks
tap(cs, 'cc', 94); tap(cs, 'note', pad(7, 0)); tap(cs, 'note', step_pad(0))
tap(cs, 'cc', 95); tap(cs, 'note', pad(7, 2)); tap(cs, 'note', step_pad(4))
def pitches(track): return sorted((n.start_time, n.pitch) for n in track.clip_slots[0].clip._notes)
check('drum A (Note) wrote C1 on Track 1 only', pitches(T[0]) == [(0.0, 36)], pitches(T[0]))
check('drum B (Chord) wrote D1 on Track 2 only', pitches(T[1]) == [(1.0, 38)], pitches(T[1]))
check('drum B arms Track 2, not Track 1', T[1].implicit_arm and not T[0].implicit_arm)
tap(cs, 'cc', 94)
check('back on drum A: Track 1 armed, Track 2 not', T[0].implicit_arm and not T[1].implicit_arm)

# Melodic A/B/C write to their own tracks' clips
for cc, index in ((96, 2), (97, 3), (98, 4)):
    tap(cs, 'cc', cc)
    song.view.highlighted_clip_slot = T[index].clip_slots[0]
    cs._task_group.update(0.1); cs._task_group.update(0.1); cs._task_group.update(0.1)
    tap(cs, 'note', pad(6, index))                      # C3 on step index+1
for cc, index in ((96, 2), (97, 3), (98, 4)):
    notes = sorted((n.start_time, n.pitch) for n in T[index].clip_slots[0].clip._notes if n.pitch == 60)
    check('melodic on Track %d wrote only its own note' % (index + 1), notes == [(index * 0.25, 60)], notes)

# Locks are independent
tap(cs, 'cc', 97)
song.view.selected_track = T[6]                          # relock melodic B to Track 7
check('relocking melodic B (Sequencer) to Track 7', cs._melodic_sequencers['sequencer']._track is T[6])
tap(cs, 'cc', 96)
check('melodic A (Custom) still on Track 3', cs._melodic_sequencers['custom']._track is T[2] and song.view.selected_track is T[2])
tap(cs, 'cc', 98)
check('melodic C (Projects) still on Track 5', cs._melodic_sequencers['projects']._track is T[4])
tap(cs, 'cc', 97)
check('melodic B comes back on Track 7', song.view.selected_track is T[6])

# A default track that isn't MIDI: fall back to the selected track
cs2, song2, c2 = H.make()
object.__setattr__(song2.tracks[4], 'has_midi_input', False)
song2.view.selected_track = song2.tracks[7]
tap(cs2, 'cc', 98)
check('Projects with an audio Track 5: locks to the selected MIDI track instead', cs2._melodic_sequencers['projects']._track is song2.tracks[7])

# Grid faders and sequencers still exclude each other; Session returns to clips
tap(cs, 'cc', 4)
check('Volume from a sequencer -> session + faders', cs._main_modes.selected_mode == 'session' and cs._mixer_modes.selected_mode == 'volume')
tap(cs, 'cc', 95)
check('a sequencer drops the faders', cs._mixer_modes.selected_mode == 'track_select')
tap(cs, 'cc', 93)
check('Session -> clips', cs._main_modes.selected_mode == 'session')
H.rebuild(cs)
reachable = set(id(v) for v in cs._forwarding_registry.values())
check('all top-row buttons reachable', all(id(b) in reachable for b in (cs._elements.note_mode_button, cs._elements.chord_mode_button,
      cs._elements.custom_mode_button, cs._elements.sequencer_mode_button, cs._elements.projects_button)))

# Each sequencer follows the clip playing on its track
drum = cs._drum_sequencers['note']
tap(cs, 'cc', 94)
T[0].playing_slot_index = 1
check('drum: a clip starting on its track becomes the pattern shown', drum._pattern_index == 1 and drum._clip is T[0].clip_slots[1].clip, drum._pattern_index)
T[0].playing_slot_index = -1
check('drum: the track stops -> the last clip stays', drum._pattern_index == 1)
drum._pattern_index = 0; drum._update_clip()   # picked by hand
check('drum: a pattern picked by hand stays while nothing new starts', drum._pattern_index == 0)
T[0].playing_slot_index = 1
check('drum: ...until the next clip starts', drum._pattern_index == 1)
T[1].playing_slot_index = 0
check('drum: clips on other tracks are ignored', drum._pattern_index == 1)
tap(cs, 'cc', 93)
T[0].playing_slot_index = 0
check('drum: follows in the background too', drum._pattern_index == 0 and drum._clip is T[0].clip_slots[0].clip)
T[0].playing_slot_index = -1

mel = cs._melodic_sequencers['custom']
tap(cs, 'cc', 96)
T[2].playing_slot_index = 2
check('melodic: a clip starting on its track is edited', mel._locked_slot is T[2].clip_slots[2] and mel._clip is T[2].clip_slots[2].clip)
check('melodic: ...and highlighted in Live', song.view.highlighted_clip_slot is T[2].clip_slots[2], song.view.highlighted_clip_slot)
check('melodic: still on its track', mel._track is T[2])
T[2].playing_slot_index = -1
check('melodic: the track stops -> the last clip stays', mel._locked_slot is T[2].clip_slots[2])
T[3].playing_slot_index = 0
check('melodic: clips on other tracks are ignored', mel._locked_slot is T[2].clip_slots[2])
tap(cs, 'cc', 93)
T[2].playing_slot_index = 1
check('melodic: follows in the background too', mel._locked_slot is T[2].clip_slots[1])
tap(cs, 'cc', 96)
check('melodic: back in it, that clip is highlighted in Live', song.view.highlighted_clip_slot is T[2].clip_slots[1])
T[2].playing_slot_index = -1; T[3].playing_slot_index = -1
tap(cs, 'cc', 93)

# Track locks are saved in the Set
tap(cs, 'cc', 94); song.view.selected_track = T[6]
check('selecting a track in drum A: the sequencer moves to it at once', cs._drum_sequencers['note']._track is T[6])
H.tick(cs, 2)
check('...and the arm follows right after (not inside Live\'s notification)', T[6].implicit_arm and not any(t.implicit_arm for t in T[:6]),
      [t.name for t in T if t.implicit_arm])
tap(cs, 'cc', 97); song.view.selected_track = T[7]
tap(cs, 'cc', 93)
check('locks saved as tags on the tracks', T[6].get_data('paunchpad_sequencers', '') == 'note' and T[7].get_data('paunchpad_sequencers', '') == 'sequencer',
      (T[6].get_data('paunchpad_sequencers', ''), T[7].get_data('paunchpad_sequencers', '')))
tap(cs, 'cc', 94); song.view.selected_track = T[8]; tap(cs, 'cc', 93)
check('relocking moves the tag', T[6].get_data('paunchpad_sequencers', '') == '' and T[8].get_data('paunchpad_sequencers', '') == 'note')
song.tracks = (T[8],) + tuple(t for t in T if t is not T[8])   # move the track to the front
cs.disconnect()
cs, _, c = H.make(song=song)
tap(cs, 'cc', 94)
check('reopening the Set: drum sequencer back on its saved track (moved to the front)', cs._drum_sequencers['note']._track is T[8], cs._drum_sequencers['note']._track)
tap(cs, 'cc', 97)
check('reopening the Set: melodic sequencer back on its saved track', cs._melodic_sequencers['sequencer']._track is T[7], cs._melodic_sequencers['sequencer']._track)
tap(cs, 'cc', 95)
check('sequencers without a saved lock use their default track', cs._drum_sequencers['chord']._track is song.tracks[1])
tap(cs, 'cc', 93)

# Moving a track never hands a sequencer to another track (even its default one)
cs.disconnect()
song2 = M.Song()
cs, _, c = H.make(song=song2)
U = song2.tracks
tap(cs, 'cc', 94); tap(cs, 'cc', 97); tap(cs, 'cc', 93)
song2.tracks = (U[1], U[2], U[0]) + tuple(U[3:])            # move Track 1 to position 3, in Session
check('moving its default track: drum A stays on it (was: jumped to the new Track 1)', cs._drum_sequencers['note']._track is U[0],
      cs._drum_sequencers['note']._track)
H.tick(cs, 3)
check('moving tracks saves the sequencers\' locks in the Set (it is modified anyway)',
      U[0].get_data('paunchpad_sequencers', '') == 'note' and U[3].get_data('paunchpad_sequencers', '') == 'sequencer',
      [(t.name, t.get_data('paunchpad_sequencers', '')) for t in song2.tracks if t.get_data('paunchpad_sequencers', '')])
cs.disconnect()
cs, _, c = H.make(song=song2)
tap(cs, 'cc', 94)
check('reopening after the move: drum A on its track', cs._drum_sequencers['note']._track is U[0], cs._drum_sequencers['note']._track)
tap(cs, 'cc', 97)
check('reopening after the move: melodic B on its track', cs._melodic_sequencers['sequencer']._track is U[3])
tap(cs, 'cc', 93)

# Changing the key in a melodic sequencer moves the playing clips' notes to it
from Paunchpad.Melodic import remap_pitch
MAJOR, MINOR, PENTA = (0, 2, 4, 5, 7, 9, 11), (0, 2, 3, 5, 7, 8, 10), (0, 2, 4, 7, 9)
check('remap: C major -> D major moves every note up a tone', [remap_pitch(p_, 0, MAJOR, 2, MAJOR) for p_ in (60, 64, 67, 61)] == [62, 66, 69, 63])
check('remap: C major -> B major goes down a semitone (nearest)', remap_pitch(60, 0, MAJOR, 11, MAJOR) == 59)
# Going round the keys never drifts (the roots changed on the evening of 13/11: E G C D G C D G ... back to E)
from Paunchpad.Melodic import root_offset
def walk(pitches, roots, anchor):
    for a, b in zip(roots, roots[1:]):
        pitches = [remap_pitch(p_, a, MAJOR, b, MAJOR, anchor) for p_ in pitches]
    return pitches
tour = [4, 7, 0, 2, 7, 0, 2, 7, 0, 2, 4]
check('round the keys E G C D G C D G C D E: back on E, the same notes (no octave drift)', walk([64, 67, 71], tour, 4) == [64, 67, 71],
      walk([64, 67, 71], tour, 4))
check('...without the anchor they used to climb', walk([64, 67, 71], tour, None) != [64, 67, 71])
check('...every key one place around the anchor: from C, D is +2 and A is -3, not +9', root_offset(2, 0) == 2 and root_offset(9, 0) == -3)
check('...any path to D gives the same notes', walk([60], [0, 2], 0) == walk([60], [0, 7, 5, 11, 2], 0) == [62],
      (walk([60], [0, 2], 0), walk([60], [0, 7, 5, 11, 2], 0)))
check('remap: C major -> C minor by scale step (E -> Eb, A -> Ab, C/D/G stay)',
      [remap_pitch(p_, 0, MAJOR, 0, MINOR) for p_ in (60, 62, 64, 67, 69, 72)] == [60, 62, 63, 67, 68, 72])
check('remap: a note outside the scale keeps its distance from the step below (C# -> C#)', remap_pitch(61, 0, MAJOR, 0, MINOR) == 61)
check('remap: C major -> C pentatonic (5 notes): degrees spread, still in the scale',
      all((remap_pitch(p_, 0, MAJOR, 0, PENTA) % 12) in PENTA for p_ in (60, 62, 64, 65, 67, 69, 71)))

S = song2
V = S.tracks
def clip_on(track, slot, pitches):
    cl = track.clip_slots[slot].clip
    for n in list(cl._notes): cl.remove_notes_by_id([n.note_id])
    cl.add_new_notes(tuple(M.MidiNoteSpecification(p_, i * 0.5, 0.25, 100) for i, p_ in enumerate(pitches)))
    return cl
S.root_note = 0; S.scale_name = 'Major'; S.scale_intervals = MAJOR; S.scale_mode = True
a_track = cs._melodic_sequencers['custom']._track or V[2]
tap(cs, 'cc', 96); tap(cs, 'cc', 97); tap(cs, 'cc', 93)          # open melodic A and B once
ta, tb = cs._melodic_sequencers['custom']._track, cs._melodic_sequencers['sequencer']._track
playing_a, playing_b, idle_a = clip_on(ta, 0, [60, 64, 67]), clip_on(tb, 1, [48, 55]), clip_on(ta, 1, [60, 62])
ta.playing_slot_index = 0; tb.playing_slot_index = 1
def pitches(cl): return [n.pitch for n in sorted(cl._notes, key=lambda n: n.start_time)]
tap(cs, 'cc', 96); tap(cs, 'cc', 69)                                # melodic A, Pattern Settings
tap(cs, 'note', pad(6, 1))                                           # root D (white key 2)
check('root C -> D in melodic A: its playing clip moves up a tone', pitches(playing_a) == [62, 66, 69], pitches(playing_a))
check('...melodic B\'s playing clip too (all melodic sequencers share the key)', pitches(playing_b) == [50, 57], pitches(playing_b))
check('...a clip that isn\'t playing is left alone', pitches(idle_a) == [60, 62], pitches(idle_a))
check('...Live says the new key and what moved, in one message', 'root D' in c.messages[-1] and 'clip(s) moved' in c.messages[-1], c.messages[-3:])
tap(cs, 'note', pad(7, 1))                                           # scale Minor
check('scale Major -> Minor: notes move by scale step (F# -> F, A stays... D minor)', pitches(playing_a) == [62, 65, 69], pitches(playing_a))
H.tick(cs, 2)
check('the shared key is kept in the Set (D Minor)', cs._key_settings.key == (2, 'Minor', True), cs._key_settings.key)
tap(cs, 'cc', 97)                                                    # melodic B: Live 12 shows its clip's own key
S.view.detail_clip = playing_b; S.root_note = 0; S.scale_name = 'Major'
H.tick(cs, 2)
check('opening melodic B, whose clip has its own key (C Major): the shared key is put back (D Minor)',
      (S.root_note, S.scale_name, S.scale_mode) == (2, 'Minor', True), (S.root_note, S.scale_name, S.scale_mode))
S.root_note = 5
H.tick(cs, 2)
check('the key changed in Live (same clip): it becomes the shared key', cs._key_settings.key == (5, 'Minor', True), cs._key_settings.key)
S.root_note = 2
H.tick(cs, 2)
tap(cs, 'cc', 96)
if cs._melodic_sequencers['custom']._view != 2: tap(cs, 'cc', 69)   # back to melodic A's Pattern Settings
tap(cs, 'note', pad(7, 1))                                           # same scale again: Scale mode off
check('tapping the selected scale again (Scale mode off) doesn\'t transpose', pitches(playing_a) == [62, 65, 69])
S.root_note = 0; S.scale_name = 'Major'; S.scale_intervals = MAJOR; S.scale_mode = True
ta.playing_slot_index = -1; tb.playing_slot_index = -1
tap(cs, 'cc', 69); tap(cs, 'cc', 93)

# Each melodic sequencer its own key (Pattern Settings, the pad at the end of the black keys)
import json
from novation.colors import Rgb
playing_a, playing_b = clip_on(ta, 0, [60, 64, 67]), clip_on(tb, 1, [48, 55])
ta.playing_slot_index = 0; tb.playing_slot_index = 1
mel_a, mel_b = cs._melodic_sequencers['custom'], cs._melodic_sequencers['sequencer']
led2 = H.Led(c)                                                     # (this instance's LEDs)
tap(cs, 'cc', 96); tap(cs, 'cc', 69)                                # melodic A, Pattern Settings
check('key sharing pad: green = one key for all melodic sequencers (the default, Config.py SHARED_KEY)',
      cs._key_settings.shared and led2.get('note', pad(5, 7)).get(0) == Rgb.GREEN.midi_value, led2.get('note', pad(5, 7)))
tap(cs, 'note', pad(5, 7))
check('tap it: each melodic sequencer has its own key (pad dim, Live says so)', not cs._key_settings.shared
      and led2.get('note', pad(5, 7)).get(0) == Rgb.DARK_GREY.midi_value and 'its own key' in c.messages[-1], c.messages[-1:])
tap(cs, 'note', pad(6, 1))                                           # root D in melodic A only
check('own keys: root D in melodic A moves only its playing clip', pitches(playing_a) == [62, 66, 69] and pitches(playing_b) == [48, 55],
      (pitches(playing_a), pitches(playing_b)))
check('...Live\'s key and melodic B\'s stay C', S.root_note == 0 and mel_a._root_note() == 2 and mel_b._root_note() == 0,
      (S.root_note, mel_a._root_note(), mel_b._root_note()))
tap(cs, 'note', pad(7, 1))                                           # Minor, melodic A only
check('...a scale too: melodic A in D minor, Live and melodic B still major', pitches(playing_a) == [62, 65, 69] and S.scale_name == 'Major'
      and mel_a._song_scale() == MINOR and mel_b._song_scale() == MAJOR, (pitches(playing_a), S.scale_name))
check('...melodic A\'s key is saved on its track', json.loads(ta.get_data('paunchpad_key', '')) == {'root': 2, 'scale': 'Minor', 'on': True},
      ta.get_data('paunchpad_key', ''))
check('...and the choice (own keys) is saved in the Set', S.get_data('paunchpad_shared_key', None) is False)
check('...the grid of melodic A shows D minor (bottom row a D)', mel_a._row_pitches()[0] % 12 == 2, mel_a._row_pitches()[:1])
tap(cs, 'note', pad(5, 7))
check('tap it again: one key again (Live\'s, C major) for all', cs._key_settings.shared and mel_a._root_note() == 0 and mel_a._song_scale() == MAJOR)
tap(cs, 'note', pad(6, 1)); tap(cs, 'note', pad(6, 0))               # D then back to C, shared
check('...shared again: a key change moves both playing clips', pitches(playing_b) == [48, 55] and S.root_note == 0)
ta.playing_slot_index = -1; tb.playing_slot_index = -1
tap(cs, 'cc', 69); tap(cs, 'cc', 93)

# The grid moves with the notes: C -> B puts B2 (not B3) on the bottom row
S.root_note = 0; S.scale_name = 'Major'; S.scale_mode = True
ta.playing_slot_index = 0
clip_on(ta, 0, [60])
tap(cs, 'cc', 96); mel_a = cs._melodic_sequencers['custom']
mel_a._row_offset = None; mel_a._update_leds()
tap(cs, 'cc', 69)
tap(cs, 'note', pad(6, 6))                                           # root B
check('root C -> B: the playing C3 moves down to B2, and so does the bottom row (was B3, an octave above)',
      pitches(playing_a) == [59] and mel_a._row_pitches()[0] == 59, (pitches(playing_a), mel_a._row_pitches()[:1]))
tap(cs, 'note', pad(6, 0))                                           # back to C
check('...and back to C: both return to C3', pitches(playing_a) == [60] and mel_a._row_pitches()[0] == 60, (pitches(playing_a), mel_a._row_pitches()[:1]))
tap(cs, 'cc', 69); tap(cs, 'cc', 93)
ta.playing_slot_index = -1

# Several scale changes in a row each move the notes, even while Live's
# scale_intervals still holds the previous scale (the scale is read by name)
S.root_note = 0; S.scale_name = 'Major'; S.scale_intervals = MAJOR; S.scale_mode = True
object.__setattr__(S, '_stale_intervals', True)
ta.playing_slot_index = 0
clip_on(ta, 0, [60, 62, 64, 65, 67, 69, 71])
tap(cs, 'cc', 96); tap(cs, 'cc', 69)
seen = []
for col, name in ((1, 'Minor'), (2, 'Dorian'), (5, 'Phrygian'), (0, 'Major'), (1, 'Minor')):
    tap(cs, 'note', pad(7, col))
    seen.append((name, S.scale_name, S.scale_mode, pitches(playing_a)))
expect = [[60, 62, 63, 65, 67, 68, 70], [60, 62, 63, 65, 67, 69, 70], [60, 61, 63, 65, 67, 68, 70],
          [60, 62, 64, 65, 67, 69, 71], [60, 62, 63, 65, 67, 68, 70]]
check('scale pads pressed one after another: each one changes the scale and moves the notes',
      [x[3] for x in seen] == expect and all(x[1] == x[0] and x[2] for x in seen), seen)
tap(cs, 'note', pad(7, 1))
check('...and the selected scale pressed again still switches Scale mode off (no move)',
      S.scale_mode is False and pitches(playing_a) == expect[-1], (S.scale_mode, pitches(playing_a)))
object.__setattr__(S, '_stale_intervals', False)
S.scale_name = 'Major'; S.scale_mode = True
tap(cs, 'cc', 69); tap(cs, 'cc', 93)
ta.playing_slot_index = -1

# A clip whose notes are all off the rows shown: the rows move to them; the
# arrows show notes above / below; notes outside the scale are flagged
S.root_note = 0; S.scale_name = 'Major'; S.scale_mode = True
mel_a = cs._melodic_sequencers['custom']
tap(cs, 'cc', 96)
if mel_a._view != 1: tap(cs, 'cc', 79)                          # Steps view (the note grid)
mel_a._row_offset = None; mel_a._update_leds()                  # rows from C3
bass = clip_on(ta, 1, [36, 40, 43])                              # C1, E1, G1
ta.playing_slot_index = 1                                        # it starts playing: the sequencer shows it
check('a clip with all its notes below the rows: the rows move down to them (C1 at the bottom)',
      mel_a._clip is bass and mel_a._row_pitches()[0] == 36, (mel_a._clip, mel_a._row_pitches()[:1]))
from novation.colors import Rgb
bass.add_new_notes((M.MidiNoteSpecification(72, 0.25, 0.25, 100),))  # C4, far above
bass.flush_notes(); H.tick(cs, 2)
led_now = H.Led(c)                                               # (this script instance's LEDs)
check('notes above the rows: Up lights white', led_now.get('cc', 80).get(0) == Rgb.WHITE.midi_value, led_now.get('cc', 80))
check('...no notes below: Down stays normal', led_now.get('cc', 70).get(0) != Rgb.WHITE.midi_value, led_now.get('cc', 70))
msgs = len(c.messages)
ta.playing_slot_index = -1
odd = clip_on(ta, 0, [61, 63, 60])                               # C#3 and D#3: not in C major
ta.playing_slot_index = 0
check('a clip with notes outside the scale: Live says how many are hidden, and how to show them',
      any('2 note(s) of this clip are outside the scale' in m for m in c.messages[msgs:]), c.messages[msgs:])
ta.playing_slot_index = -1
tap(cs, 'cc', 93)

# ...including sequencers not opened since the script loaded
cs.disconnect()
song3 = M.Song()
cs, _, c = H.make(song=song3)
W = song3.tracks
fresh = [clip_on(W[i], 0, [60, 64]) for i in (2, 3, 4)]
for i in (2, 3, 4): W[i].playing_slot_index = 0
tap(cs, 'cc', 96); tap(cs, 'cc', 69); tap(cs, 'note', pad(6, 1))    # only melodic A opened; root D
check('key change right after loading: all three melodic sequencers\' playing clips move (not only the one open)',
      [pitches(cl) for cl in fresh] == [[62, 66]] * 3, [pitches(cl) for cl in fresh])
tap(cs, 'cc', 69); tap(cs, 'cc', 93)

print('\npassed %d/%d' % (sum(results), len(results)))
print('log warnings/errors:', len(Collect.records))
for r in Collect.records[:3]: print(r[:3000])
