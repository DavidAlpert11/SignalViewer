---
description: "The Signal Viewer user guide: open recordings, plot and read signals, compare runs, check limits, map and 3D, sweeps and reports - step by step."
---

# Signal Viewer – user guide

Signal Viewer is a workbench for analysing and validating any time-series data – flight, vehicle and
bench tests, simulation output, ROS 2 and CAN recordings – as plots you can zoom, measure, check and
compare. Everything runs on your computer; nothing is sent anywhere.

## 1. Start

- **Windows:** install `SignalViewer-Setup-X.Y.Z.exe` (for you only, no administrator rights), or
  extract the portable `.zip` and double-click *Signal Viewer.bat*.
- **Linux / macOS:** extract the `-portable.7z` and run `SignalViewer/SignalViewer`.
- The first screen offers **examples** (a pump on a test bench, a flight log, a model against its flight, a fault to
  find, a report, a tuning and its working assumptions in Sweeps…); *Help → Examples* has every example, by area ([the examples](examples/index.md)).
  One click opens one ready to look at – the quickest way to learn the app.
- Beside them, **What can it do?** – every ability by task: what it does, where it lives in the app and *Show me*
  (its example). The same from the first row of *Help*, and Ctrl+K finds each ability by its words.
- Under them: one line into **Sweeps** (many runs as one table – *I have results*, *Run from the app*, and *Continue*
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
- **Join?** - when the offer was closed, a small *Join?* chip stays on those files' rows. A click joins them.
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

- **Top:** one row - the work areas as one switch (*Recordings* - your files and plots, *Sweeps* - a run
  envelope's results table), Ctrl+K, then the area's own: **File ▾** (open files, a session, recent files; save the
  session, *Replace the input files…*, export a recording, the live links), then once files are open **Refresh**,
  **Clear ▾** and *Live*, undo / redo -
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
  is the earth with its terrain; its bar has the camera *Free · On the object* (the object chosen beside it),
  + / − / fit, *Relation* (the relation box shown or hidden), and its extras (a third object, data,
  events, measure, its own time). The mouse's position is shown in a corner: latitude, longitude, the ground
  height there and the distance / bearing from the reference. Where the computer cannot draw 3D (remote desktops, some virtual machines) the Map is drawn flat
  and says so in one quiet line.
- **Right-click a legend chip** for its options: second value axis, show as states, move, remove… The same menu is
  the chip's **▾** - faint on the active plot's chips, whole when you point at a chip or select it (Tab reaches it,
  Enter opens it).
  A chip with **ƒ** is a changed signal - hover it for the steps; its right-click edits the change (section 8).
- **Colours:** with lines of **one recording** in a plot, a line is coloured **by the signal's name** - the first time
  a name is plotted it takes the next colour, and from then on it has that colour in every plot and tab, whichever
  recording it comes from: run A's `Roll` and run B's `Roll` in two plots look the same. With lines of **two or more
  recordings** in one plot, each line has **its recording's colour** and each signal **a line style** (solid, dotted,
  dash-dot, long dash…, in the order the names came; dashed stays the setpoint's). The legend's swatch shows the
  style. When a plot changes rule (a second recording's line joins it, or the last one leaves) its lines recolour at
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
  around something odd and right-click the plot (or its ⋯) -> **Find similar**: the condition is written
  for you, with the count as you change it. Click a condition's name (or press `]` / `[`) to step
  through its stretches; the one in focus is shaded, the others are thin strips along the top.
- **The stretches of a condition** (click its name): a table of them under the list (sort, click to go
  there), **Together in a new tab** - all of them on top of each other from their start, end or peak -
  and **What differs inside**: the signals that are most different inside the stretches than outside.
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
- **Runs matrix** (button under the conditions): every open run against every condition, with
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
- **The Map's camera** is *Free* (move it yourself) or *On the object*: the camera stays on the object as the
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
  relation box). On a computer without graphics acceleration the sky, shadows and surfaces stay off.
- **▶ Story** (the Map's bar, and beside Play in a live HTML page): the flight tells itself - the time runs
  and stops at each moment that matters, the camera flies to the object, a card says what happened. ◀ ▶ step
  through the moments, Esc ends it, a click on the card stays there.
- **The trail** (a row under the time slider, for every map of the tab, 2D and 3D, always there - as in Tacview): drag
  the *Trail* slider - left, the object alone; between, the last seconds; right, from the start up to the object. The
  seconds can be typed beside it and *The rest faint* draws the whole track behind. **Whole track** beside the slider
  (pressed to begin with) draws all of each track; moving the slider leaves it. The trail goes into the report: a
  picture draws only the trail set, and the HTML report's map and 3D pages have the same row under their time slider.
- **Where it would land if it fell now** (the map plot's ⋯ menu): the track's shadow - for every moment, where a ballistic fall
  (no lift, no thrust) that began then would reach the ground, an impact point on the map that moves with the time. With
  several tracks it asks which objects (a box per object). *End to end* draws the whole fall by itself when a recording
  ends in the air. See [Maps](maps-and-3d.md#to-the-ground).
- **Attitudes in one place:** the plot type *Attitude* (or the map plot's ⋯ menu ▸ *Attitudes in one place*) draws every object at
  one centre, each as its own kind (aircraft, UAV, multirotor, missile, ship, vehicle), turned only by its roll / pitch /
  yaw, so differences are seen at a glance; opened on its own, **Use the map's objects (N)** beside *+ Add an object*
  brings the map's objects. **Objects of all N files** beside *+ Object* adds every open file's objects at once.
- **Settings → Map and objects** (for new things only - a session already open does not change): the icon
  a new object gets by its class (truth, navigation, receiver, other), the camera of a new Map, *Always
  flat* (the light drawing), the relation box and names shown or hidden, the track's width, the model size,
  m / km or ft / NM, coordinates as decimal degrees, degrees-minutes-seconds or MGRS, the folder of your
  elevation files, the export rate for Tacview / KML and the Story's length. *Reset this group* restores them.
- **Moving the map:** drag it (a quick drag glides on), zoom with the wheel or **+ / −** in its corner,
  **Fit everything** (or a double-click) shows every track, **Follow ▾** keeps an object in the middle -
  dragging while following moves the map around it, *Back to following* centres it again. Click the map
  and the keys work on it: arrows move it, + / − zoom, F follows, 0 fits everything (Shift+←/→ still
  step the cursor). *Settings → Camera following an object*: *Smooth* (default) eases after the object,
  so a noisy position does not shake the view; *Exact* stays right on it.
  Drawn flat, On the object has the **N** button: the map turns with the object (its heading up) and back
  north again. A line at the bottom says what the
  mouse does.
- **The map's background:** the *Map* button in the corner of every map (2D and 3D) shows each background
  as a picture of the place on screen - *Offline* (the default, shipped with the app), the online maps
  marked ☁ (*Satellite*, *Satellite + roads*, the street and topographic maps; greyed out with the reason
  when *Settings → Never use the network* is on), *Borders* (country borders and names over the map, flat and 3D, with
  no internet too) and **My maps**. Opening the picker downloads nothing.
  - **Add a map…** takes a raster **MBTiles** file (fully offline) or your organisation's tile server
    (XYZ / TMS, for example on the local network); it is used like any background in 2D, 3D and exports.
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
- **The rings - the reference and the compared object:** with two objects or more on a map, one is the
  *reference* (a solid ring; also called the primary) and one is *compared with* it (a dashed ring; the
  secondary) - by default the truth and the first navigation solution. The relation box, the
  comparisons and the errors are measured from the reference. Point at a ring to read this; the chips
  above the map carry the same ring marks. **Choose them in the box's first line**: *Reference*,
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
  icon is drawn as an outline and its chip shows ≈.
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
  MATLAB's Simulation Data Inspector; *Settings → Space does* gives Space back to the cursor.)
- **D** adds a second cursor: each line's chip shows how much it changed between the two (**Δ**,
  cursor 2 − cursor 1), and the Inspector shows the difference and the statistics between them (min,
  max, mean, RMS, std, peak-to-peak - of the active plot or, with *All plots*, of every plot, each under its title),
  and **1/ΔT** in Hz beside ΔT. A typed T1 / T2 is brought into view. Min and max are links: a click puts the
  cursor where it happened. The ⧉ beside *All plots* copies the cursor table (T1 / T2 / Δ / slope per line), the one
  beside the statistics copies them with the times of the min and the max.
- **Find ▸** on a line (right-click its chip): *Above* / *Below* the value at the cursor, *Its rises* / *Its falls*
  (a state: *Each change*), *Missing values (NaN / gaps)* - each a condition, looked for on all the data; the view goes
  to its first stretch and `]` / `[` step through the rest. *Largest* / *Smallest in view* put the cursor on the extreme.
- **Go to a time:** type it in Ctrl+K (`12.5`, `12.5s`, `1:02.5`; on a recording with a clock's time, its time of day
  `10:42:07`) and choose *Go to t = …*.
- Put the cursor on a moment and press **N** to write a note there; with two cursors the note covers
  the time between them (shaded). Notes show on every time plot and in the report; `]` / `[` step through them with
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
  Each one is on or off by itself. *Files: every file ▾* under them chooses the files they act on; a made signal's *Make also for ▸*
  makes it for one file, chosen files or every file ([Work that repeats on your other files](two-runs.md#work-that-repeats-on-your-other-files)).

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
the direction, rotate a vector, compose two attitudes).
A result reads by what it is ("q → Euler 3-2-1 · roll", "A × B · x"); its name (`q_euler321.roll`) is the one
formulas use, shown beside it in the formula editor and found by Ctrl+K as well.

The conventions: Hamilton quaternions, scalar first (w, x, y, z) - as ArduPilot and PX4 log them;
the rotation turns the body into the reference (NED), v_ref = R · v_body; Euler angles are turned from
the reference to the body in the order written ("321": yaw, then pitch, then roll). When the names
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
- **Clear** (*Clear ▾* in the top row): this tab's plots, the other tabs, all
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

**Requirements, not only limits.** A checks file beside the recording (`<name>.checks.json`, or `checks.json` in
its folder) holds ranges and requirements of other kinds - `settle` (in a band by a time), `overshoot` (% of the
step), `rise` (10 → 90 %), `sserror`, `rate`, `track` (within a tolerance of a reference signal) and `order` (one
moment before another). Checks shows the same verdict as `signalviewer-cli check` in CI, each failure with what was
measured and a click to its moment. *A simulation against its requirements* (Help → Examples) is a Simulink servo and an HDF5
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

**Live** (the top bar, beside undo, once a file is open; the links - MAVLink, a serial port, UDP / TCP - in *File ▾ → Live links and settings…*: one form - what the messages are (bytes, NMEA, MAVLink, a structure file) and the connection; a running link shows as a pill beside Live, with its recording's file and *Show in folder*) follows files that are still being written – a CSV growing, a MATLAB file saved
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

## 13. Sweeps: which parameters hold

**Sweeps** (the top bar, next to *Recordings*) is for the results of a sweep: a table with a
row per run – the parameters you choose, the scenarios you don't (wind, payload, seed), and the
outputs. It answers *which parameter sets hold in every scenario, and which of them is best?* Try
the examples under *Help → Examples → Many runs (Sweeps)*: a drone's roll controller swept over wind, payload and gusts.

Four steps, left to right:

1. **Data** – every table you load is listed apart in *Tables in this study*: tick, show (as rows or
   as lines - the wheel zooms, a click on a line shows that run), export (CSV, or HTML with its
   parallel plot as you left it) or close. **Merge** makes a new table from the ticked ones - the
   rows one under the other, or side by side on key columns (join) - with a source column if you
   want it; the tables merged stay. The tables' column on the left (only in Data; drag its edge to
   widen it) chooses the table the next steps work on, and *Remove from the study* (×, with Undo) takes
   one out (see *Studies* below).
   **A table with empty columns or rows.** A column with no value in any run (a header with nothing under
   it, stray commas at the end of the lines) is kept, gets no role (*Not used* - in Columns its row reads
   *empty*) and is said once when the table opens, with *Hide them* (Data shows *Show them* afterwards). A
   column with no header is named by its place (*column 5*) in CSV, Excel and Parquet alike; rows whose
   every cell is empty are skipped and counted in a notice. Rows that end with a comma the header does not
   have are read under their own names; when values stand past the last name the file is refused, with the
   line - nothing is shifted silently.
2. **Columns and goal** – one table, a row per column: its **Role** (one list: parameter, option to
   compare, output, scenario - what you don't choose: wind, payload -, working assumption, Monte Carlo seed,
   identifier - a run id or a recording -, not used), its values, and what you ask of it: *at least* /
   *at most* (`roll_error_deg` at most 5 - an output in every scenario, judged by the worst case) and
   what to optimize (the least `energy_wh`). Optimize two or more (the least energy *and* the least roll
   error) and a **Weight** column shows, with each one's share in %; under the table choose how the sets
   are ranked - the weighted score or the Pareto front - and **Show the Pareto front** for the trade-off,
   the balanced set starred. Ctrl / Shift-click choose several rows and set them together (a value, or a
   % of each one's range). The count and the best set follow each change; what blocks is said under the
   table. Above the table: undo, redo, *Reset to guessed roles*, *Template ▾* (save to a JSON file to
   share, load - it says what matched) and the study's numbers. Beside it: the goals (Goal 1, 2… as tabs,
   compared under the table), how many sets hold, *Judge each set by*, and folds - each scenario's values
   (search, *+N more*, a range), new columns made from others (the formula completes names and shows the
   first run's value) and *More on the goal* (conditions of other forms, robustness). *Split results by
   this* on a scenario studies its values apart (below).
3. **Results** – *Show: Holds ▾* (all, those that hold, those that fail, a group) for the table, the
   lines and the export; the parameter sets and every run as lines (*All runs* adds each scenario as an
   axis, after the parameters - how the runs spread over every scenario; drag on an axis to keep a range,
   as in HiPlot; Keep, Exclude, undo; zoom), *Why it fails* for any set, **Charts** (as many as you
   like, each exported as PNG or HTML, in the report or not) and **Decide**.
   The side panel's folded **journal** decides what the report tells of the process (the final story or
   everything, a line hidden, where the analysis starts); *File ▾ → Report…* puts the whole process into the
   report document as `[[sweep NAME]]` (the table by its name: several tables, and the recordings' plots, in one
   report) - **Report** in the top row shows it, saved there as HTML, PDF or Word, and
   pressing it again comes back to Sweeps. Its *Ready reports* add *Sweeps report* (and the
   *Automatic report* of the recordings has the tuning in it) - templates you keep as your own for the next round (Help → Examples → *a report and its template*). *File ▾ → Clear ▸* empties the charts and lists, the
   goal, the whole study, or closes every study.
4. **Next runs** – where to run more (the budget shared equally, in proportion or by hand) and the
   re-run list you collect; in a study run from the app, the next round (see *Studies* below).

   **A big table.** The plot draws every run as a line up to *Settings → Sweeps: most lines to draw*
   (200,000 unless you change it); above that every run is still in the picture - where many runs pass
   a shade, the rare ones (the outliers) as their own lines - or, if you choose so in Settings, a
   sample, said under the plot. The count, *Keep*, *Exclude*, a group saved from the brush, *Export
   shown* and the Charts always use every run.

**Split by a scenario.** With *Split results by this* on, say, payload, the results show *All
together* or one payload at a time: for one value a set must hold in every combination of the other
scenarios with it (the same goal). *Best set per value* puts them side by side; *A group of each
value* colours the sets that hold for each. A set added to the re-run list then runs with that
value only.

**Decide: three offers, what each costs, the decision needed.** Say the parameters are chosen for one payload, but the
same tuning will fly with the others. *Results ▸ Decide* opens on the answer: **three offers** side by side - the
*best result* for the planned case (with its risk in the others), the *compromise* ★ (the best trade between the plan
and the rest - recommended) and the *safest* (holds in every case, at a price in performance); one card when two are
the same setting - each with what it gives if the plan is right and what it costs if not; then the *decision needed*,
the main picture (the trade-off when a setting holds in every case, else *what it would take*: how far each limit must
move, with *Apply*), *Tune for…* each case and all options at a glance; the engineers' detail folded. It is the same
view as the saved page and the Report. *The report shows* the decision alone or *with the engineers' appendix*.
Behind it: choose the column (a scenario) - for each of its values the best set that holds is chosen on that value's
runs alone, then that set is looked up at every other value. You see, per choice, where it still holds and
where it fails (with the condition that fails), which condition limits it at each value (the smallest margin,
as a share of its limit), and how much worse its goal is than each value's own best; *the robust choice* is
the set that holds at every value with the best worst case. *Choose a set for* picks the values, *Best sets
per value* follows the best k of each (a flat optimum), and *The report shows* the parts you want. *Save the
report…* writes a page, PDF, Word, Markdown or the numbers as CSV; *Put in the report* carries it into the
report document with the rest of the answer. The example *a tuning and its working assumptions* (Help ▸
Examples ▸ Many runs; its payload column alone is `payload_transfer.csv`) opens on it. From the command line: `signalviewer-cli sweep-across results.csv --question
study.svsweep --out across.html`.

**A parameter's options: a choice, not a guess.** Often the question is a parameter you hesitate to choose - a
filter's frequency, a controller type - and you want the best of the other parameters for each option. Choose it
under *Parameters - compare the options* in the same list: each option is studied on its own runs, and you see the
best option, **what else changes with it** (kd 0.12 with one, 0.2 with another), each option's best set scenario by
scenario with its **price** against the best option, the condition that limits it and its margin, the next best sets
(*Best sets per option*), and where no set holds - the closest one and what it breaks. Nothing is run at the other
options and there is no robust choice: the option is picked, not guessed. The report has the same part
(`[[sweep across options]]`). *Split results by this* (a scenario's card in *Columns and goal*) stays the way to look at
one scenario value at a time.

**Working assumptions: several columns at once.** When the parameters are chosen for a planned mission - a payload,
a wind forecast, an air temperature - each of them may turn out otherwise. Mark them *Working assumption* in the
*Columns and goal* step (they are scenarios too: a set must still hold across the other scenarios, such as gusts), and *Results ▸
Decide* studies every combination of their values the table has, each as one value (*2 / 6 / 20*): the set chosen for
one combination, run at all the others. *Combinations* takes every combination or pairs the values **by index** (the
first of each together, the second...); untick a combination to leave it out (one that cannot happen - greyed: the
table has no runs for it). *From the most likely to the least* orders each assumption's values (‹ ›): the values and
combinations are then studied, drawn and listed in that order - the most likely combination first, then those one
step from it. *The goal at every value* draws what the goal gets at each value or combination: a grey band from
the worst to the best set that holds there, that value's best, and each chosen set's own goal on it. *Each working
assumption alone wrong* takes each chosen set and the combinations that differ
from its own in one assumption only: in how many it still holds and the largest loss there - the assumption that costs
most when it is wrong is the one to pin down first. The work runs in the background (the bar and *Stop*), so a big
table does not hold the app. The example *a tuning and its working assumptions* (Help ▸ Examples ▸ Many runs) opens on it; from the
command line `--column` once per assumption (`--pairing index`, `--drop 3,12,40`, `--order payload_kg=2,1,3`).

*The price of a value other than planned, scenario by scenario.* Two charts show what a worst case hides. The
first: the column's values along the bottom, and at each one a violin per chosen set (its colour - the value it
was chosen for, in the legend) of its goal in each scenario, every run a dot; the short dashed line is the worst
case of that value's own best set, so the gap to it is what you pay for flying a set chosen for another value
(a red outline and ✗ where the set breaks a condition there). The second: one chart per condition, the same
violins of the condition's own value against its limit (the dashed red line) - the runs past it in red with
their count (*2/6*), and ▲ over the condition that limits the set at that value. Then *each chosen set, run by
run*: a parallel plot per set - every run at every value through the column, the scenarios, the conditions (the
limit marked, past it shaded) and the goal, on the same axes for every set; *Colour by* picks the colour (the goal,
the set's *rank at that value*, or any output or scenario). *The report's words* (below) puts your own words over
any heading or note of the report; with the rest of these settings they are kept in the study and its template,
so the next table gets the same report. In the saved page (`.html`) the parallel plots are live: *Colour by*, the
sets to show, and a drag along any axis keeps only the runs in that range on every plot (a click on the axis
clears it). *All the sets in one plot* (under *Show*) adds every parameter set's runs, the chosen ones bold, with the
parameters as the first axes: keep a weight, a scenario or a condition's good side, and see which parameter values
are left (*n of N parameter sets have a run kept*) - how robust the choice is.

*Put in the report* puts the study into the one report document (*Report*, at the top beside the areas) as your
own text: its headings and notes are words you edit there like any other, and each chart and table is a live
`[[sweep across violins]]`, `[[sweep across parallel]]`, ... (also `summary`, `constraints`, `goal`, `matrix`,
`margins`, `sets`, `values`; `[[sweep across]]` for all of it) made again from the table open in Sweeps. The report of the example is
in the repository, `examples/sweeps/payload_transfer_report.html`, with how it is made
(`examples/sweeps/payload_transfer_README.md`).

**One report: the decision first.** *Save the report…* as a page (`.html`) and *Put in the report* make the same
report - the page is the one the Report writes for the study's text. Its first part, the decision, is live on the page
for whoever has to choose, and every chart and table follows: the question in one sentence; the recommendation in plain words with one line per case; the *decision
needed* - accept a named limit broken by so much in a named case, take the setting that works in every case, or
loosen named limits (*Apply* shows the result at once); **choose between the best** - a chart of every candidate
setting (the best 3 of each case, the safest, the balanced): across, what it gives up in the planned case; up, the most
it loses in the others; red, where it breaks a limit; the line joins the settings nothing beats in both, ★ the best
trade, said in words ("the #4 setting for payload 1 gives up 3.3 % there and loses at most 1.5 % elsewhere, while the
best for it breaks a limit in 2 other cases"); a click shows that setting below; *Tune for…* each case, with the goal and every limit as
violins (every run a dot) and the critical limit named; all options at a glance; and, folded, the engineers' detail
(the limits, each case alone, side by side, the plan, greedy / balanced / safest, loosen the limits, every set, a
decision record). A loss is always against the best possible in that case, so a case that is hard for every setting
does not decide alone. *Present* shows it as 10 slides (arrows, space, Esc to end). The page works offline: any change
on it is answered there, and the first answer is checked against the app's. *Put in the report* brings the same report
into the Report (the one at the top) as your own text to edit - the decision first (`[[sweep across decision]]`), then
each part; PDF and Word carry it as words and tables. Example: `examples/sweeps/mission_assumptions_report.html`.

![The decision page: the offers (best result, compromise ★, safest), the decision needed and what it would take](images/60_decision_page.png)

Ctrl+Z undoes any step, the study is kept when the app closes, and *File ▾* saves it or makes a
template for the next table. In CI: `signalviewer-cli sweep results.csv --question study.svsweep`.

**Studies: many tables, the next runs, the loop.** *File ▾* holds *New study…*, a table, a folder and
*Open a saved study* (a table's `.svsweep` or a study file, `.svstudy.json`). *New study…* asks how to
begin:

- **I have results** – load a table of runs; the roles are guessed from its columns and fill the study's
  set-up (parameters and their ranges, scenarios, outputs), and the answer shows at once.
- **Start from nothing** – the study's set-up: only what varies (values or ranges, steps, how many values in the
  first round), the scenarios and how to run (the command for one run on this PC, a wrapper, or your farm's
  launcher). No outputs and no goal: **Run round 1** runs that grid, and its results – even one row – open
  as a regular table in Data; Columns and goal (already filled: what varies, the scenarios, every other
  number an output) and Results follow as for any table. Each next round is aimed by the results.
  **The columns are typed as in a spreadsheet**: the table ends with an empty row - type a name, *Enter*, its values,
  *Enter*, the next name. A row stays where you made it, whatever role you give it; *Alt+↑* / *Alt+↓* (or the arrows at
  the row's end) move it, and `{{param_pairs}}` sends the inputs in the order you see. Lines copied from Excel are
  pasted into the empty row, all at once: `name<Tab>values`, `name, values` or `name = values`, with a role
  (`scenario`, `output`…) when it is not a parameter; a name already there is updated. A scenario with no values is
  marked - it is not sent - and a parameter with none stops the round; *Next runs* names them.

Every study goes through the same four steps: **1 Data · 2 Columns and goal · 3 Results · 4 Next runs**
(a table of recordings has three: Data · Measures and limits · Results).
**Data** holds the runs: on the left *Set-up* (*Columns and goal*: what varies, the scenarios, how to run; how many of the
three are filled) and the study's tables – the layers of runs: each table, the tables merged into it and
each round the loop has run (new ones marked); a click shows its data. *About this study*
explains a demo. When the study has two systems (tables) or more, **Results** has a tab *All systems
together* – the values that hold for all of them. **Next runs** is the one place for the next parameter
sets: the sets proposed from the results so far (export them to run outside the app) and *Run from the
app* – three cards (the program, the command, the results), the round's bar, and a table of the runs about to be sent,
which you can change by hand, with the real command of the selected run under it
([how](launcher.md#the-runs-about-to-be-sent)). It says what is still missing, **The goal of the loop** (the loop ranks the
sets, so it needs a goal: a limit or what to optimise in *Columns and goal*; several outputs with weights are one
score the next rounds go by - [Run from the app](launcher.md#several-outputs-with-weights)), **Run N runs**, *Try one run*, *Only
write the files* (for a launcher of your own), *Run until a stop condition* and *Stop*, its
progress and how it converges. *File ▾ → Clear ▸ → Everything* closes the tables and the study file (the notice's Undo
opens them again).
Finished rounds come back as new tables in Data. *File ▾* saves the study (undo / redo beside it in the top row), and
*Report…* puts the study (its set-up, shared answer and rounds) into the report document as `[[sweep]]`. One Ctrl+Z undoes the last change anywhere
in Sweeps.

The open tables are pills in the top row, beside the area names (a click shows one, its × closes it). A round
stays marked *new* until you open it. A study table opened from Data *is* that table: change its goal in
*Columns and goal* and the study's table changes too – the systems together rank with it, and one Ctrl+Z takes
both back. A single table opened with *I have results* is saved as its own `.svsweep`.

## 14. When something goes wrong

- **Help → Copy error details** copies the version, the system and the end of the log; paste it
  into your report. Nothing is sent automatically.
- **Help → Report a problem…** copies the same details and opens the bug report form on GitHub in
  your browser - paste them there.
- **Help → Updates → Newer versions (Releases page)…** opens the project's Releases page in your browser and says the version
  you have (the app itself never checks the internet).
- **Help → Keyboard shortcuts** (?) lists every key and mouse gesture. The ones used most, on any keyboard
  layout (a Hebrew layout presses the same keys):

    | Key | What it does |
    |---|---|
    | Space · R | Fit the view: all the data again (the map and 3D: everything in view). *Settings → Space does* can give Space back to the cursor |
    | Y · T | Fit the values axis only · the time axis only |
    | + / − | Zoom the time axis in / out, around the cursor or the middle |
    | Ctrl+← → | Move the time window earlier / later |
    | Backspace | The previous zoom |
    | C · D | The cursor on / off · two cursors |
    | ← → (Shift: ×10) | The cursor to the next / previous recorded sample |
    | P · Home / End | Play / pause · the start / end of the recording |
    | N · ] / [ | A note at the cursor · the next / previous event |
    | 1 – 9 · PgDn / PgUp | Select a plot by number · the next / previous plot |
    | M · L | One plot at a time · link the time axes |
    | Ctrl+B · I | Show / hide the Data panel · the Inspector |
    | Ctrl+K · Ctrl+O · Ctrl+S | Commands · open files · save the session |
    | Ctrl+PgUp / PgDn | The previous / next tab (Ctrl+Tab too in the app's own window) |
    | Ctrl+Plus / Minus / 0 | The text size, 100 % to 200 % |
    | Sweeps: 1 – 4 · PgDn / PgUp · Ctrl+Enter · Space | The step · the step's next / previous view · the step's main button (Run round …) · the chart's zoom back to everything |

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

Open a file and the empty plot offers the views that fit it – *Quick look* (every signal in a plot of its own),
*Command and response*, *Actuator effort and saturation*, *Frequency content*, *Many runs as an envelope* (three or
more files) – and the templates that match its signals (the flight logs' under *Flight logs*); click one, or click signals in the list. Once something is plotted the
suggestions move to the file panel's *Templates*. The start card says what to do next: compare
the files you opened together, look at a log's findings, or judge the run against a reference one.
*Settings → Click places the cursor* makes the first click on a plot put the cursor there (C turns it on
and off either way). The status bar says when a plot is drawn reduced (lowest and highest per pixel) – hover
for the numbers.

## One parameter set for many systems, the next runs, the farm, the demo

*Sweeps → File ▾ → New study…*: a study of one or several sweep tables, saved as a `.svstudy.json`
(section 13). The values ranked together, why a value fails, the next runs and *Run round N*
(in Next runs) are explained in
[One parameter set for many systems](common-gains.md) and [Launcher mode](launcher.md); the smart-sweep
example in [The smart-sweep demo](smart-sweep-demo.md).

## Closing with unsaved work

When the window closes and your plots changed since the session was last saved, Signal Viewer asks
*Save / Don't save / Cancel* (in a browser tab the browser asks in its own words). The work is kept for the
next start either way (autosave); this is about a session file. Undo back to what was saved counts as saved.
In Sweeps a study file (`.svstudy.json`: more than one table, a Set up, rounds) is not autosaved - its name and
the unsaved dot are in the same place in the top row (a click saves it), and closing asks about it too.
*Settings → Ask before closing with unsaved changes* turns it off.

**The command palette** (Ctrl+K): with nothing typed it lists your last 5 commands, then every command by group,
each with its shortcut.

## Where things are

The top row's *File ▾* holds what is done with files (and, in Sweeps, with the study); Settings the choices made
once (language, theme, text size, defaults). The plot bar keeps what you use with the plots: layout, link the time
axes, zoom, the cursors, and the Inspector's switch at its end; rarer things (the previous zoom, link the value axes, restyle
the lines) are in its ⋯ menu; clearing is *Clear ▾* in the top row. The Report's head: Write / Both / Preview, one save control: *Save as HTML*, every other format in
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
used says why next to it. Short tips appear once the first time you do something that has a next step (select two
lines, measure a span, open a second file); *Settings → Show the tips again* brings them back.

**The menus.** Every right-click menu is a few groups with headings and at most a dozen rows; the rest is one hover
away (a row with › opens its own list). A **line's chip**: *Find ▸* (above / below a value, rises, changes, missing
values), *This line* (*Properties…*, *Display ▸* - state lane, right axis, X axis, highlight), *Place* (*Move to ▸*,
*Copy to ▸*, *Add the same signal from ▸*) and *Change* (*Change or create ▸*, *Remove*; with several lines selected,
*Remove the N selected* and their operations first). A **plot's ⋯** (and its right-click): what to do with the span
between the cursors, then *View ▸* (previous zoom, Show all, axis limits, legend, highlight), *Its lines ▸* (error, a
recording's lines, *B instead of A*, *Remove all lines (keep the plot)*), *This plot ▸* (rename, caption, move, copy,
add an empty plot, *Size in the grid*), *Save / export / share ▸* (*Copy image*, the report, Confluence, every export)
and *Remove this plot*. The **span** (two cursors, right-click between them): *Note*, *Find similar*, *What changed?*,
*Analyse the span ▸* (spectrum, histogram, X-Y, step-response numbers, zoom, *Compare the recordings between the
cursors*). A **file**: *Recording* (rename, tag, description), *Time and order ▸* (time axis, align, who is A), what was
found in it, *Quality and work*, *Remove*. A **signal row**: *Plot*, *Compare*, *Change*, *Add to a group ▸*, *Read between samples as ▸*; rows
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
