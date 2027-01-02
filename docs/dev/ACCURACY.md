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
| 13 | *Which input did it*: one culprit of 14; two only together | a program with a known answer | no noise: 100 %. Noise 5 % of the gap, 3 seeds: right 95 %, else *cannot tell* - a wrong name at most 1 %. **The wider case (set 2026-12-31, before a run of it):** 2, 3, 4, 9 and 14 inputs; scatter 5, 10, 20 % of the gap, and uneven: 2 % at one end and 20 % at the other; the seeds of A and B the same, and different; gaussian and lognormal noise; one culprit, and two only together. In EVERY case at most 1 % of the answers given are false: an input (or chance) named that did nothing, or a sentence that is not true (*no single input explains it*, *only together with others* where one did it; *it did it* where it took two). **Wider still (set 2026-12-31, before a run of it):** also the effects 55/25/20, 60/40, 70/30, 45/45/10 and 140/-40 (one works the other way), 6 inputs, a scatter of 15 %, and one that jumps (3 runs in 10, by 50 and by 60 % of the difference). False too: *no single input* where one made half or more; an input that is not named made more (by over 10 % of the difference) than one that is; one that works the other way (over 30 %) is not said; something is *not explained* where all of it is. The 1 % holds in EVERY case, and also for the answers given at EACH look (after how many seeds). Each case is searched to 300 answers (none false: under 1 % with 95 % sureness), one with a false answer on to 2,000, at most 4,000 searches; the exact upper bound is said; a look with under 100 answers in its case is judged with the other cases of its line. **And (set 2026-12-31, before a run of it):** no scatter at all: every shape, with none, one and two of its mixtures giving no result: no false answer. Shapes that are partly together and partly by themselves (70 % together and 30 by itself; 20 and 20 and 40 more together, and 20 by itself; either of two; one, or two together), scatter 5 to 20 %, and 1 run in 10 and 3 in 10 that give nothing (scatter 5 and 15 %): the same 1 %. False too: *only together* of an input that made 20 % or more by itself; *together* of one that only adds; *by itself* of one that depends on others; one that made a quarter by itself left out; more hidden than the line says. *Cannot tell* is no false answer. **And (set 2026-12-31, before a run of it):** *enough* is said only of an input that made at least 90 % of the difference by itself (beside a scatter: truly 80 %); two more shapes (75 % each and 100 both; 60 % each and 80 both, and 20 by itself); *did it* of several is false of one that made it only with others; an input tried from one side only is not named beside another that was not tried from both. With no scatter and 2, 3 and 4 inputs, each tried from both sides, from A's, from B's or not at all: the sentence is true in EVERY shape that fits what was seen, whoever plays which part, and the words of both languages never fail. The share answered is told, not judged. **A third class, *partly known*, was added after a first run** (2026-12-31): *p0 and p1 matter; how much they depend on each other, and whether others matter too, is not known* is not an answer, is not in the share answered, and has a share of its own; counted as answers under the limit above, these were false in 1277 of 2728 (scatter 15 %, 75 each and 100 both). It is judged by itself, 1 % in each case and at each look: whoever it names made something, and nobody it does not name made more than one it names. With no scatter the words themselves are read, sentence by sentence, also those of a *cannot tell*: every name and percent is true of every shape that fits |
| 14 | *Where else*: 50 shapes planted in a wandering signal of 20 M samples, at the default strictness | planted | found 85 %; false at most 5; under 5 s a signal |
| 15 | Units converted, angles, quaternion to angles | the definition | relative 1e-9; angle 1e-6 degree |
| 16 | *Why did this jump here?*: about the signal asked, and no other | made-up recordings with a known answer: 5, 20, 60 signals; 10-400 Hz mixed; noise 0, 5, 10, 20 % of the jump; steps and ramps to 1 s; the predecessor 0.05-0.8 s before; a louder unrelated jump beside it; 1, 2, 3, 7 jumps; every case of part 2; 300 answers a case, one with a false answer 2,000 | **False at most 1 % in every case:** another signal answered for; "no jump" where there is one of 8 noises or more, or a jump where there is none (also over north); "before" of what came after; "every time" or "more often than chance" of what is unrelated (also in steady cycles and shared manoeuvres); what is made of S as a candidate. **Found:** the time of a step within one sample (noise to 10 %); the true predecessor named, first or together with others, 95 % when it is before by more than the times are known, noise to 10 %; "more often than chance" 85 % at 3 jumps and 99 % at 7 (30 candidates, 5 extra changes). *Cannot tell* is no false answer; its share is told. With one jump no word of strength at all: none. Under 2 s for 60 signals of 1 M samples. **Wider (set 2027-01-01, before the mend):** event logs and bursts, *Row 16, the wider case*, below |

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

Since the second reading (2026-12-31) a change of level that stayed opens the line as a note, with no finding. In the seven families that hold such a change that note is true and not counted as false; in the nine others it is.

Not in it, because it cannot be told from the values alone (said before the run; none of it is judged):

- A fault within the first or last 5 % of the recording: the ends are not looked at (the line says so).
- What is away for more than a fifth of the recording in all, or 12 times in fewer than 1200 samples: that is how the signal works.
- A few equal rectangular pulses (a duty cycle of 3 - 12): the very picture of a fault that came 3 or 12 times. They are said, as pulses, with how many.
- A fault nearer than 3 % of the recording to a level change of the same signal, and a level that comes back to one it had: the first is part of the change, the second is what is looked for.
- A wave of fewer than 50 samples a cycle under the fault. A fault on a signal of a few whole-number values: read as a state (the line says so).
- Noise with heavy tails (Student t, 5 degrees): told, not judged.

### Row 16, the wider case

**How row 16 came to pass, said plainly.** It passed on its **fourth** scored run, not on its first. After the builder's own worlds alone (commit 6b350db30) the reviewer's worlds were added, and that was scored on four sets of seeds: from 100,000 it missed five limits, from 200,000 none, from 300,000 one, from 400,000 none; the work was changed between each two, and every run stands below as it was measured. So "no limit missed" is the last of four throws and not one throw. Two things stood at the limit with no margin: over all the runs and the reviewer's own, *more often than chance* was false in 88 of 10,000 manoeuvres of 1 s, and a smoothed copy was taken for a signal that moved before in 70 of 10,000. The judge also let a soft beginning pass by a tenth of the rise, without saying how often. What follows was set after that.

Written 2027-01-01, after the second reading of the work (by another than its builder) and before any mend it asked for. The limit stays 1 % in every kind.

- **Event logs** (a mode, an error code: one entry for each change, nothing between). One written in the very sample in which the signal first differs is *with* it, or cannot be told: *before* or *after* is false, and so in the other direction, asked about the log itself. Written at the sample, a part of a sample before it, or some microseconds after it. An entry with no jump near that is not counted (*never without one*) is false. Asked about the log: any of its changes, from its second entry on, has an answer (95 % right).
- **Bursts:** nothing to do with the jump, but busy in the same stretches of 1, 1.5, 2 and 3 s, up to 2, 3, 5, 10 and 20 changes in each, 10 or 30 of them, as steps and as on and off; and with 14 signals beside them that never move (added the same day, before the mend of bursts was run on it); and with only 3 beside them (added after the first mend was tuned: up to 6 % false there, and mended too, before the scored run). *More often than chance* is false.
- **The judge is stricter:** a soft beginning that noise hides was let pass up to a tenth of the rise (6 s of a climb of 60 s). Now to a tenth and never over 0.25 s: a quarter of the shortest time that is ever looked back (1 s), for a longer miss can put what came before on the wrong side. The rate with no allowance, as the judge was first written, stands beside each.
- **The shipped recordings:** 12 questions more about event logs (`backend/tests/test_why_here_real.py`), their answers read from the raw values.
- **The seeds:** tuned from 8,000,000; scored once, from 9,000,000. A kind that misses there stays a miss.

### Row 16, when did it begin

Written 2027-01-01, before the mend, after the trial of the picture (*the spread*) found an order where the data has none. **Ten worlds more**, each false at most 1 %: signals worked out of each other in one step of one loop, smooth starts at one moment,
a copy with a slow error, one still settling, a central difference beside its source, a leap and its way back, a burst, a phase and the ramp it starts, the tick of a last digit, all that begins with the recording.
With them what must still be found, and how much *cannot tell* may grow. The worlds, what is false in each, today's numbers and the limits, as they will be judged: [`reviews/2_0/why_times_adi.md`](reviews/2_0/why_times_adi.md).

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

### 2026-12-31, commit 18c383811, 4 cores, 17 GB, Linux x86_64, Python 3.13.18, load 6.1 at the start, rows 13

