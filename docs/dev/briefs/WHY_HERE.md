# Why did this signal jump here? (the owner, 2026-12-31)

His words, in short: sometimes one asks about a given stretch why there was a jump in a given signal, or a given set of signals, at that time: one wants to mark the signals together with the stretch, not the stretch alone. Is it right? Is a change needed? Does it help to understand?

**Decision: yes.** It is the vision's own sentence, *from a file to the cause*, for one recording. Today *What changed?* takes a stretch, ranks every signal that left its usual range, and guesses which one the question is about (`change_clusters(event=None)`: the most unusual). A person who asks about the roll gets an answer about the battery.

## What is built (joins *What changed?*, replaces no answer, adds no button)
1. **The question.** On a line, at the jump: *Why did this jump here?*. With two cursors: about the signals chosen, or the line under the mouse. The stretch is found by itself around the jump, is shown, and can be dragged. No signal chosen: as today. In the command line: `changed --signal NAME...`.
2. **The answer, about that signal alone,** in this order, each with its evidence one press away:
   - what jumped: how much, against its usual scatter, and exactly when (or *there is no jump here*, said first);
   - **what it is made of:** a derived signal, or a link of the chain the app knows: which of its inputs jumped first (this is arithmetic, not a guess);
   - **what changed before it,** the likeliest first, and what changed with it or after it, apart;
   - **does it happen every time?** The other jumps of this signal in the recording and the open ones: before how many of them did the same candidate change, and how often did the candidate change with no jump after it. *7 of 7, and never without* and *1 of 1* are different answers, and are said so;
   - *cannot tell* when nothing changed before it, when the candidates come together, or when the sample time is too coarse for an order.
3. A set of signals: the first of them to move is named, and the question is asked of it; the others are said as what followed, or as jumps of their own.
4. *Keep as a check* and *Where else* are the ones there are (flagship 3).

Never "the cause": *came before it, every time*. The rule does not know names of signals (the owner's RULE).

## Before a line is written
The cases that would break it, the known answers and the limits go into `ACCURACY.md` as a row of its own. State: with the senior reviewer for the cases.
