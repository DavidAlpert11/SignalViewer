# expert - is what the app claims true?
v1.62.0. 60 s, 100 Hz CSVs of known truth from `expert/make.py` (data in `expert/csv/`; pictures `expert/NN.png`). "Direct call" = I called the backend function from a script (`rates.py`, `rates2.py`), not the screen.

**Answer.** The numbers are right; the sentences around them often are not. On noise with neutral names the app stays quiet, as it should. On the *same* noise named `pitch_ref`/`pitch` it warns of three loops that do not follow. A recording with five real faults scores the same as its clean twin. One pair of runs gets three verdicts in three places.

## Claims against truth
| # | Claim (exact words, picture) | Truth | Verdict |
|---|---|---|---|
| 1 | Neutral noise: "nothing judged yet" (03); report "found nothing to judge" (05) | six unrelated noises | right |
| 2 | Same numbers, new names: "pitch stays away from pitch_ref – RMS error 3.02 (40 % of its range), worst 8.62, lasting offset -5.17", also x and roll (07c, 08r) | unrelated; correlation -0.006, 0.04, 0.002 | arithmetic right, **claim unfounded** |
| 3 | White noise against white noise: "stays away… 31 %" (09c) | unrelated | **unfounded** |
| 4 | Spike 12.34 s; "holds 99.309 from 20 to 26 s"; gap 2.51 s at 47.99 (10c) | exactly these | right, good |
| 5 | Unit jump m→ft at 40 s (×3.28); drift +2 °C (40 σ) | both real | **missed** by Checks and report; nothing says they are not looked for |
| 6 | "accel_mps2 oscillates at 0.3 Hz", a ⚠ in the clean and the faulty file (11c, 10c) | its normal motion | true, not a fault |
| 7 | "msg_counter oscillates at 0.383 Hz – 163 peak to peak" (12c) | 0-255 counter wrapping at 0.391 Hz | **wrong** |
| 8 | Constant, step, quantised level: silent | normal | right |
| 9 | Two noise realisations, Compare: "differs by 3.23 % RMS on average · most in pressure_kPa", Same 0 (21) | no difference | **misleading**: it ranks noise ÷ range |
| 10 | Same pair, Investigate: "The runs are the same" (22) | right here | overclaims, see 11 |
| 11 | Run with a constant +0.1 m/s on speed: "The runs are the same"; Compare "most in pressure_kPa" (60) | real offset, about 28 standard errors | **wrong, twice** |
| 12 | +3 m/s for 33-38 s, Investigate: "speed_mps parted first (between 32.99 and 33.01 s)" (31) | exactly | **right, excellent; honest ±** |
| 13 | Same pair, Compare: speed_mps 91.9 %, "Close"; Different 0 (30) | 15 σ for 5 s | **misleading** |
| 14 | What changed on noise: "ch_b ↓ 8.7× -7.13 s" (43) | random walk, nothing happened | **unfounded** |
| 15 | Toast: faulty against clean file, "temp_degC 0.802 higher" (50) | true, but distance_m is 42 higher and not named | **missed the biggest** |

## Two places, two answers
- Runs A/B: Compare "Same 0, Close 4"; report "1 the same, 3 with small differences"; Investigate "the same (4)". pressure_kPa differs by 5 % in Compare, 5.63 % in the report.
- Runs A/C, speed_mps: "Close" in Compare, "differ a lot" in the report. The report ends the difference at both 38.4 and 39.0 s (truth 38.0).
- Faulty file: "4 findings" (panel), "3 findings" (strip and badge), "1 outside of 1 looked at" (report), "0 problems, 1 warning" (history).
- Noise pairs: amber "3 findings" directly above green "Nothing found: 6 signals checked" (07c).
- Case card "nothing changed" beside "6 signals: 1 changed" (43). A bug; cause not traced.
- Pitch, one report: "lasting offset -5.17" and "Mean error -1.829". The first is the last 10 % of the run; not said.
- Investigate "18 ×" its threshold; the report's own figures (3.936 against 1.103) give 3.6 ×.

