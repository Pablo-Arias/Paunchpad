from __future__ import absolute_import, print_function, unicode_literals
from collections import namedtuple
import re

# Techno pattern generator (Shift + drum pad, Shift + page pad, Shift + clip).
# No Live objects here: steps in, notes out, so it can be tried outside Live
# (tools/preview_generator.py prints patterns as text).
#
# How it works. Every instrument has several "characters" (four on the floor,
# broken, rolling...), one is drawn at each press. A character is a map of the
# 16 steps of a bar: how likely each step is to get a note (0-9; 9 = always
# first), a second map for ghost notes (soft, with a chance below 100%), and how
# many notes a soft and a hard press give. Notes are drawn from those maps, so
# two presses never give the same pattern, but always one in that spirit.
# Some characters are computed instead: Euclidean rhythms, and cycles of 3, 5 or
# 7 steps running across the whole loop, drifting against the bar (polymeter).
# Pitches (bass, melody) are drawn from a table step-strength x scale degree:
# the root wins on strong steps, the fifth, third and seventh come in on weak
# ones, and after any other note the root gets likelier again.
#
# To change how things sound, edit the maps below: four groups of four digits,
# one digit per 16th note.

Note = namedtuple('Note', 'step pitch length velocity probability deviation')

BAR = 16                      # the maps are written for 16 steps a bar
ANCHOR = 9                    # a step with this weight is always taken first
# Live shows chances in eighths in the Probability view: use those values.
GHOST_CHANCES = (0.375, 0.5, 0.625)
LIKELY_CHANCES = (0.75, 0.875)
# Kept predictable: most ghost notes play every time (the others at 75% / 87.5%),
# and only a few notes in unusual places come and go (at creativity 0.8: 12%).
GHOST_ALWAYS = 0.75
UNUSUAL_CHANCE = (0.04, 0.1)          # share of unusual notes with a chance: + creativity x the second
# Drums: how far CREATIVITY spreads the characters and places (1 = all of it).
# Lower = each sound sticks to its usual characters, so presses vary less.
DRUM_CREATIVITY_SCALE = 0.5
# Drums: a hard hit leans to the busy characters (sixteenths, rolling...), a
# soft one to the sparse ones; 0 = no lean.
DENSITY_LEAN = 2.5
# Drums: a hard hit also writes more notes in the character it got: its note and
# ghost counts go up to (1 + HARD_HIT_EXTRA) x their top at 127 (on a curve, so
# soft and medium hits barely change).
HARD_HIT_EXTRA = 0.6
HARD_HIT_SKIP = ('rim', 'crash')      # accents: as sparse at 127 as before


def _ghost_chance(rng, chances=None):
    """A ghost note's chance to play: mostly every time."""
    if rng.random() < GHOST_ALWAYS:
        return 1.0
    likely = [c for c in (chances or LIKELY_CHANCES) if 0.7 <= c < 1.0] or list(LIKELY_CHANCES)
    return rng.choice(likely)


def _unusual(rng, creativity):
    return rng.random() < UNUSUAL_CHANCE[0] + UNUSUAL_CHANCE[1] * creativity


def _map(text):
    digits = [int(c) for c in text if c.isdigit()]
    assert len(digits) == BAR, text
    return digits


# --- Drum sounds: what a pad is, from its name -----------------------------------

# (role, pieces of the name without spaces, whole words). First match wins.
ROLE_RULES = (
    ('open_hat', ('openhat', 'openhihat', 'openhh', 'hatopen', 'hihatopen', 'hhopen', 'ohh', 'ophat', 'hho'), ('oh', 'op')),
    ('closed_hat', ('hat', 'closedhh', 'chh'), ('hh', 'ch', 'hats', 'hhc')),
    ('kick', ('kick', 'bassdrum', 'bassdr', 'kik', 'bdrum'), ('bd', 'kck', 'kk')),
    ('clap', ('clap',), ('cp', 'clp')),
    ('snare', ('snare', 'snr'), ('sd', 'sn')),
    ('rim', ('rim', 'sidestick', 'stick'), ('rs',)),
    ('tom', ('tom',), ('lt', 'mt', 'ht')),
    ('conga', ('conga', 'bongo', 'tabla', 'djembe'), ('lc', 'mc', 'hc')),
    ('shaker', ('shaker', 'maraca', 'tamb', 'cabasa', 'shkr'), ('ma', 'sh')),
    ('ride', ('ride',), ('rd',)),
    ('crash', ('crash', 'cymbal', 'splash', 'china'), ('cy', 'cym', 'cr')),
    ('cowbell', ('cow', 'bell', 'agogo'), ('cb',)),
    ('clave', ('clave', 'block', 'wood'), ('cl',)),
)
# Sounds of one family never land on the same step.
FAMILIES = {
    'kick': 'kick',
    'snare': 'snare', 'clap': 'snare', 'rim': 'snare',
    'closed_hat': 'hat', 'open_hat': 'hat',
    'shaker': 'shaker',
    'ride': 'cymbal', 'crash': 'crash',
    'tom': 'perc', 'conga': 'perc', 'cowbell': 'perc', 'clave': 'perc', 'perc': 'perc',
}
ROLE_NAMES = {
    'open_hat': 'open hat', 'closed_hat': 'hi-hat', 'kick': 'kick', 'clap': 'clap', 'snare': 'snare', 'rim': 'rimshot',
    'tom': 'tom', 'conga': 'conga', 'shaker': 'shaker', 'ride': 'ride', 'crash': 'crash', 'cowbell': 'cowbell',
    'clave': 'clave', 'perc': 'percussion',
}


def drum_role(name):
    """'kick', 'snare', 'closed_hat'... from a pad's name ('HH', 'Hihat', 'hi hat',
    'Closed Hi Hat 2' are all hi-hats); 'perc' for anything else."""
    text = (name or '').lower()
    flat = re.sub(r'[^a-z]', '', text)
    words = set(re.findall(r'[a-z]+', text))
    for role, pieces, whole in ROLE_RULES:
        if any(p in flat for p in pieces) or any(w in words for w in whole):
            return role
    return 'perc'


def drum_family(role):
    return FAMILIES.get(role, 'perc')


# --- Drum characters ---------------------------------------------------------
#
# name, how often it comes up, 'main' map and (notes a bar: softest, hardest
# press), 'ghost' map and (ghosts a bar: softest, hardest). 'kind' instead of
# 'main': a computed rhythm (euclid, cycle, fill, first).

def _c(name, weight, main=None, count=(1, 4), ghost=None, ghosts=(0, 0), **more):
    character = dict(name=name, weight=weight, main=_map(main) if main else None, count=count,
                     ghost=_map(ghost) if ghost else None, ghosts=ghosts)
    character.update(more)
    return character


