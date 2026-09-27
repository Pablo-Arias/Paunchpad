# Mock Live Object Model for driving the script offline.
from collections import defaultdict
import Live


class MidiNoteSpecification(object):
    def __init__(self, pitch, start_time, duration, velocity=100, mute=False, probability=1.0,
                 velocity_deviation=0.0, release_velocity=64):
        self.pitch, self.start_time, self.duration, self.velocity = pitch, start_time, duration, velocity
        self.mute, self.probability, self.velocity_deviation = mute, probability, velocity_deviation


Live.Clip.MidiNoteSpecification = MidiNoteSpecification


class MidiNote(object):
    _next_id = [1]

    def __init__(self, spec):
        self.note_id = MidiNote._next_id[0]
        MidiNote._next_id[0] += 1
        for k in ('pitch', 'start_time', 'duration', 'velocity', 'mute', 'probability', 'velocity_deviation'):
            setattr(self, k, getattr(spec, k))

    def copy(self):
        n = MidiNote.__new__(MidiNote)
        n.__dict__.update(self.__dict__)
        return n

    def __repr__(self):
        return '<Note p%d t%.3f d%.3f v%d pr%.2f>' % (self.pitch, self.start_time, self.duration, self.velocity, self.probability)

ACCESSED_MISSING = defaultdict(set)


class Fallback(object):
    """Returned for attributes the mock doesn't model: falsy, callable, empty."""
    def __init__(self, owner=None, name=''): self._n = name
    def __getattr__(self, n):
        if n.startswith('__'): raise AttributeError(n)
        return Fallback(name=self._n + '.' + n)
    def __call__(self, *a, **k): return None
    def __iter__(self): return iter(())
    def __len__(self): return 0
    def __bool__(self): return False
    def __int__(self): return 0
    def __float__(self): return 0.0
    def __index__(self): return 0
    def __eq__(self, o): return o is self
    def __ne__(self, o): return o is not self
    def __lt__(self, o): return False
    def __gt__(self, o): return False
    def __hash__(self): return id(self)
    def __repr__(self): return '<Fallback %s>' % self._n


# Live refuses changes to the Set made from inside a notification ("Changes
# cannot be triggered by notifications"): the mock does too, and records each
# one. View changes (selection, the blue hand) are allowed, as in Live.
RESTRICTED_IN_NOTIFICATIONS = frozenset((
    'arm', 'implicit_arm', 'mute', 'solo', 'value', 'loop_start', 'loop_end', 'start_marker', 'end_marker',
    'color', 'name', 'tempo', 'root_note', 'scale_name', 'scale_mode', 'enabled', 'repeat_rate'))
NOTIFYING = [0]
STRICT_NOTIFICATIONS = [True]
VIOLATIONS = []


class LiveObj(object):
    # None = any property is listenable; otherwise only these (as in Live's API).
    LISTENABLE = None

    def __init__(self, **props):
        object.__setattr__(self, '_listeners', defaultdict(list))
        for k, v in props.items():
            object.__setattr__(self, k, v)

    # True: like Live, attributes the class doesn't have raise AttributeError
    # (instead of returning a Fallback), so hasattr() checks behave as in Live.
    STRICT = False

    def __getattr__(self, name):
        if name.startswith('__'):
            raise AttributeError(name)
        if type(self).STRICT and not (name.startswith('add_') or name.startswith('remove_') or name.endswith('_has_listener')):
            raise AttributeError('%s has no attribute %r' % (type(self).__name__, name))
        if name.startswith('add_') and name.endswith('_listener'):
            prop = name[4:-9]
            if self.LISTENABLE is not None and prop not in self.LISTENABLE:
                raise AttributeError('%s has no listenable property %r (not in the Live API)' % (type(self).__name__, prop))
            return lambda f: self._listeners[prop].append(f)
        if name.startswith('remove_') and name.endswith('_listener'):
            prop = name[7:-9]
            return lambda f: self._listeners[prop].remove(f)
        if name.endswith('_has_listener'):
            prop = name[:-13]
            return lambda f: f in self._listeners[prop]
        ACCESSED_MISSING[type(self).__name__].add(name)
        return Fallback(name=type(self).__name__ + '.' + name)

    def __setattr__(self, name, value):
        if name in RESTRICTED_IN_NOTIFICATIONS and NOTIFYING[0] and STRICT_NOTIFICATIONS[0]:
            VIOLATIONS.append('%s.%s' % (type(self).__name__, name))
            raise RuntimeError('Changes cannot be triggered by notifications. You will need to defer your response.')
        object.__setattr__(self, name, value)
        if not name.startswith('_'):
            self.notify(name)

    def notify(self, prop):
        # Like Live: a script can't change the Live Set from inside a notification.
        NOTIFYING[0] += 1
        try:
            for f in list(self._listeners[prop]):
                f()
        finally:
            NOTIFYING[0] -= 1


