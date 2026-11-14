from __future__ import absolute_import, print_function, unicode_literals
from functools import lru_cache
import time
import Live
from ableton.v2.base import clamp, listens, liveobj_valid
from ableton.v2.control_surface.compound_element import CompoundElement
from novation.colors import RGB_COLOR_TABLE
from novation.util import find_nearest_color, get_midi_color_value_for_track

# Normalized (0..1 of the parameter range) value for each pad, bottom to top.
# Volume tops out at 0 dB (0.85) rather than +6 dB.
VOLUME_STEPS = (0.0, 0.25, 0.4, 0.52, 0.62, 0.7, 0.78, 0.85)
PAN_STEPS = (0.0, 1.0 / 6, 2.0 / 6, 0.5, 0.5, 4.0 / 6, 5.0 / 6, 1.0)
LINEAR_STEPS = tuple(i / 7.0 for i in range(8))

EPSILON = 0.001
OFF = 0

# As on the Launchpad X / Pro MK3, faders are velocity sensitive: the fader
# glides to the pressed pad, fast for a hard hit and slowly for a soft one.
# Glide speed as the time a full-range sweep would take: exponential from the
# softest hit to the hardest, so medium hits (~64) take ~0.4 s.
VELOCITY_SENSITIVE = True
SOFTEST_SWEEP_TIME = 2.5
HARDEST_SWEEP_TIME = 0.06
# Device mode's faders: soft hits much slower (8 s for a full sweep at the
# softest, ~0.7 s at 64), hard hits as fast as the others.
DEVICE_SOFTEST_SWEEP_TIME = 8.0
GLIDE_TIMER_MS = 15

# Micro values, as on the Launchpad X / Pro MK3: pressing the pad the fader is
# already on again steps through 4 values between it and the pad below (the
# pad nearer the centre for pan), each press a little higher, then wraps.
MICRO_STEPS = 4
# Brightness of a pad holding a micro value (the pad's colour scaled down).
PARTIAL_BRIGHTNESS = 0.3


def sweep_time_for_velocity(velocity, softest=None):
    softest = SOFTEST_SWEEP_TIME if softest is None else softest
    amount = (clamp(velocity, 1, 127) - 1) / 126.0
    return softest * (HARDEST_SWEEP_TIME / softest) ** amount


def _color_for_parameter(parameter):
    """Colour of the track owning a mixer parameter; sends use the return track's colour."""
    try:
        mixer_device = parameter.canonical_parent
        track = mixer_device.canonical_parent
        sends = list(mixer_device.sends)
        if parameter in sends:
            return_tracks = list(track.canonical_parent.return_tracks)
            index = sends.index(parameter)
            if index < len(return_tracks):
                track = return_tracks[index]
        return get_midi_color_value_for_track(track)
    except (AttributeError, RuntimeError):
        return OFF


@lru_cache(maxsize=None)
def dimmed(color, brightness=PARTIAL_BRIGHTNESS):
    """Nearest palette colour to `color` at `brightness` (0-1); the colour itself
    if that would be black."""
    rgb = dict(RGB_COLOR_TABLE).get(color)
    if not rgb:
        return color
    channels = [int(((rgb >> shift) & 0xFF) * brightness) for shift in (16, 8, 0)]
    dim = find_nearest_color(RGB_COLOR_TABLE, (channels[0] << 16) | (channels[1] << 8) | channels[2])
    return dim if dim != OFF else color


@lru_cache(maxsize=None)
def brightened(color):
    """Nearest palette colour to `color` scaled up to full brightness."""
    rgb = dict(RGB_COLOR_TABLE).get(color)
    if not rgb:
        return color
    channels = [(rgb >> shift) & 0xFF for shift in (16, 8, 0)]
    scale = 255.0 / max(channels)
    channels = [int(c * scale) for c in channels]
    return find_nearest_color(RGB_COLOR_TABLE, (channels[0] << 16) | (channels[1] << 8) | channels[2])


@lru_cache(maxsize=None)
def whitened(color, amount=0.55):
    """Nearest palette colour to `color` at full brightness mixed `amount` of the
    way to white: a pastel of it (white if the palette has nothing closer)."""
    rgb = dict(RGB_COLOR_TABLE).get(color)
    if not rgb:
        return color
    channels = [(rgb >> shift) & 0xFF for shift in (16, 8, 0)]
    scale = 255.0 / max(max(channels), 1)
    channels = [int(c * scale + (255 - c * scale) * amount) for c in channels]
    return find_nearest_color(RGB_COLOR_TABLE, (channels[0] << 16) | (channels[1] << 8) | channels[2])


