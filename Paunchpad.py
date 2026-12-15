from __future__ import absolute_import, print_function, unicode_literals
import logging
from contextlib import contextmanager
from functools import partial
from ableton.v2.base import const, find_if, inject, listens, liveobj_valid, task
from ableton.v2.control_surface import ControlSurface, Layer
from ableton.v2.control_surface.components import (
    BackgroundComponent, SessionOverviewComponent, SessionRecordingComponent, SessionRingComponent,
    UndoRedoComponent)
from ableton.v2.control_surface.components.mixer import SimpleTrackAssigner
from ableton.v2.control_surface.mode import AddLayerMode, ModesComponent, MomentaryBehaviour, ReenterBehaviour
from novation.colors import CLIP_COLOR_TABLE, RGB_COLOR_TABLE, Rgb
from novation.fixed_length import FixedLengthComponent, FixedLengthSetting
from novation.fixed_length_recording import FixedLengthRecording
from novation.quantization import QuantizationComponent
from novation.session_navigation import SessionNavigationComponent
from novation.simple_device import SimpleDeviceParameterComponent
from novation.simple_device_navigation import SimpleDeviceNavigationComponent
from .Session import SessionComponent
from Launchpad_Pro_MK3.transport import TransportComponent

from .ActionLog import TICK, ActionLog
from .Elements import Elements, SESSION_HEIGHT, SESSION_WIDTH
from .Mixer import ChannelStripComponent, MixerComponent, TrackSelectOnlyComponent
from .Sequencer import ACCENT_MAX, DrumSequencerComponent
from .Melodic import NOTE_NAMES, KeySettings, MelodicSequencerComponent, transpose_clip_key
from .Custom import CustomModeComponent
from .Lfo import DB_CEILING, DB_SWING, SWING_PERCENT, LfoModeComponent
from .NoteMode import NoteModeComponent
from .Skin import make_skin
from .TopRow import KINDS, read_top_row

logger = logging.getLogger(__name__)


def _config():
    """Config.py, read again on every load. `from . import Config` would hand back
    the copy the package keeps as an attribute since Live started (the package's
    __init__ only drops the modules from sys.modules), so changes to Config.py
    were ignored until Live was restarted."""
    import importlib, sys
    override = getattr(sys.modules.get(__package__), 'CONFIG_MODULE_FOR_TESTS', None)
    if override is not None:
        return override         # the offline tests change settings in memory
    name = __package__ + '.Config'
    sys.modules.pop(name, None)
    return importlib.import_module(name)


def _files_modified():
    """Newest modification time of the script's files, to tell in Log.txt which code is running."""
    import glob, os, time
    newest = max(os.path.getmtime(f) for f in glob.glob(os.path.join(os.path.dirname(__file__), '*.py')))
    return time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(newest))

SYSEX_HEADER = (240, 0, 32, 41, 2, 14)
SYSEX_PROGRAMMER_MODE = SYSEX_HEADER + (14, 1, 247)
SYSEX_LIVE_MODE = SYSEX_HEADER + (14, 0, 247)
PROGRAMMER_MODE_DELAY = 0.3
GRID_MIXER_MODES = ('volume', 'pan', 'sends', 'device')
# Which mode each top-row button opens is set in Config.py (see TopRow.py).
# Colours of modes opened with Shift + a button: they share the button (and its
# LED) with the button's own mode, so it's lit in their colour while they're on.
SHIFT_MODE_COLORS = {'note_mode': Rgb.PURPLE.midi_value, 'custom_controls': Rgb.BLUE.midi_value,
                     'lfo_controls': Rgb.AMBER.midi_value}


