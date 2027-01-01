---
name: sv-agents
description: How the manager of a Signal Viewer session works with agents (explorer, builder, reviewer, architect) - when to use which, the brief, the owners of files, the loop from a task to main, reading a report, the guard hook. Use before handing any work to an agent.
---

# Working with agents (Signal Viewer; the owner, 2026-12-28)

The manager (the session itself) owns the result: understands, decides, splits, reads every diff, merges, checks, pushes.
**A report is a claim, not proof.** The agents are in `.claude/agents/`; what each may do is written there.

| Agent | For | Not for |
|---|---|---|
| explorer (Haiku) | a question whose answer lies in many files | a lookup of a few calls: do it yourself |
| builder (Sonnet) / builder-senior (Opus), own worktree | one task end to end, 1 hour of work or more | a fix of ten lines: do it yourself |
| reviewer (Sonnet) / reviewer-senior (Opus), fresh | every significant change, before the merge | a text, a test alone |
| architect (Fable) | one hard decision, a bug that survived two serious attempts | anything else; tell the owner in one line why |

A session that was open before an agent's file existed does not know it (*Agent type not found*): use a general agent with the same
model and `isolation: worktree`, and begin its brief with *Your role is written in `.claude/agents/builder.md`: read it and follow it*. A worktree
starts from GitHub's main, not from your commit: the brief names the commit to `git reset --hard` to.

**Three lanes, by what a mistake costs** (2026-12-31, after three Opus readings found 31 things in two changes that had green tests):

| Lane | What | Builds | Reads |
|---|---|---|---|
| costly | calculations and rules, saving and reading files, processes and locks, a change of structure | builder-senior | reviewer-senior: before the build, the cases that would break it; after it, the change; then the fixes |
| ordinary | a screen, texts, a defined fix | builder (Sonnet) | reviewer (Sonnet), once |
| small | up to about 30 lines | the manager | the tests |

Flat: everybody reports to the manager, no agent runs agents. The manager builds nothing big: while he does, reports wait for him.

Split by task, never by backend / frontend. At most **2 builders** at once on 4 cores (3 only when one of them runs no tests), only on tasks that share no file. The files usual to
collide: `frontend/src/sweeps/i18n.ts`, `i18n/study.ts` and its Hebrew, `study.css`, `loop.py`. Two tasks need one: one after the
other, or you add the lines yourself.

## The loop

understand -> plan (3-6 lines in the brief, who owns which files) -> brief -> build -> **read the diff** -> review -> fixes back to
the *same* builder (SendMessage: it still knows the task) -> the *same* reviewer verifies them (fixes break things too) -> **one** whole check on the branch, only now -> merge with **`python tools/land.py agent/<task> "Merge ..."`** (merges, looks for marks of a conflict, compiles, tests, and only then pushes; after a conflict: `--push`)
-> TASKS.md, CHANGELOG, ROADMAP -> `git worktree remove` and the branch.
**A test red twice on one branch stops the merge until its cause is known**, also when it is green the third time and "only slow": that was a wrong answer on main for two hours (2026-12-31).

Reading the diff: `git diff --stat BASE..agent/x` first (a file that is not theirs? stop), `python tools/layers.py gone` in the branch's worktree (a test that left: why?), then the code, then the tests: would each
fail without the change? (`git stash` the source, run the test). An existing test that was changed: why?

## The brief

```
Goal and why (the user's words if there are any)
Start from commit <sha>. Branch agent/<task>.
Done when: what can be checked, one per line
Yours: files.  Not yours: files (and who has them)
Start reading: file:function, 3-6 places
Known / ruled out: what was measured or tried
Checks to run: the exact commands
```
Point to files, do not paste them. Texts and names of a screen are decided in the brief, in both languages, when they matter.

## The checks

While building: only what the change touches (`sv-checks` §2-3). The machine has 4 cores: one e2e file or one quick_check at a
time, beside builders only what is needed. The full suites once, at the end of the round.

## The guard

`.claude/hooks/guard.py` (`.claude/settings.json`) stops two things for everyone, agents too: a force push and creating a tag (a
release or a preview makes one). It needs `python3` on the PATH. Its tests:
`backend/tests/test_agent_guard.py`. A change of the version is not blocked (owner, 2026-12-29); it is made when he asks for a release.
