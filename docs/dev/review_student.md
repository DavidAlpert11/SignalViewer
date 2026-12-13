# Review: a 3rd-year engineering student uses Signal Viewer for coursework

**Who:** a 3rd-year aerospace / mechanical student who has never seen the app. They have lab recordings and
homework models and must hand in a short report with plots and numbers.
**When / build:** 2026-12-13, `main` at `eb89b17`, run from source (`python run.py --no-open`, clean `HOME`),
driven with Playwright (Chromium 1400×850), in English and Hebrew. Also tried the command line (`cli.py`).
**Homework data (made by the "student"):**
- `step_sim.csv`: a 2nd-order step (ωn = 4 rad/s, ζ = 0.3, step at t = 1 s; columns `time,u,y`, 100 Hz)
- `step_meas.csv`: the "measurement" of the same thing: 50 Hz, 50 ms delay, +2 % gain, noise, angle in degrees
  (`t [s],cmd,pitch_deg,accel_z [m/s^2]`)
- `lab_semicolon.csv`: European export (`;` separator, `,` decimal)
- `hw_sim.mat` (one signals struct, label `"u,y"`) and `hw_sim2.mat`: Simulink *Structure with time* with **two
  root outports** (`yout.signals` is a 1×2 struct array, each with `values`, `label`, `blockName`)
- `examples/copter_flight.bin` (ArduPilot log)
- `msd.py`: a homework sweep script (mass-spring-damper, reads the params JSON, writes one CSV row)

Expected answers, worked by hand: overshoot 37.2 %, settling 2.81 s (2 %) / 2.54 s (5 %), rise 0.33 s (10→90 %).

Screenshots are named below (`shots/NN_*.png`); they were taken in the session's scratchpad and are **not**
committed (only this file is). Every step is written so it can be repeated.

---

## Summary - the top 5

| # | Finding | Kind |
|---|---------|------|
| 1 | A Simulink `.mat` with two or more root outports (*Structure with time*) loads **without its signals**, silently | Blocker |
| 2 | Sweeps, *Start from nothing*: the app does not create the results folder the runs write to, so a plain student script fails every run; after a fully failed round 1, *Next round* / *Reset* do nothing (on current main the reason is now given and *Re-run failed* recovers the runs, but the loop stays "stopped by an error" - see the re-test below) | Blocker |
| 3 | No step-response numbers on demand in the app (overshoot / rise / settling / peak time of a chosen signal): only through a hand-written `checks.json`, or an automatic card that needs a "command / response" pair of the same scale, with an unstated 5 % band | Missing |
| 4 | Comparing a simulation with a measurement whose signal names differ (`y` vs `pitch_deg`): Compare only pairs equal names (it compared `tout` with itself, "100 %"); the mapping exists only in a CLI tolerances JSON | Missing |
| 5 | Sweeps round 1 does not run the values the student typed (`1:1:5` × `0.2:0.2:1` = 25 shown as the envelope; 16 run, `c = 0.6` never), and several labels contradict each other after a run | Confusing |

What worked well (keep it): opening files through the in-app browser; units read from `name [unit]` headers;
the semicolon / decimal-comma CSV; the formula language (`pi`, `rad()`, `lowpass()`, cross-file `y - pitch_deg/30`
with interpolation and the ≈ mark); clear formula errors ("A "(" is not closed"); the "much larger than the other
lines → right axis / own plot" hint; PDF and Word export (a clean page with the plot, axis label `time [s]` and a
statistics table); the CLI `check` with `overshoot` / `settle` / `rise` requirements - its numbers match the hand
calculation exactly (37.23 %, 2.81 s, 0.33 s); the smart-sweep demo; Hebrew RTL layout overall; the workspace
restored on reload.

---

## Blockers

### B1. Simulink "Structure with time" with several outports: the signals are dropped, nothing said

**Steps:** make `hw_sim2.mat` the way Simulink saves `yout` for a model with two root outports
(`yout.time` N×1, `yout.signals` a **1×2 struct array**, each `values` N×1, `label` `'u'` / `'y'`). Open it
(*Open files*), or `python cli.py info hw_sim2.mat`.
**Seen:** the file opens with **one signal, `tout`**. No warning, no "1 variable could not be read". The CLI says
`hw_sim2.mat: 1 signals`. (`shots/16_mat_structarray.png`)
**Expected:** `yout.u` and `yout.y` (the CC14 naming), each on `yout.time`.
**Why it matters:** this is the default output of almost every homework model with more than one outport; the
student concludes the app "can't read my Simulink file" and leaves. The single-struct case (`hw_sim.mat`, one
`signals` with `values` N×2) does load, as `yout.u,y[1]` / `yout.u,y[2]` (the label is not split at the comma - see N7).
**Where:** `backend/svcore/mat_loader.py` `_walk_scipy` (≈ line 88): a struct array is walked only when
`obj.size == 1`; any larger struct array returns silently. `_SIM_VALUES` / the CC14 renaming (≈ line 279) expects
`var.signals.values` only. The v7.3 (h5py) path likely needs the same (struct arrays are references there).
**Suggest:** walk struct arrays element-wise (`var.signals(k).values`, named by its `label`/`blockName`), and say
in the load report when anything was skipped.

