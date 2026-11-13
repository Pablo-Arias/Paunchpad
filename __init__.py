from __future__ import absolute_import, print_function, unicode_literals
import sys

# Live keeps imported modules cached, so re-selecting the control surface alone
# would re-run old code. Drop all of this package's modules on every load, so
# switching Control Surface to None and back to Paunchpad imports every file
# fresh, including newly added ones. (This file itself is only re-read when
# Live restarts, which is why it keeps no list of modules.)


def _unload_modules():
    prefix = __name__ + '.'
    package = sys.modules.get(__name__)
    for name in [name for name in sys.modules if name.startswith(prefix)]:
        del sys.modules[name]
        # ...and the package's attribute for it: `from . import X` returns that
        # one, the copy from the first load, without importing the file again.
        attribute = name[len(prefix):]
        if package is not None and '.' not in attribute and hasattr(package, attribute):
            delattr(package, attribute)


def create_instance(c_instance):
    _unload_modules()
    from .Paunchpad import Paunchpad
    return Paunchpad(c_instance=c_instance)
