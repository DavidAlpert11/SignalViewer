# Shared brief - planning only
Read first: /home/user/SignalViewer/docs/dev/RUN_SWEEPS_FLOW.md (the owner's needs, decisions, 10 proposals), then CLAUDE.md's Invariants.
Look at the sketches it names (docs/dev/sketches/*.html).
**Read-only on the repo.** Do not edit, build, commit, or start other agents. RN-2 (the Run screen, proposal 3) is being built elsewhere and is
NOT on main: judge its design, do not propose rebuilding from today's code as if it did not exist.
Write everything of yours under /tmp/claude-0/s/674001051928/scratchpad/<your key>/ ; the report goes to /tmp/claude-0/s/674001051928/scratchpad/reports/<your key>.md.

App: `/tmp/claude-0/s/674001051928/scratchpad/kit/start.sh PORT /tmp/claude-0/s/674001051928/scratchpad/<your key>/home` (own port, clean home, already built; prints the pid, also in home/pid; kill that pid at the end, never pkill).
Browser: `cd /tmp/claude-0/s/674001051928/scratchpad/kit`, or PYTHONPATH there; `from sv import app`; `with app(PORT, OUTDIR, lang='en'|'he') as pg:` gives a page on Sweeps, `pg.shot('name')`, `pg.errors`.
Look at your screenshots with Read. Selectors and helpers: tests/e2e/test_sweeps_*.py, test_study_loop.py; state: window.__svStudy.state(), window.__svSweeps.
Copy sample material into your own folder before use: kit/exe/project (bin/Program, model/config.xml; see its docstring: PROGRAM_ROUND, PROGRAM_CASE), kit/tables/*.csv.
Work economically: 4 agents share 4 cores. Keep each script about a minute or less; write several states per script; run independent scripts together
(two at most). No test suites. Do not guess: say for each finding *seen* (screenshot / command) or *read* (file:line).

The owner is an engineer, not a UI expert; he wants it SIMPLE. Challenge the proposals: for each that concerns you say keep / change / drop and why, with
the simplest thing that meets the need. Fewer controls beat more. Prefer cutting proposals that solve rare problems.
Report: under 1500 words, English, plain; most important first; ends with "Questions only the owner can answer" (max 5, each with your recommended answer).
Your final message: the report's path and its 10 most important lines only.
