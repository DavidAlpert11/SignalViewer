# Exe engineer: from nothing to round 3, saved set-up, second study, reopening the first

App at 1.62.0 + main (173a75a), `Program` in `bin`, `../model/config.xml`. Everything is *seen* in the app unless marked *read*. RN-2 judged by its sketch. Pictures, by number: (the session's scratchpad, not kept) (numbers below).

## Fix first: wrong results, not layout
1. **Two studies in one folder destroy each other.** I saved the set-up, started a second study from it, saved it beside the first. Both use `next/round_k` and `bin/stat/round_1`. The dialog "Empty before round 1?" has *Empty it* preselected and does not say the 24 files belong to another study (48). After OK the first study's round 1 files were gone. The second study promised "start grid, 96 runs" and ran 40 "near the best", because it read the first one's rounds 2-3 (49). The first study, reopened, says nothing and shows round 1's best as 10.682 (it was 17.348) and 44 of 51 sets instead of 27 of 43 (52).
   -> A new study gets its own folder names (`stat/<study>/round_1`, `<study>_rounds/`). Never offer to empty files another study made.
2. **An input added after round 2 became an output in Results.** `gain` is a Parameter in the definition, "Output" in the results table (39). Results: best = azimuth 60, distance 1750, 20 of 36 sets. Next runs: the same plus gain 0.6, 27 of 43 (37, 38). Sets with different gains are merged. -> One definition of the roles.
3. **A new study shows the old one's results.** With 0 columns the steps say "86 runs", "20 of 36 sets hold" (60). They still said it after the new study's own round 1 (62).
4. **Failures are silent.** 8 of 32 runs failed. The app opened Results, which says nothing about it (15). In the list the runs are `89ed931f89`, not the number my program got, with no inputs and no reason; the reason is behind "its log" (62).

## What each stage took (starting: one click)

| Stage | Actions | Where I stopped |
|---|---|---|
| Columns and goal | 13 entries + Next | `miss` with no values gets a warning instead of being taken as an output. "Variables from a file" was the only hint for the XML |
| Run settings | 4 + save dialog 2 | About 70 controls in the column, folded ones included. *Run round 1* was 530 px below the window (13). The save dialog does not say why it opened |
| One test run | 1 | The best thing here (11): the row, the files, the printout. It does not offer to add `time` and `energy`. It wrote to `next/try_run` while the command shown says `stat/round_1` |
| Look, round 2 | 2 | Round 1 opens Results by itself, round 2 does not. "20 x 2 = 40 runs" promised, 22 sent. The Map stayed on round 1 until I left the tab (24, 26) |
| Change, round 3 | 9, after 3 wrong places | **Dead end:** after round 1 step 2 is another screen: no *+ Column*, no File, my order lost (29). "New columns > Add" is formulas. The real editor is in Data > side panel > a second "Columns and goal" (32) |
| Save, start from it | 4 + 5 | Five places save something: two File menu lines with almost one name, *Templates...*, *Load / save*, *My commands* |
| Reopen | 3 | Opens in Home; no recent studies |

**Good, keep:** the question which `gain` the earlier runs had. The app already shows "In the file now: 0.8" one screen away: fill it in.

**Shown twice or more:** the best set (4 places on Next runs); round 1's counts (3); two ways to choose the next round (*Which runs*, 20 sets; *Suggested runs*, 40), and nothing says which one the button uses; two identical ready commands.

**Words that mislead:** *Data* (empty, first, ticked done); *Next runs* for round 1; *envelope*; *start grid*; *Merge again*.

**Hebrew:** layout is fine. The arrow on "הבא: להריץ" points right, i.e. back. `miss <= 30` is turned around in the side panel.

## The proposals
**2. One order - keep Run before Results, change four steps to three.** Round 1 is a line; round 3 is a loop: Results -> (Columns) -> Run -> Results. "Runs" would be a step I pass every round without using. I needed the best set and the plot together, as today's Results has them. So: **1 Columns and goal, 2 Run, 3 Results**. Results has one plot with a switch *line per set / line per run*.  A ready table opens on 3. Every round, not only the first, ends in Results, whose one primary button is *Plan round 4*.

**3. Run screen - keep, two cuts.** The table of the runs before sending is what I missed most, since "40" became 22. Cut for now: adding a run, import. Keep the tick and editing a value. The same table then shows the state: my run number, the inputs, *failed: "azimuth out of range"*.

**4. One saved set-up - keep, and it is smaller than it sounds.** *Save the study as a template* already keeps columns, order, goal, files, command and folders; mine opened complete (46). Make it the only one, no new format.
- **Smallest content:** columns (name, role, values, file, order); goal (limits, optimise, judged by, conditions); run (program, command, results place and pattern, how many at once). Not: rounds, the answer about earlier runs (`fill: gain = 0.8` leaked into mine), the results.
- **Save:** File > *Save the set-up...*, an ordinary file I can send to a colleague. **Load:** a list on the start screen. The three ticks (columns / goal / run) appear only when loading into a study that already has columns.
- Old files of every kind open through the same *Load*.

**5. Fill from a working command - keep, as the front door for this engineer.** I had the line in my terminal. Pasted today it is only warned about: *Run round 1* stays enabled, for 32 identical runs. Filling would save about 8 of 17 entries. Recognise only `name value` after a count and `-name value`; show what was understood; leave the rest as text. It cannot know outputs, so **the test run must finish the job: "Your program wrote miss, time, energy - add them"**. If one must wait, do the test-run half first.

**6. Rounds table - keep a small one.** Columns: round, chosen by, sent, failed, best, what changed; one tick *Count it*. Drop "remove", "count only this one" and "only the last"; colour or filter by round in the plot covers looking. An unticked round is grey, out of the ranking and the learning.

**10. Returned rows - keep the principle, drop the question.** The owner's own example (90 -> 90.3) is 0.33 %, over the proposed 0.1 %, so every round would ask. Simpler: match by number; take the row if each input is closer to the value sent than half a step to its neighbour, and say it once. Otherwise do not count it, in one line with *Take them anyway*. No `_returned` columns. Old files are handled better by point 1 and by reading only files written after the round began.

## Run settings: how often

| Always | Sometimes | Almost never |
|---|---|---|
| Program (one file picker: gives name and folder) | How many at once | Wrapper, farm |
| Command | Time limit | Three ways of merging, path form |
| Results: folder and `*.csv`, with a default | Sets in this round (**no field for it near *Which runs***) | Retries, stop on failure, by-number, own work folder |
| | How the next round is chosen (3: near the best / spread / all) | Genetic, my optimizer, hand envelope |
| | Stop rule (one line) | Suggested runs' six kinds and budget; write files only |

*Empty before a round* disappears once every round has its own new folder.

## Recommended walk-through
Start screen, the run card:
```
RUN MY PROGRAM
[ paste a command that works for you...                ]
[ Fill from it ]   Start empty   From a saved set-up v
Recent: study (3 rounds, best 10.7)
```
1 Columns and goal. The **same** screen in every round, one editor:
```
Column    Role       Values to run   At least  At most  Optimise  File
azimuth   Parameter  40:5:80
distance  Parameter  500:250:3000                                 ../model/config.xml
gain NEW  Parameter  0.6, 0.8, 1                                  ../model/config.xml
   ! rounds 1-2 ran without gain. They had: [0.8] (from the file)
miss      Output     written by runs           30       Minimise
[name...]
> More                                             [ Next: Run -> ]
```
2 Run:
```
Program  [C:\Tools\bin\Program.exe] [Browse]     folded to one line after round 1
Command  [-o {{results_dir}} -per {{run_index}} ... ]
Results  [stat/<study>/round_4/*.csv]                      > Advanced
--------------------------------------------------------------------------
Round 4: [20] sets, [near the best v] = 22 runs   [Test one run] [ Run 22 runs ]
[x] #  azimuth distance wind gain  state
[x] 95   55     1750     0   0.8   ready
Run 95: Program.exe -o ... -per 95 ...                              [Copy]
```
After a test: `It wrote miss 71.3, time 5.6, energy 10. [Add time, energy]`. While running, the button is *Stop*.

3 Results:
```
* Best: azimuth 60, distance 1750, gain 0.6 -> miss 10.7        [ Plan round 4 -> ]
Rounds 1-3, 86 runs | miss <= 30, smallest miss, worst wind | 8 runs failed: why
Rounds v  1 [x] grid 32, 8 failed, 17.3 | 2 [x] 22, 10.7 | 3 [x] 40, 10.7 (+gain, azimuth 40-80)
(line per set | line per run)   colour by v   groups v   export v
[ one parallel plot ]
[ ranking table ]                     > Pareto, compare and decide, report
```

**Build order:** points 1-3; one Columns editor; runs table and failures (RN-2); test run adds outputs; three steps; one set-up file; fill from a command; *Count it*.

## Questions only the owner can answer
1. Three steps, with *Runs* as a switch inside Results? **Yes.** One plot, and nothing to pass through each round.
2. May new studies write to `stat/<study>/round_1` instead of `stat/round_1`? **Yes**; old studies keep their folders. Does his program accept a deeper folder?
3. Does each run end in its own file, always carrying the run's number? **Assume yes**; then item 10 needs no dialog.
4. Is a wrapper or a farm used by anyone today? **If not, put both under Advanced.**
5. Should a failed run's set be avoided by the next rounds? **Yes, and say so** ("azimuth 180 failed in every run").
