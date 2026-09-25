from __future__ import absolute_import, print_function, unicode_literals
import logging
from ableton.v2.control_surface import ControlSurface, Layer
from ableton.v2.control_surface.components import SessionComponent, SessionRingComponent, MixerComponent, ClipSlotComponent, SceneComponent
from ableton.v2.control_surface.mode import ModesComponent, AddLayerMode, LatchingBehaviour
from ableton.v2.base import task

from .Elements import Elements
from .Skin import make_skin

logger = logging.getLogger(__name__)

SYSEX_STANDALONE_MODE = (240, 0, 32, 41, 2, 14, 14, 0, 247)
SYSEX_PROGRAMMER_MODE = (240, 0, 32, 41, 2, 14, 14, 1, 247)

LIVE_COLOR_TO_NOVATION = {
    0: 5, 1: 9, 2: 13, 3: 17, 4: 21, 5: 25, 6: 29, 7: 33, 8: 37, 9: 41,
    10: 45, 11: 49, 12: 53, 13: 57, 14: 61, 15: 65, 16: 69, 17: 73, 18: 77, 19: 81,
    20: 85, 21: 89, 22: 93, 23: 97, 24: 101, 25: 105, 26: 109, 27: 113, 28: 117, 29: 121,
    # Map the rest to generic bright colors to avoid dim/invisible states
    30: 5, 31: 9, 32: 13, 33: 17, 34: 21, 35: 25, 36: 29, 37: 33, 38: 37, 39: 41,
    40: 45, 41: 49, 42: 53, 43: 57, 44: 61, 45: 65, 46: 69, 47: 73, 48: 77, 49: 81,
    50: 85, 51: 89, 52: 93, 53: 97, 54: 101, 55: 105, 56: 109, 57: 113, 58: 117, 59: 121,
    60: 5, 61: 9, 62: 13, 63: 17, 64: 21, 65: 25, 66: 29, 67: 33, 68: 37, 69: 41
}

from ableton.v2.control_surface.elements import Color

class CustomClipSlotComponent(ClipSlotComponent):
    def _color_value(self, slot_or_clip):
        try:
            if self.has_clip() and hasattr(slot_or_clip.clip, 'color_index'):
                return Color(LIVE_COLOR_TO_NOVATION.get(slot_or_clip.clip.color_index, 122))
            elif hasattr(slot_or_clip, 'color_index'):
                return Color(LIVE_COLOR_TO_NOVATION.get(slot_or_clip.color_index, 0))
        except Exception:
            pass
        try:
            return super(CustomClipSlotComponent, self)._color_value(slot_or_clip)
        except AttributeError:
            return 'Session.ClipEmpty'

    @property
    def color(self):
        try:
            if self.has_clip() and hasattr(self._clip_slot.clip, 'color_index'):
                return Color(LIVE_COLOR_TO_NOVATION.get(self._clip_slot.clip.color_index, 122))
            elif hasattr(self._clip_slot, 'color_index'):
                return Color(LIVE_COLOR_TO_NOVATION.get(self._clip_slot.color_index, 0))
        except Exception:
            pass
        try:
            return super(CustomClipSlotComponent, self).color
        except AttributeError:
            return 'Session.ClipEmpty'

class CustomSceneComponent(SceneComponent):
    clip_slot_component_type = CustomClipSlotComponent
    
    def _create_clip_slot(self):
        return self.clip_slot_component_type()

class CustomSessionComponent(SessionComponent):
    scene_component_type = CustomSceneComponent

