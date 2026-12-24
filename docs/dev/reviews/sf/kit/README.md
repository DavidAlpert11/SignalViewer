# The kit of the Sweeps work: how it was built, tested by "people" and signed
- `SIGNBUILT.md`: what a signer is told (`$KIT` = where you copied the kit). The checks: `../acceptance.md`. What was found: `../sign_built_1..3.md`.
- `../people_test/round2/`: the brief for people who see only the screen (`HUMAN2.md`), the test program with a trap (one solid place, one on a single value), `mk.py` + `mk2.py` (a colleague's study with failed runs). The eyes: `../people_test/eyes_*.{sh,py}`.
- `tables/`: three suppliers' tables (each combination at ONE wind) and one with rounds.
- `start.sh`, `e2e.sh`: the app on a port of its own; e2e files with an honest summary.

## Working with several builders on one machine (4 cores)
- A git worktree each (`git worktree add ../x -b x`), `frontend/node_modules` a LINK to the main checkout's: never `npm ci` / `npm install` in a worktree, `npm run build` before any e2e (else run.py runs npm ci and wipes it for all).
- One integration worktree that only the manager touches; builders commit, never push; the manager merges, builds, runs the e2e that touch it, pushes main. e2e run from another worktree with a copied dist.
- At most 3 - 4 agents at once. Each builder owns files; a line needed in another's file is asked for. Stop programs by their pid, never by name.
- Under load the speed tests (`objectDetect`, `similar`, `test_demo`'s minute) fail: run them again alone. A test that fails "sometimes" was a real bug twice.
- A short brief per builder: what was seen, what is right, which files, "failing test first", "short hand-over: what was not checked".
- After every merge the whole Vitest, not the area's: it found what the parts did not.
