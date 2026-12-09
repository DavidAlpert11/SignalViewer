---
description: "A pump on a test bench: one Parquet run judged by five requirements - the verdict, the two that fail for one visible cause, an efficiency worked out with a formula, the phases, what the app found by itself and the written report."
---

# A pump on a test bench

**Help → Examples → First look → a pump on a test bench** opens run 08 of a pump (`examples/bench/pump_run_08.parquet`,
written by `tools/make_bench_example.py`) with the requirements file beside it (`pump_run_08.checks.json`), three
prepared tabs and a written report. It is an ordinary Parquet table - a time column, a state (`Phase`) and eight
measurements - so it shows what any bench, rig or test cell records. It works offline.

The run: idle, a ramp to 2900 rpm, a 7-minute steady hold, stop.

## What it shows: the answer planted in the data

From **330 s** the pump's impeller wears. Four signals move together while the speed stays on its command:

| Signal | Early hold (100 - 300 s) | Late hold (520 - 560 s) |
|---|---|---|
| Flow [l/min] | 121.8 | 109.7 |
| Current [A] | 22.7 | 24.9 |
| Vibration [g] | 0.38 | 0.55 |
| Motor temperature [°C] | 46 | 87 |
| **Efficiency** [%] = flow x pressure / 600 / (voltage x current / 1000) x 100 | 56.8 | 46.8 |

Of the five requirements two **fail** - *flow at least 115 l/min while steady* (first at 441 s) and *motor temperature
below 85 °C* (first at 518 s) - and three pass: the speed band, the pressure limit (a 0.1 s water-hammer spike at 412 s
stays inside it, and the app still marks it) and the vibration limit. The efficiency is **not** in the file: it is worked
out from four signals, by a formula.

## The tabs

1. **Requirements** - flow, motor temperature, pressure and vibration, each with its **limit drawn on it** (dashed) and the phases as a band above. The flow sinks through its line; the temperature climbs through its.
2. **One cause** - flow, current and vibration against their early values (100 % = the first 300 s of the hold): all three leave 100 % at the same moment. Below, the current, and the speed with its command - it does not move.
3. **Pump curve** - flow and current over speed (X-Y): the pump's characteristic, and the worn end of it where the same speed gives less flow.

## The guide's steps

1. **Open Checks** - the verdict, a row per requirement with what was measured and when it first failed; a click puts the cursor there.
2. **Make the efficiency** - the efficiency, a new signal made from flow, pressure, voltage and current with a formula (*Create ▸ New signal*), plotted in a tab of its own: 57 % falling to 47 % while the speed holds.
3. **Open the report** - the written report: the verdict (`[[requirements]]`), the cause in numbers, the phases (`[[states]]`: each signal's mean in IDLE, RAMP, STEADY, STOP), the moments the app found by itself - the 2 s gap, the pressure spike - and whether the speed followed its command (`[[tracking]]`).

## Try it on your own data

Open any run in CSV, Parquet or HDF5 and put a `<name>.checks.json` beside it (or one `checks.json` in its folder):
*Checks* and `signalviewer-cli check` read the same file and give the same verdict (exit code 1 when one fails - a CI step),
and `[[requirements]]` puts it in a report.

```text
signalviewer-cli check examples/bench/pump_run_08.parquet --checks examples/bench/pump_run_08.checks.json
```

A requirement is a limit (`lo` / `hi`), optionally only *while* a state holds (`"during": {"state": "Phase", "value": "STEADY"}`).
Name a command beside its measurement (`RPM_cmd` / `RPM`) and the app pairs them by itself. See
[CSV, Parquet, HDF5](../csv-time-series-viewer.md), [Writing a report](../reports.md) and the older run, `pump_run_07.parquet`,
in [the command line](../command-line.md).
