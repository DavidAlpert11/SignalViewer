---
description: "Everything Signal Viewer does: file formats, plots, formulas, comparing runs, checks and requirements, flight logs, map and 3D, sweeps, reports and the command line."
---

# What works

Every feature, area by area. Each one is covered by an automated test that drives the real UI
(`tests/e2e/`), next to the backend tests, the [numerical validation](validation.md) and the
[checks on logs from real vehicles](development.md#tests-numbers-and-real-logs). New to the app? Start with the
[user guide](GUIDE.md).

<div class="grid cards sv-toc" markdown>

- :material-folder-open: [Opening files](#files)
- :material-file-document-multiple: [File formats](#formats)
- :material-chart-line: [Plots and the screen](#plots)
- :material-cursor-default-click: [Reading values](#values)
- :material-function-variant: [Math and analysis](#math)
- :material-compare-horizontal: [Comparing runs](#compare)
- :material-clipboard-check: [Checks and the file](#checks)
- :material-airplane: [Flight logs](#flight)
- :material-map: [Map and 3D](#map)
- :material-tune-variant: [Sweeps: a sweep's results](#sweeps)
- :material-file-chart: [Reports, sessions and templates](#reports)
- :material-console: [Command line and automation](#cli)
- :material-cog: [Everything else](#general)
- :material-keyboard: [Keyboard](#keyboard)

</div>

## Opening files { #files }

![The welcome page: the ways into Sweeps and the examples by area in front, the recent files beside them](images/69_welcome_gallery.png){ .sv-shot loading=lazy }

![The welcome screen and the smart start after the first file](images/14_smart_start.png){ .sv-shot loading=lazy }

### Welcome screen

- Recent files and recent sessions, one click to reopen; missing ones are marked and can be forgotten
- **Get to know it** (owner, 2026-12): beside the examples, *Name your signals* (under them) and **What can
  it do?** - every ability (30) by task, each with where it lives in the app, *Show me* (its example, with its guided
  line) and *Open* (the place itself); a search over them. Also *Help → What can it do?* and Ctrl+K (each ability by its
  words). Tour and User guide beside them
- **Every ability can be found** (DS1): Ctrl+K finds commands by what you want to do in English and Hebrew
  (*difference*, *average*, *remove line*, *rename file*) - commands before signals, the selection's operations first;
  a command whose need is not met (two lines, a span, two recordings) is listed greyed with what it needs. *Help ▸ What can it do? ·
  How do I…? · What's new*: its *How do I…?* tab (about thirty tasks step by step, each with *Do it*; also rows in Ctrl+K) and its *What's new* tab (each version's
  changes; opens once after an update). Two lines or more selected: *N lines selected · A − B · Operations ▾ · ×* in the
  plot bar. A greyed menu row says why. One-time tips after a first step (*Settings → Show the tips again*). A filter on
  the keyboard shortcuts and a search in the user guide (F1)
- **Examples by area** ([the list](examples/index.md); *Help → Examples*, six of them as cards on the welcome screen): each is a short finished story with a known answer that gathers one area's abilities - it opens on a prepared layout in your language (Undo: an empty plot), a guide line of two or three steps above the plots says what is on screen and its button does the next (*Show the result* does the rest), a written report with its numbers filled in, and a closing *try it on your own data*. First look (an ArduPilot flight log, a pump on a test bench); a model against its requirements and reality (a Simulink servo with an HDF5 process model, a homework step, a model against its flight, guidance-control-navigation end to end, one simulation in five files for three scenarios, a bridge inspection, exterior ballistics); find what went wrong (a known fault in three runs, an engine on a dyno - maps, spectrum, spectrogram, envelope); bytes, messages and buses (a serial link, a GPS receiver's NMEA, a CAN bus with its DBC); a report and its template; many runs in Sweeps (which settings hold, working assumptions, a folder of recordings, the smart sweep, an envelope run round after round)
- One frame for the workspaces (1.36): Investigate (while *What changed* is shown), Messages, Checks (with its ⤢) and the Report are pages in the plots' place - a head with the page's title, an index column (streams, conditions, the file's sections, the report's parts) and the thing worked on beside it; an action that needs the plots (a new tab, the cursor moved) brings them back with the panel beside them; the ⤢ / ⤡ is remembered. The Inspector belongs to the plots and is not shown beside a page. Sweeps' steps row is its page head, with the study's name
- An empty start (1.40) is the welcome alone: no plots' bar, the side panel closed until a file opens or a panel is chosen (the rail stays)
- The top row's middle (1.40): the work's name - its session file or *Untitled*, a dot while unsaved, a click saves it (Ctrl+S); in Sweeps the study file's name the same way, closing asks about an unsaved study too - and the search for every command and signal (Ctrl+K)

### Files

- The file dialog sorts by last modified (newest first, the default) or by name, with a date column
- A file dragged in opens from its original (desktop window: the real path; otherwise found by name + size + modified time, one exact match only), so refresh and live mode follow it; only when it cannot be found is a copy used (marked "copy", with *Choose the original file…*)
- CSV (auto-detect delimiter/header/time column, Excel BOM, text columns skipped, unsorted time sorted; a file with no header keeps its first row as data, the columns named Col0, Col1…; a file that is not UTF-8 is read as Windows-1252, or Windows-1255 when its first lines hold Hebrew letters, and says which) and MATLAB .mat v5 / v7.3
- Built-in file browser
- Drag & drop onto the window
- Import options with live preview
- Load report after opening (what was skipped and why)
- Rename, description, reload, replace with another file (plots keep their signals)
- Time offset per file (badge in the list)
- Link plots: a signal is added to and removed from the plot together with the same signal of every other file - signals made from it too (toggle in the file panel, saved with the workspace)
- Link operations, on its own: a change on a signal (ƒ) - set, stacked or removed - or a new signal made from it (Create signals, *Create signal ▸*) is made on the same signal of every other file; with Link plots on, the new ones join the original's plots (toggle in the file panel, saved with the workspace)
- Linked files (IV4): *Files: every file ▾* under the link buttons (or Ctrl+K *Linked files*) ticks the files Link plots and Link operations act on; a file opened after the plots were built offers *Add its N signals to the plots* (one Undo; *Always* in Settings); a file outside the linked ones is told so, with *Link it and add its N signals*
- *Make also for ▸* (a made signal's menus, the Inspector, Ctrl+K): one file, *Chosen files…*, *Every file*; with two or more recordings open a made signal's name ends with its recording's letter (`… · A`, its copy `… · B`), a copy shares the original's line style, and hiding a recording hides the lines made from it
- Files that look like they go together are asked about (IV4): *One recording, in parts…* (the Join dialog, its files ticked) or *Runs of one system* (nothing joined, remembered with the session, *Compare: where they parted*); a joined recording takes another file in or lets one go
- Opening a file does not plot anything until you choose
- Damaged files (cut off by a power loss, bad bytes, a block of zeros) open with what is still readable, with a note; a `.mat` cut off while MATLAB saved it keeps every complete variable
- In the file dialog Shift+click selects a range and Ctrl+A every file shown; each use (open files, save a session, a report, an image) keeps its own last folder, and a first save starts where the data is
- Opening a file that is already open reads it again from the disk (*Open another copy* on request)
- Several files opened together: the start card names the next step (compare them), and the empty plot offers *Compare open files*
- The timeline maps the recording: the active plot's first line drawn faintly along it, and what the plots show as a window on it - drag it to move along the recording, pull an edge to zoom, double-click it for everything; Backspace undoes a move (1.25)
- A flight log's health check findings, once the view is open, wait beside the timeline as *N to look at* (they no longer cover a plot; a click opens the list, × puts it away) and each is a ◆ mark on the timeline - a click plots its signals in a new tab (findings close together: one mark, a list)
- *New folder* in the dialog (saving: straight into it); on a file or folder *Rename* (F2) and *Delete* (Del: asked, then to the recycle bin - Windows, macOS, the freedesktop trash on Linux); only in the user's own folders (home, data drives), never a file open in the app
- Places beside the folder: the folders of the open files, favourite folders (★ next to the path; drag to reorder), recent folders, home / Desktop / Documents / Downloads and the drives
- Ctrl+P: quick open of recent files and folders
- **A time column that names its unit opens in seconds** (`time [ms]`, `t_ms`, `stamp_us`, `Time (min)`): a note says so when the file opens, *Time axis…* shows the conversion and takes it back (*as written*); a session saved before keeps the time it was saved on. A time that is a clock's (seconds since 1970, a column of date-times) says the date it starts at - in the note and in the report; a clock time written as text (10:00:00.250) is the time, through midnight too, with its `Date` column joined to it; a clock's time axis reads as the time of day (*2026-03-01 10:42:07*), and beside a file that starts at 0 the notice offers *Start each file at 0*. Several recordings appended into one file (the time starts again) are said, and *Open as N files* opens each part as its own
- **Time axis…** (right-click a file): another column as the time (CSV / text, MAT, Parquet), its unit - ready conversions (ms / µs / ns / min / h → s, s → ms / µs / min) or any scale, a separate scale for columns with a time of their own - and the offset; checks before the change (goes up and down, repeats, missing values, gaps, the unit the name says) and what it changes (plots showing the column, new signals and edits computed against time, other open files); the same change on linked files; one Undo. Kept in the session, in refresh and in live mode
- Columns with a time column of their own (found by name: *Speed* + *Speed_time*, *msg.roll* + *msg.time_boot_ms*, or alternating *time, Speed, time, RPM*) are drawn against their own time – CSV / text, MAT, and a *.tlog* that is a text table (*Import options* to turn it off)
- Signals at different rates in one CSV table (one time column, empty cells where a signal did not come): each column keeps only its own samples - a slower signal, or a fast one skipped where only others came; a real dropout of a dense signal stays a gap, and so does one of a slower signal (*Import options* to turn it off; [how to record](csv-time-series-viewer.md#signals-at-different-rates))

### File list

- Every signal with its unit (kept apart from the name, never cut off), its sample rate (wider panel, and the tooltip with the number of samples) and a small picture of the whole signal (spikes included; only the rows on screen fetch theirs)
- Checkboxes only while signals are selected (Ctrl + click; Shift + click or Shift + drag for a range - each new press of Shift adds another range; *select all* of a search, or a group's own checkbox / Ctrl+click on the group for all of it): plot them (one undo step), change them (`x*8`, `sin(x)`, `sin(x) + Speed` – x is each of them in turn, Speed the one of its own file), or make new signals from them; a right-click on any selected signal offers the same for all of them. After an action the selection stays for the next one, and the next Ctrl / Shift + click starts a new selection; Esc clears it
- While searching, files and groups of the results can still be closed and opened, or all at once (*Collapse all* / *Expand all*)
- **Files of one flight joined from the list** (MR6, [the guide](GUIDE.md#one-flight-in-several-files)): select two files or more (Ctrl+click their rows; *N files selected*), right-click → *These are one recording (join)* - one Undo; also in Ctrl+K and a file's menu (*Join into one recording…*). Files the offer found (*N files look like one recording… Join them?*) keep a small *Join?* chip on their rows after the offer went - a click joins them. A joined recording lists its files under it, folded (*Its files (n)* - open and unchanged), and its menu has *Split into its files*
- A flight log with more than 40 signals lists its groups closed, except those with signals on the tab's plots (more than 200 signals: all closed); the template suggestions fold away once something is plotted (*▸ Templates (3)* opens them)

![Two simulations of five files each, joined: two recordings, each one tag and one colour, its files listed under it](images/71_join_files.png){ .sv-shot loading=lazy }

### Found in this file { #found }

- **What the app does by itself, said at once (AU1).** Below the file list one quiet line names what was found in the
  newest file from its signal names - command / response pairs, objects with a position, truth vs navigation of the
  same platform, modes (text columns), sensors in several copies (`IMU[0]` / `IMU[1]`), actuators, byte columns, an
  envelope of three or more runs - each one click (a pairs tab; the objects on a map; *Compare objects…* opened on the
  truth and the navigation system with position, velocity and attitude errors; the modes as bands; a plot per field
  with every copy; the effort template; Messages; the envelope template). *Why?* names the matched signals; a used
  chip goes; × hides the line for that file, remembered by its name. The file's right-click menu (*Found in this file
  ▸*) and Ctrl+K list the same finds.
- **Help → Name your signals (AU4, MT4):** every find, the names it recognises (read from the tables the finders use),
  a tick per find to build your own header, *Make this recording* (made-up data with exactly those names, opened at
  once), *An end-to-end recording* and *Save the guide…* (the whole guide as Markdown, in the app's language) - see
  [Name your signals](naming.md).
- **More finds (MT3, N1-N10):** positions named `posx` / `posy` / `posz` (ECEF, ENU or NED decided by their values);
  angles worked out from a quaternion; *Check the navigation* (the position against the velocity, the velocity against
  the accelerometers, the attitude against the gyros - each a signal with its limit); *End to end* (N16: every stage of
  the chain checked on its own and a tab per stage - see below); points aimed at - target, impact, waypoint, a commanded position -
  drawn on the map as points when they hold between steps.
- **The guidance-navigation-control chain end to end (N16):** from the names alone (Help ▸ Name your signals ▸ *What
  to record at each stage*) the app finds the 6-DOF, its model data, the sensors, the navigation solutions, guidance
  loops (acceleration per axis, altitude, climb, speed, course, path - and the TECS speed weight per mode), attitude and
  rate loops, servos and a mixer, and checks each stage on its own, on every sample: the 6-DOF's missing values, gaps,
  jumps, bounds (roll, pitch, alpha, beta, load factor, body rates, speed - Settings ▸ Events found by themselves), not
  below the start, no energy gained at idle, the mass never growing, its position against its velocity; the model's data
  (a parameters file beside the recording, `<name>.model.json` / `.csv` / `.m`, or `aero.*` signals) for physical sense -
  signs and usual ranges of the coefficients, the inertia triangle, the static margin, the CG between its limits and
  ahead of the neutral point, thrust rising with throttle and falling with speed; each sensor's bias, noise, delay, rate
  and gaps against the truth; each navigation solution against the truth, the other solutions, itself and its IMU, and
  the IMU integrated with the GPS; how each loop follows per mode (a response closing at its own rate limit is a
  limitation, a loop not in control in a mode - or handed to another by the speed weight - is not counted); the path
  against its waypoints (passing distance, cross-track - a leg flown as an orbit is not judged) and its target (miss
  distance); servos' delay, rate limit and saturation; the mixer's matrix fitted from the data, its type (quad X / +, hexa,
  octo, V-tail, elevon, conventional), each output's fit and saturation. Each element ends sound, a limitation, doubtful,
  an error or not checked (with what to record). *End to end* opens a tab per stage, each plot titled with its status; the
  report's `[[chain]]` and the ready *Flight end to end* (1.57: the trajectory first, then each stage in the order of the chain) write a section per stage and the final table - which part has errors or
  limitations. Since 1.55 (GN) every stage is checked in full: each navigation solution's lanes and resets, the guidance and control laws per mode (P / PI / PID terms, integrator wind-up and resets, axis coupling), the mixer's round trip (rank, leak between axes, outputs lost), its signs and its matrix against the model's, what it gave up under saturation; units across the chain (a factor of 57.3, 100, 3.6, feet, knots, g between two stages that carry the same quantity, a sign or an axis swapped, a height offset, an angle wrapped differently, a time base); and frequency sweeps (ArduPilot's System ID, or a chirp found in a setpoint) - each sweep's response, bandwidth, delay, resonances and, around a loop found closed by coherence, gain and phase margins (`[[chain response]]`). Each navigation solution is also compared with its IMU integrated alone, with no GPS, from the solution's start - how fast dead reckoning drifts, and the accelerometer bias that is worth (`[[chain imu]]`). The document's `[[profile X]]` - in *End to end*, the kind the map's objects were set to - gives the chain that platform's limits and mixer.
  The example *guidance, control and navigation - end to end* has a fault planted in each stage.
- **An inspection mission end to end** ([guide](inspection.md)): a **site file** beside the recording (the structure's
  bodies, the points to inspect, the sensor, the limits) adds a ninth stage, **Mission** - which points the sensor really
  saw and why the others were not, the nearest to each body, and what the vehicle believes it inspected against what it
  did; over several recordings (Monte-Carlo), in how many the coverage was reached and in how many there was a collision,
  with the 95 % interval. The structure is drawn on the maps (an area place with a top height is a body in 3D).
  **A 3D model at a place**: an OBJ, STL or glTF (.gltf / .glb) file, with its materials' colours, put at a latitude, longitude and height with a heading and a scale -
  on the 3D map, as an outline on the 2D map, in the report's 3D scene, and checked by the mission.
  **The physical model from the flight** (`[[chain identify]]`): thrust, drag, each axis's authority and damping and
  each loop's time constant fitted from the recording, and the factor to put on each parameter of the model.
  **The model against reality** (`[[chain fidelity]]`): the simulation against the test, measure by measure, the different
  ones first with what in the model to check. The example *a bridge inspection - simulation and field test*.
- **Where it would land if it fell now (N16b):** the shadow of a track - at every moment, where a ballistic fall that
  began then would reach the ground: an impact point on the map that moves with the time, for the objects you choose
  (the map's ⋯); at the end of a recording cut in the air (a crash, a power loss) it is where it came down, and
  *End to end* draws that whole fall ([Maps](maps-and-3d.md#to-the-ground)).
- **Mark the events as findings (N16c):** ☆ on an event in Checks ▸ Events (or *Mark the warnings*) makes it a finding over
  its time; the report's `[[findings]]` lists them, and the ready report *End to end* has a section for them.
- **The report's panels sized by dragging** the lines between the library, the text and the preview (kept on this computer).
- **Events found by themselves (N6, N8):** for any file, in Checks ▸ Events and with ] / [: a response not following its
  command (shaded on its plot; the threshold never goes below 3 times the pair's own noise), a loop not in control (a mode where the response goes its own way, a frozen command -
  information, not a warning), state changes, command steps, a navigation solution far from its truth or not agreeing
  with its IMU. Every threshold in Settings ▸ Events found by themselves - also the chain's (a sensor's bias against the
  truth, the magnetic declination, the 6-DOF's bounds), a flight log's health and any file's own check; *Kind of
  vehicle* (aeroplane, multirotor, missile, ground vehicle) sets the groups for that kind at once; *What the names
  told* lists every commanded / measured pair with where it came from - *Not a pair*, *Add a pair…*, *Mark a signal…* (left out of
  what is found, or read as a state) and its own Undo write the recording's names file (`<name>.names.json`, or `names.json` in its folder), read by the checks, the
  chain, the dashed setpoints, the report and the command line (`--names`); the same file can name an object the
  names do not tell (Objects ▸ *Advanced…* ▸ *Keep with the recording*: by its signals' names, found by itself on every
  recording with them - the app, the report, the command line), a found object's class (`"roles": {"SIM": "truth"}`)
  and a signal's unit (`"units"`), each listed there; a finding that is expected can be set
  aside - *Not a problem here* (this recording) or *Never for this signal* - into the same file, counted apart under
  *Set aside (n)* (*Bring back*) and in the report; a recording can
  carry its own in a thresholds file (`<name>.thresholds.json`), shown, written and removed in Checks, read by the
  reports and the command line.
- **The history of a rig (OR-N4 / OR-N5 / OR-N3):** every recording the app or `check --auto` checks is kept as one
  row of a small local table (the app's folder: its verdict and each signal's mean, spread and extremes). A file with
  the same signals as one opened before says, when it opens, what changed against it ("Gain 1.5 higher, 2 new
  findings"), *Compare* one click away. Checks ▸ *History of this kind of recording* lists them, says which finding
  began when, and *Mark as a good run*: from three good runs on, a signal outside what they did is a finding ("outside
  what your 3 good runs did" - each signal's extremes and mean over the whole recording). `signalviewer-cli history FILE
  [--good]` prints the same.
- **Units understood (OR-N6):** the unit at the end of a name (`Speed [km/h]`, or the names file's `"units"`) is used
  where two signals are compared - a command against its response, one signal in two files (Compare), a signal against
  a checks file's limits (`"unit"`): converted when both name a unit of one kind (deg / rad, m/s / km/h / kt, bar /
  mbar / psi, °C / °F / K…), said when only one names its unit or when they cannot be converted.
- **Several signals at once (MT6):** a selection pairs by itself - two files or two groups by name, one name difference
  (`vx` with `vx1`), or two Shift runs in order - *Differences* / *Sums in pairs* or any other operation, one group.

### Import settings

- Settings chosen in *Import options* are remembered for that folder. Auto-detection still comes first; the remembered settings are used only when auto-detection does not recognise a file (so other files in the folder are never misread). A note says when they were used, with *Forget*

### Opening from outside

- Open with in Explorer (the installer offers it for .bin, .tlog, .ulg, .mcap, .mat, .csv, .parquet, .h5 and makes .svsession sessions open with the app; your default programs stay as they are) and `SignalViewer file…` on the command line: when the app is already running the files open in it (its window comes forward) instead of in a second app; several files chosen together end up in one app; `--new-window` for a separate one

### Refresh & live

- Refresh all files (the top row's *Refresh*, F5 / Ctrl+R): files unchanged on disk are not read again. Each file's row shows when the version on screen was saved to the disk (hover: when it was read); a file saved again since turns amber (↻) - only its date is checked, every few seconds - and a click or F5 reads it; the message after a refresh says per file whether it was read again (and when that version was saved) or not changed on the disk. Live: refreshes every file first, then once a second reads only what was added (CSV rows, .bin / .tlog messages; a MAT, ULog, MCAP, HDF5 or Parquet file is read again once it is quiet for a moment, and at least every 2 s while a program keeps saving it). A green dot marks files that are still being written; the status bar shows "2 of 5 updating". Settings (▾ next to Live): stop after N s without new data (10 s – 15 min, or never; default 1 min), new files in the same folders with the same name pattern (run_013.csv after run_012.csv, 00000043.BIN): ask / open automatically / ignore, follow last N seconds. Files opened during live mode are followed too. A time (cursor) at the end of the recording moves on with the newest data, so the values read at it and the objects on the map and in 3D show the latest state (live mode puts it there when it starts; a time moved back stays, End follows again); an object whose track ends a moment before the newest data holds its last state. Try it without a logger: `python tools/live_demo.py` writes an aircraft and a ship that keep moving

### New runs, same work

- Replace the input files… (file panel, command palette) or Open a session with new files… (command palette, or the icon next to a recent session on the welcome screen): the same layout, formulas, edits (ƒ), axes and cursors with new input files
- For each file the newest file in the same folder with the same name pattern is suggested (run_012 → run_013), or choose any other
- Before opening, each new file is checked for the signals the work uses (missing ones are listed)
- Copy the work to another file… (right-click a file): a file already open, or one to open, gets that file's work, each part on its own - its changes (ƒ), the signals made from it (derived of derived too), its signals in the plots (on the same plots to compare, beside each plot in the same tab, in a copy of each tab that uses it, or not at all); the original stays as it is, and it can be repeated for more files. Suggests the open files and the newest file with the same name pattern, checks the target first, and can turn on Link plots and Link operations (each on its own) for what comes next
- A new signal made from two files belongs to one of them: the sources written with their file (`{run_b.csv:Speed}`, in an expression of x or a Formula) and a Compare difference's baseline are kept (`params.pinned`), the others say whose it is - so Copy the work, Link operations and Clear this file handle it like any signal of that file. Signals of two files with no recorded intent are listed in the copy dialog, each made for the new file when ticked
- Clear this file ▸ (right-click a file): its signals out of every plot, its changes (ƒ) undone, the signals made from it deleted - each on its own or all; the other files keep their work; one Undo
- *Its signals out of this tab's plots only* (LY4) in the same menu: the tab on screen only; one Undo. Closing a file says *N lines in M plots were removed*, with Undo that opens it again
- Replacing the current files offers *Back to the previous files*

### Start over

- *Clear ▾* in the top row, while files are open (Ctrl+K; the ⋯ above the plots: *Clear all plots* of this tab, and *Back* to the previous zoom): this tab's plots
- The other tabs
- All tabs (one empty tab)
- All the work (1.40): tabs, notes, conditions, message streams, lanes, the investigation's steps, derived signals and in-place edits; the files stay open - each undone by the toast's Undo or Ctrl+Z
- Clear everything (with confirmation): closes all files too, and every panel's results about them (1.40) — files on disk are never touched
- Closing one file takes its byte streams, its lanes and every panel's result about it with it (1.40)
- A splash while the app starts (1.40): the window shows it at once, the server starts behind it; the page shows the same while it loads
- The app starts completely empty (1.40); *Continue where you left off* (the start page, *File ▾*, Ctrl+K; Sweeps' start page) opens the last work in one click; a reload of the window keeps the work, with its zoom and cursors

## File formats { #formats }

### MATLAB / Simulink (.mat)

- v4, v5, v7 and v7.3 (HDF5 inside); every numeric vector, struct fields as `parent.field`, matrices a signal per column
- Simulink's *Structure with time* (To Workspace, scopes): each signal on its own time (multi-rate kept), named as the
  model names it - `plant.pos` from its `signals.label` (or the block's name), not `plant.signals.values` (1.38)
- A variable with a time of its own by name (`Speed` + `Speed_time`), else the shared `tout` / `time` / `t`
- MATLAB objects only MATLAB can open (a Simulink `Dataset` - `logsout`, a `SimulationOutput`, `timeseries`) are
  named in the note after opening; `tools/matlab/sv_export.m` saves them as a plain struct the app reads
- Scalars and short texts (gains, a mass, a case name) are the run's parameters (*Checks ▸ Parameters*)

### ROS 2 / Foxglove (.mcap)

- Every numeric field of every topic becomes a signal (`imu/accel.vector.x`), each topic on its own time (the recording time, seconds from the first message)
- ROS 2 messages (CDR, decoded from the definitions stored in the file – no ROS installation needed) and JSON channels
- A ROS time (`header.stamp`) becomes one value in seconds, text fields become states with their texts, true / false 1 / 0, short arrays one signal per element
- Images, point clouds, maps and other bulk topics are not decoded, arrays over 16 values and byte blobs are left out, other encodings (protobuf…) named – all listed when the file opens
- A recording cut off by a crash opens with everything before the cut

### Parquet (.parquet / .pq)

- Every numeric and true / false column; text and categorical columns become states
- The time: the column you choose, else the pandas index (date-times in seconds from the start), else a column named like a time, else the first date-time column; no time: sample numbers
- Columns of other types (lists, structs) are listed as left out

### HDF5 (.h5 / .hdf5)

- Every numeric dataset (`sensors/imu/ax`), each column of a matrix up to 16 columns (`pos[0]`…), each numeric field of a table (pandas / PyTables / records)
- A group's own `time` / `t` / `timestamp` for its signals, else the file's main time; signals with no time of their length are listed, a file with no time uses sample numbers
- Damaged parts are skipped and counted, the rest opens

### CAN

- Candump `.log`, Vector `.asc` (CAN FD lines too), Vector `.blf` and ASAM `.mf4` (the optional `[can]` extra) and CAN `.csv` (time, id, data) decoded with the `.dbc` files next to the log or in the readers folder: Intel / Motorola, signed, scale / offset, value names, float, multiplexed, 29-bit ids, CAN FD payloads; unknown ids counted - our own decoder (MIT). Example: *Help → Examples → a CAN bus with its DBC* (a car's candump log, the DBC beside it, a wheel-speed dropout found by the requirements; [its page](examples/can-bus.md))

### Your own formats

- A Python file in the readers folder (`~/.signalviewer/readers`) with `@reader(extensions=[".kv"])` returning the time and the signals: those files open like the built-in types (file dialog, drag & drop, Python, command line); re-read when saved; errors name the line; in the app a reader runs in a process of its own - one that crashes Python or never ends (`SV_READER_TIMEOUT`, default 600 s) is stopped and the app keeps working
- Binary layouts (ICD): a `*.icd.json` there describes packets (sync, id, length, header time; fields with type, byte order, scale / offset, unit, bits, value names) and raw recordings open as `<packet>.<field> [unit]` - see [Command line and formats](command-line.md)

### Text values

- A CSV column of text (`IDLE` / `ARMED` / `FLYING`…) becomes a state signal with its texts (up to 1000 different; more → skipped, e.g. IDs). Shown as text everywhere: cursor, legend, hover, value axis. Live mode adds new texts as they appear. Sparse columns (blank cells) keep the last value. The cursor shows the value in force for states (never an interpolation)

### Flight logs (ArduPilot, MAVLink, PX4)

One kind of recording among the others - with its own ready views, its health check (a profile) and its events.

![An ArduPilot log: attitude with the flight modes under each plot](images/07_ardupilot_attitude.png){ .sv-shot loading=lazy }

#### ArduPilot logs (.bin)

- DataFlash logs read directly (no pymavlink): about 50 MB/s
- Very large logs: one pass over the file on several cores without copying it into memory; above 64 MB the values stay in the file until a signal is used (a 16 M-sample signal is read in about 0.3 s) within a memory budget, and fields the log keeps as float32 stay float32 - a 1.2 GB log opens in about 7 s with under 0.5 GB of memory. Its index (time vectors and message positions) is kept in the cache: the same log opens again in a moment (about 0.03 s), only while it is unchanged
- Every message type keeps its own time (TimeUS), so IMU at 400 Hz and GPS at 5 Hz are not resampled onto each other
- Sensors with several instances split (`IMU[0].AccX`, `IMU[1].AccX`)
- Units and multipliers from the log's FMTU/UNIT/MULT (`GPS[0].Alt [m]`, cm → m)
- Flight modes by name (Copter / Plane / Rover / Sub, detected from the log) and EV events by name
- Text fields (MSG…) as state signals
- PARM values and MSG texts in the load report
- Damaged blocks skipped (resync); what the damage made look like data is left out and counted in the note after opening - the message just before a damaged block, and an instance only the damage had (`IMU[149]` next to `IMU[0]` / `IMU[1]`)
- A faulty firmware's message type (1.26) - written with another length than its FMT, an FMT listing more or fewer column names than values, or no FMT at all - is found from the chain of messages, left out by name in the note, and everything else is read; only a log that is mostly damage (under 20 % readable) is refused
- Live mode reads only the newly written messages. Checked value-by-value against pymavlink. Test log generator: `python tools/make_test_bin.py out.bin [--live 30]`

#### MAVLink telemetry (.tlog)

- What Mission Planner / QGroundControl / MAVProxy record from the radio link. Message definitions from pymavlink (ArduPilot dialect), decoded per message type with numpy (a 3.5 MB log in about 0.4 s; values identical to pymavlink). Units converted (degE7 → deg, mV → V, cm → m, cdeg → deg…), enums by name, flight mode by name (ArduPilot per vehicle type; PX4 main/sub modes), HEARTBEAT.armed; arrays per element, unused battery cells → empty; the ground station's own messages left out, other components / vehicles tagged (`ATTITUDE[c154].roll`). Messages that carry the autopilot's clock (time_boot_ms, or time_usec when it is boot time) are placed at their own time, not at their receive time - no radio delay in them. Checks: STATUSTEXT with its real severity, mode changes, arm / disarm, PARAM_VALUE. Live mode reads only new packets

#### PX4 logs (.ulg)

- Read with pyulog: one signal per topic field (`vehicle_attitude.q[0]`, `sensor_gps[1].…` when a topic has several instances), each topic with its own time; navigation state and arming by name; topics without time stamps skipped (reported); a damaged log opens with what can be read - samples with a time stamp only damage can make (after the log's end, a lone one far out of step), damaged parameters and messages are left out and counted; Checks: logged messages by level, parameters with changes and defaults

## Plots and the screen { #plots }

![Four linked plots, two cursors and the statistics between them](images/01_overview.png){ .sv-shot loading=lazy }

### Plots

- Tabs (rename, duplicate, close, close others, drag to reorder; many tabs: an *All tabs* list next to +, the active tab always in view, the mouse wheel scrolls them, Ctrl+PageUp / PageDown, *Go to tab* in the command palette)
- Any layout up to 9 plots (one layout button: the common ones, a grid picker or type rows × columns; drop a signal on a plot's right or bottom edge to split it)
- Shrinking the layout removes the extra plots (Undo)
- Drag the gaps between plots to resize
- Time / X-Y / FFT / Map per plot (longitude + latitude signals; wheel = zoom, drag = pan, double-click = fit; the *Map* background picker - online maps ☁, *My maps*, or the offline map that ships with the app – terrain shading and colour by height, water, rivers, roads and runways, place and airport names in Hebrew or English; detailed for Israel and its surroundings (elevation ~130 m, roads down to regional roads, villages), the rest of the world coarser; it also fills in for online tiles that cannot be had without internet)
- Objects on the map: an aircraft, UAV, drone, missile, ship or vehicle whose latitude / longitude (and altitude, heading, pitch, roll) come from signals – from any open files, filled in from their names (GPS.Lat / Lng / Alt, ATT.Yaw…; MAVLink 1e7 degrees handled) – chosen by typing their names, each with the unit it is in and ƒ to change it on the spot (radians → degrees…) – drawn as an icon at the timeline's time, pointing along its heading or, without one, where it moves; its track follows the timeline's mode; *Track colour*: the object's own, by a state (the flight mode by itself, in the mode lane's colours) or by a value (a colour scale), with a key in the map's corner (3D too) - the plain track of the same position takes the object's colour; follow keeps it in the middle; edit / remove from its chip (Undo)
- 3D view (a plot mode): the earth with the bundled terrain and the same map tiles, the plot's objects as 3D models (aircraft, UAV, drone, missile, ship, vehicle) at the timeline's time with heading, pitch and roll, their tracks, names, and a readout (altitude, height above ground, attitude); altitude given above sea level, above the take-off point or above the ground; a bar to choose the object (its values in a data box that can be hidden: position, altitude, height above ground, heading, pitch, roll, ground speed, climb), the camera – general, or on the object (turning goes around it, zooming goes towards it) – and a second / third object: a dashed line to each with the distance, and in the box the horizontal distance, height difference, slant range and bearing (on the WGS84 ellipsoid); works with no internet (CesiumJS ships with the app, no Cesium ion); on a computer without graphics acceleration it switches to lighter settings and says so
- Own time: a 3D plot can leave the timeline and get its own bar, play and speed (the other plots keep the timeline's; framed so it shows), and go back
- Events: the log's errors, warnings and mode changes as marks on the tracks
- Measure: two clicks on the ground give the distance over the ground, straight and the height difference
- Image: the view as a PNG, at the screen's size or at twice it (for a report)
- Manual axis limits
- Link time and Link values (the plots of a column line up: the same moment is at the same place in each, whatever their units; an *Envelope* plot zooms with them)
- *Link time ▾ → …and every tab* (ANB, UI only): the tab switched to opens on the time window of the one left (one zoom step - Backspace goes back); the cursors are the app's, on every tab
- Drag-zoom, wheel-zoom, pan (Alt+drag or middle button), zoom history (Backspace)
- Min/max decimation that follows the zoom down to raw samples
- Clear plot / clear all (Undo)

### Signals

- Virtualized list (thousands of signals)
- Grouping by name prefix; a big group (12 or more) nests again by the rest of the name (`IMU[0]` ▸ `Acc` ▸ …)
- **My groups**: select signals ▸ right-click ▸ *Group these* / *Add to a group* ▸ *New group…*, named as you like; `/` nests (`Nav/IMU` inside `Nav`). Above the files; drag signals onto a group; rename, take a signal out, remove the group (the signals stay), add the whole group to a plot. Any open file's signals and made signals; saved with the session; Ctrl+Z
- A made signal (Create signals): *Rename…* (the plots, the groups and the signals made from it follow), *Change the formula…*, *Edit how it is made…* (MR9: *Create signals* filled in; Save makes it again under the same name and every plot keeps it) and *Delete this signal* (also the Delete key, also several) - what was made from it is asked about and deleted too; one *Undo* puts all of it back in every plot. The same items on its legend chip and in the Inspector's *ƒ Changes and made signals*
- A made signal changed in place (IV1): *Change this signal* scales, filters or offsets it like a file's signal - each change a step on top of how it is made (the legend's ƒ and the Inspector list them; Undo and *Remove the last step* take one off); it keeps its name, colour and place and still updates when its sources change; a step may use another made signal, one that would make a signal depend on itself is refused with the reason; deleting a made signal another one's step uses asks first, takes that with it, one Undo brings both back
- **Quick operations on the selected signals** (MR10; Ctrl+click rows here or chips in the legend, then right-click one): at the top of the menu, one click each - two selected: A − B, B − A, A + B, A × B, A ÷ B, |A − B| (named in the items, `Roll·A − Roll·B` across recordings); three or more: Sum, Mean, Magnitude ‖·‖, RMS across, *Difference of each from* a chosen baseline (the first, or another; one group); the same signals from two or more recordings: *Difference from A* and, for two, *Differences in pairs*. The result goes into the same plot (from the list: the active plot), one Undo; on the first signal's time samples, the others read between theirs (or at the nearest) - the result's tooltip says which. Everything else stays in *Create signal ▸* / *Create signals…*
- Smart search: substrings, letters in order (“spd” → Speed), one typo (“sepeed” → Speed); exact matches win
- Right-click: add, new plot, use as X, Create signal ▸ (derivative, integral, other operations… – Create signals opens with the signal chosen)
- **Messages in a byte stream** (MSG1): a signal of bytes (or byte columns, one message per row) in the Messages panel, or right-click it ▸ *Decode as messages…* - the header, length, type and checksum found by themselves, broken messages resynced; a tab with the message type, length, interval and checksum good / bad; a stream recorded both ways is split by its direction column (TX / RX); the report part `[[messages]]` ([Reports](reports.md#messages-in-a-byte-stream))
- **The Messages panel** (MSG3): one place for messages - the open files' byte streams with their messages at a glance (count, header, checksum, types and rates; each opens into its definition, structure and actions), the message types of logs and recordings (MAVLink `.tlog`, `.bin`, `.ulg`, link recordings: fields, count, rate; a click plots them), the links running now, and the structure library (NMEA built in, your `.svmsg.json`, the readers folder's ICD layouts) - also offered in *File ▾ → Live links and settings… → Listen to a link* ([Messages](messages.md))
- **Decoding templates** (1.40): a stream's whole set-up (signals by name, TX / RX or a direction column, structures, messages left out) saved as `<name>.svdecode.json`; a file with the same signal names is offered it as it opens and on the Messages page - one click decodes it ([Messages](messages.md))
- **From raw bytes to variables, in four steps** (1.33, [Messages](messages.md#from-the-raw-signal-to-the-variables-four-steps)): a stream opened in the Messages panel shows 1 what it carries (TX, RX, both with a direction signal, a TX and an RX signal), 2 the byte patterns that repeat (header, a message's start, footer - a click uses one) and the first messages byte by byte, each byte coloured by its role - a click on a byte says what it is (the header ends here, the length / type byte, the footer, a value of 8 / 16 / 32 bits, signed, LSB or MSB first, float), 3 each message's values in the first messages as the template changes, 4 the recording - made, saved as CSV / Parquet / MAT / HDF5, plotted, in the report; the whole stream counted by the template
- **A communication channel** (CH, [Messages](messages.md#a-communication-channel-patterns-anomalies-similar-files)): every stream's anomaly count in the Messages list at once; TX and RX made one channel of requests and replies in one click - offered by their names, or because one answers the other, in one file or two, even with the two loggers' clocks apart (*Move <file> by … s*); *The channel* counts every anomaly by kind on every message - bad checksum, broken frame, wrong length, unknown type, counter skip, silence, no reply, sent again, late reply, reconnect, handshake differs (a reply is looked for within 0.5 s, or the stream's own *Reply within*) - and says whose each most likely is (the link's, likely the sniffer's, no effect seen), on a time strip (a click goes there), in a list and as an *Anomalies* plot; what repeats beyond the content in one line; the same channel in the other open files compared by itself (a strip and bars per file, what stands out, what changed in the patterns); the same in `[[messages]]`
- **A stream added or taken away**: *Add a stream* defines any signal of the open files (another TX, another link); each stream's ⋯ - *Start over*, *Forget the definition*, *Remove from the list* (asked first, one Undo). In the structure form each field is one row with its own ✕ (Undo in the notice) and its conversion folded under it; a whole message is removed only from its own button, after a question
- **Messages to signals** (MSG2): a structure - proposed by the app (header, length, type, checksum; fields LSB / MSB first, signed, 32-bit, float, counters, flags) or written by you (a form or JSON, saved in the structure library as `.svmsg.json`), binary or text (NMEA built in) - turns the messages into a recording of their own; a raw `.nmea` file opens as a recording at once ([Messages: from bytes to signals](messages.md))

### Legend names

- One data file → signal name only
- Several files → each recording (a file, or files joined into one) has a colour and a short tag (A, B, C… in a fixed order - the first recording is always the same colour; rename the tag in *File options*, click it in the file list to change the colour): the legend, cursor values, statistics and signal pickers show the tag; the tooltip has the full name and path
- The order of the recordings (LY4): drag a file row's grip onto another, or *Move up* / *Move down* in its menu - the tags and colours follow the order (set by hand stays); one Undo; old sessions open unchanged
- Hide a recording everywhere (LY4): the eye on its row - its lines are not drawn in plots, strips, reports or saved pictures, its chips dimmed, the row says *hidden*; on screen only (not saved), also Ctrl+K; works with *Highlight one recording*
- **The colour rule** (MR1 / MR2), one rule for every way a plot is made (by hand, templates, Compare, the pairs, the demos, reports and saved pictures): lines of **one recording** in a plot are coloured **by the signal's name** - a name takes the next colour the first time it is plotted (from any recording) and keeps it in every plot, tab and recording (a unit after the name, `ATT.Roll` and `ATT.Roll [deg]`, is the same name); lines of **two or more recordings** in a plot take **their recording's colour**, and each signal **a line style** (solid, dotted, dash-dot, long dash… in the order the names came; dashed stays the setpoint's), shown in the legend's swatch. A plot that changes rule (a second recording's line joins, or the last one leaves) recolours at once, one Undo, with the notice *Coloured by recording* (Undo). A colour or style set by hand stays; Inspector ▸ colour ▸ *Automatic* hands it back to the rule. The name → colour map is saved in the session; an old session opens with its colours
- **Many recordings in a plot** (MR3): the plot's menu ▸ *Highlight one recording* - one in its colour and wider, the rest thin and grey (UI only; *None* for all colours); three or more: *Envelope of the recordings* (the plot's Envelope view). Past the 10 colours they repeat, drawn wider or thinner
- *Show ▸ B instead of A* (LY4; a tab's right-click, or one plot's ⋯ menu): every line of A becomes the same signal of B, coloured by the rule; signals B lacks stay A's and the notice counts them; one Undo
- **The same signal from another recording** (ANB): a chip's right-click menu ▸ *Add the same signal from ▸ <recording>* - the recordings that have it (the same name, a unit apart, or a made signal's peer), beside it in the plot; with several chips selected, all of them; coloured by recording by itself; one Undo
- Exports and reports name the file (“signal · file”), with as many parent folders as needed (“A/test.csv”, “x/A/test.csv”)

![Two recordings in one plot: each in its colour, a line style per signal (top); below, Highlight one recording - one in its colour, the other thin and grey](images/72_highlight_recording.png){ .sv-shot loading=lazy }

### Legend place

- **Statistics of the shown window** (1.27; a plot's menu ▸ *Legend*): the lowest, mean and highest value of each line over the time on screen, beside it in the legend, recomputed with every pan and zoom - fast on signals of tens of millions of samples. The mean is weighted by time (since R48-I1), as the Inspector's and the Runs matrix's: on uneven sampling each sample counts for the time it stands for.
- A plot's menu ▸ *Legend*: *Automatic* (above while it fits in two rows, else a column beside the plot), *Above the plot*, *Beside the plot*, *Hidden* (a button says how many signals and shows it again)
- Beside the plot: a row per signal, the values in one aligned column, a filter above 8 signals, the width dragged (double-click: as it was)
- The values never move the legend: each keeps a place as wide as the widest it had, and the header does not get lower while the pointer is in the plot; the time under the pointer is in the plot's corner; a name that says its unit (`Roll [deg]`) does not repeat it after the value
- The pointer on an entry (above or beside) draws its line in front, the plot's others faint
- 10 colours, in a fixed order chosen to stay apart in the light and dark themes and for colour blindness

### Legend chips

- Click: properties
- Ctrl+click: select several and edit them together (scale, offset, time offset, width, display, remove), change the signals themselves or make new signals from all of them (also on the right-click of a selected chip)
- Drag to reorder or to another plot (Ctrl: copy); right-click: *Move to plot* / *Copy to plot* - any plot, on any tab (1.30)
- Right-click: properties, states, states only (hide the line, keep the markers), move up/down, copy to new plot, use as X, Create signal ▸, remove
- **ƒ on the chip** (MR9): a changed signal's chip shows ƒ (hover: the steps, one per line); its right-click has *ƒ Changed: ×57.3, −3… ▸* - *Edit the change…*, *Remove the last step*, *Back to the original* (every step removed); a made signal's has *Edit how it is made…* and *Delete this signal*. Each one Undo; with several chips selected, for all of them. The same set of actions is in the file list's right-click and the Inspector's *ƒ Changes and made signals* section (old sessions: a change saved before counts as one step)
- **Quick operations** (MR10): with two or more chips selected (Ctrl+click), the right-click starts with A − B, B − A, A + B, A × B, A ÷ B, |A − B| (two), Sum, Mean, Magnitude, RMS across and *Difference of each from* (three or more), *Difference from A* / *Differences in pairs* (the same signals from several recordings) - the result in the same plot, one Undo (see *Signals* above)
- Right-click: To the right axis – a second value axis with its own scale and unit for a signal in other units (offered when you add one); reports and images draw both axes
- A setpoint beside its measured value (DesRoll / Roll, RATE.RDes / RATE.R, roll_sp / roll, `<topic>_setpoint.x` / `<topic>.x`; the words des, desired, dem, demand, cmd, command, commanded, sp, setpoint, set, target, tgt, ref, reference - before or after the name, with a separator or in camel case) is drawn dashed and a little faded, its swatch dashed; Inspector ▸ *Line*: Auto / Solid / Dashed (a choice by hand wins)
- **Plot the commanded / measured pairs** (a file's menu in the signal list, for that file; Ctrl+K, for every open file): a new tab with a plot per pair - the measured value and its setpoint dashed - in one step (one Undo); a report of that tab holds them. With two or more recordings that have pairs: *On which recordings? / How?* (a tab for each, *Commanded / measured · A*, or one tab with every recording's lines in each pair's plot; see *Templates*)
- Line styles (since 1.24): solid, dashed, dotted, dash-dot, long dash (MR2) (Inspector ▸ *Line*; in reports - the HTML report too - and saved pictures); a new line is 2 wide (MR4; a width set in Settings, and the widths saved in sessions and templates, stay - a dense line at the default width is still drawn 1 device pixel wide, for speed); *Settings ▸ New lines* sets the width and style of every new line, *Restyle all lines* (the plots' ⋯ and Ctrl+K, since 1.40) gives them to the lines drawn (one Undo); *Style the lines…* in a group's menu (signal list) or *Style these lines…* for the legend selection: one colour or the palette, a width and a style for that group's lines in this plot, this tab or every tab (one Undo)
- Plots change places (since 1.24): drag a plot by its ⠿ onto another, *Move to…* in its menu, or Ctrl+Shift+arrows; the cells keep their sizes
- A plot goes to another tab or into another plot (since 1.25): *Move to…* lists the other tabs and *New tab*, or drop the plot on a tab's name (Ctrl: a copy) - it arrives as it is (lines, axes, cursors, a map's objects and pair); *Add its lines to…* (Shift+drop on a plot) joins a plot's lines to another of the same kind. *Copy to…* (1.30; Ctrl+drop on a plot) makes a full copy, the plot itself kept: into an empty plot it arrives whole (type, lines, styles, axes), into a plot of the same kind its lines are added, or as a new plot on this tab or a new tab. One Undo each; a full tab refuses and says why
- A line to a new plot (LY4): a chip's *Move to* / *Copy to* ▸ *New plot (beside this one)* - beside it, or below when the row is full; one Undo
- A plot over a whole row or column (LY4): the plot's ⋯ ▸ *Size in the grid* ▸ *Take the whole row* / *column* / *Back to one cell* (when the covered cells hold no signals); *Remove this plot* lets a neighbour take the freed cell (2×2 minus one → three, one across the row); kept in sessions and templates (old ones open unchanged), drawn so in reports (HTML, PDF, Word)
- Several plots at once (LY4): Ctrl+click / Shift+click plot headers; the plot menu then acts on all and says so (*Remove these 3 plots*, *Clear the signals of 3 plots*, *Show all*, *Move to a new tab*, *Style the lines…*), each one Undo; Esc or an empty place clears; Ctrl+K too
- One plot at a time (since 1.25): **M** or the layout button - the active plot fills the tab, 1 - 9 show the others, Esc returns; the layout is not changed
- A double-click on an empty part of a plot's header maximises it (and back) (LY4); right-click ▸ *Show all - this plot* resets one plot (a linked time axis: every linked plot, and it says so)
- A line that would look flat beside larger ones is offered *To the right axis* or *To its own plot* (since 1.25) - from the values, so files with no units are covered; nothing moves by itself
- The ⋯ button of a plot is always in the head's far corner (since 1.25), whatever the head holds

### Plot menus

- *Save / export ▸ Copy as pandas code* (1.40): Python that reads the plot's signals from their files into a pandas DataFrame (`signalviewer.load(...).to_dataframe`)
- The plot's type is one button with its name (*Time ▾*: Time, X-Y, XYZ, Map, 3D, FFT, Histogram, Contours (X-Y-Z), Step response, Spectrogram, Envelope, Video); right-click in a plot: cursor here, second cursor here, note here, previous zoom, show everything, export data, save / copy image, axis limits, clear plot (the ⋯ button has the plot's part)

### Top bar

- One top row, the same in every work area (1.38, owner: calm and clear): the areas as one switch (*Recordings · Sweeps*), Ctrl+K, then the area's own - **File ▾** (*Open files…* Ctrl+O, *Open session…* Ctrl+Shift+O, the recent files; *Save session* Ctrl+S, *Export recording…*, *Live links and settings…* - the MAVLink and byte links; in Sweeps: a new study, a table, a folder, a saved study, saving the study, its template and report, *Export…*, reload / follow its file, Clear ▸), then once files are open **Refresh**, **Clear ▾** and **Live** (1.43: Refresh and Clear are buttons of their own, no longer an icon in the side panel and a submenu of File ▾; the side panel of the files and their signals is *Data*), undo / redo - then ⚙ Settings and Help. The language and the theme are in Settings (its first group) and Ctrl+K; the Inspector's switch is at the end of the plots' bar. The plot tabs, with **+** (a new tab) and **▾** (the views menu: a new tab, a template or collection, the tabs a template left out), are in the stage bar above the plots (1.27: the plots gained 40 pixels of height) - opening files also in the file list (Ctrl+O), recent files Ctrl+P; Settings (theme, text size, time as seconds or a clock; kept between starts, not changed by sessions; the disk space the app uses for speed - CSV cache and log indexes, copies of files dropped into a browser, map tiles - each with its size and *Clear*; and the results kept in memory to be fast - changed and derived signals, spectra, plot summaries, statistics - with its limit, `SV_MEMCACHE_MB`, default 1024) and Help menu (keyboard shortcuts, the examples, copy error details, about)

### Zoom

- A drag zooms by its direction: nearly sideways = time, nearly up or down = values, diagonal = a box (no mode to set); for one drag Shift = values, Ctrl = always a box. The wheel zooms time (over the value axis, or with Shift: values)
- Wheel over the value axis zooms values only, over the time axis time only; Shift+wheel values only, Ctrl+wheel both, Alt+wheel time only
- The same in an **XY plot, an FFT, a step response and the envelope** (1.34): the drag's direction picks the axes, the wheel around the pointer (an XY plot both axes), a double click shows everything - and in the **HTML page** too (a time plot's values: an up / down drag or the wheel over its value axis)
- Alt+drag pans (follows the mode)
- The wheel follows the size of the scroll (a trackpad zooms smoothly; a sideways swipe moves along the time) and one gesture is one step back
- Backspace undoes one zoom step of both axes
- R / double-click reset both

### Timeline

- A bar under the plots for the whole recording (all open files, time offsets included); its handle is the cursor – drag or click it, arrows move 1 %, Home / End jump to the start / end
- A row per file showing when it has data, log errors / warnings and your notes as marks to jump to
- Play / pause (P) at × real time (×0.25 … ×60), a zoomed time plot follows the time
- The plots show all + cursor, up to the time (they draw themselves) or the last N seconds – time plots, X-Y plots (by each point's time), maps (the whole track faint, the part shown in full colour) and spectrograms
- Can be made small (a thin bar that still drags)
- Time written in seconds as recorded (the axes' number) or, in Settings, a clock from the start
- Saved in sessions

### Video

- A plot in Video mode plays a local video (mp4, webm, mov…) with the timeline: moving the cursor moves the video, play plays both, and playing or seeking in the video moves the cursor
- Line up… then Lock here: put the video and the cursor on the same moment (take-off, a step) and they stay together (the offset can also be typed)
- Saved with the session, part of Undo
- "No video at this time" outside the clip

### State display

- A state lane per signal: a coloured block per state with its text inside (same state = same colour everywhere). Lanes alone fill the plot one under the other with their names; next to lines they sit along the bottom and the value axis makes room. Stretches with too many changes to draw are hatched (zoom in). Text signals start as lanes; *Line* shows them as steps with the texts on the value axis

### Shared state lanes

- **The flight mode once per tab**: when a tab's time plots share the time axis (X linked, one column, two or more), its shared lanes - the flight mode of the ArduPilot views - are not drawn in every plot (they get the height back) but once: in the overview strip above the plots when it shows that signal (its default row), else in a band right above the plots, lined up with their time axis and following the zoom. Cursors 1 / 2 and the pointer over a plot are lines on that row, and the state under each is outlined and named (*1 · AUTO*); in the band a click on a stretch puts the cursors on its edges, Shift+click zooms to it. A plot's ⋯ ▸ *State lanes in this plot too* shows them in that plot again.
- **Conditions** (rail ▸ Investigate): named, kept in the session; written with signal names like a formula plus `and` / `or` / `not` and state texts (`Mode == "AUTO"`), looked for in every open file that has the signals (a file without them says which are missing); options: an exit condition (hysteresis), leave out stretches shorter than, join stretches closer than. The editor counts the stretches while you type (the change when editing: "6 → 4"), and when it never holds says the range of what it reads. Each condition: shown / hidden, its colour, its count (per file on hover), ⋯ edit, duplicate, *And with* / *Or with* another (combined, following its parts), delete (one undo; conditions combined from it go with it). Click the name or press `]` / `[`: the next / previous stretch, both cursors on it, the condition in focus. On the time plots: the condition in focus shaded over the whole height, the other shown ones thin strips along the top
- **My conditions** (REV-S2): *My conditions ▾* in the Conditions panel keeps conditions in the app's folder (as My
  places), by signal name - *Save these to my conditions*, ⋯ *Save to my conditions* on one, then on any session *Add*
  one or all (a condition the session has, same name and text, is left as it is; Undo); *Export my conditions…* writes
  a file a colleague adds with *Add from a file…*. A condition made of others (and / or) is not kept: it names them.
- **The stretches of the condition in focus** (Investigate panel): a table - file, start, length and the max / min / mean of a signal the condition reads, per stretch; sort by any column, a click zooms there with both cursors on it, *Copy table*. *Together in a new tab*: an "occurrences" plot - every stretch of the signal on top of each other, lined up at their start, end or peak (the dashed line), with the share of the longest stretch before and after, one colour per file, thin stretches and their mean bold (the first 200). *What differs inside*: every numeric signal of the files, ranked by how far its mean inside the stretches is from outside, in times its usual spread outside (↑ / ↓, outside → inside); a click opens it in a plot of its own (in every file it is in), Ctrl+click adds it to the active plot
- **What changed first** (*What changed?* in the plot's ⋯ / right-click menu), **one recording at a time** (MR7): *Which recording* lists the open recordings, the default the one the event is in (whose signal is most unusual in the span), marked *(the event is here)*; within it every signal of the recording (also signals on no plot), the tab's signals of it, or those and the signals made from it - other open files add no rows and do not change the ranking; the header says what was looked at (*240 signals of A*, *compared with B, from the start*). Each signal's usual level and noise read well before the span (a signal already drifting steadily there - a straight line explains it much better than a level, a curve does not - is judged against that drift carried on) (max(span, 2 s), ending max(span, 1 s) before it, said in the panel), its first move beyond 4 times that noise for 3 samples in a row from there to the end of the span (a state: a new value) - a ranked list of candidates with a small picture each, ↑ / ↓ and how many times the noise, the time from the span's start and the sample rate; rows the rates cannot order are grouped "together" (measured from the group's first row), a group with its time range, closed / taken out at once, long groups 5 at a time; **Compare with ▾** (none by default; remembered while the panel stays open): the same analysis on another recording against its own usual level, as a column beside each row (↑ 18× · +0.2 s, *no change*, *no data there*, *not in this recording*), the two lined up *from the start*, *as aligned* (when the files were aligned) or *from a state's start* (the start of AUTO; a recording that never enters it says so); two open files that look like one flight but are not joined: the panel says so and offers *Join*; a filter by name; a row or group taken out (×) leaves the list and its dashed line the plots, *bring them back*; "N did not change" and "no data" apart; a warning that earlier is not proof of cause (and the resolution when rates differ); dashed lines on the time plots at each moment (gone with the panel). Tick rows: *in a new tab* (stacked, linked), *Lag between the two picked* - normalised cross-correlation on one grid: "B follows A by 120 ms (match 0.9)", or no clear relation, the opposite way, or not one number (a repeating signal); its curve; *Show aligned* shifts B on the active plot (undo). A click on a name opens it in a plot of its own; Ctrl+click adds it to the active plot
- **Runs matrix** (Investigate panel, under the conditions): a row per open run - its parameters (signals that hold one value the whole run, numbers in the file name such as `mass2.4`, `wind=8`, `run_012`; only those that differ between runs) - and a column per condition: how many stretches, or how long in all; sort by any column; a cell far from the rest of its column is marked (beyond 3 robust spreads, or the odd one out when the rest agree); a click opens that run at the condition's first stretch; *Copy table*; two columns against each other (a point per run, a fitted line, r). *Open a folder of runs…* opens every CSV / MAT / Parquet / HDF5 file of a folder (up to 200) - a Monte-Carlo set or a sweep
- **The strip's rows**: by default the run's phase signal; **+** adds state signals (texts, or a few whole numbers) or named conditions as rows - several at once (MR5: tick several in the picker, *Add as rows (n)*; a selection dragged from the signal list onto the strip; Ctrl+K *Add state rows to the run at a glance…*), a row for each, one Undo; a signal that cannot be a row is named with the reason (a toast), never dropped silently; a row's name opens *Replace with…*, *Move up / down*, *Remove* (kept in the session; a condition deleted takes its row). **Picking moments on the strip** (a row's stretches in the same colours as its lane on the plots): a click picks a stretch and every stretch with the same value; Ctrl / Shift+click adds - in the same row as "or", in another row as "and" - a **Selection** row shows the result (shaded on the run's plots too), its count, and **Save as a condition** (state rows as `Name == "TEXT"`, plain conditions inlined, others combined); Esc clears; a double-click zooms to a stretch
- **The run at a glance** (a strip above the plots, on by default, × hides it - remembered; its time axis lined up under the first time plot's): the run of the active plot (a choice with several files), its length, its rows (above), where the plots are zoomed, and automatic flags - a signal that moves sample to sample holding one exact value for max(2 s, 5% of the run) (frozen?), flat at its own maximum or minimum for ≥ 0.3 s while rarely there (out of headroom?), no samples for 20 times the usual step (and ≥ 0.5 s), a sample or two far from both neighbours and back (glitch?); never in the first or last 5% of the run (ground, idle); at most 30, close ones as one marker with their list; a click puts both cursors on it. Places worth a look, not faults
- **Findings**: a note's status in the Inspector - mark (as before), open, explained, fault, rejected hypothesis; the first time it becomes a finding it keeps the view it was found in (the tab, its zoom, the cursors) and ⌖ brings it back. **Steps so far** (Investigate panel): conditions saved (with their count), what changed first, lags, what differs, overlays, errors per axis, finding statuses - recorded as you work, each with its view, ticked for the report; grouped by kind, a group ticked / closed / removed at once, *All in the report* / *None*, a filter when there are more than 5, "4 of 6 in the report". **The report's investigation** (`[[investigation]]` in the report - there by default when there is any): Findings (a table, open first), each with its plot at its view in a "Findings" tab of the report; hypotheses checked and rejected; the ticked analysis steps; the conditions per run; how to reproduce (the files - by name, samples and save time; the full path with Settings → *Files in a report* (1.37) - and how they were read - time column, unit, offset - the conditions, the new signals' formulas, the edits, the version) - in HTML, PDF and Word. Range notes now keep their end time in reports
- **More than one What changed**: with the cursors around another span, *What changed between the cursors?* opens it and the one shown goes to *Asked before* - a click shows it again, ✕ takes it off, *Clear all*
- **The span's actions** (CC4): with both cursors on, first in the plot's ⋯ menu and its right-click menu - *Note*, *Find similar* (a condition on the signal most unusual inside the span, of all the tab's time plots - its 90th-percentile distance from its usual level, read as for *What changed first* - half way from that level to there, opened in the editor; without an answer, the plot's first line), *What changed?*; also (ANB) *Spectrum* / *Histogram of the plot's lines* over the span (a new plot), *X-Y of the two picked lines*, *Step-response numbers* (the Inspector's stepinfo unfolded, over the span), *Zoom to the span* and, with two or more recordings, *Compare the recordings here* (Compare over the span)
- **Templates keep the conditions**: a template saved from the workspace takes its conditions along (written by signal name); opening it adds the ones not there yet (by name; combined ones stay combined), counted on the open files at once; the library shows "N conditions" on it
- **One into each plot** (▾ beside *Plot them*, or right-click a selection or a group): several signals, one into each time plot of the tab that has a line - paired by the part of the names that differs within each side (TruePos_X / _Y / _Z ↔ NavPos_X / _Y / _Z, [0] / [1] / [2], Roll / Pitch / Yaw; picked in any order), else by order from the active plot; more signals than plots: new plots for the rest. The set added has one colour in every plot (the palette colour furthest in hue from the lines there); a message lists the pairs and undoes them (one step). *Each in a new plot* is in the same menu
- **The error per axis** (⋯ on a plot with two lines): *Error: B − A* for that plot, *Error in every plot with two lines (n)*: each error a new signal (second line − first, made once and reused), all in a new tab "Errors", a plot per axis titled RMS · mean · max \|e\| at its time - over the time both have data, B on A's samples - and *worst in AUTO (…)* when one flight mode (the file's phase signal) has 1.5 × the RMS of the next; the cursor on the largest error of all; the step recorded
- Where a lane is shown, from one menu (right-click the lane itself, its chip, or the signal in the list): *this plot only*, *every plot of this tab*, or *every time plot, all tabs* (new tabs too) - one place at a time - and *Remove this lane*. The built-in views put the flight mode on every plot of the tab; templates keep tab lanes (not the all-tabs ones)
- **The tab's states strip** (RP10): a tab's lanes over stacked time plots are one strip above them - *+ state* adds others (a control mode beside the flight mode: any signal with texts, a numeric phase - a few whole numbers -, or one marked *Always as a state*) - several at once as in the run at a glance (MR5: the picker with several ticked, a dragged selection, Ctrl+K *Add states to the tab's strip…*; one Undo, a reason for each refused); a lane's menu (click its name) moves it up or down and *Copy the strip to* another tab or *Every tab* (added to what each shows; one Undo). Reports and pictures draw the strip as the tab does: once above a stacked tab's top plot, on each plot of a grid
- *Always as a state (every plot, every file)*: by the signal's name - every plot showing it becomes a lane at once, and so does every later add, in any open file; switched off, they become lines. Signals with texts are lanes unless switched off
- A lane's name sits in the margin left of it, never over the data; hovering a lane shows the state there, its stretch and where the lane is shown. Several lanes under lines share at most a quarter of the plot (thinner lanes, no text when too thin)

### States

- Click a block of a state lane → both cursors on that stretch (statistics cover exactly it); Shift+click → zoom to it. Statistics only while a state has a value ("while MODE = LOITER": time in that state, number of stretches)

## Reading values { #values }

![Cursor values and statistics in the Inspector (here in Hebrew)](images/12_hebrew_rtl.png){ .sv-shot loading=lazy }

### Cursor

- C on/off (Space fits the view; *Settings → Space does* gives Space back to the cursor)
- Click / drag
- Two cursors with ΔT, Δ and Δ/ΔT; their times are written under the plot, in the time axis' margin - never on the curves
- A plot's head is one row while it fits: title, type, legend; a plot with one line shows its name once (in its chip; *Rename the plot…* in its menu); the active plot has a ring; the time axis shows its unit after its last number
- With two cursors each line's chip in the legend shows its change between them (Δ, cursor 2 − cursor 1, in its unit) beside its value (1.25)
- Values at full resolution
- Values drawn on the plot (optional)

### Values under the pointer

- Hover over a plot (no cursor needed): the legend shows each signal's value under the pointer, from the points already drawn (no server round-trip)
- Units taken from names such as `Speed [km/h]` or `Temp (°C)` are shown with values and on the value axis (`imu[1]` is not a unit)
- Unit conversions in *Change this signal…*: rad ↔ deg, rad/s ↔ deg/s, m/s ↔ km/h ↔ kn ↔ mph ↔ ft/min, m ↔ ft ↔ km ↔ NM, m/s² ↔ g, °C ↔ °F ↔ K, Pa ↔ hPa ↔ psi, ms / µs → s, deg·1e7 → deg - the ones from the signal's unit first; an in-place change (stacked, Undo, sessions), and the unit shown on the axis, in the file list and the legend becomes the new one (or one you type)

### Inspector

- Cursor values (active plot / all); a typed T1 / T2 is brought into view; **1/ΔT** (Hz) beside ΔT; the cursor table copied as TSV (T1 / T2 / Δ / slope per line)
- Statistics for the visible range or between cursors (on uneven sampling – a variable-step solver, a changing logging rate – mean, RMS and std are weighted by time, marked ⏱; dropouts are not given the samples around them), copy as a table
- Statistics follow the scope (the active plot, or every plot under its title); min, max, mean, RMS, std and peak-to-peak as columns, the RMS of the line as drawn (its scale **and offset**); min and max are links to when they happened (the copied table has their times)
- **Find ▸** on a line (its chip's right-click): above / below the value at the cursor, its rises / falls (a state: each change), missing values (NaN / gaps) - each a condition evaluated on all the data, focused, the view on its first stretch, `]` / `[` for the rest; largest / smallest in view put the cursor there
- **Go to time** in Ctrl+K: `12.5`, `12.5s`, `1:02.5`, a clock recording's own time of day (`10:42:07`); a jump (`]` / `[`, a stretch, a note, a typed time) is a zoom step - Backspace returns
- Signal properties incl. time offset per signal

### Notes

- N (or + in the Inspector) notes the moment at the cursor - with two cursors, the time between them (a shaded span); notes show on every time plot, are listed in the Inspector (go to - a span note brings both cursors back - / edit / remove), stepped with `]` / `[` among the events, saved with the session, undoable, and listed in reports (with markers on the PDF / Word plots)

## Math and analysis { #math }

![A formula with autocomplete](images/11_formula_editor.png){ .sv-shot loading=lazy }

### Formulas

- Write a new signal as an equation, e.g. `2*Speed - RPM/95 + where(Gear > 2, 1, 0)`
- Signal names as they are, `{file.csv:Speed}` when a name is in several files
- Autocomplete while typing (Tab / Enter)
- `+ - * / ^ %`, comparisons (1 / 0) joined with `and`, `or`, `not` (a choice is `where(condition, a, b)` - there is no `if` / `else`), `abs sqrt exp log log10 sin cos tan asin acos atan atan2 sign floor ceil round min max clip where deriv integ smooth smooth_s lowpass highpass rises falls changes missing` (`rises(x)` / `falls(x)`: 1 while it rises / falls by more than a band - 5 % of its range, or `rises(x, 0.5)`; `changes(x)`: 1 where its value changed; `missing(x)`: 1 where it has no value or a gap in its samples follows; `lowpass(Speed, 5)`: −3 dB cut-off in Hz, filtered in time - never across a gap, the same after a change of logging rate; `smooth_s(Speed, 0.5)`: a centred average over 0.5 s; `smooth(x, n)`: over n samples), `t`, `pi`, `e`
- `+ - * / ^ %`, comparisons (1 / 0) joined with `and`, `or`, `not` (a choice is `where(condition, a, b)` - there is no `if` / `else`), `abs sqrt exp log log10 sin cos tan asin acos atan atan2 sign floor ceil round min max clip where deriv integ smooth smooth_s lowpass highpass` (`lowpass(Speed, 5)`: −3 dB cut-off in Hz, filtered in time - never across a gap, the same after a change of logging rate; `smooth_s(Speed, 0.5)`: a centred average over 0.5 s; `smooth(x, n)`: over n samples), `t`, `pi`, `e`
- On one signal (ANC): `shift(x, s)` (x(t − s); NaN outside), `unwrap(x)` / `unwrap(x, 2*pi)` (no jump at ±180°), `demean(x)`, `detrend(x)` (minus the best straight line), `bandpass(x, f1, f2)` (Hz), `movmin` / `movmax` / `movstd(x, s)` (over a centred window of s seconds; never across a gap), `deadband(x, w)` (0 inside ±w, then from the edge), `ratelimit(x, r)` (at most r units per second), `hyst(x, lo, hi)` (1 from above hi until below lo), `zcr(x)` (1 at each zero crossing), `envelope(x)` (the amplitude, by the Hilbert transform)
- On vectors and attitudes: `hypot(a, b)`, `norm3(x, y, z)`, `dot(ax, ay, az, bx, by, bz)`, `angle3(…)` (deg, between two triples), `cross_x` / `cross_y` / `cross_z(…)`, `quat_norm(w, x, y, z)` (1 for a unit quaternion), `quat_angle(wa, xa, ya, za, wb, xb, yb, zb)` (deg, the rotation from one attitude to the other)
- Missing values stay missing in all of them (a NaN in is a NaN out)
- Signals from different files are aligned in time
- One set of rules for every formula (a signal's, a Sweeps column's, a study's constraints): no `eval`, a closed list of what may be written; a name with `__`, an attribute or an index is refused with a clear message
- A state signal (a flight mode, a gear, a text column, a few whole numbers) is read as the value in force at each moment - never interpolated between two modes (the same in conditions: `Mode == 5` starts when the mode was entered); which numeric signals are states is detected (a few whole-number levels - unless a physical unit or a measured quantity's word in the name says it is a measurement: `oil_temp [degC]`, `alt`) and can be corrected by name in the signal list: right-click ▸ *Read between samples as ▸ Automatic (what was detected) / A state (held) / A value (interpolated)* - saved with the session, undoable, followed by the cursor values, formulas, conditions and operations; a derived signal saved with `"hold": false` keeps the old alignment - derived signals in a session saved before 1.23 are restored so, their numbers unchanged
- Clear errors (“Unknown signal: Spede. Did you mean Speed?”)
- Evaluated safely on the server (a closed list of operations, no code execution)
- Saved as a formula, updates when sources change

### Formula help

- While typing a formula (*Analysis → Formula*, and *Change this signal…* on a signal's right-click): suggestions for functions with what each one does, variables (x = the signal, t = time, pi, e) and signals; a function goes in with its parentheses and the caret inside; the arguments of the function the caret is in are shown with the current one highlighted (`smooth(x, n=10)`); Ctrl+Space lists everything. Checked while typing: unclosed brackets, unknown names with *did you mean…?*; in an expression of x (*Change this signal…*, *Expression in x*), other signals of the same file by name - `sin(x) + Speed` - or of one particular file - `{run_b.csv:Speed}` - suggested while typing; a name some chosen file lacks is named with those files, and a name with spaces typed without braces is answered with the braced one

### Vectors and attitudes (ANC)

- **Found by their names**: three signals with a common stem and x/y/z, 0/1/2, 1/2/3, N/E/D, E/N/U or roll/pitch/yaw are a vector; four with w/x/y/z, q0..q3 or Q1..Q4 a quaternion; nine with 11..33 a rotation matrix (DCM, row by row). Whether a quaternion's scalar comes first or last is read from the names (`w`, `qw` …), else from the data (the scalar of a small rotation is the largest, never negative); when that is not clear the toast's *Define…* (or *Define as a quaternion* / *Define as a rotation matrix* in the menu) asks (Euler order, scalar first / last, row / column major, body → reference or the other way) and the answer is kept in the session for those names
- **Right-click on the selected chips or rows** (the quick operations, first): two triples - *Dot product*, *Cross product* (a group of three), *Angle between* (deg), *Error vector A − B and its length*, *A along B* / *A across B* (the length of A's part along B and of the rest), *Part of A along B (vector)*; one triple - *Unit vector*, *Derivative of the vector*, *Integral of the vector*; a quaternion - *→ Euler angles (3-2-1)*, *Euler angles in another order*, *→ rotation vector*, *→ axis and angle*, *→ rotation matrix (DCM)*, *Make the sign continuous (q ~ −q)*, *Scalar part positive*; a rotation matrix - Euler angles, quaternion, rotation vector; Euler angles - quaternion, rotation matrix, rotation vector. Each result is a group of made signals (`group.roll`, `group.qw` …), kept with the session, one Undo
- **The same in Create signals → Vectors and attitudes**: every operation with every choice - the attitudes' forms (Euler in any of the 12 orders, quaternion, DCM), scalar last, the direction, rotate a vector body → reference or back, compose two attitudes, the output's form and order, *Unwrap the angles*
- **Conventions**: Hamilton quaternions, scalar first (w, x, y, z) - as ArduPilot and PX4 log them; a rotation turns body into reference (NED): v_ref = R · v_body; Euler angles intrinsic, the order the axes are turned from the reference to the body ("321" = yaw, then pitch, then roll: R = Rz(yaw) · Ry(pitch) · Rx(roll)); the 6 Tait-Bryan orders give roll / pitch / yaw by axis, the 6 proper ones (313 …) the three angles in the order of the turns
- **Compare attitudes** (two attitudes selected - Euler from one source, a quaternion from another): through the quaternion, q_err = q_A ⊗ q_B⁻¹ - *the error angle* (one number, deg), *the error as a rotation vector* (three small angles that do not depend on the Euler order), *the plain Euler differences* (each wrapped to ±180°) and both sets of Euler angles drawn together, in a new tab. Why through the quaternion: Euler differences jump at ±180° and blow up near ±90° pitch even when the two attitudes agree; the quaternion error is small exactly when they agree
- **Gimbal lock**: Euler angles made near ±90° pitch (3° by default; a proper order near 0° / 180°) get a condition *near gimbal lock (…)* - its stretches shown as a lane - and the result's tooltip says where; there the roll and yaw split is arbitrary, the quaternion and the rotation vector are not
- **Health**: a quaternion whose norm is off 1 by more than 0.1% or a matrix that is not orthonormal is said in the result's tooltip (the worst value and where) and corrected (normalised; the nearest rotation) before use; missing samples stay missing

![Compare attitudes: a quaternion against Euler angles - both Euler sets, the error angle and rotation vector through the quaternion](images/75_compare_attitudes.png){ .sv-shot loading=lazy }

### Delay, correlation and frequency response (ANC)

- **Delay and correlation** (two signals selected, right-click): how much the second follows the first, by cross-correlation between the cursors, else over what the plot shows - "B follows A by 0.18 s (r = 0.93)", a weak or ambiguous match said; *Shift B by it* moves B back by that time (a change ƒ with its Undo), *Copy* copies the sentence
- **Frequency response A → B** (two signals selected): a new tab with the gain (dB), the phase (deg) and the coherence of B against A (H1 = Pxy / Pxx, Welch averaging; B read on A's samples) on a log frequency axis, over the cursors / the view when it was made. The part of each plot can be changed (gain, phase, coherence, or back to the plain spectrum); the gain and phase are worth trusting where the coherence is high. Reports and pictures draw it the same way

![Frequency response RateCmd → Rate: the gain, the phase and the coherence on log frequency, in a new tab](images/76_frequency_response.png){ .sv-shot loading=lazy }

### `param()` in formulas

- `x / param("BATT_CAPACITY")` - a parameter's value from the open flight log, with suggestions of the names and their values; `param("flight.bin:NAME")` when several logs differ

### Analysis

- A derivative or integral of a signal's real updates: at its own, slower rate (Hz), or where another signal (a 0 / 1 flag) is 1 - a value computed slower than it is logged no longer gives zero, then a spike; in formulas `deriv(x, 10)`, `deriv(x, {Flag})`
- One signal (derivative, integral, abs, negate, normalize, k·x + c, smoothing and RMS over a window in seconds (never across a gap), low/high-pass (in time: each stretch between gaps on its own, an uneven stretch on an even grid of its usual step) – 4th-order Butterworth, run both ways so nothing is delayed, with the cut-off at the −3 dB point of the result (the filter is designed for the two passes); a cut-off it cannot use is explained, never the raw signal under the filter's name; your own expression in x – `x*8`, `sin(x)`, `sin(x) + Speed` with another signal of the same file – on one signal or on each of several), two signals, several signals
- Apply to the selected signals or to the whole plot
- Preview (dashed) before creating
- Derived signals keep their formula and update when sources change
- **Missing values stay missing** (since 1.23): a sum, mean, min, max or norm of several signals is missing where one of them is; an integral is unknown from a gap on (never counted as 0); in a formula a comparison, `not` or `where` with a missing value is missing (`and` / `or` only when the other side does not decide), and a value that is infinite (1/0) becomes missing and is counted. In **Create signals** the sum, mean, min, max, norm and the integral have *Missing values*: *Keep missing* (the default) or *Use the signals that have a value* / *Bridge the gap* (saved as `"nan": "skip"`) - such a signal is marked in the list of derived signals (*skipped missing*, *gaps bridged*; hover: how many samples, which gaps); an integral that became unknown after a gap, or a formula with infinite values, is marked too. Derived signals in sessions saved before 1.23 keep the numbers they had (restored as `"nan": "legacy"`)
- Two signals, A − B: how far apart they are - RMS, mean and largest |A − B| over the time both have and per stretch of a state (each flight mode), the worst stretch marked (a simulation against the flight, a model against the test)

### Spectra

- FFT or Welch, window, log scale
- Signals with gaps or lost samples are put on an even time grid first (the frequencies stay right; the plot shows how many gaps were bridged)
- Motor orders: pick an RPM / ESC signal and the spectrum is marked at 1×, 2×, 3× its mean rotation rate over the same window, plus the blade-pass frequency for 2–5 blades

### Histogram (1.43)
- How each signal's values are spread: every sample between the two cursors when they are on, else of the whole signal, counted on one set of bins for all the plot's signals (their bars overlap, see-through, and compare). Bins automatic (Freedman-Diaconis, 10 - 200) or 10 / 20 / 50 / 100 / 200; counts or % of each signal's samples; the legend shows mean ± standard deviation and how many samples were counted. Drag = zoom, double-click = everything. In reports (page, PDF, Word, LaTeX) as a picture
- Ways in: the plot's type, right-click a signal → *Histogram of this signal* (and *Spectrum of this signal*), several selected → *Histogram of these*, Ctrl+K → *This plot as a histogram*

### Contours, X-Y-Z (1.43)
- Z as colour bands over X and Y - the plot's first three signals (Y and Z read on X's samples, interpolated or the nearest): an engine map (fuel per kWh over RPM and throttle), a temperature over speed and altitude. Every sample (between the cursors, or the whole recording) counts: averaged per small cell, the cells joined by a linear interpolation; a triangle far wider than the samples' own spacing (a track's loop) is left empty rather than invented. 5 - 30 bands, a colour scale, X, Y and Z under the mouse. In reports as a picture
- Ways in: the plot's type, three signals selected → right-click → *Contours: X … · Y … · colour …* (the menu says which is which), Ctrl+K → *This plot as contours*. Sweeps: a *Contours* chart, the same drawing and *Bands* control as in Recordings - any three columns as X, Y and Z (by default the first two parameters and the goal), listed beside *Points* in a chart's kind and under *Add chart ▾* (a chart of any kind at once; *Add chart* alone offers it third). The parameters not on the axes are held at the best set's values (*Others ▾*: another value for any of them, or every set - each cell the mean) and said above the chart; the best set is starred and the conditions' boundary dashed. Its grid is made from every run of that slice the filters keep (the whole table when the page has only some of the runs); in the report like the Points charts
- Example: *Help → Examples → an engine on a dyno* - an engine swept over speed and load, opened on its map and its vibration's histogram (two humps: calm, and a resonance band), then a run-up's vibration at 2 kHz as spectrogram, spectrum and envelope (the mount's resonance and a bearing defect)

### Spectrogram

- Plot mode next to FFT: frequency over time of the plot's first signal, over the tab's time window (zoom, link, cursor as usual); window length and highest frequency selectable; time / frequency / dB on hover; in reports too

### Coordinate frames

- **Several signals at once**: *Create signals ▸ Two signals ▸ Pairs* - a list A and a list B, paired by name (the same name, else the same last part: `IMU.x` with `IMU2.x`) or by order, then one operation (A − B, A + B, A × B, A ÷ B, |A − B|) on every pair: one new group named by the two sides (`IMU − IMU2.x/y/z`, `flight_a − flight_b.x/y/z`), one Undo. *Several* has *RMS across* (√ mean of the squares) beside the magnitude ‖·‖. A selection in the file list or the legend offers them in *Create signal ▸* and Ctrl+K: two signals - A − B in one step; two files' or two prefixes' same names - the differences in pairs; two or more - the magnitude and the RMS across them. The most used are also at the top of the selection's right-click, one click each (*Quick operations*, MR10 - see *Signals*)
- *Create signals ▸ Several ▸ Smooth a vector*: the 2-3 components of one vector (position, velocity) each a centred moving average over a window in seconds (the same at any rate), never across a gap (a step over 10x the usual one), latitude / longitude unwrapped across ±180; one new signal per component, as one group. Angles are not smoothed
- Map / 3D objects: *Position from* latitude / longitude, ECEF, NED or ENU (NED / ENU with a reference point: the first sample of other signals or typed numbers), and *Smooth position (s)* - made as derived signals when saved, read back when the object is edited (saved unchanged: nothing new is made)
- *Create signals ▸ Frames*: NED, ENU, body, ECEF, LLA – a vector (rotated; body needs the attitude as Euler angles or a quaternion) or a position (also moves the origin; NED / ENU from a reference point: the first sample, other signals or numbers)
- Suggested from the names (GPS position → NED, a NED velocity → body, an IMU acceleration → NED with the log's attitude)
- The three axes are created as one group (`ned_Pos_lla.N/E/D`), previewed in the active plot or a plot per axis, and go to the active plot, a new plot each, or none
- A plain XYZ plot (any three signals, no earth) can be placed on the map
- *Create signals ▸ IMU → track* (1.42): position and velocity from the accelerometers and the attitude (Euler, quaternion or integrated gyros), dead reckoning or GPS-aided (Kalman filter with accelerometer bias, backward smoothing, GPS jumps left out); initial conditions as fields (start time, still stretch, starting point, velocity, roll / pitch / heading); 6DOF from the gyros with a 15-state closed-loop Kalman filter (attitude and gyro bias) or 9 states, its P0 / Q / R as fields, the integration step and the update rate; named solutions compared with the file's own (Compare objects); simulation data (no gravity, NED / ENU), stops, a GPS outage; outputs in NED / ENU / ECEF / LLA / body, and on a map or the 3D view ([details](maps-and-3d.md#imu-track))

### Python operations

- A folder summary's measure can be one of your operations (1.40): its number, or a statistic of the signal it returns, file by file - the runs are never all loaded ([command line](command-line.md))

- *Create signals ▸ Python*: your own operations as Python files in your operations folder (`~/.signalviewer/operations`, or one you choose): every function marked `@operation(name=…, inputs=…, params={…})` is listed with its description and parameters; it gets the time and the signal(s) as numpy arrays (several inputs aligned onto the first one's time) and returns the new values, or new times and values
- Make an example writes a file with three operations to start from; *Reload* after editing; files that do not load are listed with the line
- The result is a derived signal like any other (preview, live updates, sessions, Undo)
- Runs in a process of its own: an error names the line in your file, an endless loop is stopped after 2 minutes, a crash does not take the app down
- Only your folder runs: a session or template keeps just the operation's name

### Send data from Python

- From Jupyter, a simulation or any script: `from signalviewer_push import show; show(t, {"altitude": alt}, name="sim 3")` (also `show(t, y)` and `show(dataframe)` – index = time)
- The client is one file, numpy only (*Create signals ▸ Python ▸ Save the Python client…*)
- A new name goes into the active plot; the same name again updates it in place (plots, cursor values and signals made from it follow) – send every few simulation steps to watch it run
- Binary (.npz, data only), to 127.0.0.1 only, with a token the app writes at every start to `~/.signalviewer/push.json` (readable by you only)
- F5 and live mode leave such data alone (there is no file behind it)

### Choosing many signals

- In *Analysis*, “each of several” and “several signals” use a picker: type part of a name and *select all N matching*, or tick one by one — the signals do not need to be in a plot. Shortcuts: from the active plot, from the legend selection. Bulk selection uses exact matches only; approximate names are offered one by one

## Comparing runs { #compare }

![Three runs: every shared signal ranked by how different it is](images/03_compare_runs.png){ .sv-shot loading=lazy }

### Similarity list

- Choose two or more files in *Compare*: every shared signal is listed at once, ranked by similarity (least similar first, one click to reverse)
- Match % = 100 − error %, error % = RMS of the difference relative to the baseline's range
- Colour bar (same ≥ 99 % / close 90–99 % / different < 90 %) and filter pills with counts
- A small curve shows where in time the difference is (flat = uniform)
- The % is defined where it is shown (a tooltip); RMS Δ and Max |Δ| carry the signal's unit, *Correlation* is written out
- An RMS Δ no larger than about twice the baseline's own sample-to-sample noise says *≈ noise* beside it (1.38, CC20; the tooltip gives the ratio) - two runs that differ only by their noise read about 1.4×
- Click a row (1.37): the signal from every file in a *Similarity* tab of its own - later clicks flip through that one plot, your tabs and plots stay as they were (one Undo takes it back; the tab is found again after a restart, its name follows the language); Shift+click: a new plot in the active tab
- Computed in the background with quiet progress; changing the choice cancels the running computation on the server, waits 0.35 s for further changes, and earlier choices are cached
- The first chosen file is the baseline by default (against the mean, two files would each show half their real difference)
- Angles (yaw, heading, course… in deg / rad) are compared around the circle: 359° and 1° are 2° apart
- Pass / fail and the largest difference are judged on every sample of both runs (a short excursion, or one between two samples of a slower golden run, fails) - the same verdict as `signalviewer-cli compare`

### Compare

- Signals match across files by name, with or without their unit (a simulation's `ATT.Roll` is the flight log's `ATT.Roll [deg]`) - also in *Align* and on the command line ([a worked example](sim-vs-flight.md))
- The table colours the RMS Δ and correlation cells by how bad they are, for quick scanning
- Any number of files
- Baseline run or mean
- One signal: RMS / max / mean Δ, correlation, tolerance, automatic time alignment (Undo), plot runs / differences
- **Events, one list** (*Checks* ▸ Events): the log's modes, events, errors and messages, the health findings, the conditions' stretches and the plotted signals' limit violations, in time order, each kind a chip; **] / [** jump to the next / previous event of any kind (not plain messages) - the status bar names it (*◆ 3/24 · Mode · ALT_HOLD*); a focused condition keeps ] / [ for its stretches; *Next event* / *Previous event* in the command palette
- **Data quality when a file opens** (in the background): per signal - missing values, gaps (the spectra's rule), repeated or backwards time stamps, rate changes (a block median of the step, so jitter and one gap are not changes); states and events are only checked for missing values. A note when there is something to say (*Show*), a **!** badge on the file and a mark on its signals (hover: what); *Data quality…* in the file's menu lists every signal (click: plot it)
- **Trust badges**: a derived signal that rests on an assumption is marked - ≈ on its legend chip, a word in *Create signals*' list (*interpolated*: another signal's values read between its samples, linear or nearest; *filtered by stretch*: a filter run on each stretch between gaps, or on an even grid for uneven samples; *skipped missing*, *gaps bridged*, *gap: unknown after*, *infinite → missing*), the tooltip saying exactly what; a map / 3D object with an *Automatic* angle unit shows ≈ with the guess and why; the status bar shows *● Online map* while an online map layer is on screen and *Network off* when the app may not use the network
- **Judge a run** (golden run → verdict → report): *Compare against* starts on a golden run, else a file named as the reference (golden, reference, baseline, nominal, expected), else the first file. Tick **★ Golden run** to remember the baseline file with its tolerances; a recording opened later that has at least half of its signals gets *Judge it against <golden run>* on the start card - one click opens the golden run beside it, its tolerances and Compare. The **verdict** opens the panel: per file ✓ all N signals within / ✗ k of N outside; *Show the worst failure* picks the signal with the largest share outside (its difference over time below); *Report…* makes a tab of the failing signals (each with every file) and a report with the verdict table first (per signal: the tolerance, each file's ✓ / ✗, share outside and largest difference) - in HTML, PDF and Word
- **Tolerances per signal** (the file `signalviewer-cli compare --tolerances` reads): *Tolerance and alignment* sets every signal's (± in the signal's unit, %, a time tolerance, the share of samples allowed outside); under the selected signal, its own (empty fields show every signal's, greyed) or *Leave out of pass / fail*. Signals with their own tolerance are marked ± in the list. *Save tolerances…* / *Open tolerances…* write and read that JSON file, so the app and CI judge with the same limits and give the same verdict
- Comparison table: every signal name found in at least two of the chosen files, with Δ mean and Δ std between files, worst RMS / max Δ, lowest correlation, pass/fail; sort, search, expand a row for each file's mean / std / min / max and its differences from the baseline, plot a row, export everything to CSV
- **Where and why a signal fails** (as the Simulink Data Inspector): with a tolerance every signal in the list has ✓ or ✗; the selected signal shows each run's difference from the baseline over time under its numbers, the tolerance band shaded, the stretches outside it in red and listed (a click: both cursors on it and zoom; a click on the chart: the cursor)

### Where two runs parted (IV) { #parted }

- Two runs of one system (one parameter changed, a new model version), no join and no cursors needed: Investigate ▸ *What changed?* ▸ *Where two runs parted* - which signals came apart first and in what order, on B's clock ([Two runs: why do they differ?](two-runs.md))
- *Where to look first*; *What differs in the inputs* (every constant that differs, both values; the signals only one run has); *What happened, in order* - the partings and the events on the way: a signal leaving everything the reference did, two signals that stop tracking each other, a jump, a state or a scheduled value switching (both values, when the reference switches, what it switches on), a limit, a runaway, the angles turning singular (what follows marked as an artefact; the angle between the two runs' attitudes ranked when both have a quaternion), the cascade (what parts after it is a consequence), a run ending early - brief by default, *Show all lines*; a line in one click: cursor 1 there, its signals of A and B in a new tab
- The reference (*The fine run*) beside A and B; *Swap A and B* keeps the same run as the reference
- Each signal against a threshold of its own: a simulation's numbers exactly, to the precision they were written with (one written step is rounding); a measured signal against the local noise of A − B, by its level, a short spike or its scatter, its time as the range it lies in; two time grids allowed for (a step between samples is not a parting)
- The heat map (every sample counted; grey under the threshold; the parting and its range as a mark and a whisker; the account's lines as ticks) and the ranking - ties, which signal each follows (with the lag, or the order only), the threshold and what set it; a name puts A, B and A − B on the plots at its parting (one Undo); *Plot the first 5*
- Lined up from the start, as aligned, from a state's start or by the best match of one signal; the whole run, between the cursors or up to a marked moment; every signal both have, the tab's or every tab's; *Ignore differences smaller than … %*
- Asked again after a resize or another sensitivity: answered from what was already read; a question given up stops computing
- Search, order and filters (1.60): a search over the names (all words, `*`), six orders (when, largest deviation from the threshold, at the end, how long apart, largest |A − B|, name), a × threshold column, quick filters (still apart at the end, note rows, rule, kind) - the heat map follows the table; kept with the case; never asks again
- The same from a report (`[[parted]]`, `[[changed]]`) and the command line (`signalviewer-cli parted`, `changed`)

### Investigation cases (IV)

- Every *What changed?* and *Where they parted* is kept as a case in the Investigate panel, saved with the session: its settings, its answer, notes, a conclusion and a status (open / explained / unknown); the list filters by status
- Opened again: run on the data as it is now, with exactly what differs from the kept answer (the first signal, the order, a time beyond its uncertainty, the first event of the account); *Keep this answer*
- *Check every case again* (also Ctrl+K): every case marked the same / differs / files not open / could not run - nothing changed
- *Show in the plots*, *Run on other recordings…*, *Which recordings?* when its files are not open; *Save as a template* → *My investigations* (run on new runs; to and from a file)
- *Add to the report*: as it is now (frozen) or computed again each time (live, by tags so one report runs on every new pair, or by file name), with its name, status, conclusion and optionally the notes

### Compare views

- With an autopilot log and a telemetry log of the same flight open: *Autopilot log vs telemetry* views (roll / pitch in degrees from both, altitude, battery, satellites, ground speed, radio link) with both flight modes on every plot - choose which two files when more are open. Align their time first (it is offered automatically)

### Same segment across runs

- *Compare runs ▸ Compare over: A segment*: a state signal (flight mode, gear, any text column), a value and which occurrence (1st, 2nd… or last); each file is compared from the start of its own segment, the list shows where it is in each file; clicking a signal opens the files over that segment, lined up at 0, in a tab named after it; the comparison table names it too
- *Compare runs ▸ Compare over: Between the cursors* (ANB): the same span of every run, each in its own time with its alignment; the span's menu ▸ *Compare the recordings here* opens Compare so

### Align any two files

- Right-click a file → *Align time with another file* works for every file type (CSV, MAT, logs): automatically by signals with the same name in both files (normalised correlation of the overlapping part, judged together with how much overlaps, so a short accidental match does not win); by two signals you pick (any names, any units), optionally only within ±N s of the current alignment (periodic signals); by a moment in a signal of each file - rises / falls through a level (a share of each signal's own range, so units do not matter), the biggest jump, the first change of value, the highest / lowest point, the start of the recording, first / second / third / last occurrence; by the cursors - cursor 1 on a moment in the reference, cursor 2 on the same moment in this file, then right-click the file → *Shift this file so T2 falls on T1*. Undo

### Align two recordings

- An autopilot log (.bin / .ulg) and a telemetry log (.tlog) of the same flight: noticed automatically ("looks like the same flight – Align"), or right-click a file → *Align time with another file*. Three independent methods, shown with how reliable they are and whether they agree: autopilot boot clock (the .tlog carries it - exact for every message that has it), matching events (the same texts, mode changes, arm / disarm), signal correlation (ATT.Roll ~ ATTITUDE.roll… or two signals you pick; units do not matter). *Apply & check* opens a tab with the same quantity and both flight modes on top of each other. Undo. Test pair: `python tools/make_same_flight.py out_dir`

## Checks and the file { #checks }

For any recording, not only flight logs (1.27: the Log panel became *Checks*).

### Checks

- **One vocabulary with the report and `check`** (1.54): ✔ PASS / ✖ FAIL only against your declared criteria (limits, a checks file, your own check profile), – not evaluated, waived (listed, never judged); the log's health findings, the data quality and the automatic flags are *observations* - counted apart, never a failure, never red
- One verdict, then tinted cards (green / yellow / red edge): your limits, the data quality (gaps, repeated or backwards time, missing values) and, for a log, its health check; a card's signals plot with one click
- Green means checked and fine (1.37): with no declared criterion (limits, a checks file, your own check profile) the verdict says nothing was judged yet - the log's health findings, the data quality and the automatic flags are observations (1.54: never counted as failed, amber at most). The automatic flags (a signal frozen or flat at its limit, a gap, a spike) are counted with the observations and listed as cards, each a click from its moment - after a log's own health check or a checks file when there is one (three shown, "+N more"). Sweeps the same way: with no limit in the goal every set is shown and none judged (the hold / fail counts read "–")
- *The run at a glance* shows a *Checks: n failed · m to look at · k automatic flags* chip that opens Checks on that run; a check that did not run is said (*The automatic check did not run* · *Try again*), never read as nothing found
- **A count on the Checks button** - red when a declared criterion failed, amber when there is something to look at - and *Automatic report* beside a new file's suggested views
- **Copy as an issue**: each finding as Markdown for a team's tracker (GitHub, GitLab, Jira) - the sentence, the file, when, the signals and the thresholds in force
- **The automatic check from the command line**: `signalviewer-cli check FILES --auto [--strict]` - the same findings, thresholds and words as Checks, with no checks file: observations (never a failure), or pass / fail with `--strict` (exit code, JUnit XML, `--json`)

### Requirements (1.38)

- A checks file (`<name>.checks.json` beside the recording, or `checks.json` in its folder) holds ranges (`lo` / `hi`,
  `during` a state, `t0` / `t1`) and requirements of other kinds: `settle` (in a band - units or % of the step - by a
  time), `overshoot` (% of the step), `rise` (10 → 90 % within a time), `sserror` (the mean of the last seconds
  against the target), `rate` (the fastest change per second), `track` (every sample within `abs` / `pct` of a
  reference signal) and `order` (one moment before another). A target is a number or a reference signal's final
  value in the window; the worst window decides
- The same verdict in *Checks* and `signalviewer-cli check` (exit code, JUnit XML); each failure says what was
  measured, against what and when - a click goes there

### What the app finds by itself - profiles (1.38)

- Every file: the *any data* profile - numbers that are not numbers (NaN / Inf) inside the run, a signal whose one
  frequency carries most of its movement for many cycles (an oscillation), and every commanded / measured pair
  (`Pos_cmd` / `Pos`, `ctrl.alt_cmd` / `ctrl.alt`, `DesRoll` / `Roll`): its RMS and worst error and lasting offset, its
  steps' overshoot and settling (within 5 % of the step or the signal's own noise)
- A flight log adds its own profile (the health check below); its loops are judged by the vehicle's rules
- Your own profiles: `~/.signalviewer/profiles/*.json` - `{"name", "match": ["regex", ...], "checks": [...]}`, the
  checks file's entries applied to every file whose signals match; one that cannot be read is named, not dropped
- The section names the profiles that looked; a file where nothing was found shows no empty section

### The file

- The structure of any recording: a log's message types, a ROS bag's topics, a MATLAB file's structs, a table's column groups - each with its rate, samples, units and gaps, the time base and the values at the cursor; a live link's file as it grows; a click on a column plots it. Under it, folded (1.38): the live instruments and a log's hardware

### Parameters of a run

- One list for every format: a flight log's parameters, a MATLAB file's scalars, texts and struct fields, signals that hold one value the whole run, numbers in the file name, a side file (`<name>.params.json` beside the recording, or a folder's `params.csv` with a `file` column) - each with where it came from
- **Compare with** another open file: only what differs (a parameter changed during a flight counts by its start and its end); *Runs matrix* in Compare shows a MATLAB file's settings and a log's parameters when they differ between the runs

### At a glance and profiles

- *The run at a glance*: up to four numbers per run (the maximum, minimum, mean, first or last value of a signal over the whole run) in mono beside its name - a click goes to its time, ⋯ unpins it, a signal the file does not have is said, not hidden; pinned with the ☆ beside a statistic in the Inspector. The mean is weighted by time, the Runs matrix's mean of the whole run.
- A template is also a profile: its at-a-glance numbers, its instruments and its pinned searches (☆ beside the signal list's search box: a chip under it, kept in the session and the template, with Undo). The built-in ArduPilot, MAVLink and PX4 templates bring theirs (max altitude, max speed, battery used, lowest voltage…; ATT, VIBE, GPS, BAT…); a template you save keeps yours

### Live instruments

- *Checks ▸ The file ▸ Instruments*: big readouts of each chosen signal's latest value at the time (while live: the newest data from a MAVLink link, data sent from Python or a file being written) and the attitude indicator with heading, altitude and ground speed; a reading that stopped arriving says how old it is; tiles added and removed with Undo; a template brings its own

### Simulation examples (1.38)

The servo and the process model are one example now, *a simulation against its requirements* (Help → Examples → a model against its requirements and reality); the car's cruise control is gone from the menu (*a model against its flight* shows a model against a test), the Monte-Carlo folder is the last step of *a folder of recordings, a row each*.

- *A simulation against its requirements*: a Simulink servo (`examples/simulation/servo_step.mat`, multi-rate) with its
  `servo_step.checks.json` - Checks opens on the verdict: it settles, rises and holds, the drive's current stays in
  its 60 A, and it overshoots 11 % against 8 % (one requirement fails, on purpose)
- *A process simulation (HDF5)*: a heated tank, the plant at 10 Hz and the controller at 1 Hz in groups of their
  own; a set-point change, then a disturbance the loop is slow to reject (its tracking requirement fails there)
- *Many runs*: 24 runs of the servo with mass, friction and noise varied (`examples/simulation/montecarlo`, with
  `measures.json` and `checks.json`) - a row per run in Sweeps; the heavy, low-friction ones overshoot
- *A model against its test*: `examples/simulation/cruise_sim.csv` and `cruise_test.csv` stay (open them with *File → Open*)

### Test-bench example

- *A pump on a test bench* in Help → Examples → First look (the example opens run 08, `examples/bench/pump_run_08.parquet`; run 07 and its `checks.json` stay for the command line: `examples/bench/pump_run_07.parquet`): phases as a state, units, a 0.2 s pressure spike, a 2 s gap and a motor temperature that creeps over its limit. Its `checks.json` runs in CI: `signalviewer-cli check examples/bench/pump_run_07.parquet --checks examples/bench/checks.json` (2 of 4 checks fail, on purpose; exit code 1). The app runs the same file: a checks file beside a recording (`<name>.checks.json`, or `checks.json` in its folder) shows in Checks as its own card with the CLI's verdict, and counts in the *Checks* pill above the plots
- An example whose data no built-in view fits opens with *Quick look*

## Flight logs { #flight }

![The health check of an ArduPilot log](images/09_health_check.png){ .sv-shot loading=lazy }

### Flight log (ArduPilot)

- The Log button of the side rail works while a flight log is open (`.bin`, `.tlog`, `.ulg`; a red dot when the log has errors) and is greyed otherwise; nothing changes for CSV / MAT. Events: messages, flight-mode changes, events (ARMED…) and errors in time order, coloured by severity (from the text: PreArm / low / glitch → warning; fail / crash / EKF variance → error), search and filters; click an event → the cursor goes there and every plot scrolls to it; the row in force at the cursor is highlighted. On the plots: warnings and errors (or every message, or none) as markers along the top, text when there is room, full text on hover; events at the same moment are merged. Parameters: search (prefix in bold), changed in flight with each change clickable (`20 → 25 @ 11 s`), not default (when the log records defaults; the default is shown crossed out), differences against another open log; copy or save as .param (`NAME,VALUE`, for Mission Planner / MAVProxy) exactly the rows shown

### Health check

- *Checks* (for a log: its health check): vibration, accelerometer clipping, GPS satellites / HDop / fix, battery (below BATT_LOW_VOLT / BATT_CRT_VOLT for BATT_LOW_TIMER seconds, the resting voltage with BATT_FS_VOLTSRC = 1), EKF variances (FS_EKF_THRESH), motors at full output and motor imbalance (the motor outputs from SERVOn_FUNCTION, named by motor number), board power, errors / warnings in the log. Each finding: a sentence, the moment (click → cursor), the stretches (click → zoom with both cursors on it), *Plot* (its signals in a new tab). Works for .bin, .tlog and .ulg

### Filter review, step response, hardware (1.21)

- **IMU batch sampler** (`INS_LOG_BAT_MASK`): `ISBH` / `ISBD` become `ISBD[i].GyrX … AccZ` at the sensor's own rate; with `INS_LOG_BAT_OPT` 4 (or 2) the samples after the filters are `…Post`. Their spectrum (FFT / Welch) is taken per burst and averaged ("averaged over N bursts") instead of bridging the pauses between bursts
- **Filters** on an FFT plot (or the *ArduPilot · Filter review* template): the harmonic notches' lines at the centre frequencies the log recorded (`FTN` / `FTNS` / `FCN`, else `INS_HNTCH_FREQ`) × the harmonics of `INS_HNTCH_HMNCS` (and `INS_HNTC2_*`), the gyro low-pass (`INS_GYRO_FILTER`), and for a gyro before the filters a dashed line: its spectrum after them, estimated with ArduPilot's own filter coefficients - as ArduPilot's Filter Review
- **Step response** plot type (and a tab of *ArduPilot · Rates (PID)*): signals in pairs (setpoint, measured - `RATE.RDes`, `RATE.R`); the loop's response to a step estimated from the flight by Wiener deconvolution over 2-second windows, averaged; rise time, overshoot and settling; over the cursors' region when they are on; needs 40 Hz or more (fast attitude / PID logging) - as ArduPilot's PID Review and PID-Analyzer
- ***Checks* ▸ Hardware**: the board and firmware (boot messages), frame, ESC protocol, loop rate, each IMU / compass / barometer decoded from its device id (chip, bus, address), GPS and battery monitor types; *Copy* for a forum post - as ArduPilot's Hardware Report

### Built-in views

- Templates (file panel or the Recordings bar): ArduPilot guidance loops (1.43: *Guidance loops* - Plane's L1 navigation (cross-track error, bearing, distance to the waypoint, demanded vs achieved roll) and TECS (height, climb rate, airspeed demanded vs flown, throttle and pitch demand), Copter's position controller (north / east / down, target vs actual position and velocity - PSCN / PSCE / PSCD, or the NTUN of older versions) and the altitude; each also on its own), ArduPilot (attitude, rates, vibration + IMU spectrogram, battery & power, GPS with the track on a map, motors & RC, altitude, EKF), MAVLink and PX4 views. Signals matched without units / instance numbers, with alternatives (EKF3 / EKF2); plots the log cannot fill are left out. User templates match the same flexible way

### Live MAVLink

- *File ▾ → Live links and settings…*, the messages: *MAVLink*: UDP (`udpin:127.0.0.1:14550` for SITL / MAVProxy / a forwarding ground station, `udpin:0.0.0.0:14550` from another computer), TCP (`tcp:127.0.0.1:5760`) or a serial port (listed, with its baud rate)
- The link is recorded to a `.tlog` in `~/.signalviewer/recordings`, opened like any file and followed by live mode; Disconnect keeps it
- Only listens by default; *Ask the vehicle to send data* acts as a minimal ground station (heartbeat + one request for all streams)
- A pill next to Live shows messages per second and turns red when the link goes quiet

### A folder of recordings

- **Sweeps ▸ *File ▾* ▸ *From a folder of recordings…*** (also Ctrl+K and *Investigate ▸ Runs matrix ▸ Summarize a folder*): one row per recording of a folder - the same measures in each (max / min / mean / rms / final… of a signal, optionally only *where* a condition holds) and parameters from the file name (`{vehicle}_{date}`); read one file at a time (memory: one file's), any format, sub-folders not included
- mean, RMS and std are weighted by time on uneven sampling, as the Inspector's statistics (1.41)
- A `checks.json` beside the recordings (1.38, CC13) judges each run as *Checks* does: a column per requirement (`req: <name>`, 1 met / 0 not / empty: not judged) and `requirements met` - in Sweeps and in `signalviewer-cli summarize`
- A `measures.json` beside the recordings (the Runs matrix's *Save measures*: `{"measures": [...], "pattern": "..."}`) is used at once; without one, the folder's first recording opens with the Runs matrix to define the measures on it, and its *Summarize a folder* remembers the folder. The same file runs from the command line: `signalviewer-cli summarize <folder> --measures measures.json`
- The table opens in Sweeps with a *recording* column: tick rows and *Open n in Recordings* opens them together (Compare-ready); a set's detail opens its runs' recordings
- A table of recordings reads as one (2026-11-17): steps *Data → Columns → Limits → Results*, counted in recordings - no *Send runs*, no *Next runs*
- The example *a folder of recordings, a row each* (`examples/folder_of_flights`, ten flights of two copters with its `measures.json`): X8-A's vibration grows flight after flight (18 → 67), X8-B's battery drops on its last flight; the demo's line names it and *Show X8-A* puts its six flights on top, ticked

## Map and 3D { #map }

![A flight on the offline map and in 3D](images/05_map_and_3d.png){ .sv-shot loading=lazy }

### Map

- One **Map** (1.26): the earth with its terrain; its bar's camera *Free · On the object* on a chosen object (2026-11-16: only these two - On the object turns around it with a drag and goes nearer with the wheel, all the way to sitting on it; a double-click on an object, F, Ctrl+K *Map camera*; arrows look around it; a session saved with an earlier camera opens Free, or On the object when it followed one), + / − / fit, *Relation*, *Display*, *▶ Story*; the mouse's latitude / longitude, ground height and distance from the reference (and from the nearest place) in a corner. Without graphics acceleration it is drawn flat and says so. *3D (XYZ)* is the other plot type - any three signals on plain 3D axes, not a map.
- **The trail** (MT1, N5, MV): a *Trail* slider under the time slider, as in Tacview, for every map of the tab (2D and 3D) and always there - left, the object alone; between, the last seconds; right, from the start up to the object; the seconds typed beside it, *The rest faint* behind. **Whole track** beside it (pressed to begin with) draws all of each track; moving the slider leaves it. It is saved with the maps and templates and goes into the report: a picture (PDF, Word, PNG) draws the trail set, and the HTML report's map and 3D pages start on it and have the same slider row and *Whole track* under their time slider.
- **Attitudes in one place** (N11, MV): the plot type *Attitude* (or a map's ⋯ ▸ *Attitudes in one place*) - every object at one centre, drawn as its own kind (aircraft, UAV, multirotor, missile, ship, vehicle), turned only by its roll / pitch / yaw, with a box of each object's angles and differences; opened on its own, **Use the map's objects (N)** beside *+ Add an object* brings the objects set on the maps. *Objects of all N files* beside *+ Object* adds every open file's objects at once. See [Maps](maps-and-3d.md).
- **Places** (1.26): points (with an icon), lines and areas on every Map, and saved camera views - *Places of this session* and *My places* (`~/.signalviewer/places.json`); right-click *Add a place here…*, typed positions (decimal or degrees-minutes-seconds), *Mark this spot*, import `.kml` / `.kmz` / `.geojson` / `.csv`, export `.kml`; a click flies there; in the pages, pictures, KML and ACMI (stationary waypoints).
- **The wow** (1.26): the sun where it was, sky, soft shadows near the objects, drop lines and discs, the last 10 s brighter, camera flights, the view from the object (On the object, zoomed all the way in), the flight display (attitude, ground speed and altitude tapes), a mini-map, and the error surface between truth and a navigation solution (green → red at the 95th percentile; the flat drawing colours the track). Off in the light mode.
- **Story mode** (1.26): the moments that matter (the log's marks, takeoff / landing, highest, fastest, steepest bank, passing a place, the largest error or closest / farthest) played as a guided film in the live page and the app; PDF / Word "The flight in N moments".
- **Settings > Map and objects** (1.26): a new object's icon by its class, a new Map's camera and relation box, *Always flat*, names, track width, model size, m-km / ft-NM, decimal / DMS / MGRS, elevation files, the export rate, the Story - for new things only.
- The Geo plot (longitude × latitude) on real maps: streets (OpenStreetMap, or Esri), light / dark grey (Esri, with labels); *automatic* is the offline map (since 1.23; nothing is sent), the online maps are marked ☁ in the *Map* background picker and an amber *Online map* sign shows while they are used; *Settings ▸ Never use the network* (or `SV_OFFLINE=1`) turns them off, satellite (Esri World Imagery), topographic (OpenTopoMap). Tiles come through the app and are kept on disk (`~/.signalviewer/tiles`), so places already seen work without internet; without internet the map shows country borders and names (Natural Earth, English / Hebrew); when an online map cannot be reached the status says the offline map is shown. *Borders* (a background in the *Map* picker, over the offline map and satellite): country borders with a halo, dashed, and the names, over the satellite photos too - with no internet as well. Track with a halo, start (green) / end (red), the cursor's position, scale bar in metres, the provider's attribution. Wheel = zoom at the pointer, drag = pan, double-click = fit
- The pointer over a time plot of the same tab shows a faint copy of each object where it was at that moment (on the map; a faint point in 3D) - also with the cursors on; nothing moves the cursor
- Every object of a recording found by its names (since 1.24) - every prefix with a latitude and a longitude (`phys.*`, `nav.*`, `gps.*`, `ins2_*`; NED / ENU / ECEF positions too), classed as truth, navigation or receiver - and added at once (one Undo) or chosen, with *Why?*: which signals, by which rule, what is missing, what almost matched; each object takes its signals from its own prefix only. A line in the file panel offers them when the file opens. Truth is drawn as a line, a navigation solution dashed, a receiver as points
- An attitude for an object without one: from its motion (heading along the course over ground, pitch from the climb, held below a speed) or borrowed from another object on the same vehicle - its icon outlined, ≈ on its chip
- Primary and secondary objects (since 1.24): range, horizontal distance, height difference, bearing, relative bearing, closure, time and distance of closest approach, heading difference and aspect at the cursor; their error signals (position, altitude, attitude) and differences over time in NED, ENU, ECEF, latitude / longitude / altitude or along / across the primary's track, velocity differences, all in one click (`relate`, in the backend); click an object to make it the primary, Shift+click a secondary; Q / X keys in 3D
- Smooth motion (since 1.24): drag with glide, wheel and + / − zoom, *Fit everything*, *Follow* (with an offset by dragging; the N button turns the map with the object and back north), arrow / + / − / F / 0 keys; while playing only what moves is drawn again. The 3D camera On the object, with a short flight between views
- *Export the run* (1.26, then called *Export the flight*, a map's or a 3D view's menu; since 1.27 under *Save / export*): *Tacview (.acmi)…*, *Tacview CSV files (a folder)…* (one per object, `Model (name) [Colour].csv`), *Google Earth (.kml)…* (a timed track per object when the log has dates). The ACMI's `Name` is a model Tacview draws (C172, MQ-9, DJI300, AIM-9M, Zodiac, Pickup), the object's name its `CallSign`; objects with no position are left out and named; the shown places go too.
- *Export for Tacview (.acmi)…* (since 1.24, now under *Export the run*): the objects as a Tacview ACMI 2.2 text file - position, altitude above sea level and attitude as the 3D view draws them, 10 samples a second, the kind (plane, rotorcraft, ship, ground vehicle, missile), name and nearest Tacview colour
- Objects whose position is in metres (since 1.25) - NED, ENU or ECEF - are found and added like latitude / longitude ones: `tgt.ned.x`, `nav.x_ned`, `ship.ecefX`, `boat.pos.north / east / up`; every ArduPilot EKF lane (`XKF1[n]`, `NKF1[n]`) with its own attitude through the EKF origin (`ORGN`), PX4 and MAVLink local positions through theirs. The origin is found (the object's own `ref_*`, a known group, an `origin` / `ref` / `home` / `datum` group beside it), explained in *Why?*, and never offered as an object; a row without one opens *Advanced…* with a suggestion
- The rings explained and chosen in one place (since 1.25): a tooltip on each ring, ring marks on the chips, and the relation box's first line - *Reference*, *Compared with*, ⇄ - the same on the map and in 3D
- *Compare objects…* (since 1.25; the relation box's *Compare…*, Ctrl+K): reference, objects, position / velocity / attitude, values / errors / both, the frame (NED, ENU, ECEF, LLA, track) → a tab per quantity with every line named and coloured by its object, and the errors' statistics on the full data (RMS, mean, largest, 95 %, time of the largest - a click puts the cursor there); copy / CSV. The four earlier actions are one-click presets in it
- *Compare with similar…* (since 1.25; a signal's or a group's menu, Ctrl+K): the signals of one file whose names differ in one part (`nav1 / nav2 / truth`, `[0] / [1]`) as families - values, errors against a reference member, angle differences wrapped
- A map leaves the app (since 1.25): *Save image (PNG)* (this view or all the tracks), *Save as HTML (opens offline)* - one file with the tracks, a time slider and values on hover - and maps inside reports (PDF, Word, HTML)
- The whole process from a script (since 1.25): `rec.objects()`, `sv.compare_objects(…)`, `sv.similar(…)`, `sv.map_image / map_html`, `sv.report`; `signalviewer-cli objects | compare-objects | compare-similar | map` (with `--tolerance` for pass / fail and JUnit); `POST /api/objects/detect | compare | similar` - the same numbers as the dialog. See [Scripting API](api.md) and [Command line](command-line.md)

### Map backgrounds, height profile, arrows (1.27)

- **The *Map* background picker** in the corner of every map (2D and 3D): each background as a picture of the place on screen - Offline (the default), the online maps marked ☁ (greyed out with the reason when *Never use the network* is on), *Borders*, *Satellite + roads* (Esri satellite photos with the roads and their names) and your own maps; opening it downloads nothing
- **My maps** (*Add a map…*): a raster MBTiles file (fully offline) or an XYZ / TMS tile server of your own, in 2D, 3D, exported pictures and offline map pages; *Never use the network* blocks a server on the internet, not one on this PC or a private address
- **Keep this area offline…**: an area's tiles at chosen zooms, the size estimated first, progress, Stop, the kept areas with their size and Delete - only where the map's terms allow it (ground heights, your own servers); OpenStreetMap, Esri and OpenTopoMap forbid bulk downloads and the dialog says so
- A quieter offline map in both themes (land and water a step off the app's colours, softer relief, roads muted by their order); the camera bar is one glass bar in the top corner, the data box at the bottom corner, nothing covers anything else
- On a small map pane (under about 560 x 320 px) the colour key, the data box and the relation box are one-line chips that open on click, one at a time, and the camera bar is a single row of icons (1.48); the data box writes every value with one precision per unit - height 0.1 m, speed and climb 0.1 m/s, angles 0.1 degree, feet and ft/s with the imperial setting - the same on every file. With no internet a map tile missing from the disk is answered "none" (HTTP 204), so the console stays quiet and the map draws its offline state
- Messages with no file open says to open one; with two files the first stream opens by itself (1.48). The Checks health check answers an empty result for a file with nothing to judge (a simulation or HDF5 file), not an error. The Recordings tool rail is not shown beside the Report, whose tools it does not act on (1.48)
- **Height profile** (*Profile* under the map bar's ⋯): the object's height and the ground under it along the distance, for any recording with positions; the cursor's moment marked, a click moves the cursor; coarse ground data is said, with how to get finer (`.hgt`, or keep the area offline)
- **Arrows along the path**: any two signals (north and east components - a wind, a velocity, a force) drawn as arrows along an object's track on the map and in 3D; the file's own pair is offered (an ArduPilot log's estimated wind, a CSV's velocity)

## Sweeps: a sweep's results { #sweeps }

A second work area (the top bar: *Recordings* · *Sweeps*) for a table with a row per run - the
parameters and scenarios first, the outputs last (CSV, Parquet or Excel, or a folder of them) - and
the question *which parameters hold in every scenario, and which of them is best?* Try it on the
example: a drone's roll controller (kp_roll, ki_roll, filter_hz; wind, payload, gusts; roll error,
overshoot, energy...), with a second, finer sweep to merge. The same answer on the command line:
[`signalviewer-cli sweep`](command-line.md#a-sweeps-results-sweep).

### The steps

- **The four steps of every study** (a table or a study file; 1.52, five until the goal moved into Columns): 1 Data · 2 Columns and goal · 3 Results · 4 Next runs (a table of recordings: Data · Measures and limits · Results) - open from the start, also for a study with no runs yet (a step with nothing to show says what comes next); the step bar says where the study stands (*envelope 14,436*, *no runs yet*, *after round 1*). *Data* is what happened, *Columns and goal* what each column means, for the inputs the envelope to run and for the outputs what is good, *Next runs* how to run and the rounds.
- **1 Data**: every table loaded is listed apart in the tables' column (only in Data, resizable; tick to merge, show, export as CSV or as HTML with its parallel plot - its axes, colour, filters and zoom as on screen -, *Remove from the study* with Undo); the table page by page and sortable (the name column fixed), or every run as a parallel plot (a click on a column's name colours by it; the wheel and + / − zoom, a drag pans, a click on a line shows that run and marks its row in the table). **Merge** makes a new table from the ticked ones: the rows one under the other (a column some lack is empty there) or side by side on key columns (join), with a source column (its name yours) and duplicate rows removed if wanted, a preview of the rows; the tables merged stay; in a study the navigator chooses the table the next steps work on; each table merged in is an *iteration*. A table with duplicated column names opens with `name.1`, `name.2`…; an empty or header-only one says what to do; with many tables open their tabs scroll.
- **2 Columns and goal**: one table, a row per column, the same before any run (a study run from the app) and with a table open - *Column*, **Role** (one drop-down list, guessed: *Parameter*, *Option (compare)*, *Output*, *Scenario* (what you don't choose - wind, payload; a set must hold in every combination of them), *Working assumption*, *Monte Carlo seed* (the rows of a set in one scenario that differ only by it are its samples, judged together; a column named `seed`, `mc`, `mc_index`, `iteration` is guessed as it), *Identifier* (a run id or a recording), *Not used* - each explained), its values or *To run (the envelope)*, then the goal: *At least*, *At most*, *Optimize*, *Weight* (below), and *File* (optional, a study run from the app). Renaming a column renames it everywhere in the study (values, file, link, conditions, the goal, the command's `{{name}}`); deleting one takes its own limits and its part of the goal with it. Above the table undo / redo, *Reset to guessed roles*, *Template ▾* (save to a JSON file, load - *12 of 14 columns matched, 2 new columns need a role, 1 formula skipped (missing payload_kg)*, the columns to check marked) and the study's numbers in a row (runs as *640 of 1,922* when conditions are filtered); in the side panel each condition as a folding card (many values: a search, *+N more* with each value's runs, All / None, a min-max range), *Split results by this*, the columns that tell nothing marked *not used* in one click, and new columns - a formula per run (`range_m / payload_kg`, completing names and functions, the first run's value or what is wrong; conditions and text as well: `if(wind > 8, "high", "low")`, comparisons - also `0 < x <= 5` - and `and / or / not`, `x in (1, 2)`, `name == "mild"`, `contains(name, "B")`, `between(x, lo, hi)`, `bins(x, [0, 5, 10])`, `rank(x)`, `pct(x)`, angles and units `deg2rad`, `rad2deg`, `wrap180`, `wrappi`, `hypot(a, b, …)`, `pow(x, n)`, and several columns at once `mean(a, b, …)`, `sum(…)`, `min(…)`, `max(…)`; a text result is a new condition (a scenario) with its own card, a number one is an output or, when chosen, a condition) or one value per parameter set (min, max, mean, median, P10, P90, spread, count, *count_true* and *share* of a condition column - in how many of its runs it held - over all its runs or some conditions), changed and deleted from a list. *Table tools* (S2, SX4): first *New column from a formula* - a column and a one-click transform (× factor, + offset, deg → rad, rad → deg, abs, sin, cos, wrap ±180 / ±π) or the mean / min / max / sum of several columns fill the formula into the editor, a new column every time (the raw one stays), also from a column's axis menu; then drop every *Not used* column, keep only the runs where a condition holds, a column's shown name and unit; last, folded, *Correct one cell* (a run that wrote a wrong number) - steps of the study (the file never changes, Ctrl+Z, saved with the study); *Export the table* writes CSV, Parquet or Excel as edited, with a `.recipe.json` beside it.
- **The goal, in the same table**: on a column's row - *At least* / *At most* (a limit is a filter on its column; an output must meet it in every condition; empty = no limit, with how many sets meet each) and *Optimize* (Minimize / Maximize; *Weight* shows once two outputs are optimised, with each one's share in %); Ctrl / Shift-click choose several rows and one bar sets them (a value or a % of each column's range); a new column says *new*; a limit on a column no longer used is said. Beside the table: the goals as tabs (Goal 1, 2…), how many sets hold, *Judge each set by* - the worst case over the scenarios (default), the mean, the median, the value 90 % of the runs reach or the best case, said in the goal's label - and *More on the goal*: conditions in at least *k* combinations, in at least *N %* of them or in chosen ones (the column found by typing part of its name), *and* / *or*, an expression to optimise, *Robust to* a parameter (± %, ± a value, ± grid steps). Under the table: what blocks, how the sets are ranked with two or more to optimise (*the weighted score* or *the Pareto front, then the closest to the ideal*, and *Show the Pareto front*), the goals compared side by side. One live line follows each change - how many hold, the best goal, *Results →*.
- **Weights drive the next rounds** (a study run from the app): several outputs with weights become one score per run - each output scaled from its best to its worst value, measured once on the runs that meet the limits and kept in the study file so the rounds stay comparable (*Measure the scales again* re-measures); 0 is the best, lower is better. *Near the best*, *genetic*, convergence and the best set go by it, and Results ranks the study's table by the same score. The Pareto front is a view; the next round goes by the weighted score ([Run from the app](launcher.md#several-outputs-with-weights)).
- **3 Results**: it opens with *The best set* - how many hold, the goal, the parameters, each limit's margin, *Open it*, *Run near it* (the next round near it, or Next runs' *Near the best*) and *Export* (its runs); *Groups* beside it - a click on one (all, holds, fails, Pareto, your own) draws its sets thick and marks them in the table, with its mean per set beside All's; right-click: compare it with the active group (side by side, the difference), keep only it, exclude it, export its runs; *Save as group* after a drag on an axis (a how-to with a picture the first time); *Show: Holds ▾* (all, holds, fail, a group) for the table, the lines and the export; *Parameter sets · N* and *All runs · N* (how many lines each draws) - the parallel plot filtered as in HiPlot (drag on an axis, Shift-drag for another range; zoom), *Keep* / *Exclude* / restore, undo / redo, the goal's axes (rank, score, each objective), *Fit to width*, export the shown as CSV or the plot as HTML; the sets best first with each condition's worst case and margin (*Other outputs shown per set as* mean / min / max ... above it), *why it fails* for a set, columns, sort, Export; *Charts* - as many as wanted, 1 / 2 / 4 in a row, each duplicated, removed, exported (PNG, a high-resolution PNG, HTML) and in the report or not (lines, points, bubbles, histograms, contours of one column over two, boxes, a matrix, maps, Pareto - any two objectives, the *balanced* set starred, each set's Pareto level -, principal components / clusters, a self-organising map). **4 Next runs**, for a table: where to run more (*Sharpen the edge*, *Near the best*, *Where scenarios disagree*, *Fill the gaps*, *Finish what's missing*, *Is it robust?* - on the parameters chosen, the budget shared equally, in proportion to what each found or by hand; exported as CSV, TSV, JSON, MATLAB .m or Python .py; beside them the re-run list you collect from the table and a set's details). The **report** (HTML, Word, PDF or CSV, with the process: a journal of the final steps, the iterations, *Where it comes from*; the Charts ticked, next runs' maps, the best set per split value).
- **Big tables**: a parallel plot draws every run as a line up to *Settings → Sweeps: most lines to draw* (200,000 by default; up to no limit), a few lines at a time so the page answers at once; above it **every run is still in the picture** – where many runs pass, a shade (darker = more), the rare runs (the outliers) as their own lines, the picked run and the open set always as lines – or, chosen in Settings, a sample of the runs the filters keep (said under the plot). The axes span the whole table. Counts, *Keep* / *Exclude*, a group saved from a brush, *Export shown* and the Charts (histograms, boxes, correlations, history, point plots) always use every run; a table's HTML page carries as many rows as the plot draws. A new limit or goal answers in a fraction of a second even on millions of runs: what does not depend on it (each result per parameter set, the worst cases, the grid of neighbours) is worked out once per table, and a newer question stops the one before (1.56.1).
- **Filters remember their tab**: a filter made in *Parameter sets* on a per-set value (an output's mean or worst case, the goal, a margin, rank, score) keeps sets – *All runs* shows every run of them; one made in *All runs* keeps runs – *Parameter sets* shows the sets with a run that passes; a filter on a parameter is the same in both. A chip above the plot says what was kept in the other tab (× clears it). With conditions, a *holds* axis (✓ / ✗) is on the plot by default.
- **No point left out of a picture**: X-Y and 3D plots, map tracks, error traces and the Monte-Carlo envelope keep, of each stretch of a long recording, its highest and lowest values, as the time plots do – a one-sample spike is always drawn.
- **A parameter's options** (*Results ▸ Decide*, a parameter under *Parameters - compare the options*): each option on its own runs - its best sets of the other parameters, the price against the best option, what else changes with the option, the limiting condition and its margin, the closest set where none holds; the report part `[[sweep across options]]` (a chart and a table); no set run at the other options, no robust choice
- **Decide** (*Results ▸ Decide*, the decision page's own view, as the saved page and the Report): three offers - the best result for the plan (its risk), the compromise ★ (the trade-off's best trade, recommended), the safest (one card when two are one setting); the decision needed; the main picture by situation (the trade-off, or what it would take - each limit's move, *Apply*); Tune for…; all options; the engineers' detail folded; the report the decision alone or with the engineers' appendix
- **Across a column** (behind *Decide*; its parts are the report's appendix): a column studied value by value - the best set chosen for each value on its own runs, then run at every other value: where it holds or fails (the condition that fails), the limiting condition at each value (the smallest margin as a share of its limit), the loss against each value's own best, the robust choice (holds at every value, the best worst case), the best k per value; the goal and each condition scenario by scenario as violins per value, coloured by the value the set was chosen for (the price against each value's best, the runs past a limit); each chosen set run by run as a parallel plot, coloured by the goal, the rank at that value or any column; the report's own words (kept in the study and its template, so the next table's report is the same); a configurable report (summary, the two violin charts, the loss across the values, the loss table, the margins, the sets, each value alone) saved as a page, PDF, Word, Markdown or CSV, carried into the report document's `[[sweep]]`, and `signalviewer-cli sweep-across` for scripts and CI.
- **The Across report's charts are live** in its HTML page (the saved report, the Report's preview and *Save as HTML*): the mouse shows each point's numbers (the value, each run's scenario, its set, how many runs a dot stands for), a click on a legend entry hides that set, Ctrl+wheel zooms, a drag moves, a double click goes back; PDF and Word keep the pictures. The Sweeps charts (histogram, box, History, Points, contours) carry numbers and grid lines on both axes; *Export PNG* is twice as sharp.
- **The goal at every value** (Across): the goal itself at each value or combination - the band of the sets that hold (worst to best), each value's best, each chosen set on it - in the tab and the report (part `level`).
- **The table read by itself** (AR 4, [Writing a report](reports.md)): before any question - `[[sweep auto]]`, the *Automatic report* (every table open in Sweeps), `signalviewer-cli report --auto --sweep results.csv`: the best set by its worst case over the scenarios, what moves each result (the share each parameter and scenario explains, the mean per value drawn), failures and where, the sets that hold up and how many none beats on every result, what to try next. Example: [the drone tuning table](live/sweeps-drone-tuning-auto.html).
- **One report, the decision first** (*Across ▸ Save the report…* as `.html`, `sweep-across --out x.html`, TR14 / TR16; the same page as the Report writes for *Put in the report*, the decision part live in it, every chart and table after it): one HTML file from the question to a choice for a manager - the question in one sentence; the recommendation (the setting that works in every solvable case when it costs little in the most likely one, else the most likely case's best) with one line per case; the decision needed and its price (accept a breach of a named limit, take the setting that works everywhere, or loosen named limits - *Apply*); choose between the best - every candidate setting a point, what it gives up in the planned case against the most it loses in the others (red where it breaks a limit), the settings nothing beats in both joined, the best trade starred and said in words, a click shows it (also in PDF / Word as words); *Tune for…* each case: the goal and every limit as violins, every run a dot, the best possible in each case, the critical limit named; all options at a glance - and, folded, for engineers: the limits (on / off, moved), each case alone (the best sets, or what each limit would need), side by side, the plan (most likely / a given case / unknown) and the scope, greedy / balanced / safest with a tolerance, the hard case, loosen the limits, every set, a decision record (JSON). What-ifs are answered in the page (the same rules as the app, checked by a test) and every change of the settings can be undone and redone (↶ / ↷, Ctrl+Z / Ctrl+Y); *Present* - 10 slides, arrows, Esc, `#present=1`; English and Hebrew, light and dark, prints; the report part `[[sweep across decision]]`. Example: `examples/sweeps/mission_assumptions_report.html`.
- **Working assumptions** (a role in *Columns and goal*): several columns studied together in *Across* - every combination of their values the table has, or paired by index, any combination left out, each assumption's values ordered from the most likely to the least (the combinations, charts and tables follow); *Each working assumption alone wrong* (per chosen set: the combinations that differ in that assumption only - how many hold, the largest loss) in the tab, the report (table + heat map) and `[[sweep across sensitivity]]`; computed as a background job with progress and Stop; carried by a template to the next table; the example *a tuning and its working assumptions*.
- **Split by**: one condition's values apart - *All together* or one value (a set must hold in every combination of the other conditions with it), the best set per value side by side, a group of each value, re-runs kept with their value.

### Studies, templates and undo

![The Sweeps welcome: Continue, I have results, Run from the app](images/67_sweeps_welcome.png){ .sv-shot loading=lazy }

- The Sweeps welcome (1.52): three columns - **Continue** (the last studies, or a saved one), **I have results** (*Open a file or a folder…*: a table, a folder with a file per run, or a folder of recordings, told apart by itself) and **Run from the app** (*Start from nothing*, *From a template ▾*) - each with its *Examples ▾*; *File ▾ ▸ New study…* shows the same screen. When the loop converges its page writes the answer in words (*Kp = …, Ki = …, Kd = …* and its value)
- One *File ▾* (the top row): *New study…*, a table, a folder and *Open a saved study* (a table's `.svsweep` or a study file, `.svstudy.json`); *Save the study as a template…* (its columns, goal, how it runs and how the next round is chosen, with the scripts it runs - not its rounds; `~/.signalviewer/study_templates`)
- **The envelope, typed in Columns and goal** (a study run from the app): the columns the program will write (typed as in a spreadsheet - name, Enter, values, Enter -, pasted from Excel a line per column, or *Paste a header line…* with each role guessed; the rows stay in your order, *Alt+↑* / *Alt+↓* move one, and `{{param_pairs}}` follows it), each a parameter, a design choice, an output, a scenario, a working assumption, the Monte Carlo seed (the app's own column, a fixed row once *Monte Carlo* at the side is on) or not used (the same roles as an opened table's, without identifiers - the app makes the run ids; a design choice goes into the study's *Design choices*, a working assumption runs as a scenario and is studied in *Across*), and for the inputs the values as in MATLAB (`Kd: 1:1:15, 18`, `Ki: 1:0.01:5`, `wind: 0, 5, 10`; a range with no step is continuous); *Linked parameters* move together, *Conditions on the inputs* hold; the runs in the envelope and not run yet are counted, never listed (*≈* when estimated). With a table open, the same screen shows a *To run* column beside the values in the data. The goal (limits, what to optimise, weights) is set in the same table, before round 1. *Load / save* reads and writes the columns with the goal as a CSV file or a template (`name,role,values,file,link,at_least,at_most,optimize,weight`; example: `examples/run_envelope/columns.csv`; a file without the goal columns leaves the goal as it is)
- One table per system with a `round` column (`next/collected_<table>.csv`): the navigator lists the study's tables with their rounds; a chip per round on top of Data and Results says and chooses what is computed (from seven rounds a field: `1-5, 9`), *Colour by round* in Data's parallel plot; the open table follows each round as it comes back. Older studies (a table per round) open the same way - a row's round from its folder
- Results › *All systems together* (two systems or more, ranked together; a study with one table is ranked on its own)
- **4 Next runs** (1.52): *the next round* - round 1 (the start grid, *the first* n, a *spread* of n, the sets *where* a condition holds, or *all*; *Round 1: 240 of 111,132 runs*) or the loop's card with *chosen by*: *the envelope's next part*, *near the best* (the kinds of the table's *Suggested runs*, folded in it - one engine), *genetic* (population, mutation, elite, a seed; every child within the envelope and its conditions, never a set run before), *my optimizer* (your program gets the state and writes the sets) or *a new envelope by hand*; *Scenarios* for each proposed point, beside the number of runs, for every way of choosing (every scenario - the default -, one per point taken in turn, or the values chosen; a continuous scenario gets common draws; the cost said first - *8 points × 6 scenarios = 48 runs* - and a budget of runs also said as points; a set that misses scenarios is flagged *3 of 6 scenarios* with *Run the missing scenarios*; Ctrl+K → *every scenario*); *Stop when* (rounds, runs, better by less than x % in N rounds, a goal value, hours) - and *Advanced options*: this PC (one at a time or in parallel, a time limit per run, retries, a work folder per run), a wrapper (`{{envelope}}`: the whole round as one `envelope.json`) or the farm; where the runs write (a folder, any file names, one row or many; each row matched to its run; *Empty it before the round*: ask, always, never); one table from the app, the wrapper's file or your merge program. The tabs: *Rounds* (one row per round, the convergence chart, *Open its runs*), *This round* (live: waiting, running, done, failed, over its time limit, each run's log; the round's check - sent, back, failed, rows of no run, duplicates, missing outputs - also in `round_<k>/round_report.json`; *Re-run failed*, *Merge again*), *Map*. *Stop after this round*, *Stop now*. A table opened alone gets *Run from the app…* (it makes the study file). Example: *an envelope run round after round* (`examples/run_envelope`)
![Try it with an example: a guided case after its round 1, its checklist above the steps](images/70_sweeps_case.png){ .sv-shot loading=lazy }

- **A round always ends** (1.60): a wrapper's round by its exit code (a run with no result is failed or *no results*), a farm whose submit only queues the runs (*Advanced options ▸ When the round ends*: *the launcher's command returns at once*, a queue check - `squeue` / `job list` - and a cancel command for *Stop now* - `scancel` / `job cancel`), a time limit per round (a warning when a wrapper or a farm has none), a merge program that fails (`merge_error`) ([Run from the app](launcher.md))
- **Columns and goal, one step** (1.62): the steps are Data · Columns and goal · Results · Next runs. Each column is a row - its role, values, *At least* / *At most*, *Optimize* and *Weight*; several outputs with weights are one score (shown as *score (1 = best)*) that *Near the best*, the genetic search, the stop conditions and the best set go by. *Load / save* keeps the goal in the columns' file.
- **Next runs**, over the whole width: three cards - *1 The program* (one field, *Browse…*; each run starts in its folder), *2 The command* (*Start from* / *Insert* / *My commands*, `{{` lists what can be put in), *3 The results* - and the rest in one fold, *Advanced options*. The round's bar: what it takes, how many runs, one main button *Run N runs* with *Try one run* and *Run until a stop condition*. Under it **the runs about to be sent**, a row each: change a value, untick, copy or add a run, *Export CSV* / *Import CSV…*, *Back to the proposal* - for this round only, the envelope stays; while it runs the same table shows each run's state, time and log. The real command of the selected run is always under the table ([how](launcher.md#the-runs-about-to-be-sent)).
- **Changes in the middle of a study** (1.62): the goal, a limit, how a set is judged, an input added / removed / renamed - earlier rounds are kept and ranked again, and *Next runs* says what the change did ([Run from the app](launcher.md)).
- **Your own program's command line** (1.61): no parameters file needed - the command takes a run's values as `{{azimuth}}` (any column by name), `{{param_pairs}}` (`name value name value …`), `{{param_count}}` and `{{run_index}}` (the run's number in the whole study), each value one argument at full precision; on this PC runs go in parallel by default (every core but one, *Advanced options ▸ In parallel*). Example: *Your own program: -o -mc -seed -per -perdata* ([Run from the app](launcher.md))
- **Monte Carlo** (1.61): Columns and goal ▸ *Monte Carlo* - samples per set, the seeds (the same for every set: common random numbers), *One run per seed* (`{{seed}}`, `{{mc_index}}`) or *My program runs them* (`{{mc_count}}`, a row per sample), *More samples for the leaders*; the goal's *Over the samples* (mean, median, p90, the worst sample) in each scenario, then across the scenarios; Results shows a 95 % interval for the leading sets and compares the best with the runner-up on the same seeds - *better with 95 % confidence* or *cannot tell apart - more samples needed*
- **Merge now** (1.61): what has come back, while a round still runs or after *Stop now* - the runs without a result listed, the round marked partial; a farm that only queues is merged once, when its round has ended (results in and fully written, the time limit, the queue check, *Stop now*); the round's report says why it ended. Results files with empty lines or empty cells open (an empty cell is a missing value; the lines skipped are said); 10 000 result files are collected about 3x faster on a local disk, up to 11x on a slow share
- **Try it with an example** (1.53): *Run from the app* (and the welcome gallery's *Sweeps*) has seventeen guided cases (a PID model, and stand-ins for your own program's command line - with Monte Carlo, in a `bin` folder with values in an XML, started by its number) - how the runs start, how results come back, each way of choosing the next round with its stop, design choices run from the app and in a finished table - each written fresh with a four-line checklist above the steps; **Try it ▸** beside every choice of *Next runs* opens its case ([how](launcher.md#the-example-and-study-templates)). A round that brought nothing back is sent again, not followed by a new one.
- **The study in hand waits**: opening an example, a template, another study or a new one puts the one you are building aside
  whole - what was not saved too, also with no file yet, its tables and the step. *Back to my study* stays in sight over the
  steps (up to 5 wait), also after the app was closed.
- **One report** (1.41; by the table's name since 1.45): *File ▾ → Report…* (or Ctrl+K → Report) puts the answer into the report document as `[[sweep NAME]]` and opens the Report (top row; pressed again it goes back to Sweeps) - saved there as HTML, PDF or Word beside the rest of the work. With a study file open the part is the study's (what varies, each table's goal and limits, the shared answer with each table's verdict, the rounds run); else the active table's (the question, how the answer was reached, the journal, the figures on screen, the best sets, where it comes from). *File ▾ → Export the answer (CSV)…* writes every parameter set with everything computed for it
- One Undo for all of Sweeps: Ctrl+Z undoes the last change, in a table's question or in the study's set-up

- Every change is undone with Ctrl+Z (Ctrl+Y redoes); the open studies are kept and open again where they were; a study is saved as `.svsweep`; *Follow the file* reads a table again when it changes.
- *File ▾ → Export…* (1.43): tick what to take - the whole table (as the study edits it), the runs the filters keep, the answer, the charts on screen (a PNG each), the study's report to a Confluence page; tables as CSV or Excel; the files into one folder, named after the study
- *File ▾ → Clear ▸*: groups, charts, filters and the re-run list; the goal and the results (the columns stay); start the study over; everything (every study closed after asking - the notice's *Undo* opens them again).
- Templates (*File ▾ → Templates…*): the roles, goals, maps, table columns, robustness and next runs' choices, applied to another table with the same columns (offered when one fits), exported to a file and imported.

## Reports, sessions and templates { #reports }

![The template library](images/13_template_library.png){ .sv-shot loading=lazy }

### Reports

- **A report you write** (since 1.31, [Writing a report](reports.md)): *Report* at the top, beside the areas (*Recordings · Sweeps · Report*), opens an editor in place of the plots - Markdown (headings, lists, tables, callouts, pictures, `$math$`) with `[[tab.plot]]` for a plot or a whole tab and `{{ max(Roll) }}` / `{{ rms(Roll - DesRoll, when="Gust") :.2f }}` / variables for values computed on every sample; a live preview beside it; an *Insert* list (tabs and plots, a value form, the investigation's parts, conditions), suggestions after `[[` and `{{`, *Add to report* on a plot or a tab; what cannot be filled is said in place; HTML, PDF and Word from the same text; an older session's report opens as the document its form made
- **The report editor's toolbar** (1.40): heading, bold, italic, lists and a link as buttons; **Insert ▾** puts in a table, math, a LaTeX block, a callout, a page break, a picture or a comment.
- **The report editor's keys** ([Writing](reports.md#writing)): Ctrl+Z / Ctrl+Y undo and redo a run of typing or a piece put in (with the cursor), Ctrl+/ a comment (`<!-- -->`, `%` in LaTeX - left out of the report, references too), Tab / Shift+Tab, Alt+↑ / ↓, Ctrl+Shift+D on lines
- **LaTeX in the report** (1.33, [Writing a report → LaTeX](reports.md#latex-as-in-overleaf-offline)): *Source → LaTeX* (the report's ⚙) makes the report a LaTeX document (your preamble and packages) in which `[[plots]]`, ready-made `[[parts]]` and `{{ values }}` still work - a figure as vector PDF, the part's sections and tables, the number on every sample; the preview is the PDF the computer's own TeX makes (TeX Live / MiKTeX / MacTeX - offline), an error at the line of the text; a ` ```latex ` block or a formula matplotlib cannot read (matrices, `aligned`, `align`) drawn by TeX in the page, the PDF and Word of a Markdown report; *PDF (LaTeX)* typeset here and *LaTeX (.zip)* for Overleaf (`main.tex`, figures, `latexmkrc`)
- **Ready reports and ready-made parts** (1.32, [Writing a report](reports.md#ready-reports-and-ready-made-parts-132)): beside the text, what the open files have - commanded / measured pairs, objects with the guessed reference, states, files to compare; one click writes an *Automatic report* (1.50: everything found on any recording - the verdict against the requirements, the automatic check `[[health]]`, every signal plotted, each signal's mean in each state, the chain's final table), a *Comparison of the files*, *Several runs*, *End to end*, a *Lab sheet* - and (1.45) the templates *Sweeps report* and *Recordings and Sweeps together*, each kept in Help → Examples → *a report and its template* and opened on its data, made of parts the user edits: `[[tracking]]` (error, delay, overshoot, settling, pass / fail), `[[navigation]]` (position / velocity / attitude errors against the reference), `[[states]]`, `[[trajectory]]`, `[[moments]]`, `[[differences]]` (signals ranked by how much they differ overall and in their own region, the central region of the change, the first to diverge, zoomed plots, states and parameters that differ), `[[summary]]` (what to look at), `[[plot A, B]]`; tables pasted from Word / Excel and pictures kept in the session; the user's own report templates (*Export my templates…* / *Import templates…* move them and the saved parts to another computer as one file); a session template carries its report; demo recordings in `examples/report_demo`
- **Several runs: what sets some apart** (1.50, [Writing a report](reports.md#several-runs-what-sets-some-apart)):
  `[[runs]]` puts the open runs side by side; `[[runs max Temp]]` / `[[runs max Temp > 60]]` finds the runs where a
  result is different and ranks what else is different in exactly those runs (each signal's statistics, the file's
  and the file name's parameters) - what separates them completely first, with the odds of a chance separation said;
  `[[sweep why COLUMN]]` asks the same of a Sweeps table's columns.
- **Several runs on one verdict model** (TM7, 1.54, [Writing a report](reports.md#ready-reports-and-ready-made-parts-132)): the several-runs report (1.62: the *Automatic report* of three files or more) opens with the verdict and `[[campaign]]` - each check's pass rate across the runs, the worst run (the smallest margin), the intermittent checks, each run's own verdict, counted per check × run and said so; `[[campaign cpk]]` the capability index only from 30 runs, in the appendix. The *Comparison* report opens with `[[comparison]]` - what fails only in the second run, only in the first, in both, what moved most - before the signals' differences
- **Send it as one page** (the report's *HTML*, *Save the page (HTML)…* - the replay and the HTML report are one page since RV8, the report's text below the plots when written; Ctrl+K *Send this view as a replay page*: the tab alone): one HTML page that opens in any browser offline, on the moment shown - one cursor for every plot and map (a click on a plot or the page's timeline), Play (Space, ×0.5 - ×30) with the plots following, one zoom for every time plot, the log's errors / warnings, the findings and the notes as marks, `#t=` in the address keeps a moment, a *Made with Signal Viewer* line; *Open it* shows it in the browser (1.25)
- **A report that reads in a minute** (RP, 2026-12-10): the saved page opens on its answer; every section is folded to one line (a dot for the worst it holds and its first sentence; *Open all*, print opens all); *What to look at* links each finding to the section that found it; `[[chain strip]]` the chain's stages in one line; a tab goes in as its grid (2 × 2, 2 × 3, the tab's widths); a state beside values a band of its states; a difference on the right axis; the map page as the app's map (a track coloured by a state or a value, aim points, the log's events, arrows, the height profile).
- **The report as a presentation** (RP8, [Writing → decks](reports.md#writing)): *Export ▸ Presentation* - *Short* (the answer, one slide per section with its key plot) or *Lecture* (every section, each plot its own slide, the full text in the speaker notes) as one offline HTML page of slides or an editable PowerPoint (.pptx), English or Hebrew; every slide fitted to its frame (the text smaller, a long table cut to the rows that fit), plots drawn large enough to read from the back of a room; `signalviewer-cli report … --format pptx|deck --deck short|lecture`.
- Preview in the app, live as you write
- Interactive offline HTML - **one live page** (1.26): one time bar for every plot, the map and the 3D view (Play, the log's marks); each plot keeps its zoom and statistics
- The 3D view in reports: live in HTML (three.js, offline; its picture without WebGL), a picture in PDF / Word / PNG; its own offline HTML from its ⋯ menu
- A plot that cannot go into a report (a video, occurrences) is listed with the reason, not left out
- A single plot: PNG, a high-resolution PNG for a report (twice the pixels), SVG, or an interactive page (HTML)
- **Drag a plot or a tab out of the window** (the plot's ⠿ grip, or the tab itself): on a folder or the desktop it becomes an interactive page (HTML, every sample); on Chrome or Edge it opens there as that page; in Word, an e-mail or an editor (Confluence's too) its picture with the title. A web page cannot take a file from a drag, so for a Confluence page live the toast after the drop offers *Send to Confluence* and *Copy for Confluence*. (Dragging files out works in Edge, Chrome and the desktop window; in Firefox the picture only)
- **The whole report to Confluence** (1.43, the Report's *PDF, Word… ▾ → Send the whole report to Confluence…*): the written report - text, tables, every plot live - in one frame on the page that grows to its height; where on the page as below; sent again, it replaces its earlier copy in place. A Markdown report (a LaTeX report is a PDF: attach it by hand). A Sweeps study's report the same way (*File ▾ → Export…*)
- **Send to Confluence** (a plot's ⋯ menu, a tab's right-click menu, Ctrl+K) - **the easiest way**: the plot or tab, live with every sample, straight onto a Confluence page - paste the page's link, OK. The app attaches the page and adds the macro that shows it at the page's end (Confluence's REST API); sent again, the attachment gets a new version and the page stays as it is. Once, in *Settings → Confluence*: the address and a personal access token (Confluence: your picture → Settings → Personal Access Tokens → Create token; Cloud: your e-mail and an API token) - *Save and test* says who you are. The token stays on this computer; the app sends to that address only, only when you send. **Where on the page** (the first question explains it): write `[[signalviewer]]` in the page where it should go (`[[signalviewer: its title]]` for one plot) and it goes there; else the app asks - the page's end, its start, or under one of its headings. Sent again, it stays where it is - also after you moved it in Confluence's editor (cut and paste the macro, or drag it). Copied to another page, a plot sent with the HTML macro still shows its file from the page it was sent to. Confluence Cloud has no macro that draws it in the page: there the page gets a link that opens it live. **Try it with no Confluence:** `python tools/try_confluence.py` runs a stand-in of Confluence on this computer (its address, token and page are printed) - send to it and open the page in the browser
- **Copy for Confluence** (a plot's ⋯ menu, a tab's right-click menu, Ctrl+K): the plot or tab saved with every sample - attached to the Confluence page, the copied lines pasted into its HTML macro show it live (zoom to every sample, cursor, lines on and off, statistics, notes; maps and 3D views too); pasted straight into a page, Word or an e-mail: a picture, the table and the notes
  - **Confluence Data Center** keeps the HTML macro off unless an administrator turns it on. Instead, the administrator installs the **Signal Viewer macro** once: *Settings → Copy for Confluence → Save the macro for the administrator…* saves its template; in Confluence: *General configuration → User Macros → Create a User Macro*, name `signalviewer`, *No macro body*, the file's text as the *Template*. Then choose *Signal Viewer macro* in the same setting: the copy becomes `{signalviewer:file=plot.html|height=…}`, pasted with *Insert → Markup* (or *Insert → Other macros → Signal Viewer* and the file's name)
- In the HTML page, the **time plots of a tab zoom together** and share the cursor (the 🔗 button at the top makes each zoom on its own)
- PDF
- Word
- Per-plot captions, report language and theme

### A Sweeps table from recordings

- The **Runs matrix** (Investigate › *Runs matrix*; Sweeps › Data › *From the open recordings…*; a folder: Sweeps ▸ *File ▾* ▸ *From a folder of recordings…*): a row per open run with
  its **measures** - a signal by name and max / min / mean / RMS / std / range / first / final / the value at a time /
  time of max or min / overshoot / settling time, optionally only where a condition holds - the values shown at
  once for every open run (define them on one run, see them right), **parameters from the file names**
  (`kp_{kp}_wind_{wind}`), the conditions' counts or durations. *Open in Sweeps* makes it a Sweeps table (the
  recording of each row kept: *Open its n recordings in Recordings* from a set).
- **Summarize a folder → Sweeps…**: the same measures for every recording in a folder, read one at a time in the
  background without opening them (progress, Cancel, memory of one file); `cli.py summarize` does the same from a
  script (*Save measures…* writes the file it reads).
- **A run's recording by its number**: a Sweeps table without a column of file names - in a set's details, *Where
  are the runs' recordings?* takes a folder and a name made from the row (`flight_{run_id}.bin`; `{column}` is that
  column, `*` anything; empty: the name ends with the run's number). The set's runs then open in Recordings; the
  folder is looked in only when a set is shown, and a missing file is named. Saved with the study.

### Export a part of a recording

- **Export recording…** (the top bar's ⤓ beside Save; Ctrl+K): the signals in the plots on screen or every signal
  of the file; all the time, what the plots show, between the cursors, or **only where a condition holds** (with
  seconds before and after; a `Segment` column numbers the stretches); as recorded (the fastest signal's samples)
  or **one time base at a chosen rate** - values linear, states held, an average first when the rate goes down
  (anti-alias, a Gaussian that cannot overshoot - no value outside what the recording held; can be turned off); time from 0 if wanted. CSV, Parquet, MATLAB .mat or HDF5 (by the name's
  extension), units in the header / attributes, and `<file>.export.json` beside it saying what was taken. Every
  file opens again in the app. One file, or one per open file (the same signals by name). The plot's *Export
  data (CSV)* and `cli.py export` write through the same code.

### Batch reports

- `python cli.py report --auto files… --out report.html` (1.50) – the automatic report without the app: one report of
  the files together (or one per file into a folder), `--runs` the several-runs report, `--doc FILE.md` a report you
  wrote (the ready-made parts, `[[plot A, B]]`, `{{ values }}`); `python cli.py why table.csv --result COLUMN` – what
  sets the rows where a result is different apart.
- `python cli.py report --template T --out DIR files…` – one report per file (HTML, PDF or Word, English or Hebrew) with the same template matching and drawing as the app (the matching lives in one place, `backend/svcore/templates.py`); files that cannot be read or have none of the template's signals are skipped and named; `--template` takes a name, an id or a template `.json`

### Sessions

- Save / open, autosave and restore
- Locate missing files when a session is opened

### Templates

- For any file type: the file panel shows the templates that fit the open files, *All templates…* and *Save as template…* (once something is plotted the list is folded to one line - click it to unfold); the **▾** beside the tabs opens a template or collection; a tab's right-click menu saves one and the library's *New ▾* starts a collection (all in the command palette too). The layout and its signals are stored by name; opening a template applies one to the open files in a new tab — to one file, or to every file that has the signals
- Missing signals are listed
- **On which recordings? How?** (MR8): with two or more recordings open, every automation asks the same question - a template chip, *Quick look*, *Position on the map*, *Actuator effort and saturation*, *Frequency content*, the commanded / measured pairs: *On which recordings?* this one / the ones ticked (A, B, C…) / all that fit; *How?* a tab for each (*Attitude · A*, *Attitude · B* - a signal has the same colour in every tab) or together in one tab (each recording in its colour, a line style for each signal, setpoints dashed). Started from a recording's menu, it is preselected; the last answer is offered again for the app's session. One recording open: nothing is asked. The library's per-slot choice (one file per source file) stays as it is
- A chip in the file panel opens its template in one click when it is clear which file goes where (right-click: the library)
- The built-in templates, *Any data* first (CC15): *Quick look*, *Command and response* (each commanded / measured pair),
  *Actuator effort and saturation* (u, effort, motors, servos, valves, throttle, PWM - one plot each), *Frequency
  content* (every signal as a spectrum), *Compare open files*, *Many runs as an envelope* (the signals three or more
  files share, min…max / band / median) and *Position on the map* - each made from the file itself; then the flight
  logs' templates, grouped as *Flight logs · ArduPilot / MAVLink telemetry / PX4 / autopilot log vs telemetry*
- A template is a set of tabs (one tab, or many); a collection includes other templates by reference (opening it opens all their tabs, and it follows their changes; loops are refused). Signals are stored by name with the file they come from: the files a template uses are found from its tabs when it is saved (one per source file, named after it; shown as a read-only list). When a template is opened, an open file with the same name is used; if it is not open, the open file with most of its signals is suggested (*12 of 14 signals*) - or choose another, *all files that fit* (overlaid), or *Open run_a.csv* when the original still exists. Choose which tabs to open (All / None; a template's default tabs - *Opened by default* in the editor - are checked; a chip of a template with several tabs asks, unless *Settings ▸ Opening a template* says *Default tabs*); right after a file loads only the default tabs open (the built-in full reviews: Attitude and Flight) and the others wait in *+N more from <template> ▾* beside the tab bar's +; plots the files cannot fill are left out and named. Library (Recordings bar → Templates): grouped list (my templates, any file, ArduPilot, MAVLink, PX4, comparisons) with how well the open files fit, search, details; New from the current tab, from all open tabs, or as a collection; edit name, description, group, tabs (a new template starts with the current tab under a relevant name; *+ Add a tab…* lists the open tabs, those already in the template marked *added*, plus *all remaining tabs*; rename, reorder, remove) and included templates; built-in templates are copied to *my templates* to change them; delete your own templates (the trash icon in the list, right-click, the details or the editor; built-in ones cannot be deleted); export / import (.json) and open the folder: map / 3D objects are kept in templates by signal names like the plots' signals; built-in Flight on the map & 3D templates for ArduPilot, MAVLink and PX4 (PX4's attitude from its quaternion), and Position on the map & 3D for any file with latitude / longitude (found by their names; suggested only then); every template is its own JSON file, by default in `~/.signalviewer/templates` – Change folder… keeps them in any folder you choose (a shared drive, say; the current templates are copied there, and the app looks for templates there from then on), *Default folder* goes back (the old `templates.json` is converted). For any file: *Quick look* (each signal in its own plot, 4 per tab) and *Compare open files* (every signal two or more files share, overlaid)
- A chip in the file panel opens its template in one click when it is clear which file goes where (right-click: the library)

## Command line and automation { #cli }

### Command line

- `info`, `export` (.csv / .mat), `report` (one per file from a template), `check` (limits as pass / fail: whole run, time window or a state's stretches; the limits saved in a template; exit code 0 / 1 / 2; JUnit XML), `compare` (each run against a golden run, tolerances per signal, a share of samples allowed outside, alignment by cross-correlation, JUnit XML), `sweep` (a sweep's results table: how many parameter sets hold in every scenario, the best of them; a study saved by the app; exit code 0 / 1 / 2), `validate` (the numerical validation), `readers`, `templates`
- Explore (1.52): `info` with unit, rate, kind (number / state / text / bytes), min / max and `--match`; `overview` (phases, gaps, stuck / saturated signals, spikes); `stats` on every sample (min / max and when, time-weighted mean / RMS / std; a time range, `--where`); `when` (each stretch where a condition holds; exit 3 when never); `plot` (a picture: over time, spectrum, x-y, panels - min / max per pixel); `open` (into the running app); `describe` (every command as data), `--version`, JSON errors with `--json`

### AI agents

- Nine skills for Claude Code, Codex, Cursor and other agents (`signalviewer-cli skills install`; a Claude Code plugin marketplace), and an MCP server (`signalviewer-cli mcp`) whose tools are the command line's commands - `plot` and `map` answer the picture - [AI agents](agents.md)
- Easy to find and try (1.54): `signalviewer-cli examples` lists the examples and writes one (so `uvx --from signalviewer signalviewer-cli report --auto …` makes a report with nothing installed); a [live report](https://davidalpert11.github.io/SignalViewer/live/flight_report.html) on the site; [`llms.txt`](llms.txt) and the results file's [JSON Schema](results.schema.json); an MCP Registry entry (`server.json`)

## Everything else { #general }

- **Always answering (1.40):** the heavy analyses (a byte stream's messages, a channel's anomalies, decoding) run in worker processes, so zoom, the cursor, the report and the file list never wait behind them; a request for a view that moved on is given up and an analysis whose asker left is not started (no queue of stale requests)

### General

- Progress + cancel for long operations
- Undo/Redo
- Command palette (Ctrl+K): every command under its group, the shortcut on the right; it finds what you want to do in English or Hebrew ("difference", "remove line"), commands before signals, one not ready yet greyed with what it needs (DS1); every menu row is a command there (DS2); *Confluence…* opens its four ways as a second list (1.40)
- Settings: a field finds a setting by any word of its name or hint, the sections a row to jump to (1.40)
- Only the app's own language is loaded at the start; the other arrives when the language is switched (1.40)
- Hebrew/English with RTL
- Light/dark
- WCAG AA contrast
- Text size 100–125 %
- Live mode with follow last N seconds
- Heavy computations (FFT, statistics, spectrogram, a new signal) a few at a time, so many at once on a big file never exhaust memory; plots and the cursor answer meanwhile (1.30.0; `SV_HEAVY_JOBS`)
- The examples' recordings are written the first time an example is opened (the packages do not carry them; 1.30.0)

### Updates (1.58)

- **The app finds a newer version by itself** ([how it works](install.md#updates)): in a folder you choose (a lab's
  network share, where the release's file is only copied) and, if you allow it, online on GitHub - asked once at the
  first start, changed in *Settings ▸ Updates* (your version, the kind of installation, when it last checked, *Check
  now*; also *Help → Updates → Check for updates…* and Ctrl+K). The check runs in the background at most once a day and never
  slows the app; a folder that does not answer is said only in Settings.
- **A small notice** offers it: *Update now*, *Later*, *Skip this version*; unsaved work is asked about first. The file
  is copied to this computer and checked (complete; a download matches its sha256) before anything runs.
- **It installs itself** on every kind of install - the Windows installer (for all users after Windows asks for an
  administrator's approval), the Windows portable package (`.zip` or `.7z`), Linux and macOS - and restarts. If it
  fails, the old version is put back and started, with what happened, *Try again* and *Open folder*; a portable folder
  in use by someone else is updated at its next free start. pip shows the command; a source checkout never checks.
- **The version is always on screen** beside the app's name in the top row and in the window's title.

![A newer version offered in the notice (Update now, Later, Skip this version) beside Settings ▸ Updates](images/73_updates.png)

### Error details

- Help → Copy error details: the version, the system and the end of the app's own log, to paste into a bug report
- Help → Report a problem…: the same details copied, and the bug report form opened in your browser
- Help → Updates → Newer versions (Releases page)…: the Releases page in your browser and the version you have (the app's own check is *Help → Updates → Check for updates…*, below)
- Errors in the server, background jobs, threads and the interface are written to `~/.signalviewer/logs/signalviewer.log` (1 MB × 4; `SV_LOG_DIR` moves it)
- An unexpected server error shows a readable message
- Nothing is sent anywhere

## Keyboard { #keyboard }

| Key | Action |
|---|---|
| Ctrl+K | Command palette (commands and signals) |
| Ctrl+O | Open files |
| Ctrl+P | Quick open: recent files, recent and favourite folders |
| Ctrl+S / Ctrl+Shift+O | Save / open session |
| Ctrl+Z / Ctrl+Y | Undo / Redo |
| Ctrl+PageUp / Ctrl+PageDown | Previous / next tab |
| Space / R | Fit the view (reset zoom, to the axis limits if set; the map and 3D: everything in view). Settings can give Space back to the cursor |
| C | Cursor on/off |
| Y / T | Fit the values axis only / the time axis only |
| + / − | Zoom the time axis around the cursor or the middle |
| Ctrl+← / → | Move the time window |
| PgDn / PgUp | Next / previous plot |
| L | Link the time axes |
| Ctrl+B / I | The Data panel / the Inspector |
| D | Two cursors |
| ← → (Shift = ×10) | Move the cursor from one recorded sample to the next (no interpolation; only the mouse interpolates) |
| 1–9 | Select plot |
| N | Note at the cursor |
| F5 / Ctrl+R | Refresh all files |
| Backspace | Previous zoom |
| P | Play / pause (the timeline) |
| Home / End | The timeline: start / end of the recording |
| Ctrl + / Ctrl − / Ctrl 0 | Text size |
| ? | Keyboard shortcuts |
| Delete | Remove the selected signal from its plot |
