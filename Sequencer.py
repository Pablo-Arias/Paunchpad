from __future__ import absolute_import, print_function, unicode_literals
from collections import defaultdict
from functools import lru_cache
import logging
import random
import time
import Live
from _Generic.Devices import best_of_parameter_bank
from ableton.v2.base import clamp, depends, find_if, listens, listens_group, liveobj_valid, task
from ableton.v2.control_surface import Component
from ableton.v2.control_surface.control import ButtonControl, PlayableControl, control_list, control_matrix
from ableton.v2.control_surface.elements import Color
from novation.colors import Blink, CLIP_COLOR_TABLE, RGB_COLOR_TABLE, Pulse, Rgb
from novation.util import find_nearest_color, get_midi_color_value_for_track

# Not `from . import Generator`: that hands back the copy the package keeps as an
# attribute since Live started, so a changed Generator.py was ignored until a restart.
import importlib as _importlib
Generator = _importlib.import_module(__package__ + '.Generator')
from .ParameterControl import SOUND_CONTROL_MAX_SPEED, ParameterRamp
from .TrackLocks import save_lock, saved_lock
from .Automation import RAINBOW_FRAME_MS, AutomationRecorder, automation_name, chain_parameters, copy_range, rainbow_rgb

logger = logging.getLogger(__name__)

WIDTH = 8
NUM_STEPS = 32  # steps per page, as on the LPP MK3
MAX_PAGES = 16
MAX_GENERATED_BEATS = 64 * 4.0   # Shift + clip pad held long: up to 64 bars (more than the pages show)
NUM_PATTERNS = 8
STEP_ROWS = (0, 1, 2, 3)
SETTINGS_ROWS = (4, 5)
DEFAULT_BASE_NOTE = 36
MAX_BASE_NOTE = 112
# Lower-right 4x4: controls for the selected sound's blue-hand parameters.
CONTROL_COLUMNS = (4, 5, 6, 7)
NUM_CONTROLLED_PARAMETERS = 4
RAMP_INTERVAL = 0.02
# Held sound controls update from Live's millisecond timer (Live's regular
# script updates only come every ~100 ms, which makes sweeps feel steppy).
RAMP_TIMER_MS = 15
# The selected step (Velocity/Probability views) flashes white this fast. The
# Launchpad's own flashing is slower and restarts whenever a pad is resent.
SELECT_FLASH_MS = 125
DEFAULT_VELOCITY = 100
# How hard a pad is hit -> how strong a random edit is: ((velocity - 1) / 126) **
# RANDOM_CURVE, 0 to 1. The curve keeps soft and medium hits gentle (Launchpad
# pads rarely send low velocities). Also the melodic sequencer's randomise.
RANDOM_CURVE = 2.0
# Two taps on the same pad within this many seconds count as a double tap.
DOUBLE_TAP_TIME = 0.4
# Velocity + drum pad: new velocities for that sound across the pattern, accents
# on the off-beats (one tap) or the down-beats (two taps). Each note moves from
# the sound's usual velocity by up to +-ACCENT_MAX (17%; Config.py:
# VELOCITY_ACCENT_PERCENT) times the hit's strength: up on the accents, down on
# the weakest places. A place's weight below (0 to 1) sets where it goes, from
# -100% (weight 0) to +100% (weight 1) of that, times a random 0.6-1, for
# 1 - ACCENT_RANDOM of the move; the rest is each note's own random part (up or
# down), so notes on the same kind of beat come out different.
ACCENT_MAX = 0.25
# After a sounding note ends, a little later its new accent velocity is written (s).
ACCENT_LATER_MARGIN = 0.02
ACCENT_RANDOM = 0.4
# A second tap on the same pad within this many seconds: down-beat accents.
ACCENT_DOUBLE_TAP_TIME = 0.6
ACCENT_WEIGHTS = {
    'off-beat': {'bar': 0.1, 'beat': 0.1, 'and': 1.0, 'other': 0.35},
    'down-beat': {'bar': 1.0, 'beat': 0.7, 'and': 0.35, 'other': 0.2},
}
# Play-area notes are translated onto their own MIDI channel (14), so a drum
# note never collides with the programmer-mode note of another pad. Not
# channel 9: a Set's own MIDI mappings on notes there took the drum notes.
PLAY_CHANNEL = 13
# Note-repeat pads: bottom row of the lower-right 4x4. The first (hit pad) plays
# the selected sound on its own channel (10), so it never collides with a drum
# pad's note; the other three set Note Repeat's rate (see REPEAT_RATES).
REPEAT_ROW = 7
# Throw pads: the row above, one per Drum Rack return chain (1-4). Holding one
# sends the selected sound to that return chain; releasing restores the send.
# Shift + pad latches it on; a latched pad flashes, and tapping it (with or
# without Shift) turns it off again. Route the Drum Rack's return chains to
# the Set's returns ("Audio To") to throw single sounds into Return A-D.
THROW_ROW = 6
# The first pad is the hit pad (None): it plays the selected sound. The others
# are rate switches for 1/8T, 1/16 and 1/32: tap one to latch Note Repeat on at
# that rate, tap it again to turn it off. A note only repeats if Note Repeat is
# on when it reaches Live, and it gets there before the script hears the press,
# so Note Repeat can't be switched on by the same press that should repeat.
# Latched, the hit pad (and the drum pads with Record on) roll while held;
# unlatched, they play single hits straight away.
REPEAT_RATES = (None, 1.0 / 3, 0.25, 0.125)
HIT_COLUMN = CONTROL_COLUMNS[0]
REPEAT_FIRST_CHANNEL = 9
# Repeats keep the strike velocity. Live's Note Repeat can hand the velocity
# over to the pad's pressure after AFTERTOUCH_RAMP_START ms (Move uses 300 ms),
# but the repeat pads' notes are translated to the drum note and Live can't
# translate the pad's pressure with them: Live saw no pressure and repeated at
# velocity 0 (only the first hit was heard). Live keeps these settings for the
# whole session, so the handover is pushed past any real hold (10 minutes).
AFTERTOUCH_RAMP_START = 600000
AFTERTOUCH_RAMP_LENGTH = 0
TIME_EPSILON = 1e-4

# Pattern sync rates in beats, in LPP MK3 order: 1/4, 1/4T, 1/8, 1/8T, 1/16, 1/16T, 1/32, 1/32T
SYNC_RATES = (1.0, 2.0 / 3, 0.5, 1.0 / 3, 0.25, 1.0 / 6, 0.125, 1.0 / 12)
DEFAULT_SYNC_RATE = 4
# Hold a step and press a later one = a long note, but only if the first was
# held this long: steps pressed in quick succession (fast programming, the next
# pad down before the last is up) stay separate. The melodic sequencer too.
LONG_NOTE_HOLD = 0.3          # seconds

# Views, indexed like the sequencer labels on the scene launch buttons (top to bottom).
PATTERNS, STEPS, PATTERN_SETTINGS, VELOCITY, PROBABILITY, MUTATION, MICRO_STEPS, PRINT_TO_CLIP = range(8)
AVAILABLE_VIEWS = (PATTERNS, STEPS, PATTERN_SETTINGS, VELOCITY, PROBABILITY, MUTATION, MICRO_STEPS)
# Views editing one sound on one step with a slider: the two rows of the
# lower-right 4x4 below the sound controls (first row = levels 1-4, second = 5-8).
NOTE_VIEWS = (VELOCITY, PROBABILITY, MUTATION, MICRO_STEPS)
# Micro Steps: as on the LPP MK3, 6 positions inside a step (the first 6 slider
# pads); position 1 is on the grid, each next one a sixth of a step later.
MICRO_POSITIONS = 6
# Mutation uses Live 12's per-note velocity range (random velocity deviation):
# level 1 = none (as on the LPP), level 8 = up to this much softer, at random.
MAX_MUTATION = 100.0
SLIDER_ROWS = (6, 7)
SLIDER_LEVELS = 8

BLACK = Rgb.BLACK.midi_value
DIM = Rgb.DARK_GREY.midi_value
WHITE = Rgb.WHITE.midi_value
PLAYHEAD = WHITE
GATE = Rgb.GREEN.midi_value
PRESSED_PAD = Rgb.GREEN.midi_value
SOUNDING_PAD = Rgb.GREEN.midi_value
ASSIGNED_NOTE = Rgb.RED.midi_value
OUT_OF_RANGE_NOTES = Rgb.RED_HALF.midi_value
PROBABILITY_COLOR = Rgb.PURPLE.midi_value
MUTATION_COLOR = Rgb.AQUA.midi_value
MICRO_POSITION_COLOR = Rgb.YELLOW.midi_value          # the note's micro position
MICRO_AVAILABLE_COLOR = Rgb.YELLOW_HALF.midi_value    # the other positions
# Muted sounds: dim red pad, bright red while pressed or played by the pattern
# (never green), and their steps red.
MUTED_PAD = Rgb.RED_HALF.midi_value
# A drum pad whose sound sends to an effect (a send to a Drum Rack return chain
# above its minimum) blinks yellow; the selected sound blinks yellow / white.
SENDING_PAD = Rgb.YELLOW.midi_value
SENDING_BLINK = Blink(color1=Rgb.BLACK, color2=Rgb.YELLOW)
SENDING_SELECTED_BLINK = Blink(color1=Rgb.WHITE, color2=Rgb.YELLOW)
MUTED_ACTIVE = Rgb.RED.midi_value
MUTED_STEP = Rgb.RED.midi_value
REPEAT_COLOR = Rgb.ORANGE.midi_value
REPEAT_HELD_COLOR = WHITE
REPEAT_LATCHED_COLOR = WHITE
THROW_HELD_COLOR = WHITE
THROW_MIN_LEVEL = 0.05       # a throw's send level for the softest hit (the hardest: full)
# Print to Clip isn't needed (steps are written straight into clips), so it's
# the mute button: tap it to mute/unmute the selected sound, or hold it and
# tap drum pads to mute/unmute those.
MUTE_BUTTON_COLOR = Rgb.RED_HALF.midi_value
DECREASE_COLOR = Rgb.BLUE.midi_value
INCREASE_COLOR = Rgb.RED.midi_value
HELD_CONTROL_COLOR = WHITE


def color_for_live_color(live_color):
    color = CLIP_COLOR_TABLE.get(live_color)
    return color if color is not None else find_nearest_color(RGB_COLOR_TABLE, live_color)


def hears_launchpad(track):
    """A MIDI track whose input takes the Launchpad's notes (All Ins or its port)."""
    if not track.has_midi_input:
        return False
    routing = getattr(track, 'input_routing_type', None)
    name = getattr(routing, 'display_name', None)
    return name is None or name == 'All Ins' or 'launchpad' in name.lower()


def is_recording(track):
    return any(slot.has_clip and slot.clip.is_recording for slot in track.clip_slots)


# Cached, so the same animated colour is the same object and isn't resent:
# resending a flashing/pulsing colour restarts (and effectively freezes) it.
@lru_cache(maxsize=None)
def pulse(value):
    return Pulse(color1=Rgb.BLACK, color2=Color(value))




SYNC_RATE_NAMES = ('1/4', '1/4T', '1/8', '1/8T', '1/16', '1/16T', '1/32', '1/32T')
RATE_COLOR = Rgb.LIGHT_BLUE.midi_value  # Pattern Settings rate row (distinct from the peach steps)


def resize_generated_clip(clip, length, reason=''):
    """A clip about to get a new pattern, `length` beats long from its loop start:
    all its notes go (also those past the new loop end, which would come back
    if the loop were made longer again)."""
    start, end = min(clip.start_marker, clip.loop_start), max(clip.end_marker, clip.loop_end)
    clip.remove_notes_extended(0, 128, start, end - start)
    set_clip_loop_end(clip, clip.loop_start + length, reason)