## ±, units, rounding, green
- Alignment: "A moved by -0.00013 s" (23): no ±, truth 0, samples 0.01 s apart. Say "0.000 s (less than one sample)".
- "Usual level read from 7.105e-15 – 11.998 s" (43): should be 0.
- "40 % of its range" is the 1-99 % span of both signals together, not a range the reader can find.
- Statistics match numpy, in the Inspector (one signal checked) and the report (six).
- Green means only "no missing values, gaps or time-stamp problems". Its bold "Nothing found" reads as "healthy", also on pure noise.
- The plot draws a straight line across the 2.5 s with no data (50).

## The worst three, and what to say instead
**1. A loop failure made from names** (2, 3). `autocheck.pair` warns at RMS > 20 % of the span or end offset > 5 %, and never asks whether the two are related. Unrelated white noises give about 30 %. Direct call: 200 of 200 unrelated white pairs warn, 99.5 % of random-walk pairs. Test the relation first: best correlation over a lag, with slow drift removed (two random walks correlate by chance). If there is none, no ⚠:
> **pitch does not follow pitch_ref at all (correlation 0.0). Paired by name only - are they a pair?** [Yes, check the loop] [Not a pair]

If there is one:
> pitch follows pitch_ref with an error of 3.02 RMS (40 % of the span of both); mean of the last 6 s: -5.17.

**2. Real faults under a normal sine** (4-7). The report's "What stands out" names only the 0.3 Hz sine; spike, frozen sensor and gap come later as "Special moments". History shows the clean and the faulty file alike: 0 problems, 1 warning. Causes: two separate finders (`autocheck`, `overview`) and only the first feeds headline and history; the oscillation rule is ≥ 60 % of the movement at one frequency over ≥ 8 cycles, with no test for a counter; "looked at" counts findings, not checks. Report headline:
> **3 likely faults: no data for 2.51 s from 47.99 s (all signals) · pressure_kPa frozen 20-26 s · accel_mps2 spike at 12.34 s.** Also seen, not a fault by itself: accel_mps2 is periodic at 0.3 Hz.

Green card:
> **Time stamps and samples: no problem in 6 signals.** Also looked for: spikes, frozen values, oscillation, command following. Not looked for: slow drift, a change of units, wrong scale. Limits: none set.

**3. Compare measures noise and calls it difference** (9-11, 13). Similarity is 100 - RMS ÷ range; ≥ 99 Same, ≥ 90 Close (`ComparePanel.bucketOf`). Noise alone costs 5 %, a real 5 s fault 8 %. Investigate already has the right yardstick (each signal's own noise): use its verdict everywhere. For A/B:
> **No difference larger than the noise in 4 signals.** Not proof that they are equal: a constant offset smaller than about one noise σ (speed_mps: 0.2) would not be seen.

(Direct call: 0.5 σ found in 0 of 30 runs, 1 σ over the whole run in 30 of 30.) For A/C:
> **1 of 4 signals differs: speed_mps, 33.0-38.0 s, B higher by 3.0.** The other 3: only noise.

Also: the toast (15) hides a signal when its mean moved less than its own std (`history.changes`), so a unit jump hides itself by inflating the std. Compare with the *earlier* run's std. What changed (14) calls the baseline's scatter "usual noise"; direct call: 62 % of random walks "changed".

## What we do not know that we do not know
1. The false-alarm rate of each rule. A noise file per rule in the tests would give it.
2. The smallest fault each check can see.
3. Whether loops with a plain delay are accused: by direct call, a perfect loop 1 s late on a slow sine is warned for its "lasting offset -1.21".

**Not covered:** the *Found in* strip never appeared by itself on my files (only a *Command and response* button); limits, a tolerance, Hebrew and Similarity details were not tried. One noise seed per file on screen.
**Leave as it is:** Where two runs parted, "observation, never a Fail", the spike / frozen / gap finders, the statistics.
