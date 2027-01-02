# NEXT - the state of the 2.0 work

The orders: [`NEXT_PROMPT.md`](NEXT_PROMPT.md) (the owner's, with his additions of 2026-12-31 at its end). At most 80 lines here. **הועבר** from session 3 to session 4, 2027-01-02 (before: 2 to 3, 2027-01-01; 1 to 2, 2026-12-31).

## מה לנסות עכשיו
- **למה הסיגנל הזה קפץ כאן?** לחיצה ימנית על קפיצה בגרף (למשל Roll ב-heavy_payload.csv, בשנייה 38.4): תמונה במקום הגרפים, שורה לכל סיגנל והפס שבו הוא התחיל. על קפיצה אחת כתוב רק מה *נראה לראשונה* לפניה. Esc חוזר לגרפים. **תקלה ידועה:** סימון של קטע רחב (4 שניות ומעלה) נותן תשובה הפוכה; לשאול בלחיצה ימנית.
- **הפער הגדול ביותר, במבט ראשון על המפה:** mission_run.csv, "מפה ובדיקה מלאה": שורה בתחתית אומרת כמה הניווט התרחק ומתי, ולחיצה מובילה לשם. פס על המסלול מראה איפה לא הייתה קליטה. גם בדוח.
- **מסלול שנכנס מתחת לקרקע:** הדוגמה של הדוח (sim), לשונית המפה: החלק הזה מקווקו, ושורה אומרת כמה ועד איזה עומק.
- **המפה בלי הסתרות:** המסלול כולו בין החלוניות, תוויות לא זו על זו, והמפה לא זזה לבד אחרי נגיעה. *התאם הכול* (0) מסדר שוב.
- **"למה הן שונות?":** במעטפות ריצה > תוצאות, לסמן שני צירופים וללחוץ. האפליקציה מריצה שילובים ואומרת איזה קלט גרם להבדל.
- **התשובה על הקו:** examples/homework/step_measured.csv: המשפט מעל הגרף הריק, ו"להראות על הסיגנל".
- **ציר זמן שמתחיל מחדש; "איפה עוד זה נראה ככה?"; קובץ נפתח ריק וקל** (הגדרות > עבודה > כשקובץ נפתח).
- **העולם מכללים** (Map > נוף): **חשוב לנסות במחשב עם כרטיס מסך:** האם התנועה חלקה. כאן לא נמדד.

## State
Session **4 of at most 12** (the moment it begins). Stage 1 (the vision) done; stage 2 (the engineering base) done; stage 4, round 1 (the flagships and the leap) **done 2027-01-02**; **stage 3 (the personas) has not begun** and comes before round 2.
Back to the start: branch `backup/v1.65.1-before-2.0` = tag v1.65.1 = 4afc42e8.
**The last commit wholly green: a3c285bfb** (`agent/no-answer` with main in it: run 53274428285, 21 of 21); main has the same code. Development, before -> now: a check while writing 13 minutes -> 16 - 50 s (`quick_check --fast`); the whole check 17 - 20 -> 10.5 - 11.7; the packages 23.3 -> 16.

## Next step: in this order (Or's opinion at the end of round 1, adopted: [`../reviews/2_0/or_round1.md`](../reviews/2_0/or_round1.md))
1. **Four faults first, each with a test that fails today:** A. one jump gets two opposite answers by how widely it was marked (`jump_here.py`, the window `w`; on main; the engine: row 16 is scored again, seeds from 10,000,000). B. Story on mission_run.csv, *Takeoff*: a purple mark over 80 % of the map (the object `wp`).
   C. *Map and full check* on field_test.csv leaves the map for *Mission: coverage* (`found.ts:529`). D. *Highest: 363 m*, then 147: a height said before its ground arrived. And: after Esc from the picture of *why* the keyboard's focus is lost.
2. **Stage 3, the personas,** measured on main before new screens (no baseline exists); `sv-personas` is written from the first real run. Or's five are a first look, no substitute.
3. Round 2 (`sv-round` is written before it): **one answer to *what came first*** (today five places, three numbers for one gust), ***did it come again*** (the smaller, true form of LEAP's A: no order needed; `or_round1.md`), **one list of findings** for the strip, Checks, Story and the report, the map's first look quieter. What to remove: seven things there, each with who would miss it.
4. The engine of *why here*, when it is open for A: also the move pointed at is the one told (trial 3, question 53); a tick of next to nothing is no *most likely worth a look* (193, 194, 217); a command that steps twice, three copies (ACCURACY, end of row 16); soft starts told late.
   ***Before* of one jump stays out:** three trials, the last 7 of 60 wrong (limit 6; `spread_trial3.md`). It may be asked anew, on new recordings, for two sharp changes alone (none false there).
5. The map's rest: field_test at 900x600; three solutions (the map orders by size, the run's line by doubt); sigma as a band. Then **M6**, `agent/map-stands` (00f04938d, nobody on it): real buildings by one press; it needs the internet, so it waits (the owner: *entirely offline*).
Each merges only after: a reading with no must-fix left, the whole check green on the branch, no test red twice without a cause, `python tools/layers.py gone` read.
On the manager's list: plot commands chosen in Ctrl+K act on the plots hidden under the picture of *why*; the command line's short row leaves out the earlier move (`investigation.py` `_near`); the bridge tests are light since 2027-01-02 (322 s -> 50): make the twelve parts of the browser tests equal again (`layers.py times e2e`); a bridge of the landscape stays away when a live flight stops within 1 km of it, and a tile whose answer failed is not asked for again (both err to *none*; Adi, 2027-01-01); two starts of `run.py` at once with changed sources both build the UI and empty `frontend/dist` under each other (seen 2027-01-01 as test_run_port red in quick_check; green with a fresh build: build first, or give the build a lock); tiles blink on a slow live track past 3,000 samples (up to 2.6 of 39 an update); pictures a second of the full *Landscape* were not measured on a graphics card; white slits between the terrain's tiles and grass on high mountains (older than M7); the curtain blinks while the ground arrives (drawn, off, drawn); the wheel and a drag do nothing while the map's camera flies (1.2 s; read in Cesium, not tried); why-here for a SET of signals (the owner asked for a signal or a set); an event log with repeated entries (WHY_HERE.md); the offline map's fine heights and roads are in the package for Israel only: give any area the same by the same press as the buildings (`MAP_2_0.md`, M6); a signal changed on the screen is still measured against the good runs by its file: the screen should say so; a heading over north in a requirement that *follows* says "strays by 358 deg" (a mend was taken out: it let a fail pass; perhaps the checks file says that a signal is a heading); a new measure of the tests (`gh workflow run measure`; 455 are not measured: run 53285729987 on main, its log is to be read: `layers.py from-log`, skill sv-checks).
First thing in a new session: skill `sv-company`; `nproc`.

## The other branches
On main: everything else named `agent/*`, but: `agent/map-room` (an older copy of `-2`), `agent/map-gap-far`, `agent/why-times`, `agent/spread`, `agent/spread-2`, `-3`, `agent/spread-trial-2`, `-3` (all taken over by later ones on main), `agent/tests-2` (built, proven, did not pay: `TESTS_2_0.md`), `agent/e0-ci`, `agent/which-input`, `-2`, `agent/stands-out`, `-2` (replaced by later ones; nothing to take). `archive/readers-scripts-2.0`: the readers' scripts.
What is on main and its limits: flagship 2, *why are they different*: with a wide scatter it often says *how much they depend on each other is not known*; a program off 1 run in 20 is not covered. *What stands out*: 98 % of the planted faults, 83 % of a stranger's, nothing false in 104 quiet recordings; silent, and it says so, on signals that stroke.

## Decisions (what, why, how to undo)
- The docs site is published by a finished release or by hand (31724da). Not tried on GitHub: the first release will show it.
- Files open empty, light, with suggestions; nothing heavy before it is asked for (the owner). A person's own checks file is judged at once. Undo: revert the merges of agent/open-empty and -2.
- Runs at once: at most 256 a round. A step's onset, the alignment and the spectrum's peak changed: results with `align auto` that stood right at a limit can change (CHANGELOG says so).
- ACCURACY.md row 5 is judged on the peak that is said, not the drawn bin (on stands-out): changed after a miss, by the manager, because the row speaks of the window's correction. The drawn bin stays in the output with its 15 %.
- A new ability goes to main only after a whole check on its own branch (since 2026-12-31 11:00; before it main got 24 red tests at once).

- **For the owner to look at (2027-01-02):** *before* is claimed only after 3 jumps of 3, and needs two samples of the slower signal (it costs: one side at 1 - 4 Hz is almost never ordered). Undo: revert the merges of agent/spread-bands, agent/why-two-samples. Lone wild samples are said beside the largest gap, the judgement reads every sample.
- How we work (the owner left it to the manager, 2026-12-31): three lanes by what a mistake costs, flat, the reading before the whole check, the manager builds nothing big (sv-agents). Undo: revert that commit. Two short skills are still to be written: `sv-personas` at the start of stage 3, `sv-round` before round 2.

## What was tried and failed
- **The app's port held from the moment it is chosen** (on main for three hours on 2027-01-01, reverted; **back since 2027-01-02, mended**): a bare `socket.socket()` has protocol 0, and asyncio then leaves Nagle's wait on: every short answer came 42 ms late, and five races of the page and the tests showed (*a request never answered* was none of the server's). A change to how the app starts needs the whole check, and the start on Windows and macOS (`os-check`, test_run_port).
- Merging on a third try (2026-12-31, `agent/stands-out-3`): a browser test red twice and green then was taken for load; it was a fault of two requests at once, and it reached main for two hours. **Red twice on one branch stops the merge until there is a cause.**
- scipy.signal imported in the background after the start: red tests of areas nobody touched with it. Basemap in advance: 231 MB for everybody.
- The layers measured on GitHub: its core budget is 225 fixed seconds; make it about 7 % of the run's own, then `gh workflow run measure`.
- One cause behind the unstable tests: measured, there is none in the server.

## Unstable tests, not solved
test_plot_room the_plots_take_the_window[en-light] (once, 53132276767: the first curve at 212 px, limit 200; suspect: a row above the plots that comes and goes after an opening, so the plots jump before a person's eyes); test_owner_map nothing_covers (once); test_maps_names_pairs (the 3D map holds the page up to 18 s with software drawing: red again = look for another cause). test_why_here leaving_it (Esc, once, 53274088081: the plot did not come back to its place; 210 tries did not do it again; a failure now prints both places). Solved, watch GitHub: test_remote_runs wakes_up, test_sweeps_reach [he], test_sweeps_strip's reason.

## Measures
- mission_run.csv: 1.65.1 empty plot 10 s, all tabs 18.6 s; now, once asked, the map's tab 0.9 s, all 10 s. After an empty opening the server works 0.2 s (was 3 - 5), 2 M x 6 CSV about 1 s (was 17).
- Zoom in a 1 GB CSV: 487 -> 13 ms (95 %). The rest: `ACCURACY.md`, `ENG_2_0.md`.
- Reading before work: 105,000 -> about 4,500 words, the skills not counted.

## A question only the owner can answer
When two of his simulation runs differ: how many inputs usually differ, and is "another navigation model" a value the program reads or other code?
