import logging
import harness as H, mock_live as M
from novation.colors import Rgb
from harness import tap, press, release

class Collect(logging.Handler):
    records = []
    def emit(self, r): self.records.append(self.format(r))
h = Collect(); h.setLevel(logging.WARNING); logging.getLogger().addHandler(h)
results = []
def check(name, cond, detail=''):
    results.append(bool(cond)); print('%s %-60s %s' % ('PASS' if cond else 'FAIL', name, detail))

cs, song, c = H.make()
led = H.Led(c)
def pad(row, col): return (8 - row) * 10 + col + 1
def cell(row, col): return led.get('note', pad(row, col)).get(0)
T2 = song.tracks[2]
slot = T2.clip_slots[3]
song.view.selected_track = T2
song.view.highlighted_clip_slot = slot
mel = cs._melodic
def poll():
    for _ in range(4):
        cs._task_group.update(0.1)
track_color = None

tap(cs, 'cc', 96)
check('Projects -> melodic sequencer', cs._main_modes.selected_mode == 'custom', cs._main_modes.selected_mode)
check('Custom LED on, other mode buttons dim', [led.get('cc', cc).get(0) for cc in (96, 93, 94, 95, 97, 98)] == [3, 1, 1, 1, 1, 1], [led.get('cc', cc).get(0) for cc in (96, 93, 94, 95, 97, 98)])
check('rows = C major from C3 (bottom) up', mel._row_pitches() == [60, 62, 64, 65, 67, 69, 71], mel._row_pitches())
from Paunchpad.Faders import dimmed, brightened
NOTE, ROOT = mel._note_and_root_colors(mel._track_color())
check('root row (bottom note row) in the track colour', [cell(6, cc) for cc in range(8)] == [ROOT] * 8, (ROOT, [cell(6, cc) for cc in range(8)]))
check('track colour too dark to dim (%d): root = track colour, notes brightened' % mel._track_color(),
      ROOT == mel._track_color() and NOTE == brightened(ROOT) and NOTE != ROOT, (NOTE, ROOT))
from Paunchpad.Melodic import ROOT_ROW_BRIGHTNESS
check('bright track colour (5): root = dimmed to 20%, notes = track colour',
      mel._note_and_root_colors(5) == (5, dimmed(5, ROOT_ROW_BRIGHTNESS)) and dimmed(5, ROOT_ROW_BRIGHTNESS) not in (5, dimmed(5)),
      mel._note_and_root_colors(5))
check('...a note on its root row: white', mel._root_note_color(5) == 3, mel._root_note_color(5))
check('...on a white track: aqua', mel._root_note_color(3) == mel._root_note_color(brightened(3)) != 3)
check('other rows unlit', all(cell(r, cc) == 0 for r in range(6) for cc in range(8)))
check('loop row: 1 bar at 1/16 = 2 pages (shown white, other dim)', [cell(7, cc) for cc in range(8)] == [3, 1] + [0] * 6, [cell(7, cc) for cc in range(8)])
check('right column: Steps selected; Patterns, Settings, Velocity, Probability, Mutation, Micro Steps available; 8 off', [led.get('cc', cc).get(0) for cc in (89, 79, 69, 59, 49, 39, 29, 19)] == [1, 3, 1, 1, 1, 1, 1, 0],
      [led.get('cc', cc).get(0) for cc in (89, 79, 69, 59, 49, 39, 29, 19)])
check('pads are script-only (not translated)', all(e._msg_identifier == pad(r, cc) for r, row in enumerate(cs._elements.pads_raw) for cc, e in enumerate(row)))

tap(cs, 'note', pad(6, 0))
check('tap on empty slot creates a 1-bar clip', slot.has_clip and slot.clip.loop_end == 4.0)
clip = slot.clip
def notes(): return sorted((n.start_time, n.pitch, n.duration) for n in clip._notes)
check('...with C3 on step 1', notes() == [(0.0, 60, 0.25)], notes())
track_color = NOTE
ROOT_NOTE = mel._root_note_color(NOTE)
check('a note on the root row: white, steady (not the note or root colour)',
      cell(6, 0) == ROOT_NOTE and ROOT_NOTE not in (NOTE, ROOT) and not led.get('note', pad(6, 0)).get(1), (cell(6, 0), NOTE, ROOT))
check('...the empty root cells stay dim', all(cell(6, cc) == ROOT for cc in range(1, 8)))
tap(cs, 'note', pad(6, 0))
check('tap again removes it', notes() == [])
check('...and the cell is back to the root colour', cell(6, 0) == ROOT)

tap(cs, 'note', pad(4, 2))
check('row 3 = E3: note 64 on step 3', notes() == [(0.5, 64, 0.25)], notes())
press(cs, 'note', pad(4, 2)); tap(cs, 'note', pad(4, 5)); release(cs, 'note', pad(4, 2))
check('hold + later pad in the row: note lasts 4 steps', notes() == [(0.5, 64, 1.0)], notes())
check('a note off the root row: steady (no flash)', cell(4, 2) == track_color and not led.get('note', pad(4, 2)).get(1))
check('long note lights its whole length', [cell(4, cc) for cc in range(2, 6)] == [track_color] * 4, [cell(4, cc) for cc in range(8)])
tap(cs, 'note', pad(4, 4))
check('tap on a long note (tail) removes it', notes() == [], notes())
tap(cs, 'note', pad(0, 7))
check('top row = B3 on step 8', notes() == [(1.75, 71, 0.25)], notes())
press(cs, 'cc', 60); tap(cs, 'note', pad(0, 7)); release(cs, 'cc', 60)
check('Clear + pad deletes', notes() == [])

tap(cs, 'cc', 80)
check('Up: an octave (bottom row C4)', mel._row_pitches()[0] == 72, mel._row_pitches())
check('...and Live shows the note range', [m for m in c.messages if 'notes C4 - B4' in m], c.messages[-1:])
press(cs, 'cc', 90); tap(cs, 'cc', 80); release(cs, 'cc', 90)
check('Shift+Up: one scale note (bottom row D4)', mel._row_pitches()[0] == 74, mel._row_pitches())
press(cs, 'cc', 90); tap(cs, 'cc', 70); release(cs, 'cc', 90); tap(cs, 'cc', 70)
check('back down to C3', mel._row_pitches()[0] == 60)

