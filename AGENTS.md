# For any AI agent or developer that comes to this repository

Everything needed to go on is here, in git. Nothing that matters lives only in a conversation.

1. **The rules:** [`CLAUDE.md`](CLAUDE.md). They hold for every agent, whatever its name; read it whole before the first change.
2. **What is in hand, and the next step:** [`docs/dev/briefs/NEXT.md`](docs/dev/briefs/NEXT.md); the owner's orders: [`NEXT_PROMPT.md`](docs/dev/briefs/NEXT_PROMPT.md); smaller open things: [`docs/dev/TASKS.md`](docs/dev/TASKS.md).
3. **What the owner said that outlives a task:** [`docs/dev/OWNER.md`](docs/dev/OWNER.md). Where the product goes: [`docs/dev/VISION.md`](docs/dev/VISION.md). The owner writes in Hebrew and is answered in Hebrew; code, commits and docs are English.
4. **Who works here and how:** [`.claude/skills/sv-company/SKILL.md`](.claude/skills/sv-company/SKILL.md) (the company, its roles, how to start, to go on and to hand over) and [`sv-agents`](.claude/skills/sv-agents/SKILL.md) (a brief, a reading, a merge). The roles themselves: [`.claude/agents/`](.claude/agents/).
   An agent that cannot start others does the roles one after the other: builds, then reads its own work as the reviewer with fresh cases, then merges.
5. **How things are done:** each folder of [`.claude/skills/`](.claude/skills/) is a plain text with commands: `sv-checks` (set up a machine, run the tests), `sv-flow` (a task from words to main), `sv-ui`, `sv-release` and more.
6. **The code:** [`docs/dev/ARCHITECTURE.md`](docs/dev/ARCHITECTURE.md), five minutes. The numbers that must hold: [`docs/dev/ACCURACY.md`](docs/dev/ACCURACY.md).

Unfinished work is on branches `agent/<task>`, each named in `NEXT.md`. The way back to the last release: branch `backup/v1.65.1-before-2.0`.
**Back up as you go:** `python tools/backup_work.py` pushes every `agent/*` branch and says what is not committed; a machine in the cloud is taken away without a word.
Never: a tag, a release, a pull request he did not ask for, a force push, deleting somebody's data, a weaker test. Those are the owner's. In Claude Code a hook stops some of them (`.claude/hooks/guard.py`); elsewhere nothing does but this line.
Names of tools (`SendMessage`, `create_session`, `/sv-company`) and of models in the company's pages are Claude Code's: read them as "ask the one who built it", "open a new session", "a strong model" and "a quick one".
