# SWP-1 brief R: the Run screen says what each round does, and what it reached

**Goal and why.** The owner (2026-12-28): the round's size could not be set ("8192, then 2048, then suddenly 20, with no way back"), *until converged* was behind a menu, it was
not clear how a round moves towards the best. The engine now chooses by the limits and the goal together (`svcore/steer.py`, `next_sets.next_runs`, `reach.py`); the screen must show it.

**Done when**
1. **The plan line**, always in sight between the answer's title and the notices (not while a round runs), one sentence of controls:
   - before round 1: *Round 1: [a grid / the first / a spread / where / all ▾] [20] combinations · run [this round ▾] ...*
   - after it: *Each round [20] combinations, chosen [near the best ▾] · run [one round ▾ | until it converges]* and, only with *until it converges*: *· stop [when the best no longer improves ▾]*.
   The number is `next.batch` for near / genetic / external and `next.pick.n` for the next of the values typed; for a way that has no size (*all that are left*) it is not shown. The number typed stays
   the number until it is typed again, whatever way is chosen (changing the way carries the number over between `batch` and `pick.n`). The grid of round 1 says its count instead of a field.
2. **One button that does what the line says**: *one round* -> `loopAct(t, "next", shown)`, label as today; *until it converges* -> `loopAct(t, "run")`, label *Run until it converges*. The choice is kept in the
   study (`next.run`: "round" | "converge", optional, default round; schema + `studyTypes`), through `editStudy` (one Undo). *Run until a stop condition* leaves the More menu; the stop's six fields open from
   the line (the existing `StopWhen`), its default said in words. The classes tests know (`lp-next`, `rc-run`, `lp-run`, `lp-strategy`, `lp-stop-*`) stay on the control that does the same thing.
3. **What was reached**, under the title from the first round that came back (`loopProgress.reach`, shape: `reach.of` in `backend/svcore/reach.py`): *12 of 60 combinations meet every limit (4 from round 3)*; none: *None of 60 meets
   every limit yet*, then the nearest: a small row per limit - its name, how far over in its own units and in which scenario, a bar by `far` (0 = met) -, which limit keeps it out most, and
   *nearer than after round 2 / no nearer*. One line until opened for the rest (rounds so far: a tiny line of `total` per round is enough). `state === "no_solution"`: *No solution found: ...* with that
   nearest combination and what to do (go on, loosen the limit that blocks, widen a parameter); never the word converged.
4. **Why each run**: the table of the next round and of the round sent has a *Why* cell per combination, from the round's `extra.why` (each `{values, kind: limits|best|edge|explore, limit, now, expected, chance,
   moves, from}`; made by `next_sets._said`, kept for the first 200): *towards miss < 12: 5.8 over in the nearest, 1.2 expected* / *a better goal, angle and mass moved* / *at the edge of load < 22* / *far from
   everything tried*. `loop.round_table` gives it per row (`why`); a round with none has no such column. The reasons `limits` and `explore` get words wherever `cpReason_*` are read.
5. The sentence under the title (`RoundMath`, *6 new combinations near the best*) says by what: towards the limits, or better inside them.
6. English and Hebrew, right to left, both themes, 1280 px and 1920 px wide with no line cut.
7. Tests: Vitest for the words and for carrying the number over; backend for `why` in `round_table`; e2e: a new `test_sweeps_plan_line.py` (Hebrew too): set 7 combinations, the next round has 7, change the way and
   back - still 7; *until it converges* from the line runs to its end; nothing meets the limits -> the nearest is shown. Existing e2e that opened *More ▸ Run until* go through the line instead.

**Rules.** Everyday choices in sight, rare ones in Advanced; a control in one place only. Short plain words. Colours from `index.css` variables.
**Start reading:** `frontend/src/components/sweeps/RunPanel.tsx` (NextRound, HowChosen, RoundsMore), `LoopSection.tsx`, `NextChoice.tsx`, `RunMore.tsx`, `RunTable.tsx`, `sweeps/nextWay.ts`, `sweeps/loopAct.ts`, `backend/svcore/loop.py` (`round_table`, `_with_new`, `_sent_table`, `progress`).
