import logging
import random
import harness as H, mock_live as M
from harness import tap, press, release

class Collect(logging.Handler):
    records = []
    def emit(self, r): self.records.append(self.format(r))
h = Collect(); h.setLevel(logging.WARNING); logging.getLogger().addHandler(h)
results = []
def check(name, cond, detail=''):
    results.append(bool(cond)); print('%s %-66s %s' % ('PASS' if cond else 'FAIL', name, detail))

from Paunchpad import Generator as G

# --- Pad names -> roles (generic: HH, Hihat, hi hat...)
names = {
    'Bass Drum': 'kick', 'Kick 2': 'kick', 'BD': 'kick', 'Snare Drum': 'snare', 'SD 909': 'snare', 'Hand Clap': 'clap',
    'Rim Shot': 'rim', 'Closed Hi Hat': 'closed_hat', 'HH': 'closed_hat', 'Hihat': 'closed_hat', 'hi hat': 'closed_hat',
    'Open Hi Hat': 'open_hat', 'Open HH': 'open_hat', 'OH': 'open_hat', 'Maracas': 'shaker', 'Low Conga': 'conga',
    'Mid Tom': 'tom', 'Ride': 'ride', 'Crash': 'crash', 'Cymbal': 'crash', 'Cow Bell': 'cowbell', 'Claves': 'clave',
    'Weird Noise': 'perc',
}
wrong = dict((n, G.drum_role(n)) for n, r in names.items() if G.drum_role(n) != r)
check('pad names -> roles (909 / 808 names, HH / Hihat / hi hat...)', not wrong, wrong)
check('families: snare, clap and rimshot share one; hi-hats share one',
      G.drum_family('snare') == G.drum_family('clap') == G.drum_family('rim') and G.drum_family('closed_hat') == G.drum_family('open_hat'))

# --- Drums
rng = random.Random(1)
ok = True
for role in set(names.values()):
    for strength in (0.0, 0.5, 1.0):
        for steps in (16, 32, 12):
            notes, what = G.generate_drums(role, steps, strength, 0.5, rng)
            ok &= all(0 <= n.step < steps and 1 <= n.velocity <= 127 and 0 < n.probability <= 1 for n in notes)
            ok &= len(set(n.step for n in notes)) == len(notes)
check('every role, strength and length: notes inside the loop, one per step, valid values', ok)
kicks = [G.generate_drums('kick', 16, 0.5, 0.0, random.Random(s))[0] for s in range(40)]
# (ghost kicks, soft, mostly play every time now: count the loud ones)
on_beats = sum(all(n.step in (0, 4, 8, 12) for n in k if n.velocity >= 0.75 * max(x.velocity for x in k)) for k in kicks)
check('kick, creativity 0: four on the floor the most common', on_beats >= 18, on_beats)
characters = set(G.generate_drums('snare', 16, 0.5, 0.5, random.Random(s))[1] for s in range(60))
check('snare: several characters come up, not only the backbeat', len(characters) >= 5, sorted(characters))
soft = sum(len(G.generate_drums('closed_hat', 32, 0.05, 0.5, random.Random(s))[0]) for s in range(40))
hard = sum(len(G.generate_drums('closed_hat', 32, 1.0, 0.5, random.Random(s))[0]) for s in range(40))
check('a harder hit gives more notes', hard > soft * 1.3, (soft, hard))
vel_soft = sum(n.velocity for s in range(30) for n in G.generate_drums('kick', 16, 0.0, 0.5, random.Random(s))[0] if n.probability == 1)
vel_hard = sum(n.velocity for s in range(30) for n in G.generate_drums('kick', 16, 1.0, 0.5, random.Random(s))[0] if n.probability == 1)
check('...and louder', vel_hard > vel_soft, (vel_soft, vel_hard))
snares = [G.generate_drums('snare', 16, 0.8, 0.5, random.Random(s))[0] for s in range(40)]
ghosts = [n for k in snares for n in k if n.deviation == -10.0]
check('snares get ghost notes (soft)', len(ghosts) > 10 and all(n.velocity < 80 for n in ghosts), len(ghosts))
check('...most of them play every time (predictable)', sum(1 for n in ghosts if n.probability == 1.0) > 0.6 * len(ghosts),
      (sum(1 for n in ghosts if n.probability == 1.0), len(ghosts)))
check('...and none below 75%', all(n.probability >= 0.75 for n in ghosts))
clash = 0
for s in range(60):
    r = random.Random(s)
    taken = set()
    for role in ('snare', 'clap', 'rim'):
        notes, _ = G.generate_drums(role, 16, 0.9, 0.5, r, blocked=taken)
        clash += len(taken & set(n.step for n in notes))
        taken |= set(n.step for n in notes)
