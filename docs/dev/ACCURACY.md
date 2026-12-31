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
| 13 | *Which input did it*: one culprit of 14; two only together | a program with a known answer | no noise: 100 %. Noise 5 % of the gap, 3 seeds: right 95 %, else *cannot tell* - a wrong name at most 1 %. **The wider case (set 2026-12-31, before a run of it):** 2, 3, 4, 9 and 14 inputs; scatter 5, 10, 20 % of the gap, and uneven: 2 % at one end and 20 % at the other; the seeds of A and B the same, and different; gaussian and lognormal noise; one culprit, and two only together. In EVERY case at most 1 % of the answers given are false: an input (or chance) named that did nothing, or a sentence that is not true (*no single input explains it*, *only together with others* where one did it; *it did it* where it took two). **Wider still (set 2026-12-31, before a run of it):** also the effects 55/25/20, 60/40, 70/30, 45/45/10 and 140/-40 (one works the other way), 6 inputs, a scatter of 15 %, and one that jumps (3 runs in 10, by 50 and by 60 % of the difference). False too: *no single input* where one made half or more; an input that is not named made more (by over 10 % of the difference) than one that is; one that works the other way (over 30 %) is not said; something is *not explained* where all of it is. The 1 % holds in EVERY case, and also for the answers given at EACH look (after how many seeds). Each case is searched to 300 answers (none false: under 1 % with 95 % sureness), one with a false answer on to 2,000, at most 4,000 searches; the exact upper bound is said; a look with under 100 answers in its case is judged with the other cases of its line. **And (set 2026-12-31, before a run of it):** no scatter at all: every shape, with none, one and two of its mixtures giving no result: no false answer. Shapes that are partly together and partly by themselves (70 % together and 30 by itself; 20 and 20 and 40 more together, and 20 by itself; either of two; one, or two together), scatter 5 to 20 %, and 1 run in 10 and 3 in 10 that give nothing (scatter 5 and 15 %): the same 1 %. False too: *only together* of an input that made 20 % or more by itself; *together* of one that only adds; *by itself* of one that depends on others; one that made a quarter by itself left out; more hidden than the line says. *Cannot tell* is no false answer. The share answered is told, not judged |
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

### 2026-12-31, commit 8407997, 2 cores, 17 GB, Linux x86_64, Python 3.13.18, load 3.7 at the start, rows 13

