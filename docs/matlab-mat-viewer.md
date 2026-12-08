---
description: "Open MATLAB / Simulink .mat files (v4, v5, v7, v7.3) without a MATLAB licence: plot every signal, judge a simulation against its test, sweeps of many runs, reports."
title: "View MATLAB and Simulink .mat files without MATLAB"
---

# View MATLAB and Simulink .mat files without MATLAB

Signal Viewer reads **MATLAB `.mat` files** - v4, v5, v7 and v7.3 (HDF5) - with no MATLAB installed.

- Every numeric vector; struct fields as `parent.field`; a matrix as a signal per column.
- Simulink's *Structure with time* (To Workspace, scopes): each signal on its own time, named as the model names it.
- Scalars and short texts (gains, a mass, a case name) become the run's parameters.
- A simulation against its test or flight: aligned, the differences within your tolerance, one verdict.
- Many runs of a model: one table, which parameter sets hold in every scenario, what to run next.
- Objects only MATLAB can open (`Dataset`, `timeseries`) are named, and `tools/matlab/sv_export.m` saves them as a
  plain struct.

![A simulation compared with its flight](images/24_sim_vs_flight_compare.png){ .sv-shot loading=lazy }

## Open it

```bash
pip install signalviewer && signalviewer     # or the Windows / Linux / macOS package from the latest release
```

Then drop the file on the window, or *File → Open*. Nothing is uploaded: the app runs on your machine, without an
account or the internet. Headless, the same file opens in `signalviewer-cli` (info, export, checks, reports) -
see [Command line](command-line.md).

More: [Simulation against flight](sim-vs-flight.md) · [Features: formats](features.md#formats) · [Smart-sweep demo](smart-sweep-demo.md)
