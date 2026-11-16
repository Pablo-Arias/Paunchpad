# The buttons below the pads open the sequencers (shipped Config.py: drum A / B
# on tracks 1-2, melodic A ... E on tracks 4-8), in Session mode and in the
# sequencers, while they select tracks.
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

from novation.util import get_midi_color_value_for_track
from Paunchpad.Faders import dimmed

cs, song, c = H.make(shipped=True)
T = song.tracks
led = H.Led(c)
def mode(): return cs._main_modes.selected_mode
def button(track): return 101 + track     # the button below column `track` (0 = first)
def color(track): return led.get('cc', button(track)).get(0)

tap(cs, 'cc', 93)
check('Session mode, track select', mode() == 'session' and cs._mixer_modes.selected_mode == 'track_select')
song.view.selected_track = T[2]; H.tick(cs)
full, dim = get_midi_color_value_for_track(T[0]), dimmed(get_midi_color_value_for_track(T[0]))
check('tracks with a sequencer: their colour, dimmed', color(0) == dim and color(1) == dimmed(get_midi_color_value_for_track(T[1]))
      and color(3) == dimmed(get_midi_color_value_for_track(T[3])), (color(0), dim))
check('...the selected track (3, no sequencer): its full colour', color(2) == get_midi_color_value_for_track(T[2]), color(2))
press(cs, 'cc', 90); tap(cs, 'cc', button(0)); release(cs, 'cc', 90)
check('Session: Shift + track 1 button only selects it, stays in Session', song.view.selected_track is T[0] and mode() == 'session',
      (song.view.selected_track.name, mode()))
check('...lit in full', color(0) == full, color(0))
tap(cs, 'cc', 93)
song.view.selected_track = T[2]; H.tick(cs)
tap(cs, 'cc', button(0))
check('Session: track 1 button selects track 1 and opens drum A at once', song.view.selected_track is T[0] and mode() == 'note',
      (song.view.selected_track.name, mode()))
tap(cs, 'cc', button(1))
check('in drum A: track 2 opens drum B at once', mode() == 'chord', mode())
check('...track 2 selected and lit in full, track 1 dimmed', song.view.selected_track is T[1]
      and color(1) == get_midi_color_value_for_track(T[1]) and color(0) == dim, (color(1), color(0)))
tap(cs, 'cc', button(3))
check('in drum B: track 4 opens melodic A', mode() == 'custom', mode())
tap(cs, 'cc', button(7))
check('in melodic A: track 8 opens melodic E', mode() == 'melodic_e', mode())
tap(cs, 'cc', button(2))
check('track 3 (no sequencer): selected, the sequencer stays', song.view.selected_track is T[2] and mode() == 'melodic_e',
      (song.view.selected_track.name, mode()))

# Record Arm / Mute ...: the buttons do that instead
tap(cs, 'cc', 1)
check('Record Arm on: in the sequencer still', cs._mixer_modes.selected_mode == 'arm' and mode() == 'melodic_e', mode())
was = T[4].arm
tap(cs, 'cc', button(4))
check('...track 5 button arms track 5, no sequencer opened', T[4].arm != was and mode() == 'melodic_e', (T[4].arm, mode()))
tap(cs, 'cc', button(4))
tap(cs, 'cc', 1)
check('Record Arm off: back to track select', cs._mixer_modes.selected_mode == 'track_select')
tap(cs, 'cc', 2); tap(cs, 'cc', 93)
check('Mute on, Session', cs._mixer_modes.selected_mode == 'mute' and mode() == 'session')
song.view.selected_track = T[0]; H.tick(cs)
was = T[0].mute
tap(cs, 'cc', button(0))
check('...track 1 button mutes, no sequencer opened', T[0].mute != was and mode() == 'session', mode())
tap(cs, 'cc', button(0)); tap(cs, 'cc', 2)