# Hold a note + Up/Down: move that note an octave (Shift: one scale note)
tap(cs, 'note', pad(4, 1)); tap(cs, 'note', pad(4, 3))               # E3 on steps 2 and 4
press(cs, 'note', pad(4, 1)); tap(cs, 'cc', 80)
check('hold E3 + Up: the note becomes E4', sorted(n for _, n, _ in notes()) == [64, 76], notes())
check('...the grid moved up an octave, so it stays under the finger', mel._row_pitches()[0] == 72 and cell(4, 1) == track_color)
check('...Live shows "note E3 -> E4"', 'note E3 -> E4' in c.messages[-1], c.messages[-1:])
release(cs, 'note', pad(4, 1))
check('releasing the pad keeps the moved note', sorted(n for _, n, _ in notes()) == [64, 76], notes())
press(cs, 'note', pad(4, 1)); press(cs, 'cc', 90); tap(cs, 'cc', 70); release(cs, 'cc', 90)
check('hold + Shift+Down: one scale note down (E4 -> D4)', sorted(n for _, n, _ in notes()) == [64, 74], notes())
tap(cs, 'cc', 70); release(cs, 'note', pad(4, 1))
check('hold + Down: an octave down (D4 -> D3)', sorted(n for _, n, _ in notes()) == [62, 64], notes())
check('the other note (step 4) never moved', (0.75, 64, 0.25) in notes(), notes())
mel._row_offset = None; mel._update_leds()
for n in list(clip._notes): clip.remove_notes_by_id([n.note_id])
song.scale_mode = False
check('Scale mode off -> chromatic rows', mel._row_pitches() == list(range(mel._row_pitches()[0], mel._row_pitches()[0] + 7)), mel._row_pitches())
song.scale_mode = True
mel._row_offset = None
song.root_note = 9
check('root C -> A: bottom row A2 (57), the nearest A, as the notes move; root colour', mel._row_pitches()[0] == 57 and cell(6, 1) == ROOT, mel._row_pitches())
song.root_note = 0
mel._row_offset = None
mel._update_leds()

clip.loop_end = clip.end_marker = 16.0
check('4-bar loop = 8 pages', [cell(7, cc) for cc in range(8)] == [3] + [1] * 7, [cell(7, cc) for cc in range(8)])
tap(cs, 'note', pad(7, 3))
check('loop pad 4 shows page 4, pinned (pulsing white)', mel._page == 3 and not mel._follow and led.get('note', pad(7, 3)).get(2) == 3,
      led.get('note', pad(7, 3)))
tap(cs, 'note', pad(6, 0))
check('...where step 1 is beat 6', notes() == [(6.0, 60, 0.25)], notes())
tap(cs, 'cc', 91)
check('Left: page 3', mel._page == 2)
press(cs, 'note', pad(7, 0)); tap(cs, 'note', pad(7, 1)); release(cs, 'note', pad(7, 0))
check('hold loop pad 1 + press 2: loop = 2 pages (2 beats... 4 beats)', (clip.loop_start, clip.loop_end) == (0.0, 4.0), (clip.loop_start, clip.loop_end))
check('loop row: 2 loop pages, the rest of the clip (end marker 16) outside the loop, in the root colour',
      [cell(7, cc) for cc in range(1, 8)] == [1] + [ROOT] * 6, [cell(7, cc) for cc in range(8)])
clip.loop_end = 16.0
tap(cs, 'note', pad(7, 0))
check('tapping the pinned page again: follow the playhead again', mel._follow)
tap(cs, 'note', pad(7, 0)); tap(cs, 'note', pad(7, 0), dt=0.1)
check('double tap the first page: loop = only that page (1/16: 2 beats)', (clip.loop_start, clip.loop_end) == (0.0, 2.0), (clip.loop_start, clip.loop_end))
check('...and the double tap leaves follow/pin as it was', mel._follow)
clip.loop_end = 16.0
tap(cs, 'note', pad(7, 2)); tap(cs, 'note', pad(7, 2), dt=0.1)
check('double tap page 3: loop only page 3 (beats 4-6)', (clip.loop_start, clip.loop_end) == (4.0, 6.0), (clip.loop_start, clip.loop_end))
clip.loop_start = 0.0; clip.loop_end = 16.0
tap(cs, 'note', pad(7, 0)); tap(cs, 'note', pad(7, 0), dt=0.1)
check('(setup) loop page 1 only', (clip.loop_start, clip.loop_end) == (0.0, 2.0))
check('pages outside the loop stay visible and tappable', [cell(7, cc) for cc in range(1, 8)] == [ROOT] * 7, [cell(7, cc) for cc in range(8)])
tap(cs, 'note', pad(7, 5))
check('a single tap on a page outside the loop changes nothing', (clip.loop_start, clip.loop_end) == (0.0, 2.0))
tap(cs, 'note', pad(7, 5)); tap(cs, 'note', pad(7, 5), dt=0.1)
check('double tap a page outside the loop (page 6): loop only it', (clip.loop_start, clip.loop_end) == (10.0, 12.0), (clip.loop_start, clip.loop_end))
check('...the row still shows the whole clip, the loop on pad 6', cell(7, 5) != ROOT and [cell(7, cc) for cc in (0, 1, 2, 3, 4, 6, 7)] == [ROOT] * 7,
      [cell(7, cc) for cc in range(8)])
tap(cs, 'note', pad(7, 1)); tap(cs, 'note', pad(7, 1), dt=0.1)
check('double tap a page before the loop (page 2): loop only it', (clip.loop_start, clip.loop_end) == (2.0, 4.0), (clip.loop_start, clip.loop_end))
press(cs, 'note', pad(7, 3)); tap(cs, 'note', pad(7, 6)); release(cs, 'note', pad(7, 3))
check('hold page 4 + press page 7 (both outside): loop pages 4-7', (clip.loop_start, clip.loop_end) == (6.0, 14.0), (clip.loop_start, clip.loop_end))
clip.loop_start = 0.0; clip.loop_end = 16.0
tap(cs, 'note', pad(7, 0)); tap(cs, 'note', pad(7, 0), dt=1.0)
# Changing the looped pages while playing: switch at the end of the playing page
import Live
jump_timer = mel._jump_timer
clip.loop_start, clip.loop_end, clip.end_marker = 0.0, 16.0, 16.0
clip.is_playing = True; song.is_playing = True
clip.playing_position = 5.0                                   # on page 3 (beats 4-6)
tap(cs, 'note', pad(7, 0)); tap(cs, 'note', pad(7, 0), dt=0.1)  # loop page 1 only (behind)
check('loop a page behind the playhead: loop runs to the end of this page first',
      (clip.loop_start, clip.loop_end) == (0.0, 6.0), (clip.loop_start, clip.loop_end))
clip.playing_position = 5.9
clip.playing_position = 0.05                                  # Live wrapped at the page end, to page 1
H.tick(cs, 2)
check('...once Live has wrapped to page 1, the loop is page 1 only', (clip.loop_start, clip.loop_end) == (0.0, 2.0), (clip.loop_start, clip.loop_end))
clip.loop_start, clip.loop_end = 0.0, 16.0
clip.playing_position = 0.5                                   # on page 1
tap(cs, 'note', pad(7, 5)); tap(cs, 'note', pad(7, 5), dt=0.1)  # loop page 6 (ahead, pages between)
check('loop a page further ahead: new loop set, jump waits for the page end',
      (clip.loop_start, clip.loop_end) == (10.0, 12.0) and jump_timer.running and clip.playing_position == 0.5,
      (clip.loop_start, clip.loop_end, jump_timer.running))