class Paunchpad(ControlSurface):
    """
    Launchpad Pro MK3 in programmer mode, recreating the stock Session mode:
    clip launching, overview, mixer modes on the bottom row, software faders
    on the grid, and the Shift functions of the stock script. The other top-row
    buttons open the modes Config.py puts on them: drum and melodic sequencers,
    Note mode and Custom mode.
    """

    def __init__(self, *a, **k):
        super(Paunchpad, self).__init__(*a, **k)
        self._element_injector = inject(element_container=const(None)).everywhere()
        self._read_config()
        with self.component_guard():
            self._elements = Elements(make_skin(a.mode for a in self._assignments))
        self._element_injector = inject(element_container=const(self._elements)).everywhere()
        with self.component_guard():
            self._create_components()
        if self._config_flag('LOG_ACTIONS', True):
            self._action_log = ActionLog(self)
            self._tasks.add(task.loop(task.sequence(task.wait(TICK), task.run(self._action_log.tick))))
        logger.info('Paunchpad: loaded (files modified %s)', _files_modified())

    # --- Live's log (ActionLog.py): what was pressed and what was shown -----

    _action_log = None

    def show_message(self, message):
        super(Paunchpad, self).show_message(message)
        if self._action_log is not None:
            self._action_log.message(message)

    def process_midi_bytes(self, midi_bytes, midi_processor):
        if self._action_log is not None and len(midi_bytes) == 3 and midi_bytes[0] & 0xF0 in (0x80, 0x90, 0xB0):
            element = self.get_recipient_for_nonsysex_midi_message(midi_bytes)
            self._action_log.midi(getattr(element, 'name', None) or 'midi %d %d' % tuple(midi_bytes[:2]), midi_bytes[2],
                                  midi_bytes[0] & 0xF0 == 0x80)
        super(Paunchpad, self).process_midi_bytes(midi_bytes, midi_processor)

    def _read_config(self):
        """Config.py: which mode each top-row button opens. Mistakes are skipped
        and explained in Log.txt; if the file can't be read, the defaults apply."""
        import importlib
        TopRow = importlib.import_module(__package__ + '.TopRow')   # not `from . import` (see _config)
        import sys
        # The offline tests set this on the package to try other layouts.
        override = getattr(sys.modules.get(__package__), 'CONFIG_FOR_TESTS', None)
        try:
            if override is not None:
                top_row, start_tracks = override
            else:
                Config = _config()
                top_row, start_tracks = getattr(Config, 'BUTTONS', None), getattr(Config, 'START_TRACKS', {})
                if top_row is None:
                    top_row = Config.TOP_ROW      # the earlier (press, Shift + press) format
        except Exception as e:
            logger.warning('Paunchpad config: could not read Config.py (%s), using the default buttons', e)
            top_row, start_tracks = TopRow.DEFAULT_TOP_ROW, TopRow.DEFAULT_START_TRACKS
        problems = []
        if isinstance(top_row, dict) and not any(isinstance(v, (tuple, list)) for v in top_row.values()):
            top_row, problems = TopRow.buttons_to_top_row(top_row)     # BUTTONS: one line per button
        self._assignments, more = read_top_row(top_row, start_tracks)
        problems += more
        for problem in problems:
            logger.warning('Paunchpad config: %s (skipped)', problem)
        self._sequencer_modes = tuple(a.mode for a in self._assignments if a.kind in KINDS)
        # ◀ ▶ opening modes (Config.py): what they did moves to Shift + ◀ ▶ everywhere.
        self._arrows_freed = any(a.element in ('left_button', 'right_button') for a in self._assignments)
        # Main modes that use the whole grid, so they exclude the grid faders.
        self._grid_main_modes = self._sequencer_modes + ('custom_controls', 'lfo_controls', 'note_mode')
        self._shift_mode_buttons = dict(
            (a.mode, (a.element, SHIFT_MODE_COLORS.get(a.mode, Rgb.WHITE.midi_value)))
            for a in self._assignments if a.shifted)

    def _arrow(self, name):
        """The element for 'left' / 'right': the arrow itself, or Shift + the arrow when
        Config.py puts modes on the arrows."""
        return '%s_button%s' % (name, '_with_shift' if self._arrows_freed else '')

    @contextmanager
    def _component_guard(self):
        with super(Paunchpad, self)._component_guard():
            with self._element_injector:
                yield

    # --- Programmer mode -------------------------------------------------

    def port_settings_changed(self):
        super(Paunchpad, self).port_settings_changed()
        self._tasks.add(task.sequence(
            task.wait(PROGRAMMER_MODE_DELAY), task.run(self._enter_programmer_mode)))

    def _enter_programmer_mode(self):
        self._send_midi(SYSEX_PROGRAMMER_MODE)
        # Switching layout clears the LEDs, so redraw everything afterwards.
        self.refresh_state()

    def disconnect(self):
        if self._action_log is not None:
            self._action_log.disconnect()
            self._action_log = None
        self._send_midi(SYSEX_LIVE_MODE)
        super(Paunchpad, self).disconnect()

    # --- Components ------------------------------------------------------

    def _create_components(self):
        self._create_background()
        self._create_quantization()
        self._create_fixed_length()
        with inject(
                fixed_length_recording=const(self._fixed_length_recording),
                quantization_component=const(self._quantization)).everywhere():
            self._create_session()
        self._create_session_navigation()
        self._create_session_overview()
        self._create_session_recording()
        self._create_mixer()
        self._create_transport()
        self._create_undo_redo()
        self._create_device_components()
        self._create_session_modes()
        self._create_mixer_modes()
        self._create_sequencers()
        self._create_custom_mode()
        self._create_lfo_mode()
        # A Custom mode pad on a control an LFO moves: it moves where the LFO swings around.
        self._custom._centre_for = self._lfo.centre_for
        self._lfo._custom_links = lambda: self._custom._links[0]
        self._custom._lfo_links = lambda: self._lfo._links[0]
        self._create_note_mode()
        self._create_main_modes()

    def _create_background(self):
        # Swallows buttons that have no function (and Shift combos with none),
        # so they stay dark and don't fall through to the unshifted function.
        self._background = BackgroundComponent(
            name='Background',
            is_enabled=False,
            add_nop_listeners=True,
            layer=Layer(
                clear_button='clear_button',
                duplicate_button='duplicate_button',
                quantize_button='quantize_button',
                scene_launch_buttons='scene_launch_buttons',
                priority=-1) + Layer(
                track_select_buttons_with_shift='track_select_buttons_with_shift',
                up_button_with_shift='up_button_with_shift',
                down_button_with_shift='down_button_with_shift',
                left_button_with_shift='left_button_with_shift',
                right_button_with_shift='right_button_with_shift',
                clear_button_with_shift='clear_button_with_shift',
                fixed_length_button_with_shift='fixed_length_button_with_shift',
                volume_button_with_shift='volume_button_with_shift',
                pan_button_with_shift='pan_button_with_shift',
                device_button_with_shift='device_button_with_shift',
                stop_clip_button_with_shift='stop_clip_button_with_shift'))
        self._background.set_enabled(True)

    def _create_quantization(self):
        self._quantization = QuantizationComponent(
            name='Quantization',
            is_enabled=False,
            layer=Layer(quantization_toggle_button='quantize_button_with_shift'))
        self._quantization.set_enabled(True)

    def _create_fixed_length(self):
        self._fixed_length_setting = FixedLengthSetting()
        self._fixed_length_recording = FixedLengthRecording(
            song=self.song, fixed_length_setting=self._fixed_length_setting)
        self._fixed_length = FixedLengthComponent(
            fixed_length_setting=self._fixed_length_setting,
            name='Fixed_Length',
            is_enabled=False,
            layer=Layer(fixed_length_button='fixed_length_button'))
        self._fixed_length.settings_component.layer = Layer(length_option_buttons='track_select_buttons')
        self._fixed_length.set_enabled(True)

    def _create_session(self):
        self._session_ring = SessionRingComponent(
            name='Session_Ring', num_tracks=SESSION_WIDTH, num_scenes=SESSION_HEIGHT)
        # Shift / Clear / Duplicate / Quantize held + pad: select / delete /
        # duplicate / quantize the clip. Shift+Duplicate held + pad: double loop.
        self._session = SessionComponent(
            name='Session',
            session_ring=self._session_ring,
            is_enabled=False,
            layer=Layer(
                clip_launch_buttons='clip_launch_matrix',
                scene_launch_buttons='scene_launch_buttons',
                managed_select_button='shift_button',
                managed_delete_button='clear_button',
                managed_duplicate_button='duplicate_button',
                managed_quantize_button='quantize_button',
                managed_double_button='duplicate_button_with_shift'))
        self._session.set_rgb_mode(CLIP_COLOR_TABLE, RGB_COLOR_TABLE)
        # Shift + pad also writes a new pattern into the clip (see _generate_in_slot).
        for scene in range(SESSION_HEIGHT):
            for track in range(SESSION_WIDTH):
                slot = self._session.scene(scene).clip_slot(track)
                slot.on_generate = self._generate_in_slot
                slot.show_message = lambda text: self.show_message(text)
        self._session.set_enabled(True)

    def _create_session_navigation(self):
        self._session_navigation = SessionNavigationComponent(
            name='Session_Navigation',
            session_ring=self._session_ring,
            is_enabled=False,
            layer=Layer(
                up_button='up_button',
                down_button='down_button',
                left_button=self._arrow('left'),
                right_button=self._arrow('right')))
        self._session_navigation.set_enabled(True)

    def _create_session_overview(self):
        self._session_overview = SessionOverviewComponent(
            name='Session_Overview',
            is_enabled=False,
            session_ring=self._session_ring,
            enable_skinning=True,
            layer=Layer(button_matrix='clip_launch_matrix'))

    def _create_session_recording(self):
        self._session_recording = SessionRecordingComponent(
            name='Session_Recording',
            is_enabled=False,
            layer=Layer(record_button='record_button'))
        self._session_recording.set_enabled(True)

    def _create_mixer(self):
        self._mixer = MixerComponent(
            name='Mixer',
            auto_name=True,
            tracks_provider=self._session_ring,
            track_assigner=SimpleTrackAssigner(),
            invert_mute_feedback=True,
            show_message=self.show_message,
            channel_strip_component_type=ChannelStripComponent)
        for strip in self._mixer._channel_strips:
            strip.on_select_pressed = self._track_button_pressed
            strip.has_sequencer = self._track_button_opens
        self._track_select_only = TrackSelectOnlyComponent(
            name='Track_Select_Only', is_enabled=False, tracks_provider=self._session_ring)
        self._track_select_only.set_enabled(True)

    def _create_transport(self):
        self._transport = TransportComponent(
            name='Transport',
            is_enabled=False,
            layer=Layer(
                play_button='play_button',
                continue_playing_button='play_button_with_shift',
                metronome_button='solo_button_with_shift',
                capture_midi_button='record_button_with_shift',
                tap_tempo_button='sends_button_with_shift'))
        self._transport.tap_tempo_button.color = 'Transport.TapTempo'
        self._transport.set_enabled(True)

    def _create_undo_redo(self):
        self._undo_redo = UndoRedoComponent(
            name='Undo_Redo',
            is_enabled=False,
            layer=Layer(undo_button='record_arm_button_with_shift', redo_button='mute_button_with_shift'))
        self._undo_redo.undo_button.color = 'Action.Undo'
        self._undo_redo.undo_button.pressed_color = 'Action.UndoPressed'
        self._undo_redo.redo_button.color = 'Action.Redo'
        self._undo_redo.redo_button.pressed_color = 'Action.RedoPressed'
        self._undo_redo.set_enabled(True)

    def _create_device_components(self):
        self._device_parameters = SimpleDeviceParameterComponent(
            name='Device_Parameters',
            device_bank_registry=self._device_bank_registry,
            toggle_lock=self.toggle_lock,
            use_parameter_banks=True)
        self._device_navigation = SimpleDeviceNavigationComponent(name='Device_Navigation')

    def _create_session_modes(self):
        # Hold Session to show the session overview (pads jump the ring, arrows page by 8).
        self._session_modes = ModesComponent(
            name='Session_Modes',
            is_enabled=False,
            enable_skinning=True)
        self._session_modes.add_mode('launch', None)
        self._session_modes.add_mode(
            'overview',
            (self._session_overview,
             AddLayerMode(self._session_navigation, Layer(
                 page_up_button='up_button',
                 page_down_button='down_button',
                 page_left_button=self._arrow('left'),
                 page_right_button=self._arrow('right')))),
            behaviour=MomentaryBehaviour())
        self._session_modes.selected_mode = 'launch'

    def _create_mixer_modes(self):
        # Bottom row selects what the track buttons (arm/mute/solo/stop) or the
        # grid (volume/pan/sends/device faders) do. Pressing the lit mode
        # button again returns to track selection.
        self._mixer_modes = ModesComponent(
            name='Mixer_Modes',
            is_enabled=False,
            enable_skinning=True,
            layer=Layer(
                arm_button='record_arm_button',
                mute_button='mute_button',
                solo_button='solo_button',
                volume_button='volume_button',
                pan_button='pan_button',
                sends_button='sends_button',
                device_button='device_button',
                stop_button='stop_clip_button'))
        back_to_track_select = ReenterBehaviour(
            on_reenter=partial(setattr, self._mixer_modes, 'selected_mode', 'track_select'))
        track_select = (AddLayerMode(self._mixer, Layer(track_select_buttons='track_select_buttons')),
                        AddLayerMode(self._track_select_only, Layer(buttons='track_select_buttons_with_shift')))

        self._mixer_modes.add_mode('track_select', track_select)
        for name, component in (('arm', self._mixer),
                                ('mute', self._mixer),
                                ('solo', self._mixer),
                                ('stop', self._session)):
            control = 'stop_track_clip_buttons' if name == 'stop' else '{}_buttons'.format(name)
            self._mixer_modes.add_mode(
                name,
                AddLayerMode(component, Layer(**{control: 'track_select_buttons'})),
                behaviour=back_to_track_select)

        self._mixer_modes.add_mode(
            'volume',
            (track_select, AddLayerMode(self._mixer, Layer(volume_controls='volume_faders'))),
            behaviour=back_to_track_select)
        self._mixer_modes.add_mode(
            'pan',
            (track_select, AddLayerMode(self._mixer, Layer(pan_controls='pan_faders'))),
            behaviour=back_to_track_select)
        self._mixer_modes.add_mode(
            'sends',
            (track_select, AddLayerMode(self._mixer, Layer(
                send_controls='send_faders', send_select_buttons='scene_launch_buttons',
                send_reset_buttons='scene_launch_buttons_with_shift'))),
            behaviour=back_to_track_select)
        self._mixer_modes.add_mode(
            'device',
            (track_select,
             AddLayerMode(self._background, Layer(up_button='up_button', down_button='down_button')),
             # The plain arrows move between devices, even when Config.py puts modes on
             # them (drum A / B): the layer outranks the mode buttons while Device is on.
             AddLayerMode(self._device_navigation, Layer(prev_button='left_button', next_button='right_button', priority=1)),
             AddLayerMode(self._device_parameters, Layer(
                 parameter_controls='device_faders', bank_select_buttons='scene_launch_buttons'))),
            behaviour=back_to_track_select)

        self._mixer_modes.selected_mode = 'track_select'
        self._mixer_modes.set_enabled(True)

    def _create_sequencers(self):
        # One sequencer per 'drum ...' / 'melodic ...' mode in Config.py.
        self._drum_sequencers = dict(
            (a.mode, self._create_drum_sequencer(a.mode, a.start_track if a.start_track is not None else 0))
            for a in self._assignments if a.kind == 'drum')
        self._key_settings = KeySettings(self.song, default=self._config_flag('SHARED_KEY', True))
        self._melodic_sequencers = dict(
            (a.mode, self._create_melodic_sequencer(a.mode, a.start_track))
            for a in self._assignments if a.kind == 'melodic')
        # Drum A and melodic A (or the first of each kind), kept under these names
        # for convenience (and the tests).
        self._sequencer = self._drum_sequencers.get('note') or next(iter(self._drum_sequencers.values()), None)
        self._melodic = self._melodic_sequencers.get('custom') or next(iter(self._melodic_sequencers.values()), None)
        self._key_clip = self.song.view.detail_clip   # the clip shown at the last key sync
        self._key_notified = False
        self._key_sync_task = self._tasks.add(task.run(self._sync_shared_key))
        self._key_sync_task.kill()
        self.__on_detail_clip_changed.subject = self.song.view
        for listener in (self.__on_root_note_changed, self.__on_scale_name_changed, self.__on_scale_mode_changed):
            try:
                listener.subject = self.song
            except Exception:
                pass  # Live without song scales

    def _create_drum_sequencer(self, mode, track_index):
        sequencer = DrumSequencerComponent(
            name='Drum_Sequencer_%s' % mode.title(),
            is_enabled=False,
            target_track_index=track_index,
            lock_key=mode,
            send_midi=self._send_midi,
            note_repeat=self._c_instance.note_repeat,
            layer=Layer(
                matrix='clip_launch_matrix',
                view_buttons='scene_launch_buttons',
                up_button='up_button',
                down_button='down_button',
                left_button=self._arrow('left'),
                right_button=self._arrow('right'),
                clear_button='clear_button',
                duplicate_button='duplicate_button',
                shift_button='shift_button',
                play_button='play_button',
                record_button='record_button',
                automation_button='record_button_with_shift',
                # Pages of long loops: Shift + ◀ ▶, or Shift + ▲ ▼ when the arrows open modes.
                prev_page_button='up_button_with_shift' if self._arrows_freed else 'left_button_with_shift',
                next_page_button='down_button_with_shift' if self._arrows_freed else 'right_button_with_shift'))
        sequencer.accent_max = self._config_number('VELOCITY_ACCENT_PERCENT', ACCENT_MAX * 100, 0.0, 100.0) / 100.0
        sequencer.generator = self._generator_for(mode, 'drum')
        sequencer.set_follow_selection(self._config_flag('SEQUENCERS_FOLLOW_SELECTION', True))
        logger.info('Paunchpad generator: %s -> %r', mode, sequencer.generator)
        sequencer.creativity = self._config_number('CREATIVITY', 0.5, 0.0, 1.0)
        return sequencer

    def _create_melodic_sequencer(self, mode, track_index):
        sequencer = MelodicSequencerComponent(
            name='Melodic_Sequencer_%s' % mode.title(),
            is_enabled=False,
            default_track_index=track_index,
            lock_key=mode,
            on_key_changed=self._transpose_melodic_clips,
            key_settings=self._key_settings,
            layer=Layer(
                matrix='clip_launch_matrix',
                view_buttons='scene_launch_buttons',
                up_button='up_button',
                down_button='down_button',
                octave_up_button='up_button_with_shift',
                octave_down_button='down_button_with_shift',
                left_button=self._arrow('left'),
                right_button=self._arrow('right'),
                clear_button='clear_button',
                duplicate_button='duplicate_button',
                shift_button='shift_button',
                play_button='play_button'))
        sequencer.accent_max = self._config_number('VELOCITY_ACCENT_PERCENT', ACCENT_MAX * 100, 0.0, 100.0) / 100.0
        sequencer.generator = self._generator_for(mode, 'melodic')
        sequencer.set_follow_selection(self._config_flag('SEQUENCERS_FOLLOW_SELECTION', True))
        logger.info('Paunchpad generator: %s -> %r, creativity %.2f', mode, sequencer.generator,
                    self._config_number('CREATIVITY', 0.5, 0.0, 1.0))
        sequencer.creativity = self._config_number('CREATIVITY', 0.5, 0.0, 1.0)
        return sequencer

    def _generator_for(self, mode, kind):
        """Config.GENERATORS: what Shift + pad writes for a sequencer. Drum
        sequencers: 'smart' or None (Shift + drum pad does nothing more than
        select). Melodic sequencers: 'bass', 'melody', 'wild' or 'random' (None too).
        Without the setting, everything is as before it existed."""
        default = None if kind == 'drum' else 'random'
        allowed = ('smart',) if kind == 'drum' else ('bass', 'melody', 'wild', 'random')
        try:
            Config = _config()
            generators = getattr(Config, 'GENERATORS', {})
        except Exception:
            return default
        if not isinstance(generators, dict):
            logger.warning('Paunchpad config: GENERATORS must be a list in { }, like the one Paunchpad ships with (skipped)')
            return default
        from .TopRow import _mode_name
        label = next((a.label for a in self._assignments if a.mode == mode), mode)
        for key, value in generators.items():
            if _mode_name(' '.join(str(key).lower().split())) != mode:
                continue
            if value is None:
                return default
            name = ' '.join(str(value).lower().split())
            if name not in allowed:
                logger.warning('Paunchpad config: GENERATORS: %r is not a generator for %s (use %s or None) (skipped)',
                               value, label, ', '.join(repr(a) for a in allowed))
                return default
            return name
        return default

    def _generate_in_slot(self, slot, velocity, request=None):
        """Session mode, Shift + clip pad: the sequencer on that clip's track writes
        a new pattern into it (a drum pattern, a bass line or a melody, as set in
        Config.GENERATORS). Tracks without such a sequencer: the slot is selected,
        as before. `request`: the clip's length, from how long the pad was held or
        a double press (see Generator.clip_length)."""
        track = getattr(slot, 'canonical_parent', None)
        if not liveobj_valid(track):
            logger.info('Paunchpad generator: Shift + clip pad, but the slot has no track')
            return False
        tried, owned = [], False
        for mode, sequencer in list(self._drum_sequencers.items()) + list(self._melodic_sequencers.items()):
            try:
                locked = sequencer.locked_track()
                tried.append('%s on %s (%r)' % (mode, locked.name if liveobj_valid(locked) else '-', sequencer.generator))
                if locked == track:
                    owned = owned or sequencer in self._melodic_sequencers.values()
                    if sequencer.generate_clip(slot, velocity, request=request):
                        return True
                    logger.info('Paunchpad generator: %s is on "%s" but wrote nothing (generator %r)',
                                mode, track.name, sequencer.generator)
            except Exception as e:      # never let a generator break the session grid
                logger.warning('Paunchpad generator: could not write a pattern (%s)', e, exc_info=True)
        # No sequencer on that track, but a Drum Rack: a drum sequencer writes the pattern anyway.
        if find_if(lambda d: d.can_have_drum_pads, track.devices) is not None:
            for sequencer in self._drum_sequencers.values():
                if sequencer.generator == 'smart':
                    try:
                        if sequencer.generate_clip(slot, velocity, track=track, request=request):
                            return True
                    except Exception as e:
                        logger.warning('Paunchpad generator: could not write a pattern (%s)', e, exc_info=True)
                    break
        elif track.has_midi_input and self._melodic_sequencers and not owned:
            # Another MIDI track: a bass line or a melody, in Live's key (see _track_generator).
            style = self._track_generator(track)
            if style is not None:
                try:
                    if next(iter(self._melodic_sequencers.values())).generate_clip_elsewhere(slot, velocity, style, request=request):
                        return True
                except Exception as e:
                    logger.warning('Paunchpad generator: could not write a pattern (%s)', e, exc_info=True)
        logger.info('Paunchpad generator: Shift + clip pad on "%s" (velocity %d): no sequencer there; sequencers: %s',
                    track.name, velocity, ', '.join(tried))
        return False

    # --- The buttons below the pads: open the sequencer on a track ----------
    # In Session mode and in the sequencers, while they select tracks (no Record
    # Arm / Mute / Solo / Stop Clip, nor Volume / Pan / Sends; Device is fine), the button of a track with a
    # sequencer selects it and opens that sequencer. Shift + the button: only
    # selects the track (to stay in Session mode).

    def _sequencer_buttons_on(self):
        modes = getattr(self, '_main_modes', None)
        mixer_modes = getattr(self, '_mixer_modes', None)
        # Device mode too (opening a sequencer leaves it; Shift + button selects, staying in it).
        return (modes is not None and mixer_modes is not None and mixer_modes.selected_mode in ('track_select', 'device')
                and (modes.selected_mode == 'session' or modes.selected_mode in self._sequencer_modes))

    def _sequencer_on_track(self, track):
        """The mode of the sequencer on `track` (the one shown first, then the
        top row's order), or None."""
        shown = self._main_modes.selected_mode
        sequencers = dict(list(self._drum_sequencers.items()) + list(self._melodic_sequencers.items()))
        order = [shown] + [m for m in self._sequencer_modes if m != shown]
        for mode in order:
            sequencer = sequencers.get(mode)
            try:
                if sequencer is not None and sequencer.locked_track() == track:
                    return mode
            except Exception as e:      # never let a lookup break the buttons
                logger.warning('Paunchpad track buttons: %s', e)
        return None

    def _track_button_opens(self, track):
        return self._sequencer_buttons_on() and self._sequencer_on_track(track) is not None

    def _track_button_pressed(self, track):
        """A button below the pads: True if it opened a sequencer (else it selects
        the track, as the stock button does)."""
        if not self._sequencer_buttons_on():
            return False
        mode = self._sequencer_on_track(track)
        if mode is None:
            return False
        if self._elements.shift_button.is_pressed():
            return False                # Shift + the button: only select the track
        if self._main_modes.selected_mode != mode:
            self._main_modes.selected_mode = mode
            logger.info('Paunchpad track buttons: "%s" -> %s', track.name, mode)
        return True

    def _update_track_buttons(self):
        mixer = getattr(self, '_mixer', None)
        if mixer is not None:
            mixer.update_select_buttons()

    def _track_generator(self, track):
        """What Shift + clip pad writes on a MIDI track with no sequencer:
        Config.TRACK_GENERATORS by track number (1 = the first) or name, else
        'bass' if the name says so (bass, sub, acid, 303), else 'melody'."""
        tracks = list(self.song.tracks)
        number = tracks.index(track) + 1 if track in tracks else None
        try:
            settings = getattr(_config(), 'TRACK_GENERATORS', {}) or {}
        except Exception:
            settings = {}
        if isinstance(settings, dict):
            for key, value in settings.items():
                if key == number or (isinstance(key, str) and key.strip().lower() == track.name.strip().lower()):
                    if value is None:
                        return None
                    name = ' '.join(str(value).lower().split())
                    if name in ('bass', 'melody', 'wild'):
                        return name
                    logger.warning('Paunchpad config: TRACK_GENERATORS: %r for %r is not bass, melody, wild or None '
                                   '(skipped)', value, key)
        else:
            logger.warning('Paunchpad config: TRACK_GENERATORS must be a list in { } (skipped)')
        import re
        words = re.findall(r'[a-z0-9]+', track.name.lower())
        if any(w in ('bass', 'sub', 'acid', '303', 'tb303') or w.startswith('bass') for w in words) or 'bass' in track.name.lower():
            return 'bass'
        return 'melody'

    def _create_custom_mode(self):
        self._custom = CustomModeComponent(
            name='Custom_Mode',
            is_enabled=False,
            send_midi=self._send_midi,
            layer=Layer(
                matrix='clip_launch_matrix',
                row_buttons='scene_launch_buttons',
                column_buttons='track_select_buttons',
                shift_column_buttons='track_select_buttons_with_shift',
                up_button='up_button',
                down_button='down_button',
                shift_up_button='up_button_with_shift',
                shift_down_button='down_button_with_shift',
                clear_button='clear_button',
                duplicate_button='duplicate_button',
                quantize_button='quantize_button',
                shift_button='shift_button'))

    def _create_lfo_mode(self):
        self._lfo = LfoModeComponent(
            name='Lfo_Mode',
            is_enabled=False,
            send_midi=self._send_midi,
            db_swing=self._config_number('LFO_DB_SWING', DB_SWING, 0.0, 60.0),
            db_ceiling=self._config_number('LFO_DB_CEILING', DB_CEILING, -70.0, 6.0),
            swing_percent=self._config_number('LFO_SWING_PERCENT', SWING_PERCENT, 0.0, 100.0),
            layer=Layer(
                matrix='clip_launch_matrix',
                row_buttons='scene_launch_buttons',
                column_buttons='track_select_buttons',
                shift_column_buttons='track_select_buttons_with_shift',
                up_button='up_button',
                down_button='down_button',
                shift_up_button='up_button_with_shift',
                shift_down_button='down_button_with_shift',
                clear_button='clear_button',
                duplicate_button='duplicate_button',
                quantize_button='quantize_button',
                shift_button='shift_button',
                shape_buttons='mixer_mode_buttons'))

    def _config_flag(self, name, default):
        """True / False from Config.py; anything else is explained in Log.txt and the default is used."""
        try:
            Config = _config()
            value = getattr(Config, name, default)
        except Exception:
            return default
        if not isinstance(value, bool):
            logger.warning('Paunchpad config: %s must be True or False (using %s)', name, default)
            return default
        return value

    def _config_number(self, name, default, low, high):
        """A number from Config.py (LFO swings and ceiling, velocity accents);
        mistakes are explained in Log.txt and the default is used."""
        try:
            Config = _config()
            value = getattr(Config, name, default)
        except Exception:
            return default
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
            logger.warning('Paunchpad config: %s must be a number from %s to %s (using %s)', name, low, high, default)
            return default
        return float(value)

    def _create_note_mode(self):
        self._note_mode = NoteModeComponent(
            name='Note_Mode',
            is_enabled=False,
            layer=Layer(
                matrix='clip_launch_matrix',
                up_button='up_button',
                down_button='down_button',
                left_button=self._arrow('left'),
                right_button=self._arrow('right')))

    def _transpose_melodic_clips(self, old_root, old_scale, new_root, new_scale, only=None):
        """The key was changed in a melodic sequencer: move the notes to the new key.
        Shared key: the clip playing on every MIDI track without a Drum Rack (the
        melodic sequencers' tracks, and the others: a melody generated in Session
        mode moves too), plus the clip each melodic sequencer shows when its track
        plays nothing (Live stopped). Own key: only that sequencer's clip."""
        clips, names = [], []

        def add(clip, track):
            if liveobj_valid(clip) and clip.is_midi_clip and clip not in clips:
                clips.append(clip)
                names.append(track.name)

        def playing_clip(track):
            index = track.playing_slot_index if liveobj_valid(track) else -1
            slots = list(track.clip_slots) if liveobj_valid(track) else []
            return slots[index].clip if 0 <= index < len(slots) and slots[index].has_clip else None

        sequencers = [only] if only is not None else list(self._melodic_sequencers.values())
        for sequencer in sequencers:
            track = sequencer.locked_track()   # also for sequencers not opened yet
            if not liveobj_valid(track):
                continue
            clip = playing_clip(track)
            add(clip if clip is not None else sequencer._clip, track)
        if only is None:
            for track in self.song.tracks:
                if (liveobj_valid(track) and track.has_midi_input
                        and find_if(lambda d: d.can_have_drum_pads, track.devices) is None):
                    add(playing_clip(track), track)
        anchor = self._key_anchor(old_root)
        moved = sum(transpose_clip_key(clip, old_root, old_scale, new_root, new_scale, anchor) for clip in clips)
        logger.info('Paunchpad key: root %s -> %s, scale %s -> %s: %d clip(s) (%s), %d notes moved',
                    old_root, new_root, list(old_scale), list(new_scale), len(clips), ', '.join(names), moved)
        # The sequencer shows this with the new key, in one message.
        return '%d clip(s) moved (%d notes): %s' % (len(clips), moved, ', '.join(names)) if clips else None

    KEY_ANCHOR_DATA = 'paunchpad_key_anchor'

    def _key_anchor(self, root):
        """The root every transposition is measured from (see root_offset): the key
        of the first change, saved in the Live Set so it holds after a reload."""
        song = self.song
        try:
            saved = song.get_data(self.KEY_ANCHOR_DATA, None)
        except (AttributeError, RuntimeError):
            saved = None
        if isinstance(saved, int) and 0 <= saved < 12:
            return saved
        try:
            song.set_data(self.KEY_ANCHOR_DATA, int(root) % 12)
        except (AttributeError, RuntimeError) as e:
            logger.info('Paunchpad key: could not save the key anchor (%s)', e)
        return int(root) % 12

    def _create_main_modes(self):
        # Top row mode buttons: Session, then the modes Config.py puts on each
        # button (pressed, or with Shift). In session mode the Session button is
        # handed to the overview modes.
        buttons = dict(('%s_button' % a.mode, a.layer_element) for a in self._assignments)
        self._main_modes = ModesComponent(
            name='Main_Modes',
            is_enabled=False,
            enable_skinning=True,
            layer=Layer(session_button='session_mode_button', **buttons))
        self._main_modes.add_mode(
            'session', (self._session_modes, AddLayerMode(self._session_modes, Layer(overview_button='session_mode_button'))))
        for mode, component in list(self._drum_sequencers.items()) + list(self._melodic_sequencers.items()):
            self._main_modes.add_mode(mode, component)
        assigned = set(a.mode for a in self._assignments)
        if 'custom_controls' in assigned:
            # Leave the grid faders first: the mixer's track select layer then comes
            # before Custom mode's, which takes the buttons below the pads (as
            # columns). Switching the mixer afterwards gave them back to track select.
            self._main_modes.add_mode('custom_controls', (self._leave_grid_faders, self._custom))
        if 'lfo_controls' in assigned:
            self._main_modes.add_mode('lfo_controls', (self._leave_grid_faders, self._lfo))
        if 'note_mode' in assigned:
            # Its button again while in Note mode opens its settings (the LPP's Shift + Note).
            self._main_modes.add_mode('note_mode', self._note_mode,
                                      behaviour=ReenterBehaviour(on_reenter=self._note_mode.toggle_settings))
        self._main_modes.selected_mode = 'session'
        self._main_modes.set_enabled(True)
        self.__on_tracks_changed.subject = self.song
        self.__on_main_mode_changed.subject = self._main_modes
        self.__on_mixer_mode_changed.subject = self._mixer_modes
        self.__on_session_mode_changed.subject = self._session_modes
        # Only Paunchpad's own recorder writes automation (the drum sequencer's controls):
        # Live's Automation Arm would also record the LFOs, the mouse... (Config.py).
        self._keep_automation_arm_off = self._config_flag('KEEP_AUTOMATION_ARM_OFF', True)
        self.__on_automation_arm_changed.subject = self.song
        self.__on_automation_arm_changed()

    @listens('session_automation_record')
    def __on_automation_arm_changed(self):
        if self._keep_automation_arm_off and self.song.session_automation_record:
            # Not from inside Live's notification: a moment later.
            self._tasks.add(task.run(self._automation_arm_off))

    def _automation_arm_off(self):
        if self.song.session_automation_record:
            self.song.session_automation_record = False
            self.show_message('Paunchpad: Automation Arm kept off, so only the Launchpad\'s own controls are recorded '
                              '(not the LFOs or the mouse). Config.py: KEEP_AUTOMATION_ARM_OFF')
            logger.info('Paunchpad: Automation Arm switched off (KEEP_AUTOMATION_ARM_OFF)')

    @listens('tracks')
    def __on_tracks_changed(self):
        # Tracks were added, moved or deleted (so the Set is modified anyway): save
        # every sequencer's track lock, so reopening the Set finds the tracks even if
        # they moved. From a task: Live allows no changes inside a notification, and
        # the surface's tasks run whichever mode is shown.
        self._tasks.add(task.run(self._save_sequencer_locks))

    def _save_sequencer_locks(self):
        for sequencer in list(self._drum_sequencers.values()) + list(self._melodic_sequencers.values()):
            sequencer.save_current_lock()
        self._update_track_buttons()     # a sequencer's track may have moved

    def _leave_grid_faders(self):
        if self._mixer_modes.selected_mode in GRID_MIXER_MODES:
            self._mixer_modes.selected_mode = 'track_select'

    @listens('selected_mode')
    def __on_main_mode_changed(self, mode):
        logger.info('Paunchpad mode: %s (Shift %s)', mode, 'held' if self._elements.shift_button.is_pressed() else 'not held')
        # The grid can't be both sequencer and faders.
        if mode in self._grid_main_modes and self._mixer_modes.selected_mode in GRID_MIXER_MODES:
            self._mixer_modes.selected_mode = 'track_select'
        if mode in self._shift_mode_buttons:
            # Shift modes share their button with a sequencer, whose "off" colour is
            # sent last: light the button in the mode's colour afterwards.
            self._tasks.add(task.run(self._light_shifted_mode_button))
        if mode in self._melodic_sequencers:
            self._key_sync_task.restart()
        self._update_track_buttons()

    # --- The shared key of the melodic sequencers ---------------------------
    # Live 12 keeps a key per clip, and Live's key follows the clip shown: opening
    # another melodic sequencer shows its clip, which brought that clip's old key
    # back. So the shared key is kept in the Set (KeySettings.key): a key change on
    # the clip shown (on the Launchpad or in Live) becomes the shared key, and when
    # a melodic sequencer is shown with another key, the shared key is put back.

    @listens('root_note')
    def __on_root_note_changed(self):
        self._key_notified = True
        self._key_sync_task.restart()

    @listens('scale_name')
    def __on_scale_name_changed(self):
        self._key_notified = True
        self._key_sync_task.restart()

    @listens('scale_mode')
    def __on_scale_mode_changed(self):
        self._key_notified = True
        self._key_sync_task.restart()

    @listens('detail_clip')
    def __on_detail_clip_changed(self):
        self._key_sync_task.restart()

    def _sync_shared_key(self):
        # Deferred (Live refuses changes from a notification); by now a new clip
        # shown and its key have both arrived, in whichever order.
        settings = self._key_settings
        song = self.song
        clip = song.view.detail_clip
        live_key = (getattr(song, 'root_note', 0), getattr(song, 'scale_name', ''), bool(getattr(song, 'scale_mode', False)))
        shared_key = settings.key
        clip_changed, key_notified = clip != self._key_clip, self._key_notified
        self._key_clip, self._key_notified = clip, False
        if not settings.shared:
            return
        if shared_key is None or (key_notified and not clip_changed):
            if live_key != shared_key:
                settings.save_key(live_key)
        elif live_key != shared_key and self._main_modes.selected_mode in self._melodic_sequencers:
            try:
                song.root_note, song.scale_name, song.scale_mode = shared_key
                logger.info('Paunchpad key: shared key %s %s put back on Live (the clip shown had %s %s)',
                            NOTE_NAMES[shared_key[0]], shared_key[1], NOTE_NAMES[live_key[0]], live_key[1])
            except (RuntimeError, ValueError, TypeError) as e:
                logger.info('Paunchpad key: could not put the shared key back on Live (%s)', e)

    def _light_shifted_mode_button(self):
        mode = self._main_modes.selected_mode
        if mode in self._shift_mode_buttons:
            element, color = self._shift_mode_buttons[mode]
            getattr(self._elements, element).send_value(color)

    @listens('selected_mode')
    def __on_session_mode_changed(self, mode):
        # Pressing Session always brings the clips back: leave any grid fader mode.
        if mode == 'overview' and self._mixer_modes.selected_mode in GRID_MIXER_MODES:
            self._mixer_modes.selected_mode = 'track_select'

    @listens('selected_mode')
    def __on_mixer_mode_changed(self, mode):
        self._update_track_buttons()
        if mode in GRID_MIXER_MODES and self._main_modes.selected_mode in self._grid_main_modes:
            self._main_modes.selected_mode = 'session'
        elif mode != 'track_select' and self._main_modes.selected_mode in ('custom_controls', 'lfo_controls'):
            # Record Arm / Mute / Solo / Stop Clip act on the track buttons, which are
            # the column buttons in Custom mode: go to Session for them.
            self._main_modes.selected_mode = 'session'
