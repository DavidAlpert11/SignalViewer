# Why did this jump here? - Adi's reading before the build (WHY_HERE.md at 5c9a23ab1), 2026-12-31
Made-up recordings with a known answer, run through `what_changed` (svcore/investigate_runs.py). Scripts beside this file: q1.py (part 1),
q2.py (part 2), q3.py, q3b.py, q3c.py (part 3). "Seen": run. "Read": from the code only.

## 0. Can the event be set today?
- `ChangedRequest.event` and `/api/firstchange` take it. **The page sends one, but the user cannot choose it**: it comes from `suggestCondition`
  (the most unusual signal), or from a case opened again (WhatChanged.tsx:92, 146, 155). (read)
- **The command line cannot**: `changed` has `--signals`, which says which signals are LOOKED AT, not which one is asked about
  (cli.py:2170, investigation.py `changed`). `--signal` beside `--signals` would be misread: call it `--about NAME`. (read)
- What `event` does today: the event is never "the likely first" of its cluster, and the 30 best get a part `shape` (their lag against it).
  It does not say whether it jumped, or when, and what changed AFTER it stays in the same ranking. (read)

## 1. What it says today
S jumps by 10; its predecessor P jumps by 10, 0.05-0.8 s before; 5-60 signals, 10-400 Hz mixed, 0-2 that follow S; the rest noise, sines,
drifts and walks. "Loud": one unrelated signal jumps by 1000 within -0.9 .. +0.5 s. The stretch: 0.2 s before S to 0.8 s after.
120 recordings a line; noise is a part of the jump. Rank of P in %, S itself not counted: first / second / later / absent.

| | noise | asked about | page today | event = S given | command (by time) |
|---|---|---|---|---|---|
| loud | 0 | loud 100 % | 72/16/12/0 | 34/48/18/0 | 38/32/31/0 |
| loud | 5 % | loud 100 % | 77/12/12/0 | 49/38/13/0 | 42/31/27/0 |
| loud | 10 % | loud 100 % | 77/13/10/0 | 37/47/17/0 | 35/38/27/0 |
| loud | 20 % | loud 100 % | 59/12/26/3 | 16/49/32/3 | 37/28/32/3 |
| alone | 0 | another 100 % | 27/22/52/0 | 79/14/7/0 | 56/23/21/0 |
| alone | 5 % | S 38 % | 63/18/18/0 | 83/12/4/0 | 50/28/22/0 |
| alone | 10 % | S 39 % | 59/20/21/0 | 82/13/5/0 | 52/25/23/0 |
| alone | 20 % | S 16 % | 52/20/23/4 | 57/24/15/4 | 48/25/23/4 |

- **The owner is right:** with a louder jump beside it, the question was about the loud one in 720 of 720 (all six noise levels).
- **Giving the event is not enough.** Alone: P first in 77-88 % up to 15 % noise. With a loud one: 16-52 %, because the loud one is now a candidate,
  and the score counts how strong a change is, not how it belongs to S. The page's higher number there is no merit: the loud signal is
  then the event, and is taken out of the ranking.
- With ONE jump a loud signal that happens to move first cannot be told from a cause by any score. Say both, by time. Only the other jumps tell.

