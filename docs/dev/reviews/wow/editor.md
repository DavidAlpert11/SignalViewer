# editor: what leaves (v1.62.0, 1440x900, English, light)

I did not write `lab/reports/editor.md`, because my harness forbids report files. Save this text there if you need it. Nothing in the repo changed and my server is stopped.
Pictures are in `/tmp/claude-0/s/803361011348/scratchpad/lab/editor/` (`NAME.png`). "After" was measured by hiding the elements in my browser and running `count()` again; "est." is arithmetic. Lists refill from below the fold, so visible drops look smaller than the real cut.

## Main point
**No screen has a largest thing.** After the start (18 px), 12-15 px is the biggest text everywhere, and it is often "Signal Viewer v1.62.0 Recordings". Cutting makes room, but the answer line must also grow.

## Table (controls / words)
| Screen | Now | The one question | Biggest now | Should be | After |
|---|---|---|---|---|---|
| Start, no recents | 38/270 | How do I open my file? | "Drop data files here", then six example cards | Same, with Open files beside it | est. 25/165 (with recents 44/277 → 31/173) |
| One recording, just opened | 58/81 | What is in it? | An empty plot frame | The first plot, already drawn | 48/70 |
| One recording, plotted | 58/71 | Does pitch follow its command? | The plot (good) | The plot | 48/65 |
| Two recordings | 68/91 | What differs? | Plot of A alone; B is not drawn | A and B on one plot | est. 58/80 |
| Flight log + map | 116/210 | What happened in this flight? | Four equal plots | Map and the vibration spike | 100/193; est. 97/188 with the trail slider, tab ▾ and *All + cursor* |
| Data panel (log) | 28/104 | Which signal? | List (good) | List | est. 26/103 |
| Create | 13/44 | Which operation, on what? | Seven equal fields | Operation + signal | est. 8/25 |
| Compare | 20/98 | How do they differ? | Three setup blocks | Verdict sentence | 16/79 |
| Investigate, empty | 6/92 | What changed here? | Three explanations | One sentence, one button | 3/54 |
| Messages, no bytes | 30/198 (whole screen) | Which signal carries bytes? | Two texts saying the same | The picker | 29/104 |
| Checks (CSV) | 13/143 | Is it OK? | Two boxes saying "nothing found" | One verdict | est. 9/95 |
| Inspector | 10/56 | What are the numbers? | Headings | Cursor values | 6/41 |
| File menu | 8 rows | – | – | – | 11 (takes in Refresh, Clear, Live) |
| Help menu | 10 rows | – | – | – | 6 |
| Plot right-click | 8 rows + 28 in submenus | What can I do here? | – | – | 8 + 26 |
| Settings (dialog) | 35/209 visible, 184/943 in all | Where is my setting? | Search (good) | Search | unchanged |
| Report, made | 52/209 | What do I send? | The code column | The preview | 50/190; Preview first cuts far more (not counted) |

## What leaves

### Every screen (top bar, stage, timeline)
**Gone**
- *v1.62.0* badge: opens Settings ▸ Updates (`09_version`); the version is also in About (`43_about`). Loses: support callers, who use Help ▸ About.
- Data *▾*: duplicates File ▸ Open files / Recent files (`12_plusmenu`, `12_file`). Costs one more press.
- Tab *▾*: "New tab" is the *+*; "Open a template…" opens the same dialog as "All templates…" (`20_alltempl`, `20_alltempl2`). On logs *+8 views* opens this same menu (`35_views`).
- Status-bar *T1*: with the Inspector open, the cursor time shows four times (axis tag, timeline, Inspector, status bar: `17_cursor`). Loses: nobody. Keep ΔT there with two cursors when the Inspector is closed.

**Behind More**
- *Refresh*, *Clear ▾*, *Live* → File. Refresh mostly answered "not changed on the disk" (`20_refresh`). Loses: people re-running a simulation, who keep F5. While live is on, its amber button stays.
- *Link time ▾* (two rows, `12_linkopts`) → ⋯.
- *×1* and *All + cursor*: show only after Play (tried, `70_play`). Loses: people setting speed first; one press.
- *Make the timeline smaller* → ⋯ (tried, `70_small`).

### Start
**Gone**
- "Every example… is also in Help ▸ Examples", and the cards *Name your signals*, *What can it do?*, *Tour*, *User guide*: all in Help (`02_start_clean` beside `05_help`). Loses: first-day users. The tour still starts by itself.
- *I have results / Run my program*: these are the Sweeps tab. *I have results* opened it (`08_results`); I did not press the other.

**Behind More**
- Six filter chips → one *All 22 examples* (`53_all22`).

**Shorter**
- "CSV, Parquet, MATLAB, HDF5, CAN + DBC, ROS 2, flight logs (ArduPilot, PX4, MAVLink) - or your own format. Files stay on this machine." → "CSV, MATLAB, HDF5, CAN, ROS 2, flight logs. Nothing leaves this computer."

After: `53_start_after`.

### One recording
**Gone**
- Chip *1 command / response pair*, only while the plot is empty. It and the *Command and response* button draw the same two lines, with **swapped colours and different tab names** ("Commanded / measured" / "Command and response"): `m4`. Loses: nobody; the row returns once something is plotted.

**Behind More**
- *Why?* → the file's right-click ▸ Found in this file.

### Flight log + map
**Gone**
- *28 findings* pill: opens the same Checks panel as the rail badge (`32_logpanel`, `32_pill`).
- Map *+ −*: the wheel zooms (`44_map0`, `44_map1`). Loses: trackpad and touch users, so show them on touch.

