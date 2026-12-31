---
description: "Signal Viewer runs your program round after round - on this PC, through a wrapper or on your farm - reads the results where the command writes them, and stops when the best stops changing."
---

# Run your program round after round

Signal Viewer writes the command of every run, starts your program, reads the results where the command writes them and proposes the
next round. It runs on one computer: your own, or a machine that sends the runs to your farm. Your program does not change.

```
values to run ─► a command per run ─► your program (this PC, a wrapper, a farm)
     ▲                                             │
     └────────── the best so far ◄── results, read from where the runs write them
```

The first round, step by step, is in the [user guide](GUIDE.md#how-do-i-run-my-program-many-times). This page has the rest: every
placeholder, setting and file.

## Which command do I write?

The one that works in your terminal. *Sweeps ▸ Run my program ▸ Paste a line that works* turns

```text
Program.exe -o stat/round_1 -per 7 -perdata 3 azimuth 40 ../model/config.xml:distance 1500 wind 0
```

into a command for every run:

```text
Program.exe -o {{results_dir}} -per {{run_index}} -perdata {{param_count}} {{param_pairs}}
```

**`{{results_dir}}` has the round in it already.** It becomes `stat/round_1`, then `stat/round_2`. Do not add `round{{round}}` after it: it
works, the app reads the folder the command really writes to, but the round is then in the path twice, and a line offers *Take the
second round out*. A number or a folder typed as it is (`-per 7`) is the same in every run, so all of them would write over one file; the
run button waits, and a button beside the line puts it right.

### Values on the command line

| placeholder | becomes |
|---|---|
| `{{results_dir}}` | the results folder of this round, the round in it: `stat/round_1` |
| `{{run_index}}` | the run's number: 1, 2, 3 …, never twice in the study |
| `{{param_pairs}}` | all the inputs, `azimuth 30 distance 1000 wind 5`, in the order of the columns |
| `{{param_count}}` | how many pairs that is: `3` |
| `{{azimuth}}` | one input, by its column's name |
| `{{results_file}}` | an exact file name for this run's results |
| `{{params_file}}` | the run's parameters file, for a program that reads one |
| `{{run_id}}`, `{{round}}`, `{{round_dir}}`, `{{study_dir}}` | the run's short name, the round's number, the round's folder, the study's folder |

In *Run ▸ Command* the line is always open: the program, and what follows it. Type `{`
to see what can be put in and what it means. *Insert ▾* has the usual arguments that are not in the line yet (*results folder*, *each value by name*, *name value pairs*,
*a parameters file (JSON)*, *run number* …) and every `{{…}}` alone; while there is no argument yet, *Start from:* has whole lines (values as arguments; a parameters
file; a wrapper that runs the whole round); *From a template…* takes how a template or another study runs. Under the line stands one example: how the selected run
will look - also before any value is typed, with sample values that are said as such - and *What each one became* opens what each `{{…}}` is in it. The values,
roles and files of the variables are in *Columns and goal* only. The "?" of a field shows what to write and, apart, what it becomes.

- Each value is one argument, whatever is in it: spaces and quotes never split it and never reach a shell. Numbers keep their full precision, and
  whole numbers are written `30`, not `30.0`.
- A column that has the name of a placeholder (`run_id`, `round` …) still goes into `{{param_pairs}}`; by name, the placeholder wins.
- `pairs_exclude` (in the file's `launcher` block) leaves columns out of `{{param_pairs}}`.

**A value that is a field of a file.** For a program that takes `cfg/scen.xml:distance 30`, write it with its file in the pasted line, or in *Columns and goal* choose *⋯ ▸ The file it is a field of…* in
that input's row. The table and the charts keep the short name. The app says whether the file and the field are there and the value now; it never changes
the file.

**A parameters file per run.** Take a real one (XML or JSON), put `{{Kp}}` in place of each value, save it beside the study and set
`params_template_file`. The command then gets `{{params_file}}`. In JSON write it with no quotes, `"wind": {{wind}}`: a number is written as a number, a word gets its quotes. Inside a longer text the quotes are yours: `"out": "{{results_dir}}/a.csv"`.

**A program started by its number** (`Program.exe -sweep 7`): write the command as usual, then *Run ▸ Advanced ▸ Start each run by its number*.
Before each round the app writes `permutations/permutations.json` where the program starts, `{"7": "-o ../stat/round_1 -per 7 …"}`, and your program
reads its own line. `tools/own_exe/program.c` shows how in C.

## The Run step

At the bottom, always in sight, is the run bar. Its round button is in the middle: **Run**; while rounds run **Pause** / **Go on**, with *Stop now*
and, where more rounds would follow, *Finish this round*. Before it the plan reads as a sentence: *A round: 152 combinations × 3 scenarios =
456 runs*, how they are chosen and how many run *at once, always full* (the number of the round may be typed as runs). After it: *this round*, *5
rounds* (exactly that many), *2000 runs in all* (the last round smaller) or *until it converges*, what else stops it, how long it will take, *Try one*
and *Advanced*. *Try one* goes to `next/try_run`, so no round and no result changes. A button that cannot run is dimmed: a press goes to what is
missing. Above the command: which round, what its runs are, the best so far, and *Run all* / *Run all that are left* while some of the values typed have
not run.

Under it, all open, each part with a "?" beside it:

1. **Command** - the program (typed or *Browse…*; ✓ *found* says it is there) and what follows it, and *For example, run 1:* - the
   whole real command of the run selected in the table, with a copy button and *What each one became*.
2. **Starts in** - the folder each run starts in (the program's, unless you choose another), and under the list the folder it means.
3. **Results go to** - the folder as the study keeps it, the files' names (`*.csv`), whether it is emptied before a round (*Ask* / *Always* /
   *Never*), *Browse…* and *Open*; under it the ready ones (*beside the study, a folder a round*, *the program's folder*, *one folder for all
   rounds*), each with its path, and *Round 1 writes:* with the whole path and a file's name, also before the study is saved.

What would make the round fail is said at its field, and the run button is dimmed until it is right.

**While a round runs** one line says how many runs are done, how many run now and when it ends (by the runs that ended), and under it the best so far. *Stop* ends the
runs that run now and starts no more; *More ▸ Stop after this round* lets the round finish, and *More ▸ Read the results now* takes in what has come back so far while it goes on. After a stop - or when the app was closed, or the disk was full - the
main button is **Go on with the missing 12**: it runs exactly those. When the first five runs fail the same way the round waits for *Go on anyway* or *Stop*, and a
run that takes far longer than the others is marked.

Above the runs are tabs: *Next runs*, *The runs of round N*, *Rounds so far* (once there are any) and *Map* (the map and the suggested combinations). *Add a run* and *Each run alone* are above the table; *More* has only *Start over* and, while a round runs, the two lines above. **Advanced** opens under the title, in named groups: *If a run fails* (time limit, tries again, then go on or stop), *Where it runs*, *Reading the results*, *How rounds are chosen* (with *Which scenarios each combination runs in* and *Other ways to run*), *Each run* and *Study file*. Its button says what differs from the usual. Tab, Enter and Space reach everything, the arrows move along the tabs, Esc closes what a press opened.

### The runs about to be sent

The table is one row per combination, a column per input. From the second round on, a value that did not run yet is bold and the last column says what is new (*azimuth
between two that ran*, or *values you ran before, together for the first time*). A combination's runs (every scenario, every seed) go together: one tick for all of them; *Each run alone*, above the table, gives each its own row. The number on the button is what is sent. Before sending you can:

- type in a cell, untick a combination, copy one, or add one with *Add a run*, above the table;
- **Export the runs** - a CSV with each run's number, its values and the whole command - change it in Excel, and **Import…** it. The columns are found by
  name and the command is made again from the values. A row with no number is a new run; a run that is not in the file is unticked. A wrong line is said
  and nothing changes;
- go **Back to the proposal**.

The changes are for this round only; *Columns and goal* stays as it is. While the round runs, the same table shows each run's state, time, log and result
file; the tab *The runs of round 1* shows it again later.

### How the next round is chosen

Round 1 takes all the values, *the first*, a *spread*, *a few of each column's values*, or those *where* a condition holds. From round 2, chosen above the table:

| | what it runs | in the study file, `next` |
|---|---|---|
| **the next of the values typed** | the combinations not run yet, in order or spread | `"strategy": "pool"` |
| **all that are left** | every combination typed that was not sent yet | `"strategy": "left"` |
| **near the best, in finer steps** | by the limits and the goal together: towards the limits while nothing meets them, then a better goal inside them (below) | `"strategy": "near"` |
| **around ★, finer steps** | the best with one input moved at a time, half way to what was run beside it; untick an input to leave it (*Look closer around ★* in Results opens it) | `"strategy": "near", "around": {"of": "best", "not": ["gain"]}` |
| **genetic** | new combinations made from the best ones, or from those nearest to the limits | `"strategy": "genetic"` |
| **my optimizer** | the combinations a program of yours writes | `"strategy": "external"` |
| **values typed for this round** | ranges typed for one round | `"strategy": "manual"` |

- Values you changed in *Columns and goal* since the last round are what the next one runs (*the values I typed*), and the screen says what changed.
- No way of choosing goes outside the range you typed. *Near the best* goes to finer steps between the values of a range (`20 to 100 step 20`); a list (`10, 20,
  40`) keeps to its values. Only *around ★* goes between the values of a list, when you tick that input. When nothing is left, *Type finer values* leads to the columns.
- **How the limits lead the search** (*near the best* and *genetic*): every run says how far it is from each limit - in its worst scenario, each limit on its own scale - and from
  all the runs the app learns which parameter moves which limit. While no combination meets them all, the next ones are chosen to come nearer to all of them together; the goal decides only between equals.
  Once some do, the goal improves inside the limits, along their edge too, where the best often is. A few runs of every round go far from everything tried, more of them when nothing improves
  (`next.explore`, 0.15). A run that failed is not known, not far. A parameter of words (`soft, hard`) is searched like any other. After each round the app says how many meet every limit, and how far
  the nearest is from each. No solution: that is said, with the nearest combination and the limit that keeps it out - never *converged*.
- **My optimizer** gets `{{state}}` (a JSON with every run, how far it is from each limit - `distance`, `limits` -, the goal and what was tried) and writes `{{out}}` (a CSV, a column per parameter). It runs only when you
  press *Ask my optimizer*. `examples/run_envelope/my_optimizer.py` and `optuna_optimizer.py` are ones to copy.
- **Scenarios:** *Every scenario for each combination* (the default), *One per combination (sampled)* to spend less, or *Chosen scenarios*. A combination that
  missed some is completed in the next round.

**Round after round by itself.** *Until it converges* (in the run bar) goes on alone until the first of: a number of rounds or runs, the best improving by less
than so much, the goal reaching a value, or hours. With nothing set it stops when the best is the same for two rounds, 30 rounds at most - or, while nothing meets the limits, when the nearest combination has come no nearer for six rounds: no solution
found.

### Several outputs with weights

Set *Better* on two results or more (*Columns and goal ▸ Good when*) and each gets a **Weight**. Each result is scaled from its best to its worst, so different units can be added, and the
weighted sum is one score (Results shows it as 1 = the best). The score ranks the combinations and leads the next rounds. The scales are measured once, on the runs that meet the limits, and kept in
the study file, so rounds can be compared; *Measure the scales again* does it on the runs there are now.

## Some runs failed, or came back different

- **Runs that failed:** *Run* says it in one line - how many and the program's own reason - and the best has no star yet. *Run the 4 again* sends only them; *Continue: the best of those that came back* takes
  the round as it is; *Why?* shows each with its number, values and reason. When every run at one value failed and no other did, *Leave azimuth 180 out from now on* takes that value out
  of the columns. *Run until a stop condition* tries them once more by itself and does not wait.
- **A scenario value added later:** the combinations that ran without it are completed in the next round, the best so far first. The line above the table, *+ 4 runs that complete round 2*, is
  ticked; untick it to leave them for later. Until then the best is marked ○ with how many were checked.
- **A new scenario column after some rounds** (stopped, or ended by a stop condition): add it in *Columns and goal* with its values, and in the command if it names each value. *Run* asks which value the earlier runs were
  made with. Say it, and they count: only what is missing is run. Leave it empty, and the best is judged by the new runs, which may take the earlier combinations again.
- **A little different** (90 came back as 90.3): counted under its number, and the table keeps the value that was sent (the other is in `azimuth_returned`).
- **Most rows do not match:** none of the round is counted, with an example. *Count by number* when the numbers are right and only the inputs are written otherwise; *Leave out* when
  not.
- **A round you do not count:** when the next round would choose its combinations again, they are at the end of the table unticked, *ran in round 4, not counted*, with *Count it* beside them, and the line on top says how many runs that is. Tick one to
  run it again. *Near the best* goes on to the next places. *Run until a stop condition* and the command line do not send them (`--again` does).
- **Failed again** in a later round: the earlier result is used, and it says so.

Each run has its own log (`round_<k>/logs/`). *Read the results again* reads a round's files again after you fixed some by hand. *Run ▸ More ▸ Start over…* moves the rounds' folders aside (`old_<date>`): nothing is
deleted, and the columns, the goal and how it runs stay.

## Changing the goal or the columns in the middle of a study

Any time. The next round goes on, and one line says what the change does to the table of all rounds:

| You change | The earlier rounds | The next round |
|---|---|---|
| the goal, a limit, a weight | kept and ranked again at once | goes by the new goal |
| the values of an input | kept, also outside the new range | runs the values you typed |
| an input is **added** | you are asked what its value was then; until you answer it stays empty | varies it |
| an input is **removed** | its column stays with what was run | no longer sends it |
| a column is **renamed** | one column, the new name, in every round | sends your program the old name |
| a result is added | have it if their files do | writes it |

A value for *The goal reaches* belongs to the goal it was typed for: after the goal changes it is not used until you type it again.

**The table of all rounds** is `next/collected_<table>.csv`: a row per run, with `round`, the run's number, `state`, the inputs, the results, and then what else your program wrote. Its columns are the
columns of now, in your order, so a script finds them by name after any round. Each round's own files are never rewritten.

## Many rounds, and tables from outside

Each round and table has a pill with a tick on top of Data and Results: it says what is counted ([the guide](GUIDE.md#more-when-you-need-it)). A round that ended is counted by itself. *Details ▾* there has
each round's *Read the results now*, *Re-run failed* and log. A table of older results joins with *+ Table* ([how](GUIDE.md#how-do-i-add-last-years-table)). On the command line: `study-rounds --count 1-5,9` and `study-add-table`.

## What can I save?

**Save** is beside the study's name; **File ▾** has **Save as a template…** and **Export…** ([going on tomorrow](GUIDE.md#how-do-i-go-on-tomorrow)). A template keeps the scripts it runs from its folder too. *Export…* also writes **the columns and the goal as a CSV** to edit
in Excel; *File ▾ ▸ Start from a template… ▸ From a file…* takes it back and says which line is wrong when one is:

```text
name,role,values,file,link,at_least,at_most,optimize,weight
azimuth,parameter,0:10:180,,,,,,
distance,parameter,500:250:3000,../model/config.xml,,,,,
wind,scenario,"0, 5",,,,,,
miss_m,output,,,,,30,min,3
flight_s,output,,,,,,min,1
```

Only `name` is required. Roles: `parameter`, `option`, `scenario`, `assumption`, `output`, `seed`, `ignore`. Parameters with the same `link` move together. Rows with no name carry the rest, their text in
`values`: `condition` (on the inputs: `azimuth + wind < 170`), `requirement` (on the results: `miss_m * 2 < range_m`), `objective` (an expression to optimize) and `judge` (`worst`, `mean`, `median`, `p90`, `best`).

## How each run is started on this PC

*Run ▸ Advanced ▸ Each run*:

| | in the study file |
|---|---|
| *One at a time* / *In parallel* - not set: every core but one | `local_workers` |
| *Time limit per run (s)* - past it the run is stopped and counts as failed | `status.run_timeout_s` |
| *If a run fails: try again* N times, then *go on* / *stop the round* | `on_fail: {"retries": 2, "then": "stop"}` |
| *Starts in* - the program's folder unless you type another | `workdir: {"folder": "C:/Tools/bin"}` |
| *The program's window*: in the background (no window opens; what it prints is in the run's log) / shown, for a program that asks something on the screen | `windows: "shown"` |
| *A work folder per run* - for a program that writes beside itself | `workdir: {"per_run": true, "keep": false}` |
| *Results folder in the command*: full path / relative | `results.relative` |

A `{{study_cli}}` command runs in workers that stay until the round ends: lowering the number at once while it runs frees their cores, not their memory (about 60 MB for each run at once of this kind).

## Where the runs write, and which row is which run

The results folder is the one the command names: `{{results_dir}}` and what follows it. Any file names; one row or many per file, or one file for the whole round. A row goes to its run by its file, by
a `run_id` column, by a column with the run's number (`per` for a command with `-per {{run_index}}`), or by its inputs. An empty line is skipped and an empty cell is a missing value.

| in the study file | |
|---|---|
| `results.dir`, `results.pattern` | the folder and the files; `{{round_dir}}`, `{{program_dir}}`, `{{study_dir}}`, `{{round}}` may be used |
| `results.clean` | *Empty before a round*: `ask`, `always`, `never` |
| `results.converter`, `results.loader`, `results.reduce`, `results.json_keys` | results that are not a CSV row: a command that prints one, any file the app opens, a time series made into numbers (`{"overshoot": "max(roll)"}`), values out of a JSON. Only in the file |

Emptying deletes only the files of that pattern, only in a folder this study made, and never another study's. Two studies of one program do not mix: a new study gets a folder of its own (`stat/study-2`), and it says so.

**One table from.** *Run ▸ Advanced ▸ One table from*: *the app (every file)*; *the wrapper's file*, one file for the whole round; or *my program*, a command that gets `{{results_dir}}` and writes `{{out}}`. It runs once, when the round has
ended. When it fails the round says what happened, and *Read the results again* tries again.

## Monte Carlo on the command line

With *Columns and goal ▸ Monte Carlo* on ([what it does](common-gains.md#monte-carlo)), the seed is not in `{{param_pairs}}`; it goes by `{{seed}}`:

| placeholder | *One run per seed* | *My program runs them* |
|---|---|---|
| `{{seed}}` | the run's seed, the same seeds for every combination | the first seed |
| `{{mc_index}}` | the seed's place, 1 to the number of samples | - |
| `{{mc_count}}` | how many samples | how many your program draws; it writes a row for each |

```text
Program.exe -o {{results_dir}} -mc 1 -seed {{seed}} -per {{run_index}} -perdata {{param_count}} {{param_pairs}}
```

## A wrapper on this PC

One command gets the whole round and runs your simulation itself. *Run ▸ Advanced ▸ Where it runs ▸ A wrapper on this PC*; *Put the example wrapper beside the study* gives you `sweep_wrapper.py` to copy
(plain Python):

```json
"launcher": { "submit": ["{{study_cli}}", "wrap", "{{study_dir}}/sweep_wrapper.py", "--list", "{{params_files}}",
                         "--sim", "python my_sim.py {params}", "--workers", "4"],
              "submit_mode": "round", "run_as": "wrapper" }
```

`{{params_files}}` is a list with a parameters file per line; `{{envelope}}` is the round in one JSON: its runs, their values and files. The round ends when the wrapper does; a run with no result then counts as failed when
the wrapper's exit code was not 0. The same wrapper runs without the app: `python sweep_wrapper.py --inputs runs.csv --out sweep.csv`.

## On a farm

*Run ▸ Advanced ▸ Where it runs ▸ Farm launcher*. Signal Viewer is never on the compute nodes; it calls your launcher:

```json
"submit": ["C:/Tools/Launcher/launcher.exe", "--exe", "C:/Sim/sim.exe", "--list", "{{params_files}}"],
"submit_mode": "round"
```

`round`: one command for each table with a list of its files. `run`: one command per run. Try three runs first (untick the rest) and check that each one turns *done*.

*When the round ends*, for a farm or a wrapper:

| | in the study file |
|---|---|
| *Time limit per round* - what has no result by then did not come back | `status.timeout_s` |
| *The launcher's command returns*: when the runs are done / at once, the runs queued (`sbatch`) | `submit_returns`: `"done"` / `"queued"` |
| *A file that marks a failed run* | `status.failed_glob` |
| *Queue check* - a command that prints the jobs still waiting | `poll: {"command": ["squeue", "-h", "-o", "%j"], "match": "{{run_id}}"}` |
| *Cancel command for Stop* | `cancel: ["scancel", "--name", "{{run_id}}"]` |
| a result is whole when its size has not changed for so many seconds, or when a marker file is there - only in the file | `status.settle_s`, `status.done_glob` |

The results are merged once, when the round has ended. With no time limit and no queue check, a run the farm lost keeps the round open until *Stop*; Advanced says so.

**Slurm** (not verified on a cluster): `"submit": ["sbatch", "--job-name", "{{run_id}}", "run.sh", "{{params_file}}"]`, `"submit_mode": "run"`, `"submit_returns": "queued"`, with the queue check and the cancel command above.
**HPC Pack** (not verified): `tools/hpc/run_one.ps1` is one task of a parametric sweep, `tools/hpc/submit_round.ps1` submits a round of them.
**Without a farm:** `tools/launcher_mock.py` plays one; `--fail-rate 0.1` fails some runs on purpose.

## Run the interesting ones again, with a recording

Most runs write one row. To see what happens inside a few of them, run those again with a recording along the simulation: once you chose, *Run it again with a recording* in Results; or tick one or several in *All N*. It is
not a round and enters no table. The first time you say what makes your program record: a value it reads, pasted as in your line (`../model/config.xml:record 1`), or words added to the command (`-record`). It is kept in the
study. Each run gets a folder of its own (`stat/<study>/recorded_1/run_1`) and runs in its worst scenario unless you say otherwise. When the program writes the recording elsewhere, say the folder and the name, with the run's number in it: `flight_{{run_index}}.bin`.

The list says for each one whether the result came out *as before* - when not, the program does not repeat itself, or it changed. *Open* shows it in Recordings, with *Back to the study* above it. On the command line:

```bash
signalviewer-cli study-record tune.svstudy.json --top 2 --record-value "../model/config.xml:record=1" --yes
signalviewer-cli study-record tune.svstudy.json --sets azimuth=60,distance=2000 --scenarios all --yes
signalviewer-cli study-record tune.svstudy.json                    # the recordings there are, and their files
```

`--record-words=-record` and `--written-to "../logs/flight_{{run_index}}.bin"` say the same as the screen.

## Try it with an example

*Sweeps ▸ Examples: programs that run ▾* (and *Help ▸ Examples*) opens a small PID model with one choice changed, seventeen cases: how the runs start (one at a time, in parallel, a wrapper, a program in a `bin` folder, by its number), how the results come back, how
the next round is chosen, and design choices. Each starts at round 1, with four lines above the step: what to press, what you should see, what next, and where your own program goes. Your own study waits meanwhile.

![An example open: its four lines above the step, the best in Results](images/70_sweeps_case.png){ .sv-shot loading=lazy }

## From the command line

```bash
signalviewer-cli study-new     tune.svstudy.json --in C:/Tools/bin --from-command "Program.exe -o stat/round_1 -per 7 azimuth 40"
signalviewer-cli study-preview tune.svstudy.json                     # what the next round would run
signalviewer-cli study-loop    tune.svstudy.json --yes --max-rounds 5  # round after round
signalviewer-cli study-rounds  tune.svstudy.json                     # what came back, what is counted, the best
```

All of them: [Command line](command-line.md#study). One program runs a study at a time; what a command changes shows in the app by itself.

**Safety:** the command comes only from the study you saved. Nothing in a table or a result becomes a command, there is no shell, and the app listens only on this computer.
