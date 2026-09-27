# LFO mode (Shift + Sequencer): 64 slow LFOs, depth and rate (Quantise tap), same gestures as Custom mode.
import logging, math
import harness as H, mock_live as M
from harness import tap, press, release

class Collect(logging.Handler):
    records = []
    def emit(self, r): self.records.append(self.format(r))
h = Collect(); h.setLevel(logging.WARNING); logging.getLogger().addHandler(h)
results = []
def check(name, cond, detail=''):
    results.append(bool(cond)); print('%s %-74s %s' % ('PASS' if cond else 'FAIL', name, detail))

cs, song, c = H.make()
led = H.Led(c)
T = song.tracks
lfo = cs._lfo
now = [1000.0]
lfo._clock = lambda: now[0]
lfo._lfo_time = now[0]
lfo._random.seed(7)             # the random shapes: the same draw every run
lfo._swing_percent = 100.0      # the first checks: a control that isn't in dB, swinging its whole value
def pad(row, col): return (8 - row) * 10 + col + 1
def depth(r, c_): return lfo._values[0][r * 8 + c_].value
def rate(r, c_): return lfo._rates_for(0)[r * 8 + c_].value
def run(seconds, step=0.03):
    for _ in range(int(round(seconds / step))):
        now[0] += step; lfo._tick_ramps(); lfo._tick_lfos()
SHIFT, CLEAR, DUP, QUANT, UP, DOWN = 90, 60, 50, 40, 80, 70
from Paunchpad.Lfo import period_for_rate
from Paunchpad.Custom import FREE_RGB
from novation.colors import Rgb

press(cs, 'cc', SHIFT); tap(cs, 'cc', 97); release(cs, 'cc', SHIFT); H.tick(cs, 2)
check('Shift + Sequencer -> LFO mode (Sequencer button amber)', cs._main_modes.selected_mode == 'lfo_controls' and led.get('cc', 97).get(0) == Rgb.AMBER.midi_value,
      (cs._main_modes.selected_mode, led.get('cc', 97)))
check('...Live says so, and how to link a pad (none linked yet)', 'LFO mode: no pad linked yet' in c.messages[-1], c.messages[-1:])
check('rates span 25 s (0) to 4 s (127); default ~10 s', abs(period_for_rate(0) - 25) < 1e-9 and abs(period_for_rate(127) - 4) < 1e-9
      and 9 < period_for_rate(64) < 11, period_for_rate(64))

# Link a pad (hold Quantise + pad), which must not toggle the rate view
vol = T[2].mixer_device.volume; vol.value = 0.5
lfo._db_curves[vol] = None      # ...treated as not in dB until the dB checks below
song.view.selected_parameter = vol
press(cs, 'cc', QUANT); tap(cs, 'note', pad(0, 0)); release(cs, 'cc', QUANT)
check('hold Quantise + pad links the LFO to the control clicked in Live', lfo._links[0][0] is vol and not lfo._rate_view, c.messages[-1:])
run(1.0)
check('depth 0: the LFO leaves the control alone', vol.value == 0.5)

# Depth: hold the pad
press(cs, 'note', pad(0, 0), 127); run(0.6); release(cs, 'note', pad(0, 0))
d = lfo._depth(0)
check('holding a pad raises its depth (as a slider)', d > 0.3, d)
seen = []
for _ in range(400):
    run(0.03); seen.append(vol.value)
lo, hi = min(seen), max(seen)
check('the control now swings around where it was (0.5), as far as the depth', lo < 0.5 < hi and abs((hi - lo) - d) < 0.05, (round(lo, 3), round(hi, 3), round(d, 3)))
vol.value = 0.3                                    # moved by hand
run(0.03)
seen = []
for _ in range(400):
    run(0.03); seen.append(vol.value)
check('moving the knob by hand: the LFO swings around the new place', abs((min(seen) + max(seen)) / 2 - 0.3) < 0.05, (round(min(seen), 3), round(max(seen), 3)))
press(cs, 'cc', SHIFT); tap(cs, 'note', pad(0, 0)); release(cs, 'cc', SHIFT)
run(0.1)
check('Shift + pad: depth 0, the LFO is off and the control goes back to its place', lfo._depth(0) == 0 and abs(vol.value - 0.3) < 1e-9, vol.value)

