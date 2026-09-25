import env  # noqa: sets sys.path and the Live stub
import sys, logging, traceback
import Live
import mock_live as M

import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
logging.basicConfig(level=logging.WARNING)

ERRORS = []


def _capture_excepthook(*exc):
    ERRORS.append(''.join(traceback.format_exception(*exc)))


APP = M.Application()
Live.Application.get_application = lambda: APP


def make(num_tracks=10, num_scenes=10, num_returns=2):
    import Paunchpad
    song = M.Song(num_tracks, num_scenes, num_returns)
    c = M.CInstance(song)
    cs = Paunchpad.create_instance(c)
    c.surface = cs
    rebuild(cs)
    cs.port_settings_changed()
    tick(cs, 10)
    return cs, song, c


def rebuild(cs):
    """Rebuild the MIDI map like Live does, recording note/CC translations."""
    translations = {}

    def translate(msg_type, from_identifier, from_channel, to_identifier, to_channel):
        translations[(msg_type, from_channel, from_identifier)] = (to_channel, to_identifier)

    cs._translate_message = translate
    cs.build_midi_map(object())
    cs._harness_translations = translations
    cs._c_instance.needs_rebuild = False


def tick(cs, n=1):
    for _ in range(n):
        cs.update_display()


class Led(object):
    """Latest LED state per (status_type, id) from sent MIDI (channel 0 static, 1 flash, 2 pulse)."""
    def __init__(self, c):
        self.c = c

    def state(self):
        s = {}
        for msg in self.c.sent:
            if len(msg) == 3:
                kind = 'note' if msg[0] & 0xF0 == 0x90 else 'cc' if msg[0] & 0xF0 == 0xB0 else None
                if kind:
                    s.setdefault((kind, msg[1]), {})[msg[0] & 0x0F] = msg[2]
        return s

    def get(self, kind, ident):
        return self.state().get((kind, ident), {})


def press(cs, kind, ident, value=127, channel=0):
    """Send a message from the device, translated the way Live's MIDI map would."""
    if cs._c_instance.needs_rebuild:
        rebuild(cs)
    from ableton.v2.control_surface import MIDI_CC_TYPE, MIDI_NOTE_TYPE
    msg_type = MIDI_NOTE_TYPE if kind == 'note' else MIDI_CC_TYPE
    channel, ident = cs._harness_translations.get((msg_type, channel, ident), (channel, ident))
    status = (0x90 if kind == 'note' else 0xB0) + channel
    cs.receive_midi((status, ident, value))


def release(cs, kind, ident):
    press(cs, kind, ident, 0)


def tap(cs, kind, ident):
    press(cs, kind, ident)
    release(cs, kind, ident)


def hold(cs, kind, ident):
    press(cs, kind, ident)
