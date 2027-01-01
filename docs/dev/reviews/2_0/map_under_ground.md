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
