from __future__ import absolute_import, print_function, unicode_literals
from functools import lru_cache
import json
import logging
import time
import Live
from ableton.v2.base import clamp, depends, listens_group, liveobj_valid, nop, task
from ableton.v2.control_surface import Component
from ableton.v2.control_surface.control import ButtonControl, control_list, control_matrix
from novation.colors import CLIP_COLOR_TABLE, RGB_COLOR_TABLE, Rgb
from novation.util import find_nearest_color

from .Melodic import VelocityButtonControl, release_modifiers
from .ParameterControl import ParameterRamp

logger = logging.getLogger(__name__)

WIDTH = 8
NUM_PADS = 64
NUM_PAGES = 8
SLIDER_PAGES = (0,)           # page 1: 64 slider pads; pages 2-8 aren't set up yet
# Scene buttons and arrows send no velocity: they move values at this fixed
# "press velocity" (a medium speed, about 7 s for the full range).
BUTTON_VELOCITY = 64
RAMP_TIMER_MS = 15
# Scene buttons: released within this many seconds = a tap (Shift: row to 0;
# without Shift, to 0 only if the whole row was at max). Held = move slowly.
TAP_TIME = 0.3
# While a pad or button moves values, Live's status bar says what changes (at most this often).
REPORT_INTERVAL = 0.1
# Pad values and links are saved in the Live Set this long after they last change.
SAVE_DELAY = 1.0
# Linked controls moved in Live (or by LFOs, dozens of times a second) are
# redrawn together, at most this often, instead of once per change.
LED_REFRESH_DELAY = 0.05
DATA_KEY = 'paunchpad_custom'
TRACK_ID_KEY = 'paunchpad_track_id'

BLACK = Rgb.BLACK.midi_value
WHITE = Rgb.WHITE.midi_value
# Pads light in a colour whose brightness follows the value: blue on their own;
# linked to a Live control, the colour of the track the control sits on.
# At 0 they stay faintly lit.
FREE_RGB = 0x0090FF
LINKED_RGB = 0xFF6A00           # linked controls whose track colour can't be found
MIN_BRIGHTNESS = 0.08
BRIGHTNESS_STEPS = 16
# Pads are lit with exact RGB colours (the LPP MK3's RGB SysEx), so a pad keeps
# its hue and only its brightness follows the value. The palette colour closest
# to it is sent first, as a fallback. LEDs look bright quickly, so brightness
# follows value ** BRIGHTNESS_CURVE to look even.
BRIGHTNESS_CURVE = 2.0
SYSEX_HEADER = (240, 0, 32, 41, 2, 14)
SYSEX_LED_COLOUR = 3
LED_RGB = 3
PAGE_SELECTED = WHITE
PAGE_AVAILABLE = Rgb.WHITE_HALF.midi_value
PAGE_UNUSED = Rgb.DARK_GREY.midi_value
ROW_BUTTON = Rgb.BLUE_HALF.midi_value
ROW_SELECTED = Rgb.BLUE.midi_value      # the row / column button whose line Up/Down move


@lru_cache(maxsize=None)
def brightness_color(rgb, step):
    """Nearest palette colour to `rgb` at brightness `step` / BRIGHTNESS_STEPS. At
    full brightness, a Live colour is shown as on the session grid."""
    if step >= BRIGHTNESS_STEPS and rgb in CLIP_COLOR_TABLE:
        return CLIP_COLOR_TABLE[rgb]
    level = MIN_BRIGHTNESS + (1.0 - MIN_BRIGHTNESS) * step / float(BRIGHTNESS_STEPS)
    channels = [int(((rgb >> shift) & 0xFF) * level) for shift in (16, 8, 0)]
    color = find_nearest_color(RGB_COLOR_TABLE, (channels[0] << 16) | (channels[1] << 8) | channels[2])
    if color == BLACK:
        color = find_nearest_color(RGB_COLOR_TABLE, rgb)
        channels = [max(c, 1) for c in channels]
    return color


class PadValue(object):
    """A pad's own 0-127 value when it isn't linked to a Live control. Looks
    enough like a Live parameter for ParameterRamp."""
    min = 0.0
    max = 127.0
    is_quantized = False
    is_enabled = True

    def __init__(self, value=0.0, on_change=nop):
        self._value = float(value)
        self._on_change = on_change

    @property
    def value(self):
        return self._value

    @value.setter
    def value(self, value):
        value = clamp(float(value), self.min, self.max)
        if value != self._value:
            self._value = value
            self._on_change()


