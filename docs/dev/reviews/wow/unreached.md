# unreached: what nobody can reach or uses (outside Sweeps)

Read at HEAD 368eb105. Nothing in the repository was changed; removals were tried only in a copy. Full lists: `unreached_lists.md`.

## In short
**There is very little dead code; removing all of it will not make the screen any calmer.** No dead component, panel, dialog or command, and no setting that nothing reads. If the aim is a screen about the main thing, the material is section (c).

| Dead (a) | Count | Size |
|---|---|---|
| Interface strings | 41 keys, en + he | 82 strings, 9.8 kB |
| CSS | 22 classes, 40 rules | 3.0 kB |
| TypeScript | 5 functions, 6 `api` members, 1 state field | about 20 lines |
| Python | 8 names | about 10 lines, one of them a tool's |
| Files | 1 picture, 2 tools | 389 kB, 260 lines |

Alive only for tests (b): one 183-line module, 15 small names, 4 routes.

## (a) Dead
**Strings.** For each key, `git grep -nw <key> -- . ':!frontend/src/i18n'` finds no use as a key. Examples: `rpChainMethodHint`, `mapNorthUpHint`, `tplSlotsHint`, `clearMenuHint`, `layoutCustom`. 11 of the 41 are ordinary words (`time`, `run`, `zoom`...); there grep does hit, so I checked by type that no hit is a translation call. TASKS.md "Later" item 1 still says about 100 keys; most of the names it lists are gone, so it is out of date.

**CSS.** Leftovers of replaced screens: the replay card (`.replay-card`), the old report panel (`.rplot*`, `.r-preview`, `.r-summary`), the preview dialog, the welcome groups. `git grep -nE 'replay-card|rplot' -- '*.ts' '*.tsx' '*.py'` finds nothing.

**TypeScript.** `linked`, `useUpdatesAtStart`, `labelOfId`, `lineTitle`, `activePlotId`: the only hit is the definition. In `api.ts`: `open`, `messagesNmea`, `reload`, `compareAll`, `poorTracking`, `report`.

**A condition that never holds.** `templatesTarget` ("the library opened for this file, its templates first") is only ever set to null: `grep -rn templatesTarget frontend/src` gives one reader, `TemplateLibrary.tsx:27`, and no place that sets a file. Either the promise was lost or the field should go: a question for the owner, since it may be a lost feature.

**Python.** `confluence.recent`, `chain_mix.GEOMETRY`, `latex.TOOLS`, `msginspect.ROLE_ORDER`, `objects.NED_XYZ_GROUPS`, `apart.RULES`, `models.dt_mean` (computed, never read), and `_finish_demo` in `tools/make_readme_media.py`.

**Files.** `docs/images/38_welcome_cards.png`; `tools/bench_round_merge.py`; `tools/report_speed.py`. Working papers in `docs/dev` are listed separately, for the owner.

**Trial removal.** In a copy I removed 50 candidate keys, the 6 `api` members and the 5 functions. `tsc` then complained only about three imports left unused. Vitest: 1178 passed, 3 failed, all in `updates.test.ts`; the same 3 fail on a clean export of HEAD here. I did not look for their cause.

**That trial missed 9 live strings** (`pvRegime_*`, `pvFrom_*`, `pvBy_*`, `pvSkip_*`). They are now in (d), and the count above is 41, not 50. So green checks do not prove a string is dead; the grep does. CSS and Python were not in the trial.

## (b) Alive only for tests
- `svcore/acmi_check.py`, 183 lines: a checker of Tacview files, imported by three test files. Worth keeping; it belongs in `tests/`.
- Routes: `/api/messages/nmea`, `/api/tracking/poor`, `/api/runs/{id}/reload`, `/api/compare/all`. The code under the last three is in use: `poor_tracking` by the automatic events and the chain, `store.reload` by the refresh job and live, `compare_table` by the comparison job. Only the doors are unused. They are visible in `/api/docs`, so somebody's script may call them; I cannot see that.
- `reportPreviewHtml`: a copy of the report preview's HTML kept in the state. Ten e2e files read it; the app does not.
- 15 small functions and constants (`addTabLane`, `dragAxes`, `quat_mul`...), in the lists.

