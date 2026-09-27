# Custom mode (Shift + Custom): page 1 = 64 slider pads.
import logging
import harness as H, mock_live as M
from novation.colors import Rgb
from harness import tap, press, release

class Collect(logging.Handler):
    records = []
    def emit(self, r): self.records.append(self.format(r))
h = Collect(); h.setLevel(logging.WARNING); logging.getLogger().addHandler(h)
results = []
def check(name, cond, detail=''):
    results.append(bool(cond)); print('%s %-70s %s' % ('PASS' if cond else 'FAIL', name, detail))

cs, song, c = H.make()
led = H.Led(c)
T = song.tracks
cus = cs._custom
now = [0.0]
cus._clock = lambda: now[0]
def pad(row, col): return (8 - row) * 10 + col + 1       # row 0 = top
def val(row, col, page=None): return cus._target(row * 8 + col, page).value
def run(seconds, step=0.015):
    for _ in range(int(round(seconds / step))):
        now[0] += step; cus._tick_ramps()
SHIFT, CLEAR, DUP, QUANT, UP, DOWN = 90, 60, 50, 40, 80, 70

press(cs, 'cc', SHIFT); tap(cs, 'cc', 96); release(cs, 'cc', SHIFT)
check('Shift + Custom -> Custom mode', cs._main_modes.selected_mode == 'custom_controls', cs._main_modes.selected_mode)
H.tick(cs, 2)
check('Custom button lit blue', led.get('cc', 96).get(0) == 41, led.get('cc', 96))
check('column buttons (row below the pads) lit like the scene buttons', [led.get('cc', i).get(0) for i in range(101, 109)] == [led.get('cc', 89).get(0)] * 8,
      [led.get('cc', i).get(0) for i in range(101, 109)])
check('all 64 pads start at 0, faintly lit', val(0, 0) == 0 and led.get('note', pad(0, 0)).get(0) not in (0, None), led.get('note', pad(0, 0)))

# Exact RGB colours (LPP MK3 SysEx), so a pad keeps its hue at any value
def rgb_sent(note):
    """Last RGB sent to a pad by SysEx F0 00 20 29 02 0E 03 (3 led r g b)... F7."""
    last = None
    for msg in c.sent:
        if len(msg) > 8 and tuple(msg[:7]) == (240, 0, 32, 41, 2, 14, 3) and msg[-1] == 247:
            specs = msg[7:-1]
            for i in range(0, len(specs), 5):
                if specs[i] == 3 and specs[i + 1] == note:
                    last = tuple(specs[i + 2:i + 5])
    return last
check('pads are lit with RGB SysEx (5 bytes per pad, one message for all)', rgb_sent(pad(0, 0)) is not None and rgb_sent(pad(7, 7)) is not None
      and all(0 <= b <= 127 for m in c.sent if len(m) > 3 for b in m[1:-1]),
      rgb_sent(pad(0, 0)))
# Pads: hold to raise, speed from velocity
press(cs, 'note', pad(0, 0), 127)
check('hard press: nudged at once, pad white while held', 0 < val(0, 0) < 5 and led.get('note', pad(0, 0)).get(0) == 3, val(0, 0))
run(1.0)
hard = val(0, 0)
release(cs, 'note', pad(0, 0))
press(cs, 'note', pad(0, 1), 20); run(1.0); release(cs, 'note', pad(0, 1))
soft = val(0, 1)
check('holding raises the value; hard hits much faster than soft', hard > 60 and 0 < soft < 20, (hard, soft))
run(1.0)
check('released: the value stays', val(0, 0) == hard and val(0, 1) == soft)
check('pad brightness follows the value', led.get('note', pad(0, 0)).get(0) != led.get('note', pad(0, 1)).get(0))
press(cs, 'note', pad(0, 0), 127); run(5.0); release(cs, 'note', pad(0, 0))
check('values stop at 127', val(0, 0) == 127.0, val(0, 0))
full, low = rgb_sent(pad(0, 0)), rgb_sent(pad(0, 1))
check('full value: the pad\'s colour at full brightness (0-127 per channel)', full == tuple(int(round(((0x0090FF >> sh) & 0xFF) * 127 / 255.0)) for sh in (16, 8, 0)) and max(full) <= 127, full)
check('lower value: same hue, only dimmer (no palette colour hopping)',
      low[2] < full[2] and low[0] == 0 and abs(low[1] / float(low[2]) - full[1] / float(full[2])) < 0.05, (low, full))

