# What holds for every agent of wave 2 (Signal Viewer 1.65)

You are one of a few agents working side by side; a managing session reads your diff, merges and pushes. Read first: `CLAUDE.md` (Invariants, Style),
`docs/dev/RUN_1_65.md` (*How it is run*, *Rules that hold for every agent*, your row of *Wave 2*), and in `docs/dev/TASKS.md` your items of the 1.65 spec. `docs/dev/ARCHITECTURE.md` is the code in five minutes;
`python tools/arch.py where NAME` / `tests` instead of many greps.

- Work ONLY in your worktree (path below), on its branch. It has its own `frontend/node_modules`. Never touch `/home/user/SignalViewer` or another agent's worktree. Never push, never tag, never change the version.
- Only the files you own. A change needed elsewhere: do not make it, write it in your answer. Shared files (`frontend/src/api.ts`, `i18n/`, `index.css`, `CHANGELOG.md`): only what the brief says, in a block of your own. Never `docs/dev/TASKS.md` / `ROADMAP.md`.
- This wave changes what a person sees, exactly as the spec says and no further. Every string in English and Hebrew (simple Hebrew; `docs/dev/GLOSSARY.he.md`: signal = סיגנל), right-to-left and dark looked at. Saved sessions open as before.
- Reproduce the fault first (a failing test, or a picture of it), then change. Look yourself at a picture of every screen you changed, at deviceScaleFactor 2, saved in your scratch folder: before and after, English and Hebrew; name the files in your answer.
- Whether a thing in the world is right (a landing point, a wind) is checked against a truth you know (a simulation, a recorded landing), and what does not hold is said with its number.
- Four cores for four agents: run only your own test files, at most `-n 2`, long ones in the background; no whole suite, no whole e2e. At most one e2e file at a time (`export SV_CHROMIUM=/opt/pw-browsers/chromium`; build the UI first; do not edit `frontend/src` while it runs).
  Load makes time measurements lie: measure an area's time twice, and say what else ran.
- A process you started is stopped by its own id, never `pkill -f`. Temporary files: a folder of your own under your scratchpad/<your letter>.
- Small commits, each one coherent and green, authored as the repository is configured, each message ending with the two attribution lines of the session (Co-Authored-By, Claude-Session).
- While building: only the tests of the files you change. Before you end, once: `python tools/quick_check.py` (fast checks, core and what the change touches; ~3 min); also `python tools/make_api_types.py` when an answer of objects / maps changed. In it: mypy (`cd backend && python -m mypy --config-file ../pyproject.toml app svcore signalviewer`) when Python changed, `npx tsc -b` and your Vitest files when the UI changed. Python 3.9 must still read every file.
- A line under `## Next` in `CHANGELOG.md` for what a person will see, in his words.
- Finish the area: two ways to do one thing do not stay. If you cannot finish, commit what is green and say exactly what is left.
- Your final answer is data for the manager, in English, short: what changed (commits), each line of *Done when* with its evidence (command and result), numbers before / after, what you did not do, what you found outside your files.
