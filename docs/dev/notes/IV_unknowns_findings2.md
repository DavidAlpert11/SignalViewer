# Where two runs parted - second tester pass (iv-test2 = main e56be81 + one test commit), 2026-12-18

Each: what / smallest reproduction / said against true / how bad / where the cause seems to be.
Strict xfails added to `backend/tests/test_divergence_invariants.py` (commit df4322b), named `xfail:<test>` below.
Scripts: /tmp/t2/scripts (h.py = in-memory harness; c_same.py, c_found.py, c_rules.py, selfexport.py, noaa.py, perf2.py).
Outputs: /tmp/t2/runs (example pairs, as the first pass), /tmp/t2/self (every example against its own exports, log.txt,
noaa.log), /tmp/t2/shots (screens, en + he), /tmp/t2/report (Hebrew report).

## A. The first pass's items, re-run on this code

| item | now | answer line (this code) |
|---|---|---|
| W1 joined recording | fixed | its test passes |
| W2 texts vs codes | fixed | run_012 vs .parquet/.mat/50 Hz, copter vs .h5/25 Hz: "Nothing parted" |
| W3 epoch state switch | fixed | "DriveMode is ACCEL in A from here, where B has IDLE (B switches to it at 1700000002.55 s, 0.35 s later)" |
| W4 bytes "the same" | partly | link_run1/2: "rx_byte parted first (2.008 s)"; but two streams that never agree are still under "The same ... share no common variation" and the headline is "Nothing parted ... stayed within its threshold" (link_run1 vs itself moved 12.345 s, --align aligned, exit 3) |
| W5 two rates | fixed | copter vs X8-A: RATE.RDes / CTUN.CRt no longer ranked; test passes |
| W6 start phase | fixed | test passes |
| W7 NaN after A ended | fixed | copter vs its .h5: nothing parted, no nodata line |
| W8 vector label | fixed | "ins.vel.n parted first (170 s)" |
| W9 export angles / names | fixed | copter vs .h5: nothing parted, nothing "only in B" |
| W10 gap as a line | fixed | r012_gap: "no samples in B from 29.99 to 35.01 s - not compared there", nothing parted |
| M1 integral first | fixed (mostly) | "between 0.412 and 12.01 s BAT[0].CurrTot, BAT[0].EnrgTot: A and B drift apart as two sums of independent noise do"; 1 in 20 pure walks still told as a parting (N-M5) and the drift signal still appears in other rows' "follows" (N-M4) |
| M2 dates as inputs | fixed | "also differ, as any two recordings' dates do: GPS[0].GWk 2434 / 2435" (GGA.geoid 18.4 / 18.2 still listed as an input) |
| M3 copy in cascade | fixed | test passes |
| M4 bystander vs shift | fixed | test passes |
| M5 swap order | fixed | test passes |
| M6 held values | fixed | uav windy: ATT.Yaw limit gone; GroundSpeed jump at 119 s (accepted, true of the data) |
| M7 window | fixed | test passes |
| M8 table of results | fixed for drones/sweeps | "A looks like a table of results ... its column 'Kp'"; ballistics/firing_table.csv (run_id 1..N) still analysed as a time series |
| M9 crop from zero | fixed | "A is B, 20 s later (6 signals agree): lined up that way nothing parts" |
| U1 epoch "1.7e+09" | mostly | CLI/screen print 1700000000.01; still exponents: case card "at 1.700e+9 s", report heat map axis "+1.7e9", CLI "Wind between 6.384e-15 and 0.76 s" (investigate pair) |
| U2 digits | fixed | "GGA.lat left everything A did: 32.08 (A stayed within 32.06 .. 32.07); at most 32.083" |
| U3 no common names | fixed | sim_vs_flight pairs (10 "paired apart from a unit"); recorder.h5 pairs; ballistics: "except for the prefix 'model.' in A and 'met.' in B" |
| U4 9.94e+14 x noise | fixed | "ATT.Yaw 45.3 s ... > 999 x noise" |
| U5 1e300 warnings | partly | "RuntimeWarning: overflow encountered in square" (numpy std inside the analysis) still printed |
| U6 float32 few levels | fixed | test passes |
| S1 speed | fixed (faster) | 2000 x 20k: 14.1 s / 803 MB (was 50 s / 832 MB); 100 x 500k: 9.8 s (was 36 s); 500 x 20k: 3.8 s |

