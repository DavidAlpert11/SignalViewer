# MAP M4: the largest gap, said from the first look - who says it today, the rule, and the limits (Tal, 2027-01-01)

**The limits were written and committed before the rule was written or run.** What was known by then: only what the app says today over its examples
(`tools/measure_track_gap.py today`). A limit is never loosened after a result; a miss stays in the table.

## The rule (to be built)
1. **No new calculation.** The gap is `svcore/reference.compare`'s (`max`, `t`): what `app/run_nav.py` says over the map, in the report and in the list of what
   stands out. Sideways (horizontal), the solution's own delay taken out. Said here are only facts about that number which it does not say by itself (2 - 6).
2. **A wild sample.** A largest distance that stands in one or two samples is not the gap: the lasting one is said first, and the sample beside it, with its size and its moment.
3. **A shift in time.** When one shift of the clock takes the gap to a third of itself or less, that is said beside the number, as what it is: what would be left. The number stays.
   (On a straight way at one speed a shift and a lag of the place are the same thing: nobody can tell, so neither is claimed.)
4. **Overlap.** Only where both have a place; when that is under 90 % of the solution's time, the share is said. In a hole nothing is said.
5. **Height** is named only where both are above one known zero and it is the larger of the two; one that stands all along is said so. Else the line says *sideways*.
6. **One vehicle only** (the map's own rule, `scene_geometry.one_vehicle`). One track: no line. Never *fault*, *bad*, *exceeds*.

## What counts, on made tracks
The reference and the solution are made from one path (legs, circles, eights, a hover; 0 - 60 m/s; 1 min - 1 h; 1 - 50 Hz, the two at different rates) with a slow
error of 0.3 - 2 m, never white alone. The truth is known from the making: the distance at each moment on a clock 10 times finer. 300 of each row, drawn with a fixed seed;
the rule is set on seed 1 and judged once on seed 2.
**Right size**: within 5 % or 1 m of the planted one. **Right moment**: the true distance then is at least 95 % of the largest.

| | Case | Asked | Limit |
|---|---|---|---|
| A | a gap of 5 - 200 m, 5 - 60 s wide, anywhere, also at the first and the last second | right size and moment | 98 % |
| B | A, and 1 or 2 wild samples of 300 m - 5 km in the solution, or in the reference | the lasting gap right; the wild one said as one, its moment right | 98 % |
| C | no gap, one clock 0.3 - 20 s early or late, a way that turns | the shift within 0.1 s or 5 %, and what is left right | 95 % |
| C0 | A: a shift said where there was none | | at most 2 % |
| D | A, the two share 20 - 80 % of the time | nothing from outside it; the share within 5 points | 100 % |
| E1 | heights above different zeros (known to be) | no word of height | 100 % |
| E2 | one zero, an offset of 10 - 60 m that stands all along | said to stand all along, within 1 m | 95 % |
| E3 | one zero, a height gap larger than the sideways one | said, right size and moment | 98 % |
| F | a hole of 5 - 60 s in either, the two far apart inside it only | nothing taken from inside | 100 % |
| G | two vehicles, never nearer than 150 m; one track | no line | 100 % |
| H | the reference is a receiver (1 - 10 Hz, noise 1 - 3 m, 0 - 0.5 s late), a gap of 6 x its noise and more | size within the receiver's own scatter, right moment | 95 % |
| I | 20 - 30 samples; 200,000; nine tenths of the samples in one tenth of the time | as A | 95 % each |

## Over the examples
- The map, the line over the map and the report say the same number at the same moment: **every solution of every example**.
- The relation box at that moment reads it too, within 1 %, where no delay was taken out.
- Two vehicles on one map (the drones, three objects of other kinds): no line between them.

## Cost
Two tracks of 3,000 samples: at most 50 ms. A million samples: at most 1 s. Asked beside the first picture, which waits for nothing of it.

---
# Stage 1: who says it today, and the result (2027-01-01)

## Who says a largest gap today
| Where | The calculation | What it is |
|---|---|---|
| The line over the map, *What stands out*, the report's navigation sentence | `reference.compare` by `run_nav.navigation` | sideways; the solution's delay (0 - 1 s) taken out and said; against a receiver: three fixes at least, and what the distance reads there |
| *Compare*, the error signals | `relate` (`err_horiz`, `err_vert`, `err_3d`) | as recorded, every sample; a delay and a lone fix are in it |
| The relation box | `relation.ts` | at the cursor only, no largest; the distance in space, sideways and height under it |
| The surface between the tracks, its scale | `errorAlong` | in space, 95 % |
| The navigation check, [[navigation]] | `chain_nav.lla_errors` | sideways and height, as recorded, and its time |
| Story | `story.moments` | sideways, straight through a hole |

**The 26 solutions of the examples** (`tools/measure_track_gap.py today`, `same`). Against a truth (23, no delay found in any) all say one number at one moment. They part in three places:
1. **Against a receiver** (`ardupilot_lanes`, 3 solutions): the run's line 4.3 m at 88.4 s, *Compare* and Story 5.28 m at 13 s (one noisy fix). The map says the first, as the report does.
2. **Story goes through a hole**: the receiver of `bridge_inspection/field_test` is *24.5 m north-east at 323.1 s* there, a moment it has no place at; 3.37 m everywhere else. Also `mission_gust` (6.0 for 4.75) and `sim_run`.
3. **Two vehicles in one recording** (made, no example has it): the run's line compares both with the first truth, *wing.nav was off by 2223 m*; of its own truth it is 5 m. The map pairs each with the truth it goes with.

## The made tracks: seed 2, run once with the rule of 08601a96b
| | Right | Limit | |
|---|---|---|---|
| A | 299 of 300 | 98 % | holds |
| B, in the solution / the reference | 300 / 299 of 300 | 98 % | holds |
| C | 251 of 259, 96.9 % | 95 % | holds; 41 had a shift too small to ask of |
| C0, a shift said falsely | 2 of 300 | 2 % | holds |
| D | 299 of 300 | 100 % | **missed by one** |
| E1, E2, E3 | 300, 293, 300 of 300 | 100, 95, 98 % | holds |
| F | 299 of 300 | 100 % | **missed by one**: not taken from inside the hole, but 7.9 m for 6.1 elsewhere, in a turn between two samples a second apart |
| G | five cases in `test_track_gap.py`, not 300 | 100 % | holds, few |
| H | 287 of 300, 95.7 % | 95 % | holds, just |
| I, 20 - 30 samples | 294 of 300 | 95 % | holds |
| I, 200,000 | 30 of 30 (only 30 were made) | 95 % | holds |
| I, nine tenths of the samples in a tenth of the time | **43 of 300** | 95 % | **missed** |
| Cost: 3,000 samples / a million | 24 ms / 1.4 s | 50 ms / 1 s | holds / **missed**; 0.9 s of it is `compare` itself, which the run's line pays too |

- **The uneven row:** `reference.apart` says nothing between two samples of the reference much farther apart than its usual step, and there that is nine tenths of the time. The line says so
  (*in the 10 % of its time the two share*), and over that tenth it is right in 295 of 300. Filling the rest with straight lines would invent a gap in every turn.
- **D, A, C0:** two of them come from a delay `_own_delay` finds where none is (0.05 s at 56 m/s is 2.8 m). It is in the run's line too.
- **Changed after seed 1:** at the ends of a track a gap seconds wide was called wild; a lap later explained a shift as well; a wild sample outside the shared time was not said.
  A first start on seed 2 was stopped before it had written anything: a test had found one wild sample counted as two.
- **Not made:** heights with a receiver as the reference, noise that grows, a clock that runs at another rate.

---
# Stage 2 (2027-01-01)
**One rule for all:** the wild samples are taken out in `reference.compare` itself (`svcore/wild.py`), so the run's line, the list, the report and the map say one number and the same clause beside it.
`tools/measure_track_gap.py made --seed 2` after the move, only to see whether a count moved: none did. `same`: 26 solutions, 0 differ.

**Numbers that changed** (every example with a position, its run line, list and Story, before and after; raw = as recorded):
| | Was | Is | Raw |
|---|---|---|---|
| Story, `bridge_inspection/field_test`, gps | 24.5 m north-east, 323.1 s (inside a hole) | 3.4 m east, 370.6 s | 3.37 |
| Story, `bridge_inspection/sim_run`, gps | 1.6 m south, 405.5 s (inside a hole) | 1.6 m east, 276.1 s | 1.58 |
| Story, `report_demo/mission_gust`, gps | 6.0 m east, 154.3 s (inside a hole) | 4.8 m west, 96.5 s | 4.75 |
| Story, `gnc_end_to_end/mission_run`, gps | 11.2 m south-west | 6.2 m south-west (its delay taken out, and that is said) | 11.2 |
| Story, last digit: `mc_01` ins 7.9 -> 8.0, `mission_run` ekf 10.4 -> 10.3, `mission_ref` gps 4.7 -> 4.8 | | the app's own metres | 7.95, 10.3, 4.75 |
| Two vehicles in one recording (made) | wing.nav 2223 m off lead.truth | 4.99 m off wing.truth | 4.99 |
No run line, list or navigation number of an example changed.

**Two vehicles:** by their names (`wing.nav`, `wing.truth`), else the nearest of the references that are 100 m and more apart most of the time; a receiver the same way where there is no truth; what a person
chose holds for all. Not done: the report's plots of *the sensors against the navigation* still draw every receiver beside the first solution.

**Too sparse a reference:** the line says *where {ref} has samples close enough: 10 % of the time*. It is said also under a quarter: the number is true where it was read, the run's line says it too, and whoever
reads *10 %* looks for himself; no line at all would look like no gap. The miss in the table stays.

**`reference._own_delay`, not changed here:** it takes out the delay (0 - 1 s, steps of 0.05) that makes the median distance a fifth smaller or more. On the 600 tracks of row A, none of them late, it found one in
3 (0.05, 0.05 and 0.35 s), and the number moved by -2.3, -2.0 and +2.4 m. It is said each time (*its delay of 0.05 s taken out*).

**The first picture** (software drawing, a loaded machine; the two sides in turn; median, s):
| | main | this |
|---|---|---|
| one track, 3,000 samples, 6 runs each | 4.79 | 4.58 |
| two tracks, 3,000, 6 each | 5.16 | 5.22 |
| two tracks, a million, 6 and 12 each | 4.68, 4.63 | **5.03, 5.19** |
| the same, the question asked only once the picture is there: 12 each | 5.39 | **6.25** |
| ... and 10 each, with a third side that never asks (6.01) | 5.76 | 5.50 |
Single runs differ by 2 s and more, so half a second cannot be told here. The question is sent after the first picture, so its work (1.5 s over a million samples) is not in it. One track that is no navigation asks nothing.

**Later:** the filter's own sigma as a soft band (*the filter's own 1 sigma*), where the recording has it.