| Row | Measured | Limit | |
|---|---|---|---|
| 13 | no noise: the culprits named, nobody else: 2 of 2 | all | ok |
| 13 | noise 5% of the difference: a wrong name, of the answers given: 0.00 % (0 of 2000; 0 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 5% of the difference: right, else cannot tell: 100.0 % (right 2000, cannot tell 0) | 95 % | ok |
| 13 | noise 10% of the difference: a wrong name, of the answers given: 0.00 % (0 of 1979; 21 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 15% of the difference: a wrong name, of the answers given: 0.00 % (0 of 1411; 589 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 20% of the difference: a wrong name, of the answers given: 0.00 % (0 of 553; 1447 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 5% of the difference, 1 run in 20 ten times as far off: a wrong name, of the answers given: 0.00 % (0 of 1788; 212 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 10% of the difference, 1 run in 20 ten times as far off: a wrong name, of the answers given: 0.00 % (0 of 660; 1340 of 2000 cannot tell) | 1 % | ok |
| 13 | no scatter: every shape, none, one and two of its mixtures missing: false answers: 0 of 3250 (226 of 3476 cannot tell) | none | ok |
| 13 | scatter 5 %: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 508, 8: 0 of 7985, 11: 0 of 529, 12: 0 of 1478; answered, % by inputs: one culprit 100/100/100/100/100/100; two only together 100/100/100/100/100/100; 55/25/20 100/83/76/74; 60/40 100/100/100/100/100; 70/30 100/100/100/100/100; 45/45/10 100/100/100/100; 140/-40 100/100/100/100/100 | 1 %, each case and each look | ok |
| 13 | scatter 10 %: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 8: 0 of 1336, 11: 0 of 3270, 12: 0 of 5894; answered, % by inputs: one culprit 100/100/100/99/100/100; two only together 100/100/100/94/98/99; 55/25/20 88/68/65/52; 60/40 100/100/82/85/84; 70/30 100/100/84/81/63; 45/45/10 99/82/91/87; 140/-40 100/100/96/100/100 | 1 %, each case and each look | ok |
| 13 | scatter 15 %: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 8: 0 of 7, 11: 0 of 4193, 12: 0 of 6300; answered, % by inputs: one culprit 100/99/100/81/90/91; two only together 100/99/100/67/63/42; 55/25/20 57/40/48/40; 60/40 100/100/43/31/15; 70/30 100/99/52/54/54; 45/45/10 98/45/37/20; 140/-40 100/100/62/76/88 | 1 %, each case and each look | ok |
| 13 | scatter 20 %: a false answer, the worst of 35 cases: 0.46 % (3 of 657, under 1.18 % with 95 % sureness: 6 inputs, 55/25/20); by seeds taken: 11: 3 of 5576, 12: 3 of 5802; answered, % by inputs: one culprit 70/69/72/37/44/45; two only together 71/69/73/25/11/2; 55/25/20 42/16/14/8; 60/40 70/71/14/6/2; 70/30 70/66/21/24/26; 45/45/10 66/15/5/1; 140/-40 71/73/26/33/39 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit: a false answer, the worst of 35 cases: 0.10 % (2 of 2000, under 0.31 % with 95 % sureness: 4 inputs, 55/25/20); by seeds taken: 8: 0 of 49, 11: 2 of 5856, 12: 0 of 6210; answered, % by inputs: one culprit 97/94/92/68/70/76; two only together 96/94/92/38/31/20; 55/25/20 64/38/39/27; 60/40 96/92/30/13/5; 70/30 96/92/44/44/50; 45/45/10 92/32/17/8; 140/-40 96/93/53/58/70 | 1 %, each case and each look | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit: a false answer, the worst of 35 cases: 0.15 % (3 of 2000, under 0.39 % with 95 % sureness: 4 inputs, two only together); by seeds taken: 8: 0 of 107, 11: 9 of 10898, 12: 0 of 6225; answered, % by inputs: one culprit 96/92/94/63/71/74; two only together 96/90/93/75/55/26; 55/25/20 68/40/38/27; 60/40 96/92/30/13/6; 70/30 96/92/41/42/48; 45/45/10 93/34/17/8; 140/-40 96/94/54/59/65 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing: a false answer, the worst of 31 cases: 0.00 % (0 of 131, under 2.26 % with 95 % sureness: 14 inputs, 60/40); by seeds taken: 5: 0 of 1, 8: 0 of 14, 11: 0 of 2989, 12: 0 of 6062; answered, % by inputs: one culprit 93/91/90/73/74/74; two only together 92/91/45/31/15; 55/25/20 65/44/39/25; 60/40 90/34/13/3; 70/30 90/46/47/48; 45/45/10 90/41/18/6; 140/-40 91/62/67/70 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input: a false answer, the worst of 35 cases: 0.10 % (2 of 2000, under 0.31 % with 95 % sureness: 4 inputs, 55/25/20); by seeds taken: 5: 0 of 1, 8: 0 of 84, 11: 2 of 5823, 12: 0 of 6175; answered, % by inputs: one culprit 98/93/93/76/74/75; two only together 98/95/93/46/33/18; 55/25/20 65/43/45/28; 60/40 98/93/36/14/5; 70/30 98/93/46/50/47; 45/45/10 93/43/21/8; 140/-40 98/94/62/65/71 | 1 %, each case and each look | ok |
| 13 | scatter that jumps: 3 runs in 10 by 50 %: a false answer, the worst of 35 cases: 0.16 % (1 of 634, under 0.75 % with 95 % sureness: 4 inputs, 55/25/20); by seeds taken: 5: 0 of 13, 8: 0 of 1, 11: 5 of 6683, 12: 0 of 3676; answered, % by inputs: one culprit 33/33/32/43/31/8; two only together 37/33/33/5/2/0; 55/25/20 16/6/9/1; 60/40 36/30/3/2/0; 70/30 36/26/14/17/2; 45/45/10 25/4/1/0; 140/-40 37/35/33/23/5 | 1 %, each case and each look | ok |
| 13 | scatter that jumps: 3 runs in 10 by 60 %: a false answer, the worst of 35 cases: 0.76 % (2 of 262, under 2.38 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 18, 11: 3 of 2646, 12: 1 of 1438; answered, % by inputs: one culprit 7/5/5/9/6/2; two only together 7/5/4/0/0/0; 55/25/20 2/1/1/0; 60/40 7/3/0/0/0; 70/30 7/3/3/2/0; 45/45/10 2/0/0/0; 140/-40 7/5/6/5/1 | 1 %, each case and each look | ok |
| 13 | scatter 5 %, lognormal: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 3412, 8: 0 of 5031, 11: 0 of 681, 12: 0 of 1376; answered, % by inputs: one culprit 100/100/99/100/100/100; two only together 100/100/99/100/100/100; 55/25/20 98/90/93/88; 60/40 100/99/100/100/100; 70/30 100/99/100/99/99; 45/45/10 99/100/100/100; 140/-40 100/99/100/100/100 | 1 %, each case and each look | ok |
| 13 | scatter 10 %, lognormal: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 223, 8: 0 of 4298, 11: 0 of 2174, 12: 0 of 3805; answered, % by inputs: one culprit 98/97/96/98/99/99; two only together 97/98/96/96/98/90; 55/25/20 85/62/48/25; 60/40 98/96/94/93/88; 70/30 98/96/86/82/70; 45/45/10 95/95/96/89; 140/-40 98/96/98/99/94 | 1 %, each case and each look | ok |
| 13 | scatter 15 %, lognormal: a false answer, the worst of 35 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 6 inputs, 60/40); by seeds taken: 5: 0 of 31, 8: 0 of 1639, 11: 1 of 5072, 12: 2 of 8858; answered, % by inputs: one culprit 89/89/84/89/91/88; two only together 89/89/83/81/79/66; 55/25/20 58/47/41/24; 60/40 89/83/67/62/53; 70/30 89/82/62/52/32; 45/45/10 84/68/70/57; 140/-40 89/84/88/91/85 | 1 %, each case and each look | ok |
| 13 | scatter 20 %, lognormal: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 11, 8: 0 of 279, 11: 0 of 4051, 12: 0 of 6159; answered, % by inputs: one culprit 70/64/66/71/74/71; two only together 71/62/64/52/43/28; 55/25/20 38/29/31/22; 60/40 71/62/39/25/15; 70/30 71/60/38/38/30; 45/45/10 62/39/31/19; 140/-40 71/66/67/74/68 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit, lognormal: a false answer, the worst of 35 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 6 inputs, two only together); by seeds taken: 5: 0 of 93, 8: 0 of 2149, 11: 0 of 3190, 12: 1 of 6768; answered, % by inputs: one culprit 94/86/90/89/88/88; two only together 93/85/88/77/74/73; 55/25/20 61/37/33/23; 60/40 93/88/67/58/54; 70/30 93/88/55/45/33; 45/45/10 87/69/64/58; 140/-40 93/90/83/88/86 | 1 %, each case and each look | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit, lognormal: a false answer, the worst of 35 cases: 0.20 % (4 of 2000, under 0.46 % with 95 % sureness: 4 inputs, 55/25/20); by seeds taken: 5: 0 of 160, 8: 0 of 2956, 11: 4 of 4703, 12: 5 of 9481; answered, % by inputs: one culprit 85/85/81/90/89/91; two only together 85/85/79/83/80/70; 55/25/20 55/45/44/35; 60/40 85/78/59/58/49; 70/30 85/78/58/55/47; 45/45/10 78/60/62/52; 140/-40 85/80/88/89/89 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing, lognormal: a false answer, the worst of 11 cases: 0.10 % (2 of 2000, under 0.31 % with 95 % sureness: 6 inputs, two only together); by seeds taken: 5: 0 of 25, 8: 0 of 727, 11: 0 of 1154, 12: 2 of 3094; answered, % by inputs: one culprit 91/85/85/85/87/85; two only together 85/84/78/70/64 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input, lognormal: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 51, 8: 0 of 800, 11: 0 of 1260, 12: 0 of 1489; answered, % by inputs: one culprit 96/90/87/89/89/87; two only together 95/90/87/76/73/68 | 1 %, each case and each look | ok |
| 13 | scatter 5 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 289, 8: 0 of 3264, 11: 0 of 1, 12: 0 of 46; answered, % by inputs: one culprit 100/100/100/100/100/100; two only together 100/100/100/100/100/100 | 1 %, each case and each look | ok |
| 13 | scatter 10 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 1, 8: 0 of 663, 11: 0 of 1333, 12: 0 of 1603; answered, % by inputs: one culprit 100/100/100/99/100/100; two only together 100/100/100/94/98/99 | 1 %, each case and each look | ok |
| 13 | scatter 15 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 8: 0 of 3, 11: 0 of 1797, 12: 0 of 1800; answered, % by inputs: one culprit 99/98/99/79/87/92; two only together 99/98/100/65/61/45 | 1 %, each case and each look | ok |
| 13 | scatter 20 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 107, under 2.76 % with 95 % sureness: 14 inputs, two only together); by seeds taken: 11: 0 of 1800, 12: 0 of 1607; answered, % by inputs: one culprit 72/68/70/37/43/48; two only together 72/68/71/27/12/3 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.10 % (2 of 2000, under 0.31 % with 95 % sureness: 3 inputs, two only together); by seeds taken: 8: 0 of 34, 11: 2 of 3466, 12: 0 of 1800; answered, % by inputs: one culprit 96/93/94/68/71/76; two only together 95/93/94/40/31/20 | 1 %, each case and each look | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.25 % (5 of 2000, under 0.52 % with 95 % sureness: 3 inputs, two only together); by seeds taken: 5: 0 of 2, 8: 0 of 53, 11: 6 of 5150, 12: 0 of 1795; answered, % by inputs: one culprit 95/94/94/68/70/77; two only together 95/93/94/71/52/28 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing, the seeds of A and B differ: a false answer, the worst of 11 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 8: 0 of 19, 11: 0 of 1486, 12: 0 of 1795; answered, % by inputs: one culprit 92/91/92/71/74/76; two only together 93/92/46/34/16 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 3 inputs, two only together); by seeds taken: 8: 0 of 86, 11: 1 of 3418, 12: 0 of 1796; answered, % by inputs: one culprit 98/93/95/73/77/76; two only together 98/95/95/48/34/19 | 1 %, each case and each look | ok |
| 13 | scatter that jumps: 3 runs in 10 by 50 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 17, under 16.16 % with 95 % sureness: 14 inputs, two only together); by seeds taken: 5: 0 of 1, 8: 0 of 1, 11: 0 of 1798, 12: 0 of 1241; answered, % by inputs: one culprit 33/32/31/43/35/8; two only together 36/31/32/5/3/0 | 1 %, each case and each look | ok |
| 13 | scatter that jumps: 3 runs in 10 by 60 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.37 % (1 of 273, under 1.73 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 16, 11: 1 of 1272, 12: 0 of 657; answered, % by inputs: one culprit 7/5/5/10/7/2; two only together 7/4/4/0/0/0 | 1 %, each case and each look | ok |
| 13 | scatter 5 %, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 4 inputs, one culprit); by seeds taken: 5: 1 of 2034, 8: 0 of 2941, 11: 0 of 227, 12: 0 of 98; answered, % by inputs: one culprit 100/100/100/100/100/100; two only together 100/100/99/100/100/100 | 1 %, each case and each look | ok |
| 13 | scatter 10 %, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 119, 8: 0 of 1756, 11: 0 of 840, 12: 0 of 885; answered, % by inputs: one culprit 97/98/97/98/99/98; two only together 97/98/96/96/98/90 | 1 %, each case and each look | ok |
| 13 | scatter 15 %, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 6 inputs, two only together); by seeds taken: 5: 0 of 12, 8: 1 of 702, 11: 0 of 1489, 12: 0 of 3097; answered, % by inputs: one culprit 89/86/84/90/93/88; two only together 90/87/82/81/79/63 | 1 %, each case and each look | ok |
| 13 | scatter 20 %, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 4, 8: 0 of 127, 11: 0 of 1715, 12: 0 of 1754; answered, % by inputs: one culprit 69/62/67/71/74/69; two only together 70/62/65/54/46/28 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 6 inputs, two only together); by seeds taken: 5: 0 of 51, 8: 0 of 968, 11: 0 of 1350, 12: 1 of 2931; answered, % by inputs: one culprit 92/85/88/88/88/87; two only together 91/84/86/76/74/71 | 1 %, each case and each look | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 86, 8: 0 of 939, 11: 0 of 1184, 12: 0 of 1391; answered, % by inputs: one culprit 85/85/82/89/91/91; two only together 85/83/80/83/80/70 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing, lognormal, the seeds of A and B differ: a false answer, the worst of 11 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 6 inputs, two only together); by seeds taken: 5: 0 of 22, 8: 0 of 680, 11: 0 of 1176, 12: 1 of 3122; answered, % by inputs: one culprit 90/84/84/86/87/84; two only together 84/83/78/71/64 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 48, 8: 0 of 748, 11: 0 of 1314, 12: 0 of 1490; answered, % by inputs: one culprit 94/87/88/90/87/85; two only together 94/89/88/76/73/66 | 1 %, each case and each look | ok |
| 13 | scatter 5 %, partly together and partly by itself: a false answer, the worst of 17 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 3 inputs, 70 together, 30 by itself); by seeds taken: 5: 0 of 159, 8: 0 of 3244, 11: 0 of 808, 12: 0 of 889; answered, % by inputs: 70 together, 30 by itself 100/100/93/97; 20 and 20, 40 more together, 20 by itself 100/100/74/74; either 100/100/100/100/100; one, or two together 100/100/100/100 | 1 %, each case and each look | ok |
| 13 | scatter 10 %, partly together and partly by itself: a false answer, the worst of 17 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 3 inputs, 70 together, 30 by itself); by seeds taken: 8: 0 of 588, 11: 0 of 2233, 12: 0 of 2279; answered, % by inputs: 70 together, 30 by itself 100/100/37/29; 20 and 20, 40 more together, 20 by itself 99/99/32/33; either 100/100/100/94/99; one, or two together 100/100/99/99 | 1 %, each case and each look | ok |
| 13 | scatter 15 %, partly together and partly by itself: a false answer, the worst of 17 cases: 0.00 % (0 of 25, under 11.29 % with 95 % sureness: 9 inputs, 70 together, 30 by itself); by seeds taken: 8: 0 of 3, 11: 0 of 2697, 12: 0 of 1680; answered, % by inputs: 70 together, 30 by itself 81/86/12/2; 20 and 20, 40 more together, 20 by itself 54/54/11/7; either 100/99/100/67/60; one, or two together 99/100/82/75 | 1 %, each case and each look | ok |
| 13 | scatter 20 %, partly together and partly by itself: a false answer, the worst of 17 cases: 0.54 % (1 of 185, under 2.54 % with 95 % sureness: 4 inputs, 20 and 20, 40 more together, 20 by itself); by seeds taken: 11: 2 of 2525, 12: 0 of 1104; answered, % by inputs: 70 together, 30 by itself 38/34/2/0; 20 and 20, 40 more together, 20 by itself 16/12/2/1; either 71/69/73/24/12; one, or two together 69/72/34/17 | 1 %, each case and each look | ok |
| 13 | scatter 5 %, 10% of the runs give nothing: a false answer, the worst of 28 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 112, 8: 0 of 4621, 11: 0 of 1802, 12: 0 of 1865; answered, % by inputs: one culprit 98/100/99; two only together 98/100/99; 55/25/20 99/78; 60/40 98/100/99; 70/30 98/100/99; 45/45/10 100/99; 140/-40 98/100/99; 70 together, 30 by itself 100/89; 20 and 20, 40 more together, 20 by itself 100/77; either 98/100/99; one, or two together 100/99 | 1 %, each case and each look | ok |
| 13 | scatter 15 %, 10% of the runs give nothing: a false answer, the worst of 28 cases: 0.00 % (0 of 69, under 4.25 % with 95 % sureness: 6 inputs, 20 and 20, 40 more together, 20 by itself); by seeds taken: 8: 0 of 4, 11: 0 of 4986, 12: 0 of 2848; answered, % by inputs: one culprit 74/58/55; two only together 74/59/42; 55/25/20 41/29; 60/40 73/57/27; 70/30 74/58/37; 45/45/10 56/28; 140/-40 74/60/44; 70 together, 30 by itself 30/5; 20 and 20, 40 more together, 20 by itself 13/5; either 74/59/40; one, or two together 57/45 | 1 %, each case and each look | ok |
| 13 | scatter 5 %, 30% of the runs give nothing: a false answer, the worst of 28 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 15, 8: 0 of 724, 11: 0 of 4389, 12: 0 of 3272; answered, % by inputs: one culprit 74/66/58; two only together 75/65/56; 55/25/20 47/38; 60/40 75/65/55; 70/30 75/65/55; 45/45/10 65/55; 140/-40 75/65/56; 70 together, 30 by itself 53/35; 20 and 20, 40 more together, 20 by itself 44/27; either 75/65/56; one, or two together 63/50 | 1 %, each case and each look | ok |
| 13 | scatter 15 %, 30% of the runs give nothing: a false answer, the worst of 28 cases: 0.00 % (0 of 5, under 45.07 % with 95 % sureness: 6 inputs, one, or two together); by seeds taken: 11: 0 of 755, 12: 0 of 88; answered, % by inputs: one culprit 7/1/1; two only together 7/1/1; 55/25/20 1/0; 60/40 7/1/1; 70/30 7/1/1; 45/45/10 1/0; 140/-40 7/1/1; 70 together, 30 by itself 0/0; 20 and 20, 40 more together, 20 by itself 0/0; either 7/1/1; one, or two together 1/0 | 1 %, each case and each look | ok |

### 2026-12-31, commit ba9670176, 4 cores, 17 GB, Linux x86_64, Python 3.13.18, load 8.8 at the start, rows 13

