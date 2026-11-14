from __future__ import absolute_import, print_function, unicode_literals
from ableton.v2.control_surface import MIDI_CC_TYPE, MIDI_NOTE_TYPE, PrioritizedResource
from ableton.v2.control_surface.elements import ButtonElement, ButtonMatrixElement, ComboElement
from novation.colors import Rgb

from .Faders import ButtonFaderElement, DEVICE_SOFTEST_SWEEP_TIME, VOLUME_STEPS, PAN_STEPS, LINEAR_STEPS

SESSION_WIDTH = 8
SESSION_HEIGHT = 8

# Launchpad Pro MK3 programmer-mode layout (Programmer's Reference Manual).
# Pads send notes 11-88 (bottom-left = 11); every other button sends a CC.
SHIFT_ID = 90
LEFT_ID, RIGHT_ID = 91, 92
SESSION_ID, NOTE_ID, CHORD_ID, CUSTOM_ID, SEQUENCER_ID, PROJECTS_ID = 93, 94, 95, 96, 97, 98
UP_ID, DOWN_ID = 80, 70
CLEAR_ID, DUPLICATE_ID, QUANTIZE_ID, FIXED_LENGTH_ID, PLAY_ID, RECORD_ID = 60, 50, 40, 30, 20, 10
RECORD_ARM_ID, MUTE_ID, SOLO_ID, VOLUME_ID, PAN_ID, SENDS_ID, DEVICE_ID, STOP_CLIP_ID = range(1, 9)
TRACK_SELECT_IDS = range(101, 109)
SCENE_LAUNCH_IDS = range(89, 18, -10)  # top to bottom
PAD_ROW_BASES = range(80, 0, -10)      # top row (81-88) to bottom row (11-18)


class Elements(object):

    def __init__(self, skin, *a, **k):
        super(Elements, self).__init__(*a, **k)
        self._skin = skin

        def button(identifier, name, msg_type=MIDI_CC_TYPE, **k):
            return ButtonElement(True, msg_type, 0, identifier, name=name, skin=skin, **k)

        def modifier(identifier, name):
            # Prioritized so the same button can drive ComboElements and component modifiers.
            return button(identifier, name, resource_type=PrioritizedResource)

        self.pads_raw = [
            [button(base + col, 'Pad_{}_{}'.format(col - 1, row), msg_type=MIDI_NOTE_TYPE)
             for col in range(1, SESSION_WIDTH + 1)]
            for row, base in enumerate(PAD_ROW_BASES)]
        self.clip_launch_matrix = ButtonMatrixElement(rows=self.pads_raw, name='Clip_Launch_Matrix')

        self.scene_launch_buttons_raw = [
            button(identifier, 'Scene_Launch_Button_{}'.format(index))
            for index, identifier in enumerate(SCENE_LAUNCH_IDS)]
        self.scene_launch_buttons = ButtonMatrixElement(
            rows=[self.scene_launch_buttons_raw], name='Scene_Launch_Buttons')

        self.track_select_buttons_raw = [
            button(identifier, 'Track_Select_Button_{}'.format(index))
            for index, identifier in enumerate(TRACK_SELECT_IDS)]
        self.track_select_buttons = ButtonMatrixElement(
            rows=[self.track_select_buttons_raw], name='Track_Select_Buttons')

        self.up_button = button(UP_ID, 'Up_Button')
        self.down_button = button(DOWN_ID, 'Down_Button')
        self.left_button = button(LEFT_ID, 'Left_Button')
        self.right_button = button(RIGHT_ID, 'Right_Button')

        self.session_mode_button = button(SESSION_ID, 'Session_Mode_Button')
        self.note_mode_button = button(NOTE_ID, 'Note_Mode_Button')
        self.chord_mode_button = button(CHORD_ID, 'Chord_Mode_Button')
        self.custom_mode_button = button(CUSTOM_ID, 'Custom_Mode_Button')
        self.sequencer_mode_button = button(SEQUENCER_ID, 'Sequencer_Mode_Button')
        self.projects_button = button(PROJECTS_ID, 'Projects_Button')

        self.shift_button = modifier(SHIFT_ID, 'Shift_Button')
        self.clear_button = modifier(CLEAR_ID, 'Clear_Button')
        self.duplicate_button = modifier(DUPLICATE_ID, 'Duplicate_Button')
        self.quantize_button = modifier(QUANTIZE_ID, 'Quantize_Button')
        self.fixed_length_button = button(FIXED_LENGTH_ID, 'Fixed_Length_Button')
        self.play_button = button(PLAY_ID, 'Play_Button')
        self.record_button = button(RECORD_ID, 'Record_Button')

        self.record_arm_button = button(RECORD_ARM_ID, 'Record_Arm_Button')
        self.mute_button = button(MUTE_ID, 'Mute_Button')
        self.solo_button = button(SOLO_ID, 'Solo_Button')
        self.volume_button = button(VOLUME_ID, 'Volume_Button')
        self.pan_button = button(PAN_ID, 'Pan_Button')
        self.sends_button = button(SENDS_ID, 'Sends_Button')
        self.device_button = button(DEVICE_ID, 'Device_Button')
        self.stop_clip_button = button(STOP_CLIP_ID, 'Stop_Clip_Button')
        # The whole bottom row, as one row of buttons (LFO mode's shapes).
        self.mixer_mode_buttons = ButtonMatrixElement(rows=[[
            self.record_arm_button, self.mute_button, self.solo_button, self.volume_button,
            self.pan_button, self.sends_button, self.device_button, self.stop_clip_button]],
            name='Mixer_Mode_Buttons')

        self._create_shifted_buttons()
        self._create_faders()

    def _with_shift(self, control):
        return ComboElement(
            control=control, modifier=[self.shift_button], name='{}_With_Shift'.format(control.name))

    def _create_shifted_buttons(self):
        self.track_select_buttons_with_shift = ButtonMatrixElement(
            rows=[[self._with_shift(b) for b in self.track_select_buttons_raw]],
            name='Track_Select_Buttons_With_Shift')
        self.scene_launch_buttons_with_shift = ButtonMatrixElement(
            rows=[[self._with_shift(b) for b in self.scene_launch_buttons_raw]],
            name='Scene_Launch_Buttons_With_Shift')
        for name in ('up', 'down', 'left', 'right', 'clear', 'duplicate', 'quantize', 'fixed_length',
                     'play', 'record', 'record_arm', 'mute', 'solo', 'volume', 'pan', 'sends',
                     'device', 'stop_clip', 'note_mode', 'chord_mode', 'custom_mode', 'sequencer_mode',
                     'projects'):
            control = getattr(self, name + '_button')
            setattr(self, name + '_button_with_shift', self._with_shift(control))

    def _create_faders(self):
        # One fader per matrix column, pads ordered bottom to top.
        columns = [[row[col] for row in reversed(self.pads_raw)] for col in range(SESSION_WIDTH)]

        def fader_row(name, **k):
            return ButtonMatrixElement(
                rows=[[ButtonFaderElement(column, name='{}_Fader_{}'.format(name, index), **k)
                       for index, column in enumerate(columns)]],
                name='{}_Faders'.format(name))

        self.volume_faders = fader_row('Volume', steps=VOLUME_STEPS, color=Rgb.GREEN.midi_value)
        self.pan_faders = fader_row('Pan', steps=PAN_STEPS, bipolar=True)
        self.send_faders = fader_row('Send', steps=LINEAR_STEPS)
        self.device_faders = fader_row('Device', steps=LINEAR_STEPS, color=Rgb.DARK_BLUE.midi_value,
                                       softest_sweep=DEVICE_SOFTEST_SWEEP_TIME)
