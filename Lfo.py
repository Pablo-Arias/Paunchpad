from __future__ import absolute_import, print_function, unicode_literals
import math
import Live
from ableton.v2.base import clamp, liveobj_valid

from .Custom import (BRIGHTNESS_CURVE, BRIGHTNESS_STEPS, FREE_RGB, LINKED_RGB, MIN_BRIGHTNESS, NUM_PADS, NUM_PAGES,
                     WIDTH, CustomModeComponent, PadValue, brightness_color, normalized, pad_name)

# LFO mode: the Custom mode's pads, but each one is a slow LFO (a sine) moving
# the Live control it's linked to (Quantise + pad), around where the control
# was left. Every pad has two values, set with the same gestures as Custom
# mode's sliders (hold a pad, rows, columns, Up / Down, Shift / Clear, Duplicate):
#   depth - how far the LFO swings the control (0 = off): the default view;
#   rate  - its speed, from SLOWEST_PERIOD to FASTEST_PERIOD seconds a cycle:
#           tap Quantise to switch between the two views.
# The LFOs keep running whatever mode is shown.
SLOWEST_PERIOD = 25.0
FASTEST_PERIOD = 4.0
DEFAULT_RATE = 64.0                  # about 10 s a cycle
LFO_TIMER_MS = 30
DEPTH_RGB = FREE_RGB                 # an unlinked pad in the depth view
RATE_RGB = 0xFFA000                  # every pad in the rate view (amber)
PULSE = 0.45                         # how much a pad's light swings with its LFO
MIN_PULSE_PEAK = 0.35                # a pad with any depth pulses at least this bright


def period_for_rate(rate):
    """Seconds per cycle for a 0-127 rate: 25 s (0) to 4 s (127), evenly on a log scale."""
    amount = clamp(rate, 0.0, 127.0) / 127.0
    return SLOWEST_PERIOD * (FASTEST_PERIOD / SLOWEST_PERIOD) ** amount


