from __future__ import absolute_import, print_function, unicode_literals
import importlib
import logging
import time
from ableton.v2.base import liveobj_valid, task
from ableton.v2.control_surface.elements import Color
from novation.colors import Blink, Rgb
from Launchpad_Pro_MK3.session import (
    ClipSlotComponent as ClipSlotComponentBase, SceneComponent as SceneComponentBase,
    SessionComponent as SessionComponentBase)

from .Melodic import VelocityButtonControl
# Not `from . import Generator`: a changed Generator.py would be ignored until a restart.
Generator = importlib.import_module(__package__ + '.Generator')

# The stock Launchpad Pro MK3 session, with two changes:
# - Shift + clip pad, which selects the clip slot, can also write a new pattern
#   into it (the track's sequencer decides what: see Paunchpad._generate_in_slot
#   and Config.GENERATORS). The pattern is written once the pad is let go: held
#   longer, a longer clip (the pad changes colour at each length, see
#   HOLD_COLORS); pressed twice quickly, a length that drifts against the bar
#   (Generator.clip_length). A short press keeps the clip's length.
# - A playing clip flashes fast in its own colour, instead of the stock green.

logger = logging.getLogger(__name__)
_BLINKS = {}
# The held pad's colour for each length of Generator.HOLD_BARS (1/2 bar ... 64 bars),
# then for the second of a double press: any length, under a bar, over a bar.
HOLD_COLORS = (Rgb.WHITE, Rgb.YELLOW, Rgb.ORANGE, Rgb.RED, Rgb.PURPLE, Rgb.BLUE, Rgb.AQUA, Rgb.GREEN)
ODD_COLORS = {'any': Rgb.MINT, 'short': Rgb.PALE_GREEN, 'long': Rgb.DARK_BLUE}
HOLD_REFRESH = 0.05      # seconds between checks of a held pad


def _blinking(value):
    # One object per colour: a new one each time would resend the flash.
    if value not in _BLINKS:
        _BLINKS[value] = Blink(color1=Rgb.BLACK, color2=Color(value))
    return _BLINKS[value]


