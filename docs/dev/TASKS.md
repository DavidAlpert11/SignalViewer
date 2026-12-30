# Work queue and handoff

The **active work queue**: what is open, the specs and a short log, so any developer or agent can pick up cold.
Every rule and practice (how to work, test, release) is in `/CLAUDE.md`;
`ROADMAP.md` is the catalogue (every task ID, ticked `[x]` when done); `CHANGELOG.md` says what each version brought.

**Starting a new session** - paste this, with the task in the last line:

> You are working on Signal Viewer (repo davidalpert11/signalviewer, branch main). Read CLAUDE.md and follow it,
> then `docs/dev/TASKS.md` (Current state, Open specs). The owner writes in Hebrew - answer him in Hebrew. Do not
> change the version unless he asks for a release. Work one task at a time; after each, run the checks and the
> relevant e2e, update CHANGELOG (user-facing), ROADMAP and TASKS, and commit small. With push access, push each
> finished task to main at once, then verify and fix forward (CLAUDE.md "Publishing"); without it, one patch
> (skill `sv-patch`). End with a short summary in Hebrew of what changed and why, and how to see it.
> Task: …

**History is in git, not here.** This file keeps only what is open and the last days' log. The whole file as it was
before the clean-up of 2026-12-11 (every round's status row, every built spec as the owner asked it - EX, MS, FI, AR,
RP, N16, TR14 … - and the log back to 2026-11-19): `git show 1b2888ef:docs/dev/TASKS.md`. Older: `git show
4f514f27:docs/dev/TASKS.md` (1.29.1 - 1.32.0), `git show 7b16eef:docs/dev/TASKS.md` (up to 1.29.0), `git show
6477fd8:docs/dev/TASKS.md` (up to 1.28.0); the removed planning files: `git show 7b16eef:docs/dev/<name>`,
`git show 1b2888ef:docs/dev/SPEC_1_38.md` (the 1.38 "calm and clear" spec, built).

**Keep this file current** after every finished task (or when you stop in the middle): "Current state", the
task ticked in `ROADMAP.md`, the user-facing line in `CHANGELOG.md`, and a line in the Log.

---

## Current state

Everything finished before 2026-12-27 (status rows, specs, the log) was taken out of this file on that day: `git show bd6f0535:docs/dev/TASKS.md`.

