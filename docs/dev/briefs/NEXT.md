# NEXT - the state of the 2.0 work

The orders: [`NEXT_PROMPT.md`](NEXT_PROMPT.md) (the owner's, with his additions of 2026-12-31 at its end). At most 80 lines here. **הועבר** from session 2 to session 3, 2027-01-01 (before: session 1 to 2, 2026-12-31 13:15). Rewritten 2027-01-01 after a stranger's test.

## מה לנסות עכשיו
- **המפה במבט ראשון, בלי הסתרות:** המסלול כולו נראה בין החלוניות, והתוויות לא נכתבות זו על זו. אחרי נגיעה במפה היא לא זזה לבד; *התאם הכול* (0) מסדר שוב.
- **הפער הגדול ביותר, במבט ראשון על המפה:** הקלטה עם אמת וניווט (למשל mission_run.csv), "מפה ובדיקה מלאה": שורה בתחתית המפה אומרת כמה הניווט התרחק ומתי, ולחיצה מובילה לשם. פס על המסלול מראה איפה לא הייתה קליטה. גם בדוח.
- **מסלול שנכנס מתחת לקרקע:** הדוגמה של הדוח (sim), לשונית המפה: החלק הזה מקווקו, ושורה בתחתית אומרת כמה ועד איזה עומק. לחיצה מובילה למקום העמוק ביותר. גם בדוח.
- **ציר זמן שמתחיל מחדש (הבקשה שלך):** לחיצה ימנית על קובץ, *ציר זמן…*, ובחירת עמודה. הקטעים שעולים מופיעים בתמונה; אפשר להשוות ביניהם, לקחת רק אחד, או לחבר ברצף. לסימון קטע משלך: גרירה על התמונה.
- קובץ נפתח ריק וקל, עם שורת הצעות אחת. אפשר לשנות מהקישור שמתחתיה, או בהגדרות > עבודה > כשקובץ נפתח.
- בהקלטה עם מסלול: "מפה ובדיקה מלאה". המפה עולה מיד, והתשובה מצטרפת אליה.
- לסמן קטע בין שני הסמנים ולבחור "איפה עוד זה נראה ככה?". "לשמור כבדיקה" מריץ את זה גם על הקובץ הבא.
- **התשובה על הקו:** לפתוח את examples/homework/step_measured.csv: המשפט מעל הגרף הריק, ולחיצה על "להראות על הסיגנל". גם בבדיקות, וגם בדוח.
- **"למה הן שונות?":** במעטפות ריצה > תוצאות, לסמן שני צירופים בטבלה וללחוץ "למה הן שונות?". האפליקציה מריצה שילובים שלהם ואומרת איזה קלט גרם להבדל, כמה, ואילו שתי ריצות מוכיחות.
- **מה בולט:** המשפט שמעל הקלטה מוצא כמעט כל תקלה ששתלנו, סופר כמה פעמים היא חזרה, ופותח בשינוי רמה שנשאר במקום "שום דבר לא בולט".
- **הדקה הראשונה:** לפתוח קובץ, להקליד נתיב ו-Enter; "להראות את התוצאה" בדוגמה פותח את הדוח עצמו, והעריכה בלחיצה אחת.
- **המפה במבט ראשון:** לפתוח הקלטה עם מסלול (למשל הדוגמה של הרחפן, לשונית 3D): הגובה נראה מיד, הרקע רגוע, והנוף בלחיצה על Map.
- **למה הסיגנל הזה קפץ כאן?** לסמן קפיצה בגרף ולשאול (בתפריט של הקו, או בלשונית חקירה): מה זז לפניה, יחד איתה ואחריה. מ-2027-01-02 הוא לא ממציא סדר: מה שזז באותה דגימה נאמר כ"יחד", ומה שאין לו התחלה ברורה נאמר כך. אפשר להצביע בכל מקום לאורך עלייה ארוכה. כשאי אפשר לדעת מה זז קודם (בערך ברבע מהשאלות על הדוגמאות), מוצגים שלושת הסיגנלים הקרובים, בלי סדר.
- **העולם מכללים:** מפה בתלת-ממד > Map > נוף: בתים, עצים וגשרים לפי כללים, בלי אינטרנט, בכל מקום בעולם. השורה מתחת למפה אומרת שהם אינם אמיתיים. **חשוב לנסות במחשב עם כרטיס מסך:** האם התנועה חלקה (כאן אין כזה, ולא נמדד).

## State
Session **3 of at most 12** (since 2027-01-01 16:12). Stage 1 (the vision) done; stage 2 (the engineering base) done; stage 4, round 1 (the flagships and the leap) in work; **stage 3 (the personas) has not begun** and comes before round 2.
Back to the start: branch `backup/v1.65.1-before-2.0` = tag v1.65.1 = 4afc42e8.
**The last commit wholly green: a3c285bfb** (`agent/no-answer` with main in it: run 53274428285, 21 of 21); main has the same code. Development, before -> now: a check while writing 13 minutes -> 16 - 50 s (`quick_check --fast`); the whole check 17 - 20 -> 10.5 - 11.7; the packages 23.3 -> 16.

## Next step: in this order
1. **The spread, screen B** (`LEAP.md`). Three trials of *who moved first*: 25 of 40 orders wrong, then 8 - 9 of 42, then **7 of 60 (limit 6): not passed** (`../reviews/2_0/spread_trial3.md`; the engine of the third is on main). So, as it was written before the questions were asked:
   (a) **In work, `agent/spread-bands` (Tal):** *moved before it* is said only of what came before 3 jumps of 3 or more; of one jump: *first seen 0.8 s before it*, with its band. With it one untrue reason (a hole in the recording is no *two samples*, `jump_here.py:218`).
   (b) Then the picture: rows by time with their bands, the other jumps behind in grey, **no stepping line, no headline of an order** (`agent/spread` e300a49b0 has a first drawing to take from). It replaces the why-card.
   For the engine, when somebody takes it up: the move pointed at is the one told (trial 3, question 53); a tick of next to nothing is no *most likely worth a look* (193, 194, 217); soft starts told late (ACCURACY, end). *Before* between two sharp changes had no false one in the third trial: it may be asked anew on new recordings.
   Each merges only after: a reading with no must-fix left, the whole check green on the branch, no test red twice without a cause, `python tools/layers.py gone` read.
2. (B is 1.)
3. **A, is it gone** (`LEAP.md`, `leap/1_gone.html`): after B. Stops at one false *gone* over planted pairs.
4. **The map: M1 - M5 and M7 are on main.** Left: at 900x600 the end of field_test's track is under the bottom line; the heading over a small map takes three rows; with three solutions or more the map orders the gaps by size, the run's line by doubt; the filter's own sigma as a band (misses: `../reviews/2_0/map_under_ground.md`, `map_gap_far.md`).
   Then **M6**, `agent/map-stands` (00f04938d, nobody on it): real buildings by one press, by the five conditions in `MAP_2_0.md`. Put after M3 - M5 by the manager (2027-01-01): it needs the internet and the owner's last word is *entirely offline*; M7 gave the look. Undo: take it up first.
5. **Or's opinion** at the end of round 1; then **stage 3**, the personas (`sv-personas` is written from the first real run), then round 2 (`sv-round`).
On the manager's list: the browser tests' part 10 of 12 takes 14 - 18 minutes, the others 7 (the forced bridge tests, some 100 s each of software drawing: they also made a timed test beside them fail, 53276982219; a smaller window alone does not do, other tiles are asked then: make them shorter, or a part of their own, then `layers.py times e2e`); the mend that was tried is under *failed*); a bridge of the landscape stays away when a live flight stops within 1 km of it, and a tile whose answer failed is not asked for again (both err to *none*; Adi, 2027-01-01); two starts of `run.py` at once with changed sources both build the UI and empty `frontend/dist` under each other (seen 2027-01-01 as test_run_port red in quick_check; green with a fresh build: build first, or give the build a lock); tiles blink on a slow live track past 3,000 samples (up to 2.6 of 39 an update); pictures a second of the full *Landscape* were not measured on a graphics card; white slits between the terrain's tiles and grass on high mountains (older than M7); the curtain blinks while the ground arrives (drawn, off, drawn); the wheel and a drag do nothing while the map's camera flies (1.2 s; read in Cesium, not tried); why-here for a SET of signals (the owner asked for a signal or a set); an event log with repeated entries (WHY_HERE.md); the offline map's fine heights and roads are in the package for Israel only: give any area the same by the same press as the buildings (`MAP_2_0.md`, M6); a signal changed on the screen is still measured against the good runs by its file: the screen should say so; a heading over north in a requirement that *follows* says "strays by 358 deg" (a mend was taken out: it let a fail pass; perhaps the checks file says that a signal is a heading); a new measure of the tests (`gh workflow run measure`; some 190 are not measured).
First thing in a new session: skill `sv-company`; `nproc`.