# Shift / Clear + pad -> 0
press(cs, 'cc', SHIFT); tap(cs, 'note', pad(0, 1)); release(cs, 'cc', SHIFT)
check('Shift + pad: back to 0', val(0, 1) == 0.0, val(0, 1))
press(cs, 'note', pad(0, 2), 127); run(0.5); release(cs, 'note', pad(0, 2))
press(cs, 'cc', CLEAR); tap(cs, 'note', pad(0, 2)); release(cs, 'cc', CLEAR)
check('Clear + pad: back to 0', val(0, 2) == 0.0)

# Duplicate + pad, then other pads
press(cs, 'cc', DUP); tap(cs, 'note', pad(0, 0)); tap(cs, 'note', pad(3, 3)); tap(cs, 'note', pad(7, 7)); release(cs, 'cc', DUP)
check('Duplicate + pad, then pads: value copied to each', val(3, 3) == 127.0 and val(7, 7) == 127.0 and val(0, 0) == 127.0)
check('Live says what is copied', any('copy pad 1-1' in m for m in c.messages), c.messages[-2:])

# Scene buttons: hold to raise that row; Shift + scene: row to 0
press(cs, 'cc', 79)                     # second scene button = row 2
run(1.0)
row2 = [val(1, col) for col in range(8)]
release(cs, 'cc', 79)
check('holding a scene button raises its whole row (medium speed)', all(5 < v < 60 for v in row2) and len(set(row2)) == 1, row2)
check('...other rows untouched', val(2, 0) == 0.0)
press(cs, 'cc', SHIFT); press(cs, 'cc', 79); run(0.5); release(cs, 'cc', 79); release(cs, 'cc', SHIFT)
check('Shift + holding a scene button lowers that row slowly', all(0 < val(1, col) < row2[0] for col in range(8)), [val(1, c_) for c_ in range(8)])
press(cs, 'cc', SHIFT); tap(cs, 'cc', 79); release(cs, 'cc', SHIFT)
check('Shift + quick tap on a scene button: that row to 0 at once', all(val(1, col) == 0.0 for col in range(8)))
press(cs, 'cc', 69); now[0] += 0.1; release(cs, 'cc', 69)
check('quick tap on a scene button: just a small nudge up (no jump to max)', all(0 < val(2, col) < 5 for col in range(8)), [val(2, c_) for c_ in range(8)])
for col in range(8): cus._target(2 * 8 + col).value = 127.0
tap(cs, 'cc', 69)
check('...tap again when the whole row is at max: back to 0', all(val(2, col) == 0.0 for col in range(8)))
press(cs, 'cc', 69); run(0.5); release(cs, 'cc', 69)
check('holding past the tap time: the row stays where the slow rise got to', all(0 < val(2, col) < 127 for col in range(8)))
press(cs, 'cc', SHIFT); tap(cs, 'cc', 69); release(cs, 'cc', SHIFT)

