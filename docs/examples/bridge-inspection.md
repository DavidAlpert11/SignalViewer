---
description: "A bridge inspection, simulated and flown: the two paths and what the vehicle believed around the bridge's 3D model, the points really photographed, the nearest to each body, the model against reality, a Monte-Carlo folder."
---

# A bridge inspection - simulation and field test

**Help → Examples → A model against its requirements and reality → a bridge inspection - simulation and field test** opens
the simulation of an inspection mission (`sim_run.csv`) and the field test of the same mission (`field_test.csv`), four
prepared tabs and a written report. A small multirotor with a camera photographs 32 points on a road bridge; both
recordings are judged by one **site file** beside them (`site.json`: the bridge's bodies, the points, the camera, the
limits). The whole method - what to record, the site file, the checks - is in
[An inspection mission, from the simulation to the field test](../inspection.md); this page is the example as the
app opens it.

## What it shows: the answer planted in the data

| Question | Simulation | Field test |
|---|---|---|
| Were the points inspected? | 32 of 32 | 28 of 32 - below the 90 % required |
| How near to the structure? | 3.1 m, outside the 3 m to keep | 2.9 m from an abutment, inside it |
| Does the vehicle know? | it believes what it did | its navigation **believes all 32 were photographed** |
| Is the model right? | - | the GPS is lost for longer, the loops answer 2.4 times slower, more drag, the thrust works at a higher level |

Under and beside the deck there is no GPS; the navigation drifts and the controller flies the drifted position along
the plan.

## The tabs

1. **The mission** - the 3D map and the map from above: the simulated path, the path flown and what the vehicle believed (dashed), the waypoint in force; altitude and the lidar's range.
2. **Navigation under the deck** - the navigation's own uncertainty, the GPS satellites, the navigation's velocity and the barometer against the truth.
3. **The model against the vehicle** - roll against its command in each recording, the thrust level, a motor against its command.
4. **Camera and battery** - the gimbal, the photographs taken, voltage and current.

## The guide's steps

1. **Show the bridge** - the site file's bodies, the 32 points and the bridge's 3D model (`bridge.obj`) on both maps. A layout cannot carry them: a 3D model is a file beside the recordings.
2. **Play** - the three tracks move around the bridge; the dashed one, what the vehicle believed, parts from the path flown under the deck.
3. **Open the report** - the Mission section (coverage, clearance, what the vehicle believes), the navigation against its reference, *The model against reality* and *The physical model from the flight*.

Every stage of each recording as tabs of its own: *Found in this file ▸ End to end*.

## The Monte-Carlo folder

`examples/bridge_inspection/montecarlo/` holds the simulation run twelve times with its navigation's parameters drawn.
Open the folder (*File → Open folder*) and add `[[chain mission | table]]` to a report, or from the command line:

```bash
signalviewer-cli report "examples/bridge_inspection/montecarlo/*.csv" --doc runs.md --out runs.html
```

One row per run, and the two numbers a plan is chosen by, each with its 95 % interval: in how many runs the coverage
required was reached, in how many a body was hit.

## Try it on your own data

Write a site file for your structure - footprints between two heights, or an OBJ / STL model from CAD - and put it
beside your recordings as `site.json`: [the guide](../inspection.md#the-site-file) has every field. Open the
simulation first and the test second.
