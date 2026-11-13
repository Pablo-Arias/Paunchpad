from __future__ import absolute_import, print_function, unicode_literals
import logging
from ableton.v2.control_surface.elements import Color
from novation.colors import Blink, Rgb
from Launchpad_Pro_MK3.session import (
    ClipSlotComponent as ClipSlotComponentBase, SceneComponent as SceneComponentBase,
    SessionComponent as SessionComponentBase)

from .Melodic import VelocityButtonControl

# The stock Launchpad Pro MK3 session, with two changes:
# - Shift + clip pad, which selects the clip slot, can also write a new pattern
#   into it (the track's sequencer decides what: see Paunchpad._generate_in_slot
#   and Config.GENERATORS).
# - A playing clip flashes fast in its own colour, instead of the stock green.

logger = logging.getLogger(__name__)
_BLINKS = {}


def _blinking(value):
    # One object per colour: a new one each time would resend the flash.
    if value not in _BLINKS:
        _BLINKS[value] = Blink(color1=Rgb.BLACK, color2=Color(value))
    return _BLINKS[value]


class ClipSlotComponent(ClipSlotComponentBase):
    # As the stock launch button, but it remembers how hard the pad was hit.
    launch_button = VelocityButtonControl()
    on_generate = None       # set by the script: (clip slot, velocity) -> True if a pattern was written

    @launch_button.pressed
    def launch_button(self, button):
        self._on_launch_button_pressed()

    @launch_button.released
    def launch_button(self, button):
        self._on_launch_button_released()

    def _feedback_value(self, track, slot_or_clip):
        value = super(ClipSlotComponent, self)._feedback_value(track, slot_or_clip)
        if (value == self._started_value and getattr(slot_or_clip, 'color', None) is not None
                and not slot_or_clip.is_triggered):
            color = self._color_value(slot_or_clip)
            if isinstance(color, int):
                return _blinking(color)
        return value

    def _do_select_clip(self, clip_slot):
        super(ClipSlotComponent, self)._do_select_clip(clip_slot)
        logger.info('Paunchpad session: Shift + clip pad (velocity %s, generator %s)',
                    self.launch_button.velocity, 'set' if self.on_generate is not None else 'not set')
        if self.on_generate is not None and clip_slot is not None:
            self.on_generate(clip_slot, self.launch_button.velocity)


class SceneComponent(SceneComponentBase):
    clip_slot_component_type = ClipSlotComponent


class SessionComponent(SessionComponentBase):
    scene_component_type = SceneComponent
