# Handoff of the Sweeps session to the managing session (written 2026-12-24)

One session manages everything from here. This page is what the **Sweeps session** leaves; the whole-app session left `HANDOFF_APP.md`. No work is open outside git: every builder's branch of the Sweeps session is in main.

**Sweeps made anew (SF-0 to SF-8): built, on main.** Seven of eight signers signed on the built app; new people who saw only the screen trusted it 2-3 of 5 in the first pass, 4 of 5 in the last. Rules, signed: `RUN_SWEEPS_FLOW.md` (A to W); what was found and how it was closed: `reviews/sf/`. Delete this page when all of it is done.

## The owner, in short
- Writes in Hebrew: answer in Hebrew, short and plain; code, commits, docs in English. Tell what is a fact that was run and what is an opinion. Say plainly what was not checked.
- His measure of every screen: **"wow, how beautiful, how simple"**; the main thing, not the trivial. Agents that simulate people test it, and **agents must agree on a solution before a visible change is built**.
- Work on without waiting; push finished work straight to main, fix forward, never rewrite main. Minimum checks while building, a thorough one at the end. **Never change the version unless he asks.**
- How he works with sweeps (rule T): his program runs from `bin/`, a value may be in `../model/config.xml:name`; he describes what was run, looks for a few good sets, asks solid or singular, what if an assumption changes, what a preferred value costs, decides and writes why, sometimes runs the same again with a recording (`../model/config.xml:record 1`).

## What is left, in this order
1. **Yael's signature** (the eighth; ready tables, in Hebrew). Her blockers K1 to K6 (`reviews/sf/sign_built_3.md`) are built; a fresh agent plays her by `reviews/sf/acceptance.md`, *h3 Yael*, and `reviews/sf/kit/SIGNBUILT.md`.
2. **Behind *More* / *Go deeper***, walked in part. Not walked yet: Plan round, The goals compared, Trade-off, Each {c} by itself, Together, the inside of Charts, Decide's *For engineers*. Old words left in the side panel of *Every run of ★* ("re-run list", the `{run_id}` hint).
3. **The guides** (GUIDE en / he 13, features, launcher, command-line, agents, the skill) were checked against the screens before the last day's changes. Check again: the page for the boss (one maker, *My conclusion*, "What is known of it"), saving asks before it replaces, runs of a round that is not counted (`--again`), limited outputs in the headline, neighbours' column, *Read the results now*, *Decide* and *Design choices*.
4. **The whole suites on the final tree**: see the Log line of 2026-12-24 in `TASKS.md` for what ran last and with what result; the whole e2e (about 180 files, not only the Sweeps ones), the whole backend, Vitest, `mkdocs build --strict`.
5. Then write **"Sweeps is done"** in `TASKS.md`: the branch `claude/wow-recordings` waits for it.

## Smaller things, known and not built
- *What if...?* of two conditions together ("gain 1 and payload 120", V6 in `reviews/sf/people_test/round4.md`).
- Notices about skipped rows and cells that are not numbers disappear after a few seconds; what the app says by itself should stay until answered (as the empty columns do).
- A neighbour that crashed at one wind and is over the limit at another is said to "lack a result": true, softer than it could be.
- A one-line note per round (idea); dead CSS of the old screens (`.sw-left` and others); `test_night::test_the_best_so_far` and the demo's one minute fail under load only.
- At a release: remake the pictures (`sv-media`: 23, 41, 60, 67, 68, 70 show older screens) and the example reports in `examples/sweeps/*.html` (old words); `docs/validation.md`; What's new.

## Waiting for the owner
1. **The area's Hebrew name**: "סריקות" (proposed; two of the agents asked for a change) or "מעטפות ריצה" (today). One string family in `i18n/he`, the guides and the glossary.
2. His five-minute check on Windows of a long night: closing the window while a round runs asks; the computer stays awake (`powercfg /requests` lists the app); after killing the app the round goes on with the missing runs only.
3. Screens behind *More* that are a second way to something (nothing was removed; he decides): *Design choices* for several tables (Results' table x wind shows it); *Every run of ★* and *Show ★ in Data* (one panel, as a click on a row); *Decide, in full* without an assumption (only margins and the runners-up's cost are extra); *One line per run* when each combination ran once; the *Journal* (the report's "how it was done").
4. *Decide, in full*, when no combination meets the limits in every case of an assumption, heads its offer "Recommendation": keep the word?

## How it was worked, so that it can go on
`reviews/sf/kit/README.md`: builders in worktrees, people who see only the screen, signers, the e2e summary that does not lie. What was learned: `WOW_APP.md`, *What was learned in Sweeps*. The two rules that ended most of the untrue sentences: the server decides what is said, the page prints it (W7 to W9); one function decides what meets the limits (W8). The random walk that checks sentences against rows: `backend/tests/test_sweep_head.py`; extend it whenever a new kind of sentence is added.
The worktrees, scratch files and agents of the old sessions are gone with their machines; nothing that matters is only there.