## 2. The cases that break it (S at 30 s; 60 recordings each; event = S)
| Case | Today (seen) | The right answer, in words |
|---|---|---|
| Common cause not recorded: P +0.1 s, S +0.4 s | P first, 100 % | "P changed 0.3 s before it." Never "P leads". A line under every answer: "Something not recorded may have moved both." |
| P at 5 Hz changes 0.05 s before S at 100 Hz | P AFTER S in 87 % | "P is recorded every 0.2 s: it changed between 29.8 and 30.0 s. Which came first cannot be told." |
| The other way: S at 5 Hz truly first | P BEFORE S in 82 % | the same; and "cannot tell" when the two times are closer than the two sample times together |
| Ramps of 1 s, P truly first by 0.1 s, P noise 15 %, S 0.5 % | P AFTER S, **100 %** | a noisy signal is seen late: noise x k x rise time / size (here 0.6 s). This goes into "how well is the time known"; else "cannot tell". **Not in the brief, and the worst one** |
| Slow drift of 10 s that ends in a jump | right | "It drifted from 20 s and jumped at 30 s": the time of the JUMP is the one asked about |
| Drift that begins 1.1 s before the jump | S's time is the drift's start: P AFTER S, 100 % | two times said: "began to drift at 28.9 s, jumped at 30.0 s"; P is before the jump and after the drift's start |
| S jumped at 28 s and back at 30 s | P first, right | "came back to its level of before 28 s"; offer the jump out as the other question |
| Up and back in 2 samples | **S "same"**, and P is listed all the same | "a spike of 2 samples, 10 high": a jump, said as a spike; `persist` = 3 must not decide it |
| Mode change logged at 2 Hz (or only when it changes) | **P absent, 100 %** | a state needs one sample, not three: "the mode went from 0 to 1 between 29.5 and 30 s" |
| P goes on and off every 0.9 s | absent, right | "changes all the time, 660 times in 10 min: says nothing", listed apart, not hidden |
| Clock of P 0.5 s early; S truly first by 0.2 s | P before S, 100 % | order only within ONE clock. Two files or two recorded clocks: "their clocks may differ", no order, unless they were lined up |
| A clock that restarts | not run | the jump belongs to one part; other jumps are counted in all parts; "before" never crosses a restart |
| Two that always come together | both in one group; the quieter first | "P and Q changed together, each time: which of them cannot be told". One line, not two ranks |
| Angle over north, 359 -> 1 | **S "jumped"**, 100 %, and P is said to come before it | "There is no jump here: it passed north." For S and for every candidate, by the rule there is (`compare.loop_angle_period`) |
| Gap 29.5-31 s in all signals | same time, P first | "It changed somewhere in a gap of 1.5 s: what came first is not recorded" |
| P = S smoothed (centred mean, zero-phase filter) | **P before S, 100 %** | never a candidate: it is made FROM S. What S is made of is one list; what is made of S is left out. Not in the brief |
| P 3 s before S (slow process) | **absent**; found when the stretch is 5 s | the search reaches 1 s back for a short stretch. Say how far it looked, and let it be dragged: "nothing in the 1 s before" |
| Jump 1 s after the recording begins | P absent | "too little before it to know what is usual" |
| No jump in S | a candidate is listed first | "There is no jump in S here", and no candidates |

## 3. "Before how many, and how often without"
Per candidate: k of the N jumps with a change in the w seconds before (w = how far it looked), and **the share c of the time that has a change of the
candidate in the w seconds before it**. By chance k of N or more: binomial tail (N, c). With K candidates it has to be under 1 % / K.
- Largest c for N of N, K = 30-60 (w = 1 s, changes in 10 minutes, K = 60): N = 1: 0.1 (never); 2: 8; 3: 33; 7: 173.
- **"7 of 7" by itself is worth nothing for a busy signal**, and "never without" by itself is worth nothing for a rare one. With 30 unrelated candidates some
  one is N of N by chance in: N = 2: 89 % (busy), 3: 55 %, 7: 1.3 %. With the rule above: 0-0.7 %.
- **Where the plain rule is false, and the repair (needed, both):**
  1. *Steady cycles*: two unrelated cycles of one period give 7 of 7 (called related in 8-16 %). Rule: gaps of S or of the candidate that are nearly equal
     (scatter under a quarter of their mean, 4 changes or more) are not counted: "both repeat by themselves every 12 s: cannot tell". After it: 0 of 400.
  2. *Shared manoeuvres*: everything changes in the same busy seconds, in random order: called related in **74-100 %**. Rule: c is also taken within 5 s of the
     jumps themselves, and the larger one counts. After it: 2.3 / 0.7 / 0 %. (10 s: 5-15 %, too loose; 3 s: finds less.)
- What it finds with both rules, 30 candidates and 5 extra changes: N = 2: 18 %, 3: 90 %, 7: 100 %.