mel._on_jump_timer()
check('...not yet mid-page', clip.playing_position == 0.5)
clip.playing_position = 1.99
mel._on_jump_timer()
check('...just before page 1 ends: jumps to page 6 (same offset before its start)',
      abs(clip.playing_position - 9.99) < 1e-9 and not jump_timer.running, clip.playing_position)
clip.loop_start, clip.loop_end = 0.0, 16.0
clip.playing_position = 0.5
tap(cs, 'note', pad(7, 1)); tap(cs, 'note', pad(7, 1), dt=0.1)  # page 2, right after the playing page
check('loop the next page: set at once, Live plays into it (no jump)', (clip.loop_start, clip.loop_end) == (2.0, 4.0) and not jump_timer.running)
clip.loop_start, clip.loop_end = 0.0, 16.0
clip.playing_position = 4.5
press(cs, 'note', pad(7, 1)); tap(cs, 'note', pad(7, 3)); release(cs, 'note', pad(7, 1))   # pages 2-4, playhead inside
check('a new loop containing the playhead is set at once', (clip.loop_start, clip.loop_end) == (2.0, 8.0) and mel._pending_loop_end is None)
clip.is_playing = False; song.is_playing = False; clip.playing_position = 0.0
clip.loop_start, clip.loop_end = 0.0, 16.0
mel._page = 0; mel._follow = True   # (the hold + press above pinned a page)
mel._update_leds()

# Shift + loop pad: random notes on that page, density from velocity
press(cs, 'cc', 90); tap(cs, 'cc', 96); release(cs, 'cc', 90)   # Shift + Custom: to Custom mode with Shift held
tap(cs, 'cc', 96)                                                # ...and back
check('Shift + Custom and back: Shift not left "held" in the melodic sequencer', not mel.shift_button.is_pressed)
notes_before = sorted((n.start_time, n.pitch) for n in clip._notes)
tap(cs, 'note', pad(7, 3)); tap(cs, 'note', pad(7, 3), dt=1.0)
check('...so a page tap no longer randomises', sorted((n.start_time, n.pitch) for n in clip._notes) == notes_before)
mel._page = 0; mel._follow = True; mel._update_leds()
import random
mel._random = random.Random(7)
mel.generator = 'random'   # Config.py ships with 'bass' here: these checks are for the random notes
def page_notes(first, last):
    return sorted((n.start_time, n.pitch) for n in clip._notes if first <= n.start_time < last)
saved_clip_notes = list(clip._notes)
outside_before = page_notes(2.0, 16.0)
press(cs, 'cc', 90); press(cs, 'note', pad(7, 0), 127); release(cs, 'note', pad(7, 0)); release(cs, 'cc', 90)
hard = page_notes(0.0, 2.0)
check('Shift + loop pad (hard): every step of page 1 gets a note', [t for t, _ in hard] == [i * 0.25 for i in range(8)], hard)
check('...from the pitches shown (Live\'s scale)', all(p_ in mel._row_pitches() for _, p_ in hard), hard)
check('...the loop and other pages are untouched', (clip.loop_start, clip.loop_end) == (0.0, 16.0) and page_notes(2.0, 16.0) == outside_before)
from Paunchpad.Melodic import random_note_count
counts = {}
for v in (1, 40, 64, 90, 110, 127):
    press(cs, 'cc', 90); press(cs, 'note', pad(7, 1), v); release(cs, 'note', pad(7, 1)); release(cs, 'cc', 90)
    counts[v] = len(page_notes(2.0, 4.0))
check('velocity sets how many steps get a note: soft = 1, then more as you hit harder',
      counts == {1: 1, 40: 1, 64: 2, 90: 4, 110: 6, 127: 8}, counts)
check('...the same velocity always gives the same count (random steps and pitches)',
      all(random_note_count(90) == 4 for _ in range(5)))
check('randomising replaces the page (never two notes on a step)', all(len(set(t for t, _ in page_notes(2.0, 4.0))) == len(page_notes(2.0, 4.0)) for _ in [0]))
check('Shift + loop pad does not change the view or pin', mel._follow)
object.__setattr__(clip, '_notes', saved_clip_notes); clip.notify('notes')   # back to the notes before

check('two slow taps: pin then follow, loop unchanged', mel._follow and (clip.loop_start, clip.loop_end) == (0.0, 16.0), (clip.loop_start, clip.loop_end))

# Duplicate / Clear + loop pad: whole pages
saved_notes = [(n.pitch, n.start_time, n.duration) for n in clip._notes]
for n in list(clip._notes): clip.remove_notes_by_id([n.note_id])
mel._show_page(0); mel._update_leds()
tap(cs, 'note', pad(6, 0)); tap(cs, 'note', pad(4, 2))            # page 1: C3 step 1, E3 step 3
mel._show_page(2); mel._update_leds()
tap(cs, 'note', pad(0, 5))                                        # page 3: B3 step 6
mel._show_page(0); mel._update_leds()
page_before, loop_before = mel._page, (clip.loop_start, clip.loop_end)
press(cs, 'cc', 50); tap(cs, 'note', pad(7, 0))
check('Duplicate + page 1: source chosen, Live says so', 'copy page 1' in c.messages[-1], c.messages[-1:])
tap(cs, 'note', pad(7, 2)); tap(cs, 'note', pad(7, 3)); release(cs, 'cc', 50)
check('...+ page 3: page 1 copied there, replacing its notes', [x for x in notes() if 4.0 <= x[0] < 6.0] == [(4.0, 60, 0.25), (4.5, 64, 0.25)],
      [x for x in notes() if 4.0 <= x[0] < 6.0])
check('...+ page 4 (still holding): pasted again', [x for x in notes() if 6.0 <= x[0] < 8.0] == [(6.0, 60, 0.25), (6.5, 64, 0.25)],
      [x for x in notes() if 6.0 <= x[0] < 8.0])
check('page 1 unchanged', [x for x in notes() if x[0] < 2.0] == [(0.0, 60, 0.25), (0.5, 64, 0.25)], notes())
check('the view and the loop did not change', mel._page == page_before and (clip.loop_start, clip.loop_end) == loop_before)
check('Live confirms the copy', 'page 1 copied to page 4' in c.messages[-1], c.messages[-1:])
tap(cs, 'note', pad(7, 5))
check('after releasing Duplicate, a loop pad shows its page again', mel._page == 5)
loop_saved = (clip.loop_start, clip.loop_end, clip.end_marker)
clip.end_marker = 16.0; clip.loop_start = 0.0; clip.loop_end = 2.0      # only page 1 looped
mel._show_page(0); mel._update_leds()
press(cs, 'cc', 50); tap(cs, 'note', pad(7, 0)); tap(cs, 'note', pad(7, 5)); release(cs, 'cc', 50)
check('Duplicate: copy page 1 to page 6, outside the loop', [x for x in notes() if 10.0 <= x[0] < 12.0] == [(10.0, 60, 0.25), (10.5, 64, 0.25)],
      [x for x in notes() if 10.0 <= x[0] < 12.0])
