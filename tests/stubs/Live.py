# Offline stub of Live's C++ module: permissive fallbacks plus the few
# functions whose return values matter (MIDI map forwarding must succeed).
import sys, types

MISSING = set()


class _Any(object):
    def __init__(self, *a, **k): pass
    def __getattr__(self, n):
        if n.startswith('__'): raise AttributeError(n)
        return _Any()
    def __call__(self, *a, **k): return _Any()
    def __iter__(self): return iter(())
    def __len__(self): return 0
    def __bool__(self): return False
    def __int__(self): return 0
    def __float__(self): return 0.0
    def __index__(self): return 0
    def __eq__(self, o): return isinstance(o, _Any)
    def __ne__(self, o): return not isinstance(o, _Any)
    def __lt__(self, o): return False
    def __gt__(self, o): return False
    def __hash__(self): return 0
    def __mro_entries__(self, bases): return (object,)


class _Meta(type):
    """Stub namespaces are classes, so isinstance() checks against them work."""
    def __getattr__(cls, n):
        if n.startswith('__'): raise AttributeError(n)
        sub = _Meta(n, (_Any,), {'__qualname__': cls.__qualname__ + '.' + n})
        setattr(cls, n, sub)
        return sub
    def __iter__(cls): return iter(())
    def __int__(cls): return 0
    def __index__(cls): return 0
    def __hash__(cls): return id(cls)
    def __eq__(cls, o): return cls is o


def _Mod(name):
    return _Meta(name, (_Any,), {'__qualname__': name})


Live = _Mod('Live')
Live.__name__ = 'Live'
MidiMap = _Mod('Live.MidiMap')
for _n in ('forward_midi_cc', 'forward_midi_note', 'forward_midi_pitchbend', 'map_midi_cc',
           'map_midi_note', 'map_midi_pitchbend', 'map_midi_cc_with_feedback_map',
           'map_midi_note_with_feedback_map', 'map_midi_pitchbend_with_feedback_map',
           'send_feedback_for_parameter'):
    setattr(MidiMap, _n, lambda *a, **k: True)
MidiMap.MapMode = _Mod('Live.MidiMap.MapMode')
Live.MidiMap = MidiMap


class _Timer(object):
    instances = []

    def __init__(self, callback=None, interval=0, repeat=False, start=False):
        self.callback, self.interval, self.repeat, self.running = callback, interval, repeat, False
        _Timer.instances.append(self)

    def start(self): self.running = True
    def stop(self): self.running = False
    def restart(self): self.running = True


Base = _Mod('Live.Base')
Base.Timer = _Timer
Live.Base = Base
sys.modules['Live'] = Live
sys.modules['Live.MidiMap'] = MidiMap
sys.modules['Live.Base'] = Base
