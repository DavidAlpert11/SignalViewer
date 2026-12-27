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

| Task | Status | What is left |
|---|---|---|
| **REL 1.64.0** | RELEASED 2026-12-27: `v1.64.0` on 325599d9, the build green on the three systems, all files on the Release page; it holds all of 1.63.0, which was never tagged | the owner: approve `pypi` in the build run; copy the packages and `latest.json` into the updates folder |
| **1.65** | **PLANNING - nothing is built before the owner agrees** (spec 1.65 below); he is still sending impressions | plan with him, one topic at a time |
| **To the session that worked on `claude/wow-recordings` and Sweeps** | **Do not push to `claude/wow-recordings` or merge it: it is in 1.63.0.** `git fetch`, start from the newest `origin/main`; what you have that was never pushed (a Sweeps bug the owner says you were on) goes over it as small commits, for 1.63.1 | - |
| **MGR - one managing session from 2026-12-24 evening (owner)** | the one ordered list of everything open is right under this table: *The managing session's list* | - |
| **SF - Sweeps made anew around how the owner concludes (owner, 2026-12-23 / 24)** | BUILT, on main: SF-1 - SF-8 (rules A - W in `RUN_SWEEPS_FLOW.md`; found and signed in `reviews/sf/`). Seven of eight signers signed; new people's trust went 2-3 -> 4 of 5 | the five items of `HANDOFF_SWEEPS.md`, *What is left*; then "Sweeps is done" |
| **WOW - the whole app beside Sweeps (owner, 2026-12-24)** | BUILDING on the branch `claude/wow-recordings` (approved 2026-12-24; WA-1 - WA-14 done, the table in `WOW_APP.md`); merged only when Sweeps is done and the whole e2e suite passed (`WOW_APP.md`, `sketches/app_plan.html`, `reviews/wow/`) | his nine answers; then the seven trust fixes, the shared frame, Recordings, Report - after the Sweeps session is done |
| **INS-L - an inspection simulator's CSV in local metres (owner, 2026-12-24, brief from another session)** | IN WORK on `claude/wow-recordings` - **all four parts built with tests; what is left: `HANDOFF_APP.md`** - INS-L1 the false "0 collisions"; INS-L2 the mission stage in local metres (the existing frame conversion); INS-L3 reading `location_error_*.csv` with the origin from `site.json`; INS-L4 a synthetic example | Open, not in this task: many runs' chips grouped; inspection points drawn as 30 m poles; event marks in 3D for a CSV. Limits: no results, numbers or code of the paper or its repositories (no licence there), synthetic data only, no new dependency. Shown to the owner before main |
| **SM-E - the owner's exe: its own start folder, the full command shown (owner, 2026-12-22)** | SM-E1 - E16 DONE 2026-12-22, on main after 1.61.0 (E10 same file for all + the bin / XML example and a C program, E11 a run by its number, E12 the number is no scenario, E13 shorter Run settings, E14 the file of a variable in Columns, E15 the columns from a CSV / a template, E16 results in the program's folder emptied and started over, E6 match by the `per` column, E7 the round's json beside its results, E8 a file for each variable, E9 the program folder and a relative `-o`); CHANGELOG `## Next` | offered to the owner, not started: a pattern offered when no result file is found; every command of a round in a table; a release when he asks |
| **SM-E17 - E20: one tidy Sweeps flow (owner, 2026-12-22: "an ordered, convenient version of Sweeps with all the steps ... the reports too")** | E17 DONE (one step *Columns and goal*, four steps, weights drive the loop, the columns' file keeps the goal, rename / delete carry the goal; docs en + he by an agent). E18 part 1 DONE (backend: the study's report - answer first, weighted goal said, space as typed, command, failures). Reviews by fresh agents, notes in the session's scratchpad, summarised in ROADMAP SM-E19 / E20 / RP | OPEN: E18 part 2 (a Report button in Results and Next runs; one score, one direction and one rounding in Results, Next runs and the report; the table part's Best 5 with a column per objective; `study report` in the CLI); E19 Next runs (Run settings first and not closing by itself, a Folders block with resolved paths, command presets / Insert / My commands, one primary button); E20 polish (the toast over the footer, the example banner folding when done, one word per thing, Hebrew isolates, the same Columns layout before and after runs); RP (the Report area: automatic report order and conditional sections, fewer ready reports, a first-use card); the reviews of Messages, Recordings, Live / maps, the front door: decide when they return; the whole e2e suite at the end |
| **REL 1.62.0** | PREPARED 2026-12-23 (owner: "prepare a release as fast as possible"): the version in build.bat, version.py, CITATION.cff (2026-12-23), the installer's two files, server.json, docs/install.md; CHANGELOG `## 1.62.0` with highlights; What's new `wn_162_1` - `9`; docs/validation.md remade; features.md and limitations.md lines; install.md test counts. NOT done: the pictures in `docs/images` (none remade this round - the Sweeps ones show five steps, the overview shows *Templates ▾*), `examples/ardupilot/auto_report*` not regenerated, the README text not reviewed line by line. The owner tags. |
| **REL 1.61.0** | PREPARED 2026-12-21 (owner: "finish this round with a new version ready"): the version in build.bat, version.py, CITATION.cff (2026-12-21), the installer's two files, server.json, install.md; CHANGELOG `## 1.61.0 – 2026-12-21` with highlights; What's new 1.61.0 (wn_161_1 - 6, en + he); README (en + he: Monte Carlo, the command line, fifteen cases), features, limitations (SM's left-open items), command-line (`study-set --mc*`, `study-next --samples`, `sweep --mc-statistic`, `study-merge` = Merge now), launcher / common-gains (en + he) reviewed; validation page (32 of 32); pictures NOT refreshed (the manager decides: the Sweeps contour chart, the Monte Carlo section and 70_sweeps_case are new on screen); live reports unchanged. checks: see Log | the manager: the check results in the Log, the whole e2e suite / `[ci]`; then the owner tags `v1.61.0` |
| **SM - Sweeps: own-format launcher, Monte Carlo, round-end merge, tolerant loading, contour (owner, 2026-12-21; four work packages, a manager merging)** | DONE 2026-12-21 - SM-A1 - A6, SM-B1 - B4, SM-C1 - C7, SM-D1 - D4, and SM-R1 - R10 found by the final review and the manager's hand run (Stop now of the study's own command line, the loop after a stopped round, one merge at a time, this round's files, rows by the run's number, old studies' seed judging, incomplete samples, late leaders, warnings, `--run-on pc`, chance in Results, the samples in round 1) (ROADMAP SM); CHANGELOG `## 1.61.0`; study.schema.json gains `monte_carlo`, `pairs_exclude`, `status.settle_s` / `done_glob`, `runs[].run_index`, `tables[].assume`; B3: 10 000 files / 100 000 rows 3.90 -> 1.39 s, 3.35 -> 0.87 s, 23.1 -> 2.0 s at 2 ms per open | *Later - left open by SM* below: adaptive only per run; the count rule can end a merge-program farm round early; status no longer rewrites the table while a round runs; Start over restarts `run_index`; the skipped-lines notice lost from the Parquet cache (> 20 MB); a Goal statistic reaches an open table only when reopened; `;`-separated result files in a round's collection; Stop now may leave a half-written results file; intervals for the 10 leading sets only; no screen edits `chance`; with `next.scenarios: sample` a leader's extra seeds get freshly drawn scenarios |
| **REL 1.60.0** | PREPARED 2026-12-20 (owner: "yes" to 1.60.0): the version in build.bat, version.py, CITATION.cff, the installer's two files, server.json, install.md; CHANGELOG `## 1.60.0 – 2026-12-20` with highlights; What's new 1.60.0 (wn_160_1 - 3); two-runs (en + he) and features reviewed (README: nothing to change); validation page (32 of 32); picture 80 refreshed (the view bar); mkdocs --strict. The whole e2e suite ran on 6b6be3d, the code of 1.60.0 (only the version, docs, What's new strings and a picture changed since) | ci green on ca03df4 (frontend, backend 3.9 / 3.12, e2e); docs green - the owner tags `v1.60.0` |
| **NR - after 1.59: the update field case (A), Where parted's view (B), a Sweeps round always ends (C) (owner, 2026-12-20; three parallel workers, a manager merging)** | DONE 2026-12-20, ON MAIN - U1 - U4, P1 - P6 (P6: no tolerance on this screen), C1 - C8 (ROADMAP NR); CHANGELOG `## Next` (Highlights, Fixed, Added), limitations; study.schema.json gains `submit_returns`, `poll`, `cancel`. quick_check green, the whole e2e suite (Log) | U5 (optional) not done; proved only on Windows: update.ps1's progress window, the 'being installed' popup, `ProductVersion`, `taskkill /T` of a wrapper; real Slurm / HPC Pack (`poll`, `cancel`, `submit_round.ps1`, `run_one.ps1`); `tools/update_smoke.py` needs built packages (build.yml). The owner: the version (1.60.0 proposed) |
| **REL 1.59.0** | TAGGED 2026-12-19 (build green on Linux / macOS / Windows, release + PyPI done): versions in every file, CHANGELOG `## 1.59.0` with highlights, What's new 1.59.0 (already there), two-runs docs (en + he), the Hebrew README line, validation page (32 of 32) quick_check (tsc, oxlint, Vitest 887), backend pytest whole 3478 passed / 22 skipped, mypy, mkdocs --strict, the whole e2e suite 158 files / 967 passed (Log) | `[ci]` on GitHub after the push; then the owner tags `v1.59.0` |
| **IV - investigation across files (owner, 2026-12-17)** | DONE 2026-12-19 - IV1 - IV10, IV11 (the tester's three passes and their fix rounds); spec in Open specs | left (not wrong answers): T3-M2 a shift that is a large share of the run is not found (stated in two-runs); T3-M3 a range that starts where two runs are still exactly equal (pump RPM); two sensors whose difference wanders slowly and smoothly (AR / 1/f noise of a time scale of seconds over a minute) read as parted - stated |
| **REL 1.58.1** | PREPARED 2026-12-17 (branch `REL-1.58.1`, not pushed): the version in build.bat, version.py, CITATION.cff, the installer's two files, server.json, install.md; CHANGELOG `## 1.58.1 – 2026-12-17` with highlights; What's new 1.58.1 (one line); validation page (32 of 32); quick_check, root pytest, mkdocs --strict (Log) | the manager: `[ci]`, build.yml (its new package smoke steps); then the owner tags `v1.58.1` |
| **EX 1.58.1 - the installed app opens no example (owner, 2026-12-17)** | DONE 2026-12-17 on branch `EX-examples-installed` (not pushed): SignalViewer.spec takes every data file of backend/app, svcore, signalviewer from `tools/package_data.py` (chain_names.json and chain_model_template.json were never bundled - no recording opened in the Setup / Linux / macOS packages); the examples folder found beside the code (`example_data.shipped_dir`); clear messages; `tools/package_smoke.py` in build.yml (portable, PyInstaller, installed Setup fresh and upgraded, the wheel); `backend/tests/test_package_data.py`; CHANGELOG `## 1.58.1` | the manager: merge, `[ci]`, build.yml (its new smoke steps run there first: Windows Setup and macOS not proved here); release 1.58.1 when the owner asks |
| **REL 1.58.0** | PREPARED 2026-12-17 (REL158, branch `REL-1.58.0`): versions in every file, CHANGELOG `## 1.58.0` as one section with highlights, What's new 1.58.0 complete, README (en + he) / features / limitations / install / command-line reviewed, validation page (32 of 32), the live reports, mkdocs --strict; quick_check all green (Log) | the manager: the whole e2e suite, `[ci]`, build.yml; then the owner tags `v1.58.0` |
| **UP - the app finds a newer version and updates itself (owner, 2026-12-16)** | DONE 2026-12-17 - UP1 - UP9, UP2b, UP3b, UPl (ROADMAP); spec: `docs/dev/RUN_UP_MR.md` part B | proved only by build.yml: the installer kind's PowerShell (an all-users install elevated, the `.old` backup) |
| **MR - several recordings open: colours, which recording, quick operations (owner, 2026-12-16)** | DONE 2026-12-17 - MR1 - MR11 (ROADMAP), with LY1 - LY5, ANA / ANB / ANC, DS1 / DS2 of the same round; spec: `docs/dev/RUN_UP_MR.md` part C | - |
| **REL 1.57.0** | PREPARED 2026-12-16 (RG12): versions in every file, CHANGELOG `## 1.57.0` with highlights, README (en + he) / features / limitations / examples / install reviewed, validation page, the new example's card picture, mkdocs --strict; quick_check all green; the whole e2e suite (Log) and ci by `[ci]` (green on 885c0a5: frontend, backend 3.9 / 3.12, e2e) | the owner tags `v1.57.0` |
| **RG - several files that are one recording; reports a reader can follow (owner, 2026-12-16)** | DONE 2026-12-16 - RG1 - RG12 (ROADMAP); spec in Open specs | pictures of the README not refreshed (the report's scene 64 still true); the in-app preview does not fold (RP2: the page being written stays open) |
| **REL 1.56.1** | PREPARED 2026-12-15 (owner: "yes" to a patch release for SK): versions in every file, CHANGELOG `## 1.56.1` with highlights, features / limitations / install reviewed (README unchanged: nothing there about speed), validation page, mkdocs --strict; the whole e2e suite (Log) and ci by `[ci]` | the owner tags `v1.56.1` |
| **SK - Sweeps: a new limit does not redo the whole table (owner, 2026-12-15)** | DONE 2026-12-15 - SK1, SK2 (ROADMAP) | - |
| **AF - after 1.55: GN's leftovers and the open specs (owner, 2026-12-15: "handle everything for another version")** | DONE 2026-12-15 - AF1 - AF6 (the chain found once per report; the panel by the map icon's kind; Word's header; the IMU alone; TM notes part 1; **1.56.0 prepared**) | the owner tags `v1.56.0`; RX waits for his choice; the rest of the TM reviewers' notes (signoff.md: a check's precision to the data's resolution, the "(strict)" marks, the window's precision, the tolerance band once in a legend, a failed event linked to its Observation) |
| **GN - every stage of the chain checked in full (owner, 2026-12-15)** | GN0 - GN10 DONE 2026-12-15 (1.55.0 tagged, built) | - (BR1 done in AF3) |
| **SR - Run from the app: the owner's findings on the PID example (owner, 2026-12-14)** | DONE 2026-12-15 - SR1-SR11 (ROADMAP) | - |
| **TM - one test method for every report (owner, 2026-12-14)** | DONE 2026-12-14 - TM0 - TM8; sign-off: **all five reviewers SIGNED** (rounds 1-8, `docs/dev/reviews/tm/signoff.md`) | non-blocking notes of the reviewers (signoff.md) are later tasks; INS1 waits for the owner |
| **FD - findable by AI tools, convincing for people (owner, 2026-12-14: "in this version")** | DONE - `docs/llms.txt`, `docs/results.schema.json` (tested), a live report on the site (`live/flight_report.html`, `.he.html`, `.results.json`; `tools/make_live_reports.py`), `signalviewer-cli examples` (a tool in MCP too), one `uvx` try-it line (README, command-line, agents), `server.json` for the MCP Registry (a test keeps its version), README / home buttons. The README already opens with a GIF (47) | the owner: GitHub topics mcp-server, data-validation, ai-agents (the proxy refuses the write); after PyPI 1.54.0, `mcp-publisher publish` with `server.json`; Smithery / awesome-mcp-servers; community posts |
| **REL 1.54.0** | READY - example pictures, FD, versions in every file, CHANGELOG with highlights, docs review, the whole e2e suite (137 files, 822 passed), mkdocs --strict, ci run by `[ci]` | the owner tags `v1.54.0` (then PyPI and the MCP Registry: `docs/dev/OUTREACH.md`) |
| **RC - every leftover completed (owner, 2026-12-14)** | DONE 2026-12-14 - RC1 cleanup, RC2 lab folder's other parts, RC3 presenter lines, RC4 a profile's limit in Hebrew, RC5 the report research | RX (the report proposals) waits for the owner's choice; the whole e2e suite at the end of the round |
| **SX - Sweeps explained and working (owner, 2026-12-13)** | DONE 2026-12-14 - SX0-SX12 (sessions 1-4 = A; in parallel B: SX10, C: SX11, D: review / cleanup, E / F: the lecturer's and the student's findings, P1 / P2: the persona reviews) | the owner tags `v1.53.0`; later tasks: *Later - found in the review (session D)*, and the reviews' items left (M3 lab-wide templates; the C2 tiles / status bar / Sweeps reload; cli compare gain/offset; CSV `_deg` units; the HTML report's y-axis label) |
| **REL 1.53.0** | ON MAIN, prepared 2026-12-14 (SX12): version, CHANGELOG `## 1.53.0` with highlights, README / docs, validation page, pictures; the whole e2e suite (Log) and ci with `[ci]` | the owner tags `v1.53.0` |
| **EV - Sweeps put in order + an envelope run from the app, round after round (owner, 2026-12-12)** | DONE 2026-12-13 - EV0a-EV0g, EV1-EV8 (sessions 1-5), EV9 (session 6: 1.52.0 prepared) | the owner tags `v1.52.0` |
| **REL 1.52.0** | ON MAIN, prepared 2026-12-13 (EV9): the version in the five files + install.md, CHANGELOG `## 1.52.0` with highlights, README / docs reviewed, validation page, Sweeps pictures; the whole e2e suite on 8fc8f8c (the code of 1.52.0 - only docs, pictures and the version changed since) and ci with `[ci]` | the owner tags `v1.52.0` and deletes the old branches |
| **AG - Signal Viewer for AI agents: skills, MCP, one JSON contract (owner, 2026-12-12)** | DONE 2026-12-13 - AG0-AG13 ( spec `docs/dev/SPEC_AGENTS.md`) | later items in the spec's *Later* |
| **REL 1.51.0** | ON MAIN, prepared again 2026-12-11 with this round folded in (CHANGELOG 1.51.0, its highlights; README / docs reviewed; the whole e2e suite and ci at the end of the round - Log) | tagged `v1.51.0` |
| **CLEAN - the repository put in order; every open spec built (owner, 2026-12-11: "complete everything; at the end no open tasks")** | DONE 2026-12-11 | - |
| OR (the outside review), REV (the review of 1.51.0), FI, LF2, IN6 | DONE (ROADMAP: every item ticked) | - |
| Every earlier round (1.28 … 1.50: N, MT, TR, AR, RP, EX, MS, BL, MV, IN, R50 …) | DONE / tagged | history: `git show 1b2888ef:docs/dev/TASKS.md` |

## The managing session's list (2026-12-24; one writer, both old sessions stopped)

Everything open from `HANDOFF_SWEEPS.md` and `HANDOFF_APP.md`, checked against git, in the order it is done. State: `[ ]` open, `[~]` in work, `[x]` done.

**Decisions of 2026-12-25 (owner: "do not wait for my answer; I trust you to decide - but consult the agents first").** Three advisers answered the same eight questions on the same pictures, each alone: U = a flight-test engineer (the user), E = an editor who only removes, X = an expert on what the data supports. The manager decided; the owner can reverse any line.
- A. The map when a run opens. Attitude outlines OFF by default (U, E; X: on, small) - the vehicle at the cursor carries the attitude; when on, only where attitude was recorded, never from the course (X). Curtain OFF in the free view and from above, ON in *From the side* where height is the question; its lines reach the ground or are not drawn (X saw them end in mid-air). Rings only on the selected / followed object; names on, one merged label per place (all three).
- B. The line over the map: the short one (all three) - and it must BE the report's first item (all three saw "ekf off 26 m" over the map and "waypoint 3 passed 150 m away" first in the report: a fault, not a choice); with no reference it still says the navigation was not checked.
- C. The report. Order by tier, not by one score (all three): missed aims - navigation - guidance and control - actuators and sensors; inside a tier by the peak against the signal's own usual outside the event, duration only breaks a tie; an actuator limit that overlaps a higher item is attached to it as "at the same time", never "because"; "end of range" only for a declared range, else "its largest recorded value" (X). The ballistic fall prediction and the per-mode means leave the automatic report and stay parts a person can add (all three). The scene opens on the whole run with the first departure marked, one press to zoom (all three).
- D. Sweeps is "done" when: the dirty-table walk and the Run walk are green on seeds never used in development (3,000 tables: zero SILENTLY wrong answers - a plain refusal passes); planted bugs (a totals row counted, a percent misread, a stale file reused) turn them red; an independently written script recomputes every shown count, best and limit from the raw file; a written scope says which tables are read and which are refused in plain words; THEN two fresh signers find no wrong answer shown as right (X, with U and E). Not "two signatures" alone.
- E. Vehicles: accent parts near, the whole body tinted below about 40 px on screen; a ring means "selected" only (all three).
- F. *More* in Sweeps: right; Monte Carlo back in front when the study runs a program, Table tools when the import found a suspicious row (U, X); both Template items go to Save, *The study's name*, *Scenario values that count*, *Paste a header line* behind *All tools…* (U, E).
- G. Navigation "doubt" was too talkative (all three: 11 of 12 marked tells nobody which run to open). The rule (X): doubt = the median over a sliding 5 s window of the delay-corrected error exceeds 3 x the median error of the vehicle's GNSS against the same reference, while the GNSS is valid; during a GNSS loss a FACT, no doubt ("GNSS lost 40 s, the error grew to 8 m"); where the filter logs its own uncertainty the error is tested against that; no baseline: the number only; a steady offset is a note; "5 x its quietest part" is dropped (biased by the recording's length); among sibling runs the mark goes to those unlike the others. Measured before it goes in: at most 1 healthy flight in 20 flagged; the smallest injected offset found is stated.
- H. Fewer controls. Rule: visible when it works on the data now loaded and changes the reading, or is needed in the first minute; anything ACTIVE that alters what is shown stays visible. Behind a fold / Ctrl+K first: Third, 1/ΔT and Δ/ΔT, Find similar, Runs matrix and Cases until a second run is open, State lane, Relation (opens from a pair), Own time (visible while active), the "≈" gets a name. Stay: the Sweeps switch, Conditions, RMS and P-P, Step response when the data has a step (U against E and X: it appears when the data calls for it).

**A. Sweeps, on main (65e0b6e0)**
- [~] A1 Signatures. Four Yaels (ready tables, Hebrew) and one Noam (a study run in rounds) REFUSED in turn; each round's findings were fixed by class (one function decides the best and what meets the limits; the report says what the screen says; several goals - each goal's number beside one ★; a missing result is "not known"; a column of any name; a round written and not sent stays written; NO button deletes a result - `test_results_kept.py`). A fifth Yael and a second Noam are signing 65e0b6e0 now. "Sweeps is done" only when both sign.
- [x] A2 The screens behind *More*: walked twice (20 + 17 findings), fixed; *More* made calmer by what five testers needed - the rest behind *All tools…* and Ctrl+K, nothing deleted.
- [x] A3 The guides against the screens (6086c24d). Left: the words of the later rounds (written / not sent, not known, All tools…) to be read against the guides once more.
- [~] A4 The whole suites: the whole e2e ran once on 3b7b0b5 (172 of 180 files; the 8 others explained: load, an intended change, one real fault fixed). Since then after every merge: tsc, the whole Vitest (1,325), the wide backend filter (1,698 passed; `test_demo`'s minute fails under load on old and new code alike: 67 s / 72 s). The whole e2e runs ONCE more on the branch after main is merged into it (B8).
- [ ] A5 "Sweeps is done" written here.
- [ ] A6 Small, known: a program that names its files by neither the run's id nor its number can still overwrite its own file on a re-run; "work folder per run" is removed after the run, as set; Undo is lost after going to another study and back (old, in 1.62 too); `oxlint_baseline.json` gained one `react(only-export-components)` warning in 65e0b6e0 - to be removed, not kept; `drone_tuning_auto_report*.html` has no maker script and keeps old words; *What if* of two conditions; dead CSS of the old screens.

**B. The whole app, branch `claude/wow-recordings` (3c90142a)**
- [x] B1 main merged into the branch (again at 34b58e22; once more before B8).
- [x] B2 INS-L by general rules; the six vehicles remade in Blender, accent colour; the reference said and changeable (truth / a more precise receiver / the GNSS / nothing); several navigation solutions; every truth word; a placed model judged like a site file's; models lit the same at any hour.
- [x] B3 No 2D map: the 3D map seen from above, old files open in it; nothing the flat map could do was lost except a line's scale / offset on a position (said in the docs) and zoom / clicks on a computer with no WebGL at all (a still 3D picture there).
- [x] B3b The owner's rule "every demonstration is something a user can make himself": the attitude outlines, the curtain, events, moving parts, the vehicle's kind, the line over the map (one short line by default; Settings: one line / in full / none) are a person's choices on any map; a person's own 3D file as a place AND as the moving vehicle; a template keeps the pair and the camera; checks / places / the model saved as files beside the recording. Left: editors for `checks.json` / `site.json` / `model.json`; the examples' guided line cannot be made by a user (`demoGuide.ts`).
- [x] B4 Compare against the signals' own noise (0 of 520 noise pairs "different"; planted differences from about 5 x the noise); one answer to "who parted first"; no fixed metres decide a navigation gap. To judge: "doubt" on 11 of 12 bridge Monte-Carlo runs may be too talkative.
- [~] B7 People who see only the screen, round 1 (2026-12-25): a GNC engineer in the owner's order - next step 4, trust 3, beauty 4, "wow" four times; a pump test engineer with his own Excel-style CSV - 4 / 3 / 4, "wow" twice; a manager with only the automatic report - 3 / 2 / 3, would not forward it. Three builders fix by class: `rep` (the report: three sentences first, one fact one place one number, reference folded, the scene shows the aims), `nc` (clock time everywhere, a frozen-sensor finder, notes, units, the first-run tour never over what was asked for), `mapx` (a 3D file found in two presses and drawn at its true size, rings and names calm, Side view, marks on every stage tab). Then NEW people, until trust is 4 for all.
- [~] B7b Owner, 2026-12-25: "the wow must come from generic recordings too, full and with parts missing, different kinds of files; the physics model, navigation, control, guidance shown short, to the point, touching the right points - in the report too". A checker makes a matrix of about 14 recordings (four vehicles, a bench, parts missing, CSV / MAT / Parquet / HDF5 / ULG / TLOG / BIN / MCAP / CAN) and reports per stage what the screen answers, what to cut, what is missing; nothing a person sees changes before the owner saw the findings. Data: scratchpad `matrix/data` (to be kept under `backend/tests` or a tool when it becomes a test).
- [ ] B5 Fewer controls: from what the three people never used (Sweeps / Messages / Compare / Create / Live for a newcomer; Relation, Third, Own time, "≈", 1/ΔT, Δ/ΔT ...) - a proposal with pictures to the owner; nothing removed without him.
- [ ] B6 Left inside WA: a plot in the report follows the zoom of the data view; the fault-free `gnc_split/nominal_*` that got errors.
- [ ] B7c The four signers on the branch (numbers recomputed from the files; files of 1.62; losing work; an AI agent by the skill / MCP alone); one agent reads the whole diff of the branch only for things doubled, dead or written anew.
- [ ] B8 The whole backend, Vitest and e2e on the branch (machine quiet, one run); main merged once more; the branch to main in one go.
- [ ] B9 Tell the owner it is ready for a release (the release itself only when he asks).

**C. The owner answered**: the area stays "מעטפות ריצה"; the doubled screens go by what the testers needed (done, A2); the reference has no fixed header (B2); the vehicles are professional 3D models for every kind, the colour on accent parts (B2); the line over the map can be taken off (B3b). Still his: five minutes on Windows (a long night; a real graphics card for the models and the map; the installed package); whether app-opened runs start with the attitude outlines on.

**The manager's watch list**: a claim "built, with tests" is believed only with a picture and a new signer; a test that fails "by the hour" or "under load" is looked at once before it is called flaky (the dark models and a 55 s report preview were real); builders run ONLY their own test files, the manager runs the wide suites once after a merge (load reached 28 on 4 cores); every worktree has its OWN `node_modules` (a linked one was emptied twice by `npm ci`); never hand-edit a generated file (`report_words.py` lost three words that way); a builder that replaces an existing mechanism says so (Compare's earlier noise ratio, CC20, was replaced, found only by a deleted test); signers bring their own dirty file - the clean kit tables hid three faults.

**Where the handoffs and git disagreed**: INS-L was handed over as "nothing made for one recording" while its reader knows one file by its exact header (B2); only 44 of 180 e2e files ran on main's last tree (A4); main's `WOW_APP.md` was older than the branch's (the merge B1 settles it).

**SX in parallel (owner, 2026-12-13: "yes - do not wait for my approval; move fast, finish, run the checks at the end").**
Three sessions at once, each pushing straight to main (`git pull --rebase` before every commit; conflicts only in
CHANGELOG / TASKS / ROADMAP / i18n - keep both sides): **A** (the session of SX8's first half) SX8's rest, then SX9,
then SX12; **B** SX10 (agents; the SX2-SX7 parts first, the examples' part - `study example`, the cases - once SX8's
cases are on main); **C** SX11 (welcome page). The spec's *ask* points are not waited for: build, show the owner the
screenshot in the final summary. Each session runs only its own e2e files; when done it writes its row below, pushes,
and sends the parent session (A) one message. A runs SX12 (the whole e2e suite, fixes forward, the release) after B
and C said done.

| Session | Parts | State |
|---|---|---|
| A | SX8 rest, SX9, then SX12 | SX8, SX9 done; SX12 after C |
| B | SX10 | DONE 2026-12-13 - study-<name> commands (MCP tools), study-set / study-show, sweep's flags, skill + docs (Log) |
| C | SX11 | done - the welcome page (examples in front, recent beside); e2e of the welcome files run; see the Log |
| D | review of the rest of the app and docs, cleanup, later tasks | DONE 2026-12-13 - 10 later tasks in *Later - found in the review (session D)* |
| P1 / P2 | personas: a student, a lecturer - findings only (`docs/dev/review_student.md`, `review_lecturer.md`); A turns them into tasks | DONE 2026-12-13 - both reviews on main |
| E | the lecturer's findings: B1 requirements table a row per run, B2 a session opens beside its files, B3 a placeholder used twice, B4 settling time from the step, M1 grade sheet, M2 a reference run, M4 `check` on a folder (+ M3 if cheap) | DONE 2026-12-13 - B3 placeholders, B4 settle / overshoot from the step, B2 session finds its files beside it, B1 requirements table a row per run + `| failures`, M4 `check FOLDER`, M1 grade sheet (`check --grades --pattern`, value / count columns), M2 a reference file as Compare's baseline, 3.3 / 3.4 / 3.5 (Log). Left: M3 (prefs.py / templates folder - not E's files), 3.1 / 3.2 / 3.6 - 3.14 (other areas) |
| F | the student's findings outside Sweeps: B1 Simulink outports, M1 step-response numbers, M2 compare with names that differ, M3 units on derived signals, M4 names in a formula, M5 report plots, C4-C8 | DONE 2026-12-14 - B1 (Simulink struct-array outports, also v7.3; N7), M1 (Inspector *Step response*, svcore/stepinfo.py over requirements.py), M2 (Compare *Pair signals* - tolerances as / gain / offset; time vectors out), M3 (units on made signals + Create's Unit field), M4 (formula *Insert a signal*), M5 (report: value-axis unit label, figures numbered, a caption from the plot menu), C4-C8; Log; e2e test_student_review, test_step_info + the touched files. Left: cli compare reads `as` but not gain / offset (app/checks.py); the CSV loader's `_deg` unit guess; the HTML report's axis label |
| A | the student's Sweeps findings B2, C1, C2 (part), C3 - then SX12 | review findings DONE 2026-12-13 (B2: the results folder made, a round with nothing back sent again, Reset after an error; C1: *Run all of it* for an envelope of at most 200 runs; C2: header guess, two texts; C3 was SX1); left for later: the C2 tiles / status bar / Sweeps reload items |

**Who owns which files (owner, 2026-12-13: "you manage the parallel sessions so none overwrites another").** A session
edits only its own files; a change needed in another's file is sent to that session (send_message) or to A.
- **A:** `frontend/src/components/sweeps/**`, `frontend/src/sweeps/**`, `backend/svcore/{study_cases,loop,launcher,branches,run_pool,genetic}.py`,
  `backend/svcore/sweep/**`, `backend/app/routes/sweep*.py`, `examples/run_envelope/**`, `tests/e2e/test_sweep*.py`, `test_study_*.py`,
  `backend/tests/test_study_cases.py`, the Sweeps strings (`sweeps/i18n.ts`, `i18n/he/sweeps.ts`, the `cs* lp* su* dm* rc*` keys of
  `i18n/study.ts` / `i18n/he/study.ts`); at SX12 the version files and the CHANGELOG release section.
- **B:** `backend/signalviewer/**` (the CLI, MCP, the users' skills - A's `study example` command is already pushed; B owns it
  from now), `docs/agents.md`, `docs/command-line.md`, `tests/test_agent_skills.py`, `backend/tests/test_cli*.py`.
- **C:** `frontend/src/components/Welcome.tsx` (+ its CSS), `i18n/welcome.ts`, `i18n/he/welcome.ts`, `tools/make_readme_media.py`,
  the welcome's e2e files.
- **D:** everything else - the other areas' components and strings, `docs/*.md` except B's, README, `tools/` except
  make_readme_media.py, removing unused files (never a file another session owns).
- **P1 / P2:** only their review file.
- **E:** `backend/app/reportparts.py` and the report's requirement parts, `backend/app/routes/session.py`, `routes/files.py`
  (locate), `frontend/src/files.ts` (session restore), `backend/svcore/summary.py`, `svcore/requirements.py`,
  `frontend/src/i18n/index.ts` (translate - B3), the CLI's `check` / `summarize` (`backend/signalviewer/` - B is done).
- **F:** the loaders (`svcore/loaders*` / .mat), the formula editor and derived signals (`svcore/formula.py` units, its
  frontend), Compare's pairing, toasts, the Open dialog, `run.py`, the Recordings / Signals / Plots components and strings.
  E and F do not edit each other's files; anything in between is sent to A.
- **Shared, append only:** `CHANGELOG.md` (one line of yours under *Next*), this file (your row and your Log lines),
  `ROADMAP.md` (your tick). Never reformat or reorder them; `git pull --rebase` before every commit and push; on a
  conflict keep both sides; never force-push, never `git checkout --` / `reset` another's change. `api.ts`, `store/`,
  `i18n/index.ts`, `index.css`: add only, never edit another's lines.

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

## Open specs

### 1.65 The next version (owner, 2026-12-27) - PLANNING, not approved; he will send more impressions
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

**TST-1 A version people can have the same day; a small change must not cost hours** (his words: "frustrating that every small change drags so many tests"; "many checks in one place"; "are some tests not needed any more"; "can the build be
shorter too"). Measured on 1.64: 1,526 backend tests cover 95 % of the lines in 3.6 CPU-minutes, all 3,468 take 89; the slowest 100 are 62 %. e2e: 20 files of 219 are 46 % of 125 minutes; one start for 12 files saved only
16 % (the time is inside the tests: opening files, waiting). The build ran 90 minutes, nearly all of it the backend tests, one after another, before packing. Proposed: tests beside the packing, in parts on several machines
(`os-check.yml` does it: Windows in 16-37 minutes); a preview build to share after the core tests; layers (touched / core / all at night / systems); e2e stations that open the data once; a mutation check before any test is deleted.

**Left from 1.64:** a signal chosen by hand for a flight number's row; a recorded climb rate's sign; labels that keep off each other in the report's 3D page; pictures 14 25 26 30 32 57 not taken again.

### PAIR-1 Two objects side by side on the map (owner, 2026-12-27) - DONE in 1.64.0
- **One object by default.** The compared one is *None* until a person chooses it (a click on a second object, the list): no numbers of a pair before that. A pair already saved in a session or a
  template stays; a view the app itself opens on a comparison (`found.ts`: a truth and its solution, a run and its target) keeps the pair it sets.
- **Chosen: the Relation panel opens as a table** - no box more: reference | difference | compared (alt, speed, climb, heading, roll), over it range, closure, closest in; the reference's data box is hidden
  meanwhile. The panel's width of today (270 px). Bearing, relative bearing, aspect, horizontal: in the list view, a press away. A press on a row's name plots it for both.
- **Small map:** one line, `lead · 1.97 km · wing`; its arrow opens the table.

### FD-2 A recorded value and the one worked out (owner, 2026-12-27) - DONE in 1.64.0, but for: a signal chosen by hand for a row; a recorded climb rate (its sign: up or down)
Today a recorded signal beside the position wins and the other is not shown. Wanted: the recorded one stays the value; the worked out one is compared with it quietly, and where the two part by more than
the noise the row says so (a press plots both). Not called a fault: wind alone parts them. Real case: `gnc_end_to_end` records alpha 4-6.5 deg while its own velocity and attitude say 0. In a pair, a difference with a
worked out side has a ≈. A signal named otherwise, or not beside the position, can be chosen by hand for a row (kept with the object).

### ARCH-1 An app this large that stays easy to change (owner, 2026-12-26) - FIRST ROUND DONE for 1.64
Measured, not felt: the backend has no circle of imports at load and `svcore` never needs `app`; what weighs is a few very large functions and files, imports hidden in functions
(1,668), and not knowing which of 6,900 tests a change touches. Done: `tools/arch.py` (check in quick_check, `where`, `tests`, `cuts`), 54 -> 21 files of the UI in circles, `Globe3D.tsx` in parts
(`components/globe/`), `docs/dev/ARCHITECTURE.md`, the Python 3.9 check. Next, each when a task passes there: `launcher.py`, `chain.py`, `loop.py` by their parts; the hidden imports that are habit.

### PT-1 What happened at each point, on the map (owner, 2026-12-26) - DONE for 1.64 (app and report)
The owner asked: mark a waypoint the track passed through? the last target specially? an explosion where it crashed?
- **Waypoints:** today a numbered ◆ each. Add its result, by shape and not by colour alone: reached = ◆ filled with ✓, skipped or passed too far = hollow, with the
  distance; the one flown to now stands out. While playing it changes at the moment it is passed. The numbers are there: `svcore/chain_path.py` (`path_check`) - the same
  rule and radius, so that the map, Checks and the report say one thing. No waypoint radius known: the distance alone, no verdict.
- **The last one:** a finish flag for the last waypoint; a target keeps its ✚, with the miss distance and the moment nearest to it (as the pair's *closest moment*).
- **The end of the recording:** landed / ended in the air (a log cut short) / hit the ground. An impact mark (a burst drawn in the app's line style, no fire film) ONLY with
  evidence: a crash message in the log, or the ground reached at a speed no landing has. Ended in the air (`ballistic.ends_in_air`) is NOT a crash: "the recording ends
  here, 41 m up". A press on it: the moment, the speed, what says so, *Go there*.
- Done when: on gnc_end_to_end, copter_flight and a log with a crash message, in the app and the report's map, light / dark / he; a normal landing and a cut log never get a burst (tests).

### FD-1 The flight's numbers on the map, worked out where not recorded (owner, 2026-12-26, "as Tacview shows them") - DONE for 1.64, closed until pressed; open: rows a person chooses, each as a signal (*Create*), a typed wind, the label by the vehicle
Tacview shows Mach, angle of attack, sideslip, load factor from the position and attitude alone. Here the data box has lat / lon, alt, AGL, heading, pitch, roll, speed, climb.
- **Rule: a recorded signal wins.** Only without one is the value worked out, and it is written as such ("≈", its tooltip says from what): never read as a measurement.
- **From position alone:** flight-path angle, course, turn rate and radius, load factor (the path's curvature + gravity), specific energy and its rate.
  **With attitude:** angle of attack and sideslip = the velocity turned to the body axes. **With an atmosphere** (ISA by altitude): Mach, dynamic pressure, calibrated airspeed.
- **What it assumes:** no wind, so alpha / beta / Mach are against the ground, not the air. A wind signal (or a typed wind) is used when there is one. Two derivatives of a
  GPS track are noise: smooth by the recording's own rate and say the window; under the noise, or below ~3 m/s: "-", not a number. No alpha for a multirotor, a car, a ship.
- **Where:** one server function (`svcore`), used by the map, the report's map and *Create* (each value can become a signal and be plotted) - not a second calculation in the page.
- **On screen:** a compact label by the vehicle and the box in two or three groups, by the kind of vehicle; the person chooses the rows. Nothing more on by default than is there now.
- Done when: against `gnc_end_to_end` (alpha, beta, nz of its 6-DOF are the truth) within a written tolerance, with and without wind; a noisy GPS track gives "-" and not wild numbers.

### KB-2 Keyboard shortcuts a person can change (owner, 2026-12-26) - DONE in 1.63.0
`frontend/src/keymap.ts` (the one table; `asBuilt` turns a pressed key into the one its command is built with, `shownKeys` / `saidKeys` say it), `KeysSettings.tsx`, `keymap.test.ts`, e2e `test_keymap.py`. The MATLAB set has only the keys found on MathWorks' page (Space, Ctrl+I, Ctrl+Alt+T, Ctrl+Alt+Y). Left: a file of the keys to give a whole lab; the map's own keys and Space (its own row) are fixed.

### IV - investigation across files (owner, 2026-12-17) - SPEC, BEING BUILT

The owner's round of 2026-12-17: What changed per file, linked work on chosen files, operations on derived signals,
"where did the runs part", and investigation cases kept in the session and the report. Seven tasks, IV1 - IV7, in
order (ROADMAP). **Run in manager mode** (the owner's choice, 2026-12-17): a manager session hands every task to
Opus workers in their own worktrees (branches `iv-<n>`), reviews and merges to main; the working mode below overrides
CLAUDE.md / `sv-flow` for this round (only the checks that cover a change per task; the comprehensive checks once at
the end of IV7). The line references in Background are from commit 8649b7b and may have moved.

**Decisions taken** (by the manager and the workers on the owner's behalf; he may reverse any):
- IV setup (manager): the workers' worktrees are made by hand (`git worktree add`, `/home/claude/wt/iv-<n>`) - the Agent tool's own isolation was refused in this session; only the manager writes CHANGELOG / ROADMAP / TASKS (the workers give the text) - no conflicts between parallel workers.
- IV1: the transform of a derived id is applied in the backend after the recipe (`Store.signal`), through the same `_transformed` and cache as originals - one mechanism, and the recipe still recalculates.
- IV1: a derived signal's steps are saved in the session's existing `transforms` map under `derived/<name>` - no new saved field; old sessions open unchanged.
- IV1: a rename and *Edit how it is made* keep the steps; only a delete drops them; a copy made by `copyDerived` gets the original's steps.
- IV1: `pinnedOf` moved from `peers.ts` to `recordings.ts` (an import cycle); the backend's refusal reads "Not an open signal".
- IV1 (left as it was, to stay in scope): hiding a recording does not hide lines made from it (`isHiddenRec`, `shownPlot`, `nameColorMap` use `recordingOf`); a copy's line style differs from its original's (the style key is the name) - looked at again in IV3.
- IV5 backend, REVERSED by the manager (probe: two noise-free runs, a 0.3 % parameter change - everything came out *same*; at 5 % an integrated signal "parted" 6 s late): no share of the range in the threshold by default (the spec: never a fixed percent); a noise-free signal's threshold is the resolution of its written values; `floor` stays as the user's own knob, default 0.
- IV5 backend, SENT BACK again (probe: the same system recorded twice with low-passed noise, an ADC's steps, drift - parted falsely at 0.0 s / 1.6 s / 1.8 s; a real step at 30 s reported at 0.0): DONE and merged (59000ea) - two regimes per signal (`regime`): `noiseFree` (both runs' white noise at the level of the written precision and few reversals) compares sample by sample, exactly; `measured` reads the noise from A − B about its running median (window = max(overlap / 200, 10 x the correlation time)), a level rule and a spike rule (`by`), `tUncertainty`; ties also within the uncertainty; a chain edge has `lag: null` (order only) where no single lag is supported. The manager's probes after it: 8 other seeds clean; two variable-step grids of one smooth signal = *same*.
- IV5 backend, a bug found by the screen worker's needle e2e and reproduced by the manager (a signal resting on a round value - a saturation at 10 or 100 - got a resolution step of 10 and a threshold of 20; a real 1.0 spike came out *same*): FIXED and merged (65b632e) - the step is read on DISTINCT values, per decade the 25th percentile of their last-digit steps, a decade with too few inherits by the format; the resolution part of the threshold is 1.5 steps (was 2). The same family elsewhere, found by the review asked for: a measured signal flat for 90 % of the run read as noise-free and parted falsely - the noise, reversals, correlation time and usual scatters are now read where the signal lives.
- IV5 backend: a difference of ONE written step is rounding, never a parting (a saturated pair parts at the first difference of two steps held `persist` samples).
- IV5 backend: two drifting sensors DO part, with a large stated uncertainty (a random walk cannot be told from a slow real ramp in one pair).
- IV5 backend, a third rule asked (probe: an oscillation of 5 sigma appearing in one run at t = 10 came out *same*): `by: "spread"` DONE and merged - the scatter of A − B about a longer reference (10 windows) rising 5 standard errors above its usual (the 5th percentile of the windows) for 3 windows, what both runs gain alike removed, wander (drift) told from vibration; the smallest oscillation reliably found is about 3 x a run's noise. Left: coloured noise growing in both runs alike is not recognised as shared (only white / fast noise is).
- IV1, SENT BACK (probe: a step `x + {neg}` on the signal `neg` is made from - RecursionError): IV1b DONE and merged - one cycle check over recipes and steps, a 400 with the reason; the refusal's text stays English as every refused recipe's.
- IV2: *Back to the plots* (the answer beside the real plots, for now only) and not a strip of small plots - no second plot renderer; easy to add later.
- IV2: "cursors on a plot that is not on the time axis" = the tab has no time plot; the greyed button is `aria-disabled` (focusable, its reason as a title and in the panel, a click says why).
- IV2: the start card and its strings removed; *Compare with* may name anything that shares no file with what is looked at (a file against its sibling, never a recording against its own file); `wcKeep` is UI state, cleared when What changed closes.
- IV8: the shared logic of both analyses moved to `svcore/investigate_runs.py` (the routes are thin wrappers, their tests unchanged); `Source` gained an optional `span`.
- IV8: exit 0 = something parted / changed, 3 = nothing did (as `when`'s "never"), 1 = bad input - "nothing before --from to learn the usual level from" is 1, not 3.
- IV8: `signalviewer-compare` extended (a *Which command* table) and no new skill - a near-duplicate trigger makes agents pick wrong.
- IV8: `--json` is a results document (schema 2) with a new optional `investigation`; the pictures (heat, sparks) are left out of it.
- IV8: `--from` / `--to` only (dest `t0` / `t1`, as `stats` / `plot`); no `--k` / `--persist` / `--state-at` on the command line - few flags.
- IV8 follow-ups (the manager tried the commands by hand): the route answers `inputs: [{name, a, b}]` - every common name's constants that differ, whatever `signals` asks (the user's first question is "what was changed between the runs"); the no-common-name refusal says what each side has and how the names differ (prefix / suffix / case); `parted --plot` built on the `plot` command's drawing, so `parted` is no longer a read-only MCP tool (it may write a file), `changed` still is.
- IV1 follow-up: deleting a made signal follows the steps that name it as it follows recipes (asked, deleted with it, one Undo); a file's signal whose step names it keeps the signal and loses the step.
- Environment: the shared `frontend/node_modules` of the manager's checkout was found emptied (a worker's npm command through the link); restored with `npm ci`; workers are told never to run npm through a linked folder.
- IV3: a made signal's shown label ends with " · <recording's tag>" when two or more recordings are open (the original and its copies alike); the stored name of a copy stays "name (file)" so old sessions and formulas match.
- IV3: a copy counts as the same signal as its original (one colour / style key, paired across recordings); *Make also for* on one vector component makes its whole group; a joined recording is ONE target for linked copies (before, copies could be made for the joined run and for its files).
- IV3: hiding a recording hides the lines made from it (`homeRecording` in `shownPlot` / `isHiddenRec` / `nameColorMap`) - IV1's leftover closed.
- IV4: `ws.linkSet?: string[]` holds recording ids, absent = every file, ticking all removes it; a file opened later is outside an explicit set until ticked (nothing done unasked) - and is TOLD so with one action *Link it and add its N signals* (the manager's addition: silence there read as a bug).
- IV4: the list of linked files opens from the line under the two toggles (the toggles stay one click) and from Ctrl+K; *Always* add a new file's signals = Settings ▸ Work, off by default.
- IV4: the Join question puts "runs" first when the files share half or more of their signal names and start together (time alone cannot tell: only files overlapping 80 % are offered at all); the user always picks. The "runs" answer is saved (`ws.notJoined?: string[]`, by run ids, through commit) - the manager's addition: asked again after reopening was a nuisance.
- IV4: several offered sets + *One recording* joins each set in one Undo (as before), a file is taken out afterwards - not N dialogs.
- IV5 screen: the head's one button opens the span's What changed when the cursors mark a new span, else *Where two runs parted* when two runs are open; the mode switch sits at the top of the answer; greyed only when neither can run or what it would open is shown.
- IV5 screen: defaults - A / B the first pair sharing no file (the linked files first when a link set is explicit), from the start, the whole run, EVERY signal both runs have (the question is which parted first - not only what is plotted), sensitivity off.
- IV5 screen: the heat map is grey under the threshold and the app's sequential map (viridis) from 1 up; a row's click makes a new tab (A and B, and A − B by the quick operation or a `shift()` formula), one Undo; all of the mode's state is UI-only (IV6 saves cases).
- IV5 screen: the example pair is in Help ▸ Examples (*Find what went wrong*), not a welcome card (that set is fixed at six); a What's new line is filed under a placeholder "1.59.0" - the version itself is NOT changed; rename at the release.
- IV7a: IV7 split by the manager - the LIVE form of a case is a ready-made report part, independent of saved cases: built first, in parallel with the screen.
- IV7a: the parts write only Markdown and an embedded PNG, so the frozen form is exactly the live text (`freeze`); parts with no names take the first two recordings and names may be tags - one report text runs on any new pair from the CLI.
- IV7a: the report's heat map uses a print palette (white, grey to the threshold, amber to dark red) with the parting and its uncertainty as a whisker; times to 6 significant digits (the reader puts a cursor there); the table shows the threshold and what set it.
- IV7a: `[[changed]]` requires `from` and `to` (no sensible default moment).
- IV9 backend: the module is `svcore/divergence_story.py` (`story.py` is the 3D story mode); every per-signal event is looked for only on signals the divergence says PARTED, with that signal's own threshold - the story is exactly as strict as the partings.
- IV9 backend: few-level numbers (at most 32 distinct values) are states - a scheduled gain's early switch is one line with both values and when the reference makes the same switch; a state's parting is said once.
- IV9 backend: `singular` = the pitch of a detected triple within 3 degrees of ±90 (`vectors.LOCK_DEG`) in one run only; the angle between the two runs' attitudes is ranked as a pseudo-signal when both have a quaternion; `runaway` needs 6 steady doublings (4 fired on a t^4 difference); the cascade counts against the signals not yet parted (a chain spreading one by one is never a cascade).
- IV9 backend, the manager's reading of the account on `nav_fault` (23 lines): true but too long to be "the story" - sent back for a BRIEF account by default (events that matter, the quaternion's four components as one line, "where to look" first, each event linked to what it follows, the estimate against the truth); the full list stays on demand.
- IV5 backend, found by IV9's tests (a strict xfail): a signal whose noise depends on its level (a quaternion component of a noisy attitude, coloured noise) parts falsely - the noise read where it is smallest. FIXED and merged (931ad3d): a measured pair is judged against its LOCAL noise (the median over 5 neighbouring windows of the robust scatter of A − B, never below the usual noise); the spread rule's limit follows what noise growing alike explains; states are compared by their texts (`by_text`), not their codes; items gain `thresholdAt` (the threshold the difference crossed at `t`; `threshold` stays the largest, for the scale). Cost of it: a slow ramp is found a little later (36.4 s for a ramp from 20 s, its stated uncertainty reaches back to 20) and a step's uncertainty is up to 1.6 s on some seeds.
- IV9, the owner twice (2026-12-18): "do not focus on the example I brought; the rule must contain nothing specific from it - a rule that also finds such cases". So: the estimate-against-truth idea becomes the general `relation` (two signals that track each other in the reference and stop in the other run, found from the data, not from names); a generic `jump` kind finds what happens at a singular attitude without knowing Euler angles, and `singular` is only an explanation attached when a known structure accounts for it; the guard: `nav_fault` with every signal renamed s1 … sN must tell the same sequence of facts; the brief account is judged on pairs from other fields with the expectation written first.
- IV9, the general account (merged): `relation` (pairs of one unit whose difference's scatter in the reference is at most 0.1 of each one's own - they share 99 % of their variance; at most 40 signals a unit and 200 pairs; the break = the pair's difference parts by the divergence's own rule, leaves everything it did in the reference and stays out half the remaining time) and `jump` (one sample-to-sample change in one run above 2 x the reference's largest, 5 x this run's 99th percentile and the threshold) are found from the data alone; `singular` only explains; `pairDrift` (by names) was never merged.
- IV9: the brief account (default) = every state, relation, jump, singular, limit, runaway, cascade, ends, no-data line; ONE `outside` - the first that goes half the reference's range beyond it; the partings between two told events as one line; so at most 2E + 1 lines. The full story stays in `story` (each line `brief` or not) and behind `--full-story`.
- IV9: no cascade within one window of the first parting, nor where a signal both runs share moves 3 x its usual (both runs answering a common input) - found on the model-against-measurement pair, where the common step read as a cascade; the rule was fixed, not the expectation.
- IV9: a scheduled value names what it switches on (`scheduledBy`) only when exactly one parted signal brackets one level at every switch in both runs; a limit needs travel and an abrupt arrival (a quaternion that only settled read as "rests on its limit").
- IV9, the guards against fitting the example: `nav_fault` with every signal renamed s1 … s31 tells the same sequence of facts (the names add wording, the singular explanation, the attitude angle and the quaternion's fold - and yaw, two-valued in the data, is then told as a switch); four pairs from other fields (a loop's gain, model against measurement, a protection that trips and recovers, a late short disturbance) with the expectation written before the run; general properties tested on every pair and both references.
- IV6: a case is made by an answer to a NEW question (kind + settings; one commit, one Undo); while it is fresh (not edited, no other answer opened) it follows the settings in place - not one case per try; asking the same question again writes nothing (no Undo step, nothing unsaved); the snapshot changes only by *Keep this answer*.
- IV6: "differs from the snapshot" = the first signal now later than the new first beyond their uncertainty, a pair reversed beyond uncertainty, a time moved more than the larger uncertainty, signals left / joined the first five, or another total - never a vague "changed".
- IV6: a case whose files are not open runs nothing and says which; with exactly as many recordings open as it needs they are taken in order, else *Which recordings?* asks; a file is "open" only when its run id AND name match.
- IV6: templates are kept in the app's folder (`my_investigations.json`, beside My conditions), one per name and kind, run ids removed.
- IV6: a kind's "call" is its view (no second headless call that could drift from the screen); cases of an unknown kind and unknown settings fields are kept as they are.
- IV5 backend, found by the manager reading the homework pair's account (the same step command on two time grids "parted"): FIXED and merged (300ee2a) - A − B counts only beyond what each run's own samples allow between them (between two of its samples a run may be anywhere from one to the other, widened by its own bend); same-grid results are bit-identical; applies to the sample-by-sample comparison, the spike rule and the heat's raw term. A fixed clock offset between two grids stays the job of lining up (`auto`).
- IV9 in the report: ONE wording per language - the sentences of every kind live with the report parts' strings (`S[lang]["st"]`, `story_sentence` / `look_first` in `app/reportparts_investigate.py`) and the CLI prints its English from them (its output checked byte-identical before / after); the account is a table (it mirrors in RTL and lines up with the numbered ticks on the heat map); brief by default.
- IV9 in the report: in Hebrew, names and numbers are wrapped in Unicode isolates (HTML, Word); `app/report.py` `_bidi` drops them for pictures and the PDF (python-bidi crashed on them) - a change outside the part's own files, touching every report's pictures.
- IV9 in the report: a second example report `examples/nav_fault/nav_fault_report(.he).md` - a run that went wrong (the pump's cannot show states, a limit, the cascade). The Hebrew names of the kinds (e.g. "הפסקת מעקב" for a relation) are the worker's - for the owner to reword.
- IV7b: a case goes into the report with its own words - the name as the heading, the status, the conclusion BEFORE the part (the answer first), the notes only when ticked (working notes; off by default); frozen says when and from which files; live names the recordings by tag when the case reads the first recordings in order (the same report text runs on any new pair), else by file name; a third menu row gives the other way.
- IV7b: What changed's *Add to report* now adds the whole case through `freeze` (the old `changedText` of the rows on screen is gone - one way); a `[[changed]]` part cannot line up "as aligned" and is written from the start.
- IV6 follow-ups: a "tab" case reads the signals it named and says which are gone; *Check every case again* uses the kind's own headless `run` (an e2e checks it equals the view's answer) and writes nothing; the snapshot keeps the brief account's lines and "differs" compares the first event and the sequence of kinds.
- IV1b, a REGRESSION found by the whole backend suite (run early by the manager): a file signal's step naming a file signal (itself included: `sin(x) + {B}` applied to A and B) was refused as a cycle - it reads recorded data and can never lead back. Fixed (ab59625): the check follows only recipe sources and the MADE signals a step names; the one real cycle through a file's signal (its step names a made signal made from it) is refused.
- Checks, a lesson: the per-task lists missed root-level rule tests (`test_hebrew_glossary`, `test_design_tokens`, `test_example_reports_answer`, an old `test_backend` case). The whole backend suite on main (b0e1f35 + IV9 report): 3090 passed, 7 failed - 1 IV1b (fixed), 1 design token (the screen's CSS, sent), 5 example reports without their answer first (sent). Workers are now told to run those rule tests.
- IV9 on the screen: the blocks in the order *Where to look first* -> *What differs in the inputs* -> *What happened, in order* -> the heat map and the ranking (the headline answers "where" in ten seconds; the inputs say what was changed, so the account reads as what followed); the old one-sentence headline is only the fallback for an answer with no account.
- IV9 on the screen: the reference is a select beside A and B (default A); *Swap* keeps the same RUN as the reference; an uncertain time is written as the range it lies in ("between 2.92 and 4.4 s" - "3.66 ± 0.74" reads like a size) - the screen's form; the report and the CLI still say "about … ± …" (to be aligned at the end of the round).
- IV9 on the screen: the since-last message has two buttons, *Where they parted* (the earlier file is A and the reference) and *Compare*.
- IV7: the two runs' example reports give their answer first as the rule asks - worded to stay true on any pair, pointing at the live first line of *What to look at* (`[[summary]]`), which now also says what differs in the inputs.
- Environment: the modules were wiped a second time - the cause is `run.py`, which runs `npm ci` when a worktree's `package-lock.json` is newer than the modules' stamp (after every rebase), through the shared link. Each worktree now has its own hard-linked copy.
- Performance (owner, 2026-12-18: "such computations must be efficient and must not slow the application"). Six commits of the performance task merged; the manager's own timing before / after on a quiet machine (two files of 120 signals x 50 000 samples, 10 really differing; then a chain of 14 made signals each with a step naming the one before):
  - A REAL SLOW-DOWN from IV1, now fixed: `version()` of a made signal was worked out once per PATH to it (exponential in the depth when steps name made signals) - 20 calls took 2.18 s, now 0.002 s; reading the deepest 0.23 s -> 0.005 s; building the chain 0.90 s -> 0.07 s. It is worked out once per moment (a plot request, the list of made signals); a guard counts the calls.
  - *Where they parted*: the first ask 5.7 s -> 3.9 s; a resize (only `cols`) 4.9 s -> 0.27 s; the sensitivity 4.3 s -> 0.62 s; the same question again 4.3 s -> 0.11 s. Each pair is read once (`prepare`, kept in the memory cache by the signals' versions, at most half its budget a question) and judged with the settings (`judge`); a bystander whose samples are the same in both runs is read once.
  - A request the screen gave up (it asked again) stops at its next signal (`heavy(abandon=True)` looks every 0.25 s whether its asker is still there) - it used to compute to its end (the worker measured a 300-signal pair holding a core for 20 s).
  - A's time moved onto B's clock once per time vector, not once per signal (the worker measured 2.4 GB of copies for 300 signals of a million samples).
  - Guards (`backend/tests/test_iv_perf.py`): a question asked again reads no pair again, one changed signal reads one, the pairs read grow linearly with the signals - counts, not wall time.
  - The second half (merged, `iv-perf2`): the FRONTEND had slowed too - `homeRecording` / `homeFile` walked a made signal's sources once per path on every colour pass, label and list row: one full pass on a big workspace (20 plots x 30 lines, 100 made signals 5 deep, 6 recordings) 3.7 - 7.7 ms before the round, 24 - 27 ms after it, 3.7 - 7.5 ms now (worked out once per list of files; a guard counts the reads). Opening 6 files of 100 signals: no new backend call, no measurable added time. `/api/firstchange`: unchanged. The story at 300 x 100k: 2.5 s -> 1.4 s (`few_levels` no longer sorts every sample, asked once a signal). The screen asks less: a resize of a few pixels, the span while the cursors are dragged, the guided example's second step. A round-IV section in `tools/benchmark.py --synthetic` (10 rows with targets) and `docs/performance.md`.
  - A thread pool was tried and NOT kept: on this 2-core machine 300 x 100k took 10.9 s against 11.0 s, 300 x 1M 116 s against 122 s - and it would take the core the user's plot requests need.
  - The third pass (merged, `iv-perf3`), answers proven identical (240 full answers, about 4 570 signal entries, old against new: 0 differ, checked after every step): the profile showed 18 of 50 s in numpy's partition inside `np.median` - exact medians by a strided screen, each higher difference taken once, the window scatters and the level shared between the rules. What is kept of a prepared pair is compact (2 - 17 kB whatever the length; it was 4 MB at 100k samples and 33 MB at 1M, so only 132 of 300 pairs stayed): every pair of 300 x 1M now stays in the cache. The reference is kept apart: switching it tells the story again and judges nothing. Measured by the worker on the shared machine - 300 x 100k: first ask 25.4 -> 13.8 s, sensitivity 14.6 -> 4 s, reference 5.8 -> 1.4 s; 300 x 1M: first ask 137 -> 91 - 98 s, sensitivity 129 -> 42 - 50 s, reference 121 -> 14 s, resize 121 -> 20 - 24 s; peak memory at 300 x 100k 2.27 -> 0.93 GB. A resize at small sizes is 0.1 s slower (the pair is lined up again).
  - A long first question is said BEFORE it starts: when comparing every signal is estimated at 30 s or more (signals x the longer run's samples / a rate measured here: about 75 signals x 1M or 750 x 100k) the screen says how long and offers *Only the plots' signals (N)* or *Compare all N*.
  - STILL SLOW, and why: at 1M samples the story costs about 50 ms a signal and judging about 90 ms a pair (the compact form is lined up again) - the floor of every re-ask there (about 27 s at 300 x 1M); the first ask about 300 ms a pair. Real progress (N of M) and an answer arriving in parts need the route moved onto `/api/jobs` - described by the worker, not built. Not done because the last digit could change: float32 arithmetic, power-of-two FFT lengths, a sample instead of every value.
- IV5 backend, found by the manager's timing data (a correctness finding): two runs that carry the SAME noise (a simulation with a seeded noise model, one parameter changed - B = 1.01 x A exactly on a noisy-looking signal) come out *same*: the threshold never goes below k x the two runs' own white noise, which assumes their noises are independent; here the noise is common and A − B is clean. FIXED and merged (`iv-noise`): the noise that counts is that of A − B itself (`d_noise`) - with independent noises it IS sqrt(nA^2 + nB^2) (the differences' variances add), with a shared noise what cancels is simply not noise of A − B: one rule. A − B that passes the noise-free test is compared sample by sample (exact, uncertainty 0); a pure gain on a shared noise is taken out as a difference, not noise (`_gain_on_shared`, only when no independent noise can explain it). The manager's probes: shared noise with a 1 % gain parts at the first samples (8 seeds); a simulation with a seeded noise model whose time constant changes 5 -> 5.5 s from t = 100 parts at 100.01 s, uncertainty 0 (8 seeds); the independent-noise probes unchanged. Left: a changed time response acting ON the shared noise (two lags 0.5 / 0.505 s driven by one noise) parts at scattered times; shared noise on two different grids is still judged as independent.
- Docs: a NEW page `docs/two-runs.md` (+ `.he.md`) rather than a longer tutorial - the tutorial is a lesson on one recording's event, this is the reference for two runs; pictures in the dark theme (the media tool's rule since 1.22.0); no CLI / report output quoted (the time's form is being unified).
- Found while documenting: two runs with ALL the same signal names (the pump pair) get no Join question at all - the backend offers a join only to files that share few names (parts of one recording); so the question's "runs" answer is for the in-between cases, and two plain runs are led to *Where they parted* by the since-last message and the Investigate button. The CHANGELOG's wording corrected.
- Reports review (owner, 2026-12-18 07:22: "an orderly pass over the reports - anything superfluous or needing an update"). The survey: an inventory of every part / library entry / example / writer / flag / docs section, all 16 example reports built in every format and both languages (128 builds, looked at). 18 findings (`/tmp/reports_review/findings.md` in the session; the table is in the Log's commit messages): fixed - the Hebrew PDF's table cells and signed numbers, "a → b" in RTL, base64 pictures in the Markdown export, `[[sweep auto]]`'s success column, English-only option errors; updated - the `?` help (17 of 29 parts), `docs/reports.he.md`, the users' report skill, `sv-report-part`; removed - 7 strings proven unused. Sound, nothing to do: PARTS equal in the front and back end, every part in RUN / KNOWN / docs, no dead functions or CSS, no part fails on awkward inputs.
- Reports review, decided by the worker and kept: the automatic report with two files does NOT get `[[parted]]` (`--auto` takes any two files; on unrelated ones it would report "everything parted at 0 s"); the examples that use `[[differences]]` keep it (their question is what differs and how much, not which parted first).
- Reports review, the five "owner's call" items - decided by the manager the safe way (nothing removed, nothing merged; old report texts keep building): (A) `[[parted]]` joins the *Comparison* ready report when the two files look like runs of one set-up - ADD; (B) `[[answer]]` / `[[summary]]` / `[[bottomline]]` overlap - KEEP all three, the docs say which opens which kind of report; (C) six parts compare files (differences, parted, comparison, fidelity, chain fidelity, runs) - no merge, a "which to use" table in the docs and the library's hints, and the library gains the missing entries; (D) two parts called fidelity - keep, their docs rows point at each other; (E) data quality said three times in the automatic report - an optional `| no quality` on `[[overview]]`, the default unchanged. The owner may reverse any.
- Reports review, the follow-up (merged): A - the *Comparison* ready report adds `[[parted | top 10]]` right after `[[differences]]` when exactly two files look like runs (`recGroups.looksLikeRuns` decides on the page and tells the server - the rule is not copied); the heat map stays (5 / 10 / 1 rows on the three example pairs). E - `[[overview | no quality]]` added, the AUTOMATIC report keeps its sentence (it names the signals and reports repeated time stamps and rate changes, which `[[quality]]` does not - no repetition after all). 15 - NOT fixed: in a Hebrew PDF a long sentence mixing Hebrew with several names, numbers and ranges (the account's table) may show a range or a bracketed aside out of order; an embedding-based try overprinted glyphs and was taken out; HTML and Word are right - to be said in the limitations page.
- Noticed by the manager reading the Hebrew Comparison report: the part's opening sentence appears twice in the page's text (the heading line and the picture's caption?), and a single signal's switch is worded in the plural ("motor.torque התחלפו ראשונים") - passed to the sceptical pass.
- IV10 (merged): each signal that moves votes with its own best match and ABSTAINS when its match is flat, periodic (a sine never votes - a period is never reported), at the edge of the search, or does not explain its misfit; at least 2 signals must agree; the verdict is the existing judge's, not a correlation threshold - a shift is said only when, lined up by it, at least 2 of the signals that show it stop parting (this killed a false −7.2 s group on `nav_fault`). Said, offered (*Line up by*), never applied silently. Re-judging is capped at 16 signals (the screen says so).
- IV10: the survey of every place that compares two runs - said now in Where they parted, the account, `[[parted]]`, `[[differences]]`, the Compare panel's list (its existing *Align*, with Undo), CLI `parted` / `compare`; LEFT: What changed's *Compare with* (it compares first changes around an event, not two whole runs), the since-last message (parameters, not signals; its action opens Where they parted), the runs matrix.
- IV10, cost (the manager's timing, two files of 120 signals x 50k, nothing shifted): the first ask 3.06 s -> 3.36 s, re-asks unchanged; with a shift found, up to 16 exact re-judges more (kept in the cache, so *Line up by* reads nothing again). The manager's probes: a pure shift 0.37 s -> 0.36999 ± 0.0006, explains all; the same with independent noise -> 0.3706; a noisy pair with no shift -> nothing said; a shift + a real ramp in one signal -> "some", 1 still parts; the reversed pair -> −0.25.
- IV10, the manager's reading of the screen: the same sentence stands three times (Where to look first, What differs between the runs, the account's first line) and the uncertainty is printed as "± 0.00058 s" - sent back: one fact once, numbers rounded to what a reader uses. DONE and merged (69d33b2): when the shift explains everything it is said once, in the headline with *Line up by …*; *What differs between the runs* has a short row ("Time: B 0.37 s later than A"), the account one muted line, and the heat map and ranking below are headed "As recorded, before lining up by 0.37 s" and dimmed; the uncertainty is shown only when it matters at the precision printed; the field reads "B later than A by (s): 0.37" (`shiftBy` keeps its sign in the contract).
- The sceptical user's pass (`iv-sceptic`, 12 commits, MERGED 2026-12-18 after its rebase over IV10): 34 findings (the table: `/tmp/sceptic/findings.md` in the session). WRONG RESULTS found and fixed: a span over which every signal was already apart was headed "The runs are the same"; `parted --event 500` (outside the data) answered for the whole run; `--ignore-below 200` answered "nothing parted"; `changed --from 50 --to 60` past the end of a 40 s file said "Nothing changed". THE FLAKY e2e's real cause: an arrow key taken by the cluster list also reached the app's shortcut and stepped cursor 1 by a sample, which changed the span and re-asked - fixed in `shortcuts.ts`, the test unchanged. Also: one wording for an uncertain time ("between a and b s") on the screen, in the report and the CLI; a number with few levels "steps to" (a named state still "switches"); Hebrew number agreement; the card after opening two files offers "where did they part?" (two runs with the same names got no lead at all); one since-last message a pair; Ctrl+K finds "why differ" and the Hebrew words; a section's first line once in the page's text (it was the closed section's gist).
- Decided by the manager from that pass: (21) the account names the runs by the recordings' own letters - the tags the plots show - never by role; the reference is said once; (22) two recordings that share few signal names are analysed, but with a note first that asks whether they are runs of one system (the Join question's notion, not a new number); (25) `report --doc X.he.md` takes its language from the document when `--lang` is not given. Journeys 3 and 4 (joined recordings, made signals, the link set) were not walked - being walked now.
- The sceptical pass, second part (merged): the three decisions built (letters not roles; the few-shared-names note by the Join question's own test - fewer than half of the smaller side's names; `--doc`'s language from the document - a `.he.md` name, else mostly Hebrew letters); journeys 3 - 4 walked (the made-signal steps, Make also for, hidden recordings and sessions partly through their e2e files - the script could not reach the "Its files" rows): two parts of one simulation, joined, were offered "where did they part?" and refused - fixed; *Compare with* a part that has none of the signals now says so. NOT fixed, outside the round's files: (37) a joined recording's counts ("84 signals" for 42, "Runs matrix (3 files)" for 2, a file tagged B inside recording A); (38) What changed over 100 - 140 s on the joined 6-DOF example says six signals "changed at −40 s", exactly where the usual-level window ends (`firstchange`, older than the round).
- UNKNOWN UNKNOWNS (owner, 2026-12-18 12:03: "are there unknown unknowns here?"). A tester attacked the new analyses from two sides that depend on nobody's imagination of cases - the repository's REAL-format recordings (38 pairs through the CLI) and INVARIANTS (`backend/tests/test_divergence_invariants.py`: both runs moved in time by +1000 / +1.7e9 / −50 s, units scaled, A and B swapped, order, bystanders, a crop, every second sample, the cache, copies, CLI = route = report part; 398 cases hold, 14 strict xfails). The full findings with reproductions: `docs/dev/notes/IV_unknowns_findings.md`. It found TEN WRONG ANSWERS none of the round's tests or probes had met: W1 a joined recording is read only in the first file of each name while the range claims all of it; W2 a state with texts in one file and codes in the other parts at the first sample (any file against its own export); W3 on an epoch clock (1.7e9 s) the story names the wrong run as the one that switched (`t - 1e-9` equals t there); W4 signals that differ completely (byte streams, ids) come out *same* (the threshold larger than the whole range); W5 one signal recorded at two rates parts (25 Hz against 5 Hz); W6 "from each one's start" moves a run by the phase of its first sample; W7 "not a number in B" said where A has ended; W8 a vector line names components that did not part; W9 `export` interpolates angles through 180, renames units in .h5 and drops state texts; W10 a gap in one run is compared as a straight line across it. Misleading: an integrated noisy current heads every flight pair (M1), dates and GPS week listed as "inputs that differ" (M2), copies counted twice in the cascade (M3), an identical bystander weakens the shift's verdict (M4), swapping A / B changes who starts the cascade (M5), held values read as a jump and a limit (M6), "left everything A did" depends on the window (M7), a table that is not a time series analysed as one (M8), a crop from zero: the shift not found (M9). Ugly: epoch times printed "1.7e+09 s", "35.64 .. 35.64", the no-common-name hint misses unit suffixes so the shipped sim-vs-flight example cannot be compared. What holds: epoch clocks for times and ranking, ms / µs time, duplicated stamps, NaN stretches, 1e±300, float32, counters, bit fields, the cache.
- What stays unknown after that pass (the tester's own list): no real-world logs (the repository's are generated; real PX4 .ulg / .tlog / .mcap, wrapping 16-bit counters, multiplexed CAN, thousands-of-signal logs untried); the SCREEN on those cases; the report part on epoch times and long names, in Hebrew; drifting clocks; memory with several questions in a row.
- Environment: several workers' pytest runs share `/tmp/pytest-of-root` and delete each other's folders (FileNotFoundError, read as "failed under load") - every run now gets a private `--basetemp`.
- Checks (found by the IV2 worker): `npx tsc --noEmit -p .` checks nothing (the root tsconfig only has references) - the type check is `npx tsc --noEmit -p tsconfig.app.json`; main re-checked that way by the manager: clean.
- IV5 backend: the noise is `compare.sample_noise` of the sample-to-sample changes / sqrt(3) (on the values a smooth signal's slope read as noise); `sample_noise` itself unchanged.
- IV5 backend: persist = 3 samples (as What changed); ties = `firstchange.clusters` within 3 x the coarser period; the chain = `firstchange.lag` on the difference curves of the earliest 10 ranked, an edge needs lag > 0 and |r| >= 0.5.
- IV5 backend: a span's *already different* = parted before t0 and still above the threshold at t0; one that parted and came back is looked for again inside the span.
- IV5 backend: signals of the two runs are matched by exact name; the heat map is the max of |A − B| / threshold per column over every sample.
- IV5 backend: the example pair is a pump chain (torque → speed → flow → pressure → level), kt 0.050 against 0.055, `examples/param_change`; its Help ▸ Examples entry goes with the screen.
- IV5 backend: three or more runs (optional in the spec) not built yet - decided again at the IV5 screen.

#### Manager mode: a Fable session runs Opus agents

Use this instead of the prompt above when the round is run by a manager session on Claude Fable 5.2 (any account with access to the repository). The manager writes no feature code: it hands each task to a worker agent on Opus, reviews what comes back, sends it back until it meets the task's *Done when*, and merges. The heavy reading and writing is done on the cheaper model; the manager's context stays small.

```markdown
You are the MANAGER of round IV of Signal Viewer (repo davidalpert11/signalviewer, branch main). Read CLAUDE.md
and docs/dev/TASKS.md, then the spec below. The owner writes in Hebrew - answer him in Hebrew. Do not change the
version. Never stop to ask the owner anything during the round: decide, record the decision, go on; inform him
only at the end (Decisions and rules).

Your job is to coordinate, review and merge - not to write the features yourself:
- Put the spec into TASKS.md / ROADMAP.md (one small commit), then run the waves of "Order and end of round".
  Every row of that table is done by a worker agent, the "main session" rows too.
- Start each worker with the Agent tool, model "opus", isolation "worktree" (or an agent definition in
  .claude/agents with model: opus). Run the workers of one wave in parallel; never two workers on the same files.
- Give each worker a self-contained brief (template below): it starts cold and sees nothing of this session.
- Review every result (checklist below). Not good enough: send it back to the SAME worker with SendMessage and
  a numbered list of what to fix. After two rounds back, fix a small remainder yourself or start a fresh worker
  with a sharper brief.
- Merge an approved task into main yourself (git pull --rebase, then push; without push access, one patch with
  skill sv-patch), update TASKS.md (status, Log, the "Decisions taken" list), then start what it unblocks.
- Keep your own context lean: read diffs and the workers' reports, not whole files; run only the checks named
  in the review.
- At the end of IV7: one worker runs the comprehensive checks (quick_check whole, the whole e2e suite, [ci]) and
  fixes what breaks; you review, then report to the owner as "Order and end of round" step 4 says, adding which
  tasks needed rework.

The spec is in this same file: the sections Background, Tasks IV1 - IV7, Decisions and rules, Order and end of round.
```

**Worker brief (the manager fills it for each task):**

```markdown
You are a worker on Signal Viewer (repo davidalpert11/signalviewer). Read CLAUDE.md and follow it. Your task is
<IV-n>, and only it: <paste the task's section from the spec, with its Done when>. Background you need:
<the lines of Background that name your files>. Rules: <paste "How to work in this round" and "Decided with the
owner">. Work in your worktree on branch iv-<n>; small commits authored as David Alpert <davidalpert11@gmail.com>;
do not push to main. Never stop to ask: decide and write the decision down. Checks: only those that cover your
change (tsc, the Vitest / pytest files, the e2e files of your flow) - not the whole suite.
When done, reply with ONLY: branch and commits; files changed; each Done-when item met or not, with how it was
shown; checks run and their results; decisions taken (one line each, with why); anything left undone.
```

**The manager's review of each task:**

1. The report covers every *Done when* item, each with how it was shown; anything missing goes back.
2. The diff (`git diff main...iv-<n>`) does what the task says and nothing else; no dead code, no new dependency without a written reason.
3. CLAUDE.md invariants: signals by stable id; workspace changes through `commit`; new saved fields optional with defaults (an old session opens); every string in `i18n/` in en and he; colours through CSS variables; heavy work in the backend; no point left out of a picture.
4. Run the task's own tests once more yourself, and for a screen change one e2e file or a screenshot of the flow.
5. The worker's decisions are reasonable; copy them into TASKS.md's "Decisions taken", with any you reversed and why.

#### Background: what the owner hit and where it comes from

The owner works with two or more recordings of the same system (for example two simulation runs where one input parameter changed) and wants to find, from the recordings, why the results differ. Five problems were reported; each is traced to the code below (commit 8649b7b).

1. **The What changed? button disappears.** `frontend/src/components/InvestigatePanel.tsx`: the button shows only when no span is open and two cursors are on (else *Place two cursors*); with a span open, only *What changed between the cursors* shows, and only when the cursors moved. Cursors on the same span = no button at all. Opening What changed also fills the whole stage (`components/rail.ts`, `full: (s) => !!s.whatChanged`), hiding the plots and the cursors. Cursors are reset by opening a session (`files.ts` ~520) and by Find on line (`findOnLine.ts` ~37).
2. **What changed cannot look at one file of a joined recording.** The owner joined two files (Join) and wanted What changed on one of them only. `components/WhatChanged.tsx` lists recordings (`recordings.ts` `listRecordings`: a joined group is one item) and sends `runs: [rec.id]`, `recording: rec.runIds` to `/api/firstchange`. A member file is still open as its own run, so no backend change is needed to analyse it alone. Also: the chosen *Compare with* is kept across spans in the module variable `remembered`.
3. **Work done on one file is not repeated on others; names and colours of made signals.**
   - `peers.ts` already has the mechanism (`linkNewDerived`, `copyDerived`, `homeRun`; the toggles `linkRuns` and `linkEdits` in `DataPanel.tsx` ~829; *Copy the work to another file* in `sameWork.ts` / `SameWorkDialog.tsx`). But `quickOps.ts` (`makeOne`, `makePairs`) and `vectorOps.ts` (quaternion to Euler and every vector op, `api.createDerived("vector", …)` ~84) never call `linkNewDerived`, so Link operations does nothing for them.
   - The links are all-or-nothing: every open data file.
   - Names: vector results are named `q_euler321.roll`, a second one `q_euler321_2.yaw` (`derivedLabel.ts` adds no recording); copies get `  (file name) ` from `peerName`, originals nothing.
   - Colours: `store/selectors.ts` `colorLines` uses `recordingOf`, which returns null for derived signals, so made signals never follow the by-recording colour rule.
4. **A file added after the plots exist** does not get its same signals into those plots, even with Link plots on (`linkRuns` acts only on later add / remove). The Join offer (`recGroups.ts` `joinOffered`, the *Join?* chip in `DataPanel.tsx` ~618, the hint in `WhatChanged.tsx` ~312) joins the whole suggested set in one click; joining chosen files exists only as select + right-click *These are one recording* (`joinFiles`). There is no way to add or remove one file of a joined recording (only Split).
5. **No operation on a derived signal.** `transforms.ts` `editInPlace` (~114) drops `derived/` ids and throws `editNoOriginals` ("Derived signals are formulas: edit the formula instead"); `AnalysisPanel.tsx` ~340 calls it for *Edit in place*. *Change…* is hidden for derived in `DataPanel.tsx` (~254, ~289, ~960), `lineMenu.ts` ~107, `Inspector.tsx` ~505. `quickOps.ts` `acrossRecordings` returns null for derived.

What exists for the investigation: What changed (`WhatChanged.tsx`, backend `routes/analysis.py` `first_change_route`, `svcore/investigate.py`, `svcore/firstchange.py`) ranks signals by when they left their own usual level before the span. Compare (`routes/compare.py`, `svcore/compare.py`) gives per-signal metrics, a profile and `auto_shift`, but no time at which two runs part. `api.lag` / `lag_between` gives the lag between two signals. The journal (`investigation.ts` `record`) is saved in the session as text lines; `wcEarlier` (earlier spans) is UI state and is not saved. What changed adds a frozen table to the report (`changedText`, `reportDoc.ts` `addTextToReport`).

#### Tasks IV1 - IV7

##### IV1 - Operations on derived signals, and their recording

- *Edit in place* on a derived signal adds a **step on top of its recipe**; it never duplicates. The steps are kept and shown like an original's (MR9: the legend's ƒ, *Remove the last step*); the recipe still recalculates when its sources change; a linked copy in another file gets the same step (Link operations). Name, colour and place in the plots stay. Prefer applying the transform spec to derived ids in the backend after the recipe is evaluated (one mechanism with originals); write the choice in the task notes.
- *New signal* from a derived signal works as from an original.
- Show *Change…* for derived signals everywhere it is hidden now (DataPanel, lineMenu, Inspector); remove the `editNoOriginals` refusal.
- A derived signal belongs to a recording when all its free (not pinned) sources are of one recording: a helper `homeRecording(runs, id)` beside `recordingOf` in `recordings.ts` (keep `recordingOf` as it is for its other callers). Use it in `colorLines` (made signals follow the by-recording colour rule and the line style), `quickLabels`, `acrossRecordings` and the What changed lists.
- Quick operations and vector operations accept derived signals as sources.

**Done when:** a quaternion turned into Euler angles can be scaled, filtered and offset in place (one Undo per step, ƒ lists the steps) and used as a source of a further operation; with two recordings open, its lines take the recording's colour. Vitest for `homeRecording` and the colour rule; backend pytest for a transform on a derived signal; e2e of the flow.

##### IV2 - What changed: always reachable, one file of a joined recording

- One permanent **What changed?** button in the Investigate panel's head. Greyed with the reason when it cannot run: no two cursors, the span already shown, cursors on a plot that is not on the time axis. The start card and *What changed between the cursors* go into this one button (CLAUDE.md: a control in one place).
- While What changed fills the stage, the cursors can still be moved: a compact strip of the tab's time plots with the cursors, or a clear *Back to the plots* that keeps the span; choose one and write why.
- The recording selector lists a joined recording and, indented under it, its files: *Whole recording*, *file A*, *file B*. Choosing a file sends that file's run id only (signals, dashed marks, the event's signal through `signalInRecording`). Default: the file the event is in.
- *Compare with* may name another file of the same joined recording.
- *Compare with* resets for a new span unless the user chose it in this panel session on purpose; replace the module variable `remembered` with state that says so.
- A line above the list says exactly which files are analysed.
- The choice here is local: it never changes the links or the groups (Decisions).

**Done when:** with two files joined, What changed runs on one file only and its list holds that file's signals only; the button is visible in every state with its reason when greyed. e2e for both, and `panelPlace.test.ts` still green.

##### IV3 - Repeat work on other files: chosen files, readable names

- `quickOps.ts` and `vectorOps.ts` call `linkNewDerived` (one message per batch, `announceLinked`), like `createSignalMenu.ts` and `AnalysisPanel.tsx`.
- On every derived signal (signal list, line menu, Inspector, Ctrl+K): **Make also for ▸** *file B*, *file C*, *chosen files…*, *every file*. Uses `copyDerived` (derived of derived included); the copies join the plots that show the original when Link plots is on.
- Names: when two or more recordings are open, a made signal's label carries its recording's tag, the original and its copies alike (`Euler 3-2-1 · roll · A`), in `derivedLabel.ts` and `peerName`. The stored name and id stay (sessions, formulas); only the shown label changes.

**Done when:** quaternion to Euler made on file A appears for B and C with Link operations on, or on demand with *Make also for*; the labels tell A, B and C apart; colours follow IV1. Vitest for the labels; e2e of the flow.

##### IV4 - Join and link chosen files; a new file joins the plots

- **Link set:** the two link toggles (Link plots, Link operations) open a list of the data files to tick; default every file. Saved in the workspace as an optional field (for example `ws.linkSet?: string[]`; absent = every file) and in sessions; `peersOf`, `linkNewDerived`, `withEditPeers` and the time-axis link use only the files in the set.
- **Join chosen files:** the Join offer (chip, toast, the hints in What changed and *Which recordings*) opens the set's files ticked, to untick before joining. A joined recording's menu gets *Remove this file from the recording* and *Add a file to the recording*.
- **A new file:** when a file opens (or enters the link set or a joined recording) and the plots show signals it also has, a message offers *Add its N signals to the plots* with *Add* and *Always*. *Add* uses the existing *Copy the work* path in overlay mode (`sameWork.ts`), so edits and made signals come too. *Always* is a setting (Settings dialog), off by default.

**Done when:** with three files open, linking A and B only leaves C untouched by add / remove / new signals; a file opened after the plots were built gets its signals into them in one click (one Undo); joining two of three offered files works; old sessions open unchanged. Vitest for the link set; e2e for each part.

##### IV5 - Where did the runs part (a new analysis)

The owner's question: an input parameter changed between two runs and the results changed - which signals parted first, and in what order, read from the recordings, not from the model's code.

- **Backend** (`svcore/divergence.py`, route `/api/divergence`): two runs (or files), lined up in time: *from the start* (default), *as aligned* (time offsets), *from a state's start* (as What changed's compare), or `auto_shift`. For every signal both have: the difference A − B on a common grid (`svcore/compare.py` helpers: `_grid`, angle wrap, `sample_noise`); a threshold per signal from its range and its noise (never a fixed percent); **the first time** the difference stays above the threshold for `persist` samples; the size of the difference at the end of the range and at the event; signals that never part are listed as *same*, constant ones left out with the reason (as What changed's `skip`).
- **Range:** the whole run (default), the span between the two cursors, or from the start to a marked event. With a span, a signal already parted at the span's start is not ranked: it is listed under *Already different at the span's start*, with when it parted.
- **Ranking:** by the time of parting, earliest first; ties within the coarser sample period are grouped (as What changed's clusters). Signals parting at a steady lag with a similar shape are chained, with the lag (`lag_between`).
- **Event:** the user marks a moment in B; the same moment is found in A by the lining up; only signals that parted before it are ranked.
- **Picture:** a heat map, one row per signal sorted by parting time, colour = |A − B| / threshold over time, the parting time marked. Every point counts (CLAUDE.md: min/max per pixel); the numbers come from all the data. Each row has a small A-over-B picture; a click plots A and B together.
- **Three or more runs** of one parameter (optional, last): per signal, how strongly a feature of it follows the parameter, ranked; in the Sweeps area if it fits there better - write the choice.
- **Place in the app:** a mode of What changed (*Compare with another run: where they parted*), using IV2's local selector. Wording on screen keeps What changed's caveat: earlier is a candidate, not a cause.

**Done when:** on the example data (add a pair of simulation runs that differ in one parameter if none fits - skill sv-example), the signal nearest the parameter is ranked first and the chain runs in the model's order; whole run, span and event ranges all work; a needle test: one short spike of difference in a long run is found and drawn. Backend pytest, Vitest, e2e.

##### IV6 - Investigation cases: kept, reopened, in the report

- A **case** in the workspace (optional field `ws.cases?: Case[]`, through `commit`, saved in sessions): name, kind (`whatChanged` | `divergence`, later more), what was looked at (span or event, recordings or files), the settings (scope, compare, lining up, range, threshold), a snapshot of the result (the top signals and their times), notes, a conclusion, a status (open / explained / unknown) as a dropdown.
- The Investigate panel's *Earlier* list becomes the list of cases. Running What changed or Where they parted makes a case (the journal line links to it).
- Reopening a case runs it again on the data as it is now with its settings; when the result differs from the snapshot, it says so.
- **One registry of kinds** (`investigationKinds.ts`): each kind gives its settings, its call, its view and its report part; a new kind added there gets the case, saving, the list and the report by itself. What changed and Where they parted are the first two.
- **Save as a template** (the settings without the data), to run on new runs - like *My conditions* (`myConditions.ts`).

**Done when:** a case made in one session opens in the next with its notes and runs again; a kind added in a test appears in the list without other changes. Vitest for the registry and the model; e2e for save, reopen and the changed-result notice; an old session (no `cases`) opens.

##### IV7 - Cases in the report

- Any case can go into the report: **frozen** (the snapshot, for a closed investigation) or **live** (computed again each time the report is built, for a report run on every new version of the model).
- The part holds: the range and the recordings, the ranked table (signal, time of parting or first change, size, direction), the heat map as a picture (divergence), the conclusion and status. In the report's language (en / he), RTL checked. Follow skill sv-report-part and `reportparts*.py` / `reportDoc.ts`; the existing `changedText` becomes this kind's frozen part.
- The CLI and the agents' skills: if the report part or the divergence analysis gets a CLI command or flag, update the user skill that covers it (CLAUDE.md, `tests/test_agent_skills.py`).

**Done when:** a report with one frozen and one live case builds in HTML and Word in both languages; the live one changes when a file changes. Backend pytest and the report e2e.

#### Decisions and rules

##### Decided with the owner (2026-12-17)

- **Links act on work, analyses choose locally.** Link plots / Link operations decide only "do the same on the ticked files": adding and removing signals, edits, new signals, a new file getting the plots' signals. What changed, Where they parted, conditions, Find similar and Compare each have their own file selector; its default comes from the link set, and changing it never changes the links or the groups. A joined recording never stops a tool from choosing one of its files.
- **Edit in place on a derived signal = a step on top of its recipe**, never a copy. *New signal* is the way to keep both.
- **Join is for files that are one recording**; two runs of one system need no join to be compared. Still, the owner joins files at times, so every tool must work on one member file (IV2).
- **Where they parted** shows how a change spread, not what caused it; the screen says so, as What changed does.
- Everything new that is saved (link set, cases, settings) is an optional field with a default: old sessions, templates and autosave open unchanged (CLAUDE.md).

##### How to work in this round (owner, 2026-12-17)

- **Work fast.** Never stop to ask the owner, at any point of the round: no plan waiting for approval, no question between or inside tasks. At every open choice, decide yourself (the most reasonable reading, the option easiest to change later), write the decision and why in the task notes and in a "Decisions taken" list in TASKS.md, and go on. A choice that would be hard to undo (deleting user data, rewriting main's history, changing a saved field) is decided the safe way: keep both, make it optional, or put it behind a setting.
- **Checks: only what is necessary.** After each task: `tsc`, the Vitest and pytest files that cover the changed code, and only the e2e files of the changed flow. Not `quick_check.py`'s whole run, not the whole e2e suite.
- **The comprehensive checks** (`python tools/quick_check.py` whole, the whole e2e suite, `[ci]`) run only when the owner asks for a release, or when a change touched many areas and needs proof that everything still works. IV is such a round: run them **once, at the end of IV7**, not per task. Say in the Log which checks ran.
- **Parallel agents when it saves tokens and time.** Split work between sub-agents only where the parts are large and touch different files (the plan below names them); a small or tightly coupled task stays with one agent, because each agent starts cold and costs tokens to learn the code. Each agent: its own git worktree, the spec of its task only, the same rules; `git pull --rebase` before each commit; no agent edits `frontend/src` while another runs e2e on the same checkout. The main session hands out the tasks, merges, and keeps TASKS.md.
- **Small commits**, one task or one coherent part each; CHANGELOG (user-facing), ROADMAP and TASKS updated with each task (CLAUDE.md), the Log line written even when stopping in the middle.
- Every user-visible string in `i18n/` (en and he), RTL checked; themes through CSS variables; heavy work in the backend; no point left out of a picture (CLAUDE.md invariants).

#### Added during the round (owner, 2026-12-17 evening: "the manager checks the decisions too, not only the execution"; "add everything you think is missing; finish the thinking first, then hand the work out")

**The manager's review rule for this round.** A task is not approved on its worker's tests alone: the manager tests each
decision against the spec and against the owner's own case with a probe the worker's tests did not cover (measured AND
simulated data, old sessions, cycles, the empty and the huge case), and sends back or reverses what does not hold; each
reversal is written in "Decisions taken" with the probe that showed it.

**IV1b - a step that names another made signal (found by the manager's probe).** `x + {neg}` as a step on a signal
`neg` is made from recursed (a 500). One cycle check over both kinds of edges (a recipe's sources, a step's references),
at `set_transforms` and wherever a recipe is added / replaced / renamed; a clear refusal; versions follow a referenced
made signal; a session with such steps restores in any order.

**IV4 addition - the Join offer asks.** Wherever *Join?* is offered: **One recording, in parts** (the join dialog) or
**Two runs of one system** (nothing joined, the offer dismissed, one action: *Compare: where they parted*). The likelier
answer first when the files' time ranges tell (overlapping from the start = runs; one after another = parts).

**IV5 backend - the threshold (reversed twice by the manager's probes; see Decisions taken).** Two regimes chosen from the
data per signal and returned (`thresholdFrom`): a noise-free signal (simulation) parts at the first difference beyond the
resolution its values are written with; a measured signal's noise is read from the difference A − B itself (correlated
noise, an ADC's steps and drift count as noise), its parting time carries an uncertainty (`tUncertainty`) and ties use
it. A share of the range only as the user's own *ignore differences smaller than* (off by default). The chain gives a lag
only where the data supports one; else the order only.

**IV5 screen - additions (Done when: each has an e2e).**
1. *Where they parted* needs no cursors: with two recordings (or two files) open it is reachable and runs on the whole
   run at once; the head's one button is greyed only when neither mode can run, with the reason. With exactly two
   recordings, no set-up step: A = the first, B = the second, a *Swap* beside them.
2. **What differs in the inputs** first, above the ranking: the constants that differ between the runs (name, A's
   value, B's value - the backend's `constantDiffers`), then how many signals only one run has (`onlyA` / `onlyB`, a list
   on demand).
3. A ranked row in one click: A, B and A − B plotted (a new plot or tab, one Undo), zoomed around the parting time, a
   cursor on it; *Plot the first N* for the top of the list.
4. One **sensitivity** control (*ignore differences smaller than …*, off by default) that shows at once how many signals
   part; a row says what set its threshold (noise / the written precision / your setting) and "about" with the
   uncertainty where there is one.
5. Scope as What changed's (the plots' signals / this tab / every signal), progress while it computes, the heat map on
   the backend's log scale with a legend, re-asked for the drawn width (every point counts).
6. The example pair `param_change` in Help ▸ Examples (and the welcome cards if it fits) with a guided task; the
   ability in Ctrl+K, How do I and What's new (the DS rule: no hidden ability).

**IV6 addition.** A case opens its place: *Show in the plots* restores the span / event and the cursors; a case whose
files are not open says which, and offers *Which recordings?* (the existing dialog) to run it on others.

**IV7 addition.** A report with a live case builds from the command line on a new pair of runs without opening the app
(the existing way a ready report / template runs on new files); `signalviewer-report` (the users' skill) says how.

**IV8 - investigation for the users' agents (CLI, MCP, skills).** Today no CLI command covers What changed, and Where
they parted exists only as the app's route, so a user's agent can run neither.
- `signalviewer-cli parted A B` (where two runs parted: `--align`, `--range` / `--from` / `--to` / `--event`,
  `--signals`, `--ignore-below`, `--json`; the table for people, the JSON by the results contract
  `docs/results.schema.json` extended, never a second contract) and `signalviewer-cli changed FILE --from T0 --to T1`
  (What changed between two moments: `--compare`, `--state`, as the route). Both call the same `svcore` functions as the
  routes (no HTTP, no second implementation); exit codes as the other commands (found / nothing found / bad input).
- They are MCP tools by themselves (the server is made from the parser): check the tool list and one call of each.
- The users' skills: `signalviewer-compare` (or a new `signalviewer-investigate` if it reads better - write the choice)
  says when to use `compare` (agree within tolerances?), `parted` (which signals parted first?) and `changed` (what
  moved before this moment?), with *Try it* lines on the example pair; `docs/agents.md`, `docs/command-line.md`,
  `docs/llms.txt`; `tests/test_agent_skills.py` green.
- Wording everywhere: earlier is a candidate, not a cause.
**Done when:** an agent with only the CLI answers "which signals parted first, and in what order" on the example pair
and gets the same ranking as the app; pytest for both commands (table, JSON against the schema, exit codes), the skills'
test, the MCP tool list.

**IV9 - the story of a divergence, by itself (owner, 2026-12-17 night).** The owner's own case: two runs that differ in
the navigation model; in one, a navigation error grew, the pitch reached 90 degrees, yaw and roll were then undefined
and the control diverged completely. He had to work the sequence out by hand: "this should have been automatic". The
ranking of IV5 gives the order of partings; what is missing is the EVENTS on the way, read from the data alone, and one
time-ordered account of both. One run is the reference (the one that is fine; A by default, a *Swap* / `reference`).
- **Events** (`svcore/story.py`, from the two runs' series and the divergence result; each with its time, its signals
  and the numbers a sentence needs): a signal **leaves everything the reference ever did** (its value outside the
  reference run's whole range by more than its threshold, held `persist`); a signal **comes to rest on a limit** in one
  run only (saturation); an **angle triple reaches its singular attitude** (the middle angle of a detected Euler triple
  within a small margin of ±90 degrees - `svcore/vectors.py` detection, units respected): from there the other two
  angles are not defined, their partings are marked as an artefact of the angles, and when both runs have the attitude
  as a quaternion the angle between the two runs' attitudes is ranked as a signal of its own; **no data / not a
  number** starts in one run only, or **one run ends early**; a **state** signal takes a value in one run that the
  other does not have then; a difference **runs away** (keeps doubling; the doubling time); the **cascade** (the moment
  from which most signals part within a short time) - partings after it are marked, they are consequences.
- **The account:** `story: [{t, kind, signals, ...}]` in time order in the route's answer, the CLI (`parted` prints
  *What happened, in order* above the ranking; `--json`), the screen (the same block first, a click on a line puts the
  cursor there and plots its signals) and the report part. Sentences are made where the words live (i18n on the
  screen, the report's words, the CLI's English) from the kinds - the backend returns numbers, not prose.
- Wording: an order of events, never a cause; the first parting and the first event are where to look.
- A second example pair made by a generator (skill sv-example): a small simulated vehicle whose navigation error makes
  the pitch reach 90 degrees in one run - the test of the whole account, and a card for the user.
**Done when:** on that pair the account reads, in order: the navigation signal parts first, the pitch leaves the
reference's range, the triple reaches its singular attitude, roll and yaw jump (marked as the angles' artefact), the
control saturates / runs away, the cascade; on the pump pair the account is short and has no false event; measured
pairs with nothing different have NO event (8 seeds); pytest, the CLI's table and JSON (schema), the screen's e2e, the
report part.

**IV10 - two runs that differ (also) by a shift in time (owner, 2026-12-18 07:47: "what if the two runs differ only by a time
shift - should that be examined as part of the changes?").** The manager's probe: B = A delayed by 0.37 s (a command, a
lag, a second lag). Lined up *from the start* (the default) everything "parts" at the first step (5.01 / 5.02 / 5.03 s) and
the account tells a switch and a parting; lined up by *the best match of one signal* the shift is found (−0.370 s) and all
three are *the same*. So the ability exists and the user must know to ask for it. To build: the analysis itself looks, when
something parted, whether ONE shift in time explains the difference - wholly (the runs are the same, one is later) or
partly (after the shift fewer signals part and the rest part later) - and says so first: *What differs in the inputs*
gains "B is A, 0.37 s later: lined up that way nothing parts" (or "… 3 of 28 signals still part") with one action *Line up
by 0.37 s*; the account has it as its first line; the CLI and the report part say it; never applied silently (the answer
shown is for the lining up the user sees). General, not from the example: the shift is estimated from several signals
that agree (their own best matches within a tolerance from their sample periods and uncertainties), tested on the parted
signals only (bounded cost, the cache used), and reported only when it clearly explains partings; a delay of ONE signal
or of a part of the chain (a sensor's latency changed) is a different fact: "these signals are the same but later by …".

**Later (not in this round):** signals of two runs matched by different names (a name map); three or more runs of one
parameter (how strongly a feature follows the parameter) - built only if the round's end leaves room, else listed for
the owner.

#### Order and end of round

IV1 goes first and alone: the other tasks build on `homeRecording` and derived signals as sources. After it, three agents can run in parallel because they touch different files; the rest follows them.

| Wave | Agent | Tasks | Main files | Starts after |
| --- | --- | --- | --- | --- |
| 0 | main session | spec into TASKS / ROADMAP, then IV1 | `recordings.ts`, `store/selectors.ts`, `transforms.ts`, `AnalysisPanel.tsx`, `DataPanel.tsx`, backend transforms | - |
| 0 | agent B (parallel from the start) | IV5 backend only: `svcore/divergence.py`, `/api/divergence`, pytest, example pair | `backend/svcore`, `backend/app/routes` | - |
| 1 | agent A | IV2 | `WhatChanged.tsx`, `InvestigatePanel.tsx`, `rail.ts` | IV1 |
| 1 | agent C | IV3, then IV4 (both touch `peers.ts`: one agent) | `peers.ts`, `quickOps.ts`, `vectorOps.ts`, `derivedLabel.ts`, `recGroups.ts`, `files.ts` | IV1 |
| 2 | main session | IV5 screen (a mode of What changed) | `WhatChanged.tsx`, new view | IV2, IV5 backend |
| 3 | main session | IV6, then IV7 | `investigationKinds.ts`, store model, report parts | IV5 screen |

If sub-agents are not available, do the same order in one session.

**End of round (after IV7):**

1. The comprehensive checks once: `python tools/quick_check.py` whole, the whole e2e suite (skill sv-checks), `[ci]` if pushing; fix forward.
2. CHANGELOG under the next version's heading (do not change the version), ROADMAP IV1 - IV7 ticked, TASKS: Current state row DONE, the Log with what ran.
3. Docs: the investigation page of the user docs updated for What changed per file, Where they parted and cases; `mkdocs build --strict`.
4. Only now inform the owner, in Hebrew and short: what changed and how to see each part in the app, then the list of decisions taken on his behalf (each one line: what was decided and why), so he can reverse any of them.

### UP + MR - updates, and several recordings (owner, 2026-12-16) - SPECS, DONE (1.58.0 prepared)

Both specs, the manager's instructions and the working mode of this round are one file: **`docs/dev/RUN_UP_MR.md`**
(part A the manager, part B SPEC UP, part C SPEC MR). The contracts the workstreams share: `docs/dev/contracts_up_mr.md`.
Working mode (it overrides CLAUDE.md / `sv-flow` for this round): parallel workers in their own worktrees and branches,
only fast checks in the middle, the manager merges to main and keeps CHANGELOG / ROADMAP / TASKS, the full checks once
at the end, then release 1.58.0 prepared (the owner tags).

**Added by the owner while the round started (2026-12-16): "the version number (the tag) must be clearly shown in the
app itself"** - part **UP3b**, with W3: the version visible in the window without opening a dialog (where: W3 checks
what shows it today and extends that - one place), and in Settings ▸ Updates / Help ▸ About.

**State at the end of the round (2026-12-17):**
- **Everything merged on main** - W1 - W9, UPi, UPp, UPl, MRi, MRp, MRp2, LY (LY1 - LY5), BF / BF2, ANA, ANB, ANC / ANC2,
  DS1 / DS2, EF / EF2, FX / FX2, PIC / PIC2 - and release 1.58.0 prepared on top (REL158, branch `REL-1.58.0`).
- **Checks** - REL158 on its branch: `tools/quick_check.py` all green (tsc, oxlint none new, Vitest 712 in 117 files,
  pytest 2830 passed + 20 skipped, mypy), `mkdocs build --strict`, `test_release_files.py` and the version tests, `commands.test.ts`.
  The whole e2e suite (third pass, main 435fb78, one file per process): 146 of 148 files green, 909 tests passed; the two that failed once (`test_rl_loading`: the `?` key typed into the shortcuts' filter - an app bug, fixed; `test_report_mixed`: two races in the test) fixed by EF3 and green 10 runs in a row each. build.yml on a81b566: Linux and Windows green with every update step, macOS failed one angle test (fixed, ANC2). Then `[ci]` on this commit and build.yml again on the release commit - results in the Log.
- **Then the owner tags `v1.58.0`** (skill `sv-release` step 9) and, once the tag's build is green, his two steps
  (step 10): 1. publish the GitHub release (the draft the build made - `latest.json` is attached by the build, never
  written by hand); 2. copy the new file(s) for his machines into the lab's updates folder as they are on the release
  page (`SignalViewer-Setup-1.58.0.exe`, the Windows portable's `-Windows-x64-portable.zip`, or the Linux / macOS
  `-portable.7z`). 1.58.0 is the first version that updates itself: every computer installs it by hand once.
- For the owner (defaults taken): the palette (pictures `docs/dev/palette_*.png`; blue and purple are the hardest pair
  for colour-blind readers - from the requested order); 10 colours before they repeat (the spec said about 7); dense
  lines drawn at their width by the fast path (numbers in ROADMAP MR4); the right-click join joins at once; the new
  dependency `py7zr` (the Linux / macOS packages are `.7z`; also in the pip packages). Two earlier notes are void: the
  Windows portable updates from its `.zip` or its `.7z` (UPl), and joined recordings are tagged A, B, C in their order
  (FX), no longer by their first file's tag.

### RG - several files that are one recording; reports a reader can follow (owner, 2026-12-16) - SPEC, DONE (1.57.0)

**The owner's words (2026-12-16, Hebrew; approved the plan below: "yes, you understood correctly - go on to the end,
up to a release; make sure the reports do not slow the app").**
(G) When several files are really one simulation (one holds the 6-DOF, one the navigation, one the control...),
offer to join them into one recording; or let the user join files into one recording. An example.
(1) The end-to-end report of one recording (or of such a group): a clear title of what the recording is; first the
trajectory, in 3D, with the objects (navigation, 6-DOF, GPS) and the state changes along it; then the 6-DOF's
soundness and its properties; then the sensors and a graphic comparison against the navigation (a vector: three
plots in a row); then the navigation solutions - position, velocity, attitude - against the 6-DOF (a vector: 3 × 2, one
column the value, the other the error against the 6-DOF); then the guidance commands, then the control commands, etc.
Every section folds and opens.
(2) Several files of different flights: an end-to-end analysis of one or several of them (each its own folding
section), and a comparison between the scenarios with their differences.
(3) The messages report: how many messages were found in all, how long a message took (a histogram)... (the owner:
"to be strengthened").
(4) The Sweeps report much simpler: constraints and one objective -> first the best solutions plainly (the user sets
how many), each with its distance from every constraint; several objectives -> their Pareto front; option parameters
-> the best sets of each option apart; working assumptions (scenarios) -> what happens if another one is chosen.

**Decisions (the plan the owner approved; his open questions answered by the recommended choice):** a found group is
*offered* (a toast with Join), never joined by itself; a name in two members gets the member's part as a prefix
(`nav.lat`, `gps.lat`); the messages report shows the interval between messages per type, the request -> answer time
when there are two directions, and a message's own duration on the wire when the bytes carry their time; a constraint's
distance in its unit and in % of its limit.

**Design.**
- A *recording group* is a workspace object `ws.recordingGroups?: {id, name, members: runId[]}[]` (optional, old
  sessions open; changed through `commit`, so Undo works). The backend keeps the same list (`PUT /api/groups`,
  idempotent: makes what is missing, removes what is gone - so Undo, Redo and a session's restore are one path) and
  shows each group as a run of format `group` whose signals *link* to the members' (no copy; a reload of a member is
  followed; its version is the members'). Ids stay `"<groupId>/<name>"`. Reports, checks and the chain read the
  group in place of its members (`store.collapse_groups`).
- Detection (`svcore/recgroup.py`, pure): same folder, a common name stem with different suffixes, overlapping time
  spans, few shared signal names, and chain stages that complete each other -> "one recording"; the same signal set
  with other times / values -> "different flights" (used by RG8).

**Parts.**
- RG1 the group in the backend: `svcore/recgroup.py` (LinkedSignal, link_run, prefixes), store groups,
  `PUT /api/groups`, RunInfo `format: "group"`, `group.members`; reports and the chain read the group (collapse).
- RG2 detection: `recgroup.suggest`, `GET /api/groups/suggest`.
- RG3 the UI: after files open, a toast "N files look like one recording - Join"; in Recordings a multi-select *Join
  into one recording* / *Split*; ws.recordingGroups through commit; the session saves and restores it; en + he, RTL.
- RG4 the example `examples/gnc_split/` (one simulation in 5 files at different rates, 3 scenarios), Help ▸ Examples;
  the command line joins found groups (`report --group auto|none`), so MCP too.
- RG5 the ready report *Flight end to end*: the title (what the recording is, its files, duration), the order of the
  owner's words, every section and sub-section folding, *Open all / Close all*.
- RG6 the trajectory in 3D in the report (the scene3d live page; a picture in PDF / Word): 6-DOF, navigation and GPS
  objects, the state changes marked along the track.
- RG7 the plots: a sensor's axes three in a row against the navigation; each navigation solution's position,
  velocity and attitude 3 × 2 (value with the 6-DOF | error with the tolerance band).
- RG8 several flights: choose which; each flight its own folding section; then *Comparison of the scenarios*
  (what differs in the conditions, the results side by side, the tracks together, what changed most).
- RG9 the messages report: totals, per type, histograms of the interval / request -> answer / duration, rate over time,
  gaps, checksum errors, unassigned bytes.
- RG10 the Sweeps report by the question's shape: top N (chosen) with the distance from each constraint; Pareto
  front; best per option; what if another assumption; the long details folded at the end.
- RG11 speed: every report part measured on the examples; nothing heavy on the plots' request path; the page
  responsive while a report is made.
- RG12 release prepared (the owner tags). Before it: quick_check, a new e2e `tests/e2e/test_join_recordings.py` (open
  the gncSplit example -> the offer toast -> Join -> three runs of format group, each with the chain chip; Undo removes
  them; a saved session restores them), the e2e files of every area touched, then the whole suite.

**Handoff notes (session 1, 2026-12-16).** RG1 - RG4 on main. The group run: `store.groups`, `set_groups`,
`collapse_groups` (reportparts_base._runs uses it, so every report part already reads a joined recording as one);
`Run.beside` for files beside a recording. Frontend: `recGroups.ts`, `JoinDialog.tsx`. For RG5 / RG8: the scan's
`chain` lists recordings with the chain; `store.group_suggestions()["flights"]` gives the recordings of one kind
(RG8's "different flights"); the example `examples/gnc_split` has three (nominal, gusty, faults). The existing ready
report *End to end* is `autoreport._chain_text`; the page's folding is `details.sec` in reportdoc.py (h2 / h3);
plot grids `_grid_html` (cols); the 3D page `app/scene3d.py` (`build_html`, `render`).

### GN - every stage of the chain checked in full (owner, 2026-12-15) - SPEC, BEING BUILT

The session prompt of the round: `docs/dev/GN_SESSION_PROMPT.md` (the same text starts every session; where to
continue is the GN row of Current state). A release at the end (GN10): the owner tags.

**The owner's words (2026-12-15).** The automatic end-to-end report must check every stage completely - all of its
inputs, outputs and modes, and against the truth whenever the recording has one. The app is general: no answer may
depend on ArduPilot or on one vehicle. In particular:
(1) **Navigation** - each sensor against the truth when it exists; the truth against every navigation solution (a
recording often has several: names with `nav`, `xkf`, `nkf`, `ekf`, `ins`, `ahrs`, a raw GPS fix...), and the
solutions against each other.
(2) **Guidance** - every guidance command the recording has, and between mode changes, what changes in the command
chain: an altitude, speed or acceleration command turned into an attitude command, an acceleration command sent
straight to a control surface, and so on. The acceleration loop is checked in every case, whatever fed it.
(3) **Control** - it too has several modes (an attitude loop to a surface command, an altitude or speed loop to the
throttle...); each is checked in the mode it is in control, and the switches between them.
(4) **Mixer** - the conversion in the vehicle and the inverse conversion in the physical model must return the same
values; degrees and radians must never be confused.
(5) **The path** - the flown path against the waypoints that exist.
(6) Recordings that lack parts (a real ArduPilot log has no 6-DOF truth; a SITL recording adds it) must still give a
full report: what cannot be computed says so, with what to record.

**The general answers (the owner, 2026-12-15: "these must be general - it is a general app").** Do not ask him again:
- Thresholds: always through `app/thresholds.py` (defaults < Settings ▸ Events found by themselves < the recording's
  thresholds file) and the profiles; never a constant per vehicle in code.
- Guidance methods: found from the data (which command kinds exist per mode, and the geometry - a leg, a turn at a
  waypoint, a circle, a moving target), never from a fixed list of autopilot modes.
- Open or closed loop in a frequency sweep: found from the data (where the injected signal enters, by coherence),
  never asked.
- Verdicts follow TM: only declared criteria fail; everything the app finds by itself is an observation.

**What exists (read before building - most of it is there).** `svcore/chain.py` (N16) already plans the chain from
names (`chain_names.json`, `plan`) and checks `sixdof`, `model`, `sensors` (each sensor against the truth: bias,
noise, lag, rate, gaps), `navigation` (each solution against the truth, the others, itself, its IMU and the IMU+GPS
track), `guidance` (loops by kind, `path_check` against waypoints and target, the speed weight), `control`,
`actuators`, `mixer` (`mixer_fit`: the matrix fitted from the data, its type, residuals), `mission`; per-mode
judgement (`inactive` when a loop is not in control), `_deg` / `_att_rad` for units. Parts: `[[chain]]`, `[[chain
STAGE]]`, `[[chain method]]`, `[[chain strip]]`, `[[chain identify]]`; words in `app/reportparts_chain.py`. Examples:
`examples/gnc_end_to_end`, `examples/ardupilot`, `examples/sim_vs_flight`. Build on these; one way to do a thing.

**GN0 - Audit first (no code change).** Run the automatic report (`signalviewer-cli report --auto`) on
`examples/gnc_end_to_end`, `examples/ardupilot`, `examples/sim_vs_flight`, `examples/copter_flight.bin`. Write in the
GN spec in TASKS.md a table: one row per check of the checklist below - where it is done today (file:function), what
it reported on each example, or "missing" / "partial" and why. Also: is ArduPilot SITL's `SIM` message (verify its
name in a SITL log) taken as the truth, so a SITL log reaches sixdof / sensors / navigation against the truth? Where
the audit shows a part below is already done or needs another fix, adjust that part in the spec and say so in the Log.
Commit the findings.

**The checklist (every stage, every mode, against the truth when there is one).**

| Stage | Checks |
|---|---|
| Path | every waypoint of the mission (edits uploaded in flight included; non-navigation commands listed, not judged): reached or skipped, order, nearest distance, time, altitude at arrival against planned; each leg's cross-track (truth if any, else navigation); a circle judged against its own centre and radius (today an orbit is "not judged"); the mission's own sanity (legs, height above ground, a turn sharper than the vehicle can fly) |
| Navigation | every solution found (any name the words point to - extend `chain_names.json` / object words, never a list in code); which is active and when it switched (lanes, resets, glitches on the timeline); each against the truth (position, velocity, attitude incl. heading, height: RMS, max, drift over time); against each other; each sensor (gyro, accelerometer, GPS, baro, magnetometer, airspeed) against the truth: bias, scale factor, lag by cross-correlation, noise; without truth: innovations, sensor consistency, the solutions' spread |
| Guidance | every command kind present (position, velocity, altitude, climb, course, lateral / vertical acceleration, attitude); per mode segment: which kinds are active and what the guidance hands the inner loop (the command chain); per mode change: what changed in the chain, the command's jump, settling, chattering, whether the new mode started inside its valid range; the acceleration loop in every segment (commanded against achieved - achieved from the truth, else the IMU rotated to the world frame with gravity removed); each command against its limit and the share of time on it; a moving target: range, closing speed, line-of-sight rate, miss distance, when the data has them |
| Control | the control modes present (attitude -> surface, rate -> surface, altitude / speed -> throttle, energy, direct); each loop in the mode it controls: tracking, P / I / D / FF terms, integrator wind-up, saturation; each switch: integrator reset, command jump; coupling (throttle against pitch) |
| Mixer | the round trip: controller commands -> the vehicle's mixer -> actuator commands -> the physical model's inverse (the model file's geometry / control derivatives) -> forces and moments, which must return the commands within a tolerance outside saturation; without a model, the fitted matrix and its pseudo-inverse round trip; the sign per axis (a positive command gives a positive response); channel order and mapping; under saturation, which axis is given up |
| Across stages | units: every angle-like signal's unit decided from its values and name (deg / rad / centi-deg; m / cm; m/s / km/h) and a finding when two linked signals differ by a unit factor (57.3, 100, 3.6); frames (NED / ENU, body / world, height above home / sea level); angle wrapping (±180 against 0-360, errors computed without unwrap); each signal's time base and the delay between stages |
| Frequency sweeps | a chirp or other injection found in the recording (any signal whose frequency rises through the segment; ArduPilot's System ID mode is one source - verify its messages in a SITL log); per sweep: planned against done, complete, excitation above the noise, linearity (no saturation), disturbances; frequency response (gain, phase), coherence per frequency as the gate (below it: "not reliable" for that band), bandwidth, gain and phase margins when the injection point allows the open loop, effective delay, resonances, repeatability between equal sweeps |

**GN1 - Path against waypoints** (the Path row). **GN2 - Navigation in full** (the Navigation row). **GN3 - Guidance
per mode and its command chain** (the Guidance row; a table *mode segment × command kinds* and one row per mode change).
**GN4 - Control per mode** (the Control row). **GN5 - The mixer's round trip** (the Mixer row; a model file without
a mixer: the round trip is "not checked: the model has no geometry", with what to add). **GN6 - Units, frames and
wrapping across the chain** (the Across stages row; one finding per mismatch, naming both signals). **GN7 - Frequency
sweeps** (the Frequency sweeps row; a new part, e.g. `[[chain response]]`, in the end-to-end report when a sweep is
found; numbers in svcore, every sample). These are not the app's *Sweeps* area (parameter studies) - keep the two
names apart in the strings and the docs.

Each of GN1-GN7: numbers as pure functions in `svcore` on every sample; words in en and he; statuses ok / limit /
doubt / error / inactive / none, and none always says what to record; thresholds through `app/thresholds.py` with
their units in `svcore/thresholds.py` and their rows in `autoSettings.ts` (the `sv-report-part` steps); the chain's
final table and `[[chain method]]` updated; results.json rows per TM; tests on a signal whose answer is known plus a
needle, and a part that finds nothing.

**GN8 - The examples cover every row.** Extend `examples/gnc_end_to_end` (its generator, deterministic) so that every
check of the checklist has something to find: two navigation solutions and a raw GPS, a mode change that switches the
guidance from an acceleration command via attitude to one straight to a surface, a circle, a mixer with a model file
(and one planted degree / radian mix-up), a frequency sweep. Add a SITL-like recording (truth + System ID sweep) if
GN0 shows the existing examples cannot carry it. The example's report (`sv-example`) answers on its first screen.

**GN9 - A real log stays honest.** On `examples/copter_flight.bin` and `examples/ardupilot`: no stage invents a
truth; every check that needs one is "not checked: no truth (record a simulation, e.g. ArduPilot SITL)"; nothing
that was sound before becomes a finding without a reason in the Log.

**GN10 - Release.** `sv-release`: the whole e2e suite, `quick_check`, the version (the next minor after the last one in
CHANGELOG), CHANGELOG highlights, the README / docs review (`docs/reports.md` parts table, `docs/features.md`,
`docs/limitations.md`), pictures of the report if they changed, `[ci]`; then give the owner the tag commands.

Ask the owner only if a check in the table cannot be made general - in Hebrew, short, with the example - and continue
with the other parts while you wait.

#### GN0 - the audit (2026-12-15)

Run: `signalviewer-cli report --auto` on `examples/gnc_end_to_end/mission_run.csv` (GNC), `examples/copter_flight.bin`
(AP; `examples/ardupilot` is this same flight - its template / live report read `copter_flight.bin`) and
`examples/sim_vs_flight` (SVF: both files, and the .bin alone). The chain's final table ("Which part is off or limited")
appears for GNC and AP; **SVF has no chain at all** (only ATT / RATE pairs: `ch.is_chain` asks for a guidance stage or a
truth with a navigation - by design, FI 6; its loops are in *Commanded vs actual*). A synthetic SITL name list was run
through `objects.detect` + `chain.plan`.

**ArduPilot SITL's truth.** Verified in ArduPilot's source (`libraries/AP_Logger/LogStructure.h`): the message is
`SIM` - `TimeUS,Roll,Pitch,Yaw,Alt,Lat,Lng,Q1..Q4` (deg, deg, deg 0-360, m, 1e-7 deg). `object_names.json` `known_groups`
already makes `SIM` / `SIM2` the truth: a SITL log reaches sixdof (attitude and position only - SIM has no velocity
or body rates), sensors (baro alt, GPS position, mag heading against SIM) and navigation **for LLA solutions only**
(POS, AHR2). **But `XKF1[n]` / `NKF1[n]` (EKF3 / EKF2 lanes: NED from `ORGN`) are detected (`pos: ned`, origin found)
and then not checked: `check_navigation` requires `pos == "lla"` (`navNoLla`).** System ID: `SIDD`
(`Time,Targ,F,Gx,Gy,Gz,Ax,Ay,Az`: the injected waveform, its frequency in Hz, the gyro in deg/s, the accelerometer) and
`SIDS` (`Ax,Mag,FSt,FSp,TFin,TC,TR,TFout`: the plan - axis, magnitude, start / stop frequency, fade-in, constant,
record, fade-out) - verified in `ArduCopter/Log.cpp`; nothing in the app reads them.

| Stage | Check | Where today | GNC | AP (copter_flight.bin) | State |
|---|---|---|---|---|---|
| Path | waypoints reached / skipped, nearest distance, time | `chain.path_check` (`held_points` of a `wp` aim object) | wp 3 passed 150 m away | - (no waypoints found: ArduPilot's `CMD` is detected as aim `command`, not `waypoint`) | partial: no order / skipped, no altitude at arrival, no time list; AP missions not read |
| Path | non-navigation commands listed | - | - | - | missing |
| Path | each leg's cross-track (truth, else navigation) | `path_check` (max, RMS per leg; track = truth > nav > receiver) | leg to wp 3 246 m off | - | done (no source said per leg) |
| Path | a circle against its centre and radius | `path_check` marks `orbit` (course turns ≥ 300°) "not judged" | 1 orbit not judged | - | missing |
| Path | the mission's own sanity (legs, height above ground, a turn sharper than the vehicle can fly) | - | - | - | missing |
| Navigation | every solution found | `objects.detect` (class words nav / ins / ekf / ahrs / est / kf / filter / fusion; known groups POS, XKF1, NKF1, AHR2) -> `plan.navigation` | ins | none (the log has only XKF3 / XKF4 innovations) | partial: `xkf`, `nkf` words only through known groups; NED solutions not checked (above) |
| Navigation | which is active, switches (lanes, resets, glitches) | - | - | - | missing |
| Navigation | each against the truth: position, velocity, attitude incl. heading, height (RMS, max, drift) | `check_navigation` (`nav_error` position spans; `velRms` / `attRms` numbers); [[navigation]] (reportparts) has the full per-axis tables | ins: 25.9 m off from 190 s; vel / att RMS | - (no truth) | partial: velocity / attitude only RMS numbers, never judged; no drift rate; no height apart |
| Navigation | against each other | `check_navigation` `vs` (RMS, max of position) | (one solution) | - | partial: numbers only, not judged, position only |
| Navigation | gyro, accelerometer against the truth (bias, scale, lag, noise) | `check_sensors`: the IMU is "rate and gaps only - what they measure is checked by the navigation's consistency" | imu 10 Hz no gaps | IMU[0] partly checked | missing (truth body rates / specific force not compared) |
| Navigation | GPS, baro, mag, airspeed against the truth (bias, scale, lag, noise) | `check_sensors` (`sensor_numbers`: bias, noise, lag by `find_lag`, rate, gaps; GPS: position RMS) | baro bias 1.99; mag bias 8.0 (off); airspeed; gps gap 4.1 s | BARO / GPS "not judged" (no truth) | partial: no scale factor; mag only as a heading leaf (MagX/Y/Z not used); no velocity of the GPS |
| Navigation | without truth: innovations, sensor consistency, spread | `navcheck` (posvel, velimu, gyroatt) per solution; `imu_track` (IMU + GPS) | posvel / velimu disagree | - | partial: innovations (XKF3 IVN/IVE/IVD, XKF4 SV/SP/SH) not read; spread of solutions not computed |
| Guidance | every command kind present | `plan` loops by kind (`chain_names.json` kinds: accel, altitude, climb, speed, course, path) | course, acc_y, alt, speed | CTUN.Alt (climb CRt not paired) | partial: position, velocity, attitude-as-guidance-output not kinds; a command with no response not listed |
| Guidance | per mode segment: active kinds, the command chain | `check_loop` per mode (`inactive` when not in control) | ctrl.roll inactive in MANUAL | - | missing (no segment × kinds table, no chain) |
| Guidance | per mode change: jump, settling, chattering, start inside its range | - | - | - | missing |
| Guidance | the acceleration loop in every segment (achieved from the truth / IMU in world frame) | only as a pair `gdn.acc_y` vs `gdn.acc_y_cmd` | acc_y RMS 0.28 | - | missing (achieved acceleration never computed) |
| Guidance | each command against its limit, share of time on it | `saturation` only for actuators / mixer | - | - | missing |
| Guidance | a moving target: range, closing speed, LOS rate, miss | `path_check` targets (miss distance only) | miss 12 m | - | partial |
| Guidance | the speed weight | `speed_weight` | per mode | - | done |
| Control | the control modes present | - (loops by layer only) | - | - | missing |
| Control | each loop in the mode it controls: tracking | `check_loop` (tracking, poor tracking per mode, steps) | roll / pitch / p / q | ATT / RATE | done |
| Control | P / I / D / FF terms, integrator wind-up | - (ArduPilot PIDR / PIDP / PIDY not read) | - | - | missing |
| Control | each switch: integrator reset, command jump; coupling (throttle against pitch) | - | - | - | missing |
| Mixer | fitted matrix, its type, residuals, saturation | `mixer_fit`, `mixer_type`, `check_mixer` | V-tail; ailerons saturated 25 % | - (RCOU without mixer inputs) | done |
| Mixer | round trip through the model's inverse | - (the model file has mass / inertia / aero / thrust, no control derivatives or geometry) | - | - | missing |
| Mixer | pseudo-inverse round trip, sign per axis, channel order, which axis is given up | - | - | - | missing |
| Across | units decided from values and name; a finding for a 57.3 / 100 / 3.6 factor between linked signals | `chain._deg`, `_att_rad` (sixdof only), `navcheck` angle unit guess, `bin_loader._unit` | - | - | partial (inside checks only; never a finding) |
| Across | frames (NED / ENU, body / world, height above home / sea level) | `objects.guess_frame`, `resolve_frames` (positions) | - | - | partial (positions only) |
| Across | angle wrapping | `chain.WRAPS` in loops (course / heading / yaw), period 360 in sensor / nav errors | - | - | done for loops / sensors; not a finding |
| Across | time base, delay between stages | `check_loop` delay per loop | delays per loop | delays | partial (no stage-to-stage delay) |
| Sweeps | a chirp / injection found; planned against done; FRF, coherence, margins | - | - | - | missing (no FRF / coherence anywhere in svcore) |

**What the audit changes in the parts.**
- GN1: also read a mission given as ArduPilot-like items (a `command` aim object holding points: `CMD.Lat/Lng/Alt`
  with a command id) generally - held points with a sequence number are waypoints; a command id without a position
  is a non-navigation item, listed. Words, not a list of ArduPilot ids.
- GN2: first make NED solutions with an origin (XKF1 / NKF1 lanes and any `nav.pos_n` + origin) checkable - converted
  to LLA from their origin; that alone gives every EKF lane of a real / SITL log the truth / each-other checks.
- GN3: the acceleration "achieved" needs a function (truth velocity derivative, else IMU rotated by the attitude minus
  gravity) - `svcore/ins.py` / `navcheck` already rotate the IMU; reuse.
- GN7: `SIDD` / `SIDS` verified; GN8 adds a SITL-like recording (SIM truth + XKF1 lanes + SIDD) since none of the
  examples has a truth in ArduPilot names or a sweep.
- SVF has no chain by design (FI 6) - GN9 covers it only as "a real log stays honest" (no chain, its loops in
  *Commanded vs actual*).

### TM - one test method for every report (owner, 2026-12-14) - AGREED, BEING BUILT

`docs/dev/SPEC_TEST_METHOD.md`, section ★ (agreed by five reviewers - academic, engineer, manager, marketing,
quality - in three rounds; the owner asked to build once they agreed): Fail only against a declared criterion
(heuristics are observations); every row criterion · measured + unit · limit · margin · source · time · rule; events
instead of echoes; validity masks; honest coverage; data quality as a gate; one opening (identity, badge + counts from
one function, how checked, top 3 events, one evidence plot); results.json, deterministic. Build TM0 -> TM8 (section 7).


**GN8b - the end-to-end chain judged by the platform's profile (owner, 2026-12-15: "look at the object icons one can add -
can the report fit itself to each platform there?").** Today: TM4 (`svcore/profiles.py`) has a profile per icon of the map
(aircraft, fixed-wing UAV, multirotor drone, missile, ship, ground vehicle + generic) - `[[profile X]]`, `--profile X`,
or the icon chosen on the map (declared: its checks can fail); guessed from names = observations. **But the chain
(`svcore/chain.py`, GN0-GN7) does not read it**: one set of defaults (rollMax 75, pitchMax 60, alpha -10…20, nz -2…6,
speedMax 350) for every vehicle. To do, in GN (before GN10): `chain.options` takes the profile's limits for the roles
it shares (roll, pitch, load → nz, alpha, climb, airspeed / speed, xtrack) - the user's thresholds still win; the
profile's `notAsked` makes those elements "not asked of a ship" (inactive, not "none"); per kind: the 6-DOF's ground
check and the ballistic end only for kinds that fly; the path's tightest turn from bank (flying) or from lateral
acceleration (ship / vehicle); the mixer's expected type (a drone: motors, quad / hexa / octo; aircraft / UAV /
missile: surfaces) - a type that is not the kind's is a doubt; the System ID sweep only where it exists. The chosen
profile is said at the top of `[[chain method]]` and in results.json. Tests: one recording judged as drone and as
aircraft gives different limits; a ship's altitude elements are inactive.

### BR1 - the report's title and page number in Word's header (owner's question, 2026-12-15) - DONE (AF3)

The signature (TR20, Settings ▸ Reports ▸ *Sign the reports*: logo, organisation, author, footer) is on every page of
the page / PDF / Word. The PDF's header also carries the report's title and *Page N*; Word's does not (logo and
organisation only, `app/reportdoc.py` ~1330). Build: Word's header with the title, its footer with a PAGE field.

### INS1 - the IMU integrated alone against the navigation solution (owner, 2026-12-14) - DONE (AF4; `[[chain imu]]` - not `[[navigation ins]]`: that part's argument is the reference's name, and the example's solution is called ins)

Owner: "is there a comparison between the INS integrated alone (pure integration) and the nav solution?". Today the chain
compares the IMU integrated **with GPS aiding** (svcore/chain.py imu_track, svcore/ins.py aid "gps") to the solution;
unaided dead reckoning exists only as a derived signal (ins, aid "none"). Build: a part (e.g. `[[navigation ins]]`) -
svcore/ins.py aid none from the solution's initial state, its drift against the solution per axis (position, velocity)
over time, plots per axis, the drift rate; in the End-to-end report's navigation stage too.

### RX - ideas from other tools' automatic reports (2026-12-14) - WAITING FOR THE OWNER

The research: `docs/dev/REPORTS_RESEARCH.md` (what each tool does, 15 proposals ranked, what Signal Viewer already has).
Recommended first round: (1) conditional sections in the report's text `[[if failed]] … [[end]]`; (2) requirement IDs and a
requirement x run coverage table (optional `id` / `source` / `link` in `checks.json`, `--junit` carries them); (3)
`report --params runs.csv` - one report per row with `{{ param.x }}`; (8) Export ▸ Archive (.zip: report, session,
template, checks, the inputs' SHA-256, version, the CLI command); (10) a CSV excerpt beside each failure. Then a
results file beside every report -> "what changed since the last report" -> an index page for a batch. Not built until
the owner chooses.

### RL - the reviews' later tasks, in parallel (owner, 2026-12-14: "continue to the follow-up tasks of the reviews in parallel sessions")

Sources: `docs/dev/review_lecturer.md` (sections 3 and 4), `docs/dev/review_student.md` (*Nice to have*), *Later - found in
the review (session D)* below, and the items the SX round left. No version change (the owner tags 1.53.0; a next
release only when he asks). Each session: small commits pushed straight to main (`git pull --rebase` first), its tests,
CHANGELOG (*Next*), a ROADMAP line under "RL" (ticked), its row below and a Log line; it messages the coordinator (A,
session_01E3xZuxB1aWkZUpaJLoeUXs) when done. A runs the whole e2e suite at the end.

| Session | Work | Files it owns | State |
|---|---|---|---|
| G | Checks and reports: lecturer 3.1 (one definition of settling / overshoot on screen, the band and the start said), 3.2 (a step command judged by plain tracking - a warning for every student), 3.6 (Hebrew PDF: check messages, bidi around file names), 3.9 (legend chips A..F - the file's name), 3.13 (the Runs-matrix dialog), 3.14 (*Found in* names only the last file), student N1 (the step's start from a median), N5 (the report's *A value* signal as a list), D-8 (the report panel's language hint), `compare` CLI reading gain / offset (`app/checks.py`), the HTML report's value-axis label, lecturer 4 "per-student feedback" recipe (docs/command-line.md) and a "lab sheet" report template | `svcore/requirements.py`, `svcore/autocheck.py`, `svcore/stepinfo.py`, `app/reportparts*.py`, `app/reportdoc*.py`, `app/checks.py`, the Checks / Report / Compare-legend components and their i18n files, `docs/command-line.md`, `docs/reports.md` | DONE 2026-12-14 - G1 one step definition (N1 median start, 3.1 band / start said, 3.2 no tracking warning on a step command, cli compare gain / offset), G2 legend chips name the file (3.9), Runs matrix example + backdrop (3.13), Found line a choice of files (3.14), G3 Hebrew requirement sentences + the several-runs title (3.6), G4 the value form starts from the signal in hand / says an unknown name (N5), the parts' language hint (D-8), G5 the HTML report's value-axis label, G6 Lab sheet ready report + per-student feedback recipe (lecturer 4). Left: 3.6's check messages of `range` limits outside the requirements part (the CLI's own lines stay English, by design) |
| A (coordinator) | Sweeps: the student's C2 leftovers (a tile "continuous · In the envelope" with no values, the status bar "Study: –", Sweeps forgets the open study on reload / *Continue* lists none, "no runs yet" after the demo's round), lecturer 3.10 (a folder table's steps say "0 scenarios · 0 parameters"), 3.11 (the smart sweep's labels, *Next round* active after it converged, "envelope 27,783" jargon), "the best is at the edge of the range - widen it", student N4 (`/api/sweeps/common` 400 on every edit of a new study); then K | the Sweeps area (as in SX) | Sweeps part DONE 2026-12-14 (Log); K after G, H, I, L |
| H | Recordings, loading, small UI: lecturer 3.7 (`missingFiles` grammar, "last workspace" after a session; the Open dialog's "Folder not found." with an empty path), 3.8 (a prefix letter + number read as a parameter), student N3 (*Copy as MATLAB code*), N6 (which file the toolbar describes with *Link time*), N7 (a Simulink label "u,y" split), a CSV `_deg` / `_m` suffix read as the unit (without renaming the signal), D-6 (messages.ts imported both ways), D-7 (one shortcut spelling), D-9 (the trail row's ellipsis) | the loaders, `files.ts`, `i18n/files.ts`, the Open dialog, the run-parameters guesser, export / copy-code, TopBar / CommandPalette / TrailRow, `messages.ts` imports | DONE 2026-12-14 - 3.7 ("1 of the work's files was not found", no "last workspace" after a session; the Open dialog starts in the nearest folder still there), 3.8 (a lone letter + number is an id), N3 (*Copy as MATLAB code*), N6 (the strip: "this file: {d} s"), N7 (already done by F - checked), the CSV unit ending (`Signal.unit`, name and id kept; shown, on axes, followed by made signals), D-6, D-7 (Ctrl+Shift+O everywhere but SweepsArea's "Ctrl Z" / "Ctrl Y" - A's file, sent to A), D-9; e2e test_rl_loading + touched files (Log) |
| I | Lab-wide install (lecturer M3): templates and settings for a whole lab - a folder per machine beside the app / an env var read before `~/.signalviewer`, read-only for students; a presenter view (bigger fonts and lines in one toggle, lecturer 4); `docs/install.md` *For a lab* | `app/prefs.py`, the templates' folder code (`routes/templates.py`), the Settings dialog and its i18n, `docs/install.md` | DONE: a lab folder (`SV_LAB_DIR`, else `lab/` beside *Signal Viewer.bat* / run.py / the exe) - its `templates/*.json` read-only with the built-in ones (a user's own of the same id wins; the CLI sees them), its `settings.json` the defaults under the user's own (only the user's file is written); Settings ▸ *Lab folder*; *Presenter view* (Settings ▸ Look, Ctrl+K: text x1.35, time plots' lines x2, nothing in the work changed); install.md *For a lab*. Left: the lab's study templates (Sweeps), structures and examples are not read from the lab folder yet; thicker lines only in time plots |
| J | Hebrew docs (D-2): README's Hebrew section (*Where it fits*, the formats table, *Documentation*), `docs/reports.he.md` brought level with `reports.md`, `docs/launcher.he.md` *A sweep wrapper on this PC* | README's Hebrew section, `docs/*.he.md` | DONE 2026-12-14 - README Hebrew: where it fits, formats, documentation; reports.he.md has the 8 sections; launcher.he.md has the sweep wrapper and the rest of the English page; mkdocs --strict green |
| L | A "homework" example (student N2): a 2nd-order step - a simulation and a noisy measurement - with its step numbers, a requirements file and a two-page report, per `sv-example` | `svcore/example_data/make_homework*`, `examples/homework/`, its entry in `EXAMPLE_SETS` / `ExampleId` / the example labels (append only), its tests | DONE - `homework` example: step_sim.mat + noisy step_measured.csv + checks.json (the model passes, the bench fails overshoot 20.2 % and settling 1.73 s), a layout on the step, a two-page report (en + he), its line: the Inspector's Step response, Compare, the report; docs/examples/homework; tests backend + e2e |
| K (A, after all) | Cleanup: D-1 unused i18n keys (every area - only after G, H, I, L are done), D-4 (`make_models.py`, `make_places_fixtures.py` on `--help`), D-5 (exports used only in their file - cosmetic, only files nobody else touches); D-3 kept (the owner's measurement tools) | - | DONE 2026-12-14 - D-1: the 7 keys with no reader anywhere removed (en + he; D's ~100 were keys whose names also appear as plain words - not provably unused, kept); D-4 done; D-5 not done (cosmetic, ~185 files, no user effect); D-3 kept; H's two (Ctrl+Z spelling, Welcome imported statically) and I's `/lab/` in .gitignore done |

Shared files (CHANGELOG, TASKS, ROADMAP, `api.ts`, `store/`, `i18n/index.ts`, `index.css`, `routes/fs.py`'s `EXAMPLE_SETS`, `Welcome.tsx`'s label maps): append only, never edit another's lines; on a conflict keep both sides; never force-push.

### SX - Sweeps explained and working (owner, 2026-12-13) - SPEC, approved 2026-12-13

How to work it and how to hand over: `docs/dev/SX_SESSION_PROMPT.md` (the same text starts every session).


**The owner's words (2026-12-13), the problems seen in Sweeps (Data · Columns · Goal · Results · Next runs):**
(1) With *Run from the app* chosen, the Goal step is cut - only half of it is seen. (2) *Fix a value (a run's row
in the table)* is unclear; *Keep only the runs where* is good. He wants changes of values by a formula: deg -> rad,
sin, cos, the mean of colA and colB... (3) A "hyper-parameter": not sure whether A or B, and for EACH the best set of
the others; like a scenario but the set is dedicated to each value - maybe *Split results by this*. (4) *Outputs per
set* (mean, min, max...) - does it work? The best-set box always says "worst case (minimize)". (5) The best set is
shown in Goal, but it is a result - Results is where it belongs. (6) Groups (All / Hold every condition / Fail /
"Filter on the axes, then Save as group") seem to do nothing - what are they for? (7) *Run from the app*: guide the
user to pick an example for EACH case and see it work, so that later he can plug in his own case; the same for each
*The next round: chosen by* option - how each button works and how to test it here. "This is the most beautiful
part of the app - it could be very impressive if it works." (8) The welcome page: recent files are on top; the
examples should maybe be in front. (9) The envelope is defined in Columns, but
the next round has its own step (Next runs) - the two places are confusing. (10) Design choices may nest to any depth
(an option under an option: `controller=PID -> filter_type=A/B -> ...`), and tables brought from outside (*I have
results*) hold them too (e.g. `kp` empty on the LQR rows) - recognised by themselves. (11) The examples must support EVERY option (each "chosen by" choice, each run mode...), with
defaults that really work, so the user can press Run and see it. (12) Support for AI agents: the API, the agents'
skills, the MCP tools - for everything of this round.

**SX0 - Audit first (no code change).** Open the app (`python run.py`, Playwright screenshots at 1280x800 and
1600x900, en and he) on `examples/run_envelope/pid.svstudy.json`, `pid_wrapper.svstudy.json`,
`examples/smart_sweep_demo/demo.svstudy.json` and the sweep examples of the welcome screen. For every item (1)-(8)
write in the SX spec in TASKS.md what really happens today and its cause in the code (file:line): which `outputAgg`
reaches the server and what it changes (`svcore/sweep/derived.py set_aggregate`, `evaluate.py`), what a group click
changes (`GroupsPanel.tsx`, `sweeps/groups.ts`, `svcore/sweep/groups.py`), what `question.split` allows today and what
AcrossView's "options" analysis (`swAcOptionsHint`) already does, why Goal is cut (`SweepsArea`, `RunPanel`,
`GoalsStep`, `sweeps.css`), which next-round engines (`lpBy_pool/near/external/manual/genetic`) work end to end.
Where the audit shows a part below is already done or needs a different fix, adjust that part in the spec and say so
in the Log. Commit the findings.

**SX0 findings (2026-12-13, audit; screenshots 1280x800 / 1600x900, en + he, on `run_envelope/pid.svstudy.json` and
`smart_sweep_demo/demo.svstudy.json`; every next-round engine pressed in the app after round 1 of the PID example):**
- (1) *Goal cut* - the cause is one old rule: `frontend/src/styles/study.css:248` `.sw-plan-goal { display: flex;
  max-width: 720px; ... }` (from before EV0d) caps the whole Goal step of a study with no table open (`PlanGoal.tsx`,
  shown by `SweepsArea.tsx:185` for *Run from the app* and for any study file before its first round) at 720 px: the
  280 px side + ~370 px for the table, whose last two columns (*At most* partly, *Optimise* wholly) are cut, at every
  window size, en and he. The Goal of an open table (`GoalsStep`) is not affected. -> SX1 (remove the cap, let the
  table scroll inside its own wrap; the e2e test of SX1).
- (2) *Fix a value* - `TableTools.tsx:69` (`swFixValue`, `sweeps/i18n.ts:351`) edits `question.cells`; it sits
  beside *Keep only the runs where* with no hint. No formula / transform entry in Table tools; `DerivedEditor` is
  reachable only from the Goal step. -> SX4 as written.
- (3) *A hyper-parameter* - `question.split` (`sweeps/split.ts:21`, `studyState.ts:369-371`) is allowed only on a
  scenario column (role `hold`): it re-asks the question for the runs of one value (`holdValues`), every set still
  judged over the other scenarios. The "options" analysis exists (TR21: `svcore/sweep/transfer.py:311` kind
  "options", `_options` :450; AcrossView OptionsBody, hint `swAcOptionsHint`): one parameter, each value's best sets
  and the price against the best; no parameters that belong to one value, no nesting, only in the Across tab.
  -> SX3 builds the tree on `_options` (one mechanism).
- (4) *Outputs per set* - **confirmed**: the goal is always judged at its worst case over the scenarios,
  `backend/svcore/sweep/evaluate.py:382` `g = _agg(p, gcol, "min" if maximize else "max")` (and each further
  objective, :419; conditions likewise through `_condition`). `outputAgg` changes only the other outputs' columns
  (:345-350). Two more faults found: (a) the study file's `aggregate: "mean"` (`svcore/study.py:62`) is honoured by
  the loop's own ranking (`svcore/sweeps_common.py:293`, :342) but **ignored by Results** (the frontend turns it into
  `outputAgg` for the goal column, `studyRoles.ts:199-202`, which the server does not read for the goal) - the loop
  and the screen can disagree on the best set; (b) `studyRoles.ts:199-202` sets `outputAgg` to one op ("max" for a
  minimised goal), and `wireQuestion` (`studyState.ts:373`) sends that one op for **every** output - so in a study
  with a goal every output is shown as its max, whatever the select says. The label `swGoalLabelMin/Max`
  (`sweeps/i18n.ts:533`) is right about the goal. -> SX5 (judge-by on the goal; the study's `aggregate` mapped to it;
  the per-output op fixed).
- (5) *The best set in Goal* - `BestSet` is rendered in both `GoalsStep.tsx:85` and `ResultsSide.tsx:41`.
  -> SX6 as written.
- (6) *Groups* - **confirmed**: a click sets `view.activeGroup` (`GroupsPanel.tsx:67`, :79) and nothing but
  GroupsPanel's own menu (∪ ∩ ∖ with the active group, :44) reads it. What groups do today: colour chips in
  `SetsTable`, a per-pane group in `Desk`, the eye (hidden in every plot and the table, `view.ts`), the report part.
  So they do something, but the click - the obvious action - does nothing visible. -> SX7 as written (no question
  to the owner needed: groups are used; the click must show its runs).
- (7) *Run from the app, each engine* (pressed in the app, the PID example, after its round 1): *the envelope's next
  part* (pool), *near the best*, *genetic* - **work** end to end. *My optimizer* - **fails**: the command field is
  empty (the `python my_optimizer.py {{state}} {{out}}` seen is only a placeholder, `NextChoice.tsx:51`), the loop
  shows "stopped by an error" with **no reason on screen**. *A new envelope by hand* - works only when an envelope
  is typed into the prompt (`LoopSection.tsx:37`); empty -> an error toast; the envelope is edited in a prompt, not
  in the step. Also: **every** example study opens with *Round N cannot run yet - Missing: a range for each
  parameter* in Next runs (`setup.ts:390` `readiness` reads `search.params.<p>.min/max/values`, while the examples
  keep only the typed `text`, `pid.svstudy.json` `search.params.Kp.text`), although the guide's *Send round 1* and
  *Next round* run; and three counts of round 1 disagree on the same screen (the guide: 60 runs = `start.pick` spread
  20 x 3; the Map tab: "27 sets x 3 scenarios = 81 runs" = `start.grid` 3; Columns: 38,496 in the envelope).
  -> SX2 (readiness from the typed envelope; one count of round 1) and SX8 / SX9 (my optimizer defaults to the
  bundled `my_optimizer.py`; the loop's error said on screen).
- (8) *The welcome page* - `Welcome.tsx:151` puts recent files and sessions first (D11, "a returning user's first
  need"), the examples line (`FEATURED`, :175-185) below. -> SX11 as written.
- *Where the envelope is edited today*: the space in Columns (`PlanColumns.tsx`, *To run (the envelope)*); round 1's
  pick in Next runs (`RunPanel` / `start.pick`), the later rounds' engine in `NextChoice.tsx`, a hand envelope only
  in a prompt when the round is sent (`LoopSection.tsx:37-46`). -> SX2 as written.
- No part found already done; SX7 needs no question (above).

**Handover notes, session 1 (2026-12-13, after SX2) - half-known, for the next session:**
- SX3, a plan read from the code (not built): `transfer._Value(table, q, column, value, combo)` already evaluates the
  question on the runs of one value (or a combo of several columns) - a leaf branch is a `_Value` over the path's
  columns, with the parameters owned by OTHER branches set to role "ignore" in its question (they are NaN / "-" on its
  rows). A new `svcore/sweep/options.py` can walk the tree (one option column per level; several at one level taken in
  order, nested), make a `_Value` per leaf, and pick each level's best child; the "closest set when none holds" of
  `transfer._options` (:466-476) moved into a helper both use (one mechanism). Recognition: a column P "belongs under"
  option X when, for each value v of X, P is all-empty on X==v rows or has values there, with at least one of each;
  X a fully filled column with 2..~12 values; recurse within X==v on the columns owned by v (this finds
  `filter_type` under PID, then `fa` under A). Proposed in Columns (the table's RolesStep and the study's PlanColumns,
  one editor component), stored as `question.options` (a table alone) / a top-level `options` in the study file
  (studyRoles.ts maps it; schema). An option column keeps role `param` internally (sets differ by it) and is shown as
  *Option (compare)*. The pool / round 1 / every engine per branch is the Next-runs part - ask the owner first.
- SX8: *my optimizer* from the app - `setNext` (setup.ts) does write the default command
  `python my_optimizer.py {{state}} {{out}}` when it is chosen, so the failure seen in the audit is elsewhere (the
  command runs in the round's folder: `my_optimizer.py` is not there, and/or `python` is not the app's own Python);
  and the loop's error reason is not shown on screen (only "stopped by an error"). Reproduce with
  /tmp-like copy of the PID example: round 1, then *my optimizer*, *Next round*.

**SX1 - Goal never cut.** Every step must be fully reachable (scroll inside the step, never clipped) in all three
paths (Continue / I have results / Run from the app), at 1280x800 and wider, en and he, with the side panels open
and closed. An e2e test: for each path, every step's last control is scrolled into view and is clickable.

**SX2 - The space and the round, each in its own place.** Columns defines **the space**: every value that may be
run (the envelope as typed, `Kd: 1:1:15, 18`) - the question, written once. Next runs defines **this round**: round 1
(all the space / the first N / a sample that keeps the corners) and every later round by its engine; *a new envelope
by hand* is an editor inside Next runs, filled from the space, that narrows ranges or adds values between existing
ones. Next runs shows a compact read-only summary of the space ("edit in Columns"); Columns shows one line "the next
round is chosen in Next runs ->". A round that asks for a value outside the space asks "widen the space?" - the two
never disagree. Move what today sits in the wrong step (keep the saved fields; only the screens move). e2e: define a
space, run round 1, hand-edit round 2 in Next runs, see Columns unchanged unless widened.

**SX3 - Design choices, nested to any depth (the "hyper-parameter").** A third kind of input, beside *parameter*
(I choose; the best combination is searched) and *scenario* (the world chooses; every value must hold): **Option**
(I choose, but only after seeing each value at its own best tuning).
- *Model.* A tree in the study file (new optional block, `study.schema.json` updated): an option column; for each of
  its values, the parameters that exist only under it, and further options under it, to any depth
  (`controller: PID {kp, kd, filter_type: A {fa}, B {fb1, fb2}}, LQR {q, r}`). Parameters not under any value are
  shared. A run's *branch* is its path in the tree (`controller=PID / filter_type=B`). A parameter outside its branch
  is "not applicable" - never a missing result, never a failure.
- *Columns.* The role *Option (compare)* on a column; under each of its values, pick the parameters (and options)
  that belong to it - an indented tree editor, en + he / RTL. The envelope is typed per branch.
- *Recognised in tables from outside (I have results).* A column that is empty / NaN / "-" exactly on the rows where
  another column has certain values is proposed as belonging under those values (`kp` empty where
  `controller=LQR` -> kp under PID). The proposal is shown in Columns to accept or change; nested levels found the
  same way, recursively. Backend: `svcore/sweep/columns.py` / `shape.py`; tests with a 2-level fixture.
- *Analysis.* The best set is chosen within each leaf branch (every scenario still has to hold), then each option
  level picks its best child: Results shows the tree - each node its best set, goal value, margins, the price against
  its siblings, "no set holds" with the closest one; folding to any level. Build on `question.split` and AcrossView's
  options view (one mechanism); *Split results by this* keeps meaning "per value of a scenario" and the screen says
  which is which.
- *Next runs.* Every engine runs per leaf branch (its own space, its own best) and the round is their union; a branch
  can be stopped ("drop LQR") by hand or by a rule (its best is worse than another's by more than X % for N rounds).
- Old studies have no tree = one branch = today's behaviour. **Ask** the owner with a screenshot of the tree editor
  and the Results tree before building the Next-runs part.

**SX4 - Changing values: formulas first, a cell correction last.**
- *Table tools* gets a clear first entry: **New column from a formula** (the existing per-run `DerivedEditor`,
  reachable from Table tools and from a column's menu - one mechanism, two entry points), with ready one-click
  transforms on a chosen column: x factor, + offset, deg -> rad, rad -> deg, abs, sin, cos, wrap to ±180 / ±π,
  and "mean / min / max / sum of several columns" (pick columns -> formula filled in). Each makes a new column
  (the raw column is never overwritten; it can be hidden), named `<col>_rad` etc., editable after.
- New row functions in the ONE whitelist (`svcore/formula.py ROW_FUNCTIONS` + `svcore/sweep/derived.py`): `deg2rad`,
  `rad2deg`, `hypot`, `wrap180`, `wrappi`, n-ary `mean(a, b, ...)`, `sum(...)`, n-ary `min`/`max` (today pairwise),
  `pow`. Backend tests for each (NaN handling, text columns -> clear error).
- *Fix a value* becomes **Correct one cell (a typo or a bad result)**, folded last, with a hint saying when to use
  it ("one run wrote a wrong number; the file stays as it is, the study remembers the correction"). Saved `cells`
  keep working.
- Other modifications worth having (build the cheap ones, list the rest in the spec's *Later*): unit change of a
  column (scale + unit label together), drop/keep rows (exists), bins (exists).

**SX5 - How a set is judged, honestly.** Today the goal and the conditions are judged at their worst case over the
scenarios, whatever *Outputs per set* says; the label is right but the control misleads. Make it explicit and
choosable per goal: **Judge each set by: worst case (default, today) / mean / median / p90 / best case** (a new
optional field on the goal; default = worst = old files unchanged), and per condition *must hold in: every scenario
(today) / at least N % of the runs*. *Outputs per set* is renamed **Other outputs shown per set as** and moved next
to the sets table it affects. The best-set label shows the real choice ("energy_wh · mean over scenarios
(minimize)"). Server: `evaluate.py` / `decision.py`; robust mode keeps working with each choice. Tests: the same
table ranked by worst vs mean gives different best sets (a fixture made so).

**SX6 - The best set lives in Results.** Results opens with the best-set card (what holds, the best, its margins,
*Run near it* / *Export*), then the sets table and the views. Goal keeps only a one-line live answer ("42 of 360
sets hold · best energy_wh = 50.99 -> Results") as a link. Nothing is shown twice in full.

**SX7 - Groups that do something, or out of the way.** After the audit: a group is a named set of runs. Make each
action visible: a click on a group highlights its runs in every view and shows its count and statistics next to
*All*; *Compare two groups* (pick two: their outputs side by side, the difference); *Keep only this group* / *Exclude
it* (through the server's `select.py`, the whole table); export it. *Save as group* is disabled with a tooltip until
a brush exists, and a short how-to with a picture appears the first time. If the audit finds groups add nothing the
rest does not, **ask** the owner whether to fold them into the views' context menu instead.

**SX8 - Run from the app: a guided example for every case, working with its defaults.**
- *Press Run and it works - on every machine, the installed packages included.* The example model is built into the
  app (`signalviewer-cli study demo-sim`, already there; extend it: the PID model with scenarios, the option tree of
  SX3, a run that fails on purpose, a run that writes many rows), so the default command needs no Python, no script and
  no setup of the user's; the results folder defaults to a fresh folder under the study's own folder. Every field of
  Run settings and Next runs has a default with which the example runs to its end; the user only presses
  **Run the round** (and *Next round* / *Run until done*). The same example also opens with its source script
  (`examples/run_envelope/*.py`) to show what "your own program" looks like.
- *One example, every option.* The example study is not tied to one engine: switching *The next round: chosen by*
  (the envelope's next part / near the best / genetic / my optimizer / a new envelope by hand), the run mode (one at
  a time / N in parallel / a wrapper for the whole round / one `envelope.json`), how results are merged (the app /
  the wrapper / a merge program) or the stop condition, and pressing Run, must work for each choice with its defaults
  (*my optimizer* defaults to the bundled `my_optimizer.py` run by the app itself; Optuna only when installed - said
  on screen otherwise). An e2e test walks the matrix: each engine x each run mode, to the end state (the rounds done,
  the best set shown) - kept short (a tiny envelope, two rounds).
- In *Run from the app*, a **Try it with an example**
chooser (and the same cards under Help -> Examples, Sweeps). Each case is a tiny, deterministic, offline Python
model (seconds per round; built from `examples/run_envelope/` and `examples/smart_sweep_demo/`, generated as
`sv-example` says) that fills the study - envelope, command, results folder, goal - and opens a short **checklist**
beside it: what to press, what you should see, what it shows about this case, and "now put your own program here"
(which field to change). The cases:
- one program per run, one at a time; N in parallel; a wrapper that gets the whole round; the round as one
  `envelope.json`;
- results: one row per file / many rows per file / files of any name; merged by the app / by the wrapper / by a merge
  program of yours; the results folder emptied first;
- the next round chosen by: the envelope's next part, near the best, genetic, my optimizer (`my_optimizer.py`,
  `optuna_optimizer.py` when installed - otherwise said), a new envelope by hand; each with its stop condition
  (rounds, no better for N rounds, a goal value reached), and a failing run (to show how failures are shown).
- design choices: a 2-level option tree (`controller: PID / LQR`, `filter_type: A / B` under PID) run from the
  app round after round, and the same as a ready table with empty cells for *I have results* (recognised by itself).
Each case has an e2e test that runs it to its end state (the rounds done, the best set shown). The checklist steps are
in en + he. **Ask** the owner with screenshots after the first two cases, before building the rest.

**SX9 - Each button explains itself.** In Next runs and Run settings every choice has a one-line hint of what it
does and a "Try it" link that opens the matching SX8 case. `demoGuide.ts` is reused, not duplicated.

**SX10 - AI agents: everything of this round, also for agents.** Per AG (`docs/dev/SPEC_AGENTS.md`, CLAUDE.md
"Skills"): every new ability is a CLI command or flag (and so an MCP tool at once - `signalviewer/mcp.py` is made from
the CLI's parser), with the one JSON contract: derived columns and the new row functions (SX4); *judge each set by*
(SX5); the option tree - define it, recognise it in a table, the best per branch (SX3); groups (SX7); the space vs the
round, every next-round engine and run mode, stop conditions, `run-until-done` headless (SX2, SX8); the examples by
name (`signalviewer-cli study example <name> --out dir`, then run it). The skill `signalviewer-sweeps` updated (steps,
*Try it* lines that run the built-in example end to end); `tests/test_agent_skills.py` green; `docs/agents.md` and
`docs/command-line.md` updated. An agent can do the whole loop the user does: open an example, change the engine, run
rounds, read the best set and the options tree as JSON.

**SX11 - The welcome page.** Examples in front: the three Sweeps paths and an examples gallery (filtered by area:
flight logs, signals, messages, Sweeps, reports) take the main space; recent files become a compact list (5, "more")
at the side / below. Screenshot both themes and he; **ask** the owner with the screenshot before pushing.
Update `tools/make_readme_media.py` scenes that show the welcome page.

**SX12 - Release.** The whole e2e suite once, `[ci]` on the last commit, then `sv-release`: the next minor version in
the five files, CHANGELOG with highlights, README / docs review (features, limitations, the Sweeps pages, Hebrew
section), the pictures of Sweeps and the welcome page refreshed. The owner tags.


**Handing over to a new session (owner: "if the context starts to be large start a new session")
Hand over at a clean point - a part finished, committed, pushed, its checks run - when ANY holds: the conversation was
summarised once; three parts finished in this session; details you need are lost. Never mid-part.
1. Everything committed and pushed to main.
2. TASKS.md: the SX row says which parts are done, which is next, anything half-known (a decision, a flaky test, a
   place in the code); a Log line "handover after SXn". Commit, push.
3. `create_session` (claude-code-remote): `source_url` this repository, `title` "SX round - from SX<next>", `prompt` =
   the whole text of `docs/dev/SX_SESSION_PROMPT.md` below the line, unchanged. No model / effort unless the owner asked.
4. Tell the owner in one short Hebrew message what finished, the new session's link, and that this one stops. Stop.
If `create_session` fails: steps 1-2, give the owner this prompt to paste, stop.
The session that finishes SX12 ends the round with a short Hebrew summary: what changed, how to see it, and his
commands to tag the version.

### EV - Sweeps put in order, and an envelope run from the app round after round (owner, 2026-12-12) - SPEC, approved; BUILT 2026-12-13 (EV0a-EV9; kept here until the owner tags v1.52.0)

**How to work this spec.** Everything, through the release: EV0a ... EV0g, EV1 ... EV8, then EV9 (version 1.52.0
prepared - the owner tags). One part at a time, in that order (EV0 first: it moves the screens the rest builds on).
Each part: read every caller first (CLAUDE.md "Before changing anything"), build, its tests, the e2e files it
touches, CHANGELOG (Next), ROADMAP (tick), this file (Current state, the part's Status, a Log line), small commits,
**pushed to main at once** (owner, 2026-12-12: "straight to main"; skill `sv-flow`); fix forward. The whole e2e
suite once, before EV9. Stop and ask the owner (in Hebrew) only where this spec says *ask*, and wait for him.

**Handing over to a new session (owner, 2026-12-12: the session moves itself on when its context fills).** The
round is longer than one session's context. A session hands over at a clean point - a part finished, committed,
pushed and its checks run - when ANY of these holds: its conversation has been summarised once (a summary of
earlier work appears in it); it has finished three parts since it started; it notices it no longer remembers
details it needs. Never mid-part. To hand over:
1. Everything committed and pushed to main; nothing left only in the container (screenshots, scratch files are
   not needed - what matters is in git).
2. `TASKS.md` "Current state": the EV row says exactly which parts are done, which is next and anything half-known
   the next session must know (a decision taken, a test that is flaky, a place in the code); a Log line "handover
   to a new session after EVx". Commit, push.
3. Start the next session with the tool `create_session` (claude-code-remote): `source_url` this repository,
   `title` "EV round - from EV<next>", `prompt` = the whole text of `docs/dev/EV_SESSION_PROMPT.md` unchanged (it
   tells the new session to continue from where TASKS.md says). No `model` or `effort` unless the owner asked.
4. Tell the owner in one short Hebrew message: what was finished, the new session's link / id, and that this one
   stops. Then STOP: do no more work here, so two sessions never edit main at once.
If `create_session` is not available or fails: do steps 1-2, then give the owner the prompt to paste, and stop.
**Another agent edits main too (owner, 2026-12-12):** fetch and `pull --rebase` before every commit and push, read what
came in, re-run the checks it touches; tell the next session so (it is in Current state).
The last session (after EV9) hands over to nobody: it ends with the summary for the owner.

**The sketch the owner looked at** (private to him): https://claude.ai/artifact/S23HhT8jco4LZPFdaqc2ob - drawn over
the real screens of 2026-12-12; dashed = new, the rest = today. It is a guide for placement, not pixels: the app's
own components, CSS variables and both themes, en + he / RTL, as always (skill `sv-ui`).

**The owner's goal, in his words (2026-12-12).** Define the problem (from nothing, a template, or a table you have);
the envelope MATLAB-style (`Kd: 1:1:15, 18`, `Kp: 1, 2`, `Ki: 1:0.01:5`, `wind: 0, 5, 10`); run an exe per run (one
at a time or N in parallel) or a wrapper that gets the whole round (also as ONE `envelope.json`); the runs write
result files of any name (`statistics_1.csv`, `statistics_2.csv`, one row or many; columns like
`Kp,Ki,Kd,wind,overshoot,settling_time,motor_sat,energy,phase_margin,run_id`) into a results folder (emptied first,
on request); the files merged into one table (by the app, the wrapper, or a merge program of his); then the next
round - the next part of the envelope, near the best, genetic, an outside optimizer, or a new envelope by hand -
until a stop condition; later the study reopens with every round, or the table opens alone.

**Decisions (owner, 2026-12-12).** (1) The welcome screen = Continue / I have results / Run from the app. (2) A
folder of recordings is a source inside *I have results*, recognised by itself. (3) ONE engine proposes the next
sets (today there are two). (4) Constraints and goal can be given before round 1. (5) The genetic algorithm built
in AND an outside optimizer. (6) The five steps Data · Columns · Goal · Results · Next runs serve all three paths;
with no data yet a step is empty, not hidden; the envelope is defined in **Columns**; constraints and optimisation
in **Goal**; everything about running in **Next runs**. (7) Rounds are not tables of their own: one table per
system with a `round` column; the rounds are listed in Next runs and filter / colour Data and Results. (8) Every
tool of today stays where it is (the parallel plot in Data and Results, the roles grid, the Goal table, Charts,
Decide, groups, Keep / Exclude, exports, the map in Next runs).

**Correction (owner, 2026-12-12, during EV0c: "Data and Columns sound almost the same? Why send a run from Columns -
we have not chosen the goal yet? And how do they differ once there is data?").** Agreed and built in EV0c:
- *Data* = what happened (the tables, the rounds, their rows); with no runs it says so. *Columns* = what each column
  means (its role) and, for the inputs, the envelope - ONE grid in both modes: before any data it is the study's
  definition (PlanColumns); with a table it is the table's roles grid plus a *To run (the envelope)* column beside the
  values in the data (widening it asks for more runs).
- The order is the steps' order: Columns (what) -> Goal (what is good) -> Next runs (how to run + send). How to run
  (*Run settings*, folded) and *Send round 1* are Next runs' already (EV0e's first half done early); SetupView is gone.

**What exists (do not build twice).** Backend: `svcore/study.py` (the study file, dataclasses, unknown keys kept),
`svcore/launcher.py` (params files from a template, `submit` per run / per round, local pool `local_workers`,
wrapper `run_as`, `results.glob`, `status`, `_collect` -> `round_<k>/collected_<table>.csv`), `svcore/loop.py`
(propose -> submit -> wait -> measure, `run_until`, `converged` = best unchanged 2 rounds, `loop_progress.json`,
`start_round` = `start.grid` x `start.scenarios`), `svcore/sweeps_next.py` (W15: `Space`, `grid`, refine / boundary
/ gap, `run_id`, `write_round`, `mark_done`), `svcore/sweep/analysis.py` `suggest` (the table's Suggested runs:
edge / best / disagree / gaps / missing / robust), `svcore/sweeps_common.py` (`load_tables`, `rank`),
`app/routes/sweeps_farm.py` (submit, status, loop, demo), `app/routes/sweep*.py`, CLI `signalviewer/study.py`
(rank, next, status, submit, wait, loop, demo, wrap). Frontend: `components/sweeps/SweepsArea.tsx` (`SweepsWelcome`),
`NewStudy.tsx`, `SetupView.tsx` (Send runs), `RolesStep.tsx`, `GoalsStep.tsx`, `CenterTabs.tsx`, `NextStep.tsx`,
`NextRunsView.tsx`, `RunPanel.tsx`, `LoopSection.tsx`, `Navigator.tsx`, `sweeps/flow.ts` (the five steps),
`sweeps/setup.ts` (`parseValues` MATLAB ranges, `readiness`, `setParam`, `setRun`, `autoTemplate`),
`sweeps/fileMenu.ts`, `sweeps/studyStore.ts`, `sweeps/studyTypes.ts`. Examples: `examples/smart_sweep_demo`
(sim.py, sweep_wrapper.py, demo + drones studies). Tests: backend `test_launcher*.py`, `test_loop.py`,
`test_study_start.py`, `test_study_contract.py` (fixtures `tests/fixtures/sweeps/`), `test_sweeps_next.py`,
`test_sweep_wrapper.py`, `test_demo.py`; e2e `test_sweeps_flow.py`, `test_study_loop.py`, `test_study_demo.py`,
`test_study_common.py`, `test_sweeps_workspace.py`; Vitest `setup.test.ts`, `flow.test.ts`, `studyFile.test.ts`.

**Backward compatibility (every part).** Every new study-file field is optional; a study without it behaves exactly
as today (`start.grid` -> today's start grid; no `next.strategy` -> today's proposals; no `results.dir` ->
`results.glob`; no `merge` -> the app; no `clean` -> never). Old `.svsweep` / `.svstudy.json` / sessions open.
`docs/dev/study.schema.json`, `studyTypes.ts`, the dataclasses and the contract fixtures change together. The demo
and the drones study keep working (`test_study_demo`, `test_demo`, `test_report_demo_example`).

**New optional fields of the study file** (names may be refined while building; then update this list):
`search.params[p].text` (the values as typed), `search.params[p].link` (a group name: linked parameters move
together), `start.pick` and each round's pick `{how: all|first|spread|where, n, where}`, `next.strategy`
(`pool|near|genetic|external|manual`), `next.ga {population, mutation, crossover, elite, seed}`,
`next.external {command, snap}`, `next.stop {max_rounds, max_runs, converge_rounds, converge_pct, target, hours}`,
`launcher.status.run_timeout_s`, `launcher.on_fail {retries, then: continue|stop}`, `launcher.workdir
{per_run, keep}`, `launcher.results {dir, pattern, clean: ask|always|never, match_tol}`, `launcher.merge {by:
app|file|command, file, command}`; per round in `history[k]`: `strategy`, `pick`, `envelope` (a manual round).

---

#### EV0 - Sweeps put in order (the screens; little new behaviour)
- **EV0a Welcome.** `SweepsWelcome` becomes three columns: *Continue* (last studies + *Open a saved study…*, any
  kind) · *I have results* (*Open a file or a folder…*: a table, a folder with a file per run, or a folder of
  recordings - recognised by itself: CSV-like files with one row each = runs; recordings by the loaders = the
  folder summary of today's `fromFolder`; ask the user only when it cannot tell; the sample table folded under
  *What a table looks like*; one *Examples ▾*) · *Run from the app* (*Start from nothing*, *From a template ▾*
  (EV8), *Examples ▾* with the demo). Title: "Many runs: analyse them, or run them". File ▾ *New study…* opens this
  screen; `NewStudy.tsx` and the `"new"` part go (its tests move to the welcome). e2e: test_sweeps_flow (the
  welcome buttons), test_study_* that click *Start from nothing* / *I have results*.
- **EV0b The five steps for every path.** `sweeps/flow.ts`: a study with no data yet can open Columns, Goal and
  Next runs (a "planned" table: the study's first table with its columns from the study - roles, envelope - and no
  rows); Data and Results show an empty state that says what to do next. Recordings: steps named Measures / Limits,
  Next runs off (FR5, as today). The step bar's lines say the state (e.g. "envelope 14,436", "after round 1").
- **EV0c Columns holds the definition.** `RolesStep` gains, for a study run from the app: the columns of a table
  that does not exist yet (+ column, *Paste a header line…* - roles guessed by today's guesser), and two columns
  *To run (the envelope)* (the text as typed, `parseValues`) and *Count*; tiles *In the envelope* and *Not run yet*;
  side: *Linked parameters*, *Conditions on the inputs* (today's `search.constraints`). For a table you have, the
  envelope starts as the values in the data; widening it is how more runs are asked for. Everything Send runs
  (`SetupView` sections 1-2) does today moves here; the stored fields stay (`search`, `shared`, `start.scenarios`,
  `roles`).
- **EV0d Goal before data.** `GoalsStep` works with no rows: ranges show "no runs yet" (parameters: the envelope's
  range); the limits and Optimize are stored in the study's table (`constraints`, `objective`) as today. The
  study's goal and the open table's Goal are one (C11 link) - one place to edit. `LoopGoal` in Next runs goes.
- **EV0e Next runs holds the running.** Side: *The next round* (EV1 / EV5 fill it; for now today's Suggested runs
  and NextRound / LoopSection merged into one card), *Run settings* folded (today's *How to run* from `SetupView`
  section 3: this PC / wrapper / farm, command, workers). Middle tabs: *Rounds* (one row per round: chosen by,
  sent, back, failed, best; its runs / report / open alone; the convergence chart), *This round's runs* (EV4),
  *Map* (today's map; marks the next round's sets). `SetupView.tsx` goes when nothing is left in it; *Send round
  1* is the Next round button of round 1.
- **EV0f One table per system, a `round` column.** `_collect` writes `round` (and the study table's paths already
  read every round's file): the navigator lists the study's tables, not a row per round (`Navigator.tsx`); Data
  and Results get *Round: All ▾* (a filter); the parallel plot *Colour by: round*. Older studies whose files lack
  the column: the round from the file's folder (`round_<k>`).
- **EV0g One engine for the next sets.** Today: `svcore/sweep/analysis.py suggest` (a table: edge / best /
  disagree / gaps / missing / robust, budget, focus, shares) and `svcore/sweeps_next.py` (a study: refine /
  boundary / gap, used by the loop). Read both; keep one (expected: the table's kinds, the richer and the one users
  see, run over the study's rank; W15's multi-system expansion and `run_id`s kept) - its module named for what it
  does; both entry points (Suggested runs, the loop) call it. The demo must still converge within its tolerance
  (`test_demo`, `test_study_demo`). Remove the other code; keep the old CLI / API shapes working (`study next`,
  `/api/sweeps/next-runs`, `/api/sweep/suggest`).
- Checks: Vitest (flow, setup), the e2e files above + `test_sweeps_workspace.py` (old workspaces open);
  pictures: scenes that show Sweeps (`tools/make_readme_media.py`) refreshed at the release, not now.

#### EV1 - the envelope is a pool; each round takes part of it
- `svcore/run_pool.py` (not `svcore/envelope.py` - that is one signal's Monte-Carlo envelope): the pool = each
  parameter's fine values (a list, `start:step:end`, or both) x the scenarios, **linked** parameters moving together
  (equal counts required, said otherwise), filtered by the conditions on the inputs; never materialised
  (mixed-radix index <-> combination; 10^9 is fine); a range with no step is *continuous* - no count, only spread
  or a strategy samples it (said on screen). `count`, `remaining` (minus every set proposed in any round),
  `pick(how, n, where)`: all · first n · spread n (Halton over the index space snapped to the grid, duplicates
  skipped, deterministic) · where (an expression over the inputs, chunked, capped at 5 M checked - said when
  capped).
- `loop.start_round` takes `start.pick` when given (else today's `start.grid`). `POST /api/sweeps/pool` (counts,
  remaining, per parameter, a preview); the page never enumerates. CLI `study pool [--pick first --n 100]`.
- UI: Columns' *Count* / tiles live; Next runs: *Take [n] · first / spread / where* -> "Round 1: 200 of 14,436
  runs"; a warning above 10,000 runs in one round. Tests: pytest (index <-> combination, linked, conditions,
  remaining, pick kinds, continuous), Vitest (counts), e2e (count shown, round 1 sent with *first 20*).

#### EV2 - how a run is started
- *One at a time* / *In parallel: N* (default cores - 1; stored as `local_workers`, 1 = one at a time); a time limit
  per run (`run_timeout_s`: the process is stopped, the run failed, the log says so); *If a run fails*: retry N
  times, then go on / stop the round; *a work folder per run* (keep / delete) for programs that write beside
  themselves.
- *Stop now* (running processes terminated, the rest not started) beside *Stop after this round*: the local pool
  runs external commands as `subprocess.Popen` from threads with a registry to terminate; the in-process
  `study_cli` jobs keep their process pool.
- Placeholders: `{{results_file}}` (the exact file a run must write - optional; when used, matching is by path),
  `{{results_dir}}`, `{{envelope}}`; the auto template (`autoTemplate`) adds `"out"` = the results file and
  `"out_dir"`. `envelope.json` in every round folder: `{study, round, table, round_dir, results_dir, envelope (the
  texts), scenarios, links, pick, runs: [{run_id, ...values, params_file, results_file}]}`. `sweep_wrapper.py
  --envelope envelope.json` (runs `runs`; `--expand` expands the texts itself). pytest: timeout, retries, stop now,
  envelope.json shape, the wrapper.

#### EV3 - the results folder and matching
- *Where the runs write*: a folder (default `round_<k>/results`) and a pattern (`*.csv`); any file names; one row or
  many per file. *Empty it before the round*: ask (default for new studies) / always / never - asked with the path
  and the number of files; only a folder inside the study's folder, never the study's folder or one holding the
  study file (refused with what to change). `POST /api/sweeps/launcher/clean-preview`; `submit` takes `clean`.
- A row -> its run: `{{results_file}}` path -> run_id in the file name -> a `run_id` column -> the inputs within
  `match_tol` (relative, default 1e-6; today exact 1e-9). Rows that match no run are kept (`matched = 0`) and
  counted. Old `results.glob` studies unchanged. pytest on the owner's shape: `statistics_1.csv`,
  `statistics_2.csv`, one merged file, rounded inputs, a run_id of the program's own.

#### EV4 - merge, then a check of the round, live
- *Merge*: the app (every file of the folder) / *the wrapper's file* (one path) / *my program* (a command with
  `{{results_dir}}` `{{out}}` `{{round_dir}}`, no shell; its output is the table). The result is always
  `round_<k>/collected_<table>.csv` with `round` (EV0f).
- `round_<k>/round_report.json`: sent, back, missing, failed (exit code / time limit), rows not matched, duplicate
  rows, outputs expected (Columns) but missing. Next runs ▸ *This round's runs*: a row per run with its state
  (queued / running / done / failed / timed out), its time, its log; *Re-run failed*; *Merge again* (after files
  fixed by hand); the counts line. CLI `study merge [--round k]`. The loop stops with the report when nothing came
  back. Tests: pytest per merge kind + the report; e2e the live table.

#### EV5 - the next round: how it is chosen, when to stop
- *Chosen by*: the next part of the envelope (pool + pick) · near the best (EV0g's engine and its kinds) · genetic
  (EV6) · my optimizer · a new envelope by hand (a dialog: the text, pick, count; kept in the round's record). A
  one-line hint per choice, by budget ("under ~200 runs: near the best; many: genetic").
- *My optimizer*, ask / tell (the shape Optuna and others use): the app writes `{{state}}` (JSON: the envelope,
  every run so far with inputs, outputs, holds, score; the conditions, the goal, how many wanted, what was tried)
  and runs the command; it writes `{{out}}` (CSV or JSON of sets); the app snaps them to the envelope unless
  `snap: false` (owner, 2026-12-12: snap by default), drops what was tried, expands to the scenarios. Examples:
  `examples/run_envelope/my_optimizer.py` (plain Python) and `optuna_optimizer.py` (needs Optuna installed by the
  user - never a dependency of the app).
- *Stop when* (the first that holds): rounds, total runs, better than x % in N rounds, a target (the goal's value
  with every condition held), the envelope used up, hours. `loop.run_until` reads `next.stop`; the progress says
  which stopped it (`state`: converged / target / max_rounds / max_runs / exhausted / time / stopped / error).
  *Until converged* -> *Run until a stop condition*. Old studies: today's rule (2 rounds, 12 rounds max).
- Tests: pytest per strategy and stop rule; e2e: a round by hand, a stop by rounds.

#### EV6 - the genetic algorithm (built in, numpy only)
- Genes = value indices on the envelope's grid (every child is a value of the envelope); population = the round's
  size; tournament selection - sets that hold, by score, before sets that fail, by how far they fail (the ranking's
  `failed.by`); uniform crossover; mutation of 1-2 steps; elite kept; children already tried replaced; seeded (the
  same study gives the same rounds). Several systems: genes = the shared parameters, each child expanded to every
  table's scenarios. Settings in Next runs (population, mutation, elite, seed). pytest: finds the optimum of a known
  function on a grid in few rounds; deterministic; respects the conditions.

#### EV7 - templates and the example
- `examples/run_envelope/` (skill `sv-example`; generator in `svcore/example_data`): `pid_run.py` (stands in for
  the owner's exe: reads one JSON, writes `statistics_<n>.csv` with exactly
  `Kp,Ki,Kd,wind,overshoot,settling_time,motor_sat,energy,phase_margin,run_id`), the wrapper way
  (`sweep_wrapper.py --envelope`), `merge_example.py`, the two optimizers (EV5), `pid.svstudy.json` (the envelope
  above, `overshoot < 5`, `phase_margin > 45`, min `energy`). In Help ▸ Examples and the welcome's *Examples ▾*.
- *From a template ▾* (the examples' studies + the user's own) and File ▾ *Save the study as a template* (the study
  without history / workspace, in `~/.signalviewer/study_templates`; distinct from today's table templates -
  keep both names clear).

#### EV8 - the whole flow checked; docs
- e2e `tests/e2e/test_study_envelope.py`: welcome ▸ Start from nothing ▸ Columns: paste the header line, the
  envelope as text, link Kp / Ki ▸ 14,436 shown ▸ Goal: the two limits and min energy ▸ Next runs: first 20, in
  parallel 3, folder emptied (asked) ▸ statistics files merged ▸ the round's report and live table ▸ round 2
  genetic ▸ stop at 3 rounds ▸ reopen the study: one table with `round`, the Rounds list, the parallel plot by round
  ▸ open `collected_T1.csv` alone. A "needle" check: a run with an extreme output is drawn (CLAUDE.md).
- Docs: `docs/launcher.md` (+ `.he.md`), `docs/examples/sweeps.md` (+ he), `study.schema.json`, CLI help,
  CHANGELOG (Next), README at the next release. The whole e2e suite once; ci with `[ci]` on the last commit.

#### EV9 - version 1.52.0 prepared (the owner tags)
- Owner, 2026-12-12: this round ends with the version updated. Skill `sv-release`, all of it: the whole e2e suite
  (one file a process) and `tools/quick_check.py` green; the version 1.52.0 in the five files + `docs/install.md`
  (`grep` for 1.51.0 finds none); CHANGELOG `## 1.52.0 – <date>` with a Highlights line (an empty `## Next –
  unreleased` above it); the README review against every CHANGELOG item (README en + he, `docs/features.md`,
  `docs/limitations.md`, `docs/install.md` test counts, `docs/command-line.md`, the Sweeps / launcher pages);
  `tools/make_validation_doc.py`; the pictures that show Sweeps (skill `sv-media`: the welcome and the five steps
  changed); TASKS (a REL 1.52.0 row, the Log: which e2e ran) and ROADMAP. Last commit with `[ci]`, pushed to main.
- Then the owner's commands, in the final message (Hebrew text, the commands in `bash` blocks): `git tag v1.52.0 &&
  git push origin v1.52.0`, and deleting old branches (`claude/relaxed-bardeen-ux99cu` among them) after checking
  `git rev-list --count origin/main..origin/<branch>` is 0.

**Ask the owner** before: removing a control he may still use that this spec does not name; any change to how
an existing study ranks its sets (the demo's tolerance is the guard); deleting files outside a round folder.

## Log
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
- 2026-12-25 late, the managing session. **main 2d62991b**: Sweeps rounds 7 (tables: *Read as…* always shown and changeable, an ambiguity is asked with a button per reading, 3,000 unseen dirty tables 0 silently wrong by the builder's walk, five new planted bugs red), 8 (Option column, proper-JSON parameters, late results read by themselves, notices from the round's state) and four fix-forwards found by the manager's runs before the push ("worst / Three offers" for a study with no scenario - gone from the report; the parameters template's one form, old quoted templates still valid; late-result tests no longer race the clock; rounds over before the page asked open their results). Manager's checks on the merged tree: tsc, lint 138 none new, report words, the whole Vitest 1,348 of 1,349 (`similar.test` speed under load), backend Sweeps files 664 passed + the two reds fixed and rerun (160, 113 passed). e2e: only the builders' files (run_flow 7, true_screens 2, file_read, ready_tables, results). Not run: whole backend, whole e2e. Known and accepted: a column whose every number is like 1.120 in a file with no other sign is read 1.12 and said in *Read as*; a result more than 60 s late is read only when something asks again. Two fresh signers (tables, runs) work on 2d62991b by the rule of *Decisions*. **Branch c5bc9e78**: generic recordings rounds 3-4 (slow drift found - `svcore/drift.py`; local metres and *Where is this place?*; Checks never says fine where the one list accuses; one step measure `reportparts.steps` for Checks, stage pages, the report and `check --auto`; Events marks the step itself; a report sentence only from what the recording has), the report with several recordings (`report_kinds.py`, one section per recording of another kind, *About: all or one*, a ready report replaces with Undo - `test_report_owners.py`), the map (worldwide landscape from 17.4 MB, sky, shadow; each height says its source, coarse ground said as such, the caption *Illustrated ground…* survives Clean picture and export). Third round of people on 78e985b9: bench engineer trust 3 (Checks against the headline, step numbers - fixed since), navigation engineer in Hebrew trust 2 (the report with two files - fixed since; navigation tab of the wrong solution, Hebrew / RTL - being built). Decided after three advisers: the report keeps the drawing; the app's default becomes the landscape only after the track's halo, calmer towns and no invented single objects near the ground (being built). Manager's checks on the branch: tsc, build, lint at every merge; no wide backend, no e2e. Known red there: `test_owner_map::test_every_stage_has_a_mark…` (Next moves 68 px). Working: `mapx` (look, default), `cmp` (navigation tab, Hebrew / RTL), two Sweeps signers.
- 2026-12-25, the managing session. main 65e0b6e0: five rounds of Sweeps fixes after five refusals, three losses of work closed (results emptied by *Run the written files*, an example opened again, values wiped on the start screen), *More* calmer. Checked by the manager on the merged tree before the last two small merges: tsc, the whole Vitest 1,325, the backend filter "sweep or boss or decision or study or report or counted or next_sets or cli or launcher or round or loop or results_kept or glossary or design_tokens or whitelist or demo" 1,698 passed, 1 failed (`test_demo`'s minute, 67 s on the old code and 72 s on the new under the same load). e2e on main since the whole run: only the files each builder ran. Branch 3c90142a: every merge built and its own tests run; no wide suite and no whole e2e yet. Working now: two signers on main; on the branch three builders (`rep`, `nc`, `mapx`) and the matrix checker.
- 2026-12-24 night, the managing session. main: the guides (6086c24d), the white screen after Undo (b5d1fff3), sfix (130d5f48) and sfix2 (543d2540) - on the merged tree: tsc, the whole Vitest 1,287, backend -k "sweep or boss or decision or study or glossary or design_tokens or whitelist" 679 passed, the build. e2e on it: only what the builders ran (17 + 8 files); the eight files that failed in the whole run are running again alone. Branch: insl + models merged (0c767c8e), backend 267 of the areas, the build; no e2e by the manager. Three builders work: `sfix` (round 2), `ref`, `flat`.
- 2026-12-24 evening, the managing session starts (one writer; both old sessions idle since 16:13 UTC). Both handoffs read and checked against git; the one list is *The managing session's list*. Running: the whole e2e suite on main 3b7b0b5 (180 files, two at a time), three agents on Sweeps (Yael's signature, the screens behind *More*, the guides). main merged into `claude/wow-recordings` (cccd1657). Nothing else checked yet.
- 2026-12-24 Sweeps session closed (13f8074 and this commit): the screens behind *Go deeper* say what the headline says (K2 - K4). On this tree: the whole backend 4,470 passed, 24 skipped, one failed (`test_demo`'s minute, under load; passes alone on a quiet machine), Vitest 1,281, 44 e2e files (every `*sweep*` and `test_study*`, report parts / templates, welcome cards, start, close, file dialog, needle) ALL-GREEN, `mkdocs build --strict`. NOT run on it: the other e2e files (the last ones run beside Sweeps: `test_features`, `test_workflows`, `test_everyday_actions`, `test_discoverability`, `test_compat_157`, `test_report_mixed` earlier the same day). Left: `HANDOFF_SWEEPS.md`.
- 2026-12-23 RN-2 (the Run screen) merged (an agent's branch, main already in it). After the merge: build, oxlint, backend 82 (round_edit, round_outdated, preview_no_runs, glossary, design tokens, whitelist, agent skills), e2e test_sweeps_run_table, _start_clean, _mid_study, _run_settings, test_study_loop (25). The agent's own runs before it: 24 e2e files. The whole suites were not run since 1.62.0. Nothing is running in the earlier session any more: the next is the plan of `RUN_SWEEPS_FLOW.md`, in a new session.
- 2026-12-23 SF planned, no code: eight fresh agents, three of them people who see only the screen and one an AI user of the CLI; the first four ran the app (exe to round 3; one / three / 200,000-row tables; architect; the calculation). Wrong answers found today (two bests in one study, a merge that empties the answer, Undo dropping a round, two studies in one folder). The plan is at the end of `RUN_SWEEPS_FLOW.md`, sketches `sketches/sweeps_4_plan.html`, reports `reviews/sf/`. The owner said yes to all of it; the agents objected, their texts went in (*The agreed rules*, `reviews/sf/acceptance.md`). SF-1 is next; RN-2 came into main during it (dcb5a9c).
- 2026-12-23 CO-1 merged (an agent's branch). After the merge: build, Vitest of Sweeps and i18n 172, oxlint, mkdocs --strict, backend tests of the area 79, e2e test_sweeps_columns_table + test_sweeps_start_clean 9. The owner continues in a NEW session from `docs/dev/RUN_SWEEPS_FLOW.md`: plan first with fresh agents. RN-2 still runs in the earlier session and is merged from there.
- 2026-12-23 Evening round for the next version (owner: no quick 1.62.1; a careful pass over the whole set-up and run area). Decided by him: a study run from the app has the run BEFORE the results (a ready table keeps its own order); columns and run stay two screens, saved together. His sketch review: "almost". Being built in worktrees: CO-1 (the columns' table as a spreadsheet, `column_order`, move rows, paste) and RN-2 (the Run screen: program / command / results, the table of the runs about to be sent - editable for this round only, the real command of the row). Waiting for his answer: Data before Results and all the rows' views (sets, all runs, the one parallel plot, groups, merging) in Data; Results the answer only. After it: the steps' order, one saved set-up (columns + goal + run, chosen on loading), filling everything from one pasted working command.
- 2026-12-23 SC-1 done on main (after 1.62.0). Checks: backend -k "launcher or loop or study or preview or mid_study or results_outside or common_gains or rb1 or cases or pool" 395 passed (before the last small change to `outdated`; its own files again after it), mypy, Vitest of Sweeps and i18n 184, oxlint, glossary, design tokens; e2e test_sweeps_start_clean (5), test_sweeps_run_settings, test_sweeps_mid_study, test_study_loop, test_sweeps_workspace, test_sweeps_columns_file, test_sweeps_sources, test_sweeps_command_preview, test_study_envelope. The owner asked to plan first before the steps' order and the columns' order: nothing of them written.
- 2026-12-23 After 1.62.0 (released; its build and ci on 9cd76c4 green): the owner got "list index out of range" under the command. `launcher.commands_of` looked at the first run's folder for `source_checks` when there was none (with `workdir.folder` only; not in 1.61.0), and `run_command` at the first word of an empty command. `loop._some_runs` and `start_sets` (the plain grid too) now say why; new test_preview_no_runs (3 of its 4 fail without the fix). Which study of the owner's gave no run is not known yet. Checks: backend -k "launcher or loop or study or preview or mid_study or results_outside or common_gains or rb1" 382 passed, mypy. No e2e.
- 2026-12-23 The tag v1.62.0's build failed in *Backend tests* on all three systems; fixed on main, the owner moves the tag. (1) test_hebrew_glossary, everywhere: the What's new lines written at the release said אות / אותות (the glossary: סיגנל) - written after the whole backend run, and not rerun; (2) Windows, test_launcher_by_number: `launcher.try_run` put the numbers file back through text mode (`\r\r\n`) - the bytes now; (3) Windows, test_rb1_write_errors: a name over 255 characters is not ENAMETOOLONG there (winerror 206 / 123 / 3, or EINVAL / ENOENT) - told by the name's length. Lesson for the release step: the glossary and the version tests run again after the What's new strings are written.
- 2026-12-23 After the tag v1.62.0 (the owner tagged 771816d): the pictures of the docs remade from the app (`tools/make_readme_media.py`, all scenes; 72 pictures and the welcome cards). Four scenes pressed the old *Goal* step or *A segment* and were updated (15, 23, 26, 30). Not remade: the map scenes 05 28 31 44 46 54 63 and the ArduPilot welcome card (no tile server from the sandbox - the old pictures kept), 57 (no LaTeX here), the runEnvelope card (its light picture timed out; the pair kept as it was). Looked at: 00, 01, 12, 23, 51, 70.
- 2026-12-23 REL 1.62.0 prepared. Checks of the round: backend whole 3774 passed (test_demo's 60 s limit under load; the four guards fixed after it and pass); e2e whole, 166 files - 150 green in the run, the other 16 green alone after the three fixes and the test updates (rerun2: test_replay, test_plot_room, test_unsaved_close, test_space_and_settings, test_report_parts, test_decoding_templates, test_sweeps_mid_study, _reach, _across, _data_columns, test_study_loop, test_sweeps_workspace, _flow, test_sweep_cases, test_welcome_cards, plus test_flat_line_solo, test_aligned_plots, test_features); Vitest 1070; tsc -b; oxlint none new; mypy; mkdocs --strict; the version tests (346 passed). Not rerun as a whole after RB-1 and the last fixes: the e2e suite (only the files above). Slowest e2e files, for a later trim: test_chain (4 tests, 2-5 min), test_sweep_cases (2.5-9 min), test_welcome_cards (3.5 min), test_sweeps_flow (2-3 min), test_study_loop (2 min); the suite is ~113 min of file time, ~50 min three at a time.
- 2026-12-23 The 16 e2e files that failed after the round's merges, sorted. Three faults of the branches together, fixed: `.sw-notices` leaned on the old `.notices` box - after LK-1 its messages' buttons took no click (its own box again, `sweeps.css`); `useAlignedHeads` copied a head two rows taller to its neighbours and the first curve started under FR2's 200 px (now only one row is evened out); the Sweeps test hooks did not exist until the Sweeps code was fetched (PF-1 fetches it later) - stub hooks in `main.tsx`. Tests behind an intended change, updated: test_report_parts (Hebrew label), test_welcome_cards (▸), test_unsaved_close ("Space · R"), test_space_and_settings (Esc empties Settings' search first), test_replay (the plot is focused, not clicked at its head's start). The rerun of the 16 files is in the next line.
- 2026-12-23 End of the round, the whole suites on main with FD-1 ... RB-1 merged. Backend, whole (-n 2): 3774 passed, 5 failed - four guards no agent had run, fixed here (test_design_tokens: `--r-m` for the restore veil, `black` in the edge-fade masks, the Report's joined Save control and the mid-study note's links restyled in index.css; test_one_whitelist: `formula.row_names`, so sweeps_common does not read the tree itself) and test_demo's 60 s limit (63.5 s under load, as before). e2e, whole, three files at a time: 150 of 166 files green; 16 fail also one at a time - being sorted (a fault of the merges together / a test behind an intended change / load). test_chain, test_lone_sample, test_needle pass alone.
- 2026-12-23 RB-1: robustness, by an agent in a worktree; merged (one conflict in `csv_loader.py` with PF-1 resolved). After the merge: build, oxlint, Vitest whole 1070, mypy, backend test_rb1_*, test_atomic_write, test_big_file_memory, -k csv.
- 2026-12-23 KB-1: the keyboard (Space = fit, C = cursor, the Hebrew layout, overlays, new keys, focus), by an agent in a worktree; merged (five conflicts with US-1 / WD-1 / LK-1 resolved). Its checks: tsc -b, Vitest 1012, oxlint, mkdocs --strict, 21 e2e files. After the merge: build, oxlint, Vitest whole 1058. Running: RB-1; then the whole backend and e2e suites once.
- 2026-12-23 WD-1: the words and Hebrew, by an agent in a worktree; merged (one conflict in `he/welcome.ts` resolved). Its checks: tsc -b, Vitest, oxlint, report_words --check, mkdocs --strict, backend 490 passed, e2e test_welcome_cards -k serial_link, test_navigation. After the merge: build, oxlint, Vitest whole 1024, report_words --check, mkdocs --strict.
- 2026-12-23 PF-1: speed and memory, by an agent in a worktree; merged clean. Its checks: mypy, backend 738 passed, Vitest 996, oxlint, build, e2e test_needle, test_perf_budget, test_features, test_report_doc, test_calm_screen. After the merge: build, oxlint, Vitest whole 1024, mypy, backend memory / static-cache / needle / spark / autocheck / parquet tests. Running: KB-1, RB-1, WD-1; then the whole suites once.
- 2026-12-23 LK-1: the shared look, by an agent in a worktree; merged (two conflicts with US-1 resolved: ChecksView imports, TemplateStrip's fold). Its checks: tsc -b, Vitest 989, oxlint, 12 e2e files on its final build and six more on the build before its last small fixes. After the merge: build, oxlint, Vitest whole.
- 2026-12-23 US-1: Recordings ease of use, by an agent in a worktree; merged clean. Its checks: build, Vitest 984, oxlint, mypy, backend 904 passed of the areas it touched, mkdocs --strict, 33 e2e files. After the merge: build (tsc -b), oxlint, Vitest whole 994, mypy. Owner, 2026-12-23: the whole backend suite and the whole e2e suite once at the end, not per merge - the whole backend run started here was stopped for that.
- 2026-12-23 MS-1: the goal or the columns changed in the middle of a study, empty columns, by an agent in a worktree; merged clean on SM-E20. After the merge: build (tsc -b), oxlint, Vitest whole 988, mypy, backend -k "sweep or study or loop or launcher or columns or objective or cases or mid_study or agent_skills or example" 823 passed and test_three_tables_of_1000_rows_in_under_a_second failed under load (passes alone, 1.1 s); e2e test_sweeps_mid_study (5), test_study_loop (10). Back and to merge: US-1; running: LK-1, KB-1, PF-1; waiting: the robustness and the words fixes.
- 2026-12-23 SM-E20: Sweeps polish, by an agent in a worktree; merged clean. Its checks: tsc -b, Vitest, oxlint, mypy, mkdocs --strict, 33 e2e files of Sweeps and reports. After the merge: build (tsc -b), oxlint, Vitest whole 983, backend report / loop tests, e2e test_sweep_cases, test_sweeps_flow, test_welcome_cards (the serial link's report now reads "1830 messages found: 1827 good" - MSG-1 - test updated; the ballistics one failed once in the batch and passes alone). Note for every session: `npx tsc --noEmit -p .` checks nothing here (the root tsconfig has only references) - use `npx tsc -b` or the build.
- 2026-12-23 The whole e2e suite on main after FD-1, MSG-1, SM-E19, LM-1, RP-1, RW-1 (166 files, one at a time; stopped at the two-hour limit six files short under the agents' load, the six run after). Failing alone too, all five a test behind an intended change, updated: test_workflows (Ctrl+K *Clear everything* needs an open file, FD-1), test_decoding_templates (the offer is the panel's card, no toast, MSG-1), test_compare_diff (*Corr.*, RW-1), test_first_minute and test_auto_report (the automatic report opens with `[[bottomline]]`; no plot per signal - GPS.Alt is no longer plotted for uav_flight.csv, RP-1). test_perf_budget and test_sweeps_data_columns failed under load and pass alone. Still to check after SM-E20's merge: test_welcome_cards (four report-filling tests), test_sweep_cases.
- 2026-12-22 RW-1: the Recordings workspace, 14 review items, by an agent in a worktree; merged (five conflicts with FD-1 / LM-1 resolved; the stale texts it named fixed at the merge: `commandWords` en + he, `docs/examples/ardupilot.md`). Its checks: tsc, Vitest, oxlint, mypy, build, mkdocs --strict, 32 e2e files (three failures in test_chain and test_welcome_cards from its older base, fixed on main since). After the merge: tsc, oxlint, Vitest whole 978 passed, build. Running: SM-E20; then the whole e2e suite.
- 2026-12-22 RP-1: the report area (automatic report, ready reports, the Report screen), by an agent in a worktree from a fresh agent's review; merged clean. Its checks: tsc, Vitest 948, oxlint, mypy, backend 602 passed, build, mkdocs --strict, e2e test_report_parts, _templates, _sections, test_lab_presenter, test_chain, test_join_recordings, test_rl_loading, test_report_doc, test_report_mixed, test_confluence_copy. After the merge: tsc, oxlint, Vitest of the report and i18n, mypy, backend -k "report or autoreport or objective" 421 passed. To merge: RW-1; running: SM-E20.
- 2026-12-22 LM-1: Live + maps, 12 review items, by an agent in a worktree; merged (two string-file conflicts with FD-1 resolved; its three leftovers done at the merge: DataPanel `recentMenu`, two texts naming "Live mode settings"). Its checks: tsc, oxlint, Vitest, mypy, build, mkdocs --strict, e2e test_live_links, test_offline_map, test_height_profile, test_globe3d, test_map_objects, test_map_bar_small, test_file_help_menus, test_messages, test_map_vectors, test_map_memory, test_map_export, test_maps_names_pairs, test_live_report, test_link_set, test_map_places_story_export, test_map_smooth. After the merge: tsc, oxlint, Vitest of i18n, mypy, backend -k "live or link or terrain or basemap" 105 passed. Running: RP-1 (back, to merge), RW-1, SM-E20.
- 2026-12-22 SM-E19: Next runs (Run settings first, Folders, Start from / Insert / My commands, one main button), by an agent in a worktree; merged. Its checks: tsc, oxlint, Vitest of Sweeps (134), mypy, build, mkdocs --strict, e2e test_sweeps_run_settings, _workspace, test_study_loop, _envelope, _command_preview, _sources, _columns_file, _reach, _montecarlo, _scenarios, test_study_common, test_sweep_cases (20 of 21). After the merge: tsc, oxlint, Vitest of Sweeps, backend -k "launcher or loop or cases or commands or example" 453 passed; the failing case (clean_ask) was a real fault of SM-E16 in `loop.run_until`, fixed (test_results_outside, test_study_cases 52 passed; e2e clean_ask and bin_xml pass). An agent emptied the shared `frontend/node_modules` for three minutes (npm ci through the symlink) and restored it. RP-1, RW-1, LM-1 stopped at the usage limit and were resumed.
- 2026-12-22 MSG-1: Messages, 12 review items, by an agent in a worktree; merged. Its checks: tsc, oxlint, Vitest, mypy, build, mkdocs --strict, e2e test_messages (31) and test_channel (6). After the merge: tsc, oxlint, mypy, backend -k "message or stream or framing or report" 486 passed. Still running: SM-E19, RP-1, RW-1, LM-1.
- 2026-12-22 FD-1: the front door (welcome, Help, Ctrl+K, Settings groups, guide, README / nav order), by an agent in a worktree from a fresh agent's review; merged. Its checks: tsc, oxlint, Vitest, build, mkdocs --strict, e2e test_file_help_menus, test_start_empty, test_calm_screen, test_settings, test_capabilities, test_updates, test_discoverability, test_fresh_user; test_welcome_cards 39 of 44 and test_chain 3 of 4 on its base (four report-preview tests failed there before its change, the guided-cases count was stale: 17, fixed) - both files again in the whole suite at the end of the round. Still running: SM-E19, RP-1, MSG-1, RW-1, LM-1.
- 2026-12-22 SM-E18 part 2 + RP-0: a *Report* button on the best set, one score (1 = best) everywhere, the rest of the recordings' reports review. Checks: backend report tests, Vitest of Sweeps, tsc, oxlint; no e2e yet.
- 2026-12-22 SM-E17 + E18 part 1: *Columns and goal* (one step, four in all), weights as one score that drives the loop, the goal in the columns' file, the study's report rewritten for a cold reader. The owner asked the session to manage with fresh agents: three planning reviews (a first-user walk with screenshots, Next runs, the Sweeps reports), then a review of the Recordings reports and its fixes by an agent, the docs by an agent, and reviews of the Report area, Messages, Recordings, Live / maps and the front door. Checks: tsc, oxlint baseline, Vitest (945; objectDetect's speed test fails only under load, passes alone), mypy, backend tests of sweeps / studies / launcher / reports, mkdocs --strict. e2e run: test_sweeps_flow, _workspace, _montecarlo, _data_columns, _reach, _options, _assumptions, _examples_columns, _columns_file, _charts, _big_table, test_study_envelope, test_folder_of_recordings - all pass; test_study_loop, test_sweep_cases, test_study_common wait for the whole suite at the end of the round.
- 2026-12-22 SM-E16: the results folder in the program's `bin` (emptying, Start over, Until converged, `{{program_dir}}`). New test_results_outside. Checks: tsc, mypy, backend tests of the launcher, the loop and the examples. Next: goal with the columns (weights too), the command's formats, a Folders block, Next runs' order.
- 2026-12-22 SM-E15: the columns' definition as a CSV and as a template. New columnsFile.test.ts, test_columns_file, e2e test_sweeps_columns_file. Checks: tsc, oxlint, Vitest, mypy, mkdocs --strict, backend tests of the area; e2e test_sweeps_columns_file, test_sweeps_sources, test_sweeps_workspace, test_study_loop.
- 2026-12-22 SM-E10 - E14: same file for all, `launcher.by_number`, two examples (`bin_xml`, `by_number`), `tools/own_exe/program.c`, `per` an identifier (*near the best* proposed nothing), Run settings shorter. New test_launcher_by_number. A cross-compiled Program.exe run through the launcher under Wine (full command, by number, Monte Carlo: 3 rounds each, all rows right); not on a real Windows. Checks: tsc, oxlint, Vitest 935, mypy, mkdocs --strict, the backend suite; e2e test_sweep_cases, test_study_loop, test_study_envelope, test_sweeps_montecarlo, test_sweeps_sources, test_sweeps_command_preview (not the whole suite).
- 2026-12-22 SM-E8, E9: `file.xml:distance` (`launcher.sources`), the program folder (`workdir.folder`), a relative results folder in the command (`results.relative`). New test_launcher_sources, e2e test_sweeps_sources. Checks: tsc, oxlint, Vitest 932, mypy, mkdocs --strict; backend 3637 passed / 24 skipped, test_demo's 60 s limit failed only under 4 parallel workers (passes alone, the same time as before this round); e2e test_sweeps_sources, test_sweeps_command_preview, test_study_loop, test_study_envelope, test_sweeps_montecarlo, test_sweeps_flow, test_sweep_cases passed. Not proved: a real Windows exe.
- 2026-12-22 SM-E6, E7 (branch `claude/beautiful-carson-7v9uil`): rows matched by the `-per` column; `round_<k>_runs.json` beside the results (four older tests that counted the folder's files updated). New test_launcher_run_number. Checks: tsc, oxlint, Vitest 931, mypy, the backend suite (then the files it failed in, again; test_demo's 60 s limit failed only under 4 parallel workers, 60.7 s; passes alone); e2e test_sweeps_command_preview, test_study_loop, test_study_envelope, test_sweeps_montecarlo, test_sweep_cases passed.
- 2026-12-22 SM-E1 - E5 (after 1.61.0, the owner's own exe): start in the program's folder, the results folder said when it cannot be made, the full command of real runs in Run settings. New tests test_launcher_preview, e2e test_sweeps_command_preview; Checks: quick_check all green (Vitest 931, backend 3624 passed / 22 skipped, mypy); e2e test_sweeps_command_preview, test_sweeps_montecarlo, test_study_envelope, test_sweeps_workspace, test_sweep_cases, test_welcome_cards passed; mkdocs --strict. Open: test_study_loop::test_a_copy_of_the_demo_runs_the_loop fails now and then (*All systems together* is not opened when Results is clicked just as round 1's table arrives) - on 1.61.0 too (1 of 4 runs), cause not found. Not tried on Windows.
- 2026-12-21 After the final review and the manager's hand run (SM-R1 - R10, on main): CHANGELOG 1.61.0 (Fixed: Stop now of the study's own command line and the loop after it, merges in turn, this round's files, rows by the run's number; Added / Changed: incomplete samples, late leaders, warnings, chance, the samples in round 1, old studies keep their seed judging), the merge speed worded as the numbers say ("about 3x on a local disk, up to 11x on a slow share", Highlights, What's new en + he, features), ROADMAP SM-R1 - R10, limitations and command-line (`--run-on pc` as the panel), the Later list (the samples factor fixed; 8 - 12 added).
- 2026-12-21 REL 1.61.0 prepared (worker on `wp-g`, over the merged SM round): the version in every file (`grep 1.60.0` in the skill's files finds nothing), CHANGELOG `## 1.61.0 – 2026-12-21` (Fixed / Added / Changed, highlights), What's new 1.61.0 (wn_161_1 - 6, no command ids: no registry command exists for Monte Carlo, Merge now, contours or the command line), ROADMAP SM + REL161, README (en + he), features, limitations, command-line, launcher / common-gains (en + he) wording made the UI's (*Run until a stop condition*, *נסו עם דוגמה*, the Hebrew verdict words), the schema's `adaptive.enabled` described, validation page 32 of 32. Pictures and live reports not refreshed (media tools not run). Worker's checks: tsc, Vitest commands.test 22 + i18n / startBundle 12, backend pytest of the version / What's new / validation / schema / study / Monte Carlo / Hebrew glossary / skills files 299 passed / 1 skipped, mkdocs --strict green.
  checks: quick_check all green on the merged round before the review fixes (tsc, oxlint none new, Vitest 926, backend pytest, mypy 296 files); after the fixes, on the final code: quick_check all green again (tsc, oxlint 140 none new, Vitest 930, backend pytest 3610 passed / 22 skipped, mypy 296 files); the whole e2e suite one file at a time (161 files, 998 passed) on the merged round before the last backend fixes: 4 files with one failure each - test_report_templates and test_sweep_cases passed when run alone; test_sweeps_scenarios needed its assertion updated (SM-B1: a round whose stand-in command writes no result now ends at once with "No run of round 1 gave a result"); test_plot_menus::test_two_cursors_in_a_narrow_plot... fails the same way on 18afef9 (before the round) in this sandbox - not from SM, open. After the last fixes: the 26 Sweeps / study / needle / settings / welcome / contour e2e files again (221 passed; test_sweeps_across passed when run alone). The manager's hand run of the own-format example (per_run: round 1 of 40 runs -> too few samples; more samples for the leaders; Stop now in the middle of round 2; Merge now -> partial, the runs without a result listed; continue -> the runs left sent again, then on to the stop) found the two defects of SM-R1 / R2. Not run: ci (`[ci]` on this push), mkdocs --strict after the last TASKS edits (green before them), the hand run from the UI and from an existing table (the e2e test_sweeps_montecarlo covers both screens); pictures not refreshed
- 2026-12-21 SM done (manager + 7 worker passes: A, B, C backend, D, E = Monte Carlo launcher + example, F = Monte Carlo UI + D4, a B follow-up; a plan reviewer before WP-C). Decisions: one expansion point (`scenarios.runs_of`), the block in `s.extra["monte_carlo"]`, judging as an inner reduction before the existing aggregate, a paired bootstrap (numpy, B = 2000, rng 0), adaptive as a small round builder like `missing_round` - no parallel mechanisms; `-per` = `{{run_index}}` (in `Proposal.extra`, never in values); *Merge now* and *Merge again* one button / one command; the statistic lives in Goal only (Columns names it); a farm explicit in the file (`submit_returns: "done"`), choosing *This PC* takes the farm keys out and says so (Undo brings them back); the guess list seed / mc / iteration + mc_index; the folder-of-flights Monte-Carlo folder stays a table of recordings (Measures) by design. B3 (`tools/bench_round_merge.py`, 10 000 files / 100 000 rows): local disk 3.90 -> 1.39 s (named by run id), 3.35 -> 0.87 s (by a `run_id` column; before only 10 000 rows kept - the bug), 2 ms latency per open 23.1 -> 2.0 s; the per-row step gone from the profile. Left open: *Later - left open by SM*.
- 2026-12-20 ci on ca03df4 (REL 1.60.0, `[ci]`): frontend, backend (3.9), backend (3.12), e2e all green; docs green. Waiting for the owner's tag.
- 2026-12-20 REL 1.60.0 prepared on main: versions, CHANGELOG 1.60.0, What's new (commands.test + i18n Vitest green, tsc), the version / validation / update backend tests (245 passed), docs two-runs (en + he) and features, picture 80, mkdocs --strict. e2e: the whole suite on 6b6be3d (previous line).
- 2026-12-20 NR on main (merges of wt/A, wt/B, wt/C; the manager: PartedAt.threshold, *Keep this answer* keeps a case's view, the schema, CHANGELOG, limitations, ROADMAP). quick_check: tsc, oxlint 140 (none new), Vitest 135 files / 913, backend 3497 passed / 24 skipped, mypy Success; mkdocs --strict. The whole e2e suite 158 files: 983 passed, 3 failed - test_report_templates passed alone (load); test_mr_colours::test_mr4 a race of the test (the plot's canvas a frame later after another test's two files; fails on 28d5861 too, 3 of 3) - it now waits for the canvas, 8 passed 3 times; test_plot_menus::test_two_cursors_in_a_narrow_plot fails on 28d5861 too (at 1024 x 700 with 3 x 1 plots the two chips take Plot 1's whole height, no room to draw - not this round; open). Smoke: an async farm (`launcher_mock --fail-rate 0.1` queued by `bash &`, `submit_returns: queued`, failed_glob): waiting after 2.5 s, then 19 done 1 failed, code 4; with no result at all it ends at the time limit, code 5. pwsh tests (test_update_installer_ps) skip here (no pwsh), run on ci's Linux / macOS.
- 2026-12-19 23:30 ci on main: the first run failed only on 5 tests that read the CAN examples (.blf / .mf4) - ci has no optional CAN readers; they skip without them now (8105f18), ci green. The owner tagged v1.59.0; the build is green on all three systems, the release and PyPI jobs done. His two steps remain: publish the draft release, copy the files + latest.json + latest.json.sig into the updates folder.
- 2026-12-19 21:45 REL 1.59.0 checks on the release code (SV_NO_BUILD=1 after `npm run build`): quick_check's tsc, oxlint (no new warning), Vitest 133 files / 887; backend pytest whole 3478 passed, 22 skipped (test_summary::test_measures_of_the_open_runs failed once in the whole run only - a test before it left runs open; its fixture now starts from none open); mypy Success; mkdocs --strict green; the whole e2e suite one file per process: 158 of 158 files green, 967 tests, none re-run.
- 2026-12-19 18:40 a new session (the earlier one stopped at its weekly limit) finished the THIRD fix round, all on main: T3-W1 (a mean off from the first sample judged against how far the means wander about their middle where the noise is coloured - white at that scale: the differences of neighbours suffice; the item says `fromStart`, "apart from the first sample" in the CLI, report and screen), T3-W2 (each run's fast scatter also judged over LOCAL_WINDOWS windows; the white-noise floor read where it is usual, `_quiet_white` - the whole-run one doubled the noise of a half-noisy pair), T3-W3 (a window's local noise never below its neighbours'), T3-M1 (no `copy` when single-sample differences came before t), the cascade counts no signal both runs hold identically on their overlap (an identical bystander flipped 6 of 11 into 6 of 12 - test_the_cascade now expects 8), and by a helper agent in its own worktree T3-W5 (`_close` / `_lag_fit`: at the slow run's samples the smooth fast run is known by its cubic within one fitted shift) and T3-W6 (`_calm_ratio`: a resampled run's lower scatter taken out on its calm windows; `_spread_beyond`: a spread with nothing beyond rounding is no parting); U2 was already done (c6c5323) - a "-0" moment and two nowrap spans added. Every strict xfail of the three passes now passes (387 passed in the divergence / story / shift / reading files). Probes: bias 1 x the noise found from the start 5 of 5, 0.5 x 3 of 5; pink 600 s quiet; white / growing / quantised / t3 noise 0 of 20 false; AR and 60 s pink still part (the stated limit, the same before this round). Speed: 60 x 100k, one grid and 100 / 33 Hz, the same as 876284b (the second pass) and 4eb1dc3 on this machine - the +46 % of the third pass was not reproduced.
- 2026-12-18 21:00 second fix round all merged (core: N-W1 N-W2 N-W3 N-W6 N-M1..M4 U5; story: `copy`, `short`, range clip). The tester's THIRD pass (docs/dev/notes/IV_unknowns_findings3.md; 9 strict xfail cases): every format round trip of all 86 examples says Nothing parted, 16 second-pass items fixed - but "not yet": T3-W1 a bias from the first sample missed below 3.5 sigma (REGRESSION of "the mean rule needs a change"), T3-W2 a sensor that turns noisier is "the same", T3-W3 noise that comes and goes alike in both runs parts, T3-W4 a periodic signal left out as a heartbeat though the runs differ (old), T3-W5 a 100-step difference swallowed on two rates, T3-W6 a noisy signal against its own resampling parts by spread, T3-M1 "copies until" contradicted by earlier single-sample differences; 300x100k first ask 10.4 s (was 7.1). So a THIRD fix round. Manager's decisions: an offset there from the first sample is a difference, told "apart from the start"; a run whose scatter grows at a moment in one run only parts (the docs promise it), a sensor noisier throughout is said as that; two runs are compared even when both look like a heartbeat - only What changed skips a heartbeat; large shifts (a big share of the run) not found = a stated limit; the speed must come back to the second pass's.
- 2026-12-18 18:20 the tester's SECOND pass (docs/dev/notes/IV_unknowns_findings2.md; 8 strict xfails): verdict "not yet" - an oscillation lasting most of the run read as noise (old), files against their own export still parting (CAN, .mat to CSV near zero, another rate), the report dying on a 60-character name, false no-data lines, the export's anti-alias ringing. So no release yet: a second fix round. Merged so far, each verified by the manager: iv-fix-b 2 (story / report / screen: N-W4 N-W5 N-W7 N-M3 N-M5 N-M6 N-M7, U1 leftovers, unrelated headline, Hebrew arrow, limits in docs/two-runs; manager: Hebrew "שונות משותפת"), iv-fix-c 2 (export: a Gaussian average that cannot overshoot; firing_table refused; states logged on change are not counters - What changed now analyses them too; deg / rad kept apart). Decisions: an export never writes a value the recording did not hold around that moment; a file against its own SMOOTHED lower-rate export really differs (50 of 86 examples part) - that is true of the data, the CHANGELOG says so, the analysis is not bent to hide it; exit 3 stays when nothing could be judged; a hole belongs to a run only where the other has samples. OPEN with iv-fix-a: N-W1, N-W2 (as-recorded exports), N-W3, N-W6, N-M1..M4, U5. Then a third, shorter tester pass.
- 2026-12-18 16:40 IV early comprehensive checks (`iv-final`, rebased on e56be81, merged): quick_check green (backend 3157 + 15 skipped; mypy Success); after the rebase tsc, lint, Vitest 881, build, mypy, 528 backend tests of touched files. mkdocs --strict green. benchmark --synthetic --check 3: 17/17 rows. Python 3.9 scan by reading: nothing. Whole e2e suite, one file per process, 158 files, ~124 min under load: 151 green at once; test_chain, test_event_navigation, test_flat_line_solo, test_map_smooth, test_perf_budget failed under load and passed alone (three waits lengthened); test_tuning_tools was out of date (a hidden readout shares the class); test_study_loop: *In parallel* did nothing on 2 cores - fixed (decision: at least two at a time). After the rebase 20 e2e files green. An 8649b7b session (joined recordings, made signals, a change on a joined signal, notes, cursors, journal) opens on main with nothing lost, after the fix restoring changes on joined recordings' signals (old since RG3; new e2e test). test_profiles updated for 218b4b8. This pass ran BEFORE the fix branches were all in: the whole suite runs once more on the release commit. e2e note: `npm run build` does not write run.py's stamp - run e2e with SV_NO_BUILD=1 after a manual build.
- 2026-12-18 16:10 iv-fix-a follow-up merged: the mean rule (a lasting level change below the noise, read at the window's own time scale; probe6 8/8 at 60.0 in every case, 1-sigma step 10/10, no new false parting on the manager's probe7 - slow coloured, pink, wandering bias, growing noise), `gaps` / `unrelated` told in story, CLI, report, screen; and a REGRESSION of the first iv-fix-a merge found by the manager on the real file and fixed (copter_flight.bin against its own 25 Hz export: MSG.Message "parted" with a difference of 0 - several samples at one time stamp broke the two-rates lookup; a run's samples are now one per moment, the last; new invariant: no ranked item with a largest difference of 0). Known limit, the same before the round, to go into limitations: two independent sensors whose difference wanders slowly and smoothly (no white noise) read as parted - from the data alone a slow wander is a slow difference.
- 2026-12-18 14:30 the tester's findings fixed in four branches, each merged after the manager reproduced the finding on the real file, ran the invariants (no xfail left: all 14 green) and his standing probes (unchanged): iv-fix-c (reading / pairing / export: W1 W2 W6 W9 M2 M8 U3), iv-fix-b (story and wording: W3 W7 W8 M1 M3 M5 M6 M7 U1 U2 U4; manager: M9 state line before the range, "no event to look for there"), iv-fix-a (core: W4 W5 W10 M4 M9-search U5 U6), iv-fix-d (screen + report say pairedAs / unitsDiffer / stampsDiffer; "A moved by" sign; firstchange flat baseline). 120x50k first ask 5.2 s under load, re-ask 0.35 s. Decisions: a text state exports to CSV as texts (faithful round trip; a script reading codes sees text - said in CHANGELOG); moments of 1000 s and more show hundredths; "left everything A did" reads the reference's whole run (M7); a random-walk difference (`drift`) is quiet and never first unless alone - a ramp within ~3x a walk's own spread cannot be told from it, so the wording is "no event", not "nothing"; GroundSpeed's jump in uav windy stays (true of the data). OPEN, sent back to iv-fix-a: a lasting offset of 3 written steps between two coarsely quantised sensors is missed in most seeds (manager's probe /tmp/probe6.py; old, not a regression); `gaps` and `unrelated` to be told in the story / CLI / report / screen.
- 2026-12-18 12:55 the owner: "thorough checks matter more than time" and "in the end you finish with a VERSION READY after the checks". So the round ends with a release prepared by skill `sv-release` (the owner tags): the version becomes 1.59.0 (1.58.1 + a round of features; What's new already files the round under 1.59.0) - only after: the three fix branches merged, a SECOND pass of the unknowns tester on the fixed code (the same recordings and invariants, plus the screen and the Hebrew report), the comprehensive checks green on that exact commit (`quick_check` whole, the whole e2e suite, `[ci]` green on Python 3.9 and 3.12).
- 2026-12-18 13:55 IV manager: merged the sceptical pass's second part (`iv-sceptic`, 6 commits; one conflict in `test_where_parted.py` resolved by the manager - both new tests kept). Checks after the rebase (manager, the machine at load 8 - 9 with five workers): tsc, Vitest 876 of 877 (`objectDetect.test.ts` "is fast on 5000 names" - a timing test under load), 11 pytest files 375 passed / 14 xfailed, e2e `test_where_parted` 14, `test_parted_story` 9, `test_shift_screen` 2. The worker's before the rebase: lint baseline, mypy, e2e `test_cases` 8, `test_first_minute` 7, `test_what_changed` 19, `test_report_doc` 8, `test_report_parts` 11, `test_join_recordings` 4, `test_link_set` 5, `test_made_across` 2, `test_derived_edits` 3; `test_flat_line_solo::test_second_pass_go_to_worst_menu_corner_lines_wording` failed once under load, passes alone. RUNNING: `iv-final`, `iv-fix-a`, `iv-fix-b`, `iv-fix-c`.
- 2026-12-18 13:00 IV manager: merged the unknowns pass (`iv-unknowns`, 3 commits: the invariants file with 14 strict xfails, the CSV loader now says when a time column goes back). Checks (manager): the invariants + `test_bad_files` 187 passed, 4 skipped, 14 xfailed. Its ten wrong answers and nine misleading ones (Decisions taken; `docs/dev/notes/IV_unknowns_findings.md`) are handed to three workers by file so they do not collide: `iv-fix-a` (`svcore/divergence.py`, `time_shift.py`: W4 W5 W6 W10 M4), `iv-fix-b` (`svcore/divergence_story.py` and the wording: W3 W7 W8 M1 M3 M5 M6 M7 U1 U2 U4), `iv-fix-c` (`svcore/investigate_runs.py`, loaders, export: W1 W2 W9 M2 M8 M9 U3). Vitest `similar.test.ts` "is fast on 5000 names" failed under load 9 (a timing test; passes alone). RUNNING: `iv-sceptic`, `iv-final`, `iv-fix-a`, `iv-fix-b`, `iv-fix-c`. The round does NOT end before these are in: wrong answers on real-format data are not released.
- 2026-12-18 12:35 IV manager: the session's server restarted at about 10:50 and stopped the three workers; resumed at 12:05, nothing lost on disk. GitHub CI on 6d706fd: frontend green; backend on Python 3.9 and 3.12 the same - 3129 passed, 42 skipped, 2 failed (`test_benchmark_check` - fixed by `iv-perf3`; `test_profiles::test_a_guessed_profile_only_suggests` - out of date with "no editing hint in a delivered file", with `iv-final`). So Python 3.9 itself is fine. Merged the third performance pass (`iv-perf3`, 8 commits). Checks (manager): the answer probes unchanged, the comparison suites + `test_iv_perf` + `test_benchmark_check` + the rule tests green (run with a private `--basetemp`: several workers' pytest runs were deleting each other's `/tmp/pytest-of-root` - a source of "failed once under load"), tsc, Vitest. The worker's: lint baseline, e2e `test_where_parted` 12, `test_parted_story` 9, `test_shift_screen` 2, mkdocs --strict, the benchmark's targets. The owner asked about unknown unknowns: `iv-unknowns` started (real recordings of the repository; invariants). RUNNING: `iv-sceptic`, `iv-final`, `iv-unknowns`.
- 2026-12-18 10:35 IV manager: to finish sooner without cutting checks - the comprehensive checks START NOW on main as it is (09b94f9), beside the two workers still running, instead of after them: `[ci]` on GitHub (its own machines; the first proof of Python 3.9 in this round) and a worker running `quick_check` whole and the whole e2e suite in its own worktree (`iv-final`), fixing what breaks. After the last two merges only the files they touch are run again.
- 2026-12-18 IV manager: merged the sceptical pass's first part (`iv-sceptic` up to 3456127, 12 commits, rebased over IV10 by its worker; after the rebase the once-flaky e2e failed for a second real reason - *Open as a tab* remounted the answer, which asked again and wrote a duplicate journal line: fixed, the test asserts it). Checks on main after the merge (manager): tsc, Vitest 133 files / 869, 10 pytest files 224 passed; the worker's on the rebased branch: lint baseline, mypy, e2e `test_where_parted` 11, `test_parted_story` 9, `test_shift_screen` 2, `test_cases` 8, `test_what_changed` 19, `test_first_minute` 7, `test_report_doc` 8, `test_report_parts` 11, `test_welcome_cards` 44 (alone). RUNNING: `iv-sceptic` (the decisions 21 / 22 / 25, journeys 3 - 4, the cosmetic list), `iv-perf3`.
- 2026-12-18 IV manager: merged the IV10 follow-up (`iv-shift`, 69d33b2). Checks (manager): tsc, Vitest 133 files / 861, `test_time_shift` + report / CLI / story / rule tests + `test_sim_vs_flight` 118, e2e `test_shift_screen` 2, `test_parted_story` 8; the Hebrew screen looked at again. RUNNING: `iv-sceptic` (rebase, then the decisions and journeys 3 - 4), `iv-perf3`.
- 2026-12-18 IV manager: the sceptical pass came back (Decisions taken); its rebase over IV10 conflicts in three sentence files - sent back to its worker to rebase first, then the manager's decisions 21 / 22 / 25, journeys 3 - 4 and the cosmetic list. RUNNING: `iv-sceptic`, `iv-shift` (follow-up), `iv-perf3`.
- 2026-12-18 IV manager: merged IV10 (`iv-shift`, 5 commits). Checks (manager): tsc, Vitest 133 files / 860, `test_time_shift` + the comparison suites + `test_iv_perf` + the rule tests 156 passed, e2e `test_shift_screen` 2, `test_where_parted` 9, `test_parted_story` 8; the probes and timing in Decisions taken; the Hebrew screen looked at. The worker's: 23 pytest files 380, mypy, lint baseline, e2e `test_cases` 8, part of `test_features`, mkdocs --strict. RUNNING: `iv-sceptic`, `iv-shift` (a small follow-up), `iv-perf3` (the first ask's speed in `svcore/divergence.py`).
- 2026-12-18 IV manager: merged the reports follow-up (`iv-reports`, 6 commits: A - E, findings 14, 16, 18). Checks (manager): tsc, Vitest 133 files / 856, 11 report / rule test files 196 passed; the Hebrew Comparison report with the new section read. The worker's: 699 backend tests, mypy, lint baseline, e2e `test_report_parts` 11, `test_report_doc` 8, `test_report_templates` 5, `test_cases_report` 2, mkdocs --strict; Vitest `similar.test.ts` "is fast on 5000 names" failed once under load (a timing test) and passes alone. RUNNING: `iv-sceptic`, `iv-shift`.
- 2026-12-18 IV manager: merged the reports review (`iv-reports`, 12 commits). The manager looked at the Hebrew PDF table after the fix. Checks after the rebase (manager): tsc, Vitest 133 files / 854, 13 report / example / skill / rule test files 215 passed; the worker's: 66 backend files 683 passed, mypy, lint baseline, e2e `test_report_doc` 8, `test_report_parts` 11, `test_cases_report` 2, `test_report_templates` 5 (its Sweeps test was failing on main before the round's end - out of date, fixed), mkdocs --strict. A follow-up sent to the same worker: the manager's decisions A - E, findings 14, 16, 17, 18. RUNNING: `iv-sceptic`, `iv-shift`, `iv-reports` (follow-up).
- 2026-12-18 IV manager: merged the second half of the performance task (`iv-perf2`, 5 commits). Checks after the rebase (manager): tsc, Vitest 133 files / 853, the comparison suites + `test_iv_perf` + the rule tests 128 passed, the manager's timing probe (a re-ask 0.25 - 0.64 s against a first ask of 6.2 s under load; the 10 really differing signals are now all ranked - the shared-noise fix); the worker's: lint baseline, e2e `test_where_parted` 9, `test_parted_story` 8, the whole `benchmark.py --synthetic --check 3`, mkdocs --strict. RUNNING: `iv-sceptic`, `iv-reports`, `iv-shift` (IV10). Next when `iv-shift` is in: the first ask's speed in `svcore/divergence.py`.
- 2026-12-18 IV manager: the owner asked about two runs that differ only by a shift in time; probed (IV10 in Open specs) and started `iv-shift`.
- 2026-12-18 IV manager: merged the shared-noise fix (`iv-noise`, 1 commit). Checks after the rebase (manager): the six suites 124 passed; the probes in Decisions taken. `nav_fault`: seven measured signals moved by 0.02 - 0.4 s inside their old stated ranges, the ranking's order unchanged (worker). The owner (07:22) asked for an orderly pass over the REPORTS - anything superfluous or needing an update: `iv-reports` started (a survey with evidence, then updates / fixes / provably dead removals; what a saved report may depend on is listed for the owner, never removed). RUNNING: `iv-perf2`, `iv-sceptic`, `iv-reports`.
- 2026-12-18 IV manager: merged the docs (`iv-docs`, 4 commits: `two-runs.md` en + he, 7 pictures from the app, the guide / reports / command line / agents / features / limitations / llms.txt / README). The manager read the page's opening and *How it decides*, looked at the account's picture. Checks: `mkdocs build --strict`, `test_hebrew_glossary` (manager); `test_agent_skills` + `test_cli_api` + `test_launcher` 59, Vitest `GuideDialog.test.ts` 12 (worker). Two layout findings passed to `iv-sceptic` (the notes checkbox in a case row; the A / B headers of the inputs table). RUNNING: `iv-noise`, `iv-perf2`, `iv-sceptic`.
- 2026-12-18 07:05 IV manager: the owner: "go on with everything to the end". Four workers started in their own worktrees (each with its own `node_modules`): `iv-noise` (the common-noise threshold in `svcore/divergence.py`), `iv-perf2` (the rest of the performance task: the frontend's per-render passes, opening files, the story at scale, a thread pool tried, the screen's asks, a benchmark section), `iv-sceptic` (a sceptical user's pass over the whole round in the real app, then fixes; the flaky e2e; the uncertain time's form in the report and the CLI), `iv-docs` (the user docs, en + he, pictures from the app). After them: the comprehensive checks (`quick_check` whole, the whole e2e suite, `[ci]`), then the summary to the owner.
- 2026-12-18 IV manager: merged the committed part of the performance task (`iv-perf`, 6 commits). Checks (manager): `test_iv_perf` + the four comparison suites + `test_transform_steps` + `test_memcache` + `test_stale_data` 132 passed, `test_backend` + the rule tests 75, mypy on the 7 changed modules; the before / after timing in Decisions taken. The performance worker cannot be resumed (stopped); what it left undone is listed there. OPEN: the rest of the performance task; the common-noise threshold; a sceptical user's pass; the flaky `test_clusters_likeliest_first…`; the uncertain time's form in the report and the CLI; the end of the round (the comprehensive checks, the docs page, the summary).
- 2026-12-18 IV manager: merged IV9 on the screen (`iv-5s`, 5 commits; one conflict in `features.css` resolved by the manager - both blocks kept) and the example reports' answer first (`iv-7a`, 6ad6637). The manager looked at the Hebrew screen of `nav_fault`. Checks after the rebases (manager): screen - tsc, lint baseline none new, Vitest 133 files / 850, e2e `test_parted_story` 8, `test_where_parted` 9, `test_cases` 8, `test_cases_report` 2, pytest `test_design_tokens` + `test_hebrew_glossary` + `test_example_data` 12; reports - `test_example_reports_answer` + `test_report_investigate` + the rule tests + `test_agent_skills` 98. The worker's: e2e `test_what_changed` 19, `test_checks_view` 11, `test_welcome_cards` 44; the whole backend suite 3101 passed, 1 failed (the radii, since fixed). The session stopped for some hours (the workers' usage limit; the performance worker stopped in the middle with 6 commits on `iv-perf` and uncommitted frontend edits) - resumed 04:10. RUNNING: `iv-perf`.
- 2026-12-18 IV manager: the whole backend suite run once on main, early (18 min): 3090 passed, 18 skipped, 7 failed (Decisions taken). Merged the IV1b regression fix (`iv-1`, ab59625; `test_backend` 68, 43 files / 557 tests that mention transforms or derived - worker) and IV7b + the cases' follow-ups (`iv-6`, 5807ada). Checks after the rebase (manager): tsc, lint baseline none new, Vitest 132 files / 842, e2e `test_cases` 8, `test_cases_report` 2, `test_report_doc` 8, `test_what_changed` 18 + `test_clusters_likeliest_first_a_plot_beside_each_and_a_tab` which timed out under load (load average 9 on 2 cores) and passed alone on the second run - THE flaky one of this round, to be made robust; pytest `test_my_conditions` + `test_report_freeze_route`. The owner (00:47): the new computations must be efficient and must not slow the app - a performance task started (`iv-perf`). RUNNING: `iv-5s` (the account on the screen), `iv-7a` (the example reports' answer first), `iv-perf`.
- 2026-12-18 IV manager: merged the account in the report part (`iv-7a`, 2 commits). The manager looked at the Hebrew heat map of `nav_fault` and read the Hebrew account. Checks after the rebase (manager): `test_report_investigate` + `test_report_parts` + `test_agent_investigate` + `test_agent_skills` + `test_example_data` + `test_divergence_story` 135 passed, `test_hebrew_glossary`; the worker's: 177 in one run incl. `test_report_final`, mypy, mkdocs --strict. RUNNING: `iv-6` (IV7b + the cases' follow-ups), `iv-5s` (the account on the screen).
- 2026-12-18 IV manager: merged IV6 (`iv-6`, 2 commits; the manager looked at the cases list) and the two-grids fix (`iv-5b`, 300ee2a). Checks after the rebases (manager): IV6 - tsc, lint baseline none new, Vitest 132 files / 832, e2e `test_cases` 6, `test_what_changed` 19, `test_where_parted` 9, `test_compat_157` 13, pytest `test_my_conditions` 2; the worker's also `test_findings_report` 2, `test_link_set` 5, `test_welcome_cards` 44, `test_plot_room` 7 (one `test_what_changed` test failed once under load, unnamed - to watch in the whole suite). Backend - the five suites 98 passed, the manager's probes unchanged, the homework pair: only `y` parts. RUNNING: `iv-7a` (the account in the report part), `iv-6` (IV7b: cases into the report), `iv-5s` (the account on the screen).
- 2026-12-18 IV manager: merged the general account (`iv-9`, 3 commits; a conflict in `results.schema.json` resolved by the manager - both sides' fields kept). Checks after the rebase (manager): `test_divergence_story` + `test_divergence` + `test_agent_investigate` + `test_example_data` + `test_report_investigate` + `test_agent_skills` 125 passed, no xfail left; the accounts on `nav_fault` and the homework pair read by the manager. Found by it: the homework's step `u` "parts" from the interpolation between two time grids - sent to `iv-5b`. RUNNING: `iv-6`, `iv-5b`, `iv-7a` (the account in the report part). Waiting for IV6: the account on the screen.
- 2026-12-18 IV manager: merged the local-noise fix and states by text (`iv-5b`, 931ad3d). Checks: `test_divergence` + `test_divergence_story` (the xfail gone) + `test_agent_investigate` + `test_report_investigate` + `test_example_data` 85 passed (manager, after the rebase); the manager's probes again - no false parting over 8 seeds, the step at 30 s found every time (uncertainty 0.3 - 1.6 s), variable-step grids *same*, the oscillation at 9.96 s. RUNNING: `iv-9` (the brief, general account: `relation`, `jump`, other-field pairs, the renamed guard), `iv-6`.
- 2026-12-18 IV manager: merged the IV9 backend + CLI (`iv-9`, 3 commits, one conflict in the generators' list resolved by the manager: both examples kept). Checks after the rebase (manager): `test_divergence_story` + `test_divergence` + `test_agent_investigate` + `test_example_data` + `test_report_investigate` + `test_agent_skills` 111 passed, 1 xfailed (the level-dependent noise, strict). The contract of `story` is in the docstring of `backend/app/routes/divergence.py` and in `docs/results.schema.json`. RUNNING: `iv-9` (the brief account), `iv-5b` (level-dependent noise, text states), `iv-6` (IV6).
- 2026-12-17 IV manager: merged the IV5 screen (`iv-5s`, 5 commits) and IV7a (`iv-7a`, 3 commits). The manager looked at the screen (en light, he) and at the report (the heat map PNG, the Hebrew page's text). Checks after the rebase (manager): screen - tsc, lint baseline none new, Vitest 130 files / 808, e2e `test_where_parted` 9, `test_what_changed` 19, `test_welcome_cards` 44 (the one that failed once under load passed), `test_link_set` 5; IV7a - `test_report_investigate` + `test_example_data` + `test_agent_skills` 44, tsc, Vitest reportReady / reportDoc 25; the worker's: e2e `test_report_parts` 11, `test_fresh_user` 8, `test_join_recordings` 4, mkdocs --strict, mypy. RUNNING: `iv-9` (IV9 backend + CLI + the example `nav_fault`; the owner added: scheduled gains that differ because of the navigation error), `iv-6` (IV6).
- 2026-12-17 IV manager: the owner described his own case (a navigation model changed, the pitch reached 90 degrees, yaw / roll undefined, the control diverged) - "this should have been automatic". **IV9** added (Open specs, *Added during the round*): the events on the way and one time-ordered account, in the route, the CLI, the screen and the report. IV7 split: IV7a (the report parts `[[parted]]` / `[[changed]]`, RUNNING on `iv-7a`) and IV7b (cases into the report, after IV6). RUNNING: `iv-5s`, `iv-7a`, `iv-9` (IV9 backend + CLI).
- 2026-12-17 IV manager: merged the resolution fix (`iv-5b`, 65b632e). Checks: `test_divergence` + `test_agent_investigate` + `test_example_data` 51 passed, mypy; all the manager's earlier probes again (8 seeds, variable-step grids, the oscillation, the two repros, a float32 pair) - right. 1M samples: 0.34 - 0.49 s a signal.
- 2026-12-17 IV manager: merged IV3 + IV4 (`iv-34`, 3 commits, rebased twice by the manager). The failing IV2 e2e was the test's steps (the hint now asks the Join question), not the behaviour. Checks after the last rebase (manager): tsc, lint baseline none new, Vitest 129 files / 791, e2e `test_link_set` 5, `test_derived_edits` 3, `test_what_changed` 19, `test_made_across` 2; the worker's: also `test_join_recordings` 4, `test_join_visible` 2, `test_which_recordings` 4, `test_compat_157` 13, `test_settings` 3, `test_discoverability` 9, `test_everyday_actions` 9, `test_workflows` 29, parts of `test_features`. A backend bug found by the IV5 screen's needle e2e (a signal resting on a round value gets a huge resolution step) reproduced and sent to `iv-5b`. RUNNING: `iv-5b` (that fix), `iv-5s` (the screen).
- 2026-12-17 IV manager: merged the IV8 follow-ups (`iv-8`: `inputs`, the no-common-name message, `parted --plot`; pytest 68 by the manager incl. `test_agent_skills`; the picture on the example pair looked at - four rows, the uncertainty band covers where each difference really starts) and the IV1 follow-up (`iv-1`: delete with step dependents; tsc, lint baseline, Vitest 24 + 18, e2e `test_derived_edits` 3). `iv-34` (IV3, IV4) rebased by the manager (one conflict in WhatChanged.tsx): tsc, Vitest 787, e2e `test_link_set` 4, `test_made_across` 2, `test_join_recordings` 4 green; `test_what_changed::test_iv2_one_file_of_a_joined_recording` FAILS with IV4 - sent back with two product follow-ups (the "runs" answer saved with the session; a file outside an explicit link set says so). RUNNING: `iv-34`, the IV5 screen (`iv-5s`).
- 2026-12-17 IV manager: merged IV8 (`iv-8`, 3 commits, rebased). Checks: `test_agent_investigate` 10, `test_agent_mcp` / `test_agent_skills` (29) / `test_agent_cli` / `test_cli_api`, the route tests after the move 59, mypy, `mkdocs build --strict` (worker); repeated by the manager after the rebase: `test_agent_investigate` + `test_divergence` + `test_whatchanged_compare` 43; tried by hand: no common names (a clear error, to be made more helpful), `--signals`, `changed`. Python 3.9 not run anywhere in this round (no interpreter): `[ci]` at the end proves it.
- 2026-12-17 IV manager: merged the spread rule (`iv-5b`, fbd08a3). Checks: `test_divergence.py` + `test_example_data.py` 31 passed, mypy; the manager's probes again (8 seeds, the step, variable-step grids, the oscillation now found at 9.95 s ± 0.3). 1M samples: 0.35 - 0.78 s a signal. `svcore/divergence.py` is 650 lines of rules - the docs page must explain the three rules in plain words (end of round).
- 2026-12-17 IV manager: merged IV2 (`iv-2`, 2 commits) and IV1b (`iv-1`, 2 commits). Checks: IV2 - tsc (tsconfig.app.json), lint baseline none new, Vitest 12 files, e2e `test_what_changed` 18 (repeated by the manager after the rebase), `test_conditions` 8, `test_plot_polish` 8, `test_cursor_labels` 5, `test_plot_room` 7, `test_which_recordings` 4, `test_welcome_cards` 43 + 1 that failed once under load and passed alone (to watch in the whole suite); IV1b - pytest 50 + 4, mypy, Vitest files.test, e2e `test_derived_edits` 2, `test_fx_quick_ops` 11; the manager's probe now gets the refusal. Started: the IV5 screen (`iv-5s`).
- 2026-12-17 IV manager: merged the IV5 backend rework (`iv-5b`: 310db11 resolution threshold, 59000ea two regimes). Checks: `test_divergence.py` + `test_example_data.py` 28 passed, mypy (worker and manager); the manager's probes (Decisions taken). The contract is the docstring of `backend/app/routes/divergence.py`. Started: IV8 (`iv-8`); the spread rule RUNNING on `iv-5b`.
- 2026-12-17 IV manager: the owner asked that the manager check the DECISIONS too, and to add what is missing. Probes found: the IV5 backend threshold wrong for noise-free runs (fixed, 5373f87 on `iv-5b`, not merged yet) and then for measured recordings (round 3 RUNNING); a reference cycle through a step on a made signal (IV1b RUNNING on `iv-1`). Spec additions written in Open specs (*Added during the round*): the review rule, IV1b, the Join offer asks (IV4), the IV5 screen's six additions, IV6 / IV7 additions, **IV8** (CLI `parted` / `changed`, MCP, the users' skills). RUNNING: IV2 (`iv-2`), IV3 then IV4 (`iv-34`).
- 2026-12-17 IV manager: merged IV1 (`iv-1`, 3 commits, rebased on main). Checks (worker): tsc, Vitest 14 files / 78, lint baseline none new, pytest 43 + 3, mypy on store.py / analysis.py, e2e `test_derived_edits` 2, `test_fx_quick_ops` 11, `test_what_changed` 16, 12 of `test_features`; repeated by the manager: `test_transform_steps`, `homeRecording.test.ts`, e2e `test_derived_edits`. Wave 1 started: IV2 (`iv-2`), IV3 then IV4 (`iv-34`).
- 2026-12-17 IV manager: merged the IV5 backend (`iv-5b`, 2 commits: `svcore/divergence.py`, `/api/divergence`, the example pair `param_change`). Checks (worker, repeated by the manager): `test_divergence.py` + `test_example_data.py` 16 passed, with the firstchange / compare files 34; mypy on the new files. No e2e (no screen). IV1 RUNNING on `iv-1`.
- 2026-12-17 IV manager: round IV started in manager mode (owner). The spec (Background, Tasks IV1 - IV7, Decisions and rules, Order) put into Open specs, IV1 - IV7 into ROADMAP; no code yet. Wave 0: IV1 (`iv-1`) and the IV5 backend (`iv-5b`) handed to workers.
- 2026-12-17 EX2 (ci / build.yml red on 30ca7534, the v1.58.1 tag): (1) test_package_data's installed copy failed on every runner - /prepare copied the examples' small files with shutil.copy2, which keeps the read-only mode of a read-only install, so the generator could not write over servo_step.checks.json / tolerances.json (also study_cases' scripts and the runEnvelope work copy: unwritable, on Windows undeletable). A real product bug in a read-only install; passed here only because the sandbox runs as root. Fixed with copyfile (content only); reproduced and verified as user nobody: the test from the repository root, and the real PyInstaller build read-only with package_smoke --cli (failed before, green after). The test's read-only tree is made writable in a finally. The MDF4 '_file' line is asammdf's destructor warning in test_can_vector (a PytestUnraisableExceptionWarning), not a failure. (2) make_pypi --check: package_smoke.expected() imported app.routes.fs with the runner's Python (only `build` installed); now reads the ids with ast (standard library), a test keeps it equal to the modules; make_pypi --check green in a venv with only `build`. (3) build.yml's steps read again: relative --start made absolute, the windowed exe gets no --cli, HOME and USERPROFILE set - nothing else found.
- 2026-12-17 REL 1.58.1 prepared on branch `REL-1.58.1` (not pushed, not tagged): 1.58.1 in build.bat, version.py, CITATION.cff, SignalViewer.iss, version_info.txt (four places), server.json (two), install.md; CHANGELOG `## 1.58.1 – 2026-12-17` with highlights; What's new 1.58.1 (wn_1581_1, en + he, Try it: the start page); validation page 32 of 32 (1.58.1). Checks: quick_check all green (tsc, oxlint 140 none new, Vitest 756, pytest 2980 + 17 skipped, mypy); `python -m pytest backend/tests` from the repository root 2980 passed + 17 skipped; mkdocs --strict. e2e: none run in this step (EX ran test_welcome_cards + test_fresh_user).
- 2026-12-17 EX (1.58.1): the owner's report - 1.58.0 installed over 1.57.0, the welcome screen's examples "looked in a folder that does not exist". Root cause: `svcore/chain.py` reads `chain_names.json` at import, and opening ANY file imports it (store.is_discrete -> app.names -> app.thresholds -> svcore.thresholds -> chain); SignalViewer.spec listed data files one by one and never had it (nor `chain_model_template.json`, the GNC examples and Help > Name your signals). Proved on Linux with PyInstaller: the main build and the v1.57.0 tag built the same way fail identically (`No such file ... _internal/svcore/chain_names.json`) - not a 1.58.0 regression; the portable and pip copy whole folders and were fine. The old smoke step only asked `/api/runs`. Fixed: `tools/package_data.py` (spec), `example_data.shipped_dir` (SV_EXAMPLES, else beside the code; a stale SV_EXAMPLES passed over; pip's `signalviewer-cli examples` listed 18 of 20), the update helper's child no longer inherits SV_DIST / SV_EXAMPLES of its bundle, messages that name the missing file. Guard: `tools/package_smoke.py` (every example, Sweeps case, naming, templates, report, LaTeX lookup, `cli guide/examples`) in build.yml for every package, the installed Setup (fresh, and all-users after the upgrade) and the wheel (make_pypi --check); `test_package_data.py` builds a spec-like read-only bundle and runs it from another folder. Ran here: the fixed PyInstaller build read-only from another folder - package_smoke all green, and the 20 cards clicked in the browser all open; backend pytest from the root, mypy; e2e test_welcome_cards + test_fresh_user.
- 2026-12-17 UP + MR manager: 1.58.0 RELEASED by the owner (tag `v1.58.0` on b1af59dd). ci on b1af59dd green (frontend, backend 3.9 + 3.12, the whole e2e); build.yml of the tag green on Linux, macOS and Windows, the release has its 11 files (installer, portables, wheels, latest.json, texbundle). The first tag (129d0032) was moved: one new test opened `app/report_assets/viewer.js` relative to backend/ while ci runs from the repository root (FINB2; found only on GitHub because the local run was from backend/ - run `python -m pytest backend/tests` from the root before a tag). 1.58.0 is not signed (no key yet): the owner makes it with `tools/make_signing_key.py`, signing starts with the next release. Open for the next round: pictures of the scenes changed by the last walks.
- 2026-12-17 UP + MR manager: CODE CLOSED for 1.58.0. Merged since the last line: SEC / SEC2 / SEC3 (the update's integrity, release signature + swap journal, the swap tests on each OS's own paths), SC (scenarios in Sweeps runs), UG (docs/updates.md + Help / About), RP (reports), BC (1.57.0 files open the same; speed), UAT / UAT2 (six stories walked), FINB (both cursors in reports, a required version from the folder, dense lines fast, less JS at start, hidden recordings out of the Inspector), WA (a lane follows its plot's recording; readable names for derived signals), WB / WB2 / WB3 (the updates story walked: 'latest version' said, a damaged / still-copied file named, pip shows only what applies, Next check in Settings, guide links inside the app), WC (Hebrew + small windows: submenus on screen, menu-path arrows, names beside an arrow isolated, chips and the selection bar in a narrow window). Each merge: tsc + mypy green; each worker ran its own Vitest / pytest / e2e files. The whole checks run ONCE now on GitHub: the last merge (WB3) carries `[ci]` (frontend, backend 3.9 + 3.12, the whole e2e); the owner tags `v1.58.0` on it at once (his choice: the tag's build.yml run replaces a manager's dispatch; a failure is fixed forward and the tag moved). Not regenerated here: pictures after PIC2 for scenes changed by the last walks, `06_3d_terrain`, `57_report_latex`, the narrated film.
- 2026-12-17 UP + MR manager: the owner asked what else to verify before the tag ("nothing left for the next version"). Three last workers RUNNING, each fixes what it finds: SEC (`SEC-updates`: the self-update's integrity, the shared folder's trust model, archive traversal, the local API against a web page, injection through names / versions, downgrade), BC (`BC-compat-speed`: real 1.57.0 sessions / templates / autosave open the same in 1.58.0; bundle, start, big recording and Ctrl+K speed against 1.57.0), UAT (`UAT-walk`: six stories by mouse and keyboard in en + he, every CHANGELOG line tried). After their merges: quick_check, the whole e2e, `[ci]`, build.yml again; then the owner tags. build.yml on d3fd233 (1.58.0): green on all three OS.
- 2026-12-17 UP + MR manager: merged EF2 (A − B in pairs within one file back in Ctrl+K; four e2e files up to the new menus), PIC2 (pictures again, 79_chip_menu new), REL (1.58.0 prepared) and EF3 (the `?` shortcut swallowed its key; `test_report_mixed` races). The whole e2e suite, third pass on 435fb78: 146 / 148 files, 909 tests passed; the two failing files fixed and green 10 times in a row. Pushed with `[ci]`; build.yml dispatched on the release commit. The owner tags `v1.58.0`.
- 2026-12-17 REL158 release 1.58.0 prepared on branch `REL-1.58.0` (not pushed, not tagged): the version in build.bat, version.py, CITATION.cff (date 2026-12-17), the installer's two files, server.json, install.md; CHANGELOG `## 1.58.0` rewritten from the merge-by-merge lines into one section (Highlights; The app updates itself, Several recordings, Plots and recordings every day, Measure / find by hand, Vectors / attitudes / delay / frequency response, Finding what the app can do, Fixed - each behaviour said once, as it is now); What's new 1.58.0: 31 lines, updates / Ctrl+K / colours by recording / joining / quick operations first, eight new; README (en + he: several recordings, work by hand, updates install themselves, 20 examples, picture 72), features (an Updates section, Help → Newer versions no longer says the app never checks, Ctrl+K, pictures 71 / 72 / 73 / 75 / 76), limitations (only the updates' choices left: no code signing, no delta updates, pip shows the command, a source checkout never checks - the macOS note moved to install.md), install (test counts), command-line (the palette); validation page (32 of 32, 1.58.0), the live reports made again. Checks: quick_check all green (tsc, oxlint none new, Vitest 712, pytest 2830 + 20 skipped, mypy) - its first run failed `test_concurrency::test_a_report_never_holds_a_plots_slot` under the load of the e2e run on main (the plots' order is the thread pool's; now compared as a set); mkdocs --strict. e2e: none run here (the manager runs the whole suite: 914 tests in 148 files).
- 2026-12-17 UP + MR manager: merged FX2 (join / split recolours the plots in the same Undo - `changeGroups`; "לשונית" with `test_a_tab_is_lashonit`; notices by key `ToastWords`; the chip's ▾). The whole e2e suite, second pass on 979ba48 (before FX2): 141 of 145 files green; failing `test_capabilities` (1), `test_maps_names_pairs` (1), `test_signal_pairs` (1), `test_workflows` (2) - worker EF2 (`EF2-e2e-fixes`); the menu pictures regenerated by PIC2. NEXT: those files green, then `[ci]`, build.yml, release 1.58.0.
- 2026-12-17 UP + MR manager: merged ANC2 (angles by atan2 - macOS arm64 failed `quat_angle(q, -q)`), PIC (every README / docs picture again, scenes 71 - 78 new; kept old: 06, 57, the narrated training film), DS2 (menus in groups, every ability registered; `PENDING` / `NOT_YET_FILES` empty), FX (joined recordings renumbered A, B, C with `markHand`; the frf note; the Inspector's Palette button). quick_check on 9714754: all green (Vitest 708, pytest 2825). build.yml on a81b566: Linux and Windows GREEN (every update step), macOS failed only the angle test (fixed by ANC2). RUNNING: FX2 (plots recoloured after a join, Hebrew לשונית, an untranslated notice). NEXT: the menu pictures again (`SV_CHROMIUM=/opt/pw-browsers/chromium python tools/make_readme_media.py --only 20 47 53 65 71 72 74 75 76`), the whole e2e, `[ci]`, build.yml, release 1.58.0.
- 2026-12-16 UP + MR manager: merged DS1 (the command registry and Ctrl+K in both languages, the selection bar, tips, How do I, What's new; Vitest 708, `test_discoverability` 4). DS2 (menus restructured, every ability registered) RUNNING on `DS2-menus`; after it: pictures (skill `sv-media`), quick_check, the whole e2e, `[ci]`, build.yml (running on a81b566), release 1.58.0.
- 2026-12-16 UP + MR manager: merged BF2 (Git Bash rewrites no arguments in the build job; build.yml dispatched again on a81b566 - the run before it: Linux and macOS green, Windows stopped at ISCC `//O`) and EF (the 7 failing e2e files: `DecisionFrame` set the theme on a frame without `<html>` and unmounted the app - fixed; the top row with the version chip at 1280 / 800 px - the name beside the logo hides below 1366 px; `test_less_clutter` 59 -> 62 controls on purpose; `test_workflows` waits for *On which recordings?*). Each of the 7 files green three runs in a row.
- 2026-12-16 UP + MR manager: merged ANC (vectors and attitudes: `svcore/vectors.py`, `sigfuncs.py`, 22 formula functions, the derived op `vector`, `Workspace.attDefs` and `Plot.frf` optional, `POST /api/frf`; conventions: Hamilton, scalar first, v_ref = R v_body, "321" = Rz Ry Rx). Backend 2814 passed by the worker; `test_fx_quick_ops` 11. Still running: DS1, EF; then DS2, pictures, the final checks.
- 2026-12-16 UP + MR manager: merged ANB (the span's analyses, Compare between the cursors, Link X on every tab, the same signal from another recording; `test_span_menu` 7, `test_compare_diff` 2). CORRECTION to the line below: the first whole e2e pass on 6ca4616 had failures in 7 of 145 files - `test_calm_screen` (3), `test_less_clutter` (1), `test_sweeps_across` (1 + 1 error), `test_sweeps_assumptions` (1 + 1 error), `test_sweeps_flow` (1), `test_welcome_cards` (1), `test_workflows` (1: Quick look now opens *On which recordings?*) - worker EF (`EF-e2e-fixes`) fixes them.
- 2026-12-16 UP + MR manager: merged ANA (measure and find), BF (the three build.yml failures: BCJ2 packages, the Windows `test_update_helper` fake, 10 mypy errors under mypy 2.5.0; three more fixes in the installer steps) and LY4 + LY5 (ten everyday actions; `Plot.rowSpan / colSpan`, `ws.recordingOrder` optional). tsc + mypy green after each. The whole e2e suite, first pass on 6ca4616: 145 / 145 files passed (to be run again at the end). The discoverability audit is back; DS1 (the foundations) is running. e2e by the workers: `test_everyday_actions` 9, `test_features` 131, `test_plot_layout_keep` 4, `test_cursor_labels` 5, `test_conditions` 8.
- 2026-12-16 build.yml run 49905095009 FAILED on all three systems: macOS - the real update could not extract the `.7z` (py7zr does not read 7-Zip's BCJ2 filter; Linux would fail the same way); Windows - `test_update_helper.py` two "folder in use" tests; Linux - mypy, 10 errors in files nobody changed (a newer mypy / numpy in CI than here). Worker BF (branch `BF-build-fixes`) has the three logs. The owner asked for an audit of working by hand with recordings (measuring, finding, comparing, vectors and operations) and to build it in this version: an audit agent verified 14 gaps and 6 bugs in the code; workers ANA, ANB, ANC (ROADMAP AN; branches `ANA-measure-find`, `ANB-span-compare`, `ANC-vectors-ops`). Running: LY4 (+ LY5), BF, ANA, ANB, ANC, and the first full e2e pass.
- 2026-12-16 The owner: nothing is left for a next round - whatever comes up is fixed before the release. LY5 (spans, several selected plots) added to worker LY4 (same branch `LY4-audit-list`). build.yml started by hand on 6ca4616 (run 49905095009) for an early answer on the real updates; the whole e2e suite started on 6ca4616 (a first pass; LY4 / LY5 merge after it ends, then the files they touch and the failed ones again).
- 2026-12-16 UPl merged (the nine items of "no limitations"); tsc, mypy green. Run by UPl: backend 125, Vitest updates 38, e2e test_updates 19, mkdocs --strict. NOT proved here: the installer kind's PowerShell script (no pwsh in the sandbox) - build.yml's new steps (an all-users install updated elevated, the `.old` backup, "extracted by the app") are its first run. Running: LY4. Then quick_check, the whole e2e, pictures, [ci], build.yml, 1.58.0.
- 2026-12-16 LY merged (LY1 - LY3); tsc, mypy green. Run by LY: Vitest 626, e2e test_plot_layout_keep 4, test_features 131, test_plot_menus, test_plot_room, test_flat_line_solo, test_aligned_plots, test_file_colours, test_checks_view, test_template_tabs, test_which_recordings, test_compare_diff, test_fresh_user, test_welcome_cards, test_template_groups - all passed (its test_what_changed failure was the test MRp fixed, merged after it branched). The audit's list goes to worker LY4 (branch `LY4-audit-list`); left for the owner: acting on several selected plots at once (L), a plot spanning a whole row (the grid has no spans).
- 2026-12-16 MRp2 merged (the two items MRp left: `colorLinesQuietly` at open with a file missing; `fileMark` gives a member the joined recording's tag and colour, `set_mark` stores it on the first file). Vitest 614, e2e test_mr_colours 8, test_which_recordings 4, test_join_visible 2 (run by the worker).
- 2026-12-16 MRp merged: `svcore/palette.py` (one Python palette, `test_palette.py` compares it with the TypeScript constants), the stage bar's *Add states to the tab's strip…*, `ovHidden`, `signalInRecording`, closing the last tab keeps the workspace (a real bug), `colourFlows.test.ts`. Run by MRp on its build: e2e test_mr_colours 8, test_strip_rows 4, test_join_visible 2, test_what_changed 15, test_fx_quick_ops 7, test_overview_strip 4, test_tab_band 3 - all passed; Vitest 610; pytest 2738. Sent back to it (the owner: no limitations left): a session opened with a file missing keeps colours by recording; a file inside a joined recording shows its own colour in *Which recordings?* / Compare. For the owner: built-in / example templates that set their own colours (command grey, measured orange) keep them.
- 2026-12-16 The owner, before the full run: "do not leave limitations - solve them" (worker UPl, branch `UPl-no-limitations`) and two findings on plots - remove a plot completely; a layout change must keep plots in their column (worker LY, branch `LY-plots-layout`, ROADMAP LY1 - LY3). Running: MRp, UPl, LY. Then: merge, quick_check, the whole e2e, pictures, [ci], build.yml, 1.58.0. (frontend/node_modules of the main checkout was found emptied - workers link to it; reinstalled with npm ci; workers are told never to npm ci through the link.)
- 2026-12-16 Stage 3 GREEN on 0ce810a (quick_check: tsc, lint none new, Vitest 602, pytest 2730 + 20 skipped, mypy). The owner asked to close what else is important before the full run: UPp merged (cleanup of `updates/<v>/` and `helper/`, `<meta name="sv-version">` + the window title, `offer.needsAdmin` / `adminPath`, a generation counter for a folder changed during a scan, state `updating`, `updatesLastFor`; e2e test_updates 16 / 16, backend 108, Vitest 604); MRp running. Left by UPp: a portable folder open by two Windows users fails with "in use" and rolls back; a failed update's package stays until a newer version runs.
- 2026-12-16 MRi merged: dense lines at their width, *Highlight* in the legend's right-click, a template's automatic colours no longer kept "together", `colorByFile` / `contrastColor` removed, *Join* in *On which recordings?*, the Hebrew glossary; two bugs found by its e2e and fixed (a session opened over open files did not apply the saved colours - `routes/session.py`; Enter in Ctrl+K answered the new dialog). Run by MRi: Vitest 598 / 598, e2e test_mr_colours 8 / 8, test_needle 2 / 2, test_which_recordings 4 / 4.
- 2026-12-16 Stage 3, first run: tsc ok, lint 2 new warnings (both fixed by UPi), Vitest ok, backend pytest 2727 passed, 1 failed (`test_hebrew_glossary`: אות in he/templates.ts, he/signals.ts, GUIDE.he.md - with MRi), mypy ok. UPi merged: the page asks again while the check is pending (3, 4, 5, 8, 10 s), the question's folder filled when the suggestion arrives, an unwritable app folder said at *Update now*; e2e `test_updates.py` 15 / 15 twice (run by UPi). Left: the rights check is at *Update now*, not at the offer; a folder changed in Settings during a running check keeps that check's result until *Check now*.
- 2026-12-16 W9b merged (MR11 docs: GUIDE en + he with "One flight in several files", features, the investigate tutorial, examples). Out-of-date pictures listed by it (the palette changed every picture with a line; clearest: 00 hero, 03, 15, 20 - 24, 32 / 33, 42, 43, 47 film, 49, 66, 01, 02, 12, 27, 07, 31, 61, 11, 17, 18, 48, 50, 64, the welcome cards, 69) - a pictures worker after MRi. Sent to MRi: *Join* in the *On which recordings?* dialog, the Hebrew wording (סיגנל not אות in `mrf*` / `mro*`; איחוד not חיבור for Join).
- 2026-12-16 W9a merged (UP8 docs). It found, for the owner / follow-up: an install for all users (Program Files) cannot update without administrator rights - the update stops with "cannot write"; builds from `build.bat portable` / `onefile` are kind "unknown" and never checked; the hint `upgHowHint` still said "once at each start" (sent to UPi); Inno does not put back files it replaced when Setup fails.
- 2026-12-16 W4 merged (MR1 - MR4; one conflict in the ui slice, both kept); tsc and mypy green. ALL of W1 - W8 are on main. Now: stage 3 quick_check; workers MRi (the dense fast path at the line's width, *Highlight* in the legend's right-click, leftovers of the old colour functions), UPi (the updates page against the merged backend), W9a (updates docs), W9b (MR docs).
- 2026-12-16 W1b merged (UP2b: the check at most once in 24 h, only in a background thread with a hard limit, no request touches the folder, back-off 24 h then weekly after three failures); 74 backend tests, mypy green. Follow-up worker UPi: the page with `why: pending`, the question's pre-filled folder while `suggestedFolder` is still null, `SV_UPDATES_DELAY=0` in `test_updates.py`.
- 2026-12-16 W5 merged (MR5, MR6) and W3 merged (UP3, UP3b, UP4); conflicts only in append blocks (ui slice, Dialogs, CommandPalette, index.css, api.ts, i18n) - both kept; tsc and mypy green. For W9: the text `releasesOpened` ("the app itself never checks the internet") is no longer true for users who chose online. For the full e2e: `test_updates.py` (14), `test_strip_rows.py`, `test_join_visible.py`, the changed `test_overview_strip.py` / `test_tab_band.py`. Watch: the version chip moves the area buttons ~50 px; Ctrl / Shift + click on a file row now selects instead of folding.
- 2026-12-16 W8 merged (MR9, MR10; one conflict in `store/slices/ui.ts` with W7 - both kept); tsc and mypy green. e2e `test_fx_quick_ops.py` (7) runs first in the full suite; it assumes a file's signal rows are unfolded when selected through `listSel`. W8 adds lines through `actions.addSignal(s)` - their colours follow W4's rule once merged.
- 2026-12-16 W2 merged (UP5 - UP7: the helper with rollback, the installer's record, build.yml's update tests per system and `latest.json`, skill sv-release); 18 unit tests, tsc and mypy green after the merge. Only build.yml can prove: py7zr with symlinks / permissions on macOS, the folder rename on Windows, the hidden PowerShell and Setup's exit code. py7zr is now a dependency of the pip packages too (owner: final summary).
- 2026-12-16 W6 merged (MR7) and W7 merged (MR8); tsc and mypy green after each. The owner added UP2b (the updates check rare and never slowing the app) - worker W1b, branch `W1b-rare-check`. For the full e2e: `test_what_changed.py::test_clusters_likeliest_first` and the join test (W6), `test_which_recordings.py` (W7) run for the first time.
- 2026-12-16 W1 merged (UP1, UP2: `app/updates.py`, `app/routes/updates.py`; 67 unit tests green, mypy Success after the merge). Left for the end: with `--no-open` nothing watches `updates.QUIT`; `GET /state` lists the installer's source folder each time (a dead share could be slow).
- 2026-12-16 UP / MR stage 0: the run file `docs/dev/RUN_UP_MR.md` (the manager, both specs), the rows in Current state, ROADMAP UP1 - UP9 and MR1 - MR11, the owner's addition UP3b (the version shown in the app).
- 2026-12-16 RG12 release 1.57.0 prepared: versions (build.bat, version.py, CITATION.cff, the installer's two files, server.json, install.md), CHANGELOG highlights, validation page (32 of 32), mkdocs --strict. The whole e2e suite one file at a time: 818 passed, 7 failed, 1 skipped - test_chain 1 (the bridge example's two recordings now get RG8's per-flight layout: the test follows it), test_welcome_cards 6 (RG4's example not counted - 20 cards, its card picture made with `make_readme_media.py --only examples`; and a real bug: a perfect clock's intervals (20 ms ± 3e-12) broke `plotgrid.histograms` - one bin around it now, test_plotgrid / test_report_messages); both files re-run alone: 4 / 44 passed.
- 2026-12-16 RG12 quick_check all green (tsc, oxlint, Vitest 534, pytest 2623 + 20 skipped, mypy). e2e test_join_recordings found two bugs, fixed forward: the offer's Join of three sets was three Undo steps (`recGroups.joinAll`: one), and `readyReports` sent only part of the choice - the flights ticked and (since TM4) the map's profile never reached the server. The example page `docs/examples/gnc-split(.he).md`, the example counts (20), README (en + he), limitations.
- 2026-12-16 RG12 (part) quick_check found RG4's example missing from the demo guide and the examples' menu test (Vitest 3 failed): the gncSplit demo line (join the scenarios, then Flight end to end; en + he) and the menu's order fixed forward. New e2e `tests/e2e/test_join_recordings.py`.
- 2026-12-16 RG11 the reports in a lane of their own (`heavy(lane="report")`); `tools/report_speed.py`. Measured (warm): every example's ready report 0.6 - 3.6 s, the slowest part the first chain part (0.97 s, three flights); /api/data 5 ms before, 20 ms median while the three-flight report was made (longest 0.2 s: a GC pause in matplotlib's 3D fallback picture). test_concurrency (3), mypy.
- 2026-12-16 RG10 the Sweeps report by the question's shape (the best N with each limit's distance, the Pareto front, the best of each option, another assumption; the details folded at the end). test_report_sweep_part (9), study report / options / transfer / agent sweeps / examples (70), mypy.
- 2026-12-16 RG9 the messages report: the totals (per stream and all) and three histograms (the interval per type, request -> answer, a message's duration). serial_link link_tx_rx.csv: HTML 1.6 s. test_report_messages, test_bytestream (36), messages / channel / examples (138), mypy.
- 2026-12-16 RG8 several flights: each its own section (`| of NAME`), then *Comparison of the scenarios* (`[[chain scenarios]]`: conditions, stages side by side, what changed most; the tracks together; the signals that differ); the library's flight ticks. gnc_split (3 flights, 15 files): HTML 7.1 s. test_report_flight (6), autoreport, chain / report tests (299), mypy, tsc.
- 2026-12-16 RG7 the sensors three in a row against the navigation, each solution 3 x 2 against the 6-DOF (`reportparts_vectors.py`). gnc_split nominal: Flight end to end HTML 3.1 s warm, 2.6 MB (31 plots more). test_report_flight (4), test_chain* / test_report_* / autoreport (287), mypy.
- 2026-12-16 RG6 `[[trajectory | 3d]]` - every object of the recording in one 3D scene with the state changes; in Flight end to end. gnc_split nominal: HTML 12 s cold (2.2 MB with the scene), PDF 7 s. test_report_flight (2), test_autoreport, tsc, Vitest reportReady.
- 2026-12-16 RG5 the ready report *Flight end to end* (the title with the recording's files and span; the trajectory, 6-DOF, sensors, navigation, guidance, control in that order; a folded section's gist its own: the profile line once, a plot's title skipped). Made on gnc_split nominal (joined) in 16 s cold. Backend test_autoreport, test_chain_profile, test_report_doc, test_report_*, test_chain* (268), tsc.
- 2026-12-16 RG4 the example gnc_split (3 scenarios x 5 files) and `report --group`. The CLI's report of nominal_*.csv: joined, 14 parts. quick_check (RG3) all green; backend test_recgroup (10), test_backend examples, test_agent_skills (29), tsc. The owner (2026-12-16): build every task, the whole checks once at the end - per task only the task's own tests.
- 2026-12-16 RG3 the UI of joined recordings (recGroups.ts, JoinDialog, file menu, badges, session restore, en + he). tsc, Vitest recGroups (2). Its e2e comes with RG4's example (test_join_recordings).
- 2026-12-16 RG1 + RG2 the joined recording in the backend and its detection (svcore/recgroup.py, Store.set_groups / collapse_groups / group_suggestions, PUT /api/groups, GET /api/groups/suggest, Run.beside). The GNC example split in 5 files at two rates: joined, `scan` finds the chain on the one recording (no file alone has it). Backend test_recgroup (8) + every store / report / chain / session / files test (972), mypy.
- 2026-12-15 REL 1.56.1 prepared (SK1, SK2): the whole e2e suite (137 files, one per process): 822 passed, 1 failed, 1 skipped - test_rl_loading once (the file-dialog race seen in 1.56.0's round; alone 6 / 6 green, nothing of SK touches it - left open: watch whether it comes back under the full suite's load). quick_check green (SK2), mkdocs --strict, the version tests; ci by `[ci]`.
- 2026-12-15 SK2 a newer Sweeps question stops the one before: check_cancelled between the answer's parts, lanes on the page (answer, runs to draw). SK1's e2e on main: the 12 Sweeps files + test_needle + test_settings, 115 passed. SK2: quick_check, Vitest lanes, backend test_sweep_kept; e2e on main (1a414a6): test_sweeps_big_table 7, test_sweeps_flow 41, test_sweeps_charts 9 - all passed.
- 2026-12-15 SK1 Sweeps: what a goal's limit does not change is kept per prepared table (outputs per set, worst cases, the flat spread, the grid; stability vectorized), answers shared by every view (8 per table). 2 M runs × 34 outputs: a new limit 2.9 s -> 0.07 s; 100 000 sets 10 s -> 0.15 s. Audit of the rest: the page asks once per change (200 ms debounce), the summary is not asked on a limit, `_dists` was already kept. Backend test_sweep_kept + the whole backend suite, mypy, quick_check; e2e: the Sweeps files (Log below).
- 2026-12-15 AF6 release 1.56.0 prepared: versions in every file, CHANGELOG with highlights, README (en + he) / features / limitations reviewed, validation page, live reports regenerated, no new pictures (the screen gained one library entry). The whole e2e suite (137 files, one per process): 819 passed, 1 failed - test_rl_loading, a race in the test (goto_folder waited for the typed box, not the server's listing; fixed, 5 / 5 green, the 8 files using it that ran before the fix re-run green); quick_check green; ci by `[ci]`.
- 2026-12-15 GN3 guidance per mode: svcore/chain_guid.py (pure), chain.guidance_modes / command_limit / moving_target; the mode × loops table and the changes table in [[chain guidance]] (en, he); accErr (thresholds, Settings, i18n, report_words; e2e count 62). The acceleration loop's axis (body or path, its sign) is chosen by the fit - gnc_end_to_end's gdn.acc_y is path-lateral. Found on the way: a heading command's jump wrapped; a held setpoint / a sine's crest is not "at its limit"; a copied channel gets no limit. copter_flight.bin: only the modes row added (6 segments, one chain). Backend test_chain_guid (7) + chain / gnc / thresholds.
- 2026-12-15 GN4 control per mode: svcore/chain_ctrl.py (pure), chain.pid_groups / control_modes; the control modes per guidance mode (table), a PID element per recorded P/I/D/FF group (shares, wind-up = doubt, resets at mode changes), throttle ↔ pitch coupling (an observation, ok). gnc_end_to_end: one control mode (attitude → rate → surfaces + energy → throttle) in all 7 segments, coupling r 0.97; no PID terms recorded yet (GN8 adds them). Backend test_chain_ctrl (5) + chain / gnc / report; e2e test_chain after GN3: 4 passed, test_thresholds 2 passed.
- 2026-12-15 GN5 the mixer's round trip: svcore/chain_mix.py (pure), chain.mixer_round_trip / body_rates; the model's mixer as a matrix or as motor geometry (`mixer.<name>.x / y / spin`, its pseudo-inverse), compared up to each axis' scale; a model without one: "not checked: the model has no geometry" + what to add; mixLeak (thresholds, Settings, i18n, report_words; e2e count 63). gnc_end_to_end: round trip sound, against the model not checked (no geometry yet - GN8), signs not judged (its rates do not follow the mixer's commands - R² 0.11; GN8), roll given up at the stops (68.9 % achieved). Backend test_chain_mix (7).
- 2026-12-15 GN7 frequency sweeps: svcore/chain_freq.py (pure), chain.sweeps, [[chain response]]; 5 thresholds (e2e count 68). Found on the way: a loop swept past its bandwidth was "off its command" - the sweeps are now judged first and a swept loop's tracking outside the sweep (1 s before, 2 s after). The margins come from the closed loop only when its low frequencies are at 0 dB (unity feedback); otherwise said. Not the app's Sweeps area (words say "frequency sweep"). gnc_end_to_end and copter_flight.bin: no sweep (GN8 adds one). Backend test_chain_freq (7).
- 2026-12-15 GN8 the example: gnc_end_to_end regenerated (ekf.* with its roll in radians and a reset, a frequency sweep, MANUAL / ATT_HOLD command chains, the model's mixer); its written report (en, he) updated - the MANUAL sentence no longer subtracts a command that is not recorded. Now 7 off (+ ekf). Every GN check finds something there except the mixer's signs (its body rates do not answer the mixer - R² 0.11: "not judged", said). Backend test_gnc_example / test_chain updated.
- 2026-12-15 GN8b the chain by the platform's profile: svcore/profiles.chain_limits (the kind's REV B3 preset - aircraft / UAV -> aeroplane, drone -> multirotor, missile, ship / vehicle -> ground - then the profile's own roll, pitch, load, alpha, speed; not asked: alpha / load not judged; a kind that does not fly: no ground check, no fall at the end) and mixer_fits (a V-tail is no drone's: a doubt). run_chain(profile=): the document's [[profile X]] (also /api/chain's `profile`); only a CHOSEN profile changes the bounds and only when neither Settings nor a thresholds file chose a vehicle; a guess is one line ("the names suggest ... write [[profile X]]") - found on the way: profiles.guess called the GNC example a missile (alpha + nz) and would have hidden its planted alpha; an airspeed sensor without Mach is now a UAV. The app's chain panel does not send the map's icon yet (frontend; noted for the owner). Tests test_chain_profile, test_profiles.
- 2026-12-15 AF5b TM notes: an oscillation's peak to peak with its unit; Method says a stretch outside ends at the first sample back inside (the convention kept: each sample stands until the next). test_tm_notes (5).
- 2026-12-15 AF5 TM reviewers' notes part 1 (signoff.md): "|pitch| at most 45" showed the limit -45 (the nearer side) - a symmetric range is one limit now; results.json measured / limit / margin to 6 significant digits; the tracking words with their unit (autocheck vals `u`; a name that is its unit - RPM - read as rpm; the chain's `follows` too); old findings without `u` read as before. Backend test_tm_notes + 458 health/autocheck/chain/report/verdict tests, Vitest 529, mypy.
- 2026-12-15 AF4 (INS1) the IMU alone against each navigation solution: chain.imu_alone + chain_nav.drift, an element per solution (observation; doubtful above biasAcc - reuses the accelerometer-bias threshold, no new one), [[chain imu]] + library entry (en/he), method words. gnc_end_to_end: ins 14 m after 60 s (bias 0.003 m/s²), ekf 5 km - doubtful (its roll in radians, GN8's planted fault). No other example has an IMU and a solution (nothing added there). Backend test_chain_insalone (7) + chain/report/gnc/thresholds (242), mypy, tsc, Vitest.
- 2026-12-15 AF3 (BR1) Word's header: logo + organisation, title, Page N (PAGE field) on every page, signed or not, Hebrew a bidi paragraph; backend test_report_brand + every docx/word test (35); rendered with LibreOffice (en, he: title in the middle, page at the end).
- 2026-12-15 AF2 End to end sends the map's kind (mapProfile.ts: mapProfile + mapKinds, shared with the report library; api.chain profile); backend test_chain_profile, Vitest reportReady, e2e test_chain (sets the objects to drone, the chip again, the request carries profile drone). limitations.md line removed.
- 2026-12-15 AF1 one document finds the chain once (reportparts_chain.doc_chain, memo per expand_all): the cause of GN10's 40 s preview was 22 run_chain calls (one per [[chain ...]] part of the ready report and the example's own text), not the notes. Replayed request: 15 s -> 3.7 s, same page. Backend test_chain*, test_report*, test_gnc_example, test_thresholds (234); e2e test_chain (its long wait removed).
- 2026-12-15 GN10 release 1.55.0 prepared: version in the seven files, CHANGELOG highlights, README (tour, GNC paragraph, Hebrew), docs/features.md, docs/limitations.md (margins only with unity feedback, mixer signs need body rates, the app's panel does not send the icon's profile), docs/reports.md ([[chain]] row, [[chain response]] row), validation page. No picture changed (the interface added one library entry). Whole e2e suite one file at a time (137 files): 133 green at once; test_chain, test_welcome_cards (stale since GN8), test_thresholds (GN8b's guessed-profile line came before the Settings line: a guess now goes last) fixed and green; test_what_changed failed only beside quick_check, green alone. quick_check found test_naming_recording (END_TO_END is the app's header again; the example adds `lanes` itself, bytes unchanged) and test_thresholds (a guess line on the defaults is allowed). The suite found test_chain stale since GN8 (7 errors, MANUAL now has no command chain - '2 different command chain(s)'); and the ready End to end's first preview takes ~40 s in the app with 29 marked events (each a plot in [[findings]] / [[notes]]; the command line renders the same doc in 8 s) - the test waits for it; follow-up: render the notes' plots once / in parallel (noted for the owner). Running the backend tests beside the e2e suite: give them their own --basetemp (each pytest prunes /tmp/pytest-of-root).
- 2026-12-15 GN9 a real log stays honest: copter_flight.bin's automatic report against GN0's (same command): no new finding; added rows all sound - BARO[0].Alt ↔ GPS[0].Alt (heights from different origins, 198 m: baro above home by design), Guidance modes (6 segments, one chain), units rows, Control "control modes" - whose words said "→ surfaces" for a multirotor: now "→ actuators" (generic); one suggestion line (the names suggest a multirotor drone). No truth is invented: the 6-DOF stage says what to record and that a flight log has none ("record a simulation, e.g. ArduPilot SITL: SIM / SIM2", en + he). ardupilot_lanes.csv, uav_flight.csv: nothing off.
- 2026-12-15 Owner: can the report fit itself to each platform of the map's icons? TM4's [[profile]] does; the chain does not read the profile yet -> GN8b (open spec), before GN10.
- 2026-12-15 GN6 units, frames, wrapping across the chain: svcore/chain_units.py (pure), chain.units_across (chain_names `same_quantity`). A height's different origin is an observation (sound) unless a command and its measured value differ so; a loop's delay stays its tracking's, a sensor's its sensor check's (no double finding). gnc_end_to_end: 3 + 7 + 6 + 8 pairs agree (GN8 plants a deg/rad mix-up). copter_flight.bin (GN9 honesty): new sound rows only - BARO[0].Alt ↔ GPS[0].Alt 198 m apart (baro above home, by design: an observation, not a finding), units rows in Guidance / Control. e2e after GN5: test_thresholds 2, test_chain 4 passed. Backend test_chain_units (9).
- 2026-12-15 GN2 navigation in full: svcore/chain_nav.py (pure); check_navigation places NED / ENU / ECEF solutions on Earth (objcompare.position) - XKF1 / NKF1 lanes now checked; velocity / attitude vs truth judged (navVelErr, navAttErr), drift, resets (navJump), spread + active lane, innovations / test ratios (innovShare; words nav_health); IMU axes vs truth body rates / specific force (biasGyro, biasAcc), magnetometer x/y/z as a heading (mag_axes), scale factor on every sensor (scaleErr), unit factors said (unit_factor - GN6 builds on it). Tables in [[chain navigation]] / [[chain sensors]] (en, he); [[chain method]]. Backend test_chain_nav (6) + chain / gnc / path / thresholds / autoreport; quick_check; e2e test_thresholds count 61.
- 2026-12-15 Owner (in Hebrew, during GN2): "a section for the author's details, a logo, a title on every page?" - already there (TR20): Settings ▸ Reports ▸ *Sign the reports* (logo, organisation, author, a footer line) on every page of PDF / Word / the page; the PDF has the report's title and the page number in each page's header. Gap found: Word's header has the logo and organisation but not the report's title or a page number - task BR1 below (after GN, unless the owner wants it first).
- 2026-12-15 GN1 path against waypoints: svcore/chain_path.py (pure), chain.path_check (a list or held waypoints; reached / skipped / order / altitude at arrival with its frame found from the data / cross-track / a circle against its own centre and radius - a turn that ends at its waypoint is not a loiter around it / the mission's sanity), path_element, the waypoint table in [[chain guidance]] (en, he), thresholds wpAltErr / orbitErr (thresholds.py, autoSettings.ts, i18n, report_words), [[chain method]] words. gnc_end_to_end: the orbit now judged (1.32 m RMS of its own circle). Backend test_chain_path (7), test_chain, test_gnc_example, test_thresholds; quick_check.
- 2026-12-15 GN0 audit: the auto report on gnc_end_to_end, copter_flight.bin (= examples/ardupilot), sim_vs_flight; the table in the GN spec. Found: SITL `SIM` is the truth already; XKF1 / NKF1 lanes (NED + ORGN) detected but never checked (navNoLla) - GN2 starts there; ArduPilot `CMD` not read as waypoints - GN1 reads it; SIDD / SIDS verified, read nowhere - GN7; sim_vs_flight has no chain by design (FI 6). No code changed.
- 2026-12-14 SR (owner's findings on the PID example, in Hebrew): SR1 safe file name in the save dialog (fileName.ts); SR2 Reset -> Start over (loop.start_over, round folders to next/old_<date>) + the tour skips rounds run; SR3 a group click sets Show; SR4 *Run these N as the next round* (manual {sets}); SR5 limits-only goal, a goal per progress point, converged per goal; SR6 launcher.commands per way to run (schema); SR7 results-folder line + time limit tip; SR8 Space reads a typed envelope (start grid went over 0..1). Answered: the merged table is next/collected_<table>.csv. Checked by hand in the browser (start over, Fail group, suggestions sent as round 2). Backend loop / sweeps / study / launcher / run_pool / genetic suites (219), quick_check green (tsc, lint, Vitest, pytest, mypy); e2e test_sweeps_groups, test_study_envelope, test_study_loop, test_study_demo, test_sweep_cases, test_sweeps_flow (75 passed). Not run: the whole suite (end of the round).
- 2026-12-14 SR10 (owner: a clear place for the best run that holds every condition): BestRun card at the top of Next and on Results with no table open, *See it in Results* pins the set in the merged table; *Open every round's runs* on the empty Results. e2e test_sweep_cases (17), test_study_envelope, test_study_loop (10) passed; quick_check green.
- 2026-12-15 SR9 (Suggested runs on a study's table use its envelope: study_path -> Space; edge / best found 0 on a spread table, gaps off the envelope) + SR11 (a round that comes back shown in Results: round 1 with a goal, later rounds a notice with Show in Results, by itself only on the study's own empty pages); test_goal_before_any_run updated for SR5 (a limit alone is a goal - it broke with a50be8e). test_loop + sweep suites; e2e test_sweep_cases, test_study_loop, test_sweeps_workspace, test_sweeps_flow, test_study_common, test_study_envelope, test_study_demo; quick_check.
- 2026-12-14 REL 1.54.0 prepared: the whole e2e suite one file at a time (137 files: 820 passed, 1 skipped; test_auto_report looked for "The answer:" from before TM - now the question line - fixed, 2 passed); docs/install.md browser test count; features.md names the try-it; docs/dev/OUTREACH.md the owner's steps (topics, PyPI 1.54.0 check, MCP Registry, lists, posts). Not tagged.
- 2026-12-14 FD (owner: "in this version"): llms.txt and the results.json schema on the site; a live auto report of the ArduPilot example (made by tools/make_live_reports.py into examples/ardupilot/auto_report*, served at live/flight_report* by the mkdocs hook); `signalviewer-cli examples [id] [--json]` (lists the examples / gives a file path - the uvx try-it line works with no file of your own); server.json (MCP Registry) with a version test; README (live report, try-it, Hebrew line), home page button, agents.md, command-line.md, gallery. Version 1.54.0 in every version file; CHANGELOG 1.54.0 with highlights; validation page regenerated. Backend: test_cli_examples, test_crashlog, test_verdicts, test_agent_skills green; mkdocs --strict green.
- 2026-12-14 Example pictures for every card (owner): make_readme_media.py --only examples no longer skips the cards Help -> Examples also opens (the MENU_LABEL filter) - 19 cards, two themes; a guided study example (smartSweepDemo, runEnvelope) is photographed after *Show the result* (runEnvelope: its table's parallel plot); SV_EX_THEMES=light makes one theme again (the run envelope's work copy changes after the first theme). e2e test_welcome_cards: every card under All has its picture; the fallback test's selector (.tile .ex-tile svg); the chain card's report says "Observed: 6 off" (TM: observations). test_welcome_cards (44), test_fresh_user (8) green.
- 2026-12-14 TM sign-off rounds 5-8: page 1's items are the events of the one model (ids, spans, rows = results.json); a failed check carries first / last / outside_s and an event spans its time outside; units in comparison / regression / campaign tables and the chain's largest error; m/s² one way; the At cell "outside the limit N s in all, within a – b". Engineer SIGNED (round 7), the other four re-shown and SIGNED (rounds 6-8): all five signed. Backend: test_report_skeleton (page 1 = events), test_verdicts (spans), test_gnc_example brought to observations (it failed on main since TM round 2); quick_check green.
- 2026-12-14 TM sign-off rounds 1-4 (signoff.md): the opening (identity, how checked, events with ids, evidence plot), units / rule / window in the rows, the per-check data-quality gate, one clock for a model and its test, the chain as observations, results.json report id / events / opening / outside-inside; 4 of 5 signed. Owner asked: every example card with its picture (Welcome.tsx: all cards try their picture, the icon when missing; make_readme_media.py --only examples clicks All). Owner's questions answered: [[navigation]] compares each nav solution to a GPS / 6-DOF reference in position, velocity, attitude; INS-alone (unaided) vs the solution is not a ready part - new task INS1 below. e2e: test_report_parts, test_report_doc, test_report_templates, test_checks_view, test_chain, test_report_sections, test_live_report, test_findings_report, test_first_minute green; test_welcome_cards: the chain card test failed once with Connection refused (run again alone).
- 2026-12-14 TM8: the Checks panel, the strip's chip, the rail's mark and `check` on the report's vocabulary (a Fail only against a declared criterion; not evaluated; waived; observations apart - `check --auto` fails only with --strict); docs (reports en / he - the Hebrew guide still named the removed ready reports -, command-line, limitations, features, sim-vs-flight), skills signalviewer-check / -report. Backend test_checks (+1), autocheck_robust, agent skills, Vitest (524), tsc.
- 2026-12-14 TM7: campaign ([[campaign]], [[campaign cpk]] - Cpk only with >= 30 runs, in the appendix) and comparison delta-first ([[comparison]]) on the per-run `summary`; the opening of several runs says the change across them and labels its counts per criterion × run; the sim_vs_flight template judges [[fidelity]] first. Backend test_campaign (5) + autoreport / report / verdicts / regression / cli / agents (307), sim_vs_flight / example data / fidelity, tsc, Vitest reportReady.
- 2026-12-14 TM6: [[fidelity]] - a simulation against a test (alignOn, NRMSE, lag, Theil folded), verdicts only against tolerances; backend suite green (2508), mypy, tsc. NOT YET RUN for TM5/TM6: e2e (test_report_parts, test_report_doc) and the whole e2e suite; the sim_vs_flight template still uses [[differences]] (could move to [[fidelity]]). Handed over: next TM7, TM8.
- 2026-12-14 TM5: regression against an earlier results.json ([[regression]], --against, the opening's line, results.json against); backend test_regression (3), report tests, mypy. e2e for TM4: test_report_parts (11), test_report_templates (5), test_report_doc (6+1).
- 2026-12-14 TM4: a profile per object kind (aircraft, uav, drone, missile, ship, vehicle + generic), [[profile]], --profile, the library's Profile, the map's kind; backend test_profiles (7), the whole backend suite (2502), Vitest reportReady (7), tsc, mypy.
- 2026-12-14 TM3 checks (fix forward): e2e test_report_parts (11, updated to the skeleton), test_chain (4), test_report_doc (6+1 skipped), test_checks_view (11); backend suite 2494 green after the batch-report test learned about results.json and the Hebrew strings took the glossary's word; a health event leads with the measurement, not the log line.
- 2026-12-14 TM3: the skeleton parts (bottomline, verdicts, coverage, quality, method), the automatic report on it; backend test_report_skeleton (4), report / autoreport / deck / md / cli / chain / verdicts (235+), Vitest reportReady, tsc, mypy. Owner asked for a profile per object kind (aircraft, uav, drone, missile, ship, vehicle): written into TM4 in the spec.
- 2026-12-14 TM2: events (one line per moment), validity masks (airborne / armed), self-copy and actuator-without-feedback not judged, stuck-at-zero plausible; backend test_events_masks (4), chain / report / overview / health / autoreport / verdicts / cli (235), mypy clean.
- 2026-12-14 TM1: svcore/verdicts.py + app/verdict_rows.py, results.json beside every report, fmt_row in the statistics / tracking tables; backend test_verdicts (7), report / CLI / jobs tests (156); e2e test_report_doc.
- 2026-12-14 TM0 checks: quick_check green (tsc, oxlint 140, Vitest, pytest, mypy); e2e test_report_parts (11), test_chain (4), test_report_templates (5), test_first_minute (7), test_welcome_cards (44) green.
- 2026-12-14 TM0: one builder for the ready reports (app/autoreport.py ready_text, /api/report/ready); Verification, Full test, Control, Navigation, Link review deleted (+15 strings); backend test_autoreport (+6), Vitest reportReady; e2e test_report_parts, test_chain, test_report_templates, test_first_minute, test_welcome_cards (below).
- 2026-12-14 TM design agreed: five reviewer sessions (academic, engineer, manager, marketing, quality) - round 1 needs, round 2 blockers merged, round 3 all five signed; written into SPEC_TEST_METHOD.md section ★ and the build order (section 7).
- 2026-12-14 TM spec written (test method research + the two real reports checked); waiting for the owner.
- 2026-12-14 RC round closed: the whole e2e suite on main 834f238 - 137 of 137 files green; quick checks (tsc, oxlint, Vitest, backend pytest, mypy) green.
- 2026-12-14 RC4 (a profile's limit in Hebrew: report [[health]] + Checks panel), RC5 (docs/dev/REPORTS_RESEARCH.md, spec RX waiting for the owner); perf.ts restored (test_map_smooth reads __svRenders - RC1's search had been cut by `head`); backend test_health_rule_lang + test_report* / test_health* (156), Vitest healthRule; e2e test_map_smooth, test_checks_view, test_lab_presenter, test_report_parts (result below).
- 2026-12-14 RC3 (presenter lines in every plot kind): tsc, oxlint (no new), Vitest presenter; e2e test_lab_presenter, test_file_browser_edit, test_messages green (+ step / map / xy files, Log below).
- 2026-12-14 RC2 (lab folder): study_templates / structures / examples read from the lab folder (read-only); backend test_lab_folder 9 green, tsc; e2e with RC3 (test_lab_presenter).
- 2026-12-14 RC1 (cleanup): D-3 measurement scripts + perf.ts deleted, D-5 141 exports used only in their file un-exported (knip) + 7 dead declarations, D-1 65 unused i18n keys (en + he), backend unused imports / variables (ruff, vulture); tsc, oxlint (baseline 151 -> 140), Vitest 528, backend pytest 2468 (test_thresholds reads VEHICLES - kept exported), mypy clean. No screen change: no e2e needed beyond the end-of-round suite.
- 2026-12-14 Pictures (owner: the map card in satellite): with Esri + AWS terrain reachable, the ardupilot welcome card (both themes) and scenes 05 28 31 44 46 54 63 made again on the satellite photos; the card script frames the whole track (no wheel step), hides the track-key dock and the log's event words drawn in the globe. Without internet the app still shows the built-in map (no app change). OSM-layer pictures not touched (tile.openstreetmap.org not allowed here). No tests needed (tools + pictures).
- 2026-12-14 G done (session G): G1-G6 (ROADMAP RL-G1..G6); quick_check: tsc, lint, Vitest green, backend pytest 2468 passed (-n 8), mypy clean; a radius token fixed (test_design_tokens). e2e run: test_found, test_runs_matrix, test_report_doc, test_report_parts, test_workflows, test_checks_view, test_folder_of_recordings, test_step_info - all green.
- 2026-12-14 RL-G6 (session G): Lab sheet ready report, per-student feedback recipe, the Hebrew requirements intro; Vitest reportReady, e2e test_report_parts, test_workflows (rerun whole: an earlier run died of a rebuild after a pull), test_report_final, mkdocs --strict green.
- 2026-12-14 RL-L DONE (session L, student N2): the homework example (generator, files, EXAMPLE_SETS / ExampleId / labels, demo line, docs page); quick_check green; e2e test_welcome_cards (all; one flake in the reportDemo flow passed alone), test_perf_budget -k homework.
- 2026-12-14 RL-G5 (session G): the HTML report's value-axis label; backend test_report* green.
- 2026-12-14 RL-G4 (session G): the report's A value form starts from the signal in hand and says an unknown name (N5); the parts' language hint (D-8); e2e test_report_doc / test_report_parts (-k) green.
- 2026-12-14 RL-G3 (session G): Hebrew requirement sentences in a Hebrew report, the several-runs title without a turned-around file name (3.6); test_report_final, test_report_parts, test_autoreport, Vitest reportReady green.
- 2026-12-14 RL-G2 (session G): legend chips name the file (3.9), Runs matrix example + backdrop (3.13), Found line a choice of files (3.14); e2e test_found, test_runs_matrix, test_workflows -k colour_and_a_tag green.
- 2026-12-14 RL-G1 (session G): one step definition - N1 median start, 3.1 band / start said, 3.2 no tracking warning on a step command, cli compare gain / offset; backend pytest all green.
- 2026-12-14 J done (session J, D-2): README's Hebrew section (Where it fits, formats table, Documentation), docs/reports.he.md level with reports.md (8 sections), docs/launcher.he.md (A sweep wrapper on this PC and the rest); button names from i18n/he; mkdocs build --strict and test_hebrew_glossary green; no code touched, no e2e needed.
- 2026-12-14 RL-H DONE (session H): lecturer 3.7 (missing-file grammar / wording, the Open dialog's moved folder), 3.8 (file-name ids), the CSV unit ending (`pitch_deg` is in deg, name kept), N3 Copy as MATLAB code, N6 the strip's "this file", N7 (F had it), D-6, D-7, D-9. quick_check all green; Vitest unitsSuffix, matlabCode; backend test_csv_suffix_unit, test_run_params; e2e test_rl_loading, test_calm_screen, test_maps_names_pairs, test_tab_band, test_messages, test_file_browser_edit, test_features -k "E01 or pandas or K01 or N01 or T0". Left: SweepsArea's palette keys "Ctrl Z" / "Ctrl Y" (A's file); the Vite warning that Welcome.tsx is imported both ways (C's / A's files).
- 2026-12-14 RL-I done (session I): lab folder (prefs.lab_dir / lab_templates / lab_settings, GET /api/lab) + presenter view (presenter.ts, Settings, Ctrl+K); backend test_lab_folder (7); quick_check; e2e run: test_lab_presenter, test_settings, test_space_and_settings, test_template_groups, test_templates_recent_badfiles, test_needle.
- 2026-12-14 F done (session F): the student's findings outside Sweeps - RV-S-B1, M1-M5, C4-C8 (ROADMAP RV block); quick_check all green; e2e run: test_student_review, test_step_info, test_compare_*, test_signal_pairs, test_missing_choice, test_error_segments, test_features -k formula/derived, test_plot_room, test_plot_menus, test_calm_screen, test_flat_line_solo, test_less_clutter, test_clear_follows, test_file_browser_edit, test_found, test_chain, test_maps_names_pairs.
- 2026-12-13 RV-S-C4 (session F): Found line: a lone u not an actuator; Vitest found.effort, e2e test_found, test_chain, test_maps_names_pairs.
- 2026-12-13 RV-S-C5 (session F): file dialog row actions on the picked row only; e2e test_student_review, test_file_browser_edit.
- 2026-12-13 RV-S-C6 (session F): older toasts fold to one line; e2e test_student_review + calm_screen, flat_line_solo, less_clutter, clear_follows.
- 2026-12-13 RV-S-C7 (session F): Hebrew formula help LTR code (withCode); e2e test_student_review.
- 2026-12-13 RV-S-M4 (session F): formula signal picker (.fx-insert); e2e test_student_review, test_features -k formula.
- 2026-12-13 RV-S-M5 (session F): report y label + figure numbers + plot caption menu; backend test_report_figures + -k report, e2e test_student_review, test_plot_room, test_plot_menus.
- 2026-12-13 RV-S-M2 (session F): Compare pairing by hand (ComparePairs.tsx, compare_table as/gain/offset, time vectors out); backend test_compare_pairs + -k compare, e2e test_student_review.
- 2026-12-13 RV-S-C8 (session F): run.py busy port said (PortBusy); backend test_run_port + test_splash.
- 2026-12-13 E done: quick_check green; e2e test_report_parts, test_report_templates, test_unsaved_close, test_judge_a_run, test_compare_diff pass; test_folder_of_recordings 2 fail (en / he) on the Sweeps Groups how-to text saying "sets" in a folder of recordings (SX7, A's GroupsPanel - not E's change), sent to A.
- 2026-12-13 E: for A - English singular after 1 for scenarios / parameters / outputs / inputs ("1 scenarios" in Sweeps' Columns line; Hebrew had them); plural.test.ts.
- 2026-12-13 E: lecturer 3.3 / 3.4 / 3.5 - no "show them" in a delivered file, the reproduce command sorted, the report's file name not cut in a name; test_gnc_example, reportReady.test.ts.
- 2026-12-13 E: lecturer M2 - Compare against *A reference file…* (opens it as the baseline), each run's RMS distance from it without tolerances, verdicts worst first; Vitest judge.test.ts; e2e test_judge_a_run, test_compare_diff.
- 2026-12-13 E: lecturer M1 - the grade sheet: `check --grades --pattern` (CSV with BOM), the folder table's `value: …` / `requirements met (count)` columns (REQ_ALL stays last), leading-zero IDs as text; test_cli_api.py, test_summary.py.
- 2026-12-13 RV-S-M3 (session F): units on derived signals (derived_units.py, add_derived unit=, Create's Unit field); backend full pytest green, e2e test_student_review.
- 2026-12-13 E: lecturer M4 - `check FOLDER` (summary.folder_files); docs/command-line.md; test_cli_api.py, test_agent_skills.
- 2026-12-13 E: lecturer B1 - [[requirements]] a row per run above 4 runs (value, unit, ✔ / ✖, Met n / m), `| failures`; docs/reports(.he).md; test_report_parts.py.
- 2026-12-13 E: lecturer B2 - a session finds its files beside it (relPath on save, by relPath / name on load; old sessions by name); test_session_beside.py. Not done here (F's files): the Open dialog's 'Folder not found.' and the `missingFiles` grammar.
- 2026-12-13 E: lecturer B4 - summary's settle / overshoot from the step (`step_start`), equal to the requirement's within 0.02 s; test_summary.py.
- 2026-12-13 RV-S-M1 (session F): Inspector Step response (svcore/stepinfo.py, /api/stepinfo, StepInfo.tsx); backend test_stepinfo, e2e test_step_info; mypy clean.
- 2026-12-13 E: lecturer B3 - translate() replaces every `{k}` (41 keys used a placeholder twice); Vitest placeholders.test.ts over every key, en + he.
- 2026-12-13 SX11 + SX8 (session C, asked by A): the gallery's Sweeps filter shows the guided cases of Run from the app by group (`.ex-cases`, `.ex-case[data-case]`; sweeps/cases.ts CASES / CASE_GROUPS / openCase imported lazily, not copied). Checks: tsc, Vitest 516, lint; e2e test_welcome_cards (+1: test_the_sweeps_filter_offers_the_guided_cases).
- 2026-12-13 SX11 done (session C): the welcome page - Welcome.tsx: one head line (title, formats, Open files); the main column the three ways into Sweeps (`.sweeps-path[data-path=continue|have|run]`: the last studies or the area's welcome / the picker / a study from nothing - the Sweeps modules fetched on the click, as demoGuide does) and the examples gallery by area (`.ex-filter[data-area]` featured | all | flight | signals | messages | sweeps | reports; exampleTasks.ts EXAMPLE_AREAS / galleryIds + Vitest); an example with no picture shipped shows its icon in the picture's place (`.ex-card.tile`); the side column: the last work, Recent (files + sessions in one list, five, `.recent-more`), the get-to-know cards; under the main column below 1100 px; the page starts at the top (a filter does not move it). he: "סיגנלים" (the glossary). Media: scene 38 now with a recent list, new scene 69_welcome_gallery (All) - pictures not refreshed (SX12; add 69 to features.md then). Checks: quick_check, Vitest exampleTasks; e2e test_welcome_cards (41, +3 new: gallery by area, the three ways into Sweeps, recent five then more; columns test updated), test_start_empty, test_capabilities, test_fresh_user, test_perf_budget, test_report_mixed, test_workflows, test_map_memory, test_file_colours, test_cursor_labels, test_calm_screen, test_features -k recent/welcome - all pass. Found, not mine: test_folder_of_recordings::test_a_folder_of_recordings_reads_as_recordings[en, he] fails on main without SX11 too (the words check finds "סטים" in the Sweeps area) - for SX12.
- 2026-12-13 RV-S-B1 (session F): Simulink struct-array outports load (mat_loader: struct / cell arrays element-wise, scipy + v7.3 refs; N7 label split); backend test_mat_simulink +5, pytest -k mat.
- 2026-12-13 SX10 done (session B): every study command also `signalviewer-cli study-<name>` (signalviewer/study.py `add_commands`, used by both parsers; so MCP tools; `study ...` passes through; `study-wrap` / `study-demo-sim` / `study` not offered to agents; study errors now say `error: ...` so `--json` gives the JSON error); new `study-set` (space, round 1 pick, strategy + pick / hand envelope / optimizer, run on pc / wrapper / farm, results, merge, stop rules, judge, options tree file / auto / none, branches by hand / rule, `--set PATH=JSON`; edits the file as setup.ts does, keeps every other key, refuses a name not in the study) and `study-show` (signalviewer/study_agents.py); `sweep` --goal --judge --condition "COL OP V @ PCT%" --derive --where --role --options auto|tree.json (answer_tree) --group --export. Skill signalviewer-sweeps (steps 3, 4, 7; Try it runs `one_at_a_time` to its stop), docs/agents.md, docs/command-line.md, CHANGELOG. Checked by hand: every engine (pool, near, genetic, external, manual) two rounds headless; wrapper mode with `--command` + `--merge-by file` + the template by `--set` (the generic wrapper default needs a template with `out` - session A's wrapper case covers it); a design-choices study runs branch by branch (the example's own template has no tree: LQR's empty Kd fails its runs - the SX8 option-tree case covers it). Tests: tests/test_agent_sweeps.py (13), test_agent_skills, the study / loop / launcher / agent backend files, quick_check; no e2e (no UI change). Half-known: `study-loop` without `--timeout` waits forever on a wrapper whose runs all fail (the wrapper's failures are not marked) - pre-existing, not changed.
- 2026-12-13 Session D (review of the rest of the app, the docs, the files): the app toured with Playwright - Recordings (the flight-log example: plots, 3D, Attitude, Health), the panels (Data, Create, Compare, Investigate, Messages, Checks), Report, Settings, Help (What can it do?, User guide, Shortcuts), File / Templates / Clear / Live, Ctrl+K - en + he, light + dark, no console error. Fixed: the in-app guide showed its links as raw Markdown; the trail row cut *The rest faint* with a panel open. Docs: stale labels / counts (18 examples, Export the run, Open n in Recordings, the example names, Templates), a wrong script path (servo-step), reports.he (Report at the top), every .he.md page right to left on the site (mkdocs hook), a duplicate nav entry; README Hebrew: CI and trusted numbers; skills and CLAUDE.md: Hebrew strings in i18n/he/. Cleanup: backend/beside.txt (committed by mistake), mesh._read_obj and placeModel.clearMeshes (no caller), .mypy_cache ignored; the example generators no longer write on --help. Two fixes in A's files sent to A. Later: the section above (10 items). Checks: quick_check, backend test_mesh / test_launcher_run, mkdocs build --strict; e2e test_file_help_menus, test_maps_names_pairs.
- 2026-12-13 SX7 groups that do something (no question to the owner - SX0 found groups used): GroupsPanel - a click on a group (auto or user) highlights its sets in the parallel plot (SweepsArea `highlight`: the pinned set, else the active group) and marks them in the sets table (`tr.in-group`); its numbers beside All's (`[data-testid=sw-grp-stats]`, groups.ts groupStats / statColumns / indicesOf + groupStats.test.ts); each group's menu (right-click, also on the automatic ones, or *More…*): Compare with the active group (`sw-grp-compare`, mean per set and the difference), Keep only this group / Exclude it (store.narrow - the Keep / Exclude steps, set indices of the whole answer), Export its runs (exportRows); Save as group's tooltip says it waits for a drag; the first-time how-to with an inline SVG (pref `sv3.sweepGroupsHowTo`). SX6 fixes forward: the card keeps its place while the ranking is on its way (a layout jump moved the plot under test_results_filter_keep's drag - the test now waits for the card), bestIndex / runNear moved to sweeps/best.ts (lint). Checks: tsc, Vitest 511, lint; e2e test_sweeps_groups (+1), test_sweeps_flow (41), test_sweeps_charts, test_sweeps_reach, test_needle.
- 2026-12-14 RL closed (session A): quick_check all green; the whole e2e suite on main 84270dd - 135 of 137 files green; test_what_changed (one test) passed on its own and in its file again (timing under load); test_sweep_cases' reload test waited a fixed pause for the autosave - now waits for the server's autosave to name the study (17/17 twice).
- 2026-12-14 RL-K (session A): the cleanup - 7 i18n keys with no reader removed (en + he), make_models / make_places_fixtures stop on --help; D-5 left (cosmetic), D-3 kept. All RL sessions done (A, G, H, I, J, L); the whole e2e suite next.
- 2026-12-14 RL-A (session A): the Sweeps leftovers of the reviews - autosave keeps the open study file (`studyFile`), the status names the study, the demo's rounds in the step lines, "best on the edge - widen it", Next round outline once converged, the folder table's lines (measures, no limits yet), "values not typed yet", no /api/sweeps/common before round 1 (StudyPanel still says *Nothing has run yet*). Checks: tsc, lint, Vitest, e2e sweep_cases (+reload), study_loop, sweeps_flow, study_demo, folder_of_recordings, sweeps_workspace.
- 2026-12-14 SX12 (session A): the whole e2e suite twice (an early run while the parallel sessions worked, and the final one on all of main): 131 of 135 files green on the final run; fixed forward - SX5's outputs-op label and SX7's groups how-to said "sets" on a folder of recordings (now "recordings"), the HTML report lost its folded "and N more" (E's list-all now only for PDF / Word / slides / Markdown), the welcome's recents put sessions after every file (sorted by time now); test_features::test_open_saved_session_with_new_files_from_welcome and one test of test_welcome_cards failed only under the whole file's load - green alone and on a second whole-file run (flaky under load; watch in ci). 1.53.0 prepared; pictures 38 39 67 68 69 70 (70 new: a guided case); mkdocs --strict green; quick_check green.
- 2026-12-13 the student's Sweeps findings (session A): launcher makes each run's results folder; loop.nothing_back -> run_round sends the same round again (progress `again`, RunPanel *Round k brought nothing back*), Reset enabled after an error (clears it); RunPanel *Run all of it* (an envelope <= 200 runs); columns.guess_from_names: inputs before the first result-like name; lpNoCommand / dmCopied point to Run settings. Tests: test_study_cases (+2), test_launcher_mode (the folder now exists before the runs); e2e sweep_cases, study_envelope, study_loop, sweeps_flow.
- 2026-12-13 SX9 done (session A): *Try it ▸* beside each engine and run setting opens its SX8 case; tooltips for the choices without a hint; e2e test_sweep_cases. Also from D's review: test_launcher_run's envelope test no longer writes beside.txt into backend/; sweeps_common's unused fixture reader removed.
- 2026-12-13 SX8 done (session A): 14 cases (start / results / next / options groups), each run to its end in e2e by its checklist's buttons (test_sweep_cases.py) and from the CLI (test_study_cases.py, with the engine x run-mode matrix: 5 x 4); found and fixed: `svcore/sweep/grid.py` crashed on a text parameter with empty cells (a design choice's not applicable) - Results of any study with a nested option was an error; the tree is now proposed in Columns by itself (no *Find in the table* click; test_sweeps_options updated). Parallel sessions B (SX10), C (SX11, also the gallery card for the cases), D (review / cleanup), P1 / P2 (personas) started; file ownership in *SX in parallel*.
- 2026-12-13 SX8 first half (session 4): the guided examples' mechanism - `svcore/study_cases.py` (the PID example with one choice changed, written fresh), `POST /api/examples/sweep-case/<id>`, CLI `study example`; *Try it with an example* in Run from the app, the checklist above the steps (`CaseChecklist.tsx`, ticks itself from the loop's progress); cases one_at_a_time and parallel. Found and fixed on the way: CLI `study loop` never stopped by `next.stop` (ran forever without --max-rounds); *my optimizer* with no command (or the app's old `python my_optimizer.py` default) now runs the example optimizer with the app's own Python; the loop's error shown beside its buttons (was only for round 1); the convergence chart's title said "worst drone". Decision: the checklist is its own strip (four lines need more than DemoGuide's one line); SX9's *Try it* links will open these cases. Checks: backend test_study_cases + loop / launcher / run_envelope / demo / agent skills; e2e test_sweep_cases. Asked the owner with screenshots; waiting.
- 2026-12-13 handover after SX7 (session 3: SX5, SX6, SX7 - three parts); the next session starts at SX8 with docs/dev/SX_SESSION_PROMPT.md. Half-known for it: e2e reads an answer column with `window.__svSweeps.col(name)` (SX5); the best set's helpers are sweeps/best.ts (`bestIndex`, `runNear`); SX8's notes are the spec's *Handover notes, session 1* (my optimizer's command runs in the round's folder; the loop's error reason not on screen) and the SX row (the 2-level option example run from the app).
- 2026-12-13 SX6 the best set lives in Results: BestSet.tsx - the card (`.sw-best-card`, data-testid sw-best / sw-best-none) above Results' middle tabs: count, goal (its judge in the label), parameters, each condition's margin, Open it, Run near it (`runNear`: a study file -> next.strategy near + Next runs; a table alone -> view.next.kinds [best] + Next runs), Export (exportRows of the best set); GoalLine (`.sw-best-line`) in the Goal step instead of the count box and the card; ResultsSide no longer shows it. e2e changed: test_sweeps_flow (best_set_while_editing - the line, the card, Run near it; nothing_holds; four_steps), make_readme_media scene 23 waits for the line. Checks: tsc, lint; e2e test_sweeps_flow (41), test_sweeps_reach, _options, _across, _decision, _charts, _groups, _assumptions, test_study_common, _demo, _loop, test_needle - all green.
- 2026-12-13 SX5 how a set is judged: backend - the goal's `judge` (worst default | mean | median | p90 | best; evaluate.py judge_op, #goal / #obj meta `judge`, the goal's judge given to every objective of it - analysis.objectives), a condition's mode `share` with `pct` (k = ceil(pct % of the combinations); missing pct = 100), transfer's grid goal carries the judge -> Decide's default stat (p90 / mean, else worst; decision.py + decision_core.js), the study's `aggregate` takes median / p90 / best in the loop's ranking (sweeps_common; schema). Frontend - GoalVariant.judge (materialize -> goal.judge), *Judge each set by* (GoalsStep JudgeSelect, beside the best set), the goal's label and the optimize line say the judge (view.ts colLabel), *Other outputs shown per set as* moved to the sets table's bar, wireQuestion sends one op for the other outputs (the old studyRoles object made every output its max), studyRoles: aggregate <-> judge, an old question's object outputAgg migrated in upgradeQuestion; ConditionRow *in at least … % of the combinations*; `__svSweeps.col(name)`. Fixed forward: test_sweeps_reach failed since SX4 (a summary inside a folded Table tools counted as visible - the probe now uses checkVisibility). Checks: test_sweep_judge (new, 9), test_sweeps_common (+4), sweep / study / loop tests; Vitest studyRoles (+2); quick_check green; e2e test_sweeps_flow (judged - new, optimize_says, best_set_while, goal_distributions, sets_that_hold_sorted, one_place), test_sweeps_reach, test_sweeps_options, test_study_common.
- 2026-12-13 handover after SX4 (session 2: SX3, SX4 - context large, the owner's rule "if the context starts to be large start a new session"); the next session starts at SX5 with docs/dev/SX_SESSION_PROMPT.md. Half-known for it: e2e can set any part of the question with `window.__svSweeps.ask({...})` (SX3); SX5's causes are in the SX0 findings (evaluate.py goal at worst case, studyRoles.ts:199-202 one outputAgg for every output, the study's `aggregate: mean` ignored by Results); a goal's new optional field must also reach `answer_tree` (svcore/sweep/options.py, through transfer._Value -> evaluate.answer) so the design-choices tree judges sets the same way; the placeholders now render a missing value (None) as empty / JSON null (SX3).
- 2026-12-13 SX4 changing values: ROW_FUNCTIONS + derived.py - deg2rad, rad2deg, wrap180, wrappi, pow (`_FUN`), n-ary min / max / mean / sum / hypot (`_MANY`; mean / sum propagate a missing value, min / max skip it; text -> "needs numbers"); Table tools' first group *New column from a formula* (a column + TRANSFORMS, *mean / min / max / sum of…* through chooseMany, *Any formula…*) filling DerivedEditor (`preset`), the axis menu's *New column from a formula…* (RawStep, SweepsArea -> formulaFrom: Columns step, Table tools open with the preset); *Correct one cell* folded last with its hint; FORMULA_WORDS, the formula hint, docs/features.md. Unit change (scale + unit together) left for *Later*. Checks: test_sweep_row_functions (3), test_sweep_formula, formulaPreset.test.ts; e2e test_sweeps_formulas (new, 3), test_sweeps_data_columns (the Table tools test follows the new order), test_sweeps_flow; quick_check.
- 2026-12-13 SX3 done (second half, after the owner's go): svcore/branches.py - each live branch a view of the study (its parameters, its runs via sweeps_common.load_tables `_branch`, its history), every engine per branch through loop._engine (refactored out of propose; start_sets out of start_round), the union with option values and None for other branches' parameters, `next.branches` (stopped by hand) and `next.branch_rule` {pct, rounds} applied after each round from measure()'s per-branch bests; my optimizer's files per branch; run_pool.summary per branch; envelope.json `options` + each run's `branch`; placeholders render None as empty (raw / xml) or null (json). Conditions: not applicable where the column is empty in a branch, `branch` limits one (answer_tree and the whole-table evaluate). Frontend: Next runs' Branches card (NextChoice), TreeEditor shared by the table's Columns and the study's PlanColumns, a condition's *Applies in*. Owner's question answered: one goal for all branches (else no price between them), conditions per branch yes. Checks: test_loop_branches (9), test_sweep_options (8), loop / launcher / study suites, setup.test.ts; e2e test_sweeps_options, test_study_loop, test_sweeps_reach; quick_check.
- 2026-12-13 SX3 (first half) design choices: backend svcore/sweep/options.py - the tree (`question.options` / the study's top-level `options`, schema `$defs.optionNode`), `recognise` (an option column fully filled with 2..12 values; a column belongs under the values where it is not all empty; recursive within each value's rows; values in the table's order), `answer_tree` (a transfer._Value per leaf branch, the other branches' columns role "ignore"; each level's best child, price against the best sibling, the closest set when none holds - `transfer.closest_index` now shared with TR21's options); routes /api/sweep/options, /api/sweep/options/recognise. Frontend: sweeps/options.ts (+ test), the role *Option (compare)* (role param + in the tree), OptionsEditor in Columns' side (pills per value, *Option under v*, Find in the table -> Use them), OptionsTree in Results' side (fold to level), the study file follows the table's tree (studyStore applyStudyTable / followTableGoals), `__svSweeps.ask`. Checks: test_sweep_options (6), options.test.ts, transfer tests; e2e test_sweeps_options (new), test_sweeps_reach, test_sweeps_data_columns; quick_check. Asked the owner (tree editor + Results tree screenshots) before the Next-runs part.
- 2026-12-13 handover after SX2 (session 1: SX0, SX1, SX2 - three parts, as the spec says); the next session starts at SX3 with docs/dev/SX_SESSION_PROMPT.md.
- 2026-12-13 SX2 the space and the round: `next.manual` {envelope, pick} (new optional, schema) - the hand envelope edited in Next runs (NextChoice HandEnvelope: per parameter, the space as placeholder, take all / first / spread, the round counted by the server), the prompt removed (LoopSection; `handEnvelope` gone); svcore/loop.py propose reads next.manual when the strategy is manual (the CLI too). A value beyond the space asks *Widen the space?* (setup.ts beyondSpace / widenSpace; values between are inside). Next runs: *The space* card read only (Edit in Columns -> part setup, also with a table open); Columns: "what each round runs is chosen in Next runs ->". Fixed: params() reads a parameter kept only as `text` (every example said *Round 1 cannot run yet - a range*); one count of round 1 (RunPanel Round1Count, used by the Map). Checks: test_loop_strategies (+1), setup.test.ts (+2), e2e test_study_loop, test_sweeps_reach, test_study_envelope; quick_check.
- 2026-12-13 SX1 Goal never cut: the old `.sw-plan-goal { max-width: 720px; display: flex }` rule (study.css) removed - the Goal of a study with no table open takes the whole step. New tests/e2e/test_sweeps_reach.py: on each path (Run from the app - the envelope example, en + he; Start from nothing; I have results - the sweep table example) every visible control of every step is scrolled into view and must take a click at its centre (folded parts skipped), and the Goal table has no sideways scroll at 1280x800 (fails without the fix). Checks: that file (4 passed, twice), quick_check.
- 2026-12-13 SX0 audit done (no code change): findings written into the SX spec (*SX0 findings*). Confirmed the three already known (goal at worst case; a group click changes nothing; TR21's one-level options); found: Goal cut by `study.css:248` max-width 720px; the study's `aggregate: mean` ignored by Results but used by the loop, and one output op sent for every output; *my optimizer* fails from the app with no reason on screen (empty command); every example shows *Round N cannot run yet - a range* (readiness reads min/max, the examples keep `text`); three different counts of round 1. Parts adjusted: SX2 (readiness, one count), SX5 (aggregate, per-output op), SX7 (no question - groups are used), SX8/SX9 (optimizer default, error on screen).
- 2026-12-13 SX round approved by the owner (the plan in `docs/dev/SX_SESSION_PROMPT.md`, the spec in Open specs); SX0 starts.
- 2026-12-13 v1.52.0 build failed (backend tests): Windows - 3 launcher tests, a round folder spelled `next/round_1` (the study's `/`) beside normalised paths: `round_dir`, `_round_path` and the glob branch of `results_file` now normpath; macOS - `render` (2 tests) waited 600 s for the headless page: `--use-mock-keychain` on macOS (a fresh profile asks the Keychain), and a timeout now says the browser's and the server's last words. Checked here: test_launcher*, test_loop*, test_study*, test_agent_render / browser, mypy; build.yml run by hand on main for the three OSes - the tag must be moved to the fixed commit.
- 2026-12-13 ci on 70aa6b1 (main with AG13 on top of 1.52.0; the `[ci]` run of eb3a78f was cancelled by that push, so ci was started by hand): frontend, backend 3.9 / 3.12, e2e - all green. The EV round is over; the owner tags v1.52.0.
- 2026-12-13 AG13 the report as Markdown: app/reportmd.py (expand_all, then reportdoc.resolve for values and plots; plots drawn as the Word report does into <name>_files/plot-N.png; anchors #h-x -> #x), reportdoc.build_doc "md", autoreport.FORMATS + .md, cli --format md; report skill. tests/test_report_md.py (2).
- 2026-12-13 EV9 - 1.52.0 prepared (session 6; the round ends here, no handover): version in build.bat, version.py, CITATION.cff (date 2026-12-13), the installer (.iss, version_info.txt) and install.md; CHANGELOG `## 1.52.0 – 2026-12-13` + Highlights (an empty Next above); README en + he (an envelope run from the app), features.md (the five steps, the welcome, the envelope in Columns, one table per system, Next runs - the stale *Send runs* lines replaced), limitations (an envelope run from the app), command-line.md (`study`), launcher.md (Next runs, not the *Run* column) + he, install (~2,300 / ~770 tests); make_validation_doc; pictures 14 23 25 26 30 39 41 45 again, new scenes 67_sweeps_welcome and 68_sweeps_envelope (in features, launcher en + he, examples/sweeps). Checks: quick_check green (Vitest, pytest 2310 passed / 17 skipped, mypy), the version / citation / validation tests, mkdocs build --strict; e2e: test_file_help_menus, test_error_details, test_welcome_cards, test_settings (the whole suite: 8fc8f8c, the same code). `[ci]` on this commit.
- 2026-12-13 AG12 `view` (signalviewer/appview.py: the page's autosave.json and push.json, read only - is the app running, files, tabs, plots with their `shown` range, cursor, notes; `next`: ready stats lines), MCP read only; show skill. Fixed: explore.resolve read "ctrl.alt [m]" as a glob. tests/test_agent_view.py, test_agent_explore (+1).
- 2026-12-13 AG11 (owner: the agent must understand easily how to use the skills) - `guide [TOPIC]` in cli.py (skill_text, short_name, examples_dir), mcp.py: `guide` read only and answered as Markdown, prompts/list + get (task argument), resources/list + read (signalviewer://guide/<topic>), instructions start with guide; entry skill: a first look in three commands. tests/test_agent_mcp.py (+2).
- 2026-12-13 the whole e2e suite before EV9 (one file a process, on 8fc8f8c): 129 files, 772 passed, 0 failed. Handover to a new session after EV8 (three parts done in session 5: EV6, EV7, EV8). Next: EV9. Half-known: the other agent pushed AG9 / AG10 during this session (a TASKS.md conflict on the AG row only - keep both rows); `pid_run.py` writes statistics_<n>.csv when `out_dir` is given (the app's auto template gives `out` and `out_dir`), the exact `out` file only without `out_dir` (the wrapper's way).
- 2026-12-13 AG round closed: the whole e2e suite (128 files, one per process) green after AG10; quick_check green; mkdocs --strict ok.
- 2026-12-13 AG10 `render SESSION --out FILE [--tab]` - the app's own page headless on a private server: app/routes/render.py (job, done, PrivateWritesMiddleware: autosave / settings / places / recent untouched; prefs.add_recent off), run.py _serve skips push.json / cleanup with SV_RENDER_JOB, frontend/src/render.ts (?render=1: loadSession, applyState, docBody / replayBody, runJob) - html / pdf / docx / pptx / zip; exit 1 when a file is missing or a reference names nothing. tests/test_agent_render.py (4; the whole way needs a browser and frontend/dist).
- 2026-12-13 AG9 (the owner: an exported map must be seen to load) - signalviewer/browser.py: the computer's Chrome / Edge / Chromium headless (--screenshot, --virtual-time-budget, its own traffic off), look() (colours, ink: blank), console errors; `snapshot`; `--check` on map / plot / report; the MCP answers the check picture; skills map / report / entry. tests/test_agent_browser.py (5, skipped without a browser).
- 2026-12-13 EV8 done: e2e test_study_envelope.py (the whole flow from nothing to three rounds, a needle); fixed on the way - the system's table open in Data stayed at round 1 (`followWholeTables`), `study loop` ignored the study's strategy; docs (launcher en + he, examples/sweeps, schema `next.genetic` / `template`, the study CLI's help). Checks: quick_check (Vitest 502, pytest 2310, mypy); e2e test_study_envelope, test_study_loop (10), test_sweeps_workspace (13), test_study_common (3).
- 2026-12-13 EV7 done: examples/run_envelope (pid_run.py writing statistics_<n>.csv, merge_example.py, the wrapper's copy with `--sim file.py`, two studies), the 18th example with its guide (opened from a work copy), study templates (save / from a template). Checks: test_run_envelope_example.py, the wrapper / launcher / loop / study / example suites (158), quick_check; e2e test_study_loop (11), test_welcome_cards (38), test_calm_screen, test_start_empty.
- 2026-12-13 EV6 done: the genetic algorithm (`svcore/genetic.py`, numpy only, seeded) dispatched by `loop.propose`; `next.genetic` (population, mutation, elite, seed) in the schema and Next runs. Checks: test_genetic.py + test_loop_strategies.py, quick_check (tsc, Vitest 502, pytest 2289, mypy); e2e test_study_loop.py (8 passed).
- 2026-12-13 handover to a new session after EV5 (three parts done in session 4: EV3, EV4, EV5). Next: EV6 (the genetic algorithm). Half-known: `loop.propose` refuses `genetic` today - EV6 builds it there and adds it to NextChoice.tsx's CHOICES; the page moves to Data by itself when round 1's first results arrive (e2e tests wait for `.sw-flow[data-flow=data] .sw-raw` before going back to Next runs); the other agent pushed AG8 during this session (TASKS.md conflict on the AG row only - keep both rows).
- 2026-12-13 EV5 the next round chosen by the envelope's next part / near the best / my optimizer (ask / tell, snapped) / a new envelope by hand, stop conditions (rounds, runs, better by < x % in N, target, hours) and which stopped the loop; NextChoice in the loop card; examples/run_envelope/my_optimizer.py, optuna_optimizer.py. pytest test_loop_strategies (10) + loop / demo / study; Vitest setup (18); e2e test_study_loop 8, test_sweeps_workspace, test_study_demo, test_study_common, test_sweeps_flow; quick_check.
- 2026-12-13 EV4 merge, then a check of the round, live: launcher.merge (app / the wrapper's file / my program, run after the round and on Merge again), a run's own log, times, status live / code / seconds / log and report (round_report.json), rerun_failed, study merge, the loop's error with the report; This round's runs live with Re-run failed, Merge again and logs; Run settings' *One table from*. pytest test_launcher_merge (5) + launcher / loop / study / demo; Vitest setup (16); e2e test_study_loop 7, test_sweeps_workspace, test_study_demo, test_study_common; quick_check.
- 2026-12-13 EV3 the results folder and matching: results.dir / pattern / clean / match_tol (no dir: the glob as before), rows given to runs by file -> name -> run_id column -> inputs within the tolerance (numpy), unmatched rows kept (matched = 0), program_run_id, many rows per run; clean-preview route, submit / loop / CLI `--clean`; Run settings' *Where the runs write*, the ask before a round, unmatched in This round's runs; new studies write to {{round_dir}}/results. pytest test_launcher_results (12) + launcher / loop / study / demo (75), contract (+1); Vitest setup (15); e2e test_study_loop 6, test_sweeps_workspace, test_study_common, test_study_demo, test_sweeps_data_columns; quick_check.

- 2026-12-13 handover to a new session after EV2 (three parts done in session 3: EV0g, EV1, EV2). Next: EV3 (the results folder and matching). e2e after EV2 on the pushed commit: test_sweeps_data_columns 12, test_study_loop 5, test_study_demo 3, test_study_common 3, test_sweeps_workspace 13 - all pass.
- 2026-12-13 EV2 how a run is started: run_settings (time limit, retries then go on / stop, work folder per run), external commands as Popen from threads with a registry, Stop now (+ loop action), {{results_file}} {{results_dir}} {{envelope}}, envelope.json, sweep_wrapper --envelope [--expand]; Run settings' options, Stop now / Stop after this round. pytest test_launcher_run (7) + launcher / loop / study (all green); Vitest setup (14); e2e test_study_loop (5). EV1's e2e: test_sweeps_workspace 13, test_study_common 3, test_study_demo 3, test_calm_screen 16; test_sweeps_data_columns errored (12) because the UI sources changed while it ran (rebuild) - re-run with EV2's.
- 2026-12-13 EV1 the envelope as a pool: svcore/run_pool.py (never listed: mixed radix, linked groups, conditions, remaining, pick all / first / spread / where, continuous), start.pick in loop.start_round, /api/sweeps/pool, `study pool`, Columns' tiles live, Next runs' *Round 1 takes*; fixed start_plan losing the demo's scenarios when the page writes start {pick}. pytest test_run_pool (9), study / loop / contract / skills; Vitest setup (13); e2e test_study_loop (4).
- 2026-12-13 EV0g one engine for the next sets: `svcore/next_sets.py` (`propose` with the six kinds; `suggest` for a table, `next_runs` for a study over its ranking with the search space; the study's saved words refine / boundary / gap kept), `Grid.line_neighbours`, `sweeps_next.py` and analysis.suggest removed. The demo's proposals are the same as before round by round (compared against the old module: 20 / 20 each round; optimum at 1,728 runs). pytest Sweeps / study / launcher / loop / demo; mypy; no e2e (no screen changed).
- 2026-12-12 handover to a new session after EV0f (three parts done in session 2: EV0d, EV0e, EV0f). Next: EV0g (one engine for the next sets). Half-known: Next runs' middle is `components/sweeps/RoundsView.tsx` (NextTabs; Rounds reads `history[k].strategy` for *Chosen by* - EV5 writes it); the system's one table is `launcher.whole_table` (`next/collected_<table>.csv`, written by `_collect` and on opening; never one of the table's `paths`); `showStudyTable(table, round?)` in studyStore opens it (and filters); test_sweeps_flow has a timing-flaky test (`test_a_goals_weight_is_its_own...`, passes alone). Another agent edits main in parallel (owner): fetch + pull --rebase before each push.

- 2026-12-12 EV0f one table per system: `round` written by the collect, `next/collected_<table>.csv` (all rounds; old files: round from the folder), `/api/sweeps/whole-table` (a demo from its work folder: `study_or_demo_work`), navigator without round rows, RoundFilter (Data rows + plot, Results side), Colour by round, Rounds ▸ Open its runs filtered. pytest test_launcher_mode (+1) + launcher / loop / study / sweep (247); Vitest plural (+1); e2e test_sweeps_workspace 13, test_study_loop, test_study_demo, test_study_common, test_sweeps_data_columns, test_sweeps_flow, test_calm_screen; quick_check.
- 2026-12-12 AG7 closed: tools/quick_check.py all green (tsc, oxlint, Vitest, backend pytest, mypy); the whole backend suite earlier (2193 passed); mkdocs --strict; no e2e (no screen changed); make_pypi --check now installs the skills from the wheel. Later (spec): a Markdown form of the automatic report, MCP tools on the open app, examples as MCP resources.
- 2026-12-12 AG6 docs: docs/agents.md (skills, plugin marketplace, MCP for Claude Code / Codex, the explore commands, the JSON contract; nav under Features), command-line.md (Explore section, Python lines), features.md (CLI line, AI agents), README (en + he lines, Documentation link), CLAUDE.md (where the users' skills live, the drift test). mkdocs build --strict passes.
- 2026-12-12 AG5 the users' skills: backend/signalviewer/skills (signalviewer, -explore, -check, -compare, -report, -sweeps, -messages, -show; frontmatter only the portable fields), `skills` list / install (--for claude / agents / codex / cursor, --project, --dir), .claude-plugin/plugin.json + marketplace.json (skills only; MCP added by the user), SignalViewer.spec carries the folder. pytest test_agent_skills (26: frontmatter, every command and flag in the skills exists, the Try it lines run, docs links, install, plugin).
- 2026-12-12 AG4 `mcp`: signalviewer/mcp.py - JSON-RPC over stdio (initialize with version negotiation, ping, tools/list, tools/call), tools from describe_parser (21; NOT_FOR_AGENTS: cache, history, readers, describe, mcp, skills), schemas from the flags, readOnlyHint, the command run in-process with --json, plot / map answer an image block, a failed check is an answer (exit code said) not a tool error; fd 1 pointed at stderr while serving. pytest test_agent_mcp (5, one as a process).
- 2026-12-12 AG3 `open` (instance.hand_over, else the app started detached: the Portable's exe / run.py / signalviewer.launcher; --no-start) and `SignalViewer.exe cli ...` in run.py (collect_submodules already carries signalviewer). pytest test_agent_cli (10).
- 2026-12-12 AG2 CLI: info (+unit, rate, kind, min / max, values; --match, --limit), stats, when (exit 3 never), overview, plot, describe (the parser as data: describe_parser, shared with AG4), --version, JSON errors on stdout with --json (an error a command printed itself too: _ErrTee); build_parser split out of main. pytest test_agent_cli (8); the whole backend suite (2193 passed); mypy.
- 2026-12-12 AG1 Python explore: `signalviewer/explore.py` - Recording.info (unit, rate, kind, min / max, text values; match, limit), find, stats (every sample, t0 / t1, where; t_min / t_max), when (stretches, count, total, share), overview (phases, flags), plot (time / fft / xy, panels; the app's drawing). pytest test_agent_explore (7, a needle of 1 in 400,000 in the numbers and the picture), test_cli_api; mypy.
- 2026-12-12 EV0e Next runs holds the running: the side = GoalNeeded + the next round's card (round 1 / the loop's buttons and strip, the table's Suggested runs folded - open while the study has no round of its own) + Run settings; the middle = tabs Rounds (chosen by, sent, back, failed, best, change, Open its runs; the convergence chart) / This round's runs (launcher status) / Map (ProposeMain or round 1). NextRunsView split (useNext, ProposeSide, ProposeMain). e2e test_sweeps_workspace 13, test_study_loop 3 (+tabs), test_study_demo 3, test_study_common 3, test_sweeps_data_columns 12, test_sweeps_flow 40 (one timing failure, passes alone), test_calm_screen 16; quick_check.

- 2026-12-12 EV0d the goal before any run: PlanGoal (the goal table on the study's first table: limits per column, Optimize, other conditions and an expression under More options; inputs show their envelope, outputs "no runs yet"), setup.ts planGoal / setPlanLimit / setPlanOther / setPlanObjective, LoopGoal removed (Next runs: GoalNeeded points to Goal). Vitest setup (12); e2e test_sweeps_workspace (13, +1 test_goal_before_any_run), test_study_loop, test_study_demo, test_study_common; quick_check.

- 2026-12-12 EV0c Columns holds the definition: PlanColumns (roles, the envelope as typed, counts, + Column, Paste a header line, tiles, linked parameters, conditions on the inputs), `/api/sweeps/setup/from-header`, setup.ts helpers, schema `text` / `link`. pytest test_sweep (+1), test_study_contract (+1); Vitest setup (10); running moved to Next runs (RunSettings in RunPanel, "Send round 1"), SetupView removed, the table's Columns gains "To run (the envelope)". quick_check green; e2e test_sweeps_workspace 12, test_study_loop 3 (after opening the closed Run settings), test_study_demo 3, test_study_common 3, test_sweeps_flow 40, test_calm_screen 16 - all pass.
- 2026-12-12 handover to a new session after EV0c (three parts done and the conversation summarised once). Next: EV0d. Half-known: the Goal step with no table shows LoopGoal inside `.sw-plan-goal` - EV0d replaces it with GoalsStep for the study and takes LoopGoal out of Next runs; Run settings in Next runs is a `<details class="rc-how">` closed once a command exists (tests open it).
- 2026-12-12 EV0b the five steps for a study with no data: parts data / goal / results (flow.ts PLAN_PARTS), Send runs in Columns, the study goal in Goal (also still in Next runs until EV0d), NoRuns empty states, step lines, Measures / Limits for recordings. Vitest sweeps (60); e2e test_sweeps_workspace (12), test_study_loop (3), test_study_demo (3), test_study_common (3), test_calm_screen (16), test_folder_of_recordings (6).
- 2026-12-12 EV0a the welcome: three columns (Continue · I have results · Run from the app), one Open for a file or a folder (`sweep.folder_kind`, `/api/sweep/folder-kind`, picker `folderToo`), Examples ▾ per column, NewStudy.tsx removed (File ▾ New study… shows the welcome with a Back). pytest test_sweep (+1); quick_check green; e2e test_calm_screen (16), test_sweeps_workspace (12), test_sweeps_data_columns (12), test_start_empty (4), test_welcome_cards (38), test_sweeps_flow (40).
- 2026-12-12 EV spec rewritten after the owner's review of the sketch (the five steps for every path, rounds as one table, one engine for the next sets, ideas from Simulink / Experiment Manager / W&B / modeFRONTIER / Dakota / Optuna); approved; to be built in a new session.
- 2026-12-12 EV spec written after a review of the Sweeps run flow (study, launcher, loop, next runs, Send runs, Next runs, CLI, tests); waiting for the owner's OK before EV1.
v1.51.0 build: the backend tests failed on macOS (2 example CSVs one last digit away - arm64's math library) and Windows (4: JSON examples written with CRLF, svcore's ballistic_model.py checked out CRLF, pyserial's Windows message has no Errno). Fixed: the generators write LF everywhere; the test compares a CSV to its last printed digit; the two tests read what each OS gives. build.yml run by hand on main to check all three OSes before the tag is moved.
v1.51.0 build: pypi-build failed - tools/make_pypi.py --check still looked for uav_flight.csv in Help ▸ Examples (no longer a separate example since the examples were regrouped); it now looks for copter_flight.bin. make_pypi.py --check passed here for both wheels (full and lite). The tag must point at this commit to rebuild.
Full e2e suite (128 files) before 1.51.0: 760 passed, 3 failed - test_names_file (2): ChecksNames and ChecksHistory were siblings with the same React key, so an update left stale copies of *What the names told* (fixed: distinct keys); test_welcome_cards (1): passes when run alone (timing). Rerun after the fix: test_names_file, test_welcome_cards, test_checks_view, test_thresholds - all green; quick_check green.
- 2026-12-11 fix forward: the round's Hebrew strings use סיגנל (the glossary), three CSS literals made tokens (the Checks badge, the unit mark, a wide flag). quick_check: tsc, oxlint, Vitest (492), pytest (2175 passed, 17 skipped), mypy clean.
- 2026-12-11 REL 1.51.0 prepared again: this round's CHANGELOG items folded into 1.51.0 (its highlights extended), README (en + he: the tenth recording), limitations (the names file, Sweeps jobs, the memory check), install (test counts 2,192 / 764), TASKS: no open specs; mkdocs build --strict passed.
- 2026-12-11 IN6 (5/5) - IN6 closed: identify.sensor_noise (rows noise.<sensor>, units by quantity, interval from the error's correlation), the report part's names and hints en+he, docs/inspection (+ he). pytest test_identify (+1), bridge layout, mypy.
- 2026-12-11 IN6 (4/5) the fidelity tolerance: threshold fidelityTol (chain.DEFAULTS, thresholds.UNITS, autoSettings row in act, en+he, report_words regenerated), [[chain fidelity]] reads it. pytest thresholds / chain / bridge layout (+1), e2e test_thresholds (2).
- 2026-12-11 IN6 (3/5) glTF meshes and colours: svcore/gltf.py (glb / gltf, data URIs, node TRS / matrix, strips / fans, base colour x texture mean via Pillow), mesh.load_full (+ OBJ .mtl Kd / map_Kd), /api/mesh `parts`, Globe3D an instance per colour, default up y for glTF (site, places, placeModel), en+he, docs. pytest test_mesh (18) + mesh/site/places/scene/bridge (96), e2e test_globe3d gltf, test_chain (4), test_map_places_story_export (11).
- 2026-12-11 IN6 (2/5) the Mission as signals: op "mission" (svcore/analysis._mission, chain.mission_from / mission_sources; the mission elements carry `sources`), found.ts missionSignals (a Mission tab, the coverage limit), i18n files en+he, docs/inspection (+ he). pytest test_nav_consistency (3) + chain/derived/mission/site (78), e2e test_chain (4), test_workflows, test_less_clutter.
- 2026-12-11 IN6 (1/5) navigation consistency: chain._with_std / nav_consistency, why navStdOver / navStdUnder (en + he), docs/inspection (+ he). pytest test_nav_consistency (2) + chain / mission / identify / bridge (48), mypy.
- 2026-12-11 LF2 (c)(d) - LF2 closed: sweepCall jobs (app/routes/jobs.py), sweeps/api.ts heavy() over 500k runs; (d) float32 + only the question's columns already (written in ROADMAP). pytest test_sweep_jobs_call; e2e test_sweeps_big_table (7), test_sweeps_flow (40), test_sweeps_charts (9), test_sweeps_groups (2).
- 2026-12-11 LF2 (a)(b)(e): SV_PROFILE phase times in jobs (app/jobs.py), svcore/memory.py check before reading (Linux / Windows / macOS free memory; code noMemory, en+he); (b) was already there (T33: Arrow in 64 MB parts, progress per part). pytest test_memory_check (3).
- 2026-12-11 REV-S4 / OR-D5 done: the map bar folds under 480 px, Sweeps chart words at their own size, the panel and Inspector take turns under 1000 px. e2e: test_small_windows, test_map_bar_small, test_globe3d, test_height_profile, test_live_report, test_map_objects, test_maps_names_pairs, test_sweeps_charts, test_sweeps_across.
- 2026-12-11 · REV-S3 rest - objects, classes and units in the names file; pytest names / objects / map (33), Vitest objectDetect, tsc, oxlint, mypy (+ a fix of REV-S2's typing).
- 2026-12-11 · REV-S2 - My conditions; pytest test_my_conditions, tsc, oxlint, e2e test_conditions (6), test_first_minute (7), test_overview_strip (4), test_compare_* (re-run on a fresh build).
- 2026-12-11 · REV-S1 - [[stretches]] in reports; pytest test_report_parts, Vitest reportReady / reportDoc, tsc.
- 2026-12-11 · OR-N4 / OR-N5 / OR-N3 - the rig's history: what changed since last time, the trend, the baseline from good runs; pytest test_history (4) + health / names / cli / check (181), tsc, oxlint, mypy, e2e test_checks_view (11).
- 2026-12-11 · OR-N2 - set a finding aside (here / always) in the names file; pytest test_names_file (5), tsc, oxlint, e2e test_checks_view (10).
- 2026-12-11 · OR-N6 (+ REV-S3's units) - units used where signals are compared; pytest test_units + report / chain / compare / checks / names (493), tsc, oxlint, mypy.
- 2026-12-11 · OR-N8 - the overview's samples line; pytest report parts / autoreport / examples (72).
- 2026-12-11 · OR-N7 - *Copy as an issue*; Vitest (issue.test.ts), tsc, e2e test_checks_view (10); docs features.
- 2026-12-11 · The strip's selection with its total time (the owner asked how to pick states with *and*: it exists -
  Ctrl / Shift + click on another row; this says how long the result lasts). e2e test_overview_strip.
- 2026-12-11 · OR-D1 - the 3D map's labels placed around their point clear of the models; Vitest, tsc, oxlint, e2e
  test_globe3d, test_map_objects, test_map_smooth. (The 2D map draws no event names: nothing to change there.)
- 2026-12-11 · OR-D4 - the trail row on one line; e2e test_maps_names_pairs (10 / 10).
- 2026-12-11 · OR-D2 - an event's name in the active plot only; tsc, oxlint, e2e test_features (131 / 131).
- 2026-12-11 · OR-D3 - the strip's flags clustered by pixels; tsc, e2e test_flat_line_solo (11), test_less_clutter (2),
  test_overview_strip (4), test_plot_room (7), test_what_changed.
- 2026-12-11 · OR-N1 + OR-D6 - the Checks button's count and the *Automatic report* chip; tsc, oxlint, Vitest, e2e
  test_checks_view (10), test_first_minute (7), test_flat_line_solo (11), test_object_templates (5).
- 2026-12-11 · OR-S7c - the date joined to the clock time, a file whose time starts again said and opened in parts, the
  e2e of *The automatic check did not run*; pytest (test_bad_files + every csv / time / loader test), mypy, tsc, oxlint,
  e2e test_features -k D11 (6 / 6), test_checks_view (10 / 10); docs features / limitations, mkdocs --strict.
- 2026-12-11 · OR-S2b - the clock's time axis and *Start each file at 0*; Vitest (all), tsc, oxlint, e2e test_features
  -k D11 (5 / 5).
- 2026-12-11 · OR-S4b - an actuator at rest before take-off / after landing is not saturated (`chain.saturation`);
  pytest test_chain + every chain / gnc test; mypy.
- 2026-12-11 · OR-S6b - the page's statistics of a wrapping angle: `/api/stats` and `/api/compare/all` through
  `reportparts.with_circular` (the report's one rule); pytest test_compare_angles + the stats / compare tests; mypy.
- 2026-12-11 · CLEAN 1 - TASKS.md cut from 2,449 to the open work and the last two days' log (the rest: `git show
  1b2888ef:docs/dev/TASKS.md`); FI and REV marked DONE (their rows said IN PROGRESS after the last item was done);
  removed `docs/dev/SPEC_1_38.md` (the 1.38 spec, built) and `docs/performance_baseline.md` (phase 0 before the maps,
  not on the site, superseded by performance.md). `mkdocs build --strict` green.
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

- Earlier: `git show 1b2888ef:docs/dev/TASKS.md`.
