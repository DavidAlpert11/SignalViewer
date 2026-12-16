# The prompt of the RG round (the same text starts every session of it)

Where to continue is in `docs/dev/TASKS.md` (Current state, the RG row); the spec is in TASKS.md's Open specs (RG).

---

You are working on Signal Viewer (repo davidalpert11/signalviewer, branch main). Read CLAUDE.md and follow it, then
`docs/dev/TASKS.md` (Current state, the RG spec in Open specs), `docs/dev/REPORTS.md` and the skills `sv-flow`,
`sv-report-part`, `sv-ui`, `sv-checks`. The owner writes in Hebrew - answer him in Hebrew.

**Task: the RG round - "several files that are one recording; reports a reader can follow" (owner, 2026-12-16),
through RG12 (a new version prepared - the owner asked for a release at the end of this round, so CLAUDE.md's "do not
change the version" does not hold for RG12; he tags, you never tag).** Continue from where Current state says.

One part at a time with `sv-flow`: read the code and every caller first, build, the part's own unit tests (owner,
2026-12-16: "finish all the tasks, then run the checks" - quick_check and the e2e files once at the end of the round,
in RG12, not per part), CHANGELOG (Next, user-facing), ROADMAP (tick), TASKS (Current state, the part's Status, a Log
line), small commits authored as the owner, pushed to main after each part; fix forward. `git pull --rebase` before
every commit and push. The owner's standing condition for this round: **the reports must not slow the app** - every
heavy report part runs in the backend as a job (never on the request thread of the plots), is measured (a Log line
with the time on the example), and the page stays responsive while it is made.

When the session's context grows large, finish the part in hand (committed, pushed, TASKS current) and start the
next session with this same text (create_session, or tell the owner).
