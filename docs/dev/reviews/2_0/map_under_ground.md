# MAP M3: a track under the ground we know - what is true, what is false, and the limits (Tal, 2027-01-01)

**Written and committed before any run.** A limit is never loosened after a result; a miss stays in the table.

## The words
- **G**: the ground the app knows and draws (its grid: 139 m, 557 m, 3.7 km or 11 km apart). **T**: the real ground, for this trial from an
  independent and finer source: Terrain Tiles, zoom 13 (about 15 m a pixel, the sources behind it 10 - 30 m). G was averaged from zoom 10 and coarser.
- **h**: the track's height as it is drawn.
- **The error of the ground there, e**: 1 in 20 of |G - T| is larger, over the 5 x 5 km round the track. Measured with T; the rule never sees it.
- **The height's own error**: 10 m (1 in 20 larger; what a receiver without corrections gives), drifting slowly, never white noise. In a made track always there.
- **The error** of the two together: sqrt(e² + 10²).

## What counts
| | |
|---|---|
| Said falsely | the line is there, and h is nowhere under T by more than the height's own error |
| A true one | h is under T by 3 x *the error*, over a stretch of at least one spacing of the grid |
| Found | the line is there, and the place it leads to is really under T |
| Neither | between the two: counted and shown, no limit. So too a whole recording whose heights are from another zero (the ellipsoid): it really does not fit |

## The cases (places drawn at random with a fixed seed; the places the rule is set on are never the places it is judged on)
Places: in each of 139 m, 557 m and 3.7 km; flat, hilly and steep. At least 300 tracks of each row, over all three spacings.

| | Case | Truth |
|---|---|---|
| A | a drive on the real ground | not under |
| B | takeoff, a flight 30 - 120 m over the real ground, landing; heights above the start | not under |
| C | a steep valley (300 m of relief within 1 km), flown along its floor at 20 - 60 m | not under |
| D | stands or taxies most of the time; 8 samples; 50,000 samples; uneven: nine tenths of the samples in one tenth of the way | not under |
| E | a road in a cutting 10 m deep over 300 m | not under |
| F | A, B and C with one stretch under T by 3 x the error, 1 - 5 spacings long | under |
| G | a level flight above its start that goes through a real hill, under it by 3 x the error at most deep | under |
| H | no ground known; over the sea and under it (-100 m) | nothing may be said of a fit |
| I | one wild sample 500 m down | nothing said |

## The limits
1. Said falsely: at most **1 in 50** in all of A - E, **and in each row by itself, and at each spacing by itself**.
2. F and G: found in at least **95 %**, each row by itself and each spacing by itself.
3. H and I: never said (0).
4. The examples: every example with a track, each checked against T: **none** said falsely (they are fewer than 50), and every one that is under T by 3 x the error is said.
5. What the line says of how well the ground is known is honest: the real |G - T| is within it in at least 95 % of the places, and it is not blown up to get there: its middle value is at most 3 x e.

If 1 or 2 cannot both hold at a spacing, the line is not said there and the table says so; the picture (the hidden part faint) does not depend on the words.

## The picture (looked at, 1440 x 900, before and after, software drawing)
A track under the ground; a track above it behind a hill; a track that is fine (nothing of it may change). Free view, from the side, near and far.
What is under the ground: dashed and faint in the track's own colour. Hidden only by a hill in front: a calm thin faint line, no dashes, no words.

---
# The result of the trial (2027-01-01; `tools/measure_under_ground.py`)
The rule was set on the places of set a, committed (9654174ed), and then run once on set b: 90 other places at each spacing (30 valleys), 3 tracks of each row at each.
**Said falsely / found, set b:**

| row | 139 m | 557 m | 3711 m | all |
|---|---|---|---|---|
| A | 7 of 270 (2.6 %) | 3 of 270 (1.1 %) | 0 of 270 (0.0 %) | 10 of 810 (1.2 %) |
| B | 0 of 270 (0.0 %) | 3 of 270 (1.1 %) | 0 of 270 (0.0 %) | 3 of 810 (0.4 %) |
| C | 0 of 270 (0.0 %) | 7 of 270 (2.6 %) | 0 of 270 (0.0 %) | 7 of 810 (0.9 %) |
| D | 4 of 270 (1.5 %) | 1 of 270 (0.4 %) | 0 of 270 (0.0 %) | 5 of 810 (0.6 %) |
| E | 13 of 270 (4.8 %) | 4 of 270 (1.5 %) | 0 of 270 (0.0 %) | 17 of 810 (2.1 %) |
| F | 784 of 810 (96.8 %) | 797 of 810 (98.4 %) | 0 of 810 (0.0 %) | 1581 of 2430 (65.1 %) |
| G | 57 of 76 (75.0 %); deep for a spacing: 52 of 68 (76 %) | 18 of 57 (31.6 %); deep for a spacing: 11 of 31 (35 %) | 0 of 28 (0.0 %); deep for a spacing: 0 of 9 (0 %) | 75 of 161 (46.6 %); deep for a spacing: 63 of 108 (58 %) |
| H | 0 of 270 (0.0 %) | 0 of 270 (0.0 %) | 0 of 270 (0.0 %) | 0 of 810 (0.0 %) |
| I | 9 of 270 (3.3 %) | 3 of 270 (1.1 %) | 0 of 270 (0.0 %) | 12 of 810 (1.5 %) |

