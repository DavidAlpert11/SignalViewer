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

More: [Performance](performance.md) · [Features: formats](features.md#formats) · [Command line](command-line.md)
