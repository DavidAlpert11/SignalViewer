# The tests, designed anew (Rotem, 2026-12-31; adopted by the manager)

The owner: "The tests have to be fast and the build has to be fast"; "perhaps even specify the set of tests anew so that it is efficient, instead of opening the application all the time".
Measured: opening the application is about 9 % of the browser suite's seconds (38 % only in tiny files). The time is in building the same scene or study again for every test: Sweeps 65 files, 3,481 s;
3D and maps 27 files, 3,378 s; of 10,222 s. A story's check costs 1.85 s, an old test's 8.2 s.

## Where a test goes: write the assertion first, then take the lowest place where it can be written
| Place | For |
|---|---|
| Backend, the test client | the assertion reads an answer or a file: numbers, exports, reports, sweep rounds with the real manager |
| Vitest (node) | a function of state or props: a menu's rows, what a dialog offers, what a globe hook will draw |
| A story in the browser (`tests/e2e/stories.py`) | what needs a real browser: wiring, layout, focus, RTL, timing, canvas. One story per thing a person does, the data opened once |
| A whole path with real programs | sweep runs, the command line, the 3D page: few |

No layer of components without a server: jsdom draws neither uPlot, WebGL nor RTL, and the server costs 2 %. The aim, about: 45 stories with 700 checks, 25 whole paths, 10 drawn 3D tests, the needles; 4,000 s.
3D: ask the scene's data (`__svGlobe`), one scene per story, only ground tests wait for the ground. Drawn once each: the needle, ground with a sky, a model from far, picture export, light mode, the offline page, memory.

## The steps (each: the seconds before and after, and the proof that nothing is caught less; else reverted)
| | Step | Saves | Proof | State |
|---|---|---|---|---|
| 0 | 12 equal parts, uv, Chromium cached | 17 - 20 -> 12.7 min | the same tests | done |
| 1 | `test_sweep_cases.py` 14 cases to 4; `backend/tests/test_sweep_cases_route.py` runs the route with the real manager | 420 s, and the longest part | about 10 faults planted in the sweeps' routes and `svcore/sweep/`, each red in the new test | done 2026-12-31 (887deb41f): 624 -> 328 s in the browser, about 420 s of processor time added to the backend's parts; 10 of 10 faults red |
| 2 | `test_owner_map`, `test_map_calm` -> `test_story_map.py` (first: is `__svGlobe.widget` the same object after the story's BACK? else no gain) | 280 s | `tools/mutation_check.py` | built, proven and **not merged** (branch `agent/tests-2`, 502c30cd8): 335 s against 361, not the 280 planned. BACK gives back the same globe but not its camera nor its ground, and each check has to wait for the ground or two faults pass. Joining map files saves nothing; and one file of 900 s would hold a whole part |
| 3 | long repeats: `test_whose_answer` one order (the rule in Vitest); `test_study_demo` one run to the end, Hebrew checks the words | 200 s | planted faults | |
| 4 | one server and one page, reloaded for each test, in `test_features.py`; a guard after each test: no run, no file of a kind not known in the home, no live link | 500 s | two whole runs in shuffled orders, green | |
| 5 | `test_welcome_cards`, `test_open_drawn` as stories; an example's numbers in the backend | 370 s | `mutation_check` | |

The savings of 2 - 5 are estimates (from the ratio of stories), not measurements.
**Not:** reruns; a mocked server in the browser; one page whose state is put back without a reload (4 of 30 failed); a low-resolution test mode; four files at once; a rewrite of all; deleting for time alone.
## The set from a blank page, against what there is (an architect who had not read the tests, 2026-12-31)
The owner: "Are there tests that are no longer relevant? If we specified them anew, which would we choose?" **None is proven dead and no whole file is proven double**: nothing is deleted. The time is in where a test runs,
and the net has holes: of 20 values made wrong in `svcore`, 5 turned no backend test red. One hole was a fault for users: the CSV export wrote ten digits (mended).

| | Seconds today | From nothing | Within reach without rewriting all |
|---|---|---|---|
| Backend, 6,777 tests | 8,150 | about 3,000 | not known: 20 files hold 3,366 s, nobody looked inside yet (B5) |
| Browser, 1,255 tests | 11,546 | 3,000 - 4,000 (39 stories, 570 checks) | about 9,500 - 10,000 |
| Vitest | about 70 | the same | the same |

The order from here: **1b** the holes first, for every step's proof is "nothing is caught less": a comparison's `maxAt`; a `meanDiff` that is not the median; the onset of a step response; that `run.py` binds 127.0.0.1 only;
the needle on a time plot's canvas (ACCURACY row 11). Then **4**; then **4b** the 319 fixed sleeps in `tests/e2e` (356 s and more; the 14 worst files first) become waits for the end state; then 5, 3 (2 did not pay); then **B5** `--durations=40` on the 20 longest backend files.
So that it does not grow back, `tools/layers.py check` is to hold: a new browser file is a story; the count of fixed sleeps only falls; a backend file over 60 s or a browser file over 120 s needs its line. A new test is shown red once by a planted fault.
To keep although it looks odd: the matrix of recordings, *one voice* and *reports agree*, the random walks, the tests that count copies.

**2026-12-31, stopped here:** the whole check takes 10.5 - 10.8 minutes and was green several times. 1b and 4b are on main; 4b gave little (236 -> 197 fixed seconds: most guard *nothing happens*, or belong to screenshots). 4, 5, 3 and B5 wait until a task passes there.

**Stop** when the whole check is at most 10 minutes and green twice on one commit. After that a file is converted only when a task passes there, or when it is among the 20 longest and saves over 100 s.
