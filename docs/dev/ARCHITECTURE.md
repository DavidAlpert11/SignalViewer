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

- **Something drawn on the 3D map:** a hook in `components/globe/<name>.ts` that takes the `GlobeView` (`globe/view.ts`), draws when what it
  depends on changes, and takes away what it drew. One line in `Globe3D.tsx` calls it. `globe/outcomes.ts` is the example, answers from the server included.
- **A number of the flight:** a row in `QUANTITIES` (`svcore/flightdata.py`), its formula in `solve`, its word `fd_<key>` in `i18n/`. The map's box shows it.
- **A keyboard command:** a row in `KEY_COMMANDS` (`keymap.ts`): the settings, the help and the tips read it from there.
- **A setting:** its field in `store/slices/ui.ts`, its row in `SettingsDialog.tsx`; `prefs.ts` keeps it, and the settings file carries it.
- **A CLI command:** in `signalviewer/cli.py`; it is an agents' tool at once (the MCP server is made from the parser).
- **A check of a recording:** `svcore/chain.py` and the limits it is judged by in `DEFAULTS`; its words in `app/report_words.py` and `i18n/`.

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
