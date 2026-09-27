"""
Builds "Paunchpad Recorder.amxd", a Max for Live audio effect that records its
track's audio to a file on disk, independently of Live's Record buttons
(Session / Arrangement Record, Automation Arm, the transport): put it on the
track that takes the master (track 13) and press its Record button at the
start of the set, and again at the end.

  plugin~ --> plugout~              (the sound passes through unchanged)
         \--> sfrecord~ 2           (writes it: 24-bit AIFF)
  Record (live.text toggle) on  -> open "<folder>/Paunchpad set YYYY-MM-DD HHhMMmSSs.aif", then 1
                            off -> 0 (stops, closes the file)

The Record button isn't saved with the Set (so reopening a Set never starts a
recording) and can't be automated.

AUTO (on by default, saved with the Set): Live's transport starting (Play)
starts a new recording, the transport stopping stops it. Watched through the
Live API: live.path live_set -> live.observer @property is_playing. Only
changes count (not the value sent when the device loads), and only when the
recording isn't already in that state: Play while recording by hand keeps
the same file.

Run:  python3 tools/make_recorder_amxd.py [output.amxd]
"""
import json
import os
import struct
import sys

FOLDER = os.path.expanduser('~/Music/Paunchpad Recordings')
# Max's own path format ('Macintosh HD:/Users/...'), as in its logs: a Unix path
# ('/Users/...') may not open.
MAX_FOLDER = 'Macintosh HD:' + FOLDER
AUDIO_EFFECT = 0x61616161          # 'aaaa' (a MIDI effect is 'mmmm')

boxes, lines = [], []


def box(ident, maxclass, object_text=None, inlets=1, outlets=1, outlettype=None, rect=(0, 0, 100, 22), **extra):
    b = {'id': ident, 'maxclass': maxclass, 'numinlets': inlets, 'numoutlets': outlets,
         'outlettype': outlettype if outlettype is not None else [''] * outlets,
         'patching_rect': [float(v) for v in rect]}
    if object_text is not None:
        b['text'] = object_text
    b.update(extra)
    boxes.append({'box': b})


def line(source, outlet, destination, inlet):
    lines.append({'patchline': {'source': [source, outlet], 'destination': [destination, inlet]}})


# Audio: through, and into the recorder
box('in', 'newobj', 'plugin~', 2, 2, ['signal', 'signal'], (20, 20, 60, 22))
box('out', 'newobj', 'plugout~', 2, 2, ['signal', 'signal'], (20, 400, 60, 22))
box('rec', 'newobj', 'sfrecord~ 2', 2, 1, ['signal'], (220, 400, 80, 22))
line('in', 0, 'out', 0)
line('in', 1, 'out', 1)
line('in', 0, 'rec', 0)
line('in', 1, 'rec', 1)

# 24-bit files, set when the device loads
box('loaded', 'newobj', 'live.thisdevice', 1, 3, ['bang', 'int', 'int'], (420, 20, 90, 22))
box('bits', 'message', 'samptype int24', 2, 1, [''], (420, 60, 100, 22))
line('loaded', 0, 'bits', 0)
line('bits', 0, 'rec', 0)

# The Record button: a toggle (not saved with the Set, not automatable)
box('button', 'live.text', None, 1, 2, ['', ''], (220, 20, 110, 40),
    mode=1, text='REC', texton='STOP', varname='Record',
    parameter_enable=1, presentation=1, presentation_rect=[8.0, 8.0, 110.0, 40.0],
    saved_attribute_attributes={'valueof': {
        'parameter_enum': ['off', 'on'], 'parameter_longname': 'Record', 'parameter_shortname': 'Record',
        'parameter_type': 2, 'parameter_mmax': 1, 'parameter_invisible': 2}})
box('onoff', 'newobj', 'sel 1 0', 1, 3, ['bang', 'bang', ''], (220, 80, 60, 22))
line('button', 0, 'onoff', 0)

