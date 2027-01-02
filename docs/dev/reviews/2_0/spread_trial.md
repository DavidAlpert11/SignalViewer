# The spread: the trial that can stop it (LEAP.md, B) - Tal, 2027-01-01

Written and committed before the drawing was made and before any answer was asked for. The limit is never loosened; the table goes under it.
Question: does the picture of *Why did this jump here?* tell the truth about the recordings whose truth we know, because we made them?

## What is under trial
The rows are the engine's own lines (`svcore/jump_short.py`: at most three) and the signal asked about, in the order of time.
- **The headline**: when the engine says of signals before the jump *more often than chance*: those rows, in order (*A, then B; then S* - *then* only where a step is
  drawn, *and* where it is not), with the engine's own sentence under it. In every other case the engine's own sentence is the headline.
- **The line** steps from a row to the next only when their bands (`lo`-`hi` of the engine) do not overlap. Else: a band, and the words that it cannot be told.

## The questions (`tools/spread_trial.py ask`; chosen with no look at an answer)
1. Every file under `examples/` that opens as a recording over time. Left out, and counted: tables of runs (one row a run, no time), and raw streams of bytes.
2. Recordings with the same signals in the same folder are one family: its first and its last by name (so that 24 runs of one script are not 24 votes).
3. In each: its signals in the order of the SHA-1 of `<path>/<signal>` - a throw of dice that is the same every time; the first three that have a jump one can see: the largest
   that the finder gives (`svcore/jumps.py`, widest 1 s; no slow climb), at least a tenth of the signal's whole range.
4. Asked as on the plot: pointed at the middle of the rise, in a view of a tenth of the recording (`openWhyHere`: a thirtieth of the view on each side), all signals of the recording.
The sketch's own question (`heavy_payload.csv`, Roll, 38.4 s) is asked too, and is not counted unless the dice choose it.

## The truth
From the generator (`backend/svcore/example_data/`) and the raw values: in which sample each signal first does what it would not have done without the event; what drives what.
Written beside each question with the line of the generator it rests on. What cannot be decided counts as **wrong**.

## A wrong story - any one of these
- **W1, a false step.** The line steps from A to B (or the headline says *then*), and by the generator B began before A or in the same recorded sample - or they answer one event, and only noise, size or
  sample time made one of them be seen first.
- **W2, a stranger in the headline.** A signal named in the headline, or in the sentence under it, as before the jump or with it, that by the generator came after the jump, or has nothing to do with it: neither drives it
  (at any distance) nor answers the same event. That the sentence says *it may be chance* does not save it.
- **W3, a beginning off the curve.** The mark of a beginning stands more than 8 px from where the curve (1440 x 900) starts to move, and outside the band that is drawn for it. The jump asked about too.
- **W4, the headline against the picture.** Another order, number or signal than the rows show; *then* over a band; a strength word the engine did not give.

Not wrong, and counted apart: *cannot be told* where the generator knows the order; a row of a stranger that is in no headline (S: the picture still puts it on the line); no row at all; the true driver in the recording and not
among the rows (M).

## The limit
**At most 1 in 5 wrong** - of the questions whose picture has at least one row beside the asked one (a picture that says nothing tells no story, and may not make the share look better). The share of all the
questions is given beside it. Over the limit: the screen waits, and what in the engine is to be mended is written here.

## Added after the first run, before its pictures were judged
69 of the 161 questions were answered *There is no jump here*: a slow rise, pointed at in its middle, began before the stretch that the app takes round the pointer. That is an answer the screen gives today, so it
stays in the table - and the person's next step is the one button under it, *Ask about that jump*. Those are asked again by that button (marked `+`), judged by the same rules, and the limit is asked of both: the
first asking alone, and the two together.

---

# The result (the same day; the drawing: components/Spread.tsx at this commit)

**Over the limit: 21 of 102 stories are wrong, 20.6 %. The screen waits; the engine first.** By a hair - but the share hides what matters: **where the line steps, 21 of 40 pictures are wrong; where a band is drawn, 0 of 62.**
Or's case and its sisters are among the right ones (the headline with *then*, 3 of 3, and the sketch's own question): what *more often than chance* says held. The steps drawn from one jump alone did not.

