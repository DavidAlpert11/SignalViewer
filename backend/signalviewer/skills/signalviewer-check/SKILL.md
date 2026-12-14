---
name: signalviewer-check
description: Check recordings against limits and requirements with Signal Viewer - turn requirements into a checks file (ranges, only while a state holds, settle time, overshoot, rise time, steady-state error, rate, tracking, order of events), run pass / fail on one file or many with exit codes and JUnit XML for CI, and the automatic check that needs no limits. Use when the user asks whether a run passed, to verify requirements, or to set up a test gate in CI.
license: MIT
---

# Check against limits and requirements

Find the command as the `signalviewer` skill says.

## Steps

1. **Read the requirements** the user gives (a document, a table, words) and the file's names
   (`signalviewer-cli info FILE --json`). Every check must name a signal the file has.
2. **Write the checks file** (`checks.json`) - one entry per requirement; `name` is the requirement's words:

   ```json
   {"checks": [
     {"name": "Engine temperature below 88 °C", "signal": "EngineTemp", "hi": 88},
     {"name": "Speed while cruising", "signal": "Speed", "lo": 20, "hi": 76,
      "during": {"state": "DriveMode", "value": "CRUISE", "occurrence": "all"}},
     {"name": "Settles within 2 % in 1.5 s", "kind": "settle", "signal": "Pos", "target": 10, "band_pct": 2, "by": 1.5, "t0": 5},
     {"name": "Overshoot at most 20 %", "kind": "overshoot", "signal": "Pos", "ref": "Pos_cmd", "max_pct": 20},
     {"name": "Follows its command", "kind": "track", "signal": "Pos", "ref": "Pos_cmd", "abs": 0.5},
     {"name": "Command before motion", "kind": "order",
      "first": {"signal": "Pos_cmd", "above": 0.5}, "then": {"signal": "Pos", "above": 0.1}}
   ]}
   ```

   A range: `lo` / `hi`, a window `t0` / `t1`, `during` a state (occurrence 1, 2, -1 = last, or all), `unit` when
   the limit is in another unit than the signal's. Kinds: `settle` (`band` or `band_pct`, `by`), `overshoot`
   (`max_pct`), `rise` (`within`), `sserror` (`max`, `last`), `rate` (`max` per second), `track` (`ref`, `abs` /
   `pct`), `order`. The target is `target` or the final value of `ref`. Every field:
   [the command line guide](https://davidalpert11.github.io/SignalViewer/command-line/#pass-fail-in-ci-check).
3. **Run it.** `signalviewer-cli check FILES... --checks checks.json --json [--junit results.xml]`. Without
   `--checks` each recording's own file is used (`<name>.checks.json` beside it, else `checks.json` in its folder).
   Limits saved in the app: `--template NAME`.
4. **No limits at all?** `signalviewer-cli check FILES... --auto --json` - what the app's Checks finds by itself
   (the log's health, holes in the numbers, oscillation, commanded against measured) - observations, never a
   failure; `--strict` declares the app's thresholds as the criteria (its problems and warnings then fail).
5. **Read the answer.** Each check is PASS, FAIL, NOT EVALUATED (could not be made, or nothing to judge in its
   window), WAIVED (`"waived": "reason"` in the checks file: listed, never fails) or OBSERVATION (`--auto` without
   `--strict`). The last line starts with the verdict; `--json` has `count.verdict`. Exit 0 nothing failed, 1 a check
   failed, 2 a check could not be made (a missing signal or state value - say which, never call it a pass). Never
   call an observation a failure. Each failure says how many times, when first, and the worst point.
6. **A rig's history** (read only): `signalviewer-cli history FILE --json` lists the earlier recordings of its kind
   and when each finding began. Do not pass `--good` unless the user asks to mark a run as good.

## Try it

```bash
signalviewer-cli check examples/bench/pump_run_07.parquet --checks examples/bench/checks.json
signalviewer-cli check examples/bench/pump_run_08.parquet --auto
```

## Tell the user

Pass / fail per requirement in a short table, each failure with its worst value and time, and the command line - so
it can go into CI (`--junit` gives the CI's test view). Offer to plot a failure's window
(`signalviewer-explore`, `plot --t0 --t1`).
