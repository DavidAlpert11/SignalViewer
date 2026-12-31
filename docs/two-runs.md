---
description: "Two recordings of one system that should agree but do not: which signals came apart first, in what order, and what happened on the way - with the cases kept in the session and the work repeated on every file."
---

# Two runs: why do they differ?

You have two recordings of one system - two simulation runs with one parameter changed, a new version of a model
against the old one, the same test flown twice - and they do not agree. Open both, open **Investigate** (left) and
press **What changed?**. With no cursors on the plots the app answers *Where two runs parted*: which signals came
apart first, in what order, and what happened on the way. Earlier is a candidate, not a cause: the answer shows how a
change spread, and you decide why.

![Where two runs parted on the pump example: which came first, the one constant that differs (param.kt), the short account, the heat map and the ranking](images/80_parted_pump.png){ .sv-shot loading=lazy }

Two examples come with the app, both in *Help ▸ Examples*:

- **two runs, one parameter changed - where did they part?** - one pump model run twice; only the motor's torque
  constant differs (`examples/param_change`).
- **two runs, one went wrong - the account of how they parted** - two runs of one simulated vehicle; in the second a
  fault in the navigation model makes things go wrong step by step (`examples/nav_fault`).

For one recording and one event (the cursors around the moment something went wrong) see the
[tutorial](investigate-tutorial.md); this page is about two runs.

## Two runs of a study: why are they different?

When both runs came from one study in **Sweeps**, the app knows the command and every value each run was sent, so it
can try instead of guess. In **Results**, tick the two combinations and press **Why are they different?**. The panel
shows the output that differs (the goal; you can choose another) and the inputs that differ, with both values.

- **One input differs**: *Only kt differs*, and it is **not checked by running** until you press **Check it by running:
  2 runs** (A and B again). To see how the change spread, run both with a recording and use *Where they parted*.
- **Several differ**: **Find which one did it** runs A and B again, then A with one input taken from B, and B with that
  input taken from A, for each input: 2 runs per input and 2 more (30 for 14), on this computer, each taking its turn in
  the computer's cores for runs. Linked inputs move as one. At most 24 inputs.

The answer is one sentence with a bar for each input, the two runs that prove it, and one line that says whose answer it
is (the run numbers of A and B, the output, scenario and seed, the date). When both combinations ran in several
scenarios, you choose the one to compare.

- *kt did it: 93% of the difference* is said only when both ends agree: A with only kt changed, and B with only kt put
  back, each move at least half the difference, the same way.
- *kt matters, but only together with others* is said only of an input that made nothing by itself. What an input made by
  itself has a line of its own (*kp: 30% by itself*, *kd: also by itself, 20% when only it changes in A*).
- *kt matters, but only together with others*, or *x or z: either one is enough* (each makes at least 90 % of
  the difference by itself), when the two ends disagree; the list then shows both numbers. *x and z matter. How much
  they depend on each other, and whether others matter too, is not known*: the scatter is too wide to say more.
- *kt (+200) and kp (-199) nearly cancel* when inputs work against each other; bars the other way are drawn the other way.
- An input's share is the average of its two effects divided by the difference; what is **not explained** by one input
  alone is shown beside them, and what was not tried. It is never called certain.

The answer is kept in the study and goes into the report with the Sweeps part. When the program, the command or a value
changed since, the answer says so. Other files the program reads are not checked.

- A and B must first give what was recorded; if not, it stops: something outside the inputs changed.
- A program with a random **seed** column: A and B also run on two more seeds each (and on others when one fails; under
  three seeds that gave both, *cannot tell*). The inputs that moved something run on more seeds too, each time against A or
  B on the same seed. After 5 and 8 seeds an answer is given only when every effect is known well; the last look, after 11
  seeds (12 new ones with 6 inputs or more), asks for 40 % of the difference or better. When that is not enough, when the
  difference is under 3 times the scatter, or when more than 5 of many inputs have to be looked at, the answer is *cannot
  tell*, with no name.
- With a random program, an input whose runs stayed near A and B ran once, and is listed as *within the scatter*. When it
  could still have made more than an input that is named (or half of the difference, when none is), it is run on more seeds
  before anything is said. A line says how large an effect could still be hidden in those that ran once.
- An input that works against the others is said by itself, with how well it is known: *kp works the other way: -40%
  (known to ±20%)*.
