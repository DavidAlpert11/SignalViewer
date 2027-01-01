# Working on Signal Viewer — the one guide for every developer and AI agent

You are working on Signal Viewer: a local, offline desktop app (Python FastAPI backend +
React/TypeScript frontend, shown in a pywebview window or a browser) for analysing time
signals: an engineering data analysis and validation workbench for **any** time-series or measurement
data - test engineers (flight, vehicle, bench: .bin, .tlog, .ulg, CAN + DBC, CSV, Parquet, HDF5, .mcap) and
simulation engineers (MATLAB/Simulink .mat, Python). ArduPilot logs are convenient sample data, not the
product's identity: generic chrome and models; domain content only in profiles / templates.
The owner writes in Hebrew - answer him in Hebrew; code, commits and docs stay in English.

This file holds every rule and practice (it is loaded by itself in a Claude Code session; the prompt to start
one is at the top of `docs/dev/TASKS.md`). The work queue is `docs/dev/TASKS.md` (what is open, the specs waiting for the owner,
a log - written so another developer or agent can take over). `docs/dev/ROADMAP.md` holds the open
tasks and what each round brought; `docs/dev/study.schema.json` is the study file's contract (code and tests read it). What the owner has said that
outlives a task is in `docs/dev/OWNER.md`: read it before a change to a screen. Work one task at a time; when its "Done when" is met, remove its line from
ROADMAP.md and update TASKS.md (current state, the open lines, the log). Update TASKS.md also
when you stop in the middle of a task.

Any agent's way in is `AGENTS.md`. New here? `docs/dev/ARCHITECTURE.md`: the code in five minutes, the shortest way to add a thing, and three commands instead of many greps
(`tools/arch.py where NAME`, `tests`, `check`).

## Before changing anything
1. Read the code you are about to change **and every caller of it** (`grep` the symbol across
   `backend/` and `frontend/src/`). Write down, in the task's notes, what else it touches.
2. Prefer extending an existing mechanism over adding a parallel one (one way to do a thing).
   Check `store.ts` actions, `api.ts`, `files.ts`, `svcore/*` first. `store.ts` is the one place to
   import state from; its parts live in `frontend/src/store/` (T42): `model.ts` (workspace types),
   `slices/` (state by area: workspace + undo, data, view, live, ui), `state.ts` (`useApp`),
   `selectors.ts`, `actions/` (plots, layout, view, notes). New state goes into its area's slice;
   a new action into its area's file (it then appears as `actions.x` by itself). Backend endpoints live in
   `backend/app/routes/<area>.py` (shared helpers: `app/common.py`); `app/main.py` only wires them.
3. Decide **where** a control belongs before writing it:
   - TopBar: workspace / file actions only. StageBar: things about the plots on screen.
   - Side panels: tools that need room. Inspector: properties of the selection.
   - Settings dialog: choices made once (language, theme, defaults).
   - A control appears in exactly one place; shortcuts and the command palette (Ctrl+K)
     are the only allowed second entry points.

## Invariants that must never break
- Signals are addressed by stable ids `"<runId>/<name>"`, never by index.
- Every workspace change goes through `commit` (undo/redo). UI-only state does not.
- Sessions, templates and autosave stay **backward compatible**: old files must still open.
  New fields are optional with defaults; never rename or repurpose a saved field.
- Heavy work stays in the backend; the UI receives decimated data only. One exception (owner, 2026-11-17, M35):
  a Sweeps table goes to the page whole up to *Most lines to draw* (Settings) and is filtered and drawn there;
  anything that turns a brush into a result (Keep, Exclude, groups, exports, counts) is resolved by the server on
  the whole table (`svcore/sweep/select.py`), never from the rows drawn.
- **No point is ever left out of a picture (owner, 2026-11-17).** Numbers (counts, statistics, conditions, exports)
  are always computed on all the data. What is drawn may be reduced only so that every point still counts: min/max
  per pixel (time plots), extreme-keeping thinning along a path (X-Y, 3D), or density per pixel with the sparse
  points drawn one by one (parallel plots, scatters). Never a random sample or a plain stride. Where a sample is
  unavoidable (or chosen in Settings) the screen says so. The "needle" e2e tests (`tests/e2e/test_needle.py`) put
  one extreme point / short spike into a big table or recording and check it is drawn in every view.
