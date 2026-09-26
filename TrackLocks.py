from __future__ import absolute_import, print_function, unicode_literals
from ableton.v2.base import liveobj_valid

# Each sequencer's track lock is saved in the Live Set, as a tag on the locked
# track (Track.set_data), so it survives reopening the Set and follows the
# track when tracks are moved. The tag lists the sequencers locked to it.
DATA_KEY = 'paunchpad_sequencers'


def _tags(track):
    try:
        data = track.get_data(DATA_KEY, '')
    except (AttributeError, RuntimeError):
        return []
    return [tag for tag in (data or '').split(',') if tag]


def _set_tags(track, tags):
    try:
        track.set_data(DATA_KEY, ','.join(tags))
    except (AttributeError, RuntimeError):
        pass


def saved_lock(song, key):
    """The track the sequencer `key` was locked to when the Set was saved, or None."""
    if key is None:
        return None
    for track in song.tracks:
        if liveobj_valid(track) and key in _tags(track):
            return track
    return None


def save_lock(song, key, track):
    """Remember that the sequencer `key` is locked to `track` (writes only on change)."""
    if key is None:
        return
    for other in song.tracks:
        tags = _tags(other)
        if other == track and key not in tags:
            _set_tags(other, tags + [key])
        elif other != track and key in tags:
            _set_tags(other, [tag for tag in tags if tag != key])