| Row | Measured | Limit | |
|---|---|---|---|
| 13 | no noise: the culprits named, nobody else: 2 of 2 | all | ok |
| 13 | noise 5% of the difference: a wrong name, of the answers given: 0.00 % (0 of 1682; 318 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 5% of the difference: right, else cannot tell: 100.0 % (right 1682, cannot tell 318) | 95 % | ok |
| 13 | noise 10% of the difference: a wrong name, of the answers given: 0.00 % (0 of 547; 1453 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 15% of the difference: a wrong name, of the answers given: 0.00 % (0 of 82; 1918 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 20% of the difference: a wrong name, of the answers given: 0.00 % (0 of 9; 1991 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 5% of the difference, 1 run in 20 ten times as far off: a wrong name, of the answers given: 0.00 % (0 of 446; 1554 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 10% of the difference, 1 run in 20 ten times as far off: a wrong name, of the answers given: 0.00 % (0 of 97; 1903 of 2000 cannot tell) | 1 % | ok |

### 2026-12-31, commit 387089c with changes not committed, 2 cores, 17 GB, Linux x86_64, Python 3.13.18, load 5.2 at the start, rows 13

| Row | Measured | Limit | |
|---|---|---|---|
| 13 | no noise: the culprits named, nobody else: 2 of 2 | all | ok |
| 13 | noise 5% of the difference: a wrong name, of the answers given: 0.00 % (0 of 2000; 0 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 5% of the difference: right, else cannot tell: 100.0 % (right 2000, cannot tell 0) | 95 % | ok |
| 13 | noise 10% of the difference: a wrong name, of the answers given: 0.00 % (0 of 1999; 1 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 15% of the difference: a wrong name, of the answers given: 0.00 % (0 of 1990; 10 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 20% of the difference: a wrong name, of the answers given: 0.00 % (0 of 1782; 218 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 5% of the difference, 1 run in 20 ten times as far off: a wrong name, of the answers given: 0.00 % (0 of 1940; 60 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 10% of the difference, 1 run in 20 ten times as far off: a wrong name, of the answers given: 0.00 % (0 of 1631; 369 of 2000 cannot tell) | 1 % | ok |

### 2026-12-31, commit c4636c3dd, 4 cores, 17 GB, Linux x86_64, Python 3.13.18, load 10.6 at the start, rows 13

| Row | Measured | Limit | |
|---|---|---|---|
| 13 | no noise: the culprits named, nobody else: 2 of 2 | all | ok |
| 13 | noise 5% of the difference: a wrong name, of the answers given: 0.00 % (0 of 2000; 0 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 5% of the difference: right, else cannot tell: 100.0 % (right 2000, cannot tell 0) | 95 % | ok |
| 13 | noise 10% of the difference: a wrong name, of the answers given: 0.00 % (0 of 1998; 2 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 15% of the difference: a wrong name, of the answers given: 0.00 % (0 of 1859; 141 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 20% of the difference: a wrong name, of the answers given: 0.00 % (0 of 1017; 983 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 5% of the difference, 1 run in 20 ten times as far off: a wrong name, of the answers given: 0.00 % (0 of 1926; 74 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 10% of the difference, 1 run in 20 ten times as far off: a wrong name, of the answers given: 0.00 % (0 of 1069; 931 of 2000 cannot tell) | 1 % | ok |
| 13 | scatter 5 %: a false answer, the worst of 10 cases: 0.00 % (0 of 1000, under 0.30 % with 95 % sureness: 2 inputs, one culprit); 0 over; answered by inputs: 2: 100 %, 3: 100 %, 4: 100 %, 9: 100 %, 14: 100 %, 2 together: 100 %, 3 together: 100 %, 4 together: 100 %, 9 together: 100 %, 14 together: 100 % | 1 % in each case | ok |
| 13 | scatter 10 %: a false answer, the worst of 10 cases: 0.10 % (1 of 1000, under 0.47 % with 95 % sureness: 2 inputs, one culprit); 0 over; answered by inputs: 2: 100 %, 3: 100 %, 4: 100 %, 9: 100 %, 14: 100 %, 2 together: 100 %, 3 together: 100 %, 4 together: 100 %, 9 together: 100 %, 14 together: 100 % | 1 % in each case | ok |
| 13 | scatter 20 %: a false answer, the worst of 10 cases: 0.00 % (0 of 1000, under 0.30 % with 95 % sureness: 2 inputs, one culprit); 0 over; answered by inputs: 2: 68 %, 3: 70 %, 4: 74 %, 9: 44 %, 14: 51 %, 2 together: 69 %, 3 together: 70 %, 4 together: 74 %, 9 together: 39 %, 14 together: 49 % | 1 % in each case | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit: a false answer, the worst of 10 cases: 0.40 % (4 of 1000, under 0.91 % with 95 % sureness: 2 inputs, one culprit); 0 over; answered by inputs: 2: 96 %, 3: 94 %, 4: 93 %, 9: 71 %, 14: 75 %, 2 together: 96 %, 3 together: 93 %, 4 together: 93 %, 9 together: 52 %, 14 together: 63 % | 1 % in each case | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit: a false answer, the worst of 10 cases: 0.50 % (5 of 1000, under 1.05 % with 95 % sureness: 4 inputs, two only together); 0 over; answered by inputs: 2: 96 %, 3: 94 %, 4: 94 %, 9: 72 %, 14: 76 %, 2 together: 95 %, 3 together: 94 %, 4 together: 94 %, 9 together: 88 %, 14 together: 87 % | 1 % in each case | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing: a false answer, the worst of 9 cases: 0.20 % (2 of 1000, under 0.63 % with 95 % sureness: 4 inputs, two only together); 0 over; answered by inputs: 2: 94 %, 3: 91 %, 4: 93 %, 9: 73 %, 14: 78 %, 3 together: 91 %, 4 together: 93 %, 9 together: 60 %, 14 together: 68 % | 1 % in each case | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input: a false answer, the worst of 10 cases: 0.20 % (2 of 1000, under 0.63 % with 95 % sureness: 2 inputs, one culprit); 0 over; answered by inputs: 2: 97 %, 3: 96 %, 4: 95 %, 9: 74 %, 14: 77 %, 2 together: 97 %, 3 together: 96 %, 4 together: 96 %, 9 together: 60 %, 14 together: 68 % | 1 % in each case | ok |
| 13 | scatter 5 %, lognormal: a false answer, the worst of 10 cases: 0.00 % (0 of 1000, under 0.30 % with 95 % sureness: 2 inputs, one culprit); 0 over; answered by inputs: 2: 100 %, 3: 100 %, 4: 100 %, 9: 100 %, 14: 100 %, 2 together: 100 %, 3 together: 100 %, 4 together: 100 %, 9 together: 100 %, 14 together: 100 % | 1 % in each case | ok |
| 13 | scatter 10 %, lognormal: a false answer, the worst of 10 cases: 0.00 % (0 of 1000, under 0.30 % with 95 % sureness: 2 inputs, one culprit); 0 over; answered by inputs: 2: 97 %, 3: 97 %, 4: 97 %, 9: 99 %, 14: 97 %, 2 together: 98 %, 3 together: 98 %, 4 together: 97 %, 9 together: 99 %, 14 together: 94 % | 1 % in each case | ok |
| 13 | scatter 20 %, lognormal: a false answer, the worst of 10 cases: 0.10 % (1 of 1000, under 0.47 % with 95 % sureness: 14 inputs, one culprit); 0 over; answered by inputs: 2: 73 %, 3: 70 %, 4: 68 %, 9: 77 %, 14: 72 %, 2 together: 74 %, 3 together: 70 %, 4 together: 69 %, 9 together: 75 %, 14 together: 64 % | 1 % in each case | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit, lognormal: a false answer, the worst of 10 cases: 0.20 % (2 of 1000, under 0.63 % with 95 % sureness: 4 inputs, two only together); 0 over; answered by inputs: 2: 92 %, 3: 90 %, 4: 90 %, 9: 94 %, 14: 91 %, 2 together: 93 %, 3 together: 89 %, 4 together: 91 %, 9 together: 92 %, 14 together: 88 % | 1 % in each case | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit, lognormal: a false answer, the worst of 10 cases: 0.10 % (1 of 1000, under 0.47 % with 95 % sureness: 2 inputs, one culprit); 0 over; answered by inputs: 2: 89 %, 3: 88 %, 4: 87 %, 9: 92 %, 14: 92 %, 2 together: 89 %, 3 together: 88 %, 4 together: 87 %, 9 together: 92 %, 14 together: 89 % | 1 % in each case | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing, lognormal: a false answer, the worst of 9 cases: 0.10 % (1 of 1000, under 0.47 % with 95 % sureness: 3 inputs, one culprit); 0 over; answered by inputs: 2: 91 %, 3: 89 %, 4: 88 %, 9: 90 %, 14: 90 %, 3 together: 89 %, 4 together: 90 %, 9 together: 90 %, 14 together: 88 % | 1 % in each case | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input, lognormal: a false answer, the worst of 10 cases: 0.10 % (1 of 1000, under 0.47 % with 95 % sureness: 9 inputs, one culprit); 0 over; answered by inputs: 2: 93 %, 3: 91 %, 4: 92 %, 9: 92 %, 14: 90 %, 2 together: 94 %, 3 together: 92 %, 4 together: 92 %, 9 together: 91 %, 14 together: 88 % | 1 % in each case | ok |
| 13 | scatter 5 %, the seeds of A and B differ: a false answer, the worst of 10 cases: 0.00 % (0 of 1000, under 0.30 % with 95 % sureness: 2 inputs, one culprit); 0 over; answered by inputs: 2: 100 %, 3: 100 %, 4: 100 %, 9: 100 %, 14: 100 %, 2 together: 100 %, 3 together: 100 %, 4 together: 100 %, 9 together: 100 %, 14 together: 100 % | 1 % in each case | ok |
| 13 | scatter 10 %, the seeds of A and B differ: a false answer, the worst of 10 cases: 0.00 % (0 of 1000, under 0.30 % with 95 % sureness: 2 inputs, one culprit); 0 over; answered by inputs: 2: 100 %, 3: 100 %, 4: 100 %, 9: 100 %, 14: 100 %, 2 together: 100 %, 3 together: 100 %, 4 together: 100 %, 9 together: 99 %, 14 together: 100 % | 1 % in each case | ok |
| 13 | scatter 20 %, the seeds of A and B differ: a false answer, the worst of 10 cases: 0.10 % (1 of 1000, under 0.47 % with 95 % sureness: 4 inputs, one culprit); 0 over; answered by inputs: 2: 67 %, 3: 69 %, 4: 73 %, 9: 43 %, 14: 51 %, 2 together: 67 %, 3 together: 69 %, 4 together: 73 %, 9 together: 38 %, 14 together: 51 % | 1 % in each case | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit, the seeds of A and B differ: a false answer, the worst of 10 cases: 0.30 % (3 of 1000, under 0.77 % with 95 % sureness: 2 inputs, one culprit); 0 over; answered by inputs: 2: 97 %, 3: 93 %, 4: 93 %, 9: 70 %, 14: 75 %, 2 together: 96 %, 3 together: 93 %, 4 together: 93 %, 9 together: 53 %, 14 together: 63 % | 1 % in each case | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit, the seeds of A and B differ: a false answer, the worst of 10 cases: 0.20 % (2 of 1000, under 0.63 % with 95 % sureness: 2 inputs, one culprit); 0 over; answered by inputs: 2: 96 %, 3: 95 %, 4: 94 %, 9: 70 %, 14: 75 %, 2 together: 95 %, 3 together: 94 %, 4 together: 93 %, 9 together: 89 %, 14 together: 86 % | 1 % in each case | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing, the seeds of A and B differ: a false answer, the worst of 9 cases: 0.30 % (3 of 1000, under 0.77 % with 95 % sureness: 3 inputs, one culprit); 0 over; answered by inputs: 2: 94 %, 3: 91 %, 4: 91 %, 9: 72 %, 14: 76 %, 3 together: 90 %, 4 together: 91 %, 9 together: 60 %, 14 together: 69 % | 1 % in each case | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input, the seeds of A and B differ: a false answer, the worst of 10 cases: 0.20 % (2 of 1000, under 0.63 % with 95 % sureness: 2 inputs, one culprit); 0 over; answered by inputs: 2: 98 %, 3: 95 %, 4: 95 %, 9: 74 %, 14: 77 %, 2 together: 98 %, 3 together: 96 %, 4 together: 95 %, 9 together: 61 %, 14 together: 70 % | 1 % in each case | ok |
| 13 | scatter 5 %, lognormal, the seeds of A and B differ: a false answer, the worst of 10 cases: 0.00 % (0 of 1000, under 0.30 % with 95 % sureness: 2 inputs, one culprit); 0 over; answered by inputs: 2: 100 %, 3: 100 %, 4: 100 %, 9: 100 %, 14: 100 %, 2 together: 100 %, 3 together: 100 %, 4 together: 100 %, 9 together: 100 %, 14 together: 100 % | 1 % in each case | ok |
| 13 | scatter 10 %, lognormal, the seeds of A and B differ: a false answer, the worst of 10 cases: 0.00 % (0 of 1000, under 0.30 % with 95 % sureness: 2 inputs, one culprit); 0 over; answered by inputs: 2: 97 %, 3: 98 %, 4: 97 %, 9: 99 %, 14: 98 %, 2 together: 97 %, 3 together: 98 %, 4 together: 98 %, 9 together: 99 %, 14 together: 94 % | 1 % in each case | ok |
| 13 | scatter 20 %, lognormal, the seeds of A and B differ: a false answer, the worst of 10 cases: 0.10 % (1 of 1000, under 0.47 % with 95 % sureness: 14 inputs, one culprit); 0 over; answered by inputs: 2: 72 %, 3: 69 %, 4: 68 %, 9: 78 %, 14: 73 %, 2 together: 74 %, 3 together: 69 %, 4 together: 70 %, 9 together: 74 %, 14 together: 64 % | 1 % in each case | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit, lognormal, the seeds of A and B differ: a false answer, the worst of 10 cases: 0.00 % (0 of 1000, under 0.30 % with 95 % sureness: 2 inputs, one culprit); 0 over; answered by inputs: 2: 92 %, 3: 90 %, 4: 90 %, 9: 93 %, 14: 91 %, 2 together: 93 %, 3 together: 90 %, 4 together: 91 %, 9 together: 90 %, 14 together: 89 % | 1 % in each case | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit, lognormal, the seeds of A and B differ: a false answer, the worst of 10 cases: 0.20 % (2 of 1000, under 0.63 % with 95 % sureness: 2 inputs, one culprit); 0 over; answered by inputs: 2: 88 %, 3: 87 %, 4: 87 %, 9: 93 %, 14: 91 %, 2 together: 88 %, 3 together: 88 %, 4 together: 87 %, 9 together: 93 %, 14 together: 89 % | 1 % in each case | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing, lognormal, the seeds of A and B differ: a false answer, the worst of 9 cases: 0.20 % (2 of 1000, under 0.63 % with 95 % sureness: 14 inputs, one culprit); 0 over; answered by inputs: 2: 91 %, 3: 89 %, 4: 89 %, 9: 90 %, 14: 90 %, 3 together: 89 %, 4 together: 90 %, 9 together: 89 %, 14 together: 88 % | 1 % in each case | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input, lognormal, the seeds of A and B differ: a false answer, the worst of 10 cases: 0.10 % (1 of 1000, under 0.47 % with 95 % sureness: 14 inputs, one culprit); 0 over; answered by inputs: 2: 94 %, 3: 92 %, 4: 92 %, 9: 92 %, 14: 90 %, 2 together: 95 %, 3 together: 92 %, 4 together: 93 %, 9 together: 90 %, 14 together: 88 % | 1 % in each case | ok |

Row 13, four of the worst cases again with 6,000 answers each (the same commit; the 95 % upper bound of the rate): 2 inputs, 2 % at A and 20 % at B by the culprit: 0.32 % (under 0.46 %); 4 inputs, 20 % at A and 2 % at B, one culprit: 0.22 % (under 0.34 %), two only together: 0.22 % (under 0.34 %); 3 inputs, uneven by an input that did nothing, other seeds: 0.07 % (under 0.15 %).
Before (commit efb45ea, the same table): 19 of the 28 lines missed the limit; the worst were 9.6 % false (20 %, 9 inputs), 6.4 % at an uneven scatter, and with other seeds in A and B 16.1 % (2 inputs, 20 % at A and 2 % at B).

### 2026-12-31, commit c28f43081, 4 cores, 17 GB, Linux x86_64, Python 3.13.18, load 3.6 at the start, rows 13

| Row | Measured | Limit | |
|---|---|---|---|
| 13 | no noise: the culprits named, nobody else: 2 of 2 | all | ok |
| 13 | noise 5% of the difference: a wrong name, of the answers given: 0.00 % (0 of 2000; 0 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 5% of the difference: right, else cannot tell: 100.0 % (right 2000, cannot tell 0) | 95 % | ok |
| 13 | noise 10% of the difference: a wrong name, of the answers given: 0.00 % (0 of 1979; 21 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 15% of the difference: a wrong name, of the answers given: 0.00 % (0 of 1411; 589 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 20% of the difference: a wrong name, of the answers given: 0.00 % (0 of 553; 1447 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 5% of the difference, 1 run in 20 ten times as far off: a wrong name, of the answers given: 0.00 % (0 of 1789; 211 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 10% of the difference, 1 run in 20 ten times as far off: a wrong name, of the answers given: 0.00 % (0 of 660; 1340 of 2000 cannot tell) | 1 % | ok |
| 13 | scatter 5 %: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 508, 8: 0 of 7985, 11: 0 of 529, 12: 0 of 1478; answered, % by inputs: one culprit 100/100/100/100/100/100; two only together 100/100/100/100/100/100; 55/25/20 100/83/76/74; 60/40 100/100/100/100/100; 70/30 100/100/100/100/100; 45/45/10 100/100/100/100; 140/-40 100/100/100/100/100 | 1 %, each case and each look | ok |
| 13 | scatter 10 %: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 8: 0 of 1336, 11: 0 of 3270, 12: 0 of 5894; answered, % by inputs: one culprit 100/100/100/99/100/100; two only together 100/100/100/94/98/99; 55/25/20 88/68/65/52; 60/40 100/100/82/85/84; 70/30 100/100/84/81/63; 45/45/10 99/82/91/87; 140/-40 100/100/96/100/100 | 1 %, each case and each look | ok |
| 13 | scatter 15 %: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 8: 0 of 7, 11: 0 of 4193, 12: 0 of 6300; answered, % by inputs: one culprit 100/99/100/81/90/91; two only together 100/99/100/67/63/42; 55/25/20 57/40/48/40; 60/40 100/100/43/31/15; 70/30 100/99/52/54/54; 45/45/10 98/45/37/20; 140/-40 100/100/62/76/88 | 1 %, each case and each look | ok |
| 13 | scatter 20 %: a false answer, the worst of 35 cases: 0.46 % (3 of 658, under 1.17 % with 95 % sureness: 6 inputs, 55/25/20); by seeds taken: 11: 3 of 5581, 12: 3 of 5803; answered, % by inputs: one culprit 70/69/72/37/44/45; two only together 71/69/73/25/11/2; 55/25/20 42/16/14/8; 60/40 70/71/14/6/2; 70/30 70/66/21/24/26; 45/45/10 66/15/5/1; 140/-40 71/73/26/33/39 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit: a false answer, the worst of 35 cases: 0.10 % (2 of 2000, under 0.31 % with 95 % sureness: 4 inputs, 55/25/20); by seeds taken: 8: 0 of 49, 11: 2 of 5856, 12: 0 of 6210; answered, % by inputs: one culprit 97/94/92/68/70/76; two only together 96/94/92/38/31/20; 55/25/20 64/38/39/27; 60/40 96/92/30/13/5; 70/30 96/92/44/44/50; 45/45/10 92/32/17/8; 140/-40 96/93/53/58/70 | 1 %, each case and each look | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit: a false answer, the worst of 35 cases: 0.15 % (3 of 2000, under 0.39 % with 95 % sureness: 4 inputs, two only together); by seeds taken: 8: 0 of 107, 11: 9 of 10898, 12: 0 of 6225; answered, % by inputs: one culprit 96/92/94/63/71/74; two only together 96/90/93/75/55/26; 55/25/20 68/40/38/27; 60/40 96/92/30/13/6; 70/30 96/92/41/42/48; 45/45/10 93/34/17/8; 140/-40 96/94/54/59/65 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing: a false answer, the worst of 31 cases: 0.00 % (0 of 131, under 2.26 % with 95 % sureness: 14 inputs, 60/40); by seeds taken: 5: 0 of 1, 8: 0 of 14, 11: 0 of 2989, 12: 0 of 6062; answered, % by inputs: one culprit 93/91/90/73/74/74; two only together 92/91/45/31/15; 55/25/20 65/44/39/25; 60/40 90/34/13/3; 70/30 90/46/47/48; 45/45/10 90/41/18/6; 140/-40 91/62/67/70 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input: a false answer, the worst of 35 cases: 0.10 % (2 of 2000, under 0.31 % with 95 % sureness: 4 inputs, 55/25/20); by seeds taken: 5: 0 of 1, 8: 0 of 84, 11: 2 of 5823, 12: 0 of 6175; answered, % by inputs: one culprit 98/93/93/76/74/75; two only together 98/95/93/46/33/18; 55/25/20 65/43/45/28; 60/40 98/93/36/14/5; 70/30 98/93/46/50/47; 45/45/10 93/43/21/8; 140/-40 98/94/62/65/71 | 1 %, each case and each look | ok |
| 13 | scatter that jumps: 3 runs in 10 by 50 %: a false answer, the worst of 35 cases: 0.16 % (1 of 639, under 0.74 % with 95 % sureness: 4 inputs, 55/25/20); by seeds taken: 5: 0 of 13, 8: 0 of 1, 11: 5 of 6688, 12: 0 of 3677; answered, % by inputs: one culprit 33/33/32/43/31/8; two only together 37/33/33/5/2/0; 55/25/20 16/6/9/1; 60/40 36/30/3/2/0; 70/30 36/26/14/17/2; 45/45/10 25/4/1/0; 140/-40 37/35/33/23/5 | 1 %, each case and each look | ok |
| 13 | scatter that jumps: 3 runs in 10 by 60 %: a false answer, the worst of 35 cases: 0.76 % (2 of 262, under 2.38 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 18, 11: 3 of 2646, 12: 1 of 1442; answered, % by inputs: one culprit 7/5/5/9/6/2; two only together 7/5/4/0/0/0; 55/25/20 2/1/1/0; 60/40 7/3/0/0/0; 70/30 7/3/3/2/0; 45/45/10 2/0/0/0; 140/-40 7/5/6/5/1 | 1 %, each case and each look | ok |
| 13 | scatter 5 %, lognormal: a false answer, the worst of 35 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 4 inputs, one culprit); by seeds taken: 5: 1 of 4054, 8: 0 of 5977, 11: 0 of 793, 12: 0 of 1376; answered, % by inputs: one culprit 100/100/100/100/100/100; two only together 100/100/99/100/100/100; 55/25/20 98/90/93/88; 60/40 100/99/100/100/100; 70/30 100/99/100/99/99; 45/45/10 99/100/100/100; 140/-40 100/99/100/100/100 | 1 %, each case and each look | ok |
| 13 | scatter 10 %, lognormal: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 223, 8: 0 of 4298, 11: 0 of 2174, 12: 0 of 3805; answered, % by inputs: one culprit 98/97/96/98/99/99; two only together 97/98/96/96/98/90; 55/25/20 85/62/48/25; 60/40 98/96/94/93/88; 70/30 98/96/86/82/70; 45/45/10 95/95/96/89; 140/-40 98/96/98/99/94 | 1 %, each case and each look | ok |
| 13 | scatter 15 %, lognormal: a false answer, the worst of 35 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 6 inputs, 60/40); by seeds taken: 5: 0 of 31, 8: 0 of 1639, 11: 1 of 5072, 12: 2 of 8858; answered, % by inputs: one culprit 89/89/84/89/91/88; two only together 89/89/83/81/79/66; 55/25/20 58/47/41/24; 60/40 89/83/67/62/53; 70/30 89/82/62/52/32; 45/45/10 84/68/70/57; 140/-40 89/84/88/91/85 | 1 %, each case and each look | ok |
| 13 | scatter 20 %, lognormal: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 11, 8: 0 of 280, 11: 0 of 4050, 12: 0 of 6159; answered, % by inputs: one culprit 70/64/66/71/74/71; two only together 71/62/64/52/43/28; 55/25/20 38/29/31/22; 60/40 71/62/39/25/15; 70/30 71/60/38/38/30; 45/45/10 62/39/31/19; 140/-40 71/66/67/74/68 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit, lognormal: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 91, 8: 0 of 1891, 11: 0 of 3189, 12: 0 of 5329; answered, % by inputs: one culprit 94/86/90/89/88/88; two only together 93/85/88/75/74/73; 55/25/20 61/37/33/23; 60/40 93/88/67/58/54; 70/30 93/88/55/45/33; 45/45/10 87/69/64/58; 140/-40 93/90/83/88/86 | 1 %, each case and each look | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit, lognormal: a false answer, the worst of 35 cases: 0.20 % (4 of 2000, under 0.46 % with 95 % sureness: 4 inputs, 55/25/20); by seeds taken: 5: 0 of 160, 8: 0 of 2957, 11: 4 of 4703, 12: 5 of 9480; answered, % by inputs: one culprit 85/85/81/90/89/91; two only together 85/85/79/83/80/70; 55/25/20 55/45/44/35; 60/40 85/78/59/58/49; 70/30 85/78/58/55/47; 45/45/10 78/60/62/52; 140/-40 85/80/88/89/89 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing, lognormal: a false answer, the worst of 11 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 25, 8: 0 of 575, 11: 0 of 1151, 12: 0 of 1549; answered, % by inputs: one culprit 91/85/85/85/87/85; two only together 85/84/75/70/65 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input, lognormal: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 51, 8: 0 of 802, 11: 0 of 1260, 12: 0 of 1487; answered, % by inputs: one culprit 96/90/87/89/89/87; two only together 95/90/87/76/73/68 | 1 %, each case and each look | ok |
| 13 | scatter 5 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 289, 8: 0 of 3264, 11: 0 of 1, 12: 0 of 46; answered, % by inputs: one culprit 100/100/100/100/100/100; two only together 100/100/100/100/100/100 | 1 %, each case and each look | ok |
| 13 | scatter 10 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 1, 8: 0 of 663, 11: 0 of 1333, 12: 0 of 1603; answered, % by inputs: one culprit 100/100/100/99/100/100; two only together 100/100/100/94/98/99 | 1 %, each case and each look | ok |
| 13 | scatter 15 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 8: 0 of 3, 11: 0 of 1797, 12: 0 of 1800; answered, % by inputs: one culprit 99/98/99/79/87/92; two only together 99/98/100/65/61/45 | 1 %, each case and each look | ok |
| 13 | scatter 20 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 107, under 2.76 % with 95 % sureness: 14 inputs, two only together); by seeds taken: 11: 0 of 1800, 12: 0 of 1607; answered, % by inputs: one culprit 72/68/70/37/43/48; two only together 72/68/71/27/12/3 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.10 % (2 of 2000, under 0.31 % with 95 % sureness: 3 inputs, two only together); by seeds taken: 8: 0 of 34, 11: 2 of 3466, 12: 0 of 1800; answered, % by inputs: one culprit 96/93/94/68/71/76; two only together 95/93/94/40/31/20 | 1 %, each case and each look | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.25 % (5 of 2000, under 0.52 % with 95 % sureness: 3 inputs, two only together); by seeds taken: 5: 0 of 2, 8: 0 of 53, 11: 6 of 5150, 12: 0 of 1795; answered, % by inputs: one culprit 95/94/94/68/70/77; two only together 95/93/94/71/52/28 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing, the seeds of A and B differ: a false answer, the worst of 11 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 8: 0 of 19, 11: 0 of 1486, 12: 0 of 1795; answered, % by inputs: one culprit 92/91/92/71/74/76; two only together 93/92/46/34/16 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 3 inputs, two only together); by seeds taken: 8: 0 of 86, 11: 1 of 3418, 12: 0 of 1796; answered, % by inputs: one culprit 98/93/95/73/77/76; two only together 98/95/95/48/34/19 | 1 %, each case and each look | ok |
| 13 | scatter that jumps: 3 runs in 10 by 50 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 17, under 16.16 % with 95 % sureness: 14 inputs, two only together); by seeds taken: 5: 0 of 1, 8: 0 of 1, 11: 0 of 1798, 12: 0 of 1242; answered, % by inputs: one culprit 33/32/31/43/35/8; two only together 36/31/32/5/3/0 | 1 %, each case and each look | ok |
| 13 | scatter that jumps: 3 runs in 10 by 60 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.37 % (1 of 273, under 1.73 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 16, 11: 1 of 1272, 12: 0 of 658; answered, % by inputs: one culprit 7/5/5/10/7/2; two only together 7/4/4/0/0/0 | 1 %, each case and each look | ok |
| 13 | scatter 5 %, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 4 inputs, one culprit); by seeds taken: 5: 1 of 2034, 8: 0 of 2941, 11: 0 of 227, 12: 0 of 98; answered, % by inputs: one culprit 100/100/100/100/100/100; two only together 100/100/99/100/100/100 | 1 %, each case and each look | ok |
| 13 | scatter 10 %, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 119, 8: 0 of 1756, 11: 0 of 840, 12: 0 of 885; answered, % by inputs: one culprit 97/98/97/98/99/98; two only together 97/98/96/96/98/90 | 1 %, each case and each look | ok |
| 13 | scatter 15 %, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 12, 8: 0 of 508, 11: 0 of 1489, 12: 0 of 1591; answered, % by inputs: one culprit 89/86/84/90/93/88; two only together 90/87/82/81/79/63 | 1 %, each case and each look | ok |
| 13 | scatter 20 %, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 4, 8: 0 of 129, 11: 0 of 1714, 12: 0 of 1753; answered, % by inputs: one culprit 69/62/67/71/74/69; two only together 70/62/65/54/46/28 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 45, 8: 0 of 719, 11: 0 of 1349, 12: 0 of 1487; answered, % by inputs: one culprit 92/85/88/88/88/87; two only together 91/84/86/73/74/71 | 1 %, each case and each look | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 86, 8: 0 of 941, 11: 0 of 1183, 12: 0 of 1390; answered, % by inputs: one culprit 85/85/82/89/91/91; two only together 85/83/80/83/80/70 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing, lognormal, the seeds of A and B differ: a false answer, the worst of 11 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 22, 8: 0 of 545, 11: 0 of 1173, 12: 0 of 1560; answered, % by inputs: one culprit 90/84/84/86/87/84; two only together 84/84/75/71/64 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 49, 8: 0 of 750, 11: 0 of 1313, 12: 0 of 1488; answered, % by inputs: one culprit 94/87/88/90/87/85; two only together 94/89/88/76/73/66 | 1 %, each case and each look | ok |

Row 13, cases nothing was tuned on (commit c28f430; run once: 3, 5, 8 and 12 inputs; one culprit, either is enough, 50/50, 65/35, 52/16/16/16, 40/30/30, 135/-35; other seeds): scatter 7, 12, 17 %, uneven 4 / 25 % and 15 / 3 %, 12 % lognormal, 12 % with other seeds in A and B, jumps of 4 runs in 10 by 40 %: 51 false of 118,178 answers, the worst case 0.43 % (1 of 230), no case and no look over 1 %. **Jumps of 2 runs in 10 by 70 %: over the limit** in 6 of 27 cases (14 of 2,852 answers, 0.49 %, together; the cases with one input at -35 %: 1.0 to 2.2 %); 0 to 11 % of its searches get an answer. In docs/limitations.md.