class LfoModeComponent(CustomModeComponent):
    DATA_KEY = 'paunchpad_lfo'
    MESSAGE_PREFIX = 'Paunchpad LFO'

    def __init__(self, *a, **k):
        super(LfoModeComponent, self).__init__(*a, **k)
        self._rate_view = False
        self._phases = [0.0] * NUM_PADS
        self._modulated = {}          # pad -> {'parameter', 'base', 'last'} while its LFO moves a control
        self._lfo_time = self._clock()
        self._lfo_timer = Live.Base.Timer(callback=self._tick_lfos, interval=LFO_TIMER_MS, repeat=True)
        self._lfo_timer.start()

    # --- Depth / rate ----------------------------------------------------------

    def _rates_for(self, page):
        if not hasattr(self, '_rates'):
            self._rates = [[PadValue(DEFAULT_RATE, on_change=self._on_values_changed) for _ in range(NUM_PADS)]
                           for _ in range(NUM_PAGES)]
        return self._rates[page]

    def _target(self, index, page=None):
        # The pads edit the LFOs' depth (or rate), never the linked control itself.
        page = self._page if page is None else page
        return self._rates_for(page)[index] if self._rate_view else self._values[page][index]

    def _depth(self, index):
        return normalized(self._values[0][index])

    def _period(self, index):
        return period_for_rate(self._rates_for(0)[index].value)

    def _on_quantize_tapped(self):
        self._rate_view = not self._rate_view
        self._stop_all_ramps()
        self._show_message('Paunchpad LFO: %s (tap Quantise for %s)' % (
            'RATES: the pads set how fast each LFO moves (25 s to 4 s)' if self._rate_view else 'DEPTHS: the pads set how far each LFO moves',
            'depths' if self._rate_view else 'rates'))
        self._update_leds()

    def _update_link_listeners(self):
        super(LfoModeComponent, self)._update_link_listeners()
        # The linked controls move all the time: the LEDs follow the LFO timer instead.
        self._CustomModeComponent__on_linked_value_changed.replace_subjects([])

    # --- The LFOs --------------------------------------------------------------

    def _tick_lfos(self):
        now = self._clock()
        elapsed, self._lfo_time = now - self._lfo_time, now
        elapsed = clamp(elapsed, 0.0, 1.0)
        links = self._links[0]
        for index in range(NUM_PADS):
            self._phases[index] = (self._phases[index] + elapsed / self._period(index)) % 1.0
            self._modulate(index, links[index])
        if self.is_enabled():
            self._update_leds()

    def _modulate(self, index, parameter):
        state = self._modulated.get(index)
        depth = self._depth(index)
        if state is not None and (state['parameter'] != parameter or not depth or not liveobj_valid(parameter)):
            self._release(index)           # unlinked, relinked or depth 0: the control goes back
            state = None
        if not depth or not liveobj_valid(parameter) or not parameter.is_enabled:
            return
        if state is None:
            state = self._modulated[index] = {'parameter': parameter, 'base': parameter.value, 'last': parameter.value}
        elif abs(parameter.value - state['last']) > 1e-6:
            state['base'] = parameter.value    # moved by hand (or automation): the LFO swings around it now
        swing = 0.5 * depth * (parameter.max - parameter.min) * math.sin(2 * math.pi * self._phases[index])
        value = clamp(state['base'] + swing, parameter.min, parameter.max)
        if parameter.is_quantized:
            value = round(value)
        if value != parameter.value:
            parameter.value = value
        state['last'] = parameter.value

    def _release(self, index):
        state = self._modulated.pop(index, None)
        if state is not None and liveobj_valid(state['parameter']):
            parameter = state['parameter']
            parameter.value = clamp(state['base'], parameter.min, parameter.max)

    def disconnect(self):
        self._lfo_timer.stop()
        for index in list(self._modulated):
            self._release(index)          # leave every control where it was set
        super(LfoModeComponent, self).disconnect()

    # --- LEDs: every pad breathes with its LFO ---------------------------------

    def _pad_level(self, index):
        value = normalized(self._target(index))
        level = MIN_BRIGHTNESS + (1.0 - MIN_BRIGHTNESS) * value ** BRIGHTNESS_CURVE
        if not value:
            return level
        # Any LFO with some depth (or rate, in the rate view) visibly breathes.
        peak = max(level, MIN_PULSE_PEAK)
        pulse = 1.0 - PULSE * 0.5 * (1.0 - math.sin(2 * math.pi * self._phases[index]))
        return MIN_BRIGHTNESS + (peak - MIN_BRIGHTNESS) * pulse

    def _pad_base_rgb(self, index):
        if self._rate_view:
            return RATE_RGB
        link = self._links[0][index]
        if liveobj_valid(link):
            rgb = self._link_colors.get(link)
            return LINKED_RGB if rgb is None else rgb
        return DEPTH_RGB

    def _pad_rgb(self, index):
        if not self._is_slider_page():
            return (0, 0, 0)
        if index in self._held_pads or index == self._duplicate_source:
            return (127, 127, 127)
        rgb, level = self._pad_base_rgb(index), self._pad_level(index)
        return tuple(min(127, int(round(((rgb >> shift) & 0xFF) * level * 127 / 255.0))) for shift in (16, 8, 0))

    def _pad_color(self, index):
        if not self._is_slider_page():
            return 0
        if index in self._held_pads or index == self._duplicate_source:
            return 3
        return brightness_color(self._pad_base_rgb(index), int(round(normalized(self._target(index)) * BRIGHTNESS_STEPS)))

    def _update_leds(self):
        super(LfoModeComponent, self)._update_leds()
        if self.is_enabled():
            self.quantize_button.color = 'DefaultButton.On' if self._rate_view else 'DefaultButton.Off'

    def _on_pad_released(self, index):
        if self._rate_view:
            self._show_message('Paunchpad LFO: pad %s: one cycle every %.1f s' % (pad_name(index), self._period(index)))

    # --- Saving: rates too -------------------------------------------------------

    def _save_page_extra(self, page, saved):
        saved['rates'] = [int(round(v.value)) for v in self._rates_for(page)]

    def _load_page_extra(self, page, saved):
        for index, value in enumerate(saved.get('rates', [])[:NUM_PADS]):
            self._rates_for(page)[index]._value = clamp(float(value), 0.0, 127.0)
