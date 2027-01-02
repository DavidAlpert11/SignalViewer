# When did it begin: the cases, before the mend (Adi, 2027-01-01; adopted by the manager)

Why: the trial of the spread (branch `agent/spread`, `spread_trial.md`) found that the order the engine gives is often not in the data. Read again by Adi: **25 of 102 stories wrong; where an order is drawn, 25 of 40; where a band is, none**
(14 of those 62 read). The card on main says the same *x s before*. ACCURACY row 16 did not see it: its worlds leave by steps or clean ramps, each from a source of its own. Scripts: branch `archive/readers-scripts-2.0`, `why_times/`.

## The causes, as run
- **B, one sample apart is an order** (135, 158+, 16+): `jump_here.order` answers *before* when the bands touch, ahead of its own *within a sample each: with*.
- **A, the way back of a leap** (20, 58, 83): `jumps._fit`. A tiny later change is fitted back onto the leap's tail and told as a large jump (moved 0.02 at 20.4 s, told as 46.7 at 20.2). In 20 the leap is found and then rejected. Mending B hides 58 and 83, and cures neither.
- **C, two things.** A slow error that wanders (29; wrong also with its slow part taken out: 12.1 - 12.2, truth 12.9). And a best start outside its own band, with no error at all (110: `_begins` fits 6.00 and caps the band at 5.86 - 5.88; with a level before it, right).
- **D, two in one sample, the smooth one seen later** (65+: band from 140.024, truth 140.0). 111+ is mixed: its way back, and a last digit of 1e-6 where `digit_of` stops at 1e-5.

## The worlds (false: at most 1 % in each; 300 answers, a world with a false one 2,000)
| World | Known answer | False when | Today |
|---|---|---|---|
| One step of one loop: actuator, rate, angle, cosine; 3 - 6 digits; noise none / 1 % / 3 % | all leave in one sample | before or after | 12 / 27 / 7 % |
| Two smooth starts at one moment, powers 1 - 3 and S, rises of other lengths; noise none / 3 % | one moment | an order | 0 / 7 % |
| A copy with a slow error of 1 - 5 % of the jump | one moment | an order | 31 % |
| Still settling from an earlier move, no noise | leaves with its command | an order; a best start outside its own band (never) | 5 % |
| A central difference beside its source | one moment | an order, either way | 89 % |
| A leap that dies in 1 - 4 samples, then a small undershoot; asked at the way back | with its command, by its first sample | before; a jump told over 10 times what moved there | 80 % |
| A burst: 3 axes, noise 7 - 16 times for 1.5 s or more | no order among them | an order | 62 % |
| A phase and the ramp it starts | one moment | an order | 100 % |
| A creeping value's last digit ticks before a mode | a stranger | named as an event or a value that is set | not run |
| All begin with the recording | one moment, or too little before | an order | not run |

**Found, so that wide bands are no way out:** steps 2 samples apart, and 3 apart with noise 5 %: *before* in at least 95 % (today 100). Smooth, the predecessor half to a whole rise earlier: at least 75 % with no noise, 60 % with 3 % (today 81, 67).
The predecessor one sample before each of 3 / 7 jumps: told as *with*, and *more often than chance* in at least 85 / 99 %.

## Three more worlds (the second reading, 2027-01-01; the limits are the manager's, written before the second mend)
The first mend (`agent/why-times`) brought three faults that no world above shows. The two last columns are of the seeds from 8,600,000, 300 answers each: the engine of f56087e58, and the first mend's.

| World | Known answer | False when | Limit | f56087e58 | First mend |
|---|---|---|---|---|---|
| A growth with no clear start (logistic, exponential; no noise / 1 % / 3 %), P a step when 0 - 10 % of S is behind it | not to be ordered, or *with* | P before S; or more than 5 % of the rise behind the early edge of the band | 1 % | 0 / 3.3 / 6.7 % | 60 / 8.7 / 10.3 % |
| A step that stays, inside a stretch 5 times louder (8, 5.5, 4 times the noise round it) | there is a jump, at its sample | *no jump here* (or one told more than 15 samples off) | 2 / 5 %; at 4: 10.55 %, which is f56087e58's 7.55 % of 2,000 and 3 points | 0 / 2.7 / 8 % | 25 / 77 / 93 % |
| A predecessor that moves twice: a step 0.27 / 0.9 s before, then slowly about the jump; 1 and 3 jumps | before, by its step | *cannot tell* with no line for it, or the headline says that nothing can be told (or *after*) | 2 % | 1 / 0 % | 64 / 51 % |

Of the growth, *after* (S had begun before P stepped) is not false, for it had; how often it is said stands beside the number.
**Decided with them:** less than one sample between two sampled bands is *cannot tell*. It is known to cost *smooth, noise 3 %* some 7 points; its limit of 60 % stays, and a miss is written as one.

## What must not be lost
- `heavy_payload.csv`, 38 and 91 s: Wind, Vibe_Z, Motor3 before Roll, *more often than chance*; at 38 s Wind also before Vibe_Z (at 91 s those two bands only touch).
- Row 16's *found* limits. In no line of it may *before* fall by more than 5 points (steps with no noise: 1); *cannot tell* grows by at most 3 points over all its lines.
- Of the 12 true steps 32, 34+, 35+, 36+, 49+, 102, 103, 104, 144+, 147+, 153+ and the sketch's own question, at least 11 still step.

## Rules decided
- **One sample apart is *with*.** Asked of the width of the two bands together, not of *they touch* (or Wind > Vibe_Z goes too). (And since the second reading: bands with less than a sample between them are no order, *cannot tell* - but for two steps that each went from one sample to the next: there a band is the time between two samples and no guess.) The plain mend kills the strength (40 of 40 to 0 of 40, for `count` counts only *before*): so *one sample earlier* is counted there, and the row says it: *first seen one sample earlier*.
- **Pointing at a rise.** What began inside the stretch wins; if nothing did, the largest jump whose rise covers the pointer (tried: 159 of 161 get the jump they point at, 92 today, none answered today changes). A step on a long climb still wins; a climb marked slow stays slow; the list of the others
  ends at the jump's own `hi`, not at the pointer, and looks back from its beginning, and says so when that is out of view.
- **Under *Nothing that can be told from chance*** the picture draws no stepping line and no headline of an order: rows by time with their bands. It is no mend: the next trial judges a false order in the rows' WORDS too, line or none.
- **The yardstick of a beginning** (the manager): the true start is the one without noise. A mark off it is wrong when it is more than 8 px off and the true start is outside the band - but for what moved less than one standard deviation of the signal's own noise by the near edge of the band: nobody can see that.

## The next trial of the picture
The mend's commit is frozen and asked once; two people judge. **First measure:** new recordings, made by somebody other than the mender: the generators with other seeds, event times, rates and noise, and two generators the mender has not seen; the truth from a twin run without the event, committed before the answers.
**Second:** signals 4 - 6 of each family by the same dice. Limits: at most 1 in 5 wrong of all, **and at most 1 in 10 of those with an order, at least 30 of them.** If it fails, those questions are spent.
