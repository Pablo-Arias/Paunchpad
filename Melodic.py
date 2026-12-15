from __future__ import absolute_import, print_function, unicode_literals
from collections import defaultdict
import json
import logging
import math
import random
import time
import Live
from ableton.v2.base import clamp, depends, listens, listens_group, liveobj_valid, nop, task
from ableton.v2.control_surface import Component
from ableton.v2.control_surface.control import ButtonControl, control_list, control_matrix
from novation.colors import Rgb
from novation.util import get_midi_color_value_for_track

from .Faders import brightened, dimmed, whitened
# Not `from . import Generator`: that hands back the copy the package keeps as an
# attribute since Live started, so a changed Generator.py was ignored until a restart.
import importlib as _importlib
Generator = _importlib.import_module(__package__ + '.Generator')
from .TrackLocks import save_lock, saved_lock
from .Sequencer import (
    ACCENT_DOUBLE_TAP_TIME, ACCENT_MAX, ACCENT_WEIGHTS, DEFAULT_SYNC_RATE, DOUBLE_TAP_TIME, LONG_NOTE_HOLD, MAX_MUTATION,
    MICRO_AVAILABLE_COLOR, MICRO_POSITION_COLOR, MICRO_POSITIONS, MICRO_STEPS, MUTATION, MUTATION_COLOR,
    NUM_PATTERNS, OUT_OF_RANGE_NOTES, PATTERNS, PATTERN_SETTINGS, PROBABILITY, PROBABILITY_COLOR, RANDOM_CURVE,
    RATE_COLOR, STEPS, SYNC_RATE_NAMES, SYNC_RATES, TIME_EPSILON, VELOCITY, accent_place, accented_velocity,
    color_for_live_color,
    hit_strength, pulse, release_modifiers, resize_generated_clip, set_clip_loop_end)

logger = logging.getLogger(__name__)

WIDTH = 8
NOTE_ROWS = 7                 # rows 0-6: pitches, top row = highest
LOOP_ROW = 7                  # bottom row: loop selector, one pad per page
STEPS_PER_PAGE = WIDTH
NEW_CLIP_LENGTH = 4.0         # beats: a new clip is one bar
GENERATED_CLIP_LENGTH = 8.0   # beats: a clip made by Shift + clip pad (session) is two bars
SMART_STYLES = ('bass', 'melody', 'wild')
# A bass line written while the rows shown start at or above this note (C2) goes
# down to the root from BASS_ROOT_FROM (C1) up, and the rows follow it there.
BASS_HIGHEST_START = 48
BASS_ROOT_FROM = 36
DEFAULT_VELOCITY = 100
DEFAULT_ROOT_OCTAVE_NOTE = 60  # the bottom row starts on the root note from C3 up
CHROMATIC = tuple(range(12))
# Live has no listener for the highlighted clip slot: follow it through the
# detail clip listener, plus a light poll for empty slots.
SLOT_POLL_INTERVAL = 0.2
# Shift + loop pad: a new page. What it writes is set per sequencer in Config.py
# (GENERATORS): 'bass' or 'melody' = a techno bass line / melody from Generator.py
# (rhythm characters, the root on the strong steps, velocities, chances; hit
# harder for more notes); 'random' = the earlier behaviour:
# fill that page with random notes from the rows shown, one
# per step at most, on random steps. The velocity sets how many: the fraction of
# steps is ((velocity - 1) / 126) ** RANDOM_CURVE (in Sequencer.py), at least one
# note: velocity 40 -> 1 note, 64 -> 2, 80 -> 3, 90 -> 4, 100 -> 5, 110 -> 6, 127 -> all 8.
# Changing the looped pages while the clip plays switches at the end of the
# page that's playing. A jump forward is made by a fast timer this many seconds
# before the page ends (a page's last step starts well before that).
LOOP_JUMP_TIMER_MS = 10
LOOP_JUMP_LOOKAHEAD = 0.02

BLACK = Rgb.BLACK.midi_value
DIM = Rgb.DARK_GREY.midi_value
WHITE = Rgb.WHITE.midi_value
PLAYHEAD_COLUMN = Rgb.GREEN_HALF.midi_value
PLAYHEAD_NOTE = WHITE
PAGE_IN_LOOP = DIM
PAGE_SHOWN = WHITE
PAGE_PLAYING = Rgb.GREEN.midi_value
PAGE_PINNED = pulse(WHITE)                # the page the view is pinned to
HIDDEN_NOTES = WHITE                      # Up / Down when the loop has notes above / below the rows
# Right column, as in the drum sequencer (LPP MK3 labels): Patterns, Steps,
# Pattern Settings, Velocity, Probability, Mutation, Micro Steps.
VALUE_VIEWS = (VELOCITY, PROBABILITY, MUTATION)
NOTE_VIEWS = VALUE_VIEWS + (MICRO_STEPS,)
AVAILABLE_VIEWS = (PATTERNS, STEPS, PATTERN_SETTINGS) + NOTE_VIEWS
# Velocity / Probability / Mutation views: the note rows are one slider per
# step, NOTE_LEVELS high (top = the most). Tapping a pad sets every note that
# starts on that step: velocity 18 ... 127, chance 14% ... 100%, velocity range
# none ... 100 softer (Live's velocity deviation).
NOTE_LEVELS = 7
# Hold Probability + tap a page pad: new chances for the page's notes, around
# CHANCE_LOW (softest hit) ... CHANCE_HIGH (hardest), +- CHANCE_SPREAD at random.
CHANCE_LOW = 0.2
CHANCE_HIGH = 0.9
CHANCE_SPREAD = 0.15
# Hold Velocity / Mutation + tap a page pad: accents on the off-beats (twice:
# the down-beats), as the drum sequencer's velocity accents (ACCENT_WEIGHTS):
# velocities move +-accent_max (Config.py: VELOCITY_ACCENT_PERCENT), velocity
# ranges go from nothing (weight 0) to MAX_MUTATION (weight 1).
SETTINGS_STEP_ROWS = (0, 1, 2, 3)   # Pattern Settings: 32 steps to set the loop end
SETTINGS_STEPS = 32
SYNC_RATE_ROW = 4                   # Pattern Settings: step rate 1/4 ... 1/32T

# Pattern Settings, rows 6-8 (melodic only), inspired by the LPP MK3 scale page:
# root note as a piano keyboard, then the scale type.
BLACK_KEY_ROW, WHITE_KEY_ROW, SCALE_ROW = 5, 6, 7
# Pattern Settings, at the end of the black keys: one key shared by all melodic
# sequencers (Live's key; green) or each its own (dim). Config.py: SHARED_KEY.
KEY_SHARING_COL = 7
KEY_SHARED_COLOR = Rgb.GREEN.midi_value
KEY_OWN_COLOR = DIM
OWN_KEY_DATA = 'paunchpad_key'      # a sequencer's own key, saved on its track
BLACK_KEYS = {1: 1, 2: 3, 4: 6, 5: 8, 6: 10}            # column -> semitone above C
WHITE_KEYS = {0: 0, 1: 2, 2: 4, 3: 5, 4: 7, 5: 9, 6: 11}
NOTE_NAMES = ('C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B')
# Novation's scale list (as on the Launchpad/Launchkey firmware), by intervals.
# Row 8 shows the first 8; hold Shift for the next 8. Names come from Live.
# The scales, from the most used to the most exotic: the modes first, then minor
# and major variants, pentatonics and blues, then the rest (Live 12's scales,
# with Live's names; any other scale Live has comes last: see all_scales()).
# The scale row shows 8 at a time, pages turned with Left / Right.
SCALES = (
    ((0, 2, 4, 5, 7, 9, 11), 'Major'), ((0, 2, 3, 5, 7, 8, 10), 'Minor'),
    ((0, 2, 3, 5, 7, 9, 10), 'Dorian'), ((0, 2, 4, 5, 7, 9, 10), 'Mixolydian'),
    ((0, 2, 4, 6, 7, 9, 11), 'Lydian'), ((0, 1, 3, 5, 7, 8, 10), 'Phrygian'),
    ((0, 1, 3, 5, 6, 8, 10), 'Locrian'), ((0, 2, 3, 5, 7, 8, 11), 'Harmonic Minor'),
    ((0, 2, 3, 5, 7, 9, 11), 'Melodic Minor'), ((0, 2, 4, 5, 7, 8, 11), 'Harmonic Major'),
    ((0, 1, 4, 5, 7, 8, 10), 'Phrygian Dominant'), ((0, 3, 5, 7, 10), 'Minor Pentatonic'),
    ((0, 2, 4, 7, 9), 'Major Pentatonic'), ((0, 3, 5, 6, 7, 10), 'Minor Blues'),
    ((0, 2, 3, 6, 7, 9, 10), 'Dorian #4'), ((0, 2, 3, 6, 7, 8, 11), 'Hungarian Minor'),
    ((0, 2, 4, 6, 7, 9, 10), 'Lydian Dominant'), ((0, 2, 4, 6, 8, 9, 11), 'Lydian Augmented'),
    ((0, 1, 3, 4, 6, 8, 10), 'Super Locrian'), ((0, 2, 4, 6, 8, 10), 'Whole Tone'),
    ((0, 1, 3, 4, 6, 7, 9, 10), 'Half-whole Dim.'), ((0, 2, 3, 5, 6, 8, 9, 11), 'Whole-half Dim.'),
    ((0, 1, 3, 4, 5, 6, 8, 10), '8-Tone Spanish'), ((0, 1, 4, 5, 7, 8, 11), 'Bhairav'),
    ((0, 2, 3, 7, 8), 'Hirajoshi'), ((0, 1, 5, 7, 10), 'In-Sen'), ((0, 1, 5, 6, 10), 'Iwato'),
    ((0, 2, 3, 7, 9), 'Kumoi'), ((0, 1, 3, 7, 8), 'Pelog Selisir'), ((0, 1, 5, 7, 8), 'Pelog Tembung'),
    ((0, 2, 3, 4, 6, 7, 8, 10, 11), 'Messiaen 3'), ((0, 1, 2, 5, 6, 7, 8, 11), 'Messiaen 4'),
    ((0, 1, 5, 6, 7, 11), 'Messiaen 5'), ((0, 2, 4, 5, 6, 8, 10, 11), 'Messiaen 6'),
    ((0, 1, 2, 3, 5, 6, 7, 8, 9, 11), 'Messiaen 7'))
SCALES_PER_PAGE = WIDTH
# Root rows: their empty cells in the track colour at ROOT_ROW_BRIGHTNESS (the
# Launchpad shows dark palette colours brighter than they are, so keep it low),
# and a note on them in ROOT_NOTE_COLOR, so it can't be mistaken for the row.
ROOT_ROW_BRIGHTNESS = 0.2
ROOT_NOTE_COLOR = Rgb.WHITE.midi_value
ROOT_NOTE_COLOR_ON_WHITE = Rgb.AQUA.midi_value     # white and grey tracks, whose notes are white already
ROOT_KEY = Rgb.BLUE_HALF.midi_value
ROOT_SELECTED = Rgb.BLUE.midi_value
SCALE_COLOR = Rgb.MINT_HALF.midi_value
SCALE_SELECTED = Rgb.MINT.midi_value
SCALE_SELECTED_OFF = WHITE                  # the selected scale while Scale mode is off (chromatic)


