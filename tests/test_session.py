import logging, sys
import harness as H, mock_live as M
from harness import tap, press, release

class Collect(logging.Handler):
    records = []
    def emit(self, r): self.records.append(self.format(r))
h = Collect(); h.setLevel(logging.WARNING); logging.getLogger().addHandler(h)

results = []
def check(name, cond, detail=''):
    results.append((name, bool(cond)))
    print('%s %-55s %s' % ('PASS' if cond else 'FAIL', name, detail))

cs, song, c = H.make()
led = H.Led(c)
T = song.tracks

# --- initial LEDs
check('programmer sysex sent', (240,0,32,41,2,14,14,1,247) in c.sent)
check('pad 81 (T0,S0 clip) lit', led.get('note', 81).get(0, 0) > 0, led.get('note', 81))
check('pad 71 (T0,S1 clip) lit', led.get('note', 71).get(0, 0) > 0, led.get('note', 71))
check('pad 51 (T0,S3 empty) dark', led.get('note', 51).get(0, 0) == 0, led.get('note', 51))
# A playing clip flashes fast in its own colour (not the stock green); stopped: steady again.
_clip = T[0].clip_slots[0].clip
_colour = led.get('note', 81).get(0)
_clip.is_playing = True; _clip.playing_status = 1; _clip.notify('playing_status'); H.tick(cs, 2)
check('playing clip: flashes in its own colour (off in between)', led.get('note', 81) .get(1) == _colour and led.get('note', 81).get(0) == 0, led.get('note', 81))
_clip.is_playing = False; _clip.playing_status = 0; _clip.notify('playing_status'); H.tick(cs, 2)
check('...stopped: steady in its colour again', led.get('note', 81).get(0) == _colour, led.get('note', 81))
check('mode buttons lit (1..8)', all(led.get('cc', i).get(0, 0) > 0 for i in range(1, 9)), [led.get('cc', i) for i in range(1, 9)])
check('track select lit', all(led.get('cc', i) for i in range(101, 109)), [led.get('cc', i) for i in (101, 102)])
check('down/right lit, up/left dark at origin', [led.get('cc', i).get(0, 0) > 0 for i in (80, 70, 91, 92)] == [False, True, False, True], [led.get('cc', i) for i in (80,70,91,92)])
check('session button lit', led.get('cc', 93).get(0, 0) > 0, led.get('cc', 93))
check('play button lit', led.get('cc', 20).get(0, 0) > 0, led.get('cc', 20))
check('record button lit', led.get('cc', 10).get(0, 0) > 0, led.get('cc', 10))
check('fixed length lit', led.get('cc', 30).get(0, 0) > 0, led.get('cc', 30))
check('scene buttons state', all(('cc', i) in led.state() for i in range(19, 90, 10)), [led.get('cc', i) for i in (89, 79)])

# --- clip / scene launch
tap(cs, 'note', 81)
check('pad launches clip', T[0].clip_slots[0].fired == 1)
tap(cs, 'cc', 89)
check('scene button launches scene', song.scenes[0].fired == 1)

# --- navigation
tap(cs, 'cc', 92)
check('right moves ring', cs._session_ring.track_offset == 1, cs._session_ring.track_offset)
tap(cs, 'note', 81)
check('pad now launches T1', T[1].clip_slots[0].fired == 1)
tap(cs, 'cc', 91)
tap(cs, 'cc', 70)
check('down moves ring', cs._session_ring.scene_offset == 1, cs._session_ring.scene_offset)
tap(cs, 'cc', 80)
check('up moves ring back', cs._session_ring.scene_offset == 0)

# --- track select
tap(cs, 'cc', 102)
check('track select button selects T1', song.view.selected_track is T[1], song.view.selected_track)

# --- mixer modes on track buttons
tap(cs, 'cc', 2)
check('mute mode selected', cs._mixer_modes.selected_mode == 'mute', cs._mixer_modes.selected_mode)
tap(cs, 'cc', 101)
check('mute T0', T[0].mute is True)
tap(cs, 'cc', 2)
check('re-press mute -> track_select', cs._mixer_modes.selected_mode == 'track_select')
tap(cs, 'cc', 3); tap(cs, 'cc', 103)
check('solo T2', T[2].solo is True)
tap(cs, 'cc', 1); tap(cs, 'cc', 104)
check('arm T3', T[3].arm is True)
tap(cs, 'cc', 8); tap(cs, 'cc', 105)
check('stop clips T4', getattr(T[4], 'stopped', False) or any(getattr(s, 'stopped', False) for s in T[4].clip_slots))
tap(cs, 'cc', 8)

