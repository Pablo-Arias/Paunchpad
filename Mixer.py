from __future__ import absolute_import, print_function, unicode_literals
from itertools import zip_longest
from ableton.v2.base import clamp, listens_group, liveobj_valid
from ableton.v2.control_surface.control import ButtonControl, control_list
from novation.fixed_radio_button_group import FixedRadioButtonGroup
from novation.mixer import MixerComponent as MixerComponentBase
from novation.util import get_midi_color_value_for_track

NUM_SENDS = 8


class MixerComponent(MixerComponentBase):
    """
    Novation mixer plus send selection on the scene launch buttons. The stock
    Launchpad Pro MK3 mixer waits for a hardware-fader handshake before
    switching sends; in programmer mode we switch immediately.
    """
    send_select_buttons = FixedRadioButtonGroup(
        control_count=NUM_SENDS, unchecked_color='Mode.Sends.Bank.Available')
    # Shift + a scene button: that send to 0 on the tracks shown.
    send_reset_buttons = control_list(ButtonControl, control_count=NUM_SENDS)

    def __init__(self, *a, show_message=None, **k):
        self._show_message = show_message or (lambda *a: None)
        super(MixerComponent, self).__init__(*a, **k)
        self.on_num_sends_changed()

    @send_select_buttons.checked
    def send_select_buttons(self, button):
        self.send_index = button.index

    @send_reset_buttons.pressed
    def send_reset_buttons(self, button):
        index = button.index
        if index >= self.num_sends:
            return
        tracks = [strip.track for strip in self._channel_strips if liveobj_valid(strip.track)]
        for track in tracks:
            sends = track.mixer_device.sends
            if index < len(sends):
                sends[index].value = sends[index].min
        returns = self.song.return_tracks
        name = returns[index].name if index < len(returns) else 'send %s' % 'ABCDEFGH'[index]
        self._show_message('Paunchpad: send %s (%s) to 0 on the %d tracks shown' % ('ABCDEFGH'[index], name, len(tracks)))

    def on_num_sends_changed(self):
        self.send_select_buttons.active_control_count = clamp(self.num_sends, 0, NUM_SENDS)
        self.__on_return_track_color_changed.replace_subjects(self.song.return_tracks[:NUM_SENDS])
        self.on_send_index_changed()

    def on_send_index_changed(self):
        index = self.send_index
        if index is not None and index < self.send_select_buttons.active_control_count:
            self.send_select_buttons[index].is_checked = True
        self._update_send_select_button_colors()

    def _update_send_select_button_colors(self):
        for button, track in zip_longest(self.send_select_buttons, self.song.return_tracks[:NUM_SENDS]):
            if button is not None and liveobj_valid(track):
                button.checked_color = get_midi_color_value_for_track(track)

    @listens_group('color')
    def __on_return_track_color_changed(self, _):
        self._update_send_select_button_colors()
