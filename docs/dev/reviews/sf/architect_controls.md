# Every control of today's Sweeps area -> its new place

Read from the code at `173a75a` (`frontend/src/components/sweeps/`, unless a path is given). `File.tsx:line`. Files RN-2 is rebuilding (Run settings, Folders, Rounds, Next runs) are judged by the place a control needs, not by today's layout; their lines will move.

**New places:** **Strip** = open tables above the steps, **Drawer** = *Choose and merge*. **1** Columns and goal. **2** Run. **3** Data (the document's "Runs"). **4** Results. **File** = File ▾ in the top row. **Adv** = *Advanced* in 2.
**Verdicts:** same = kept, only its page may move. move / merge / drop as said. **DUP n** = duplicate set n, listed at the end.

## Top row, Ctrl+K, start page

| Today | Control | New place | Verdict, why |
|---|---|---|---|
| `../../sweeps/fileMenu.ts:132` | New study… | File | same |
| `fileMenu.ts:133,134,136,137` | Open a table / a folder / from a folder of recordings / a study | File | same; also Ctrl+K `SweepsArea.tsx:106-110` |
| `fileMenu.ts:151` | Save study | File | same |
| `fileMenu.ts:143` | Save the study as a template… | File: *Save set-up…* | merge, DUP 1 |
| `fileMenu.ts:153` | Save template (a table's) | File: *Save set-up…* | merge, DUP 1 |
| `fileMenu.ts:159` | Templates… (dialog) | File: *Load set-up…* | merge, DUP 1 |
| `fileMenu.ts:141` | Report… | File | same; DUP 2 |
| `fileMenu.ts:161` | Export answer | inside *Export…* | merge, DUP 3 |
| `fileMenu.ts:163` | Export… | File | same: the one place that exports several things |
| `fileMenu.ts:167,168` | Read again / Follow the file | File | same |
| `fileMenu.ts:174,175` | Clear charts and groups / the goal | File ▸ Clear | same |
| `fileMenu.ts:180` | Start over (the TABLE's settings) | File ▸ Clear, renamed *Reset this table's settings* | rename: two different things are called Start over, DUP 4 |
| `fileMenu.ts:183,185` | Close the study file / Clear all | File ▸ Clear | same |
| `SweepsArea.tsx:247,248` | Undo / Redo | top row | same. **Must not take a round away** (report, finding 1) |
| `SweepsTables` pills | table: show, × close | Strip | move, DUP 5 |
| `SweepsWorkName` | study name with the unsaved dot, saves | top row | same |
| `SweepsArea.tsx:106-128` | the same commands in Ctrl+K, and the 4 steps | Ctrl+K | same, new step order |
| `sweeps/keys.ts` | 1-4 steps, PgUp / PgDn tabs, Space zoom, Ctrl+Enter main button | same | 1-4 follow the new order |
| `SweepsArea.tsx:355,359,362` | Continue the last work / Open a saved study | start page | same |
| `SweepsArea.tsx:367` | Open a file or a folder | start page | same; several files -> Drawer opens by itself |
| `SweepsArea.tsx:371,374` | Examples ▾, sample table | start page | same |
| `SweepsArea.tsx:392` | Start from nothing | start page | same |
| `SweepsArea.tsx:395` | From a template ▾ | start page: *From a saved set-up ▾* | merge, DUP 1 |
| `CaseChecklist.tsx:141,157,163,171` | guided cases chooser | start page | same |
| `SweepsArea.tsx:401` | Back | start page | same |
| `CaseChecklist.tsx:100,102,113,116` | a case's steps: fold, close, do it, see the program | above the page | same; texts follow the new names |
| `CaseChecklist.tsx:187` | Try it links | same | same |

## Steps bar, banners, empty pages

| Today | Control | New place | Verdict, why |
|---|---|---|---|
| `FlowNav.tsx:99` | 4 steps | 1 Columns and goal · 2 Run · 3 Data · 4 Results | reorder; saved values stay |
| `FlowNav.tsx:92` | hide / show the side | same | same |
| `StepNav.tsx` | Back / Next | foot of the side | same; with a ready table *Next* from 1 goes to 3 |
| `SweepsArea.tsx:451,452` | file changed: Refresh / Follow | banner in 3 and 4 | same |
| `SweepsArea.tsx:456,457` | a template fits: Apply / × | banner: a saved set-up fits | merge, DUP 1 |
| `SweepsArea.tsx:461` | choose parameters -> Columns | banner in 4 | same |
| `SweepsArea.tsx:229` | Open all rounds (`sw-open-whole`) | drop: with rounds the joined table is simply what 3 shows | drop |
| `SweepsArea.tsx:231-233` | empty page: to Columns / Next runs / Data | empty 3 and 4: one button, to 2 | merge |

## Data today -> Strip, Drawer and 3

| Today | Control | New place | Verdict, why |
|---|---|---|---|
| `Navigator.tsx:58` | Set up n/3 | drop | the step's own status line says it |
| `Navigator.tsx:64` | About (the demo) | File ▸ Help of the demo | move |
| `Navigator.tsx:104,112` | table: show / close | Strip | DUP 5 |
| `Navigator.tsx:110,137` | export a table's data | Drawer row ⋯ | move, DUP 3 |
| `Navigator.tsx:130,132,139` | a study's parts: tick to merge / work on it / remove | Drawer | move |
| `Navigator.tsx:156` | the study file's tables, rounds, "new" | rounds table in 3 (rounds); Drawer (systems) | move, DUP 6 |
| `Navigator.tsx:178,190` | Undo in the notice after a close | same | same |
| `Navigator.tsx:207,208` | Add table / from recordings | Drawer; + on the Strip | move |
| `RawStep.tsx:61-85` | merge: how, keys, add a source column and its name, no duplicates, preview, make it | Drawer | move whole; *Merge all with a source column* preset |
| `RawStep.tsx:99,100` | Table / Parallel plot tabs | 3: the plot with the table under it | drop the tabs |
| `RawStep.tsx:163,165` | pages of rows | 3, table of the runs | same |
| `RawStep.tsx` header sort | sort | 3 | same |
| `RoundFilter.tsx:20` (in RawTable, RawPlot, ResultsSide) | Round: All ▾ | ticks in the rounds table | DUP 7; becomes a brush, not a row filter |
| `RawStep.tsx:169` | go to the picked run | 3 | same |
| `RawStep.tsx:174` + ColumnPicker | empty columns, columns shown | 3 | same |
| `RawStep.tsx:177,179,184,192` | tick rows, open their recordings, untick | 3, table of the runs (when rows are recordings) | same |
| `RawStep.tsx:277` | Colour by round | colour menu of 3 | merge |
| `RawStep.tsx:281,318-320` | clear filters, zoom | 3's plot bar | DUP 8 |
| `RawStep.tsx:294` | forget the picked run | 3 | same |

## Columns and goal

A ready table and a study have a screen each today (`RolesStep` / `PlanColumns`). Kept as two; the headings and words are made the same (report, *Not now*).

| Today | Control | New place | Verdict, why |
|---|---|---|---|
| `RolesStep.tsx:265` | Reset to the guessed roles | 1 | same |
| `RolesStep.tsx:267-271` | Template ▾ save / load a file | *Set-up ▾* | DUP 1 |
| `ColumnCells.tsx:13` + `RolesStep.tsx:296` | role, kind of identifier | 1 | same |
| `RolesStep.tsx:255` | Values to run (when a study is open) | 1 | same; heading *Values to run (next rounds)* |
| `ColumnCells.tsx:26,40,50`, `GoalCells.tsx` | at least / at most, optimize, weight | 1 | same; heading *Limits (runs that ran)* |
| `BulkBar.tsx:32-41` | the same for several columns | 1 | same |
| `RolesStep.tsx:53-141` | scenarios: split by, values kept, search, all / none, range | 1 side | same |
| `RolesStep.tsx:156-166`, `DerivedEditor.tsx:120-188` | new columns | 1 side | same; the axis menu's formula (`AxisMenu.tsx:85`) opens the same editor |
| `RolesStep.tsx:182` | set the unused to nothing | 1 | same |
| `OptionsEditor.tsx:59-117` | design choices | 1 side, folded | same |
| `MonteCarloSection.tsx:44-106` | Monte Carlo: on, samples, seeds, mode, adaptive | 1 side, folded | same (it is part of what a set means) |
| `GoalsStep.tsx:99-105` | goals: switch, delete, copy, empty | 1 | same; Results only switches |
| `GoalsStep.tsx:62,79` | judge by / Monte Carlo statistic | 1, More on the goal | same |
| `GoalsStep.tsx:129-149`, `ConditionRow.tsx:25-76` | name, and / or, conditions in some scenarios, delete | 1, More on the goal | same |
| `RobustEditor.tsx:41-51` | robust to | 1, More on the goal | same |
| `GoalsStep.tsx:183,189,193` | rescale, rank by, show Pareto | 1; *show Pareto* a link to 4 | same |
| `GoalsStep.tsx:220` | what blocks: move the limit | 4, *Why the others fail* | move: it is an answer. A link stays in 1 |
| `GoalsStep.tsx:279` | goals compared | 1 | same |
| `TableTools.tsx:64-71` | transforms, of several, any formula | merge into New columns | merge: a second door to the same editor |
| `TableTools.tsx:76,77` | drop unused / bring back | 1, Table tools | same |
| `TableTools.tsx:80` | keep runs where | 1, Table tools | same. An old `round == k` shows here and in the "Computed on" line |
| `TableTools.tsx:87-94` | shown name, unit | 1, Table tools | same |
| `TableTools.tsx:99-110` | fix one value | 1, Table tools | same |
| `ColumnSearch.tsx:32` | find a column | 1 | same |
| `PlanColumns.tsx:179,228` | add a column, the empty last row | 1 | DUP (same act); keep the row, drop the button |
| `PlanColumns.tsx:180` | Paste header… | 1 | same; *Fill from a command* sits beside it |
| `ColumnsFile.tsx:37-55` | Load / save ▾: load, save, keep, use, delete | *Set-up ▾* | DUP 1; *columns as CSV* stays in it |
| `PlanColumns.tsx:183`, `CommandPreview.tsx:101,103` | File column, same file for all | 1 | same |
| `PlanColumns.tsx:185` | the study's name | 1 | DUP 9 with StudyPanel |
| `PlanColumns.tsx:207-224` | name, values, move, remove | 1 | same (CO-1) |
| `PlanColumns.tsx:247` | to Next runs | foot: Next | drop the second button |
| `PlanColumns.tsx:263` | rescale | 1 | same |
| `PlanColumns.tsx:275-291` | judge, other conditions, expression, min / max | 1, More on the goal | same |
| `PlanColumns.tsx:315-324` | linked parameters | 1 side, folded | same |
| `PlanColumns.tsx:333` | conditions on the inputs | 1 side, folded | same; said to be for the next runs |

## Run (RN-2)

| Today | Control | New place | Verdict, why |
|---|---|---|---|
| `RunSettings.tsx:213` | this PC / wrapper / farm | Adv | move: PC is the default |
| `RunSettings.tsx:220` | copy the wrapper | Adv | same |
| `Folders.tsx:60,62` | program folder, browse | 2, block 1 | same |
| `Folders.tsx:68-79` | where the results are, subfolder, folder, files | 2, block 3 | same |
| `Folders.tsx:93` | empty before a round: ask / always / never | 2, block 3 | same. Never taken from a loaded set-up |
| `Folders.tsx:53` | copy the study's path | 2, block 3 | same |
| `CommandField.tsx:43`, `CommandTools.tsx:117` | the command, `{{` list, Insert ▾ | 2, block 2 | same; DUP (list and menu), keep both |
| `CommandTools.tsx:37,115` | ready commands, Start from ▾ | 2, block 2, with *Fill from a command* | merge |
| `CommandTools.tsx:103` | how another study runs | *Load set-up…* on that study, tick *Run* | DUP 1 |
| `CommandTools.tsx:104-107,118` | My commands: save / use / delete | *Set-up ▾* | DUP 1 |
| `CommandPreview.tsx:52` | choose run 1 / 2 / 8 | the chosen row of the runs table | merge (RN-2) |
| `CommandPreview.tsx:58,59` | try this one run, copy | round bar / under the row | same |
| `CommandPreview.tsx:64,67` | what each `{{…}}` becomes | Adv | same |
| `RunSettings.tsx:34-41` | one / many at a time, how many | round bar shows it, set in Adv | move |
| `RunSettings.tsx:44-52` | time limit, retries, then continue / stop | Adv | same |
| `RunSettings.tsx:57-62` | own folder per run, keep / delete | Adv | same |
| `RunSettings.tsx:78-87` | start by number: flag, file, format | Adv | same |
| `RunSettings.tsx:125-143` | round limit, returns, failed files, poll, cancel | Adv, only with wrapper / farm (limit always) | same |
| `RunSettings.tsx:163` | path full / relative | Adv | same |
| `RunSettings.tsx:183-189` | merge by app / file / command | Adv | same |
| `RunPanel.tsx:121` | make a study of this table | 2's first screen for a ready table | same |
| `RunPanel.tsx:146` | Run settings open / close | drop | the page is the settings |
| `RunPanel.tsx:83,240-244,319` | links: values, command, goal missing | 2 | same, one line for all |
| `RunPanel.tsx:289-307` | which runs: grid / first / spread / where / all, how many | round bar *Takes ▾* | same |
| `NextChoice.tsx:39` | how the next round is chosen (5) | the same *Takes ▾* | merge with the line above |
| `NextChoice.tsx:44,47,32,58,61` | how many, genetic numbers, optimizer command, snap | Adv, shown for their choice | same |
| `NextChoice.tsx:120-135` | another envelope by hand | drop from the screen once the runs table is editable | DUP 10; `next.manual` in old files still runs |
| `NextChoice.tsx:155-174` | branches: stop / start, rule | Adv, only with design choices | same |
| `ScenarioChoice.tsx:61-77` | scenarios: all / sample / chosen, draws | *Takes ▾* | same |
| `LoopSection.tsx:40` | Run round N | round bar, the only primary button | same |
| `LoopSection.tsx:42`, `NextChoice.tsx:75-80` | Run until, Stop when (6) | round bar, folded | same |
| `LoopSection.tsx:36,37` | Stop after this round / now | round bar while running | same |
| `RunPanel.tsx:165` | Start over… (the rounds) | ⋯ of the rounds table | move, DUP 4 |
| `RunPanel.tsx:209,213` | write the files only / send them later | Adv | same: only for people who run by hand |
| `RunPanel.tsx:333-336` | the demo's buttons | the demo's own page | same |
| `MidStudyNotes.tsx:30-42` | target of another goal, value for an added input, one value of a removed input | 2, above the bar | same; the removed input also asked at the moment of removal |
| `RoundsView.tsx:33` | tabs Rounds / this round's runs / map | rounds -> 3; runs -> 2's runs table (state column); map -> 4 *Effect* | split |
| `RoundsView.tsx:104` | open a round's runs | tick in the rounds table | merge, DUP 7 |
| `RoundsView.tsx:164,166,178` | re-run the failed, merge now, log | ⋯ of a round; log on the run's row in 2 | move |
| `ConvergenceChart.tsx` | best against runs | under the rounds table, folded | move |
| `BestRun.tsx:86,87` | best card: show in Results, report | drop | DUP 11: Results opens after a round |

### Next runs of a ready table (no study file)

| Today | Control | New place | Verdict |
|---|---|---|---|
| `NextRunsView.tsx:139-169` | parameters to explore, budget, 6 kinds, shares, split, Suggest | *Takes ▾ › near the best*, its choices folded | merge, DUP 10 |
| `NextRunsView.tsx:86-91,203` | export the list, copy | 2, *Export* of the runs table | merge |
| `NextRunsView.tsx:194,204,208` | stale, run these N, every column | 2's runs table | merge |
| `RerunList.tsx:28-53`, `SetsTable.tsx:137`, `SetDetail.tsx:104` | ticked sets to run again, export, clear | tick stays in 4 and 3; they become rows of 2's runs table | merge |
| `MapView.tsx:35-135` | map: axes, rest, colour, add, remove | 4, *Effect* | move |

## Results today -> 3 (look) and 4 (decide)

| Today | Control | New place | Verdict, why |
|---|---|---|---|
| `ResultsSide.tsx:24,28` | goal chooser, change… | 4 | same |
| `ResultsSide.tsx:38`, `SetDetail.tsx:62` | run the missing scenarios | 4 | same |
| `ResultsSide.tsx:51,54` | what is filtered ×, bring back the excluded | 3 | same |
| `GroupsPanel.tsx:62-184` | groups: all of it | 3 side | same |
| `JournalFold.tsx:14-54` | journal | 4, folded (it feeds the report) | same |
| `OptionsTree.tsx:39-83` | design choices, compared | 4 | same |
| `BestSet.tsx:118-121` | open it, run near it, export its runs, report | 4 | same; DUP 2, 3 |
| `BestSet.tsx:40` | more samples | 4 | same |
| `BestSet.tsx:82,83` | what blocks it / what it would take | 4 | same page now |
| `SplitBar.tsx:31-57` | split: value, compare, make groups | 4 | same |
| `CenterTabs.tsx:21` | Parameter sets / All runs | 3: *One line per: set · run* | move, one plot |
| `CenterTabs.tsx:21` | Charts, Decide | 4 tabs *Ranking · Charts · Decide* | same |
| `CenterTabs.tsx:45,46` | this table / systems together | 4, only with 2 or more systems | same |
| `PlotToolbar.tsx:48-76,97-116` | columns, fit, colour, clear, Keep, Exclude, back, export ▾, axes taken off | 3 | same |
| `ParallelPlot.tsx:446,485`, `AxisMenu.tsx:43-85` | axis: drag, scale, values, ranges, colour, reverse, hide, formula | 3 | same |
| `SweepsArea.tsx:637` | working assumption × | 4 | same |
| `SetsTable.tsx:99,108,113` | show, outputs per set as, best first | 4 | same |
| `SetsTable.tsx:116-120` + picker | pages, columns, export ▾ | 4 | same, DUP 3 |
| `SetDetail.tsx:52-140` | an open set: close, open a run, recordings and where they are | 4 (and from a line in 3) | same |
| `Desk.tsx:118-256,542` | charts: add, kind, columns, per row, report, export, big, remove, broken limits | 4 › Charts | same, untouched |
| `StyleMenu.tsx:29-53`, `ContourPane.tsx:38-47`, `ShapePane.tsx:61-112`, `ScatterView.tsx:254-262` | chart settings | 4 › Charts | same |
| `AcrossView.tsx:207-364,944-953` | Decide: all of it | 4 › Decide | same; `225-242` and `253-270` are the same four controls written twice: one component |
| `ExportDialog.tsx:96-107` | what, which format | File › Export… | same |
| `TemplatesDialog.tsx:56-84` | list, save, import, export, delete, apply | *Load set-up* dialog | DUP 1 |

## Several systems together

| Today | Control | New place | Verdict |
|---|---|---|---|
| `StudyPanel.tsx:101` | study name | drop | DUP 9 |
| `StudyPanel.tsx:107-168` | tables, paths, goal, limits, roles, drop, params file, add, remove | 4 › Together › *Set up the systems* | same, not redesigned now |
| `StudyPanel.tsx:181-193` | shared: tolerance, range, conditions, combine | same place | same |
| `StudyPanel.tsx:197-214` | command, where, workers, mode, results, batch | drop -> link to 2 | DUP 12: the same fields as Run settings |
| `StudyPanel.tsx:251`, `SpaceView.tsx:48-51` | export the ranking, map | same place | same |
| `DemoView.tsx:100,104` | how inputs go, copy the demo | the demo's page | same |

## Duplicates today

| # | What | Where today | One place |
|---|---|---|---|
| 1 | Saved set-ups | 7 doors: `fileMenu.ts:143,153,159`, `RolesStep.tsx:267`, `ColumnsFile.tsx:55`, `CommandTools.tsx:103,118` (+ start page, banner) | *Set-up ▾* (load, save), the same in 1, 2 and File |
| 2 | Report button | File, BestSet, BestRun, Decide | File; best card; Decide |
| 3 | Export | 9: File x2, plot, sets table, group, best set, dialog, tables list, run list | File › Export…; plus ▾ on the plot, the table and a group |
| 4 | *Start over* | `fileMenu.ts:180` (settings) and `RunPanel.tsx:165` (rounds) | two names |
| 5 | List of tables | pills and Navigator | Strip |
| 6 | List of rounds | Navigator, RoundsView, RoundFilter | rounds table in 3 |
| 7 | Choose a round | RoundFilter in 3 places, *Open its runs* | ticks in the rounds table |
| 8 | Parallel plot | Data, Results sets, Results runs (+ a chart kind) | 3 (the chart kind stays: it goes into reports) |
| 9 | Study name | PlanColumns, StudyPanel | 1 |
| 10 | Say which sets run next | NextChoice, HandEnvelope, TakeFromEnvelope, Suggested runs, re-run list | *Takes ▾* + the runs table |
| 11 | Best card | BestRun, BestSet | 4 |
| 12 | How to run | StudyPanel, RunSettings | 2 |

**Dropped with nothing in its place:** Navigator's *Set up n/3*, *Open all rounds*, the button *Add column* (the empty row does it), the second *to Next runs*, *Run settings Edit / Close*. Everything else above has a place.

---

# Appendix A. Saved files

`~` = `~/.signalviewer`. Unknown keys of a study are kept on load and save (*seen*: a file with an unknown key at the top and `counted:false` in a round came back with both), so an older version opens a newer file and only ignores what it does not know.

| File | Holds today | Change | How an old one opens |
|---|---|---|---|
| Study `.svstudy.json` (`study.schema.json`, `svcore/study.py`) | columns, goal, run, rounds, each table's `.svsweep` in `workspace` | one optional field: `history[].counted` (boolean, missing = true). Schema gets it, version stays 1 | as today; every round counts |
| Table `.svsweep` (`sweeps/studyState.ts:188`) | path, roles, question, view, tables | one optional field: `question.roundsOut: number[]` (a table opened alone with a `round` column). In a study's table it is derived from `history[].counted`, not saved twice | as today |
| ... `question.rowFilter = "round == 3"` | what the Round box wrote | nothing writes it any more | still applied; shown in Table tools and in the line *Computed on: round 3 only · count all*. Not converted: it was the answer the person saved |
| ... `view.step`, `view.center` (`sweeps/view.ts` `normStep`, `normCenter`) | raw / roles / results; lines / charts / next / across | **none.** Only `flow.ts` maps them to the new steps: raw = Data, roles = Columns, results = Results, results+next = Run. Data's own sets / runs switch is `view.mode`, already saved | every old value has a page |
| ... Data's plot (`rawViews`) | not saved | drop it when a table has parameters: `view.axes`, `filters`, `colorBy` serve | nothing to open |
| Study template `~/study_templates/*.svstudy.json` (`study_templates.py`) | a study without `history, workspace, view, demo` + `template{name, saved, files}` | **this is the one set-up.** (1) also listed when it has no `launcher` (`_entry` hides it today); (2) an optional `template.has: ["columns","goal","run"]`; (3) can be taken into the open study, part by part | as today, all parts ticked |
| Columns `~/column_templates/*.csv` (`columnsFile.ts`) | columns, values, limits, optimize, more lines | none; no longer written there, *Save columns as CSV…* stays for Excel | in the same list, tagged *columns and goal* |
| Command `~/command_templates/*.json` (`commandPresets.ts`) | part of `launcher` | none; no longer written | in the same list, tagged *run* |
| Table template `~/sweep_templates/*.json` | roles, question, view of a table | none. **Not** folded into the set-up: it holds chart layout and groups a study has no place for | in the same list, tagged *a table's view*; still offered on opening |
| Autosave (`state.ts:712`) | open tables + the study file's path | none | as today |
| Session of Recordings | nothing of Sweeps | none | - |

**Parts of the set-up, by key.** Columns: `tables[].roles, rename, drop, fill, only, assume`, `shared`, `search`, `options`, `column_order`, `start.scenarios / ranges`, `monte_carlo`. Goal: `tables[].constraints, objective, aggregate`. Run: `launcher`, `next`, `start.grid / pick`. Monte Carlo's statistic goes with the goal. Never taken by *Load*: `launcher.results.clean` (deleting files must be switched on by hand; the command template already does this), an absolute results folder, `next.manual`, `next.branches` stops, `history`.

**Loading** is one `editStudy`, so one Undo. The pure parts exist: `withColumns` + `readColumns(columnsText(study))` for columns and goal, `applyCommandTemplate(runOfStudy)` for run.

# Appendix B. Build order

Rule: no two open branches share a file, except `sweeps/i18n.ts` and `i18n/he/sweeps.ts` (1,100 lines each, every step adds keys: each branch adds a block of its own at the end; conflicts are mechanical).

| # | Merge | Files | Size | Risk | Needs | Tests touched |
|---|---|---|---|---|---|---|
| 0 | **RN-2** in main | RunPanel, RunSettings, Folders, RoundsView, NextRunsView | - | - | - | its own |
| 1 | Undo never takes a round away | `sweeps/studyStore.ts` (undoSetup, redoSetup: keep the present `history`) | S | low | - | Vitest oneUndo; e2e start_clean |
| 2 | One answer from all rounds: newer round wins, `counted`, `roundsOut`; rounds in number order | `svcore/sweeps_common.py` (load_tables, answer_table), `svcore/sweep/evaluate.py` (prepare), `svcore/study.py`, `run_pool.py`, `routes/sweep.py`, schema, `studyState.ts` (wireQuestion) | M | **high: changes numbers** | - | test_sweeps_common, test_sweep, test_loop, test_loop_strategies, test_mid_study, test_montecarlo, test_run_pool, test_study_contract, test_sweeps_next |
| 3 | Show is not count: the Round box is a brush | RoundFilter, RawStep, `studyStore.ts` (showStudyTable) | S | low | 1 (same file) | e2e workspace, big_table; Vitest selection |
| 4 | Results that come back: number first, inputs verify; case-only names; `fill` in the joined file; output never written | `svcore/launcher.py`, `routes/sweeps_farm.py` | M | medium | check RN-2 did not touch it | test_launcher_results, _run_number, _by_number, _montecarlo, test_mid_study |
| 5 | One set-up, without a screen: list, parts, take | `svcore/study_templates.py`, its route, new `sweeps/setupFile.ts` | M | low | - | test_study_files, test_command_templates, test_columns_file; Vitest new |
| 6 | A command read into columns, without a screen | new `sweeps/fromCommand.ts` | S | low | - | Vitest new |
| 7 | Steps in the new order, new names | `flow.ts`, `goFlow.ts`, `keys.ts`, FlowNav, StepNav, SweepsArea, `cases.ts`, `demoGuide.ts` | M | medium: wide, shallow | 0 | keep `data-flow` / `data-step` values and most of the 20 e2e files that use them stay; flow, workspace, sweep_cases, study_loop, study_demo, reach; Vitest flow |
| 8 | **One plot**: sets and runs in Data; Results without a plot | SweepsArea, RawStep, CenterTabs, ResultsSide, PlotToolbar, SetsTable, `view.ts`, `model.ts` | **L** | **high** | 3, 7 | e2e needle, perf_budget, big_table, flow, groups, options, charts, data_columns, montecarlo, decision, study_envelope, study_loop, report_mixed, small_windows |
| 9 | *Set-up ▾* on screen | ColumnsFile, CommandTools, `fileMenu.ts`, TemplatesDialog, RolesStep, PlanColumns | M | low | 0, 5 | columns_file, run_settings, start_clean, study_loop |
| 10 | *Fill from a command* on screen | PlanColumns, CommandTools | S | medium: many shapes of command | 6, 9 | columns_table, run_settings |
| 11 | Rounds table above the plot; export and open folder | new RoundsTable, RoundsView, ExportDialog | M | low | 2, 8 | workspace, study_loop, study_envelope |
| 12 | *Computed on* line; best outside the values marked | BestSet, ResultsSide, `reportparts_sweep.py` | S | low | 2, 8 | flow, decision, study_envelope; test_report_sweep_part |
| 13 | Strip and Drawer | Navigator, MergeBox out of RawStep, SweepsTables | M | medium | 8 | data_columns, flow, workspace, big_table, scenarios, sweep_cases |
| 14 | Systems together: its second *how to run* off | StudyPanel | S | low | 0 | study_common, study_loop |
| 15 | Guides en + he, guided cases, tour, pictures; whole e2e | docs, `cases.ts`, `demoGuide.ts` | M | low | all | all |

**At the same time:** 1→3, 2, 4, 5, 6 can start **now**, before RN-2 (2 and 3 both touch store files, not the same one). After RN-2: 7→8 in one worktree, 9→10 in another, 14 in a third. After 8: 11, 12, 13 together (13 owns RawStep and Navigator, 11 RoundsView, 12 BestSet).
**After every row the app can be released.** The one awkward point is between 7 and 8: Data is after Run but still has its own plot. Do not release between them.

**Sooner?** Cut from the end: 13 (Navigator still works), 14, 10 with 6, then 11's export. The least that answers what he asked: 0, 1, 2, 3, 7, 9, 11 (with today's plots), 15.
