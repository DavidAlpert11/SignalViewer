# Unknown unknowns in *Where two runs parted* - findings (iv-unknowns, 2026-12-18)

Each: what / smallest reproduction / said against true / how bad / where the cause seems to be.
Strict xfails with the same reproduction: `backend/tests/test_divergence_invariants.py` (named below as `xfail:<test>`).
Paths relative to the repository; derived files were made with `signalviewer-cli export` into /tmp/unknowns/derived.

## WRONG ANSWERS

### W1. A joined recording is compared only in its first file
- Repro: `xfail:test_a_joined_recording_is_compared_in_all_its_files`; with the store: A = run_012 + run_013 (offset 60 s),
  B = run_012 + run_014 (offset 60 s), `/api/divergence {runsA:[a1,a2], runsB:[b1,b2]}`.
- Said: nothing parted, range 0 .. 119.99 s. True: 013 and 014 differ from their first second (r013_014 alone parts at 0-2 s).
- Cause: `investigate_runs._names` maps each name to the FIRST run that has it; `src.signal(f"{a_names[n]}/{n}")` reads
  that file only, while `_span` covers all files. (If a joined recording can never hold one name in two files - only
  split-by-signal groups like gnc_split - the request should refuse such a list rather than answer for half of it.)

### W2. A state with texts in one file and codes in the other parts at the first sample (a file vs its own copy)
- Repro: `signalviewer-cli export examples/run_012.csv --out r.parquet` (also `.mat`, `.csv --rate 50`, `.h5`);
  `signalviewer-cli parted examples/run_012.csv r.parquet` -> "Where to look first: DriveMode switched first (0 s) /
  DriveMode is #0 in B from here, where A has IDLE". Same on copter_flight.bin vs its .h5 / .parquet export (MODE.Mode,
  MODE.ModeNum, EV.Id "#10 vs ARMED"). `xfail:test_a_state_read_as_codes_in_one_run_is_not_a_parting`.