check('...the loop is unchanged', (clip.loop_start, clip.loop_end) == (0.0, 2.0))
press(cs, 'cc', 50); tap(cs, 'note', pad(7, 2)); tap(cs, 'note', pad(7, 0)); release(cs, 'cc', 50)
check('Duplicate: copy page 3 (outside the loop) onto page 1', [x for x in notes() if x[0] < 2.0] == [(0.0, 60, 0.25), (0.5, 64, 0.25)],
      [x for x in notes() if x[0] < 2.0])
check('Live names pages as on the row', 'page 3 copied to page 1' in c.messages[-1], c.messages[-1:])
press(cs, 'cc', 60); tap(cs, 'note', pad(7, 5)); release(cs, 'cc', 60)
check('Clear + a page outside the loop clears it', not [x for x in notes() if 10.0 <= x[0] < 12.0])
clip.loop_start, clip.loop_end, clip.end_marker = loop_saved
mel._show_page(0); mel._update_leds()
mel._show_page(0); mel._update_leds()
press(cs, 'cc', 60); tap(cs, 'note', pad(7, 2)); release(cs, 'cc', 60)
check('Clear + page 3: all its notes gone', not [x for x in notes() if 4.0 <= x[0] < 6.0], notes())
check('...other pages kept', len([x for x in notes() if x[0] < 2.0 or 6.0 <= x[0] < 8.0]) == 4, notes())
check('...Live confirms', 'page 3 cleared' in c.messages[-1], c.messages[-1:])
for n in list(clip._notes): clip.remove_notes_by_id([n.note_id])
clip.add_new_notes([M.MidiNoteSpecification(p_, t_, d_) for p_, t_, d_ in saved_notes])
mel._follow = True

# Pattern Settings (3rd button, CC 69): LPP MK3 logic, as in the drum sequencer
tap(cs, 'cc', 69)
check('Pattern Settings view', mel._view == 2 and led.get('cc', 69).get(0) == 3)
check('32 steps in the loop (4 bars) in the track colour', all(cell(r, cc) == mel._track_color() for r in range(4) for cc in range(8)), (mel._track_color(), cell(0, 0)))
check('rate row: 1/16 white, others light blue', [cell(4, cc) for cc in range(8)] == [37] * 4 + [3] + [37] * 3, [cell(4, cc) for cc in range(8)])
keys = [cell(5, cc) for cc in range(8)] + [cell(6, cc) for cc in range(8)]
check('root keys: piano layout (black keys row 6, white row 7), C selected bright blue; key sharing pad green (shared)',
      keys == [0, 43, 43, 0, 43, 43, 43, Rgb.GREEN.midi_value] + [41, 43, 43, 43, 43, 43, 43, 0], keys)
check('scale row: Major selected (mint), 7 others dim mint', [cell(7, cc) for cc in range(8)] == [29] + [31] * 7, [cell(7, cc) for cc in range(8)])
def shown(): return [m for m in c.messages if m.startswith('SHOW: Paunchpad')]
tap(cs, 'note', pad(5, 2))
check('black key 2 -> root D#', song.root_note == 3, song.root_note)
check('root shown in Live: "root D#"', shown() and 'root D#' in shown()[-1] and 'Major' in shown()[-1], shown()[-1:])
check('...and lit bright blue', cell(5, 2) == 41 and cell(6, 0) == 43)
tap(cs, 'note', pad(6, 1))
check('white key 2 -> root D', song.root_note == 2 and 'root D ' in shown()[-1] + ' ', shown()[-1:])
check('rows realigned to the new root in the same octave (D3 at the bottom)', mel._row_pitches()[0] == 62, mel._row_pitches())
tap(cs, 'note', pad(7, 2))
check('scale pad 3 -> Live scale Dorian', song.scale_name == 'Dorian' and song.scale_mode, (song.scale_name, song.scale_mode))
check('scale shown in Live: "root D - scale Dorian"', 'root D' in shown()[-1] and 'Dorian' in shown()[-1], shown()[-1:])
check('Dorian now lit', cell(7, 2) == 29 and cell(7, 0) == 31)
check('rows follow D dorian', mel._row_pitches() == [62, 64, 65, 67, 69, 71, 72], mel._row_pitches())
press(cs, 'cc', 90)
check('Shift shows scales 9-16 on the scale row', [cell(7, cc) for cc in range(8)] == [31] * 8)
tap(cs, 'note', pad(7, 3))
release(cs, 'cc', 90)
check('Shift + scale pad 4 -> Minor Pentatonic', song.scale_name == 'Minor Pentatonic', song.scale_name)
check('5-note scale: rows D F G A C D F', mel._row_pitches() == [62, 65, 67, 69, 72, 74, 77], mel._row_pitches())
check('scale row back to the first 8 after Shift (none selected)', [cell(7, cc) for cc in range(8)] == [31] * 8)
press(cs, 'cc', 90); tap(cs, 'note', pad(7, 3)); release(cs, 'cc', 90)
check('tap the selected scale again: Scale mode off (chromatic)', not song.scale_mode and 'chromatic' in shown()[-1], shown()[-1:])
check('rows chromatic from D3', mel._row_pitches() == list(range(62, 69)), mel._row_pitches())
press(cs, 'cc', 90)
check('selected scale shown white while Scale mode is off', cell(7, 3) == 3, cell(7, 3))
tap(cs, 'note', pad(7, 3)); release(cs, 'cc', 90)
check('...and tapping it again turns Scale mode back on', song.scale_mode)
tap(cs, 'note', pad(6, 0)); tap(cs, 'note', pad(7, 0))
check('back to C major', song.root_note == 0 and song.scale_name == 'Major' and song.scale_mode)
check('Launchpad follows a scale change made in Live', (setattr(song, 'scale_name', 'Minor'), cell(7, 1))[1] == 29)
song.scale_name = 'Major'
check('unused Pattern Settings row 6 col 1/4 stay dark', cell(5, 0) == 0 and cell(5, 3) == 0)
# More scales: Left / Right in Pattern Settings turn the scale row's page (8 scales each), modes first
from Paunchpad.Melodic import all_scales
check('35 scales, modes first (Major, Minor, Dorian ... Locrian, Harmonic Minor), Messiaen last',
      len(all_scales()) == 35 and [n for _, n in all_scales()[:8]] == ['Major', 'Minor', 'Dorian', 'Mixolydian', 'Lydian', 'Phrygian', 'Locrian', 'Harmonic Minor']
      and all_scales()[-1][1] == 'Messiaen 7', [n for _, n in all_scales()[:8]])
tap(cs, 'cc', 92)                                                     # Right
check('Right: the next 8 scales on the row, Live lists them', mel._scale_page == 1 and 'scales 9-16 of 35' in c.messages[-1]
      and 'Melodic Minor' in c.messages[-1], c.messages[-1:])
