# Run file: Sweeps laid out anew (SF) - the owner's evening of 2026-12-23

> Files named here that are no longer in the tree (finished briefs, sketches, reviews): `git show 087c21c:docs/dev/<path>`.

For the session that plans and builds it. The owner (Hebrew; answer him in Hebrew, short and plain) used 1.61 / 1.62 on
his own exe, got lost, and then talked the whole area through. This file is what he said, what was decided, what was
only proposed, and what was found. **First plan, with fresh agents, then show him the plan, then build.** No quick
1.62.1: one careful version ("whoever needs it will wait for tomorrow"). He tags; never change the version unasked.

Sketches (HTML, open in a browser; numbers are made up): `docs/dev/sketches/sweeps_1_columns_run.html`,
`sweeps_2_tables_runs_results.html`, `sweeps_3_rounds.html`. He called the first "almost"; he did not object to the others.

## Who it must serve
1. **A program run from the app** (his own: `Program.exe -o stat/round_1 -per 7 -perdata 3 azimuth 40
   ../model/config.xml:distance 1500 wind 0`, in a `bin` folder, Windows). He used to have two programs: one defined the
   envelope, one ran it. Now one app does both, and optimises too.
2. **Ready tables** - one, or several to choose between or merge; the columns are defined from the table; no run needed.
Both must be simple; the second is how the area began and must not become worse.

## His words, as needs
- Too much clutter in Run settings: "hard to find where I need to put each thing" (measured: 40 controls in a 376 px
  column, three quarters of the screen empty).
- After typing the command he did not see how it will look (it was the crash below).
- Columns one after another was slow, and the new row jumped away (done: CO-1).
- "Columns and run together, so that they are saved together - they usually come together. Maybe I am wrong. Think of a way
  a user can save a loading template of the run etc."
- "Once I define what to run, show a table (CSV) of the parameters about to run in the round, and maybe let the user edit it."
- The run before the results. Tables loaded alone: "maybe simply something separate".
- "Not several places of a parallel plot - it is too much." Sets and all runs in one place.
- The place of the data is NOT redundant with a ready table: there one looks at it as a parallel plot, classifies by
  the requirements or groups, and may then decide to change the table.
- Rounds: choose which to show, remove old ones, see which round a row belongs to; all rounds in one file with a
  round column.
- "If the program gets the permutation's number, the inputs in the table that comes back should be about the same."

## Decided with him
- The run comes before the results in the steps, also at the price of a different order for a ready table (he said yes;
  the later proposal below removes the price).
- The order of the pairs after `-perdata` does not matter to his program.
- Columns and run are two different things (his conclusion too): two screens, one saved set-up.

## Proposed, he did not object - confirm in the plan
1. **Tables are not a step:** a strip above the steps with the open tables; a drawer *Choose and merge* (what each has,
   what is common, *Work on this one*, *Merge into a new one*); opens by itself when several files are opened, unseen
   with one file. In a study that runs, the rounds join by themselves.
2. **One order for everybody:** 1 Columns and goal, 2 Run (with a ready table: "optional - there are results already",
   *Next* skips it), 3 Runs (look: ONE parallel plot, a line per set / per run, filters, groups, export; asked: is the
   name "Runs" right, or "Data"?), 4 Results (decide: the best set, the ranking, why the others fail, Pareto, Decide, the
   report). A set clicked in Results is shown in Runs. After a round the app opens Results.
3. **Run screen** (RN-2, built, on main): 1 program, 2 command, 3 results; the round's bar with one primary
   button; the table of the runs about to be sent, editable for this round only (the envelope does not change, the next
   rounds learn from it); under it the real command of the chosen row; the rest under *Advanced*.
4. **One saved set-up** (columns + goal + run in one file; on loading one ticks what to take) in place of three menus
   (*Load / save* of the columns, *My commands*, *Save the study as a template*). Everything saved before must open.
5. **Fill from a working command:** one real command line pasted -> the columns, the file of `distance`, the command with
   its placeholders, the program and results folders.
6. **Rounds table** above the plot: when, how chosen, runs, its best, counted or not, what changed in it ("+height",
   "goal changed"). For a merged table the same place lists its tables. Three different things, never mixed:
   *show / hide* (looking only), *do not count* (grey; not in the ranking, not in what the next round learns), *remove*
   (files moved aside into `old_...`, can be brought back; the numbers of the others stay; the app never deletes results).
   Several rounds at once, *only the last*, *count only this one*; colour by round.
   **Showing is not computing:** today the round filter changes the ranking too - that must stop.
7. **What the results are computed on:** every counted round, by the goal, the requirements and the limits of NOW (not
   the last round, not the goal of then). Said in one line on top of Results and in the report: "Computed on rounds 2, 3, 4
   (84 runs) - goal ... - round 1 not counted". The same set run in two rounds: equal results count once; different
   results - the newer round decides, and the screen says how many (Monte Carlo samples all count). *Check what happens today.*
8. **Limits:** *At least / At most* (outputs and parameters) apply to what already ran; *Values to run* and conditions on
   the inputs only say what will run next. A best set outside the envelope of now is marked, with *keep it in the
   ranking* (default) / *rank only sets inside the envelope*. Words that tell the two apart in the columns' table.
9. **Export the rounds as one file** (all / ticked; round, when, how chosen; CSV / Parquet; not counted ones flagged; failed
   ones optional) and *Open its folder* for the file that is already kept: `next/collected_<table>.csv` (verified: inputs,
   outputs, `run_id`, `round`). A file like it opened later shows its rounds.
10. **A returned row belongs to the run whose number it carries; its inputs only verify.** Today the inputs come first and the
    number only helps rows without inputs, so `per` right and azimuth 90.3 for 90 -> the row is dropped ("rows of no run 8").
    Proposed: equal or within 0.1 % -> taken, said once; more -> not counted, one question for the round with an example (sent
    90, came back 90.3): *accept* (kept with the study) / *reject*. The table keeps the value sent, the other in
    `<name>_returned` when it differs. Old files are why the inputs are checked at all (numbers start again after Start over).

## Found, to fix on the way (each was run, not guessed)
- A program that writes its inputs too: same name or `path:name` -> one column; another case (`Azimuth`) or another name (`az_deg`)
  -> two. Same but for case: one column. Another name with equal values in every run: ask once.
