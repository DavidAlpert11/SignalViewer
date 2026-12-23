# Nothing lost: the second pass

Branch `sfi` at `3d5dce2`. Method: every field of every request in `app/routes/sweep*.py` against `sweeps/api.ts`, `studyApi.ts` and their callers; every string no component uses; every study key no screen names; every row of `architect_controls.md` against rules A - P. *Read* unless marked *run*. My first list walked the screens only, so it could not see what had already lost its control.

## 1. Gone already, before we began (the server or store still does it, nothing on the page reaches it)

| What | Where it still lives | Proposal |
|---|---|---|
| *When both tables ran the same run*: keep the added / this / both | `io.merge(prefer)`, `state.merge`, strings `swWhenBoth`, `swPrefer*`; called only to reopen old `.svsweep` files | rule O |
| *Take {n} out of this study* (un-merge a table) | `/api/sweep/unmerge`, `state.unmerge`, `swUnmerge`: no caller. Rule N0 calls it "there" and to be moved; **there is no control to move** | build it, N4's *Take out* |
| *Remove duplicate rows* | on screen, does nothing with *Add source column* on, the default (*run*: 4 rows of 4; 3 without the source) | rule O |
| Leaving out a single run (`question.exclude`) | the engine, the journal and *Keep all* (the way back) still know it; no control sets it. An old file can hold it | keep the way back; do not rebuild, *keep runs where* does it |
| The study's own one-file HTML report | `/api/sweeps/study/report`, `studyApi.report`: no caller | the page for the boss should call it, or drop it with `study-report` |
| Tolerance of returned inputs, result converter, JSON keys, wait until a file settles, a "done" file, seconds between queue checks | `launcher.results.match_tol / converter / json_keys`, `status.settle_s / done_glob`, `poll.every_s`: file only | stay file-only, name them in the guide. Rule B3 must say what an existing `match_tol` means now |
| Seed and size of the map of shapes | `/clusters` `seed`, `som` | leave |

## 2. In danger in the plan (exists today, no rule A - P names its new place)

| # | What | Today | Danger | Rule to add |
|---|---|---|---|---|
| 1 | *Count by number* / *Leave out* (B7) and *Go on without them* (C1) | server and store ready (`/launcher/unmatched`; `setByNumber`, `setLeftOut`, `setGoneOnWithout`, `setNotCounted`), **no button calls them** | a round of far rows is counted by nobody and cannot be freed: a dead end | must be on the page before SF is released |
| 2 | Other things that change what is computed: *keep runs where*, scenario values left out, values fixed by hand, single runs left out | Table tools, Columns side, Results side | L3 says "Computed on rounds 2, 3" while a filter also cuts it: an untrue sentence | L3: "... and what else is left out: *runs where crashed == 0*, *wind 10*", each with × |
| 3 | Side by side on keys keeps only the **last** row of a repeated key, silently | `io.combine` (*run*: a table of 3 rows, one gone, no word) | rows lost | O5 applies before a join too, and says it |
| 4 | Suggested runs of a ready table: six kinds, parameters to explore, budget, shares; export of that list | `NextRunsView`, a table with no study | the Run step is hidden for a ready table; *near the best* covers one kind of six | keep it whole behind *Run more from the app...*, or the owner drops it by name |
| 5 | Ticked sets to run again, *only the missing*, export | tick in the ranking, `RerunList` | its list lives on the same hidden page | a line under the ranking: "3 ticked: *Export the runs* / *Run them*" |
| 6 | The maps (parameter against parameter) | `MapsView` on Next runs | page goes; a map is also a chart kind, the marks of suggested runs are not | Results > Charts; marks go with row 4 |
| 7 | Rows that are recordings: tick, open them in Recordings; a set's recordings and their folder | `RawStep`, `SetDetail` | the raw table becomes "a sorted table under the plot" | name it: ticks and *Open recordings* stay when a column names recordings |
| 8 | A whole table as Parquet or as an interactive HTML plot | `tableExport.ts`, beside each table in the left column | H5 / H6 say "CSV or Excel" and the left column goes | Data's *Export ▾* keeps all four |
| 9 | Keep / Exclude steps, *back*, groups and their operations | Results' plot and side | "groups, filters" only is named; the plot moves | step 4c: the toolbar and the side move whole |
| 10 | Table and plot with **no parameter yet** | `RawStep` | the plot that stays needs an answer | one plot must draw rows with no roles |
| 11 | Split by a condition, its comparison; design choices compared; journal; goals compared | Results side | no place named after the split of Data and Results | Results, folded, as today |
| 12 | Best against runs (convergence) | rounds page | the rounds page dissolves into the strip | in *Details* of L |
| 13 | *Merge now*, *Re-run failed*, a run's log | `RunTable` (moved well) | an **older** round has none: they act on the last one sent | say so, or put them in *Details* per round |
| 14 | Several systems together: tables, common names, weights | `StudyPanel` | no rule names it; "tables" in L are ready tables, not systems | L: "a study of several systems keeps *Together* in Results; its systems are not chips" |
| 15 | Read again / follow the file; reset this table's settings | File ▾ | none named; `Start over` still means two things | File ▾ stays; rename the second |
| 16 | *From recordings* (a folder summed into a table) | left column | the column goes | in *+ Table* |
| 17 | *My commands ▾*, *Load / save ▾* (columns CSV), *Template ▾* | still there beside the new *From a template* | not lost, but four doors for one thing | remove only after *From a template* reads all of them, and *Columns as CSV* stays in *Save ▾* |

## 3. Dropped on purpose, and what does its job

| Dropped | Now |
|---|---|
| Rounds table above the plot, tables' list, Round box | the strip and *Details* (L, M); *Show* at the plot |
| *Set up n/3*, *Open all rounds*, the second *to Next runs*, *Edit / Close* of Run settings | the steps bar; the joined table; the page itself |
| Run 1 / 2 / 8 chooser | the row chosen in the runs table |
| Best card on the Run page | the star's line (H4) |
| Command, workers, results in *Systems together* | Run |
| *Remove a round* | never existed; *not counted* does it |
| *Show only the sets that hold* (its hint string remains) | *Show* above the ranking |
| Results table sample (*What a results table looks like*) | rule P: back beside *Open tables* |
