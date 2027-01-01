# Why did this signal jump here? (the owner, 2026-12-31)

His words, in short: sometimes one asks about a given stretch why there was a jump in a given signal, or a given set of signals, at that time: one wants to mark the signals together with the stretch, not the stretch alone. Is it right? Is a change needed? Does it help to understand?

**Decision: yes.** It is the vision's own sentence, *from a file to the cause*, for one recording. Today *What changed?* takes a stretch, ranks every signal that left its usual range, and guesses which one the question is about (`change_clusters(event=None)`: the most unusual). A person who asks about the roll gets an answer about the battery.

## What is built first (after the senior's cases: [`../reviews/2_0/why_here_adi.md`](../reviews/2_0/why_here_adi.md))
Measured: with a louder jump beside it, today's question was about the wrong signal in 720 of 720. **Naming the signal is not enough:** then its true predecessor is first in only 16 - 52 %, for strength is what is scored. So the order is by time, and the heart of it is how well each time is known.

1. **The question.** On a line, at the jump: *Why did this jump here?*; two cursors: about the signal chosen or under the mouse. The stretch is found around the jump, shown, and can be dragged. No signal chosen: as today. Command line: `--about NAME`.
2. **The jump:** how much, against its scatter, when, and **within what**. *There is no jump here*: said, with no candidates under it. An angle over north is no jump; a state of one sample and a spike of two are.
3. **Before / with / after / cannot tell**, by time and by how well each time is known (a coarse sample time, noise and a slow rise make it a band). What is made FROM the signal is never a candidate.
4. **What it is made of,** for a derived signal: each input put back, one at a time, and the rest worked out: how much of the jump each makes. A link of the chain is said as the model it is.
5. **The other jumps in this recording:** *3 of 3, never without*, judged against chance (the statistic and its two repairs are in the cases). One jump: *it changed 0.3 s before; its only jump here, so it may be chance*.
Later: a set of signals; the other open recordings; two clocks.

**Known and left (2027-01-01):**
- A curve that had been bending before it turned is placed by its last digits: `6dof.vel.e` of `mission_run.csv` (12.489, 12.490, then 12.504 at 100.0 s) is said to move 0.3 s before the roll when the stretch is 3 s or longer; truly they move in one sample. With a shorter stretch its place *cannot be told*. Its beginning is asked of a level, and a level it had not.
- A return is listed by its candidate's largest change before it, so for the roll's way back (`heavy_payload.csv`, 39.1 s) the wind stands by its rise, and its own fall is under it (by how much, and when).
- **The screen (built 2027-01-01, `svcore/jump_short.py`):** one sentence, at most three lines, the rest folded with its counts. Known: a value that is set and stands beside the jump is listed by its place in the rule, not by whose it is (`mission_gust.csv`, roll at 120 s: the speed's command stands above the roll's); where only size ranks them, commands with almost no noise stand first (the mode change at 60.4 s); a return is still listed by the candidate's rise (`heavy_payload.csv`, 39.1 s).
- **Next, small:** a repeated entry of an event log is an entry; drop the repeats before it is judged (today the reason said is not the true one).
- An event log in which more than a fifth of the entries repeat the value before them is taken for a sampled signal: its change is then known only since the entry before, and *cannot be told*.
- Where most of the signals that ever move moved before these jumps, *more often than chance* is said only if the jump was the last of all that moved, each time, and often enough for that to be no chance: of two that truly led to it in a recording in which nothing else moves, from five jumps on. The count (*before 3 of its 3 jumps, never without one*) is said all the same.

Never "the cause". No names of signals in the rule (the owner's RULE). The limits: ACCURACY.md row 16, committed before the build.
