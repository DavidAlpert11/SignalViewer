---
name: signalviewer-compare
description: Compare runs with Signal Viewer - a new run against a golden run with tolerances (absolute, percent, time shift, share of samples allowed outside), where two runs of one system parted (which signals came apart first, in what order), what changed first before a moment, a simulation against a flight or test with automatic time alignment, navigation objects (positions, velocities, attitudes) against a reference with errors and statistics, and families of similar signals. Use when the user asks whether two runs agree, why two runs differ (a parameter or a model version changed), what moved first before an event, how far a model is from reality, or how far two navigation solutions differ.
license: MIT
---

# Compare runs

Find the command as the `signalviewer` skill says.

## Which command

| The user asks | Command |
|---|---|
| Do two runs agree within tolerances? (a verdict, CI) | `compare` |
| Two runs differ - which signals parted first, and in what order? (one parameter or a model version changed) | `parted` |
| Something happened at a moment - what moved first before it? (one recording; `--compare` another beside it) | `changed` |

`parted` and `changed` are the app's *Where they parted* and *What changed*, on the same numbers. **Earlier is a
candidate, not a cause**: where two runs parted shows how a change spread through the system, not what caused it;
say it that way to the user.

## A run against a golden run

```bash
signalviewer-cli compare GOLDEN RUN... [--signals "A, B"] --tol-pct 2 [--tol-abs X] [--tol-range PCT] [--tol-time S] [--allow-outside PCT] --json
```

Every signal both runs have, the most different first: RMS and largest difference, correlation, pass / fail. A
sample passes within the larger of `abs` and `pct` of the golden value; `--tol-time` lets a run be that much early
or late; `--tol-range` (`"pct_range"`) is a percent of how much the golden signal moves around that moment. Three answers in
`within`: `pass`, `fail`, `unknown` - data missing for `missingPct` % of the time: status `error`, exit code 2; say "cannot
tell", never "passed". No tolerance is narrower than the noise (`belowNoise`: it was, and the noise judged). Beside it `noise`
says whether the two are the same at all (`verdict`, `times`, `t` - from when, `delay` - only later in time): report both, a
pass is not "the same". Every sample of both runs counts (a 5 ms excursion fails). Per-signal tolerances in a file:

```json
{"default": {"abs": 0.5}, "signals": {"Speed": {"abs": 1.0}, "RPM": {"pct": 3, "outside_pct": 1}, "Gear": {"skip": true}}}
```

(`--tolerances tol.json`; `{"as": "name in the run"}` pairs signals named differently.)

## A simulation against a test

Two clocks and two naming habits: `--align auto` lines the run up by cross-correlation (`--align-on NAME`, or
`--align SECONDS`), names match with or without their unit. The shift found is the first line of the answer. Without
`--align`, a run that is the golden run shifted in time (several signals agree, and moving it takes their differences
away) is said in that line too - `timeShift` in the JSON, never applied: compare again with the `--align` it gives.

## Where two runs parted

```bash
signalviewer-cli parted A B [--from T0 --to T1 | --event T] [--align start|aligned|state|auto|shift] [--signals "A, B"] [--ignore-below 0.01] [--plot parted.png] --json
```