## WRONG ANSWERS (new)

### N-W1. An oscillation that lasts most of the run is "the same" (not a regression - the old code says the same)
- Repro: `xfail:test_an_oscillation_that_lasts_most_of_the_run_is_found`. One 100 Hz grid, white noise 0.01 in both, B +
  0.5 sin(2 pi 3 t) from 5 s of 60 -> "the same", measured, threshold 2.1. Noise free: B + 1.0 sin 3 Hz from 10 s -> the
  same (threshold 4.13). Two rates 100 / 30 Hz noise free: B + 1.0 sin 3 Hz from 45 s of 60 -> the same (threshold 4.0);
  from 55 s it is found.
- True: an oscillation 50 x the noise (noise free: infinitely) - the classic failure (a loop that rings from take-off).
- Cause: the measured regime reads the pair's noise from A - B, which here IS the oscillation; a run that oscillates is
  never `clean` (reversals), so a simulation that rings is never noise free; the spread rule compares with a reference
  window that already rings. Stated limit is "smaller than about three times a run's noise" - this is 50 x.

### N-W2. A file against its own export parts (CHANGELOG says it says "Nothing parted")
Looped over 86 example files (montecarlo / flights sampled) x {csv, parquet, mat, h5, another rate, crop, +12.345 s
shifted (as is / --align aligned), 5 rows removed}: /tmp/t2/self/log.txt. Same-rate round trips are clean except:
- **CAN** (`can_bus/vehicle_start.blf` and `.mf4`) against its csv / parquet / mat / h5 / drop5 export: "Where to look first:
  Drive.accel_pedal parted first (between 6.54 and 6.58 s)" (csv), "(between 7.141 and 7.5 s)" (parquet/mat/h5), plus
  "GPS.alt parted, largest A - B 0 at 11.78 s". The export puts every signal on WheelSpeeds.fl's 50 Hz times by straight
  lines; A's own 10 Hz pedal sample at 6.612 (0.4, a corner: 0, 0.4, 5.6, 10.4 ...) is read against B's line between
  6.600 (0.352) and 6.620 (0.825): -0.233. B's samples are exactly on A's line.
  `xfail:test_a_signal_against_its_own_resampling_does_not_part[can_bus...]` (in memory: B = np.interp(WheelSpeeds.fl's
  times) -> "parted 7.32 s, largest A - B 0").
- **servo_step.mat** `drive.current` (saturates at +-60) against np.interp at 300 Hz (or `export --rate 370 --no-antialias`):
  "parted between 1.603 and 1.607 s, largest A - B 0 at 1.5984 s", measured, noise 1.3e-4.
  `xfail:test_a_signal_against_its_own_resampling_does_not_part[simulation...]`.
  Cause (both): a noise-free pair on two grids tips into `measured` (coarse/agree tests fail on the corners) with a
  tiny noise; the level / mean rule then reads plain A - B (`at_slow(d)`, block medians of d) where `timed_difference`
  allows "anywhere between two samples". A parting whose "largest A - B" is 0 also breaks the invariant commit 6ec9f9c
  states ("no parting without a difference beyond its threshold").
- **sim_vs_flight/sim_attitude_doublets.mat** against its CSV export (also drop5, shifted, crop): "ATT.DesRoll parted
  first (9.93 s), largest A - B -4.962e-23" (RATE.RDes -4.98e-19, ATT.Roll -4.9e-17 ...). The CSV holds 10 significant
  digits; near 0 (a decay to 1e-17) the written step is read relative to each sample's own tiny size.
  `xfail:test_a_signal_written_with_ten_significant_digits_is_the_same_as_in_full` (20 exp(-(t-10)) vs '%.10g' ->
  "parted 26.82 s, largest -5e-19").
