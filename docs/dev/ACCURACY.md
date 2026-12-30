# Accuracy of 2.0 - known answers, and the limits set before the first run

Set 2026-12-31 by the manager, before any of it was run for 2.0. A limit is never loosened after a result is seen: a miss is a fault to fix, or is said in the release notes. Results are added below with the commit they were run on.
One command runs all of it: `python tools/accuracy.py` (to be built in stage 2; it reuses what `docs/validation.md` and `tools/benchmark.py` already have).

**Large file:** 20,000,000 rows x 6 signals (float64), and 1 GB of CSV. **Machine:** the numbers of time are for 2 cores and 16 GB; the accuracy must hold anywhere.

| # | What | Known answer | Limit |
|---|---|---|---|
| 1 | Min, max, mean, RMS, std, count over a whole file and over a span | numpy `longdouble` on the same samples | relative error 1e-9; min, max, count exact |
| 2 | The same on the large file, with NaN gaps and an uneven clock | as 1 | as 1 |
| 3 | Values at the cursor; time between cursors | the sample written | exact to the file's own digits |
| 4 | Derivative, integral of analytic signals (sine, polynomial, 1 kHz) | the formula | 0.1 % of the range, away from the two end samples |
| 5 | Spectrum: frequency and amplitude of planted tones, in noise | planted | frequency: half a bin; amplitude 1 % on a bin, 2 % off it with the window's correction |
| 6 | Filters: gain and phase at the cut-off | the design's own response | 0.1 dB, 1 degree |
| 7 | Step response numbers of a 2nd-order system | the formula | 1 % of the value or one sample, the larger |
| 8 | Delay between two recordings | planted, 0.25 - 40 samples, noise 5 % | half a sample |
| 9 | Difference of two runs on different clocks (max, RMS) | the formula, resampled exactly | 0.5 % of the range |
| 10 | Stretches of a condition: count, start, length | planted | count exact; edges within one sample |
| 11 | A one-sample spike in the large file | planted | drawn at every zoom, in every view (100 %) |
| 12 | The line over a recording: planted faults / quiet recordings | planted at random places and sizes of at least 8 sigma; 300 noise, walk and wave recordings | found 95 %; false at most 1 % of quiet recordings |
| 13 | *Which input did it*: one culprit of 14; two only together | a program with a known answer | no noise: 100 %. Noise 5 % of the gap, 3 seeds: right 95 %, else *cannot tell* - a wrong name at most 1 % |
| 14 | *Where else*: 50 shapes planted in a wandering signal of 20 M samples, at the default strictness | planted | found 85 %; false at most 5; under 5 s a signal |
| 15 | Units converted, angles, quaternion to angles | the definition | relative 1e-9; angle 1e-6 degree |

Time, on 2 cores (a goal, measured with every round):

| What | Goal |
|---|---|
| An ordinary file (up to 10 MB): the first picture / the line over it | 2 s / 5 s |
| The large file, first open / second open | 15 s / 3 s |
| Zoom and pan on the large file, 95 % of the answers | 200 ms |
| An hour of zoom, pan, open and close: memory, and the answers' time at the end against the start | +20 % at most, both |

## Results

None yet.
