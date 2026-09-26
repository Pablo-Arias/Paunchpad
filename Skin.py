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

        # LFO mode (Shift + Sequencer by default): shares its button's LED, amber when active.
        class LfoControls(object):
            On = Rgb.AMBER
            Off = Rgb.WHITE_HALF

        # Custom mode (Shift + Custom): shares the Custom button's LED, blue when active.
        class CustomControls(object):
            On = Rgb.BLUE
            Off = Rgb.WHITE_HALF

        # Only shown while in session mode, so "Off" still marks Session as active.
        class Overview(object):
            On = Rgb.GREEN
            Off = Rgb.WHITE

    # LFO mode: the shape buttons (bottom row), bright for the selected shape.
    class Lfo(object):
        RateViewOn = Rgb.RED            # Quantise: rate view
        RateViewOff = Rgb.WHITE_HALF    # Quantise: depth view (lit: it switches views)
        SineOn = Rgb.LIGHT_BLUE
        SineOff = Rgb.LIGHT_BLUE_HALF
        TriangleOn = Rgb.BLUE
        TriangleOff = Rgb.BLUE_HALF
        RampUpOn = Rgb.GREEN
        RampUpOff = Rgb.GREEN_HALF
        RampDownOn = Rgb.MINT
        RampDownOff = Rgb.MINT_HALF
        SquareOn = Rgb.YELLOW
        SquareOff = Rgb.YELLOW_HALF
        SampleHoldOn = Rgb.ORANGE
        SampleHoldOff = Rgb.ORANGE_HALF
        DriftOn = Rgb.PURPLE
        DriftOff = Rgb.PURPLE_HALF
        RandomOn = Rgb.RED
        RandomOff = Rgb.RED_HALF


def camel_case(mode_name):
    """The skin name the mode buttons use for a mode: 'melodic_d' -> 'MelodicD'."""
    return ''.join(part.capitalize() for part in mode_name.split('_'))


def make_skin(mode_names=()):
    """Stock Launchpad Pro MK3 colours (clip, mixer, transport, mode buttons...)
    plus Paunchpad's, with a white / dim white button colour for each extra mode
    (sequencers added in Config.py)."""
    modes = dict((k, v) for k, v in vars(Colors.Mode).items() if not k.startswith('_'))
    for name in mode_names:
        key = camel_case(name)
        if key not in modes:
            modes[key] = type(str(key), (object,), {'On': Rgb.WHITE, 'Off': Rgb.WHITE_HALF})
    colors = type(str('Colors'), (object,), {'Mode': type(str('Mode'), (object,), modes), 'Lfo': Colors.Lfo})
    return merge_skins(launchpad_pro_skin, Skin(colors))


skin = make_skin()
