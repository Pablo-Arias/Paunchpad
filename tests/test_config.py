# Config.py: any mode on any top-row button (pressed or with Shift).
import logging, sys
import harness as H, mock_live as M
from harness import tap, press, release

class Collect(logging.Handler):
    records = []
    def emit(self, r): self.records.append(self.format(r))
h = Collect(); h.setLevel(logging.WARNING); logging.getLogger().addHandler(h)
results = []
def check(name, cond, detail=''):
    results.append(bool(cond)); print('%s %-74s %s' % ('PASS' if cond else 'FAIL', name, detail))

import Paunchpad as package
SHIFT = 90
NOTE, CHORD, CUSTOM, SEQUENCER, PROJECTS = 94, 95, 96, 97, 98
def shift_tap(cs, cc): press(cs, 'cc', SHIFT); tap(cs, 'cc', cc); release(cs, 'cc', SHIFT)

package.CONFIG_FOR_TESTS = ({
    'Note':      ('melodic A', 'drum A'),
    'Chord':     ('note mode', None),
    'Custom':    ('custom mode', 'melodic D'),
    'Sequencer': (None, None),
    'Projects':  ('drum B', 'melodic B'),
    'Bogus':     ('drum C', None),
    'note':      ('drum A', None),               # duplicate: drum A is already used
}, {'melodic A': 3, 'drum A': 1, 'drum B': 2, 'melodic B': 4, 'melodic D': 7})
cs, song, c = H.make()
T = song.tracks
mode = lambda: cs._main_modes.selected_mode

tap(cs, 'cc', NOTE)
check('Note -> melodic A (on its start track 3)', mode() == 'custom' and cs._melodic_sequencers['custom']._track is T[2], (mode(), cs._melodic_sequencers['custom']._track))
shift_tap(cs, NOTE)
check('Shift + Note -> drum A', mode() == 'note')
tap(cs, 'cc', CHORD)
check('Chord -> Note mode', mode() == 'note_mode')
tap(cs, 'cc', CHORD)
check('...pressing its button again opens Note mode\'s settings', mode() == 'note_mode' and cs._note_mode._settings)
tap(cs, 'cc', CUSTOM)
check('Custom -> Custom mode', mode() == 'custom_controls')
shift_tap(cs, CUSTOM)
check('Shift + Custom -> a new sequencer, melodic D, on its start track 7', mode() == 'melodic_d' and cs._melodic_sequencers['melodic_d']._track is T[6],
      (mode(), cs._melodic_sequencers.get('melodic_d') and cs._melodic_sequencers['melodic_d']._track))
before = mode()
tap(cs, 'cc', SEQUENCER); shift_tap(cs, SEQUENCER)
check('Sequencer (None, None) does nothing', mode() == before)
tap(cs, 'cc', PROJECTS)
check('Projects -> drum B (on track 2)', mode() == 'chord' and cs._drum_sequencers['chord']._track is T[1])
shift_tap(cs, PROJECTS)
check('Shift + Projects -> melodic B', mode() == 'sequencer')
check('melodic C is gone (not on any button)', 'projects' not in cs._melodic_sequencers and sorted(cs._melodic_sequencers) == ['custom', 'melodic_d', 'sequencer'])
check('mistakes are skipped and explained in the log', any('Bogus' in r for r in Collect.records) and any('already on another button' in r for r in Collect.records),
      Collect.records)
tap(cs, 'cc', 4)
check('grid faders still leave a remapped sequencer', mode() == 'session' and cs._mixer_modes.selected_mode == 'volume')
shift_tap(cs, CUSTOM)
check('...and a remapped sequencer drops the faders', mode() == 'melodic_d' and cs._mixer_modes.selected_mode == 'track_select')
tap(cs, 'cc', 93)
cs.disconnect()

package.CONFIG_FOR_TESTS = ('not a dict', None)
Collect.records[:] = []
cs, song, c = H.make()
tap(cs, 'cc', NOTE)
check('a broken config: nothing assigned, the script still runs (Session works)', mode() == 'session' and cs._main_modes is not None)
cs.disconnect()