class Parameter(LiveObj):
    def __init__(self, name, value=0.0, min=0.0, max=1.0, is_quantized=False, parent=None):
        if isinstance(is_quantized, LiveObj):  # tolerate positional parent
            is_quantized, parent = False, is_quantized
        super(Parameter, self).__init__(
            name=name, original_name=name, value=value, min=min, max=max, default_value=value,
            is_quantized=is_quantized, is_enabled=True, canonical_parent=parent, value_items=(),
            automation_state=0, state=0)

    def __str__(self): return '%s=%.2f' % (self.name, self.value)

    def re_enable_automation(self):
        # Live: back from "overridden" (2) to playing its automation (1).
        self.automation_state = 1
        self.reenabled = self.__dict__.get('reenabled', 0) + 1

    def str_for_value(self, value):
        # Mixer volumes and sends show dB, on a curve like Live's (0.85 = 0 dB).
        if self.name == 'Volume' or self.name.startswith('Send'):
            import math
            return '-inf dB' if value <= 0 else '%.1f dB' % (40 * math.log10(value / 0.85))
        return '%.2f' % value


class NoteVector(list):
    """Live's MidiNoteVector (what get_notes_extended returns): the only thing
    apply_note_modifications accepts."""


class ClipView(object):
    """Clip.view: which envelope Live's clip view shows."""
    def __init__(self):
        self.envelope_shown = False
        self.envelope_parameter = None

    def show_envelope(self): self.envelope_shown = True
    def select_envelope_parameter(self, parameter): self.envelope_parameter = parameter


