# Where two runs parted - third tester pass (main 4eb1dc3 + test commit fe4a459), 2026-12-18

Format as before. Strict xfails in `backend/tests/test_divergence_invariants.py` (commit fe4a459): 7 tests, 9 cases
(`xfail:<test>`). Scripts /tmp/t3/scripts (c3.py: noise / short / bias / curv / digits / copy / shift), outputs
/tmp/t3/runs (example pairs), /tmp/t3/self (every example against its exports; log.txt), /tmp/t3/shots, /tmp/t3/report.

## A. The second pass's items
| item | now | line |
|---|---|---|
| N-W1 oscillation as noise | fixed | its xfail passes (B + 0.5 sin 3 Hz from 5 s parts) |
| N-W2 file vs own export | fixed for every format and for --no-antialias resampling except 3 files by the scatter rule (T3-W6) | CAN, servo, sim .mat, X8 HDop, link_columns: "Nothing parted" |
| N-W3 bursts | fixed | xfail passes |
| N-W4 interleaved rows "not a number" | fixed | link_run1 shifted: no NaN line |
| N-W5 common hole as one run's | mostly fixed | pump and the in-memory case fixed; link_run1 vs its 4257 Hz --no-antialias export still says "rx_byte: no samples in B 11 times - the longest from 20.99 to 21.41 s", where the original has the same hole (20.991 - 21.408) |
| N-W6 copies then noise | changed (decided) | "x: A and B are copies of each other until 40.01 s - from there each has its own values" - but see T3-M1 |
| N-W7 report long names | fixed (no failure) | a 260-character name builds; see T3-U1 for overflow |
| N-M1 1-2 samples | changed: noted | "Differs for single samples - too short to count as a parting: x (once, at 30 s)" |
| N-M2 shift precision | fixed | X8, gnc shifted copies: "B is A, 12.3 s later ... lined up that way nothing parts" |
| N-M3 state ±3.2 s | fixed | copter vs X8-A: "XKF4[0].SH parted first (137.6 s)" |
| N-M4 largest | fixed | "largest A - B -0.994" for the 1.0 oscillation |
| N-M5 drift | unchanged, now stated | 1 of 20 pure walks still told as a parting (docs say so) |
| N-M6 jump "with" | fixed | x at 22.01 and y at 23.01 as two lines |
| N-M7 CLI vs screen on a hole | fixed | the screen no longer has "lost its data" for run_012_gap |
| N-M8 counters / deg vs bare | fixed | modes not counters; `pitch [deg]` vs bare radians refused ("units differ"), vs bare degrees paired |
| heavy-tailed scatter (df 2) | not re-run at 600 s | - |
| U (exponents, arrow, 'nan' cells) | mostly fixed | report axis without +1.7e9; but the screen header now says "3.000e-4 – 23.9911 s" (T3-U2) |
| S | slower | see SLOW |

