# Work queue and handoff

What is open and the last log lines, so any developer or agent can pick up cold. Rules and practice: `/CLAUDE.md`. The owner's
standing words: `OWNER.md`. The task IDs and the open tasks: `ROADMAP.md`. What each version brought: `CHANGELOG.md`.

**The whole file as it was** before the cut of 2026-12-31 (every status row, the specs 1.65 - SWP in the owner's words, the numbers of
1.65's start, the full log): `git show 087c21c:docs/dev/TASKS.md`. Older: `git show bd6f0535:docs/dev/TASKS.md` (before 2026-12-27),
`1b2888ef` (before 2026-12-11; also `docs/dev/SPEC_1_38.md`), `4f514f27` (1.29.1 - 1.32.0), `7b16eef` (up to 1.29.0; also removed planning files), `6477fd8` (up to 1.28.0).

**Starting a new session:** `/AGENTS.md` is the way in for any agent or developer. To go on as the manager of the company: `/sv-company`, or the line *המשך כמנכ"ל Signal Viewer לפי sv-company*. For one task alone: *read AGENTS.md and CLAUDE.md, then do: ...*.

**Keep this file short**: "Current state", the open lines, a Log line. A finished item leaves (git keeps it).

---

## Current state

- **The 2.0 work** is what is in hand: state and next step in `briefs/NEXT.md`, the owner's orders in `briefs/NEXT_PROMPT.md`, stage 2 (the
  engineering base) in `briefs/ENG_2_0.md`; `VISION.md`, `ACCURACY.md`, `research/`.
- **Released line:** 1.65.1 (tag `v1.65.1` = 4afc42e8; the way back: branch `backup/v1.65.1-before-2.0`).
- The owner's steps after a release (not confirmed done for 1.64.0 - 1.65.1): approve `pypi` in the build run; copy the packages and `latest.json` into the updates folder.

## Open faults

Found by agents and readers, not fixed. "Read": seen in the code, not reproduced. Checked against the code of 087c21c on 2026-12-31;
those marked (not re-seen) need the screen to check.

### After wave 1

- A distance in words differs: *50.3 m* in the report, *50 m* in the app (`story.py _dist`, `mapDefaults.ts fmtDistance`).
- A height above the start, first altitude missing: the map (`globe3dParts.heightAt`) and the height profile (`app/heightprofile.py`) take the ground of different samples (read).
- `tests/e2e/test_globe3d.py` waits a fixed 300 ms for the mouse's height.
- `frontend/src/api.ts` writes the operations' card types by hand though the route declares them (`analysis` is not in `make_api_types.py` AREAS).
- Compare: no delay said for a nearly periodic signal, also when another signal of the recording gave one; a percent of the range widens about half a stretch before the signal begins to swing (not re-seen).
- The parallel plot's page: a range's chip is rounded to 4 digits and can show a value that is out (`report_assets/sweep_plot.html fmt`).
- Made signals: *For the other files too* after *Change this signal* replaces another change there with no warning (Undo brings it back); `derivative(Speed)` and `derivative(RPM)` count as one signal for
  the colour (`units.ts UNIT` takes the parentheses for a unit; read).
- Operations are still named outside their cards: `store/actions/plots.ts` KEEPS_SIZE, the pairs' rows; `frames.ts createSmoothGroup` is for one operation only.

### After wave 3

- An object added by hand on a track whose heights start at 0 over high ground is drawn as above the sea (under the ground), while *Where it would come down* reads it rightly: one rule for both (`altRef`).
  The map the app makes on opening reads it (`app/sites.py`).
- *Undo* of objects put on a map leaves the signals made for them (`lla_Pos_enu`, *no height*) in the list (not re-seen).
- The comparison table's *Δ mean* is of each file's whole signal, the other columns of the time both have (not re-seen).
- No delay said for a partly periodic signal; a noise burst of a difference with under ten samples a cycle reads as noise.
- Small (not re-seen): *For the other files too* plots no copies with *Link plots* off and the message can read as if it did; the list of Compare scrolls under a click; *show the worst failure* opens another
  signal than the sentence names; `%10` beside `5.99%` in Hebrew; the file menu's *open a file first* tooltip on items that work; the note *the place is not known* can cover an object on a plain ground; car1 / car2 offered as *sensors in copies*.
- Dead but kept: `compare.metrics()` tolerance branches (only `test_compare_tolerance.py`), `templates.match_signal` (a test only), `/api/objects/drag` (scripts only).

## Open beside 1.65

