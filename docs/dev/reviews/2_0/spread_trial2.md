# The spread, second trial: the recordings, their truth and the questions (Shaked, 2027-01-02)

Made and committed before any answer was asked: the engine under trial has not seen one of these. Nothing of a result is here.

    python tools/spread_trial2/make.py OUTDIR      # about half a minute; not into git, not into examples/

OUTDIR gets one folder a recording (`recording.csv`, `truth.json`, `twins.npz`), `questions.json` and `digests.json`. The copies of the last two
in `tools/spread_trial2/` are what was committed: 53 recordings, 154 questions; in 83 the signal asked about moved later than another one of its
event. A run elsewhere should give the same digests (another system's math library may differ in a last digit).

## What there is
| Generator | How many | Rates | Noise (times the usual) | The events | Questions |
|---|---|---|---|---|---|
| `make_investigation_demo` | 6 | 25, 50, 100 Hz | 0 - 2 | 3 wind gusts (smooth, the same fault again); heavy and light payload | 18 |
| `make_nav_fault` | 3 | 25, 50 Hz | 0.5 - 2 | a gyro-bias drift that ends in divergence | 9 |
| `make_param_change` | 5 | 20 - 100 Hz | 0 - 2 | 3 steps of the current command | 12 |
| `make_sim_vs_flight` | 4 | ATT / RATE 25, 50 Hz; IMU 125, 250 Hz | 0.5 - 2 | 4 stick doublets (smooth start) | 12 |
| `make_can_bus` | 4 | 5 - 50 Hz, by module | 0.5 - 2 | 2 speed ramps, a turn, a sensor dropout, in two a wheel lock | 12 |
| `make_engine_dyno` (sweep) | 4 | 5, 10, 20 Hz | 0.5 - 2 | 4 set-point changes, two inputs in one sample | 12 |
| `make_simulation_examples` (servo) | 4 | 100 - 500 Hz, two rates in one file | 0.5 - 2 | 4 moves: steps, a ramp, a smooth start | 12 |
| `make_homework` | 1 | 100, 500 Hz | 1 | a step | 3 |
| `make_report_demo` | 2 | 5, 10 Hz | 1, 2 | a gust, and the GPS lost 10 s after its start (one switch) | 4 |
| NEW `gen_press`: a hydraulic press | 10 | 5 - 500 Hz, five recorders | 0 - 3 | see below | 30 |
| NEW `gen_battery`: a battery pack with its cooling | 10 | 0.5 - 50 Hz, six recorders | 0 - 3 | see below | 30 |

The new two: a position controller, valve, chambers, ram and workpiece; and a load, a BMS that derates, cells, coolant and a pump with its controller.
Their events: a step, a ramp, a smooth start, a burst (pump cavitation, a pulsed load), a fault that comes back 3 times (the spool, a connector), two
that start in the same sample (a command and a pump dip; a load step and a pump failure), a slow drift that begins just beside a step (a leak, a
warming day), and in the press a load put on the ram. Each recording holds 3 or 4 of these kinds.

**Left out:** `make_bench_example` (a pressure spike and the command's ramps with no switch; without them only a slow wear), `make_gps_drive` (its route,
red light and dip under the bridge have no switch), the engine's run-up (`env` is a filter over the whole record: it moves before its cause),
`make_simulation_examples`' tank and cruise (their steps are written into the code). Others were not tried. Channels left out: `Exhaust_C` (a centred
smoothing), the CAN temperatures (scaled by the whole run's total), `report_demo`'s ground speeds (constant in the window), text columns that never change.
Crops keep out what has no switch: investigate 14 - 98 s, nav_fault from 27 s, report_demo 75 - 170 s, CAN from 4 s.

## The truth
Each recording is simulated without noise with all its events, with none, and with each one left out. `truth.json`, for every signal:
- `first_i`, `first_t`: the first of its own samples in which all-events and no-events differ by more than rounding (1e-9 of its size); `null`: never.
- `by_event`: the same against "that event left out" - when this event first shows in this signal. An event can show again later through what it left
  behind (a position, a temperature): the event that moves a signal at a given time is the latest whose `first_t` there is not after it.
- `size`: the largest difference. `over_noise_t`: the first sample further off than one `noise_std`. `noise_std`: of recording less noise-free run.
- `driven_by`: from the code. `events`: `id`, `kind`, `at` (the moment written in the recipe; the truth is `first_t`).

`twins.npz` holds the noise-free runs themselves (`time|sig`, `clean|sig`, `without_<event>|sig`, `without_all|sig`) for the yardstick.

**What the generators do that a judge must know** (true of the data, not always of the world): the derivative signals are central differences
(`sim_vs_flight` RATE) and `can_bus`'s speed set point is smoothed over 0.8 s, centred: they begin a sample, or 0.4 s, before what they come from.
In `param_change` the states are stepped one after another within a sample: nearly all begin in the command's own sample. In `sim_vs_flight` the
82 Hz vibration is not noise: it is in every twin, and `noise_std` does not count it.

## The questions
The rule of the first trial (`origin/agent/spread`, `tools/spread_trial.py`): in each recording its signals in the order of the SHA-1 of
`<recording>/recording.csv/<signal>`; the first three that have a jump one can see - the largest that the finder gives (`svcore/jumps.py`, widest 1 s;
no slow climb), at least a tenth of the signal's whole range - asked pointed at the middle of the rise, in a view of a tenth of the recording (`a`, `b`:
a thirtieth of the view on each side), all signals of the recording. The finder only chooses; the script loads neither `jump_here` nor `jump_short`.
No question was chosen or dropped by hand or by its truth.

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

# The result (2027-01-02): it FAILS where an order is given

Two judges, each alone; tables with a reason for each of the 154: `tools/spread_trial2/verdicts_judge1.csv`, `verdicts_judge2.csv`.

| | Judge 1 | Judge 2 | Limit | |
|---|---|---|---|---|
| wrong of all stories (142) | 18, 12.7 % | 14, 9.9 % | 20 % | holds |
| **wrong of those with an order (42)** | **9, 21.4 %** (10 - 37) | **8, 19.0 %** (9 - 34) | 10 % | **fails** |

They found the same seven false orders (W1): 66, 71, 73, 101, 117, 132, 151; the same two *there is no jump here* (74, 96); no stranger in a headline, no headline against its lines. They part only on `nav_fault` (a growth with no clear start: where does it begin?): no reading of it brings the orders under 10 %.
*Cannot be told* is the headline of 60 of 154. So the picture with a stepping line is not built as it was planned, and these questions are spent.

## What the seven have in common (the manager, on the spent questions)
The gap between the two bands, in samples of the slower of the two: 66: 1, 1; 71: 1; 73: 2, 2, 1; 101: 1; 117: 0, 0; 132: 0.1; 151: 0. **Every false order rests on two samples of the slower or less**; of the 33 to 34 right ones all but two or three (41, 72, 8 near it) have a line with more.
The band says in which samples a beginning can lie if it is seen as soon as it is there. One that starts softly, or is recorded slowly, is seen a sample or two later.

**The rule to be tried:** an order needs more than two samples of the slower between the two bands; one sample is enough where both are steps from one sample to the next. Else *with* or *cannot be told*, as the bands say. It was read off these questions, so it proves nothing until it is asked of new ones.

## For the next set
`trial_new.py`: the press's *load* is made with kind `step` and adds 6,000 m to the command, no load is put on the ram (press_2, 4, 7, 9). `dyno` at 20 Hz has repeated time stamps (time rounded to 0.1 s). *No other signal moved in this time* was said in 28 and 36, where others had moved by a quarter of their range.
