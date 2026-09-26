from __future__ import absolute_import, print_function, unicode_literals
import bisect
import logging
import math
import random
import Live
from ableton.v2.base import clamp, liveobj_valid
from ableton.v2.control_surface.control import ButtonControl, control_list

from .Custom import (BRIGHTNESS_CURVE, BRIGHTNESS_STEPS, FREE_RGB, LINKED_RGB, MIN_BRIGHTNESS, NUM_PADS, NUM_PAGES,
                     WIDTH, CustomModeComponent, PadValue, brightness_color, normalized, pad_name, parameter_name,
                     parameter_rgb, percent_range)

logger = logging.getLogger(__name__)

# LFO mode: the Custom mode's pads, but each one is a slow LFO (a sine) moving
# the Live control it's linked to (Quantise + pad), around where the control
# was left. Every pad has two values, set with the same gestures as Custom
# mode's sliders (hold a pad, rows, columns, Up / Down, Shift / Clear, Duplicate):
#   depth - how far the LFO swings the control (0 = off): the default view;
#   rate  - its speed, from SLOWEST_PERIOD to FASTEST_PERIOD seconds a cycle:
#           tap Quantise to switch between the two views.
# The bottom row (Record Arm ... Stop Clip) picks the LFOs' shape: SHAPES, in
# order; the last one gives each LFO a random shape of the others.
# The LFOs keep running whatever mode is shown.
SLOWEST_PERIOD = 25.0
FASTEST_PERIOD = 4.0
DEFAULT_RATE = 64.0                  # about 10 s a cycle
LFO_TIMER_MS = 30
# Pads are coloured as in Custom mode (the linked control's track colour), as
# bright as their depth (or rate, in the rate view), and their light follows
# their LFO's wave: down to PULSE_FLOOR of that brightness and back.
PULSE_FLOOR = 0.15
MIN_PULSE_PEAK = 0.5                 # a pad with any depth pulses at least this bright
SHAPES = ('sine', 'triangle', 'ramp up', 'ramp down', 'square', 'sample & hold', 'drift', 'random')
SHAPE_SKINS = ('Sine', 'Triangle', 'RampUp', 'RampDown', 'Square', 'SampleHold', 'Drift', 'Random')
SINE, SAMPLE_HOLD, DRIFT, RANDOM = 0, 5, 6, 7
RANDOM_STEPS = 4                     # sample & hold / drift: new random values per cycle
# A control whose value differs from the one its LFO set by more than this
# (fraction of its range) was moved by hand or automation: the LFO re-centres.
# Smaller differences (Live rounding what the script set) are ignored, so the
# centre can't creep.
MOVED_TOLERANCE = 1e-4
STATUS_LOG_TICKS = 2000              # a status line in Log.txt about once a minute


def wave(shape, phase, held=(0.0, 0.0)):
    """An LFO's output (-1 to 1) at a phase (0 to 1). Sample & hold and drift use
    the last two random values (held), drawn RANDOM_STEPS times a cycle."""
    if shape == 1:                                         # triangle, rising from 0 like the sine
        return 4 * phase if phase < 0.25 else 2 - 4 * phase if phase < 0.75 else 4 * phase - 4
    if shape == 2:
        return 2 * phase - 1
    if shape == 3:
        return 1 - 2 * phase
    if shape == 4:
        return 1.0 if phase < 0.5 else -1.0
    if shape == SAMPLE_HOLD:
        return held[1]
    if shape == DRIFT:                                     # smooth glide between the random values
        step = phase * RANDOM_STEPS
        amount = 0.5 - 0.5 * math.cos(math.pi * (step - int(step)))
        return held[0] + (held[1] - held[0]) * amount
    return math.sin(2 * math.pi * phase)


# Volumes and sends (Live's mixer) swing in dB: at full depth, DB_SWING below
# and above the fader, but never above DB_CEILING: near it, the upward half of
# the swing shrinks (down to nothing at the ceiling), the downward half stays.
# Both are set in Config.py (LFO_DB_SWING, LFO_DB_CEILING).
DB_SWING = 10.0
# Other controls: at full depth, SWING_PERCENT % of their current value (how far
# they are above their minimum) below and above it. Config.py: LFO_SWING_PERCENT.
SWING_PERCENT = 15.0
DB_CEILING = -10.0
DB_FLOOR = -100.0                    # stands for -inf dB
DB_TABLE_SIZE = 256                  # samples of a fader's value -> dB curve


