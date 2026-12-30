# NEXT - the state of the 2.0 work

The orders: [`NEXT_PROMPT.md`](NEXT_PROMPT.md) (the owner's, with his additions of 2026-12-31 at its end). At most 80 lines here.

## מה לנסות עכשיו
- ב-main עוד אין שינוי במסך: הוא מתנהג כמו 1.65.1. חדשים: החזון (`docs/dev/VISION.md`), המחקר (`docs/dev/research/`) ורף הדיוק (`docs/dev/ACCURACY.md`).
- בדרך, בענף `agent/open-first`: הרצה עם מפה נפתחת מיד, אפשרות "רק תצוגה מתאימה" בהגדרות > עבודה, והדבקת נתיב של קובץ. עוד לא גמור: המפקח מצא 12 תקלות, והן בתיקון.

## State
Session **1 of at most 12**. Stage 1 done (vision locked). **Stage 2 in work**: measured; the plan `ENG_2_0.md` is with the architect.
Back to the start: branch `backup/v1.65.1-before-2.0` = tag v1.65.1 = 4afc42e8.
Nothing of the app's code changed on main; the full suites did not run in this session.

## Branches
- `agent/open-first` (6d923cb, pushed): flagship 1's first part, reviewed by opus, not mergeable as it is. `agent/open-first-2`: the fixes, a builder has it. It was begun before stage 2, out of order: it is finished because it is written, nothing more of stage 4 starts before stage 2 ends.

## Decisions (what, why, how to undo)
- The docs site is published by a finished release or by hand (`docs.yml`, `workflow_run` on *build*). Undo: revert 31724da. Not tried on GitHub: the first release will show it.
- The vision: three flagships, each with its limits (the architect's eight changes are in). Undo: only with new evidence.
- Default of *When a file opens*: stays *a view that fits, or a quick look*: an empty plot is what the first minute suffers from. The third choice is there for who wants it.
- Working mode (owner, 2026-12-31): the manager decides, splits, reads diffs, merges; builders build.

## Measures (2 cores, this cloud machine)
- examples/gnc_end_to_end/mission_run.csv, 1.65.1: empty plot 10 s, all tabs 18.6 s. agent/open-first: map tab 0.8 - 0.9 s, the line 8 - 11 s, all tabs 9 - 12 s. (Headless, drawn without a graphics card: when the picture itself is seen was not measured.)
- Engineering: the table in `ENG_2_0.md`.

## A question only the owner can answer
When two of your simulation runs differ: how many inputs usually differ, and is "another navigation model" a value the program reads or other code? It decides whether flagship 2 leads or is one button.

## Next step
1. Lock ENG_2_0.md by the architect's answer; its builders. 2. Merge open-first-2 after its diff and checks. 3. Measure again, the whole backend and e2e, hand over to session 2 (stage 3).