### B2. Sweeps - "Start from nothing" with my own script: one failed round 1 kills the study

**Steps:** Sweeps → *Start from nothing* → *Paste a header line…* `k,c,overshoot,settling_time,run_id` → set
`k`, `c` to Parameters, values `1:1:5`, `0.2:0.2:1` → Next runs → Run settings → *The command for one run*
`python /…/msd.py {{params_file}}` → *Send round 1* → save the study (`hw3.svstudy.json`). My script writes to
`p["out"]` with a plain `open()` - like every student script.
**Seen:**
1. All 16 runs fail: `FileNotFoundError: …/results/T1/<run_id>.csv` - the app writes `out` into the params file
   but does **not create** `results/T1/`. (`next/round_1/submit.log`)
2. The screen shows *failed 16* and a red "stopped by an error" chip, but **no reason**: neither the traceback nor
   the server's error (`Table 'T1' has no rows (paths: next/round_*/collected_T1.csv)`) is shown, and the docs say
   "the loop stops and shows the end of the command's output". (`shots/42_round1_done.png`)
3. The card above says **"Round 2 is ready to run"** although round 1 produced nothing; Data and Results steps say
   "after round 1". (`shots/48a_after_next.png`)
4. After fixing the script, there is **no way to run round 1 again**: *Next round* flashes "running" and returns to
   the same error (no new round folder, the script is not started), *Reset* is disabled in the UI and, called through
   the API, does not help either; even deleting `next/` does not. Only a new study (history emptied) runs - then all
   16 runs succeed.
**Re-test on current main (`cc7053c`):** see *Re-test* below - the error now carries the end of the run's log,
and *This round's runs ▸ Re-run failed* brings the 16 results back; the folder is still not created and the loop
state stays in error.
**Where:**
- the results folder: `backend/svcore/launcher.py` creates the params folders (≈ lines 133, 197) but not the
  directory of `out` / `results.glob`; the demo's `sim.py` does `os.makedirs` itself (line 70), which hides this.
- the hidden error: `frontend/src/components/sweeps/RunPanel.tsx` ≈ line 127 shows `p.error` only on the `first`
  card, and after round 1 the first card is round 2's; `StudyPanel.tsx` ≈ line 58 hides every "has no rows" error.
- the dead end: `backend/svcore/loop.py` (`start_background`) with `svcore/sweeps_common.py` ≈ line 149 raising
  "has no rows" when a round brought nothing back - a round with no results should be re-runnable (re-send the same
  proposals), and *Reset* should be enabled when the loop is in `error`.
**Suggest:** create the result's folder before each run; show the last lines of `submit.log` for failed runs
("3 of 16 failed - the last lines of one:" …) with a button to open the log; a *Run this round again* when a round
returned nothing.

---

## Missing features a student needs

### M1. Step-response numbers (MATLAB `stepinfo`) for any signal, in the app
**Steps:** open `step_sim.csv`; look for overshoot / rise / settling time. Checks → "No commanded / measured pair
found by the names" → *Add a pair…* `u → y` → a card appears: "y: 1 step – overshoot up to 37.2 %, settled within
2.54 s". (`shots/12_checks_pair.png`)
**Problems:**
- the settling band is **not said**: 2.54 s is the 5 % band; most courses use 2 % (2.81 s). Its band also widens by
  itself to 3× the noise (`svcore/autocheck.py` ≈ lines 186-190) - a student can't know which band was used.
- no rise time, no peak time, no steady-state value / error in the card.
- the measured file (`cmd` 0→1, `pitch_deg` 0→30°) gives only "pitch_deg stays away from cmd – RMS error 28 (67 %),
  lasting offset 29.8": a response in other units than its command gets **no** step numbers.
  (`shots/13_pair_meas.png`)
