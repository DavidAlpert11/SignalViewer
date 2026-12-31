<p align="center">
  <img src="assets/png/icon-128.png" width="88" alt="Signal Viewer icon">
</p>

<h1 align="center">Signal Viewer</h1>

<p align="center">
  <b>Find what went wrong. Prove what is right. Send the answer.</b><br>
  An offline workbench for engineers who analyse and validate time-series and measurement data –<br>
  test runs, simulation output, logs and parameter sweeps – on their own machine.
</p>

<p align="center">
  <a href="https://pypi.org/project/signalviewer/"><img alt="PyPI" src="https://img.shields.io/pypi/v/signalviewer?label=PyPI"></a>
  <img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-3776AB">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue"></a>
  <a href="https://davidalpert11.github.io/SignalViewer/"><img alt="Documentation" src="https://img.shields.io/badge/docs-site-0A7BBB"></a>
</p>

<p align="center">
  <a href="https://github.com/DavidAlpert11/SignalViewer/releases/latest"><b>Download</b></a> (Windows, Linux, macOS)
  &nbsp;·&nbsp; <a href="https://davidalpert11.github.io/SignalViewer/"><b>Documentation</b></a>
  &nbsp;·&nbsp; <a href="https://davidalpert11.github.io/SignalViewer/GUIDE.he/"><b>מדריך בעברית</b></a>
  &nbsp;·&nbsp; 🎬 <a href="docs/media/demo_simulation.mp4">90-second demo</a>
  &nbsp;·&nbsp; 📄 <a href="https://davidalpert11.github.io/SignalViewer/live/flight_report.html"><b>A live report</b></a> (no install)
</p>

```bash
pip install signalviewer && signalviewer        # the app, with its examples - nothing else to prepare
```