- When the seeds of A and B differ, the mixtures hold A's seed. What the other seed did to this pair is shown as *chance*
  beside the inputs. It is one draw of the scatter, so it is never named as a cause.
- A random program with no seed column does not repeat itself, so the search stops at the first step.
- A program with no seed column may still be off now and then: before an input is named, its mixtures run once more. If
  they give something else: *The program does not repeat itself*, and no name.
- The button says how many runs it takes, and how many more it may add to check a name or when the results scatter.
- Naming a wrong input is made rare (at most about 1 answer in 100) at the price of saying *cannot tell*. It was measured on
  programs with a known answer: 2 to 14 inputs, a scatter of 5 to 20 % of the difference, the same at both ends or ten
  times larger at one of them, or jumping between two levels; one input that did it all, and several that share it.
- While it searches, the study is held: no round and no recording begins in the middle. *Stop* and *Pause* work. If the app
  is closed in the middle, the search is lost: ask again. The next search clears what it left.
- The runs of A and B are sent again, so a file your program writes **outside its results folder** and names by its inputs
  (or always the same) is written over. Such a program is better given `{{run_index}}` for its file's name.
- A mixture that fails costs one side of one input; if both fail, that input is *not tried*. With a random
  program it is first tried on other seeds. When an input that was not tried could have made what the sentence says of the
  others, the answer is *Cannot tell: kt could not be tried*, and what is known of the others stays. The same
  when an input tried from one side only would be named beside another that was not tried from both.
- When the study says how its program records, the two runs that prove the answer are run once more with a recording.
- Not yet: a farm or a wrapper, two loose files.

On the command line: `signalviewer-cli study-why STUDY --runs 12,31 --plan`, then `--yes`.

## Open the two runs

Open the two files as usual (File ▸ Open, or drop them on the window). They need **no join**: two runs of one system
are compared as they are.

When the files look like they belong together, the app asks what they are - *N files look like they go together …
One recording written in parts, or runs of one system?*:

- **One recording, in parts…** - a simulation that writes one file per part (the 6-DOF, the sensors, the
  navigation): the Join dialog opens with those files ticked; untick any that is not part of it
  ([One flight in several files](GUIDE.md#one-flight-in-several-files)).
- **Runs of one system** - nothing is joined, the answer is kept with the session (these files are not asked about
  again), and the message offers **Compare: where they parted**.

The likelier answer is the first button; you always choose. A joined recording can take another file in (*Add a file
to the recording…* in its menu) or let one go (*Remove this file from the recording*).

![The question when files look like they go together: One recording, in parts… or Runs of one system](images/84_join_question.png){ .sv-shot loading=lazy }

A file like one opened before (the same signals) also offers **Where they parted** beside **Compare** in the
message that says how it differs from the last one: the earlier file is A and the reference.

## Where did the two runs part?

**What changed?** is one button at the top of the Investigate panel, always there. With two cursors around a new span
it asks what changed there; with no cursors and two runs open it asks where they parted. When it cannot run it is
greyed and says why (no file open yet, no time plot on the tab, or the span is already shown). The two
questions are the switch at the top of the answer, **What to look at**: *Around the cursors* / *Where two runs
parted*.

The answer reads from the top:

1. **Which came first** - one answer: the earliest signal that left its own noise, when, how many times its noise,
   and what followed it in time. Signals that left within what their times can be told by are named together: *too close
   in time to say which of them was before the others*. Then *the first thing B did that A never did*. The report
   (`[[parted]]`, `[[differences]]`) and `signalviewer-cli parted` print the same sentence.
2. **What differs in the inputs** - every constant whose value differs between the runs, with both values (often the
   parameter you changed), and the signals that only one run has (*show*).
3. **What happened, in order** - the account (below).
4. **Where the runs differ, over time** - the heat map.
5. **Parted, earliest first** - the ranking.

The answer fills the screen; **Back to the plots** shows the plots beside it, to move the cursors or look at a line.

### What happened, in order

One line per event, in time order, each something the other run did that the reference never did. The time is on
the left; an uncertain time reads as the range it lies in (*between 2.46 and 4.22 s*). The kinds of line:

- **parted** - *shaft.speed parted (B above A); then pump.flow (4.02 s), line.pressure, tank.level* - a signal's
  difference stayed beyond its threshold; the ones that follow before the next event share its line. *parted together
  (their order cannot be told)*: the samples cannot say which came first. The order is told pair by pair: one came after another when the windows their
  times are known to do not overlap (the bars in the ranking). A signal known only to a wide window has its own line
  and ties no one: *it may have been earlier*.
- **left everything the reference did** - its value went beyond the whole range the reference ever had (the line
  says how far, as a share of that range, and when it came back inside). Only the first big one is in the brief
  account: the later ones are the same departure.
- **no longer tracks** - two signals of one run (the same unit) that follow each other closely in the reference stop
  doing so in the other: an estimate and its truth, a command and its response, two redundant sensors. Found from the
  data, not from the names.
- **jumps** - a change in one sample, in one run only, far larger than any step the reference ever made.
- **is X in B from here, where A has Y** - a state, a flag or a value set in steps (a scheduled gain) switched, with
  both values; *(A switches to it at 21.72 s, 2.54 s later)* when the reference makes the same switch at another
  time, *the same again from …* when they agree again, and *it switches when nav.speed crosses 27, 30 in both runs*
  when one signal's crossings explain every switch.
- **rests on its lower / upper limit** - it travelled to its extreme value and stays there in one run only (an
  actuator saturated), *until* when it leaves.
- **runs away** - A − B keeps doubling at a steady pace: an instability, not a slow drift.
- **copies of each other until here** - the two runs carried the very same samples (a duplicated log) and from this
  moment each has its own values; many signals at once read *the runs are one recording until …*.
- **drift apart as two sums of independent noise do** - A − B is a random walk (a charge counted from a noisy current):
  true, but nothing happened there - a quiet line, never the first when anything else parted.
- **the angles are singular** - a roll / pitch / yaw triple whose pitch comes within 3° of 90° in one run: there
  roll and yaw are not defined, so their differences from that moment are **an artefact of the angles**, not a real
  difference - they are folded under this line (*what it explains*) and marked so in the ranking. When both runs have
  the attitude as a quaternion, the angle between the two runs' attitudes is ranked as a signal of its own
  (*attitude angle A to B*, not a recorded signal).
- **the cascade** - *7 of 11 signals not yet apart part within 0.74 s*: most of what was left parts at once. **What
  parts after it is a consequence**: look before it.
- **ends here** - one run ends early (or a signal's samples stop, or turn into not-a-number).

A line may end with *… 25.3 s after ctrl.elevator parted*: the nearest earlier event of a signal related to it by
the data. That is an order, never a cause.

The account is **brief** by default: every event, but the partings between two events on one line. **Show all N
lines** gives every line. **A click on a line** puts cursor 1 at its time and plots its signals of A and B in a new
tab (one Undo takes it back).

![What happened, in order, on the second example: the first partings, two signals that stopped tracking, a switch, the singular angles, a limit, a runaway, the cascade and the run ending early](images/81_parted_story.png){ .sv-shot loading=lazy }

### The reference, and Swap

**The fine run (reference)** beside *Run A* and *Run B* says which run is the good one (A by default). The account
tells what the other run did that the reference never did. **Swap A and B** (⇄) changes which is A, and keeps the same
run as the reference. Times are always on B's clock (the header says so).

### The heat map

One row per signal, in the ranking's order; time runs left to right; every sample counts (each column holds the
largest difference in it). The colour is the difference over that signal's own threshold: **grey under the
threshold**, then from dark purple to yellow as it grows (*1: the threshold - a rule fires*; the legend gives the
scale). The **▏ mark** on a row is where it parted, and the **whisker** through it is the range the parting time lies
in. The ticks under the map are the account's lines; hover a line and its tick lights up. A click on a row plots that
signal.

### The ranking

*Parted, earliest first*: each signal with **Parted at (s)**, its largest **A − B** and when, **Threshold from** (*its
noise*, *the precision its numbers are written with*, or *your setting*, with the rule that found it - *a lasting
difference*, *a short spike*, *its scatter grew* - and the value it crossed) and **Follows**: *follows X (same shape,
~0.36 s behind)* when its difference has the shape of an earlier one's, or *after X (the order only)*. A **tie**
(*Together, 3 – 3.66 s: the samples cannot tell their order*) is a group whose order cannot be told. Notes mark an
artefact of the angles and what parted after the cascade.

Below it: *Already different at the span's start*, *The same* and *Left out* (with why - a constant that differs is
in the inputs above). **A click on a name** puts A, B and A − B on the plots around the moment it parted, in a new tab
(one Undo); **Plot the first 5** does it for the first five.

**Search, order and filters** (1.60), above the heat map, act on the heat map, the ranking and the lists below together
(the heat map's rows always follow the table) and never compute the answer again:

- *Search signals*: words that must all be in a signal's full name, any case; `*` stands for any characters; Esc
  clears; *N of M signals* says how many are shown.
- *Order*: *when it parted* (the default, with its ties), *largest deviation from its threshold*, *deviation at the
  end*, *how long it stays apart*, *largest difference |A − B|* or *name* - any order but the first shows the rows
  flat, and the heading says which order is shown; a signal without the value goes last.
- **× threshold**: how far the signal went beyond its threshold at its largest (hover: when, and the threshold
  there); a click on the column's header orders by it.
- Quick filters: *still apart at the end*, *hide note rows* (made signals, consequences of the angles, after the
  cascade, copies), the rule it parted by and the kind of signal (noise-free / measured) when the answer has more than
  one.

The search, order and filters are kept with the case and come back when it is opened. The threshold is the screen's
own (noise, precision or *Ignore differences smaller than … %*); the tolerances of Compare and the checks do not apply
here.

### What to compare

- **Lined up** - how A's time is laid on B's: *from the start* (default), *as aligned* (when you aligned the files),
  *from a state's start* (the start of AUTO in each) or *by the best match of one signal* (when one run started
  recording later).
- **Range** - *the whole run*, *between the cursors* (a signal apart already at the span's start is listed apart), or
  *up to a marked moment* (*Moment in run B (s)*: *Use cursor 1*, or click the heat map).
- **Signals** - *every signal both runs have* (default: which parted first is the question, not only what is
  plotted), *the signals of this tab's plots* or *of every tab's plots*.
- **Ignore differences smaller than … % of a signal's range** - off by default. Raise it to ignore a solver's numeric
  chatter.

Asking again after a resize or another sensitivity answers from what was already read; a question you gave up stops
computing.

**A shift in time is one of the differences.** When the runs differ (also) by a shift in time - one recorder started
later, a delay in the chain - lined up as asked every signal that moves "parts" at its first change. The app looks for
that by itself and says it first, in *What differs between the runs* and as the account's first line: *B is A, 0.37 s
later (± 0.00058 s; 3 signals agree): lined up that way nothing parts* (or *… 1 of 3 signals still part - the first then
is speed (40.01 s)*). **Line up by 0.37 s** asks again that way (*Lined up: by a given shift*); *Back to the lining up
before* returns. It is never applied by itself: the answer on screen is for the lining up you see. When only some
signals are later (a sensor's latency), it names them and says the others are not shifted; when the shift grows
through the run, it says so (*clocks at different rates?*). Compare, `[[differences]]` and `signalviewer-cli compare`
say the same finding beside their numbers (*looks like … 0.37 s later*), with their own way to line the files up.

## How it decides

Every signal both runs have (paired by name - see below) is compared as A − B against **a threshold of its own** - never
a fixed percent:

- **A simulation's numbers are compared exactly**, down to the precision they were written with. A parameter changed
  by a fraction of a percent is found from the first sample that differs. A difference of one written step is
  rounding, never a parting.
- **A measured signal is judged against the noise of the difference itself, where it is** - the noise is read from
  A − B around each moment, so a signal noisier at one level than another is judged fairly. Its parting time is given
  as a range (*between … and …*), because noise blurs the moment.
- A measured pair parts in one of three ways: **its level** (a lasting difference), **a short spike**, or **its
  scatter** (one run starts shaking more - an oscillation that appears in one run).
- **A lasting change of level well below the noise is still found once enough samples say so** - the level is also
  read as means over longer stretches, each against the noise at its own time scale (a slow, coloured noise wanders
  and is allowed for). A shift held for a few thousand samples is found from about 0.7 times the noise of A − B (two
  coarsely quantised sensors: a few written steps); the longer it lasts, the smaller. An offset there **from the first
  sample** (a calibration bias) has no moment of change: it is found the same way and marked *apart from the first
  sample*.
- **Two time grids** (a variable-step solver, two sample rates): between two of its samples a run may be anywhere
  from one to the other, so a step that falls between samples is not a parting.
- A state (texts, or a few whole values) is compared by its values.

What it cannot do:

- **An order of events, never a cause.** The first to part is where to look, not the answer.
- **Two samples of the same thing are never a difference.** Noise that is slow in both runs (low-passed in the sensor) is
  read as the noise it is. When a slow noise of both runs cannot be told from a slow difference, when a signal has fewer
  than 40 samples in common, or when the two share no common course, the answer says that it cannot tell.
- An oscillation smaller than about **three times a run's noise** is not reliably found.
- Two drifting sensors do part - a slow random walk cannot be told from a slow real ramp in one pair - with a wide
  time range; a slow ramp is found a little late (its range reaches back to where it began).
- Noise that grows alike in both runs is recognised as shared only when it is fast (white); a slow coloured noise
  growing in both may read as a parting.
- A difference of **one or two samples** is not a parting: a parting holds for 3 samples in a row (a short glitch, a
  single byte that differs). It is noted beside the signal - "differs for single samples N times, first at T - too
  short to count as a parting".
- Two independent sensors whose difference wanders **slowly and smoothly** read as parted. Two sums of independent
  noise (a charge counted from a noisy current) are told quietly as drifting apart, not as where to look - but about
  1 pure random walk in 20 is still told as a parting.
- An offset smaller than one step of a sensor that writes whole numbers (a sub-step offset) may not be found, or be
  found late (by its spread).
- Signals are paired by **name, as the app knows the same signal across files**: the same name, or the same name apart
  from a unit written in it ("ATT.Roll" and "ATT.Roll [deg]") or a "/" for a "." ("BARO/alt" and "BARO.alt"); two names
  whose units differ ("[km/h]" and "[m/s]") are not compared, and the answer says so. When the runs share none, the
  app says what each has and what differs between names that look alike - units, case, separators, a prefix / suffix
  (a map of names is not supported yet). A joined recording is read whole: a name that continues in its next file is
  one signal over all of them; a table of results (one row per run) is refused - it belongs in Sweeps.
- **A shift in time** is found from several signals: each moving signal's own best match (gain and offset do not
  pull it); the ones that agree within their uncertainty are taken together, and the parted signals are judged again
  lined up by it - said only when at least two of them then come together. A signal that only repeats itself (a sine)
  never votes: one period later matches as well. A shift below one sample of the coarser run, on two time grids, is no
  difference at all. A clock that runs at another rate is said, not corrected.
- A shift in time that is a **large share of the run** (12 s of a 20 - 40 s recording) is not found: the search looks
  within a part of the overlap. Line the runs up yourself (*Line up by*, `--align shift --shift-by`).
- Notes of single-sample differences also appear on **heavy-tailed noise** (rare large samples in both runs): they are
  a note, never a parting.
- **Two runs at a time**; three or more are not supported yet.

## What changed? on one file of a joined recording

With two cursors around a moment, *What changed?* ranks the signals of **one recording** by when they left their
usual range ([the tutorial](investigate-tutorial.md)). For a joined recording, *Which recording* lists *the whole
recording* and each of its files under it (*nominal_nav.csv (a file of nominal)*); by default the file the event is in.
**Compare with** can name the other file of the same recording. A line above the list says which files are analysed.
The choice never changes the links or the joined recordings, and *Compare with* is kept for the next span only when
you chose it yourself.

## Cases: keep the question and its answer

Every *What changed?* and *Where they parted* is kept as a **case** in the Investigate panel (**Cases**), saved with
the session: its settings, its answer, your **Notes**, a **Conclusion** in your own words, and a **Status** (*Open*,
*Explained*, *Unknown*). Trying settings on a fresh case changes that case - not one case per try. The list filters
by status.

![A case beside its answer: notes, a conclusion and the status Explained; its ⋯ menu open on Add to the report](images/83_cases.png){ .sv-shot loading=lazy }

- **Open it again** (a click on its name, days later): it runs again on the data as it is now, and says *The same
  answer as kept on …* or exactly what differs - another first signal, two signals in the other order, a time moved
  beyond its uncertainty, another first event of the account. **Keep this answer** makes the new answer the kept one
  (Undo takes it back).
- **Check every case again** (also Ctrl+K): after new runs arrive, every case is run on the data as it is now and
  marked *the same*, *differs*, *files not open* or *could not run* - nothing is changed.
- Its **⋯** menu: **Show in the plots** (its span or moment), **Run on other recordings…**, **Add to the report**,
  **Save as a template**, **Delete this case**. A case whose files are not open says which (*Not open: …*) and
  offers **Which recordings?** - the same question on the recordings open now.
- **My investigations ▾** holds the cases saved as templates - the question without the data: *Run on recordings
  open now* on the next pair, *Add from a file…* and *Export My investigations…* to share them.
- **Into the report**: ⋯ ▸ *Add to the report* ▸ **As it is now (frozen)** - the answer as it stands, with when and
  from which files - or **Computed again each time (live)** - on whatever recordings are A and B when the report is
  built, so the same report runs on every new pair (or on these files by name). The case's name is the heading, with
  its status and your conclusion; the notes too when *Notes into the report too* is ticked.
  ([Writing a report](reports.md#two-runs-where-they-parted-what-changed-at-a-moment)).

## Work that repeats on your other files

Two runs need the same plots and the same signals made from them. Three things keep them together:

- **Link plots** and **Link operations** (the two link buttons at the top of the file list): a signal added to a plot
  is added from every file; a change on a signal (ƒ), or a signal made from it - A − B, a mean, Euler angles from a
  quaternion - is made for the same signal of every file.
- **Which files are linked**: *Files: every file ▾* under the two buttons (or Ctrl+K *Linked files*) ticks the files
  the links act on.
- **A file opened later**: with Link plots on it offers *Add its N signals to the plots?* (**Add** - one Undo; or
  **Always**, also in Settings: *A file opened later: its signals into the plots*). A file outside the linked ones is
  told so, with **Link it and add its N signals**.
- **Make also for ▸** (a made signal's menu, the Inspector, Ctrl+K): the same signal for *one file*, *Chosen
  files…* or *Every file*.
- **Links off:** the message after an operation - a new signal or a change on a signal - offers *For the other 3 files too*; a change
  made earlier goes to other files from its ƒ, *The change also for*.
- With two or more recordings open, **a made signal carries its recording's badge** before ƒ and its short name - *[A] ƒ true_q → Euler
  3-2-1 · roll*, its copy *[B]*; in the list it stands under its file. The copy shares the original's line style, and hiding a recording hides
  the lines made from it too.

**A made signal can be changed in place**, like a file's signal: right-click it ▸ *Change or create ▸ Change this
signal…* (or *Create signals* on it ▸ *Change this signal*), and filter, scale or offset it. Each change is a **step** on top of
how the signal is made: the signal keeps its name, colour and place in the plots, and still updates when its sources
change. The legend's ƒ lists the steps; the Inspector shows them with *Edit the change…*, **Remove the last step**
and *Back to the original*; Undo takes one step off.

![Euler angles made from a quaternion, the roll filtered and offset in place: the Inspector lists the two steps on top of how the signal is made](images/85_made_signal_steps.png){ .sv-shot loading=lazy }

A step may use another made signal. A step that would make a signal **depend on itself** is refused, with the
reason (*… would depend on itself: … Use a signal that is not made from …*) - such a signal could never be computed.
Deleting a made signal that another signal's step uses asks first, deletes that one with it, and one Undo brings
both back.

## The same from a report and the command line

- **A report** written once and built on every new pair: `[[parted]]` (where two runs parted - the inputs, where to
  look first, the account, the ranking and the heat map; `| reference B`, `| story full`, `| story off`) and
  `[[changed FILE | from 2, to 8]]` - [Writing a report](reports.md#two-runs-where-they-parted-what-changed-at-a-moment).
  The examples `examples/param_change/param_change_report.md` and `examples/nav_fault/nav_fault_report.md`.
- **The command line**: `signalviewer-cli parted A B` (`--reference`, `--full-story`, `--plot parted.png`) and
  `signalviewer-cli changed FILE --from T0 --to T1` - the same numbers as the app
  ([Command line](command-line.md#why-two-runs-differ-parted-changed)); for an AI agent, the same as MCP tools
  ([AI agents](agents.md)).
