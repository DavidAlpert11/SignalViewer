---
description: "The Signal Viewer user guide: open recordings, plot and read signals, compare runs, check limits, map and 3D, sweeps and reports - step by step."
---

# Signal Viewer – user guide

Signal Viewer is a workbench for analysing and validating any time-series data – flight, vehicle and
bench tests, simulation output, ROS 2 and CAN recordings – as plots you can zoom, measure, check and
compare. Everything runs on your computer; nothing is sent anywhere.

## 1. Start

- **Windows:** install `SignalViewer-Setup-X.Y.Z.exe` (for you only, no administrator rights), or
  extract the portable `.7z` (Windows 10 needs [7-Zip](https://www.7-zip.org) for it) and double-click *Signal Viewer.bat*.
- **Linux / macOS:** extract the `-portable.7z` and run `SignalViewer/SignalViewer`.
- The first screen offers **examples** (a pump on a test bench, a flight log, a model against its flight, a fault to
  find, a report, a tuning and its working assumptions in Sweeps…); *Help → Examples* has every example, by area ([the examples](examples/index.md)).
  One click opens one ready to look at – the quickest way to learn the app.
- Beside them, **What can it do?** – every ability by task: what it does, where it lives in the app and *Show me*
  (its example). The same from the first row of *Help*, and Ctrl+K finds each ability by its words.
- Under them: one line into **Sweeps** (many runs – *Run my program*, *I have results*, and *Continue*
  when a study was left there), and [**Name your signals**](naming.md) – how to name what you log so the app finds
  pairs, objects, modes and navigation errors by itself (also in *Help*).

## 2. Open your files

- **Open files** on the welcome screen, **+** in the file list or *File ▾* in the top bar (Ctrl+O), or drop files on the window. CSV and text tables, MATLAB `.mat`,
  ArduPilot `.bin`, PX4 `.ulg`, MAVLink `.tlog`, ROS 2 `.mcap`, HDF5 and Parquet are read directly.
- From Windows Explorer: right-click a file → **Open with → Signal Viewer**. If the app is already
  open, the file opens in it.
- **Ctrl+P** (recent and favourites) lists the files and folders you used lately.
- Beside each file: the time the version on screen was saved. When another program saves the file
  again, the time turns amber - click it (or press **F5**, which refreshes every open file) to read it.
- A CSV with an unusual layout: tick *Show import options before opening* in the open dialog to choose the delimiter,
  the time column and the header row, with a live preview.
- **A time column that names its unit** (`time [ms]`, `t_us`, `Time (min)`) opens in seconds - a note says so;
  *Time axis…* takes it back. A time that is a clock's says the date it starts at.
- **The time axis of an open file** (right-click the file → *Time axis…*): another column as its time
  (CSV, MAT, Parquet), its unit (*ms → s*, *s → min*… or any scale), and its offset. The dialog says
  first what changes: a column that goes up and down, repeated or missing values, new signals computed
  against time (derivative, integral, filters), plots that show the column. One Undo puts it all back.
- **A time that starts again, or rises only in places** (a logger that was reset, a column that jumps): the app finds the
  stretches that rise steadily. A notice at the opening, or *Time axis…*, asks what to do with them: *Compare the parts*
  (each from its own start, on one plot), *Only one part*, or *All, one after the other*. To mark a stretch yourself,
  drag across the small picture or write its first and last sample. The file itself is never changed.

**Found in this file.** Below the file list, the app says what it can do by itself with the newest file, found from
its signal names - one or two finds as chips; more than two as one line (*Found in <file>: 5 ▸*) that a click
unfolds - *3 command / response pairs*, *2 objects found* (Add all / Choose… / Why?), *Truth vs
navigation: errors*, *Modes*, *Sensors in copies*, *Actuators*, *Byte columns → Messages*, *Envelope of N runs*. Each
chip is one click and goes once used; *Why?* names the matched signals; × hides the line for that file (remembered).
The file's right-click menu (*Found in this file ▸*) and Ctrl+K list the same. Which names unlock what: **Help → Name
your signals** ([naming.md](naming.md)).

Each recording gets a **colour and a short tag** (A, B, C…), always in the same order: the first one opened is
always the same colour. Signals of the same name from several recordings are told apart by them (how lines are
coloured: *Colours* in section 4).

**Who is A:** drag a recording's row in the file list by its grip onto another row, or *Move up* / *Move down* in
its menu - the order changes and the tags and colours follow it (a tag or colour you set by hand stays; one Undo).
**The eye** on a recording's row hides it everywhere: its lines are not drawn in any plot or strip, nor in reports
and saved pictures (a report's plot says under it which recording was hidden), its chips are dimmed and the row says
*hidden* (only on screen, not saved; also Ctrl+K).

### One flight in several files { #one-flight-in-several-files }

A simulation often writes one file per part - the 6-DOF, the sensors, the navigation, the control. Joined, those
files are **one recording**: one colour and one tag, and the reports, the checks and *What changed?* read them as one
flight. Nothing is copied; each file keeps its own rate.

![Two simulations of five files each, joined: two recordings, each one tag and one colour, its files listed under it; one plot draws the truth, the baro, the navigation and the guidance's command - four files of one recording](images/71_join_files.png)

- **Asked by itself:** files that look like they go together (one folder, overlapping in time, a common name stem)
  are asked about when they open: *N files look like they go together … One recording written in parts, or runs of
  one system?* - **One recording, in parts…** opens the Join dialog with them ticked (untick any that is not part of
  it); **Runs of one system** joins nothing, is remembered with the session and offers *Compare: where they parted*
  ([Two runs: why do they differ?](two-runs.md)). The likelier answer comes first.
- **By hand:** select two files or more in the file list (Ctrl+click their rows), right-click → **These are one
  recording (join)**. The same is in Ctrl+K, and in a file's menu (*Join into one recording…*).
- **One recording?** - when the offer was closed, a small *One recording?* chip stays on those files' rows. A click joins them.
- A joined recording lists its files under it, folded (*Its files (n)*); they stay open and unchanged. Its menu has
  **Split into its files** and *Add a file to the recording…*; a file's menu, *Remove this file from the recording*.
  Undo takes a join back, and a session keeps it.
- After a join or a split the recordings are tagged again in their order - three recordings read A, B, C in the
  first three colours, wherever their files were in the list (a tag or colour you set by hand stays). The lines
  already in the plots, in every tab, take their recording's new colour at once (a line coloured by hand keeps its
  colour); one Undo brings back the files, the tags and the colours together.
- Where it matters the app says so: *What changed?* tells you when two open files look like one flight but are not
  joined, and offers **Join** in one click - a flight in pieces gives only part of the answer.
- Try it: *Help → Examples → one simulation in five files* ([the example](examples/gnc-split.md)).

## 3. The screen

- **Top:** one row - the work areas as one switch (*Recordings* - your files and plots, *Sweeps* - many
  runs of your program and which combination is best), Ctrl+K, then the area's own: **File ▾** (open files, a session, recent files; save the
  session, *Replace the input files…*, export a recording, the live links, and with files open **Refresh all files** (F5), **Live**: follow the files as they grow, and
  **Clear** ▸), undo / redo. *Refresh* and *Live* stand in the row itself while a file on the disk is newer than what is shown, and
  while Live runs -
  and ⚙ Settings and Help. The language and the theme are chosen in Settings (and Ctrl+K); its field at the top finds any setting by a word.
- **Left:** the panels – *Data* (the open files and their signals), *Create signals*, *Compare runs*,
  *Investigate*, *Messages* and *Checks* (the verdict, structure and parameters of any file - section 10). The
  **Report** is beside the areas at the top (*Recordings · Sweeps · Report*): one document for all of them.
- **Middle:** the plots of the current tab. The plot tabs are in the bar above the plots: **+** makes one, **▾** opens a
  template or collection - and a template's other tabs: a template may open only its default ones
  (the ArduPilot full review: Flight - the map beside altitude, roll and vibration - and Attitude) and keep the rest there, their number on the ▾.
  The layout button (1 × 1) splits a tab into rows and columns. When a tab's plots share the time,
  its flight-mode lane (or any state signal) is a thin coloured band inside the top plot, lined up with its
  time axis (*Settings → Look → Mode band* puts it above the plots instead). The timeline shows the same
  modes as colour along its track.
- **Bottom:** the timeline – play, the time shown, the cursor. Time is written in seconds as
  recorded, like the axes; *Settings* (the gear, Ctrl+,) can show a clock from the start instead,
  and holds the language, the theme and the text size.
- **Right:** the Inspector – values at the cursor, statistics, the selected signal's settings; its switch is at the
  end of the plots' bar.

## 4. Plot

- Click a signal in the list to add it to the **active plot** (the one with the coloured frame), or
  drag it onto any plot. Drop on a plot's right or bottom edge to make a new plot there.
- The button next to the plot's title (**Time ▾**) changes the plot's type: Time, X-Y, 3D (XYZ - any
  three signals on plain axes), Map, FFT, **Histogram** (how each signal's values are spread - every sample between the
  cursors, else all; mean ± std in the legend), **Contours (X-Y-Z)** (the third signal as colour bands over the first
  two - an engine map; *Help → Examples → an engine on a dyno*), Spectrogram, Envelope (many runs of one quantity), **Attitude** (every object's attitude at one centre),
  **Step response** (a control loop's response to its setpoint, from pairs of signals - setpoint, then measured), Video.
  Right-click signals in the list for *Histogram of these* or, with three selected, *Contours*. The **Map**
  is the earth with its terrain; its bar has the camera *Free · From above · From the side · On the object* (the object chosen beside it),
  + / − / fit, and *Tools*: relation, a third object, data, events, measure, a clock of its own - each also by its name in Ctrl+K. The mouse's position is shown in a corner: latitude, longitude, the ground
  height there and the distance / bearing from the reference. Where the computer cannot draw 3D (remote desktops, some virtual machines) the Map is drawn flat
  and says so in one quiet line.
- **Right-click a legend chip** for its options: second value axis, show as states, move, remove… The same menu is
  the chip's **▾** - faint on the active plot's chips, whole when you point at a chip or select it (Tab reaches it,
  Enter opens it).
  A chip with **ƒ** is a changed signal - hover it for the steps; its right-click edits the change (section 8).
- **Colours:** with lines of **one recording** in a plot, a line is coloured **by the signal's name** - the first time
  a name is plotted it takes the next colour, and from then on it has that colour in every plot and tab, whichever
  recording it comes from: run A's `Roll` and run B's `Roll` in two plots look the same. When a signal is
  there from **two or more recordings** (runs compared), each line has **its recording's colour** and each signal **a line style** (solid, dotted,
  dash-dot, long dash…, in the order the names came; dashed stays the setpoint's). The legend's swatch shows the
  style. Different signals of several files (the
  loggers of one run) are not a comparison: each keeps its own colour, solid - the plot's ⋯ menu ▸ View ▸ **Colour by recording** gives them their files'
  colours. When a plot changes rule its lines recolour at
  once and a notice says *Coloured by recording*, with Undo. A colour you set by hand always stays; *Automatic*
  beside the colour in the Inspector gives it back to the rule. Old sessions open with their colours.
- **Many recordings in one plot:** the plot's ⋯ menu ▸ **Highlight one recording** draws one in its colour and wider,
  the rest thin and grey (only on screen; *None* brings the colours back). With three or more there is also
  *Envelope of the recordings* - their band instead of a line each. Past ten recordings the colours repeat, drawn
  wider or thinner.

  ![Two recordings in one plot: each in its colour, a line style per signal (top); below, Highlight one recording on B - B in its colour, A thin and grey](images/72_highlight_recording.png)

- **Show B instead of A:** right-click a tab's name ▸ *Show ▸ B instead of A* (or the plot's ⋯ menu for one
  plot) swaps every line of recording A for the same signal of B, coloured by the usual rule; signals B does
  not have stay A's and the notice counts them. One Undo.
  A lane inside a plot always shows the recording of that plot's lines; the tab's band shows the tab's own lanes,
  and a lane's name carries its recording's tag when the lines beside it come from more than one recording.
- **The same signal from another recording:** right-click a line's chip ▸ **Add the same signal from ▸** a recording
  adds that recording's line beside it in this plot (Ctrl+click several chips first: all of them); the plot then
  colours by recording by itself. One Undo.
- **Many signals in one plot?** The legend moves into a column beside the plot by itself (a row per
  signal, the values aligned, a filter); the plot's menu ▸ *Legend* puts it above, beside or hides it.
  Point at a name to bring its line to the front. Each line shows its value at the cursor (and the change
  Δ between the two cursors) in a monospaced number with its unit.
- **Statistics of what is on screen:** the plot's ⋯ menu ▸ *Legend* ▸ *Statistics of the shown window*
  shows beside each line its lowest, mean and highest value over the time on screen, recomputed as you pan
  and zoom - fast on signals of tens of millions of samples. The mean is weighted by time, as the Inspector's
  and the Runs matrix's: where the rate changes, each sample counts for the time it stands for.
- **Your own groups:** select signals, right-click ▸ *Group these* ▸ *New group…* and give it a name;
  `/` in the name puts a group inside another (`Nav/IMU`). *My groups* is at the top of the list.
- **Right-click in the plot** for: cursor here, note here, previous zoom, show everything, export
  the data, save or copy the image, axis limits.
- **Conditions** (rail → *Investigate*): the moments where something holds - `Speed > 30`,
  `abs(Vz) > 5 and Mode == "AUTO"` - in every open file that has those signals. Put both cursors
  around something odd and right-click between them -> **Where else does it look like this?**: every place shaped like
  it, in every open file, which *Keep as a check* turns into a condition and a check in `checks.json`. Click a condition's name (or press `]` / `[`) to step
  through its stretches; the one in focus is shaded, the others are thin strips along the top.
- **The stretches of a condition** (click its name): a table of them under the list (sort, click to go
  there), **Together in a new tab** - all of them on top of each other from their start, end or peak -
  and **What differs inside**: the signals that are most different inside the stretches than outside.
- **Why did this signal jump here?** Right-click a line at its jump -> *Why did Roll jump here?* (with two cursors on:
  about the stretch between them). The answer is about that line and no other: its jump - how much, when, and within what;
  a drift before it, or a level it came back to - or *There is no jump here*, or only a slow climb that begins there. The answer starts with one sentence and at most three signals worth a look, each with its reason; the rest is folded with its counts. Then the signals that **moved before it**,
  **with it** and **after it**, each with its time. A signal recorded slowly, noise, a slow rise or a gap hide when a change
  began; when the two times overlap, or no more than two samples of the slower signal lie between them it stands under *Which came first cannot be told*, with the reason. What changes
  all the time, and what is made from the signal itself, is said apart.
  Its other changes beside the jump (the way back after a rise) are said under it, each with how much and when.
  Under each one: before how many of the signal's jumps in this recording it moved, and how often it moved with no jump
  after. *More often than chance* is said from three jumps on, and only when it is so (never where most of the other signals
  moved before those jumps too, unless the jump came last of all each time); of one jump the app says that it may be chance.
  A log that is written only when it changes (a flight mode, an error code) can be asked about like any other signal; an entry
  written in the very sample of the jump stands *with* it. Press another jump to ask about it. The two cursors stand on the stretch: move them and press *Ask about ...
  instead*. For a signal you made, *What it is made of* says how much of the jump comes from each of its signals: each one is put back to what it was
  and the rest is worked out again.
  *Before* is not *because*: something that was not recorded may have moved both. Only jumps are looked at here (a level, a
  state, a spike): a signal that began to shake or to climb slowly is found by *What changed?*, below.
- **What changed first?** Right-click the plot with two cursors (or its ⋯) -> *What changed?*: every signal of the
  event's recording in the order it left its usual range around the span - candidates, not causes - and the lag
  between any two of them. It looks at **one recording at a time**: *Which recording* lists the open ones, the one the
  event is in marked *(the event is here)*; the scope (every signal of this recording, the tab's signals of it, or
  those and the signals made from it) stays inside it. Other open files add no rows and do not change the order. The
  header says what was looked at (*240 signals of A*).
  **Compare with ▾** (none by default) runs the same analysis on another recording against its own usual level, as a
  column beside each signal (↑ 18× · +0.2 s, or *no change*): a change that a run without the problem has too does
  not explain it alone. Choose how the two are lined up in time: *from the start*, *as aligned* (when the files were
  aligned) or *from a state's start* (the start of AUTO, say). When two open files look like one flight but are not
  joined, the panel says so and offers *Join* ([One flight in several files](#one-flight-in-several-files)).
  On a long log, filter the list or take rows and groups out with ×.
  Asked again for another span, the one shown goes to *Asked before*: a click shows it again, ✕ removes it.
  Try it all on the example *a fault in one of three flights*: [the example](examples/investigate.md), [the tutorial](investigate-tutorial.md).
- **Where did two runs part?** With two runs of one system open and no cursors, the same *What changed?* (at the top
  of the Investigate panel) answers which signals came apart first, in what order, and what happened on the way;
  every question is kept as a case in the session. [Two runs: why do they differ?](two-runs.md)
- **More on the span between the cursors:** the same menu has *Spectrum* and *Histogram of the plot's lines* (a new
  plot over the span), *X-Y of the two picked lines* (Ctrl+click two chips, or a plot of two lines), *Step-response
  numbers* (the line's overshoot, rise and settling times over the span, unfolded in the Inspector), *Zoom to the span*
  and, with two or more recordings open, *Compare the recordings here*. A signal's right-click menu in the list also has
  *Spectrum of this signal*.
- **Runs matrix** (button under the conditions with two files open; Ctrl+K with one): every open run against every condition, with
  what tells the runs apart (a payload, a gain, the number in the file name). The odd run is marked; a
  click opens it at the stretch. *Open a folder of runs…* brings in a whole folder of runs (a Monte-Carlo set, say).
- **The run at a glance**: the strip above the plots - *Findings* (what the app found in the data by itself: a
  frozen or saturated signal, a gap, a glitch; a click on a mark zooms to it, and two cursors you placed stay where
  they are) and rows of state signals or conditions (**+** adds them; click a row's name to replace,
  move or remove it). Click a stretch to pick it, Ctrl or Shift+click to add one (same row: *or*, another
  row: *and*); **Save as a condition** keeps the selection. Double-click zooms; × hides the strip.
- **Several state rows at once** - in this strip and in the tab's states strip (*+ state*): tick several in the
  picker and *Add as rows*, drag a selection from the signal list onto the strip, or Ctrl+K (*Add state rows to the
  run at a glance…*, *Add states to the tab's strip…*). A row for each, one Undo. A state is a signal with text values
  or a few whole numbers (a phase, a mode); those are offered first. A signal that cannot be a row is named in a
  message with the reason - plot it instead, or make it a state (its menu, *Read between samples as ▸ A state*).
- **Findings and the report**: give a note a status in the Inspector (open, explained, fault,
  rejected hypothesis) - it keeps the view it was found in. The Investigate panel keeps the steps you
  took; tick the ones for the report. `[[investigation]]` in the report (there by default) puts the
  findings (with their plots), the rejected hypotheses, the steps, the conditions and how to
  reproduce it before the plots. Save a template while investigating: it keeps the conditions for
  the next flight.
- **One into each plot, and the error per axis**: select the true X, Y, Z and choose *Each in a new
  plot* (▾ beside *Plot them*); then select the flight computer's X, Y, Z and choose *One into each
  plot* - X goes with X by name. ⋯ on any of those plots → *Error in every plot with two lines*: the
  errors in a new tab, with RMS, the largest error and when.
- **State lanes** (flight mode, gear…): right-click the lane, its chip or the signal in the list to show
  it on this plot only, on every plot of the tab, or on every time plot of every tab - or remove it.
  *Always as a state* makes a signal a lane wherever it is added, in every file.
- **Map and 3D objects:** *Add object* on a Map or 3D plot lists the **objects found in the
  recording** - every prefix with a latitude and a longitude under it (`phys.lat`, `nav.att.roll`,
  `ins2_lat`), classified as *truth*, *navigation* or *receiver* by the words in the prefix.
  **Add all** adds them in one step (one Undo); untick a row and **Add selected** for some. **Why?**
  says which signals were taken and by which rule, what is missing and what almost matched (`yaw_cmd`,
  a misspelt `lattitude`). Each object takes its signals from its own prefix only - a GPS's position is
  never mixed with the navigation's attitude.
  The *Position on the map* template adds every object of the file the same way, and when a file
  with objects opens, a line in the file panel offers them (*Add all*, *Choose…*, *Why?*, × to hide it).
  Truth is drawn as a line, a navigation solution dashed, a receiver as points (*Track* changes it).
- **Lines:** a new line is 2 wide. *Settings → New lines* sets the width and style (solid, dashed, dotted, dash-dot,
  long dash) of every line added from now on - the widths saved in sessions and templates stay, and the lines already drawn keep theirs until *Restyle all lines* (the plots' ⋯, or Ctrl+K). A line's
  own style is in the Inspector; *Auto* dashes a setpoint beside its measured value by itself.
  To style many lines at once, right-click a group in the signal list → *Style the lines…*: one colour
  (or the palette, a colour each), a width and a style for its lines in this plot, this tab or every
  tab; a field left on *Keep* stays as each line has it. Lines picked in the legend with Ctrl+click get
  the same from the Inspector (*Style these lines…*). One Undo takes it back.
- **Moving plots:** drag a plot by the ⠿ beside its title onto another plot, or *Move to…* in the plot's
  menu, or Ctrl+Shift+arrows on the active plot: the two plots change places (Undo puts them back); the
  sizes of the cells stay. *Move to…* also lists the other tabs and *New tab* - the plot goes there as it
  is (its lines, axes, cursors, a map's objects); dropping it on a tab's name does the same (Ctrl: a
  copy). *Add its lines to…* joins a plot's lines to another plot of the same kind (Shift+drop on that
  plot); the source plot is then removed.
- **A line to a plot of its own:** a chip's right-click ▸ *Move to* / *Copy to* ▸ *New plot (beside this one)*
  makes a plot next to this one (below it when the row is full) with that line - one Undo.
- **A plot over a whole row or column:** the plot's ⋯ menu ▸ *Size in the grid* ▸ *Take the whole row* / *Take
  the whole column* / *Back to one cell* (when the cells it would cover have no signals; one Undo). *Remove this
  plot* lets a neighbour take the freed cell: a 2×2 minus one plot keeps three, one of them across the row. Spans
  are kept in sessions and templates and drawn so in reports.
- **Several plots at once:** Ctrl+click plot headers (Shift+click: a range) to select them; the plot's ⋯ menu
  then acts on all of them and says so - *Remove these 3 plots*, *Clear the signals of 3 plots*, *Show all*,
  *Move these plots to a new tab*, *Style the lines…* - each one Undo. Esc or a click on an empty place clears
  the selection.
- **One plot at a time:** **M** (or the layout button ▸ *One plot at a time*) fills the tab with the
  active plot - for a small screen, or to show one plot to a room. 1 - 9 show the others; M or Esc brings
  all of them back. The layout itself is not changed.
  A double-click on an empty part of a plot's header does the same for that plot (and back).
- **Show all for one plot:** right-click a plot ▸ *Show all - this plot*; with a linked time axis it says it
  resets every linked plot. R and the Reset button still reset the whole tab.
- **A line that looks flat:** adding a small signal to a plot of large ones (a current of 12 A beside
  3000 rpm) brings a message with *To the right axis* and *To its own plot*. Nothing moves until you
  choose; it is said once per plot and signal.
- **Hiding an object:** the eye before an object's name in the chips above the map hides it (Alt+click: only
  this one; again: all). It is not drawn and *Fit* ignores it; its chip stays, struck through, for one click
  back. In the offline pages a click on the legend does the same.
- **Export the run** (a map's or a 3D view's ⋯ menu ▸ *Save / export*) has three ways out, all from the same samples:
  - *Tacview (.acmi)…* - a Tacview ACMI 2.2 file: each object's position (altitude above sea level, by
    its altitude reference) and attitude as the 3D view draws it, 10 samples a second (fewer for a very
    long recording - the message says so). Each object gets a model Tacview has a 3D shape for (C172,
    MQ-9, DJI300, AIM-9M, Zodiac, Pickup by its kind) and its own name as the call sign, so Tacview no
    longer draws it as its plain triangle. An object with no attitude of its own is written without one.
  - *Tacview CSV files (a folder)…* - one CSV per object, named as Tacview's CSV import wants
    (`C172 (POS) [Blue].csv`). In Tacview: File → Open the first, File → Merge the others (Tacview
    Standard).
  - *Google Earth (.kml)…* - a track per object; with real dates in the log Google Earth plays it with
    its time slider.

  Times that are Unix clock seconds become the file's reference time; otherwise the flight starts at
  2000-01-01 00:00 UTC in Tacview. An object with no position in the file (latitude and longitude 0, 0
  in every sample - ArduPilot's EAHR without an external AHRS) is left out, and the message names it.
  The shown places go too: the ACMI file has the points as stationary waypoints, the KML every shape.
- **Places** (the map plot's ⋯ menu → *Places…*, or Ctrl+K *Go to a place…*): named points, lines and areas on every
  Map - the airfield, the range, the ground station. Right-click on the Map → *Add a place here…*; *Add a
  place…* takes a typed position (`32.687, 35.39` or `32°41'13"N 35°23'24"E`); *Mark this spot* on an
  object's chip puts one where it is at the cursor; *Import…* reads `.kml`, `.kmz`, `.geojson` and `.csv`
  (`name, lat, lon[, alt]`). The panel has two lists: *Places of this session* (saved with it and its
  template) and *My places* (yours, in every session - ★ moves a place there). A click flies the camera there;
  the search box also takes a position; *Save this view* keeps the camera by name. The mouse readout says
  how far the nearest place is, and the relation box can compare the reference with a place.
- **The Map's camera** is *Free* (move it yourself), *From above* (the whole track from straight above, north up, with a
  scale; a map saved by a version until 1.62 as a flat map opens so), *From the side* (the whole track nearly level: its heights and the ground under it) or *On the object*: the camera stays on the object as the
  replay moves it; drag to turn around it, the wheel (or + / −) goes nearer or further - always towards the
  object itself, all the way in to sitting on it (its own model is hidden there) and looking where you turned.
  Every change flies there; a session saved with one of the earlier cameras (From above, Around it, Behind
  it, Cockpit, Look at) opens Free, or On the object when it followed one. A **double-click on an object** puts the
  camera on it (elsewhere: Fit everything, Free); Ctrl+K has *Map camera: on …* / *Free*. With the 3D view clicked,
  the keys: **F** on the object / Free, **arrows** look around the object (Free: move over the ground), **+ / −**
  zoom, **0** fits everything. *Display* shows the flight display of the
  object the camera is on (attitude, ground speed, altitude, heading; shown by default while sitting on it - the
  wheel and drags go through it);
  a mini-map shows the whole flight while the camera is near an object (a click flies there). When the
  reference and the compared object are one vehicle (truth and a navigation solution), an **error
  surface** between their tracks shows where the solution left the truth (its scale and toggle are in the
  relation box). On a computer without graphics acceleration the error surface and the lines to the ground stay off; the sky and a plain shadow are there.
- **▶ Story** (the Map's bar, and beside Play in a live HTML page): the flight tells itself - the time runs
  and stops at each moment that matters, the camera flies to the object, a card says what happened. ◀ ▶ step
  through the moments, Esc ends it, a click on the card stays there.
- **The trail** (a row under the time slider, for every map of the tab, always there - as in Tacview): drag
  the *Trail* slider - left, the object alone; between, the last seconds; right, from the start up to the object. The
  seconds can be typed beside it and *The rest faint* draws the whole track behind. **Whole track** beside the slider
  (pressed to begin with) draws all of each track; moving the slider leaves it. The trail goes into the report: a
  picture draws only the trail set, and the HTML report's map page has the same row under their time slider.
- **Where it would come down** (*Tools* on the map, or the plot's ⋯ menu): for every object with a height, from how it moved until the
  moment shown - the point if it goes on as now, with a band around it; as far as it can glide without a motor; and ✕, if nothing carries
  it from now. It moves with the time and asks nothing; it is an estimate. When a recording ends in the air, *Tools* on the map draws the
  whole fall if you ask. See [Maps](maps-and-3d.md#to-the-ground).
- **Attitudes in one place:** the plot type *Attitude* (or the map plot's ⋯ menu ▸ *Attitudes in one place*) draws every object at
  one centre, each as its own kind (aircraft, UAV, multirotor, missile, ship, vehicle), turned only by its roll / pitch /
  yaw, so differences are seen at a glance; opened on its own, **Use the map's objects (N)** beside *+ Add an object*
  brings the map's objects. **Objects of all N files** beside *+ Object* adds every open file's objects at once.
- **What stands out, over the plots:** a file the app opens says its largest finding in one line over the map or the plots; *More*
  opens the rest, × takes the line off this tab, and the plot's ⋯ menu ▸ *This plot* ▸ *What stands out, over the plots* brings it
  back - on a map you made yourself too. *Settings* (beside *When a file opens*): one line, in full, or none.
- **Settings → Map and objects** (for new things only - a session already open does not change): the icon
  a new object gets by its class (truth, navigation, receiver, other), the camera of a new Map, the relation box and names shown or hidden, the track's width, the model size,
  m / km or ft / NM, coordinates as decimal degrees, degrees-minutes-seconds or MGRS, the folder of your
  elevation files, the export rate for Tacview / KML and the Story's length. *Reset this group* restores them.
- **Moving the map:** drag it, zoom with the wheel or **+ / −** on its bar, Ctrl+drag tilts it;
  **Fit everything** (or a double-click) shows every track; **From above** shows the whole track from straight
  above, north up, with a scale. Click the map and the keys work on it: arrows move it, + / − zoom, F puts the
  camera on the object, T looks from above, 0 fits everything (Shift+←/→ still step the cursor). *Settings → Camera following an object*: *Smooth* (default) eases after the object,
  so a noisy position does not shake the view; *Exact* stays right on it.
  On the object, **Track up** turns the map with its heading, and a drag with Shift moves off it (*Back to following* returns).
  From above a drag moves the map also on the object; Ctrl+drag tilts it.
  In **Tools**: **Clean picture** - one press for a picture to show others, the tracks, the vehicle and what it aims at, nothing else; the vehicle's recorded attitude along the track, and a curtain from it to the ground - on any map of yours.
- **Largest gap:** with a truth and a navigation on the map, one line says how far apart they were at the worst and when; a press goes there. It is no fault by itself. A wide band on a track: no GNSS there.
- **A track that goes under the ground:** that part is dashed, and one line on the map says how much of the track, how deep, and how coarse the ground is known; a press goes to the deepest place. The height and the ground do not fit: it does not say which is wrong. What a hill only hides is drawn faint. Where heights are known every kilometre or more (most of the world offline), and over the sea and lakes, nothing is said.
- **How high it flew:** a vehicle that left the ground has a curtain from its track down to the ground by itself, as you first see it and *From the side*; *Tools ▸ Curtain to the ground* takes it off, and
  what you choose stays with the map. The highest point of the reference says its height above the ground. *From above*, where two vehicles' tracks cross, the height of each is written, the higher one first. A car and a boat have none of these.
  *Alt* on the map is the number of the plot, with what it is above: the sea, the start or the ground.
  A computer that cannot draw 3D shows the map as a still picture, at an angle or from above, and says why.
- **The map's background:** the *Map* button in the corner of every map shows each background
  as a picture of the place on screen - *Offline* (the default, shipped with the app), the online maps
  marked ☁ (*Satellite*, *Satellite + roads*, the street and topographic maps; greyed out with the reason
  when *Settings → Never use the network* is on), *Borders* (country borders and names over the map, with
  no internet too) and **My maps**. Opening the picker downloads nothing.
  *Landscape* draws the place as it might look, anywhere on earth, with no internet: the heights, shores, main roads and where towns, woods and
  deserts are come from the app's data; each field, tree and roof is made up, and the map says so. A real photo you already have (your own
  MBTiles, satellite pictures seen before) lies over it by itself. Round a track there are [houses, trees and bridges](maps-and-3d.md#scenery) too: not real
  either, never within 30 m of the track, and no number reads them.
  - **Add a map…** takes a raster **MBTiles** file (fully offline) or your organisation's tile server
    (XYZ / TMS, for example on the local network); it is used like any background, in exports too.
    *Never use the network* blocks a server on the internet, not one on this PC or a private address.
  - **Keep this area offline…** downloads an area's tiles at the zooms you choose before going to the
    field - the size is estimated first, with progress, Stop, and the kept areas listed with their size and
    Delete. Only where the map's terms allow it (the ground heights and your own servers); OpenStreetMap,
    Esri and OpenTopoMap forbid bulk downloads and the dialog says so - places you look at are still kept.
- **Height profile:** *Profile* under **Tools** (the sliders button of the bar on the map - not the plot's ⋯ menu) shows, in a strip under the map, the object's height and the ground
  under it along the distance, for any recording with positions. The cursor's moment is marked; a click in
  the profile moves the cursor. Where the ground data is coarse it says so and how to get finer ground
  (`.hgt` files, or *Keep this area offline…*).
- **Arrows along the path:** any two signals that are north and east components - a wind, a velocity, a
  force - drawn as arrows along an object's track, on the map and in 3D (the object's settings ›
  *Arrows along the path*). The file's own pair is offered by itself (an ArduPilot log's estimated wind, a
  CSV's velocity).
- **The flags - the reference and the compared object:** with two objects or more on a map, one is the
  *reference* (a full flag; also called the primary) and one is *compared with* it (an empty flag; the
  secondary) - by default the truth and the first navigation solution. The relation box, the
  comparisons and the errors are measured from the reference. The chips above the map carry these flags; on the map itself a thin ring is drawn only
  around the object you pressed and the one the camera is on, and objects at one place share one label. **Choose them in the box's first line**: *Reference*,
  *Compared with*, and ⇄ to swap - the same in the 3D view. Shortcuts: click an object (Shift+click for
  the compared one), the chip's right-click menu, Q / Shift+Q and X while the map has the focus.
  The box in the map's corner shows, at the cursor: the **range** (straight line), the **horizontal**
  distance, **Δalt**, the **bearing** from the reference, the **relative bearing** (from its heading, +
  = right), the **closure** rate (+ while they close) and the time to the **closest approach**, the
  **heading difference** (0-180°) and the compared object's **aspect**: the angle at it between its
  tail and the line to the reference - 0° the reference right behind it, 180° nose to nose, with L / R.
- **Compare objects…** (the **Compare…** button of the relation box; Ctrl+K ▸ *Compare objects…*): one
  dialog for "how does each object differ from the one I trust". Choose the *Reference*, tick the
  objects to compare and the quantities - *Position*, *Velocity*, *Attitude* (one that an object does
  not have is greyed with the reason) - then *Values*, *Errors vs the reference* or *Both*, and the
  frame: NED / ENU in the reference's local frame at each moment, ECEF, LLA (in metres) or the track
  frame (along / across its heading). **Make** opens a tab per quantity: a row per component, the values
  of every object on the left and each object's error on the right, and a row of horizontal / vertical
  / 3D error. Every line is named by its object and has the object's colour from the map. The dialog
  then shows the **statistics** of each error on the full data - RMS, mean, largest |error|, 95 %, and
  the time of the largest: click that time and the cursor goes there in every plot and on the map.
  *Copy* and *Save CSV…* take the table out. *One click* at the top keeps the four earlier actions:
  *Plot over time* (the box's values as signals), *Error signals* (`nav_vs_phys.err.*`), *Differences*
  and *Overlay*. One Undo takes a comparison back.
- **Compare with similar…** (right-click a signal or a group in the list; Ctrl+K): finds the signals of
  the same file whose names differ in one part only - `nav1.att.roll`, `nav2.att.roll`,
  `truth.att.roll`; `XKF1[0].Roll`, `XKF1[1].Roll` - and lists them as families. Tick the families,
  choose the reference member (a *truth* one is suggested) and *Values* / *Errors* / *Both*; **Make**
  opens one tab, a row per family. Angle differences are wrapped (359° − 1° = −2°, not 358°). *More
  matches* also offers names one or two letters apart, each with why it matched. The same signal across
  *files* is the Compare panel's job.
- **A map out of the app:** a map's menu ▸ *Save / export* has *Save image (PNG)* - this view, or fitted to all the tracks
  - and *Save as HTML (opens offline)*: one file with the map, the tracks, a time slider that moves the
  objects and their values on hover; it needs no network and no Signal Viewer. Reports (PDF, Word,
  HTML) now include the tab's maps.
- **From a script:** everything above - finding the objects, comparing them, the statistics, the map and
  the report - is also a Python call, a command (`signalviewer-cli objects | compare-objects |
  compare-similar | map`) and a local REST request, with the same numbers. See [API](api.md) and
  [Command line](command-line.md).
- **An attitude for a position-only object** (*Attitude* in its row or its form): *from motion* points it
  along its course over ground and pitches it by its climb (roll unknown; below *Hold the heading below*,
  1 m/s by default, the heading stays as it was, so a hovering drone does not spin); *from <object>*
  borrows the angles of another object - use it when the receiver rides on that vehicle. Either way the
  icon is drawn as an outline and its chip says *heading from motion* or *borrowed*.
- **How to name your signals** so the guess just works: one prefix per object,
  `<object>.lat / lon / alt / roll / pitch / yaw`, sub-groups allowed (`<object>.att.roll`,
  `<object>.pos.lat`); aliases work too (latitude, lng, altitude, phi / theta / psi, heading). The words
  truth / phys / sim, nav / ins / ekf / ahrs and gps / gnss in the prefix set the class. Example with
  three objects: `truth.lat, truth.lon, truth.alt, truth.att.roll, …, nav.lat, nav.lon, …, gps.lat,
  gps.lon, gps.alt`. Flight logs (ArduPilot, PX4, MAVLink) are paired as before (POS with ATT).
  **A position in metres** is found the same way: `<object>.ned.x / y / z` (or `<object>.pos.north /
  east / down`; `… / up` makes it ENU), `<object>.ecef.x / y / z`; the forms `x_ned`, `ned_x`, `ecefX`
  work too. NED and ENU need an origin: `<object>.origin.lat / lon / alt` (or `ref_lat / ref_lon /
  ref_alt` inside the object, or a group named `origin`, `ref`, `home` or `datum` beside it) - an origin
  is never offered as an object. Every ArduPilot EKF lane (`XKF1[n]`, `NKF1[n]`) is found with its own
  attitude and placed through `ORGN`; PX4 and MAVLink local positions through their own origin. A row
  that says *needs an origin* opens *Advanced…* with a suggestion; a position in cm or mm is listed but
  not added until it is converted to metres (ƒ). Bare `x / y / z` with no frame word are not guessed.
- **One object by hand:** *Advanced…* on a found row (or *Add one by hand…*) opens the full form. Its
  position and attitude are filled in from the signals' names; to choose another, type part of its
  name in the field. Beside each field
  you see the unit the signal is in, and **ƒ** changes that signal on the spot – e.g. angles that
  turn out to be in radians: ƒ → *Convert units* → rad → deg. Or leave the signal as it is and set
  the object's *Angle unit* to radians: that only changes how it is drawn. The attitude can be three
  angles or a quaternion (*Attitude from*).
- **A position in ECEF, NED or ENU** (metres): *Position from* in the object dialog, then the three
  components; NED / ENU also need the reference point - the first sample of a latitude / longitude /
  altitude, or numbers typed in (a launch point). **Smooth position (s)** averages a noisy position
  over that many seconds (centred, never across a gap). Both make new signals when you save (they are
  in *Create signals* and the session); the recorded ones do not change. Any vector (a velocity, say)
  can be smoothed the same way: *Create signals → Several → Smooth a vector*.
- **Quick operations on several signals**: select signals (Ctrl+click legend chips, or rows in the file list) and
  right-click one of them - the top of the menu offers, one click each:
  - **two selected:** A − B, B − A, A + B, A × B, A ÷ B and |A − B|, the two named in the items (`Roll·A − Roll·B`
    when they come from two recordings);
  - **three or more:** *Sum*, *Mean*, *Magnitude ‖·‖*, *RMS across*, and *Difference of each from* a baseline you
    pick (the first, or another) - one group;
  - **the same signals from two or more recordings** (A's and B's Roll, Pitch, Yaw): *Difference from A* (each
    recording's minus A's) and, with two recordings, *Differences in pairs* (A − B).

  The result goes into the same plot (from the file list: the active plot), one Undo. Signals with different sample
  times are put on the first one's samples, the others read between theirs; the result's tooltip says which. The
  same names in two prefixes (`IMU.x/y/z` and `IMU2.x/y/z`), other operations and other pairings are in *Create
  signal ▸*, Ctrl+K and *Create signals → Two signals → Pairs* (pair by names or order).

## 5. Zoom and move

| Do | To |
|---|---|
| Drag on a plot | zoom into that time range |
| Mouse wheel | zoom around the pointer (Shift: values only, Ctrl: both, Alt: time only) |
| Wheel over an axis | zoom only that axis |
| Alt + drag, or middle-drag | move along the time axis |
| Double-click, or R | show everything |
| Backspace | the previous zoom (also the view before a jump: `]` / `[`, a stretch, a note, a typed time) |

With **Link time** on (the default) every plot of the tab shows the same time; **Link values** does the same
for the values.

**Link time ▾ → …and every tab** (off by default, not saved) carries the time window to the tab you switch to: *Attitude · A*
and *Attitude · B* show the same seconds, the cursors where they were (the cursors are the app's, on every tab).

The **timeline** under the plots maps the whole recording: the active plot's first line is drawn faintly
along it, and what the plots show is a window on it - drag the window to move along the recording, pull
one of its edges to zoom, double-click it to show everything (Backspace undoes a move).

## 6. Measure

- **C** turns the cursor on; click to place it; ← → step sample by sample. (**Space** fits the view, as in
  MATLAB's Simulation Data Inspector; *Settings ▸ Keyboard* can give Space to the cursor.)
- **D** adds a second cursor: each line's chip shows how much it changed between the two (**Δ**,
  cursor 2 − cursor 1), and the Inspector shows the difference and the statistics between them (min,
  max, mean, RMS, std, peak-to-peak - of the active plot or, with *All plots*, of every plot, each under its title),
  and, under *Frequency and slope between the cursors*, **1/ΔT** in Hz and **Δ/ΔT** (closed until opened; it stays as you leave it). A typed T1 / T2 is brought into view. Min and max are links: a click puts the
  cursor where it happened. The ⧉ beside *All plots* copies the cursor table (T1 / T2 / Δ / slope per line), the one
  beside the statistics copies them with the times of the min and the max.
- **Find ▸** on a line (right-click its chip): *Above* / *Below* the value at the cursor, *Its rises* / *Its falls*
  (a state: *Each change*), *Missing values (NaN / gaps)* - each a condition, looked for on all the data; the view goes
  to its first stretch and `]` / `[` step through the rest. *Largest* / *Smallest in view* put the cursor on the extreme.
- **Go to a time:** type it in Ctrl+K (`12.5`, `12.5s`, `1:02.5`; on a recording with a clock's time, its time of day
  `10:42:07`) and choose *Go to t = …*.
- Put the cursor on a moment and press **N** to write a note there, at that moment; **Shift+N** (or right-click between
  two cursors ▸ *Note on this span*) writes one on the time between them (shaded). Notes show on every time plot and in the report; `]` / `[` step through them with
  the events, and a span note's time in the Inspector brings both cursors back.

## 7. Compare runs

- Open the runs together; a plot with several runs shows each signal once per run, in the run's colour, each signal
  in its own line style (section 4, *Colours*).
- **Compare runs** (left) compares each signal with a baseline run (or the mean of the runs): RMS and
  largest difference, correlation, a tolerance; its table lists every signal found in two or more
  files, the worst first. With a tolerance every signal shows ✓ or ✗, and the one you pick shows its
  difference from the baseline over time: the tolerance band shaded, the stretches outside it in red
  and listed - a click takes you there. Under the picked signal, **This signal's tolerance** gives it a
  tolerance of its own or leaves it out; **Save tolerances…** writes them in the file
  `signalviewer-cli compare --tolerances` reads, so a CI job judges the next run the same way.
- **Compare over:** *Whole* (the whole runs), *Segment* (the same mode or state in each), or **Cursors** (between the cursors) -
  the same seconds of every run (each in its own time, with its alignment); the span's menu ▸ *Compare the recordings
  here* opens it so.
- **] and [** jump to the next / previous event - a mode change, a log event or error, a health
  finding, a condition, a signal outside its limits, a note; the status bar says which. *Checks › Events*
  (for a flight log) lists them all.
- **! beside a file's name** (and on some of its signals): its data has something to know - values
  missing, time with no data, repeated or backwards time stamps, a rate that changes. The file's **!** opens
  *Checks* on that file, where every finding is one card (a hole in the rows is one finding, whatever the
  number of columns) and a click on a card goes to the place; a signal's **!** goes there directly (the plots
  zoom to it, the signal joins the active plot). Right-click the file → **Data quality…** for the table of
  every signal.
- **≈ on a legend chip** (and a word in *Create signals*' list): the signal rests on an assumption -
  values read between another signal's samples, a filter run stretch by stretch, missing values left
  out or bridged; hover it for exactly what. The status bar says **● Online map** whenever map tiles
  are being downloaded.
- **Judging a run against a reference run**: in Compare, with the reference file as *Compare against* and a
  tolerance, the **verdict** says per file ✓ or ✗ and how many signals are outside; **Show the worst
  failure** opens that signal's difference over time, **Report…** makes a tab of the failing signals and
  a report that starts with the verdict. Tick **★ Reference run**: the next recording you open with its
  signals is offered *Judge it against …* on the start card - the reference run, its tolerances and the
  verdict in one click.
- Runs recorded with a time shift: right-click a file → **Align time with another file**.
- **The work you did on one file, for another:** right-click the file you worked on → **Copy the work
  to another file…**, choose a file that is open already or one to open, and what to copy: its
  changes (ƒ), the signals made from it, its signals in the plots (on the same plots to compare,
  beside each plot in the same tab, or in a copy of each tab) - any of them. Again for a third file, and a fourth.
- **Undo one file's work only:** right-click it → **Clear this file**: its signals out of the plots,
  its changes undone, the signals made from it deleted - one of them or all. The other files keep
  theirs.
  *Its signals out of this tab's plots only* does the same for the tab on screen (one Undo).
- **Closing a file says what went:** removing a file shows *N lines in M plots were removed* with *Undo*,
  which opens the file again and puts its lines back.
- **Keep the files together** with the two link buttons at the top of the file list: **Link plots**
  (a signal added or removed in one file is added or removed in all of them) and **Link operations**
  (a change on a signal, or a new signal made from it, is made on the same signal of every file).
  Each one is on or off by itself. *Files: every file ▾* under them chooses the files they act on. With **Link operations** off, the message after
  an operation offers *For the other 3 files too* - for a new signal and for a change on a signal; later, a made signal's *Make also for ▸*, and
  *The change also for* under a changed signal's ƒ, do it for one file, chosen files or every file ([Work that repeats on your other files](two-runs.md#work-that-repeats-on-your-other-files)).

- **A signal you made** stands first under the file it is made from, marked ƒ, with the menu, *Del*, rename and drag of any signal; one made from
  several files stands under **Derived**. In the plots, a saved picture and the report it carries its file's badge or name. Deleting it offers its
  copies *In the other 3 files too* - never ticked by itself.

## 8. Create signals

**Create signals** (left) makes new signals from existing ones: a formula with the signals' names
(`Speed * 3.6`, `deriv(Altitude)`, `lowpass(Roll, 5)`…), filters, unit changes, frame conversions,
a Python function of your own. They
behave like recorded signals and are kept with the session. With *Two signals* and A − B the panel
also tells how far apart A and B are – overall and for each stretch of a state such as the flight
mode (a simulation against the flight, a model against the test).

**An expression of x with other signals:** wherever you write an expression of `x` (*Change this
signal…*, or *One signal → Expression in x* here), another signal is written by its name:
`sin(x) + Speed`. It is the signal of the **same file** as `x` - for several selected signals, each
one's own file - as read from the file, so on a group that includes Speed itself, every one sees the
same Speed. Copied or linked to another file, it reads that file's Speed. To take it from **one
particular file** for all of them, name the file: `x + {run_b.csv:Speed}`. Names with spaces or
brackets go in braces: `{Speed [km/h]}`.

**More formula functions:** `shift`, `unwrap`, `demean`, `detrend`, `bandpass`, `movmin` / `movmax` /
`movstd`, `deadband`, `ratelimit`, `hyst`, `zcr`, `envelope` on one signal; `hypot`, `norm3`, `dot`,
`angle3`, `cross_x` / `cross_y` / `cross_z`, `quat_norm`, `quat_angle` on vectors and attitudes. The
formula editor explains each one while you type. A missing value stays missing.

**Vectors and attitudes:** select three signals that are a vector (AccX, AccY, AccZ…), four that are
a quaternion (q0..q3, Q1..Q4, w/x/y/z) or nine that are a rotation matrix (R11..R33), right-click,
and their operations come first: dot and cross products, the angle between two vectors, the error
vector, a unit vector; a quaternion to Euler angles, a rotation vector, axis and angle or a matrix
and back. Each result is a group of new signals, kept with the session, one Undo. *Create signals →
Vectors and attitudes* has every operation with every choice (12 Euler orders, scalar first or last,
the direction, rotate a vector, compose two attitudes). Pick one signal of a set and the other boxes fill; what you filled
stays while you look at another panel. There too, and by Ctrl+K (*euler rate*, *ground speed*, *course*, *gravity*): body rates
p, q, r to the rates of roll, pitch and yaw and back, the body rates of an attitude (to hold against the gyros), a velocity to
ground speed, course and flight-path angle, and an accelerometer without gravity. *One signal ▸ Wrap an angle to 0 … 360° / ±180°*
and *Radians → degrees* are beside *Unwrap*.

**A quaternion in a file is found by its numbers** (four whose squares add up to 1). A line over the plots says which is the
scalar and which way it turns, and what in the recording shows it: the gyros, else a velocity that points forward along the
body in one reading only. *Use it so* keeps the answer in the session: the map's object turns by it and every form knows it.
When nothing shows it, the line says so and asks. A made signal says its convention in *Create signals* (the sense, the scalar,
the order, the unit), and in its name when two would read alike.
A result reads by what it is ("q → Euler 3-2-1 · roll", "A × B · x"); its name (`q_euler321.roll`) is the one
formulas use, shown beside it in the formula editor and found by Ctrl+K as well.

The conventions: Hamilton quaternions, scalar first (w, x, y, z) - as ArduPilot and PX4 log them;
the rotation turns the body into the reference (NED), v_ref = R · v_body; Euler angles are turned from
the reference to the body in the order written ("321": yaw, then pitch, then roll). A quaternion made here has its sign kept
continuous; q and −q are the same attitude, so compare two by the angle between them, not number by number. A derivative or a
filter of an angle that wraps (359 → 1) is worked out on the continuous angle; a height made from ECEF is above the WGS84
ellipsoid, not above the sea. When the names
do not say whether the scalar is first or last, the data decides, or *Define…* asks once and the
session remembers.

**Compare two attitudes** (Euler angles from one source and a quaternion from another, selected
together): the error goes through the quaternion, q_err = q_A ⊗ q_B⁻¹ - one error angle, a rotation
vector of three small angles, the plain Euler differences (±180°) and both sets of Euler angles, in a
new tab. Through the quaternion because Euler differences jump at ±180° and blow up near ±90° pitch
even when the two agree. Euler angles made near ±90° pitch get a *near gimbal lock* condition (a
lane on the plots) and a note in their tooltip; there roll and yaw cannot be told apart. A quaternion
whose norm is not 1, or a matrix that is not a rotation, is said in the tooltip and corrected.

![Compare attitudes: a quaternion (XKQ) against Euler angles (ATT) - both Euler sets, the error angle and rotation vector through the quaternion, and the plain Euler differences](images/75_compare_attitudes.png)

**Two signals: delay and frequency response.** Select two, right-click: *Delay and correlation* says
"B follows A by 0.18 s (r = 0.93)" between the cursors (else over the view), with *Shift B by it*
and *Copy*. *Frequency response A → B* opens a tab with the gain (dB), the phase (deg) and the
coherence against log frequency; trust the gain and phase where the coherence is high.

![Frequency response RateCmd → Rate: the gain, the phase and the coherence on log frequency, in a new tab](images/76_frequency_response.png)

A new signal made from two files belongs to the file of `x` (or, in a Formula, of the names written
without a file); a source written with its file - and the baseline of a *Compare runs* difference -
is kept. So when the work is copied to a new run, the new run gets its own signal against the same
fixed source.

**A signal that updates slower than it is logged.** A value computed at 10 Hz but written at 100 Hz
repeats itself; its plain derivative is zero, then a spike. For a *Derivative* or an *Integral*,
open **More** and choose **Updates of the signal**: *at its own, slower rate* (give it in Hz), or *where another signal
is 1* (a 0 / 1 flag the logger writes when the value updates). The derivative or integral is taken
on those samples alone and put back on every sample. In a formula: `deriv(Altitude, 10)`,
`deriv(Altitude, {Alt_updated})`, `integ(...)` the same way.

**Convert units:** right-click a signal → *Change this signal…* → *Convert units* (rad → deg,
m/s → km/h, m → ft, °C → °F…; the ones from the signal's unit first). The values and the unit
shown change together – on the axis, in the list, in the legend – and it can be undone like any change.

**A changed signal (ƒ):** its legend chip shows **ƒ** (as its row in the file list does); hover it for the steps
(×57.3, −offset…). Right-click the chip → **ƒ Changed: … ▸** - *Edit the change…*, *Remove the last step*, or **Back
to the original** (every step removed). Each is one Undo; with several chips selected (Ctrl+click) it is done for all
of them. **A made signal** (from *Create signals* or a quick operation): *Edit how it is made…* opens *Create
signals* filled in - Save makes it again under the same name, and every plot keeps it; *Delete this signal* takes it
out of every plot and asks about the signals made from it. The same actions are in the file list's right-click and
in the Inspector's **ƒ Changes and made signals** section.

## 9. Keep and share your work

- **Save session** (*File ▾ → Save session*, Ctrl+S; opening one: *File ▾ → Open session…*, Ctrl+Shift+O) keeps everything – files, tabs, plots, zoom, notes. The app keeps your
  last work too: it starts empty (quicker) and the start page offers **Continue where you left off** - one click opens
  it again (also *File ▾* and Ctrl+K: *Open the last work*; Sweeps offers its last studies the same way).
- **Templates**: a *session* is these files and this work; a *template* is the same view for other files. Save a tab
  or a whole set of tabs as a template (**File ▾ ▸ Save as template…**, a tab's right-click, or *New ▾* in the
  library), and open it later on other files with the same signals (the **▾** beside the tabs ▸ *Open a template or
  collection…*, or the chips the empty plot offers). Signals you made (a difference, a filter) go with the template
  as recipes and are made again from the other file's signals; one whose input is not there is named in the message.
- **On which recordings? How?** With two or more recordings open, the automations ask one question, the same
  everywhere - templates, *Quick look*, *Position on the map*, the effort and spectrum views (*Actuator effort and
  saturation*, *Frequency content*) and the commanded / measured pairs: **On which recordings?** *This one*, *The
  ones ticked* (A, B, C…) or *All that fit*; **How?** *A tab for each* (*Attitude · A*, *Attitude · B* - a signal
  has the same colour in every tab) or *Together in one tab* (each recording in its colour, a line style for each
  signal, setpoints dashed). Started from a recording's own menu, that recording is ticked first; the last answer is
  offered again. With one recording open nothing is asked. In the template library a template that takes one file
  per source file still matches them slot by slot.
- **Send it as one page** (Report, at the top: *HTML*; Ctrl+K: *Send this view as a replay
  page* for the tab alone): one HTML page for a colleague, with the report's title, notes and conclusion below
  when written. It
  opens in any browser with no install and no network, on the moment you were looking at; a click on
  any plot or on its timeline moves the cursor in every plot and on the map, **Play** (Space, or P as in the app) plays
  it, a drag zooms every plot, and the log's errors, warnings, findings and your notes are marks to jump
  to. The page's address keeps the moment (`…replay.html#t=125.4`), so a link can point at a time.
  *Open it* in the message shows it in your browser before you send it.
- **Your signature on the reports**: *Settings ▸ Reports ▸ Sign the reports* - your logo, organisation, name and a
  footer line ("Company confidential") in the header of every report (page, PDF, Word, Confluence); *Keep mine in
  this report* makes a team's template sign its reports ([details](reports.md#the-reports-signature-logo-organisation-author)).
- **Report** (left): since 1.31 a report you write, like Markdown, in place of the plots – `[[tab.plot]]` puts a
  plot or a whole tab in, `{{ max(Roll) }}` a value computed on every sample, with a live preview beside it
  (see [Writing a report](reports.md); the editor has its own Ctrl+Z, Ctrl+/ comments and line keys) – saved as interactive HTML, PDF or Word
  (also Ctrl+K ▸ *Save the report as PDF*). The Inspector's report button adds its numbers - between the cursors, at
  the cursor or over the window shown - as a table, and *Delay and correlation*'s message has *Add to report* (1.58). Every report opens with **The process in brief**: the data, what was
  checked (the log's own check, Compare's verdict, the investigation), what it shows and the conclusion –
  write the conclusion under *Summary*. **The HTML report is one live page**: a time bar at the bottom moves every
  plot's cursor, the map and the 3D view together, with Play and the log's marks, while each plot keeps its
  own zoom and statistics. The 3D view is in it live (turn, zoom, the camera *Free · On the object* on an
  object; *Closest in* goes to that moment; the *Trail* slider and *Whole track* under the time slider, as in the app; an attitude indicator; where the browser has no 3D graphics, its picture), and the map and the 3D
  view have the same buttons and the same relation box as in the app (hide it with *Relation*); in PDF and Word every plot, the map and the 3D view are pictures. A plot that
  cannot go into a report (a video, occurrences) is listed greyed with the reason.
- A plot's **⋯** menu ▸ **Save / export**: export the data (CSV), save the image (PNG, SVG), **save an image for a
  report** (a PNG with twice the pixels), **save as an interactive page** (HTML: the plot alone - zoom,
  lines on and off, values under the pointer). *Copy image* is a line of its own in the menu. The 3D view's **⋯** saves its image at
  the screen's size or at twice it, and removes the 3D view. A map whose object already draws the track
  shows no Lon / Lat pickers; **⋯ ▸ Lat / lon track** brings them back.
- **Clear** (*File ▾ ▸ Clear*): this tab's plots, the other tabs, all
  tabs, or all the work on the data - tabs, notes, derived signals and edits - while the files stay
  open. Each is undone with **Undo** in the message or Ctrl+Z. *Everything* also closes the files
  (it asks first).

## 10. Checks: any file's verdict, structure and parameters

**Checks** (the left rail) works with every recording, not only flight logs. Its tabs:

- **Checks** – one verdict first, then tinted cards (green / yellow / red edge). Two words: **checks** are what you
  declared - the requirements kept with the file (its checks file) and your limits; **findings** are what the app
  found by itself, never a failure - the data quality (gaps, repeated or backwards time, missing values; one card
  per cause, with the signals that share it), a frozen or saturated signal, a spike, and - for a flight log its health check; for **any** file the numbers that are not numbers,
  a signal that oscillates, and each commanded / measured pair (`Pos_cmd` / `Pos`, `DesRoll` / `Roll`): how far it
  stays from its command, how its steps overshoot and settle. The line under them names the profiles that looked.
  A card's signals plot with one click. Last, **Thresholds of the automatic checks**: what these findings are judged
  by - your Settings ▸ *Events found by themselves* (every threshold is there: a sensor's bias, the 6-DOF's bounds, a
  log's vibration and GPS limits…), or the recording's own **thresholds file** (`<name>.thresholds.json` beside it, or
  `thresholds.json` in its folder), which comes first; the numbers where the file differs from your Settings are
  listed. *Keep my Settings with this recording* writes the file, *Take the file's into Settings* brings its numbers
  to where they are changed, *Remove the file* deletes it. The reports and the command line read the same.
- **Events** (flight logs) – the modes, log events, errors, messages, findings, conditions and limit
  violations in one list, in time order.
- **Parameters** – the parameters of the run, for every format, in one list: a flight log's parameters, a
  MATLAB file's scalars, texts and struct fields, signals that hold one value the whole run, numbers in the
  file name; each says where it came from. **Compare with** another open file shows only what differs
  (a parameter changed during the run counts by its value at the start and at the end). *Compare runs ›
  Runs matrix* shows the same settings when they differ between the runs.
- **The file** – the structure of any recording: a log's message types, a ROS bag's topics, a MATLAB
  file's structs, a table's column groups - each with its rate, samples, units and gaps, the time base and
  the values at the cursor; a live file as it grows. Click a column to plot it. Under it, folded:
- **Instruments** – big readouts of each chosen signal's latest value at the time, and the attitude
  indicator with heading, altitude and ground speed. While live (a MAVLink link, data sent from Python, a
  file being written) they show the newest data; a reading that stopped arriving says how old it is.
  *Add an instrument…* adds a tile, ✕ removes one (Undo works); a template brings its own.
- **Hardware** (flight logs) – the board, firmware and sensors decoded from the log.

**The limits you set, as a file.** *Checks ▸ Files kept beside the recording ▸ Requirements ▸ Save the limits set here* writes the limits of this
recording's signals into `<name>.checks.json` beside it; requirements that were in the file in force stay. *Use a file…* puts a
checks file of yours beside the recording. The same list has the [site file](inspection.md#the-site-file) and the [model's data](naming.md).

**Requirements, not only limits.** A checks file beside the recording (`<name>.checks.json`, or `checks.json` in
its folder) holds ranges and requirements of other kinds - `settle` (in a band by a time), `overshoot` (% of the
step), `rise` (10 → 90 %), `sserror`, `rate`, `track` (within a tolerance of a reference signal) and `order` (one
moment before another). Checks shows the same verdict as `signalviewer-cli check` in CI, each with what was
measured. A click on one opens its signal with **the answer drawn on it**: the limit where it holds, the part beyond it filled, how far it went; for
`settle` the band and the time it took with its limit marked on it; for `track` how far from the command it may be and the part outside; green
when it was met. One headline over the plot says it in words, ‹ › goes to the next one, Undo goes back. A recording that opens with requirements it did
not meet says so over the empty plot, with one press to this picture. *A simulation against its requirements* (Help → Examples) is a Simulink servo and an HDF5
process model judged this way. Your own automatic rules for every file whose signals match: a JSON file in
`~/.signalviewer/profiles` - `{"name": "Rig", "match": ["^Pos$"], "checks": [ … ]}`, the checks file's entries.

**The run at a glance** (above the plots) names each run with up to four numbers – max altitude, battery
used, lowest voltage… – in mono beside its name: a click goes to its time, ⋯ unpins it, and a number the
file does not have is said, not hidden. Pin one from the Inspector (the ☆ beside a statistic) or let a
template bring them: a template is also a **profile** - its at-a-glance numbers (the maximum, minimum,
mean, first or last value of a signal over the whole run), its instruments and its pinned searches for the
signal list (☆ beside the search box). The built-in ArduPilot, MAVLink and PX4 templates bring theirs; a
template you save keeps yours, so a test bench or a simulation gets its own. A chip - *2 findings* while nothing of yours
was judged, *Checks: n failed · m findings* once a limit or a checks file exists - opens Checks on that run.

**A test bench, pass / fail in CI.** *A pump on a test bench* (Help → Examples → First look; `examples/bench`) is a
run recorded as Parquet - phases as a state, units, a 0.2 s pressure spike, a 2 s gap and a motor
temperature that creeps over its limit. Its `checks.json` holds the same limits for the command line:

```bash
signalviewer-cli check examples/bench/pump_run_07.parquet --checks examples/bench/checks.json
```

2 of its 4 checks fail, on purpose; the exit code (1) fails a CI job. See [Command line](command-line.md).

## 11. Flight logs

ArduPilot and PX4 logs open with ready views (an ArduPilot log first on *Flight*: the map, its track coloured by the
flight mode, beside altitude, roll and vibration on one time axis; attitude, rates, vibration, battery, GPS, and
the flight modes as coloured lanes; a setpoint such as DesRoll is drawn dashed beside its measured
value) and a **health check** that points at what is worth a look - its findings wait beside the
timeline (*3 findings*) and are ◆ marks on it; a click plots the signals behind one. *Checks* lists
the log's events, parameters and hardware too. On the map, an object's *Track colour* can follow the
flight mode (or a value such as the altitude), with a key, and *Arrows along the path* can show the
log's estimated wind.

### A folder of recordings { #folder }

Many recordings of the same kind - every flight of two copters, a test run a day - are summed up one row per
recording: **Sweeps ▸ *File ▾* ▸ *From a folder of recordings…*** (or Ctrl+K; or *Investigate ▸ Runs matrix ▸ Summarize a
folder*). Each recording gets the same **measures** (the highest `VIBE[0].VibeZ`, the lowest `BAT[0].Volt`,
the last `BAT[0].CurrTot`…) and parameters read from its name (`{vehicle}_{date}` reads `X8-A_2026-09-02.bin`
as vehicle X8-A, date 2026-09-02). The folder is read one file at a time, so hundreds of files of any format
are fine. A `measures.json` beside the recordings (the Runs matrix's *Save measures*) is used at once;
without one, the folder's first recording opens with the Runs matrix to define them on it. A `checks.json` beside
them adds the verdict: a column per requirement (1 met, 0 not) and *requirements met* - filter on it in Sweeps.

In Sweeps each row keeps a link to its recording (the *recording* column): tick the rows that need a look and
*Open n in Recordings* opens them together, their signals side by side. The example *a folder of recordings, a row each* (Help → Examples → Many runs) shows it on ten flights of two copters: X8-A's vibration grows flight after flight (18 → 67),
X8-B's battery drops on its last flight.

## 12. Live data

**Live** (*File ▾ ▸ Live*; while it runs its button is in the top row; the links - MAVLink, a serial port, UDP / TCP - in *File ▾ → Live links and settings…*: one form - what the messages are (bytes, NMEA, MAVLink, a structure file) and the connection; a running link shows as a pill beside Live, with its recording's file and *Show in folder*) follows files that are still being written – a CSV growing, a MATLAB file saved
again and again – and can connect to a MAVLink stream. From Python, `signalviewer_push.show(...)`
sends arrays straight into the running app.

While live, the time (cursor) stays at the newest data, so the values read at it and the objects on
the map and in 3D move with each update; move it back to look at a moment, press **End** to follow
again. To try it without a logger: `python tools/live_demo.py` writes an aircraft and a ship that
keep moving – open both files, add an object from each, press Live. *Checks ▸ The file ▸ Instruments* shows the
newest values as big readouts while live.

### Messages and communication channels { #messages }

A signal of bytes (whole numbers 0..255, or columns `byte_0…byte_N`) opens in **Messages** (the left rail, or
right-click → *Decode as messages…*): the app finds the messages by itself (header, length, type, checksum) and four
steps turn them into a recording. For a link, **The channel** after the steps (folded until step 2 has found the messages) shows what repeats beyond the content - the
framing of each direction, which reply answers which request and how fast, the handshake - and every **anomaly**
counted by kind and drawn on a time strip: bad checksums, broken frames, wrong lengths, unknown types, counter skips,
silences, missing / late replies, retries, reconnects, a handshake out of order - each with **whose** it most likely
is: the link's, the sniffer's (the link shows the bytes were fine) or no effect seen. A click on one goes there on the
plots. TX and RX in two signals - even from two files, even with two clocks apart - become one channel with **Make one
channel**; the same channel in the other open files is compared by itself, a row per file, with what stands out.
Try *Help → Examples → a serial link, from bytes to signals* (its guide ends on the channel: the anomalies by kind, and the second day's recording compared).
Details: [Messages](messages.md).

## 13. Sweeps: many runs, and which combination is best

**Sweeps** (the top bar, next to *Recordings*) runs your program many times, or reads results you already have. It answers: *which
values are best, are they safe, and what would change my mind?*

A few words are enough:

- A **combination** is one choice of your inputs: azimuth 60, distance 1750, gain 1.4.
- An input can **be chosen**, or the answer **must hold in all** its values (the wind), or it is **assumed** (a payload of 100 that may turn out to be 120).
- The **limit** says what is allowed: miss at most 30. The **goal** says what is better: the smallest miss.
- A **round** is one batch of runs.
- **★** is the best. **✓** is the one you chose.

### How do I run my program many times?

*Sweeps ▸ Run my program ▸ Paste a line that works*. Paste the line you type in the terminal:

```text
./Program -o stat/run1 -per 1 -perdata 5 azimuth 45 ../model/config.xml:distance 1500 ../model/config.xml:gain 1 ../model/config.xml:payload 100 wind 0
```

The app shows the command it becomes, with a new results folder for each round and another number for each run, and under it how run 1 will look. Something read
wrong is corrected in the line itself: write `{{name}}` in place of any value that changes. If the program is not found, *Choose the folder…*: the folder you type the line in. The dialog says *is here* when it is the right one.

No line at hand? *Build it with me*: the program, then the names it takes. The command is written as you go.

### How do I change a value that is in an XML?

Write it in the line with its file: `../model/config.xml:distance 1500`. The app sees that `distance` is a field of that file and sends it in this form in every run. It never changes the file.
Later, in *Columns and goal*: the row's *⋯ ▸ The file it is a field of…*.

### How do I choose the values, and say what is good?

Type them as you say them: `20 to 140 step 20`, `1250, 1500, 1750`, or `20:20:140`. The app shows what it understood ("7 values: 20, 40, 60 ... 140"). For each input say what it is, in *Columns and goal*:

- **It is chosen** - the best value is looked for.
- **Must hold in all** - every combination runs in all of them, and is judged by the worst.
- **Assumed** - say which value you count on. The others show what happens if it turns out otherwise.
- One value alone is the same in every run.

Each input of the line is already a row there, with the value and the file it had. A new study with no column asks *How do you want to begin?*: type or paste the names, take them from a CSV or Excel file your program wrote, start from a set-up, or *Start from this example*. The top line counts the runs: "504 runs, 7 azimuth × 4 distance × 3 gain × 3 payload × 2 wind".

The app does not know yet what your program writes. Press **Try one**: it runs once, and *Add them* adds the results it wrote. Before the first run the app asks where to save the study; its rounds are kept beside it. Then, in a result's row: *at most* 30, *Better*: smaller.

New columns go in the last row: a name, Enter, its values, Enter. Rows can also be pasted from Excel. While you are in a field its example stands beside it, and the "?" says more.

### Do I run all of them, or only some?

*Run* says how many of all the combinations this round is. **Run 504 runs** sends all. Many or slow runs? Choose *Spread* above the table and how many: "20 of 84 combinations, spread over all of them". After it, Results offers **Run the 64 left**, with the runs and the time. It puts them on *Run*; they start when you press the run button there.
Run them before you trust the best: it may be among them.

The table shows each combination before it is sent. Type in a cell to change a value, or untick a row. *Export the runs* gives a CSV with every command; change it in Excel and *Import…* it back.

While it runs, one line says how many are done and when it ends. *Stop* is safe, and so is closing the app: **Go on with the missing** runs only what is left.

### What if some runs failed?

One line says how many and why, in your program's own words. *Why?* lists each run with its values. Then choose:

- **Run the 4 again** (in Results: *Run the 4 that are missing*), after you fixed the cause.
- **Continue: the best of those that came back.** Until you press it, there is no ★.
- **Leave azimuth 180 out from now on**, on *Run*, when all the failures are at one value.

A failed run never replaces an earlier result.

### How do I read the answer?

*Results* opens by itself when a round ends. Read it from the top:

1. **What was asked**: "Smallest miss in the worst wind, with payload 100, at most 30 · all 84 tried". A click shows the values and limits.
2. **The answer**: ★ and its values, or, when the lowest is risky, both: "Lowest miss: 13, but on a single value. Solid: 14.11". Another result with a limit stands beside it: "flight_time 15.39 of at most 25".
3. **The picture**: each dot is a combination, green is within the limit. Along a line only one input changes; choose which in *along*.
4. **At the side**: the good places, and one card for each question below. *All 84* opens the whole list.

No ★? There is no goal yet, nothing meets the limits, or runs are missing. The top says which.

### Is it solid, or was it luck?

The app looks at the combinations one step away.

- **Solid**: they meet the limit too. A small error will not hurt.
- **Sensitive**: some do not.
- **On a single value**: none does. It is good only exactly there.
- **Not known if solid**: some were not run.

To compare all of them: *All 84 ▸ Every column*, and in *Columns ▾* tick *Neighbours within the limits*. A click on its heading sorts by it.

**Look closer around ★** plans a small round between the values you ran. The inputs with a range are ticked; tick a list such as `1, 1.4, 1.8` only if values between are possible.

### What if the payload is not 100?

Mark the payload *Assumed*, with the other values you want tried. Results says it in a card, "If payload is 120, not 100?", for each good place: "★ gives 15. 2 gives 37.11, over the limit." Press the card for the picture and the numbers.

*What if…?* asks the same of any other column.

### What if I prefer gain 1?

In *Columns and goal*, the row's *⋯ ▸ A value you would rather take…*. Nothing else changes. Results says what it costs: "Keep gain at 1? 17.71: costs 4.714 more, still solid", and what happens then at payload 120.

### How do I choose, and remember why?

**Choose one…** shows ★, the solid one and the one you prefer, each with its result, its neighbours and what breaks it. To take another, open *All 84*, tick it and press *Choose this*. Write why in one sentence and press *This is the one*.

✓ and your sentence stay with the study. When a later round finds something better, Results says so. *Edit* and *Undo the choice* are beside it.

### How do I show it to my boss?

Choose first; until then the page says *No recommendation yet*. Then *Results ▸ Export ▾ ▸ One-page summary*: what you chose and why, why it can be trusted, what would change it, what next, and one picture. When your choice is not solid, *What is known of it* stands in place of *Why it can be trusted*.

Write *Your name* and *My conclusion*. The conclusion is kept with the study and is in *The whole report* too. *With how it was done* adds the question and the first ten. *Save ▾* makes HTML, PDF or Word of the same page. If the answer or your choice changes later, Results says that the saved page is from before.

The same menu exports the best, the best 10 or all that meet the limits, and *Copy the command of ★*.

### How do I see what happens inside a run?

Once you chose, the main button is **Run it again with a recording**. The first time it asks what makes your program record. Paste it as in your line: `../model/config.xml:record 1`. Or give words to add, such as `-record`. Say where the file is written if it is not in the run's own folder.

For several, or before you chose, tick them in *All 84* and press *Run 2 with a recording*. The list says whether the result came out *as before*. *Open* shows the recording, with *Back to the study* above it. Nothing here counts as a round.

### How do I add last year's table?

*+ Table*, beside the rounds. Choose the file; it is never changed. The app matches the columns and asks what it cannot know, such as the payload of those runs. Then:

- **Join** - the same program and version. It counts with your rounds. Where both ran, the round's result counts.
- **Only compare** - something else, or you are not sure. It stands beside, never in ★.

Before you press, it says how many combinations are new and how far the shared ones differ. "Differs by up to 12 %" is a reason to only compare.

### Which tables can it read? { #tables-it-reads }

A results table is one row of names and one row for each run. Tables from a lab or a supplier are rarely so clean. Whatever is not read simply as it stands is said
with its row in the file, in *Columns and goal*, in *Results* and in the report. One line is always there - *Read as: 18 runs = 6 combinations × 3 values of wind · decimal comma ·
row 20 left out (a sum)* - with *How the file is read…* beside it, where every one of these readings can be changed. The file is never changed.

What can be read in two ways is **asked**, with a button for each; the one taken until you answer says *now*, and the report says that it is not answered yet.

| The file has | What the app does |
|---|---|
| Commas, semicolons or tabs; Excel; Windows or Mac line ends; Hebrew names | Read by itself |
| A title or blank lines above the names; a line of units under them; two lines of names (`Pressure` over `inlet`) | Read by itself, and said. Another row can be chosen as the names |
| Two columns with one name | Told apart by their place: `force (column 4)`, `force (column 7)` |
| A row that is a sum, a mean or a limit, with or without a word; headings above blocks of rows; a signature; the names once more | Not counted as runs, and said with their rows. Any of them can be put back |
| Blocks of the same combinations, each under a heading | Asked: is the heading a column of its own, or do the blocks repeat each other? |
| Blank cells that mean "the same as above" | Filled when the pattern is clear, and said; else asked |
| `PID`, `PID ` with a space, `pid` | One label, and said. `a` and `A` that were each tested with everything are asked about; so are `P-10` and `P10` |
| `54.6%`, `1,234.5`, `3,5`, `(0.4)` for a minus | Numbers. `1.357` beside `978`, or `4,623` where commas may be either: asked, with both readings. The question names its columns, and the answer is theirs alone |
| `11.62 ± 0.2`, `3.2 bar` | The number alone, and said; the unit goes to the column |
| `-999` or `9999` among the results | Asked: was nothing measured there? Until you answer it is read as empty |
| `n/a`, `FAIL` among numbers | Not known: that combination is never the best and never "meets the limits". The row is said |
| `<0.05`, `>900` | A bound. Where it is sure to meet the limit, or to break it, it is judged so, and said; else not known. As a goal it has no rank: it is shown as `<0.05`, and ★ is the best of the others |
| `yes` / `no`, `ja` / `nein` after the results | Not used. *Read as 1 for yes and 0 for no*, in the dialog, lets you set a limit on it |
| `12 mm`, `14 mm` as the few values of an input | Stay labels, and that is said; *Read as numbers* is in the dialog |
| A column that is mostly words | Stays words: no limit and no goal on it, and that is said |
| No line of names | The columns are called column 1, column 2 …, no run is lost, and that is said |
| Another table lower in the file | Only the first is read, and that is said. Put the other in a file of its own |
| More sheets in Excel | The first is read, and that is said. Choose another in the dialog |
| More values than names in a line; no rows; a chosen row past the end; a letter, a web page or a PDF with a table's name | Refused: the message says what it is, or which line, and what to do |

### How do I compare several tables?

*I have results ▸ Open files or a folder…*: tick several, or take a folder. Each table gets a tick and its own best. *Details ▾* says how they go together: compared, as one table, or side by side on key columns. A folder with one file for each run becomes one table.

When each combination ran in one wind only, there is no one best for all. Results then says the best at each wind, and how many of each table meet the limit there.

What each column is, is guessed. *Not right? Fix it* leads to the columns. Tables have no *Run* until you press *File ▾ ▸ Run more from the app…*.

### How do I go on tomorrow?

*Save*, beside the study's name in the top row (Ctrl+S), writes it all to one file and says when it last did (*saved 12:40*, *changed since 12:40*, *not saved*); *Save as…* asks where, and a press on the name renames. New rounds and your choice go into it by themselves; a dot beside its name says that something else changed since. The next time, the app's first page offers *Go on with* it, and Sweeps' start screen lists the studies opened lately. To start another study with the same columns, goal and command: *File ▾ ▸ Save as a template…*, then *From a template ▾* on the start screen. *File ▾ ▸ Start from a template…* takes parts of one into the study you have open.

Saving asks before it replaces a file: *Replace*, or type another name. A study with rounds that you replace is kept beside the new one, as `name (before)`.

Opening an example or another study does not lose yours: *Back to my study* stays in sight, also after the app was closed.

### Can an agent do it for me?

Yes. Every step is a command, and the app's skill tells an AI agent how to use them. Ask in your own words: "run this line with azimuth 20 to 140, and tell me the best and whether it is solid". It asks you before it runs anything, and the decision stays yours. The app shows what it
changed. How to connect it: [AI agents](agents.md). By hand: [Command line](command-line.md#study).

### More, when you need it

**The steps** are *Columns and goal*, *Run*, *Data* and *Results* (Alt+1 to Alt+4). What fits is in sight. In *Columns and goal* the other settings are cards under the table (*More on the goal*, *Linked parameters*, *Conditions on the inputs*, *Design choices*, *Monte Carlo* …), all in sight: one in use shows what it holds, another says what it is for and has one button that opens it. In *Run*, tabs above the runs and *Advanced* beside *Try one*. In *Data* and *Results* what is needed less often is under *More*. Ctrl+K finds each of them by its name.

**What each column is** is a circle in its row, under *Parameter*, *Scenario*, *Design option*, *Assumption*, *Result* or *Not used*; hover a name, or press its "?", to read what it means and when to choose it. A dashed circle is the app's guess: press it to confirm. A narrow window shows a list instead, and the *Monte Carlo seed* is in the row's ⋯. A row's × deletes the column; *Delete all columns* deletes all of them (it asks first when values or limits were typed). One Undo gives them back. *Save these columns…* keeps them, with their limits, to use again; *Load columns…* brings saved ones back and, when the study has columns, asks whether to replace them or add the missing ones.

**Data** says what separates the combinations that meet the limit ("azimuth 60 always meets the limit: 12 of 12"), and draws a line for each one. Drag along an axis to keep a range. This is only for looking: the answer does not change. *More* has the plot's tools and groups. Every run is in the picture, also in a very big table.

![Data: a line per combination, green where it meets the limits, the best one thick](images/41_sweeps_all_runs.png)

**Which rounds count.** With two rounds or tables, each has a pill with a tick. Untick one and everything follows. *Only this* is in its *⋯*. From 7 rounds there is a field instead: `1-5, 9, 10`, or `not 3`. *Details ▾* has the numbers of each round, *Read the results now*, its log and *Re-run failed*.
What a round that is not counted ran is not sent again by itself: *Run* says how many runs that is, and lists them last, unticked, with *Count it* beside them.

**Changing things in the middle.** Columns, values, limits and the goal can change at any time; earlier rounds are kept and judged again ([what happens to them](launcher.md#changing-the-goal-or-the-columns-in-the-middle-of-a-study)).

**Two goals or more** get a weight each and become one score; the picture shows one against the other. Beside the goal you choose
what the next runs look for: *One best, by the weights*, or *The whole front: several good trade-offs* - the runs then spread over the
combinations of which none is better than another in everything, the search ends when that front stops growing, and you choose from it.

**Design choices** (PID or LQR, each with values of its own): *Columns and goal ▸ Design choices*. *Results ▸ More ▸ The design choices, compared* then shows each choice at its own best, and what the others cost. When not every combination ran in every wind, it compares them wind by wind.

**A table with holes.** An empty column is kept and marked. Empty rows are skipped and counted. When a line has more values than the header the file is refused, with the line's number: nothing is shifted silently.

**A table of recordings** has the steps *Data*, *Measures and limits* and *Results* ([a folder of recordings](#folder)).

**A decision with several uncertain things.** *Results ▸ More ▸ Decide, in full* studies every combination of the assumed values as a case, and offers the best result, a compromise and the safest, with what each limit would need. Once you chose, it says *Decided* and your choice. When each combination ran in one wind only it shows the best at each wind and recommends none. It also compares the options of one input, each at its own best. *Save the report…* makes a page that
answers offline and can be presented as slides; *Put in the report* brings it into the Report as text you edit. In CI: `signalviewer-cli sweep-across results.csv --question study.svsweep --out across.html`.

![The decision page: the offers, the decision needed and what it would take](images/60_decision_page.png)

**The Report.** *File ▾ ▸ Report…* puts the study into the report document as `[[sweep NAME]]`: the decision first, then how it was done.

More: [every placeholder and setting of a run](launcher.md) · [the same values for several systems, and Monte Carlo](common-gains.md) · [the examples](examples/sweeps.md).

## 14. When something goes wrong

- **Help → Copy error details** copies the version, the system and the end of the log; paste it
  into your report. Nothing is sent automatically.
- **Help → Report a problem…** copies the same details and opens the bug report form on GitHub in
  your browser - paste them there.
- **Help → Updates → Newer versions (Releases page)…** opens the project's Releases page in your browser and says the version
  you have (the app itself never checks the internet).
- **Your own keys:** *Settings ▸ Keyboard* gives each command another key: press its key, then the new
  one. A key that is taken is offered as a swap - Space too, for whoever wants it for the cursor; Esc, Enter, the arrows, the digits, Ctrl+K and ? never change. Three ready sets
  (*Signal Viewer*, *Like MATLAB's SDI*, *Left hand*) and *All keys back to the set's*. The menus and tips say the key there is now;
  this guide says the default.

![Settings ▸ Keyboard: three ready sets, and each command with its key](images/89_keys.png)

- **Help → Keyboard shortcuts** (?) lists every key and mouse gesture. The ones used most, on any keyboard
  layout (a Hebrew layout presses the same keys):

    | Key | What it does |
    |---|---|
    | Space · R | Fit the view: all the data again (the map and 3D: everything in view). |
    | Y · T | Fit the values axis only · the time axis only |
    | + / − | Zoom the time axis in / out, around the cursor or the middle |
    | Ctrl+← → | Move the time window earlier / later |
    | Backspace | The previous zoom |
    | C · D | The cursor on / off · two cursors |
    | ← → (Shift: ×10) | The cursor to the next / previous recorded sample |
    | P · Home / End | Play / pause · the start / end of the recording |
    | N · Shift+N · ] / [ | A note at the cursor · on the time between two cursors · the next / previous event |
    | 1 – 9 · PgDn / PgUp | Select a plot by number · the next / previous plot |
    | M · L | One plot at a time · link the time axes |
    | Ctrl+B · I | Show / hide the Data panel · the Inspector |
    | Ctrl+K · Ctrl+O · Ctrl+S | Commands · open files · save the session |
    | Ctrl+PgUp / PgDn | The previous / next tab (Ctrl+Tab too in the app's own window) |
    | Ctrl+Plus / Minus / 0 | The text size, 100 % to 200 % |
    | Sweeps: Alt+1 – 4 · PgDn / PgUp · Ctrl+Enter · Space | The step · the step's next / previous view · the step's main button (Run 20 runs …) · the chart's zoom back to everything |

    Space presses a button that the keyboard reached (Tab); no key acts on the plots while a dialog or a menu is open.
- **A blank window**: an offline computer may have a Microsoft Edge WebView2 too old for the app (it
  needs version 87 or newer). The app then opens in a newer Edge or Chrome as a window of its own, or
  says what to install. A white or black window on a virtual machine / remote desktop / old graphics
  driver: start **Signal Viewer (safe graphics)**. *Help → About* shows which engine draws the app.
- Windows warns about an unknown publisher on the first start: *More info → Run anyway*.
- macOS refuses to open it the first time: right-click → *Open*, or run
  `xattr -dr com.apple.quarantine SignalViewer` once.

## Start from an example

Each example is a short finished story that gathers one area's abilities ([the list](examples/index.md)).
The welcome screen shows six as cards with a picture of what each opens - a pump on a test bench, a flight log, a model
against its flight, *a fault in one of three flights*, a report and its template, and working assumptions in Sweeps;
**Help → Examples** lists all of them by area - first look; a model against its requirements and its reality; find what
went wrong; bytes, messages and buses; reports; many runs (Sweeps). The Sweeps ones open in the Sweeps area (see
*One parameter set for many systems* and *The smart-sweep demo*, the last step of the smart-sweep example); the others open their recordings with the view
that suits them. Then a line of two or three steps above the plots leads on: each says what is on screen and what
to do next, and its button does it - play the flight, see what Checks found, rank where the runs differ, align a
model with its flight, put the cursors around a fault and ask *What changed?*, and let the app write the report.
*Show the result* does every step left at once; the line's × closes it.

The workspaces you read and work in - Investigate while *What changed* is shown, Messages, Checks (with the ⤢ in its
head) and the Report - open as pages in the plots' place, all in one frame: the page's head, a column of what there is
(streams, conditions, the file's sections, the report's parts) and the thing worked on beside it. Anything they do
that needs the plots (a new tab, the cursor moved) brings the plots back with the panel beside them; ⤡ / ⤢ in the
head moves it beside the plots and back, remembered. The Inspector shows the plots' values, so it is not shown beside
a page and comes back with the plots.

## The first minute

A file opens on the **empty plot**, light: nothing is drawn, and nothing heavy is worked out until you ask. The empty
plot offers one row: **Map and full check** (a run with its navigation and control), the views that fit the file (at most
two), **Quick look** (every signal in a plot of its own), **Automatic report** and **All templates…**; several files
opened together are offered **Compare** first. Click one, or click signals in the list. What stands out in the
recording, its health check and *since the last one* come with the first of these: a view from that row, **Checks** or a
report (until then the app says nothing about them, not that all is well). The rule: what **you** put there (a checks
file beside the recording, limits on its signals) is judged at once; what the app searches for by itself comes when you
ask (a suggestion, Checks, Compare, Investigate, the report) - plotting a signal is not asking. Once something is plotted the suggestions move
to the file panel's *Templates*.

To open every file with a view instead: **Always open files with a view** under the row, or *Settings → Working → When a
file opens* – *Empty, with suggestions* (the default), *Only a view that fits*, *A view that fits, or a quick look*.
Examples, sessions and templates open drawn either way.

*Settings → Click places the cursor* makes the first click on a plot put the cursor there (C turns it on
and off either way). The status bar says when a plot is drawn reduced (lowest and highest per pixel) – hover
for the numbers.

## One parameter set for many systems, your program, the demo

Several systems that must share the same values: [One parameter set for many systems](common-gains.md). Your own program run
round after round, on this PC or on a farm: [Run your program round after round](launcher.md). See it converge in a minute:
[the smart-sweep demo](smart-sweep-demo.md).

## Closing with unsaved work

When the window closes and your plots changed since the session was last saved, Signal Viewer asks
*Save / Don't save / Cancel* (in a browser tab the browser asks in its own words). The work is kept for the
next start either way (autosave); this is about a session file. Undo back to what was saved counts as saved.
In Sweeps a study file (`.svstudy.json`: a program that runs, rounds, several tables) is not autosaved - its name and
the unsaved dot are in the same place in the top row (a click saves it), and closing asks about it too.
*Settings → Ask before closing with unsaved changes* turns it off.

**The command palette** (Ctrl+K): with nothing typed it lists your last 5 commands, then every command by group,
each with its shortcut.

## Where things are

The top row's *File ▾* holds what is done with files (and, in Sweeps, with the study); Settings the choices made
once (language, theme, text size, defaults). The plot bar keeps what you use with the plots: layout, link the time
axes, zoom, the cursors, and the Inspector's switch at its end; rarer things (the previous zoom, link the value axes, restyle
the lines) are in its ⋯ menu; clearing is *File ▾ ▸ Clear*. The Report's head: Write / Both / Preview (a written report - from an example, a session, a ready report - opens
in *Preview*, to be read; *Write* or *Both* is its editor, and stays as you left it), one save control: *Save as HTML*, every other format in
*PDF, Word… ▾* beside it, the report's options in its ⚙. *Create signals* starts with *Made from* - one list. The keyboard shortcuts are in Help and on
the ? key, with a filter (type *note* to find N). Help → *Tour* shows the 30-second tour again.

**Finding a thing you have not met yet.** Ctrl+K finds commands by what you want to do, not only by their names, in
English and Hebrew: *difference*, *average*, *remove line*, *rename file*, *spectrum* - the commands come first,
then the signals. A command that needs something you have not done yet (two lines selected, a cursor span, two
recordings) is listed greyed with what it needs; choosing it says so. *Help ▸ What can it do? · How do I…? · What's new* is one row of three tabs: *How do I…?* lists about thirty tasks
step by step, each with *Do it* (the same tasks are rows in Ctrl+K), *What's new* the changes of each
version (it opens by itself once after an update; *Updated to X* links to it), and the user guide (F1) has a search
box. With two lines or more selected (Ctrl+click the legend chips or the signal list) the plot bar shows
*N lines selected · A − B · Operations ▾ · ×* - the same operations as the right-click. A menu row that cannot be
used says why next to it. A note is said once when something you knew has moved, and before the map fetches a real
photo; *Settings → Show the tips again* brings them back.

**The menus.** Every right-click menu is a few groups with headings and at most a dozen rows; the rest is one hover
away (a row with › opens its own list). A **line's chip**: *Find ▸* (above / below a value, rises, changes, missing
values), *This line* (*Properties…*, *Display ▸* - state lane, right axis, X axis, highlight), *Place* (*Move to ▸*,
*Copy to ▸*, *Add the same signal from ▸*) and *Change* (*Change or create ▸*, *Remove*; with several lines selected,
*Remove the N selected* and their operations first). A **plot's ⋯** (and its right-click): what to do with the span
between the cursors, then *View ▸* (previous zoom, Show all, axis limits, legend, highlight), *Its lines ▸* (error, a
recording's lines, *B instead of A*, *Remove all lines (keep the plot)*), *This plot ▸* (rename, caption, move, copy,
add an empty plot, *Size in the grid*), *Save / export / share ▸* (*Copy image*, the report, Confluence, every export)
and *Remove this plot*. The **span** (two cursors, right-click between them): *Note*, *What changed?*, *Where else does it look like this?*,
*Analyse the span ▸* (spectrum, histogram, X-Y, step-response numbers, zoom, *Compare the recordings between the
cursors*). A **file**: *Recording* (rename, tag, description), *Time and order ▸* (time axis, align, who is A), what was
found in it, *Quality and work*, *Close this file*. A **signal row**: *Plot*, *Compare*, *Change*, *Add to a group ▸*, *Read between samples as ▸*; rows
ticked together have *Operations ▾* under them. Every row is also a command in Ctrl+K.

![A line's chip right-clicked: the groups Find, This line, Place and Change with their headings, Find ▸ open beside it](images/79_chip_menu.png)

![Ctrl+K, "difference" typed with nothing selected yet: the commands first, greyed with what they need, then the others](images/77_ctrl_k_commands.png)

![Two lines selected: the plot bar shows 2 lines selected · Speed − Throttle · Operations ▾, its menu open](images/74_selection_bar.png)

![Help ▸ What can it do? · How do I…? · What's new, the How do I…? tab: about thirty tasks, each with Do it](images/78_how_do_i.png)

## Updates

The first start asks how to look for new versions - in a folder (the default, e.g. your lab's network share), in a
folder and online, or not at all; a newer version is then offered in a small notice (*Update now*, *Later*, *Skip
this version*). Nothing is copied, downloaded or installed before *Update now*. The version is beside the app's name
in the top row; a click opens Settings ▸ Updates, where the choice can be changed at any time. *Help → Updates* has
the whole story, also for a lab's computers (on the site: [Install ▸ Updates](install.md#updates)).

![A newer version offered in the notice (Update now, Later, Skip this version) beside Settings ▸ Updates: the version, the kind of installation, the folder, Check now](images/73_updates.png)