class Paunchpad(ControlSurface):
    def __init__(self, c_instance, *a, **k):
        super(Paunchpad, self).__init__(c_instance, *a, **k)
        logger.info("Paunchpad V2 Native: Booting up...")

        
        # 2. Setup Skin and Elements
        with self.component_guard():
            self._skin = make_skin()
            self._elements = Elements(self._skin)
            
            # 3. Create Session Component
            self._create_session()
            
            self._create_mixer()
            
            # 4. Create Modes (Foundation for Sequencer later)
            self._create_modes()

    def _create_session(self):
        self._session_ring = SessionRingComponent(num_tracks=8, num_scenes=8, name='Session_Ring')
        self._session = CustomSessionComponent(session_ring=self._session_ring, name='Session')
        
        from ableton.v2.control_surface.components import SessionNavigationComponent
        self._session_navigation = SessionNavigationComponent(session_ring=self._session_ring, name='Session_Navigation')
        
    def _create_mixer(self):
        self._mixer = MixerComponent(tracks_provider=self._session_ring, name='Mixer')
        
    def _create_modes(self):
        self._modes = ModesComponent(name='Modes')
        self._modes.default_behaviour = LatchingBehaviour()
        
        track_selects = self._elements.track_select_buttons
        
        # Layers
        session_layer = Layer(
            clip_launch_buttons=self._elements.matrix,
            scene_launch_buttons=self._elements.scene_launch_buttons
        )
        
        session_layer_no_matrix = Layer(
            scene_launch_buttons=self._elements.scene_launch_buttons
        )

        navigation_layer = Layer(
            up_button=self._elements.up_button,
            down_button=self._elements.down_button,
            left_button=self._elements.left_button,
            right_button=self._elements.right_button
        )
        
        mixer_base_layer = Layer(
            track_select_buttons=track_selects
        )
        
        mixer_volume_layer = Layer(volume_controls=self._elements.volume_sliders)
        mixer_pan_layer = Layer(pan_controls=self._elements.pan_sliders)
        mixer_sends_layer = Layer(send_controls=self._elements.send_sliders)

        base_session = [
            AddLayerMode(self._session, session_layer),
            AddLayerMode(self._session_navigation, navigation_layer),
            AddLayerMode(self._mixer, mixer_base_layer)
        ]
        
        base_session_no_matrix = [
            AddLayerMode(self._session, session_layer_no_matrix),
            AddLayerMode(self._session_navigation, navigation_layer),
            AddLayerMode(self._mixer, mixer_base_layer)
        ]
        
        # Add Modes
        self._modes.add_mode('session', base_session)
        
        self._modes.add_mode('mute', base_session + [
            AddLayerMode(self._mixer, Layer(mute_buttons=track_selects))
        ])
        
        self._modes.add_mode('solo', base_session + [
            AddLayerMode(self._mixer, Layer(solo_buttons=track_selects))
        ])
        
        self._modes.add_mode('arm', base_session + [
            AddLayerMode(self._mixer, Layer(arm_buttons=track_selects))
        ])
        
        self._modes.add_mode('stop', base_session + [
            AddLayerMode(self._session, Layer(stop_track_clip_buttons=track_selects))
        ])
        
        self._modes.add_mode('volume', base_session_no_matrix + [
            AddLayerMode(self._mixer, mixer_volume_layer)
        ])
        
        self._modes.add_mode('pan', base_session_no_matrix + [
            AddLayerMode(self._mixer, mixer_pan_layer)
        ])
        
        self._modes.add_mode('sends', base_session_no_matrix + [
            AddLayerMode(self._mixer, mixer_sends_layer)
        ])
        
        # Set default mode
        self._modes.selected_mode = 'session'
        
        # Bind Mode Buttons Manually to control specific colors
        self._mode_buttons_map = {
            'arm': (self._elements.record_arm_button, 5), # Red
            'session': (self._elements.track_select_button, 122), # White
            'mute': (self._elements.mute_button, 13), # Yellow
            'solo': (self._elements.solo_button, 45), # Blue
            'volume': (self._elements.volume_button, 21), # Green
            'pan': (self._elements.pan_button, 9), # Orange
            'sends': (self._elements.sends_button, 57), # Purple
            'stop': (self._elements.stop_clip_button, 5) # Red
        }
        
        for mode_name, (btn, color) in self._mode_buttons_map.items():
            btn.add_value_listener(lambda v, m=mode_name: self._on_mode_button_pressed(v, m))
            
        self._modes.add_selected_mode_listener(self._update_mode_button_colors)
        
    def _on_mode_button_pressed(self, value, mode_name):
        if value > 0:
            if self._modes.selected_mode == mode_name and mode_name != 'session':
                self._modes.selected_mode = 'session'
            else:
                self._modes.selected_mode = mode_name

    def _update_mode_button_colors(self, *a, **k):
        selected = self._modes.selected_mode
        for mode_name, (btn, color) in self._mode_buttons_map.items():
            if mode_name == selected:
                btn.send_value(color)
            else:
                btn.send_value(0)

    def port_settings_changed(self):
        super(Paunchpad, self).port_settings_changed()
        logger.info("Paunchpad V2 Native: Port settings changed, scheduling SysEx!")
        self._tasks.add(task.sequence(
            task.wait(0.5),
            task.run(self._send_programmer_sysex)
        ))
        
    def _send_programmer_sysex(self):
        logger.info("Paunchpad V2 Native: Sending SysEx now!")
        self._send_midi(SYSEX_STANDALONE_MODE)
        self._send_midi(SYSEX_PROGRAMMER_MODE)

    def receive_midi_chunk(self, midi_chunk):
        logger.info("Paunchpad MIDI Chunk: " + str(midi_chunk))
        super(Paunchpad, self).receive_midi_chunk(midi_chunk)

    def disconnect(self):
        self._send_midi(SYSEX_STANDALONE_MODE)
        super(Paunchpad, self).disconnect()