**The row on a narrow map:** one row of 24 px, nothing over it (measured at 1440, 900 and 700 x 600, in both languages, also with an illustrated ground): the gap, *Illustrated ground, not real*, *+4*.
**The budget of a calm first map** (`test_map_calm`) was raised for it: 31 -> 32 controls (the press), 45 -> 52 words (13 are the line). The second solution is said by its size alone where nothing more has to be said of it.

---
# Stage 3: after the reading (2027-01-02)
**Written and committed before the rule below was written or run.** The limits of the first table stay as they are. New here:

## What changes in the rule
1. **Judged on the recording as it is, cleaned only in the number that is said.** A person's own limit, `nav_judge`, *in doubt* and what stands out read every sample, as before M4. The number said is the lasting
   one, the lone samples beside it with their moment. Where the doubt rests on the lone samples alone (without them there is none), they are the number: *off by up to 79.8 m*.
2. **Nothing is lone at the first or the last place of a track:** no sample there shows a return. Row B had one in ten of its wild samples at the first place; what is asked of those is now the other thing: it is the gap.
   They are counted in a row of their own, B-ends, and row B keeps its limit for the rest.
3. **Lone is what the judge's window does not see:** less than half of the samples in `nav_judge.WINDOW` (5 s). At a sample each 2.5 s and slower nothing is lone.
4. **What repeats is a fault, not chance.** Chance: one lone sample in ten minutes. When the recording has three and more, and so many or more would come by chance (Poisson) in under 1 of 100 such recordings,
   they lead: *27 samples up to 60 m off ...; between them 1.0 m*. The ten minutes are a choice, not a measure of any receiver; both numbers are said either way, only their order hangs on it.