| Row | Measured | Limit | |
|---|---|---|---|
| 13 | no noise: the culprits named, nobody else: 2 of 2 | all | ok |
| 13 | noise 5% of the difference: a wrong name, of the answers given: 0.00 % (0 of 2000; 0 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 5% of the difference: right, else cannot tell: 100.0 % (right 2000, cannot tell 0) | 95 % | ok |
| 13 | noise 10% of the difference: a wrong name, of the answers given: 0.00 % (0 of 1979; 21 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 15% of the difference: a wrong name, of the answers given: 0.00 % (0 of 1411; 589 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 20% of the difference: a wrong name, of the answers given: 0.00 % (0 of 553; 1447 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 5% of the difference, 1 run in 20 ten times as far off: a wrong name, of the answers given: 0.00 % (0 of 1788; 212 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 10% of the difference, 1 run in 20 ten times as far off: a wrong name, of the answers given: 0.00 % (0 of 660; 1340 of 2000 cannot tell) | 1 % | ok |
| 13 | no scatter: every shape, none, one and two of its mixtures missing: false answers: 0 of 2399 (1708 of 4107 cannot tell) | none | ok |
| 13 | no scatter, 2 inputs, each tried from both sides, one or none: a sentence false in a world that fits what was seen, or a crash: 0 of 48 (121 of 169 cannot tell) | none | ok |
| 13 | no scatter, 3 inputs, each tried from both sides, one or none: a sentence false in a world that fits what was seen, or a crash: 0 of 568 (2094 of 2662 cannot tell) | none | ok |
| 13 | no scatter, 4 inputs, each tried from both sides, one or none: a sentence false in a world that fits what was seen, or a crash: 0 of 3528 (22637 of 26165 cannot tell) | none | ok |
| 13 | scatter 5 %: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 508, 8: 0 of 7985, 11: 0 of 529, 12: 0 of 1478; answered, % by inputs: one culprit 100/100/100/100/100/100; two only together 100/100/100/100/100/100; 55/25/20 100/83/76/74; 60/40 100/100/100/100/100; 70/30 100/100/100/100/100; 45/45/10 100/100/100/100; 140/-40 100/100/100/100/100 | 1 %, each case and each look | ok |
| 13 | scatter 10 %: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 8: 0 of 1336, 11: 0 of 3270, 12: 0 of 5894; answered, % by inputs: one culprit 100/100/100/99/100/100; two only together 100/100/100/94/98/99; 55/25/20 88/68/65/52; 60/40 100/100/82/85/84; 70/30 100/100/84/81/63; 45/45/10 99/82/91/87; 140/-40 100/100/96/100/100 | 1 %, each case and each look | ok |
| 13 | scatter 15 %: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 8: 0 of 7, 11: 0 of 4193, 12: 0 of 6300; answered, % by inputs: one culprit 100/99/100/81/90/91; two only together 100/99/100/67/63/42; 55/25/20 57/40/48/40; 60/40 100/100/43/31/15; 70/30 100/99/52/54/54; 45/45/10 98/45/37/20; 140/-40 100/100/62/76/88 | 1 %, each case and each look | ok |
| 13 | scatter 20 %: a false answer, the worst of 35 cases: 0.46 % (3 of 657, under 1.18 % with 95 % sureness: 6 inputs, 55/25/20); by seeds taken: 11: 3 of 5576, 12: 3 of 5802; answered, % by inputs: one culprit 70/69/72/37/44/45; two only together 71/69/73/25/11/2; 55/25/20 42/16/14/8; 60/40 70/71/14/6/2; 70/30 70/66/21/24/26; 45/45/10 66/15/5/1; 140/-40 71/73/26/33/39 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit: a false answer, the worst of 35 cases: 0.10 % (2 of 2000, under 0.31 % with 95 % sureness: 4 inputs, 55/25/20); by seeds taken: 8: 0 of 49, 11: 2 of 5856, 12: 0 of 6210; answered, % by inputs: one culprit 97/94/92/68/70/76; two only together 96/94/92/38/31/20; 55/25/20 64/38/39/27; 60/40 96/92/30/13/5; 70/30 96/92/44/44/50; 45/45/10 92/32/17/8; 140/-40 96/93/53/58/70 | 1 %, each case and each look | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit: a false answer, the worst of 35 cases: 0.15 % (3 of 2000, under 0.39 % with 95 % sureness: 4 inputs, two only together); by seeds taken: 8: 0 of 107, 11: 9 of 10898, 12: 0 of 6225; answered, % by inputs: one culprit 96/92/94/63/71/74; two only together 96/90/93/75/55/26; 55/25/20 68/40/38/27; 60/40 96/92/30/13/6; 70/30 96/92/41/42/48; 45/45/10 93/34/17/8; 140/-40 96/94/54/59/65 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing: a false answer, the worst of 31 cases: 0.00 % (0 of 131, under 2.26 % with 95 % sureness: 14 inputs, 60/40); by seeds taken: 5: 0 of 1, 8: 0 of 14, 11: 0 of 2989, 12: 0 of 6062; answered, % by inputs: one culprit 93/91/90/73/74/74; two only together 92/91/45/31/15; 55/25/20 65/44/39/25; 60/40 90/34/13/3; 70/30 90/46/47/48; 45/45/10 90/41/18/6; 140/-40 91/62/67/70 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input: a false answer, the worst of 35 cases: 0.10 % (2 of 2000, under 0.31 % with 95 % sureness: 4 inputs, 55/25/20); by seeds taken: 5: 0 of 1, 8: 0 of 84, 11: 2 of 5823, 12: 0 of 6175; answered, % by inputs: one culprit 98/93/93/76/74/75; two only together 98/95/93/46/33/18; 55/25/20 65/43/45/28; 60/40 98/93/36/14/5; 70/30 98/93/46/50/47; 45/45/10 93/43/21/8; 140/-40 98/94/62/65/71 | 1 %, each case and each look | ok |
| 13 | scatter that jumps: 3 runs in 10 by 50 %: a false answer, the worst of 35 cases: 0.16 % (1 of 634, under 0.75 % with 95 % sureness: 4 inputs, 55/25/20); by seeds taken: 5: 0 of 13, 8: 0 of 1, 11: 5 of 6683, 12: 0 of 3676; answered, % by inputs: one culprit 33/33/32/43/31/8; two only together 37/33/33/5/2/0; 55/25/20 16/6/9/1; 60/40 36/30/3/2/0; 70/30 36/26/14/17/2; 45/45/10 25/4/1/0; 140/-40 37/35/33/23/5 | 1 %, each case and each look | ok |
| 13 | scatter that jumps: 3 runs in 10 by 60 %: a false answer, the worst of 35 cases: 0.76 % (2 of 262, under 2.38 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 18, 11: 3 of 2646, 12: 1 of 1438; answered, % by inputs: one culprit 7/5/5/9/6/2; two only together 7/5/4/0/0/0; 55/25/20 2/1/1/0; 60/40 7/3/0/0/0; 70/30 7/3/3/2/0; 45/45/10 2/0/0/0; 140/-40 7/5/6/5/1 | 1 %, each case and each look | ok |
| 13 | scatter 5 %, lognormal: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 3412, 8: 0 of 5031, 11: 0 of 681, 12: 0 of 1376; answered, % by inputs: one culprit 100/100/99/100/100/100; two only together 100/100/99/100/100/100; 55/25/20 98/90/93/88; 60/40 100/99/100/100/100; 70/30 100/99/100/99/99; 45/45/10 99/100/100/100; 140/-40 100/99/100/100/100 | 1 %, each case and each look | ok |
| 13 | scatter 10 %, lognormal: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 223, 8: 0 of 4298, 11: 0 of 2174, 12: 0 of 3805; answered, % by inputs: one culprit 98/97/96/98/99/99; two only together 97/98/96/96/98/90; 55/25/20 85/62/48/25; 60/40 98/96/94/93/88; 70/30 98/96/86/82/70; 45/45/10 95/95/96/89; 140/-40 98/96/98/99/94 | 1 %, each case and each look | ok |
| 13 | scatter 15 %, lognormal: a false answer, the worst of 35 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 6 inputs, 60/40); by seeds taken: 5: 0 of 31, 8: 0 of 1639, 11: 1 of 5072, 12: 2 of 8858; answered, % by inputs: one culprit 89/89/84/89/91/88; two only together 89/89/83/81/79/66; 55/25/20 58/47/41/24; 60/40 89/83/67/62/53; 70/30 89/82/62/52/32; 45/45/10 84/68/70/57; 140/-40 89/84/88/91/85 | 1 %, each case and each look | ok |
| 13 | scatter 20 %, lognormal: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 11, 8: 0 of 279, 11: 0 of 4051, 12: 0 of 6159; answered, % by inputs: one culprit 70/64/66/71/74/71; two only together 71/62/64/52/43/28; 55/25/20 38/29/31/22; 60/40 71/62/39/25/15; 70/30 71/60/38/38/30; 45/45/10 62/39/31/19; 140/-40 71/66/67/74/68 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit, lognormal: a false answer, the worst of 35 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 6 inputs, two only together); by seeds taken: 5: 0 of 93, 8: 0 of 2149, 11: 0 of 3190, 12: 1 of 6768; answered, % by inputs: one culprit 94/86/90/89/88/88; two only together 93/85/88/77/74/73; 55/25/20 61/37/33/23; 60/40 93/88/67/58/54; 70/30 93/88/55/45/33; 45/45/10 87/69/64/58; 140/-40 93/90/83/88/86 | 1 %, each case and each look | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit, lognormal: a false answer, the worst of 35 cases: 0.20 % (4 of 2000, under 0.46 % with 95 % sureness: 4 inputs, 55/25/20); by seeds taken: 5: 0 of 160, 8: 0 of 2956, 11: 4 of 4703, 12: 5 of 9481; answered, % by inputs: one culprit 85/85/81/90/89/91; two only together 85/85/79/83/80/70; 55/25/20 55/45/44/35; 60/40 85/78/59/58/49; 70/30 85/78/58/55/47; 45/45/10 78/60/62/52; 140/-40 85/80/88/89/89 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing, lognormal: a false answer, the worst of 11 cases: 0.10 % (2 of 2000, under 0.31 % with 95 % sureness: 6 inputs, two only together); by seeds taken: 5: 0 of 25, 8: 0 of 727, 11: 0 of 1154, 12: 2 of 3094; answered, % by inputs: one culprit 91/85/85/85/87/85; two only together 85/84/78/70/64 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input, lognormal: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 51, 8: 0 of 800, 11: 0 of 1260, 12: 0 of 1489; answered, % by inputs: one culprit 96/90/87/89/89/87; two only together 95/90/87/76/73/68 | 1 %, each case and each look | ok |
| 13 | scatter 5 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 289, 8: 0 of 3264, 11: 0 of 1, 12: 0 of 46; answered, % by inputs: one culprit 100/100/100/100/100/100; two only together 100/100/100/100/100/100 | 1 %, each case and each look | ok |
| 13 | scatter 10 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 1, 8: 0 of 663, 11: 0 of 1333, 12: 0 of 1603; answered, % by inputs: one culprit 100/100/100/99/100/100; two only together 100/100/100/94/98/99 | 1 %, each case and each look | ok |
| 13 | scatter 15 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 8: 0 of 3, 11: 0 of 1797, 12: 0 of 1800; answered, % by inputs: one culprit 99/98/99/79/87/92; two only together 99/98/100/65/61/45 | 1 %, each case and each look | ok |
| 13 | scatter 20 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 107, under 2.76 % with 95 % sureness: 14 inputs, two only together); by seeds taken: 11: 0 of 1800, 12: 0 of 1607; answered, % by inputs: one culprit 72/68/70/37/43/48; two only together 72/68/71/27/12/3 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.10 % (2 of 2000, under 0.31 % with 95 % sureness: 3 inputs, two only together); by seeds taken: 8: 0 of 34, 11: 2 of 3466, 12: 0 of 1800; answered, % by inputs: one culprit 96/93/94/68/71/76; two only together 95/93/94/40/31/20 | 1 %, each case and each look | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.25 % (5 of 2000, under 0.52 % with 95 % sureness: 3 inputs, two only together); by seeds taken: 5: 0 of 2, 8: 0 of 53, 11: 6 of 5150, 12: 0 of 1795; answered, % by inputs: one culprit 95/94/94/68/70/77; two only together 95/93/94/71/52/28 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing, the seeds of A and B differ: a false answer, the worst of 11 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 8: 0 of 19, 11: 0 of 1486, 12: 0 of 1795; answered, % by inputs: one culprit 92/91/92/71/74/76; two only together 93/92/46/34/16 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 3 inputs, two only together); by seeds taken: 8: 0 of 86, 11: 1 of 3418, 12: 0 of 1796; answered, % by inputs: one culprit 98/93/95/73/77/76; two only together 98/95/95/48/34/19 | 1 %, each case and each look | ok |
| 13 | scatter that jumps: 3 runs in 10 by 50 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 17, under 16.16 % with 95 % sureness: 14 inputs, two only together); by seeds taken: 5: 0 of 1, 8: 0 of 1, 11: 0 of 1798, 12: 0 of 1241; answered, % by inputs: one culprit 33/32/31/43/35/8; two only together 36/31/32/5/3/0 | 1 %, each case and each look | ok |
| 13 | scatter that jumps: 3 runs in 10 by 60 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.37 % (1 of 273, under 1.73 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 16, 11: 1 of 1272, 12: 0 of 657; answered, % by inputs: one culprit 7/5/5/10/7/2; two only together 7/4/4/0/0/0 | 1 %, each case and each look | ok |
| 13 | scatter 5 %, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 4 inputs, one culprit); by seeds taken: 5: 1 of 2034, 8: 0 of 2941, 11: 0 of 227, 12: 0 of 98; answered, % by inputs: one culprit 100/100/100/100/100/100; two only together 100/100/99/100/100/100 | 1 %, each case and each look | ok |
| 13 | scatter 10 %, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 119, 8: 0 of 1756, 11: 0 of 840, 12: 0 of 885; answered, % by inputs: one culprit 97/98/97/98/99/98; two only together 97/98/96/96/98/90 | 1 %, each case and each look | ok |
| 13 | scatter 15 %, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 6 inputs, two only together); by seeds taken: 5: 0 of 12, 8: 1 of 702, 11: 0 of 1489, 12: 0 of 3097; answered, % by inputs: one culprit 89/86/84/90/93/88; two only together 90/87/82/81/79/63 | 1 %, each case and each look | ok |
| 13 | scatter 20 %, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 4, 8: 0 of 127, 11: 0 of 1715, 12: 0 of 1754; answered, % by inputs: one culprit 69/62/67/71/74/69; two only together 70/62/65/54/46/28 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 6 inputs, two only together); by seeds taken: 5: 0 of 51, 8: 0 of 968, 11: 0 of 1350, 12: 1 of 2931; answered, % by inputs: one culprit 92/85/88/88/88/87; two only together 91/84/86/76/74/71 | 1 %, each case and each look | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 86, 8: 0 of 939, 11: 0 of 1184, 12: 0 of 1391; answered, % by inputs: one culprit 85/85/82/89/91/91; two only together 85/83/80/83/80/70 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing, lognormal, the seeds of A and B differ: a false answer, the worst of 11 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 6 inputs, two only together); by seeds taken: 5: 0 of 22, 8: 0 of 680, 11: 0 of 1176, 12: 1 of 3122; answered, % by inputs: one culprit 90/84/84/86/87/84; two only together 84/83/78/71/64 | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 48, 8: 0 of 748, 11: 0 of 1314, 12: 0 of 1490; answered, % by inputs: one culprit 94/87/88/90/87/85; two only together 94/89/88/76/73/66 | 1 %, each case and each look | ok |
| 13 | scatter 5 %, partly together and partly by itself: a false answer, the worst of 26 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, 75 each, 100 both); by seeds taken: 5: 0 of 165, 8: 0 of 3327, 11: 0 of 2284, 12: 0 of 2024; answered, % by inputs: 75 each, 100 both 100/100/100/100/100; 60 each, 80 both, 20 by itself 100/100/74/74; 70 together, 30 by itself 100/100/93/97; 20 and 20, 40 more together, 20 by itself 100/100/74/74; either 100/100/100/100/100; one, or two together 100/100/100/100 | 1 %, each case and each look | ok |
| 13 | scatter 10 %, partly together and partly by itself: a false answer, the worst of 26 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, 75 each, 100 both); by seeds taken: 8: 0 of 668, 11: 0 of 3675, 12: 0 of 3457; answered, % by inputs: 75 each, 100 both 100/100/100/93/98; 60 each, 80 both, 20 by itself 99/99/32/36; 70 together, 30 by itself 100/100/37/29; 20 and 20, 40 more together, 20 by itself 99/99/32/33; either 100/100/100/94/99; one, or two together 100/100/99/99 | 1 %, each case and each look | ok |
| 13 | scatter 15 %, partly together and partly by itself: a false answer, the worst of 26 cases: 0.00 % (0 of 25, under 11.29 % with 95 % sureness: 9 inputs, 70 together, 30 by itself); by seeds taken: 8: 0 of 4, 11: 0 of 4196, 12: 0 of 2553; answered, % by inputs: 75 each, 100 both 100/99/100/59/58; 60 each, 80 both, 20 by itself 54/54/11/7; 70 together, 30 by itself 81/86/12/2; 20 and 20, 40 more together, 20 by itself 54/54/11/7; either 100/99/100/67/60; one, or two together 99/100/82/75 | 1 %, each case and each look | ok |
| 13 | scatter 20 %, partly together and partly by itself: a false answer, the worst of 26 cases: 0.54 % (1 of 185, under 2.54 % with 95 % sureness: 4 inputs, 60 each, 80 both, 20 by itself); by seeds taken: 11: 4 of 3850, 12: 0 of 1639; answered, % by inputs: 75 each, 100 both 71/69/73/21/12; 60 each, 80 both, 20 by itself 16/12/3/1; 70 together, 30 by itself 38/34/2/0; 20 and 20, 40 more together, 20 by itself 16/12/2/1; either 71/69/73/24/12; one, or two together 69/72/34/17 | 1 %, each case and each look | ok |
| 13 | scatter 5 %, 10% of the runs give nothing: a false answer, the worst of 33 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 113, 8: 0 of 4675, 11: 0 of 2671, 12: 0 of 2441; answered, % by inputs: one culprit 98/100/99; two only together 98/100/99; 55/25/20 99/78; 60/40 98/100/99; 70/30 98/100/99; 45/45/10 100/99; 140/-40 98/100/99; 70 together, 30 by itself 100/89; 20 and 20, 40 more together, 20 by itself 100/77; either 98/100/99; one, or two together 100/99; 75 each, 100 both 98/100/99; 60 each, 80 both, 20 by itself 100/72 | 1 %, each case and each look | ok |
| 13 | scatter 15 %, 10% of the runs give nothing: a false answer, the worst of 33 cases: 0.00 % (0 of 69, under 4.25 % with 95 % sureness: 6 inputs, 20 and 20, 40 more together, 20 by itself); by seeds taken: 8: 0 of 5, 11: 0 of 5775, 12: 0 of 3218; answered, % by inputs: one culprit 74/58/55; two only together 74/59/42; 55/25/20 41/29; 60/40 73/57/27; 70/30 74/58/37; 45/45/10 56/28; 140/-40 74/60/44; 70 together, 30 by itself 30/5; 20 and 20, 40 more together, 20 by itself 13/5; either 74/59/40; one, or two together 57/45; 75 each, 100 both 74/59/38; 60 each, 80 both, 20 by itself 13/5 | 1 %, each case and each look | ok |
| 13 | scatter 5 %, 30% of the runs give nothing: a false answer, the worst of 33 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 15, 8: 0 of 734, 11: 0 of 5280, 12: 0 of 3871; answered, % by inputs: one culprit 74/66/58; two only together 75/65/56; 55/25/20 47/38; 60/40 75/65/55; 70/30 75/65/55; 45/45/10 65/55; 140/-40 75/65/56; 70 together, 30 by itself 53/35; 20 and 20, 40 more together, 20 by itself 44/27; either 75/65/56; one, or two together 63/50; 75 each, 100 both 75/65/56; 60 each, 80 both, 20 by itself 44/27 | 1 %, each case and each look | ok |
| 13 | scatter 15 %, 30% of the runs give nothing: a false answer, the worst of 33 cases: 0.00 % (0 of 5, under 45.07 % with 95 % sureness: 6 inputs, one, or two together); by seeds taken: 11: 0 of 872, 12: 0 of 95; answered, % by inputs: one culprit 7/1/1; two only together 7/1/1; 55/25/20 1/0; 60/40 7/1/1; 70/30 7/1/1; 45/45/10 1/0; 140/-40 7/1/1; 70 together, 30 by itself 0/0; 20 and 20, 40 more together, 20 by itself 0/0; either 7/1/1; one, or two together 1/0; 75 each, 100 both 7/1/0; 60 each, 80 both, 20 by itself 0/0 | 1 %, each case and each look | ok |

### 2026-12-31, commit 9c2b9eae4, 4 cores, 17 GB, Linux x86_64, Python 3.13.18, load 9.4 at the start, rows 13

