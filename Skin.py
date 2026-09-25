from __future__ import absolute_import, print_function, unicode_literals
from ableton.v2.control_surface import Skin
from ableton.v2.control_surface.elements import Color

class Colors:
    class DefaultButton:
        On = Color(122)
        Off = Color(0)
        Disabled = Color(0)

    class Session:
        # Clip Colors
        ClipStopped = Color(122)
        ClipStarted = Color(21) # Green
        ClipRecording = Color(5) # Bright Red
        ClipTriggeredPlay = Color(22) # Blinking Green
        ClipTriggeredRecord = Color(7) # Blinking Red
        ClipEmpty = Color(0)
        
        # Scene Colors
        Scene = Color(21) # Greenish
        SceneTriggered = Color(122)
        NoScene = Color(0)
        
        # Stop Clip
        StopClip = Color(5)
        StopClipTriggered = Color(122)
        StopClipDisabled = Color(0)
        
        RecordButton = Color(5)

    class Mixer:
        MuteOff = Color(15) # Dim Yellow
        MuteOn = Color(13)  # Bright Yellow
        SoloOff = Color(43) # Dim Blue
        SoloOn = Color(41)  # Bright Blue
        ArmOff = Color(7)   # Dim Red
        ArmOn = Color(5)    # Bright Red
        TrackSelected = Color(122)
        TrackNotSelected = Color(0)

def make_skin():
    return Skin(Colors)