PERC_GHOST = '0101 0101 0101 0102'
SNARE_CHARACTERS = (
    _c('backbeat', 2.5, '0000 9000 0000 9000', (2, 2), '0010 0012 0200 0123', (0, 3)),
    _c('late', 2.0, '0000 3004 0050 6304', (1, 3), '0000 0010 0100 0010', (0, 2)),
    _c('one drop', 2.0, '0000 3000 0030 9020', (1, 2), '0000 0002 0001 0303', (0, 2)),
    _c('broken', 2.0, '0003 7000 0306 0450', (2, 4), '0100 0010 0000 0001', (0, 2)),
    _c('roll', 1.5, '0000 0000 0000 9000', (1, 1), '0000 0001 0023 0679', (2, 5), ghost_chances=(0.5, 0.625, 0.75, 0.875)),
    _c('off-beat', 1.2, '0050 0060 0050 0070', (1, 3), '0001 0000 0001 0001', (0, 2)),
    _c('euclidean', 1.0, kind='euclid', hits=(2, 5), ghost=PERC_GHOST, ghosts=(0, 1)),
)
PERC_CHARACTERS = (
    _c('tresillo', 2.0, '9009 0090 9009 0090', (3, 6), PERC_GHOST, (0, 2)),
    _c('euclidean', 2.0, kind='euclid', hits=(3, 7), ghost=PERC_GHOST, ghosts=(0, 2)),
    _c('cycle', 2.0, kind='cycle', periods=(7, 6, 5, 3)),
    _c('off-grid', 1.5, '0303 0503 0305 0306', (2, 5), '0010 0010 0010 0010', (0, 2)),
    _c('answer', 1.5, '0000 0000 0343 5364', (2, 4), '0001 0010 0000 0000', (0, 1)),
)
CHARACTERS = {
    'kick': (
        _c('four on the floor', 6.0, '9000 9000 9000 9000', (4, 4), '0001 0002 0032 0053', (0, 2)),
        _c('rolling', 2.0, '9000 9000 9000 9000', (4, 4), '0004 0004 0004 0006', (2, 4), ghost_chances=(0.75, 0.875, 1.0),
           ghost_level=0.62),
        _c('broken', 1.5, '9002 0064 5063 3050', (3, 5), '0010 0100 0001 0102', (0, 2)),
        _c('half time', 1.0, '9000 0030 9050 0040', (2, 4), '0000 0001 0000 0012', (0, 1)),
        _c('tresillo', 1.0, '9006 0060 6006 0060', (3, 6), '0000 0001 0000 0002', (0, 1)),
    ),
    'snare': SNARE_CHARACTERS,
    # Claps: the same characters, the backbeat more often.
    'clap': tuple(dict(c, weight=c['weight'] * (2.0 if c['name'] == 'backbeat' else 0.75)) for c in SNARE_CHARACTERS),
    # Rimshots: an accent, not a groove: few hits, in the percussion rhythms.
    'rim': (
        _c('tresillo', 2.0, '9009 0090 9009 0090', (2, 4), '0100 0000 0100 0000', (0, 1)),
        _c('euclidean', 2.0, kind='euclid', hits=(2, 4), ghost=PERC_GHOST, ghosts=(0, 1)),
        _c('cycle', 2.0, kind='cycle', periods=(7, 6, 5)),
        _c('off-grid', 1.5, '0303 0503 0305 0306', (1, 3), '0010 0010 0010 0010', (0, 1)),
        _c('answer', 1.5, '0000 0000 0343 5364', (1, 3)),
        _c('one shot', 1.5, '0003 0040 0006 0050', (1, 2)),
    ),
    # Techno first: the off-beat ("tss" on the and), the off-beat with a 16th
    # after it ("tss-k"), driving 16ths accented on the off-beat, 8ths; the
    # syncopated, Euclidean and cycle ones only now and then.
    'closed_hat': (
        _c('off-beat', 5.0, '0090 0090 0090 0090', (4, 4), '0003 0003 0003 0005', (0, 3)),
        _c('off-beat pickup', 3.0, '0097 0097 0097 0098', (5, 8), '0100 0100 0100 0100', (0, 1)),
        _c('sixteenths', 3.0, '6595 6595 6595 6595', (12, 16)),
        _c('eighths', 1.5, '9090 9090 9090 9090', (8, 8), '0101 0102 0101 0103', (0, 3)),
        _c('gallop', 1.0, '7096 7096 7096 7096', (8, 12)),
        _c('syncopated', 0.5, '0064 0060 0056 0067', (3, 6), '0100 0101 0100 0000', (0, 2)),
        _c('euclidean', 0.4, kind='euclid', hits=(5, 11)),
        _c('cycle', 0.7, kind='cycle', periods=(5, 3, 3)),
    ),
    'open_hat': (
        _c('off-beat', 3.0, '0060 0070 0060 0080', (1, 4)),
        _c('bar end', 2.0, '0000 0030 0000 0090', (1, 2)),
        _c('syncopated', 2.0, '0003 0005 0030 0504', (1, 3)),
        _c('cycle', 1.0, kind='cycle', periods=(7, 6, 5)),
    ),
    'shaker': (
        _c('sixteenths', 3.0, '7595 7595 7595 7595', (10, 16)),
        _c('off-beat', 1.5, '0090 0090 0090 0090', (4, 4), '0103 0103 0103 0105', (0, 4)),
        _c('gallop', 1.5, '7096 7096 7096 7096', (8, 12)),
        _c('cycle', 1.0, kind='cycle', periods=(5, 3, 3)),
        _c('euclidean', 1.0, kind='euclid', hits=(5, 11)),
    ),
    'ride': (
        _c('quarters', 2.5, '9000 9000 9000 9000', (4, 4), '0030 0030 0030 0030', (0, 3)),
        _c('off-beat', 2.5, '0090 0090 0090 0090', (4, 4), '0001 0001 0001 0003', (0, 2)),
        _c('eighths', 1.5, '9070 9070 9070 9070', (6, 8)),
        _c('cycle', 1.5, kind='cycle', periods=(6, 5, 3)),
    ),
    'crash': (
        _c('downbeat', 1.0, kind='first'),
    ),
    'tom': (
        _c('fill', 3.0, kind='fill', hits=(2, 5)),
        _c('answer', 2.0, '0000 0000 0343 5364', (2, 4), '0001 0010 0000 0000', (0, 1)),
        _c('tresillo', 1.5, '9009 0090 9009 0090', (3, 6)),
        _c('cycle', 1.5, kind='cycle', periods=(7, 6, 5, 3)),
        _c('off-grid', 1.0, '0303 0503 0305 0306', (2, 5)),
    ),
    'conga': PERC_CHARACTERS,
    'cowbell': PERC_CHARACTERS + (_c('clave', 2.0, '9009 0090 0090 9000', (3, 5)),),
    'clave': PERC_CHARACTERS + (_c('clave', 3.0, '9009 0090 0090 9000', (3, 5)),),
    'perc': PERC_CHARACTERS,
}
# Velocity accents on the four 16ths of a beat (-1 to 1), by family.
ACCENTS = {
    'kick': (0.0, 0.0, 0.0, 0.0),
    'snare': (0.0, -0.3, 0.0, -0.3),
    'hat': (-0.3, -0.8, 1.0, -0.5),
    'shaker': (0.6, -0.8, 0.3, -0.5),
    'cymbal': (0.5, -0.5, 0.5, -0.5),
    'crash': (0.0, 0.0, 0.0, 0.0),
    'perc': (0.3, -0.5, 0.2, -0.3),
}
ACCENT_DEPTH = 0.22           # the most an accent moves a velocity
SOFT_VELOCITY, HARD_VELOCITY = 85, 115      # usual velocity after the softest / hardest press
GHOST_LEVEL = (0.4, 0.6)      # a ghost note's velocity, as a share of the usual one