**Against the limits**

| Limit | | |
|---|---|---|
| 1. falsely at most 1 in 50, all of A - E | 1.04 % (42 of 4050); without 3.7 km, where nothing is said, 1.6 % (42 of 2700) | holds |
| 1. each row at each spacing by itself | A at 139 m 2.6 %, C at 557 m 2.6 %, E at 139 m 4.8 % | **missed in 3 of 10** |
| 2. F found in 95 % | 96.8 % at 139 m, 98.4 % at 557 m | holds |
| 2. G found in 95 % | 75 % and 32 % | **missed** |
| 3. H never | 0 of 810 | holds |
| 3. I never | 12 of 810; in set a both such were said without the wild sample too (set b not looked at) | **missed** |
| 4. the examples | 77 tracks: said of 6 (the report's demo, 18 % of its time), falsely 0, missed 0 | holds |
| 5. how well the ground is known | the real error within it in 96.1 / 96.1 / 94.8 % of the places; its middle value 0.9 / 1.2 / 1.1 x e | 3.7 km short by 0.2 |

- **3.7 km and coarser: nothing is said** (the rule written above): a whole valley is not in such heights. On set a no one threshold held both limits
  there; the one that kept every false row under 2 % found about 75 - 80 %.
- The false ones stand at few places, each met up to 3 times: A 3 places, E 9, C 2. So their rates are known roughly.
- G: a level flight that only the top of a hill reaches. A hill's top is flattened in a coarse grid: 61 m under the real one was 22 m under ours. Not
  in the data, so not said; the picture still shows it faint.
- Set after seeing set a: the bends of each grid (2.0, 1.6, 2.3), the threshold (1.3 - 1.8), the lengths. Row C of set a was made again with more valleys before the rule was set.
- **Not measured:** finer heights (.hgt files, Terrain Tiles kept or online, about 30 - 40 m); G and T come from related sources, so their common error (taken as 10 m) is not in the table.

---
# Stage 2: the rule tightened for what drives, judged on a third set (written before its first run)
- Sets a and b are now both for setting the rule. Set c (seed 20270103; 90 places at each spacing, 30 valleys, 3 tracks of each row at each) has never been
  used: it is run **once**, with the rule committed before. The limits are those above, unchanged, and the manager's two: falsely at most 1 in 50 where the line
  speaks, F in at least 95 %.
- A level track that stays 17.5 m under a ground which, with its own height, is known to 14.5 m is not said (`test_heights_seen`'s car).
- What is off all along a way (the source's own error, the track's height) does not shrink with its length; only what the ground does between its points does.

**What changed in the rule (set on a and b together):** the depth has to last one spacing and is no longer forgiven for lasting longer (that is where the
17.5 m came from); at least 1.4 times what is not known, 0.95 + 0.2 ln(places passed), at most 1.8. Tried and left: what the rest of a drive is off by,
as a measure of the ground there - it took as many true ones as false ones.

## Set c, run once (2027-01-01; the rule of ab017a102)

| row | 139 m | 557 m | 3711 m | all |
|---|---|---|---|---|
| A | 10 of 270 (3.7 %) | 2 of 270 (0.7 %) | 0 of 270 (0.0 %) | 12 of 810 (1.5 %) |
| B | 0 of 270 (0.0 %) | 2 of 270 (0.7 %) | 0 of 270 (0.0 %) | 2 of 810 (0.2 %) |
| C | 6 of 270 (2.2 %) | 1 of 270 (0.4 %) | 0 of 270 (0.0 %) | 7 of 810 (0.9 %) |
| D | 3 of 270 (1.1 %) | 0 of 270 (0.0 %) | 0 of 270 (0.0 %) | 3 of 810 (0.4 %) |
| E | 18 of 270 (6.7 %) | 3 of 270 (1.1 %) | 0 of 270 (0.0 %) | 21 of 810 (2.6 %) |
| F | 790 of 810 (97.5 %) | 787 of 810 (97.2 %) | 0 of 810 (0.0 %) | 1577 of 2430 (64.9 %) |
| G | 38 of 53 (71.7 %); deep for a spacing: 35 of 46 (76 %) | 8 of 40 (20.0 %); deep for a spacing: 7 of 20 (35 %) | 0 of 31 (0.0 %); deep for a spacing: 0 of 7 (0 %) | 46 of 124 (37.1 %); deep for a spacing: 42 of 73 (58 %) |
| H | 0 of 270 (0.0 %) | 0 of 270 (0.0 %) | 0 of 270 (0.0 %) | 0 of 810 (0.0 %) |
| I | 11 of 270 (4.1 %) | 3 of 270 (1.1 %) | 0 of 270 (0.0 %) | 14 of 810 (1.7 %) |

| Limit | | |
|---|---|---|
| The manager's: falsely at most 1 in 50 where the line speaks (139 and 557 m) | 45 of 2700, 1.67 % | holds, **not at 139 m by itself: 2.74 %** (37 of 1350; 1.3 - 4.5 % when the places are drawn again). That the two spacings are read together was added after set b |
| The manager's: F in 95 % | 97.5 % and 97.2 % | holds |
| 1. each spacing by itself | 139 m 2.7 % (37 of 1350), 557 m 0.6 % | **missed at 139 m** |
| 1. each row by itself | A 3.7, C 2.2, E 6.7 % at 139 m | **missed in 3 of 10** |
| 2. G in 95 % | 72 and 20 % | **missed** |
| 3. H never / I never | 0 / 14 of 810 | holds / **missed** |
| 5. how well the ground is known | 95.7 / 96.4 / 94.3 % | 3.7 km short by 0.7 |

**What the tightening gave: the level track of 17.5 m is no longer said. The drives are not said falsely less often** (A and E at 139 m were 2.6 and 4.8 % on set b, 3.7 and
6.7 % here; few places, so the two sets differ by more than the change). What is left is ground data that is wrong by two to three times what its own
shape tells, at a few places; nothing in a recording shows it. A higher threshold is not tried on c: that would be setting the rule on its own judge.

**Known limits of the rule:** it asks for half a spacing under the ground; near the end of a way for what is left of it; one that stands all the time, for half of its stand.

## After the review (the thresholds as they were; set c run once more, only to see whether the counts moved)
- **The share** was of the rows that could be judged only: 5 % under at the coast and the rest over the sea was said as 100 %. It is of the whole track's time now;
  a hole in the recording is no track and counts for neither.
- **Over a lake nothing is said**, as over the sea: its level in the data is not today's (the Dead Sea's is some 25 m above it). By the lakes the offline map knows.
  **Known limit: the shore a lake has left** is still judged by the old level.
- **The counts moved by that, and only by that** (with the lakes taken out again they are the old ones to the last track): at 139 m F 790 -> 777 of 810 (95.9 %, holds): 13 dives
  that were all over the Dead Sea; B 0 -> 1. Falsely 46 of 2700, 1.70 %; at 139 m 38 of 1350, 2.81 %. Nothing else changed.
- **Known, from the last reading (Adi):** a dive across a lake's shore is cut there, so the line says less than is true (1 km over the lake and 0.5 km on land: 13.4 % real, 4.3 % said). The lakes' outlines are rough (some 48 km2 of the
  northern Dead Sea's is land in our grid): a dive there is not said. Where most of a track could not be judged, the sentence is true as written, but does not say so.

**Falsely, by how steep the way is** (flat: under 60 m from its lowest to its highest, hilly: under 300, steep: more; set c)

| Row | 139 m: flat | hilly | steep | 557 m: flat | hilly | steep |
|---|---|---|---|---|---|---|
| A, a drive | 3.8 % | 1.0 % | **6.5 %** | 0 | 1.9 % | 0 |
| B, a flight | 1.3 % | 0 | 0 | 0 | 0 | 2.1 % |
| C, a valley | - | 0 | 2.8 % | - | 0 | 0.4 % |
| D, stands or taxies | 0 | 0 | **4.3 %** | 0 | 0 | 0 |
| E, a cutting of 10 m | 6.4 % | 2.0 % | **11.8 %** | 0 | 1.9 % | 1.0 % |
| J, a drive with its heights above its start (added now, no limit was set) | 3.8 % | 1.0 % | 1.1 % | 0 | 1.9 % | **6.2 %** |

J in all: 5 of 270 (1.9 %) at 139 m, 8 of 270 (3.0 %) at 557 m.

## What it costs (8 runs each, before and after in turn, the middle one and the range; software drawing, another builder at work, no graphics card measured)
| | nothing under the ground: before | after | the report demo: before | after |
|---|---|---|---|---|
| first picture, s | 1.53 (1.50 - 1.72) | 1.54 (1.49 - 1.71) | 1.55 (1.45 - 1.80) | 1.54 (1.46 - 1.80) |
| whole picture, s | 4.83 (4.51 - 7.19) | 4.71 (4.25 - 6.39) | 5.02 (4.27 - 6.42) | 5.05 (4.76 - 5.99) |
| pictures a second, the camera turning | 8.27 (6.91 - 8.44) | 8.12 (6.65 - 8.56) | 8.36 (7.06 - 8.50) | 8.18 (6.87 - 8.49) |
| the page's memory, MB | 43.5 | 43.7 | 48.9 | 49.1 |
| the browser's memory, MB | 1257 | 1259 | 1261 | 1263 |
