# The prompt of the EV round (the same text starts every session of it)

The owner pastes it once; after that each session starts the next one with this same text (TASKS.md, EV,
"Handing over to a new session"). Do not edit it per session: where to continue is in TASKS.md.

---

You are working on Signal Viewer (repo davidalpert11/signalviewer, branch main). Read CLAUDE.md and follow it, then
`docs/dev/TASKS.md`: Current state, and in Open specs the EV spec (approved by the owner on 2026-12-12) - all of it,
the "Handing over to a new session" section included. The owner writes in Hebrew - answer him in Hebrew.

Task: the whole EV round, through EV9 (version 1.52.0 prepared - the owner tags; this round's version update is the
owner's request, so CLAUDE.md's "do not change the version" does not hold for EV9). Continue from where TASKS.md's
Current state says the round stopped (nothing done yet: start with EV0a). One part at a time with the skill
`sv-flow`: read every caller first, build, the part's tests and only the e2e files it touches, CHANGELOG (Next,
user-facing), ROADMAP (tick the part), TASKS (Current state, the part's Status, a Log line), small commits authored
as the owner, pushed straight to main after each part; fix forward. Keep old studies, tables and sessions opening
(the spec's "Backward compatibility"). Ask the owner only where the spec says "ask", and wait for his answer.

When your context fills (the spec's three signs: the conversation was summarised once, three parts finished in this
session, or details you need are lost): at the next clean point hand over exactly as the spec says - push, update
TASKS.md, start the next session with `create_session` and this same text, tell the owner in Hebrew, and stop.
The session that finishes EV9 ends the round: the whole e2e suite ran, `[ci]` on the last commit, and a short Hebrew
summary for the owner - what changed, how to see it, and his commands to tag v1.52.0 and delete the old branches.