tap(cs, 'note', pad(7, 0))
check('...tap the first: Melodic Minor', song.scale_name == 'Melodic Minor' and cell(7, 0) == 29, (song.scale_name, cell(7, 0)))
tap(cs, 'cc', 92); tap(cs, 'cc', 92); tap(cs, 'cc', 92); tap(cs, 'cc', 92)
check('...Right up to the last page (Messiaen 5-7: 3 scales, the rest of the row dark), and no further',
      mel._scale_page == 4 and cell(7, 2) == 31 and cell(7, 3) == 0, (mel._scale_page, [cell(7, cc) for cc in range(8)]))
tap(cs, 'note', pad(7, 2))
check('...Messiaen 7 (a 10-note scale) is picked', song.scale_name == 'Messiaen 7', song.scale_name)
tap(cs, 'cc', 91); tap(cs, 'cc', 91)
check('Left: back two pages', mel._scale_page == 2, mel._scale_page)
tap(cs, 'cc', 79); tap(cs, 'cc', 69)
check('reopening Pattern Settings: the row shows the page of the current scale (Messiaen 7: page 5)', mel._scale_page == 4, mel._scale_page)
tap(cs, 'cc', 91); tap(cs, 'cc', 91); tap(cs, 'cc', 91); tap(cs, 'cc', 91)
tap(cs, 'note', pad(7, 0))
check('...and back to Major on the first page', song.scale_name == 'Major' and mel._scale_page == 0, (song.scale_name, mel._scale_page))

tap(cs, 'note', pad(1, 7))
check('tap step 16 -> loop end 4 beats', clip.loop_end == 4.0, clip.loop_end)
check('steps past the end: unlit, dim red where notes are', cell(2, 0) == 0 and cell(0, 0) == mel._track_color() and [cell(r, cc) for r in (2, 3) for cc in range(8)].count(7) == 1,
      [cell(r, cc) for r in (2, 3) for cc in range(8)])
tap(cs, 'note', pad(4, 2))
check('rate 1/8: step 0.5 beat, keeps 16 steps (loop 8 beats)', mel.step_length == 0.5 and clip.loop_end == 8.0, (mel.step_length, clip.loop_end))
tap(cs, 'note', pad(4, 4))
check('back to 1/16: loop 4 beats', mel.step_length == 0.25 and clip.loop_end == 4.0)
tap(cs, 'note', pad(3, 7))
check('tap step 32 -> 2 bars', clip.loop_end == 8.0)
clip.loop_end = 16.0

# Patterns (1st button, CC 89): the selected track's first 8 slots
tap(cs, 'cc', 89)
check('Patterns view', mel._view == 0)
row0 = [led.get('note', pad(0, cc)) for cc in range(8)]
check('selected pattern (slot 4) pulses', row0[3].get(2) not in (None, 0), row0[3])
check('slots with clips lit, empty ones off', row0[0].get(0) not in (None, 0) and row0[5].get(0) == 0, row0)
f0 = T2.clip_slots[0].fired
tap(cs, 'note', pad(0, 0))
check('tap pattern 1: selects it (highlighted slot) and launches it', song.view.highlighted_clip_slot is T2.clip_slots[0]
      and mel._clip is T2.clip_slots[0].clip and T2.clip_slots[0].fired == f0 + 1)
f4 = slot.fired
press(cs, 'cc', 90); tap(cs, 'note', pad(0, 3)); release(cs, 'cc', 90)
check('Shift + pattern 4: selects without launching', mel._slot is slot and slot.fired == f4, (mel._slot is slot, f4, slot.fired))
press(cs, 'cc', 50); tap(cs, 'note', pad(0, 3)); tap(cs, 'note', pad(0, 6)); release(cs, 'cc', 50)
check('Duplicate pattern 4 -> 7', T2.clip_slots[6].has_clip and len(T2.clip_slots[6].clip._notes) == len(clip._notes))
press(cs, 'cc', 60); tap(cs, 'note', pad(0, 6)); release(cs, 'cc', 60)
check('Clear pattern 7 deletes it', not T2.clip_slots[6].has_clip)
check('other rows unlit in Patterns', all(cell(r, cc) == 0 for r in range(1, 8) for cc in range(8)))
tap(cs, 'cc', 79)
check('Steps view back: note grid', mel._view == 1 and cell(6, 1) == ROOT)

tap(cs, 'note', pad(6, 2))
clip.is_playing = True
clip.playing_position = 0.5
check('playhead column: empty cells green', cell(5, 2) == 27 and cell(0, 2) == 27, (cell(5, 2), cell(0, 2)))
check('playhead over a note: white', cell(6, 2) == 3)
check('loop row: playing page green', cell(7, 0) == 21, cell(7, 0))
clip.playing_position = 2.0
check('page follows the playhead', mel._page == 1 and cell(5, 0) == 27, (mel._page, cell(5, 0)))
tap(cs, 'note', pad(7, 0))
check('tapping a loop pad pins the view there', mel._page == 0 and not mel._follow)
for pos in (2.25, 3.75, 4.0, 5.0, 2.0, 2.5):
    clip.playing_position = pos
check('pinned: the view stays on page 1 while the playhead moves', mel._page == 0, mel._page)
check('...the playing page shows green on the loop row', cell(7, 1) == 21, [cell(7, cc) for cc in range(8)])
tap(cs, 'note', pad(7, 1))
check('tapping the playing page pins it too (to stay there)', mel._page == 1 and not mel._follow)
song.is_playing = False; song.is_playing = True
check('restarting playback keeps the pin', not mel._follow and mel._page == 1)
tap(cs, 'note', pad(7, 1))
check('tapping the pinned page again follows again', mel._follow)
clip.playing_position = 4.0
check('following: the view moves on with the playhead', mel._page == 2, mel._page)
tap(cs, 'cc', 91)
check('Left pins too', not mel._follow and mel._page == 1)
clip.is_playing = False
song.is_playing = False
f = slot.fired
tap(cs, 'cc', 20)
check('Play launches the clip', slot.fired == f + 1)

song.view.highlighted_clip_slot = T2.clip_slots[0]
poll()
check('selecting another slot edits its clip (found by polling)', mel._clip is T2.clip_slots[0].clip)
song.view.highlighted_clip_slot = T2.clip_slots[4]
check('...not before the poll', mel._clip is T2.clip_slots[0].clip)
poll()
check('selecting an empty slot: nothing to edit until a note is added', mel._slot is T2.clip_slots[4] and mel._clip is None)
song.view.highlighted_clip_slot = T2.clip_slots[1]
song.view.detail_clip = T2.clip_slots[1].clip
check('selecting a clip in Live updates at once (detail clip listener)', mel._clip is T2.clip_slots[1].clip)
audio = song.tracks[5]
object.__setattr__(audio, 'has_midi_input', False)
song.view.selected_track = audio
check('audio track selected: stays locked on Track 3, with a message', mel._track is T2 and 'not a MIDI track' in c.messages[-1], c.messages[-1:])
song.view.selected_track = T2; song.view.highlighted_clip_slot = slot
poll()

