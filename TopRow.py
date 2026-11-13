from __future__ import absolute_import, print_function, unicode_literals
import re

# Reads Config.BUTTONS / START_TRACKS: which mode each top-row button opens.
# (Config.TOP_ROW, the earlier format with (press, Shift + press) per button,
# still works.)

# Top-row button names (as printed on the Launchpad) -> element names.
BUTTON_ELEMENTS = {
    'left': 'left_button',          # ◀ ▶: their arrow functions move to Shift + ◀ ▶
    'right': 'right_button',
    'note': 'note_mode_button',
    'chord': 'chord_mode_button',
    'custom': 'custom_mode_button',
    'sequencer': 'sequencer_mode_button',
    'projects': 'projects_button',
}
# Internal mode names. The first five sequencers keep the names their track
# locks are saved under in Live Sets (so existing Sets keep working).
KNOWN_MODES = {
    'drum a': 'note', 'drum b': 'chord',
    'melodic a': 'custom', 'melodic b': 'sequencer', 'melodic c': 'projects',
    'note mode': 'note_mode', 'custom mode': 'custom_controls', 'lfo mode': 'lfo_controls',
}
KINDS = ('drum', 'melodic')
SPECIAL_MODES = ('note mode', 'custom mode', 'lfo mode')
# Used if Config.py can't be read (the same as the Config.py that ships).
DEFAULT_TOP_ROW = {
    'Left': ('drum A', None),
    'Right': ('drum B', None),
    'Note': ('melodic A', 'note mode'),
    'Chord': ('melodic B', None),
    'Custom': ('melodic C', 'custom mode'),
    'Sequencer': ('melodic D', 'lfo mode'),
    'Projects': ('melodic E', None),
}
DEFAULT_START_TRACKS = {'drum A': 1, 'drum B': 2, 'melodic A': 4, 'melodic B': 5, 'melodic C': 6,
                        'melodic D': 7, 'melodic E': 8}
# The layout before the arrows took modes (the offline tests use it).
CLASSIC_TOP_ROW = {
    'Note': ('drum A', 'note mode'),
    'Chord': ('drum B', None),
    'Custom': ('melodic A', 'custom mode'),
    'Sequencer': ('melodic B', 'lfo mode'),
    'Projects': ('melodic C', None),
}
CLASSIC_START_TRACKS = {'drum A': 1, 'drum B': 2, 'melodic A': 3, 'melodic B': 4, 'melodic C': 5}


class ModeAssignment(object):
    def __init__(self, element, shifted, mode, kind, label, start_track):
        self.element = element          # e.g. 'note_mode_button'
        self.shifted = shifted          # True: Shift + the button
        self.mode = mode                # internal mode name, e.g. 'note', 'melodic_d'
        self.kind = kind                # 'drum', 'melodic', 'note mode' or 'custom mode'
        self.label = label              # as written in Config, e.g. 'drum A'
        self.start_track = start_track  # 0-based index, or None

    @property
    def layer_element(self):
        return self.element + ('_with_shift' if self.shifted else '')


def _mode_name(label):
    key = ' '.join(label.lower().split())
    if key in KNOWN_MODES:
        return KNOWN_MODES[key]
    return re.sub(r'[^a-z0-9]+', '_', key).strip('_')


def buttons_to_top_row(buttons):
    """BUTTONS ({'Note': mode, 'Shift + Note': mode, ...}) -> TOP_ROW
    ({'Note': (press, Shift + press)}), plus problems with the button names."""
    if not isinstance(buttons, dict):
        return None, ['BUTTONS must be a list in { }, like the one Paunchpad ships with']
    top_row, problems = {}, []
    for key, mode in buttons.items():
        name = ' '.join(str(key).lower().split())
        shifted = name.startswith('shift')
        if shifted:
            name = name[len('shift'):].strip().lstrip('+').strip()
        if name not in BUTTON_ELEMENTS:
            problems.append('unknown button %r (use Left, Right, Note, Chord, Custom, Sequencer, Projects, or Shift + '
                            'one of them)' % key)
            continue
        if shifted and name in ('left', 'right'):
            if mode is not None:
                problems.append('%r: Shift + Left / Right keep the arrows\' own functions, no mode can go there' % key)
            continue
        press, shift = top_row.get(name, (None, None))
        top_row[name] = (press, mode) if shifted else (mode, shift)
    return top_row, problems


def read_top_row(top_row, start_tracks):
    """
    Returns (assignments, problems): a ModeAssignment per button slot in use,
    and a list of messages about entries that were skipped.
    """
    assignments, problems, used = [], [], set()
    if not isinstance(top_row, dict):
        return [], ['TOP_ROW must be a list of buttons in { }, like the one Paunchpad ships with']
    if not isinstance(start_tracks, dict):
        problems.append('START_TRACKS must be a list in { }, like the one Paunchpad ships with')
        start_tracks = {}
    starts = dict((' '.join(str(k).lower().split()), v) for k, v in start_tracks.items())
    for button, modes in top_row.items():
        element = BUTTON_ELEMENTS.get(str(button).strip().lower())
        if element is None:
            problems.append('unknown button %r (use %s)' % (button, ', '.join(b.title() for b in BUTTON_ELEMENTS)))
            continue
        if not isinstance(modes, (tuple, list)) or len(modes) != 2:
            problems.append('%s: write (press, Shift + press), for example (%r, None)' % (button, 'drum A'))
            continue
        for shifted, label in zip((False, True), modes):
            if label is None:
                continue
            if shifted and element in ('left_button', 'right_button'):
                problems.append('Shift + %s keeps the arrow\'s own function, no mode can go there' % button)
                continue
            key = ' '.join(str(label).lower().split())
            kind = key if key in SPECIAL_MODES else key.split(' ')[0]
            if kind not in KINDS + SPECIAL_MODES or (kind in KINDS and key == kind):
                problems.append('%s: unknown mode %r (use drum <name>, melodic <name>, note mode, custom mode, '
                                'lfo mode or None)'
                                % (button, label))
                continue
            mode = _mode_name(key)
            if mode in used:
                problems.append('%s: %r is already on another button (each mode goes on one button)' % (button, label))
                continue
            used.add(mode)
            start = starts.get(key)
            start = start - 1 if isinstance(start, int) and start >= 1 else None
            assignments.append(ModeAssignment(element, shifted, mode, kind, str(label), start))
    return assignments, problems