## The other branches
On main: everything else named `agent/*`, but: `agent/tests-2` (built, proven, did not pay: `TESTS_2_0.md`), `agent/e0-ci`, `agent/which-input`, `-2`, `agent/stands-out`, `-2` (replaced by later ones; nothing to take). `archive/readers-scripts-2.0`: the readers' scripts.
What is on main and its limits: flagship 2, *why are they different*: with a wide scatter it often says *how much they depend on each other is not known*; a program off 1 run in 20 is not covered. *What stands out*: 98 % of the planted faults, 83 % of a stranger's, nothing false in 104 quiet recordings; silent, and it says so, on signals that stroke.

## Decisions (what, why, how to undo)
- The docs site is published by a finished release or by hand (31724da). Not tried on GitHub: the first release will show it.
- Files open empty, light, with suggestions; nothing heavy before it is asked for (the owner). A person's own checks file is judged at once. Undo: revert the merges of agent/open-empty and -2.
- Runs at once: at most 256 a round. A step's onset, the alignment and the spectrum's peak changed: results with `align auto` that stood right at a limit can change (CHANGELOG says so).
- ACCURACY.md row 5 is judged on the peak that is said, not the drawn bin (on stands-out): changed after a miss, by the manager, because the row speaks of the window's correction. The drawn bin stays in the output with its 15 %.
- A new ability goes to main only after a whole check on its own branch (since 2026-12-31 11:00; before it main got 24 red tests at once).

