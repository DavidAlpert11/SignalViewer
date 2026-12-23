---
description: "Find one set of control gains that holds for several systems or payloads: the values that hold in every table, why the others fail, and the runs behind each value."
---

# One parameter set for many systems

*Sweeps → File ▾ → New study… → I have results*, then add each system's table (*Add table* in the Data step).
You have run a sweep for each of several systems - three drones, say - and they
must all fly with **the same gains**. Each table has its own scenarios (wind, mass), its own limits and its own
goal. Signal Viewer finds the values of the shared parameters that hold in **every** table, and ranks them -
the Results tab **All systems together**, shown when the study has two tables or more (a study with one table
is ranked on its own).

## The question, in a study file

A study (`<name>.svstudy.json`) is built in the app - what varies and the goal in *Columns and goal*, how to run in *Next runs ▸ Run settings* - and saved with *File ▾ →
Save*; *Open a saved study* opens it again, and the same file is read by the command line.

| A column is… | Meaning | Example |
|---|---|---|
| **Shared** | In every table (after the names are paired). One value is chosen for all. | Kp, Ki, Kd |
| **Scenario** | This table only. The choice must hold for every value of it you keep. | wind, mass |
| **Local** | This table only. Each table picks its own best value. | a filter |
| **Output** | A result of the run. | overshoot, settling time |

- **Names:** `P_gain` in one table and `Kp` in another are proposed as one name; you confirm.
- **Per table:** the scenario values that count, the constraints (`overshoot < 8`), the goal (minimise
  `settling_time`), and how scenarios combine - the **worst case** (default) or the mean.
- **Tables are paths or globs** next to the study: a new results file in the folder is read on the next open.

## The answer

For each value of the shared parameters that was run:

1. it **holds in a table** when some local value makes every scenario's run exist and meet the constraints
   (a missing run counts as a failure: *not run*);
2. its **score** in that table is the worst (or mean) goal over the scenarios, with the best local value;
3. it **holds for all** when it holds in every table.

With the same goal in every table, the values are ranked by the **worst table**; with different goals they are
ranked on the **Pareto front** (no other value is better in every table). A rejected value says which table,
scenario and constraint failed, and by how much. Only values that were run are chosen - to try new ones, run
the next round from the **Next runs** step (*Run from the app*). *Export CSV…* in the systems together writes the whole ranking; *File ▾ → Report
of the study…* writes one HTML page of it (each table's goal and limits, the shared answer with each table's
verdict, the rounds run).

## Next runs to try

The **Run** column on the right of the study says what the next round will run, or what is still missing for
it. The next round is a batch of **20 candidate values** (the batch size) of the shared parameters,
each expanded to its runs in every table (its scenarios × local values) - so a batch is a few hundred runs. *Run round N* runs it (on this PC's workers or through your farm's
[launcher](launcher.md)); *Only write the files* only writes it for a launcher of your own. Each run has a
reason:

- **refine** - around the best values, at half the local step;
- **boundary** - between a value that holds and a neighbour that fails;
- **gap** - values run in some tables but not in others.

Proposals stay inside the study's search space (bounds, smallest step, allowed values, constraints on the
shared parameters themselves) and are written to `next/round_<k>/<table>.csv` with a `run_id`, `reason` and
`round` column. A proposal still pending is never proposed again; when results come back with the `run_id`
(or the same values) it is marked done.

## Monte Carlo

When each run draws random values (noise, gusts, sensor errors), one run of a set says little: a set is judged
over **samples** - the same set and scenario run with several seeds. The study's `monte_carlo` block says how
(absent: no Monte Carlo, every study as before):

```json
"monte_carlo": {"count": 20, "seeds": "1:20", "mode": "per_run", "statistic": "p90",
                "adaptive": {"top": 5, "up_to": 100}}
```

- **`mode`** - `per_run` (default): every set × scenario runs once per seed, and **every set gets the same seeds**
  (common random numbers - two sets are compared on the same draws, so a small difference shows with few
  samples); each sample is its own run, with its seed in the `seed` column (`column` renames it) and the
  placeholders `{{seed}}`, `{{mc_index}}` (1, 2, ... - the seed's place) and `{{mc_count}}`. `inside`: one run per
  set × scenario; your program draws the samples itself (`{{seed}}` - the same base seed for every set - and
  `{{mc_count}}` of them) and writes **one row per sample** (with its seed, or the rows are numbered in order).
- **`seeds`** - as Columns reads values (`1:20`, `3, 7, 11`); default 1 .. `count`.
- **`statistic`** - how a set's samples in one scenario are judged: `mean` (default), `median`, `p90` (the value 90 %
  of the samples reach - the pessimistic side for a goal to minimise or to maximise) or `worst`. Then the table's
  *Judge each set by* (worst case, mean ...) across the scenarios, as always.
