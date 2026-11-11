from __future__ import absolute_import, print_function, unicode_literals
from ableton.v2.base import clamp, liveobj_valid

# How fast a held pad moves a parameter, as a fraction of its full range per
# second: the softest hit sweeps the range in ~25 s, the hardest in ~1.7 s
# (Custom mode). Ramps are driven by a ~15 ms timer, so the hardest hit moves
# under 1% per update and feels like a continuous sweep.
MIN_SPEED = 0.04
MAX_SPEED = 0.6
# The drum sequencer's sound controls (blue - / red +) react more to velocity:
# the hardest hit sweeps in 1 s (1.5% per update), a medium one (90) in ~2.6 s.
SOUND_CONTROL_MAX_SPEED = 1.0
# A press first nudges the parameter as far as holding the pad this long
# would (0.1% for the softest tap, ~2% for the hardest, 3% on the sound
# controls), so taps do something.
TAP_TIME = 0.03
# Holding sweeps right away (no pause between the nudge and the sweep).
HOLD_DELAY = 0.0
# Stepped (quantized) parameters repeat one step every this many seconds.
SLOW_REPEAT = 0.4
FAST_REPEAT = 0.05


def velocity_amount(velocity):
    """0.0 for the softest hit, 1.0 for the hardest."""
    return (clamp(velocity, 1, 127) - 1) / 126.0


def speed_for_velocity(velocity, max_speed=MAX_SPEED):
    # Exponential, so soft hits give fine control and hard hits move fast.
    return MIN_SPEED * (max_speed / MIN_SPEED) ** velocity_amount(velocity)


def repeat_for_velocity(velocity):
    return SLOW_REPEAT + (FAST_REPEAT - SLOW_REPEAT) * velocity_amount(velocity)


class ParameterRamp(object):
    """Moves one device parameter down (-1) or up (+1) while a pad is held."""

    def __init__(self, parameter, direction, velocity, now, max_speed=MAX_SPEED):
        self._parameter = parameter
        self._speed = speed_for_velocity(velocity, max_speed)
        self._direction = direction
        self._velocity = velocity
        self._pressed_at = now
        self._last_time = now
        self._nudge()

    def _valid(self):
        return liveobj_valid(self._parameter) and self._parameter.is_enabled

    def _range(self):
        return self._parameter.max - self._parameter.min

    def _move(self, amount):
        parameter = self._parameter
        parameter.value = clamp(parameter.value + amount, parameter.min, parameter.max)

    def _nudge(self):
        if not self._valid():
            return
        if self._parameter.is_quantized:
            self._move(self._direction)
        else:
            self._move(self._direction * self._speed * TAP_TIME * self._range())

    def tick(self, now):
        if not self._valid():
            return
        if now - self._pressed_at < HOLD_DELAY:
            self._last_time = now
            return
        if self._parameter.is_quantized:
            if now - self._last_time >= repeat_for_velocity(self._velocity):
                self._move(self._direction)
                self._last_time = now
        else:
            elapsed = now - self._last_time
            self._move(self._direction * self._speed * elapsed * self._range())
            self._last_time = now
