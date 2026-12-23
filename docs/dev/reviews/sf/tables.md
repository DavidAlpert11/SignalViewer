# Tables only: an engineer with result files and no program

All *seen* in the app (screenshots: (the session's scratchpad, not kept), names in brackets) unless marked *read*. 1440x900.

## Verdict
The engine is good and fast. This user fails for three reasons: the first guess of the columns, wrong or unexplained "0 hold", and never being told **which table** the numbers are from. Rearranging steps fixes none of these.

## What broke, worst first
1. **Merging turns a good answer into "0 of 719 sets hold".** A 15 hold, B 12, merged A+B+C 0 [g8]. The app's own `_source` column became a *Scenario*, so every set must hold "in all three files". Role *Not used*: 42 hold; role *Option*: 43, plus exactly the comparison I wanted (best of A 8.55, B 7.77, C 8.56) [j1].
2. **The screen names the wrong table.** Working on B or on the merged table, the top tab, status bar and report title still say `design_A.csv` [g3_useB_results, h4, j4]. Saved as `three.svsweep` and reopened: still "design_A.csv" [h7].
3. **First open: "0 parameters, 6 outputs"** [b1, b2]. Random (not grid) inputs are all guessed as outputs; Results then says "No column is a parameter yet" three times on one screen. A guess by names (Kp, wind, overshoot) exists but only for a pasted header (*read* `svcore/sweep/columns.py:123`).
4. **No defensible answer with wind.** Each set ran at one wind. Wind = *Scenario*: 0 of 300 hold, shown as "Error (an output missing) 300" (nothing is missing), with the advice *Run the missing scenarios* - I have no program [c2]. Wind = *Parameter*: 15 hold and the app recommends "wind 0", as if I choose the wind [d2].
5. After merging, "420 runs with no result": only B's extra column is empty [g7].
6. After *Create merged table* the rows shown are the merged ones, while the steps and the marked table are still B [g5].
7. **Choosing several files is impossible**: the dialog takes one [g0]. Three tables = three dialogs. *File > Open a table* makes a separate study instead: not mergeable, set-up not taken [h8].
8. The round filter changes the best: All 6.27, round 1 7.29, round 2 8.35.
9. Report on the merged table: "all 1 combinations"; iterations list 1 and 3, skip B, and credit C with the total 43.

## Effort
| Stage | Actions | Controls on screen |
|---|---|---|
| Open one table | 3 | 14 |
| Columns and goal | 1 + 6 (roles) + 4 | 56-60 |
| Results | 1 | 38-50 |
| Report | 1 + save | ~50 |
| Three tables, compared | +15, and knowing the `_source` trick | 25-30 |

**Shown twice or more:** the goal (Results side, Decide); the best set (bar, table row 1, Decide); "N hold" (step card, bar, side, Groups, *Show*, status bar); open tables (top tabs and left list); *Columns and goal* (step and left list). **Export: six places** (table's arrow, best set, plot, table, two in File).
**Parallel plot: 3 places** (Data; Results sets/runs; a chart type - *read* `Desk.tsx:568`). A range dragged in Data is lost in Results; between sets and runs it is kept. Data's plot has no groups, no colour by requirement, no export of what is marked: a dead end exactly where the owner wants to classify.
**Misleading words:** "Hold in 1 combinations"; "worst case" when there are no scenarios; "Shown now: every parameter set" beside a table showing only the 15; black **Next runs** as the primary button of Results.
**Hebrew:** layout is sound. Arrows point the wrong way (`לתוצאות →` in the footer, `לתוצאות ←` above it) [l2]; "mean" stays English.
**Big table (200,000 rows, 20,000 sets):** usable. Open 2 s, plot 0.5, results 1.2, all runs 0.4. *Decide* was still working when I looked; not timed.

## The proposals
**1 Tables strip and drawer - change, simpler.** Strip yes, drawer no. With two or more tables, chips: `A 300 · 15 hold | B 300 · 12 hold | C 120 · 16 hold | All together 720`. The chips *are* the chooser. *All together* is the merge: rows joined, source column added as **Option**, best of each table shown. Under a small *How...*: leave a table out, join by key, remove duplicates. One line: "temperature: only in B". One shared set-up (already works). The dialog must take several files. The top tab becomes the study's name; the left list goes.

**2 One order - keep the order, change Run.** For a table, do **not** show Run as "optional": it is one more thing to understand and skip. Show three steps, **1 Columns and goal, 2 Data, 3 Results**. *Run more from the app...* (File, and one quiet link in Results) adds the Run step in its agreed place.
Name: **Data / נתונים**, not Runs. "Run" next to "Runs" (הרצה / ריצות) differ by a letter; Data is today's word.

**6 Rounds table - cut.** Show it only when there is a `round` column with two or more values. Two marks per round: *show*, *count*. Drop "only the last" and "count only this one". Do not list merged tables there: the chips do that. *Remove* only for rounds the app ran.

**7 Computed on - keep, first priority.** Begin with the table: "design_B.csv · 300 runs · overshoot ≤ 10, settle_time ≤ 4 · smallest fuel". Same line in the report. Showing must never change it.

**8 Limits - keep the rule, hide the rest.** *Values to run* and envelope marks must not exist without a Run step.

**9 Export - change.** One *Export* button, one dialog (all rows / rows shown / the ranking; CSV, Parquet, Excel; plot as HTML), in Data. Results has only *Report*.

## Recommended walk-through
**Open** (choose one or several files) lands on step 1.

**1 Columns and goal** - primary: **See the data**
```
[A 300][B 300][C 120][All together]            <- only with 2+ tables
(1 Columns and goal)  2 Data  3 Results
We read: 2 inputs, 1 condition, 3 outputs. Right?      Set-up v
 Column     It is        Values           At least  At most  Best
 Kp         Parameter v  ▂▃▅ 0.52-4.99     -         -
 wind       Scenario  v  0, 5, 10
 overshoot  Output    v  ▅▇▂ 1.9-26        -        [10] 76 of 300
 fuel       Output    v  ▃▅▅ 1.6-17        -         -     Smallest v
! Each set ran at one wind only.  (•) judge it by what it ran
                                  ( ) only sets that ran every wind
> First rows of the file     > More (formulas, options, Monte Carlo)
                                             [ See the data -> ]
```
Guess by names when values cannot tell. The question appears only when most sets miss scenarios.

**2 Data (look)** - primary: **See the results**
```
Groups          Line per: (set | run)  Colour: requirements v
 ● Meet all 15  Columns v                         Export v
 ● Fail    285  ┌ the ONE parallel plot ────────────────┐
 + Save marked  └───────────────────────────────────────┘
 as a group     table of the same lines   | Charts
 Rounds (only if any)          [ See the results -> ]
```
Stays here: filter, groups, keep / exclude, rounds, rows, charts, export.

**3 Results (decide)** - primary: **Make the report**
```
Computed on design_A.csv · 300 runs · overshoot ≤ 10, settle ≤ 4 · smallest fuel
★ Kp 2.85  Ki 0.68   fuel 8.55  (ran at wind 0 only)
   ! settle_time margin 0.2 %: next, Kp 2.92 costs +2.5 %, margin 5 %
Best of each table:  B 7.77 ★ | A 8.55 | C 8.56        <- with All together
Ranking (10)  show all in Data        Why the others fail
> Trade-off   > Effect of each parameter   > Compare alternatives
                                          [ Make the report ]
```
Clicking a set shows it in Data. No parallel plot, no filters, no export. Today's *Decide* tab becomes this page.

**A one-table user must never see:** the table chips, merge box, source column, rounds, *Next runs* / *Run near it* / *Run the missing scenarios* / re-run ticks, *Values to run*, commands and folders, "Where are the runs' recordings?" (open by default in a set today), Monte Carlo and Design choices unless a column has that role, "combinations" when there are none.

## Order of work
(a) `_source` as Option, right table name everywhere, guess by names, honest "missing" words: small, biggest gain. (b) one plot in Data. (c) Results page. (d) chips and choosing several files. Old files: `Lines` charts and a saved step must still open.

## Questions only the owner can answer
1. A set that ran in only some scenarios: may it hold? *Recommended: yes, judged by what it ran, always marked "ran at 1 of 3 winds"; strict is one click. In a study the app runs, strict stays the default.*
2. Ready table: hide Run completely until asked? *Yes.*
3. "Data" instead of "Runs"? *Yes.*
4. Opening a table lands on Columns, with its first rows there, not on the raw table? *Yes.*
5. *All together* replaces the merge drawer, with details under *How...*? *Yes.*
