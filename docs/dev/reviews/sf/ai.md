# Can a user's AI agent operate all of Sweeps?

> Files named here that are no longer in the tree (finished briefs, sketches, reviews): `git show 087c21c:docs/dev/<path>`.

App 1.62.0, repo at `a69ef74`. *Seen* = I ran it. *Read* = source only. Part 1 used the guide, `--help`, the skill, `docs/agents.md` and the MCP tool list (40 tools) only.

**Short answer: no.** Once a study file exists, an agent can run rounds and read them. It cannot start a study, set the goal or limits, save a set-up, or report on a study. For ready tables, the first answer is an error or misleading.

Task A was finished only by copying an example and hand-writing the `tables` JSON. Its last part (save the set-up, start another) has no command. Task B gave an answer after guessing the roles; the report was not possible.

## Most important

1. **The page and the CLI lose each other's rounds** (*seen*, real clicks).
   - The study was open in the page and the CLI ran round 5. The page kept showing 4 rounds, still after 8 s and a focus event.
   - I changed azimuth's values in the page and clicked *Run round 5*. The page saved its old copy: round 5 left the study's history, and the CLI's new hand envelope was gone.
   - The page then listed a round 5 with "Sent 408", from the leftover progress file, and "nothing left to try". The four rows still count in "154 of 204".
   - The next round takes number 5 again and the same `stat/round_5`, which `clean: always` empties (*read*).
   - With no unsaved edit in the page it was safe: clicking *Run* picked up the CLI's round.
   - The reverse: the CLI reads the file, so it does not know of unsaved edits in the page.
   - `busy()` is a thread table inside one process, so the app and the CLI can both run a loop on one study (*read*, `loop.py:43`).
2. **No way to create a study.** `study-set` on a new path: "[Errno 2] No such file". On `{}`: "'azimuth' is neither a parameter nor a scenario of the study (they are: )" (*seen*). There is no flag to add, remove or rename a column, or set a role.
3. **No goal and no limits.** `study-set --goal` is "unrecognized arguments", though `sweep` has `--goal` and `--condition`. The skill's step 7 does not say the goal is missing. I copied the `tables[...]` block by hand (*seen*).
4. **`--set` can destroy a study in silence.** `--set tables.0.id=X` answers `tables.0.id = X`, and the study's table, goal, limits and scenarios are gone (*seen*). Later errors read only "was not changed: 0". `study-loop` still ran two rounds: 8 runs, all failed, one scenario instead of two. A typo (`next.strategyy=foo`) is accepted too, as is `--space azimuth=abc`.
5. **A ready table with obvious names is guessed wrong, and the automatic report then says all is well.**
   - `design_A.csv`: every column, Kp, Ki and wind included, becomes an output. `sweep` says "Choose at least one parameter column", without naming `--role` or the guess.
   - `report --auto --sweep` on the same tables says "nothing out of the ordinary was found... the best set is inside the ranges tried and the grid is complete" (*seen*). It never found a parameter. **This is a wrong answer, not a missing feature.** Same on the study's own `collected_T1.csv`.
   - **The plan's "roles guessed by names" is not enough.** The names guesser is right on design_A. On the owner-like `collected_T1.csv` it makes `miss`, `time`, `energy` and `per` parameters (*seen*). A round table must take its roles from the study; elsewhere combine names and data, and show the guess.
6. **"0 of 300 hold" was true but useless.** With wind as a scenario, every set ran one wind of three. The output says "300 miss a combination" and "overshoot met by 0", and not "no set ran every wind: judge on what ran, or treat wind as an input". With wind out of the scenarios: A: 15 hold, best Kp 2.85, Ki 0.68, fuel 8.55. All three: 42 hold, best Kp 2.59, Ki 0.05, fuel 7.77 (*seen*). That best was tried at wind 0 only; nothing says so.

## Other places I had to guess (all seen)

