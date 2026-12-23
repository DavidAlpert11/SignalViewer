# expert - what does the sweep say?
Nine tables of known truth (`expert/t`), opened in the app. Rules: `expert/say.py`; checks: `test.py`, `truth.py`.

**Today.** Results shows the same green star for all of these. Seen:
| Truth | I would say | A user leaves with |
|---|---|---|
| Best at the end of the range | Still improving at gain 90, go on | **"90 is the optimum"** |
| Pure noise | No input shows an effect | **a green star on luck** |
| 5 runs, 3 inputs | Best of 5, not the optimum | **a green star** |
| Only together | Best gain rises with delay | "5, 5", then tunes one alone |
| Mass does nothing | Drop it: 4x fewer runs | "mass = 100" as if chosen |
| Two equal places | Also 30, 2 | one of them |
| All hold | The limit chose nothing | "63 of 63 hold" reads as a success |

A clear optimum and "all fail narrowly" ("the first holds at 81.3") are already answered right.

**Fix or remove first (untrue today)**
1. *tolerance (steps)* and *neighbours hold* show with no limits, where everything "holds": the corner (1, 1) gets 8, the true best 4. Hide both with no limit or when all hold.
2. `auto.py` / `[[sweep auto]]`: "the inputs act together" fires at `together >= 0.25`, which includes noise: **300 of 300** noise tables. "Try beyond it": 41 % of them. Use rules 2 and 4.
3. A full grid column named `delay` (7 values) is guessed an *output*.

**Words.** Goal turned so smaller is better. *gap* = middle set minus best. *step* = two sets next to each other on one input, the others equal. *z* = mean product of the two standardised ranks over all steps x sqrt(steps). *Real* = z > 3.

**The sentences, by worth**
1. **Not yet** (alone; the star turns grey)
   a. sets < 2 x varied inputs + 2. "Only 5 runs for 3 inputs: the best of these, not yet the optimum." / "רק 5 ריצות ל-3 קלטים: הטוב מביניהן, עוד לא האופטימום."
   b. steps >= 30, |z| < 1.64, and no input's groups differ (Kruskal p x inputs >= 0.05). "No input shows a clear effect on miss: this best may be luck. Run it again, and the ones beside it." / "לא רואים השפעה ברורה של אף קלט על miss: ייתכן שהטוב ביותר הוא מקרה. כדאי להריץ שוב אותו ואת השכנים שלו."
   Not with Monte Carlo (its verdict says it).
2. **The end of the range.** Real; a number with 3+ values, best at its end; on the best's line the last step gains > 5 % of gap and more than half the step before it; at least 3 lines, >= 80 % of their last two steps improve outward (sign z >= 2). "miss is still improving at gain = 90, the highest tried. If it can go higher, try." / "miss עדיין משתפר ב-gain = 90, הערך הגבוה ביותר שנוסה. אם אפשר לעלות עוד, כדאי לנסות."
3. **Does not matter.** Real; 5+ lines covering 80 % of sets and all values, the best on one; the largest change on any line <= 5 % of gap; holds / fails never changes on a line. "mass hardly changes miss (at most 0.0015) between 100 and 400: keep one value and save runs." / "mass כמעט לא משנה את miss (לכל היותר 0.0015) בין 100 ל-400: אפשר לקבע ערך אחד ולחסוך ריצות."
4. **Together.** Real; what is left after adding each input's own effect is >= 20 % of the variance and has z > 3 itself; on the best's slice the best value of A moves steadily with B (rank corr >= 0.8, 2+ steps), and the wrong one costs > 20 % of gap at both ends. "The best gain depends on delay: 1 at delay 1, 9 at delay 9. Change them together." / "ה-gain הטוב ביותר תלוי ב-delay: 1 כש-delay הוא 1, 9 כש-delay הוא 9. לשנות אותם יחד."
5. **Another place as good.** Do not build now: 4 of 30 wrong with noise, and rare.

"All hold" is no sentence: the count line says "all 63 hold: the limits rule nothing out" / "כל ה-63 עומדים: המגבלות לא פוסלות אף צירוף".

**Silent:** no goal; nothing holds (*Why* answers); Pareto; runs missing (C1 first); sets sampled freely, no steps (only 1a); one input (2 needs lines); 1.64 < z < 3. Never "all is well".
**Wording:** what was seen, then what to do; never p, "significant", "confidence".

**Checked**
- Noise, 4200 tables, 11 shapes: rules 2-5 said something in **0**. 1b: 87-92 % where there are 30+ steps.
- 2700 random smooth functions, truth known. End of range: 5 of 720 wrong without noise, 36 of 652 with. Together: 0 of 274, 9 of 384. 1b wrong in 3 tables.
- With more noise a true end is found less (98 -> 21 %); *Does not matter* is then never said.
- Not checked: limits that cut the grid into pieces; rounds packed near the best. The prototype takes 8 s on 30 000 sets: use `Grid.steps()`, or stay silent above 5000.

About 90 lines. If only one is built: 1; next 2.

**As built (SF-8; `svcore/sweep/conclude.py`, `conclusion.py`; `expert/check.py` is the full check)**
- Read on the sets that hold only. *End of the range*: the last step gains more than 0.75 (was 0.5) of the one before. *Luck* with limits that took sets out: 60 steps, not 30.
- Noise, 4400 tables: nothing but *may be luck* (87-92 % where there are 30 steps). Smooth functions, 5400 tables, a third of them out by a limit in half: end of range wrong 1 of 406 without noise (5 of 289 with a limit),
  24 of 466 with noise (25 of 360 with a limit); together 8 of 746; *may be luck* said wrongly in 17 tables. *Does not matter* is never said with noise.
- The one cut that separates (Data): 8 sets on each side at least, 9 of 10 right each way. Never found in 9000 tables where which sets hold was a draw.
- Solid, edge, single value, separate places: held against a plain count in `tests/test_sweep_conclusion.py`, with 0, 15 and 40 % of the runs missing.
