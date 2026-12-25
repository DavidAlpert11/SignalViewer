---
description: "A model against its flight: a Simulink run and the real flight of the same attitude doublets - two clocks, aligning them, comparing against tolerances and the report."
---

# A model against its flight

**Help → Examples → A model against its requirements and reality → a model against its flight** opens a simulation (`sim_attitude_doublets.mat`, MATLAB) and the
real flight of the same test (`flight_attitude_doublets.bin`, an ArduPilot log), four prepared tabs and a written
report. The pilot flew roll doublets of 10, 15 and 20 degrees and then pitch doublets; both sides follow the same
commands. The full command-line walk-through is in [Simulation against flight](../sim-vs-flight.md); this page is the
example as the app opens it.

## What it shows: the answer planted in the data

| Difference | Where it shows |
|---|---|
| **Two clocks**: the simulation counts from 0 s, the flight from boot - the test began 104.37 s after it | tab 1: the doublets sit apart, 0-90 s and 105-200 s |
| **Roll is less damped in flight** (0.5 against the model's 0.8): each doublet overshoots by about 15 % | roll angle and roll rate fail their tolerances (3 degrees, 30 degrees per second) |
| Pitch is as the model | pitch angle and rate pass |
| The vehicle answers about 25 ms later | the lag between the two commands' responses |
| An 82 Hz motor vibration the model has no source for | last tab, vertical acceleration |

## The tabs

1. **Two clocks** - command, roll and pitch, the simulation (blue) and the flight (red) in the same plots. They do not overlap: that is the offset.
2. **Roll doublets** - angle and rate: where the model and the flight part.
3. **Pitch doublets** - the same for pitch, which agrees.
4. **Flight only: vibration** - the IMU's vertical acceleration and roll rate.

## The guide's steps

1. **Align time** - correlates the two runs on the commands they share and shifts the flight by -104.37 s: the curves now lie on top of each other.
2. **Rank the differences** - Compare ranks every signal both files have by how alike they are (the rates and the roll angle the least), with *where in time* they part.
3. **Open the report** - the written report with `[[differences]]`: the central region of the change (27 to 36 s, the 20 degree roll doublet) and which signal came first (the yaw stands slightly apart from the start; the roll leaves its noise at the first doublet, 5 s).

## Try it on your own data

Open your simulation and your recording together; align on a **command**, not on a response (a response carries the
delay you want to measure). Put the limits in a `tolerances.json` and run
`signalviewer-cli compare sim.mat flight.bin --align auto --align-on ATT.DesRoll --tolerances tolerances.json`
for a pass / fail in CI. See [Writing a report](../reports.md#comparing-files-the-main-differences-and-the-central-region-of-the-change).