## B. Self-export loop (86 files x 9 copies; rate copies with --no-antialias)
Every format round trip, crop, start-lined shift and 5-rows-removed copy: "Nothing parted" for every file. Still parting:
- **bench/pump_run_08.parquet --rate 18.5185 --no-antialias**: "Pressure parted first (between 235.6 and 243.1 s)",
  measured, **spread**, "largest A - B 0 at 0 s". Data: max |B - interp(A at B's times)| = 9.7e-7 (the written precision):
  identical. T3-W6.
- **engine_dyno/runup_vibration.csv --rate 740.74 --no-antialias**: "block.accel parted first (between 11.27 and 11.52 s)",
  spread, largest 0. Identical by construction (np.interp). T3-W6.
- **simulation/process_plant.h5 --rate 0.3704 --no-antialias**: "plant/heater_kW parted first (between 11.6 and 36.4 s)",
  spread, largest 4.98e-10. Identical. T3-W6.
- Shifted +12.345 s, `--align aligned`: the shift is NOT found where it is a large share of the run - can_bus
  vehicle_start.blf/.mf4 (17.6 s overlap of 30), engine_dyno (7.6 of 20), nav_fault/fault.csv (24.7 of 37), serial
  link_columns: 15 signals "parted first (between 12.35 and 12.44 s)", a cascade, and state lines that each say "B switches
  to it ... 12.4 s later". Data: an exact copy moved 12.345 s. T3-M2.
- ballistics/firing_table.csv: refused as a table (fixed). Homework, montecarlo, servo shifted: "do not overlap" (right).

## WRONG ANSWERS (new)

### T3-W1. A calibration bias present from the first sample is found only from ~3.5 x the noise (regression)
- `xfail:test_a_bias_from_the_first_sample_is_found`. White noise 0.01 in both (sigma(A-B) 0.0141), 6000 samples, B + k x
  0.0141 for the whole run: k = 0.5, 1, 2, 2.5, 3 -> "the same" in 5 of 5 seeds; 3.5 and 5 -> found at 0.0 s. Quantised
  (q 0.01, noise 0.004): 2 x -> the same. The same offset appearing at 30 s is found at 1 x (29.9 - 30.0 s).
- Real: run_012 vs run_013 EngineTemp - A 0.33 - 0.41 above B for the first 5 s (standard error 0.01 - 0.02), decaying to
  0.02 at the end: the second pass said "EngineTemp parted first (between 0.01 and 0.89 s)"; now "The same in the range
  (1): EngineTemp [°C]". Also pump_07/08 Current (-0.4 from the first sample, 4 x the noise of A - B): was "between 0.02
  and 5.26 s", now "between 0 and 67.89 s".
- Cause: beeb6c5 "the mean rule needs a change". docs/two-runs.md still says "a shift held for a few thousand samples is
  found from about 0.7 times the noise". The commonest real difference between two sensors.

### T3-W2. One run that starts shaking more is "the same"
- `xfail:test_one_run_that_starts_shaking_more_parts`: B's white noise 0.01 -> 0.1 from 30 s (a failing sensor, a loose
  mount): the same in 5 of 5 seeds (x 3: the same; A 0.01 vs B 0.03 from the start: the same; vibration 0.05 vs 0.08
  at 40 Hz: the same). docs/two-runs.md: "a measured pair parts ... by its scatter (one run starts shaking more)". The second
  pass found such scatter growth (10 of 10). Cause: the noise of A - B bounded by what each run's own scatter explains.
  Whether a noisier sensor is "a difference" is a decision - but the docs promise it is, and an oscillation is.

### T3-W3. Noise that comes and goes alike in both runs parts where it stops
- `xfail:test_noise_that_comes_and_goes_alike_in_both_runs_does_not_part`: a motor on 10 s / off 10 s, white 0.05 when on,
  1e-4 when off, independent in A and B -> "x parted first (between 39.74 and 40.06 s)", measured, level, largest 0.27,
  5 of 5 seeds (0.01 / 1e-4: 5 of 5; 0.05 / 1e-3: 5 of 5; 0.05 / 0.005: 0). Rest-then-motion with noise ~ |velocity|,
  3 s of rest: no false parting (0 of 30). The quiet windows set the noise.

### T3-W4. A periodic signal is left out as a "heartbeat" even when the runs differ (old, missed by both passes)
- `xfail:test_a_periodic_signal_that_differs_is_compared[stops|period|levels]`: a relay toggling every 1 s in A that
  stops at 30 s in B; 0.5 Hz against 0.55 Hz; 0..1 against 0..2; a command repeating 0 / 10 / 20 against 0 / 10 / 25 ->
  "Nothing parted ... every signal compared stayed within its threshold" / "Left out (1): relay (heartbeat)".
- Cause: `prepare` skips a pair when EITHER run is a heartbeat (`firstchange.uninformative`: <= 3 values switching at a
  steady period). A dead heartbeat is a fault; a periodic test command is common.

### T3-W5. A lasting offset on two rates is swallowed by the curvature allowance
- `xfail:test_a_lasting_offset_on_two_rates_is_not_swallowed_by_the_curvature_allowance`: noise free, 100 vs 30 Hz (or
  10 Hz), 6 decimals, B + 1e-4 from 30 s (100 written steps) -> "the same", threshold 1.6e-6 (1e-3: found at 30.4 s). At the
  slow run's own samples the fast run is known to ~1e-8. The threshold shown (1.6e-6) hides the allowance (~2e-4).
  A peak clipped by 0.1 % is the same at 100/10 Hz (found at 100/30), a 0.3 s bump of 0.01 is found - acceptable.

### T3-W6. A noisy signal against its own linear resampling parts by its scatter, with a largest difference of 0
- `xfail:test_a_noisy_signal_against_its_own_linear_resampling_does_not_part_by_its_scatter` (the example file +
  np.interp at 18.5185 Hz; 15 Hz too): see B. The item's peak ratio is 0.599 - a parting below its own threshold (the
  invariant of 6ec9f9c, again). A synthetic sine + white noise resampled the same way does not part - it is in the pump's
  data (its 2 s hole at 300 s / its noise colour).