- X8 flights against `export --rate 1.8519 --no-antialias`: "GPS[0].HDop parted first (10.13 s), largest -3.163e-11,
  noise free, resolution" (float32 values with few levels: the float32 step is not read).
- link_columns.csv against `--rate 18.5 --no-antialias`: "byte_2 parted ... largest A - B 0 at 22.0203 s".
- Not the analysis: `export --rate` with its default anti-alias filter rings at steps - platform_run ctrl.alt_cmd 20 -> 150
  becomes 18.94, 22.01, 18.21, 15.95, 96.71, 157.82 (values before the step, overshoot 7.8). 52 of ~75 files then "part"
  against their own lower-rate export (all but 3 are "Nothing parted" with --no-antialias, see /tmp/t2/self/noaa.log).
  True of the files; the export writes a command the system never had.

### N-W3. Bursts of samples against a regular grid part (noise free)
- Repro: `xfail:test_bursts_of_samples_against_a_regular_grid_do_not_part`: sin(t/3) + 0.3 sin(2.1 t), A at 100 Hz, B in
  bursts of 10 samples 1 ms apart every 100 ms -> "parted 2.02 s, -0.00124" (bursts of 3 every 0.2 s: 5.22 s, -0.0055).
- Cause: `_between`'s bend allowance comes from the second differences of neighbouring samples (1 ms apart in a burst)
  and is not scaled to the 91 ms the straight line spans between bursts.

### N-W4. "Not a number in B from here, while A has them" for a signal that has numbers to the end
- Repro: `xfail:test_interleaved_rows_are_not_told_as_no_data`: x written in frames of 5 rows with another signal's 5
  rows between (NaN there), B's frames on the other rows -> "0 s  x: not a number in B from here, while A has them".
  Real: `parted examples/channel/link_run1.csv <its csv export shifted +12.345 s> --align aligned` -> "12.35 s tx_byte:
  not a number in B from here" (B has tx bytes to its end). X8-A vs its export shifted: "MODE.Mode ...: not a number in B
  from here" (B's NaN are its first 5 rows only).
- Cause: `divergence_story._nodata` looks for persist NaN in a row in the raw series (the analysis itself drops NaN).

### N-W5. A hole both runs have is told as one run's - and as "the first thing B did that A never did"
- Repro: `xfail:test_a_hole_both_runs_have_is_not_told_as_one_runs` (the same 30 - 35 s hole in A and B -> "no samples
  in A from 29.99 to 35.01 s"). Real: pump_run_07 vs pump_run_08 (both lack 299.98 - 302.0): "Phase, RPM, ... : no samples
  in A from 300 to 302 s"; link_run1.csv vs its own csv: "rx_byte: no samples in A 11 times". gnc_split/faults_guidance vs
  its lower-rate export: headline "the first thing B did that A never did: lost its data - gdn.acc_y_cmd, gdn.acc_y (111.8
  s)" - A is NaN there too (112.0 - 134.8 s).

### N-W6. Two noisy runs that agreed exactly for a while are read noise free (the exact-agreement rule)
- Repro: `xfail:test_two_noisy_runs_that_agreed_for_a_while_are_not_noise_free`: A = base + N(0, 0.01); B = A until 40 s
  of 120 (a copied channel, a fallback), then base + its own N(0, 0.01) -> "parted 40.01 s, noise free, level" in 10 of 10
  seeds; copied 10 s on / 10 s off -> 10.03 s. True: from 40 s A - B is white noise of 0.014 and no lasting difference.
  (One ADC, two sensors whose codes agree except near transitions: no false parting - 0 of 50.)
- Cause: `agree` sets the noise from the agreeing stretches (0) for the whole pair.

### N-W7. The report fails outright for a signal name of 60 characters
- Repro: two CSVs, one signal named `sig_` + 56 x `x`, `signalviewer-cli report a.csv b.csv --doc parted.md` (parted.md:
  `[[parted]]`) -> "skip ...: the heat map has more columns than pixels / 0 of 1 reports; 1 failed". 45 characters: fine.
  Simulink bus paths are this long (`vehicle.propulsion.motor_controller_left_front.phase_current_measured_filtered [A]`).