def note_name(pitch):
    """Live's note naming: middle C (60) is C3."""
    return '%s%d' % (NOTE_NAMES[pitch % 12], pitch // 12 - 2)


def live_scale_names():
    """Live 12's scale names by intervals (the same source the Launchkey MK4 script uses)."""
    try:
        return dict((tuple(intervals), name) for name, intervals in Live.Song.get_all_scales_ordered())
    except Exception:
        return {}


_ALL_SCALES = []


def all_scales():
    """(intervals, name) for every scale, in SCALES' order (modes first), with
    Live's own intervals and names when Live has them; scales Live has that
    SCALES doesn't list come last, in Live's order. Read once."""
    if not _ALL_SCALES:
        try:
            live = [(tuple(intervals), name) for name, intervals in Live.Song.get_all_scales_ordered()]
        except Exception:
            live = []
        by_name = dict((name, intervals) for intervals, name in live)
        ordered = [(by_name.get(name, intervals), name) for intervals, name in SCALES]
        listed = set(name for _, name in SCALES)
        _ALL_SCALES.append(tuple(ordered + [s for s in live if s[1] not in listed]))
    return _ALL_SCALES[0]


def song_scale(song):
    """
    The intervals of Live's current scale, from its scale *name*: the script sets
    the name itself, so it's always current, while Live's scale_intervals may
    still hold the previous scale for a moment after a change (a scale pad then
    read the old scale: a new scale looked already selected, or was moved to
    from the wrong one). Falls back to scale_intervals.
    """
    name = getattr(song, 'scale_name', None)
    intervals = _scales_by_name().get(name) or tuple(getattr(song, 'scale_intervals', ()) or ())
    return tuple(intervals) or CHROMATIC


_SCALES_BY_NAME = []


def _scales_by_name():
    # Live's scale table never changes: read it once (this runs for every pad drawn).
    if not _SCALES_BY_NAME:
        by_name = dict((n, i) for i, n in live_scale_names().items())
        by_name.update((n, i) for i, n in all_scales() + SCALES if n not in by_name)
        _SCALES_BY_NAME.append(by_name)
    return _SCALES_BY_NAME[0]


class KeySettings(object):
    """Whether the melodic sequencers share one key (Live's) or each has its own.
    Saved in the Live Set; Config.py's SHARED_KEY is the default."""
    DATA_KEY = 'paunchpad_shared_key'

    def __init__(self, song, default=True):
        self._song = song
        self._default = default
        self.listeners = []

    @property
    def shared(self):
        try:
            saved = self._song.get_data(self.DATA_KEY, None)
        except (AttributeError, RuntimeError):
            saved = None
        return self._default if saved is None else bool(saved)

    def toggle(self):
        shared = not self.shared
        try:
            self._song.set_data(self.DATA_KEY, shared)
        except (AttributeError, RuntimeError) as e:
            logger.info('Paunchpad key: could not save the key sharing (%s)', e)
        for listener in list(self.listeners):
            listener()
        return shared

    # The shared key itself. Live 12 keeps a key per clip, and Live's key follows
    # the highlighted clip: opening another melodic sequencer highlights its clip,
    # which brought that clip's old key back. So the shared key is kept here (in
    # the Set) and put back on Live when that happens.
    KEY_DATA_KEY = 'paunchpad_shared_key_value'

    @property
    def key(self):
        """(root, scale name, Scale mode on), or None before the first one."""
        try:
            saved = json.loads(self._song.get_data(self.KEY_DATA_KEY, '') or 'null')
            return (int(saved['root']) % 12, saved['scale'], bool(saved['on'])) if saved else None
        except (AttributeError, RuntimeError, ValueError, TypeError, KeyError):
            return None

    def save_key(self, key):
        try:
            self._song.set_data(self.KEY_DATA_KEY, json.dumps({'root': key[0], 'scale': key[1], 'on': key[2]}))
        except (AttributeError, RuntimeError) as e:
            logger.info('Paunchpad key: could not save the shared key (%s)', e)


def root_offset(root, anchor):
    """Where a root sits, in semitones from `anchor` (the key the clips started
    in): the nearest one, -5 to +6. Each root has one place, so going back to a
    key puts the notes back where they were, whatever the keys in between."""
    return (root - anchor + 5) % 12 - 5


def remap_pitch(pitch, old_root, old_scale, new_root, new_scale, anchor=None):
    """A pitch moved to a new key: by scale step when the scale changes (the 3rd
    stays the 3rd), by the nearest interval when the root changes (at most 6
    semitones). With `anchor`, the root moves to its place around the anchor
    (see root_offset) instead: going round the keys never drifts an octave
    (G -> C -> D -> G by the nearest intervals is +5, +2, +5: an octave up).
    Notes outside the old scale keep their distance from the scale note below them."""
    octave, semitones = divmod(pitch - old_root, 12)
    below = max(i for i, step in enumerate(old_scale) if step <= semitones)
    extra = semitones - old_scale[below]
    if len(new_scale) == len(old_scale):
        degree = below
    else:
        degree = int(round(below * len(new_scale) / float(len(old_scale))))
        if degree >= len(new_scale):
            octave, degree = octave + 1, degree - len(new_scale)
    if anchor is None:
        root_shift = (new_root - old_root + 6) % 12 - 6
    else:
        root_shift = root_offset(new_root, anchor) - root_offset(old_root, anchor)
    return old_root + root_shift + 12 * octave + new_scale[degree] + extra


def transpose_clip_key(clip, old_root, old_scale, new_root, new_scale, anchor=None):
    """Move every note of a MIDI clip to the new key; returns how many moved."""
    start = min(clip.start_marker, clip.loop_start, 0.0)
    end = max(clip.end_marker, clip.loop_end)
    notes = clip.get_notes_extended(0, 128, start, end - start + 1.0)
    moved = 0
    for note in notes:
        pitch = clamp(remap_pitch(note.pitch, old_root, old_scale, new_root, new_scale, anchor), 0, 127)
        if pitch != note.pitch:
            note.pitch = pitch
            moved += 1
    if moved:
        clip.apply_note_modifications(notes)
    return moved


def random_note_count(velocity):
    """How many of a page's steps Shift + loop pad fills, for a press velocity."""
    amount = (clamp(velocity, 1, 127) - 1) / 126.0
    return max(1, int(round(STEPS_PER_PAGE * amount ** RANDOM_CURVE)))


class VelocityButtonControl(ButtonControl):
    """ButtonControl that remembers the velocity of the last press."""

    class State(ButtonControl.State):
        velocity = DEFAULT_VELOCITY

        def _on_value(self, value, *a, **k):
            if value:
                self.velocity = value
            super(VelocityButtonControl.State, self)._on_value(value, *a, **k)


class MelodicSequencerComponent(Component):
    """
    A Push-style melodic step sequencer on the full grid, editing the MIDI clip
    in the selected track's highlighted clip slot.

    Rows 1-7: seven consecutive notes of Live's scale (chromatic when Scale mode
    is off), lowest at the bottom; columns: 8 steps. Row 8: loop selector, one
    pad per page of 8 steps. Scene launch buttons: Patterns / Steps / Pattern
    Settings views, as in the drum sequencer. Patterns are the selected track's
    first eight clip slots.
    """
    matrix = control_matrix(VelocityButtonControl)
    view_buttons = control_list(ButtonControl, control_count=8)
    up_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')
    down_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')
    left_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')
    right_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')
    octave_up_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')
    octave_down_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')
    clear_button = ButtonControl(color='Action.Delete', pressed_color='Action.DeletePressed')
    duplicate_button = ButtonControl(color='Action.Duplicate', pressed_color='Action.DuplicatePressed')
    shift_button = ButtonControl(color='DefaultButton.Off', pressed_color='DefaultButton.Off')
    play_button = ButtonControl()

    @depends(show_message=None)
    def __init__(self, default_track_index=None, show_message=None, lock_key=None, on_key_changed=None, key_settings=None,
                 *a, **k):
        super(MelodicSequencerComponent, self).__init__(*a, **k)
        # Called with (old root, old scale, new root, new scale) when the key is
        # changed here: the script transposes the melodic sequencers' playing clips.
        self._on_key_changed = on_key_changed or nop
        self._key_settings = key_settings
        self._own_keys = {}           # track -> (root, scale name, scale on): each sequencer's own key
        if key_settings is not None:
            key_settings.listeners.append(self._on_key_sharing_changed)
        self._lock_key = lock_key     # name its track lock is saved under in the Live Set
        self._default_track_index = default_track_index
        self._show_message = show_message or nop
        self._scale_names = live_scale_names()
        self._bottom_pitch = None
        self._track = None            # the locked track
        self._locked_slot = None      # the locked clip slot on it
        self._last_highlighted = None
        self._rejected_track = None
        self._restoring = False
        self._slot = None
        self._clip = None
        self._resolution = DEFAULT_SYNC_RATE
        self._view = STEPS
        self._duplicate_source = None
        self._duplicate_page_source = None
        self._row_offset = None       # index into the scale notes of the bottom row
        self._page = 0
        self._follow = True           # the view follows the playhead until a page is chosen by hand
        self._notes = []              # notes in the loop: (start step, length in steps, note)
        self._playhead_step = None
        self._held_cells = []         # (step, pitch) in press order
        self._held_since = {}         # (step, pitch) -> when it was pressed
        self._pressed_cells = {}      # pad (row, col) -> the (step, pitch) it was pressed on
        self._edited_cells = set()
        self._pending_removal = set()
        self._held_loop_pads = []
        self._last_loop_tap = None    # (page, time, follow state before the tap)
        self._clock = time.time
        self._random = random.Random()
        self._pulse_colors = {}
        self._last_page_gesture = None    # (view, page, time): for a double tap
        self._view_button_used = False    # a Velocity / Probability / Mutation button held as a modifier
        self._rows_before_arrow = None    # the rows before the last arrow press (arrow + page pad)
        self._scale_page = 0              # Pattern Settings: which 8 scales the scale row shows
        self._velocity_bases = {}         # page -> (clip, usual velocity, its notes after the last tap)
        self.accent_max = ACCENT_MAX      # set by the script from Config.py
        self.generator = 'random'         # Shift + page pad: 'bass', 'melody' or 'random' (Config.py)
        self.follow_selection = True      # False: stays on its start track (Config.SEQUENCERS_FOLLOW_SELECTION)
        self.creativity = 0.5             # 0 = the usual patterns ... 1 = the unusual ones (Config.py)
        self._pending_loop_end = None     # (clip, loop end to set once the playhead wraps)
        self._pending_jump = None         # (clip, page end, jump in beats)
        self._last_position = None
        self._loop_end_task = self._tasks.add(task.run(self._apply_pending_loop_end))
        self._loop_end_task.kill()
        self._jump_timer = Live.Base.Timer(callback=self._on_jump_timer, interval=LOOP_JUMP_TIMER_MS, repeat=True)
        self._pad_colors = {}
        self.__on_selected_track_changed.subject = self.song.view
        self.__on_detail_clip_changed.subject = self.song.view
        self._tasks.add(task.loop(task.sequence(task.wait(SLOT_POLL_INTERVAL), task.run(self._poll_highlighted_slot))))
        self.__on_song_is_playing_changed.subject = self.song
        for name, listener in (('root_note', self.__on_scale_changed),
                               ('scale_name', self.__on_scale_changed_name),
                               ('scale_mode', self.__on_scale_mode_changed)):
            try:
                listener.subject = self.song
            except Exception:
                pass  # Live without song scales: chromatic
        self._update_target()

    # --- Target: selected track, highlighted clip slot ----------------------

    # The sequencer is locked to a track (and clip slot): selecting a track or slot
    # while the melodic sequencer is shown changes it; selections made elsewhere
    # (session mode, drum sequencer) don't.

    @listens('selected_track')
    def __on_selected_track_changed(self):
        if self.is_enabled() and not self._restoring:
            self._lock_to_selection()

    @listens('detail_clip')
    def __on_detail_clip_changed(self):
        if self.is_enabled() and not self._restoring:
            self._lock_to_selection()

    def _poll_highlighted_slot(self):
        # Live has no listener for the highlighted slot (e.g. selecting an empty slot).
        highlighted = self.song.view.highlighted_clip_slot
        if self.is_enabled() and not self._restoring and highlighted != self._last_highlighted:
            self._lock_to_selection()

    def _lock_to_selection(self):
        view = self.song.view
        track = view.selected_track
        highlighted = view.highlighted_clip_slot
        self._last_highlighted = highlighted
        if not liveobj_valid(track):
            return
        if not self.follow_selection and liveobj_valid(self._track) and track != self._track:
            return      # fixed on its track: only a slot of its own track is followed
        if not track.has_midi_input:
            if track != self._rejected_track:
                self._rejected_track = track
                self._show_message('Paunchpad melodic sequencer: "%s" is not a MIDI track, staying on "%s"'
                                   % (track.name, self._track.name if liveobj_valid(self._track) else '-'))
            return
        self._rejected_track = None
        if track != self._track:
            self._show_message('Paunchpad melodic sequencer: track "%s"' % track.name)
            save_lock(self.song, self._lock_key, track)
        self._track = track
        if liveobj_valid(highlighted) and highlighted.canonical_parent == track:
            self._locked_slot = highlighted
        elif self._locked_slot is not None and self._locked_slot.canonical_parent != track:
            self._locked_slot = None
        self._update_target()

    def _show_locked_track(self):
        """Coming back to the sequencer: show its locked track and slot in Live. The
        first time, lock to its default track (or, if that isn't a MIDI track, the
        selected one)."""
        if not liveobj_valid(self._track) or self._track not in list(self.song.tracks):
            self._track = None
            saved = saved_lock(self.song, self._lock_key) if self.follow_selection else None
            default = saved if saved is not None and saved.has_midi_input else self._default_track()
            if default is not None:
                # First time: the track saved in the Set, or its default track, shown in Live.
                self._track = default
                self._locked_slot = None
            else:
                self._lock_to_selection()
                return
        view = self.song.view
        self._restoring = True
        try:
            if view.selected_track != self._track:
                view.selected_track = self._track
            if liveobj_valid(self._locked_slot) and view.highlighted_clip_slot != self._locked_slot:
                view.highlighted_clip_slot = self._locked_slot
        finally:
            self._restoring = False
        highlighted = view.highlighted_clip_slot
        if self._locked_slot is None and liveobj_valid(highlighted) and highlighted.canonical_parent == self._track:
            self._locked_slot = highlighted
        self._last_highlighted = highlighted
        self._show_message('Paunchpad melodic sequencer: track "%s"' % self._track.name)
        self._update_target()

    def set_follow_selection(self, follow):
        """False: the sequencer stays on its start track (Config.py), whatever track
        the Set saved for it or gets selected."""
        self.follow_selection = follow
        if not follow:
            start = self._default_track()
            if start is not None and start != self._track:
                self._track, self._locked_slot = start, None
                self._update_target()

    def locked_track(self):
        """The sequencer's track, even before it has been opened (after loading,
        a sequencer only looks its track up when first shown): the saved lock, or
        its default track."""
        if liveobj_valid(self._track) and self._track in list(self.song.tracks):
            return self._track
        saved = saved_lock(self.song, self._lock_key) if self.follow_selection else None
        return saved if saved is not None and saved.has_midi_input else self._default_track()

    def _default_track(self):
        tracks = list(self.song.tracks)
        index = self._default_track_index
        track = tracks[index] if index is not None and index < len(tracks) else None
        return track if liveobj_valid(track) and track.has_midi_input else None

    def _update_target(self):
        track = self._track if liveobj_valid(self._track) else None
        slot = self._locked_slot if track is not None else None
        if liveobj_valid(slot) and slot.canonical_parent != track:
            slot = None
        self._track = track
        self.__on_track_color_changed.subject = track
        self.__on_playing_slot_index_changed.subject = track
        if slot != self._slot:
            self._slot = slot
            self.__on_slot_has_clip_changed.subject = slot
            self._page = 0
        self._update_clip()

    def save_current_lock(self):
        """Save the lock in the Set (the script does this when tracks are added,
        moved or deleted), so reopening the Set finds this track even if it moved."""
        if liveobj_valid(self._track) and self._track in list(self.song.tracks):
            save_lock(self.song, self._lock_key, self._track)

    @listens('color')
    def __on_track_color_changed(self):
        self._update_leds()

    @listens('playing_slot_index')
    def __on_playing_slot_index_changed(self):
        self._follow_playing_clip()

    def _follow_playing_clip(self):
        # When a clip starts on the locked track, the sequencer edits it (and, while
        # shown, highlights it in Live). When the track stops, the last one stays;
        # a clip picked by hand stays until the next clip starts.
        track = self._track
        index = track.playing_slot_index if liveobj_valid(track) else -1
        slots = list(track.clip_slots) if liveobj_valid(track) else []
        if not (0 <= index < len(slots) and slots[index].has_clip) or slots[index] == self._locked_slot:
            return
        slot = slots[index]
        self._locked_slot = slot
        if self.is_enabled():
            self._restoring = True
            try:
                self.song.view.highlighted_clip_slot = slot
            finally:
                self._restoring = False
            self._last_highlighted = slot
        self._update_target()

    @listens('has_clip')
    def __on_slot_has_clip_changed(self):
        self._update_clip()

    def _update_clip(self):
        slot = self._slot
        clip = slot.clip if liveobj_valid(slot) and slot.has_clip and slot.clip.is_midi_clip else None
        changed = clip != self._clip
        if changed:
            self._clip = clip
            self.__on_notes_changed.subject = clip
            self.__on_loop_end_changed.subject = clip
            self.__on_loop_start_changed.subject = clip
            self.__on_playing_position_changed.subject = clip
            self.__on_playing_status_changed.subject = clip
        self._refresh_notes()
        if changed and liveobj_valid(clip):
            self._show_clip_notes()

    def _note_rows_summary(self):
        """(visible, above, below, off scale): the loop's notes against the rows shown."""
        rows = self._row_pitches()
        if not rows:
            return 0, 0, 0, 0
        in_scale = set(self._scale_notes())
        visible = above = below = off_scale = 0
        for _, _, note in self._notes:
            if note.pitch not in in_scale:
                off_scale += 1
            elif note.pitch > rows[-1]:
                above += 1
            elif note.pitch < rows[0]:
                below += 1
            else:
                visible += 1
        return visible, above, below, off_scale

    def _show_clip_notes(self):
        """A new clip is shown: if none of its notes are on the rows, move the rows
        to its lowest note (the root at or below it), and say if some notes can't
        be shown because they're outside the scale."""
        visible, above, below, off_scale = self._note_rows_summary()
        in_scale = [note.pitch for _, _, note in self._notes if note.pitch in set(self._scale_notes())]
        if not visible and in_scale:
            notes = self._scale_notes()
            lowest = min(in_scale)
            root = self._root_note()
            start = lowest - (lowest - root) % 12
            self._row_offset = next((i for i, n in enumerate(notes) if n >= start), 0)
            self._update_leds()
            visible, above, below, off_scale = self._note_rows_summary()
        rows = self._row_pitches()
        logger.info('Paunchpad melodic: clip "%s" on "%s": %d notes, rows %s-%s: %d shown, %d above, %d below, %d outside the scale',
                    getattr(self._clip, 'name', ''), getattr(self._track, 'name', ''), len(self._notes),
                    note_name(rows[0]) if rows else '-', note_name(rows[-1]) if rows else '-',
                    visible, above, below, off_scale)
        if off_scale and self.is_enabled():
            self._show_message('Paunchpad: %d note(s) of this clip are outside the scale and not shown '
                               '(tap the selected scale again in Pattern Settings to switch Scale mode off)' % off_scale)

    @listens('notes')
    def __on_notes_changed(self):
        self._refresh_notes()

    @listens('loop_end')
    def __on_loop_end_changed(self):
        self._refresh_notes()

    @listens('loop_start')
    def __on_loop_start_changed(self):
        self._refresh_notes()

    @listens('playing_position')
    def __on_playing_position_changed(self):
        self._check_loop_wrap()
        self._update_playhead()

    @listens('playing_status')
    def __on_playing_status_changed(self):
        self._update_playhead()

    @listens('is_playing')
    def __on_song_is_playing_changed(self):
        self._update_leds()

    # --- Scale ------------------------------------------------------------

    @listens('root_note')
    def __on_scale_changed(self):
        self._realign_rows()

    @listens('scale_name')
    def __on_scale_changed_name(self):
        self._realign_rows()

    @listens('scale_mode')
    def __on_scale_mode_changed(self):
        self._realign_rows()

    def _realign_rows(self):
        # After a key/scale change, put the root nearest the old bottom row on the
        # bottom row (at most 6 semitones away, a tie going down): the same way the
        # playing clips' notes move (remap_pitch), so the grid moves with them.
        # (The root "in the same octave" put C -> B an octave above the notes.)
        notes = self._scale_notes()
        if self._bottom_pitch is not None and notes:
            below = self._bottom_pitch - (self._bottom_pitch - self._root_note()) % 12
            target = below + 12 if self._bottom_pitch - below > 6 else below
            self._row_offset = next((i for i, n in enumerate(notes) if n >= target), 0)
        self._update_leds()

    # The key: Live's (shared by all melodic sequencers), or this sequencer's own.

    def _key_shared(self):
        return self._key_settings is None or self._key_settings.shared

    def _key(self):
        """(root, scale name, Scale mode on)."""
        song = self.song
        live_key = (getattr(song, 'root_note', 0), getattr(song, 'scale_name', ''), bool(getattr(song, 'scale_mode', False)))
        track = self._track
        if self._key_shared() or not liveobj_valid(track):
            return live_key
        if track not in self._own_keys:
            try:
                saved = json.loads(track.get_data(OWN_KEY_DATA, '') or 'null')
            except (AttributeError, RuntimeError, ValueError, TypeError):
                saved = None
            self._own_keys[track] = (int(saved['root']) % 12, saved['scale'], bool(saved['on'])) if saved else live_key
        return self._own_keys[track]

    def _set_own_key(self, root, scale_name, scale_on):
        track = self._track
        self._own_keys[track] = (root, scale_name, scale_on)
        try:
            track.set_data(OWN_KEY_DATA, json.dumps({'root': root, 'scale': scale_name, 'on': scale_on}))
        except (AttributeError, RuntimeError) as e:
            logger.info('Paunchpad key: could not save this sequencer\'s key (%s)', e)
        self._realign_rows()

    def _on_key_sharing_changed(self):
        self._realign_rows()

    def _root_note(self):
        return self._key()[0]

    def _scale_on(self):
        return self._key()[2]

    def _intervals(self):
        if not self._scale_on():
            return CHROMATIC
        return self._song_scale()

    def _scale_notes(self):
        root, intervals = self._root_note(), set(self._intervals())
        return [n for n in range(128) if (n - root) % 12 in intervals]

    def _default_offset(self, notes):
        root = self._root_note()
        start = next((n for n in range(DEFAULT_ROOT_OCTAVE_NOTE, 128) if (n - root) % 12 == 0), 0)
        return notes.index(start) if start in notes else 0

    def _row_pitches(self):
        """Pitches of the note rows, bottom row first."""
        notes = self._scale_notes()
        if self._row_offset is None:
            self._row_offset = self._default_offset(notes)
        self._row_offset = clamp(self._row_offset, 0, max(0, len(notes) - NOTE_ROWS))
        pitches = notes[self._row_offset:self._row_offset + NOTE_ROWS]
        if pitches:
            self._bottom_pitch = pitches[0]
        return pitches

    def _pitch_for_row(self, row):
        pitches = self._row_pitches()
        index = NOTE_ROWS - 1 - row
        return pitches[index] if index < len(pitches) else None

    # --- Timing -------------------------------------------------------------

    @property
    def step_length(self):
        return SYNC_RATES[self._resolution]

    def _loop_start(self):
        return self._clip.loop_start if liveobj_valid(self._clip) else 0.0

    def _num_steps(self):
        if not liveobj_valid(self._clip):
            return int(round(NEW_CLIP_LENGTH / self.step_length))
        return max(1, int(round((self._clip.loop_end - self._clip.loop_start) / self.step_length)))

    def _num_pages(self):
        return (self._num_steps() + STEPS_PER_PAGE - 1) // STEPS_PER_PAGE

    def _step_time(self, step):
        return self._loop_start() + step * self.step_length

    def _cell_step(self, col):
        return self._page * STEPS_PER_PAGE + col

    def _current_playhead_step(self):
        clip = self._clip
        if not liveobj_valid(clip) or not clip.is_playing:
            return None
        step = int((clip.playing_position - clip.loop_start) / self.step_length + TIME_EPSILON)
        return step if 0 <= step < self._num_steps() else None

    def _update_playhead(self):
        step = self._current_playhead_step()
        if step != self._playhead_step:
            previous = self._playhead_step
            self._playhead_step = step
            # Follow the playhead, but never change page under a held pad.
            if step is not None and self._follow and not self._held_cells:
                self._page = step // STEPS_PER_PAGE
            self._update_leds()

    # --- Notes ----------------------------------------------------------

    def _refresh_notes(self):
        notes = []
        clip = self._clip
        if liveobj_valid(clip):
            span = self._num_steps() * self.step_length
            for note in clip.get_notes_extended(0, 128, self._loop_start(), span):
                start = int((note.start_time - self._loop_start()) / self.step_length + TIME_EPSILON)
                length = max(1, int(round(note.duration / self.step_length)))
                notes.append((start, length, note))
        self._notes = notes
        self._page = clamp(self._page, 0, self._num_pages() - 1)
        self._playhead_step = self._current_playhead_step()
        self._update_leds()

    def _note_at(self, step, pitch):
        """(start step, length, note) of the note covering a cell, if any."""
        for start, length, note in self._notes:
            if note.pitch == pitch and start <= step < start + length:
                return start, length, note
        return None

    def _ensure_clip(self):
        if liveobj_valid(self._clip):
            return True
        slot = self._slot
        if not liveobj_valid(slot) or slot.has_clip:
            return False
        slot.create_clip(NEW_CLIP_LENGTH)
        self._update_clip()
        if self.song.is_playing and liveobj_valid(self._clip):
            slot.fire()
        return liveobj_valid(self._clip)

    def _add_note(self, step, pitch):
        if not self._ensure_clip():
            return
        self._clip.add_new_notes((Live.Clip.MidiNoteSpecification(
            pitch=pitch, start_time=self._step_time(step), duration=self.step_length,
            velocity=DEFAULT_VELOCITY, mute=False),))
        self._log_action('step %d added: %s', step + 1, note_name(pitch))
        self._refresh_notes()

    def _log_action(self, text, *args):
        """What was just played, in Live's log (used to caption videos afterwards)."""
        track = self._slot.canonical_parent if liveobj_valid(self._slot) else None
        logger.info('Paunchpad action: "%s": ' + text, getattr(track, 'name', '?'), *args)

    def _remove_note(self, note):
        if liveobj_valid(self._clip):
            self._clip.remove_notes_by_id([note.note_id])
            self._log_action('note removed: %s', note_name(note.pitch))
            self._refresh_notes()

    def _set_length(self, step, pitch, length):
        clip = self._clip
        if not liveobj_valid(clip):
            return
        notes = clip.get_notes_extended(pitch, 1, self._step_time(step), self.step_length - TIME_EPSILON)
        for note in notes:
            note.duration = length * self.step_length
        clip.apply_note_modifications(notes)
        self._log_action('step %d: %s lasts %d steps', step + 1, note_name(pitch), length)
        self._refresh_notes()

    # --- Pads -------------------------------------------------------------

    @matrix.pressed
    def matrix(self, button):
        row, col = button.coordinate
        if self._view == PATTERNS:
            if row == 0:
                self._on_pattern_pressed(col)
        elif self._view == PATTERN_SETTINGS:
            if row in SETTINGS_STEP_ROWS:
                self._set_loop_end(self._settings_step(row, col))
            elif row == SYNC_RATE_ROW:
                self._set_sync_rate(col)
            elif row == BLACK_KEY_ROW and col == KEY_SHARING_COL and self._key_settings is not None:
                self._toggle_key_sharing()
            elif row in (BLACK_KEY_ROW, WHITE_KEY_ROW):
                self._on_root_key_pressed(row, col)
            elif row == SCALE_ROW:
                self._on_scale_pressed(self._scale_index(col))
        elif row == LOOP_ROW:
            self._on_loop_pad_pressed(col, button.velocity)
        elif self._view in NOTE_VIEWS:
            self._on_level_pressed(row, col)
        else:
            # Remember which cell this pad pressed: the page or rows may change before release.
            cell = (self._cell_step(col), self._pitch_for_row(row))
            self._pressed_cells[(row, col)] = cell
            self._on_cell_pressed(*cell)
        self._update_leds()

    @matrix.released
    def matrix(self, button):
        row, col = button.coordinate
        if self._view not in (STEPS,) + NOTE_VIEWS:
            return
        if row == LOOP_ROW:
            if col in self._held_loop_pads:
                self._held_loop_pads.remove(col)
        else:
            cell = self._pressed_cells.pop((row, col), None)
            if cell is not None:
                self._on_cell_released(*cell)
        self._update_leds()

    def _on_cell_pressed(self, step, pitch):
        if pitch is None or step >= self._num_steps() and liveobj_valid(self._clip):
            return
        existing = self._note_at(step, pitch)
        if self.clear_button.is_pressed:
            if existing:
                self._remove_note(existing[2])
            return
        now = self._clock()
        pressed = set(self._pressed_cells.values())
        held = [cell for cell in self._held_cells if cell[1] == pitch and cell in pressed
                and now - self._held_since.get(cell, now) >= LONG_NOTE_HOLD]
        if held and step > held[0][0]:
            # Hold a note and press a later pad in its row: the note lasts until there.
            start = self._note_at(held[0][0], pitch)
            if start:
                self._set_length(start[0], pitch, step - start[0] + 1)
                self._edited_cells.add(held[0])
                return
        if (step, pitch) in self._held_cells:
            return
        self._held_cells.append((step, pitch))
        self._held_since[(step, pitch)] = now
        if existing:
            self._pending_removal.add((step, pitch))
        else:
            self._add_note(step, pitch)
            self._edited_cells.add((step, pitch))

    def _on_cell_released(self, step, pitch):
        cell = (step, pitch)
        self._held_since.pop(cell, None)
        if cell in self._held_cells:
            self._held_cells.remove(cell)
            if cell in self._pending_removal and cell not in self._edited_cells:
                existing = self._note_at(step, pitch)
                if existing:
                    self._remove_note(existing[2])
        self._pending_removal.discard(cell)
        self._edited_cells.discard(cell)

    # --- Loop row -------------------------------------------------------------
    # The loop row shows the whole clip, one pad per page: pages inside the loop
    # as before, pages outside it (between the clip's start and end markers) in
    # the track colour, dimmed, so any page can be looped. A "row page" counts
    # pages from the first page of the clip, laid out so the loop start falls on
    # a page boundary; view pages (self._page) count from the loop start.

    def _page_length(self):
        return STEPS_PER_PAGE * self.step_length

    def _pages_before_loop(self):
        clip = self._clip
        if not liveobj_valid(clip):
            return 0
        first = min(clip.start_marker, clip.loop_start)
        return max(0, int((clip.loop_start - first) / self._page_length() + TIME_EPSILON))

    def _clip_pages(self):
        """Pages from the first page of the clip to its end (loop pages included)."""
        clip = self._clip
        before = self._pages_before_loop()
        if not liveobj_valid(clip):
            return before + self._num_pages()
        origin = clip.loop_start - before * self._page_length()
        end = max(clip.end_marker, clip.loop_end)
        return max(before + self._num_pages(), int(math.ceil((end - origin) / self._page_length() - TIME_EPSILON)))

    def _row_page(self, col):
        before = self._pages_before_loop()
        return (before + self._page) // WIDTH * WIDTH + col

    def _on_loop_pad_pressed(self, col, velocity=127):
        row_page = self._row_page(col)
        page = row_page - self._pages_before_loop()     # view page (from the loop start)
        in_loop = 0 <= page < self._num_pages()
        # Hold an arrow + a page pad: transpose the page (Up / Down: an octave; with
        # Shift: one scale note), without moving the grid.
        steps = self._held_arrow_steps()
        if steps:
            if self._rows_before_arrow is not None:
                self._row_offset, self._rows_before_arrow = self._rows_before_arrow, None
            if liveobj_valid(self._clip) and row_page < self._clip_pages():
                self._transpose_page(page, steps)
            self._update_leds()
            return
        # Hold Velocity / Probability / Mutation + a page pad: new velocities / chances /
        # velocity ranges for its notes (the view doesn't change).
        for view in NOTE_VIEWS:
            if self.view_buttons[view].is_pressed:
                self._view_button_used = True
                if view in VALUE_VIEWS and liveobj_valid(self._clip) and row_page < self._clip_pages():
                    self._page_gesture(view, page, velocity)
                return
        # Clear / Duplicate + loop pad work on whole pages, on any page of the clip
        # (inside or outside the loop), without changing the view.
        if self.clear_button.is_pressed or self.duplicate_button.is_pressed:
            if liveobj_valid(self._clip) and row_page < self._clip_pages():
                if self.clear_button.is_pressed:
                    self._clear_page(page)
                elif self._duplicate_page_source is None:
                    self._duplicate_page_source = page
                    self._show_message('Paunchpad: copy page %d - now tap the page(s) to paste to' % (row_page + 1))
                elif page != self._duplicate_page_source:
                    self._copy_page(self._duplicate_page_source, page)
            return
        if self.shift_button.is_pressed:
            # Shift + loop pad: a new page (any page of the clip): a bass line or a
            # melody, or random notes (Config.py).
            if row_page < self._clip_pages() or not liveobj_valid(self._clip):
                if self.generator in SMART_STYLES:
                    self._generate_page(page, velocity)
                else:
                    self._randomize_page(page, velocity)
            return
        now = self._clock()
        last_tap, self._last_loop_tap = self._last_loop_tap, None
        if self._held_loop_pads:
            # Hold one page and press another: loop that range, like Push.
            first = self._row_page(self._held_loop_pads[0])
            self._set_loop_row_pages(min(first, row_page), max(first, row_page))
        elif last_tap is not None and last_tap[0] == row_page and now - last_tap[1] <= DOUBLE_TAP_TIME:
            # Double tap, on any page of the clip: undo the first tap's pin/unpin,
            # and loop only that page.
            self._follow = last_tap[2]
            self._set_loop_row_pages(row_page, row_page)
            self._show_message('Paunchpad: loop page %d only' % (row_page + 1))
        elif liveobj_valid(self._clip) and not in_loop:
            # A page outside the loop: double-tap it to loop it.
            if row_page < self._clip_pages():
                self._last_loop_tap = (row_page, now, self._follow)
        elif in_loop or not liveobj_valid(self._clip):
            self._last_loop_tap = (row_page, now, self._follow)
            if page == self._page and not self._follow:
                # Tap the pinned page again: follow the playhead again.
                self._follow = True
                if self._playhead_step is not None:
                    self._page = self._playhead_step // STEPS_PER_PAGE
            else:
                self._show_page(page)
        self._held_loop_pads.append(col)

    def _set_loop_row_pages(self, first, last):
        """Loop row pages `first` to `last` (counted from the first page of the clip)."""
        if not liveobj_valid(self._clip):
            return
        page_length = self._page_length()
        origin = self._clip.loop_start - self._pages_before_loop() * page_length
        self._set_loop_range(origin + first * page_length, origin + (last + 1) * page_length)

    def _set_loop_range(self, new_start, new_end):
        """Loop new_start..new_end. While the clip plays, the new loop starts at the
        end of the page that's playing (not after the whole old loop)."""
        clip = self._clip
        self._cancel_pending_loop()
        position = clip.playing_position if clip.is_playing else None
        if position is not None and not (new_start - TIME_EPSILON <= position < new_end):
            page_length = self._page_length()
            page_start = clip.loop_start + int((position - clip.loop_start) / page_length + TIME_EPSILON) * page_length
            page_end = min(page_start + page_length, clip.loop_end)
            if new_start < page_end - TIME_EPSILON:
                # The new loop is behind the playhead: loop from its start to the end
                # of this page, so Live wraps there on time; the real end is set once
                # it has wrapped.
                self._set_clip_loop(new_start, page_end)
                self._pending_loop_end = (clip, new_end)
                self._last_position = position
                self._page = 0
                self._refresh_notes()
                return
            if new_start > page_end + TIME_EPSILON:
                # Ahead, with pages in between: jump there when this page ends.
                self._pending_jump = (clip, page_end, new_start - page_end)
                self._jump_timer.start()
            # (Starting right after this page: Live plays into it on its own.)
        self._set_clip_loop(new_start, new_end)
        self._page = 0
        self._refresh_notes()

    def _check_loop_wrap(self):
        pending = self._pending_loop_end
        clip = self._clip
        if pending is None or pending[0] != clip or not liveobj_valid(clip):
            return
        position = clip.playing_position
        if self._last_position is not None and position < self._last_position - TIME_EPSILON:
            self._loop_end_task.restart()  # Live doesn't allow changes from a notification
        self._last_position = position

    def _apply_pending_loop_end(self):
        pending, self._pending_loop_end = self._pending_loop_end, None
        if pending is not None and liveobj_valid(pending[0]):
            clip, new_end = pending
            self._set_clip_loop(clip.loop_start, new_end, clip)
            self._refresh_notes()

    def _on_jump_timer(self):
        pending = self._pending_jump
        if pending is None or not liveobj_valid(pending[0]) or not pending[0].is_playing:
            self._cancel_pending_loop()
            return
        clip, page_end, jump = pending
        lookahead = LOOP_JUMP_LOOKAHEAD * self.song.tempo / 60.0
        if clip.playing_position >= page_end - lookahead:
            self._cancel_pending_loop()
            clip.move_playing_pos(jump)

    def _cancel_pending_loop(self):
        self._pending_loop_end = None
        self._pending_jump = None
        self._loop_end_task.kill()
        self._jump_timer.stop()

    def _set_clip_loop(self, new_start, new_end, clip=None):
        clip = clip or self._clip
        if new_start >= clip.loop_end:
            clip.loop_end = new_end
            clip.loop_start = new_start
        else:
            clip.loop_start = new_start
            clip.loop_end = new_end
        if clip.end_marker < new_end:
            clip.end_marker = new_end

    # --- Patterns and Pattern Settings (LPP MK3 logic) ----------------------

    def _pattern_slots(self):
        return list(self._track.clip_slots)[:NUM_PATTERNS] if liveobj_valid(self._track) else []

    def _on_pattern_pressed(self, index):
        slots = self._pattern_slots()
        if index >= len(slots):
            return
        slot = slots[index]
        if self.clear_button.is_pressed:
            if slot.has_clip:
                slot.delete_clip()
            return
        if self.duplicate_button.is_pressed:
            if self._duplicate_source is None:
                if slot.has_clip:
                    self._duplicate_source = index
            elif self._duplicate_source != index:
                slots[self._duplicate_source].duplicate_clip_to(slot)
            return
        # Select the pattern (it becomes Live's highlighted slot) and launch it; Shift: select only.
        self._locked_slot = slot
        self._restoring = True
        try:
            self.song.view.highlighted_clip_slot = slot
        finally:
            self._restoring = False
        self._last_highlighted = slot
        self._update_target()
        if slot.has_clip and not self.shift_button.is_pressed:
            slot.fire()

    @duplicate_button.released
    def duplicate_button(self, _):
        self._duplicate_source = None
        self._duplicate_page_source = None

    def _page_time_range(self, page):
        length = STEPS_PER_PAGE * self.step_length
        return self._loop_start() + page * length, length

    def _randomize_page(self, page, velocity):
        """Replace the page's notes with random ones from the pitches shown on the
        grid (Live's scale), one per step at most; velocity sets how many steps."""
        pitches = [p for p in self._row_pitches() if 0 <= p < 128]
        if not pitches or not self._ensure_clip():
            return
        count = random_note_count(velocity)
        clip = self._clip
        start, length = self._page_time_range(page)
        clip.remove_notes_extended(0, 128, start, length)
        notes = [Live.Clip.MidiNoteSpecification(
            pitch=self._random.choice(pitches), start_time=start + step * self.step_length,
            duration=self.step_length, velocity=DEFAULT_VELOCITY, mute=False)
            for step in sorted(self._random.sample(range(STEPS_PER_PAGE), count))]
        clip.add_new_notes(tuple(notes))
        if clip.end_marker < start + length:
            clip.end_marker = start + length
        logger.info('Paunchpad randomise: page %d (beats %.2f-%.2f of the clip, loop %.2f-%.2f), %d notes, hit %d',
                    page + 1, start, start + length, clip.loop_start, clip.loop_end, count, velocity)
        self._show_message('Paunchpad: page %d randomised, %d of %d steps (velocity %d)'
                           % (self._pages_before_loop() + page + 1, count, STEPS_PER_PAGE, velocity))
        self._refresh_notes()

    def _steps_per_bar(self):
        bar = 4.0 * self.song.signature_numerator / self.song.signature_denominator
        return max(1, int(round(bar / self.step_length)))

    def _write_generated(self, clip, start, n_steps, first_step, velocity, style=None, pitches=None, root=None,
                         step_length=None):
        """Replace `n_steps` steps of `clip` from `start` (beats) with a generated
        bass line or melody on the rows shown (or on `pitches`, in `style`, for a
        clip on a track without a sequencer). Returns its description."""
        style = style or self.generator
        pitches = pitches if pitches is not None else self._generator_pitches()
        if not pitches:
            return None
        root = self._root_note() if root is None else root
        step_length = step_length or self.step_length
        bar = 4.0 * self.song.signature_numerator / self.song.signature_denominator
        notes, what = Generator.generate_melodic(
            style, pitches, root, n_steps, hit_strength(velocity), self.creativity, self._random,
            first_step=first_step, steps_per_bar=max(1, int(round(bar / step_length))))
        length = n_steps * step_length
        clip.remove_notes_extended(0, 128, start, length)
        clip.add_new_notes(tuple(Live.Clip.MidiNoteSpecification(
            pitch=n.pitch, start_time=start + n.step * step_length, duration=n.length * step_length,
            velocity=n.velocity, mute=False, probability=n.probability, velocity_deviation=n.deviation)
            for n in notes))
        if clip.end_marker < start + length:
            clip.end_marker = start + length
        logger.info('Paunchpad generator: %s, %d notes, beats %.2f-%.2f of the clip (loop %.2f-%.2f), hit %d, creativity %.2f',
                    what, len(notes), start, start + length, clip.loop_start, clip.loop_end, velocity, self.creativity)
        return '%s, %s, root %s' % (what, Generator.describe(notes, [p for p in pitches if (p - root) % 12 == 0]),
                                    NOTE_NAMES[root % 12])

    def _generator_pitches(self):
        """The notes a bass line or melody uses: the rows shown, always in key. With
        Scale mode off the rows are chromatic, so take seven notes of the key's
        scale (minor if it has none) from the bottom row up instead."""
        rows = [p for p in self._row_pitches() if 0 <= p < 128]
        if rows and self.generator == 'bass' and rows[0] >= BASS_HIGHEST_START:
            # A bass in the bass register, whatever octave the grid was showing.
            notes, root = self._scale_notes(), self._root_note()
            low = next((n for n in notes if n >= BASS_ROOT_FROM and (n - root) % 12 == 0), None)
            if low is not None:
                self._row_offset = notes.index(low)
                rows = [p for p in self._row_pitches() if 0 <= p < 128]
        if not rows or self._scale_on():
            return rows
        root = self._root_note()
        intervals = set(self._song_scale() or ()) or set((0, 2, 3, 5, 7, 8, 10))
        notes = [p for p in range(rows[0], 128) if (p - root) % 12 in intervals]
        return notes[:NOTE_ROWS]

    def _generate_page(self, page, velocity):
        """Shift + loop pad with a 'bass' or 'melody' generator: replace the page's
        notes with a generated phrase; velocity sets how many notes and how loud."""
        if not self._ensure_clip():
            return
        start, _ = self._page_time_range(page)
        what = self._write_generated(self._clip, start, STEPS_PER_PAGE, page * STEPS_PER_PAGE, velocity)
        if what:
            self._show_message('Paunchpad: page %d: %s (hit %d)' % (self._pages_before_loop() + page + 1, what, velocity))
        self._refresh_notes()

    def generate_clip(self, slot, velocity, request=None):
        """Shift + clip pad in session mode: a new bass line or melody over the
        clip's whole loop (an empty slot gets a two-bar clip). `request`: the
        clip's length from how the pad was pressed (see Generator.clip_length).
        True if done."""
        if self.generator not in SMART_STYLES or not liveobj_valid(slot):
            return False
        if not self._prepare_generated_clip(slot, request):
            return False
        clip = slot.clip
        if not liveobj_valid(clip) or not clip.is_midi_clip:
            return False
        n_steps = max(1, int(round((clip.loop_end - clip.loop_start) / self.step_length)))
        what = self._write_generated(clip, clip.loop_start, n_steps, 0, velocity)
        if what:
            self._show_message('Paunchpad: new clip on "%s": %s (hit %d)' % (slot.canonical_parent.name, what, velocity))
        if clip == self._clip:
            self._refresh_notes()
        return bool(what)

    def _prepare_generated_clip(self, slot, request):
        """Create the slot's clip, or give it the length asked for. False if the
        slot holds an audio clip."""
        if slot.has_clip and (not liveobj_valid(slot.clip) or not slot.clip.is_midi_clip):
            return False
        song = self.song
        length = Generator.clip_length(request, 'melodic', slot.has_clip, self._random,
                                       4.0 * song.signature_numerator / song.signature_denominator)
        if not slot.has_clip:
            slot.create_clip(length or GENERATED_CLIP_LENGTH)
        elif length:
            resize_generated_clip(slot.clip, length, 'generated clip, %g beats' % length)
        return True

    def generate_clip_elsewhere(self, slot, velocity, style, request=None):
        """Shift + clip pad on a MIDI track with no sequencer: a bass line ('bass',
        from the root at C1 up) or a melody ('melody' / 'wild', from C3 up) in
        Live's key, over the clip's loop (an empty slot gets a two-bar clip)."""
        if style not in SMART_STYLES or not liveobj_valid(slot):
            return False
        song = self.song
        root = getattr(song, 'root_note', 0) % 12
        intervals = set(song_scale(song) or ()) or set((0, 2, 3, 5, 7, 8, 10))
        start = (BASS_ROOT_FROM if style == 'bass' else DEFAULT_ROOT_OCTAVE_NOTE) + root
        pitches = [p for p in range(start, 128) if (p - root) % 12 in intervals][:NOTE_ROWS]
        if not self._prepare_generated_clip(slot, request):
            return False
        clip = slot.clip
        if not liveobj_valid(clip) or not clip.is_midi_clip:
            return False
        step_length = SYNC_RATES[DEFAULT_SYNC_RATE]
        n_steps = max(1, int(round((clip.loop_end - clip.loop_start) / step_length)))
        what = self._write_generated(clip, clip.loop_start, n_steps, 0, velocity, style, pitches, root, step_length)
        if what:
            self._show_message('Paunchpad: new clip on "%s": %s (hit %d)' % (slot.canonical_parent.name, what, velocity))
        return bool(what)

    def _clear_page(self, page):
        start, length = self._page_time_range(page)
        self._clip.remove_notes_extended(0, 128, start, length)
        self._show_message('Paunchpad: page %d cleared' % (self._pages_before_loop() + page + 1))
        self._refresh_notes()

    def _copy_page(self, source, target):
        # The target page's notes are replaced by the source page's (all pitches).
        clip = self._clip
        source_start, length = self._page_time_range(source)
        target_start, _ = self._page_time_range(target)
        notes = clip.get_notes_extended(0, 128, source_start, length)
        clip.remove_notes_extended(0, 128, target_start, length)
        clip.add_new_notes(tuple(
            Live.Clip.MidiNoteSpecification(
                pitch=n.pitch, start_time=n.start_time - source_start + target_start, duration=n.duration,
                velocity=n.velocity, mute=n.mute, probability=n.probability,
                velocity_deviation=n.velocity_deviation)
            for n in notes))
        before = self._pages_before_loop()
        self._show_message('Paunchpad: page %d copied to page %d' % (before + source + 1, before + target + 1))
        self._refresh_notes()

    # Shift shows the second page of scales on the scale row.
    @shift_button.pressed
    def shift_button(self, _):
        self._update_leds()

    @shift_button.released
    def shift_button(self, _):
        self._update_leds()

    def _settings_window(self):
        """First step of the 32 shown in Pattern Settings: the window holding the page shown."""
        return self._page * STEPS_PER_PAGE // SETTINGS_STEPS * SETTINGS_STEPS

    def _settings_step(self, row, col):
        return self._settings_window() + row * WIDTH + col

    def _set_loop_end(self, step):
        clip = self._clip
        if liveobj_valid(clip):
            set_clip_loop_end(clip, self._step_time(step + 1), 'melodic end at step %d, rate %s'
                              % (step + 1, SYNC_RATE_NAMES[self._resolution]))

    def _set_sync_rate(self, index):
        # Like the LPP MK3: the pattern keeps its number of steps at the new rate.
        clip = self._clip
        num_steps = self._num_steps()
        self._resolution = index
        if liveobj_valid(clip):
            set_clip_loop_end(clip, clip.loop_start + num_steps * self.step_length,
                              'melodic rate %s, %d steps' % (SYNC_RATE_NAMES[index], num_steps))
        self._page = 0
        self._refresh_notes()

    # --- Buttons ----------------------------------------------------------

    @view_buttons.pressed
    def view_buttons(self, button):
        if button.index in NOTE_VIEWS:
            # Velocity / Probability / Mutation also work held, with a page pad or
            # Clear: then the view stays. A tap on its own opens the view (on release).
            self._view_button_used = False
            if self.clear_button.is_pressed:
                self._view_button_used = True
                self._reset_page_values(button.index)
            return
        if button.index in AVAILABLE_VIEWS:
            self._show_view(button.index)

    @view_buttons.released
    def view_buttons(self, button):
        if button.index in NOTE_VIEWS and not self._view_button_used:
            self._show_view(button.index)

    def _show_view(self, view):
        if view == PATTERN_SETTINGS:
            # The scale row opens on the page of the current scale.
            index = self._current_scale_index()
            self._scale_page = index // SCALES_PER_PAGE if index is not None else 0
        self._view = view
        self._held_cells, self._held_loop_pads, self._pressed_cells, self._held_since = [], [], {}, {}
        self._edited_cells, self._pending_removal = set(), set()
        self._update_leds()

    def _scroll_rows(self, delta):
        self._row_pitches()
        self._row_offset += delta
        pitches = self._row_pitches()  # clamps
        if pitches:
            self._show_message('Paunchpad: notes %s - %s' % (note_name(pitches[0]), note_name(pitches[-1])))
        self._update_leds()

    # --- Root note and scale (Pattern Settings rows 6-8) ---------------------

    def _root_for_key(self, row, col):
        keys = BLACK_KEYS if row == BLACK_KEY_ROW else WHITE_KEYS
        return keys.get(col)

    def _scale_index(self, col):
        # The page shown (Left / Right in Pattern Settings), Shift: the next one.
        return (self._scale_page + (1 if self.shift_button.is_pressed else 0)) * SCALES_PER_PAGE + col

    def _scale_pages(self):
        return (len(all_scales()) + SCALES_PER_PAGE - 1) // SCALES_PER_PAGE

    def _current_scale_index(self):
        intervals = self._song_scale()
        return next((i for i, (scale, _) in enumerate(all_scales()) if scale == intervals), None)

    def _scale_name(self, index):
        intervals, fallback = all_scales()[index]
        return self._scale_names.get(intervals, fallback)

    def _turn_scale_page(self, delta):
        page = clamp(self._scale_page + delta, 0, self._scale_pages() - 1)
        if page != self._scale_page:
            self._scale_page = page
            first = page * SCALES_PER_PAGE
            names = [name for _, name in all_scales()[first:first + SCALES_PER_PAGE]]
            self._show_message('Paunchpad: scales %d-%d of %d: %s' % (
                first + 1, first + len(names), len(all_scales()), ', '.join(names)))
        self._update_leds()

    def _on_root_key_pressed(self, row, col):
        root = self._root_for_key(row, col)
        if root is None:
            return
        old_root, scale = self._root_note(), self._song_scale()
        if self._key_shared():
            self.song.root_note = root
        else:
            self._set_own_key(root, *self._key()[1:])
        if root != old_root:
            self._key_changed(old_root, scale, root, scale)
        self._announce_scale()

    def _key_changed(self, old_root, old_scale, new_root, new_scale):
        # Shared key: the melodies of every non-drum track move; own key: this sequencer's clip.
        # What moved is shown with the new key (see _announce_scale), in one message.
        if self._key_shared():
            self._moved = self._on_key_changed(old_root, old_scale, new_root, new_scale)
        else:
            self._moved = self._on_key_changed(old_root, old_scale, new_root, new_scale, only=self)

    def _toggle_key_sharing(self):
        shared = self._key_settings.toggle()
        self._show_message('Paunchpad: ' + (
            'one key for all melodic sequencers (Live\'s): changing it moves all their playing clips' if shared else
            'each melodic sequencer has its own key: changing it here moves only this one\'s clip'))
        self._update_leds()

    def _on_scale_pressed(self, index):
        if index >= len(all_scales()):
            return
        song = self.song
        try:
            if not self._key_shared():
                root, name, scale_on = self._key()
                if index == self._current_scale_index():
                    self._set_own_key(root, name, not scale_on)
                else:
                    old_scale = self._song_scale()
                    self._set_own_key(root, self._scale_name(index), True)
                    new_scale = all_scales()[index][0]
                    if new_scale != old_scale:
                        self._key_changed(root, old_scale, root, new_scale)
            elif index == self._current_scale_index():
                # Tapping the selected scale again toggles Live's Scale mode (off = chromatic).
                song.scale_mode = not song.scale_mode
            else:
                old_scale = self._song_scale()
                song.scale_name = self._scale_name(index)
                song.scale_mode = True
                new_scale = all_scales()[index][0]
                if new_scale != old_scale:
                    self._key_changed(self._root_note(), old_scale, self._root_note(), new_scale)
        except Exception:
            self._show_message('Paunchpad: could not set scale "%s" in Live' % self._scale_name(index))
            return
        self._announce_scale()

    def _song_scale(self):
        """The key's scale (its intervals), even while Scale mode is off."""
        if self._key_shared():
            return song_scale(self.song)
        name = self._key()[1]
        return tuple(_scales_by_name().get(name) or ()) or song_scale(self.song)

    def _announce_scale(self):
        # Shown in Live's status bar, so you can see what you've set.
        root = NOTE_NAMES[self._root_note()]
        index = self._current_scale_index()
        name = self._scale_name(index) if index is not None else self._key()[1]
        moved, self._moved = getattr(self, '_moved', None), None
        extra = '  -  %s' % moved if moved else ''
        if self._scale_on():
            self._show_message('Paunchpad: root %s  -  scale %s%s' % (root, name, extra))
        else:
            self._show_message('Paunchpad: root %s  -  Scale mode off (chromatic)%s' % (root, extra))

    # Up/Down: an octave. Shift + Up/Down (combo elements): one note of the scale.
    # While a note is held, they move that note (and the grid, so it stays under the finger).
    @up_button.pressed
    def up_button(self, _):
        self._arrow(len(self._intervals()))

    @down_button.pressed
    def down_button(self, _):
        self._arrow(-len(self._intervals()))

    @octave_up_button.pressed
    def octave_up_button(self, _):
        self._arrow(1)

    @octave_down_button.pressed
    def octave_down_button(self, _):
        self._arrow(-1)

    def _arrow(self, rows):
        # Remember the rows, in case this arrow is held with a page pad (transpose
        # that page): the rows then go back where they were.
        self._rows_before_arrow = self._row_offset
        if self._view == STEPS and self._held_notes_to_move():
            self._move_held_notes(rows)
        else:
            self._scroll_rows(rows)

    def _held_notes_to_move(self):
        return [(cell, self._note_at(*cell)) for cell in self._held_cells if self._note_at(*cell)]

    def _moved_pitch(self, pitch, rows):
        if abs(rows) == len(self._intervals()):
            return pitch + (12 if rows > 0 else -12)  # an octave, even for notes outside the scale
        notes = self._scale_notes()
        index = next((i for i, n in enumerate(notes) if n >= pitch), len(notes) - 1)
        index = clamp(index + rows, 0, len(notes) - 1)
        return notes[index]

    def _move_held_notes(self, rows):
        clip = self._clip
        moves = []
        for cell, (start, length, note) in self._held_notes_to_move():
            new_pitch = self._moved_pitch(note.pitch, rows)
            if not 0 <= new_pitch < 128 or new_pitch == note.pitch:
                continue
            moves.append((cell, note, new_pitch))
        if not moves or not liveobj_valid(clip):
            return
        for cell, note, new_pitch in moves:
            clip.remove_notes_by_id([note.note_id])
            clip.add_new_notes((Live.Clip.MidiNoteSpecification(
                pitch=new_pitch, start_time=note.start_time, duration=note.duration, velocity=note.velocity,
                mute=note.mute, probability=note.probability, velocity_deviation=note.velocity_deviation),))
            new_cell = (cell[0], new_pitch)
            index = self._held_cells.index(cell)
            self._held_cells[index] = new_cell
            self._held_since[new_cell] = self._held_since.pop(cell, self._clock())
            for pad, pressed in list(self._pressed_cells.items()):
                if pressed == cell:
                    self._pressed_cells[pad] = new_cell
            # Moving counts as an edit: releasing the pad must not delete the note.
            self._pending_removal.discard(cell)
            self._edited_cells.discard(cell)
            self._edited_cells.add(new_cell)
        self._show_message('Paunchpad: note %s -> %s' % (note_name(moves[0][1].pitch), note_name(moves[0][2])))
        # Scroll the grid with the note so it stays under the finger.
        self._row_pitches()
        self._row_offset += rows
        self._row_pitches()
        self._refresh_notes()

    @left_button.pressed
    def left_button(self, _):
        if self._view == PATTERN_SETTINGS:
            self._turn_scale_page(-1)          # the scale row: the previous 8 scales
            return
        self._show_page(max(0, self._page - 1))
        self._update_leds()

    @right_button.pressed
    def right_button(self, _):
        if self._view == PATTERN_SETTINGS:
            self._turn_scale_page(1)           # the scale row: the next 8 scales
            return
        self._show_page(min(self._num_pages() - 1, self._page + 1))
        self._update_leds()

    def _show_page(self, page):
        # Choosing a page by hand pins the view there, until the pinned page is tapped again.
        self._page = page
        self._follow = False

    @play_button.pressed
    def play_button(self, _):
        if self.song.is_playing:
            self.song.stop_playing()
        elif liveobj_valid(self._slot) and self._slot.has_clip:
            self._slot.fire()
        else:
            self.song.start_playing()

    # --- LEDs -------------------------------------------------------------

    def set_matrix(self, matrix):
        self.matrix.set_control_element(matrix)
        self._pad_colors = {}
        self._update_leds()

    def update(self):
        super(MelodicSequencerComponent, self).update()
        self._pad_colors = {}
        self._update_target()

    def on_enabled_changed(self):
        super(MelodicSequencerComponent, self).on_enabled_changed()
        release_modifiers(self.shift_button, self.clear_button, self.duplicate_button)
        self._held_cells, self._held_loop_pads, self._pressed_cells, self._held_since = [], [], {}, {}
        self._edited_cells, self._pending_removal = set(), set()
        if self.is_enabled():
            self._show_locked_track()
        else:
            # Leaving mid-change: finish it now (the real loop end, no jump).
            self._apply_pending_loop_end()
            self._cancel_pending_loop()

    def disconnect(self):
        self._jump_timer.stop()
        super(MelodicSequencerComponent, self).disconnect()

    def _track_color(self):
        return get_midi_color_value_for_track(self._track) if liveobj_valid(self._track) else DIM

    def _update_leds(self):
        if not self.is_enabled():
            return
        track_color = self._track_color()
        root = self._root_note()
        self._steps_beyond_loop = self._note_steps_beyond_loop() if self._view == PATTERN_SETTINGS else set()
        for button in self.matrix:
            row, col = button.coordinate
            color = self._pad_color(row, col, track_color, root)
            if self._pad_colors.get((row, col)) != color:
                self._pad_colors[(row, col)] = color
                button.color = color
        for button in self.view_buttons:
            if button.index == self._view:
                button.color = WHITE
            else:
                button.color = DIM if button.index in AVAILABLE_VIEWS else BLACK
        notes = self._scale_notes()
        self.up_button.enabled = self._row_offset is not None and self._row_offset < len(notes) - NOTE_ROWS
        self.down_button.enabled = bool(self._row_offset)
        # Up / Down light white when the loop has notes above / below the rows shown.
        _, above, below, _ = self._note_rows_summary() if self._view == STEPS else (0, 0, 0, 0)
        self.up_button.color = HIDDEN_NOTES if above else 'Session.Navigation'
        self.down_button.color = HIDDEN_NOTES if below else 'Session.Navigation'
        if self._view == PATTERN_SETTINGS:
            self.left_button.enabled = self._scale_page > 0
            self.right_button.enabled = self._scale_page < self._scale_pages() - 1
        else:
            self.left_button.enabled = self._page > 0
            self.right_button.enabled = self._page < self._num_pages() - 1
        self.play_button.color = 'Transport.PlayOn' if self.song.is_playing else 'Transport.PlayOff'

    def _pad_color(self, row, col, track_color, root):
        if self._view == PATTERNS:
            return self._pattern_color(col) if row == 0 else BLACK
        if self._view == PATTERN_SETTINGS:
            if row in SETTINGS_STEP_ROWS:
                return self._settings_step_color(self._settings_step(row, col), track_color)
            if self._track is None:
                return BLACK
            if row == SYNC_RATE_ROW:
                return WHITE if col == self._resolution else RATE_COLOR
            if row == BLACK_KEY_ROW and col == KEY_SHARING_COL and self._key_settings is not None:
                return KEY_SHARED_COLOR if self._key_shared() else KEY_OWN_COLOR
            if row in (BLACK_KEY_ROW, WHITE_KEY_ROW):
                root = self._root_for_key(row, col)
                if root is None:
                    return BLACK
                return ROOT_SELECTED if root == self._root_note() else ROOT_KEY
            if row == SCALE_ROW:
                index = self._scale_index(col)
                if index >= len(all_scales()):
                    return BLACK
                if index == self._current_scale_index():
                    return SCALE_SELECTED if self._scale_on() else SCALE_SELECTED_OFF
                return SCALE_COLOR
            return BLACK
        if row == LOOP_ROW:
            return self._loop_pad_color(col)
        if self._view in NOTE_VIEWS:
            return self._level_color(row, col, track_color)
        return self._cell_color(row, col, track_color, root)

    def _pattern_color(self, index):
        slots = self._pattern_slots()
        if index >= len(slots):
            return BLACK
        slot = slots[index]
        selected = slot == self._slot
        if not slot.has_clip:
            return pulse(DIM) if selected else BLACK
        clip = slot.clip
        if clip.is_triggered and not clip.is_playing:
            return Rgb.GREEN_BLINK
        color = color_for_live_color(clip.color)
        if selected:
            return pulse(color)
        return Rgb.GREEN if clip.is_playing else color

    def _settings_step_color(self, step, track_color):
        if self._track is None:
            return BLACK
        if step < self._num_steps():
            # The loop's steps in the track colour, so the length reads at a glance.
            return PLAYHEAD_NOTE if step == self._playhead_step else track_color
        return OUT_OF_RANGE_NOTES if step in self._steps_beyond_loop else BLACK

    def _note_steps_beyond_loop(self):
        """Steps (in the Pattern Settings window) holding notes past the loop end."""
        clip = self._clip
        if not liveobj_valid(clip):
            return set()
        window_end = self._step_time(self._settings_window() + SETTINGS_STEPS)
        if window_end <= clip.loop_end:
            return set()
        notes = clip.get_notes_extended(0, 128, clip.loop_end, window_end - clip.loop_end)
        return set(int((n.start_time - self._loop_start()) / self.step_length + TIME_EPSILON) for n in notes)

    def _cell_color(self, row, col, track_color, root):
        if self._track is None:
            return BLACK
        pitch = self._pitch_for_row(row)
        step = self._cell_step(col)
        if pitch is None or (liveobj_valid(self._clip) and step >= self._num_steps()):
            return BLACK
        note = self._note_at(step, pitch)
        if step == self._playhead_step:
            return PLAYHEAD_NOTE if note else PLAYHEAD_COLUMN
        note_color, root_color = self._note_and_root_colors(track_color)
        on_root = (pitch - root) % 12 == 0
        if note:
            # A note on a root row: white (ROOT_NOTE_COLOR), so it stands out from
            # the dim root cells. A note that may not play (probability below 100%) pulses.
            if on_root:
                note_color = self._root_note_color(note_color)
            return self._pulsing(note_color) if note[2].probability < 1.0 - 1e-6 else note_color
        return root_color if on_root else BLACK

    @staticmethod
    def _root_note_color(note_color):
        """A note on a root row: ROOT_NOTE_COLOR (white). Notes already that
        colour or grey (white and grey tracks): ROOT_NOTE_COLOR_ON_WHITE (aqua)."""
        if note_color in (ROOT_NOTE_COLOR, WHITE, DIM) or whitened(note_color) == note_color:
            return ROOT_NOTE_COLOR_ON_WHITE
        return ROOT_NOTE_COLOR

    def _pulsing(self, color):
        # One object per colour: a new one each time would resend (and restart) the pulse.
        if color not in self._pulse_colors:
            self._pulse_colors[color] = pulse(color)
        return self._pulse_colors[color]

    # --- Velocity / Probability / Mutation views -----------------------------

    def _note_level(self, note, view=None):
        """1 ... NOTE_LEVELS: a note's value in a note view."""
        view = self._view if view is None else view
        if view == VELOCITY:
            level = note.velocity * NOTE_LEVELS / 127.0
        elif view == PROBABILITY:
            level = note.probability * NOTE_LEVELS
        else:
            level = 1 + -note.velocity_deviation * (NOTE_LEVELS - 1) / MAX_MUTATION
        return int(clamp(round(level), 1, NOTE_LEVELS))

    @staticmethod
    def _level_changes(view, level):
        if view == VELOCITY:
            return {'velocity': float(round(level * 127.0 / NOTE_LEVELS))}
        if view == PROBABILITY:
            return {'probability': level / float(NOTE_LEVELS)}
        return {'velocity_deviation': -float(round((level - 1) * MAX_MUTATION / (NOTE_LEVELS - 1)))}

    @staticmethod
    def _describe_value(view, note):
        if view == VELOCITY:
            return 'velocity %d' % note.velocity
        if view == PROBABILITY:
            return 'chance %d%%' % round(note.probability * 100)
        return 'velocity range %d' % round(-note.velocity_deviation) if note.velocity_deviation else 'no velocity range'

    def _step_notes(self, step):
        clip = self._clip
        if not liveobj_valid(clip) or step >= self._num_steps():
            return []
        # Live's own note vector: apply_note_modifications accepts nothing else (not a list).
        return clip.get_notes_extended(0, 128, self._step_time(step), self.step_length - TIME_EPSILON)

    def _on_level_pressed(self, row, col):
        step = self._cell_step(col)
        notes = self._step_notes(step)
        if not notes:
            return
        if self._view == MICRO_STEPS:
            if NOTE_LEVELS - row <= MICRO_POSITIONS:
                self._move_to_micro_position(step, notes, NOTE_LEVELS - row)
            return
        level = NOTE_LEVELS - row
        for note in notes:
            for name, value in self._level_changes(self._view, level).items():
                setattr(note, name, value)
        self._clip.apply_note_modifications(notes)
        self._log_action('step %d: %s', step + 1, self._describe_value(self._view, notes[0]))
        self._show_message('Paunchpad: step %d: %s%s' % (step + 1, self._describe_value(self._view, notes[0]),
                                                         '' if len(notes) == 1 else ' (%d notes)' % len(notes)))
        self._refresh_notes()

    def _micro_position(self, step, note):
        """1 (on the grid) ... MICRO_POSITIONS: where a note sits inside its step."""
        offset = note.start_time - self._step_time(step)
        return int(clamp(round(offset * MICRO_POSITIONS / self.step_length) + 1, 1, MICRO_POSITIONS))

    def _move_to_micro_position(self, step, notes, position):
        start = self._step_time(step) + (position - 1) * self.step_length / MICRO_POSITIONS
        moved = [n for n in notes if abs(n.start_time - start) >= TIME_EPSILON]
        self._move_notes(moved, lambda note: start)
        self._show_message('Paunchpad: step %d: micro position %d of %d%s' % (
            step + 1, position, MICRO_POSITIONS, '' if len(notes) == 1 else ' (%d notes)' % len(notes)))

    def _move_notes(self, notes, new_start):
        clip = self._clip
        if not notes or not liveobj_valid(clip):
            return
        clip.remove_notes_by_id([n.note_id for n in notes])
        clip.add_new_notes(tuple(Live.Clip.MidiNoteSpecification(
            pitch=n.pitch, start_time=new_start(n), duration=n.duration, velocity=n.velocity, mute=n.mute,
            probability=n.probability, velocity_deviation=n.velocity_deviation) for n in notes))
        self._refresh_notes()

    def _level_color(self, row, col, track_color):
        if self._track is None:
            return BLACK
        step = self._cell_step(col)
        if self._view == MICRO_STEPS:
            level = NOTE_LEVELS - row
            notes = [note for start, _, note in self._notes if start == step]
            if not notes or level > MICRO_POSITIONS:
                return BLACK
            return MICRO_POSITION_COLOR if level == self._micro_position(step, notes[0]) else MICRO_AVAILABLE_COLOR
        levels = [self._note_level(note) for start, _, note in self._notes if start == step]
        if not levels or NOTE_LEVELS - row > max(levels):
            return BLACK
        if step == self._playhead_step:
            return PLAYHEAD_NOTE
        return {VELOCITY: track_color, PROBABILITY: PROBABILITY_COLOR}.get(self._view, MUTATION_COLOR)

    def _page_notes(self, page):
        start, length = self._page_time_range(page)
        return self._clip.get_notes_extended(0, 128, start, length) if liveobj_valid(self._clip) else []

    def _page_gesture(self, view, page, velocity):
        """Hold Probability / Mutation + tap a page pad: new chances / velocity
        ranges for the page's notes, higher / deeper the harder the pad is hit. A
        second tap within ACCENT_DOUBLE_TAP_TIME: the down-beats keep a 100% chance
        / the off-beats get the most range."""
        notes = self._page_notes(page)
        shown_page = self._pages_before_loop() + page + 1
        if not notes:
            self._show_message('Paunchpad: page %d has no notes' % shown_page)
            return
        now = self._clock()
        last = self._last_page_gesture
        double = last is not None and last[:2] == (view, page) and now - last[2] <= ACCENT_DOUBLE_TAP_TIME
        self._last_page_gesture = (view, page, now)
        strength = hit_strength(velocity)
        bar = 4.0 * self.song.signature_numerator / self.song.signature_denominator
        loop_start = self._loop_start()
        mode = 'down-beat' if double else 'off-beat'
        if view == VELOCITY:
            base = self._usual_velocity(page, notes)
        for note in notes:
            place = accent_place(note.start_time - loop_start, bar)
            if view == PROBABILITY:
                centre = CHANCE_LOW + (CHANCE_HIGH - CHANCE_LOW) * strength
                chance = centre + self._random.uniform(-CHANCE_SPREAD, CHANCE_SPREAD)
                note.probability = 1.0 if double and place in ('bar', 'beat') else round(clamp(chance, 0.05, 1.0), 2)
            elif view == VELOCITY:
                note.velocity = accented_velocity(base, place, mode, strength, self._random, self.accent_max)
            else:
                weight = ACCENT_WEIGHTS[mode][place]
                note.velocity_deviation = -float(round(MAX_MUTATION * strength * weight * self._random.uniform(0.6, 1.0)))
        self._clip.apply_note_modifications(notes)
        if view == VELOCITY:
            self._velocity_bases[page] = (self._clip, base, self._velocity_signature(notes))
        again = '' if double else ' - tap again within 0.6 s for down-beat accents'
        if view == PROBABILITY:
            chances = [n.probability for n in notes]
            what = 'chances %d-%d%%' % (round(min(chances) * 100), round(max(chances) * 100))
            extra = ', down-beats kept at 100%' if double else ' - tap again within 0.6 s to keep the down-beats at 100%'
        elif view == VELOCITY:
            what = 'velocities: %s accents, +-%d%%' % (mode, round(self.accent_max * strength * 100))
            extra = again
        else:
            ranges = [-n.velocity_deviation for n in notes]
            what = 'velocity ranges: %s accents, %d-%d' % (mode, min(ranges), max(ranges))
            extra = again
        self._show_message('Paunchpad: page %d: %s (hit %d)%s' % (shown_page, what, velocity, extra))
        self._refresh_notes()

    @staticmethod
    def _velocity_signature(notes):
        return tuple(sorted((n.start_time, n.pitch, n.velocity) for n in notes))

    def _usual_velocity(self, page, notes):
        # Kept from the last tap while the page's notes are as it left them (so
        # taps don't drift), else the median of their velocities.
        kept = self._velocity_bases.get(page)
        if kept is not None and kept[0] == self._clip and kept[2] == self._velocity_signature(notes):
            return kept[1]
        velocities = sorted(n.velocity for n in notes)
        return velocities[len(velocities) // 2]

    def _held_arrow_steps(self):
        """Scale steps for the arrow held: Up / Down an octave, Shift + Up / Down one."""
        octave = len(self._intervals())
        for button, steps in ((self.octave_up_button, 1), (self.octave_down_button, -1),
                              (self.up_button, octave), (self.down_button, -octave)):
            if button.is_pressed:
                return steps
        return 0

    def _transpose_page(self, page, steps):
        """Move the page's notes by scale steps, in the sequencer's key (a note
        outside the scale keeps its distance from the scale note below it)."""
        notes = self._page_notes(page)
        shown_page = self._pages_before_loop() + page + 1
        if not notes:
            self._show_message('Paunchpad: page %d has no notes' % shown_page)
            return
        scale = self._scale_notes()

        def moved(pitch):
            below = max([i for i, n in enumerate(scale) if n <= pitch] or [0])
            index = below + steps
            return scale[index] + (pitch - scale[below]) if 0 <= index < len(scale) else None
        targets = [moved(n.pitch) for n in notes]
        if any(t is None or not 0 <= t < 128 for t in targets):
            self._show_message('Paunchpad: page %d can\'t go further %s' % (shown_page, 'up' if steps > 0 else 'down'))
            return
        clip = self._clip
        pitches = dict((n.note_id, t) for n, t in zip(notes, targets))
        clip.remove_notes_by_id([n.note_id for n in notes])
        clip.add_new_notes(tuple(Live.Clip.MidiNoteSpecification(
            pitch=pitches[n.note_id], start_time=n.start_time, duration=n.duration, velocity=n.velocity, mute=n.mute,
            probability=n.probability, velocity_deviation=n.velocity_deviation) for n in notes))
        octave = len(self._intervals())
        amount = ('an octave' if abs(steps) == octave else '%d scale note%s' % (abs(steps), '' if abs(steps) == 1 else 's'))
        self._show_message('Paunchpad: page %d %s %s (%d notes)' % (shown_page, 'up' if steps > 0 else 'down', amount, len(notes)))
        self._refresh_notes()

    def _reset_page_values(self, view):
        """Clear + Velocity / Probability / Mutation / Micro Steps: that value back to
        its default for the notes of the page shown (Micro Steps: back on the grid)."""
        notes = self._page_notes(self._page)
        if view == MICRO_STEPS:
            start = self._loop_start()

            def on_grid(note):
                return start + int((note.start_time - start) / self.step_length + TIME_EPSILON) * self.step_length
            self._move_notes([n for n in notes if abs(on_grid(n) - n.start_time) >= TIME_EPSILON], on_grid)
            self._show_message('Paunchpad: page %d: notes back on the grid (%d notes)' % (
                self._pages_before_loop() + self._page + 1, len(notes)))
            return
        default = {VELOCITY: ('velocity', float(DEFAULT_VELOCITY)), PROBABILITY: ('probability', 1.0)}.get(
            view, ('velocity_deviation', 0.0))
        for note in notes:
            setattr(note, default[0], default[1])
        if notes:
            self._clip.apply_note_modifications(notes)
        self._show_message('Paunchpad: page %d: %s reset (%d notes)' % (
            self._pages_before_loop() + self._page + 1,
            {VELOCITY: 'velocities', PROBABILITY: 'chances'}.get(view, 'velocity ranges'), len(notes)))
        self._refresh_notes()

    @staticmethod
    def _note_and_root_colors(track_color):
        """Notes in the track colour, empty root-note cells in it dimmed. A track
        colour too dark to dim is used for the root, and notes are brightened."""
        root_color = dimmed(track_color, ROOT_ROW_BRIGHTNESS)
        if root_color == track_color:
            root_color = dimmed(track_color)
        if root_color != track_color:
            return track_color, root_color
        return brightened(track_color), track_color

    def _page_outside_loop_color(self):
        return self._note_and_root_colors(self._track_color())[1]

    def _loop_pad_color(self, col):
        if self._track is None:
            return BLACK
        row_page = self._row_page(col)
        page = row_page - self._pages_before_loop()
        if not 0 <= page < self._num_pages():
            return self._page_outside_loop_color() if row_page < self._clip_pages() else BLACK
        if page == self._page and not self._follow:
            return PAGE_PINNED
        if self._playhead_step is not None and page == self._playhead_step // STEPS_PER_PAGE:
            return PAGE_PLAYING
        return PAGE_SHOWN if page == self._page else PAGE_IN_LOOP
