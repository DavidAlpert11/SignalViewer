---
description: "A simulation against its requirements: a Simulink servo and an HDF5 process model, each judged by a requirements file - the verdict, the failing requirement on the plot, the step measures and a report."
---

# A simulation against its requirements

**Help → Examples → A model against its requirements and reality → a simulation against its requirements** opens two simulation outputs of two kinds - a Simulink
servo (`servo_step.mat`, MATLAB) and a heated tank (`process_plant.h5`, HDF5) - each with the requirements file that
sits beside it (`servo_step.checks.json`, `process_plant.checks.json`), four prepared tabs and a written report.
Everything is made by code (`backend/svcore/example_data/make_simulation_examples.py`, `tools/make_servo_layout.py`) and works offline.

## What it shows: the answer planted in the data

| File | Requirement | Result |
|---|---|---|
| Servo | rise in 0.6 s | 0.478 s - passes |
| Servo | **overshoot at most 8 %** | **10.78 % at 1.913 s - fails** (the PD gains give a damping ratio of about 0.49) |
| Servo | settle within 2 % in 1.5 s | 1.127 s - passes |
| Servo | steady-state error at most 0.05 | 0.0001 - passes |
| Servo | current within the drive's 60 A | passes, with no margin: the drive saturates during the rise |
| Tank | reach the new set point in 6 minutes | 351.8 s - passes |
| Tank | **within 1 °C of the set point** | **7.2 °C off at 1738 s - fails**: an inflow disturbance at 1500 s the slow loop cannot reject |

## The tabs

1. **Step response** - the command and the position, with the 8 % overshoot limit drawn as a line: the position crosses it. Below, the motor current between the drive's ±60 A lines.
2. **Drive current** - current and position on two axes: the current sits on the 60 A ceiling during each rise.
3. **Process: set point** - the tank's temperature against its set point, and the heater power.
4. **Process: disturbance** - the inflow that steps up at 1500 s above the temperature it drives off.

## The guide's steps

1. **Open Checks** - the verdict of each file against its requirements, a row per requirement with what was measured.
2. **Show the second file** - the same judgement on an HDF5 file, whose two groups have their own time axes.
3. **Open the report** - the written report: `[[requirements]]` (the verdict and a plot of each failure), the step measures and what to do next. Export it as HTML, PDF or Word.

## Try it on your own data

Put a `<name>.checks.json` beside your recording (or `checks.json` in its folder) and open it: *Checks* and
`signalviewer-cli check run.mat` read the same file, and `[[requirements]]` puts the verdict in any report. A
requirement is a limit (`lo` / `hi`) or a step measure - `rise`, `overshoot`, `settle`, `sserror` - against a command
(`ref`). See [Writing a report](../reports.md) and [MATLAB / Simulink](../matlab-mat-viewer.md).