class Clip(LiveObj):
    def __init__(self, slot, color):
        super(Clip, self).__init__(
            canonical_parent=slot, color=color, color_index=5, is_playing=False, is_triggered=False,
            is_recording=False, is_midi_clip=True, is_audio_clip=False, name='clip', length=4.0,
            loop_start=0.0, loop_end=4.0, looping=True, will_record_on_start=False, muted=False,
            playing_status=0, is_arrangement_clip=False, playing_position=0.0, end_marker=4.0,
            start_marker=0.0)
        object.__setattr__(self, '_notes', [])
        self.fired = 0
        object.__setattr__(self, 'view', ClipView())

    def move_playing_pos(self, beats):
        if self.is_playing:
            self.playing_position += beats

    def fire(self):
        self.fired += 1
        self.is_triggered = True
        self.canonical_parent.fired += 1

    def set_fire_button_state(self, state):
        if state:
            self.fire()

    def quantize(self, *a): self.quantized = True

    # When set, 'notes' notifications are held back (as Live may deliver them
    # after the script's own edit), until flush_notes() is called.
    defer_notes = False

    def _notes_changed(self):
        if Clip.defer_notes:
            object.__setattr__(self, '_pending_notes', True)
        else:
            self.notify('notes')

    def flush_notes(self):
        if getattr(self, '_pending_notes', False):
            object.__setattr__(self, '_pending_notes', False)
            self.notify('notes')

    # --- Live 12 note API
    def get_notes_extended(self, from_pitch, pitch_span, from_time, time_span):
        return NoteVector(n.copy() for n in self._notes
                          if from_pitch <= n.pitch < from_pitch + pitch_span and from_time <= n.start_time < from_time + time_span)

    def add_new_notes(self, specs):
        new = [MidiNote(sp) for sp in specs]
        self._notes.extend(new)
        self._notes_changed()
        return [n.note_id for n in new]

    def remove_notes_by_id(self, ids):
        self._notes = [n for n in self._notes if n.note_id not in ids]
        self._notes_changed()

    def remove_notes_extended(self, from_pitch, pitch_span, from_time, time_span):
        gone = set(n.note_id for n in self.get_notes_extended(from_pitch, pitch_span, from_time, time_span))
        self.remove_notes_by_id(gone)

    def apply_note_modifications(self, notes):
        # Like Live: only the note vector get_notes_extended returned (a list raises
        # Boost.Python's ArgumentError).
        if not isinstance(notes, NoteVector):
            raise TypeError('Python argument types in Clip.apply_note_modifications(Clip, %s) did not match C++ signature'
                            % type(notes).__name__)
        by_id = dict((n.note_id, n) for n in notes)
        for i, n in enumerate(self._notes):
            if n.note_id in by_id:
                self._notes[i] = by_id[n.note_id].copy()
        self._notes_changed()
    def duplicate_loop(self): self.doubled = True

    # --- Clip automation (envelopes), as in Live's API
    def _envelopes(self):
        return self.__dict__.setdefault('_envelope_map', {})

    def automation_envelope(self, parameter):
        return self._envelopes().get(id(parameter))

    def create_automation_envelope(self, parameter):
        envelope = self._envelopes().get(id(parameter))
        if envelope is None:
            envelope = self._envelopes()[id(parameter)] = Envelope(parameter.value)
        return envelope

    def clear_envelope(self, parameter):
        self._envelopes().pop(id(parameter), None)

    def clear_all_envelopes(self):
        self._envelopes().clear()


class Envelope(object):
    """A clip envelope: a starting value (the parameter's when it was created) and steps."""
    def __init__(self, initial):
        self.initial = initial
        self.steps = {}                  # start time -> (duration, value)

    def insert_step(self, time, duration, value):
        self.steps[round(time, 6)] = (duration, value)

    def value_at_time(self, time):
        for start, (duration, value) in self.steps.items():
            if start <= time < start + duration:
                return value
        return self.initial


class ClipSlot(LiveObj):
    def __init__(self, track, has_clip=False, color=0xFF0000):
        super(ClipSlot, self).__init__(
            canonical_parent=track, has_clip=False, clip=None, is_playing=False, is_triggered=False,
            is_recording=False, has_stop_button=True, controls_other_clips=False, color=None,
            color_index=None, playing_status=0, is_group_slot=False, will_record_on_start=False)
        self.fired = 0
        if has_clip:
            self.clip = Clip(self, color)
            self.has_clip = True

    def fire(self, *a, **k):
        if self.clip:
            self.clip.fire()
        else:
            self.fired += 1

    def stop(self): self.stopped = True

    def delete_clip(self):
        self.clip = None
        self.has_clip = False

    def create_clip(self, length):
        clip = Clip(self, 0x00FF00)
        clip.loop_end = clip.end_marker = clip.length = length
        self.clip = clip
        self.has_clip = True

    def duplicate_clip_to(self, target):
        target.create_clip(self.clip.loop_end)
        target.clip.add_new_notes([MidiNoteSpecification(n.pitch, n.start_time, n.duration, n.velocity)
                                   for n in self.clip._notes])

    def set_fire_button_state(self, state):
        if state:
            self.fire()


class MixerDevice(LiveObj):
    STRICT = True

    def __init__(self, track, num_sends):
        super(MixerDevice, self).__init__(canonical_parent=track)
        self.volume = Parameter('Volume', 0.85, parent=self)
        self.panning = Parameter('Pan', 0.0, -1.0, 1.0, parent=self)
        self.sends = tuple(Parameter('Send %s' % 'ABCDEFGH'[i], 0.0, parent=self) for i in range(num_sends))
        self.track_activator = Parameter('Activator', 1.0, parent=self, is_quantized=True)
        self.crossfade_assign = 1


