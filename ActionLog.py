from __future__ import absolute_import, print_function, unicode_literals
import json
import logging
import time
from ableton.v2.base import EventObject, listens_group, liveobj_valid

from .Melodic import NOTE_NAMES
from .Sequencer import SYNC_RATE_NAMES, SYNC_RATES

logger = logging.getLogger(__name__)

# Everything that happens while you play, in Live's Log.txt, to caption videos
# afterwards (Config.py: LOG_ACTIONS). It only reads Live, it never changes it.
#
#   Paunchpad action: "track": what     one thing that changed, whatever changed it
#   Paunchpad says: text                what Live's status bar showed
#   Paunchpad press / release: Pad_0_7 vel 90     every pad (column_row) and button
#   Paunchpad moving: {"track|Send A": 0.53}      the controls moving now (LFOs), 0-1
#   Paunchpad notes: "track" {...}      all the notes of the playing clip, after a change
#   Paunchpad beat: 64.00 at 133.00 BPM           where the song is, to line up the music
TICK = 0.1                    # seconds between two looks at Live
SETTLED = 0.4                 # a control that hasn't moved for this long has arrived
MOVING_AFTER = 2.0            # moving for longer than this (an LFO): its values are written as it moves...
MOVING_EVERY = 0.5            # ...this often
NOTES_AFTER = 0.3             # notes are written once they've stopped changing
BEATS_EVERY = 16
MAX_ERRORS = 5                # then it stops, rather than fill the log
VIEW_NAMES = ('patterns', 'steps', 'pattern settings', 'velocity', 'probability', 'mutation', 'micro steps')


def shown(parameter, value):
    try:
        return parameter.str_for_value(value)
    except Exception:
        return '%.3f' % value


def length_name(beats):
    sixteenths = beats * 4.0
    if abs(sixteenths - round(sixteenths)) < 1e-3:
        return '%d sixteenths' % round(sixteenths)
    return '%.3f beats' % beats


