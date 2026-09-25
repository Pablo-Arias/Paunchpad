from __future__ import absolute_import, print_function, unicode_literals
from ableton.v2.control_surface.control_element import ControlElement
from ableton.v2.base import listens, EventObject

class ProgrammerFaderElement(ControlElement, EventObject):
    def __init__(self, buttons, is_bipolar=False, color=122, *a, **k):
        super(ProgrammerFaderElement, self).__init__(*a, **k)
        self._buttons = buttons # Expected to be ordered from bottom (0) to top (7)
        self._is_bipolar = is_bipolar
        self._color = color
        self._parameter = None
        
        for idx, btn in enumerate(self._buttons):
            # Listen to each button.
            btn.add_value_listener(lambda value, i=idx: self._on_button_pressed(value, i))
            
    def connect_to(self, parameter):
        self._parameter = parameter
        self._on_parameter_value_changed.subject = parameter
        self.update()
        
    def release_parameter(self):
        self._parameter = None
        self._on_parameter_value_changed.subject = None
        self.update()
        
    @listens('value')
    def _on_parameter_value_changed(self):
        self.update()
        
    def _on_button_pressed(self, value, index):
        if value > 0 and self._parameter:
            param_range = self._parameter.max - self._parameter.min
            # Map index (0-7) to parameter range
            normalized = index / 7.0
            self._parameter.value = self._parameter.min + (normalized * param_range)
            
    def update(self):
        
        if not self._parameter:
            self._clear_fader()
            return
            
        param_range = self._parameter.max - self._parameter.min
        if param_range == 0:
            return
            
        normalized = (self._parameter.value - self._parameter.min) / param_range
        
        if not self._is_bipolar:
            # Unipolar (Volume/Sends): Light from bottom up
            lit_count = int(normalized * 8)
            for i, btn in enumerate(self._buttons):
                if i <= lit_count:
                    btn.send_value(self._color)
                else:
                    btn.send_value(0)
        else:
            # Bipolar (Pan): Center is at 0.5
            for i, btn in enumerate(self._buttons):
                if normalized > 0.5:
                    if 4 <= i <= int(4 + (normalized - 0.5) * 8):
                        btn.send_value(self._color)
                    else:
                        btn.send_value(0)
                elif normalized < 0.5:
                    if int(3 - (0.5 - normalized) * 8) <= i <= 3:
                        btn.send_value(self._color)
                    else:
                        btn.send_value(0)
                else:
                    # Dead center
                    if i in (3, 4):
                        btn.send_value(self._color)
                    else:
                        btn.send_value(0)
                        
    def _clear_fader(self):
        for btn in self._buttons:
            btn.send_value(0)

    def reset(self):
        self._clear_fader()
