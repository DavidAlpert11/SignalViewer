# Signal Viewer 2.0 - the vision

Status: LOCKED 2026-12-31 after the architect's review (his eight changes are in). It changes only for new evidence (changed twice on 2026-12-31: the owner's word on how a file opens; and his *I have not seen yet the round of vision and boldness*, with what the adviser saw in the running app: [`briefs/LEAP.md`](briefs/LEAP.md)).
Evidence: `research/01_literature.md` (L), `02_users.md` (U), `03_tools.md` (T), `04_inspiration.md` (I); the owner's own words (O); measured here (M).

## In one sentence
**From a file to the cause, and proof that it is gone - on your own machine.**

## For whom
- **The engineer after a run** (test or simulation), with a recording and little time: what happened, why, who needs to know.
- **The simulation engineer with two runs of one system** (a changed gain, another navigation model): why are they different? (O)
- Not for: live fleet monitoring, camera and point-cloud streams, ECU calibration (A2L / XCP), teams that want a hosted server.

## The needs, by weight
| | Need | Evidence | Today |
|---|---|---|---|
| 1 | Open and look without waiting, also big files and long sessions | U1, U2 (several threads; the strongest evidence we have) | M: a 240 s recording of 2,401 rows shows *Click signals in the list* for 10 s, complete after 18.6 s (2 cores): the app is working and says nothing. The map waits for an analysis it does not need, and that analysis is computed three to four times per open. Big files: 20 M rows 12.2 s (docs/performance.md); long sessions: not measured |
| 2 | Why are these two runs different | O: one sentence, *why are they different*. How many inputs usually differ, and whether a changed model is an input, was not asked: HYPOTHESIS until he answers. T: the tools read say which signals leave a tolerance, none ends in a cause | *Where they parted* gives the order in time and lists the inputs that differ. Which of them did it stays with the person |
| 3 | What is wrong, with few false alarms | U4 (a few voices); L: help that is wrong too often is worse than none (other fields) | Many finders, each measured when built; no single number of false alarms for the app |
| 4 | Has it happened before, will I know if it comes back | HYPOTHESIS (I, T: nobody fills it) | A level condition, the rig's history; no search by shape |
| 5 | Offline, nothing to sign in to, a layout that opens next year | U5, U3 | Offline held; layouts on the next file and the next version: not proven (U3) |
| 6 | Everybody can use it: keyboard, screen reader, colour | L (WCAG 2.2 AA) | Not audited |

The evidence is thin: the users' part is mostly titles of threads, reports and comparison were hardly found there. Nobody outside was asked.

## Principles
1. **The answer is drawn on the evidence.** On the signal itself: the limit, the part beyond it, the number beside it - not in a card, a notice or a form next to a mute plot. Every sentence leads to the moment and says what it rests on.
2. **Never silent.** What is asked for is a picture at once; what is still being worked out says so; an empty plot says what can be done. *Not checked* is not *all right*.
3. **Try it, do not guess it.** Where the app can run the experiment, it does, and says how many times and how sure.
4. **One way to do a thing.** A new ability replaces or joins an old one; a screen gets no new button without losing one.
5. **Yours.** Offline, files that open in the old version, nothing applied that cannot be undone.

## The flagships: find - explain - prove it gone - guard
1. **Never wait.** A file opens on an empty plot, light, with what it can be shown as one press away (the owner, 2026-12-31: *many times one opens a file only for a small look; many plots on every recording can be a heavy load*); nothing heavy is worked out before it is asked for. What is pressed is a picture at once, with one line that fills in while the analysis runs behind it. Goals on 2 cores: a picture within 2 s for an ordinary file; a number written in ACCURACY.md for a 20 M-row file and for an hour's session.
   The line is what the app already finds, in his order: map, navigation, guidance and control, the model last. A finder speaks there only if its false alarms are measured.
   The start is chosen once, in Settings or from the empty plot itself: empty (the default) / the fitting view / the fitting view or a quick look. Examples open ready.
2. **Why are they different - found by trying.** Two runs of one study (Sweeps knows the command and every value). One input differs: it is named as the cause, with how the change spread. Several differ: *Find which one did it* swaps each input alone, from both ends (2 runs per input and 2 more: 30 for 14), on this PC.
   The answer: the input, its share of the gap, the two runs that prove it, the part not explained (inputs acting together), the scatter between seeds, and what was not tried. Both runs are repeated first; if they do not come back the same, it stops and says so. Two loose files, a farm, more than 24 inputs: 2.x.
3. **Where else, and never again.** Mark a stretch: every place like it, in this file and the open ones. Step through them, and keep it as a check that runs on the next file, in the app and in the command line. It replaces today's *Find similar*; the check is a condition and a requirement kind, not a new mechanism. Hits are ranked with a count, never called certain.

4. **Why did it jump here, and is it gone.** (briefs/WHY_HERE.md, briefs/LEAP.md) A jump in a signal: the signals in the order they moved, one line stepping through their beginnings, the other jumps behind in grey, *3 of 3, never without*. After a change, the next run: *Gone* - said only when what came before the fault came again; else *Not tested*. A false *gone* is worse than silence.

## Design language
Calm instrument: one ink, one accent for *what to look at now*, colour only for data and verdicts. One header on every screen: **what was found - what it rests on - the next step**; the same in Recordings, Sweeps and Report. Plain words, no internal names in a headline. The same words in both languages (`GLOSSARY.he.md`).
Every drag has a key and a click; targets of 24 px; lines told apart by more than colour.

## Not in 2.0
A chat in the app or a bundled model; notebooks; a cloud or a shared server; a new plotting library or framework; search by sketch; TDMS, order tracking, compare by distance, search across a folder, grouped search over many inputs, MF4 in the installer - say so on the first open (a list for 2.x, when somebody asks).

## How we know
The personas finish their tasks (simulated: completion, steps, where stuck); time to the first picture and to the line; false alarms and misses on planted faults; flagship 2 on programs with a known culprit, alone and in pairs, with noise; the chain computed once per open (a test counts it); shape search on planted shapes in a wandering signal, found and false, at 20 M samples. The thresholds are in `ACCURACY.md` before the first run.