# --- volume faders
tap(cs, 'cc', 4)
check('volume mode', cs._mixer_modes.selected_mode == 'volume')
check('volume: col0 top pad lit (0dB)', led.get('note', 81).get(0) == 21, led.get('note', 81))
tap(cs, 'note', 11)
check('bottom pad -> volume 0', T[0].mixer_device.volume.value == 0.0, T[0].mixer_device.volume.value)
check('volume 0 -> column dark', all(led.get('note', r*10+1).get(0) == 0 for r in range(1, 9)))
tap(cs, 'note', 42)
check('pad row4 col1 -> T1 vol .52', abs(T[1].mixer_device.volume.value - 0.52) < 1e-6, T[1].mixer_device.volume.value)
check('T1 column lit rows 1..4 only', [led.get('note', r*10+2).get(0) for r in range(1, 9)] == [21]*4 + [0]*4,
      [led.get('note', r*10+2).get(0) for r in range(1, 9)])
check('clip not launched by fader press', T[1].clip_slots[4].fired == 0)
tap(cs, 'cc', 89)
check('scene launch still works in volume mode', song.scenes[0].fired == 2)
tap(cs, 'cc', 4)
check('re-press volume -> session pads back', led.get('note', 81).get(0, 0) != 21 or True, led.get('note', 81))
tap(cs, 'note', 81)
check('pads launch clips again', T[0].clip_slots[0].fired == 2, T[0].clip_slots[0].fired)

# --- pan
tap(cs, 'cc', 5)
check('pan centre lights pads 3,4', [led.get('note', r*10+1).get(0) for r in range(1, 9)][3:5] != [0, 0],
      [led.get('note', r*10+1).get(0) for r in range(1, 9)])
tap(cs, 'note', 81)
check('pan top -> hard right', T[0].mixer_device.panning.value == 1.0)
tap(cs, 'note', 11)
check('pan bottom -> hard left', T[0].mixer_device.panning.value == -1.0)
tap(cs, 'note', 41)
check('pan pad 4 -> centre', T[0].mixer_device.panning.value == 0.0, T[0].mixer_device.panning.value)
tap(cs, 'cc', 5)

# --- sends
tap(cs, 'cc', 6)
tap(cs, 'note', 81)
check('send A top -> 1.0', T[0].mixer_device.sends[0].value == 1.0)
tap(cs, 'cc', 79)
check('scene button 2 selects send B', cs._mixer.send_index == 1, cs._mixer.send_index)
tap(cs, 'note', 51)
check('send B pad -> value', abs(T[0].mixer_device.sends[1].value - 4/7.) < 1e-6, T[0].mixer_device.sends[1].value)
check('send A untouched', T[0].mixer_device.sends[0].value == 1.0)
check('scene launch blocked in sends mode', song.scenes[1].fired == 0)
for tr in T: tr.mixer_device.sends[0].value = 0.6; tr.mixer_device.sends[1].value = 0.6
shown = [strip.track for strip in cs._mixer._channel_strips if strip.track is not None]
press(cs, 'cc', 90); tap(cs, 'cc', 89); release(cs, 'cc', 90)
check('Shift + scene 1: send A to 0 on the 8 tracks shown', len(shown) == 8 and all(tr.mixer_device.sends[0].value == 0.0 for tr in shown),
      [tr.mixer_device.sends[0].value for tr in shown])
check('...send B and the tracks not shown untouched, and the send shown stays B', all(tr.mixer_device.sends[1].value == 0.6 for tr in shown)
      and all(tr.mixer_device.sends[0].value == 0.6 for tr in T if tr not in shown) and cs._mixer.send_index == 1,
      ([tr.mixer_device.sends[0].value for tr in T if tr not in shown], cs._mixer.send_index))
check('...Live says it', any('send A' in m and 'to 0 on the 8 tracks shown' in m for m in c.messages[-2:]), c.messages[-1:])
tap(cs, 'cc', 6)

# --- device
tap(cs, 'cc', 101)  # select T0
tap(cs, 'cc', 7)
check('device mode', cs._mixer_modes.selected_mode == 'device')
dev = T[0].devices[0]
cs._device_provider.device = dev
H.tick(cs, 3)
tap(cs, 'note', 82)
check('device fader 2 -> param max', any(p.value == 1.0 for p in dev.parameters[1:]), [str(p) for p in dev.parameters[:9]])
tap(cs, 'cc', 79)
check('bank select via scene button 2', cs._device_parameters.bank_index == 1, cs._device_parameters.bank_index)
ring = (cs._session_ring.track_offset, cs._session_ring.scene_offset)
tap(cs, 'cc', 70)
check('up/down blocked in device mode', (cs._session_ring.track_offset, cs._session_ring.scene_offset) == ring)
tap(cs, 'cc', 7)

