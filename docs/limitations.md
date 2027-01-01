---
description: "What Signal Viewer does not do yet, and the known limits of each feature."
---

# Known limitations

* *The chain end to end* (N16) judges what it finds by the names (Help ▸ Name your signals ▸ *What to record at each
  stage*): a loop whose command and response are not named as a pair is checked only once it is named in *Checks ▸
  What the names told ▸ Add a pair…* (kept in the recording's names file), and a sensor is compared only with
  the truth (a 6-DOF / simulation object) - in a flight log with no truth the sensors' bias and noise are not measured.
  The default thresholds are a small aircraft's - every one is set in Settings ▸ Events found by themselves, or kept
  with the recording in a thresholds file (Checks shows it); *Kind of vehicle* (aeroplane, multirotor, missile, ground
  vehicle) sets the attitude, angle of attack, load factor, rate and speed limits for that kind at once - their values
  are typical, not any one airframe's. The model's usual ranges are a conventional aeroplane's - a flying wing may show
  *doubtful* where nothing is wrong: switch *The model: judge the coefficients as a stable aeroplane's* off for such an
  airframe (the other kinds switch it off by themselves; the inertia triangle and positive mass hold for all).
  A magnetometer's heading is compared with the truth's yaw after *Magnetic declination* (Settings) is added; with no
  declination set, a constant bias of that size is the declination, not the sensor. Units are taken from the names (`[deg]`, `[rad]`) or, without them, from
  the values (an attitude against its velocity's course, a body rate against its angle's rate). The mixer is fitted as one
  fixed matrix: a gain-scheduled mix shows a lower fit (R²). A waypoint is a held position (`wp.lat` / `wp.lon`); a
  mission given only as a list, not over time, is not read.
* *Several files that are one recording* (1.57) are offered when they share a folder, overlap in time (80 % or more),
  share few signal names (30 % or less) and have a common name stem or chain stages that complete each other; files
  with their own clocks are joined as they are - a member's time offset (Synchronize) moves it inside the joined
  recording. The comparison of several flights reads each flight's parameters file beside it (`<name>.model.json`);
  without one, what differs in their conditions is only in their names. *The sensors against the navigation*
  (`[[chain sensors]]`) draws them against the first navigation solution with a position (else the truth) and puts the
  reference in the sensor's unit by its name, else by its size.
* A fall to the ground (the ✕ of *Where it would come down*, a cut recording's predicted fall, and *Where it would land if it fell now* of sessions saved until 1.64) is that of a body with no lift and no thrust over a flat Earth, with no wind and the drag of one ballistic
  coefficient, down to the terrain below it. The heights are the ones on this computer (139 m apart in Israel, 3.7 - 11 km elsewhere until finer ones
  are kept): where they are more than 1 km apart a hill is not in them. How the track's altitudes stand against the terrain is read from its first
  sample: within 30 m of the ground there, or within 30 m of 0, it starts on the ground; more than 30 m over it, they are above the sea; more than
  30 m under it, nothing says, and the fall ends at the height the track started from, as before. So one that starts in the air less than 30 m up is taken to
  start on the ground, and one that really flies within 30 m of sea level over land far below or above it is put wrongly. A vehicle still gliding, controlled or under thrust lands elsewhere. A recording that ends in the air is told by its last
  altitude (more than 10 m above its start) and speed - a log stopped on purpose in flight is taken for one too.
* The ✕ of something that is still carried (a glider, a drone) is a fall with no drag: its drag as a falling body is not known until it falls. A delay between two recordings is not said when the signal is partly periodic.
  A regular difference of fewer than ten samples a cycle cannot be told from noise in Compare, and widens a tolerance that is smaller than it.
* *Where it would come down* (the map's Tools; `/api/objects/estimate`), estimated from the motion so far, reads only positions and the heading, and only up to the
  moment asked about; no thrust is assumed, so a motor still running takes it further than the area. Tried on simulated flights with a
  receiver's noise (20 each) and on this repository's recordings:

    | | point off by, 60 / 30 / 10 s before the landing | landing inside the band: all moments / last minute |
    |---|---|---|
    | glides, motor stopped | 21 / 13 / 7 m | 83 % / 100 % |
    | approach under power | 27 / 16 / 9 m | 73 % / 100 % |
    | missile (its motor still on at 60 s) | 1447 / 6 / 4 m | 94 % / 100 % |
    | drone that never stands, down at 11° in the last 40 s | 1063 / 232 / 24 m | 29 % / 66 % |
    | `report_demo` (simulated landing) | 663 / 40 / 83 m | 59 % / 100 % |
    | `uav_flight` (slows to a stop as it lands) | 2438 / 1078 / 113 m | 26 % / 29 % |
    | `ballistics/radar_track` | 217 / 200 / 25 m | 94 % / 92 % |

    A turn, a descent, a braking or a motor's burn still to come is not in the track, and there the band does not hold the landing: it says *goes on
    as now*, not where it will be landed. With 2 m of wandering GPS error and a heading 3° off the errors of a glide grow to 115 / 53 / 41 m, and the band
    holds 96 % in the last minute. The glide's area held every simulated landing without a motor; it leaves out the height a turn costs, the wind until
    it is known, and rising air (in 1 m/s of it the area held 73 % of the moments). A level flight cannot show a glide ratio: a typical one, 10 (6 - 18), is used until it
    comes down steadily; a part throttle or rising air looks like a better glide. One that was seen to stand in the air (2 m/s or less over the ground
    for 3 s) gets no glide at all: also a tail-sitter, and an aeroplane that stands still in a strong headwind. A drone that never stands is
    taken for a winged one until its kind is set. The wind needs a heading and a turn; it is one wind for the last 15 minutes, with no
    sideslip - of a vehicle that flies sideways it is wrong or not given (`uav_flight_windy`, made with 9 m/s: 8 after the
    second long turn, but after the first 6 with an uncertainty of 1.3, and 4 m/s off). Until it has been 15 m over the terrain a track is taken to be on the ground.
* *The chain end to end*, frequency part (GN7): gain and phase margins are given only when the loop's low-frequency gain
  is within 2 dB of 1 (unity feedback assumed); otherwise the response alone is shown. The mixer's signs (GN5) are
  judged only when body rates that follow the mixer were recorded.
  *The IMU alone* (INS1) is turned by the navigation solution's own attitude and starts from its position and velocity
  at the IMU's first sample: an error in that attitude drifts with it (that is what it shows), and the drift is for
  short recordings - the Earth's rotation and gravity's change with height are not modelled (as *IMU → track*).

* *IMU → track* (1.42) is for short, low-grade recordings: it does not model the Earth's rotation, gravity changing
  with height, the lever arm between the IMU and the GPS antenna, or a misaligned IMU; the attitude is taken as given
  (or integrated from the gyros without correction). Without a GPS an accelerometer error grows with the square of
  time (0.01 g is ~50 m after 30 s); with gyros alone the heading drifts too. *Stops* finds a stop from a flat
  acceleration and a small integrated speed: a stop shorter than 1 s, or a slow creep under ~1 m/s, may be taken for
  one or missed. The GPS-aided filter learns the attitude and biases from the motion: a vehicle that never changes
  speed or turn rate (a constant circle, a straight line at constant speed) leaves some of them unobservable - a
  tilt error can then look like an accelerometer bias. With 15 states a 10-minute 400 Hz recording takes a few
  seconds, an hour about 16 s (computed once, then kept; *Integration step dt* makes it several times faster). A
  saved session keeps the recipe, not the numbers: opening it computes each solution again.
* Interactive HTML reports embed signals longer than 150,000 samples as three min/max levels, so very deep zoom inside the report shows less detail than the app.
* Copying an image to the clipboard depends on the window's clipboard support; Save image always works.
* A derived signal whose source file was closed stays in the list, marked, until you remove it.
* The macOS package is not signed or notarized: after extracting, run `xattr -dr com.apple.quarantine SignalViewer` (or right-click → Open) the first time.
* A CSV that is not UTF-8 is read as Windows-1252, or as Windows-1255 when the first lines have Hebrew letters (two in a row, nothing else non-ASCII): a Hebrew file whose head has only one Hebrew letter in a row is read as 1252. A stray bad byte deeper in a UTF-8 file stays damaged text, not a change of encoding. A file with no header is told by its first row being all numbers: a header made of numbers only is taken as data (names Col0, Col1…).
* Without `pyarrow` the pandas parser keeps a malformed row that has too few fields (missing values become empty), while `pyarrow` skips it.
* Below 800 px wide the window scrolls sideways (the app is laid out for 1000 px and more; measured 2026-12-11: 800 px
  fits in English and Hebrew, in Recordings, Sweeps and Report - the top bar's buttons by their icons, the playback
  row on two lines). At 1100 px and narrower the Report screen stacks its parts (the text above the preview) instead of side by side.
* The timeline's modes apply to time, X-Y, map and spectrogram plots, not to FFT.
* In a web browser (not the desktop window) Ctrl+PageUp / Ctrl+PageDown and Ctrl+Tab switch the browser's own tabs; use the *All tabs* list or *Go to tab* (Ctrl+K) there.
* The right value axis follows its data: zooming the values (Shift+drag), panning, the axis limits dialog and linked value axes act on the left axis.
* *Open with* (Explorer) is set up by the installer; with the portable packages, open files from the app or `SignalViewer file…`.
* Updates ([how they work](install.md#updates)) - what is left are choices, not defects:
    - No code signing (as for the first start), by choice for now. The release signature is a different thing: it
      proves a release to Signal Viewer (a copy with the release key installs only a `latest.json` signed with it, and
      only the files it lists), not to Windows or macOS. A copy without the key trusts an update because it is
      complete and matches the release's `latest.json` (when that file is copied beside it, or GitHub's when the app
      also looks online); otherwise **whoever can write to the folder decides what the lab's computers run** - keep its
      write access to the people who publish versions ([Whom the folder trusts](install.md#whom-the-folder-trusts)).
    - The whole package is copied every time - no delta updates (a package is a few hundred MB, copied once per
      computer and version).
    - Installed with pip, the app finds the version and shows the command (`pip install -U signalviewer`) to run - it
      does not run pip in your Python environment. A source checkout (`run.py`) never checks: it is updated with git.
    - The automatic check runs once a day; a version copied into the updates folder in between is offered at the
      next day's check, or at once with *Check now*.
    - Starting Signal Viewer in the first seconds after *Update now* (while the app is closing, before the installer
      begins) is not blocked; from then on a start says that an update is being installed and ends. Wait until the
      app opens by itself. The progress window and that note are Windows windows; on Linux and macOS the note is a
      desktop notification where one is available.
* `pip install signalviewer` (1.40.1): Python 3.9 to 3.15, 64-bit. On Python 3.15 HDF5 / MATLAB v7.3 and `.mcap` are
  left out (h5py, lz4, zstandard have no ready-made builds for it yet), on Windows on ARM Parquet (pyarrow) - such a
  file says so. 32-bit Python on Windows is not supported (numpy, pandas, scipy have no 32-bit builds): use a release
  package or the 64-bit Python. Python 3.14 "free-threaded" (3.14t) fails on lz4 / zstandard - use the normal 3.14.
* Installed with pip it opens in its own window on Windows and macOS (1.40.1; in the browser with `--browser`, or by itself when the window cannot open - no WebView2 on Windows) and in the browser on Linux, where `pip install "signalviewer[desktop]"` gives it its own window (that needs GTK or Qt). With `signalviewer-lite`, only the core readers are there until their extras are added - the app says which - and the window is the `[desktop]` extra.
* With `signalviewer-lite` the *pump on a test bench* example (Parquet) is offered only once the `[parquet]` extra is installed: its recording is written on first use (1.30.0), which needs it.
* Heavy computations - an FFT, statistics, a spectrogram, a new signal - run a few at a time (2–4, `SV_HEAVY_JOBS`): with many such plots of long recordings on screen, some are drawn a moment after the others.
* A Sweeps table read by itself (`[[sweep auto]]`, AR 4): the roles are the study's or Sweeps' guess (a scenario column guessed as a parameter makes its best value look like a choice - correct the role in Sweeps); *what moves each result* is each input alone (its share of the spread), what inputs do together is one number, not which pair; the directions (smaller / larger is better) are guessed from the names, and the sets are ranked by the first result with a direction - set a goal and limits in Sweeps for a decision of your own.
* The automatic report's answer (`[[answer]]`, AR 1) quotes the largest finding and counts the rest; it judges only what the report's parts checked.
* Verdicts (TM, 1.54): a Fail exists only against a declared criterion - a checks file, limits you set, your own check profile, a profile you chose (`--profile`, `[[profile KIND]]`), a tolerances file. With none, a report, the Checks panel and `check --auto` give observations only, never a verdict; the app's own findings are never counted as failures (`check --auto --strict` declares its thresholds). The data-quality gate (a recording in doubt turns a Pass inconclusive) is the report's: the Checks panel shows the data quality as cards and `check` does not apply the gate. A waived check (`"waived": "reason"`) is listed with its reason; there is no sign-off workflow beyond the report's empty *Reviewed by* / *Disposition* fields.
* Several runs (TM7): a campaign's pass rate counts each run once per check (criterion × run) and the worst run is the one with the smallest margin, not a statistical outlier test; Cpk is one-sided (the margin to the nearest limit, from each run's worst or closest sample) and given only for 30 judged runs or more - it assumes the runs are alike and roughly normal, which the report does not test. A comparison matches checks by their name (a profile's by its signal); a renamed check reads as gone and new. A model-against-test check (`[[fidelity]]`) judges a pair, not a run, and is left out of both.
* Decks (RP8): a slide shows a section's first sentence and its plots as pictures (in PowerPoint too - not native charts); the rest of the text goes to the speaker notes. A slide's layout is fixed (title, points, one picture or table; in a lecture, a section's plots past the first two share one slide of up to six small pictures, the rest named in its notes). To fit its frame a slide's text is made smaller and a long table is cut to the rows that fit (at most 8; "… N more" in its last row); a PowerPoint's text is measured by an estimate of the font's width, so a very unusual font may still need a touch by hand. Formulas inside a sentence are shown as characters (ρ, v₀²) - a complex one reads better as a formula of its own line, drawn as a picture.
* Columns with a time column of their own keep that column's unit unless it is changed: *Time axis…* gives them one scale of their own (a `time_boot_ms` column → ×0.001), the same for all of them - a file whose own time columns are in different units can put only one of those units in seconds.
* The strip's rows are kept in the session, not in templates; a selection on the strip is made in the strip's run (saved as a condition it applies to every open file).
* The strip's flags are deliberately few: a signal that is mostly flat (a set point, a counter, a switch) is never flagged as stuck or saturated, nor is anything in the first or last 5% of the run. Files with more than 300 signals are scanned on their first 300.
* Written reports (1.31): the editor is plain text (Markdown) - a line that mixes Hebrew and English shows in the
  editor in the browser's bidi order (the preview and the files are laid out per paragraph); math is matplotlib's
  mathtext - a formula it cannot read (matrices, aligned equations) is drawn by a TeX on the computer, else shown as
  MathML in the page (in PDF and Word: as its LaTeX text); a ```latex block is drawn in the page, PDF and Word only
  with a TeX installed on the computer (the app's built-in Tectonic typesets whole documents, not pictures); the
  built-in LaTeX (1.34) carries the reports' packages and the usual ones, not all of TeX Live (a missing one is named -
  install TeX Live / MiKTeX for every package); the preview PDF shows in the window where it has a PDF view (else
  *Open the PDF in its own viewer*); a template saved in the app carries the written report (1.32) - the
  command line's `report --template` makes it too (of all the files together when the template has several slots);
  one written report per session. The editor's own undo history (1.35) is not saved with the session.
* Ready-made report parts (1.32): pairs, objects and states are found by the signals' names - a pair named
  otherwise is found once it is in the recording's names file (*Checks ▸ What the names told*); a signal left out or
  read as a state, an object's class and signals and a unit are in it too (the chain's sensor roles are still found by the
  names: `baro.*`, `mag.*` ...); `[[differences]]`
  compares the files on their recorded time (no automatic time alignment - align them first in Compare when their
  clocks differ); `[[navigation]]` compares objects with a latitude / longitude or a local position with its origin
  (as *Compare objects…*); `[[trajectory]]` reads a latitude / longitude track. The parts are not offered in Sweeps.
* Report templates (1.45): your templates and parts are kept in this computer's settings - *Export my templates…* /
  *Import templates…* in the Insert library move them as one file; a template made with several Sweeps tables open names them
  (`[[sweep NAME]]`) - with other tables, write `[[sweep]]` for the one on screen.
* Reports: "Stretches together" (occurrences) plots are not drawn in reports (a part for them is specified, not built); a finding's plot is the time plots of the tab it was found in (up to two) at its view. The journal keeps the last 200 steps; it is saved with the session, not with templates.
* The Runs matrix works on the open files: a folder of runs is opened (up to 200 files at a time, each read into memory) - for a folder of hundreds, *Summarize a folder* reads one file at a time into a Sweeps table instead. Parameters come from the log's or file's own settings, a side file (`<name>.params.json` beside a recording, or a `params.csv` in its folder with a `file` column), signals that hold one value and numbers in file names.
* What changed first compares a signal's behaviour: its level (beyond 4 times the usual noise, 3 samples in a row), the course of a steady climb, how much it shakes (1.5 times its usual scatter, more than ever before, in two blocks in a row), whether it froze, and a regular motion it left. A regular motion that only goes on is no change - known only when the recording holds more than one round of it before the span; a motion that never repeats (a manoeuvre, a wandering value) is still judged by its level, and is often said to have changed. A change in the frequency or the shape of an oscillation at the same size is found only against a regular motion. With fewer than 8 samples before the span it cannot be told, and it says so. It reads the usual level well before the span - an event that has been building for longer than that is measured against its own start. Near the start of the file it reads it from whatever is there before the span; with nothing before it, it says so instead of answering. The earlier spans under *Asked before* (1.35) are not saved with the session.
* Where two runs parted (IV): two runs at a time (three or more not yet); signals paired by their exact names (no map of names yet - when the runs share none the app says how the names differ); an order of events, never a cause. For a measured signal an oscillation smaller than about three times a run's noise is not reliably found; two drifting sensors do part, with a wide time range; a slow ramp is found a little late (its range reaches back to its start); noise that grows alike in both runs is recognised as shared only when it is fast (white). A fixed clock offset between two time grids is for lining up (*by the best match of one signal*). The command line has no knob for the rule's own constants (`--ignore-below` only). [Two runs: why do they differ?](two-runs.md#how-it-decides)
* What differs inside the stretches compares means (in units of the spread outside) - a signal that only changes shape, not level, ranks low. The overlay draws the first 200 stretches.
* Conditions: kept in the session and carried by layout templates (a library of your own is specified, not built). A selection is the two cursors - Shift+drag was planned for it, but Shift+drag already zooms the values (T19), so it stays that. Conditions are looked for file by file, on the first signal's samples (other signals: nearest sample).
* Vector smoothing is a plain centred moving average (no Kalman filter, no outlier rejection); angles and quaternions are not smoothed. The last half-window of a live file is averaged over fewer samples until more arrive.
* One part of a file whose clock starts again, followed live: when the clock starts again once more, the new rows are not in that part. *Time axis… ▸ Read the whole file again* finds the new part.
* A time column's unit is read from its name only (`time [ms]`, `t_us`…): a column named plainly `time` that holds milliseconds is read as seconds until *Time axis…* says otherwise. A clock time is shown in UTC (not the computer's time zone). A `Date` column is joined to a clock `Time` when every cell reads as a date: `2026-03-01`, or day / month / year where a day above 12 tells the order - with none, day first is assumed and the note says so. A file whose time starts again is split only at a large fall (more than half of the part before it); rows a little out of order are sorted.
* *Time axis…*: another column as the time for CSV / text, MAT and Parquet; a scale also for HDF5. Flight logs and ROS recordings keep their own clock (only the offset). Cursor, zoom and notes follow the same rows to the new axis only when one file is open and its rows were not re-sorted; with other files open they stay where they are.
* The window needs an engine from about late 2020 or newer: Microsoft Edge WebView2 / Edge / Chrome 87+, or Firefox 78+. On an older one the app says so instead of starting.
* CAN: candump logs, Vector ASC (classic and CAN FD lines) and CAN tables in CSV are read by the app itself; `.blf` and `.mf4` need the optional `[can]` extra (python-can and asammdf, LGPL and large: not in the installer or the portable packages - `pip install "signalviewer[can]"`). An MF4 measurement file opens its numeric channels (text tables as states; arrays and composed channels are left out). The same id on two buses is decoded as one message.
* Messages in a byte stream (1.32): the framing found by itself needs a 2-byte header that recurs; one length or type
  byte (not two-byte lengths), fields at fixed offsets (no arrays, variable-length strings or layouts that depend on a
  field inside a payload - a fixed-length ASCII text is fine); a proposed structure names its fields by place
  (`value_4`) - rename them; telling a header from a footer by the time needs pauses between messages (a stream sent
  back to back says nothing by its time); a direction column has 2 to 32 values; a payload that may hold the
  footer's bytes needs a length byte or a size per message (escaping is not undone). Request / reply pairing looks
  within 0.5 s. A recording made from messages has no file: the session keeps its definition and makes it again.
* A channel's anomalies (1.39): request / reply pairing looks within 0.5 s unless the stream says otherwise (*Reply within* in its framing; a reply sent after the next request is not paired). *Whose* an anomaly is
  reads the link's own behaviour around it: *likely the capture's* needs positive proof (an answered request, a reply
  that is there, a device counter that ran on) - a protocol without ids, counters or replies leaves most anomalies as
  *no effect seen*. Two clocks apart are found only through an id the reply echoes; a clock that drifts during the
  recording is not followed. *Compare with similar files* needs the same signal names in each file.
* The Messages panel (1.32): it looks for byte streams in the open files that are not logs (a `.tlog`, `.bin`, `.ulg`
  or `.mcap` is listed by its message types instead); a log's message types are its signals grouped by the name before
  the first dot, the count and rate those of its fields. An ICD layout used as a structure keeps its own time field as
  an ordinary field (a stream has its receive times).
* Send to Confluence (1.34): Confluence Data Center / Server 7.9 or newer (personal access tokens), live in the page. Confluence Cloud has neither the HTML macro nor user macros: the page gets the attachment and a link to it, which opens the plot live in the browser - not drawn inside the page; the page is edited at its end (the macro is not placed elsewhere); the HTML macro must be on, else the Signal Viewer user macro an administrator installs once; an attachment is limited by the server's size limit (a very long recording: send a shorter range). Tested against Confluence's REST API as documented, not against every version. The whole report (1.43) goes as one live page in one frame - a Markdown report only (a LaTeX report is a PDF: attach it by hand).
* Histogram and contours (1.43): a histogram counts the raw samples - a signal sampled faster weighs more than a slower one in the same plot (% per signal evens the heights, not the rates); its bins are equal in width (no log bins). Contours take one Z per plot (the first three signals) and interpolate linearly between the measured cells: no extrapolation beyond the points, a triangle much wider than the samples' own spacing is left empty, and Z's units are not checked against X's and Y's. The Sweeps report part takes its point plots and maps, not its contour or histogram panes (export them as pictures from the pane's ⋯ or *File ▾ → Export…*).
* Listening to a link (1.32): one link at a time; serial ports need pyserial; nothing is sent (no handshake of our
  own); a growing `.svraw` is read again whole on each refresh - fine for hours of a serial link, slow for a very
  fast stream over a long time (stop and start a new recording).
* Binary layouts (ICD): fixed fields, bit fields and value names; no checksums (a damaged packet with a good sync and length is read), no arrays or strings inside a payload, no packets whose layout depends on a field.
* Your own readers run in a process of their own in the app (in Python and the command line they run in the calling process); a reader that never ends is stopped after `SV_READER_TIMEOUT` (600 s by default). Files read by a reader are reloaded whole in live mode, not appended.
* A spectrum (FFT, Welch, spectrogram) of a signal with gaps bridges them with straight lines on an even time grid: the frequencies are right, but amplitudes are lower by about the share of time the gaps cover. For exact amplitudes put the two cursors on a stretch without gaps.
* Telemetry logs (.tlog): messages that carry the autopilot's clock are placed on it (one offset per boot, the median radio delay); messages without it are at their receive time, so they include each packet's radio delay. Live, a boot's offset is learned from its first data and then kept.
* Sweeps: above *most lines to draw* (Settings, 200,000 by default) a parallel plot draws every run as density - a run in a crowded spot is part of a shade, not a line of its own (the rare runs are lines; hover and click reach the lines). A density picture is one colour when the colour is a number column. With no limit, a million runs of 12 columns take about 70 MB in the page and several seconds to draw on a PC without a graphics card.
* Sweeps, working assumptions: at most 64 combinations at once (leave some out, keep fewer values in *Columns and goal*, or pair them by index); *Each working assumption alone wrong* looks at one assumption at a time - two wrong together are in the loss table, not in that summary. Pairing by index needs as many kept values in every assumption.
* Big tables: opening a Sweeps table is a background job, but reading the file has no finer progress than its phases (read, columns); above 500,000 runs a question's answer is a background job too (the jobs bar, Stop), one bar for the whole answer, not per step (a newer question - a new limit, a new brush - stops the one before). A file that clearly does not fit in the free memory is refused before it is read - the estimate is by format (about the size of a CSV, more for a flight log or a compressed file), so a file near the line may still be slow.
* Sweeps, the decision page: it carries every run one by one up to 100,000 runs; past that a scenario value cannot be left out on the page, and a set picked by hand (not one the study chose) shows its least and largest value instead of its runs. Conditions the page cannot edit (*at least k*, *only in*, *one of*, a per-set column) are kept as the study's verdict; a question with "or", several objectives (Pareto) or a robust tolerance gets the report without the decision part (it says why). At most 250,000 set x case cells for the live page (about 285 bytes a cell: 240,000 make a 78 MB page); past that the report is saved with the decision as a picture, words and a table, and says so. In the Report (*Put in the report*) the decision is words and a table, not the page's what-ifs and Present - those are in the saved page. The design's *Explore* extras (the price of a limit as a curve, the parameter maps, the loss table with the best N per case) are not in the page.
* Sweeps, *Decide* (the report's appendix) on a big table: a value with more than 2,000 runs reaches the page as each pixel's count (the violins weigh them, every run counted), so hovering one of them names no single run; those runs' scenarios are not named in the hover, and the report's parallel plot past 30,000 runs is a picture (density), not the page's live plot. In the report's live charts (TR12) a parallel plot past 3,000 lines is a density image: it zooms, but the mouse shows no single run there.
* Sweeps, a program run from the app: a range with no step is continuous - only a *spread* samples it; *the first*, *where*, *all* and *genetic* need a step (or a list of values), and a continuous range cannot be linked. *Near the best* goes finer only between the values of a range, never of a typed list. *Stop* ends the runs started on this PC (a wrapper with the runs it started); a farm's jobs are stopped only by its *cancel* command (`scancel`, `job cancel`) when one is set. A farm whose submit only queues the runs (*at once (the runs queued)*) and has neither a queue check nor a time limit per round waits for every result - *Advanced* says so. *Empty before a round* deletes only the pattern's files, in a folder this study made. A row whose inputs are more than 1 % away from the value sent (or 2 % of that input's span, the larger) is kept in the file and not counted, unless you say *Count by number*. A tolerance of your own, a converter for the results and a wait for a marker file have no control on the screen: they are set in the study file.
* Sweeps, runs on another computer (new): tried between two accounts of one Linux computer, not yet between two computers, over a real network share or on Windows. It must run the same version, see the study's folder, and let you in by an SSH key. Pause, priority and a later start are not offered from here; the notice and the
  command at a study's end are those of the computer that runs it. If that computer goes off, *Take it back* on the Runs page.
  A computer that slept while its study was taken back ends its runs as it wakes; one that uses the study's own command (`{{study_cli}}`), or any run on Windows, may go on for up to about a second first.
* Sweeps, the whole front is looked for in a study with one table; several tables are ranked together as before. Two studies are compared by a score of several results only when both are on one scale.
* Sweeps, *Count it in round 1* watches the program's file and what lies beside it; a library or a data file elsewhere is not watched. A study that waits to begin is lost by a restart of the computer; the Runs page says so.
* Sweeps, the system's notice when a study ends: Windows' own notices, macOS' and `notify-send` on Linux; where there is none, the app says it when it is opened.
* Sweeps, a weighted goal (1.62): *Decide* does not compare a score of several outputs - it names the goal and leads to its ranking. A study file made by a newer version is refused (not opened in part). Changes in the middle of a study were tried on one table; several tables, Monte Carlo rounds and a farm launcher were not.
* The keyboard (1.62): at 200 % text size the session's name overlaps *File* in the top row. The pictures of maps in these pages are from before 1.62.
* Sweeps, Monte Carlo and a round's results (1.61): *More samples for the leaders* (adaptive) works only when each sample is a run of its own (*One run per seed*); with *My program runs them* it is refused with that reason. No screen edits `monte_carlo.chance` (the study file or `study-set --set monte_carlo.chance=0.95`). The 95 % intervals are computed for the 10 leading sets only. With *Scenarios: one per point (sampled)* the extra seeds a leader gets come with freshly drawn scenarios. A round's table is not written again while the round runs - only when it ends or on *Read the results now*. A farm round merged by your program that only queues its runs also ends when as many result files as runs have come back - a program that writes extra files matching the pattern can end it early: set `status.done_glob` or name each result by `{{run_index}}`. *Reset ▸ Start over from round 1* numbers the runs from 1 again (`{{run_index}}`). *Stop now* may leave a half-written results file of a run it ended (check that run's file, or send the run again). Results files separated by `;` are not recognised in a round's collection (open them in Sweeps). The note of skipped empty lines is not shown again when a CSV over 20 MB is reopened from its cache.
* Sweeps, the goal's table: a limit is *at least* / *at most* on a numeric column; a category parameter, conditions in some scenarios only and *or* goals are set under *More on the goal*.
* The legend beside the plot is chosen by an estimate of the names' widths; a plot whose names fit only just may stay above with a third row - *Legend ▸ Beside the plot* keeps it there. Above the plot, the header may grow once when the values first appear (then it stays until the pointer leaves the plot).
* Your groups of signals are kept in the session by signal id: a group's signals from a file that is closed are left out of it until the file is open again; a layout template carries them by signal name (a file without one of the signals leaves it out).
* A made signal's *Change the formula…* is for formulas; the other operations (derivative, filter…) are made again in *Create signals*. A changed formula moves the signal to the end of the made signals' list.
* A coloured map track (by a state or a value) is drawn whole in 3D (not only the timeline's shown span); the value's colour scale runs from its lowest to its highest along that track.
* Sweeps: the Pareto levels are counted up to the tenth front; sets further back share level 11. With three or more objectives a Pareto chart shows two of them at a time (the front is the sets no other beats on all of them, so a front set can look beaten in one pair).
* The tab's band of state lanes (the flight mode, inside the top plot or - *Settings ▸ Look ▸ Mode band* - above the plots) is shown when the tab's time plots are in one column with X linked; with several columns each plot keeps its own lane.
* The faint copy of an object under the pointer on the map / in 3D follows time plots of the same tab only; the built-in *Flight* tab (map and 3D) has no time plot - add one to see it.
* A template keeps its default tabs; a line's dash chosen by hand (Inspector ▸ Line) is kept in the session, not in templates.
* In a segment comparison the difference view's times are since each segment's start: a click there does not move the cursor.
* Golden runs and Compare's tolerances are kept in the app's settings and in the tolerances file (*Save tolerances…*), not in a session or a template. The Compare panel pairs signals by name: a tolerances file's `"as"` (another name in the run) is used by `signalviewer-cli compare` and kept when the panel saves the file.
* Formulas keep a missing value missing unless *Missing values ▸ Bridge the gap* is chosen (a straight line between an input's values around its gap; a gap at a record's end stays missing); a sum, mean or norm in *Create signals* also offers to skip it.
* The data-quality summary is of a file as it was opened or read again; a file growing in live mode is not checked again as it grows. A state or event signal (a mode, a message) is checked for missing values only.
* The list of all events (modes, log events, findings, conditions, limits) is *Checks ▸ Events* of a flight log; for other files ] / [ and the command palette step through the conditions and limits.
* Tacview export (.acmi): the objects only (not the plots' other signals), 10 samples a second, the whole recording; a recording whose times are not Unix clock seconds starts at 2000-01-01 00:00 UTC in Tacview; an object without its own roll (drawn from its motion) is level. The file is plain text (Tacview also reads it zipped).
* A plain ground in metres (x / y, or a local position with no origin) is flat and has no place: no map, terrain, heights above the ground or sun of its own. Put on the real map (*Where is it?*), a recorded
  heading is turned with it, a recorded quaternion is not (it says so). Pairs of x and y are found by name only, and not from the command line or by the agents' tools.
* Object guesses read names only: an object whose position signals do not share a prefix (`lat`, `lon` alone, or `gpsLat` with `navLon`) is offered through *Advanced…* rather than found; a motion attitude has no roll.
* Local positions (NED / ENU): the origin is one point - the first valid sample of the origin signals. A PX4 origin that is reset during the flight (`ref_timestamp`) is not followed. A position in cm or mm is found but not added until it is converted to metres (ƒ); bare `x / y / z` with no frame word are not guessed (ROS `pose.position`). ArduPilot's lane quaternions (`XKQ`) are not paired with the lanes - their own roll / pitch / yaw are used.
* Altitudes are compared as recorded: ArduPilot's POS / GPS / ORGN heights are above sea level, a position converted from ECEF is above the ellipsoid - comparing the two shows the geoid height (about 18 - 20 m in Israel) as a constant vertical error.
* A map saved as HTML embeds the offline basemap for the tracks' area within about 15 MB (the file says which zoom levels it holds); online imagery is used only if it was on and already in the app's cache. The 3D view saves a PNG only.
* *Compare with similar…* reads names of one file; the same signal across files is the Compare panel. *One plot at a time* is a way to look, not part of a session or a report.
* The 3D camera On the object and the map's smoothness depend on the graphics: on software rendering (no GPU) the 3D view uses lighter settings.
* Line styles: opacity is not a line setting (a setpoint's faded look is automatic).
* A computer that cannot draw 3D (no WebGL) shows the Map as a still picture, at an angle or from above, at the cursor's time: no zoom, no clicks on it, no relation box, no measuring.
* The offline 3D page draws the ground as a flat local plane (no earth curvature) - right for a flight of tens of kilometres, increasingly off beyond ~100 km.
* MGRS covers 80° S to 84° N; near the poles (the UPS grid) positions are shown in decimal degrees.
* Places: KML styles, folders and time spans are not imported (the shapes and names are); a polygon's holes are left out. Lines and areas are drawn 2 m over the ground in the light mode.
* *The run at a glance* holds at most four numbers per run.
* *Parameters ▸ Compare with* compares two files at a time; a parameter changed during the run is compared by its first and last value.
* My maps take raster tiles only (PNG / JPEG / WebP MBTiles, XYZ / TMS servers); vector (pbf) MBTiles and WMS are not read. *Keep this area offline…* is offered only where the map's terms allow bulk downloads (the ground heights and your own servers), not for OpenStreetMap, Esri or OpenTopoMap.
* The height profile's ground is as fine as the heights the app has there (the bundled grids, `.hgt` files, kept areas); where it is coarse the profile says so.
* Story mode picks at most 12 moments; the reference object's track gives the computed ones (the other objects only through the pair).
* MATLAB objects - a Simulink `Dataset` (`logsout`), a `SimulationOutput`, `timeseries`, `timetable` - are stored in MATLAB's own class format, which only MATLAB reads: the app names them when the file opens; `tools/matlab/sv_export.m` (run in MATLAB) saves them as plain structs it reads, each signal on its own time.
* The automatic research (*any data*) finds commanded / measured pairs by their names (`_cmd`, `Des…`, `…_ref`, `setpoint`…); a pair named otherwise is named in *Checks ▸ What the names told ▸ Add a pair…*, or judged by a `track` / `settle` requirement in a checks file or a profile. Its step metrics need a command that steps and holds for half a second.
* Compare's *≈ noise* (1.38) reads a signal's noise from one sample to the next: a signal smoothed or interpolated
  before it was recorded reads less noise than it has, so its differences read as more than noise.
* The report's `[[requirements]]` plots the first four failures (`| top N` for more, `| table` for none); a checks file
  is found beside each recording (`<name>.checks.json`, else `checks.json` in its folder); in the app a file from
  elsewhere is copied there (*Checks ▸ Files kept beside the recording*), the command line takes `--checks FILE`.
* Decoding templates (1.40) are matched by signal names in one file: a stream whose TX and RX were in two files is not
  saved as a template (define it again in each file).
* The analyses run in worker processes since 1.40 (messages, channels, decoding): the first one after the app starts
  waits about a second while its process starts; computations made of NumPy calls (statistics, FFT, comparisons) still
  run in the server's threads - they leave Python's lock to the screen's requests while NumPy works.
* A Python measure of a folder summary runs in the same process as the Python operations, one file at a time; a slow
  one is stopped after 2 minutes per file (that file named, the rest go on).
* The attitude view (Attitude plot type) is not drawn in reports or HTML pages - the map's 3D view carries the
  attitudes there. The 3D page has no video and no cockpit view (it says so in its footer).
* Events found by themselves are worked out per file from its names: a loop not in control is a likely reading (a mode
  where the response goes its own way most of the time, or a frozen command it does not close on), said as such; the
  navigation check needs the IMU's accelerometers in the body frame (forward, right, down).
* *Why are they different?*: a study whose folder is moved or renamed while it searches keeps the mark that says it is running. The command line is refused there until Signal Viewer opens the study in its new place, or is closed.
* *Why are they different?* with a random program that jumps now and then between far levels (measured: 2 runs in 10, by 70 % of the difference): nearly always *cannot tell*. Of the few answers it does give, up to about 2 in 100 were not right - mostly an input that works the other way was not said.
