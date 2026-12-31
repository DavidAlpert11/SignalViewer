---
name: signalviewer-explore
description: Explore a recording with Signal Viewer - list its signals (units, rates, kinds, ranges), get a first overview (phases, gaps, stuck or saturated signals, spikes), statistics on every sample, when a condition held, pictures of signals to look at, and a part exported to CSV / Parquet / MATLAB / HDF5. Use when the user asks what is in a log or a test run, for a max / min / mean, when something happened, or to plot or export signals.
license: MIT
---

# Explore a recording

Find the command as the `signalviewer` skill says (`signalviewer-cli`, `python cli.py` or `SignalViewer.exe cli`;
or the MCP tools of the same names).

## Steps

1. **What is in it.** `signalviewer-cli info FILE --json` - each signal's name, unit, samples, start, end, rate (Hz),
   kind (`number`, `state` - a few levels such as a gear, `text` - a mode with names, listed in `values`, `bytes` - a
   byte stream for `signalviewer-messages`), min and max. Thousands of signals: `--match "*temp*"` or
   `--match "roll des"` (words that must all be in the name), `--limit 50`.
2. **A first look.** `signalviewer-cli overview FILE --json` - the phases (its mode or phase signal: start, end, value)
   and what stands out: `gap` (the recording stopped), `stuck`, `saturated`, `spike`, each with its signal and time.
3. **Numbers.** `signalviewer-cli stats FILE --signals "A, B" [--t0 S --t1 S] [--where "COND"] --json` - min and
   `t_min`, max and `t_max`, mean, rms, std (time-weighted when the sampling is uneven), first / last, samples,
   duration. `--where` keeps only the samples where a condition holds (`'{Mode} == "CRUISE"'`).
4. **When.** `signalviewer-cli when FILE "COND" [--min-duration S] [--merge-gap S] --json` - every stretch (start,
   end, duration), the count, the total time and its share of the recording. Exit code 3: it never holds.
5. **Look at it.** `signalviewer-cli plot FILE --signals "A, B" --out a.png [--panels] [--t0 S --t1 S]` - over time
   (`--panels`: one panel each, for different units), `--mode fft` (spectrum; also prints each largest peak's frequency and amplitude, read between the bins), `--mode xy --x SIGNAL`; `--out plot.html` an interactive page to send (zoom, values
   under the pointer). Open the
   picture to see the shape. It is drawn min / max per pixel, so a one-sample spike is in it - but take values from
   `stats`.
6. **Give the user the data.** `signalviewer-cli export FILE --signals "A, B" --out part.csv [--t0 S --t1 S]
   [--rate HZ] [--where "COND" --margin S]` - `.csv`, `.parquet`, `.mat` (one variable per signal + Time), `.h5`;
   one time base (the first signal's, or `--rate`). A signal made from others (a derivative, a filter, a difference, a mean...):
   `signalviewer-cli operations` lists what can be made, `operations FILE --op lowpass --signals "A" --set cutoff=5 --out made.csv` makes it.

## Python, when the user works in Python

```python
import signalviewer as sv
rec = sv.load("run.csv")
rec.info(match="temp"); rec.stats(["RPM"], where="Gear >= 3"); rec.when("RPM > 2800"); rec.overview()
rec.plot(["RPM", "Gear"], "rpm.png", panels=True); df = rec.to_dataframe(["RPM", "Gear"], t0=10, t1=60)
```

## Try it

```bash
signalviewer-cli info examples/run_012.csv
signalviewer-cli overview examples/copter_flight.bin
signalviewer-cli stats examples/run_012.csv --signals "RPM, Speed" --where "Gear >= 3"
signalviewer-cli when examples/copter_flight.bin '{MODE.Mode} == "AUTO"'
signalviewer-cli plot examples/run_012.csv --signals "RPM, Gear" --panels --out rpm.png
```

## Tell the user

The answer first (*the engine reached 2970 rpm at 39.8 s, in 4th gear*), then the command that gave it. Say when a
signal is a state or text, and when `overview` found gaps or a stuck sensor - the numbers near them may mislead.