# Rate view: a tap on Quantise
tap(cs, 'cc', QUANT)
check('tap Quantise: rate view (Live says so, Quantise lit)', lfo._rate_view and 'RATES' in c.messages[-1], c.messages[-1:])
before = rate(0, 1)
press(cs, 'note', pad(0, 1), 127); run(0.6); release(cs, 'note', pad(0, 1))
check('in the rate view, holding a pad raises its rate (faster LFO)', rate(0, 1) > before and lfo._period(1) < period_for_rate(before),
      (before, rate(0, 1)))
check('...and Live says its period in seconds', 'one cycle every' in c.messages[-1], c.messages[-1:])
check('...its depth is untouched', depth(0, 1) == 0.0)
r3 = [rate(2, c_) for c_ in range(8)]
press(cs, 'cc', 69); run(1.0); release(cs, 'cc', 69)            # scene button 3 = row 3
check('rate view: holding a scene button raises that row\'s rates', all(rate(2, c_) > r3[c_] for c_ in range(8)), [rate(2, c_) for c_ in range(3)])
c4 = [rate(r, 3) for r in range(8)]
press(cs, 'cc', 104); run(1.0); release(cs, 'cc', 104)          # button below column 4
check('rate view: holding a button below the pads raises that column\'s rates', all(rate(r, 3) > c4[r] for r in range(8)), [rate(r, 3) for r in range(3)])
press(cs, 'cc', UP); run(1.0); release(cs, 'cc', UP)
check('rate view: Up raises the selected row\'s rates (row 3)', rate(2, 0) > r3[0] and rate(2, 0) == max(rate(2, 0), rate(5, 0)))
press(cs, 'cc', SHIFT); tap(cs, 'cc', DOWN); release(cs, 'cc', SHIFT)
check('rate view: Shift + Down, all rates to the slowest', all(rate(r, c_) == 0 for r in range(8) for c_ in range(8)))
rate_rgb = lfo._pad_base_rgb(0); lfo._rate_view = False; depth_rgb = lfo._pad_base_rgb(0); lfo._rate_view = True
check('rate view: pads keep Custom mode\'s colours (the linked track\'s)', rate_rgb == depth_rgb != FREE_RGB and lfo._pad_base_rgb(5) == FREE_RGB,
      (hex(rate_rgb), hex(depth_rgb)))
tap(cs, 'cc', QUANT)
check('tap Quantise again: back to depths', not lfo._rate_view and 'DEPTHS' in c.messages[-1])

# Depth view: scene buttons, bottom buttons and arrows edit depths
press(cs, 'cc', 79); run(1.0); release(cs, 'cc', 79)            # row 2
check('depth view: holding a scene button raises that row\'s depths', all(depth(1, c_) > 0 for c_ in range(8)) and depth(2, 0) == 0)
press(cs, 'cc', 108); run(1.0); release(cs, 'cc', 108)          # column 8
check('depth view: holding a button below the pads raises that column\'s depths', all(depth(r, 7) > 0 for r in range(8)))
col_before = [depth(r, 7) for r in range(8)]
press(cs, 'cc', UP); run(0.5); release(cs, 'cc', UP)
check('depth view: Up raises the last line pressed, here column 8', all(depth(r, 7) >= col_before[r] for r in range(8))
      and any(depth(r, 7) > col_before[r] for r in range(8)))
tap(cs, 'cc', 79, dt=0.1)                                       # select row 2 again
before = depth(1, 3)
press(cs, 'cc', UP); run(0.5); release(cs, 'cc', UP)
check('depth view: Up raises the selected row\'s depths (row 2)', depth(1, 3) > before)
press(cs, 'cc', SHIFT); tap(cs, 'cc', 79); release(cs, 'cc', SHIFT)
check('depth view: Shift + scene button, that row\'s LFOs off', all(depth(1, c_) == 0 for c_ in range(8)))
press(cs, 'cc', DUP); tap(cs, 'note', pad(0, 7)); tap(cs, 'note', pad(4, 4)); release(cs, 'cc', DUP)
check('Duplicate + pad, then pad: copies the depth', depth(4, 4) == depth(0, 7) > 0)

# Pads breathe with their LFO
press(cs, 'note', pad(0, 0), 127); run(0.3); release(cs, 'note', pad(0, 0))
levels = []
for _ in range(260):                               # a full cycle (the slowest rate: 25 s)
    run(0.1); levels.append(lfo._pad_level(0))