- **`near` right after a coarse round 1:** "Nothing left to propose at the smallest step". "Closer round the best" is the obvious second round. I had to know to refine the space (`20:5:100`). The message should say so, and the command should offer it.
- **`--stop-rounds 2` with one round done ran two more** (3 in all). It counts this loop's rounds; the help says "stop after this many rounds".
- **Cost is hidden.** My round "narrow azimuth" was 332 runs: distance quietly took its whole envelope. Neither `study-show` nor `study-pool` says what a *hand* round will send, though the skill tells the agent to say the cost.
- **`study-next` ignores the strategy.** With `manual` set it proposes near the best (*read*, `study.py:132`). `study-loop` obeys it.
- **`--json` breaks the contract:** `study-loop --json` prints plain text ("Nothing left to propose...").
- **`study-show`** shows `next: manual {'how': 'spread', 'n': 4}`, the pool's setting and not the hand one. Its text hides the goal and limits.
- **`-o stat/round_1` from `bin`** means `bin/stat/round_1`. The example's setting became `../stat/round_1`, another folder, unsaid.
- **`{{nosuch}}` in a command** is accepted; only the missing columns are named.
- **`sweep A.csv B.csv` fails;** only a folder works. No way to rank per table: `source` is no column. A made-up `--role nosuch=param` is ignored.
- **`open x.svstudy.json`** answers "1 file opened in the running app", while the page says "Unsupported file type (.json)". `view` says nothing of Sweeps.
- **Consent differs:** `study-submit` needs `--yes`; `study-loop` runs the same programs without asking, and is an MCP tool.

**What worked well:** the `bin_xml` example matches this program; `{{param_pairs}}` and `path:name` came out exactly; 408 runs came back correctly; `study-merge` reports sent, back and missing; wrong column names give clear errors.

## Logic that must live in the backend

The plan's build order puts these in TypeScript: `sweeps/setupFile.ts` (step 5) and `sweeps/fromCommand.ts` (step 6). **Change that before building.** Rule: *the page sends text or a study, the server answers a study plus messages; the CLI calls the same function.*

| Logic | Today / plan | Move to |
|---|---|---|
| Command reader | planned `fromCommand.ts`; `splitCommand` in `setup.ts` | `svcore/command_reader.py` -> `{program, columns, sources, command, results, unsure[]}` |
| Set-up's parts, load with ticks | planned `setupFile.ts`; `withColumns`, `applyCommandTemplate`, `runOfStudy` in TS | `study_templates.parts()` / `take(study, setup, parts)` |
| Columns file, pasted columns | `columnsFile.ts`, `pasteColumns.ts` | `svcore/columns_file.py` |
| Editing columns: role, rename, remove, limits, goal | `setup.ts` (1,236 lines); a second, partial copy in `study_agents.py` | `svcore/study_edit.py`, a function per act. Move add, role, limit, goal first |
| Role guess | backend, but two that disagree | one `guess(df, names, study)`, with a reason per column |
| Validation | `readiness()`, `unknownNames()`, `badLinks()` in TS; none in the CLI | `study.check()` -> `[{code, column, args, text}]`. The page translates by `code`, which also fixes the English messages in the Hebrew screen |
| Runs about to be sent, cost | page + `/api/sweeps/pool`, `launcher/commands` | one `next_round_preview` |
| Counted rounds, computed-on, warnings | planned on the server | keep there, in *every* answer |

Text typed live may keep a TypeScript copy for speed only if one shared list of cases tests both.

## Parity table

"-" = nothing needed. Routes begin `/api/`.

### What a person can do today