# --- Shared machinery ----------------------------------------------------------

def _lerp(low, high, amount):
    return low + (high - low) * amount


def _clamp(value, low, high):
    return max(low, min(high, value))


def _choose(rng, items, weights):
    total = sum(weights)
    if total <= 0:
        return items[rng.randrange(len(items))]
    point = rng.random() * total
    for item, weight in zip(items, weights):
        point -= weight
        if point <= 0:
            return item
    return items[-1]


def _choose_character(characters, creativity, rng, strength=None, steps_per_bar=BAR):
    """Common characters come up more often; the more creative, the more even.
    `strength`: the harder, the likelier the busy characters (DENSITY_LEAN)."""
    flat = 1.0 - 0.75 * creativity
    weights = [c['weight'] ** flat for c in characters]
    if strength is not None and DENSITY_LEAN:
        densities = [_busiest(c, steps_per_bar) for c in characters]
        mean = sum(densities) / float(len(densities))
        weights = [w * (d / mean) ** (DENSITY_LEAN * (strength - 0.5)) for w, d in zip(weights, densities)]
    return _choose(rng, characters, weights)


def _busiest(character, steps_per_bar=BAR):
    """Notes a bar a character gives at its busiest (main + ghosts), at least 1."""
    kind = character.get('kind')
    if kind == 'cycle':
        return max(1.0, steps_per_bar / float(min(character['periods'])))
    if kind in ('euclid', 'fill'):
        return float(max(1, character['hits'][1]))
    if kind == 'first':
        return 1.0
    return float(max(1, character['count'][1] + character['ghosts'][1]))


def _draw(weights, count, creativity, rng):
    """`count` keys of `weights` ({step: 0-9}), likelier the heavier; anchors (9)
    first. The more creative, the flatter the odds, and steps with no weight
    get a small chance."""
    flat = 1.0 - 0.6 * creativity
    floor = 0.06 * max(0.0, creativity - 0.3)
    keyed = []
    for step, weight in weights.items():
        if weight >= ANCHOR:
            keyed.append((2.0 + rng.random(), step))
            continue
        share = max(weight / float(ANCHOR), floor) if weight is not None else 0.0
        if share > 0.0:
            keyed.append((rng.random() ** (1.0 / share ** flat), step))
    keyed.sort(reverse=True)
    return [step for _, step in keyed[:max(0, count)]]


def metric_position(step, steps_per_bar):
    """Where a step falls in a bar of 16 (0-15), or None when it's between two
    16ths (1/32 steps). Triplet steps go to the nearest 16th of their beat."""
    in_bar = step % steps_per_bar
    position = in_bar * BAR / float(steps_per_bar)
    if abs(position - round(position)) < 1e-6:
        return int(round(position)) % BAR
    per_beat = steps_per_bar / 4.0
    if per_beat in (3.0, 6.0, 12.0):
        beat, sub = divmod(in_bar, int(per_beat))
        third = sub * 3.0 / per_beat
        if abs(third - round(third)) < 1e-6:
            return int(beat) * 4 + (0, 2, 3)[int(round(third))]
        return None
    if per_beat > 4:
        return None
    return int(position) % BAR


def euclid(hits, steps, rotation=0):
    """`hits` spread as evenly as possible over `steps` (Bjorklund's rhythms)."""
    hits = _clamp(hits, 0, steps)
    return [(i + rotation) % steps for i in range(steps) if (i * hits) % steps < hits]


def _count(low_high, strength, bars, rng, jitter=True):
    low, high = low_high
    value = _lerp(low, high, strength) * bars
    if jitter and high > low:
        value += rng.uniform(-0.6, 0.6)
    return int(_clamp(round(value), min(1, low), max(1, int(round(high * bars)))))


def _bar_plan(bars, creativity, rng):
    """For each bar after the first: 'same', 'varied' or 'new'. Phrases mostly
    repeat and change at the end; the more creative, the less they repeat."""
    plan = []
    for bar in range(1, bars):
        last = bar == bars - 1
        fresh = (0.3 if last else 0.12) * (0.5 + creativity)
        varied = 0.5 if last else 0.25
        point = rng.random()
        plan.append('new' if point < fresh else 'varied' if point < fresh + varied else 'same')
    return plan


