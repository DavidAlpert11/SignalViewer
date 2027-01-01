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