| Row | Measured | Limit | |
|---|---|---|---|
| 13 | no noise: the culprits named, nobody else: 2 of 2 | all | ok |
| 13 | noise 5% of the difference: a wrong name, of the answers given: 0.00 % (0 of 2000; 0 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 5% of the difference: right, else cannot tell: 100.0 % (right 2000, cannot tell 0) | 95 % | ok |
| 13 | noise 10% of the difference: a wrong name, of the answers given: 0.00 % (0 of 1979; 21 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 15% of the difference: a wrong name, of the answers given: 0.00 % (0 of 1411; 589 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 20% of the difference: a wrong name, of the answers given: 0.00 % (0 of 553; 1447 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 5% of the difference, 1 run in 20 ten times as far off: a wrong name, of the answers given: 0.00 % (0 of 1788; 212 of 2000 cannot tell) | 1 % | ok |
| 13 | noise 10% of the difference, 1 run in 20 ten times as far off: a wrong name, of the answers given: 0.00 % (0 of 660; 1340 of 2000 cannot tell) | 1 % | ok |
| 13 | no scatter: every shape, none, one and two of its mixtures missing: false answers: 0 of 2611 (1496 of 4107 cannot tell) | none | ok |
| 13 | no scatter, 2 inputs, each tried from both sides, one or none: a sentence false in a world that fits what was seen, or a crash: 0 of 33 (12 answered) | none | ok |
| 13 | no scatter, 3 inputs, each tried from both sides, one or none: a sentence false in a world that fits what was seen, or a crash: 0 of 2662 (751 answered) | none | ok |
| 13 | no scatter, 4 inputs, each tried from both sides, one or none: a sentence false in a world that fits what was seen, or a crash: 0 of 26165 (5848 answered) | none | ok |
| 13 | scatter 5 %: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 508, 8: 0 of 7984, 11: 0 of 529, 12: 0 of 1479; answered, % by inputs: one culprit 100/100/100/100/100/100; two only together 100/100/100/100/100/100; 55/25/20 100/84/76/74; 60/40 100/100/100/100/100; 70/30 100/100/100/100/100; 45/45/10 100/100/100/100; 140/-40 100/100/100/100/100; partly known, % by inputs: none (false: 0 of 2) | 1 %, each case and each look | ok |
| 13 | scatter 10 %: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 8: 0 of 1345, 11: 0 of 3276, 12: 0 of 5879; answered, % by inputs: one culprit 100/100/100/99/100/100; two only together 100/100/100/94/98/99; 55/25/20 75/75/74/62; 60/40 98/98/58/74/79; 70/30 98/99/86/82/63; 45/45/10 98/48/72/79; 140/-40 100/100/96/100/100; partly known, % by inputs: 60/40 2/2/23/10/6; 70/30 2/1/1/1/0; 45/45/10 2/34/17/8 (false: 0 of 539) | 1 %, each case and each look | ok |
| 13 | scatter 15 %: a false answer, the worst of 35 cases: 0.00 % (0 of 264, under 1.13 % with 95 % sureness: 6 inputs, 45/45/10); by seeds taken: 8: 0 of 7, 11: 0 of 4193, 12: 0 of 6264; answered, % by inputs: one culprit 100/99/100/81/90/91; two only together 100/99/100/67/63/42; 55/25/20 69/46/57/51; 60/40 57/41/13/16/11; 70/30 80/67/54/62/68; 45/45/10 40/10/13/10; 140/-40 100/100/62/76/88; partly known, % by inputs: 55/25/20 4/0/0/0; 60/40 43/59/29/15/5; 70/30 20/33/4/0/0; 45/45/10 60/35/23/10 (false: 0 of 4148) | 1 %, each case and each look | ok |
| 13 | scatter 20 %: a false answer, the worst of 35 cases: 0.62 % (1 of 160, under 2.93 % with 95 % sureness: 6 inputs, 60/40); by seeds taken: 11: 0 of 3795, 12: 4 of 5248; answered, % by inputs: one culprit 70/69/72/37/44/45; two only together 70/69/73/25/11/2; 55/25/20 52/19/17/11; 60/40 17/9/4/4/3; 70/30 55/56/23/29/33; 45/45/10 4/1/0/0; 140/-40 71/73/26/33/39; partly known, % by inputs: 55/25/20 1/0/0/0; 60/40 48/57/11/3/0; 70/30 15/15/1/0/0; 45/45/10 59/14/5/1 (false: 0 of 4125) | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit: a false answer, the worst of 35 cases: 0.00 % (0 of 153, under 1.94 % with 95 % sureness: 14 inputs, 45/45/10); by seeds taken: 8: 0 of 59, 11: 0 of 4121, 12: 0 of 5973; answered, % by inputs: one culprit 97/94/92/68/70/76; two only together 96/94/93/38/31/20; 55/25/20 75/43/46/34; 60/40 54/23/10/7/4; 70/30 78/72/47/50/58; 45/45/10 21/8/7/4; 140/-40 96/93/53/58/70; partly known, % by inputs: 55/25/20 1/0/0/0; 60/40 41/67/20/6/2; 70/30 17/20/2/0/0; 45/45/10 70/24/10/5 (false: 0 of 4577) | 1 %, each case and each look | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit: a false answer, the worst of 35 cases: 0.00 % (0 of 170, under 1.75 % with 95 % sureness: 14 inputs, 45/45/10); by seeds taken: 8: 0 of 59, 11: 0 of 4144, 12: 0 of 6041; answered, % by inputs: one culprit 96/92/95/63/72/74; two only together 96/90/95/75/56/26; 55/25/20 74/43/43/33; 60/40 54/26/11/8/4; 70/30 82/71/47/48/56; 45/45/10 23/10/7/4; 140/-40 96/95/54/59/65; partly known, % by inputs: 55/25/20 1/0/0/0; 60/40 42/65/19/6/3; 70/30 13/23/1/0/0; 45/45/10 69/23/10/4 (false: 0 of 4087) | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing: a false answer, the worst of 31 cases: 0.00 % (0 of 95, under 3.10 % with 95 % sureness: 14 inputs, 45/45/10); by seeds taken: 5: 0 of 1, 8: 0 of 14, 11: 0 of 2960, 12: 0 of 5799; answered, % by inputs: one culprit 93/91/90/73/74/74; two only together 92/91/45/31/15; 55/25/20 72/50/45/31; 60/40 23/11/6/3; 70/30 70/53/53/57; 45/45/10 21/9/7/2; 140/-40 91/62/67/70; partly known, % by inputs: 55/25/20 1/0/0/0; 60/40 66/23/6/2; 70/30 22/1/0/0; 45/45/10 69/31/11/4 (false: 0 of 4292) | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input: a false answer, the worst of 35 cases: 0.00 % (0 of 138, under 2.15 % with 95 % sureness: 14 inputs, 60/40); by seeds taken: 5: 0 of 2, 8: 0 of 95, 11: 0 of 4112, 12: 0 of 5945; answered, % by inputs: one culprit 98/93/93/76/74/75; two only together 98/95/94/46/33/18; 55/25/20 76/50/52/34; 60/40 64/32/13/7/3; 70/30 85/73/52/57/57; 45/45/10 31/12/9/4; 140/-40 98/94/62/65/71; partly known, % by inputs: 55/25/20 1/0/0/0; 60/40 34/60/22/7/2; 70/30 13/21/1/0/0; 45/45/10 63/31/12/4 (false: 0 of 3692) | 1 %, each case and each look | ok |
| 13 | scatter that jumps: 3 runs in 10 by 50 %: a false answer, the worst of 35 cases: 0.00 % (0 of 7, under 34.82 % with 95 % sureness: 9 inputs, 45/45/10); by seeds taken: 5: 0 of 6, 8: 0 of 1, 11: 0 of 3671, 12: 0 of 3694; answered, % by inputs: one culprit 32/33/32/43/31/8; two only together 36/33/33/5/2/0; 55/25/20 19/7/12/1; 60/40 8/3/4/2/0; 70/30 30/26/22/24/3; 45/45/10 0/1/0/0; 140/-40 37/35/33/23/5; partly known, % by inputs: two only together 1/0/0/0/0/0; 60/40 25/25/1/0/0; 70/30 6/4/0/0/0; 45/45/10 24/3/1/0 (false: 0 of 3049) | 1 %, each case and each look | ok |
| 13 | scatter that jumps: 3 runs in 10 by 60 %: a false answer, the worst of 35 cases: 0.54 % (1 of 184, under 2.55 % with 95 % sureness: 9 inputs, 140/-40); by seeds taken: 5: 0 of 18, 11: 1 of 2134, 12: 1 of 1616; answered, % by inputs: one culprit 7/6/5/9/6/2; two only together 6/4/4/0/0/0; 55/25/20 2/1/1/0; 60/40 1/0/0/0/0; 70/30 5/3/5/4/1; 45/45/10 0/0/0/0; 140/-40 7/5/6/5/1; partly known, % by inputs: two only together 1/0/0/0/0/0; 60/40 5/3/0/0/0; 70/30 2/1/0/0/0; 45/45/10 2/0/0/0 (false: 0 of 534) | 1 %, each case and each look | ok |
| 13 | scatter 5 %, lognormal: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 3418, 8: 0 of 5032, 11: 0 of 675, 12: 0 of 1375; answered, % by inputs: one culprit 100/100/99/100/100/100; two only together 100/100/99/100/100/100; 55/25/20 98/91/93/88; 60/40 100/98/100/100/100; 70/30 100/99/100/99/99; 45/45/10 98/99/100/100; 140/-40 100/99/100/100/100; partly known, % by inputs: 60/40 0/1/0/0/0; 45/45/10 1/1/0/0 (false: 0 of 8) | 1 %, each case and each look | ok |
| 13 | scatter 10 %, lognormal: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 223, 8: 0 of 4344, 11: 0 of 2149, 12: 0 of 3784; answered, % by inputs: one culprit 98/97/96/98/99/99; two only together 97/98/96/96/98/90; 55/25/20 81/68/52/28; 60/40 94/88/86/92/86; 70/30 95/92/87/83/70; 45/45/10 87/83/95/86; 140/-40 98/96/98/99/94; partly known, % by inputs: 55/25/20 1/0/0/0; 60/40 4/8/7/2/2; 70/30 3/4/1/0/1; 45/45/10 9/12/2/3 (false: 0 of 202) | 1 %, each case and each look | ok |
| 13 | scatter 15 %, lognormal: a false answer, the worst of 35 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 4 inputs, 45/45/10); by seeds taken: 5: 0 of 33, 8: 0 of 1536, 11: 1 of 4918, 12: 0 of 5713; answered, % by inputs: one culprit 89/89/84/89/91/88; two only together 89/89/83/81/79/66; 55/25/20 59/55/54/37; 60/40 71/58/47/53/46; 70/30 80/71/67/57/38; 45/45/10 55/41/53/48; 140/-40 89/84/88/92/85; partly known, % by inputs: 55/25/20 2/0/0/0; 60/40 18/28/19/10/6; 70/30 9/13/3/1/1; 45/45/10 30/29/17/8 (false: 0 of 2021) | 1 %, each case and each look | ok |
| 13 | scatter 20 %, lognormal: a false answer, the worst of 35 cases: 0.06 % (1 of 1709, under 0.28 % with 95 % sureness: 2 inputs, 60/40); by seeds taken: 5: 0 of 17, 8: 2 of 618, 11: 0 of 6829, 12: 0 of 6145; answered, % by inputs: one culprit 70/64/66/71/74/71; two only together 71/62/64/52/43/28; 55/25/20 45/36/44/33; 60/40 43/23/20/18/12; 70/30 59/50/44/49/40; 45/45/10 21/15/18/13; 140/-40 71/66/67/74/68; partly known, % by inputs: 55/25/20 1/0/0/0; 60/40 27/38/19/8/4; 70/30 11/14/3/0/0; 45/45/10 41/25/13/6 (false: 0 of 4029) | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit, lognormal: a false answer, the worst of 35 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 6 inputs, two only together); by seeds taken: 5: 0 of 93, 8: 0 of 2252, 11: 0 of 3099, 12: 1 of 6756; answered, % by inputs: one culprit 94/86/90/89/88/88; two only together 93/85/88/77/74/73; 55/25/20 64/45/44/35; 60/40 75/57/55/53/51; 70/30 88/76/60/50/42; 45/45/10 55/51/56/52; 140/-40 93/90/83/88/86; partly known, % by inputs: 55/25/20 1/0/0/0; 60/40 17/31/12/7/4; 70/30 6/13/1/0/0; 45/45/10 33/17/10/6 (false: 0 of 808) | 1 %, each case and each look | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit, lognormal: a false answer, the worst of 35 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 159, 8: 0 of 2277, 11: 0 of 2932, 12: 0 of 5132; answered, % by inputs: one culprit 85/85/81/90/90/91; two only together 85/85/79/83/80/70; 55/25/20 55/51/53/44; 60/40 75/61/46/50/44; 70/30 80/71/60/60/52; 45/45/10 61/42/50/47; 140/-40 85/80/88/90/89; partly known, % by inputs: 55/25/20 1/0/0/0; 60/40 11/18/14/8/3; 70/30 5/9/2/1/0; 45/45/10 19/18/13/6 (false: 0 of 708) | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing, lognormal: a false answer, the worst of 11 cases: 0.10 % (2 of 2000, under 0.31 % with 95 % sureness: 6 inputs, two only together); by seeds taken: 5: 0 of 25, 8: 0 of 727, 11: 0 of 1154, 12: 2 of 3094; answered, % by inputs: one culprit 91/85/85/85/87/85; two only together 84/84/78/70/65; partly known, % by inputs: none (false: 0 of 0) | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input, lognormal: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 51, 8: 0 of 800, 11: 0 of 1260, 12: 0 of 1489; answered, % by inputs: one culprit 96/90/87/89/89/87; two only together 95/90/87/76/74/68; partly known, % by inputs: none (false: 0 of 0) | 1 %, each case and each look | ok |
| 13 | scatter 5 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 289, 8: 0 of 3264, 11: 0 of 1, 12: 0 of 46; answered, % by inputs: one culprit 100/100/100/100/100/100; two only together 100/100/100/100/100/100; partly known, % by inputs: none (false: 0 of 0) | 1 %, each case and each look | ok |
| 13 | scatter 10 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 1, 8: 0 of 663, 11: 0 of 1333, 12: 0 of 1603; answered, % by inputs: one culprit 100/100/100/99/100/100; two only together 100/100/100/94/98/99; partly known, % by inputs: none (false: 0 of 0) | 1 %, each case and each look | ok |
| 13 | scatter 15 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 8: 0 of 3, 11: 0 of 1797, 12: 0 of 1800; answered, % by inputs: one culprit 99/98/99/79/87/92; two only together 99/98/100/65/61/45; partly known, % by inputs: none (false: 0 of 0) | 1 %, each case and each look | ok |
| 13 | scatter 20 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 107, under 2.76 % with 95 % sureness: 14 inputs, two only together); by seeds taken: 11: 0 of 1800, 12: 0 of 1607; answered, % by inputs: one culprit 72/68/70/37/43/48; two only together 72/68/71/27/12/3; partly known, % by inputs: none (false: 0 of 0) | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 8: 0 of 26, 11: 0 of 1774, 12: 0 of 1800; answered, % by inputs: one culprit 96/93/94/68/71/76; two only together 95/93/94/40/31/20; partly known, % by inputs: none (false: 0 of 0) | 1 %, each case and each look | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 2, 8: 0 of 24, 11: 0 of 1779, 12: 0 of 1795; answered, % by inputs: one culprit 95/93/94/68/70/77; two only together 95/91/94/72/52/28; partly known, % by inputs: none (false: 0 of 0) | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing, the seeds of A and B differ: a false answer, the worst of 11 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 8: 0 of 19, 11: 0 of 1486, 12: 0 of 1795; answered, % by inputs: one culprit 92/91/92/71/74/76; two only together 93/92/46/34/16; partly known, % by inputs: none (false: 0 of 0) | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 8: 0 of 53, 11: 0 of 1751, 12: 0 of 1796; answered, % by inputs: one culprit 98/93/95/73/77/76; two only together 98/94/95/48/34/19; partly known, % by inputs: none (false: 0 of 0) | 1 %, each case and each look | ok |
| 13 | scatter that jumps: 3 runs in 10 by 50 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 17, under 16.16 % with 95 % sureness: 14 inputs, two only together); by seeds taken: 5: 0 of 1, 8: 0 of 1, 11: 0 of 1798, 12: 0 of 1241; answered, % by inputs: one culprit 33/32/31/43/35/8; two only together 35/31/32/5/3/0; partly known, % by inputs: two only together 1/0/0/0/0/0 (false: 0 of 8) | 1 %, each case and each look | ok |
| 13 | scatter that jumps: 3 runs in 10 by 60 %, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 1, under 95.00 % with 95 % sureness: 14 inputs, two only together); by seeds taken: 5: 0 of 16, 11: 0 of 1250, 12: 0 of 658; answered, % by inputs: one culprit 7/5/5/10/7/2; two only together 6/4/4/0/0/0; partly known, % by inputs: none (false: 0 of 20) | 1 %, each case and each look | ok |
| 13 | scatter 5 %, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 4 inputs, one culprit); by seeds taken: 5: 1 of 2034, 8: 0 of 2941, 11: 0 of 227, 12: 0 of 98; answered, % by inputs: one culprit 100/100/100/100/100/100; two only together 100/100/99/100/100/100; partly known, % by inputs: none (false: 0 of 0) | 1 %, each case and each look | ok |
| 13 | scatter 10 %, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 119, 8: 0 of 1756, 11: 0 of 840, 12: 0 of 885; answered, % by inputs: one culprit 97/98/97/98/99/98; two only together 97/98/96/96/98/90; partly known, % by inputs: none (false: 0 of 0) | 1 %, each case and each look | ok |
| 13 | scatter 15 %, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 6 inputs, two only together); by seeds taken: 5: 0 of 12, 8: 1 of 702, 11: 0 of 1489, 12: 0 of 3097; answered, % by inputs: one culprit 89/86/84/90/93/88; two only together 90/87/82/81/79/63; partly known, % by inputs: none (false: 0 of 0) | 1 %, each case and each look | ok |
| 13 | scatter 20 %, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 4, 8: 0 of 127, 11: 0 of 1715, 12: 0 of 1754; answered, % by inputs: one culprit 69/62/67/71/74/70; two only together 70/62/65/54/46/28; partly known, % by inputs: none (false: 0 of 0) | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by a culprit, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 6 inputs, two only together); by seeds taken: 5: 0 of 51, 8: 0 of 968, 11: 0 of 1350, 12: 1 of 2931; answered, % by inputs: one culprit 92/85/88/88/89/87; two only together 91/84/86/76/74/71; partly known, % by inputs: none (false: 0 of 0) | 1 %, each case and each look | ok |
| 13 | scatter 20 % at A, 2 % at B, by a culprit, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 86, 8: 0 of 939, 11: 0 of 1184, 12: 0 of 1391; answered, % by inputs: one culprit 85/85/82/89/91/91; two only together 85/83/80/83/80/70; partly known, % by inputs: none (false: 0 of 0) | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, by an input that did nothing, lognormal, the seeds of A and B differ: a false answer, the worst of 11 cases: 0.05 % (1 of 2000, under 0.24 % with 95 % sureness: 6 inputs, two only together); by seeds taken: 5: 0 of 22, 8: 0 of 680, 11: 0 of 1176, 12: 1 of 3122; answered, % by inputs: one culprit 90/84/84/86/87/84; two only together 84/83/78/71/65; partly known, % by inputs: none (false: 0 of 0) | 1 %, each case and each look | ok |
| 13 | scatter 2 % at A, 20 % at B, a little by every input, lognormal, the seeds of A and B differ: a false answer, the worst of 12 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 48, 8: 0 of 747, 11: 0 of 1314, 12: 0 of 1491; answered, % by inputs: one culprit 94/87/88/90/87/85; two only together 94/89/88/76/73/66; partly known, % by inputs: none (false: 0 of 0) | 1 %, each case and each look | ok |
| 13 | scatter 5 %, partly together and partly by itself: a false answer, the worst of 26 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, 75 each, 100 both); by seeds taken: 5: 0 of 165, 8: 0 of 3334, 11: 0 of 2284, 12: 0 of 2017; answered, % by inputs: 75 each, 100 both 100/100/100/99/100; 60 each, 80 both, 20 by itself 100/100/66/73; 70 together, 30 by itself 100/100/93/97; 20 and 20, 40 more together, 20 by itself 100/100/66/73; either 100/100/100/100/100; one, or two together 100/100/100/100; partly known, % by inputs: 75 each, 100 both 0/0/0/1/0; 60 each, 80 both, 20 by itself 0/0/17/2; 20 and 20, 40 more together, 20 by itself 0/0/17/3 (false: 0 of 175) | 1 %, each case and each look | ok |
| 13 | scatter 10 %, partly together and partly by itself: a false answer, the worst of 26 cases: 0.00 % (0 of 299, under 1.00 % with 95 % sureness: 6 inputs, 60 each, 80 both, 20 by itself); by seeds taken: 8: 0 of 671, 11: 0 of 3680, 12: 0 of 3448; answered, % by inputs: 75 each, 100 both 97/99/100/67/83; 60 each, 80 both, 20 by itself 90/91/20/25; 70 together, 30 by itself 100/100/36/29; 20 and 20, 40 more together, 20 by itself 88/91/20/24; either 100/100/100/94/99; one, or two together 100/100/99/99; partly known, % by inputs: 75 each, 100 both 3/1/0/26/15; 60 each, 80 both, 20 by itself 8/9/15/20; 20 and 20, 40 more together, 20 by itself 10/9/16/19 (false: 0 of 1243) | 1 %, each case and each look | ok |
| 13 | scatter 15 %, partly together and partly by itself: a false answer, the worst of 26 cases: 0.00 % (0 of 25, under 11.29 % with 95 % sureness: 9 inputs, 70 together, 30 by itself); by seeds taken: 8: 0 of 4, 11: 0 of 4066, 12: 0 of 2152; answered, % by inputs: 75 each, 100 both 53/66/66/24/29; 60 each, 80 both, 20 by itself 18/17/4/2; 70 together, 30 by itself 66/71/10/2; 20 and 20, 40 more together, 20 by itself 18/18/3/3; either 100/99/100/67/60; one, or two together 99/100/82/75; partly known, % by inputs: 75 each, 100 both 47/33/34/34/31; 60 each, 80 both, 20 by itself 27/29/8/6; 20 and 20, 40 more together, 20 by itself 27/28/8/6 (false: 0 of 3394) | 1 %, each case and each look | ok |
| 13 | scatter 20 %, partly together and partly by itself: a false answer, the worst of 26 cases: 0.00 % (0 of 1, under 95.00 % with 95 % sureness: 9 inputs, 60 each, 80 both, 20 by itself); by seeds taken: 11: 0 of 2822, 12: 0 of 1172; answered, % by inputs: 75 each, 100 both 14/18/19/5/2; 60 each, 80 both, 20 by itself 2/1/0/0; 70 together, 30 by itself 17/15/1/0; 20 and 20, 40 more together, 20 by itself 2/1/1/0; either 71/69/73/24/12; one, or two together 69/72/34/17; partly known, % by inputs: 75 each, 100 both 53/50/52/16/10; 60 each, 80 both, 20 by itself 7/8/2/1; 70 together, 30 by itself 1/2/0/0; 20 and 20, 40 more together, 20 by itself 8/8/2/1 (false: 0 of 3301) | 1 %, each case and each look | ok |
| 13 | scatter 5 %, 10% of the runs give nothing: a false answer, the worst of 33 cases: 0.00 % (0 of 300, under 0.99 % with 95 % sureness: 2 inputs, one culprit); by seeds taken: 5: 0 of 113, 8: 0 of 4680, 11: 0 of 2672, 12: 0 of 2435; answered, % by inputs: one culprit 98/100/99; two only together 98/100/99; 55/25/20 98/82; 60/40 98/100/99; 70/30 98/100/99; 45/45/10 100/98; 140/-40 98/100/99; 70 together, 30 by itself 100/89; 20 and 20, 40 more together, 20 by itself 99/66; either 98/100/99; one, or two together 100/99; 75 each, 100 both 98/100/98; 60 each, 80 both, 20 by itself 99/62; partly known, % by inputs: 20 and 20, 40 more together, 20 by itself 1/16; 75 each, 100 both 0/0/1; 60 each, 80 both, 20 by itself 1/15 (false: 0 of 153) | 1 %, each case and each look | ok |
| 13 | scatter 15 %, 10% of the runs give nothing: a false answer, the worst of 33 cases: 0.00 % (0 of 8, under 31.23 % with 95 % sureness: 6 inputs, 20 and 20, 40 more together, 20 by itself); by seeds taken: 8: 0 of 6, 11: 0 of 4887, 12: 0 of 2410; answered, % by inputs: one culprit 74/58/55; two only together 74/59/42; 55/25/20 45/31; 60/40 20/7/7; 70/30 56/47/38; 45/45/10 4/3; 140/-40 74/60/44; 70 together, 30 by itself 15/3; 20 and 20, 40 more together, 20 by itself 2/1; either 74/59/40; one, or two together 57/45; 75 each, 100 both 20/17/7; 60 each, 80 both, 20 by itself 2/1; partly known, % by inputs: 60/40 47/47/18; 70/30 16/12/3; 45/45/10 52/25; 20 and 20, 40 more together, 20 by itself 7/4; 75 each, 100 both 50/44/32; 60 each, 80 both, 20 by itself 7/3 (false: 0 of 5247) | 1 %, each case and each look | ok |
| 13 | scatter 5 %, 30% of the runs give nothing: a false answer, the worst of 33 cases: 0.00 % (0 of 219, under 1.36 % with 95 % sureness: 6 inputs, 20 and 20, 40 more together, 20 by itself); by seeds taken: 5: 0 of 15, 8: 0 of 764, 11: 0 of 5253, 12: 0 of 3707; answered, % by inputs: one culprit 74/66/58; two only together 75/65/56; 55/25/20 46/41; 60/40 63/51/41; 70/30 73/62/53; 45/45/10 51/41; 140/-40 75/65/56; 70 together, 30 by itself 51/32; 20 and 20, 40 more together, 20 by itself 31/15; either 75/65/56; one, or two together 63/50; 75 each, 100 both 60/50/37; 60 each, 80 both, 20 by itself 30/15; partly known, % by inputs: 60/40 10/14/14; 70/30 2/3/2; 45/45/10 15/15; 20 and 20, 40 more together, 20 by itself 13/13; 75 each, 100 both 14/16/20; 60 each, 80 both, 20 by itself 14/14 (false: 0 of 1457) | 1 %, each case and each look | ok |
| 13 | scatter 15 %, 30% of the runs give nothing: a false answer, the worst of 33 cases: 0.00 % (0 of 1, under 95.00 % with 95 % sureness: 3 inputs, 75 each, 100 both); by seeds taken: 11: 0 of 651, 12: 0 of 76; answered, % by inputs: one culprit 7/1/1; two only together 7/1/1; 55/25/20 1/0; 60/40 1/0/0; 70/30 6/1/1; 45/45/10 0/0; 140/-40 7/1/1; 70 together, 30 by itself 0/0; 20 and 20, 40 more together, 20 by itself 0/0; either 7/1/1; one, or two together 1/0; 75 each, 100 both 1/0/0; 60 each, 80 both, 20 by itself 0/0; partly known, % by inputs: 60/40 5/1/0; 70/30 1/0/0; 45/45/10 1/0; 75 each, 100 both 5/1/0 (false: 0 of 225) | 1 %, each case and each look | ok |

