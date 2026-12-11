# Work queue and handoff

The **active work queue**: what is open, the specs waiting for the owner, and a short log, so any developer or agent
can pick up cold. Every rule and practice (how to work, test, release, and the prompt to start a session) is in
`/CLAUDE.md`; `ROADMAP.md` is the catalogue (every task ID, ticked `[x]` when done).

History: the log and the notes of earlier rounds are in git - `git show 4f514f27:docs/dev/TASKS.md` (1.29.1 - 1.32.0:
CL2, CP1, CP2, RE1, RE2), `git show 7b16eef:docs/dev/TASKS.md` (up to 1.29.0 and the README / docs-site work),
`git show 6477fd8:docs/dev/TASKS.md` (up to 1.28.0). The removed planning files (the 2026-11-16 review, the modeFRONTIER research, the navigation sketch, the
e2e map, the outreach steps): `git show 7b16eef:docs/dev/<name>`.

**Keep this file current** after every finished task (or when you stop in the middle): "Current state", the
task ticked in `ROADMAP.md`, the user-facing line in `CHANGELOG.md`, and a line in the Log.

---

## Current state

Every row below is DONE, READY or CLOSED (completion round, 2026-11-30: the owner - "every task closed, no open
tasks"). What only the owner can do is said in its row; nothing else waits.

| Task | Status | What is left (only the owner) |
|---|---|---|
| **OR - an outside review of the automatic check, the UI and the first use (a reviewer, 2026-12-11)** | DONE 2026-12-11: OR1-OR5, OR-S1 … S8, S3b, the midnight half of S7b, `check --auto`, the report a little faster, three design fixes (Log: OR, OR round 2, OR round 3) - in the release's ONE patch, not pushed | **to decide: OR-S1** (the REL row); read Open specs: OR (what is left), OR-D (the design pass), OR-N1 … N8 (what is missing) |
| **REV - the review of 1.51.0: verify and fix every item (A1-A5 known problems, B1-B6 what is missing, C1-C3 what the review missed), each reproduced first (owner, 2026-12-10)** | IN PROGRESS 2026-12-10 - A1 DONE alone (test_checks_view, test_sweeps_data_columns fixed; test_report_mixed and test_welcome_cards 10 / 10 alone - not reproduced alone; the whole suite at the end); A2, A3, A4, A5, B1, B2 DONE; the rest one at a time (Log: REV <item>) | B4's spec waits for him (Open specs); the owner decisions in the summary |
| **REL 1.51.0 - decks that fit their slides, Undo / Redo on the decision page, the reports polished; the release prepared (owner, 2026-12-10: "check again that the automatic presentations look good - parts go past the slide; the HTML files that can be edited have no undo / redo; fix everything, make the reports look good, and prepare a release")** | READY 2026-12-11 - **prepared again with the REV round and the outside review (OR) in it** (Log: REL 1.51.0 again): the version 1.51.0 unchanged in the five files, CITATION and CHANGELOG dated 2026-12-11 (the unreleased notes folded into `## 1.51.0`), features / limitations / GUIDE (en + he) / command-line / README, the validation page; in ONE patch from a session without push access | apply the patch and push (PROMPT in the patch's message to the owner), then the owner tags: `git tag v1.51.0 && git push origin v1.51.0`; **his to decide first: OR-S1** (a NEW file with `time [ms]` opens in seconds; saved work keeps its time) - no = revert that one commit; try: `signalviewer-cli check --auto examples/copter_flight.bin`, a CSV with `time [ms]`, `signalviewer-cli report --auto examples/copter_flight.bin --lang he --deck lecture --out flight.pptx` |
| **AR - automatic reports for recordings and Sweeps that answer by themselves: the answer and the key numbers first, plots that read, Sweeps without a question (owner, 2026-12-10: "let's make automatic reports for recordings and Sweeps - something good, it is important")** | DONE 2026-12-10 - spec (Specs: AR); 1-7 done, the round checked (the whole e2e suite, fixes forward - Log) |
| **RP - reports that say it in a minute: the answer first, the details folded, a tab as its grid, the map as in the app, a deck from the same report (owner, 2026-12-10)** | DONE 2026-12-10 (Log: RP 1 … RP 8, RP round end) - spec (Specs: RP); DONE: 1, 9, 2, 3, 4, 5, 10, 7, 6, 8 (python-pptx: the owner said yes); the round closed: the whole e2e suite (122 files; 4 failures fixed forward, Log), mkdocs --strict, README / docs review |
| **EX - the examples put in order: fewer, each a finished story that gathers one area's abilities (owner, 2026-12-09)** | DONE 2026-12-10 (Log: EX, EX-b) - all 17; `gncEndToEnd` and `bridgeInspection` merged into main 2026-12-10 (the owner: "yes") | Help ▸ Examples: six groups, 17 entries - open each, follow its guide line to the report; the welcome screen's six cards; docs/examples/index.md; the map pictures need a machine with the internet (`python tools/make_readme_media.py --only 05 28 31 44 46 54`) |
| **FI - the first impression: a short polish round so the app makes a good impression in every aspect (owner, 2026-12-09: "important that the app makes a good impression in every aspect")** | IN PROGRESS 2026-12-10 - DONE so far: 5b, 5c, 15, 1, 7, 8, 9, 11, 10, 3, 6, 12, 2, 17, 16, 13, 14, 18, 4; the rest one at a time, each pushed to main (Log: FI <n>) | nothing to answer; he may add items |
| **MS - Messages: the example's gaps, the area's missing abilities, the timing of messages as histograms (owner, 2026-12-09)** | DONE 2026-12-10 - MS1, MS2, MS4, MS-T, MS6, MS3, MS5, MS7 DONE (Log: MS1 … MS7); the example items (1)-(5) were met by EX (power_uart, link_mixed, day2 + link.svdecode.json, the bit-field conditions, gpsNmea step 3); FI (15) done with MS - MS DONE; next the remaining FI items | nothing to answer |
| **BL - a ballistics lecture example: the model, a firing as measured, the layout and the report made by the app, a lecture guide en + he (owner, 2026-12-09, for the Technion course 86201)** | DONE 2026-12-09 (Log: BL) | Help ▸ Examples ▸ *exterior ballistics - a model against a firing (lecture)* ▸ Play ▸ Report; read docs/ballistics.he.md (the 45-minute plan) and `examples/ballistics/lecture_report.he.html`; to judge: the numbers of the generic 155 mm class shell, the best elevation above 45° for fast shells in standard air |
| **MV - the maps' trail always under the time slider and in the report, the attitude view (the object's own kind, the map's objects in one click), Continue to the ground asks which objects (owner, 2026-12-09)** | DONE 2026-12-09 (Log: MV) - on main | try: a map ▸ the *Trail* row under the timeline ▸ *Whole track*; Report ▸ the map's page; an *Attitude* plot ▸ *Use the map's objects*, change an object's icon; a map's ⋯ ▸ *Continue to the ground* with two tracks |
| **IN - an inspection mission end to end, the model against reality and the physical model from the flight (owner, 2026-12-09: the bridge inspection of his paper as the example; "my physical model does not always match reality"; "can the experiment strengthen the models, something automatic?")** | DONE 2026-12-09 (Log: IN, IN8 + IN9) - on main | Help ▸ Examples ▸ *a bridge inspection - simulation and field test* ▸ the *End to end* chip (the bridge on the 3D map in the tab *6-DOF on its own*) ▸ *The report with the final table*: the Mission section, *The model against reality*, *The physical model from the flight*. the bridge in 3D at the end of the Mission section; a map's menu ▸ Places… ▸ *3D model from a file…*. Guide: docs/inspection.md. To decide: the ideas left in ROADMAP IN6 |
| **AR51 - the automatic report read as the person who receives it: nothing empty, no editing hints in a delivered file, Hebrew right to left, plots that show the failure, several runs judged beyond noise (owner, 2026-12-09)** | DONE 2026-12-09 (Log: AR51) - on main, after 1.50.0 (CHANGELOG *Next*) | try: `signalviewer-cli report --auto examples/bench/pump_run_07.parquet --lang he --format pdf --out pump.pdf`, `report --runs examples/folder_of_flights --out runs.html`; Report ▸ *Automatic report* in Hebrew |
| **AU51 - a pass over every area as a first-time user: what is broken, unfinished or unfriendly in the existing features, fixed (owner, 2026-12-09: "complete and fix whatever is needed so the current features feel whole, closed and friendly"; and "check also files worth cleaning")** | DONE 2026-12-09 (Log: AU51, AU51-R) - on main, after 1.50.0 (CHANGELOG *Next*) | read the changed judgement of the *not following* check (a 3-sigma noise floor) and the stage bar wrapping on a narrow window; nothing else waits |
| **R50-9 - every threshold of the automatic checks is the user's: seen and set in the app, a recording's thresholds file shown and controlled in Checks (owner, 2026-12-09)** | DONE 2026-12-09 (Log: R50-9) - in 1.50.0 (not tagged yet), on main | the owner tags; try: Settings ▸ *Events found by themselves* (eight parts), Checks ▸ *Thresholds of the automatic checks* ▸ *Keep my Settings with this recording*, then Report ▸ *End to end* |
| **R50-6..8 - the command line makes the report; several runs in the automatic report; what sets the runs where a result is different apart, from the recordings or a Sweeps table (owner, 2026-12-09)** | DONE 2026-12-09 (Log: R50-6..8) - in 1.50.0 (not tagged yet), on the branch `claude/report-auto-1-50` | merge the branch into main and tag (the row below); try: `signalviewer-cli report --runs examples/folder_of_flights --out runs.html`, and in the app open a few runs ▸ Report ▸ *Several runs* |
| **R50 - the automatic report before 1.50: everything found, on any recording (owner, 2026-12-08: "go over the main things, mainly the automatic report, and see whether it can be upgraded… think how it looks on a general recording, not necessarily ArduPilot")** | DONE 2026-12-08 (Log: R50) - in 1.50.0 (not tagged yet), on the branch `claude/report-auto-1-50` | merge the branch into main (`git merge --ff-only origin/claude/report-auto-1-50`), then `git tag v1.50.0 && git push origin main v1.50.0`; Help ▸ Examples ▸ the pump's bench run ▸ Report ▸ *Automatic report* (the verdict, the automatic check, each signal's mean in each phase); his own recording the same way |
| **N16 - the guidance-navigation-control chain end to end: what each stage checks, a template, recognition, the report with a final table; the 6DOF on its own; model data (aero, inertia, thrust, CG) checked physically; the path against waypoints / target; text copy (owner, 2026-12-08)** | DONE 2026-12-09 - steps 1-6 and the owner's additions during the round (N16b the mass properties, continue to the ground, the shadow impact point; N16c events marked as findings, the report's panels sized); release **1.50.0 prepared** (Log) | `git tag v1.50.0 && git push origin v1.50.0` (v1.49.0 was never tagged: 1.50.0 has it all); try *End to end* and the map's ⋯ ▸ *Continue to the ground* on his own recording |
| **N15 - getting to know the app: What can it do? (by task), the welcome's Prepare your recording, Ctrl+K (owner, 2026-12-08)** | DONE 2026-12-08 (Log: N15) | the welcome screen ▸ *What can it do?* ▸ *Show me*; Ctrl+K ▸ "attitude" |
| **N14 - the trail under the timeline, at once, with the modes' colours (owner, 2026-12-08)** | DONE 2026-12-08 (Log: N14) | the ArduPilot example ▸ the row *Trail* under the timeline (before pressing Play), the track coloured by MODE.Mode |
| **N12 + N13 - the round's loose ends (templates, pictures, report parts, docs) and the end-to-end example (owner, 2026-12-08)** | DONE 2026-12-08 (Log: N12-N13; the whole e2e suite green) | Help ▸ Examples ▸ *guidance, control and navigation - end to end*; a release when the owner asks |
| **Release 1.49.0 prepared (2026-12-08)** - rounds MT, N, R1 (pictures of what only it does), R2 (a page per file kind, descriptions, JSON-LD); version in the five places, CHANGELOG `## 1.49.0`, README / docs reviewed, validation page made | READY - waits for the owner's tag `v1.49.0` | `git tag v1.49.0 && git push origin v1.49.0`, then publish the Release |
| **N10 + N11 - points aimed at on the map; the attitude view (owner, 2026-12-08)** | DONE 2026-12-08 (Log: N10-N11) | a file with wp.* / target.* ▸ Add all (points, not tracks); a map's menu ▸ *Attitudes in one place* |
| **N6-N9 - events by themselves, a loop not in control, the navigation check, end to end (owner, 2026-12-08)** | DONE 2026-12-08 (Log: N6-N9) | Settings ▸ Events found by themselves; Checks ▸ Events on a CSV; Help ▸ Name your signals ▸ *An end-to-end recording* ▸ Make ▸ *End to end* |
| **N - the owner's follow-ups to MT (2026-12-08)**: N1 posx frame by its values (ECEF / ENU / NED), N2 the naming guide (saved from the app, in the docs), N3 angles from a quaternion, N4 not-following stretches as events, N5 the trail's slider on the map bar (Tacview) | DONE 2026-12-08 (Log: N) | map bar ▸ Trail slider; Help ▸ Name your signals ▸ *Save the guide…*; a file with ahrs.qw..qz ▸ *Angles from the quaternion*; Found ▸ command / response pairs ▸ ] / [ |
| **MT - maps, names and operations on several signals (owner, 2026-12-08)**: MT1 the map's trail length, MT2 every file's objects in one click, MT3 objects by posx / posy / posz, MT4 Name your signals builds the recording, MT5 signal fields typed into, MT6 vx..vz − vx1..vz1 in pairs | DONE 2026-12-08 (Log: MT) | map ⋯ ▸ Trail; two files with objects ▸ *Objects of all 2 files*; Help ▸ Name your signals ▸ posx ▸ *Make this recording*; select vx..vz1 ▸ Create signal ▸ Differences in pairs |
| **Release 1.48.0 prepared (2026-12-08)** - version in the five places, CHANGELOG `## 1.48.0`, README / docs reviewed, validation page made, pictures 09 27 52-56 refreshed | DONE - tagged `v1.48.0` | `git tag v1.48.0 && git push origin v1.48.0`, then publish the Release |
| R48-I1 - one mean: the shown window's and the at-a-glance mean weighted by time, as the Runs matrix (supervisor, 2026-12-08) | DONE 2026-12-08 (Log: R48-I1) | an unevenly sampled signal: legend ▸ Statistics of the shown window, and its mean pinned at a glance - the same as the Runs matrix's Mean (time-weighted) |
| R48-J - small leftovers before the release (J1 top-bar search at 1280, J2 Sweeps nothing-holds said once, J3 report test skips without TeX, J4 quick_check count) (supervisor, 2026-12-08) | DONE 2026-12-08 (Log: R48-J lines; J4 answered, no code) | the top bar at 1280 (en + he); Sweeps with no set holding (Goal / Results) |
| R48-H - follow-ups from the end-of-round review (H1 saved reports at 420 px, H2 compact camera bar on a small pane, H3 Messages with no stream) (supervisor, 2026-12-08) | DONE 2026-12-08 (Log: R48-H lines) | open examples/sweeps/payload_transfer_report.html at 420 px; the ArduPilot example at 1280x720; Messages with no file |
| R48-E - the map and geo views (E1 small-pane cards, E2 label collisions, E3 data-box numbers, E4 light contrast, E5 quiet offline tiles) (supervisor, 2026-12-07) | DONE 2026-12-07 (Log: R48-E lines) | - |
| R48-A - the Sweeps screens (design review, A1-A6: Columns counts, Results side panel, Goal distributions + blockers, Charts limits / layout, Next runs map, the nothing-holds headline) (supervisor, 2026-12-07) | DONE 2026-12-07 - A1 6e15cf8, A2 6c40d32, A3 344b8bc, A4 45c080f, A5 c21a74d, A6 5ba58ef (Log). Pictures 23, 26, 30, 41 and the welcome cards refreshed in the end-of-round session (R48-Z6) | the pictures |
| R48-F - the app shell (F1 text >= 11 px, F2 contrast, F3 top bar at 900, F4 Checks rail item, F5 skip link, F6 welcome at 1280x720) (supervisor, 2026-12-07) | DONE 2026-12-07 (Log: R48-F lines; F3 not reproduced) | - |
| R48-B1..B7 - design review of the Decide tab and the decision page (session B of round R48) | DONE 2026-12-07 (Log) | Sweeps ▸ *a sweep: which settings hold* ▸ Results ▸ Decide |
| R48-Z - end of round R48 (whole e2e, by-eye review, rule checks, pictures) (supervisor, 2026-12-07) | DONE 2026-12-08 (Log: R48-Z) | Open questions below (Log) |
| R48-C - the reports (design review R48: C1 verdict, C2 prompts, C3 one visual language, C4 one width, C5 numbers, C6 Across report, C7 hint, C8 Report from Sweeps) | DONE 2026-12-07 (Log: R48-C lines) | open examples/sweeps/payload_transfer_report.html; Sweeps ▸ *a sweep: which settings hold* ▸ Report (top row) ▸ *Start with the Sweeps report* |
| TR20 - the report carries its author: logo, organisation, author, footer line in every report's header (Settings ▸ Reports; a template may carry its own) (owner, 2026-12-07) | DONE 2026-12-07 (Log) | Settings ▸ Reports ▸ Sign the reports, his logo; Report ▸ preview / PDF / Word |
| TR21 - a parameter's options side by side: the best of the other parameters for each, its price, what changes (owner, 2026-12-07) | DONE 2026-12-07 (Log) | Sweeps ▸ *a sweep: which settings hold* ▸ Across a column ▸ filter_hz |
| TR23 - Decide: the Sweeps tab and the report open on three offers (best result / compromise ★ / safest) and the decision, one view for the app, the page and the Report (owner, 2026-12-07) | DONE 2026-12-07 (Log) | Sweeps ▸ an example with working assumptions ▸ Results ▸ Decide |
| TR22 - the decision: a trade-off chart to choose between the top sets (owner, 2026-12-07) | DONE 2026-12-07 (Log) | open `examples/sweeps/payload_transfer_report.html`: *Choose between the best* |
| TR19 - operations on several signals: pairs (A_i − B_i, one group, one Undo), A − B of a selection of two, RMS across; Create signal ▸ and Ctrl+K (owner, 2026-12-07) | DONE 2026-12-07 (Log) | select IMU.x/y/z of two files ▸ right-click ▸ Create signal ▸ Differences in pairs |
| TR18 - the differences report's top N and change tolerance: two fields in the Report's library, defaults in Settings (owner, 2026-12-07) | DONE 2026-12-07 (Log) | Report ▸ Comparing files: Signals on top, A change counts from |
| TR17 - a big table: Save the report goes through, the page says why its decision is not live; the Across limits say what to do (owner, 2026-12-07) | DONE 2026-12-07 (Log) | Save the report on his big table again |
| TR16 - one Across report, the decision first, editable in the Report; TR16b: Save the report and Put in the report one and the same (owner, 2026-12-07) | DONE 2026-12-07 (Log) | open `examples/sweeps/mission_assumptions_report.html`; Across ▸ Put in the report |
| TR15 - Sweeps charts readable: each set its own colour (none red), nothing overlapping with many values, the desk's Lines / bubbles / map numbers (owner, 2026-12-07) | DONE 2026-12-07 (Log) | open the example *three working assumptions* ▸ Across; Charts ▸ Lines |
| Release 1.47.0 - TR14 + TR11 + TR12 + TR13 (the decision page, the likelihood order, live Across charts, readable Sweeps charts) | **TAGGED v1.47.0 by the owner (2026-12-07, at TR16: TR15 and TR16 are in it; TR16b and later go to the next version)** (Log): version in every file, CITATION, CHANGELOG 1.47.0 with highlights, README (en + he), features / limitations / command-line / GUIDE (en + he), validation page, picture 60 | `git tag v1.47.0 && git push origin v1.47.0`, then publish the GitHub Release |
| TR14 - the decision page for working assumptions: from the question to a choice a manager can make, Tune for…, all options, Present, for engineers (owner, 2026-12-07; design from a separate session, reviewed here) | DONE 2026-12-07 (spec below, Log) - in 1.47.0 | open `examples/sweeps/mission_assumptions_decision.html`; *Present*; Sweeps ▸ Across ▸ *Decision page…* |
| Release 1.46.0 - TR9 + TR10 + LF1 (working assumptions, big tables open in the background) | **READY 2026-12-06 - the owner tags v1.46.0** (Log): version in every file, CITATION, CHANGELOG 1.46.0 with highlights, README (en + he), features, GUIDE (+ he), reports (+ he), command-line, limitations, validation | tag v1.46.0 (v1.45.0 first if not tagged yet) |
| TR11 - working assumptions from the most likely to the least (each assumption's values ordered; combinations, charts and tables follow) (owner, 2026-12-06) | DONE 2026-12-06 (Log) | open the example *three working assumptions* (it has an order) |
| TR12 - the Across report's charts interactive (hover, zoom, sets on / off; a big table too) (owner, 2026-12-06) | DONE 2026-12-06 (Log) | open an Across report's HTML |
| TR13 - the Sweeps charts (Points etc.): Y axis without numbers, the chart hard to see, also exported (owner, 2026-12-06) | DONE 2026-12-06 (Log) | Sweeps ▸ Charts: Points, Histogram, Box; Export PNG |
| TR10 - the goal at every value: a chart of what the optimized output gets in each value / combination (app + report part `level`) (owner, 2026-12-06) | DONE 2026-12-06 (Log) - part of 1.46.0 | open the example *three working assumptions* |
| TR9 - working assumptions: a Columns-step role, Across over every combination (or by index, any left out), each assumption alone wrong, a background job, the example *three working assumptions* (owner, 2026-12-06) | DONE 2026-12-06 (Log) | try it on his own table: mark the planned payload / wind as working assumptions |
| LF1 - big files: Sweeps opens a table as a job (bar + Cancel), columns described on several cores, the cache copy written after the table opens; LF2 the plan for the rest (ROADMAP) (owner, 2026-12-06: an 800 MB file) | DONE 2026-12-06 (Log); LF1b (Across + its report on millions of runs) DONE 2026-12-06; LF2 open | try Across and *Put in the report* on the 800 MB CSV again |
| Release 1.45.0 - TR7 + TR8 + RT1 (the report in one place, [[sweep NAME]], report templates) | **READY 2026-12-06 - the owner tags v1.45.0** (Log): version in every file, CITATION 2026-12-06, CHANGELOG 1.45.0 with highlights, README (en + he), features, GUIDE (+ he), reports (+ he), limitations, validation, pictures 23 25 26 30 41 | tag v1.45.0 |
| RT1 - report templates: full flight / test, Sweeps, both together - three ready reports and three examples (Help -> Examples -> Report templates) whose step keeps the template (owner, 2026-12-06) | DONE 2026-12-06 (Log) - part of 1.45.0 | keep the full template, open his next flight, pick it under Ready reports ★ |
| TR8 - one report of Recordings and several Sweeps tables: [[sweep NAME]], the report opens the last studies after a reload, putInReport pins the table's name (owner, 2026-12-06) | DONE 2026-12-06 (Log) - not released | a report with [[Drive]], [[sweep A]], [[sweep B]] on his own tables |
| TR7 - the Report in one place: the Sweeps Results' Report tab removed (the journal folded in Results' side panel); one openReport / closeReport that returns to the area it was opened from (owner, 2026-12-06) | DONE 2026-12-06 (Log) - not released | Sweeps ▸ Results: the side panel's *The journal*; Report in the top row from Sweeps and back |
| TR5 - the Report beside the areas (top row) and Across a column into it as editable text with live [[sweep across KEY]] parts; TR6 - the parameters on the parallel plots, every set in one plot to see robustness (owner, 2026-12-04) | DONE 2026-12-04 (Log) - part of 1.44.0 | Sweeps ▸ Across a column ▸ Put in the report; the example report's *Show: every set* |
| TR4 - the HTML report's parallel plots live: colour by any column or rank, sets shown, filter by dragging an axis; the axes named over every plot (owner, 2026-12-04) | DONE 2026-12-04 (Log) - part of 1.44.0 | open examples/sweeps/payload_transfer_report_he.html and drag along an axis |
| TR3 - Sweeps: Across a column - each set run by run (parallel plot, colour by rank or a column), the report's words editable (kept in the study and template), "Hold every condition", the example's report en + he (owner, 2026-12-04) | DONE 2026-12-04 (Log) - part of 1.44.0 (not tagged yet) | open examples/sweeps/payload_transfer_report_he.html; in the app *Colour by* and *The report's words* |
| TR2 - Sweeps: Across a column scenario by scenario - violins of the goal per value coloured by the value the set was chosen for, and of each condition against its limit (app + report + CLI parts) (owner, 2026-12-04) | DONE 2026-12-04 (Log) - part of 1.44.0 (not tagged yet) | open the example *one tuning at every payload*: the two new charts under the summary |
| Release 1.44.0 - TR1 + TR2 Sweeps across a column (owner, 2026-12-03: "advance the version if needed") | **READY 2026-12-04 - the owner tags v1.44.0** (Log): version in every file, CITATION 2026-12-04, CHANGELOG 1.44.0 with highlights, README (en + he), features, GUIDE (+ he), command-line, validation | tag v1.44.0 (1.43.0 untagged: tag it first or skip it) |
| TR1 - Sweeps: Across a column - the set chosen for one value at the others, the limiting condition, the loss, the robust choice, a configurable report (app, report document, CLI) and the example *one tuning at every payload* (owner, 2026-12-03) | DONE 2026-12-04 (Log) | try it on his own envelope table (a column of 3 values) |
| Release 1.43.0 - TB1 - TB8 (the top row, Confluence: the spot and the whole report, histogram, contours, the engine-map example, Sweeps Export…, IMU -> track: gyros and Add an object) | **READY 2026-12-02 - every check green (Log); the owner tags v1.43.0**: version in every file, CITATION, CHANGELOG 1.43.0 with highlights, README (en + he), features, guides (en + he), maps-and-3d, limitations, validation 32 / 32, pictures 01 09 42 59 | tag v1.43.0; try the whole report and a Sweeps study on his Confluence 10.2 |
| TB1 - TB2 - Refresh and Clear ▾ in the top bar, *Data* for the side panel, the Confluence spot explained, the whole report to Confluence (owner, 2026-12-02) | DONE 2026-12-02 (Log) | try *Send the whole report to Confluence* on his Confluence 10.2 |
| TB3 - TB5 - a histogram plot (Recordings), contourf X-Y-Z (Recordings and Sweeps), Sweeps *Export…* with a choice of what (owner, 2026-12-02) | DONE 2026-12-02 (Log) | try the contours on a real engine / flight table; TB5's Confluence on his Confluence 10.2 |
| Release 1.42.0 - IMU → track (INS1 - INS5) | **READY 2026-12-02 - every check green (Log); the owner tags v1.42.0**: version in every file, CITATION 2026-12-02, CHANGELOG 1.42.0 with highlights, README (en + he), features, limitations, maps-and-3d, validation 32 / 32 | tag v1.42.0; try IMU → track on a real IMU log (the noise defaults) |
| INS1 - INS5 - IMU → track, simulation data, stops, GPS outage, 6DOF, 15-state Kalman, comparing solutions, step and rate (owner, 2026-12-01/02) | DONE 2026-12-01 (Log) | try it on a real IMU log: the noise levels (`sigma_acc` 0.5, `sigma_gps` 2.5 m) are defaults, not fields yet |
| Completion round - every open item built or closed (the plan below) | DONE 2026-11-30 (completion session): items 1-16; build, quick_check, mkdocs --strict green; the whole e2e one file per process - 107 files, 587 passed, 3 failed: test_workflows::test_quick_open (UR20 had hidden the folder column of Ctrl+P - fixed, 28 / 28), test_sweeps_data_columns (load: 12 / 12 alone), test_report_doc's LaTeX test (no TeX here); validation page 29 / 29; pictures 48 50 55 56 58 | - |
| Release 1.41.0 - the review round R41 (UX-1..7, PERF-1..5, AUTO-1..6, COH-1..7, MKT-1..8; 1.40.1 folded in) | **READY 2026-12-01 - every check green (Log); the push session pushes, the owner tags v1.41.0**: version in every file, CITATION 2026-12-01, CHANGELOG 1.41.0, ROADMAP R41, docs (en + he), pictures (Sweeps scenes, 12, 50) | tag v1.41.0; MKT-5 status 5 vs 4 - Beta; GitHub topics and the social preview |
| Release 1.40.1 - the pip install fixes (PY15, PY15b, PY15c) | **READY - the owner tags v1.40.1** (2026-11-30): version in the five files + install.md, CITATION 2026-11-30, CHANGELOG 1.40.1 with its highlights, README (en + he) and limitations.md (which Python pip installs on), validation page 29 / 29; no picture changed (no UI change) | tag v1.40.1 (1.40.0 is on PyPI; the fixes reach pip only with this tag) |
| Release 1.40.0 - PF, UR1-UR23, the completion round (everything goes into 1.40.0) | **READY - the owner tags v1.40.0** (2026-11-30): version in the five files, CITATION date 2026-11-30, CHANGELOG 1.40.0 with its highlights, README (en + he), features, GUIDE (+ he), messages, reports (+ he), launcher (+ he), command-line, validation page, pictures | on the Windows package (not possible here): the splash in his language and theme with no dark-light flash; Back never returns to the splash; a file dropped from Explorer opens from its real path; after Task Manager's *End task* no SignalViewer.exe worker stays. Then he tags v1.40.0 |
| Releases 1.32.0 - 1.39.0 | READY / tagged (1.38.0 was never tagged - folded into 1.39.0) | tag what he wants published; nothing waits on it |
| UR, PF, CH, AU, CC, RW, UX1-UX5, MSG1-MSG10, LINK1, CLR1, CP1-CP7, HL1, RE1-RE4, FB1, WC5 | DONE (ROADMAP per item) | - |
| CH later: a timeout per link, anomalies the user names, the channel across a folder in Sweeps, a drifting clock | CLOSED 2026-11-30: not built - the 0.5 s timeout is the median-based late-reply rule (a timeout is a late reply), a range check on a field is a Checks limit on the decoded signal (the one way to judge a value), a folder of streams is CH4's *Compare with similar files*, a drift shows as CH9's clock shift | - |
| AU proposed: a derivative pair (pos / vel), units consistency, events from a state change, a periodic signal's frequency | CLOSED 2026-11-30: not built - units come from the files' own metadata (no rule to trust), a state change is already a lane of the overview strip and a stretch for conditions, a frequency is the FFT plot; the derivative pair would guess pairs from names - CC15's commanded / measured pairs keep that to names that say so | - |
| RW later: C2 (panel widths, the Inspector on the first cursors), C7, C9, C12-C19, "1 limits", the neighbours column, Hebrew time ranges | CLOSED 2026-11-30: the critic's list lived outside the repository (that session's /home/claude/review); the 1.38.0 round (CC0-CC23) took the review's open points up - "1 limit" and the neighbours "-" in CC19, the Inspector beside a page in UX5; nothing of it is known to be open | - |
| MSG4-MSG9 next: a field's bits from the byte menu, a checksum chosen by a click; MSG1: a command matched with its effect; MSG2: bit fields in the form, arrays (GSV), a CLI; LINK1: a session that re-listens, a hex view | CLOSED 2026-11-30: not built - a checksum is found by itself (7 schemes) and set in step 2's framing; bit fields and arrays are written in the structure file (the form keeps to the common case); the effect of a command is What changed? on the decoded signals; the CLI decodes through `export` of a recording made by a structure; a link re-listens from Live; the raw bytes are step 2's byte view | - |
| RE3 next: SyncTeX, syntax colours, the CLI's LaTeX report | CLOSED 2026-11-30: not built - each would add a dependency or a second editor; the preview PDF is beside the text | - |
| CP3 / CP4 / CP5 - Confluence macro, Send to Confluence, drag out of the window | DONE (tested against a stand-in of Confluence's REST API and in Chromium) | his Confluence 10.2: Settings → Confluence, Save and test, a plot's ⋯ → Send to Confluence; his administrator installs the macro if the HTML macro is off; drag a plot onto his desktop / Word / Outlook |
| SW2 (b) - Run again with recording | CLOSED 2026-11-30 (plan item 8): a recipe in docs/launcher.md | - |
| BR1 - the app as one process | DONE 2026-11-30 (plan item 6) | - |
| M34 FR9 - quick_check + a short e2e list in CI on every push | CLOSED (the owner: not now; CI stays manual, `[ci]`) | - |
| Stability on Windows with a GPU (Out of Memory, the 3D shader) | CLOSED 2026-11-30: nothing reproduces here (no GPU); safe graphics (`--safe-graphics`) is the fallback | if it happens again: `tools/measure_maps.py --gpu` on his PC and the log file |
| Films in Hebrew + a narration script; GitHub About texts | CLOSED 2026-11-30: the English training film is narrated; a Hebrew voice (Piper he_IL) not made - his choice | paste the About texts if he wants them on GitHub |
| Known gap - the 2D double-click on a map object has no e2e test | CLOSED: the 2D map is the 3D view from above since P4; test_globe3d double-clicks an object | - |
| Reports - open work (REPORTS.md "Open") | CLOSED 2026-11-30 (ROADMAP RE1.3-RE1.6, RE2.6, RE2.7 with their reasons; REPORTS.md "Open" says so) | his MiKTeX / TeX Live for a Hebrew LaTeX report (no bidi.sty here) |
| Load: the e2e under heavy parallel load times out now and then | CLOSED: only with 5 browsers on 4 cores; the suite one file per process is green | - |

## Next session - start here (handoff, 2026-12-08 late): N16 the guidance-navigation-control chain, end to end

The previous session handed over for context (owner: "if a new session is needed, hand over"). Done and pushed today:
the map pictures (711f0d7), N14 the trail under the timeline (f737bfb), N15 *What can it do?* (f302b9e), N16 step 1 -
text copy in the desktop window (1863d37, pywebview `text_select=True`). Started, not committed beyond the word list:
`backend/svcore/chain_names.json` (the chain's words - layers, loop kinds, sensors, mixer axes, speed weight; read by
the module below and the app, so the two cannot drift). The plan below was sent to the owner (Hebrew) and he added
three points (marked **owner +**). Work it as steps, each pushed (skill sv-flow).

### N16 - the owner's words (2026-12-08, Hebrew, translated)
"For the 6DOF, navigation, guidance, control, servo flow: sharpen what must be checked at each stage of the simulation,
what is worth checking, and build a template and a built-in recognition of recordings prepared for it - then the
recording guide explains what is needed. Navigation: sensors of different types, compared with the solutions in the
recording, with the IMU integrated to a track and back. Guidance has several loops: a lateral-acceleration loop (the
acceleration command against the measured acceleration, each axis), altitude, speed (PX4 / ArduPilot TECS spdweight
decides whether throttle and pitch hold the height or the speed), guidance loops that sink into angle commands, a
throttle loop. Control: attitude loops (Pixhawk: rate loops). Then the gains and the mixer, mixers of several types. The
app should offer an end-to-end solution with automatic built-in plots - the user only sets up his recording - and an
orderly end-to-end report with a table at the end: which part has errors or limitations. Modes change during the flight:
which loops are active changes with them. Any text in the app can be copied (done)." Then: **owner +** "each stage on its
own must be checked to be sound - and the path itself against the waypoints / the target"; **owner +** "the flight is
sound with no abnormal events - the 6DOF on its own"; **owner +** "a template for the aerodynamic coefficients, the moments
of inertia, the thrust model and the centre of gravity - and a check that they look physically right".

### What each stage checks (the plan sent to the owner; build exactly this unless he changes it)
Every loop is also checked **per mode** - a loop not in control in a mode is "not active" there, not an error (N6's
`poor_tracking(modes=...)` already says so).

| Stage | Recorded as (examples) | Checked |
|---|---|---|
| 6DOF on its own (**owner +**) | `6dof.lat/lon/alt`, `att.*`, `vel.*`, optional `alpha`, `beta`, `nz`, `p/q/r`, `mass` | no NaN / jumps / time gaps; angles, rates, load factor, alpha / beta, speed inside sane bounds (defaults, Settings); altitude not below the ground / start; energy (no climb without thrust); the events where any bound is passed |
| Model data (**owner +**) | a template / table: `aero.CL0, CLa, CD0, k, Cma, Cmq, Clp, Cnr, Cnb, Clb…`, `inertia.Ixx Iyy Izz Ixz`, `mass`, `cg.x/y/z`, `thrust` table (speed / throttle) | physical sense: mass, Ixx / Iyy / Izz > 0 and the triangle rule (Ixx + Iyy ≥ Izz …), Ixz small against them; CLa in 2..7 /rad, CD0 > 0, Cma < 0 (static stability), Cmq < 0, Clp < 0, Cnr < 0, Cnb > 0, Clb < 0 (dihedral); CG between its limits / ahead of the neutral point (static margin from Cma / CLa); thrust rising with throttle, falling with speed for a propeller. A table pass / doubtful / wrong with the reason. Also from a parameters file (.json / .csv / .m) |
| Sensors | `imu.acc_*/gyro_*`, `gps.*`, `baro.alt`, `mag.heading`, `airspeed.ias`, `radalt.agl`, `flow.*` | each against the truth and against each navigation solution: bias, noise, lag, rate (Hz) and gaps |
| Navigation | `ins.* / ekf.* / nav.*` (several solutions) | each against the truth (position, velocity, attitude - objcompare), solutions against each other, consistency (navcheck posvel / velimu / gyroatt = track → IMU), IMU → track (svcore/ins.py, aided by the GPS when there is one) against the solution |
| Guidance | `gdn.acc_y_cmd / acc_y`, `gdn.alt_cmd / alt`, `gdn.speed_cmd / speed`, `gdn.course_cmd / course`, `gdn.spd_weight` | each loop by kind (accel per axis, altitude, climb, speed, course, path, throttle): tracking, delay, overshoot, settling, saturation; spd_weight per mode (who holds height, who speed); **owner +** the path against the waypoints / target: the distance at each waypoint passage, cross-track error between waypoints, the miss distance to the target |
| Control | `ctrl.roll_cmd / roll`, `ctrl.p_cmd / p` | attitude loops and rate loops: the same checks |
| Servos | `act.elevator_cmd / elevator` | command against feedback: delay, rate limit, saturation |
| Mixer | inputs `mix.roll / pitch / yaw / thrust`, outputs `act.*` | the mixing matrix fitted from the data (least squares), its type guessed (quad X, +, hexa, elevon, V-tail, conventional, custom), the residual (R²) per output, outputs saturated |

### The design (decided, not built)
1. **`backend/svcore/chain.py`** (pure numpy, like autoevents.py): `plan(ids, objects)` - the chain from the names
   (chain_names.json): each command / response pair (`reportparts.setpoint_pairs`) gets a **kind** (its measured leaf, or
   a group word from `rate_groups` -> rate) and a **layer** (a group word of `layers` wins; else guidance kinds ->
   guidance, control kinds -> control, actuator -> actuators); unpaired actuator outputs; mixer inputs (a `mixer` group
   with `mixer_axes` leaves); the speed weight; sensors by `sensors` group words with their `sensor_quantities`; the
   objects (svcore/objects.detect: truth / navigation / receiver - GPS is a receiver object). `check(plan, read,
   is_state, modes, opts)` - per element its numbers (rp.tracking, rp.poor_tracking per mode, saturation share,
   rate limit, mixer fit, sensor bias / noise / lag / gaps, objcompare, navcheck, ins) and a **status**: ok / error /
   limit / not checked, the reason, and for "not checked" what to record. POST `/api/chain` in routes/analysis.py (as
   `/api/events/auto`); the mode: `app/reportparts.state_signals(store, [rid])[0]` with `store.labels`. pytest on
   synthetic series (each kind, each mixer type, the statuses) and on the example.
2. **The example** (make_automations_example.py): new parts - `sensors` (gps, baro, mag, airspeed with bias / noise),
   `loops` (gdn.acc_y_cmd / acc_y, alt, speed, course, spd_weight per mode), `rates` (ctrl.p_cmd / p …), `servos`
   (act.<x>_cmd + feedback, a rate limit), `mixer` (mix.roll / pitch / yaw / thrust -> a V-tail and ailerons, one surface
   saturating in the turn), `model` (a parameters file beside it, one coefficient with the wrong sign); faults for each
   stage; regenerate `examples/gnc_end_to_end` (N13) and `NamingPart` / `namingHeader` (naming.ts twin, found.test.ts).
3. **Report**: part `[[chain STAGE]]` (sixdof, model, sensors, navigation, guidance, control, actuators, mixer, table)
   in a new `app/reportparts_chain.py` (strings en + he in reportparts_base `S`), the library category, and a ready
   report **End to end** (reportReady.ts `ReadyId "chain"`, offered when >= 2 stages are found): a section per stage
   and the final table (stage, element, status, why, what to record). skill sv-report-part.
4. **In the app**: found.ts `endToEnd` builds its tabs from `/api/chain` (a tab per stage, loops grouped by kind, the
   mode lane over each, sensors against truth / nav in one plot per quantity, the mixer's outputs with their fit);
   `gncLayers` reads the layer words from chain_names.json (today GUIDANCE_WORDS in naming.ts - move it there).
5. **The guide** (Help ▸ Name your signals, namingGuide.ts -> docs/naming(.he).md with SV_WRITE_NAMING=1): a section
   "What to record at each stage and what the app checks" - the table above, en + he; the dialog's rows gain the new
   parts.
6. Then CHANGELOG, ROADMAP (N16), docs (features, maps-and-3d / reports), the e2e (test_maps_names_pairs, test_found,
   test_report_parts, a new test_chain), a picture of the end-to-end tabs and of the report's final table.

## Next round (owner, 2026-12-07, Hebrew, translated) - specs for a new session, not started

Read with the code; each is one task (sv-flow), small commits, pushed to main, checks as CLAUDE.md says.

- **TR17 - a big table: *Save the report…* must not fail.** DONE 2026-12-07 (Log, ROADMAP). Owner: "with a file too large, Save the report said it
  does not work - too many parameters or something". Found: `app/sweep_decision.py spec()` refused past `GRID_CELLS`
  250 000 set x case cells ("... too many for one page"); before TR16b that refusal stopped the save. Since TR16b the
  decision block is a live twin (`live_figure.live_html` swallows its failure: the picture and words stay), so the save
  should go through - **verify on a big table** (e.g. `examples/sweeps` generator scaled, or a 1-2 M-row table:
  `tools/make_big_sweep.py` if present, else write one) and make the page say why the live block is missing
  ("too many sets x cases for the live page: the words and table below are the decision"). Also check the Across
  limits users meet first (`MAX_COMBOS` 64, `MAX_COLUMNS` 6) and that their messages say what to do. Consider raising
  the cell cap by sending the grid without the "other outputs" stats past the cap (decide by measuring the page size).
- **TR18 - Compare: the differences report's top N and the change tolerance chosen by the user.** DONE 2026-12-07 (Log, ROADMAP). Today the ready
  item *Differences: top 12* inserts `[[differences | top 12]]` (`frontend/src/reportReady.ts`), and the part already
  reads `top N, small X%, large X%` (`backend/app/reportparts.py differences`, defaults small 2 %, large 10 %) - but
  only as typed text. Build: where the template / ready report is chosen (and the Compare panel's own *Add to report*
  if it has one), two fields - *how many signals* (default 12) and *a change counts from X %* (the `small` threshold:
  below it "the same"; `large` stays) - written into the part's options; Settings for the defaults (a choice made
  once); en + he; the docs' report parts page. Check what "the same" uses today (`rp.level`) so the tolerance means
  what the user expects (relative to the signal's range).
- **TR19 - operations on several signals at once.** DONE 2026-12-07 (Log, ROADMAP). Today *Create signals*: *Two signals* (difference, ratio, error
  between two), *Several* (mean, sum, largest), *Each of several* (one operation on each). Missing (owner): (a) pick
  2 signals -> a - b (check: is *Two signals* reachable from a selection of 2 in one step?); (b) pick N -> their
  magnitude sqrt(sum of squares) (a "Several" operation: magnitude / norm, RMS across); (c) **paired groups**: pick 3 as
  A and 3 as B (or the same names in two files / two prefixes) -> A_i - B_i for every pair at once, named by the pair,
  one group, one Undo - the pairing by order or by matching leaf names (`x`/`y`/`z`). Where: the Create-signals panel
  (sv-ui), the signal list's right-click on a selection, Ctrl+K; tests (Vitest for the pairing, e2e for the flow).
- **TR20 - the report carries its author: an organisation's logo and name.** DONE 2026-12-07 (Log, ROADMAP). Owner: "so the report is something
  people really use - let an organisation or a person add a logo that identifies them as the report's writer". Build:
  Settings -> *Reports*: logo (an image file, kept in the app's settings folder, PNG / SVG / JPG, size-limited),
  organisation, author (default the OS user name), an optional footer line ("Company confidential"); every report
  writer puts them in its header (HTML page, PDF, Word, Confluence) - the logo top-left (top-right in RTL), the
  author and date in the header line; a report template may carry its own (a team's template); off by default (an
  empty logo = today's header). Tests: backend (the header in HTML / PDF / Word), e2e (Settings -> logo -> the
  preview shows it). Docs (reports, GUIDE en + he), CHANGELOG.

- **TR21 - Split by a parameter: the options side by side, in the app and the report** DONE 2026-12-07 (Log, ROADMAP; the owner said yes to both) (owner, 2026-12-07, Hebrew:
  "Split by results - how is it seen in the report? Usually it is a parameter we hesitate to choose: we want the set
  of the other parameters that is best for one option and the set for another. Like a working assumption, but
  without 'what if we are wrong' - just another choice of a parameter"). Found: *Split results by this* exists only
  for a scenario (`hold`) column (`sweeps/split.ts splitColumn`); the report gets one text section (`swRepSplit`:
  "v: h of n sets hold · best b · set"), no chart. Proposal: one mechanism, not a third one - *Across a column* on a
  **parameter** becomes *Compare the options*: per value, the best set of the OTHER parameters (top N), its goal and
  each condition's margin side by side (one violin / bar per option, the limiting condition named), the price of
  each option against the best one; no "chosen for one, run at the others" (it has no meaning for a choice). The
  Split-by bar keeps working for a scenario and its report section becomes the same part (`[[sweep across …]]`
  parts: `options`). Waits for the owner's yes on the shape.
- **TR22 - the decision: choose wisely between the top sets, with a picture** DONE 2026-12-07 (Log, ROADMAP) (owner, 2026-12-07: "taking the best
  for the first case of each assumption can cost a lot if reality differs; the 2nd or 3rd best in one assumption may
  fall less in the other and be better overall - the report lets you pick out of N, maybe a visual chart to decide").
  Proposal: on the decision page (and as a report part) a **trade-off chart** - every candidate set (the top N of
  each case, and the robust ones) a point: x = how much it gives up in the planned (most likely) case against that
  case's best, y = the worst loss in the other cases (or a limit broken: drawn apart, red ring), size / colour = the
  likelihood-weighted loss (the order of TR11); the Pareto front drawn; hover = the set and its numbers; click =
  *Tune for* that set (the page's what-if shows its cost case by case). The words under it say the knee: "the 3rd
  best for payload 2 gives up 1.2 % there and loses at most 4 % elsewhere instead of 18 %". The numbers from the
  grid the page already carries (no new server work). Waits for the owner's yes.

- **TR23 - the Sweeps screen and its report for the general case: open on the answer** DONE 2026-12-07 - the owner: yes, yes and ★; plus three offers (greedy / compromise / safe) and nothing unnecessary (Log, ROADMAP) (owner, 2026-12-07, Hebrew:
  "think how the sweep screen and the report should be, for the general case and the most convenient display - here
  no assumption holds, but in other cases they do"). PROPOSAL - waits for the owner's yes and three choices.
  *Found:* Results ▸ Across a column is 10 sections, ~5,400 px (summary, the goal at every value, two violin charts, a
  parallel plot per set, the loss, the loss table, the margins, the sets, each value alone) - the engineer's detail
  first; the answer a manager needs (the recommendation, the decision needed, the trade-off, Tune for…) is only in the
  saved page / the Report (decision_view.js), drawn by a second implementation (React vs the page's JS vs matplotlib).
  *Principle:* every study opens on its answer, then why, then the detail - the same order in the app, the page, PDF
  and Word, drawn by one view. *Situations* (found by the app, not chosen by the user):
  A. no uncertainty (scenarios that must all hold): the best set, the next ones and what each gives up, what limits it;
  B. a parameter's options (TR21); C. working assumptions: C1 a setting holds in every case - the recommendation and the
  trade-off chart (TR22) as the main picture; C2 some cases have no setting / none holds everywhere - the decision
  needed and "what it would take" (each limit's needed value per case) as the main picture; C3 nothing holds anywhere -
  the closest settings and how far each limit must move.
  *Layout (app tab and report alike):* 1. the answer card (one sentence, the decision needed, its buttons); 2. the main
  picture of the situation; 3. Tune for… / each option: ONE chart that follows the selection (the goal and each limit,
  every run a dot) instead of four fixed ones; 4. all options at a glance (the loss table merged into it); 5. folded,
  for engineers: run by run (parallel), margins, each value alone, each assumption wrong, the sets.
  *How:* the app's tab shows the decision page's own view (decision_view.js, fed the grid) - one implementation for
  the app, the saved page and the Report; React keeps only the bar (column, order, combinations, save, put in the
  report); the matplotlib figures stay for PDF / Word in the same order; the report's part list becomes *short (the
  decision)* / *full (with the engineers' appendix)*.
  *Choices for the owner:* (1) the app's tab = the decision page's view (the React charts go) - yes / keep both;
  (2) the tab's name: *Across a column* -> *Decide* (*החלטה*); (3) in C1, recommend the trade-off's best trade (★) or
  keep today's rule (the safe setting when it costs <= 5 % in the planned case, else the plan's best).

## TR14 - the decision page (owner, 2026-12-07) - review and decisions

The owner: the Across / working-assumptions export says what happens at each assumption but does not help a manager
**decide**. A design session made a prototype (`TR14-decision-report/`: HANDOFF.md, a template, a filler, the example
on `examples/sweeps/mission_assumptions.csv` across `payload_kg` 2 → 1 → 3). Reviewed 2026-12-07 before coding:

**1. Is it right?** Yes for the manager: the question in one sentence → the recommendation in plain words, one line
per case (limits met / which limit is broken and by how much / no setting works and what it would need) → *Tune for…*
(one click shows the cost of being wrong) → all options at a glance → *For engineers* folded. Two additions so the
page ends in a decision and not in a chart: **(a)** a *Decision needed* line under the recommendation - the two (or
three) things the manager can say yes to, each with its price ("accept a 6.2 % tracking breach if payload is 3",
"loosen tracking to 4.21 and overshoot to 12.2 - then one setting fits 2 and 3"), the same line closes the Present
mode; **(b)** nothing domain-specific: every word comes from the study's column names and the words in en / he, so
the payload example is one instance of a template for any table (a title and the words can be set by the study,
like the Across report's `texts`). Definitions (HANDOFF "Definitions") kept as written, with two corrections of the
prototype's *implementation* (not of the definitions): *holds* is the backend's own (`evaluate.py`): a run with an
empty output fails its condition (the prototype took the worst over the values it had) and *every scenario ran*
counts the case's own scenario combinations (the prototype counted only the candidate sets'). A loss is
`(goal − best) / |best|`; with a best of 0 it is said as an absolute difference.

**2. Numbers (checked on `transfer()` and pandas, 2026-12-07)** - every one as in HANDOFF: payload 2 → 1 set holds,
70.88 (kp 1.4, kd 0.12, 60 Hz); payload 1 → none; payload 3 → 1 set, 82.05 (1.7, 0.12, 20 Hz); payload 1 alone:
tracking 4.357 → 4.36 (+8.9 %) → (1.1, 0.12, 60); one set for 2 and 3: tracking 4.208 → 4.21 (+5.2 %), overshoot
12.14 → 12.2 (+1.2 %) → (1.4, 0.12, 20), worst 81.11 (70.05 / 81.11), tracking margin 0.05 %; payload 3 the worst
energy for 24 of 24 sets; tuned for 2: tracking +6.2 % at 3, overshoot +44.4 % at 1. Tests keep them (TR14 pytest).

**3. Decisions on the known gaps**
- *Where it lives* - one computation, four doors: `svcore/sweep/decision.py` (the reference: the grid of set × case
  numbers taken from `transfer()`'s own answers, and the rules) → **(1)** the page: Sweeps ▸ Across a column ▸
  *Decision page…* (an HTML file, next to *Save the report…*), `/api/sweep/across` `format: "decision"`;
  **(2)** the CLI: `sweep-across --format decision --out x.html`; **(3)** the report document: a new part
  `[[sweep across decision]]` (and `decision` in the Across report's parts) - the recommendation, the decision
  needed and the options table as words and a table, so the page, **PDF and Word** carry it (the static parts; the
  violins are the existing `violins` / `constraints` parts); **(4)** the page itself prints (Ctrl+P: every section
  open, the bar hidden).
- *What-ifs in the browser vs "heavy work in the backend"* - accepted, as the Sweeps-table exception (owner
  2026-11-17): a saved page has no server. The default answer is the backend's (embedded; the page checks itself
  against it and says so); a what-if recomputes in the page **from the set × case grid** (one cell per parameter set
  and case: each column's least / largest / mean / P90 over the case's runs, every scenario ran, the conditions the
  page cannot edit as the backend's verdict) - small and exact, not from raw rows. The same rules are written twice
  (Python, JS) and a test runs both on the same what-ifs and compares (node).
- *MAX_EVERY* - the page does not use `every`. It carries every run one by one up to 100 000 runs (the violins'
  dots, leaving a scenario value out, the goal's statistic); past that, the grid (exact: every run counted in it)
  and, for the sets the page shows by default, each violin as height steps with their counts (density per pixel -
  no run left out, CLAUDE.md); a set picked by hand then shows its numbers, not its dots, and the page says why.
  Fast on a big table: the grid is one vectorised pass per case over the answers `transfer()` already made.
- *Conditions the page cannot edit* (`atLeast`, `only`, `in`, a per-set column) - carried as **fixed**: the
  backend's pass / fail per cell, listed "fixed (from the study)", not editable; `combine: "or"`, objectives / Pareto
  ranking and the robust tolerance (S06) change what *best* means - the page is refused with a clear message (save
  the Across report instead).
- *PDF / Word* - through the report document (above): `decision` part = words + table; no second PDF writer.
- *Present* - viewer.js Story (P10) is a timeline that plays a recording; its code does not fit slides, its
  conventions do: a *Present* button and `#present=1`, full screen, one section per slide (the 9 of HANDOFF), ← → /
  space / PgUp PgDn, Esc ends, a speaker line and "k / n" on a card like the Story's; slide 8 runs *Apply* live and
  ends with the decision needed. No new dependency, offline, en + he (RTL: arrows follow the reading direction).

**4. Build (TR14):** `svcore/sweep/decision.py` (+ `transfer()` keeps a compact `grid` for it, dropped by
`for_page`), `app/report_assets/decision.html` + `decision_core.js` (rules) + `decision_view.js` (drawing),
`app/sweep_decision.py` (words en + he, the page, the Markdown part), route / CLI / part / AcrossView button,
tests (pytest: numbers, default = `transfer()`, JS = Python; e2e `test_sweeps_decision.py`: open the saved page,
Tune for, Apply, Present, Hebrew), the example page `examples/sweeps/mission_assumptions_decision.html`, docs.

## Completion plan (owner, 2026-11-30: "every task closed - no open tasks; user experience is the most important")

Everything goes into 1.40.0 (not tagged yet). Each item: **build** (worth it for the user and testable here) or
**close** (written reason; what the owner would have to do, if anything). Order: what the user sees daily first.

| # | Item | Decision | Why | Effort | Status |
|---|---|---|---|---|---|
| 1 | UR19 Messages: *The channel* after the steps, folded until step 2 is done | build | the first thing on a stream page is the steps the user works through | S | DONE (StreamEditor: `details.ch-fold` after the steps; e2e test_channel, test_messages) |
| 2 | UR20 Ctrl+K: one *Confluence…* entry, the shortcut (not the category) in the right column, "Clear: the report" | build | the palette is the fast way in; four near-same entries and a category column slow the eye | S | DONE (CommandPalette `sub` list; e2e test_calm_screen, test_features) |
| 3 | UR21 Report editor toolbar: one *Insert ▾* menu with words instead of the glyphs ! ↧ ⇥ </> ∑ TeX | build | glyphs had to be guessed from tooltips | M | DONE (ReportScreen `rd-insert`; docs reports (+he); e2e test_report_parts; test_report_doc 4 / 5 - its LaTeX test needs a TeX, none here) |
| 4 | UR22 Settings: a filter field and a section list | build | a long dialog; a filter finds a choice by its name | M | DONE (SettingsDialog `.set-filter`; e2e test_settings + the 7 files that open Settings) |
| 5 | UR23 Start-up JS: only the active language's dictionary loaded (the other on a switch) | build | speed of the first screen (tools/browser_benchmark.py budget) | M | DONE (i18n/he/ chunk, `loadLang`; English start 1472 KB at `.app` here, the he chunk 292 KB out of it; the budget of 800 KB stays a MISS - React 206 KB + the app's own 442 KB + English 311 KB; Vitest, e2e test_splash, test_tour, the files with Hebrew) |
| 6 | BR1 one process (a run -> runs -> a sweep) in the README, the docs' home, the welcome groups | build (decided: yes) | it tells a new user what the app is for in one line; wording only | S | DONE (README en + he, docs home; the welcome screen kept as CC made it - its examples already lead from one recording to Sweeps, three more group headings would be clutter) |
| 7 | "copy as pandas code" (ROADMAP Later) | build | a signal's data in Python in one paste, for the simulation engineers | S | DONE (pandasCode.ts + Vitest; PlotView Save / export; e2e test_features -k pandas) |
| 8 | SW2 (b) *Run again with recording* | close, with a recipe in docs/launcher.md (+he) | already possible: the parameters template's `{{round_dir}}` / `{{run_id}}` give each re-run its recording path, the re-run list sends the round, Recordings / *Open n in Recordings* open them; the owner's chained rule (record when `overshoot > 8`) and the merged `statistic_<id>` files would be a second runner and a new file contract every simulation must follow - more to learn than the recipe | - | DONE (closed) |
| 9 | T37 CSV 20M rows first open | close | measured: 12.2 s against 11.5 s first, 0.06 s from the cache (docs/benchmark_20M_rows.md) | - | DONE (closed) |
| 10 | T40 MF4 | close | needs asammdf (LGPL, a large dependency); MF4 exports to CSV / Parquet / MAT, which open | - | DONE (closed; reasons in ROADMAP / Current state) |
| 11 | T43 signing, public benchmark | close | signing needs the owner's certificate; the benchmark is docs/performance.md | - | DONE (closed; reasons in ROADMAP / Current state) |
| 12 | Q120 / Q121, Q124-Q128, Q135-Q137 (old investigation notes) | close | done in later rounds or superseded (see ROADMAP per item) | - | DONE (closed; reasons in ROADMAP / Current state) |
| 13 | RE1.3-RE1.6, RE2.6, RE2.7 (report leftovers) | close | done in RE3 / RE4 / CP4 or superseded by the text editor (see ROADMAP) | - | DONE (closed; reasons in ROADMAP / Current state) |
| 14 | W13.3, F7, the 3D / exported-page items, M30 "Next", Sweeps leftovers (ROADMAP ~666) | close | impossible here (frame rate), superseded (CP5 drag out, HTML pages) or not worth it (see ROADMAP) | - | DONE (closed; reasons in ROADMAP / Current state) |
| 15 | TASKS rows: AU proposed checks, CH later, RW C2 C7 C9 C12-C19, owner-only rows | close | each with its reason in its row | - | DONE (closed; reasons in ROADMAP / Current state) |
| 16 | The round's end: build, quick_check, mkdocs, the whole e2e, release prep 1.40.0 | do | - | L | DONE (see Current state) |

## Open specs (REV, 2026-12-10) - what the review found too large for this round; each waits for the owner's go

- **OR - what is left of the outside review (2026-12-11), and what it proposes next.** OR-S1 … S8, S3b and the
  midnight half of S7b are built (ROADMAP OR). Left, each small: **OR-S2b** the axis of a clock-time file in time of
  day, and *Start each file at 0* offered when a clock-time file is opened beside one that starts at 0 (the shared
  timeline is then 1.7e9 s long; today the note points at *Time axis…* ▸ Offset); **OR-S4b** an actuator at its stop
  while the vehicle is disarmed / before its first movement is counted in "at its minimum 9.9 % of the time";
  **OR-S6b** the page's own statistics (the legend's, the Runs matrix) average a wrapping angle plainly - the report
  does not (`reportparts.wraps` / `circular_stats` are the one rule to use); **OR-S7c** a `Date` column joined to the
  clock time (the date is not read: two formats read 01/03 two ways), a file whose rows go back in time said and
  offered to split; an e2e for *The automatic check did not run* (`page.route('**/api/runs/*/health', …)`: checked by
  hand in the round, no test file).
- **OR-D - the design pass (1366 x 768 light en, dark he, 900 x 640), what was seen and not changed.** (1) On the map
  the labels sit on each other and on the track ("STABILIZE" over the path, "Copter" over its marker, an event's
  name across both) - labels need the collision pass the plots' notes have. (2) An event's name is written in every
  plot of the tab ("Vibration compensation OFF" three times side by side): once, on the active plot or in the strip.
  (3) The strip's flag markers pile into "(C(C(O)" where several are a few pixels apart: one marker with a count.
  (4) The trail row breaks its last control (*The rest faint*) onto a line of its own, left-aligned under nothing,
  when a side panel is open at 1366. (5) At 900 px with a panel open each plot is 130 px high and its legend takes
  half of it (REV-S4 covers it). (6) The Checks rail button has a mark for a log's errors only; the strip's chip
  says "3 to look at" but only when the strip is shown and the guide's line is closed - a mark on the button for
  warnings too (OR-N1).
- **OR-N - what the app does not do yet (the reviewer's view of what is missing; each needs the owner's yes).**
  The story the app tells today: *open any recording, see it, and get a judged report with no setup*. What a team
  needs after that first report is the second recording, and the tenth - the list below is about that.
  - **OR-N1 a verdict the moment a file opens.** A new file opens on an empty plot; what was found sits behind the
    Checks rail button, which has no mark when something was found (it has one for a log's errors). A count on the
    button, and *Automatic report* as the third chip beside the two suggested views.
  - **OR-N2 "not a problem" on a finding.** Each finding with *Not a problem here* / *Never for this signal*, kept in
    the names file beside the recording: the list gets shorter with use, and the report says how many were set aside.
    Without it a list of 14 warnings is read once and then ignored.
  - **OR-N3 against your own good runs.** Fixed thresholds know nothing about this rig. A baseline learned from
    recordings marked good (each signal's band in each state, each pair's usual error): "outside what your last 20
    runs did", as a profile next to the thresholds. The pieces exist (state means, compare, Sweeps' why).
  - **OR-N4 what changed since last time, by itself.** A file with the same signals as one opened before: one line
    when it opens - "against run_013: MotorTemp 6 °C higher in CRUISE, 2 new warnings" - and the comparison one click
    away. Today the user has to think of comparing.
  - **OR-N5 the history of a rig.** Every checked recording's verdict and key numbers kept in a small local table
    (a folder watched, or `check --auto` in CI appending a row): a trend page - which finding began when. The
    automatic check is a point; a team wants the line.
  - **OR-N6 units the app understands.** The unit in a name is shown but not used: rad against deg in a pair, m/s
    against km/h in a compare, mbar against bar in a limit are the user's to notice. Convert where both sides name
    a unit, say so where one does not.
  - **OR-N7 a finding you can hand over.** *Copy as an issue*: the finding's sentence, the plot of its moment, the
    file's name and time, the thresholds in force - as Markdown, for the tracker a team already uses.
  - **OR-N8 trust in the numbers of a big file.** docs/validation.md checks the mathematics; nothing shows, per
    report, that nothing was sampled. A line in the report's method section: samples read, samples used by each
    part, what was reduced for drawing only.
- **REV-S1 "Stretches together" in reports.** The app's occurrences view (each stretch where a condition held, lined up
  at its start) has no report part: `[[stretches CONDITION signal...]]` would draw them as the app does (one line per
  stretch, its start at 0, the mean and its band), with the count and the longest; PDF / Word through matplotlib, the
  HTML through viewer.js (a plot of several series on a relative time axis). Needs: the condition's stretches computed in
  the report (`svcore/conditions` already gives them), a new plot kind in `plot_data` / `draw_axes` / viewer.js, en / he.
- **REV-S2 a shared library of conditions.** Conditions live in the session (and travel in a layout template, by name).
  A library as *My places* has: Settings' folder `conditions/`, *Save to my conditions* / *Add from my conditions…* in the
  Conditions panel, export / import as a file; by signal name, so they hold on any file with the names. Needs: prefs
  storage + two routes (as `/api/report/library/*`), the panel's two buttons, en / he.
- **REV-S3 (B4) one place to correct what was guessed from names - GO (owner, 2026-12-11); parts 1-3 DONE (pairs, the
  Checks section, ignore / states; Log), sensor / truth roles, units, objects open.** Today the app guesses
  from signal names in at least seven places, each with its own fix or none: (1) a loop's command / response pairs
  (`reportparts.setpoint_pairs`, the chain, Checks, `[[tracking]]`) - no fix, a pair named otherwise is not checked;
  (2) the chain's roles: sensor / truth / navigation / model (`chain_names.json`) - no fix; (3) objects (position,
  attitude, origin; `object_names.json`) - *Advanced…* in Objects, kept in the session only; (4) units from `[deg]` /
  `[rad]` or the values - no fix but a formula; (5) state signals - no fix; (6) Sweeps roles and directions - fixed in
  Sweeps (the study file); (7) Compare's pairing by name - the tolerances file's `"as"`. Proposed: **a names file** -
  `<recording>.names.json` (or `names.json` in the folder, as the thresholds file), with Settings ▸ *My names* for the
  rules that hold for every file: `pairs` ([command, response, kind?]), `roles` (signal → sensor / truth / nav /
  state / ignore), `objects` (an object's position / attitude / origin signals, what *Advanced…* writes today),
  `units` (signal → unit) and `words` (prefixes / suffixes added to the tables: "my commands start `cmd_`, their
  responses `meas_`"). Every guesser reads its part first and guesses only the rest; what was taken from the file is
  marked *from the names file* where it is shown. One screen to see and fix it: **Checks ▸ What was found** - each
  guess in a row (pair, role, object, unit, state) with *Change…* / *Not this* / *Add a pair…*, written to the names
  file (Undo: the file is not workspace - the row's change is undone by *Undo* in that screen, as the thresholds'
  keep / remove); the report and the command line read the same file (`--names FILE`, as `--thresholds`). Sweeps keeps
  its study file (it is already the place); Compare's `"as"` stays and the names file's pairs feed it. Order: (1) the
  file and the readers (pairs, roles, units) with tests; (2) the Checks screen; (3) objects moved from the session's
  *Advanced…* into the file (the session's still read - old sessions open); (4) docs. Questions for the owner: one
  file per recording beside it (as thresholds), or rules in Settings only? Should *Advanced…* of Objects move into it?
- **REV-S4 (C1) small windows: charts and overlays that keep their size.** Found by the first-user pass at 900 px
  (he-dark): (a) a map plot in a 2x2 layout (~450 px) is mostly its own controls - the toolbar covers the vehicle chip,
  the layers button and the mode label, the attribution wraps over them (GeoChart overlays); (b) the Sweeps charts
  (Desk: histogram, box, matrix) and the Decide page's figures (AcrossView: violins, trade-off, parallel, margins) are
  SVGs of a fixed viewBox scaled to the card, so in a narrow card their text is 5-7 px; (c) a side panel + the Inspector
  at 900 px leave the plots ~200 px wide, nothing folds. Proposed: (a) below ~480 px the map's toolbar folds into one
  "⋯" button and the chips go under it; (b) the charts measure their width (one ResizeObserver hook) and draw at it,
  text at its own size; (c) under ~1000 px opening the Inspector folds the side panel (and the other way), with a
  hint. Each its own task; waits for the owner's go.

## Specs (open: EX - go, MS - go, FI - go after them; every other one below is built or closed - kept as the record of what the owner asked)

- **AR - automatic reports that answer by themselves (owner, 2026-12-10, Hebrew, translated: "so let's make automatic
  reports for recordings and for Sweeps. Make it something good, it is important").** Asked after: "are the reports
  generic, adapted by themselves to different flight logs?" - the automatic report is (its parts find what they need by
  the signals' names), but it opens on a table of contents and a list, with no answer; the examples' two-line answers
  (RP 7) are written by hand. Sweeps has no automatic report: `[[sweep]]` tells the answer to the question the user
  set (constraints, a goal) - with none set it has nothing to say. Findings (2026-12-10, `report --auto` on
  copter_flight.bin and uav_flight.csv): the top is Contents + What to look at, no verdict, no key numbers; the
  recording's section plots every signal one per plot (GPS.Lat and GPS.Lng as lines, the map shows them); a state
  alone is a line of codes; the map opens zoomed into part of the track.
  (1) DONE 2026-12-10 (Log: AR 1). **The answer, computed** - new part `[[answer]]` (after every other part, as `[[summary]]`): one sentence from
  what the parts found (problems / warnings and the largest of each, or "nothing out of the ordinary") and **At a
  glance**: the key numbers the parts know (duration, distance, highest, fastest, the mode most of the time, the
  requirements met, the check's problems) - each part gives its facts (`Part.fact`). In the automatic report, the
  ready reports and the templates in place of the top `[[toc]]`; the CLI's the same (`auto_text`, its twin readyText).
  (2) DONE 2026-12-10 (Log: AR 2-3), the latitude / longitude part; the copter's eight plots already group by family and unit, a state alone stays its labelled steps. **The recording's plots that read** - `[[overview]]`: no plot of a latitude / longitude when the map shows the
  track; a state alone as its band; the signals grouped by family (ATT.Roll / Pitch / Yaw) and unit.
  (3) DONE 2026-12-10 (Log: AR 2-3). **The map opens on the whole track** (the report's map page).
  (4) DONE 2026-12-10 (Log: AR 4). **Sweeps automatic** - `svcore/sweep/auto.py` + `[[sweep auto]]` (and `[[sweep]]` on a table with no question):
  the table at a glance (runs, parameters and their values, scenarios, results; missing / failed runs; the grid
  complete or not); per result what moves it (the share of its variance each parameter / scenario explains, the mean
  per value with its spread as a plot); failures (a 0/1 or text result: the rate, what sets the failed runs apart -
  `runs_why`); the sets that hold up across the scenarios (directions guessed by the names - error, time, overshoot,
  energy, crash: smaller is better - and said so; the best worst case, the Pareto front's size); what to try next (a
  best value at the edge of its range: widen it).
  (5) DONE (Log: AR 4). **CLI**: `signalviewer-cli report --auto --sweep table.csv` (with recordings too: one report of both).
  (6) DONE (Log: AR 4): *Automatic report* adds `[[sweep auto]]` per open table; *Sweeps* / *Recordings and Sweeps* keep `[[sweep]]`, which reads the table by itself while no goal is set. **App**: the ready reports (*Automatic*, *Sweeps*, *Recordings and Sweeps*) use (1) and (4).
  (7) DONE (Log: AR 4). An example (the drone tuning table's automatic report), docs, tests (each part: its numbers on a known table /
  recording; the answer's sentence; e2e the ready report in the app).
- **RP - reports that say it in a minute: the answer first, the details folded, a tab as its grid, the map as in the
  app, and a deck from the same report (owner, 2026-12-10, Hebrew, translated: "take the examples and examine what the
  goal of each automatic report is and whether it is really short and to the point. Exporting a map: some of the map's
  abilities in the app do not show in the HTML. When adding a tab, the plots should appear as in the tab itself, 2 by 2
  or 2 by 3. When examining a 6DOF end to end, an HTML that can expand or collapse: the 6DOF sound or not, then every
  relevant plot in a place that can expand for whoever wants to look; and so on - navigation and the sensors and the
  errors; then guidance, all the commands against the execution; then control - each with an optional expansion to
  focus on the main thing. If problems are found, one concentrated list with expansion and opening. And can examples of
  exporting to a presentation be supported, to give as a lecture. It must be focused." Then: "the goal is not only that
  the existing reports run fast, but to think how to specify them and how they should look, well and efficiently - as
  HTML and as a presentation for students, or a clear short presentation with the main points").*
  *What was seen (2026-12-10, the examples' reports made from the command line):* every report is one long page -
  7,400 to 13,400 px (8 - 15 screens), up to 3,600 words - with nothing folded (no `<details>` anywhere); the end-to-end
  report puts a 40-row verdict table before anything else; a plot's title is an `<h2>` inside an `<h3>` section (the
  outline breaks); a text state (`mode`) is drawn as a numeric line 0..5 on the value axis, in nearly the command's
  colour; the status mark ◐ is a glyph many fonts lack (a stray "‹"); a tab's plots are stacked one per row whatever
  its grid; the exported map lacks colour by value / state and its key, aim points, event marks, velocity arrows, the
  height profile; there is no deck at all (only Sweeps' decision page has *Present*).
  *The design - one document, three readings:* the **report** (HTML: the answer on the first screen, every section
  folded under a one-line status, opened by a click or a link from the problems list; Word / PDF / print: all open);
  the **short deck** (the answer, then one slide per section: its line and its key plot); the **lecture deck** (every
  section, its text as points, formulas, plots, the full paragraphs as speaker notes). Nothing is written twice: the
  decks are made from the same Markdown and parts.
  (1) DONE 2026-12-10 (Log: RP 1). **Plots read right** - a state signal in a report plot is a band of states (as the app's lane), not a numeric
  line; distinct colours for a signal and its command; a plot's title is a caption, not a heading; statuses as
  coloured badges (CSS), no glyph that a font may lack. [S]
  (2) DONE 2026-12-10 (Log: RP 2). **The answer first, the details folded** - in the HTML every `##` section is a `<details>`: its heading, a status
  badge (the worst of what its parts found: ✖ / ◐ / ✔) and its first sentence; closed, except the text before the first
  section (the answer); *Open all / Close all*; a link to a section (the TOC, the problems list) opens it; print, PDF,
  Word and LaTeX show everything open. [M]
  (3) DONE 2026-12-10 (Log: RP 3). **One concentrated problems list** - `[[summary]]`'s items link to the section / plot that found them and open
  it; *N more* unfolds in place (not "in the parts below"). [S]
  (4) DONE 2026-12-10 (Log: RP 4). **The chain report by stage** - `gncEndToEnd`: a strip of the seven stages with their status at the top (a click
  opens the stage); each stage a folded section - its verdict line, its rows of the verdict table, its plots (6-DOF;
  model; sensors and navigation with the errors; guidance - every command against its execution; control; actuators);
  the full 40-row table folded at the end. [M]
  (5) DONE 2026-12-10 (Log: RP 5). **A tab as its grid** - `[[Tab]]` keeps the tab's rows x cols and sizes (2 x 2, 2 x 3) in the HTML (one column on
  a narrow page or in print); Word / PDF two plots a row when the tab has two columns or more. [M]
  (6) DONE 2026-12-10 (Log: RP 6). **The map in the HTML as in the app** - colour by value / state with its key, aim points (waypoints, target),
  event marks, velocity arrows, the height profile; what cannot go (video, the cockpit view) said in one line. [M-L]
  (7) DONE 2026-12-10 (Log: RP 7). **The examples' reports at the bar** - each example's report: its goal in one sentence, its reader, what he must
  take away; cut to that (the first screen answers; the rest folded); a table of the 13 in docs/dev/REPORTS.md. [M]
  STARTED 2026-12-10 - findings so far (a new session continues): the 13 reports are written by their generators
  (`backend/svcore/example_data/make_*.py`, en + he; regenerate with the generator, never edit the .md by hand):
  flight_report (ardupilot), lecture_report (ballistics), pump_run_08 (bench), bridge_inspection, vehicle_report
  (can_bus), engine_dyno, mission_run_report (gnc_end_to_end), city_drive (gps_nmea), investigate, mission_report
  (report_demo), link_report (serial_link), sim_vs_flight, servo_step (simulation). 10 of 13 open with `[[toc]]`,
  which only repeats the folded sections (RP 2), so the first screen gives no answer. Each one's answer
  (Conclusion / The answer / What to do) is the LAST section, folded. Plan: per report, (a) drop the top `[[toc]]`;
  (b) a two-line answer before the first `##` (the goal in one sentence + the verdict, from its Conclusion) with
  `[[summary]]` where it fits; (c) the Conclusion stays at the end for reading in full, shortened when it repeats;
  (d) the lecture keeps its order (teaching) but opens with what students will learn; (e) the table in
  docs/dev/REPORTS.md: example, goal, reader, take-away, before / after (closed page height, first-screen answer yes / no).
  Tests that pin the reports' parts (test_gnc_example PARTS, test_example_reports*, reportReady.test) to update.
  Built as planned (a)-(e), with (c) kept as it was (each Conclusion stays the full reading; the answer is its two-line
  digest). The table: docs/dev/REPORTS.md *The examples' reports at the bar*.
  (8) DONE 2026-12-10 (Log: RP 8). **Decks** (python-pptx: the owner said yes, 2026-12-10) - *Export ▸ Presentation*: short (the answer + one slide per section) or lecture (every section,
  speaker notes); a self-contained HTML deck (offline, arrows, full screen, print = one slide a page) and PowerPoint
  (.pptx, editable - python-pptx, a new dependency: the owner decides); the ballistics lecture and the end-to-end
  example as the examples of each. [L]
  *Added by the owner the same day (Hebrew, translated): "the states in the report's plots - why not as in the app, a
  band by colours" (= item 1). "When a command is compared with its execution and the difference, the difference
  should have a y axis of its own on the right - it usually has other values. Can a concentrated states strip be set
  for a tab, where one can add another band and another by the different states that may exist - the general flight
  mode, the control mode, etc.? And can it be exported from tab to tab."*
  (9) DONE 2026-12-10 (Log: RP 9). **The difference on its own axis** - a plot of a command, its execution and their difference (the app's pair
  plots, the report's parts: tracking, chain) puts the difference on the right axis, in its own colour and unit. [S-M]
  (10) DONE 2026-12-10 (Log: RP 10). **A tab's states strip** - one strip for the tab (above its plots, on the tab's time axis) instead of a lane
  repeated in every plot: + adds a band (any state signal: flight mode, control mode, a condition), each band
  reordered / removed; *Copy the strip to…* another tab (or every tab); kept in sessions and templates (the tab's
  `sharedStates` stays the saved field: old files open with their lanes as the strip); the report draws the strip
  once above the tab's grid. [M]
  Order: 1, 9, 2, 3, 4, 5, 10, 7, 6, 8 - each pushed to main with its e2e.

- **FI - the first impression.** GO, after EX and MS (owner, 2026-12-09, asked "is some design needed to make the app
  modern, or is it good enough?"; the lead's answer after looking at the EX examples' screens in both languages and
  themes: the base design is good enough - no redesign; a short, focused polish of the first minute, and the wrong or
  misleading things the EX builders met. He: "add it as a spec, edit in whatever else comes to mind; it is important
  that the app makes a good impression in every aspect"). One item per commit, each with its e2e; what an item needs
  is said from what was seen, the code is to be read before building (CLAUDE.md "Before changing anything").
  *A. What the eye meets first:*
  (1) DONE 2026-12-10 (Log: FI 1). **The guide line is too long** - it wraps to two lines and reads as a paragraph. One short sentence (a length
  budget checked by a unit test over every demo string, en + he), the step count as dots, the button; the longer
  explanation moves to the step's tooltip / the example's docs page. [S]
  (2) DONE 2026-12-10 (Log: FI 2). **A map opens framed on its track** - a layout (and a template) with a map opens centred on the object's start,
  zoomed out: the track is small (the flight log) or partly out of view (the CAN drive). Fit the camera to the tracks
  once, when the template is applied and the user has not moved the camera. [S-M]
  (3) DONE 2026-12-10 (Log: FI 3). **A template keeps a plot's settings** - `svcore/templates.py resolve` and the frontend's save / apply drop
  `fftOrders`, `histBins`, `histNorm`, `contourLevels`, `specFmax`, `xlim`, `legend`: a prepared layout cannot show its
  spectrum's range, its histogram's bins or its order marks, and a user's saved template loses them silently.
  Optional fields, old templates unchanged. [M]
  (4) DONE 2026-12-10 (Log: FI 4). **Opening feels instant** - measure every example's time from the click to the first drawn tab (a perf test like
  test_perf_budget), say what is slow, and show progress at once (the tabs' skeleton while the files load) instead of
  an unchanged screen. A budget: 2 s on the reference machine. [M]
  (5) **The welcome screen and the pictures** - the six cards' pictures, the README's and the Gallery's are made again
  from the new examples (`tools/make_readme_media.py`); a card's picture is the example's first tab. [S, part of EX's end]
  (5b) DONE 2026-12-10 (Log: FI 5b). **Country borders and names on the 3D map (owner, 2026-12-09: "does the map show countries' borders? verify,
  or add such a map")** - checked by a read-only sub-agent with pictures: the flat 2D map draws them (GeoChart.tsx
  386-468: dashed borders from the bundled Natural Earth 1:50m `worldCountries.ts`, lazy-loaded, country and town
  names), but since P4 a Map plot is the 3D globe by default and Globe3D.tsx has no border layer - a user sees
  terrain, coasts and roads with no border and no name, online or offline, and the *Borders* switch of the map's
  picker (MapLayers.tsx 91-94) shows there and does nothing; docs/maps-and-3d.md 45-47 says otherwise. Build: the same
  data and the same switch - a client-drawn imagery layer on the globe (tiles drawn on a canvas by the stroke code
  moved from GeoChart into a helper in geoMap.ts; lies on the terrain, cheap without a GPU), names as labels by camera
  height, the colours as CSS variables for both themes (GeoChart's are hard-coded rgba), the hint text and the docs
  corrected; e2e beside test_offline_map's borders test, on the 3D map. FIRST of FI, right after EX lands. [M]
  (5c) **"Where it would land if it fell now" offers only two of a map's objects (owner, 2026-12-10: "I tried it on an
  example that puts many objects on the map and it offers only two objects to continue, not all")** - DONE 2026-12-10
  (Log: FI 5c). [S-M]
  *B. Things that look wrong (they cost trust more than any styling):*
  (6) DONE 2026-12-10 (Log: FI 6). ***Found in this file* claims a chain that is not there** - on the pump's bench run (Parquet: flow, pressure,
  current...) the line says "End to end: 2 stages of the chain (6-DOF -> sensors -> navigation -> guidance -> control
  -> actuators -> mixer)"; the same on the investigate runs. The end-to-end offer needs real evidence (at least a
  truth / navigation pair or a guidance stage), not two generic command / response pairs. [S-M]
  (7) DONE 2026-12-10 (Log: FI 7). **A DBC's multiplexer switch is judged as a signal** - Checks warns "Thermal.page oscillates at 2 Hz" on the CAN
  example: a false finding on every multiplexed message. The reader marks the switch; the automatic checks skip it. [S]
  (8) DONE 2026-12-10 (Log: FI 8). **Files with no common time are called "the same"** - `[[differences]]` (and Compare) on two files whose clocks
  do not overlap says "the same in every compared signal"; it must say there is no common time and offer Align. [S]
  (9) DONE 2026-12-10 (Log: FI 9). **A short burst is missed by the spike finder** - `svcore/overview.py scan()` finds a spike of 1-8 samples and
  misses one of 10-12 (0.2 s at 50 Hz): the per-sample 3-noise test drops a burst that does not reach the window's
  edges. Against the needle rule's spirit; a test with bursts of 1..25 samples. [M]
  (10) DONE 2026-12-10 (Log: FI 10). **Command / response pairs across groups** - `[[tracking]]` pairs `cmd` / response only inside one group:
  Simulink's `cmd.pos_cmd` / `plant.pos` and ArduPilot's `CTUN.DAlt` / `CTUN.Alt` are not paired, so the servo and the
  flight examples show tracking by plots, not by the part. Pair by the stem when the names say so (naming.md). [M]
  (11) DONE 2026-12-10 (Log: FI 11). **A state read where a measurement is meant** - a whole-number measurement with 12 levels or fewer (a
  temperature in whole degrees, an altitude in metres) is read as a state; the unit and the name should weigh in. [S-M]
  (12) DONE 2026-12-10 (Log: FI 12). **A scaled signal keeps the old unit on its axis** - a template's `scale` (knots -> km/h) leaves "kn" on the
  axis. [S]
  *C. Words and reach:*
  (13) DONE 2026-12-10 (Log: FI 13). **One Hebrew vocabulary** - the EX texts were written by several hands ("אות" / "סיגנל", "ספסל" / "עמדת ניסוי",
  "בייטים" / "בתים", "עלרוד" / "הגבהה"): one glossary in docs/dev (the app's own words), a pass over the example
  templates, reports, guide lines and docs; requirement names in a Hebrew report come from the checks file in English
  - a checks file may carry a name per language. [S-M]
  (14) DONE 2026-12-10 (Log: FI 14). **Keyboard and contrast pass on the new parts** - the guide line (focus on its button when a step arrives, Esc
  closes), the Help ▸ Examples groups (arrow keys, headings announced), the welcome cards (alt texts of the new six);
  the contrast of limit lines and state lanes in the light theme. [S]
  (15) DONE 2026-12-10 (Log: FI 15) **`[[messages]]` on a text stream** - a byte stream of NMEA-like text is "no repeating messages" in the report
  (only the panel decodes it); belongs with MS - listed here so it is not lost. Also from the builders, for MS: a
  decoding template (`.svdecode.json`) is picked up only from the library folder, not from beside the recording; a
  template cannot carry a message stream or a derived signal (the bench's efficiency, the dyno's envelope). [with MS]
  (16) DONE 2026-12-10 (Log: FI 16). **The README's map pictures on the satellite layer (owner, 2026-12-10: "in the maps example for the readme
  pictures, better use - at least there - the map with satellite so the map looks nice")** - the scenes with a map in
  `tools/make_readme_media.py` (05 28 31 44 46 54) choose the photo layer; they need the internet (made on his
  machine). [S]
  (17) DONE 2026-12-10 (Log: FI 17). **Pieces of trail left behind when the slider moves (owner, 2026-12-10: "I loaded examples on the map and moved
  the slider back and forth; sometimes disconnected pieces of trail stayed, drawn before. Can it be fixed?")** - the
  trail must be exactly the span for the time shown, whatever the order of the moves; e2e: scrub back and forth, the
  drawn trail's points all inside the span. [S-M]
  (18) DONE 2026-12-10 (Log: FI 18). **Signals at different rates in one CSV (owner, 2026-12-10: "is it a good idea to support this format of empty
  columns? if so, implement it; and show me an example of the file you do recommend")** - a column whose empty cells
  belong to other signals keeps only its own samples; a real dropout stays a gap; an example recorder written three
  ways with a README on how to record. The existing *Updates of the signal* (a rate or a 0 / 1 flag) stays. [S-M]
  *D. The two examples not yet at the bar:* CLOSED 2026-12-10 (Log: EX-b) - `gncEndToEnd` and `bridgeInspection`
  open on a prepared layout with a guide line and a written report, on the branch claude/ex-gnc-bridge-examples.
  Left for this round from them: the bridge's maps open framed on the whole area, not on the bridge (item: a map
  framed on its track), and the 32 point names overlap until zoomed in.
- **MS - Messages: what the examples do not reach and what the area lacks.** GO (owner, 2026-12-09, after reading
  the list below: "build the abilities - but it is important to keep it simple. Also let the user recognise structures
  of the time between packets, the time of a packet and so on, with histograms"). Simple means: each ability one
  plain choice in the guided panel's existing step, found by itself where it can be, no new screen. The timing wish:
  per message type the time between messages and a message's own duration shown as histograms where the user meets
  them (today `protocol._timing` makes `<msg>.timing.interval / duration / gap_before` signals and a histograms tab
  exists - make it reachable in one step from the panel and the example's guide, and say what the shape shows: the
  periods found (one rate, two rates, bursts), jitter, the gaps that are losses). Order: 1, 2, 4, the timing view,
  then 6, 3, 5, 7. Was: WAITING FOR THE OWNER (2026-12-09;
  he asked "should the messages example get more? is some ability missing?"; a read-only sub-agent checked the code).
  *Into the example (cheap, part of EX):* (1) `serial_link/sensor_uart.csv` + `sensor.svmsg.json` (footer framing, no
  length byte, xor8) is opened by no entry; (2) the bit fields and enum labels the structures have (`armed`, `auto`,
  `STATUS.mode`) are never shown or used in a condition; (3) every example's framing is found cleanly - add a link
  with another checksum (crc16modbus / fletcher16), u24 / f64 / ascii fields, so the click-a-byte repair is taught;
  (4) gpsNmea's guide ends before decoding `receiver_uart.csv`, serialLink opens `link_mixed.csv` (a direction
  column) and never uses it; (5) a decoding template (`.svdecode.json`) saved and met on a second file.
  *Into the app (abilities, by importance - the owner chooses; recommended first: 1, 2, 4):* (1) CRC / checksum by
  parameters (width 8 / 16 / 32, poly, init, reflect, xorout, byte order) and a `to` beside `from` - today seven fixed
  schemes (`bytestream.SCHEMES`), an unknown CRC reads as no checksum [M]; (2) byte unstuffing before framing (SLIP,
  HDLC 7E / 7D, COBS) - absent [M]; (3) a length field of 2 - 4 bytes in either order, a 2-byte message id, a layout
  chosen by a mode byte, arrays / repeated fields - today one byte each and a flat field list [L]; (4) search for a
  byte pattern in the whole stream and the frames as a table to export [M]; (5) definitions imported: a C struct, an
  ICD as CSV, MAVLink XML [S - M each]; (6) a field marked as the sequence counter (any width, wrap-aware) and as the
  device's time [M]; (7) `signalviewer-cli messages` for CI, pcap / pcapng and a raw .bin dump as input [M].
- **EX - the examples put in order.** WAITING FOR THE OWNER (2026-12-09). Inventory by a read-only sub-agent: 30
  entries in `EXAMPLE_SETS`; a guide line for 16 of them; a prepared layout + guide + report + docs page en + he (the
  bar the new `ballistics` sets, open kind "layout") for one. Overlaps: seven "look at / compare two runs", four "a
  model against its test", four report entries on two data sets, three byte-stream entries on one link.
  **The bar for every example kept:** opens on a prepared layout in the UI's language, a guide line of 2-3 steps, a
  report that comes with it, a section in the docs (en + he), names by docs/naming.md, a generator in `GENERATORS`.
  **Proposed list (21 from 30), in six menu groups:**
  1. *First look*: `flight` (takes `twoFlights` in as its compare step), `ardupilot`, `bench`.
  2. *Verify against requirements*: `servoStep` (the HDF5 `processPlant` leaves the menu; its file stays for tests).
  3. *A model against reality*: `simVsFlight`, `ballistics`, `bridgeInspection`, `gncEndToEnd` (takes `automations`
     in); `cruiseSimVsTest` leaves.
  4. *Find what went wrong*: `investigate`, `engineMap`.
  5. *Reports*: `reportDemo` (takes `reportFullTemplate` in: the report, then keep it as a template),
     `reportCombinedTemplate`.
  6. *Bytes and messages*: `serialLink` (takes `linkStructure` in), `channel`, `gpsNmea`.
  7. *Many runs (Sweeps)*: `sweepTable` (takes `reportSweepsTemplate` in), `sweepAssumptions` (takes `sweepAcross`
     in), `monteCarlo`, `folderOfFlights`, `commonGains`, `smartSweepDemo`.
  Leaving the menu: `twoFlights`, `car`, `processPlant`, `cruiseSimVsTest`, `automations`, `reportFullTemplate`,
  `reportSweepsTemplate`, `linkStructure`, `sweepAcross` - their files stay where tests use them (`uav_flight*.csv`,
  `run_01x.csv` are fixtures of dozens of tests). **To the bar first:** `bridgeInspection`, `gncEndToEnd`, `servoStep`,
  `simVsFlight`, the Sweeps entries (no guide line today). **Gaps, new examples to decide:** a vibration recording
  (spectrum / spectrogram), CAN + DBC, a live link. **Also:** one label style, one folder per example, the menu order
  = `EXAMPLE_SETS` order, the 9 MB of committed HTML reports under `examples/`.
  **Second proposal (owner, the same day: "a new list may be proposed - the aim is to gather the app's abilities and
  show them"): 17 examples, each a short story that gathers one area's abilities** - (1) *a flight log, start to
  finish* (ArduPilot .bin: map / 3D, modes, the trail, the attitude view, the health check, the automatic report; takes
  flight, twoFlights, ardupilot); (2) *a test bench* (Parquet pump: phases, requirements, formulas and new signals,
  events, report); (3) *a simulation against its requirements* (servo .mat, the HDF5 plant as its second file);
  (4) *a model against its flight* (simVsFlight: align, compare, tolerances, report; takes cruise); (5) *guidance,
  navigation and control end to end* (takes automations; the fall, the attitude view); (6) *an inspection mission*
  (bridge: site file, 3D model, Monte-Carlo); (7) *exterior ballistics (lecture)*; (8) *find what went wrong*
  (Investigate; ranked differences of several runs - takes car); (9) *an engine on a dyno* (new data: contours,
  histogram, and a vibration channel for spectrum / spectrogram / envelope; takes engineMap); (10) *a serial link, from
  bytes to signals* (takes linkStructure and channel); (11) *a GPS receiver's NMEA*; (12) *a CAN bus with its DBC*
  (new); (13) *a report and its template* (takes the three template entries; recordings + Sweeps as its last step);
  Sweeps: (14) *which settings hold* (decide), (15) *working assumptions* (Across, the decision page; takes
  sweepAcross), (16) *many runs / a folder of recordings* (takes monteCarlo and folderOfFlights), (17) *the smart
  sweep on your PC* (commonGains as its second study). Later: a live link. Welcome cards: 1, 2, 4, 8, 13, 15.
  Owner's answers so far: the HTML reports stay ("keep them and put them as exhibits on the GitHub page" - done:
  tools/mkdocs_hooks.py LIVE_REPORTS serves them under live/, Gallery ▸ *Reports to open*; one copy, in examples/).
  **Owner, later the same day: "map the app's abilities for a moment, propose which comprehensive examples are
  needed, and then do it" - GO, in a new session (this one's context is full).** So: (a) map the abilities (the
  capabilities list `frontend/src/capabilities.ts`, docs/features.md, CHANGELOG 1.45 - Next), (b) settle the list (the
  second proposal above is the starting point; the owner allowed a new list), write it here, (c) build in rounds with
  sub-agents, each example to the bar, the old entries leaving the menu as their replacement lands (files that tests
  use stay), (d) docs, pictures (`tools/make_readme_media.py`), the menu groups, labels in one style. The questions
  below are answered by default as: the list = the second proposal; new examples = the dyno with a vibration channel
  and CAN + DBC; welcome cards 1, 2, 4, 8, 13, 15; the old recordings keep their signal names.
  The serial-link example (10) takes the five additions of the MS spec below.
  **EX - the list built (settled 2026-12-09, the second proposal with its defaults; the owner the same day: "all the
  old examples are cleaned and renewed - new, orderly examples by the app's abilities, to show them precisely and in a
  modern way; fast, smooth, friendly, accessible"):** 17 entries, ids kept where an example lives on -
  `ardupilot` (a flight log start to finish; takes flight, twoFlights), `bench`, `servoStep` (processPlant its second
  file), `simVsFlight` (takes cruiseSimVsTest), `gncEndToEnd` (takes automations), `bridgeInspection`, `ballistics`,
  `investigate` (takes car), `engineMap` (new data: a vibration run), `serialLink` (takes linkStructure, channel; the
  five MS additions), `gpsNmea`, `canBus` (new), `reportDemo` (takes the three template entries), `sweepTable`,
  `sweepAssumptions` (takes sweepAcross), `folderOfFlights` (takes monteCarlo), `smartSweepDemo` (commonGains its
  second study). Welcome cards: ardupilot, bench, simVsFlight, investigate, reportDemo, sweepAssumptions. Every old
  entry leaves the menu; an old file no test or page reads is deleted, the fixtures of many tests (`uav_flight*.csv`,
  `run_01x.csv`...) stay as test data only. How it is built: the common brief every sub-agent got is the bar above +
  "never touch frontend/, never commit, see your example with `python tools/view_example.py <id> --out <dir>`"; each
  returns its files, a proposed guide line (en + he) and the e2e / pictures that depend on the old opening; the lead
  integrates the frontend (demoGuide.ts, exampleTasks.ts, Welcome.tsx, i18n), the tests, the pictures and the docs.
  **Questions:** (1) the list above - what to keep that leaves, what to drop that stays; (2) which new examples;
  (3) the six welcome cards - which six; (4) keep the committed HTML reports or make them on demand; (5) rename the
  old recordings' signals to the naming guide (costly: tests and pictures) or leave their names.

Nothing waits for the owner here since 2026-11-30: CH, AU, 1.38.0, the UX review, MSG1, MSG3, CLR1 built; SW2 (b)
closed with a recipe (docs/launcher.md); BR1 built (decided yes); Reports - see REPORTS.md.

- **CH - a communication channel: patterns, anomalies, compare files (owner, 2026-11-26, Hebrew, translated):**
  *"Say I have a recording of a communication channel. I want the app to recognise repeating patterns that are beyond
  the message content (header, checksum, a handshake process). There are TX and RX in the same signal with another
  signal that sets the direction; and there are separate TX and RX, for which I want an option to define that they are
  one general channel of request and reply. Then I want the app to show graphically whether there are anomalies, to
  count them, and to compare the result with similar files."* Building without waiting (owner's word).

  **1. Inventory (2026-11-26, read in the code and run on `examples/serial_link/link_tx_rx.csv` and `link_mixed.csv`):**

  | The owner asked | Today | Clicks | Gap |
  |---|---|---|---|
  | Header, length, type, checksum found by themselves | `bytestream.decode`: the 2-byte header, a length byte / a length per type / fixed, the type byte, 7 checksum schemes; the panel's row says `AA 55 · sum8 2 bad · 5 types`, step 2 colours each byte's role | 1 (open Messages) | - |
  | The handshake | `bytestream.exchange` / `_sessions`: the rare messages of both directions grouped; the first group opens the link, a later one is a reconnect | report only (*Add to the report*, 3-4 clicks) | not on the Messages page at all; its order never compared (a step missing or out of order goes unseen) |
  | TX and RX in one signal + a direction column | found by itself: two rows *byte TX* / *byte RX* of one stream; step 1 says which value is TX and which RX (MSG5) | 1 | - |
  | Separate TX and RX as one request / reply channel | found as **two unrelated streams** (*tx_byte*, *rx_byte*); *Add a stream → TX and RX* (form: kind, two selects, Add) makes the pair, kept in the session only when *Plot the messages* / *Make the recording* is pressed | 5-6 | nothing says the two look like one link; the pair is lost if the user stops before step 4 |
  | Requests and replies, latency, unanswered, retries | `exchange`: pairs by an echoed byte or the next reply; mean / 95 % / max latency; unanswered, retries, orphans | report text; *Plot the messages* adds a *Reply latency* plot | not on the page; a late reply (a latency outlier) is not called one |
  | Anomalies shown graphically and counted | counted in the report's text and highlights: checksum errors, resyncs, gaps (> 5 × the median interval), unanswered, retries, reconnects; *Plot the messages* plots checksum good / interval per message | report: 3-4; plots: 2 | **no one picture of the anomalies over time, no count per kind in one place**; not found at all: a frame of a wrong length for its type, an unknown (rare, unexplained) type, a counter / sequence byte that skips or repeats, a type that stops (a rate drop), a handshake out of order |
  | Compare with similar files | `[[messages]]` over several files writes each file's sections one after the other | report: 4+ | **no table of the same channel across files** (a row per file, the differences marked) |

  **2. The plan (one coherent change per commit):**
  - **CH1 - one channel in one step.** The Messages list: two streams of one file, one TX-like and one RX-like (names;
    else two streams whose messages answer each other), not yet one definition -> a line *tx_byte and rx_byte look like
    the two directions of one link · Make one channel*. One click keeps the pair in the session (`ws.messageStreams`,
    carries "pair", one Undo) and opens it; *Add a stream → TX and RX* keeps it at once too (not only at step 4).
  - **CH2 - the anomaly finder** `backend/svcore/channel.py` (pure, on every message): per direction - bad checksum,
    broken frame (a resync: bytes lost between headers), wrong length for the type, unknown type (rare: <= 2 and not in
    the handshake), a counter that skips or repeats (a payload byte that steps by 1 in >= 90 % of a type's messages),
    a gap (a periodic type silent > 3 × its period); both ways - unanswered, a retry, a late reply (latency over the
    median + 6 × the MAD and over 2 × the median), a reconnect, a handshake whose steps differ from the first one.
    Each anomaly: kind, time, direction, type, a short detail; counts per kind. Route `POST /api/messages/channel`.
  - **CH3 - on screen.** The stream on the Messages page gets a *Channel* block above the four steps: what was found
    beyond the content (header, length, type, checksum, the handshake's steps, request -> reply pairs with latency) and
    *Anomalies*: a chip per kind with its count, and a time strip - one lane per kind, every anomaly counted (several
    in one pixel: a taller mark and the number in its tooltip); a click on a mark (or a chip's next ›) puts the cursor
    there on the plots (`goToTime`). *Plot the messages* adds an *Anomalies* plot: the count so far per direction (op
    `messages`, what `anomalies`: a step at each one) so they line up with the data on the timeline.
  - **CH4 - compare files.** In the Channel block, *Compare with similar files*: the other open files that have the
    same signals get the same definition; one table, a row per file, a column per kind, a cell that differs from this
    file's marked (more / fewer). The report: `[[messages]]` gets the anomaly counts per stream, and with several files a
    table of the files (the same rows) - one way: the panel and the report read the same `channel.py`.
  - **CH5 - an example** (`examples/channel/`, generator `make_channel.py`): two recordings of the same link (TX and RX
    in separate signals), every anomaly kind injected, the second with different counts; Help -> Examples.
  - **CH6 - docs** (`docs/messages.md`, GUIDE + GUIDE.he), Vitest / pytest for every detector, e2e
    `tests/e2e/test_channel.py` (one channel, the anomalies, the files compared), CHANGELOG Next.

  **3. Round 2 (owner, 2026-11-27, Hebrew, translated):** *"Note: anomaly checks are needed inside one file by itself
  too. Also an option to check the handshake and the anomalies between a TX / RX pair. An option to define a signal as
  TX and another, even from another file, as RX. Besides these anomalies, a comparison with other similar files -
  whether there are anomalies between them - with graphical indications, and on the whole automatically. Continue
  from the current state up to a stable release. Think what else could help here automatically."* The plan:
  - **CH7 - one file by itself:** every stream in the Messages list shows its anomaly count (and the kinds) at once,
    without opening it - the list reads `channel.anomalies` per stream.
  - **CH8 - TX in one file, RX in another:** *Add a stream → TX and RX* takes the two from any open files (said with
    each file's name); the app also offers a channel by itself when two streams **answer each other** (a request ->
    reply found), not only by their names - in one file or across files whose times overlap.
  - **CH9 - two clocks:** TX and RX from two loggers: when the replies sit at a steady shift from their requests (an
    echoed id gives the pairs), the channel says how far apart the clocks look and one click moves RX's file by it
    (the file's own time offset - one Undo); without it, every request would read as unanswered.
  - **CH10 - the files compared by themselves, with pictures:** with similar files open the comparison runs by
    itself: a row per file with a bar per count, a small strip of each file's anomalies over its time, the file that
    stands out against the others marked (a count far above the others' median), and what differs in the patterns
    themselves (a type only one file has, a rate or a reply time that changed, another header / checksum). The report
    the same.
  - **CH12 (owner, same day: "sometimes the signals are a sniffer's ... if the pattern carries on despite the
    anomaly it is probably the sniffer's bug")** - each anomaly's cause: the link's / likely the capture's / no effect
    seen, from how the link behaved around it (only positive proof makes it the capture's). Built.
  - **CH11 - docs, tests;** then **release 1.39.0** prepared (AU + CH; 1.38.0 stays as prepared - not tagged yet).
- **AU - automatic finds made visible (owner, 2026-11-26, Hebrew, translated):** *"Plotting the command against
  the actual by words like des, cmd, command lets the user plot automatically - but it is found only through Ctrl+P and
  a search; the user cannot guess it exists. More automations like these; objects on the map by lat / long; comparing
  objects (position, velocity and angle errors). Make them accessible, add more, and suggest to the user what to
  record - e.g. a physical position (6dof.lat, physics.lat) and a navigation system of the same platform can be
  compared, so he knows it is worth producing such variables."* Building without waiting (owner's word).

  **1. Inventory (2026-11-26, read in the code):**

  | Automation | What it recognises (the exact rule) | Where it is offered today | How hidden |
  |---|---|---|---|
  | Command and response | `desired.ts` `actualNames` / `setpointPairs`: a leaf with a setpoint word as prefix / suffix (`_ - .` or camel case): commanded, reference, setpoint, command, desired, demand, target, des, dem, cmd, tgt, ref, set, sp (`roll_cmd`/`roll`, `DesRoll`/`Roll`, `RDes`/`R`, `hdem`/`h`, PX4 `x_setpoint.x`/`x.x`); same file. Python twin `svcore/reportparts.py setpoint_pairs` | palette *Plot commanded / measured pairs*; the file's right-click menu (always, even with none); the template chip *Command and response* (empty plot / file panel strip, one of three chips); Checks *Any data* tracking metrics; report `[[tracking]]`; the setpoint is drawn dashed by itself | the user must know the palette word or right-click a file; the chip competes with two others |
  | Objects on the map | `objectDetect.ts` (+ `svcore/objects.py`, one table `object_names.json`): a prefix with lat + lon (aliases), or N/E/D, E/N/U, ECEF x/y/z in metres; attitude roll/pitch/yaw or a quaternion under it or a sub-group; class by a whole prefix segment (truth: phys truth true sim model plant dyn; navigation: nav ins ekf ahrs est kf filter fusion; receiver: gps gnss ...); well-known flight-log groups | the file panel's line *N objects found · Add all · Choose… · Why?* (ObjectSuggestBar); a map's *+ Add object*; the *Position on the map* chip | visible - the model for the rest |
  | Compare objects (truth vs navigation: position / velocity / attitude errors) | `relation.ts defaultPair` (primary truth, secondary navigation); `CompareObjectsDialog` (`makeComparison`, `svcore/objcompare.py`); report `[[navigation]]` (`guess_reference`) | only AFTER objects are on a map: a one-time *Compare objects…* line in the file panel right after adding, the map's relation box (bar menu), an object chip's right-click, the palette | **lost in practice**: nothing says it exists before a map is made; the offer goes when closed |
  | State / mode bands | a signal with text values (`labels`) is a lane by itself | Quick look puts two as lanes; a signal's menu *Show as a state* | nothing says a file has modes |
  | Actuator effort and saturation | `templates.ts EFFORT`: u, u1, `*_u`, effort, actuat, motor, servo, valve, throttle, pwm, duty, torque, rc_out | template library / a chip when it ranks; Checks' saturation flags | library only |
  | Many runs as an envelope | ≥3 open files sharing a signal name | template library | library only |
  | Compare open files | ≥2 files | a chip; the start card (files opened together) | visible |
  | Byte streams | byte columns `byte_0..`, `b[0]`, `data0` (AddStream); a 0..255 signal (`svcore/bytestream.py`) | the Messages panel (rail), a signal's menu *Decode messages* | the user must open Messages |
  | Health / Any-data checks | `svcore/health.py` (flight-log rules), `svcore/autocheck.py` (steps, oscillation, non-finite, pairs) | Checks page; the start card's three findings | visible after opening |
  | What changed?, Find similar, sim vs flight alignment, Compare's similarity | structure-free (any signal) | Investigate, a span's menu, file menu *Align…*, Compare | not name-driven - out of scope here |

  **2. One mechanism - the *Found in this file* line (AU1).** `frontend/src/found.ts` (pure, unit-tested): one list of
  detectors, each `{id, n, why: matched names, run()}`; `FoundBar.tsx` takes the place of ObjectSuggestBar in the file
  panel (the same slot, one quiet line): *"Found in uav.csv: 4 command / response pairs · 2 objects with a position ·
  truth and navigation → errors · 2 mode signals · 3 sensors in two copies  [Why?] [×]"* - every chip one click;
  *Why?* unfolds the matched signal names per find and a link *Which names does the app recognise?*; × remembered per
  file name (Settings-like local memory; a file dismissed stays quiet next time). The file's right-click menu gets one
  submenu *Found in this file ▸* with the same items (the lone *Plot commanded / measured pairs* item moves in it);
  the palette lists the same finds (group *Found*). The objects' *Add all / Choose…* and the compare offer stay in the
  line (one line, not two). No new button elsewhere.

  **3. Truth vs navigation (AU2).** `platformPairs` in found.ts: candidates of class truth and navigation of the same
  platform - their prefixes equal once the class segment is taken out (`uav1.truth` / `uav1.nav`, `6dof` / `ins` in a
  file with one of each). New truth words `6dof`, `physics`, `groundtruth`; navigation `navigation`, `estimate`
  (`object_names.json`, Python reads the same table). One click: both objects on a map (added when missing), the truth
  the reference, the navigation the compared one, *Compare objects…* opened on them (position, velocity, attitude
  errors, the statistics).

  **4. More finds (AU3)** - built: *sensors in several copies* (`IMU[0].AccX` / `IMU[1].AccX`, `imu1.ax` / `imu2.ax`:
  the same field under a group that differs only by its number) → a tab, one plot per field with every copy, so a
  disagreeing sensor shows; *mode signals* → lanes on the tab; *effort / actuators* → the existing template;
  *several runs* (≥3) → the envelope template; *byte columns* → Messages. Proposed for later (not built now): a
  derivative pair (pos / vel) check, units consistency, events from a state change as marks, a periodic signal's
  frequency.

  **5. *Name your signals* (AU4).** Help → *Name your signals* (and every *Why?*): a page listing each find, the names
  it recognises with examples (`pos_cmd` / `pos`, `DesRoll` / `Roll`; `truth.lat` / `nav.lat`, `6dof.lat` /
  `ins.lat`; `imu[0].ax` / `imu[1].ax`; a text column `mode`), a CSV header to copy, and *Open the example*: a new
  example `examples/automations/platform_run.csv` (generator `svcore/example_data/make_automations_example.py`) that
  triggers every find. Docs: `docs/naming.md` (+ `naming.he.md`), GUIDE + GUIDE.he, features.

  **6. Tests (AU5):** Vitest for every name rule (found.test.ts), backend test for the new class words and the
  example, e2e `tests/e2e/test_found.py` (open the example → the line shows the finds → each click ends in its state:
  a pairs tab, objects on a map, the compare dialog on truth vs ins, lanes, a copies tab; × remembered).

- **1.38.0 - calm, clear, any data (owner, 2026-11-26)** - the plan below; approved by the owner ("yes, start").
  Owner, 2026-11-26: (1) the app looks light and flowing, it is clear where each thing is done, not overloaded;
  (2) not an ArduPilot app - decoding, viewing, automatic research and reports for simulation and test data of any
  kind; ArduPilot is one example; (3) one finished version, nothing left for a later one.

  Who does what: a session WITHOUT push starts the round on a local branch from main and hands over ONE patch with all
  commits since main (skill sv-patch; checked with `git am` on a fresh clone). The owner gives it to a session WITH
  push, which applies it on main, continues from TASKS.md "Current state" and pushes (prompt-1.38.0-calm.md).

  Commit 0 (done): the judge's JR1 (formula 500 -> readable 400) and JR2 (test_file_browser_edit END state),
  cherry-picked from `judge/release-1.37.1`, without its 1.37.1 bump.

  ## Phase 1 - audit and spec (no code; the owner sees it once)
  1. Screenshots of every screen (welcome, a recording with plots + Inspector, Checks, Compare, Investigate / What
     changed?, Messages, Report, Sweeps' 5 steps, Live, Settings, palette) - dark / light, en / he - /tmp/audit/before.
  2. "Where is each thing": every action -> every place it appears; duplicates marked.
  3. Load count per screen: visible controls, always-on instruction lines, empty-state paragraphs.
  4. **ArduPilot-centrism audit**: every place the app assumes a flight / a drone / ArduPilot outside a profile:
     - welcome: FEATURED starts with `ardupilot`; 4 of 6 featured cards are flights; examples/ is mostly UAV
       (copter_flight.bin, uav_flight*.csv, folder_of_flights, sim_vs_flight, drones, sweeps/drone_tuning);
     - Checks: the automatic health check (svcore/health.py) is ArduPilot rules (VIBE, BATT_*, EKF, GPS); the
       Checks panel's sub-tabs (Events, Parameters, Instruments, Hardware) are log-specific;
     - words in the generic UI: flight, mission, flown, drone, mode band;
     - report templates and the What-to-look-at wording; the docs' and README's order and pictures.
  5. **Capability audit for generic research** - try each with a non-flight file and write what is missing:
     - formats: MATLAB / Simulink `.mat` (timeseries, Simulink.SimulationData.Dataset / logsout, structs with
       time), HDF5 groups, Parquet, CSV with several time columns, units and descriptions read from the file;
     - a batch of simulation runs (Monte Carlo / a parameter grid) as a folder: one table of results per run;
     - requirements: a generic requirements / checks file (limits, settling time, overshoot, rise time, steady-state
       error, rate limits, "within X of the reference", "A before B") evaluated on every run, with a verdict per run
       and per requirement;
     - automatic research with no rules written: generic flags on any signal (stuck / flat, saturation at a constant,
       spikes, NaN / gaps, time steps, oscillation, drift, a step and its response metrics) - the "health check" for
       any data;
     - comparison of a simulation with a test / reference run, and of a run with a baseline (tolerance bands);
     - the report: a generic "simulation / test verification" template (requirements table, pass / fail per run,
       the plots that show each failure, reproduction info), en + he, HTML / Word / PDF / LaTeX as today;
     - headless: the CLI runs load -> checks -> report on a file or a folder (for CI of the user's own simulations);
       a Python entry point for the same.
  6. The spec: per screen before -> after; per capability what exists / what is added. Shown to the owner ONCE in
     Hebrew (pictures, the table of duplicates, the change list); his answers go into TASKS.md "Open specs".
     Ask him in the same message: CI on every push to main (I5, "not now" before) - yes / no.

  Starting points seen in the 1.37.0 pictures (verify, do not take as given):
  - TopBar ~15 controls -> about 8, grouped; theme and language into Settings (+ palette); Save / Download labelled
    or under one *File ▾*.
  - The always-on hint line above the plots -> tooltip / tour / Help.
  - Long empty-state paragraphs (Inspector Notes, "Select a signal...", Checks "No limits set...") -> one line + "how?";
    the Inspector closed when there is nothing to show.
  - The floating Note / Find similar / What changed? bar over a plot -> one place (the plot's ⋯ or context menu).
  - Sweeps: three navigation layers and two "See the results" -> the step cards + one Next; paragraphs -> one line + "?".
  - Checks: six sub-tabs -> at most 3-4; the verdict first; log-only tabs only when the file is a log.
  - Rail vs the Recordings / Sweeps switch: make "mode" vs "panel" obvious; tooltips say what each is for; a disabled
    entry says why.
  - Visual weight: one spacing scale, fewer boxes / outlines, one primary button per screen, muted secondary text,
    the mode band once; small targets (×, close tab, drag handle) at least 24 px.

  ## Phase 2 - build (one coherent change per commit; CHANGELOG / ROADMAP "CC" / TASKS in the same commit)
  A. Calm and clear: the approved screen changes, screen by screen, e2e that click moved controls updated, GUIDE /
     GUIDE.he / features updated.
  B. Any data:
     1. Profiles: the ArduPilot health check becomes one profile (chosen automatically for ArduPilot / PX4 logs);
        a generic profile (the flags of Phase 1.5) runs on every file; a profile is a file (JSON) a user can write.
     2. Requirements: extend checks.json into a generic requirements file (the metrics of Phase 1.5; backward
        compatible); a verdict per run / per requirement in Checks, Sweeps and the report.
     3. Batches: a folder of simulation runs -> results table -> Sweeps / Checks (reuse folder_of_flights' mechanism,
        named generically).
     4. Formats: whatever Phase 1.5 found missing (Simulink Dataset / logsout, units / descriptions from the file).
     5. The report: a generic verification template; flight wording only in the flight template.
     6. Headless: CLI (and a Python call) load -> checks -> report on a file or folder, exit code = verdict.
     7. Examples (made by tools, like make_drone.py; small files): a Simulink-like `.mat` control loop (step
        response vs requirements), a vehicle / process simulation in HDF5, a Monte-Carlo folder with a requirements
        file, a simulation against its test run (non-flight), a bench test (exists: bench). The welcome screen
        groups examples by task (look, compare, find what went wrong, verify against requirements, sweep, report),
        generic first; ArduPilot / PX4 under "Flight logs".
     8. Words: generic terms in the chrome (run, recording, signal, mode/state); flight words only in profiles,
        templates and examples. README / docs reordered: generic first, flight logs as one section.
  C. Technical leftovers: oxlint baseline in quick_check + CI (171 warnings today; fix no-loss-of-precision
     chartUtil.test.ts:49 and globals mapLayers.ts:38); "1 limits" singulars; "neighbours hold" "–" with no goal;
     Hebrew time ranges in the health check; Compare's unit on the difference plot + noise note; a new derived
     signal's name shortened (formula in the tooltip); loaders' print() -> logging; C2 (panel widths, the Inspector on
     the first cursors); C7, C9, C12-C19 only if /home/claude/review exists - otherwise noted and skipped.
  D. Refactoring (behaviour unchanged, after the UI work on each file): the csv_loader <-> bin_loader cycle (shared
     module, re-exports kept); bin_loader.py split; Globe3D / TimeChart / GeoChart split into hooks + helpers; the
     bundle (vendor chunks for react / uplot, lazy GeoChart and rare panels; no chunk over 500 kB).
  Not in scope: N5 (window under 930 px, documented).

  ## Phase 3 - verify against the goal
  Screenshots again (/tmp/audit/after) and the load count again; every action in one place; a separate agent that has
  not seen the work gets the app and tasks ("open a Simulink result and check it against its requirements", "compare
  two runs", "find what went wrong", "make a report", "change the language", "start a sweep") and says where it would
  click first - what it cannot find in one try is fixed. Before / after shown to the owner.

  ## Phase 4 - release 1.38.0
  CLAUDE.md "Releasing" + sv-release: ci by hand, version in the five files + install.md, CHANGELOG with highlights,
  README (en + he) and docs reviewed, pictures and film, mkdocs --strict, the whole e2e one file at a time until green,
  TASKS / ROADMAP. The session with push pushes to main; the owner tags v1.38.0.

  ## Handover rule (every stop)
  Before a patch is made: TASKS.md "Current state" says which phase / item is done, what was tested, what is next;
  the Log names the e2e that ran. The patch = all commits since origin/main (git format-patch), checked with git am
  on a fresh clone, authored David Alpert <davidalpert11@gmail.com>.

- **UX review 2026-11-23 (owner: "clean up the code, modular; review the design; examples that show how it is built";
  "one whole, flowing, coherent app")** - built in UX1-UX4 (ROADMAP "UX"). The principle written into components/rail.ts:
  *the tools that act on the plots (Files, Create, Compare, Checks) sit beside them; the workspaces read and worked in
  (Investigate, Messages, Report) are pages in one frame* (shell/PanelFrame.tsx: head where the plots' bar is, the
  demo's line, an index column, the main column - the Report's own anatomy). Proposed next, not started (each its own
  task, the owner's yes first):
  1. *Design* - the Inspector beside a page shows the plots' cursor values: hide it on a page, or give each page its
     own (Messages: the byte under the pointer; Investigate: the signal chosen in What changed).
  2. *Design* - Checks as a page too (its findings list + a finding's detail), the same frame.
  3. *Design* - Sweeps: the same head / index / main anatomy as the pages, so the two areas read as one app.
  4. *Examples* - the one-step demos (flight, car, bench, ardupilot, twoFlights) as two or three steps each.
  5. *Code* - the files past ~1000 lines, split by part (the way App.tsx was): Globe3D.tsx 1379, TimeChart.tsx 1122,
     GeoChart.tsx 1100, sweeps/state.ts 1138, index.css 2185 (its area rules into styles/*), backend reportparts.py
     1420, report.py 1373, bin_loader.py 1271, routes/sweep.py 1100, csv_loader.py 1041.
  6. *Media* - pictures 52-54 and the training film's messages / report chapters now follow the steps (their scripts
     updated: `_finish_demo`, `_wide_panel` a no-op on a page); refresh them at the next release.

- **MSG1 - messages in a byte stream (owner, 2026-11-19, Hebrew, translated):** *"Say we put in signals of messages that
  repeat: header1, header2, sometimes the next byte is the message size or type, then more details, and at the end
  sometimes a checksum. If such signals of a message, byte by byte over time, are recognised - make the app produce a
  dedicated plot for it, and a report that characterises what happens: the number of messages, the order of the
  messages, the packet size, etc. A report for that too."* The agent's design (2026-11-19, the owner left the details):
  - `backend/svcore/bytestream.py` (pure, tested): input a byte stream (t, y: integers 0..255) - one signal byte by
    byte, or several column signals `byte_0..byte_N` / `b[0]..` / `data0..` (one message per row, NaN = no byte) joined
    row by row into one stream. **Framing found by itself:** the header = the 2-byte pair that recurs (top ~20 pairs by
    count, scored by how well it frames: a length byte at offset 2-4 that equals the frame length minus a constant in
    >= 70 % of frames, else frames whose type byte decides their length); walk with the length field and resync to the
    next header after a bad frame (count resyncs, bytes outside frames). **Type** = the byte at offset 2-4 (not the
    length) with few values (<= 32) that best decides the length. **Checksum** = the last 1 or 2 bytes, schemes tried:
    sum8, xor8, -sum8, ~sum8 over the frame with / without the header, CRC-16 CCITT-FALSE / Modbus, Fletcher-16 (UBX);
    the one that matches >= 80 % is reported, its failures counted. Options to force any of it (`header AA55`,
    `length 2`, `type 3`, `checksum sum8`). Output: messages [{t (first byte), i, len, type, ok}], per type: count,
    share, lengths, rate (Hz), period and jitter, first / last time, checksum errors; the order - the smallest period p
    with types[i] == types[i+p] for >= 90 % (the repeating sequence), else the commonest transitions; the largest gaps.
    Every number on every byte (CLAUDE.md).
  - **The dedicated plot:** a derived operation `messages` (svcore/analysis.py, beside `relate`: params `{what: type |
    length | ok | interval | count, header?, ...}`, one derived signal per what, at the messages' times) - so it is in
    the session and Undo like any made signal; the signal list's right-click **Decode as messages...**
    (components/DataPanel.tsx sigMenu1; for several selected column signals too) makes them and a tab "Messages: <sig>"
    with one plot each: the raw bytes, the type (a state), the length, the interval, the checksum errors
    (`plotActions.plotTabs`; relation.ts makeGroup is the pattern). Not a byte stream: an error saying why.
  - **The report part** `[[messages]]` / `[[messages <signal>]]` (skill `sv-report-part`): the framing found, a table per
    type, the order, gaps, highlights (checksum errors, gaps -> warn), the plots one per quantity; `scan()` lists the
    streams found (prefilter: int 0..255, >= 8 distinct values, framing succeeds); the library's category *Messages
    (byte streams)*; a ready report includes it when found; `[[overview]]` should not list a byte stream's statistics
    as if it were a measurement (say "a byte stream - see Messages").
  - **Demo:** a serial link recording in `examples/report_demo/` (skill `sv-example`): header AA 55, a length byte, a
    type byte, payload, sum8 checksum; types at 50 / 10 / 1 Hz; a few corrupted bytes and a dropout; and the same as
    columns (one message per row). Help -> Examples. Docs: `docs/reports.md`, a feature line, CHANGELOG (1.32.0 is not
    tagged yet - it may go into 1.32.0 if the owner agrees, else `## Next`).
- **MSG1 - the owner's additions (2026-11-19, via another session; built the same day):** *"Sometimes part of the
  packet is TX / RX, or there is a column for the message's direction. Then there is a structure of a handshake,
  answers, reply packets... and maybe matching between different columns."* Built: direction (a direction column,
  or two signals TX / RX - the dialog's *only TX / only RX / both with a direction column / TX and RX one each*,
  `ws.messageStreams`); request / reply (`bytestream.exchange`: a reply type in the other direction within 0.5 s,
  0.5..1.5 per request, echoing a byte of the request >= 80 % - or a rare type (<= 10, a handshake's) always answered;
  streaming types have none; a type that answers is not a request the other way; a request sent again before its
  reply is a retry and the reply is the later copy's): answered / unanswered (times), retries, orphans, latency mean /
  95 % / max and when; the handshake: the rare messages of both directions grouped (<= 1 s apart), the first group
  the opening, later ones reconnects; the op `messages` what=latency (the tab's *Reply latency* plot). Demo: a
  handshake at 0 s and after the dropout, COMMAND / ACK with an echoed seq, 3 lost, 1 retry. **Left (not built):**
  matching between columns beyond the two directions (a command on the link and its effect in another signal -
  firstchange.lag), a direction lane / unanswered marks in the tab, a timeout option.
- **MSG3 - one home for messages and links (owner, 2026-11-20: "organise all the message data - MAVLink, NMEA, general
  messages - in one central place... a good design for everything") - BUILT 2026-11-20.** What was decided and why:
  1. **One side panel "Messages"** on the rail between Investigate and Report (a tool that needs room - CLAUDE.md §3).
     Sections: *Running now* (a link / MAVLink with their numbers - read-only: starting and stopping a live source stays
     in Live ▾, the one place for live sources), *Byte streams* (the open files' streams found by themselves or defined,
     each with count / header / checksum / types and rates; a click opens the stream editor in place: what it carries,
     the framing, the structure, *Plot the messages* / *Make the recording* / *Add to the report*), *Logs with messages*
     (MAVLink .tlog, .bin, .ulg, .mcap, link recordings and recordings made from messages: each message type's fields,
     count and rate - MAVLink in the same picture; a click plots a type) and *Structure library*.
  2. **The dialog is gone**: its contents (StreamEditor.tsx) live in the panel. The signal's right-click *Decode as
     messages…* stays as the second entry point and opens the panel on that signal (ui `msgFocus`); Ctrl+K → Messages.
  3. **One structure library** (app/routes/messages.py): NMEA built in + `~/.signalviewer/structures/*.svmsg.json`
     (Settings key `structuresDir` may move it) + the readers folder's ICD layouts read as structures. Offered in the
     stream editor (*From the library…*, *A structure file…*, *Save to the library* under a name) and in Live ▾ → Listen
     to a link. The old Load… / Save… / NMEA buttons became those two (one way to fetch, one way to keep).
  4. **A raw file**: a `.svraw` opened without its structure says so in a toast with a button to the panel on its bytes.
  5. Saved fields unchanged (`ws.messageStreams` as before); the report's `[[messages a, b]]` takes several names
     (*Add to the report* of a TX / RX pair). The panel scans only files that are not logs (a log's messages are decoded).
  Later (not built): a raw binary dump without times opened with a structure; a hex view around a broken message; a
  link pill in the top bar like MAVLink's.
- **CLR1 - Clear and the report (studied 2026-11-19):** the Clear menu (`frontend/src/clearing.ts clearMenuItems`:
  this tab / other tabs / all tabs / the work / everything) never touches `ws.report` except *Clear everything* (a new
  workspace: the report gone too). So after *Clear all tabs* the report keeps `[[tab.plot]]` references to tabs that
  are gone (red ⚠ in the preview) and there is no way to empty only the report but select-all + delete in the editor
  (the Report screen's ↺ goes back to the report made from the open tabs). Proposed: the Clear menu gets **The report**
  (empties `ws.report.doc` and its pictures, one Undo, asks first when it has text); *Clear all tabs* says in its
  toast that the report's references to those tabs are now broken, with *Clear the report too*; the Report screen's
  ↺ menu: *Empty* / *Back to the report from the tabs*. **Built 2026-11-19** as proposed (`clearing.ts clearReport`,
  `reportTabRefs`; also *All tabs, notes, derived signals* says it; Ctrl+K "Clear: The report"); e2e
  test_report_doc::test_clear_and_the_report.
- **Reports (RE1 1.31.0, RE2 1.32.0)** - how they work, every decision and what is open: `docs/dev/REPORTS.md`.
- **SW2 - the owner (2026-11-16): investigate chosen scenarios from Sweeps without loading everything.** "Many
  scenarios are run without recording, only a summary row each; to investigate, the interesting ones are run again
  with recording." Two ways from a set / selected rows of a Sweeps table, both on demand only (never load all):
  (a) open their recordings directly when they exist (exists: *Where are the runs' recordings?* / a `recording`
  column - make it one click for several rows: open them together in Recordings, Compare); (b) **Run again with
  recording**: the same inputs, written to one JSON file per run with `"record": "<path>"` added (a time-series
  file to write besides the summary row), run through the study's own way to run (this PC / the wrapper / the farm),
  then the recordings opened together in Recordings. Contract (document it in sweep_wrapper.py, the README,
  docs/launcher.md): a simulation that sees "record" writes its full time series there (CSV or any format the app
  reads); the wrapper gets `--record DIR` (record = DIR/<run_id>.csv) for hand runs; in a study the record path is a
  placeholder `{{record}}` the params template may use (the auto template adds it only for a recording run). The
  demo: sim.py writes a time series when asked (the closed-form attitude step response: t, roll command, roll,
  motor), so in the smart-sweep demo the best set -> *Run again with recording* -> its runs open in Recordings
  (one per scenario, compared). One home for the button: the set's details (SetDetail) and the re-run list
  (RerunList: today only Export) - not a third place. en + he, RTL; backend tests for the contract, e2e for the demo.
  **SW2 status:** (a) done by FL1 (the Sweeps data table's ticks + *Open n in Recordings*). **The owner's answers (2026-11-16, chat) for (b):** (1) which runs record is a **rule set in advance**, default *no recording*; (2) a simulation file takes **one run**, the wrapper **a parameter set** - choose accordingly; (3) the re-runs are **chained**, then a notice says a run is **ready to load** (not opened by itself); (4) a re-run whose summary row differs from the original is **loaded as another layer of results**.
- **SW2 (b) - the proposal (2026-11-16) - CLOSED 2026-11-30: a recipe with today's placeholders instead (plan item 8):**
  - A run = one row (inputs + summary outputs); a recording = its full time series. Default: **no recording**.
  - **When to record = a rule set in advance** (Set up, beside *How to run*): none (default) / a rule on inputs or
    outputs (`wind >= 10`, `overshoot > 8`, *every failed run*) / always. Runs the rule picks are **chained**: after the
    summary run they run again with recording by themselves.
  - **What is sent:** the same inputs + `"record": "<path>"`. A simulation file takes **one run** per call; a wrapper takes
    **a parameter set** (its runs in one list). Through the study's own way to run (this PC / wrapper / farm).
  - **Files (the owner's contract):** each run writes `statistic_<id>` (its summary row) and `record_<id>` (its
    recording); one common prefix per kind; both in one folder or each in its own (configurable). At the end the
    wrapper merges every `statistic_<id>` into ONE statistics table - deleting the single-row files by default (an
    option keeps them). Today's results glob (`results/{{table}}/{{run_id}}.csv`) and the demo keep working.
  - **When done:** a notice *N recordings ready* with *Open* - nothing opens by itself; each recording is linked to its
    row (same inputs), a row with a recording shows an icon; rows -> *Open in Recordings* together (FL1's ticks).
  - **A re-run's summary row that differs from the original** (noise, another sim version) is **loaded as another layer
    of results** (rounds already accumulate as layers: next/round_*/collected_<table>.csv) - the original kept.
  - Also by hand: rows / a group / a set (scenarios removable in its details) into the existing re-run list (RerunList),
    which shows the count, an estimate and where the files go - not a new place.
  Touches: study.Launcher (+ optional `record` rule, statistic / record prefixes and folders, keep singles), launcher.py
  (write_params `{{record}}`, chained record round, merge), sweep_wrapper.py (`--record DIR`, the merge), sim.py (a time
  series when asked), SetDetail / RerunList / Set up UI, README, docs/launcher.md.
- **BR1 - the owner's idea (2026-11-16): brand the tool as one process.** Proposed (in Hebrew to him): "Signal Viewer -
  from one run to a whole sweep, in one place, offline": 1. a run (open, look, find what went wrong); 2. runs (a folder
  of recordings or simulations -> one table, a row each, back to the recording); 3. a sweep (which parameters hold in
  every scenario, the next runs, a re-run with recording for the interesting ones). DONE 2026-11-30 (decided yes):
  README (en + he) and docs/index.md; the welcome screen kept as it is (plan item 6).

## Log

- 2026-12-11 · REL 1.51.0 again + OR round 3 (the reviewer asked to go on, to look at the design and to prepare the
  release; the push is left to a session with push access). Built: OR-S3b the strip counts a health check that did
  not run; OR-S7b a clock time written as text goes on through midnight (`csv_loader._through_midnight`,
  `load_report["midnights"]`); OR-D three design fixes after a pass over the screens (Checks' four tabs two by two in
  a narrow panel - a container query; the start page's sentences balanced; the trail's field without the placeholder
  that repeated the words beside it - the first try removed the words and test_maps_names_pairs caught it); what was
  seen and not changed: Open specs OR-D. The release: the version stays 1.51.0 (never tagged; PyPI's latest is
  1.48.0) as the Log's line of this morning said - "to be prepared again with this round's fixes": CHANGELOG's
  unreleased notes folded into `## 1.51.0 – 2026-12-11` with two more highlights, an empty `## Next` above; CITATION's
  date; features.md (the time column's unit, the clock time, `check --auto`, the check that did not run),
  limitations.md (what the time's unit and a clock time still do not do), GUIDE en + he, command-line.md, README's
  command lines; the validation page made again (no change: the same version). Pictures not refreshed (the changes
  on screen are a row of tabs and a note). Checks: quick_check's five steps, `mkdocs build --strict`, the whole e2e
  suite once, two workers (752 tests: 746 passed; the six others in four files - test_report_state_names,
  test_report_xy_zoom, test_report_linked_zoom: "Playwright Sync API inside the asyncio loop", files sharing a worker
  process; test_confluence_copy: a value read before it was set - each file passes alone, one file per process, as
  CLAUDE.md runs them).
- 2026-12-11 · OR round 2 (the reviewer asked to fix what he listed, to look for speed with nothing lost, and to
  say what is missing). Built: OR-S1 a time column that names its unit opens in seconds (a work saved before keeps
  its time: `/api/session/restore` opens with scale 1); OR-S2 a clock time said as a date; OR-S3 Checks says a check
  that did not run; OR-S4 numbered siblings in one line (copter_flight.bin: 17 warnings -> 14); OR-S5 a step under
  the noise not read (712 % -> 39 %), *Mean error*; OR-S6 the mean direction of an angle that wraps; OR-S7 `Date` +
  `Time` columns open, a time column without numbers named; OR-S8 the example test accepts a CAN log one count away
  (the suite is green on a clean checkout with numpy 2.5); `check --auto [--strict]`. Speed (OR-P): profiled on
  1 000 000 rows x 27 signals - open 1.9 s, the automatic check 1.7 s, the report 7.5 s; four changes with the same
  output (30 reports and findings of ten recordings compared to the letter before / after): 7.5 -> 6.9 s. Nothing
  larger was found that loses nothing: what is left is medians and percentiles each part needs (1.4 s) and the flag
  scan's passes (0.7 s). Checks: quick_check (tsc, lint, Vitest, pytest, mypy); the whole e2e suite once
  (3 workers on 2 cores: 738 of 752 passed; the 13 others are timeouts under that load - each of their nine files
  passes alone, one file per process - and test_D11b, rewritten: `t_ms` now opens in seconds, the dialog takes the
  conversion back and Undo returns to it). Run the whole suite again on a quiet machine before
  a version. What is missing, as the reviewer sees it: Open specs OR-N1 … N8.
- 2026-12-11 · OR an outside review (automatic analysis, UI, first use), on recordings made to break it (29 CSVs:
  constant pairs, NaN / Inf, repeated and backward time, 1e300, integers, flags, yaw in deg / rad, 1 and 5 rows, text
  columns, time in ms, a Unix time, decimal commas, dates) through `autocheck.scan`, `/api/runs/{id}/health`,
  `report --auto` (en, he) and the page at 1366 and 900. Found and fixed (ROADMAP OR1-OR5): the 500 / no report on a
  clock time with a step; one failing check took every check with it and the page showed green; a toggling flag
  "oscillates at 50 Hz"; `yaw` with no unit judged two ways in one report (RMS 2 against max 358); "1 moments",
  "1 pairs", "1 steps", "1 פעמים"; a perfect pair listed as a moment. Not fixed, written as specs (Open specs OR-S1 …
  OR-S8). Checks: test_autocheck_robust (11), the backend suite, mypy, tsc, lint, Vitest; e2e: test_checks_view,
  test_auto_report. Baseline note: `test_example_data::test_every_generated_file_is_in_git_and_written_again_the_same`
  fails on a clean checkout here (Python 3.13.18, numpy 2.5.3) before any change - OR-S8.
- 2026-12-11 · End of the REV round: the whole e2e suite again after REV-S3 part 3 and C1 - 127 / 127 files passed
  (one file per process; test_report_doc 1 skipped as before); quick_check all green; `mkdocs build --strict` passes.
  Version unchanged (1.51.0 to be prepared again with this round's fixes). README pictures not refreshed (the change
  on screen is small; the map scenes need the internet).
- 2026-12-11 · C1 the first-user pass (a survey agent over every screen, en-light 1280 / he-dark 900, the CLI's help;
  15 findings, the write-up kept in the session). Fixed: (1) the work's name cut to "U…" at 1280 (min width; Search
  drops its key hint first; test_calm_screen at 1280 too); (2) "1 checks" (`checks` in PLURALS) and the Hebrew count
  of 1 (`HE_ONE`: "1 קבצים" -> "קובץ אחד"; Vitest plural); (4) msgpLogs' "…" jumped in RTL; (5) one Hebrew word
  for multirotor (רב־רוטור, as the example); (7) the Decide question's values / scenarios / parameters LTR (decision_view.js
  `ltr`; the setup line "2 / 6 / 20" kept in one piece) - the Results sidebar's conditions were already right
  (measured: first letter left), not reproduced; (9) {path} / {folder} isolated LTR in every Hebrew line (translate);
  (10) a .dbc alone: what to open instead (`err_dbc`, drop and open; test_dbc_alone); (11) the generic built-in
  templates' Hebrew names; (12) CLI help: no task codes, no source path, every positional / --json / --t0 / --t1 /
  --out described, info / export descriptions; (13) CLI `check` with a folder checks.json that judges nothing: one
  line, as the app (test_checks); (15) "above hi" -> "above the upper limit", times to the ms without trailing zeros.
  Also fixed forward: the REV-S3 part 3 Hebrew strings used "אות" (the glossary's "סיגנל"; test_hebrew_glossary).
  Open (LARGE, Open specs): (3) the map's controls in a small plot, (6)/(8) chart text in narrow Sweeps / Decide cards,
  (14) a side panel + the Inspector at 900 px. Tests: backend 2125 passed, mypy clean, lint none new, Vitest 489; e2e
  sweeps_across 8, sweeps_assumptions 4, exported_undo 2, thresholds 2, names_file 2, checks_view 9, calm_screen 16,
  welcome_cards 38, report_parts 9, features -k can/dbc/drop/hebrew 5.
- 2026-12-11 · REV-S3 part 3 (owner: build). The names file's `ignore` (a signal left out of every pair finder - server
  and page - and of the chain) and `states` (read in steps: `Store.is_discrete` after the session's *Read as*, before
  what is detected; the chain's states); `PUT /api/runs/{id}/names` takes both; Checks ▸ *Mark a signal…* / *Put back*,
  en / he. Tests: backend test_names_file 4, e2e test_names_file 2, test_checks_view 9, backend -k "chain or autocheck
  or health or pair or tracking or report_parts or names or thresholds or discrete or read_as" 204, Vitest desired 7,
  mypy clean, lint none new. Open: sensor / truth roles, units, objects' *Advanced…*.
- 2026-12-11 · REV-S3 parts 1-2 (owner: build). The names file (`svcore/names.py`: `<name>.names.json` / folder
  `names.json`, `pairs` / `notPairs`, unknown fields kept, read again only when changed; `--names FILE`), read by every
  pair finder on the server (`reportparts.setpoint_pairs` via `NAMES_OF`, set per Store - the chain, Checks' any-data
  check, the report's parts, batch / CLI stores) and on the page (`desired.setpointPairs`, the runs' `names` field);
  `GET / PUT / DELETE /api/runs/{id}/names` with what was found (`by: guess | names`); Checks ▸ *What the names told*
  (Not a pair / Put back / Add a pair… / its own Undo / Remove the names file), en / he (the pair one LTR unit in RTL).
  Reproduced before: cmd_roll_rate / RATE.R was never paired and nowhere to pair it. Tests: test_names_file (backend
  3, e2e 1), Vitest desired (+1), backend -k "chain or autocheck or health or pair or tracking or report_parts or names
  or thresholds" 196, e2e test_checks_view 9, test_thresholds 2, test_features -k "setpoint or pair or dash or checks" 2.
  Left for the next parts (spec's 3-4): roles (sensor / truth / nav / state / ignore), units, objects' *Advanced…* into
  the same file.
- 2026-12-11 · Owner's decisions (Hebrew, translated): macOS signing - not now; an update check - add (as proposed: a
  link, the app stays offline); REV-S3 - build; C1 - run now and fix what is found. Built: Help ▸ *Newer versions
  (Releases page)…* - `/api/open-releases` opens the fixed address in the user's browser (the page sends none), else
  says it with the version; en / he. Tests: test_crashlog (+1), e2e test_file_help_menus 2.
- 2026-12-11 · REV end of round (part): the whole e2e suite, one file at a time - 126 / 126 files passed (run in two
  parts: a container restart stopped it after 58, the other 68 run again from there); `tools/quick_check.py` all green
  (tsc, oxlint, Vitest, backend pytest, mypy); `mkdocs build --strict` passes. C1 (the first-user pass over every
  area) NOT done yet: two tries were cut off (a container restart, then the usage limit) before a findings list.
- 2026-12-11 · REV C2 - Undo / Redo on exported pages. Went through every interactive page (report_assets/, report.py,
  sweep_transfer.py, live_figure.py, sweep_decision.py): the decision page had it; the Sweeps report's parallel plot
  did not - a drag along an axis, *Show*, *Colour by* and the sets' boxes could only be cleared all at once (*Clear the
  filters*), reproduced on payload_transfer_report.html. Built: Undo / Redo buttons and Ctrl+Z / Ctrl+Y (not while
  typing), a drag one step, *Clear the filters* a step; en / he. The rest change only the view (zoom with its
  double-click back, a legend entry clicked again, sections, theme, pan) - left as they are. Examples regenerated.
  Tests: e2e test_exported_undo (new, en / he), backend test_sweep_transfer 31.
- 2026-12-11 · REV B6 - report weight. Measured: lecture_report.html 2.21 MB = a map page 1.43 MB (366 tiles, 87
  different: the sea / an empty field again under many keys, 258 KB more) + plot data 534 KB (19 time columns, 5
  different, 263 KB more); payload_transfer / mission_assumptions 1.49 / 1.38 MB = Sweeps' whole table (each of 1080 /
  1296 runs repeating every column name, about a third) + matplotlib figures; lecture_slides 1.14 MB = 10 different
  plot pictures (no repeat: left). Fixed: each written once (time columns `xs` / `xr`; tiles `pics`; the table by
  columns), the pages read both forms. Now 1.69 / 1.31 / 1.15 MB; checked identical: every decoded time column and
  value, every tile, every run (old vs new page); the pages in Chromium: 9 plots, the map, the parallel plot 72 /
  1080 and 108 / 1296 runs, no console error (en / he). Tests: test_report_weight (3), backend -k "report or map or
  sweep or confluence or replay or clip or deck or example" 577 passed; e2e test_report_linked_zoom, _xy_zoom,
  _state_names, _mixed, _sections, test_replay, test_confluence_copy, test_sweeps_across, test_live_report,
  test_map_export, test_map_places_story_export, test_offline_map - all passed.
- 2026-12-11 · REV B5 - an 800 px window. Reproduced (Playwright, uav_flight.csv open): at 800 px the page was 836 px
  wide in English, 809 in Hebrew; the top row's middle (the work's name, the search) had 3 px and was drawn over File;
  the playback row's *All + cursor* ran past the edge. Empty app and Sweeps already fitted. Fixed: below 920 px the
  areas' switch, the menu buttons and the gaps are narrower and Live shows its icon (its name in its label / title);
  the playback row wraps. Now 800 = 800 in en / he, Recordings / Sweeps / Report. Tests: e2e test_calm_screen 14 / 14
  (the sideways test at 900 and 800, with the parts apart), test_file_help_menus 2, test_features -k "live or timeline
  or play" 10, test_timeline + test_replay 7.
- 2026-12-10 · REV B4 - spec only (as asked). Reproduced the gap: `setpoint_pairs` (what Checks, the chain and
  `[[tracking]]` pair by) finds RATE.RDes / RATE.R, but with RATE.RDes renamed `cmd_roll_rate` the pair is gone, and
  nowhere in the app can it be paired by hand; the chain's roles
  and the units have no fix either; Objects' *Advanced…* and Sweeps / Compare each fix their own. Spec REV-S3 in Open
  specs, shown to the owner; nothing built.
- 2026-12-10 · REV B3 - kind of vehicle. Reproduced: Settings ▸ Events found by themselves had only the one switch *judge
  the coefficients as a stable aeroplane's*; a multirotor or a missile had to change 8 numbers by hand, and the
  thresholds file could not say what it was for. Built: *Kind of vehicle* (generic = the defaults, aeroplane, multirotor,
  missile, ground vehicle) setting its groups at once (each still changeable); `"vehicle"` in the thresholds file (the
  kind's values under the file's own), said in Checks (*Judged as*) and in the chain's / report's words; *Take into
  Settings* brings the kind. Old files and settings: no field = generic. Tests: test_thresholds (backend, the two
  tables equal), e2e test_thresholds 2 / 2, Vitest autoSettings.
- 2026-12-10 · REV B2 - CAN formats. Reproduced: `.blf` / `.mf4` "Unsupported file type", an ASC CANFD line skipped
  (0 frames). Built: BLF / MF4 through python-can + asammdf as the optional `[can]` extra (reason: LGPL, and asammdf brings
  pandas / lxml / canmatrix / numexpr - kept out of the installer, the portable packages and requirements.txt; `pip
  install "signalviewer[can]"`; the app says it in en / he, `needsCan`); an MF4 without frames read as a measurement
  file; damaged copies (cut half way, header zeroed) keep the frames before the damage or say what happened; CAN FD lines in
  ASC by our own reader. Example `examples/can_bus/vehicle_start.blf|.mf4` (the drive's first 30 s, 54 + 37 KB; not
  in GENERATORS: written with the extra by `tools/make_can_bus.py --vector`). Tests: test_can_vector (7), test_extras,
  test_can, test_example_data.
- 2026-12-10 · REV B1 (rest) - every "not yet" of limitations.md. Reproduced each: a formula over a gap stayed missing
  with no choice; a device answering in 0.7 s had no request / reply pair (0.5 s fixed); `params.csv` beside runs was
  not read; the report library had no file; a template saved with a group lost it. Built: *Bridge the gap* for formulas
  (`nan: bridge`), *Reply within (s)* on a stream, the side file of parameters, *Export my templates… / Import
  templates…*, `Template.groups`. Two too large: Open specs REV-S1 (Stretches together in reports), REV-S2 (a library of
  conditions). A1 closed alone: test_welcome_cards runs 3-12 green in a row (run 2's errors: my rebase rebuilt the UI).
  Tests: test_missing_policy, test_channel, test_run_parameters, test_report_library, Vitest templatePlotSettings; e2e
  test_missing_choice 3, test_report_parts 9, test_template_groups 1 (new), test_messages -k (3).
- 2026-12-10 · REV B1 (part) - limitations. Reproduced: an HTML report of a plot with a note drew no line (the note only
  listed; `build_plot_html` dropped the spec's notes too); `report --template examples/ballistics/lecture.template.json`
  of the four files made four reports of tabs with no written text. Fixed: viewer.js `drawNotes` (dashed line / shaded
  stretch, text cut to fit), notes passed through; the CLI makes the template's written report (several slots: one report
  of all files, named after the template). Tests: e2e test_report_state_names (2), test_batch_reports (6).
- 2026-12-10 · REV A5 - state names on report plots. Reproduced: copter_flight.bin's MODE.Mode in the HTML report drew
  "LOITER" over "ALT_HOLD" (screenshot), the PNG the same; the legend at the cursor gave the code ("3"), not the name.
  Fixed: viewer.js draws each name only over its own stretch (to the next change or the plot's edge), cut with "…" or
  left out when not even two letters fit, a stretch begun before the view named at its left edge; the legend gives the
  state's name at the cursor. report.py: the names are Annotations fitted when drawn, in the figure's final layout (the
  callers lay out after `draw_axes`), the flags at the top and the band above a plot of values alike; the step
  response's "s" in Hebrew is "ש'". Tests: backend test_report_final (2 new: no two drawn names overlap, a cut one ends
  "…"), e2e test_report_state_names (new; it fails on the old viewer.js). Checks: backend report tests, e2e
  test_report_doc, test_report_xy_zoom, test_live_report, test_confluence_copy, test_report_parts.
- 2026-12-10 · REV A3 follow-up - examples/ballistics/lecture_report(.he).html regenerated (`report --template
  lecture.template(.he).json --doc lecture_report(.he).md` + the four CSVs; the same 7 sections, 10 plots, one map):
  their map pages now say the time and the footer in the report's language.
- 2026-12-10 · REV A3 + A4 - the report's map and 3D pages. Reproduced on `report --auto examples/copter_flight.bin
  --lang he`: the map page said "246.01 s" and its footer "Embedded: 6 light and 6 dark map tiles, zoom levels [13, 14]
  ..." in English; the 3D page also "light, dark" and "aircraft"; the map was zoom 13-14 only for a 340 m track (the
  runway a few blurred pixels wide - screenshot). Fixed A3: the time's unit (`S.sec` / viewer.js `T.sec`: "ש'"), the
  footer's line (`embedded` / `embedded3d` with the texture and model names), the sources' words ("© התורמים של
  OpenStreetMap", `attribution_in`) in the page's language; the HTML comment stays English for whoever reads the source.
  Fixed A4: the levels are chosen from the track's box - from one coarser than the level that fits it at 900 px to one
  finer; the offline map is drawn past its data's last level for exported maps (`basemap.DEEP_ZOOM` 18, `tiles.tile(...,
  deep=True)`, the app's tile server unchanged at 14) - the copter's map is now zoom 16-18, sharp; a track of kilometres
  keeps its levels (the report demo 12-14 as before); the PNG / PDF map and the 3D ground picture take the deeper level
  too (`max_zoom("offline")`). A first version went to 18 on every track: a fresh tile cache took 65 s for the report
  demo and test_welcome_cards' report steps timed out (2 failures in each of 3 runs) - a level is now drawn only when
  the track needs it, and not at all when its estimated size cannot fit the budget (12.6 s cold). Checks: backend
  test_report_map_pages (new), the map / scene / basemap / report tests; e2e test_report_doc, test_report_xy_zoom,
  test_map_objects, test_live_report, test_globe3d; the map page and the 3D page looked at in Chromium (he).
- 2026-12-10 · REV A2 - decks. Reproduced: `report --auto --format deck --deck lecture` made 22 slides for
  copter_flight.bin and 34 for gnc_end_to_end/mission_run.csv (8 and 11 plot slides of one section in a row); the Hebrew
  plot titles read "[Pa] BARO[0].Press · ההקלטה". Fixed: a lecture's section shows its first two plots on slides of
  their own and the rest on one slide of small multiples (up to 6, the others named in its notes) - 16 and 20 slides;
  *Short* unchanged. In Hebrew a plot slide is titled by its section, the plot's title on its caption line; every line of
  the HTML deck takes its direction as the PowerPoint does (`para_rtl` - a Hebrew line that holds or opens with a signal
  name is RTL; `dir="auto"` made "3D error - שגיאת מיקום מול 6dof" LTR), the slide counter LTR (it read "24 / 14").
  Checked: every example's own report (13 layouts + 3 Sweeps tables) en / he, short / lecture, as HTML and PowerPoint
  (128 decks): `__deck.overflow()` empty at 1280x720 and 1000x800, every PowerPoint shape within its slide, the lecture
  decks looked at in LibreOffice pictures. Tests: test_report_deck (2 new); e2e test_report_doc -k rp8.
- 2026-12-10 · REV A1 (part) - the unstable e2e, reproduced alone (10 runs each, before the fix): test_checks_view 2 / 6
  failed - `goto_folder` waited for the dialog to show `tests/e2e/../../examples/simulation` literally, the dialog shows the
  folder as the server resolved it, so the wait passed only when it polled before the answer: the helper compares with
  `os.path.abspath` (10 / 10 after). test_sweeps_data_columns 3 / 10 failed - an app race: after Tab takes a completion in
  Sweeps' formula, the caret was put after it a frame later, keys typed meanwhile were already in the field and the
  caret jumped back between them ("energy_wh 2 *", 3 of 8 in a probe); the caret is now placed in the commit that shows
  the completed text (`useLayoutEffect`, 8 / 8 in the probe, the file 10 / 10). test_report_mixed 10 / 10 alone (its
  earlier failures: a real one fixed in AR, one under load). pytest's own clean-up cannot remove a running file's
  folders (a 3-day lock in each), so that theory is out. Checks: the four files alone, tsc.
- 2026-12-10 · REL 1.51.0 checks - the whole e2e suite on 0dec412b (UI built from it; 123 files): 122 green; test_report_mixed failed once in the suite and passes alone (3 runs in a row) - unstable, like test_checks_view / test_welcome_cards / test_sweeps_data_columns in the earlier runs (cause not found yet: the owner's next agent task, A1). quick_check all green; mkdocs --strict clean; version tests green.
- 2026-12-10 · REL 1.51.0 prepared - the version in build.bat, version.py, CITATION.cff (2026-12-10), the installer (.iss, version_info four places), install.md (the installer's name; ~2,100 server / ~700 browser tests); CHANGELOG `## 1.51.0 – 2026-12-10` with its highlights; README / docs review against the CHANGELOG (features.md: decks fitted, the decision page's Undo / Redo; limitations.md: what a deck does to fit; reports.md: decks); validation page regenerated (32 of 32, 1.51.0); mkdocs --strict clean. Pictures not refreshed: the interface changed only in menus and the decision page's two buttons. The whole e2e suite: see the next line.
- 2026-12-10 · AR polish - a look at the automatic reports (en / he, folded and open): `_fold`'s gist `dir="rtl"` when it holds Hebrew (was `auto`: a Hebrew line opening with a file name laid out left to right); `[[trajectory]]`'s table: units in the report's language, the highest / lowest also from the start (`tr_above`). Checks: test_report_parts, test_report_doc.
- 2026-12-10 · TR14b - Undo / Redo on the decision page (owner: "in the HTML files that can be edited there is no undo / redo - choosing a solution that changes the limits has no way back"): `decision_view.js` keeps every change of the settings (`remember()` after each render: a snapshot of S without `edit`; a slider's drag merged within 0.8 s; up to 200; Present walks the settings itself and is not recorded), `undo` / `redo` (buttons ↶ ↷ in the bar, aria-labels and tooltips en / he; Ctrl+Z, Ctrl+Y / Ctrl+Shift+Z outside a text field), `__svDecision.undo/redo/history`. The other pages' inputs are views (mode, colour, speed), not edits. Examples regenerated (mission_assumptions_report, payload_transfer_report(_he)). Checks: test_sweep_decision, e2e test_sweeps_decision (new: Apply / undo / redo / keys / Reset), test_sweeps_across.
- 2026-12-10 · RP 8b - decks that fit (owner: "parts of the slides go past the edge"): pptx - text measured (0.52 x size a character), each box at the largest size that fits (titles 28-20, points 20-14), a table's columns by their text, its rows measured and cut to the room left ("… N more"), Hebrew tables' columns reversed (LibreOffice ignores tblPr rtl), cells right-aligned; HTML - `fit()` per slide (font to 60 %, then the table's last rows out, `tr.cut`), measured alone (two shown slides squeezed each other), `__deck.overflow()` for tests; plots drawn 7.2 x 3.4 at dpi 220 (labels about twice as large); several plots of a section: each slide named by its plot; short: a section without a plot gets its points and table; inline TeX as characters (`_tex_text`). Ballistics lecture slides regenerated. Checks: test_report_deck (new: every shape on its slide, en / he), e2e test_report_doc -k rp8 (new: no slide past its edge at 1280x720 and 1000x800, flight + Sweeps, en / he); 11 decks looked at through LibreOffice and Chromium.
- 2026-12-10 · AR round checks - the whole e2e suite on e9798a52 (123 files): 120 green, 3 with a failure; test_checks_view and test_welcome_cards pass alone (flaky: backend tests ran beside the suite and the suite clears /tmp between files); test_report_mixed failed every time - `[[sweep drone_tuning]]` with no goal is now read by itself (AR 4), and that part did not say which table it read ("drone_tuning.csv" not on the page). Fixed forward: `[[sweep auto]]` starts with *From <the table's files>.* (en / he; a report may hold several tables); the example pages regenerated. Checks: test_sweep_auto, test_report_deck, test_report_parts, e2e test_report_mixed + test_report_templates (7 passed), quick_check all green.
- 2026-12-10 · AR 4 fix - a presentation made from the Sweeps automatic report showed the figures' alt text ("[Failures]") in place of the figures: `reportdeck._content` takes a paragraph that is only a picture as a picture on its slide. Checks: test_sweep_auto (new: its deck carries the figures), test_report_deck, mypy.
- 2026-12-10 · AR 4 - Sweeps automatic: `svcore/sweep/auto.py` (`analyse`: roles from the study or Sweeps' guess; the grid complete / repeats, runs with no result, constant results; per result eta squared of each input alone (values, or 8 equal-count bins) with the parameters' and the scenarios' sums and *together*; the strongest input's mean / range per value; 0 / 1 failures by name (crash / fail... ; ok / success inverted) - rate, where most; per parameter set the worst case over the scenarios (directions by name), ranked failures first then the first directed result, the Pareto count, the sets that never failed; what next: a best value at a range's edge, gaps). `app/reportparts_sweep_auto.py` writes it (en / he; the answer as a `lead` highlight [[answer]] quotes; facts runs / sets / scenarios / best set; its headings one level under where it sits - `Part.level`; figures: the effects' small multiples, the failure rate per value). `[[sweep auto]]`, `[[sweep NAME auto]]`, and `[[sweep]]` with no goal / limit / objective set; CLI `report --auto --sweep TABLE` (again for more; alone or beside recordings; one --out file); `auto_text(sweeps=)` / readyText auto (`autoSweepLines`); library entry `rpSweepAuto`; frontend `sweepRef` knows `auto`. Example `examples/sweeps/drone_tuning_auto_report(.he).html` (site: live/sweeps-drone-tuning-auto). Checks: new test_sweep_auto (5), Vitest reportReady / reportDoc, quick_check, e2e test_report_templates (new: the open table read by itself), a look at the page en / he.
- 2026-12-10 · AR 2-3 - the recording's plots and the map: `[[overview]]` leaves out the latitude / longitude of the map's objects when the document has `[[trajectory]]` (`Part.doc_parts`, set by expand_all); the report's flat map (map.html) fitted on 800 x 500 when it loaded folded (RP 2) and cut the track's top and bottom in its real frame - fitted again on its first real size until the reader moves it (`autoFit`); the 3D page's fit: the distance at which the extent fills the narrower view angle (was 1.05 x the extent), refitted on its first real size the same way. Checks: new e2e test_auto_report (2: the answer on the first screen, no Lat / Lng plots, every track point inside the map's frame - 120 of 756 outside before), the map e2e files.
- 2026-12-10 · AR 1 - the answer, computed: new part `[[answer]]` (expand_all runs it after the others, with `[[summary]]`): one sentence from the parts' findings (`ranked_highlights`, shared with What to look at: the problems and the largest quoted to its first clause with its section's link, the warnings; else the points to check; else nothing out of the ordinary) and *At a glance* from the parts' new facts (`Part.fact`: overview duration / files, trajectory travelled / farthest / highest above the start / fastest, states the mode most of the time, requirements met); Hebrew units and each value isolated (FSI / PDI) in the RTL line. In place of the top `[[toc]]` in auto_text and readyText (auto, chain, the three templates; the fixture regenerated), the library's first entry. Checks: test_report_parts ar1 (2 new), Vitest reportReady, quick_check all green; a look at copter_flight.bin / uav_flight.csv (en, he).
- 2026-12-10 · RP round end - the whole e2e suite one file at a time, 122 files: 118 green, 4 failed (corrected: the first reading of the log missed them) - fixed forward: test_report_parts (the report demo no longer opens with `[[toc]]` since RP 7: the test waits for its answer), test_sweeps_decision ×2 (RP 2 folded the Sweeps report's decision page shut and took its sizing script as the section's gist: a section with a live page opens, `<script>` / `<style>` are no gist or status - new test_report_doc test), test_sweeps_data_columns (passed again on its own: flaky); test_report_doc 1 skipped (TeX); mkdocs build --strict clean; README (formats, the Hebrew section) and docs/features.md, limitations.md reviewed against the round's CHANGELOG (the report that answers first, the decks).
- 2026-12-10 · RP 8 - decks: *Export ▸ Presentation ▸ Short / Lecture* as slides (one offline HTML page: arrows, F full screen, N notes, P print a slide a page) or PowerPoint (.pptx, editable, Hebrew RTL) from the same report text (`app/reportdeck.py`: `outline` - short = the answer, *In short*, a slide per `##` (or its `###` when it has no text) with its first sentence and key plot; lecture = every section's points, formulas, a small table, each plot its own slide; notes = the full text); `build_doc` fmt `deck` / `pptx`, the job, the CLI (`--format pptx|deck`, `--deck short|lecture`). New dependency python-pptx (MIT, pure Python; requirements, the PyInstaller spec, extras). Examples: `examples/ballistics/lecture_slides(.he).html` (on the site, live/). Checks: test_report_deck (5 new), quick_check, e2e test_report_doc -k rp8 (new: Export ▸ Presentation, pptx + HTML); a look at the decks in en / he (HTML in Chromium, pptx through LibreOffice).
- 2026-12-10 · RP 6 - the map in the HTML as in the app: the Map's page (scene3d - every report, replay page and saved map uses it since P4) colours a track by a state with its key or a value with a scale, marks a point aimed at (its kind's mark, the held points numbered, a dashed line and the distance from the primary or its aimFrom), the log's events on the tracks (*Events*), two signals as arrows (*Arrows*), the height profile when the map showed it; the footer says the video and the cockpit view stay in the app. Checks: test_scene3d (2 new), mypy; e2e test_map_places_story_export -k "layers or wow" (1 new); a look at the page in en / he (RTL).
- 2026-12-10 · RP 7 - the examples' reports at the bar: each of the 13 generators (en + he) puts **The question** and **The answer** (the verdict and what to do; the lecture: *What you will learn*) before the first `##`, so the folded page (RP 2) answers on its first screen; `[[toc]]` dropped from the ten that opened with it; the examples regenerated with their tools (the ballistics `lecture_report*.html` with the CLI); the table goal / reader / take-away in docs/dev/REPORTS.md. Checks: new test_example_reports_answer (26 reports); the example tests' part sets without `toc`; the report tests.
- 2026-12-10 · RP 10 - a tab's states strip: the band above a stacked tab takes more states (*+ state*: signals with texts or always a state), a lane's menu moves it and copies the strip to another tab / every tab (`addTabLane`, `moveTabLane`, `copyTabLanes`; `lanes.bandMenuItems` / `bandAddItems`); `plotSpec.tabLanes` sends the tab's lanes to reports, pictures and the replay page as the app draws them (they were left out). `sharedStates` stays the saved field. Checks: Vitest tabStrip (new); e2e test_tab_band (new), test_state_lanes, test_plot_room, the report files. test_report_mixed failed once on RP 5's run and passed again on its own (flaky).
- 2026-12-10 · RP 5 - a tab as its grid: `reportDoc.ts` gives a whole tab of 2+ columns `grid` (rows, cols, colSizes, cells); `reportdoc._grid_html` draws its plots in a CSS grid with the tab's column sizes, wider than the text column (one column under 900 px); the zoom hint above the grid; PDF (`plot_row`) and Word (`pair_rows`) two plots a row. Checks: test_report_doc (new), Vitest reportDoc (new); e2e the report files.
- 2026-12-10 · RP 4 - the chain by stage: new `[[chain strip]]` - the stages in order, each with its worst status, linked to the section where its own `[[chain STAGE]]` sits (`expand_all` notes them; the page opens it); first in the end-to-end example (above What to look at) and in the app's ready chain report, and in the Insert library. With RP 2 each stage is a folded section with its table and plots, the 40-row table folded under The verdict. Checks: test_gnc_example (new), Vitest reportReady; e2e the report files.
- 2026-12-10 · RP 3 - one problems list: `[[summary]]`'s findings link to the section that found them (`expand_all` notes the ## / ### a part sits under; a finding said twice - the verdict table, then its stage - links to the later, more specific one) and open it; *and N more* is a new fold block `> [!MORE] title` (HTML `<details class="more">`; PDF, Word, LaTeX: its title then its lines). Checks: the report tests, test_gnc_example (new); e2e test_report_sections (the link opens Control's stage, the fold opens), the report files.
- 2026-12-10 · RP 2 - the answer first, the details folded: the delivered HTML (not the preview) folds every `##` section and every `###` in it (`reportdoc._folded`) under its heading, the worst status it holds (a dot only - counts repeated one finding said in a table, a caption and the text) and its first sentence; Open all / Close all; a link to a heading opens its sections; print opens all (viewer.js); a plot drawn while folded takes its width on opening. The end-to-end report: 13,400 px to 1,040 px closed, the seven stages each a line. The theme button's ◐ glyph an SVG. The left axis no longer names a state drawn as a band. Checks: test_report_doc (new), the report tests; e2e new test_report_sections, and the report files (report_doc, live_report, replay, report_mixed, findings_report, report_parts, report_templates, map_export, report_brand).
- 2026-12-10 · RP 9 - the difference on its own axis: the chain's loop plots (guidance, control, actuators: a command against its execution) add the difference (execution minus command, a heading wrapped to ±180°) on the right axis - `[[tracking]]` already did; in the app a difference (*Create signals* sub / absdiff) of two lines already in a plot goes on the right axis at once unless it is taken (`isDifferenceOf` in actions/plots.ts). Checks: quick_check all green (Vitest differenceAxis.test.ts, test_gnc_example new test).
- 2026-12-10 · RP 1 - plots read right: a state beside values is a band of its states above the plot in the app's colours (HTML viewer.js, PDF / Word matplotlib), no longer a line of codes on the values' axis; a plot's title a caption (`p.ptitle`), not an h2 inside an h3 section; ✔ ◐ ✖ in the HTML as coloured dots with their word kept on one line (◐ was a box in fonts without it; ⚠ kept: every font has it). Checks: test_report_doc (new test), test_report_parts / final / summary / sections; e2e report_doc, replay, live_report, report_mixed, findings_report, report_parts, state_lanes.
- 2026-12-10 · FI 4 - opening speed: every layout example's tabs in 0.4 - 1.2 s, its first tab drawn in 0.5 - 1.3 s; Sweeps examples 0.15 - 0.3 s; only the 3D view on a cold open takes 2 - 3 s (Cesium loads after, with *Loading the 3D view…*). Nothing to fix; a budget test per example in test_perf_budget (14 passed).
- 2026-12-10 · FI 18 - signals at different rates in one CSV: a column whose empty cells belong to other signals keeps only its samples (slower rate or async; holes only where others came), a real dropout stays a gap (a NaN in a column taken apart). Import options turns it off. Example examples/multirate/ (HDF5, own-time CSV, empty cells) with a README on how to record. Checks: quick_check all green (test_time_pairs 6 new; a first try caught inf as empty - test_limits_infinite - and one missing sample on its grid - test_missing_policy); e2e test_workflows 29 (new test_signals_at_different_rates_in_empty_cells).
- 2026-12-10 · FI 16 pictures made here: the session moved to a personal environment `signalviewer` that allows the four map hosts (Esri photos, AWS terrain, OpenStreetMap, OpenTopoMap). 05 28 31 44 46 54 remade on the satellite photos and looked at. The scenes needed fixing: 31 44 46 waited for the findings dock (a layout example has none since EX: wait for the bin file); 31's map pane was under 320 px (its key a chip: rows 1.3 : 1) and its wheel step cut the track after FI 2 (no step); 31 and 54 wait for the photos at full detail (the owner: "let it load"), 54 a step closer to the drive. Not remade: 00_hero / social preview.
- 2026-12-10 · Owner's report: *Signal Viewer did not start* in Sweeps on WebView2 158, every asset "Could not load". Two fixes: (1) F5 / Ctrl+R were stopped only in Recordings - in Sweeps and Report they reloaded the window (a reload is where a page can lose its files: the server stopped, or the UI built again while open); now never a page reload, Sweeps reloads its table (shortcuts.ts). (2) index.html's failure box blamed the engine for everything: on a new engine (Chromium 87+ / Firefox 78+) with files that did not load it now says the files could not be read, asks /api/diagnostics whether the server answers (stopped vs files missing) and says to start again; the engine advice stays for old engines. The cause on his machine is not certain without his log (`%USERPROFILE%\\.signalviewer\\logs\\signalviewer.log`). e2e: test_features 129 (new test_N_f5_never_reloads_the_window; test_N_blank_window_says_why checks the new words), test_splash 1, test_sweeps_workspace 12.
- 2026-12-10 · FI 14 - keyboard and contrast pass - menus by keyboard (focus on open, arrows / Home / End, submenu in and out), Help ▸ Examples' titles as named groups (`MenuItem.heading`), the guide line's button focused on each step and Esc closes it, light-theme lanes outlined (pale states under 3:1 on white), `contrast.test.ts`, reportDemo alt text. Checks: quick_check green; e2e test_welcome_cards 38 (new: the examples menu by keyboard), test_file_help_menus 2, test_plot_menus 1, test_checks_view 9, test_state_lanes 3, test_less_clutter 2, test_report_parts 9, test_tab_band 2, test_settings 3, test_messages 29, test_folder_of_recordings 6, test_workflows 28, test_move_plots 3, test_features 128.
- 2026-12-10 · FI 13 - one Hebrew vocabulary - GLOSSARY.he.md in docs/dev, ~90 "אות" -> "סיגנל" in i18n / reports / examples / docs (kept: radio signal strength, a letter), "ספסל ניסוי" -> "עמדת ניסוי", "בייטים" -> "בתים", the ArduPilot plot's "הגבהה" -> "עלרוד"; a test of the glossary (test_hebrew_glossary.py). Checks files: `names: {he}` per requirement (app.checks.in_language; the report and the checks window in the app's language), Hebrew names in the 7 examples' checks files (generators and files agree). Checks: quick_check (tsc, lint, Vitest, pytest, mypy); e2e none needed for the words (no English e2e text changed) - test_checks_view and the Hebrew examples' e2e in the next run.
- 2026-12-10 · FI 16 - the README's map scenes on the satellite photos: `make_readme_media.py` `README_MAP` (`SV_README_MAP`, default satellite) in 05 28 31 54 (44 46 were already); CLAUDE.md / sv-media list 54. The pictures NOT made here (the proxy refuses server.arcgisonline.com): on a machine with the internet, `python tools/make_readme_media.py --only 05 28 31 44 46 54` then `python tools/make_social_preview.py`. No app code changed: no e2e.
- 2026-12-10 · FI 17 - pieces of trail left behind when scrubbing: an object with no place at the time (past / before its track, a GPS gap) kept the glow of its last 10 s, the drop line and its disc where they were last drawn - now hidden with its model. Not seen on software WebGL (light mode: no glow); the e2e fakes a graphics card's name. Checks: tsc; e2e the new test (fails without the fix, passes with it) and test_globe3d's map tests; the map files of FI 2 ran on the same build.
- 2026-12-10 · FI 2 - the 3D fit at the distance the view's narrower angle needs (`globe3dParts.fitRange`; was 2.6 radii, at least 1.5 km): the CAN drive whole in a wide short pane, a small flight not a speck, a still object 800 m away. Checks: tsc, Vitest fitRange; e2e test_globe3d (first run: the map-from-above test failed with a 300 m floor - the camera on a still object - floor raised to 800 m, 4 relevant tests pass), test_map_objects 11, test_needle 2, test_maps_names_pairs 10, test_chain 4, test_offline_map 10, test_map_bar_small 1, test_map_smooth 6.
- 2026-12-10 · FI 12 - a plot's scale / offset change the unit drawn (kn ×1.852 -> km/h; other scales written beside the unit). Checks: Vitest; e2e test_plot_polish, test_plot_style, test_cursor_labels.
- 2026-12-10 · FI 6 - *End to end* needs the evidence of a chain (guidance, or a truth with its navigation): the pump's bench run and the investigate runs no longer offer it. Checks: backend pytest, Vitest; e2e test_found, test_chain, test_less_clutter, test_fresh_user.
- 2026-12-10 · FI 3 - a template keeps a plot's bins, bands, spectrogram top, axis limits, legend and order marks (the speed signal by name); optional fields, old templates unchanged. Checks: backend pytest, Vitest; e2e test_template_tabs, test_object_templates, test_templates_recent_badfiles, test_hist_contour.
- 2026-12-10 · FI 10 - command / response pairs across groups (`cmd.pos_cmd` / `plant.pos`, one candidate only) and ArduPilot's bare D (`CTUN.DAlt` / `CTUN.Alt`), in both twins. Checks: backend pytest, Vitest; e2e test_found, test_maps_names_pairs, test_report_parts, test_setpoint_pairs, test_setpoint_style, test_signal_pairs, test_thresholds, test_tuning_tools, test_welcome_cards, test_chain, test_less_clutter, test_fresh_user.
- 2026-12-10 · FI 11 - a few whole-number levels are read as a state only when the name does not say measurement (a physical unit, temp / alt / pressure...); a state's word wins. Checks: backend pytest, mypy.
- 2026-12-10 · FI 9 - the spike finder finds a burst up to a quarter second whole (widths to 32 samples, holes closed, the level outside checked) - a test with bursts of 1..25 samples, flat, noisy and bumps. Checks: backend pytest.
- 2026-12-10 · FI 8 - `[[differences]]` on files whose clocks do not overlap says there is no common time and offers the align (was "the same in every compared signal"). Checks: backend pytest.
- 2026-12-10 · FI 7 - a DBC's multiplexer switch is marked (`Signal.role` "mux") and the automatic checks skip it - the CAN example's "Thermal.page oscillates" is gone. Checks: backend pytest, mypy; e2e test_welcome_cards -k can_bus.
- 2026-12-10 · FI 1 - the guide line is one short sentence: `<key>Line` en + he for every step and last line (at most 100 characters, a Vitest over every example), the long words its tooltip, the step count as dots. Checks: quick_check; e2e test_checks_view, test_cursor_labels, test_file_colours, test_folder_of_recordings, test_fresh_user, test_hist_contour, test_less_clutter, test_messages, test_plot_room, test_report_parts, test_report_templates, test_study_demo, test_welcome_cards, test_workflows.
- 2026-12-10 · FI 15 (with MS) - `[[messages]]` reads a stream of NMEA-like text (a table by sentence id, bad
  checksums; the GPS example's report shows it); a `.svdecode.json` beside the recording is offered; a layout template
  carries the message streams of its files and decodes them on the next one. Checks: quick_check, e2e test_messages,
  test_channel, the template files, welcome cards serial / gps.
- 2026-12-10 · MS7 - a `.pcap` / `.pcapng` opens as one byte signal per UDP / TCP stream (bytes at their packets'
  times); a raw dump (`.raw`, `.dump`, a non-ArduPilot `.bin`) as one byte signal; `signalviewer-cli messages` decodes
  by a structure or a template with CI exit codes and JUnit. Checks: quick_check, backend tests, e2e test_messages.
- 2026-12-10 · MS5 - *Import a definition…* (step 3): a C header, an ICD table (CSV), a MAVLink XML (its CRC with
  crc_extra checked) - in the frame found when the file has none. Checks: quick_check, backend messages tests, e2e
  test_messages + test_channel.
- 2026-12-10 · MS3 - a 2-4 byte length (2-byte found by itself), a 2-byte id, one id's layouts chosen by a mode byte
  (`when`), arrays (`count`: a number or a field; `stride`) - backend, guided view, form. Checks: quick_check, backend
  messages tests, e2e test_messages + test_channel.
- 2026-12-10 · MS6 - a field marked as the sequence counter (any width, wrapping) or the device's time (tick found by
  itself), both found in a proposed structure: <msg>.timing.lost / .delay, the panel's words (missing, repeated, delay,
  drift ppm). Checks: quick_check, backend messages tests, e2e test_messages -k timing, test_welcome_cards -k serial.
- 2026-12-10 · MS-T - the timing's shape in words: per message, one rate (its jitter) / two rates / bursts / no steady
  rate and the messages lost in gaps - beside each message in step 4's list, on its interval histogram; the serial-link
  guide's step 2 opens the RX timing. Checks: quick_check, backend messages tests, e2e test_messages -k timing,
  test_welcome_cards -k serial.
- 2026-12-10 · MS4 - *Find bytes* (hex, ?? any byte) in the whole stream: count, rhythm, the message each place is in,
  the first places with their context; *Save the messages as a table…* (CSV, every message, bad ones marked). Checks:
  backend test_msginspect 8 (2 new), tsc; e2e test_messages (25, one new) + test_channel (6).
- 2026-12-10 · MS2 - byte stuffing (SLIP, HDLC 7E / 7D, COBS) undone before framing, found by itself (no false find
  on any example's byte-like column, random bytes, a measurement or a few cycling states - the drones' `wind` was one
  until the length / variety rules), or chosen in *Framing ▸ Stuffing* / the structure. Also fixed on the way: the
  report's structure table would have raised on a 4-byte checksum (`msg_last` had two entries). Checks: backend
  messages tests 137 (test_stuffing 9 new), mypy; e2e test_messages (24, one new) + test_channel (6).
- 2026-12-10 · MS1 - a checksum by its parameters (owner: "continue first with MS"): a CRC other than the seven fixed
  schemes read as no checksum. `bytestream.Check` resolves a name or a structure's dict; ten CRCs of the catalogue
  (their check values tested) found by themselves, any other by width / poly / init / refin / refout / xorout / order;
  `to` beside `from`. The form: the presets and *CRC by its parameters…*. Checks: backend messages tests (128),
  test_bytestream +17, tsc; e2e test_messages (23, one new) + test_channel (6).
- 2026-12-10 · FI 5c - *Where it would land if it fell now* offered two of the ballistics example's seven map objects.
  Cause: fallToGround's `flying` kept a track only if `cls !== "other"` - every track whose name has no truth /
  navigation / receiver word (ballistics: met, vacuum; bridgeInspection: simulation) was dropped, and marked points
  (target, impact, waypoint) were left out silently; nothing depended on the active file. Reproduced on ballistics
  (offered model, radar; left out met, vacuum + 3 aims), reportDemo / gncEndToEnd (all their tracks offered; the
  waypoint with no altitude and the target hidden), bridgeInspection (simulation dropped), canBus (one GPS track: not
  asked). Fix: `fallPick.ts` lists every object with its reason (marked point / no altitude / a prediction / its file not
  open), `chooseMany` greys those with the reason beside them and has *All (n)* / *None*; the points in one commit (one
  Ctrl+Z), the message's Undo removes the made signals too. Checks: Vitest fallPick (3) + all 467, quick_check green
  (tsc, oxlint none new, backend pytest 1988, mypy); e2e test_maps_names_pairs (10, one new: 4 tracks from 2 files),
  test_chain 4, test_map_objects 11, test_globe3d 20. Looked at the dialog on ballistics in en (dark) and he (light).
- 2026-12-10 · EX-b (branch claude/ex-gnc-bridge-examples, a separate session): `gncEndToEnd` and `bridgeInspection`
  to the bar - FI item D closed. Each opens on a layout of four tabs in the UI's language with its written report
  (`gnc_end_to_end/mission_run.template*.json`, `mission_run_report*.md`; `bridge_inspection/bridge_inspection.template*.json`,
  `bridge_inspection_report*.md` - new generators make_gnc_layout.py, make_bridge_layout.py in GENERATORS; no existing
  file's bytes changed), a guide line of three steps (gnc: Checks, the truth's track continued to the ground on the
  example's map, the report; bridge: the site's bodies, points and 3D model on the maps, Play, the report), a docs page
  en + he. What a template cannot carry and so is a step: the site (a 3D model's place holds a full path) and a
  derived track. Touches: fs.py EXAMPLE_SETS (13 layouts), demoGuide.ts (+ test: every example has a line),
  i18n welcome / templates (en + he), test_backend (the count), e2e test_welcome_cards (the two in LAYOUTS, a
  walk-through each), test_chain (the example's written report put aside before the ready report *End to end* is
  asked for - a ready report never replaces a written one). Checks: backend pytest 1988 passed + the two new files,
  mypy clean, mkdocs --strict, tools/quick_check.py all green (Vitest 464); e2e one file per process - test_chain 4,
  test_maps_names_pairs 9, test_welcome_cards 37, test_fresh_user 8, test_workflows 28, test_capabilities 2,
  test_thresholds 1, test_first_minute 6 (the whole suite was not run again: it ran at the end of EX, the day before).
  Found by the walk-through: `{{ max(6dof.alpha) }}` is filled by the command line and not by the app's page (a name
  that starts with a digit) - the report writes such names in braces, `{6dof.alpha}`; the page's reader is worth a fix (FI). Seen with tools/view_example.py in en and he:
  this sandbox has no GPU and no map tiles (the offline base layer only, "Reduced quality"), so the 3D pictures show
  the tracks, the bridge's outline and labels but not the scene as a user's machine draws it - to be looked at by the
  owner. Merged into main on the owner's word (2026-12-10).
- 2026-12-10 · End of the round EX (+ FI 5b): the whole e2e one file per process - 121 files, 695 passed, 5 failed in
  three files: test_report_mixed (1, under load - 2 / 2 alone), test_start_empty (the six cards' new descriptions ran
  to three lines and pushed the second row under the status bar at 1411 x 885 - shortened to two lines, en + he; 4 / 4),
  test_map_memory (the globe has a fourth postRender listener since FI 5b, the names following the camera - measured
  constant over four openings and gone when the map closes, the bound raised from 3 to 4; 3 / 3). After those two
  changes, run again alone: test_welcome_cards 33, test_fresh_user 8, test_first_minute 6, test_capabilities 2,
  test_workflows 28, test_globe3d 20, test_offline_map 10, test_report_mixed 2. quick_check's parts green (tsc, oxlint
  none new, Vitest 464, backend pytest, mypy), `mkdocs build --strict` clean. Pushed to main (owner: "and then push
  to main").
- 2026-12-10 · FI 5b - country borders and names on the 3D map (owner: "what about the Offline map itself? There are no
  borders there"): the Borders switch did nothing on the globe. geoMap.ts holds the one stroke for the flat map and the
  globe (borderRuns / strokeBorders) and the one rule for names; globeBorders.ts draws the borders into the offline
  map's tiles (a layer of their own only over a photo - a separate layer cost the light mode 40 % of its frame rate)
  and the names as labels by the camera's distance, in the UI's language; colours are --map-* variables. Built by a
  sub-agent in a worktree, cherry-picked. Checks there: quick_check green; Vitest geoMap.test.ts (11); e2e test_globe3d
  20 (new test_borders_and_names_on_the_3d_map), test_offline_map 10, test_map_objects 11, test_needle 2. Looked at:
  dark / light, en / he, street scale to the whole earth, the offline map only (no online tiles in the sandbox; GPU
  mode not seen). Noticed, not touched: the places' ranks in /api/basemap/places put small towns before capitals.
- 2026-12-10 · EX - the examples put in order (owner: "map the abilities, propose the comprehensive examples, then do
  it"; "the old examples cleaned and renewed... to show the abilities precisely and in a modern way"). The list: the
  spec's second proposal - 17 examples in six groups (*EX - the list built*). How: seven sub-agents by area built the
  data, the layout templates (en + he), the written reports, backend tests and docs pages, never touching the
  frontend and proposing their guide lines; one agent integrated the frontend (ExampleId = the 17, exampleTasks.ts
  with the groups and FEATURED, demoGuide.ts - 15 guide lines, labels in one style in i18n/welcome.ts, capabilities
  re-pointed) and walked every guide; one synced the docs (docs/examples/index + a page per example, README, GUIDE);
  two brought the e2e tests and the tools in line and remade the pictures. New data: bench/pump_run_08 (a worn
  impeller), investigate/heavy_payload_new_props, engine_dyno/runup_vibration (2 kHz), serial_link/power_uart +
  link_tx_rx_day2 + link.svdecode.json, gps_nmea/city_drive*, can_bus/vehicle.log + .dbc; generators for the Sweeps
  tables and the drones. Fixes met on the way: a condition on a state's text on a file without the signal = missing;
  `{file.csv:Roll}` from the command line; viewer.js with a contour / histogram plot; a report's `{{ }}` value by a
  name without its unit; `[[requirements]]` beside a tab named Requirements. NOT at the bar: `gncEndToEnd` and
  `bridgeInspection` - their sub-agent was stopped by the model's safeguards; a separate session (*Signal Viewer -
  EX: the GNC and bridge-inspection examples to the bar*, branch claude/ex-gnc-bridge-examples) works on them. Old
  files stay in examples/ (tests read almost all of them). Pictures: the six cards and scenes 14 20-24 32 33 38-43 52
  58 59 62 remade; the map scenes (05 28 31 44 46 54) need the internet - not remade (54 kept as it was). Checks:
  backend pytest, mypy, Vitest (464), oxlint baseline, mkdocs --strict; the e2e files of every area one at a time by
  the two agents (their reports: all pass after the two template bugs were fixed); the whole suite: see the next line.
- 2026-12-09 · End of the round MV + BL: the whole e2e one file per process - 121 files; two were disturbed by an
  edit of frontend/src while the suite ran (test_maps_names_pairs 9 errors, test_messages 2 errors: *Connection
  refused*, the rule in CLAUDE.md) and pass alone afterwards (9, 22); test_chain (4) and test_welcome_cards (16) ran
  again after the last frontend change (MV6). quick_check green, `mkdocs build --strict` clean. Pushed to main (owner:
  "as soon as the agent finishes, push to main"). EX and MS go on in the session *Signal Viewer - EX: the examples
  put in order*.
- 2026-12-09 · BL - the ballistics lecture example (owner, Hebrew: the course 86201 - "an example of a ballistic-flight
  model that I check in the app and then explain to the students through the display and the report; a tidy model
  ready for the lecture, with a report made automatically by the app; you may manage sub-agents on lower models and
  check them"). A sub-agent built it from a written brief (ROADMAP BL for what and where); reviewed here: the model's
  source, the numbers (45°, 800 m/s: vacuum 65.3 km, the model 22.2 km, the radar 21.1 km, the model with met 21.4 km),
  the app's tabs and both reports by eye. A second sub-agent checked the docs against everything since v1.48.0 (README,
  GUIDE en + he, features, reports en + he) and looked for files nothing uses - none certain, nothing deleted.
  Checks: see the round's end below.
- 2026-12-09 · MV - the maps' trail, the attitude view, Continue to the ground (owner, Hebrew: "the attitude view
  should offer the objects already set on the map; I tried to change the icon there and it always stays the same";
  "the trail slider should always be there, under the map's time slider, as in Tacview, and the whole track if
  wanted - also when the map is exported to the report"; then "continuing the track for the crash model should be tied
  to the objects - a recording with the physical model and the GPS: sometimes all, sometimes some - a choice?").
  ROADMAP MV1-MV5 for what and where. Callers read: TrailRow (Timeline only), mapSpan / withTailPreview (GeoChart,
  Globe3D - unchanged), geoSpec (plotSpec: reports, pictures, Confluence), svTrail (map.html, scene3d.html), BODY
  (AttitudeChart only), continueToGround / shadowImpact (PlotView's menu), promptDialog (Overlays). Checks: tsc,
  Vitest mapObjects / attitude / mapTail, pytest test_round_n_templates + test_hidden_objects, e2e
  test_maps_names_pairs (9) and test_live_report (6) green; quick_check and the whole suite: see the round's end below.
  Then (owner: "fix it also in *what if it crashed now*; they are almost the same - keep only that one with the choice
  of the model; it opens another plot of the height etc. - no need, only on the map"): one command on the map's menu
  (ROADMAP MV5), no tab. e2e test_maps_names_pairs (9), test_chain (4) green.
  Then (owner: "the lecture's model put in an atmosphere model - can completing the motion use it, with an estimate of
  the drag, to be more exact?"): ROADMAP MV6. pytest test_chain + test_identify green.
- 2026-12-09 · IN - an inspection mission end to end, the model against reality, the physical model from the flight
  (owner, Hebrew: his paper *Inspection planning under execution uncertainty* as the example - a drone inspecting a
  bridge, a simulation and a field test; then "my physical model does not always match reality - add checks", then
  "what about the 6-DOF's own physical model - can the experiment strengthen the models, something automatic?").
  ROADMAP IN1-IN7 for what changed and where: the ninth stage *Mission* from a site file (svcore/site.py), an area
  place with a top height as a body on every map, `[[chain fidelity]]`, `[[chain identify]]` (svcore/identify.py),
  the example `examples/bridge_inspection/`, docs/inspection.md (+ he). Found on the way and fixed: a multirotor
  flying sideways had its angles read as radians (`_att_rad`); the site file is also looked for one folder up (a
  Monte-Carlo folder). Sub-agents (a smaller model, the owner's request) did the places / bodies part, the example's
  generator and the Hebrew guide; reviewed here (the generator was sent back once: its first data was not physical).
  arxiv.org is not reachable from the cloud sandbox: the paper was not re-read, the example follows its idea, not its
  numbers. Checks: `tools/quick_check.py` all green (tsc, lint baseline, Vitest 430, pytest 1901 passed, mypy);
  `mkdocs build --strict`; e2e: test_chain.py (with the new bridge test), test_map_places_story_export.py,
  test_maps_names_pairs.py, test_map_objects.py, test_report_parts.py - all green. The whole e2e suite was NOT run (the
  round is not merged: on branch `ccr-d1c4b8d0-4j7ax8`). Not done: the welcome card's picture of the new example;
  the reports' pictures in the docs.
- 2026-12-09 · IN8 + IN9 (owner, Hebrew: is it clear what to record; should the report open with what is checked and
  how; does the crash model estimate drag; can an OBJ / CAD model be placed like an object; "show me the bridge in
  the report", "push everything to main"). ROADMAP IN8, IN9. `[[chain method]]` opens the ready End to end report;
  the fall uses the recording's own drag when no parameters file gives one; a 3D model (OBJ / STL) is a place with
  an origin, a heading and a scale, in the app's maps, in a site file (checked or look-only) and in the report's new
  3D scene of the mission. What to record was already in the guide (the table per stage and the end-to-end header):
  no second mechanism added, the report's opening points to it. Pushed to main (owner's word).
  The whole e2e suite after the push, one file at a time (121 files, 659 passed; the sandbox restarted half way, the
  rest was run after it): one real failure, fixed forward - test_welcome_cards counted 28 examples in Help, the bridge
  inspection makes 29; test_sweeps_assumptions failed once and passed alone (4 of 4).
- 2026-12-09 · AR51 - the automatic report read as its reader (owner, Hebrew: "is there still something to improve in the
  automatic reports? If so, fix"). ROADMAP AR51 for what changed and where. Two fixing sessions (worktrees), reviewed and
  merged; added in review: a Hebrew paragraph that opens with a name is right to left (page, PDF, Word), a stretch plot
  keeps its limit lines in view, `report --runs folder/*` skips a notes file instead of failing, the *Made X* message
  goes when its signal is deleted (the one failure of the whole e2e run after AU51-L: 121 files, 676 passed, 1 failed -
  test_features::test_O02, two Undo buttons - fixed). Checks: see the end of this line's round in git (quick_check, the
  report / chain / thresholds / Checks e2e files).

- 2026-12-09 · AU51 - the existing features gone over as a first-time user (owner, Hebrew: "read the app, complete and fix
  whatever is needed so that at least the current features feel whole, closed and friendly; give lighter models what can
  be split, check the changes at the end"; then "check also files worth cleaning"). Seven read-only audits on the running
  app (shell and files, plots, analysis, maps and 3D, report and templates, Sweeps, messages and Live), each finding
  reproduced with a screenshot; then one fixing session per area in its own worktree, merged into `round-audit` and
  reviewed. Fixed: the CHANGELOG's *Next* list (about 55 findings). Added in review: *Apply to other files* does not carry
  the saved zoom to another recording; the autosave follows a zoom-only change; every pyserial URL stays a serial name.
  Not built, said: Undo of *Create signal* removing the derived signal and *Time axis…* on the undo stack (both change
  data on the server - an undo that waits for the server is a new mechanism); the start card timing out; a histogram of a
  state signal; the 5-signal message plot at 1280x720. **Open - the Report area**: its fixing session stopped after two
  commits (the `{{ }}` error, `tol xx`); left: the Report screen's columns ~196 px tall at <= 1100 px (the inline
  gridTemplateColumns in ReportScreen.tsx overrides panels.css:137), a bad / oversized logo's silent 400 in Settings ▸
  Reports, no "open a recording" hint in a report with no data, English server text in Hebrew reports (checks.py:202,
  chain.py:1346), dotted names in `{{ }}`. Cleaning: the repository had no temporary, backup or ignored-but-tracked
  files; removed `frontend/public/icons.svg` (the Vite template's sprite) and `tools/measure_e2e_memory.py` (referenced
  nowhere). Checks: quick_check green on the merged branch; the whole e2e one file per process - 121 files, 674
  passed, 2 failed, both from this round and fixed forward: test_map_smooth (the autosave's new zoom / cursor
  subscription rendered the app on each playback frame - now a store subscription outside React) and
  test_features::test_E01_E02 (the new open-over-unsaved prompt - the test answers it); re-run green with
  test_unsaved_close, test_workflows. By eye: Hebrew dark at 1280 and 1000 px, the Settings search, the Found bar's chip.
- 2026-12-09 · AU51-R - the Report area's rest, done in the main session (owner: "fix what you can in the reports part",
  "do not leave things open"): ROADMAP AU51-R. Checks: tsc, Vitest 428, the report backend tests, mypy; e2e
  test_report_parts, test_report_doc, test_findings_report, test_live_report, test_settings, test_chain - green. By eye:
  the Report at 1000 px (stacked, full height, the no-data line) and at 1280 px (three columns, the splitters), the logo's
  message.
- 2026-12-09 · AU51-L - the round's leftovers closed (owner: "in general do not leave things open"): everything the AU51
  Log line said was not built or left to the owner - ROADMAP AU51-L. Two fixing sessions in worktrees, reviewed and
  merged; added in review: the Time axis message is tied to the workspace (`undoesWs`), since its Undo puts the saved
  workspace back. The three pictures were found useful and embedded, not removed. Still as it is, said: a Hebrew file
  whose header has only single Hebrew letters is read as Windows-1252 (Import options has no encoding choice); the
  *Made X* Undo removes the signal made, not copies linked into other files; a saved PDF / Word is not opened from the
  app (HTML only, by design). From here commits keep the owner as author with the session as committer (signed), so
  GitHub shows them verified; the round's earlier commits on main were pushed with the owner as committer. Checks: see
  the next line.

- 2026-12-08 · R50 - the automatic report reviewed before 1.50 (owner, Hebrew, translated: "go over the main things, mainly
  the automatic report, and see whether it can be upgraded; finish when the version can be released"; then "think also how
  it looks on a general recording, not necessarily ArduPilot"). Made on seven examples (the report demo, one and two files,
  en + he; the end-to-end chain; a copter log; a UAV CSV; a pump's bench run; an engine dyno) and read as pictures. Found
  and fixed: (1) a dyno's `Throttle_pct` (whole numbers swept 10..100) taken for a byte stream and left out of the
  statistics - `bytestream.is_measurement` (nine of ten samples within 2 of the one before; a name like rx / uart still
  decides); (2) `[[overview | plots N]]` was documented and refused (`options`); (3) What to look at filled by one event -
  `_flag_highlights`: a signal's repeats one line, signals flagged within 2 s one line; a moment's largest error left out
  when `[[tracking]]` says it (`Part.hl(key=, weak=)`); "and N more"; no dot inside the list's dot; (4) the automatic
  report did not have the requirements' verdict, the Checks panel's findings or the chain. Built: the part `[[health]]`
  (written by the page - the sentences are the Checks panel's, `reportDoc.ts healthText`; Markdown in place, `sections` in
  a LaTeX report; its findings to `[[summary]]` through the item's `highlights`, `expand_all`); `readyText("auto")` =
  requirements (a checks file), overview, health, scenario, messages, tracking, navigation, `[[chain table]]` (a chain),
  differences; the full-test template has `[[health]]` too. For any recording: `[[states]]` writes each signal's mean in
  each state of the file's first state (`rp.state_means`, time-weighted, all samples; counters, states and byte streams
  left out; 12 signals, 8 states) and shows a state written twice once; `[[overview]]` of one file plots every signal,
  those of one bracket unit that show in one range together (`rp.plot_groups`), 8 plots; the spike flag also takes a
  burst of up to 0.25 s / 16 samples with sharp edges (`overview.scan`: a pump's ten-sample pressure jump was in no list;
  an attitude doublet is not one - checked on the examples: the doublets flight 0 flags as before). Callers read:
  `overview.scan` (Store.overview -> the strip, moments), `is_byte_stream` (quality, files route), `find_streams` (scan,
  overview, messages), `summary` / `expand_all` (reportdoc.resolve, reportlatex). Tests: backend test_report_parts (+7),
  test_overview (+1), test_quality; Vitest reportReady (+1), reportDoc (+3); e2e test_report_parts (+2: the pump's
  automatic report, a flight log's `[[health]]`). Checks: quick_check green; the whole e2e one file per process - 120 files, 665 passed, 1 skipped (LaTeX: no TeX here), 1 failed under load (test_sweeps_flow: 40 / 40 alone); mkdocs --strict; validation page; pictures 48-51 refreshed. Pushed to the branch claude/report-auto-1-50 (this session's push to main was refused): the owner merges it, then tags. Not done, said to the owner: a
  numeric signal held at a few levels (a dyno's RPM steps) is not yet read as the test's steps; the command line does not
  make the automatic report (the `[[ ]]` resolver is the page's).
- 2026-12-09 · R50-9 - the owner, after the automatic report of the end-to-end example (Hebrew, translated): "will the
  automatic report fit the general case? what does a magnetometer's bias mean - against the 6-DOF? can the user control
  the thresholds? are there models where such values are sound?", then: "if there is a limits file the user must know of
  it and control it from the app itself. In general everything must be known to the user in the app and controllable
  there. Fix it all and only then we tag." Found: the report's `[[chain]]` ran with the defaults whatever Settings said;
  the sensors' bias / delay / gap, the model's sign rules, a flight log's health limits and the any-data check's were
  constants; a magnetometer was compared with the truth's yaw with no declination. Built: every one an option with a
  default (`chain.DEFAULTS` + biasAlt / biasHeading / biasSpeed / biasRange / biasPos / sensorLag / sensorGap / magDecl
  / modelSigns, `health.DEFAULTS`, `autocheck.DEFAULTS`); `svcore/thresholds.py` (defaults < the user's < the
  recording's file `<name>.thresholds.json` / `thresholds.json`; load / save / resolve with what changed and from
  where), `app/thresholds.py` (the user's = ui_settings.json `autoEvents`, read by the server - one truth for the
  Checks panel, End to end, the report and the command line; `words` for a report; `--thresholds FILE`); endpoints GET /
  PUT / DELETE `/api/runs/{id}/thresholds`; the health sentences take their thresholds as values (`{warn}`, `{lo}`…);
  Settings ▸ Events found by themselves drawn from one table in eight parts (negative values, units left-to-right in
  Hebrew); Checks ▸ *Thresholds of the automatic checks* (`ChecksThresholds.tsx`). Named "thresholds" because
  "limits" is a signal's lo / hi here (I first wrote over `svcore/limits.py` - restored from git before anything ran
  on it). Decided, said to the owner: no per-finding "accept" list (the file states the vehicle's thresholds; the
  model's sign rules have a switch), a file's numbers are changed through Settings (take - change - write back).
  Checks: quick_check green (Vitest +3, pytest +9: tests/test_thresholds.py); e2e alone: test_thresholds (new),
  test_chain, test_settings, test_checks_view, test_space_and_settings, test_report_parts, test_workflows - green;
  mkdocs --strict ok. The whole e2e after it, one file per process: 121 files, 669 passed, 1 skipped (LaTeX: no TeX
  here), none failed.
- 2026-12-09 · R50-6..8 - the owner (Hebrew, translated): "let the command line make a report. Also handle the
  automatic report with several runs, with all kinds of options to compare them, including templates that can be added.
  Say a case where one wants to understand why a certain result value is different in some of the runs and what
  characterises those runs, by the recording or in sweeps." Built: `svcore/apart.py` (which runs are the different ones -
  a rule or the largest gap; every other number asked whether exactly those runs sit apart: non-overlapping ranges
  first, then a clear lean; text columns; the odds of a chance separation; rank correlation when there are no two
  groups); `app/reportparts_runs.py` - `[[runs]]`, `[[runs why]]`, `[[runs OP SIGNAL [rule]]]`, `| pattern`, and
  `[[sweep why COLUMN [rule]]]` on the whole table; the ready report *Several runs* and the parts in the library
  (reportReady.ts), in the automatic report from three files (`[[runs why]]` from five); `[[health]]` is a server part
  now (`app/reportparts_health.py`, the health route reads the same function; sentences copied from the page's strings
  by `tools/report_words.py`, a test keeps them equal) - the browser special and `healthText` are gone;
  `app/autoreport.py` + `signalviewer-cli report --auto / --runs / --doc`, `signalviewer-cli why`. Touched and read:
  `expand_all` / `_one` (reportdoc.resolve, reportlatex), `options`, `sweepRef` (reportDoc.ts, sweeps/reportPart.ts),
  the reference pattern in prepareDoc (a single `]` now allowed inside), `cmd_report` (batch_reports unchanged).
  Tests: backend test_apart (11), test_report_runs (7), test_autoreport (8); Vitest reportReady (+2, the shared
  fixture), reportDoc (health tests replaced by 2); e2e test_report_parts (+1: ten flights, *Several runs*, a
  result with a rule), test_report_templates (+1: `[[sweep why crashed == 1]]` on the tuning table). During the round,
  from the tuning example: a third kind of answer - *one value* every different row shares (a parameter's setting) and
  the count of the others that have all of them together (the corner of the grid where it happens). Checks:
  quick_check green (1817 backend tests); e2e run one file per process: test_report_parts, test_report_templates,
  test_report_doc, test_report_mixed, test_findings_report, test_report_brand, test_checks_view, test_sweeps_across,
  test_sweeps_decision, test_features, test_workflows, test_event_navigation - all passed; mkdocs --strict. Then the whole
  e2e, one file per process: 120 files, 667 passed, 1 skipped (LaTeX: no TeX here), 1 failed under load
  (test_what_changed: 13 / 13 alone). Not built, said to the owner: a state signal's share of time as a
  number, several numbers together, a control inside the Sweeps area.
- 2026-12-09 · N16b / N16c - the owner's additions during the round (Hebrew, translated): "in the report's screen, control
  the panels' sizes"; "the 6DOF template lacks examples of thrust, moments of inertia and CG"; "a log cut by a crash -
  complete the expected flight to the impact, ballistic"; "from a given time too, even where there is recording"; "a
  shadow track over the object's that keeps saying what would happen if a ballistic flight began now"; "mark the events
  the checks found and show them in the report"; "ballistic means simply a ballistic flight to the impact, angles do not
  matter". Built: `svcore/ballistic.py` (a point mass - gravity, drag from a ballistic coefficient, an exponential
  atmosphere; `fly` RK4 from one state, `impacts` every sample stepped together) as the derived op "ballistic" (out lat /
  lon / alt / speed, impact_lat / lon / fall / dist; params from, ground, bc); chain: `end_of_recording` (a track ending
  >10 m above its start and moving: doubtful, where / when it lands, drag from the model file) and the 6-DOF's mass
  properties (6dof.thrust / Ixx / Iyy / Izz / cg_x: thrust >= 0, inertia physical, CG in the model's limits); the example's
  sixdof part has them (thrust from the model's table). App: `fallToGround.ts` - the map's ⋯ ▸ *Continue to the ground
  (ballistic)…* (From = the cursor or the end, a ballistic coefficient) and *Where it would land if it fell now…* (a moving
  impact point, aim "impact", and a tab with the time to the ground); End to end adds the fall by itself. LogPanel: ☆ per
  event / *Mark the warnings* -> notes with status "open" ([[findings]]); the ready End to end has *The events marked as
  findings*. ReportScreen: the lines between the library, the text and the preview dragged (← →, double click; localStorage
  sv.rdCols). Docs (maps-and-3d *Continued to the ground*, features, reports, limitations, README en + he), CHANGELOG
  1.50.0, picture 65. Checks: test_chain (pytest 24), Vitest 410, quick_check all green, e2e test_chain (3: the fall, the
  shadow, marking, the splitters), test_found, test_maps_names_pairs, test_report_parts, test_report_doc,
  test_event_navigation, test_findings_report, test_settings, test_space_and_settings, test_report_mixed.
- 2026-12-09 · The whole e2e suite (120 files, one per process) ran before the additions above: all green but
  test_features (the Ctrl+K fix above), test_confluence_copy (pre-existing - fails on 41c935b too: `inner_text()` of an
  off-screen button is empty; the test reads text_content now, 6 / 6), test_sweeps_across and test_report_mixed (green
  alone - the backend was edited under the running suite), test_map_objects (the UI rebuilt under it; 11 / 11 alone).
- 2026-12-09 · The whole e2e suite (round end, before the version): test_features::test_templates_share_mode_lane_and_
  compare_views failed - not N16: since N15 Ctrl+K "template" put the ability *Templates* first, so Enter opened the map
  of abilities, not the library. Fixed forward: the palette lists the commands that match before the abilities
  (CommandPalette.tsx); the test and test_capabilities green. The example's description (Help ▸ Examples) says what it
  has now. test_map_objects' 11 errors were the UI being rebuilt under the running suite (11 / 11 alone).
- 2026-12-09 · N16 step 6 + release 1.50.0 prepared (the owner: "finish with a new version"): docs (features, reports'
  parts table, limitations, index, naming intro, README en + he), the version in the five places + install.md, CHANGELOG
  `## 1.50.0` with highlights, the validation page; picture scene 61 updated (the stage tabs) and a new scene 64 (the
  report's final table). The example's report made outside the app (PDF / HTML) showed the PDF's tables printing long
  cells over the next column: `reportdoc.table_layout` now narrows the widest columns and wraps their cells, each row as
  tall as its lines, pages split by lines (test_report_parts / test_report_doc green); [[summary]] says a finding once;
  the chain's highlights per stage; the 6-DOF's event plotted around it.
- 2026-12-08 · N16 steps 2, 3 (backend), 5: `svcore/chain.py` (plan from the names - chain_names.json, now read by
  the server and by naming.ts GUIDANCE_WORDS; check per stage - see ROADMAP N16), `app/reportparts_chain.py` (run_chain
  on the Store, the reasons' words en + he so the app shows the server's words, `[[chain STAGE]]`), POST `/api/chain`,
  scan()["chain"]. The example regenerated with six new parts (own random stream: platform_run.csv and every older
  recording byte for byte the same - checked) and a model file; each planted fault is the only error in its stage
  (test_chain). The guide's section *What to record at each stage* (docs/naming(.he).md rewritten with SV_WRITE_NAMING),
  six new rows in Name your signals. Checks: test_chain, test_naming_recording, test_example_data, test_report_parts,
  found.test / namingGuide.test, tsc, mypy, quick_check.
- 2026-12-08 · N16 step 4 (the app): `chainTabs.ts` (pure: a tab per stage from /api/chain - each element a plot titled
  with its status mark, the command dashed under its response, a sensor beside its truth, the mode a lane; Vitest
  chainTabs.test) drawn by found.ts endToEnd (the N9 tabs from the names stay the fallback), the toast with the counts and
  *The report with the final table*; gncLayers now the chain's stages (the find needs a loop, a sensor or a mixer besides a
  truth and its navigation). The Report: category *The chain end to end* ([[chain]], [[chain table]], a part per stage),
  ready report *End to end* (ReadyId "chain": the scenario, a section per stage, the final table) and [[chain]] in the
  full flight / test template. Settings ▸ Events found by themselves: the chain's bounds (roll, alpha, nz, body rate,
  overshoot, waypoint radius, cross-track, miss) - settings saved before them still load (withAutoDefaults). quick_check:
  tsc, Vitest 405, pytest 1780 + 16 skipped, mypy (one Optional fixed after).
- 2026-12-09 · N16 e2e: new `tests/e2e/test_chain.py` (the example's End to end: a tab per stage with its mark, ctrl.q's
  plot - the command dashed, the mode lane; the toast's 6 errors ▸ the ready End to end ▸ the preview's final table with
  each planted fault; Name your signals' six rows and the end-to-end header; Settings' defaults); test_maps_names_pairs
  (the stage tabs) and test_found (18 naming rows) updated. Ran green after the push: test_chain, test_maps_names_pairs,
  test_found, test_report_parts, test_settings, test_space_and_settings, test_capabilities.
- 2026-12-08 · N16 started: the plan sent to the owner (Hebrew) and written in "Next session - start here" with his three
  additions (each stage sound on its own; the path against waypoints / target; the 6DOF on its own; a model-data template
  checked physically). Step 1 DONE (1863d37): text copy in the desktop window - pywebview `text_select=True`, controls
  `user-select: none` (index.css), test_splash asserts it. `svcore/chain_names.json` committed (the chain's words, not
  read by code yet). Handed over for context.
- 2026-12-08 · N15 (owner: "the app has many abilities but it is not clear how a user can get to know them all - design
  it well, propose an idea and build it"; the naming guide more prominent). Proposed and built: one list of abilities
  (capabilities.ts, 26 in 7 groups by task) shown three ways - the map *What can it do?* (what / where / Show me / Open,
  a search), a *Get to know it* row on the welcome screen (Prepare your recording, What can it do?, Tour, User guide) and
  Ctrl+K; Help's first item. test_start_empty (UR5: six examples in view at 1411 x 885) failed at first - the row made
  compact and the drawing hidden on screens under 960 px tall. Checks: tsc, oxlint (none new), quick_check green, e2e
  test_capabilities 2, test_start_empty 4, test_welcome_cards 15, test_calm_screen 12, test_file_help_menus 2,
  test_tour 2, test_workflows 28; screenshots en / he, dark / light, 1600 x 900 and 1411 x 885.
- 2026-12-08 · N14 (owner: the trail near the time, as Tacview's row under the time slider; at once, not only after
  Play; with the modes' colours; a mode that shows the whole track): TrailRow under the timeline for every map of the
  tab (off = the whole track, on = up to the object: slider, seconds, the rest faint); the map bar's slider and ⋯ ▸ Trail
  removed. Bugs: with no time yet mapSpan drew the whole track (now it ends at the recording's end, where the objects
  stand); the 3D coloured track was never cut (now a line per colour stretch, cut each update). The owner's "attitude
  plot not found": it exists (plot type *Attitude* / Hebrew *כיוון (זוויות)*, and a map's ⋯ ▸ *Attitudes in one place*) -
  told him where. Checks: tsc, oxlint (none new), vitest mapTail, e2e test_maps_names_pairs 8/8, screenshots of the
  ArduPilot example (coloured by MODE.Mode: off, 40 s with no time, at 120 s, the rest faint).
- 2026-12-08 · DONE: the map pictures with the internet (the three tile hosts answered after the owner allowed them; at 21:15 they were still refused). `SV_SAT_WAIT=25000 python tools/make_readme_media.py --only 63 05 28 31 44 46` - 05, 28, 44, 46 (film), 63 with OpenStreetMap / Esri photos; 31 first timed out on `.track-key`: the example's step line (RV5) left the map pane 319 px high, under the 320 px small-pane limit, so the colour key was a *Colours* chip - the scene now closes the line (`demoGuide: null`). Then `tools/make_social_preview.py` (it crops `00_hero.png`, not 31 - CLAUDE.md and sv-media said 31, corrected). Each picture looked at. No app code changed: no e2e.
- 2026-12-08 · R1b (owner: make the IMU picture after all): scene `img_63_imu_track` on the end-to-end example - the IMU alone (dead reckoning, +320 m in height by the end) and with the GPS (on the truth), the 6-DOF beside them, satellite photos, the altitudes under the map. Made here without tiles (the offline background); with the internet `python tools/make_readme_media.py --only 63` gives the photos (SV_SAT_WAIT). README (IMU → track) and maps-and-3d.md show it. mkdocs --strict ok.
- 2026-12-08 · Release 1.49.0 prepared. The whole e2e suite ran green at 7af688f (118 files, 658 passed); after it only docs, README, the media script and one line of GuideDialog changed - their e2e ran (test_file_help_menus 2, test_folder_of_recordings 5); quick_check green; mkdocs --strict ok. Version 1.49.0 in build.bat, version.py, CITATION.cff, the .iss, version_info.txt (4), docs/install.md; validation page made (32 of 32). README reviewed against every CHANGELOG item (Why, the tour, the strip, the Hebrew section); features / limitations / maps-and-3d were brought up to date in N12. Map pictures not refreshed (no tiles here).
- 2026-12-08 · R1 + R2 (owner: more pictures of what only it does; more people finding it in Google). R1: scene `img_62_folder_table`, a six-picture strip at the top of the README (what changed, GNC, folder → table, decision page, messages, LaTeX report), a GNC row on the site's home page, gallery rows; an IMU → track picture tried and left out (no map tiles in the sandbox, the example's flight too small - make it with the internet). R2: six pages under *Open your files* (ardupilot-log-viewer, px4-ulog-viewer, matlab-mat-viewer, mcap-viewer, can-log-viewer, csv-time-series-viewer), a quoted `description:` on every main page (unquoted ones with `: ` were silently dropped by YAML), the home page's title, schema.org SoftwareApplication JSON-LD (overrides/main.html), validation.md's front matter written by its generator, the in-app guide strips the front matter (test_file_help_menus asserts). Checks: mkdocs --strict ok, test_validation + test_cli_api, namingGuide vitest, tsc.
- 2026-12-08 · R1 (owner: "is a picture of an important ability missing?"): the GNC round had none - scene `img_61_gnc_end_to_end` (the N13 example, its end-to-end chip, the Control tab with the shading and the Events list); README (*Why*, the tour, the Hebrew section), naming.md and the gallery show it. Checks: the scene ran; mkdocs --strict with R2.
- 2026-12-08 · N12 (templates keep tail / tailGhost / attAz / attEl / attRelative / aim; pages leave the attitude view
  out with its reason; pictures draw aim points; the report's track parts leave held points out; docs features /
  maps-and-3d / limitations) and N13 (the end-to-end example with three faults, Help ▸ Examples). Checks: quick_check
  green (vitest 405, pytest 1761 + the round's new tests), mkdocs --strict ok, and **the whole e2e suite, one file per
  process: 118 files, 658 passed, none failed** (end of the round MT + N). Ready for a version when the owner asks
  (not changed here).

- 2026-12-08 · N10 points aimed at (aim words in object_names.json, app + Python twin, vectors: tgt.lat_cmd now a
  candidate; /api/objects/held; drawn as points in 2D, a mark in 3D), N11 the attitude view (PlotMode att). Fixed on the
  way: the builder's guidance and aim parts shared a variable (every part together failed; test_every_part_together).
  Checks: quick_check green after a mypy fix (vitest 405, pytest 1757); e2e green: test_maps_names_pairs (7), test_found
  (12 naming rows), test_plot_menus, test_map_objects, test_object_relations, test_globe3d, test_less_clutter (the
  ArduPilot screen: 57 -> 59 controls - its Found line has two more finds, End to end and Check the navigation),
  test_local_objects (the aim tag no longer shares the frame label's class), test_object_frames, test_object_templates,
  test_map_bar_small, test_map_vectors, test_map_places_story_export, test_welcome_cards. The whole suite not run.

- 2026-12-08 · N6-N9 (owner, Hebrew: the thresholds changeable, a loop not in control, a recording through guidance /
  navigation / control, is the navigation right, events by themselves). N6 poor_tracking modes / frozen + Settings
  (autoEvents) + TimeChart shading; N8 svcore/autoevents + /api/events/auto + autoEvents.ts + events kinds state /
  command / navigation, the Checks panel's Events tab for every file, the Story's marks; N7 svcore/navcheck + op
  navcheck + find; N9 endToEnd + builder parts guidance / imu (the example recording regenerated: a physical IMU). Checks:
  quick_check green (vitest 402, pytest 1756); mkdocs --strict ok; e2e green: test_maps_names_pairs (5), test_found (11
  naming rows), test_setpoint_pairs, test_setpoint_style, test_event_navigation, test_checks_view, test_settings,
  test_space_and_settings, test_welcome_cards, test_map_places_story_export, test_tuning_tools, test_file_help_menus,
  test_findings_report, test_state_lanes, test_conditions, test_local_objects, test_map_objects, test_ins,
  test_judge_a_run. The whole suite not run (end of a round).

- 2026-12-08 · N1-N5 (the owner's answer to MT, Hebrew). N1 svcore/objects guess_frame / resolve_frames (REST, report,
  Python) + POST /api/objects/frames + objectAdd.resolveFrames (the app's addable offers a guessed frame before its values
  are read; Python's stays strict until resolved); N2 namingGuide.ts (en + he) -> Save the guide… and docs/naming*.md
  between markers (vitest checks); N3 found "angles" (q2roll / q2pitch / q2yaw formulas); N4 reportparts.poor_tracking
  (> 10 % of the command's span for >= 0.5 s, a lag <= 1 s taken out) -> events kind "tracking"; N5 TailSlider +
  tailPreview (tail -1 = no trail). Checks: quick_check green (vitest 401, pytest 1750); mkdocs --strict ok; e2e green:
  test_maps_names_pairs (4), test_map_objects, test_found (the naming dialog has 9 rows now - test updated),
  test_local_objects, test_object_frames, test_map_bar_small, test_globe3d, test_setpoint_pairs, test_event_navigation,
  test_object_relations, test_map_vectors, test_timeline, test_file_help_menus, test_tuning_tools, test_welcome_cards.

- 2026-12-08 · MT1-MT6 (owner's request, Hebrew: the map's trail, several files' objects, a place to build a recording the
  app understands, posx / posy / posz, typed signal fields, vector pairs). MT1 Plot.tail / tailGhost (mapSpan / mapGhost;
  absent = the timeline's Playback, so old sessions are as before); MT2 allFilesFresh + names with the file; MT3
  frameless_pos in object_names.json, app + Python twin, 3 shared vectors, F4's posX expectation turned over (owner's
  new request); MT4 make_automations_example build()/columns() (the example byte for byte), POST /api/naming/recording,
  the dialog a builder; MT5 SignalPicker typed-letter open + suggest; MT6 nameDiff / diffRule / selectionPairs. Checks:
  quick_check green (vitest 395, pytest 1745); e2e green, one file per process: test_maps_names_pairs (new, 3), test_signal_pairs, test_map_objects, test_found, test_ins, test_pyops, test_update_rate, test_local_objects, test_object_frames, test_map_bar_small, test_less_clutter, test_object_templates, test_object_relations, test_globe3d, test_timeline, test_welcome_cards, test_map_vectors, test_hover_ghost. The whole suite not run (end of a round).

- 2026-12-08 · Release 1.48.0 prepared (release session). quick_check green on a fresh tree (UI built first); the whole e2e, one file per process: 117 files, 651 passed, 1 skipped (LaTeX report test: no TeX here), no file failed, no fix needed. Pictures made again: 09 27 52 53 54 55 56 (looked at); NOT refreshed: the map scenes 05 28 31 44 46 (tiles cannot load here: the proxy blocks tile.openstreetmap.org, arcgisonline, opentopomap) - the old pictures stay; the others are at 1600 px, where only the top bar's search label (Search) differs from the old pictures. Version 1.48.0 in build.bat, version.py, CITATION.cff (date 2026-12-08), the .iss, version_info.txt (4), docs/install.md (file name, test counts ~1,750 / ~650); validation page made; mkdocs build --strict ok. docs/features.md: the map's small-pane chips / compact bar, data box precision, quiet 204 tiles, Messages, health check, rail on the Report.

- 2026-12-08 · R48-I1 (session R48-I). The window statistics (svcore/windowstats.py) were computed in the backend on all
  the window's samples from per-block sums (min / max / sum / count) - so no rebuild: the blocks now also keep sum(w*y)
  and sum(w), w = ops.time_weights over the whole signal's finite samples (cached once; None on even sampling, then the
  plain block mean as before). A window's mean = compute_signal_stats(t, y, mask=window)["mean"] (the Inspector's way of
  weighing a selection); the glance mean = summary.take(.., "mean") (the Runs matrix's, = compute_signal_stats). min /
  max / n / range / first / final not weighted anywhere else - unchanged. Note: the report's per-plot statistics use
  compute_signal_stats(t, y, t0, t1) (weights from the range itself), so they agree with the legend except for half a
  step at the window's two edges (and where a window's own median step classes a gap differently) - not widened.
  [[differences]] (reportparts.py `overall`) is a plain RMS of the normalised difference over samples - a different
  number, left as is. Timing, 2M samples (median of 10 new windows): even 0.02 -> 0.02 ms, jittered 0.02 -> 0.04 ms; the
  first call (blocks built) 15 -> 60 ms even, 9 -> 115 ms jittered (time_weights' median, once per signal);
  compute_signal_stats per window would have been 68-150 ms. Tests: test_window_stats (by hand: 10 for 1 s at 1 kHz,
  0 for 99 s at 1 Hz -> 0.09995, plain 9.09; even + jitter = plain mean; NaN, one sample, all NaN, repeated stamps),
  test_glance. quick_check green; e2e test_plot_polish 8, test_overview_strip 4, test_plot_room 8 passed.
- 2026-12-08 · R48-J4 (session R48-J, a question, no code). quick_check's pytest step is `python -m pytest -q -x` in backend/ - the same tests as `cd backend && python -m pytest -q` (1751 collected = 1734 passed + 17 skipped on this tree). The 1116 in the R48-Z line was a run that STOPPED at the first failure (-x): test_splash (collected about 1130th) failed because frontend/dist was not built on the fresh clone, so only the tests before it were counted (1116 passed + 17 skipped + the failure). quick_check leaves nothing out; a green run counts them all. No change made.
- 2026-12-08 · R48-J3 (session R48-J). test_latex_report_written_in_latex_typeset_offline failed (60 s wait for the PDF frame) on a machine with no TeX; it now skips with the reason when `svcore.latex.best_engine()` is None (the app's own pick: xelatex / lualatex / pdflatex, else the carried Tectonic), assertions untouched. Here: test_report_doc 4 passed, 1 skipped (it failed before). Where TeX exists it runs as before (not run here).
- 2026-12-08 · R48-J2 (session R48-J). Nothing holds was said twice in the Goal / Results side panels ("0 of 45 hold", then the best set's "No set holds yet, so none is ranked"). Now the count says it and the best set's box keeps the most blocking limit + its two links (swNoBestSet removed, en + he). Looked at before / after (Results + Goal). e2e: test_sweeps_flow 40 passed (test_nothing_holds_leads_somewhere checks the box no longer repeats it). quick_check green.
- 2026-12-08 · R48-J1 (session R48-J). The top bar's search showed "Comma… Ctrl K" at 1280 (label "Commands and signals" in a 148 px button; at 900 the key was cut to "C"). Fix: visible label `commandsShort` (Search / חיפוש), the full name + Ctrl+K in title / aria-label; <= 1100 px only the icon. Looked at en + he, light + dark at 1280 / 1000 / 900. e2e: test_calm_screen (12, one new), test_navigation, test_features -k "top or search or palette", test_workflows -k tab: all green. quick_check green.
- 2026-12-08 · R48-H follow-up (supervisor's request): test_confluence_copy 6 passed on main; H2 (2D map, flight example) and H3 looked at in Hebrew (RTL) and dark - no slip (bar order follows the start edge, the notice's accent on the start side, text right-aligned).
- 2026-12-08 · R48-H (session R48-H). H1: live charts of the saved reports keep `min-width` = the figure's width in points and scroll inside their own box (live_figure.py; examples regenerated; 420 px: svg 619 px, page scrollWidth == innerWidth, en + he, light + dark). H2: `MapBar small` (useSmallPane) -> one nowrap icon row (2D + 3D; flight example 1280x720: bar 62 px -> one row in a 187 px pane). H3: Messages page, no file - the main area says to open one (`msgpNoFile`); with a file with no stream the add form was already there (test added). Tests: backend test_sweep_transfer (1), e2e test_report_parts (420 px), test_messages (1), test_globe3d (1), test_map_bar_small (1). quick_check green; e2e: H1 test_report_parts / test_live_report / test_sweeps_decision / test_sweeps_flow -k report, H3 test_messages (22), H2 see the supervisor report.
- 2026-12-08 · R48-Z end of round (session R48-Z). quick_check green on main (tsc, oxlint none new, Vitest, pytest 1116 passed / 17 skipped, mypy; a one-off
  test_splash failure only because `frontend/dist` was not built on the fresh clone). Whole e2e, one file per process: 116 files, 643 passed, 3 failed in the
  full run - test_live_report::test_one_map (R48-E1 turned the relation box into a chip on a small pane: the test now opens the chip, 9012f7a; file 6 passed),
  test_report_templates (a collision of my parallel re-runs with the suite's /tmp/pytest-of-* clean-up; alone 3 passed) and
  test_report_doc::test_latex_report_written_in_latex_typeset_offline (needs a TeX on the machine: the known skip, fails here for lack of one; the other 4 pass).
  R48-C3's test_report_of_the_process was fixed upstream (0eefd61); PDF and Word of the Sweeps report verified to keep every figure (backend test
  test_the_part_goes_into_every_format counts the pictures in the docx / pdf, 158604c). Z5: ink / grid colours of sweep_report.py are imported from
  sweep_transfer (one place); HOLDS / FAILS mirror frontend/src/sweeps/colors.ts (a Python copy by necessity); no raw colour added in CSS / TSX but
  canvas colours that existed; en + he strings through tsc; no version change; CHANGELOG / ROADMAP rows present for every task (R48-F3 has no CHANGELOG line:
  not reproduced). Z6: pictures 23 26 30 41 and the welcome cards made again; the map scenes (05 28 31 44 46) not made - they need the internet.
  Z4 findings (by eye, 1600x900 / 1280x720, dark + light, en + he): see the final report to the supervisor; open: (1) the live charts of the HTML reports are
  unreadable at 420 px (a fixed viewBox scaled down: axis names ~4 px); (2) the ArduPilot flight example's map pane at 1280x720 is mostly chrome -
  the camera bar covers the track; (3) Messages with no byte stream: the left text says "...below" but the main area is empty (G2); (4) the command
  search in the top bar shrinks to "Comma..." at 1280 with files open.
- 2026-12-07 · R48-C3 fix forward: test_sweeps_flow test_report_of_the_process asserted `<img` in the Sweeps page - now
  the live charts there, and that Word (word/media) and PDF (images) still carry the figures. e2e test_sweeps_flow 40
  passed; mypy clean (59232aa had fixed the two errors B reported).
- 2026-12-07 · R48-C closed (C1-C8 + C4b). quick_check: tsc ok, lint stopped on a new warning in
  components/sweeps/GoalsStep.tsx (session A's file, not this round's C work); then by hand: backend pytest 1730 passed,
  mypy clean, Vitest 377. e2e: test_report_parts 5, test_report_doc 4 (+ LaTeX: no TeX), test_live_report 6,
  test_findings_report 2, test_confluence_copy 6, test_report_xy_zoom 2, test_sweeps_across 7, test_sweeps_decision 4,
  test_report_mixed 2, test_welcome_cards 13. The whole e2e suite not run (end of the round, the supervisor's).
- 2026-12-07 · R48-B8: Decide - the Showing line said "holds every limit" when no set holds (empty scope); now the
  cards' rule, the broken limit named. Checks: e2e test_sweeps_across 8, _assumptions 4, _decision 4; test_sweep_decision.
  mypy clean on main (the sweep_transfer.py:370 error came from f019a1f R48-C6, fixed by 59232aa).
- 2026-12-07 · R48-C: the example reports (mission_assumptions, payload_transfer en + he) and the report pictures 42 48 49 50
  51 made again with C1-C8 (no rail beside the Report, the hint at the first plot, the plain Across title).
- 2026-12-07 · R48-A closed (handoff, owner's context rule): quick_check - tsc, oxlint (151, none new), Vitest 379, pytest 1730 green; mypy 2 errors in others' files (app/reportparts_sweep.py:106, app/sweep_transfer.py:370). e2e: every test_sweeps_*.py, test_needle, test_settings green except test_sweeps_flow::test_report_of_the_process (no <img in the saved report since 5137823 R48-C3). Not done: the pictures (23 26 30 41, Sweeps welcome cards).
- 2026-12-07 · R48-C4b: PDF tables sized by content (they overlapped); a picture whose base64 held "svg" was "[alt]" in
  PDF / Word. Checks: backend -k report; the drone report's PDF looked at.
- 2026-12-07 · R48-G4: Checks > Limits empty line -> *Set limits in the Inspector* (opens the Inspector on a plotted signal).
  e2e test_checks_view whole file (9 passed, en + he). R48-G (G1-G4) done.
- 2026-12-07 · R48-F3: not reproduced (scrollWidth == innerWidth at 900 and down to ~845, en + he, all areas). Added the e2e guard
  `test_the_window_does_not_scroll_sideways_at_900` and corrected docs/limitations.md (930 -> about 850). Checks: e2e test_calm_screen (10).
- 2026-12-07 · R48-A6: Sweeps ▸ Results - with no set holding, the best set's box names the most blocking limit and leads to the Goal step's line and to Decide. `blockers` moved from GoalsStep.tsx to sweeps/limits.ts (clears A3's new oxlint only-export-components warning). Checks: Vitest limits (5); e2e test_sweeps_flow -k nothing_holds_leads.
- 2026-12-07 · R48-E2: object names at one point stack (2D and 3D). Checks: e2e test_globe3d (new test), the map e2e files.
- 2026-12-07 · R48-G3: check messages through the existing `format_value` (svcore/requirements.py `_f`, `_y0`); display only.
  backend test_requirements (8 passed).
- 2026-12-07 · R48-G2: Messages opens the first stream by itself (two files: the example); logs listed in the index.
  e2e test_messages whole file (21 passed); quick_check up to mypy (other session's reportparts_sweep.py).
- 2026-12-07 · R48-E5: a missing offline tile is a 204 (quiet), not a 404. Checks: backend tile / map tests (47), e2e
  test_offline_map + test_map_memory (12 passed); headless run with OSM and no internet: 101 tile requests, 0 console errors.
- 2026-12-07 · R48-F6: welcome on a short window - six cards in two rows of three + the hint at 1280x720. Checks: e2e
  test_welcome_cards (15), start_empty, first_minute, fresh_user.
- 2026-12-07 · R48-F4 + F5: Checks rail item focusable with a reason, the skip link. Checks: tsc, e2e test_navigation (2).
- 2026-12-07 · R48-F2: file-tag letter chosen by contrast (`tagInk.ts`), ✓ of `.hicon.ok` on `--bg`. Checks: vitest tagInk (3),
  e2e test_file_colours (6, incl. computed contrast in both themes), test_trust_badges.
- 2026-12-07 · R48-A5: Sweeps ▸ Next runs - the map as wide as its place, drawn 1:1 (12 px labels). Checks: e2e test_sweeps_flow 38 / 39 - the one failing, test_report_of_the_process (no <img in the saved report), fails since 5137823 R48-C3 (bisected: passes at ea57cc1), passed to the supervisor; test_sweeps_charts 8.
- 2026-12-07 · R48-C8: the Report from Sweeps offers the Sweeps report first (one Undo); the Recordings rail not beside
  the Report. Checks: tsc, build; e2e test_report_parts 5, test_live_report 6, test_report_mixed 2, test_report_doc 4
  (+ the LaTeX test: no TeX), test_features -k 'R01 or log or rail or quick' 6, test_welcome_cards 13.
- 2026-12-07 · R48-G1: the health route answers an empty report (was 404 "Nothing to check" = a console error on the
  Checks examples); api.runHealth null when empty. Tests: test_flightlogs_sync, e2e test_checks_view (5 + 2 passed).
  quick_check: all green up to mypy, which fails in another session's `reportparts_sweep.py:106` (not mine).
- 2026-12-07 · R48-B closed: the example reports and picture 60 made again; fixed forward - the Hebrew page's *Edit
  the question* wrapped under the question (`#qSum` shrinks now), test_sweeps_decision reads the self-check under For
  engineers and expects the missing Safest as one line (B4/B7). e2e: test_sweeps_decision 4, test_report_parts 4,
  test_sweeps_across 7, test_sweeps_assumptions 4, test_sweeps_flow 38 - all passed; Vitest 369 passed. quick_check
  stops at lint on a new warning in GoalsStep.tsx (R48-A3, session A's file).
- 2026-12-07 · R48-B7: Decide - the self-check under For engineers, the app's frame without its header, round
  ticks, one text size. Checks: e2e test_sweeps_across + _assumptions + _flow (48 passed), test_sweep_decision.
- 2026-12-07 · R48-C3: the Sweeps part's colours = the app's, its figures in the Across style and live, axis names whole
  (Sweeps Lines, Across picture and JS widget), number cells LTR in Hebrew tables. Checks: backend report / transfer
  tests; the drone report (en / he) and payload_transfer at 1400 / 420.
- 2026-12-07 · R48-A4: Sweeps ▸ Charts - the goal's limits as dashed lines (Points, Histogram, Box), one head for every card, Points fills its card, the legend only the groups drawn. Checks: Vitest limits; e2e test_sweeps_charts (8), test_sweeps_groups, test_needle, test_sweeps_big_table, test_sweeps_workspace, test_settings - green.
- 2026-12-07 · R48-B6: Decide - sets always with their parameters' names. Checks: test_sweep_decision +
  test_sweep_transfer (50 passed), e2e test_sweeps_across + _assumptions (11 passed).
- 2026-12-07 · R48-B5: Decide - loosening the limits said once (the decision links to What it would take, one
  Apply). Checks: e2e test_sweeps_assumptions (4 passed), test_sweep_decision. test_sweeps_decision's
  example-page test follows when the example reports are made again (last commit of the round).
- 2026-12-07 · R48-F1: no text under 11 px at 100 % (tokens 3xs / 2xs / xs -> 0.847rem; rail stays 64 px). Measured with
  Playwright in en / he, dark / light at 1600x900 and 1280x720: 0 elements under 11 px on Recordings. Checks: quick_check
  (tsc, lint, vitest, pytest green; mypy red in `reportparts_sweep.py:106`, not mine), e2e test_calm_screen, welcome_cards,
  space_and_settings, plot_room (a 72 px rail failed it - back to 64), first_minute, less_clutter, file_colours,
  trust_badges, start_empty, fresh_user.
- 2026-12-07 · R48-E1 + E3 + E4 (one commit - they share Globe3D's data box): small-pane cards as chips (MapDock.tsx), the
  data box's numbers through `fmtHud`, light-theme contrast of the quality note and the name. Checks: quick_check, e2e
  test_globe3d (17 passed; one new). Screenshots en / he, dark / light, 1280x720.
- 2026-12-07 · R48-B4: Decide - a missing offer is one line, the real ones take the row. Checks: e2e
  test_sweeps_assumptions (4 passed), test_sweep_decision; screenshots en / he, 420 px.
- 2026-12-07 · R48-C6: the Across report - a plain title, no trend line in likelihood order, series apart, a readable
  Summary, round axis numbers. Checks: backend transfer / decision / report tests (155 + 51); mission_assumptions and
  payload_transfer pages looked at. Note to B: two title assertions in test_sweep_decision.py / e2e test_sweeps_decision.
- 2026-12-07 · R48-B3: Decide - one colour meaning (green holds, red breaks, amber recommended with a risk; ★ badge).
  Checks: e2e test_sweeps_across + test_sweeps_assumptions (11 passed); screenshots light / dark.
- 2026-12-07 · R48-C4: one width for text (75ch) and figures / tables (960 px) on every report page; the best-sets
  table one column per limit. Checks: backend report tests; the drone report and payload_transfer (en / he) at 1400 / 420.
- 2026-12-07 · R48-C5: one column formatter for report tables (Sweeps best sets, study answer, Across sets / values), the
  verdict's numbers the table's. Checks: backend -k 'transfer or across or sweep_part or report' (136 passed).
- 2026-12-07 · R48-A3: Sweeps ▸ Goal - each column's distribution on the whole table beside its range, the limit drawn on it; with no set holding, which limit blocks (sets holding without it, the value where the first holds - one click moves it). Checks: backend test_sweep*.py (192 + 3 new), Vitest scales; e2e test_sweeps_flow (38), test_sweeps_data_columns (12). mypy: one error in app/reportparts_sweep.py:105 (not this task's file; on main already).
- 2026-12-07 · R48-C1: the Sweeps part opens with the verdict in words (en + he). Checks: backend test_report_sweep_part
  (6), the drone example's ready Sweeps report checked in a browser.
- 2026-12-07 · R48-C7: the zoom hint only above a written report's first live plot. Checks: backend test_report_doc /
  parts / brand / sweep_part; e2e test_live_report, test_report_xy_zoom.
- 2026-12-07 · R48-A2: Sweeps side panel - the step's buttons below the scrolling body. e2e test_sweeps_flow green (37).
- 2026-12-07 · R48-A1: Sweeps ▸ Columns - the five counts one compact row. e2e test_sweeps_data_columns (-k condition_cards, narrow) green.
- 2026-12-07 · R48-C2 (round R48, the reports): unreplaced ready-report prompts left out of every saved output, dim in
  the preview. Checks: tsc, Vitest editText, e2e test_report_doc -k write_a_report.
- 2026-12-07 · R48-B2: Decide - the setup folded to one summary line, rank and value apart. Checks: e2e
  test_sweeps_assumptions (4 passed); screenshots light / dark, en / he, 420 px.
- 2026-12-07 · R48-B1: Decide on a plain sweep - the study's own answer first (`transfer(whole=True)`, the page's
  one-case view), the column chooser below. Checks: test_sweep_decision, e2e test_sweeps_across -k "plain or options".
- 2026-12-07 · The round TR17-TR23 closed: the whole e2e, one file per process (116 files) - 623 passed, 1 failed
  = test_report_doc -k latex (no TeX in the sandbox, as before; the other 4 of the file pass). Nothing to fix from
  TR23. mkdocs build --strict passes.
- 2026-12-07 · Handoff step 2: picture 60 (the decision page) remade - the offers, the decision needed, what it would
  take; its captions in GUIDE en + he. No other scene opens the Decide tab (its two examples are in Help -> Examples,
  no card picture).
- 2026-12-07 · TR23: Decide - three offers (best result / compromise ★ recommended / safest, merged when one setting),
  the decision needed, one main picture (trade-off or what it would take), Tune for…, all options, the engineers'
  detail folded; the app's tab shows the page's own view (one implementation); the report short / with the appendix;
  PDF / Word open on the offers; fixed the page's kept what-ifs ignoring a new likelihood order. pytest
  test_sweep_decision + test_sweep_transfer, e2e test_sweeps_across, _assumptions, _decision, _flow; quick_check green.

- 2026-12-07 · End of the round TR21-TR22: the whole e2e one file per process - 116 files, 623 passed, 1 failed:
  test_report_doc's LaTeX test (no TeX here); mkdocs --strict green.

- 2026-12-07 · TR22: the trade-off on the decision page (Python + JS rule, compared by the test on every what-if; the
  chart, words en + he, a Present slide, the sentence in PDF / Word); fixed Present's empty 4th slide and the Hebrew
  report's block cut on the right; the three example reports regenerated (their tables unchanged). pytest
  test_sweep_decision, e2e test_sweeps_decision; quick_check green.

- 2026-12-07 · TR21: a parameter in Across = its options (transfer kind "options": each option's best sets of the
  other parameters, price, closest where none holds, what changes); the report part `options`; AcrossView's two
  groups and options view; en + he; checked by eye in Hebrew. pytest test_sweep_transfer + test_sweep_decision + the
  Sweeps tests, e2e test_sweeps_across; quick_check green.

- 2026-12-07 · End of the round TR17-TR20: the whole e2e one file per process - 116 files, 620 passed, 2 failed:
  test_report_doc's LaTeX test (no TeX here) and test_sweeps_data_columns (load: 12 / 12 alone); mkdocs --strict
  green; the new parts walked through in en + he (the selection's menu, Two signals ▸ Pairs, the library's Compare
  fields, Settings ▸ Reports) - one Hebrew string fixed. TR21 / TR22 proposed for the owner (Next round).

- 2026-12-07 · TR20: report_brand.py (settings + logo file, a template's own over it), the page / Confluence, PDF and
  Word headers; Settings ▸ Reports (the signature, the report rows moved there); en + he; checked by eye in Hebrew
  (page and PDF). pytest test_report_brand, e2e test_report_brand + test_settings, test_report_doc, test_report_parts,
  test_confluence_copy, test_report_templates, test_template_tabs; test_report_doc 4 / 5 (its LaTeX test needs a TeX,
  none here); quick_check green.

- 2026-12-07 · TR19: pairs.ts (pairing by names / order, a selection split into two files or two prefixes, group
  names), Two signals ▸ Pairs in Create signals, *Create signal ▸* of a selection and Ctrl+K: A − B, differences in
  pairs, magnitude, RMS across (new backend op `rmsof`). Vitest pairs, pytest test_missing_policy, e2e
  test_signal_pairs + test_error_segments, test_missing_choice, test_pyops, test_object_frames; quick_check green.

- 2026-12-07 · TR18: the library's *Comparing files* - Signals on top / A change counts from (%) beside the baseline,
  defaults in Settings (6, 2 % - the part's own, so ready reports and templates read as before; the spec said 12);
  every inserted `[[differences]]` carries them; the intro says the tolerance; `large` >= `small`. Vitest
  reportReady, pytest test_report_parts, e2e test_report_parts + test_settings green; quick_check green.
  TR17's e2e (test_sweeps_decision, test_sweeps_across) green on its pushed commit.

- 2026-12-07 · TR17: on a 1.2 M-row table (300 000 set x case cells) Save the report goes through (html 30 s 11.7 MB,
  pdf, docx); the page keeps the decision as a picture + words + table and says why it is not live (`_live_block`,
  en + he); cap kept at 250 000 (measured: 240 000 cells = a 78 MB page, ~6 s to open); the limits' messages name
  the control. pytest test_sweep_decision + test_sweep_transfer green; quick_check green.

- 2026-12-07 · TR16b: Save the report = the Report document's page for the study's text (one writer); the decision
  part live in it (an iframe of the decision page, the printed words hidden on the page, a picture + words + table in
  PDF / Word); Present takes the whole window. *Put in the report* unchanged (the Report's editable text - owner: keep
  it). quick_check green; e2e test_sweeps_decision, _across, _assumptions, _flow, test_report_parts, _templates,
  test_welcome_cards, test_confluence_copy green; test_report_doc 4 / 5 (its LaTeX test needs a TeX, none here).
- 2026-12-07 · TR16: one Across report - the decision page with the whole report folded in it (iframe, made when
  opened); decision part first and on by default (PDF, Word, the Report's text); one *Save the report…*; example
  renamed mission_assumptions_report.html; figure legends above the axes. quick_check green; e2e test_sweeps_decision,
  _across, _assumptions, _flow, test_report_parts, test_report_templates, test_welcome_cards green; test_report_doc 4 / 5
  (its LaTeX test needs a TeX, none here).
- 2026-12-07 · TR15: Sweeps charts readable (the owner saw a violin legend with more entries than colours) - set
  colours by place without red, conditions' own colours, slanted values, no crowded words, the loss table a row per
  combination, parallel plots thinned and over the lines; desk Lines / bubbles / map numbers / matrix names. Every chart
  kind captured in both themes and checked by eye. quick_check green; e2e test_sweeps_across, _assumptions, _charts,
  _big_table, _flow, _decision, _groups, _workspace, _data_columns, test_needle green. Example reports remade.
- 2026-12-07 · Release 1.47.0: quick_check green (tsc, lint, Vitest 360, pytest 1704, mypy), mkdocs --strict green,
  the whole e2e one file per process - 114 files, 618 passed, 2 failed (corrected 2026-12-07: the first count missed
  them): test_report_doc's LaTeX test (needs a TeX, none here, as in earlier releases) and test_welcome_cards' Hebrew
  test (a race with the lazily loaded Hebrew words - green alone; fixed in TR16: it waits for the end state).
  docs/dev/tr14-prototype removed.
- 2026-12-07 · TR14: the decision page, built as decided above. `transfer()` keeps a set x case `grid` (for_page drops
  it); `svcore/sweep/decision.py` (the rules; refuses "or" / objectives / robust tolerance); `decision_core.js` the
  same rules (node parity on 22 what-ifs, both the 1-column and the 3-assumption study); `decision_view.js` +
  `decision.html` (violins every run a dot, many cases grouped and scrolled, RTL with bidi isolates, light / dark,
  print, Present 9 slides); `app/sweep_decision.py` (WORDS en + he, page, part); doors: API `format: "decision"`,
  CLI `--format decision`, AcrossView *Decision page…*, part `decision` (off by default). Verified numbers kept by
  test_sweep_decision.py (70.88 / none / 82.05, 4.36 +8.9 %, 4.21 +5.2 % / 12.2 +1.2 % -> 81.11, 70.05, 24 of 24,
  6.2 %, 44.4 %). Not carried: the prototype's Explore extras (limitations.md). Example page and picture 60.
- 2026-12-06 · TR13: the Sweeps charts readable - numbers and grids on the histogram / box / History axes, Points off the
  frame and larger, contour first tick, matrix points whole, PNG export 2x (hires 4x), LTR axes in Hebrew. Vitest 360, e2e
  test_sweeps_charts, test_sweeps_big_table, test_needle, test_hist_contour, test_runs_matrix green.
- 2026-12-06 · TR12: the Across report's figures live in the HTML page (app/live_figure.py; reportdoc asks for each
  picture's live twin). 2.7 M runs: the page 3 MB, 10 s. e2e: test_sweeps_across.
- 2026-12-06 · TR11: `order` in the Across spec (each assumption's values, the most likely first); transfer.likely_order
  (sum of places, then place by place) and its twin in studyState (combosInLikelyOrder); the tab's *From the most likely
  to the least* (‹ ›, per assumption); the report states the order; CLI `--order`; the example has one. A report's wide
  table scrolls in its own box (reportdoc). e2e: test_sweeps_assumptions, test_sweeps_across.
- 2026-12-06 · LF1b: the owner's 800 MB CSV waited at Across a column and at the report. Whole-column reads, the
  answer memoized for the report, per-pixel pictures (every run counted), the page gets per-pixel levels past 2,000
  runs a value. 2.7 M runs: the tab 53 s → 4 s, the report's pictures ~5 min → 5 s.
- 2026-12-06 · TR9 + LF1, release 1.46.0 prepared. TR9: the working-assumption role (Columns step), Across over every
  combination (all / by index, any left out), *Each working assumption alone wrong*, the computation as the job
  `sweepAcross` (bar + Stop), the example *a sweep: three working assumptions*. LF1 (the owner's 800 MB file): measured
  on a 400 MB CSV - a recording opens in 1.8 s; Sweeps took 6.5 s in one request -> a job `sweepOpen` (bar after 400 ms,
  Cancel), `describe` on threads, the cache copy after the open: 2.3 s; LF2 is the plan for the rest (ROADMAP).
  TR10 (the owner, the same day): the goal at every value - the tab's chart and the report part `level`.
  Checks: quick_check green, npm run build, mkdocs --strict; the whole e2e one file per process - 113 files, 613
  passed, 3 failed: test_report_doc's LaTeX test (no TeX here, known), test_decoding_templates (1 / 1 alone: a test
  run beside the suite lost its temp folder to the suite's clean-up) and test_what_changed (13 / 13 alone).
- 2026-12-06 · Release 1.45.0 prepared (TR7 + TR8 + RT1; clean-up of the old Sweeps report: dead CSS, two unused strings,
  stale wording; pictures 23 25 26 30 41 without the Results' Report tab). Checks: quick_check green, npm run build,
  mkdocs build --strict green; the whole e2e one file per process - 112 files, 610 passed, 3 failed: test_report_doc's
  LaTeX test (no TeX here, known), test_messages (20 / 20 alone) and test_study_loop (3 / 3 alone) - load, not the
  change; test_report_doc's other four 4 / 4 alone, three times.
- 2026-12-06 · RT1 report templates (three ready reports - full flight / test, Sweeps, both - and three examples that
  open their data, write the template and keep it). Checks: quick_check green, e2e test_report_templates 3/3,
  test_welcome_cards 13/13, test_report_parts 4/4, test_report_mixed 2/2.
- 2026-12-06 · TR8 one report of Recordings and several Sweeps tables ([[sweep NAME]], the last studies opened for the
  report after a reload, putInReport pins the name; found and fixed: the area mounted again after a reload doubled its
  studies). Checks: quick_check green (Vitest 350, backend 1679 passed, mypy clean), mkdocs --strict; e2e
  test_report_mixed 2 (new), test_sweeps_flow 36, test_features 127, test_sweeps_across 5, test_sweeps_big_table 6,
  test_sweeps_charts 7, test_sweeps_groups 2, test_sweeps_workspace 12, test_report_parts 4, test_live_report 6,
  test_findings_report 2, test_confluence_copy 6, test_navigation 1, test_start_empty 4, test_welcome_cards 13 and
  test_sweeps_data_columns 12 (each failed once in a loaded loop and passed on re-runs; data_columns'
  test_new_column_completion_preview_and_edit fails 1 in 4 on e132d102 too), test_report_doc 4 + the LaTeX one (no TeX).
- 2026-12-06 · TR7 the Report in one place (the Sweeps Results' Report tab removed, the journal folded in Results' side
  panel; openReport / closeReport return to the area the report was opened from; Ctrl+K's Report in every area).
  Checks: quick_check green (Vitest 343, backend 1679 passed); e2e test_sweeps_flow 36 passed (after fixing the tab
  list in test_four_steps_five_tabs_and_the_goal_as_one_table), test_sweeps_across 5, test_report_parts 4,
  test_navigation 1, test_features 127, test_report_doc 4 passed + the LaTeX one failing (no TeX here, before too).
- 2026-12-04 · Release 1.44.0 re-checked after TR2 - TR6: the whole e2e suite (110 files) - 603 passed, 3 failed: the
  two that counted the top row's buttons (now Recordings, Sweeps, Report: test_navigation, test_sweeps_flow - fixed
  and passing) and the LaTeX one (no TeX here, fails before the change too). quick_check green, validation unchanged.
  Ready: the owner tags v1.44.0.
- 2026-12-04 · TR5 + TR6 (owner: the writing in the report's usual place, the report general; robustness against the
  parameters): piece / skeleton / [[sweep across KEY]], the Report in the top row (rail button hidden, e2e moved to
  it), parameter axes, every set in one plot. Checks: backend test_sweep_transfer (16), e2e test_sweeps_across (4),
  test_report_doc (the LaTeX one fails without TeX, before the change too); the whole suite below.
- 2026-12-04 · TR4 the HTML report's parallel plots live (owner: names on every plot, colour of his choosing, filter by
  himself): `_interactive` / `parallel_data` in app/sweep_transfer.py; example reports regenerated. Checks: backend
  test_sweep_transfer, mypy; the page tried in Chromium (colour, a drag on overshoot_pct: 50 of 72 runs kept).
- 2026-12-04 · TR3 (owner, Hebrew: the parallel plot per set coloured by score or rank of the user's choosing; "עומדים"
  unclear; the template's words editable; the report automatic for other tables): fig_parallel / Parallel, colour,
  texts (opts) through the API, [[sweep]] and the CLI; example reports en + he with a README. Folded into the untagged
  1.44.0. Checks: backend test_sweep_transfer (15), quick_check, e2e test_sweeps_across; the whole suite (Log below).
- 2026-12-04 · TR2 Across a column scenario by scenario (owner, Hebrew: "the price of a weight other than planned - a
  violin plot, x the column's values, colour the value the parameters were chosen for; and the constraints' values
  at the other values, which one limits"): transfer.py `runs` per cell, report `fig_violins` / `fig_constraints`
  (parts violins, constraints), AcrossView `Violins` (SVG). Folded into the untagged 1.44.0 (CHANGELOG item). Checks:
  backend test_sweep_transfer (12), quick_check; e2e test_sweeps_across.py, test_sweeps_flow.py.
- 2026-12-04 · Release 1.44.0 prepared (TR1; owner: "advance the version if needed"): version in build.bat, version.py, CITATION.cff, the installer files, install.md; CHANGELOG 1.44.0 with highlights; README (en + he), features, GUIDE (+ he), command-line; validation page. Checks: quick_check all green (tsc, lint, Vitest, pytest, mypy); mkdocs --strict; the whole e2e one file per process - 110 files, 603 passed, 2 failed: test_sweeps_flow's tab list (the new *Across a column* tab - updated, green), test_report_doc's LaTeX test (no TeX here, as in 1.42.0 / 1.43.0). No new picture (the README's Sweeps scenes still true). READY: the owner tags v1.44.0.
- 2026-12-04 · TR1 Sweeps across a column (owner, 2026-12-03, Hebrew: choose for one value of a column, see the same set at its other values - the limiting constraint and the goal, as graphs, an automatic configurable report). Checks: backend test_sweep_transfer 11, the example tests; tsc, oxlint (none new); e2e test_sweeps_across 3 / 3, test_welcome_cards; screenshots (en dark, he light) of the tab and the report page.
- 2026-12-02 · GL1 the ArduPilot guidance loops as templates (L1, TECS, position controller, the Guidance loops collection). Checks: backend template tests 228, e2e template files (below).
- 2026-12-02 · MT1 each message's timing (owner, before tagging 1.43.0): `<msg>.timing.*` in every recording made from messages, *Message timing* histograms, the report's duration column. Checks: backend message tests (protocol, bytestream, channel, report parts, plotgrid), e2e test_messages (+ timing), test_channel; a screenshot (he) of the timing tab.
- 2026-12-02 · Release 1.43.0 prepared (owner: "prepare a version for release"): version in build.bat, version.py, CITATION.cff, the installer files, install.md; CHANGELOG 1.43.0 with highlights; README (the shape of the data with scene 59, the whole report to Confluence; Hebrew too), features, GUIDE + GUIDE.he (the top row, Histogram / Contours), maps-and-3d, limitations; validation 32 / 32; pictures 01 09 42 59 (new: the engine map and its spread). Checks: quick_check all green; mkdocs --strict; the whole e2e one file per process - 109 files, 597 passed, 3 failed: test_globe3d's sitting-on-it green alone (load), test_less_clutter's control budget 56 -> 57 for Refresh and Clear (owner's request; green), test_report_doc's LaTeX test (no TeX here, as in 1.42.0); after TB7 - TB8 every object e2e file again (features 127, heuristics, ins 4, local_objects, map_objects 11, map_vectors, object_frames, object_templates) - green. READY: the owner tags v1.43.0.
- 2026-12-02 · TB7 - TB8 (owner, during the release round): the gyros never hidden in IMU -> track; its solutions offered by *Add an object*. Checks: tsc, oxlint (none new), e2e test_ins 4 / 4; screenshots (he) of the form and the dialog.
- 2026-12-02 · TB6 the engine-map example and the ways in to the histogram and contours (Data list menus, Ctrl+K, Sweeps' first charts); the contour gap rule by triangle size. Checks: backend test_plotgrid 9, test_example_data 2, the example list; tsc, oxlint (none new), mypy; e2e test_hist_contour 3 / 3; screenshots in Hebrew of the map and the spread checked.
- 2026-12-02 · TB5 Sweeps *Export…* (owner: the user chooses this, that or all): the table, the runs kept (CSV / Excel), the answer, the charts (PNG), the study's report to Confluence - one folder; `tableExport.ts` and `paneImage.ts` out of the component files (two old oxlint warnings gone, baseline 152). Checks: quick_check all green; e2e test_sweeps_big_table 6, test_sweeps_charts 7, test_sweeps_data_columns 12, test_sweeps_flow 35, test_sweeps_workspace 12, test_confluence_copy 6 (+ the whole report and a Sweeps study sent to the stand-in, the page's frame drawing) - all passed.
- 2026-12-02 · TB3 - TB4 histogram and filled contours (Recordings plot types, a Sweeps pane, in reports as pictures); then made faster (owner: speed, experience and accuracy together) - 10 M points: contour 0.73 s, two histograms 0.63 s, identical numbers. Checks: backend pytest 1656 passed / 17 skipped (+ test_plotgrid 8, the Sweeps contour), mypy clean, tsc, oxlint (none new), Vitest 338; e2e test_hist_contour 2 / 2, test_sweeps_charts 6 / 6, test_report_doc 4 / 4 (no LaTeX), test_features -k "fft or xyz or spectro or mode or image or report" 11 / 11. Screenshots checked: histogram (en), contours (en; he dark), the Sweeps pane.
- 2026-12-02 · TB1 - TB2 (owner, in chat): Refresh and Clear ▾ in the top row (out of the Data panel's head and File ▾), the side panel *Data* / נתונים, the Confluence link question explains the places and the `[[signalviewer]]` marker (Hebrew markers isolated LTR), Report → Export ▾ → *Send the whole report to Confluence…* (`/api/export/confluence/report`). Checks: quick_check all green, backend test_confluence 7 / 7; e2e test_file_help_menus, test_clear_follows, test_confluence_copy, test_calm_screen, test_first_minute, test_features -k "clear or T63 or F35 or file_menu or live or reload" (13), test_workflows (28 / 28 after `test_dialogs_take_the_keyboard` reached Clear everything by Ctrl+K - no Clear ▾ without files), test_report_doc 4 / 4 without the LaTeX test (no TeX here; `test_write_a_report_with_a_plot_and_a_value` green alone - load). Screenshots in Hebrew checked (top row, Clear ▾, the Confluence dialog).
- 2026-12-02 · Release 1.42.0 prepared (owner: "if all is well, update for a release"): version in build.bat, version.py, CITATION.cff, the installer files, install.md; CHANGELOG 1.42.0; README en + he; validation V30-V32 (32 / 32); an unused string removed. Checks on the final tree: quick_check all green, mkdocs --strict, the whole e2e one file per process - 108 files, 591 passed, 2 failed: test_welcome_cards green alone (13 / 13: load), test_report_doc's LaTeX test (no TeX here, as in 1.41.0). No picture made: no scene shows IMU → track yet (a scene for it is open). READY: the owner tags v1.42.0.
- 2026-12-02 · INS5 the integration step dt and the Kalman update interval (fields + backend), a session round-trip test for IMU solutions, docs. Checks: backend test_ins.py 19 / 19, tsc, e2e test_ins.py; the whole round checked at the release.
- 2026-12-02 · INS4 15-state closed-loop Kalman with its initial conditions (P0 / Q / R), the Kalman choice, solution names, the file's own solution as the reference and Compare… Checks: quick_check all green (tsc, oxlint, Vitest 338, pytest, mypy), mkdocs --strict, e2e test_ins.py 3 / 3.
- 2026-12-01 · INS3 6DOF (owner: gyros + accelerometers + initial conditions): the gyro mode named 6DOF with a hint, its attitude an output (`ins_att`) that turns the map object. Checks: backend test_ins.py 14 / 14, e2e test_ins.py 3 / 3, quick_check green.
- 2026-12-01 · INS2 (owner: simulation values too; simple; fast): the acceleration's kind (auto / accelerometer / simulation) and NED / ENU axes without attitude, stops (zero velocity, found by itself), a GPS outage with its drift; the toast says what was found. Checks: quick_check all green (Vitest 338, pytest 1638 passed / 17 skipped, mypy), mkdocs --strict, e2e test_ins.py 2 / 2.
- 2026-12-01 · INS1 IMU → track (owner's words in chat, + "initial conditions"): `svcore/ins.py` (op "ins", dead reckoning / GPS-aided Kalman + RTS, initial conditions as parameters), Create signals ▸ IMU → track (`InsSection.tsx`, `frames.ts suggestIns / createInsGroup`), strings en + he (checked RTL by screenshot), docs maps-and-3d (#imu-track), features, limitations, CHANGELOG. Checks: quick_check all green (tsc, oxlint, Vitest 338, pytest 1633 passed / 17 skipped, mypy 188 files), mkdocs --strict; e2e test_ins, test_pyops, test_features -k frame (Create signals beside it).
- 2026-12-01 · R41 integration (session without push): AUTO-1b finished (+ ops on states only keep the shared end: test_backend's overlap test), COH-5 finished (reportReady test, the retired dialog's strings, e2e test_sweeps_flow / test_sweeps_workspace through the Report screen, docs en + he), AUTO-5 wording, CHANGELOG / ROADMAP / version 1.41.0, pictures 12 23 25 26 30 39 40 41 45 50. A bug found by COH-5's e2e and fixed: a Sweeps study left while its evaluate was on its way stayed `evaluating` for ever (sweeps/state.ts: the answer lands on its own study by tableId). e2e updated to this round's behaviour: the English singular (UX-3: test_features x2, test_sweeps_flow), a state never the time base (AUTO-1: test_trust_badges' data). Checks on the final tree: quick_check all green (tsc, oxlint, Vitest 338, pytest 1625 passed / 17 skipped, mypy 187 files); mkdocs --strict; validation 29 / 29 unchanged; the whole e2e one file per process - 107 files, 590 tests, 583 passed and 7 failed: 6 fixed and re-run green (with every Sweeps / study / needle / runs-matrix file again after the Sweeps fix: all green), test_what_changed green alone (load: it ran beside other runs), test_report_doc's LaTeX test (no TeX in the cloud, as in 1.40.1). READY: the push session applies, pushes, the owner tags v1.41.0.
- 2026-12-01 · PY16 (owner: "its own window by default, the browser only when asked") - the full PyPI package depends on pywebview on Windows and macOS (`tools/make_pypi.py` DESKTOP_DEFAULT: `sys_platform == 'win32' or sys_platform == 'darwin'`); Linux and the lite package keep `[desktop]`. run.py already opens the window when pywebview loads and falls back to the browser (`--browser`, no WebView2). Checked: the wheel's metadata; uv resolves pywebview + pythonnet (Windows x64 / ARM) and pyobjc (macOS) on 3.9 / 3.13 / 3.15, none on Linux; every one of them has wheels on Windows x64 / ARM 3.11+ and macOS 3.9-3.15 but proxy-tools (pure Python - installs with no compiler, tried). test_extras. Into 1.40.1 (not tagged yet).
- 2026-11-30 · Release 1.40.1 prepared (PY15, PY15b, PY15c). Checks: quick_check all green (tsc, oxlint, Vitest, backend pytest, mypy); mkdocs --strict green; validation 29 / 29; the whole e2e one file per process - 107 files, 588 passed, 2 failed in test_report_doc: test_latex_report_written_in_latex_typeset_offline (no TeX / Tectonic here, as in 1.40.0) and one under load (alone: passes).
- 2026-11-30 · PY15c - the lowest versions: the backend tests with every requirement at its lowest allowed version (`uv pip install --resolution lowest-direct`, Python 3.9; httpx<0.28 for the old TestClient) - 302 failed. Fixed: LocalOnlyMiddleware's parameter is `app` (Starlette < 0.37 passes it by keyword: every request failed with fastapi 0.110-0.115; test_local_only); raised pyarrow 13 (`ChunkedArray.to_numpy(zero_copy_only=)`), python-docx 1.1 (`docx.oxml.OxmlElement`), mcap 1.2.1 / mcap-ros2-support 0.5.5 (older wheels install a top-level `tests` package). Now 1591 passed on the lowest versions, 1592 on the latest; mypy clean. Not in CI (manual; a lowest-versions job could be added).
- 2026-11-30 · PY15b - Windows on ARM: a friend's `pip install signalviewer` failed on 3.12 and 3.14; a check of every platform x Python 3.9-3.15 (the versions pip picks, each one's wheels) found Windows ARM64 (pyarrow, python-bidi: no wheels on any version) and 32-bit Windows (numpy / pandas / scipy - not fixable) as the only gaps on 3.11+. NO_WHEEL_FROM became `extras.NO_WHEEL` (Gap: python / win_arm); pyarrow and python-bidi get `platform_machine != 'ARM64'` (CSV and Sweeps fall back to pandas, matplotlib 3.11 orders Hebrew); Parquet says to use the x64 Python. Rechecked: win-arm64 / win-x64 / mac-arm / linux-arm64 3.11-3.14 all wheels; pytest 1591 passed, mypy clean. install.md lists what is not supported (32-bit, < 3.9, glibc < 2.28).
- 2026-11-30 · PY15 - `pip install signalviewer` on every Python 3.9-3.15: on 3.15 it failed with no C compiler (h5py, lz4, zstandard have no wheels for it; mcap needs the last two). requirements.txt installs them only below 3.15 (`svcore/extras.py` NO_WHEEL_FROM, make_pypi.py checks the two agree, adds 3.9-3.15 classifiers); their readers say the Python is too new; the .h5 / .parquet export names its extra. Checked: the wheel installed with pip and no compiler on 3.9-3.15, the CLI reads a CSV on each, the app starts on 3.15; backend pytest 1590 passed, mypy clean. No e2e (no UI change). When h5py / lz4 / zstandard publish cp315 wheels: remove their lines in NO_WHEEL_FROM and the markers.
- 2026-11-30 (completion session): the completion plan, items 1-16 - UR19-UR23, BR1, Copy as pandas code built; every other open item of ROADMAP / TASKS closed with its reason; the whole e2e 107 files 587 passed (3 failed: quick open fixed, one under load, LaTeX without TeX); 1.40.0 READY.
- 2026-11-30 · UR pictures made again: 01 05 25 31 38 48 and the welcome cards (the map scenes with the internet reachable here).

- 2026-11-30 · UR end of round: frontend build, quick_check all green, mkdocs --strict green, validation page unchanged (29 / 29).
  The whole e2e one file per process: 107 files, 563 passed, 13 failed, 11 errors in 13 files. The 11 errors (test_aligned_plots,
  test_any_data_templates, test_calm_screen): the server's start timed out while run.py rebuilt the UI once (a test file under
  frontend/src changed after the build) - alone: 1 / 1, 3 / 3, 7 / 7. The 13 failures: tests written for what UR changed on
  purpose - an empty start has no plots' bar (UR5: test_features V01 / V03 / layout picker, test_navigation, test_tour - its
  Open step now points at the welcome's Open files), the ArduPilot example opens on Flight (UR2: test_event_navigation,
  test_setpoint_style, test_tab_band x2 - the helper `open_ardupilot_example(pg, attitude=True)`), a new tab takes the empty
  starting tab's place (UR10: test_compare_similar, test_setpoint_pairs), a removal raced the next count (test_object_templates)
  - all fixed and green alone; test_report_doc's LaTeX test needs a TeX (none here, as in earlier releases).

- 2026-11-29 · UR18 (speed: Recordings kept under Sweeps, the map's code preloaded, Settings' rows content-visibility; numbers in
  ROADMAP UR18 and docs/performance.md). e2e test_sweeps_workspace 12 / 12, test_sweeps_flow 35 / 35 (one check: the rail is
  kept hidden under Sweeps), test_folder_of_recordings, test_needle, test_start_empty, test_study_demo, test_sweeps_big_table,
  test_flat_line_solo, test_settings, test_welcome_cards, test_globe3d 16 / 16, test_map_objects 11 / 11. Docs: Restyle all lines
  (features, GUIDE + he), README (the ArduPilot example's map, the splash).

- 2026-11-29 · UR13-UR17 (Files count, Restyle all lines, the strip's hint, a11y names, the +N views pill). e2e test_settings 2 / 2,
  test_less_clutter 2 / 2 (on the Attitude tab), test_template_tabs 3 / 3, test_plot_room 8 / 8, test_flat_line_solo 11 / 11,
  test_features -k link/remove/create/analysis 8 / 8.

- 2026-11-29 · UR12 (Report: one undo pair, the tools on one row). e2e test_report_parts 4 / 4, test_live_report 6 / 6,
  test_findings_report 2 / 2, test_report_doc 4 / 5 (LaTeX: no TeX here, as before).

- 2026-11-29 · UR11 (Sweeps: the name twice not four times, the tick hint, numeric headers). e2e test_folder_of_recordings 5 / 5,
  every test_sweeps_* (72) and test_study_* (9) file green.

- 2026-11-29 · UR10 (Messages: no fallback signal, first stream open, no empty tab, step 1 words). e2e test_messages
  19 / 19, test_channel 6 / 6, test_welcome_cards 13 / 13.

- 2026-11-29 · UR9 (the strip's flags row). e2e test_overview_strip 4 / 4, test_checks_view 5 / 5, test_found 5 / 5.

- 2026-11-29 · UR8 (the offer toast: 12 s, gone with a page, off the axes). e2e test_flat_line_solo 11 / 11, test_workflows 28 / 28,
  test_first_minute 5 / 5, test_plot_room 8 / 8 (now on the Attitude tab).

- 2026-11-29 · UR7 (Live settings: one place). e2e test_file_help_menus 2 / 2, test_live_report 6 / 6, test_messages 17 / 17,
  test_features -k live/link/mav (V06 adjusted for UR5: opens a file first). quick_check: a 9px font size -> the token.

- 2026-11-29 · UR6 (the top row: the work's name + the search centred). e2e test_calm_screen 7 / 7, test_unsaved_close 5 / 5,
  test_workflows 28 / 28 (two tests adjusted - see ROADMAP UR6).

- 2026-11-29 · UR5 (empty start: no StageBar, side panel collapsed) + the ArduPilot card on the satellite map (owner).
  e2e test_start_empty 4 / 4, test_fresh_user 6 / 6, test_first_minute 5 / 5, test_welcome_cards 13 / 13, test_clear_follows 3 / 3.

- 2026-11-29 · UR3 + UR4 (the window's splash: location.replace, one text, the user's language and theme). backend
  test_splash 6 / 6, mypy. The real Windows window not available here (Back, the colours at start): left to the owner.

- 2026-11-29 · UR1 + UR2 (welcome centring; the ArduPilot Flight tab 2 x 2, the objects generator's map + altitude / speed).
  e2e test_welcome_cards 13 / 13, test_template_tabs + test_object_templates 8 / 8; backend templates tests. The
  ArduPilot card's picture made again (the map's tiles reachable here).

- 2026-11-29 · Release 1.40.0 landed on main by a push session: `git am` of the 7 commits on e78c9a58 (clean), `npm ci` +
  `npm run build`, quick_check green, pushed (e78c9a58..61878bf4). The real window (splash, drop from Explorer, the analysis
  workers in the frozen exe and their exit after *End task*) not checked: no Windows machine attached - left to the owner.
- 2026-11-29 · PF10-PF12, PF6b, PF8b. The whole e2e again (after PF6b): 106 files, 579 passed, 1 failed -
  test_setpoint_pairs, caught with diagnostics: Ctrl+K's Enter lost (PF12), fixed; then 12 / 12 (6 under load) and every
  e2e file that uses Ctrl+K green (15 files). Workers left behind by stopped servers: none after PF6b.
- 2026-11-29 · Release 1.40.0 prepared: PF2b, PF4b, PF6-PF9 (owner: an empty start, decoding templates, analyses apart from the
  screen, decide the open questions). Decided: Clear work takes all the work; no Python inside the report - a Python *measure* of
  a folder summary instead. quick_check green; e2e results in the next line.
- 2026-11-29 · The whole e2e for 1.40.0, one file per process: 106 files, 578 passed, 1 failed - test_setpoint_pairs (the
  Ctrl+K path waited 30 s for its tab) failed in the suite and once right after, then passed 7 times in a row alone (base commit:
  passes); not reproduced - watch it in the next full run. mkdocs --strict green.
- 2026-11-29 · PF4 (part) + PF5: the scan 10.7 -> ~6 s (same results, tests per checksum); a closed file / Clear everything
  takes every panel's result with it (runGone.ts). Profiled a 1500-signal file too (open 2.5 s, mouse move / zoom /
  search without a long task) - nothing to fix there. quick_check green; e2e listed in Current state.
- 2026-11-29 · PF1-PF3 (owner: slow zoom with two message files, a long start, the Messages page not following the file
  chosen). Measured before / after with Playwright (a zoom step 2-3.5 s -> 0.13 s, no long task). quick_check green; e2e listed
  in Current state, all green. The whole e2e not run (no release).
- 2026-11-27 · CH12 fix found by the release's pictures: RX alone called the device's real dropout *the capture's* (an ACK's
  echoed sequence number is the requester's); now only the device's own counter with both directions known proves it.
  test_channel (21), test_messages_library, test_bytestream, mypy; e2e test_channel + test_messages (22); pictures 55 56 58.
- 2026-11-27 · Re-run alone: test_live_report 3 failed the same way (the Instruments tab is a section of *The file* since 1.38
  CC7) - fixed in the test, 6 / 6; test_report_doc 4 / 5, the LaTeX test fails only for want of a TeX here (as in 1.35-1.38).
- 2026-11-27 · Release 1.39.0: the whole e2e one file at a time - 104 files, 555 passed, 7 failed in 5 files. Stale since 1.38 /
  AU (fixed in the tests, 2fac537): test_damaged_note ('1 message' singular), test_setpoint_pairs (the pairs under *Found in
  this file ▸*), test_tuning_tools (Hardware a section of *The file*); test_live_report (3) and test_report_doc (1, LaTeX:
  no TeX here) re-run alone (see the next line).
- 2026-11-27 · CH13 fix: *Plot the messages* kept the proposed structure and made the stray 0x77 a known type (22 for 23,
  seen in the narrow panel); a structure names the known types only once a recording was made from it. e2e test_channel
  -k example fails without the fix, passes with it.
- 2026-11-27 · CH13 clarity pass (one offer for several files, the channel's head, patterns folded, byte streams out of the
  data-quality notice). backend test_quality; e2e test_channel (5); screenshots en + he looked at.
- 2026-11-27 · CH10 similar files compared by themselves (compare_files, channel-compare, ChannelCompare, the report).
  backend test_channel test_bytestream, mypy; e2e test_channel (5).
- 2026-11-27 · CH9 two clocks (clock_offset, the offer, *Move <file> by …*). backend test_channel test_messages_library, mypy;
  e2e test_channel (5).
- 2026-11-27 · CH12 the link's or the sniffer's (channel._causes, the example with sniffer glitches 23 / 42, *Whose:*). backend
  test_channel test_bytestream test_messages_library; e2e test_channel (4).
- 2026-11-27 · CH7 + CH8 (anomalies in the list; TX / RX across files, offered by replies). quick_check green before them (CH1-CH6);
  backend test_channel test_messages_library; e2e test_channel (4).
- 2026-11-27 · CH1-CH6 checked on main: e2e test_channel (3), test_messages (17), test_welcome_cards (13), test_report_parts
  (3), test_fresh_user (6). Round 2 planned (Open specs CH §3).
- 2026-11-27 · CH6 docs: messages.md (the channel, each anomaly's rule, the example), GUIDE (+ a Messages section) + GUIDE.he,
  features, skill sv-messages. mkdocs --strict.
- 2026-11-27 · CH4 the files compared (Messages: *Compare with similar files*; [[messages]]'s anomaly table) and CH5 the example
  (examples/channel: one link twice, 15 / 33 anomalies). Fixed on the way: a proposed structure made every seen type
  known (the e2e caught 31 for 33). backend test_channel test_bytestream test_backend -k examples, mypy; e2e test_channel (3).
- 2026-11-26 · CH3 the channel block (patterns, anomaly chips, time strip, list; the Anomalies plot). tsc, oxlint, e2e
  test_channel (2), test_messages (17; the tab's plot count 6 -> 7).
- 2026-11-26 · AU1-AU5 on main: the *Found in this file* line (found.ts, FoundBar), the file menu and Ctrl+K, truth vs navigation -> Compare objects…, sensors in copies, Help -> Name your signals + examples/automations, docs. quick_check green; mkdocs --strict; e2e test_found (5), test_map_objects, test_local_objects, test_object_relations, test_height_profile, test_map_places_story_export, test_flat_line_solo, test_map_vectors, test_map_export, test_map_smooth, test_calm_screen, test_less_clutter - green; test_welcome_cards counted 19 examples in Help (now 20) - fixed forward, 13 / 13.
- 2026-11-26 · CH1 one channel in one click (Messages: *Make one channel* for a file's TX-like + RX-like streams; Add a stream's
  pair kept at once). tsc, Vitest messagesChannel, e2e test_channel, test_messages (17).
- 2026-11-26 · CH2 the anomaly finder (svcore/channel.py, /api/messages/channel, op messages what anomalies): 11 kinds, each
  injected once in test_channel; the serial link demo: 4 checksum, 1 broken, 18 unanswered, 1 retry, 3 gaps, 1 reconnect,
  4 counter skips. backend test_channel test_messages_library test_bytestream test_msginspect test_protocol, mypy.
- 2026-11-26 · CH plan written (Open specs "CH"): the inventory of the channel analysis (patterns, handshake, request / reply,
  anomalies, files compared), run on examples/serial_link, and the build order CH1-CH6.
- 2026-11-26 · AU plan written (Open specs "AU"): the inventory of the name-driven automations and the build order.
- 2026-11-26 · Phase 3: audit_screens again (outlined 394 -> 250), a fresh agent's first clicks - fixed Checks'
  requirements line, the Report's export labels, singulars. e2e: test_checks_view, test_one_per_plot,
  test_less_clutter, test_calm_screen, test_what_changed, test_report_doc (4 / 5: the LaTeX test - no TeX here),
  test_welcome_cards, test_judge_a_run, test_features - green.
- 2026-11-26 · CC22: timeChartDraw.ts, geoMap.ts, globe3dParts.ts out of TimeChart / GeoChart / Globe3D (behaviour
  unchanged; plots pixel-identical). e2e: every time-plot drawing file and every map / 3D file (11 files, 71 tests) -
  green; Vitest 315; oxlint none new.
- 2026-11-26 · CC21 (rest): bin_loader.py split into ardupilot_tables / bin_lazy / bin_index, names re-exported.
  backend pytest 1541 passed, mypy clean.
- 2026-11-26 · CC10 (rest) fewer outlines (394 -> 250 visible frames), Goal's one way on, its table hint a tooltip;
  test_features' Checks test waits for the events list to settle (it was flaky: the any-data findings arrive after the
  list). e2e: test_sweeps_flow, test_sweeps_workspace, test_sweeps_groups, test_calm_screen, test_plot_polish,
  test_features (126), test_checks_view, test_welcome_cards, test_settings - green.
- 2026-11-26 · CC3 (Next runs): its explanations as tooltips. e2e test_sweeps_flow (35), test_sweeps_workspace (12),
  test_study_common - green.
- 2026-11-26 · CC20 (rest): the noise note in Compare (noiseRatio, ≈ noise). backend test_compare_noise, -k compare;
  e2e test_compare_diff, test_compare_tolerances, test_judge_a_run - green.
- 2026-11-26 · CC13: a verdict column per requirement + requirements met in a folder's runs table (job and CLI).
  backend test_summary; e2e test_welcome_cards, test_folder_of_recordings, test_sweeps_data_columns - green.
- 2026-11-26 · CC15 (rest): [[requirements]] and the Verification ready report; CLI check reads each file's own checks
  file. backend test_report_parts, test_cli_api, test_checks; Vitest reportReady / reportDoc; e2e test_report_parts,
  test_report_doc.
- 2026-11-26 · CC15 (generic templates) + CC17: Actuator effort, Frequency content, Many runs as an envelope; the
  library's Any data first, flight logs grouped; generic words in maps / step response. e2e: test_any_data_templates
  (new, 3), test_templates_recent_badfiles, test_object_templates, test_template_tabs, test_first_minute,
  test_one_per_plot, test_flat_line_solo, test_fresh_user, test_workflows, test_features -k template - green; backend
  test_templates.
- 2026-11-26 · CC4: the span's Note / Find similar / What changed? in the plot's ⋯ and right-click menus
  (spanActions.ts), the head's bar gone. e2e: test_plot_polish, test_conditions, test_what_changed, test_plot_room,
  test_welcome_cards - green; tsc, oxlint (168, none new), Vitest.
- 2026-11-26 · CC3 (more): Checks' flags note and the checks file's line as tooltips; Sweeps' step intros at most two
  lines (the whole in the tooltip), *More than one to optimize?* the Optimize column's tooltip, *Need finer resolution?*
  the Next runs button's. e2e: test_sweeps_flow, test_checks_view, test_sweeps_workspace, test_welcome_cards,
  test_study_common - green.
- 2026-11-26 · 1.38.0 Phase 2, second part: CC3 CC5 CC6 CC8 CC10 (part) CC15 (part) CC19 CC20 CC23; docs for 1.38
  (GUIDE, GUIDE.he, features, limitations, command-line, README). quick_check green; e2e: test_features (126, two flaky
  under load - green alone), test_report_doc, test_report_parts, test_error_segments, test_object_frames,
  test_missing_choice, test_sweeps_flow, test_sweeps_groups, test_plot_menus, test_tab_band, test_less_clutter,
  test_checks_view, test_compare_diff, test_compare_tolerances, test_templates_recent_badfiles, test_template_tabs,
  test_move_plots_tabs, test_what_changed, test_conditions, test_welcome_cards, test_needle, test_plot_room,
  test_messages, test_first_minute, test_pyops - green. Phase 3 counts measured (SPEC_1_38.md).
- 2026-11-26 · 1.38.0 Phase 2, first part: CC1 File ▾ / Settings, CC2 Sweeps in the top row, CC7 Checks' tabs and words,
  CC9 one Open, CC11 requirements, CC12 profiles (any data, the user's), CC14 Simulink names, CC16 simulation examples,
  CC18, CC20 / CC21 (part). quick_check green; e2e run: test_file_help_menus, test_export_recording, test_messages,
  test_calm_screen, test_folder_of_recordings, test_study_common, test_sweeps_workspace, test_sweeps_flow,
  test_sweeps_data_columns, test_sweeps_groups, test_fresh_user, test_template_tabs, test_workflows, test_first_minute,
  test_settings, test_unsaved_close, test_tour, test_report_doc, test_judge_a_run, test_features, test_checks_view,
  test_welcome_cards, test_templates_recent_badfiles, test_overview_strip, test_file_browser_edit, test_study_demo,
  test_map_memory, test_study_loop, test_file_colours, test_perf_budget - all green (test_welcome_cards' picture test
  green once the three new cards' pictures were made).
- 2026-11-26 · 1.38.0 started (owner: one finished version - calm and clear, any data, not ArduPilot-centred). CC0:
  the judge's JR1 / JR2 cherry-picked from `judge/release-1.37.1` (without its 1.37.1 bump - that branch is superseded).
  quick_check green; backend test_formula_limits; e2e not run yet.
- 2026-11-26 · 1.38.0 Phase 1: 19 screens shot (dark / light, en / he) and counted (controls, TopBar, prose, boxes);
  the ArduPilot / capability audit; the spec docs/dev/SPEC_1_38.md (CC1-CC23). Owner: approved, build it all; I5 no.
- 2026-11-26 · CC18 the lint gate (tools/lint_baseline.py in quick_check + ci). quick_check; e2e test_messages.
- 2026-11-25 · RW round 2 (both reviewers: YES once one blocking item each is fixed): RW9 Sweeps with no limit -
  Hold every condition / Fail / the holds column "–", Show: All; RW10 Checks - a log's health check (or a checks
  file) before the automatic flags, 3 cards + "+N more", the strip's chip from the same parts; RW11 the Similarity tab
  marked (Tab.kind, optional) and reused after a restart, its name in today's language; RW12 the timeline names the
  event's own signal it does not draw. test_compare_tolerances raced the detail's 350 ms refresh - now waits for the
  end state. Checks: quick_check; Vitest similarityTab.test.ts; e2e all test_sweeps_*, test_needle,
  test_folder_of_recordings, test_welcome_cards, test_checks_view (5), test_plot_polish, test_overview_strip,
  test_plot_room, test_flat_line_solo, test_compare_diff, test_compare_params, test_compare_tolerances (x6),
  test_judge_a_run, test_tab_band, test_workflows, test_features -k "P01 or compare or tab", test_what_changed - green.

- 2026-11-25 · RW (the three-agent review, judge's round 1) on branch review-1125, one commit per fix: RW1 Checks /
  Sweeps never green with nothing judged (the automatic flags counted and listed), RW2 the report (file names not
  paths - Settings *Files in a report*, name=value parameters, non-zero counts, flags first in What to look at), RW3
  What changed? counts that add up + the first change's time + one name, RW4 the top bar's *Open ▾*, RW5 a Compare row
  click in a Similarity tab of its own, RW6 the demo's last line goes when the user leaves it, RW7 the similarity %
  defined and the units, RW8 the flag's 24 px target. Checks: quick_check (tsc, Vitest 311, backend pytest, mypy);
  backend test_report_parts; e2e test_checks_view, test_sweeps_flow, test_sweeps_workspace, test_sweeps_groups,
  test_sweeps_data_columns, test_folder_of_recordings, test_welcome_cards, test_plot_polish, test_findings_report,
  test_report_parts, test_report_doc, test_live_report, test_settings, test_confluence_copy, test_what_changed,
  test_features (whole), test_plot_room, test_conditions, test_file_help_menus, test_first_minute,
  test_templates_recent_badfiles, test_tour, test_unsaved_close, test_workflows, test_calm_screen, test_messages,
  test_aligned_plots, test_plot_menus, test_compare_diff, test_compare_params, test_compare_tolerances,
  test_judge_a_run, test_cursor_labels, test_file_colours, test_less_clutter, test_tab_band, test_overview_strip,
  test_flat_line_solo - all green. Not the whole suite (end of the round, after the reviewers).

- 2026-11-24 · The build of v1.36.0 failed on Windows (owner pasted the log): backend test_rawlink - a UDP link's
  bytes went back in time. time.time() on Windows moves in ~16 ms steps; chunks of one step had one stamp, and each
  chunk's bytes are 1 µs apart from it, so the next chunk overlapped. Fix: svcore/rawlink.py stamps with wall time at
  start + perf_counter; read_svraw keeps every byte after the one before (old recordings too). New test
  test_chunks_with_one_time_stay_in_order. Backend test_rawlink 4 / 4, mypy. In the 1.36.0 section (not published:
  the build failed) - the owner moves the tag v1.36.0 to this commit.

- 2026-11-24 · The reviewer: "APPROVED FOR RELEASE" (re-checked 1-18 on 44c4177). Its suggestion done (index.css's
  parts say so in their header). The whole e2e one file at a time again: 100 files, 550 passed; test_report_doc's LaTeX
  test (no TeX), test_file_browser_edit once under load (alone: 3 / 3 twice). Release 1.36.0 prepared: version, CITATION,
  CHANGELOG highlights, validation page, mkdocs --strict. The owner tags v1.36.0.

- 2026-11-24 · Reviewer (session_0146GPW2guKSxqJE46HkbNSn) batches 1-2, 18 points; answered and fixed forward:
  897d6da (a page stays a page while playing; e2e), eddf8d4 (demo lines: a step done by hand moves on, reportDemo in
  two steps, struct label, fields in view, Hebrew buttons in the noun form, texts), 491d428 (Messages head padding,
  chosen card corner, Sweeps title on narrow windows, rail aria-label i18n), 44c4177 (CHANGELOG wording, the 930 px
  limitation). #1 (design test) fixed in 16ed922 by reading index.css with its parts, not by moving rules (the
  cascade). quick_check all green (Vitest 311, backend 1520, mypy); e2e test_welcome_cards, test_report_parts,
  test_plot_room, test_messages, test_cursor_labels, test_sweeps_flow, _workspace, test_settings. Waiting for its
  re-check.

- 2026-11-24 · Fix forward: backend test_design_tokens failed after the index.css split (its parts in styles/ counted
  as an area's file, and the token checks read index.css only). The test now reads index.css with its parts and checks
  they are imported right after it, in order. Backend 1520 passed.

- 2026-11-24 · The whole e2e one file at a time after UX5: 100 files, 539 passed, 2 failed - test_report_doc's LaTeX
  test (no TeX in this container, as in 1.35.0) and test_map_smooth::test_playback_redraws_the_map_without_the_panels:
  App rendered on every playback frame since UX2 (usePlotsComeBack read the cursor with a selector; already failing at
  a638327). Fixed: a store subscription, no render. test_map_smooth 6 / 6, test_messages 16 / 16, test_what_changed.

- 2026-11-24 · UX5.5: five big files split by part (report.py, app/reportparts.py, routes/sweep.py, index.css,
  sweeps/state.ts), each its own commit, made in a separate worktree so the e2e running here were not disturbed; the
  CSS split checked by building before / after (byte for byte the same). Not split, with reasons (ROADMAP): Globe3D,
  TimeChart, GeoChart, bin_loader, csv_loader. Backend 1519 passed, mypy clean, Vitest 311; e2e test_confluence_copy,
  test_report_doc (LaTeX test fails without a TeX, as in 1.35.0), test_live_report, test_findings_report,
  test_sweeps_flow / _workspace / _data_columns / _big_table, test_messages, test_report_parts, test_needle.

- 2026-11-24 · UX5.4: the one-step demos lead on in 2-3 steps (look / compare or check / the report; sim: align then
  compare; investigate: cursors then What changed?). They still open what their cards show (the pictures promise it).
  tsc, Vitest; e2e test_welcome_cards (+1), test_plot_room (updated: the line moves on), test_cursor_labels,
  test_file_colours, test_less_clutter, test_tab_band, test_report_parts. The unused nvStudy string removed (UX5.3).

- 2026-11-24 · UX5.3: Sweeps - the steps row is the page head (the study's name with the area's icon; the Navigator's
  name head gone). Screenshots en/light, he/dark. Vitest; e2e test_sweeps_flow, _workspace, _charts, _data_columns,
  _groups, _big_table, test_folder_of_recordings, test_fresh_user, test_settings - all green. (Messages to the
  coordinator session were refused by the permission system; progress is reported here.)

- 2026-11-24 · UX5.2: Checks in the one frame (beside by default, a page with its ⤢: file + sections as the index,
  the section as the main column); screenshots en/light and he/dark checked. quick_check; e2e test_checks_view,
  test_event_navigation, test_tuning_tools, test_live_report, test_plot_polish.

- 2026-11-24 · UX5.1: the Inspector is not shown beside a page (decided: hide - it is all the plots' properties; a
  page's own context would be a second Inspector); its top-bar button off with a hint, back with the plots
  (rail.ts pageOnScreen). quick_check; e2e test_messages -k "inspector or one_home or serial_link".

- 2026-11-24 · Owner: "approved, continue; when done open a session that challenges you and asks questions - answer and
  fix until it is satisfied and approves a release"; "whenever a session starts to fill up, open a new one". UX1-UX4
  fast-forwarded to main (v1.35.0 already tagged at 53ae002). UX5 handed to a fresh session (the first one was full).

- 2026-11-23 · UX1-UX4 (owner, Hebrew: modular code; Investigate / other panels without room; messages only by a
  right-click; examples that open finished - then "one whole, coherent app"): App.tsx -> shell/ (effects, Dialogs,
  CursorValues, panels, PanelFrame); rail.ts the panels' table with place / width / isFull; Investigate, Messages as
  pages in the Report's anatomy (index + main, the demo's line), the plots back when an action needs them; AddStream
  form; demoGuide steps (serialLink, linkStructure, gpsNmea, reportDemo open raw), the label *a test report, step by
  step*; tests: Vitest panelPlace (3), e2e test_messages (+ test_add_a_stream_form), test_report_parts; media scripts
  follow the steps. On branch claude/cleanup-layout-guides - 1.35.0 is not tagged yet, main left as it is.

- 2026-11-23 · Release 1.35.0 prepared (owner: "yes - update all the documents"): version 1.35.0 (build.bat, version.py,
  CITATION 2026-11-23, installer .iss + version_info, install.md), CHANGELOG 1.35.0 – 2026-11-23 with highlights; README
  (the report editor's undo and comments, English + Hebrew), GUIDE.md / GUIDE.he.md (Asked before, the editor's keys;
  he: the field rows, Add a stream, the stream's ⋯), limitations (the editor's undo and Asked before are not saved);
  ROADMAP: MSG10, WC5, RE4 (editor - the ID was the built-in LaTeX's), FB1, the release. Validation page. Pictures 42
  48 49 50 51 52 53 55 56 57 (57 with TeX Live installed in the container). The whole e2e one file at a time: 100
  files, 545 passed, 1 failed - test_report_doc::test_latex_report_written_in_latex_typeset_offline, no TeX in the
  container; after `apt-get install texlive-xetex ...` test_report_doc 5 / 5.
- 2026-11-23 · FB1 - the file dialog lost the row click (the flaky test_messages direction-column test). Cause: after the
  serial-link example the dialog starts in examples/serial_link, which also has link_mixed.csv; the test typed the data
  folder + Enter, `goto_folder` saw the path box (not the listing) and clicked link_mixed.csv in the OLD list; the new
  listing then reset the pick - Open disabled. A real user bug too (a slow folder, a click on the old list). Fix: while
  another folder is listed, the old list is `inert` (dimmed after 0.2 s). Test: test_file_browser_edit
  ::test_a_click_while_another_folder_loads_is_not_lost (the new listing held back by the test; failed before the fix). e2e: test_file_browser_edit,
  test_messages, test_templates_recent_badfiles, test_first_minute, test_fresh_user, test_workflows, test_features (126)
  green; the serial-link + direction-column pair 12 of 12.
- 2026-11-23 · MSG10 / WC5 / RE4 pushed to main (the owner's patch). quick_check green, `npm run build`, mkdocs --strict;
  e2e test_messages 14, test_what_changed 12, test_report_parts 3, test_live_report 6 passed; test_report_doc 4 passed,
  test_latex_report_written_in_latex_typeset_offline failed twice: this container has no LaTeX ("No LaTeX on this
  computer"), not the patch. ci by hand: green (frontend, backend 3.9 + 3.12, e2e).
- 2026-11-23 · docs for MSG10 / WC5 / RE4: messages.md (Add a stream, the stream's ⋯, the structure form's rows),
  reports.md + reports.he.md (comments, the editor's keys), features.md (three lines). `mkdocs build --strict` green.
  The whole e2e one file at a time (101 files): 544 passed; test_messages::test_decode_as_messages_both_ways_with_a_direction_column
  failed once - after the serial-link example its Ctrl+O dialog's Open stays disabled (the row click lost); the same on
  main without these changes (3 of 12 runs of the pair), alone always green. Open: find why the click is lost.
- 2026-11-23 · RE4 (owner: "Ctrl+Z in the report's editing; a comment with Ctrl+/ and so on"): `editText.ts` (the editor's
  history - a step per pause or per piece put in, with the selection; toggleComment, indent, move, duplicate lines;
  stripMdComments) + editText.test.ts; ReportScreen keys and ↶ ↷ <!> in the toolbar; `prepareDoc` leaves Markdown
  comments out (their references too). Vitest 308; e2e test_report_doc (5, new test_editor_undo_a_comment_and_line_keys),
  test_report_parts, test_live_report, test_findings_report, test_report_*_zoom green.
- 2026-11-23 · WC5 (owner: "another investigation of what changed; and just remove it"): `ui.wcEarlier` (UI only, not
  saved), `investigation.ts openWhatChanged` (the shown span goes to the earlier ones; the chart's ? and the panel's button
  use it), *Asked before* chips in Investigate (open / ✕ / Clear all), *What changed between the cursors?* while one is
  shown. e2e test_what_changed (12, new test_another_span_keeps_the_first_one_to_open_again_or_remove) green.
- 2026-11-23 · MSG10 (owner: "removing one variable removed a whole group; a stream once defined cannot be removed; how do I
  define another TX"): StructureEditor - a row per field (✕ in sight, the conversion folded under it, Undo in the notice),
  a message removed only from its 🗑 after a question, messages fold. MessagesPanel - each stream's ⋯ (Fold, Start over,
  Forget the definition / Remove from the list; `messages.ts forgetStream`, one commit), *Add a stream* (any signal, byte-like
  names first). e2e test_messages (14, new test_remove_one_field_a_message_and_a_stream) green; quick_check: test_rawlink
  UDP failed once under load, alone green. Not yet: What changed keeping earlier spans (spec to the owner).
- 2026-11-22 · Release 1.34.0 again: the whole e2e one file at a time - 100 files, 541 passed; test_study_loop 1 failed under
  load (79 s), alone 3 / 3 twice (19 s). The owner moves the tag (commands given).
- 2026-11-22 · Z1 (owner: "zoom on y, everywhere"): the app's XY / FFT / step / envelope and every plot of the HTML page; the
  wheel's keys as the app's time plot. CHANGELOG: everything after the v1.34.0 tag folded into 1.34.0 (the owner had not
  released it: the tag is moved). e2e test_zoom_values, test_report_xy_zoom, test_report_linked_zoom, test_live_report,
  test_tuning_tools green; the whole suite next.
- 2026-11-22 · CP7 (owner: "a copy as a high-resolution picture"): Settings -> Copied pictures, Copy image and the static copy
  drawn again at 2 / 3 times. backend test_clip (6), e2e test_features (126), test_settings, test_confluence_copy green.
- 2026-11-22 · CP6 (owner: where on the page; copy / move after; a drag onto Chrome opens it): markers, headings, the choice;
  data-page; text/uri-list. backend test_confluence (6), test_clip (5), e2e test_confluence_copy (4) green.
- 2026-11-22 · CP5 (owner: "drag the plot or the tab out - HTML by default"): DownloadURL + picture + title; the toast after a drop
  outside. e2e test_confluence_copy (4), test_move_plots, test_move_plots_tabs, test_features (126) green.
- 2026-11-22 · CP4 (owner: "how do I test the Confluence export without Confluence?"): tools/try_confluence.py - the tests'
  stand-in as a tool, now showing the page (its macros drawn) and its attachments; e2e test_confluence_copy opens it and sees the plot.
  Fixed: Confluence Cloud has neither the HTML macro nor user macros - the page gets a link (test_confluence 5).
- 2026-11-22 · Release 1.34.0 prepared (owner: "yes - then release"): the whole e2e one file at a time - 99 files, 539 passed, none
  failed; pictures 52 53 55 56 (the bytes view, the step 4 list, the `message` lane); backend 1516, Vitest 301, mypy, mkdocs --strict.
- 2026-11-22 · MSG9: the proposal reads the MSG8 test stream right by itself; Not the type byte; Messages 520 px. backend all,
  e2e test_messages (13) green.
- 2026-11-22 · CP4 (owner: "the easiest way to throw an interactive plot straight to Confluence"): app/confluence.py, routes, Settings,
  Send to Confluence in the plot / tab / Ctrl+K. backend test_confluence (3), e2e test_confluence_copy (3), test_settings green.
- 2026-11-22 · MSG8 (owner: "hex to double and ascii"; "several bytes with a formula; is it clear"): byte view modes, reads-as, double /
  text in the menu, ascii fields, a field's formula. backend all (1512), e2e test_messages (12), Vitest, mypy green.
- 2026-11-22 · MSG7 (owner: "plot which messages passed in order, their histogram; choose one message and get its variables"): the
  recording's `message`, skip, the step 4 list and Plot. backend all (1511), e2e test_messages (11) green.
- 2026-11-22 · MSG6 (owner: "the footer was detected as the header too - maybe by time"): reproduced - a recording that starts inside a
  message framed from the footer in 22 of 24 cases; with the pauses 0 of 24. backend all (1511 passed), e2e test_messages (10),
  test_report_parts green.
- 2026-11-22 · MSG5 (owner: "any column with several values, the user says which is TX and which RX"): direction_values + route,
  rxValue, StreamEditor pickers. backend test_bytestream (14), e2e test_messages (9) green.
- 2026-11-22 · build run 45055081958: the AppData fix worked (Tectonic found its folders); next on Windows: "texbundle.zip doesn't
  specify a valid bundle" - Tectonic reads -b as a URL first and D:\... is the scheme "d". svcore/latex.bundle_arg: a drive path
  as file:///D:/... (make_tex_bundle.py too); test_report_latex::test_tectonic_bundle_argument_on_windows_is_a_file_url.
- 2026-11-22 · CP3 (owner: Confluence 10.2, interactive): the user macro (Velocity template, the same script as the HTML macro),
  the markup copy, the setting and the save button. backend test_clip (4), e2e test_confluence_copy (2), test_settings,
  test_space_and_settings green.
- 2026-11-22 · HL1 (owner: "can all the plots in the HTML export be linked when zooming"): viewer.js linked() - a tab's time plots
  share zoom and cursor, the 🔗 button in the header (report.py, reportdoc.py strings en / he). test_report_doc's LaTeX test: the
  ```latex block's picture checked only with a computer TeX (the built-in typesets documents) - the rest of it now passes here with
  the built-in Tectonic alone (bundle from build run 45053658269). e2e test_report_linked_zoom (new), test_report_xy_zoom,
  test_report_doc, test_confluence_copy, test_live_report, test_report_parts green.
- 2026-11-22 · build run 45053658269 (manual, after RE4): tex-bundle green with Hebrew (552 files, 13.2 MB); Linux, macOS green;
  Windows backend: the built-in Tectonic failed in the tests ("Unable to find standard directories") - conftest's temporary
  USERPROFILE had no AppData, from which Windows resolves its known folders; conftest makes them. test_rawlink UDP failed
  once on Windows (same length, other bytes; green in every earlier run, untouched by RE4) - watched, not changed.
- 2026-11-22 · test_report_doc failed now and then (a formula missing from the preview): two previews drew the same formula in
  two threads - mathtext is not thread-safe; the failure was cached. reportdoc._MATH_LOCK; backend
  test_formulas_drawn_at_once_by_several_previews (32 threads: 145 / 160 failed without the lock); e2e test_report_doc 4 / 4 runs green.
- 2026-11-22 · RE4 the built-in LaTeX (owner: "a light solution like that we can bundle - yes"): Tectonic 0.17.0 pinned with its
  SHA-256 (tools/get_tectonic.py: Windows 51 MB unpacked / 21 MB zip, Linux 26 MB) + a bundle of the TeX Live 2023 files the
  samples read (tools/make_tex_bundle.py: xelatex -recorder on the app's own LaTeX - Markdown report, LaTeX document with the
  usual packages, Hebrew report with --hebrew, formula picture - + the format's files + the fonts opened by name; 471 files,
  9.3 MB zipped; --check typesets every sample with Tectonic from the zip alone, -C). svcore/latex.py: the computer's TeX
  first, then the built-in (engine "tectonic", TECTONIC_CACHE_DIR ~/.signalviewer/tectonic: the format is made once, ~6 s,
  then ~1 s a report); a missing package named as not in the built-in. reportdoc: MathML (latex2mathml, MIT, 79 kB) when
  neither mathtext nor a TeX can draw a formula; align / aligned as arrays. build.yml: job tex-bundle (ubuntu-24.04,
  TeX Live + polyglossia/bidi + FreeSerif, --hebrew --check) -> every build downloads it and gets Tectonic for its OS;
  SignalViewer.spec carries app/tex; the PyPI package does not. Hebrew in the bundle is checked only in CI (no bidi.sty
  here; the download of its source was not run). Tests: test_report_latex (7: built-in typesets, errors at the line, a
  missing package; MathML with no TeX), full backend 1505.
- 2026-11-22 · HTML page, XY plot (owner: "in the HTML export the zoom is only on x, not in XY"): viewer.js - a box zooms both axes
  (the selection was read after uPlot cleared it, and an auto y re-ranged after x), the wheel zooms both around the pointer (Shift x,
  Alt y), double click resets; window.__svPage for tests. e2e test_report_xy_zoom (new), test_report_doc, test_confluence_copy,
  test_live_report green.
- 2026-11-21 · Release 1.33.0 prepared (owner: "I only apply the patch, ready for a version"): version 1.33.0 (build.bat, version.py,
  CITATION 2026-11-21, installer .iss / version_info, install.md), CHANGELOG with highlights, README + Hebrew, features, limitations,
  reports(.he) LaTeX, GUIDE.he messages steps, validation page, pictures 42 48 49 50 51 55 56 and the new 57 (LaTeX; media scene
  img_57 needs TeX and SV_CHROMIUM). The WHOLE e2e one file at a time: 97 files, 526 passed, 1 failed - test_study_loop (the known
  one): a step clicked while a round's first results were read was put back by firstResultsIn (sweeps/studyStore.ts) - it now keeps
  where the click went (goFlow counts the clicks: flowAsked); 18 / 18 runs green after, test_study_* and test_sweeps_flow green.
  quick_check green, mkdocs --strict green. Hebrew in LaTeX not compiled here (no bidi.sty in this container).
- 2026-11-21 · RE3 (owner: "the app should support full LaTeX like Overleaf, but everything must work offline"): the computer's own
  TeX (svcore/latex.py), the LaTeX project and the LaTeX document (app/reportlatex.py), ```latex blocks and formulas mathtext
  cannot read drawn by TeX in the page / PDF / Word, *Written in: Markdown / LaTeX*, *PDF (LaTeX)*, *LaTeX (.zip)*; a value's `{{`
  is the last pair of a brace run (prepareDoc), so `\textbf{{{ max(Speed) }}}` works. Checks: quick_check green; backend
  test_report_latex (5); e2e test_report_doc (4), test_report_parts, test_messages, test_live_report, test_findings_report,
  test_confluence_copy, test_less_clutter, test_fresh_user - green. Decisions: docs/dev/REPORTS.md RE3.
- 2026-11-21 · MSG4 (owner: "identical patterns that can be the header or the footer, propose the template, the user defines it and
  it is clear how; then the variables into the recordings, saved to CSV like any input; an automatic report"): the stream editor
  as four numbered steps; svcore/msginspect.py (patterns, frames with roles and values, the whole stream counted) and
  /api/messages/inspect; protocol.frames_binary (parse_binary uses it); ByteView.tsx - a click on a byte says what it is
  (messages.ts applyRole); the template proposed when a stream is opened (*Propose again* replaces *Propose a structure*);
  step 4 *Save as a file*; FileBrowser: a recording with no file behind it ("python:…") is not a start folder (it opened
  "Folder not found"). docs/messages.md rewritten as the four steps, picture 56 (media scene img_56). Checks: backend
  test_msginspect test_protocol test_bytestream, Vitest messagesRole, e2e test_messages (8 green).
- 2026-11-20 · The training film narrated (owner: "a training film with a narrating voice that explains the capabilities and how
  to use them"): tools/narration.py (Piper, en_US-lessac-medium, offline once fetched; clips laid at the film's moments, the cut
  waits taken out), make_training_video.py - every chapter spoken, a new chapter 6 Messages (the panel, propose, make the
  recording, live links), chapter 7 Reports on the report made for you; the script brought up to date (examples without a
  welcome card through Help -> Examples). README: picture 55, the film's line. A Hebrew voice exists in Piper (he_IL) - offered.
- 2026-11-20 · Release 1.32.0 ready (with MSG3): CHANGELOG (MSG3 bullet, highlights), README (English + Hebrew), docs (messages.md
  with picture 55, features, limitations, reports), every README / docs picture made again (the rail's new button; 53 in the
  panel; 55 new) and the welcome cards; the media script's fixes (two helpers named `_example`, the MAVLink selector meeting
  the link section - also in test_features). Checks: the WHOLE e2e one file at a time - 97 files: 96 green; test_less_clutter
  failed on its button budget (the new Messages rail button: 55 -> 56, then green); **test_study_loop::test_a_copy_of_the_demo_runs_the_loop
  fails - also on d2edd52, before MSG3** (after the loop's round, *Results* in the step bar leaves the screen on Next runs; no
  `[data-shot=study]`) - pre-existing, open, the owner decides whether it blocks the tag; quick_check green; mkdocs --strict green; the validation page unchanged. Pushed to main (owner's word, [ci] in the release
  commit); the owner tags v1.32.0.
- 2026-11-20 · MSG3 (owner: "one central place for all the message data - MAVLink, NMEA, general messages"): the Messages
  panel (MessagesPanel.tsx, StreamEditor.tsx - the dialog removed), app/routes/messages.py (the /api/messages/* routes moved
  there from analysis.py; library list / get / save / reveal; streams), Live ▾ → Listen to a link from the library, the .svraw
  toast, `[[messages a, b]]`. Tests: backend test_messages_library (2); e2e test_messages (7: the panel replaces the dialog,
  a new one for the panel, the running link in it). quick_check green.
- 2026-11-20 · MSG2 footer (owner: "a footer"): `footer` hex - a message without length / size ends at it, a checksum before it,
  proposed when every message ends the same; text `end`. Sturdier guesses: byte order by which byte changes less, signed when
  just below zero, 32-bit when the top bytes hardly move. Example: serial_link/sensor_uart.csv + sensor.svmsg.json.
- 2026-11-20 · LINK1 (owner: "listen to a UART, parse the variables; or UDP; save it to a file and show it"): as Live MAVLink -
  svcore/rawlink.Receiver records serial (pyserial) / udp / tcp / tcpin to `.svraw` ("SVRAW1\n" + per chunk >QI receive time
  µs, length, bytes) with the structure beside it (.svmsg.json); load_svraw decodes by it (else a `byte` signal); livewatch
  reads an .svraw again whole on growth; /api/link/{start,stop,status,ports}; Live ▾ → Listen to a link (connection, the
  messages: NMEA / a file / a kept structure / bytes); tools/send_link_demo.py plays the examples over UDP / TCP.
- 2026-11-20 · MSG2 (owner: "define the message structure - the variables' types and the messages - and the app turns it into
  a recording's signals; or it finds the repeating pattern and proposes header1, header2, length, checksum; NMEA with commas,
  numbers as text; LSB / MSB"): svcore/protocol.py - binary (header, length / size / per-message size, type, checksum, fields:
  u8..f64, le / be, scale, add, bits, labels) and text (start, sep, *HH, fields by index: number / int / text / lat / lon /
  hhmmss / ddmmyy; a message id matches the sentence with or without its talker); parse -> a pushed run "python:messages/<name>"
  (session: not saved as a file, re-made from ws.messageStreams[].made with the same id); suggest - NMEA when the bytes are
  `$…` text (unknown sentences by place), else the framing found + fields guessed by smoothness between messages (f32, i32
  with sign-only top bytes, i16 / u16 le / be - signed when it crosses zero, two bytes when the high one hardly moves and the
  low one never wraps, counter, flags, b<n>); the .nmea reader; the dialog's structure part (Propose / NMEA / Load / Save,
  form or JSON, per direction, Make the recording); examples linkStructure (link_tx/rx.svmsg.json, the demo's payloads now
  real values) and gpsNmea (receiver.nmea, receiver_uart.csv); docs/messages.md. Decisions: a recording, not derived signals
  (many fields, each message its own times - a file's shape); fields named by place when proposed (value_4, b10) - the user
  names them.
- 2026-11-20 · MSG1 checked: quick_check green; e2e test_messages (2, new), test_report_parts (3), test_report_doc (3; one
  failure under load, green again alone), test_welcome_cards (10; Help → Examples now 13), test_fresh_user (6),
  test_live_report (6), test_findings_report (2), test_confluence_copy (1). The whole suite not run yet (end of round).
- 2026-11-19 · MSG1: svcore/bytestream.py (framing found by itself, resync, a direction column), the op `messages`, *Decode as
  messages…* (a tab: bytes, type, length, interval, checksum ok), `[[messages]]` + *Link review*, `[[overview]]` leaves byte
  streams out, demo examples/serial_link (owner, mid-task: TX and RX as two signals; one signal mixed with a dir column; a report
  with plots). Decisions: the demo is its own example (not in report_demo, whose automatic report would get a link section);
  Fletcher-16 is UBX's (wraps at 256); a heartbeat breaking the order still lets the 6-message sequence stand (>= 90 %);
  CHANGELOG lines in 1.32.0 (not tagged yet - move to Next if the owner prefers). Pushed first, checks after (owner's word).
  The owner then asked how a signal is defined as messages - only TX, only RX, or both with a direction column: the dialog
  *Decode as messages* (components/MessagesDialog.tsx) keeps `ws.messageStreams` (sources, carries, dir, txValue, header,
  checksum; optional field, old sessions unchanged), sent with [[messages]] and the library's scan. And (owner): the
  packet's make-up as a table (fixed header, length / type byte and its kinds, payload per kind, checksum or none) and the
  messages in order (the first 40 + a plot of the type over the first 2 s). Then the owner's addition (requests /
  replies, handshake - spec above): built, the demo regenerated with a protocol (known answers in test_bytestream).
- 2026-11-19 · CLR1: Clear → *The report* (text + pictures, asks when written, one Undo), the clear-tabs toasts say when the
  written report points at the cleared tabs (+ *Clear the report too*), the Report screen's ↺ menu (*Empty* / *Back to the
  report from the tabs*). e2e: test_report_doc (3), test_features -k clear (5).
- 2026-11-19 · RE2 (1.32.0): ready reports made of ready-made parts - tracking, navigation, states, trajectory (a map), moments,
  differences (overall / in its region, the central region, first divergence), overview (any recording), summary, toc; the library
  (categories, guessed reference / baseline, my report templates, my parts); paste tables / pictures; a template carries its report;
  the demo (examples/report_demo, Help -> Examples). Whole e2e one file at a time: 512 passed (two Sweeps files failed while the UI
  was rebuilt during the run; alone green). Merged into main on the owner's word. Details: `git show 4f514f27:docs/dev/TASKS.md`.
- 2026-11-19 · Cleanup (owner, before the release): the two report plans merged into `docs/dev/REPORTS.md`, this file trimmed,
  the PR template's i18n path fixed; project skills in `.claude/skills/` (checks, release, report part, media); README reviewed.
- 2026-11-26 · Release 1.37.0 prepared after the three-agent review (critic / advocate / judge, rounds 1-4, both reviewers YES): review-1125 merged into main; version, CITATION, CHANGELOG highlights, features / GUIDE / GUIDE.he, validation page, pictures; the whole e2e (100 files, 555 passed; test_file_help_menus fixed - waited for the END state; test_file_browser_edit green alone). The owner tags v1.37.0.