| Jumps | What may be said |
|---|---|
| 1 | "It changed 0.3 s before. This is its only jump here, so it may be chance." Plus a number: how many unrelated signals would do so. With 60 signals of 3 changes in 10 min each, some one does in 26 %; 10 changes: 64 %. Never a word of strength |
| 2 | "before both". No more: it can hardly ever be told from chance |
| 3-4 | "before 3 of 3; 2 other times it changed with no jump after" and, only when the rule passes, "more often than chance" |
| 7 | the same; 6 of 7 is allowed, by the same rule |

The number of changes with no jump after is always shown; the rule decides only whether "more often than chance" is added.
"Every time" is for k = N and N of 3 or more. Jumps in other open recordings count, each recording with its own c.

## 4. The row for ACCURACY.md (to be committed before the build)
| 16 | *Why did this jump here?*: about the signal asked, and no other | made-up recordings with a known answer: 5, 20, 60 signals; 10-400 Hz mixed; noise 0, 5, 10, 20 % of the jump; steps and ramps to 1 s; the predecessor 0.05-0.8 s before; a louder unrelated jump beside it; 1, 2, 3, 7 jumps; every case of part 2; 300 answers a case, one with a false answer 2,000 | **False at most 1 % in every case:** another signal answered for; "no jump" where there is one of 8 noises or more, or a jump where there is none (also over north); "before" of what came after; "every time" or "more often than chance" of what is unrelated (also in steady cycles and shared manoeuvres); what is made of S as a candidate. **Found:** the time of a step within one sample (noise to 10 %); the true predecessor named, first or together with others, 95 % when it is before by more than the times are known, noise to 10 %; "more often than chance" 85 % at 3 jumps and 99 % at 7 (30 candidates, 5 extra changes). *Cannot tell* is no false answer; its share is told. With one jump no word of strength at all: none. Under 2 s for 60 signals of 1 M samples |

The limits "found 95 %", "within one sample" and "2 s" are my proposals, not measured: nothing there is built. The 85 % and 99 % stand on 90 and 100 % measured with ready lists of jumps;
finding the jumps in the signal will cost some.

## 5. The brief, plainly
**Wrong**
- "Which of its inputs jumped first (this is arithmetic, not a guess)". For a derived signal it is arithmetic only when it is worked out: put each input back to
  its value before the jump and see how much of the jump is left. The input that jumped FIRST may add nothing (multiplied by 0, the other branch of an `if`).
  A link of the chain is not arithmetic at all: a command and its response are a model of what should be. Two lists, two wordings.
- "7 of 7, and never without" as the strong answer: false for steady cycles and shared manoeuvres (part 3).
- "The likeliest first": with one jump there is no likelihood. Order by time, those that cannot be told apart in one group.
**Too much for the first build**
- A set of signals (3). First one signal. A set is the same question asked of the first to move, once the time of a change is known with its error.
- Jumps in the other open recordings: after one recording is right (clocks, names, other sample rates).
**Missing**
- How well each time is known: sample time, noise and rise time. Without it the order is wrong in 82-100 % of three plain cases. This is the heart of the build.
- What is made FROM S; angles; states with one sample; spikes; how far back it looked; two clocks; "there is no jump here" with no candidates under it.
- One place to find all jumps of a signal, used for S and for the candidates. `first_change` finds one, against a baseline before a stretch. Look first at
  what *Where else* and the finders already have.
- The words. "Before", never "led" or "because"; one fixed line on a cause that is not recorded.
**The owner's three questions:** his claim is right (720 of 720). A change is needed: naming the signal is small, and by itself makes the answer about the
right signal, not a right answer. It helps to understand when there are 3 jumps or more; with one jump it is an honest list in time, and has to say so.
**Order to build:** (a) the jump of S, its time and how well it is known, "no jump here"; (b) before / with / after / cannot tell; (c) what it is made of; (d) the
other jumps, with the two repairs; (e) a set, and other recordings.