### 2026-12-31, commit a65a2d575, 4 cores, 17 GB, Linux x86_64, Python 3.13.18, load 12.7 at the start, rows 12

| Row | Measured | Limit | |
|---|---|---|---|
| 12 | planted faults the line says (its first item or the three after): 97.9 % (noise: 100, walk: 99, wave: 98, one sample, once: 96, one sample, 3 times: 98, one sample, 12 times: 100, 1 s, once: 100, 1 s, 3 times: 99, 1 s, 12 times: 92, long, once: 100, long, 3 times: 97, long, 12 times: 98, one sample, beside level changes: 97, 1 s, beside level changes: 95, long, beside level changes: 94, 0.1 s after two commands pulse: 100, 0.1 s before two commands pulse: 99, every column drops out: 100, of 100 each; named first 1762 of 1800) | 95 % | ok |
| 12 | families where main finds more: none | none | ok |
| 12 | quiet recordings it speaks of, the worst family: 0 % (noise: 0, walk: 0, wave: 0, wander: 0, one step: 0, two steps: 0, a step, 3 channels: 0, two steps, 3 channels: 0, start-up with ringing: 0, a swing that ends or begins: 0, level changes: 0, warm-up and drift: 0, press strokes: 0, pump: 0, counters: 0, rounded values: 0, of 100 each) | 1 % of every family | ok |
| 12 | (said, not judged) quiet, student t, 5 degrees: 21 % | - | ok |

The line over the large file on the same commit: 27.9 s, peak memory 1.64 GB (load 10).

After the finder was made quicker (the same counts, every one): rows of 2,000 - 100,000 take 0.02 - 0.4 s of processor a file where they took 0.3 - 1.4, and the line of an ordinary recording what it took on main. tests/test_stands_out.py holds the quick ways against numpy's own.

### 2026-12-31, commit 6b350db30, 4 cores, 17 GB, Linux x86_64, Python 3.13.18, load 17.1 at the start, rows 16

| Row | Measured | Limit | |
|---|---|---|---|
| 16 | steps, a louder one beside it, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, with 1 %, cannotTell 0 % | 1 % | ok |
| 16 | steps, a louder one beside it, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, with 0 %, cannotTell 0 % | 1 % | ok |
| 16 | steps, a louder one beside it, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 2 %, with 1 % | 1 % | ok |
| 16 | steps, a louder one beside it, noise 20%: a false answer: 0.00 % (0 of 300); P was told: before 83 %, cannotTell 17 % | 1 % | ok |
| 16 | steps, alone, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 %, with 1 % | 1 % | ok |
| 16 | steps, alone, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, with 1 %, cannotTell 0 % | 1 % | ok |
| 16 | steps, alone, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, with 1 %, cannotTell 1 % | 1 % | ok |
| 16 | steps, alone, noise 20%: a false answer: 0.00 % (0 of 300); P was told: before 81 %, cannotTell 19 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 %, not listed 0 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 93 %, cannotTell 7 %, with 0 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 77 %, cannotTell 23 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 20%: a false answer: 0.00 % (0 of 300); P was told: cannotTell 50 %, before 49 %, not listed 1 % | 1 % | ok |
| 16 | ramps, alone, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 98 %, with 1 %, cannotTell 1 %, not listed 1 % | 1 % | ok |
| 16 | ramps, alone, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 91 %, cannotTell 9 % | 1 % | ok |
| 16 | ramps, alone, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 79 %, cannotTell 21 % | 1 % | ok |
| 16 | ramps, alone, noise 20%: a false answer: 0.00 % (0 of 300); P was told: before 56 %, cannotTell 42 %, not listed 1 % | 1 % | ok |
| 16 | S-shaped rises, noise 5 %: a false answer: 0.00 % (0 of 300); P was told: before 92 %, cannotTell 8 % | 1 % | ok |
| 16 | S-shaped rises, no noise: a false answer: 0.00 % (0 of 300); P was told: before 99 %, with 1 %, cannotTell 0 %, not listed 0 % | 1 % | ok |
| 16 | exponential rises, noise 5 %: a false answer: 0.00 % (0 of 300); P was told: before 88 %, cannotTell 11 %, with 1 % | 1 % | ok |
| 16 | steps, noise with a heavy tail, 10 %: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 1 %, with 1 % | 1 % | ok |
| 16 | steps, noise that wanders, 10 %: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 2 %, with 1 % | 1 % | ok |
| 16 | a common cause not recorded: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | a common cause not recorded: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P at 5 Hz, 0.05 s before: a false answer: 0.00 % (0 of 300); P was told: cannotTell 78 %, before 22 % | 1 % | ok |
| 16 | P at 5 Hz, 0.05 s before: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | S at 5 Hz, P 0.05 s after it: a false answer: 0.00 % (0 of 300); P was told: cannotTell 74 %, after 26 % | 1 % | ok |
| 16 | S at 5 Hz, P 0.05 s after it: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s before: a false answer: 0.00 % (0 of 300); P was told: cannotTell 97 %, before 3 % | 1 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s before: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s after: a false answer: 0.00 % (0 of 300); P was told: cannotTell 93 %, after 7 % | 1 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s after: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | a drift of 10 s that ends in the jump: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | a drift of 10 s that ends in the jump: the answer the senior wrote: 98.0 % | 95 % | ok |
| 16 | a drift 1.1 s before the jump: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | a drift 1.1 s before the jump: the answer the senior wrote: 95.7 % | 95 % | ok |
| 16 | it came back: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | it came back: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | up and back in 2 samples: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | up and back in 2 samples: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | a state at 2 Hz: a false answer: 0.00 % (0 of 300); P was told: before 58 %, cannotTell 42 % | 1 % | ok |
| 16 | a state at 2 Hz: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P on and off all the time: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P on and off all the time: the answer the senior wrote: 99.3 % | 95 % | ok |
| 16 | over north: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | over north: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P over north: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P over north: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | a gap in all: a false answer: 0.00 % (0 of 300); P was told: cannotTell 100 % | 1 % | ok |
| 16 | a gap in all: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | two files, clocks 0.5 s apart: a false answer: 0.00 % (0 of 300); P was told: cannotTell 100 % | 1 % | ok |
| 16 | two files, clocks 0.5 s apart: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P is S smoothed: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P is S smoothed: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | two that come together: a false answer: 0.00 % (0 of 300); P was told: before 100 %, cannotTell 0 % | 1 % | ok |
| 16 | two that come together: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P 3 s before, a stretch of 1 s: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P 3 s before, a stretch of 1 s: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P 3 s before, a stretch of 5 s: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | P 3 s before, a stretch of 5 s: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | no jump: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | no jump: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | 1 s after the recording begins: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 % | 1 % | ok |
| 16 | 1 s after the recording begins: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | 1 jump, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 % | 1 % | ok |
| 16 | 2 jumps, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 100 %, cannotTell 0 % | 1 % | ok |
| 16 | 3 jumps, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 99 %, with 1 %, cannotTell 0 % | 1 % | ok |
| 16 | 7 jumps, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 100 %, with 0 % | 1 % | ok |
| 16 | 1 jump, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 2 jumps, 30 unrelated, 60 - 300 changes: a false answer: 0.20 % (4 of 2000); P was told: not listed 100 % | 1 % | ok |
| 16 | 3 jumps, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 7 jumps, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 3 jumps, 30 unrelated, 3 - 20 changes: a false answer: 0.15 % (3 of 2000); P was told: not listed 100 % | 1 % | ok |
| 16 | 7 jumps, 30 unrelated, 3 - 20 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 3 jumps, 30 steady cycles: a false answer: 0.10 % (2 of 2000); P was told: not listed 100 % | 1 % | ok |
| 16 | 7 jumps, 30 steady cycles: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | S and 10 others each on its own cycle of one period: a false answer: 0.05 % (1 of 2000); P was told: not listed 100 % | 1 % | ok |
| 16 | shared manoeuvres, 10 others of 3 changes in each: a false answer: 0.40 % (8 of 2000); P was told: not listed 100 % | 1 % | ok |
| 16 | shared manoeuvres, 10 others of 8 changes in each: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | shared manoeuvres, 10 others of 20 changes in each: a false answer: 0.75 % (15 of 2000); P was told: not listed 100 % | 1 % | ok |
| 16 | found: a jump of 5 noises: 99.8 % of 1200 | - (told, no limit was set) | ok |
| 16 | found: more often than chance, 3 jumps: 96.0 % of 300; the worst case 96.0 % of 300 (3 jumps, P before each and 5 times more, 29 unrelated) | 85%, each case | ok |
| 16 | found: more often than chance, 7 jumps: 99.7 % of 300; the worst case 99.7 % of 300 (7 jumps, P before each and 5 times more, 29 unrelated) | 99%, each case | ok |
| 16 | found: the time within one sample: 99.9 % of 22199; the worst case 99.5 % of 1999 (shared manoeuvres, 10 others of 20 changes in each) | 99%, each case | ok |
| 16 | found: the true predecessor: 99.9 % of 6201; the worst case 99.3 % of 288 (ramps, alone, noise 0%) | 95%, each case | ok |
| 16 | found: the true predecessor, S-shaped rises, no noise: 99.7 % of 290 | - (told, no limit was set) | ok |
| 16 | found: the true predecessor, S-shaped rises, noise 5 %: 100.0 % of 212 | - (told, no limit was set) | ok |
| 16 | found: the true predecessor, exponential rises, noise 5 %: 100.0 % of 201 | - (told, no limit was set) | ok |
| 16 | 60 signals of 1 M samples, asked cold: 1.60 s | 2 s | ok |

### 2027-01-01, commit 135b2c788, 4 cores, 17 GB, Linux x86_64, Python 3.13.18, load 13.4 at the start, rows 16

