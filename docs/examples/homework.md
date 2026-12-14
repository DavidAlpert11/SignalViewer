---
description: "Homework: a second-order system's step - the simulation (.mat) and a noisy measurement (CSV), the step numbers, the two compared, judged by the assignment's requirements, with a two-page report."
---

# Homework: a second-order step

**Help → Examples → A model against its requirements and reality → homework - a second-order step, simulated and measured**
opens what most students' first file looks like: one step response, simulated and measured. Two files and the
requirements file beside them, three prepared tabs and a two-page written report. Everything is made by code
(`backend/svcore/example_data/make_homework.py`, `tools/make_homework.py`) and works offline.

| File | What it is |
|---|---|
| `step_sim.mat` | the model's step as MATLAB saves it (`t`, `u`, `y` at 500 Hz): $G(s) = \omega_n^2 / (s^2 + 2\zeta\omega_n s + \omega_n^2)$, $\zeta = 0.6$, $\omega_n = 5$ rad/s |
| `step_measured.csv` | the same step on the bench (`time`, `u`, `y` at 100 Hz): less damped, 20 ms late, a DC gain of 0.995, sensor noise |
| `checks.json` | the assignment's requirements - both files are judged by it |

## What it shows: the answer planted in the data

| Requirement | Simulation | Measurement |
|---|---|---|
| overshoot at most 10 % | 9.48 % - passes | **20.2 % - fails** |
| rise (10 - 90 %) in 0.4 s | 0.372 s - passes | 0.31 s - passes |
| settle within 2 % in 1.5 s | 1.19 s - passes | **1.73 s - fails** |
| steady-state error at most 0.02 | 0.0000 - passes | 0.005 - passes |

The model meets the requirements on paper; the real system is less damped ($\zeta \approx 0.45$, read back from its
overshoot) - more overshoot, a longer ring-down.

## The tabs

1. **Step response** - the command, the simulated and the measured `y`, with the 10 % overshoot limit drawn as a line: the measurement crosses it.
2. **Simulation** - the model's step in its 2 % band.
3. **Measurement** - the measured step in its 2 % band: it leaves the band again after 1.5 s.

## The guide's steps

1. **Show the step's numbers** - the measured `y` selected and the Inspector's *Step response* opened: overshoot, peak, rise and settling time, the step found at 1 s by the command `u` beside it (MATLAB's `stepinfo`).
2. **Rank the differences** - *Compare* sets the simulation against the measurement: `y` differs, the command does not.
3. **Open the report** - two pages: the task and the theory, the method, the verdict of `checks.json` for both files (`[[requirements | table]]`), the plot and the numbers, the discussion and the conclusion. Export it as PDF or Word.

## Try it on your own homework

Name your signals `u` and `y` (any file the app reads: `.mat`, `.csv`, `.xlsx`...) and put your requirements in a
`checks.json` beside them: *Templates* opens your pair in this layout with this report, and
`signalviewer-cli check step_sim.mat step_measured.csv` gives the same verdict. See [Writing a report](../reports.md)
and [A simulation against its requirements](servo-step.md) for every kind of requirement.
