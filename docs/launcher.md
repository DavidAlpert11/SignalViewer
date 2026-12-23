---
description: "Launcher mode: Signal Viewer sends the next parameter sets to your simulation farm and reads the results back, until the best set stops changing."
---

# Run the study on your farm – Launcher mode

Your farm already runs simulations through **your launcher application**: it takes the simulation program and a
parameters file per run. Signal Viewer does not replace it and is never installed on the compute nodes. It runs
in one place (your laptop with the Portable, or one management machine) and speaks the launcher's language:

```
study ─► one parameters file per run ─► your launcher (sim.exe + params) ─► the farm
  ▲                                                                          │
  └──────────── results, read from where the runs already write them ◄──────┘
```

Everything about your launcher is in the study's `launcher` block – there is no launcher-specific code.

## The owner's checklist (do this once)

1. **Take one real parameters file** your launcher accepts (XML or JSON).
2. **Replace its values with placeholders**: `<Kp>1.2</Kp>` → `<Kp>{{Kp}}</Kp>`. A placeholder is a column name
   of that table (its own name, e.g. `{{P_gain}}` in a table that calls it so), or `{{run_id}}`, `{{table}}`,
   `{{round}}`. Values are escaped for the file's format (XML entities in `.xml`, JSON rules in `.json`). Save it
   next to the study and set `params_template_file` (per table if the tables need different files).
3. **Set `submit`** to the launcher's command line, as a list (it is run without a shell):
   ```json
   "submit": ["C:/Tools/Launcher/launcher.exe", "--exe", "{{sim_exe}}", "--list", "{{params_files}}"],
   "submit_mode": "round"
   ```
   `round`: one command per table, `{{params_files}}` is a text file listing that table's parameter files.
   `run`: one command per run, with `{{params_file}}` and `{{run_id}}`. Also: `{{round_dir}}`, `{{study_dir}}`.
   A program that takes its values on the command line needs no parameters file - see
   [Values on the command line](#values-on-the-command-line).
4. **Set `results`** to where a run's result appears, with `{{run_id}}` (default
   `results/{{table}}/{{run_id}}*`, relative to the study), and its format: a CSV row, a CSV time series with
   `reduce` (`{"overshoot": "max(roll)"}`), JSON with `json_keys` (`{"overshoot": "out.os"}`), any file the app
   reads (`loader`), or a `converter` command that prints one CSV row. A result is found by `run_id`, else by the
   run's input values.
5. **Run a round of 3** (set `next.batch` to 3), *Other ways to run ▸ Run the written files* in the Next runs step, and check that every run turns *done*.

What comes back is collected into `next/round_<k>/collected_<table>.csv`: add `next/round_*/collected_<table>.csv`
to each table's paths and every round's results join the ranking.

Optional: `status.failed_glob` (a file that marks a failed run), `status.timeout_s` (per round),
`local_workers` (run the command per run on this PC with N workers – the same path, without a farm).

### Values on the command line

A program that takes its inputs as arguments - `Program.exe -o <out_dir> -per 1 -perdata 2 azimuth 30 distance 1000`
- needs no parameters file (no `params_template` when the command names no `{{params_file}}`). With one command per
run (`submit_mode: "run"`, or on this PC), the command may use:

| placeholder | becomes |
|---|---|
| `{{azimuth}}` - any input column of the run, by its table's own name (parameters, scenarios, design choices) | the run's value: `30` |
| `{{run_index}}` | the run's number in the study: 1, 2, 3 … - unique in the whole study and kept with the run (a later round continues the count, *Re-run failed* keeps it) |
| `{{param_pairs}}` - an argument of its own | several arguments: `azimuth 30 distance 1000 wind 5` - in the order of the columns in *Columns and goal* (without one: the shared parameters in the study's order, then the run's other columns) |
| `{{param_count}}` | how many pairs `{{param_pairs}}` gives: `3` |

```json
"submit": ["C:/Sim/Program.exe", "-o", "{{results_dir}}", "-per", "{{run_index}}", "-perdata", "{{param_count}}", "{{param_pairs}}"],
"submit_mode": "run",
"pairs_exclude": ["seed"]
```

**A file for each variable.** A program that takes `cfg/scen.xml:distance 30` instead of `distance 30`: in *Columns and goal*, give the
file in the *File* column beside each input (`"sources": {"distance": "cfg/scen.xml"}` in the `launcher`
block). `{{param_pairs}}` sends the file before the name; the variable stays `distance` in the tables and charts, also when
a results file calls it `cfg/scen.xml:distance`. The path is sent as typed and looked for from the folder the program
starts in. The app says whether the file is there and, for an XML, whether it has the field and its value now; it never
changes the file. *Same file for all variables* copies one file to every variable; clear the box of a variable that is
sent by its plain name.

**The columns and the goal from a file, and as a template.** *Columns and goal ▸ Load / save* keeps the columns - their
roles, values, files and links - and the goal: the limits, what to optimise, the weights. Not the command. *Save the
columns to a file*, *Keep as a template* (offered in the same menu for every study; kept in
`~/.signalviewer/column_templates`), and *Load columns from a file*, which takes the place of the columns here (one
*Undo* brings them back). The file is a CSV you can write in Excel, a line per column
(`examples/run_envelope/columns.csv`):

```text
name,role,values,file,link,at_least,at_most,optimize,weight
azimuth,parameter,0:10:180,,,,,,
distance,parameter,500:250:3000,../model/config.xml,,,,,
wind,scenario,"0, 5",,,,,,
miss_m,output,,,,,30,min,3
flight_s,output,,,,,,min,1
```

