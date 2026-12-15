# An autopilot's recording, checked end to end

**The question:** is the whole chain - the model, the sensors, the navigation, guidance, control, the actuators - valid on this run?

**The answer:** not as it is: the navigation fault at 170 - 200 s, the second solution's roll logged in radians, the missed waypoint, the ringing pitch-rate loop, the magnetometer's bias and the model's `Cnb` each need a fix. The strip below gives each stage's status; a click opens it.

[[chain strip]]

[[summary]]

## What was recorded

One synthetic flight of a generic autonomous vehicle, 240 s at 10 Hz: a take-off, a climb, a cruise with 20 s flown by hand, a turn and a descent. The recording holds the whole chain - the simulation's truth (`6dof.*`) with its model file, the sensors, two navigation solutions (`ins.*`, `ekf.*`) and the IMU, guidance with its waypoints and target (`gdn.*`, `wp.*`, `target.*`), the attitude and rate loops (`ctrl.*`), the servos (`act.*`) and the mixer (`mix.*`). The names are the ones of *Help ▸ Name your signals*, so the app recognises every stage by itself and checks each against the next: a command against what followed it, a sensor and the navigation against the truth, the model's data against physics.

A fault was planted in each stage for the checks to find. Nothing below was marked by hand.

## The verdict: every stage, every element

[[chain table]]

## The scenario

The modes are read from the text column `mode`, and each mode has its own command chain: in `MANUAL` (20 s) no acceleration, attitude or rate command is recorded - the pilot is on the surfaces (the roll swings to {{ max(abs(ctrl.roll), 112, 132) :.0f }}°), and those loops are **not counted** while they are not in control; in `ATT_HOLD` (8 s) the attitude is commanded with no acceleration command above it. A manual phase is an event, not a failure of the controller.

[[states mode | table]]

## What the app found by itself

[[moments]]

## Stage by stage

### The simulation on its own

The angle of attack passes its 20° bound for half a second at 150 s (to {{ max({6dof.alpha}) :.0f }}°). The recording also ends in the air: the app continues the track to the ground as a body with no lift and no thrust and says where and when it would arrive (a map's ⋯ ▸ *Continue to the ground* draws it).

[[chain sixdof]]

### The model's data

The parameters file beside the recording (`mission_run.model.json`) is checked against physical rules - signs, ranges, the centre of gravity against the neutral point. One datum is wrong: `Cnb` has the sign of a directionally unstable aircraft.

[[chain model]]

### Sensors

Each sensor against the truth: the magnetometer reads {{ mean({mag.heading} - {6dof.att.yaw}, 20, 60) :.0f }}° off, the GPS is silent for 4 s from 60 s, the barometer is 2 m high (inside its bound).

[[chain sensors]]

### Navigation

Two faults that the truth shows and that the navigation's own consistency shows too, without the truth: its north velocity jumps 6 m/s for 6 s from 170 s (it stops agreeing with its own position and with the IMU), and its position walks 25 m away between 185 and 200 s. The second solution (`ekf.*`) resets 9 m at 120 s, and its roll is logged in radians among degrees - the units check across the chain names both signals.

[[chain navigation]]

[[navigation | ref 6dof, position, top 2]]

### Guidance

The loops follow; the path does not: the cruise's waypoint is passed 150 m away, and the leg to it is off its line.

[[chain guidance]]

### Control

The pitch-rate loop rings at 1.5 Hz between 160 and 170 s (a gain too high: up to {{ max(abs(ctrl.q - ctrl.q_cmd), 160, 170) :.0f }}°/s off its command). The roll loop is sound outside the manual phase. A frequency sweep in the roll-rate command (82 - 98 s, 0.2 - 2 Hz) gives the loop's response - its bandwidth, delay and margins - in `[[chain response]]`; its tracking is judged outside the sweep.

[[chain control]]

[[chain response]]

### Actuators and mixer

The right aileron's servo moves at most 30°/s where the left one keeps up with its command; the mixer is recognised as a V-tail mixer, the mixer written in the model file is the one the recording shows, and both ailerons sit at their ±20° stops through the turn (the roll gives way first).

[[chain actuators]]

[[chain mixer]]

## Conclusion

- **Not valid as it is:** the navigation fault at 170 - 200 s, the second solution's roll in radians, the missed waypoint, the ringing pitch-rate loop, the magnetometer's bias and the model's `Cnb` each need a fix before the next run; the angle of attack at 150 s needs an explanation.
- **Limitations to accept or fix:** the slow right aileron, the ailerons at their stops in the turn, the GPS gap.
- **Not a failure:** the manual phase - found as an event (its own command chain) and left out of the roll loop's verdict.
- **Next:** fix, record the same names again and open this report on the new file - every part fills itself.
