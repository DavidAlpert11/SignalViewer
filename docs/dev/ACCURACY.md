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
| 12 | The line over a recording: planted faults / quiet recordings | 16 quiet families and 18 of planted faults, 100 recordings each (*Row 12, the wider case*, below) | found 95 % of all, in no family fewer than main (48dade472); false at most 1 % in **every** quiet family |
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

### Row 12, the wider case

Written 2026-12-31 before any of the code it judges was run on it (an independent reading had found what the first row 12 - noise, walks and waves, 60 s at 50 Hz, one fault - could not see). The recordings: `tools/accuracy_line.py`. 1 - 1000 Hz and 300 - 30 000 samples, both at random; the first row's three families stay as they were.

- **Quiet:** noise, walk, wave, noise that remembers; an ordinary answer to a step (zeta 0.2 - 1, one step and two, one channel and three); a start-up with ringing; a swing that ends or begins (the swing itself may be said, where it is); two or three level changes; a warm-up or drift; press strokes (3, 8, 40); a pump; counters; rounded values.
- **Faults**, 8 - 40 times the signal's noise, on noise, walks, waves and drifts: one sample, 1 s and long (to a tenth of the recording), each once, 3 and 12 times; each once on a signal with two or three level changes; a supply that dips 0.1 s after, and 0.1 s before, two commands pulse; every column dropping out at once.
- **Main**, on the same recordings: 31 % of the faults; false in 100 of 100 waves, swings and pumps, 53 counters, 20 press strokes.

Not in it, because it cannot be told from the values alone (said before the run; none of it is judged):

- A fault within the first or last 5 % of the recording: the ends are not looked at (the line says so).
- What is away for more than a fifth of the recording in all, or 12 times in fewer than 1200 samples: that is how the signal works.
- A few equal rectangular pulses (a duty cycle of 3 - 12): the very picture of a fault that came 3 or 12 times. They are said, as pulses, with how many.
- A fault nearer than 3 % of the recording to a level change of the same signal, and a level that comes back to one it had: the first is part of the change, the second is what is looked for.
- A wave of fewer than 50 samples a cycle under the fault. A fault on a signal of a few whole-number values: read as a state (the line says so).
- Noise with heavy tails (Student t, 5 degrees): told, not judged.

## Results

### 2026-12-31, commit 091dec9, 2 cores, 17 GB, Linux x86_64, Python 3.13.18, load 8.1 at the start, rows 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15

