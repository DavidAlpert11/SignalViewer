# Handoff to the managing session (written 2026-12-24 by the "whole app" session)

One session manages everything from here. This page is what the **whole-app session** leaves; the **Sweeps session** leaves
its own. Read both, then `WOW_APP.md` ("THE RULE", "How he really works", "Building"). Delete this file when all of it is done.

## Where the work is

| Work | Where | State |
|---|---|---|
| The whole app: recordings, map, reports (WA-1 - WA-14) | branch `claude/wow-recordings`, pushed | built, **not on main** |
| Inspection in local metres (INS-L1 - L4) | the same branch | built with tests; not yet shown to the owner |
| Sweeps | `main` (session "תכנון מחדש של אזור Sweeps") | its own handoff; at this writing nothing in TASKS.md says it is done |

`main` was merged into the branch on 2026-12-24 (up to `6dc34def`). No work is open outside git.

## Agreed with the owner

- Answer him in Hebrew, short, result first. Code, commits, docs in English. The version is not changed unless he asks.
- **Nothing made for one recording.** Every line, plot, gap and report comes from recognition and general rules; a new finder is
  measured (false alarms, planted faults, every example) before it goes in.
- He approved this order: engine of gaps and the report -> parts that move -> the picture of the ground. Those are done.
- He asked to go on to the end without waiting for him. The branch goes to main only when Sweeps is done and the whole e2e
  suite passed. For INS-L he wants pictures and a short summary **before** main.
- Never "caused by": *followed*, *came and went with*, *a match in time*. Never a fixed threshold for a navigation gap.
- 3D maps only, in the report too. *Landscape* (the made-up ground) is a choice, not the default: a report goes to others.
- INS-L: no results, numbers or code of the paper or of its two repositories (no licence there); synthetic data only.

## Left to do, in this order

1. **Both sessions stopped, one writer.** Before touching a file, see that neither old session is still pushing.
2. **INS-L, finish:** open `examples/inspection_local/location_error_run3.csv` in the app, look at the 3D view and the report, send
   the owner pictures. Known: the vehicle's model is drawn at its real size (15 m) and is huge beside a 30 m site; colouring a
   track by the GNSS flag was said not to show when set by a script - check by hand, report it, do not fix it there. Out of its
   scope, open: many runs' chips grouped, points drawn as 30 m poles, event marks in 3D for a CSV.
3. **No 2D map in the app:** Settings *Always flat*, the fallback without WebGL (`GeoChart.tsx`), the command line's `map` default,
   `report_assets/map.html`. Old sessions must still open. (The ready report parts draw no flat map already.)
4. **Compare against the noise**, and one answer to "who parted first".
5. **Fewer controls:** the top bar and the start, from `sketches/app_plan.html`.
6. **Checks never run on the branch:** the whole e2e suite; the whole backend suite since the merges (only the files that touch
   each change were run). Then merge main into the branch once more, then the branch to main.
7. A release only if he asks (`sv-release`).

Waiting for the owner, not blocking: the header of the precise GNSS that rides along (he does not know yet); the Hebrew name of
the Sweeps area (asked in that session).

## Known to be weak - say it, do not hide it

- A gap that happened once is tied to another by both edges: 1.6 % by chance, and in a crowded recording a real match is named
  about a third of the time, else silence. A relation is said only from three times on.
- The sign of a control surface is a convention (positive: trailing edge down).
- *Landscape* is detailed in Israel and around it, coarse elsewhere.
- A signal computed from the error itself explains nothing: `run_gaps.why` leaves it out only when it does not lead in time.

## Traps met

- A merge: look for `<<<<<<<` before `git add -A`. The frontend's report text has ONE writer, `reportDoc.docOf`.
- `tests/e2e` need `SV_CHROMIUM=/opt/pw-browsers/chromium` inline; three files at once is the most this machine takes.
- e2e tests start with a drawn view now; one that needs an empty start uses `empty_start(home)` (`tests/e2e/conftest.py`).
- `test_stop_continue` and some Sweeps tests failed on a clean main too on 2026-12-24 morning: compare before blaming a change.
