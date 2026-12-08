---
description: "An offline PX4 ULog (.ulg) viewer: every topic field as a signal, navigation state and arming by name, logged messages and parameters, map and 3D, many flights compared."
title: "PX4 log viewer (.ulg) - offline"
---

# PX4 log viewer (.ulg) - offline

Signal Viewer opens **PX4 ULog `.ulg`** files on your own computer - no upload, no account.

- One signal per topic field (`vehicle_attitude.q[0]`, `sensor_gps[1]…`), each topic on its own time.
- Navigation state and arming by name, as bands over the plots; logged messages by level; parameters with their
  changes and defaults.
- Angles from the attitude quaternion as formulas you can edit; position on a map and in 3D.
- Several flights side by side, aligned and ranked by how much each signal differs; your own limits per phase.
- A damaged log opens with what can be read; what was left out is counted.

![Several runs compared: every shared signal ranked by how much it differs](images/03_compare_runs.png){ .sv-shot loading=lazy }

## Open it

```bash
pip install signalviewer && signalviewer     # or the Windows / Linux / macOS package from the latest release
```

Then drop the file on the window, or *File → Open*. Nothing is uploaded: the app runs on your machine, without an
account or the internet. Headless, the same file opens in `signalviewer-cli` (info, export, checks, reports) -
see [Command line](command-line.md).

More: [Features: flight logs](features.md#flight) · [Compare runs](features.md#compare) · [Map and 3D](maps-and-3d.md)
