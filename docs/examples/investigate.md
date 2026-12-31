---
description: "Find what went wrong: three runs of one quadcopter mission, the roll leaves its command in one of them - What changed?, Where else, the runs ranked against each other, the Runs matrix and the written report, with a known answer."
---

# A fault in one of three flights

**Help → Examples → Find what went wrong → a fault in one of three flights** opens three runs of one quadcopter
mission (`examples/investigate/`, written by `tools/make_investigation_demo.py`), three prepared tabs, two conditions
and a written report. The same mission - takeoff, AUTO through three wind gusts, loiter, land - is flown three times:

| File | Payload | What happens |
|---|---|---|
| `heavy_payload.csv` | 2.4 kg | at each gust the roll leaves its command for about a second - **the run that went wrong** |
| `light_payload.csv` | 1.2 kg | the same gusts; the roll holds - **the good run** |
| `heavy_payload_new_props.csv` | 2.4 kg, larger propellers | the fix, flown to check it: the roll holds |

The step-by-step walk through every tool is the [tutorial](../investigate-tutorial.md); this page is the example.

## What it shows: the answer planted in the data

Each gust is built in this order: the wind rises, the vibration (`Vibe_Z`) follows **0.1 s** later, motor 3 reaches its
limit (2000) **0.1 s** after that - in the heavy run only - and the roll answers what the motor could not give
**0.15 s** after the motor. Nothing else in the files is related to the roll error.

| | heavy | light | new propellers |
|---|---|---|---|
| Largest roll error [°] | 16.3 | 2.0 | 1.6 |
| Motor 3, highest | 2000 (2.5 s at the limit) | 1885 | 1955 |
| *Roll error* (`abs({Roll} - {DesRoll}) > 5`) | 3 stretches | 0 | 0 |
| *Motor 3 at its limit* (`{Motor3} > 1990`) | 3 stretches | 0 | 0 |

The payload alone is not the cause: the fix carries the same 2.4 kg. The headroom of motor 3 is.

## The tabs

1. **Three runs** - the roll of the three runs with the command (grey), motor 3 of the three runs (the heavy run flat at
   2000 at every gust), the wind of the three (the same gusts). The flight mode as a band above; the two conditions'
   stretches shaded.
2. **The chain (heavy run)** - wind, vibration, motor 3 with motor 1, roll with its command, one under the other on one
   time axis: zoom on a gust and read the order.
3. **The fix** - motor 3 and the roll, heavy against the new propellers; the battery of the three runs; the four motors
   with the new propellers.

The layout brings the two conditions: the **Runs matrix** (Investigate panel) counts them in each run - 3 / 0 / 0.

## The guide's steps

1. **What changed?** - opens at once on the heavy run's tab: two cursors around the roll's first jump (38.4 - 39.3 s) and *What changed?*: the signals that
   left their usual level, in time order - Wind, Vibe_Z, Motor3, Roll - in the heavy run alone; *Compare with ▾* puts
   another run's answer beside each.
2. **Runs matrix** - a row per run, a column per condition: the heavy run 3 and 3, the others 0. Click a 3: the run at its
   first stretch. (*Where else does it look like this?*, between two cursors, finds the other bumps from one and can keep it as such a condition.)
3. **Open the report** - the written report: the three runs in numbers, commanded against actual (`[[tracking roll]]`),
   the runs compared with the good one and their differences ranked (`[[differences]]`), what sets the bad run apart
   (`[[runs max Motor3 > 1990]]`), the order of events plotted around the first gust, the investigation (your
   conditions, steps and how to reproduce them: `[[investigation]]`) and the answer.

## Try it on your own data

Open two runs or more of one test - a good one beside the one that went wrong. Two cursors around the moment →
**What changed?**; a condition (or *Where else* ▸ *Keep as a check*) → the **Runs matrix** counts it in every run; the report's
`[[differences]]` ranks every shared signal against a baseline and `[[runs max X > limit]]` asks what the different
runs have in common. Save a template: it keeps the conditions, so the next run is counted the moment it opens.

The same report from the command line (the investigation part is the app's):

```text
signalviewer-cli report --doc examples/investigate/investigate_report.md examples/investigate/heavy_payload.csv examples/investigate/light_payload.csv examples/investigate/heavy_payload_new_props.csv --out investigate.html
```
