---
description: "An engine on a dyno: a steady-state sweep as contour maps and histograms, and a run-up's vibration at 2 kHz as spectrogram, spectrum and envelope - the engine's orders, a mount resonance and a bearing defect, with known answers and a written report."
---

# An engine on a dyno

**Help → Examples → Find what went wrong → an engine on a dyno** opens two recordings of one engine
(`examples/engine_dyno/`, written by `tools/make_engine_dyno.py`), four prepared tabs and a written report. Both are
plain CSV files - what any test cell or data system writes. It works offline.

| File | What it is |
|---|---|
| `dyno_sweep.csv` | the engine held at steady points, 10 Hz, 9 minutes: 1000 to 6000 RPM in steps of 500, at each speed the throttle from 10 to 100 %; torque, power, fuel per kWh (`BSFC_g_kWh`), exhaust and coolant temperatures, the vibration level |
| `runup_vibration.csv` | the engine block's accelerometer at **2 kHz** for 20 s (1.6 MB): idle, a run-up 1000 → 6000 RPM, a coast down to 3000 and a hold; `engine.rpm` with its command `engine.rpm_cmd`, `phase` (IDLE, RUN-UP, COAST, HOLD), `block.accel [g]` and the data system's envelope channel `block.accel_env [g]` (550 - 950 Hz band-pass, demodulated) |

## What it shows: the answer planted in the data

- **The map.** The least fuel per kWh, 233 g/kWh, is an island near 3200 - 3500 RPM and 80 % throttle; light loads cost
  up to 434 g/kWh. Most power 138 kW.
- **A vibration hump - the mount, not the engine.** The sweep's vibration is about 0.28 g most of the time, with a
  second hump up to 1.14 g between 4000 and 4500 RPM at every throttle. In the run-up, the engine's 2nd order (a
  four-cylinder fires twice a revolution) crosses the mount's fixed **142 Hz** resonance at 142 × 60 / 2 =
  **4260 RPM**: the block shakes hardest there (8.9 s, 4313 RPM on the way up, and again on the way down).
- **A bearing defect.** Impacts at **3.57 ×** the shaft speed (the bearing's outer-race defect frequency - no whole
  order of the engine) ring the bearing's housing at 760 Hz. In the hold at 3000 RPM (50 Hz) the envelope's spectrum
  has its line at **178.5 Hz** and its multiples.

## The tabs

1. **Engine map** - four filled-contour maps over RPM × throttle: fuel per kWh (the island), power, the vibration (the
   band at 4000 - 4500 RPM: a speed, not a load) and the exhaust temperature.
2. **Run-up** - the spectrogram of the block's vibration: the orders rise and fall with the speed, the mount's 142 Hz
   line stays, the bearing's 3.57 × and 7.14 × lines and its band near 760 Hz grow with the speed; under it the speed with
   its command and the raw vibration, the phases as a band above.
3. **Spectrum and envelope** - the vibration's spectrum (Welch), the envelope's spectrum (its peak: the bearing's rate),
   the envelope channel over time and its spectrogram - one line that follows 3.57 × the speed.
4. **Spread** - histograms of the sweep's vibration (two humps: calm, and the resonance band) and of its exhaust
   temperature.

Every view is computed on all the samples: the spectra and spectrograms in the backend, the time plots reduced by
min / max per pixel, so a single impact is still drawn.

## The guide's steps

1. **Show the run-up** - from the map to the *Run-up* tab: the orders rise with the speed, the mount's 142 Hz line stays
   and the 2nd order crosses it at 4260 RPM - the hump; the lines at 3.57 × the shaft are no engine order.
2. **Spectra of the hold** - the two cursors on the hold (14.5 - 20 s): the spectra now cover only the steady 3000 RPM -
   the envelope's line stands at 178.5 Hz. In the spectrum's *orders* list pick `engine.rpm`: the marks at 1 ×, 2 ×,
   3 × the shaft fall on the engine's lines, not on the bearing's.
3. **Open the report** - the written report: the map in numbers (and its two contour maps), where the hump comes from,
   the bearing in the envelope, the run-up's phases (`[[states phase]]`), the speed against its command
   (`[[tracking]]`), the spectra, what to do.

## Try it on your own data

Open any recording with a fast channel (an accelerometer, a microphone, a strain gauge - CSV, Parquet, HDF5, MAT) and
turn a plot to **Spectrum** (FFT or Welch, a window, log scale, the marks of a rotating signal's orders) or
**Spectrogram**; with the two cursors on, the spectrum covers only the time between them. No envelope channel? Make one
with a formula (*Create ▸ New signal*): `smooth_s(abs(highpass({accel}, 500)), 0.002)` - rectified after a high-pass,
then averaged - and take its spectrum. Any three signals X, Y, Z make a **Contours** plot; any signal a **Histogram**.
See [Writing a report](../reports.md) and [CSV, Parquet, HDF5](../csv-time-series-viewer.md).

The same report from the command line (the tabs' figures are the app's):

```text
signalviewer-cli report --doc examples/engine_dyno/engine_dyno_report.md examples/engine_dyno/dyno_sweep.csv examples/engine_dyno/runup_vibration.csv --out engine.html
```
