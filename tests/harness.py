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
    cs.build_midi_map(object())
    cs.port_settings_changed()
    tick(cs, 10)
    return cs, song, c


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


def press(cs, kind, ident, value=127):
    status = 0x90 if kind == 'note' else 0xB0
    cs.receive_midi((status, ident, value))


def release(cs, kind, ident):
    press(cs, kind, ident, 0)


def tap(cs, kind, ident):
    press(cs, kind, ident)
    release(cs, kind, ident)


def hold(cs, kind, ident):
    press(cs, kind, ident)