- **Sweeps was never declared done** (A1, A5: its last two signers). A6: a program that names its files by neither the run's id nor its number can overwrite its own file on a re-run; Undo is lost after going to another study and back;
  `drone_tuning_auto_report*.html` has no maker script; *What if* of two conditions; dead CSS of the old screens.
- **New people on the whole app** (B7, B7b), the four signers (B7c). **Editors** for `checks.json` / `site.json` / `model.json` (B3b).
- **A plot of the report follows the zoom of the data view** (B6); the fault-free `gnc_split/nominal_*` that got errors (B6).
- **FD-1 / FD-2:** rows a person chooses, each as a signal; a typed wind; a signal chosen by hand for a flight number's row; a recorded climb rate's sign; labels that keep off each other in the report's 3D page. **KB-2:** a file of the keys for a whole lab.
- **IV, stated limits:** a shift that is a large share of the run is not found; a range that starts where two runs are still equal; two sensors whose difference wanders slowly read as parted.
- **Inspection in local metres (INS-L), out of its scope then:** many runs' chips grouped; points drawn as 30 m poles; event marks in 3D for a CSV.
- A site file's mission signals still go to the Mission tab whatever the person did meanwhile (`found.ts missionSignals`).
- **Docs:** the Hebrew guides are shorter than the English; the pictures of the README and docs (14 23 25 26 30 32 39 41 45 57 60 67 68 70).
- **Not tried yet:** two real computers for runs, a real SMB / NFS share, a real Windows or macOS notice; the estimate of where it comes down on a real landing; the map with a real graphics card.
- **Watch** (flaky once, read as the app's if it returns): `test_own_model` (a saved template not listed within 30 s), `test_reasons_walk[1]` on Windows, `test_map_calm`'s curtain and `test_globe3d` zoom-towards-it on a
  slow machine (`SV_SLOW=4 SV_LAG=150` plays one here); the list in `briefs/ENG_2_0.md`.

## Open specs

**The owner decides** (the words: `git show 087c21c:docs/dev/TASKS.md`; the Sweeps ones: `git show 087c21c:docs/dev/HANDOFF_SWEEPS.md`, *Waiting for the owner*):

- **Fewer controls** (B5): a proposal with pictures. Screens behind *More* that are a second way to something (nothing was removed).
- **The Sweeps area's Hebrew name:** today "מעטפות ריצה"; "סריקות" was proposed.
- **His five minutes on Windows** with a real graphics card and the installed package (MAP-1); a long night with the window closed.
- **Reports' proposals** (RX, `REPORTS_RESEARCH.md`). The names of the column kinds (SWP-1 5e). The heading "Recommendation" in *Decide, in full* when no combination meets the limits.
- **One-off measuring scripts** in `tools/` (`audit_screens.py`, `count_controls.py`, `measure_sweeps_plot.py`, `browser_benchmark.py`, `measure_summary_memory.py`): keep or delete.
- The 2.0 question in `briefs/NEXT.md` (two runs that differ: how many inputs, and is a model a value or other code).

**Offered, not built** (words and prices in the old file):

- FIN-1: one template dialog (2-3 h); pause and priority for a wrapper (2-3 h; a farm's pause 1 h); *Run the best again* three times at a press (2-3 h); a hopeless run stopped early (needs an estimate in `steer.py`).
- ONE-1, if he asks: one field name in two files (`launcher.sources` holds one a name); one file for several ticked variables; a confirmation before a Monte Carlo round with a fixed seed.
- UP U5 (`ROADMAP.md`); SM-E18 part 2, E19 (a Report button in Results and Next runs; Run settings first).
- After 1.65: cards for the next areas one at a time (map objects, kinds of plots, report parts, readers); browser tests as stories for the other areas, each proved by `tools/mutation_check.py`.

**Left open by the SM round** (13, `git show 087c21c:docs/dev/TASKS.md`, *left open by SM*; the user-facing ones in `docs/limitations.md`): adaptive Monte Carlo only per run; a merge program's extra files can end a round early;
status does not rewrite the table during a round; `run_index` restarts at 1; a few notices and statistics lost on reopen; `;` result files; a half file after *Stop now*; Monte Carlo warnings recognised by their English text.

**Left by the review of 2026-12-13** (session D, same file): unused i18n keys (check each against dynamic keys); Hebrew README and `reports.he.md` / `launcher.he.md` lag; `make_models.py`, `make_places_fixtures.py` write on `--help`;
needless `export`s; the `messages.ts` dynamic import does nothing; `Ctrl ⇧ O` against `Ctrl+Shift+O`; the report's parts list in the report's language with no hint; the trail row's ellipsis; `sweeps_common._fixture` / `FIXTURES` unused.

**What the managers learned:** "built, with tests" is believed only with a picture and a fresh reader; a test that fails "under load" is run alone at once before it is called flaky; a strong reviewer ("prove each by a script") on anything with processes,
locks or numbers; builders run only their own tests, the manager the wide suites once after a merge; a worktree's `node_modules` is a hard-linked copy, never a link; a generated file is never edited by hand.

## Log

- 2027-01-02, 2.0 session 3, end of round 1: *Why did this jump here?* is a picture (`components/Spread.tsx`, `svcore/spread.py`), *first seen* in place of *moved before* for one jump; the bridge tests 322 -> 50 s; Or's opinion (`reviews/2_0/or_round1.md`). e2e: the whole check.
- 2027-01-02, 2.0 session 3, MAP M5: room for the track (`globe/room.ts`, `names.ts`): the fit goes round the panels, never under 80 % of its size; labels by their worth. e2e: test_map_room, the map files, the whole check.
- 2027-01-02, 2.0 session 3: *a request never answered* was five races: Disconnect and *Choose this folder* (app), three tests; the app holds its port while starting (`run.py take_port`, Nagle off); a file closed while it is asked about is a 404 everywhere (`svcore/closed.py OpenRuns`). The whole check, and the start on three systems.
- 2027-01-02, 2.0 session 3: *before* needs more than two samples of the slower signal (`jump_here.py order`); the third trial (236 new questions, two judges) was not passed by one case. e2e: the whole check.
- 2027-01-02, 2.0 session 3, MAP M4: the largest gap on the map, in the run's line, Story and the report, by one calculation (`svcore/reference.py`, `wild.py`, `track_gap.py`; `globe/gap.ts`); two builders, four readings. e2e: the map files and the whole check.
- 2027-01-02, 2.0 session 3: where no order can be told the three nearest are shown (`jump_short.py`, WhyHere.tsx, the command line). The port held while starting was tried and reverted (`NEXT.md`, *failed*). e2e: the whole check.
- 2027-01-02, 2.0 session 3: *Why did this jump here?* no longer gives an order the data has not (`svcore/jump_begins.py`, `jumps.py`, `jump_here.py`): two builders' rounds, three readings, 13 worlds more in row 16, 4 misses written down. e2e: test_why_here, test_story_what_changed, the whole check.
- 2027-01-01, 2.0 session 3, MAP M3: a track under the ground is dashed and one line says so (`svcore/under.py`, `globe/hidden.ts`); limits set first, judged on places never used. e2e: 14 map files and the whole check. The app holds its port while starting (`run.py take_port`).
- 2027-01-01, 2.0 session 3: a bridge of the landscape is given whole by one tile, so no order of answers leaves half of it; room round a live vehicle with no holes. Three readings; the whole check on GitHub (53181825175).
  The spread (screen B) stopped by its own trial: the engine's times are mended first (`reviews/2_0/why_times_adi.md`).
- 2027-01-01, MAP M7 mended after its review: a bridge is followed from bank to bank and stands whole or not at all, the same in every tile; a live track asks again only for the tiles it touches; places put
  on the open map; the share of a dense place ends there; the drawn line of a long track. Known and left: a live track past 3,000 samples is thinned anew every 375, and where its drawn line then cuts a
  corner the tiles there are hidden until the answer (`globe/sceneryWay.ts`). e2e: test_map_scenery and the map files beside it.
- 2026-12-31, E4 (docs): TASKS and ROADMAP cut, finished briefs / prompts / reviews removed, `OWNER.md` and `tools/drive.py`. Docs only.
- 2026-12-31, 2.0 session 2: a clock that starts again, and stretches marked by hand (`agent/clock-parts`): an opus review found 15 things, all answered, each with a test. e2e: test_clock_parts, and the whole check on GitHub.
- 2026-12-31, 2.0 session 1: vision locked, research, `ACCURACY.md`; stage 2 measured and planned (`briefs/NEXT.md`).
- 2026-12-30, ONE-1 and 1.65.1: a pasted command line shows only the command and run 1; values and roles are given in *Columns* alone. MS-2: a value added to a stopped study worked; a new scenario column stood still at the end (fixed).
  The whole suite was left to GitHub's `nightly`.
- 2026-12-29, FIN-1 (seven builders, three strong reviewers, a new user; 15 + 14 + 13 findings fixed). GitHub found what 3.13 here could not (a file Python before 3.12 cannot read; numpy 2.6 makes the pinned mypy run for ever, so
  `checks.yml` holds numpy < 2.6). No schedule for the full run (owner). The whole browser suite: 17 minutes on GitHub, hours on a loaded cloud machine - run it there.