# Column buttons (row below the pads): same as the scene buttons, on columns
press(cs, 'cc', 103); run(1.0); release(cs, 'cc', 103)
col3 = [val(r, 2) for r in range(8)]
check('holding a column button raises that column slowly', all(5 < v < 60 for v in col3) and val(0, 3) == 0.0 or all(5 < v < 60 for v in col3[1:]), col3)
check('...other columns untouched', val(4, 3) == 0.0 and val(4, 1) == 0.0, (val(4, 3), val(4, 1)))
before = val(4, 2)
press(cs, 'cc', SHIFT); press(cs, 'cc', 103); run(0.5); release(cs, 'cc', 103); release(cs, 'cc', SHIFT)
check('Shift + hold a column button lowers it slowly', 0 < val(4, 2) < before, (before, val(4, 2)))
press(cs, 'cc', SHIFT); press(cs, 'cc', 103); run(0.5); release(cs, 'cc', SHIFT)
held = val(4, 2); run(0.5)
check('Shift let go first: the column stops moving', val(4, 2) == held and not cus._ramps, (held, val(4, 2)))
release(cs, 'cc', 103)
check('...and the next Shift + press works (nothing stuck)', not any(b.is_pressed for b in cus.shift_column_buttons))
press(cs, 'cc', SHIFT); tap(cs, 'cc', 103); release(cs, 'cc', SHIFT)
check('Shift + tap a column button: column to 0', all(val(r, 2) == 0.0 for r in range(8)))
for r in range(8): cus._target(r * 8 + 6).value = 127.0
tap(cs, 'cc', 107)
check('tap a column button when the column is all at max: back to 0', all(val(r, 6) == 0.0 for r in range(8)))
tap(cs, 'cc', 107)
check('a plain tap otherwise is just a nudge (no jump to max)', all(0 < val(r, 6) < 5 for r in range(8)))
press(cs, 'cc', SHIFT); tap(cs, 'cc', 107); release(cs, 'cc', SHIFT)
press(cs, 'cc', SHIFT); tap(cs, 'note', pad(0, 0)); release(cs, 'cc', SHIFT)

# Up / Down held: the row of the last scene button pressed; Shift + Up / Down: all to max / 0
cus._selected_line = None
press(cs, 'cc', UP); run(0.3); release(cs, 'cc', UP)
check('Up with no scene button pressed yet: nothing moves, Live says what to do',
      'tap a scene button (a row) or a button below the pads (a column) first' in c.messages[-1] and not cus._ramps, c.messages[-1:])
tap(cs, 'cc', 39)                                      # scene button 6 = row 6 (index 5)
check('the last scene button pressed is lit brighter', led.get('cc', 39).get(0) != led.get('cc', 49).get(0),
      (led.get('cc', 39), led.get('cc', 49)))
others = [val(r, cc) for r in range(8) for cc in range(8) if r != 5]
row6 = val(5, 0)
press(cs, 'cc', UP); run(1.0); release(cs, 'cc', UP)
check('holding Up raises that row only', all(val(5, cc) > row6 for cc in range(8)) and [val(r, cc) for r in range(8) for cc in range(8) if r != 5] == others,
      [val(5, cc) for cc in range(8)])
before = val(5, 5)
press(cs, 'cc', DOWN); run(0.5); release(cs, 'cc', DOWN)
check('holding Down lowers that row only', 0 <= val(5, 5) < before and [val(r, cc) for r in range(8) for cc in range(8) if r != 5] == others,
      (before, val(5, 5)))
tap(cs, 'cc', 89)                                      # select row 1
row1 = val(0, 3)
press(cs, 'cc', UP); run(0.5); release(cs, 'cc', UP)
check('pressing another scene button moves the arrows to its row', val(0, 3) > row1 and val(5, 5) < before, (row1, val(0, 3)))
press(cs, 'cc', UP); run(1.0); release(cs, 'cc', UP)        # (fill so the next checks see every row > 0)
for r_ in range(8):
    for c_ in range(8): cus._target(r_ * 8 + c_).value = max(cus._target(r_ * 8 + c_).value, 1.0)
press(cs, 'cc', SHIFT); tap(cs, 'cc', UP); release(cs, 'cc', SHIFT)
check('Shift + Up: all 64 to 127 at once', all(val(r, cc) == 127.0 for r in range(8) for cc in range(8)))
press(cs, 'cc', SHIFT); tap(cs, 'cc', DOWN); release(cs, 'cc', SHIFT)
check('Shift + Down: all 64 to 0 at once', all(val(r, cc) == 0.0 for r in range(8) for cc in range(8)))
check('session ring not moved by Up/Down in Custom mode', cs._session_ring.scene_offset == 0)

