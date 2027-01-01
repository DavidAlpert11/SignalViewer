# NEXT - the state of the 2.0 work

The orders: [`NEXT_PROMPT.md`](NEXT_PROMPT.md) (the owner's, with his additions of 2026-12-31 at its end). At most 80 lines here. **הועבר** from session 1 to session 2, 2026-12-31 13:15.

## מה לנסות עכשיו
- **ציר זמן שמתחיל מחדש (הבקשה שלך):** לחיצה ימנית על קובץ, *ציר זמן…*, ובחירת עמודה. הקטעים שעולים מופיעים בתמונה; אפשר להשוות ביניהם, לקחת רק אחד, או לחבר ברצף. לסימון קטע משלך: גרירה על התמונה.
- קובץ נפתח ריק וקל, עם שורת הצעות אחת. אפשר לשנות מהקישור שמתחתיה, או בהגדרות > עבודה > כשקובץ נפתח.
- בהקלטה עם מסלול: "מפה ובדיקה מלאה". המפה עולה מיד, והתשובה מצטרפת אליה.
- לסמן קטע בין שני הסמנים ולבחור "איפה עוד זה נראה ככה?". "לשמור כבדיקה" מריץ את זה גם על הקובץ הבא.
- **התשובה על הקו:** לפתוח את examples/homework/step_measured.csv: המשפט מעל הגרף הריק, ולחיצה על "להראות על הסיגנל". גם בבדיקות, וגם בדוח.
- **"למה הן שונות?":** במעטפות ריצה > תוצאות, לסמן שני צירופים בטבלה וללחוץ "למה הן שונות?". האפליקציה מריצה שילובים שלהם ואומרת איזה קלט גרם להבדל, כמה, ואילו שתי ריצות מוכיחות.
- **מה בולט:** המשפט שמעל הקלטה מוצא כמעט כל תקלה ששתלנו, סופר כמה פעמים היא חזרה, ופותח בשינוי רמה שנשאר במקום "שום דבר לא בולט".
- עוד לא ב-main: "למה הסיגנל הזה קפץ כאן?", והמפה שרואים בה גובה במבט ראשון.

## State
Session **2 of at most 12** in work. Stage 1 done (VISION.md, locked). Stage 2: E0, E1b, E3, E4 done; E1 (`quick_check --fast`) done, E2 in work. Stage 4 round 1 (the flagships) in work beside it, on the owner's word to go faster. **Stage 3 (the personas) has not begun** and comes before round 2.
Back to the start: branch `backup/v1.65.1-before-2.0` = tag v1.65.1 = 4afc42e8.
**Whole check** (`gh workflow run ci -f full=true`): the last commit wholly green: **480cb0d1c** (run 53085343545, 21 of 21), with the answer on the signal, *what stands out*, `loop.py` in parts. But its goal, a development that is measurably faster, is not met yet: the owner puts it first (next step 1).

## The branches
0. In work (2027-01-01): `agent/map-glance` (memory in full mode), `agent/why-here` (the order of time in real files; row 16 on fresh seeds), `agent/first-minute` (keyboard, the result opens as a report), `agent/server-speaks` (e2e says what the server said; two requests at once). After them: screen B (the spread, `LEAP.md`), then A (*is it gone*), M3 - M5 of the map. **Then Noam hands over** (this talk was summed up already).
1. Flagship 2, *Why are they different?*: **on main** (whole check 53033782377, 21 of 21). Limits that stay: a program off 1 run in 20; 2 runs in 10 that jump by 70 %; a majority of three beside an innocent fourth; with a wide scatter it often says *how much they depend on each other is not known*.
2. The line over a recording: **on main**. 98 % of the planted faults (main had 31 %), 83 % of 104 a reader made up (30 %), nothing false in 104 quiet ones; as quick as before. Silent, and it says so: a fault on a signal that strokes; events so frequent that they are the signal's own way.
3. All other `agent/*`: merged (clock-parts, steady-2, menu-place) or replaced (which-input, which-input-2, stands-out, stands-out-2).

## Decisions (what, why, how to undo)
- The docs site is published by a finished release or by hand (31724da). Not tried on GitHub: the first release will show it.
- Files open empty, light, with suggestions; nothing heavy before it is asked for (the owner). A person's own checks file is judged at once. Undo: revert the merges of agent/open-empty and -2.
- Runs at once: at most 256 a round. A step's onset, the alignment and the spectrum's peak changed: results with `align auto` that stood right at a limit can change (CHANGELOG says so).
- ACCURACY.md row 5 is judged on the peak that is said, not the drawn bin (on stands-out): changed after a miss, by the manager, because the row speaks of the window's correction. The drawn bin stays in the output with its 15 %.
- A new ability goes to main only after a whole check on its own branch (since 2026-12-31 11:00; before it main got 24 red tests at once).

- How we work (the owner left it to the manager, 2026-12-31): three lanes by what a mistake costs, flat, the reading before the whole check, the manager builds nothing big (sv-agents). Undo: revert that commit. Two short skills are still to be written: `sv-personas` at the start of stage 3, `sv-round` before round 2.

## What was tried and failed
- Merging on a third try (2026-12-31, `agent/stands-out-3`): a browser test red twice and green then was taken for load; it was a fault of two requests at once, and it reached main for two hours. **Red twice on one branch stops the merge until there is a cause.**
- scipy.signal imported in the background after the start: red tests of areas nobody touched with it. Basemap in advance: 231 MB for everybody.
- The layers measured on GitHub: its core budget is 225 fixed seconds; make it about 7 % of the run's own, then `gh workflow run measure`.
- One cause behind the unstable tests: measured, there is none in the server.

## Unstable tests, not solved
test_remote_runs a_manager_that_wakes_up: solved. test_space_and_settings steps_from_the_keyboard (PgUp in Charts and maps, once on GitHub, cause unknown); test_own_model: solved (the library's own pick landed after the saved template). test_sweeps_reach `[he]` and test_sweeps_strip's reason: causes found and mended (`agent/steady-4`, 2027-01-01: a guide line took the focus from an open dialog; the headline named another one while it waited); watch GitHub; test_maps_names_pairs (the 3D map holds the page up to 18 s with software drawing, 3x on GitHub: its two waits are 90 s since 2026-12-31; red again = look for another cause); test_owner_map nothing_covers (unknown); (`refreshLoop` against `pollLoop`: fixed, with a test).

## Measures
- mission_run.csv: 1.65.1 empty plot 10 s, all tabs 18.6 s; now, once asked, the map's tab 0.9 s, all 10 s. After an empty opening the server works 0.2 s (was 3 - 5), 2 M x 6 CSV about 1 s (was 17).
- Zoom in a 1 GB CSV: 487 -> 13 ms (95 %). The rest: `ACCURACY.md`, `ENG_2_0.md`.
- Reading before work: 105,000 -> about 4,500 words, the skills not counted.

## A question only the owner can answer
When two of his simulation runs differ: how many inputs usually differ, and is "another navigation model" a value the program reads or other code?

## Next step
1. **Speed** (the owner, 2026-12-31: tests and build have to be fast). a) `quick_check --fast`: **on main** (7f82f233e): 16 - 50 s, was 791 s; 3 of 3 faults planted by Noam caught, 12 of 12 by Shaked; on a busy machine the closest tests answer in under a minute, a whole pass up to 4. Next there: tsc and Vitest under load (168 s). b) The whole check on GitHub: 17 - 20 minutes -> **10.8** (run 53037617364 at 5b0b29225, all 21 jobs green, alone on GitHub's machines: 12 equal browser parts, uv, Chromium cached). What holds it now: part 1/12 is one file, test_sweep_cases (648 s), and backend part 1/4 (605 s; measured anew at 91000eae0; the longest browser files: test_owner_map 559 s, test_sweep_cases 480, test_globe3d 451). c) Then the long tests (E2: 20 of 240 browser files take half the time; test_sweep_cases 725 s), by the design [`TESTS_2_0.md`](TESTS_2_0.md), step by step (step 1 on main; step 2 did not pay and was left; the holes closed and the sleeps gone through; the plan stops here). d) The packages' build, **23.3 minutes** (run 52719083889; the goal 15). What holds it is Windows alone: tools 2.5, portable 2.7 and installer 3.7 one after the other until 13.3; then *updates*, which makes version B itself (tools 1.6 + 4.4), until 22.8. **Built: 16.0** on `agent/build-fast` (run 53029891949 green; Windows without the .zip, the owner's word); being read by a senior reviewer. A release runs with no `ci` beside it. A change that does not move its number is reverted.
1b. The code's structure (the owner's question): answered, [`MODULAR_2_0.md`](MODULAR_2_0.md): three steps, no rewrite; step 2 done. The tests designed from a blank page: answered in [`TESTS_2_0.md`](TESTS_2_0.md): nothing to delete, five holes closed. MODULAR's steps 1 - 3 are on main.
1c. **The leap** (the owner: *I have not seen yet the round of vision and boldness*): [`LEAP.md`](LEAP.md): C, the answer drawn on the signal; W, the engine of *why did this jump here* ([`WHY_HERE.md`](WHY_HERE.md), ACCURACY row 16 committed before the build); then B, the spread; then A, is it gone. The map: [`MAP_2_0.md`](MAP_2_0.md) (the video he sent cannot be opened here): M1 + M2 first. C, the answer on the signal: **on main** (run 53061767669). In work: W, `agent/why-here` (the order of time was wrong in real files; being mended); M1 + M2, `agent/map-glance` (heights over the Kinneret, pale roads). On the manager's list: a heading over north in *follows* (`track`): "strays by 358 deg"; a mend was taken out, it let a fail pass; perhaps the checks file says that a signal is a heading. The process tests that were red on macOS: on main (`agent/steady-3`; two were faults for users).
2. The two branches above, each by `sv-agents`.
3. Stage 3, the personas (write `sv-personas` from the first real run); then round 2 (`sv-round`), and Or's opinion at the end of round 1.
First thing in a new session: skill `sv-company`; `nproc`.