| | Case | Asked | Limit |
|---|---|---|---|
| B-ends | row B, the wild ones at the first or the last place | said as the gap, its size within 5 %, its moment right | 98 % |
| J1 | lone samples by chance, one in 10 minutes (Poisson), 1 min - 1 h, 1 - 50 Hz | they do not lead | 98 % |
| J2 | a lone sample of 20 - 300 m each 2 - 60 s, all along, five and more of them, a slow error of 0.3 - 2 m beside | the planted size is the first number said (they lead, or they are so close together that they are the gap) | 98 % |
| K | one or two wild samples (row B, not at an end): the verdict with a receiver beside, and with an own limit | as `reference.compare` of main has it | 100 % |
| L | a simulation's track: straight legs, turns, no noise, no error but a slow one; nothing wild in it | nothing is called lone | 100 % |

**No GNSS:** a pause of a receiver is a loss when it is longer than 1 s, than 5 of its usual steps (as before), **and** than 5 of the usual one of the three steps before it and the three after.
Asked, each a test: 10 Hz going on at one fix each 2 s: none; the same with a pause of 20 s in the slow part: that one; two vehicles: each by its own receivers only, one without any: nothing said of it.

**Cost:** `compare` at most 1.3 times main's at 30,000, 200,000 and 1,000,000 samples, for the simulation's track and for the shapes of row A. The limits of *Cost* above stay.

