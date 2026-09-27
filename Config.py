# Paunchpad settings: what each top-row button opens.
#
# After editing, reload the script: in Live, Settings > Link, Tempo & MIDI,
# set Control Surface to None, then back to Paunchpad. A mistake here doesn't
# break anything: it's skipped and explained in Live's Log.txt (search for
# "Paunchpad config").
#
# BUTTONS has one line per top-row button (Note, Chord, Custom, Sequencer,
# Projects) and one per button pressed while holding Shift ('Shift + Note'...).
# Session always shows the clips. Put one of these modes on each line:
#
#   'drum A', 'drum B'                     drum step sequencers
#   'melodic A', 'melodic B', 'melodic C'  melodic step sequencers
#   'note mode'                            play the selected track (like the LPP's Note mode);
#                                          its button again opens its settings
#   'custom mode'                          64 slider pads linked to Live controls
#   'lfo mode'                             64 slow LFOs moving Live controls (depth, and rate
#                                          after a tap on Quantise)
#   None                                   nothing
#
# You can add more sequencers by giving them a new name: 'drum C',
# 'melodic D', 'melodic bass'... Each mode can be on one button only, and each
# sequencer keeps its own track, pattern and view.

# Each line reads  button: mode.  Change only the mode on the right (in quotes,
# or None), and keep the button names, colons and commas as they are.
BUTTONS = {
    # button               mode it opens
    'Note':              'drum A',        # Note: drum sequencer A
    'Shift + Note':      'note mode',     # Shift + Note: Note mode

    'Chord':             'drum B',        # Chord: drum sequencer B
    'Shift + Chord':     None,

    'Custom':            'melodic A',     # Custom: melodic sequencer A
    'Shift + Custom':    'custom mode',   # Shift + Custom: Custom mode

    'Sequencer':         'melodic B',     # Sequencer: melodic sequencer B
    'Shift + Sequencer': 'lfo mode',      # Shift + Sequencer: LFO mode

    'Projects':          'melodic C',     # Projects: melodic sequencer C
    'Shift + Projects':  None,
}

# How far LFO mode's LFOs swing, at full depth (half depth: half as far).
# Volumes and sends (the faders Live shows in dB): LFO_DB_SWING dB below and
# above where you set them (half depth: a fader at -20 dB goes from -27.5 to
# -12.5 dB), and never above LFO_DB_CEILING: near the ceiling, the upward half of
# the swing gets smaller (the downward half stays).
# Every other control: LFO_SWING_PERCENT % of its current value (how far it is
# above its minimum) below and above it.
LFO_DB_SWING = 15         # dB below and above
LFO_DB_CEILING = -10      # dB, the loudest an LFO makes a volume or send
LFO_SWING_PERCENT = 15    # % of the control's value, below and above

# Velocity accents (drum sequencers: Velocity + drum pad; melodic sequencers:
# Velocity + page pad): the most a note's velocity moves, up (accents) or down
# (the weakest places), in % of the usual velocity, when the pad is hit as hard
# as possible (softer hits, less).
VELOCITY_ACCENT_PERCENT = 17

# Melodic sequencers: True = they all share one key (Live's): changing the root
# or scale in one moves every melodic sequencer's playing clip. False = each has
# its own root and scale (saved on its track). Also switchable on the Launchpad:
# Pattern Settings, the pad at the right end of the black keys (green = shared).
SHARED_KEY = True

# Live's Automation Arm records every knob that moves while Live records: the
# LFOs, the mouse... True = Paunchpad keeps it off, so only its own recorder
# writes automation (the drum sequencer's sound controls and throws, Shift +
# Record). False = Live's Automation Arm works as usual.
KEEP_AUTOMATION_ARM_OFF = True

# The track each sequencer starts on: 1 = the first track in your Set.
# Selecting another track while a sequencer is shown moves it there (and it's
# remembered in the Live Set). A melodic sequencer whose start track isn't a
# MIDI track (or isn't listed) starts on the selected track instead; a drum
# sequencer that isn't listed starts on Track 1.
START_TRACKS = {
    'drum A': 1,
    'drum B': 2,
    'melodic A': 3,
    'melodic B': 4,
    'melodic C': 5,
}
