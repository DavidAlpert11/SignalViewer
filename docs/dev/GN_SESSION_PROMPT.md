# The prompt of the GN round (the same text starts every session of it)

The owner pastes it once; after that each session starts the next one with this same text. Do not edit it per
session: where to continue is in `docs/dev/TASKS.md` (Current state, the GN row).

---

You are working on Signal Viewer (repo davidalpert11/signalviewer, branch main). Read CLAUDE.md and follow it, then
`docs/dev/TASKS.md` (Current state, Open specs), `docs/dev/REPORTS.md`, `docs/dev/SPEC_TEST_METHOD.md` (the agreed
test method, TM) and the skills `sv-flow`, `sv-report-part`, `sv-checks`. The owner writes in Hebrew - answer him in
Hebrew.

**Task: the GN round - "every stage of the chain checked in full" (owner, 2026-12-15), through GN10 (a new version
prepared; the owner asked for a release at the end of this round, so CLAUDE.md's "do not change the version" does not
hold for GN10. He tags; you never tag).**
If TASKS.md has no GN spec yet, you are the first session: copy the spec below into TASKS.md's Open specs, add GN0-GN10
to ROADMAP.md, commit, push, then start GN0. Otherwise continue from where Current state says.

One part at a time with `sv-flow` (report parts also `sv-report-part`; examples `sv-example`; the release
`sv-release`): read the code and every caller first, build, the part's tests and only the e2e files it touches,
CHANGELOG (Next, user-facing), ROADMAP (tick), TASKS (Current state, the part's Status, a Log line), small commits
authored as the owner, pushed to main after each part; fix forward. `git pull --rebase` before every commit and push.

## The spec

**The owner's words (2026-12-15).** The automatic end-to-end report must check every stage completely - all of its
inputs, outputs and modes, and against the truth whenever the recording has one. The app is general: no answer may
depend on ArduPilot or on one vehicle. In particular:
(1) **Navigation** - each sensor against the truth when it exists; the truth against every navigation solution (a
recording often has several: names with `nav`, `xkf`, `nkf`, `ekf`, `ins`, `ahrs`, a raw GPS fix...), and the
solutions against each other.
(2) **Guidance** - every guidance command the recording has, and between mode changes, what changes in the command
chain: an altitude, speed or acceleration command turned into an attitude command, an acceleration command sent
straight to a control surface, and so on. The acceleration loop is checked in every case, whatever fed it.
(3) **Control** - it too has several modes (an attitude loop to a surface command, an altitude or speed loop to the
throttle...); each is checked in the mode it is in control, and the switches between them.
(4) **Mixer** - the conversion in the vehicle and the inverse conversion in the physical model must return the same
values; degrees and radians must never be confused.
(5) **The path** - the flown path against the waypoints that exist.
(6) Recordings that lack parts (a real ArduPilot log has no 6-DOF truth; a SITL recording adds it) must still give a
full report: what cannot be computed says so, with what to record.

**The general answers (the owner, 2026-12-15: "these must be general - it is a general app").** Do not ask him again:
- Thresholds: always through `app/thresholds.py` (defaults < Settings ▸ Events found by themselves < the recording's
  thresholds file) and the profiles; never a constant per vehicle in code.
- Guidance methods: found from the data (which command kinds exist per mode, and the geometry - a leg, a turn at a
  waypoint, a circle, a moving target), never from a fixed list of autopilot modes.
- Open or closed loop in a frequency sweep: found from the data (where the injected signal enters, by coherence),
  never asked.
- Verdicts follow TM: only declared criteria fail; everything the app finds by itself is an observation.

**What exists (read before building - most of it is there).** `svcore/chain.py` (N16) already plans the chain from
names (`chain_names.json`, `plan`) and checks `sixdof`, `model`, `sensors` (each sensor against the truth: bias,
noise, lag, rate, gaps), `navigation` (each solution against the truth, the others, itself, its IMU and the IMU+GPS
track), `guidance` (loops by kind, `path_check` against waypoints and target, the speed weight), `control`,
`actuators`, `mixer` (`mixer_fit`: the matrix fitted from the data, its type, residuals), `mission`; per-mode
judgement (`inactive` when a loop is not in control), `_deg` / `_att_rad` for units. Parts: `[[chain]]`, `[[chain
STAGE]]`, `[[chain method]]`, `[[chain strip]]`, `[[chain identify]]`; words in `app/reportparts_chain.py`. Examples:
`examples/gnc_end_to_end`, `examples/ardupilot`, `examples/sim_vs_flight`. Build on these; one way to do a thing.

**GN0 - Audit first (no code change).** Run the automatic report (`signalviewer-cli report --auto`) on
`examples/gnc_end_to_end`, `examples/ardupilot`, `examples/sim_vs_flight`, `examples/copter_flight.bin`. Write in the
GN spec in TASKS.md a table: one row per check of the checklist below - where it is done today (file:function), what
it reported on each example, or "missing" / "partial" and why. Also: is ArduPilot SITL's `SIM` message (verify its
name in a SITL log) taken as the truth, so a SITL log reaches sixdof / sensors / navigation against the truth? Where
the audit shows a part below is already done or needs another fix, adjust that part in the spec and say so in the Log.
Commit the findings.

**The checklist (every stage, every mode, against the truth when there is one).**