# Links: Quantise + pad links the pad to the control clicked last in Live
vol = T[2].mixer_device.volume
press(cs, 'cc', QUANT); tap(cs, 'note', pad(4, 4)); release(cs, 'cc', QUANT)
check('Quantise + pad with nothing clicked in Live: explains', 'click a control in Live' in c.messages[-1], c.messages[-1:])
song.view.selected_parameter = vol
press(cs, 'cc', QUANT); tap(cs, 'note', pad(4, 4)); release(cs, 'cc', QUANT)
check('click a control, Quantise + pad: linked, Live says to what', cus._links[0][36] is vol and 'T2: Volume' in c.messages[-1], c.messages[-1:])
from Paunchpad.Custom import brightness_color, BRIGHTNESS_STEPS
def lit(rgb, value): return brightness_color(rgb, int(round(value * BRIGHTNESS_STEPS)))
check('a linked pad shows the control\'s value in its track\'s colour', led.get('note', pad(4, 4)).get(0) == lit(T[2].color, 0.85),
      (led.get('note', pad(4, 4)), lit(T[2].color, 0.85)))
vol.value = 0.0
press(cs, 'note', pad(4, 4), 127); run(0.5); release(cs, 'note', pad(4, 4))
check('holding a linked pad raises the Live control', 0.2 < vol.value < 1.0, vol.value)
color = led.get('note', pad(4, 4)).get(0)
vol.value = 1.0; H.tick(cs, 2)
check('moving the control in Live updates the pad', led.get('note', pad(4, 4)).get(0) != color)
r, g, b = rgb_sent(pad(4, 4)); tr = [int(round(((T[2].color >> sh) & 0xFF) * 127 / 255.0)) for sh in (16, 8, 0)]
check('a linked pad at full value shows its track\'s exact colour', abs(r - tr[0]) <= 1 and abs(g - tr[1]) <= 1 and abs(b - tr[2]) <= 1, ((r, g, b), tr))
press(cs, 'cc', SHIFT); tap(cs, 'note', pad(4, 4)); release(cs, 'cc', SHIFT)
check('Shift + linked pad: the control to its minimum', vol.value == 0.0)
dev = T[3].devices[0]
param = dev.parameters[5]
song.view.selected_parameter = param
press(cs, 'cc', QUANT); tap(cs, 'note', pad(4, 5)); release(cs, 'cc', QUANT)
press(cs, 'cc', SHIFT); tap(cs, 'cc', UP); release(cs, 'cc', SHIFT)
check('Shift + Up moves linked controls too', vol.value == 1.0 and param.value == 1.0, (vol.value, param.value))
rack = M.DrumRack(T[1], set([36]))
T[1].devices = (rack,)
send = rack.drum_pads[36].chains[0].devices[0]
simpler_param = send.parameters[2] if hasattr(send, 'parameters') else None
chain_send = rack.drum_pads[36].chains[0].mixer_device.sends[1]
song.view.selected_parameter = chain_send
press(cs, 'cc', QUANT); tap(cs, 'note', pad(5, 0)); release(cs, 'cc', QUANT)
check('can link a Drum Rack chain send', cus._links[0][40] is chain_send)
check('...lit in the colour of the track the rack is on', led.get('note', pad(5, 0)).get(0) == lit(T[1].color, 0.0),
      (led.get('note', pad(5, 0)), lit(T[1].color, 0.0)))
send_a = T[5].mixer_device.sends[0]
song.return_tracks[0].color = 0xFFF034          # yellow return A
song.view.selected_parameter = send_a
press(cs, 'cc', QUANT); tap(cs, 'note', pad(5, 1)); release(cs, 'cc', QUANT)
send_a.value = 1.0; H.tick(cs, 2)
from novation.util import get_midi_color_value_for_track
check('a pad linked to T5\'s Send A is lit in T5\'s colour (as its clips on the grid), not return A\'s',
      led.get('note', pad(5, 1)).get(0) == get_midi_color_value_for_track(T[5]) != get_midi_color_value_for_track(song.return_tracks[0]),
      (led.get('note', pad(5, 1)), lit(0xFFF034, 1.0)))
