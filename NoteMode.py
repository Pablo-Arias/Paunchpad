from __future__ import absolute_import, print_function, unicode_literals
from ableton.v2.base import clamp, depends, find_if, listens, liveobj_valid, nop, task
from ableton.v2.control_surface import Component
from ableton.v2.control_surface.control import ButtonControl, PlayableControl, control_matrix
from novation.colors import Rgb

from .Melodic import BLACK_KEYS, NOTE_NAMES, SCALES, WHITE_KEYS, live_scale_names, note_name, song_scale
from .Sequencer import VelocityPlayableControl, pad_note

WIDTH = 8
# Note mode, after the LPP MK3's (user guide, "Note Mode"): the grid plays the
# selected track. Chromatic (default) or Scale layout; Overlap sets how far each
# row is above the one below (5 = the "guitar" layout); Sequential continues
# each row where the one below stopped (in Scale layout, a row per octave).
# Tracks with a Drum Rack get the Drum layout: four 4x4 blocks of drum pads.
OVERLAPS = (2, 3, 4, 5, 6, 7)
SEQUENTIAL = 'sequential'
DEFAULT_OVERLAP = 5
DEFAULT_BOTTOM_NOTE = 48      # C2 at the bottom left
DRUM_START = 36
# Played notes are translated to these MIDI channels (never the pads' own
# programmer-mode notes). A note on several pads (overlapping rows) takes a
# channel per copy: Live's MIDI map can route only one pad per note and channel.
# Channels 2-8 (at most 4 copies are needed, overlap 2): channel 9 is left
# free, as a Set's own MIDI mappings may use notes on it.
FIRST_CHANNEL = 1
LAST_CHANNEL = 7

BLACK = Rgb.BLACK.midi_value
WHITE = Rgb.WHITE.midi_value
ROOT = Rgb.PURPLE.midi_value
IN_SCALE = Rgb.BLUE.midi_value
PRESSED = Rgb.GREEN.midi_value
DRUM_FILLED = Rgb.YELLOW.midi_value
DRUM_EMPTY = Rgb.DARK_GREY.midi_value
DRUM_SELECTED = Rgb.BLUE.midi_value
# Settings page (Shift + Note again), inspired by the LPP MK3's Note Mode settings.
TOGGLE_ROW, BLACK_KEY_ROW, WHITE_KEY_ROW, SCALE_ROWS, OVERLAP_ROW = 0, 1, 2, (3, 4), 7
CHROMATIC_COLOR = Rgb.RED_HALF.midi_value      # the Chromatic/Scale toggle, as on the LPP
SCALE_ON_COLOR = Rgb.GREEN.midi_value
ROOT_KEY = Rgb.BLUE_HALF.midi_value
ROOT_KEY_SELECTED = Rgb.PURPLE.midi_value
SCALE_COLOR = Rgb.MINT_HALF.midi_value
SCALE_SELECTED = Rgb.MINT.midi_value
OVERLAP_COLOR = Rgb.ORANGE_HALF.midi_value
OVERLAP_SELECTED = Rgb.ORANGE.midi_value