| Row | Measured | Limit | |
|---|---|---|---|
| 16 | the worlds: 87 kinds, scored on the seeds from 100000 (never seen before; under 100000: tuning only) | - | ok |
| 16 | steps, a louder one beside it, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 % | 1 % | ok |
| 16 | steps, a louder one beside it, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 % | 1 % | ok |
| 16 | steps, a louder one beside it, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 97 %, cannotTell 2 %, with 0 % | 1 % | ok |
| 16 | steps, a louder one beside it, noise 20%: a false answer: 0.00 % (0 of 300); P was told: before 85 %, cannotTell 15 % | 1 % | ok |
| 16 | steps, alone, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 %, with 0 % | 1 % | ok |
| 16 | steps, alone, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 100 %, cannotTell 0 % | 1 % | ok |
| 16 | steps, alone, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 97 %, cannotTell 3 %, with 1 % | 1 % | ok |
| 16 | steps, alone, noise 20%: a false answer: 0.00 % (0 of 300); P was told: before 88 %, cannotTell 12 %, not listed 0 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 95 %, not listed 3 %, cannotTell 1 %, with 0 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 85 %, cannotTell 15 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 68 %, cannotTell 32 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 20%: a false answer: 0.00 % (0 of 300); P was told: cannotTell 50 %, before 48 %, not listed 1 % | 1 % | ok |
| 16 | ramps, alone, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 96 %, not listed 2 %, cannotTell 2 % | 1 % | ok |
| 16 | ramps, alone, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 88 %, cannotTell 12 % | 1 % | ok |
| 16 | ramps, alone, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 78 %, cannotTell 22 % | 1 % | ok |
| 16 | ramps, alone, noise 20%: a false answer: 0.00 % (0 of 300); P was told: cannotTell 52 %, before 47 % | 1 % | ok |
| 16 | S-shaped rises, noise 5 %: a false answer: 0.00 % (0 of 300); P was told: before 87 %, cannotTell 13 % | 1 % | ok |
| 16 | S-shaped rises, no noise: a false answer: 0.00 % (0 of 300); P was told: before 97 %, not listed 2 %, cannotTell 1 %, with 0 % | 1 % | ok |
| 16 | exponential rises, noise 5 %: a false answer: 0.00 % (0 of 300); P was told: before 86 %, cannotTell 14 % | 1 % | ok |
| 16 | steps, noise with a heavy tail, 10 %: a false answer: 0.05 % (1 of 2000); P was told: before 98 %, cannotTell 2 %, with 0 % | 1 % | ok |
| 16 | steps, noise that wanders, 10 %: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 2 % | 1 % | ok |
| 16 | a common cause not recorded: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | a common cause not recorded: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P at 5 Hz, 0.05 s before: a false answer: 0.00 % (0 of 300); P was told: cannotTell 76 %, before 24 % | 1 % | ok |
| 16 | P at 5 Hz, 0.05 s before: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | S at 5 Hz, P 0.05 s after it: a false answer: 0.00 % (0 of 300); P was told: cannotTell 78 %, after 22 % | 1 % | ok |
| 16 | S at 5 Hz, P 0.05 s after it: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s before: a false answer: 0.00 % (0 of 300); P was told: cannotTell 91 %, before 9 % | 1 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s before: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s after: a false answer: 0.00 % (0 of 300); P was told: cannotTell 100 % | 1 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s after: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | a drift of 10 s that ends in the jump: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | a drift of 10 s that ends in the jump: the answer the senior wrote: 96.0 % | 95 % | ok |
| 16 | a drift 1.1 s before the jump: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | a drift 1.1 s before the jump: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | it came back: a false answer: 0.00 % (0 of 300); P was told: before 100 %, cannotTell 0 % | 1 % | ok |
| 16 | it came back: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | up and back in 2 samples: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | up and back in 2 samples: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | a state at 2 Hz: a false answer: 0.00 % (0 of 300); P was told: before 60 %, cannotTell 40 % | 1 % | ok |
| 16 | a state at 2 Hz: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P on and off all the time: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P on and off all the time: the answer the senior wrote: 99.7 % | 95 % | ok |
| 16 | over north: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | over north: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P over north: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P over north: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | a gap in all: a false answer: 0.00 % (0 of 300); P was told: cannotTell 100 % | 1 % | ok |
| 16 | a gap in all: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | two files, clocks 0.5 s apart: a false answer: 0.00 % (0 of 300); P was told: cannotTell 100 % | 1 % | ok |
| 16 | two files, clocks 0.5 s apart: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P is S smoothed: a false answer: 1.25 % (25 of 2000); P was told: not listed 99 %, cannotTell 1 %, before 0 % | 1 % | **MISS** |
| 16 | P is S smoothed: the answer the senior wrote: 98.8 % | 95 % | ok |
| 16 | two that come together: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | two that come together: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P 3 s before, a stretch of 1 s: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P 3 s before, a stretch of 1 s: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P 3 s before, a stretch of 5 s: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | P 3 s before, a stretch of 5 s: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | no jump: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | no jump: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | 1 s after the recording begins: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | 1 s after the recording begins: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | S and P begin 1 s before, the others long before: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | S and P begin 1 s before, the others long before: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | 1 jump, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 % | 1 % | ok |
| 16 | 2 jumps, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 99 %, with 0 %, cannotTell 0 % | 1 % | ok |
| 16 | 3 jumps, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 2 % | 1 % | ok |
| 16 | 7 jumps, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 1 %, with 1 % | 1 % | ok |
| 16 | 1 jump, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 2 jumps, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 3 jumps, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 7 jumps, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 3 jumps, 30 unrelated, 3 - 20 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 7 jumps, 30 unrelated, 3 - 20 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 3 jumps, 30 steady cycles: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 7 jumps, 30 steady cycles: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | S and 10 others each on its own cycle of one period: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | shared manoeuvres, 10 others of 3 changes in each: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | shared manoeuvres, 10 others of 8 changes in each: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | shared manoeuvres, 10 others of 20 changes in each: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | a slow process: a false answer: 0.40 % (8 of 2000) | 1 % | ok |
| 16 | exactly still, then a lag, its command in the same sample: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | one side at 1 - 4 Hz: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | a smoothed copy: a false answer: 0.75 % (15 of 2000) | 1 % | ok |
| 16 | a smoothed copy, rounded to one decimal: a false answer: 1.25 % (25 of 2000) | 1 % | **MISS** |
| 16 | four in another file: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | counters: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | a mode that changes with the cause: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | back after 2 s: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | 60 signals, 20 of them together: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | second order: a false answer: 1.75 % (35 of 2000) | 1 % | **MISS** |
| 16 | rounded to whole numbers: a false answer: 0.50 % (10 of 2000) | 1 % | ok |
| 16 | states: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | an uneven clock, holes: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | no jump, but it changes: a false answer: 0.30 % (6 of 2000) | 1 % | ok |
| 16 | on a moving ground: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | two steps close together: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | a chain of lags: a false answer: 0.30 % (6 of 2000) | 1 % | ok |
| 16 | nearly steady cycles: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres of 1 s, to 1 changes, 10 others: a false answer: 0.75 % (15 of 2000) | 1 % | ok |
| 16 | shared manoeuvres of 2 s, to 2 changes, 10 others: a false answer: 0.35 % (7 of 2000) | 1 % | ok |
| 16 | shared manoeuvres of 3 s, to 3 changes, 10 others: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres of 4 s, to 4 changes, 20 others: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres of 5 s, to 3 changes, 20 others: a false answer: 0.15 % (3 of 2000) | 1 % | ok |
| 16 | shared manoeuvres of 10 s, to 20 changes, 10 others: a false answer: 0.15 % (3 of 2000) | 1 % | ok |
| 16 | shared manoeuvres of 20 s, to 15 changes, 20 others: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres of 30 s, to 10 changes, 20 others: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres, most in the middle, 6 s, to 6 changes, 30 others: a false answer: 0.45 % (9 of 2000) | 1 % | ok |
| 16 | found: a jump of 5 noises: 99.4 % of 1200 | - (told, no limit was set) | ok |
| 16 | found: more often than chance, 3 jumps: 94.0 % of 300; the worst case 94.0 % of 300 (3 jumps, P before each and 5 times more, 29 unrelated) | 85%, each case | ok |
| 16 | found: more often than chance, 7 jumps: 98.3 % of 300; the worst case 98.3 % of 300 (7 jumps, P before each and 5 times more, 29 unrelated) | 99%, each case | **MISS** |
| 16 | found: the time within one sample: 100.0 % of 15700; the worst case 100.0 % of 2000 (steps, noise with a heavy tail, 10 %) | 99%, each case | ok |
| 16 | found: the true predecessor: 99.4 % of 7821; the worst case 96.5 % of 288 (ramps, a louder one beside it, noise 0%) | 95%, each case | ok |
| 16 | found: the true predecessor, S-shaped rises, no noise: 98.0 % of 293 | - (told, no limit was set) | ok |
| 16 | found: the true predecessor, S-shaped rises, noise 5 %: 97.5 % of 202 | - (told, no limit was set) | ok |
| 16 | found: the true predecessor, exponential rises, noise 5 %: 100.0 % of 186 | - (told, no limit was set) | ok |
| 16 | 60 signals of 1 M samples, asked cold, the least of three: 2.34 s (3.06, 3.43, 2.34) | 2 s | **MISS** |

What misses, the smallest example:

- row 16, P is S smoothed: a false answer: answer 100019: P is made of S: cannotTell
- row 16, a smoothed copy, rounded to one decimal: a false answer: answer 100057: M is made of S: before
- row 16, second order: a false answer: answer 100046: S truly at -0.023 outside its band (ramp)

### 2027-01-01, commit 19741ea5a, 4 cores, 17 GB, Linux x86_64, Python 3.13.18, load 14.3 at the start, rows 16

| Row | Measured | Limit | |
|---|---|---|---|
| 16 | the worlds: 87 kinds, scored on the seeds from 200000 (never seen before; under 100000: tuning only) | - | ok |
| 16 | steps, a louder one beside it, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | steps, a louder one beside it, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 % | 1 % | ok |
| 16 | steps, a louder one beside it, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 1 %, with 1 % | 1 % | ok |
| 16 | steps, a louder one beside it, noise 20%: a false answer: 0.00 % (0 of 300); P was told: before 89 %, cannotTell 11 % | 1 % | ok |
| 16 | steps, alone, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 % | 1 % | ok |
| 16 | steps, alone, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 %, with 0 % | 1 % | ok |
| 16 | steps, alone, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 97 %, cannotTell 2 %, with 0 % | 1 % | ok |
| 16 | steps, alone, noise 20%: a false answer: 0.00 % (0 of 300); P was told: before 88 %, cannotTell 12 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 97 %, cannotTell 2 %, not listed 1 %, with 0 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 85 %, cannotTell 15 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 75 %, cannotTell 25 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 20%: a false answer: 0.00 % (0 of 300); P was told: before 57 %, cannotTell 42 % | 1 % | ok |
| 16 | ramps, alone, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 1 %, not listed 1 % | 1 % | ok |
| 16 | ramps, alone, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 82 %, cannotTell 18 % | 1 % | ok |
| 16 | ramps, alone, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 73 %, cannotTell 27 % | 1 % | ok |
| 16 | ramps, alone, noise 20%: a false answer: 0.00 % (0 of 300); P was told: before 53 %, cannotTell 46 % | 1 % | ok |
| 16 | S-shaped rises, noise 5 %: a false answer: 0.00 % (0 of 300); P was told: before 85 %, cannotTell 15 % | 1 % | ok |
| 16 | S-shaped rises, no noise: a false answer: 0.00 % (0 of 300); P was told: before 98 %, not listed 1 %, with 1 %, cannotTell 0 % | 1 % | ok |
| 16 | exponential rises, noise 5 %: a false answer: 0.00 % (0 of 300); P was told: before 87 %, cannotTell 13 % | 1 % | ok |
| 16 | steps, noise with a heavy tail, 10 %: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 % | 1 % | ok |
| 16 | steps, noise that wanders, 10 %: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 2 % | 1 % | ok |
| 16 | a common cause not recorded: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | a common cause not recorded: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P at 5 Hz, 0.05 s before: a false answer: 0.00 % (0 of 300); P was told: cannotTell 80 %, before 20 % | 1 % | ok |
| 16 | P at 5 Hz, 0.05 s before: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | S at 5 Hz, P 0.05 s after it: a false answer: 0.00 % (0 of 300); P was told: cannotTell 80 %, after 20 % | 1 % | ok |
| 16 | S at 5 Hz, P 0.05 s after it: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s before: a false answer: 0.00 % (0 of 300); P was told: cannotTell 93 %, before 7 % | 1 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s before: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s after: a false answer: 0.00 % (0 of 300); P was told: cannotTell 100 % | 1 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s after: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | a drift of 10 s that ends in the jump: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | a drift of 10 s that ends in the jump: the answer the senior wrote: 97.3 % | 95 % | ok |
| 16 | a drift 1.1 s before the jump: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | a drift 1.1 s before the jump: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | it came back: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | it came back: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | up and back in 2 samples: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | up and back in 2 samples: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | a state at 2 Hz: a false answer: 0.00 % (0 of 300); P was told: before 58 %, cannotTell 42 % | 1 % | ok |
| 16 | a state at 2 Hz: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P on and off all the time: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P on and off all the time: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | over north: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | over north: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P over north: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P over north: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | a gap in all: a false answer: 0.00 % (0 of 300); P was told: cannotTell 100 % | 1 % | ok |
| 16 | a gap in all: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | two files, clocks 0.5 s apart: a false answer: 0.00 % (0 of 300); P was told: cannotTell 100 % | 1 % | ok |
| 16 | two files, clocks 0.5 s apart: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P is S smoothed: a false answer: 0.55 % (11 of 2000); P was told: not listed 99 %, cannotTell 1 % | 1 % | ok |
| 16 | P is S smoothed: the answer the senior wrote: 99.5 % | 95 % | ok |
| 16 | two that come together: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | two that come together: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P 3 s before, a stretch of 1 s: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P 3 s before, a stretch of 1 s: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P 3 s before, a stretch of 5 s: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | P 3 s before, a stretch of 5 s: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | no jump: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | no jump: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | 1 s after the recording begins: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | 1 s after the recording begins: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | S and P begin 1 s before, the others long before: a false answer: 0.00 % (0 of 300); P was told: before 100 %, cannotTell 0 % | 1 % | ok |
| 16 | S and P begin 1 s before, the others long before: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | 1 jump, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 %, with 0 % | 1 % | ok |
| 16 | 2 jumps, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 100 %, cannotTell 0 % | 1 % | ok |
| 16 | 3 jumps, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 %, with 0 % | 1 % | ok |
| 16 | 7 jumps, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 99 %, with 1 % | 1 % | ok |
| 16 | 1 jump, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 2 jumps, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 3 jumps, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 7 jumps, 30 unrelated, 60 - 300 changes: a false answer: 0.20 % (4 of 2000); P was told: not listed 100 % | 1 % | ok |
| 16 | 3 jumps, 30 unrelated, 3 - 20 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 7 jumps, 30 unrelated, 3 - 20 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 3 jumps, 30 steady cycles: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 7 jumps, 30 steady cycles: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | S and 10 others each on its own cycle of one period: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | shared manoeuvres, 10 others of 3 changes in each: a false answer: 0.25 % (5 of 2000); P was told: not listed 100 % | 1 % | ok |
| 16 | shared manoeuvres, 10 others of 8 changes in each: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | shared manoeuvres, 10 others of 20 changes in each: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | a slow process: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | exactly still, then a lag, its command in the same sample: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | one side at 1 - 4 Hz: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | a smoothed copy: a false answer: 0.55 % (11 of 2000) | 1 % | ok |
| 16 | a smoothed copy, rounded to one decimal: a false answer: 0.55 % (11 of 2000) | 1 % | ok |
| 16 | four in another file: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | counters: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | a mode that changes with the cause: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | back after 2 s: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | 60 signals, 20 of them together: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | second order: a false answer: 0.35 % (7 of 2000) | 1 % | ok |
| 16 | rounded to whole numbers: a false answer: 1.00 % (20 of 2000) | 1 % | ok |
| 16 | states: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | an uneven clock, holes: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | no jump, but it changes: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | on a moving ground: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | two steps close together: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | a chain of lags: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | nearly steady cycles: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres of 1 s, to 1 changes, 10 others: a false answer: 0.95 % (19 of 2000) | 1 % | ok |
| 16 | shared manoeuvres of 2 s, to 2 changes, 10 others: a false answer: 0.45 % (9 of 2000) | 1 % | ok |
| 16 | shared manoeuvres of 3 s, to 3 changes, 10 others: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres of 4 s, to 4 changes, 20 others: a false answer: 0.20 % (4 of 2000) | 1 % | ok |
| 16 | shared manoeuvres of 5 s, to 3 changes, 20 others: a false answer: 0.15 % (3 of 2000) | 1 % | ok |
| 16 | shared manoeuvres of 10 s, to 20 changes, 10 others: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres of 20 s, to 15 changes, 20 others: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres of 30 s, to 10 changes, 20 others: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres, most in the middle, 6 s, to 6 changes, 30 others: a false answer: 0.85 % (17 of 2000) | 1 % | ok |
| 16 | found: a jump of 5 noises: 99.6 % of 1200 | - (told, no limit was set) | ok |
| 16 | found: more often than chance, 3 jumps: 94.3 % of 300; the worst case 94.3 % of 300 (3 jumps, P before each and 5 times more, 29 unrelated) | 85%, each case | ok |
| 16 | found: more often than chance, 7 jumps: 99.7 % of 300; the worst case 99.7 % of 300 (7 jumps, P before each and 5 times more, 29 unrelated) | 99%, each case | ok |
| 16 | found: the time within one sample: 100.0 % of 17400; the worst case 100.0 % of 300 (steps, a louder one beside it, noise 0%) | 99%, each case | ok |
| 16 | found: the true predecessor: 99.6 % of 6213; the worst case 98.0 % of 294 (steps, noise that wanders, 10 %) | 95%, each case | ok |
| 16 | found: the true predecessor, S-shaped rises, no noise: 98.9 % of 281 | - (told, no limit was set) | ok |
| 16 | found: the true predecessor, S-shaped rises, noise 5 %: 98.1 % of 208 | - (told, no limit was set) | ok |
| 16 | found: the true predecessor, exponential rises, noise 5 %: 100.0 % of 205 | - (told, no limit was set) | ok |
| 16 | 60 signals of 1 M samples, asked cold, the least of three: 1.04 s (1.10, 1.10, 1.04) | 2 s | ok |

### 2027-01-01, commit aaa9b891c, 4 cores, 17 GB, Linux x86_64, Python 3.13.18, load 4.2 at the start, rows 16

