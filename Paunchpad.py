from __future__ import absolute_import, print_function, unicode_literals
import logging
from contextlib import contextmanager
from functools import partial
from ableton.v2.base import const, inject, listens, liveobj_valid, task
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
from Launchpad_Pro_MK3.channel_strip import ChannelStripComponent
from Launchpad_Pro_MK3.session import SessionComponent
from Launchpad_Pro_MK3.transport import TransportComponent

from .Elements import Elements, SESSION_HEIGHT, SESSION_WIDTH
from .Mixer import MixerComponent
from .Sequencer import DrumSequencerComponent
from .Melodic import MelodicSequencerComponent, transpose_clip_key
from .Custom import CustomModeComponent
from .NoteMode import NoteModeComponent
from .Skin import skin

logger = logging.getLogger(__name__)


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
# Top-row buttons -> sequencers, each locked to its own track (default track in
# brackets, 0-based; selecting another MIDI track while it's shown relocks it).
DRUM_SEQUENCERS = (('note', 'note_mode_button', 0),          # Note: drums A (Track 1)
                   ('chord', 'chord_mode_button', 1))        # Chord: drums B (Track 2)
MELODIC_SEQUENCERS = (('custom', 'custom_mode_button', 2),   # Custom: melodic A (Track 3)
                      ('sequencer', 'sequencer_mode_button', 3),  # Sequencer: melodic B (Track 4)
                      ('projects', 'projects_button', 4))    # Projects: melodic C (Track 5)
SEQUENCER_MODES = tuple(name for name, _, _ in DRUM_SEQUENCERS + MELODIC_SEQUENCERS)
# Main modes that use the whole grid (so they exclude the grid faders): the
# sequencers and Custom mode (Shift + Custom).
GRID_MAIN_MODES = SEQUENCER_MODES + ('custom_controls', 'note_mode')
# Shift + a top-row button: these modes share the button (and its LED) with a sequencer.
SHIFTED_MODE_BUTTONS = {
    'custom_controls': ('custom_mode_button', Rgb.BLUE.midi_value),
    'note_mode': ('note_mode_button', Rgb.PURPLE.midi_value),
}


