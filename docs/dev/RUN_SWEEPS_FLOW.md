# Run file: Sweeps laid out anew (SF) - the owner's evening of 2026-12-23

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
3. **Run screen** (RN-2, being built, see below): 1 program, 2 command, 3 results; the round's bar with one primary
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
- RN-2 (the Run screen, item 3) is being built by an agent of the earlier session, which merges it to main when it is
  back: see the Log of `TASKS.md`. Do not start on `RunPanel`, `RunSettings`, `Folders`, `RoundsView`, `NextRunsView` before it is in.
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

## The plan (2026-12-23, after eight fresh agents) - WAITING FOR THE OWNER'S YES, no code before it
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
