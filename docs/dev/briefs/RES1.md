# RES-1: Results tells the truth at a glance, one next step, a list that says it is a list (brainstorm, 2026-12-28; INTO 1.65)

Seen by a reviewer who walked the whole flow (pictures: scratchpad pics/NN.png). The owner's rules hold: in sight, not crowded, plain words, one place for a thing. The command and the folder stay always open (his word; the reviewer's idea to fold them is refused).

## A. The five
1. **A list of values shuts the search in and nobody says so.** kd typed `0.2, 1`: 176 runs later only 0.2 and 1 were tried, and Results said "good only at kd = 1". The same study with ranges found a better one (4.948 against 5.036). Under each *Parameter*'s
   values: a list of numbers says *only these 2 values* with the switch *search between them too*; a range says *4 values first, then anything from 0.5 to 2*. Words, and whole numbers where the list holds only whole numbers, search whole numbers between. Old studies and a new
   list keep today's meaning until the switch is pressed. In Results and when the loop ends: *kd was tried only at 0.2 and 1* + *Search between*. (backend: next_sets.py ~85 Space; a key on the parameter, in both schemas, the CLI and the skill.)
2. **Nothing meets the limit: the picture must be of the limit.** With none holding, the picture draws the broken limit's column (the worst one) with its line and the good side shaded. With some holding: filled points meet every limit, hollow ones
   break one, a legend in words, the broken limit on hover. The same in the summary page and the report. (sweeps/pictureOf.ts:50, 100-126; picture.ts:114.)
3. **One next step, worked out once.** Results' black button and Run's proposal come from the same answer, same words and number (*Next: round 2, 40 runs towards the limit*). After a decision the black button is the summary page, beside it *Copy the command*;
   *with a recording* only where a recording is set up.
4. **Why it stopped, and that a better one than the choice was found**, above the headline of Results and in the run bar's words: *Stopped after round 5: 2 rounds with nothing better. A better one than your choice was found: 5.036 instead of 6.243 (-19 %)* [Take it] [Keep mine]. The choice never changes by
   itself. *Keep mine* is remembered until a better one still comes.
5. **How sure the best is, counted one way, in one sentence everywhere** (Results, Run, summary, report, CLI): *4 neighbours: 1 ran and breaks the limit, 3 not run yet* [Run them: 4 runs]. (i18n/sweepsConclude.ts:29-33, 154-156, 366-369, and the server's own sentence.)

## B. Smaller
- *Try one* needs no saved study: it runs in a temporary place of the app (the same code; the folder is said), else its button says *saves the study first*.
- Results the trial found: *Add them* has the limit and *better* right there.
- `0.5 to 2 step 0.5` stays as typed; what it was read as is said beside it.
- The best so far (before anything holds: the distance from the limits) drawn small in sight on Run while rounds go, with numbers on its axis.
- *Rounds so far* names a round by the way it was really chosen. `24 of 40 came back` in place of *Back* and *Sent*.
- When hardly anything is expected of another round, it is said before the round is offered.
- The report's title is the study's name; parts for Sweeps first when it is opened from Sweeps.
- *Page for the boss* -> *One-page summary* / *סיכום בעמוד אחד*. *Decide, in full* becomes part of Results if it is less than half a day; else its answer is not repeated with buttons of its own.
- The table of the best shows the limits' columns, not the goal alone.
- Advanced loses *The values to run* (a copy of Columns) and *Study file*.

## C. What the engine knows now and the screen must say (branch agent/eng1, the manager's; merged before this starts)
A progress point carries: `within` {values, best} (only then) - the best of all lies outside the ranges or conditions typed now, this one is the best inside (*the best (x 9) lies outside the range typed now; the search goes on from x 4* [Widen] ); `jumps` - results beside each other differ by this part of how
much the goal changes (*Combinations beside each other give results that jump: the program may give another result for the same inputs, and the best may be a lucky run* [Run the best 3 times more] [Use Monte Carlo]); `spread`. `steady` has `goal` {here, worst} and `sent` / `of`: steady is said only
when all came back, and with what the goal becomes at the worst of them.
From steer.py, cheap (0.06 s): `Steer.moves()` - under the distances on Run and in Results: *temp is moved mostly by power (66 %) and cool (27 %)*; a leave-one-out of each estimate - *the estimates foretell temp well, rise poorly*; `promise()` beside *converged*: *one more round is expected to better the goal by
less than 0.2 % of its range*.
A round of 152 at once is weaker than four of 38 (nothing of it is known while it is chosen): said once beside the size when it is over 60 and more than one round is asked for, as advice with the numbers, never as a stop.
Few seeds: *3 of 3 samples: too few to say 95 %* (montecarlo.py). Limits and no goal: among those that meet them the best is the one farthest inside (both engines: sweeps_common._rank, sweep/evaluate.py), said so.

Not now (after 1.65): a goal traded against a limit, a front of several goals aimed at, interactions of two parameters, comparing two studies; counting the trial's run in round 1.

Done when: a test per line; e2e of A1 (switch, run, a value between is tried), A2 (none holds / some hold), A3 (the two buttons say the same after round 1 and after a decision), A4, A5; pictures en / he, light / dark, 1280 / 1920; the fixed sentences
in older tests are changed only where the sentence changed.
