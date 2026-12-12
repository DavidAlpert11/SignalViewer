# The prompt to start the EV round (paste it into a new Claude Code session)

You are working on Signal Viewer (repo davidalpert11/signalviewer, branch main). Read CLAUDE.md and follow it, then
`docs/dev/TASKS.md` (Current state; Open specs - the EV spec, approved by the owner on 2026-12-12). The owner writes
in Hebrew - answer him in Hebrew. Do not change the version. Build the EV spec part by part in its order (EV0a ...
EV0g, then EV1 ... EV8), one part at a time, with the skill `sv-flow`: read every caller first, build, the part's
tests and only the e2e files it touches, CHANGELOG (Next, user-facing), ROADMAP (tick the part), TASKS (Current
state, the part's Status, a Log line), small commits authored as the owner, pushed straight to main after each
part (the owner's decision for this round); fix forward. Keep old studies, tables and sessions opening (the spec's
"Backward compatibility"). Ask the owner only where the spec says "ask". At the end: the whole e2e suite once,
`[ci]` on the last commit, and a short summary in Hebrew of what changed, how to see it, and what is left.
Task: the EV spec, starting with EV0a.
