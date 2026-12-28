# SWP-5: one clear place to run from - the run bar (owner, 2026-12-28)

His words: "About running in general - is a button like *Play* not right, in a clear place, not up there at the top but in a
central, clear place?" Decided by the manager: yes, a bar that is always in the same place, as the bar of a player.

## What is on the screen
A bar at the bottom of the Run step (above the status bar), over the whole width of the page beside the rail, always in sight
however far the page is scrolled; it never covers content (the page ends above it).
- **In its middle one large round button.** ▶ when nothing runs; while rounds run ⏸ (pause: runs that go finish, none starts)
  and beside it ⏹ (stop). Paused: ▶ goes on. At least 44 px, the strongest thing on the screen, a word under or beside it.
- **Beside it, before, what the press will do**, in words: *Round 1: 24 runs* · *about 3 min* (when known) · *7 at once*. Here too stands *run: this round / 5 rounds / until
  it converges* (the choice there is now), so what is pressed and what it does are one thing.
- **On the other side**: *Try one*, *Advanced*, and while it runs the progress (a thin line along the top of the bar, *120 of 600 · round 7 · 40 min left*).
- **Cannot run yet**: the button is there, dimmed, and beside it the one thing missing with a press that goes to it (*Missing: values for kp*). A
  press on the dimmed button goes there too; nothing is ever pressed in silence.
- Stop asks nothing new: *after this round* / *now*, as today, from a small menu of ⏹; the default press is after this round.
The top of the page keeps the title (*Round 1: 24 runs*) and the choice of the runs; its black button and *Try one* / *Advanced* move to the bar: a control is in one place.

## Rules
- One way to do a thing: the bar uses the store's actions there are (loopAction, stop, pause: `sweeps/studyStore.ts`, `LoopSection.tsx`); no second logic. What a pause is:
  the entry of the list of what runs (`svcore/launch/jobs.py`, `paused`); the window *Runs* (branch agent/swp1-process, being built now) has the same power and
  writes the same place. If main has no route for it yet when you get there: build the bar with Stop only, leave the one place where Pause goes, say so in the report.
- The keyboard: Ctrl+Enter runs (as now), the same while running pauses / goes on; the letters mode (Ctrl+J) reaches every button; focus order: words, ▶, the rest. The
  title of the button says its key. `aria-label` says what it does with the numbers.
- Icons drawn in `frontend/src/icons.tsx`, not emoji. English and Hebrew: ▶ is not mirrored in RTL, the order of the bar's sides is. Light and dark, 1280x760 to 1920; at 1100
  px wide the words shorten, the button stays.
- The bar is only on the Run step. On the other steps of a study the status bar's line says what runs (as now).
- Tests that press the old button do so through helpers: move the helpers, keep what they check. Keep the class names tests use (`rn-go` and its buttons) on the moved buttons.

## Done when
e2e: a study that can run - one press on ▶ runs the round, the bar shows progress and ⏹, ends as ▶ again with the next round's words; a study that misses values - what is
missing is said by the button and the press goes there; stop after this round and now; keyboard only; the last row of a long table of runs can be scrolled above the
bar. Vitest for the words of the bar. Pictures looked at: cannot run, ready, running, ended; en / he, light / dark, 1280 / 1920.

# The second part: how big a round is, and how many rounds (owner, 2026-12-28: "this seems important to me, and a good idea")

His words: "Say I want a round to be counted once X permutations or runs ran. For example 152 permutations (and there are 3 scenarios, so times 3) - 7 can run at once, because we set
it so - then I want the runs to go and to be filled all the time so that there are always 7 active ... and then the round has ended. That is, the values to run are set by this. And
perhaps one can also set: run X rounds, with so and so many runs in each."

Measured on a program of 0.25 s, 152 runs, 7 at once: 7 were active 91 % of the time, 6 another 7 % (the start of a program, the end of the round). So the
filling is there; what is missing is saying it, and choosing it. What to build, in the words before the button:
- **One line that is the whole plan, read as a sentence:** *A round: [152] [combinations ▾] × 3 scenarios = 456 runs · [7] at once, always full · run [this round / [5] rounds / until it
  converges]* and under it, small: *5 rounds = 2,280 runs, about 50 min*.
- The number is of **combinations** or of **runs**, chosen beside it. Of runs: as many whole combinations as make at least that number (456 -> 152; 500 -> 167 = 501), and the line says
  what it came to. The study keeps combinations (`next.batch`, `start.pick.n`) - the runs are a way of typing it (a new optional `next.batch_in: "runs"` only so that the field shows what he typed).
- The same number holds for round 1 and for those after it, unless he sets round 1 apart (today: two numbers in two places, `start.pick` and `next.batch`; round 1's default *A few of each column's
  values* stays a choice, but typing a number means that number). Fewer left than asked: said (*only 90 combinations are left*).
- **[N] rounds**: exactly N rounds one after another, each chosen by the results of those before it, with no stop for convergence (a target and hours still stop, if set). `next.run: "rounds"` and
  `next.rounds: N` in both schemas; the same from the command line (`study loop --rounds N`), in study_advice and in the skill's text. The manager's list says *round 2 of 5*.
- *At once* here is the one number there is (`local_workers`, also in the window *Runs*), changeable while it runs.
- A typed number never resets the way the runs are chosen, and the other way round.
backend: loop.py's choice of the limit is `round_limit` / `_run_until`; loop.py is also being worked on in agent/swp1-process - keep the change there small, in a commit of its own.
Done when: a test that a round of 152 combinations and 3 scenarios sends 456 runs, that 7 are active whenever 7 are left to run (from the journal `runs.jsonl`: never fewer for longer
than a start takes), that `rounds: 3` makes exactly 3 rounds also when nothing gets better; e2e that types 152, sees 456, switches to runs, sees the same; runs 2 small rounds with one press.
