---
name: signalviewer-sweeps
description: Work with many runs in Signal Viewer (Sweeps) - make one results table from a folder of recordings (a row per run, parameters from file names, measures), find which parameter sets meet every condition in every scenario and the best of them, find what sets the runs whose result differs apart, study a choice across a column's values (working assumptions), and run a study's rounds headless. Use when the user has a parameter sweep, a Monte Carlo, a test matrix or tuning runs.
license: MIT
---

# Many runs (Sweeps)

Find the command as the `signalviewer` skill says. A results table has **one row per run**: the inputs (parameters
the user chooses, scenarios they do not), and the outputs (results). CSV, Parquet or Excel, or a folder of them.

## Steps

1. **From recordings to a table** (when the runs are recordings, not a table yet):

   ```bash
   signalviewer-cli summarize logs/ --measures measures.json --pattern "kp_{kp}_wind_{wind}" --out table.csv
   ```

   `measures.json`: `{"measures": [{"name": "max roll", "signal": "ATT.Roll", "op": "max", "where": "Mode == 1"}]}`;
   ops: max, min, mean, rms, std, range, first, final, at (with `"t"`), argmax, argmin, overshoot, settle. The
   pattern reads the parameters from the file names. A recording with a checks file adds its verdict columns.
2. **Read the table with no question asked:** `signalviewer-cli report --auto --sweep table.csv --out round.html` - the
   best set by its worst case, what moves each result, failures, what to try next.
3. **Which sets hold:** write the question and ask:

   ```json
   {"conditions": [{"column": "overshoot_pct", "op": "<=", "value": 15, "mode": "all"}],
    "combine": "and", "goal": {"column": "energy_wh", "direction": "min"}}
   ```

   `signalviewer-cli sweep table.csv --question question.json --top 5 --json` - how many sets meet every condition
   in every scenario, and the best. A study saved by the app (`.svsweep`) is a question too. Exit 1: none holds.
4. **Why some runs differ:** `signalviewer-cli why table.csv --result COLUMN [--rule "> 5"] --json` - the columns
   that separate those rows, then the ones that lean, with the odds of chance.
5. **Across a column** (payload, wind - a value not known in advance): `signalviewer-cli sweep-across table.csv
   --question study.svsweep --column payload_kg --out across.html` - the set chosen for each value tried at the
   others, and a robust choice. `--json` for the numbers.
6. **The next rounds** of a study (headless): `python -m signalviewer.study status|next|loop STUDY` - see
   `python -m signalviewer.study --help`. It runs the user's programs: ask before `loop` or `submit`. How many runs
   the envelope holds, and what round 1 would take, without running anything: `python -m signalviewer.study pool
   STUDY --pick first --n 20` (`spread`, `where --where "Kd > 10"`, `all`).

## Try it

```bash
signalviewer-cli sweep examples/sweeps/drone_tuning.csv --question examples/sweeps/drone_tuning.svsweep --top 3
signalviewer-cli why examples/sweeps/drone_tuning.csv --result overshoot_pct --top 3
```

## Tell the user

How many sets hold out of how many, the best (its values and goal), which condition limits the rest, and the command.
Say plainly when nothing holds and which condition is closest.
