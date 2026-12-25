---
description: "One simulation written in five files (6-DOF, sensors, navigation, guidance, control) for three scenarios: the files joined into one recording each, then Flight end to end - each flight in its own section, then the scenarios compared."
---

# One simulation in five files, three scenarios

**Help → Examples → A model against its requirements and reality → one simulation in five files, three scenarios**
opens fifteen files: the end-to-end example's flight written the way many simulations write it - one file per part of
the chain, each at its own rate - for a nominal, a gusty and a faulty flight. Everything is made by code
(`backend/svcore/example_data/make_gnc_split.py`) and works offline.

| Files (per scenario) | What it is |
|---|---|
| `<scenario>_6dof.csv` | the truth: position, velocity, attitude, rates (10 Hz) |
| `<scenario>_sensors.csv` | IMU, GPS, barometer, magnetometer, airspeed (5 Hz) |
| `<scenario>_nav.csv` | the navigation solution (5 Hz) |
| `<scenario>_guidance.csv` | the mode, the waypoints, the guidance commands (5 Hz) |
| `<scenario>_control.csv` | the control loops, the servos, the mixer (10 Hz) |
| `<scenario>.model.json` | the model's data beside them |

## What it shows

1. **The files that are one recording are found by themselves** - same folder, a common name, the same time span, few
   names in common and stages of the chain that complete each other. A toast offers to join them (*3 sets of files look
   like one recording each ... Join each?*); nothing is joined without asking. Joined, each scenario is one recording of
   format *group*: its signals read the files' own values (nothing is copied), each file keeps its rate, and the chain
   is found on it - no file alone has it. Undo takes it back; *Split into its files* takes it apart; a session keeps it.
2. **Flight end to end** (the Report screen's ready reports) checks each flight in its own section - the trajectory in
   3D with the mode changes on it, the 6-DOF, the sensors three plots in a row against the navigation, the navigation
   against the 6-DOF (value | error), the guidance, the control - then **Comparison of the scenarios**: the parameter
   that differs (the faulty flight's `aero.Cnb` sign), each stage's verdict side by side, the measures that changed most
   (the GPS gap, the magnetometer's bias, the roll's overshoot), the tracks together. Its ticks choose the flights.

## Try it on your own data

Open the files of one run together (or a folder): if they look like one recording, the toast offers it (closed, a *One recording?*
chip stays on their rows); otherwise select them (Ctrl+click), right-click ▸ *These are one recording (join)* - or the
file's menu ▸ *Join into one recording…* ([One flight in several files](../GUIDE.md#one-flight-in-several-files)). On the command line, `signalviewer-cli report --auto sim_*.csv --out
report.html` joins them by itself (`--group none` keeps them apart).