# On: build the file name, open it, start (the trigger fires right to left)
box('steps', 'newobj', 't b b b', 1, 3, ['bang', 'bang', 'bang'], (220, 120, 60, 22))
line('onoff', 0, 'steps', 0)
box('askdate', 'message', 'date', 2, 1, [''], (420, 160, 40, 22))
box('asktime', 'message', 'time', 2, 1, [''], (470, 160, 40, 22))
box('clock', 'newobj', 'date', 1, 3, ['', '', ''], (420, 200, 60, 22))
line('steps', 2, 'askdate', 0)
line('steps', 2, 'asktime', 0)
line('askdate', 0, 'clock', 0)
line('asktime', 0, 'clock', 0)
box('mdy', 'newobj', 'unpack i i i', 1, 3, ['int', 'int', 'int'], (420, 240, 80, 22))
box('hms', 'newobj', 'unpack i i i', 1, 3, ['int', 'int', 'int'], (520, 240, 80, 22))
line('clock', 0, 'mdy', 0)          # date: month day year
line('clock', 1, 'hms', 0)          # time: hour minute second
box('name', 'newobj', 'sprintf symout %s/Paunchpad set %04d-%02d-%02d %02dh%02dm%02ds.aif', 7, 1, [''],
    (220, 300, 420, 22))
line('mdy', 2, 'name', 1)           # year
line('mdy', 0, 'name', 2)           # month
line('mdy', 1, 'name', 3)           # day
line('hms', 0, 'name', 4)
line('hms', 1, 'name', 5)
line('hms', 2, 'name', 6)
# 'symbol ...': a bare "Macintosh HD:/..." would be sent as a message named after the
# path, which sprintf doesn't understand (no file name, no recording).
box('folder', 'message', 'symbol "%s"' % MAX_FOLDER, 2, 1, [''], (300, 160, 340, 22))
line('steps', 1, 'folder', 0)
line('folder', 0, 'name', 0)        # last: the name is complete, sprintf outputs it
box('open', 'newobj', 'prepend open', 1, 1, [''], (220, 340, 90, 22))
line('name', 0, 'open', 0)
line('open', 0, 'rec', 0)
box('start', 'message', '1', 2, 1, [''], (180, 360, 30, 22))
line('steps', 0, 'start', 0)
line('start', 0, 'rec', 0)

# Each step in Max's console (Window > Max Console), to see what happens
box('log', 'newobj', 'print Paunchpad Recorder', 1, 0, [], (20, 660, 160, 22))
box('logopen', 'newobj', 'prepend opening', 1, 1, [''], (20, 630, 100, 22))
box('logstart', 'message', 'recording', 2, 1, [''], (130, 630, 70, 22))
box('logstop', 'message', 'stopped', 2, 1, [''], (210, 630, 60, 22))
line('name', 0, 'logopen', 0)
line('logopen', 0, 'log', 0)
line('start', 0, 'logstart', 0)
line('logstart', 0, 'log', 0)
line('logstop', 0, 'log', 0)

# Off: stop and close the file
box('stop', 'message', '0', 2, 1, [''], (140, 360, 30, 22))
line('onoff', 1, 'stop', 0)
line('stop', 0, 'rec', 0)
line('stop', 0, 'logstop', 0)

# AUTO: the transport starts / stops the recording
box('auto', 'live.text', None, 1, 2, ['', ''], (620, 20, 90, 40),
    mode=1, text='AUTO', texton='AUTO', varname='Auto',
    parameter_enable=1, presentation=1, presentation_rect=[126.0, 8.0, 90.0, 40.0],
    saved_attribute_attributes={'valueof': {
        'parameter_enum': ['off', 'on'], 'parameter_longname': 'Auto', 'parameter_shortname': 'Auto',
        'parameter_type': 2, 'parameter_mmax': 1, 'parameter_invisible': 1,
        'parameter_initial_enable': 1, 'parameter_initial': [1]}})
box('askset', 'message', 'path live_set', 2, 1, [''], (620, 80, 90, 22))
box('setpath', 'newobj', 'live.path', 1, 3, ['', '', ''], (620, 110, 70, 22))
box('playing', 'newobj', 'live.observer @property is_playing', 2, 2, ['', ''], (620, 140, 200, 22))
line('loaded', 0, 'askset', 0)
line('askset', 0, 'setpath', 0)
line('setpath', 0, 'playing', 1)
box('changes', 'newobj', 'change', 1, 3, ['', 'int', 'int'], (620, 170, 50, 22))
line('playing', 0, 'changes', 0)
box('autogate', 'newobj', 'gate', 2, 1, [''], (620, 200, 40, 22))
line('auto', 0, 'autogate', 0)          # AUTO off: nothing passes
line('changes', 0, 'autogate', 1)
# Only if the recording isn't already in that state (Play while recording by hand: same file)
box('split', 'newobj', 't i i', 1, 2, ['int', 'int'], (620, 230, 40, 22))
box('differs', 'newobj', '!=', 2, 1, ['int'], (670, 260, 30, 22))
box('passgate', 'newobj', 'gate', 2, 1, [''], (620, 290, 40, 22))
line('autogate', 0, 'split', 0)
line('split', 1, 'differs', 0)
line('button', 0, 'differs', 1)         # the recording's state
line('differs', 0, 'passgate', 0)
line('split', 0, 'passgate', 1)
line('passgate', 0, 'button', 0)        # as if REC / STOP were pressed

