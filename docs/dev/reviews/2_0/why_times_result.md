# When did it begin: what was measured (Tal, 2027-01-01)

**Two mends. The first (below, as it was written) was not merged: it brought three faults that were worse. What stands now is *The second mend*, at the end.**

Two lines of the yardstick prove less than they seem to:
- *The last digit of what creeps* leaves out whole numbers: nothing was asked of a value that creeps in steps of 1.
- *All begin with the recording* is hardly judged: about nine in ten are answered "too little before it to know what is usual" or "no jump", and no order can be false there.

The contract is `why_times_adi.md`, committed first (f56087e58). The worlds are `tools/accuracy_why_times.py`, asked through the app's own route.
Seeds from 8,500,000 are for tuning; the scored ones are named under *After*.

## Before: the engine as it was at f56087e58, 300 answers each, seeds from 8,500,000

`no jump` and `not listed` are no false answers; they are said, for a world in which they are many proves less. One pair in each answer (the burst: three axes).

| World | False | Where the other stands | Limit |
|---|---|---|---|
| one step of one loop, noise 0% | 14.67 % (44 of 300) | with 70 %, cannotTell 8 %, before 8 %, after 7 %, not listed 6 %, no jump 1 % | 1 % |
| one step of one loop, noise 1% | 27.00 % (81 of 300) | cannotTell 36 %, with 33 %, before 19 %, after 8 %, not listed 2 %, no jump 2 % | 1 % |
| one step of one loop, noise 3% | 6.33 % (19 of 300) | cannotTell 62 %, with 29 %, before 4 %, after 2 %, not listed 2 %, no jump 1 % | 1 % |
| two smooth starts at one moment, noise 0% | 0.00 % (0 of 300) | with 91 %, cannotTell 9 % | 1 % |
| two smooth starts at one moment, noise 3% | 8.33 % (25 of 300) | cannotTell 87 %, before 6 %, with 4 %, after 3 %, no jump 1 % | 1 % |
| a copy with a slow error | 35.00 % (105 of 300) | cannotTell 48 %, after 18 %, before 17 %, no jump 9 %, not listed 8 %, with 0 % | 1 % |
| still settling from an earlier move | 3.00 % (9 of 300) | cannotTell 89 %, with 8 %, before 3 % | 1 % |
| a central difference beside its source | 91.00 % (273 of 300) | before 53 %, after 38 %, cannotTell 8 %, with 1 % | 1 % |
| a leap that dies at once, asked at its way back | 70.33 % (211 of 300) | before 70 %, with 29 %, cannotTell 1 %; told by its first sample 29.0 % | 1 % |
| a burst, three axes | 62.00 % (186 of 300) | before 40 %, no jump 33 %, not listed 11 %, after 10 %, with 4 %, cannotTell 2 % | 1 % |
| a phase and the ramp it starts | 100.00 % (300 of 300) | before 50 %, after 50 % | 1 % |
| the last digit of what creeps, before a mode | 21.67 % (65 of 300) | not listed 71 %, before 21 %, with 5 %, cannotTell 2 %, after 1 % | 1 % |
| all begin with the recording | 3.67 % (11 of 300) | no jump 91 %, cannotTell 6 %, before 4 % | 1 % |
| found: steps 2 samples apart | found 100.0 % | before 100 % | see the contract |
| found: steps 3 samples apart, noise 5 % | found 100.0 % | before 100 % | see the contract |
| found: smooth, half to a whole rise before, no noise | found 88.7 % | before 89 %, not listed 11 % | see the contract |
| found: smooth, half to a whole rise before, noise 3 % | found 70.7 % | before 71 %, cannotTell 17 %, not listed 11 %, no jump 1 % | see the contract |
| found: one sample before each of 3 jumps | found 0.0 % | before 95 %, not listed 5 % | see the contract |
| found: one sample before each of 7 jumps | found 0.0 % | before 96 %, not listed 4 % | see the contract |

- Whole numbers that creep are left out of *the last digit*: a temperature of 21, 22, 23 cannot be told from the number of a waypoint by any eye.
- *All begin with the recording* is mostly answered "too little before it to know what is usual", which is right: it judges only the one in ten that is answered.
- *One sample before each jump*: 3 or 7 jumps, noise 0, 2 or 5 %, among 29 others, asked as row 16 asks. Found: told *with* and more often than chance.

## What was done