ret_param = M.Device(song.return_tracks[0], 'Reverb').parameters[3]
object.__setattr__(song.return_tracks[0], 'devices', (ret_param.canonical_parent,))
song.view.selected_parameter = ret_param
press(cs, 'cc', QUANT); tap(cs, 'note', pad(5, 2)); release(cs, 'cc', QUANT)
ret_param.value = 1.0; H.tick(cs, 2)
check('a knob on return A is lit in return A\'s colour', led.get('note', pad(5, 2)).get(0) == get_midi_color_value_for_track(song.return_tracks[0]),
      (led.get('note', pad(5, 2)), get_midi_color_value_for_track(song.return_tracks[0])))
check('a device parameter pad takes its track\'s colour', led.get('note', pad(4, 5)).get(0) == lit(T[3].color, param.value),
      (led.get('note', pad(4, 5)), lit(T[3].color, param.value)))

# Saved in the Live Set, restored when it's reopened (even if tracks move)
press(cs, 'note', pad(7, 0), 127); run(0.5); release(cs, 'note', pad(7, 0))
saved_value = val(7, 0)
tap(cs, 'cc', 93)   # leaving Custom mode saves what's pending
check('leaving Custom mode saves at once', 'paunchpad_custom' in song._data and not song._data['paunchpad_custom'].count('null') == 512)
song.tracks = (T[3], T[0], T[1], T[2]) + tuple(T[4:])
cs.disconnect()
cs, _, c = H.make(song=song)
cus = cs._custom
check('reopening: pad values restored', abs(cus._target(56).value - round(saved_value)) < 1e-9, (cus._target(56).value, saved_value))
check('reopening: links restored to the same controls, though tracks moved',
      cus._links[0][36] is vol and cus._links[0][37] is param and cus._links[0][40] is chain_send,
      (cus._links[0][36], cus._links[0][37], cus._links[0][40]))

# Mode interplay
led = H.Led(c)
press(cs, 'cc', SHIFT); tap(cs, 'cc', 96); release(cs, 'cc', SHIFT)
tap(cs, 'cc', 4)
check('Volume from Custom mode -> session + volume faders', cs._main_modes.selected_mode == 'session' and cs._mixer_modes.selected_mode == 'volume')
press(cs, 'cc', SHIFT); tap(cs, 'cc', 96); release(cs, 'cc', SHIFT)
check('Custom mode drops the faders', cs._mixer_modes.selected_mode == 'track_select' and cs._main_modes.selected_mode == 'custom_controls')
for cc, mode in ((6, 'sends'), (7, 'device'), (5, 'pan')):
    press(cs, 'cc', SHIFT); tap(cs, 'cc', 96); release(cs, 'cc', SHIFT)
    tap(cs, 'cc', cc)
    check('%s straight from Custom mode -> session + %s' % (mode.title(), mode), cs._main_modes.selected_mode == 'session' and cs._mixer_modes.selected_mode == mode,
          (cs._main_modes.selected_mode, cs._mixer_modes.selected_mode))
    tap(cs, 'cc', cc)
for cc, mode in ((2, 'mute'), (3, 'solo'), (1, 'arm')):
    press(cs, 'cc', SHIFT); tap(cs, 'cc', 96); release(cs, 'cc', SHIFT)
    tap(cs, 'cc', cc)
    check('%s from Custom mode -> session, track buttons %s tracks' % (mode.title(), mode), cs._main_modes.selected_mode == 'session' and cs._mixer_modes.selected_mode != 'track_select',
          (cs._main_modes.selected_mode, cs._mixer_modes.selected_mode))
    tap(cs, 'cc', cc)
# Entering Custom mode from any mixer mode keeps the column buttons (they
# used to select tracks after coming from a fader mode)
for cc, mode in ((4, 'volume'), (5, 'pan'), (6, 'sends'), (7, 'device'), (2, 'mute'), (None, 'track select')):
    tap(cs, 'cc', 93)
    if cc: tap(cs, 'cc', cc)
    press(cs, 'cc', SHIFT); tap(cs, 'cc', 96); release(cs, 'cc', SHIFT)
    song.view.selected_track = T[0]
    press(cs, 'cc', 103); moving = ('col', 2) in cs._custom._ramps; release(cs, 'cc', 103)
    check('from %s -> Custom: the buttons below the pads move columns, not select tracks' % mode,
          moving and song.view.selected_track is T[0], (moving, song.view.selected_track))