- True: identical data. Also any sim (.mat, numeric mode) against a log (text mode).
- Cause: `investigate_runs.pairs` calls `divergence.by_text` when EITHER side has labels; a code without a label becomes
  "#0". Fix idea: one side without labels -> compare codes (or read its codes through the other's labels). Contributing:
  `export` writes a text state as its codes, losing the texts (outside the analysis).

### W3. Epoch clock: the run that switched is told wrong, the other run's switch lost
- Repro: `xfail:test_a_state_switch_is_told_the_same_at_epoch_times`; files: run_012 / run_013 with Time + 1.7e9
  (`parted run_012_epoch.csv run_013_epoch.csv`): "DriveMode is IDLE in B from here, where A has ACCEL" (plain clock: "ACCEL in
  A ... B switches to it at 2.55 s, 0.35 s later"); Gear: "A steps to it at ..., 39.8 s later" (plain: 0.31 s).
- Cause: `divergence_story._state.before()` reads `t - 1e-9` - below float64 spacing at 1.7e9 (2.4e-7 s). Use a
  relative step (or the previous sample index). The invariant suite found everything else exact at +1.7e9.

### W4. Values that differ completely are "the same" (threshold above the signal's whole range)
- Repro: `parted examples/channel/link_run1.csv link_run2.csv` -> "Nothing parted" (thresholds 302 and 630 on bytes
  0..255; the streams differ from 2.0 s / 3.0 s). Same `serial_link/link_tx_rx.csv` vs `_day2`. Minimal:
  `xfail:test_values_that_differ_completely_are_never_the_same` (random bytes, B's other random bytes from 30 s).
- Cause: measured regime reads the "noise" from a signal whose every step is as large as its range. A threshold >= the
  range should say "cannot be judged" (a status), never "same".

### W5. One signal recorded at two rates "parts" (no difference in the data)
- Repro: `xfail:test_one_signal_recorded_at_two_rates_does_not_part` (a step + decay at 100 Hz and 5 Hz, aligned: parted
  19.81 s). Real: `parted examples/copter_flight.bin examples/folder_of_flights/X8-A_2026-09-02.bin` - RATE.RDes 52.45 s,
  ATT.DesPitch 63.09 s, CTUN.CRt / DCRt 197.69 s "noise free, parted": the commanded values are IDENTICAL in both flights
  (same profile), only 25 Hz against 5 Hz (A's peak falls between B's samples: A 197.692 = -0.764, B 197.612 = -0.712,
  198.012 = -0.663). Also sin(2t) at 100 Hz vs 5 Hz parts at 0.27 s; sin(t) 25 Hz vs 2.5 Hz parts.
- Cause: a noise-free signal sampled coarsely reads as `measured` (its curvature counts as noise) and the level rule uses
  plain interpolation; the "anywhere between two samples, widened by its bend" allowance (300ee2a) covers only the
  sample-by-sample and spike rules. In the noise-free case the bend widening misses an extremum between samples.

### W6. "From each one's start" moves a run by the phase of its first sample
- Repro: `xfail:test_the_same_signal_sampled_at_other_moments_does_not_part_from_the_start`: the same smooth signal, both
  irregularly sampled (first samples 0.0007 s and 0.0201 s): A moved by 19 ms, "x parted at 0.020 s".
- True: identical. Real logs (CAN, event-driven, slow messages) never start at the same phase; the default lining up
  introduces up to one period of shift, IV10 does not catch it (too small / one signal).
- Cause: `investigate_runs._shift` start alignment = difference of first time stamps.

### W7. "not a number in B from here, while A has them" where A has ended
- Repro: `xfail:test_no_data_is_told_only_while_the_other_run_has_data`; real: copter_flight.bin vs its own .h5 / 25 Hz export:
  "246.1 s BARO..., and 17 more: not a number in B from here, while A has them" - A's 2.5 Hz signals end at 246.012.
- Cause: `divergence_story._nodata` does not check the other run still has samples (an export pads slow signals with NaN to
  the common end).

### W8. A vector's line names components that did not part
- Repro: `parted examples/gnc_split/nominal_nav.csv examples/gnc_split/faults_nav.csv` -> "170 s ins.vel (n, e, d) parted first"
  while ins.vel.e / ins.vel.d are in "The same". `xfail:test_a_vector_line_names_only_the_components_that_parted`.
- Cause: `vgroups[].label` is the whole vector's label (`vector_groups`), printed even when `names` holds one component.

### W9. Re-saved through `export`: angles interpolated through 180 degrees
- Repro: `export examples/copter_flight.bin --out c.h5` (or `--rate 25`); `parted copter_flight.bin c.h5` -> "GPS[0].GCrs parted
  40.13 s, largest 180". The export interpolates GPS course (2.5 Hz) linearly onto the 25 Hz base across the 0/360 wrap.
- Where: export (`Recording.table` / `align_to`), not the analysis. Also: .h5 export renames "[m/s]" to "[m_s]" (22 signals
  then unpaired, listed only in "only in B"); export writes text states as codes (W2).

### W10. A gap in one run is compared as a straight line across it
- Repro: run_012.csv with rows 30 .. 35 s removed (`r012_gap.csv`): `parted run_012.csv r012_gap.csv` -> "RPM parted between
  30.53 and 31.95 s, largest -212.8 at 32.54 s" - inside the gap, where B has no sample at all; no "no data" line.
- Cause: the union grid interpolates B linearly across the 5 s gap (`divergence.difference` / `_on`); `_nodata` tells only
  NaN stretches and a run that ends, not a gap between samples.

## MISLEADING

### M1. An integrated quantity is always "where to look first"
- Every pair of flights (`folder_of_flights` A vs A, B vs B, A vs B, copter vs A): "BAT[0].CurrTot, BAT[0].EnrgTot parted first
  (between 0.412 and 12 s)", largest difference 0.0002 Ah (0.03 % of range) - the integral of each run's independent
  current noise is a random walk. By the IV5 decision ("drifting sensors DO part") this is a parting; the headline then
  names it first in every real flight pair, above the real event (vibration, GPS glitch).
- Two flights of different vehicles/days (AvB): only CurrTot/EnrgTot parted - "the same" for everything else, which here is
  true (the generator flew the same profile) - a real pair of flights would not be.

### M2. "What differs in the inputs" lists dates
- `GPS[0].GWk 2434 / 2435` (GPS week) in every flight pair; `RMC.date [d] 9839 / 9635` and `GGA.geoid` in the NMEA pair.
  A date / week counter is constant within a run and differs between runs by definition - it is listed as if it were the
  parameter changed. Cause: `investigate_runs.inputs` (any constant that differs).

### M3. A copied signal counts twice in the cascade
- `xfail:test_a_copied_signal_does_not_make_a_cascade`: param_change with tank.level copied -> "3 of 5 signals not yet apart
  part within ...: the cascade". Real logs carry copies (BAT.Volt / VoltR, CTUN.CRt / DCRt identical in copter_flight).

### M4. An identical moving bystander turns a shift that explains everything into "some"
- `xfail:test_an_identical_bystander_does_not_weaken_a_shift_that_explains_everything`: seed 3 (B = A 0.4 s late) plus sin(t/3)
  identical in both: `timeShift.explains` "all" -> "some", `first` = the bystander at 0.4 s (it never parted).
  Real: a common input recorded in both runs (wind, ambient, the setpoint). Cause: `investigate_runs.time_shift` re-judges the
  "still same" voters lined up by the shift and counts them in `partedWith`.

### M5. Swapping A and B changes who starts the cascade
- `test_swapping_a_and_b...[nav_fault]` (strict xfail): A,B tells "35.46 s imu.r ... parted" + "cascade 35.48 s (6)";
  B,A with reference B tells "cascade 35.46 s (7, imu.r in it)". Ties at one time, ordered by the runs' order.

### M6. Held (sample-and-hold) values read as a jump and a limit
- uav_flight vs uav_flight_windy: "89 s ATT.Yaw rests on its lower limit 18.1 in B only" - a heading held for 8 s that is B's
  minimum; "119 s GroundSpeed jumps in B only: 53.08 -> 54.92 (A's largest step 0.33)" - B's ground speed is a 1 Hz value
  repeated at 10 Hz. Minimal: a 1 Hz held sine against the smooth one -> `jump` at 1 s and `limit` at 5 s (the held peak).

### M7. "Left everything A did" depends on the window
- Cropping both runs around the partings adds "outside" lines the whole run does not have (seeds 1, 5, 9, 22; times
  unchanged). True of the window, false of the recording; a user who exported "the interesting part" gets a stronger claim.

### M8. A table that is not a time series is analysed as one
- `parted examples/drones/drone_a.csv drone_b.csv` (a Sweeps table: first column Kp, 99 % repeated values) -> "wind switched
  first between 0.5 and 4.55 s". Nothing says the "time" is not a time.

### M9. A cropped copy with `--from-zero`: the shift is not found, everything parts at 0 s
- `export run_012.csv --t0 20 --t1 60 --from-zero`; `parted run_012.csv crop.csv` -> every signal parted at 0 s, no shift
  said (20 s in a 40 s overlap: beyond the shift search's quarter of the overlap). With `--align auto` the matching picks
  -14.99 s and IV10 then finds the other 5.01 s ("A is B, 5.01 s later"); the story also has a state line at -0.02 s, before
  the range starts (0 s). Without --from-zero (copter cropped 50..200, uav 100..400) the shift IS found (49.6 s, 100 s).

### M10. A time going back in a CSV was sorted silently (FIXED here, loader)
- A clock reset 5 s back at 30 s: rows sorted, the two halves interleaved -> "Throttle, Speed, EngineTemp parted 24.8 s".
  Now said on the progress line (`[!] ... the time goes back 1 time(s), by up to 4.99 s ...`), from the cache too.

## UGLY
- U1. Epoch clock: every time printed "1.7e+09 s" ("between 1.7e+09 and 1.7e+09 s", "the whole overlap: 1.7e+09 .. 1.7e+09 s").
  `xfail:test_times_on_an_epoch_clock_are_told_to_the_second`. CLI `_t`/`_num` (.6g/.4g), the parts' `tsec`.
- U2. Values far from zero printed with 4 digits: "GPS[0].Lng left everything A did: 35.64 (A stayed within 35.64 .. 35.64)",
  "gps.lon jumps in B only: 34.87 -> 34.87".
- U3. No common names - the hint misses the commonest cases: `sim_vs_flight` (.mat names without units vs .bin "[deg]"):
  the shipped *sim vs flight* example cannot be compared at all, the message says nothing about the unit suffix;
  `multirate/recorder.h5` "BARO/alt" vs "BARO.alt" (separator); `ballistics` model.* vs met.* - one odd name
  ("met_impact") kills the prefix hint (`_affix` needs EVERY name to share it).
- U4. `changed`: "ATT.Yaw 9.94e+14 x noise" (strength over a zero noise), uav_flight_windy 40..50 s.
- U5. RuntimeWarnings (overflow in `resolution`'s float32 test and `_decimal_steps`) printed for values of 1e300.
- U6. A few-level signal far from zero read at float32 precision: 1e6 / 1000001 vs 1000001.1 "the same"
  (`xfail:test_a_few_level_signal_far_from_zero_keeps_its_step`; `resolution`'s `single` from one run's values).

## SLOW
- S1. 2000 signals x 20 000 samples: 50 s, 832 MB (500 x 20k: 14 s, 337 MB; 100 x 500k: 36 s, 1.0 GB) - one where_parted call,
  in-memory source (no file reading). Real logs (thousands of signals) are in this range.

## Notes (by design or acceptable, said for the record)
- persist counts samples, not seconds: a 0.15 s mode difference parts at 20 Hz and not at 10 Hz (seed 0, every 2nd sample).
- +1e6 on a 12-decimal noise-free ramp: parts 0.03 s later - the float's precision really changed.
- Byte-identical: a file against itself (copter, servo .mat, dyno csv), CAN .blf vs .mf4, the multirate CSV pair, duplicated
  rows (10 %).
