# Makes Live's bundled framework importable outside Live (Python 3.11 needed:
# Live ships its MIDI Remote Scripts as 3.11 .pyc files).
import glob, os, sys

APP = os.environ.get('LIVE_APP', '/Applications/Ableton Live 12 Suite.app')
RESOURCES = os.path.join(APP, 'Contents', 'App-Resources')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, 'stubs'), os.path.join(RESOURCES, 'MIDI Remote Scripts')] + \
    glob.glob(os.path.join(RESOURCES, 'Python', 'site-packages', '*'))
import Live  # noqa: the stub