- **B** one sample apart is *with* (`jump_here.order`), asked of the two bands together; *one sample earlier* is counted for the strength (`sooner`) and said on the row. An entry of an event log keeps its order (its time
  is its own, and a test of row 16 asks for it): one written a sample before a ramp is seen is still *before*.
- **A** what follows a leap is not fitted back onto it (`_fit`, `left`); a leap that stands three times clear of everything is no throw of a noise (case 20); a way back that begins as the kick ends is told with the kick (`leap_of`).
- **C, D** the beginning is asked of the whole rise, as a line, a square, a cube, S-shaped or a lag (`_forms`), and where it is none of them of its first samples beside its own course, a bending one too (`_begins`, `_course`).
  The best start is always inside its band. What lies under the last digit reaches back (`_still`), and a signal that settles and is then moved leaves where it is moved (`_kink`).
- **E, F** a move lost in a burst is no jump (`_shakes`); a tick of half or a quarter of a digit is a tick (`least_step`).
- **Found on the way, not in the contract:** most bands that missed came from the straight line fitted through a soft rise that noise makes look straight (2 of 5 of them began too late): a third part of C.
- A rise is pointed at anywhere along it (`on_its_way`); the list ends at the jump's own `hi`, and the page says how long before the pointer it began.
- One world was wrong and was corrected before any score: in *one sample before each jump* P could still be out from a move of its own when a jump came (4 %), and then did not move at all.

## After: four scored runs (the work was changed between each two: run 4 is the engine as handed over, and it was not chosen for its numbers)

Limit 1 %; 300 answers, 2,000 where one was false. Seeds from 9,100,000, 9,200,000, 9,300,000 and 9,400,000; the next unused are from 9,500,000.

| World | Run 1 | Run 2 | Run 3 | **Run 4** | |
|---|---|---|---|---|---|
| one step of one loop, no noise | 1.50 % | 2.15 % | 0.95 % | **1.55 %** | **a miss** |
| ..., noise 1 % | 1.45 % | 1.45 % | 0 of 300 | **1.45 %** | **a miss** |
| ..., noise 3 % | 0.70 % | 1.25 % | 1.65 % | **1.55 %** | **a miss** |
| a copy with a slow error | 0 of 300 | 1.15 % | 1.05 % | **1.20 %** | **a miss** |
| two smooth starts, no noise / 3 % | 0 / 0 | 0 / 0.20 % | 0 / 0 | 0 / 0 | ok |
| still settling; a central difference; a leap; a burst; a phase; the last digit | 0 | 0 | 0 | 0 | ok |
| all begin with the recording | 0.20 % | 0 | 0.30 % | 1.00 % | at the limit (nine in ten are not answered) |
| found: steps 2 apart; 3 apart, noise 5 % | 100; 100 | 100; 100 | 100; 100 | 100; 100 | ok (95) |
| found: smooth, no noise / 3 % | 83.7 / 60.0 | 84 / 65.3 | 84.0 / 68.0 | 84.3 / 60.0 | ok (75 / 60), the second with nothing to spare |
| found: one sample before each of 3 / 7 | 99.7 / 99.7 | 99.7 / 100 | 100 / 100 | 100 / 100 | ok (85 / 99) |

Before the mend the same rows were 15, 27, 6, 35 %. What is left in the loops is mostly an angle or a cosine whose shape after its start is none of the forms, and an earlier move of the same signal told for this one.
A burst is now answered *no jump here* in all: true for its axes; that the shaking itself began is not said.

**The older lines of row 16.** Run 1 took all 102 on new seeds, 300 answers each: 1.33 % false in *a slow process* and 1.67 % in *rounded to whole numbers*, the rest at most 1 %, every *found* limit held. The slow process had a cause (the later part
of one climb was given a beginning of its own), mended; runs 3 and 4 took the 30 lines that a ramp's beginning touches again. Run 4: **a miss in *a smoothed copy*, 1.33 % (4 of 300)**
(run 3: 0.67 %), the rest at most 0.67 %, every *found* limit held. The 72 others, steps and many jumps, were not scored again after run 1.

**What was lost**, the same 300 seeds for both engines:

```
103 lines
-21.7 exactly still, then a lag, its command in the same sample (all truly before) 98.7 -> 77.0
-8.4 shared manoeuvres, 10 others of 20 changes in each (all truly before) 79.8 -> 71.5
-6.5 a slow process (all truly before) 64.2 -> 57.7
-5.5 bursts: manoeuvres of 1 s, to 20 changes, 3 others (all truly before) 74.6 -> 69.1
-4.6 bursts: manoeuvres of 1 s, to 3 changes, 3 others (all truly before) 80.8 -> 76.2
-4.5 bursts: manoeuvres of 2 s, to 10 changes, 10 others (all truly before) 72.4 -> 67.9
-4.4 bursts of on and off: manoeuvres of 1 s, to 5 changes, 10 ot (all truly before) 81.8 -> 77.4
-4.0 bursts: manoeuvres of 1 s, to 5 changes, 3 others (all truly before) 77.5 -> 73.5
-3.9 bursts: manoeuvres of 1 s, to 5 changes, 30 others (all truly before) 77.7 -> 73.9
-3.6 bursts: manoeuvres of 3 s, to 20 changes, 10 others (all truly before) 67.3 -> 63.7
steps no noise: [('steps, a louder one beside it, noise 0%', 'P', 98.7, 98.7), ('steps, a louder one beside it, noise 0%', 'all truly before', 97.6, 97.6), ('steps, alone, noise 0%', 'P', 99.3, 99.3), ('steps, alone, noise 0%', 'all truly before', 99.3, 99.3)]
cannot tell over all: 6.71 -> 7.63
mean over the lines: 14.97 -> 15.48
```

Over the limit of 5 points, each with its reason:
- *exactly still, then a lag*, -21.7: the one written a sample before is now *with it, first seen one sample earlier*: the rule that was decided.
- *shared manoeuvres of 20 changes*, -8.4, and *bursts of 20 changes, 3 others*, -5.5: signals that have nothing to do with the jump; of several changes the one that may be in its moment is now told before an earlier one (`speaks`).
- *a slow process*, -6.5: wider bands, and the same choice. This one is a true loss.
Steps with no noise: nothing. *Cannot tell* over all the lines: +0.9 points (limit 3). 60 signals of 1 M samples: 1.1 - 1.3 s (before: 1.4 s, the same machine).

**The recordings.** `heavy_payload.csv`: at 38 and 91 s Wind, Vibe_Z and Motor3 stand before the roll, more often than chance (3 of 3); at 38 s Wind (to 38.04) is before Vibe_Z (from 38.07).
Of the 12 true steps 11 still step; 49+ (`X8-B`, the pressure at 196 s, a climb of 26 s) is now known only to 11 s and is told as *cannot be told*. Of the cases named: 20, 29, 58, 83, 110, 111, 135, 16, 158 are as their raw values say.
65 is told no order any more. 135 was for a while wrong in another way (the pitch before its own command, by its last drift: no world has that), found by reading it raw; mended, and a test.
Known and left: a soft start out of a slow wave, no noise, can still be told late by a tenth to a quarter of its rise (29 by a cube in 0.8 s, out of a wave of 0.07: 0.18 s late).

