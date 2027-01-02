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
