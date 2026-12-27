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

## Adding a thing: the shortest way

- **An operation on signals:** one file in `svcore/operations/` with its `CARD`, and its test (below).
- **Something drawn on the 3D map:** a hook in `components/globe/<name>.ts` that takes the `GlobeView` (`globe/view.ts`), draws when what it
  depends on changes, and takes away what it drew. One line in `Globe3D.tsx` calls it. `globe/outcomes.ts` is the example, answers from the server included.
- **A number of the flight:** a row in `QUANTITIES` (`svcore/flightdata.py`), its formula in `solve`, its word `fd_<key>` in `i18n/`. The map's box shows it.
- **A keyboard command:** a row in `KEY_COMMANDS` (`keymap.ts`): the settings, the help and the tips read it from there.
- **A setting:** its field in `store/slices/ui.ts`, its row in `SettingsDialog.tsx`; `prefs.ts` keeps it, and the settings file carries it.
- **A CLI command:** in `signalviewer/cli.py`; it is an agents' tool at once (the MCP server is made from the parser).
- **A check of a recording:** `svcore/chain.py` and the limits it is judged by in `DEFAULTS`; its words in `app/report_words.py` and `i18n/`.

### The card of an operation

A card (`svcore/operations/card.py`) holds all the app knows of an operation on signals; `derivative.py` is the pattern. Every file of the folder is found
by itself, and nothing outside it names the operation:

| Field | What it says | Who reads it |
|---|---|---|
| `id` | the `op` of a recipe: sessions hold it, never renamed | all |
| `label`, `hint` | its words, en and he together (not in `i18n/`: a card is one file) | Create, the menus, Ctrl+K, the CLI |
| `takes`, `order` | one signal, two or many; its place in the list | Create, `_compute` |
| `options` | key in `params`, words, unit, default, smallest; `auto`: a default the panel works out; `kind`: a control of its own | Create, the CLI |
| `compute(signals, given)` | float64 series in, a series out; `given`: params, report, missing-data policy, `align`; a refusal is an `OpError` in plain words | `svcore/analysis.py` |
| `name`, `unit` | the result's name and unit; no unit when it is not known for sure | the store, `derived_units.py` |
| `step(params)` | the same as a change ON the signal: `{expr, scale, offset, dt, unit}`; none: only a new signal | `POST /api/operations/step`, `transforms.ts` `stepOf` |
| `offered` | where it stands beside Create: `quick` = *Create signal* of the menus | `operations.ts` `offeredIn` |
| `rules` | what the engine does around it: `nan`, `hold`, `sampling`, `angle`, `wrapback`, `timed` | `analysis.py`, the store, `peers.ts` |

The UI reads the cards once, before its first drawing (`GET /api/operations`, typed; `frontend/src/operations.ts`), so a menu never waits. Its unit tests read
`src/test/operations.json` (`test_operations.py` says when it is old). `tests/data/operations_1_64.json` holds what each operation answered before it had a card
(1,401 answers: name, params, unit, report, values, refusals); `test_operations_same.py` holds the code to it.

## What is held by the machine, not by memory

- `tools/arch_baseline.json`: files that need each other in a circle, imports hidden in functions, functions over 100 lines, files over 1000. They may
  only go down. Measured 2026-12-26, before / after the first round: 54 / 21 files of the UI in circles; `Globe3D.tsx` 2,087 / 1,790 lines.
- `tools/lint_baseline.py`: no new warning. `backend/tests/test_python39.py`: every file can be read by the oldest Python the app is offered for.
- `docs/dev/study.schema.json`: what a study file is; code and tests read it.

## Debugging

- The running app in a test or a browser: `window.__sv.state()` / `setState`, Sweeps `window.__svSweeps`, the globe `window.__svGlobe` (`{widget, Cesium}`).
- A screen that waits: `document.querySelectorAll('.job')`, `state().busy`. A server that is slow: *Help > Diagnostics*.
- A picture that looks wrong: `SV_SHOTS=<dir>` makes most e2e files save what they saw.
- A map with nothing on it: `__svGlobe.widget.scene.globe._surface._tilesToRender.length` - "all loaded" with one tile drawn was a real bug (`lowGround`).

## Where it is still heavy (the next cuts)

`svcore/launcher.py` 4,200 lines, `svcore/chain.py` 3,250, `svcore/loop.py` 2,840, `Globe3D.tsx` 1,790, `api.ts` 1,390; 1,668 imports inside functions
(a few for the start-up time, most out of habit). Cut when a task passes there: the part that task needs, never a rewrite for its own sake.
