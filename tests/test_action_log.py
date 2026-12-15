"""Every action played on the Launchpad is in Live's log ("Paunchpad action: ..."), so videos can be captioned."""
import logging
import harness as H, mock_live as M
from harness import tap, press, release

LINES, OTHER, PROBLEMS = [], [], []


class Collect(logging.Handler):
    def emit(self, r):
        text = self.format(r)                  # raises if the arguments don't fit the text
        if 'Paunchpad action: ' in text:
            LINES.append(text.split('Paunchpad action: ')[1])
        elif text.startswith('Paunchpad'):
            OTHER.append(text)
        if r.levelno >= logging.WARNING:
            PROBLEMS.append(text)


logging.getLogger().addHandler(Collect())
logging.getLogger('Paunchpad').setLevel(logging.INFO)
results = []


def check(name, expected, after):
    """`after` (list of lines logged by an action) holds one line containing each expected text."""
    ok = all(sum(1 for l in after if e in l) == 1 for e in expected) and (bool(expected) or not after)
    results.append(ok)
    print('%s %-50s %s' % ('PASS' if ok else 'FAIL', name, after))


def logged(*actions):
    start = len(LINES)
    for action in actions:
        action()
    return LINES[start:]


def pad(row, col): return (8 - row) * 10 + col + 1


import Paunchpad
Paunchpad.CONFIG_MODULE_FOR_TESTS = H.classic_config()
Paunchpad.CONFIG_MODULE_FOR_TESTS.LOG_ACTIONS = True     # off as shipped: these tests switch it on
cs, song, c = H.make()
T0 = song.tracks[0]
rack = M.DrumRack(T0, set(range(36, 44)))
T0.devices = (rack,)
tap(cs, 'cc', 94)
name = rack.drum_pads[36].name
other = rack.drum_pads[38].name

check('step added', ['"%s": step 1 added: %s' % (T0.name, name)], logged(lambda: tap(cs, 'note', pad(0, 0))))
check('step removed', ['step 1 removed: %s' % name], logged(lambda: tap(cs, 'note', pad(0, 0))))
check('sound muted (Print to Clip + pad)', ['%s muted' % other],
      logged(lambda: press(cs, 'cc', 19), lambda: tap(cs, 'note', pad(7, 2)), lambda: release(cs, 'cc', 19)))
check('sound unmuted', ['%s unmuted' % other],
      logged(lambda: press(cs, 'cc', 19), lambda: tap(cs, 'note', pad(7, 2)), lambda: release(cs, 'cc', 19)))
check('selecting a sound is not an action', [], logged(lambda: tap(cs, 'note', pad(7, 0))))
check('knob turned: one line, from -> to', ['%s: ' % name], logged(lambda: tap(cs, 'note', pad(4, 5))))
check('...with both values', [' -> '], logged(lambda: tap(cs, 'note', pad(4, 4))))
check('throw', ['%s thrown to ' % name], logged(lambda: tap(cs, 'note', pad(6, 4))))
tap(cs, 'note', pad(0, 3))
for cc, what in ((59, 'velocity'), (49, 'probability'), (39, 'velocity_deviation'), (29, 'micro position')):
    tap(cs, 'cc', cc)                                                 # the view's button, then slider level 3
    check('step 4: %s' % what, ['step 4: %s ' % what], logged(lambda: tap(cs, 'note', pad(6, 6))))
tap(cs, 'cc', 79)


def seen(*actions):
    """Actions on Live itself are found at the next looks (a fake second goes by)."""
    def wait():
        for _ in range(12):
            H.CLOCK[0] += 0.1
            H.tick(cs)
    return logged(*(list(actions) + [wait]))


cs._action_log._clock = lambda: H.CLOCK[0]
seen()
T1 = song.tracks[1]
check('nothing happens: nothing is written', [], seen())
check('track muted in Live', ['"%s": track muted' % T1.name], seen(lambda: setattr(T1, 'mute', True)))
check('track unmuted', ['track unmuted'], seen(lambda: setattr(T1, 'mute', False)))
check('solo', ['"%s": solo on' % T1.name], seen(lambda: setattr(T1, 'solo', True)))
setattr(T1, 'solo', False)
check('tempo', ['tempo 140.00 BPM'], seen(lambda: setattr(song, 'tempo', 140.0)))
check('key', ['key F '], seen(lambda: setattr(song, 'root_note', 5)))
setattr(song, 'root_note', 0)
seen()
check('send moved: one line, from -> to', ['"%s": send ' % T1.name, '-inf dB -> '],
      seen(lambda: setattr(T1.mixer_device.sends[0], 'value', 0.5)))
check('volume moved', ['"%s": volume ' % T1.name], seen(lambda: setattr(T1.mixer_device.volume, 'value', 0.5)))

# A clip plays, its loop and its notes change
T1.clip_slots[2].create_clip(4.0)
clip = T1.clip_slots[2].clip
check('clip launched', ['"%s": clip "clip" plays (scene 3)' % T1.name], seen(lambda: setattr(T1, 'playing_slot_index', 2)))
check('loop changed', ['"%s": loop is 8 sixteenths' % T1.name], seen(lambda: setattr(clip, 'loop_end', 2.0)))
start = len(OTHER)
seen(lambda: clip.add_new_notes((M.MidiNoteSpecification(pitch=60, start_time=0.5, duration=0.25),)))
notes = [l for l in OTHER[start:] if l.startswith('Paunchpad notes: "%s"' % T1.name)]
check('all the notes, once', ['[0.5,60,0.25,100,1.0,0]'], notes)
check('clip stopped', ['"%s": no clip playing' % T1.name], seen(lambda: setattr(T1, 'playing_slot_index', -1)))

# A control that keeps moving (an LFO) is written as it goes
start = len(OTHER)
for i in range(40):
    T1.mixer_device.sends[1].value = 0.1 + 0.01 * i
    H.CLOCK[0] += 0.1
    H.tick(cs)
moving = [l for l in OTHER[start:] if l.startswith('Paunchpad moving: ')]
results.append(3 <= len(moving) <= 5)
print('%s moving control written every half second: %d lines' % ('PASS' if results[-1] else 'FAIL', len(moving)), moving[:1])
seen()

# The Launchpad: presses, the status bar, views
start = len(OTHER)
tap(cs, 'cc', 59)
check('view changed', ['view: velocity'], seen())
check('pad and button presses', ['Paunchpad press: Scene_Launch_Button_', 'Paunchpad release: Scene_Launch_Button_'], OTHER[start:])
tap(cs, 'cc', 79)
seen()
start = len(OTHER)
cs.show_message('hello')
check('status bar', ['Paunchpad says: hello'], OTHER[start:])

T2 = song.tracks[2]
song.view.selected_track = T2
song.view.highlighted_clip_slot = T2.clip_slots[3]
tap(cs, 'cc', 96)
check('melodic note added', ['"%s": step 1 added: ' % T2.name], logged(lambda: tap(cs, 'note', pad(6, 0))))
check('melodic note removed', ['note removed: '], logged(lambda: tap(cs, 'note', pad(6, 0))))

print('\npassed %d/%d' % (sum(results), len(results)))
print('log warnings/errors:', len(PROBLEMS))
for p in PROBLEMS[:3]:
    print(p[:3000])
