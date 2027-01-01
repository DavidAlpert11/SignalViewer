# Third reading of which-input (opus, 2026-12-31, on 08eefd548)
Rates: wrong names among the answers given; one true culprit (p1); noise as a part of the gap. Scripts beside this file.
1. MUST - which_input.py ~346 (`_again`, `floor_of`): 2-5 inputs, scatter differs between the ends -> over 1 % wrong (docs/two-runs.md promises about 1 in 100).
   2 % without the culprit's B value and 20 % with it: k=2 163/4445 (3.7 %), k=4 77/1921 (4.0 %), k=5 59/1281 (4.6 %). 5 % and 20 %: 2.9 / 3.5 / 3.4 %.
   Equal 20 %: k=2 1.5 %, k=4 1.8 %, k=5 1.0 %; 15 %: 0.4-0.7 %. Said with no hedge: "p1 and p2 matter, but only together", p2 does nothing. k=6, 14 hold (0.15, 0.04 %).
   POOLED lowered to 2: k=4 4/2801, k=5 5/2565, answered 82-87 % (was 10-12 %); k=3 stayed 1.1 %: 2-3 inputs need more fresh seeds or a hedge.
   Did not help: the larger end's scatter; an own-scatter test on 3 seeds. Row 13 of tools/accuracy.py tries only k=14.
2. SHOULD - A's and B's seeds differ: "chance" named wrongly with skewed noise. Lognormal 10 %: k=2 3.0 %, k=4 2.8 %, k=9 2.6 %; gaussian k=2 1.4 %. `_again` skips chance, `pooled` is off: judged on one pair.
   Measure it on the other seeds too, or do not name it beside another input.
3. SHOULD - which_words.py verdict `none`: false when the culprit falls under the floor. One input did it all, k=9: "No single input explains the difference" 102/3587 at 20 %, 240/1563 at 30 %, 143/471 at 40 %.
   And "it takes several at once" when over half is unexplained. With a random program and `none`: "cannot tell: no input stands out from the scatter". Row 13 does not count these as wrong.
4. SHOULD - `_begin`: check then set with no lock; two starts at once both ok, the second replaces the first in `_GOING` ("File exists: why_1"), Stop returns False (p1.py). A lock around check and set.
5. SHOULD - `_searched` / jobs.py `Aside`: a search cut off (kill -9; closing the app, read) is told as the study's end and RUNS THE USER'S OWN COMMAND for a study's end (n1.py). `why_N` and `old_<date>` stay.
   For action `why`: drop the dead line, or say it was the search; no command; the orphan why_N removed at the next search.
6. SHOULD - `runs_of`: the study is not held between batches; a round asked right after `start` was accepted and ended the search 4 of 4. Hold `loop.runner(s)` for the whole search, set `begun` inside it.
7. NOTE - `stop` before the batch's job exists kills nothing (4.1 s). After `_job`, look at `g.stop` again.
8. NOTE - files a program writes outside its results folder, named by its inputs, are written over when A and B run again (o1.py). A line in docs/two-runs.md (and he).
9. NOTE - study moved during a search: "Nothing was sent: there is no .../program.py" though runs were sent; why_1, why_2 stay. Say that the study was moved.
10. NOTE - Hebrew: "p1 ו-מקריות" -> "ומקריות" (no hyphen before a Hebrew word). `rec_recording` "או של למה הן שונות": the name in quotation marks.
