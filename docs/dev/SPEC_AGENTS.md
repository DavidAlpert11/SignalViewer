# AG - Signal Viewer for AI agents: skills, MCP and one JSON contract (owner, 2026-12-12) - SPEC, decided

**The owner's words (2026-12-12, in Hebrew).** A marketplace for agent skills wrote to him. He does not want to work
with it now, but he wants to think in that direction: *the whole app as skills*. Analyse and plan what it takes to
make it complete, then build it from start to end, taking the decisions; upgrade the whole mechanism of the skills and
the API. Another agent is working on Sweeps (round EV) at the same time - change shared files carefully.

## What exists (2026-12-12)

| Surface | What it does | Gaps for an agent |
|---|---|---|
| `signalviewer-cli` (`backend/signalviewer/cli.py`) | 21 commands: info, export, report, check, compare, summarize, sweep, sweep-across, why, objects, compare-objects, compare-similar, map, messages, history, validate, readers, templates, cache | `info` gives no unit, rate or kind and lists 5000 columns whole; no statistics, no "when does X hold", no picture of a signal, no file overview; no `--version`; errors only as text on stderr; nothing machine-readable says which commands and flags exist |
| Python (`import signalviewer as sv`) | load, signal, table / dataframe, objects, compare_objects, similar, map / 3D / KML / Tacview, report, show (push to the app) | no stats / find / overview / plot - the CLI cannot be a thin layer over them |
| REST (`/api/...`, FastAPI, `/api/docs`) | everything the page does, on 127.0.0.1 | made for the page (state in the server, run ids); right for the open app, too wide for an agent |
| The open app | `/api/open-external` (a second start hands its files over), `/api/push` (arrays from Python) | no command an agent can call to show the user a file |
| `.claude/skills/sv-*` | the **developers'** skills (how to work on this repository) | none for the **users'** agents |
| `study` (`python -m signalviewer.study`) | the Sweeps study loop headless | (the EV round's - not touched here) |

## Decisions (taken in this round, 2026-12-12)

1. **No marketplace.** The skills are open, ship with the app (the pip package, the source folder) and install with
   one command; the repository is also a Claude Code plugin marketplace. Nothing is sent anywhere; everything offline.
2. **One engine, four doors.** The numbers come from the Python functions (`signalviewer`, which call `svcore` / the
   app's Store as the app does). The CLI is a thin layer over them (`--json` everywhere). The MCP server is
   **generated from the CLI's own parser** - a tool per command, its arguments the command's flags - so it can never
   drift. The skills are instructions over the CLI (and the MCP tools when the agent has them). No second
   implementation of anything.
3. **MCP without a new dependency.** A small stdio JSON-RPC server (`signalviewer-cli mcp`, ~250 lines): initialize,
   tools/list, tools/call, ping. Local only (stdin / stdout, no port). Commands that change the user's machine beyond
   writing the requested output (`cache --clear`, `history --good`, `readers --example`) are not offered. The plot
   tool returns the picture itself (an image block) - an agent with eyes looks at the data.
4. **Generic.** Skills speak of recordings, signals, runs, requirements - any time series (test benches, vehicles,
   simulations); the ArduPilot / drone files are examples only (CLAUDE.md: domain content in profiles / examples).
5. **"No point is ever left out" holds for agents too.** Statistics, events and checks are on all the samples;
   pictures are drawn with min / max per pixel (the app's own drawing). Skills say: never judge from a picture or a
   sample what a number can answer.
6. **One JSON contract.** Every command has `--json`; with `--json` an error is also `{"error": "...", "exit": N}` on
   stdout (stderr keeps the text); exit codes stay as documented. `describe --json` lists every command, its flags,
   the formats, the exit codes and the version - the skills point to it instead of copying flag lists.
7. **Guard against drift.** Tests read every skill: valid frontmatter; every `signalviewer-cli <command> --flag` in it
   exists in the parser; every "Try it" line runs on the bundled examples. The MCP tool list is compared with the
   parser.
8. **Where the skills live.** `backend/signalviewer/skills/<name>/SKILL.md` (inside the package, so `pip install`
   carries them). `signalviewer-cli skills` lists them, `skills install [--for claude|codex|agents|DIR] [--project]`
   copies them. `.claude-plugin/plugin.json` + `marketplace.json` at the root point to the same folder. The
   developers' skills stay in `.claude/skills/` (different readers, different words).
9. **The Portable.** `SignalViewer.exe cli ...` runs the command line (as `study` does today), so an agent on a PC
   with only the Portable can use it.
10. **Sweeps stays EV's.** The skills describe the sweep commands as they are; no code under `svcore/sweep*`,
    `routes/sweep*`, `frontend/src/sweeps` or `signalviewer/study.py` is changed in this round.

## The parts, in order

| Part | What | Done when |
|---|---|---|
| **AG0** | This spec; TASKS / ROADMAP rows | committed and pushed |
| **AG1** | Python: `Recording.info()` (name, unit, samples, start, end, rate, kind: number / state / text / bytes, min, max), `rec.find(name pattern)`, `rec.stats(names, t0, t1, where)`, `rec.when(condition, min_duration, merge_gap)`, `rec.overview()` (phases, gaps, stuck / saturated / spikes), `rec.plot(names, path, mode, t0, t1, where, ...)` | tests on the examples (a needle spike found by stats and drawn by plot) |
| **AG2** | CLI over AG1: `info` (+ unit / rate / kind / min / max, `--match`, `--limit`), `stats`, `when`, `overview`, `plot`; `--version`; JSON errors; `describe` | tests; old `info --json` fields unchanged |
| **AG3** | `open` - the files into the running app (or the app started with them); `SignalViewer.exe cli ...` | tests with the hand-over mocked |
| **AG4** | `mcp` - the stdio MCP server generated from the parser; plot as an image | a test runs it as a process: initialize, tools/list, tools/call info / stats / plot / an error |
| **AG5** | The skills (below) + `skills` command + the plugin / marketplace files | the drift tests; `skills install` into a temp folder |
| **AG6** | Docs: `docs/agents.md` (+ nav), `command-line.md` (new commands), README line, CHANGELOG, CLAUDE.md (where users' skills live) | `mkdocs build --strict` passes |
| **AG7** | quick_check, the tests touched, TASKS / ROADMAP ticked, pushed | green |

## The skills (AG5)

| Skill | For | Over |
|---|---|---|
| `signalviewer` | the entry: what it is, how to call it (`signalviewer-cli`, `python cli.py`, `SignalViewer.exe cli`, MCP), the rules (full data, exit codes, JSON), which skill next | describe |
| `signalviewer-explore` | a new recording: what is in it, overview, statistics, when something holds, pictures to look at, a part exported | info, overview, stats, when, plot, export |
| `signalviewer-check` | requirements -> a checks file -> pass / fail (JUnit for CI); the automatic check | check, history |
| `signalviewer-compare` | a run against a golden run, a simulation against a test, navigation objects | compare, compare-objects, compare-similar, map |
| `signalviewer-report` | a report for people: automatic, several runs, written Markdown with ready-made parts | report, templates |
| `signalviewer-sweeps` | many runs -> one table -> which settings hold, why some differ, across a column | summarize, sweep, why, sweep-across, study |
| `signalviewer-messages` | bytes -> messages -> signals; your own formats (readers, ICD, DBC) | messages, readers |
| `signalviewer-show` | put a file or arrays in front of the user in the app | open, `sv.show` |

Each SKILL.md: frontmatter (`name`, `description` that says when to use it), "Find the command" (one line), the
steps, "Try it" lines on `examples/`, what to tell the user, pitfalls. Detailed formats stay in the docs (linked) and
in `--help` / `describe`; a skill copies no flag list.

## Added during the round (owner, 2026-12-13: "an exported map must be seen to load")

- **AG8** the map from the command line: objects from the names file and `--object`, places, `--title`, `.kml`.
- **AG9** `snapshot` and `--check` on map / plot / report: the page drawn by the computer's headless Chrome / Edge
  (`signalviewer/browser.py`, no new dependency), blank and script errors -> exit 1; the MCP answers the picture.
- **AG10** `render SESSION --out FILE [--tab]`: the app's own page, headless, on a private server (`SV_RENDER_JOB`;
  `app/routes/render.py` answers the job, takes the result and keeps the user's autosave / settings / places / recent
  files untouched; `frontend/src/render.ts` opens the session and calls `docBody` / `replayBody` - the code of the
  Report and tab buttons - so no second copy of how a report or a plot is put together).

## Later (not in this round)

- MCP tools that **change** the open app (add a plot, move the cursor) - `view` reads it (AG12) and `open` / `show`
  send files and arrays; driving the page itself needs a channel to it (the push events), a later round.
- An MCP resource per example file - `guide` names the examples folder (AG11), which is enough for an agent.
- `{{ value }}` errors listed in a report's `problems` (they are said in place in every format, not on stderr).

Done from this list: the Markdown report (AG13), what the open app shows (`view`, AG12), the guides as MCP
prompts and resources (AG11).