Only `name` is required (no role: a parameter). Roles: `parameter`, `option`, `scenario`, `assumption`, `output`, `seed`,
`ignore`; `link` is a name shared by the parameters that move together. The last four columns are the goal:
`at_least` and `at_most` are a column's limits, `optimize` is `min` or `max`, `weight` counts once two outputs are
optimised. Lines with no name carry the rest, their text in `values`:

| `role` | `values` |
|---|---|
| `condition` | a condition on the inputs: `azimuth + wind < 170` |
| `requirement` | a condition of another form on the results: `miss_m * 2 < range_m` |
| `objective` | an expression to optimise instead of weighted outputs, `min` or `max` in `optimize` |
| `judge` | how each set is judged over the scenarios: `worst`, `mean`, `median`, `p90` or `best` |

Design choices and Monte Carlo are written as lines of their own by the app. A file without the goal columns (an older
one, or one written for the columns alone) leaves the study's goal as it is. A study file (`.svstudy.json`) can be loaded
too: its columns are taken, nothing else.

**A run by its number.** *Next runs ▸ Advanced ▸ Start each run by its number* (`"by_number": {"flag": "-sweep"}`)
starts each run as `Program.exe -sweep 7` only. The command is written as usual; before the round starts, all that
follows the program in it goes to `permutations/permutations.json`, in the folder the program starts in:

```json
{"7": "-o ../stat/round_1 -per 7 -perdata 3 azimuth 40 ../model/config.xml:distance 1500 wind 0"}
```

(`"format": "rows"`: `[["7", "-o ..."], ...]`; `"file"`: another place, `{{round}}` allowed.) An argument with spaces is in
quotes. The file holds the round that is running; every round's own list stays beside its results
(`round_<k>_runs.json`). It is for a program that reads such a file: one run is easy to repeat by hand, and a long list of
variables never meets the length limit of a Windows command line (about 32,000 characters). Not with a work folder per run.

`pairs_exclude` (in the `launcher` block) leaves columns out of `{{param_pairs}}` and `{{param_count}}` - e.g. a seed
passed by `-seed` of its own. A parameter outside its design-choice branch has no value and is left out too.

Numbers keep their full precision (`0.1` stays `0.1`, `1/3` is written `0.3333333333333333`), and a whole number is
written as an integer - `30`, not `30.0` - on the command line (a parameters file is written as before). A value is
always exactly one argument: spaces, quotes or `;` in it never split it and never reach a shell. The confirmation before
a round shows the command quoted as your system's shell would need it (`'a b'` on Linux and macOS, `"a b"` on Windows),
so an argument with spaces reads as one.

A column named like a built-in placeholder (`run_id`, `round`, `table`, `results_dir`, `run_index` …): the built-in
wins - `{{round}}` is the round's number - and the round's `submit.log` and `study submit` say so. The column still goes
into `{{param_pairs}}`; to pass it by name, rename it (in the table and in your program). An unknown name is an error
that names it and lists the names known.

*Try it with an example ▸ Your own program* (`examples/run_envelope/own_format.svstudy.json`) runs `own_program.py`, a
stand-in that takes exactly `-o <out_dir> [-mc N] [-seed S] -per <n> -perdata <k> name value …` and writes
`<out_dir>/statistics_<n>.csv` (with `-mc N`, a row per sample, each with its seed); its rows are matched to their runs
by their inputs.
*Try it with an example ▸ A program in a bin folder, some values in an XML* (`bin_xml.svstudy.json`) runs `bin/program.py`
with a program folder, a relative `-o` and `../model/config.xml:distance`; *A program started by its number* is the same
with `-sweep <n>`. `tools/own_exe/program.c` is that program in C, to build as a real `.exe` or to copy the reading of the
file from.

#### Monte Carlo on the command line

