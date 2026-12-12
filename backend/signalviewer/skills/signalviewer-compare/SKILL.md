---
name: signalviewer-compare
description: Compare runs with Signal Viewer - a new run against a golden run with tolerances (absolute, percent, time shift, share of samples allowed outside), a simulation against a flight or test with automatic time alignment, navigation objects (positions, velocities, attitudes) against a reference with errors and statistics, and families of similar signals. Use when the user asks whether two runs agree, how far a model is from reality, or how far two navigation solutions differ.
license: MIT
---

# Compare runs

Find the command as the `signalviewer` skill says.

## A run against a golden run

```bash
signalviewer-cli compare GOLDEN RUN... [--signals "A, B"] --tol-pct 2 [--tol-abs X] [--tol-time S] [--allow-outside PCT] --json
```

Every signal both runs have, the most different first: RMS and largest difference, correlation, pass / fail. A
sample passes within the larger of `abs` and `pct` of the golden value; `--tol-time` lets a run be that much early
or late. Every sample of both runs counts (a 5 ms excursion fails). Per-signal tolerances in a file:

```json
{"default": {"abs": 0.5}, "signals": {"Speed": {"abs": 1.0}, "RPM": {"pct": 3, "outside_pct": 1}, "Gear": {"skip": true}}}
```

(`--tolerances tol.json`; `{"as": "name in the run"}` pairs signals named differently.)

## A simulation against a test

Two clocks and two naming habits: `--align auto` lines the run up by cross-correlation (`--align-on NAME`, or
`--align SECONDS`), names match with or without their unit. The shift found is the first line of the answer.

## Navigation objects

```bash
signalviewer-cli objects FILE --json                     # the objects found (position, attitude, velocity) and why
signalviewer-cli compare-objects FILE --ref REF --objects "A, B" --what position,velocity,attitude --frame ned --json
```

Errors per component in the chosen frame (`ned`, `enu`, `ecef`, `lla`, `track`), horizontal / vertical / 3D, speed,
roll / pitch / yaw (wrapped), with RMS, mean, largest and when, 95th percentile. `--tolerance position=2m,attitude=1deg`
gives pass / fail (exit 1). Two files: an object is `file:name`. `--csv`, `--stats`, `--map map.png`, `--report r.html`
write the results. Similar signals (nav1 / nav2): `signalviewer-cli compare-similar FILE --json`.

## Try it

```bash
signalviewer-cli compare examples/run_012.csv examples/run_013.csv --tol-pct 5
signalviewer-cli compare examples/sim_vs_flight/flight_attitude_doublets.bin examples/sim_vs_flight/sim_attitude_doublets.mat --tolerances examples/sim_vs_flight/tolerances.json --align auto
signalviewer-cli compare-objects examples/ardupilot_lanes.csv --ref POS --objects "XKF1[0],XKF1[1]" --what position
```

## Tell the user

Which signals agree and which do not, by how much and where (the time of the largest difference), the alignment
used, and the tolerances. A picture of the worst signal helps: `plot` both files' signal over its window.