class Device(LiveObj):
    def __init__(self, track, name, num_params=17):
        super(Device, self).__init__(canonical_parent=track, name=name, class_name='PluginDevice',
                                     class_display_name=name, type=1, can_have_chains=False,
                                     can_have_drum_pads=False, is_active=True)
        self.parameters = tuple(
            [Parameter('Device On', 1.0, parent=self, is_quantized=True)] +
            [Parameter('P%d' % i, 0.5, parent=self) for i in range(1, num_params)])
        self.view = LiveObj(is_collapsed=False, canonical_parent=self)


class Simpler(LiveObj):
    PARAMS = (('Device On', 1.0, 0.0, 1.0, True), ('Filter Freq', 0.5, 0.0, 1.0, False),
              ('Filter Res', 0.2, 0.0, 1.0, False), ('S Start', 0.0, 0.0, 1.0, False),
              ('S Length', 1.0, 0.0, 1.0, False), ('Ve Attack', 0.0, 0.0, 1.0, False),
              ('Ve Release', 0.5, 0.0, 1.0, False), ('Transpose', 0.0, -48.0, 48.0, False),
              ('Volume', 0.5, 0.0, 1.0, False), ('Filter Type', 0.0, 0.0, 3.0, True))

    def __init__(self, chain, name):
        super(Simpler, self).__init__(canonical_parent=chain, name=name, class_name='OriginalSimpler',
                                      class_display_name='Simpler', type=1, can_have_chains=False,
                                      can_have_drum_pads=False, is_active=True)
        self.parameters = tuple(Parameter(n, v, lo, hi, q, parent=self) for n, v, lo, hi, q in self.PARAMS)
        self.view = LiveObj(is_collapsed=False, canonical_parent=self)


class ChainMixerDevice(LiveObj):
    STRICT = True


class Chain(LiveObj):
    STRICT = True
    NUM_RETURN_CHAINS = 2   # sends each drum chain has (one per rack return chain)

    def __init__(self, pad):
        super(Chain, self).__init__(canonical_parent=pad, name=pad.name, color=0xFF0000, mute=False, solo=False)
        self.devices = (Simpler(self, 'Simpler %d' % pad.note),)
        self.mixer_device = ChainMixerDevice(canonical_parent=self)
        self.mixer_device.sends = tuple(Parameter('Send %d' % (i + 1), 0.0, parent=self.mixer_device)
                                        for i in range(Chain.NUM_RETURN_CHAINS))


class DrumPad(LiveObj):
    STRICT = True

    def __init__(self, note, filled):
        super(DrumPad, self).__init__(note=note, mute=False, solo=False, name='Pad %d' % note)
        self.chains = (Chain(self),) if filled else ()


class DrumRack(Device):
    def __init__(self, track, filled_notes):
        super(DrumRack, self).__init__(track, 'Drum Rack')
        object.__setattr__(self, 'can_have_drum_pads', True)
        object.__setattr__(self, 'can_have_chains', True)
        object.__setattr__(self, 'class_name', 'DrumGroupDevice')
        object.__setattr__(self, 'has_macro_mappings', True)
        self.parameters = tuple([Parameter('Device On', 1.0, parent=self, is_quantized=True)] +
                                [Parameter(n, 0.5, parent=self) for n in ('Kick Tune', 'Snare Decay', 'Hat Tone', 'Reverb')])
        self.drum_pads = tuple(DrumPad(i, i in filled_notes) for i in range(128))
        self.view = LiveObj(selected_drum_pad=self.drum_pads[36], drum_pads_scroll_position=9, canonical_parent=self,
                            is_showing_chain_devices=False,
                            selected_chain=self.drum_pads[36].chains[0] if self.drum_pads[36].chains else None)
        for pad in self.drum_pads:
            object.__setattr__(pad, 'canonical_parent', self)
        self.chains = tuple(c for p in self.drum_pads for c in p.chains)
        self.return_chains = tuple(LiveObj(name='Return %d' % (i + 1), color=(0x00FF00, 0xFFA500)[i], canonical_parent=self)
                                   for i in range(Chain.NUM_RETURN_CHAINS))
        self.visible_drum_pads = self.drum_pads[36:52]


