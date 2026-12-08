---
description: "Open ROS 2 / Foxglove .mcap recordings offline without installing ROS: every numeric field of every topic as a signal, compared across runs, checked, reported."
title: "MCAP and ROS 2 recording viewer - offline, no ROS install"
---

# MCAP and ROS 2 recording viewer - offline, no ROS install

Signal Viewer opens **`.mcap` recordings** (ROS 2 and Foxglove) on your own computer. **No ROS installation**:
the CDR messages are decoded from the definitions stored in the file; JSON channels too.

- Every numeric field of every topic becomes a signal (`imu/accel.vector.x`), each topic on its own time.
- `header.stamp` as one value in seconds; text fields as states; short arrays a signal per element.
- A recording cut off by a crash opens with everything before the cut.
- What it adds to live tools: recorded runs compared and judged, pass / fail limits that also run in CI, and an
  offline report to send.
- Images, point clouds and other bulk topics are not decoded; they are listed when the file opens.

![Several plots on one time axis with values at the cursor and their units](images/01_overview.png){ .sv-shot loading=lazy }

## Open it

```bash
pip install signalviewer && signalviewer     # or the Windows / Linux / macOS package from the latest release
```

Then drop the file on the window, or *File → Open*. Nothing is uploaded: the app runs on your machine, without an
account or the internet. Headless, the same file opens in `signalviewer-cli` (info, export, checks, reports) -
see [Command line](command-line.md).

More: [Features: formats](features.md#formats) · [Command line and CI](command-line.md)
