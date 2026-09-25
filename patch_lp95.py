import os
import shutil

src_dir = '/tmp/Launchpad95'
dest_dir = '/Users/arias/Music/Ableton/User Library/Remote Scripts/Paunchpad/lp95_sequencer'

files_to_copy = [
    'StepSequencerComponent.py',
    'StepSequencerComponent2.py',
    'NoteEditorComponent.py',
    'LoopSelectorComponent.py',
    'NoteSelectorComponent.py',
    'TrackControllerComponent.py',
    'ScaleComponent.py',
    'Settings.py',
    '__init__.py',
    'consts.py'
]

for filename in files_to_copy:
    src_path = os.path.join(src_dir, filename)
    dest_path = os.path.join(dest_dir, filename)
    
    if not os.path.exists(src_path):
        if filename == '__init__.py':
            with open(dest_path, 'w') as f:
                f.write('')
            continue
        print(f"Skipping {filename}")
        continue
        
    with open(src_path, 'r') as f:
        content = f.read()
        
    # Replace _Framework imports with ableton.v2.control_surface
    content = content.replace('from _Framework', 'from ableton.v2.control_surface')
    content = content.replace('import _Framework', 'import ableton.v2.control_surface as _Framework')
    
    with open(dest_path, 'w') as f:
        f.write(content)
        
print("Patched and copied Launchpad95 files!")
