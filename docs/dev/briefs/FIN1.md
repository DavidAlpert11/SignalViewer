# FIN-1: what was put off, and what similar tools do - all into 1.65 (owner, 2026-12-29)

His words: "Was there anything you saw and decided to move to the next version? Every fault you see, fix. If you think there is something more, or that ideas can be taken from similar existing tools (as we took the idea of 'hpc') - take them and
complete them for this version, until the release."

Order: A (faults), B (put off), C (ideas), D (another computer), then the end (E). Every part: its own small brief, a test per line, pictures looked at. What would hold the release for more than a day of work is said to the owner with its price, not dropped in silence.

## A. Faults and rough edges known today
1. A table merged already can be merged again from Data's card (makes "(2)").
2. *At once* stands in the bar and in *Advanced* too: one place. *This is round 1 of 30* while it runs until it converges: say *at most 30*.
3. *Load columns, add the missing ones*: links, conditions and design options do not come along, and a design option becomes a plain parameter: bring them, or say what did not come.
4. A ready table has no *Save / Load columns*.
5. The two template dialogs (TemplatesDialog, SetupDialog) are one.
6. Full paths typed inside the command's words stay full when a study is saved beside them; *From another study...* is still worded so in `sweepsRun.ts` (rxFromSetup).
7. Windows: after a restart a process number given to a service that may not be read keeps a study "running" (study_lock._dead: `born` is known in the lock and not readable now).
8. Pause, runs at once and priority for a wrapper: where the wrapper is the app's own (`sweep_wrapper.py`), it can ask for its turns as a round does. A farm: *pause* = nothing new is submitted.
9. Pictures of the docs and README show the old Sweeps (list: grep docs/images 23, 25, 26, 30, 39, 41, 45, 67, 68, 70).
10. The table's *Run 1 becomes* is cut at three lines when the command is long: the whole of it by a press, not only by scrolling.
11. Left of RES-1: *Try one* without a saved study (or its button says *saves the study first*); *The values to run* (a copy of Columns) still in Advanced (RunPanel SpaceSummary); the bar's slot `whyNext` (RunBar) shows nothing yet: nextSaid / hardlySaid / knownSaid (`sweeps/nextSaid.ts`, `knownSaid.ts`) belong there;
   the hollow points and the legend in the picture of 3 goals and more; *Run the best again*: equal combinations merge within a round, so one press is one repeat - 3 repeats would tell more; pictures of RES-1 B / C in Hebrew, dark and 1920 were not looked at.
12. Whatever the whole e2e suite, the nightly run on GitHub and the new user find.

## B. Put off until now
1. **Compare two studies**: from *All my studies* (tick two or three) and File ▾: what differs in them (parameters, ranges, limits, goal, program), the best of each side by side with every result and limit, and - where the parameters are the same - both on one picture. A line to the report.
2. **The trial's run counts**: after *Try one* that gave a result: *Count it in round 1*.
3. **What a limit costs**: when a limit holds the best back - *loosening temp from 150 to 155 is expected to give cost 3.1 instead of 3.4 (an estimate; 6 runs to check)* + *Check it*. From steer.py's estimates; said only when their leave-one-out is good.
4. **Several goals**: the runs are spread along the front (weights turned from run to run, or expected hypervolume), the front drawn, *5 combinations, none better than another in everything*.
5. **How sure is the number**: *4.05, and 6 others cannot be told from it* - from the estimates' own error, without Monte Carlo.
6. **Interactions**: *power matters only together with gear* - one line, only when strong.

## C. From similar tools (Optuna dashboard, W&B Sweeps, modeFRONTIER, HEEDS, Slurm front ends): look at how they do it first, take the idea, not the clutter
1. **Told when it ends** (every one of them): a notice of the system when a study ends, stops or pauses on failures - also with the app closed (the manager says it; Windows toast, macOS, notify-send; off by one switch), and *run a command when it ends* for whoever wants a mail or a message.
2. **Start later, or after** (Slurm `--begin`, `--dependency`): on Run beside ▶: *now / at 20:00 / when <study> ends*; shown on the Runs page as *waits*.
3. **A run without hope is stopped early** (W&B / Optuna pruning): when the program writes its results as it goes, a limit that is broken already and cannot be mended (a maximum passed) ends the run. Off by default, per limit, said in the run's line.
4. **What ran** (Slurm `sacct`): on the Runs page the ended studies of the last weeks with when, how long, how many runs and failures, and what the computer did - searchable.
5. **Which parameter matters** (Optuna importance): one bar a parameter in Results, for the goal and for each limit (Steer.moves).
6. **A note to a round** and a star on a run (W&B): why this round was made; seen in *Rounds so far* and the report.

## D. RMT-1 Runs on another computer
As in TASKS.md (RMT-1): a study in a folder both computers see, its manager started there by SSH, no port of ours opened. *Run on: this computer / <name>*; *Add a computer...* checks one by one with words: reached, Signal Viewer there, the folder seen there (and by what path), the program found.
The Runs page has a line of cores for each computer. Tested here against an sshd on this machine with another HOME; said as *new, try it on a small round first* until the owner has tried it on two computers. Keys and passwords are SSH's own: never asked for, kept or shown by us.

## E. The end
As in TASKS.md, SWP-1 item 4: a fresh agent as a new user with an exe of its own, in Hebrew and in English; a fresh strong reviewer over all of `git diff v1.64.0..main` in parts; the whole backend (`quick_check.py --all`), the whole e2e, `mkdocs build --strict`, a full nightly run on GitHub, Windows by `os-check`; the bench table of the search against 1.64
(`tools/steer_bench.py`); new pictures; the list of what the owner should try. Then ask him once for the version and the tag: both are his.
