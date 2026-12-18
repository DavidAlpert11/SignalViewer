---
description: "Signal Viewer's measured performance: opening multi-gigabyte CSV and logs, redraw times, memory and live mode, with the benchmark to run yourself."
---

# Performance

Measured with `tools/benchmark.py` on a 1-CPU, 4 GB test machine (full results in `docs/`).
The first-open target is scaled by the number of values (5 s per 40 M values, the reference file).

| | 5 M rows × 7 (730 MB) | 20 M rows × 4 (1.7 GB) | 5,000 rows × 5,000 columns (262 MB) |
|---|---|---|---|
| Open, first time | 4.2 – 4.8 s (target 5.0) | 12.2 s (target 12.5) | 3.6 s (target 3.1) |
| Open again (cache) | 0.07 s | 0.06 s | 0.44 s |
| Memory for the data | 1.07× binary size | 1.03× | 0.12× (only shown columns are read) |
| Redraw full / zoom / deep zoom | 6 / 9 / 5 ms | 6 / 11 / 6 ms | 5 / 4 / 4 ms |
| Cursor values | 1 ms | 1 ms | 1 ms |
| Live mode, 1,000 new rows | 149 ms | 295 ms | 741 ms |

Parsing runs at about 8.5 M values per second per CPU core for both long and wide files and scales
with cores (64 MB parts are parsed in parallel). Redraw time does not grow with file size: min/max
summaries per 1,024-sample block are computed once per signal and answer every view whose pixels hold at
least one block each (1.41: from one block, not two - a 3 M-sample signal's full view went from ~10 ms
to 0.2 ms); a view with fewer samples per pixel reads its samples directly (a few ms). Wide files: the cache is one
column-major matrix (not one file per column), discrete-signal detection runs on demand, the signal
list is virtualized, and signal choosers are searchable instead of long dropdowns.

## The round of 2026-11-08 (`tools/benchmark.py --synthetic`)

Generated data, no file needed (`--samples`, default 5 million per signal; `--json` writes the numbers;
`--check SLACK` exits 1 when a target is missed - times may be SLACK times their target, sizes not - which CI
runs with `--samples 2000000 --check 3`). Measured on a 2-CPU test machine:

| Measurement | Target | Result |
|---|---|---|
| Plot request with a run time offset / without (one signal, zoomed) | ≤ 2× | 0.97× (3.2 / 3.3 ms; was ~15× before 1.23) |
| Zoom step, 30 signals (server, binary answer) | < 500 ms | 17 ms |
| Data sent for that step | ≤ 2 MB | 1.4 MB (JSON before 1.23: a third more) |
| Pan burst of 10 steps: the last answer (older ones cancelled) | < 300 ms | 19 ms (186 ms when every step was waited for) |
| Large .bin (52 MB) with 10 changed signals: memory cache / its budget | ≤ 1 | 59 / 1024 MB |
| Live append, 300-column CSV: 1,000 rows readable | < 1 s | 35 ms |

Opening several files at once (1.23): four 55 MB ArduPilot logs in 1.4 s instead of 2.1 s on two cores.

## Investigation across files (round of 2026-12-18)

The same command measures made signals of made signals and *Where they parted* (two runs, half the signals parting).
Before: the round's code before its performance work; after: now - the same 2-CPU machine, shared with other work
(load 4 - 7), so read the ratios:

| Measurement | Target | Before | After |
|---|---|---|---|
| Made signal 14 deep (each of two below, steps naming others): its version | < 10 ms | 1.0 s | 0.1 ms |
| ... a plot request of it | < 300 ms | 1.7 s | 40 ms |
| Where they parted, 40 signals x 20,000 samples: first ask / a resize / the sensitivity | < 3 s / 0.3 s / 2.5 s | 2.7 / 2.6 / 2.7 s | 1.6 s / 94 ms / 1.3 s |
| Where they parted, 120 signals x 50,000 samples: first ask / a resize / the sensitivity | < 8 s / 1 s / 4 s | 7.8 / 7.9 / 5.7 s | 3.3 s / 0.4 s / 1.9 s |
| ... of which the story (what happened, in order) | < 1.5 s | 1.2 s | 0.5 s |
| Where they parted, 300 signals x 100,000 samples: first ask / the sensitivity / the reference | < 20 s / 8 s / 3 s | | 9.7 s / 3.6 s / 1.5 s |

