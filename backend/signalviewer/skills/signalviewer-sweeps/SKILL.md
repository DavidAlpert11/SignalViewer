---
name: signalviewer-sweeps
description: Work with many runs in Signal Viewer (Sweeps) - make one results table from a folder of recordings (a row per run, parameters from file names, measures), find which parameter sets meet every condition in every scenario and the best of them (judged by the worst case, mean, median, p90 or best), new columns from formulas, groups, design choices nested to any depth (the best set per branch), find what sets the runs whose result differs apart, study a choice across a column's values, and run a study round after round headless (the space, round 1, every next-round engine, the run mode, the stop). Use when the user has a parameter sweep, a Monte Carlo, a test matrix or tuning runs.
license: MIT
---

# Many runs (Sweeps)

Find the command as the `signalviewer` skill says. A results table has **one row per run**: the inputs (parameters
the user chooses, scenarios they do not), and the outputs (results). CSV, Parquet or Excel, or a folder of them.

## Steps

1. **From recordings to a table** (when the runs are recordings, not a table yet):

   ```bash
   signalviewer-cli summarize logs/ --measures measures.json --pattern "kp_{kp}_wind_{wind}" --out table.csv
   ```

   `measures.json`: `{"measures": [{"name": "max roll", "signal": "ATT.Roll", "op": "max", "where": "Mode == 1"}]}`;
   ops: max, min, mean, rms, std, range, first, final, at (with `"t"`), argmax, argmin, overshoot, settle. The
   pattern reads the parameters from the file names. A recording with a checks file adds its verdict columns.
2. **Read the table with no question asked:** `signalviewer-cli report --auto --sweep table.csv --out round.html` - the
   best set by its worst case, what moves each result, failures, what to try next. When it says *Nothing here was judged*
   (no column was recognised as a parameter), name the columns in step 3 - it is not an "all is well".
3. **Which sets meet the limits:** write the question and ask:

   ```json
   {"conditions": [{"column": "overshoot_pct", "op": "<=", "value": 15, "mode": "all"}],
    "combine": "and", "goal": {"column": "energy_wh", "direction": "min"}}
   ```

   `signalviewer-cli sweep table.csv --question question.json --top 5 --json` - how many sets meet every condition
   in every scenario, and the best. A study saved by the app (`.svsweep`) is a question too. Exit 1: none meets the limits.
   The same without a file, flag by flag (on top of `--question` when both are given):
   `signalviewer-cli sweep table.csv --goal energy_wh:min --judge mean --condition "overshoot_pct <= 15" --json`.
   - `--judge worst|mean|median|p90|best` - how a set's goal is judged over its scenarios (default: its worst case;
     say which one you used). `--condition "COL OP VALUE @ 80%"`: held in at least 80 % of the combinations.
   - `--derive NAME=FORMULA` - a new column per run (`roll_rad=deg2rad(roll_deg)`, `mean(a, b)`, `hypot(x, y)`,
     `wrap180(yaw)`); the raw column is never changed. `--where FORMULA` keeps only the runs where it holds.
   - `--role COL=param|hold|output|ignore` when a column was guessed wrong (`hold` = a scenario: every value must hold);
     the roles used are in `roles` (and `roles_from`: the study that keeps the table, when there is one). A name the
     table does not have is an error (exit 2).
   - Several tables: `signalviewer-cli sweep A.csv B.csv C.csv ...` - compared; `by_table` has each one's sets, how many
     meet the limits and its best (a column `_source` says the table; it is never a scenario).
   - `not_every_scenario` in the answer: no set (or not every set) ran in every scenario, so `counts.holding` is not
     the finding. Say `holding` of it (sets that meet the limits where they were measured) and the best at each scenario (`each`);
     do not name one best over all, nor a "worst case". `left_out`: inputs that vary and are not used, and where the
     best was measured - say it with the best.
   - Monte Carlo: a column named `seed`, `mc`, `mc_index` or `iteration` is the seed (role `mc_seed`, not a
     scenario): a set's samples in one scenario are judged together first - `--mc-statistic mean|median|p90|worst`
     (default mean; a condition must hold in that share of the samples: worst all, p90 90 %, mean / median half),
     then `--judge` across the scenarios. Say the statistic you used.
   - `--group NAME=FORMULA` (over parameters and outputs) - each group's count, holding, best and outputs beside
     All's; `--export sets.csv` writes every set with its verdict, goal, rank and a column per group.