class Track(LiveObj):
    def __init__(self, song, name, color, num_scenes, num_sends, clips=(), is_return=False):
        super(Track, self).__init__(
            canonical_parent=song, name=name, color=color, color_index=3, mute=False, solo=False,
            arm=False, can_be_armed=not is_return, implicit_arm=False, fold_state=False,
            is_foldable=False, is_grouped=False, is_visible=True, playing_slot_index=-1,
            fired_slot_index=-1, has_midi_input=True, has_audio_output=True, has_midi_output=False,
            has_audio_input=False, muted_via_solo=False, is_frozen=False, is_part_of_selection=False,
            output_meter_level=0.0, output_meter_left=0.0, output_meter_right=0.0, group_track=None,
            input_routing_type=None, available_input_routing_types=(), current_monitoring_state=1,
            can_show_chains=False, is_showing_chains=False)
        self.clip_slots = tuple(ClipSlot(self, i in clips, color) for i in range(num_scenes))
        self.mixer_device = MixerDevice(self, num_sends)
        self.devices = (Device(self, name + ' Dev'),)
        self.view = LiveObj(selected_device=self.devices[0], device_insert_mode=0, canonical_parent=self,
                            is_collapsed=False)

    def stop_all_clips(self, *a):
        self.stopped = True

    # Script data saved in the Live Set (Track.get_data / set_data).
    def get_data(self, key, default):
        return self.__dict__.setdefault('_data', {}).get(key, default)

    def set_data(self, key, value):
        self.__dict__.setdefault('_data', {})[key] = value

    def __repr__(self): return '<Track %s>' % self.name


class Scene(LiveObj):
    def __init__(self, song, index):
        super(Scene, self).__init__(canonical_parent=song, name='Scene %d' % index, color=0x00FF00,
                                    color_index=1, is_triggered=False, is_empty=False, tempo=-1)
        self.index = index
        self.fired = 0

    def fire(self, *a, **k): self.fired += 1
    def set_fire_button_state(self, state):
        if state:
            self.fire()
    def fire_as_selected(self, *a, **k): self.fired += 1


