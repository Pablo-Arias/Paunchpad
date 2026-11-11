# Note mode (Shift + Note), after the LPP MK3's Note Mode.
import logging
import harness as H, mock_live as M
from harness import tap, press, release

class Collect(logging.Handler):
    records = []
    def emit(self, r): self.records.append(self.format(r))
h = Collect(); h.setLevel(logging.WARNING); logging.getLogger().addHandler(h)
results = []
def check(name, cond, detail=''):
    results.append(bool(cond)); print('%s %-72s %s' % ('PASS' if cond else 'FAIL', name, detail))

cs, song, c = H.make()
led = H.Led(c)
T = song.tracks
nm = cs._note_mode
els = cs._elements.pads_raw
def pad(row, col): return (8 - row) * 10 + col + 1
def color(row, col): return led.get('note', pad(row, col)).get(0)
def routes(row): return [(e._msg_identifier, e._msg_channel) for e in els[row]]
SHIFT = 90
from novation.colors import Rgb
PURPLE, BLUE, GREEN, YELLOW = Rgb.PURPLE.midi_value, Rgb.BLUE.midi_value, Rgb.GREEN.midi_value, Rgb.YELLOW.midi_value

song.view.selected_track = T[2]
press(cs, 'cc', SHIFT); tap(cs, 'cc', 94); release(cs, 'cc', SHIFT); H.tick(cs, 2)
check('Shift + Note -> Note mode, Note button purple', cs._main_modes.selected_mode == 'note_mode' and led.get('cc', 94).get(0) == PURPLE, led.get('cc', 94))
check('plays the selected track, armed (hidden arm) while shown', nm._track is T[2] and T[2].implicit_arm and not T[2].arm)
check('Chromatic, overlap 5: bottom row C2..G2, next row starts a 4th up', [nm._pad_pitch(7, c_) for c_ in range(8)] == list(range(48, 56))
      and nm._pad_pitch(6, 0) == 53, [nm._pad_pitch(6, c_) for c_ in range(8)])
check('pads sound: translated to their note (off the pads\' own notes)', routes(7)[:3] == [(48, 1), (49, 1), (50, 1)], routes(7))
check('a note on two pads (overlap) takes a channel per copy', routes(7)[5][0] == routes(6)[0][0] == 53 and routes(7)[5][1] != routes(6)[0][1],
      (routes(7)[5], routes(6)[0]))
check('colours: root purple, scale notes blue, others blank (C major)', [color(7, c_) for c_ in range(8)] == [PURPLE, 0, BLUE, 0, BLUE, BLUE, 0, BLUE],
      [color(7, c_) for c_ in range(8)])
press(cs, 'note', pad(7, 1))
check('a pressed pad lights green', color(7, 1) == GREEN)
release(cs, 'note', pad(7, 1))
check('...and goes back when released', color(7, 1) == 0)

# Arrows
tap(cs, 'cc', 80)
check('Up: an octave up', nm._pad_pitch(7, 0) == 60 and routes(7)[0] == (60, 1), routes(7)[0])
tap(cs, 'cc', 70); tap(cs, 'cc', 70)
check('Down twice: two octaves down', nm._pad_pitch(7, 0) == 36)
tap(cs, 'cc', 92)
check('Right: a semitone up', nm._pad_pitch(7, 0) == 37 and c.messages and 'C#1' in c.messages[-1], c.messages[-1:])
tap(cs, 'cc', 91); tap(cs, 'cc', 80)
check('Left: a semitone down', nm._pad_pitch(7, 0) == 48)

# Settings: Shift + Note again
press(cs, 'cc', SHIFT); tap(cs, 'cc', 94); release(cs, 'cc', SHIFT)
check('Shift + Note again: settings page, pads silent', nm._settings and routes(7)[0] == (11, 0), routes(7)[0])
check('settings: Chromatic toggle dim red, overlap 5 bright orange', color(0, 0) == Rgb.RED_HALF.midi_value and color(7, 3) == Rgb.ORANGE.midi_value
      and color(7, 2) == Rgb.ORANGE_HALF.midi_value,
      (color(0, 0), [color(7, c_) for c_ in range(8)]))
tap(cs, 'note', pad(0, 0))
check('toggle -> Scale layout (bright green)', nm._in_key and color(0, 0) == GREEN, color(0, 0))
tap(cs, 'note', pad(2, 4))                                  # white key G
check('root keyboard sets Live\'s root note (G)', song.root_note == 7 and 'root G' in c.messages[-1], c.messages[-1:])
tap(cs, 'note', pad(3, 1))                                  # second scale: Minor
check('scale pads set Live\'s scale (Minor)', song.scale_name == 'Minor' and tuple(song.scale_intervals) == (0, 2, 3, 5, 7, 8, 10) or song.scale_name == 'Minor',
      (song.scale_name, song.scale_intervals))