**Behind More**
- *Story*, *Colours*, *+ Add an object*, the *Trail* row → Map tools. I opened Story and Colours; Add an object and Trail I only saw, so try them before moving.

**Shorter**
- Opening card: "Next: the log has 3 findings worth a look · Log panel" → "3 things to look at". No panel is called "Log"; the link opens *Checks*.

**Not cut:** the mode band under each plot. It lines up with that plot's axis; the top strip does not.

### Create (tried: preview, create, several: `70_preview`, `70_created`, `70_several`)
**Behind More**
- *Result name*, *Unit*, *This signal / Each of several*, *a signal updated slower…*. Loses: batch users; two presses.

### Compare
**Behind More**
- *Compare against* + *Reference run* + *Compare over* → one line: "B against A, whole recording ▾". I tried Segment and Reference (`70_segment`, `70_ref`). Keep Segment easy to find: it is a real answer.
- *Export CSV* → into *Table of all signals*.
- *Set a tolerance…* stays at the panel's foot, under "Tolerance and alignment".

**Shorter**
- "differs by 11 % RMS on average · most in gyro_q" → "**B runs 1.7 s later. Align, then compare.**"
- "Click a signal: the Similarity tab shows it · Shift+click: a new plot here" → "Click a signal to see it".

### Investigate
**Behind More**
- *My investigations*, *My conditions*: when empty, only "Add from a file…" works (`70_investigations`, `70_conditions`). Show them once something is saved.
- *Runs matrix*: with two files and no conditions it lists only their names (`24_matrix`). Ctrl+K does not find "runs matrix", so **add it there first**.

**Shorter**
- Three paragraphs → "Put two cursors around the moment (D), then press What changed?"

### Messages
**Gone, while the picker is open**
- *+ Add a stream* and "The app found no byte stream…": the picker says both (`19_Messages`).

**Shorter**
- Structure library text → "NMEA is built in. Yours are in this folder."

### Checks
**Gone**
- Grey box "Nothing found… nothing judged yet": repeats the green box below it (`19_Checks`).
- "No limits set on this file's plotted signals."

**Behind More**
- *Copy as an issue*, *Not a problem here*, *Never for this signal* → each finding's ⋯. I did not press these three; try them first. *Plot* stays.

**Shorter**
- "Requirements: a <name>.checks.json beside the recording…" → "Judge against requirements…"

### Inspector
**Gone when empty**
- SIGNAL section. Clicking a chip opens it (`44_chip`).

**Behind More**
- *Active / All plots* (only with several plots), *Add these numbers to the report*. Seen, not pressed.

### Menus
**Help, gone**
- *Copy error details*: *Report a problem…* copies them too (`43_err`, `43_prob`).
- *Updates ▸*: About links to both *How updates work* and *Settings ▸ Updates*. I did not open its "Releases page" row; move that to About.
- *Tour*, *Name your signals…* → *What can it do?* The second is already a card there (`06_what`). The tour is not, so **add it first**.

**Plot ▸ Save, gone**
- One of the two PNG rows: same picture, 2000x800 and 4000x1600 (`pngA`, `pngB`). Keep the large one.
- *Send to Confluence…* until it is set up; today it only says "not set up yet" (`42_confl`). Loses: people who would find it here; it stays in Settings.

**File, shorter**
- "Save as template… (the same view on other files)" → "Save as template…"
- "Live links and settings…" → "Connect a live link…"

### Settings
No cut. I did not try each row, and search and groups work.

### Report
**Gone after the report is made**
- *Automatic report - everything found*: duplicates the banner button (`25_report`), and see bug 4.

**Behind More**
- *A value* block → Insert ▾ (tried; it writes `{{ max({…}) }}`). *LTR* → report options.

**Also:** open in *Preview*, not *Both*. Loses: writers; one press.

## Bugs and contradictions met on the way, worst first
1. **Same data, three answers, after Align.** Compare: 1 different, 1 close, 3 same (`23_aligned`). Report: 3 large, 2 small, 0 same (`26_auto`). First to part: elev_pos at 41.54 s (`23_order`) or pitch at 42.5 s (Report).
2. **Checks contradicts itself.** "28 findings" sits directly above a green "Nothing found" (`32_logpanel`), while the card says 3. On flight_A a green tick says "pitch follows pitch_ref" while Events lists five "pitch not following pitch_ref" (`19_Checks`, `20_ck_Events`).
3. **Compare's headline is mostly clock offset:** 11 % before Align, 3.89 % after.
4. **Pressing *Automatic report* on a made report inserts its parts again:** 657 → 1272 characters, `[[bottomline]]` twice (`26_auto2`).
5. **A full file path + Enter in Open files says "Folder not found"** while suggesting that same file (`10_path`).
6. **Messages says "Open a file first."** with a flight log open (`41_Messages`).
7. **Undo after *Statistics of the shown window* removed the whole plot** (`17_stats` → `18_now`). Seen once.
8. ***ArduPilot · Full review*, the best first button, vanished** after I visited Checks and closed the card (`31_copter` → `33_now`).

**Good, leave it:** clicking a signal in Compare draws A and B together (`24_sim`). That is the picture "two recordings" should open with.

## What we may not know
- Do people read a green box as "the test passed"? It means only "no gaps in the file".
- How many ever press Refresh, Live or Clear? The app is offline, so nobody can count. Ask five users before moving them.
- Does the same signal changing colour with the button used mislead someone comparing two screenshots?

## Top three
1. One verdict per screen, in the largest text; fix bugs 1-3 first, or we enlarge a contradiction.
2. Draw something on open: the pair for one file, A and B for two.
3. Move Refresh, Clear, Live and the version off the top bar: four fewer controls on every screen with a file open.