def is_mixer_gain(parameter):
    """A track's, return's or chain's volume or send (shown in dB)."""
    mixer = getattr(parameter, 'canonical_parent', None)
    return mixer is not None and (parameter == getattr(mixer, 'volume', None)
                                  or any(parameter == send for send in getattr(mixer, 'sends', ())))


def parse_db(text):
    """'-12.3 dB' -> -12.3; '-inf dB' -> DB_FLOOR; None if not in dB."""
    text = str(text).strip()
    if not text.endswith('dB'):
        return None
    number = text[:-2].strip()
    if number in ('-inf', '-\u221e'):
        return DB_FLOOR
    try:
        return max(DB_FLOOR, float(number))
    except ValueError:
        return None


class DbCurve(object):
    """A fader's value <-> dB, sampled from Live's own display (str_for_value)."""

    def __init__(self, parameter):
        low, high = parameter.min, parameter.max
        self.values = [low + (high - low) * i / float(DB_TABLE_SIZE - 1) for i in range(DB_TABLE_SIZE)]
        dbs = [parse_db(parameter.str_for_value(v)) for v in self.values]
        if any(db is None for db in dbs):
            raise ValueError('not in dB')
        for i in range(1, len(dbs)):               # keep it rising, for the way back
            dbs[i] = max(dbs[i], dbs[i - 1])
        self.dbs = dbs

    def db(self, value):
        position = clamp((value - self.values[0]) / (self.values[-1] - self.values[0]), 0.0, 1.0) * (DB_TABLE_SIZE - 1)
        i = min(int(position), DB_TABLE_SIZE - 2)
        return self.dbs[i] + (self.dbs[i + 1] - self.dbs[i]) * (position - i)

    def value(self, db):
        db = clamp(db, self.dbs[0], self.dbs[-1])
        i = clamp(bisect.bisect_left(self.dbs, db) - 1, 0, DB_TABLE_SIZE - 2)
        while i < DB_TABLE_SIZE - 2 and self.dbs[i + 1] < db:
            i += 1
        span = self.dbs[i + 1] - self.dbs[i]
        amount = (db - self.dbs[i]) / span if span else 0.0
        return self.values[i] + (self.values[i + 1] - self.values[i]) * clamp(amount, 0.0, 1.0)


def db_swing(centre, depth, wave_value, swing=DB_SWING, ceiling=DB_CEILING):
    """The dB an LFO puts a fader at: centre +- depth * swing, the upward half
    shrunk so it never goes above the ceiling (or above the centre, if that's
    already over it)."""
    amount = depth * swing
    if wave_value < 0:
        return centre + wave_value * amount
    top = min(centre + amount, max(centre, ceiling))
    return centre + wave_value * (top - centre)


class Centre(object):
    """What a Custom mode pad linked to a parameter an LFO moves controls: the
    place the LFO swings around. Looks enough like a Live parameter for the
    Custom mode (ParameterRamp, sliders)."""

    def __init__(self, lfo, parameter):
        self._lfo = lfo
        self._parameter = parameter
        self.min, self.max = parameter.min, parameter.max
        self.is_quantized = parameter.is_quantized

    @property
    def is_enabled(self):
        return liveobj_valid(self._parameter) and self._parameter.is_enabled

    @property
    def value(self):
        state = self._lfo.modulation_of(self._parameter)
        return self._parameter.value if state is None else state['base']

    @value.setter
    def value(self, value):
        state = self._lfo.modulation_of(self._parameter)
        if state is None:
            self._parameter.value = value
        else:
            state['base'] = clamp(value, self.min, self.max)


def period_for_rate(rate):
    """Seconds per cycle for a 0-127 rate: 25 s (0) to 4 s (127), evenly on a log scale."""
    amount = clamp(rate, 0.0, 127.0) / 127.0
    return SLOWEST_PERIOD * (FASTEST_PERIOD / SLOWEST_PERIOD) ** amount


