# NEXT - the state of the 2.0 work

The orders: [`NEXT_PROMPT.md`](NEXT_PROMPT.md) (the owner's, with his additions of 2026-12-31 at its end). At most 80 lines here. **הועבר** from session 1 to session 2, 2026-12-31 13:15.

## מה לנסות עכשיו
- **ציר זמן שמתחיל מחדש (הבקשה שלך):** לחיצה ימנית על קובץ, *ציר זמן…*, ובחירת עמודה. הקטעים שעולים מופיעים בתמונה; אפשר להשוות ביניהם, לקחת רק אחד, או לחבר ברצף. לסימון קטע משלך: גרירה על התמונה.
- קובץ נפתח ריק וקל, עם שורת הצעות אחת. אפשר לשנות מהקישור שמתחתיה, או בהגדרות > עבודה > כשקובץ נפתח.
- בהקלטה עם מסלול: "מפה ובדיקה מלאה". המפה עולה מיד, והתשובה מצטרפת אליה.
- לסמן קטע בין שני הסמנים ולבחור "איפה עוד זה נראה ככה?". "לשמור כבדיקה" מריץ את זה גם על הקובץ הבא.
- עוד לא ב-main: "למה הן שונות?", והמשפט החדש שאומר מה בולט.

## State
Session **2 of at most 12** in work. Stage 1 done (VISION.md, locked). Stage 2: E0, E1b, E3, E4 done; E1 (`quick_check --fast`) and E2 put off. Stage 4 round 1 (the flagships) in work beside it, on the owner's word to go faster. **Stage 3 (the personas) has not begun** and comes before round 2.
Back to the start: branch `backup/v1.65.1-before-2.0` = tag v1.65.1 = 4afc42e8.
**Whole check** (`gh workflow run ci -f full=true`): **wholly green on 2acdf8bb1** (run 52969157543, 15 jobs, Linux), main with clock-parts; before it 3a81a9a. A second run on it had one red e2e: a real fault, a menu drawn in the corner and then jumping (fixed, agent/menu-place). Two green runs on one commit, which end stage 2, are still to come.

## The branches (all pushed; no agent runs)
0. **`agent/which-input-3`** (an opus builder): with 2 - 5 inputs and uneven scatter a wrong name came in 3 - 4.6 % of the answers (promise: 1 %); 14 inputs alone had been measured. Findings: ten, in that branch's review.
1. **`agent/which-input`** (557c1af; a builder finishes it on `agent/which-input-2`), flagship 2, *Why are they different?*. Two opus reviews answered (`docs/dev/reviews/2_0/` there). Before the merge: merge main; test_begin_later.py `[list]` :191 and :286 were red on GitHub (run 52946387353), pass locally, cause not checked (it touches loop.py ~1395 and launch/jobs.py Aside); quick_check whole; a third short opus look at the pooled rule. Known limits: a program off 1 run in 20 still gets 4.5 % wrong names; majority of three beside an innocent fourth names nobody.
2. **`agent/clock-parts`**: done. Two opus readings (15 + 6 findings, all answered but the live one in `docs/limitations.md`). Its numbers: a stretch is found in 0.1 - 3 s on 5 M rows, 10 s for thousands of turns.
3. **`agent/stands-out`** (a builder finishes it on `agent/stands-out-2`; a8e66dc, base fbfee2a): the line over a recording finds 97.3 % of planted faults (27 % before), 0 % false on quiet ones (33 %); fresh seeds 98.0 / 0.0. Before the merge: main (tools/accuracy.py by hand); one red core test, test_generic_recordings `k_can.log` (a real bump is said before the GNSS loss: the CAN names hide the pair that silences it); every e2e that reads the line; the 1 GB CSV; 20 M rows take 35 s / 2.9 GB (goal 30 / 2).
4. All other `agent/*`: merged.

## Decisions (what, why, how to undo)
- The docs site is published by a finished release or by hand (31724da). Not tried on GitHub: the first release will show it.
- Files open empty, light, with suggestions; nothing heavy before it is asked for (the owner). A person's own checks file is judged at once. Undo: revert the merges of agent/open-empty and -2.
- Runs at once: at most 256 a round. A step's onset, the alignment and the spectrum's peak changed: results with `align auto` that stood right at a limit can change (CHANGELOG says so).
- ACCURACY.md row 5 is judged on the peak that is said, not the drawn bin (on stands-out): changed after a miss, by the manager, because the row speaks of the window's correction. The drawn bin stays in the output with its 15 %.
- A new ability goes to main only after a whole check on its own branch (since 2026-12-31 11:00; before it main got 24 red tests at once).

- How we work (the owner left it to the manager, 2026-12-31): three lanes by what a mistake costs, flat, the reading before the whole check, the manager builds nothing big (sv-agents). Undo: revert that commit. Two short skills are still to be written: `sv-personas` at the start of stage 3, `sv-round` before round 2.

## What was tried and failed
- `test_sweeps_reach [he]`, *Settings registers Escape too late*: tried with a layout effect and Escape pressed in the very task that draws the dialog: it passes without the change too, also when its code comes late. The cause is another one.
- scipy.signal imported in the background after the start: red tests of areas nobody touched with it. Basemap in advance: 231 MB for everybody.
- The layers measured on GitHub: its core budget is 225 fixed seconds; make it about 7 % of the run's own, then `gh workflow run measure`.
- One cause behind the unstable tests: measured, there is none in the server.

## Unstable tests, not solved
test_space_and_settings steps_from_the_keyboard (PgUp in Charts and maps, once on GitHub, cause unknown); test_own_model: solved (the library's own pick landed after the saved template). test_sweeps_reach `[he]` (cause unknown, see above); test_maps_names_pairs (the 3D map holds the page up to 18 s with software drawing, 3x on GitHub: its two waits are 90 s since 2026-12-31; red again = look for another cause); test_owner_map nothing_covers (unknown); (`refreshLoop` against `pollLoop`: fixed, with a test).

## Measures
- mission_run.csv: 1.65.1 empty plot 10 s, all tabs 18.6 s; now, once asked, the map's tab 0.9 s, all 10 s. After an empty opening the server works 0.2 s (was 3 - 5), 2 M x 6 CSV about 1 s (was 17).
- Zoom in a 1 GB CSV: 487 -> 13 ms (95 %). The rest: `ACCURACY.md`, `ENG_2_0.md`.
- Reading before work: 105,000 -> about 4,500 words, the skills not counted.

## A question only the owner can answer
When two of his simulation runs differ: how many inputs usually differ, and is "another navigation model" a value the program reads or other code?

## Next step
1. clock-parts: merged 2026-12-31; its last whole check had two red e2e, one a test of its own that opened a menu too early (fixed), one the known test_maps_names_pairs. 2. which-input: an opus reading, then merge. 3. stands-out: the same. Each: merge main into it, finish, whole check on the branch, merge. 4. The three unstable tests; the whole check green twice on one commit: the end of stage 2. 5. Stage 3, the personas; then round 2.
First thing in a new session: `nproc`; with 2 cores one builder that runs tests, with 4 or more two or three.
