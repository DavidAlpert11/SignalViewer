# The spread, third trial: the recordings, their truth and the questions (Shaked, 2027-01-02)

Made and committed before any answer was asked: the engine under trial has not seen one of these. Nothing of a result is here.

    python tools/spread_trial3/make.py OUTDIR      # about half a minute; not into git, not into examples/

OUTDIR gets one folder a recording (`recording.csv`, `truth.json`, `twins.npz`), `questions.json` and `digests.json`. The copies of the last two
in `tools/spread_trial3/` are what was committed: 51 recordings, **236 questions**; in 138 the signal asked about moved later than another one of its
event (98 first). Two runs here gave the same digests (another system's math library may differ in a last digit).
`trial3.py` holds the recipes; it runs the second set's makers (`tools/spread_trial2`, not changed) and `gen_lift.py`, `gen_water.py`.

**One thing differs from the second set's rule, and is said first:** it asks the first **five** signals of a recording that have a jump, not the first
three (`make.SIGNALS`): with three, 51 recordings give 151 questions, under the 200 asked for. Order, finder, view and pointing are the same, so the
first three of each recording are exactly what the old rule gives; the 4th and 5th are the same dice gone on with.

## What there is
| Generator | How many | Rates | Noise (times the usual) | The events | Questions |
|---|---|---|---|---|---|
| `make_investigation_demo` | 6 | 20, 32, 40, 64, 80 Hz | 0.25 - 2.5 | 3 wind gusts each; heavy and light payload | 28 |
| `make_nav_fault` | 2 | 16.7, 12.5 Hz | 0.7, 1.6 | a gyro-bias drift that ends in divergence | 10 |
| `make_param_change` | 4 | 16 - 80 Hz | 0.25 - 2.5 | 3 steps of the current command | 10 |
| `make_sim_vs_flight` | 3 | ATT / RATE 10 - 16.7 Hz; IMU 50 - 83 Hz | 0.7 - 1.6 | 4 stick doublets | 15 |
| `make_can_bus` | 3 | 2.5 - 17 Hz, by module | 0.7 - 1.6 | 2 speed ramps, a turn, a dropout, in two a wheel lock | 15 |
| `make_engine_dyno` (sweep) | 3 | 1.25, 2, 2.5 Hz (no repeated time stamps) | 0.25 - 1.3 | 4 set-point changes | 15 |
| `make_simulation_examples` (servo) | 3 | 50 - 167 Hz | 0.7 - 1.6 | 4 moves: steps, a ramp, a smooth start | 9 |
| `make_homework` | 1 | 100, 500 Hz (written in its code) | 1.3 | a step (at 2.18 s) | 4 |
| `gen_press` (second set's), other mixtures | 4 | 2.5 - 167 Hz | 0.7 - 2.5 | the load really on the ram, in all four | 20 |
| `gen_battery` (second set's), other mixtures | 4 | 0.25 - 16.7 Hz | 0.25 - 1.6 | see the second set's document | 20 |
| NEW `gen_lift`: a traction lift | 9 | 0.25 - 250 Hz, eight recorders | 0.25 - 2.5 | see below | 45 |
| NEW `gen_water`: a water-treatment loop | 9 | 0.25 - 100 Hz, seven recorders | 0.25 - 2.5 | see below | 45 |

`make_report_demo` is left out this time: its gust and its lost GPS are written at 140 and 150 s in its code, and new event times were asked for.
The rest of what the second set left out is left out here too; its crops and dropped channels hold (the same wrappers).

**The lift's events:** a car call (a smooth start: the whole chain behind it); passengers step in or stream in over 3 s; a loose safety contact that
opens 3 times in one ride; the mains sags smoothly or steps down; a bad rail joint (a burst); the guides run dry (a slow drift, beside a mains step);
200 kg in the same sample as a call. **The water loop's:** steps of the level and temperature set points, a smooth pH set point, a ramp of the demand,
a step of the raw water's alkalinity, cavitation (a burst), the header's supply falling 3 times, the raw water warming (a drift, beside a level step),
the demand and the raw water in the same sample.

**Causes before effects:** of the 226 events, in 102 (45 %) some signal begins at least 10 samples (of the slower of the two) after the first signal
the event moves. By the code the long delays are the lift's door, brake and rides, the water loop's controller ticks and pipes, and the slow states.

## What a judge must know
**The truth** is made as in the second set (its *The truth*): `truth.json` (`first_t`, `by_event`, `size`, `over_noise_t`, `noise_std`, `driven_by`),
`twins.npz`. Read `first_t` in the samples of the signal's own recorder: **a slow recorder shows its signal later than a fast one shows what it drives.**

**`gen_lift`** (simulated at 2 ms; its controller ticks each 10 ms). Recorders: panel 10 Hz, plc 50, brake 125, drive 250, car 100, door 20, mains 5,
thermal 0.5 (at a rate of 2, half of each). Delays by the code, in seconds and (2 ms) steps:
- call -> `door_cmd` 0 at the next tick (up to 5 steps); the door moves from the next step and takes 2 s (1,000); closed under 2 % (1.96 s).
- 0.3 s (150) after the door is closed: `brake_cmd`, `drive_on`. The coil (lag 0.12 s) passes 0.8 A after 0.10 s (51): `open_contact`.
- 0.2 s (100) after the contact: `speed_ref` starts, softly. **`motor_current` and `speed` move before `speed_ref`:** at release the car rolls under
  its unbalance until the drive holds it. A load event shows in the drive only from the next ride's release.
- at the floor: `brake_cmd` off; the coil passes 0.35 A after 0.17 s (83), the contact 60 ms (30) later; then `drive_on` off and the door opens.
- safety opens: `brake_cmd`, `drive_on`, `speed_ref` at the next tick (up to 5 steps); the current goes (10 ms lag) and the car coasts until the brake
  drops, about 0.23 s (115) later, then stops at once. It restarts 0.3 s after the contact is whole again.
- **`panel.safety` and `panel.floor_asked` (10 Hz) can show after what they cause** (up to 0.1 s, 25 samples of the drive).
- a call made while the car is on its way waits: it shows in `floor_asked` alone until the car is free.
- a mains dip moves the drive only when the current it wants passes what the low voltage leaves; an event with nobody riding moves few signals
  (a burst only `car.accel`, a load while standing only `car.load`). `mains.voltage` also droops a little with the drive's own power; `motor_temp`
  is very slow; `car.load` lags its passengers by 0.2 s; `car.accel` carries the rope's 6 Hz after every change of acceleration.

**`gen_water`** (simulated at 10 ms). Recorders: ops 2 Hz, ctl 5, valve 20, pump 100, tank 5, quality 1, thermal 0.5 (at a rate of 2, half of each).
- level set -> `valve_cmd` at the level controller's next tick (1 Hz: up to 1 s, 100 steps); pH and temperature controllers tick each 2 s (200).
- `valve_cmd` -> `position` the next step, at most 8 % each second; `flow_in` 0.3 s lag; `pressure` and `current` follow the flow; `level` integrates.
- `dose_cmd` -> `dose_flow` 1.5 s lag; **`ph` only 8 s (800) of pipe after that**, then a mixer of about 5 s and a probe of 3 s.
- `heat_cmd` -> `heater_power` 2 s lag; **`temp` only 6 s (600) of pipe after that.** `temp` also moves when `flow_out` does (the same heat, more water).
- the raw water's alkalinity acts at the mixer: `ph` with no pipe; the dose answers at the next tick, and `ph` feels it 8 s later.
- `ops.*` (2 Hz) can show up to 0.5 s after what it drives in faster recorders. `pump.vibration` is cavitation and noise alone.

**The press and the battery** are the second set's code (its notes hold); here their recorders keep every 3rd or 4th of the usual samples. The press's
`load` is an event of kind `load`: 6 kN on the ram from one sample to the next (`force` at once, then `pos`, then `valve_cmd` at the next control
tick): it is a step for the rule below. In the battery, once the BMS holds the current under the demand, a later load event can move `demand` alone.

**The shipped ones**: the second set's notes hold (central differences in `sim_vs_flight`, the centred 0.8 s in `can_bus`, `param_change`'s states
stepped within a sample, the 82 Hz vibration).

## For asking
`ask.py OUTDIR answers.json answers.txt`, once, with the committed `questions.json`. It has not been run. The makers load neither `jump_here` nor
`jump_short` (`make.py` asserts it); `svcore/jumps.py` only chooses the questions. `backend/tests/test_spread_trial3.py` holds the recordings.

# From the second set, word for word
(Its commit, count of questions and file names are the second set's; this set's are above.)

## The limits (from `why_times_adi.md`)
> **Limits: at most 1 in 5 wrong of all, and at most 1 in 10 of those with an order, at least 30 of them.** If it fails, those questions are spent.

> **The yardstick of a beginning** (the manager): the true start is the one without noise. A mark off it is wrong when it is more than 8 px off and the true start is outside the band - but for what moved less than one standard deviation of the signal's own noise by the near edge of the band: nobody can see that.

## How it is judged (the manager, 2027-01-02, written after the questions were asked and before anybody read an answer beside its truth)
The engine was asked once, at b4f17ff5c, by `ask.py`: the 154 committed questions, never another list (with today's finder `make.py` would choose a slightly different one; the committed one stands). Its answers: `answers.txt`.
A question whose answer shows at least one line beside the asked signal is a **story**. What is judged is what the page would say: the headline, the lines in their order, *before / after*, the bands, the counts. A story is **wrong** when any one of these holds:
- **W1, a false order.** A line says *before* or *after* the jump, and by the truth the two began in the same recorded sample of the slower of the two, or the other way round. One sample apart said as *before* is wrong; said as *with, one sample earlier* it is right. An order between two lines is claimed
  only where their bands do not overlap.
- **W2, a stranger.** The headline names a signal (or says *more often than chance* of it) that by the truth does not belong to the event that moved the asked signal and does not drive it. A stranger on a line under a headline that says *nothing can be told from chance* or *cannot be told* is counted apart (S), not wrong.
- **W3, a beginning outside its band**, by the yardstick above; the asked jump's too. With a view of a tenth of the recording 1,040 px wide.
- **W4, a headline against its lines.**
- *There is no jump here* where the truth has one of the size asked about is wrong too, and counts as a story.
The event that is judged is the one that moved the asked signal at the pointed time (*The truth*). A later move of the same signal within one event (its way back, its settling) has its own beginning: read it from the noise-free twin (`twins.npz`), not from `first_t`.
Counted apart: S; *cannot be told* where the twins give an order of more than two samples of the slower (lost, L); the true driver recorded and on no line (M).
Two judges, neither sees the other's verdicts before both are done. Where they part: the manager, with both reasons written down.

## Added for this set
- W1 is asked by the rule on trial too: an order said between two that began within two samples of the slower is wrong unless both are steps and the truth is that order by at least one sample
- `nav_fault` style growths with no clear start: the beginning is the first sample at which 5 % of the move that was pointed at is done.
- **This set** was asked once, at 7e326020e: the 236 committed questions (five signals a recording, not three: decided before any answer, for the engine gives an order less often now). Its answers: `tools/spread_trial3/answers.txt`; 60 have an order on a line. Where the text above names b4f17ff5c and 154 questions, it is the second set's.
- The slower one's sample is the time between its real samples there, not its usual one.
- Limits, unchanged: at most 1 in 5 wrong of all stories; at most 1 in 10 of those with an order. What happens if it fails was written before (NEXT.md, 2027-01-02): the picture has bands alone and no stepping line, and *before* is kept for what came before 3 jumps of 3.

# The result (2027-01-02): NOT passed, by one case

| | Judge 1 | Judge 2 | The manager's ruling | Limit | |
|---|---|---|---|---|---|
| wrong of all stories (218) | 19, 8.7 % | 17, 7.8 % | 18 or 19 | 20 % | holds |
| **wrong of those with an order (60)** | 7, 11.7 % | 6, 10.0 % | **7, 11.7 %** (5 - 23) | 10 % | **fails** |
| a false order itself, of the 60 | 3 | 2 | 3 | - | told |

They parted in two: 53 and 198 (which has no order on a line by both tables). **53 is wrong:** pointed at 9.55 s, the middle of a fall from 15.5 to -17.2, the page told of the climb after it, from 9.97 s. (193, a stranger by both, stays wrong too: read the other way it would be 6 of 60. A limit is not passed by choosing the reading.)
Much better than the second trial (8 - 9 of 42), and both judges say of it: not yet. **No false order was found between two sharp changes.** The false ones are soft starts told late (176, 191: the gap between the bands was 4.5 and 11.5 samples, so no wider gap would have helped);
the other wrong ones are headlines that name a stranger (178, 193, 194, 217: a controller's own tick of 0.04 % and less, the event before) and beginnings a sample or more off.

## What follows, as it was written before the questions were asked
1. The picture (screen B) has bands and no stepping line, and no headline of an order.
2. *Moved before it* is said only of what came before the jump at 3 jumps of 3 or more. Of one jump the page says what the recording shows and no more: ***first seen** 0.8 s before it*, with its band; the same rows, in the order of time.
3. To be asked anew on new recordings, if somebody wants it: *before* between two sharp changes. And for the engine: a tick of next to nothing is no *most likely worth a look*; the move that is pointed at is the one that is told (53); soft starts.
These questions are spent.