| Row | Measured | Limit | |
|---|---|---|---|
| 1 | mean, RMS, std: relative error: 8.16e-11 | 1e-09 | ok |
| 1 | min, max, count exact: 0 of 60 differ | 0 differ | ok |
| 2 | mean, RMS, std: relative error: 4.36e-14 | 1e-09 | ok |
| 2 | min, max, count exact: 0 of 54 differ | 0 differ | ok |
| 2 | (said, not judged) mean against the plain sample mean: differs by up to 0.000211 | - | ok |
| 3 | values at the cursor, seconds with 6 decimals: 0 of 325 differ | 0 differ | ok |
| 3 | time between cursors, seconds with 6 decimals: 4.97e-16 s | 5e-07 s | ok |
| 3 | values at the cursor, epoch seconds with 3 decimals: 0 of 325 differ | 0 differ | ok |
| 3 | time between cursors, epoch seconds with 3 decimals: 2.1e-07 s | 0.0005 s | ok |
| 4 | derivative, % of the range: 0.0329 % | 0.1 % | ok |
| 4 | integral, % of the range: 0.0316 % | 0.1 % | ok |
| 5 | frequency, in bins: 0.5 bin | 0.5 bin | ok |
| 5 | amplitude on a bin: 0.0477 % | 1 % | ok |
| 5 | amplitude off a bin (Hann, as shown): 15.2 % (7 of 10 over) | 2 % | **MISS** |
| 6 | gain at the cut-off: 3.9e-07 dB | 0.1 dB | ok |
| 6 | phase at the cut-off: 3.21e-07 deg | 1 deg | ok |
| 7 | overshootPct, with a command in the file (1 = the limit): 0.0905 | 1 | ok |
| 7 | peak, with a command in the file (1 = the limit): 0.031 | 1 | ok |
| 7 | peakTime, with a command in the file (1 = the limit): 0.426 | 1 | ok |
| 7 | riseTime, with a command in the file (1 = the limit): 0.79 | 1 | ok |
| 7 | settlingTime, with a command in the file (1 = the limit): 0.623 | 1 | ok |
| 7 | final, with a command in the file (1 = the limit): 0.000446 | 1 | ok |
| 7 | overshootPct, the response alone (1 = the limit): 0.0905 | 1 | ok |
| 7 | peak, the response alone (1 = the limit): 0.031 | 1 | ok |
| 7 | peakTime, the response alone (1 = the limit): 6.32 (16 of 16 over) | 1 | **MISS** |
| 7 | riseTime, the response alone (1 = the limit): 0.79 | 1 | ok |
| 7 | settlingTime, the response alone (1 = the limit): 3.49 (12 of 16 over) | 1 | **MISS** |
| 7 | final, the response alone (1 = the limit): 0.00044 | 1 | ok |
| 8 | compare's auto shift: error in samples: 0.0111 samples | 0.5 samples | ok |
| 8 | align in time (signal match): error in samples: 3.25e+03 samples (5 of 16 over) | 0.5 samples | **MISS** |
| 9 | Compare: RMS, % of the range: 0.000316 % | 0.5 % | ok |
| 9 | Compare: max, % of the range: 0.00684 % | 0.5 % | ok |
| 9 | error plot: RMS, % of the range: 5.53e-05 % | 0.5 % | ok |
| 9 | error plot: max, % of the range: 0.00684 % | 0.5 % | ok |
| 10 | count, one signal, even clock: 69 of 69 | exact | ok |
| 10 | edges and lengths, one signal, even clock: 0 samples | 1 samples | ok |
| 10 | count, uneven clock: 69 of 69 | exact | ok |
| 10 | edges and lengths, uneven clock: 0 samples | 1.6 samples | ok |
| 10 | count, with a mode that changes by itself: 39 of 39 | exact | ok |
| 10 | edges and lengths, with a mode that changes by itself: 0 samples | 1 samples | ok |
| 11 | time plot, every zoom and place: 3570 of 3570 drawn | 100 % | ok |
| 11 | X-Y: the largest and smallest sample: 6 of 6 signals | 100 % | ok |
| 11 | 3D: the largest and smallest sample: 6 of 6 signals | 100 % | ok |
| 11 | the file list's small picture: the largest and smallest sample: 6 of 6 signals | 100 % | ok |
| 11 | (not here) map track, error trace, envelope: backend/tests/test_needle.py; pixels: tests/e2e/test_needle.py (the Sweeps parallel plot); the canvas of a time plot is checked by neither: - | - | ok |
| 12 | planted faults the line says (its first item or the three after): 27.0 % (noise 45/100, walk 20/100, wave 16/100; by length 1 sample: 20/37, 2-10: 42/92, 11-50: 17/68, 51-300: 2/103; named first 67, anywhere in its list 81) | 95 % | **MISS** |
| 12 | quiet recordings it speaks of: 33.3 % (noise 0/100, walk 0/100, wave 100/100) | 1 % | **MISS** |
| 13 | - | - | NOT BUILT |
| 14 | - | - | NOT BUILT |
| 15 | units as the page converts them (427): relative: 1.67e-13 | 1e-09 | ok |
| 15 | units as the server converts them (404): relative: 1.48e-13 | 1e-09 | ok |
| 15 | angles, wrap to 0..360: 0 deg | 1e-06 deg | ok |
| 15 | angles, wrap to ±180: 2.27e-13 deg | 1e-06 deg | ok |
| 15 | angles, radians to degrees: 4.55e-13 deg | 1e-06 deg | ok |
| 15 | angles, degrees to radians: 0 deg | 1e-06 deg | ok |
| 15 | angles, unwrap: 4.55e-13 deg | 1e-06 deg | ok |
| 15 | quaternion to roll: 7.08e-10 deg | 1e-06 deg | ok |
| 15 | quaternion to pitch: 5.68e-14 deg | 1e-06 deg | ok |
| 15 | quaternion to yaw: 9.8e-10 deg | 1e-06 deg | ok |

What misses, the smallest example:

- row 5, amplitude off a bin (Hann, as shown): first: tone 1 at 12.2375 Hz (bin 100.25), 1000 Hz x 8192: shown 0.9612 at 12.2070 Hz -> 3.88 %; worst: tone 0.3 at 48.8892 Hz (bin 400.5), 1000 Hz x 8192: shown 0.2545 at 48.8281 Hz
- row 7, peakTime, the response alone (1 = the limit): first: z=0.1 wn=2 fs=100: 1.48 against 1.5787 (allowed 0.0158; step at 1.100 s) -> 6.25; worst: z=0.1 wn=2 fs=1000: 1.479 against 1.5787 (allowed 0.0158; step at 1.100 s)
- row 7, settlingTime, the response alone (1 = the limit): first: z=0.3 wn=2 fs=100: 5.52 against 5.615 (allowed 0.0562; step at 1.100 s) -> 1.69; worst: z=0.7 wn=2 fs=1000: 2.8850000000000002 against 2.9894 (allowed 0.0299; step at 1.105 s)
- row 8, align in time (signal match): error in samples: first: 1.0 samples late at 1000 Hz: shift -1.008 / match 0.065 samples -> 1.07 samples; worst: 40.0 samples late at 1000 Hz: shift -40.004 / match 3211.127 samples
- row 12, planted faults the line says (its first item or the three after): wave seed 102085: s2 +36.2 sigma for 1 samples at t=54.64 s; line: "s2 oscillates at 0.683 Hz – 380 peak to peak, 100 % of its movement, at 0 s. At the same time: s1 oscillates at 0.75 Hz – 81.4 peak to peak, 99 % of its movement, s3 oscillates at 0.217 Hz – 2.84 peak to peak, 99 % of its movement."
- row 12, quiet recordings it speaks of: wave seed 2000: "s2 oscillates at 0.933 Hz – 9.46 peak to peak, 100 % of its movement, at 0 s. At the same time: s3 oscillates at 0.967 Hz – 71.1 peak to peak, 100 % of its movement, s1 oscillates at 0.533 Hz – 12.2 peak to peak, 95 % of its movement."

### 2026-12-31, commit 57f3399, 2 cores, 17 GB, Linux x86_64, Python 3.13.18, load 7.7 at the start, rows T1,T2

| Row | Measured | Limit | |
|---|---|---|---|
| T1 | the first picture (9.2 MB): 0.159 s | 2 s | ok |
| T1 | the line over it: 0.583 s | 5 s | ok |
| T2 | 20,000,000 x 6 (Parquet): first open: 4.63 s | 15 s | ok |
| T2 | 20,000,000 x 6 (Parquet): second open: 5.35 s | 3 s | **MISS** |
| T2 | (said) 20,000,000 x 6 (Parquet): the line over it, first / second; most memory in the first: 165.1 / 187.4 s; 9.2 GB | - | ok |
| T2 | CSV of 1.02 GB: first open: 8.64 s | 15 s | ok |
| T2 | CSV of 1.02 GB: second open: 0.871 s | 3 s | ok |
| T2 | (said) CSV of 1.02 GB: the line over it, first / second; most memory in the first: 48.4 / 44.2 s; 3.8 GB | - | ok |

### 2026-12-31, commit 481ecba, 2 cores, 17 GB, Linux x86_64, Python 3.13.18, load 4.2 at the start, rows T3,T4

| Row | Measured | Limit | |
|---|---|---|---|
| T3 | 20,000,000 x 6 (Parquet): zoom and pan, 95 % of the answers (median 19 ms, slowest 1344 ms): 32.5 ms | 200 ms | ok |
| T3 | CSV of 1.02 GB: zoom and pan, 95 % of the answers (median 395 ms, slowest 582 ms): 487 ms | 200 ms | **MISS** |
| T4 | memory, end against start (120 files opened and closed, 3840 zooms and pans): 1744 -> 1770 MB: +1 % | +20 % | ok |
| T4 | answer time (95th of a round), end against start: 25 -> 28 ms: +12 % | +20 % | ok |

### 2026-12-31, commit 7cb1a92, 2 cores, 17 GB, Linux x86_64, Python 3.13.18, load 3.3 at the start, rows 5,12

