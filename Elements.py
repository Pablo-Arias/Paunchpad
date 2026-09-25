from __future__ import absolute_import, print_function, unicode_literals
from ableton.v2.control_surface.elements import ButtonElement, ButtonMatrixElement, ButtonSliderElement
from ableton.v2.control_surface import MIDI_NOTE_TYPE, MIDI_CC_TYPE

class Elements(object):
    def __init__(self, skin, *a, **k):
        super(Elements, self).__init__(*a, **k)
        self.skin = skin
        
        # 8x8 Matrix (Notes 11-88)
        self._raw_matrix = [
            [self.create_button((row * 10) + col, MIDI_NOTE_TYPE, name=f'Pad_{col}_{row}') for col in range(1, 9)]
            for row in range(8, 0, -1) # Top to bottom
        ]
        
        self.matrix = ButtonMatrixElement(rows=self._raw_matrix, name='Matrix')

        # Create vertical sliders from the matrix for volume/pan/sends (bottom to top)
        # We use our custom ProgrammerFaderElement which draws LEDs manually on the matrix
        from .ProgrammerFaderElement import ProgrammerFaderElement
        
        # To build a vertical fader from bottom (index 7) to top (index 0) for a given column
        self.volume_sliders = ButtonMatrixElement(rows=[
            [ProgrammerFaderElement(
                buttons=tuple([self._raw_matrix[row][col] for row in range(7, -1, -1)]),
                is_bipolar=False,
                color=21 # Green for Volume
            ) for col in range(8)]
        ], name='Volume_Sliders')
        
        self.pan_sliders = ButtonMatrixElement(rows=[
            [ProgrammerFaderElement(
                buttons=tuple([self._raw_matrix[row][col] for row in range(7, -1, -1)]),
                is_bipolar=True,
                color=9 # Orange/Pink for Pan
            ) for col in range(8)]
        ], name='Pan_Sliders')
        
        self.send_sliders = ButtonMatrixElement(rows=[
            [ProgrammerFaderElement(
                buttons=tuple([self._raw_matrix[row][col] for row in range(7, -1, -1)]),
                is_bipolar=False,
                color=45 # Blue for Sends
            ) for col in range(8)]
        ], name='Send_Sliders')
        
        # Scene Launch Buttons (Right column, top to bottom)
        self.scene_launch_buttons = ButtonMatrixElement(rows=[
            [self.create_button((row * 10) + 9, MIDI_CC_TYPE, name=f'Scene_Launch_{row}')] for row in range(8, 0, -1)
        ], name='Scene_Launch_Buttons')

        # Navigation Buttons
        self.up_button = self.create_button(93, MIDI_CC_TYPE, name='Up_Button')
        self.down_button = self.create_button(94, MIDI_CC_TYPE, name='Down_Button')
        self.left_button = self.create_button(91, MIDI_CC_TYPE, name='Left_Button')
        self.right_button = self.create_button(92, MIDI_CC_TYPE, name='Right_Button')

        # Top Buttons (CCs 95 to 98)
        self.top_buttons = [self.create_button(col, MIDI_CC_TYPE, name=f'Top_Button_{col}') for col in range(95, 99)]

        # Mixer / Mode Switch Buttons (Bottom Row, CCs 1 to 8)
        self.record_arm_button = self.create_button(1, MIDI_CC_TYPE, name='Record_Arm_Button')
        self.track_select_button = self.create_button(2, MIDI_CC_TYPE, name='Track_Select_Button')
        self.mute_button = self.create_button(3, MIDI_CC_TYPE, name='Mute_Button')
        self.solo_button = self.create_button(4, MIDI_CC_TYPE, name='Solo_Button')
        self.volume_button = self.create_button(5, MIDI_CC_TYPE, name='Volume_Button')
        self.pan_button = self.create_button(7, MIDI_CC_TYPE, name='Pan_Button')
        self.sends_button = self.create_button(6, MIDI_CC_TYPE, name='Sends_Button')
        self.stop_clip_button = self.create_button(8, MIDI_CC_TYPE, name='Stop_Clip_Button')
        
        # Track Select Buttons (CCs 101 to 108)
        self.track_select_buttons = ButtonMatrixElement(rows=[
            [self.create_button(col, MIDI_CC_TYPE, name=f'Track_Select_{col}') for col in range(101, 109)]
        ], name='Track_Select_Buttons')
        
        # Left Buttons (CCs 80 down to 10)
        self.left_buttons = [self.create_button(row * 10, MIDI_CC_TYPE, name=f'Left_Button_{row}') for row in range(8, 0, -1)]        
        # Specific buttons (Example: Clear is CC 60)
        self.clear_button = self.create_button(60, MIDI_CC_TYPE, name='Clear_Button')
        
    def create_button(self, identifier, msg_type, name):
        return ButtonElement(True, msg_type, 0, identifier, name=name, skin=self.skin)
