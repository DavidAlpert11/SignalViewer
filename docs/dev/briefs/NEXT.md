# NEXT - the state of the 2.0 work

The orders: [`NEXT_PROMPT.md`](NEXT_PROMPT.md) (the owner's, with his additions of 2026-12-31 at its end). At most 80 lines here.

## מה לנסות עכשיו
- הקלטה עם מסלול (`examples/gnc_end_to_end/mission_run.csv`): לשונית המפה עולה מיד, כתוב שהריצה בבדיקה, והתשובה מצטרפת לאותה מפה.
- הגדרות > עבודה > כשקובץ נפתח: "רק תצוגה מתאימה".
- הדבקת נתיב של קובץ בחלון הפתיחה, גם עם מירכאות. ידוע ובתיקון: Enter על תיקייה בכונן רשת איטי מחכה.
- לא גמור: בדיקה מלאה ירוקה על main (ארבע בדיקות מסך אדומות, בתיקון).

## State
Session **1 of at most 12**. Stage 1 done (vision locked). **Stage 2 in work** (`ENG_2_0.md`): E0 and E4 merged; E1b built, with an opus reviewer; E1, E3, E2 not begun.
Back to the start: branch `backup/v1.65.1-before-2.0` = tag v1.65.1 = 4afc42e8.
**The last commit whose whole check was green:** 087c21c + E0 (run 52860724931): the app as 1.65.1. On 45f8e12 (run 52873379782): 4 e2e tests red - test_rl_loading (ours: Enter in Open waits for the completion), test_local_place, test_nav_hebrew (the ground under the mouse), test_study_loop.
This cloud session's process restarts now and then and its agents stop: resume them with SendMessage; they commit often.

## Branches (local worktrees; push before a hand-over)
- `agent/e1b-pool` (b24e095): runs at once are what was typed; waits for the opus review. `agent/open-first-3`: the four red tests, a builder has it.
- `agent/open-first`, `-2`, `agent/e0-ci`, `agent/e4-docs`: merged.

## Decisions (what, why, how to undo)
- The docs site is published by a finished release or by hand (`docs.yml`, `workflow_run` on *build*). Undo: revert 31724da. Not tried on GitHub: the first release will show it.
- The vision: three flagships, each with its limits (the architect's eight changes are in). Undo: only with new evidence.
- Default of *When a file opens*: stays *a view that fits, or a quick look*: an empty plot is what the first minute suffers from. The third choice is there for who wants it.
- Working mode (owner, 2026-12-31): the manager decides, splits, reads diffs, merges; builders build.

## Measures (2 cores, this cloud machine)
- examples/gnc_end_to_end/mission_run.csv, 1.65.1: empty plot 10 s, all tabs 18.6 s. a77d890: map tab 0.9 s, the line 8.4 s, all tabs 10.0 s. (Headless, drawn without a graphics card: when the picture itself is seen was not measured.)
- Engineering: the table in `ENG_2_0.md`.

## A question only the owner can answer
When two of your simulation runs differ: how many inputs usually differ, and is "another navigation model" a value the program reads or other code? It decides whether flagship 2 leads or is one button.

## Next step
1. Merge open-first-3, then e1b-pool (CHANGELOG line in its report: *Runs: the number of runs at once you type while a round runs is now what really runs (before, never more than the computer's cores); when the cores for runs, or the maximum, hold it back, the screen says so.*). Whole check: `gh workflow run ci -f full=true`, until green twice on one commit.
2. E1: first make `make_test_map.py`'s core budget a share of the run's own seconds (about 7 %), not 225 fixed: on GitHub's slower machine core lost a tenth of its lines, so the measured layers were not taken; then `gh workflow run measure` (65 min), commit the two files, then `--fast`.
3. E3, E2. Flaky under load, seen in the measure run: test_owner_map (nothing covers the aircraft), test_features (compare same segment across runs), test_night (estimate).
4. Measure again, hand over to the next session: stage 3.
