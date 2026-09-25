from __future__ import absolute_import, print_function, unicode_literals
from .Paunchpad import Paunchpad

def create_instance(c_instance):
    return Paunchpad(c_instance=c_instance)