tap(cs, 'note', pad(7, 7))
check('overlap row: Sequential', nm._overlap == 'sequential')
press(cs, 'cc', SHIFT); tap(cs, 'cc', 94); release(cs, 'cc', SHIFT)
check('Shift + Note again: back to playing', not nm._settings and routes(7)[0][1] == 1)
song.scale_intervals = (0, 2, 3, 5, 7, 8, 10)
scale_notes = [nm._pad_pitch(7, c_) for c_ in range(8)]
check('Scale layout, sequential: bottom row = G minor from G2, then the octave', scale_notes == [55, 57, 58, 60, 62, 63, 65, 67], scale_notes)
check('...next row continues an octave up (Circuit-style)', nm._pad_pitch(6, 0) == 67, nm._pad_pitch(6, 0))
check('Scale layout: every pad in key (root purple, others blue)', color(7, 0) == PURPLE and all(color(7, c_) == BLUE for c_ in range(1, 7)) and color(7, 7) == PURPLE,
      [color(7, c_) for c_ in range(8)])
tap(cs, 'cc', 92)
check('Scale layout: Right moves one scale step', [nm._pad_pitch(7, c_) for c_ in range(2)] == [57, 58], [nm._pad_pitch(7, c_) for c_ in range(8)])
tap(cs, 'cc', 91)
song.root_note = 0; song.scale_name = 'Major'; song.scale_intervals = (0, 2, 4, 5, 7, 9, 11)
press(cs, 'cc', SHIFT); tap(cs, 'cc', 94); release(cs, 'cc', SHIFT)
tap(cs, 'note', pad(0, 0)); tap(cs, 'note', pad(7, 3))       # back to Chromatic, overlap 5
press(cs, 'cc', SHIFT); tap(cs, 'cc', 94); release(cs, 'cc', SHIFT)

# Drum layout when the selected track has a Drum Rack
rack = M.DrumRack(T[3], set([36, 37, 38, 40, 52]))
T[3].devices = (rack,)
song.view.selected_track = T[3]
H.tick(cs, 2)
check('selecting another track: plays it, and the arm follows', nm._track is T[3] and T[3].implicit_arm and not T[2].implicit_arm)
check('a Drum Rack track gets the Drum layout: bottom-left 4x4 = notes 36-51', nm._pad_pitch(7, 0) == 36 and nm._pad_pitch(4, 3) == 51
      and nm._pad_pitch(7, 4) == 52 and nm._pad_pitch(3, 0) == 68, [nm._pad_pitch(7, c_) for c_ in range(8)])
check('filled drum pads yellow, empty dim, the selected one blue', color(7, 1) == YELLOW and color(7, 3) not in (0, YELLOW) and color(7, 0) == BLUE,
      [color(7, c_) for c_ in range(8)])
tap(cs, 'note', pad(7, 2))
check('pressing a drum pad selects it in the Drum Rack (blue)', rack.view.selected_drum_pad is rack.drum_pads[38] and color(7, 2) == BLUE)
tap(cs, 'cc', 80)
check('Drum layout: Up = 16 pads', nm._pad_pitch(7, 0) == 52)
tap(cs, 'cc', 91)
check('Drum layout: Left = 4 pads', nm._pad_pitch(7, 0) == 48)

# Leaving, and the other modes
tap(cs, 'cc', 93)
check('leaving Note mode removes the hidden arm', not T[3].implicit_arm and cs._main_modes.selected_mode == 'session')
check('the pads are back to launching clips (no translation)', routes(7)[0] == (11, 0), routes(7)[0])
press(cs, 'cc', SHIFT); tap(cs, 'cc', 94); release(cs, 'cc', SHIFT)
tap(cs, 'cc', 4)
check('Volume from Note mode -> session + faders', cs._main_modes.selected_mode == 'session' and cs._mixer_modes.selected_mode == 'volume')
press(cs, 'cc', SHIFT); tap(cs, 'cc', 94); release(cs, 'cc', SHIFT)
check('Note mode drops the faders', cs._mixer_modes.selected_mode == 'track_select')
tap(cs, 'cc', 94)
check('Note (no Shift) -> drum sequencer A', cs._main_modes.selected_mode == 'note')
tap(cs, 'cc', 93)

print('\npassed %d/%d' % (sum(results), len(results)))
print('log warnings/errors:', len(Collect.records))
for r in Collect.records[:3]: print(r[:3000])
