# Paunchpad settings: what each top-row button opens.
#
# After editing, reload the script: in Live, Settings > Link, Tempo & MIDI,
# set Control Surface to None, then back to Paunchpad. A mistake here doesn't
# break anything: it's skipped and explained in Live's Log.txt (search for
# "Paunchpad config").
#
# TOP_ROW lists the top-row buttons (Session always shows the clips), each with
# two modes: what it opens when you press it, and when you press it while
# holding Shift. The modes are:
#
#   'drum A', 'drum B'                     drum step sequencers
#   'melodic A', 'melodic B', 'melodic C'  melodic step sequencers
#   'note mode'                            play the selected track (like the LPP's Note mode)
#   'custom mode'                          64 slider pads linked to Live controls
#   None                                   nothing
#
# You can add more sequencers by giving them a new name: 'drum C',
# 'melodic D', 'melodic bass'... Each mode can be on one button only, and each
# sequencer keeps its own track, pattern and view.

TOP_ROW = {
    # button        press          Shift + press
    'Note':      ('drum A',     'note mode'),
    'Chord':     ('drum B',     None),
    'Custom':    ('melodic A',  'custom mode'),
    'Sequencer': ('melodic B',  None),
    'Projects':  ('melodic C',  None),
}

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
