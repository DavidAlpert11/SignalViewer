# The search by the limits against 1.64 (2026-12-29; `tools/steer_bench.py --how near --seeds 4`)

19 problems with a known answer (`backend/tests/steer_cases.py`), the same first round and as many runs a round. *old near*: v1.64.0. The seconds were taken on a loaded machine.

| case | engine | meets all, seeds | first round that does | distance left | from the best | stopped early | s |
|---|---|---|---|---|---|---|---|
| far, 9 runs | near | 4/4 | 2 | 0.000 | 0.24% |  | 29.4 |
| far, 9 runs | old near | 1/4 | - | 0.280 | - | 4 | 2.7 |
| far, 25 runs | near | 4/4 | 2 | 0.000 | 0.24% |  | 20.6 |
| far, 25 runs | old near | 2/4 | - | 0.067 | - | 4 | 5.7 |
| far, tiny | near | 4/4 | 2 | 0.000 | 0.12% |  | 20.5 |
| far, tiny | old near | 2/4 | - | 0.167 | - | 4 | 3.0 |
| against | near | 4/4 | 2 | 0.000 | -3.00% |  | 30.2 |
| against | old near | 1/4 | - | 0.566 | - | 3 | 0.9 |
| edge | near | 4/4 | 1 | 0.000 | 0.00% |  | 25.7 |
| edge | old near | 4/4 | 1 | 0.000 | 0.46% |  | 13.1 |
| scenarios | near | 4/4 | 2 | 0.000 | -0.35% |  | 34.3 |
| scenarios | old near | 0/4 | - | 0.150 | - | 4 | 0.6 |
| 2 params | near | 4/4 | 2 | 0.000 | 0.01% |  | 52.6 |
| 2 params | old near | 2/4 | - | 0.012 | - | 2 | 9.1 |
| 5 params | near | 4/4 | 3 | 0.000 | 0.01% |  | 123.6 |
| 5 params | old near | 0/4 | - | 0.366 | - | 4 | 0.4 |
| 10 params | near | 4/4 | 6 | 0.000 | 0.02% |  | 61.2 |
| 10 params | old near | 0/4 | - | 1.341 | - | 4 | 0.8 |
| words | near | 4/4 | 2 | 0.000 | 0.00% |  | 23.0 |
| words | old near | 0/4 | - | 0.299 | - | 4 | 0.5 |
| failed runs | near | 4/4 | 4 | 0.000 | 0.00% |  | 19.8 |
| failed runs | old near | 0/4 | - | 0.404 | - | 4 | 0.4 |
| two valleys | near | 4/4 | 4 | 0.000 | 0.66% |  | 41.7 |
| two valleys | old near | 0/4 | - | 0.494 | - | 4 | 0.4 |
| rough | near | 4/4 | 3 | 0.000 | -0.32% |  | 64.7 |
| rough | old near | 0/4 | - | 0.314 | - | 4 | 0.6 |
| yes / no | near | 4/4 | 2 | 0.000 | 0.28% |  | 42.6 |
| yes / no | old near | 1/4 | - | 1.000 | - | 3 | 0.5 |
| flat far away | near | 4/4 | 3 | 0.000 | 0.00% |  | 35.6 |
| flat far away | old near | 0/4 | - | 0.306 | - | 4 | 0.4 |
| aim | near | 4/4 | 7 | 0.000 | -0.14% |  | 66.4 |
| aim | old near | 0/4 | - | 2.224 | - | 4 | 0.8 |
| no solution | near | 0/4 | - | 0.471 | - |  | 33.2 |
| no solution | old near | 0/4 | - | 0.815 | - | 4 | 0.4 |
| easy | near | 4/4 | 1 | 0.000 | -0.80% |  | 10.7 |
| easy | old near | 4/4 | 1 | 0.000 | 15.40% |  | 8.1 |
| drone | near | 4/4 | 1 | 0.000 | -0.98% |  | 13.9 |
| drone | old near | 4/4 | 1 | 0.000 | 7.42% |  | 12.5 |
