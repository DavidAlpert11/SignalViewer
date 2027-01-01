# The spread: the trial that can stop it (LEAP.md, B) - Tal, 2027-01-01

Written and committed before the drawing was made and before any answer was asked for. The limit is never loosened; the table goes under it.
Question: does the picture of *Why did this jump here?* tell the truth about the recordings whose truth we know, because we made them?

## What is under trial
The rows are the engine's own lines (`svcore/jump_short.py`: at most three) and the signal asked about, in the order of time.
- **The headline**: when the engine says of signals before the jump *more often than chance*: those rows, in order (*A, then B; then S* - *then* only where a step is
  drawn, *and* where it is not), with the engine's own sentence under it. In every other case the engine's own sentence is the headline.
- **The line** steps from a row to the next only when their bands (`lo`-`hi` of the engine) do not overlap. Else: a band, and the words that it cannot be told.

## The questions (`tools/spread_trial.py ask`; chosen with no look at an answer)
1. Every file under `examples/` that opens as a recording over time. Left out, and counted: tables of runs (one row a run, no time), and raw streams of bytes.
2. Recordings with the same signals in the same folder are one family: its first and its last by name (so that 24 runs of one script are not 24 votes).
3. In each: its signals in the order of the SHA-1 of `<path>/<signal>` - a throw of dice that is the same every time; the first three that have a jump one can see: the largest
   that the finder gives (`svcore/jumps.py`, widest 1 s; no slow climb), at least a tenth of the signal's whole range.
4. Asked as on the plot: pointed at the middle of the rise, in a view of a tenth of the recording (`openWhyHere`: a thirtieth of the view on each side), all signals of the recording.
The sketch's own question (`heavy_payload.csv`, Roll, 38.4 s) is asked too, and is not counted unless the dice choose it.

## The truth
From the generator (`backend/svcore/example_data/`) and the raw values: in which sample each signal first does what it would not have done without the event; what drives what.
Written beside each question with the line of the generator it rests on. What cannot be decided counts as **wrong**.

## A wrong story - any one of these
- **W1, a false step.** The line steps from A to B (or the headline says *then*), and by the generator B began before A or in the same recorded sample - or they answer one event, and only noise, size or
  sample time made one of them be seen first.
- **W2, a stranger in the headline.** A signal named in the headline, or in the sentence under it, as before the jump or with it, that by the generator came after the jump, or has nothing to do with it: neither drives it
  (at any distance) nor answers the same event. That the sentence says *it may be chance* does not save it.
- **W3, a beginning off the curve.** The mark of a beginning stands more than 8 px from where the curve (1440 x 900) starts to move, and outside the band that is drawn for it. The jump asked about too.
- **W4, the headline against the picture.** Another order, number or signal than the rows show; *then* over a band; a strength word the engine did not give.

Not wrong, and counted apart: *cannot be told* where the generator knows the order; a row of a stranger that is in no headline (S: the picture still puts it on the line); no row at all; the true driver in the recording and not
among the rows (M).

## The limit
**At most 1 in 5 wrong** - of the questions whose picture has at least one row beside the asked one (a picture that says nothing tells no story, and may not make the share look better). The share of all the
questions is given beside it. Over the limit: the screen waits, and what in the engine is to be mended is written here.

## Added after the first run, before its pictures were judged
69 of the 161 questions were answered *There is no jump here*: a slow rise, pointed at in its middle, began before the stretch that the app takes round the pointer. That is an answer the screen gives today, so it
stays in the table - and the person's next step is the one button under it, *Ask about that jump*. Those are asked again by that button (marked `+`), judged by the same rules, and the limit is asked of both: the
first asking alone, and the two together.