## (c) Reachable, but by one path or a double
The clone is shallow (207 commits, from 2026-12-22), so `git log` cannot say what brought these in. Dates are the CHANGELOG version that first tells of each. "Serves one old request" is **my opinion**; I have no usage data.

| Ability | The one path, or what it doubles | Since |
|---|---|---|
| Send this view as a replay page | Ctrl+K only. `docs/features.md` says the replay and the HTML report are one page | 1.25, 2026-11-11 |
| Open a session with new files | Ctrl+K only. Near double: open the session, then File ▾ *Replace input files* | not found |
| Plot the commanded / measured pairs | Ctrl+K only; the CHANGELOG also promises a file's menu, and I found no such item. Close to the found bar's *pairs* | 1.27, 2026-11-16 |
| Run a saved investigation | Ctrl+K opens the cases list with the templates; the list itself is in Investigate | 1.59, 2026-12-19 |
| Copy the line to a new plot | Ctrl+K `line-newplot`; doubles the line menu's *Copy to* ▸ new plot. Beside it stands `line-tonewplot`, which moves it | not found |
| Text size, five commands | Double of Settings ▸ Look | not found |
| Formula functions, one command each | Double of the function help in the formula field | not found |
| Video plot | The plot type menu only, no Ctrl+K command | 1.5, 2026-10-18 |
| Place on map | One button, on an X-Y-Z plot only. A map's own *Add object* takes local positions too | 1.3, 2026-10-17 |
| Height profile | One button in the map's bar | 1.27, 2026-11-16 |
| Good run (★) | One tick in Compare; the start card then offers to judge against it | not found |
| Presenter view | Settings and Ctrl+K; from the lecturer's review | 1.54, 2026-12-14 |
| Confluence user macro | One Settings row; the owner's request of 2026-11-22 | 1.34, 2026-11-22 |
| Lab folder | An environment variable or a folder beside the app; Settings only shows it | 1.54, 2026-12-14 |

If I had to pick three to question first: the replay page, the pairs command and the five text sizes. Each has another way to the same place.

The ready reports `runs` and `combined` are no longer offered in the Report, on purpose (RP-1, 2026-12-22). They still build for the command line's `--runs` and saved choices.

## (d) Looked dead and is not: do not delete
- **`styles/app.css:29`, `.app:not(:has(> .areabar))`.** No element has the class `areabar`, so this rule always applies and **sets the whole app's rows**. Deleting it with the class would break the layout. Simplify it to `.app`.
- `pvRegime_*`, `pvFrom_*`, `pvBy_*`, `pvSkip_*`: `wordOf(t, "pvBy_", ...)` in `WhereParted.tsx` joins the prefix to a word from the server.
- 82 `rp*` / `health*` keys that the page never shows: `tools/report_words.py` writes the server's report words from them, and a test compares the two.
- `.log-panel-index`, `.log-panel-main`: `PanelFrame.tsx` adds the ending to the class name.
- `.u-select`, `.u-cursor-x`, `.cesium-widget`: made by uPlot and Cesium.
- Lazy dialogs and charts look unimported; `shell/Dialogs.tsx` and `PlotView.tsx` load them by `import()`.
- All automatic-check thresholds: passed to the server as one object, by name.
- `/api/files/open`, `/api/objects/*`, `/api/report`: not called by the page, documented in `docs/api.md`.
- `/api/push` and `/api/open-external`: called by the Python client and by a second start of the app.
- `_v01` to `_v32` in `validation.py`, the `img_*` functions in `make_readme_media.py`: called through a registry.

**Saved work.** Three fields are read, but no control sets them: `Plot.excludeFromReport`, `MapObject.aimFrom`, `ReportMeta.investigation`. An old session may carry them, so keep reading them. Nothing in (a) is written to sessions or templates.

## What was not checked
Sweeps, by the task's limits. Classes and keys there showed up in the scans but were not verified. Nothing here was tried on the running app; "one path" in (c) comes from the code.
