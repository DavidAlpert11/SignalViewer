# comparer (Noam, control engineer): where did A and B part?
Pictures: `lab/comparer/`. Truth scripts: `truth.py`, `lag.py` there.

**Answer reached: gyro_q.** In B it ramps away from about 43 s (B's clock) to +1.6 and stays, while pitch goes flat. A rate cannot stay at 1.6 with a constant angle: the gyro is biased; elevator and pitch react. **The app gave me the pictures; it never said this, and it named four different "firsts".**

## 1. Path
1. Opened both files. Toast: "Next: compare the 2 files · Compare · **where did they part?**" - my exact question, one click (04). Excellent.
2. Investigate (05): "elev_cmd, gyro_q, elev_pos and 1 more parted first (between 42.18 and 44.1 s)". A page of tables added nothing (~3 min).
3. **Plot the first 4** (08): the answer in 10 seconds.
4. Compare (09): pitch_ref 85.7 %, "Different" - Investigate had just called it "the same". Pressed **Align**: my aligned plots came apart (10). (~5 min.)
5. Paired altitude with alt_m by hand. Compare used it; Investigate still said "1 signal only in A, 1 only in B" (12).
6. Ctrl+K "error": **Error in every plot with two lines** (15) - the best picture; nothing led me there.
7. What changed (19, 20); Align time (22); Automatic report (23, 24).

## 2. One question per screen
| Screen | My question | Biggest thing there |
|---|---|---|
| Files open | what next? | the empty plot; the right answer is in a small toast |
| Where they parted (63 controls, 376 words) | which one, when? | title and 7 settings; the answer names three signals "and 1 more" |
| Compare (81 controls) | how do they differ? | run pickers; "compared as recorded" in small text |
| What changed | what is odd in B? | a confident wrong sentence |

## 3. The claims, graded against the CSVs
Truth: B's clock is +1.700 s. gyro_q and elev_cmd leave at 43.0-43.1 s, elev_pos with them (samples cannot order these three), pitch about 0.5 s later, altitude at about 45 s, ending 12 m low. pitch_ref is identical. After 72 s in B: pitch slope 0.003/s, gyro 1.60; in A both are 0.

| Claim | Grade |
|---|---|
| A moved by 1.7 s; differs most in gyro_q | right |
| parted between 42.18 and 44.1 s | right, wide |
| "their order cannot be told" | right for three; pitch is visibly later |
| case card: "first: elev_cmd at 43.14 s"; another line-up: "first: elev_pos" | not known, said confidently |
| elev_pos "follows gyro_q, same shape, ~0.48 s behind" | wrong |
| pitch "same shape, ~4.6 s behind" elev_pos; ~4.4 s behind gyro_q | wrong: starts ~0.5 s after |
| "1.7 s later (± 0.00069 s)", applies 1.69834 | error 0.0017 s, outside its own ± |
| What changed: "likeliest to matter: pitch_ref" | wrong; same with "Compare with A" on |
| Report: "First to diverge: pitch at 42.5 s" | wrong; its own table has elev_pos at 41.7 |
| cause or effect | not answered, honestly |

## 4. Findings, worst first
1. **Bug: Align breaks aligned plots** (30, 31, 32; repeated from a clean start). Plot the first 4 > Compare > Align. The tab already holds a 1.7 s shift; Align adds -1.698 s to B; the curves end 1.7 s apart. Undo restores.
2. **Bug: the report contradicts itself** (23, 24): "first to diverge: pitch at 42.5", its table elev_pos 41.7, its next chapter elev_pos first in a four-way tie. gyro_q, the largest difference, has "First diverged: -".
3. **What changed compared with A ignores A** (20). pitch_ref does the same in both runs (5x at -3 s), yet is "likeliest to matter".
4. **Bug: after Align, "times on B's clock" is false** (12): it shows 41.84 for B's recorded 43.54. The kept case turns "differs", listing four "changes" that are mostly the clock shift. The report also says "B's time", with no mention of the shift that I found.
5. **Bug: A's parting marks sit 1.7 s early** (08, 08b): blue dashes at 41.44, A's own clock, on a plot where A is drawn shifted.
6. **Three sizes for one difference** (15, 16): largest pitch_ref error is 0.83 in the title, 5 in that plot, 2.915 in the table; the truth on B's samples is 0.
7. **Compare judges unaligned clocks**: 3 Different / 0 Same before Align, 1 / 3 after.
8. Each question silently becomes a case: three, unasked (21).

**Same question twice:** Where they parted, the report's Differences, What changed + Compare with A, Compare's list. **Keep** Where they parted, with Compare for "how much".
**Good, leave:** the toast, Plot the first 4, the over-time strip, the tie wording, "still apart at the end" (25: over 41 - 46 s it left gyro_q and pitch).

## 5. Remove / add
Remove or hide:
1. "first: X at T" on the case card in a tie -> "4 parted together, 42.2 - 44.1 s".
2. "Follows ... ~4.6 s behind".
3. The report's "First to diverge".
4. Compare's verdict before alignment -> "Clocks differ by 1.7 s - compared after lining up. [As recorded]".
5. The seven settings, behind "Lined up from the start · change".

Add:
1. On top of the parted page, the plots, and one line: "gyro_q left and stayed; the others came back."
2. Offer altitude / alt_m as a pair, and use pairs everywhere.

## 6. What do we not know that we do not know?
- Does the app ever test signals **against each other**? Gyro against the slope of pitch solved this; "who was first" never could, inside a feedback loop.
- Which clock did the user write in the logbook: the recorded one or the shifted one?
