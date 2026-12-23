# Truth: the calculation's defects (condensed from the agent's report)

Seen by running unless marked. Paths under `backend/svcore/`. **Checked again by the manager:** 1 (study 60 / 2.348, Results 40 / 15.671) and the merge (A 15 hold; A+B+C 0 of 719 with `_source` a scenario, 42 ignored, 43 as an option). None touches an RN-2 file.

| # | Defect | Where | Smallest fix | Test |
|---|---|---|---|---|
| 1 | Same set in two rounds: the loop, Next runs and report take the oldest run, Results the worst | `sweeps_common.py:444`, `montecarlo.py:410`, `sweep/evaluate.py:140` | one shared `counted_rows()`: newest round per set, scenario, seed | repeat +20: both give 40 / 15.671 |
| 2 | Rows of no run are ranked | `launcher.py:2462`, `sweeps_common.py:243` | skip `matched == 0`; `matched`, `program_run_id` ignored | the best is a set that was sent |
| 3 | A scenario that failed in every run disappears | `sweeps_common.py:409`, `sweep/evaluate.py:152`, `launcher.py:2423` | failed / missing runs as rows with empty outputs and a `state` | every wind = 5 crashes: none holds |
| 4 | An empty goal value is ignored by Results | `sweep/evaluate.py:408`, `:611` | any empty -> the set does not hold | both best 40 |
| 5 | Old files enter new rounds (one shared folder, never emptied) | `launcher.py:1820` | only files newer than the round's `started` | start over, run 2 crashes: failed |
| 6 | *Near* moves sets outside the range to its edge and believes their scores | `next_sets.py:477` | leave them out of the engine's grid | 80 keeps 15.421 |
| 7 | `fill` never reaches Results or the kept file | `sweeps_common.py:173`, `launcher.py:2505` | apply it there; leave out sets with an empty input | no best with "gain = -" |
| 8 | An undefined text column (`status`) leaves no best | `sweeps_common.py:199`, `:241`; `sweeps/studyStore.ts:111` | ignored in a study that runs | best unchanged |
| 9 | `Azimuth` beside `azimuth`: two columns, no set holds | `launcher.py:244` | same but for case is one | best 60 |
| 10 | Inputs slightly rounded: every run "missing", yet ranked | `launcher.py:1830`, `:1740` | number first, then the nearest run; say the difference | 4 of 4 back |
| 11 | A limit on an input does not stop runs that cannot pass | `next_sets.py:60` | input limits filter the next runs too | limit >= 80: nothing below is sent |
| 12 | The round filter re-ranks Results | `RoundFilter.tsx`, `ResultsSide.tsx:48` | show is not count | - |
| 13 | Exit code 1 with a result file is counted, nothing said | `launcher.py:2252` | keep it and say so | - |
| 14 | Server messages in English on the Hebrew screen | `sweeps_common.py:528`, `:615` | send a code | - |

Order: 1 + 2, 3 + 4, 5, 8 + 9, 10, 6 + 7 + 11. 1 - 4 can change the best of old studies: say it in the CHANGELOG.
Right today: the goal of now everywhere; equal repeats; Monte Carlo with new seeds; one missing scenario of a set.
