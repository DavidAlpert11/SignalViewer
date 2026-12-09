---
description: "A flight log, start to finish: an ArduPilot .bin opened and understood in a minute - the track on the map and in 3D in the flight modes' colours, the attitude view, commands against responses, the health check and the report the app writes."
---

# A flight log, start to finish

**Help → Examples → First look → a flight log, start to finish** opens a four-minute quad-copter flight as a real
ArduPilot DataFlash log (`examples/copter_flight.bin`, written by `tools/make_example_bin.py`) with a layout of four tabs
and a written report. Nothing was set up by hand: the app read the log, found the flight modes, the position, the
attitude and the command / response pairs by their names, and drew them. It works offline.

The flight: a hand take-off in STABILIZE, ALT_HOLD, LOITER, an AUTO mission of five waypoints at 40 m, RTL and LAND.

## What it shows: the answer planted in the data

| What | Where | Found by |
|---|---|---|
| **A loose propeller**: the vibration rises to 49 m/s/s (healthy: below 30), the accelerometer clips 21 times, the log writes *Vibration compensation ON* | 137 - 143 s, mid-leg of the mission | Checks and the report's `[[health]]`; marked on every plot's timeline |
| The flight modes in order: STABILIZE, ALT_HOLD, LOITER, AUTO, RTL, LAND | the band above the plots | the report's `[[states]]` |
| Altitude lies on its command (0.1 m at most); attitude follows its command to under 0.5° RMS | the Flight and Attitude tabs | `[[tracking]]` |
| A healthy rest: GPS 3D fix, battery 16.9 → 16.1 V, motors balanced, EKF and board power fine | the Checks list | `[[health]]` |

## The tabs

1. **Flight** - the track on the map **coloured by flight mode** (with its key), altitude against its command, ground speed, and the roll rate against its command. The modes are the band above the plots; the vibration burst is marked on every timeline.
2. **3D** - the same flight in 3D, the track in the same colours. *Camera ▸ On the object* follows the copter.
3. **Attitude** - the *attitude view*: the copter tilts with its roll and pitch as you play, beside roll, pitch and yaw against their commands.
4. **Health** - vibration (and where it clips), battery voltage and current: the burst and the rest of the log's health at a glance.

## The guide's steps

1. **Play** - the copter flies its mission on the map; the **Trail** row under the timeline sets how much of its track behind it stays drawn.
2. **Open Checks** - what the app found by itself in this log: the vibration burst, and a tick for each part that is healthy. A click on a finding puts the cursor there.
3. **Open the report** - the written report: the track on a map, the modes, the commands against their responses, the health findings and the numbers behind them. Export it as HTML, PDF or Word.

## Try it on your own data

Open any ArduPilot `.bin` (or a `.tlog`): the same checks run, and *Templates ▸ ArduPilot · Full review* gives the same
kind of layout. To get this layout on your log, apply the example's template from the Templates menu and press
*Report*: the text is written again from your flight. From the command line:

```text
signalviewer-cli report --doc examples/ardupilot/flight_report.md my_flight.bin --out flight.html
```

See [ArduPilot logs](../ardupilot-log-viewer.md) for the formats and what is read from them, [Writing a report](../reports.md)
for the parts, and [Name your signals](../naming.md) to get the same results from your own logs.
