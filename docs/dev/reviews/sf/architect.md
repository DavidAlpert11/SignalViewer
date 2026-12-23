# Architect: the re-layout of Sweeps

Every control, saved file and merge is in `architect_controls.md` (Appendix A files, B build order). *Seen* = run in the app or code on `173a75a`; *read* = file:line. RN-2 itself I could not see.

## Fix first: three wrong answers

1. **Undo takes a round away.** Rename the study, run round 1, press Undo: the study's rounds go 1 → 0 while the chart still has one (*seen*, `architect/s6.py`). I did not save it. If saved, the next round is round 1 again, on the same folder (*read* `loop.py:371`). An edit's undo brings back the whole study, rounds included (`studyStore.ts` undoSetup). Small fix.
2. **The same set in two rounds: the loop and Results disagree.** Round 1 gave 1, round 2 gave 5: the loop keeps the **first** (1) and calls the set best; Results takes the **worst** (5) and ranks it second (*seen*, `dup2.py`; `sweeps_common.py:444`). With 5 then 1, both ignore the newer result.
3. **Looking at a round changes the answer.** Round 3 in the Round box: 90 sets → 30, best 4.116 → 5.335 (*seen*).

These need no design and touch no RN-2 file.

## The proposals

**1. Tables as a strip: keep, late.** Today tables are listed twice, pills and Navigator (*seen*). The drawer is Navigator and MergeBox moved, not rebuilt.

**2. One order: keep, change two things.**
- Names: *Run* then *Runs* is a trap. Use **1 Columns and goal · 2 Run · 3 Data · 4 Results**.
- A ready table should **open on Data**, not step 1: people look first. With `collected_with_rounds.csv` all six columns were guessed as outputs, so Results was empty (*seen*); Data must work with no parameter. Steps are places, not a wizard.

Saved `view.step` and `view.center` need no change; only `flow.ts` maps them.

**One plot: keep. It is the expensive merge.** Data's plot and *All runs* draw the same lines from two code paths (*seen*): Data works without parameters and has no groups or Keep; Results needs a parameter. One plot with *One line per: set · run*; *set* is off until there is a parameter. The needle and speed tests guard it. Charts keeps its parallel-plot kind, because it goes into reports.

**3. Run screen: keep, simplify the editable table.** Edit **sets**, not single runs. The server already takes "exactly these sets" and adds the scenarios (*read* `loop.py:427`). Per-run ticks and CSV import need a new path; paste is enough. This table then replaces three things: the envelope by hand, *Suggested runs* and the re-run list.

**4. One saved set-up: keep. No new format is needed.** *Save the study as a template* already writes a study file without its rounds, plus the scripts (*read* `study_templates.py`). Missing: listing one with no command, and taking it **into the open study** with ticks *Columns / Goal / Run*. Both halves exist as functions. Old column CSVs and saved commands appear in the same list. Loading never switches on deleting old results.
Table templates (roles, groups, charts) stay as they are, in the same list.

**5. Fill from a command: change.** A command cannot say which numbers are inputs, which are scenarios, or what the program writes back. So: recognise the shapes we already offer as ready commands, show what was understood, and let the engineer confirm. Not a general parser. First to cut.

**6. Rounds table: keep; two controls, not three.**
- **Show** is nearly free: a brush on the `round` axis already shows 30 of 90 lines, with the ranking untouched (*seen*, `s5.py`), undoable and saved.
- **Count** is one new field, `history[].counted`. Every ranking goes through `load_tables` (*read*), so the loop has one place to change; the table's own engine is the second.
- **Remove: drop.** Moving files makes run numbers repeat when the last round goes (*read* `study.py:262`), and bringing back is a second way to fail. Not counted + not shown does the same. *Start over* still moves everything aside.
- *Only the last* / *only this one*: a click with Alt, or nothing.

**7. Computed on: keep.** One rule on the server, used by both engines: the newest counted round wins. Rounds must be compared by number; files are read `round_10` before `round_2` (*read* `study.py` table_files). **Old studies with repeated sets may show another best**: say so in the changelog. A table without a `round` column stays as it is.

**8. Limits against values: keep the words and the mark; drop the switch.** *Rank only inside* repeats *At least / At most*, which already work on a parameter.

**9. Export rounds: keep small.** `next/collected_<table>.csv` already has everything. Add *Open its folder* and a `counted` column. Parquet and failed runs: later.

**10. The number decides, inputs verify: keep, no question.** A question per round stops *Run until* at night. Take the row, keep the returned value beside the sent one, and warn with an example. Exception: if the differences are large in most rows, count none and say so, because that means old files. Today a row that carries its inputs is never matched by number (*read* `launcher.py:1831-1836`).

## Invariants at risk

- **Undo:** loading a set-up, *Count* and *Show* must each be one step.
- **Server decides on the whole table:** *Count* and "newest wins" live in the backend, never as a filter on drawn lines.
- **No point left out:** a hidden round must be said on the plot ("30 of 90 lines").
- **Old files:** a saved `round == 3` filter must still give the answer it gave, now with a line saying so. Do not convert it.
- **Edits during a run:** when a round ends, the page reloads the study from disk and drops unsaved edits (*read* `studyStore.ts` pollLoop). Disable *Count* while running.

## Not now

- **Merging the two Columns screens** (ready table / study). It is the root of most duplicates, but two goal models meet there. Make the words equal; merge another time.
- **Several systems together:** remove only its second copy of *how to run*.

## Duplicates worth removing

Set-ups have 7 doors → 1. Choosing a round, 4 → 1. *Best* card, 2 → 1. *Which sets next*, 5 → 2. *Start over* means two things → two names. The two best cards also show 0.248 and 0.752 for the same set (*seen*): one is 1 minus the other. With the folds open, the Run side is 3,551 px tall on a 900 px screen (*seen*).

## Order

1. **Now, before RN-2, in parallel:** Undo, then Show (S, S) · one answer from all rounds (M, high risk) · returned rows (M) · set-up without a screen (M) · command reader (S).
2. **RN-2 in.** Everything on screen waits for it.
3. **In parallel:** steps' order → one plot (M, then L, high risk) · *Set-up ▾* → *Fill from a command* (M, S) · systems together (S).
4. **After the one plot, in parallel:** rounds table (M) · *Computed on* line (S) · strip and drawer (M).
5. Guides, cases, whole e2e.

Each merge can be released, except between the new order and the one plot. Keeping the `data-flow` names saves most edits in the 20 e2e files that use the steps.
**To finish sooner, cut:** strip and drawer, *Fill from a command*, systems together, then the one plot.

## Questions only the owner can answer

1. **Step 3: "Data" or "Runs"?** Recommended: *Data*.
2. **The same set ran twice with different results: does the newer round win?** Recommended: yes, and the screen says how many. Some old studies will show another best.
3. **Is "do not count" enough instead of "remove"?** Files stay where they are. Recommended: yes.
4. **May sets of a round that is not counted be run again?** Recommended: yes, as if they never ran.
5. **Inputs came back a little different: take them with a warning, without asking?** Recommended: yes; most rows far off → count none and say so.
