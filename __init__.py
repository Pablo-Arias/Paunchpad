from __future__ import absolute_import, print_function, unicode_literals
import importlib
import sys

# Live keeps imported modules cached, so re-selecting the control surface alone
# would re-run old code. Reload our modules (dependencies first) on every load,
# so switching Control Surface to None and back to Paunchpad picks up edits.
_MODULES = ('Skin', 'Faders', 'Elements', 'Mixer', 'ParameterControl', 'Sequencer', 'Melodic', 'Paunchpad')


def _reload_modules():
    for name in _MODULES:
        module = sys.modules.get('{}.{}'.format(__name__, name))
        if module is not None:
            importlib.reload(module)


def create_instance(c_instance):
    _reload_modules()
    from .Paunchpad import Paunchpad
    return Paunchpad(c_instance=c_instance)
