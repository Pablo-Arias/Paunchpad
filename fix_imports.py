import os
import glob

dest_dir = '/Users/arias/Music/Ableton/User Library/Remote Scripts/Paunchpad/lp95_sequencer'

replacements = {
    'from ableton.v2.control_surface.ButtonElement': 'from ableton.v2.control_surface.elements',
    'from ableton.v2.control_surface.ButtonMatrixElement': 'from ableton.v2.control_surface.elements',
    'from ableton.v2.control_surface.ControlSurfaceComponent import ControlSurfaceComponent': 'from ableton.v2.control_surface import Component as ControlSurfaceComponent',
    'from ableton.v2.control_surface.CompoundComponent import CompoundComponent': 'from ableton.v2.control_surface import Component as CompoundComponent',
    'from ableton.v2.control_surface.MixerComponent import MixerComponent': 'from ableton.v2.control_surface.components import MixerComponent',
    'from ableton.v2.control_surface.Util import find_if': 'from ableton.v2.base import find_if',
    'import ableton.v2.control_surface as _Framework': 'import ableton.v2.control_surface\nimport ableton.v2.control_surface.elements as _FrameworkElements\nimport ableton.v2.control_surface.components as _FrameworkComponents\nimport ableton.v2.base as _FrameworkBase'
}

for filepath in glob.glob(os.path.join(dest_dir, '*.py')):
    with open(filepath, 'r') as f:
        content = f.read()
        
    for old, new in replacements.items():
        content = content.replace(old, new)
        
    # Extra fix for anything doing _Framework.ButtonElement
    content = content.replace('_Framework.ButtonElement', '_FrameworkElements.ButtonElement')
    content = content.replace('_Framework.ButtonMatrixElement', '_FrameworkElements.ButtonMatrixElement')
    content = content.replace('_Framework.ControlSurfaceComponent', 'ableton.v2.control_surface.Component')
    content = content.replace('_Framework.CompoundComponent', 'ableton.v2.control_surface.Component')
    content = content.replace('_Framework.Util', '_FrameworkBase')
    content = content.replace('_Framework.MixerComponent', '_FrameworkComponents.MixerComponent')
    
    with open(filepath, 'w') as f:
        f.write(content)
        
print("Imports fixed!")
