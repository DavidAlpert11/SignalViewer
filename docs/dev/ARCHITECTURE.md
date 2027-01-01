# The code in five minutes

For a developer or an agent who opens this repository for the first time. The rules are in `CLAUDE.md`; this page is where things are, how
to add one, and how to know what a change touches - without reading the whole.

## Ask the code, do not search it

| Question | Command | Takes |
|---|---|---|
| Where is a name made, who uses it, which tests know it | `python tools/arch.py where trackColors` | 1 s |
| Which tests does my change touch | `python tools/arch.py tests` | 1 s |
| Did I make the structure worse | `python tools/arch.py check` (also inside `quick_check`) | 3 s |
| Which import closes a circle | `python tools/arch.py cuts ts` (or `py`) | 30 s |

`tests` knows the backend by a recording of the whole suite (`tools/test_map.json`: which test file ran which function; made again at the end
of a round by `python tools/make_test_map.py`), the frontend by its imports, and the e2e files by the class names in the changed lines.

## The layers

```
backend/svcore/       what is true of data: numpy in, plain values out. Knows no server, no store, no language.
backend/app/          the open recordings (store.py), one route file per area (routes/), the report. Calls svcore.
backend/signalviewer/ the package for Python users, the CLI, the agents' MCP server. Calls both.
frontend/src/store/   the state and the actions on it. Every workspace change goes through `commit`.
frontend/src/*.ts     what the screen decides (no JSX): each beside its *.test.ts
frontend/src/components/   what is drawn. components/globe/: one file for each thing drawn on the 3D map.
frontend/src/sweeps/, components/sweeps/   the Sweeps area, with a store of its own
```

An arrow goes down only. `svcore` never imports `app` (measured: 0). What takes a decision is in `svcore` once, and the screen, the report,
the CLI and the agents read that one answer - a number that two of them work out is a contradiction waiting for a reader.

### A large file behind its old name

Two files of the study engine are doors (`svcore/door.py`): `launcher.X` is X of a file in `svcore/launch/`, `loop.X` of a file in `svcore/rounds/`, and the door's own text
says which part has what. The caller and the tests go through the door; who changes it opens one part. Between the parts of `loop`, in this order, a part knows only those before it:

```
loop_state     who runs, the stop that was asked, the line in the list of what runs - the only home of what the rounds remember while they run
loop_start     round 1, a round of given sets
loop_goal      the goal, the best, the point of a round; does a round still run (`busy`, `settle`, `_hear_manager`: these three call each other)
loop_propose   what runs next and why
loop_watch     a round in another process or on another computer; refused, taken back
loop_run       one round from the proposal to its results
loop_points    has the best changed
loop_shown     what the page asks for every second
loop_until     round after round until something ends them; the manager process
loop_table     the next round as a table; one run tried, runs sent again
```

A part writes `loop_state._STOP` and never `from svcore.rounds.loop_state import _STOP`: a copied name does not hear what was put at `loop._STOP` (`tests/test_door.py` holds to it).
A new function goes into the part that calls it, or the lowest that needs it; one that the app or the command line calls also gets its name in the list in `loop.py` (mypy says so).

## Adding a thing: the shortest way

- **An operation on signals:** one file in `svcore/operations/` with its `CARD`, and its test (below). Nothing else: Create, the menus, Ctrl+K, the CLI and *Make also for* find it.
- **Something drawn on the 3D map:** a hook in `components/globe/<name>.ts` that takes the `GlobeView` (`globe/view.ts`), draws when what it
  depends on changes, and takes away what it drew. One line in `Globe3D.tsx` calls it. `globe/outcomes.ts` is the example, answers from the server included.
  What moves with the time is placed in `globe/moment.ts`; what the parts tell each other between two drawings is in `live` (`globe/view.ts`).
- **A number of the flight:** a row in `QUANTITIES` (`svcore/flightdata.py`), its formula in `solve`, its word `fd_<key>` in `i18n/`. The map's box shows it.
- **A keyboard command:** a row in `KEY_COMMANDS` (`keymap.ts`): the settings, the help and the tips read it from there.
- **A setting:** its field in `store/slices/ui.ts`, its row in `SettingsDialog.tsx`; `prefs.ts` keeps it, and the settings file carries it.
- **An answer of the server:** its model beside the route (`response_model`), then `python tools/make_api_types.py`; the page takes it as `Answers["GET /api/x"]` (objects and maps so far).
- **A rule the page needs at once:** on both sides, and a row in `tests/data/shared_rule_cases.json`, which both sides' tests read.
- **A CLI command:** in `signalviewer/cli.py`; it is an agents' tool at once (the MCP server is made from the parser).
- **A check of a recording:** `svcore/chain.py` and the limits it is judged by in `DEFAULTS`; its words in `app/report_words.py` and `i18n/`.

### The card of an operation

A card (`svcore/operations/card.py`) holds all the app knows of an operation on signals; `derivative.py` is the pattern of one, `pairs.py` and `across.py` of
operations on two and on several. Every file of the folder is found by itself, and nothing outside it names an operation:

| Field | What it says | Who reads it |
|---|---|---|
| `id` | the `op` of a recipe: sessions hold it, never renamed | all |
| `label`, `hint`, `needs` | its words, en and he together (not in `i18n/`: a card is one file; drawn by `i18n` `say`, as the dictionaries' are) | Create, the menus, Ctrl+K, the CLI |
| `takes`, `order` | one signal, two or many; its place in the list | Create, `_of_card` |
| `options` | key in `params`, words, unit, default, smallest; `auto`: the signal's own start; `kind`: number, choice, toggle, or a control of the panel's own | `OperationFields.tsx`, the CLI |
| `compute(signals, given)` | float64 series in, a series out - two and many already lined up (rule `hold`); `given`: params, report, missing-data policy, `align`; a refusal is an `OpError` in plain words | `svcore/analysis.py` `_of_card` |
| `name`, `unit` | the result's name and unit; no unit when it is not known for sure | the store, `derived_units.py`, a menu's row ("Roll − Pitch") |
| `formula` | instead of the three: a new signal of it is this formula in x, kept as `expr` | `recipe`: `POST /api/operations/step`, `operations.ts` `recipeOf`, the CLI |
| `step` | the same as a change ON the signal: a text in x with `{option}`, or `{expr, scale, offset, dt, unit}`; none: only a new signal | `operations.ts` `stepOf`, the Change dialog |
| `offered` | where it stands beside Create, in what order and with what words: `quick`, `selection`, `swapped`, `together`, `change` (card.py says what each is); `fits`: only for a signal in one of these units; `ask`: an option asked for by a press; `main`: stays when the menu has no room for all | `offeredIn` |
| `rules` | what the engine does around it: `nan`, `running`, `hold`, `sampling`, `angle`, `wrapback`, `turns`, `wrap`, `per`, `timed`, `error` | `analysis.py`, the store, `peers.ts`, Create |
| `components` | one result for each source, made as a group | Create, the CLI |

The UI reads the cards once, before its first drawing (`GET /api/operations`, typed; `frontend/src/operations.ts`), so a menu never waits. Its unit tests read
`src/test/operations.json` (`test_operations.py` says when it is old; a new card need not be in it). What 1.64 answered is kept and held to:
`tests/data/operations_1_64.json` (1,581 answers: name, params, unit, report, values, refusals), `operation_steps_1_64.json` (each change and formula as text), `made_sessions/`
(sessions of 1.62 and 1.64 and their numbers), `src/test/operations_1_64/` (what Create, the menus, Ctrl+K and the Change dialog show and ask for).
Still outside the cards: `expr`, `frame`, `vector`, `ins`, `relate`, `messages`, `py`, `mission`...; and two tables of the UI: `investigation.ts` `READS` (which params a report prints), `store/actions/plots.ts`
(`isDifferenceOf`, `KEEPS_SIZE`: the right axis).

## What is held by the machine, not by memory

- `tools/arch_baseline.json`: files that need each other in a circle, imports hidden in functions, functions over 100 lines, files over 1000. They may
  only go down. Measured 2026-12-26, before / after the first round: 54 / 21 files of the UI in circles; `Globe3D.tsx` 2,087 / 1,790 lines (270 since 1.65: `components/globe/`).
- `tools/lint_baseline.py`: no new warning. `backend/tests/test_python39.py`: every file can be read by the oldest Python the app is offered for.
- **A browser test is a story** (`tests/e2e/test_story_*.py`, written with `stories.py`): one thing a person does, the data opened once for each chapter (`story.opens`), many checks (`@story.check`), each
  reported by itself and each from the chapter's own start - what the one before it changed is put back, after a failure all is opened again. A new check goes into the story of its area; a new story only
  for a new thing a person does. One check alone: `SV_CHECK="part of its name"`.
- `tools/mutation_check.py`: may an old browser test go? The UI is built once with a small fault at every place of an area's files, all asleep; one is woken at a time, and the old tests may go only when
  they catch nothing that the story misses.
- `docs/dev/study.schema.json`: what a study file is; code and tests read it.

## Debugging

- The running app in a test or a browser: `window.__sv.state()` / `setState`, Sweeps `window.__svSweeps`, the globe `window.__svGlobe` (`{widget, Cesium}`).
- A screen that waits: `document.querySelectorAll('.job')`, `state().busy`. A server that is slow: *Help > Diagnostics*.
- A picture that looks wrong: `SV_SHOTS=<dir>` makes most e2e files save what they saw.
- A map with nothing on it: `__svGlobe.widget.scene.globe._surface._tilesToRender.length` - "all loaded" with one tile drawn was a real bug (`lowGround`).

## Where it is still heavy (the next cuts)

`svcore/chain.py` 3,250, `api.ts` 1,460; 1,660 imports inside functions
(a few for the start-up time, most out of habit). Cut when a task passes there: the part that task needs, never a rewrite for its own sake.