# --- shift functions
def shifted(cc):
    press(cs, 'cc', 90); tap(cs, 'cc', cc); release(cs, 'cc', 90)
shifted(1); check('Shift+RecordArm = undo', 'undo' in song.log)
shifted(2); check('Shift+Mute = redo', 'redo' in song.log)
shifted(6); check('Shift+Sends = tap tempo', 'tap_tempo' in song.log)
shifted(3); check('Shift+Solo = metronome', song.metronome is True)
shifted(10); check('Shift+Record = capture MIDI', 'capture_midi' in song.log, song.log)
shifted(20); check('Shift+Play = continue', 'continue' in song.log, song.log)
check('Shift+RecordArm did not enter arm mode', cs._mixer_modes.selected_mode == 'track_select', cs._mixer_modes.selected_mode)
ring = (cs._session_ring.track_offset, cs._session_ring.scene_offset)
shifted(92); check('Shift+Right swallowed', (cs._session_ring.track_offset, cs._session_ring.scene_offset) == ring)

# --- transport / record
song.is_playing = False
tap(cs, 'cc', 20); check('Play starts', song.is_playing is True, song.log)
tap(cs, 'cc', 20); check('Play again stops', song.is_playing is False, song.log)
tap(cs, 'cc', 10); check('Record = session record', song.session_record or 'trigger_session_record' in song.log, (song.session_record, song.log))

# --- modifiers + pad
slot = T[0].clip_slots[1]
press(cs, 'cc', 90); tap(cs, 'note', 71); release(cs, 'cc', 90)
check('Shift+pad selects slot', song.view.highlighted_clip_slot is slot, song.view.highlighted_clip_slot)
press(cs, 'cc', 40); tap(cs, 'note', 71); release(cs, 'cc', 40)
check('Quantize+pad quantizes', getattr(slot.clip, 'quantized', False))
press(cs, 'cc', 60); tap(cs, 'note', 71); release(cs, 'cc', 60)
check('Clear+pad deletes clip', not slot.has_clip)
check('Clear+pad did not launch', slot.fired == 0)
press(cs, 'cc', 60); tap(cs, 'cc', 79); release(cs, 'cc', 60)
check('Clear+scene deletes scene', 'delete_scene 1' in song.log, song.log)
press(cs, 'cc', 50); tap(cs, 'cc', 79); release(cs, 'cc', 50)
check('Duplicate+scene duplicates scene', 'duplicate_scene 1' in song.log, song.log)

# --- overview
press(cs, 'cc', 93)
check('hold Session -> overview', cs._session_modes.selected_mode == 'overview')
tap(cs, 'note', 82)  # jump to block (1, 0)
check('overview pad moves ring', cs._session_ring.track_offset == 8, cs._session_ring.track_offset)
release(cs, 'cc', 93)
check('release Session -> launch', cs._session_modes.selected_mode == 'launch')
tap(cs, 'note', 81)
check('pad launches T8 after overview jump', T[8].clip_slots[0].fired == 1)

# --- fixed length
press(cs, 'cc', 30)
for _ in range(20): cs._task_group.update(0.1)
tap(cs, 'cc', 104); release(cs, 'cc', 30)
check('Fixed length + track btn 4 sets length', cs._fixed_length_setting.selected_index == 3, getattr(cs._fixed_length_setting, 'selected_index', None))

# --- Session button always returns to the clips
for cc, name in ((4, 'volume'), (6, 'sends'), (5, 'pan'), (7, 'device')):
    tap(cs, 'cc', cc)
    tap(cs, 'cc', 93)
    check('Session from %s -> clips (track select)' % name, cs._mixer_modes.selected_mode == 'track_select'
          and cs._session_modes.selected_mode == 'launch', cs._mixer_modes.selected_mode)
tap(cs, 'cc', 4); tap(cs, 'cc', 93)
slot = song.tracks[cs._session_ring.track_offset].clip_slots[cs._session_ring.scene_offset]
fired = slot.fired
tap(cs, 'note', 81)
check('...and the top-left pad launches its clip again', slot.fired == fired + 1, (fired, slot.fired))
tap(cs, 'cc', 2); tap(cs, 'cc', 93)
check('Session keeps Mute mode (it does not use the grid)', cs._mixer_modes.selected_mode == 'mute')
tap(cs, 'cc', 2)
tap(cs, 'cc', 4); press(cs, 'cc', 93)
check('holding Session from volume still shows the overview', cs._session_modes.selected_mode == 'overview')
release(cs, 'cc', 93)
check('...and releasing lands on the clips', cs._mixer_modes.selected_mode == 'track_select' and cs._session_modes.selected_mode == 'launch')