class ButtonFaderElement(CompoundElement):
    """
    A vertical column of pads acting as a fader in programmer mode, where the
    Launchpad has no hardware faders. It owns its pads through the resource
    system, so it only reacts (and draws) while a fader mode has grabbed it.
    """

    def __init__(self, buttons, steps=LINEAR_STEPS, bipolar=False, color=None, softest_sweep=None, *a, **k):
        super(ButtonFaderElement, self).__init__(control_elements=buttons, *a, **k)
        self._softest_sweep = softest_sweep
        self._buttons = list(buttons)
        self._steps = steps
        self._bipolar = bipolar
        self._static_color = color
        self._parameter = None
        self._clock = time.time
        self._glide_target = None
        self._glide_speed = 0.0
        self._glide_time = 0.0
        self._glide_timer = None
        self._last_pad = None
        self._last_micro = MICRO_STEPS
        self._last_value = None
        self.request_listen_nested_control_elements()

    def mapped_parameter(self):
        return self._parameter

    def connect_to(self, parameter):
        if parameter != self._parameter:
            self._stop_glide()
            self._last_pad = None
            self._parameter = parameter
            self._on_parameter_value.subject = parameter
        self._update_leds()

    def release_parameter(self):
        self._stop_glide()
        self._last_pad = None
        self._parameter = None
        self._on_parameter_value.subject = None
        self._update_leds()

    def disconnect(self):
        self._stop_glide()
        super(ButtonFaderElement, self).disconnect()

    def on_nested_control_element_received(self, control):
        self._update_leds()

    def on_nested_control_element_lost(self, control):
        pass

    def on_nested_control_element_value(self, value, control):
        parameter = self._parameter
        if not value or not liveobj_valid(parameter) or not parameter.is_enabled:
            return
        index = self._buttons.index(control)
        if parameter.is_quantized:
            self._stop_glide()
            self._set_normalized(self._steps[index])
            return
        target = self._target_for_press(index)
        if VELOCITY_SENSITIVE:
            self._glide_to(target, value)
        else:
            self._set_normalized(target)

    # --- Micro values ---------------------------------------------------------

    def _neighbour(self, index):
        """The value a pad's micro values start from, or None if it has none."""
        if not self._bipolar:
            return self._steps[index - 1] if index > 0 else None
        step = self._steps[index]
        if step > 0.5:
            return self._steps[index - 1]
        if step < 0.5:
            return self._steps[index + 1]
        return None

    def _micro_value(self, index, micro):
        neighbour = self._neighbour(index)
        step = self._steps[index]
        if neighbour is None:
            return step
        return neighbour + (step - neighbour) * micro / float(MICRO_STEPS)

    def _target_for_press(self, index):
        # Pressing the pad again steps through its micro values, as long as the
        # fader still holds (or is gliding to) the last value set from it.
        current = self._glide_target if self._glide_target is not None else self._normalized_value()
        repeat = (index == self._last_pad and self._last_value is not None
                  and abs(current - self._last_value) <= EPSILON and self._neighbour(index) is not None)
        micro = self._last_micro % MICRO_STEPS + 1 if repeat else MICRO_STEPS
        self._last_pad = index
        self._last_micro = micro
        self._last_value = self._micro_value(index, micro)
        return self._last_value

    # --- Glide ----------------------------------------------------------------

    def _glide_to(self, target, velocity):
        self._glide_target = target
        self._glide_speed = 1.0 / sweep_time_for_velocity(velocity, self._softest_sweep)
        self._glide_time = self._clock()
        if self._glide_timer is None:
            self._glide_timer = Live.Base.Timer(callback=self._on_glide_timer, interval=GLIDE_TIMER_MS, repeat=True)
        self._glide_timer.start()

    def _on_glide_timer(self):
        parameter = self._parameter
        target = self._glide_target
        if target is None or not liveobj_valid(parameter) or not parameter.is_enabled:
            self._stop_glide()
            return
        now = self._clock()
        step = self._glide_speed * (now - self._glide_time)
        self._glide_time = now
        current = self._normalized_value()
        if abs(target - current) <= step:
            self._set_normalized(target)
            self._stop_glide()
        else:
            self._set_normalized(current + step if target > current else current - step)

    def _stop_glide(self):
        self._glide_target = None
        if self._glide_timer is not None:
            self._glide_timer.stop()

    def _set_normalized(self, normalized):
        parameter = self._parameter
        new_value = parameter.min + normalized * (parameter.max - parameter.min)
        if parameter.is_quantized:
            new_value = round(new_value)
        parameter.value = clamp(new_value, parameter.min, parameter.max)

    # --- LEDs -----------------------------------------------------------------

    @listens('value')
    def _on_parameter_value(self):
        self._update_leds()

    def _normalized_value(self):
        parameter = self._parameter
        value_range = parameter.max - parameter.min
        if value_range == 0:
            return 0.0
        return (parameter.value - parameter.min) / value_range

    def _is_lit(self, index, value):
        step = self._steps[index]
        if not self._bipolar:
            return value > EPSILON and step <= value + EPSILON
        if abs(value - 0.5) <= EPSILON:
            return step == 0.5
        if value > 0.5:
            return 0.5 <= step <= value + EPSILON
        return value - EPSILON <= step <= 0.5

    def _is_partial(self, index, value):
        """The value lies between this pad and its neighbour: shown dimmed."""
        neighbour = self._neighbour(index)
        if neighbour is None:
            return False
        low, high = sorted((neighbour, self._steps[index]))
        return low + EPSILON < value < high - EPSILON

    def _update_leds(self):
        parameter = self._parameter
        if liveobj_valid(parameter):
            value = self._normalized_value()
            color = self._static_color if self._static_color is not None else _color_for_parameter(parameter)
            colors = [color if self._is_lit(i, value) else dimmed(color) if self._is_partial(i, value) else OFF
                      for i in range(len(self._buttons))]
        else:
            colors = [OFF] * len(self._buttons)
        for button, color in zip(self._buttons, colors):
            if self.owns_control_element(button):
                button.send_value(color)
