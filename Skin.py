from __future__ import absolute_import, print_function, unicode_literals
from ableton.v2.control_surface import Skin, merge_skins
from Launchpad_Pro_MK3.skin import skin as launchpad_pro_skin
from novation.colors import Rgb


class Colors(object):

    class Mode(object):

        class Session(object):
            On = Rgb.WHITE
            Off = Rgb.WHITE_HALF

        # Sequencer mode buttons (top row): Note, Chord = drums; Custom, Sequencer,
        # Projects = melodic.
        class Note(object):
            On = Rgb.WHITE
            Off = Rgb.WHITE_HALF

        class Chord(object):
            On = Rgb.WHITE
            Off = Rgb.WHITE_HALF

        class Custom(object):
            On = Rgb.WHITE
            Off = Rgb.WHITE_HALF

        class Sequencer(object):
            On = Rgb.WHITE
            Off = Rgb.WHITE_HALF

        class Projects(object):
            On = Rgb.WHITE
            Off = Rgb.WHITE_HALF

        # Note mode (Shift + Note): shares the Note button's LED, purple when active.
        class NoteMode(object):
            On = Rgb.PURPLE
            Off = Rgb.WHITE_HALF

        # Custom mode (Shift + Custom): shares the Custom button's LED, blue when active.
        class CustomControls(object):
            On = Rgb.BLUE
            Off = Rgb.WHITE_HALF

        # Only shown while in session mode, so "Off" still marks Session as active.
        class Overview(object):
            On = Rgb.GREEN
            Off = Rgb.WHITE


# Stock Launchpad Pro MK3 colours (clip, mixer, transport, mode buttons...)
# plus the few extras Paunchpad needs.
skin = merge_skins(launchpad_pro_skin, Skin(Colors))