- An input added after round 1 and given its earlier value (`fill`): the joined file still has an empty cell there.
- An output defined that the program never writes: nothing is said.
- An input removed: the best is then computed over runs of different values of it. Warn before, and offer to fix it at one value.
- The range narrowed: the best stays a set outside it, nothing is said (item 8).
- The server's messages are English in the Hebrew screen.

## State of the code
- On main: SC-1 (a failed round follows the columns of now, *Start over* in sight and safe, `{{` completion, ready
  commands, *Take how another study runs*) and CO-1 (`column_order`, the table as a spreadsheet, paste, moving rows).
  **The cause of "list index out of range"** he met: values typed as a list (`10, 20, 40`) gave 1.62.0 no set to run
  (verified on the tag); fixed by CO-1 in `next_sets.Space`, and the preview says why when there is no run (SC-1).
- RN-2 (the Run screen, item 3) is on main too: three cards, *Advanced options*, the round's bar, the editable table of the
  runs, the real command of the row. The owner has not seen it in the app yet - ask him first. Open in it: where the
  suggested sets belong for someone with ready results (now a tab), and item 10 (matching a returned row by its number).
- Steps: `frontend/src/sweeps/flow.ts`, `FlowNav.tsx`; saved `view.step` / `view.center` of old files must still open.
  The parallel plot is drawn in three places: `RawStep.tsx` (Data), `SweepsArea.tsx` (sets / runs in Results), `Desk.tsx` (a chart).
  Rounds: `RoundFilter.tsx`, `rounds.ts`; matching: `launcher.match_rows`, `_by_index_column`; joining: `launcher.whole_table`.

## How to work
1. **Plan.** Fresh read-only agents, each with this file and the app running (Playwright, screenshots, en + he): (a) an engineer
   with an exe, from nothing to the third round; (b) an engineer with one table, and with three to choose from or merge;
   (c) an architect: what of today's screens goes where, nothing lost (a table: every control of today -> its new place),
   the saved files' compatibility, the order of work in small merges, the e2e files each step touches. Challenge the proposals above.
2. **Decide**, write the plan here (short), show him sketches and the open questions once, together. Wait for his yes.
3. **Build** in small merged steps, each green; agents in worktrees, no two on the same files.
4. **Walk his path** end to end in the app, with an exe-like program in a `bin` folder with an XML, and the ready-table path;
   then the guides (en + he), the guided cases, the whole suites, and only then a release if he asks.

## The plan (2026-12-23, after eight fresh agents) - APPROVED by the owner
Sketches, the changes to the proposals and the eight questions as he sees them: `docs/dev/sketches/sweeps_4_plan.html`.
The agents' reports: `docs/dev/reviews/sf/` (exe, tables, architect, architect_controls = every control -> its new place,
the saved files, merges with their files and tests; truth = the calculation's defects).

**Steps.** A program: 1 Columns and goal, 2 Run, 3 Data, 4 Results. A ready table: the same without Run (*Run more from the
app...* adds it), opens on Data. Steps are places, not a wizard; every round ends in Results, whose button is *Plan round N*.
One columns editor in every round. One parallel plot, in Data (*line per set / run*), with groups, filters, rounds, export.
Results decides: best, ranking, why others fail, Pareto, Decide, report.

**Against the proposals above.** 1: a strip of tables with *All together* (the merge), no drawer. 2: "Data", not "Runs". 3: edit sets,
no import now. 4: the study template is the one set-up, no new format. 5: known command shapes only, confirmed by the user;
the test run offers the outputs it wrote. 6: show and count, no remove. 7: first of all. 8: a mark only, no switch; a limit on an input
also filters the next runs. 9: the kept file plus `counted`, `state`, and *Open its folder*. 10: the number decides, no question
(0.1 % would ask about his own 90 -> 90.3); most rows far off -> count none and say so.

