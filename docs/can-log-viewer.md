---
description: "Decode and plot CAN logs offline with your .dbc files: candump .log, Vector .asc and CSV; multiplexed signals, CAN FD, value names; compare runs and check limits."
title: "CAN log viewer with DBC (candump, Vector .asc)"
---

# CAN log viewer with DBC (candump, Vector .asc)

Signal Viewer decodes **CAN logs** with the **`.dbc`** files next to them, on your own computer.

- Candump `.log`, Vector `.asc` (classic and CAN FD lines) and CAN `.csv` (time, id, data).
- Vector `.blf` and ASAM `.mf4` bus logs with the optional `[can]` extra (`pip install "signalviewer[can]"`:
  python-can and asammdf, not in the installer or the portable packages - the app says so when you open one). An
  `.mf4` measurement file (decoded channels, no frames) opens its channels as signals, with no `.dbc`.
- Intel and Motorola byte order, signed values, scale / offset, value names, floats, multiplexed signals, 29-bit ids
  and CAN FD payloads; unknown ids counted.
- The decoded signals beside your other data - a `.mat` simulation, a CSV from the bench - on one time axis.
- Limits per mode, a golden run with tolerances, what changed around a moment, one report to send.

![Several plots on one time axis with values at the cursor and their units](images/01_overview.png){ .sv-shot loading=lazy }

## Open it

```bash
pip install signalviewer && signalviewer     # or the Windows / Linux / macOS package from the latest release
```

Then drop the file on the window, or *File → Open*. Nothing is uploaded: the app runs on your machine, without an
account or the internet. Headless, the same file opens in `signalviewer-cli` (info, export, checks, reports) -
see [Command line](command-line.md).

## An example to open

**Help → Examples → Bytes, messages and buses → a CAN bus with its DBC**: a car's candump log and its `.dbc` - eight messages
at their own rates, value tables, a multiplexed message, Motorola byte order - with its checks, four prepared tabs and a
written report; a wheel-speed sensor drops out and the ABS switches itself off. See [A CAN bus with its
DBC](examples/can-bus.md).

More: [Features: formats](features.md#formats) · [Messages: from bytes to signals](messages.md)