## Measured (seed 47, never used before, once: `tools/measure_track_gap.py made` and `lone`; 300 of each)
The first column is the old result on seed 2. The last, seed 49, is a second run after one change that seed 47 had shown (below).
| | Seed 2, before | **Seed 47** | Limit | | Seed 49, after the change |
|---|---|---|---|---|---|
| A | 299 | 299 of 300 | 98 % | holds | 299 |
| B, in the solution / the reference (not at an end) | 300 / 299 | 299 / 297 of 300 | 98 % | holds | 299 / 299 |
| B-ends, in the solution | - | 163 of 164 | 98 % | holds | 159 of 160 |
| B-ends, in the reference | - | **117 of 189** | 98 % | **missed** | 108 of 171 |
| C | 251 of 259 | 263 of 268 | 95 % | holds | 248 of 251 |
| C0, a shift said falsely | 2 | 1 of 300 | 2 % | holds | 1 |
| D | 299 | **297 of 298** | 100 % | **missed by one** | 298 of 299 |
| E1, E2, E3 | 300, 293, 300 | 300, 295, 300 of 300 | 100, 95, 98 % | holds | 300, 294, 300 |
| F | 299 | 300 of 300 | 100 % | holds | **299** |
| H | 287 | 289 of 300 | 95 % | holds | 292 |
| I, 20 - 30 samples / 200,000 | 294 / 30 of 30 | 299 of 300 / 30 of 30 | 95 % | holds | 300 / 30 |
| I, uneven | **43** | **40 of 300** | 95 % | **missed** as before; over the share it says it read 297 | 41; 296 |
| J1, chance does not lead | - | 299 of 300 | 98 % | holds | 299 |
| J2, what repeats is said first | - | 300 of 300 | 98 % | holds | 300 |
| K, judged as main: a receiver / an own limit | - | 300 / 300 of 300 | 100 % | holds | 300 / 300 |
| L, nothing lone in a simulation | - | 300 of 300 | 100 % | holds | 300 |