class LfoModeComponent(CustomModeComponent):
    DATA_KEY = 'paunchpad_lfo'
    MESSAGE_PREFIX = 'Paunchpad LFO'
    shape_buttons = control_list(ButtonControl, control_count=len(SHAPES))   # the bottom row

    def __init__(self, *a, **k):
        self._db_swing = float(k.pop('db_swing', DB_SWING))
        self._db_ceiling = float(k.pop('db_ceiling', DB_CEILING))
        self._swing_percent = float(k.pop('swing_percent', SWING_PERCENT))
        self._db_curves = {}                       # parameter -> DbCurve (None: not a fader in dB)
        # Before the Custom mode's __init__, which loads the saved shapes.
        self._random = random.Random()
        self._shape = SINE
        self._pad_shapes = [SINE] * NUM_PADS       # each LFO's own shape, for 'random'
        self._steps = [-1] * NUM_PADS              # sample & hold / drift: the current random step
        self._held = [(0.0, 0.0)] * NUM_PADS
        super(LfoModeComponent, self).__init__(*a, **k)
        self._rate_view = False
        self._phases = [0.0] * NUM_PADS
        self._modulated = {}          # pad -> {'parameter', 'base', 'last'} while its LFO moves a control
        self._lfo_time = self._clock()
        self._update_shape_leds()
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

    _custom_links = None    # set by the script: Custom mode's links (page 1)

    def _on_quantize_pressed(self):
        # Duplicate + Quantise: copy on the press, so letting go of Duplicate
        # first doesn't turn it into a plain Quantise tap (depths / rates).
        logger.info('Paunchpad LFO: Quantise pressed (Duplicate %s)', 'held' if self.duplicate_button.is_pressed else 'not held')
        if self.duplicate_button.is_pressed:
            self._quantize_used = True
            self._copy_custom_links()

    def _on_quantize_tapped(self):
        self._rate_view = not self._rate_view
        logger.info('Paunchpad LFO: %s view', 'rate' if self._rate_view else 'depth')
        self._stop_all_ramps()
        self._show_message('Paunchpad LFO: %s (tap Quantise for %s)' % (
            'RATES: the pads set how fast each LFO moves (25 s to 4 s)' if self._rate_view else 'DEPTHS: the pads set how far each LFO moves',
            'depths' if self._rate_view else 'rates'))
        self._update_leds()

    # --- Shapes: the bottom row --------------------------------------------------

    @shape_buttons.pressed
    def shape_buttons(self, button):
        self._set_shape(button.index)

    def _set_shape(self, shape):
        self._shape = shape
        if shape == RANDOM:                        # again: a new draw
            self._pad_shapes = [self._random.randrange(RANDOM) for _ in range(NUM_PADS)]
            self._show_message('Paunchpad LFO: shape: random, a different one for each LFO (press again for others)')
        else:
            self._show_message('Paunchpad LFO: shape: %s' % SHAPES[shape])
        self._update_shape_leds()
        self._save_task.restart()

    def _shape_of(self, index):
        return self._pad_shapes[index] if self._shape == RANDOM else self._shape

    def _wave(self, index):
        return wave(self._shape_of(index), self._phases[index], self._held[index])

    def _update_shape_leds(self):
        for index, button in enumerate(self.shape_buttons):
            button.color = 'Lfo.%s%s' % (SHAPE_SKINS[index], 'On' if index == self._shape else 'Off')

    def update(self):
        super(LfoModeComponent, self).update()
        self._update_shape_leds()

    def _link(self, index):
        """The control a pad's LFO moves: its own link, or else the control the
        same pad has in Custom mode (so both modes play the same controls)."""
        own = self._links[0][index]
        if liveobj_valid(own):
            return own
        custom = self._custom_links() if self._custom_links else ()
        return custom[index] if index < len(custom) and liveobj_valid(custom[index]) else None

    def _entry_message(self):
        linked = sum(1 for index in range(NUM_PADS) if liveobj_valid(self._link(index)))
        if not linked:
            return ('Paunchpad LFO mode: no pad linked yet. Click a control in Live, then hold Quantise + pad '
                    '(or Duplicate + Quantise: the same links as Custom mode)')
        running = sum(1 for index in range(NUM_PADS) if liveobj_valid(self._link(index)) and self._depth(index))
        return 'Paunchpad LFO mode: %d pad(s) linked, %d LFO(s) running (hold a pad for depth; tap Quantise for rates)' % (linked, running)

    def on_enabled_changed(self):
        super(LfoModeComponent, self).on_enabled_changed()
        if self.is_enabled():
            self._lfo_timer.start()            # (again: in case it didn't start while loading)
            logger.info('%s; timer ticks so far: %d', self._entry_message(), self._ticks)

    def _copy_custom_links(self):
        """Duplicate + Quantise: each pad linked in Custom mode gets the same control
        here (its depth stays as it is: 0 = off until you raise it)."""
        links = self._custom_links() if self._custom_links else []
        copied = 0
        for index, link in enumerate(links[:NUM_PADS]):
            if liveobj_valid(link):
                self._links[0][index] = link
                copied += 1
        self._show_message('Paunchpad LFO: %d pad(s) linked to the same controls as in Custom mode%s' % (
            copied, '' if copied else ' (link pads there first)'))
        logger.info('Paunchpad LFO: copied %d link(s) from Custom mode', copied)
        self._update_link_listeners()
        self._save_task.restart()
        self._update_leds()

    def _update_link_listeners(self):
        super(LfoModeComponent, self)._update_link_listeners()
        # The linked controls move all the time: the LEDs follow the LFO timer instead.
        self._CustomModeComponent__on_linked_value_changed.replace_subjects([])

    # --- The LFOs --------------------------------------------------------------

    _ticks = 0
    _error_logged = False

    def _tick_lfos(self):
        # Live may drop an error raised in a timer callback without a trace: log it.
        try:
            self._advance_lfos()
        except Exception:
            if not self._error_logged:
                self._error_logged = True
                logger.exception('Paunchpad LFO: error in the LFO timer')

    def _advance_lfos(self):
        self._ticks += 1
        if self._ticks == 1:
            logger.info('Paunchpad LFO: timer running')
        now = self._clock()
        elapsed, self._lfo_time = now - self._lfo_time, now
        elapsed = clamp(elapsed, 0.0, 1.0)
        links = [self._link(index) for index in range(NUM_PADS)]
        for index in range(NUM_PADS):
            self._phases[index] = (self._phases[index] + elapsed / self._period(index)) % 1.0
            step = int(self._phases[index] * RANDOM_STEPS)
            if step != self._steps[index]:             # sample & hold / drift: the next random value
                self._steps[index] = step
                self._held[index] = (self._held[index][1], self._random.uniform(-1.0, 1.0))
            self._modulate(index, links[index])
        if self.is_enabled():
            self._update_leds()
        if self._ticks % STATUS_LOG_TICKS == 0:
            self._log_status()

    def _shown(self, parameter, value):
        try:
            return parameter.str_for_value(value)
        except (AttributeError, RuntimeError):
            return '%.3f' % value

    def _log_status(self):
        running = sorted(self._modulated.items())
        sample = ', '.join('%s %s (centre %s)' % (pad_name(index), self._shown(state['parameter'], state['parameter'].value),
                                                   self._shown(state['parameter'], state['base']))
                           for index, state in running[:4] if liveobj_valid(state['parameter']))
        logger.info('Paunchpad LFO status: %d LFO(s) moving controls, %d ticks. %s', len(running), self._ticks, sample)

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
            logger.info('Paunchpad LFO: pad %s starts moving %s (depth %d%%, one cycle every %.1f s, %s)', pad_name(index),
                        parameter_name(parameter), round(depth * 100), self._period(index),
                        'in dB' if self._db_curve(parameter) is not None else 'in %')
        elif abs(parameter.value - state['last']) > MOVED_TOLERANCE * (parameter.max - parameter.min):
            # Moved by hand (or automation): the LFO swings around it now.
            now = self._clock()
            if now - state.get('logged', -60.0) >= 10.0:
                state['logged'] = now
                logger.info('Paunchpad LFO: pad %s: %s moved outside the LFO (%s -> %s): swinging around it now',
                            pad_name(index), parameter_name(parameter), self._shown(parameter, state['base']),
                            self._shown(parameter, parameter.value))
            state['base'] = parameter.value
        curve = self._db_curve(parameter)
        if curve is not None:
            db = db_swing(curve.db(state['base']), depth, self._wave(index), self._db_swing, self._db_ceiling)
            value = clamp(curve.value(db), parameter.min, parameter.max)
        else:
            swing = depth * self._swing_percent / 100.0 * (state['base'] - parameter.min) * self._wave(index)
            value = clamp(state['base'] + swing, parameter.min, parameter.max)
        if parameter.is_quantized:
            value = round(value)
        if value != parameter.value:
            parameter.value = value
        state['last'] = parameter.value

    def _db_curve(self, parameter):
        if parameter not in self._db_curves:
            curve = None
            if is_mixer_gain(parameter):
                try:
                    curve = DbCurve(parameter)
                except (AttributeError, RuntimeError, ValueError) as e:
                    logger.info('Paunchpad LFO: %s is not in dB (%s): full-range swing', getattr(parameter, 'name', '?'), e)
            self._db_curves[parameter] = curve
        return self._db_curves[parameter]

    def modulation_of(self, parameter):
        for state in self._modulated.values():
            if state['parameter'] == parameter:
                return state
        return None

    def centre_for(self, parameter):
        """For the Custom mode: a pad linked to this parameter moves the place its
        LFO swings around (the parameter itself when no LFO moves it)."""
        return Centre(self, parameter)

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
        if not self._depth(index):
            return level                   # LFO off: a still pad, as in Custom mode
        # A running LFO: the pad's light follows its wave (a square blinks...).
        peak = max(level, MIN_PULSE_PEAK)
        pulse = PULSE_FLOOR + (1.0 - PULSE_FLOOR) * (0.5 + 0.5 * self._wave(index))
        return MIN_BRIGHTNESS + (peak - MIN_BRIGHTNESS) * pulse

    def _pad_base_rgb(self, index):
        link = self._link(index)
        if liveobj_valid(link):
            if link not in self._link_colors:          # a Custom mode pad's control
                self._link_colors[link] = parameter_rgb(self.song, link)
            rgb = self._link_colors.get(link)
            return LINKED_RGB if rgb is None else rgb
        return FREE_RGB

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
            # Always lit (Quantise switches views): dim white for depths, red for rates.
            self.quantize_button.color = 'Lfo.RateViewOn' if self._rate_view else 'Lfo.RateViewOff'

    # --- What changes (Live's status bar) ----------------------------------------

    def _pad_summary(self, index):
        link = self._link(index)
        name = parameter_name(link) if liveobj_valid(link) else 'not linked'
        if self._rate_view:
            return 'one cycle every %.1f s (%s)' % (self._period(index), name)
        depth = self._depth(index)
        if not depth:
            return 'LFO off (%s)' % name
        if not liveobj_valid(link):
            return 'depth %d%% (not linked)' % round(depth * 100)
        if self._db_curve(link) is not None:
            swing = '+-%.1f dB' % (depth * self._db_swing)
        else:
            swing = '+-%d%% of its value' % round(depth * self._swing_percent)
        return 'depth %d%%: %s %s' % (round(depth * 100), name, swing)

    def _line_summary(self, pads):
        pads = list(pads)
        if self._rate_view:
            periods = [self._period(index) for index in pads]
            low, high = min(periods), max(periods)
            if high - low < 0.05:
                return 'one cycle every %.1f s' % low
            return 'cycles of %.1f-%.1f s' % (low, high)
        depths = [self._depth(index) * 100 for index in pads]
        if max(depths) == 0:
            return 'LFOs off'
        return 'depth %s' % percent_range(depths)

    def _on_pad_released(self, index):
        link = self._link(index)
        logger.info('Paunchpad LFO: pad %s released: depth %d%%, rate %d (one cycle every %.1f s), %s', pad_name(index),
                    round(self._depth(index) * 100), round(self._rates_for(0)[index].value), self._period(index),
                    'linked to ' + parameter_name(link) if liveobj_valid(link) else 'not linked')

    # --- Saving: rates too -------------------------------------------------------

    def _save_page_extra(self, page, saved):
        saved['rates'] = [int(round(v.value)) for v in self._rates_for(page)]
        saved['shape'] = self._shape
        saved['shapes'] = list(self._pad_shapes)

    def _load_page_extra(self, page, saved):
        for index, value in enumerate(saved.get('rates', [])[:NUM_PADS]):
            self._rates_for(page)[index]._value = clamp(float(value), 0.0, 127.0)
        if page == 0:
            shapes = [int(s) for s in saved.get('shapes', []) if 0 <= int(s) < RANDOM]
            if len(shapes) == NUM_PADS:
                self._pad_shapes = shapes
            if 0 <= int(saved.get('shape', SINE)) < len(SHAPES):
                self._shape = int(saved.get('shape', SINE))
