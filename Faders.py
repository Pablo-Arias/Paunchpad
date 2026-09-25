from __future__ import absolute_import, print_function, unicode_literals
from ableton.v2.base import listens, liveobj_valid
from ableton.v2.control_surface.compound_element import CompoundElement
from novation.util import get_midi_color_value_for_track

# Normalized (0..1 of the parameter range) value for each pad, bottom to top.
# Volume tops out at 0 dB (0.85) rather than +6 dB.
VOLUME_STEPS = (0.0, 0.25, 0.4, 0.52, 0.62, 0.7, 0.78, 0.85)
PAN_STEPS = (0.0, 1.0 / 6, 2.0 / 6, 0.5, 0.5, 4.0 / 6, 5.0 / 6, 1.0)
LINEAR_STEPS = tuple(i / 7.0 for i in range(8))

EPSILON = 0.01
OFF = 0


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


class ButtonFaderElement(CompoundElement):
    """
    A vertical column of pads acting as a fader in programmer mode, where the
    Launchpad has no hardware faders. It owns its pads through the resource
    system, so it only reacts (and draws) while a fader mode has grabbed it.
    """

    def __init__(self, buttons, steps=LINEAR_STEPS, bipolar=False, color=None, *a, **k):
        super(ButtonFaderElement, self).__init__(control_elements=buttons, *a, **k)
        self._buttons = list(buttons)
        self._steps = steps
        self._bipolar = bipolar
        self._static_color = color
        self._parameter = None
        self.request_listen_nested_control_elements()

    def mapped_parameter(self):
        return self._parameter

    def connect_to(self, parameter):
        if parameter != self._parameter:
            self._parameter = parameter
            self._on_parameter_value.subject = parameter
        self._update_leds()

    def release_parameter(self):
        self._parameter = None
        self._on_parameter_value.subject = None
        self._update_leds()

    def on_nested_control_element_received(self, control):
        self._update_leds()

    def on_nested_control_element_lost(self, control):
        pass

    def on_nested_control_element_value(self, value, control):
        parameter = self._parameter
        if not value or not liveobj_valid(parameter) or not parameter.is_enabled:
            return
        step = self._steps[self._buttons.index(control)]
        new_value = parameter.min + step * (parameter.max - parameter.min)
        if parameter.is_quantized:
            new_value = round(new_value)
        parameter.value = max(parameter.min, min(parameter.max, new_value))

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

    def _update_leds(self):
        parameter = self._parameter
        if liveobj_valid(parameter):
            value = self._normalized_value()
            color = self._static_color if self._static_color is not None else _color_for_parameter(parameter)
            colors = [color if self._is_lit(i, value) else OFF for i in range(len(self._buttons))]
        else:
            colors = [OFF] * len(self._buttons)
        for button, color in zip(self._buttons, colors):
            if self.owns_control_element(button):
                button.send_value(color)