**For people (owner, 2026-12-23: "how would a human behave").** Three agents played people who see only the screen (`h1`, `h2`, `h3` in the
reports; tool: screenshots, mouse, keys). Scores today, next step / what to type / trust: 3-2-2, 2-1-1, 3-4-2. Rules for every screen, from their stops:
1. Values as people say them (`20 to 80`, `20-80`, `20 עד 80`, a list) are understood, or one short question is asked (which step?); never taken silently as one value.
2. Beside each field, while typing: what was understood (`9 values: 40, 45 ... 80`).
3. An error is at its field, in the page's language, with a button that fixes it.
4. What the button says is what runs: changed values and a changed command always reach the next run and a re-run; a small round 1 runs all of it.
5. No round is sent when it must fail: a fixed run number or output folder in the command (all runs would write one file: "126 sent, 1 back, 0 failed").
6. No star without "x of y runs came back" and how sure (the neighbours, the margin). Each set measured in one scenario only: the best per scenario, not "0 hold".
7. A word is explained where it is met. set -> צירוף (with its columns' names), envelope -> values to run, scenario -> "must hold in all"; *start grid* goes (asked: question 8).
The pasted line is answered by a table: what you wrote / what I understood / what changes each run, each row correctable. *Near the best* makes steps finer than the
values typed. A ready table's main button is a page for the boss.

**For an AI agent (`ai`).** An agent cannot do the whole path today. The command reader, the values reader, the set-up's parts, column and goal edits, the role guess and the checks
(`code` + arguments; the page translates) live in `svcore`; page, CLI and MCP call the same functions (this replaces the architect's `setupFile.ts` and `fromCommand.ts`).
New commands: `study-new`, `study-setup`, `study-try`, `study-preview`, `study-rounds`, `study-report`, `study-stop`, and `study-set --column / --goal / --condition`. Every step ships its command, its
JSON and its line in the skill. The parity table: `ai.md`.

**Order.** (1) The calculation and keeping the rounds, outside RN-2's files: Undo keeps rounds; **the page never saves over rounds run from outside** (CLI, an agent); one `counted_rows` for the loop,
Results and the report (newest counted round per set, scenario, seed; rows of no run never counted); failed / missing runs are fails; rows by number; `fill`; roles from one definition;
show is not count; a folder per study; `_source` as Option; roles by names and data together (a round table: from its study); the right table's name; the automatic report never says all is well when it found no parameter; `study-set --set` refuses unknown keys.
(2) The shared readers, checks and commands in `svcore`. (3) RN-2 in main, with rules 1 - 6. (4) Steps' order + one columns editor + one plot, a sorted table under it (large, risky; no release inside it).
(5) Start from a pasted command, one set-up. (6) Rounds table, *Computed on*, tables strip, the page for the boss, export. (7) **The people test again**: the same three tasks with
fresh agents that see only the screen - all finish with no dead end, 4 of 5 at least in every score; an agent does the path with the skill only; then guides en + he, cases, whole suites, and ten minutes of a real colleague.
The architect advised NOT to merge the two columns screens now; the exe engineer hit a dead end there in round 3. The plan
takes the engineer's side for a study that runs (its own editor in every round); a ready table keeps its screen's code, same words.

The tool of the people test is kept in `docs/dev/reviews/sf/people_test/` (its paths point to the scratchpad of the session that made it: change them first).

## The agreed rules (2026-12-23: the owner said yes to the plan and to all eight questions; all eight agents signed these) 
They win over anything above that says otherwise. Acceptance checks: `docs/dev/reviews/sf/acceptance.md`.

**A. One truth**
1. *Same set* = every value that was **sent** is equal, an input removed since included. Per set, scenario and seed, over the counted rounds, the newest **result** wins. A crash or a missing file never
   replaces a result ("failed again in round 3; round 1's result is used"). No result in any counted round -> the set does not hold: *failed*, or *not run* (stopped, never started). An empty goal in a finished run is a result and fails.
2. Runs that differ only in an input removed since are judged together by the worst case. So are several rows of one run, unless the study uses Monte Carlo: then the rows are samples, judged by its statistic and chance. Sets that differ in an input of now are never merged; the best, the ranking, the runs' table, the report
   name **every** input, added ones too.
3. In a study the study file is the one definition of columns, goal and limits. Every edit, Undo and Redo re-answers the open table. The star is the same on Run, Data, Results, the report, the CLI.
4. A finished round is ticked *in the plot* and *in the calculation* by itself; only the user unticks. *In the plot* changes no number. An uncounted round with a better set is said in Results, with *Count it*.
   Kept on the study (page and CLI), never inside `history`: `not_counted: [1]` and the choices of B7 and C1, each by its round. *Start over* clears them all; a round sent anew under the same number loses its own.
5. Everything on screen is of the open study. A new study says *no runs yet* everywhere.

**B. Returned rows**
1. Only files written since the round was sent. 2. If every row that has inputs exactly equals one run's inputs but the numbers point elsewhere: match by inputs, say so. 3. Otherwise the number decides; an input is *close* within 1 % of the value sent or
   2 % of that column's span over the study, the larger; text equal but for case. 4. Close: counted, the table keeps the value sent, the other in `<name>_returned`, one notice with the largest difference. 5. Far: kept in the file, not counted.
   6. A number without inputs: counted, "inputs not checked"; no number: exact inputs only. A row of no run is never counted.
7. More than half of the rows that carry a number and inputs are far: none of the round is counted, *not matched* (not failed), no star, one example, *Count by number* / *Leave out*. The choice is kept on the study, beside `not_counted`.

**C. Star and failures**
1. Runs of a counted round failed or did not come back: no star, no green. Amber: "7 of 8 runs did not come back. The best of those that did: ...", *Why?* and *Go on without them*. All back, or *Go on without them* pressed once for that
   round (kept on the study): the star returns and the count stays beside it. *Run until* never waits for this: a failed run is a fail, the loop goes on, the screen is amber at the end.
2. How sure: the neighbours and the margin beside the star.
3. A failed run is shown by its number and values, with the reason.
4. In a ready table where any set missed a scenario: the sentence "n of m Kp+Ki were not measured at every wind", and one row per wind (best, file, how many hold) with a star in each row. A set that missed a scenario is "measured at 1 of 3 winds", never
   a fail. A star over all only among sets measured in every scenario; if there are none, no such star. A tab of a table shows its name and
   count, a best only when all the sets ran in the same scenarios. Wind not used: "in every scenario" and "worst case" never appear; "wind was left out; the best was measured at wind 0" does. A ready table says "300 rows read, 0 without a result", not "came back".

**D. What runs**
1. What was typed wins: values changed since the last round -> the next round is *the values I typed*, and says "azimuth changed: 50 to 70". The number on the button shows what that means, with *near the best* one choice away. *Near the best* never leaves the typed range.
2. *Near the best* refines a **range** only; a typed list is never refined; whole numbers stay whole unless the user allows otherwise. New values are said before sending. Nothing left: say it, with *Type finer values*.
3. The table of runs has one tick per **set**; its scenarios go together; the button's number follows and is what is sent.
4. No round goes when all its runs would write one file, or its folder is fixed: the button is grey, the line names `-per 7`, a button fixes it.
5. The start screen: *Continue* waits for each open question ("does wind get chosen, or must it hold in all its values?"). Asked for every input that will vary, in the pasted line or in Columns. An input kept at one value is not asked; the moment it gets a second value the question appears in its row, and no round is sent until it is answered. The app never picks. Program not found: ask there which folder it is run from. *Open tables* is a button of equal size.
6. A test run, offered before the outputs are known, adds the outputs it wrote.

**E. Files and programs together**
1. A study's results folder and `next/` are marked with their study. Another study's folder, or files with no mark -> the next free name (`stat/study-2`), said. The app never empties files this study did not write and never preselects emptying. An old study has no mark: it knows its own folder by its recorded rounds, and keeps it.
2. A save never drops what another program wrote since the file was read: rounds are always kept; a setting changed on one side is kept; on both, the page asks. Outside changes appear by themselves. One runner per study across programs; the second is refused with the reason; a dead program's lock is released.
3. `study-set --set` checks the whole changed study against the schema first; unknown key, wrong type, a path into a list -> refused, file untouched, the right flag named. `study-loop` needs `--yes`.
4. Every ranking answer (page, CLI, MCP) carries the same `computed_on` and warning codes. A late server answer never overwrites newer typing; taking one is one Undo.
5. A `.svsweep` of before with `round == 3` gives its old answer, with a line saying so. A set-up keeps and lists the values last run; loading into a study with rounds first says which columns go.

**F. Words (he).** צירוף = only the chosen values, with the columns' names at first use ("צירוף Kp+Ki"); the scenario by its column ("3 רוחות"), or "מצב" for several. Roles: "בוחרים אותו", "חייב לעמוד בכל הערכים", "תוצאה". Neutral forms, no "הדבק". סט, ענף, מעטפת, רשת ההתחלה go.

**G. Order, step 4 in three merges:** one editor (a study's; it includes *More on the goal*, *New columns*, *Table tools*, marked *Results only* where the next rounds cannot use them; a ready table keeps its code) -> the steps' order -> the one plot.

**H. Finding it without asking (owner, 2026-12-23: "the most important is the human engineering").** Each of his questions has one answer in one place, in sight without opening a menu's sub-menu:
1. *What do I type, which command?* Start: paste a line that works -> what I wrote / understood / changes each run. No line at hand: *Build it with me* - the program, then the names; the line is written as they are filled, run 1 beside it.
2. *What can be saved?* One button *Save ▾* in the area, three lines that say what is in each: **The study** (everything, with the rounds; go on tomorrow) · **A template** (columns, goal, run; no results; start another study) · **Export** (files for others). It says when it was last saved.
3. *Where is the parallel plot?* Data, nowhere else. The best set is the thick line with the star in it; *Show in Data* from Results brings it forward.
4. *Where is the best?* The first line of Results, by itself at the end of every round; the same star, one line, on Run and Data, a click leads to Results.
5. *Can I export the next runs?* On Run, beside the table: *Export the runs* (CSV: run number, values, the full command), edit it in Excel, *Import*.
6. *Can I export the best?* On Results, beside the star: *Export ▾* - the best set, the best N (10), all that hold; CSV or Excel; each with its inputs, results, rounds, how many scenarios, and the command that runs it; *Copy the command of the best*. This changes "the only Export is in Data": Data exports what the plot shows, Results the best, Run the next runs - each exports what is in front of you.
The people test gets these six as questions: found in at most two looks, by all three.

**I. Help where one types; an example never takes the place of my work (owner, 2026-12-23).** Seen: with an unsaved study of one column, the Run screen has six *Try it* links; each opens an example *instead of* the study. It asks first, but says
"your study stays as last saved" also when it was never saved - then nothing stays.
1. Every field has its help in place: its example (rule S: never inside the field), and a "?" that opens beside it, without leaving the screen: what goes here in one sentence, one example **made of my own columns and program**, the common mistake, *Put it in* (one Undo).
2. The *Try it* links leave the Columns and Run screens. Examples are on the start screen and in Help only.
3. Opening an example, another study or a new one never loses the one in hand: it is kept as it is, unsaved edits included and also with no file yet, and one line stays in sight: *Back to my study*. No question is needed then.
4. Checks: half-built study without a file -> open an example, run it, *Back to my study*: every column, value and command is there, and after closing the app too. The people test: stopped at a field, the person finds what to write without leaving the screen.
Built with step 3 (help) - point 3 first, right after SF-1, because work is lost today.

**J. Pace (owner, 2026-12-23: "only the minimum of checks that is needed, and a thorough one at the end").** While building: the new test of the rule and the one or two files right beside the change; no e2e, no repeated runs, type checks once at the end. After a merge: build, type checks and the
merged areas' backend tests, once. The agents' opinions: at the design (done) and once on the finished app, by their acceptance checks - not after each fix. The end: whole backend, Vitest, whole e2e, the people test, the AI path. Work that shares no file runs at the same time.

**K. The final table follows the columns (owner, 2026-12-23: "the app writes the input too, so every change of the columns changes the final table").** One table of all rounds (`next/collected_<table>.csv`, its exports, Data, the report), whatever changed on the way:
1. Its columns are the columns of **now**, in the user's order: `round`, the run's number, `state`, the inputs, the outputs, then the inputs no longer varied, then what else the program wrote. The same after every round, so a script or an Excel sheet that reads it finds them by name and in place.
2. **Added** input: earlier rounds have the value the user gave (empty until he answers, and said). **Removed**: the column stays with what was run; later rounds have the value the program reported, else empty. **Renamed**: one column, the new name, every round. **Role, limits, values changed**: the table does not change. An output defined later: earlier rounds have it if their files do.
3. Inputs are the values the app **sent**; the program's own differ -> `<name>_returned` (B4).
4. Before the round, one line says what the change does to the table: "The table gets a column gain; rounds 1-2 have 0.8". Each round's own files stay as they were written, never rewritten.
5. Checks: add, remove, rename, reorder between rounds 1 to 4 -> one row per run, no column twice, no name of before, the best found in every round.

**L. One strip on top: what is computed (signed by all eight; owner, 2026-12-23: "maybe the area on top, where one chooses a table and merges, is also where he sees and chooses which rounds to keep"; rewritten by the agents' objections to the manager's first text, which put two actions on one chip).** The same on Data and Results; replaces the rounds table above the plot, the tables' strip and the *Computed on* line.
1. A study that runs: a chip per round (`Round 2 · 22 runs · best 10.7`); ready tables: a chip per table (`design_B · 12 hold`). With one round or one table there are no chips; the sentence (3), *Details* and *+ Table* stay.
2. **The strip decides one thing: what is computed.** The whole chip is one tick; it says *counted* / *not counted* in words too. *Only this* on a chip ticks it alone: plot, numbers and star follow. *Count all* (he: לחשב על כולם) shows only while something is unticked. The last ticked chip cannot be unticked.
3. The sentence: "Computed on rounds 2, 3 · 44 of 44 runs back. Round 1 is left out (8 of its 32 runs failed: why)." With failures in a counted round: "Computed on rounds 1, 2, 3 · 68 of 76 runs back, 8 failed: why". Back + failed + missing always add up to the number sent, over the counted rounds only. Ready tables: "Computed on design_A, design_B · 600 rows read". An unticked round with a better set is said here, with *Count it*.
4. **Looking is at the plot**, not here: *Show: what is counted / all / round 2 ...* in the plot's bar; it changes no number and says "only round 2 in the plot, the calculation did not change", with *Show all*. Absent on Results.
5. *Details ▾*, closed: when, how chosen, sent / back / failed, best, what changed; for tables: rows, columns only it has, how they are joined. Many: rule M.
6. A ready table added to a study: not counted until its columns are matched ("not counted: match columns"); then it counts as older than round 1, so a round's result wins over it (A1), and the sentence names it. Unticked tables are kept on the study by table id, beside `not_counted`, which holds only rounds; `study-rounds` and `computed_on` name both.

**M. Many rounds (the owner's idea, 2026-12-23: "like MATLAB's 1:1:5,9,10?"; signed by the agents with these texts).**
1. Up to 6 rounds: chips, as in L. From 7, in the same place, one line that never grows, already filled in: `Which rounds to compute on? [1-5, 9, 10] of 12   [All] [Last] [Last 5]   Details` with "for example 1-5, 9" under it (he: "אילו סבבים לחשב? למשל 1-5, 9"). "of 12" opens *Details* too.
2. The field always **shows** `1-5, 9, 10`, as the sentence does. It **takes** also `1:5`, `1:1:5`, `1:2:9`, `1 to 5`, `1 עד 5`, `all`, `not 3` / `all but 3` / `בלי 3` / `הכול חוץ מ-3`, also `1-9 not 3`. A bare `-3` is not taken; it asks: *All but round 3* / *Only the last 3*. No question about a step. While typing, beside it: "7 rounds, 154 runs".
3. Applied on Enter or on leaving the field, one Undo; empty or not understood: nothing changes and it says why; a round that is not there is said.
4. *Last* and *Last 5* choose once, from the rounds there are now. A new finished round is counted by itself (A4) and added to the field (`1-5, 9, 10, 13`).
5. *Details*: a tick per row, Shift+click for a range, the head's tick is all / none. Field and ticks are one state: nobody has to type. More than 6 tables: the same list with a search, no field.
6. The same words in the plot's *Show* and in the CLI: `study-rounds --count 1-5,9,10` means exactly these.
7. The sentence shortens itself: "Computed on 7 of 12 rounds (1-5, 9, 10)".

**N. A table from outside, in the middle of a study (owner, 2026-12-23: "will he have to open everything again?" - "this already existed in the app"; written from the agents' texts).** No. The study stays as it is and the file is never changed.
0. **Built on what is there, nothing twice:** *Add table*, *Merge* (rows one under the other / side by side on key columns, the source column, the runs both tables ran, take it out again: `/api/sweep/combine`, `/merge`, `/build`, `/unmerge`). They move from the left column to the strip; side by side on keys stays, under *Details*. New is only: in a study with rounds, the added table can be counted with them, and the checks below.
1. Ready tables only: no question; the table joins the strip as a chip (L). In a study with rounds, one card in place: "old_runs.csv · 120 rows":
   **Join** - "More results of the same thing. Only if it is the same program and version; not sure? only compare." Counted with the rounds as older than round 1; the next rounds learn from them.
   **Only compare** - "Something else." No tick (L2): it stands apart, *Compared with: design_B*, its best beside the study's only over the scenarios both have, otherwise a row per scenario; never in the star, never in what the next rounds learn.
   A small link: *Open separately* (this study waits). Nothing is marked at first and nothing is computed until one is pressed.
2. Columns are matched by name, case ignored. Different unit endings (`distance_km` / `distance_m`), inputs and results alike, always ask, even when the ranges fit: *convert x 1000* / *same unit* / *not the same column*; ranges that look like other units ask too. An input or scenario the file lacks: a value, or *I don't know* -> only compare. A goal or limit column it lacks: *Join* is grey and names it; *Only compare* says "limit on overshoot not checked", without a best when the goal is missing.
3. Before pressing: "120 rows join: 96 new combinations, 24 were run in the rounds too". Those run in both are compared: "miss differs in 20 of 24, by up to 12 %: another version, or other fixed settings?" - then *Only compare* is marked. None in common: "cannot check that it is the same program".
4. The chip says *joined* / *to compare*; its menu changes it or takes it out; each one Undo. The file changed or gone later: the study says so, its numbers never change silently.
5. The kept table and the exports have a `source` column. CLI: `study-add-table STUDY FILE --as join|compare --match a=b --value gain=0.8`; `--as` is required, an open question exits 2, changes nothing and lists the questions with their flags; `--dry-run` gives the line of 3.

**O. Double rows (owner, 2026-12-23: "there was also a choice of what to do with double rows").** There were two, both broken today: *Remove duplicate rows* does nothing while *Add source column* is on, which is the default (the file's name makes every row different; seen: 4 rows of 4 kept); "When both tables ran the same run: keep the added table's / keep this table's / keep both" is still in the server (`merge(prefer)`) and in the strings, but no control shows it any more.
1. Said by itself when tables meet, one line on the strip, in *Details* in full; nothing when there are none: "24 combinations are in both files: 15 with the same results, 9 with others". *The same combination* = the same chosen values **and** the same scenarios, also when a scenario is not used: different winds are never called double.
2. **The same results** in two files: counted once, always, and said; no question. Compared on the inputs and outputs both files have, leaving out the source, run numbers, dates and file names (a Monte Carlo sample with another seed is never a double); the fuller row stays, a column only one file has is kept.
3. **Other results**: one choice, *Keep both* (the default: judged as the goal says, by the worst unless it says otherwise) / *Keep design_A's* / *Keep design_B's*; three tables: *Keep both* or the order of the tables. One Undo; the files do not change. (No *newest file's*: a mailed or copied file carries another date.)
4. While the tables are compared (the source is an option, C4 / L) both are there, each under its own table: only the sentence, no choice.
5. **Inside one file every row counts**, and it is said: "5 rows appear twice in design_A: counted as repeats"; *Count equal rows once* is a choice. Repeats are samples (Monte Carlo, a repeated measurement): when a combination repeats inside one file, nothing of it is dropped when files meet either. The same before joining side by side on keys: a repeated key is said, never silently cut to its last row.
6. In a study, a round's result wins over a joined table (N, A1); this choice is then only among joined tables.
Signed by Yael, tables, truth and the architect, with their texts.

**P. Nothing vanishes (owner, 2026-12-23).** `docs/dev/reviews/sf/architect_controls.md` is the list; `docs/dev/reviews/sf/vanished.py [before] [after]` prints every string the screens used before and no longer use. Run at each merge of a screen; every line is a rename, a decision written here, or a mistake to fix. Checked 2026-12-23, `173a75a` -> the start screen: 42, all renames but one: **"What a results table looks like"** (the sample table) - back beside *Open tables* as its "?". Missing from the architect's list: the double-rows checkbox's fault, *keep new / old / both*. At the end the list is walked row by row in the built app (step 7).

**Q. A place for each thing the plan had not named (the architect's second pass, `reviews/sf/nothing_lost.md`; the manager's decisions, same capabilities as today).**
| What | Its place |
|---|---|
| *Count by number*, *Leave out*, *Go on without them*, *not counted* | on the page before any release: the round's card on Run, the strip on Data and Results |
| Filters that also cut the calculation (*keep runs where*, scenario values left out, values fixed by hand, single runs left out) | named in the strip's sentence, each with a × |
| *Take a table out again* (no control reaches it today) | the chip's menu (N4) |
| Suggested runs of a ready table (six kinds, budget, export), ticked sets to run again, *only the missing* | whole, behind *Run more from the app...*; under the ranking: "3 ticked: *Export the runs* / *Run them*" |
| The maps, with the marks of suggested runs | Results > Charts |
| Rows that are recordings: tick, *Open recordings*; a set's recordings | the sorted table under the plot, and the open set; only when a column names recordings |
| A whole table as CSV, Excel, Parquet, HTML with the plot | Data's *Export ▾*: all four |
| Keep / Exclude and *back*, groups and their operations | move with the plot, whole |
| A table with no parameter yet | the one plot and its table draw it, as Data does today |
| Split by, design choices compared, journal, goals compared | Results, folded, as today |
| Best against runs; an older round's *Merge now*, *Re-run failed*, log | *Details* of the strip, per round |
| Several systems together | Results > *Together*, as today; systems are never chips |
| Read again, follow the file | File ▾; the table's *Start over* is renamed *Reset this table's settings* |
| *From recordings* | in *+ Table* |
| Old doors to set-ups (*My commands*, *Load / save*, *Template ▾*) | go only when *From a template* reads all their files; *Columns as CSV* stays in *Save ▾* |
| Leave out one run by hand; settings that exist only in the file (tolerance, converter, wait for a file) | no control today either: old files still work; the guide names them |

**R. The round is in the folder already, and what the command says is where the app looks (owner, 2026-12-23: "the code does not know which round it is, so maybe `-o {{results_dir}}\round{{round}}`").** `{{results_dir}}` is the whole folder with its round (`stat/round_1`); his line, natural, wrote to `stat/round_1/round1` and every run was "missing" (run).
1. The app reads the results from the folder the command really names: `{{results_dir}}` and what follows it, `/` or `\\` (`{{results_dir}}\round{{round}}`, `{{results_dir}}/run_{{run_index}}`). When the folder has no round of its own and the command adds one, that is the round's folder; when both have it, it works as written, and one quiet line offers *Take the second round out*.
2. It is said where one meets it: beside `{{results_dir}}` in the `{{` list, in its "?" and in the pasted line's table: "the results folder of this round, the round is in it already: stat/round_1, then stat/round_2".
3. The Results line always shows the folder that will really be read.

**S. The example does not disappear (owner, trying it, 2026-12-23: "the moment one starts to type even something small it all disappears ... and it cannot be copied"; with the texts of Dana, Noam, Yael and exe).** This was the manager's mistake in rule I1 (a grey example *in* the empty field).
1. No example inside a field. It stands under the field that has the cursor, small, in words a person says, since the field reads them: "for example: 20 to 100 step 20, or 20, 40, 60" (he: "למשל: 20 עד 100 בקפיצות של 20, או 20, 40, 60"; Noam: `20:20:100` told me nothing; the short form is in the "?"), and stays while typing, until the cursor leaves. The start screen's pasted line, the one field there, has it always. Elsewhere the "?" holds it.
2. Its text can be selected. One button at a time: *Put it in* while the field is empty, *Copy* once something is typed. Pressing it does not take the cursor away.
3. In a table it floats under the cell: no row moves, no next cell is covered while one types down a column with Enter. What was understood stands beside it, not instead of it.
4. The example is made of my own columns and program where possible (field_help).
5. Limits (at least / at most, the target) get no example: a suggested number looks like a recommendation. They show the column's range, "1.9 to 26", when it is known.
6. Inside a field stay only words of what goes there when it has no label ("a new column's name", "search").
7. Every field of Sweeps (36 places) now; the other 93 of the app after it, by the same component.

**T. Results follow the way he really concludes (owner, 2026-12-23, in his own words, translated: the most important need of all).** "At the end I try to describe what the run was: the parameters, the scenarios, what I checked, the constraints and what I tried to find. Then: did I manage to find a few good sets, is it robust or singular on a single value. Does a
working assumption that changes hurt significantly - then another is better. Sometimes there is a parameter one hesitates about in general: is it worth it at all, because for other reasons, not of performance, a certain value is preferred; but if together with the other parameters it gives a good enough result, then maybe it is worth it. And at the end a decision is made. Sometimes the same run is
run again with a recording along the simulation itself, to show and illustrate what happens in it." The mocks he approved: `sketches/results/` (the editor's; approved 2026-12-23: "yes, build by the sketches, but let the agents agree too").
The page asks and answers these, in this order, the first answer biggest, each one line until opened (DRAFT, the agents are asked):
| His question | The page | Exists today |
|---|---|---|
| What did I check, and look for? | one closed line: "2 inputs, 2 winds, miss at most 30, smallest miss: 12 of 209 tried"; opened: the values, the scenarios, the limits, the rounds | all of it, in four places |
| Did I find a few good ones? | the best, and up to two others that are good **and different** (not its neighbours) | ranking; "different" is new |
| Solid, or standing on one value? | for each: solid / at the edge / a single point, by what its neighbours gave, or "its neighbours were not run" + *Run them* | `sure.py`, `conclude.py` |
| An assumption turns out otherwise? | the assumption that hurts most, how much, and which of the good ones suffers less | `transfer.py` (TR9), buried in *Decide* |
| A value I prefer for other reasons? | "Keep gain at 1: the best then is ..., it costs 0.8 (8 %), still within the limit" | `transfer.py` (TR21 options), buried in *Decide* |
| The decision | *I choose this one* + one sentence why; it heads the page for the boss and the study says it six weeks later | new, one field |
| Show what happens in it | *Run it again with a recording*: the same command with what makes the program record (kept in the set-up), opened in Recordings | recordings of a set open today; the run is new |
Nothing is asked that was not declared: no assumption or hesitation marked -> no line, only a quiet *What if ...?* that lets one pick a column.

**T1. Run it again with a recording (owner, 2026-12-23: "it varies a lot; today only by the xml file, but I can add a variable to the run, `xml:record 1`").**
1. One field in the set-up (Run > Advanced; asked at the first press of *Run it again with a recording*): what makes the program record. Two forms: a variable like the others, with its file (`record` = `1` in `../model/config.xml`: sent among the pairs, so `{{param_count}}` counts it), or words added to the command (`-record`).
   It is no column: never in Columns, in the count of runs, in the table of all rounds, in what a set is.
2. **One, or a chosen few (owner, 2026-12-23: "choose a collection of runs that I want with a recording, run only them and keep their recordings").** Tick combinations in the ranking or in Data's table -> "3 ticked: *Run them with a recording* · *Run them* · *Export the runs*"; which scenarios: the worst of each (default), all, or chosen; the number is on the button ("Run 3 with a recording"). Never a whole round by mistake: above 20 it asks.
   Each run gets a folder of its own (`stat/<study>/recorded_1/run_3`), never in a round's, so its files are known to be its own whatever their names are.
3. **Nothing opens by itself (owner: "maybe it is better by hand": files are large).** After it a short list stays with the study: combination, scenario, result, its files with their sizes, *Open*; tick several -> *Open together*. Files of the kinds the app opens come first. None found in the run's folder: "the program wrote no recording here" with *Choose the file* / *Choose the folder* by hand, and what was chosen is offered for the others by the same pattern.
   **Where the recordings are is written down (owner, 2026-12-23: "there must be a reference to where the recordings are, so that they know where to look").** Beside *what makes it record*: *The recording is written to* - by default the run's own folder; else a folder and a name with the run's number, as in the command: `../logs/flight_{{run_index}}.bin`. The mechanism is
   the one that is there (`question.recordings`: folder + pattern, `find_recordings`), kept on the study and in the template. After the first run it says what it found: "flight_3.bin, 84 MB"; found nothing -> *Choose the file*, and the pattern is made from it. Each recorded run keeps its file in the study, relative to it, and in a `recording` column of the exported table, so a colleague or a script finds it too.
4. The result is compared with the first run of the same combination: "miss 9.8, as before", or "miss 11.2, it was 9.8: the program does not repeat itself, or it changed".
5. It opens in Recordings under the combination's name; *Back to the study* is in sight. The recordings stay in the list when the study is opened again; one that was deleted says so.

**T2. The editor's second mocks (`sketches/results/v2/`: results, cases, pictures, boss, columns, run; `#he,dark,<state>`) and what they add to rule T (his texts; the agents are asked).**
1. The lines are the picture's switch: *If payload is 120?*, *Keep gain at 1?* draw their evidence in the one picture; pressing again returns. *All N* and *Recordings* open in the same place.
2. *Different* = in separate areas: no path of single steps between them on which every set holds. One area: "66 hold around it", no second. No limit, or no steps: nothing is said.
3. Always the count: "solid: 6 of 6 beside it hold", "on a single value: 0 of 5"; some not run: "3 of 5 were run".
4. A preferred value is answered with the best **solid** set that has it; none -> that is said.
5. One black button by state: runs missing: none; may be luck: *Run it and those beside it again*; nothing holds: *Run between them*; else *Choose one…*; after it *Run it again with a recording*. Rows ticked: the black one moves to their bar.
6. The app never writes the why; the field starts empty.
7. What was checked is one closed line above the star, and holds the rounds (L) while all are counted and back; it opens by itself when one is not counted, failed or missing.
8. A grey star means only "may be luck". Nothing holds, or runs missing: an open circle, no star.
9. One picture, by the number of goals: one: the goal along the input that moves the best most; two: one against the other; three or more: a line per goal, left is better; 20,000 sets: the same with density, lone sets as dots.
10. A column says in *What it is*: "assumed 100, may turn out otherwise" (working assumption), "you choose it, rather 1" (new optional field). Several assumptions: the worst one, "2 more" inside it.
11. The budget (controls / words without table rows, 1440x900): Columns 18 / 160, Run 16 / 110, Data 14 / 130, Results 12 / 120 (+2 / +20 after a decision); one black button; the answer is the largest text. A test holds it, and that every moved control is reached in two presses; *More* has at most 12 lines.

**T3. What the agents changed in the mocks (they win over T, T2 and the pictures; all seven who answered read the page right in 5 seconds).**
1. **What a value was judged on is always said**: "miss 11.6, the worst of 2 winds, with payload 100. Over the limit if payload is 120." (he: "miss הוא 11.6 ברוח הגרועה, בהנחה ש-payload הוא 100"). "Worst case" alone is never said while an assumption has other values.
2. "Solid" with its number: "solid: all 6 one step away hold, the worst of them gives 18". Inputs with no steps: never "solid"; "the 5 nearest: 4 hold", dots with no line.
3. No "dip" and "needle". Title of the picture: "★ stays good when azimuth is a little off; 2 is good only at 120" (he: "★ טוב גם בערכים הסמוכים; 2 טוב רק בנקודה אחת").
4. The line has one meaning always: only this input moves, the others as in that combination. Labelled at its end: "★, only azimuth changes", "2, only azimuth changes"; broken where a run is missing. Never "the best at each value".
5. The list: "1 solid place, 1 on a single value" - not "2 good places". "Separate" = no path of steps that hold joins them; combinations between not run: "not known whether they join".
6. An assumption's line never steers to a place that stands on one value: "2 gives 14.3, but nothing beside it holds".
7. **Beside the black *Choose one…*, a visible white *Look closer around ★ (12 runs)*** (opens Run on near the best) - in a study that runs. Going on and stopping are both in sight.
8. **A ready table has no button that runs**: black is *Choose one…*, after it *Page for the boss*. Combinations measured in one scenario only: C4's table (a row per wind) in the place of the big star, points coloured by wind; the tables' chips (L) in sight with two or more tables.
9. **Columns must look changeable**: *What it is*, *Values to run*, *Good when* always have a field's thin frame; an empty *Good when* of a result says "+ limit or goal" (he: "+ גבול או מטרה").
10. The same conclusion for an agent: `study-show`, `study-rank`, `sweep` (CLI, MCP) carry `conclusion` {state: ok / luck / none_holds / missing, best, places[] {inputs, goal, beside {hold, run, all, worst}, solid}, assumptions[], preferred[] {column, value, goal, holds, solid}, next, chosen {set, why}}: the page's own function. `study-choose SET --why "..."` (empty why is said); `study-record SETS --yes` answers recordings[] {file, size, same}.
11. *Choose one…* takes any row of *All N*, or the best shown by a line (gain 1), not only ★ and 2. The heading is then the chosen one; when new results beat it, that is said.
12. The ways that must stay: Results' *More*: Compare (goals, split by, design choices), Charts, Decide, Together, the journal. Columns' *More*: Table tools, New columns, Monte Carlo, linked, conditions, From a template; a row's menu: file, move, remove, scenario values that count. Data's *More*: groups, Keep / Exclude, colour, columns, *+ Table*. **Nothing moves out of sight before its new way works.**
13. Order: the conclusion (server, CLI) · Results' head and list · picture, assumption and preference lines · *More* · Columns · Run · Data · the page for the boss · recordings · the budget test.
Signed by all eight with these texts (2026-12-23).

**U. A night's campaign (the night operator's review, `reviews/sf/night.md`: an interrupted night could not be continued; everybody before had tested with runs of 0.03 s).**
1. A round whose runner is gone (killed, power cut, disk full) is *stopped*, not running, the moment the study is opened or asked about, page and CLI: "The app was closed in round 2: 212 of 600 came back. Go on with the missing 388?" One press runs exactly those. Never a star "every combination was run" over runs that never ran; a round skipped is never silent.
2. Closing the app while a round runs asks: *Keep running* (the window may close, the round goes on and ends properly) / *Stop, go on later* / *Cancel*. A running round keeps the app's process alive in browser mode too.
3. While a round runs the PC does not go to sleep (Windows, macOS, Linux where possible; the screen may); a sleep that came anyway is survived and said.
4. Time: before pressing, from the test run or earlier rounds: "600 runs, 7 at a time: about 57 hours"; while it runs one line: "212 of 600 done, 7 running, about 31 h left (Sunday 14:00)". Waiting is not running. No estimate without a basis.
5. The best so far while it runs, on Run and Results, said as such ("212 of 600 so far"), with no green star.
6. A bad start does not waste the night: the first 5 failures with the same reason in a row, and nothing good yet -> the round pauses, says it, *Go on anyway* / *Stop*; left alone, it stays paused and says so in the morning. Not when the program worked in earlier rounds and all that failed shares one value that never worked (Kd = 18): that is the value, the rest of the round goes on. A run over 5 times the median is marked (a time limit is offered), not killed.
7. Logs of a run are kept to their first and last part (2 MB); disk full is said in words.

**V. A round that is not whole (owner, 2026-12-23: "some runs failed, or scenarios are missing: offer to complete the round, complete it in the next one, or only when the user asks?"; with the texts of truth, exe, Dana and Noam).** Seen before it: a failed run is said and there is no star; a scenario value added after round 1 (wind 10) was NOT said: the star stayed on two winds of three with no warning.
1. Three cases. **Never ran** (stopped, app closed): the next press runs exactly those, by itself (rule U). **Failed**: offered, never by itself. **Never sent** (a scenario value added later): said, and offered ticked.
2. When the round ends, one line, two buttons: "4 of 24 failed: no licence. [Run the 4 again] [Go on without them]". When every run at one value failed and no other did, that is said first: "All 4 runs at azimuth 180 failed: out of range. [Leave azimuth 180 out from now on] [Run the 4 again]".
3. In the next round one line with a tick above the table: "+ 4 runs that complete round 2": for never sent only, ticked (failed runs have the button of 2); the number on the button counts them.
4. Never sent is completed in the order of the results so far, first ten, then on *Complete 3 more*. **A star only when no combination still missing a scenario is better on what it did run**; until then an open circle: "best of the 10 checked on all winds". Not judged by the worst case (mean, p90 ...): that rule proves nothing, so the count is said: "10 of 60 were completed".
5. Failed twice for the same reason: not offered in the next round; the line is the program's own reason and the combinations: "Failed twice: no licence". **The app never says the values are at fault.** *Run them again* stays in *Details*; a changed command or program: offered again.
6. *Run until a stop condition*, where nobody is there to press (the night operator): failed runs are tried once more at the round's end, never twice. The same reason on different values (licence, disk) is said as a cause outside the values.

**W. No two screens say different things (people test, round 2: `reviews/sf/people_test/round2/findings.md`, 26 rows; trust got 2-3 of 5).**
1. ★ is always and only the best; ✓ *chosen* is a mark of its own, wherever a combination is shown. The headline after choosing is the chosen one, with ★ in a line under it when they differ.
2. Every sentence about the decision (what changes it, why trust it, the picture) is about the chosen one, with its own numbers; the server says it or it is not said.
3. A count has one definition on all screens: "holds" = where it was measured (C4), with "in all its scenarios" said when not.
4. *Around ★* means around ★. An action that cannot do what its words say, says so instead of doing something else.
5. What a column carries (file, unit, limits, values) survives every change of its role.
6. A page for the boss is one page.
7. (round 3) A sentence about a combination comes from the server, about that combination. A page never builds one from a count over several.
8. (round 3) "Holds" is decided by one function; choosing, exporting, the file, the report and the CLI ask it.
9. (signatures) The state of the answer and the headline's words are decided by the server once (`head`): the page, the picture's title, the page for the boss, the report and `study-show` print it.
10. (signatures) A table is a study's only when a study of it is found; `round` / `run_id` columns alone make its rounds tickable, they do not make its rule strict.