def set_clip_loop_end(clip, end, reason=''):
    """Set a clip's loop end (and end marker), in an order Live accepts, and log it."""
    if end > clip.end_marker:
        clip.end_marker = end
        clip.loop_end = end
    else:
        clip.loop_end = end
        clip.end_marker = end
    logger.info('Paunchpad loop: %s -> loop %.3f..%.3f (%.3f beats)', reason, clip.loop_start, clip.loop_end,
                clip.loop_end - clip.loop_start)


def pad_note(row, col):
    """Programmer-mode note of a pad, row 0 being the top row."""
    return (8 - row) * 10 + col + 1


def hit_strength(velocity):
    """0 to 1, for a press velocity (see RANDOM_CURVE)."""
    return ((clamp(velocity, 1, 127) - 1) / 126.0) ** RANDOM_CURVE


def accent_place(time, bar_length):
    """Where a note falls: 'bar' (a bar's first beat), 'beat', 'and' (half a
    beat after one) or 'other' (16ths, triplets...). Time in beats from the
    pattern's start."""
    def on(grid):
        return abs(time / grid - round(time / grid)) < 1e-3
    if on(bar_length):
        return 'bar'
    if on(1.0):
        return 'beat'
    if on(0.5):
        return 'and'
    return 'other'


def accented_velocity(base, place, mode, strength, rnd, accent_max=ACCENT_MAX):
    """A note's new velocity: the sound's usual velocity, moved by up to
    +-accent_max according to its place, the mode and the hit's strength."""
    accent = (2.0 * ACCENT_WEIGHTS[mode][place] - 1.0) * rnd.uniform(0.6, 1.0)
    change = accent_max * strength * ((1.0 - ACCENT_RANDOM) * accent + ACCENT_RANDOM * rnd.uniform(-1.0, 1.0))
    return float(clamp(int(round(base * (1.0 + change))), 1, 127))


def drum_roles(rack):
    """{note: role} ('kick', 'snare', 'closed_hat'...) of a Drum Rack's pads with a sound, from their names."""
    if rack is None or not liveobj_valid(rack):
        return {}
    return dict((pad.note, Generator.drum_role(pad.name)) for pad in rack.drum_pads
                if liveobj_valid(pad) and len(pad.chains))


# A note counts as a hit to keep off only if it always plays and isn't soft:
# ghost notes (a chance below 100%, low velocity) and muted notes don't.
SOLID_HIT_VELOCITY = 60


def drum_hits(track, family, slot_index):
    """Where sounds of `family` ('kick', 'snare', 'hat'...) play on a track with a
    Drum Rack: [(loop length, set of note times from the loop start, in beats)]
    for its playing clip and its clip on scene `slot_index`. Ghost notes and
    muted notes don't count."""
    if not liveobj_valid(track):
        return []
    roles = drum_roles(find_if(lambda d: d.can_have_drum_pads, track.devices))
    pitches = set(n for n, r in roles.items() if Generator.drum_family(r) == family)
    if not pitches:
        return []
    slots = list(track.clip_slots)
    clips = []
    if slot_index is not None and 0 <= slot_index < len(slots) and slots[slot_index].has_clip:
        clips.append(slots[slot_index].clip)
    playing = track.playing_slot_index
    if 0 <= playing < len(slots) and slots[playing].has_clip and slots[playing].clip not in clips:
        clips.append(slots[playing].clip)
    hits = []
    for clip in clips:
        length = clip.loop_end - clip.loop_start if clip.is_midi_clip else 0
        if length > 0:
            hits.append((length, set(round((n.start_time - clip.loop_start) % length, 3)
                                     for n in clip.get_notes_extended(0, 128, clip.loop_start, length)
                                     if n.pitch in pitches and not n.mute and n.probability >= 0.99
                                     and n.velocity >= SOLID_HIT_VELOCITY)))
    return hits


def blocked_steps(hits, offset, n_steps, step_length):
    """Steps of a clip being written (from `offset` beats after its loop start)
    that fall on one of `hits` (see drum_hits): their loops repeat under ours."""
    blocked = set()
    for length, times in hits:
        for step in range(n_steps):
            if round((offset + step * step_length) % length, 3) in times:
                blocked.add(step)
    return blocked


def drum_tracks(song, but=None):
    """The Set's tracks with a Drum Rack (except `but`)."""
    return [t for t in song.tracks if t != but and liveobj_valid(t) and t.has_midi_input
            and find_if(lambda d: d.can_have_drum_pads, t.devices) is not None]


def parameter_display(parameter):
    """A parameter's value as Live shows it ("312 ms"), for the log."""
    try:
        return parameter.str_for_value(parameter.value)
    except Exception:
        return '%.2f' % parameter.value


class VelocityPlayableControl(PlayableControl):
    """PlayableControl that remembers the velocity of the last press."""

    class State(PlayableControl.State):
        velocity = DEFAULT_VELOCITY

        def _on_value(self, value, *a, **k):
            if value:
                self.velocity = value
            super(VelocityPlayableControl.State, self)._on_value(value, *a, **k)


def release_modifiers(*buttons):
    """Release modifier buttons still marked as held. A component switched away
    from (or to) while a modifier is down never hears it go up: Shift + Custom from
    the melodic sequencer left its Shift "held", so page taps kept randomising;
    in the drum sequencer, Clear + pad wrote a new pattern (Shift + pad)."""
    for button in buttons:
        if button.is_pressed:
            button._release_button()