class Paunchpad(ControlSurface):
    """
    Launchpad Pro MK3 in programmer mode, recreating the stock Session mode:
    clip launching, overview, mixer modes on the bottom row, software faders
    on the grid, and the Shift functions of the stock script. The Sequencer
    button switches to a drum step sequencer for Track 1.
    """

    def __init__(self, *a, **k):
        super(Paunchpad, self).__init__(*a, **k)
        self._element_injector = inject(element_container=const(None)).everywhere()
        with self.component_guard():
            self._elements = Elements(skin)
        self._element_injector = inject(element_container=const(self._elements)).everywhere()
        with self.component_guard():
            self._create_components()
        logger.info('Paunchpad: loaded (files modified %s)', _files_modified())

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
        self._session.set_enabled(True)

    def _create_session_navigation(self):
        self._session_navigation = SessionNavigationComponent(
            name='Session_Navigation',
            session_ring=self._session_ring,
            is_enabled=False,
            layer=Layer(
                up_button='up_button',
                down_button='down_button',
                left_button='left_button',
                right_button='right_button'))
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
            channel_strip_component_type=ChannelStripComponent)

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
                 page_left_button='left_button',
                 page_right_button='right_button'))),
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
        track_select = AddLayerMode(self._mixer, Layer(track_select_buttons='track_select_buttons'))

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
                send_controls='send_faders', send_select_buttons='scene_launch_buttons'))),
            behaviour=back_to_track_select)
        self._mixer_modes.add_mode(
            'device',
            (track_select,
             AddLayerMode(self._background, Layer(up_button='up_button', down_button='down_button')),
             AddLayerMode(self._device_navigation, Layer(prev_button='left_button', next_button='right_button')),
             AddLayerMode(self._device_parameters, Layer(
                 parameter_controls='device_faders', bank_select_buttons='scene_launch_buttons'))),
            behaviour=back_to_track_select)

        self._mixer_modes.selected_mode = 'track_select'
        self._mixer_modes.set_enabled(True)

    def _create_sequencers(self):
        self._drum_sequencers = dict(
            (mode, self._create_drum_sequencer(mode, index)) for mode, _, index in DRUM_SEQUENCERS)
        self._melodic_sequencers = dict(
            (mode, self._create_melodic_sequencer(mode, index)) for mode, _, index in MELODIC_SEQUENCERS)
        # The first of each kind, kept under these names for convenience (and the tests).
        self._sequencer = self._drum_sequencers['note']
        self._melodic = self._melodic_sequencers['custom']

    def _create_drum_sequencer(self, mode, track_index):
        return DrumSequencerComponent(
            name='Drum_Sequencer_%s' % mode.title(),
            is_enabled=False,
            target_track_index=track_index,
            lock_key=mode,
            note_repeat=self._c_instance.note_repeat,
            layer=Layer(
                matrix='clip_launch_matrix',
                view_buttons='scene_launch_buttons',
                up_button='up_button',
                down_button='down_button',
                left_button='left_button',
                right_button='right_button',
                clear_button='clear_button',
                duplicate_button='duplicate_button',
                shift_button='shift_button',
                play_button='play_button',
                record_button='record_button',
                prev_page_button='left_button_with_shift',
                next_page_button='right_button_with_shift'))

    def _create_melodic_sequencer(self, mode, track_index):
        return MelodicSequencerComponent(
            name='Melodic_Sequencer_%s' % mode.title(),
            is_enabled=False,
            default_track_index=track_index,
            lock_key=mode,
            on_key_changed=self._transpose_melodic_clips,
            layer=Layer(
                matrix='clip_launch_matrix',
                view_buttons='scene_launch_buttons',
                up_button='up_button',
                down_button='down_button',
                octave_up_button='up_button_with_shift',
                octave_down_button='down_button_with_shift',
                left_button='left_button',
                right_button='right_button',
                clear_button='clear_button',
                duplicate_button='duplicate_button',
                shift_button='shift_button',
                play_button='play_button'))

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
                shift_button='shift_button',
                clear_button='clear_button',
                duplicate_button='duplicate_button',
                quantize_button='quantize_button',
                # Above the mixer's layers: entering from a fader mode switches the
                # mixer back to track select after this layer is added, and it would
                # otherwise take the buttons below the pads back (selecting tracks).
                priority=1))

    def _create_note_mode(self):
        self._note_mode = NoteModeComponent(
            name='Note_Mode',
            is_enabled=False,
            layer=Layer(
                matrix='clip_launch_matrix',
                up_button='up_button',
                down_button='down_button',
                left_button='left_button',
                right_button='right_button'))

    def _transpose_melodic_clips(self, old_root, old_scale, new_root, new_scale):
        """The key was changed in a melodic sequencer: move the notes of the clip
        playing on each melodic sequencer's track to the new key."""
        clips = []
        for sequencer in self._melodic_sequencers.values():
            track = sequencer.locked_track()   # also for sequencers not opened yet
            index = track.playing_slot_index if liveobj_valid(track) else -1
            slots = list(track.clip_slots) if liveobj_valid(track) else []
            if 0 <= index < len(slots) and slots[index].has_clip and slots[index].clip.is_midi_clip:
                if slots[index].clip not in clips:
                    clips.append(slots[index].clip)
        moved = sum(transpose_clip_key(clip, old_root, old_scale, new_root, new_scale) for clip in clips)
        if clips:
            self.show_message('Paunchpad: %d playing clip(s) moved to the new key (%d notes)' % (len(clips), moved))

    def _create_main_modes(self):
        # Top row mode buttons: Session, then one sequencer per button (see
        # DRUM_SEQUENCERS / MELODIC_SEQUENCERS). In session mode the Session
        # button is handed to the overview modes.
        buttons = dict(('%s_button' % mode, button) for mode, button, _ in DRUM_SEQUENCERS + MELODIC_SEQUENCERS)
        self._main_modes = ModesComponent(
            name='Main_Modes',
            is_enabled=False,
            enable_skinning=True,
            layer=Layer(session_button='session_mode_button',
                        custom_controls_button='custom_mode_button_with_shift',
                        note_mode_button='note_mode_button_with_shift', **buttons))
        self._main_modes.add_mode(
            'session', (self._session_modes, AddLayerMode(self._session_modes, Layer(overview_button='session_mode_button'))))
        for mode, component in list(self._drum_sequencers.items()) + list(self._melodic_sequencers.items()):
            self._main_modes.add_mode(mode, component)
        self._main_modes.add_mode('custom_controls', self._custom)
        # Shift + Note again while in Note mode opens its settings (the LPP's Shift + Note).
        self._main_modes.add_mode('note_mode', self._note_mode,
                                  behaviour=ReenterBehaviour(on_reenter=self._note_mode.toggle_settings))
        self._main_modes.selected_mode = 'session'
        self._main_modes.set_enabled(True)
        self.__on_tracks_changed.subject = self.song
        self.__on_main_mode_changed.subject = self._main_modes
        self.__on_mixer_mode_changed.subject = self._mixer_modes
        self.__on_session_mode_changed.subject = self._session_modes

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

    @listens('selected_mode')
    def __on_main_mode_changed(self, mode):
        # The grid can't be both sequencer and faders.
        if mode in GRID_MAIN_MODES and self._mixer_modes.selected_mode in GRID_MIXER_MODES:
            self._mixer_modes.selected_mode = 'track_select'
        if mode in SHIFTED_MODE_BUTTONS:
            # Shift modes share their button with a sequencer, whose "off" colour is
            # sent last: light the button in the mode's colour afterwards.
            self._tasks.add(task.run(self._light_shifted_mode_button))

    def _light_shifted_mode_button(self):
        mode = self._main_modes.selected_mode
        if mode in SHIFTED_MODE_BUTTONS:
            element, color = SHIFTED_MODE_BUTTONS[mode]
            getattr(self._elements, element).send_value(color)

    @listens('selected_mode')
    def __on_session_mode_changed(self, mode):
        # Pressing Session always brings the clips back: leave any grid fader mode.
        if mode == 'overview' and self._mixer_modes.selected_mode in GRID_MIXER_MODES:
            self._mixer_modes.selected_mode = 'track_select'

    @listens('selected_mode')
    def __on_mixer_mode_changed(self, mode):
        if mode in GRID_MIXER_MODES and self._main_modes.selected_mode in GRID_MAIN_MODES:
            self._main_modes.selected_mode = 'session'
        elif mode != 'track_select' and self._main_modes.selected_mode == 'custom_controls':
            # Record Arm / Mute / Solo / Stop Clip act on the track buttons, which are
            # the column buttons in Custom mode: go to Session for them.
            self._main_modes.selected_mode = 'session'
