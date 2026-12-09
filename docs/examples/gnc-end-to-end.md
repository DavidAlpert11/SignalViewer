---
description: "Guidance, navigation and control end to end: one recording of an autopilot's whole chain with a fault planted in each stage - the path and its waypoints, each loop against its command, the navigation against the truth, a manual phase, the report with the final table."
---

# Guidance, navigation and control - end to end

**Help → Examples → A model against its requirements and reality → guidance, navigation and control - end to end** opens one
recording of a generic autonomous vehicle's autopilot (`mission_run.csv`, 240 s at 10 Hz, with its model file
`mission_run.model.json`), four prepared tabs and a written report. The recording holds the whole chain - the
simulation's truth, the sensors, the navigation solution and its IMU, guidance with its waypoints, the attitude and
rate loops, the servos and the mixer - named as [Name your signals](../naming.md#a-recording-from-end-to-end-guidance-navigation-control)
asks, so the app recognises every stage by itself and checks each against the next.

## What it shows: the answer planted in the data

| Stage | What was planted | Where it shows |
|---|---|---|
| The simulation on its own | the angle of attack passes 20° for half a second at 150 s; the recording ends in the air | tab 4, the limit line; the guide's second step |
| The model's data | `Cnb` in the model file has the sign of a directionally unstable aircraft | the report, *The model's data* |
| Sensors | the magnetometer reads 8° off; the GPS is silent for 4 s from 60 s | tab 3 |
| Navigation | its north velocity jumps 6 m/s for 6 s from 170 s; its position walks 25 m away between 185 and 200 s | tab 3; the dashed track on the map |
| Guidance | the cruise's waypoint is passed 150 m away | the map: the waypoint beside the path |
| Control | the pitch-rate loop rings at 1.5 Hz, 160 - 170 s; **20 s flown by hand** (mode `MANUAL`) - the roll does not follow its command there, and the loop is not counted | tab 2; tab 1, the roll plot |
| Actuators and mixer | the right aileron's servo moves at most 30°/s; both ailerons sit at their stops in the turn | tab 2; tab 4 |

## The tabs

1. **The flight** - the path in 3D: the truth, the navigation (dashed), the GPS (points), the waypoint in force and the target; the attitude view of the truth and the navigation; altitude and roll against their commands.
2. **Guidance and control** - course, lateral acceleration, pitch rate and the right aileron, each against its command (the command dashed).
3. **Navigation and sensors** - the navigation's velocity, the magnetometer, the GPS and the barometer against the truth; the IMU.
4. **6-DOF and mixer** - the angle of attack with its bound, the load factor, the mixer's inputs, the aileron commands with their stops.

The mode is a band over every time plot.

## The guide's steps

1. **Open Checks** - the events the app found by itself: the manual phase, the navigation fault, the loop that rings - none of them marked by hand.
2. **Continue to the ground** - the recording ends 41 m up: the track is continued as a body with no lift and no thrust, and the map shows where and when it reaches the ground (a map's ⋯ ▸ *Continue to the ground* on your own recording).
3. **Open the report** - the written report: the final table of every stage and element, the scenario, the moments found, then stage by stage with its plots.

The same checks as tabs of their own - a tab per stage, each plot titled with its status: *Found in this file ▸ End to end*.

## Try it on your own data

Record the names of [Name your signals](../naming.md) - a truth (`6dof.*`), a navigation solution (`ins.*`), each loop's
command beside its response (`ctrl.roll_cmd`, `ctrl.roll`), the mode as text - and open the file: *Found in this file*
offers **End to end**. Two stages are enough to start. The bounds are yours (Settings ▸ *Events found by themselves*, or
a thresholds file beside the recording). From the command line:

```bash
signalviewer-cli report examples/gnc_end_to_end/mission_run.csv --doc examples/gnc_end_to_end/mission_run_report.md --out mission.html
```