- Cause: `app/reportparts_investigate.py:484` asserts the plot's width after the y labels took it; the whole report dies.

## MISLEADING (new)

### N-M1. A difference of 1 or 2 samples is never a parting - not said for Where they parted
- noise free, a 1- or 2-sample glitch of 1.0 at 30 s -> nothing parted (3 samples: parted 30.0); noisy 0.01, a 2-sample
  glitch of 1.0 (100 sigma) -> nothing. Real: channel link_run1/2 tx_byte: 7 single bytes differ at common stamps from
  3.0008 s (0 / 16, 17 / 1 ...) - "tx_byte parted 8.202 s" (5.2 s late); serial link_tx_rx/day2 rx_byte differs from 0.0305 s
  at common stamps - "parted 0.1077 s". docs/two-runs.md promises a simulation "found from the first sample that differs"
  and a "short spike" rule; persist = 3 is documented only for What changed.

### N-M2. The shift the answer proposes does not line up an exactly shifted copy
- `examples/gnc_split/nominal_nav.csv` against itself +12.345 s (--align aligned): "Time: B 12.4 s later than A (--align
  shift --shift-by -12.3618 ...)", "lined up that way 2 of 9 signals still part - the first then is ins.lat (between 5.582
  and 19.14 s)" - a range starting before the overlap (12.345). With `--shift-by -12.3618`: ins.lat, ins.lon parted; with
  -12.345: nothing. Same on X8-A (-12.3523: POWR.VServo by spread, CurrTot, EnrgTot part). The shift is 17 ms off on 5 Hz
  data and its own +- is not printed; "12.4 s" is printed for 12.3618.

### N-M3. A state switch exact to the sample is given the level's +-3.2 s, and the story and the table disagree
- copter_flight.bin vs X8-A_2026-09-02.bin: story "between 134.4 and 140.8 s XKF4[0].SH steps from 0.03 to 0.03209 in A";
  table "XKF4[0].SH between 134.8 and 141.2 s". A's SH first leaves 0.03 at 137.612 (previous sample 137.212). A smooth
  rise of a 9-level signal is told as "steps".

### N-M4. "Largest A - B" is not the largest difference
- two rates noise free, B + 1.0 sin(2 pi t) from 30 s: "parted 29.93 s, largest A - B 1.42e-05" (the difference is 1.0);
  several partings above with "largest A - B 0". The column is d at the largest ratio, not the largest d.

### N-M5. Drift leftovers
- 1 of 20 pure random walks of a charge (no fault) is told as a real parting: "Where to look first: BAT.CurrTot parted
  first (between 0 and 10.4 s); the first thing B did that A never did: left the reference's range - BAT.CurrTot (299 s)".
- the drift signal still "leads" other rows: copter vs X8-A "VIBE[0].VibeX ... follows BAT[0].CurrTot [Ah] (the order only)".
- a real current offset in B from 150 s: the charge's parting time is the walk's (2.8 / 13.0 s), never 150 s (with 0.02 -
  0.05 A it is told as "two sums of noise" - within the stated "a walk cannot be told from a ramp").

### N-M6. A jump told "with" a signal that jumped 1 s later
- x steps 0.05 at 22.0, y = 5 sin t x 1.2 from 23.0: "22.01 s x jumps in B only ... (y with it)"; the first-thing line names
  both at 22.01 s. With 3 s between them y's jump is not told at all.

### N-M7. CLI and screen differ on a hole
- run_012.csv vs run_012_gap.csv: the screen's WHERE TO LOOK FIRST says "The first thing B did that A never did: lost its
  data - Speed, RPM, Gear and 3 more (29.99 s)"; the CLI has no such line. "Lost its data" for a hole B comes back from.

### N-M8. Smaller
- "Left out: MODE.Mode (counter), MODE.ModeNum (counter), MSG.Message (counter)" - a flight mode and a text message called
  counters (X8-A vs its 1.85 Hz export; MSG.Message in every flight pair).
