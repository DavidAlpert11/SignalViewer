---
description: "An offline ArduPilot log viewer for DataFlash .bin logs and MAVLink .tlog telemetry: plots, flight modes, a health check, map and 3D, many logs side by side, reports."
title: "ArduPilot log viewer (.bin, .tlog) - offline"
---

# ArduPilot log viewer (.bin, .tlog) - offline

Signal Viewer opens ArduPilot **DataFlash `.bin` logs** and **MAVLink `.tlog` telemetry** (Mission Planner,
QGroundControl, MAVProxy) on your own computer and lays them out for review.

- Every message keeps its own time: IMU at 400 Hz and GPS at 5 Hz are never resampled onto each other.
- Flight modes by name as bands under every plot, events, messages and parameters; units from the log (cm → m).
- A health check (vibration, EKF, GPS, power, errors), each finding a click from its moment.
- Built-in views: attitude, vibration and spectrogram, filter review and step response, map and 3D.
- Many logs at once: compare flights, or sum up a folder of logs as one table, a row per flight.
- Big logs: a 1.2 GB log opens in about 7 s with under 0.5 GB of memory; damaged blocks are skipped and counted.
- Live MAVLink (UDP, TCP, serial) recorded as it arrives.

![An ArduPilot log: attitude with the flight modes under each plot](images/07_ardupilot_attitude.png){ .sv-shot loading=lazy }

## Open it

```bash
pip install signalviewer && signalviewer     # or the Windows / Linux / macOS package from the latest release
```

Then drop the file on the window, or *File → Open*. Nothing is uploaded: the app runs on your machine, without an
account or the internet. Headless, the same file opens in `signalviewer-cli` (info, export, checks, reports) -
see [Command line](command-line.md).

More: [Features: flight logs](features.md#flight) · [Simulation against flight](sim-vs-flight.md) · [Map and 3D](maps-and-3d.md)
