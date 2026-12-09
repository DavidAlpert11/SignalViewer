---
description: "The Sweeps examples: which settings hold (a drone's tuning table), working assumptions (Across and the decision page), many runs (a folder of flights, a Monte-Carlo folder), and the smart sweep on your PC."
---

# Many runs: the Sweeps examples

Help → Examples → *Many runs (Sweeps)*. Each opens the Sweeps area on a prepared study: the table, its columns and its
question are already answered, so you start from the result. All work offline; the data are written by generators
(`backend/svcore/example_data`) and the same everywhere.

## Which settings hold

**a drone's tuning: which settings hold** - `examples/sweeps/drone_tuning.csv` and `drone_tuning.svsweep`: 810 runs of a
roll controller, 45 parameter sets (`kp_roll`, `ki_roll`, `filter_hz`) each flown in 18 scenarios (wind, payload, gusts).
The steps: **Columns** (the app tells the scenarios you do not choose from the parameters you do), **Goal** (roll error
at most 5, overshoot at most 15, `kp_roll` at most 0.25, in every scenario - then the least energy), **Results** (opens
here: **12 of 45 sets hold**, the green lines; the best is kp 0.2, ki 0.02, 10 Hz at 47.86 Wh), **Decide** (three offers:
the recommendation with its margin to each limit, *Tune for...*, and the numbers for engineers) and the **report**
(`[[sweep]]`: the question, how it was answered, the journal, the best sets). Two runs went wrong quietly (energy three
times too high) for *Data health*; `drone_tuning_refine.csv` is a finer second sweep to merge.

## Working assumptions

**working assumptions: payload, wind, temperature** - `mission_assumptions.csv` / `.svsweep`: 1,296 runs; the tuning is
chosen for a planned mission (2 kg, 6 m/s, 20 °C) but none of the three is certain. It opens on **Decide / Across**: 26 of
27 combinations, most likely first. The answer: **no setting holds in all of them** (0 of 24), so the page offers a
recommendation with its risk (a limit broken in 19 of 25 other cases), a compromise, and the decision needed with three
ways out - accept a risk, loosen a limit by the least that is enough, or accept that nothing meets the limits. The first
look at the same question, one column only (the payload), is `payload_transfer.csv`; its HTML pages are in the
[gallery](../gallery.md). *Put it in the report* writes the Across part (`[[sweep across]]`).

## A folder of recordings

**many runs: a folder of flights** - `examples/folder_of_flights/`: ten ArduPilot logs of two copters and a `measures.json`
(the highest vibration, the lowest battery voltage, vehicle and date from the file name). A folder becomes a table, a row per
recording. **X8-A's vibration rises 18 → 67** over six flights (the last with clipping); X8-B stays near 17, but its flight of
17 Oct sagged to 13.6 V. Tick the worst row and *Open in Recordings*: the flight opens with its health check. The second
step is the Monte-Carlo folder (`examples/simulation/montecarlo`, 24 runs: mass x friction x seed): the heavy runs with little
friction overshoot 26 % and break both requirements; open the 24 as an **envelope** (*Many runs as an envelope* template).
From the command line: `signalviewer-cli summarize examples/folder_of_flights --measures examples/folder_of_flights/measures.json --out table.csv`.

## The smart sweep on your PC

**the smart sweep on your PC** - the demo of [the smart sweep](../smart-sweep-demo.md): a real simulation program
(`examples/smart_sweep_demo/sim.py`) run on your workers; *Next round* runs 768 coarse runs, *Run until converged* proposes
where to run next and finds the full grid's optimum with about 64 times fewer runs. Its second study,
[one parameter set for three drones](../common-gains.md) (`examples/drones`), is the same drones with their grid already run:
**14 of 150 gain values hold for every drone**, and the Pareto table says which.

## Try it on your own data

Open any table (CSV, Parquet) in Sweeps: the app proposes the roles of the columns; state the goal and the limits and read
the answer. See [Writing a report](../reports.md) for `[[sweep]]` and [A report and its template](report.md).