- **B-ends in the reference:** the distance is read at the solution's samples. The reference's last place, 1,000 m off, is between two of them or after them all, and what the distance reads is a part of it or nothing. What is
  said is the largest the distance reads, nothing taken out: 300 of 300 on other tracks. Main says the same. The row had asked for a number that the distance does not hold.
- **The change after seed 47:** in 2 of row B a wild sample of a fast reference fell between two samples of a slow solution: it was taken out and not said, for the distance read only a part of it. It is said now.
  (Two tracks that both went there and back in one moment did not part: nothing is said of that.)

**Cost**, `compare` here against main's, in turn, the quickest of 12: 1.05 at 30,000, 1.07 - 1.10 at 200,000, 1.02 - 1.14 at a million, for the simulation and for legs, circles, eights (0.94 s against 0.83 for the simulation's million; it was 32 s). Limit 1.3: holds.
Of the map's whole answer: 24 ms for 3,000 samples (limit 50: holds); **1.1 - 1.5 s for a million (limit 1 s: missed**, as before); over HTTP 1.4 s.
The first picture was not measured again (not asked; its reader found 2.2 - 2.5 s on both sides).

**Numbers of the examples against main** (123 recordings: the run's line, its verdicts, what stands out, Story). Nothing changed in the run's line, a verdict or the list. In Story, beside the table of stage 2:
| | Main | Is | Raw |
|---|---|---|---|
| `mission_run`, ins | 25.9 m | 25.8 m (the app's own metres) | 25.8 |
| `ardupilot_lanes`, GPS[0] against POS | 5.3 m at 13.0 s (one fix) | 5.0 m at 1.6 s | 5.28; 5.0 |
| `ardupilot_lanes`, XKF1[1] against POS | 1.5 m at 0.3 s | 1.5 m at 37.8 s | 1.5; 1.5 |
The last two: POS is a solution and no truth, so it is read as a receiver is (`reference.kind_of`). On the map: `same`, 26 solutions, 0 differ.

**Live:** asked each 3 s at most, or a third of the time where the answer takes longer. **Left as it is:** the line of what stands alone in the table of the navigation's solutions (`stage_cards`) is only in the sentence over it.

## After the second reading (2027-01-02)
- **Who leads:** what is in doubt first, then by the number that is said: one order (`reference.in_order`) for the run's line, two vehicles and the map's pair. By the cleaned number alone a solution with one bad first sample took
  the line from one in doubt. 150 made recordings (1 - 20 Hz, 1 - 3 solutions, lone samples, bad ends, holes, own limits): none lost its lead against main; 13 have one where main gave the line to a larger one that was fine.
- **An end alone:** where the first or the last sample or two hold the number, twice and more what is left without them, that is said beside it: *1.99 km, at 0 s; after it 12 m, at 200 s*. The twice is a choice; both are true.
- **Two tracks that both went off at one moment by unlike sizes:** said once, and no larger than they were apart.

**After the last reading (Adi, 2027-01-02):** *after it / before it ...* is said only when nothing that is read after (before) that moment is larger; before, a navigation that came in from far off over some seconds was said to be *6.4 m after it* while it was still 260 m off. Of 404 such clauses over 1,500 made tracks none is untrue.
Left: where both tracks hop at one moment by unlike sizes the sample is said as far as the two were apart (truth 500 m, nav 480 m: *19.9 m*). The map orders by size, the run's line by doubt: with three solutions or more the one in doubt can be in *N more* on the map.