| Stage | Checks |
|---|---|
| Path | every waypoint of the mission (edits uploaded in flight included; non-navigation commands listed, not judged): reached or skipped, order, nearest distance, time, altitude at arrival against planned; each leg's cross-track (truth if any, else navigation); a circle judged against its own centre and radius (today an orbit is "not judged"); the mission's own sanity (legs, height above ground, a turn sharper than the vehicle can fly) |
| Navigation | every solution found (any name the words point to - extend `chain_names.json` / object words, never a list in code); which is active and when it switched (lanes, resets, glitches on the timeline); each against the truth (position, velocity, attitude incl. heading, height: RMS, max, drift over time); against each other; each sensor (gyro, accelerometer, GPS, baro, magnetometer, airspeed) against the truth: bias, scale factor, lag by cross-correlation, noise; without truth: innovations, sensor consistency, the solutions' spread |
| Guidance | every command kind present (position, velocity, altitude, climb, course, lateral / vertical acceleration, attitude); per mode segment: which kinds are active and what the guidance hands the inner loop (the command chain); per mode change: what changed in the chain, the command's jump, settling, chattering, whether the new mode started inside its valid range; the acceleration loop in every segment (commanded against achieved - achieved from the truth, else the IMU rotated to the world frame with gravity removed); each command against its limit and the share of time on it; a moving target: range, closing speed, line-of-sight rate, miss distance, when the data has them |
| Control | the control modes present (attitude -> surface, rate -> surface, altitude / speed -> throttle, energy, direct); each loop in the mode it controls: tracking, P / I / D / FF terms, integrator wind-up, saturation; each switch: integrator reset, command jump; coupling (throttle against pitch) |
| Mixer | the round trip: controller commands -> the vehicle's mixer -> actuator commands -> the physical model's inverse (the model file's geometry / control derivatives) -> forces and moments, which must return the commands within a tolerance outside saturation; without a model, the fitted matrix and its pseudo-inverse round trip; the sign per axis (a positive command gives a positive response); channel order and mapping; under saturation, which axis is given up |
| Across stages | units: every angle-like signal's unit decided from its values and name (deg / rad / centi-deg; m / cm; m/s / km/h) and a finding when two linked signals differ by a unit factor (57.3, 100, 3.6); frames (NED / ENU, body / world, height above home / sea level); angle wrapping (±180 against 0-360, errors computed without unwrap); each signal's time base and the delay between stages |
| Frequency sweeps | a chirp or other injection found in the recording (any signal whose frequency rises through the segment; ArduPilot's System ID mode is one source - verify its messages in a SITL log); per sweep: planned against done, complete, excitation above the noise, linearity (no saturation), disturbances; frequency response (gain, phase), coherence per frequency as the gate (below it: "not reliable" for that band), bandwidth, gain and phase margins when the injection point allows the open loop, effective delay, resonances, repeatability between equal sweeps |

**GN1 - Path against waypoints** (the Path row). **GN2 - Navigation in full** (the Navigation row). **GN3 - Guidance
per mode and its command chain** (the Guidance row; a table *mode segment × command kinds* and one row per mode change).
**GN4 - Control per mode** (the Control row). **GN5 - The mixer's round trip** (the Mixer row; a model file without
a mixer: the round trip is "not checked: the model has no geometry", with what to add). **GN6 - Units, frames and
wrapping across the chain** (the Across stages row; one finding per mismatch, naming both signals). **GN7 - Frequency
sweeps** (the Frequency sweeps row; a new part, e.g. `[[chain response]]`, in the end-to-end report when a sweep is
found; numbers in svcore, every sample). These are not the app's *Sweeps* area (parameter studies) - keep the two
names apart in the strings and the docs.

Each of GN1-GN7: numbers as pure functions in `svcore` on every sample; words in en and he; statuses ok / limit /
doubt / error / inactive / none, and none always says what to record; thresholds through `app/thresholds.py` with
their units in `svcore/thresholds.py` and their rows in `autoSettings.ts` (the `sv-report-part` steps); the chain's
final table and `[[chain method]]` updated; results.json rows per TM; tests on a signal whose answer is known plus a
needle, and a part that finds nothing.

**GN8 - The examples cover every row.** Extend `examples/gnc_end_to_end` (its generator, deterministic) so that every
check of the checklist has something to find: two navigation solutions and a raw GPS, a mode change that switches the
guidance from an acceleration command via attitude to one straight to a surface, a circle, a mixer with a model file
(and one planted degree / radian mix-up), a frequency sweep. Add a SITL-like recording (truth + System ID sweep) if
GN0 shows the existing examples cannot carry it. The example's report (`sv-example`) answers on its first screen.

**GN9 - A real log stays honest.** On `examples/copter_flight.bin` and `examples/ardupilot`: no stage invents a
truth; every check that needs one is "not checked: no truth (record a simulation, e.g. ArduPilot SITL)"; nothing
that was sound before becomes a finding without a reason in the Log.

**GN10 - Release.** `sv-release`: the whole e2e suite, `quick_check`, the version (the next minor after the last one in
CHANGELOG), CHANGELOG highlights, the README / docs review (`docs/reports.md` parts table, `docs/features.md`,
`docs/limitations.md`), pictures of the report if they changed, `[ci]`; then give the owner the tag commands.

Ask the owner only if a check in the table cannot be made general - in Hebrew, short, with the example - and continue
with the other parts while you wait.