check('a pad with depth pulses with its LFO (visibly, even at a small depth)', max(levels) - min(levels) > 0.3, (round(min(levels), 3), round(max(levels), 3)))

# Shapes: the bottom row (Record Arm ... Stop Clip)
from Paunchpad.Lfo import wave
H.tick(cs, 2)
check('bottom row: shape buttons, sine selected (bright), the others dim',
      led.get('cc', 1).get(0) == Rgb.LIGHT_BLUE.midi_value and led.get('cc', 2).get(0) == Rgb.BLUE_HALF.midi_value
      and led.get('cc', 8).get(0) == Rgb.RED_HALF.midi_value, [led.get('cc', i).get(0) for i in range(1, 9)])
check('shapes: triangle, ramps and square go through the expected points',
      [round(wave(1, p), 3) for p in (0, .25, .5, .75)] == [0, 1, 0, -1] and wave(2, 0) == -1 and wave(3, 0) == 1
      and wave(4, .2) == 1 and wave(4, .7) == -1)
def trace(seconds=26.0):
    out = []
    for _ in range(int(seconds / 0.1)):
        run(0.1); out.append(vol.value)
    return out
def follows(shape):
    st = lfo._modulated[0]; d = lfo._depth(0)
    want = st['base'] + d * lfo._swing_percent / 100.0 * st['base'] * wave(shape, lfo._phases[0], lfo._held[0])
    return abs(vol.value - max(0.0, min(1.0, want))) < 1e-6
tap(cs, 'cc', 2); run(0.1)
check('Mute button: triangle (Live says so; the button lights)', lfo._shape == 1 and 'triangle' in c.messages[-1]
      and cs._main_modes.selected_mode == 'lfo_controls' and led.get('cc', 2).get(0) == Rgb.BLUE.midi_value, c.messages[-1:])
check('...the control follows a triangle', follows(1))
tap(cs, 'cc', 5); seen = []; lights = set()
for _ in range(260):
    run(0.1); seen.append(vol.value); lights.add(round(lfo._pad_level(0), 6))
check('...and the pad\'s light follows the wave: a square blinks between two levels', len(lights) == 2 and max(lights) - min(lights) > 0.3, sorted(lights))
check('Pan button: square: the control takes only two values', lfo._shape == 4 and len(set(round(v, 6) for v in seen)) == 2 and follows(4))
tap(cs, 'cc', 6); seen = trace()
steps = sum(1 for a, b in zip(seen, seen[1:]) if abs(a - b) > 1e-9)
check('Sends button: sample & hold: steps to a new random value 4 times a cycle', lfo._shape == 5 and 3 <= steps <= 5 and follows(5), steps)
tap(cs, 'cc', 7); seen = trace()
jumps = max(abs(a - b) for a, b in zip(seen, seen[1:]))
check('Device button: drift: glides smoothly between random values', lfo._shape == 6 and max(seen) - min(seen) > 0.02 and jumps < 0.02 and follows(6),
      (round(max(seen) - min(seen), 3), round(jumps, 4)))
tap(cs, 'cc', 8); run(0.1)
first = list(lfo._pad_shapes)
check('Stop Clip button: random: each LFO gets its own shape (of the 7 others)', lfo._shape == 7 and len(set(first)) >= 5
      and max(first) < 7 and 'random' in c.messages[-1] and follows(lfo._pad_shapes[0]), sorted(set(first)))
tap(cs, 'cc', 8)
check('...pressing it again draws new shapes', lfo._pad_shapes != first)
check('the bottom row doesn\'t open the mixer modes in LFO mode', cs._main_modes.selected_mode == 'lfo_controls'
      and cs._mixer_modes.selected_mode == 'track_select', cs._mixer_modes.selected_mode)
song.log[:] = []
press(cs, 'cc', SHIFT); tap(cs, 'cc', 1); release(cs, 'cc', SHIFT)
check('Shift + Record Arm is still Undo', 'undo' in song.log and lfo._shape == 7, song.log)
saved_shapes = list(lfo._pad_shapes)

# The LFOs keep running in other modes
tap(cs, 'cc', 93)
seen = []
for _ in range(300):
    run(0.03); seen.append(vol.value)
check('in Session mode the LFOs keep moving their controls', max(seen) - min(seen) > 0.01, (round(min(seen), 3), round(max(seen), 3)))