class DrumSequencerComponent(Component):
    """
    A Launchpad Pro MK3 style drum step sequencer editing MIDI clips of one
    Live track. Top half: 32 steps (a page; longer loops have several pages
    and the view follows the playhead). Bottom-left 4x4: the drum pads,
    played through note translation so they sound on the track. Bottom-right
    4x4: decrease/increase pads for the first blue-hand parameters of the
    selected sound's device. Patterns are the track's first eight clip slots. With Record on,
    pads sound and are recorded to the nearest step while the pattern runs;
    with Record off, pads are silent and only select the sound to place.
    Pads light up while the pattern plays their sound.
    """
    matrix = control_matrix(VelocityPlayableControl)
    view_buttons = control_list(ButtonControl, control_count=8)
    up_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')
    down_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')
    left_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')
    right_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')
    clear_button = ButtonControl(color='Action.Delete', pressed_color='Action.DeletePressed')
    duplicate_button = ButtonControl(color='Action.Duplicate', pressed_color='Action.DuplicatePressed')
    shift_button = ButtonControl(color='DefaultButton.Off', pressed_color='DefaultButton.Off')
    play_button = ButtonControl()
    record_button = ButtonControl()
    automation_button = ButtonControl()      # Shift + Record: record automation on / off
    prev_page_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')
    next_page_button = ButtonControl(color='Session.Navigation', pressed_color='Session.NavigationPressed')

    @depends(device_provider=None, show_message=None)
    def __init__(self, target_track_index=0, device_provider=None, note_repeat=None, clock=time.time,
                 show_message=None, lock_key=None, send_midi=None, *a, **k):
        super(DrumSequencerComponent, self).__init__(*a, **k)
        self._send_midi = send_midi or (lambda *a: None)
        self._rainbow_pads = {}           # pad (row, col) -> LFO phase, for automated parameters
        self._rainbow_timer = Live.Base.Timer(callback=self._on_rainbow_frame, interval=RAINBOW_FRAME_MS, repeat=True)
        self._lock_key = lock_key     # name its track lock is saved under in the Live Set
        self._device_provider = device_provider
        self._show_message = show_message or (lambda *a: None)
        # The track the sequencer is locked to: chosen by selecting a track while
        # the drum sequencer is shown; Track 1 until then.
        self._locked_track = None
        self._note_repeat = note_repeat
        self._held_repeat_pads = []
        self._repeat_latch = None     # the latched rate pad's column, or None
        self._throws = {}             # held throw pad (row, col) -> (send parameter, value to restore)
        self._latched_sends = {}      # latched send parameter -> value to restore when unlatched
        self._clock = clock
        self._ramps = {}
        self._ramp_starts = {}        # held knob pad -> (sound, value when pressed), for the log
        self._pad_colors = {}
        self._logged_controls = None
        self._ramp_task = self._tasks.add(task.loop(task.sequence(task.wait(RAMP_INTERVAL), task.run(self._tick_ramps))))
        self._ramp_task.kill()
        self._ramp_timer = Live.Base.Timer(callback=self._tick_ramps, interval=RAMP_TIMER_MS, repeat=True)
        self._flash_on = True
        self._flash_running = False
        self._flash_timer = Live.Base.Timer(callback=self._on_flash_timer, interval=SELECT_FLASH_MS, repeat=True)
        self.__on_provided_device_changed.subject = device_provider
        self._target_track_index = target_track_index
        self._track = None
        self._clip = None
        self._drum_rack = None
        self._sending = frozenset()   # notes of the sounds with a send up (lit yellow)
        self._view = STEPS
        self._base_note = DEFAULT_BASE_NOTE
        self._selected_note = DEFAULT_BASE_NOTE
        self._pattern_index = 0
        self._page = 0
        self._follow = True
        self._record_mode = False
        self._mute_combo_used = False
        self._sync_rates = {}
        self._steps = {}
        self._held_steps = []
        self._held_since = {}         # step -> when its pad was pressed
        self._random = random.Random()
        self.generator = None             # 'smart': Shift + drum pad writes a pattern for that sound (Config.py)
        self.follow_selection = True      # False: stays on its start track (Config.SEQUENCERS_FOLLOW_SELECTION)
        self.creativity = 0.5             # 0 = the usual patterns ... 1 = the unusual ones (Config.py)
        self.accent_max = ACCENT_MAX      # set by the script from Config.py
        self._last_accent = None      # (view, note, time): for a double tap
        self._view_button_used = False    # a Velocity... button held as a modifier (the view stays)
        self._accent_bases = {}       # note -> (clip, its usual velocity, its velocities after the last tap)
        self._clear_count = {}        # note -> Clear + pad count (cancels its pending accents)
        self._pressed_steps = {}      # pad (row, col) -> the step it was pressed on
        self._edited_steps = set()
        self._pending_removal = set()
        self._held_notes = []
        self._selected_step = None
        self._duplicate_source = None
        self._playhead_step = None
        self._sounding_notes = frozenset()
        self._armed_track = None
        self._disarmed_tracks = []    # other armed tracks silenced while the sequencer is shown
        # Live doesn't allow changes from inside a notification: re-arm from a task.
        self._implicit_arm_task = self._tasks.add(task.run(self._reapply_implicit_arm))
        self._implicit_arm_task.kill()
        self._sync_arm_task = self._tasks.add(task.run(self._sync_arm))
        self._sync_arm_task.kill()
        # Shift + Record: moves of the sound controls and throw pads are recorded
        # into the pattern clip as automation (clip envelopes) while it plays.
        self._automation_record = False
        self._automation = AutomationRecorder()
        self.__on_tracks_changed.subject = self.song
        self.__on_selected_track_changed.subject = self.song.view
        self.__on_song_is_playing_changed.subject = self.song
        self._update_target_track()

    # --- Enabling -------------------------------------------------------

    def on_enabled_changed(self):
        super(DrumSequencerComponent, self).on_enabled_changed()
        release_modifiers(self.shift_button, self.clear_button, self.duplicate_button)
        if self.is_enabled():
            self._show_locked_track()
            self._select_initial_pattern()
            self._sync_selection_from_rack()
            self._arm_track()
            self._update_note_repeat()
        else:
            self._disarm_track()
            self._reset_interaction()
            self._stop_ramps()
            self._held_repeat_pads = []
            self._update_note_repeat()
            self._end_all_throws()
            self._update_flash_timer()

    def _arm_track(self):
        # Implicit arm (like Push) while in the sequencer, so notes from the pads
        # that sound (repeat pads; drum pads in record mode) reach the track.
        # Like Ableton's own auto-arm, it's put back if something clears it.
        track = self._track
        if liveobj_valid(track) and track.can_be_armed and not track.arm:
            track.implicit_arm = True
            self._armed_track = track
            self.__on_implicit_arm_changed.subject = track
        self._disarm_other_tracks()

    def _disarm_track(self):
        self.__on_implicit_arm_changed.subject = None
        if liveobj_valid(self._armed_track):
            self._armed_track.implicit_arm = False
        self._armed_track = None
        self._rearm_other_tracks()

    @listens('implicit_arm')
    def __on_implicit_arm_changed(self):
        self._implicit_arm_task.restart()

    def _reapply_implicit_arm(self):
        track = self._armed_track
        if self.is_enabled() and liveobj_valid(track) and not track.implicit_arm and not track.arm:
            logger.info('Paunchpad: implicit arm of "%s" was cleared, setting it again', track.name)
            track.implicit_arm = True

    def _disarm_other_tracks(self):
        # Live sends the Launchpad's notes to every armed track listening to it,
        # so repeats and recorded hits would also play on other armed tracks.
        # Disarm those while the sequencer is shown (not while recording).
        if self.song.record_mode:
            return
        for track in self.song.tracks:
            if (track != self._track and track.can_be_armed and track.arm
                    and hears_launchpad(track) and not is_recording(track)):
                track.arm = False
                self._disarmed_tracks.append(track)

    def _rearm_other_tracks(self):
        for track in self._disarmed_tracks:
            if liveobj_valid(track) and track.can_be_armed:
                track.arm = True
        self._disarmed_tracks = []

    def _reset_interaction(self):
        self._held_steps = []
        self._held_since = {}
        self._pressed_steps = {}
        self._edited_steps = set()
        self._pending_removal = set()
        self._held_notes = []
        self._duplicate_source = None

    def set_matrix(self, matrix):
        # Give pads back their plain programmer-mode identity when we lose them.
        for button in self.matrix:
            element = button._control_element
            if element is not None:
                element.reset_state()
        self.matrix.set_control_element(matrix)
        self._pad_colors = {}
        self._update_pad_modes()
        self._update_leds()

    # --- Target track, patterns and clip -------------------------------

    @listens('tracks')
    def __on_tracks_changed(self):
        self._update_target_track()

    def save_current_lock(self):
        """Save the lock in the Set (the script does this when tracks are added,
        moved or deleted), so reopening the Set finds this track even if it moved."""
        if liveobj_valid(self._track):
            save_lock(self.song, self._lock_key, self._track)

    @listens('selected_track')
    def __on_selected_track_changed(self):
        # Selecting a track while the drum sequencer is shown locks it to that track.
        # Selections made elsewhere (session, melodic sequencer) are ignored. Fixed
        # (SEQUENCERS_FOLLOW_SELECTION = False): it stays on its start track.
        if not self.is_enabled() or not self.follow_selection:
            return
        track = self.song.view.selected_track
        if not liveobj_valid(track) or track == self._track:
            return
        if not track.has_midi_input:
            self._show_message('Paunchpad drum sequencer: "%s" is not a MIDI track, staying on "%s"'
                               % (track.name, self._track.name if liveobj_valid(self._track) else '-'))
            return
        self._locked_track = track
        save_lock(self.song, self._lock_key, track)   # track data may be set in a notification
        self._update_target_track()
        self._select_initial_pattern()
        self._show_message('Paunchpad drum sequencer: track "%s"' % track.name)

    def _show_locked_track(self):
        # Coming back to the sequencer shows its track in Live.
        track = self._track
        if liveobj_valid(track) and self.song.view.selected_track != track:
            self.song.view.selected_track = track
        if liveobj_valid(track):
            self._show_message('Paunchpad drum sequencer: track "%s"' % track.name)

    def _update_target_track(self):
        tracks = list(self.song.tracks)
        if not (liveobj_valid(self._locked_track) and self._locked_track in tracks):
            saved = saved_lock(self.song, self._lock_key) if self.follow_selection else None
            self._locked_track = saved if saved is not None and saved.has_midi_input else None
        if self._locked_track is not None:
            track = self._locked_track
        else:
            # The default track, by position, then locked to that track itself: moving
            # it later doesn't hand the sequencer to whatever lands in its place.
            track = tracks[self._target_track_index] if len(tracks) > self._target_track_index else None
            self._locked_track = track
        if track != self._track:
            self._track = track
            self.__on_devices_changed.subject = track
            self.__on_track_color_changed.subject = track
            self.__on_clip_slots_changed.subject = track
            self.__on_playing_slot_index_changed.subject = track
            self._update_drum_rack()
            self._update_clip_slots()
            # Moving the arm changes the Set, which Live refuses from inside a
            # notification (selecting a track, moving tracks): it follows from a task.
            self._sync_arm_task.restart()

    def _sync_arm(self):
        """While shown, the (implicit) arm goes with the sequencer's current track."""
        if not self.is_enabled():
            return
        if self._armed_track is not None and self._armed_track != self._track:
            self._disarm_track()
        if self._armed_track is None:
            self._arm_track()

    @listens('devices')
    def __on_devices_changed(self):
        self._update_drum_rack()

    def _update_drum_rack(self):
        devices = self._track.devices if liveobj_valid(self._track) else []
        self._drum_rack = find_if(lambda d: d.can_have_drum_pads, devices)
        self.__on_drum_chains_changed.replace_subjects(self._drum_rack.drum_pads if self._drum_rack else [])
        self.__on_drum_pad_mute_changed.replace_subjects(self._drum_rack.drum_pads if self._drum_rack else [])
        self._watch_sends()
        self.__on_rack_selected_pad_changed.subject = self._drum_rack.view if self._drum_rack else None
        self._update_leds()

    @listens('selected_drum_pad')
    def __on_rack_selected_pad_changed(self):
        if self.is_enabled():
            self._sync_selection_from_rack()

    def _sync_selection_from_rack(self):
        # Selecting a pad in Live selects it here too.
        rack = self._drum_rack
        pad = rack.view.selected_drum_pad if rack is not None else None
        if liveobj_valid(pad):
            self._selected_note = pad.note
            self._appoint_sound_device()
            self._update_pad_modes()
            self._update_leds()

    @listens_group('chains')
    def __on_drum_chains_changed(self, _):
        self._watch_sends()
        self._update_leds()

    # --- Sounds sending to an effect (lit yellow) ---------------------------

    def _pad_sends(self, pad):
        return [send for chain in (pad.chains if liveobj_valid(pad) else ()) if liveobj_valid(chain)
                for send in chain.mixer_device.sends if liveobj_valid(send)]

    def _watch_sends(self):
        rack = self._drum_rack
        pads = [p for p in (rack.drum_pads if rack is not None else ()) if liveobj_valid(p)]
        self.__on_send_value_changed.replace_subjects([send for pad in pads for send in self._pad_sends(pad)])
        self._sending = self._sending_notes()

    def _sending_notes(self):
        rack = self._drum_rack
        if rack is None:
            return frozenset()
        return frozenset(pad.note for pad in rack.drum_pads if liveobj_valid(pad)
                         and any(send.value > send.min + 1e-4 for send in self._pad_sends(pad)))

    @listens_group('value')
    def __on_send_value_changed(self, _):
        # Sends move smoothly (throws, automation): redraw only when a sound starts or stops sending.
        sending = self._sending_notes()
        if sending != self._sending:
            self._sending = sending
            self._update_leds()

    @listens_group('mute')
    def __on_drum_pad_mute_changed(self, _):
        self._update_leds()

    @listens('color')
    def __on_track_color_changed(self):
        self._update_leds()

    @listens('clip_slots')
    def __on_clip_slots_changed(self):
        self._update_clip_slots()

    def _pattern_slots(self):
        return list(self._track.clip_slots)[:NUM_PATTERNS] if liveobj_valid(self._track) else []

    def _update_clip_slots(self):
        slots = self._pattern_slots()
        self.__on_slot_has_clip_changed.replace_subjects(slots)
        self.__on_slot_playing_status_changed.replace_subjects(slots)
        self._update_clip()

    @listens_group('has_clip')
    def __on_slot_has_clip_changed(self, _):
        self._update_clip()

    @listens_group('playing_status')
    def __on_slot_playing_status_changed(self, _):
        self._update_leds()

    def _select_initial_pattern(self):
        slots = self._pattern_slots()
        playing = find_if(lambda s: s.has_clip and s.clip.is_playing, slots)
        if playing is None and not (self._pattern_index < len(slots) and slots[self._pattern_index].has_clip):
            playing = find_if(lambda s: s.has_clip, slots)
        if playing is not None:
            self._pattern_index = slots.index(playing)
        self._update_clip()

    @listens('playing_slot_index')
    def __on_playing_slot_index_changed(self):
        self._follow_playing_clip()

    def _follow_playing_clip(self):
        # When a clip starts on the locked track, it becomes the pattern shown.
        # When the track stops, the last one stays; a pattern picked by hand
        # stays until the next clip starts.
        index = self._track.playing_slot_index if liveobj_valid(self._track) else -1
        slots = self._pattern_slots()
        if 0 <= index < len(slots) and slots[index].has_clip and index != self._pattern_index:
            self._pattern_index = index
            self._update_clip()

    def _pattern_slot(self):
        slots = self._pattern_slots()
        return slots[self._pattern_index] if self._pattern_index < len(slots) else None

    def _update_clip(self):
        slot = self._pattern_slot()
        clip = slot.clip if slot is not None and slot.has_clip and slot.clip.is_midi_clip else None
        if clip != self._clip:
            self._clip = clip
            self.__on_notes_changed.subject = clip
            self.__on_playing_position_changed.subject = clip
            self.__on_loop_changed.subject = clip
            self.__on_loop_start_changed.subject = clip
            self.__on_clip_color_changed.subject = clip
            self.__on_clip_playing_status_changed.subject = clip
            self._selected_step = None
            self._page = 0
        self._refresh_notes()

    @listens('notes')
    def __on_notes_changed(self):
        self._refresh_notes()

    @listens('loop_end')
    def __on_loop_changed(self):
        self._refresh_notes()

    @listens('loop_start')
    def __on_loop_start_changed(self):
        self._refresh_notes()

    @listens('color')
    def __on_clip_color_changed(self):
        self._update_leds()

    @listens('playing_position')
    def __on_playing_position_changed(self):
        self._update_playhead()

    @listens('playing_status')
    def __on_clip_playing_status_changed(self):
        self._update_playhead()

    def _update_playhead(self):
        step = self._current_playhead_step()
        if step != self._playhead_step:
            previous = self._playhead_step
            self._playhead_step = step
            # Follow the playhead, but never change page under a held step.
            if step is not None and self._follow and not self._held_steps:
                self._page = step // NUM_STEPS
            self._sounding_notes = self._notes_sounding_at(step)
            self._update_leds()

    def _notes_sounding_at(self, step):
        """Pitches the pattern is playing at a step, gate length included."""
        if step is None:
            return frozenset()
        return frozenset(
            note.pitch for start, notes in self._steps.items() for note in notes
            if start <= step < start + max(1, int(round(note.duration / self.step_length))))

    def _current_playhead_step(self):
        clip = self._clip
        if not liveobj_valid(clip) or not clip.is_playing:
            return None
        step = int((clip.playing_position - clip.loop_start) / self.step_length + TIME_EPSILON)
        return step if 0 <= step < self._num_steps() else None

    # --- Timing -------------------------------------------------------------

    @property
    def step_length(self):
        return SYNC_RATES[self._sync_rates.get(self._pattern_index, DEFAULT_SYNC_RATE)]

    def _pattern_start(self):
        return self._clip.loop_start if liveobj_valid(self._clip) else 0.0

    def _num_steps(self):
        """Steps in the clip loop (all pages)."""
        if not liveobj_valid(self._clip):
            return NUM_STEPS
        steps = int(round((self._clip.loop_end - self._clip.loop_start) / self.step_length))
        return clamp(steps, 1, NUM_STEPS * MAX_PAGES)

    def _num_pages(self):
        return (self._num_steps() + NUM_STEPS - 1) // NUM_STEPS

    def _pad_step(self, row, col):
        return self._page * NUM_STEPS + row * WIDTH + col

    def _step_time(self, step):
        return self._pattern_start() + step * self.step_length

    # --- Notes ----------------------------------------------------------

    def _refresh_notes(self):
        steps = defaultdict(list)
        clip = self._clip
        # Up to the end of the last page, so notes past the loop end still show in Pattern Settings.
        shown_steps = self._num_pages() * NUM_STEPS
        if liveobj_valid(clip):
            length = shown_steps * self.step_length
            for note in clip.get_notes_extended(0, 128, self._pattern_start(), length):
                step = int((note.start_time - self._pattern_start()) / self.step_length + TIME_EPSILON)
                if 0 <= step < shown_steps:
                    steps[step].append(note)
        self._steps = steps
        self._page = clamp(self._page, 0, self._num_pages() - 1)
        self._playhead_step = self._current_playhead_step()
        self._sounding_notes = self._notes_sounding_at(self._playhead_step)
        self._update_leds()

    def _step_pitches(self, step):
        return set(note.pitch for note in self._steps.get(step, []))

    def _ensure_clip(self):
        if liveobj_valid(self._clip):
            return True
        slot = self._pattern_slot()
        if slot is None or slot.has_clip:
            return False
        slot.create_clip(NUM_STEPS * self.step_length)
        self._update_clip()
        if self.song.is_playing:
            slot.fire()
        return liveobj_valid(self._clip)

    def _add_notes(self, step, pitches, velocity=None):
        if not pitches or not self._ensure_clip():
            return
        # Another sound's note on the step only lends its gate length: its velocity,
        # mutation and chance are that sound's own (after Clear + pad, the steps
        # tapped again took the kick's accents).
        existing = self._steps.get(step, [])
        template = existing[0] if existing else None
        if velocity is None:
            velocity = DEFAULT_VELOCITY
        specs = tuple(
            Live.Clip.MidiNoteSpecification(
                pitch=pitch,
                start_time=self._step_time(step),
                duration=template.duration if template else self.step_length,
                velocity=velocity,
                velocity_deviation=0.0,
                probability=1.0,
                mute=False)
            for pitch in pitches)
        self._clip.add_new_notes(specs)
        self._log_action('step %d added: %s', step + 1, ', '.join(self._sound_name(p) for p in pitches))
        self._refresh_notes()

    def _remove_notes(self, step, pitches=None):
        notes = [n for n in self._steps.get(step, []) if pitches is None or n.pitch in pitches]
        ids = [n.note_id for n in notes]
        if ids and liveobj_valid(self._clip):
            self._clip.remove_notes_by_id(ids)
            self._log_action('step %d removed: %s', step + 1, ', '.join(sorted(set(self._sound_name(n.pitch) for n in notes))))
            self._refresh_notes()

    def _remove_pitch_everywhere(self, pitch):
        # The whole clip, every page (it only covered the 32 steps shown).
        clip = self._clip
        if liveobj_valid(clip):
            start = min(clip.start_marker, clip.loop_start, 0.0)
            end = max(clip.end_marker, clip.loop_end)
            clip.remove_notes_extended(pitch, 1, start, end - start + 1.0)
            self._refresh_notes()

    def _toggle_notes(self, step, pitches):
        present = self._step_pitches(step)
        if all(p in present for p in pitches):
            self._remove_notes(step, set(pitches))
        else:
            self._add_notes(step, [p for p in pitches if p not in present])

    def _modify_step(self, step, pitch=None, **changes):
        """Change properties of the notes on a step (only `pitch` if given)."""
        clip = self._clip
        if not liveobj_valid(clip) or not self._steps.get(step):
            return
        from_pitch, pitch_span = (0, 128) if pitch is None else (pitch, 1)
        notes = clip.get_notes_extended(from_pitch, pitch_span, self._step_time(step), self.step_length - TIME_EPSILON)
        for note in notes:
            for name, value in changes.items():
                setattr(note, name, value)
        clip.apply_note_modifications(notes)
        self._log_action('step %d: %s (%s)', step + 1, ', '.join('%s %.2f' % c for c in sorted(changes.items())),
                         self._sound_name(pitch) if pitch is not None else 'all its sounds')
        # Re-read right away rather than waiting for Live's notes notification,
        # so the slider shows the new value immediately.
        self._refresh_notes()

    def _gate_length(self, step):
        notes = self._steps.get(step, [])
        if not notes:
            return 0
        return max(1, int(round(max(n.duration for n in notes) / self.step_length)))

    def _set_gate(self, step, length):
        if self._gate_length(step) == length:
            length = 1  # pressing the current gate end again resets to one step
        self._modify_step(step, duration=length * self.step_length)

    def _duplicate_step(self, source, target):
        notes = self._steps.get(source, [])
        if not notes or source == target or not liveobj_valid(self._clip):
            return
        offset = (target - source) * self.step_length
        specs = tuple(
            Live.Clip.MidiNoteSpecification(
                pitch=n.pitch, start_time=n.start_time + offset, duration=n.duration,
                velocity=n.velocity, velocity_deviation=n.velocity_deviation,
                probability=n.probability, mute=n.mute)
            for n in notes)
        self._remove_notes(target)
        self._clip.add_new_notes(specs)
        self._log_action('step %d copied to step %d', source + 1, target + 1)
        # ...and the automation of every sound over that step.
        copy_range(self._clip, self._all_sound_parameters(), self._step_time(source), self._step_time(target), self.step_length)
        self._refresh_notes()

    # --- Pad roles --------------------------------------------------------

    def _pad_role(self, row, col):
        if row in STEP_ROWS:
            if self._view == PATTERNS:
                return 'pattern' if row == 0 else None
            return 'step'
        if row in SETTINGS_ROWS and self._view == PATTERN_SETTINGS:
            return 'setting'
        if col in CONTROL_COLUMNS:
            if row in SLIDER_ROWS and self._view in NOTE_VIEWS:
                return 'slider'
            if row == REPEAT_ROW:
                return 'repeat'
            if row == THROW_ROW:
                return 'throw'
            return 'control'
        return 'play'

    def _play_note(self, row, col):
        # Left 4x4, laid out like a Drum Rack: bottom-left is the lowest note.
        note = self._base_note + (7 - row) * 4 + col
        return note if col < 4 and 0 <= note < 128 else None

    def _control_for_pad(self, row, col):
        """(parameter index, direction) of a control pad: each row holds two
        parameters, left pad of a pair decreases, right pad increases."""
        index = (row - 4) * 2 + (col - CONTROL_COLUMNS[0]) // 2
        direction = -1 if (col - CONTROL_COLUMNS[0]) % 2 == 0 else 1
        return (index, direction) if index < NUM_CONTROLLED_PARAMETERS else (None, None)

    def _update_repeat_pads(self):
        for button in self.matrix:
            row, col = button.coordinate
            if self._pad_role(row, col) == 'repeat' and col == HIT_COLUMN and col not in self._held_repeat_pads:
                button.identifier = self._selected_note

    def _update_pad_modes(self):
        for button in self.matrix:
            row, col = button.coordinate
            role = self._pad_role(row, col)
            note = self._play_note(row, col) if role == 'play' else None
            if role == 'repeat' and col == HIT_COLUMN:
                # Always sounds: it plays the selected sound.
                button.set_mode(PlayableControl.Mode.playable_and_listenable)
                button.identifier = self._selected_note
                button.channel = REPEAT_FIRST_CHANNEL
            # Play-area pads only sound on the track in record mode; otherwise they just select.
            elif note is not None and self._record_mode:
                button.set_mode(PlayableControl.Mode.playable_and_listenable)
                button.identifier = note
                button.channel = PLAY_CHANNEL
            else:
                button.set_mode(PlayableControl.Mode.listenable)
                button.identifier = pad_note(row, col)
                button.channel = 0

    # --- Pads -----------------------------------------------------------

    @matrix.pressed
    def matrix(self, button):
        row, col = button.coordinate
        role = self._pad_role(row, col)
        if role == 'step':
            # Remember which step this pad pressed: the page may change before release.
            step = self._pad_step(row, col)
            self._pressed_steps[(row, col)] = step
            self._on_step_pressed(step)
        elif role == 'play':
            self._on_play_pad_pressed(self._play_note(row, col), button.velocity)
        elif role == 'setting':
            self._on_setting_pressed(row, col)
        elif role == 'slider':
            self._on_slider_pressed(row, col)
        elif role == 'pattern':
            self._on_pattern_pressed(col)
        elif role == 'control':
            self._on_control_pressed(button, row, col)
        elif role == 'repeat':
            self._held_repeat_pads.append(col)
            if col != HIT_COLUMN:
                self._repeat_latch = None if self._repeat_latch == col else col
                self._update_note_repeat()
        elif role == 'throw':
            if self.shift_button.is_pressed or self._throw_send(col) in self._latched_sends:
                self._toggle_latched_throw(col, button.velocity)
            else:
                self._start_throw(row, col, button.velocity)
        self._update_leds()

    @matrix.released
    def matrix(self, button):
        row, col = button.coordinate
        role = self._pad_role(row, col)
        if role == 'step':
            self._on_step_released(self._pressed_steps.pop((row, col), self._pad_step(row, col)))
        elif role == 'play':
            note = self._play_note(row, col)
            if note in self._held_notes:
                self._held_notes.remove(note)
        if col in self._held_repeat_pads and row == REPEAT_ROW:
            self._held_repeat_pads.remove(col)
        self._end_throw(row, col)
        ramp = self._ramps.pop((row, col), None)
        if ramp is not None:
            if liveobj_valid(ramp._parameter):
                sound, value = self._ramp_starts.pop((row, col), ('?', '?'))
                self._log_action('%s: %s %s -> %s', sound, ramp._parameter.name, value, parameter_display(ramp._parameter))
            self._automation.forget(ramp._parameter)
            self._finish_recording(ramp._parameter)
        if not self._ramps:
            self._ramp_task.kill()
            if not self._automation_timer_needed():
                self._ramp_timer.stop()
        self._update_leds()

    def _on_step_pressed(self, step):
        if self._view == PATTERN_SETTINGS:
            if liveobj_valid(self._clip):
                # step is absolute, so later pages work too
                set_clip_loop_end(self._clip, self._step_time(step + 1), 'drum end at step %d, rate %s'
                                  % (step + 1, SYNC_RATE_NAMES[self._sync_rates.get(self._pattern_index, DEFAULT_SYNC_RATE)]))
            return
        if self._view != STEPS:
            self._selected_step = step
            self._flash_on = True
            return
        if self.duplicate_button.is_pressed:
            if self._duplicate_source is None:
                if self._steps.get(step):
                    self._duplicate_source = step
            else:
                self._duplicate_step(self._duplicate_source, step)
            return
        if self.clear_button.is_pressed:
            self._remove_notes(step)
            return
        # Hold a step (LONG_NOTE_HOLD) and press a later one: the note lasts until
        # there. Quicker overlaps (programming fast) are separate steps.
        now = self._clock()
        pressed = set(self._pressed_steps.values())
        held = [s for s in self._held_steps if s in pressed and now - self._held_since.get(s, now) >= LONG_NOTE_HOLD]
        if held and step > held[0] and self._steps.get(held[0]):
            self._set_gate(held[0], step - held[0] + 1)
            self._edited_steps.add(held[0])
            return
        if step in self._held_steps:
            return
        self._selected_step = step
        self._held_steps.append(step)
        self._held_since[step] = now
        if self._held_notes:
            self._toggle_notes(step, list(self._held_notes))
            self._edited_steps.add(step)
        elif self._selected_note in self._step_pitches(step):
            self._pending_removal.add(step)
        else:
            self._add_notes(step, [self._selected_note])
            self._edited_steps.add(step)

    def _on_step_released(self, step):
        self._held_since.pop(step, None)
        if step in self._held_steps:
            self._held_steps.remove(step)
            if step in self._pending_removal and step not in self._edited_steps:
                self._remove_notes(step, {self._selected_note})
        self._pending_removal.discard(step)
        self._edited_steps.discard(step)

    def _on_play_pad_pressed(self, note, velocity):
        if note is None:
            return
        if self.view_buttons[PRINT_TO_CLIP].is_pressed:
            self._toggle_mute(note)
            self._mute_combo_used = True
            return
        for view in (VELOCITY, MUTATION):
            if self.view_buttons[view].is_pressed:
                self._view_button_used = True
                self._accent_sound(note, velocity, view)
                return
        if self.shift_button.is_pressed:
            logger.info('Paunchpad generator: Shift + drum pad %d (velocity %d), generator %r', note, velocity, self.generator)
        if self.shift_button.is_pressed and self.generator == 'smart':
            # Shift + drum pad: a new pattern for that sound (and it becomes the selected sound).
            self._generate_sound(note, velocity)
            if note != self._selected_note:
                self._select_note(note, playing=self._record_mode)
            return
        if self._held_steps and self._view == STEPS:
            step = self._held_steps[0]
            self._toggle_notes(step, [note])
            self._edited_steps.add(step)
            return
        if self.clear_button.is_pressed:
            # Clear + drum pad: all of that sound's notes, and all of its automation.
            # Nothing else: in record mode the press used to record a note right
            # back, and a held pad would add itself to the steps pressed with it.
            logger.info('Paunchpad: Clear + drum pad %d: its notes and automation deleted', note)
            self._remove_pitch_everywhere(note)
            self._clear_sound_automation(note)
            self._accent_bases.pop(note, None)
            self._clear_count[note] = self._clear_count.get(note, 0) + 1
            if note != self._selected_note:
                self._select_note(note, playing=self._record_mode)
            return
        self._held_notes.append(note)
        if self._record_mode:
            self._record_note(note, velocity)
            # The last pad played becomes the selected sound, so the sound controls
            # (blue - / red +) and throws tweak what you're playing.
            if note != self._selected_note:
                self._select_note(note, playing=True)
        else:
            self._select_note(note)

    def _log_note_repeat_once(self, note_repeat):
        # What Live's Note Repeat offers, to find a proper switch for the pressure handover.
        if getattr(self, '_note_repeat_logged', False):
            return
        self._note_repeat_logged = True
        try:
            attrs = [a for a in dir(note_repeat) if not a.startswith('_')]
            values = dict((a, getattr(note_repeat, a)) for a in attrs if 'aftertouch' in a or 'ramp' in a)
            logger.info('Paunchpad Note Repeat: attributes %s, before: %s', attrs, values)
        except Exception as e:
            logger.info('Paunchpad Note Repeat: could not list attributes (%s)', e)

    def _update_note_repeat(self):
        """
        Live's Note Repeat: on at the latched rate pad's rate (see REPEAT_RATES)
        while the sequencer is shown, off otherwise.
        """
        note_repeat = self._note_repeat
        if note_repeat is None:
            return
        if self._repeat_latch is not None:
            note_repeat.repeat_rate = REPEAT_RATES[self._repeat_latch - CONTROL_COLUMNS[0]]
        enabled = self._repeat_latch is not None and self.is_enabled()
        if enabled and not note_repeat.enabled:
            self._log_note_repeat_once(note_repeat)
            try:
                note_repeat.aftertouch_ramp_start = AFTERTOUCH_RAMP_START
                note_repeat.aftertouch_ramp_length = AFTERTOUCH_RAMP_LENGTH
            except (AttributeError, RuntimeError, TypeError, ValueError) as e:
                logger.info('Paunchpad: could not set the Note Repeat aftertouch ramp (%s)', e)
        if enabled != note_repeat.enabled:
            note_repeat.enabled = enabled

    # --- Throw pads (send the selected sound to a Drum Rack return chain) ----

    def _clear_sound_automation(self, note):
        rack = self._drum_rack
        pad = rack.drum_pads[note] if rack is not None else None
        chain = pad.chains[0] if liveobj_valid(pad) and pad.chains else None
        cleared = AutomationRecorder.clear(self._clip, chain_parameters(chain))
        if cleared:
            self._show_message('Paunchpad: %s: notes and %d automation(s) deleted' % (pad.name, cleared))

    def _selected_chain(self):
        rack = self._drum_rack
        pad = rack.drum_pads[self._selected_note] if rack is not None else None
        return pad.chains[0] if liveobj_valid(pad) and pad.chains else None

    def _throw_send(self, col):
        """The selected sound's send to return chain `col` (1-4), if the rack has that return chain."""
        index = col - CONTROL_COLUMNS[0]
        chain = self._selected_chain()
        sends = list(chain.mixer_device.sends) if liveobj_valid(chain) else []
        return sends[index] if index < len(sends) else None

    def _throw_level(self, send, velocity):
        # The send follows how hard you hit: velocity 40 -> about 35%, 80 -> about
        # 65%, 127 -> full (the softest hit about 5%).
        amount = (clamp(velocity, 1, 127) - 1) / 126.0
        return send.min + (send.max - send.min) * (THROW_MIN_LEVEL + (1.0 - THROW_MIN_LEVEL) * amount)

    def _explain_throw_setup(self, col):
        self._show_message('Paunchpad: add return chain %d to the Drum Rack (and route its Audio To to a Set '
                           'return) to throw sounds there' % (col - CONTROL_COLUMNS[0] + 1))

    def _start_throw(self, row, col, velocity):
        send = self._throw_send(col)
        if not liveobj_valid(send):
            self._explain_throw_setup(col)
            return
        if self._automation_record:
            self._begin_recording(send)
        else:
            self._delete_automation_played_by_hand(send)
        self._throws[(row, col)] = (send, send.value)
        send.value = self._throw_level(send, velocity)
        self._log_action('%s thrown to %s (%s)', self._sound_name(self._selected_note), send.name, parameter_display(send))
        self._record_automation(send)
        if self._automation_record:
            self._ramp_timer.start()          # keeps writing the level while held

    def _end_throw(self, row, col):
        throw = self._throws.pop((row, col), None)
        if throw is not None:
            send, value = throw
            if liveobj_valid(send):
                send.value = value
                self._record_automation(send)     # back down, from here on
                self._automation.forget(send)
                self._finish_recording(send)

    def _end_all_throws(self):
        for pad in list(self._throws):
            self._end_throw(*pad)

    def _toggle_latched_throw(self, col, velocity):
        # Shift + throw pad: the send stays on until the pad is tapped again.
        send = self._throw_send(col)
        if not liveobj_valid(send):
            self._explain_throw_setup(col)
            return
        if send in self._latched_sends:
            send.value = self._latched_sends.pop(send)
            self._log_action('throw to %s released (%s)', send.name, parameter_display(send))
            self._record_automation(send)
            self._automation.forget(send)
            self._finish_recording(send)
        else:
            if self._automation_record:
                self._begin_recording(send)
            else:
                self._delete_automation_played_by_hand(send)
            self._latched_sends[send] = send.value
            send.value = self._throw_level(send, velocity)
            self._log_action('%s thrown to %s, held (%s)', self._sound_name(self._selected_note), send.name, parameter_display(send))
            self._record_automation(send)
            if self._automation_record:
                self._ramp_timer.start()

    def _throw_color(self, row, col):
        if (row, col) in self._throws:
            return THROW_HELD_COLOR
        rack = self._drum_rack
        index = col - CONTROL_COLUMNS[0]
        return_chains = list(rack.return_chains) if rack is not None else []
        send = self._throw_send(col)
        if index >= len(return_chains) or send is None:
            return BLACK
        color = color_for_live_color(return_chains[index].color)
        if send in self._latched_sends:
            # Flashes from the script's fast timer (the Launchpad's own pulse is slow).
            return color if self._flash_on else BLACK
        return color

    def _reset_all_sends(self):
        """Shift + Micro Steps: every sound's sends (to the Drum Rack's return chains) to zero."""
        rack = self._drum_rack
        if rack is None:
            self._show_message('Paunchpad: no Drum Rack on this track, no sends to reset')
            return
        sounds = 0
        for pad in rack.drum_pads:
            if not liveobj_valid(pad) or not pad.chains:
                continue
            sounds += 1
            for chain in pad.chains:
                for send in chain.mixer_device.sends:
                    if liveobj_valid(send) and send.is_enabled:
                        send.value = send.min
        # Latched sends are now off, and held throws must not restore their old level.
        self._latched_sends = {}
        self._throws = dict((pad, (send, send.min)) for pad, (send, _) in self._throws.items())
        self._show_message('Paunchpad: all sends reset to 0 (%d sounds)' % sounds)
        self._update_leds()

    def _accent_sound(self, note, hit_velocity, view):
        """Velocity / Mutation + drum pad: new velocities / velocity ranges for that
        sound across the pattern. One tap: accents on the off-beats; a second tap
        soon after: on the down-beats. Stronger the harder the pad is hit (velocity:
        up to +-accent_max; mutation: ranges up to MAX_MUTATION)."""
        clip = self._clip
        if not liveobj_valid(clip):
            return
        now = self._clock()
        last = self._last_accent
        double = last is not None and last[:2] == (view, note) and now - last[2] <= ACCENT_DOUBLE_TAP_TIME
        mode = 'down-beat' if double else 'off-beat'
        start = self._pattern_start()
        notes = clip.get_notes_extended(note, 1, start, self._num_steps() * self.step_length)
        name = self._sound_name(note)
        if not notes:
            self._show_message('Paunchpad: %s has no notes in this pattern to accent' % name)
            return
        if view == VELOCITY:
            # The sound's usual velocity: kept from the last tap while its notes are as
            # that tap left them (so taps don't drift), else the median of its notes.
            current = tuple(sorted((n.start_time, n.velocity) for n in notes))
            kept = self._accent_bases.get(note)
            if kept is not None and kept[0] == clip and kept[2] == current:
                base = kept[1]
            else:
                velocities = sorted(n.velocity for n in notes)
                base = velocities[len(velocities) // 2]
        self._last_accent = (view, note, now)
        strength = hit_strength(hit_velocity)
        bar = 4.0 * self.song.signature_numerator / self.song.signature_denominator
        attribute = 'velocity' if view == VELOCITY else 'velocity_deviation'
        # A note that's sounding keeps its value until it ends, then gets its new one:
        # changing a note while it plays can make Live cut it (heard as a click).
        position = clip.playing_position if clip.is_playing else None
        later = {}
        values = {}
        for n in notes:
            place = accent_place(n.start_time - start, bar)
            if view == VELOCITY:
                value = accented_velocity(base, place, mode, strength, self._random, self.accent_max)
            else:
                # As the melodic sequencer's Mutation + page pad: none at weight 0, the most at 1.
                value = -float(round(MAX_MUTATION * strength * ACCENT_WEIGHTS[mode][place] * self._random.uniform(0.6, 1.0)))
            values[n.start_time] = value
            if position is not None and n.start_time <= position < n.start_time + n.duration:
                later[n.start_time] = n.start_time + n.duration - position
            else:
                setattr(n, attribute, value)
        clip.apply_note_modifications(notes)
        for start_time, beats_left in later.items():
            self._apply_later(clip, note, start_time, attribute, values[start_time],
                              beats_left * 60.0 / self.song.tempo + ACCENT_LATER_MARGIN)
        if view == VELOCITY:
            self._accent_bases[note] = (clip, base, tuple(sorted(values.items())))
        self._refresh_notes()
        again = '' if double else ' - tap again within 0.6 s for down-beat accents'
        if view == VELOCITY:
            what = 'velocities: %s accents, +-%d%%' % (mode, round(self.accent_max * strength * 100))
        else:
            ranges = [-v for v in values.values()]
            what = 'velocity ranges: %s accents, %d-%d' % (mode, min(ranges), max(ranges))
        self._show_message('Paunchpad: %s %s (hit %d)%s' % (name, what, hit_velocity, again))
        logger.info('Paunchpad %s accents: %s, %s, strength %.2f, %d notes', attribute, name, mode, strength, len(notes))

    # --- Generated patterns (Generator.py) --------------------------------

    def set_follow_selection(self, follow):
        """False: the sequencer stays on its start track (Config.py), whatever track
        the Set saved for it or gets selected."""
        self.follow_selection = follow
        if not follow:
            tracks = list(self.song.tracks)
            start = tracks[self._target_track_index] if len(tracks) > self._target_track_index else None
            if start is not None and start != self._track:
                self._locked_track = start
                self._update_target_track()
                self._select_initial_pattern()

    def locked_track(self):
        """The sequencer's track, even before it has been opened: the saved lock, or its start track."""
        tracks = list(self.song.tracks)
        if liveobj_valid(self._track) and self._track in tracks:
            return self._track
        saved = saved_lock(self.song, self._lock_key) if self.follow_selection else None
        if saved is not None and saved.has_midi_input:
            return saved
        return tracks[self._target_track_index] if len(tracks) > self._target_track_index else None

    def _drum_roles(self):
        """{note: role} ('kick', 'snare', 'closed_hat'...) of the rack's pads with a sound, from their names."""
        return drum_roles(self._drum_rack)

    def _family_steps_elsewhere(self, family, slot_index, n_steps, step_length, track=None):
        """Steps (of a clip being written, from its loop start) where a sound of
        `family` plays on the Set's other drum tracks: in their playing clip and
        in their clip on the same scene."""
        mine = track if track is not None else self._track
        hits = [h for other in drum_tracks(self.song, but=mine) for h in drum_hits(other, family, slot_index)]
        return blocked_steps(hits, 0.0, n_steps, step_length)

    def _write_generated_sound(self, clip, note, velocity, step_length, roles, slot_index=None, names=None, strength=None):
        """Replace `note`'s notes in the clip's loop with a generated pattern that
        stays off the steps of the other sounds of its family (the other hi-hats,
        snares and claps, kicks...). `names`: {note: pad name}, for a clip on
        another track than the sequencer's. Returns (description, notes)."""
        name = (names or {}).get(note) or self._sound_name(note)
        role = roles.get(note) or Generator.drum_role(name)
        track = clip.canonical_parent.canonical_parent if names is not None else None
        family = Generator.drum_family(role)
        start = clip.loop_start
        n_steps = clamp(int(round((clip.loop_end - start) / step_length)), 1, int(round(MAX_GENERATED_BEATS / step_length)))
        length = n_steps * step_length
        relatives = set(n for n, r in roles.items() if n != note and Generator.drum_family(r) == family)
        blocked = set(
            int((n.start_time - start) / step_length + TIME_EPSILON)
            for n in clip.get_notes_extended(0, 128, start, length) if n.pitch in relatives) if relatives else set()
        elsewhere = self._family_steps_elsewhere(
            family, self._pattern_index if slot_index is None else slot_index, n_steps, step_length, track)
        blocked |= elsewhere
        bar = 4.0 * self.song.signature_numerator / self.song.signature_denominator
        notes, what = Generator.generate_drums(
            role, n_steps, hit_strength(velocity) if strength is None else strength, self.creativity, self._random,
            blocked=blocked,
            steps_per_bar=max(1, int(round(bar / step_length))))
        clip.remove_notes_extended(note, 1, start, length)
        if notes:
            clip.add_new_notes(tuple(Live.Clip.MidiNoteSpecification(
                pitch=note, start_time=start + n.step * step_length, duration=n.length * step_length,
                velocity=n.velocity, mute=False, probability=n.probability, velocity_deviation=n.deviation)
                for n in notes))
        logger.info('Paunchpad generator: %s (%s), %d notes, %d steps of its family taken (%d on other drum tracks), '
                    'hit %d, creativity %.2f', name, what, len(notes), len(blocked), len(elsewhere),
                    velocity, self.creativity)
        return what, notes

    def _generate_sound(self, note, velocity):
        """Shift + drum pad: a new pattern for that sound, to its name's taste (kick,
        snare, hi-hat...); the harder the hit, the more notes and the louder."""
        if not self._ensure_clip():
            slot = self._pattern_slot()
            logger.info('Paunchpad generator: no pattern clip to write into (pattern %d, slot %s)',
                        self._pattern_index + 1, 'missing' if slot is None else 'has a clip' if slot.has_clip else 'empty')
            self._show_message('Paunchpad: no pattern clip to write into')
            return
        what, notes = self._write_generated_sound(self._clip, note, velocity, self.step_length, self._drum_roles())
        self._accent_bases.pop(note, None)
        self._refresh_notes()
        if notes:
            self._show_message('Paunchpad: %s: %s, %s (hit %d)' % (self._sound_name(note), what, Generator.describe(notes), velocity))
        else:
            self._show_message('Paunchpad: %s: %s found no free step (its family has them all)' % (self._sound_name(note), what))

    def generate_clip(self, slot, velocity, track=None, request=None):
        """Shift + clip pad in session mode: a whole new drum pattern in that clip
        (an empty slot gets a 32-step clip): a kick, a snare or clap, hi-hats, and
        more sounds the harder the hit. `track`: a Drum Rack track with no drum
        sequencer on it (else the sequencer's own). `request`: the clip's length
        from how the pad was pressed (see Generator.clip_length). True if done."""
        if self.generator != 'smart' or not liveobj_valid(slot):
            return False
        names = None
        if track is None:
            if self.locked_track() != self._track:
                self._update_target_track()       # never opened yet: find its track and Drum Rack
            track = self._track
            if not liveobj_valid(track):
                return False
        else:
            rack = find_if(lambda d: d.can_have_drum_pads, track.devices)
            names = dict((pad.note, pad.name) for pad in rack.drum_pads if liveobj_valid(pad)) if rack else {}
        slots = list(track.clip_slots)
        if slot not in slots:
            return False
        rates = self._sync_rates if track == self._track else {}
        step_length = SYNC_RATES[rates.get(slots.index(slot), DEFAULT_SYNC_RATE)]
        # The sounds first: no Drum Rack (the sequencer moved to a synth track), no new clip.
        roles = self._drum_roles() if names is None else drum_roles(find_if(lambda d: d.can_have_drum_pads, track.devices))
        if not roles:
            logger.info('Paunchpad generator: no Drum Rack sounds on "%s"', track.name)
            return False
        if slot.has_clip and (not liveobj_valid(slot.clip) or not slot.clip.is_midi_clip):
            return False
        # One kick in the Set: if another drum track already has one playing (its playing clip,
        # or its clip on this scene), this kit leaves the kick out.
        kick_on = next((other for other in drum_tracks(self.song, but=track)
                        if any(times for _, times in drum_hits(other, 'kick', slots.index(slot)))), None)
        choices = dict((n, r) for n, r in roles.items() if r != 'kick') if kick_on is not None else roles
        kit = Generator.choose_kit(choices, hit_strength(velocity), self.creativity, self._random)
        # The length: whole beats while the kit has a kick (four on the floor).
        kind = 'drum' if any(roles.get(n) == 'kick' for n in kit) else 'drum without kick'
        length = Generator.clip_length(request, kind, slot.has_clip, self._random,
                                         4.0 * self.song.signature_numerator / self.song.signature_denominator)
        if not slot.has_clip:
            slot.create_clip(length or NUM_STEPS * step_length)
        elif length:
            resize_generated_clip(slot.clip, length, 'generated drum clip, %g beats' % length)
        clip = slot.clip
        if not liveobj_valid(clip) or not clip.is_midi_clip:
            return False
        clip.remove_notes_extended(0, 128, clip.loop_start, clip.loop_end - clip.loop_start)
        parts, total = [], 0
        for note in kit:
            # Each sound of a kit a little less busy than on its own, the extras much less.
            what, notes = self._write_generated_sound(clip, note, velocity, step_length, roles, slots.index(slot), names,
                                                      Generator.kit_strength(roles[note], hit_strength(velocity)))
            if notes:
                parts.append(what)
                total += len(notes)
        self._accent_bases.clear()
        if clip == self._clip:
            self._refresh_notes()
        self._show_message('Paunchpad: new drum clip on "%s": %s - %d notes (hit %d)%s'
                           % (track.name, ', '.join(parts), total, velocity,
                              ' - no kick, "%s" has one' % kick_on.name if kick_on is not None else ''))
        return True

    def _apply_later(self, clip, pitch, start_time, attribute, value, seconds):
        cleared = self._clear_count.get(pitch, 0)
        def apply():
            if not liveobj_valid(clip) or self._clear_count.get(pitch, 0) != cleared:
                return
            notes = clip.get_notes_extended(pitch, 1, start_time - TIME_EPSILON, 2 * TIME_EPSILON)
            if len(notes):
                for n in notes:
                    setattr(n, attribute, value)
                clip.apply_note_modifications(notes)
        self._tasks.add(task.sequence(task.wait(seconds), task.run(apply)))

    def _sound_name(self, note):
        rack = self._drum_rack
        pad = rack.drum_pads[note] if rack is not None else None
        return pad.name if liveobj_valid(pad) and pad.name else 'note %d' % note

    def _log_action(self, text, *args):
        """What was just played, in Live's log (used to caption videos afterwards)."""
        track = self._track.name if liveobj_valid(self._track) else '?'
        logger.info('Paunchpad action: "%s": ' + text, track, *args)

    def _toggle_mute(self, note):
        # Mutes the Drum Rack pad itself: silent at once, shown in Live, steps kept.
        rack = self._drum_rack
        pad = rack.drum_pads[note] if rack is not None else None
        if liveobj_valid(pad):
            pad.mute = not pad.mute
            self._log_action('%s %s', self._sound_name(note), 'muted' if pad.mute else 'unmuted')

    def _is_muted(self, note):
        rack = self._drum_rack
        return rack is not None and rack.drum_pads[note].mute

    def _record_note(self, note, velocity):
        # Quantize to the nearest step, so hits slightly early still land on the beat.
        clip = self._clip
        if not liveobj_valid(clip) or not clip.is_playing:
            return
        position = (clip.playing_position - clip.loop_start) / self.step_length
        step = int(round(position)) % self._num_steps()
        if note not in self._step_pitches(step):
            self._add_notes(step, [note], velocity=float(velocity))

    def _select_note(self, note, playing=False):
        self._selected_note = note
        rack = self._drum_rack
        if rack is not None:
            pad = rack.drum_pads[note]
            if liveobj_valid(pad) and rack.view.selected_drum_pad != pad:
                rack.view.selected_drum_pad = pad
        # Always (re)appoint, so tapping the selected pad brings the blue hand back to it.
        self._appoint_sound_device()
        self._focus_sound_device()
        if playing:
            # Only the repeat pads change: re-mapping a sounding drum pad could leave its note hanging.
            self._update_repeat_pads()
        else:
            self._update_pad_modes()  # repeat pads play the selected sound

    # --- Sound controls (lower-right 4x4) ----------------------------------

    def _sound_device(self):
        """The first device in the selected drum pad's chain, e.g. its Simpler."""
        rack = self._drum_rack
        if rack is None:
            return None
        pad = rack.drum_pads[self._selected_note]
        chain = pad.chains[0] if liveobj_valid(pad) and pad.chains else None
        return chain.devices[0] if liveobj_valid(chain) and chain.devices else None

    def _appoint_sound_device(self):
        # Put Live's blue hand on the selected sound, so the controls follow it.
        device = self._sound_device()
        if liveobj_valid(device) and self.song.appointed_device != device:
            self.song.appointed_device = device

    def _focus_sound_device(self):
        """Show the selected sound's device in Live, so the controlled parameters are visible."""
        device = self._sound_device()
        if not liveobj_valid(device):
            return
        song_view = self.song.view
        try:
            if song_view.selected_track != self._track:
                song_view.selected_track = self._track
            rack_view = self._drum_rack.view
            if not rack_view.is_showing_chain_devices:
                rack_view.is_showing_chain_devices = True
            song_view.select_device(device)
            app_view = Live.Application.get_application().view
            app_view.show_view('Detail')
            app_view.show_view('Detail/DeviceChain')
        except RuntimeError as error:
            logger.info('Paunchpad: could not show %s: %s', device.name, error)

    @listens('device')
    def __on_provided_device_changed(self):
        self._stop_ramps()
        self._update_leds()

    def _controlled_device(self):
        """The selected sound's device; without a Drum Rack, whatever the blue hand is on.
        (Live keeps the blue hand on a Drum Rack that has macro mappings, so the
        sound's device is targeted directly rather than through the blue hand.)"""
        device = self._sound_device()
        if liveobj_valid(device):
            return device
        device = self._device_provider.device if self._device_provider is not None else None
        return device if liveobj_valid(device) else None

    def _controlled_parameters(self):
        device = self._controlled_device()
        if device is None:
            return []
        parameters = list(best_of_parameter_bank(device))[:NUM_CONTROLLED_PARAMETERS]
        if not any(liveobj_valid(p) for p in parameters):
            # Blue-hand names not found (e.g. renamed rack macros): use the first parameters.
            parameters = list(device.parameters)[1:1 + NUM_CONTROLLED_PARAMETERS]
        self._log_controls(device, parameters)
        return parameters

    def _log_controls(self, device, parameters):
        names = tuple(p.name if liveobj_valid(p) else None for p in parameters)
        key = (device.name, device.class_name, names)
        if key != self._logged_controls:
            self._logged_controls = key
            logger.info('Paunchpad sound controls: %s (%s) -> %s', device.name, device.class_name, list(names))

    def _controlled_parameter(self, index):
        parameters = self._controlled_parameters()
        parameter = parameters[index] if index is not None and index < len(parameters) else None
        return parameter if liveobj_valid(parameter) else None

    def _on_control_pressed(self, button, row, col):
        index, direction = self._control_for_pad(row, col)
        parameter = self._controlled_parameter(index)
        if parameter is None:
            return
        if self.clear_button.is_pressed:
            # Clear + control pad: delete this parameter's automation (the selected sound's).
            cleared = AutomationRecorder.clear(self._clip, [parameter])
            self._show_message('Paunchpad: %s automation %s' % (parameter.name, 'deleted' if cleared else 'not found in this pattern'))
            return
        if self._automation_record:
            self._begin_recording(parameter)
        else:
            self._delete_automation_played_by_hand(parameter)
        self._ramp_starts[(row, col)] = (self._sound_name(self._selected_note), parameter_display(parameter))
        self._ramps[(row, col)] = ParameterRamp(parameter, direction, button.velocity, self._clock(),
                                                   SOUND_CONTROL_MAX_SPEED)
        self._record_automation(parameter)
        self._ramp_task.restart()
        self._ramp_timer.start()

    def _tick_ramps(self):
        # Called by the fast timer and, as a fallback, by the component's tasks.
        # Ramps move by elapsed time, so extra ticks don't change the speed.
        now = self._clock()
        for ramp in list(self._ramps.values()):
            ramp.tick(now)
            self._record_automation(ramp._parameter)
        # Held and latched throws keep writing their level while recording.
        for send, _ in list(self._throws.values()):
            self._record_automation(send)
        for send in list(self._latched_sends):
            self._record_automation(send)

    def _delete_automation_played_by_hand(self, parameter):
        # Not recording: playing an automated parameter by hand takes it over, and
        # its automation is deleted.
        if AutomationRecorder.clear(self._clip, [parameter]):
            self._show_message('Paunchpad: %s played by hand: its automation is deleted' % parameter.name)

    def _all_sound_parameters(self):
        rack = self._drum_rack
        if rack is None:
            return []
        return [p for pad in rack.drum_pads if liveobj_valid(pad) and pad.chains for p in chain_parameters(pad.chains[0])]

    def _begin_recording(self, parameter):
        """A sound control or throw is touched while recording automation: get its
        envelope ready and show it in Live's clip view (or say why nothing records)."""
        clip = self._clip
        name = automation_name(parameter)
        if not liveobj_valid(clip):
            self._show_message('Paunchpad: no pattern clip to record %s automation into' % name)
            logger.info('Paunchpad automation: %s not recorded: no pattern clip', name)
            return
        self._automation.prepare(clip, parameter)
        if not clip.is_playing:
            self._show_message('Paunchpad: %s not recorded - automation records while the pattern plays (press Play)' % name)
            logger.info('Paunchpad automation: %s not recorded: the pattern clip is not playing', name)
            return
        self._show_envelope(clip, parameter)
        self._show_message('Paunchpad: recording %s automation' % name)
        logger.info('Paunchpad automation: recording %s into the pattern at beat %.2f', name, clip.playing_position)

    def _finish_recording(self, parameter):
        # Setting a parameter while it has automation makes Live override it (grey,
        # "Re-Enable Automation"), so the envelope just recorded wouldn't play back.
        # Letting go of the control hands it back to its automation.
        if not (self._automation_record and liveobj_valid(parameter)):
            return
        if AutomationRecorder.envelope(self._clip, parameter) is None:
            return
        try:
            parameter.re_enable_automation()
            logger.info('Paunchpad automation: %s recorded; its automation plays back (state %s)',
                        automation_name(parameter), getattr(parameter, 'automation_state', '?'))
        except (AttributeError, RuntimeError) as e:
            logger.info('Paunchpad automation: could not re-enable the automation of %s (%s)', automation_name(parameter), e)

    def _show_envelope(self, clip, parameter):
        # Live's clip view, on this pattern, showing this parameter's envelope.
        try:
            self.song.view.detail_clip = clip
            Live.Application.get_application().view.show_view('Detail/Clip')
            clip.view.show_envelope()
            clip.view.select_envelope_parameter(parameter)
        except (AttributeError, RuntimeError) as e:
            logger.info('Paunchpad automation: could not show the envelope of %s (%s)', automation_name(parameter), e)

    def _record_automation(self, parameter):
        if self._automation_record:
            self._automation.write(self._clip, parameter)

    def _automation_timer_needed(self):
        return bool(self._ramps) or (self._automation_record and bool(self._throws or self._latched_sends))

    @automation_button.pressed
    def automation_button(self, _):
        self._automation_record = not self._automation_record
        logger.info('Paunchpad automation: recording %s (pattern clip %s)', 'on' if self._automation_record else 'off',
                    'playing' if liveobj_valid(self._clip) and self._clip.is_playing else 'not playing')
        if self._automation_record and self.song.re_enable_automation_enabled:
            # Automation on while recording it: earlier takes left overridden play again
            # (Live's Re-Enable Automation button).
            self.song.re_enable_automation()
            logger.info('Paunchpad automation: overridden automation re-enabled')
        self._show_message('Paunchpad: record automation %s%s' % (
            'on' if self._automation_record else 'off',
            ' - sound controls and throws are recorded into the playing pattern' if self._automation_record else ''))
        if self._automation_timer_needed():
            self._ramp_timer.start()
        elif not self._ramps:
            self._ramp_timer.stop()
        self._update_leds()

    def _stop_ramps(self):
        self._ramps = {}
        self._ramp_task.kill()
        self._ramp_timer.stop()

    def disconnect(self):
        self._rainbow_timer.stop()
        self._ramp_timer.stop()
        self._flash_timer.stop()
        self._disarm_track()
        super(DrumSequencerComponent, self).disconnect()

    def _on_setting_pressed(self, row, col):
        if self._view == PATTERN_SETTINGS:
            if row == SETTINGS_ROWS[0]:
                self._set_sync_rate(col)

    # --- Per sound, per step sliders (Velocity / Probability) ---------------

    def _slider_level(self, row, col):
        return (row - SLIDER_ROWS[0]) * 4 + (col - CONTROL_COLUMNS[0]) + 1

    def _selected_step_note(self):
        """The selected sound's note on the selected step, if there is one."""
        if self._selected_step is None:
            return None
        return find_if(lambda n: n.pitch == self._selected_note, self._steps.get(self._selected_step, []))

    def _on_slider_pressed(self, row, col):
        if self._selected_step_note() is None:
            return
        level = self._slider_level(row, col)
        if self._view == MICRO_STEPS:
            if level <= MICRO_POSITIONS:
                self._move_to_micro_position(level)
            return
        if self._view == VELOCITY:
            changes = {'velocity': float(round(level * 127.0 / SLIDER_LEVELS))}
        elif self._view == PROBABILITY:
            changes = {'probability': level / float(SLIDER_LEVELS)}
        else:
            changes = {'velocity_deviation': -round((level - 1) * MAX_MUTATION / (SLIDER_LEVELS - 1))}
        self._modify_step(self._selected_step, pitch=self._selected_note, **changes)

    def _micro_position(self, note):
        """1-6: where a note sits inside its step."""
        offset = note.start_time - self._step_time(self._selected_step)
        return clamp(int(round(offset * MICRO_POSITIONS / self.step_length)) + 1, 1, MICRO_POSITIONS)

    def _move_to_micro_position(self, position):
        clip = self._clip
        note = self._selected_step_note()
        start = self._step_time(self._selected_step) + (position - 1) * self.step_length / MICRO_POSITIONS
        if note is None or not liveobj_valid(clip) or abs(note.start_time - start) < TIME_EPSILON:
            return
        clip.remove_notes_by_id([note.note_id])
        clip.add_new_notes((Live.Clip.MidiNoteSpecification(
            pitch=note.pitch, start_time=start, duration=note.duration, velocity=note.velocity,
            mute=note.mute, probability=note.probability, velocity_deviation=note.velocity_deviation),))
        self._log_action('step %d: micro position %d of %d (%s)', self._selected_step + 1, position, MICRO_POSITIONS,
                         self._sound_name(note.pitch))
        self._refresh_notes()

    def _note_level(self, note):
        if self._view == MICRO_STEPS:
            return self._micro_position(note)
        if self._view == VELOCITY:
            return int(round(note.velocity * SLIDER_LEVELS / 127.0))
        if self._view == PROBABILITY:
            return int(round(note.probability * SLIDER_LEVELS))
        return 1 + int(round(-note.velocity_deviation * (SLIDER_LEVELS - 1) / MAX_MUTATION))

    def _slider_color(self, row, col, track_color):
        note = self._selected_step_note()
        if note is None:
            return BLACK
        if self._view == MICRO_STEPS:
            level = self._slider_level(row, col)
            if level > MICRO_POSITIONS:
                return BLACK
            return MICRO_POSITION_COLOR if level == self._note_level(note) else MICRO_AVAILABLE_COLOR
        lit = self._slider_level(row, col) <= self._note_level(note)
        # Velocity in the track colour, as on the LPP MK3.
        color = {VELOCITY: track_color, PROBABILITY: PROBABILITY_COLOR}.get(self._view, MUTATION_COLOR)
        return color if lit else BLACK

    def _set_sync_rate(self, index):
        clip = self._clip
        num_steps = self._num_steps()
        self._sync_rates[self._pattern_index] = index
        if liveobj_valid(clip):
            # Keep the same number of steps at the new rate, like the LPP MK3.
            set_clip_loop_end(clip, clip.loop_start + num_steps * self.step_length,
                              'drum rate %s, %d steps' % (SYNC_RATE_NAMES[index], num_steps))
        self._refresh_notes()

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
        self._pattern_index = index
        self._update_clip()
        if slot.has_clip and not self.shift_button.is_pressed:
            slot.fire()

    @play_button.pressed
    def play_button(self, _):
        # Like the LPP MK3: Play starts the sequencer, i.e. launches the selected pattern.
        if self.song.is_playing:
            self.song.stop_playing()
            return
        slot = self._pattern_slot()
        if slot is not None and slot.has_clip:
            slot.fire()
        else:
            self.song.start_playing()

    @listens('is_playing')
    def __on_song_is_playing_changed(self):
        if self.song.is_playing:
            self._follow = True  # a new playback follows the playhead again
        self._update_leds()

    @record_button.pressed
    def record_button(self, _):
        self._record_mode = not self._record_mode
        self._update_note_repeat()
        self._update_pad_modes()
        self._update_leds()

    @prev_page_button.pressed
    def prev_page_button(self, _):
        self._set_page(self._page - 1)

    @next_page_button.pressed
    def next_page_button(self, _):
        self._set_page(self._page + 1)

    def _set_page(self, page):
        # Choosing a page by hand pins the view there; choosing the playing page follows again.
        self._page = clamp(page, 0, self._num_pages() - 1)
        playing_page = self._playhead_step // NUM_STEPS if self._playhead_step is not None else None
        self._follow = playing_page is None or self._page == playing_page
        self._reset_interaction()
        self._update_leds()

    @duplicate_button.released
    def duplicate_button(self, _):
        self._duplicate_source = None

    # --- Other buttons ----------------------------------------------------

    @view_buttons.pressed
    def view_buttons(self, button):
        if button.index == PRINT_TO_CLIP:
            self._mute_combo_used = False
        elif button.index == MICRO_STEPS and self.shift_button.is_pressed:
            self._reset_all_sends()
        elif button.index in NOTE_VIEWS:
            # Also held with a pad (Velocity + drum pad: accents): then the view stays.
            # A tap on its own opens the view (on release).
            self._view_button_used = False
        elif button.index in AVAILABLE_VIEWS:
            self._show_view(button.index)

    @view_buttons.released
    def view_buttons(self, button):
        # A tap on its own (no pads pressed meanwhile) mutes/unmutes the selected sound.
        if button.index == PRINT_TO_CLIP and not self._mute_combo_used:
            self._toggle_mute(self._selected_note)
        elif button.index in NOTE_VIEWS and not self._view_button_used and not self.shift_button.is_pressed:
            self._show_view(button.index)

    def _show_view(self, view):
        self._view = view
        self._reset_interaction()
        self._update_pad_modes()
        self._update_leds()

    def _move_base_note(self, delta):
        self._base_note = clamp(self._base_note + delta, 0, MAX_BASE_NOTE)
        self._update_pad_modes()
        self._update_leds()

    @up_button.pressed
    def up_button(self, _):
        self._move_base_note(16)

    @down_button.pressed
    def down_button(self, _):
        self._move_base_note(-16)

    @right_button.pressed
    def right_button(self, _):
        self._move_base_note(4)

    @left_button.pressed
    def left_button(self, _):
        self._move_base_note(-4)

    # --- LEDs -------------------------------------------------------------

    def _track_color(self):
        return get_midi_color_value_for_track(self._track) if liveobj_valid(self._track) else DIM

    def update(self):
        super(DrumSequencerComponent, self).update()
        self._pad_colors = {}
        self._update_pad_modes()
        self._update_leds()

    def _on_flash_timer(self):
        self._flash_on = not self._flash_on
        self._update_leds()

    def _shows_latched_throw(self):
        return any(self._throw_send(col) in self._latched_sends for col in CONTROL_COLUMNS) \
            and self._view not in NOTE_VIEWS

    def _update_flash_timer(self):
        should_flash = self.is_enabled() and (
            (self._view in NOTE_VIEWS and self._selected_step is not None) or self._shows_latched_throw())
        if should_flash != self._flash_running:
            self._flash_running = should_flash
            if should_flash:
                self._flash_on = True
                self._flash_timer.start()
            else:
                self._flash_timer.stop()

    def _update_leds(self):
        self._update_flash_timer()
        if not self.is_enabled():
            return
        track_color = self._track_color()
        for button in self.matrix:
            row, col = button.coordinate
            color = self._pad_color(row, col, track_color)
            # Only send changes, so flashing/pulsing pads keep animating.
            if self._pad_colors.get((row, col)) != color:
                self._pad_colors[(row, col)] = color
                button.color = color
        for button in self.view_buttons:
            if button.index == self._view:
                button.color = WHITE
            elif button.index == PRINT_TO_CLIP:
                button.color = MUTE_BUTTON_COLOR
            else:
                button.color = DIM if button.index in AVAILABLE_VIEWS else BLACK
        self.up_button.enabled = self._base_note < MAX_BASE_NOTE
        self.down_button.enabled = self._base_note > 0
        self.right_button.enabled = self._base_note < MAX_BASE_NOTE
        self.left_button.enabled = self._base_note > 0
        self.play_button.color = 'Transport.PlayOn' if self.song.is_playing else 'Transport.PlayOff'
        self._update_rainbow_pads()
        if self._automation_record:
            # Recording automation: Record pulses (orange, or red if notes record too).
            self.record_button.color = pulse(Rgb.RED.midi_value if self._record_mode else Rgb.ORANGE.midi_value)
        else:
            self.record_button.color = 'Recording.On' if self._record_mode else 'Recording.Off'
        self.prev_page_button.enabled = self._page > 0
        self.next_page_button.enabled = self._page < self._num_pages() - 1

    def _pad_color(self, row, col, track_color):
        role = self._pad_role(row, col)
        if role == 'step':
            return self._step_color(self._pad_step(row, col), track_color)
        if role == 'play':
            return self._play_pad_color(self._play_note(row, col), track_color)
        if role == 'setting':
            return self._setting_color(row, col)
        if role == 'slider':
            return self._slider_color(row, col, track_color)
        if role == 'pattern':
            return self._pattern_color(col)
        if role == 'control':
            return self._control_color(row, col)
        if role == 'repeat':
            if col in self._held_repeat_pads:
                return REPEAT_HELD_COLOR
            return REPEAT_LATCHED_COLOR if col == self._repeat_latch else REPEAT_COLOR
        if role == 'throw':
            return self._throw_color(row, col)
        return BLACK

    # --- Automated parameters glow (rainbow LFO) ------------------------------

    def _automated_pads(self):
        """Sound control and throw pads whose parameter has automation in the pattern."""
        pads = {}
        if not liveobj_valid(self._clip):
            return pads
        for row in range(8):
            for col in CONTROL_COLUMNS:
                if (row, col) in self._ramps or (row, col) in self._throws:
                    continue                          # held: stays white
                role = self._pad_role(row, col)
                if role == 'control':
                    parameter = self._controlled_parameter(self._control_for_pad(row, col)[0])
                elif role == 'throw':
                    parameter = self._throw_send(col)
                else:
                    continue
                if parameter is not None and AutomationRecorder.envelope(self._clip, parameter) is not None:
                    pads[(row, col)] = (row * 4 + col) / 16.0     # each pad a little out of phase
        return pads

    def _update_rainbow_pads(self):
        pads = self._automated_pads() if self.is_enabled() else {}
        for pad in set(self._rainbow_pads) - set(pads):
            self._pad_colors.pop(pad, None)          # back to its normal colour
        changed = set(pads) != set(self._rainbow_pads)
        self._rainbow_pads = pads
        if changed and self.is_enabled():
            track_color = self._track_color()
            for button in self.matrix:
                if button.coordinate not in self._pad_colors:
                    color = self._pad_color(button.coordinate[0], button.coordinate[1], track_color)
                    self._pad_colors[button.coordinate] = color
                    button.color = color
        if pads:
            self._rainbow_timer.start()
            self._on_rainbow_frame()
        else:
            self._rainbow_timer.stop()

    def _on_rainbow_frame(self):
        if not self._rainbow_pads or not self.is_enabled():
            self._rainbow_timer.stop()
            return
        now = time.time()
        specs = []
        for (row, col), phase in self._rainbow_pads.items():
            specs.extend((3, pad_note(row, col)) + rainbow_rgb(now, phase))
        self._send_midi((240, 0, 32, 41, 2, 14, 3) + tuple(specs) + (247,))

    def _control_color(self, row, col):
        index, direction = self._control_for_pad(row, col)
        if self._controlled_parameter(index) is None:
            return BLACK
        if (row, col) in self._ramps:
            return HELD_CONTROL_COLOR
        return DECREASE_COLOR if direction < 0 else INCREASE_COLOR

    def _step_color(self, step, track_color):
        notes = self._steps.get(step)
        in_range = step < self._num_steps()
        if self._view == PATTERN_SETTINGS:
            if in_range:
                # The loop's steps in the track colour, so the length reads at a glance.
                return PLAYHEAD if step == self._playhead_step else track_color
            return OUT_OF_RANGE_NOTES if notes else BLACK
        if not in_range:
            return BLACK
        if step == self._playhead_step:
            return PLAYHEAD
        if self._held_steps and self._view == STEPS:
            first = self._held_steps[0]
            if step == first:
                return Rgb.GREEN_PULSE
            if first < step < first + self._gate_length(first):
                return GATE
        # Only the selected sound's steps are shown (red if the sound is muted).
        step_color = MUTED_STEP if self._is_muted(self._selected_note) else track_color
        if self._view in NOTE_VIEWS and step == self._selected_step:
            # The selected step flashes white, alternating with its normal look.
            if self._flash_on:
                return WHITE
            return step_color if self._selected_note in self._step_pitches(step) else BLACK
        return step_color if self._selected_note in self._step_pitches(step) else BLACK

    def _play_pad_color(self, note, track_color):
        if note is None:
            return BLACK
        if self._held_steps and self._view == STEPS and note in self._step_pitches(self._held_steps[0]):
            return ASSIGNED_NOTE
        if self._is_muted(note):
            if note in self._held_notes or note in self._sounding_notes:
                return MUTED_ACTIVE  # flashes when played, showing its notes still run
            return pulse(MUTED_ACTIVE) if note == self._selected_note else MUTED_PAD
        if note in self._held_notes:
            return PRESSED_PAD
        if note in self._sounding_notes:
            return SOUNDING_PAD
        if note in self._sending:
            return SENDING_SELECTED_BLINK if note == self._selected_note else SENDING_BLINK
        if note == self._selected_note:
            return WHITE
        rack = self._drum_rack
        if rack is not None and not rack.drum_pads[note].chains:
            return BLACK
        return track_color

    def _setting_color(self, row, col):
        if self._view == PATTERN_SETTINGS:
            if row != SETTINGS_ROWS[0]:
                return BLACK
            index = self._sync_rates.get(self._pattern_index, DEFAULT_SYNC_RATE)
            return WHITE if col == index else RATE_COLOR
        return BLACK

    def _pattern_color(self, index):
        slots = self._pattern_slots()
        if index >= len(slots):
            return BLACK
        slot = slots[index]
        if not slot.has_clip:
            return pulse(DIM) if index == self._pattern_index else BLACK
        clip = slot.clip
        if clip.is_triggered and not clip.is_playing:
            return Rgb.GREEN_BLINK
        color = color_for_live_color(clip.color)
        if index == self._pattern_index:
            return pulse(color)
        return Rgb.GREEN if clip.is_playing else color
