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