- adding the pair writes a `<file>.names.json` beside the student's data without asking first (it says so after).
- the report's *A value* has max/min/mean/… but no overshoot / settling / rise. The CLI `check` has them all and
  is exact (`kind: overshoot | settle | rise`, `target` for a response without a command) - but only through a
  hand-written JSON file.
**Where:** `svcore/requirements.py` (the measures exist), `svcore/autocheck.py` (`stepResponse`), the Inspector's
statistics, `frontend/src/i18n/flightlog.ts` `h_stepResponse_*` (add the band), the report's value picker.
**Suggest:** a *Step response* entry (Inspector, on the selected signal between the cursors, or *Measure ▸ Step
info*): initial / final value (or a given target), overshoot %, peak time, rise 10–90 %, settling at a chosen band
(2 % default), each insertable into the report like *A value*. And a *Requirements…* editor that writes the checks
file the CLI reads.

### M2. Compare a simulation with a measurement whose names differ
**Steps:** open `step_sim.csv` and `step_meas.csv` → Compare. **Seen:** the only shared signal found is… none of
the student's; with `hw_sim.mat` open it compared `tout` with `tout`, "100 %". (`shots/17_compare.png`)
The way to pair `y` with `pitch_deg` (with a gain of 30 and a time shift) is the tolerances JSON for the CLI
(`"signals": {"phi": {"as": "ATT.Roll"}}`, `docs/sim-vs-flight.md`). The GUI route is *Create ▸ Two signals ▸ A − B*,
which gives a difference but not Compare's verdict, tolerance band and "worst moment".
**Suggest:** in Compare, *Pair signals…* (A's signal ↔ B's signal, optional gain / offset / unit), kept in the
tolerances file. Also leave time vectors (`tout`, `time`) out of the similarity list.

### M3. Units on derived signals
`pitch_deg * pi / 180` → `pitch_rad` has **no unit** and there is no unit field in *Create*. Units are read from
`name [unit]` headers, but `pitch_deg` (a `_deg` suffix) gets none either. For a report, axis units matter.
(`shots/08a_f_rad.png`) **Where:** Create panel (`frontend/src/components/Create*.tsx`), `svcore/formula.py` (a
`rad()`/`deg()` call could carry the unit), the CSV loader's unit guess (`csv_loader.py`).

### M4. Picking signal names in a formula
In *Formula* mode the signal list is replaced by the panel; names must be typed from memory (and a typo is caught
only when creating). An insert-a-signal picker (or autocomplete) next to the function buttons would help.
(`shots/07_formula_empty.png`)

### M5. Report plots for a lab report
The PDF plot has an x label `time [s]` but **no y label / unit**, no figure number or caption; the legend says
`y · step_sim.csv`. Students are graded on labelled axes. (`shots/25_pdf-1.png`) A per-plot title / y-label / caption
that the PDF and Word use would cover it.

---

## Confusing UI and wrong texts

### C1. Sweeps round 1 is not the grid the student typed
Envelope `1:1:5` × `0.2:0.2:1` → the Columns step says **envelope 25**, Next runs says **16 sets × 1 scenarios =
16 runs**; the study file has `"start": {"grid": {"k": 4, "c": 4}}` and ran `c ∈ {0.2, 0.4, 0.8, 1}` - 0.6 skipped,
nothing on screen explains it. For homework ("sweep k = 1..5 and c = 0.2..1") the student wants exactly the 25.
**Where:** the start grid (`start.grid`, Next runs / `RunPanel.tsx` `rcRound1`). **Suggest:** default round 1 to
the full envelope when it is small (say ≤ 200 runs), and say "4 of your 5 values of c (0.2, 0.4, 0.8, 1)" otherwise,
with a way to choose "all".

### C2. Sweeps texts that contradict
- Before a command is given: "Missing: the command." and "Say how one run is started in **Send runs (Data)**" - but
  the command field is right below, in *Run settings* on the same page; Data has no such field (clicking *What varies,
  how to run* in Data opens Columns). (`shots/39_next_runs.png`)