| Act | CLI / MCP | Route | Smallest addition |
|---|---|---|---|
| New study from nothing | MISSING (examples only) | page + `sweeps/study/save` | `study-new STUDY [--from-command "..."] [--from-table T] [--setup NAME]` |
| New study from a table | MISSING | `sweeps/setup/from-table` | `study-new --from-table` |
| Add, remove, rename a column; role; order | MISSING (values of existing ones: `--space`) | page only | `study-set --column NAME=ROLE[:VALUES]`, `--remove`, `--rename A=B` |
| Goal, weights, limits | MISSING (`--set tables=[...]`) | page only | `study-set --goal miss:min[:3]`, `--condition "time <= 25"`, `--no-condition` |
| Judge, Monte Carlo, scenarios, design choices | `study-set` | - | - |
| Linked columns, conditions on inputs | `--set` only | page only | `--link A,B`, `--only-where EXPR` |
| Load / save columns (CSV) | MISSING | `sweeps/columns/*` | `study-setup --columns F.csv` |
| My commands | MISSING | `sweeps/commands/*` | in `study-setup` |
| Study template save / start | MISSING (`templates` lists other things) | `sweeps/study/templates/*` | `study-setup save / list / use` |
| Table's template | MISSING | `sweep/templates/*` | `sweep --setup NAME` |
| Command, workers, folders, merge | `study-set` | - | `--workdir`, `--source distance=FILE` (now `--set`) |
| See the real commands | `study-submit` without `--yes` (after a round is written; answers as an error) | `launcher/commands` | `study-preview` |
| Test one run | MISSING | `launcher/try` | `study-try STUDY [--run ID]` |
| Next round's engine | `study-set`, `study-loop` | `sweeps/loop` | `study-next` obeys the strategy |
| Run a round / until | `study-loop --max-rounds 1` / `study-loop` | `sweeps/loop` | clean `--json`; `--yes` |
| Watch, log of a run | `study-status`, `study-wait`; log MISSING | `loop/progress`, `launcher/log` | `study-status --round N --logs` |
| Stop a loop | MISSING from another process | `sweeps/loop` stop | `study-stop [--now]` |
| Re-run the failed | MISSING | `launcher/rerun-failed` | `study-next --failed` |
| Missing scenarios, more samples | `study-next --missing / --samples` | `sweeps/loop` | - |
| Start over | MISSING | `sweeps/loop` reset | `study-reset --yes` |
| Ranking | `study-rank`, `study-show` | `sweeps/common` | `--where`, `--top` |
| Rank, filter, groups, new columns, export sets | `sweep` | `sweep/evaluate`, `export-sets` | `sweep --study STUDY` takes its roles, goal, limits |
| Which columns, which roles | MISSING | `sweep/open` | `sweep TABLE --columns --json`: role, why, range |
| Merge tables | folder only | `sweep/combine`, `merge`, `build` | several files; `--source-column`; `--save-table F` |
| Why some differ | `why` | - | `--role` |
| Across, Decide | `sweep-across` | `sweep/across` | - |
| Report of a table with a question | MISSING (`--auto` takes no roles or goal) | `sweep/report` | `sweep ... --report F.html` |
| Report of a study | MISSING | `sweeps/study/report` | `study-report STUDY --out F` |
| Save an answer to open in the app (`.svsweep`) | MISSING | page only | `sweep --save-study F.svsweep` |
| Charts, map | MISSING (picture) | `sweep/map`, `run-charts` | `sweep --plot F.png`, later |
| Suggested runs of a table | MISSING | `sweep/suggest` | covered by `study-new --from-table` |
| Open it for the person; see their screen | `open`, `view`: recordings only | - | `open` takes `.svstudy.json`, `.svsweep`, a table with `--sweeps`; `view` adds `sweeps: {study, step, unsaved, rounds}` |

### What the plan adds

| Act | CLI / MCP | Route | Smallest addition |
|---|---|---|---|
| One set-up, loaded by parts | MISSING | parts MISSING | `study-setup save STUDY NAME`; `study-setup use STUDY NAME --parts columns,goal,run`; out: `taken[]`, `not_taken[]` (clean, absolute folder) |
| Fill from a pasted command | MISSING | MISSING | `study-new --from-command "..." --in FOLDER`; out: `understood`, `unsure[]` |
| Edit the sets about to be sent | MISSING | engine takes given sets (`loop.py:427`) | `study-preview --out sets.csv`; `study-next --sets sets.csv`; out: `sets, runs, commands[]` |
| Test run offers its outputs | MISSING | `launcher/try`, no offer | `study-try --take-outputs time,energy`; out: `outputs_found[]`, `wrote`, `command` |
| Count / not count a round | MISSING | MISSING | `study-rounds STUDY --not-counted 1 / --count 1 / --count-only 3`; out per round: `counted, best, changed` |
| Computed-on line | MISSING | MISSING | `computed_on: {rounds, runs, not_counted, repeated, goal, limits, text}` in rank, show, sweep, report |
| Returned-row warnings | partly: `unmatched`, `outputs_missing` in `study-merge` | same | `returned: {differ, most, example: {run, column, sent, back}}` in merge, loop, show |
| Strip of tables / all together | folder only | `sweep/combine` | `sweep A B C`; with several, also `by_table[]` (best, how many hold) |
| Export the rounds | MISSING (file exists in `next/`) | `sweeps/whole-table` | `study-rounds --out F.csv`; `study-show` gives `collected` paths |

**Shape:** 5 to 7 new commands (`study-new`, `study-setup`, `study-try`, `study-preview`, `study-rounds`, `study-report`, `study-stop`), the rest flags. MCP gets them by itself. Tell the CLI only the page's words: *not counted*, *set-up*, *limit*.

## Order I advise

1. Now, with the plan's first step: the overwrite. Save only if the file is as last read (`saved_from` mark; else 409 and "changed outside: take its rounds, keep my edits"). History is written by the engine only and merged on save. The page watches the file as it does tables (`sweep/changed`). One lock file per study.
2. `--set`: refuse paths into lists and unknown keys (the schema exists).
3. The automatic report says "no parameter was found", never "all is well"; one role guess.
4. `study-new`, `--column`, `--goal`, `--condition` on the shared `study_edit`, **before** the new set-up screens, so that these use them.
5. Each later step ships its CLI output and a skill line with it. The skill needs two worked paths: "a command line" and "some tables".

Not checked: MCP calls themselves (list only), Windows, a farm, Excel files.