Or try the command line without installing anything for good ([uv](https://docs.astral.sh/uv/)) - the automatic
report of an example recording (a pump on a test bench, a Parquet file; then a flight log): what failed, when and by how much:

```bash
uvx --from signalviewer signalviewer-cli report --auto "$(uvx --from signalviewer signalviewer-cli examples bench | head -1)" --out report.html
uvx --from signalviewer signalviewer-cli report --auto "$(uvx --from signalviewer signalviewer-cli examples ardupilot | head -1)" --out flight.html
```

For AI agents (Claude, Cursor, Codex…): `signalviewer-cli mcp` is an MCP server, `signalviewer-cli guide` says how to
use it, every command answers `--json` - [AI agents](https://davidalpert11.github.io/SignalViewer/agents/).

<!-- mcp-name: io.github.DavidAlpert11/signalviewer -->

<p align="center">
  <img src="docs/images/00_hero.png" alt="A flight judged against its simulation: roll and pitch overlaid, the differences within a ±3° tolerance, the cursor on the worst moment, and Compare's verdict" width="100%">
</p>

**What only it does, at a glance:**

<table>
<tr>
<td width="33%" valign="top"><a href="docs/images/47_what_changed.gif"><img src="docs/images/47_what_changed.gif" alt="What changed? - the signals that moved, in time order, and who led whom"></a><br><b>What changed?</b><br>Two cursors around the moment: the signals that left their usual range, who moved first, who led whom. <a href="https://davidalpert11.github.io/SignalViewer/investigate-tutorial/">Tutorial</a></td>
<td width="33%" valign="top"><a href="docs/images/61_gnc_end_to_end.png"><img src="docs/images/61_gnc_end_to_end.png" alt="The Control tab with the stretches where a loop did not follow shaded, and the Events list"></a><br><b>Guidance, control, navigation</b><br>The chain laid out end to end; where a loop did not follow, or was not in control at all, marked by itself. <a href="https://davidalpert11.github.io/SignalViewer/naming/">Names</a></td>
<td width="33%" valign="top"><a href="docs/images/62_folder_table.png"><img src="docs/images/62_folder_table.png" alt="Ten flights of two copters as one table: vibration and battery per flight, two rows ticked"></a><br><b>A folder becomes a table</b><br>A row per recording, the same measures in each; tick rows and open them together. <a href="https://davidalpert11.github.io/SignalViewer/features/#sweeps">Features</a></td>
</tr>
<tr>
<td width="33%" valign="top"><a href="docs/images/60_decision_page.png"><img src="docs/images/60_decision_page.png" alt="The decision page: the recommended set, the decision needed and what it would take"></a><br><b>A decision, not a chart</b><br>A sweep across scenarios ends as the recommendation, the decision needed and its price. <a href="https://davidalpert11.github.io/SignalViewer/smart-sweep-demo/">Demo</a></td>
<td width="33%" valign="top"><a href="docs/images/56_messages_steps.png"><img src="docs/images/56_messages_steps.png" alt="The Messages panel: repeating byte patterns found and each message's fields coloured"></a><br><b>Bytes to signals</b><br>A raw link: the messages found by themselves, their fields named, decoded into a recording. <a href="https://davidalpert11.github.io/SignalViewer/messages/">Messages</a></td>
<td width="33%" valign="top"><a href="docs/images/57_report_latex.png"><img src="docs/images/57_report_latex.png" alt="A LaTeX report beside its PDF"></a><br><b>One file to send</b><br>A report from ready-made parts, or your own Markdown / LaTeX; HTML, PDF, Word, Overleaf, Confluence. <a href="https://davidalpert11.github.io/SignalViewer/reports/">Reports</a></td>
</tr>
</table>

## Why Signal Viewer

**From one run to a whole sweep, in one place, offline:** **1. a run** - open it, look, find what went wrong;
**2. runs** - a folder of recordings or simulations becomes one table, a row each, a click back to the recording;
**3. a sweep** - which combination is best, whether it is solid, and what to run next.

Made for test engineers (flight, vehicle, bench) and simulation engineers. It runs entirely on your machine: no
account, no cloud, no telemetry, no internet.

- **Any time-series data** – CSV, Parquet, HDF5, MATLAB / Simulink `.mat`, CAN + `.dbc`, ROS 2 `.mcap`, flight logs,
  or your own format through a short Python reader ([formats](#supported-formats)).
- **What changed?** – two cursors around the moment: the signals that left their usual range, in time order, and
  which one led which.
- **Where did two runs part?** – two runs of one system, one parameter changed: which signals came apart first, in what
  order, and what happened on the way; each question kept as a case in the session and the report
  ([two runs](docs/two-runs.md)).
- **Runs side by side** – different clocks and rates aligned, every shared signal ranked by how much it differs; a
  folder of runs measured file by file into one table, with the built-in measures or your own Python. With several
  recordings in a plot each keeps its colour and each signal its line style; files of one flight are joined into one
  recording; A − B, the differences in pairs and every automation (*On which recordings?*) work across them.
- **Work by hand** – *Find ▸* on a line (above a value, rises, changes, missing values), the span between the cursors
  as a spectrum, a histogram, X-Y or step-response numbers, vectors and attitudes (dot, cross, angle between, Euler ↔
  quaternion ↔ matrix, the attitude error through the quaternion), the delay between two signals and the frequency
  response A → B. Ctrl+K finds what you want to do in English or Hebrew, and *Help ▸ What can it do? · How do I…? ·
  What's new* (its *How do I…?* tab) answers about thirty tasks.
- **Pass / fail you can defend** – requirements (settling, overshoot, rise time, tracking, rate, order of events),
  limits per phase or mode, a golden run with tolerances, data quality: one verdict per file and per run, the same
  checks headless in CI.
- **It looks by itself** – values that are not numbers, oscillations, every commanded / measured pair, a flight log's
  health check and your own rules. A file opens drawn, with what stands out in one line: what, when and by how much; what
  is missing from the recording is said too.
- **The tenth recording** – a file opens saying what changed since the last one of its kind; a rig's history and a
  baseline from your good runs; a finding marked *not a problem* stays so; units in the names converted; whatever
  was guessed from the names corrected in one file beside the recording.
- **Guidance, control and navigation** – one click checks the chain end to end, each stage on its own: the 6-DOF, the
  model's data (aerodynamics, inertia, CG, thrust) for physical sense, sensors, navigation (also against its IMU alone),
  guidance loops and the path against its waypoints, control, servos and the mixer (round trip, signs, against the
  model), units across the chain and frequency sweeps (bandwidth, resonances, margins) – a tab per stage and a report
  with the final table, by the platform's profile. The report *Flight end to end* opens on the trajectory in 3D, draws
  the sensors and the navigation as vectors, and compares several flights; a simulation written in several files is
  joined into one recording.
- **Sweeps** – the best combination, whether it is solid, and what would change the decision: paste the command line that already works, say
  what changes from run to run, and the app runs your program round after round until the best stops changing. Results opens
  with the best, Data draws every combination, and a table of older results joins or is only compared. *Across a column*: the set chosen for one payload (or mission, or scenario) run at the others -
  where it still meets the limits, which limit stops it, what it costs scenario by scenario, the one set that fits them all - as
  a report ([an example](examples/sweeps/payload_transfer_README.md)); with several *working assumptions* (payload,
  wind, temperature) every combination of them, the most likely first, and which one costs most when it is wrong
  (the report's charts live: hover, zoom); and the report opens on
  the **decision** for a manager - the recommendation, the decision needed and its price, each case one click away,
  *Present* as slides, every chart below it, editable in the Report ([an example, live](https://davidalpert11.github.io/SignalViewer/live/sweeps-working-assumptions.html)).
- **Your program, round after round** – type the values as you say them (`20 to 80 step 5`) or as in MATLAB (`1:1:15, 18`), say
  what is good, and run - in parallel on this PC (every core but one by default), or the whole round to a wrapper or a
  farm; its values on its own command line (`-per {{run_index}} {{param_pairs}}`) or in a parameters file. The runs about to be
  sent are in sight, to change or export; the results, in files of any name, become one table, and a run that did not come back is
  said with its reason. The next round is the next of the values typed, chosen by the limits and the goal together, made by a genetic algorithm
  or by your own optimizer, until a stop condition; several goals give one best by their weights, or the whole Pareto front. It goes on with the app
  closed, waits for a time or for another study, and tells you when it ends. **Monte Carlo**: every set run with the same random seeds and judged over its samples, with a 95 %
  interval and "better than the runner-up" or "more samples needed". Design choices (PID or LQR, then filter A or B)
  are compared each at its own best tuning. Try *Sweeps → Examples: programs that run*: seventeen guided
  cases, one per choice, each with a checklist - then put your own program in.
- **Bytes to signals** – a link recorded byte by byte, or heard live on a serial port, UDP or TCP: the messages found
  by themselves and decoded into a recording; a channel's anomalies counted, each said to be the link's or the
  sniffer's; how many messages and how long each took, as histograms.
- **One file to send** – a report written for you from ready-made parts, or by you in Markdown or LaTeX: an offline
  HTML page that opens on its answer, PDF, Word, an Overleaf project, a presentation (slides or PowerPoint) made
  from the same text, or live on a Confluence page. One report holds the recordings and the
  Sweeps tables together; templates for a full flight / test, for Sweeps and for both are kept as your own.

Also: 3D maps, from above too, over the real terrain or a landscape drawn with no internet, with your own 3D file as a
place or as the vehicle; decoding templates, a screen that never waits behind an analysis, and
English and Hebrew (right to left) in light and dark themes.

## Where it fits

| You mostly… | Also used | What Signal Viewer adds |
|---|---|---|
| stream ROS topics live | PlotJuggler, Foxglove | recorded runs compared and judged, pass / fail in CI, offline reports |
| work in MATLAB / Simulink | Simulation Data Inspector | no licence; test data, logs and CAN beside the `.mat`; sweeps of runs |
| review one flight log online | UAV Log Viewer, PX4 Flight Review | offline, many runs side by side, a folder of logs at once, your own limits |

## Quick start

| | |
|---|---|
| **Windows** | `SignalViewer-Setup-X.Y.Z.exe` or the portable `.7z` (Windows 10 needs [7-Zip](https://www.7-zip.org) to open it) from the [latest release](https://github.com/DavidAlpert11/SignalViewer/releases/latest) – no administrator rights |
| **Linux / macOS** | the portable `.7z` from the [latest release](https://github.com/DavidAlpert11/SignalViewer/releases/latest) (macOS: Apple silicon), or Python below |
| **Python 3.9+** (64-bit) | `pip install signalviewer`, then `signalviewer` (the app) or `signalviewer-cli` (the command line) – [which Python](docs/install.md) |
| **From source** | `git clone`, `pip install -r requirements.txt`, `python run.py` – the first start builds the UI (Node.js LTS, about half a minute) |

Then pick an example: **every one, by area** (*Help → Examples*; six on the welcome screen). Each is a short finished
story with a known answer - it opens on a prepared layout in your language, a guide line of two or three steps
(each says what is on screen and its button does the next one), and a written report; then you try it on your own data.
First look (a flight log, a pump on a test bench) · a model against its requirements and its reality (a Simulink
servo, a model against its flight, guidance-control-navigation end to end, a bridge inspection, exterior ballistics) ·
find what went wrong (a known fault, an engine on a dyno: map, spectrum, spectrogram, envelope) · bytes, messages and
buses (a serial link, a GPS receiver's NMEA, a CAN bus with its DBC) · reports · many runs in Sweeps.
[All the examples](https://davidalpert11.github.io/SignalViewer/examples/)
The packages are not code-signed yet – [what to do the first time](docs/install.md#first-start-windows-and-macos-warnings).
**Updates:** the app finds a newer version in a folder you choose (e.g. your lab's network share, where the release's
file is simply copied) and installs itself when you say so - installed or portable, on Windows, Linux and macOS - putting
the old version back if anything fails; looking online too is your choice, off by default
([updates](docs/install.md#updates); looking after a lab's computers: [managing versions and updates](docs/updates.md)).

## A tour

<table>
<tr>
<td width="50%" valign="top">
<b>Find what went wrong</b><br>
Two cursors around the moment, then <i>What changed?</i> – who moved first and who led whom.
<a href="https://davidalpert11.github.io/SignalViewer/investigate-tutorial/">Tutorial</a><br><br>
<a href="docs/images/47_what_changed.gif"><img src="docs/images/47_what_changed.gif" alt="What changed? as it happens: two cursors pulled around the roll's first jump, the question asked, and the answer - five signals changed, the first is Wind at -0.44 s, who leads whom as arrows"></a>
</td>
<td width="50%" valign="top">
<b>One verdict per file</b><br>
Your requirements and limits per phase or mode, the data's quality and what the app finds by itself – each a click from its moment.
<a href="https://davidalpert11.github.io/SignalViewer/sim-vs-flight/">Sim vs. flight</a><br><br>
<a href="docs/images/09_health_check.png"><img src="docs/images/09_health_check.png" alt="Checks: one verdict for the file, the data quality and the log's health findings as tinted cards, each a click from its moment"></a>
</td>
</tr>
<tr>
<td width="50%" valign="top">
<b>Plots that read like instruments</b><br>
Values at the cursor with their units, statistics of what is on screen, modes as a band.
<a href="https://davidalpert11.github.io/SignalViewer/GUIDE/">User guide</a><br><br>
<a href="docs/images/01_overview.png"><img src="docs/images/01_overview.png" alt="Several plots on one time axis: the legend with values at the cursor and their units, the modes as a band inside the plot"></a>
</td>
<td width="50%" valign="top">
<b>Choose the best combination, and know why</b><br>
Filter on any axis – the count and the table follow; which combinations meet the limits in every scenario, the next runs to make.
<a href="https://davidalpert11.github.io/SignalViewer/smart-sweep-demo/">Smart-sweep demo</a><br><br>
<a href="docs/images/45_sweeps_filter.gif"><img src="docs/images/45_sweeps_filter.gif" alt="Sweeps, Data: a filter on energy and then on roll error narrows the 45 combinations of 810 runs step by step; the count above the plot follows each step"></a>
</td>
</tr>
</table>

**Several recordings, one picture.** Each recording keeps its colour (A, B, C… always in the same order) and each
signal its line style, so run A's `Roll` and run B's `Roll` read at a glance; *Highlight one recording* thins the rest.
Files of one flight - a simulation written one file per part - are joined into one recording from the file list.
Two lines selected give A − B, A ÷ B and the rest in one click; the same signal from several recordings, their
differences in pairs. [User guide](https://davidalpert11.github.io/SignalViewer/GUIDE/)

<p align="center"><a href="docs/images/72_highlight_recording.png"><img src="docs/images/72_highlight_recording.png" alt="Two recordings in one plot: each in its colour, a line style per signal (top); below, Highlight one recording - one in its colour, the other thin and grey" width="80%"></a></p>

**See it in space.** Any recording with positions, on satellite photos or an offline map, in 3D over the real
terrain – the cursor's moment on the track and in every plot at once. Online maps are opt-in; offline is the
default. [Map and 3D](https://davidalpert11.github.io/SignalViewer/maps-and-3d/)

<p align="center"><a href="docs/images/46_satellite_replay.gif"><img src="docs/images/46_satellite_replay.gif" alt="A flight in 3D over satellite photos and the terrain, played through: the vehicle moves along its track, coloured by flight mode, while the cursor moves in the altitude and roll plots under it" width="100%"></a></p>

<p align="center"><a href="docs/images/86_vehicle_near.png"><img src="docs/images/86_vehicle_near.png" alt="A quadrotor on the map from two metres: its rotors, its camera and its accents in the object's colour, over the satellite photos" width="100%"></a></p>

**From the IMU to a track.** Accelerometers and gyros – of a flight, a vehicle or a simulation – integrated into
position, velocity and attitude (6DOF) in the frame you choose: alone, or corrected by the GPS with a 15-state Kalman
filter whose initial conditions and noise you set. Run it with and without the GPS, with other filters or steps, and
compare every solution with the one already in the file – on the map and in numbers.
[IMU → track](https://davidalpert11.github.io/SignalViewer/maps-and-3d/#imu-track)

<p align="center"><a href="docs/images/63_imu_track.png"><img src="docs/images/63_imu_track.png" alt="IMU to a track on the end-to-end example: the IMU alone drifts 320 m up by the end, the IMU corrected by the GPS stays on the 6-DOF truth - on the map and in the altitude plot under it" width="100%"></a></p>

**Guidance, control and navigation, end to end.** Name the signals by a simple guide (or keep yours) and one click
checks the chain stage by stage – the physics model (6-DOF) on its own (bounds, jumps, energy), the model's coefficients, inertia, CG
and thrust table for physical sense, each sensor against the truth, each navigation solution against the truth, itself,
its IMU and that IMU integrated alone, guidance loops (acceleration, altitude, speed, course, the TECS speed weight per mode) and the path against
its waypoints and target, attitude and rate loops, servos (rate limit, saturation) and the mixer (its matrix and type
fitted from the data, its round trip, signs and matrix against the model's), units carried across the stages
(a factor of 57.3, feet, knots, a sign or a time base) and frequency sweeps (bandwidth, delay, resonances, gain and phase
margins) – a tab per stage, and a report whose final table says which part has errors or limitations. A
loop not in control in a mode, as in a manual phase, is not counted as an error. A log cut short in the air is continued
to the ground, and any track can carry its shadow – where it would land if it fell at each moment. Angles from quaternions,
an attitude view of every object at once, aim points (target, impact, waypoint) and a Tacview-like trail slider under the timeline.
Try *Help → Examples → guidance, control and navigation - end to end*.
[Name your signals](https://davidalpert11.github.io/SignalViewer/naming/)

<p align="center"><a href="docs/images/61_gnc_end_to_end.png"><img src="docs/images/61_gnc_end_to_end.png" alt="The end-to-end example: the Control tab with roll, altitude and speed against their commands, the stretches where a loop did not follow shaded, and beside them the Events the app wrote by itself - not following, command steps, mode changes, navigation" width="100%"></a></p>

**The shape of the data.** A histogram of any signals – every sample, or only those between the two cursors – and
filled contours of one signal over two others (an engine map: fuel per kWh over RPM and throttle), drawn from every
point and left empty where nothing was measured. The same contours in Sweeps, over two parameters. Try *Help →
Examples → an engine on a dyno* - which adds a run-up's vibration as a spectrogram, a spectrum and an envelope (a bearing defect found at 3.57 x the shaft speed).

<table>
<tr>
<td width="50%" valign="top"><a href="docs/images/59_engine_map.png"><img src="docs/images/59_engine_map.png" alt="The engine-map example: fuel per kWh and the exhaust temperature as filled contours over RPM and throttle, the efficient island near 3200 RPM and 80 % throttle"></a></td>
<td width="50%" valign="top"><a href="docs/images/59_engine_spread.png"><img src="docs/images/59_engine_spread.png" alt="The same engine's spread: the vibration's histogram with two humps - calm, and a resonance band - and the exhaust temperature's"></a></td>
</tr>
</table>

**Send the answer.** One HTML file that opens with the process in brief – the data, what was checked, what it
shows, the conclusion – then the plots, map and 3D on one time bar. Any browser, no install. *Automatic report*
writes it from ready-made parts you then edit - it opens on its answer and the key numbers, worked out - on any recording: the verdict against its requirements, what the app's
own check found, the statistics of every signal, each signal's mean in each phase (with several files: the signals that differ
most and the central region of the change - and, when a result is different in some of the runs, what sets exactly
those runs apart); and on a Sweeps table before you ask it anything (the best set by its worst case over the scenarios, what moves each result, the failures, what to try next); the command line writes it too (`signalviewer-cli report --auto`, `--sweep results.csv`); the *Full flight / test*, *Sweeps* and *Recordings and Sweeps* templates write a whole round,
and kept as your own they serve the next flight (Help → Examples → *a report and its template*). Or write it yourself in Markdown or **LaTeX** – the app's plots and values in it, a PDF
preview offline with nothing to install, or a project for Overleaf; *Export ▸ Presentation* makes slides or a PowerPoint from the same text. A plot, a tab or **the whole report** can also go
**live onto a Confluence page**: paste the page's link, choose the spot (or mark it in the page with
`[[signalviewer]]`), and it keeps its zoom to every sample, the cursor and the notes.
[Writing a report](https://davidalpert11.github.io/SignalViewer/reports/)

<p align="center"><a href="docs/images/57_report_latex.png"><img src="docs/images/57_report_latex.png" alt="The automatic report written in LaTeX: the source with the ready-made parts as references, beside the PDF the computer's own XeLaTeX made" width="80%"></a></p>

<p align="center"><a href="docs/images/42_report_process.png"><img src="docs/images/42_report_process.png" alt="A report opening with 'The process in brief', then the plots with their statistics" width="80%"></a></p>

**Bytes to signals.** A link recorded byte by byte – or heard live on a serial port, UDP or TCP – is decoded by
itself: the messages, their types and order, the checksum errors, which message answers which and how fast. Four
guided steps take you from the raw bytes to their variables (click a byte to say what it is; 16-bit LSB / MSB first,
floats, text, a conversion formula), and the values become a recording of their own, saved as CSV like any input. A
raw NMEA file opens as a track on the map at once. One *Messages* panel holds it all: the byte streams, the message
types of the logs (MAVLink included), the links running now and a library of structures.
[Messages: from bytes to signals](https://davidalpert11.github.io/SignalViewer/messages/)

<table>
<tr>
<td width="50%" valign="top"><a href="docs/images/53_messages_structure.png"><img src="docs/images/53_messages_structure.png" alt="The Messages panel: the structure proposed - header A5 5A, the type byte, xor8, the footer 0D 0A, and each message's fields with their type and byte order"></a></td>
<td width="50%" valign="top"><a href="docs/images/52_messages_recording.png"><img src="docs/images/52_messages_recording.png" alt="Both directions of a serial link decoded into recordings of their own: attitude, status with its mode as a band, acknowledgements - one plot per message"></a></td>
</tr>
</table>

**A communication channel.** TX and RX, in one file or two (even with two clocks), made one channel of requests and
replies. Every anomaly is counted on every message – bad checksums, broken or lost frames, wrong lengths, counter
skips, silences, missing and late replies, retries, reconnects – drawn on a time strip and said whose it most likely
is: the link's, or the sniffer's. The same channel in similar recordings is compared by itself, the one that stands
out marked.

<p align="center"><a href="docs/images/58_channel.png"><img src="docs/images/58_channel.png" alt="The channel on the Messages page: every anomaly by kind and whose it is on a time strip, and the second recording of the same link compared by itself - what stands out" width="80%"></a></p>

## Supported formats

| Data | Files | Notes |
|---|---|---|
| Tables | `.csv` / text, `.parquet`, `.h5` / `.hdf5` | the time column found by itself; in CSV and Parquet you can choose another |
| MATLAB / Simulink | `.mat` (v5 and v7.3) | Simulink's *Structure with time* by its signals' names, each on its own rate |
| CAN | candump, Vector `.asc` (CAN FD too), CAN tables in CSV + `.dbc`; `.blf` / `.mf4` with the `[can]` extra | named signals, units, value tables; try *a CAN bus with its DBC* |
| Flight logs | ArduPilot `.bin`, MAVLink `.tlog`, PX4 `.ulg` | ready views and a health check; live MAVLink |
| Robotics | ROS 2 / Foxglove `.mcap` | no ROS installation needed |
| Binary packets | a layout (ICD) you describe | |
| Byte streams | a signal of bytes, byte columns, `.svraw` link recordings, raw NMEA `.nmea` | messages found by themselves; a structure (proposed or yours, `.svmsg.json`) makes them signals; live from serial / UDP / TCP |
| Anything else | a Python reader of a few lines | `signalviewer-cli readers --example` writes one to start from |

`pip install signalviewer` reads all of them; `signalviewer-lite` is the core, with extras for the rest
([install](docs/install.md)).

## In scripts and CI

```python
import signalviewer as sv
rec = sv.load("examples/bench/pump_run_07.parquet")   # in a clone; any file of yours, any supported format
t, p = rec.signal("Pressure")                          # numpy arrays; the unit may be left out of the name
df = rec.to_dataframe(["Pressure", "MotorTemp"], t0=100, t1=500)
```

In the app, a plot's *Save / export ▸ Copy as pandas code* writes these lines for its own signals and span.

```bash
signalviewer-cli check   runs/*.parquet --checks checks.json --junit results.xml   # limits and requirements
signalviewer-cli check   runs/*.mat                                                 # each file's own <name>.checks.json
signalviewer-cli check   runs/*.csv --auto                                          # no checks file: what the app finds by itself
signalviewer-cli compare golden.csv runs/*.csv --tol-pct 2                          # against a golden run
signalviewer-cli report  --auto runs/*.csv --out report.pdf                         # the automatic report, without the app
signalviewer-cli validate                                                           # 32 passed, 0 failed
```

Exit codes and JUnit XML for CI; also export, a Sweeps table from a folder of recordings and a sweep's answer.
[Command line and Python](https://davidalpert11.github.io/SignalViewer/command-line/)

**With an AI agent** (Claude Code, Codex, Cursor): `signalviewer-cli skills install` gives it nine skills - explore,
check, compare, map, report, many runs, bytes, show in the app - and `signalviewer-cli mcp` every command as a tool, the
plots as pictures it can look at; `signalviewer-cli guide` tells it where to start, `view` what you have on screen,
and `report --out report.md` gives it a report to read. Every number still computed on all the samples, offline.
[AI agents](https://davidalpert11.github.io/SignalViewer/agents/)

## Numbers you can trust

- Every computation is checked against an independent reference – [32 validation cases](docs/validation.md)
  with expected and measured values; run them yourself with `signalviewer-cli validate`.
- Numbers – counts, statistics, checks, exports – are always computed on all the data, never on what is drawn.
- Raw data is never changed: derived signals, offsets and alignments are recorded and undoable.
- Formulas run through a whitelist, never `eval`. The app listens on `127.0.0.1` only.
- What it does not do yet is written down: [known limitations](docs/limitations.md).

## Documentation

[User guide](https://davidalpert11.github.io/SignalViewer/GUIDE/) ·
[The examples](docs/examples/index.md) ·
[Everything it does](docs/features.md) ·
[Install and build](docs/install.md) ·
[Command line and Python](docs/command-line.md) ·
[AI agents](docs/agents.md) ·
[Validation](docs/validation.md) ·
[Known limitations](docs/limitations.md) ·
[What's new](CHANGELOG.md) ·
🎓 [Training film with narration, ten short chapters](docs/media/training.mp4)

## בעברית בקצרה

<div dir="rtl">

**Signal Viewer** – סביבת עבודה הנדסית לניתוח ואימות של נתוני מדידה וסדרות זמן מכל מקור: ניסויי טיסה, רכב וספסל, פלט סימולציות, ROS 2 ו־CAN. הכול על המחשב שלכם, בלי חשבון, בלי ענן ובלי אינטרנט.

**לראות בלי להתקין:** [דוח חי](https://davidalpert11.github.io/SignalViewer/live/flight_report.he.html) שנכתב לבד מלוג טיסה לדוגמה; או, עם [uv](https://docs.astral.sh/uv/), לנסות בשורה אחת: <code dir="ltr">uvx --from signalviewer signalviewer-cli examples</code> ואז <code dir="ltr">report --auto</code> על אחת הדוגמאות.

**מריצה אחת ועד מעטפת ריצה שלמה, במקום אחד:** **1. ריצה** – פותחים, מסתכלים, מוצאים מה השתבש; **2. ריצות** – תיקייה של הקלטות או סימולציות הופכת לטבלה אחת, שורה לכל ריצה, קליק בחזרה להקלטה; **3. מעטפות ריצה** – איזה צירוף הוא הטוב ביותר, האם הוא יציב, ומה להריץ אחר כך.

- **כל נתון של סדרת זמן:** CSV, Parquet, HDF5, ‏`.mat` של MATLAB / Simulink, ‏CAN עם `.dbc`, ‏ROS 2 ‏`.mcap`, לוגי טיסה – או פורמט משלכם דרך קורא קצר בפייתון.
- **מה השתנה?** שני סמנים סביב הרגע: הסיגנלים שיצאו מהטווח הרגיל שלהם, לפי סדר הזמן, ומי הוביל את מי.
- **איפה שתי ריצות נפרדו?** שתי ריצות של מערכת אחת, פרמטר אחד שונה: אילו סיגנלים נפרדו ראשונים, באיזה סדר, ומה קרה בדרך; כל שאלה נשמרת כתיק בסשן ובדוח ([שתי ריצות](docs/two-runs.he.md)).
- **ריצות זו לצד זו:** שעונים וקצבים שונים מיושרים, וכל סיגנל משותף מדורג לפי כמה הוא שונה; תיקייה של ריצות נמדדת קובץ אחר קובץ לטבלה אחת – במדדים המובנים או בפייתון משלכם. כמה הקלטות בגרף: לכל הקלטה צבע משלה ולכל סיגנל סגנון קו; קבצים של טיסה אחת מאוחדים להקלטה אחת; A − B, הפרשים בזוגות וכל אוטומציה (*על אילו הקלטות?*) עובדים על כולן.
- **עבודה ביד:** *חיפוש ▸* בקו (מעל ערך, עליות, שינויים, ערכים חסרים), הקטע שבין הסמנים כספקטרום, היסטוגרמה, X-Y או מספרי תגובת מדרגה, וקטורים וזוויות מצב (מכפלה סקלרית ווקטורית, זווית ביניהם, אוילר ↔ קווטרניון ↔ מטריצה, שגיאת היציבה דרך הקווטרניון), ההשהיה בין שני סיגנלים ותגובת התדר A → B. ‏Ctrl+K מוצא את מה שרוצים לעשות בעברית או באנגלית, ו*עזרה ▸ איך עושים…?* עונה על כשלושים משימות.
- **עובר / נכשל שאפשר להגן עליו:** דרישות (התייצבות, חריגה, זמן עלייה, מעקב, קצב, סדר אירועים), מגבלות לפי שלב או מצב, ריצת ייחוס עם טולרנסים ואיכות נתונים – פסק דין לכל קובץ ולכל ריצה, ואותן בדיקות גם ב־CI.
- **מסתכלת בעצמה:** ערכים שאינם מספרים, תנודות, כל זוג של פקודה ומדידה, בדיקת תקינות ללוג טיסה וכללים משלכם. קובץ נפתח משורטט, ושורה אחת אומרת מה בולט בו, מתי ובכמה.
- **ההקלטה העשירית:** קובץ נפתח ואומר מה השתנה מאז הקודם מסוגו; היסטוריה של המתקן ובסיס מהריצות הטובות שלכם; ממצא שסומן "לא בעיה" נשאר כך; יחידות בשמות מומרות; כל מה שנוחש מהשמות מתוקן בקובץ אחד ליד ההקלטה.
- **מעטפות ריצה (Sweeps):** הצירוף הטוב ביותר, האם הוא יציב, ומה היה משנה את ההחלטה: מדביקים את שורת הפקודה שכבר עובדת, אומרים מה משתנה מריצה לריצה, והאפליקציה מריצה את התוכנית שלכם סבב אחרי סבב עד שהטוב ביותר מפסיק להשתנות. *לאורך עמודה*: הצירוף שנבחר למטען אחד (או משימה, או תרחיש) כשהוא רץ באחרים – איפה הוא עדיין בתוך הגבולות, איזה אילוץ עוצר אותו, מה המחיר בכל תרחיש, והצירוף האחד שמתאים לכולם – כדוח ([דוגמה](examples/sweeps/payload_transfer_README.md)); עם כמה *הנחות עבודה* (מטען, רוח, טמפרטורה) – כל הצירופים שלהן, מהסביר ביותר, ואיזו הנחה עולה הכי הרבה כשהיא שגויה; והדוח נפתח ב**החלטה** למנהל – ההמלצה, ההחלטה הנדרשת ומחירה, כל מקרה בלחיצה, מצב הצגה כשקפים, כל הגרפים מתחת, ועריכה באזור הדוחות ([דוגמה](https://davidalpert11.github.io/SignalViewer/live/sweeps-working-assumptions.html)).
- **התוכנית שלכם, סבב אחרי סבב:** מקלידים את הערכים כמו שאומרים אותם (20 עד 80 בקפיצות של 5) או כמו ב־MATLAB (<code dir="ltr">1:1:15, 18</code>), אומרים מה טוב, ומריצים – במקביל על המחשב הזה (כל הליבות פחות אחת כברירת מחדל), או הסבב כולו ל־wrapper או לחווה; הערכים בקובץ פרמטרים או בשורת הפקודה שלה (<code dir="ltr">-per {{run_index}} {{param_pairs}}</code>). קובצי התוצאות, בכל שם, מתמזגים לטבלה אחת ונבדקים; הסבב הבא – הבאים מהערכים שהוקלדו, לפי הגבולות והמטרה יחד, אלגוריתם גנטי או אופטימייזר משלכם – עד תנאי עצירה; כמה מטרות נותנות צירוף אחד לפי משקלים, או את כל חזית פארטו. זה ממשיך גם כשהאפליקציה סגורה, מחכה לשעה או למחקר אחר, ומודיע כשנגמר. בחירות תכן (PID או LQR, ומתחת מסנן A או B) מושוות כל אחת בכיוונון הטוב ביותר שלה. **מונטה קרלו:** כל צירוף רץ עם אותם זרעים אקראיים ונשפט על פני הדגימות שלו, עם רווח של 95% ו"טוב מהשני" או "צריך עוד דגימות". לנסות: מעטפות ריצה ← דוגמאות: תוכניות שרצות – שבעה־עשר מקרים מודרכים, אחד לכל בחירה, כל אחד רץ עד הסוף עם רשימת צעדים – ואז שמים את התוכנית שלכם.
- **מבתים לסיגנלים:** קו שהוקלט בית אחר בית, או שמאזינים לו חי בפורט טורי, UDP או TCP: ההודעות נמצאות לבד ומפוענחות להקלטה; החריגות של ערוץ תקשורת נספרות, ולכל אחת אם היא של הקו או של הסניפר.
- **הנחיה, בקרה וניווט מקצה לקצה:** נותנים לסיגנלים שמות לפי מדריך קצר (או משאירים את שלכם), ובלחיצה אחת השרשרת נבדקת שלב אחרי שלב: ה־6DOF לבדו, נתוני המודל (אווירודינמיקה, אינרציה, מרכז כובד, דחף) לפי היגיון פיזיקלי, חיישנים, ניווט (גם מול ה־IMU שלו לבדו, בלי GPS), חוגי הנחיה והמסלול מול נקודות הציון והמטרה, בקרה, סרווים ומיקסר (הלוך־חזור, סימנים, מול המודל), יחידות לאורך השרשרת וסריקות תדר (רוחב סרט, תהודות, שולי יציבות) - לשונית לכל שלב ודוח עם טבלה מסכמת: באיזה חלק יש שגיאות או מגבלות. הדוח *טיסה מקצה לקצה* נפתח במסלול בתלת־ממד, מצייר את החיישנים והניווט כווקטורים ומשווה כמה טיסות; סימולציה שנכתבה בכמה קבצים מחוברת להקלטה אחת. לולאה שלא שלטה במוד (למשל בשלב ידני) אינה נספרת כשגיאה. לוג שנקטע באוויר מושלם עד הקרקע, ולכל מסלול אפשר להוסיף צל - איפה היה נופל אילו נפל בכל רגע. וגם: זוויות מקווטרניונים, תצוגת יציבה של כל העצמים יחד, נקודות כוון (מטרה, פגיעה, נקודת ציון) וסליידר שובל מתחת לציר הזמן כמו ב־Tacview. לנסות: עזרה ← דוגמאות ← הנחיה, בקרה וניווט - מקצה לקצה.
- **צורת הנתונים:** היסטוגרמה של כל סיגנל (כל הדגימות, או רק אלה שבין שני הסמנים), וקווי גובה (contourf) של סיגנל אחד על פני שניים אחרים – למשל מפת מנוע – גם ב־Sweeps, על פני שני פרמטרים. לנסות: עזרה ← דוגמאות ← מנוע על דינמומטר (גם ספקטרום, ספקטרוגרמה ומעטפת של רעידות).
- **מה-IMU למסלול:** מדי תאוצה וג'ירו (טיסה, רכב או סימולציה) הופכים למיקום, מהירות ויציבה (6DOF) במערכת הצירים שתבחרו – לבד, או בתיקון GPS עם מסנן קלמן של 15 מצבים, עם תנאי התחלה ורעש לבחירתכם; משווים כמה פתרונות לפתרון שכבר בקובץ, על המפה ובמספרים.
- **קובץ אחד לשלוח:** דוח שנכתב בשבילכם מחלקים מוכנים, או שאתם כותבים ב־Markdown או ב־LaTeX: דף HTML לא מקוון שנפתח בתשובה, PDF, ‏Word, פרויקט ל־Overleaf, מצגת (שקופיות או PowerPoint) מאותו טקסט, או חי בדף Confluence – גרף, לשונית או הדוח כולו, במקום שתבחרו בדף. הדוח האוטומטי נפתח בתשובה ובמספרים העיקריים, וקורא גם טבלת Sweeps לפני ששואלים אותה דבר (הסט הטוב ביותר לפי המקרה הגרוע, מה מזיז כל תוצאה, כשלים, מה לנסות עכשיו). דוח אחד מחזיק את ההקלטות ואת טבלאות ה־Sweeps יחד; תבניות לטיסה / ניסוי מלא, ל־Sweeps ולשניהם נשמרות כשלכם.

- **עם סוכן AI** (Claude Code, ‏Codex, ‏Cursor): <code dir="ltr">signalviewer-cli skills install</code> נותן לו תשע מיומנויות (skills) – לחקור הקלטה, לבדוק מול דרישות, להשוות ריצות, מפה (גם כדף HTML), לכתוב דוח, הרבה ריצות, בייטים, ולהציג באפליקציה – ו־<code dir="ltr">signalviewer-cli mcp</code> נותן לו כל פקודה ככלי, והגרפים כתמונות שהוא רואה; <code dir="ltr">guide</code> אומר לו מאיפה להתחיל, <code dir="ltr">view</code> מה פתוח אצלך על המסך, ודוח כ־Markdown הוא קורא בעצמו; כל מספר עדיין מחושב על כל הדגימות, בלי אינטרנט ([AI agents](https://davidalpert11.github.io/SignalViewer/agents/)).

- **בסקריפטים וב־CI:** <code dir="ltr">signalviewer-cli check / compare / report --auto / validate</code> – אותם חישובים בלי האפליקציה, עם קודי יציאה ו־JUnit XML ([שורת הפקודה ו־Python](https://davidalpert11.github.io/SignalViewer/command-line/)).

- **מספרים שאפשר לסמוך עליהם:** כל חישוב נבדק מול ייחוס בלתי תלוי ([32 מקרי אימות](docs/validation.md)); מספרים תמיד על כל הנתונים, לא על מה שמצויר; הנתונים הגולמיים לא משתנים לעולם; האפליקציה מאזינה רק ל־127.0.0.1. מה שעוד לא עובד כתוב: [מגבלות ידועות](docs/limitations.md).

- **דוגמאות לפי תחום:** מבט ראשון, מודל מול הדרישות ומול המציאות, למצוא מה השתבש, בייטים, הודעות ואפיקים (כולל CAN עם קובץ DBC), דוחות והרבה ריצות. כל דוגמה היא סיפור קצר עם תשובה ידועה, פריסה מוכנה בשפה שלכם, שורת הדרכה של שניים-שלושה שלבים ודוח כתוב (עזרה ← דוגמאות).

וגם: מפות תלת־ממד, גם מלמעלה, מעל פני השטח האמיתיים או מעל נוף שמצויר בלי אינטרנט, תבניות פענוח, מסך שלא מחכה לאנליזה, ועברית ואנגלית בערכות בהירה וכהה.

**איפה זה משתלב**

| בעיקר אתם… | כלים מוכרים | מה Signal Viewer מוסיף |
|---|---|---|
| עוקבים חי אחרי טופיקים של ROS | PlotJuggler, ‏Foxglove | ריצות מוקלטות מושוות ונשפטות, עובר / נכשל ב־CI, דוחות בלי אינטרנט |
| עובדים ב־MATLAB / Simulink | Simulation Data Inspector | בלי רישיון; נתוני ניסוי, לוגים ו־CAN לצד ה־`.mat`; מעטפות ריצה של הרבה ריצות |
| בודקים לוג טיסה אחד באתר | UAV Log Viewer, ‏PX4 Flight Review | בלי אינטרנט, הרבה ריצות זו לצד זו, תיקייה שלמה של לוגים בבת אחת, הגבולות שלכם |

**פורמטים נתמכים**

| נתונים | קבצים | הערות |
|---|---|---|
| טבלאות | `.csv` / טקסט, `.parquet`, `.h5` / `.hdf5` | עמודת הזמן נמצאת לבד; ב־CSV וב־Parquet אפשר לבחור אחרת |
| MATLAB / Simulink | `.mat` (v5 ו־v7.3) | *Structure with time* של Simulink לפי שמות הסיגנלים, כל אחד בקצב שלו |
| CAN | candump, ‏Vector `.asc` (גם CAN FD), טבלאות CAN ב־CSV עם `.dbc`; ‏`.blf` / `.mf4` עם התוספת `[can]` | סיגנלים עם שמות, יחידות וטבלאות ערכים; לנסות: עזרה ← דוגמאות ← אפיק CAN עם קובץ ה־DBC שלו |
| לוגי טיסה | ArduPilot `.bin`, ‏MAVLink `.tlog`, ‏PX4 `.ulg` | תצוגות מוכנות ובדיקת תקינות; MAVLink חי |
| רובוטיקה | ROS 2 / Foxglove `.mcap` | בלי התקנה של ROS |
| חבילות בינאריות | מבנה (ICD) שאתם מתארים | |
| זרמי בתים | סיגנל של בתים, עמודות בתים, הקלטות קו `.svraw`, ‏NMEA גולמי `.nmea` | ההודעות נמצאות לבד; מבנה (מוצע או שלכם, `.svmsg.json`) הופך אותן לסיגנלים; חי מפורט טורי / UDP / TCP |
| כל דבר אחר | קורא בפייתון של כמה שורות | <code dir="ltr">signalviewer-cli readers --example</code> כותב אחד להתחיל ממנו |

<code dir="ltr">pip install signalviewer</code> קורא את כולם; <code dir="ltr">signalviewer-lite</code> הוא הליבה, ותוספות לכל השאר ([התקנה](docs/install.md), באנגלית).

**התקנה:** מ־[השחרור האחרון](https://github.com/DavidAlpert11/SignalViewer/releases/latest) (Windows, Linux, macOS), או <code dir="ltr">pip install signalviewer</code> (Python 3.9 עד 3.15, 64 ביט). **עדכונים:** האפליקציה מוצאת גרסה חדשה בתיקייה שתבחרו (למשל תיקיית הרשת של המעבדה, שאליה רק מעתיקים את הקובץ של השחרור) ומתעדכנת בעצמה כשתאשרו – מותקנת או ניידת, ב־Windows, ‏Linux ו־macOS – ואם משהו נכשל הגרסה הקודמת חוזרת; לחפש גם באינטרנט – רק אם תבחרו, וזה כבוי מראש ([עדכונים](https://davidalpert11.github.io/SignalViewer/GUIDE.he/#updates); למי שמטפל במחשבי המעבדה: [ניהול גרסאות ועדכונים](https://davidalpert11.github.io/SignalViewer/updates.he/)). **מדריך:** [המדריך למשתמש בעברית](https://davidalpert11.github.io/SignalViewer/GUIDE.he/).

**תיעוד**

- **בעברית:** [המדריך למשתמש](https://davidalpert11.github.io/SignalViewer/GUIDE.he/) · [הדוגמאות](docs/examples/index.he.md) · [כתיבת דוח](docs/reports.he.md) · [תנו שמות לסיגנלים](docs/naming.he.md) · [להריץ את המחקר על החווה (Launcher)](docs/launcher.he.md)
- **באנגלית:** [כל מה שהיא עושה](docs/features.md) · [התקנה ובנייה](docs/install.md) · [שורת הפקודה ופייתון](docs/command-line.md) · [אימות החישובים](docs/validation.md) · [מגבלות ידועות](docs/limitations.md) · [מה חדש](CHANGELOG.md) · 🎓 [סרט הדרכה עם קריינות, עשרה פרקים קצרים](docs/media/training.mp4)

</div>

## Contributing

Bug reports with a file that shows the problem, readers for new formats and pull requests are welcome – see
[CONTRIBUTING.md](CONTRIBUTING.md). Security issues: [SECURITY.md](SECURITY.md).

## Citation

If you use Signal Viewer in published work, please cite it – GitHub's *Cite this repository* reads
[CITATION.cff](CITATION.cff).

## License

[MIT](LICENSE) – free to use, change and ship, also commercially. Third-party parts keep their own licences:
uPlot (MIT), three.js (MIT), the report fonts (SIL OFL), CesiumJS (Apache-2.0), map data from OpenStreetMap
(ODbL), Natural Earth and the AWS Terrain Tiles; the satellite photos are Esri's, fetched only when you choose
them ([details](docs/maps-and-3d.md#offline-map-data)).
