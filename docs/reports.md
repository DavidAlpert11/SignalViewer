---
description: "Write a test or flight report from ready-made parts or in Markdown / LaTeX, and send it as offline HTML, PDF, Word, an Overleaf project or a live Confluence page."
---

# Writing a report

Since 1.31 a report is a document you write - like Markdown - with your plots, tabs and values in it.
**Report** at the top, beside the areas (*Recordings · Sweeps · Report* - one document for all of them), opens it in place of the plots (the same button goes back); you write on the left,
the page it makes is shown on the right as you type, and **HTML**, **PDF** and **Word** save it.

```markdown
# Flight 12 - heavy payload

Roll peaked at **{{ max(Roll) :.1f }}°** at {{ tmax(Roll) :.1f }} s.
The roll error while gusting was {{ rms(Roll - DesRoll, when="Gust") :.2f }}°.

[[Attitude.Roll]]

[[Attitude.Motors | 30..60, no table]]

$$\omega_n = \sqrt{k_p / J}$$
```

A report made before 1.31 (the Report panel's title, introduction, plots and summary) opens as the document that
form made - the same parts in the same order - and only changes when you edit it.

## Plots and tabs: `[[ ]]`

| Write | Puts in |
|---|---|
| `[[Attitude]]` | every plot of the tab *Attitude* (as the old report did: plots unticked there stay out) |
| `[[Attitude.Roll]]` | the plot titled *Roll* in that tab |
| `[[tab2.plot3]]` | by position, when a tab or plot has no name |
| `[[Attitude.Roll \| 10..60]]` | only 10 - 60 s (the plot and its statistics) |
| `[[… \| all]]` | the whole recording (otherwise: the zoom the plot has now) |
| `[[… \| no table]]` / `[[… \| table only]]` | the plot without its statistics table / the table alone |
| `[[… \| landscape]]` | A map on the illustrated ground instead of the drawing; its caption says that houses and fields are not real |
| `[[notes]]` `[[findings]]` | the notes; the findings with their status - an event of Checks ▸ Events marked ☆ (or *Mark the warnings*) is one, over its time (1.50) |
| `[[investigation]]` `[[process]]` `[[verdict]]` | the investigation's sections, the process in brief, Compare's verdict |

A plot goes on a line of its own. You do not have to type them: the **Insert** list on the left puts a tab or a
plot where the cursor is (click, or drag it into the text), and a plot's ⋯ menu / a tab's right-click menu have
**Add to report**. Typing `[[` offers the names (Tab takes the first).

A plot comes out as the screen shows it (1.58): with two or more recordings open each line is named with its
recording's tag and name (*Speed · B run_b.csv*, a joined recording's own name) in its colour and line style; a
recording hidden with the eye is not drawn and the plot says so under it (*Not drawn: C run_c.csv - hidden with the
eye*); *Highlight one recording* is drawn as in the app (the others thin and grey) and said; the conditions shown on
the plot (*Find ▸* results, Investigate's, a gimbal lock) are shaded in their colour and named; a frequency response's
gain and phase carry the app's note (trust them where the coherence is high) and no table of time statistics.

## Values: `{{ }}`

Signals are written by name, as in formulas (`Roll`, `{Motor 3}`, `{flight_b.bin:Roll}` when two files have one).
Every value is computed on **every sample** - never on what a plot draws.

| Write | Gives |
|---|---|
| `{{ max(Roll) }}` | a statistic: `max min mean rms std range first final samples duration tmax tmin absmax integral` |
| `{{ mean(Speed, 10, 60) }}` | over 10 - 60 s |
| `{{ rms(Roll - DesRoll) }}` | of a formula (the same formulas as *Create signals*) |
| `{{ mean(Speed, when="Cruise") }}` | only while a condition (Investigate) holds |
| `{{ at(Roll, 12.5) }}` | the value at a time, as the cursor reads it (interpolated; a state: the value in force) (1.58) |
| `{{ stretches("Gust") }}` / `{{ holds("Gust") }}` | how many times a condition held / for how many seconds |
| `{{ peak = max(Roll) }}` then `{{ peak * 2 }}` | a variable (defined silently, used further on) |
| `{{ max(Roll) :.2f }}` | a format after a colon: `.2f` two decimals, `.3g` three digits, `,d` thousands |

Without a format a value has about four significant digits. *Value…* in the Insert list writes one for you - a
signal, a statistic, the whole recording / between the cursors / what the plot shows (written as numbers, so the
report does not move with the cursors) and an optional condition.

**The Inspector's numbers in the report (1.58).** The report button at the top of the Inspector's *Cursor values*
(beside *Copy*, also Ctrl+K ▸ *Add these numbers to the report*) adds a table: with two cursors, each line's value at
T1 and at T2, Δ, min, max, mean and RMS between them, with ΔT and 1/ΔT in its heading; with one cursor, the values
there; with none, the statistics over the window shown. They are written as values (`at()`, `mean(Speed, 5, 20)`, a
line's scale, offset and time offset as drawn) - the Inspector's numbers, computed again on every sample when the
report is made, and still right when the report is made on another recording.

**A delay in the report.** *Delay and correlation*'s message has **Add to report**: its sentence (*Speed · B
run_b.csv follows Speed · A run_a.csv by 0.18 s (r = 0.93) - between 5 and 20 s*) in the report's language.

***What changed?* in the report.** Its **Add to report** (beside *Delay*) writes the answer as it stands: the span and
recording, the verdict's sentence and the signals shown with their first change, direction and how likely they matter.

**Saving from anywhere.** Ctrl+K ▸ *Save the report as PDF* (*Word*, *HTML*) opens the report and saves it as its own
buttons do; *Help ▸ What can it do? · How do I…? · What's new* (its *How do I…?* tab) answers "Send what I see as a PDF", "Add the numbers between the cursors to the
report", "Make a report for three recordings" and "Put a delay in the report".


## Ready reports and ready-made parts (1.32)

The **Insert** list on the left starts with what the open files have, found by the signals' names - any recording,
not one format:

![The ready-made parts beside the text, and the automatic report's What to look at](images/48_report_parts.png)

**A report nobody wrote yet offers the automatic report itself**: a card at the top - *Make the automatic report of
<file>* (one click, one Undo back) or *Start empty*.

**Ready reports** - one click writes a whole report made of parts. Four, and only the ones that fit what is open:

| Ready report | Offered | What it writes |
|---|---|---|
| *Automatic report* | always (with tables open in Sweeps and no recording, the Sweeps report is it) | everything found - see below |
| *Comparison of the files* | exactly two files open | what changed: the signals that differ and the central region of the change, the checks that pass in one and fail in the other (`[[comparison]]`), and for two runs of one set-up *Where the two runs parted* (`[[parted | top 10]]`) |
| *Flight end to end* | a recording with the guidance-navigation-control chain | what the recording is and its files under the title; the trajectory, the 6-DOF, the sensors, the navigation, the guidance, the control in that order, each section folding; several flights - chosen by their ticks - each in its own section, then *Comparison of the scenarios* (`[[chain scenarios]]`) |
| *Sweeps report* | a table or a study open in Sweeps | the answer of each table |

A *Lab sheet* is offered where a checks file is beside a recording (see below). Any part takes `\| of NAME` to read
one of the open recordings.

**The automatic report: findings first, paperwork last** (1.62). It opens with the verdict, what stands out and the
key numbers - the first page alone answers. Then only the sections that have something to say, in this order; the
method, the hashes, how to reproduce and the *Reviewed by* line are the last section, *How it was checked*.

**The order of weight** is one rule for any recording: a point the run was sent to and missed comes first; everything else by how many
times over its usual it was (its own quiet level, the GNSS's usual error, the bound the check has) and for how much of the recording.
With a checks file or a chosen profile the failed criteria come first. Nothing is called a failure without a limit that was given.

| Open | The sections |
|---|---|
| one recording | the first screen: at most three sentences - what departed, in tiers (an aim missed, the navigation, what did not follow its command, then limits and missing samples; inside a tier the peak against the signal's own usual) - how near the target it came, what was not checked, and one picture (the run in 3D with its waypoints and target, the whole run with the first departure marked and one press to zoom to it; else a plot of it) · *Results* · *Data quality* · *Departures and what came with them* · *What happened, in time order* (modes, departures, resets, take-off) · *Messages* · *Commanded vs actual* · then ***Reference***, closed on the page and at the end in PDF and Word: *Which part is off or limited* (the chain) · *What the automatic checks found* · *Navigation, in numbers* · *The scenario* (the track, the states along it) · *The recording's statistics* · *Coverage* · *How to reproduce* · *How it was checked* |
| recordings of different things | a line per recording - good or bad, against what, where - then a section for each, the report it has alone. Two recordings are of one kind when half the signals of the smaller have the same names; only those are compared. *About*, in the top row, makes the report of one of them |
| two of one kind | the same, and the first page says what changed (*Between the files*); *Differences between the files* comes first; the tracks on one map; one statistics table with a column per file. With a tolerances file beside a model and its test, *Fidelity* judges the pair instead |
| three or more of one kind | the several-runs report (the command line's `--runs` writes the same): *Across the runs* (each check's pass rate, the worst run, the intermittent checks - `[[campaign]]`) · *Results* · *The runs side by side* · *What sets the different runs apart* (five runs or more) · *Observations* as one table over the runs · *The tracks together* · *Differences between the files* · *How it was checked*. Nothing per file: no statistics, states or tracking of each run |

A section is written only when it applies: *Results* and *Coverage* with something declared (a checks file, a profile
you chose); *Data quality* when a recording is in doubt or a verdict was affected (else the method's line says
*data quality: usable*); the profile's paragraph when a kind is guessed or chosen; *Navigation* with two objects in
one recording; *Capability across the runs* (`[[campaign cpk]]`) from 30 runs. One builder writes the ready reports,
the same the command line's `report --auto` uses (*Verification*, *Control review*, *Navigation review*, *Link
review*, *Full flight / test report*, and since 1.62 *Several runs* and *Recordings and Sweeps together* became the
automatic report - a report written from them still opens, and every part's name still reads). A report nobody
wrote yet is replaced; otherwise the parts go in where the cursor is. Edit the result like any text - delete a part,
move it, write around it.

**The library** lists your own things first - the session's **tabs and plots**, **a value** - then the ready-made
parts by category, one entry per part. A category the open files have nothing for is not listed; one line under the
list names them (*Not in these files: …*). A part's options (`| table`, `| tol 2`, `| position`) and the rarely used
parts are typed - the editor's **?** lists them. *Opening and verification* has **Judge as** - the kind of vehicle
whose limits judge the recording; the ready reports are written with it.

**Save as my report template…** (the report's ⚙, with *Export my templates…* / *Import templates…*) keeps your report
under a name and offers it again in any
session (★ under Ready reports); **My parts** (at the end of the list) keeps any piece you select in the text - a paragraph, a table, a few
parts with their options - under a name, one click into any report; a session template saved from the template library carries the report too, and opening it on the next
recording brings the report (only when that session has no report of its own yet).

**Saving the report**: one control at the top right - **Save as HTML** (the page: every plot live, opens anywhere),
and beside it PDF, Word, a presentation, **Markdown** (1.62: the text with the plots as pictures in a folder beside
it - what `report --format md` writes), a Confluence page, a LaTeX project. The report's language is chosen beside
it; the ⚙ has the source (Markdown or LaTeX), the theme, your templates, *Empty* and *Back to the report made from
the open tabs*.

**Report templates** (1.45): the ready reports are templates for a whole round of work - the *Automatic report*
(every part the open recordings have - with tables open in Sweeps too, *The tuning (Sweeps)* in it) and *Sweeps report* (the answer of the table open in Sweeps - with several tables open, a section for each,
`[[sweep NAME]]`).
A template names no file: each part fills from what is open when the report is made, and a part with nothing open
says so in its place - so keep it (*Save as my report template…*), then on the next flight open the recordings in
Recordings and the table in Sweeps, and pick it under Ready reports (★). A report with `[[sweep]]` opened before
Sweeps was visited opens the last studies by itself. **Help → Examples → a report and its template** opens the test mission on its data and its line keeps the report as your template; the Sweeps report is its last step (a table of tuning runs beside the recordings).
Opened from Sweeps (the top row's *Report*) on a report nobody wrote yet, the Report offers the Sweeps report first -
*Start with the Sweeps report*, one click, one Undo back; a report you wrote is never replaced. The Report is an
area of its own: Recordings' tool rail (Data, Create, Compare…) is not beside it - *Recordings* in the top row goes back.

**What opens a report.** `[[bottomline]]` - one opener for every kind of report: pass / fail against what was
declared (with nothing declared it says so in one line and counts the observations), the top events, what the chain
and the comparison found, the key numbers at a glance. In a document that has `[[method]]` the hashes, the report's
id, what it was checked against and the sign-off line are said there, at the end. `[[answer]]` (one computed
sentence and the key numbers) and `[[summary]]` (*What to look at*: the parts' findings, worst first, each linked)
are the older openers - they still work, typed; the library lists the one.

**Which part compares files.** Each answers its own question:

| The question | Part |
|---|---|
| what differs between the files, and by how much (and where most) | `[[differences]]` |
| which signals parted first after one input changed, and in what order | `[[parted]]` |
| which checks pass in one run and fail in the other | `[[comparison]]` |
| does the test follow the model, signal by signal, on an aligned clock (against a tolerances file) | `[[fidelity]]` |
| does the test follow the model, element by element through the guidance-navigation-control chain | `[[chain fidelity]]` |
| many runs side by side - which ones stand apart, and why | `[[runs]]` |

**Ready-made parts**, by category - each one click (or drag) into the text:

| Write | Puts in |
|---|---|
| `[[requirements]]` | **the verification** (1.38): each run against its checks file (`<name>.checks.json` beside it, else `checks.json` in its folder - what *Checks* and `signalviewer-cli check` read): the verdict, a row per requirement (a column per run for two to four runs; above four - a class's submissions, a Monte-Carlo folder - a row per run, a column per requirement with the measured value and ✔ / ✖, and how many it meets), what was measured against its limit, and each failure drawn on its signal as *Checks* draws it - the limit, the part beyond it and how far, under one headline (settling, overshoot, a limit, following a command; the other kinds as a plot around where it failed). `| table` for the table only, `| failures` for only the runs that fail. The *Automatic report* puts it right after the answer, and ends with how to reproduce the verdict from the command line |
| `[[overview]]` | **the recording, whatever it holds** (not only flight logs): each file's signals, duration and rate, its data quality (missing values, gaps, repeated or backward time stamps, rate changes), every numeric signal's min / max / mean / std on all its samples, its state signals, and its signals plotted - one file: every signal in the file's order, those of one unit (`[deg]`, `[V]`) that show in one range together, eight plots (`\| plots N` for more or fewer; what is left is said); several files: the first four signals, every file's line in one plot. `\| no quality` leaves its data-quality sentence out where `[[quality]]` says it in the same report. The automatic report always has it (with its quality sentence: it names the signals and reads repeated time stamps and rate changes, which the gate does not) |
| `[[health]]` | **the automatic check** (1.50): what the app's own check finds in each open file, as in *Checks* - a flight log's health (vibration, clipping, GPS, battery, EKF, motors, board power, the log's errors), any file's (values that are not numbers, a signal that oscillates, commands and how their responses follow) and your own rules (a profile in the profiles folder): a line per file with how many problems and warnings, then a row per finding and when. Judged by the thresholds in force - Settings ▸ *Events found by themselves*, or the recording's thresholds file (Checks shows it); when they are not the defaults the part says where they came from and each one that differs. Its problems and warnings go to `[[summary]]` |
| `[[tracking]]` | **commanded vs actual**: every command and its measured value, paired by name (`DesRoll`/`Roll`, `roll_cmd`/`roll`, `alt_target`/`alt`, `x_setpoint`/`x`…) - RMS and largest error (and when), bias, delay, and for each step of the command the overshoot and settling time; a table, worst first, and the worst pairs plotted (the command dashed, the error on the right axis - the axis titled with its name and in its colour) |
| `[[tracking roll \| tol 2, outside 1%]]` | only the pairs named like *roll*; pass / fail: the error within ±2 for all but 1 % of the time |
| `[[navigation]]` | **navigation errors between objects**: each map object's position, velocity and attitude error against the reference - RMS, mean, 95 %, largest and when - and the worst plotted. The reference is guessed (a simulation's truth, else a receiver), shown in the list and changeable: `[[navigation \| ref GPS, position]]`. With several files, each file against its own reference |
| `[[states]]` `[[states Mode]]` `[[states \| times]]` | **the scenario**: each state signal (a mode, a phase, a status - text values) as a time line: every stretch, its duration and where it was (height, distance from the start); most time in, the changes; and for the file's first state (its phase) **each signal's mean in each state** (`times` leaves it out, as the automatic report does) - a table of the first 12 measurements against the states, on every sample and weighted by time (a bench run: speed, flow and pressure in IDLE / RAMP / STEADY). A state written twice (a mode's name and its number) is shown once |
| `[[stretches {Speed} > 12; Temp, Pressure]]` | **stretches together**: every stretch where a condition held (written as in the Conditions panel), lined up at its start as the app's occurrences view draws them - one line per stretch on all its samples, their mean and the band of one standard deviation around it, one plot per signal named after the `;` (none named: the condition's own signals); a table of each stretch's start, length and mean; the count, the total time and the longest. `| top N` (20), `| table`. The report library lists the session's conditions |
| `[[trajectory]]` | the track's facts - duration, distance travelled, farthest from the start, highest, fastest - and **the tracks on a map** (every file's, on the map layer the app shows; only map tiles already kept are used, else the offline world map). `\| 3d` (1.57): **the trajectory in 3D** instead - every object with a position (the 6-DOF, each navigation solution, the GPS as points) in one scene at its own position and attitude, a dot where the mode changed; turned and replayed in the page, a picture in PDF and Word |
| `[[gaps]]` | **the departures**: everything off its command, its reference, its aim or its own usual level on one clock, how far, against what, and what came and went with it (a source without samples, a motor at its limit, a vibration) - both ends must match, and a match in time is said as one, never as a cause; the largest are drawn under the modes. Options: `top N`, `table`, `quiet` |
| `[[moments]]` | **special moments** on one time line: the phases, every change of a state (*gps.status OK → LOST*), leaving and returning to the ground, highest, farthest, the largest tracking errors, a signal stuck or at its limit, a gap, a spike (one sample, or a burst of up to a quarter of a second that leaves and returns at once). `run`: what happened, in time order - the modes, the departures, a position that jumped, take-off and landing |
| `[[differences]]` | **the files compared** (two or more open): see below |
| `[[runs]]` `[[runs why]]` `[[runs max Temp > 60]]` | **several runs** (1.50): side by side - a row per run with the signals whose mean differs most, a run far from the others marked, those signals plotted with every run's line; and **what sets the runs where a result is different apart** - [below](#several-runs-what-sets-some-apart) |
| `[[parted]]` `[[parted A B \| from 2, to 8]]` | **where two runs parted**: which signals came apart first and in what order - [below](#two-runs-where-they-parted-what-changed-at-a-moment) |
| `[[changed FILE \| from 2, to 8]]` | **what changed first between two moments** of one recording - [below](#two-runs-where-they-parted-what-changed-at-a-moment) |
| `[[messages]]` | **the messages of a byte stream** (a serial link, a radio, a bus recorded byte by byte): see below |
| `[[sweep auto]]` | **a Sweeps table read by itself** (AR 4): before any goal or limit is set (and plain `[[sweep]]` on a table whose study has none) - the answer first (the best parameter set by its worst case over the scenarios, how often runs failed and where most), then *The table* (parameters, scenarios, results; runs with no result; whether every combination was run), *What moves each result* (the share of its spread each input explains alone, the parameters' against the scenarios', with the mean per value as a figure), *Failures* (a 0 / 1 result named crash, fail, abort... - the rate per value), *The sets that hold up* (each set's worst case, ranked; how many no other set beats on every result; directions guessed from the names - error, time, energy: smaller is better - and said so) and *What to try next* (a best value at the edge of the range tried, combinations never run, results the inputs move together). `[[sweep NAME auto]]` for one of several tables. The *Automatic report* adds it for every table open in Sweeps; `signalviewer-cli report --auto --sweep results.csv`. Example: `examples/sweeps/drone_tuning_auto_report.html` |
| `[[sweep]]` | **the answer of Sweeps** (1.41): what is open there - first the answer in words (how many combinations meet the limits of how many; the best set, its goal and its margin to each limit; when none holds, the limit that blocks and the closest set); since 1.57 by the question's shape - plainly **the best N** (`\| top N`, 5 by default) with each one's distance from every limit, in the column's own numbers and as a share of the limit; with two objectives or more **the Pareto front** (★ the balanced set); with design choices **the best of each option**; with working assumptions **what another one gives** - and the long details after them under one folded *The details*: a table's question, how the answer was reached, the journal, the figures on screen, the best parameter sets and where it comes from; with a study file open, the study's set-up, shared answer and rounds. Sweeps' *File ▾ → Report…* puts it here, by the table's name - `[[sweep NAME]]` (any table open in Sweeps, the extension optional; plain `[[sweep]]` is the active one), so several tables sit in one report beside the recordings' plots and changing the table in Sweeps does not change the report; a name not open says so in its place. `[[sweep \| table]]`: the best sets only; `[[sweep across KEY]]` / `[[sweep NAME across KEY]]`: one part of Decide (`sensitivity`: each working assumption alone wrong; in the HTML page its charts are live - the mouse shows each point, a legend entry hides its set, Ctrl+wheel zooms). Opened before Sweeps was (a reload, a session), the report opens the last studies by itself 1.50: `[[sweep why COLUMN]]` / `[[sweep why COLUMN > 3]]` - which other columns set the rows where a column is different apart |
| `[[chain]]` `[[chain guidance]]` `[[chain table]]` | **the guidance-navigation-control chain end to end** (N16): per recording with two stages of the chain or more, a section per stage - the physics model (6-DOF) on its own (its abnormal events), the model's data (each datum against its physical rule; a parameters file beside the recording, `<name>.model.json` / `.csv` / `.m`), the sensors against the truth (bias, noise, delay, rate, gaps), the navigation (against the truth, itself, its IMU and the IMU + GPS track; in doubt when its error lasts beyond 3 × the usual error of the vehicle's GNSS or beyond the uncertainty the filter logged, or did not come back after a lost GNSS did - what it does while the GNSS is lost is told, not judged; of several runs only one unlike the others is marked), guidance, control and servo loops (how each follows, per mode; the path against its waypoints and target; the speed weight), the mixer (its type and each output's fit) - since 1.55 (GN) each stage in full: the path against every waypoint of the mission (reached, missed, in order, its altitude, each leg's cross-track, circles, a plan the vehicle cannot fly), every navigation solution (also in metres from an origin; two or three lanes: their spread and which one was flown on; resets; innovations) and each IMU axis (bias, scale, noise, delay; two signals a unit's factor apart said), guidance and control per mode with their command chain (what entered and left at each mode change, settling, chatter, a command at its limit, the acceleration achieved, a P / I / D term's share and wind-up), the mixer's round trip (through its pseudo-inverse and the model file's `mixer.<output>.<axis>` or `mixer.<motor>.x / y / spin`: which output is which, each axis' sign, the axis given up at the stops), units / frames / wrapping between the stages (one finding per mismatch, naming both signals) - and **the final table**: every element, sound / limitation / doubtful / error / not checked, and why. `[[chain STAGE]]`: one stage (`sixdof`, `model`, `sensors`, `navigation`, `guidance`, `control`, `actuators`, `mixer`); `[[chain table]]`: the table and its verdict only; `[[chain strip]]`: the stages in one line, each with a dot for its worst finding and a link that opens its own section (put it first: it is the answer); `\| top N`: how many loops are plotted per stage, `\| table`: no plots. Judged by the thresholds in force - Settings ▸ *Events found by themselves*, or the recording's thresholds file (Checks shows it); when they are not the defaults the part says where they came from and each one that differs. With `[[profile KIND]]` in the document (or `/api/chain`'s `profile`) the chain is judged by that platform's limits (GN8b): roll, pitch, load factor, angle of attack, speed; what is not asked of it not judged; a kind that does not fly not checked against the ground or continued as a fall; a mixer the kind does not have a doubt - your own thresholds still win; without one the part says what the names suggest. Since 1.57 `[[chain sensors]]` also draws each vector sensor three plots in a row against what the navigation says it should read (the accelerometers against its specific force, the gyros against its body rates, the GPS north / east / height), and `[[chain navigation]]` each solution's position, velocity and attitude against the 6-DOF, each 3 × 2 - the value | the error with its bound (`\| table`: none). The ready report *Flight end to end* is made of them |
| `[[chain response]]` | **the frequency response** (GN7): every frequency sweep in the recording - a chirp in a loop's command or a mixer input, found by itself, or ArduPilot's System ID (SIDD / SIDS) - its gain, phase and coherence point by point (a frequency the coherence does not support is not judged), the bandwidth, the delay, the resonances, the margins of a closed loop (L = T / (1 - T) when its low frequencies are at 0 dB), the plan against what was swept, two sweeps of one path; for a sweep into the mixer, whether the loop above it was closed around it. A swept loop's tracking is judged outside the sweep. Not the *Sweeps* area (a table of runs) |
| `[[chain imu]]` | **the IMU alone against the navigation** (INS1): for each navigation solution, its IMU integrated alone - no GPS - from the solution's own start (position, velocity, turned by its attitude): how far it is after 10, 30, 60 and 120 s, horizontally and vertically, how long it stays within the navigation bound, and the accelerometer bias that drift is worth; a plot of the horizontal distance against the bound and the vertical drift. An observation: dead reckoning always drifts - only a drift worth more than any accelerometer's bias (*Accelerometer bias*, Settings) is doubtful: the attitude or the axes are off. Also in `[[chain navigation]]`. |
| `[[chain method]]` | **what is checked, and how** - the opening of an end-to-end report, the same for any vehicle: the principle, then per stage what is checked, how, against which bounds, whether the recording has it and what to record when it does not |
| `[[chain mission]]` `[[chain fidelity]]` `[[chain identify]]` | **an inspection mission and the model against reality** ([guide](inspection.md)): `mission` - per recording with a site file beside it, the points inspected (and why each of the others was not), the nearest to each body, what the vehicle believes against what it did, the coverage and the distance over time, the path on a map with the structure; with several recordings one row each and the share that reached the coverage / collided, with its 95 % interval. `fidelity` - the first recording (the simulation) against the next (the test), element by element (signal by signal on an aligned clock: `[[fidelity]]`): every measure of an element both have, the ones more than 30 % apart first, each with what in the model to check. `[[chain mission \| table]]`: no plots |
| `[[fidelity]]` | **the reference against the test** (TM6) - signal by signal; element by element through the chain: `[[chain fidelity]]`: two recordings - a simulation and a flight - aligned on a command (`alignOn` in the tolerances file, or `| align SIGNAL`), then for each common signal NRMSE, the largest difference, the lag (how much later the test follows) and the correlation; the worst two overlaid; Theil's U and its split (bias / variance / covariance) folded. A verdict only against a tolerances file beside the recordings (the one `compare --tolerances` reads); without one, information only. The automatic report adds it for two files with such a file |
| `[[regression FILE]]` | **change against the baseline** (TM5): this report against an earlier one's `<report>.results.json` - ✖ newly failing, ✔ fixed, still failing, ~ moved (the margin by more than 10 % of the limit, or the limit itself), new and gone checks, each with its limit, before and now; the first page says it in one line. The command line: `report --against FILE` |
| `[[campaign]]` | **across the runs** (TM7): several runs judged by the same checks - each check's pass rate, how many runs passed and failed it, the worst run (the smallest margin) and its value, the runs it failed in, and **intermittent** checks (passing in some runs, failing in others); then each run's own verdict. The counts say they are per check × run. Without a checks file or a chosen profile it reads the suggested profile's limits and says they are observations ("outside", never ✖). The *Several runs* report opens with it |
| `[[campaign cpk]]` | the capability index of each check across the runs: Cpk = the mean margin / (3 × its standard deviation), one-sided (to the nearest limit) - only for a check judged in **30 runs or more**; with fewer it says so and computes nothing. The *Several runs* report puts it in the appendix |
| `[[comparison]]` | **what changed between the runs** (TM7), the change first: the checks failing only in the second run, only in the first, in both, then the ones that moved most (their margin by more than 10 % of the limit), each with its limit, both values, Δ and both margins; the unchanged ones counted. `\| base NAME` chooses the first run (A); every other run is a B. The *Comparison* report (and the automatic report of two files) opens with it |
| `[[profile KIND]]` | **the vehicle profile** (TM4): what the recording is judged against - `aircraft`, `uav`, `drone`, `missile`, `ship`, `vehicle` (the map's object kinds), `generic`, or your own profile file's name (`{"name": "heavy-lift", "base": "drone", "limits": {"vibration": 60}}` in `~/.signalviewer/profiles`). Each kind its own fit: a drone's roll, pitch, climb rate and vibration; an aircraft's bank, pitch, load factor; a missile's load factor and angle of attack; a ship's roll, pitch, speed and cross-track; a ground vehicle's roll, lateral acceleration, speed and cross-track - and what is not asked of it said. Written anywhere in the document it judges every part; a pass shows how close it came. `[[profile]]` alone: the kind the names suggest, its limits as observations. An object on the map set to a kind (other than the default aircraft) chooses it for the automatic report |
| `[[bottomline]]` | **the verdict** (TM3): the opening of a verification report - ✔ PASS / ✖ FAIL / ? INCONCLUSIVE / – NOT EVALUATED, or *No limit was given* with what departed, in tiers: aims, navigation, control, limits and sensors (three at most); *Automatic - not reviewed* and the files at the very top; what it was checked against and the stretch judged (airborne / armed); the failed criteria with the measured value; what was not checked; the key numbers; in a delivered file *Reviewed by / Disposition / Date* to fill in. Only a declared criterion (a checks file, a profile you wrote) can fail; what the app finds by itself is an observation (⚠). The automatic report opens with it |
| `[[verdicts]]` | **Results**: every declared criterion - verdict, criterion, measured, limit, margin (positive inside), time, run, source (file and revision), worst first, with the counts under it; `| all` adds the app's own observations |
| `[[coverage]]` | **Coverage**: per run how many criteria, judged, not evaluated, only partly checkable, and the stretch of the recording judged; why each one could not be evaluated |
| `[[quality]]` | **Data quality**, a gate: per run the signals with gaps, the time lost in gaps, time going back, missing values (the Data quality panel's check). A recording in doubt makes a Pass *inconclusive* |
| `[[method]]` | **How it was checked**: what each verdict means, what can fail, when it was judged, the configuration (files and checks with their hashes) and the command that makes the report again. The same `<report>.results.json` is written beside the report |
| `[[answer]]` | **the answer, computed** (AR 1): one sentence from what the other parts found - how many problems, the largest quoted with a link to where it was found, and the warnings; else the points to check; else *nothing out of the ordinary* - and **At a glance**: the key numbers the parts know (duration, distance, highest above the start, fastest, the mode most of the time, the requirements met). The automatic report and the ready reports open with it, then `[[summary]]` |
| `[[summary]]` | **what to look at**: the most important things the other parts found, worst first (seven; a line says how many more) - put it at the top. A flag that repeats - one signal several times, or several signals within two seconds - is one line |
| `[[toc]]` | **a table of contents**: the report's headings (`##`, `###`) - those the parts write too - as links that jump to them in the page |
| `[[plot Roll, DesRoll \| 10..60]]` | a plot made from names, in no tab; a name in several files is drawn from each; `[[plot xy Lon, Lat]]` |

![The trajectory part: both runs' tracks on the map, then the special moments](images/51_report_map.png)

**A map or a 3D view of a tab in the report** carries its trail: the picture (PDF, Word, PNG) draws only the trail set on the
map's *Trail* slider (the rest faint when *The rest faint* is on), and the HTML report's map and 3D pages start on it and
have the same *Trail* slider and *Whole track* button under their time slider.

![The ready report *End to end*: the final table - which part has errors or limitations, each element sound, doubtful or error, and why](images/64_chain_report.png){ .sv-shot loading=lazy }

Options after `|`, separated by commas: `top 5` (how many plotted), `table` (tables only), `tol 2`, `outside 1%`,
`skip yaw`, `ref NAME`, `base FILE`, `position` / `velocity` / `attitude`, `min 2s` (states shorter than that not
listed). A part that finds nothing says so in one line; an unknown option is a red ⚠ that lists the known ones.
Every number is computed on every sample.

### Messages in a byte stream

A signal that holds a link's bytes one by one (whole numbers 0..255) - or columns `byte_0 … byte_N` with one
message per row - is decoded by itself: the **header** (the 2-byte pair that recurs and frames best), how a
message's **length** is known (a length byte at offset 2-4, else its type, else one fixed length), the **type**
byte (few values, the one that decides the length), and the **checksum** in the last 1 or 2 bytes (sum8, xor8,
−sum8, ~sum8 with or without the header, CRC-16 CCITT, CRC-16 Modbus, Fletcher-16 as UBX - the one most messages
match). A message that does not end where the next header starts and fails its checksum is broken: the decoder
resyncs to the next header and counts it.

`[[messages]]` opens with **the totals** (1.57) - how many messages in all, of how many types, the bytes in no message, the checksum errors, the gaps, per stream and together - then writes, for each stream: its count in the words the Messages panel uses (*1,830 messages found: 1,827 good, 2 bad
checksum, 1 broken*), the checksum;
**the packet** - a table of what every message is made of: the fixed header, the byte that gives the length, the
byte that gives the message type (and its kinds), the payload of each kind, and whether there is a checksum (which,
over which bytes) - written once per distinct framing (the same stream in a second file says *the same as in …*); a
table per message type - count, share, length, rate, period and jitter, the longest interval,
first and last, checksum errors; **the order** (the sequence that repeats, e.g. `0x20 0x10 0x20 0x20 0x20 0x20`,
else the commonest transitions; the messages as they came are the plot of the type over the first seconds). A message
type is written by the name you gave it in the Messages panel's step 3 - `SETPOINT (0x20)` - and by its byte alone
while it has none; **the gaps** (no messages for 1.5 s from 18 s); and one plot per quantity with
every stream's lines: *messages per second by type* (a dropout falls to zero), *the interval between messages of
a type*, *the checksum errors*; and (1.57) three **histograms** of every one of them - the time between two messages of each type (its shape: one rate, bursts, lost messages), the time a request waited for its answer, how long a message took on the line. Checksum errors and gaps go to `[[summary]]`.

**Both directions of a link** - two streams of one file (TX and RX, or one signal split by its direction column) -
are put together: **which message answers which** (a reply is a message in the other direction within 0.5 s that
echoes a byte of the request - a sequence number, an id - or, for rare messages like a handshake's, the next one that
always answers; streaming messages sent on their own clock have none), how many requests were **answered**,
**unanswered** (and when), **sent again** before an answer (a retry), replies without a request, the **reply latency**
per pair (mean, 95 %, largest and when) and a plot of it over time; and **the handshake** - the opening exchange in
order (*TX 0x01 → RX 0x81 → TX 0x02 → RX 0x82*) and every time it comes again (a reconnect).

A link recorded **both ways in one signal**, with a column beside it that says whose byte it is (`dir` with TX /
RX, `direction`, `port`, `channel`…), is split: each direction is its own stream. Anything can be forced:
`[[messages | header AA55, checksum sum8]]` (`length N` / `type N`: the offset of that byte; `checksum none`).

In the **Messages** panel (on the left; or right-click a byte signal in the list → *Decode as messages…*), open the stream and say what it
carries - **only TX**, **only RX**, **both, with a column that says the direction of each byte** (choose the
column and which of its values is TX), or - with two signals selected - **TX and RX, one signal each** - and, if you want, the header and the checksum. The definition is kept in the
session and used by `[[messages]]` (a signal not defined is still found by itself); *Add to the report* writes `[[messages <its name>]]` (several names with commas: `[[messages tx_byte, rx_byte]]`). *Plot the messages* shows in a new tab the bytes, the
message type, the length, the interval and the checksum good / bad - derived signals like any other, one line per
direction.
`[[overview]]` leaves a byte stream's bytes out of its statistics (they are not measurements).

*Help → Examples → a serial link, from bytes to signals* opens a demo (`examples/serial_link`): TX (header AA 55, a length
byte, sum8) and RX (header EB 90, CRC-16) as two signals, and the same link as one signal with a `dir` column -
with a handshake, commands answered by an ACK that echoes their sequence number, three commands lost, one sent
again, a few checksum errors, a broken length byte and a 1.5 s dropout followed by a reconnect - in the *Automatic report*
(its *Messages* section).

### Comparing files: the main differences and the central region of the change

![Two runs of one mission: the central region of the change, the signals ranked, where the files differ](images/49_report_differences.png)

`[[differences]]` compares every signal the files share (by name, whatever the unit's spelling) with the
**baseline** - the file whose name says so (*ref*, *baseline*, *golden*, *nominal*), else the first; the list
lets you choose another (`| base FILE`). Each signal is judged **against its own noise** - what two
samples of the same signal differ by, read from these recordings: beyond it (*12 × its noise*), within it, or *cannot
tell* with the reason. How large the difference is, is measured on every sample **as a share of how much the signal moves** (its 1st–99th percentile span - one spike does not set it):

- **overall** - over the whole common time;
- **in its region** - in the 1 % slices of time where it is largest. A signal the same everywhere but in one place
  has a small overall and a large value here: it is not lost among signals that differ a little all the time;
- its **region** (where the difference is above a quarter of its peak) and when it **first diverged** (left its
  own noise).

No share of a range decides what differs. Your own limits stay optional: `small 1%, large 5%` counts the signals by them too, and lists those above. The library's *Comparing files* has two fields beside the baseline - **Signals on top** (`top N`) and **A change counts from (%)** (`small X%`) - written into the part it inserts and into the ready reports; their defaults (6 and 2 %) are in Settings. Then: **the
central region of the change** - the window where the top signals' differences are largest together - and
which signal came first (the sentence of `[[parted]]`); a table of the top signals (one per family: *IMU.AccX/Y/Z* is one row); a plot of
*where the files differ* over the whole time; each top signal **zoomed on its own region** with every file's line;
states whose sequence differs (*OK → LOST → OK*); **parameters that differ** (a log's parameters, a file's
settings, numbers in the file names - often the cause); and the rest of the differences in a table at the end.
Time and counter signals are not compared; signals in one file only are listed.

### Two runs: where they parted, what changed at a moment

The same analyses as the app's *What changed?* and *Where they parted*, and as `signalviewer-cli changed` / `parted`,
**computed again every time the report is built** - a report written once and built on every new version of a model
(`signalviewer-cli report --doc my_report.md ref.csv new.csv --out report.html`; the example
`examples/param_change/param_change_report.md`). Earlier is a candidate, not a cause: where two runs parted shows how a
change spread, not what caused it - both parts say so. The same on the screen, step by step: [Two runs: why do they differ?](two-runs.md).

**An investigation case into the report.** Every *What changed?* and *Where they parted* asked in the app is kept as a
case (Investigate ▸ Cases); its ⋯ ▸ *Add to the report* puts it in with its name as the heading, its status and your
conclusion (the notes too when *Notes into the report too* is ticked), and its part either **as it is now** (frozen: the
part built once, its picture kept in the session, with when and from which files - for a closed investigation) or
**computed again each time** (live: the part's `[[ ]]`). A live case names its recordings by tag (`[[parted A B]]`) when
they are the first ones open, so the same text runs on any new pair; else by file name (the other way is the third row).

| Write | Gives |
|---|---|
| `[[parted]]` | the first two open recordings: A the first, B the second (the difference is A − B). **What differs in the inputs** (every constant of a signal both runs have whose values differ - often the parameter that was changed), the signals only one run has; **the ranking**, earliest first: when each signal parted (B's time; the range it lies in where the noise makes it uncertain), its largest A − B and when, A above or below B where it parted, its threshold and what set it (the noise, the precision its values are written with, or your `ignore`), and which earlier signal it follows (*the same shape, about N s behind* - a lag between the shapes, not the time between the two partings - or the order only); ties share a letter; **the heat map** - one row per ranked signal in the same order, colour = \|A − B\| against its threshold on a log scale (grey under it, warm from it up), the largest in each column of every sample, the parting marked with its uncertainty; then what was *already different at the span's start*, *the same*, and *left out* with the reason |
| `[[parted A B]]` | these two recordings - a name (the extension may be left out, `"a name with spaces"` in quotes) or the tag (A, B ...) |
| `\| align start` / `aligned` / `auto [SIGNAL]` / `state SIGNAL` | how A is lined up with B: from each one's start (default), as the files' times say, by matching a signal, or from the start of the same state |
| `\| from 2, to 8` / `\| event 30` | a span of B's time (a signal apart at its start is listed as already different), or from the start up to a moment |
| `\| signals Torque; Speed*` | only these (`;` between names; the unit may be left out; `*` patterns) |
| `\| story full` / `\| story off` | **What happened, in order**: after *what differs in the inputs*, *where to look first* (the first parting, and the first thing the other run did that the reference never did) and the account - one sentence per event, in time order: partings (a tie as one line, then the ones that follow), a signal leaving everything the reference did, two signals that tracked each other no longer tracking, a jump, a signal resting on its limit, a level or state switching (with when the other run switches, and the signal whose crossing schedules it), a difference running away, data stopping, a run ending early, an attitude's angles turning singular (the differences that follow folded under it as its artefact), and the cascade (what parts after it is a consequence); each with what it comes after. The brief account by default, every line with `story full`, none with `story off`. The same sentences as `signalviewer-cli parted` (`--full-story`). An order of events, never a cause. The heat map numbers the account's lines on its top edge; the ranking notes an artefact of the angles, what parts after the cascade, and the angle between the two runs' attitudes (a signal made here); the threshold shown is the one crossed at the parting |
| `\| reference B` | which run is the one that is fine (A by default): the account tells what the other one did |
| `\| ignore 2%` | the sensitivity: ignore differences smaller than this share of each signal's range (off by default) |
| `\| top N`, `\| table` | rows in the ranking (15); no heat map |
| `[[changed FILE \| from 2, to 8]]` | what changed first in FILE between two moments, each signal against its own usual level before `from`: the sentence of the verdict (how many changed, the first, the likeliest to matter), each signal's first change from the span's start, its direction, its size (× its usual noise) and how likely it is to matter - as *What changed?* adds it to the report |
| `\| compare OTHER`, `\| state SIGNAL` | the same analysis on another recording, its column beside each signal - lined up from its start, or from the start of the same state |
| `\| signals ...`, `\| top N` | as above (20 rows) |

### Several runs: what sets some apart

![Ten flights: the three where the vibration is above 20, and what sets them apart - the other axes, and one vehicle](images/66_report_runs.png)

A result is different in a few of the runs - a temperature that climbs, an overshoot, a battery that sags - and the
question is what those runs have in common. With the runs open together:

| Write | Asks |
|---|---|
| `[[runs]]` | the runs side by side: the signals whose mean differs most between them (against each signal's own range), one row per run; a run far from the others (five runs or more) in bold and named; the plots |
| `[[runs max Temp]]` | one result per run - `max`, `min`, `mean`, `rms`, `std`, `range`, `first`, `final`, `argmax`, `argmin`, `overshoot`, `settle`, as in the Runs matrix - and **which runs stand apart** in it: the largest gap in the sorted values splits the runs in two, when it is at least twice any other gap; the smaller side is "the different ones" |
| `[[runs max Temp > 60]]` | ... the different runs are the ones your rule names (`>`, `>=`, `<`, `<=`, `==`, `!=`) |
| `[[runs why]]` | the result is found too (five runs or more): the signal maximum, mean or final value that falls most clearly into two groups - a group of runs before one run alone |
| `\| pattern kp_{kp}_wind_{w}` | the parameters in the file names join the numbers asked (the Runs matrix's pattern) |
| `\| top N`, `\| table` | how many rows of the answer; only each run's result |

Then every other number of the runs is asked one question: **do exactly those runs sit apart in it?** The numbers
are each numeric signal's time mean, maximum, minimum, spread and final value - on all its samples -, the
recording's length, the parameters the file holds and the ones in its name. The answer is a table, the clearest
first:

- **all above / all below** - every different run is above (below) every other run, by a gap of at least half the
  other runs' own range;
- **mostly above / below (N spreads)** - the ranges overlap but the two groups' means are N pooled standard
  deviations apart (from 1);
- **one value** - every different run has one and the same value here (a parameter's setting) that only some of
  the others have, with how many. When two such numbers or more are found the part counts them **together**: *every
  one of the different rows has kp = 0.1, filter = 40, gusts = strong - and only 5 of the other 806 have all of
  these at once* - the corner of the parameters where it happens;
- **other values** - a text parameter: the different runs take values the others never take.

One row per signal (its best number), never the result's own signal. The result is plotted with every run's line -
the different runs in orange, the others in blue - and so are the top signals of the answer. When the result has
no two groups (it changes smoothly, or the rule names all or none of the runs), the part lists what the result
**rises and falls with** instead: the rank correlation (Spearman) of each number with it.

**It shows what goes with the difference, not its cause** - and the part says how sure that is: with 3 runs against
3 a number that means nothing separates them by luck 10 % of the time, with 1 against 5 a third of the time, and
hundreds of numbers are compared. More runs, or a rule that names more of them, make the answer firmer.

The same question of a **Sweeps table** - its rows are the runs, its columns the numbers: `[[sweep why overshoot]]`
or `[[sweep gains.csv why overshoot > 5]]`, on every row of the table, text columns too. From the command line:
`signalviewer-cli why table.csv --result overshoot` ([Command line](command-line.md#reports)); for more runs than
are comfortable to open, `signalviewer-cli summarize` makes the table from a folder, one file at a time.

![The same automatic report in Hebrew](images/50_report_parts_hebrew.png)

### The demo recordings

`examples/report_demo` has two recordings of one generic test mission (`tools/make_report_demo.py` writes them):
a scenario (`mission.phase`: IDLE, TAKEOFF, CRUISE, TURN, DESCENT, LAND), four commanded / measured pairs
(`ctrl.alt_cmd`/`ctrl.alt`, speed, roll with steps, pitch), three objects (`sim.*` the truth, `nav.*` the estimate,
`gps.*` the receiver) and a receiver status. `mission_gust.csv` is the same mission with a gust at 140–160 s and the
receiver lost at 150–170 s. **Help → Examples → a report and its template** opens both, plotted, and a line above the plots whose button writes
the automatic report; or open them yourself, *Report*, *Automatic report*.

**Other recordings:** the automatic report works on any open files - each part looks for what it needs by the
signals' names and is left out when it finds nothing. A car's, a bench's or a simulation's recording without
commands, positions or modes still gets the recording overview (signals, quality, statistics, plots), the
special moments (stuck or saturated signals, gaps, spikes, state changes) and, with two files or more, what
differs between them.

### A lab sheet

For a course: *Ready reports* ▸ **Lab sheet** (offered when a checks file is beside the recording) writes a sheet a student fills in - **The question** (yours to write:
what to show, on which signals, what it is judged by), an empty **Your answer**, the **requirements** judged on the
student's own recording (`[[requirements]]` - a checks file beside it, or `checks.json` in its folder), the
commanded / actual pairs when the names show some (`[[tracking]]`), the recording and a conclusion. Write the
question, then **Save as my report template…** - or save a session template from the template library, which keeps
the plots' layout with it. A student opens it on a run (*Report* ▸ the saved sheet, or the template on the recording)
and exports one PDF to hand in.

The same sheet on every submission, without the app: the report is Markdown - copy its text (Ctrl+A, Ctrl+C in the editor) into `lab_sheet.md` - and run

```bash
signalviewer-cli report --doc lab_sheet.md submissions/s01_cohen.csv --out s01_cohen.pdf
```

For written feedback on every submission at once, see [the per-student recipe](command-line.md#reports).

## The report's signature: logo, organisation, author

*Settings ▸ Reports ▸ Sign the reports* (off by default): an **organisation**, the **author** (empty: the computer's
user name), a **footer line** ("Company confidential") and a **logo** (PNG, JPG or SVG up to 512 KB, kept in the
app's settings folder). Every written report then carries them: the page (and its Confluence copy) shows the logo
and the organisation above the title - top-left, top-right in Hebrew - the author after the date, the footer line at
the end; PDF puts them in each page's header and foot, Word in its page header and footer - beside the report's
title and the page number, which PDF and Word show on every page, signed or not. *Keep mine in this
report* puts the signature in the report itself, so a template saved from it signs its reports whoever makes them
(a team's template); *Remove it* goes back to each user's own. An SVG logo reaches PDF and Word only where
`cairosvg` is installed (the page always shows it); the LaTeX project does not carry it.

## Tables and pictures from outside

**Paste a table** from Word, Excel, LibreOffice or a web page: it becomes a Markdown table (Hebrew kept; a merged
cell is repeated in the cells it covered, and a note says so); headings, lists, bold and italic from Word come too.
Ctrl+Shift+V pastes plain text. A slide or shapes copied from **PowerPoint** paste as their picture, and Word's text
with a picture in it as the text, then the picture (1.40). **A picture** - paste it (a screenshot), drop it on the text, or the 🖼 button -
is kept **inside the session** (made smaller, at most 2000 px; up to 5 MB each, 20 MB in all) and written
`![name](asset:…)`; it travels with the session and the template and goes into the page, the PDF and Word. A
picture can still be linked from a file: `![name](C:/pictures/rig.png)`.

## Writing

**The saved page reads in a minute** (RP2): the text before the first `##` heading - the answer, *What to look at* - is
always open; every `##` section, and every `###` inside it, is folded to one line - its heading, a dot with the worst
it holds (red an error, half amber a limitation, green sound) and its first sentence. A click opens it; *Open all* /
*Close all* at the top; a link to a heading (the `[[toc]]`, the problems list) opens its section. `[[summary]]` (*What to look at*)
links each finding to the section that found it (*details*), and the rest unfold in place (*and N more*). So write the answer
first and keep each section's first sentence its gist. The preview while you write, printing, PDF, Word and LaTeX
show everything open.

**A tab keeps its grid** (RP5): `[[Tab]]` of a tab laid out 2 by 2 or 2 by 3 is 2 by 2 or 2 by 3 on the page, with
the tab's column widths (wider than the text, so each plot keeps its room); a narrow screen shows one plot a row.
On paper (PDF, Word) a tab of two columns or more is two plots a row. One plot of a tab (`[[Tab.plot]]`) is one row.

**The report as a presentation** (RP8): *Export ▸ Presentation* makes a deck from the same text - nothing written twice.
*Short*: the title and the report's first line, *In short* (the rest of the answer, *What to look at*), then one slide
per `##` section - its first sentence and its key plot (a section that is only `###` parts, such as the chain's
stages, a slide for each). *Lecture*: every `##` and `###` section - its paragraphs as points (each one's first
sentence), its lists, formulas and a small table; each plot on a slide of its own. The full text goes into the speaker
notes. Each comes as **slides (HTML)** - one offline page: ← → or Space, F full screen, N the notes, P print (one slide a
page) - or as **PowerPoint** (.pptx, editable: titles, points, pictures, tables; Hebrew right to left). Every slide fits
its frame: the text is made smaller and a long table cut to the rows that fit (its last row says how many more); a
short deck's section without a plot shows its first points and its table; a section's plots, each on its slide, are named
after the plot. So write the answer first and each section's gist as its first sentence: the deck shows exactly that. Example:
`examples/ballistics/lecture_slides.html` (the lecture), and from the command line
`signalviewer-cli report mission_run.csv --doc mission_run_report.md --out mission.pptx` in `examples/gnc_end_to_end` (short).
The tab's states strip comes along (RP10): its states (flight mode, control mode...) are bands above the tab's top plot,
or above each plot of a grid - as the tab shows them.

`# Heading`, `**bold**`, `*italic*`, `` `code` ``, `- list`, `1. numbered`, tables (`| a | b |` then `|---|---|`),
`> quote`, callouts `> [!NOTE]` `> [!TIP]` `> [!WARNING]` `> [!IMPORTANT]` `> [!FINDING]`, a fold `> [!MORE] its title` (the lines under it open with a click in the page; printed, PDF and Word show them), `[a link](https://…)`,
a picture `![alt](C:/pictures/rig.png)` (put into the page; or pasted - see above), `---` a line, `\newpage` a page break (PDF, Word), and
math: `$x^2$` in a line, `$$ … $$` on its own (fractions, roots, sums, integrals, Greek letters - matplotlib's
mathtext, the same in the page, the PDF and Word). A formula mathtext cannot read - matrices, `aligned`, `cases`,
`\text{…}`, `\begin{align}` - is drawn by **this computer's LaTeX** when it has one (see below). Each paragraph reads
right-to-left when it starts in Hebrew, left-to-right in English.

**A comment** - `<!-- … -->`, on one line or several - stays in the text and is left out of the report, with any
`[[ ]]` or `{{ }}` in it. **Ctrl+/** (or the toolbar's **Insert ▾ → Comment**) makes the selected lines comments and back (`%` in a
LaTeX document).

**Keys in the editor:** **Ctrl+Z** goes back a whole run of typing, or a piece the app put in (bold, a plot from the
list, a paste), with the cursor where it was; **Ctrl+Y** (or Ctrl+Shift+Z) forward again - the app's ↶ ↷ in the top row undo the work.
**Ctrl+B** / **Ctrl+I** bold, italic; **Tab** / **Shift+Tab** indent the selected lines; **Alt+↑** / **Alt+↓** move
them; **Ctrl+Shift+D** duplicates them.

## LaTeX - as in Overleaf, offline

The report can be written in **LaTeX**, and LaTeX can go into a Markdown report. Everything runs on this computer,
with **nothing to install**: the app carries its own LaTeX (1.34) - the **Tectonic** engine (XeLaTeX) and a small bundle
of TeX Live files: what the reports need, Hebrew included, and the packages people reach for in Overleaf (`amsmath`,
`mathtools`, `graphicx`, `booktabs`, `tabularx`, `multirow`, `xcolor`, `hyperref`, `geometry`, `float`, `caption`,
`subcaption`, `enumitem`, `fancyhdr`, `titlesec`, `siunitx`, `listings`, TikZ, `microtype`…). A package it does not
have is named in the error. With **TeX Live**, **MiKTeX** or **MacTeX** on the computer the app uses that one first -
every package (MiKTeX offline: install its full set, or the packages you use, beforehand). The app finds TeX on the
PATH and where the installers put it; another folder: `SV_TEX=<folder>` or `"texDir"` in
`~/.signalviewer/settings.json`. A formula matplotlib cannot read and no TeX can draw is shown as **MathML** by the
page itself.

- **A LaTeX block in Markdown**: ` ```latex ` … ` ``` ` - anything LaTeX writes (`align`, matrices, a `tabular`, TikZ
  when installed) is drawn by TeX in the preview, the PDF and Word, and goes as it is into the LaTeX export. The
  toolbar's **Insert ▾ → A LaTeX block** puts one in (*Insert ▾* also holds a table, math, a callout, a page
  break, a picture and a comment).
- **Source → LaTeX** (the Report screen's ⚙): the report becomes a LaTeX document (`\documentclass…`) - your
  preamble, your packages, `\section`, `tabular`, `align`, `\includegraphics`. The app's references still work in it:
  `[[Attitude.Roll]]` is a figure (the plot as a vector PDF, every point counted), `[[Attitude]]` the whole tab, a
  ready-made part (`[[tracking]]`, `[[messages]]`, `[[summary]]`…) its sections and tables, `[[toc]]`
  `\tableofcontents`, `{{ max(Roll) }}` the number. The **preview is the PDF** LaTeX makes (a moment after you stop
  typing); an error says its **line** in your text - click it to go there. The app loads `graphicx`, `booktabs`,
  `longtable`, `xcolor`, `amsmath` and `hyperref` when your preamble has not. *Source → Markdown* goes back to the
  report made from the tabs (the LaTeX text stays in Undo).
- **PDF (LaTeX)** - the report typeset by this computer's LaTeX (XeLaTeX first: Hebrew, any system font; then
  LuaLaTeX, then pdfLaTeX - English only).
- **LaTeX (.zip)** - the report as a LaTeX project: `main.tex`, `figures/` (the plots as vector PDF, the pictures),
  `latexmkrc`. In Overleaf: *New project → Upload project* (it compiles with XeLaTeX by itself).

![The automatic report written in LaTeX: the source with its parts as references beside the 20-page PDF the computer's XeLaTeX made](images/57_report_latex.png){ .sv-shot loading=lazy }

A Hebrew report in LaTeX uses `polyglossia` (with `bidi`) and the first Hebrew font the computer has (David CLM, Frank
Ruehl CLM, Noto Serif Hebrew, Noto Sans Hebrew, Times New Roman, Arial…); English words in a Hebrew sentence are marked
`\textenglish{…}` by themselves.

## When something cannot be filled

A plot or tab that is not there, a signal of a file that is closed, a condition that does not exist: it shows as a
red ⚠ with the reason, in the preview and in the file - never an empty cell or an old number - and the head of the
screen counts them. Saving asks first. Each edit is one Undo step (after a pause in typing).