H.rebuild(cs)
reachable = set(id(v) for v in cs._forwarding_registry.values())
check('all 64 pads reachable', not [e.name for row in cs._elements.pads_raw for e in row if id(e) not in reachable])

# Regression: the page changing between press and release (playhead following)
# left the note "held": later pads in its row stretched it, and it couldn't be removed.
clip = slot.clip
clip.loop_end = clip.end_marker = 16.0
for n in list(clip._notes): clip.remove_notes_by_id([n.note_id])
mel._view = 1; mel._follow = True; mel._page = 0
clip.is_playing = True; clip.playing_position = 1.75                 # page 1 (steps 1-8), step 8
press(cs, 'note', pad(6, 7))                                           # add C3 on step 8
clip.playing_position = 2.0                                            # playhead enters page 2
release(cs, 'note', pad(6, 7))
check('no note left "held" after the page changed mid-press', not mel._held_cells, mel._held_cells)
check('the note is on step 8, one step long', notes() == [(1.75, 60, 0.25)], notes())
mel._page = 0; mel._follow = False; mel._update_leds()
tap(cs, 'note', pad(6, 7))
check('tapping it removes it', notes() == [], notes())
tap(cs, 'note', pad(6, 1)); tap(cs, 'note', pad(6, 5))
check('two taps in a row = two short notes (no stretching)', notes() == [(0.25, 60, 0.25), (1.25, 60, 0.25)], notes())
# Fast programming: the next pad in the row goes down before the last one is up
for n in list(clip._notes): clip.remove_notes_by_id([n.note_id])
press(cs, 'note', pad(6, 1)); press(cs, 'note', pad(6, 2), dt=0.08); release(cs, 'note', pad(6, 1))
press(cs, 'note', pad(6, 3), dt=0.08); release(cs, 'note', pad(6, 2)); release(cs, 'note', pad(6, 3))
check('fast overlapping presses in a row = separate short notes (no long note)',
      notes() == [(0.25, 60, 0.25), (0.5, 60, 0.25), (0.75, 60, 0.25)], notes())
check('...nothing left held', not mel._held_cells and not mel._held_since, (mel._held_cells, mel._held_since))
press(cs, 'note', pad(6, 5)); press(cs, 'note', pad(6, 7), dt=0.35); release(cs, 'note', pad(6, 7)); release(cs, 'note', pad(6, 5))
check('held 0.35 s, then a later pad: still a long note', (1.25, 60, 0.75) in notes(), notes())

# Velocity / Probability / Mutation views: the note rows are one 7-level slider per step
mel._random.seed(5)
for n in list(clip._notes): clip.remove_notes_by_id([n.note_id])
clip.add_new_notes([M.MidiNoteSpecification(60, i * 0.25, 0.25, 100.0) for i in range(8)] + [M.MidiNoteSpecification(64, 0.0, 0.25, 100.0)])
mel._page = 0; mel._follow = False; mel._refresh_notes()
def page_notes(): return sorted((n.start_time, n.pitch, n) for n in clip._notes if n.start_time < 2.0)
tap(cs, 'cc', 59)
check('Velocity view (scene button 4): each step is a slider, velocity 100 = 6 of 7 lit', mel._view == 3 and cell(0, 0) == 0
      and all(cell(r, 0) not in (0, None) for r in range(1, 7)), [cell(r, 0) for r in range(7)])
tap(cs, 'note', pad(0, 0))
check('...tapping the top pad: every note on that step (the chord too) to velocity 127', [n.velocity for t, p_, n in page_notes() if t == 0.0] == [127.0, 127.0],
      [n.velocity for t, p_, n in page_notes() if t == 0.0])
check('...Live says it', 'step 1: velocity 127 (2 notes)' in c.messages[-1], c.messages[-1:])
press(cs, 'note', pad(7, 1)); release(cs, 'note', pad(7, 1))
check('...the loop row still picks pages, and lets go properly', mel._page == 1 and not mel._held_loop_pads, (mel._page, mel._held_loop_pads))
loop_leds = [cell(7, cc) for cc in range(8)]
tap(cs, 'cc', 79); steps_leds = [cell(7, cc) for cc in range(8)]; tap(cs, 'cc', 59)
check('...the bottom row shows the pages exactly as in the Steps view (sliders above it)', loop_leds == steps_leds and led.get('note', pad(7, 1)).get(2) is not None,
      (loop_leds, steps_leds))
tap(cs, 'cc', 39); mut_leds = [cell(7, cc) for cc in range(8)]; tap(cs, 'cc', 59)
check('...the Mutation view too', mut_leds == steps_leds, mut_leds)
tap(cs, 'note', pad(7, 0))
tap(cs, 'cc', 49)
tap(cs, 'note', pad(3, 2))
check('Probability view (button 5): a pad 4 rows up = 57% chance', abs([n.probability for t, p_, n in page_notes() if t == 0.5][0] - 4 / 7.0) < 1e-6,
      [n.probability for t, p_, n in page_notes() if t == 0.5])
check('...drawn in purple up to its level', cell(3, 2) == Rgb.PURPLE.midi_value and cell(2, 2) == 0, (cell(3, 2), cell(2, 2)))
tap(cs, 'cc', 79)
check('Steps view: a note that may not play pulses', led.get('note', pad(6, 2)).get(2) is not None and led.get('note', pad(6, 3)).get(2) is None,
      (led.get('note', pad(6, 2)), led.get('note', pad(6, 3))))
tap(cs, 'cc', 39)
tap(cs, 'note', pad(0, 4))
check('Mutation view (button 6): the top pad = velocity range 100 (Live\'s velocity deviation -100)',
      [n.velocity_deviation for t, p_, n in page_notes() if t == 1.0] == [-100.0], [n.velocity_deviation for t, p_, n in page_notes() if t == 1.0])
press(cs, 'cc', 60); tap(cs, 'cc', 59); release(cs, 'cc', 60)
check('Clear + Velocity: the page\'s velocities back to 100', all(n.velocity == 100.0 for t, p_, n in page_notes()), [n.velocity for t, p_, n in page_notes()])
check('...Live says it', 'velocities reset (9 notes)' in c.messages[-1], c.messages[-1:])
press(cs, 'cc', 60); tap(cs, 'cc', 49); release(cs, 'cc', 60)
press(cs, 'cc', 60); tap(cs, 'cc', 39); release(cs, 'cc', 60)
check('Clear + Probability / Mutation: chances 100%, no velocity range', all(n.probability == 1.0 and n.velocity_deviation == 0 for t, p_, n in page_notes()))
# Holding Velocity / Probability / Mutation with a page pad (or Clear) doesn't change the view
tap(cs, 'cc', 79)
view_before, page_before = mel._view, mel._page
press(cs, 'cc', 59); press(cs, 'note', pad(7, 0), 127); release(cs, 'note', pad(7, 0)); release(cs, 'cc', 59)
check('Velocity + page pad from the Steps view: the view and the page shown stay as they were', (mel._view, mel._page) == (view_before, page_before),
      (mel._view, mel._page))