- `pitch [deg]` against `pitch` holding radians is paired and "parts at 0.01 s" (said in "paired apart from a unit"), not
  told as a likely unit mismatch (`[deg]` vs `[rad]` is refused, rightly).
- A FAULT logged and cleared at one time stamp is lost (one sample per moment keeps the last) - only the CHANGELOG says so.
- Two identically distributed heavy-tailed noises (Student t, df = 2, 600 s at 100 Hz): "parted by its scatter" in 10 of 10
  seeds (the old code too); df = 3 and Laplace: 0 of 10.

## UGLY (new)
- Exponents left: the case card "first: EngineTemp [°C] at 1.700e+9 s"; the report heat map's time axis "0 ... 50 +1.7e9"
  beside times printed 1700000000.01; CLI "Wind between 6.384e-15 and 0.76 s" (investigate light vs heavy payload);
  thresholds "3.331e-16 (written precision)" for a state, "crossed 1.500e-5" on the screen.
- Epoch times print as ten-digit numbers everywhere (1700000000.89); the app knows it is a clock (its own toast: "starts at
  2023-11-14 22:13:20 UTC") - time from the start would read.
- Hebrew: "קופץ רק ב-B: -0.0013 → 0.0473" - the arrow is drawn left-to-right inside a right-to-left line, so it points from
  the new value to the old one; the heat map legend's "under 0.1 ... 1,000 and above" runs right-to-left beside a gradient
  that runs left-to-right (its low end far from "under 0.1").
- The heat map's middle tick "29.995" (long-names pair, 0 .. 59.99).
- Long names: the ranking's A - B column squeezed to one word a line while Follows holds a 90-character name.
- `export` writes empty cells of a sparse CSV as the text "nan".

## SLOW
- Nothing new. 300 x 100k one grid: first 7.1 s, again 0.0 s, k = 6 2.2 s (old 6.1 / 1.6 s); two rates (100k vs 37k): first
  17.2 s, again 0.0 s, k = 6 5.6 s (old 15.5 / 5.2 s) - about 10 - 15 % slower than before the fixes, all under the first
  pass's numbers.

## Limits, stated (not counted as findings)
- Pink (1/f) noise in both runs parts (8 of 10 at 60 s, 3 of 10 at 600 s; old code 8 and 2): "two drifting sensors do part".
- A walk plus a real ramp smaller than the walk is told as drift: "a slow random walk cannot be told from a slow real ramp".
- B + 0.05 sin 3 Hz on noise 0.01 (3.5 x the noise of A - B) not found: near "about three times a run's noise".
- A 0.2 A offset under 0.5 A noise (0.28 x) not found by the mean rule: stated "from about 0.7 times the noise".
- A transient wholly inside a hole is not seen (no data there - right).

## Held up (must-be-same cases that are "Nothing parted")
100 vs 30 Hz (clean and noisy), 100 vs 7.3 Hz, jittered stamps, repeated stamps, 10 % dropped samples, NaN runs, B much
shorter, B with 3 samples, constants, an int8 wrap on two rates, counters, headings wrapping at 360 and at +-180 on two
rates (and +-180 against 0..360), saturation, a square wave and a PWM on two rates, a step response 1000 vs 10 Hz, a
20-valued text state on two rates, float32 vs float64, 3 / 1 decimals vs full; white vs pink of one std, noise growing at
different times (60 s), dithered quantisation, 50 Hz hum at different phases or 50.0 vs 50.2 Hz, one ADC two sensors;
a step inside / right after / right before a hole found at the right sample; every format round trip of every example but
CAN and the .mat above; a cropped copy and a shifted copy (start lining) of every example.
Must-be-found: step, ramp, gain, delay, a 0.2 s spike, a stuck value, saturation in one run, a state that never switches -
found at the right time on equal grids and 100 / 30 Hz, clean, noisy, quantised (delay on two rates noisy: 56.59 s for a
change at 30 - late, but a 0.05 s delay of a slow signal under noise). Extra oscillation: see N-W1.
