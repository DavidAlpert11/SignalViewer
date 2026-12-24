---
description: "The Sweeps examples: the settings that meet the limits in every scenario (a drone's tuning table), a tuning and its working assumptions (Across and the decision page), a folder of recordings, a row each (with a Monte-Carlo folder), and a smart sweep on your PC."
---

# Many runs: the Sweeps examples

Help → Examples → *Many runs (Sweeps)*. Each opens the Sweeps area on a prepared study: the table, its columns and its
question are already answered, so you start from the result. All work offline; the data are written by generators
(`backend/svcore/example_data`) and the same everywhere.

## The settings that meet the limits in every scenario

**the settings that meet the limits in every scenario** - `examples/sweeps/drone_tuning.csv` and `drone_tuning.svsweep`: 810 runs of a
roll controller, 45 parameter sets (`kp_roll`, `ki_roll`, `filter_hz`) each flown in 18 scenarios (wind, payload, gusts).
The steps: **Columns and goal** (the app tells the scenarios you do not choose from the parameters you do; in the same
table the goal: roll error at most 5, overshoot at most 15, `kp_roll` at most 0.25, in every scenario - then the least
energy), **Results** (opens
here: **12 of 45 combinations meet the limits**, the green lines; the best is kp 0.2, ki 0.02, 10 Hz at 47.86 Wh), **Decide** (three offers:
the recommendation with its margin to each limit, *Tune for...*, and the numbers for engineers) and the **report**
(the guide: *Decide*, then *Put it in the report*; `[[sweep]]`: the question, how it was answered, the journal, the best sets). Two runs went wrong quietly (energy three
times too high) for *Data health*; `drone_tuning_refine.csv` is a finer second sweep to merge.

## A tuning and its working assumptions

**a tuning and its working assumptions** - `mission_assumptions.csv` / `.svsweep`: 1,296 runs; the tuning is
chosen for a planned mission (2 kg, 6 m/s, 20 °C) but none of the three is certain. It opens on **Decide / Across** (the guide: *Show them in Data* - 24 lines, none green - then *Put it in the report*): 26 of
27 combinations, most likely first. The answer: **no combination meets the limits in all of them** (0 of 24), so the page offers a
recommendation with its risk (a limit broken in 19 of 25 other cases), a compromise, and the decision needed with three
ways out - accept a risk, loosen a limit by the least that is enough, or accept that nothing meets the limits. The first
look at the same question, one column only (the payload), is `payload_transfer.csv`; its HTML pages are in the
[gallery](../gallery.md). *Put it in the report* writes the Across part (`[[sweep across]]`).

## A folder of recordings, a row each

**a folder of recordings, a row each** - `examples/folder_of_flights/`: ten ArduPilot logs of two copters and a `measures.json`
(the highest vibration, the lowest battery voltage, vehicle and date from the file name). A folder becomes a table, a row per
recording. **X8-A's vibration rises 18 → 67** over six flights (the last with clipping); X8-B stays near 17, but its flight of
17 Oct sagged to 13.6 V. The guide: *Show X8-A* puts its six flights on top, ticked; *Open the worst flight* opens the flight of 7 October with what Checks found; *Show the Monte-Carlo folder* is the last step. The second
step is the Monte-Carlo folder (`examples/simulation/montecarlo`, 24 runs: mass x friction x seed): the heavy runs with little
friction overshoot 26 % and break both requirements; open the 24 as an **envelope** (*Many runs as an envelope* template).
From the command line: `signalviewer-cli summarize examples/folder_of_flights --measures examples/folder_of_flights/measures.json --out table.csv`.

## A smart sweep on your PC

**a smart sweep on your PC** - the guide has three steps (*Next round*, *Run until converged*, *Open the three drones' study*); the demo of [the smart sweep](../smart-sweep-demo.md): a real simulation program
(`examples/smart_sweep_demo/sim.py`) run on your workers; *Next round* runs 768 coarse runs, *Run until converged* proposes
where to run next and finds the full grid's optimum with about 64 times fewer runs. Its second study,
[one parameter set for three drones](../common-gains.md) (`examples/drones`), is the same drones with their grid already run:
**14 of 150 gain values meet the limits for every drone**, and the Pareto table says which.

## An envelope run round after round

![The example's envelope in Columns: Kp, Ki, Kd typed as in MATLAB, wind as the scenario, 38,496 runs counted](../images/68_sweeps_envelope.png){ .sv-shot loading=lazy }

**an envelope run round after round** - the guide has two steps (*Run round 1*, *Run until a stop condition*). Your
program is played by `examples/run_envelope/pid_run.py`: it reads one run's JSON and writes `statistics_<n>.csv`
(`Kp,Ki,Kd,wind,overshoot,settling_time,motor_sat,energy,phase_margin,run_id` - any file name; each row finds its run by
`run_id`). *Columns and goal* holds the values as typed (`Kd: 1:1:15, 18`, `Kp: 1, 2`, `Ki: 1:0.01:5`, three winds: 12,832 sets,
38,496 runs) and what is asked of the outputs: `overshoot < 5`, `phase_margin > 45` and the least `energy`. Round 1 takes 20 sets spread over
them (60 runs, three at a time), read and checked (*Run ▸ This round*); the next five are made by the
genetic algorithm. It opens from a copy of its own (`~/.signalviewer/examples_work/run_envelope`), where its rounds are
written. Beside it: `pid_wrapper.svstudy.json` (the wrapper gets the whole round - `sweep_wrapper.py --envelope` - and
your optimizer chooses the next: `my_optimizer.py`, or `optuna_optimizer.py` with Optuna installed), `merge_example.py`
(a merge program of your own). *From a template ▾* on Sweeps' start screen starts a new study from either.

## Try it on your own data

Open any table (CSV, Parquet) in Sweeps: the app proposes the roles of the columns; state the goal and the limits and read
the answer. See [Writing a report](../reports.md) for `[[sweep]]` and [A report and its template](report.md).
