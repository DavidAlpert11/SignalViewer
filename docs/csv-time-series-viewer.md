---
description: "An offline viewer for large CSV, Parquet and HDF5 time-series files: millions of rows, every point counted in the picture, compare runs, check limits, report."
title: "Plot large CSV, Parquet and HDF5 time series - offline"
---

# Plot large CSV, Parquet and HDF5 time series - offline

Signal Viewer opens **CSV, Parquet and HDF5** files of any size on your own computer.

- Millions of rows: a 730 MB CSV (5 M rows) opens in under 5 s, and again in a moment from the cache.
- **No point is left out of the picture**: min / max per pixel, so a single spike in 20 million samples still shows.
- Text columns become states shown as bands; the time column found by itself (or chosen).
- HDF5: every numeric dataset, matrix columns and table fields; Parquet: numeric, boolean and categorical columns.
- Your own format through a short Python reader.

![Several plots on one time axis with values at the cursor and their units](images/01_overview.png){ .sv-shot loading=lazy }

## Open it

```bash
pip install signalviewer && signalviewer     # or the Windows / Linux / macOS package from the latest release
```

Then drop the file on the window, or *File → Open*. Nothing is uploaded: the app runs on your machine, without an
account or the internet. Headless, the same file opens in `signalviewer-cli` (info, export, checks, reports) -
see [Command line](command-line.md).

## Signals at different rates

Each signal keeps its own time - nothing is resampled. The best layouts, from a recorder's side:

- **HDF5**: a group per source, each with its own `time` and its signals (`/GPS/time`, `/GPS/lat`).
- **CSV with a time column per group**: `IMU.time, IMU.ax, GPS.time, GPS.lat, GPS.lon` - paired by name (also
  `Speed` + `Speed_time`, or alternating `time, Speed, time, RPM`); a group's columns as long as its samples.
- **CSV with one time and empty cells** (supported): every moment anything came, each row only the signals that came
  then. A column whose empty cells belong to other signals keeps only its own samples; a real dropout of a dense
  signal stays a gap (*Import options* turns it off).

Never repeat a value to fill a faster table: its derivative is zero, then a spike. If the recorder can only write
one table at one rate, a 0 / 1 *updated* column lets *Create signals → Updates of the signal* take only its real
updates. The same recorder written all three ways: `examples/multirate/` (its README says what to write).

More: [Performance](performance.md) · [Features: formats](features.md#formats) · [Command line](command-line.md)
