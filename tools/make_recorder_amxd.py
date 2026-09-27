"""
Builds "Paunchpad Recorder.amxd", a Max for Live audio effect that records its
track's audio to a file on disk, independently of Live's Record buttons
(Session / Arrangement Record, Automation Arm): put it on the track that takes
the master (track 13, unarmed, Monitor In, Audio To: Sends Only).

  plugin~ --> plugout~              (the sound passes through unchanged)
         \--> sfrecord~ 2           (writes it: 24-bit AIFF)
  [js paunchpad_recorder.js]        (when, which file, what's shown; see that file)
     <- live.thisdevice (bang), REC ("rec 0/1"), AUTO ("auto 0/1")
     -> sfrecord~, the status line, the elapsed-time line, the REC button's display

AUTO (on by default): Live's Play starts a new recording, Stop ends it; REC /
STOP by hand too. The script prints every step to the Max console.

The script must sit next to the device (or in ~/Documents/Max 9/Library):
this also copies it there.

Run:  python3 tools/make_recorder_amxd.py
"""
import json
import os
import shutil
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
DEVICES = os.path.join(HERE, '..', 'devices')
SCRIPT = 'paunchpad_recorder.js'
INSTALL = [os.path.expanduser('~/Music/Ableton/User Library/Presets/Audio Effects/Max Audio Effect'),
           os.path.expanduser('~/Documents/Max 9/Library')]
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


def toggle(ident, name, label, label_on, rect, presentation_rect, invisible, initial=None):
    valueof = {'parameter_enum': ['off', 'on'], 'parameter_longname': name, 'parameter_shortname': name,
               'parameter_type': 2, 'parameter_mmax': 1, 'parameter_invisible': invisible}
    if initial is not None:
        valueof.update({'parameter_initial_enable': 1, 'parameter_initial': [initial]})
    box(ident, 'live.text', None, 1, 2, ['', ''], rect, mode=1, text=label, texton=label_on, varname=name,
        parameter_enable=1, presentation=1, presentation_rect=[float(v) for v in presentation_rect],
        saved_attribute_attributes={'valueof': valueof})


# Audio: through, and into the recorder
box('in', 'newobj', 'plugin~', 2, 2, ['signal', 'signal'], (20, 20, 60, 22))
box('out', 'newobj', 'plugout~', 2, 2, ['signal', 'signal'], (20, 300, 60, 22))
box('rec', 'newobj', 'sfrecord~ 2', 2, 1, ['signal'], (200, 300, 80, 22))
line('in', 0, 'out', 0)
line('in', 1, 'out', 1)
line('in', 0, 'rec', 0)
line('in', 1, 'rec', 1)

# The script
box('script', 'newobj', 'js %s' % SCRIPT, 1, 4, ['', '', '', ''], (200, 200, 180, 22))
line('script', 0, 'rec', 0)

# Inputs: the device loaded, REC, AUTO
box('loaded', 'newobj', 'live.thisdevice', 1, 3, ['bang', 'int', 'int'], (200, 20, 90, 22))
line('loaded', 0, 'script', 0)
toggle('button', 'Record', 'REC', 'STOP', (320, 20, 110, 40), (8, 8, 110, 40), invisible=2)
box('asrec', 'newobj', 'prepend rec', 1, 1, [''], (320, 80, 80, 22))
line('button', 0, 'asrec', 0)
line('asrec', 0, 'script', 0)
toggle('auto', 'Auto', 'AUTO', 'AUTO', (460, 20, 90, 40), (126, 8, 90, 40), invisible=1, initial=1)
box('asauto', 'newobj', 'prepend auto', 1, 1, [''], (460, 80, 80, 22))
line('auto', 0, 'asauto', 0)
line('asauto', 0, 'script', 0)
line('script', 3, 'button', 0)      # "set 0/1": the button shows STOP while recording, without sending

# What's shown
box('shown', 'message', 'AUTO: records when Live plays. Or press REC.', 2, 1, [''], (200, 360, 380, 22),
    presentation=1, presentation_rect=[8.0, 56.0, 380.0, 22.0])
box('elapsed', 'message', '', 2, 1, [''], (200, 400, 380, 22),
    presentation=1, presentation_rect=[8.0, 80.0, 380.0, 22.0])
line('script', 1, 'shown', 0)
line('script', 2, 'elapsed', 0)

patcher = {'patcher': {
    'fileversion': 1,
    'appversion': {'major': 9, 'minor': 1, 'revision': 5, 'architecture': 'x64', 'modernui': 1},
    'classnamespace': 'box',
    'rect': [100.0, 100.0, 700.0, 460.0],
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
    device = os.path.join(DEVICES, 'Paunchpad Recorder.amxd')
    with open(device, 'wb') as f:
        f.write(amxd(patcher))
    print('wrote', os.path.abspath(device))
    for folder in INSTALL:
        if os.path.isdir(folder):
            if 'Max Audio Effect' in folder:
                shutil.copy(device, folder)
            shutil.copy(os.path.join(DEVICES, SCRIPT), folder)
            print('installed in', folder)
