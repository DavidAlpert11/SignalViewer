# The prompt of the SX round (the same text starts every session of it)

The owner pastes it once; after that each session starts the next one with this same text (handover below). Do not
edit it per session: where to continue is in `docs/dev/TASKS.md` (Current state, the SX row).

---

You are working on Signal Viewer (repo davidalpert11/signalviewer, branch main). Read CLAUDE.md and follow it, then
`docs/dev/TASKS.md` (Current state, Open specs). The owner writes in Hebrew - answer him in Hebrew.

**Task: the SX round - "Sweeps explained and working" (owner, 2026-12-13), through SX12 (a new version prepared;
the owner asked for a release, so CLAUDE.md's "do not change the version" does not hold for SX11).**
If TASKS.md has no SX spec yet, you are the first session: copy the spec below into TASKS.md's Open specs, add the
parts SX0-SX12 to ROADMAP.md, commit, push, then start SX0. Otherwise continue from where Current state says.

One part at a time with the skill `sv-flow` (UI parts also `sv-ui`; examples `sv-example`; the release `sv-release`):
read the code and every caller first, build, the part's tests and only the e2e files it touches, CHANGELOG (Next,
user-facing), ROADMAP (tick), TASKS (Current state, the part's Status, a Log line), small commits authored as the
owner, pushed straight to main after each part; fix forward. Another agent may edit main: `git pull --rebase` before
every commit and push. Old studies, tables, sessions and templates must keep opening: every new saved field is
optional with a default that reproduces today's behaviour; `docs/dev/study.schema.json` updated with it.
Every new string in en + he (`sweeps/i18n.ts` or the area's file), RTL checked, both themes, CSS variables only.
Ask the owner only where the spec says **ask** - in Hebrew, short, with a screenshot - and wait for the answer.

## The spec

**The owner's words (2026-12-13), the problems seen in Sweeps (Data · Columns · Goal · Results · Next runs):**
(1) With *Run from the app* chosen, the Goal step is cut - only half of it is seen. (2) *Fix a value (a run's row
in the table)* is unclear; *Keep only the runs where* is good. He wants changes of values by a formula: deg -> rad,
sin, cos, the mean of colA and colB... (3) A "hyper-parameter": not sure whether A or B, and for EACH the best set of
the others; like a scenario but the set is dedicated to each value - maybe *Split results by this*. (4) *Outputs per
set* (mean, min, max...) - does it work? The best-set box always says "worst case (minimize)". (5) The best set is
shown in Goal, but it is a result - Results is where it belongs. (6) Groups (All / Hold every condition / Fail /
"Filter on the axes, then Save as group") seem to do nothing - what are they for? (7) *Run from the app*: guide the
user to pick an example for EACH case and see it work, so that later he can plug in his own case; the same for each
*The next round: chosen by* option - how each button works and how to test it here. "This is the most beautiful
part of the app - it could be very impressive if it works." (8) The welcome page: recent files are on top; the
examples should maybe be in front. (9) The envelope is defined in Columns, but
the next round has its own step (Next runs) - the two places are confusing. (10) Design choices may nest to any depth
(an option under an option: `controller=PID -> filter_type=A/B -> ...`), and tables brought from outside (*I have
results*) hold them too (e.g. `kp` empty on the LQR rows) - recognised by themselves. (11) The examples must support EVERY option (each "chosen by" choice, each run mode...), with
defaults that really work, so the user can press Run and see it. (12) Support for AI agents: the API, the agents'
skills, the MCP tools - for everything of this round.

**SX0 - Audit first (no code change).** Open the app (`python run.py`, Playwright screenshots at 1280x800 and
1600x900, en and he) on `examples/run_envelope/pid.svstudy.json`, `pid_wrapper.svstudy.json`,
`examples/smart_sweep_demo/demo.svstudy.json` and the sweep examples of the welcome screen. For every item (1)-(8)
write in the SX spec in TASKS.md what really happens today and its cause in the code (file:line): which `outputAgg`
reaches the server and what it changes (`svcore/sweep/derived.py set_aggregate`, `evaluate.py`), what a group click
changes (`GroupsPanel.tsx`, `sweeps/groups.ts`, `svcore/sweep/groups.py`), what `question.split` allows today and what
AcrossView's "options" analysis (`swAcOptionsHint`) already does, why Goal is cut (`SweepsArea`, `RunPanel`,
`GoalsStep`, `sweeps.css`), which next-round engines (`lpBy_pool/near/external/manual/genetic`) work end to end.
Where the audit shows a part below is already done or needs a different fix, adjust that part in the spec and say so
in the Log. Commit the findings.

**SX1 - Goal never cut.** Every step must be fully reachable (scroll inside the step, never clipped) in all three
paths (Continue / I have results / Run from the app), at 1280x800 and wider, en and he, with the side panels open
and closed. An e2e test: for each path, every step's last control is scrolled into view and is clickable.

**SX2 - The space and the round, each in its own place.** Columns defines **the space**: every value that may be
run (the envelope as typed, `Kd: 1:1:15, 18`) - the question, written once. Next runs defines **this round**: round 1
(all the space / the first N / a sample that keeps the corners) and every later round by its engine; *a new envelope
by hand* is an editor inside Next runs, filled from the space, that narrows ranges or adds values between existing
ones. Next runs shows a compact read-only summary of the space ("edit in Columns"); Columns shows one line "the next
round is chosen in Next runs ->". A round that asks for a value outside the space asks "widen the space?" - the two
never disagree. Move what today sits in the wrong step (keep the saved fields; only the screens move). e2e: define a
space, run round 1, hand-edit round 2 in Next runs, see Columns unchanged unless widened.

**SX3 - Design choices, nested to any depth (the "hyper-parameter").** A third kind of input, beside *parameter*
(I choose; the best combination is searched) and *scenario* (the world chooses; every value must hold): **Option**
(I choose, but only after seeing each value at its own best tuning).
- *Model.* A tree in the study file (new optional block, `study.schema.json` updated): an option column; for each of
  its values, the parameters that exist only under it, and further options under it, to any depth
  (`controller: PID {kp, kd, filter_type: A {fa}, B {fb1, fb2}}, LQR {q, r}`). Parameters not under any value are
  shared. A run's *branch* is its path in the tree (`controller=PID / filter_type=B`). A parameter outside its branch
  is "not applicable" - never a missing result, never a failure.
- *Columns.* The role *Option (compare)* on a column; under each of its values, pick the parameters (and options)
  that belong to it - an indented tree editor, en + he / RTL. The envelope is typed per branch.
- *Recognised in tables from outside (I have results).* A column that is empty / NaN / "-" exactly on the rows where
  another column has certain values is proposed as belonging under those values (`kp` empty where
  `controller=LQR` -> kp under PID). The proposal is shown in Columns to accept or change; nested levels found the
  same way, recursively. Backend: `svcore/sweep/columns.py` / `shape.py`; tests with a 2-level fixture.
- *Analysis.* The best set is chosen within each leaf branch (every scenario still has to hold), then each option
  level picks its best child: Results shows the tree - each node its best set, goal value, margins, the price against
  its siblings, "no set holds" with the closest one; folding to any level. Build on `question.split` and AcrossView's
  options view (one mechanism); *Split results by this* keeps meaning "per value of a scenario" and the screen says
  which is which.
- *Next runs.* Every engine runs per leaf branch (its own space, its own best) and the round is their union; a branch
  can be stopped ("drop LQR") by hand or by a rule (its best is worse than another's by more than X % for N rounds).
- Old studies have no tree = one branch = today's behaviour. **Ask** the owner with a screenshot of the tree editor
  and the Results tree before building the Next-runs part.

**SX4 - Changing values: formulas first, a cell correction last.**
- *Table tools* gets a clear first entry: **New column from a formula** (the existing per-run `DerivedEditor`,
  reachable from Table tools and from a column's menu - one mechanism, two entry points), with ready one-click
  transforms on a chosen column: x factor, + offset, deg -> rad, rad -> deg, abs, sin, cos, wrap to ±180 / ±π,
  and "mean / min / max / sum of several columns" (pick columns -> formula filled in). Each makes a new column
  (the raw column is never overwritten; it can be hidden), named `<col>_rad` etc., editable after.
- New row functions in the ONE whitelist (`svcore/formula.py ROW_FUNCTIONS` + `svcore/sweep/derived.py`): `deg2rad`,
  `rad2deg`, `hypot`, `wrap180`, `wrappi`, n-ary `mean(a, b, ...)`, `sum(...)`, n-ary `min`/`max` (today pairwise),
  `pow`. Backend tests for each (NaN handling, text columns -> clear error).
- *Fix a value* becomes **Correct one cell (a typo or a bad result)**, folded last, with a hint saying when to use
  it ("one run wrote a wrong number; the file stays as it is, the study remembers the correction"). Saved `cells`
  keep working.
- Other modifications worth having (build the cheap ones, list the rest in the spec's *Later*): unit change of a
  column (scale + unit label together), drop/keep rows (exists), bins (exists).

**SX5 - How a set is judged, honestly.** Today the goal and the conditions are judged at their worst case over the
scenarios, whatever *Outputs per set* says; the label is right but the control misleads. Make it explicit and
choosable per goal: **Judge each set by: worst case (default, today) / mean / median / p90 / best case** (a new
optional field on the goal; default = worst = old files unchanged), and per condition *must hold in: every scenario
(today) / at least N % of the runs*. *Outputs per set* is renamed **Other outputs shown per set as** and moved next
to the sets table it affects. The best-set label shows the real choice ("energy_wh · mean over scenarios
(minimize)"). Server: `evaluate.py` / `decision.py`; robust mode keeps working with each choice. Tests: the same
table ranked by worst vs mean gives different best sets (a fixture made so).

**SX6 - The best set lives in Results.** Results opens with the best-set card (what holds, the best, its margins,
*Run near it* / *Export*), then the sets table and the views. Goal keeps only a one-line live answer ("42 of 360
sets hold · best energy_wh = 50.99 -> Results") as a link. Nothing is shown twice in full.

**SX7 - Groups that do something, or out of the way.** After the audit: a group is a named set of runs. Make each
action visible: a click on a group highlights its runs in every view and shows its count and statistics next to
*All*; *Compare two groups* (pick two: their outputs side by side, the difference); *Keep only this group* / *Exclude
it* (through the server's `select.py`, the whole table); export it. *Save as group* is disabled with a tooltip until
a brush exists, and a short how-to with a picture appears the first time. If the audit finds groups add nothing the
rest does not, **ask** the owner whether to fold them into the views' context menu instead.

**SX8 - Run from the app: a guided example for every case, working with its defaults.**
- *Press Run and it works - on every machine, the installed packages included.* The example model is built into the
  app (`signalviewer-cli study demo-sim`, already there; extend it: the PID model with scenarios, the option tree of
  SX3, a run that fails on purpose, a run that writes many rows), so the default command needs no Python, no script and
  no setup of the user's; the results folder defaults to a fresh folder under the study's own folder. Every field of
  Run settings and Next runs has a default with which the example runs to its end; the user only presses
  **Run the round** (and *Next round* / *Run until done*). The same example also opens with its source script
  (`examples/run_envelope/*.py`) to show what "your own program" looks like.
- *One example, every option.* The example study is not tied to one engine: switching *The next round: chosen by*
  (the envelope's next part / near the best / genetic / my optimizer / a new envelope by hand), the run mode (one at
  a time / N in parallel / a wrapper for the whole round / one `envelope.json`), how results are merged (the app /
  the wrapper / a merge program) or the stop condition, and pressing Run, must work for each choice with its defaults
  (*my optimizer* defaults to the bundled `my_optimizer.py` run by the app itself; Optuna only when installed - said
  on screen otherwise). An e2e test walks the matrix: each engine x each run mode, to the end state (the rounds done,
  the best set shown) - kept short (a tiny envelope, two rounds).
- In *Run from the app*, a **Try it with an example**
chooser (and the same cards under Help -> Examples, Sweeps). Each case is a tiny, deterministic, offline Python
model (seconds per round; built from `examples/run_envelope/` and `examples/smart_sweep_demo/`, generated as
`sv-example` says) that fills the study - envelope, command, results folder, goal - and opens a short **checklist**
beside it: what to press, what you should see, what it shows about this case, and "now put your own program here"
(which field to change). The cases:
- one program per run, one at a time; N in parallel; a wrapper that gets the whole round; the round as one
  `envelope.json`;
- results: one row per file / many rows per file / files of any name; merged by the app / by the wrapper / by a merge
  program of yours; the results folder emptied first;
- the next round chosen by: the envelope's next part, near the best, genetic, my optimizer (`my_optimizer.py`,
  `optuna_optimizer.py` when installed - otherwise said), a new envelope by hand; each with its stop condition
  (rounds, no better for N rounds, a goal value reached), and a failing run (to show how failures are shown).
- design choices: a 2-level option tree (`controller: PID / LQR`, `filter_type: A / B` under PID) run from the
  app round after round, and the same as a ready table with empty cells for *I have results* (recognised by itself).
Each case has an e2e test that runs it to its end state (the rounds done, the best set shown). The checklist steps are
in en + he. **Ask** the owner with screenshots after the first two cases, before building the rest.

**SX9 - Each button explains itself.** In Next runs and Run settings every choice has a one-line hint of what it
does and a "Try it" link that opens the matching SX8 case. `demoGuide.ts` is reused, not duplicated.

**SX10 - AI agents: everything of this round, also for agents.** Per AG (`docs/dev/SPEC_AGENTS.md`, CLAUDE.md
"Skills"): every new ability is a CLI command or flag (and so an MCP tool at once - `signalviewer/mcp.py` is made from
the CLI's parser), with the one JSON contract: derived columns and the new row functions (SX4); *judge each set by*
(SX5); the option tree - define it, recognise it in a table, the best per branch (SX3); groups (SX7); the space vs the
round, every next-round engine and run mode, stop conditions, `run-until-done` headless (SX2, SX8); the examples by
name (`signalviewer-cli study example <name> --out dir`, then run it). The skill `signalviewer-sweeps` updated (steps,
*Try it* lines that run the built-in example end to end); `tests/test_agent_skills.py` green; `docs/agents.md` and
`docs/command-line.md` updated. An agent can do the whole loop the user does: open an example, change the engine, run
rounds, read the best set and the options tree as JSON.

**SX11 - The welcome page.** Examples in front: the three Sweeps paths and an examples gallery (filtered by area:
flight logs, signals, messages, Sweeps, reports) take the main space; recent files become a compact list (5, "more")
at the side / below. Screenshot both themes and he; **ask** the owner with the screenshot before pushing.
Update `tools/make_readme_media.py` scenes that show the welcome page.

**SX12 - Release.** The whole e2e suite once, `[ci]` on the last commit, then `sv-release`: the next minor version in
the five files, CHANGELOG with highlights, README / docs review (features, limitations, the Sweeps pages, Hebrew
section), the pictures of Sweeps and the welcome page refreshed. The owner tags.

## Handing over to a new session (owner: "if the context starts to be large start a new session")
Hand over at a clean point - a part finished, committed, pushed, its checks run - when ANY holds: the conversation was
summarised once; three parts finished in this session; details you need are lost. Never mid-part.
1. Everything committed and pushed to main.
2. TASKS.md: the SX row says which parts are done, which is next, anything half-known (a decision, a flaky test, a
   place in the code); a Log line "handover after SXn". Commit, push.
3. `create_session` (claude-code-remote): `source_url` this repository, `title` "SX round - from SX<next>", `prompt` =
   the whole text of `docs/dev/SX_SESSION_PROMPT.md` below the line, unchanged. No model / effort unless the owner asked.
4. Tell the owner in one short Hebrew message what finished, the new session's link, and that this one stops. Stop.
If `create_session` fails: steps 1-2, give the owner this prompt to paste, stop.
The session that finishes SX12 ends the round with a short Hebrew summary: what changed, how to see it, and his
commands to tag the version.