# Volumes and sends swing in dB: +-LFO_DB_SWING at full depth, never above LFO_DB_CEILING
from Paunchpad.Lfo import DbCurve, db_swing
import Paunchpad.Config as Config
check('Config.py: LFO_DB_SWING 15, LFO_DB_CEILING -10 (the script uses them)', Config.LFO_DB_SWING == 15 and Config.LFO_DB_CEILING == -10
      and lfo._db_swing == 15.0 and lfo._db_ceiling == -10.0)
check('dB swing (at 10 dB): -20 dB, half depth -> -25 to -15; full -> -30 to -10',
      db_swing(-20, .5, -1, 10) == -25 and db_swing(-20, .5, 1, 10) == -15 and db_swing(-20, 1, -1, 10) == -30 and db_swing(-20, 1, 1, 10) == -10)
check('...near the ceiling the upward half shrinks (-14: up to -10, down to -24); above it, only down',
      db_swing(-14, 1, 1, 10) == -10 and db_swing(-14, 1, -1, 10) == -24 and db_swing(-5, 1, 1, 10) == -5 and db_swing(-5, 1, -1, 10) == -15)
curve = DbCurve(vol)
check('fader value <-> dB, read from Live\'s display', abs(curve.db(curve.value(-20)) + 20) < 0.05 and abs(curve.value(0) - 0.85) < 0.01)
del lfo._db_curves[vol]; lfo._set_shape(0)
lfo._values[0][0]._value = 63.5; vol.value = curve.value(-20); run(0.1)
dbs = []
for _ in range(260):
    run(0.1); dbs.append(curve.db(vol.value))
check('an LFO on a volume at -20 dB, half depth (+-15 dB by default): swings -27.5 to -12.5 dB', abs(min(dbs) + 27.5) < 0.3 and abs(max(dbs) + 12.5) < 0.3,
      (round(min(dbs), 2), round(max(dbs), 2)))
lfo._db_swing = 10.0                                    # the checks below are worked out for 10 dB
lfo._values[0][0]._value = 127.0; vol.value = curve.value(-14); run(0.1)
dbs = []
for _ in range(260):
    run(0.1); dbs.append(curve.db(vol.value))
check('at -14 dB, full depth: never above the -10 dB ceiling, down to -24', max(dbs) <= -10 + 0.05 and abs(min(dbs) + 24) < 0.3, (round(min(dbs), 2), round(max(dbs), 2)))
filt = T[2].mixer_device.sends[0]
cutoff = M.Parameter('Cutoff', 0.5)
check('only mixer volumes and sends are in dB', lfo._db_curve(filt) is not None and lfo._db_curve(cutoff) is None)
check('Config.py: other controls swing LFO_SWING_PERCENT (15) % of their value', Config.LFO_SWING_PERCENT == 15 and cs._lfo is lfo)
lfo._swing_percent = 15.0
lfo._links[0][1] = cutoff; lfo._values[0][1]._value = 127.0; lfo._rates_for(0)[1]._value = 64.0
seen = []
for _ in range(260):
    run(0.1); seen.append(cutoff.value)
check('...a control at 0.5, full depth: 0.425 to 0.575', abs(min(seen) - 0.425) < 0.002 and abs(max(seen) - 0.575) < 0.002, (round(min(seen), 4), round(max(seen), 4)))
lfo._links[0][1] = None; run(0.1)
check('...unlinked: back to 0.5', cutoff.value == 0.5)
lfo._swing_percent = 100.0

# The same control on a Custom mode pad and an LFO pad: the Custom pad moves where the LFO swings around
tap(cs, 'cc', 93); press(cs, 'cc', SHIFT); tap(cs, 'cc', 96); release(cs, 'cc', SHIFT)
cust = cs._custom
cust._clock = lambda: now[0]
song.view.selected_parameter = vol
press(cs, 'cc', QUANT); tap(cs, 'note', pad(0, 0)); release(cs, 'cc', QUANT)
lfo._values[0][0]._value = 63.5; vol.value = curve.value(-20); run(0.1)
centre = lfo.modulation_of(vol)['base']
run(2.0)
check('Custom pad on the same control shows the LFO\'s centre (steady), not the swinging value',
      abs(cust._target(0).value - centre) < 1e-9 and abs(vol.value - centre) > 1e-3, (round(cust._target(0).value, 4), round(vol.value, 4)))