| Task | Status | What is left |
|---|---|---|
| **ONE-1** (owner, 2026-12-30: "no need for each variable's role in Run, only a line of how one run will look") | DONE 2026-12-30 | later, if he asks: one field name in two files (`a.xml:gain`, `b.xml:gain`: `launcher.sources` holds one file a name); one file given to several ticked variables; a confirmation before a Monte Carlo round whose command has a fixed seed |
| **MS-2** (owner, 2026-12-30: "I stop, or a stop condition comes, and I add a scenario or values to one - will it work?") | DONE 2026-12-30: a value more worked; a new scenario column sent an empty value and stood still at the end (`counted.in_every_scenario_column`, `sweeps_common.scenario_names`, `run_pool.taken_sets`) | - |
| **REL 1.65.1** | PREPARED 2026-12-30 at the owner's word: ONE-1, MS-2, the version, CHANGELOG, What's new, docs, the validation page | the owner: the tag, once the full run on GitHub (`nightly`, by hand) is green on that commit |
| **REL 1.65.0** | PREPARED 2026-12-29 at the owner's word: the version, CHANGELOG, What's new, README and docs, the validation page, pictures of Sweeps | the owner: the tag, once the full run on GitHub (`nightly`, by hand) is green on that commit; `pypi` in the build run; the packages and `latest.json` into the updates folder. The tag was made on GitHub's site and the build refused its empty page: he deleted it and runs the failed jobs again; for the next version `tools/release_page.py` takes such a page |
| **REL 1.64.0** | RELEASED 2026-12-27: `v1.64.0` on 325599d9; it holds all of 1.63.0, which was never tagged | the owner: approve `pypi` in the build run; copy the packages and `latest.json` into the updates folder |
| **SWP-1 ... SWP-5, HPC-1, KEY-1, SAVE-1, RES-1** | built and on main (2026-12-29); the managing session handed over: `briefs/HANDOFF_1_65.md` | **FIN-1** (`briefs/FIN1.md`): what was put off, ideas of similar tools, another computer, the end |
| **FIN-1** | DONE 2026-12-29 (03:10 - 08:30 UTC), the reviews' and the new user's findings fixed | done: A1-A4, A6, A7, A10, A11 but one; B1-B6; C1, C2, C4-C6; D (RMT-1). *Not built, with their price:* A5 one template dialog (2-3 h), A8 pause and priority for a wrapper (2-3 h; a farm's pause 1 h), A11 *Run the best again* three times at a press (2-3 h: equal runs are one everywhere), C3 a hopeless run stopped early (the search would learn "barely broken" from it: needs an estimate of *at least so much* in `steer.py`, a mark through `next_sets.py`, and rows with an unknown goal). *Not tried:* two real computers, a real SMB / NFS share, a real Windows or macOS notice |
| **AGT-1** | done 2026-12-28, as he asked: `.claude/agents/` (explorer, builder, reviewer, architect), the guard hook, skill `sv-agents`, CLAUDE.md *The agents* | - |
| 1.65, the full run on GitHub | 52319678412 on 3c2be1e7 (H in): all green but 3 browser tests of part 4/8, see the Log | find whether each is the app's or the test's; fix; run again |
| **1.65** | **IN WORK since 2026-12-27**, a managing session with agents: `RUN_1_65.md` (order, owners of files, *Done when*); specs in *1.65* below. The letters: the next table | CMP-1: he said yes (its section, *Second proposal*). MAP-1: he said to go by the default |

**1.65, letter by letter** (updated at every merge; branches `claude/v165-<letter>`):

| | Task | State |
|---|---|---|
| 0.1 | The start measured | done: *Numbers of the start* |
| 0.2 | This file cut to what is open | done |
| 0.3 | The card of an operation, one done as the pattern | merged b46ee6b2 (`svcore/operations/`, ARCHITECTURE.md *The card of an operation*) |
| A | ARCH-3: every operation a card | done 2026-12-28: 33 cards, a new operation is one file and its test. Left: *After wave 1* below |
| B | ARCH-2: the study engine | done 2026-12-28: `launcher.py` is the door of `svcore/launch/`; studies in the tests by a clock of their own (`tests/study_clock.py`), one real run of each kind stays (`test_study_real_runs.py`) |
| C | TST-1, ARCH-2: build and layers | done 2026-12-28; seen on GitHub: packages in 15 minutes, the update tests on them green on the three systems, the backend tests red (pytest 9.2, newer pydantic, Windows' line ends: fixed, 5,980 green here with GitHub's own versions). The second run: 4 of about 18,000 red, all of the tests' own, fixed. Left: a green `nightly.yml` |
| D | ARCH-2: typed answers of objects and maps | done 2026-12-28: 29 routes, `frontend/src/api.gen.ts`; two rules without a shared table (a distance in words, `comparable`) |
| E | MENU-1 and the small ones of OPEN-1 | done 2026-12-28 |
| I | CMP-1 (*Second proposal* and his two corrections) | done 2026-12-28, as P. Left: *After wave 1*, Compare |
| W | WCH-1 (What changed, Where they parted) | done 2026-12-28, as P |
| P | HIP-1 (the parallel plot's page) | done 2026-12-28 by a second account, checked and merged here |
| G1 | DRV-1 | done 2026-12-28 by the second account (c4ca415d), checked and merged here. Left: *After wave 1*, Made signals |
| F | IMP-1, IMP-2: the numbers | done 2026-12-28: `svcore/motion_estimate.py`, `POST /api/objects/estimate`, the fall to the terrain (`ballistic.Floor`). Never tried on a real landing: none in the repository. Drawn by G2 |
| G2 | The map: hooks, IMP drawn, XY-1, MAP-1 | done 2026-12-28: checked and merged; its report: `briefs/G2_report.md`, all eight remarks answered (the Log). Left: the owner tries it on a computer with a graphics card, playing with the camera on an object; never tried on a real landing |
| H | Tests as stories | done 2026-12-28 by the second account (b1e88504), checked and merged here: five stories in place of 14 files (70 tests), `tools/mutation_check.py`. Left: the other areas, one at a time; the parallel plot's page (P) was left as it was |

**Numbers of the start** (this cloud machine, 4 cores; the end is compared with them):

| | 2026-12-27, before 1.65 | after wave 1 |
|---|---|---|
| Backend, whole, `-n 4` | 27 min 36 s; 5,727 passed, 40 skipped, 1 failed: `test_demo`'s minute, 61.9 s alone on this machine too. Up to 4 light processes ran beside it now and then: a little long | **13 min 15 s**; 5,971 passed, 40 skipped, none failed |
| The same, added up | 105 minutes of one core; 50 tests of 5,768 take 34 %, 300 take 75 %; `test_study_cases` 14 min, `test_sweep_head` 6.6, `test_report_rp1` 4 | 52 minutes; core alone: 1,725 tests in **85 s** |
| tsc / Vitest / mypy / lint / arch | 55 / 34 / 75 / 2 / 5 s; all green (tsc and mypy side by side) | side by side 68 s |
| A build on GitHub (1.64.0) | 81 - 90 minutes a system, 70 - 74 of them the backend tests | packages for the three systems 14 min 46 s after the start (run 52220327625, 2026-12-28) |
| *derivative* named | in 38 files of the code; an operation added in about 13 | the operation itself in 9 files (18 before, counted the same way); one is added in 1 and its test |

**After wave 1** (found by its agents, not done):

- Old faults: a distance in words differs, *50.3 m* in the report and *50 m* in the app (`story.py fmt_dist`, `mapDefaults.ts fmtDistance`); a height above the start when the first altitude is missing is read
  differently by the map and by the height profile (read, not reproduced); `test_globe3d.py` waits a fixed 300 ms for the mouse's height.
- `frontend/src/api.ts` writes the types of the operations' cards by hand though the route declares them: the operations' routes in a file of their own, in `make_api_types.py` AREAS.
- Compare (found while checking CMP-1 on made-up recordings): a delay is not said for a signal that is nearly periodic, also when another signal of the same recording gave it (try that one's delay on it); a percent of the
  range widens about half a stretch before the signal begins to swing; the parallel plot's page rounds a range's end in its chip (*1 - 203* where 203 is out).
- Made signals (G1's own list): *For the other files too* after *Change this signal* replaces another change that was there, with no warning (*Undo* brings it back); with one file open `derivative(Speed)` and
  `derivative(RPM)` probably count as one signal for the colour (`sameSignalKey`; read, not seen on the screen; so before G1).
- Operations: `store/actions/plots.ts` (KEEPS_SIZE) and the pairs' rows still name operations; `createSmoothGroup` is made for one operation only.
- `test_reasons_walk[1]` on Windows, once in four nights (a run that ran and wrote nothing counted *not run*): probably the same as macOS' of 2026-12-28 - the tests' wait (`_quiet`) returned between a round's end and the look
  that writes its table; it looks once more now. A second time: read it as a fault of the count.
- The slow machines of GitHub are played here: `SV_SLOW=4 SV_LAG=150 pytest tests/e2e/...` (`conftest.slowed`). Red there only, three nights in a row: the curtain of `test_map_calm`, the wheel of
  `test_globe3d::zooms_towards_it` - after G2.
- Tests: what is heavy now is the product's own work - a whole report 5 - 15 s, `departures`, the pictures. Core measured again 2026-12-28: 1,637 tests, 96.6 % of the lines, 282 test-seconds; again at the end of wave 2 (`pytest-cov` is needed; 50 minutes beside other work).

**After wave 3** (seen by the fresh readers, not done):

- A track whose heights start at 0 over high ground (heights above the start) is drawn on the map as above the sea - under the ground at its end - while *Where it would come down* reads it rightly: one rule for both (the map's `altRef`; before 1.65 too).
- *Undo* of objects put on a map leaves the signals made for them (`lla_Pos_enu`, *no height*) in the list. In the comparison table *Δ mean* is of each file's whole signal, the other columns of the time both have: a signal with missing data shows a mean difference with an RMS of 0.
- A delay is not said for a partly periodic signal. A noise burst of a difference with fewer than ten samples a cycle still reads as noise.
- Small: *For the other files too* does not plot the copies when *Link plots* is off, and the message can be read as if it did; the list of Compare scrolls under a click; *show the worst failure* opens another signal than the sentence names; `%10` beside `5.99%` in Hebrew; the file menu's
  tooltip *open a file first* on items that work; the note *the place is not known* can cover an object on a plain ground; car1 / car2 are offered as *sensors in copies*.
- `compare.metrics()` has tolerance branches the product no longer uses (`test_compare_tolerance.py` tests them); `templates.match_signal` is called by a test only; `/api/objects/drag` by scripts only.

## Open beside 1.65

Not in this version unless `RUN_1_65.md` says so. The words behind each: the old file (`bd6f0535`), *The managing session's list*.

- **Sweeps was never declared done** (A1, A5): its last two signers. Small and known (A6): a program that names its files by neither the run's id nor its number can overwrite its own file on a re-run; Undo is lost after going
  to another study and back; `drone_tuning_auto_report*.html` has no maker script; *What if* of two conditions; dead CSS of the old screens.
- **Fewer controls** (B5): a proposal with pictures, the owner's decision. **New people on the whole app** (B7, B7b), the four signers (B7c).
- **Editors** for `checks.json` / `site.json` / `model.json` (B3b). **A plot of the report follows the zoom of the data view** (B6); the fault-free `gnc_split/nominal_*` that got errors (B6).
- **The owner's five minutes on Windows** with a real graphics card and the installed package (also answers MAP-1).
- **FD-1 / FD-2 left:** rows a person chooses, each as a signal; a typed wind; a signal chosen by hand for a row; a recorded climb rate's sign. **KB-2 left:** a file of the keys for a whole lab.
- **RX** (`REPORTS_RESEARCH.md`): the proposals for reports wait for the owner's choice. **UP U5**, **SM-E18 part 2, E19** (a Report button in Results and Next runs; Run settings first): offered, not started.
- **IV, stated limits:** a shift that is a large share of the run is not found; a range that starts where two runs are still equal; two sensors whose difference wanders slowly read as parted.
- **Docs:** the Hebrew guides are shorter than the English; the pictures of the README.

- **After 1.65, to make a change reach a release fast** (he asked, 2026-12-27: "what else can speed development and upkeep"): cards for the next areas, one at a time (map objects, kinds of plots, parts of the report, readers), if ARCH-3's trial holds; the whole suite each night (in task C), so a release day only
  confirms; small releases, one change each; heavy tests go by the mutation check.

**What the managers learned** (keep): "built, with tests" is believed only with a picture and a fresh reader; a test that fails "under load" is run alone at once before it is called flaky; builders run only their own tests, the
manager the wide suites once after a merge; every worktree has its own `node_modules`; a generated file is never edited by hand; a builder that replaces a mechanism says so.

## Open specs

### 1.65 The next version (owner, 2026-12-27) - PLANNED; the order and who builds what: `RUN_1_65.md`
Add each impression here in his words, with what the code says about it. Causes marked *read* were read in the code, not yet reproduced.

**IMP-1 "What happens if it crashed now" stands in the air; it must be on the ground** (his words: "the object of 'what happens if it crashed now' is shown in the air, and must be on the ground"). *Reproduced
2026-12-27* (a level flight at 700 m from the Carmel to the valley): the ✕ is drawn at 700 m at every moment, the ground under it at 505 / 300 / 10 m. *Cause, read:* `shadowImpact` makes it with `alt: null, aim:
"impact"` and `Globe3D.tsx` gives every aim with no height the one the vehicle passed it at (`passHeights`, meant for waypoints). *A second error, measured with `svcore/ballistic.py`:* the fall ends at the
track's FIRST altitude, not at the terrain below: at 75 m/s and 700 m it lands after 502 m for the ground at the start (480 m) and after 890 m for the ground there (10 m). **Proposed:** (1) an impact stands on
the terrain, `passHeights` for waypoints / targets only; (2) the fall is worked out to the terrain where there is any, else to the first altitude as today, and the screen says which; (3) the same in the
report's 3D page (not checked yet). (2) moves the point of saved sessions: said in the CHANGELOG. He has not answered on (2).

**IMP-2 The crash point of a glider** (his words, 2026-12-27: "what about the crash point of a vehicle like a glider? It is not ballistic. It also has natural lift, even if there is a fault in the computer"). *Read:* the fall is
computed with no lift for every kind (`ballistic.py`; the dialog's note says so), and that note also says that at a cut recording's end the point "is where the flight came down" - not true for a winged vehicle. *Computed with it:* from 500 m at
25 m/s the point is 250 m ahead; a glide at L/D 12 in still air reaches 6 km, 4 minutes; 5 m/s of wind moves it 1.2 km. On a made-up steady glide `estimate_bc` takes the drag of the glide for a falling body's (446 kg/m2) and the point
comes nearer still (214 m). **Proposed:** for `aircraft` / `uav` (drones, missiles as today): the AREA it can reach in a glide (cut by the terrain, moved by a wind when given), in it the straight glide on the present course, and the no-lift ✕ named as
what it is (lift lost: a stall, a broken wing). Never one point as the answer: with the controls stuck it may circle or spiral, anywhere inside. The glide ratio: typed; offered from the recording where it glides with the motor off; else an assumption said
on the screen. The area assumes no thrust: a motor still running takes it further, said there. Limits: a turn at the start and the wind's change with height are not in it. Shares the terrain work of IMP-1. Ask him: a safety area, or the likeliest point.
*His next question: "from the flight's data only (position in time and angles), can it be estimated whether the motor works, what the drag is, what the lift is - and then roughly where it would have got to?"* **Yes, in part.** From a track:
lift / weight (the load factor, `flightdata.py` `nz` has it) and thrust MINUS drag, over the weight (the rate of the energy height over the airspeed); never the two apart, and newtons need the mass. With the motor off the thrust is 0 and that number
is the drag, 1 / (L/D): so one glide without a motor in the recording - or in another one of the same vehicle - gives the glide ratio. The wind comes from the yaw against the track's direction, when it turned (no sideslip assumed).
*Tried on a made-up aircraft only* (point mass, true L/D 12.5, 5 Hz, slow GPS error 0.5 m, yaw 1 deg, wind 5.8 m/s, 20 noises; no real recording yet): wind within 0.1 m/s; motor off: thrust minus drag -0.08 of the weight, as true; L/D 11.6 and the end of
a glide from 500 m within 0.4 - 0.7 km of 6.2; with 2 m and 3 deg: L/D 9.7, 1.2 - 2.1 km. *Where it fails:* motor never off, only throttled down: L/D 23; motor off in a 1.5 m/s updraft: L/D 40. A steady level flight says only that thrust = drag. **Proposed:**
stretches marked *motor off, probably* / *has thrust* / *cannot tell* (a part throttle and an updraft look alike), confirmed by the person; the L/D from a WHOLE confirmed glide (the fastest-sinking 10 s read it low); with none, the best sinking
stretch gives only "no more than" (in still air). The likely point and a band around it from the spread, inside the area. A recorded throttle / RPM / current decides over all this. 
*His decision (2026-12-27): "I simply want something general. In every part of the flight the app estimates, and in a real flight, landing included, one can see it advance. A general estimate for a recording that has only position in time and angles."* **So it is
automatic: nothing to confirm, nothing to type** (this replaces the confirmed stretches above). At every moment, from what was recorded UP TO it: the wind once it has turned; when it sinks steadily, its path goes on as it does now; when not, a glide with
a typical ratio for its kind and a wide band. Drawn: the point, its band, the area; one line says how it was worked out ("typical glide 10 (6 - 18)" / "as it sinks now: 12.4"). A recording that ends on the ground also gets the distance from
the point of each moment to the real landing - its own test. Never drawn as sure: a level flight cannot show the glide ratio, a turn to come is not known, an updraft and part throttle look like a better glide. *Tried on one simulated flight* (motor off at 285 s, landing at 519 s, not a
real recording): before, 10 (6 - 18) for a true 12.5; 25 s after, 11.7 - 13.0; the point stays 7 - 8 km from the landing until the last turn is over (370 s), then 0.3 km, under 0.15 km from 385 s on. A jump right after the motor stops (18 for one step): the
window still holds powered flight - to smooth. Drones and missiles: the fall, as today. To check on a real recording while building; it does not hold the plan.

*His next words (2026-12-27): "Is it not the same for all the objects - something general, simply estimated from the vehicle's motion so far?"* **Yes: one method for every object, by its motion and not by its kind** (replaces "Drones and missiles: the fall, as today" and the
`aircraft` / `uav` split above). What carries it is read from the track: the acceleration less gravity, across the path (`nz`) and along it. About 0 across: it falls, a ballistic path with the drag it shows; about 1: something carries it, and it goes on as it
sinks now. Drawn for every object: the point "goes on as now", and the ✕ "nothing carries it from now". When it does not sink, "as now" never reaches the ground: its own earlier sinking is used, else a typical glide with a wide band - but not for one that was
seen to stand in the air (hardly moving, carried): that is no wing, only the ✕. The one thing motion cannot say: whether wings or rotors carry it, when it always flew fast; there the object's kind, when set, only narrows the band. *Reasoned, not tried yet:* the
simulation was of a winged one only; try a missile, a drone that hovers and one that does not, first thing when building.

**MAP-1 The map does not move smoothly** (his words: "the movement in the map is not smooth enough"). *Measured 2026-12-27, no GPU here:* 36,000 samples, playing: the app's own work is about 3 ms a frame (map alone)
and 4 - 5 ms with a time plot beside it (95 %: up to 14), Cesium's script about 9 ms; a frame at 60 Hz has 16.7. The drawing itself is by software here (67 ms a frame), so it says nothing about his PC. *Computed:* the
place between two samples is on a straight line, so 5 Hz GPS with 0.3 m of noise is drawn at 13 - 27 m/s for a true 20, and its direction jumps by up to 22 deg (95 %) at a sample; at 50 Hz with no noise 0.3. The camera
*On the object* takes each of these jumps (read). `Globe3D` renders in React on every frame (`setReadout`). **Two candidates, not told apart yet:** the graphics card (then: lighter effects while moving) or the
recording's rate (then: a smooth curve between the samples for the picture and the camera only, passing through every sample, never across a hole; numbers stay as recorded). Ask him: when (playing / on the object / dragging and
zooming).

**MENU-1 A right-click menu stays open over the map** (his words: "right-click on the map, and maybe in general, does not close when you just click on the map, only with Esc"). *Reproduced:* with the menu open a click, a drag and the
wheel on the map all leave it open; Esc, or a click on the side panel or the top bar, closes it. Time, X-Y, FFT, histogram and spectrogram plots close it. The map's own *Tools* menu has the same fault (reproduced); the *Map* layers
list listens the same way (read). *Cause:* these close on `mousedown`; Cesium calls `preventDefault` on `pointerdown`, so the browser never sends `mousedown` from the map (the events were recorded: pointerdown, click, no mousedown).
**Proposed:** the menus listen to `pointerdown` (capture), one shared helper, and the wheel over the map closes too. e2e: click, drag, wheel on the map for the menu, Tools and Map.

**DRV-1 Work done on one file, for all the similar files** (his words: "many similar files; I did an operation on a signal of one of them; now I want to apply it to the rest - does it work? Then to show them as part of the files' link -
does it work? Should the created signal belong to and stand in the file's tree?"). *Checked with four files:* a NEW signal (derivative) made on A with the links off, then *Change or create > Make also for > Every file*: made for B, C, D; with
*Link plots* on they join the plot; with it on, adding A's made signal to an empty plot brings all four. *What does not work:* (a) turning the links on afterwards does nothing to what was done before, and nothing says so; (b) a CHANGE in place
(x2) has no *Make also for*: its menu has edit / remove the last step / original only (another way, read: *Copy the work*, which takes the whole file's work); (c) in the list all made signals are under *Derived*, with names cut before the part that
tells the files apart. **Proposed:** (1) after an operation, when other files have the signal, the message offers *For the other N files too*; (2) *Make also for* for a change in place; (3) a made signal is listed in the file its sources are of
(`homeRecording`, already used for colours and tags), marked ƒ, without the file's name; one made from several files stays under *Derived*. Display only: ids stay `derived/...`, sessions and formulas do not change. To decide when building: what closing
the file does to them, a joined recording, *select all* of a file.
*He adds (2026-12-27): "we said it will be in the tree of that file. It should also be clear in the picture or in the name which file it came from".* (He wrote "a new file made from signals"; taken as a new signal.) *Seen with four files:* the line's colour is its file's and the
label ends with "· B", but its name still says the first file: the chips of B, C and D all read "derivative(Speed (like_a.c… · B", the stored name "derivative(Speed (like_a.csv)) (like_b.csv)"; a file's own signal has a coloured badge [A], a made one has only the letter.
**Proposed:** (4) one look everywhere: the file's badge in its colour, ƒ, the short name - [B] ƒ derivative(Speed); no file name inside it; the tooltip says the file, the source signals and the operation; made from several files: "Speed A − Speed B", a badge for each. One file open: no badge, as
today. Label only: stored names and ids stay. The same in the messages, a saved picture and the report (how these show it today: not checked).
*He asks (2026-12-27): "will it still be possible to delete etc.? Is there a way to take a made signal, for example angles made from a quaternion, and add another operation on them, or make a new signal from them?"* *Checked in the app, three files, quaternion -> Euler angles:* all of it works today:
a new signal from roll (derivative), a change in place on roll (x2, with edit / remove the last step / original), *Make also for* of the derivative brings roll with its x2 to B and C; deleting roll asks first, naming what goes with it, and one Undo brings all back, the x2 too. **Must stay
so when made signals move into the file's tree: the same row menu, Del, rename, drag, selection** (e2e). Gap found: a delete is of one file only, the copies in B and C stay and nothing says so - also with *Link operations* on (read: `deleteMadeSignals` asks no peers). **Proposed:** (5) the delete question offers *In the other N files too*, unticked.
*Edit how it is made* is greyed for angles from a quaternion (read: `EDITABLE`); left as it is.
*He explains (2026-12-27): "I do not want to change the conversion; I want to take what was made and do an operation on it: something minus something, the magnitude of several, multiply by something, degrees to radians..."* *Checked in the app on the made roll, pitch, yaw:* two selected: roll − pitch
made in one click (also +, ×, ÷, |A − B|); three selected: *More with these > Magnitude of the 3* made; one: *Change this signal…* offers scale, offset, a formula in x and *deg → rad* (the dialog seen, not applied there); as a new signal: *Other operations…*. Nothing is missing, but it is not found: he had to
ask. **Proposed:** (6) small: for one angle, *deg → rad* (or back) and *× a number…* in the menu itself beside *Derivative*, as new signals; the magnitude out of *More with these*.

**CMP-1 Comparing two recordings: tolerance, zeros, missing data, a shift in time.** Explained to him, with the proposal, in https://claude.ai/artifact/Y9kvHG5ZrQAuhttXBxnBtB (Hebrew); he has
not said yes. Keep the automatic answer (`against_noise`: 4 x the noise of A - B, 3 samples in a row, never below 1.5 x the written digits); movstd + 3 sigma of the signal was tried and is worse (it reads motion
as noise, and 0 where the signal is still). Proposed: (1) missing data is said ("20 % missing") and never passes - today 4 s missing of 20 passes with 100 %, and "the same"; (2) a difference below the written
digits never fails; an all-zero reference shows the difference, no percent (`metrics`: `span ... or 1.0` makes the match depend on the unit); (3) for a signal that crosses zero the percent is of its peak, said on
the screen - not for one that starts at 0 (a height); (4) a button proposes a tolerance from the noise, he accepts; (5) "the tolerance is smaller than the noise", "a single spike" said. In time: with two
signals the shift is not said (with four it is); a time tolerance fails the first samples (the reference has none before them); the shift's +- is too small (0.498 +- 0.0006 for 0.5). (1) - (3) and the time tolerance
change some pass / fail answers, also of `cli compare`: said in the CHANGELOG.
*Second proposal (2026-12-27; he asked "do you have a better, professional idea about tolerances? and when files are compared and one is pressed, should it show the difference at once?"). **He said yes, 2026-12-27**, with the two corrections after it.* **Tolerances:** (a) three answers - pass, fail,
cannot tell (data missing); (b) a floor under every tolerance: 4 x the noise, 1.5 x the written digits; (c) a percent OF THE RANGE of the signal, not of its peak (replaces (3): 5 % of the peak of a 100,000 Pa pressure that moves by 200 passes anything) and not of
the momentary value - a new optional field, a saved tolerances file keeps today's meaning; (d) learned from good runs: with several open, a tolerance for each signal from how far they are from each other (`against_noise.repeats` is the start), he accepts; (e) a delay is said by
itself, not as a difference in value. **A press on a signal in Compare:** the two lines, and under them on the same time axis the difference, with the allowed band shaded and what leaves it in red. Today: the two lines in the plot,
the difference only as a small chart in the panel (`ComparePanel.tsx`, `DiffChart`) and behind *Plot differences*.
*His two corrections (2026-12-27): "does the difference not depend on the time itself? at first the mean and the standard deviation are one value, later they change much, so an error counts as something bigger" and "what about two simulation recordings with no noise? There
an error beyond the numeric range is a problem too".* *Checked with today's code on made-up signals:* the automatic answer does both already (noise 50 x larger from the middle: +1 found in the quiet part, noise in the loud one, +10 found there; a noise-free pair: 1e-5 of 6 written
decimals found at its moment, half a last digit not). A person's tolerance does neither: 5 % of the whole range is 28.6 where the quiet part's is 0.2; and 5 % passes the 1e-5 pair with "100 %" and no word. **So:** (c') the percent is of the range of the REFERENCE in the
stretch around the moment (never of the other run: a large error must not widen its own band), a band that narrows and widens along the time, never below the floor of (b); a moving standard deviation alone was tried and is worse (0 where the signal is still): the floor and a stretch
long enough answer that, to be shown on the same cases; (f) two answers side by side, always: *the same or not* (noise / written digits, from when, by how much) and *within the tolerance or not*: a tolerance never hides a difference; for a noise-free pair with no tolerance the numeric precision judges.

**WCH-1 *What changed* and *Where they parted*: what they get wrong** (he asked, 2026-12-27: "are there things to improve in what changed? or what came before what?"). *Planted events, today's code* (`sketches/v165/planted_events.py`; `cli changed wc.csv --from 29.5 --to 33`,
`cli parted A.csv B.csv`, `A0` / `B0` with no noise). **What changed** looks at the level only: a slow regular swing (period 18 s, longer than the 3.5 s baseline) that never changed is ranked FIRST, 8 x noise; said "the same": a signal that froze at 30.3, a climb that got faster at 30.2, a small shake
from 30.0; a 1 Hz signal judged on 4 samples: "30 s, down, 359 x" for a step up at 30.1. **Where they parted** finds them right, but one signal known only to 12 .. 28 s makes ALL a tie "their order cannot be told", though 19.99 .. 20.01 is before 20.05 .. 21.23; the same noise-free (20.00 and 20.41 exact, tied through one at 19.93 .. 20.47). Cause: `ties` measures from the
group's first by the widest uncertainty. An all-zero reference gives "3e16 % of A's range", "1e15 times its noise". **Proposed:** (1) What changed compares behaviour: level, slope, scatter, frozen, and a regular motion that goes on is no change; too few samples: "cannot tell"; (2) the order pair by pair: B after A when their
ranges do not overlap; drawn as a time axis with a bar of uncertainty for each signal; (3) no percent and no "times" against zero. The planted cases become its tests. Changes answers seen by people and by `cli changed` / `parted`: **he said yes, 2026-12-27**.

**HIP-1 The parallel plot as a page, as HiPlot** (he asked, 2026-12-27: "can the parallel plot of Sweeps be exported as html in HiPlot's style? is there something worth taking from HiPlot?"). *It is there:* *Export the plot (HTML)* and *HTML with parallel plot*, one offline file. *Opened (drone_tuning.csv, 810 runs):*
filters by a drag, Shift for another range, colour by a click on a name, zoom. *Missing in the page, there in the app or in HiPlot:* a table of the kept runs under it, the values of the line under the pointer, Keep / Exclude / Restore, moving and reversing an axis, log scale, a CSV of what was kept, a link that keeps the state. The zoom button is to be checked: it read
"#resetZoom" when its word was not given. *Not to take from HiPlot:* its random subset of a big table (against *no point left out*). **The page gets these; he said yes, 2026-12-27.** The button's word was missing in `exportPlot.ts` (fixed at once).

**TST-1 A version people can have the same day; a small change must not cost hours** (his words: "frustrating that every small change drags so many tests"; "many checks in one place"; "are some tests not needed any more"; "can the build be
shorter too"). Measured on 1.64: 1,526 backend tests cover 95 % of the lines in 3.6 CPU-minutes, all 3,468 take 89; the slowest 100 are 62 %. e2e: 20 files of 219 are 46 % of 125 minutes; one start for 12 files saved only
16 % (the time is inside the tests: opening files, waiting). The build ran 90 minutes, nearly all of it the backend tests, one after another, before packing. Proposed: tests beside the packing, in parts on several machines
(`os-check.yml` does it: Windows in 16-37 minutes); a preview build to share after the core tests; layers (touched / core / all at night / systems); e2e stations that open the data once; a mutation check before any test is deleted.

**XY-1 Objects that move on a flat x / y** (his words, 2026-12-27: "I saw someone put a 2D x-y plot, x and y are the position, and drew objects that move ... is it relevant for us, or is 2D contained in 3D? His advantage: a recording of a simulation with only x y, the place does not matter, and several objects are put on it.
I lean to no: simply treat every x y as NED, perhaps define a common origin in LLA, and put them on a 3D map, which contains the 2D".) *He is right; no new kind of plot.* The map already has a plain ground in metres (`plot.ground = "grid"`, `mapGrid.ts`), seen from above. *Tried:* three objects put on it, with no height: they move, have trails and
names, "a square is 10 m". *But a person cannot get there:* `car1.x, car1.y` (also `_x_m`, `.north / .east`, `.pos_n / .pos_e`, no third axis) are not found as objects (the app offers "Sensors in copies"), and the window by hand asks for all three (read: `posOk`); `car1.ned.x / y / z` is found, but greyed: "needs an origin". The app itself opens the plain
ground only for some recordings (`found.ts`, `nowhere`). **Proposed:** (1) pairs of x / y of one object are OFFERED as objects, never added by themselves (an x and a y may be no position); no height: on the ground; (2) no origin needed: the plain ground; one origin (lat, lon, height, and which way is north) for all of them can be typed later and moves them to
the real map; (3) names with no frame: x to the right, y up, as on paper and in simulations - as NED x would go up and y right, and the picture is mirrored; NED only where the names say it, one press to change; (4) opened from above, close on the tracks (tried: they fill a tenth of the view, the lines of the grid thick and blurred). The X-Y plot stays for
quantities that are no position.

**ARCH-2 Lean code, quick tests, a quick build** (his words, 2026-12-27: "a great many double tests, and many that each open the app or files again; think all the tests over and propose efficient, quick ones ... how can the build be quick ... can the code be much leaner, focused, built of independent parts"; then: "would you write things differently? another
language? combine methods? what would make it efficient for you, and for use and maintenance?"). *Measured today, with TST-1's numbers:*
- **Build of 1.64.0:** 81 - 90 minutes a system, 70 - 74 of them the backend tests in ONE process on a machine of several cores, before the packing; everything else 11 - 16. `pytest-xdist` is in `requirements-dev.txt` and is not used there.
- **Tests, a random sixth of the files (908 passed, 654 s):** opening the app is NOT the cost: it is in the same process, 1.3 s once and 0.03 s a request; all requests together 3 %. 22 % is waiting (sleep, threads, other programs), nearly all in the tests that run a study; the rest is real work. Tests with the same body: 6 of 3,603 (the names and
  numbers aside), so few are copies; many do cover the same code (TST-1: 1,526 cover 95 % of the lines in 3.6 CPU-minutes). The slowest are a handful: `test_run_walk` (80 - 119 s each), `test_demo` (110 - 132), `test_study_cases` (35 - 54 each), `test_results_kept` (one, 240 s on Windows). For e2e he is right: files are opened again in every test (TST-1).
- **Code:** 143,000 lines of Python, 108,000 of the UI, 123,000 of tests. Hardly any dead code: 29 functions named nowhere else, 237 lines. Heavy: 85 functions over 100 lines, 42 files over 1,000, 1,667 imports hidden in functions, `launcher.py` 4,215. 409 routes and not one with a typed answer: 147 types are written by hand in `api.ts`; some rules are written twice, in
  Python and in TypeScript (`thin.ts`, `sweeps/groups.ts`, `colRef.ts`). This file is 450 KB, and every session begins with it.
**Proposed:** *Build:* (1) packing and tests side by side: a package to try after about 15 - 20 minutes, marked *preview*; a release is published only when all tests passed; (2) the tests in 4 parts, each on all cores; (tried here on 657 tests: 342 s one after another, 142 s on 4 cores, all passed) (3) the update tests in a job after the package. *Tests:* (4) three layers: core (every change), the rest of the area touched (`arch.py tests`), all (at
night and before a release); (5) the clock and the program given to the study engine from outside, so its tests do not wait; one real run of each kind stays; (6) the engine x mode tables: each pair once in the core, the whole table at night; (7) e2e stations that open the data once; (8) a test goes only when a mutation check shows that others catch what it catches. *Code:*
(9) typed answers of the routes and `api.ts` made from them, an area at a time; (10) each rule once, in Python; (11) `launcher.py` cut into parts: what to run, running it, what came back; (12) five areas with one door each (files and signals, analysis, map, report, sweeps), held by `arch.py`; (13) this file cut to what is open. **Not proposed:** a rewrite or another language: the
heavy numbers are in numpy already, and the app's own work is 3 - 5 ms a frame. Leaner in lines means fewer features and controls (B5): his decision.
*Decided by him (2026-12-27): "yes, it suits me to share an early version after the core tests; then, when they pass, mark it as the official version."* So: one build; the package is shared as a *preview* after the core tests; when ALL tests pass the SAME files are marked as the release (never built again: what was tried is what is
released). The word *preview* stands on the release page, not inside the files. Until then `latest.json` is not published, so no installed app is offered it. A failed test: it stays a preview, the fix is a new build with a new number.
*He asks whether one ordered test should hold several things, and what the tests would be if planned anew.* **Proposed shape:** (a) rules and calculations: small tests with no app and no files, thousands in seconds; (b) stories: about 30 - 40, one for each thing a person does, the data opened once, many checks along the way, each reported by itself (pytest `subtests`), so one
failure does not hide the next; a story starts from its own known state and never leans on another story; (c) invariants on made-up inputs (no point lost, old sessions open, nothing asked of the internet, Undo brings all back); (d) the truth: a few recordings with known answers; (e) the package itself: opens, opens a file, updates. Not one test for all: small ones where the
start is cheap, a story where it is dear. The way there: a story is written, a mutation check shows it catches what the old tests of its area catch, then those go.

**ARCH-3 A revolution in the code?** (his words, 2026-12-27: "is it worth making a revolution in the code? think as if there were no code at all and you had to write from nothing: what would you change so that long-term maintenance, more features and flexibility are the easiest".) **Advice: no rewrite; one change of principle, brought in an area at a time.** A thing is described in
ONE place (a card) and the screens, the menus, the CLI, the agents, the report and both languages read it: an operation, a kind of plot, a reader, an object's behaviour on the map, a report part, a check. *Measured:* the operation "derivative" is named in 13 files outside the tests (8 backend, 5 UI), an "impact" on the map in 11; of the last 36 commits that touch code, 15 touch the texts and 14 `Globe3D.tsx`.
`QUANTITIES` (flight numbers), `KEY_COMMANDS` and the CLI -> MCP tools work this way already. The other principles: a small core (signals, time, workspace, Undo) that knows no feature; features lean on the core and never on each other; the server decides, the screen draws; typed answers; a saved file has a version and a step from each old one.
**A trial before any decision:** operations on signals (DRV-1 touches them anyway): one card = its name in both languages, what it takes, its options, its units, how it is computed, where it is offered. The measure: a new operation is added in ONE file and its test, and appears in the menu, *Create*, Ctrl+K, the CLI and *Make also for* by itself; no old session changes. It works: the next areas, map objects
first (IMP-2 and XY-1 touch them). It does not: only this area was touched.

**SWP-1 Sweeps: reaching what is there, and a search that can start from nothing** (owner, 2026-12-28, after running his own exe). He agreed to: all of it into 1.65 in the order below, the preview after it.
His words, shortened: no choice of folder for a template or a study; the results folder not found; runs per round not controllable (8192, then 2048, then "suddenly 20, with no way back"); the exe must start in its own folder;
not clear how a round of 20 moves towards the best; *until converged* is behind a menu, and its button had to be found; **"it seems the optimization was only on the result we chose, with no try to choose parameters through the constraints -
the most important, else it has no chance to converge"**. Second message: buttons were taken away for lack of room, but some things must be found easily.

*Seen in the code 2026-12-28 (3c2be1e7):*

1. **The search is blind to the limits.** `next_sets.next_runs` gets hold / does not hold only. With no combination that holds, `order` is empty, *best* and *edge* find nothing and the round is `exhausted`. Tried: x, y in 0..100, goal the smallest x + y, one limit
   (inside a circle): 9 runs or 25, none holding -> nothing proposed; 2 of 25 holding -> 110 (the true best about 109.5) after about 90 runs. `genetic._fitness` does use how far the first failed limit is (`failed.by`), not scaled and only the first; the
   outside optimizer (`loop._state`) is told only `holds`. His own study was not seen: ask for it.
   *To build:* for every combination, how far each limit is broken, each scaled by its own spread, worst scenario, summed; none holds -> go where that is smallest (refine, step past the end, some spread); some hold -> as today, with the edge.
   A run with no result is not "far", it is unknown. Each round says, a limit at a time, how far the nearest is. Tests: the three cases above, a limit far from the start, two limits against each other, no solution at all (said so, never "converged").
2. **Text values break *near the best*.** A parameter with words (`fast, slow`) works in the pool and in genetic; `next_runs` raises ValueError (could not convert string to float). The screen turns such a column into a design option by itself (`wordsOnly`),
   which is why he says a string cannot be a parameter. *To build:* a word is a value like any other: near the best keeps the words of the best and tries the others; the user says whether it is a parameter or compared.
3. **Runs per round.** Round 1 takes a grid (no number to set unless *The first* / *Spread* is chosen); later rounds *near* use `next.batch` (20), and the Run screen has no field for it: only `StudyPanel.tsx` (several systems together) has.
   *To build:* one line above the Run button, always in sight: **each round [20] combinations - chosen [near the best] - run [one round / until converged] - stop when [...]**; the one button does what the line says. A sentence says how the round was chosen; each run has its reason.
4. **Folders.** *Starts in* is in Advanced (default: the round's own folder): beside the command, offering the exe's folder. The results folder: a line in sight with a folder picker. *Save as...* for a study (today a place is asked only at the first save) and a template
   (always `study_templates` in the app's folder); the place is shown.
5. **Columns.** (a) A header line can be pasted and copied in sight (*Paste a header line* is in *More*). A header with tabs pasted in the empty row is read as one column and its values (`pasteColumns.parsePaste`): read it as names. (b) Several names added at once also after a header was
   pasted. (c) At least / at most / optimize in sight in each row, not behind *+ limit or goal*. (d) Values already take ranges with steps (`1:1:9, 20:5:50`): say so where they are typed; limits on a result are only at least / at most there. (e) Names of the kinds -
   proposed to him, not answered: Parameter to tune / Scenario (must hold in all) / Design option / Assumption / Result / Not used.
6. **While a round runs.** Results are worked out again at most every 15 s, less often in a big round (`loop._snapshot`), at the end only when the user's own merge program is used. He says the app is loaded and nearly nothing can be reached. By default all cores but one run (`cores_default`), with no lower priority.
   Not measured: do that first (his kind of round, the page's answers timed), then lower priority for the runs, a core more left free, and what is blocked with no reason opened.

*Order:* 1, 2, 3, 6, 4, 5. *Done when:* a new user with an exe sets the folder, the round's size and *until converged* without a menu; the three cases of 1 pass; e2e in Hebrew too; a fresh reader's pass.

**SWP-1, what is in sight** (owner, 2026-12-28, with a picture of an empty *Columns and goal*): "the screen is almost empty, so why are all the options hidden in *More*?" It overrides rule T2 for Columns and Run: what fits is in sight, a menu holds only what is rare. Brief: `briefs/SWP1_in_sight.md`, branch agent/swp1-sight.

**SWP-3 His impressions of main** (owner, 2026-12-28, ten points; decided by the manager, he looks after). 1 *Delete all the columns*, and an × beside each. 2 A column's kind is chosen by a circle under the kind's name, all kinds in sight (as it once was), not from a list. 3 The command: the line one edits is first and always editable, under it how run 1 looks;
ready arguments (`-o results folder`, name-value pairs, a parameters file, the run's number) put in by a press. 4 The results folder the same: always editable, under it what it means. 5 The four steps in a rail at the side, like the one of Recordings, that can be folded, instead of a row on top. 6 No *More* in Columns (agent/swp1-sight). 7 *Save ▾* did not say what it saves: saving
the study goes beside the study's name with its state (*saved 12:40* / *not saved*); a template and exports to the File menu and Results. 8 Merging ready tables is there (*Data*, tick two tables) but not found: in sight when tables are open. 9 The rule: what fits is in sight. 10 The manager of the rounds in a process of its own: `briefs/SWP1_process.md`, agent/swp1-process.
*Added by him the same day, to 10:* the app is closed and the stop never comes - how is it stopped? A list of what runs in the background is kept by the app (`running/<id>.json`); opened again it shows it, in the status bar of every area, with *Stop now* / *Stop after this round*, and says what ended meanwhile; `study-running` on the command line. *Until it converges* always has an end: 30 rounds when nothing else is set. A paused round with nobody there ends after an hour.
*Owners of files:* A (1, 2) PlanColumns, ColumnCells; C (3, 4) RunSettings, Folders, Command*; B (5, 7, 8) FlowNav, SaveMenu, SweepsWorkName, SweepsArea, frame.css; P (10) the backend. A, B, C after agent/swp1-sight is merged.

**SWP-4 What the owner saw on his own screen** (2026-12-28; `briefs/SWP4.md`). INTO 1.65: a whole command as an example (`-o -per -perdata`), what the arguments and the results folder really become, the parts of Columns laid out as cards with no *All tools…*, save / load the columns beside the table, Hebrew names in a command read in order.

**FIN-1 What was put off, and ideas of similar tools** (owner, 2026-12-29; `briefs/FIN1.md`). INTO 1.65: known rough edges; comparing studies, the trial's run counted, what a limit costs, several goals, how sure the best is; told when it ends, start later or after another, a hopeless run stopped early, what ran; the runs on another computer (RMT-1). Then the end and the release.

**SAVE-1 Nothing lost, nothing carried along in silence** (brainstorm, 2026-12-28; `briefs/SAVE1.md`). INTO 1.65: a template without the old results and choices, Save as that asks about the rounds, relative paths, a missing file said and located, a typo in a study file named, all studies searchable, a study packed to send.

**SWP-5 One clear place to run from** (owner, 2026-12-28; `briefs/SWP5.md`). INTO 1.65: a bar at the bottom of the Run step with a large ▶ / ⏸ / ⏹ in its middle, what a press does in words beside it, progress while it runs.

**HPC-1 A window of what runs, as on a farm** (owner, 2026-12-28: "like an HPC, with priorities and cores divided - perhaps a runs window for the app's own runs"). INTO 1.65, the second part of agent/swp1-process. A window *Runs* (status bar, Ctrl+K, in every area): a row a study - state (running, waiting, paused, ended and why), round, done of all, time left, **cores**, **priority** (first / normal / when free), Pause / Go on,
Stop, Show, Results; above it *This computer: 7 of 8 cores for runs*, changeable. No service behind it: each manager reads the one list and the one settings file before it starts a run and takes what is its own. *first* takes what it needs, *normal* ones share the rest, *when free* takes what nobody uses. What a study has set itself (runs at a time) is its most. *He added:* the number of **runs at once** is changed for each job while it runs (one value with the study's own), beside **cores per run** for a program that uses several itself.

**RMT-1 The runs on another computer** (owner, 2026-12-28: "send all the runs to another computer by its IP"). PROPOSED for the version after 1.65, on top of SWP3-10. *Way:* the study in a folder both computers see; *Run on: this computer / another (name or IP)*; the app starts the manager there by SSH (`signalviewer-cli study-loop`), once, and from then on reads and stops through the study's folder - the lock keeps the host
already (`study_lock.py`), and a study that runs elsewhere is shown and asked to stop. No port of ours is opened (127.0.0.1 only stays). *To build:* the field, a *Check the connection* (reached, the program is there, the folder is the same one), paths that differ between the two, a lock whose computer died (`_dead` never says so of another host). Not tried on two computers.

**KEY-1 The keyboard in Sweeps** (owner, 2026-12-28: "as much as possible with the keyboard alone"). *There already* (`sweeps/keys.ts`): Alt+1..4 the steps, Ctrl+Enter the main button, PgUp / PgDn the tabs, Space the chart - and nobody finds them: no button says its key (I told him they were missing). *Missing:* in Ctrl+K what one does most -
run the round, until it converges, try one, stop, is it steady, check elsewhere, Advanced. **For 1.65, after agent/swp1-sight:** those in Ctrl+K; the key in the tooltip of the main button and of each step; Tab in the order it is read. *Proposed, waiting for his word:* one key that puts a letter on every button in sight, typed to press it.

**SWP-2 Before it says "converged", and after it** (owner, 2026-12-28: "how not to get stuck on a local solution", "a round for robustness too"; he agreed to both, **into 1.65**, after the rest of SWP-1, in this order).
1. *A check round.* When the best has stayed (`loop.converged` / the stop rule), one more round runs before *converged* is said: a part of it in places nobody tried, a part from the other good places found, each by itself (`steer.py`). Better found: the search goes on from there. Not found: *converged; 20 more combinations checked elsewhere, none better* - how
   many and where, never "this is the best". A button *Check elsewhere* for such a round at any time. Measure on `steer_cases.py`: how often the rule stops too early without it and with it (seen: 9 % from the best on *failed runs*, seed 7), and what it costs. It does not help enough: tell him.
2. *Is it steady?* After *converged* a line offers it, never by itself: *Check how steady it is: 16 runs*. Each parameter a little to both sides and some together, in every scenario; 5 % unless said for a parameter; a word does not move. Built on what is there (`next_sets.propose` kind `robust`, `grid.tolerance_band`), no second mechanism. The answer in words: *holds in 13 of 16; most sensitive: angle, 2 %
   breaks miss < 20*. Not steady: the best combination that is, and what it costs in the goal; the user chooses.
*Decided with him the same day:* genetic is not an everyday choice - it moves to Advanced; the one offered is *by the limits and the goal (recommended)*.

**AGT-1 How the agents work** (owner, 2026-12-28; his proposal: Opus manages, Sonnet builds - Backend, Frontend, Debugging, QA -, Haiku looks, Fable on demand; 2-3 builders at once, independent review, tools for the routine; agent definitions, CLAUDE.md, docs, hooks; no source code changed). *My answer, waiting for his word:* yes, smaller.
Builders by task, not by layer (nearly every task here crosses both sides): `builder` (Sonnet, own worktree), `reviewer` (Sonnet, fresh, does not edit), `explorer` (Haiku, read only), `architect` (Fable, on demand). Debugging stays with the builder, then the manager. Hooks only for what must never
happen (force push, tags, the version, a commit of a build). A short section in CLAUDE.md, the rest in one skill. What stays the owner's: the version, tags, the preview.

**OPEN-1 What else is open** (he asked, 2026-12-27: "before a plan - do you see other open things in the app?"). *Reproduced today on 1.64:* (1) CMP-1 again: 4 s missing of 20, tolerance 5 % or 0.1: `compare` says PASS, 0 % outside, exit 0, no word of what is missing, in the JSON neither - a wrong answer
shown as right, so it comes first; a difference of 1e-5 beside an all-zero reference is FAIL, 100 % outside. (2) One operation on linked files puts three messages over the plot at once (made / also made / coloured by recording): one message would do. (3) In the crash picture the distance's label lies on the ✕.
(4) `npm audit`: one high notice, `dompurify` 3.4.16 inside Cesium; whether the app is touched was not checked; an update of the lock file. *From the lists, not checked again:* Sweeps was never declared done (A1, A5: the last signers); fewer controls (B5: a proposal with pictures, his decision); new people on the whole app (B7); editors for `checks.json` / `site.json` / `model.json`
(B3b); a plot of the report that follows the zoom of the data view (B6); the Hebrew guides shorter than the English; the pictures of the README; his five minutes on Windows with a real graphics card (also answers MAP-1). This file itself: status rows of finished rounds (WOW, INS-L, REL ...) still read as open - a clean-up.

**Left from 1.64:** a signal chosen by hand for a flight number's row; a recorded climb rate's sign; labels that keep off each other in the report's 3D page; pictures 14 25 26 30 32 57 not taken again.

## Later - left open by SM (2026-12-21)

Left by the SM round (Sweeps: own-format launcher, Monte Carlo, round-end merge, tolerant loading, contour); the ones a
user can meet are in `docs/limitations.md` (Sweeps, Monte Carlo and a round's results).

1. **Adaptive Monte Carlo only per run** - with `mode: "inside"` *More samples for the leaders* is an error that says so
   (`svcore/montecarlo.py`, `loop.py`): an inside round of more samples would need a run per leading set with a seed offset.
2. **The count rule of a merge program's queued round** (as many whole result files as runs) can end the round early when
   the program writes extra files matching the pattern - today the advice is `status.done_glob` or files named by
   `{{run_index}}` (`launcher.py`, B1).
3. **Status no longer rewrites the round's table on every poll** while a round runs (only at its end or on *Merge now*) -
   a table open in Sweeps during a long round follows it only through *Merge now*; decide whether a cheap periodic
   snapshot is wanted.
4. **Reset ▸ Start over from round 1 restarts `run_index` at 1** - the numbers then repeat across the study's history
   (the rounds moved aside keep theirs); decide whether a restart should continue the count.
5. **The skipped-lines notice is lost when a CSV over 20 MB is reopened from its Parquet cache** (B4; the cache keeps the
   table, not the notice).
6. **A statistic set in the study's Goal while its table is open** reaches the table only when it is opened again.
7. **`read_small_csvs` does not detect `;`-separated result files** (as before the round) - Sweeps' own open path does.
8. **Stop now may leave a half-written results file** of a run it ended (the pool's workers are terminated) - the round
    is partial and the loop sends the run again; whether a half file left meanwhile is read is not checked.
9. **Intervals for the 10 leading sets only** (`montecarlo.CI_TOP`, each costs 2 000 resamples).
10. **No screen edits `monte_carlo.chance`** - the study file or `study-set --set monte_carlo.chance=…` only (Results
    follows it).
11. **With `next.scenarios: sample` a leader's extra seeds get freshly drawn scenarios** - the paired comparison then
    pairs samples of different scenarios; decide whether more samples should keep the leader's scenarios.
12. **The Monte Carlo warnings in Columns are recognised by their English text** (`mcWarnings` in `sweeps/setup.ts` matches
    the start of the server's sentence to show them in Hebrew; a reworded server text falls back to English) - a code field
    from `montecarlo.warnings` would remove the coupling.
13. **Pictures not refreshed for 1.61.0**: the Sweeps contour chart, Columns' Monte Carlo section, Results' verdict, the
   new case in 70_sweeps_case - skill `sv-media` (the manager decides).

## Later - found in the review (session D, 2026-12-13)

Found while reviewing the rest of the app, the docs and the files, and not done (each: where, why). Done in the same
review: see the Log line of 2026-12-13 "Session D".

1. **i18n keys nothing uses** - about 100 `en` keys (and their `he` twins) with no reader anywhere in the repository, e.g.
   `railLog railLogNone` (app), `flightLog playCursor playDraw` (common), `fsActions fsRename` (files), `msgDlg* msgFound
   msgLoad msgNmea msgPropose msgStruct rdRedo rdUndo` (live), `geo_* globeFailed mapFollowOff mapNorthUp` (mapsAnd3d),
   `tpl*` x 21 (templates). Remove after checking each against the dynamic keys (`setAuto_${k}`, `cap_`, `h_${code}_…`,
   `${x}Hint`, `objCls_`, `sr${…}`); `study.ts` ones (`cp* gl* su*`) are A's. Why not now: "likely", not "certain" - one
   wrong removal is an English fallback on screen.
2. **README in Hebrew**: still no counterpart of *Where it fits*, the formats table and *Documentation* (CI and the
   trusted numbers were added). `docs/reports.he.md` has 3 sections against 8 in English (no `[[ ]]` / `{{ }}`,
   outside tables, "when something cannot be filled"); `docs/launcher.he.md` lacks *A sweep wrapper on this PC*. Why
   not now: real translation work, better as one docs task.
3. **One-off measurement scripts** in `tools/` referenced only by history notes: `audit_screens.py`, `count_controls.py`,
   `measure_sweeps_plot.py`, `browser_benchmark.py` (a comment in `perf.ts`), `measure_summary_memory.py` (a comment in
   `svcore/summary.py`). Keep or delete - the owner's choice (they re-measure; nothing runs them).
4. **`tools/make_models.py`, `make_places_fixtures.py`** still run (and write) on `--help` - no `import sys`; the other
   21 generator wrappers stop and print what they write (session D).
5. **Exports used only in their own file** (~185 in `frontend/src`) and two used only by tests (`chartUtil.dragAxes`,
   `naming.NAMING_HEADER`): drop the `export` keyword when the file is next touched - cosmetic.
6. **Vite build warning**: `src/messages.ts` is imported dynamically by `files.ts` but statically by five components, so
   the dynamic import does nothing - make `files.ts` import it statically (or the others lazily).
7. **Shortcut spelling**: the command palette shows `Ctrl ⇧ O`, the File menu `Ctrl+Shift+O` for the same command - one
   way (`components/CommandPalette.tsx`, `TopBar.tsx` file menu).
8. **Report panel language**: with the app in Hebrew and a report written in English the ready-made reports and parts
   list is English (it follows `ws.report.lang`, `ReportParts.tsx:16` - by design); a one-line hint "the parts are in the
   report's language" would stop it looking untranslated.
9. **Trail row "The rest faint"**: its ellipsis cannot show (the text is a bare node in an inline-flex label,
   `TrailRow.tsx`) - wrap the words in a span with `text-overflow`. The slider now gives way first, so it is rare.
10. **Sent to session A (its files)**: `backend/tests/test_launcher_run.py::test_the_wrapper_runs_an_envelope_json` writes
    `beside.txt` into the caller's folder (backend/ - committed by mistake in a276e06, removed by D): `monkeypatch.chdir(tmp_path)`;
    `backend/app/routes/sweeps_common.py` `_fixture` / `FIXTURES` have no caller.

## Log

- 2026-12-30, ONE-1 and 1.65.1 from the owner's phone: a pasted line shows the command and run 1 only, values and roles are given in Columns alone (`StartInputs.tsx` gone), Run has one example and one *Insert* menu, `-mc` is no
  input, a fixed `-seed` is replaced and not doubled. `quick_check --all`; e2e: test_sweeps_start_line, command_line, run_settings, examples, new_user, columns_header, and the other Sweeps files. The whole suite: GitHub's `nightly` before the tag.
- 2026-12-29 (03:10 - 07:30 UTC), FIN-1 by a new managing session: seven builders, one architect (RMT-1's design, `briefs/RMT1.md`), three strong reviewers, a new user. **The reviews paid again:** 15 findings in told / later / what ran, 14 in the runs on another computer (two of them: a woken
  computer went on writing after *Take it back*; a *Stop now* during the start was lost), 13 in the numbers and the counted try (two: *What moves g* told of the score; a false "B is better" for weighted goals on scales of their own). **Found by GitHub, not here:** `study_build.py` could not be read by Python before 3.12
  (128 tests red, the local Python is 3.13); numpy 2.6.0 (2026-12-28) makes the pinned mypy run for ever - `checks.yml` holds numpy < 2.6 for the types only. **The worst of the night, two:** *Run* pressed right after a round ended could run nothing (three windows in which the lock on its way to the next manager was let go: `study_lock.handed`, `acquire(hand=True)`, `running`; found because a failed Sweeps test
  now prints where the study stood); Results stood for minutes after a limit was changed (OpenBLAS with a thread a core for small matrices: 46 s against 0.7, `one_thread.py`; the tests set one thread themselves, so none could see it). `test_windows_on_arm` was no accident of load: it hid half of pyarrow. No schedule for the full run any more (owner). Five browser tests held the old screen or did not wait for the end; behind two were faults of the app: *New study...* pressed while a round's first
  results opened was left for them, and the letters (Ctrl+J) stayed where a control had been. The search against 1.64: `briefs/BENCH_1_65.md`. The whole browser suite runs on GitHub in 17 minutes and on a loaded cloud machine in hours: run it there.

Older lines: `git show bd6f0535:docs/dev/TASKS.md`.

- 2026-12-28, the three red browser tests of the full run. **Two were the app's:** a path completion that came late opened its list over the folder and took the Esc (`FileBrowser.tsx`); the end-to-end check of a recording remembered a tab the person had already left and went back to it (`found.ts`). **One the test's:** at 10x
  the recording was over before a slow machine drew 20 pictures. Each has a test that holds the late answer. The first two were not reproduced by slowness alone; their cause is shown by holding the request. Run after the merge at full speed and with `SV_SLOW=6 SV_LAG=300`. Open: `missionSignals` (a site file) still goes to the Mission tab whatever the person did.
- 2026-12-28, AGT-1 and SWP-1 item 1. **The search goes by the limits:** a smooth estimate per limit and of the goal from all the runs (a Gaussian process, numpy only), chosen one after the other; nothing meets the limits - towards all of them together; some do - the
  expected gain times the chance that every limit holds; some runs elsewhere, more when nothing improves. Measured on 19 problems with a known answer (`backend/tests/steer_cases.py`, `python tools/steer_bench.py`), the same first round and as many runs. Tried with a real C program
  through the server (three winds, a word, crashes, three limits): with limits that cannot be met it said so and named a combination almost as near as the nearest there is (a full scan); with a wider one it found the solution, where 1.64 did not in 8 of 8. That program showed the genetic way
  stuck in a second valley: more strangers when nothing improves; it is still weaker than *near the best* there. A reviewer found 11 faults (a combination that failed in one scenario was 0 away; a genetic round of 8 times its size), all fixed with tests.
  Changed on purpose: near / genetic / external choose other combinations than 1.64, so round 2 of the recorded studies is not compared any more (`test_study_cases.py`). Seen once under load, passes alone: `test_extras::test_windows_on_arm_says_so` (pyarrow.compute).

- 2026-12-28, the full run 52319678412 on 3c2be1e7: backend green everywhere, 3 browser tests red, all in part 4/8, not looked into yet: `test_map_smooth::test_playback_redraws_the_map_without_the_panels` (20 draws not reached in 30 s), `test_rl_loading::test_open_dialog_starts_in_a_folder_that_is_there`
  (Escape did not close the open dialog), `test_whose_answer::test_a_file_that_is_opened...[b-s-a]` (after *Next* the tab was bench.csv, not acceptance.csv: may be the app's). Run once here (the three files, no slowdown) all three passed: play them slow (`SV_SLOW=6 SV_LAG=300`).
  Another fell here only: `test_map_smooth::test_on_a_slow_computer...` takes `LOG_TOASTS` from `test_compat_157`, and got the backend's file of that name (one is in `backend/tests` too). The owner said to put SWP-1 before the preview.
- 2026-12-28, H (browser tests as stories) merged. The 14 old files were read against the five stories, then faults planted with other seeds than H's: 84 in made / what changed / where they parted found three that only the old tests caught (two in `WhatChanged.tsx`,
  one in `WhereParted.tsx`); each has a check in its story now and is caught. A second sample of 175 (compare 45, what changed 45, where they parted 45, made 40): none only the old tests catch, 105 that neither does. The menus were compared by reading only, beside H's own sample.
  `mutation_check.py` fell when an old test reached none of the chosen files - fixed. On the merged tree: quick check green (1,738), the stories and `test_features` green (136, 128 parts). Not run on it yet: the whole browser suite and the whole backend (the full run on GitHub, next).
- 2026-12-28, the full run 52291127666 on 31af925c: one test red of all (`test_gap_is_a_gap`, the lone fix on the map), the test's own: the autosave of its case before brought back a file of the same name, and on a slow machine that one was put on the map. Each case begins as a new user now. **The preview waits for the
  owner's yes** (asked 2026-12-28).
- 2026-12-28, the full run 52287105356 on 646d1bc3: 27 jobs green, 3 red, one test each; the wheel and the lighter effects green. Two the tests' own, fixed: `start_clean` went on before the set-up's window had closed (failed here every time with `SV_SLOW=6 SV_LAG=300`, passes now);
  the studies' clock read a frame of a thread that was just ending (Windows, once). **To watch, not explained:** `test_own_model::test_a_template_brings_the_pair...` - a template saved by its name was not shown in the list within 30 s; six runs here on a slowed browser passed. A second time: read it as the app's.
- 2026-12-28, wave 3 begun early, before the preview: three fresh readers on f485c609 (a user in Hebrew with only the screen; one who recomputed Compare and the landing point; one who read the whole diff). **Fixed:** a tolerance passed a regular
  swing far outside it (+-2 within +-0.8: the floor took the difference for noise; new since 1.64); a run of 6 s against 60 passed (now *cannot tell* over 5 % missing, command line); a time tolerance let go anything within it of the ends;
  `compare --tol-time` died on a heading; a falling body near its terminal speed was a glider; a noisy height moved the landing by up to 600 m; a slow noisy swing was "changed"; a step inside the baseline was "first"; the event's own change was "nothing changed";
  the sweeps' plot page ignored Keep / Exclude; a table with no goal hid the results; *Where it would come down* for a car alone showed nothing; what the reader called dead or stale. The numbers are in the new tests.
  **Not done, written down:** *After wave 3* below.
- 2026-12-28, the full run 52271888375 on f485c609: backend green on Linux, macOS, Windows, Python 3.9 and with real programs. 3 browser tests red: one the app's (a file chosen for a template was put back by the server's late suggestion), two the tests' (a hint's five seconds; the wheel on an object, whose cause was
  found only at the next run) - fixed.
- 2026-12-28, the full run 52281856844 on ce3e35d5: backend green everywhere, 3 browser tests red. One the app's: lighter effects never came on where a picture takes over a second (those were not counted). Two the tests': the wheel was turned 5 px above the relation box, which
  other fonts make higher; a field read before it was there.
- 2026-12-28, G2 (the map) merged. Checked on a glide of my own (its ratio 8.5, wind and turns unlike the builder's): the ratio found, the point 34 m from the landing 189 s before it, the distance said the same as computed apart; x / y of three
  objects in Hebrew. Its eight remarks: names in the guides and the pictures' script; `comesDown` in templates; pairs of x and y offered in the file's line; no error surface offered on a plain ground; `/api/objects/drag` stays, for scripts;
  `toggleComesDown`; a car or a boat by its name is drawn as one (`namedKind`). In a small map its card folds to one line and covers nothing. Quick check green (2,002), 75 e2e of the map's files green.
- 2026-12-28, the nightly 52261921862 (on 14a9230a) read: 8 red. Two were the app's: *End to end* brought a person who had gone to another tab back to its map (seen as `test_chain`'s fall), and *Why?* listed a run that had just come back (macOS).
  Six the tests': the files dialog (8 s), the curtain twice, the wheel on an object (measured during the camera's flight), the words under the map, the comparison's table - they wait for the end now, and `conftest.until` names what did not come.
  The parts' times brought up to date from its logs.
- 2026-12-28, the managing session is handed over (`RUN_1_65.md`, *For the managing session that goes on from here*). On main: waves 0 and 1, E, F, G1, P, I, W. The whole backend on it: 6,052 green, 36 skipped; 303 e2e of G1's areas green.
  Open runs: nightly 52261921862 on 14a9230a - to be read (parts 2/8 and 7/8 of the browser suite and backend 1/4 on macOS were red when this was written, not looked at).
- 2026-12-28, G1 merged. Driven here in Hebrew with four similar files: made on one, one press for the other three, each of its own file; the delete asks and does not tick the others. It found why a plot emptied on a slow server: a page
  loaded again measured *was it touched* from the restore's beginning and not from the page's opening - fixed (`applyState` `since`). The third and fourth nightly: from 15 red to 8, one real fault each night (a new column's typing; a line of
  the round's log on Windows).
- 2026-12-28, E and F merged. F checked here on simulations of my own (four glides, other ratios, speeds and winds: 4 - 18 m off at 10 s before the ground; the ratio within its band). Left by E: *Undo* of the one message takes away the signal of
  the chosen file only (G1 decides); Hebrew map names with a middle dot are drawn with it at the wrong end. By F: `chain.end_of_recording` and `outcomes.floor_under` have ground rules of their own (G2). e2e runs in a worktree nobody edits
  (`run.py` rebuilds when a source - also `docs/updates.md`, `GUIDE.md`, `naming.md` - changes): three runs were lost to that today.
- 2026-12-28, P, I, W (a second account, branch `claude/v165-PIW`) merged after a check of its own: made-up recordings with planted faults, old code beside new (a jump in the quiet part, 20 % missing, 3e-5 in a noise-free pair;
  5 of 5 planted changes at their moment, the old code 4 of 5 and three of them late). Backend 2,728 green (core and what the change touches), 82 e2e of the area green. The first `nightly.yml` on GitHub: nearly the whole e2e green there at its first run;
  what was red were the tests' own (a file name in both suites, equal extremes, a browser started inside another, a missing package), repaired.
- 2026-12-28, wave 1 of 1.65 merged (A, B, C, D). Whole backend 5,971 green in 13 min 15 s (before the fixes that follow); Vitest 1,768, tsc, mypy, lint, arch, `mkdocs --strict` green. 27 e2e files, 192 tests (fx_quick_ops, derived_edits, signal_pairs, missing_choice, object_frames, discoverability, globe3d, sweeps_flow, link_set, update_rate, study_demo / loop / envelope, sweeps_run_flow / undo_results / two_programs / mid_study / run_settings / start_clean / example, map_objects / vectors / places_story_export, object_relations / templates, local_objects, student_review): green, one of mid_study only alone (*After wave 1*).
  Two fresh readers: 38,456 computations of the old and the new engine the same; fixed after them: a tag that is no version (or not the code's) builds nothing; operations that did not come are asked for again and said; and in the tests -
  the study runs that must be real, a night of them all with real programs, files the map of tests does not know. One gap closed was shown by a planted fault: missed before, caught now.
- 2026-12-27 (night), 1.65 begun: wave 0 done (numbers above; this file cut; the card of an operation, 1,401 answers of 1.64 recorded and the same). The owner approved CMP-1 with two corrections, WCH-1, HIP-1. Checks: the card's backend files 139,
  Vitest of the area 60, e2e test_update_rate, test_derived_edits, test_link_set, test_fx_quick_ops, test_student_review, test_sweeps_flow (68 passed). Wave 1 started: A, B, C, D side by side.
- 2026-12-27 (evening), planning 1.65: IMP-1, MENU-1 and DRV-1 reproduced in the app, MAP-1 measured (spec 1.65); no code of the app changed, no checks run.
- 2026-12-27 (afternoon), `v1.64.0` moved to 325599d9 and released: three more tests that held only on a fast or a Unix machine (`tests/whole_line.py`); os-check and ci green before the tag. 1.65 opened for planning.
- 2026-12-27 (noon), the build of `v1.64.0` failed. The app: `command_reader` took `C:\...\python.exe` for the program (`_program_at`); five `/api/events/auto` at once took 29 s for 0.3 s of
  work and held the whole server (`loop_usual._ONE`, one question a file in `autoEvents.ts`; *File* waited for it: `soon`). The tests, new since 1.62.0 and never run on Windows: the recordings' maker
  wrote in cp1252, two programs added to one journal at once, `fork`, `SIGKILL`, `\` in paths, a clock that moves in steps; a 1.2 s run that ended before the stop (macOS). New: `os-check.yml`
  - tests on Windows / macOS by hand, in minutes; run it before a tag.
- 2026-12-27 (morning), the last of 1.64.0: the attitude view with the map's models (`attitudeGl.ts`), predictions in their object's colour with their line from it, outcomes and flight numbers for positions made in the app. Whole e2e
  before the attitude view: 219 files, all green (four alone); `test_report_which` read the box a moment before it was drawn. After it: the files of attitude, frames, maps and reports.
- 2026-12-27 (morning), still 1.64.0 at the owner's word: PAIR-1 and FD-2. Found by his question about units: "rad" was looked for anywhere in the name, so `radar.alpha [deg]` was read as radians. 83 e2e files of the
  map, the pair and the menus: 78 green, five that looked for the old boxes changed; a third object's line had gone with the hidden data box (fixed).
- 2026-12-27 (night), 1.64.0: ARCH-1 first round, PT-1, FD-1 (specs above). GitHub's run found what this machine could not: 1.63.0 did not start on Python 3.9 (three f-strings / an unpacking), two faults
  with pandas 2 / the old csv module, and a test file that left a made signal for the next in one process (`conftest._the_app_is_left_empty`). Now `tests/test_python39.py`, and a whole run on a real 3.9 here:
  5,693 green, the rest fixed (`uv venv -p 3.9` works in the cloud sandbox). Whole e2e: 218 files, all green (test_sweeps_run_flow alone; test_map_memory after a listener was made only where there are tags).
  Vitest 1,627; backend 5,712 + the demo's minute, which is over 60 s only on a busy machine; mypy, lint, arch.
- 2026-12-26 (evening), the owner's requests on the way to 1.63.0: keys a person can change (KB-2); Settings a section at a time, with a file of them; the kinds chosen by their 3D
  picture; a vehicle on the map looked at from near, lit by the sky, in its own colours. Found by looking at the pictures: near the Sea of Galilee a low camera saw no ground
  (`lowGround`: the coarse terrain tiles said nothing is under the sea). Found by the tests: next to a small vehicle a drag did not turn the look and the wheel stopped before its body
  (both Cesium's own metre). After them: 146 e2e files of the settings, keys and maps, the red ones fixed and run again; Vitest 1,621; tsc, lint, mypy. Pictures not taken again: 14, 25, 26, 30, 32, 57 (no map in them).
  Queued for 1.63.1: PT-1, FD-1.
- 2026-12-26, 1.63.0 being prepared (branch `claude/admiring-hawking-mb5pai`, all of `claude/wow-recordings` 88c22f82 in it). Two fresh reviewers read the diff: 18 findings fixed (the worst: one empty position cell in a recording with waypoints hung the server; names in quotes and sparse first rows were lost; a foreign site.json stopped every recording near it; recipes of 1.62 changed their numbers over a hole), one left as decided before (a scale / offset on an old flat map's position). The demo was a third slower than 1.62 (tables of the rounds read 453 times): 94 -> 82 s, 1.62 70 s. Before these last fixes the whole backend: 5,687 passed, 3 failed (two tests behind changes that were meant, the demo's minute). Vitest 1,604, tsc, lint, mypy, mkdocs --strict green. The whole e2e (217 files): 204 green, 13 red, all resolved. Not done: the signers' rounds for "Sweeps is done" (A1, A5), new people (B7), B5.
