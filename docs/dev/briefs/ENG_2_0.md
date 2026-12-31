# Stage 2: the engineering base (one round, at most)

Status: LOCKED 2026-12-31 with the architect's changes. Measured on 1.65.1; a change that does not move its number is reverted.

## The start
| What | Number | How |
|---|---|---|
| Clean install -> the app runs | pip 15 s, npm ci 5 s, UI build 43 s | 2 cores, packages from a near mirror |
| UI bundle | 17 MB (`frontend/dist`, maps and 3D in chunks of their own) | `du` |
| `quick_check` after a change | 472 s, cut short at 61 % by a red test; about 11 min green (estimate). Vitest 147, mypy 84, tsc 77 s, side by side 164 s | 2 cores |
| Tests in *core* that were never measured | 387, 33 whole files among them, the slow kind (processes, clocks) | `tools/layers.py` |
| Backend, whole | 13 min 15 s | 4 cores, 2026-12-28 |
| nightly / build on GitHub | 24.7 min (five e2e jobs waited 8.6 - 10.4 min in the queue; 283 job-minutes) / 23 min | runs 52706901859, 52719083889 |
| e2e, added up | 9,806 s in 219 files; 20 files take 5,051 s | `tools/test_layers.json` |
| A typical change | 4 files (median), 19 (p90) | last 200 commits |
| What an agent reads first | CLAUDE.md 1,821 words, TASKS.md 14,495, the skills 8,292; ROADMAP.md 80,548 | `wc -w` |
| Nightly before the last two green ones | 11 of 13 red | runs list |

## The tasks, in order
Builders that run tests: **one at a time** (2 cores: two make false reds and false times). A second only when its checks run on GitHub.

| | Task | Goal | State |
|---|---|---|---|
| E0 | On GitHub, Linux only, by hand: `ci.yml` with *full* (backend in 4, e2e in 8, checks), and a workflow that measures the tests anew (`make_test_map.py`, `layers.py times e2e`) and hands back the json files | main checked whole once a session in about 16 min, no queue | |
| E1 | `quick_check --fast`: only the side that changed; `vitest --changed`; the area's test files, shortest first, 60 s of them, the rest named. Default: all of today's, on a core that was measured. `layers.py check` fails above 150 unmeasured tests | 2 min / 10 min on 2 cores || done 2026-12-31: `--fast` 16-50 s on 4 shared cores, default 791 s; `layers.py check` tells the unmeasured, does not fail; the measure is still to run |
| E1b | `test_two_studies…` sets the computer's cores itself, and a new test says what a user with 2 cores sees (*waiting*, then it starts). **A real fault:** `launch/jobs.py pool_size` - a user asks for 5 runs at once on 4 cores, is told 5, and gets 4. Own commit, opus reviews | what is said is what runs | |
| E3 | `tools/accuracy.py`: a list of row -> function; a row that is not built prints NOT BUILT and never passes; whoever builds a flagship adds its row. The 20 M-row file never in `quick_check` | rows 1-10 and 15 run | |
| E4 | CLAUDE.md, TASKS.md, ROADMAP.md, docs/dev: what guides work stays, the rest goes (git keeps it). After E1 where they share a file. Dead exports in a commit of their own | what a session must read: under 4,000 words | |
| E2 | `test_sweep_cases` 14 cases to 4, after the cause of *one case of 14 a night* is found and a backend test runs the route with the real manager. `test_globe3d`: the share of its fixtures first. Proof: a fault planted in the server | the two at half their time | |

**Exit:** the full Linux check green twice on one commit. Watch: `test_jobs_told` (Windows), `test_remote_runs`, `test_globe3d::test_camera_on_the_object_zooms_towards_it`, `test_name_tree`, `test_sweeps_start_clean`.

## Not now, and why
- `svcore/loop.py` (3,744 lines, 32 of the last 200 commits): its net of tests is what is red; the net first. Flagship 2 is a new module, no new function in `loop.py`.
- `test_owner_map` (471 s): every test opens a run; flagship 1 makes it faster by itself.
- Nightly's wall: it is the queue of 27 jobs, not one long job.