class ActionLog(EventObject):

    def __init__(self, surface, clock=time.time):
        super(ActionLog, self).__init__()
        self._surface = surface
        self.song = surface.song
        self._clock = clock
        self._known = None            # {what: value} at the last look
        self._values = {}             # {parameter key: value}
        self._moves = {}              # {parameter key: [value before, started, last change, parameter, label]}
        self._last_moving = 0.0
        self._clips = []
        self._changed_notes = {}      # playing clip's index in _clips -> when its notes last changed
        self._beat = None
        self._errors = 0

    # --- What the surface hands over -------------------------------------

    def message(self, text):
        logger.info('Paunchpad says: %s', text)

    def midi(self, name, value, is_note_off):
        if is_note_off or value == 0:
            logger.info('Paunchpad release: %s', name)
        else:
            logger.info('Paunchpad press: %s vel %d', name, value)

    # --- Looking at Live --------------------------------------------------

    def tick(self):
        if self._errors >= MAX_ERRORS:
            return
        try:
            now = self._clock()
            self._look(now)
            self._look_at_controls(now)
            self._write_notes(now)
            self._write_beat()
        except Exception as e:
            # (e.g. a track deleted between two lines: the next look is fine again)
            self._errors += 1
            logger.info('Paunchpad action log: %r%s', e, ' (stopped)' if self._errors >= MAX_ERRORS else '')

    def _tracks(self):
        return [t for t in list(self.song.tracks) + list(self.song.return_tracks) if liveobj_valid(t)]

    @staticmethod
    def _playing_clip(track, index):
        slots = track.clip_slots
        clip = slots[index].clip if 0 <= index < len(slots) else None
        return clip if liveobj_valid(clip) else None

    def _look(self, now):
        """Compare what Live says with the last look; write each difference."""
        song = self.song
        state = {}

        def note(key, value, text):
            state[key] = (value, text)

        note('playing', bool(song.is_playing), 'Live plays' if song.is_playing else 'Live stopped')
        note('tempo', round(song.tempo, 2), 'tempo %.2f BPM' % song.tempo)
        note('recording', bool(song.session_record), 'session record %s' % ('on' if song.session_record else 'off'))
        note('metronome', bool(song.metronome), 'metronome %s' % ('on' if song.metronome else 'off'))
        key = (int(song.root_note) % 12, str(song.scale_name), bool(song.scale_mode))
        note('key', key, 'key %s %s%s' % (NOTE_NAMES[key[0]], key[1], '' if key[2] else ' (Scale mode off)'))
        selected = song.view.selected_track
        if liveobj_valid(selected):
            note('selected', selected.name, 'track selected: %s' % selected.name)

        clips = []
        regular = [t for t in song.tracks if liveobj_valid(t)]
        for i, track in enumerate(self._tracks()):
            name = track.name
            where = '"%s": ' % name

            def flag(what, value, on, off):
                note((i, name, what), bool(value), where + (on if value else off))
            flag('mute', track.mute, 'track muted', 'track unmuted')
            flag('solo', track.solo, 'solo on', 'solo off')
            if i >= len(regular):
                continue
            if track.can_be_armed:
                flag('arm', track.arm, 'armed', 'disarmed')
            index = track.playing_slot_index
            clip = self._playing_clip(track, index)
            if clip is None:
                note((i, name, 'clip'), None, where + 'no clip playing')
                continue
            note((i, name, 'clip'), index, where + 'clip "%s" plays (scene %d)' % (clip.name, index + 1))
            loop = (index, round(clip.loop_start, 4), round(clip.loop_end, 4))
            note((i, name, 'loop'), loop, where + 'loop is %s, from beat %g' % (length_name(clip.loop_end - clip.loop_start), clip.loop_start))
            if clip.is_midi_clip:
                clips.append((track, clip))
        self._look_at_paunchpad(note)

        if self._known is not None:
            for what, (value, text) in state.items():
                if what in self._known and self._known[what][0] != value:
                    logger.info('Paunchpad action: %s', text)
        else:
            logger.info('Paunchpad action log: on. %s', '; '.join(text for _, text in state.values()))
        self._known = state
        if [c for _, c in clips] != [c for _, c in self._clips]:
            before = [c for _, c in self._clips]
            self._clips = clips
            self._on_notes_changed.replace_subjects([c for _, c in clips])
            self._changed_notes = dict((k, now) for k, (_, c) in enumerate(clips) if c not in before)

    def _look_at_paunchpad(self, note):
        """What the Launchpad shows: views, rates, the selected sound, the mixer's mode and send."""
        surface = self._surface
        mode = surface._mixer_modes.selected_mode
        note('mixer', mode, 'bottom row: %s' % str(mode).replace('_', ' '))
        index = surface._mixer.send_index
        returns = self.song.return_tracks
        if isinstance(index, int) and 0 <= index < len(returns):
            note('send', index, 'sends shown: %s (%s)' % ('ABCDEFGHIJKL'[index % 12], returns[index].name))
        for kind, sequencers in (('drum', surface._drum_sequencers), ('melodic', surface._melodic_sequencers)):
            for mode, sequencer in sequencers.items():
                track = sequencer._track
                if not liveobj_valid(track):
                    continue
                where = '"%s": ' % track.name
                view = sequencer._view
                note((kind, mode, 'view'), view, where + 'view: %s' % (VIEW_NAMES[view] if 0 <= view < len(VIEW_NAMES) else view))
                rate = sequencer.step_length
                names = [n for n, r in zip(SYNC_RATE_NAMES, SYNC_RATES) if abs(r - rate) < 1e-4]
                note((kind, mode, 'rate'), round(rate, 4), where + 'step rate %s' % (names[0] if names else rate))
                if kind == 'drum':
                    sound = sequencer._selected_note
                    note((kind, mode, 'sound'), sound, where + 'sound selected: %s' % sequencer._sound_name(sound))

    # --- Volumes, pans and sends -------------------------------------------

    def _look_at_controls(self, now):
        values = {}
        returns = self.song.return_tracks
        for i, track in enumerate(self._tracks()):
            mixer = track.mixer_device
            controls = [('volume', mixer.volume), ('pan', mixer.panning)]
            controls += [('send %s' % (returns[j].name if j < len(returns) else j + 1), send) for j, send in enumerate(mixer.sends)]
            for label, parameter in controls:
                key = (i, track.name, label)
                value = values[key] = parameter.value
                before = self._values.get(key, value)
                if abs(value - before) > 1e-4:
                    if key not in self._moves:
                        self._moves[key] = [before, now, now, parameter, '"%s": %s' % (track.name, label)]
                    self._moves[key][2] = now
        self._values = values
        going = {}
        for key, (start, since, last, parameter, label) in list(self._moves.items()):
            if now - last >= SETTLED or key not in values:
                del self._moves[key]
                if key in values and liveobj_valid(parameter):
                    logger.info('Paunchpad action: %s %s -> %s (%.1f s)', label, shown(parameter, start),
                                shown(parameter, values[key]), last - since)
            elif now - since >= MOVING_AFTER:
                span = parameter.max - parameter.min
                going['%s|%s' % key[1:]] = round((values[key] - parameter.min) / span, 3) if span else 0.0
        if going and now - self._last_moving >= MOVING_EVERY:
            self._last_moving = now
            logger.info('Paunchpad moving: %s', json.dumps(going, sort_keys=True))

    # --- Notes -------------------------------------------------------------

    @listens_group('notes')
    def _on_notes_changed(self, clip):
        for k, (_, c) in enumerate(self._clips):
            if c == clip:
                self._changed_notes[k] = self._clock()

    def _write_notes(self, now):
        for k in [k for k, at in self._changed_notes.items() if now - at >= NOTES_AFTER]:
            del self._changed_notes[k]
            if k >= len(self._clips):
                continue
            track, clip = self._clips[k]
            if not liveobj_valid(clip) or not liveobj_valid(track):
                continue
            start, end = clip.loop_start, clip.loop_end
            notes = [[round(n.start_time, 3), n.pitch, round(n.duration, 3), int(round(n.velocity)), round(n.probability, 3),
                      int(round(n.velocity_deviation))] + ([1] if n.mute else [])
                     for n in clip.get_notes_extended(0, 128, start, max(0.001, end - start))]
            logger.info('Paunchpad notes: "%s" %s', track.name,
                        json.dumps({'loop': [round(start, 3), round(end, 3)], 'start_pitch_length_velocity_chance_random': sorted(notes)},
                                   separators=(',', ':')))

    def _write_beat(self):
        if self.song.is_playing:
            beat = self.song.current_song_time
            block = int(beat // BEATS_EVERY)
            if block != self._beat:
                self._beat = block
                logger.info('Paunchpad beat: %.2f at %.2f BPM', beat, self.song.tempo)
        else:
            self._beat = None