How near the line this is: four of the 21 are wrong by the letter only (16+, 17+: a phase and its ramp a sample apart; 65+, 80+: the roll, then the yaw it turns): without them 17 of 102. And six that are counted right stand under
*Nothing that can be told from chance moved before it* while the line steps through what moved before it (105, 106, 130, 132, 133, 49+): with them 27 of 102. The letter was written first, so it is 21.
The verdicts are mine, from the generator and the raw values; nobody else has read them yet. Families of one script count twice (65+ and 80+ are one flight).

## The wrong ones, by cause - all in the times, none in the drawing
| | Cause | Which | What is to be mended in the engine |
|---|---|---|---|
| C | the beginning of a curve that bends, or that an error wanders under, is placed to a sample or two, and the true beginning is outside its band | 29, 38, 110, 30+, 54+; alone: 9, 47+, 50+, 76+, 79+, 120+ | `jumps._begins` / `_fit`: the band has to reach back to the first moment that is not ruled out - against what the signal does in the seconds before, not against a straight line |
| D | two that leave in one sample: the small or smooth one is seen later, and its band does not say so | 21+, 65+, 80+, 107+, 108+, 111+ | the same mend: for a smooth start, `lo` is where it could have begun unseen |
| B | one sample apart is called an order: a slope worked out over the samples on both sides begins a sample before its own source; a ramp is first seen a sample after the switch that starts it | 135, 137, 16+, 17+, 158+ | `jump_here.order`: two that are a sample apart are *with*. The price: 94+ (u, then y, 0.002 s) is then told as a band |
| A | the way back of a leap is taken for the move, a sample after it | 20, 58, 83 | `in_stretch` / the lead: a jump that only undoes the one just before it is told with that one, by its first sample |
| E | in a burst of shaking, each axis' largest sample is a jump | 37 | the scatter to hold a jump against: that of the seconds round it too |
| F | the tick of a last digit is *a value that is set* | 33 | a step of one digit of a signal that only creeps is no command |

C and D are one mend and 11 of the 21. Without it the limit is not met; with it alone, if it turns them into bands, 10 of 102.
Why row 16 of ACCURACY.md did not see it: its made-up signals leave by a step or a clean ramp, each from its own source. Here they are worked out of each other, smooth, in one step of one loop. Such a world belongs in the row before the mend.

## Seen on the way
- **69 of 161 askings (43 %) got *There is no jump here*** though a person points at the steepest place of the largest jump: a rise longer than a fifteenth of the view begins outside the stretch. Its button then finds it in 56. A jump whose rise crosses the
  stretch should be the one asked about.
- Mine, for the screen: the picture takes in the whole rise, so with a rise of a minute the beginnings stand on one pixel (16+, 17+, 54+, 65+): the window is to go by the beginnings. An angle that goes round is drawn as a leap (24+). `32.4 → 32.4`: too few digits.
- A strength word only for *before*: with no such word, and one jump, a stepping line says more than the sentence over it. To be decided when the engine is mended; it is no way round the limit.

## The table
Left out: 18 files (tables of runs, bytes); 42 families, 62 recordings, 7 of them with no jump one can see (ardupilot_lanes, vacuum, local_frames, three_objects, the three of multirate). `n+`: asked again by the button.

| | pictures | wrong | |
|---|---|---|---|
| asked once, at least one row beside the asked one | 66 | 10 | 15.2 % |
| asked again by the button (+) | 36 | 11 | 30.6 % |
| **the two together: what the limit is for** | 102 | 21 | 20.6 % |
| of these: with a step of the line | 40 | 21 | 52.5 % |
| of these: bands only | 62 | 0 | 0.0 % |
| the asked signal alone (no story; only W3 can fail) | 45 | 6 | 13.3 % |
| the headline with *then* (more often than chance) | 3 | 0 | 0.0 % |
| *Nothing that can be told from chance moved before it* over a line with a step | 18 | 12 | 66.7 % |