Every signal both runs have (matched by name), A - B against a threshold of its own: the precision its values are
written with for a noise-free simulation, its noise read from A - B for a measured one. First, **what differs in the
inputs**: `inputs` - the constants whose values differ, of every signal both runs have whatever `--signals` asks
(`name`, `a`, `b`: A's and B's value) - often the parameter that changed - and the names only one run has (`onlyA`,
`onlyB`). Then `ranked`: the signals that parted,
earliest first - `t` (B's time), `tUncertainty` (more than 0: say "about"), the size (`peak.d` = A - B), `by` and
`thresholdFrom` (what found it, what set its threshold), `follows` (the earlier signal whose difference this one
follows, with its `lag`; a null lag: the order only). Signals in one of `groups` are a tie - their order cannot be
told. `same`: never parted; `skipped`: left out, with why. With `--from` / `--to`, the ones already apart at the
span's start are listed under `already`, with when they parted; `--event T` ranks only what parted before a moment
of B. Runs that start at different moments: `--align state --state NAME` (from the start of the same state) or
`--align auto` (the best match of one signal, `--align-signal`). **A shift in time is one of the differences**:
when one shift explains partings, `timeShift` says it (`later`: how much later B is, `uncertainty`, `signals`,
`explains` all / some / none, `partedWith` against `partedWithout`, `first` still parting, `groups` when only some
signals are shifted, `drift` when it grows through the run) and the account's first line is a `shift` - tell the user
that first; it is never applied: `--align shift --shift-by <timeShift.shift>` asks again lined up that way.
`--plot parted.png` also draws the first ranked
signals (`--plot-top N`, default 4): A and B together and A - B around each parting time, marked - look at it before
you tell the user (over MCP the picture comes with the answer). A solver's numeric chatter parting everything:
`--ignore-below 0.01` ignores differences under 1 % of each signal's range (off by default). Exit 0 something
parted, 3 nothing did - also when the signals cannot be judged (they share no common variation: two byte streams;
the answer says so instead of "stayed within its threshold").

**The account** (`story`, printed first as *Where to look first* and *What happened, in order*) tells the sequence
in one list, read from the data alone: the partings (a tie is one line) and the events - `outside` (left everything
the reference did, how far beyond), `relation` (two signals that tracked each other in the reference stop tracking:
an estimate and its truth, a command and its response), `jump` (a discontinuity in one run only), `limit`, `state`
(texts, flags, a gain scheduled in steps: earlier, later or a value the other run never takes; when it comes back;
`scheduledBy` - the signal it switches on), `runaway`, `nodata` / `ends`, the `cascade` (what parts after it is a
consequence), and `singular` as an explanation (an Euler triple near its lock: roll and yaw are not defined there,
their jumps are folded under it - say so, do not report them as real). `after` links an event to the nearest earlier
one of a related signal. The CLI prints the brief account (`--full-story` for all); the JSON has every line with
`brief`. `--reference B` when B is the run that is fine (default A). Tell the user the account in order, starting
from where to look first - an order of events, never a cause.

## What changed first

```bash
signalviewer-cli changed FILE --from T0 --to T1 [--compare OTHER [--state NAME]] [--signals "A, B"] --json
```

Each signal against its own behaviour before `--from`: which changed first up to `--to` (`items`, earliest first:
`t`, `rel` from `--from`, `kind` - level, value, slope (a climb that bent), cycle (left its regular motion), scatter (shakes
more or less: `times`), frozen (`seconds`) -, `up`, `stay`, `strength` in its usual noise; `of: steps`: it had none; status
`unsure`: too few samples before to tell), `clusters` of changes close together.
`--compare OTHER` runs the same on another recording, lined up from its start (or the same state's start), as a
column beside each signal (`compared.items`): changed there too - not what sets this run apart. Exit 0 something
changed, 3 nothing did; nothing before `--from` to learn the usual level from is an error (put `--from` later).

When the question is about ONE signal ("why did the roll jump at 38 s?"), name it - without it the answer is about whatever changed the most:

```bash
signalviewer-cli changed FILE --from T0 --to T1 --about NAME --json
```

`investigation.short` is the first thing to say (`said`, `name`, `k` of `n` jumps): say *worth a look* only for `more*`, `with` and `before` (these two: one jump, may be chance); `*Few` / `*Many` / `*Steady` are a fact with its count, not a finding; `chance`, `untold`, `alone`: name none as found.
`investigation.jump`: `size`, `t` and the band it is known in (`lo` .. `hi`); null: it does not jump there (exit 3; `none` says why, `nearest` its nearest jump) - say that, and
name no other signal. The others stand in `before`, `with`, `after` and `cannotTell` (`why`: sample, gap, noise, clock, smoothed, near: too near to order for how they were recorded there). Never turn a `cannotTell` into an
order. `before` and `after` say where a signal was *first seen*: one jump tells no order, so say *first seen 0.8 s before it*, and *moved before it* only where `count.every` is true and
`count.close` is 0 or absent (before each of 3 jumps or more). `count`: seen first at `k` of its `n` jumps, `without`: times with no jump after; say *more often than chance* only when `more` is true, and with `n` of 1 say that it may be chance.
`made`: of a made signal, the share of the jump each input makes. Never say *caused*: something not recorded may have moved both.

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
signalviewer-cli parted examples/param_change/pump_kt050.csv examples/param_change/pump_kt055.csv
signalviewer-cli parted examples/param_change/pump_kt050.csv examples/param_change/pump_kt055.csv --from 5 --to 20
signalviewer-cli parted examples/param_change/pump_kt050.csv examples/param_change/pump_kt055.csv --plot parted.png --plot-top 3
signalviewer-cli parted examples/nav_fault/ref.csv examples/nav_fault/fault.csv
signalviewer-cli parted examples/nav_fault/ref.csv examples/nav_fault/fault.csv --reference A --full-story --json
signalviewer-cli changed examples/param_change/pump_kt055.csv --from 2.5 --to 4 --compare examples/param_change/pump_kt050.csv
signalviewer-cli changed examples/investigate/heavy_payload.csv --from 38 --to 39.3 --about Roll
signalviewer-cli compare examples/sim_vs_flight/flight_attitude_doublets.bin examples/sim_vs_flight/sim_attitude_doublets.mat --tolerances examples/sim_vs_flight/tolerances.json --align auto
signalviewer-cli compare-objects examples/ardupilot_lanes.csv --ref POS --objects "XKF1[0],XKF1[1]" --what position
```

## Tell the user

Which signals agree and which do not, by how much and where (the time of the largest difference), the alignment
used, and the tolerances. A picture of the worst signal helps: `plot` both files' signal over its window.

For `parted`: the inputs that differ first, then *what happened, in order* (the account), then the order the signals parted in, with "about" and the uncertainty
where there is one, and ties as ties. For `changed`: what moved first and when, against its usual level. Both are
candidates, not causes - the order shows how a change spread; the user's knowledge of the system says why.
