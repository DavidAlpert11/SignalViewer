---
description: "Signal Viewer headless: info, export, checks with JUnit XML for CI, folder summaries and reports from the command line and Python; your own file formats."
---

# Command line, Python and file formats

Everything here works without the window, on a PC without a screen and in CI. `signalviewer-cli`
is installed by `pip install signalviewer`; from the source folder it is `python cli.py`.

Nothing to try it on yet? The examples of the app are one command away:

```bash
signalviewer-cli examples                               # their ids and files
signalviewer-cli examples ardupilot                     # its files written (once) and their paths printed
uvx --from signalviewer signalviewer-cli report --auto "$(uvx --from signalviewer signalviewer-cli examples ardupilot | head -1)" --out report.html
```

The last line installs nothing for good ([uv](https://docs.astral.sh/uv/)): a flight log's automatic report - what
failed, when and by how much - in a minute.

## Read and export

```bash
signalviewer-cli info flight.bin                       # the signals, their samples and time span
signalviewer-cli export flight.bin --signals "ATT.Roll,ATT.Pitch" --out roll.csv --t0 10 --t1 60
signalviewer-cli export run.csv --out run.mat           # one MATLAB variable per signal + Time
signalviewer-cli export flight.bin --signals "ATT.Roll,MODE.Mode" --rate 50 --where "ATT.Roll > 20" \
    --margin 2 --out part.parquet                       # a part of it at 50 Hz, only where the condition holds
```

`--out` names the format: `.csv`, `.parquet`, `.mat` or `.h5`. Without `--rate` the first signal's samples are the
time base; with `--rate` one time base at that rate - values linear, states (modes, gears) held, angles the short
way round, and an average first when the rate goes down (anti-alias: a Gaussian of sigma 0.39 / rate - a tenth of the
new rate keeps 97 % of its amplitude, the new rate itself 5 %; its weights are never negative, so it cannot ring: no
value is written outside what the recording held around that moment; `--no-antialias` to skip it). `--where` keeps only the stretches where a condition
holds (Investigate's language; a `Segment` column numbers them), `--from-zero` starts the time at 0. With
`--rate` or `--where`, `<file>.export.json` beside it says what was taken. It is the app's *Export recording…*.

Signal names may be written without their unit and in any case (`ATT.Roll` for *ATT.Roll [deg]*)
when that is one signal; a name that is not there gets the closest names.

## Make signals: `operations`

```bash
signalviewer-cli operations                                # the operations of Create signals, by their ids
signalviewer-cli operations lowpass                        # one's options and what each starts from
signalviewer-cli operations flight.bin --op lowpass --signals "RATE.R,RATE.P" --set cutoff=20 --out filtered.csv
signalviewer-cli operations run.csv --op sub --signals "Speed,Command" --out error.parquet    # Speed - Command
signalviewer-cli operations run.csv --op derivative --signals Speed --set update=10 --out accel.csv
```

The same operations as *Create signals* in the app, with the same names, units and numbers. An operation of one signal makes
a new signal from each of `--signals`; of two, the first is A and the second B; of several, one signal from all of them.
`--set` gives an option (repeat it for more); one left out is what *Create signals* starts from: a window of 10 samples, a
cut-off of 10 Hz or, for a slow signal, a tenth of its rate. `update=10` takes only the updates of a signal that is
logged faster than it changes, `update=NAME` those where another signal is 1.
`--out` is as for `export`; `--json` lists what was made with its settings.

## Explore: `info`, `overview`, `stats`, `when`, `plot`

```bash
signalviewer-cli info flight.bin --match "ATT.*"           # each signal: unit, rate, kind, min / max (--limit N)
signalviewer-cli overview flight.bin                       # the phases; gaps, stuck or saturated signals, spikes
signalviewer-cli stats run.csv --signals "RPM, Speed" --t0 10 --t1 60 --where "Gear >= 3"
signalviewer-cli stats run.csv --time-part 2               # the time starts again: only its second part ("row": all, one after the other)
signalviewer-cli stats run.csv --time-column burst         # another column as the time (add --time-part where it rises only in places)
signalviewer-cli when flight.bin '{MODE.Mode} == "AUTO"' --min-duration 2    # exit code 3 when it never holds
signalviewer-cli plot run.csv --signals "RPM, Gear" --panels --out rpm.png   # --mode fft, --mode xy --x Speed
signalviewer-cli open run.csv                              # in the running app, or the app started with it
```

`info` gives each signal's kind: `number`, `state` (a few whole-number levels: a gear, a mode number), `text`
(values with names - listed in the JSON's `values`) or `bytes` (a byte stream for `messages`). `--match` takes a glob
(`*temp*`) or words that must all be in the name (`roll des`). `stats` is on every sample (min and max with their
times, mean / RMS / std time-weighted on uneven sampling, first and last); `--where` keeps only the samples where a
condition holds. `when` lists each stretch where a condition holds, their count, total time and share of the
recording (`--merge-gap`, `--min-duration`). `plot` draws as the app does - the minimum and maximum of each pixel, so
a one-sample spike is in the picture, in the app's palette (1.58); `--out plot.html` is an interactive page (zoom, values under the pointer). `describe` lists every command and flag (`--json`: as data); `--version`. `guide` says how to use them for a task
(`guide` alone: which topic fits; `guide explore`, `guide map`, `guide report`... the steps - the skills of
[AI agents](agents.md) as text). `view` says what the app shows now: the files, the tabs and their plots, the time
each shows, the cursors, the notes (`--json`, with ready `stats` lines for the tab on screen).
With `--json`, an error is also `{"error": ..., "exit": N}` on stdout. For AI agents - skills and an MCP server: [AI
agents](agents.md).

## A Sweeps table from recordings: `summarize`

```bash
signalviewer-cli summarize logs/ --measures measures.json --pattern "kp_{kp}_wind_{wind}" --out table.csv
```

One row per recording: its path, the parameters the pattern reads from its name, and one column per measure
(`measures.json` as the Runs matrix's *Save measures…* writes it: `{"measures": [{"name": "max roll", "signal":
"ATT.Roll", "op": "max", "where": "Mode == 1"}], "pattern": "..."}`; ops: max, min, mean, rms, std, range, first,
final, at (with `"t"`), argmax, argmin, overshoot, settle; mean / rms / std are time-weighted on uneven sampling). The files are read one at a time - the memory of one
file. A file that cannot be read is named on stderr and left out. A recording with a checks file (`<name>.checks.json`,
or `checks.json` in its folder) gets its verdict too: a column per requirement (1 met, 0 not) and `requirements met`.

### Your own Python as a measure (1.40)

A measure can be an operation of your operations folder (*Create signals ▸ Python*, `~/.signalviewer/operations`):

```json
{"measures": [
  {"name": "peak to peak", "signal": "ATT.Roll", "python": "mine.py:p2p"},
  {"name": "max filtered", "signal": "ATT.Roll", "python": "mine.py:lowpass", "op": "max", "params": {"hz": 5}},
  {"name": "worst gap", "signals": ["ATT.Roll", "ATT.DesRoll"], "python": "mine.py:gap"}
]}
```

The operation gets the time and the signal(s) (several inputs aligned onto the first one's time) and returns one
number - the measure -, a dict of several results (`{"duration": 812.4, "phase": "climb"}`: a column each, numbers or
short texts; named `<name> · <key>` when the measure has a name), or a signal, of which `op` (max, rms, final...) is taken.
With a reader of your own for the files only Python can read (*Your own formats* below), any folder of runs - time
series or not - becomes one table, a row per run. `where` limits it to a condition, as
for the built-in measures. The files are read one at a time and the code runs in its own process; a file it fails on is
named on stderr (in the app: in the table's notes) and the rest go on.

## Reports

```bash
signalviewer-cli report --template "ArduPilot · Full review" --out reports/ logs/*.bin --format pdf
signalviewer-cli templates                              # what --template can name
```

One report per file. A file with none of the template's signals is skipped and named on stderr. A template saved
with its written report (the report you wrote in the app) makes that report instead: of all the files together when
the template has several slots (named after the template, in `--out`), else one per file. Exit code **0**
every other file has its report, **1** a file could not be read or its report could not be made (or no report was
made at all) - so a CI step fails on a broken recording.

**The automatic report, and a report you wrote (1.50)** - with no template and no session:

```bash
signalviewer-cli report --auto run_*.csv --out report.html           # ONE report of the files together
signalviewer-cli report --auto logs/ --out reports/ --format pdf     # a folder as --out: one report per file
signalviewer-cli report --auto flight.bin --profile drone --out r.html   # judged against a multirotor's limits (TM4)
signalviewer-cli report --auto new.bin --against old.results.json --out r.html   # what changed since the earlier report (TM5)
signalviewer-cli report --runs logs/ --out runs.pdf --lang he        # several runs: side by side, what sets some apart
signalviewer-cli report --doc my_report.md flight.bin --out flight.docx
signalviewer-cli report --doc my_report.md flight.bin --out flight.pptx --deck lecture     # RP 8: a presentation (PowerPoint)
signalviewer-cli report --doc my_report.md flight.bin --format deck --out slides.html      # the same as one HTML page of slides
```

**A profile for each kind of vehicle** (TM4): `--profile` names what the recording is - `aircraft`, `uav`, `drone`,
`missile`, `ship`, `vehicle` (one per object kind of the map) or `generic` - and the report judges it against that kind's
limits (a drone: roll, pitch, climb rate, vibration; a ship: roll, pitch, speed, cross-track - never altitude), each found
by its role in the names (ATT.Roll, phi, roll [rad] converted). Chosen, its limits can fail; without `--profile` the kind
is guessed from the names and only suggested (observations). Your own limits: `~/.signalviewer/profiles/heavy.json` -
`{"name": "heavy-lift", "base": "drone", "limits": {"vibration": 60, "roll": 30}}`, then `--profile heavy-lift`.

**Against an earlier report** (TM5): every report writes `<report>.results.json` beside it; `--against` that file
compares: what newly fails, what was fixed, what still fails, what moved (a margin by more than 10 % of its limit, or a
limit changed), checks new and gone - one line on the first page, a table in *Change against the baseline*, and the
counts in the new results file (`against`) for CI. A requirement is matched by its name, a profile's check by its signal.

**Beside every report, its results** (`report.results.json`): what the verdicts depend on (each file and checks file
by name and short SHA-256 hash, the app version, one configuration hash), the command that makes it again, the
summary and one row per check - criterion, measured, limit, margin, where, the threshold's source, and whether it is
*normative* (a requirement in a checks file, a rule of your own check profile: these can fail) or an *observation*
(what the app found by itself - shown, counted apart, never a failure). The same inputs give the same file, byte for
byte: keep it with the report, compare it, give it to an agent. A report made in the app writes one too.

`--auto` is the app's *Automatic report - everything found* ([Writing a report](reports.md#ready-reports-and-ready-made-parts-132)):
what to look at, the verdict against the requirements when a checks file is beside a recording, the recording, the
automatic check, the scenario and its moments, commanded vs actual, navigation, messages, the chain's final table,
and with several files the runs side by side and their differences - only the parts that have something to find.
`--out` with `.html` / `.pdf` / `.docx` makes one report of all the files given (files, patterns or folders);
`--out` a folder makes one per file - files that are one recording (a simulation written one file per part: the same name stem and time span, different signals) are joined into one recording and get one report, as the app offers it; `--group none` keeps each file alone. `--runs` is the ready report *Several runs*. `--out report.md` (or `--format md`)
writes the same report as **Markdown** - its tables as Markdown tables, each plot a picture in `report_files/` beside
it - for a wiki, a merge request, or an AI agent to read.

**Written feedback for each student** - one short PDF per submission, judged by the class's checks file. Put the
checks file in the submissions folder as `checks.json` (every recording there is then judged by it, as `check` does),
and give `--out` a folder:

```bash
cp class.checks.json submissions/checks.json
signalviewer-cli report --auto submissions --out feedback/ --format pdf --lang he   # feedback/s01_cohen.pdf, s02_….pdf …
signalviewer-cli check submissions --grades grades.csv --pattern "s{id}_{student}"  # the grade sheet beside it
```

Each PDF opens with the answer (the requirements not met, the worst first), then the requirements table - what was
measured against each limit, where it first failed - and the automatic checks of that recording (overshoot and
settling of every step of a command, a signal stuck or noisy). The sentences are in the report's language. A
student's own report, written in the app, is made the same way with `--doc lab_sheet.md` (see [Writing a
report](reports.md#a-lab-sheet)).

The automatic checks in a report judge by **thresholds**: the defaults, your app's Settings ▸ *Events found by
themselves* over them (the same file the app saves, in `~/.signalviewer`), and over both the **thresholds file kept
with a recording** - `<name>.thresholds.json` beside it, else `thresholds.json` in its folder (the app writes one from
Checks ▸ *Keep my Settings with this recording*):

```json
{"thresholds": {"rollMax": 85, "biasHeading": 8, "magDecl": 4.5, "vibWarn": 25, "modelSigns": false}, "note": "the UAV"}
```

`--names FILE` (REV-S3) is the same for the names file - the commanded / measured pairs the signal names do not tell
(`{"pairs": [["cmd_roll_rate", "RATE.R"]], "notPairs": [["ATT.DesYaw", "ATT.Yaw"]]}`); without it each recording's
`<name>.names.json` beside it, else `names.json` in its folder, is read (what *Checks ▸ What the names told* writes).
Its `"units"` (`{"MotorSpeed": "rpm"}`) gives a signal's unit when its name has none (or a wrong one), `"roles"`
(`{"SIM": "truth"}`) a found object's class (truth, navigation, receiver, other), `"objects"` (`[{"name": "Truck", "lat":
"gps_lat", "lon": "gps_lon", "alt": "gps_alt"}]`) an object the names do not tell, `"reference"` (`"gps"`) what the
navigation is compared with instead of the usual choice, and `"setAside"` the findings that
are not a problem (*Not a problem here* / *Never for this signal*).

`--thresholds FILE` names one file for every recording of the call - the way to get the same verdict on a build
machine, whatever its Settings. A report judged by anything but the defaults says where its thresholds came from
and each one that is not the default. The names are the ones the app writes (a file kept from the app lists all).

`--doc FILE.md` is a report you wrote, in the report's own Markdown: every ready-made part (`[[overview]]`,
`[[tracking | tol 2]]`, `[[runs max Temp > 60]]` …), `[[plot A, B | 10..60]]` and `{{ max(A) :.1f }}` values (a
name in several files is read from the first). What belongs to a session in the app - a tab's plots, the notes,
the verdict, Sweeps - is said in its place and listed on stderr. Without `--lang` the report is in the text's own
language: a `.he.md` file, or a text mostly in Hebrew (outside its `[[parts]]`), builds its parts in Hebrew; `--lang
en|he` says it. `--title`, `--theme`, `--json` as above; exit code **1** when a file cannot be read or a report fails.

**What sets some runs apart** - a results table (one row per run: `summarize` below makes one from a folder of
recordings) asked why a column is different in some rows:

```bash
signalviewer-cli why table.csv --result overshoot                 # the rows that stand apart are found (the largest gap)
signalviewer-cli why table.csv --result overshoot --rule "> 5" --out why.html --lang he
```

Markdown on the screen (or `--out` `.md` / `.html` / `.pdf` / `.docx`, `--json`): the columns that separate those
rows from all the others first, then the ones that lean, and the odds of a chance separation - the report part
`[[sweep why COLUMN]]`, explained in [Writing a report](reports.md#several-runs-what-sets-some-apart). Exit code
**2** when the table or the column cannot be read.

## Disk space: `cache`

```
signalviewer-cli cache                      # the CSV cache and log indexes, dropped-file copies, map tiles: size and folder
signalviewer-cli cache --clear all          # or: cache / uploads / tiles - with the app closed
```

The app keeps the cache small by itself (an old copy of a changed file is removed, entries unused
for 30 days go, at most 5 GB: `SV_CACHE_MAX_GB`, `SV_CACHE_DAYS`); Settings shows and clears it too.
`SV_LAZY_MB` (default 1536) is the memory big logs' values may use before the least recently used are
read again from the file. `SV_OPEN_BUDGET_MB` (default half the computer's memory, at most 8 GB) is the memory files opened
together may use while they are read side by side. `SV_MEMCACHE_MB` (default 1024) is the memory for results that can be
computed again (changed and derived signals, spectra, plot summaries, statistics): beyond it the least
recently used go, and are computed again when needed.
Before a big file (over 256 MB) is read, its need is compared with the free memory (about its size for a CSV,
more for a flight log or a compressed Parquet / HDF5 file); a file that clearly does not fit is refused with the two
numbers instead of the computer swapping for minutes (`SV_NO_MEMCHECK=1` skips the check). `SV_PROFILE=1` adds the
seconds of each phase (read, cache...) to a background job's answer (`GET /api/jobs/{id}`: `phases`) - to find which
part of opening a big file is slow.

## Pass / fail in CI: `check`

```bash
signalviewer-cli check runs/*.csv --checks checks.json --junit results.xml
signalviewer-cli check flight.bin --template "My limits"   # the limits saved on signals in the app
signalviewer-cli check runs/*.csv                         # 1.38: each file's own checks file (<name>.checks.json, else checks.json beside it)
signalviewer-cli check submissions                      # a folder: its recordings (Windows' cmd has no wildcards)
signalviewer-cli check submissions --grades grades.csv --pattern "s{id}_{student}"   # a grade sheet: a row per student, each requirement's value and verdict, met / of, a score in %
signalviewer-cli check runs/*.csv --auto                  # no checks file needed: what the app's Checks finds by itself - observations, never a failure
signalviewer-cli check runs/*.csv --auto --strict --junit auto.xml   # declare the app's own thresholds as the criteria: its problems and warnings fail
signalviewer-cli history run_014.csv [--good]            # the recordings of its kind checked before; --good: a good run (the baseline)
```

A checks file ([example](https://github.com/DavidAlpert11/SignalViewer/blob/main/examples/checks.json)):

```json
{"checks": [
  {"name": "Engine temperature below 88 °C", "signal": "EngineTemp", "hi": 88},
  {"name": "Speed while cruising", "signal": "Speed", "lo": 20, "hi": 76,
   "during": {"state": "DriveMode", "value": "CRUISE", "occurrence": "all"}},
  {"signal": "RPM", "lo": 1000, "hi": 3000, "t0": 5, "t1": 50, "scale": 1, "offset": 0}
]}
```

`during.occurrence`: 1 = the first stretch of the state, 2 = the second…, -1 = the last, left out = all.
`unit` (optional): the unit the limits are written in - `{"signal": "Pressure", "hi": 2500, "unit": "mbar"}` checks a
`Pressure [bar]` in mbar; a signal that names no unit is compared as it is (the result says so), and units of
different kinds (m against mbar) are an error.
`names` (optional): the requirement's name in another language - `"names": {"he": "…"}` - shown by the app and a
report in that language; the results, JUnit and CI keep `name`.

**Requirements beyond a range** (1.38): a check with a `"kind"` judges how a signal behaves - what a simulation or a
control loop is verified by. Every kind takes the same `t0` / `t1` / `during` window; the target is a number
(`"target"`) or another signal whose final value in the window is the target (`"ref"`). A check without `"kind"` is a
range, as before.

| `kind` | What it measures | Its fields |
|---|---|---|
| `settle` | the time until the signal stays within a band around its target | `band` (units) or `band_pct` (% of the step), `by` (s) |
| `overshoot` | how far it goes past its target, as % of the step | `max_pct` |
| `rise` | 10 % → 90 % of the step | `within` (s) |
| `sserror` | the mean of the last seconds against the target | `max`, `last` (s, default 1) |
| `rate` | the fastest change, per second | `max` |
| `track` | every sample against a reference signal | `ref`, `abs` and / or `pct` |
| `order` | one moment before another | `first`, `then`: `{"signal", "above" / "below" / "equals"}` |

```json
{"checks": [
  {"name": "Settles within 2 % in 1.5 s", "kind": "settle", "signal": "Pos", "target": 10, "band_pct": 2, "by": 1.5, "t0": 5},
  {"name": "Overshoot at most 20 %", "kind": "overshoot", "signal": "Pos", "ref": "Pos_cmd", "max_pct": 20, "t0": 5},
  {"name": "Follows its command", "kind": "track", "signal": "Pos", "ref": "Pos_cmd", "abs": 0.5, "t0": 6},
  {"name": "Valve slew", "kind": "rate", "signal": "Valve", "max": 40},
  {"name": "Command before motion", "kind": "order",
   "first": {"signal": "Pos_cmd", "above": 0.5}, "then": {"signal": "Pos", "above": 0.1}}
]}
```

Each failure says how many times the signal left its limits, when first, and the worst point.

**The verdicts are the report's** (1.54): each check is `PASS`, `FAIL`, `NOT EVALUATED` (it could not be made - a
missing file, signal or state value - or found nothing to judge in its window), or `WAIVED` - a check the file marks
`"waived": "the reason"` (a concession, a known deviation) is listed with its reason and never fails the run. A Fail
exists only against a declared criterion (your checks file, the limits saved in the app, your own check profile):
what `--auto` finds by the app's own thresholds is an `OBSERVATION` - printed and counted apart, never a failure -
unless `--strict` declares those thresholds as your criteria. A time without samples keeps the name it had up to 1.62,
`auto: nonFinite`; `--json` says which it is (`"code": "noSamples"`), and so does its sentence. The last line starts with the verdict (`FAIL: 5 passed,
1 failed, 0 not evaluated`); `--json` gives the same counts (`count.verdict`, `not_evaluated`, `waived`,
`observation`, beside the earlier `error` / `skipped`). Exit code **0** nothing failed, **1** a check failed, **2** a
check could not be made (never a silent pass). `--junit` writes results CI systems show as tests (a waived check is
*skipped*, an observation is output, never a failure).

**A test-bench example** (`examples/bench`; Help → Examples → *a pump on a test bench* opens the newer run 08 with its own `pump_run_08.checks.json`): a pump run recorded as
Parquet - phases as a state (`Phase`), units, a 0.2 s pressure spike, a 2 s gap and a motor temperature
that creeps over its limit - with its `checks.json` (one check only while the state is `STEADY`):

```bash
signalviewer-cli check examples/bench/pump_run_07.parquet --checks examples/bench/checks.json
```

```
  FAIL  Motor temperature below 85 °C  - MotorTemp [°C]: 30 times outside, first at 545.98 s; worst 1.277 above the upper limit at 559.74 s
  FAIL  Pressure below 16 bar  - Pressure [bar]: 1 time outside, first at 412 s; worst 5 above the upper limit at 412 s
  PASS  Speed 2850 - 2950 rpm while steady
  PASS  Vibration below 0.5 g
FAIL: 2 passed, 2 failed, 0 not evaluated
```

2 of the 4 checks fail on purpose, so the exit code is 1 - the way a CI job fails. In the app the same file
is read in *Checks*: the verdict and the data quality (the gap) as cards.

## Against a golden run: `compare`

```bash
signalviewer-cli compare golden.csv new/*.csv --tol-pct 2
signalviewer-cli compare golden.bin today.bin --tolerances tol.json --junit compare.xml
```

```json
{"default": {"abs": 0.5}, "signals": {"Speed": {"abs": 1.0}, "RPM": {"pct": 3, "outside_pct": 1}, "Gear": {"skip": true}}}
```

The app writes this file too: *Compare runs ▸ Tolerance and alignment ▸ Save tolerances…* (each signal's
own tolerance is set under it in the panel), and opens it again with *Open tolerances…*.

Every signal both runs have, with the Compare panel's numbers (RMS and largest difference,
correlation; headings wrap at 360°), the most different first. A signal passes when every sample is
within the larger of `abs` and `pct` of the golden value (as the Simulink Data Inspector;
before 1.21 the smaller, which failed every zero crossing of a signal with `pct` - give `abs` too
for a signal that crosses 0) - or, with `"outside_pct"` (`--allow-outside PCT` for every
signal), when no more than that share of its samples is outside. `--tol-time SECONDS` (or `"time"` in the
tolerances) lets a run be that much early or late: the golden value's band at each moment is its lowest
and highest value within ± that time, then widened by `abs` / `pct` - as the Simulink Data Inspector. Without any tolerance the
differences are only listed.

`"pct_range"` (`--tol-range PCT`) is a percent of how much the golden signal moves around each moment (its range over a tenth
of the comparison): narrow where it is quiet, wide where it swings. A percent of the value says little for a pressure of
100,000 Pa that moves by 200, or for a signal that crosses 0; this one does. An error in the run judged never widens it.

There are three answers. **Within**, **outside**, and **cannot tell** - when a part of the time has no data in one of the runs
(more than `outside_pct` allows): that signal is *not evaluated* and the exit code is 2, never a silent pass. So is what would pass in a run that lacks more
than 5 % of the golden run's time (it stopped early) - unless you line the two up with `--align`: then a simulation of one
manoeuvre is judged on that manoeuvre, and how much of the time it covers is said. Under every
tolerance there is a floor: 4 × what the two signals shake by from one sample to the next (a difference that swings is no noise), or 1.5 × the last written digit. A tolerance smaller than that
is judged by the noise, and the line says so. Beside the tolerance each line says whether the two are **the same** at all
(`noise` in the JSON): a difference far inside the tolerance is still said - *beyond its digits*, *12 × its noise*,
*0.5 s later, otherwise the same*.

Every sample counts (since 1.23): pass / fail, the share outside and the largest difference are judged
on **all** the samples of both runs inside their overlap - the run's own samples against the golden
curve there, and the golden samples against the run - so a 5 ms excursion in two million samples, or
a violation between two samples of a 10 Hz golden run recorded at 1 kHz, fails. The share outside is
counted over those samples (the union of both runs' sample times). The Compare panel judges the same
way, so the app and the command line give the same verdict.

### Two parts of one file

Where the time of a file starts again (a logger that was reset): `signalviewer-cli compare run.csv run.csv --golden-part 1 --time-part 2`
compares its second part with its first, each from 0.

### A simulation against a flight

Two loggers, two clocks, two naming habits: `--align auto` lines the run up with the golden run by
cross-correlation (`--align-on NAME` to choose the signal, `--align SECONDS` to give the shift),
names match with or without their unit, and `{"as": "name in the run"}` in the tolerances pairs
signals named differently. `"gain"` and `"offset"` beside it put the run's signal on the golden run's scale
(run × gain + offset - a measurement in degrees against a simulation in radians: `{"as": "pitch_deg", "gain":
0.0174533}`), as Compare's *Pair signals* does. A worked example: [Simulation against flight](sim-vs-flight.md).

## Why two runs differ: `parted`, `changed`

The app's *Where they parted* and *What changed* on files (the same functions, the same numbers):

```bash
signalviewer-cli parted run_a.csv run_b.csv                       # every signal both have: which parted first
signalviewer-cli parted run_a.csv run_b.csv --from 5 --to 20      # a span: the ones apart at its start listed apart
signalviewer-cli parted run_a.csv run_b.csv --event 42            # only what parted before a moment of B
signalviewer-cli parted run_a.csv run_b.csv --plot parted.png      # also a picture: the first 4 ranked, A, B and A - B
signalviewer-cli parted sim_v1.mat sim_v2.mat --align state --state phase --ignore-below 0.01 --json
signalviewer-cli parted ref.csv fault.csv --reference A --full-story  # A is the run that is fine; every line
signalviewer-cli changed run_b.csv --from 41 --to 43 --compare run_a.csv
signalviewer-cli changed run_b.csv --from 41 --to 43 --about Roll    # why did Roll jump here
```

`parted A B` compares A - B of every signal both runs have (matched by name) against a threshold of its own - the
precision its values are written with for a noise-free simulation, its noise read from A - B for a measured one -
and ranks the signals by when they parted (B's time). It prints, in this order: **what differs in the inputs** (the
constants whose values differ, with A's and B's value - of every signal both runs have, whatever `--signals` asks -
and the names only one run has); **what happened, in order** - one line per event, read from the data alone; then
the ranking - when each
parted (for a measured signal, the range it lies in), its largest A - B, the rule that found it and what set
its threshold, and the earlier signal its difference follows (with the lag, or "the order only"); a tie (the same
letter) is a group whose order cannot be told; then the signals that stayed the same and the ones left out, with why.
`--align` lines A up with B: `start` (default: the same time from each one's start), `aligned` (the files' own
times), `state` (from the start of the same state, `--state NAME`), `auto` (the best match of one signal,
`--align-signal`). `--ignore-below SHARE` ignores differences smaller than that share of each signal's range (off by
default; for a solver's numeric chatter). `--signals` limits the comparison to some names. `--plot OUT.png` (or
`.svg`) draws the first ranked signals (`--plot-top N`, default 4), one row each in the ranking's order: A and B
together and A - B around the parting time, marked (its uncertainty shaded) - drawn as `plot` draws, every point
counted. Signals are paired by their exact names; when the runs share none, the message says what each has and
whether the names differ only by case or a prefix / suffix (a name map is not supported yet).

The line under the title is the one answer to *which came first*; *Also worth a look* names the first thing the other run did that the reference never did.
*What happened, in order* is one list of the partings (a tie is one line) and the events on the way - each something
the other run does that the reference (`--reference`, A by default: the run that is fine) does not. No rule knows
any domain: everything is read from the data, names only word the lines.

| Event | When |
|---|---|
| left everything A did | its value goes beyond the reference's whole range by more than its threshold, for 3 samples; the line says how far beyond (a share of that range) and when it is back |
| no longer tracks | two signals of one run (the same unit) that track each other in the reference - the scatter of their difference at most a tenth of each one's - stop: the difference leaves everything it did in the reference and stays out (an estimate and its truth, a command and its response, two redundant sensors) |
| jumps | a change in one sample, in one run only: more than twice the reference's largest and five times this run's usual (99 %) |
| rests on its limit | it travels to its extreme value and stays there (8 equal samples or more) while the reference moves; *until* when it leaves |
| is X in B where A has Y | a level signal - texts, flags, a gain scheduled in steps (at most 32 values) - switches; *switches to it later / earlier* when the other run makes the same switch at another time; *the same again from* when they agree again; *it switches when X crosses c in both runs* when one signal's crossings explain every switch |
| runs away | its difference keeps doubling at a steady pace (6 doublings in a row, the last at most 1.5 x the first: an exponential, not a ramp) |
| no data / ends | a signal's samples stop or turn not-a-number in one run, or one run ends more than 5 samples early |
| the cascade | more than one window after the first parting, more than half of the signals not yet apart (and at least 3) part within 2 % of the range - unless a signal both runs share moves there far more than it usually does (both answering a common input) |
| the angles are singular | an explanation: a roll / pitch / yaw triple (by name) whose pitch comes within 3 deg of 90 in one run only - the jumps and partings of roll and yaw from there are folded under it |

A line may end with *N s after X ...*: the nearest earlier event or parting of a signal related to it by the data (its
own, what its difference follows, the signal a scheduled value switches on) - an order, never a cause.

The account is **brief** by default; `--full-story` prints every line (the JSON always has them all, each marked
`brief`). The brief one: every event above but *left everything*, of which only the first that goes beyond the
reference's range by at least half of it (another operating region; the later ones are that same departure); the
partings between two told events as one line (*... parted; then ...*). So it holds at most 2 E + 1 lines for E
events. Every threshold is the signal's own (the ranking's); a signal that never parted has no event, so two
recordings with nothing different tell no story. When both runs have the attitude as a quaternion, the angle between
their attitudes is ranked as a signal of its own. The example `examples/nav_fault` (a fault in the navigation model of
the second run) shows most kinds. An order of events, never a cause.

`changed FILE --from T0 --to T1` ranks the signals by when their behaviour changed (learnt before `--from`), up to `--to`, and says
what each did: *rose*, *climbs faster*, *shakes more*, *froze*, *left its regular motion*. A swing that only goes on has not changed; with
too few samples before `--from` it is *cannot tell*; `--compare OTHER` runs the same on another recording, lined up from its start (or from the same state's
start, `--state`), and shows its answer beside each signal.

`--about NAME` asks about one signal: why did it jump here. It says the jump (how much, when, within what), and the other signals as *first seen before it*, *moved with it*,
*first seen after it* or *which came first cannot be told*, by how well each time is known (*moved before it* only of what came before each of 3 jumps or more, beyond chance). Each has at how many of the signal's jumps it was seen first and how often without
one; *more often than chance* is said from three jumps on, and only when it is so. For a made signal: how much of the jump each of its inputs makes. Exit 0: it
jumps there; 3: it does not. `--signals` still says which signals are looked at.

Earlier is a candidate, not a cause: where two runs parted shows how a change spread, not what caused it. How the
thresholds are set and what the analysis cannot do, in plain words: [Two runs: why do they differ?](two-runs.md#how-it-decides).

`--json` gives the results layout ([results.schema.json](results.schema.json)): one row per signal compared (an
observation - *outside*: parted / changed, `at` = when; *inside*: the same) and the analysis under `investigation`
(`parted`: `inputs` [{name, a, b}], `story`, `ranked`, `already`, `same`, `skipped`, `groups`, `chain`...).
Exit code: 0 something parted / changed, 3 nothing did, 1 an input could not be used (the message says what to do).

## A sweep across a column's values: `sweep-across`

```bash
signalviewer-cli sweep-across results.csv --question study.svsweep --out across.html      # the study's own settings
signalviewer-cli sweep-across results.csv --question q.json --column payload_kg --anchors 3 --top 3 --out across.pdf
signalviewer-cli sweep-across results.csv --question q.json --column payload_kg --only summary,matrix   # Markdown on the screen (parts: summary, decision, level, sensitivity, violins, constraints, parallel, goal, matrix, margins, sets, values)
signalviewer-cli sweep-across results.csv --question q.json --column payload_kg --colour '#rank' --config words.json --out across.html
signalviewer-cli sweep-across results.csv --question q.json --column payload_kg --json                  # every number
signalviewer-cli sweep-across results.csv --question q.json --column payload_kg --column wind_mps --drop 3,12 --only sensitivity   # working assumptions
signalviewer-cli sweep-across results.csv --question q.json --column payload_kg --column wind_mps --order payload_kg=2,1,3 --order wind_mps=6,0,12   # the most likely first
signalviewer-cli sweep-across results.csv --question q.json --column payload_kg --column wind_mps --pairing index
signalviewer-cli sweep-across results.csv --question study.svsweep --out report.html --lang he   # the one report, in Hebrew
```

For each value of the column the best parameter set that holds is chosen on that value's runs alone (the
question's goal and conditions), then that set is looked up at every other value: where it holds, which
condition limits it, how much worse it is than that value's own best - and the robust choice, a set that holds
at every value. `--out` writes a page (`.html`), PDF, Word, Markdown, the numbers as CSV or JSON; `--config`
reads the settings from a JSON file (`{"column": "payload_kg", "anchors": [3], "top": 2, "include": {"margins":
false}, "colour": "#rank", "texts": {"he": {"summary": "תמצית"}}}` - `colour` for the parallel plot, `texts` your
own words by language, the keys of *The report's words* in the app). A study saved by the app brings its *Across a
column* settings, its colour and its words.
**Working assumptions:** `--column` given more than once (or a study whose *Columns and goal* step marked them) studies every
combination of their values the table has (`--pairing index`: the i-th value of each together - as many values in
each), `--drop 3,12` leaves a combination out (once per combination); the part `sensitivity` is *Each working
assumption alone wrong*. At most 64 combinations. Exit code 0 when a set holds at every
value, 1 when none does, 2 when the table or the question cannot be read. On the bundled example
(`examples/sweeps/payload_transfer.csv`): the 1 kg tuning fails at 2 and 3 kg (tracking error), the 3 kg tuning
fails at 1 kg (overshoot), and kp = 1.2, kd = 0.15, filter_hz = 40 holds at every payload for at most 3.3 % more
energy.

**One report** (`.html`): the same page the Report writes for the study's text (*Put in the report*) - its decision
part is the live decision page: the recommendation, the decision needed and its price, *Tune for…* each case, all
options, the engineers' detail and *Present* (9 slides, the whole window; open the file with `#present=1` to start
there) - then every chart and table. It works
offline; a change on the page (a limit, a case or a parameter value left out, the likelihood order, the plan) is
answered in the page itself, and the default answer is checked against the app's. PDF, Word and Markdown start with
the part `decision` - the same recommendation, decision and options as words and a table (`[[sweep across
decision]]` in a report document; `--only` without it leaves it out). A question whose conditions are combined with
"or", that ranks by several objectives, or that asks for a robust tolerance gets the report alone, saying why.
`--format decision` is still accepted (the same page). Example: `examples/sweeps/mission_assumptions_report.html`
(`python tools/make_mission_assumptions.py --report`).

## A sweep's results: `sweep`

```bash
signalviewer-cli sweep results.csv --question question.json         # how many sets meet the limits, the best five
signalviewer-cli sweep results/ --question study.svsweep --top 10   # a folder of tables; a study saved by the app
signalviewer-cli sweep results.csv --question q.json --min-holding 3 --json
```

```json
{"conditions": [{"column": "roll_error_deg", "op": "<=", "value": 5, "mode": "all"},
                {"column": "overshoot_pct", "op": "<=", "value": 15, "mode": "all"}],
 "combine": "and", "goal": {"column": "energy_wh", "direction": "min"}}
```

The table has a row per run (CSV, Parquet or Excel, or a folder of them); the columns' roles are
guessed as in the app's *Sweeps* area, and a study saved there (`.svsweep`) brings its own roles and
goal. The answer is the app's: how many parameter sets meet every condition in every must-hold-across
combination, and the best of them. On the bundled example (`examples/sweeps/drone_tuning.csv`):

```
12 of 45 combinations meet the limits in all 18 scenarios (0 miss a scenario)
  roll_error_deg <= 5: met by 27
  overshoot_pct <= 15: met by 28
  1. kp_roll=0.2, ki_roll=0.02, filter_hz=10, goal=47.86
```

Exit code 0 = at least `--min-holding` sets meet the limits (default 1), 1 = fewer, 2 = the table or the
question cannot be read - so a CI job fails when a change leaves no tuning that works everywhere.

**The question flag by flag** (on top of `--question` when both are given) - what the app's *Columns and goal* step sets:

```bash
signalviewer-cli sweep results.csv --goal energy_wh:min --judge mean      # each set's goal judged by its mean over the scenarios
signalviewer-cli sweep results.csv --goal energy_wh --condition "overshoot_pct <= 15 @ 80%"   # held in 80 % of the combinations
signalviewer-cli sweep results.csv --derive "roll_rad=deg2rad(roll_deg)" --goal roll_rad:min   # a new column from a formula
signalviewer-cli sweep results.csv --where "not (wind_mps > 12)" --role sim_version=ignore    # keep only some runs; a role
signalviewer-cli sweep results.csv --goal err:min --options auto --json   # design choices: the best set per branch
signalviewer-cli sweep results.csv --goal err --group "fast=kp > 2" --export sets.csv   # a group beside All; every set as CSV
```

`--judge worst|mean|median|p90|best` (default: the worst case). A table with a Monte Carlo seed column (`--role seed=mc_seed`, guessed for `seed`, `mc`, `mc_index`, `iteration`) is judged first over each set's samples in a scenario by `--mc-statistic mean|median|p90|worst` (default mean), then by `--judge` across the scenarios. `--derive` takes the row functions of the app's *New
column from a formula* (`deg2rad`, `rad2deg`, `hypot`, `wrap180`, `wrappi`, n-ary `mean` / `sum` / `min` / `max`,
`pow`, `abs`, `sin`...). `--options auto` recognises the design choices in the table (a column empty exactly where
another has certain values belongs under them, to any depth) - or `--options tree.json` gives them; the answer's
`options` is the tree, each node with its best set, how many hold and the price against its siblings.

**Before any question - the table read by itself** (AR 4): `report --auto --sweep` writes a report of a results table
with no goal or limit set - the best parameter set by its worst case over the scenarios, what moves each result
(parameters against scenarios), failures and where, the sets that hold up, what to try next:

```bash
signalviewer-cli report --auto --sweep results.csv --out tuning.html                     # the table alone
signalviewer-cli report --auto flight.bin --sweep results.csv --out round.pdf            # beside a recording: one report
signalviewer-cli report --auto --sweep a.csv --sweep b.csv --out both.html --lang he     # a section per table
```

The example's: [`examples/sweeps/drone_tuning_auto_report.html`](live/sweeps-drone-tuning-auto.html).

## A study run round after round: `study-…` { #study }

A Sweeps study (`.svstudy.json`) runs its rounds without the app - the same values, results folder and next round as
the *Run* step (all of it in [Run your program round after round](launcher.md)). Every study command is a command of its
own, `study-<name>` (and so a tool of the [MCP server](agents.md)); `signalviewer-cli study <name> …` and
`python -m signalviewer.study <name> …` are the same.

```bash
signalviewer-cli study-example                                            # the guided examples, by name
signalviewer-cli study-example one_at_a_time --out try --json             # one written fresh into a folder
signalviewer-cli study-show  try/one_at_a_time.svstudy.json --json        # the space, round 1, the engine, the run, the stop, the best
signalviewer-cli study-set   try/one_at_a_time.svstudy.json --strategy genetic --stop-rounds 3 --workers 4
signalviewer-cli study-loop  try/one_at_a_time.svstudy.json --yes --local --timeout 600   # round after round, to the stop
signalviewer-cli study-loop  drones.svstudy.json --yes --rounds 5                  # exactly 5 rounds (--total-runs 2000: runs in all)
signalviewer-cli study-pool  drones.svstudy.json --pick first --n 20     # how many the values make; what round 1 takes
signalviewer-cli study-submit drones.svstudy.json [--yes] [--clean]      # sends the round (--clean: empties its results folder)
signalviewer-cli study-merge drones.svstudy.json [--round K]             # Read the results now: what has come back (a running round too); its check
signalviewer-cli study-set   drones.svstudy.json --mc 20 --mc-statistic p90 --mc-adaptive 5,100   # Monte Carlo: 20 seeds per set
signalviewer-cli study-next  drones.svstudy.json --samples              # a round of more samples for the leading sets
signalviewer-cli study-next  drones.svstudy.json --left                 # every typed combination no round was sent for yet
signalviewer-cli study-next  drones.svstudy.json --again                # also the runs a round that is not counted has already (default: said, not sent; study-loop too)
signalviewer-cli study-next  drones.svstudy.json --around best --not gain --dry-run   # closer around the best only: what it would run
signalviewer-cli study-wrap  pid_run.py params.json                      # any Python script with the app's own Python
```

From nothing to a study, and what is around the rounds (each is an MCP tool too; `--json` answers one JSON document):

```bash
signalviewer-cli study-new  tune.svstudy.json --in C:/Tools/bin --from-command "Program.exe -o stat/round_1 -per 7 -perdata 2 azimuth 40 wind 0"
signalviewer-cli study-new  tune.svstudy.json --program Program.exe --names azimuth,wind     # no line at hand: it is written
signalviewer-cli study-new  more.svstudy.json --from-table results.csv --role wind=hold      # a table that is there
signalviewer-cli study-set  tune.svstudy.json --column azimuth=param:20:5:80 --column wind=hold:0,5,10 --column miss=output --goal miss:min --condition "time <= 25"
signalviewer-cli study-preview tune.svstudy.json                  # the next round's sets and commands; exit 1: not ready, and why
signalviewer-cli study-try  tune.svstudy.json --yes --take-outputs miss,time   # one run now; its results taken as outputs
signalviewer-cli study-rounds tune.svstudy.json --count 1-5,9 --out all.csv    # compute on these rounds (also: all, last 3, "not 3"); every run in one CSV
signalviewer-cli study-rounds tune.svstudy.json --go-on-without 2              # go on without round 2's runs that did not come back
signalviewer-cli study-add-table tune.svstudy.json old.csv --as join --dry-run # a table from outside: what would join, nothing changed
signalviewer-cli study-add-table tune.svstudy.json old.csv --as compare        # beside the rounds, never in the best
signalviewer-cli study-record tune.svstudy.json --top 2 --record-value "../model/config.xml:record=1" --yes  # the best 2 again, with a recording
signalviewer-cli study-set  tune.svstudy.json --goal miss:min:3 --goal time:min --best front   # several good trade-offs, not one best by the weights
signalviewer-cli study-setup save tune.svstudy.json tuning        # its columns, goal and run; study-new other.svstudy.json --setup tuning
signalviewer-cli study-choose tune.svstudy.json azimuth=60,distance=1750 --why "solid at every wind"   # the decision and its reason
signalviewer-cli study-report tune.svstudy.json --out page.pdf --name "..."   # the one-page summary, as the app shows it (.html, .pdf, .docx; --full: the whole report)
signalviewer-cli sweep results.csv --role Kp=param --goal fuel:min --page page.html   # the same page, of a ready table
signalviewer-cli study-why tune.svstudy.json --runs 12,31 --yes           # why the two differ: which input carries the difference
signalviewer-cli study-compare tune.svstudy.json tune_v2.svstudy.json      # what differs, the best of each, which is better (or why that cannot be said)
signalviewer-cli study-stop tune.svstudy.json --now               # a loop of the app or of another terminal
signalviewer-cli study-running                                    # what the app runs in the background, and how
signalviewer-cli study-running ID --priority free --runs 2        # also --pause, --go-on, --cores-per-run, --stop-now
signalviewer-cli study-running aim --history                      # what ran in the last 30 days (with these words in its name or folder)
signalviewer-cli study-running --at-end-run "C:/Tools/mail_me.bat" --yes   # run when a study ends (it gets SV_STUDY, SV_STUDY_NAME, SV_ENDED, SV_BEST; ended after a minute; on Windows write them in quotes: 'C:/Tools/mail_me.bat "%SV_STUDY%"'); --notices off: no notice of the system
signalviewer-cli study-computers add labpc --ssh me@labpc --here "Z:/lab" --there /mnt/lab     # another computer that can run studies (see below)
signalviewer-cli study-loop tune.svstudy.json --on labpc --yes    # its rounds run there; study-running shows them, study-stop stops them
signalviewer-cli study-help values --study tune.svstudy.json --column azimuth
```

`study-new` says how each word of the line was understood (`understood`), what it is not sure of (`unsure`) and which inputs it
must ask about (`ask`: is it chosen, or must the result hold in all its values?); a row read wrong is corrected with `--correct
3=input:gain`. A role is `param` (chosen), `hold` (must hold in all its values), `output`, `assume`, `option`, `mc_seed` or `ignore`. The value an
assumed input is counted on, and a value you would rather take: `study-set --set assumed.payload=100 --set prefer.gain=1`.
A round whose program was killed, or whose PC was switched off, is a stopped round the next time the study is asked about:
`study-loop` then runs exactly the runs that have no result. A round whose first five runs all fail alike pauses and waits:
`study-stop STUDY --go-on` lets it go on, `--now` ends it.

**Runs on another computer (new: try it on a small round first).** The study is in a folder both computers see (a network share), and Signal
Viewer of the same version is installed there. The rounds are started by your own SSH and go on there by themselves; everything after that goes through the
folder, so no port is opened. Signal Viewer never asks for a password or a key and never keeps one: set up an SSH key, and connect
once yourself in a terminal so that your SSH knows the computer. `study-computers add` checks, one by one, and says what is missing: the computer is
reached; Signal Viewer is there (`--command`: how its command line is started there, default `signalviewer-cli study`); a file written in
`--here` is seen there in `--there`; a program started there goes on after the link closes; the clocks. `study-computers check labpc tune.svstudy.json`
also says which files of the study are not found there: paths inside the study's folder just work, a full path is read there as it is
written. A study says only the name `labpc`; its address and command are in this computer's own list. A later start, a
test run (`study-try`) and `study-loop` without `--on` are on this computer; `study-submit` of a study that is set to run on another one asks for
`--here`. What is set for a computer is its own: how many cores are for runs there, the notice when a study ends and the command run then are the ones
set on `labpc`, not here. If that computer is switched off in the middle: after two minutes without a sign of life
`study-computers take-back tune.svstudy.json --yes` makes the study this computer's again, and the next round runs what is missing.

Every ranking answer (`study-rank`, `study-show`, `study-loop`, `study-rounds`, `study-status`, `study-report`, `sweep` of a study's
table) has the page's `computed_on` and `warnings`, and `conclusion`: what the best was judged on, whether it is solid, what an assumption or a preferred value does to it, and what was chosen.

`study-add-table` never changes the file it reads. `--as` is required: `join` is for more results of the same program and version
(counted as older than round 1), `compare` for anything else. A question that is open - a column with another name or unit
(`--match miss_m=miss`, `--unit miss=same`), an input the file lacks (`--value distance=1500`, or `?`) - is listed with the flags that answer it,
nothing is changed, exit 2. `--double-rows both|new|old` says what to do with a combination another joined table has with other results. A
round whose rows did not match its runs: `study-rounds --by-number K` or `--leave-out K`.

`study-record` runs a chosen few combinations again with a recording along the simulation: `--top N`, `--sets A=1,B=2`, `--runs NUMBER`; `--scenarios worst|all|A=1;A=2`.
It is no round and enters no table. What makes the program record is said once and kept in the study (`--record-value [FILE:]NAME=VALUE` or `--record-words=-record`), and
`--written-to FOLDER/NAME` when it is not written in the run's own folder. With nothing chosen it lists the recordings there are. More than 20 runs need `--many`
([more](launcher.md#run-the-interesting-ones-again-with-a-recording)).

`study-why STUDY --runs A,B` finds which input made two runs differ ([Two runs](two-runs.md#two-runs-of-a-study-why-are-they-different)): `--plan` says what differs and how many runs it takes, `--output NAME` compares another result than the goal (an unknown name is refused with the list), `--yes` runs it without asking; without `--runs`, the answers kept in the study.

`study-report` writes the app's own page, from the study's choice: without one it says that nothing was chosen (`study-choose` first). `--name` is who sends it, `--mine "..."`
a conclusion of your own (default: *My conclusion* written in the app), `--how` adds how it was done.

`study-next` proposes the round as the study says (its strategy). Runs that came back in a round that is not counted are said and not sent; `--again` sends them.
`study-set --goal` and `--condition` can name a result that came back with a round: it becomes a column. `study-try` after the
rounds, with nothing new to run or no goal yet, runs one of the runs already sent again.

`study-set` changes the study as the app does, keeping every other field: the space (`--space "Kd=1:1:15, 18"`,
`--space wind=0,5,10`), round 1 (`--start-pick all|first|spread|where --start-n N`), the next round's engine
(`--strategy pool|left|near|genetic|external|manual`, with `--pick` / `--n`, `--hand NAME=VALUES --hand-pick`,
`--optimizer CMD`), how the runs start (`--run-on pc|wrapper|farm`, `--workers N`, `--command`, `--results-dir`,
`--clean`, `--merge-by app|file|command`), the scenarios for each proposed point (`--scenarios all|sample|chosen`, `--scenario-values
wind=5,10` - it implies chosen -, `--draws N` for a continuous scenario, `--scenario-range wind=0:15` declares one), the stop (`--stop-rounds`, `--stop-runs`, `--stop-converge [--stop-converge-pct]`,
`--stop-target`, `--stop-hours`, `--no-stop`), the judge (`--judge`), the design choices (`--options auto|tree.json|none`,
`--drop-branch` / `--keep-branch LABEL`, `--branch-rule PCT,ROUNDS`) and any field by its path (`--set
next.genetic.population=40`; `null` takes it away). The whole changed study is checked first: a field no study has, a value
of the wrong kind or a path into a list (`tables.0.id`) is refused with exit 1 and the file stays as it was; the message names
the flag to use. `study-show --json` reads all of it back, with each branch's
best. `--run-on pc` runs the command per run on this PC: `--workers N` at once (not given: the cores - 1; `0`: back to that default); any farm settings (`submit_returns`, `poll`, `cancel`) are removed. `--run-on farm` writes `submit_returns: "done"`. `study-next --missing` makes a round of the runs the ranked sets miss (the scenarios they have not run; with Monte Carlo, a set's missing seeds too). Monte Carlo (1.61):
`--mc COUNT` (0: off), `--mc-seeds 1:20` (the same seeds for every set), `--mc-mode per_run|inside` (one run per seed,
or your program runs the samples and writes a row per sample), `--mc-statistic mean|median|p90|worst` (how a set's
samples in one scenario are judged, before `--judge` across the scenarios) and `--mc-adaptive TOP,UP_TO` (more seeds for
the leading sets until the best is told from the runner-up); `study-rank` and `study-show` say the 95 % intervals and
the verdict (`study-set` and `study-show` warn when `--mc-adaptive`'s UP_TO is too low for one - 10 samples, 20 for p90 / worst - or the mode is inside), and `study-next --samples` makes the round of more samples by hand. `study-merge` is the app's *Read the results now*:
it merges what is there now, on a running or stopped round, and lists the runs without a result (the round's own merge
still runs when it ends). `study-loop` runs the programs the study names, so it asks first; without a terminal it needs `--yes`, as `study-submit` does.
One program runs a study at a time: while the app (or another command) runs a round of it, `study-loop`, `study-submit` and
`study-next` answer who runs which round and exit 1. What the app has open follows what a command changes, and a save on
either side keeps the other's rounds and settings. `study-loop` stops by the study's stop rules (exit 3: nothing left to propose, 4: some runs failed, 5: timed out).

From the Portable: `SignalViewer.exe cli study-…` or `SignalViewer.exe study …`.

## Numerical validation: `validate`

```bash
signalviewer-cli validate                   # one line per case, then "32 passed, 0 failed"
signalviewer-cli validate --json            # every case with expected, measured, error, tolerance
signalviewer-cli validate --junit v.xml     # JUnit XML, e.g. as a record that this installation computes correctly
```

Spectra, filters, derivative and integral, statistics, decimation, Compare and coordinate frames,
each against a reference that does not come from the app. Exit code 0 = every case within its
tolerance, 1 = one is not. The cases and the conventions behind them: [Validation](validation.md).

## Map objects: `objects`, `compare-objects`, `compare-similar`, `map`

The objects a file holds - found by their names with the app's rules (one table, `backend/svcore/object_names.json`)
- and their comparison, with the same numbers as the app's *Compare objects…* dialog. The whole process with
Python, the command line and REST, step by step: [API](api.md).

```bash
signalviewer-cli objects flight.bin                 # POS: navigation (POS), LLA ... XKF1[1]: NED, origin ORGN[0] (known)
signalviewer-cli objects flight.bin --all --json    # also what Add all would not add; the reasons as data
signalviewer-cli compare-objects flight.bin --ref POS --objects "XKF1[0],XKF1[1]" \
    --what position,velocity,attitude --frame ned \
    --csv errors.csv --stats stats.csv --map map.png --map-html map.html --report report.html
signalviewer-cli compare-objects flight.bin --ref POS --tolerance position=2m,attitude=1deg --junit r.xml   # CI
signalviewer-cli compare-objects truth.csv flight.bin --ref truth:phys --objects POS   # two files
signalviewer-cli compare-similar flight.bin --leaf Yaw --ref "XKF1[0]" --csv yaw.csv   # nav1 / nav2, XKF1[0] / XKF1[1]
signalviewer-cli map flight.bin --out map.html      # the live 3D page, opens offline (or a picture: .png / .svg)
signalviewer-cli map drive.csv --object "Truck=gps_lat,gps_lon,gps_alt" --places sites.kml --title "Test drive" --out map.html
signalviewer-cli map flight.bin --above --out map.png    # a picture from straight above, north up, with a scale; .kml: Google Earth
```

`map`: always the 3D map on the terrain, the models with their attitude (until 1.62 a flat map unless `--3d` was given; the
flag is still accepted and changes nothing). An object the names do not tell is given by its signals, `--object "NAME=LAT,LON[,ALT[,ROLL,PITCH,YAW]]"`
(again for more), or kept in the recording's names file (`<name>.names.json` beside it, else `names.json` in its
folder, or `--names FILE`: `{"objects": [{"name": "Truck", "lat": "gps_lat", "lon": "gps_lon"}]}`) - which `objects`,
`compare-objects`, the app and reports read too. `--places` draws points, lines and areas from a `.kml` / `.kmz`,
`.geojson` or `.csv` (`name, lat, lon`); `--title`; `--cursor S` puts the objects of a picture where they were at that
time; `--out` `.kml` writes Google Earth's file. `--check` (also on `plot` and `report`) opens the page with the
computer's Chrome / Edge / Chromium, headless and offline, writes what it drew as `<name>.check.png` and exits 1 when
it looks blank or its script failed; `signalviewer-cli snapshot page.html [--out shot.png]` does the same for any
page (`SV_CHROMIUM=/path/to/chrome` when the browser is not found). In Python: `rec.add_object("Truck", lat="gps_lat", lon="gps_lon")`,
then `sv.map_html(rec, path, places=..., title=...)`.

`render work.svsession --out report.pdf` makes the report written in the app (its Report screen) from a saved
session, without a window: the app's own page runs headless on a private server of its own that writes nothing of
yours (the last work, settings, recent files), so the file is the one the Report button makes. `--out` `.html`,
`.pdf`, `.docx`, `.pptx` (`--deck short|lecture`) or `.zip` (the LaTeX source); `--tab NAME|N` makes one tab's plots
as a page instead; `--lang`, `--check`. Exit 1 also when the report is not whole - a file of the session not found,
a reference that names nothing (the file is made, `--json` lists them). It needs Chrome, Edge or Chromium.

`compare-objects`: `--frame` is `ned`, `enu`, `ecef`, `lla` (north / east / up) or `track` (along / cross / up).
Each object's errors against the reference: the differences per component, the horizontal / vertical / 3D
error, the velocity differences and the speed error, the roll / pitch / yaw errors (yaw wrapped to ±180°),
and their statistics on the full data (RMS, mean, largest |error| and when, 95th percentile). Quantities that
cannot be compared (no velocity, no attitude of its own) are left out and named. With `--tolerance`, every
error component of a quantity must stay within it (its largest |error|): exit code 0 = all within, 1 = one
is not, 2 = it could not be compared; `--junit` writes one test case per object and quantity.

Several files: the objects of each, an object named `file:name` where two files share a name; each on its
own recorded time (no offset), the compared object read onto the reference's samples (linear) - as the app.

## Python

In the app, a plot's *Save / export ▸ Copy as pandas code* writes the first lines below for its own signals and span.

```python
import signalviewer as sv
rec = sv.load("flight.bin")
t, roll = rec.signal("ATT.Roll")
df = rec.to_dataframe(["ATT.Roll", "ATT.Pitch"], t0=10, t1=60)     # one time base
rec.info(match="ATT.*"); rec.stats(["ATT.Roll"], t0=10, t1=60); rec.when("ATT.Roll > 30"); rec.overview()
rec.plot(["ATT.Roll", "ATT.Pitch"], "att.png", panels=True)        # the same as info / stats / when / overview / plot
sv.load("run.csv", time_part=2)                                    # a time that starts again: its second part ("row": all in a row)
sv.show(t, {"roll x2": 2 * roll}, name="from my notebook")         # into the open app

rec.objects()                                    # the map objects: name, class, frame, origin, why
nav = rec.object("XKF1[0]")                      # t, lat, lon, alt (NED placed on Earth), roll, pitch, yaw, vn, ve, vd
cmp = sv.compare_objects(rec, reference="POS", objects=["XKF1[0]", "XKF1[1]"], what=("position", "attitude"))
cmp.stats()                                      # object x component -> rms, mean, max_abs, p95_abs, t_max_abs
cmp.errors(); cmp.values(); cmp.to_csv("errors.csv"); cmp.to_mat("errors.mat")
sv.similar(rec)                                  # families of similar signals
sv.compare_signals(rec, ["XKF1[1].Yaw [deg]"], reference="XKF1[0].Yaw [deg]")   # angles wrapped
sv.map_image(rec, path="map.png"); sv.map_html(rec, path="map.html")
sv.report(rec, "report.pdf", compare=cmp)        # the map, the error plots, the statistics table
```

## Your own formats

`signalviewer-cli readers` shows the readers folder (`~/.signalviewer/readers`) and what is in it;
`readers --example` writes a Python reader to start from:

```python
@reader(extensions=[".kv"], name="key=value lines")
def read_kv(path):
    ...
    return {"time": t, "signals": {"speed": speed, "mode": codes}, "labels": {"mode": {0: "IDLE", 1: "RUN"}}}
```

Return one time for all signals, or a tuple `(time, values)` for a signal with its own time, or
`None` for "not my file". Saving the file is enough - no restart.

## Decode messages in CI: `messages`

```bash
signalviewer-cli messages link.pcapng --signal "udp 14550>14555" --structure link.svmsg.json --out decoded.csv
signalviewer-cli messages uart.csv --decode link.svdecode.json --max-bad 5 --junit messages.xml
signalviewer-cli messages dump.bin --structure telemetry.h --json
```

Decodes a byte signal (a CSV / log column, a capture's stream, a raw dump) by a structure - a `.svmsg.json`, an ICD
layout, or a C header / ICD table / MAVLink XML imported as in the panel - or by a decoding template (its signals,
directions and structures). Without either, the structure saved beside the file is used, else the one the app
proposes. It prints the messages by type, the bad ones (checksum, footer) and the unknown ones; `--out` writes the
recording (one file per stream when there are several). The exit code is 1 when more than `--max-bad` messages are bad
(default 0) or more than `--max-unknown` are of types the structure does not describe; `--junit` writes a test per
stream.

## Raw binary packets (ICD layouts)

A `<name>.icd.json` in the readers folder describes packets as they come off the wire; files with
its extensions then open as signals `<packet>.<field> [unit]`. Try it with
`signalviewer-cli readers --example-icd run.tlm` (a layout and a recording).

```json
{"name": "Bench telemetry", "extensions": [".tlm"], "byte_order": "little",
 "header": {"sync": "0xA55A", "size": 4, "id": {"offset": 2, "type": "u8"}, "length": {"offset": 3, "type": "u8"}},
 "packets": [{"id": 1, "name": "NAV", "size": 14, "time": "t_us", "time_scale": 1e-6, "fields": [
   {"name": "t_us", "offset": 0, "type": "u32"},
   {"name": "alt", "offset": 4, "type": "i32", "scale": 0.01, "unit": "m"},
   {"name": "mode", "offset": 10, "type": "u8", "enum": {"0": "IDLE", "1": "CLIMB", "2": "CRUISE"}},
   {"name": "armed", "offset": 11, "type": "u8", "bits": [0, 1]},
   {"name": "volt", "offset": 12, "type": "u16", "scale": 0.001, "unit": "V", "byte_order": "big"}]}]}
```

Types `u8 i8 u16 i16 u32 i32 u64 i64 f32 f64`; value = raw × scale + `offset_value`. Time from a
packet's field, else from the header (`"time": {"offset", "type", "scale"}`), else the packets are
numbered. Noise, unknown ids and a cut-off end are skipped to the next sync and counted in the load
report. YAML layouts (`.icd.yaml`) work when PyYAML is installed.

## CAN bus logs

candump logs (`.log`), Vector ASC (`.asc`, classic and CAN FD lines), Vector BLF (`.blf`) and ASAM MF4
(`.mf4`; these two need the optional `[can]` extra: `pip install "signalviewer[can]"`) and CAN frame tables (`.csv`
with time, id and data columns) open with every `.dbc` next to the log or in the readers folder. Signals are named
`<Message>.<Signal> [unit]`, each message at its own rate; value names become text values.
Multiplexed signals, float signals, 29-bit ids and CAN FD payloads are decoded; frames whose id is
in no `.dbc` are counted in the load report.

## With pip: full or light

`pip install signalviewer` has everything. `pip install signalviewer-lite` is the core (CSV, MATLAB
v5, ArduPilot .bin, CAN, binary layouts, every plot and analysis, HTML reports); its extras:
`[parquet]` `[hdf5]` (.h5, MATLAB v7.3) `[mavlink]` (.tlog, live) `[px4]` (.ulg) `[ros]` (.mcap)
`[reports]` (PDF, Word, images) `[desktop]` - or `[all]`. A file that needs a missing extra says which.
Install one of the two packages, not both (they install the same `signalviewer` module).
