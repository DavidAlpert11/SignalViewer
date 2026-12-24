---
description: "The examples in Help → Examples, by area: what each one gathers, the data it opens on and its page - a flight log, a test bench, a model against its requirements and reality, a fault to find, bytes and buses, reports and many runs."
---

# The examples

An example is a short finished story with a known answer that gathers one area's abilities. It opens on a prepared
layout in your language, a **guide line** of two or three steps above the plots says what is on screen and its button
does the next one, a **written report** has its numbers filled in from the data, and a closing section says how to try
the same on your own data. Everything works offline; the recordings are written the first time you open an example.
*Help → Examples* lists them all, in this order; six of them are cards on the welcome screen.

## First look

| Example | What it shows | Its data |
|---|---|---|
| [A flight log, start to finish](ardupilot.md) | a log read in a minute: the track on the map and in 3D in the flight modes' colours, the attitude view, commands against responses, a loose propeller found by the health check, the report | ArduPilot `.bin` |
| [A pump on a test bench](bench.md) | a run judged by five requirements: the verdict, two that fail for one visible cause, an efficiency made with a formula, the phases, the report | Parquet |

## A model against its requirements and reality

| Example | What it shows | Its data |
|---|---|---|
| [A simulation against its requirements](servo-step.md) | a servo and a process model each judged by a requirements file: the failing requirement on the plot, the step measures | MATLAB `.mat`, HDF5 |
| [Homework: a second-order step](homework.md) | a step simulated and measured with noise: the step numbers, the two compared, the assignment's requirements and a two-page report | MATLAB `.mat`, CSV |
| [A model against its flight](sim-vs-flight.md) | two clocks, aligning them, every shared signal ranked by how much it differs, the tolerances ([the command-line walk-through](../sim-vs-flight.md)) | `.mat` and ArduPilot `.bin` |
| [Guidance, control and navigation - end to end](gnc-end-to-end.md) | one recording of an autopilot's whole chain with a fault planted in each stage: each loop against its command, the navigation against the truth, a manual phase found as an event, the track continued to the ground, the final table ([the names](../naming.md#a-recording-from-end-to-end-guidance-navigation-control)) | CSV and a model file |
| [One simulation in five files, three scenarios](gnc-split.md) | the files that are one recording found and joined, then *Flight end to end*: each flight in its own section (the trajectory in 3D, the sensors and the navigation as vectors), then the scenarios compared | CSV, five files a scenario |
| [A bridge inspection - simulation and field test](bridge-inspection.md) | the bridge's 3D model on the maps, the points really inspected, the nearest to each body, what the vehicle believes against what it did, the model against reality ([the method](../inspection.md)) | CSV and a site file |
| [Exterior ballistics - a model against a firing (lecture)](../ballistics.md) | a model checked in vacuum against the parabola, then against a radar's track; trajectories on the map, speed and drag | CSV |

## Find what went wrong

| Example | What it shows | Its data |
|---|---|---|
| [A fault in one of three flights](investigate.md) | *What changed?*, conditions, the Runs matrix and the runs ranked against each other, on a known fault ([the step-by-step tutorial](../investigate-tutorial.md)) | CSV, three runs |
| [An engine on a dyno](engine-dyno.md) | an engine map as contours and histograms; a run-up's vibration as spectrogram, spectrum and envelope - a mount resonance and a bearing defect | CSV, one at 2 kHz |

## Bytes, messages and buses

| Example | What it shows | Its data |
|---|---|---|
| [A serial link, from bytes to signals](serial-link.md) | framing found by itself, structure files, bit fields and states, the channel's anomalies, two days compared, a decoding template ([Messages](../messages.md)) | byte streams in CSV |
| [A GPS receiver under a bridge](gps-nmea.md) | raw NMEA as a recording, the track coloured by HDOP, a lost fix found by its requirements, then the same receiver byte by byte | `.nmea` and CSV |
| [A CAN bus with its DBC](can-bus.md) | named signals with units, value tables, a multiplexed message, a wheel-speed dropout found by the requirements ([CAN](../can-log-viewer.md)) | candump `.log` and `.dbc` |

## Reports

| Example | What it shows | Its data |
|---|---|---|
| [A report and its template](report.md) | the report written from ready-made parts, edited, kept as your template, used again - and on a Sweeps table ([Writing a report](../reports.md)) | CSV, two runs |

## Many runs (Sweeps)

| Example | What it shows | Its data |
|---|---|---|
| [The settings that meet the limits in every scenario](sweeps.md#the-settings-that-meet-the-limits-in-every-scenario) | 810 runs of a controller: the combinations that meet the limits in every scenario, the decision, the report | CSV, `.svsweep` |
| [A tuning and its working assumptions](sweeps.md#a-tuning-and-its-working-assumptions) | a tuning for a planned mission when payload, wind and temperature are uncertain: Across and the decision page | CSV, `.svsweep` |
| [A folder of recordings, a row each](sweeps.md#a-folder-of-recordings-a-row-each) | a folder becomes a table, a row per recording; a Monte-Carlo folder as an envelope | ArduPilot `.bin`, CSV |
| [A smart sweep on your PC](sweeps.md#a-smart-sweep-on-your-pc) | the next runs converge on the best gains with far fewer runs; then one gain set for three drones ([the demo](../smart-sweep-demo.md), [common gains](../common-gains.md)) | a simulation program, CSV |
| [An envelope run round after round](sweeps.md#an-envelope-run-round-after-round) | your program (an exe per run) writes statistics files; merged and checked each round, the next round bred by a genetic algorithm; the wrapper way and your own optimizer beside it | a program per run, CSV |

The older recordings of examples that left the menu (a drone flight, three car runs, the Monte-Carlo set...) stay in
`examples/` and open with *File → Open*.
