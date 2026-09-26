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

print('\npassed %d/%d' % (sum(results), len(results)))
print('log warnings/errors:', len(Collect.records))
for r in Collect.records[:3]: print(r[:3000])
