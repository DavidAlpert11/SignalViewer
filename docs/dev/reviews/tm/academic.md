# Academic (lecturer, control & aerospace) - round 1

Needs: a verdict I can check (criterion, threshold source, how the metric is computed: reference time, initial value, band, window); reproducibility (hashes, versions, settings, command, results.json); honest coverage + quality gate; resolution and uncertainty (sample period beside timings; significant figures to resolution); teaching value (theory / sim / measured side by side).

Works: answer first; hw requirements "judged on every sample", compact table + plot per failure; the drawing-reduction statement; the chain table (most rigorous, buried last).

Bothers: two time bases in one row ("settles after 1.73 s counted from 1 s" next to "first failed at 2.73"; overshoot at 1.74 s vs 0.74 s from the step); "step 0.001 -> 1" (initial value estimated, method not said); "steady-state error 0.005475" (window not stated; false precision); copter's "2 errors" from undeclared criteria; RATE.Y overshoot 77.5 % - step detection on manoeuvres that were never designed steps; one event counted many times (137-143 s vibration/clipping/spikes/errors - invites tuning the PID for a vibration event); vacuous passes (CTUN.CRt self copy, actuators without feedback "sound"); cosmetic precision (-4.712e-09; delay "0" vs "—"; 0.04 s = one sample at 25 Hz - say so); data quality not a gate (gust 6.7 % NaN, 20 s gap, nav ✔ and also "off up to 12.5 m"); mixed counts; "What to look at" with 22 bullets; Hebrew "120.800", "1 נכשלו".

Agrees: one vocabulary; Not evaluated never a pass; threshold source; quality gate; coverage + method above details; statistics to appendix; one builder; results.json; verification vs investigation split (engine dyno = investigation, no verdicts).

Would change: NO Fail without a declared criterion (requirement, profile, thresholds file) - heuristics (name-matched pairs, step detection) = observations; Marginal at a fixed 10 % arbitrary (base on measurement uncertainty, else off); severity from requirement/profile only; sim vs test verdict only against acceptance thresholds declared beforehand (report metrics otherwise); Cpk only with >= ~30 runs and a stated distribution assumption.

Missing: metric definitions (step-start, initial/final windows, band basis); sample resolution beside timings; clustering findings into events; a model/theory column when a simulation is paired; grading (campaign over student submissions with the same checks.json; stable results schema with requirement ids).

Defer / unnecessary: seven profiles before the core is right (generic + one flight profile first); slides; automatic recommendation lines (hand out the answer, can be wrong).

MUST: (1) every row: criterion, measured, margin, source, metric definition + reference time; one time base per report (say "from the step" or "absolute"); (2) no Fail / error without a declared criterion; (3) reproducibility block (hashes, versions, settings, CLI command, results.json); (4) coverage + quality gate (Not evaluated / Inconclusive with reason; partial never "sound"); (5) sample period beside timing results; significant figures to resolution.
NICE: theory / sim / measured columns + fitted zeta, wn; findings clustered into events; per-requirement plot with limit band and reference time; batch grading CSV (student x requirement); LaTeX/PDF numbered tables / figures.
Can live without: regression, Cpk, slides, vehicle "at a glance" numbers, per-state means, statistics table outside the appendix.

Opening: title (files, short hash, date, app version); verdict badge + counts ("FAIL - 2 of 4 requirements not met (✔2 ✖2 ?0 –0); all evaluated"); how checked ("4 requirements from checks.json (R1-R4); times from the step at 1.000 s; data 100 Hz (±0.01 s); no data-quality issue"); failures max 3 ("R1 Overshoot ≤ 10 % · 20.2 % · margin −10.2 pts · at t_step+0.74 s · [plot]"); not evaluated / inconclusive one line even when "none"; observations collapsed ("13 observations (no criterion): 1 event at 137-143 s ...").
Folded: results (row -> plot, numbers, metric definition); coverage; method + criteria; data quality; conditions + scenario; details by area (labelled observations unless a criterion exists); appendix. Headings as short questions ("Did it meet the requirements?").