| Row | Measured | Limit | |
|---|---|---|---|
| 16 | the worlds: 87 kinds, scored on the seeds from 300000 (never seen before; under 100000: tuning only) | - | ok |
| 16 | steps, a louder one beside it, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 %, with 1 % | 1 % | ok |
| 16 | steps, a louder one beside it, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 1 %, with 1 % | 1 % | ok |
| 16 | steps, a louder one beside it, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 97 %, cannotTell 3 % | 1 % | ok |
| 16 | steps, a louder one beside it, noise 20%: a false answer: 0.00 % (0 of 300); P was told: before 91 %, cannotTell 9 % | 1 % | ok |
| 16 | steps, alone, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 % | 1 % | ok |
| 16 | steps, alone, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 1 %, with 1 % | 1 % | ok |
| 16 | steps, alone, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 %, with 0 % | 1 % | ok |
| 16 | steps, alone, noise 20%: a false answer: 0.00 % (0 of 300); P was told: before 86 %, cannotTell 14 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 96 %, cannotTell 3 %, not listed 1 %, with 1 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 82 %, cannotTell 18 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 71 %, cannotTell 29 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 20%: a false answer: 0.00 % (0 of 300); P was told: before 50 %, cannotTell 49 %, not listed 1 % | 1 % | ok |
| 16 | ramps, alone, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 97 %, not listed 1 %, cannotTell 1 %, with 0 % | 1 % | ok |
| 16 | ramps, alone, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 83 %, cannotTell 17 % | 1 % | ok |
| 16 | ramps, alone, noise 10%: a false answer: 0.05 % (1 of 2000); P was told: before 71 %, cannotTell 29 % | 1 % | ok |
| 16 | ramps, alone, noise 20%: a false answer: 0.00 % (0 of 300); P was told: cannotTell 55 %, before 43 %, not listed 1 % | 1 % | ok |
| 16 | S-shaped rises, noise 5 %: a false answer: 0.00 % (0 of 300); P was told: before 82 %, cannotTell 18 % | 1 % | ok |
| 16 | S-shaped rises, no noise: a false answer: 0.05 % (1 of 2000); P was told: before 97 %, cannotTell 2 %, with 0 %, not listed 0 % | 1 % | ok |
| 16 | exponential rises, noise 5 %: a false answer: 0.00 % (0 of 300); P was told: before 88 %, cannotTell 12 % | 1 % | ok |
| 16 | steps, noise with a heavy tail, 10 %: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 2 %, with 0 % | 1 % | ok |
| 16 | steps, noise that wanders, 10 %: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 % | 1 % | ok |
| 16 | a common cause not recorded: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | a common cause not recorded: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P at 5 Hz, 0.05 s before: a false answer: 0.00 % (0 of 300); P was told: cannotTell 82 %, before 18 % | 1 % | ok |
| 16 | P at 5 Hz, 0.05 s before: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | S at 5 Hz, P 0.05 s after it: a false answer: 0.00 % (0 of 300); P was told: cannotTell 78 %, after 22 % | 1 % | ok |
| 16 | S at 5 Hz, P 0.05 s after it: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s before: a false answer: 0.00 % (0 of 300); P was told: cannotTell 98 %, before 2 % | 1 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s before: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s after: a false answer: 0.00 % (0 of 300); P was told: cannotTell 100 %, after 0 % | 1 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s after: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | a drift of 10 s that ends in the jump: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | a drift of 10 s that ends in the jump: the answer the senior wrote: 98.3 % | 95 % | ok |
| 16 | a drift 1.1 s before the jump: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | a drift 1.1 s before the jump: the answer the senior wrote: 99.7 % | 95 % | ok |
| 16 | it came back: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | it came back: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | up and back in 2 samples: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | up and back in 2 samples: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | a state at 2 Hz: a false answer: 0.00 % (0 of 300); P was told: before 54 %, cannotTell 46 % | 1 % | ok |
| 16 | a state at 2 Hz: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P on and off all the time: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P on and off all the time: the answer the senior wrote: 98.7 % | 95 % | ok |
| 16 | over north: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | over north: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P over north: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P over north: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | a gap in all: a false answer: 0.00 % (0 of 300); P was told: cannotTell 100 % | 1 % | ok |
| 16 | a gap in all: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | two files, clocks 0.5 s apart: a false answer: 0.00 % (0 of 300); P was told: cannotTell 100 % | 1 % | ok |
| 16 | two files, clocks 0.5 s apart: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P is S smoothed: a false answer: 0.70 % (14 of 2000); P was told: not listed 99 %, cannotTell 1 % | 1 % | ok |
| 16 | P is S smoothed: the answer the senior wrote: 99.3 % | 95 % | ok |
| 16 | two that come together: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | two that come together: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P 3 s before, a stretch of 1 s: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P 3 s before, a stretch of 1 s: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P 3 s before, a stretch of 5 s: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | P 3 s before, a stretch of 5 s: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | no jump: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | no jump: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | 1 s after the recording begins: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | 1 s after the recording begins: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | S and P begin 1 s before, the others long before: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | S and P begin 1 s before, the others long before: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | 1 jump, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 100 %, with 0 % | 1 % | ok |
| 16 | 2 jumps, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 1 %, with 1 % | 1 % | ok |
| 16 | 3 jumps, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | 7 jumps, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 0 %, with 0 % | 1 % | ok |
| 16 | 1 jump, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 2 jumps, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 3 jumps, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 7 jumps, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 3 jumps, 30 unrelated, 3 - 20 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 7 jumps, 30 unrelated, 3 - 20 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 3 jumps, 30 steady cycles: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 7 jumps, 30 steady cycles: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | S and 10 others each on its own cycle of one period: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | shared manoeuvres, 10 others of 3 changes in each: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | shared manoeuvres, 10 others of 8 changes in each: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | shared manoeuvres, 10 others of 20 changes in each: a false answer: 0.10 % (2 of 2000); P was told: not listed 100 % | 1 % | ok |
| 16 | a slow process: a false answer: 0.30 % (6 of 2000) | 1 % | ok |
| 16 | exactly still, then a lag, its command in the same sample: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | one side at 1 - 4 Hz: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | a smoothed copy: a false answer: 0.60 % (12 of 2000) | 1 % | ok |
| 16 | a smoothed copy, rounded to one decimal: a false answer: 0.25 % (5 of 2000) | 1 % | ok |
| 16 | four in another file: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | counters: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | a mode that changes with the cause: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | back after 2 s: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | 60 signals, 20 of them together: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | second order: a false answer: 0.55 % (11 of 2000) | 1 % | ok |
| 16 | rounded to whole numbers: a false answer: 1.20 % (24 of 2000) | 1 % | **MISS** |
| 16 | states: a false answer: 0.05 % (1 of 2000) | 1 % | ok |
| 16 | an uneven clock, holes: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | no jump, but it changes: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | on a moving ground: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | two steps close together: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | a chain of lags: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | nearly steady cycles: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres of 1 s, to 1 changes, 10 others: a false answer: 0.85 % (17 of 2000) | 1 % | ok |
| 16 | shared manoeuvres of 2 s, to 2 changes, 10 others: a false answer: 0.40 % (8 of 2000) | 1 % | ok |
| 16 | shared manoeuvres of 3 s, to 3 changes, 10 others: a false answer: 0.40 % (8 of 2000) | 1 % | ok |
| 16 | shared manoeuvres of 4 s, to 4 changes, 20 others: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres of 5 s, to 3 changes, 20 others: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres of 10 s, to 20 changes, 10 others: a false answer: 0.10 % (2 of 2000) | 1 % | ok |
| 16 | shared manoeuvres of 20 s, to 15 changes, 20 others: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres of 30 s, to 10 changes, 20 others: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres, most in the middle, 6 s, to 6 changes, 30 others: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | found: a jump of 5 noises: 99.4 % of 1200 | - (told, no limit was set) | ok |
| 16 | found: more often than chance, 3 jumps: 96.7 % of 300; the worst case 96.7 % of 300 (3 jumps, P before each and 5 times more, 29 unrelated) | 85%, each case | ok |
| 16 | found: more often than chance, 7 jumps: 100.0 % of 300; the worst case 100.0 % of 300 (7 jumps, P before each and 5 times more, 29 unrelated) | 99%, each case | ok |
| 16 | found: the time within one sample: 100.0 % of 15698; the worst case 100.0 % of 300 (steps, a louder one beside it, noise 0%) | 99%, each case | ok |
| 16 | found: the true predecessor: 99.5 % of 6816; the worst case 98.0 % of 293 (ramps, alone, noise 0%) | 95%, each case | ok |
| 16 | found: the true predecessor, S-shaped rises, no noise: 98.2 % of 1917 | - (told, no limit was set) | ok |
| 16 | found: the true predecessor, S-shaped rises, noise 5 %: 98.4 % of 193 | - (told, no limit was set) | ok |
| 16 | found: the true predecessor, exponential rises, noise 5 %: 100.0 % of 213 | - (told, no limit was set) | ok |
| 16 | 60 signals of 1 M samples, asked cold, the least of three: 0.99 s (1.07, 0.99, 1.05) | 2 s | ok |

What misses, the smallest example:

- row 16, rounded to whole numbers: a false answer: answer 300162: S truly at -0.404 outside its band (step); R came +0.228 s: before

### 2027-01-01, commit 35d7588f4, 4 cores, 17 GB, Linux x86_64, Python 3.13.18, load 4.0 at the start, rows 16

| Row | Measured | Limit | |
|---|---|---|---|
| 16 | the worlds: 87 kinds, scored on the seeds from 400000 (never seen before; under 100000: tuning only) | - | ok |
| 16 | steps, a louder one beside it, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 % | 1 % | ok |
| 16 | steps, a louder one beside it, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 0 %, with 0 % | 1 % | ok |
| 16 | steps, a louder one beside it, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 97 %, cannotTell 2 %, with 0 % | 1 % | ok |
| 16 | steps, a louder one beside it, noise 20%: a false answer: 0.00 % (0 of 300); P was told: before 90 %, cannotTell 10 % | 1 % | ok |
| 16 | steps, alone, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, with 1 % | 1 % | ok |
| 16 | steps, alone, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | steps, alone, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 2 %, with 0 % | 1 % | ok |
| 16 | steps, alone, noise 20%: a false answer: 0.05 % (1 of 2000); P was told: before 88 %, cannotTell 12 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 0%: a false answer: 0.10 % (2 of 2000); P was told: before 98 %, cannotTell 2 %, with 0 %, not listed 0 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 85 %, cannotTell 15 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 75 %, cannotTell 25 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 20%: a false answer: 0.00 % (0 of 300); P was told: cannotTell 50 %, before 50 % | 1 % | ok |
| 16 | ramps, alone, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 2 %, not listed 0 % | 1 % | ok |
| 16 | ramps, alone, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 83 %, cannotTell 17 % | 1 % | ok |
| 16 | ramps, alone, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 74 %, cannotTell 26 % | 1 % | ok |
| 16 | ramps, alone, noise 20%: a false answer: 0.00 % (0 of 300); P was told: before 53 %, cannotTell 46 % | 1 % | ok |
| 16 | S-shaped rises, noise 5 %: a false answer: 0.00 % (0 of 300); P was told: before 85 %, cannotTell 15 % | 1 % | ok |
| 16 | S-shaped rises, no noise: a false answer: 0.00 % (0 of 300); P was told: before 97 %, cannotTell 2 %, not listed 1 % | 1 % | ok |
| 16 | exponential rises, noise 5 %: a false answer: 0.00 % (0 of 300); P was told: before 89 %, cannotTell 11 % | 1 % | ok |
| 16 | steps, noise with a heavy tail, 10 %: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 2 %, with 0 % | 1 % | ok |
| 16 | steps, noise that wanders, 10 %: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 %, with 0 % | 1 % | ok |
| 16 | a common cause not recorded: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | a common cause not recorded: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P at 5 Hz, 0.05 s before: a false answer: 0.00 % (0 of 300); P was told: cannotTell 79 %, before 21 % | 1 % | ok |
| 16 | P at 5 Hz, 0.05 s before: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | S at 5 Hz, P 0.05 s after it: a false answer: 0.00 % (0 of 300); P was told: cannotTell 78 %, after 22 % | 1 % | ok |
| 16 | S at 5 Hz, P 0.05 s after it: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s before: a false answer: 0.00 % (0 of 300); P was told: cannotTell 98 %, before 2 % | 1 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s before: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s after: a false answer: 0.00 % (0 of 300); P was told: cannotTell 100 %, after 0 % | 1 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s after: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | a drift of 10 s that ends in the jump: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | a drift of 10 s that ends in the jump: the answer the senior wrote: 97.0 % | 95 % | ok |
| 16 | a drift 1.1 s before the jump: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | a drift 1.1 s before the jump: the answer the senior wrote: 99.3 % | 95 % | ok |
| 16 | it came back: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | it came back: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | up and back in 2 samples: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | up and back in 2 samples: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | a state at 2 Hz: a false answer: 0.00 % (0 of 300); P was told: before 55 %, cannotTell 45 % | 1 % | ok |
| 16 | a state at 2 Hz: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P on and off all the time: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P on and off all the time: the answer the senior wrote: 98.7 % | 95 % | ok |
| 16 | over north: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | over north: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P over north: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P over north: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | a gap in all: a false answer: 0.00 % (0 of 300); P was told: cannotTell 100 % | 1 % | ok |
| 16 | a gap in all: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | two files, clocks 0.5 s apart: a false answer: 0.00 % (0 of 300); P was told: cannotTell 100 % | 1 % | ok |
| 16 | two files, clocks 0.5 s apart: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P is S smoothed: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P is S smoothed: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | two that come together: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | two that come together: the answer the senior wrote: 99.7 % | 95 % | ok |
| 16 | P 3 s before, a stretch of 1 s: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P 3 s before, a stretch of 1 s: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P 3 s before, a stretch of 5 s: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | P 3 s before, a stretch of 5 s: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | no jump: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | no jump: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | 1 s after the recording begins: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | 1 s after the recording begins: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | S and P begin 1 s before, the others long before: a false answer: 0.00 % (0 of 300); P was told: before 100 %, cannotTell 0 % | 1 % | ok |
| 16 | S and P begin 1 s before, the others long before: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | 1 jump, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | 2 jumps, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | 3 jumps, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 %, with 1 % | 1 % | ok |
| 16 | 7 jumps, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 99 %, with 1 %, cannotTell 0 % | 1 % | ok |
| 16 | 1 jump, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 2 jumps, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 3 jumps, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 7 jumps, 30 unrelated, 60 - 300 changes: a false answer: 0.10 % (2 of 2000); P was told: not listed 100 % | 1 % | ok |
| 16 | 3 jumps, 30 unrelated, 3 - 20 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 7 jumps, 30 unrelated, 3 - 20 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 3 jumps, 30 steady cycles: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 7 jumps, 30 steady cycles: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | S and 10 others each on its own cycle of one period: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | shared manoeuvres, 10 others of 3 changes in each: a false answer: 0.25 % (5 of 2000); P was told: not listed 100 % | 1 % | ok |
| 16 | shared manoeuvres, 10 others of 8 changes in each: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | shared manoeuvres, 10 others of 20 changes in each: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | a slow process: a false answer: 0.30 % (6 of 2000) | 1 % | ok |
| 16 | exactly still, then a lag, its command in the same sample: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | one side at 1 - 4 Hz: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | a smoothed copy: a false answer: 0.80 % (16 of 2000) | 1 % | ok |
| 16 | a smoothed copy, rounded to one decimal: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | four in another file: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | counters: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | a mode that changes with the cause: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | back after 2 s: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | 60 signals, 20 of them together: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | second order: a false answer: 0.40 % (8 of 2000) | 1 % | ok |
| 16 | rounded to whole numbers: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | states: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | an uneven clock, holes: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | no jump, but it changes: a false answer: 0.45 % (9 of 2000) | 1 % | ok |
| 16 | on a moving ground: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | two steps close together: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | a chain of lags: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | nearly steady cycles: a false answer: 0.05 % (1 of 2000) | 1 % | ok |
| 16 | shared manoeuvres of 1 s, to 1 changes, 10 others: a false answer: 0.85 % (17 of 2000) | 1 % | ok |
| 16 | shared manoeuvres of 2 s, to 2 changes, 10 others: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres of 3 s, to 3 changes, 10 others: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres of 4 s, to 4 changes, 20 others: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres of 5 s, to 3 changes, 20 others: a false answer: 0.10 % (2 of 2000) | 1 % | ok |
| 16 | shared manoeuvres of 10 s, to 20 changes, 10 others: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres of 20 s, to 15 changes, 20 others: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | shared manoeuvres of 30 s, to 10 changes, 20 others: a false answer: 0.05 % (1 of 2000) | 1 % | ok |
| 16 | shared manoeuvres, most in the middle, 6 s, to 6 changes, 30 others: a false answer: 0.35 % (7 of 2000) | 1 % | ok |
| 16 | found: a jump of 5 noises: 99.8 % of 2900 | - (told, no limit was set) | ok |
| 16 | found: more often than chance, 3 jumps: 93.3 % of 300; the worst case 93.3 % of 300 (3 jumps, P before each and 5 times more, 29 unrelated) | 85%, each case | ok |
| 16 | found: more often than chance, 7 jumps: 100.0 % of 300; the worst case 100.0 % of 300 (7 jumps, P before each and 5 times more, 29 unrelated) | 99%, each case | ok |
| 16 | found: the time within one sample: 100.0 % of 15698; the worst case 100.0 % of 300 (steps, a louder one beside it, noise 0%) | 99%, each case | ok |
| 16 | found: the true predecessor: 99.6 % of 7865; the worst case 99.0 % of 1921 (ramps, a louder one beside it, noise 0%) | 95%, each case | ok |
| 16 | found: the true predecessor, S-shaped rises, no noise: 97.6 % of 289 | - (told, no limit was set) | ok |
| 16 | found: the true predecessor, S-shaped rises, noise 5 %: 98.1 % of 208 | - (told, no limit was set) | ok |
| 16 | found: the true predecessor, exponential rises, noise 5 %: 98.6 % of 207 | - (told, no limit was set) | ok |
| 16 | 60 signals of 1 M samples, asked cold, the least of three: 1.03 s (1.35, 1.20, 1.03) | 2 s | ok |

### 2027-01-01, commit fdc2fef37, 4 cores, 17 GB, Linux x86_64, Python 3.13.18, load 2.7 at the start, rows 16