With a `monte_carlo` block in the study ([Monte Carlo](common-gains.md#monte-carlo); `study-set --mc`), three more placeholders, whole numbers:

| placeholder | per run (`mode: "per_run"` - one run per sample) | inside (`mode: "inside"` - your program draws the samples) |
|---|---|---|
| `{{seed}}` | the run's seed: `1` … `5` - the same seeds for every set | the base seed (the first of `seeds`) - the same for every set |
| `{{mc_index}}` | the seed's place among the study's seeds: `1` … `count` | - (an error: there is one run per set) |
| `{{mc_count}}` | `count` | `count` - how many samples to draw |

The owner's command line, per run:

```json
"submit": ["C:/Sim/Program.exe", "-o", "{{results_dir}}", "-mc", "1", "-seed", "{{seed}}", "-per", "{{run_index}}",
           "-perdata", "{{param_count}}", "{{param_pairs}}"],
"monte_carlo": {"count": 5, "seeds": "1:5", "mode": "per_run", "adaptive": {"top": 2, "up_to": 10}}
```

The seed column (`seed`, or the block's `column`) is **left out of `{{param_pairs}}` and `{{param_count}}` by
itself** while Monte Carlo is on - a seed is not a parameter, it goes by `-seed {{seed}}`; `pairs_exclude` is for
other columns. With Monte Carlo these names are Monte Carlo's: a run's column named `mc_index` or `mc_count` (or
`seed`, when the seed column has another name) is said like any built-in clash. Without the block nothing changes
(`{{seed}}` is then a column of that name, or a demo's seed).

**Inside**: change two things - `"mode": "inside"` and `"-mc", "{{mc_count}}"` - and raise `count` (one run per set
draws them all: 20 samples cost one run). The program writes **one row per sample**, each with its seed in a `seed`
column (`own_program.py` does); a program that writes no seed column gets its rows numbered in order 1, 2, 3 … per run,
so two sets' samples pair by their order. *More samples* for the leaders exist only per run.

*Try it with an example ▸ Your own program* runs per run out of the box: 4 sets x 2 winds x 5 seeds = 40 runs in round
1; *Run until a stop condition* then gives the 2 leading sets 5 more seeds each (20 runs) until the best is told apart from the runner-up,
then runs the envelope's next part (40 runs) - the study's stop. `study rank` and the study's report say the verdict:
*the best is better than the runner-up with 95 % confidence (difference … , 10 paired samples)*.

### When a farm's round ends

In *Next runs ▸ Advanced ▸ When the round ends* (a farm, or a wrapper: its time limit), each a key of the study file:

| | in the study file |
|---|---|
| *Time limit per round* - a run with no result by then counts as *no results* (a wrapper still running is stopped: its runs as failed), and the round ends | `status.timeout_s` |
| *The launcher's command returns*: **when the runs are done** (default) / **at once (the runs queued)** - `sbatch`, `job submit` | `submit_returns`: `"done"` / `"queued"` |
| *A file that marks a failed run* (relative to the study, `{{run_id}}`, `{{table}}`) | `status.failed_glob` |
| *Queue check* - a command that prints the jobs still queued or running | `poll: {"command": ["squeue", "-h", "-o", "%j"], "match": "{{run_id}}", "every_s": 30}` |
| *Cancel command for Stop now* | `cancel: ["scancel", "--name", "{{run_id}}"]` |
| *A result is whole after* - a result file whose size has not changed for this many seconds counts (only when its run's process is not the app's to watch: a farm, a wrapper) | `status.settle_s` (default 1) |
| *A file that marks a finished result* - written by the run after its result; when given, a result counts once its marker is there (no settle time) | `status.done_glob` |

*When the runs are done*: one command per run (`submit_mode: "run"`), a run with no result 2 s after its command
returned has no results - right for a launcher that waits for its runs, wrong for `sbatch`, which returns at once
(every run would be *no results* before the farm started it). *At once (the runs queued)*: the command's return ends no
run; the round ends when every run has its result or its failure marker, a run has left the queue with no result (the
queue check), at the round's time limit, or at *Stop now*. One command per table (`submit_mode: "round"`) that exits
with an error fails that table's runs with no result (nothing was queued).

**The merge runs once, when the round has ended** - not when the submit command returns: every run's process has
ended (on this PC, or the launcher waited for them), every run's result is in and fully written (its process ended,
else its file unchanged for `status.settle_s`, or its `status.done_glob` marker), the round's time limit, the queue
check, or *Stop now*. The round's report (`round_report.json`, *This round*) says why it ended - `ended.reason`:
`runs_ended`, `results_in`, `time_limit`, `queue_gone`, `stopped`. A merge program's round knows a run's result is in by
the run's id or its number (`{{run_index}}`, a program's `-per`: `statistics_7.csv`) as a whole number in the file's
name, else once the results folder holds as many whole result files written since the round started as the round has runs (`ended.detail`: `names` /
`count`). Looking at the round again never merges it again;
*Merge now* does (below).

The queue check runs without a shell in the round's folder, at most every `every_s` seconds (default 30, at least 1);
a run whose `match` text - default its `{{run_id}}`, also `{{table}}`, `{{round}}` and its columns - is no longer in
the command's output, and that has no result, counts as *no results* (2 s later: a result may still be on its way). A
check that fails (an exit code, a command not found) changes nothing and is noted in `submit.log`. Name each job after
its run (`sbatch --job-name {{run_id}} ...`), or a round's job after its table (`"match": "sv_{{round}}_{{table}}"`).

*Stop now* runs the cancel command (no shell, in the round's folder, its output in `submit.log`) for the runs still
waiting - once per run when it names `{{run_id}}`, else once per table - and the round ends: what has not come back is
*no results*.

Without a time limit and without a queue check, a run the farm loses with no failure marker keeps the round open until
*Stop now*: *Advanced* says so under the time limit. The app sets no limit of its own - a farm's round may rightly
take days - so set one longer than a round takes.

### How each run is started on this PC

*Next runs* begins with three rows - what really runs. A **?** beside each says what goes there, with an example made of
your own columns and program, the common mistake, and *Put it in*:

1. **Program** - your exe or script, typed or chosen with **Browse…** (a path with spaces needs no quotes). Each run
   starts in the folder it is in, and the row says whether the program was found there. The study file keeps the file's
   name in the command and the folder as `workdir.folder`; a folder under the study's is kept as `{{study_dir}}/bin`.
2. **Run 95** - the whole real line of the run selected in the table under it, with *Copy*. **Edit the command** opens the
   line it is made from, with its `{{...}}`, and what each became in this run. A whole command typed there is split by
   itself; *Paste a line that works* reads one with its values and asks what changes from run to run.
3. **Results** - the folder this round writes to and the files read from it; *Change* opens where they go, the files'
   names, and whether the folder is emptied before a round (the next section).

What would make the round fail is said at its row with a button that puts it right - a number or a folder that is the same
in every run (all would write over one file), a column the command does not send, a program that is not there - and the
run button is grey, with the reason, until it is right.

**Advanced**, one line under the table, holds the rest: *Run until a stop condition* and when it stops, how the rounds after
the first are chosen, in which scenarios each set runs, where it runs (this PC / a wrapper / a farm), the parallel
runs, limits and retries, how the results are read, a run by its number, other ways to run, and where the study file is. Closed, it says
what differs from the usual.

Three buttons above the command's field save remembering the format:

- **Start from ▾** - a ready command for your program, made from this study's columns: *Names and values after a count*
  (`Program.exe -o {{results_dir}} -per {{run_index}} -perdata {{param_count}} {{param_pairs}}`), the same *with a Monte
  Carlo seed* (a study with Monte Carlo), *One flag per variable* (`--azimuth {{azimuth}} --distance {{distance}} ...`),
  *A parameters file*, *A Python script*, *Each run by its number*. It replaces the command (Ctrl+Z brings yours back)
  and keeps your program. While there is no command yet, the ready ones are listed under the rows.
- **Insert ▾** - a placeholder by what it means (*The results folder of this round*, *All the inputs: name value ...*,
  *The run's number*, *One input ▸ The value of azimuth* ...), put in where the caret is.
- **From another study…** - the saved set-ups and other studies' files: tick *how it runs* alone to take its command, its
  program folder and its results folder (one Undo). A set-up of your own is saved with *Save ▾ ▸ A template*. The commands
  saved before under *My commands* are in the same list.

*Advanced* (this PC), each a key of the study file:

| | in the study file |
|---|---|
| *One at a time* / *In parallel: N* | `local_workers` (1 = one at a time; not set: every core but one) |
| *Time limit per run* - a run still going is stopped, counted as failed, and the log says so | `status.run_timeout_s` |
| *If a run fails: try again N times, then go on / stop the round* | `on_fail: {"retries": 2, "then": "stop"}` |
| *A work folder per run* (for programs that write beside themselves), kept or deleted after | `workdir: {"per_run": true, "keep": false}` |
| *Starts in* - the folder each run starts in: the program's, unless another is typed here (a program on the PATH that must start in its models' folder). Relative paths in the command count from it | `workdir: {"folder": "C:/Tools/bin"}` |
| *Results folder in the command* (under *Reading the results*): full path / relative - how `{{results_dir}}` is written, from the folder the program starts in; the results are in the same place either way (`C:/Tools/bin/stat` as the results folder gives `-o stat/round_1`) | `results.relative: true` |
| *Start in the program's own folder* (a program in a `bin` folder that reads files beside itself) - the command gives its full path; off: the round's folder | `workdir: {"in_program": true}` |

(*Start in the program's own folder* shows only in a study that has it - the program's row does the same.)

### The runs about to be sent

The heart of *Next runs* is the table under the round's bar: one row per set of the round about to be sent, a column per
input. A set's runs - every scenario, table and seed - go together: one tick for all of them, and the button's number is what
is sent. The arrow of a row opens its runs one by one; *Show each run* opens all. It is made for every way a round is
chosen, and nothing is written, saved or started by looking at it. The **full command of the selected run** (the first one
when none is) is above it.

The bar above it says how the round is chosen, how many sets and runs that is, and the values no round ran yet. **Values you
changed in Columns since the last round are what the next one runs** (*the values I typed*, with what was changed);
another way is one choice away. A round nothing came back from is made again of the values of now.

Before the round is sent you can change it:

- type in a cell to change a value - in a set's row, of all its runs; Enter goes down the column;
- untick a set, or a run of it, to leave it out, copy one, or add one with **+ Run**;
- **Export the runs** (a CSV: the run's number, its values, the whole command), change it in a spreadsheet, and **Import…**.
  The columns are found by name; the command is not read back, it is made from the values. With a `run` column a row
  changes that run, a row with no number is a new run, and the runs the file does not hold are unticked. A file with no `run`
  column goes by its order. An unknown or missing column is said, with its line, and nothing changes;
- **Back to the proposal** takes all the changes away; Ctrl+Z takes the last one.

The changes are this round's only: the values in Columns stay as they are, and the next rounds learn from the results as from any
others. They are saved in the study file (`next.edited_runs`) until the round is sent. If the proposal changes under them
(another way to choose, new results), they are not used, and the table says so. An empty cell, a word where the other runs
have a number, or the same run twice is said in its row, and the round does not start until it is corrected. A round of
more than 2,000 runs is shown and sent as it is.

A round of *my optimizer* is shown after **Ask my optimizer**: the program is not run by opening the page. Its answer is
kept (`round_<k>/optimizer_proposal.json`), and that is what is sent.

While the round runs, and after it, the same table shows how each run is doing: waiting, running, done, failed (with the
reason), its time, its log and its result file. The two buttons above it go between the last round sent and the next one.

What the rounds say is one line above the bar: the best so far with its star, which leads to *Results*. When runs of a round
did not come back there is no star: the line says how many, with *Why?* (the failed runs, each with its number, values and
reason) and *Go on without them*. A round whose rows came back with other inputs than were sent is not counted: the line
shows an example, and you choose *Count by number* or *Leave out*. Values that came back a little different are counted, and the
table keeps the value sent.

*Try one run* starts only the selected run and shows how it ended, what the program printed and the rows read
from its results, and offers the outputs it wrote that the study does not have (*Add them*); it goes to `next/try_run` (emptied before each try), so no round and no result changes. The app makes
the results folder when it is missing; a program needs only to write into it.

*Stop now* (beside *Stop after this round*) ends the runs going now; the rest of the round is not started.

A study whose runs start here one per run (`submit_mode: "run"`, not a wrapper, no `submit_returns` / `poll` /
`cancel` of a farm) and that sets no `local_workers` runs **the number of cores - 1** (at least 1) in parallel, so a
round never goes one run at a time by accident. `local_workers: 1` stays one at a time; a farm is unaffected.

More placeholders: `{{results_file}}` - the exact file the run should write (the results glob of that run, e.g.
`results/T1/<run_id>.csv`); `{{results_dir}}` - its folder; `{{envelope}}` - the round's `envelope.json`. That file is
the whole round in one place - `{study, round, table, round_dir, results_dir, envelope (as typed), scenarios, links,
pick, runs: [{run_id, run_index, ...values, params_file, results_file}]}` - for a wrapper that takes the round at once:
`sweep_wrapper.py --envelope {{envelope}}` runs its runs (`--expand`: every combination of the envelope as typed).

### Where the runs write, and which row is which run

In the card **3 The results** (a new study: next to the study, `*.csv`, asked before emptying). Where the
**study file** is, is said in *Advanced options* (*Copy path*; the rounds' folders are made beside it; *File ▸ Save the study* puts it in another folder - rounds already run stay where they are).

| | in the study file |
|---|---|
| *Results go to*: **Next to the study** (each round's own folder) / **In the program folder** (a sub-folder you name, one per round; the command gets it relative, as a program started in its `bin` expects) / **Other…** (a folder typed) | `results.dir`: `{{round_dir}}/results` / `{{program_dir}}/stat/round_{{round}}` with `results.relative: true` / as typed |
| *Folder* (under *Other…*) - placeholders `{{round_dir}}`, `{{round}}`, `{{table}}`, `{{study_dir}}`, `{{program_dir}}` (the folder each run starts in); relative to the study; a plain name typed in the panel gets a sub-folder per round (`stat` → `stat/round_{{round}}`) | `results.dir` (set, it replaces `results.glob`) |
| *Files* - any names (`statistics_*.csv`), one row or many per file, or one file for the whole round | `results.pattern` (default `*.csv`) |
| *Empty before a round*: ask / always / never - what exactly would be deleted there now (only the files of the pattern, and how many) is under the pointer, and in a line of its own when there is something to delete or the folder is never emptied | `results.clean` (absent: never) |
| how close a row's inputs must be to a run's (relative) | `results.match_tol` (default `1e-6`) |

Under the choice, **Round N writes to** shows the folder as a full path, resolved by the app for the next round before
anything runs, and how the command gets it when that is relative (`stat/round_3`). Nothing is rewritten when an older
study opens: a results glob, a plain name or a full path shows as *Other…*.

Each row is given to its run: the file is the run's `{{results_file}}` (the pattern with `*` made the run's id) ->
the run's id is in the file's name -> a `run_id` column -> its inputs, within `match_tol` (the closest run). A
`run_id` of your program's own (1, 2, 3 …) is kept as `program_run_id`; a row of no run is kept with `matched = 0` and
counted (*This round*). Emptying deletes only the files the pattern finds, and only in a folder inside the
study's folder, or in a folder per round elsewhere that this study made (it holds the round's `round_<k>_runs.json`; e.g.
`{{program_dir}}/stat/round_{{round}}`, inside the program's `bin`) - never the study's folder itself, one holding the
study file or the round's own files, and never files of someone else (said, with *Keep them and run* or cancel). A file
that cannot be deleted (open in Excel) stops the round before it starts. *Until converged* asks for its first round
only: with a folder per round it stops before a later one that already holds files. *Start over* moves the rounds' results folders aside too
(`stat/old_<date-time>/round_1`); nothing is deleted. The round's runs are kept beside its results too: `round_<k>_runs.json` (`envelope.json` with each run's
full `command`), never read as a result and never emptied; not written where your own merge program's pattern would find it. *Ask*: before a round the app shows the folder and how many files it holds; on the command line,
`study submit --clean` / `study loop --clean`.

### How the next round is chosen, and when the loop stops

In *Next runs*, the round's bar says what the round takes (round 1: the start grid, the first, a spread, where a condition
holds, all) or how it is chosen (later rounds), and how many runs that is. It has one main button, **Run N runs**, with *Try
one run* and *Run until a stop condition* beside it. Under it, folded: *Stop when*, *The rounds after it* (before round 1),
*Scenarios and envelope*, and *Other ways to run* (*Only write the files*, *Run the written files*). *Start over…* is beside
the rounds so far. Each a key of the study file's `next` block:

| *Chosen by* | in the study file |
|---|---|
| *the envelope's next part* - the first / a spread of the sets not run yet | `"strategy": "pool", "pick": {"how": "first", "n": 50}` |
| *near the best* (default) - the best sets, their edges and gaps | `"strategy": "near"` (or nothing) |
| *genetic* - each round bred from the best sets so far, every child a value of the envelope (for many runs a round) | `"strategy": "genetic", "genetic": {"population": 20, "mutation": 0.3, "elite": 2, "seed": 0}` (all optional) |
| *my optimizer* - ask / tell | `"strategy": "external", "external": {"command": ["python", "my_optimizer.py", "{{state}}", "{{out}}"], "snap": true}` |
| *a new envelope by hand* - this round's values edited in *Next runs* (`Kp: 1:0.5:3`; empty: as in the envelope), how many it takes; a value beyond the envelope asks to widen the envelope in *Columns and goal* first; kept in the round's record (`history[k].envelope`) | `"strategy": "manual", "manual": {"envelope": {"Kp": "1:0.5:3"}, "pick": {"how": "first", "n": 20}}` |

*My optimizer*: before each round the app writes `{{state}}` (`round_<k>/optimizer_state.json`: `names`, the envelope
as typed, each parameter's values or range, the conditions on the inputs, the goal, every run so far with its values,
`holds` and `score`, the sets `tried`, and `want` - how many the round wants) and runs the command (no shell, in the
round's folder); the command writes `{{out}}` - a CSV with a column per parameter, or JSON (a list of sets). The sets
are snapped to the envelope's values (`"snap": false`: as given), and those tried already or refused by the conditions
are dropped. `examples/run_envelope/my_optimizer.py` (plain Python) and `optuna_optimizer.py` (Optuna, installed by you).

*Genetic*: the genes are the values' places on the envelope's grid (a linked group is one gene), so every child is a set
of the envelope; the parents are the sets run so far, those that hold by their score before those that fail by how far
they fail; the best `elite` each give a child a step or two away, the rest come from two parents (a tournament of two,
each value from either, then 1-2 steps moved with the share `mutation`). A child tried already, or refused by the
conditions on the inputs, is bred again. The same `seed` gives the same rounds. The envelope needs a step on every
parameter (a continuous range is refused, with what to change). Several systems: the shared parameters are bred, each
child runs in every system's scenarios.

*Scenarios for each proposed point* (beside the number of runs in *Next runs*; `next.scenarios` in the study file) -
the same for every way a round is chosen (the envelope's next part, near the best, genetic, my optimizer, by hand, the
sets sent from a table):

| Choice | What runs | in the study file |
|---|---|---|
| **every scenario** (default) | each proposed point in every combination of the scenario values | nothing, or `{"mode": "all"}` |
| **one per point** | each point in one combination; the combinations taken in turn so each is run about as often (the same `seed` gives the same rounds) | `{"mode": "sample", "seed": 0}` |
| **chosen ▸** | each point in the combinations of the values ticked | `{"mode": "chosen", "chosen": {"drones": {"wind": ["5", "10"]}}}` |

The card says the cost before the round is sent ("8 points × 6 scenarios = 48 runs"), and a budget of runs is also
said as points. The scenario values come from *Columns and goal* (the plan), or else from the table's own scenario columns.
A **continuous scenario** (typed `range 0:15` in *Columns and goal*, or a numeric scenario column with more than 20 values)
gets `draws` common values (default 4, `{"draws": 6}`): the same values for every point and every round, so the points
stay comparable. With *one per point* or *chosen*, a set is judged on the scenarios it ran. With *every scenario*, a
set that misses some is flagged in the ranking and the Results ("3 of 6 scenarios") and *Run the missing scenarios*
sends one round of just those runs (`study next --missing`). Old study files have no `next.scenarios` and run every
scenario, as before. The envelope gets `scenario_mode`.

*Stop when* (`next.stop`, the first that holds; the envelope used up stops it too): `max_rounds`, `max_runs` (runs
done in all), `converge_pct` in `converge_rounds` (the best better by less than that share over that many rounds),
`target` (the goal's value reached with every condition held), `hours`. The loop says which stopped it. No `next.stop`:
the best unchanged for two rounds, 12 rounds at most (as before).

### Several outputs with weights

Optimise two outputs or more in *Columns and goal* and each gets a **Weight** (its share shown in %). The weights make
ONE score per run, and every round after the first goes by it:

- Each output is scaled from its best value to its worst, so outputs in different units can be added. The score is the
  weighted sum: 0 is the best on every output, lower is better.
- The scales are measured once, on the runs that meet the limits, and kept in the study file - measured again every
  round, the best score would move by itself and the rounds could not be compared. *Measure the scales again* measures
  them on the runs there are now.
- *Near the best*, *genetic*, the convergence check and the best set all use this score, and Results ranks the study's
  table by it. The Pareto front is a view of the same results; the next round goes by the weighted score.

In the study file the table's `objective` keeps the weighted outputs beside the expression made from them:

```json
"objective": {
  "expr": "0.75 * (miss_m) + 0.25 * (flight_s)", "sense": "min",
  "terms": [{"column": "miss_m", "direction": "min", "weight": 3},
            {"column": "flight_s", "direction": "min", "weight": 1}],
  "made": "0.75 * (miss_m) + 0.25 * (flight_s)"
}
```

`terms` gains `lo` and `hi` (each output's best and worst value) once the scales are measured, and `expr` is then written
with them. `expr` is still the one thing an engine needs (your optimizer, the command line); `made` is the expression as
the app made it - an `expr` written by hand since is the goal, and the terms are not read. Old study files open
unchanged. Example: *Try it with an example ▸ A program in a bin folder, some values in an XML*
(`examples/run_envelope/bin_xml.svstudy.json`): `miss_m` at most 30, the least `miss_m` (weight 3) and `flight_s` (weight 1).

**Renaming and deleting a column.** A column renamed in *Columns and goal* is renamed everywhere in the study: its
values, file, link, the conditions, the goal and the command's `{{name}}`. Deleting a column takes its own limits and its
part of the goal with it. In a study that already has runs see the next section.

### Changing the goal or the columns in the middle of a study

The next round always goes on. What happens to the rounds already run is said above the round's button
(*Next runs*), with the one thing each case needs from you:

| You change | The earlier rounds | The next round |
|---|---|---|
| **The goal**: what is optimized, a limit, the weights, *Judge each set by*, the scenarios ticked, the Monte Carlo statistic | Kept, and ranked again by the new goal: *The best set* is recomputed at once. The round box no longer shows the old goal's best, the Rounds table marks the first round of the new goal *another goal*, and the convergence chart draws only the new goal's rounds (the earlier ones are faint marks before a line *the goal changed here*). | Chosen by the new goal; "the best no longer improves" starts counting again. |
| The stop rule ***The goal reaches*** | The number belongs to the goal it was typed for (`next.stop.target_goal`). After the goal changed it is not applied, and the note says so. | Type a new number, or *use it for this goal*. |
| **A column's name** (study with runs) | Follow: the name changes in the study only. The files and your program keep theirs - the table's `rename` (`{"Kp": "P"}`) says which of its columns the study's name is, and the command keeps `{{Kp}}`. Nothing is run again, the goal is the same goal. | Sends the same names to your program as before. |
| **A new input** | Have no value for it. Type *Earlier runs were made with Kf =* (the value your program used; `tables[].fill`) and they are sets of the study again. Without it their sets are kept, never the best (reason: *made before Kf existed*). | Varies it. When neither the command nor its parameters file names it, a red line says so before a round is spent. |
| **An input removed** | Runs that differ only in it would be one set - the note says so and asks which of them to keep: *all*, or only those with one value (`tables[].only`: the others are left out, and a command that still names `{{Kd}}` gets that value). | No longer varies it. |
| **An input's values** (wider, narrower, moved) | Kept; a best outside the new envelope is still the best (it was run). | *Not run yet* counts the sets of the envelope of now. |
| **An output** that starts or stops being written | A run with no value for an output does not meet a limit on it and is not ranked by a goal on it (reason: *no value for noise*) - the same answer as Results. The note names the rounds that have no value. | - |

A role changed in *Columns and goal* of the study's table is the study's for an input it varies: change it in *What
varies, how to run* (the page says so) - the table and the study never count different sets.

In the file: `tables[].fill`, `tables[].only` and `next.stop.target_goal` are optional; older study files open
unchanged, and a round recorded before this (its goal kept as the objective and the limits only) is not "another goal".
From the command line `study loop` does the same: a weighted goal's scales are measured once and kept in the file, as
in the app.

### One table from the round, and its check

*Advanced options ▸ One table from* (`launcher.merge`): **the app** (default: every file of the results folder),
**the wrapper's file** (`{"by": "file", "file": "{{round_dir}}/sweep.csv"}` - one file your wrapper writes for the whole
round) or **my program** (`{"by": "command", "command": ["python", "{{study_dir}}/merge.py", "{{results_dir}}", "{{out}}"]}`
- run in the round's folder without a shell once the round's runs have ended, so name a script beside the study by
`{{study_dir}}`; it writes the table at `{{out}}`). Either way the
rows are matched to the runs as above and the result is `round_<k>/collected_<table>.csv` with `round`. A merge program
that fails (an exit code, or no `{{out}}`) ends the round: `round_report.json` has `merge_error` (what happened and
where its output is), *This round* shows it, and the loop stops with it; *Merge again* once it is fixed.

Each run's output goes to its own log, `round_<k>/logs/<run_id>.log` (submit.log keeps how each run ended and the end
of a failed run's log). *This round* shows every run live - waiting, running, done, failed (exit code), over its
time limit, no results - with its time and its log; *Re-run failed* sends those runs again (the others are kept);
*Merge now* (while the round runs, or after *Stop now*) / *Merge again* (once it has ended) - one button - merges the
results that are there now (your merge program runs too): on a round still running it is a snapshot - the report says
*partial* and lists the runs without a result (`no_result`), and the round's own merge still runs once when it ends.
A round ended by *Stop now* is *partial* too while some runs have no result; continuing the loop (*Run round N*, `study
loop`) first sends those runs again in the same round, then goes on.
`round_<k>/round_report.json`: sent, back, missing, failed (exit code, time limit), rows of no run, duplicate rows, the
outputs *Columns and goal* expects that no row has, why the round ended, the runs without a result, and the empty lines or rows of
empty cells the results files had (`skipped`: how many, in which file, at which lines - they are skipped; an empty cell
is a missing value; a file with only its header is a run with no result).
On the command line: `study merge drones.svstudy.json [--round K] [--json]`.

A run may answer with several rows - a Monte Carlo run writes one row per sample: every row is kept, in its file's order,
whether it was matched by its file's name, its `run_id` column or its inputs. A row that carries none of these is placed by its column of the run's number: with
`-per {{run_index}}` in the command, a column `per` (or `run_index`; not used when it disagrees with the rows whose run
is known - then it is the program's own counter). The number goes on from round to round, so it is never twice in the
whole table. Last, a row none of these placed
goes to the run whose number (`{{run_index}}`, a program's `-per`) is the one whole number in its file's name (the
report counts them: `rows_by_number`). A run whose result is in two files (written
twice, or sent again) keeps the rows of the newer file; the other file's rows count as duplicates. The results are read
in parallel and matched without a step per row (10 000 files of 100 000 rows in a second or two), and the system's whole
table (`next/collected_<table>.csv`) grows by the new round instead of reading every round again.

### The example, and study templates

![The envelope typed in Columns and goal - the values to run beside each input, the runs counted](images/68_sweeps_envelope.png){ .sv-shot loading=lazy }

*Help ▸ Examples ▸ an envelope run round after round* (`examples/run_envelope`, [the page](examples/sweeps.md#an-envelope-run-round-after-round))
is all of this on one study: `pid_run.py` plays your program (one JSON in, `statistics_<n>.csv` out), the envelope typed
in *Columns and goal*, round 1 then genetic rounds until the stop; `pid_wrapper.svstudy.json` is the wrapper's way
(`sweep_wrapper.py --envelope {{envelope}} --sim pid_run.py`, the wrapper's file as the round's table) with your own
optimizer; `merge_example.py` is a merge program. They run through `{{study_cli}} wrap script.py …`: the app's own
Python, none of yours needed.

![Try it with an example - the checklist above the steps after round 1, the best set in Results](images/70_sweeps_case.png){ .sv-shot loading=lazy }

**Try it with an example** (*Sweeps ▸ Run from the app*, and the welcome page's gallery under *Sweeps*) opens the same
PID model with one choice changed - one case per choice, written fresh into `~/.signalviewer/examples_work/cases/<case>`
so it starts at round 1 - and a four-line checklist above the steps: what to press, what you should see, what to press
next, and where your own program goes (its source one click away). The cases: how the runs start (one at a time, in
parallel, a wrapper that gets the whole round, the round as one `envelope.json`, your own program's command line with Monte
Carlo - a stand-in program, not the PID model), how the results come back (merged by a
program of yours, the results folder emptied first - asked, a run that fails on purpose), how the next round is chosen
(the envelope's next part, near the best, genetic, my optimizer, a new envelope by hand - each with its stop condition)
and design choices (a PID / LQR tree with a filter under PID, run from the app; the same as a finished table with empty
cells, recognised in *Columns and goal* by itself). Beside each choice in *Next runs*, **Try it ▸** opens its
case. From the command line: `signalviewer-cli study-example` lists them, `study-example <case> --out <folder>` writes
one, `study loop <its study> --yes --local` runs it to its stop.

*File ▾ ▸ Save the study as a template…* keeps a study run from the app - its columns, goal (weights included), how it runs and how the
next round is chosen, without its rounds - in `~/.signalviewer/study_templates`, with the scripts it runs from its folder
(`{{study_dir}}/…`). *Sweeps ▸ Run from the app ▸ From a template ▾* starts a new study from one (the example's two
studies are there too); when it is saved, those scripts are written beside it (never over a file already there). Not
the table templates (*Save as a template…*: a table's roles and view).

## A sweep wrapper on this PC

Between "one run per command" and a farm: a **wrapper** gets the whole round and runs your simulation once per
set of inputs. `examples/smart_sweep_demo/sweep_wrapper.py` is one to copy (Python, standard library only):

```json
"launcher": { "submit": ["{{study_cli}}", "wrap", "{{study_dir}}/sweep_wrapper.py", "--list", "{{params_files}}",
                         "--sim", "python my_sim.py {params}", "--workers", "4"],
              "submit_mode": "round", "run_as": "wrapper", ... }
```

`run_as: "wrapper"` runs the round's command on this PC in the background (the app keeps showing the results as
they come), as a process of its own - `{{study_cli}} wrap` too: *Stop now* ends it with the runs it started, and the
round's time limit (`status.timeout_s`) applies to it. Once the wrapper has ended, a run with no result has failed
(the wrapper's exit code was not 0) or has *no results*, and the round ends. Your simulation reads one JSON file (every input of one run, and `"out"`) and writes one CSV row there.
In the app: *Next runs* → *Advanced options* → **A wrapper on this PC**, and *Put the example wrapper beside the study*. The same
wrapper runs without the app – the inputs as `name: values` lines, MATLAB-style ranges:

```bash
python sweep_wrapper.py --spec grid.txt --out sweep.csv        # grid.txt:  Kp: 0.5, 1, 2:0.5:4   wind: calm, gusty
python sweep_wrapper.py --inputs runs.csv --out sweep.csv      # or a table, one run per row
```

The smart-sweep demo runs its rounds this way; its folder's README says how to run it by hand.

## Run the interesting ones again, with a recording

Most runs of a sweep write only their summary row. To look inside a few of them, run those again with a recording:

1. **Let your simulation write one when asked.** Add a field to the parameters template, e.g. in JSON
   `"record": "{{round_dir}}/record/{{run_id}}.csv"`; your simulation writes its whole time series there when the
   field is not empty (CSV or any format the app opens), besides its summary row as always.
2. **Pick the runs** - the rows, a group or a set - into *Next runs → the re-run list* and send that round the
   usual way (this PC, the wrapper or the farm). The template fills `{{run_id}}` per run, so each recording is named
   after its row.
3. **Open them together**: *Recordings → Open* on the round's `record` folder, or tick their rows in Sweeps' data
   table → *Open n in Recordings* (or a set's details → *Open its n recordings*) when the table has a column with
   each run's recording path - have the simulation write that path into its summary row too.

A summary row that comes back different (noise, another version of the simulation) is a new round's row - the
first one is kept, as every round's rows are.

## In the app and on the command line

Open the study (*Sweeps → File ▾ → Open a saved study*): **Next runs** shows the runs the next round will send. Under *Other ways to run*, **Run the written files** shows the exact command once per session, runs it, and shows each run under it as
*submitted / done / failed / missing*. *Only write the files* writes the runs the table shows
(`next/round_<k>/`) and runs nothing - for a launcher you start yourself.

```bash
python -m signalviewer.study pool   drones.svstudy.json --pick first --n 20   # the envelope's count; what round 1 takes
python -m signalviewer.study submit drones.svstudy.json [--yes] [--clean]   # shows the command; asks unless --yes
python -m signalviewer.study merge  drones.svstudy.json [--round K]          # the round's results merged now; its check
python -m signalviewer.study wait   drones.svstudy.json             # 0 all done, 4 some failed, 5 timed out
python -m signalviewer.study loop   drones.svstudy.json --yes --max-rounds 5 [--local] [--strategy genetic]   # as next.strategy
python -m signalviewer.study wrap   pid_run.py params.json            # any Python script with the app's own Python
```

From the Portable: `SignalViewer.exe study …` (no Python needed).

**Safety:** the command comes only from the study file you saved; nothing from a table or a result becomes a
command; there is no shell; the app listens only on this computer.

**Try it without a farm:** `tools/launcher_mock.py` reads the parameter files (XML or JSON), runs the toy drone
model (or `--exe your_sim.exe`) and writes the results; `--fail-rate 0.1` fails some runs on purpose.

**HPC Pack directly** (not verified – no cluster was available): `tools/hpc/run_one.ps1` is one task of a
parametric sweep job - run N of the round from its `envelope.json`, or line N of `params_files_<table>.txt`
(`-List`), run with the parameters file the app wrote for it; a run that fails leaves `failed/<run_id>.failed` in the
round's folder (`"status": {"failed_glob": "next/round_*/failed/{{run_id}}.failed"}`). `tools/hpc/submit_round.ps1` is
the submit command for one table (`submit_mode: "round"`, `submit_returns: "queued"`): a job named
`sv_{{round}}_{{table}}` with one task per run; its comments give the `cancel` and `poll` (`job list`) settings.

**Slurm** (not verified either): `"submit": ["sbatch", "--job-name", "{{run_id}}", "run.sh", "{{params_file}}"]`,
`"submit_mode": "run"`, `"submit_returns": "queued"`, `"poll": {"command": ["squeue", "-h", "-o", "%j"]}`,
`"cancel": ["scancel", "--name", "{{run_id}}"]`.