# The one-line-per-button format (BUTTONS), as Config.py ships
package.CONFIG_FOR_TESTS = ({
    'Note': 'custom mode', 'Shift + Note': 'drum A',
    'Chord': None, 'shift+chord': 'note mode',
    'Custom': 'melodic A', 'Shift + Custom': None,
    'Shift + Bogus': 'drum B',
}, {'melodic A': 3, 'drum A': 1})
Collect.records[:] = []
cs, song, c = H.make()
tap(cs, 'cc', NOTE); m1 = mode(); shift_tap(cs, NOTE); m2 = mode(); shift_tap(cs, CHORD); m3 = mode(); tap(cs, 'cc', CUSTOM); m4 = mode()
check('one line per button: Note = Custom mode, Shift + Note = drum A, Shift + Chord = Note mode, Custom = melodic A',
      (m1, m2, m3, m4) == ('custom_controls', 'note', 'note_mode', 'custom'), (m1, m2, m3, m4))
check('...a wrong button name is skipped and logged', any('Bogus' in r for r in Collect.records), Collect.records)
tap(cs, 'cc', 93)
cs.disconnect()

del package.CONFIG_FOR_TESTS
cs, song, c = H.make()
tap(cs, 'cc', NOTE); m1 = mode(); shift_tap(cs, NOTE); m2 = mode(); tap(cs, 'cc', PROJECTS); m3 = mode()
check('the shipped Config.py: Note = drum A, Shift + Note = Note mode, Projects = melodic C', (m1, m2, m3) == ('note', 'note_mode', 'projects'), (m1, m2, m3))
tap(cs, 'cc', 93)

# Numbers in Config.py: VELOCITY_ACCENT_PERCENT (drum velocity accents)
import Paunchpad.Config as Config
check('Config.py: VELOCITY_ACCENT_PERCENT = 25, used by the drum and melodic sequencers', Config.VELOCITY_ACCENT_PERCENT == 25
      and all(abs(d.accent_max - 0.25) < 1e-9 for d in cs._melodic_sequencers.values())
      and all(abs(d.accent_max - 0.25) < 1e-9 for d in cs._drum_sequencers.values()))
# Each load reads Config.py again (Live keeps the package, and with it the old
# Config, between reloads): a change in memory only is gone after a reload.
import Paunchpad.Paunchpad as PP
Config.VELOCITY_ACCENT_PERCENT = 5
check('Config.py is read again on each load (not the copy kept since Live started)',
      PP._config().VELOCITY_ACCENT_PERCENT == 25 and PP._config() is not Config)
import sys as _sys
Config = _sys.modules['Paunchpad.Config']
_sys.modules['Paunchpad'].CONFIG_MODULE_FOR_TESTS = Config   # the checks below change the settings in memory
Config.VELOCITY_ACCENT_PERCENT = 5
cs.disconnect(); cs, song, c = H.make()
check('...set to 5: notes move 5% at most', all(abs(d.accent_max - 0.05) < 1e-9 for d in cs._drum_sequencers.values()))
Config.VELOCITY_ACCENT_PERCENT = 500
warnings_before = len(Collect.records)
cs.disconnect(); cs, song, c = H.make()
check('...out of range (500): explained in Log.txt, 25 used', all(abs(d.accent_max - 0.25) < 1e-9 for d in cs._drum_sequencers.values())
      and any('VELOCITY_ACCENT_PERCENT' in r for r in Collect.records[warnings_before:]), Collect.records[warnings_before:][:1])
Config.VELOCITY_ACCENT_PERCENT = 25
cs.disconnect()
_sys.modules['Paunchpad'].CONFIG_MODULE_FOR_TESTS = None

print('\npassed %d/%d' % (sum(results), len(results)))
print('log warnings/errors:', len(Collect.records))