def run_both(seconds, step=0.03):
    for _ in range(int(round(seconds / step))):
        now[0] += step; cust._tick_ramps(); lfo._tick_lfos()
press(cs, 'note', pad(0, 0), 100); run_both(0.5); release(cs, 'note', pad(0, 0))
new_centre = lfo.modulation_of(vol)['base']
dbs = []
for _ in range(260):
    now[0] += 0.1; lfo._tick_lfos(); dbs.append(curve.db(vol.value))
c_db = curve.db(new_centre)
check('holding the Custom pad raises the centre; the LFO swings around it (+-5 dB)', new_centre > centre
      and abs(min(dbs) - (c_db - 5)) < 0.3 and abs(max(dbs) - min(c_db + 5, max(c_db, -10))) < 0.3, (round(c_db, 2), round(min(dbs), 2), round(max(dbs), 2)))
lfo._db_swing = 15.0
press(cs, 'cc', SHIFT); tap(cs, 'cc', 97); release(cs, 'cc', SHIFT); H.tick(cs, 2)
check('back in LFO mode: Live says how many pads are linked and running', '1 pad(s) linked, 1 LFO(s) running' in c.messages[-1], c.messages[-1:])
lfo._values[0][0]._value = 30.0
lfo._shape = 7                                           # back to random (the same draw), for the saving checks

# Duplicate + Quantise: copy Custom mode's links
send = T[4].mixer_device.sends[1]
cust._links[0][10] = send; cust._links[0][20] = filt
lfo._links[0][10] = None; lfo._links[0][21] = cutoff_keep = T[3].mixer_device.volume
d10 = depth(1, 2)
press(cs, 'cc', DUP); tap(cs, 'cc', QUANT); release(cs, 'cc', DUP)
check('Duplicate + Quantise: LFO pads get Custom mode\'s links (others kept; depth untouched; view unchanged)',
      lfo._links[0][10] is send and lfo._links[0][20] is filt and lfo._links[0][0] is vol and lfo._links[0][21] is cutoff_keep
      and depth(1, 2) == d10 and not lfo._rate_view and 'linked to the same controls' in c.messages[-1], c.messages[-1:])
lfo._links[0][10] = lfo._links[0][20] = None
press(cs, 'cc', DUP); press(cs, 'cc', QUANT); release(cs, 'cc', DUP); release(cs, 'cc', QUANT)
check('...also when Duplicate is let go before Quantise (no switch to rates)', lfo._links[0][10] is send and lfo._links[0][20] is filt
      and not lfo._rate_view and 'linked to the same controls' in c.messages[-1], c.messages[-1:])
lfo._links[0][10] = lfo._links[0][20] = lfo._links[0][21] = None; cust._links[0][10] = cust._links[0][20] = None
lfo._update_link_listeners()
# ...and the other way: Duplicate + Quantise in Custom mode copies LFO mode's own links
lfo_only = T[6].mixer_device.sends[0]
lfo._links[0][40] = lfo_only; cust._links[0][40] = None
press(cs, 'cc', SHIFT); tap(cs, 'cc', 96); release(cs, 'cc', SHIFT)
press(cs, 'cc', DUP); press(cs, 'cc', QUANT); release(cs, 'cc', DUP); release(cs, 'cc', QUANT)
check('Custom mode, Duplicate + Quantise: Custom pads get LFO mode\'s links', cust._links[0][40] is lfo_only
      and 'as in LFO mode' in c.messages[-1], c.messages[-1:])
lfo._links[0][40] = cust._links[0][40] = None; cust._update_link_listeners()
press(cs, 'cc', SHIFT); tap(cs, 'cc', 97); release(cs, 'cc', SHIFT); H.tick(cs, 2)

# No copying needed: an LFO pad without its own link moves its Custom mode pad's control
pan = T[5].mixer_device.panning if hasattr(T[5].mixer_device, 'panning') else T[5].mixer_device.sends[0]
pan.value = 0.5
cust._links[0][30] = pan; lfo._links[0][30] = None; lfo._values[0][30]._value = 127.0
seen = []
for _ in range(120):
    run(0.1); seen.append(pan.value)
check('an LFO pad with no link of its own moves the control its Custom pad has', max(seen) - min(seen) > 0.01 and lfo._link(30) is pan,
      (round(min(seen), 3), round(max(seen), 3)))