- "Send runs: 0 of 3" under Columns, "✓ 1/3", "✓ 2/3" in Data - three counters for one checklist, never listed.
- *Paste a header line* guessed **all four** columns (`k`, `c`, `overshoot`, `settling_time`) as Outputs; `k`, `c`
  are clearly the inputs (they are first, and a student's sweep header usually starts with them). (`shots/34_columns_guessed.png`)
- With parameters chosen but no values yet, the first tile says **"continuous · In the envelope"**. (`shots/35_params_set.png`)
- After the demo's round 1 (768 runs), the Data step still says **"no runs yet"**. (`shots/30_demo_round1.png`)
- The status bar says **"Study: –"** while the study `hw3` is open and named in the top bar. (`shots/44_study_reopened.png`)
- Sweeps forgets the open study on reload (Recordings restores its workspace), and *Continue* lists no recent study.

### C3. Goal step: the table is cut off
At 1400 px the Goal table is ≈ 370 px wide inside a wide empty page; the *Optimize* column is hidden and must be
scrolled sideways. (`shots/45_goal.png`) **Where:** `frontend/src/components/sweeps/GoalsStep.tsx` / its CSS.

### C4. "Found in …: Actuators (1 signal)" for a homework step input
A plain `u` column is announced as an actuator, `cmd` / `pitch_deg` are not recognised as command / response.
For non-flight data the chips under the list read as noise. (`shots/04_opened.png`)

### C5. The Open dialog has rename and delete (🗑) on every file
In a file-*open* dialog a trash icon next to the lab data is a risk for a student clicking around.
(`shots/03b_selected.png`) **Where:** the file browser dialog (`frontend/src/components/FileBrowser*.tsx`).

### C6. Toasts pile up over the plot
After three formulas, three toasts ("Made …", "… is much larger…", the error) cover the lower half of the plot.
(`shots/08d_f_syntax.png`)

### C7. Hebrew: LTR snippets mirrored in RTL
In *Create ▸ Formula* (Hebrew), the function buttons read `abs)`, `sqrt)`, `sin)`, `deriv)`, `where)` - the
parenthesis is mirrored; the hint text `{Speed [m/s]}` / `{קובץ:שם}` is scrambled by bidi. (`shots/52_he_formula.png`)
**Where:** the formula buttons and hint in the Create panel - wrap code in `dir="ltr"` / `<bdi>`.

### C8. `run.py` on a busy port
A second `run.py --port 8731` while one is running ends with a traceback `RuntimeError: the app's server stopped
while starting (port 8731)` - "port 8731 is in use (another Signal Viewer?) - open http://127.0.0.1:8731 or use
--port" would say what to do. **Where:** `run.py` `_serve` (≈ line 328).

---

## Nice to have

- **N1.** The automatic overshoot on a noisy measurement takes the step's start from one noisy sample:
  CLI `pitch_deg: overshoot 40.82 % of the step -1.7 → 30` (true ≈ 38 %). A median of the samples before the step
  would be steadier (`svcore/requirements.py`, `overshoot`).
- **N2.** A "homework" example: a 2nd-order step (sim + noisy measurement) with the step numbers and a 2-page
  report - most students' first file looks like this, not like a flight log.
- **N3.** *Export ▸ Copy as MATLAB code* beside *Copy as pandas code*.
- **N4.** `/api/sweeps/common` answers **400** on every edit of a new study with no tables (seen as console errors
  while filling Columns). Harmless, but noisy for anyone who opens the dev tools.
- **N5.** The report's *A value* signal field is free text; "Choose a signal first." when empty - a dropdown of the
  open signals would avoid typos.
- **N6.** Opening a 10 s CSV beside a 246 s log with *Link time* on: the toolbar says `step_sim.csv 9.99 s` while the
  time bar runs to 246.4 - which file the toolbar describes is not obvious.
- **N7.** A Simulink signals struct with `values` N×2 and `label` `"u,y"` loads as `yout.u,y[1]`, `yout.u,y[2]`;
  splitting the label at commas would give `yout.u`, `yout.y`.

---

## Re-test on current main (`cc7053c`, after the coordinator's note) - Sweeps ▸ *Try it with an example*

*Run from the app* now has **Try it with an example ▾** (16 cases in four groups: how the runs are started, how the
results come back, the next round's engine, design choices) and *From a template ▾*.

- **One run at a time** (`shots/62_b.png`): one click opens a study with a checklist banner (1 Send round 1 · 2 what
  you should see + *Open Results* · 3 *Run until a stop condition* · 4 put your own program in place of `pid_run.py`,
  *See the program*). *Send round 1* ran 8 sets × 3 winds = 24 runs one after the other and opened them as a table;
  Goal "2 limits · 1 to optimize", Results "2 of 8 sets hold". Clear and it works - the best place for a student to
  start, and *See the program* is exactly the contract a student needs (read the params file, write one row).
  Suggest: link it from *Start from nothing* too ("first time? try an example"), and say in step 4 that the program
  must create the folder of `out` (or have the app create it - B2).
- **A run that fails** (`shots/63_b.png`): Kd = 18 fails on purpose; the round goes on, 21 of 24 rows come back,
  Data says "21 runs", the checklist points to Failed in Rounds and *If a run fails: retry N times* in Run settings.
  Good.
- **Round 1 takes** now offers *The start grid / The first / Spread / All* with *How many sets* - the way to run the
  whole typed grid exists (C1 then becomes: make *All* the default for a small envelope, and say which values the
  start grid skips).
- **B2 again, through the API on the same build** (a study like `hw3`, a script without `makedirs`): all 16 runs fail;
  the loop's error now reads "No run of round 1 gave a result in the results folder (…) - sent 16, failed 16. The
  output (…/logs/<run>.log) ends with: … FileNotFoundError …" - the reason a student needs. After fixing the script,
  *Next round* still ends with "Table 'T1' has no rows" and starts nothing; `launcher/rerun-failed` (*This round's
  runs ▸ Re-run failed*) re-runs the 16 and `merge` reads 16 back (`done 16`), but the loop stays `state: error` with
  the stale "has no rows" text and `best: null`. So: recoverable now, but only through a tab the error does not
  point to; the error should say "fix your program, then *Re-run failed*", and a successful merge should clear it.
  Still open: the app does not create `results/<table>/`.

---

## Task log (what the student did)

| Task | Result |
|------|--------|
| Install from source, run, open the browser | OK (`grep -vi pywebview …`, `npm ci && npm run build`); note the repo's Playwright pin needs the browser's path |
| Open CSV (sim + measurement) | OK; units from `[...]`; `t [s]` taken as time |
| Open European CSV (`;`, decimal comma) | OK, values correct |
| Open Simulink `.mat` | single struct OK; **two outports: signals lost (B1)** |
| Open ArduPilot `.bin` | OK; 73 signals by message, ready templates, health chips |
| Plot sim vs. measurement | OK; good "different scale" hint |
| Formula: deg → rad, low-pass, sim − meas across files | OK; no units on results (M3), names typed by hand (M4) |
| Overshoot / settling time | only via *Add a pair* (5 % band, unstated) or a hand-written checks file + CLI (M1) |
| Compare sim to measurement | names differ → nothing to compare (M2) |
| Report → PDF, Word | OK; plot without a y label (M5) |
| Sweeps: demo | OK, converges; "no runs yet" label stale (C2) |
| Sweeps: own Python script | **dead end after a failed round 1 (B2)**; works after a fresh study; round 1 ≠ the typed grid (C1); on current main recoverable via *Re-run failed* |
| Sweeps: *Try it with an example* | OK - *One run at a time* and *A run that fails* run and explain themselves well |
| Command line | `info`, `check --auto`, `check --checks` OK and exact |
| Hebrew | RTL layout good; mirrored parentheses in formula buttons (C7) |

---

## סיכום קצר (עברית)

סטודנט שנה ג' (אווירונאוטיקה / מכונות) שלא מכיר את האפליקציה עבר על משימות קורס: פתיחת CSV, ‏.mat מ-Simulink ו-.bin,
גרפים, השוואת סימולציה למדידה, נוסחאות (deg→rad, מסנן), זמן התייצבות וחריגה, סוויפ של מודל שיעורי בית ודוח PDF / Word.
**חוסמים:** (1) קובץ Simulink עם שני Outports או יותר (Structure with time, מערך structs) נפתח בלי הסיגנלים - בשקט;
(2) ב-Sweeps עם סקריפט משלי: האפליקציה לא יוצרת את תיקיית התוצאות וכל ריצות סבב 1 נכשלות; Next round / Reset לא עוזרים
(ב-main העדכני השגיאה כבר מציגה את סוף הלוג, ו-Re-run failed מחזיר את הריצות - אבל הלולאה נשארת במצב שגיאה).
"Try it with an example" החדש עובד יפה ומסביר את עצמו - נקודת ההתחלה הנכונה לסטודנט. **חסר:** חישוב stepinfo (חריגה, זמן עלייה, התייצבות ברצועה
שנבחרת - כרגע 5 % בלי לומר) על כל סיגנל, ישירות לדוח; השוואה בין סיגנלים בשמות שונים; יחידות לסיגנלים נגזרים; תוויות
ציר Y בדוח. **מבלבל:** סבב 1 מריץ 16 מתוך 25 הערכים שהוקלדו; טקסטים סותרים ב-Sweeps; טבלת המטרה חתוכה; בעברית
הסוגריים בכפתורי הנוסחה הפוכים. **עובד טוב:** פתיחת קבצים, CSV אירופי, שפת הנוסחאות, ייצוא PDF / Word, וה-CLI
(`check` עם overshoot / settle / rise - מדויק לחלוטין).