- How we work (the owner left it to the manager, 2026-12-31): three lanes by what a mistake costs, flat, the reading before the whole check, the manager builds nothing big (sv-agents). Undo: revert that commit. Two short skills are still to be written: `sv-personas` at the start of stage 3, `sv-round` before round 2.

## What was tried and failed
- **The app's port held from the moment it is chosen** (on main for three hours on 2027-01-01, reverted; **back since 2027-01-02, mended**): a bare `socket.socket()` has protocol 0, and asyncio then leaves Nagle's wait on: every short answer came 42 ms late, and five races of the page and the tests showed (*a request never answered* was none of the server's). A change to how the app starts needs the whole check, and the start on Windows and macOS (`os-check`, test_run_port).
- Merging on a third try (2026-12-31, `agent/stands-out-3`): a browser test red twice and green then was taken for load; it was a fault of two requests at once, and it reached main for two hours. **Red twice on one branch stops the merge until there is a cause.**
- scipy.signal imported in the background after the start: red tests of areas nobody touched with it. Basemap in advance: 231 MB for everybody.
- The layers measured on GitHub: its core budget is 225 fixed seconds; make it about 7 % of the run's own, then `gh workflow run measure`.
- One cause behind the unstable tests: measured, there is none in the server.

## Unstable tests, not solved
test_plot_room the_plots_take_the_window[en-light] (once, 53132276767: the first curve at 212 px, limit 200; suspect: a row above the plots that comes and goes after an opening, so the plots jump before a person's eyes); test_owner_map nothing_covers (once); test_maps_names_pairs (the 3D map holds the page up to 18 s with software drawing: red again = look for another cause). Solved, watch GitHub: test_remote_runs wakes_up, test_sweeps_reach [he], test_sweeps_strip's reason.

## Measures
- mission_run.csv: 1.65.1 empty plot 10 s, all tabs 18.6 s; now, once asked, the map's tab 0.9 s, all 10 s. After an empty opening the server works 0.2 s (was 3 - 5), 2 M x 6 CSV about 1 s (was 17).
- Zoom in a 1 GB CSV: 487 -> 13 ms (95 %). The rest: `ACCURACY.md`, `ENG_2_0.md`.
- Reading before work: 105,000 -> about 4,500 words, the skills not counted.

## A question only the owner can answer
When two of his simulation runs differ: how many inputs usually differ, and is "another navigation model" a value the program reads or other code?
