from __future__ import absolute_import, print_function, unicode_literals
import logging
import math
from ableton.v2.base import liveobj_valid

logger = logging.getLogger(__name__)

# Recording automation from the Launchpad into the playing clip (clip envelopes,
# as if drawn in Live's clip view). Values are written at the playhead in
# slices of RESOLUTION beats (1/64 of a 4/4 bar), and only while a control is
# being touched: the rest of the envelope is kept ("touch" style).
RESOLUTION = 0.0625
# Automated parameters' pads glow with a rainbow LFO: red, green and blue are
# three sine waves a third of a cycle apart, RAINBOW_RATE cycles a second.
RAINBOW_RATE = 1.5
RAINBOW_FRAME_MS = 40


def automation_name(parameter):
    """'Bass Drum: Level': the device (or, for a send, the chain) and the parameter."""
    try:
        owner = parameter.canonical_parent
        if hasattr(owner, 'volume'):             # a mixer's send or volume: name its chain / track
            owner = owner.canonical_parent
        return '%s: %s' % (owner.name, parameter.name)
    except (AttributeError, RuntimeError):
        return getattr(parameter, 'name', '?')


def rainbow_rgb(seconds, phase=0.0):
    """The rainbow LFO colour at a time, as 0-127 RGB (MIDI data bytes)."""
    angle = 2 * math.pi * (seconds * RAINBOW_RATE + phase)
    return tuple(int(round(63.5 + 63.5 * math.sin(angle + k * 2 * math.pi / 3))) for k in range(3))


class AutomationRecorder(object):

    def __init__(self):
        self._last = {}          # parameter -> (slice start, value) last written

    @staticmethod
    def envelope(clip, parameter, create=False):
        """The clip's envelope for a parameter (created if asked). Creating it
        before the parameter moves makes it start from the untouched value."""
        if not (liveobj_valid(clip) and liveobj_valid(parameter)):
            return None
        try:
            envelope = clip.automation_envelope(parameter)
            if envelope is None and create:
                envelope = clip.create_automation_envelope(parameter)
            return envelope
        except (AttributeError, RuntimeError) as e:
            logger.info('Paunchpad automation: no envelope for %s (%s)', getattr(parameter, 'name', '?'), e)
            return None

    def prepare(self, clip, parameter):
        """Call before a control changes a parameter."""
        self.envelope(clip, parameter, create=True)

    def write(self, clip, parameter):
        """Write the parameter's value at the playhead (if the clip is playing)."""
        if not (liveobj_valid(clip) and clip.is_playing and liveobj_valid(parameter)):
            return False
        envelope = self.envelope(clip, parameter, create=True)
        if envelope is None:
            return False
        start = int(clip.playing_position / RESOLUTION) * RESOLUTION
        value = parameter.value
        if self._last.get(parameter) == (start, value):
            return True
        try:
            envelope.insert_step(start, RESOLUTION, value)
        except (AttributeError, RuntimeError) as e:
            logger.info('Paunchpad automation: could not write %s (%s)', getattr(parameter, 'name', '?'), e)
            return False
        self._last[parameter] = (start, value)
        return True

    def forget(self, parameter):
        self._last.pop(parameter, None)

    @staticmethod
    def clear(clip, parameters):
        """Delete these parameters' automation from the clip; returns how many had some."""
        cleared = 0
        for parameter in parameters:
            if liveobj_valid(parameter) and AutomationRecorder.envelope(clip, parameter) is not None:
                try:
                    clip.clear_envelope(parameter)
                    cleared += 1
                except (AttributeError, RuntimeError):
                    pass
        return cleared


def copy_range(clip, parameters, source, target, length):
    """Copy the automation of these parameters from source..source+length to
    target (in RESOLUTION slices); returns how many parameters had some."""
    copied = 0
    slices = max(1, int(math.ceil(length / RESOLUTION - 1e-6)))
    for parameter in parameters:
        envelope = AutomationRecorder.envelope(clip, parameter)
        if envelope is None:
            continue
        values = [envelope.value_at_time(source + k * RESOLUTION + RESOLUTION / 2.0) for k in range(slices)]
        for k, value in enumerate(values):
            envelope.insert_step(target + k * RESOLUTION, RESOLUTION, value)
        copied += 1
    return copied


def chain_parameters(chain):
    """Every parameter of a Drum Rack chain: its devices' (nested racks
    included) and its mixer's (volume, pan, sends)."""
    parameters = []

    def add_device(device):
        parameters.extend(device.parameters)
        for inner in getattr(device, 'chains', ()) if getattr(device, 'can_have_chains', False) else ():
            for d in inner.devices:
                add_device(d)

    if liveobj_valid(chain):
        for device in chain.devices:
            add_device(device)
        mixer = getattr(chain, 'mixer_device', None)
        if mixer is not None:
            for name in ('volume', 'panning'):
                if getattr(mixer, name, None) is not None:
                    parameters.append(getattr(mixer, name))
            parameters.extend(getattr(mixer, 'sends', ()))
    return [p for p in parameters if liveobj_valid(p)]