check('...in that control\'s track colour', lfo._pad_base_rgb(30) != FREE_RGB, hex(lfo._pad_base_rgb(30)))
own = sum(1 for i in range(64) if lfo._links[0][i] is not None)
check('...and LFO mode counts it as linked', ('%d pad(s) linked' % (own + 1)) in lfo._entry_message(), (own, lfo._entry_message()))
lfo._values[0][30]._value = 0.0; run(0.1); cust._links[0][30] = None
check('...depth 0: the control goes back', abs(pan.value - 0.5) < 1e-9, pan.value)

# Live's status bar says what each gesture changes
lfo._rate_view = False; lfo._update_leds(); H.tick(cs, 2)
check('Quantise lit dim in the depth view (it switches views)', led.get('cc', QUANT).get(0) == Rgb.WHITE_HALF.midi_value, led.get('cc', QUANT))
tap(cs, 'cc', QUANT); H.tick(cs, 2)
check('...red in the rate view', led.get('cc', QUANT).get(0) == Rgb.RED.midi_value, led.get('cc', QUANT))
press(cs, 'cc', 89 - 10 * 2)                                  # hold scene button 3 (rates)
run(0.5)
check('holding a scene button (rate view): Live shows the row\'s cycles as they change', c.messages[-1].startswith('SHOW: Paunchpad LFO: row 3: ') and 'cycle' in c.messages[-1], c.messages[-1:])
release(cs, 'cc', 89 - 10 * 2)
tap(cs, 'cc', QUANT)
press(cs, 'cc', 89 - 10 * 2); run(0.5); msg = c.messages[-1]; release(cs, 'cc', 89 - 10 * 2)
check('...depth view: the row\'s depths (range and average)', msg.startswith('SHOW: Paunchpad LFO: row 3: depth ') and '%' in msg, msg)
press(cs, 'cc', SHIFT); tap(cs, 'cc', 89 - 10 * 2, dt=0.1); release(cs, 'cc', SHIFT)
check('Shift + tap a scene button: "row 3: LFOs off"', c.messages[-1] == 'SHOW: Paunchpad LFO: row 3: LFOs off', c.messages[-1:])
press(cs, 'note', pad(0, 0), 100); run(0.3); msg = c.messages[-1]; release(cs, 'note', pad(0, 0))
check('holding a linked pad: its depth and the dB swing on its control', msg.startswith('SHOW: Paunchpad LFO: pad 1-1: depth ') and 'dB' in msg and 'Volume' in msg, msg)
tap(cs, 'cc', UP)
check('Up / Down: the selected row', c.messages[-1].startswith('SHOW: Paunchpad LFO: row 3: '), c.messages[-1:])

# Saved in the Live Set, with the rates, separately from Custom mode
lfo._rates_for(0)[9]._value = 100.0
lfo._save()
set_at = lfo.modulation_of(vol)['base']
cs.disconnect()
check('closing: the controls go back where they were set', abs(vol.value - set_at) < 1e-9, (vol.value, set_at))
cs, _, c = H.make(song=song)
lfo2 = cs._lfo
check('reopening: depths, rates and links restored', lfo2._links[0][0] is vol and lfo2._rates_for(0)[9].value == 100.0
      and lfo2._values[0][4 * 8 + 4].value > 0, (lfo2._links[0][0], lfo2._rates_for(0)[9].value))
check('...and the shape (random, with each LFO\'s)', lfo2._shape == 7 and lfo2._pad_shapes == saved_shapes, lfo2._shape)
check('...kept apart from Custom mode (whose pad on the same control is restored too)', cs._custom._links[0][0] is vol
      and song.get_data('paunchpad_lfo', '') != song.get_data('paunchpad_custom', ''))
press(cs, 'cc', SHIFT); tap(cs, 'cc', 96); release(cs, 'cc', SHIFT)
check('Custom mode still opens on Shift + Custom', cs._main_modes.selected_mode == 'custom_controls')
tap(cs, 'cc', 6)
check('...where the bottom row still opens the mixer modes (Sends)', cs._mixer_modes.selected_mode == 'sends', cs._mixer_modes.selected_mode)
tap(cs, 'cc', 93)
cs.disconnect()

print('\npassed %d/%d' % (sum(results), len(results)))
print('log warnings/errors:', len(Collect.records))
for r in Collect.records[:3]: print(r[:3000])