# How long it's been recording: a clock started and stopped with the recording
box('clock2', 'newobj', 'clocker 1000', 2, 1, ['float'], (20, 460, 80, 22))
line('start', 0, 'clock2', 0)
line('stop', 0, 'clock2', 0)
box('seconds', 'newobj', '/ 1000', 2, 1, ['int'], (20, 490, 50, 22))
line('clock2', 0, 'seconds', 0)
box('hms2', 'newobj', 't i i i', 1, 3, ['int', 'int', 'int'], (20, 520, 60, 22))
line('seconds', 0, 'hms2', 0)
box('secs', 'newobj', '% 60', 2, 1, ['int'], (140, 550, 40, 22))
box('mins', 'newobj', 'expr ($i1 / 60) % 60', 1, 1, [''], (80, 550, 120, 22))
box('hours', 'newobj', '/ 3600', 2, 1, ['int'], (20, 550, 50, 22))
line('hms2', 2, 'secs', 0)
line('hms2', 1, 'mins', 0)
line('hms2', 0, 'hours', 0)
box('elapsedtext', 'newobj', 'sprintf set Recording for %02d:%02d:%02d', 3, 1, [''], (20, 590, 240, 22))
line('secs', 0, 'elapsedtext', 2)
line('mins', 0, 'elapsedtext', 1)
line('hours', 0, 'elapsedtext', 0)      # last: outputs the line
box('elapsed', 'message', '', 2, 1, [''], (20, 620, 380, 22),
    presentation=1, presentation_rect=[8.0, 80.0, 380.0, 22.0])
line('elapsedtext', 0, 'elapsed', 0)

# Shows the file being written
box('shown', 'message', 'Press Play (AUTO) or REC to record this track to ~/Music/Paunchpad Recordings', 2, 1, [''],
    (320, 440, 380, 22), presentation=1, presentation_rect=[8.0, 56.0, 380.0, 22.0])
box('setshown', 'newobj', 'prepend set Recording:', 1, 1, [''], (320, 400, 140, 22))
box('stopped', 'message', 'set Stopped. Press REC to record a new file', 2, 1, [''], (480, 400, 240, 22))
line('name', 0, 'setshown', 0)
line('setshown', 0, 'shown', 0)
line('onoff', 1, 'stopped', 0)
line('stopped', 0, 'shown', 0)

patcher = {'patcher': {
    'fileversion': 1,
    'appversion': {'major': 9, 'minor': 1, 'revision': 5, 'architecture': 'x64', 'modernui': 1},
    'classnamespace': 'box',
    'rect': [100.0, 100.0, 800.0, 500.0],
    'openrect': [0.0, 0.0, 400.0, 169.0],
    'openrectmode': 0,
    'openinpresentation': 1,
    'default_fontsize': 10.0,
    'default_fontname': 'Arial Bold',
    'gridsize': [8.0, 8.0],
    'boxanimatetime': 500,
    'latency': 0,
    'is_mpe': 0,
    'external_mpe_tuning_enabled': 0,
    'minimum_live_version': '',
    'minimum_max_version': '',
    'platform_compatibility': 0,
    'project': {
        'version': 1, 'viewrect': [0.0, 0.0, 300.0, 500.0], 'autoorganize': 1, 'hideprojectwindow': 1,
        'showdependencies': 1, 'autolocalize': 0, 'contents': {'patchers': {}}, 'layout': {}, 'searchpath': {},
        'detailsvisible': 0, 'amxdtype': AUDIO_EFFECT, 'readonly': 0, 'devpathtype': 0, 'devpath': '.',
        'sortmode': 0, 'viewmode': 0, 'includepackages': 0},
    'autosave': 0,
    'boxes': boxes,
    'lines': lines,
}}


def amxd(patch):
    body = json.dumps(patch, indent=4).encode('utf-8') + b'\x00'
    return (b'ampf' + struct.pack('<I', 4) + b'aaaa' + b'meta' + struct.pack('<I', 4) + struct.pack('<I', 1)
            + b'ptch' + struct.pack('<I', len(body)) + body)


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'devices',
                                                              'Paunchpad Recorder.amxd')
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, 'wb') as f:
        f.write(amxd(patcher))
    print('wrote', os.path.abspath(out))
