import env  # noqa: sets sys.path and the Live stub
import sys, logging, traceback
import Live
import mock_live as M

import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
logging.basicConfig(level=logging.WARNING)

ERRORS = []


def _report_notification_violations():
    # Changes Live would refuse ("Changes cannot be triggered by notifications").
    print('notification violations:', len(M.VIOLATIONS), sorted(set(M.VIOLATIONS)))


import atexit
atexit.register(_report_notification_violations)


def _capture_excepthook(*exc):
    ERRORS.append(''.join(traceback.format_exception(*exc)))


APP = M.Application()
Live.Application.get_application = lambda: APP


def make(num_tracks=10, num_scenes=10, num_returns=2, song=None):
    """A new Paunchpad instance, on a new mock Set or on `song` (like reopening a Set)."""
    import Paunchpad
    song = song or M.Song(num_tracks, num_scenes, num_returns)
    c = M.CInstance(song)
    cs = Paunchpad.create_instance(c)
    c.surface = cs
    rebuild(cs)
    cs.port_settings_changed()
    tick(cs, 10)
    for fader in faders(cs):
        fader._clock = lambda: CLOCK[0]
    for sequencer in list(cs._melodic_sequencers.values()) + list(cs._drum_sequencers.values()):
        sequencer._clock = lambda: CLOCK[0]
    return cs, song, c


# Fake time for fader glides and double taps, advanced by step_faders() and
# by every press (so separate presses never count as a double tap).
CLOCK = [0.0]


def faders(cs):
    e = cs._elements
    return [f for m in (e.volume_faders, e.pan_faders, e.send_faders, e.device_faders) for f in m.nested_control_elements()]


def step_faders(cs, seconds=0.015):
    """Advance fake time and fire the glide timer of every gliding fader."""
    CLOCK[0] += seconds
    for fader in faders(cs):
        if fader._glide_target is not None:
            fader._on_glide_timer()


def settle_faders(cs):
    """Run every fader glide to its end."""
    for _ in range(10000):
        if not any(f._glide_target is not None for f in faders(cs)):
            return
        step_faders(cs)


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


def press(cs, kind, ident, value=127, channel=0, settle=True, dt=1.0):
    """
    Send a message from the device, translated the way Live's MIDI map would.
    Fader glides run to their end unless `settle` is False. Fake time moves
    on by `dt` seconds first.
    """
    CLOCK[0] += dt
    if cs._c_instance.needs_rebuild:
        rebuild(cs)
    from ableton.v2.control_surface import MIDI_CC_TYPE, MIDI_NOTE_TYPE
    msg_type = MIDI_NOTE_TYPE if kind == 'note' else MIDI_CC_TYPE
    channel, ident = cs._harness_translations.get((msg_type, channel, ident), (channel, ident))
    status = (0x90 if kind == 'note' else 0xB0) + channel
    cs.receive_midi((status, ident, value))
    if settle:
        settle_faders(cs)


def release(cs, kind, ident):
    press(cs, kind, ident, 0, dt=0.0)


def tap(cs, kind, ident, dt=1.0):
    press(cs, kind, ident, dt=dt)
    release(cs, kind, ident)


def hold(cs, kind, ident):
    press(cs, kind, ident)