| Row | Measured | Limit | |
|---|---|---|---|
| 5 | frequency, in bins: 0.5 bin | 0.5 bin | ok |
| 5 | amplitude on a bin: 0.0477 % | 1 % | ok |
| 5 | amplitude off a bin (Hann): the peak as it is said: 0.341 % | 2 % | ok |
| 5 | (said, not judged) amplitude off a bin, the drawn bin: 15.2 % | - | ok |
| 12 | planted faults the line says (its first item or the three after): 97.3 % (noise 100/100, walk 100/100, wave 92/100; by length 1 sample: 34/37, 2-10: 90/92, 11-50: 65/68, 51-300: 103/103; named first 292, anywhere in its list 292) | 95 % | ok |
| 12 | quiet recordings it speaks of: 0.0 % (noise 0/100, walk 0/100, wave 0/100) | 1 % | ok |

**The measure of row 5 was changed after a miss** (2026-12-31, by the manager of the round): the limit speaks of "the window's correction", which the app now applies to the peak it says (`svcore/ops.spectrum_peak`), and the run judged the drawn bin without it (15.2 % off a bin, the first run above). The peak as it is said is judged; the drawn bin stays in the output as *said, not judged*. The limit is the same.

Row 12 on seeds nothing was tuned on (the same commit, every seed of `tools/accuracy.py` plus 91,000,000): found 98.0 %, quiet recordings spoken of 0.0 %. Not inside the limit's families and so not judged: noise with heavy tails (Student t, 5 degrees) is still spoken of in about 13 of 100 one-signal recordings, and noisy random steps in 1 of 100.

### 2026-12-31, commit c081daecd, 4 cores, 17 GB, Linux x86_64, Python 3.13.18, load 4.5 at the start, rows 12

| Row | Measured | Limit | |
|---|---|---|---|
| 12 | planted faults the line says (its first item or the three after): 97.3 % (noise 100/100, walk 100/100, wave 92/100; by length 1 sample: 34/37, 2-10: 90/92, 11-50: 65/68, 51-300: 103/103; named first 292, anywhere in its list 292) | 95 % | ok |
| 12 | quiet recordings it speaks of: 0.0 % (noise 0/100, walk 0/100, wave 0/100) | 1 % | ok |

Row 12 on seeds nothing was tuned on (the same commit, every seed plus 91,000,000 and plus 47,000,000): found 98.0 % and 97.0 %, quiet recordings spoken of 0.0 % in both.

### 2026-12-31, commit 367747fe9, 4 cores, 17 GB, Linux x86_64, Python 3.13.18, load 9.3 at the start, rows 12

| Row | Measured | Limit | |
|---|---|---|---|
| 12 | planted faults the line says (its first item or the three after): 98.2 % (noise: 100, walk: 99, wave: 98, one sample, once: 96, one sample, 3 times: 98, one sample, 12 times: 100, 1 s, once: 100, 1 s, 3 times: 99, 1 s, 12 times: 92, long, once: 100, long, 3 times: 97, long, 12 times: 100, one sample, beside level changes: 97, 1 s, beside level changes: 97, long, beside level changes: 95, 0.1 s after two commands pulse: 100, 0.1 s before two commands pulse: 99, every column drops out: 100, of 100 each; named first 1767 of 1800) | 95 % | ok |
| 12 | families where main finds more: none | none | ok |
| 12 | quiet recordings it speaks of, the worst family: 0 % (noise: 0, walk: 0, wave: 0, wander: 0, one step: 0, two steps: 0, a step, 3 channels: 0, two steps, 3 channels: 0, start-up with ringing: 0, a swing that ends or begins: 0, level changes: 0, warm-up and drift: 0, press strokes: 0, pump: 0, counters: 0, rounded values: 0, of 100 each) | 1 % of every family | ok |
| 12 | (said, not judged) quiet, student t, 5 degrees: 21 % | - | ok |

The same on the last code of the round (52fd46d77). On seeds nothing was tuned on (every seed plus 4,000,000): found 97.5 %, nothing false in any of the 16 quiet families, Student t 19 %. The branch before this round (89c4e0761) on the row's own seeds: found 50.3 %, false in 14 - 29 of 100 answers to a step, 68 swings and 3 level changes.
The large file, a line over 20,000,000 rows x 6 signals pushed from Python, with another builder's work on the machine (load 9 - 12): 24.9 - 27.5 s (one run of five 32.9 s, where main took 70.9), peak memory 1.65 GB, of it 1.23 GB the signals (main 3.33 GB).
