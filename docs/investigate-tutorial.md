---
description: "Find what went wrong in a recording in ten minutes: two cursors around the moment, What changed?, who led whom, and every other time it happened."
---

# Tutorial: find out what went wrong

Ten minutes with the **Investigate** tools on two runs made for it, with a known answer.

*Help → Examples → Find what went wrong* (the first one, **find out what went wrong**) opens them (or open
`examples/investigate/heavy_payload.csv` and `light_payload.csv`). The same quadcopter mission
flown twice through three wind gusts: with a **2.4 kg** payload and with **1.2 kg**. In the heavy run
the roll leaves its set point three times; in the light one it holds. Why?

(The files were built so the answer is known - see the end.)

The example opens a third run too - `heavy_payload_new_props.csv`, the fix flown - with its own tabs, two conditions
and a written report ([the example's page](examples/investigate.md)). This tutorial builds the same answer by hand from
the first two; close the tabs (or open the two files yourself) to start from an empty screen.

Two runs of one system that should agree and do not (one parameter changed, a new model version)? With no cursors,
the same *What changed?* answers where they parted: [Two runs: why do they differ?](two-runs.md).

## 1. See it

1. Look at the strip above the plots: the run's four phases and **three red flags** - *Motor3 flat
   at its limit*, in AUTO. Hover one; the light run (pick it in the strip) has none.
   Put **Roll** and **DesRoll** of the heavy run in a plot. Three bumps, around 38, 63 and 91 s.
2. Right-click **Mode** in the signal list → *Lane on every plot of this tab*: the flight mode as a
   coloured band lined up with the tab's plots. Hover the band: the mode there and its stretch. All three bumps are in *AUTO*.

## 2. Name it

3. Press `d` (two cursors) and put them around the first bump (about 38.4 – 39.3 s).
4. Click the **Roll** line, then right-click between the cursors ▸ **Where else does it look like this?** A bar over
   the plots answers: **2 places like this one** (the other two bumps; none in the light run). `]` / `[` step through
   them; the slider *looser - stricter* changes how alike a place has to be.
5. **Keep as a check** (name it *Roll bump*, *none allowed*): a condition of this session, and a check in `checks.json`
   beside the recordings, so `signalviewer-cli check` and the next recording in that folder are judged by it.
   `Ctrl+Z` takes both back.
6. Now say what is wrong with them in numbers: *Investigate* ▸ **New** condition, `abs(Roll - DesRoll) > 5`, name it
   *Roll error*. The count shows while you type: **3 stretches** (all in the heavy run - hover the count: 0 in the
   light one). **Save**; click its name, or press `]` / `[`, to go from one stretch to the next.

## 3. Look at all of them

7. Under the list: **Stretches of Roll error** - a table, one row per stretch. Pick *Roll*, *max*:
   about the same each time.
8. **Together in a new tab**: the three stretches of the signal on top of each other, lined up at
   their start. Switch to *Motor3* in the table first, then press it again: motor 3 sits at 2000
   (its limit) in every one.
9. **What differs inside**: Roll, Vibe_Z, Motor3 and Wind are far from their usual level inside the
   stretches. Different, not yet cause.

## 4. What came first

10. Click the first stretch's row (both cursors on it), then right-click the plot -> **What changed?**.
11. It looks at *Every signal of this recording* in heavy_payload.csv - *Which recording* has it marked *(the event
    is here)* - every signal of it, not only what is on
    the plots. The order: **Wind** (about −0.44 s), **Vibe_Z** (−0.3 s), Battery_V (−0.22 s),
    **Motor3** (−0.2 s), Motor1 (−0.18 s), **Roll** (−0.02 s). The dashed lines on the plots are those moments.
    (Battery_V moves with the motors' current.) Now **Compare with ▾** → light_payload.csv (lined up *from the start*): beside each
    signal, the same analysis on the light run. Wind, Vibe_Z and Motor3 rise
    there too; **Roll: no change**. So the gust and the motor's answer are not enough on their own -
    step 12 shows what is different. On a log with many signals: type in the filter, or take a row
    or a whole group out with its × (the dashed lines go with it).
12. Tick **Motor3** and **Roll** → **Lag between the two picked**: *Roll follows Motor3 by about
    120 ms*. **Show aligned** shifts Roll on the active plot so the two shapes meet.

## 5. Check it against the other run

13. Open the light run's Motor3 next to the heavy one's: the same gusts, but motor 3 stays below
    2000 - it has headroom. `Motor3 > 1990` as a condition: 3 stretches heavy, 0 light.
14. **Runs matrix** (under the conditions): a row per run - *Payload_kg* (2.4 / 1.2, found
    by itself: it holds one value the whole run) - and a column per condition: Roll error 3 / 0,
    Motor3 saturated 3 / 0. Click the 3: the heavy run at its first stretch.

## 5½. Errors and the next flight

- Two lines in a plot (a flight computer's X beside the true X; *One into each plot* in the ▾ beside
  *Plot them* puts a set of them in): ⋯ → *Error in every plot with two lines* opens their errors with
  RMS, the largest error and when, and the flight mode where it is worst when one stands out.
- Save a template while investigating: it keeps your conditions. Open it on the next flight's file and
  *Runs matrix* counts them there straight away.

## 6. Write it up

15. In the Inspector, give your notes a status: the saturation *Fault*, a guess that did not hold
    (say "the battery sags first") *Rejected hypothesis*. Each keeps the view it was found in (⌖).
16. Investigate panel → **Steps so far**: what you did, in order. Untick what the report does not need.
17. **Report** (left) - `[[investigation]]` is in it by default, the preview beside the text: findings with their plots, the rejected
    hypothesis, the steps, the conditions per run, and how to reproduce it - then your plots.

**The answer:** the gust needs more thrust from motor 3; with the heavy payload it is already near
its limit, saturates, and the roll cannot be held - about 0.1–0.15 s later. The light payload leaves
room, so the same gusts do nothing. What the tools gave: where (the condition), how often (3 of 3
gusts, heavy only), what was different (motor 3 at its limit), and in what order (wind → vibration
→ saturation → roll).

## How the files were made

`python tools/make_investigation_demo.py` writes them again. It builds each gust in this order:
wind, then vibration 0.1 s later, then motor 3 saturating 0.1 s after that (heavy only), and the
roll answering what the motor could not give 0.15 s later. Nothing else in the files is related to
the roll error.