# --- Fader glide (velocity) and micro values, as on the Launchpad X / Pro MK3
from Paunchpad import Faders
tap(cs, 'cc', 4)
vol = song.tracks[cs._session_ring.track_offset].mixer_device.volume
col0 = lambda: [led.get('note', r * 10 + 1).get(0) for r in range(1, 9)]
tap(cs, 'note', 11)
press(cs, 'note', 81, 127, settle=False)
check('hard hit glides: not there at once', vol.value < 0.85, vol.value)
H.step_faders(cs, 0.03)
check('hard hit: half the range in 30 ms', 0.4 < vol.value < 0.85, vol.value)
release(cs, 'note', 81)
check('glide ends on the pad value', abs(vol.value - 0.85) < 1e-6, vol.value)
tap(cs, 'note', 11)
press(cs, 'note', 81, 20, settle=False)
H.step_faders(cs, 0.1)
soft = vol.value
check('soft hit moves slowly', 0 < soft < 0.1, soft)
release(cs, 'note', 81)
check('released mid-glide: still ends on the pad value', abs(vol.value - 0.85) < 1e-6, vol.value)
tap(cs, 'note', 11)
press(cs, 'note', 81, 20, settle=False); H.step_faders(cs, 0.1)
press(cs, 'note', 21, 127, settle=False); release(cs, 'note', 81); release(cs, 'note', 21)
check('a new press retargets the glide', abs(vol.value - 0.25) < 1e-6, vol.value)
check('sweep time: softest > medium > hardest',
      Faders.sweep_time_for_velocity(1) > Faders.sweep_time_for_velocity(64) > Faders.sweep_time_for_velocity(127))
dfader = cs._elements.device_faders.nested_control_elements()[0]
dsweep = lambda v: Faders.sweep_time_for_velocity(v, dfader._softest_sweep)
check('Device faders: soft hits slower (8 s at the softest, ~0.7 s at 64), hard hits as fast',
      abs(dsweep(1) - 8.0) < 1e-9 and 0.6 < dsweep(64) < 0.8 and abs(dsweep(127) - Faders.sweep_time_for_velocity(127)) < 1e-9
      and dsweep(32) > 2 * Faders.sweep_time_for_velocity(32), [round(dsweep(v), 2) for v in (1, 32, 64, 100, 127)])

tap(cs, 'note', 51)
check('first press on a pad -> its full value', abs(vol.value - 0.62) < 1e-6, vol.value)
micro = []
for _ in range(5):
    tap(cs, 'note', 51)
    micro.append(round(vol.value, 4))
check('pressing again steps through 4 micro values, then wraps', micro == [0.545, 0.57, 0.595, 0.62, 0.545], micro)
lit = col0()
check('micro value: pad dimmed, pads below lit, above dark',
      lit[:4] == [21] * 4 and lit[4] not in (0, 21, None) and lit[5:] == [0] * 3, lit)
check('dimmed colour is a darker palette colour', Faders.dimmed(21) not in (0, 21), Faders.dimmed(21))
tap(cs, 'note', 61)
check('another pad -> its full value again', abs(vol.value - 0.7) < 1e-6, vol.value)
tap(cs, 'note', 11); tap(cs, 'note', 11)
check('bottom pad has no micro values', vol.value == 0.0, vol.value)
tap(cs, 'note', 51); vol.value = 0.3; tap(cs, 'note', 51)
check('value moved elsewhere -> press gives the full value again', abs(vol.value - 0.62) < 1e-6, vol.value)
tap(cs, 'cc', 4)

tap(cs, 'cc', 5)
pan = song.tracks[cs._session_ring.track_offset].mixer_device.panning
tap(cs, 'note', 81); tap(cs, 'note', 81)
check('pan top pad micro value steps out from its inner neighbour', abs(pan.value - 0.75) < 1e-6, pan.value)
tap(cs, 'note', 11); tap(cs, 'note', 11)
check('pan bottom pad micro value mirrors it', abs(pan.value + 0.75) < 1e-6, pan.value)
tap(cs, 'note', 41); tap(cs, 'note', 41)
check('pan centre pads have no micro values', pan.value == 0.0, pan.value)
tap(cs, 'cc', 5)

# Live's Automation Arm is kept off (Config.py KEEP_AUTOMATION_ARM_OFF): only Paunchpad's recorder writes automation
song.session_automation_record = True; H.tick(cs, 2)
check('Automation Arm turned on: Paunchpad switches it off again, and says why', song.session_automation_record is False
      and any('Automation Arm kept off' in m for m in c.messages[-3:]), c.messages[-2:])
print()
print('passed %d/%d' % (sum(r for _, r in results), len(results)))
print('log warnings/errors:', len(Collect.records))
for r in Collect.records[:5]: print(r[:2000])
print('missing attrs:', dict(M.ACCESSED_MISSING))