class Song(LiveObj):
    def __init__(self, num_tracks=10, num_scenes=10, num_returns=2):
        super(Song, self).__init__(
            is_playing=False, record_mode=False, session_record=False, session_record_status=Live.Song.SessionRecordStatus.off,
            metronome=False, overdub=False, can_undo=True, can_redo=True, tempo=120.0,
            clip_trigger_quantization=4, midi_recording_quantization=0, session_automation_record=False,
            re_enable_automation_enabled=False, arrangement_overdub=False, can_capture_midi=True,
            signature_numerator=4, signature_denominator=4, current_song_time=0.0, nudge_up=False,
            nudge_down=False, loop=False, punch_in=False, punch_out=False, back_to_arranger=False,
            count_in_duration=0, is_counting_in=False, exclusive_arm=True, exclusive_solo=True,
            select_on_launch=True, swing_amount=0.0, appointed_device=None,
            root_note=0, scale_name='Major', scale_intervals=(0, 2, 4, 5, 7, 9, 11), scale_mode=True)
        colors = [0xFF3636, 0xF66C03, 0x99724B, 0xFFF034, 0x87FF67, 0x3DC300, 0x00BFAF, 0x19E9FF,
                  0x10A4EE, 0x886CE4, 0xB677C6, 0xFF39D4]
        self.tracks = tuple(Track(self, 'T%d' % i, colors[i % len(colors)], num_scenes, num_returns,
                                  clips=(0, 1, i % num_scenes)) for i in range(num_tracks))
        self.visible_tracks = self.tracks
        self.return_tracks = tuple(Track(self, 'R%d' % i, colors[(i + 5) % len(colors)], num_scenes, num_returns,
                                         is_return=True) for i in range(num_returns))
        self.master_track = Track(self, 'Master', 0xFFFFFF, num_scenes, 0, is_return=True)
        self.scenes = tuple(Scene(self, i) for i in range(num_scenes))
        for scene in self.scenes:
            object.__setattr__(scene, 'clip_slots', tuple(t.clip_slots[scene.index] for t in self.tracks))
        self.view = SongView(selected_track=self.tracks[0], selected_scene=self.scenes[0],
                            highlighted_clip_slot=self.tracks[0].clip_slots[0], detail_clip=None,
                            selected_parameter=None, selected_chain=None, follow_song=False,
                            draw_mode=True, canonical_parent=self, selected_device=None)
        object.__setattr__(self.view, 'select_device', self._select_device)
        self.log = []

    # Script data saved in the Live Set (Song.get_data / set_data).
    def get_data(self, key, default):
        return self.__dict__.setdefault('_data', {}).get(key, default)

    def set_data(self, key, value):
        self.__dict__.setdefault('_data', {})[key] = value

    def _select_device(self, device, should_appoint=True):
        self.view.selected_device = device
        if should_appoint:
            self.appointed_device = device

    def begin_undo_step(self): pass
    def end_undo_step(self): pass
    def __setattr__(self, name, value):
        if name == 'scale_name':  # Live keeps the intervals in step with the name
            intervals = dict(LIVE_SCALES).get(value)
            if intervals is None:
                raise RuntimeError('unknown scale %r' % value)
            # _stale_intervals: in case Live's intervals lag behind the name for a moment.
            if not self.__dict__.get('_stale_intervals'):
                object.__setattr__(self, 'scale_intervals', intervals)
        LiveObj.__setattr__(self, name, value)

    def undo(self): self.log.append('undo')
    def re_enable_automation(self):
        self.log.append('re_enable_automation'); self.re_enable_automation_enabled = False
    def redo(self): self.log.append('redo')
    def tap_tempo(self): self.log.append('tap_tempo')
    def continue_playing(self): self.log.append('continue'); self.is_playing = True
    def start_playing(self): self.log.append('start'); self.is_playing = True
    def stop_playing(self): self.log.append('stop'); self.is_playing = False
    def stop_all_clips(self, *a): self.log.append('stop_all_clips')
    def capture_midi(self, *a): self.log.append('capture_midi')
    def capture_and_insert_scene(self, *a): self.log.append('capture_scene')
    def duplicate_scene(self, i): self.log.append('duplicate_scene %d' % i)
    def delete_scene(self, i): self.log.append('delete_scene %d' % i)
    def create_scene(self, i): self.log.append('create_scene %d' % i)
    def trigger_session_record(self, *a): self.log.append('trigger_session_record')
    def is_cue_point_selected(self): return False


class SongView(LiveObj):
    # Song.View listeners in Live 12's API (there is no highlighted_clip_slot listener).
    LISTENABLE = {'detail_clip', 'draw_mode', 'follow_song', 'selected_chain', 'selected_parameter',
                  'selected_scene', 'selected_track'}