4. **Design choices** (a "hyper-parameter": controller PID or LQR, each at its own best tuning; nested to any depth):
   `signalviewer-cli sweep table.csv --options auto --goal err:min --json` - the tree recognised in the table (a
   column empty exactly where another has certain values belongs under them), the best set within each branch
   (in every scenario, as always), each option's best child and the price of the others. `--options tree.json` gives
   the tree: `{"column": "controller", "values": {"PID": {"params": ["kp"]}, "LQR": {"params": ["q"]}}}`.
5. **Why some runs differ:** `signalviewer-cli why table.csv --result COLUMN [--rule "> 5"] --json` - the columns
   that separate those rows, then the ones that lean, with the odds of chance.
6. **Across a column** (payload, wind - a value not known in advance): `signalviewer-cli sweep-across table.csv
   --question study.svsweep --column payload_kg --out across.html` - the set chosen for each value tried at the
   others, and a robust choice. `--json` for the numbers.
7. **Run the runs, round after round** (a study file, `.svstudy.json`). It runs programs: ask the user before
   `study-loop` / `study-submit` on their own study (`--yes` is their yes, not yours; without it nothing runs); the
   built-in examples run the bundled model only. A study runs in one program at a time: refused with "Not started: ... is
   running round 5", tell the user and wait (`study-status`) - do not delete the lock file. The user may have the study
   open in the app: it shows what you change by itself, and both sides' changes are kept.
   - **The user has a command line that works** - the whole path is *Worked path 1* below. **They have tables** - *Worked path 2*.
   - Start from an example: `signalviewer-cli study-example` lists them; `signalviewer-cli study-example NAME
     --out DIR --json` writes one fresh (its study path in `path`).
   - Read it: `signalviewer-cli study-show STUDY --json` - the space, round 1, the next round's engine, the run, the
     stop, the judge, the design choices and each branch's best, the rounds done, the best set; `head` (the page's headline),
     `computed_on` and `warnings`.
   - Columns, goal and limits: `signalviewer-cli study-set STUDY --column miss=output --goal miss:min --condition "time <= 25"`
     (`--column azimuth=param:20:5:80`, `--column wind=hold:0,5,10`, `--rename A=B`, `--remove A`, `--file A=config.xml`,
     `--link A,B`, `--only-where "distance > azimuth * 10"`; several goals with weights: `--goal miss:min:3 --goal time:min`).
     Several goals: one best by the weights is the default; `--best front` looks for the whole front instead - several good trade-offs,
     none better than another in everything (the runs spread along it, the weights only choose the star; `--best one` goes back).
     The answer has `checks` (each a `code`, a `level` and its words), `ready` and `counts`. `study-help FIELD --study STUDY
     --column C` says what goes in a field, with an example of the study's own.
   - Before any round: `signalviewer-cli study-preview STUDY --json` - the sets, the exact commands, the folders, what is
     missing; exit 1: not ready, say why. One run first: `study-try STUDY --yes` (`outputs_found`: the results it wrote
     that the study does not have; `--take-outputs miss,time` adds them).
   - The space (Columns and goal) and the round (Run): `signalviewer-cli study-pool STUDY --pick spread --n 20 --json`
     counts them; `signalviewer-cli study-set STUDY --space "Kd=1:1:15, 18" --space wind=0,5,10 --start-pick spread
     --start-n 20` changes them.
     A list of numbers (`--space "kd=0.2,1"`) is searched at those values only: after the rounds say "kd was tried only at
     0.2 and 1" when that is so, and offer `study-set STUDY --between kd` (numbers between them too, whole numbers where
     the list holds only whole numbers; `--listed kd` takes it back). A range is searched between its values already.
   - The next round's engine: `signalviewer-cli study-set STUDY --strategy pool|left|near|genetic|external|manual`
     (`--pick` / `--n` for pool; `--hand "Kd=5:1:9" --hand-pick spread --n 6` for manual; `--optimizer "CMD
     {{state}} {{out}}"` for external - none: the example optimizer).
   - How runs start: `--run-on pc --workers 1` (one at a time) / `--workers 4` (in parallel); `--run-on wrapper
     --command "..."` (one command gets the whole round: `{{params_files}}` or `{{envelope}}`); `--merge-by
     app|file|command`; `--results-dir`, `--clean always`.
   - A program that takes its values on the command line (no parameters file): `--run-on pc --command "prog -o
     {{results_dir}} -per {{run_index}} -perdata {{param_count}} {{param_pairs}}"` - `{{param_pairs}}` is `name value
     ...` of the run, `{{run_index}}` its number in the study (a result column named like its option, `per`, tells each row's
     run), `{{azimuth}}` one column by name; `--set
     launcher.pairs_exclude=["wind"]` leaves columns out (with Monte Carlo on, the seed is left out by itself: pass it
     by `-seed {{seed}}`). A program that takes `file.xml:distance 30`: `--set launcher.sources={"distance":
     "cfg/scen.xml"}`. One in a `bin` folder: `--set launcher.workdir={"folder": "C:/Tools/bin"}`, and `--set
     launcher.results.relative=true` for a relative `-o`. `study-example own_format` is one, with Monte Carlo per run (`-mc 1 -seed {{seed}}`);
     `study-example bin_xml` one in a `bin` folder. A program started as `Program.exe -sweep 7` that reads its command from a
     JSON file: `--set launcher.by_number={"flag": "-sweep"}` (the command is still written in full).
   - Farm: `--run-on farm` writes `launcher.submit_returns: "done"` (a farm's launcher that returns when its runs are
     done); without a farm key a command per run would run as a pool on this PC.
   - The stop: `--stop-rounds N`, `--stop-converge N [--stop-converge-pct P]`, `--stop-target X`, `--stop-runs N`,
     `--stop-hours H`, or `--no-stop`. A set number instead: `study-loop STUDY --rounds 5` (exactly 5 rounds, also
     when nothing gets better; a target and hours still stop) or `--total-runs 2000` (the last round smaller); saved in
     the study with `--set next.run=rounds --set next.rounds=5` (or `runs`, `next.runs`). Several smaller rounds find
     more than one big one (152 runs: 4 rounds of 38 beat 1 of 152). The judge: `--judge mean`. Design choices: `--options auto|tree.json|none`,
     `--drop-branch "controller=LQR"`, `--branch-rule 20,3`. Any other field: `--set next.genetic.population=40` - a field no study has, a wrong kind
     of value or a path into a list is refused (exit 1, the file unchanged) with the flag to use.
   - Scenarios for each proposed point (every engine): `--scenarios all` (the default: each point in every
     scenario), `--scenarios sample` (one per point, taken in turn - cheaper, each set judged on what it ran),
     `--scenario-values wind=5,10` (only those; implies `chosen`), `--draws 6` (common draws of a continuous
     scenario), `--scenario-range wind=0:15` (declares one). `study-show --json` says `next.scenarios` with
     `runs_per_set` - say the cost (points x runs per set) before a loop. Sets that miss scenarios:
     `signalviewer-cli study-next STUDY --missing` makes a round of just those runs.
   - Monte Carlo (each set judged over random samples, the same seeds for every set): `--mc 20` (samples per set; 0:
     off), `--mc-seeds 1:20`, `--mc-mode per_run|inside` (one run per seed, `{{seed}}` `{{mc_index}}` `{{mc_count}}`
     on its command line; or one run per set given `{{seed}}` (the base seed) and `{{mc_count}}`, that writes a row per
     sample with its seed), `--mc-statistic p90`, `--mc-adaptive 5,100` (while the best and
     the runner-up cannot be told apart, more seeds for the best 5, up to 100 each). Say the cost: runs per set
     (`study-show`) x the samples. `study-rank STUDY` says each leader's 95 % interval and whether the best is
     better than the runner-up with 95 % confidence (paired on the same seeds) or cannot be told apart yet;
     `study-next STUDY --samples` makes a round of more samples for the leaders only.
     A round taken out of the calculation (`study-rounds`): what it ran is not sent again by itself - `held` {runs, sets, rounds} in
     the answer of `study-next`. Ask the user before `--again`: long runs would be made twice.
     After a round that was a spread: `study-next STUDY --left --dry-run` says how many typed combinations were never sent, `--left`
     sends them - before looking closer: the best may be among them.
     *Look closer around the best*: `study-next STUDY --around best --dry-run` says what it would run, input by input (values
     beside those typed too); an input that can take only the typed values: `--not gain`. Without `--dry-run` it is the next round.
   - Run until done: `signalviewer-cli study-loop STUDY --yes --local --timeout 600` - round after round to the study's
     stop (exit 3: nothing left to propose, 4: some runs failed). Then `study-show STUDY --json` for the best.
   - The goal or the columns changed between rounds: the next round still runs. `study-show STUDY --json` says what
     it does to the earlier rounds in `mid_study` (absent: nothing changed) - `goal_changed_after_round` / `goal_was`
     (earlier rounds are ranked again by the new goal; the stop's convergence counts from there), `target_ignored`
     (set it again: `study-set STUDY --stop-target X`), `added` (an input the earlier runs were not given: their
     sets are out of the best until the study file says the value they had, `tables[].fill: {"Kf": 0}`), `removed`
     (`tables[].only: {"Kd": 8}` keeps the earlier runs of one value), `empty` (an output with no value in some
     rounds: such a run never meets a limit on it and is not ranked by it), `unsent` (inputs the command does not
     carry - fix the command before a round). Tell the user; do not edit `fill` / `only` without asking.
   - A round on a farm (results come back over hours): the study merges it once, when it has ended - its report's
     `ended.reason` says why (`results_in`, `time_limit`, `queue_gone`, `stopped`, `runs_ended`). To see what has
     come back so far: `signalviewer-cli study-merge STUDY --json` - `partial: true` while it runs, `no_result` names
     the runs without a result, `skipped` the empty lines or rows a results file had.

## Worked path 1: a command line that works

The user pastes `Program.exe -o stat/round_1 -per 7 -perdata 3 azimuth 40 ../model/config.xml:distance 1500 wind 0`,
run from `C:/Tools/bin`.

```bash
signalviewer-cli study-new C:/work/tune.svstudy.json --in C:/Tools/bin --from-command "Program.exe -o stat/round_1 -per 7 -perdata 3 azimuth 40 ../model/config.xml:distance 1500 wind 0" --json
```

1. Read `understood` to the user in a line (what is the run's number, the results folder, the inputs) and ask what
   `unsure` and `ask` say. The results folder's row says the real folders of rounds 1 and 2 (`args.first`, `args.second`). **Always ask of each input that will vary: is it chosen (`param`), must the result hold in
   all its values (`hold`), or is it assumed (`assume`: they plan by one value and it may turn out otherwise)?** Never decide it yourself. A row read wrong: `--correct 3=fixed`.
2. Their answers: `study-set STUDY --column azimuth=param:20:5:80 --column wind=hold:0,5,10 --json`. An assumed input: `--column
   payload=assume:80,100,120 --set assumed.payload=100`. A value they would rather take, for a reason that is not a result: `--set prefer.gain=1`.
3. `study-preview STUDY --json`: say how many runs that is and show the first command. Ask before running anything.
4. `study-try STUDY --yes --json`: one run. Offer `outputs_found`; then `--take-outputs miss,time`.
   After a round too: with nothing new to run, a run already sent is tried again.
5. `study-set STUDY --goal miss:min --condition "time <= 25"` (a result that came back with a round is taken as a column by
   itself), then `study-loop STUDY --yes --max-rounds 1 --json`.
   Later rounds: the same command again (exit 3: nothing left in the values typed - offer finer ones).
6. The answer (`study-loop`, `study-show`, `study-rank`, `study-rounds`): the best with `computed_on` and `warnings`.
   **`runs_missing` or `round_not_matched`: there is no final best** - say "x of y runs came back", then the best so far.
   A round that should not count: `study-rounds STUDY --not-counted 1`; exactly these: `--count 1-5,9` (`--count all`:
   every round again); failures the user accepts:
   `--go-on-without 2`; every round in one file: `study-rounds STUDY --out all.csv`.
   Older results in a file: ask the user whether they are of the same program and version, then `study-add-table STUDY
   old.csv --as join --dry-run` (counted with the rounds) or `--as compare` (beside them; also when not sure). Exit 2: it
   lists questions (units, an input the file lacks) with the flags that answer them - ask the user, never guess.
   **What it means: `conclusion`** in `study-show`, `study-rank` and `sweep` (`--json`) - the page's own. Say its sentences
   (`text`) in this order: `best.judged` (what it was judged on), `places[].said` (solid, or on a single value), then
   `assumptions[]`, `preferred[]`, `said[]`. `state` is not `ok`: there is no final best yet (`luck`: it may be chance; `missing`:
   runs did not come back; `none_holds`: say `closest`). Never call a place solid unless `stands` is `solid`.
   The decision is the user's: `study-choose STUDY best --why "their reason, in their words"` (or `gain=2,delay=0.1`).
   `never_sent` in the warnings: a scenario value was added after some rounds. While its `star` is false there is no best to
   name; the next rounds complete the best so far by themselves, `study-next STUDY --complete` only them.
   To show what happens inside a run: `study-record STUDY --top 2 --record-value "../model/config.xml:record=1" --yes --json`
   (or `--sets azimuth=60,distance=1800`, `--record-words=-record`): the same runs again with a recording, no round; the answer
   has each one's `files` and `same_as_before` (false: the program does not repeat itself, or it changed - say so). No file
   found: ask the user where the program writes it, `--written-to "../logs/flight_{{run_index}}.bin"`.
   **"Why are these two runs different?"** `study-why STUDY --runs 12,31 --plan` says what differs between them and how
   many runs it takes (2 per input that differs and 2 more, and up to `more` on top to check a name or when results scatter - say both; `--output NAME`: another result than the goal), then
   `study-why STUDY --runs 12,31 --yes --json` runs mixtures of the two. Say `said.en.head`, `whose` and `lines` as they
   are - never "certain" - with `ran`, and what was not tried; `stale` (the program or values changed since): say it.
   "Matters only together", "either one is enough" and "nearly cancel" are not "did it". `changed`: A or B did not come
   back, something outside the inputs changed; `cannot_tell`: the gap is inside the scatter between seeds, single runs land
   far off, or too few seeds gave a result. `no_repeat`: the program gave something else for the same values. One input differs: it is not checked until run (A and B again). The answer stays in the study
   (`study-why STUDY`: the kept ones).
   Two studies (another version of the program, other ranges, another limit): `study-compare STUDY other.svstudy.json --json` -
   `differs` (only what differs), each one's `best`, and `verdict`. Name a better one only when `verdict.better` says it; `verdict.why`
   is why not - then say `by_first`: both judged by the first study's limits.
7. Keep it: `study-setup save STUDY tuning` (columns, goal, run - no rounds); another study: `study-new
   other.svstudy.json --setup tuning`; part of it into one that is there: `study-setup use STUDY tuning --parts goal`.
   For their boss: `study-report STUDY --out page.html` (or `.pdf`, `.docx`; `--lang he`, `--name "..."`, `--how` with
   how it was done) - the very page the app shows: choose first (`study-choose`), else it says that nothing was
   chosen. `--mine "..."`: the user's own conclusion, in their words (never yours; not given: the one they wrote in
   the app). A choice that is not solid has *What is known of it* in place of *Why it can be trusted*: say so before
   they send it. The whole report of the study, its set-up and rounds: `--full`.
   To send the study to someone: `study-pack STUDY study.zip` (`--no-results`: as before its first round). Tell the
   user every `not in it` and `only on this computer` line it prints.
8. Stop a loop that runs elsewhere (the app, another terminal): `study-stop STUDY` (after its round), `--now` (at once).
   What the app runs in the background: `study-running` lists it; `study-running ID --priority free --pause` (also
   `--runs`, `--cores-per-run`, `--go-on`, `--stop-now`) changes how it runs. `study-running --history`: what ran in the last 30 days
   and how it ended (`study-running aim --history`: with *aim* in its name or folder). `study-running --notices off`: no notice when a study
   ends; `--at-end-run "COMMAND" --yes`: a command of the user's run when one ends - only when they ask for it, in their words.
   On another computer that sees the study's folder: `study-computers list`; `study-loop STUDY --on NAME --yes` starts it there and
   returns, `study-running` shows how it goes, `study-stop` stops it. Adding one (`signalviewer-cli study-computers add NAME --ssh ADDRESS --here FOLDER --there FOLDER`)
   needs an SSH key the user set up: never ask them for a password or a key, and never change their SSH settings. `study-computers take-back
   STUDY --yes` only when the user says that computer is off.

9. A night of runs: a round that was cut off (the app or the PC closed) goes on with the missing runs only - the same
   `study-loop` again. Its first five runs failed alike: it is paused (`study-loop` says so on stderr) - show the user the
   reason; `study-stop STUDY --go-on` or `--now`.

## Worked path 2: some tables of results

1. `signalviewer-cli sweep A.csv B.csv C.csv --goal fuel:min --condition "overshoot <= 15" --json` - `roles` is how
   each column was read: say it to the user, and correct with `--role wind=hold`. `by_table`: each one's best.
2. `not_every_scenario` or `left_out` in the answer: say it with the best (step 3 above).
3. To run more from one of them: `study-new more.svstudy.json --from-table A.csv --role wind=hold --role fuel=output --json`
   (`guessed` says why each column was read so), then the command: `study-set more.svstudy.json --command "..."`, and
   go on from 3 of path 1.

## Try it

```bash
signalviewer-cli sweep examples/sweeps/drone_tuning.csv --question examples/sweeps/drone_tuning.svsweep --top 3
signalviewer-cli sweep examples/sweeps/drone_tuning.csv --goal energy_wh:min --judge mean --condition "overshoot_pct <= 15 @ 80%" --top 2
signalviewer-cli why examples/sweeps/drone_tuning.csv --result overshoot_pct --top 3
signalviewer-cli study-example one_at_a_time --out try_study
signalviewer-cli study-set try_study/one_at_a_time.svstudy.json --strategy genetic --stop-rounds 2 --workers 4
signalviewer-cli study-loop try_study/one_at_a_time.svstudy.json --yes --local --timeout 120
signalviewer-cli study-show try_study/one_at_a_time.svstudy.json
signalviewer-cli study-rounds try_study/one_at_a_time.svstudy.json --out try_study/all.csv
signalviewer-cli study-report try_study/one_at_a_time.svstudy.json --out try_study/report.html
signalviewer-cli study-compare try_study/one_at_a_time.svstudy.json examples/run_envelope/pid.svstudy.json
signalviewer-cli study-help values --study try_study/one_at_a_time.svstudy.json --column Kp
```

## Tell the user

How many sets meet the limits out of how many, the best (its values and goal) and how it was judged (worst case, mean...),
which condition limits the rest, and the command. With design choices: each branch's best and the winner's margin.
After a loop: the rounds run, why it stopped, the best set. Say plainly when nothing meets the limits and which condition is
closest.
