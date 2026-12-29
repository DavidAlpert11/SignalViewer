# Handoff of the managing session (2026-12-29, 03:10 UTC)

You are the technical manager of Signal Viewer's 1.65 from here: you own the result, decide, split the work, read every diff, merge, check, push, and go on until it is done.
Read first: `/CLAUDE.md`, `docs/dev/TASKS.md` (Current state, FIN-1), `docs/dev/briefs/FIN1.md` (**what is left**), skill `sv-agents`. This page is what those do not say.

## What the owner approved, and what stays his (his words, 2026-12-28)
"Approved: running these agents, and pushing to main by you only, after your checks. Not approved: force push, pull requests, changing the version, creating a tag, publishing a preview." "Do not loosen any permission." "Never skip or weaken a test to get green." "If a case does not work, tell me
plainly; do not tune the test to pass." Builders commit on their own branch, never push or merge; at most 3 builders at once, on tasks that share no file. 2026-12-29: "Every fault you see, fix"; ideas of similar tools may be taken; stronger agents (opus, fable) where they make the end better, Sonnet otherwise; aim to
finish as much as possible within four hours (until about 07:00 UTC). At the end ask him ONCE for the version and the tag.
He writes in Hebrew: answer in short, simple Hebrew, the result first; code, commits, docs in English. After each finished part a few lines: what changed for the user, what was checked, what was not, what is next. He tries main in parallel: push what is ready, say what to try, send pictures.

## How he wants the screens (learned the hard way)
- Nothing useful behind *More* when there is room; no menu with one thing in it; what fits is in sight, tidy, not crowded.
- An example is always in the form one writes (`-o {{results_dir}} -per {{run_index}} -perdata {{param_count}} {{param_pairs}}`), and under it, read only, what it really becomes - also before there are values.
- One clear ▶ with the whole plan beside it. What is a control must be seen at once. Everything by keyboard.
- The command and the results folder stay always open to edit.

## Built and on main in this round
The search by the limits (`steer.py`, `how_far.py`, `reach.py`, `steady.py`), the audit's fixes (`test_said_when_true.py`); Columns as circles and cards, saved columns; the command line, examples, folders; the steps' rail, Save beside the name, merging; the run bar with the whole plan (`RunBar.tsx`, `PlanLine.tsx`);
rounds in a process of their own (`launch/manager.py`, `launch/jobs.py`), the Runs page; no windows for runs on Windows (`outside.quiet`); saving (`study_save.py`, `study_move.py`, `study_files.py`, `study_pack.py`); Results (RES-1); letters mode. The words for users: `CHANGELOG.md`, *Next*.

## Traps
- `frontend/node_modules` of a worktree: a hard-linked copy (`cp -al`), never a link: `run.py` runs `npm ci` and empties what a link points at.
- Browser tests on a loaded machine fail by time. Before calling one *flaky*: run it alone, then five times beside six busy loops, with its state printed. Of five so called this round, three were real faults (a table that opened in another study; the page left on a round's old state; a page that asked no more).
- A fault of that family: read *is anything running?* BEFORE the state it goes with, never after.
- A setting that is read must be tried by a real round in a test (`windows: shown` failed every run and its test was green).
- A strong reviewer (opus) with "prove each by a script" found 11 + 12 + 15 faults that builders and tests had not. Use one on whatever has processes, locks or numbers before it goes to main.
- `os-check.yml` (`gh api -X POST .../dispatches`, inputs `os`, `tests`) runs named backend tests on a real Windows in 5 minutes.
- e2e in two worktrees at once: yes; more than about three heavy things on 4 cores: everything slows down.
- mypy, `tools/arch.py check`, `test_design_tokens`, `test_hebrew_glossary` after every merge: they are what broke.

## State of the checks at the handoff
- Backend: all of it green on 768d35afd (6,281); the study / sweeps part again on 8f3335782 (2,273). Since then: the run bar's second part, Results' B and C.
- Vitest: 1,891 at the last full run. e2e: about 60 files of the area ran in this round on merged trees; **the whole e2e suite did not run yet**; the nightly on GitHub neither.
- Windows (os-check): rounds, jobs, saving, packing, the engine: green.