press(cs, 'cc', 60); tap(cs, 'cc', 59); release(cs, 'cc', 60)
check('Clear + Velocity: the view stays too', mel._view == view_before, mel._view)
# Velocity + page pad: accents, as the drum sequencer's (+-10% here, the harder the hit the deeper)
check('Velocity accents: 25% by default (Config.py)', abs(mel.accent_max - 0.25) < 1e-9, mel.accent_max)
mel.accent_max = 0.1                                # the checks below are worked out for 10%
press(cs, 'cc', 59); press(cs, 'note', pad(7, 0), 127); release(cs, 'note', pad(7, 0)); release(cs, 'cc', 59)
def pv(times): return [n.velocity for t, p_, n in page_notes() if t in times]
def mean(vs): vs = list(vs); return sum(vs) / len(vs)
check('Velocity + page pad (hard): off-beats up, beats down (on average), within +-10%, each note its own random part',
      mean(pv((0.5, 1.5))) >= mean(pv((0.0, 1.0))) + 3 and all(90 <= n.velocity <= 110 for t, p_, n in page_notes()) and len(set(pv((0.25, 0.75, 1.25, 1.75)))) > 1, [(t, n.velocity) for t, p_, n in page_notes()])
check('...Live says it (and that a second tap within 0.6 s accents the down-beats)', 'velocities: off-beat accents, +-10%' in c.messages[-1]
      and 'tap again within 0.6 s' in c.messages[-1], c.messages[-1:])
press(cs, 'cc', 59); press(cs, 'note', pad(7, 0), 127); release(cs, 'note', pad(7, 0))
press(cs, 'note', pad(7, 0), 127, dt=0.4); release(cs, 'note', pad(7, 0)); release(cs, 'cc', 59)
check('...twice: accents on the down-beats instead, from the same usual 100 (no drift)',
      mean(pv((0.0, 1.0))) > mean(pv((0.5, 1.5))) and all(90 <= n.velocity <= 110 for t, p_, n in page_notes()),
      [(t, n.velocity) for t, p_, n in page_notes()])
check('...the view didn\'t change', mel._view == view_before, mel._view)
mel.accent_max = 0.17
# Hold Probability + tap a page pad: chances, higher the harder the hit
press(cs, 'cc', 49); press(cs, 'note', pad(7, 0), 127); release(cs, 'note', pad(7, 0)); release(cs, 'cc', 49)
hard = [n.probability for t, p_, n in page_notes()]
check('Probability + page pad (hard hit): high chances (75-100%)', all(0.75 <= p_ <= 1.0 for p_ in hard) and min(hard) < 1.0, hard)
check('...Live says it (and that a second tap keeps the down-beats)', 'chances' in c.messages[-1] and 'keep the down-beats' in c.messages[-1], c.messages[-1:])
press(cs, 'cc', 49); press(cs, 'note', pad(7, 0), 40); release(cs, 'note', pad(7, 0)); release(cs, 'cc', 49)
soft = [n.probability for t, p_, n in page_notes()]
check('...soft hit: low chances (5-42%)', all(0.05 <= p_ <= 0.42 for p_ in soft), soft)
press(cs, 'cc', 49); press(cs, 'note', pad(7, 0), 40); release(cs, 'note', pad(7, 0))
press(cs, 'note', pad(7, 0), 40, dt=0.4); release(cs, 'note', pad(7, 0)); release(cs, 'cc', 49)
check('...a second tap within 0.6 s: the down-beats keep a 100% chance', all(n.probability == 1.0 for t, p_, n in page_notes() if t in (0.0, 1.0))
      and all(n.probability <= 0.42 for t, p_, n in page_notes() if t not in (0.0, 1.0)), [(t, n.probability) for t, p_, n in page_notes()])
# Hold Mutation + tap a page pad: velocity ranges on the accents, deeper the harder the hit
press(cs, 'cc', 39); press(cs, 'note', pad(7, 0), 127); release(cs, 'note', pad(7, 0)); release(cs, 'cc', 39)
def pr(times): return [-n.velocity_deviation for t, p_, n in page_notes() if t in times]
check('Mutation + page pad (hard hit): the most range on the off-beats (60-100), little on the beats (10 or less)',
      all(60 <= r_ <= 100 for r_ in pr((0.5, 1.5))) and all(r_ <= 10 for r_ in pr((0.0, 1.0))), [(t, -n.velocity_deviation) for t, p_, n in page_notes()])
press(cs, 'cc', 39); press(cs, 'note', pad(7, 0), 127); release(cs, 'note', pad(7, 0))
press(cs, 'note', pad(7, 0), 127, dt=0.4); release(cs, 'note', pad(7, 0)); release(cs, 'cc', 39)
check('...twice: the most on the down-beats (the bar\'s first beat 60-100), little on the off-beats',
      all(60 <= r_ <= 100 for r_ in pr((0.0,))) and all(42 <= r_ <= 70 for r_ in pr((1.0,))) and all(r_ <= 35 for r_ in pr((0.5, 1.5))),
      [(t, -n.velocity_deviation) for t, p_, n in page_notes()])
check('...the view didn\'t change', mel._view == view_before, mel._view)
# The note views follow the playing page, as the Steps view does
tap(cs, 'cc', 59)
mel._follow = True; clip.is_playing = True; clip.playing_position = 2.25; mel._update_playhead()
check('Velocity view: the page shown follows the playhead, the playing page green on the bottom row',
      mel._page == 1 and cell(7, 1) == Rgb.GREEN.midi_value, (mel._page, [cell(7, cc) for cc in range(4)]))
clip.is_playing = False; mel._follow = False; mel._page = 0; mel._update_leds()
# Micro Steps (button 7): six positions inside each step, bottom = on the grid
tap(cs, 'cc', 29)
check('Micro Steps view: the notes\' position bright yellow (on the grid), the other 5 dim', mel._view == 6
      and cell(6, 2) == Rgb.YELLOW.midi_value and all(cell(r, 2) == Rgb.YELLOW_HALF.midi_value for r in range(1, 6)) and cell(0, 2) == 0,
      [cell(r, 2) for r in range(7)])
tap(cs, 'note', pad(4, 0))
check('...tapping position 3 moves every note of the step (the chord too) 2/6 of a step later',
      sorted((round(n.start_time, 4), n.pitch) for n in clip._notes if n.start_time < 0.25) == [(0.0833, 60), (0.0833, 64)],
      sorted((round(n.start_time, 4), n.pitch) for n in clip._notes if n.start_time < 0.25))
check('...keeping each note\'s other values, and the step shows position 3', cell(4, 0) == Rgb.YELLOW.midi_value and cell(6, 0) == Rgb.YELLOW_HALF.midi_value
      and 'micro position 3 of 6 (2 notes)' in c.messages[-1], ([cell(r, 0) for r in range(7)], c.messages[-1:]))
