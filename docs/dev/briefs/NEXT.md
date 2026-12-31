# NEXT - the state of the 2.0 work

The orders: [`NEXT_PROMPT.md`](NEXT_PROMPT.md) (the owner's, with his additions of 2026-12-31 at its end). At most 80 lines here.

## מה לנסות עכשיו
- הקלטה עם מסלול (`examples/gnc_end_to_end/mission_run.csv`): לשונית המפה עולה מיד, כתוב שהריצה בבדיקה, והתשובה מצטרפת לאותה מפה. המפה נבנית פעם אחת.
- הגדרות > עבודה > כשקובץ נפתח: "רק תצוגה מתאימה".
- הדבקת נתיב של קובץ בחלון הפתיחה, גם עם מירכאות.
- מעטפות ריצה: מספר ההרצות במקביל שמקלידים בזמן סבב הוא מה שרץ באמת, וכשמשהו מגביל אותו כתוב מה.
- לא גמור: על מחשב איטי מאוד, בדוגמה "ניווט הנחיה ובקרה", לשונית המפה עלולה לא להופיע (בתיקון).

## State
Session **1 of at most 12**. Stage 1 done (vision locked). **Stage 2 in work** (`ENG_2_0.md`): E0, E4, E1b merged; E1, E3, E2 not begun.
Back to the start: branch `backup/v1.65.1-before-2.0` = tag v1.65.1 = 4afc42e8.
**The last commit whose whole check was green:** 087c21c + E0 (run 52860724931): the app as 1.65.1. On 428c1f9 (run 52894285566) all but two e2e tests: test_chain (went to another tab: ours, seen on a slowed machine), test_sweeps_examples_columns (the menu row *ten flights*).
This cloud session's process restarts now and then and its agents stop: resume them with SendMessage; they commit often.

## Branches
- `agent/open-first-4` (local until merged): those two tests; a builder has it. All others of `agent/*` are merged.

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
1. Merge open-first-4 after its diff and checks; the whole check (`gh workflow run ci -f full=true`) green twice on one commit. A red test: find the cause, no second try as a cure. Seen once under load, cause not known: test_study_loop (rounds live), test_sweeps_flow (one plot), test_sweeps_in_sight (Hebrew start), test_sweeps_command_line (start from), test_pair_side_by_side, test_owner_map (nothing covers), test_night (estimate).
2. E1: first make `make_test_map.py`'s core budget a share of the run's own seconds (about 7 %), not 225 fixed: on GitHub's slower machine core lost a tenth of its lines, so the measured layers were not taken; then `gh workflow run measure` (65 min), commit the two files, then `--fast`.
3. E3 (`tools/accuracy.py`), E2. Measure again by the table of ENG_2_0.md. Then stage 3.
4. Known and open: with a site file the *Mission* tab still takes the screen off the map; the list of other computers' runs (`RunsFar`) does not say what holds the number; the line over the map comes after 8 s: 3 s of it is the check itself, the rest was not looked into.