class ClipSlotComponent(ClipSlotComponentBase):
    # As the stock launch button, but it remembers how hard the pad was hit.
    launch_button = VelocityButtonControl()
    on_generate = None       # set by the script: (clip slot, velocity, request) -> True if a pattern was written
    show_message = None      # set by the script: Live's status bar
    clock = staticmethod(time.time)
    _generation = None       # (class defaults: the base class's __init__ already updates the pad)
    _hold_color = None

    def __init__(self, *a, **k):
        super(ClipSlotComponent, self).__init__(*a, **k)
        # A Shift + pad press on its way to a pattern: dict(slot, velocity, phase
        # 'held' / 'waiting' (let go, a second press may follow) / 'second', start).
        self._generation = None
        self._hold_color = None
        self._hold_task = self._tasks.add(task.loop(task.sequence(task.wait(HOLD_REFRESH), task.run(self._on_hold_tick))))
        self._hold_task.kill()
        self._finish_task = self._tasks.add(task.sequence(task.wait(Generator.DOUBLE_TAP_TIME),
                                                          task.run(self._finish_single)))
        self._finish_task.kill()

    @launch_button.pressed
    def launch_button(self, button):
        self._on_launch_button_pressed()

    @launch_button.released
    def launch_button(self, button):
        self._on_launch_button_released()
        self._generation_released()

    def set_clip_slot(self, clip_slot):
        if self._generation is not None:
            if self._generation['phase'] == 'waiting':
                self._finish_single()    # the grid moved between two presses: write it now
            self._end_generation()
        super(ClipSlotComponent, self).set_clip_slot(clip_slot)

    def _update_launch_button_color(self):
        if self._hold_color is not None:
            self.launch_button.color = self._hold_color
        else:
            super(ClipSlotComponent, self)._update_launch_button_color()

    def _set_hold_color(self, color):
        if color != self._hold_color:
            self._hold_color = color
            self._update_launch_button_color()

    def _status(self, text):
        if self.show_message is not None:
            self.show_message(text)

    def _generation_pressed(self, clip_slot):
        now = self.clock()
        state = self._generation
        if state is not None and state['phase'] == 'waiting' and state['slot'] == clip_slot:
            # Pressed again quickly: a length that drifts against the bar.
            self._finish_task.kill()
            state.update(phase='second', start=now)
        else:
            if state is not None and state['phase'] == 'waiting':
                self._finish_single()
            track = getattr(clip_slot, 'canonical_parent', None)
            if not liveobj_valid(track) or not track.has_midi_input:
                return
            self._generation = dict(slot=clip_slot, velocity=self.launch_button.velocity, phase='held', start=now)
        self._hold_task.restart()
        self._on_hold_tick()

    def _on_hold_tick(self):
        state = self._generation
        if state is None or state['phase'] not in ('held', 'second'):
            self._hold_task.kill()
            return
        held = self.clock() - state['start']
        if state['phase'] == 'held':
            bars = Generator.hold_bars(held)
            text = '1/2 bar' if bars < 1 else '1 bar' if bars == 1 else '%d bars' % bars
            if held < Generator.HOLD_STEP and liveobj_valid(state['slot']) and state['slot'].has_clip:
                text = 'the clip\'s length (hold for 1, 2, 4... bars)'
            color = HOLD_COLORS[Generator.HOLD_BARS.index(bars)]
        else:
            which = Generator.odd_set(held)
            text = {'any': 'an odd length (3, 5, 7 beats...)', 'short': 'an odd length under a bar',
                    'long': 'an odd length over a bar'}[which]
            color = ODD_COLORS[which]
        if text != state.get('text'):
            state['text'] = text
            self._status('Paunchpad: new pattern, %s' % text)
        self._set_hold_color(color)

    def _generation_released(self):
        state = self._generation
        if state is None:
            return
        held = self.clock() - state['start']
        self._hold_task.kill()
        if state['phase'] == 'held':
            # Wait a moment for a second press before writing anything, so only one
            # pattern is ever heard.
            state.update(phase='waiting', held=held)
            self._finish_task.restart()
        elif state['phase'] == 'second':
            self._end_generation()
            self._generate(state, ('odd', held))

    def _finish_single(self):
        state = self._generation
        self._finish_task.kill()
        self._end_generation()
        if state is not None and state['phase'] == 'waiting':
            self._generate(state, ('hold', state['held']))

    def _end_generation(self):
        self._generation = None
        self._hold_task.kill()
        self._finish_task.kill()
        self._set_hold_color(None)

    def _generate(self, state, request):
        slot = state['slot']
        logger.info('Paunchpad session: Shift + clip pad (velocity %s, %s %.2f s)', state['velocity'],
                    'held' if request[0] == 'hold' else 'double press, second held', request[1])
        if self.on_generate is not None and liveobj_valid(slot):
            self.on_generate(slot, state['velocity'], request)

    def _feedback_value(self, track, slot_or_clip):
        value = super(ClipSlotComponent, self)._feedback_value(track, slot_or_clip)
        if (value == self._started_value and getattr(slot_or_clip, 'color', None) is not None
                and not slot_or_clip.is_triggered):
            color = self._color_value(slot_or_clip)
            if isinstance(color, int):
                return _blinking(color)
        return value

    def _do_select_clip(self, clip_slot):
        # Selects the slot (and its track) at once; the pattern comes when the pad is let go.
        super(ClipSlotComponent, self)._do_select_clip(clip_slot)
        if self.on_generate is not None and clip_slot is not None:
            self._generation_pressed(clip_slot)


class SceneComponent(SceneComponentBase):
    clip_slot_component_type = ClipSlotComponent


class SessionComponent(SessionComponentBase):
    scene_component_type = SceneComponent