Each pair of signals is read once and kept (in the memory cache, at most half its budget per question), so a resize
or another sensitivity only judges it again; a request the screen gave up stops at its next signal. On the page, a
made signal's recording is worked out once per list of open files: a full pass of colours, labels and hidden
recordings over 20 plots x 30 lines with 100 made signals takes what it took before made signals had a recording
(about 1 ms of colour rule per pass, was 3 ms without it).

### Where they parted on large recordings

Two runs with a mix of signals - noise-free ones the same in both, noise-free ones that differ, measured ones with
their own noise or a shared one, levels, a float32 one, drifting sensors - half of them really differing. Before: the
round's code after its first performance work; after: now. The same 2-CPU machine, shared (load 1.3 - 5):

| Two runs of | | Before | After |
|---|---|---|---|
| 300 signals x 100,000 samples | first ask | 25 s | 14 s |
| | the sensitivity changed | 15 s | 4 s |
| | the reference switched | 5.8 s | 1.2 s |
| | pairs kept for a re-ask / their size | 132 of 300, 4 MB each | all, 2 - 17 kB each |
| | the server's peak memory | 2.3 GB | 0.9 GB |
| 60 signals x 1,000,000 samples | first ask | 28 s | 21 s |
| | the sensitivity changed / the reference switched | 25 s / 22 s | 9.5 s / 3 s |
| | the server's peak memory | 3.0 GB | 1.7 GB |
| 300 signals x 1,000,000 samples | first ask | 137 s | 91 - 98 s |
| | the sensitivity changed / the reference switched | 129 s / 121 s | 42 - 50 s / 14 s |
| | the server's peak memory (the two files: 4.8 GB) | 9.2 GB | 7.9 GB |
| 1,000 signals x 20,000 samples | the reference switched | 9.6 s | 1.1 s |

Every answer is the same number for number (240 full answers compared, old against new). What a pair keeps between
questions no longer grows with its length, so every pair of a large question stays in the memory cache; the
reference only changes the story, which is all that is told again. When comparing every signal would take about
30 s or more the first time (by the number of signals and samples), the screen says how long before it starts and
offers the plots' signals first.

## Many requests at once (1.30.0)

A stress test - a 10-million-row Parquet table and a log open, 48 requests at a time (plots, cursor, statistics,
FFTs, spectrograms, new signals) for two minutes, on a 4-core machine. Heavy computations (an FFT, statistics, a
spectrogram, a new signal) now run a few at a time (2–4 by the cores; `SV_HEAVY_JOBS` sets it), the others wait:

| | Before 1.30.0 | 1.30.0 |
|---|---|---|
| 48 FFTs at once: the server's memory | 9.3 GB - stopped by the system | 3.0 GB |
| 48 statistics requests at once | 12 GB | 1.6 GB |
| Everything mixed | 9.2 GB | 4.2 – 4.8 GB |
| Plot data during the FFT load (median / 95 %) | about 1 s, the server then stopped | 4 / 34 ms |

## Never waiting behind an analysis (1.40)

The Python-heavy analyses (`svcore/offload.py`: a byte stream's messages, a channel's anomalies, decoding by a
structure, the guided Messages steps) run in worker processes (as many as `SV_HEAVY_JOBS`, default half the cores, 2-4);
`SV_INPROC=1` keeps them in the server's process. Two 1.2 M-byte TX / RX recordings, six analyses at once, a data
request (a zoom) every few ms meanwhile:

| | data request, median | p95 | max | the six analyses |
|---|---|---|---|---|
| 1.39 (threads in the server) | 21 ms | 105 ms | 256 ms | 7.7 - 11.8 s |
| 1.40 (worker processes) | 3.5 ms | 10 ms | 60 ms | 4.9 - 7.8 s |

Idle, a data request takes ~6 ms. The page gives up a request made for a view that moved on (`api.ts latest`), and an
analysis waiting for its turn whose asker left is not started (`app/common.heavy`).

## Switching and opening (1.40, after two reviewers)

Measured headless (Playwright, the click to the view drawn; this build machine - a slower PC takes longer, in the same
proportion):

| | before | after |
|---|---|---|
| Sweeps → Recordings | 152 – 166 ms | 64 – 71 ms (Recordings stays ready underneath) |
| The ArduPilot example, card click → its map drawn | 1.49 – 1.74 s | 0.94 – 0.96 s (the map's code fetched as the pointer reaches the card) |
| Settings, first open / again | 70 / 22 – 30 ms | 62 / 25 – 37 ms |