def _rhythm(character, n_steps, first_step, steps_per_bar, strength, creativity, rng, blocked=()):
    """(main steps, ghost steps) for a character, steps counted from 0."""
    blocked = set(blocked)
    kind = character.get('kind')
    free = [s for s in range(n_steps) if s not in blocked]
    if kind == 'cycle':
        # A cycle of 3, 5, 6 or 7 steps across the whole loop: it drifts against
        # the bar, and starts again with the loop. Harder presses: shorter cycles.
        periods = character['periods']
        index = int(_clamp(round(strength * (len(periods) - 1) + rng.uniform(-0.7, 0.7)), 0, len(periods) - 1))
        period = periods[index]
        offset = rng.randrange(period)
        return [s for s in free if (first_step + s) % period == offset], []
    if kind == 'first':
        # The loop's first step (a crash), once: it's an event, not a pattern.
        steps = [0]
        return [s for s in steps if s in free], []
    if kind == 'fill':
        # The end of the last bar, busier towards the bar line.
        start = max(0, n_steps - max(2, steps_per_bar * 3 // 8))
        weights = dict((s, 3 + 5 * (s - start) // max(1, n_steps - start - 1)) for s in free if s >= start)
        main = _draw(weights, _count(character['hits'], strength, 1, rng), creativity, rng)
        return sorted(main), []

    bars = max(1, -(-n_steps // steps_per_bar))
    first_bar = first_step // steps_per_bar
    main, ghosts = set(), set()
    plan = ['new'] + _bar_plan(bars, creativity, rng)
    rotation = rng.randrange(steps_per_bar)
    hits = _count(character['hits'], strength, 1, rng) if kind == 'euclid' else None
    pattern = None        # the first bar's (main, ghost) steps, from its bar line
    for bar, what in enumerate(plan):
        bar_start = (first_bar + bar) * steps_per_bar - first_step
        steps = [s for s in range(bar_start, bar_start + steps_per_bar) if 0 <= s < n_steps and s not in blocked]
        if what != 'new' and pattern is not None:
            bar_main = set(bar_start + s for s in pattern[0])
            bar_ghosts = set(bar_start + s for s in pattern[1])
            if what == 'varied':
                bar_main, bar_ghosts = _vary(character, bar_main, bar_ghosts, steps, first_step, steps_per_bar,
                                             creativity, rng)
            bar_main &= set(steps)
            bar_ghosts &= set(steps)
        else:
            share = len(steps) / float(steps_per_bar)
            if kind == 'euclid':
                turn = rotation if what == 'new' and bar == 0 else rng.randrange(steps_per_bar)
                wanted = set(bar_start + s for s in euclid(hits, steps_per_bar, turn))
                bar_main = wanted & set(steps)
            else:
                weights = _weights(character['main'], steps, first_step, steps_per_bar)
                places = sum(1 for w in weights.values() if w) + (1 if creativity > 0.6 else 0)
                wanted = min(places, _count(character['count'], strength, share, rng))
                bar_main = set(_draw(weights, wanted, creativity, rng))
            bar_ghosts = set()
            if character.get('ghost') and character['ghosts'][1] > 0:
                weights = _weights(character['ghost'], [s for s in steps if s not in bar_main], first_step, steps_per_bar)
                wanted = _lerp(character['ghosts'][0], character['ghosts'][1], strength) * share + rng.uniform(-0.5, 0.5)
                bar_ghosts = set(_draw(weights, int(round(wanted)), creativity, rng))
        if pattern is None:
            pattern = (set(s - bar_start for s in bar_main), set(s - bar_start for s in bar_ghosts))
        main |= bar_main
        ghosts |= bar_ghosts - bar_main
    return sorted(main), sorted(ghosts)


def _weights(bar_map, steps, first_step, steps_per_bar):
    weights = {}
    for step in steps:
        position = metric_position(first_step + step, steps_per_bar)
        weights[step] = bar_map[position] if position is not None else 0
    return weights


def _vary(character, main, ghosts, steps, first_step, steps_per_bar, creativity, rng):
    """A bar like the first one, with a note moved, added or dropped (never an
    anchor), and new ghosts."""
    main = set(main)
    bar_map = character.get('main')
    weights = _weights(bar_map, steps, first_step, steps_per_bar) if bar_map else dict((s, 3) for s in steps)
    loose = [s for s in main if weights.get(s, 0) < ANCHOR]
    spare = dict((s, w) for s, w in weights.items() if s not in main)
    move = rng.random()
    if loose and move < 0.5:
        main.discard(rng.choice(loose))
        main.update(_draw(spare, 1, creativity, rng))
    elif move < 0.8 or not loose:
        # Likelier late in the bar: a push into the next one.
        late = dict((s, (w or 1) * (3 if s % steps_per_bar >= steps_per_bar * 5 // 8 else 1)) for s, w in spare.items())
        main.update(_draw(dict((s, min(w, ANCHOR - 1)) for s, w in late.items()), 1, max(creativity, 0.5), rng))
    else:
        main.discard(rng.choice(loose))
    if character.get('ghost'):
        ghost_weights = _weights(character['ghost'], [s for s in steps if s not in main], first_step, steps_per_bar)
        ghosts = set(_draw(ghost_weights, max(len(ghosts), 1) if character['ghosts'][1] else 0, creativity, rng))
    return main, set(ghosts) - main


def _free_share(character, n_steps, steps_per_bar, blocked):
    """How much of a character's map is on steps no other sound of the family has."""
    if not character.get('main'):
        return 1.0
    blocked = set(blocked)
    weights = _weights(character['main'], range(n_steps), 0, steps_per_bar)
    total = sum(weights.values())
    return sum(w for s, w in weights.items() if s not in blocked) / float(total) if total else 0.0


# --- Drums ---------------------------------------------------------------------

def generate_drums(role, n_steps, strength, creativity, rng, blocked=(), steps_per_bar=BAR):
    """A pattern for one drum sound. `blocked`: steps taken by other sounds of
    its family. Returns (notes, description); the notes have no pitch."""
    characters = CHARACTERS.get(role) or CHARACTERS['perc']
    creativity = creativity * DRUM_CREATIVITY_SCALE
    # A character whose places are mostly free: with the snare on the backbeat,
    # the clap gets another character rather than a backbeat's leftovers.
    character, best = None, -1.0
    for _ in range(6):
        candidate = _choose_character(characters, creativity, rng, strength, steps_per_bar)
        share = _free_share(candidate, n_steps, steps_per_bar, blocked)
        if share > best:
            character, best = candidate, share
        if share >= 0.6:
            break
    boost = 1.0 + (0.0 if role in HARD_HIT_SKIP else HARD_HIT_EXTRA * strength ** 2)
    if boost > 1.0 and not character.get('kind'):
        character = dict(character, count=(character['count'][0], character['count'][1] * boost),
                         ghosts=(character['ghosts'][0], character['ghosts'][1] * boost))
    elif boost > 1.0 and character.get('kind') in ('euclid', 'fill'):
        character = dict(character, hits=(character['hits'][0], character['hits'][1] * boost))
    main, ghosts = _rhythm(character, n_steps, 0, steps_per_bar, strength, creativity, rng, blocked)
    if not main and not ghosts and character.get('kind') != 'first':
        # Its places are taken (a second kick under four on the floor...): fill the gaps.
        free = dict((s, 3) for s in range(n_steps) if s not in set(blocked) and metric_position(s, steps_per_bar) is not None)
        main = sorted(_draw(free, _count((1, 4), strength, max(1, n_steps // steps_per_bar), rng), 1.0, rng))
    family = drum_family(role)
    accents = ACCENTS[family]
    base = _lerp(SOFT_VELOCITY, HARD_VELOCITY, strength)
    depth = ACCENT_DEPTH * (0.4 + 0.6 * strength)
    bar_map = character.get('main')
    notes = []
    for step in main:
        position = metric_position(step, steps_per_bar)
        position = position if position is not None else 1
        velocity = base * (1.0 + depth * accents[position % 4]) + rng.uniform(-4, 4)
        probability, deviation = 1.0, 0.0
        weight = bar_map[position] if bar_map else ANCHOR
        if character.get('kind') == 'fill':
            # A fill doesn't come every time, and builds up.
            probability = rng.choice(LIKELY_CHANCES + (1.0,))
            velocity = base * _lerp(0.7, 1.05, (step - main[0]) / float(max(1, main[-1] - main[0]))) + rng.uniform(-4, 4)
        elif character.get('kind') == 'first':
            probability = CRASH_CHANCE
        elif weight < 6 and _unusual(rng, creativity / DRUM_CREATIVITY_SCALE):
            probability = rng.choice(LIKELY_CHANCES)      # a few unusual places come and go
        if family in ('hat', 'shaker', 'cymbal', 'perc') and position % 2 == 1:
            deviation = -float(round(_lerp(6, 24, strength)))      # weak 16ths: a loose hand
        notes.append(Note(step, None, 1, float(_clamp(round(velocity), 1, 127)), probability, deviation))
    low, high = (character.get('ghost_level', None),) * 2 if character.get('ghost_level') else GHOST_LEVEL
    for step in ghosts:
        velocity = base * rng.uniform(low, high)
        probability = _ghost_chance(rng, character.get('ghost_chances'))
        notes.append(Note(step, None, 1, float(_clamp(round(velocity), 1, 127)), probability, -10.0))
    notes.sort()
    return notes, '%s "%s"' % (ROLE_NAMES.get(role, role), character['name'])


FAMILY_ORDER = ('kick', 'snare', 'hat', 'shaker', 'cymbal', 'crash', 'perc')


# A whole kit (Shift + clip pad): the core sounds and the others are written
# this much as strong as the hit (fewer notes, softer), so a hard hit gives a
# full groove, not every sound at its busiest.
KIT_CORE = ('kick', 'snare', 'clap', 'closed_hat')
KIT_CORE_STRENGTH = 0.8
KIT_EXTRA_STRENGTH = 0.4
KIT_SIZE = (2, 4)             # sounds in a new drum clip (Shift + clip pad): soft press, hard press
KIT_HAT_FIRST = 0.6           # after the kick: the hi-hat before the snare / clap this often
KIT_CRASH_CHANCE = 0.1        # how often a whole kit gets a crash (it's left out of the other extras)
CRASH_CHANCE = 0.25           # a crash note's chance to play (Live's Chance), each time round the loop


def kit_strength(role, strength):
    """How strong one sound of a whole kit is written, for the hit's strength."""
    return strength * (KIT_CORE_STRENGTH if role in KIT_CORE else KIT_EXTRA_STRENGTH)


def choose_kit(roles, strength, creativity, rng):
    """Which sounds a whole new drum pattern uses, in the order to write them:
    few, so what came in is easy to hear: KIT_SIZE sounds (2 for a soft press,
    up to 4 for a hard one). First a kick, then a hi-hat or a snare / clap (the
    hi-hat more often), then the other one, then one extra (an open hat, a
    percussion, rarely a crash). Without a kick (another track has it), the
    others move up. `roles`: {pitch: role} of the rack's pads."""
    by_role = {}
    for pitch in sorted(roles):
        by_role.setdefault(roles[pitch], []).append(pitch)

    def one(*names):
        pads = [p for name in names for p in by_role.get(name, [])]
        return [rng.choice(pads)] if pads else []

    low, high = KIT_SIZE
    size = int(_clamp(round(_lerp(low, high, strength) + rng.uniform(-0.8, 0.3) + 0.3 * (creativity - 0.5)), low, high))
    hat, snare = one('closed_hat'), one('clap', 'snare')
    pair = [hat, snare] if rng.random() < KIT_HAT_FIRST else [snare, hat]
    kit = []
    for group in [one('kick')] + pair:
        if len(kit) < size:
            kit += group
    taken = set(roles[p] for p in kit)
    rest = [p for p in sorted(roles) if p not in kit and roles[p] not in ('kick', 'crash')
            and not (roles[p] in ('clap', 'snare', 'rim') and taken & set(('clap', 'snare')))]
    rng.shuffle(rest)
    # The open hat first among the extras, half the time; a crash now and then.
    opens = [p for p in rest if roles[p] == 'open_hat']
    if opens and rng.random() < 0.5:
        rest.remove(opens[0])
        rest.insert(0, opens[0])
    if rng.random() < KIT_CRASH_CHANCE:
        rest = one('crash') + rest
    kit += rest[:max(0, size - len(kit))]
    return sorted(kit, key=lambda p: (FAMILY_ORDER.index(drum_family(roles[p])), p))


# --- Bass and melody -----------------------------------------------------------

DEGREES = {0: 'root', 1: 'flat second', 2: 'second', 3: 'third', 4: 'third', 5: 'fourth', 6: 'tritone', 7: 'fifth',
           8: 'sixth', 9: 'sixth', 10: 'seventh', 11: 'seventh'}
# How likely each degree is, by the strength of the step: the bar's first step,
# a beat, an off-beat (the "and"), a weak 16th. The root rules the strong
# steps; the fifth, third and seventh come in on the weak ones.
PITCH_TABLES = {
    'bass': {
        'bar':  {'root': 10, 'fifth': 1.0, 'third': 0.7, 'seventh': 0.2, 'fourth': 0.1},
        'beat': {'root': 7, 'fifth': 2.0, 'third': 1.6, 'seventh': 0.8, 'fourth': 0.4, 'second': 0.2, 'flat second': 0.3,
                 'sixth': 0.2},
        'and':  {'root': 5, 'fifth': 2.6, 'third': 2.3, 'seventh': 1.5, 'fourth': 0.8, 'second': 0.5, 'flat second': 0.6,
                 'sixth': 0.4, 'tritone': 0.1},
        'weak': {'root': 3.5, 'fifth': 2.6, 'third': 2.6, 'seventh': 2.0, 'fourth': 1.0, 'second': 1.0, 'flat second': 1.0,
                 'sixth': 0.6, 'tritone': 0.2},
    },
    # Melodies: the root and the fifth hold the key; the third gives its colour
    # (minor or major) but never outweighs the root, and the seventh stays light:
    # third + fifth + seventh is the relative major's chord (F-A-C in D minor),
    # so weighing them like the root made melodies sound major.
    'melody': {
        'bar':  {'root': 9, 'fifth': 4, 'third': 3, 'seventh': 0.8, 'fourth': 1, 'second': 0.8, 'flat second': 0.4,
                 'sixth': 0.6, 'tritone': 0.1},
        'beat': {'root': 6, 'fifth': 4, 'third': 3, 'seventh': 1.2, 'fourth': 1.2, 'second': 1.2, 'flat second': 0.5,
                 'sixth': 0.8, 'tritone': 0.2},
        'and':  {'root': 4, 'fifth': 3.5, 'third': 3, 'seventh': 2, 'fourth': 2, 'second': 2, 'flat second': 0.7,
                 'sixth': 1.4, 'tritone': 0.3},
        'weak': {'root': 3, 'fifth': 3, 'third': 3, 'seventh': 2.2, 'fourth': 2, 'second': 2.5, 'flat second': 0.9,
                 'sixth': 1.8, 'tritone': 0.4},
    },
    # Stabs: chords on the root, the fourth and the fifth only, which in a minor
    # key are all minor chords (i, iv, v): the others (III, VI, VII) are major.
    'stabs': {'root': 6, 'fifth': 3, 'fourth': 2},
}
# Bass lines: the four beats of the bar (where a techno kick plays) get at most
# this weight in every bass map (0-9), and a computed rhythm (cycle) keeps a
# note on a beat only this often.
BASS_BEAT_WEIGHT = 1
BASS_BEAT_KEEP = 0.25

# After a note that isn't the root, the root is this much likelier.
ROOT_PULL = {'bass': 2.8, 'melody': 1.8}
# 'wild': any row, but the root this much likelier on the bar's first step and
# at the end of a phrase, so the key is still heard.
WILD_ROOT_WEIGHT = {'bar': 4.0, 'beat': 1.5, 'and': 1.0, 'weak': 1.0}
# Bass lines stay hypnotic: their character, notes and bar repeats are chosen
# with CREATIVITY at most this (melodies use the whole of it).
BASS_CREATIVITY_MAX = 0.5
STRONGER = {'weak': 'and', 'and': 'beat', 'beat': 'bar', 'bar': 'bar'}
# 'length': 'short' = one step, 'long' = held towards the next note, 'mixed'.
MELODIC_CHARACTERS = {
    'bass': (
        # Hypnotic, Berghain-style first: rolling 16ths, driving lines, off-beats.
        _c('rolling', 6.0, '0888 0888 0888 0888', (6, 12), length='short', accent332=True),
        _c('driving', 3.0, '6777 6777 6777 6777', (8, 16), length='short', accent332=True),
        _c('off-beat', 3.0, '0092 0093 0092 0094', (3, 7), length='short'),
        _c('3-3-2', 2.0, '9119 1191 9119 1191', (3, 8), length='mixed', accent332=True),
        _c('syncopated', 0.8, '6007 0070 0640 5007', (3, 6), '0100 0001 0001 0100', (0, 2), length='mixed'),
        _c('dub', 0.6, '8004 0053 0063 0340', (2, 4), '0000 0100 0001 0002', (0, 1), length='long'),
        _c('cycle', 0.8, kind='cycle', periods=(7, 5, 3, 3), length='short'),
    ),
    'melody': (
        _c('cycle', 3.0, kind='cycle', periods=(7, 6, 5, 3), length='short'),
        _c('sparse', 1.0, '6002 0050 0304 0052', (2, 5), length='long'),
        _c('syncopated', 3.5, '7030 0605 0060 5030', (3, 7), '0001 0100 0001 0001', (0, 2), length='mixed'),
        _c('shift register', 2.0, kind='turing', length='short'),
        _c('stabs', 1.5, '0050 0360 0050 2460', (1, 3), length='mixed', chords=True),
    ),
}


def _degree(pitch, root):
    return DEGREES[(pitch - root) % 12]


def _strength_class(position):
    if position is None:
        return 'weak'
    if position == 0:
        return 'bar'
    return ('beat', 'weak', 'and', 'weak')[position % 4]


def _palette(style, pitches, root, strength, creativity, rng):
    """The few notes a pattern uses: the root (the lowest one for a bass) and
    one to four more, the important degrees first. 'wild': every row."""
    roots = [p for p in pitches if (p - root) % 12 == 0]
    home = roots[0] if roots else pitches[0]
    if style == 'wild':
        return home, list(pitches)
    if style == 'bass':
        # Few notes: the root and one to three more (hypnotic, not a melody).
        size = 2 + int(round(1.5 * strength + 0.5 * creativity + rng.uniform(-0.6, 0.4)))
        size = _clamp(size, 2, min(len(pitches), 4))
    else:
        size = 3 + int(round(2 * strength + creativity + rng.uniform(-0.5, 0.5)))
        size = _clamp(size, 2, min(len(pitches), 6))
    table = PITCH_TABLES[style]['weak']
    weights = {}
    for pitch in pitches:
        if pitch == home:
            continue
        degree = _degree(pitch, root)
        weight = table.get(degree, 0.2)
        if degree == 'root':
            weight = table['fifth']        # the root an octave up: as welcome as a fifth
        weights[pitch] = min(ANCHOR - 1, weight * 2.5)
    others = _draw(weights, size - 1, creativity, rng)
    return home, sorted([home] + others)


def _pitch_weights(style, palette, home, root, strength_class, previous, creativity, last):
    if style == 'wild':
        # Any row, as likely as any other (no pull back to the root), except that the
        # root comes back on the bar's first step, so the key is still heard.
        return [(WILD_ROOT_WEIGHT[strength_class] if (pitch - root) % 12 == 0 else 1.0) * (0.5 if pitch == previous else 1.0)
                for pitch in palette]
    if style == 'stabs':
        table = PITCH_TABLES['stabs']
        return [table.get(_degree(pitch, root) if pitch != home else 'root', 0.0) for pitch in palette]
    table = PITCH_TABLES[style][strength_class]
    flat = 1.0 - 0.6 * creativity
    weights = []
    for index, pitch in enumerate(palette):
        degree = _degree(pitch, root) if pitch != home else 'root'
        weight = table.get(degree, 0.05)
        if degree == 'root' and pitch != home:
            # The octave: a jump, for the weaker steps.
            weight *= 0.25 if strength_class in ('bar', 'beat') else 0.6
        if previous is not None:
            if pitch == home and previous != home:
                weight *= ROOT_PULL[style]
            if pitch == previous and pitch != home:
                weight *= 0.5
            if style == 'melody':
                weight /= 1.0 + 0.3 * abs(index - palette.index(previous))
        if last and style == 'bass' and degree in ('seventh', 'second', 'flat second', 'fifth'):
            weight *= 1.8            # the last note leans back towards the root
        weights.append(weight ** flat if weight > 0 else 0.0)
    return weights


def _lengths(onsets, n_steps, mode, rng):
    """How many steps each note lasts: never into the next note or past the end."""
    lengths = {}
    for i, step in enumerate(onsets):
        room = (onsets[i + 1] if i + 1 < len(onsets) else n_steps) - step
        if mode == 'long':
            wanted = rng.choice((2, 2, 3, 4))
        elif mode == 'mixed':
            wanted = rng.choice((1, 1, 1, 2, 2, 3))
        else:
            wanted = 1
        lengths[step] = max(1, min(room, wanted))
    return lengths


# Bass lines: a hard hit favours the busy characters (rolling, driving), a soft
# one the sparse ones (dub, cycles). How strongly: 0 = not at all.
BASS_DENSITY_PULL = 4.0


def _density(character):
    """0.25 (a few notes a bar) ... 1 (every 16th), from its most notes a bar."""
    if character.get('kind') == 'cycle':
        return 0.3
    return _clamp(character['count'][1] / 16.0, 0.25, 1.0)


def _by_hit(character, strength):
    """A bass character, likelier the better its density fits the hit."""
    import math
    factor = math.exp(BASS_DENSITY_PULL * (strength - 0.4) * (_density(character) - 0.5))
    return dict(character, weight=character['weight'] * factor)


def _soft_beats(character):
    """A bass character with at most BASS_BEAT_WEIGHT on the beats of its maps."""
    soft = dict(character, soft_beats=True)
    for key in ('main', 'ghost'):
        if character.get(key):
            soft[key] = [min(w, BASS_BEAT_WEIGHT) if i % 4 == 0 else w for i, w in enumerate(character[key])]
    return soft


def _chord_above(pitch, palette, strength, rng):
    """One or two notes above `pitch`, two and four rows up (thirds in a scale)."""
    index = palette.index(pitch) if pitch in palette else None
    if index is None:
        return ()
    # A third and a fifth up, but no tritone (diminished chords sound out of place here).
    above = [palette[i] for i in (index + 2, index + 4) if i < len(palette) and (palette[i] - pitch) % 12 != 6]
    if len(above) == 2 and rng.random() > 0.4 + 0.5 * strength:
        above = above[:1]
    return tuple(above)


def _melodic_cell(style, character, palette, home, root, n_steps, first_step, steps_per_bar, strength, creativity, rng,
                  blocked=()):
    """Notes for `n_steps` from `first_step` (steps counted from 0 in the result)."""
    kind = character.get('kind')
    base = _lerp(SOFT_VELOCITY, HARD_VELOCITY, strength)
    depth = 0.18 * (0.4 + 0.6 * strength)
    ghosts = []
    fixed = None            # step -> pitch, for the computed kinds
    if kind == 'turing':
        # A short loop of notes and rests, repeated; each repeat may change a step.
        # A soft hit: a longer loop (its first step always plays, so a 4-step loop is 4 notes a bar at least).
        lengths = (8, 8, 6, 16) if strength < 0.5 else (4, 8, 8, 6)
        length = 4 if n_steps <= 8 else rng.choice([l for l in lengths if l <= n_steps] or [n_steps])
        density = _lerp(0.1, 0.5, strength)      # share of the loop's steps with a note
        register = []
        for i in range(length):
            position = metric_position(first_step + i, steps_per_bar)
            weights = _pitch_weights(style, palette, home, root, _strength_class(position), None, creativity, False)
            on = rng.random() < density or i == 0
            register.append(_choose(rng, palette, weights) if on else None)
        fixed = {}
        for step in range(n_steps):
            slot = step % length
            if step >= length and slot and rng.random() < 0.06 + 0.12 * creativity:
                # A step changes: a new note, or a rest, as dense as the loop was made (it doesn't fill up).
                weights = _pitch_weights(style, palette, home, root, 'weak', None, creativity, False)
                register[slot] = _choose(rng, palette, weights) if rng.random() < density else None
            if register[slot] is not None:
                fixed[step] = register[slot]
        fixed = dict((s, p) for s, p in fixed.items() if s not in blocked)
        onsets = sorted(fixed)
    else:
        onsets, ghosts = _rhythm(character, n_steps, first_step, steps_per_bar, strength, creativity, rng, blocked)
        if kind == 'cycle':
            # The notes turn in their own, different cycle: the phrase keeps shifting.
            period = onsets[1] - onsets[0] if len(onsets) > 1 else 3
            turns = [q for q in (2, 3, 4, 5) if q != period and q <= max(2, len(palette) + 1)]
            turn = rng.choice(turns)
            sequence = [home]
            for _ in range(turn - 1):
                weights = _pitch_weights(style, palette, home, root, 'weak', sequence[-1], creativity, False)
                sequence.append(_choose(rng, palette, weights))
            origin = (first_step + onsets[0]) // period if onsets else 0
            fixed = dict((step, sequence[((first_step + step) // period - origin) % turn]) for step in onsets)
    if character.get('soft_beats') and onsets:
        # A bass: few notes on the beats (where the kick plays), in the computed rhythms too.
        on_beat = set(s for s in onsets if metric_position(first_step + s, steps_per_bar) in (0, 4, 8, 12))
        dropped = set(s for s in on_beat if rng.random() > BASS_BEAT_KEEP)
        if len(dropped) < len(onsets):
            onsets = [s for s in onsets if s not in dropped]
            if fixed is not None:
                fixed = dict((s, p) for s, p in fixed.items() if s not in dropped)
    if not onsets:
        onsets = [0]
        fixed = None if fixed is None else {0: home}
    lengths = _lengths(onsets, n_steps, character.get('length', 'short'), rng)
    notes = []
    previous, previous_step = None, None
    for i, step in enumerate(onsets):
        position = metric_position(first_step + step, steps_per_bar)
        strength_class = _strength_class(position)
        if fixed is not None:
            pitch = fixed[step]
        else:
            if previous_step is None or step - previous_step >= 3:
                strength_class = STRONGER[strength_class]      # a phrase's first note counts for more
            if (i == 0 and style == 'bass') or character.get('chords'):
                strength_class = 'bar'        # (stabs: chords on the main degrees)
            weights = _pitch_weights('stabs' if character.get('chords') else style, palette, home, root, strength_class,
                                     previous, creativity, last=i == len(onsets) - 1 and i > 0 and strength_class == 'weak')
            pitch = _choose(rng, palette, weights)
        accent = {'bar': 0.6, 'beat': 0.3, 'and': 0.1, 'weak': -0.5}[_strength_class(position)]
        if character.get('accent332'):
            accent = 0.8 if (first_step + step) % 8 in (0, 3, 6) else -0.4
        velocity = float(_clamp(round(base * (1.0 + depth * accent) + rng.uniform(-4, 4)), 1, 127))
        probability = 1.0
        if fixed is None and strength_class == 'weak' and pitch != home and _unusual(rng, creativity):
            probability = rng.choice(LIKELY_CHANCES)
        notes.append(Note(step, pitch, lengths[step], velocity, probability, 0.0))
        if character.get('chords'):
            # A stab: one or two more notes, a third and a fifth up in the rows shown.
            for pitch_above in _chord_above(pitch, palette, strength, rng):
                notes.append(Note(step, pitch_above, lengths[step], max(1.0, velocity - 8), probability, 0.0))
        previous, previous_step = pitch, step
    by_step = dict((n.step, n) for n in notes)
    for step in ghosts:
        # A ghost repeats the note before it, softly, and not every time.
        before = [n for n in notes if n.step < step]
        pitch = before[-1].pitch if before else home
        if step in by_step:
            continue
        notes.append(Note(step, pitch, 1, float(_clamp(round(base * rng.uniform(0.45, 0.6)), 1, 127)),
                          _ghost_chance(rng), -10.0))
    notes.sort()
    return _no_overlap(notes, n_steps)


def _no_overlap(notes, n_steps):
    """Shorten notes that would run into the next note of their pitch, or past the end."""
    result = []
    for i, note in enumerate(notes):
        later = [n.step for n in notes[i + 1:] if n.pitch == note.pitch and n.step > note.step]
        room = (min(later) if later else n_steps) - note.step
        result.append(note._replace(length=max(1, min(note.length, room))))
    return result


def _vary_cell(notes, style, palette, home, root, creativity, rng):
    """The same phrase with a note or two changed (never the first). Chords
    (stabs) keep their notes: changing one would leave a chord on another degree."""
    if len(set(n.step for n in notes)) < len(notes):
        return list(notes)
    changed = []
    for i, note in enumerate(notes):
        if i and note.probability == 1.0 and rng.random() < 0.18 + 0.15 * creativity:
            weights = _pitch_weights(style, palette, home, root, 'weak', notes[i - 1].pitch, creativity, False)
            note = note._replace(pitch=_choose(rng, palette, weights))
        changed.append(note)
    if len(changed) > 2 and rng.random() < 0.25:
        changed.pop(rng.randrange(1, len(changed)))
    return changed


def generate_melodic(style, pitches, root, n_steps, strength, creativity, rng, first_step=0, steps_per_bar=BAR,
                     blocked=()):
    """A bass line or a melody on `pitches` (the rows shown), for `n_steps`
    starting `first_step` steps into the loop. `blocked`: steps (from 0) where
    no note may start. Returns (notes, description)."""
    blocked = set(blocked)
    if style == 'bass':
        creativity = min(creativity, BASS_CREATIVITY_MAX)
    pitches = sorted(set(pitches))
    if not pitches or n_steps < 1:
        return [], 'nothing'
    if style == 'bass':
        characters = tuple(_soft_beats(_by_hit(c, strength)) for c in MELODIC_CHARACTERS['bass'])
    elif style == 'wild':
        # The melody's rhythms (not its chords), with pitches anywhere in the rows.
        characters = tuple(c for c in MELODIC_CHARACTERS['melody'] if not c.get('chords'))
    else:
        style = style if style in MELODIC_CHARACTERS else 'melody'
        characters = MELODIC_CHARACTERS[style]
    character = _choose_character(characters, creativity, rng)
    home, palette = _palette(style, pitches, root, strength, creativity, rng)
    if character.get('chords'):
        palette = pitches          # stabs build chords on the rows shown

    def cell(length, first):
        offset = first - first_step
        local = set(b - offset for b in blocked if offset <= b < offset + length)
        return _melodic_cell(style, character, palette, home, root, length, first, steps_per_bar, strength,
                             creativity, rng, local)

    def shifted(notes, by):
        return [n._replace(step=n.step + by) for n in notes]

    def phrase(length, first):
        """Sometimes two halves, the second like the first; sometimes one sweep."""
        repeats = character.get('kind') not in ('cycle', 'turing')
        chance = (0.4 if length >= steps_per_bar else 0.3) * (1.0 - 0.4 * creativity)
        if repeats and length % 2 == 0 and length >= 8 and rng.random() < chance:
            half = length // 2
            a = cell(half, first)
            b = a if rng.random() < 0.35 else _vary_cell(a, style, palette, home, root, creativity, rng)
            return a + shifted(b, half)
        return cell(length, first)

    if n_steps > steps_per_bar and character.get('kind') not in ('cycle', 'turing'):
        # Several bars: the first, then each bar the same, varied or new.
        bars = -(-n_steps // steps_per_bar)
        first = phrase(min(steps_per_bar, n_steps), first_step)
        notes = list(first)
        for bar, what in enumerate(_bar_plan(bars, creativity, rng), 1):
            start = bar * steps_per_bar
            length = min(steps_per_bar, n_steps - start)
            if what == 'new':
                bar_notes = phrase(length, first_step + start)
            else:
                bar_notes = [n for n in first if n.step < length]
                if what == 'varied':
                    bar_notes = _vary_cell(bar_notes, style, palette, home, root, creativity, rng)
            notes += shifted(bar_notes, start)
    else:
        notes = phrase(n_steps, first_step)
    if blocked:
        # Bars copied from the first may land on a kick the first bar didn't have.
        kept = [n for n in notes if n.step not in blocked]
        notes = kept or notes
    notes = _no_overlap(sorted(notes), n_steps)
    return notes, '%s "%s"' % (style, character['name'])


def describe(notes, home_pitches=()):
    """'9 notes, 2 ghosts' (and how many on the root, for pitched patterns)."""
    ghosts = sum(1 for n in notes if n.probability < 0.7)
    text = '%d note%s' % (len(notes), '' if len(notes) == 1 else 's')
    if home_pitches:
        text += ', %d on the root' % sum(1 for n in notes if n.pitch in home_pitches)
    if ghosts:
        text += ', %d ghost%s' % (ghosts, '' if ghosts == 1 else 's')
    return text


# --- Clip lengths (Shift + clip pad in Session mode) ------------------------------
# Held: the longer the press, the longer the clip, one step every HOLD_STEP
# seconds. Pressed twice quickly: a length that is no power of two bars, so the
# clip drifts against the 4/4 bar and lines up again after a few bars (3 beats:
# every 3 bars). The second press, short: any length from the tables below; held
# a little (HOLD_STEP): one under a bar; held longer: one over a bar.
HOLD_STEP = 0.5               # seconds per length step
HOLD_BARS = (0.5, 1, 2, 4, 8, 16, 32, 64)
DOUBLE_TAP_TIME = 0.3         # seconds from the first release to the second press
# (length in beats, weight). Drums keep to whole beats while the kit has a kick,
# so it stays four on the floor; without one, half beats too.
ODD_LENGTHS = {
    'drum': ((3, 35), (6, 20), (5, 15), (7, 15), (12, 15)),
    'drum without kick': ((3, 30), (6, 15), (5, 12), (7, 12), (12, 12), (3.5, 8), (2.5, 6), (1.5, 5)),
    'melodic': ((3, 25), (7, 15), (6, 15), (3.5, 12), (5, 10), (2.5, 8), (12, 15)),
}


def hold_bars(seconds):
    """Bars for a press held `seconds`."""
    return HOLD_BARS[int(min(max(seconds, 0.0) / HOLD_STEP, len(HOLD_BARS) - 1))]


def odd_set(seconds):
    """Which odd lengths a second press held `seconds` draws from: 'any',
    'short' (under a bar) or 'long' (over a bar)."""
    return 'any' if seconds < HOLD_STEP else 'short' if seconds < 2 * HOLD_STEP else 'long'


def odd_length(kind, seconds, rng, bar=4.0):
    """A length in beats for a double press (kind: a key of ODD_LENGTHS)."""
    which = odd_set(seconds)
    choices = [(beats, weight) for beats, weight in ODD_LENGTHS[kind]
               if which == 'any' or (beats < bar) == (which == 'short')]
    choices = choices or list(ODD_LENGTHS[kind])
    pick = rng.random() * sum(w for _, w in choices)
    for beats, weight in choices:
        pick -= weight
        if pick < 0:
            return float(beats)
    return float(choices[-1][0])


def clip_length(request, kind, has_clip, rng, bar=4.0):
    """Beats for a new or rewritten clip, or None to keep the clip's length.
    request: None (the clip's own length, as before), ('hold', seconds) or
    ('odd', seconds of the second press). A short press keeps an existing
    clip's length; on an empty slot it gives half a bar."""
    if request is None:
        return None
    how, seconds = request
    if how == 'odd':
        return odd_length(kind, seconds, rng, bar)
    if has_clip and seconds < HOLD_STEP:
        return None
    return hold_bars(seconds) * bar