## MISLEADING
### T3-M1. "Copies until t" while the same answer says they differed before t
- `xfail:test_copies_until_a_moment_never_differed_before_it`: B = A with two single samples +0.5 at 10 and 20 s, own
  noise from 40 s -> "x: A and B are copies of each other until 40.01 s", "largest A - B -0.5 at 10 s", "Differs for single
  samples ... (2 times, first at 10 s)". Real: serial_link day2 "rx_byte: copies until 0.1077 s" with "(13 times, first at
  0.03053 s)"; channel "tx_byte: copies until 8.202 s" with "(11 times, first at 3.001 s)" - on the screen (the row's note
  "copies of each other until here; differs for single samples 11") and in the Hebrew report too.
- When "copy" is said: only for measured pairs that were sample-identical (noise-free sims parting are "parted", a constant
  that changes is a state line, shared noise + step is "parted") - that distinction is right and useful.

### T3-M2. A shift that is a large share of the run is not found
- See B (CAN, dyno, nav_fault, link_columns shifted 12.345 s): many partings, a cascade, state lines each "12.4 s later",
  no "B is A, 12.3 s later". Found on the flights (246 s) and gnc (240 s). Also no shift found on 1 Hz / 0.5 Hz signals
  (60 samples) shifted 0.37 s; a clock 0.1 % fast at 100 Hz: "drift ... rate 0.00102" (right).

### T3-M3. Smaller
- pump_07/08: "RPM, Flow, Current, Pressure parted first, together (between 0 and 65.25 s)" - RPM and Flow are bit-identical
  until 30 s (d = 0 exactly), RPM's row "between 3.94 and 57.18 s"; a range that starts where the two runs are exactly
  equal.
- Short notes on honest heavy-tailed noise: Student t df 3 in both: "Differs for single samples ... pressure (10 times)" in
  10 of 10 seeds (white, Laplace, quantised, two rates: none).
- The screen's headline "The runs are the same: no signal parted" when B has a 2 °C glitch at 30 s and two more samples -
  the short notes are only inside the folded "The same (2)" list (the CLI prints them).

## UGLY
- T3-U1. 200+ character names: the screen's headline, account and "The same" list run past the panel's edge (clipped;
  English to the right, Hebrew to the left) - two names that differ only at the end ("output" / "other_output") cannot be
  told apart; in the Hebrew PDF the names run off the page's left margin and a wrapped name interleaves with the Hebrew
  words in the account's cell. The heat map shortens in the middle (good).
- T3-U2. The screen's range header "link_run1.csv against B · link_run2.csv · 3.000e-4 – 23.9911 s" and the heat map's
  first tick "3.000e-4" (the CLI and report say 0.0003).
- Threshold "crossed 1.585e-6" wrapped as "1.585e-" / "6" in the ranking.

## SLOW
- 300 x 100k one grid: first 10.4 s (second pass 7.1 s, +46 %), re-ask 0.0 s, k = 6 3.0 s (2.2 s); two rates: first 22.9 s
  (17.2 s, +33 %), re-ask 0.0 s, k = 6 9.2 s (5.6 s, +64 %).

## Limits (stated or acceptable)
- B + 1e-6 on values written with 6 decimals: one written step, the same (right); with %.10g / %.4g every real difference
  near zero (1e-6 on a decay to 6e-6, on a sine crossing zero) is found at the right sample.
- 1 Hz signals shifted by 0.37 s (under one sample): no shift said, partings at 0 (noise free) - a sub-sample shift.
- 1 random walk in 20 told as a parting (now in docs).
- A file against its SMOOTHED lower-rate export may part (decision, stated).

## D. Example pairs that moved (vs second pass)
- r012_013: "DriveMode switched first (2.2 s)" - EngineTemp's real initial offset lost (T3-W1, worse).
- r012_014: "RPM, EngineTemp, Throttle parted first (between 0 and 2.14 s)" (was RPM 0 - 0.15 s) - wider.
- pump_07_08: "RPM, Flow, Current and 1 more parted first (between 0 and 65.25 s)" (was "Current 0.02 - 5.26 s") - worse.
- invest_payload / props: tie windows back to 0 - 0.3 s (truer).
- copter_vs_A: "XKF4[0].SH parted first (137.6 s)" (truer: first sample off 0.03 is 137.612).
- channel / serial_day2: "copies of each other until 2.008 / 0.1077 s" (serial: false - T3-M1).
- homework, sim_flight_auto, bridge, gps_nmea: windows moved by tenths; nav_fault, gnc, uav, flights: unchanged.
