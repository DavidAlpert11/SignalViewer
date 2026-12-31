# NEXT - the state of the 2.0 work

The orders: [`NEXT_PROMPT.md`](NEXT_PROMPT.md) (the owner's, with his additions of 2026-12-31 at its end). At most 80 lines here.

## מה לנסות עכשיו
- קובץ נפתח ריק וקל, עם שורת הצעות אחת. אפשר לשנות מהקישור שמתחתיה, או בהגדרות > עבודה > כשקובץ נפתח.
- בהקלטה עם מסלול: "מפה ובדיקה מלאה". המפה עולה מיד, והתשובה מצטרפת אליה.
- הדבקת נתיב של קובץ בחלון הפתיחה, גם עם מירכאות.
- מעטפות ריצה: מספר ההרצות במקביל שמקלידים בזמן סבב הוא מה שרץ באמת. אחרי "הרצה חוזרת" התוצאות נשארות על המסך.
- בבנייה, עוד לא ב-main: "למה הן שונות?" (סריקות), "איפה עוד זה נראה ככה?" (גרפים), ופקודת הדיוק.

## State
Session **1 of at most 12**. Stage 1 done. Stage 2: E0, E4, E1b merged; E3 in work; **cut** (the owner: too slow, 2026-12-31): E2 and the split of layers wait. Stage 4's flagships began beside it, on his word to go faster; stage 3 (the personas) still has to come before round 2.
Back to the start: branch `backup/v1.65.1-before-2.0` = tag v1.65.1 = 4afc42e8.
**The last commit whose whole check was green:** 087c21c + E0 (run 52860724931): the app as 1.65.1. Since then each whole check had one to four red browser tests, a different one each time; those looked into were faults of the product four times of six, and are fixed.
This cloud session's process restarts now and then and its agents stop: resume them with SendMessage; they commit often.
Way of working since 07:30: three builders side by side, whole checks on GitHub (`ci -f full=true`), a red test of an area nobody touched is listed below and does not stop the rest.

## Branches
- `agent/which-input` (flagship 2), `agent/where-else` (flagship 3), `agent/accuracy` (E3), `agent/open-empty-2` (what may be left of the empty opening): from 26eb7d1, builders have them. Not pushed until they end.
- All other `agent/*`: merged.

## What was tried and failed
- scipy.signal imported in the background 2 s after the start: with it two whole checks had 3 - 4 red browser tests of areas nobody touched, without it none of them. Not proved to be the cause; it saved a second, so it is out. Basemap in advance: 231 MB for people who never open a map.
- The layers measured on GitHub: see Next step 2.

## Decisions (what, why, how to undo)
- The docs site is published by a finished release or by hand (`docs.yml`, `workflow_run` on *build*). Undo: revert 31724da. Not tried on GitHub: the first release will show it.
- The vision: three flagships, each with its limits (the architect's eight changes are in). Undo: only with new evidence.
- Default of *When a file opens*: **empty, with suggestions, nothing heavy before it is asked for** (the owner, 2026-12-31, over the manager's earlier choice). In work: `agent/open-empty`. Undo: revert its merge.
- Working mode (owner, 2026-12-31): the manager decides, splits, reads diffs, merges; builders build.

## Measures (2 cores, this cloud machine)
- examples/gnc_end_to_end/mission_run.csv, 1.65.1: empty plot 10 s, all tabs 18.6 s. a77d890: map tab 0.9 s, the line 8.4 s, all tabs 10.0 s. (Headless, drawn without a graphics card: when the picture itself is seen was not measured.)
- Engineering: the table in `ENG_2_0.md`.

## A question only the owner can answer
When two of your simulation runs differ: how many inputs usually differ, and is "another navigation model" a value the program reads or other code? It decides whether flagship 2 leads or is one button.

## Next step
1. Read and merge the four branches, each after its checks; an opus reviewer on flagship 2 (runs, numbers) and on `like()` / the requirement kind of flagship 3 (files, 1.65.1).
2. Stage 3: the personas on the new state, then round 2.
3. Listed, cause not known (each seen once under load): test_sweeps_command_preview (the star in a tried run's row), test_sweeps_flow (one plot), test_sweeps_in_sight (Hebrew start), test_sweeps_command_line (start from), test_pair_side_by_side, test_owner_map (nothing covers), test_night (estimate). A nightly round for them once, with one builder.
4. E1 (`quick_check --fast`; the core's budget a share of the run's seconds), when a stage waits anyway.
5. Known and open: with a site file the *Mission* tab still takes the screen off the map; `RunsFar` does not say what holds the number; the line over the map comes after 8 s: 3 s of it is the check itself, the rest was not looked into.
