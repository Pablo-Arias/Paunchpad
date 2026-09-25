import sys
import os

# Add Ableton MIDI Remote Scripts to path
ableton_scripts = "/Applications/Ableton Live 12 Suite.app/Contents/App-Resources/MIDI Remote Scripts"
sys.path.append(ableton_scripts)
sys.path.append(os.getcwd())

import _Framework
import ableton.v2
from PushSeqLaunchpad import PushSeqLaunchpad

class MockSong:
    def __init__(self):
        self.tracks = []
        self.return_tracks = []
        self.scenes = []
        self.visible_tracks = []
        
    def add_tracks_listener(self, *a): pass
    def remove_tracks_listener(self, *a): pass
    def add_return_tracks_listener(self, *a): pass
    def remove_return_tracks_listener(self, *a): pass
    def add_scenes_listener(self, *a): pass
    def remove_scenes_listener(self, *a): pass

class MockApp:
    def __init__(self):
        self.view = MockView()
class MockView:
    def is_view_visible(self, *a): return True

class MockCS:
    def __init__(self):
        self.song = MockSong()
        self.application = MockApp()
        self._set_components = []
        
    def add_components_listener(self, *a): pass
    def remove_components_listener(self, *a): pass
    
    def get_current_smpte_song_time(self, *a): return 0

def mock_get_current_smpte_song_time(*a): return 0

try:
    print("Instantiating PushSeqLaunchpad...")
    # c_instance is a mocked interface provided by Ableton C++
    class CInstance:
        def __init__(self):
            pass
        def song(self): return MockSong()
        def application(self): return MockApp()
        def get_current_smpte_song_time(self, *a): return 0
        def add_components_listener(self, *a): pass
        def remove_components_listener(self, *a): pass
        def add_components_list_listener(self, *a): pass
        def remove_components_list_listener(self, *a): pass
        def set_session_highlight(self, *a): pass
        def add_enabled_listener(self, *a): pass
        def remove_enabled_listener(self, *a): pass
        def show_message(self, *a): pass
        def log_message(self, *a): pass
        def send_midi(self, *a): pass
        def handle_sysex(self, *a): pass
    
    pad = PushSeqLaunchpad(c_instance=CInstance())
    print("Successfully instantiated PushSeqLaunchpad!")
except Exception as e:
    import traceback
    traceback.print_exc()