# Live 12's scales (with the names Live uses), for Live.Song.get_all_scales_ordered()
LIVE_SCALES = (('Major', (0, 2, 4, 5, 7, 9, 11)), ('Minor', (0, 2, 3, 5, 7, 8, 10)),
               ('Dorian', (0, 2, 3, 5, 7, 9, 10)), ('Mixolydian', (0, 2, 4, 5, 7, 9, 10)),
               ('Lydian', (0, 2, 4, 6, 7, 9, 11)), ('Phrygian', (0, 1, 3, 5, 7, 8, 10)),
               ('Locrian', (0, 1, 3, 5, 6, 8, 10)), ('Whole Tone', (0, 2, 4, 6, 8, 10)),
               ('Half-whole Dim.', (0, 1, 3, 4, 6, 7, 9, 10)), ('Whole-half Dim.', (0, 2, 3, 5, 6, 8, 9, 11)),
               ('Minor Blues', (0, 3, 5, 6, 7, 10)), ('Minor Pentatonic', (0, 3, 5, 7, 10)),
               ('Major Pentatonic', (0, 2, 4, 7, 9)), ('Harmonic Minor', (0, 2, 3, 5, 7, 8, 11)),
               ('Harmonic Major', (0, 2, 4, 5, 7, 8, 11)), ('Dorian #4', (0, 2, 3, 6, 7, 9, 10)),
               ('Phrygian Dominant', (0, 1, 4, 5, 7, 8, 10)), ('Melodic Minor', (0, 2, 3, 5, 7, 9, 11)),
               ('Lydian Augmented', (0, 2, 4, 6, 8, 9, 11)), ('Lydian Dominant', (0, 2, 4, 6, 7, 9, 10)),
               ('Super Locrian', (0, 1, 3, 4, 6, 8, 10)), ('8-Tone Spanish', (0, 1, 3, 4, 5, 6, 8, 10)),
               ('Bhairav', (0, 1, 4, 5, 7, 8, 11)), ('Hungarian Minor', (0, 2, 3, 6, 7, 8, 11)),
               ('Hirajoshi', (0, 2, 3, 7, 8)), ('In-Sen', (0, 1, 5, 7, 10)), ('Iwato', (0, 1, 5, 6, 10)),
               ('Kumoi', (0, 2, 3, 7, 9)), ('Pelog Selisir', (0, 1, 3, 7, 8)), ('Pelog Tembung', (0, 1, 5, 7, 8)),
               ('Messiaen 3', (0, 2, 3, 4, 6, 7, 8, 10, 11)), ('Messiaen 4', (0, 1, 2, 5, 6, 7, 8, 11)),
               ('Messiaen 5', (0, 1, 5, 6, 7, 11)), ('Messiaen 6', (0, 2, 4, 5, 6, 8, 10, 11)),
               ('Messiaen 7', (0, 1, 2, 3, 5, 6, 7, 8, 9, 11)))
Live.Song.get_all_scales_ordered = staticmethod(lambda: LIVE_SCALES)


class Application(LiveObj):
    def __init__(self):
        super(Application, self).__init__()
        self.view = LiveObj(focused_document_view='Session', browse_mode=False)
        self.view.is_view_visible = lambda *a: True
        self.view.focus_view = lambda *a: None
        self.shown_views = []
        self.view.show_view = lambda name: self.shown_views.append(name)
        self.control_surfaces = []

    def get_major_version(self): return 12
    def get_minor_version(self): return 4
    def get_bugfix_version(self): return 6


class CInstance(object):
    def __init__(self, song):
        self._song = song
        self.sent = []
        self.note_repeat = LiveObj(enabled=False, repeat_rate=0.5)
        self.messages = []

    def song(self): return self._song
    def send_midi(self, msg): self.sent.append(tuple(msg))
    def log_message(self, msg): self.messages.append(msg)
    def show_message(self, msg): self.messages.append('SHOW: ' + msg)
    needs_rebuild = False

    def request_rebuild_midi_map(self): self.needs_rebuild = True
    def set_session_highlight(self, *a): self.highlight = a
    def set_pad_translation(self, *a): pass
    def set_feedback_channels(self, *a): pass
    def set_controlled_track(self, *a): pass
    def release_controlled_track(self, *a): pass
    def update_locks(self): pass
    def instance_identifier(self): return 0
    def playing_clips_have_changed(self): pass
    def set_blocking_midi_input(self, *a): pass

    @property
    def full_velocity(self): return LiveObj(enabled=False)

    def __getattr__(self, n):
        if n.startswith('__'): raise AttributeError(n)
        ACCESSED_MISSING['CInstance'].add(n)
        return Fallback(name='CInstance.' + n)