def normalized(target):
    value_range = target.max - target.min
    return (target.value - target.min) / value_range if value_range else 0.0


def set_normalized(target, amount):
    value = target.min + clamp(amount, 0.0, 1.0) * (target.max - target.min)
    target.value = round(value) if target.is_quantized else value


class CustomModeComponent(Component):
    """
    Custom mode (Shift + Custom), after the LPP MK3's custom modes (8 pages; only
    page 1 is used for now). Page 1: the 64 pads are sliders. Hold a pad to raise
    its value (faster the harder you hit, like the sound controls); scene buttons
    raise a row, the buttons below the pads a column, Up/Down the row of the last
    scene button pressed. Shift or Clear + pad zeroes it, Shift + scene
    a row, Shift + Up/Down all 64 to max/0; Duplicate + pad copies a value to other
    pads. Quantise + pad links the pad to the Live control clicked last, so the pad
    moves that control (and follows it); unlinked pads just keep their own value.
    Links and values are saved in the Live Set.
    """
    matrix = control_matrix(VelocityButtonControl)
    row_buttons = control_list(ButtonControl, control_count=WIDTH)      # scene buttons: one per row
    column_buttons = control_list(ButtonControl, control_count=WIDTH)   # row below the pads: one per column
    shift_column_buttons = control_list(ButtonControl, control_count=WIDTH)  # the same with Shift held
    page_buttons = control_list(ButtonControl, control_count=NUM_PAGES)  # not assigned for now (page 1 only)
    up_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')
    down_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')
    shift_up_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')
    shift_down_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')
    shift_button = ButtonControl(color='DefaultButton.Off', pressed_color='DefaultButton.Off')
    clear_button = ButtonControl(color='Action.Delete', pressed_color='Action.DeletePressed')
    duplicate_button = ButtonControl(color='Action.Duplicate', pressed_color='Action.DuplicatePressed')
    quantize_button = ButtonControl(color='DefaultButton.Off', pressed_color='DefaultButton.On')

    DATA_KEY = DATA_KEY                  # where values and links are saved in the Set
    MESSAGE_PREFIX = 'Paunchpad Custom'

    @depends(show_message=None)
    def __init__(self, show_message=None, send_midi=None, clock=time.time, *a, **k):
        super(CustomModeComponent, self).__init__(*a, **k)
        self._show_message = show_message or nop
        self._send_midi = send_midi or nop
        self._pad_rgbs = {}             # pad (row, col) -> RGB last sent
        self._clock = clock
        self._page = 0
        self._values = [[PadValue(on_change=self._on_values_changed) for _ in range(NUM_PADS)]
                        for _ in range(NUM_PAGES)]
        self._links = [[None] * NUM_PADS for _ in range(NUM_PAGES)]
        self._ramps = {}                # key -> [ParameterRamp]
        self._held_pads = set()
        self._line_presses = {}         # ('row' | 'col', index) -> (time, direction, line was all at max)
        self._selected_line = None      # ('row' / 'col', index): the last line button pressed, Up / Down move it
        self._link_colors = {}          # linked parameter -> RGB of its track
        self._duplicate_source = None
        self._quantize_used = False     # a pad was linked while Quantise was held
        self._pad_colors = {}
        self._ramp_timer = Live.Base.Timer(callback=self._tick_ramps, interval=RAMP_TIMER_MS, repeat=True)
        self._save_task = self._tasks.add(task.sequence(task.wait(SAVE_DELAY), task.run(self._save)))
        self._led_task = self._tasks.add(task.sequence(task.wait(LED_REFRESH_DELAY), task.run(self._update_leds)))
        self._led_task.kill()
        self._save_task.kill()
        self._load()

    # --- Targets --------------------------------------------------------------

    def _target(self, index, page=None):
        page = self._page if page is None else page
        link = self._links[page][index]
        if not liveobj_valid(link):
            return self._values[page][index]
        # A control an LFO moves: the pad moves the place it swings around.
        return self._centre_for(link) if self._centre_for else link

    _centre_for = None      # set by the script: LFO mode's centre_for

    def _is_slider_page(self):
        return self._page in SLIDER_PAGES

    def _on_values_changed(self):
        self._save_task.restart()
        self._update_leds_unless_ramping()

    @listens_group('value')
    def __on_linked_value_changed(self, _):
        # While values ramp, the ramp timer redraws; otherwise one redraw soon for all changes.
        if not self._ramps and self._led_task.is_killed:
            self._led_task.restart()

    def _update_leds_unless_ramping(self):
        # While values ramp, the LEDs are redrawn once per timer tick instead.
        if not self._ramps:
            self._update_leds()

    def _update_link_listeners(self):
        links = [link for link in self._links[self._page] if liveobj_valid(link)]
        self.__on_linked_value_changed.replace_subjects(links)
        self._link_colors = dict((link, parameter_rgb(self.song, link)) for link in links)

    # --- Pads -----------------------------------------------------------------

    @matrix.pressed
    def matrix(self, button):
        if not self._is_slider_page():
            self._show_message(self.MESSAGE_PREFIX + ': page %d is not set up yet' % (self._page + 1))
            return
        row, col = button.coordinate
        index = row * WIDTH + col
        if self.quantize_button.is_pressed:
            self._toggle_link(index)
        elif self.shift_button.is_pressed or self.clear_button.is_pressed:
            self._set_to(self._target(index), 0.0)
            self._report(('pad', index))
        elif self.duplicate_button.is_pressed:
            self._on_duplicate_pad(index)
        else:
            self._held_pads.add(index)
            self._start_ramp(('pad', index), [index], 1, button.velocity)
            self._report(('pad', index))
        self._update_leds()

    @matrix.released
    def matrix(self, button):
        row, col = button.coordinate
        index = row * WIDTH + col
        was_held = index in self._held_pads
        self._held_pads.discard(index)
        self._stop_ramp(('pad', index))
        if was_held:
            self._report(('pad', index))
        self._on_pad_released(index)
        self._update_leds()

    def _on_pad_released(self, index):
        pass

    def _on_duplicate_pad(self, index):
        if self._duplicate_source is None:
            self._duplicate_source = index
            self._show_message(self.MESSAGE_PREFIX + ': copy pad %s - now tap the pad(s) to paste to' % pad_name(index))
        elif index != self._duplicate_source:
            set_normalized(self._target(index), normalized(self._target(self._duplicate_source)))
            self._report(('pad', index))

    # Quantise: held + pad = link (below). A tap on its own is left to subclasses
    # (the LFO page switches between depths and rates with it).
    @quantize_button.pressed
    def quantize_button(self, _):
        self._quantize_used = False
        self._on_quantize_pressed()

    @quantize_button.released
    def quantize_button(self, _):
        if not self._quantize_used:
            self._on_quantize_tapped()

    def _on_quantize_tapped(self):
        pass

    _lfo_links = None       # set by the script: LFO mode's own links (page 1)

    def _on_quantize_pressed(self):
        # Duplicate + Quantise: each pad linked in LFO mode gets the same control here.
        if self.duplicate_button.is_pressed and self._lfo_links:
            self._quantize_used = True
            copied = 0
            for index, link in enumerate(self._lfo_links()[:NUM_PADS]):
                if liveobj_valid(link):
                    self._links[0][index] = link
                    copied += 1
            self._show_message('%s: %d pad(s) linked to the same controls as in LFO mode%s' % (
                self.MESSAGE_PREFIX, copied, '' if copied else ' (link pads there first)'))
            logger.info('%s: copied %d link(s) from LFO mode', self.MESSAGE_PREFIX, copied)
            self._update_link_listeners()
            self._save_task.restart()
            self._update_leds()

    def _entry_message(self):
        return self.MESSAGE_PREFIX + ': page %d' % (self._page + 1)

    @duplicate_button.pressed
    def duplicate_button(self, _):
        logger.info('%s: Duplicate pressed', self.MESSAGE_PREFIX)

    @duplicate_button.released
    def duplicate_button(self, _):
        self._duplicate_source = None
        self._update_leds()

    # --- Rows, all pads, pages -----------------------------------------------

    # Scene buttons act on rows, the buttons below the pads on columns, the same way:
    # hold = raise slowly, Shift + hold = lower slowly, Shift + tap = 0, a tap on a
    # line that's all at max = 0, Clear + button = 0.

    def _line_pads(self, key):
        kind, index = key
        if kind == 'row':
            return [index * WIDTH + col for col in range(WIDTH)]
        return [row * WIDTH + index for row in range(WIDTH)]

    @row_buttons.pressed
    def row_buttons(self, button):
        self._on_line_pressed(('row', button.index))

    @row_buttons.released
    def row_buttons(self, button):
        self._on_line_released(('row', button.index))

    @column_buttons.pressed
    def column_buttons(self, button):
        self._on_line_pressed(('col', button.index))

    @column_buttons.released
    def column_buttons(self, button):
        self._on_line_released(('col', button.index))

    # Shift + a button below the pads arrives on its own (Shift combination) element.
    @shift_column_buttons.pressed
    def shift_column_buttons(self, button):
        self._on_line_pressed(('col', button.index))

    @shift_column_buttons.released
    def shift_column_buttons(self, button):
        self._on_line_released(('col', button.index))

    def _on_line_pressed(self, key):
        if not self._is_slider_page():
            return
        self._selected_line = key            # Up/Down now move this row / column
        self._update_leds()
        pads = self._line_pads(key)
        if self.clear_button.is_pressed:
            self._set_line(key, 0.0)
            return
        direction = -1 if self.shift_button.is_pressed else 1
        at_max = all(normalized(self._target(index)) >= 1.0 - 1e-6 for index in pads)
        self._line_presses[key] = (self._clock(), direction, at_max)
        self._start_ramp(key, pads, direction, BUTTON_VELOCITY)
        self._report(key)

    def _on_line_released(self, key):
        self._stop_ramp(key)
        press = self._line_presses.pop(key, None)
        if press is None:
            return
        pressed_at, direction, at_max = press
        if self._clock() - pressed_at <= TAP_TIME and (direction < 0 or at_max):
            # Tap: Shift = line to 0; without Shift, a line that was all at max goes to 0.
            self._set_line(key, 0.0)
        else:
            self._report(key)

    @shift_button.released
    def shift_button(self, _):
        # Shift let go before a button pressed with it: that button's release never
        # arrives (it came through the Shift combination), and it would stay
        # "pressed" (a column lowering forever, the next Shift + press ignored).
        # Release those buttons here.
        for button in list(self.shift_column_buttons) + [self.shift_up_button, self.shift_down_button]:
            if button.is_pressed:
                button._release_button()

    def _set_line(self, key, amount):
        for index in self._line_pads(key):
            self._set_to(self._target(index), amount)
        self._update_leds()
        self._report(key)

    @up_button.pressed
    def up_button(self, _):
        self._on_all_pressed(1)

    @up_button.released
    def up_button(self, _):
        self._stop_ramp(('arrow', 1))
        self._report_arrow()

    @down_button.pressed
    def down_button(self, _):
        self._on_all_pressed(-1)

    @down_button.released
    def down_button(self, _):
        self._stop_ramp(('arrow', -1))
        self._report_arrow()

    # Shift + Up: all 64 to the maximum at once; Shift + Down: all to 0.
    @shift_up_button.pressed
    def shift_up_button(self, _):
        self._set_all(1.0)

    @shift_down_button.pressed
    def shift_down_button(self, _):
        self._set_all(0.0)

    def _set_all(self, amount):
        if self._is_slider_page():
            for index in range(NUM_PADS):
                self._set_to(self._target(index), amount)
            self._update_leds()
            self._report(('all', None))

    def _on_all_pressed(self, direction):
        # Up / Down held: raise / lower the row or column of the last line button pressed
        # (a scene button or a button below the pads).
        if not self._is_slider_page():
            return
        if self._selected_line is None:
            self._show_message(self.MESSAGE_PREFIX + ': tap a scene button (a row) or a button below the pads (a column) '
                                                     'first, then Up / Down move it')
            return
        self._start_ramp(('arrow', direction), self._line_pads(self._selected_line), direction, BUTTON_VELOCITY)
        self._report(('arrow', direction))

    @page_buttons.pressed
    def page_buttons(self, button):
        self._stop_all_ramps()
        self._page = button.index
        self._update_link_listeners()
        if not self._is_slider_page():
            self._show_message(self.MESSAGE_PREFIX + ': page %d is not set up yet' % (self._page + 1))
        self._update_leds()

    def _set_to(self, target, amount):
        set_normalized(target, amount)

    # --- Links to Live controls ----------------------------------------------

    def _toggle_link(self, index):
        self._quantize_used = True
        parameter = self.song.view.selected_parameter
        links = self._links[self._page]
        if liveobj_valid(links[index]) and (not liveobj_valid(parameter) or links[index] == parameter):
            name = parameter_name(links[index])
            links[index] = None
            self._show_message(self.MESSAGE_PREFIX + ': pad %s unlinked from %s' % (pad_name(index), name))
        elif not liveobj_valid(parameter):
            self._show_message(self.MESSAGE_PREFIX + ': click a control in Live first, then Quantise + pad to link it')
            return
        else:
            links[index] = parameter
            self._show_message(self.MESSAGE_PREFIX + ': pad %s -> %s' % (pad_name(index), parameter_name(parameter)))
        self._update_link_listeners()
        self._save_task.restart()

    # --- Ramps (same dynamics as the drum sequencer's sound controls) ---------

    def _start_ramp(self, key, pads, direction, velocity):
        now = self._clock()
        self._ramps[key] = []    # (registered first, so the first nudges don't redraw 64 times)
        self._ramps[key] = [ParameterRamp(self._target(index), direction, velocity, now) for index in pads]
        self._ramp_timer.start()
        self._update_leds()

    def _stop_ramp(self, key):
        self._ramps.pop(key, None)
        if not self._ramps:
            self._ramp_timer.stop()
        self._update_leds()

    def _stop_all_ramps(self):
        self._ramps = {}
        self._held_pads = set()
        self._line_presses = {}
        self._ramp_timer.stop()

    def _tick_ramps(self):
        now = self._clock()
        for ramps in list(self._ramps.values()):
            for ramp in ramps:
                ramp.tick(now)
        self._update_leds()
        if self._ramps:
            self._report(list(self._ramps)[-1], force=False)     # the last pad / button pressed

    # --- What changes: Live's status bar ----------------------------------------

    _last_report = None

    def _report(self, key, force=True):
        now = self._clock()
        if not force and self._last_report is not None and now - self._last_report < REPORT_INTERVAL:
            return
        self._last_report = now
        self._show_message('%s: %s' % (self.MESSAGE_PREFIX, self._describe(key)))

    def _report_arrow(self):
        if self._selected_line is not None and self._is_slider_page():
            self._report(self._selected_line)

    def _describe(self, key):
        kind, index = key
        if kind == 'pad':
            return 'pad %s: %s' % (pad_name(index), self._pad_summary(index))
        if kind == 'arrow':
            kind, index = self._selected_line
        if kind == 'all':
            return 'all 64 pads: %s' % self._line_summary(range(NUM_PADS))
        label = 'row %d' % (index + 1) if kind == 'row' else 'column %d' % (index + 1)
        return '%s: %s' % (label, self._line_summary(self._line_pads((kind, index))))

    def _pad_summary(self, index):
        target = self._target(index)
        link = self._links[self._page][index]
        if liveobj_valid(link):
            try:
                shown = link.str_for_value(target.value)
            except (AttributeError, RuntimeError):
                shown = '%d%%' % round(normalized(target) * 100)
            return '%s %s' % (parameter_name(link), shown)
        return '%d / 127' % round(target.value)

    def _line_summary(self, pads):
        return 'values %s' % percent_range([normalized(self._target(index)) * 100 for index in pads])

    # --- LEDs -----------------------------------------------------------------

    def _pad_color(self, index):
        if not self._is_slider_page():
            return BLACK
        if index in self._held_pads or index == self._duplicate_source:
            return WHITE
        link = self._links[self._page][index]
        step = int(round(normalized(self._target(index)) * BRIGHTNESS_STEPS))
        if liveobj_valid(link):
            rgb = self._link_colors.get(link)
            return brightness_color(rgb if rgb is not None else LINKED_RGB, step)
        return brightness_color(FREE_RGB, step)

    def _pad_rgb(self, index):
        """The pad's exact colour, 0-127 per channel: its base colour scaled by the value."""
        if not self._is_slider_page():
            return (0, 0, 0)
        if index in self._held_pads or index == self._duplicate_source:
            return (127, 127, 127)
        link = self._links[self._page][index]
        rgb = FREE_RGB
        if liveobj_valid(link):
            rgb = self._link_colors.get(link)
            rgb = LINKED_RGB if rgb is None else rgb
        level = MIN_BRIGHTNESS + (1.0 - MIN_BRIGHTNESS) * normalized(self._target(index)) ** BRIGHTNESS_CURVE
        # 0-255 per channel -> 0-127 (MIDI data bytes are 7-bit).
        return tuple(min(127, int(round(((rgb >> shift) & 0xFF) * level * 127 / 255.0))) for shift in (16, 8, 0))

    def _update_leds(self):
        if not self.is_enabled():
            return
        specs = []
        for button in self.matrix:
            row, col = button.coordinate
            index = row * WIDTH + col
            color = self._pad_color(index)
            rgb = self._pad_rgb(index)
            if self._pad_colors.get((row, col)) != color:
                self._pad_colors[(row, col)] = color
                button.color = color        # palette fallback; the exact RGB follows
                self._pad_rgbs.pop((row, col), None)
            if self._pad_rgbs.get((row, col)) != rgb:
                self._pad_rgbs[(row, col)] = rgb
                specs.extend((LED_RGB, (8 - row) * 10 + col + 1) + rgb)
        if specs:
            self._send_midi(SYSEX_HEADER + (SYSEX_LED_COLOUR,) + tuple(specs) + (247,))
        slider = self._is_slider_page()
        # The selected row or column (moved by Up / Down) is lit brighter.
        for kind, buttons in (('row', self.row_buttons), ('col', self.column_buttons)):
            for button in buttons:
                selected = self._selected_line == (kind, button.index)
                button.color = BLACK if not slider else ROW_SELECTED if selected else ROW_BUTTON
        for button in self.page_buttons:
            if button.index == self._page:
                button.color = PAGE_SELECTED
            else:
                button.color = PAGE_AVAILABLE if button.index in SLIDER_PAGES else PAGE_UNUSED

    def set_matrix(self, matrix):
        self.matrix.set_control_element(matrix)
        self._pad_colors = {}
        self._pad_rgbs = {}
        self._update_leds()

    def update(self):
        # Live resends every control's colour (palette) on refresh: resend the RGB.
        super(CustomModeComponent, self).update()
        self._pad_colors = {}
        self._pad_rgbs = {}
        self._update_leds()

    def on_enabled_changed(self):
        super(CustomModeComponent, self).on_enabled_changed()
        release_modifiers(self.shift_button, self.clear_button, self.duplicate_button, self.quantize_button,
                          self.shift_up_button, self.shift_down_button, *self.shift_column_buttons)
        self._stop_all_ramps()
        self._duplicate_source = None
        self._pad_colors = {}
        self._pad_rgbs = {}
        if self.is_enabled():
            self._update_link_listeners()
            self._show_message(self._entry_message())
        elif not self._save_task.is_killed:
            # Leaving with a save still pending: save now.
            self._save_task.kill()
            self._save()
        self._update_leds()

    def disconnect(self):
        self._ramp_timer.stop()
        super(CustomModeComponent, self).disconnect()

    # --- Saving in the Live Set ----------------------------------------------

    def _save(self):
        data = {'pages': []}
        for page in range(NUM_PAGES):
            saved = {
                'values': [int(round(v.value)) for v in self._values[page]],
                'links': [parameter_path(self.song, link) if liveobj_valid(link) else None
                          for link in self._links[page]]}
            self._save_page_extra(page, saved)
            data['pages'].append(saved)
        try:
            self.song.set_data(self.DATA_KEY, json.dumps(data))
        except (AttributeError, RuntimeError) as e:
            logger.info('Paunchpad Custom: could not save (%s)', e)

    def _load(self):
        try:
            data = json.loads(self.song.get_data(self.DATA_KEY, '') or '{}')
        except (AttributeError, RuntimeError, ValueError, TypeError):
            return
        for page, saved in enumerate(data.get('pages', [])[:NUM_PAGES]):
            for index, value in enumerate(saved.get('values', [])[:NUM_PADS]):
                self._values[page][index]._value = clamp(float(value), 0.0, 127.0)
            for index, path in enumerate(saved.get('links', [])[:NUM_PADS]):
                if path:
                    self._links[page][index] = resolve_parameter_path(self.song, path)
            self._load_page_extra(page, saved)

    def _save_page_extra(self, page, saved):
        pass

    def _load_page_extra(self, page, saved):
        pass