check('snare, clap and rimshot never on the same step', clash == 0, clash)
cycles = [G.generate_drums('closed_hat', 64, 0.5, 0.5, random.Random(s)) for s in range(200)]
drift = [n for n, w in cycles if 'cycle' in w]
check('cycles (polymeter) drift against the bar over a long loop',
      drift and any(len(set(x.step % 16 for x in n)) > len(n) // 4 for n in drift), len(drift))
rim_bar = sum(len(G.generate_drums('rim', 32, 1.0, 0.8, random.Random(s_))[0]) for s_ in range(400)) / 800.0
conga_bar = sum(len(G.generate_drums('conga', 32, 1.0, 0.8, random.Random(s_))[0]) for s_ in range(400)) / 800.0
def bar_stats(role, hit, n=300):
    out = [G.generate_drums(role, 32, ((hit - 1) / 126.0) ** 2, 0.8, random.Random(s_))[0] for s_ in range(n)]
    notes = [x for k in out for x in k]
    return len(notes) / (2.0 * n), sum(1 for x in notes if x.probability < 0.999) / float(max(1, len(notes)))
for role_ in ('kick', 'snare', 'closed_hat', 'conga'):
    soft_, _ = bar_stats(role_, 60)
    hard_, chance_ = bar_stats(role_, 127)
    check('%s: a hit at 127 gives 1.5x+ the notes of a hit at 60' % role_, hard_ >= 1.5 * soft_, (round(soft_, 1), round(hard_, 1)))
    check('...and under 16% of its notes have a chance', chance_ < 0.16, round(chance_, 3))
check('rimshot: an accent, few notes (under 4.5 a bar at 127, fewer than congas)', rim_bar < 4.5 and rim_bar < conga_bar,
      (round(rim_bar, 1), round(conga_bar, 1)))
check('euclid(3, 8) = the tresillo', G.euclid(3, 8) == [0, 3, 6], G.euclid(3, 8))
kit = G.choose_kit({36: 'kick', 37: 'kick', 38: 'snare', 39: 'clap', 42: 'closed_hat', 46: 'open_hat', 50: 'tom'},
                   1.0, 0.5, random.Random(3))
roles = [{36: 'kick', 37: 'kick', 38: 'snare', 39: 'clap', 42: 'closed_hat', 46: 'open_hat', 50: 'tom'}[p] for p in kit]
check('a whole kit (hard hit): one kick, a snare or clap, a hi-hat; kick written first',
      roles.count('kick') == 1 and roles[0] == 'kick' and ('snare' in roles or 'clap' in roles) and 'closed_hat' in roles, roles)

# A whole kit stays narrow, so what came in is easy to hear: 2 sounds for a soft hit, up to 4 for a hard one
ROLES = {36: 'kick', 37: 'kick', 38: 'snare', 39: 'clap', 41: 'rim', 45: 'closed_hat', 46: 'open_hat', 48: 'tom',
         44: 'tom', 49: 'crash', 51: 'ride', 42: 'shaker'}
sizes = dict((hit, [len(G.choose_kit(ROLES, ((hit - 1) / 126.0) ** 2, 0.8, random.Random(s_))) for s_ in range(200)])
             for hit in (30, 60, 127))
check('kit: 2 to 4 sounds, never more, even at 127', min(min(v) for v in sizes.values()) >= 2 and max(sizes[127]) <= 4,
      dict((k, (min(v), max(v))) for k, v in sizes.items()))
check('...a soft hit (30): 2 sounds', set(sizes[30]) == {2}, sorted(set(sizes[30])))
check('...a hit at 127: mostly 4, sometimes 3', 0.6 < sizes[127].count(4) / 200.0 < 0.95 and 3 in sizes[127],
      sizes[127].count(4) / 200.0)
soft = [[ROLES[p_] for p_ in G.choose_kit(ROLES, 0.0, 0.8, random.Random(s_))] for s_ in range(200)]
check('...2 sounds: the kick and a hi-hat or a snare / clap', all(k[0] == 'kick' and k[1] in ('closed_hat', 'snare', 'clap')
      for k in soft), soft[:3])
nokick = dict((p_, r) for p_, r in ROLES.items() if r != 'kick')
check('...no kick in the kit: still 2 to 4 sounds', all(2 <= len(G.choose_kit(nokick, h, 0.8, random.Random(s_))) <= 4
      for s_ in range(100) for h in (0.0, 1.0)))
check('...never a snare and a clap together', not any({'snare', 'clap'} <= set(ROLES[p_] for p_ in G.choose_kit(ROLES, 1.0, 0.8, random.Random(s_)))
      for s_ in range(300)))
check('...fewer sounds for a softer hit', sum(sizes[60]) < sum(sizes[127]), (sum(sizes[60]) / 200.0, sum(sizes[127]) / 200.0))
crashes = sum(any(ROLES[p_] == 'crash' for p_ in G.choose_kit(ROLES, 1.0, 0.8, random.Random(s_))) for s_ in range(1000))
check('kit: a crash only now and then (about 1 kit in 10, even at 127)', 50 < crashes < 160, crashes)
crash_notes = [G.generate_drums('crash', 32, 1.0, 0.8, random.Random(s_))[0] for s_ in range(100)]
check('...a crash: one note, the loop\'s first step, a 25% chance', all(len(x) == 1 and x[0].step == 0 and x[0].probability == 0.25
                                                                   for x in crash_notes))
check('...the extras written much calmer than the core', G.kit_strength('tom', 1.0) < G.kit_strength('kick', 1.0) <= 0.8)

# --- Bass and melody
C_MINOR = [36, 38, 39, 41, 43, 44, 46]
ok, root_share, bar_roots, bars = True, [], 0, 0
for s in range(200):
    notes, what = G.generate_melodic('bass', C_MINOR, 0, 16, 0.7, 0.5, random.Random(s))
    ok &= bool(notes) and all(n.pitch in C_MINOR and 0 <= n.step < 16 and n.step + n.length <= 16 for n in notes)
    root_share.append(sum(1 for n in notes if n.pitch % 12 == 0) / float(len(notes)))
    first = min(notes, key=lambda n: n.step)
    bars += 1
    bar_roots += first.pitch % 12 == 0
check('bass: notes on the rows shown, inside the page', ok)
average = sum(root_share) / len(root_share)
check('bass: the root is the most common note (a third to two thirds of them)', 0.33 < average < 0.85, round(average, 2))
check('bass: the first note is nearly always the root', bar_roots >= 0.7 * bars, (bar_roots, bars))
degrees = set()
for s in range(200):
    for n in G.generate_melodic('bass', C_MINOR, 0, 16, 0.9, 0.5, random.Random(s))[0]:
        degrees.add(n.pitch % 12)
check('bass: fifths, thirds and sevenths come in too', {7, 3, 10} <= degrees, sorted(degrees))
import collections as _c
mix = _c.Counter(G.generate_melodic('bass', C_MINOR, 0, 16, 0.8, 0.8, random.Random(s_))[1] for s_ in range(1000))
check('bass, even at creativity 0.8: rolling the most common, rolling + driving + off-beat over half',
      mix.most_common(1)[0][0] == 'bass "rolling"' and mix['bass "rolling"'] + mix['bass "driving"'] + mix['bass "off-beat"'] > 500,
      mix.most_common(3))
def busy_share(st):
    m = _c.Counter(G.generate_melodic('bass', C_MINOR, 0, 16, st, 0.8, random.Random(s_))[1] for s_ in range(1000))
    return (m['bass "rolling"'] + m['bass "driving"']) / 1000.0
check('bass: a hard hit favours the busy characters (rolling + driving), a soft one less',
      busy_share(1.0) > 0.6 and busy_share(0.1) < busy_share(1.0) - 0.2, (busy_share(0.1), busy_share(1.0)))
styles = set(G.generate_melodic('melody', [60, 62, 63, 65, 67, 68, 70], 0, 16, 0.6, 0.5, random.Random(s))[1] for s in range(80))
check('melody: several characters (cycles, sparse, syncopated, shift register, stabs)', len(styles) >= 5, sorted(styles))
repeats = 0
for s in range(200):
    notes, what = G.generate_melodic('bass', C_MINOR, 0, 16, 0.7, 0.5, random.Random(s))
    a = [(n.step, n.pitch) for n in notes if n.step < 8]
    b = [(n.step - 8, n.pitch) for n in notes if n.step >= 8]
    repeats += bool(a) and a == b
check('a bar repeating its first half: sometimes, not always', 0 < repeats < 120, repeats)
notes, _ = G.generate_melodic('bass', C_MINOR, 0, 8, 0.5, 0.5, random.Random(1), first_step=8)
check('a page from the middle of a bar (first_step): 8 steps', notes and all(n.step < 8 for n in notes))

# --- On the Launchpad
cs, song, c = H.make()
T0, T2 = song.tracks[0], song.tracks[2]
rack = M.DrumRack(T0, set(range(36, 44)))
for note, name in zip(range(36, 44), ('Bass Drum', 'Rim Shot', 'Snare Drum', 'Hand Clap', 'Closed Hi Hat', 'Open Hi Hat',
                                     'Maracas', 'Low Conga')):
    object.__setattr__(rack.drum_pads[note], 'name', name)
T0.devices = (rack,)
seq, mel = cs._sequencer, cs._melodic
check('Config.py: drum A smart, melodic A bass', (seq.generator, mel.generator) == ('smart', 'bass'), (seq.generator, mel.generator))
messages = []
cs.show_message = lambda m: messages.append(m)
seq._show_message = mel._show_message = cs.show_message
def pad(row, col): return (8 - row) * 10 + col + 1

tap(cs, 'cc', 94)                       # Note: drum sequencer A
seq._random = random.Random(4)
clip = T0.clip_slots[0].clip
before = [(n.start_time, n.pitch) for n in clip._notes if n.pitch != 38]
press(cs, 'cc', 90); press(cs, 'note', pad(7, 2), 120); release(cs, 'note', pad(7, 2)); release(cs, 'cc', 90)
snare = [n for n in clip._notes if n.pitch == 38]
check('Shift + drum pad (Snare Drum): a snare pattern', snare, messages[-1:])
check('...the other sounds untouched', [(n.start_time, n.pitch) for n in clip._notes if n.pitch != 38] == before)
check('...shown in Live\'s status bar', messages and messages[-1].startswith('Paunchpad: Snare Drum: snare "'), messages[-1:])
check('...and it becomes the selected sound', seq._selected_note == 38, seq._selected_note)
press(cs, 'cc', 90); press(cs, 'note', pad(7, 3), 120); release(cs, 'note', pad(7, 3)); release(cs, 'cc', 90)
clap = set(n.start_time for n in clip._notes if n.pitch == 39)
check('Shift + Hand Clap: never on a snare step', clap and not clap & set(n.start_time for n in snare), messages[-1:])

seq.generator = None
count = len(clip._notes)
press(cs, 'cc', 90); press(cs, 'note', pad(7, 0), 120); release(cs, 'note', pad(7, 0)); release(cs, 'cc', 90)
check('GENERATORS None: Shift + drum pad writes nothing (as before)', len(clip._notes) == count)
seq.generator = 'smart'

# Melodic A (Custom), on track 3: Shift + page pad
tap(cs, 'cc', 93)                       # to Session first, so the drum sequencer stays on track 1
song.view.selected_track = T2
song.view.highlighted_clip_slot = T2.clip_slots[3]
tap(cs, 'cc', 96)                       # Custom: melodic A
check('melodic A on track 3', mel._track is T2, getattr(mel._track, 'name', None))
mel._random = random.Random(2)
press(cs, 'cc', 90); press(cs, 'note', pad(7, 0), 110); release(cs, 'note', pad(7, 0)); release(cs, 'cc', 90)
mclip = T2.clip_slots[3].clip if T2.clip_slots[3].has_clip else None
mnotes = list(mclip._notes) if mclip else []
check('melodic bass: Shift + page pad writes a bass line on page 1',
      mnotes and all(n.start_time < 2.0 and n.pitch in mel._row_pitches() for n in mnotes), messages[-1:])
check('...shown in the status bar', messages[-1].startswith('Paunchpad: page 1: bass "'), messages[-1:])

# Session: Shift + clip pad
tap(cs, 'cc', 93)
seq._random = random.Random(9)
slot = T0.clip_slots[3]
check('session: T1 slot 4 empty', not slot.has_clip)
H.shift_clip_pad(cs, pad(3, 0), 100, hold=0.6)     # held 0.6 s: one bar
check('Shift + empty clip pad on the drum track: a new drum clip', slot.has_clip and len(slot.clip._notes) > 4, messages[-1:])
check('...one bar long (held 0.6 s)', slot.has_clip and slot.clip.loop_end - slot.clip.loop_start == 4.0, slot.has_clip and slot.clip.loop_end)
pitches = set(n.pitch for n in slot.clip._notes) if slot.has_clip else set()
check('...with a kick, a snare or clap, a hi-hat', 36 in pitches and pitches & {38, 39} and 40 in pitches, sorted(pitches))
check('...the slot is selected too, and nothing launched', song.view.highlighted_clip_slot is slot and not slot.clip.is_playing)
check('...in the status bar', messages[-1].startswith('Paunchpad: new drum clip on'), messages[-1:])
mel._random = random.Random(3)
mslot = T2.clip_slots[5]
H.shift_clip_pad(cs, (8 - 5) * 10 + 3, 100)
check('Shift + empty clip pad on the bass track, short press: a half-bar bass clip',
      mslot.has_clip and mslot.clip.loop_end == 2.0 and mslot.clip._notes, messages[-1:])
other = song.tracks[7].clip_slots[1]
notes_before_list = [(n.start_time, n.pitch) for n in other.clip._notes] if other.has_clip else None
H.shift_clip_pad(cs, 71 + 7)
check('Shift + pad on a MIDI track without a sequencer: selects the slot and writes a melody there',
      song.view.highlighted_clip_slot is other and other.has_clip and other.clip._notes
      and [(n.start_time, n.pitch) for n in other.clip._notes] != notes_before_list, song.view.highlighted_clip_slot)

# Session: how long Shift + clip pad is held sets the clip's length; a double press, an odd one
from Paunchpad import Session as S
from novation.colors import Rgb
def loop(slot):
    return slot.clip.loop_end - slot.clip.loop_start if slot.has_clip else None
check('hold lengths: 1/2, 1, 2, 4 ... 64 bars, one step every 0.5 s',
      [G.hold_bars(t) for t in (0, 0.49, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 9)] == [0.5, 0.5, 1, 2, 4, 8, 16, 32, 64, 64])
dslot = T0.clip_slots[3]                  # the drum clip written above (one bar)
H.shift_clip_pad(cs, pad(3, 0), 100)
check('short press on an existing clip: keeps its length (1 bar)', loop(dslot) == 4.0, loop(dslot))
H.shift_clip_pad(cs, pad(3, 0), 100, hold=1.2)
check('held 1.2 s: 2 bars', loop(dslot) == 8.0, loop(dslot))
H.shift_clip_pad(cs, pad(3, 0), 100, hold=4.0)
check('held 4 s: 64 bars', loop(dslot) == 256.0, loop(dslot))
check('...notes all the way (past the 32 bars the pages show)', max(n.start_time for n in dslot.clip._notes) > 200,
      max(n.start_time for n in dslot.clip._notes))
H.shift_clip_pad(cs, pad(3, 0), 100, hold=0.6)
check('held 0.6 s: back to 1 bar', loop(dslot) == 4.0, loop(dslot))
check('...notes only inside the bar', all(n.start_time < 4.0 for n in dslot.clip._notes))

# The pad's colour while held, and the status bar
led = H.Led(c)
press(cs, 'cc', 90); press(cs, 'note', pad(3, 0), 100)
H.CLOCK[0] += 1.1; H.tick(cs, 2)
check('held 1.1 s: the pad is orange (2 bars)', led.get('note', pad(3, 0)).get(0) == Rgb.ORANGE.midi_value, led.get('note', pad(3, 0)))
check('...and the status bar says so', messages[-1] == 'Paunchpad: new pattern, 2 bars', messages[-1:])
release(cs, 'note', pad(3, 0)); H.tick(cs, 5); release(cs, 'cc', 90)
check('...its own colour again once written', led.get('note', pad(3, 0)).get(0) != Rgb.ORANGE.midi_value, led.get('note', pad(3, 0)))

# Double press: one pattern only, of an odd length
calls = []
slot_component = cs._session.scene(3).clip_slot(0)
real = slot_component.on_generate
slot_component.on_generate = lambda *a: calls.append(a[2]) or real(*a)
seq._random = random.Random(4)
H.shift_clip_pad(cs, pad(3, 0), 100, second=0.0)
check('double press: one pattern written, not two', len(calls) == 1 and calls[0][0] == 'odd', calls)
check('...a drum length in whole beats, no power of two bars', loop(dslot) in (3.0, 5.0, 6.0, 7.0, 12.0), loop(dslot))
lengths = set()
for s_ in range(40):
    seq._random = random.Random(s_)
    H.shift_clip_pad(cs, pad(3, 0), 100, second=0.0)
    lengths.add(loop(dslot))
check('double presses on the drum track (kick in the kit): whole beats, several lengths',
      lengths <= {3.0, 5.0, 6.0, 7.0, 12.0} and len(lengths) >= 3, sorted(lengths))
H.shift_clip_pad(cs, pad(3, 0), 100, second=0.7)
check('second press held 0.7 s: under a bar', loop(dslot) < 4.0, loop(dslot))
H.shift_clip_pad(cs, pad(3, 0), 100, second=1.5)
check('second press held 1.5 s: over a bar', loop(dslot) > 4.0, loop(dslot))
slot_component.on_generate = real
mel_lengths = set()
for s_ in range(60):
    mel._random = random.Random(s_)
    H.shift_clip_pad(cs, (8 - 5) * 10 + 3, 100, second=0.0)
    mel_lengths.add(loop(mslot))
check('double presses on the bass track: half beats too (2.5, 3.5)',
      mel_lengths <= {2.5, 3.0, 3.5, 5.0, 6.0, 7.0, 12.0} and mel_lengths & {2.5, 3.5}, sorted(mel_lengths))
check('...and the notes fit the loop', all(n.start_time + n.duration <= loop(mslot) + 1e-6 for n in mslot.clip._notes))
rng = random.Random(0)
picks = [G.odd_length('drum without kick', 0, rng) for _ in range(2000)]
check('no kick in the kit: whole beats still most often (75%+)', sum(1 for p in picks if p == int(p)) > 0.75 * len(picks))

# Two drum tracks: a kick on track 2 keeps off the kick steps of track 1 (same scene, or playing)
T1 = song.tracks[1]
rack2 = M.DrumRack(T1, set([36, 38]))
object.__setattr__(rack2.drum_pads[36], 'name', 'BD 808')
object.__setattr__(rack2.drum_pads[38], 'name', 'SD')
T1.devices = (rack2,)
seq_b = cs._drum_sequencers['chord']
clip_a = T0.clip_slots[0].clip
seq._random = random.Random(1)
seq._write_generated_sound(clip_a, 36, 127, 0.25, seq._drum_roles(), 0)   # a kick on track 1
kick_a = set(round(n.start_time / 0.25) % 16 for n in clip_a._notes if n.pitch in (36, 37)
             and n.probability >= 0.99 and n.velocity >= 60)   # ghost kicks don't count
clash = 0
for s_ in range(15):
    seq_b._random = random.Random(s_)
    slot_b = T1.clip_slots[0]
    if slot_b.has_clip:
        object.__setattr__(slot_b.clip, '_notes', [])
    seq_b.generate_clip(slot_b, 127)
    kick_b = set(round(n.start_time / 0.25) % 16 for n in slot_b.clip._notes if n.pitch == 36)
    clash += len(kick_a & kick_b)
check('kick on track 2 never on a kick step of track 1 (15 tries)', kick_a and clash == 0, (sorted(kick_a), clash))

# No arpeggios (taken out: they didn't sound good)
check('melody: no arpeggios any more', not any('arpeggio' in G.generate_melodic('melody', [60, 62, 63, 65, 67, 68, 70], 0, 16,
      0.8, 0.5, random.Random(s_))[1] for s_ in range(300)))
mel._row_offset = None
song.scale_mode = False
pitches = mel._generator_pitches()
song.scale_mode = True
check('Scale mode off: generated notes still in the key (not the chromatic rows)',
      len(pitches) == 7 and all((p - mel._root_note()) % 12 in mel._song_scale() for p in pitches), pitches)

# A bass line goes down to the bass register (rows at C3 by default), and the rows follow
mel._row_offset = None
check('rows start at C3 by default', mel._row_pitches()[0] == 60, mel._row_pitches())
mel._random = random.Random(5)
bslot = T2.clip_slots[6]
mel.generate_clip(bslot, 110)
bass_pitches = sorted(set(n.pitch for n in bslot.clip._notes))
check('bass: from C1 up (36-59), not around C3', bass_pitches and 36 <= bass_pitches[0] and bass_pitches[-1] < 60, bass_pitches)
check('...and the rows moved down to show it (bottom row C1)', mel._row_pitches()[0] == 36, mel._row_pitches())
mel.generator = 'melody'; mel._row_offset = None
mel.generate_clip(T2.clip_slots[7], 110)
check('a melody stays on the rows shown (C3 up)', min(n.pitch for n in T2.clip_slots[7].clip._notes) >= 60)
mel.generator = 'bass'

# Bass lines: a low weight on the beats (where a techno kick plays), whatever the drum tracks hold
on, total, counts = 0, 0, []
for s_ in range(300):
    notes, what = G.generate_melodic('bass', C_MINOR, 0, 16, 1.0, 0.8, random.Random(s_))
    total += len(notes); counts.append(len(notes))
    on += sum(1 for n in notes if n.step % 4 == 0)
check('bass: few notes on the beats (under 12%)', on < 0.12 * total, round(on / float(total), 3))
check('...but some (a low weight, not a ban)', on > 0, on)
check('...and a hard hit still gives a real line (6+ notes a bar on average)', total / 300.0 >= 6, round(total / 300.0, 1))
mel_on = sum(1 for s_ in range(100) for n in G.generate_melodic('melody', [60, 62, 63, 65, 67, 68, 70], 0, 16, 1.0, 0.8,
                                                                random.Random(s_))[0] if n.step % 4 == 0)
check('...melodies keep their beats', mel_on > 50, mel_on)
mel.generator = 'bass'

# Density follows the hit for every melody style, the shift register too (it used to fill up to 14 notes a bar)
def per_bar(style, hit, name):
    st = ((hit - 1) / 126.0) ** 2
    counts = [len(n) / 2.0 for n, w in (G.generate_melodic(style, [60, 62, 63, 65, 67, 68, 70], 0, 32, st, 0.8,
                                                           random.Random(s_)) for s_ in range(400)) if name in w]
    return sum(counts) / max(1, len(counts))
sr = dict((hit, per_bar('melody', hit, 'shift register')) for hit in (40, 100, 127))
check('shift register: about 4 notes a bar softly, 7 at 100, under 11 at 127', sr[40] <= 5 and sr[100] <= 8.5 and sr[127] < 11,
      dict((k, round(v, 1)) for k, v in sr.items()))
check('...and more the harder the hit', sr[40] < sr[100] < sr[127])

# Minor stays minor: in D minor (rows D3-C4, as on track 6), stab chords only on i, iv, v (all minor),
# and melodies centred on the root and fifth, not on the relative major's chord (F-A-C)
D_MINOR = [62, 64, 65, 67, 69, 70, 72]
chord_roots, deg = set(), _c.Counter()
for s_ in range(1500):
    notes, what = G.generate_melodic('melody', D_MINOR, 2, 16, 0.7, 0.8, random.Random(s_))
    for n in notes:
        deg[(n.pitch - 2) % 12] += 1
    if 'stabs' in what:
        by = {}
        for n in notes:
            by.setdefault(n.step, []).append(n.pitch)
        chord_roots |= set((min(p_) - 2) % 12 for p_ in by.values() if len(p_) > 1)
check('D minor: stab chords on D, G or A only (minor chords)', chord_roots and chord_roots <= {0, 5, 7}, sorted(chord_roots))
check('...melodies: root + fifth outweigh third + seventh (no drift to F major)', deg[0] + deg[7] > 1.5 * (deg[3] + deg[10]),
      (deg[0] + deg[7], deg[3] + deg[10]))

# 'wild': the melody's rhythms, any row at random
ROWS = [60, 62, 63, 65, 67, 68, 70]
used, roots, total, ok = set(), 0, 0, True
for s_ in range(200):
    notes, what = G.generate_melodic('wild', ROWS, 0, 16, 0.8, 0.8, random.Random(s_))
    ok &= what.startswith('wild') and 'stabs' not in what and all(n.pitch in ROWS for n in notes)
    used |= set(n.pitch for n in notes)
    roots += sum(1 for n in notes if n.pitch == 60)
    total += len(notes)
check("wild: on the rows shown, every row used, no stabs", ok and used == set(ROWS), sorted(used))
check("...no strong pull to the root (it comes back on the bar's first step only: under 1 note in 3)", total and 1 / 7.0 < roots / float(total) < 0.34, round(roots / float(total), 2))
check("Config.py: CREATIVITY 0.8, melodic C 'wild'", cs._melodic_sequencers['projects'].generator == 'wild'
      and abs(cs._melodic_sequencers['projects'].creativity - 0.8) < 1e-9)

# Session: Shift + empty pad on a Drum Rack track with no drum sequencer on it still makes a drum clip
T5 = song.tracks[5]
rack5 = M.DrumRack(T5, set([36, 38, 42]))
for n_, name in ((36, 'Kick'), (38, 'Snare'), (42, 'HH')):
    object.__setattr__(rack5.drum_pads[n_], 'name', name)
T5.devices = (rack5,)
check('track 6: no drum sequencer on it', all(d.locked_track() is not T5 for d in cs._drum_sequencers.values()))
slot5 = T5.clip_slots[4]
check('...slot empty', not slot5.has_clip)
cs._generate_in_slot(slot5, 110)
p5 = set(n.pitch for n in slot5.clip._notes) if slot5.has_clip else set()
check('Shift + empty pad on a Drum Rack track without a sequencer: a new drum clip (kick, snare, HH)',
      {36, 38, 42} <= p5, sorted(p5))
check('...and the drum sequencer stays on its own track', cs._sequencer.locked_track() is T0)

# A drum sequencer moved onto a synth track: it makes no clip there (no Drum Rack); the bass does
seq_moved = cs._sequencer
seq_moved._locked_track = T2; seq_moved._track = T2; seq_moved._update_drum_rack()
s8 = T2.clip_slots[8]
check('drum sequencer on a track without a Drum Rack: writes nothing, creates no clip',
      seq_moved.generate_clip(s8, 110) is False and not s8.has_clip)
mel.generator = 'bass'
cs._generate_in_slot(s8, 110)
check('...Shift + empty pad there: the bass writes its 2-bar clip', s8.has_clip and s8.clip.loop_end == 8.0 and s8.clip._notes)

# One kick in the Set: a whole kit on track 2 leaves the kick out while track 1 has one on that scene
seq_b = cs._drum_sequencers['chord']
k1 = T0.clip_slots[2]
if not k1.has_clip:
    k1.create_clip(4.0)
object.__setattr__(k1.clip, '_notes', [])
k1.clip.add_new_notes(tuple(M.MidiNoteSpecification(pitch=36, start_time=b, duration=0.25) for b in (0.0, 1.0, 2.0, 3.0)))
k2 = T1.clip_slots[2]
seq_b._show_message = cs.show_message
messages[:] = []
seq_b._random = random.Random(3)
seq_b.generate_clip(k2, 120)
p2 = set(n.pitch for n in k2.clip._notes)
check('track 1 has a kick on that scene: the kit on track 2 has none', 36 not in p2 and p2, sorted(p2))
check('...and says so in the status bar', messages and 'no kick' in messages[-1], messages[-1:])
object.__setattr__(k1.clip, '_notes', [])
k1.clip.add_new_notes(tuple(M.MidiNoteSpecification(pitch=36, start_time=b, duration=0.25, velocity=40, probability=0.5)
                            for b in (0.75, 2.75)))
seq_b._random = random.Random(3)
seq_b.generate_clip(k2, 120)
check('...ghost kicks only on track 1: the kit gets its kick', 36 in set(n.pitch for n in k2.clip._notes))
object.__setattr__(k1.clip, '_notes', [])
seq_b._random = random.Random(3)
seq_b.generate_clip(k2, 120)
check('...no kick on track 1: the kit gets its kick', 36 in set(n.pitch for n in k2.clip._notes))

import sys as _sys
# MIDI tracks with no sequencer (tracks 7 and 8 in the Set): a melody, or a bass if the name says so, in Live's key
T6, T7 = song.tracks[6], song.tracks[7]
object.__setattr__(T6, 'name', '7 Ins 1')
object.__setattr__(T7, 'name', '8 Acid Bass')
check('tracks 7 and 8: no sequencer on them', all(sq.locked_track() not in (T6, T7) for sq in
      list(cs._drum_sequencers.values()) + list(cs._melodic_sequencers.values())))
s6, s7 = T6.clip_slots[5], T7.clip_slots[5]
for sl in (s6, s7):
    if sl.has_clip:
        object.__setattr__(sl.clip, '_notes', [])
cs._generate_in_slot(s6, 110); cs._generate_in_slot(s7, 110)
key = set(mel._song_scale())
p6 = [n.pitch for n in s6.clip._notes] if s6.has_clip else []
p7 = [n.pitch for n in s7.clip._notes] if s7.has_clip else []
check('"7 Ins 1": a melody from C3 up, in Live\'s key', p6 and min(p6) >= 60 and all((x - song.root_note) % 12 in key for x in p6), sorted(set(p6)))
check('"8 Acid Bass": a bass line from C1 (name says bass)', p7 and min(p7) >= 36 and max(p7) < 60, sorted(set(p7)))
import Paunchpad.Paunchpad as _PP
cfg = _sys.modules['Paunchpad'].CONFIG_MODULE_FOR_TESTS     # the test copy of Config.py
cfg.TRACK_GENERATORS = {7: 'bass', '8 Acid Bass': None}
check('TRACK_GENERATORS by number and name: 7 = bass, "8 Acid Bass" = None (select only)',
      cs._track_generator(T6) == 'bass' and cs._track_generator(T7) is None)
cfg.TRACK_GENERATORS = {}
mel_rand = cs._melodic_sequencers['sequencer']
old_gen = mel_rand.generator
mel_rand.generator = 'random'
tr = mel_rand.locked_track()
rs = tr.clip_slots[9]
had = rs.has_clip
cs._generate_in_slot(rs, 110)
check('a track whose sequencer is on \'random\': Shift + pad still only selects', rs.has_clip == had)
mel_rand.generator = old_gen

# A key change moves the melodies of every non-drum MIDI track (track 7 too), never the drums
MAJ = (0, 2, 4, 5, 7, 9, 11)
mel7 = T6.clip_slots[5].clip
object.__setattr__(mel7, '_notes', [])
mel7.add_new_notes((M.MidiNoteSpecification(pitch=60, start_time=0.0, duration=0.25),))
drum_clip = T0.clip_slots[2].clip
object.__setattr__(drum_clip, '_notes', [])
drum_clip.add_new_notes((M.MidiNoteSpecification(pitch=36, start_time=0.0, duration=0.25),))
object.__setattr__(T6, 'playing_slot_index', 5)
object.__setattr__(T0, 'playing_slot_index', 2)
summary = cs._transpose_melodic_clips(0, MAJ, 2, MAJ)
check('key C -> D: the melody playing on track 7 (no sequencer) moves up a tone', [n.pitch for n in mel7._notes] == [62],
      [n.pitch for n in mel7._notes])
check('...the drum clip playing on track 1 is left alone', [n.pitch for n in drum_clip._notes] == [36])
check('...and the summary names the tracks', summary and '7 Ins 1' in summary, summary)
object.__setattr__(T6, 'playing_slot_index', -1)
object.__setattr__(T0, 'playing_slot_index', -1)

print('passed %d/%d' % (sum(results), len(results)))
print('warnings/errors:', [r for r in h.records if 'generator' in r.lower()] or 'none from the generator')