### With rows beside the asked one
| | recording | asked | drawn (`>` a step, `+` a band) | verdict | the truth |
|---|---|---|---|---|---|
| 1 | automations/platform_run.csv | ctrl.roll_cmd 140 s | mode+ctrl.speed_cmd+act.throttle+ctrl.roll_cmd | right | the phase sets every command in that step (commands, build) |
| 13 | bench/pump_run_07.parquet | MotorTemp 560 s | Phase+MotorTemp | right | at 560 s the phase ends, and with it the term that warmed the motor (run_07) |
| 20 | bridge_inspection/field_test.csv | act.motor2 205.7 s | wp.lat > ctrl.pitch_cmd > mix.roll+act.motor2 | **wrong W1** A | the waypoint's commands move mix.roll and motor2 at 205.6, in the sample of pitch_cmd; 205.7 is their way back (make_bridge_inspection: the mixer answers in the same step) |
| 27 | bridge_inspection/montecarlo/mc_12.csv | wp.lat 140.2 s | 6dof.att.yaw+ins.att.yaw+wp.lat | right | the waypoint, the mode and the yaw command change in one step of the mission |
| 28 | bridge_inspection/sim_run.csv | ctrl.p 360.9 s | mode+wp.lat+wp.lon+ctrl.p | right | the waypoint, the mode and the yaw command change in one step of the mission |
| 29 | bridge_inspection/sim_run.csv | 6dof.vel.d 12.9 s | ins.vel.d > 6dof.vel.d | **wrong W1** C | ins.vel.d is 6dof.vel.d with an error: both leave at 12.9; the slow error was taken for the beginning (8.1-11.0) |
| 32 | can_bus/vehicle.log | Brake.wss_fault 95.126 s | WheelSpeeds.fl > Brake.abs_state+Brake.wss_fault | right | the ABS sets both 0.12 s after the sensor fell to 0 (DROPOUT, FAULT_AT) |
| 33 | can_bus/vehicle.log | Drive.mode 55.012 s | Battery.voltage+Battery.temp > Drive.mode | **wrong W2** F | the battery's temperature ticks by its last digit (0.5); nothing to do with the mode at 55 s (make_can_bus MODE) |
| 37 | copter_flight.bin | IMU[0].AccX 140.41 s | VIBE[0].Clip > IMU[0].AccY > IMU[0].AccZ > IMU[0].AccX | **wrong W1** E | one shaking 137-143 s; which sample of each axis is the largest is a throw of dice (make_example_bin VIB, burst) |
| 38 | copter_flight.bin | IMU[0].GyrZ 200.17 s | CTUN.BAlt > IMU[0].GyrZ | **wrong W3** C | the descent begins at 196.9 (simulated anew, no noise); drawn at 198.65, band 198.4-199.2: about 25 px off, outside the band |
| 39 | copter_flight.bin | RATE.R 152.17 s | RATE.YDes+RATE.PDes+ATT.Roll+RATE.R | right | the turn to the next waypoint (simulate) |
| 40 | engine_dyno/dyno_sweep.csv | RPM 399.1 s | Vibration_g+RPM | right | the speed leaves the resonance band, 4500 rpm |
| 51 | folder_of_flights/X8-B_2026-10-17.bin | IMU[0].AccY 103.41 s | RATE.YDes+ATT.DesYaw+ATT.DesRoll+IMU[0].AccY | right | the turn to the next waypoint (simulate) |
| 52 | gnc_end_to_end/mission_run.csv | mix.thrust 20 s | mode+gdn.wp+wp.lat+mix.thrust | right | one phase, or one step of one loop: the same sample |
| 55 | gnc_split/faults_6dof.csv | 6dof.vel.d 20 s | 6dof.att.pitch+6dof.thrust+6dof.vel.d | right | one phase, or one step of one loop: the same sample |
| 58 | gnc_split/faults_control.csv | ctrl.q_cmd 20.1 s | ctrl.pitch_cmd+mix.thrust+act.motor > ctrl.q_cmd | **wrong W1** A | q_cmd leaps to 72.9 at 20.0 in the sample of pitch_cmd (it is its derivative, _chain); 20.1 is its way back |
| 59 | gnc_split/faults_control.csv | ctrl.q 20 s | ctrl.pitch_cmd+mix.thrust+act.motor+ctrl.q | right | one phase, or one step of one loop: the same sample |
| 60 | gnc_split/faults_control.csv | act.aileron_l 200 s | ctrl.roll_cmd+ctrl.pitch_cmd+act.aileron_l_cmd+act.aileron_l | right | one phase, or one step of one loop: the same sample |
| 61 | gnc_split/faults_guidance.csv | gdn.speed_cmd 20 s | mode+gdn.wp+wp.lat+gdn.speed_cmd | right | one phase, or one step of one loop: the same sample |
| 62 | gnc_split/faults_guidance.csv | gdn.alt_cmd 20 s | mode+gdn.wp+wp.lat+gdn.alt_cmd | right | one phase, or one step of one loop: the same sample |
| 64 | gnc_split/faults_nav.csv | ins.vel.d 20 s | ins.att.pitch+ins.vel.d | right | one phase, or one step of one loop: the same sample |
| 67 | gnc_split/faults_sensors.csv | imu.acc_y 200 s | imu.acc_z+imu.gyro_x+imu.gyro_y+imu.acc_y | right | one phase, or one step of one loop: the same sample |
| 68 | gnc_split/faults_sensors.csv | imu.gyro_z 200 s | imu.acc_y+imu.acc_z+imu.gyro_x+imu.gyro_z | right | one phase, or one step of one loop: the same sample |
| 69 | gnc_split/faults_sensors.csv | imu.gyro_x 140 s | imu.acc_y+imu.acc_z+imu.gyro_y+imu.gyro_x | right | one phase, or one step of one loop: the same sample |
| 72 | gnc_split/nominal_6dof.csv | 6dof.thrust 20 s | 6dof.att.pitch+6dof.vel.d+6dof.thrust | right | one phase, or one step of one loop: the same sample |
| 73 | gnc_split/nominal_control.csv | act.motor 20 s | ctrl.pitch_cmd+mix.thrust+ctrl.q+act.motor | right | one phase, or one step of one loop: the same sample |
| 74 | gnc_split/nominal_control.csv | act.vtail_l 20 s | ctrl.pitch_cmd+mix.thrust+act.motor+act.vtail_l | right | one phase, or one step of one loop: the same sample |
| 75 | gnc_split/nominal_control.csv | act.vtail_l_cmd 20 s | ctrl.pitch_cmd+mix.thrust+act.motor+act.vtail_l_cmd | right | one phase, or one step of one loop: the same sample |
| 77 | gnc_split/nominal_guidance.csv | mode 20 s | gdn.wp+wp.lat+wp.lon+mode | right | one phase, or one step of one loop: the same sample |
| 78 | gnc_split/nominal_guidance.csv | gdn.acc_y 139.8 s | mode+gdn.wp+wp.lat+gdn.acc_y | right | one phase, or one step of one loop: the same sample |
| 81 | gnc_split/nominal_nav.csv | ins.vel.d 20 s | ins.att.pitch+ins.vel.d | right | one phase, or one step of one loop: the same sample |
| 83 | gnc_split/nominal_sensors.csv | imu.acc_z 20.2 s | imu.acc_x > imu.gyro_y+imu.acc_z | **wrong W1** A | acc_x, gyro_y and acc_z all leap at 20.0, one step of the climb; for two of them the way back at 20.2 was taken |
| 84 | gnc_split/nominal_sensors.csv | imu.gyro_x 140 s | imu.acc_y+imu.acc_z+imu.gyro_y+imu.gyro_x | right | one phase, or one step of one loop: the same sample |
| 86 | gps_nmea/city_drive.nmea | RMC.status 71 s | GGA.fix+GGA.sats+RMC.status | right | the fix is lost / found, one sentence sets all |
| 87 | gps_nmea/city_drive.nmea | GGA.sats 75 s | GGA.fix+RMC.status+GGA.sats | right | the fix is lost / found, one sentence sets all |
| 89 | gps_nmea/receiver.nmea | GGA.fix 60 s | GGA.sats+RMC.status+GGA.fix | right | the fix is lost / found, one sentence sets all |
| 101 | investigate/heavy_payload.csv | Mode 12 s | DesRoll+Mode | right | DesRoll is written only in this mode (run) |
| 102 | investigate/heavy_payload.csv | Motor1 91.98 s | Wind > Vibe_Z > Roll > Motor1 | right | the order written by run(): wind, +0.1 the shaking, +0.2 the motors, +0.35 the roll; back in that order |
| 103 | investigate/heavy_payload.csv | Roll 91.44 s | Wind > Vibe_Z > Motor3 > Roll | right | the order written by run(): wind, +0.1 the shaking, +0.2 the motors, +0.35 the roll; back in that order |
| 104 | investigate/light_payload.csv | Motor3 92 s | Wind > Vibe_Z > Motor1 > Motor3 | right | the order written by run(): wind, +0.1 the shaking, +0.2 the motors, +0.35 the roll; back in that order |
| 105 | investigate/light_payload.csv | Vibe_Z 92.24 s | Motor3+Wind+Motor1 > Vibe_Z | right | the order written by run(): wind, +0.1 the shaking, +0.2 the motors, +0.35 the roll; back in that order |
| 106 | investigate/light_payload.csv | Wind 92.04 s | Vibe_Z > Motor3+Motor1 > Wind | right | the order written by run(): wind, +0.1 the shaking, +0.2 the motors, +0.35 the roll; back in that order |
| 110 | nav_fault/ref.csv | ctrl.elevator 6.08 s | nav.q > ctrl.limited+ctrl.pitch_cmd > ctrl.elevator | **wrong W1** C | nav.q answers the elevator and leaves at 6.02; drawn at 5.88, before the command that moved it |
| 113 | param_change/pump_kt050.csv | motor.torque 30 s | cmd.current+motor.torque | right | torque = kt x current |
| 115 | param_change/pump_kt055.csv | motor.torque 3 s | cmd.current+motor.torque | right | torque = kt x current |
| 116 | param_change/pump_kt055.csv | cmd.current 3 s | motor.torque+cmd.current | right | torque = kt x current |
| 117 | report_demo/mission_gust.csv | sim.att.pitch 180 s | ctrl.alt_cmd+ctrl.pitch_cmd+act.elevator+sim.att.pitch | right | alt_cmd or the phase steps, the rest answers in the same step (simulate) |
| 118 | report_demo/mission_gust.csv | act.elevator 180 s | ctrl.alt_cmd+ctrl.pitch_cmd+sim.vel.down+act.elevator | right | alt_cmd or the phase steps, the rest answers in the same step (simulate) |
| 122 | report_demo/mission_ref.csv | sim.att.pitch 180 s | ctrl.alt_cmd+ctrl.pitch_cmd+act.elevator+sim.att.pitch | right | alt_cmd or the phase steps, the rest answers in the same step (simulate) |
| 124 | run_012.csv | RPM 46.8 s | Gear+RPM | right | rpm = speed / gear, the same sample |
| 125 | run_012.csv | Gear 6.97 s | RPM+Gear | right | rpm = speed / gear, the same sample |
| 127 | run_014.csv | Gear 8.42 s | RPM+Gear | right | rpm = speed / gear, the same sample |
| 128 | run_014.csv | RPM 8.42 s | Gear+RPM | right | rpm = speed / gear, the same sample |
| 130 | serial_link/link_columns.csv | byte_5 16 s | byte_7 > byte_5 | right | two bytes of a message, each at its own time: a stranger on the line, in no headline (S) |
| 132 | sim_vs_flight/flight_attitude_doublets.bin | RATE.PDes 182.16 s | ATT.DesPitch > ATT.Pitch > IMU[0].GyrY > RATE.PDes | right | command, +45 ms the attitude, then its rate (second_order) |
| 133 | sim_vs_flight/flight_attitude_doublets.bin | IMU[0].GyrX 146.51 s | ATT.DesRoll+RATE.RDes > ATT.Roll > IMU[0].GyrX | right | command, +45 ms the attitude, then its rate (second_order) |
| 135 | sim_vs_flight/sim_attitude_doublets.mat | ATT.DesPitch 66.5 s | RATE.PDes > ATT.DesPitch | **wrong W1** B | PDes is the slope of DesPitch over the sample before and after it (np.gradient): it is made from it, and starts a sample early by that alone |
| 137 | sim_vs_flight/sim_attitude_doublets.mat | ATT.Roll 30.53 s | RATE.RDes > ATT.DesRoll > ATT.Roll | **wrong W1** B | RDes and DesRoll: the same as 135 (that Roll answers after both is right) |
| 138 | simulation/cruise_sim.csv | throttle 10.05 s | speed+speed_cmd+throttle | right | the command, and what it moves (_servo, cruise, process_plant) |
| 139 | simulation/cruise_sim.csv | speed_cmd 10.05 s | speed+throttle+speed_cmd | right | the command, and what it moves (_servo, cruise, process_plant) |
| 141 | simulation/cruise_test.csv | throttle 10.05 s | speed_cmd+throttle | right | the command, and what it moves (_servo, cruise, process_plant) |
| 142 | simulation/cruise_test.csv | speed_cmd 10.05 s | throttle+speed_cmd | right | the command, and what it moves (_servo, cruise, process_plant) |
| 146 | simulation/montecarlo/mc_m0.8_f0.6_s1.csv | pos_cmd 0.5 s | current+pos_cmd | right | the command, and what it moves (_servo, cruise, process_plant) |
| 149 | simulation/montecarlo/mc_m1_f1_s4.csv | pos_cmd 0.5 s | current+pos_cmd | right | the command, and what it moves (_servo, cruise, process_plant) |
| 150 | simulation/process_plant.h5 | controller/setpoint_C 600 s | controller/output_kW+controller/setpoint_C | right | the command, and what it moves (_servo, cruise, process_plant) |
| 155 | simulation/servo_step.mat | cmd.pos_cmd 1 s | plant.pos+cmd.pos_cmd | right | the command, and what it moves (_servo, cruise, process_plant) |
| 16+ | bench/pump_run_08.parquet | RPM_cmd 560.02 s | Phase > RPM_cmd | **wrong W1** B | phase and command are written by one clock: the ramp starts at 560 with a height of 0 and is first seen a sample later |
| 17+ | bench/pump_run_08.parquet | Flow 30.02 s | Phase > RPM_cmd+RPM+Flow | **wrong W1** B | the same as 1016, at 30 s |
| 19+ | bridge_inspection/field_test.csv | ctrl.yaw_cmd 308.9 s | mode+wp.lat+wp.lon+ctrl.yaw_cmd | right | the waypoint, the mode and the yaw command change in one step of the mission |
| 21+ | bridge_inspection/field_test.csv | truth.alt 1.2714 s | truth.att.roll+truth.vel.d+gdn.speed > truth.alt | **wrong W1** D | alt is the sum of vel.d: both start at 0 s; it was only seen later |
| 22+ | bridge_inspection/montecarlo/mc_01.csv | 6dof.alt 393.35 s | mode > 6dof.alt | right | the waypoint, the mode and the yaw command change in one step of the mission |
| 23+ | bridge_inspection/montecarlo/mc_01.csv | ins.att.yaw 309 s | mode+wp.lat+wp.lon+ins.att.yaw | right | the waypoint, the mode and the yaw command change in one step of the mission |
| 24+ | bridge_inspection/montecarlo/mc_01.csv | 6dof.att.yaw 309 s | mode+wp.lat+wp.lon+6dof.att.yaw | right | the waypoint, the mode and the yaw command change in one step of the mission |
| 26+ | bridge_inspection/montecarlo/mc_12.csv | 6dof.alt 393.35 s | mode > 6dof.alt | right | the waypoint, the mode and the yaw command change in one step of the mission |
| 30+ | bridge_inspection/sim_run.csv | 6dof.vel.n 13.4 s | ins.vel.d > 6dof.vel.d > 6dof.vel.n | **wrong W1** C | ins.vel.d as in 29: drawn 3.6 s before the signal it is a copy of |
| 34+ | can_bus/vehicle_start.mf4 | WheelSpeeds.fl 6.92 s | Brake.pressure+Brake.pedal+Drive.gear > WheelSpeeds.fl | right | into D and on the brake at 6.0, the car leaves after it (GEAR, SPEED): one departure |
| 35+ | can_bus/vehicle_start.mf4 | Motor.speed 6.6631 s | Brake.pressure+Brake.pedal+Drive.gear > Motor.speed | right | into D and on the brake at 6.0, the car leaves after it (GEAR, SPEED): one departure |
| 36+ | can_bus/vehicle_start.mf4 | Motor.torque_cmd 6.6031 s | Brake.pressure+Brake.pedal+Drive.gear > Motor.torque_cmd | right | into D and on the brake at 6.0, the car leaves after it (GEAR, SPEED): one departure |
| 46+ | folder_of_flights/X8-A_2026-09-02.bin | GPS[0].VZ 67.212 s | CTUN.DCRt+CTUN.CRt+GPS[0].VZ | right | the turn to the next waypoint (simulate) |
| 49+ | folder_of_flights/X8-B_2026-10-17.bin | BARO[0].Press 196.01 s | ATT.DesPitch+RATE.PDes+GPS[0].Spd > BARO[0].Press | right | the turn to the next waypoint (simulate) |
| 54+ | gnc_end_to_end/mission_run.csv | ins.att.yaw 140.61 s | ins.vel.n > ins.att.yaw | **wrong W1** C | ins.vel.n and the yaw both leave at 140.0 (the truth without noise: 11.834 after 11.902); its band 139.3-139.7 is over before that |
| 57+ | gnc_split/faults_6dof.csv | 6dof.nz 140 s | 6dof.p+6dof.thrust+6dof.att.roll+6dof.nz | right | one phase, or one step of one loop: the same sample |
| 63+ | gnc_split/faults_guidance.csv | gdn.course 140 s | mode+gdn.wp+wp.lat+gdn.course | right | one phase, or one step of one loop: the same sample |
| 65+ | gnc_split/faults_nav.csv | ins.att.yaw 140.4 s | ins.att.roll > ins.att.yaw | **wrong W1** D | the roll and the yaw leave in the same sample, 140.0 (build: the yaw is worked out of the roll in that step); the yaw is smaller, so it was seen later |
| 71+ | gnc_split/nominal_6dof.csv | 6dof.nz 140 s | 6dof.p+6dof.thrust+6dof.att.roll+6dof.nz | right | one phase, or one step of one loop: the same sample |
| 80+ | gnc_split/nominal_nav.csv | ins.att.yaw 140.4 s | ins.att.roll > ins.att.yaw | **wrong W1** D | the same as 1065 |
| 94+ | homework/step_sim.mat | y 1.002 s | u > y | right | u drives y |
| 95+ | inspection_local/flight_1.csv | nav_z 2 s | nav_y+target_y+target_z+nav_z | right | nav follows the target in the same step (fly) |
| 96+ | inspection_local/flight_1.csv | nav_y 115.85 s | target_y+nav_y | right | nav follows the target in the same step (fly) |
| 97+ | inspection_local/flight_1.csv | target_y 115.85 s | nav_y+target_y | right | nav follows the target in the same step (fly) |
| 100+ | inspection_local/flight_3.csv | nav_z 2 s | nav_y+target_y+target_z+nav_z | right | nav follows the target in the same step (fly) |
| 107+ | nav_fault/fault.csv | true.qx 35.36 s | air.speed+true.pitch+imu.q > true.qx | **wrong W1** D | one motion that grows from the start, with no moment of beginning; qx is worked out of the same pitch, and is only seen later |
| 108+ | nav_fault/fault.csv | imu.p 35.6 s | imu.q > true.qy+true.qx > imu.p | **wrong W1** D | the same: p is q squared, small, and so seen last |
| 111+ | nav_fault/ref.csv | true.qw 2.14 s | ctrl.pitch_cmd > nav.pitch > ctrl.limited > true.qw | **wrong W1** D | qw is the cosine of the pitch: both leave at 2.04; ctrl.limited (2.12) is drawn before it, and is the headline |
| 119+ | report_demo/mission_gust.csv | sim.vel.north 120 s | mission.phase+ctrl.speed_cmd+ctrl.roll_cmd+sim.vel.north | right | alt_cmd or the phase steps, the rest answers in the same step (simulate) |
| 121+ | report_demo/mission_ref.csv | sim.vel.north 120 s | mission.phase+ctrl.speed_cmd+ctrl.roll_cmd+sim.vel.north | right | alt_cmd or the phase steps, the rest answers in the same step (simulate) |
| 140+ | simulation/cruise_sim.csv | speed 10 s | speed_cmd+throttle+speed | right | the command, and what it moves (_servo, cruise, process_plant) |
| 144+ | simulation/montecarlo/mc_m0.8_f0.6_s1.csv | current 0.992 s | pos_cmd+pos > current | right | the command, and what it moves (_servo, cruise, process_plant) |
| 147+ | simulation/montecarlo/mc_m1_f1_s4.csv | current 1.104 s | pos_cmd+pos > current | right | the command, and what it moves (_servo, cruise, process_plant) |
| 153+ | simulation/servo_step.mat | drive.current 1.61 s | cmd.pos_cmd+plant.pos > drive.current | right | the command, and what it moves (_servo, cruise, process_plant) |
| 154+ | simulation/servo_step.mat | plant.pos 1 s | cmd.pos_cmd+plant.pos | right | the command, and what it moves (_servo, cruise, process_plant) |
| 158+ | uav_flight.csv | GPS.Alt 27.6 s | ATT.Pitch > GPS.Alt | **wrong W1** B | the pitch is worked out of the slope of the altitude (np.gradient): it starts a sample early by that alone |

