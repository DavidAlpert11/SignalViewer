# What in the code's structure slows a change (Rotem, 2026-12-31; adopted by the manager)

The owner: "Does the code need to be simplified and written modularly in the right way, now that we know what there is, so that maintenance and development are quick later on?"
**The answer: in part. No rewrite and no general round.** One file that runs away and one coarse rule in the choice of tests are what slows; the layers are right.

Measured on the last 1,500 commits: an ordinary change touches 3 source files in 2 layers and 22 lines; `svcore` never needs `app`; no circle in the backend. What costs is the reading: 2,040 lines for those 22.
`svcore/loop.py` went from 289 lines (12-06) to 2,840 (12-26) to 3,752, is in 11 % of all commits and in 20 repairs. The earlier cut of `launcher.py` paid: 45 commits since, 1 file and 853 lines read each.

| | Step | What becomes quicker | Proof | State |
|---|---|---|---|---|
| 1 | `tools/arch.py`: a changed constant or import brings the tests of the functions that read the name, not every test that says the file's name | 13 trials in 10 files: 2,249 -> 502 test files, 47,589 -> 6,127 s; the check of a finished task, not `--fast` | a fault planted in about 20 constants: whenever the wide set is red the narrow one is. Constants made of constants have to be followed | **done** 2027-01-01: 25 planted, 0 missed; in the 13 trials 2,276 -> 1,529 files and 48,231 -> 34,749 s, far less than the trial said (its rule missed a fault). More would need a higher MOST in `make_test_map.py` and a new measure |
| 2 | `arch.py check`: a file over 1,000 lines may not grow by more than 50 unsaid | stops the next one | a test, and 60 lines added by hand | done |
| 3 | `loop.py` in 10 parts behind its door, in the order of [`loop_parts.json`](loop_parts.json) (no circle; one knot of three: `busy`, `settle`, `_hear_manager`; the largest part 708 lines) | lines to read per change: 3,752 -> 970 in the middle (127 commits replayed) | all 308 names and signatures equal, byte for byte; the tests that patch `loop.X`; `--all` once; a new measure | **done** 2027-01-01 (`svcore/rounds/`, the largest part 670 lines; lines to read per change 3,761 -> 951) |
| 4 | typed answers: a route moves to `api.gen.ts` when a task touches it (396 routes without `response_model`) | one hand-edited file less per change | tsc | a habit, no round |

In step 3 the module's state (`_LOCK`, `_ENTRY`, `_STOP`...) lives in one part, and the parts call through the module, never a copied name.
**Not worth doing:** a rewrite or a new scheme of modules; cutting `chain.py`, `cli.py`, `store.py` (they do not grow, or are one thing); taking the hidden imports out; one file for both languages.