# Fader modes: the buttons select tracks only
tap(cs, 'cc', 4)
check('Volume mode', cs._mixer_modes.selected_mode == 'volume')
tap(cs, 'cc', button(0)); tap(cs, 'cc', button(0))
check('...track 1 button twice: selected, Volume mode stays', song.view.selected_track is T[0]
      and cs._mixer_modes.selected_mode == 'volume' and mode() == 'session', (mode(), cs._mixer_modes.selected_mode))
tap(cs, 'cc', 4)

# Note mode (Shift + Note): select tracks as before
press(cs, 'cc', 90); tap(cs, 'cc', 94); release(cs, 'cc', 90)
check('Note mode', mode() == 'note_mode', mode())
tap(cs, 'cc', button(1)); tap(cs, 'cc', button(1))
check('...track 2 button twice: selected, Note mode stays', song.view.selected_track is T[1] and mode() == 'note_mode', mode())
check('...tracks lit as before (track 1 not dimmed in its colour)', color(0) != dim, color(0))

# Custom mode: the buttons are its columns
press(cs, 'cc', 90); tap(cs, 'cc', 96); release(cs, 'cc', 90)
check('Custom mode', mode() == 'custom_controls', mode())
tap(cs, 'cc', button(0)); tap(cs, 'cc', button(0))
check('...track 1 button twice: still Custom mode', mode() == 'custom_controls', mode())

# Device mode: the plain arrows move between devices (not drum A / B)
tap(cs, 'cc', 93)
scrolls = []
cs._device_navigation._scroll_device_chain = lambda direction: scrolls.append(direction)
tap(cs, 'cc', 7)
check('Device mode', cs._mixer_modes.selected_mode == 'device' and mode() == 'session', (cs._mixer_modes.selected_mode, mode()))
tap(cs, 'cc', 92); tap(cs, 'cc', 91)
check('...▶ / ◀ move to the next / previous device, Session stays', len(scrolls) == 2 and mode() == 'session'
      and cs._mixer_modes.selected_mode == 'device', (scrolls, mode()))
check('...and the arrows are lit', all(led.get('cc', cc).get(0) for cc in (91, 92)), [led.get('cc', cc) for cc in (91, 92)])
press(cs, 'cc', 90); tap(cs, 'cc', button(4)); release(cs, 'cc', 90)
check('...Shift + track 5 button: selects track 5, Device mode stays', song.view.selected_track is T[4]
      and cs._mixer_modes.selected_mode == 'device' and mode() == 'session', (cs._mixer_modes.selected_mode, mode()))
check('...tracks with a sequencer lit dimmed in their colour', color(0) == dim, color(0))
tap(cs, 'cc', button(1))
check('...track 2 button opens drum B (and leaves Device mode)', mode() == 'chord' and cs._mixer_modes.selected_mode == 'track_select',
      (mode(), cs._mixer_modes.selected_mode))
tap(cs, 'cc', 93); tap(cs, 'cc', 7); tap(cs, 'cc', 7)
check('Device off: ◀ opens drum A again', mode() == 'session' and cs._mixer_modes.selected_mode == 'track_select')
tap(cs, 'cc', 91)
check('...and no device move', mode() == 'note' and len(scrolls) == 2, (mode(), scrolls))

# Leaving the drum sequencer while Shift is held (Shift + a mode button) must
# not leave its Shift "held": Clear + pad then wrote patterns (Shift + pad).
drums = [o for o in vars(cs).values() if hasattr(o, '_generate_sound')]
tap(cs, 'cc', 93); tap(cs, 'cc', button(0))
press(cs, 'cc', 90); tap(cs, 'cc', 98); release(cs, 'cc', 90)
tap(cs, 'cc', button(0))
check('drum A left with Shift held, back again: Shift no longer held there',
      mode() == 'note' and not any(d.shift_button.is_pressed is True for d in drums), mode())

print('passed %d/%d' % (sum(results), len(results)))
print('warnings/errors logged:', len(h.records), h.records[:3])