### The asked signal alone
Wrong:
- 9 ballistics/model_with_met.csv, met.cd: W3, the drag bends at 23.1 s; band 23.6-26.7, mark at 26.1.
- 47+ folder_of_flights/X8-A_2026-09-02.bin, GPS[0].Lat: W3, the latitude falls from about 104 s (the leg turns); drawn at 85.6, band 82-92.
- 50+ folder_of_flights/X8-B_2026-10-17.bin, GPS[0].Lat: W3, the same as 1047.
- 76+ gnc_split/nominal_guidance.csv, gdn.speed: W3, the speed leaves at 20.0 (the command); drawn at 18.8, band 18.3-18.8.
- 79+ gnc_split/nominal_nav.csv, ins.vel.e: W3, the top is at 143.0; drawn at 145.5, band 144.7-146.8.
- 120+ report_demo/mission_ref.csv, sim.vel.east: W3, the bottom is at 139.1; band 139.7-142.0.
Right: 14 pump_run_07.parquet Phase, 31 vehicle.log WheelSpeeds.fl, 41 dyno_sweep.csv Power_kW, 42 dyno_sweep.csv Throttle_pct, 43 runup_vibration.csv block.accel, 44 runup_vibration.csv block.accel_env, 45 runup_vibration.csv phase, 48 X8-A_2026-09-02.bin GPS[0].Status, 56 faults_6dof.csv 6dof.alpha, 85 city_drive.nmea GSA.hdop, 88 receiver.nmea GGA.hdop, 90 receiver.nmea GSV.in_view, 92 step_measured.csv u, 93 step_sim.mat u, 114 pump_kt050.csv cmd.current, 123 run_012.csv DriveMode, 129 link_columns.csv byte_7, 131 link_columns.csv byte_6, 134 flight_attitude_doublets.bin MSG.Message, 136 sim_attitude_doublets.mat RATE.RDes, 151 process_plant.h5 plant/temperature_C, 152 process_plant.h5 plant/heater_kW, 156 uav_flight.csv ATT.Yaw, 160 uav_flight_windy.csv ATT.Pitch, 2+ platform_run.csv ins.vel.e, 15+ pump_run_07.parquet Flow, 18+ pump_run_08.parquet Current, 25+ mc_12.csv ins.lat, 91+ step_measured.csv y, 98+ flight_3.csv true_y, 99+ flight_3.csv nav_sigma, 112+ ref.csv true.qy, 126+ run_014.csv Throttle, 143+ cruise_test.csv speed, 145+ mc_m0.8_f0.6_s1.csv pos, 148+ mc_m1_f1_s4.csv pos, 157+ uav_flight.csv GroundSpeed, 159+ uav_flight_windy.csv GPS.Alt, 161+ uav_flight_windy.csv GroundSpeed.

*No jump here* or *too little before it* at the first asking (70): 2, 3, 4, 5, 6, 7, 8, 10, 11, 12, 15, 16, 17, 18, 19, 21, 22, 23, 24, 25, 26, 30, 34, 35, 36, 46, 47, 49, 50, 53, 54, 57, 63, 65, 66, 70, 71, 76, 79, 80, 82, 91, 94, 95, 96, 97, 98, 99, 100, 107, 108, 109, 111, 112, 119, 120, 121, 126, 140, 143, 144, 145, 147, 148, 153, 154, 157, 158, 159, 161. Still nothing after the button (13): 4+, 5+, 6+, 7+, 8+, 10+, 11+, 12+, 53+, 66+, 70+, 82+, 109+; with no button to press: 3.