- **Conditions are chance constraints**: a set holds in a scenario when enough of its samples meet the limit -
  all of them for `worst`, 90 % for `p90`, half for `mean` and `median` (`chance: 0.95` says another share).
  A sample with no result counts as failing; missing samples are not invented - each set is judged on the samples
  it has (*samples* per set), and *Run the missing scenarios* runs a missing seed too.
- **A column named `seed`, `mc`, `mc_index` or `iteration`** in a table you open is guessed as the **Monte Carlo
  seed** (not a scenario): Results judges its samples the same way (`mean` unless the study says otherwise).

**Is the best really better?** With Monte Carlo the answer (Results, `study rank`, the study's report) gives the
leading sets a 95 % interval and compares **the best with the runner-up on the seeds both ran** (a paired
bootstrap, 2,000 resamples, the same every time): *better with 95 % confidence* when the interval of the difference
leaves out 0, else *cannot tell apart - more samples needed*; with fewer than 10 common samples (20 for `p90` and
`worst`) *too few samples*.

**More samples for the leaders only** (`adaptive`): while the best and the runner-up cannot be told apart, the
next round gives the best `top` sets the next seeds (`step` of them, default `count` - the same new seeds for each)
until they are told apart or have `up_to` samples; then the search goes on. *Run until a stop condition* (and `study loop`) does it by itself;
`study next --samples` (or *More samples for the leaders* beside the verdict in Results) makes one such round. A round of more samples
only does not count as "the best unchanged" for convergence, and the loop does not call a race converged while more
samples could still decide it; the stop rules (*runs*, *hours* ...) count these runs like any other.

**In the app.** *Columns and goal ▸ Monte Carlo* (beside *Linked parameters* and *Design choices*) turns it on and sets the
samples per set, the seeds (checked as you type; empty: 1 .. samples), who runs the samples (*One run per seed* - the
command gets `{{seed}}` - or *My program runs them* - it gets `{{mc_count}}`) and *More samples for the leaders*
(off by default; the leading sets, up to how many samples). The seed column is the app's: once on, the columns table
of a study run from the app shows it as a fixed *Monte Carlo seed* row with the seeds as its values; turning Monte
Carlo off removes it (a column given the role *Monte Carlo seed* becomes it). For a table you open, the role is one of the *Role* list in *Columns and goal*, like the others, and the section says how many samples per set and scenario the table holds - there is
nothing to choose: the samples are already there. The statistic is chosen once, with the goal (*Over the samples:
the mean*, then *across the scenarios: worst case*); the Monte Carlo section names it. *Results* says the verdict under the best set
in one sentence - *better than the runner-up with 95 % confidence (n samples)*, *cannot tell apart - more samples
needed* or *too few samples* - with the leading sets' intervals, and **More samples for the leaders** beside a verdict
that is not *better* when the study runs from the app one run per seed. *Next runs ▸ Rounds* marks a round of more
samples as such.

Command line: `signalviewer-cli study-set STUDY --mc 20 --mc-statistic p90 --mc-adaptive 5,100`
(`--mc-seeds`, `--mc-mode inside`; `--mc 0` turns it off); `signalviewer-cli sweep table.csv --mc-statistic worst`
for a table with a seed column.

## The command line

```bash
python -m signalviewer.study rank   drones.svstudy.json [--csv ranking.csv] [--json]
python -m signalviewer.study next   drones.svstudy.json          # writes the round; exit 3 = nothing left
python -m signalviewer.study status drones.svstudy.json
```

`SignalViewer.exe study …` does the same from the Portable. Exit codes: 0 ok, 1 error, 3 nothing left to
propose at the smallest step.

## The example

The last step of *Help → Examples → a smart sweep on your PC* opens it (`examples/drones/`, made by `tools/make_drone_sweeps.py` from a toy
attitude-loop model): a light quad (wind; overshoot < 8; fastest settling), a heavy hexa (mass × wind;
overshoot < 12 and motor saturation < 0.9; least energy) and a VTOL whose columns are called `P_gain`,
`I_gain`, `D_gain`, with a local filter and a few runs missing.
