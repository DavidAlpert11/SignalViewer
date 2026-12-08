---
description: "Name your logged signals so the app finds command and response pairs, objects on a map, navigation errors and the guidance-control-navigation chain by itself."
---

# Name your signals

Signal Viewer finds several things in a recording **by the signal names alone** and offers each as one click: in
the file panel's **Found in this file** line (newest file first), in the file's right-click menu (*Found in this
file ▸*) and in the command palette (Ctrl+K, group *Found*). *Why?* on the line names the signals each find matched.

Record (or export) your signals with names like these and the app does the rest. The same table is in the app:
**Help → Name your signals** - tick what your log should have and *Make this recording* builds one to try, *Save the
guide…* writes this whole page (in the app's language) to hand to whoever writes the logs.

| What the app does | Names it recognises | For example |
|---|---|---|
| **Command and response** - a plot per pair, the command dashed beside what it got; Checks' tracking metrics; the report's `[[tracking]]` | the same name with a command word before or after it (after `_` `-` `.` or in camel case), in the same file: commanded, reference, setpoint, command, desired, demand, target, des, dem, cmd, tgt, ref, set, sp | `ctrl.roll_cmd` / `ctrl.roll`, `DesRoll` / `Roll`, `alt.target` / `alt` |
| **Objects on the map** | a group with a latitude and a longitude (`lat`, `latitude` / `lon`, `lng`, `long`, `longitude`), with `alt` and `roll` / `pitch` / `yaw` (or a quaternion) when you have them; or north / east / down in metres with an origin - or `posx` / `posy` / `posz` (ECEF, ENU or NED by their values) | `uav.lat`, `uav.lon`, `uav.alt`, `uav.att.roll` |
| **Truth vs navigation errors** - both on a map and *Compare objects…* opened on them: position, velocity and attitude errors with their statistics; the report's `[[navigation]]` | two such groups of the same platform: one named as the truth (`truth`, `true`, `6dof`, `physics`, `phys`, `groundtruth`, `sim`, `model`, `plant`, `dyn`), one as the navigation system (`nav`, `navigation`, `ins`, `ekf`, `ahrs`, `est`, `kf`, `filter`, `fusion`). Same platform: the same name once those words are taken out (`uav1.truth` / `uav1.nav`), or one truth in the file. Add `vel.n` / `vel.e` / `vel.d` and `att.roll` / `pitch` / `yaw` to both for velocity and attitude errors | `6dof.lat` / `ins.lat`, `physics.lat` / `nav.lat` |
| **Angles from a quaternion** - roll / pitch / yaw worked out as formulas you can edit | a group with the four parts of a quaternion (`qw` / `q0` / `q[0]` / `q_w` …) and no roll / pitch / yaw of its own | `ahrs.qw`, `ahrs.qx`, `ahrs.qy`, `ahrs.qz` |
| **Modes as bands** over the time plots | a column of text values (or a signal whose values have names) | `mode` = TAKEOFF, CLIMB, CRUISE |
| **Sensors in several copies** - a plot per field with every copy, so the one that disagrees shows | the same fields under a group with a number: `[0]` / `[1]`, or `1` / `2` when most of the fields are the same | `imu[0].ax` / `imu[1].ax`, `baro1.alt` / `baro2.alt` |
| **Actuators and saturation** | `u`, `effort`, `actuator`, `motor`, `servo`, `valve`, `throttle`, `pwm`, `duty`, `torque`, `output` | `act.servo_elevator`, `act.throttle` |
| **Byte columns → messages** | columns `byte_0` … `byte_N` (one message per row) | `byte_0`, `byte_1`, … |
| **Many runs as an envelope** | three or more open files with the same signal names | `run_001.csv`, `run_002.csv`, `run_003.csv` |

A recording made with the end-to-end names, with three faults for the events to find: **Help → Examples → guidance,
control and navigation - end to end** (`examples/gnc_end_to_end/mission_run.csv`).

![The end-to-end example: the Control tab with roll, altitude and speed against their commands, the stretches where a loop did not follow shaded, and the Events the app wrote by itself](images/61_gnc_end_to_end.png)

<!-- names-guide: written by the app (frontend/src/namingGuide.ts, SV_WRITE_NAMING=1 npx vitest run src/namingGuide.test.ts) - do not edit by hand -->
## How to build your log

1. A time column first (`time`, in seconds - or a date and time).
2. One group per thing, written as a prefix: `uav.lat`, `uav.att.roll`, `ins.vel.n` - the parts separated by `.`, `/` or `_`.
3. The role as the last part of the name, in one of the words below; the unit in brackets or as the last word: `alt [m]`, `roll_deg`.
4. A position in metres: write its frame (`ned.x`, `pos_ned_x`, `ecefX`) and give a local one an origin group (`origin.lat` / `lon` / `alt`). `posx` / `posy` / `posz` work too - their values decide ECEF, ENU or NED.
5. Name what each group is: a truth / simulation, a navigation solution or a receiver (the class words below) - two groups of one platform are then compared by themselves.
6. A command beside its response: the same name with a command word (`roll_cmd` / `roll`, `DesRoll` / `Roll`).
7. States as text (TAKEOFF, CRUISE) or as numbers whose values have names; sensors in copies under numbered groups (`imu[0]`, `imu[1]`).

## A recording from end to end (guidance, navigation, control)

Record each layer under a group of its own, with the words below; then one click - *End to end* in the *Found in this file* line - opens a tab per layer, the objects on a map, the navigation's checks, and every place a response does not follow its command (shaded, in the events).

- `mode` - the flight mode / phase as text (or numbers with names): which loop is in control when; a loop not in control is then told from an error
- `gdn.*` - guidance: the waypoint, the distance to it, what it asks of control (`gdn.course_cmd` beside `gdn.course`)
- `ctrl.*` - control: each command beside its response (`ctrl.roll_cmd` / `ctrl.roll`, `ctrl.alt_cmd` / `ctrl.alt`)
- `act.*` - actuators: servos, motors, throttle, valves (their saturation shows)
- `nav.*` (or `ins.*`, `ekf.*`) - the navigation solution: lat / lon / alt, `vel.n` / `vel.e` / `vel.d`, `att.roll` / `pitch` / `yaw` (or a quaternion)
- `6dof.*` (or `truth.*`, `sim.*`) - in a simulation, the truth with the same fields: the navigation error is measured against it
- `imu.*` - the IMU in the body: `acc_x` / `acc_y` / `acc_z` (m/s²) and `gyro_x` / `gyro_y` / `gyro_z` (rad/s): the navigation is checked against it

Its header (Help ▸ Name your signals ▸ *An end-to-end recording* ▸ *Make this recording* builds one to try):

```
time,mode,gdn.wp,gdn.dist_wp,gdn.course_cmd,gdn.course,wp.lat,wp.lon,target.lat,target.lon,target.alt,6dof.lat,6dof.lon,6dof.alt,6dof.att.roll,6dof.att.pitch,6dof.att.yaw,6dof.vel.n,6dof.vel.e,6dof.vel.d,ins.lat,ins.lon,ins.alt,ins.att.roll,ins.att.pitch,ins.att.yaw,ins.vel.n,ins.vel.e,ins.vel.d,ctrl.roll_cmd,ctrl.roll,ctrl.alt_cmd,ctrl.alt,ctrl.speed_cmd,ctrl.speed,imu.acc_x,imu.acc_y,imu.acc_z,imu.gyro_x,imu.gyro_y,imu.gyro_z,act.servo_elevator,act.throttle
```

## Every name the app recognises

### Objects on the map - where they are

- **Latitude**: `lat`, `latitude`
- **Longitude**: `lon`, `lng`, `long`, `longitude`
- **Altitude**: `alt`, `altitude`, `height`, `hgt`, `alt_msl`, `altmsl`
- **A position in metres**: x / y / z with a frame word `ecef`, `ned`, `enu` (`ned.x`, `pos_ned_x`, `nedX`); north / east / down (NED) or east / north / up (ENU) under a position group `pos`, `position`, `lla`, `geo`; `posx`, `pos_y`, `positionx`, `position_y`… with no frame - ECEF, ENU or NED by their values
- **Where a local position is placed**: a group named `origin`, `ref`, `home`, `datum` with lat / lon / alt, beside or above the position; a log's origin `ORGN`, `HOME_POSITION`, `GPS_GLOBAL_ORIGIN`, `home_position`, `HOME`
- **Flight-log groups known by name**: `POS`, `GPS`, `GPS2`, `XKF1`, `NKF1`, `AHR2`, `SIM`, `SIM2`, `vehicle_global_position`, `vehicle_local_position`, `vehicle_gps_position`, `sensor_gps`, `GLOBAL_POSITION_INT`, `LOCAL_POSITION_NED`, `GPS_RAW_INT`, `GPS2_RAW`, `SIM_STATE`
- **Points aimed at (not a track)**: a target `target`, `tgt`, `aim`, `goal`, `aimpoint`; an impact point `impact`, `poi`, `impact_point`, `ip`; a waypoint `wp`, `wpt`, `waypoint`, `dest`, `destination`, `next_wp`, `nextwp`; a commanded position `cmd`, `cmd_pos`, `pos_cmd`, `setpoint`, `sp`, `des`, `desired`, `pos_sp`, `pos_des` - as a group (`wp.lat`, `target.lon`) or after lat / lon / alt (`lat_cmd`); held between steps they are drawn as points, moving as a track

### Objects on the map - how they point

- **Roll**: `roll`, `phi`
- **Pitch**: `pitch`, `theta`
- **Yaw / heading**: `yaw`, `heading`, `hdg`, `psi`
- **A quaternion (w, x, y, z)**: w `qw`, `q0`, `q[0]`, `q_w`; x `qx`, `q1`, `q[1]`, `q_x`; y `qy`, `q2`, `q[2]`, `q_y`; z `qz`, `q3`, `q[3]`, `q_z` - with no angles of its own, roll / pitch / yaw are worked out from it (*Angles from the quaternion*)
- **Attitude groups**: `att`, `attitude`, `euler`, `angles`, `ori`, `orientation`, `q`, `quat`, `quaternion`
- **No attitude at all**: the object points where it moves (course over ground, the climb angle), or borrows another object's angles

### Velocity (compared between objects)

- **Under a velocity group**: north / east / down (or n / e / d) under `vel`, `velocity`, `v_ned`, `velned`
- **Right under the object**: `vn`, `ve`, `vd` · `veln`, `vele`, `veld` · `vel_n`, `vel_e`, `vel_d` · `vel_n_m_s`, `vel_e_m_s`, `vel_d_m_s`

### What each group is (a whole part of its name)

- **Truth / simulation**: `phys`, `physics`, `6dof`, `groundtruth`, `truth`, `true`, `sim`, `model`, `plant`, `dyn`
- **Navigation solution**: `nav`, `navigation`, `ins`, `ekf`, `ahrs`, `est`, `kf`, `filter`, `fusion`
- **Receiver**: `gps`, `gnss`, `rcv`, `rx`, `pvt`, `ublox`, `novatel`

### Units

In brackets at the end (`alt [m]`, `roll (deg)`) or as the last word: `deg`, `degs`, `degrees`, `rad`, `rads`, `radians`, `m`, `ft`, `meters`, `metres`, `feet`, `cm`, `mm`, `km`. A position in metres written in cm, mm, km or ft is not added without a conversion.

### Command and response

The same name with a command word before or after it - after `_` `-` `.` or in camel case - in the same file: `commanded`, `reference`, `setpoint`, `command`, `desired`, `demand`, `target`, `des`, `dem`, `cmd`, `tgt`, `ref`, `set`, `sp`. For example `roll_cmd` / `roll`, `cmd.roll` / `roll`, `DesRoll` / `Roll`, `RollCmd` / `Roll`, `alt.target` / `alt`. Each pair is a plot (the command dashed); where the response does not follow, an event.

### Is the navigation right? (IMU)

A navigation solution with lat / lon / alt, vel.n / vel.e / vel.d and its attitude, and an IMU in the body: accelerometers (acc_x / AccX / xacc / ax, m/s² or [g]) and gyros (gyro_x / GyrX / xgyro / gx, rad/s or [deg/s]) - the position is checked against the velocity, the velocity against the accelerometers, the attitude against the gyros

### Guidance (end to end)

A group with a guidance word (gdn, guid, guidance, wp, waypoint, mission, traj, path, route) for what guidance asks of control - its commands pair with their response as above; with control, actuators and navigation, End to end opens them layer by layer

### And more

- **Modes as bands**: A column of text values (or a signal whose values have names)
- **Sensors in several copies**: The same fields under a group with a number: [0] / [1], or 1 / 2 when most fields are the same
- **Actuators and saturation**: u, effort, actuator, motor, servo, valve, throttle, pwm, duty, torque, output
- **Byte columns → messages**: Columns byte_0 … byte_N (one message per row)
- **Many runs as an envelope**: Three or more open files with the same signal names

## A CSV header that has them all

```
time,mode,6dof.lat,6dof.lon,6dof.alt,6dof.att.roll,6dof.att.pitch,6dof.att.yaw,6dof.vel.n,6dof.vel.e,6dof.vel.d,ins.lat,ins.lon,ins.alt,ins.att.roll,ins.att.pitch,ins.att.yaw,ins.vel.n,ins.vel.e,ins.vel.d,ctrl.roll_cmd,ctrl.roll,ctrl.alt_cmd,ctrl.alt,ctrl.speed_cmd,ctrl.speed,imu[0].ax,imu[0].ay,imu[0].az,imu[1].ax,imu[1].ay,imu[1].az,act.servo_elevator,act.throttle
```
<!-- /names-guide -->

The example recording made this way: **Help → Examples → what the app finds by itself** (or *Open the example
recording* in *Name your signals*) - `examples/automations/platform_run.csv`, written by
`tools/make_automations_example.py`: a 6-DOF truth and an INS of the same platform (the INS drifts), three commands
and their responses, the flight phase as a text column, an accelerometer in two copies (the second drifts away after
150 s) and two actuators (the throttle saturates in the climb).
