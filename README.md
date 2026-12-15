# Paunchpad

A Push-style Ableton Live 12 remote script for the **Novation Launchpad Pro MK3**.

⚠️ **Launchpad Pro MK3 only.** Paunchpad is written for the Launchpad Pro MK3's programmer mode and button layout. It won't work on other Launchpads (Pro MK2, X, Mini, the original Launchpad…) or other controllers. It needs Ableton Live 12.

🧪 **Brand new.** Paunchpad has only been tested on one setup: **macOS 26.7 (Apple silicon), Ableton Live 12.4 Suite**, with a Launchpad Pro MK3. It hasn't been tried on Windows, on Intel Macs, on other versions of Live, or on Live Standard / Intro (the optional Paunchpad Recorder device needs Max for Live). It may well work there, but expect rough edges, and please [report](#bugs-and-ideas) what you find.

Paunchpad puts the Launchpad in **programmer mode**, so the script controls every pad and LED itself, instead of using the firmware's DAW mode. On top of that it rebuilds the stock **Session mode** and adds **drum step sequencers** (laid out like the Launchpad Pro MK3's built-in sequencer), Push-style **melodic step sequencers**, **Note mode**, **Custom mode** (64 slider pads linked to Live controls) and **LFO mode** (64 slow LFOs on Live controls). `Config.py` chooses which top-row button opens what.

**User guide:** an illustrated guide to every mode, published at **https://pablo-arias.github.io/paunchpad-site/** (source: [`docs/index.html`](docs/index.html); publish changes with `./publish_site.sh`, which copies only the page to the public `paunchpad-site` repo). Start there: it shows every mode with pictures.

