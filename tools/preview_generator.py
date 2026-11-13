#!/usr/bin/env python3
"""Print patterns from Generator.py as text, to judge them without Live.

    python3 tools/preview_generator.py                 a drum kit, a bass, a melody (hit 100)
    python3 tools/preview_generator.py kick 5          five kicks
    python3 tools/preview_generator.py bass 4 --hit 127 --creativity 0.8
    python3 tools/preview_generator.py kit 3 --steps 32 --seed 1

X = a note, o = a ghost or a note with a chance below 100%, . = nothing.
"""
import argparse
import importlib.util
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('Generator', os.path.join(HERE, '..', 'Generator.py'))
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)

KIT = ('Bass Drum', 'Snare Drum', 'Hand Clap', 'Rim Shot', 'Closed Hi Hat', 'Open Hi Hat', 'Maracas', 'Low Conga',
       'Hi Tom', 'Cow Bell', 'Ride', 'Crash')
NAMES = 'C C# D D# E F F# G G# A A# B'.split()
MINOR = (0, 2, 3, 5, 7, 8, 10)


def strength(hit):
    return ((max(1, min(127, hit)) - 1) / 126.0) ** 2.0


def line(notes, n_steps):
    cells = ['.'] * n_steps
    for n in notes:
        cells[n.step] = 'X' if n.probability >= 1.0 else 'o'
    return ' '.join(''.join(cells[i:i + 4]) for i in range(0, n_steps, 4))


def show_kit(args, rng):
    taken = {}
    for name in KIT:
        role = G.drum_role(name)
        family = G.drum_family(role)
        notes, what = G.generate_drums(role, args.steps, strength(args.hit), args.creativity, rng,
                                       blocked=taken.get(family, set()))
        taken.setdefault(family, set()).update(n.step for n in notes)
        print('%-14s %s   %s' % (name, line(notes, args.steps), what))


def show_drum(args, rng, name):
    role = G.drum_role(name)
    notes, what = G.generate_drums(role, args.steps, strength(args.hit), args.creativity, rng)
    print('%-14s %s   %s' % (name, line(notes, args.steps), what))
    print('%-14s %s' % ('  velocity', ' '.join('%d%s' % (n.velocity, '' if n.probability >= 1 else '(%d%%)' % (n.probability * 100))
                                             for n in notes)))


def show_melodic(args, rng, style):
    root = 0
    pitches = [p for p in range(36 if style == 'bass' else 60, 128) if (p - root) % 12 in MINOR][:7]
    notes, what = G.generate_melodic(style, pitches, root, args.steps, strength(args.hit), args.creativity, rng)
    print('%s   (%s)' % (what, G.describe(notes, [p for p in pitches if p % 12 == root])))
    for pitch in reversed(pitches):
        cells = ['.'] * args.steps
        for n in notes:
            if n.pitch == pitch:
                cells[n.step] = 'X' if n.probability >= 1.0 else 'o'
                for extra in range(1, n.length):
                    cells[n.step + extra] = '-'
        print('  %-3s %s' % (NAMES[pitch % 12], ' '.join(''.join(cells[i:i + 4]) for i in range(0, args.steps, 4))))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('what', nargs='?', default='all', help='kit, bass, melody, wild, or a drum name (kick, "hi hat"...)')
    parser.add_argument('times', nargs='?', type=int, default=1)
    parser.add_argument('--hit', type=int, default=100, help='how hard the pad is hit, 1-127')
    parser.add_argument('--creativity', type=float, default=0.5)
    parser.add_argument('--steps', type=int, default=16)
    parser.add_argument('--seed', type=int, default=None)
    args = parser.parse_args()
    rng = random.Random(args.seed)
    for _ in range(args.times):
        if args.what in ('all', 'kit'):
            show_kit(args, rng)
            print()
        if args.what in ('all', 'bass'):
            show_melodic(args, rng, 'bass')
            print()
        if args.what in ('all', 'melody'):
            show_melodic(args, rng, 'melody')
            print()
        if args.what == 'wild':
            show_melodic(args, rng, 'wild')
            print()
        if args.what not in ('all', 'kit', 'bass', 'melody', 'wild'):
            show_drum(args, rng, args.what)
            print()


if __name__ == '__main__':
    sys.exit(main())