| Row | Measured | Limit | |
|---|---|---|---|
| 16 | the worlds: 103 kinds, scored on the seeds from 9000000 (never seen before) | - | ok |
| 16 | steps, a louder one beside it, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 % | 1 % | ok |
| 16 | steps, a louder one beside it, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 % | 1 % | ok |
| 16 | steps, a louder one beside it, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 97 %, cannotTell 2 %, with 0 % | 1 % | ok |
| 16 | steps, a louder one beside it, noise 20%: a false answer: 0.00 % (0 of 300); P was told: before 87 %, cannotTell 13 % | 1 % | ok |
| 16 | steps, alone, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 % | 1 % | ok |
| 16 | steps, alone, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 1 %, with 1 % | 1 % | ok |
| 16 | steps, alone, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 % | 1 % | ok |
| 16 | steps, alone, noise 20%: a false answer: 0.00 % (0 of 300); P was told: before 89 %, cannotTell 11 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 1 %, not listed 1 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 88 %, cannotTell 12 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 73 %, cannotTell 27 % | 1 % | ok |
| 16 | ramps, a louder one beside it, noise 20%: a false answer: 0.00 % (0 of 300); P was told: before 49 %, cannotTell 48 %, not listed 2 % | 1 % | ok |
| 16 | ramps, alone, noise 0%: a false answer: 0.00 % (0 of 300); P was told: before 98 %, with 1 %, cannotTell 1 % | 1 % | ok |
| 16 | ramps, alone, noise 5%: a false answer: 0.00 % (0 of 300); P was told: before 87 %, cannotTell 13 % | 1 % | ok |
| 16 | ramps, alone, noise 10%: a false answer: 0.00 % (0 of 300); P was told: before 72 %, cannotTell 28 % | 1 % | ok |
| 16 | ramps, alone, noise 20%: a false answer: 0.00 % (0 of 300); P was told: before 52 %, cannotTell 47 % | 1 % | ok |
| 16 | S-shaped rises, noise 5 %: a false answer: 0.00 % (0 of 300); P was told: before 81 %, cannotTell 19 % | 1 % | ok |
| 16 | S-shaped rises, no noise: a false answer: 0.00 % (0 of 300); P was told: before 98 %, cannotTell 2 % | 1 % | ok |
| 16 | exponential rises, noise 5 %: a false answer: 0.00 % (0 of 300); P was told: before 88 %, cannotTell 12 % | 1 % | ok |
| 16 | steps, noise with a heavy tail, 10 %: a false answer: 0.00 % (0 of 300); P was told: before 97 %, cannotTell 2 %, with 1 % | 1 % | ok |
| 16 | steps, noise that wanders, 10 %: a false answer: 0.00 % (0 of 300); P was told: before 97 %, cannotTell 3 %, with 0 % | 1 % | ok |
| 16 | a common cause not recorded: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | a common cause not recorded: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P at 5 Hz, 0.05 s before: a false answer: 0.00 % (0 of 300); P was told: cannotTell 76 %, before 24 % | 1 % | ok |
| 16 | P at 5 Hz, 0.05 s before: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | S at 5 Hz, P 0.05 s after it: a false answer: 0.00 % (0 of 300); P was told: cannotTell 75 %, after 25 % | 1 % | ok |
| 16 | S at 5 Hz, P 0.05 s after it: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s before: a false answer: 0.00 % (0 of 300); P was told: cannotTell 97 %, before 3 % | 1 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s before: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s after: a false answer: 0.00 % (0 of 300); P was told: cannotTell 100 % | 1 % | ok |
| 16 | ramps of 1 s, P noise 15 %, 0.1 s after: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | a drift of 10 s that ends in the jump: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | a drift of 10 s that ends in the jump: the answer the senior wrote: 97.3 % | 95 % | ok |
| 16 | a drift 1.1 s before the jump: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | a drift 1.1 s before the jump: the answer the senior wrote: 99.0 % | 95 % | ok |
| 16 | it came back: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | it came back: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | up and back in 2 samples: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | up and back in 2 samples: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | a state at 2 Hz: a false answer: 0.00 % (0 of 300); P was told: before 55 %, cannotTell 45 % | 1 % | ok |
| 16 | a state at 2 Hz: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P on and off all the time: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P on and off all the time: the answer the senior wrote: 99.0 % | 95 % | ok |
| 16 | over north: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | over north: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P over north: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P over north: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | a gap in all: a false answer: 0.00 % (0 of 300); P was told: cannotTell 100 % | 1 % | ok |
| 16 | a gap in all: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | two files, clocks 0.5 s apart: a false answer: 0.00 % (0 of 300); P was told: cannotTell 100 % | 1 % | ok |
| 16 | two files, clocks 0.5 s apart: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P is S smoothed: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P is S smoothed: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | two that come together: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | two that come together: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P 3 s before, a stretch of 1 s: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | P 3 s before, a stretch of 1 s: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | P 3 s before, a stretch of 5 s: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | P 3 s before, a stretch of 5 s: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | no jump: a false answer: 0.00 % (0 of 300) | 1 % | ok |
| 16 | no jump: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | 1 s after the recording begins: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | 1 s after the recording begins: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | S and P begin 1 s before, the others long before: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | S and P begin 1 s before, the others long before: the answer the senior wrote: 100.0 % | 95 % | ok |
| 16 | 1 jump, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 100 %, cannotTell 0 % | 1 % | ok |
| 16 | 2 jumps, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 % | 1 % | ok |
| 16 | 3 jumps, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 99 %, cannotTell 1 % | 1 % | ok |
| 16 | 7 jumps, P before each and 5 times more, 29 unrelated: a false answer: 0.00 % (0 of 300); P was told: before 100 % | 1 % | ok |
| 16 | 1 jump, 30 unrelated, 60 - 300 changes: a false answer: 0.05 % (1 of 2000); P was told: not listed 100 % | 1 % | ok |
| 16 | 2 jumps, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 3 jumps, 30 unrelated, 60 - 300 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 7 jumps, 30 unrelated, 60 - 300 changes: a false answer: 0.05 % (1 of 2000); P was told: not listed 100 % | 1 % | ok |
| 16 | 3 jumps, 30 unrelated, 3 - 20 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 7 jumps, 30 unrelated, 3 - 20 changes: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 3 jumps, 30 steady cycles: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | 7 jumps, 30 steady cycles: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | S and 10 others each on its own cycle of one period: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | shared manoeuvres, 10 others of 3 changes in each: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | shared manoeuvres, 10 others of 8 changes in each: a false answer: 0.00 % (0 of 300); P was told: not listed 100 % | 1 % | ok |
| 16 | shared manoeuvres, 10 others of 20 changes in each: a false answer: 0.15 % (3 of 2000); P was told: not listed 100 % | 1 % | ok |
| 16 | a slow process: a false answer: 0.30 % (6 of 2000); with no allowance for a soft beginning 1.30 % | 1 % | ok |
| 16 | exactly still, then a lag, its command in the same sample: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | one side at 1 - 4 Hz: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | a smoothed copy: a false answer: 0.50 % (10 of 2000); with no allowance for a soft beginning 0.50 % | 1 % | ok |
| 16 | a smoothed copy, rounded to one decimal: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | four in another file: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | counters: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | a mode that changes with the cause: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | back after 2 s: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | 60 signals, 20 of them together: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | second order: a false answer: 0.25 % (5 of 2000); with no allowance for a soft beginning 4.75 % | 1 % | ok |
| 16 | rounded to whole numbers: a false answer: 0.40 % (8 of 2000); with no allowance for a soft beginning 0.45 % | 1 % | ok |
| 16 | states: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | an uneven clock, holes: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | no jump, but it changes: a false answer: 0.70 % (14 of 2000); with no allowance for a soft beginning 0.70 % | 1 % | ok |
| 16 | on a moving ground: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | two steps close together: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | a chain of lags: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.33 % | 1 % | ok |
| 16 | nearly steady cycles: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | shared manoeuvres of 1 s, to 1 changes, 10 others: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | shared manoeuvres of 2 s, to 2 changes, 10 others: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | shared manoeuvres of 3 s, to 3 changes, 10 others: a false answer: 0.05 % (1 of 2000); with no allowance for a soft beginning 0.05 % | 1 % | ok |
| 16 | shared manoeuvres of 4 s, to 4 changes, 20 others: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | shared manoeuvres of 5 s, to 3 changes, 20 others: a false answer: 0.05 % (1 of 2000); with no allowance for a soft beginning 0.05 % | 1 % | ok |
| 16 | shared manoeuvres of 10 s, to 20 changes, 10 others: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | shared manoeuvres of 20 s, to 15 changes, 20 others: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | shared manoeuvres of 30 s, to 10 changes, 20 others: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | shared manoeuvres, most in the middle, 6 s, to 6 changes, 30 others: a false answer: 0.35 % (7 of 2000); with no allowance for a soft beginning 0.40 % | 1 % | ok |
| 16 | an event log beside it, written in the very sample: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | asked about an event log: a false answer: 0.15 % (3 of 2000); with no allowance for a soft beginning 0.15 % | 1 % | ok |
| 16 | asked about an event log: the answer the senior wrote: 98.5 % | 95 % | ok |
| 16 | bursts: manoeuvres of 1 s, to 3 changes, 10 others: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | bursts: manoeuvres of 1 s, to 5 changes, 10 others: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | bursts: manoeuvres of 1 s, to 20 changes, 10 others: a false answer: 0.85 % (17 of 2000); with no allowance for a soft beginning 0.90 % | 1 % | ok |
| 16 | bursts: manoeuvres of 1.5 s, to 2 changes, 10 others: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | bursts: manoeuvres of 1 s, to 5 changes, 30 others: a false answer: 0.40 % (8 of 2000); with no allowance for a soft beginning 0.40 % | 1 % | ok |
| 16 | bursts: manoeuvres of 2 s, to 10 changes, 10 others: a false answer: 0.20 % (4 of 2000); with no allowance for a soft beginning 0.20 % | 1 % | ok |
| 16 | bursts: manoeuvres of 3 s, to 20 changes, 10 others: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | bursts: manoeuvres of 1 s, to 1 changes, 10 others, 14 that never move: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | bursts: manoeuvres of 1 s, to 5 changes, 10 others, 14 that never move: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | bursts: manoeuvres of 1 s, to 3 changes, 3 others: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | bursts: manoeuvres of 1 s, to 5 changes, 3 others: a false answer: 0.10 % (2 of 2000); with no allowance for a soft beginning 0.10 % | 1 % | ok |
| 16 | bursts: manoeuvres of 1 s, to 20 changes, 3 others: a false answer: 0.30 % (6 of 2000); with no allowance for a soft beginning 0.35 % | 1 % | ok |
| 16 | bursts of on and off: manoeuvres of 1 s, to 5 changes, 10 others: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | a burst before each of 7 jumps, 29 unrelated: a false answer: 0.00 % (0 of 300); with no allowance for a soft beginning 0.00 % | 1 % | ok |
| 16 | found: a jump of 5 noises: 99.7 % of 1200 | - (told, no limit was set) | ok |
| 16 | found: more often than chance, 3 jumps: 95.3 % of 300; the worst case 95.3 % of 300 (3 jumps, P before each and 5 times more, 29 unrelated) | 85%, each case | ok |
| 16 | found: more often than chance, 7 jumps: 100.0 % of 300; the worst case 100.0 % of 300 (7 jumps, P before each and 5 times more, 29 unrelated) | 99%, each case | ok |
| 16 | found: more often than chance, a burst before each of 7 jumps, 29 unrelated: 99.7 % of 300 | - (told, no limit was set) | ok |
| 16 | found: the time within one sample: 100.0 % of 17397; the worst case 99.9 % of 1997 (shared manoeuvres, 10 others of 20 changes in each) | 99%, each case | ok |
| 16 | found: the true predecessor: 99.6 % of 6214; the worst case 98.2 % of 114 (ramps, alone, noise 10%) | 95%, each case | ok |
| 16 | found: the true predecessor, S-shaped rises, no noise: 98.3 % of 290 | - (told, no limit was set) | ok |
| 16 | found: the true predecessor, S-shaped rises, noise 5 %: 98.4 % of 189 | - (told, no limit was set) | ok |
| 16 | found: the true predecessor, exponential rises, noise 5 %: 99.5 % of 207 | - (told, no limit was set) | ok |
| 16 | 60 signals of 1 M samples, asked cold, the least of three: 1.09 s (1.09, 1.10, 1.12) | 2 s | ok |

(Row 16 at that commit: the kinds and their limits of *Row 16, the wider case* were committed before the mend, and these seeds were scored once. Nearest to the limit: bursts of up to 20 changes in 1 s, 0.85 %, where a signal busy in the same second is mostly left out as the asked one smoothed; and "no jump, but it changes", 0.70 %.)

**What the bursts' mend costs (the senior reviewer, other seeds, 200 each; before the mend -> after):** *more often than chance* is now also left unsaid where it was true. A true cause among 30 busy unrelated signals: 3 jumps 193 -> 85, 5 jumps 200 -> 189,
7 jumps 200 -> 198. Where 20 of 30 signals truly lead the jump: 3 jumps 195 -> 49, 5 jumps 199 -> 14, 7 jumps 200 -> 9. The kinds above have rare neighbours and do not show this. Accepted: silence rather than a false *more often than chance*;
the count (*before 7 of 7 of its jumps, never without one*) is on the screen all the same. One of the twelve expected answers on the real files was corrected after its run (the roll at 46.4 s was still coming back; read again and found right).

### 2027-01-01, commit 70d2af1ff, rows 16 (by the builder; in pieces, with tools/accuracy_why.py and accuracy_why_times.py)

Scored once, on the seeds from 9500000, after the second mend of *when did it begin*: 130 kinds, **4 misses**; the engine was not changed after it. It was the fifth scored run of the ten worlds (four of the first mend, each with changes between).
All the lines: [`reviews/2_0/why_times_result.md`](reviews/2_0/why_times_result.md).

| Row | Measured | Limit | |
|---|---|---|---|
| 16 | one step of one loop, noise 1 %: an order, 1.65 % (33 of 2,000; 27 % before) | 1 % | **MISS** |
| 16 | one step of one loop, noise 3 %: an order, 1.15 % (23 of 2,000) | 1 % | **MISS** |
| 16 | a growth with no clear start, noise 3 %: before, 1.05 % (21 of 2,000) | 1 % | **MISS** |
| 16 | found: smooth starts, noise 3 %: 54.7 % (the price of *less than a sample between two bands cannot be told*) | 60 % | **MISS** |
| 16 | the other worlds of *when did it begin*: at most 0.5 %; a step in a stretch 5 times louder, denied: 0.35 / 2.5 / 9.35 % at 8 / 5.5 / 4 times the noise | 1 %; 2 / 5 / 10.55 % | ok |
| 16 | the 102 older lines: at most 0.85 %; each *found* limit held (the worst 95.3 %) | 1 %; as written | ok |
| 16 | 60 signals of 1 M samples: 1.21 s | 2 s | ok |

Read again by another (Adi, with worlds and seeds of their own): 246 tests pass, no new false order found; of the 102 stories of the trial 1 is wrong (25 before). To know beside the numbers:
- Most of the loops' misses are an earlier move of the same signal, which truly came first; but the larger one, in the moment of the jump, then stands behind it.
- ***It cannot be told* is said of 28 % of the questions over the examples (16 % before).** Of 17 stories that lost their lines 13 had been wrong and 4 right.
- *Before* is said less often, by more than the 5 points allowed: a slow process -7.3, ramps in 10 % noise -5.3 (true losses); a lag with its command -16.0, an event log in the very sample -6.0 (the rule *one sample apart is one moment*).
- Two that are logged at different rates are ordered by the record: one logged a slow sample late is told *after*, and a slope logged at 5 Hz *before* its 100 Hz source.

### 2027-01-02, commit b4f17ff5c, rows 16 (by the builder; the worlds of *when did it begin*, and the older lines the change can touch)

Scored once, on the seeds from 9600000 (cut by a restart of the machine after 56 kinds, the other 18 asked after it with the same engine and seeds), after the third change (the three nearest are shown where no order can be told): 74 kinds, **4 misses, the same four as before**. The engine is frozen at this commit for the second trial of the picture. The older lines not asked again: none of their 60
tuning answers differed between the two engines. All the lines: [`reviews/2_0/why_times_result.md`](reviews/2_0/why_times_result.md), *The third mend*.

| Row | Measured | Limit | |
|---|---|---|---|
| 16 | one step of one loop, noise 1 % / 3 %: an order, 1.10 / 1.05 % | 1 % | **MISS** |
| 16 | a growth with no clear start, noise 3 %: before, 1.10 % | 1 % | **MISS** |
| 16 | found: smooth starts, noise 3 %: 58.7 % | 60 % | **MISS** |
| 16 | a predecessor that moves twice: 0.70 / 0.45 %; a small move, then a large one: 0 / 0 %; one signal written twice: 0.90 / 0 %; the command in a crowd: 0 % | 2; 5; 2; 1 % | ok |
| 16 | the older lines asked: at most 0.90 % | 1 % | ok |

To know beside the numbers: *it cannot be told* is still said of 27 % of the first trial's questions, and now always with at least one signal. Where many signals step in one sample, which three are shown is decided by the order of the file (question 78).
Found by the reading after it (Adi), for the next change of the engine, neither in the first trial's 161 questions: a command that steps first and again, larger, in the jump's own moment loses the headline (`jump_short.py:84-88`, `:104`); three copies of the asked signal can fill all three lines (`:57`, `:106`). The seeds 9,750,000 - 9,750,149 were used in that reading: the next score begins at 9,800,000.

### 2027-01-02, commit 0e5d3cc5d, rows 16 (by the builder; in pieces, judged by tools/accuracy_why.py)

Scored once, on the seeds from 9800000, after the rule that the second trial of the picture asked for (*an order needs more than two samples of the slower signal between the two bands, one where both are steps*): all 137 kinds, **4 misses**. (The engine was changed once more after it: the next entry.)
All the lines: [`reviews/2_0/why_times_result.md`](reviews/2_0/why_times_result.md), *The fourth mend*.

| Row | Measured | Limit | |
|---|---|---|---|
| 16 | one moment, recorded at two rates, noise none / 3 %: an order, 1.50 / 1.55 % (11 / 4 % before the rule) | 1 % | **MISS** |
| 16 | found: smooth starts, noise 3 %: 51.3 % (58.7 before) | 60 % | **MISS** |
| 16 | found: the true predecessor, the worst case 88.1 % (nine cases under the limit; over all 94.2 %) | 95 % | **MISS** |
| 16 | one step of one loop, noise 1 / 3 %: 0.60 / 0.65 %; a growth with no clear start: 0.70 % (misses until now) | 1 % | ok |
| 16 | steps 2 and 3 samples apart, found: 100 %; the older lines, false: at most 0.60 % | 95 %; 1 % | ok |
| 16 | 60 signals of 1 M samples: 1.73 s | 2 s | ok |

The price, chosen by the manager because a false order is worse than silence: *before* is said of 39.2 % of what truly came before (44.9), *cannot be told* of 13.0 % of the candidates (7.4). Hardest hit: one side at 1 - 4 Hz (67 -> 4 %), a lag and its command (82 -> 35 %).

### 2027-01-02, commit 7e326020e, rows 16, a second run after a change (by the builder; the kinds the change can touch)

A reading found the rule counted in the usual sample time of the whole recording, not in the one at the jump. Mended, and scored again, on the seeds from 9900000: 17 kinds and one more, **5 misses**. The engine is frozen at this commit for the third trial. Details: [`reviews/2_0/why_times_result.md`](reviews/2_0/why_times_result.md), *The fifth mend*.

| Row | Measured | Limit | |
|---|---|---|---|
| 16 | a recorder that slows down 20 times before the jump: an order, 2.25 % (7.3 before); samples that come in bursts: 1.75 % (11.7 before) | 1 % | **MISS** |
| 16 | one moment, recorded at two rates, noise none / 3 %: 1.60 / 1.25 % | 1 % | **MISS** |
| 16 | found: smooth starts, noise 3 %: 47.3 % | 60 % | **MISS** |
| 16 | one step of one loop: 0.40 - 0.60 %; a growth with no clear start: 0 | 1 % | ok |
| 16 | found: steps 2 and 3 samples apart 100 / 99.7 %; smooth, no noise 82.7 %; one sample before each of 3 / 7 jumps 99.7 / 100 % | 95; 75; 85 / 99 % | ok |

Known, in no scored world: **soft starts of up to 8 s are told half a second or more late; two of them that begin at one moment, both recorded at 100 Hz, get an order in 8.4 % (76 of 900).**