- The app works fully offline and listens only on 127.0.0.1.
- Formulas are evaluated with the AST whitelist in `svcore/formula.py` — never `eval`.
- English and Hebrew (RTL): every user-visible string goes through `frontend/src/i18n/` - one file per
  area (templates, flightlog, investigate, compare, mapsAnd3d, files, live, report, app, signals, plots,
  common, welcome, study, commands; the Sweeps area's own in `sweeps/i18n.ts`), each with `en` there and `he: typeof en` in `i18n/he/<area>.ts` (UR23: Hebrew is its own chunk; tsc enforces both); `i18n/index.ts` merges them and
  holds `translate` / `useT`. A new key goes into its area's file. Check RTL layout of anything new.
- Light and dark themes: use the CSS variables in `index.css`, no hard-coded colours.
- Lazy-loaded heavy parts (Cesium 3D, map data) must stay out of the main bundle.

## After every change
- While writing: `python tools/quick_check.py --fast` (the side that changed, about a minute of its tests). A finished task:
  `python tools/quick_check.py` (all the static checks, the backend's *core* tests and those that know the change), all green. The whole
  backend (`--all`) once at the end of a round; three systems by hand before a release (`nightly.yml`). Fixed old lint warnings?
  `python tools/lint_baseline.py --update`. mypy: narrow the Optional, never silence a module.
- `frontend/dist` and `site/` are not in git (FR10, owner 2026-11-16): `run.py` builds the UI when its sources changed,
  `build.yml` builds it for the packages, the docs workflow builds the site. Never commit a build.
- Add or update a test for any behaviour you change: backend pytest; Vitest (`src/**/*.test.ts`) for frontend logic
  that has no screen; e2e (`tests/e2e`, Playwright) for UI flows when possible.
- e2e (owner, 2026-11-07 / 11-14): per task **only the e2e files relevant to the change** - and when the change alters
  what is on screen by default, also the views that gain or lose space (T08: a wider 3D view broke a test that clicked
  fixed globe points, found three tasks later). The **whole** suite once at the end of a round, before the version is
  updated; say in the Log which e2e ran. Which files: skill `sv-checks`. CI: manual (`[ci]`), full run before a release.
- Update `CHANGELOG.md` (user-facing wording) and the task's line in `ROADMAP.md`.
- Keep `docs/dev/TASKS.md` current after EVERY task (owner's standing request): "Current
  state", the open lines and a Log line - so anyone can see what
  is done without asking.
- Keep commits small: one task (or one coherent part of it) per commit.

## Style
- Match the existing code: short comments that explain *why*, no dead code, no new
  dependencies without a reason written in the task notes.
- Error messages are for engineers in the field: say what happened and what to do.

## How to work here (practical notes)
- Setup: `pip install -r requirements.txt -r requirements-dev.txt`, `cd frontend && npm ci`. Run: `python run.py`
  (builds the UI by itself when its sources changed).
- Publishing (owner, 2026-11-17): only main remains. Show the owner the result first (on a branch if he wants to
  look), or push straight to main when he says so; no pull request unless he asks. **Owner, 2026-11-21: a session
  with push access pushes each finished task to main at once, then runs the checks that touch it and fixes forward
  (a new small commit, never a rewrite of main); the whole e2e suite once at the end of the round** (skill `sv-flow`).
  **For the 2.0 work his later order holds (2026-12-31, `NEXT_PROMPT.md`): main works always, so the checks that a change touches are green BEFORE the push,
  and a new ability comes from its own branch after a whole check there** (skill `sv-agents`).
  Commits are authored as the owner: `David Alpert <davidalpert11@gmail.com>`. A remote branch cannot be deleted
  from a cloud session - ask him. Without push access, patches (owner, 2026-10-19): ONE file with ALL commits since
  GitHub's main (`git fetch origin`, `git rebase origin/main`, `git format-patch --stdout origin/main..HEAD`),
  checked with `git am` on a fresh clone - never depending on an earlier patch.
- e2e: tests reach the app through `window.__sv.state()` / `window.__sv.setState(...)` (`frontend/src/main.tsx`) and
  Sweeps through `window.__svSweeps`. Wait for the END state, never "something changed"; allow seconds. Never edit
  `frontend/src` while e2e runs (`run.py` rebuilds; the fixture times out with *Connection refused*). Running them:
  skill `sv-checks`.
- CI (`.github/workflows/ci.yml`): every pull request, and a push to main only when asked (`[ci]` in the last
  commit message, or Run workflow). `build.yml` (tag / by hand) runs the backend tests on Linux, macOS and Windows:
  compare floats with a tolerance (`pytest.approx`, `np.allclose`), never `==`. Tests that compare byte lengths of a
  file they wrote: `write_bytes`, not `write_text` (Windows writes `\r\n`). `docs.yml` publishes the site
  when a release is out, or by hand - never by a push to main (owner, 2026-12-31); `mkdocs build --strict` must pass.
- Cloud sandbox: never `pkill -f <pattern>` in a command line that contains the pattern; a background server
  started inside a tool call may die when the call ends (`setsid nohup ... &`). Setup and the rest: skill `sv-checks`.
- Pictures and films for the README and the docs come from the app itself (skill `sv-media`).

## Skills (`.claude/skills/`, loaded in a Claude Code session in this repository)
The practical steps (`sv-*`; each one's description says when to use it); this file stays the rules. Keep them current
when a procedure changes.
**The users' skills are elsewhere** (AG, 2026-12-12): `backend/signalviewer/skills/` - for the agents of the people who
use Signal Viewer (`signalviewer-cli skills install`, the plugin in `.claude-plugin/`), with the MCP server
(`signalviewer/mcp.py`, made from the CLI's parser) and `docs/agents.md`. A new CLI command or flag is a tool at once;
when it changes what a user's agent should do, update the skill that covers it (`tests/test_agent_skills.py` checks
every command and flag a skill names, and runs its *Try it* lines).

## The agents (owner, 2026-12-28)
Who works here, by name, and how to go on in another session: skill `sv-company`. A session that manages works with agents (`.claude/agents/`; how: skill `sv-agents`), the main ones: **explorer** (finds, read only), **builder**
(one task end to end in its own worktree, commits on its own branch), **reviewer** (fresh eyes on a diff, does not edit), **architect**
(one hard decision, rarely).
- The manager owns the result: reads every diff, runs the checks itself, and only it merges and pushes. A report is a claim, not proof.
- Work is split by task, not by layer; at most 2 builders on 4 cores, on tasks that share no file; who owns which files is written first.
- Calculations, files, processes and structure: an Opus builder and an Opus reviewer; the rest Sonnet (the lanes: skill `sv-agents`).
- Every brief: goal and why, *Done when*, files owned and not to touch, where to start reading, checks to run, what is known.
- `.claude/hooks/guard.py` stops a force push and a tag. Those, pull requests and previews are the owner's; the version is changed only when he asks for a release (no block since 2026-12-29).

## Releasing
The owner tags; an agent prepares - never change the version unless he asks for a release. The steps: skill `sv-release`.