tap(cs, 'note', pad(1, 3))
check('...the top position (6): 5/6 of a step later', any(abs(n.start_time - (0.75 + 0.25 * 5 / 6)) < 1e-6 for n in clip._notes), sorted(n.start_time for n in clip._notes if n.start_time < 1.0))
tap(cs, 'cc', 79)
def lit(r, cc): return any(v for v in led.get('note', pad(r, cc)).values())     # static or pulsing
check('...the Steps view still shows the moved notes on their steps', lit(6, 0) and lit(6, 3), (led.get('note', pad(6, 0)), led.get('note', pad(6, 3))))
press(cs, 'cc', 60); tap(cs, 'cc', 29); release(cs, 'cc', 60)
check('Clear + Micro Steps: the page\'s notes back on the grid (the view stays)', all(abs(n.start_time * 4 - round(n.start_time * 4)) < 1e-6 for n in clip._notes if n.start_time < 2.0)
      and mel._view == 1, sorted(n.start_time for n in clip._notes if n.start_time < 2.0))
press(cs, 'cc', 29); tap(cs, 'note', pad(7, 0)); release(cs, 'cc', 29)
check('Micro Steps held + page pad: nothing changes, the view stays', mel._view == 1, mel._view)
tap(cs, 'cc', 59)
# Hold an arrow + a page pad: transpose the page (Up / Down an octave, Shift + Up / Down one scale note)
tap(cs, 'cc', 79)
def page_pitches(): return sorted((round(n.start_time, 4), n.pitch) for n in clip._notes if n.start_time < 2.0)
def later_pitches(): return sorted((round(n.start_time, 4), n.pitch) for n in clip._notes if n.start_time >= 2.0)
before, rows, later = page_pitches(), mel._row_offset, later_pitches()
press(cs, 'cc', 80); tap(cs, 'note', pad(7, 0)); release(cs, 'cc', 80)
check('Up + page pad: the page up an octave', page_pitches() == [(t, p_ + 12) for t, p_ in before], page_pitches()[:3])
check('...the grid stays where it was (the Up press is undone), other pages untouched', mel._row_offset == rows and later_pitches() == later,
      (mel._row_offset, rows))
check('...Live says it', 'up an octave' in c.messages[-1], c.messages[-1:])
press(cs, 'cc', 90); press(cs, 'cc', 80); tap(cs, 'note', pad(7, 0)); release(cs, 'cc', 80); release(cs, 'cc', 90)
check('Shift + Up + page pad: one scale note up, in key (C -> D, E -> F in C major)',
      sorted(set(p_ for t, p_ in page_pitches())) == [74, 77] and mel._row_offset == rows, (sorted(set(p_ for t, p_ in page_pitches())), mel._row_offset))
press(cs, 'cc', 90); press(cs, 'cc', 70); tap(cs, 'note', pad(7, 0)); release(cs, 'cc', 70); release(cs, 'cc', 90)
press(cs, 'cc', 70); tap(cs, 'note', pad(7, 0)); release(cs, 'cc', 70)
check('Shift + Down, then Down: back where it started', page_pitches() == before and mel._row_offset == rows, page_pitches()[:3])
press(cs, 'cc', 70); tap(cs, 'note', pad(7, 0)); tap(cs, 'note', pad(7, 0)); release(cs, 'cc', 70)
check('...two taps while holding Down: two octaves down', page_pitches() == [(t, p_ - 24) for t, p_ in before], page_pitches()[:3])
press(cs, 'cc', 80); tap(cs, 'note', pad(7, 0)); tap(cs, 'note', pad(7, 0)); release(cs, 'cc', 80)
loop_before = (clip.loop_start, clip.loop_end)
tap(cs, 'note', pad(7, 1)); tap(cs, 'note', pad(7, 1), dt=0.2)
check('...a double tap on a page pad loops only that page, as in the Steps view', (clip.loop_start, clip.loop_end) == (2.0, 4.0),
      (clip.loop_start, clip.loop_end))
press(cs, 'note', pad(7, 0)); press(cs, 'note', pad(7, 3), dt=0.2); release(cs, 'note', pad(7, 3)); release(cs, 'note', pad(7, 0))
check('...hold one page + press another loops those pages', (clip.loop_start, clip.loop_end) == (0.0, 8.0), (clip.loop_start, clip.loop_end))
tap(cs, 'cc', 79)
tap(cs, 'cc', 79)
press(cs, 'note', pad(6, 3))
clip.playing_position = 4.0
check('the view does not change page while a pad is held', mel._page == 0, mel._page)
release(cs, 'note', pad(6, 3))
clip.is_playing = False
for n in list(clip._notes): clip.remove_notes_by_id([n.note_id])
mel._follow = True

# Locks: each sequencer keeps its own track across mode changes
poll()
check('melodic locked to Track 3, slot 4', mel._track is T2 and mel._locked_slot is slot)
tap(cs, 'cc', 94)
check('drum sequencer selects its own track (Track 1) in Live', song.view.selected_track is song.tracks[0])
tap(cs, 'cc', 96)
check('back to melodic: still Track 3, and Live selects Track 3 and slot 4',
      mel._track is T2 and song.view.selected_track is T2 and song.view.highlighted_clip_slot is slot and mel._clip is slot.clip)
tap(cs, 'cc', 93)
song.view.selected_track = song.tracks[4]; song.view.highlighted_clip_slot = song.tracks[4].clip_slots[0]
poll()
check('selecting another track in session mode does not move the melodic lock', mel._track is T2)
tap(cs, 'cc', 96)
check('melodic comes back on Track 3', song.view.selected_track is T2 and mel._clip is slot.clip)
song.view.selected_track = song.tracks[4]; song.view.highlighted_clip_slot = song.tracks[4].clip_slots[0]
poll()
check('selecting Track 5 while in melodic locks to it', mel._track is song.tracks[4] and mel._clip is song.tracks[4].clip_slots[0].clip
      and 'track "T4"' in c.messages[-1], c.messages[-1:])
song.view.selected_track = T2; song.view.highlighted_clip_slot = slot
poll()
tap(cs, 'cc', 94)
check('Sequencer button -> drum sequencer', cs._main_modes.selected_mode == 'note')
tap(cs, 'cc', 96)
check('Projects -> back to melodic', cs._main_modes.selected_mode == 'custom')
tap(cs, 'cc', 4)
check('Volume from melodic -> session + volume faders', cs._main_modes.selected_mode == 'session' and cs._mixer_modes.selected_mode == 'volume')
tap(cs, 'cc', 96)
check('melodic drops the faders', cs._mixer_modes.selected_mode == 'track_select')
tap(cs, 'cc', 93)
check('Session -> clips', cs._main_modes.selected_mode == 'session')
f = song.tracks[cs._session_ring.track_offset].clip_slots[cs._session_ring.scene_offset].fired
tap(cs, 'note', 81)
check('session pads launch clips again', song.tracks[cs._session_ring.track_offset].clip_slots[cs._session_ring.scene_offset].fired == f + 1)

print('\npassed %d/%d' % (sum(results), len(results)))
print('log warnings/errors:', len(Collect.records))
for r in Collect.records[:3]: print(r[:3000])