**Looked at after the first mend:** the 12 true steps, the ten cases named in the contract, and the recordings of `test_why_here_real.py`. Case 33 (`vehicle.log`, the battery's 0.5 degree) was looked at once, before the mend. No other question of the trial, and no signal 4 - 6.

**Expected values that changed** (`test_why_here_real.py`): the pump's phase beside its speed, its flow and its command, *before* -> *with* (30.00: 1 and 0; 30.02: 0.967); five of the roll's ten jumps in `copter_flight.bin`, read raw in the test. Two questions were added (135, and `nav.q` of 110).

# The second mend (Tal, 2027-01-02)

The contract's *Three more worlds* and their limits were committed first (4a2a38705), then a commit for each mend; tuned on seeds from 8,600,000 to 8,710,000.

- **Shaking.** A level that stays moved is never taken for it (`jumps._stays`). Where there is no jump and it shakes, the answer says so: from when to when, how many times more, and that which sample came first says nothing (`jumps.burst`).
- **Two changes of one signal** (`jump_here.speaks`): the one that was surely before the jump leads, and the one that may be in its moment is told beside it.
- **No clear start.** The band reaches back to where the growth could have begun unseen (`jump_begins`: `_crept`, before it faster and faster; `_grew`, in noise a growth tells it better than any rise with a beginning;
  `_turned`, a rise that follows upon a fall); never into a time in which it stood exactly still (`_stood`). Where nothing asked of a rise can say when it began, it reaches a third of the rise before the line through it.
- **Less than a sample between two bands is *cannot tell***, as decided. One exception was added: two *steps*, each from one sample to the next. Without it steps with no noise lost 2 points of *before* (limit 1) and bursts 6 - 9 (limit 5); with it
  the false orders of the loops, copies and growths were the same to the answer (800 each).
- **An entry of an event log beside a ramp** that sets off in its sample: *with it, first seen one sample earlier*. Beside a step its own time stands.
- `jumps.py` had passed 1,000 lines: what the samples of a rise say of its beginning is now `jump_begins.py`, moved as it was.

## Scored once: seeds from 9,500,000, the engine of 70d2af1ff, all 130 lines of row 16 (the next unused seeds: from 9,600,000)

Four misses, and they stay misses:

| | Result | Limit |
|---|---|---|
| one step of one loop, noise 1 % | **1.65 % (33 of 2,000)** | 1 % |
| one step of one loop, noise 3 % | **1.15 % (23 of 2,000)** | 1 % |
| a growth with no clear start, noise 3 % | **1.05 % (21 of 2,000)** | 1 % |
| found: smooth, half to a whole rise before, noise 3 % | **54.7 %** | 60 % |

| World | False | | World | False | Limit |
|---|---|---|---|---|---|
| one step of one loop, no noise | 0 of 300 | | a growth with no clear start, no noise / 1 % | 0 / 0 of 300 | 1 % |
| two smooth starts, no noise / 3 % | 0 of 300 / 1 of 2,000 | | a step that stays in a stretch 5 times louder, 8 times | 0.35 % | 2 % |
| a copy with a slow error | 0 of 300 | | ..., 5.5 times | 2.50 % | 5 % |
| still settling; a central difference; a leap; a burst; a phase; the last digit | 0 of 300 each | | ..., 4 times | 9.35 % | 10.55 % |
| all begin with the recording | 0.50 % | | it moves twice, 1 jump / 3 jumps | 0.40 / 0.50 % | 2 % |

Found: steps 2 and 3 apart 100 %; smooth, no noise 85.7 % (75); one sample before each of 3 / 7 jumps 100 / 100 %. The older 102 lines: every one within 1 % (the worst: a smoothed copy, 0.85 %), every *found* limit held
(the true predecessor in its worst case 95.3 %, limit 95: nothing to spare). 60 signals of 1 M samples: 1.21 s (limit 2).

**What is left in the loops.** On 2,000 answers of tuning seeds each, 25 of the 38 false ones at 1 % and 13 of 27 at 3 % are the other signal's own *earlier* move (an earlier command, 3 s before, when the sample time is 0.2 s), which truly came before; what it does
in the jump's moment is told beside it. That is the price of *the sure one leads*: the two worlds ask for opposite answers there. It was not taken out of the judge.

## What was lost, the same 150 seeds (from 8,700,000) for f56087e58 and for this engine
Of 103 lines, over the limit of 5 points of *before*: *exactly still, then a lag, its command in the same sample* -16.0 and *an event log beside it, written in the very sample* -6.0 (both by rule: one sample earlier is *with*, and counted); *a slow process* -7.3
and *ramps, noise 10 %* -5.3 (true losses: wider bands). Bursts and manoeuvres at most -3.4 (the first mend: -8.4). Steps with no noise: 0. *Cannot tell* over all: 6.6 -> 7.3 % (limit: 3 points).

## The recordings
- `heavy_payload.csv`: at 38 and 91 s Wind, Vibe_Z and Motor3 before the roll, more often than chance (3 of 3). At 38 s Wind (to 38.04) before Vibe_Z (from 38.07); at 91 s the two bands now overlap (to 91.04, from 90.98).
- Of the 12 true steps 11 still step; 49+ does not, as after the first mend.
- 108+ (`imu.p`): its band is 34.8 .. 36.3, nothing is told before it. 158+ and `uav_flight_windy` GPS.Alt, its pitch at 581 s (576.2 .. 582.4) and `mc_12` ins.lat (140.0 .. 140.8): *whether anything moved before it cannot be told*.
- 133 (GyrX at 146.5) still has the rates' command and the roll before it, and read raw that is right: what is pointed at is the gyro's way back up, and the roll had fallen by 30 degrees since 146.2.
- The roll at 207.092: its band begins at 206.85 and holds the sample (206.93) in which the command turns. At 60.7 it is asked to be there, and not when.
- One expected answer changed: the plant's controller at 1,501 s, written once a second, beside the inflow at 1,500.0: *before* -> *cannot tell*.
- A signal that only shakes more about the jump is still counted among those that *did not move*: what the answer says of a burst, it says of the signal asked about.

# The third mend: the last change before the trial (Tal, 2027-01-02)

Rules, worlds and limits were written and committed before the engine was changed. *Today*: the engine as it was, 100 answers of seeds from 8,800,000, asked after the limits were written.

**Why.** *Whether anything moved before it cannot be told* is said of 44 of the first trial's 161 questions (27 %), and then no signal at all is shown.

**The rules**
1. Under that sentence, and only there, up to three of *cannot be told* are shown: an event or a command first (a state, then a value that is set), then the larger beside its own scatter, then the nearer: the rule `jump_short.py` already has.
   Those that may be the asked signal itself, smoothed, come last. Those in another file are never shown there: how far off they are is not known, so *about the same time* would be a claim. Each with the band it is known in. Ties stand as in the file.
2. *Clearly larger*: **1.5 times** the largest change that was surely before (a spike counts half, as before). Then the one that may be in the jump's moment leads, and the earlier one is said beside it. The headline does not say then that nothing before can be told.
3. *One signal written twice*: both bands the same (to a tenth of a sample), **and** the samples of the rise and 8 on each side lie on one straight line against each other to 1 % of the jump (rms) and the last digits, and what is left is not the same a whole sample later (added while tuning, before any score: 0.3 s late on a climb of 40 s is less than 1 %). The same band alone may be chance, and stays *cannot be told*.

**The new worlds and their limits** (`tools/accuracy_why_times.py`)

| World | False when | Limit | Today |
|---|---|---|---|
| P moves a little 0.5 - 2.5 s before, and 1.6 - 1.85 times as much in the jump's very moment; no noise / 3 % | P told before or after; the earlier not said beside; the headline says that nothing can be told | 5 % | 8 / 100 % |
| one signal written twice, turned over or scaled; no noise / 3 % | anything but *with* | 2 % | 9 / 100 % |
| a command among ten others that set off about then, S a growth with no clear start | under *cannot be told*: no line, more than three, one of another group, or the command not among them | 1 % | 76 % |

(The third was corrected after its first run on tuning seeds and before any score: the ten set off about the jump's middle, and so nearly all of them after it; now about the command. And a command that is itself told *after* is not missed.)

As they were: *it moves twice* 2 %; every other limit of the contract and of row 16.
**The older lines that are scored again:** those in which at least one answer of 60 tuning seeds differs between the two engines, found by comparing whole answers, and every world of *when did it begin*.

## Scored once: seeds from 9,600,000, the engine of b4f17ff5c (the next unused seeds: from 9,700,000)

Tuned on seeds from 8,800,000 to 8,803,000. 74 kinds: every world of *when did it begin*, and the older lines that the change can touch. On 60 tuning seeds of each of the 102 older lines the whole answers of both engines were compared: 21 lines differ, all of them bursts,
shared manoeuvres or busy unrelated signals, for only there a signal has two changes beside one jump. So all lines of those families were asked (and the two smoothed copies, for rule 3); in the other older lines no answer of 60 differed, and they were not asked again.
300 answers, 2,000 where one was false. The run was cut off once by a restart of the machine after 56 kinds and went on with the 18 that were left, with the same engine and seeds.

**Four misses, and they stay misses** (the same four lines as in the second mend):

| | Third mend | Second mend | Limit |
|---|---|---|---|
| one step of one loop, noise 1 % | **1.10 % (22 of 2,000)** | 1.65 % | 1 % |
| one step of one loop, noise 3 % | **1.05 % (21 of 2,000)** | 1.15 % | 1 % |
| a growth with no clear start, noise 3 % | **1.10 % (22 of 2,000)** | 1.05 % | 1 % |
| found: smooth, half to a whole rise before, noise 3 % | **58.7 %** | 54.7 % | 60 % |

The last two are the same engine with other dice: this change touched no answer of theirs.

| The new worlds | False | Limit |
|---|---|---|
| it moves a little before, and far more in the jump's moment, no noise / 3 % | 0 / 0 of 300 | 5 % |
| one signal written twice, no noise / 3 % | 0.90 % (18 of 2,000) / 0 of 300 | 2 % |
| a command among ten others | 0 of 300 | 1 % |
| **it moves twice** (must not come back), 1 jump / 3 jumps | 0.70 % / 0.45 % | 2 % |

The other worlds: one step of one loop with no noise 0.80 %, a growth 0 / 0.70 %, all begin with the recording 0.45 %, a step in a stretch 5 times louder 0.50 / 1.90 / 9.55 % (limits 2 / 5 / 10.55), all others 0. Found: steps 100 / 100 %, smooth with no noise 77.7 % (75), one sample before each of 3 / 7 jumps 100 / 99.7 %.
The older lines: at most 0.90 % (a smoothed copy), then 0.75 % (bursts of 20 changes, 10 others); the true predecessor at least 99.0 %, more often than chance 94.3 % of 3 jumps (85) and 99.7 % of 7 (99).
60 signals of 1 M samples: 1.5 s (limit 2), and the engine before the change the same on the same machine, loaded as it was (1.4 - 1.8 and 1.5 - 1.7 s).

**Lost:** of no older line *before* fell by more than 0.9 points (60 tuning seeds; limit 5). *Cannot tell* over all lines: 16.36 -> 16.39 % of the signals listed.

## The first trial's questions (161, asked as they were)
- *Whether anything moved before it cannot be told*: 44 of 161 (27 %), as before the change. At least one signal is now shown in **44 of 44** (before: 0). In 110, 111 and 112 `ctrl.pitch_cmd` is among the three; in 78 the phase, the waypoint and its latitude:
  seven signals stepped in that one sample, and nothing the engine knows tells `gdn.acc_y_cmd` from `wp.lat`, so the order of the file decides.
- A clearly larger move now leads in 3 signals of 2 questions, and in `132` (the pitch: 14 at 0.68 s before, 28 in the moment). None of them was in a headline.
- Written twice: the climb rates of 46, the pressure and two heights of 49, a rate in two units (38), the aileron of 108, and two that are nearly so: the altitude and its estimate (26), the two front wheels (34).
- `heavy_payload.csv`, 38 and 91 s: Wind, Vibe_Z and Motor3 before the roll, more often than chance (3 of 3). Of the 12 true steps 11 still step; 49+ does not, as before.

**Known and left.** A signal written twice and rounded after it was scaled can have another band, for its last digit looks finer than it is: it stays *cannot be told* (the 18 of 2,000).
A candidate of another file is never among the three; where there is nothing else the sentence stands alone, and the fold counts it.

# The fourth mend: an order needs more than two samples of the slower between the bands (Tal, 2027-01-02)

Written and committed before the engine was changed. **Why:** the second trial (`spread_trial2.md`): of 42 questions in which an order was given 8 - 9 were false (limit 1 in 10), the same seven for both judges, and each of the seven rests on two samples or less of the slower signal.
No world of row 16 shows it: theirs are recorded at one rate, or leave by steps. The questions of that trial are spent: that the seven go shows that the rule does what it says, not that it is right.

**The rules**
1. *Before* / *after* only where more than two samples of the slower of the two lie between the two bands. One sample is enough where both are steps from one sample to the next. A signal written only when it changes has no sample of its own: then the other's; two of them keep their own times. Else *with* (as the widths say today) or *cannot be told*, and a reason of its own: too near.
2. What is counted over the jumps stays what it was: first seen, by one sample or more. But then the words say *seen first at 3 of its 3*, never *before*.
3. Two lines beside each other are said to be in an order only by the same rule (`together`).
4. Pointed at a later part of a climb: the climb, from where it began (the rule that `in_stretch` has). The list looks back at least to the early edge of the jump's own band.
5. *No other signal moved in this time* only where none did: one that moved by a tenth of its range or more in that time, with no beginning of a move found in it, is named, and is not counted among those that did not move.
6. A command that was surely moved before, and moves again and larger in the jump's moment, keeps its line and its headline (by the earlier step: *changed 1 s before it*). Copies of the asked signal come last.

**Known answers of the tests** (`backend/tests/test_why_samples.py`): bands at 2 and 250 Hz with 0.5, 1, 1.5, 2 and 2.1 slow samples between them (only the last is an order; with two steps from 1 on); a soft start beside a step at one moment and two samples apart (no order); two steps one apart (*with*) and two (*before*);
an entry of an event log one sample before a step (*with*), two (*before*), and two before a soft start (no order); one that is first seen a sample or two before each of 3 jumps (no order, and still more often than chance).

**A new world**, for none has it: *one moment, two rates*: two signals that set off at the same moment, each at its own rate (2 to 250 Hz) and in its own way (a step, a line, a square, a cube, S-shaped), no noise / 3 %. False: an order. Limit 1 %.

**No limit is loosened.** Expected to miss: *found* of smooth starts (75 / 60 %) and *the true predecessor* (95 %: it is asked from one sample of each on). Steps 2 and 3 apart should hold.

## Scored once: seeds from 9,800,000, the engine of 0e5d3cc5d, all 137 kinds of row 16 (the next unused seeds: from 9,900,000)

Tuned on seeds from 8,900,000 to 8,930,000. The engine was not changed after the score. 300 answers a kind, 2,000 where one was false. Asked kind by kind and judged by `accuracy_why.row` itself.

**Four lines miss, and they stay misses.** The first two are the new world, the other two were foreseen; no old limit was loosened.

| | Result | Limit | Before the change |
|---|---|---|---|
| one moment, two rates, no noise | **1.50 % (30 of 2,000)** | 1 % | 11 % (33 of 300, tuning seeds) |
| one moment, two rates, noise 3 % | **1.55 % (31 of 2,000)** | 1 % | 4 % (12 of 300, tuning seeds) |
| found: smooth, half to a whole rise before, noise 3 % | **51.3 %** | 60 % | 58.7 % |
| found: the true predecessor, each case | **88.1 % in the worst** (ramps, a louder one beside it, no noise), 94.2 % over all | 95 % | 99.0 % in the worst |

*The true predecessor* is under 95 % in nine cases: ramps with a louder one 88.1 (no noise) and 88.3 (10 %), ramps alone 90.5, 90.5 and 91.7 (0, 5, 10 %), steps with a louder one 89.8 (10 %), noise with a heavy tail 93.4, and before 2 and 7 jumps 93.2 and 93.6. It is asked from one sample of each on, and the rule asks for more.
In the seven false ones of the new world that were looked at (tuning seeds), the soft one (a cube, or under a coarse last digit) is seen so late that its band does not hold its beginning at all: that is the finder's, not the rule's.

**What had missed and holds now:** one step of one loop 0.45 / 0.60 / 0.65 % (no noise / 1 / 3 %; 1.10 and 1.05 before), a growth with no clear start, noise 3 %: 0.70 % (1.10).

The other worlds: all begin with the recording 0; one signal written twice 1.00 / 0 % (limit 2); it moves twice 1.15 / 0.45 % (2); a little before and far more in the moment 0 / 0.85 % (5); the command in a crowd 0; a step in a stretch 5 times louder 0.35 / 2.60 / 9.15 % (2 / 5 / 10.55); all others 0.
Found: steps 2 and 3 samples apart 100 / 100 %; smooth, no noise 82.0 % (75); one sample before each of 3 / 7 jumps 99.7 / 100 %; more often than chance 96.7 % of 3 jumps (85), 99.6 % of 7 (99).
The 102 older lines: false at most 0.60 % (bursts of 20 changes, 10 others). 60 signals of 1 M samples: 1.73 s (limit 2; the machine was shared).

**What was lost**, 60 tuning seeds of each older line (from 8,910,000), both engines: of all that truly came before, *before* is said of 44.9 -> 39.2 %; *cannot be told* of all that is listed, 7.35 -> 12.97 %. **Both are over what the contract allowed of the first mend** (5 points in no line; 3 points over all).
The most: one side at 1 - 4 Hz 67 -> 4, a state at 2 Hz 53 -> 0, a lag and its command 82 -> 35, 5 Hz and 0.05 s before 23 -> 0, a mode that changes with the cause 82 -> 62, bursts up to -19, ramps with no noise 92 -> 77, steps in 20 % noise 88 -> 72.

## The second trial's questions, asked again (spent: this shows that the rule does what it says)
- The seven false orders (66, 71, 73, 101, 117, 132, 151) are gone. Questions with a line before or after: 42 -> 32.
- Right ones that lost every order: **42, 51, 72**. Right ones that lost a line and kept another: **2, 6** (Vibe_Z before Motor3), **41** (ATT.DesPitch), **49** (RATE.P).
- *Whether anything moved before it cannot be told*: 60 -> 68 of 154.
- 74 was the same rule of pointing: the pointer stood on a later part of a climb, which is no jump of its own. It is now the climb, from 47.0 - 47.1 s, and its size is that of the first part (800 of 4,000). 96 was the same too (a dash of 16 mm, then the slide of 54): now from 9.88 - 9.90 s.
- 28: the shaft had been on its way since 6.5 s: *No other signal set off in this time; some were on their way already, or moved slowly*, and it is named. 36: the command stepped inside the jump's own band, and the list began after it: it is now shown.
- Left: where something else is surely *with* the jump, a cause that is now *cannot be told* stands in the fold and not on a line (117: both commands; 132: the current).

## The first trial's, and the recordings
Of the 12 true steps the same 11 still step; 49+ does not, as before. `heavy_payload.csv`, 38 and 91 s: Wind, Vibe_Z and Motor3 before the roll, more often than chance (3 of 3). At 38 s Wind and Vibe_Z (1.6 samples between them) are no longer in order. Of the 231 askings kept from that trial three lost their only order: 30 (and 30+) and 132.
Expected answers that changed in the tests: Vibe_Z beside Wind at 38 s, an entry one sample before a step (*with*), a ramp two samples after an entry and steps at two rates less than a slow sample apart (*cannot be told*).

## The fifth mend: the sample time there, not the usual one (Tal, 2027-01-02; after Adi's reading, before the third trial)

Written and committed before the engine was changed. *Two samples of the slower* was counted in the usual (median) sample time of the whole recording: a recorder that slows down before the jump, or writes in bursts, has another one there.
**The rule:** the largest step that was really recorded at the band of the signal (touching it) or between the two bands. The exception of two steps the same: one such step. What is counted over the jumps stays as it was.
**Two new worlds**, false: an order; limit **1 %** each: *one moment, one of them recorded 20 times slower from 20 s before it*, and *in bursts of 3 samples* (a pause of 15, 30 or 50 samples). Every other limit as it was.

**What was done**
- The engine asks the steps themselves (`jump_here.pause`, `order_of`), for two lines beside each other too. The exception of two steps does not hold over a pause: what looks like a step there may be any part of a climb.
- Left after the first try, in bursts: each pause hides a part of a climb, and each part was told as a step of its own, a quarter of the climb late. Now the band reaches back over every pause before which the samples were off their level already (`jumps._over_pauses`).
- What is told of a climb pointed at past its first part says so; the list of one pointed at on its way says *just before it began*; *more often than chance* of what was at some jumps only seen first says *seen first*; nothing is said of all the others where one could not be read.

**A second scored run**: seeds from 9,900,000, the engine of 7e326020e, and only the kinds that this change can touch (the next unused seeds: from 10,000,000). On 40 tuning seeds of each of the 139 kinds the whole answers of both engines were compared: besides the two new worlds only *an uneven clock, holes* differs (32 of 40); it was asked too.

| | Result | Limit | The engine of 0e5d3cc5d |
|---|---|---|---|
| recorded 20 times slower from 20 s before it | **2.25 % (45 of 2,000), a miss** | 1 % | 7.3 % (22 of 300, tuning seeds) |
| recorded in bursts of 3 samples | **1.75 % (35 of 2,000), a miss** | 1 % | 11.7 % (35 of 300, tuning seeds) |
| one moment, two rates, no noise / 3 % | **1.60 / 1.25 %, misses** | 1 % | 1.50 / 1.55 % |
| found: smooth, half to a whole rise before, noise 3 % | **47.3 %, a miss** | 60 % | 51.3 % (no answer of it differs between the two: other dice) |
| one step of one loop, no noise / 1 / 3 % | 0.40 / 0.55 / 0.60 % | 1 % | 0.45 / 0.60 / 0.65 % |
| a growth with no clear start, no noise / 1 / 3 % | 0 / 0 / 0 | 1 % | 0 / 0 / 0.70 % |
| found: steps 2 and 3 apart; smooth, no noise; one sample before each of 3 / 7 | 100, 99.7; 82.7; 99.7 / 100 % | 95; 75; 85 / 99 | 100, 100; 82.0; 99.7 / 100 |
| an uneven clock, holes | 0 of 300 | 1 % | 0 |

*The true predecessor* was not asked again: no answer of its kinds differed.

**What is left is not the sample time.** In nearly all of the 36 false answers of the two new worlds that were read (1,800 of tuning seeds) the later one had risen by 3 % or less before its band begins, and in more than half of them it is the evenly recorded one: a soft start that lasts up to 8 s, told half a second and more late.
With BOTH recorded evenly the same starts are put in a false order in **76 of 900 (8.4 %)** at 100 Hz: two samples are then 0.02 s. No world of the list has that (*two smooth starts* rise within 1 s, or 20 samples). This is the finder's band, not this rule, and it is the largest false order that is known.

**Lost:** in *an uneven clock, holes* *before* is said of 29 and not 84 of 318 that truly came before (150 tuning seeds): with its clock uneven by a third and one sample in ten missing, the largest step there is two to three usual ones.
The second trial's questions are answered as by 0e5d3cc5d (the seven false orders gone), the same 11 of 12 true steps step, and `heavy_payload.csv` has Wind, Vibe_Z and Motor3 before the roll, more often than chance, at 38 and 91 s.
