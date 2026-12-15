# Paunchpad settings: what each top-row button opens.
#
# After editing, reload the script: in Live, Settings > Link, Tempo & MIDI,
# set Control Surface to None, then back to Paunchpad. A mistake here doesn't
# break anything: it's skipped and explained in Live's Log.txt (search for
# "Paunchpad config").
#
# BUTTONS has one line per top-row button (Left, Right, Note, Chord, Custom,
# Sequencer, Projects) and one per button pressed while holding Shift ('Shift +
# Note'...). Session always shows the clips. Left and Right are the arrows: a mode
# on them moves what the arrows did (move the session box, pages, drum pads...)
# to Shift + Left / Right, so 'Shift + Left' and 'Shift + Right' take no mode.
# Put one of these modes on each line:
#
#   'drum A', 'drum B'                     drum step sequencers
#   'melodic A' ... 'melodic E'            melodic step sequencers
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
# One button per track: each opens the sequencer of its track (see START_TRACKS).
BUTTONS = {
    # button               mode it opens
    'Left':              'drum A',        # ◀: drum sequencer A (track 1, 909)
    'Right':             'drum B',        # ▶: drum sequencer B (track 2, 808)

    'Note':              'melodic A',     # Note: melodic sequencer A (track 4)
    'Shift + Note':      'note mode',     # Shift + Note: Note mode

    'Chord':             'melodic B',     # Chord: melodic sequencer B (track 5)
    'Shift + Chord':     None,

    'Custom':            'melodic C',     # Custom: melodic sequencer C (track 6)
    'Shift + Custom':    'custom mode',   # Shift + Custom: Custom mode

    'Sequencer':         'melodic D',     # Sequencer: melodic sequencer D (track 7)
    'Shift + Sequencer': 'lfo mode',      # Shift + Sequencer: LFO mode

    'Projects':          'melodic E',     # Projects: melodic sequencer E (track 8)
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
VELOCITY_ACCENT_PERCENT = 25

# Shift + pad writes a new pattern, and how hard you hit sets how many notes
# and how loud. What it writes, for each sequencer:
#   drum sequencers:     'smart'   Shift + drum pad: a pattern for that sound, to its name's
#                                  taste (kick, snare, clap, rimshot, hi-hats, toms, congas...),
#                                  with velocities, ghost notes and chances, never on a step
#                                  another sound of its family has (the other hi-hat, snare...)
#                        None      Shift + drum pad only selects the sound (as before)
#   melodic sequencers:  'bass'    Shift + page pad: a techno bass line on the rows shown
#                        'melody'  Shift + page pad: a melody (motifs, arpeggios, stabs...)
#                        'wild'    Shift + page pad: the melody's rhythms, but any note of the
#                                  rows shown, at random (no pull back to the root)
#                        'random'  Shift + page pad: random notes (as before)
# In Session mode, Shift + a clip's pad writes a whole new clip the same way, on
# the tracks these sequencers are on (drums: a kick, a snare or clap, hi-hats and
# more). On other tracks, and with 'random' or None, it selects the clip slot.
GENERATORS = {
    'drum A': 'smart',
    'drum B': 'smart',
    'melodic A': 'bass',
    'melodic B': 'melody',
    'melodic C': 'wild',
    'melodic D': 'melody',
    'melodic E': 'melody',
}
# Tracks with no sequencer on them: Shift + a clip's pad in Session mode writes
# a bass line or a melody there too, in Live's key: 'bass' if the track's name
# says so (bass, sub, acid, 303), else 'melody'. To choose, give the track's
# number (1 = the first) or name: 'bass', 'melody', 'wild', or None (Shift + pad
# only selects the slot there). Drum Rack tracks always get drums.
TRACK_GENERATORS = {
    # 7: 'bass',
    # '8Grand': 'wild',
}

# 0 = the usual patterns (four on the floor, backbeats, the root note) ... 1 = the
# unusual ones come up as often, and notes land in stranger places.
CREATIVITY = 0.8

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

# Writes everything you play in Live's Log.txt (lines starting with "Paunchpad action",
# "press", "moving", "notes"...: see ActionLog.py), to caption videos of a live
# afterwards. False (as shipped) = only the script's own messages.
LOG_ACTIONS = False

# The track of each sequencer: 1 = the first track in your Set. A melodic
# sequencer whose track isn't a MIDI track (or isn't listed) starts on the
# selected track instead; a drum sequencer that isn't listed starts on Track 1.
START_TRACKS = {
    'drum A': 1,
    'drum B': 2,
    'melodic A': 4,
    'melodic B': 5,
    'melodic C': 6,
    'melodic D': 7,
    'melodic E': 8,
}

# False = each sequencer stays on its track above: selecting another track in
# Live doesn't move it (one button, one track). True = selecting a track while a
# sequencer is shown moves the sequencer there (remembered in the Live Set).
SEQUENCERS_FOLLOW_SELECTION = False