def percent_range(values):
    """'32%' if they're all the same, else '20-45% (average 32%)'."""
    low, high, average = min(values), max(values), sum(values) / len(values)
    if high - low < 0.5:
        return '%d%%' % round(average)
    return '%d-%d%% (average %d%%)' % (round(low), round(high), round(average))


def pad_name(index):
    return '%d-%d' % (index // WIDTH + 1, index % WIDTH + 1)


def parameter_name(parameter):
    try:
        owner = parameter.canonical_parent
        if _is_mixer(owner):   # name the track (or chain) the mixer belongs to
            owner = owner.canonical_parent
        return '%s: %s' % (owner.name, parameter.name)
    except (AttributeError, RuntimeError):
        return getattr(parameter, 'name', '?')


# --- Paths to Live parameters, so links survive reopening the Set -------------
# A path goes from a track (tagged with an id, so moving tracks doesn't break it;
# 'master' for the master track) down through devices and rack chains to the
# parameter. For example ["t:3", ["d", 0], ["c", 1], ["d", 2], ["p", 5]] or
# ["t:3", ["mixer", "volume"]].

def _track_id(song, track):
    if track == song.master_track:
        return 'master'
    existing = track.get_data(TRACK_ID_KEY, '')
    if existing:
        return existing
    used = set(t.get_data(TRACK_ID_KEY, '') for t in list(song.tracks) + list(song.return_tracks))
    new_id = next('t:%d' % n for n in range(1, 10000) if 't:%d' % n not in used)
    track.set_data(TRACK_ID_KEY, new_id)
    return new_id


def _index_of(item, items):
    items = list(items)
    return items.index(item) if item in items else None


def parameter_rgb(song, parameter):
    """RGB colour for a linked control: the colour of the track it sits on (a
    knob on return A: return A's colour; Track 2's send: Track 2's). None if not found."""
    try:
        node = parameter.canonical_parent
        while not _is_track(song, node):
            node = node.canonical_parent
        return node.color
    except (AttributeError, RuntimeError, TypeError):
        return None


def _is_mixer(obj):
    # Mixer devices have sends but no parameter list (devices have parameters).
    return hasattr(obj, 'sends') and not hasattr(obj, 'parameters')


def _is_track(song, node):
    return node == song.master_track or node in list(song.tracks) + list(song.return_tracks)


def parameter_path(song, parameter):
    try:
        owner = parameter.canonical_parent
        steps = []                       # collected from the parameter upwards
        if _is_mixer(owner):
            if parameter == getattr(owner, 'volume', None):
                steps.append(['mixer', 'volume'])
            elif parameter == getattr(owner, 'panning', None):
                steps.append(['mixer', 'panning'])
            elif _index_of(parameter, owner.sends) is not None:
                steps.append(['send', _index_of(parameter, owner.sends)])
            else:
                return None
            node = owner.canonical_parent            # its track or rack chain
        else:
            index = _index_of(parameter, owner.parameters)
            if index is None:
                return None
            steps.append(['p', index])
            node = owner                             # a device
        while not _is_track(song, node):
            if hasattr(node, 'parameters'):          # a device: find it in its track or chain
                holder = node.canonical_parent
                index = _index_of(node, holder.devices)
                if index is None:
                    return None
                steps.append(['d', index])
                node = holder
            else:                                    # a rack chain: find it in its rack
                rack = node.canonical_parent
                if not hasattr(rack, 'parameters'):  # a drum chain's parent can be its drum pad
                    rack = rack.canonical_parent
                index = _index_of(node, rack.chains)
                if index is not None:
                    steps.append(['c', index])
                else:
                    index = _index_of(node, getattr(rack, 'return_chains', ()))
                    if index is None:
                        return None
                    steps.append(['rc', index])
                node = rack
        return [_track_id(song, node)] + list(reversed(steps))
    except (AttributeError, RuntimeError, TypeError):
        return None


def resolve_parameter_path(song, path):
    try:
        track_id, steps = path[0], path[1:]
        if track_id == 'master':
            obj = song.master_track
        else:
            obj = next((t for t in list(song.tracks) + list(song.return_tracks)
                        if t.get_data(TRACK_ID_KEY, '') == track_id), None)
        for kind, value in steps:
            if obj is None:
                return None
            if kind == 'mixer':
                obj = getattr(obj.mixer_device, value)
            elif kind == 'send':
                obj = list(obj.mixer_device.sends)[value]
            elif kind == 'd':
                obj = list(obj.devices)[value]
            elif kind == 'c':
                obj = list(obj.chains)[value]
            elif kind == 'rc':
                obj = list(obj.return_chains)[value]
            elif kind == 'p':
                obj = list(obj.parameters)[value]
        return obj if liveobj_valid(obj) else None
    except (AttributeError, RuntimeError, IndexError, TypeError, ValueError):
        return None
