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