⬇ **[Download Paunchpad](https://github.com/Pablo-Arias/Paunchpad/releases/latest/download/Paunchpad.zip)** (see [Setup](#setup)).

☕ **Paunchpad is free.** If it's useful to you, you can [buy me a coffee](https://www.paypal.com/donate/?business=artrprod%40gmail.com&item_name=Paunchpad&no_recurring=0). Thank you!

- [Features](#features)
- [Setup](#setup)
- [Controls](#controls)
- [How it works](#how-it-works)
- [Project layout](#project-layout)
- [Testing](#testing)
- [Troubleshooting](#troubleshooting)
- [Bugs and ideas](#bugs-and-ideas)
- [Thanks and inspirations](#thanks-and-inspirations)
- [License](#license)
- [History](#history)

---

## Features

This list is updated as the project moves forward.
✅ done and tested on the device · 🧪 done, tested offline only · 🚧 in progress · 📋 planned

### Core
| Feature | Status |
|---|---|
| Switches the Launchpad to programmer mode on load, and back to standalone mode on exit | ✅ |
| Redraws all LEDs after the mode switch | ✅ |
| Uses Live's own Launchpad Pro MK3 colours (skin) | ✅ |
| Offline test harness that runs against Live's real framework code | ✅ |

### Session mode
| Feature | Status |
|---|---|
| 8×8 clip launching in Live's clip colours (playing, triggered and recording states) | ✅ |
| Scene launch buttons | ✅ |
| Arrows move the session box by one track or scene | ✅ |
| Hold Session: overview (pads jump the session box, arrows move by 8) | 🧪 |
| Pressing Session always returns to the clips, even from Volume/Pan/Sends/Device | 🧪 |
| Shift + pad writes a new pattern into the clip on the sequencers' tracks (see *Generated patterns*), elsewhere selects the clip slot · Clear + pad deletes · Duplicate + pad duplicates · Quantise + pad quantises | 🧪 |
| Shift+Duplicate + pad doubles the loop · Clear/Duplicate + scene button deletes/duplicates the scene | 🧪 |
| Track select buttons select tracks (lit in the track's colour when selected) | ✅ |
| Track select buttons open the sequencers (in Session and in the sequencers, one press selects the track and opens its sequencer; Shift + button: only select), tracks with a sequencer lit in their colour, dimmed | 🧪 |
| Record Arm / Mute / Solo / Stop Clip modes on the track select buttons (press again to return to track select) | 🧪 |
| Volume / Pan / Sends / Device faders on the grid (8 pads per column) | 🧪 |
| Faders are velocity sensitive (hard hit = fast glide, soft hit = slow glide) and have 4 micro values per pad (press the same pad again), as on the Launchpad X / Pro MK3 | 🧪 |
| Sends: scene buttons choose the send, lit in the return track's colour · Shift + scene button = that send to 0 on the 8 tracks shown | 🧪 |
| Device: 8 parameters on the grid · scene buttons pick the bank · Left/Right change device | 🧪 |
| Play / Record (session record) / Fixed Length (hold + track buttons to set the length) | 🧪 |
| Shift + Record Arm = Undo · Shift + Mute = Redo · Shift + Solo = Metronome · Shift + Sends = Tap Tempo · Shift + Record = Capture MIDI · Shift + Play = Continue · Shift + Quantise = record quantisation on/off | 🧪 |

### Drum sequencer
| Feature | Status |
|---|---|
| Two drum sequencers: **Note** (Track 1 by default) and **Chord** (Track 2) · Session leaves | 🧪 |
| Controls its track: its first 8 clip slots are the 8 patterns | ✅ |
| Track lock: selecting a MIDI track while in the drum sequencer locks it to that track (Track 1 by default); selections made elsewhere don't move it | 🧪 |
| Each sequencer follows the clip playing on its locked track (the last one stays when the track stops) | ✅ |
| Shift + drum pad = a new pattern for that sound, to its name's taste (kick, snare, hi-hat...), with velocities, ghost notes and chances, never on its family's steps (see *Generated patterns*) | 🧪 |
| 32 steps (top half) · 4×4 drum pads (bottom-left) | ✅ |
| Sound controls (bottom-right 4×4): blue −/red + pads for the selected sound's first 4 blue-hand parameters, speed depends on velocity (soft = slow, hard = fast), tap = nudge, hold = continuous | 🧪 |
| Selecting a sound moves Live's blue hand to its device; selecting a pad in Live syncs back | 🧪 |
| Selecting a sound on the Launchpad shows its device in Live (selects the sequencer's track, opens the Drum Rack chain and the device view) | 🧪 |
| Orange pads (bottom row of the lower-right): the first is the hit pad, playing the selected sound; the other three latch Note Repeat at 1/8T, 1/16, 1/32 (tap on, tap again off, lit white while on). Latched, the hit pad (and the drum pads with Record on) roll while held; off, they play single hits straight away | 🧪 |
| Throw pads (row above the orange pads): hold to send the selected sound to Drum Rack return chain 1–4 (routed to the Set's returns), release restores the send; Shift + pad latches it on (the pad flashes fast), tap it again (Shift or not) to turn it off | ✅ |
| Drum pads of sounds that send to an effect blink yellow (the selected one white / yellow) | 🧪 |
| Repeats keep the velocity of the first hit (pressure can't follow the repeat pads' translated notes) | ✅ |
| Mute sounds: tap Print to Clip = mute/unmute the selected sound; hold Print to Clip + tap drum pads = mute/unmute those (Drum Rack pad mute). Muted pads are dim red, flash bright red when pressed or played (never green), pulse red when selected, and the muted sound's steps are red | 🧪 |
| Play area plays sound on its track in record mode (the track gets Live's hidden arm while in the sequencer) | ✅ |
| Repeats and recorded hits only reach the sequencer's track: other armed tracks listening to the Launchpad are disarmed while a drum sequencer is shown, and re-armed when you leave | 🧪 |
| Record off: play-area pads are silent and only select the sound | 🧪 |
| Record on: the last pad played becomes the selected sound, so the blue/red sound controls tweak it live | 🧪 |
| Select a sound, then tap steps to place or remove it (grid shows only the selected sound) | ✅ |
| Hold a pad + tap steps, or hold a step + tap pads, to assign notes | 🧪 |
| White playhead | ✅ |
| Play-area pads light green while the pattern plays their sound (for the note's gate length) | 🧪 |
| Play launches the selected pattern (and starts Live) or stops | ✅ |
| Gate length: hold a step (0.3 s), press a later step; quick overlapping presses stay separate steps | 🧪 |
| Clear + step clears it · Duplicate + step, then another step, copies it | 🧪 |
| Up/Down change the 16-pad bank · Left/Right shift by 4 | 🧪 |
| Follows loop length and start changes made in Live | 🧪 |
| Loops longer than 32 steps: pages follow the playhead · Shift+Left/Right changes page and pins the view there (Shift+Left/Right to the playing page, or restarting playback, follows again) | 🧪 |
| Record button: record mode (pads sound and record to the nearest step with their velocity) or select mode (pads silent, select only) | 🧪 |
| Patterns view: select/launch · Shift + pattern selects without launching · Clear/Duplicate patterns | 🧪 |
| Pattern Settings view: sync rate (1/4 … 1/32T) and pattern end point | 🧪 |
| Velocity view: per sound and per step, 8-level slider (16 … 127) on the lower-right, below the sound controls, lit in the track colour | 🧪 |
| Velocity accents: hold Velocity + tap a drum pad = new velocities for that sound, accents on the off-beats; tap twice within 0.6 s = on the down-beats; the harder the hit, the deeper (at most ±25%, `Config.py`) | 🧪 |
| Mutation accents: hold Mutation + tap a drum pad = new velocity ranges for that sound, the widest on the off-beats; tap twice within 0.6 s = on the down-beats; the harder the hit, the wider (up to 100) | 🧪 |
| Mutation view: per sound and per step, 8 levels of random velocity (Live 12 velocity range: level 1 = none, level 8 = up to 100 softer) | 🧪 |
| Micro Steps view: per sound and per step, 6 positions inside the step (as on the LPP MK3) on the first 6 slider pads | 🧪 |
| Shift + Micro Steps: every sound's sends (to the Drum Rack return chains) back to 0, latches cleared | 🧪 |
| Probability view: per sound and per step, 8-level slider (12.5–100%, first row full = 50%), using Live 12 note probability | 🧪 |
| In Velocity/Probability/Mutation: tap steps to select (the selected step flashes white every 125 ms), all 16 drum pads still select sounds, sound controls stay above the slider, and the slider follows the selected step | 🧪 |
| Play-area notes sent on MIDI channel 14, so they never collide with pad notes (channel 9 is left free for the Set's own MIDI mappings) | 🧪 |

### Melodic sequencer (Push-style)
| Feature | Status |
|---|---|
| Three melodic sequencers: **Custom** (Track 3 by default), **Sequencer** (Track 4), **Projects** (Track 5) · Session leaves | 🧪 |
| Edits the clip slot of its locked track (creates a 1-bar clip on the first note). Selecting a MIDI track/slot while in the melodic sequencer locks it there; selections made elsewhere don't move it | 🧪 |
| 7 rows = 7 notes of Live's scale (chromatic with Scale mode off), root rows in the track colour (dimmed to 20%, `ROOT_ROW_BRIGHTNESS` in `Melodic.py`; for very dark track colours the root uses the track colour and notes a brighter version); a note on a root row is white (`ROOT_NOTE_COLOR`; aqua on grey or white tracks), so it stands out from the dim root cells · 8 columns = steps | 🧪 |
| Tap to add/remove a note · hold a note (0.3 s) + press a later pad in its row = longer note; quick overlapping presses stay separate notes · Clear + pad deletes | 🧪 |
| Up/Down = one octave · Shift+Up/Down = one scale note · Left/Right = page | 🧪 |
| Hold a note + Up/Down = move that note an octave (Shift: one scale note); the grid follows so it stays under the finger | 🧪 |
| Tap a loop pad = pin the view on that page (pulsing white); tap the pinned page again = follow the playhead | 🧪 |
| Hold ▲ / ▼ + loop pad = transpose that page an octave; Shift + ▲ / ▼ + loop pad = one scale note (in key); the grid doesn't move | 🧪 |
| Duplicate + loop pad, then other loop pads = copy that page onto them (any page of the clip, inside or outside the loop); Clear + loop pad = erase the page's notes | 🧪 |
| Bottom row = loop selector (one pad per 8-step page of the whole clip; pages outside the loop in the dimmed track colour): tap = show page, hold + press = loop those pages | 🧪 |
| Double-tap a loop pad = loop only that page, inside or outside the current loop | 🧪 |
| Changing the looped pages while the clip plays switches at the end of the page that's playing (not after the whole old loop) | 🧪 |
| Shift + loop pad = a new page: a techno bass line or melody (`GENERATORS` in `Config.py`, see *Generated patterns*), or random notes from the rows shown ('random'); hit harder for more notes | 🧪 |
| Right column as in the drum sequencer (LPP MK3): 1 Patterns (the selected track's first 8 slots: select/launch, Shift = select only, Clear/Duplicate), 2 Steps, 3 Pattern Settings (32 steps = loop end, rate row 1/4 … 1/32T keeping the step count), 4 Velocity, 5 Probability, 6 Mutation, 7 Micro Steps (6 positions per step; Clear + Micro Steps = back on the grid) | 🧪 |
| Velocity / Probability / Mutation views: one 7-level slider per step (a chord's notes together), the page row at the bottom as in the Steps view · hold Velocity + page pad = velocity accents ±25% (twice: down-beats) · hold Probability + page pad = new chances, higher the harder the hit (twice: down-beats kept at 100%) · hold Mutation + page pad = velocity ranges on the off-beats (twice: down-beats) · none of these change the view · Clear + the view button = reset the page · notes that may not play pulse in the Steps view | 🧪 |
| Green playhead column (white over notes), view follows the playhead · Play launches/stops the clip | 🧪 |
| Pattern Settings: choose the root note (piano keyboard, rows 6–7) and the scale (row 8: 35 scales, modes first, 8 at a time: Left / Right turn the page, Shift = the next 8; tap the selected scale again = chromatic). Sets Live's key/scale and shows it in Live's status bar | 🧪 |
| Changing the key or scale there moves the notes to the new key (root: each key has one place around the key of the first change, saved in the Set, so going back to a key puts the notes back where they were, whatever the keys in between; scale: by scale step): with the shared key, the clip playing on **every MIDI track without a Drum Rack** (the melodic sequencers' tracks and the others, such as melodies generated in Session mode), plus the clip each melodic sequencer shows when its track plays nothing (Live stopped); drums never move. With its own key, only that sequencer's clip. The status bar shows the new key and what moved in one message | 🧪 |
| One key for all melodic sequencers (Live's, default) or each its own root and scale: `SHARED_KEY` in `Config.py`, switchable in Pattern Settings (the pad at the end of the black keys: green = shared), saved in the Set | 🧪 |
| Up/Down/Shift+Up/Down show the note range in Live's status bar | 🧪 |

### Note mode (Shift + Note)
| Feature | Status |
|---|---|
| The grid plays the selected track (hidden arm while shown), as the LPP MK3's Note mode | 🧪 |
| Chromatic (default) or Scale layout · overlap 2–7 or Sequential (default 5) · root purple, scale notes blue, pressed green | 🧪 |
| Drum layout on Drum Rack tracks: four 4×4 blocks, filled pads yellow, selected blue (selects the pad in Live) | 🧪 |
| ▲▼ octave, ◄► semitone (Scale layout: a scale step; Drum layout: 16 / 4 pads) | 🧪 |
| Shift + Note again: settings (Chromatic/Scale, root keyboard, 16 scales = Live's key and scale, overlap) | 🧪 |

### Custom mode (Shift + Custom)
| Feature | Status |
|---|---|
| Page 1 = 64 slider pads (the LPP MK3 has 8 custom pages; choosing other pages isn't assigned yet) | 🧪 |
| Hold a pad to raise its value, faster the harder you hit (same feel as the drum sequencer's sound controls); brightness shows the value | 🧪 |
| Scene buttons act on rows and the buttons below the pads on columns: hold = raise slowly, tap on a line that's all at max = back to 0 · Shift + hold = lower slowly, Shift + tap = 0 · Shift + scene: tap = row to 0, hold = lower slowly · Up/Down held = raise/lower the last row or column selected (its button lit brighter) · Shift + Up/Down = all 64 to max/0 | 🧪 |
| Volume, Pan, Sends, Device, Record Arm, Mute, Solo, Stop Clip (bottom row) work straight from Custom mode (they switch to Session) | 🧪 |
| Shift or Clear + pad = 0 · Duplicate + pad, then pads = copy the value | 🧪 |
| Quantise + pad = link the pad to the control clicked last in Live (two-way; pads without a link keep their own 0–127 value). Linked pads light in the colour of the track the control is on | 🧪 |
| Values and links saved in the Live Set (links follow moved tracks) | 🧪 |

### LFO mode (Shift + Sequencer)
| Feature | Status |
|---|---|
| 64 pads = 64 slow LFOs, each linked to a Live control (Quantise + pad, as in Custom mode); they swing around where the control is set, and keep running in every mode | ✅ |
| Depth view (default) and rate view (tap Quantise): the same gestures as Custom mode's sliders (pads, rows, columns, ▲▼, Shift / Clear, Duplicate) set depth or rate · rates 25 s to 4 s a cycle · Shift + pad = LFO off | 🧪 |
| Bottom row = shape: sine, triangle, ramp up, ramp down, square, sample & hold, drift, random (a shape per LFO) | 🧪 |
| Pads in Custom mode's colours, their light following their LFO's wave | 🧪 |
| Swing: volumes and sends ±15 dB with a −10 dB ceiling, other controls ±15 % of their value (all in `Config.py`) | 🧪 |
| LFO pads without their own link use the same pad's Custom mode control (link once, play both); the Custom pad moves the LFO's centre | 🧪 |
| Depths, rates, shapes and links saved in the Live Set | 🧪 |

### Planned
| Feature | Status |
|---|---|
| Custom mode: more pages (dozens of custom modes). Today there's one page, the 64 slider pads; each page already keeps its own values and links | 📋 |
| Choose the sequencer's target track (for example with the track select buttons) | 📋 |
| Open a sequencer with the button below its track's column (one press, from Session, Device mode or a sequencer; Shift + button = only select; not while Record Arm / Mute / Solo / Stop Clip, Volume, Pan or Sends is on, nor in Note / Custom / LFO mode) | 🧪 |
| Chain patterns | 📋 |
| Scenes (launch several patterns at once) | 📋 |
| Pattern start point (Shift in Pattern Settings) | 📋 |
| Playback direction (row 2 of Pattern Settings) | 📋 |
| Melodic sequencer: note velocity/length editing, duplicate page, playable keyboard layout | 📋 |
| Tempo and swing (Shift + Device / Stop Clip on the LPP) | 📋 |
| Show the current page when Shift is held | 📋 |
| Sound controls rows 3–4: parameters 5–8 (or other functions) | 📋 |
| Pad pressure (aftertouch) to change the ramp speed while holding | 📋 |
| Show each controlled parameter's value on the control pads | 📋 |

---

## Setup

### Live set layout

The top-row buttons open five independent sequencers, each on its own track:

| Button | Sequencer | Default track |
|---|---|---|
| **Note** | Drum sequencer A | Track 1 |
| **Chord** | Drum sequencer B | Track 2 |
| **Custom** | Melodic sequencer A | Track 3 |
| **Sequencer** | Melodic sequencer B | Track 4 |
| **Projects** | Melodic sequencer C | Track 5 |

So for a live set, put the two drum tracks (MIDI tracks with a Drum Rack) first and the three melodic MIDI tracks next. Each sequencer can be moved to another MIDI track by selecting it while that sequencer is shown (see [Track lock](#track-lock)). Each lock is saved in the Live Set: save the Set and the sequencers come back on the same tracks when you reopen it, even if you've moved those tracks. If a default track isn't a MIDI track, a melodic sequencer takes the selected track instead.

### Choosing what each button opens (`Config.py`)

Any mode can go on any top-row button, as a press or with Shift. Edit `Config.py` (plain text): one line per button and one per **Shift +** button. Then reload the script (Control Surface → None → Paunchpad).

**As shipped: one button per track.** The seven top-row buttons other than Session each open the sequencer of one track, and that sequencer stays on its track:

| ◀ | ▶ | Session | Note | Chord | Custom | Sequencer | Projects |
|---|---|---|---|---|---|---|---|
| drum A · track 1 | drum B · track 2 | the clips | melodic A · track 4 | melodic B · track 5 | melodic C · track 6 | melodic D · track 7 | melodic E · track 8 |

```python
BUTTONS = {
    'Left':              'drum A',
    'Right':             'drum B',
    'Note':              'melodic A',
    'Shift + Note':      'note mode',
    'Chord':             'melodic B',
    'Shift + Chord':     None,
    'Custom':            'melodic C',
    'Shift + Custom':    'custom mode',
    'Sequencer':         'melodic D',
    'Shift + Sequencer': 'lfo mode',
    'Projects':          'melodic E',
    'Shift + Projects':  None,
}
START_TRACKS = {'drum A': 1, 'drum B': 2, 'melodic A': 4, 'melodic B': 5, 'melodic C': 6, 'melodic D': 7, 'melodic E': 8}
SEQUENCERS_FOLLOW_SELECTION = False
```

- **◀ ▶ as mode buttons:** with a mode on `'Left'` / `'Right'`, everything the arrows did moves to **Shift + ◀ ▶**: moving the session box (and the overview's pages), the melodic sequencer's pages and scale pages, the drum sequencer's drum pads, Note mode. The drum sequencer's pages of long loops (Shift + ◀ ▶ before) go to **Shift + ▲ ▼**. **In Device mode the plain ◀ ▶ move between devices** (they open no mode while Device is on). `'Shift + Left'` / `'Shift + Right'` take no mode. Leave `'Left'` / `'Right'` out of `BUTTONS` and the arrows work as arrows, as before (the classic layout: Note = drum A, Chord = drum B, Custom / Sequencer / Projects = melodic A / B / C; it's `TopRow.CLASSIC_TOP_ROW`).
- **SEQUENCERS_FOLLOW_SELECTION:** `False` (shipped) keeps each sequencer on its `START_TRACKS` track: selecting another track in Live doesn't move it (a melodic sequencer still follows the clip slot you select on its own track). `True`: selecting a track while a sequencer is shown moves the sequencer there, and that's saved in the Set (see *Track lock*).

- **Modes:** `'drum A'`, `'drum B'` (drum sequencers), `'melodic A'`, `'melodic B'`, `'melodic C'` (melodic sequencers), `'note mode'`, `'custom mode'`, `'lfo mode'`, or `None`. Any other name after `drum` or `melodic` (`'drum C'`, `'melodic bass'`) creates an extra sequencer, with its own track, pattern and view.
- **START_TRACKS:** the track of each sequencer (1 = first). With `SEQUENCERS_FOLLOW_SELECTION = True`, selecting a track while a sequencer is shown moves it, and that's saved in the Set. A drum sequencer not listed starts on Track 1; a melodic one on the selected track.
- Each mode goes on one button only; Session always shows the clips. A sequencer's saved track goes with its **name** (the first five keep the lock names used before `Config.py`, so existing Sets keep working).
- Mistakes are skipped, not fatal: Live's `Log.txt` explains them (search for `Paunchpad config`). If `Config.py` can't be read at all, the default layout above applies (`TopRow.DEFAULT_TOP_ROW`). The earlier format, `TOP_ROW = {'Note': ('drum A', 'note mode'), …}` with (press, Shift + press) per button, still works.
- **LFO mode's swings** (at full depth; half depth swings half as far):
  ```python
  LFO_DB_SWING = 15         # volumes and sends: dB below and above the fader
  LFO_DB_CEILING = -10      # dB, the loudest an LFO makes a volume or send
  LFO_SWING_PERCENT = 15    # every other control: % of its value, below and above
  ```
- **Automation Arm:** `KEEP_AUTOMATION_ARM_OFF = True` keeps Live's Automation Arm off (Paunchpad switches it off and says so), so while Live records, only Paunchpad's own recorder writes automation: the drum sequencer's sound controls and throws you touch (Shift + Record). The LFOs, the mouse and anything else moving at the same time are never recorded. `False` gives Live's Automation Arm back.
- **Melodic sequencers' key:** `SHARED_KEY = True`: one key (Live's) for all; `False`: each its own root and scale. Also switchable in Pattern Settings (see *Scales*).
- **Generated patterns** (Shift + drum pad, Shift + page pad, Shift + clip pad in Session): `GENERATORS` sets what each sequencer writes (`'smart'` / `None` for drums; `'bass'`, `'melody'`, `'wild'` or `'random'` for melodic sequencers), `CREATIVITY = 0.8` how adventurous (0–1). See *Generated patterns*.
- **Velocity accents** (drum: Velocity + drum pad; melodic: Velocity + page pad): `VELOCITY_ACCENT_PERCENT = 25`, the most a note's velocity moves up or down, in % of the usual velocity, on the hardest hit.
  A value out of range (swing 0–60 dB, ceiling −70 to +6 dB, 0–100 %) is logged as `Paunchpad config` and the default is used.
- Pressing Note mode's button again opens its settings, whichever button it's on. Modes on a Shift slot light their button in their colour while on (Note mode purple, Custom mode blue, sequencers white).

### Connecting the Launchpad

1. [Download `Paunchpad.zip`](https://github.com/Pablo-Arias/Paunchpad/releases/latest/download/Paunchpad.zip) (the latest release), unzip it, and put the `Paunchpad` folder in `~/Music/Ableton/User Library/Remote Scripts/` (create `Remote Scripts` if it isn't there).
2. In Live → **Settings → Tempo & MIDI**:

   | | Setting |
   |---|---|
   | Control Surface | **Paunchpad** |
   | Input | **Launchpad Pro MK3 (LPProMK3 MIDI)** |
   | Output | **Launchpad Pro MK3 (LPProMK3 MIDI)** |

   Ports:
   - **LPProMK3 MIDI (input):** Remote ✔, **Track ✔** (needed so the drum sequencers' pads sound on their tracks).
   - **LPProMK3 MIDI (output):** Remote ✔, Track ✘, Sync ✘.
   - **LPProMK3 DAW (input and output):** everything ✘.
   - Don't load the stock *Launchpad_Pro_MK3* script at the same time.

   Use the **MIDI** port, not the DAW port. In programmer mode the Launchpad only talks on the MIDI port. The dropdowns cut the names short ("Launchpad Pro M…"), so check the Ports list afterwards: the entry renamed "Paunchpad Input/Output (…)" must be the MIDI one.
3. For the sequencers, their tracks should be MIDI tracks (a Drum Rack for the drum sequencers), with their MIDI input set to *All Channels*. Drum pads send on channel 14, the hit pad on channel 10 and Note mode on channels 2–8. Channel 9 is left free: a MIDI mapping (Cmd+M) on a note on a channel the script uses takes that note, and Live lights the pad for the mapping instead.
4. For low latency, use wired audio output with a 128-sample buffer. Bluetooth headphones add around 200 ms.

To load changes after editing the script, set Control Surface to None and back to Paunchpad. The script unloads and re-imports all its files each time it's selected, because Live on its own keeps running the old code until you restart it. The exception is `__init__.py` itself, which Live only re-reads on restart, so changes to it need one Live restart. Log messages go to `~/Library/Preferences/Ableton/Live 12.x/Log.txt` (search for `Paunchpad`). Each load writes `Paunchpad: loaded (files modified <time>)`, so you can check which version is running.

---

## Controls

Button names follow the labels printed on the Launchpad Pro MK3.

### Session mode

| Control | Action |
|---|---|
| Pads | Launch clips (a playing clip flashes fast in its own colour) |
| Scene buttons (right column) | Launch scenes |
| ↑ ↓ ← → (shipped layout: ↑ ↓, Shift + ← →) | Move the session box |
| **Session** (press) | Back to the clips: leaves Volume/Pan/Sends/Device (Arm/Mute/Solo/Stop stay), and leaves the sequencer |
| **Session** (hold) | Overview: pads jump the session box, arrows move by 8 |
| Shift + pad | On a sequencer's track: a new pattern in that clip (see *Generated patterns*), written when you let go: held longer = longer clip (under 0.5 s: the clip's own length, ½ bar for a new one; then 1, 2, 4, 8, 16, 32, 64 bars, one step every 0.5 s, the pad's colour shows which); pressed twice quickly = an odd length that drifts against the bar (3, 5, 6, 7 beats, 3 bars...; second press held 0.5 s: under a bar, 1 s: over a bar). Elsewhere: select the clip slot |
| Clear / Duplicate / Quantise + pad | Delete / duplicate / quantise the clip |
| Shift + Duplicate + pad | Double the clip's loop |
| Clear / Duplicate + scene button | Delete / duplicate the scene |
| Track select buttons (bottom row) | Select tracks, or arm/mute/solo/stop in those modes. A track with a sequencer (lit in its colour, dimmed): the button also opens its sequencer; Shift + the button only selects the track |
| Record Arm · Mute · Solo · Stop Clip | Track buttons become arm / mute / solo / stop. Press again to return to track select |
| Volume · Pan · Sends · Device | Grid becomes 8 faders (one per column, bottom = min). Press again to go back |
| Sends mode: scene buttons | Choose send A, B, … |
| Sends mode: **Shift** + scene button | That send to 0 on the 8 tracks shown (Shift + scene 1: send A of those tracks); the send shown doesn't change |
| Device mode: ← → / scene buttons | Previous/next device (the plain arrows, even when they open modes) / parameter bank. The buttons below the pads still open the sequencers (leaving Device mode); Shift + one selects the track, staying in Device mode |
| Play · Record · Fixed Length | Play/stop · session record · fixed length (hold + track buttons to pick 1–8 bars) |
| Shift + Record Arm / Mute | Undo / Redo |
| Shift + Solo / Sends | Metronome / Tap tempo |
| Shift + Record / Play / Quantise | Capture MIDI / Continue / record quantisation |

Fader details: volume tops out at 0 dB (the top pad) rather than +6 dB. Pan lights from the centre (pads 4–5) outwards. The mixer faders are lit in these colours: volume green, pan in the track colour, sends in the return track's colour. Device parameters are dark blue.

As on Novation's own Launchpad X / Pro MK3 faders:
- **Velocity sensitive:** the fader glides to the pad you press. Hit hard and it gets there almost at once (a full sweep takes 0.06 s); hit softly and it moves slowly (up to 2.5 s for a full sweep; in **Device** mode up to 8 s, and about 0.7 s instead of 0.4 s at a medium hit, for slow filter sweeps). You don't need to hold the pad, and pressing another pad mid-glide redirects it.
- **Micro values, for finer settings:** press the pad the fader is already on again, and it steps through 4 values between that pad and the one below, a little higher each press (¼, ½, ¾, full, then back to ¼). The pad is shown dimmed while it holds a micro value. For pan, micro values go from the centre outwards, and the two centre pads have none. The bottom pad has none either.
- Stepped (quantized) parameters jump straight to the pad's value.

### Drum sequencers (◀, ▶ as shipped; Note, Chord in the classic layout)

Press **◀** (drum sequencer A) or **▶** (drum sequencer B) to enter, **Session** to leave (classic layout: **Note** and **Chord**). Where this guide says ← → for the drum sequencer, the melodic sequencer or Session mode, it's **Shift + ← →** with the shipped layout (the arrows open sequencers). Both work the same way, each on its own **locked track**: Track 1 for Note and Track 2 for Chord, until you select another MIDI track while that sequencer is shown (see [Track lock](#track-lock)). Everything below applies to both.

```
┌──────────────── steps 1–32 (top 4 rows) ────────────────┐ Patterns
│  1  2  3  4  5  6  7  8                                 │ Steps
│  9 10 11 12 13 14 15 16                                 │ Pattern Settings
│ 17 …                                                    │ Velocity
│ 25 …                                  32                │ Probability
├──── drum pads (bottom-left) ──┬── sound controls (bottom-right) ──┤ (Mutation)
│ C1+12 C1+13 C1+14 C1+15       │ P1 −  P1 +  P2 −  P2 +            │ (Micro Steps)
│ C1+8  …                       │ P3 −  P3 +  P4 −  P4 +            │ (Print to Clip)
│ C1+4  …                       │ ret1  ret2  ret3  ret4  (throw)   │
│ C1    C1+1  C1+2  C1+3        │ hit   1/8T  1/16  1/32  (repeat)  │
└───────────────────────────────┴───────────────────────────────────┘
```

| Control | Action |
|---|---|
| Play-area pad | Record off: selects the sound (white), silently. Record on: plays and records it, and it becomes the selected sound, so the sound controls, throws and note repeat follow what you play |
| Step (tap) | Toggle the selected sound on that step |
| Hold pad + tap steps | Toggle that sound on those steps |
| Hold step + tap pads | Toggle those sounds on that step (they show red while the step is held) |
| Hold step + press a later step | Gate length (green). Press the same end step again to reset to 1 step. The first step must be held 0.3 s (`LONG_NOTE_HOLD` in `Sequencer.py`): quick overlapping presses stay separate steps |
| Clear + step | Clear the step |
| Clear + pad | Remove that sound from the whole pattern: its notes (with their velocities, mutation and chance) and its automation. Steps tapped again start fresh: velocity 100, no mutation, 100% chance (a new note no longer copies another sound's on the same step) |
| Shift + pad | A new pattern for that sound (see *Generated patterns*); it becomes the selected sound |
| Print to Clip (tap) | Mute / unmute the selected sound (the Drum Rack pad's mute) |
| Print to Clip + pad | Mute / unmute that sound |
| Duplicate + step, then other steps | Copy the step (keep Duplicate held to paste several times) |
| ↑ ↓ | Previous / next bank of 16 drum pads |
| ← → (shipped layout: Shift + ← →) | Shift the drum pads by 4 notes (one row) |
| Shift + ← → (shipped layout: Shift + ↑ ↓) | Previous / next page (loops longer than 32 steps) |
| Blue pad (−) / red pad (+), bottom-right | Lower / raise one of the selected sound's first 4 blue-hand parameters (P1–P4 in the diagram). Tap = small nudge, hold = keeps moving. The harder you hit, the faster: soft ≈ 25 s for the full range, medium (velocity 90) ≈ 2.6 s, hard 1 s. A tap moves 0.1% (soft) to 3% (hard). Holding sweeps smoothly (about 66 updates a second). On/off and switch-type parameters step one value at a time. The pad turns white while held |
| Throw pads (row 3 of the lower-right) | **Hold** to send the **selected sound** to Drum Rack return chain 1, 2, 3 or 4 (and so to the Set return it's routed to): the harder you hit, the more: velocity 40 ≈ 35%, 80 ≈ 65%, 127 = full. **Release** puts the send back where it was. **Shift + pad** latches the send on (the pad flashes quickly, every 125 ms); **tap it again**, with or without Shift, to turn it off. Lit in each return chain's colour, white while held; unlit when the rack has no such return chain. See [Throw pads](#throw-pads) for the setup |
| Drum pads blinking **yellow** | That sound sends to an effect (a send to a Drum Rack return chain above 0: a latched throw, or set in Live); the selected sound blinks **white / yellow**, so you still see it's selected (`SENDING_BLINK`, `SENDING_SELECTED_BLINK` in `Sequencer.py`) |
| Orange pads (bottom row, lower-right) | The first is the **hit pad**: it plays the **selected sound**, with Record on or off (white while held). The other three are **Note Repeat switches** (Live's Note Repeat, as the Repeat button on Push): tap one to latch repeat on at 1/8T, 1/16 or 1/32 (lit white), tap another to change the rate, tap the lit one again to turn it off. While latched, holding the hit pad (or a drum pad with Record on) rolls the sound in time with Live's tempo, keeping the velocity of your first hit; off, they play single hits straight away. The latch stays when you leave the sequencer (Note Repeat is off while it's hidden). Repeat is switched on before you play because a note only repeats if Note Repeat is already on when it reaches Live, and it gets there before the script hears the press. Not in Velocity/Probability/Mutation, where that row is the slider |
| **Play** | Launch the selected pattern (starts Live). Press again to stop |
| **Record** | Toggle record mode (red). In record mode pads sound, and pads played while the pattern runs go on the nearest step with their velocity. Record off = select mode: pads are silent |

**Colours:** steps with the selected sound are in the track colour, the playhead is white, and gate steps are green. Pads with a sound are in the track colour, the selected pad is white, empty Drum Rack pads are off, and pads light **green** when you press them or when the pattern plays their sound (for as long as the note's gate lasts). **Muted** sounds are dim red (pulsing red when selected) and flash bright red when pressed or when the pattern plays them, so you can see their notes are still there. They never turn green. A muted sound's **steps** are red instead of the track colour. Sound controls are blue (−) and red (+), and unlit when the device under the blue hand has no such parameter.

**Views** (scene launch buttons, top to bottom, as labelled on the LPP):

| Button | View |
|---|---|
| 1 Patterns | Row 1 = the track's clip slots 1–8. Tap to select and launch (Shift: select only). Clear + pattern deletes it; Duplicate + pattern, then another, copies it. The selected pattern pulses |
| 2 Steps | Main view (default) |
| 3 Pattern Settings | Loop length (tap a step = loop end) and step rate (row 5). See [Loop length, rate, pages and scales](#loop-length-rate-pages-and-scales) |
| 4 Velocity | Edit one sound on one step (see below). Slider levels = velocity 16, 32 … 127 |
| 5 Probability | Edit one sound on one step (see below). Slider levels = 12.5%, 25% … 100% (first row full = 50%, both rows = 100%) |
| 6 Mutation | Edit one sound on one step (see below). Level 1 = no mutation … level 8 = each hit plays up to 100 velocity softer, at random (Live 12's velocity range on the note). Unlike the LPP, it varies dynamics, not which note plays: Live notes have no pitch randomisation |
| 7 Micro Steps | Edit one sound on one step (see below): the first 6 slider pads are 6 positions inside the step, as on the LPP MK3. Position 1 is on the grid, each next one a sixth of a step later. The note's position is bright yellow, the others dim yellow. **Shift + Micro Steps** puts every sound's sends (to the Drum Rack's return chains, the ones the throw pads use) back to 0, and clears the latched throws |
| 8 Print to Clip | **Mute button** (lit dim red): tap it to mute/unmute the **selected** sound (one-handed), or hold it and tap drum pads to mute/unmute those. A tap acts on release, and only if no pad was pressed while holding. Printing isn't needed, because steps are written straight into Live clips |

**Velocity, Probability, Mutation and Micro Steps views** (per sound, per step):
```
top 4 rows:        steps. Tap to select one: it flashes white every 125 ms (alternating with the
                   track colour if the selected sound is on it). Tapping doesn't add or remove notes here
lower-left 4×4:    drum pads, as in Steps view. Tap to select the sound
lower-right 4×4:   rows 1–2  sound controls (blue −, red +), as in Steps view
                   row 3     slider 1  2  3  4    (first row full = 50% / velocity 64)
                   row 4     slider 5  6  7  8    (both rows full = 100% / velocity 127 / max mutation)
```
The slider shows and sets the value of the **selected sound's note on the selected step**. Other sounds on the same step keep their own values. If the selected sound isn't on the selected step, the slider is dark and does nothing. Slider colours: velocity in the track colour (as on the LPP MK3), probability purple, mutation aqua.

#### Velocity accents (Velocity + drum pad)

Adds life to a sound: **hold Velocity** (right column, button 4) and **tap a drum pad**. Every note of that sound in the pattern gets a new velocity: up on the accents, down on the weakest places, never more than **±25%** from the sound's usual velocity. A note that's sounding when you tap keeps its velocity until it ends and gets the new one right after, so the sound isn't cut.

| Gesture | Accents on | Up | Down |
|---|---|---|---|
| Velocity + tap a pad | **Off-beats**: the "and" between beats (0.5, 1.5, 2.5, 3.5 in a 4/4 bar) | the off-beats | the beats the most, the other 16ths a little |
| Velocity + tap the same pad **twice within 0.6 s** | **Down-beats**: every beat, the bar's first beat the most | beat 1 of the bar, then the other beats | the other 16ths, then the off-beats a little |

- **How hard you hit = how deep.** The same curve as the melodic sequencer's randomise (`RANDOM_CURVE`): a soft hit (velocity 40) moves notes by ±3% at most, a medium one (90) by about ±12%, the hardest (127) by up to **±25%**.
- **The depth is yours:** `VELOCITY_ACCENT_PERCENT = 25` in `Config.py` (0 to 100; a value out of range is logged and 25 is used).
- **Tap after tap, no drift:** the sound keeps its usual velocity (the median of its notes at the first tap) as long as its notes are as the last tap left them, so every tap re-draws the accents around the same level. Edit the velocities by hand, and the next tap starts from their new median.
- **Accents plus randomness:** 60% of each note's move follows its place's weight (`ACCENT_WEIGHTS` in `Sequencer.py`: 1 = all the way up, 0 = all the way down, × a random 0.6–1); the other 40% (`ACCENT_RANDOM`) is the note's own random part, up or down. So notes on the same kind of beat come out different (four off-beat hi-hats: 104, 110, 97, 108 rather than all 108), the accents still stand out on average, and nothing goes beyond the ± depth.
- Live's status bar says what happened: `Bass Drum velocities: off-beat accents, +-25% (hit 127) - tap again within 0.6 s for down-beat accents`. A sound with no notes in the pattern says so.
- **The view doesn't change:** holding Velocity for the accents keeps the view you're in (Steps, say). A tap on Velocity on its own opens the Velocity view (when you let go), to see and fine-tune each note. The same goes for Probability, Mutation and Micro Steps: they open on release.

**Mutation + drum pad** works the same way for velocity **ranges** (Live's velocity deviation: each play is up to that much softer, at random): hold **Mutation** (right column, button 6) and tap a drum pad. One tap gives that sound's off-beats the widest ranges and the beats little; a second tap within 0.6 s puts them on the down-beats instead. The harder you hit, the wider, up to 100 (a soft hit barely changes anything). Velocities aren't touched, and a note that's sounding gets its new range right after it ends.

#### Recording automation

**Shift + Record** turns automation recording on or off (Record pulses orange; red if notes record too). While the pattern plays, what you do with the **sound controls** (blue − / red +) and the **throw pads** is written into the pattern clip as automation (clip envelopes, as if drawn in Live's clip view), at the playhead, in 1/16-beat slices:

- **Touch style:** a parameter is only written while you touch its pad, so the rest of its automation is kept. Its envelope starts from its untouched value.
- **Throws** are written going up while held and back down where you let go; latched throws keep writing while latched.
- **Automated parameters glow:** their pads (both − and + of a sound control, or the throw pad) cycle through a fast **rainbow**: red, green and blue follow three sine waves a third of a cycle apart, 1.5 cycles a second, like an LFO (RGB SysEx, as in Custom mode). A held pad stays white.
- **Clear + a sound control pad** deletes that parameter's automation (for the selected sound); the other automation stays.
- **Clear + a drum pad** deletes all of that sound's notes, across the whole clip, and all its automation (its devices' parameters, nested racks included, and its volume, pan and sends).
- **Playing an automated parameter by hand** (recording off) deletes its automation: you take it over. The same goes for a throw pad on an automated send.
- **Duplicate + step, then other steps** copies the automation of every sound over that step too. Duplicating a pattern copies its automation (Live's clip duplicate does).
- **You see what's recorded:** touching a control while recording opens the pattern in Live's clip view with that parameter's envelope showing, and the status bar says `recording Bass Drum: Level automation`. If the pattern isn't playing, it says so instead (`… not recorded - automation records while the pattern plays (press Play)`). Log.txt has a `Paunchpad automation:` line for each.
- **Plays back straight away:** the script moves the parameter while writing it (so you hear it), and Live treats that as overriding its automation (grey, *Re-Enable Automation*). Letting go of the control re-enables that parameter's automation, so what you just recorded plays back. Turning recording on also presses Live's *Re-Enable Automation* for the whole Set, so automation is on while you record it.
- The pattern must be playing for anything to be recorded. Code: `Automation.py`, using Live's clip envelope API (`create_automation_envelope`, `insert_step`, as Ableton's Push and Move scripts do).

#### Throw pads

The 4 pads above the orange repeat pads send the **selected sound** into a return, like a dub "throw". A Drum Rack's sounds can't send to the Set's returns directly, but a Drum Rack has its own **return chains**, and those can be routed to the Set's returns. Set it up once per kit:

1. In the Drum Rack, show the chain list and its **return chains** section (at the bottom).
2. Create up to 4 return chains, for example by dropping an Utility into that section.
3. In each return chain's mixer, set **Audio To** to **Return A**, **B**, **C** and **D** (or wherever you want).

Then, with a sound selected:

| Pad | Action |
|---|---|
| Hold throw pad 1–4 | The selected sound's send to that return chain goes up (following velocity: 40 ≈ 35%, 80 ≈ 65%, 127 = full); releasing puts it back exactly where it was |
| Shift + throw pad | Latch the send on: it stays up, and the pad flashes quickly |
| Tap a flashing (latched) throw pad | Turn the latch off: the send goes back where it was (Shift not needed) |

- Latches are per sound: selecting another sound shows that sound's latches.
- Leaving the sequencer ends held throws (restoring the sends); latched ones stay on.
- A throw pad is unlit when the Drum Rack doesn't have that return chain. Pressing it shows the setup hint in Live's status bar.
- The row is the slider in the Velocity/Probability/Mutation views, so throws work in Steps, Patterns and Pattern Settings.

**Sound controls:**
- The control pads act on the **selected sound's device**: the first device in that pad's chain, for example its Simpler. They use that device's first 4 blue-hand parameters. For Simpler those are Filter Freq, Filter Res, S Start and S Length; for Sampler, Filter Freq, Filter Res, Fe < Env and Fe Decay. If a device's standard parameter names aren't found, its first 4 parameters are used.
- Selecting a sound (tapping its pad, with Record off) also moves Live's **blue hand** to that device, when Live allows it. Live keeps the blue hand on a Drum Rack that has macro mappings (as library kits do), which is why the controls target the sound's device directly rather than following the blue hand.
- Without a Drum Rack on the sequencer's track, the controls act on whatever device the blue hand is on.
- Each time the controlled device changes, a `Paunchpad sound controls: <device> (<type>) -> [parameters]` line is written to Live's `Log.txt`.
- Selecting a sound on the Launchpad also **shows its device in Live**: the sequencer's track becomes the selected track, the Drum Rack shows its chain devices, the sound's device is selected, and the device view opens. You see the parameters the red/blue pads are moving. Entering the sequencer doesn't move Live's view.
- Selecting a pad in Live's Drum Rack also selects it on the Launchpad (without moving Live's view).
- In Pattern Settings, the top two rows of the bottom half show its settings across the whole width, so the controls are hidden there. In every other view they stay available.

**Patterns** are the first 8 clip slots of the sequencer's track. Adding a step to an empty pattern creates a 2-bar clip, and launches it if Live is playing. The pattern shown follows the clip playing on the track (see [Track lock](#track-lock)); otherwise it's the first clip.

**Mixer interplay:** Record Arm, Mute, Solo and Stop Clip still work in the sequencer, on the track buttons. Volume, Pan, Sends and Device need the grid, so pressing one leaves the sequencer. Entering the sequencer turns off any fader mode.

**Differences from the LPP MK3's built-in sequencer:**
- Tapping a step places the *selected* sound, Push-style. On the LPP you hold a note while tapping steps; that also works here.
- The step grid shows only the selected sound's steps.
- Sync rate works as the grid resolution of a Live clip: notes keep their positions in beats. Changing it keeps the pattern's step count by adjusting the loop.
- Patterns are Live clips, and there's no Print to Clip.

---

### Melodic sequencers (Custom, Sequencer, Projects)

Press **Custom**, **Sequencer** or **Projects** to enter (melodic sequencers A, B, C), **Session** to leave. They work like Push's 64-pad melodic sequencer, each on the clip slot of its own **locked track**: Track 3, 4 and 5 by default (see [Track lock](#track-lock)). The first time you open one, it selects its track in Live and edits that track's highlighted slot. While it's shown, select another MIDI track or slot in Live (or with the track buttons) to move it. Everything below applies to all three.

```
rows 1–7   seven notes of Live's scale, highest at the top      ← Up/Down: one octave
           (root-note rows in the track colour, dimmed; chromatic if Scale is off)    Shift+Up/Down: one note
           columns = 8 steps of the page shown                   ← Left/Right: page
row 8      loop selector: one pad per page of 8 steps, across the whole clip
           (white = page shown, green = page playing, dim = in the loop)
right column: 1 Patterns · 2 Steps (this grid) · 3 Pattern Settings   (same as the drum sequencer)
```

| Control | Action |
|---|---|
| Pad | Add a note (velocity 100, one step long), or remove the note there, including by tapping any part of a long note |
| Hold a note + press a later pad in the same row | The note lasts until there. The note must have been held for 0.3 s first (`LONG_NOTE_HOLD`): when you program fast and the next pad goes down before the last one is up, they stay separate notes |
| Hold a note + Up / Down | Move that note up / down an **octave** (Shift + Up/Down: one scale note). The grid follows, so the note stays under your finger. Live's status bar shows the change, for example `note E3 -> E4` |
| Hold Up / Down + a page pad (bottom row) | **Transpose that page** an octave up / down; Shift + Up / Down + page pad: one scale note, in the key (a note outside the scale keeps its distance from the scale note below). The grid stays where it was; tap more pages while holding to move them too. Live's status bar confirms (`page 2 up an octave (9 notes)`) |
| Clear + pad | Delete the note |
| Loop pad (tap) | Show that page (pages inside the loop). Pages outside the loop, up to the clip's end marker, are lit in the track colour, dimmed: a single tap on one does nothing, double-tap it to loop it |
| Hold a loop pad + press another | Loop those pages (the clip's loop changes in Live) |
| Double-tap a loop pad | Loop only that page (8 steps: half a bar at 1/16), any page of the clip, including ones outside the current loop. To loop several pages, hold one and press another (also across pages outside the loop). The pin/follow state is left as it was |
| Hold **Duplicate** + tap a loop pad, then tap other loop pads | Copy that page onto them (source and targets can be any page of the clip, including pages outside the loop; hold Duplicate the whole time, as on the LPP): their notes are replaced by the first page's (all pitches, not only the 7 rows shown). Keep Duplicate held to paste onto several pages |
| Hold **Clear** + tap a loop pad | Erase all the notes of that page (any page of the clip) |
| Hold **Shift** + tap a loop pad | A **new page**: a bass line or a melody (`GENERATORS` = `'bass'` / `'melody'`, see *Generated patterns*). With `'random'`, **randomise** that page: its notes (all pitches) are replaced by random notes from the 7 rows shown, so they follow Live's scale and the current octave. At most one note per step, one step long, velocity 100. **How hard you hit sets how many steps get a note** (on random steps): a soft hit gives 1 note, and it grows with velocity: 64 → 2, 80 → 3, 90 → 4, 100 → 5, 110 → 6, 127 → all 8. The status bar shows the count and the velocity it read. The curve is `RANDOM_CURVE` in `Melodic.py` (higher = sparser). Works on any page of the clip, doesn't change the view or the loop. Undo with Live's Undo (Shift + Record Arm) |

**Changing the loop while it plays:** a new loop (double-tap, or hold + press) takes over at the **end of the page that's playing**, instead of Live's default of finishing the old loop first:
- New loop containing the playhead, or starting right after the playing page: set at once, and playback carries on into it.
- New loop behind the playhead: for the rest of the page the loop runs from the new start to the end of the playing page, so Live wraps there exactly on time; the real loop end is set right after the wrap.
- New loop further ahead: the loop is set at once, and just before the playing page ends (20 ms) the playhead jumps forward to the new loop (`Clip.move_playing_pos`, from a 10 ms timer), skipping the pages in between.
| Right column 1: **Patterns** | Row 1 = the selected track's first 8 clip slots. Tap to select (it becomes Live's highlighted slot) and launch; Shift + tap selects only. Clear + pattern deletes it; Duplicate + pattern, then another, copies it. The selected pattern pulses, playing ones are green |
| Right column 2: **Steps** | The note grid above |
| Right column 3: **Pattern Settings** | Loop length and step rate: see [Loop length, rate, pages and scales](#loop-length-rate-pages-and-scales) |
| Play | Launch the clip (starts Live) or stop |

- **Adding the first note:** if the slot is empty, a 1-bar clip is created, and launched if Live is playing.
- **Notes you can't see:** **Up / Down light white** when the loop has notes above / below the 7 rows shown. When the sequencer switches to another clip and none of its notes are on the rows, the rows move to its lowest note. Notes outside the current scale have no row while Scale mode is on: Live's status bar says how many are hidden (tap the selected scale again in Pattern Settings to switch Scale mode off and see them). Each clip change logs `Paunchpad melodic: clip … N shown, N above, N below, N outside the scale` to Log.txt.
- **Rows:** follow Live's key and scale. See [Scales, octaves and the blue row](#scales-octaves-and-the-blue-row).
- **Playhead:** a green column (white over notes). For following and pinning pages, see the next section.
- **Following the selected slot:** Live has no listener for the highlighted clip slot, so the sequencer follows the detail clip (instant when you click a clip) and checks the selected slot every 0.2 s (for empty slots).

#### Velocity, Probability, Mutation and Micro Steps (right column, buttons 4–7)

The same values as the drum sequencer's views, for melodic notes: **velocity**, **probability** (Live's *Chance*: the note may not play) and **mutation** (Live's *velocity range*, called *Velocity Deviation*: each play is up to that much softer, at random).

**The views.** Tap Velocity (4), Probability (5) or Mutation (6) (the view opens when you let go): the seven note rows turn into **one slider per step**, 7 levels high, in the track colour (velocity), purple (probability) or aqua (mutation). Tap a pad and every note starting on that step (a chord too) takes that level; Live's status bar says the value (`step 1: velocity 127 (2 notes)`). **The bottom row stays the page row**, shown and working exactly as in the Steps view, so you move between pages without leaving the view.

| Level (row, from the bottom) | 1 | 2 | 3 | 4 | 5 | 6 | 7 (top) |
|---|---|---|---|---|---|---|---|
| Velocity | 18 | 36 | 54 | 73 | 91 | 109 | 127 |
| Probability | 14% | 29% | 43% | 57% | 71% | 86% | 100% |
| Velocity range | none | 17 | 33 | 50 | 67 | 83 | 100 |

**Micro Steps** (button 7): six positions inside each step, as in the drum sequencer. In each column, the bottom six rows are the positions, from on the grid (bottom) to 5/6 of a step late; the notes' position is bright yellow, the others dim. Tap one and every note starting on that step moves there (keeping its velocity, chance and range); Clear + Micro Steps puts the page's notes back on the grid.

**Page gestures** (hold the view button, tap a page pad on the bottom row), in the vein of the randomise and the drum velocity accents. **They don't change what's shown**: holding the button as a modifier doesn't open its view, and the page shown stays.

| Gesture | Does | Twice within 0.6 s |
|---|---|---|
| Velocity + page pad | **Velocity accents**, exactly as the drum sequencer's: accents up, weakest places down, **±25%** at most (`VELOCITY_ACCENT_PERCENT` in `Config.py`), the harder you hit the deeper. The page's usual velocity (median) is kept between taps, so they don't drift | Accents on the down-beats (the bar's first beat the most) instead of the off-beats |
| Probability + page pad | New chances for the page's notes: **the harder you hit, the higher the chances** (soft ≈ 10–40%, medium ≈ 40–70%, hard ≈ 75–100%, at random) | The down-beats keep a 100% chance: the groove stays, the rest thins |
| Mutation + page pad | Velocity ranges on the accents: the most on the off-beats (up to 100 on a hard hit), little on the beats, the harder you hit the deeper | The most on the down-beats instead |
| **Clear + Velocity / Probability / Mutation** | Resets that value on the page shown: velocity 100, chance 100%, no range (the view stays) | |

**The bottom row is the page row, as in the Steps view**, in these views too: tap = show a page (pinned; again = follow the playhead), double tap = loop that page, hold + press = loop pages, Clear / Duplicate / Shift + page, and the playing page in green while the view follows the playhead.

**In the Steps view**, a note with a chance below 100% **pulses**, so a thinned page is visible while you play. Settings: `NOTE_LEVELS`, `CHANCE_LOW` / `CHANCE_HIGH` / `CHANCE_SPREAD` in `Melodic.py`; the accents (`ACCENT_WEIGHTS`), the hit curve (`RANDOM_CURVE`) and the double tap (`ACCENT_DOUBLE_TAP_TIME`) in `Sequencer.py`; the depth in `Config.py`.

### Generated patterns (Shift + pad)

Shift + a pad writes a new pattern, made to sound like techno rather than random notes (`Generator.py`). **How hard you hit sets how many notes and how loud.** Each press draws again, so tap until something inspires you; Live's Undo (Shift + Record Arm) brings the last one back.

| Where | Gesture | What it writes |
|---|---|---|
| Drum sequencer | Shift + drum pad | A pattern for that sound over the whole pattern loop, to its name's taste, and it becomes the selected sound. The other sounds are untouched |
| Melodic sequencer | Shift + page pad | A bass line or a melody on that page, on the rows shown (Live's scale) |
| Session mode | Shift + clip pad | A whole new clip, on the tracks the sequencers are on: drums = a narrow kit, so what came in is easy to hear: 2 sounds for a soft hit up to 4 for a hard one (`KIT_SIZE` in `Generator.py`; at 127 mostly 4, sometimes 3): the kick, then a hi-hat or a snare / clap (the hi-hat first 60% of the time, `KIT_HAT_FIRST`), then the other, then one extra (the open hat half the time, else a percussion; a crash about 1 kit in 10), never a snare and a clap together; the harder the hit, the more notes too (`KIT_CORE_STRENGTH`, `KIT_EXTRA_STRENGTH`); bass / melody = over the clip's loop. An empty slot gets a new clip, not launched. **Length:** the pattern is written when you let go of the pad, so how long you hold it sets the clip's length: under 0.5 s the clip keeps its length (a new clip: ½ bar), then 1, 2, 4, 8, 16, 32 and 64 bars, one step every 0.5 s (`HOLD_STEP`, `HOLD_BARS` in `Generator.py`); the pad changes colour at each step (white ½, yellow 1, orange 2, red 4, purple 8, blue 16, aqua 32, green 64) and the status bar names the length. **Pressed twice quickly** (the second press within 0.3 s of letting go, `DOUBLE_TAP_TIME`): a length that is no power of two bars, so the clip drifts against the 4/4 bar and lines up again after a few bars, drawn by weight from `ODD_LENGTHS`: drums in whole beats while the kit has a kick (3, 6, 5, 7 beats, 3 bars; four on the floor stays), half beats too without one; bass and melodies also 2½ and 3½ beats. Second press short: any of them; held 0.5 s (pale green): one under a bar; held 1 s (dark blue): one over a bar. Only one pattern is written (the first press waits for a possible second). Drum clips up to 64 bars are written in full, though the drum sequencer's pages show the first 32. **One kick in the Set:** if another drum track already has a kick playing (its playing clip, or its clip on the same scene; ghost kicks don't count), the new kit leaves the kick out and the status bar says so. Shift + the kick's pad in the drum sequencer still writes one. A track with a Drum Rack but no drum sequencer on it gets a drum clip too. **Any other MIDI track** gets a bass line (if its name says bass, sub, acid or 303; from C1) or a melody (from C3), in Live's key; `TRACK_GENERATORS` in `Config.py` chooses per track (number or name: `'bass'`, `'melody'`, `'wild'`, or `None` to only select). A track whose sequencer is on `'random'` or `None`: Shift + pad selects the slot, as before |

**How it works.** Every instrument has several *characters*, one drawn at each press. A character is a map of the bar's 16 steps (how likely each is to get a note), plus a map for ghost notes (soft; most play every time, about 1 in 4 at a 75% or 87.5% chance, `GHOST_ALWAYS`), and how many notes a soft and a hard hit give. **Kept predictable:** only a few notes in unusual places come and go (`UNUSUAL_CHANCE`): under 16% of a pattern's notes have a chance at all, none below 75% (crashes aside). **Drums:** each sound sticks to its usual characters (`DRUM_CREATIVITY_SCALE = 0.5`: half of `CREATIVITY`), a hard hit leans to the busy characters (16ths, rolling...; `DENSITY_LEAN`) and writes more notes in them (up to 1.6x their top at 127, `HARD_HIT_EXTRA`; rimshots and crashes stay sparse): at 60 / 127, a kick gives about 5 / 9 notes a bar, a snare 3 / 8, a hi-hat 7 / 13. Notes are drawn from the maps, so no two presses are alike, but they stay in the character's spirit. Some characters are computed instead: Euclidean rhythms, and **cycles** of 3, 5, 6 or 7 steps running across the whole loop, which drift against the bar (polymeter in a single pattern length) and start again with the loop. Over several bars, each bar after the first repeats, varies (a note moved, a push into the next bar) or changes, at random; a melodic bar repeats its first half only sometimes.

- **Drums: the sound comes from the pad's name**, whatever the spelling: *HH*, *Hihat*, *hi hat*, *Closed Hi Hat 2* are all hi-hats; *BD*, *Kick*, *Bass Drum* are kicks; unknown names get percussion rhythms. Kick: four on the floor (most often), rolling, broken, half time, tresillo. Snare / clap: backbeat, late, one drop, broken, roll, off-beat, Euclidean. Rimshot: an accent, few hits (about 2 to 4 a bar): tresillo, Euclidean, cycles, off-grid, answer, one shot. Congas, cowbell, claves: tresillo, clave, Euclidean, cycles, off-grid, answer. Hi-hats, techno first: the off-beat (about a third of soft hits), the off-beat with a 16th after it, driving 16ths accented on the off-beat (a third of hits at 127), then 8ths and gallop; syncopated, Euclidean and cycles only now and then (open hat: off-beats, bar end...). Toms: fills at the end of the loop. Crash (and *Cymbal*): rare. About 1 kit in 10 gets one (`KIT_CRASH_CHANCE`), taking one of the extra places; it's a single note on the loop's first step with a 25% chance to play each time round (`CRASH_CHANCE`).
- **Sounds of one family never land on the same step:** the kicks; snare, clap and rimshot; the closed and open hi-hats. Also across the drum sequencers' tracks: a kick on track 2 keeps off the kick steps of track 1 (its playing clip and its clip on the same scene). A sound is written around the steps its family already has, and picks a character that fits around them (with the snare on the backbeat, the clap gets something else).
- **Velocities:** louder the harder you hit, with accents by family (hi-hats: off-beats up, weak 16ths down, with a little of Live's velocity range); ghost notes at 40–60% of the usual velocity.
- **Bass**, hypnotic first (Berghain-style): rolling (about 30% of the presses), driving and off-beat (about 20% each), then 3-3-2, and now and then syncopated, cycle or dub (long notes). **The harder you hit, the busier the character:** at 127, rolling and driving make two thirds of the basses (about 10 notes a bar); softly, off-beat, dub and cycles come up more (about 5) (`BASS_DENSITY_PULL`). Bass lines use `CREATIVITY` up to 0.5 only (`BASS_CREATIVITY_MAX`), so they stay repetitive and root-heavy (about 60% of the notes on the root, 2 to 4 different notes). **Melody:** cycles (the notes turn in a cycle of their own, so the phrase keeps shifting), sparse, syncopated, shift register (a short loop that changes a step now and then, as dense as the hit asked: about 4 notes a bar softly, 7 at velocity 100, 9 or 10 at 127), stabs (chords on the rows shown).
- **Pitches** come from a table of step strength × scale degree: the root rules the bar's first step and the beats, the fifth, third and seventh come in on the off-beats and weak 16ths, and after any other note the root gets likelier again. **Minor stays minor:** the root and fifth hold the key, the third never outweighs the root and the seventh stays light (third + fifth + seventh is the relative major's chord: F-A-C in D minor); stabs build chords on the root, fourth and fifth only (i, iv, v: all minor in a minor key); `'wild'` brings the root back on the bar's first step. A bass goes in the bass register: if the rows shown start at C2 or higher, it is written from the root at C1 up and the rows move down to show it; it uses only 2 to 5 notes (more the harder you hit), and **few notes fall on the beats** (steps 1, 5, 9, 13, where a techno kick plays): every bass rhythm has a low weight there (`BASS_BEAT_WEIGHT` in `Generator.py`), and the computed ones (cycles) keep a note on a beat only 1 time in 4 (`BASS_BEAT_KEEP`). A low weight, not a ban: about 6% of the notes still land there. Generated notes are always in the key's scale, even with Live's Scale mode off.

**Settings** (`Config.py`): `GENERATORS` sets what each sequencer writes: drum sequencers `'smart'` or `None` (Shift + drum pad only selects, as before), melodic sequencers `'bass'`, `'melody'`, `'wild'` (the melody's rhythms, but any row at random, no pull to the root) or `'random'` (the random notes of before). `CREATIVITY = 0.8` (as shipped): 0 = the usual characters and places most of the time, 1 = the unusual ones as often, and notes in stranger places. The maps themselves are at the top of `Generator.py`, one digit (0–9) per 16th: edit them to change the style. `python3 tools/preview_generator.py kit 3 --steps 32` (or `bass`, `melody`, `snare`, `--hit 127`, `--creativity 0.8`) prints patterns as text, to try ideas without Live.

### Note mode (Shift + Note)

Like the LPP MK3's Note mode: the grid is an instrument for the **selected track** in Live (select another track to play it; it gets Live's hidden arm while Note mode is shown, so it hears the pads, and loses it when you leave). Hold **Shift** and press **Note** to enter (the Note button turns purple); **Note** alone opens drum sequencer A, **Session** leaves.

| Control | Result |
|---|---|
| Pads | Play notes, velocity sensitive. **Chromatic** layout: every note, the root purple, the scale's notes blue, the rest unlit but playable. **Scale** layout: only the scale's notes, from the root. A pad is green while pressed |
| ▲ ▼ | Octave up / down |
| ◄ ► | A semitone down / up (Scale layout: a scale step) |
| **Shift + Note** (again) | Settings (below); again to play |

**Drum layout:** when the selected track has a Drum Rack, the grid shows four 4×4 blocks of drum pads (bottom-left 36–51, bottom-right 52–67, then the top blocks): filled pads yellow, empty dim, the selected pad blue. Pressing a pad plays it and selects it in the Drum Rack. ▲▼ move 16 pads, ◄► 4.

**Settings (Shift + Note in Note mode)** — the LPP opens these with Shift + Note or Chord; here Shift + Note is taken by Note mode itself:

```
row 1     Chromatic / Scale toggle (dim red = Chromatic, green = Scale)
row 2     root note, black keys  ┐ piano keyboard: the root is purple
row 3     root note, white keys  ┘
rows 4–5  16 scales (Novation's list; the selected one bright)
row 8     overlap: 2 3 4 5 6 7 · · Sequential (the selected one bright orange)
```

Root and scale are **Live's key and scale** (shared with the melodic sequencers). **Overlap** is how far each row is above the one below: 5 is the "guitar" layout (each row a 4th up); **Sequential** continues each row where the previous one ended (in the Scale layout, one row per octave, as on Novation's Circuit). The LPP's MIDI channel setting isn't needed: the notes go to the selected track.

**No Chord mode.** The LPP MK3's Chord mode (Shift + Chord here would be its place) isn't implemented: its triad pads, chord bank and Sustain pad play several notes from one pad, and a Live script can only link a pad to one note — it can't generate MIDI notes into Live. It would need a virtual MIDI port (IAC) loopback; Shift + Chord is left free for now.

### Custom mode (Shift + Custom)

Hold **Shift** and press **Custom** to enter (the Custom button turns blue); press **Custom** alone for melodic sequencer A, or **Session** to leave. **Page 1** turns the 64 pads into sliders. (The LPP MK3 has 8 custom pages; buttons for choosing other pages aren't assigned yet.) The **scene buttons** (right) control rows and the **buttons just below the pads** control columns, in the same way. The **bottom row** (Record Arm, Mute, Solo, Volume, Pan, Sends, Device, Stop Clip) works straight from Custom mode: it switches to Session with that mode, since its per-track actions use the row below the pads.

Each pad holds a value, and its brightness shows it. On its own it's a 0–127 value (blue); **linked** to a Live control it *is* that control, and follows it when you move it with the mouse. Linked pads light in the colour of the **track the control is on**: a knob on return A is return A's colour, Track 2's Send A or volume is Track 2's colour, and a control inside a rack takes the rack's track colour. Pads keep their exact colour and only get brighter or dimmer with the value: they're lit with RGB colours (the Launchpad's RGB SysEx: `F0 00 20 29 02 0E 03`, then `03 <pad> <r> <g> <b>` per pad, all changed pads in one message), not the 128-colour palette, whose nearest matches jump between hues. Brightness follows value² (`BRIGHTNESS_CURVE`) so the steps look even; at 0 a pad stays faintly lit. (A track colour changed while Custom mode is shown is picked up on the next page change or visit.)

| Action | Result |
|---|---|
| Hold a pad | Raise its value while held. The harder you hit, the faster (soft ≈ 25 s for the full range, hard ≈ 1.7 s), like the drum sequencer's sound controls but gentler (those go up to 1 s). White while held |
| Hold a scene button (right column) / a button below the pads | Raise that row / column slowly while held (medium speed: these buttons send no velocity) |
| Tap it when the whole row / column is at the maximum | Back to 0 at once (released within 0.3 s counts as a tap) |
| Hold **Up** / **Down** | Raise / lower the **last line you pressed**: the row of a scene button, or the column of a button below the pads (that button is lit brighter), at medium speed. Before any is pressed they do nothing |
| **Shift + Up** / **Shift + Down** | All 64 to the maximum / to 0, at once |
| **Shift** + pad, or **Clear** + pad | That pad to 0 (a linked control to its minimum) |
| **Shift** + tap a scene button / a button below the pads | That row / column to 0 at once (Clear + the button too) |
| **Shift** + hold a scene button / a button below the pads | Lower that row / column slowly while held (letting go of Shift first stops it) |
| Hold **Duplicate**, tap a pad, then tap other pads | Copy the first pad's value onto them (keep Duplicate held to paste several times) |
| Click a control in Live, then **Quantise** + pad | Link the pad to that control. Live's status bar confirms (for example `pad 5-5 -> Auto Filter: Frequency`) |
| Hold **Duplicate** + tap **Quantise** | Give every pad the control its pad has in LFO mode (pads not linked there keep theirs). In LFO mode, the same gesture copies the other way |
| **Quantise** + a linked pad (same control, or nothing clicked) | Unlink it |

**Linking** works with anything Live can select: device parameters (including inside racks and Drum Rack chains), track volume, pan and sends. Moving a pad moves the control, so with Live's automation arm on it records automation. Links can't reach external gear: they aren't MIDI CCs (a script can't send MIDI into Live).

**Live's status bar says what changes** with every gesture, updated while you hold: `pad 3-4: Auto Filter: Frequency 1.2 kHz`, `row 3: values 20-45% (average 32%)`, `all 64 pads: 0%` (in LFO mode: depths with their swing, or cycle times).

**Saving:** pad values and links are saved in the Live Set (about a second after they change, and when you leave Custom mode). Linked tracks are tagged, so links survive moving tracks. Deleting a linked device or track drops the link.

**With LFO mode:** a control can be linked to a pad here *and* to a pad in LFO mode (the script sets values through Live's API, so Live's one-MIDI-mapping-per-parameter limit doesn't apply). While its LFO runs, the Custom pad moves (and shows) the place the LFO swings around, not the swinging value. **Hold Duplicate + tap Quantise** copies links from the other mode: in LFO mode, every LFO pad gets its Custom pad's control; in Custom mode, every Custom pad gets its LFO pad's control (pads not linked in the other mode keep theirs).

### LFO mode (Shift + Sequencer)

The Custom mode's pads, but each one is a slow **LFO** (a sine, or another shape) moving the Live control it's linked to, around where you left that control. Link a pad as in Custom mode: click a control in Live, then **hold Quantise + pad**. Every pad has two values, set with exactly the same gestures as the sliders (hold a pad, scene buttons for rows, the buttons below the pads for columns, ▲▼ for the selected row or column, Shift / Clear, Duplicate):

| View | The pads set | Colour |
|---|---|---|
| **Depth** (default) | How far the LFO swings its control. 0 = off: **Shift + pad** (or Clear + pad) turns an LFO off, and the control goes back to its place | the linked track's colour (blue if unlinked) |
| **Rate** (tap **Quantise**, which turns red; tap again to go back) | How fast: from **25 s** a cycle (0) to **4 s** (127), evenly on a log scale; Live's status bar shows the period when you let go of a pad | the same colours |

- **Live's status bar says what changes** with every gesture, while you hold it: `pad 1-1: depth 33%: T2: Volume +-3.3 dB`, `row 3: depth 8-24% (average 10%)`, `row 3: LFOs off`, `row 3: cycles of 4.0-9.9 s`. **Quantise** is always lit: dim white in the depth view, red in the rate view.
- **The pads show the LFOs:** coloured as in Custom mode, as bright as their depth (or rate), and each running LFO's light follows its wave, down to 15 % and back: a sine breathes, a square blinks, sample & hold steps.
- **Shapes: the bottom row** (Record Arm ... Stop Clip) picks the shape of all the LFOs; the selected one is bright:

  | Record Arm | Mute | Solo | Volume | Pan | Sends | Device | Stop Clip |
  |---|---|---|---|---|---|---|---|
  | sine (default) | triangle | ramp up | ramp down | square | sample & hold | drift | random |

  Sample & hold jumps to a new random value 4 times a cycle; drift glides between them. **Random** gives each LFO its own shape (one of the 7 others); press it again for new ones. In LFO mode the bottom row doesn't open the mixer modes (Shift + those buttons still do Undo, Redo, Metronome...); leave with Session or a top-row button.
- **How far they swing** (at full depth; half depth, half as far), set in `Config.py`:
  - **Volumes and sends** (the faders Live shows in dB): `LFO_DB_SWING` = **15 dB** below and above the fader: at half depth, a fader at −20 dB goes from −27.5 to −12.5 dB. Never above `LFO_DB_CEILING` = **−10 dB**: near it, the upward half of the swing shrinks so it just reaches the ceiling (the downward half stays); a fader already above it only dips.
  - **Every other control**: `LFO_SWING_PERCENT` = **15 %** of its current value (how far it is above its minimum), below and above it.
- Moving a modulated control by hand (or by automation) makes the LFO swing around its new place.
- **The same control on a Custom mode pad and an LFO pad:** the Custom pad moves the place the LFO swings around (it shows that place, steady, not the swinging value). Play the fader with Custom mode, the wobble with LFO mode. **This is automatic:** an LFO pad with no link of its own moves the control the same pad has in Custom mode, so linking a pad in Custom mode links it in both. Quantise + pad in LFO mode gives a pad its own control instead. (Hold Duplicate + tap Quantise also copies Custom mode's links as the LFO pads' own.)
- The LFOs **keep running in every mode**. Closing the Set (or reloading the script) puts every control back where it was set.
- Depths, rates, shapes and links are saved in the Live Set (`paunchpad_lfo`), separately from Custom mode.
- The LFOs set the controls' values from a 30 ms timer. On some setups that may add many steps to Live's undo history, or fight automation recorded on the same control: check on your setup.
- Code: `Lfo.py` (a subclass of the Custom mode component). Periods: `SLOWEST_PERIOD`, `FASTEST_PERIOD`.

### Track lock

Each sequencer is locked to its own track, so you can keep a drum track and a melodic track and switch between them.

- **Choosing the track:** select a **MIDI** track while that sequencer is shown, in Live or with the track select buttons (bottom row). The sequencer locks to it, and Live's status bar shows `Paunchpad drum sequencer: track "…"` (or `melodic sequencer`).
  - **Defaults:** Note = Track 1, Chord = Track 2, Custom = Track 3, Sequencer = Track 4, Projects = Track 5 (a melodic sequencer whose default isn't a MIDI track takes the selected track).
  - **Melodic:** selecting a clip slot on its track also chooses the slot to edit (as do the Patterns pads).
  - Each of the five sequencers has its own lock, so they never move each other.
- **It stays locked:** selecting tracks in session mode or in the other sequencer doesn't move it.
- **Coming back** to a sequencer re-selects its track in Live (and, for the melodic one, its clip slot), so Live shows what the Launchpad edits.
- **It follows the playing clip:** the track stays the same, but when a clip starts on the locked track (after launch quantization), the sequencer switches to that clip: for the drum sequencer it becomes the selected pattern, and the melodic sequencer edits it and highlights it in Live while shown. This also happens while the sequencer isn't shown, so opening it shows what's playing. When the track stops, the last clip stays. A clip you pick by hand (pattern pads, or a slot in Live) stays until the next clip starts on that track. Clips starting on other tracks are ignored.
- **Audio tracks** can't be sequenced: selecting one while in a sequencer keeps the current lock and shows a message.
- **Moving tracks:** a sequencer is always locked to the track itself, including its default track (Track 1, 2… is only where it starts), so moving tracks never hands it to another one.
- **Saved in the Set:** each lock is stored on the locked track itself (`Track.set_data`, as Ableton's Push and Move scripts do), so it's saved with the Live Set and follows the track if you move it. Reopening the Set puts each sequencer back on its track. Locks are saved when you change one, and whenever tracks are added, moved or deleted (the Set is modified then anyway).
- If the locked track is deleted, a drum sequencer goes back to its default track (Track 1 or 2), and the melodic sequencer locks to the selected track.

### Loop length, rate, pages and scales

This applies to both sequencers unless noted.

#### Pattern Settings (right column, button 3)

```
rows 1–4   32 steps     tap a step = the loop ends after it      track colour = in the loop
                                                                 dim red = notes past the end
row 5      step rate    1/4  1/4T  1/8  1/8T  1/16  1/16T  1/32  1/32T
                        light blue, the selected rate white
```

Below that, in the drum sequencer, row 6 is unused and rows 7–8 keep the drum pads (left) and the sound controls / repeat pads (right). In the melodic sequencer, rows 6–8 choose the root note and scale:

```
row 6       C#  D#      F#  G#  A#       root note, as a piano keyboard
row 7   C   D   E   F   G   A   B        (dim blue; the selected root bright blue)
row 8   Major  Minor  Dorian  Mixolydian  Lydian  Phrygian  Locrian  Whole Tone
        hold Shift: Half-whole Dim.  Whole-half Dim.  Minor Blues  Minor Pentatonic
                    Major Pentatonic  Harmonic Minor  Harmonic Major  Dorian #4
        (dim mint; the selected scale bright mint, or white while Scale mode is off)
```

#### Loop length = number of steps × step rate

- **Tapping a step** sets the loop to end after that step: the 1st step of row 1 = 1 step, the last step of row 4 = 32 steps. Live's clip loop changes to match, and it's what you see as the loop **Length** in Live's clip view (bars.beats.sixteenths).
- **Changing the rate keeps the number of steps**, as on the LPP MK3. The steps get longer or shorter, so the loop length in Live changes:

| Rate | One step | 16 steps in Live | 32 steps in Live | Steps per bar |
|---|---|---|---|---|
| 1/4 | 1 beat | 4.0.0 | 8.0.0 | 4 |
| 1/4T | 2/3 beat | 2.2.2 + | 5.1.1 + | 6 |
| 1/8 | 1/2 beat | 2.0.0 | 4.0.0 | 8 |
| 1/8T | 1/3 beat | 1.1.1 + | 2.2.2 + | 12 |
| 1/16 | 1/4 beat | 1.0.0 | 2.0.0 | 16 |
| 1/16T | 1/6 beat | 0.2.2 + | 1.1.1 + | 24 |
| 1/32 | 1/8 beat | 0.2.0 | 1.0.0 | 32 |
| 1/32T | 1/12 beat | 0.1.1 + | 0.2.2 + | 48 |

*("+" = plus a fraction of a sixteenth; Live shows it as extra digits.)*

- **Triplet rates** (1/4T, 1/8T, 1/16T, 1/32T) only fill whole bars with a multiple of the "steps per bar" above. For example, 1/8T with 24 steps is exactly 2 bars, but 32 steps is 2.2.2 +. If the length looks odd, check which rate is white in row 5.
- **Default:** 1/16, so 16 steps = 1 bar and 32 steps = 2 bars.
- **Loops longer than 32 steps:** Pattern Settings shows the 32 steps around the page you're on. Change page as described below.
- Every length change is written to Live's `Log.txt` as `Paunchpad loop: <what you pressed> -> loop <start>..<end> (<length> beats)`.

In the melodic sequencer you can also set the loop from the Steps view: hold one loop pad (bottom row) and press another to loop those pages.

#### Pages: following and staying on one

A page is 32 steps in the drum sequencer and 8 steps in the melodic sequencer.

- **While playing, the view follows the playhead** from page to page.
- **To stay on a page and edit it, choose it by hand.** The view then stays there while the loop keeps playing, and it never changes page while you're holding a pad.
  - **Melodic:** tap the page's **loop pad** (bottom row), or use **Left/Right**. The pinned page's loop pad **pulses white**. The pin stays when you stop and restart playback. **Tap the pinned page's pad again** to follow the playhead again.
  - **Drum:** **Shift + Left/Right**. To follow again, go to the page that's playing (Shift + Left/Right), or start playback again.

#### Scales, octaves and the blue row

**One key for all, or each its own.** By default the melodic sequencers share one key: Live's (`SHARED_KEY = True` in `Config.py`). Changing it in one (Pattern Settings) changes it for all of them. Live 12 keeps a key per clip and Live's key follows the clip shown, so opening another melodic sequencer (which shows its clip) used to bring that clip's old key back. The shared key is now kept in the Set: a key change on the clip shown (on the Launchpad or in Live's control bar) becomes the shared key, and when a melodic sequencer is shown with a different key, the shared key is put back on Live (and so on that clip). While a melodic sequencer is shown, clicking another clip in Live gets the shared key too. In **Pattern Settings, the pad at the right end of the black keys** switches: **green** = one key for all, **dim** = each melodic sequencer has its **own root and scale**, saved on its track. With own keys, changing the root or scale in one moves only its own playing clip, and Live's key is left as it is (a sequencer starts from Live's key the first time). The choice is saved in the Live Set; `SHARED_KEY` is the default for Sets that haven't chosen.

**Changing key moves the playing clips.** Changing the key also moves the notes of the clip **playing** on each melodic sequencer's track that shares it (all of them, or with own keys only that sequencer's) to the new key, so what you hear follows:
- A new **root** (same scale) moves every note by the interval, up or down whichever is nearer (at most 6 semitones): C major → D major = up a tone, C → B = down a semitone.
- A new **scale** moves notes by scale step: the 3rd stays the 3rd (C major → C minor: E → E♭, A → A♭; C, D, G stay). Notes outside the old scale keep their distance from the scale note below them. Between scales of different sizes (7 → 5 notes) steps are spread evenly.
- Clips that aren't playing are left alone; tapping the selected scale again (Scale mode off) doesn't transpose. Live's status bar says how many clips and notes moved, and Live's Undo puts them back.

Melodic sequencer only.

- **Scale and key come from Live 12:** in Live's top bar, the purple **Scale** button turns Scale mode on or off, and the two menus next to it choose the root note and the scale (for example "C" and "Major").
  - With Live's Scale mode **on**, the 7 note rows are 7 consecutive notes of that scale.
  - With it **off**, they're chromatic (one semitone per row).
  - Changing the scale in Live updates the grid immediately.
- **The row in the track colour is the root note.** Empty pads on rows whose note is the root are in the track colour, dimmed, so notes (full track colour) stand out on it. If the track colour is too dark to dim, the root row uses it and notes are shown brighter. At the start, that's the bottom note row (row 7), because the grid starts on the root from C3 up (C3 in the default C major). It's a horizontal row, one pitch across all 8 steps.
- **Up / Down:** move the grid by one octave (7 rows in a 7-note scale, 12 when chromatic).
- **Shift + Up / Down:** move by one scale note.
- **Changing one note's octave:** hold the note and press Up / Down (see the controls table).
- **Choosing them on the Launchpad:** in Pattern Settings (see above).
  - Tap a **piano key** to set the root note, and a **scale pad** to set the scale.
  - **35 scales**, 8 on the row at a time: **Left / Right** turn the page (Live's status bar lists the 8), **Shift** shows the next 8 while held. Pattern Settings opens on the page of the current scale. The order goes from the most used to the most exotic:
    1. Major, Minor, Dorian, Mixolydian, Lydian, Phrygian, Locrian, Harmonic Minor
    2. Melodic Minor, Harmonic Major, Phrygian Dominant, Minor Pentatonic, Major Pentatonic, Minor Blues, Dorian #4, Hungarian Minor
    3. Lydian Dominant, Lydian Augmented, Super Locrian, Whole Tone, Half-whole Dim., Whole-half Dim., 8-Tone Spanish, Bhairav
    4. Hirajoshi, In-Sen, Iwato, Kumoi, Pelog Selisir, Pelog Tembung, Messiaen 3, Messiaen 4
    5. Messiaen 5, Messiaen 6, Messiaen 7
  - **Tap the selected scale again** to turn Live's Scale mode off (chromatic rows), and again to turn it back on.
  - These set Live's own key and scale, so the menus in Live's top bar change too. Live's **status bar** (bottom of the window) shows what you set, for example `Paunchpad: root D - scale Dorian`.
  - The scales are Live 12's (`Live.Song.get_all_scales_ordered()`, as in Ableton's Launchkey MK4 script), with Live's names and intervals, in the order above (`SCALES` in `Melodic.py`); a scale Live adds that isn't in that list comes last. Note mode's settings show the first 16.
  - After a change, the grid moves to the new root in the same octave.
- **Seeing the octave:** Up/Down and Shift+Up/Down show the range the grid covers in Live's status bar, for example `Paunchpad: notes C3 - B3`.

## How it works

### Programmer mode
On load and whenever the MIDI ports change, the script waits 0.3 s, sends `F0 00 20 29 02 0E 0E 01 F7` (programmer mode), then redraws every LED, because switching modes clears the Launchpad's lights. On exit it sends `… 0E 0E 00 F7` to return the Launchpad to its standalone (Live) mode.

In programmer mode:
- Pads send notes **11–88** (bottom-left = 11) on channel 1. Every other button sends a CC:

  | Buttons | CCs |
  |---|---|
  | Shift | 90 |
  | ← → | 91–92 |
  | Session, Note, Chord, Custom, Sequencer, Projects | 93–98 |
  | ↑ ↓ | 80, 70 |
  | Clear, Duplicate, Quantise, Fixed Length, Play, Record | 60, 50, 40, 30, 20, 10 |
  | Record Arm … Stop Clip | 1–8 |
  | Track select | 101–108 |
  | Scene launch (top to bottom) | 89 … 19 |
- LEDs are set by sending the same note or CC, with the value = Novation palette colour. MIDI channel 1 = static, 2 = flashing, 3 = pulsing.

### Reusing Live's own Launchpad code
Rather than re-implementing session mode, Paunchpad builds on the classes Ableton ships for its own Launchpad Pro MK3 script (`Launchpad_Pro_MK3`, `novation`, `ableton.v2`). These include the session with its Shift/Clear/Duplicate/Quantise modifiers, the mixer channel strips, transport, fixed length, quantisation, device parameters and the colour skin. What it leaves out is the DAW-mode startup exchange and the hardware-fader messages, which don't exist in programmer mode. Button assignments are the same as the stock script's.

Components are wired together with **Layers**. When two components want the same button, the one added most recently gets it, and when it lets go the previous one takes over again. That's how the sequencer or the faders take the grid over from the session and hand it back without any manual clean-up.

### Grid faders (`Faders.py`)
Programmer mode has no hardware faders, so each column of 8 pads becomes a `ButtonFaderElement`. It is a v2 `CompoundElement` that owns its pads, so it only reacts and draws while a fader mode is active. It looks like a normal control to Live's mixer and device components (`connect_to` / `release_parameter` / `value`). Each pad has a fixed target value (see `VOLUME_STEPS`, `PAN_STEPS`, `LINEAR_STEPS`).

A press sets a glide target, and a 15 ms `Live.Base.Timer` (created on the first glide) moves the parameter towards it at a speed set by the press velocity (`SOFTEST_SWEEP_TIME`, `HARDEST_SWEEP_TIME`, exponential in between; `DEVICE_SOFTEST_SWEEP_TIME` for the Device faders; `VELOCITY_SENSITIVE = False` makes presses jump). Micro values are `MICRO_STEPS` evenly spaced values between a pad and its neighbour towards the rest position (the pad below, or the pad nearer the centre for pan). A repeated press only counts as a repeat while the fader still holds, or is still gliding to, the value that pad last set, so moving the parameter in Live starts again from the pad's full value. Partial pads use `dimmed()`: the nearest palette colour to the pad colour at 30% brightness.

### Sends (`Mixer.py`)
The stock mixer waits for a hardware-fader message before switching sends. Paunchpad's mixer switches as soon as a scene button is pressed, and colours those buttons by return track.

### Sequencer (`Sequencer.py`)
- **Notes** are read and written with Live 12's note API: `get_notes_extended`, `add_new_notes`, `remove_notes_by_id`, `apply_note_modifications`. That includes per-note `probability`.
- **Steps** are positions from the clip's `loop_start`, spaced by the sync rate (default 1/16). The number of steps comes from the loop length, and the view shows 32 at a time (one page).
- **Playhead** follows the clip's `playing_position`.
- **Play area sound:**
  - In record mode, each play-area pad is a `PlayableControl` in *playable and listenable* mode. Live's MIDI map translates the pad's note to the drum note on **channel 14** and passes it to the track, and the script also gets a copy to record the sound.
  - With Record off, the pads are *listenable* only: no translation, so they don't reach the track and only select.
  - The separate channel matters. On channel 1, a translated drum note (for example 52) would clash with the pad that really sends note 52, and Live would send that pad's presses to the wrong place.
  - While a drum sequencer is shown, its track gets Live's hidden arm (`implicit_arm`, like Push; Live shows it as a dimmer red arm button) so it hears the pads that sound: the hit pad always, the drum pads in record mode. It's removed when you leave, and a track armed by hand is left alone. The track's Monitor should be on Auto. A real arm was tried briefly (`22bb86a`) and reverted: the hidden arm works, the silent repeats had other causes (below). Like Ableton's own auto-arm, if something clears the implicit arm while the sequencer is shown, it's set again (from a task, since Live doesn't allow changes from inside a notification), and Log.txt says so.
  - Live sends the Launchpad's notes to *every* armed track listening to it, so the repeats (and recorded hits) also played on other armed tracks. While a drum sequencer is shown, it disarms the other armed MIDI tracks whose input is All Ins or the Launchpad, and re-arms them when you leave (or when the script shuts down). Tracks on another input are left alone, and nothing is disarmed while Live's Record is on. A track you arm yourself while in the sequencer will hear the pads.
- **Sound controls (`ParameterControl.py`):**
  - Each held control pad runs a `ParameterRamp`. A press moves the parameter by `speed × 0.03 s` straight away, then keeps moving it at `speed` (fraction of the range per second) while held. Speed goes exponentially from 0.04/s (velocity 1) to 1/s (velocity 127) on the drum sequencer's sound controls (`SOUND_CONTROL_MAX_SPEED`), 0.6/s in Custom mode (`MAX_SPEED`), so soft hits give fine control and hard hits move fast. Live's regular script updates only come every ~100 ms, which felt steppy, so held pads are driven by a 15 ms `Live.Base.Timer` (the same timer Ableton's Push 2 and Move scripts use), and even the hardest hit moves at most 1.5% per tick. Change `MIN_SPEED`, `MAX_SPEED`, `SOUND_CONTROL_MAX_SPEED` and `TAP_TIME` in `ParameterControl.py` to adjust the feel. Stepped (quantized) parameters move one value per press and repeat every 0.4–0.05 s while held.
  - The parameters are Live's "best of" bank for the device (`_Generic.Devices.best_of_parameter_bank`), the same 8 a generic controller gets under the blue hand. Devices without a definition use their first parameters, as do devices whose bank names aren't found (for example renamed Drum Rack macros).
  - The target is the selected pad's chain device, looked up directly. Setting `song.appointed_device` isn't enough on its own: Live's device tracking keeps the blue hand on a Drum Rack with macro mappings.
- **Selected-step flash:** the Launchpad's own flashing is slow and restarts whenever a pad is resent, so the selected step is flashed by the script from a 125 ms `Live.Base.Timer` that runs only in the slider views.
- **Note refresh:** after every edit the script re-reads the pattern's notes itself instead of waiting for Live's notes notification, so the slider and steps update immediately.
- **LED updates:** a pad is only sent a colour when its colour changes. Resending a flashing or pulsing colour restarts the animation, so a selected step used to stop flashing whenever the playhead moved. The animated colours are cached objects, so the same colour is recognised as unchanged.
- **Note Repeat on/off:** a pad's note reaches the track at the same moment the script hears the press, so turning Live's Note Repeat on at that moment was a race, and the first hits often didn't repeat. Now it's latched by the rate pads before you play (see *Note repeat pads* below).
- **Repeat velocity:** repeats keep the velocity of the first hit. Live's Note Repeat can hand the velocity over to the pad's pressure (`aftertouch_ramp_start` / `aftertouch_ramp_length`, as Move does), and an earlier version did (150 / 150 ms). But the repeat pads' notes are translated to the drum note, and Live's script API can't translate the pad's pressure with them, so Live saw no pressure and repeated at velocity 0: only the first hit was heard. Live keeps these settings for the whole session, so the script now pushes the handover to 10 minutes (`AFTERTOUCH_RAMP_START` in `Sequencer.py`). The first repeat after loading logs Note Repeat's attributes to Log.txt.
- **Throw pads:** they set the selected pad's chain send (`chain.mixer_device.sends[i]`, which feeds the Drum Rack's return chain `i`). The value before the throw (or latch) is remembered with the send parameter itself, so it's restored correctly even if you select another sound in between. Latched pads flash from the same 125 ms `Live.Base.Timer` as the selected step (`SELECT_FLASH_MS`), alternating the return colour and off, because the Launchpad's own pulse is slow.
- **Note repeat pads:** the hit pad is a *playable and listenable* pad translated to the selected sound's note on its own channel (10); changing the selected sound retargets it. The three rate pads are silent switches latching Live's Note Repeat (`c_instance.note_repeat`, as Push does) at 1/3, 0.25 or 0.125 beats while the drum sequencer is shown. Switching Note Repeat on from the same press that should repeat doesn't work (the note reaches Live first), and keeping it on all the time holds single hits back to the repeat grid; a very fast idle rate with silenced repeats was tried and buzzed. Hence the latch.
- **Pad feedback:** each time the playhead moves to a new step, the script works out which sounds are playing (notes that started on that step or earlier and are still within their gate length) and lights their pads green.
- **Leaving the sequencer** returns every pad to its programmer-mode note.

### LFOs (`Lfo.py`)
- `LfoModeComponent` subclasses the Custom mode component, so the gestures, rows, columns, linking and saving are shared. Its `_target()` returns a pad's depth (or rate, in the rate view) instead of the linked control, and the Custom mode's hooks (`_on_quantize_tapped`, `_on_pad_released`, `_save_page_extra` / `_load_page_extra`, `DATA_KEY`) add the rest.
- A 30 ms `Live.Base.Timer` always runs: it advances each LFO's phase (period `25 × (4/25)^(rate/127)` s) and sets its control. For each modulated control it keeps the *base* (the place it swings around) and the *last* value it set; a value that differs from *last* was moved by hand or automation and becomes the new base. Depth 0, unlinking or closing puts the base back.
- **Shapes** are functions of the phase (`wave()`); sample & hold and drift draw a new random value 4 times a cycle (`RANDOM_STEPS`).
- **dB:** for mixer volumes and sends (`is_mixer_gain`), a `DbCurve` samples Live's own display (`str_for_value`, 256 points) to convert value ↔ dB both ways; `db_swing()` applies the swing and the ceiling. Other controls swing `LFO_SWING_PERCENT` % of `base − min`.
- **Shared controls:** the script gives Custom mode `centre_for()`, which wraps a linked control in a `Centre`: reading or writing it reads or writes the LFO's base while an LFO moves that control, the control itself otherwise.
- **Pads** are drawn with the Custom mode's RGB SysEx; their level is multiplied by the wave (down to `PULSE_FLOOR`). The bottom row is one `ButtonMatrixElement` (`mixer_mode_buttons`) in LFO mode's layer, grabbed over the mixer modes while LFO mode is shown.

---

## Project layout

| File | Contents |
|---|---|
| `__init__.py` | Entry point Live calls (`create_instance`) |
| `Paunchpad.py` | The control surface: programmer-mode handshake, creates and wires all components and modes |
| `NoteMode.py` | Note mode (Shift + Note): chromatic / scale / drum layouts for the selected track, settings page |
| `Custom.py` | Custom mode (Shift + Custom): 8 pages, page 1 = 64 slider pads, links to Live controls, saved in the Set |
| `Automation.py` | Recording sound controls and throws into the pattern clip as automation; the rainbow LFO for automated pads |
| `Lfo.py` | LFO mode (Shift + Sequencer): 64 slow LFOs on Live controls, depth and rate views, shapes on the bottom row |
| `Config.py` | **Settings:** which mode each top-row button opens (press / Shift + press), and each sequencer's start track |
| `TopRow.py` | Reads `Config.py`: checks it, explains mistakes in Log.txt, and lists the modes to build |
| `ActionLog.py` | Writes everything you play in Log.txt, to caption videos afterwards: presses, status bar, mutes, clips, loops, key, sends, notes (`LOG_ACTIONS` in `Config.py`) |
| `TrackLocks.py` | Saves each sequencer's track lock in the Live Set (a tag on the locked track) |
| `Elements.py` | Programmer-mode button map, Shift combinations, grid fader columns |
| `Faders.py` | `ButtonFaderElement`: a column of pads used as a fader |
| `Mixer.py` | Mixer with send selection on the scene buttons |
| `Sequencer.py` | `DrumSequencerComponent`: the drum step sequencer and sound controls |
| `ParameterControl.py` | `ParameterRamp`: velocity-sensitive decrease/increase of a parameter while a pad is held |
| `Melodic.py` | `MelodicSequencerComponent`: the Push-style melodic step sequencer |
| `Generator.py` | Generated patterns (Shift + pad): drum roles from pad names, rhythm characters and their maps, bass and melody pitches. No Live objects |
| `Session.py` | The stock session, with Shift + clip pad handing the slot (and the hit's velocity, and how long it was held or a double press) to the generator |
| `tools/preview_generator.py` | Prints generated patterns as text |
| `Skin.py` | Stock Launchpad Pro MK3 colours plus Paunchpad's mode-button colours |
| `tests/` | Offline test harness (see below) |

**Modes:**
- *Main modes*: `session`, then `note` / `chord` (drum sequencers) and `custom` / `sequencer` / `projects` (melodic sequencers), on the top-row buttons. `DRUM_SEQUENCERS` / `MELODIC_SEQUENCERS` in `Paunchpad.py` set which button opens which sequencer and its default track.
- *Session modes*: `launch` / `overview`, on the Session button held.
- *Mixer modes*: `track_select`, `arm`, `mute`, `solo`, `stop`, `volume`, `pan`, `sends`, `device`, on the bottom row.

---

## Testing

`tests/` runs the script outside Live, against Live's real framework, which it loads from the app bundle. It uses a mocked Live Set and a simulated copy of Live's MIDI map (including note translation), then checks both Live state and the LEDs sent to the device. **1083 checks** in ten files:

| File | Covers | Checks |
|---|---|---|
| `test_session.py` | Session mode: clip and scene launch, navigation, overview, track select, Record Arm / Mute / Solo / Stop Clip, Volume / Pan / Sends / Device faders (velocity glide, micro values), transport, Shift functions, playing clips flashing in their colour | 102 |
| `test_sequencer.py` | Drum sequencer: steps, pages, patterns, Pattern Settings, Velocity / Probability / Mutation / Micro Steps views, sound controls, note repeat, throw pads, mute, record mode, the hidden arm and other armed tracks, recording automation (touch, throws, Clear, hand moves, Duplicate, rainbow), drum pads blinking yellow while their sound sends to an effect (white / yellow when selected), Clear + drum pad in record mode recording nothing back, steps tapped again after Clear + pad starting fresh | 317 |
| `test_melodic.py` | Melodic sequencer: notes and lengths, pages (follow / pin, double-tap, loop any page, switching at the end of the playing page), Duplicate / Clear / Shift (randomise) + page, Pattern Settings (loop, rate, root, scale), octaves, Shift not left stuck, notes on root rows in white, root rows dimmer | 216 |
| `test_live_setup.py` | The five sequencers together: one track each, track locks (saved in the Set, moving tracks), selecting a track to relock, following the playing clip, a key change moving the playing clips' notes (and back, without drifting an octave), the shared key kept across clips with their own key | 88 |
| `test_config.py` | `Config.py`: both formats (one line per button, and (press, Shift) pairs), modes moved between buttons and Shift slots, a new sequencer, start tracks, a button left empty, mistakes skipped and logged, a broken config, the shipped layout (one button per track, ◀ ▶ as mode buttons, the arrows' jobs on Shift + ◀ ▶, sequencers fixed on their tracks), no mode on Shift + ◀ ▶, Config.py read again on each reload | 30 |
| `test_lfo.py` | LFO mode: linking (hold Quantise), depth and rate views (tap Quantise), the swing around the control (in dB with a ceiling for volumes and sends, 15 % for others), LFO pads using their Custom pad's control, a Custom pad on the same control moving the centre, Duplicate + Quantise copying Custom mode's links, hand moves, Shift = off, rows / columns / arrows / Duplicate in both views, Custom mode's colours, pads following the wave, the 8 shapes on the bottom row (random per LFO), Shift + bottom row, running in other modes, saving | 72 |
| `test_custom.py` | Custom mode: slider pads, rows and columns, Up / Down, Shift / Clear / Duplicate, links to Live controls (volume, device, Drum Rack chain sends), track colours, RGB lighting, saving in the Set, the bottom row, entering from fader modes, Shift + Note from Custom mode, Up/Down on the selected row | 78 |
| `test_generator.py` | Generated patterns: pad names to roles, every role and length, four on the floor most often, several characters, harder = more notes and louder, ghosts, no two snares / claps / rims on a step, cycles drifting, bass on the root, the degrees used, halves repeating only sometimes; on the Launchpad: Shift + drum pad, `None`, Shift + page pad, Shift + clip pad on drum, bass and other tracks; kicks across two drum tracks, no arpeggios, Scale mode off, the bass register, bass lines light on the beats, 'wild', drum clips on Drum Rack tracks without a sequencer, a drum sequencer on a synth track, one kick in the Set, kit size (2 to 4 sounds), shift register density, sparse rimshots, hypnotic bass mix, busy basses on hard hits, rare crashes, MIDI tracks without a sequencer (name, `TRACK_GENERATORS`, a 'random' sequencer left alone), minor keys staying minor, key changes moving every melody (never the drums), the clip's length from how long Shift + clip pad is held, double presses (one pattern, odd lengths, whole beats with a kick), the held pad's colour, harder = 1.5x+ the notes, few chances (under 16%), ghosts mostly sure | 114 |
| `test_track_buttons.py` | The buttons below the pads opening the sequencers (shipped layout): Session (one press selects and opens; Shift + button only selects), from a sequencer, tracks without one, Record Arm / Mute / Volume modes, Note and Custom modes left alone, the colours, Device mode (plain arrows move between devices, the buttons still open sequencers, Shift + button stays), Shift not left "held" in a sequencer left with Shift down | 32 |
| `test_note_mode.py` | Note mode: chromatic / scale layouts, overlap and sequential, colours, arrows, settings page, Drum layout, the selected track and its arm | 34 |

Run them all from `tests/`:

```
cd tests
for t in test_*.py; do echo "== $t"; /opt/local/bin/python3.11 "$t" | grep -E "FAIL|^passed|violations"; done
```

Each file prints `PASS` / `FAIL` per check, then `passed N/M`, the number of warnings or errors logged, and `notification violations: 0`. Like Live, the mock refuses changes to the Set made from inside a notification ("Changes cannot be triggered by notifications": arm, mute, parameter values, loops…; view changes such as selection are allowed), and that last line counts any it caught.

Helper files:

| File | Role |
|---|---|
| `env.py` | Finds Live's bundled framework (`LIVE_APP`) and puts it and the stubs on the path |
| `stubs/Live.py` | Stand-in for Live's C++ `Live` module (MIDI map, timers, enums) |
| `mock_live.py` | The mocked Live Set: song, tracks, clips and notes, devices, Drum Racks, mixer, view |
| `harness.py` | Builds a Paunchpad instance on a mocked Set, simulates Live's MIDI map, `press` / `release` / `tap` (with a fake clock), `tick` for tasks, and reads the LEDs back from the MIDI sent |

Needs Python 3.11, because Live 12 ships its scripts as 3.11 bytecode. Set `LIVE_APP` if Live isn't in `/Applications/Ableton Live 12 Suite.app`. The tests don't replace trying it on the device: real timing, audio and the Launchpad itself only happen in Live.

---

## Recording a whole set: Paunchpad Recorder

Live's Record buttons stop and start the recording on **every** armed track: turning Session Record off (the Launchpad's Record in the melodic sequencer, for instance) cut a set recording on a track taking the master into pieces. `devices/Paunchpad Recorder.amxd` is a Max for Live audio effect that records its track's audio to a file, **independently of Live's recording** (Session / Arrangement Record, Automation Arm, the transport):

- Put it on the track that takes the master (Audio From: Resampling or Master). **Don't arm it** (then Live's Record buttons never touch it), set Monitor to **In** so the device hears its input, and set **Audio To: Sends Only**, so the track doesn't play the master back into itself (feedback).
- The device shows the file being written and **how long it has been recording** (`Recording for 00:12:34`, every second; the last duration stays after STOP).
- **AUTO** (on by default, saved with the Set): pressing Play in Live starts a new recording, stopping the transport ends it. **REC** / **STOP** work by hand too; Play while already recording keeps the same file. AUTO off: only REC / STOP.
- It writes `~/Music/Paunchpad Recordings/Paunchpad set YYYY-MM-DD HHhMMmSSs.aif` (24-bit), a new file each time; the device shows the file being written. The sound passes through unchanged.
- The button isn't saved with the Set (reopening a Set never starts a recording) and can't be automated.
- The device is plugin~ → plugout~ and sfrecord~ 2, driven by a short script, `devices/paunchpad_recorder.js` (when to record, the file name, what's shown, AUTO through the Live API's `is_playing`). It prints every step to the Max console (`Paunchpad Recorder: ready…`, `opening…`, `recording`, `stopped, saved…`).
- Built by `tools/make_recorder_amxd.py`, which installs the device and its script in *User Library > Presets > Audio Effects > Max Audio Effect* (the script also in `~/Documents/Max 9/Library`, which Max always searches). Tested in Live 12.4.6 (Max 9.1.5): AUTO recording on Play works.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Launchpad dark or not responding | Control Surface input/output must be the **LPProMK3 MIDI** port, not DAW |
| Pad pressure (aftertouch) reaches armed tracks | Pad presses themselves are handled by the script, but aftertouch passes through. Turn aftertouch off in the Launchpad's settings, or set other tracks' MIDI input to something other than the Launchpad |
| Play area silent in the sequencer | Pads only sound with **Record on** (with Record off they just select; the orange repeat pads always sound). Turn Track ✔ on for the LPProMK3 MIDI input. The drum track must be a MIDI track with an instrument, its input on All Ins (or the Launchpad) and All Channels, and Monitor on Auto |
| Orange pads play the sound once but don't repeat | Tap a rate pad (1/8T, 1/16, 1/32) first so it's lit white, then hold the hit pad. If it still doesn't repeat, reload the script (Control Surface → None → Paunchpad) to get the current version |
| Sounds are late | Use wired audio output and a small buffer; Bluetooth adds about 200 ms |
| A change doesn't show up after reloading | Check the `Paunchpad: loaded (files modified …)` line in Log.txt. After a change to `__init__.py`, restart Live once |
| Launchpad behaves erratically | Make sure no other control surface slot uses the Launchpad (for example the stock *Launchpad_Pro_MK3* on the DAW port): it switches the device out of programmer mode |
| Loop length looks wrong after Pattern Settings | Each change is logged as `Paunchpad loop: … -> loop start..end (length beats)` in Log.txt, with the step and rate that caused it. A triplet rate (1/4T … 1/32T) gives lengths that aren't whole sixteenths |
| No playhead | The pattern clip has to be playing: press Play in the sequencer, or launch the clip |
| LFO mode: a pad doesn't move its control | The pad needs a link (Quantise + pad) and some depth (depth view). Pads with depth 0 are still |
| LFO mode: Duplicate + Quantise says 0 pads | No Custom mode pad is linked yet (Shift + Custom, then Quantise + pad), or the script was reloaded before those links were saved (they're saved about a second after linking) |
| LFO mode: long undo history, or automation fighting the LFO | The LFOs set values every 30 ms; turn an LFO off (Shift + pad) on controls with recorded automation |
| LFO mode: a volume's swing looks wrong | The dB conversion reads Live's own display; Log.txt says `Paunchpad LFO: … is not in dB` when it can't, and the control then swings `LFO_SWING_PERCENT` % |

---

## Bugs and ideas

- **Found a bug?** [Open an issue](https://github.com/Pablo-Arias/Paunchpad/issues) on GitHub. Say what you pressed, what you expected and what happened, your system and Live version, and attach Live's `Log.txt` if you can (`~/Library/Preferences/Ableton/Live 12.x/Log.txt` on a Mac): Paunchpad writes what it does there.
- **Fixed it yourself, or added something?** Pull requests are welcome. Run the offline tests first (see [Testing](#testing)) and say what you tried on the device.
- **An idea or a question?** Open an issue too.

## Thanks and inspirations

- **[Launchpad95](https://github.com/w0ts/Launchpad95)** and its community. I played with these scripts on an original Launchpad for years, and they shaped how I play live: step sequencing straight into Live, drum sounds muted from the pads, everything from one grid. Thank you to everyone who wrote and kept them going over the years. Paunchpad doesn't contain Launchpad95 code: it's a new script for the Pro MK3, but the ideas behind it come from there.
- **Novation**, for the Launchpad Pro MK3 and its documented programmer mode, which lets anyone build on it. The drum sequencer is laid out like the Pro MK3's built-in sequencer, Note mode follows its own, and the Sequential layout comes from Novation's Circuit.
- **Ableton**, for Push (the melodic sequencers are Push-style, and the drum tracks get Live's hidden arm the way Push does it) and for the Launchpad Pro MK3 script that ships with Live: Paunchpad's Session mode is built on its components.

## License

Paunchpad is free and open source, under the [MIT License](LICENSE): you can use it, change it and share it, as long as you keep the copyright notice.

Paunchpad runs on top of the remote-script framework that comes with Ableton Live (`ableton.v2`, `novation`, `Launchpad_Pro_MK3`). That framework belongs to Ableton and isn't included here: Paunchpad only uses the copy already installed with Live. Paunchpad isn't affiliated with, or endorsed by, Novation or Ableton. Launchpad and Push are trademarks of their owners.

---

## History

| Commit | Change |
|---|---|
| `e7094ca` | Original script (wrong button IDs, crashing faders, LEDs not redrawn) |
| `f08d6ff` | Session mode rebuilt on the stock Launchpad Pro MK3 components, correct programmer-mode IDs, grid faders |
| `59f660d` | Drum step sequencer for Track 1, offline test harness |
| `497e79a` | Play launches the pattern; only the selected sound's steps shown; empty pads unlit |
| `988132c` | Follows Live loop changes; pages; Record toggles record/select mode |
| `22e0c9c` | Play-area notes on channel 9 (fixed the dead 4th step row) |
| `df541dc` | README |
| `843cfcc` | Pads light while the pattern plays them; with Record off, pads are silent and select only |
| `7cdcb51` | Bottom-right 4×4 = sound controls for the selected sound's blue-hand parameters; drum pads reduced to the bottom-left 4×4 |
| `0851d3d` | Sound controls target the selected sound's device directly (they were dark with macro-mapped library kits) |
| `216fbc7` | Reselecting the control surface reloads the script's files; the load line in Log.txt shows which version is running |
| `f1b0fdc` | Finer sound controls: slower ramps (3–50 s full range) and smaller taps |
| `7cf453e` | Velocity/Probability per sound and per step, with an 8-pad slider on the lower-left 4×4 |
| `ec72ac6` | Smoother, faster sound controls: 15 ms timer, sweeps 1.7–25 s |
| `33ba18a` | Selected step flashes reliably (no resends); Velocity/Probability slider moved to the lower-right, below the sound controls |
| `87d7664` | Session button always returns to the clips (leaves grid fader modes) |
| `ba4ecd6` | Selected step flashes quickly (script timer); slider re-reads notes after edits and follows the selected step |
| `c84fe79` | Mutation view (Live 12 velocity range); velocity slider in the track colour |
| `b962440` | Selecting a sound shows its device in Live's device view |
| `b594ac2` | Mute sounds with Print to Clip + pad; muted pads red, still light when played |
| `f6444c1` | Tapping Print to Clip mutes/unmutes the selected sound |
| `26eec4e` | Orange note-repeat pads for the selected sound: 1/8, 1/8T, 1/16, 1/32 |
| `9fea436` | Track 1 armed for the whole sequencer session, so the repeat pads are heard with Record off |
| `e458c72` | Muted sounds: dim red, flash bright red (never green), red steps |
| `09e9c30` | Push-style melodic step sequencer on the Projects button |
| `c1361db` | Fix crash at load: no listener for Song.View.highlighted_clip_slot in Live; follow detail clip + poll. Mock Song.View now only allows Live's real listeners |
| `7f6230a` | `__init__.py` unloads all package modules on load (new files like Melodic.py were never reloaded) |
| `a860b3f` | Melodic sequencer: Patterns / Steps / Pattern Settings on the right column, as in the drum sequencer |
| `7b980a3` | Choosing a page by hand pins the view (both sequencers); the playing page or a new playback follows again |
| `1cc096e` | Pattern Settings: rate row light blue (was peach like the steps), loop changes go through one helper and are logged |
| `9475213` | README: loop length / rate table, pages (follow and pin), scales, octaves and the blue root row |
| `1d09499` | Melodic Pattern Settings: root note (piano) and scale (16 Novation scales) on the Launchpad, shown in Live's status bar; note range shown on Up/Down |
| `611ffd3` | Track lock: each sequencer keeps its own track; set by selecting a MIDI track while it's shown |
| `60684cd` | Repeat velocity follows pad pressure (Live's Note Repeat aftertouch ramp) |
| `109ecfc` | Fix notes stretching / not removable: a pad's release now ends the cell it pressed, and the view never changes page under a held pad |
| `86323d7` | Melodic: Up/Down = octave (Shift = note), hold a note + Up/Down moves it, tap a loop pad pins the page (tap again to follow) |
| `1865dcf` | Throw pads: hold to send the selected sound to Drum Rack return chain 1–4 (Shift = latch) |
| `4d6af7a` | Melodic: Duplicate + loop pads copies a page, Clear + loop pad erases one |
| `3cc0b70` | Drum: Micro Steps view (6 positions per step, per sound); Shift + Micro Steps resets all sends |
| `fe7eb7b` | Live setup: two drum sequencers (Note, Chord) and three melodic sequencers (Custom, Sequencer, Projects), each with its own default track |
| `1cae505` | Faders: velocity-sensitive glide and 4 micro values per pad, as on the Launchpad X / Pro MK3 |
| `c91f9a1` | Drum: repeats and recorded hits only reach the sequencer's track (other armed Launchpad tracks are disarmed while it's shown) |
| `8b236a4` | Melodic: double-tap a loop pad to loop 1 bar |
| `8f48787` | Melodic: root-note rows in the track colour |
| `1a69481` | Sequencers follow the clip playing on their locked track |
| `981daf0` | Each sequencer's track lock is saved in the Live Set |
| `22bb86a` | Drum: the sequencer's track is armed for real (implicit arm didn't let the repeat pads be heard) |
| `16f72f6` | Drum: back to implicit arm (reverts the real arm), set again if cleared; repeat pads log arm diagnostics |
| `4aebd52` | Drum: repeats keep the strike velocity (the pressure handover made repeats silent) |
| `83a9287` | Drum: Note Repeat stays on in the sequencer (Record off) so the first hit repeats |
| `c865957` | Drum: latched throw pads flash fast; tapping one (no Shift needed) turns it off |
| `0d49f7f` | Melodic: double-tap a loop pad loops only that page (was: its bar) |
| `5d7f296` | Melodic: loop row shows the whole clip, so any page can be looped |
| `8a0eae2` | Melodic: Shift + loop pad randomises that page (density from velocity) |
| `a2275f8` | Melodic: randomise note count follows velocity on a curve (soft = 1 note, hard = 8) |
| `f5970bf` | Melodic: Duplicate / Clear + page pads work on any page of the clip, inside or outside the loop |
| `4cac554` | Melodic: a new loop takes over at the end of the playing page |
| `82e341b` | Custom mode (Shift + Custom): 8 pages, page 1 = 64 slider pads, Quantise + pad links a pad to a Live control |
| `83677c4` | Custom mode: linked pads in their track's colour (sends: return track); scene buttons tap = jump, hold = slow |
| `9ea49a8` | Custom mode: linked pads in the colour of the track the control is on (sends too) |
| `bbca157` | Custom mode: scene button tap no longer jumps the row to max |
| `ba9db6e` | Custom mode: buttons below the pads control columns; the bottom row works straight from Custom mode |
| `a88aff0` | Melodic: fix Shift staying "held" after Shift + Custom (page taps kept randomising) |
| `a3fb57c` | Custom mode: pads lit with exact RGB, same hue at every value |
| `a71c0dd` | Custom mode: buttons below the pads no longer select tracks after coming from a fader mode |
| `5e2c41c` | Sequencers stay on their track when tracks are moved; locks saved when tracks change |
| `90dc213` | Drum: selecting a track relocks reliably (the arm no longer changes inside Live's notification) |
| `545e3ff` | Note mode (Shift + Note): chromatic / scale / drum layouts for the selected track, settings with Shift + Note |
| `e4844b2` | Melodic: changing key or scale moves the playing clips' notes to it |
| `732086d` | Key change moves every melodic sequencer's playing clip, including ones not opened since loading |
| `8abb1a9` | `Config.py`: any mode on any top-row button (press or Shift), extra sequencers; fixes Shift + Note from Custom mode |
| `ad842c2` | Melodic: after a root change the grid stays with the notes (no octave jump) |
| `0c40010` | Scale pads read the current scale by name, so every change transposes (not only the first) |
| `70401da` | Custom mode: Up / Down move the last selected scene row (lit brighter) |
| `030f4b8` | Melodic: arrows light for notes above / below, the rows jump to a clip's notes, off-scale notes are flagged |
| `295ddff` | Drum: record sound controls and throws as clip automation (Shift + Record); Clear, hand moves, Duplicate; rainbow for automated pads |
| `16e9c4a` | LFO mode (Shift + Chord): 64 slow LFOs (25 s to 4 s) on Live controls; tap Quantise for the rate view |
| `bc182b0` | LFO mode: 8 shapes on the bottom row (random = one per LFO); pads follow their LFO's wave, in Custom mode's colours |
| `733a95d` | LFO mode: volumes / sends swing ±10 dB under a −10 dB ceiling, others ±15 % (Config.py); Custom pad on the same control moves the LFO's centre |
| `2daab53` | LFO mode: Duplicate + Quantise copies Custom mode's links |
| `b92a4b9` | LFO mode on Shift + Sequencer (was Shift + Chord); a status-bar message when it opens |
| `b999a94` | Melodic: long notes need a 0.3 s hold, so fast programming no longer stretches notes |
| `27ebdf2` | LFO mode: Duplicate + Quantise works whichever button is let go first |
| `adf49e7` | LFO mode: pads use their Custom mode pad's control automatically |
| `39f5c10` | Custom / LFO: status bar shows what each gesture changes; Quantise always lit in LFO mode |
| `2e7c940` | Custom mode: LED redraws batched (64 running LFOs overloaded Live while Custom mode was shown) |
| `6baf27e` | Drum: recording automation opens the envelope in Live's clip view; status bar says what's recorded or why not |
| `dffdaa8` | Drum: recorded automation plays back right after you let go (re-enabled, not left overridden) |
| `cc2b580` | Drum: long steps need a 0.3 s hold, so fast programming no longer makes long steps |
| `08af3d1` | Drum: velocity accents (Velocity + drum pad: off-beats; twice: down-beats), up to +20% with the hit |
| `dc98b70` | Drum velocity accents: ±10% both ways, depth in `Config.py`, double tap within 0.6 s, no drift |
| `6c88c1a` | Melodic: Velocity / Probability / Mutation views and page gestures; notes that may not play pulse |
| `a42bd37` | Melodic: Velocity + page = velocity accents, Mutation + page = ranges on the accents; gestures don't change the view |
| `780ff7c` | Melodic: Micro Steps view |
| `6938461` | Melodic: shared key (default) or each sequencer its own; `SHARED_KEY` and a Pattern Settings pad |
| `0e00eb2` | Drum: Velocity + drum pad keeps the view; view buttons open on release |
| `e616a16` | Pattern Settings loop pads in the track colour; velocity accents ±17% by default |
| `84a204d` | Melodic: Velocity / Probability / Mutation sliders and page gestures fixed in Live (note vector, not a list) |
| `486edb8` | Melodic: arrow + page pad transposes the page; accents get a per-note random part |
| `6856a07` | Custom / LFO: column buttons select their column too; Up / Down move the selected row or column |
| `5ed3791` | Melodic: all 35 scales, modes first, Left / Right turn the scale page |
| `d39feb7` | LFO mode: ±15 dB swing by default |
| `bfe48a5` | Duplicate + Quantise copies links both ways (Custom mode ← LFO mode too) |
| `98eed09` | Sends page: Shift + scene button resets that send on the tracks shown |
