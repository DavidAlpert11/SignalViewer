# NEXT - the state of the 2.0 work

The orders: [`NEXT_PROMPT.md`](NEXT_PROMPT.md) (the owner's, with his additions of 2026-12-31 at its end). At most 80 lines here. **הועבר** from session 1 to session 2, 2026-12-31 13:15.

## מה לנסות עכשיו
- קובץ נפתח ריק וקל, עם שורת הצעות אחת. אפשר לשנות מהקישור שמתחתיה, או בהגדרות > עבודה > כשקובץ נפתח.
- בהקלטה עם מסלול: "מפה ובדיקה מלאה". המפה עולה מיד, והתשובה מצטרפת אליה.
- לסמן קטע בין שני הסמנים ולבחור "איפה עוד זה נראה ככה?". "לשמור כבדיקה" מריץ את זה גם על הקובץ הבא.
- יישור זמנים, ספקטרום ותגובת מדרגה מדויקים יותר; זום בקובץ CSV גדול מהיר בהרבה.
- עוד לא ב-main: "למה הן שונות?", עמודה שרק חלק ממנה עולה כזמן, והמשפט החדש שאומר מה בולט.

## State
Session **2 of at most 12** starts here. Stage 1 done (VISION.md, locked). Stage 2: E0, E1b, E3, E4 done; E1 (`quick_check --fast`) and E2 put off. Stage 4 round 1 (the flagships) in work beside it, on the owner's word to go faster. **Stage 3 (the personas) has not begun** and comes before round 2.
Back to the start: branch `backup/v1.65.1-before-2.0` = tag v1.65.1 = 4afc42e8.
**Whole check** (`gh workflow run ci -f full=true`): **wholly green on 3a81a9a** (run 52952111453, 15 jobs, Linux), the first one since the app was changed; what came after it is documents only. The second green run on one commit, which ends stage 2, is still to come.

## The branches (all pushed; no agent runs)
1. **`agent/which-input`** (557c1af), flagship 2, *Why are they different?*. Two opus reviews answered (`docs/dev/reviews/2_0/` there). Before the merge: merge main; test_begin_later.py `[list]` :191 and :286 were red on GitHub (run 52946387353), pass locally, cause not checked (it touches loop.py ~1395 and launch/jobs.py Aside); quick_check whole; a third short opus look at the pooled rule. Known limits: a program off 1 run in 20 still gets 4.5 % wrong names; majority of three beside an innocent fourth names nobody.
2. **`agent/clock-parts`** (5181d53), **the owner's request, first in the queue**: a column that is reset, or jumps and rises only in places, as the time (his words: `OWNER.md`; the second: "it can be just a column whose values jump there, and then there is a stretch in which time rises continuously"). The rule, loaders and CLI are built and tested. **The screen was never opened in a browser.** Open: marking a stretch by its two ends (mouse, keys), also where none was found; grey for what is in no part; say `notRising` / `joinedParts`; e2e in both languages; docs; 1.65.1 both ways; `_rising` is a Python loop (speed on millions of rows); backend core tests never finished.
3. **`agent/stands-out`** (a8e66dc, base fbfee2a): the line over a recording finds 97.3 % of planted faults (27 % before), 0 % false on quiet ones (33 %); fresh seeds 98.0 / 0.0. Before the merge: main (tools/accuracy.py by hand); one red core test, test_generic_recordings `k_can.log` (a real bump is said before the GNSS loss: the CAN names hide the pair that silences it); every e2e that reads the line; the 1 GB CSV; 20 M rows take 35 s / 2.9 GB (goal 30 / 2).
4. All other `agent/*`: merged.

## Decisions (what, why, how to undo)
- The docs site is published by a finished release or by hand (31724da). Not tried on GitHub: the first release will show it.
- Files open empty, light, with suggestions; nothing heavy before it is asked for (the owner). A person's own checks file is judged at once. Undo: revert the merges of agent/open-empty and -2.
- Runs at once: at most 256 a round. A step's onset, the alignment and the spectrum's peak changed: results with `align auto` that stood right at a limit can change (CHANGELOG says so).
- ACCURACY.md row 5 is judged on the peak that is said, not the drawn bin (on stands-out): changed after a miss, by the manager, because the row speaks of the window's correction. The drawn bin stays in the output with its 15 %.
- A new ability goes to main only after a whole check on its own branch (since 2026-12-31 11:00; before it main got 24 red tests at once).

## What was tried and failed
- scipy.signal imported in the background after the start: red tests of areas nobody touched with it. Basemap in advance: 231 MB for everybody.
- The layers measured on GitHub: its core budget is 225 fixed seconds; make it about 7 % of the run's own, then `gh workflow run measure`.
- One cause behind the unstable tests: measured, there is none in the server.

## Unstable tests, not solved
test_sweeps_reach `[he]` (Escape pressed before Settings registered it: `components/away.ts` useEffect, try useLayoutEffect, prove by forcing the order); test_maps_names_pairs (the 3D map holds the page up to 18 s with software drawing); test_owner_map nothing_covers (unknown); `refreshLoop` against `pollLoop`: an older answer may overwrite a newer one.

## Measures
- mission_run.csv: 1.65.1 empty plot 10 s, all tabs 18.6 s; now, once asked, the map's tab 0.9 s, all 10 s. After an empty opening the server works 0.2 s (was 3 - 5), 2 M x 6 CSV about 1 s (was 17).
- Zoom in a 1 GB CSV: 487 -> 13 ms (95 %). The rest: `ACCURACY.md`, `ENG_2_0.md`.
- Reading before work: 105,000 -> about 4,500 words, the skills not counted.

## A question only the owner can answer
When two of his simulation runs differ: how many inputs usually differ, and is "another navigation model" a value the program reads or other code?

## Next step
1. clock-parts to its end (the owner waits for it), with pictures to him. 2. which-input. 3. stands-out. Each: merge main into it, finish, whole check on the branch, merge. 4. The three unstable tests; the whole check green twice on one commit: the end of stage 2. 5. Stage 3, the personas; then round 2.
First thing in a new session: `nproc`; with 2 cores one builder that runs tests, with 4 or more two or three.