press(cs, 'cc', SHIFT); tap(cs, 'cc', 96); release(cs, 'cc', SHIFT)
press(cs, 'cc', SHIFT); tap(cs, 'cc', 94); release(cs, 'cc', SHIFT)
check('Shift + Note from Custom mode -> Note mode (was: drum A, Shift hidden by Custom mode)', cs._main_modes.selected_mode == 'note_mode', cs._main_modes.selected_mode)
press(cs, 'cc', SHIFT); tap(cs, 'cc', 96); release(cs, 'cc', SHIFT)
tap(cs, 'cc', 96)
check('Custom (no Shift) -> melodic sequencer A', cs._main_modes.selected_mode == 'custom')
tap(cs, 'cc', 93)

# A button below the pads selects its column: Up / Down then raise / lower that column
press(cs, 'cc', SHIFT); tap(cs, 'cc', 96); release(cs, 'cc', SHIFT)
cus = cs._custom
cus._clock = lambda: H.CLOCK[0]
for i in range(64): cus._values[0][i]._value = 64.0
tap(cs, 'cc', 103, dt=0.1)                                     # column 3
H.tick(cs, 2)
check('a button below the pads selects its column (lit brighter), the scene buttons not', cus._selected_line == ('col', 2)
      and led.get('cc', 103).get(0) == Rgb.BLUE.midi_value and led.get('cc', 89).get(0) == Rgb.BLUE_HALF.midi_value,
      (cus._selected_line, led.get('cc', 103), led.get('cc', 89)))
from Paunchpad.Custom import normalized
def colv(): return [normalized(cus._target(r * 8 + 2)) for r in range(8)]     # (some pads are linked to Live controls)
col = colv()
press(cs, 'cc', DOWN); H.CLOCK[0] += 1.0; cus._tick_ramps(); release(cs, 'cc', DOWN)
check('...Down lowers that column (and only it)', all(v < col[r] for r, v in enumerate(colv()))
      and cus._values[0][3].value == 64.0, [round(v, 2) for v in colv()])
check('...Live says which column', c.messages[-1].startswith('SHOW: Paunchpad Custom: column 3: '), c.messages[-1:])
low = colv()
press(cs, 'cc', UP); H.CLOCK[0] += 2.0; cus._tick_ramps(); release(cs, 'cc', UP)
check('...Up raises it', all(v > low[r] for r, v in enumerate(colv())), [round(v, 2) for v in colv()])
tap(cs, 'cc', 59, dt=0.1)                                      # a scene button: row 4 selected instead
check('a scene button selects its row instead', cus._selected_line == ('row', 3), cus._selected_line)
tap(cs, 'cc', 93)

# Live's status bar says what each gesture changes
press(cs, 'cc', SHIFT); tap(cs, 'cc', 96); release(cs, 'cc', SHIFT)
cus = cs._custom
press(cs, 'cc', 69); H.step_faders(cs, 0.3); msg = c.messages[-1]; release(cs, 'cc', 69)
check('Custom mode: holding a scene button shows the row\'s values', msg.startswith('SHOW: Paunchpad Custom: row 3: values '), msg)
song.view.selected_parameter = T[1].mixer_device.volume
press(cs, 'cc', QUANT); tap(cs, 'note', pad(7, 7)); release(cs, 'cc', QUANT)
press(cs, 'note', pad(7, 7), 90); H.step_faders(cs, 0.2); release(cs, 'note', pad(7, 7))
check('...holding a linked pad shows its control and value as Live shows it', c.messages[-1].startswith('SHOW: Paunchpad Custom: pad 8-8: ') and 'Volume' in c.messages[-1], c.messages[-1:])
tap(cs, 'cc', 93)

print('\npassed %d/%d' % (sum(results), len(results)))
print('log warnings/errors:', len(Collect.records))
for r in Collect.records[:3]: print(r[:3000])