class NoteModeComponent(Component):
    """
    Note mode (Shift + Note): the grid is an instrument for the selected track, as
    on the LPP MK3. Up/Down: octave; Left/Right: a semitone (Drum layout: 16 / 4
    pads). Shift + Note again opens the settings: Chromatic/Scale, root note,
    scale (Live's key and scale, shared with the melodic sequencers) and overlap.
    """
    matrix = control_matrix(VelocityPlayableControl)
    up_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')
    down_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')
    left_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')
    right_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')

    @depends(show_message=None)
    def __init__(self, show_message=None, *a, **k):
        super(NoteModeComponent, self).__init__(*a, **k)
        self._show_message = show_message or nop
        self._scale_names = live_scale_names()
        self._in_key = False             # Chromatic (False) or Scale (True) layout
        self._overlap = DEFAULT_OVERLAP
        self._bottom_note = DEFAULT_BOTTOM_NOTE
        self._degree_offset = 0          # Scale layout: steps moved with Left/Right
        self._drum_start = DRUM_START
        self._settings = False
        self._pressed = set()            # (row, col) held
        self._pad_colors = {}
        self._track = None
        self._drum_rack = None
        self._armed_track = None
        self._arm_task = self._tasks.add(task.run(self._sync_arm))
        self._arm_task.kill()
        self.__on_selected_track_changed.subject = self.song.view
        self.__on_root_note_changed.subject = self.song
        self.__on_scale_changed.subject = self.song

    # --- Track ----------------------------------------------------------------

    @listens('selected_track')
    def __on_selected_track_changed(self):
        if self.is_enabled():
            self._update_track()

    def _update_track(self):
        track = self.song.view.selected_track
        track = track if liveobj_valid(track) and track.has_midi_input else None
        if track != self._track:
            self._track = track
            self.__on_devices_changed.subject = track
            self._update_drum_rack()
        # The (implicit) arm changes the Set: not from inside Live's notification.
        self._arm_task.restart()

    @listens('devices')
    def __on_devices_changed(self):
        self._update_drum_rack()

    def _update_drum_rack(self):
        devices = list(self._track.devices) if liveobj_valid(self._track) else []
        rack = find_if(lambda d: getattr(d, 'can_have_drum_pads', False), devices)
        self._drum_rack = rack
        self.__on_drum_pad_selected.subject = rack.view if rack is not None else None
        self._update_pads()

    @listens('selected_drum_pad')
    def __on_drum_pad_selected(self):
        self._update_leds()

    def _sync_arm(self):
        # Like Push: the track played from the grid is armed while it's shown.
        track = self._track if self.is_enabled() else None
        if self._armed_track != track:
            if liveobj_valid(self._armed_track):
                self._armed_track.implicit_arm = False
            self._armed_track = None
            if liveobj_valid(track) and track.can_be_armed and not track.arm:
                track.implicit_arm = True
                self._armed_track = track

    # --- Layout ---------------------------------------------------------------

    def _scale(self):
        return song_scale(self.song)

    def _root(self):
        return getattr(self.song, 'root_note', 0)

    def _is_drum(self):
        return self._drum_rack is not None

    def _row_offset(self, in_key, scale_length):
        if self._overlap == SEQUENTIAL:
            return scale_length if in_key else WIDTH
        return self._overlap

    def _pad_pitch(self, row, col):
        """The note a pad plays (row 0 = top), or None."""
        if self._is_drum():
            block = (0 if row >= 4 else 2) + (1 if col >= 4 else 0)
            note = self._drum_start + block * 16 + (3 - row % 4) * 4 + col % 4
        elif self._in_key:
            # Scale layout: from the root at or above the bottom note, plus the
            # scale steps moved with Left/Right.
            root, scale = self._root(), self._scale()
            notes = [n for n in range(128) if (n - root) % 12 in scale]
            start = next((i for i, n in enumerate(notes) if n >= self._bottom_note and (n - root) % 12 == 0), 0)
            index = start + self._degree_offset + (7 - row) * self._row_offset(True, len(scale)) + col
            if index < 0:
                return None
            note = notes[index] if index < len(notes) else None
        else:
            note = self._bottom_note + (7 - row) * self._row_offset(False, 12) + col
        return note if note is not None and 0 <= note < 128 else None

    def _update_pads(self):
        copies = {}
        for button in self.matrix:
            row, col = button.coordinate
            note = None if self._settings else self._pad_pitch(row, col)
            copy = copies.get(note, 0)
            if note is not None and FIRST_CHANNEL + copy <= LAST_CHANNEL:
                copies[note] = copy + 1
                button.set_mode(PlayableControl.Mode.playable_and_listenable)
                button.identifier = note
                button.channel = FIRST_CHANNEL + copy
            else:
                button.set_mode(PlayableControl.Mode.listenable)
                button.identifier = pad_note(row, col)
                button.channel = 0
        self._update_leds()

    # --- Pads -----------------------------------------------------------------

    @matrix.pressed
    def matrix(self, button):
        row, col = button.coordinate
        if self._settings:
            self._on_setting_pressed(row, col)
            return
        self._pressed.add((row, col))
        if self._is_drum():
            note = self._pad_pitch(row, col)
            pad = self._drum_rack.drum_pads[note] if note is not None else None
            if liveobj_valid(pad):
                self._drum_rack.view.selected_drum_pad = pad
        self._update_leds()

    @matrix.released
    def matrix(self, button):
        self._pressed.discard(button.coordinate)
        self._update_leds()

    # --- Arrows ---------------------------------------------------------------

    @up_button.pressed
    def up_button(self, _):
        self._shift(16 if self._is_drum() else 12)

    @down_button.pressed
    def down_button(self, _):
        self._shift(-16 if self._is_drum() else -12)

    @right_button.pressed
    def right_button(self, _):
        self._shift_sideways(1)

    @left_button.pressed
    def left_button(self, _):
        self._shift_sideways(-1)

    def _shift_sideways(self, direction):
        # A semitone (Scale layout: a scale step; Drum layout: 4 pads).
        if self._is_drum():
            self._shift(4 * direction)
        elif self._in_key and not self._settings:
            self._degree_offset += direction
            self._pressed = set()
            self._show_message('Paunchpad Note: bottom left %s' % note_name(self._pad_pitch(7, 0) or 0))
            self._update_pads()
        else:
            self._shift(direction)

    def _shift(self, amount):
        if self._settings:
            return
        if self._is_drum():
            self._drum_start = clamp(self._drum_start + amount, 0, 64)
            self._show_message('Paunchpad Note: drum pads %s - %s' % (note_name(self._drum_start), note_name(self._drum_start + 63)))
        else:
            self._bottom_note = clamp(self._bottom_note + amount, 0, 120)
            self._show_message('Paunchpad Note: bottom left %s' % note_name(self._bottom_note))
        self._pressed = set()
        self._update_pads()

    # --- Settings (Shift + Note again) -----------------------------------------

    def toggle_settings(self):
        self._settings = not self._settings
        self._pressed = set()
        self._show_message('Paunchpad Note: settings' if self._settings else 'Paunchpad Note: play')
        self._update_pads()

    def _on_setting_pressed(self, row, col):
        song = self.song
        if row == TOGGLE_ROW and col == 0:
            self._in_key = not self._in_key
            self._degree_offset = 0
            self._show_message('Paunchpad Note: %s layout' % ('Scale' if self._in_key else 'Chromatic'))
        elif row in (BLACK_KEY_ROW, WHITE_KEY_ROW):
            root = (BLACK_KEYS if row == BLACK_KEY_ROW else WHITE_KEYS).get(col)
            if root is not None:
                song.root_note = root
                self._announce_scale()
        elif row in SCALE_ROWS:
            index = SCALE_ROWS.index(row) * WIDTH + col
            if index < len(SCALES):
                try:
                    song.scale_name = self._scale_name(index)
                except Exception:
                    self._show_message('Paunchpad: could not set scale "%s" in Live' % self._scale_name(index))
                self._announce_scale()
        elif row == OVERLAP_ROW:
            overlap = OVERLAPS[col] if col < len(OVERLAPS) else SEQUENTIAL if col == WIDTH - 1 else None
            if overlap is not None:
                self._overlap = overlap
                self._show_message('Paunchpad Note: overlap %s' % overlap)
        self._update_leds()

    def _scale_name(self, index):
        intervals, fallback = SCALES[index]
        return self._scale_names.get(intervals, fallback)

    def _current_scale_index(self):
        return next((i for i, (scale, _) in enumerate(SCALES) if scale == self._scale()), None)

    def _announce_scale(self):
        index = self._current_scale_index()
        name = self._scale_name(index) if index is not None else getattr(self.song, 'scale_name', '')
        self._show_message('Paunchpad: root %s  -  scale %s' % (NOTE_NAMES[self._root()], name))

    @listens('root_note')
    def __on_root_note_changed(self):
        self._update_pads()

    @listens('scale_name')
    def __on_scale_changed(self):
        self._update_pads()

    # --- LEDs -----------------------------------------------------------------

    def _setting_color(self, row, col):
        if row == TOGGLE_ROW:
            return (SCALE_ON_COLOR if self._in_key else CHROMATIC_COLOR) if col == 0 else BLACK
        if row in (BLACK_KEY_ROW, WHITE_KEY_ROW):
            root = (BLACK_KEYS if row == BLACK_KEY_ROW else WHITE_KEYS).get(col)
            if root is None:
                return BLACK
            return ROOT_KEY_SELECTED if root == self._root() else ROOT_KEY
        if row in SCALE_ROWS:
            index = SCALE_ROWS.index(row) * WIDTH + col
            if index >= len(SCALES):
                return BLACK
            return SCALE_SELECTED if index == self._current_scale_index() else SCALE_COLOR
        if row == OVERLAP_ROW:
            overlap = OVERLAPS[col] if col < len(OVERLAPS) else SEQUENTIAL if col == WIDTH - 1 else None
            if overlap is None:
                return BLACK
            return OVERLAP_SELECTED if overlap == self._overlap else OVERLAP_COLOR
        return BLACK

    def _pad_color(self, row, col):
        if self._settings:
            return self._setting_color(row, col)
        note = self._pad_pitch(row, col)
        if note is None:
            return BLACK
        if (row, col) in self._pressed:
            return PRESSED
        if self._is_drum():
            pad = self._drum_rack.drum_pads[note]
            if pad == self._drum_rack.view.selected_drum_pad:
                return DRUM_SELECTED
            return DRUM_FILLED if liveobj_valid(pad) and pad.chains else DRUM_EMPTY
        degree = (note - self._root()) % 12
        if degree == 0:
            return ROOT
        return IN_SCALE if degree in self._scale() else BLACK

    def _update_leds(self):
        if not self.is_enabled():
            return
        for button in self.matrix:
            row, col = button.coordinate
            color = self._pad_color(row, col)
            if self._pad_colors.get((row, col)) != color:
                self._pad_colors[(row, col)] = color
                button.color = color

    def set_matrix(self, matrix):
        # Give pads back their plain programmer-mode identity when we lose them.
        for button in self.matrix:
            element = button._control_element
            if element is not None:
                element.reset_state()
        self.matrix.set_control_element(matrix)
        self._pad_colors = {}
        self._update_pads()

    def on_enabled_changed(self):
        super(NoteModeComponent, self).on_enabled_changed()
        self._pressed = set()
        self._pad_colors = {}
        if self.is_enabled():
            self._settings = False
            self._update_track()
        else:
            self._sync_arm()      # not from a notification: disarm right away
        self._update_pads()
