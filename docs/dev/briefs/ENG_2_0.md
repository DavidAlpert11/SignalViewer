# Stage 2: the engineering base (one round, at most)

Status: DRAFT, before the architect's one look. Measured 2026-12-31 on 1.65.1; a change that does not move its number is reverted.

## The start
| What | Number | How |
|---|---|---|
| Clean install -> the app runs | pip 15 s, npm ci 5 s, UI build 43 s | 2 cores, packages from a near mirror |
| UI bundle | 17 MB (`frontend/dist`, maps and 3D in chunks of their own) | `du` |
| `quick_check` after a change | 472 s, and red: 2 tests of `test_rounds_manager` ask for more than 2 cores | 2 cores |
| Backend, whole | 13 min 15 s | 4 cores, 2026-12-28 |
| nightly / build on GitHub | 24.7 min (283 job-minutes) / 23 min | runs 52706901859, 52719083889 |
| e2e, added up | 9,806 s in 219 files; 20 files take 5,051 s | `tools/test_layers.json` |
| Waits written as time in e2e | 303 calls in 117 files, about 330 s | grep |
| A typical change | 4 files (median), 19 (p90) | last 200 commits |
| What an agent reads first | CLAUDE.md 1,821 words, TASKS.md 14,495, the skills 8,292; ROADMAP.md 80,548 | `wc -w` |
| Nightly results before the last two green ones | 11 of 13 red, 2 cancelled (many were real faults, fixed) | runs list |

## Proposed, by gain
| | Task | Why | Goal | Who |
|---|---|---|---|---|
| E1 | Three layers with a name each: `quick_check --fast` (tsc, lint, Vitest and tests of what changed), default (before a push), `--all`. The two tests that need 4 cores stop needing them | 472 s for each small change | 2 min / 10 min on 2 cores, green | builder |
| E2 | The three heaviest e2e files (`test_owner_map` 471 s, `test_sweep_cases` 460 s, `test_globe3d` 359 s): what needs no screen goes to the backend or Vitest, proved with `tools/mutation_check.py`; nightly's *studies-real* in two parts | half of e2e's time is in 20 files | the three at half their time; nightly under 18 min | builder |
| E3 | `tools/accuracy.py`: runs `ACCURACY.md`, writes its results | condition 4 of 2.0 has no command | one command, all rows but 13 and 14 | builder |
| E4 | CLAUDE.md, TASKS.md, ROADMAP.md, docs/dev: what guides work stays, history goes (git keeps it); the unused exports and the two components nobody imports go | 100,000 words before the first line of code | what a session must read under 4,000 words | manager |

## Not now, and why
- `svcore/loop.py` (3,744 lines, 32 of the last 200 commits) is the file that changes most. The flagships hardly touch it, and splitting it risks what was just finished (Sweeps). When a flagship needs it.
- A cache of Playwright's browser on GitHub: 75 s a job; small beside the tests.
