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
| **Command and response** - a plot per pair, the command dashed beside what it got; Checks' tracking metrics; the report's `[[tracking]]` | the same name with a command word before or after it (after `_` `-` `.` or in camel case), in the same file: commanded, reference, setpoint, command, desired, demand, target, des, dem, cmd, tgt, ref, set, sp; a group of commands (`cmd.`, `ref.`, `setpoint.`...) pairs with the one signal of that name in another group; ArduPilot's bare `D` in its own message | `ctrl.roll_cmd` / `ctrl.roll`, `DesRoll` / `Roll`, `alt.target` / `alt`, `cmd.pos_cmd` / `plant.pos`, `CTUN.DAlt` / `CTUN.Alt` |
| **Objects on the map** | a group with a latitude and a longitude (`lat`, `latitude` / `lon`, `lng`, `long`, `longitude`), with `alt` and `roll` / `pitch` / `yaw` (or a quaternion) when you have them; or north / east / down in metres with an origin - or `posx` / `posy` / `posz` (ECEF, ENU or NED by their values) | `uav.lat`, `uav.lon`, `uav.alt`, `uav.att.roll` |
| **Truth vs navigation errors** - both on a map and *Compare objects…* opened on them: position, velocity and attitude errors with their statistics; the report's `[[navigation]]` | two such groups of the same platform: one named as the truth (`truth`, `true`, `6dof`, `physics`, `phys`, `groundtruth`, `sim`, `model`, `plant`, `dyn`), one as the navigation system (`nav`, `navigation`, `ins`, `ekf`, `ahrs`, `est`, `kf`, `filter`, `fusion`). Same platform: the same name once those words are taken out (`uav1.truth` / `uav1.nav`), or one truth in the file. Add `vel.n` / `vel.e` / `vel.d` and `att.roll` / `pitch` / `yaw` to both for velocity and attitude errors | `6dof.lat` / `ins.lat`, `physics.lat` / `nav.lat` |
| **Angles from a quaternion** - roll / pitch / yaw worked out as formulas you can edit | a group with the four parts of a quaternion (`qw` / `q0` / `q[0]` / `q_w` …) and no roll / pitch / yaw of its own | `ahrs.qw`, `ahrs.qx`, `ahrs.qy`, `ahrs.qz` |
| **Modes as bands** over the time plots | a column of text values (or a signal whose values have names) | `mode` = TAKEOFF, CLIMB, CRUISE |
| **Sensors in several copies** - a plot per field with every copy, so the one that disagrees shows | the same fields under a group with a number: `[0]` / `[1]`, or `1` / `2` when most of the fields are the same | `imu[0].ax` / `imu[1].ax`, `baro1.alt` / `baro2.alt` |
| **Actuators and saturation** | `u`, `effort`, `actuator`, `motor`, `servo`, `valve`, `throttle`, `pwm`, `duty`, `torque`, `output` | `act.servo_elevator`, `act.throttle` |
| **Byte columns → messages** | columns `byte_0` … `byte_N` (one message per row) | `byte_0`, `byte_1`, … |
| **Many runs as an envelope** | three or more open files with the same signal names | `run_001.csv`, `run_002.csv`, `run_003.csv` |

A recording made with the end-to-end names, every stage of the chain and a fault planted in each (beside it, its
model's parameters file `mission_run.model.json`): **Help → Examples → guidance, control and navigation - end to end**
(`examples/gnc_end_to_end/mission_run.csv`).

![The end-to-end example: the Control tab with roll, altitude and speed against their commands, the stretches where a loop did not follow shaded, and the Events the app wrote by itself](images/61_gnc_end_to_end.png)

**The model's data without starting from an empty page.** *Checks ▸ Files kept beside the recording ▸ Model data ▸ Make one to fill in* writes
`<recording>.model.json` with every name of the template below. The numbers the recording itself carries (`aero.*`, `inertia.*`, `mass`…) are filled in; the
others are `null`, and are not judged until you write them. *Use a file…* puts a `.json`, `.csv` or `.m` of yours beside the recording.

**What the navigation is compared with**, in this order: the truth; else the more precise of the receivers - by its name (`rtk`, `ppk`, `ppp`,
`dgps`, `novatel`, `septentrio`), by the accuracy both recorded (`hacc`, `eph`), or by a noise three times smaller; else the vehicle's own
GNSS (`gps`, `gnss`...), which is said not to be the truth: its delay is taken out, and only a gap beyond what is usual between the two is
said; else nothing, and the app says that the error was not checked. The line over the map and the report say which it was. Another one is
chosen in the list beside that line, and kept in the recording's names file (`"reference": "gps"`). **Several solutions of one vehicle**
(`ekf1` / `ekf2` / `ins`, `nav_a` / `nav_b`, `ekf[0]` / `ekf[1]`) are each compared; with no reference and three or more, the one that left
the others is named.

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
- `gdn.*` - guidance: its loops, each command beside its response (`gdn.acc_y_cmd` / `gdn.acc_y`, `gdn.alt_cmd` / `gdn.alt`, `gdn.speed_cmd` / `gdn.speed`, `gdn.course_cmd` / `gdn.course`), the speed weight `gdn.spd_weight`, the waypoint and the distance to it; `wp.*` / `target.*` the points it flies to
- `ctrl.*` - control: attitude and rate loops, each command beside its response (`ctrl.roll_cmd` / `ctrl.roll`, `ctrl.p_cmd` / `ctrl.p`)
- `act.*` - actuators: each servo's command beside its feedback (`act.aileron_l_cmd` / `act.aileron_l`), motors, throttle (their saturation and rate limit show); `mix.*` - the mixer's inputs (roll, pitch, yaw, thrust)
- `nav.*` (or `ins.*`, `ekf.*`) - the navigation solution: lat / lon / alt, `vel.n` / `vel.e` / `vel.d`, `att.roll` / `pitch` / `yaw` (or a quaternion)
- `6dof.*` (or `truth.*`, `sim.*`) - in a simulation, the truth with the same fields: the navigation error is measured against it
- `imu.*` - the IMU in the body: `acc_x` / `acc_y` / `acc_z` (m/s²) and `gyro_x` / `gyro_y` / `gyro_z` (rad/s): the navigation is checked against it

Its header (Help ▸ Name your signals ▸ *An end-to-end recording* ▸ *Make this recording* builds one to try):

```
time,mode,gdn.wp,gdn.dist_wp,gdn.course_cmd,gdn.course,wp.lat,wp.lon,target.lat,target.lon,target.alt,6dof.lat,6dof.lon,6dof.alt,6dof.att.roll,6dof.att.pitch,6dof.att.yaw,6dof.vel.n,6dof.vel.e,6dof.vel.d,ins.lat,ins.lon,ins.alt,ins.att.roll,ins.att.pitch,ins.att.yaw,ins.vel.n,ins.vel.e,ins.vel.d,imu.acc_x,imu.acc_y,imu.acc_z,imu.gyro_x,imu.gyro_y,imu.gyro_z,6dof.alpha,6dof.beta,6dof.nz,6dof.p,6dof.q,6dof.r,6dof.mass,6dof.thrust,6dof.Ixx,6dof.Iyy,6dof.Izz,6dof.cg_x,gps.lat,gps.lon,gps.alt,baro.alt,mag.heading,airspeed.ias,gdn.acc_y_cmd,gdn.acc_y,gdn.alt_cmd,gdn.alt,gdn.speed_cmd,gdn.speed,gdn.spd_weight,ctrl.roll_cmd,ctrl.roll,ctrl.pitch_cmd,ctrl.pitch,ctrl.p_cmd,ctrl.p,ctrl.q_cmd,ctrl.q,act.aileron_l_cmd,act.aileron_l,act.aileron_r_cmd,act.aileron_r,act.vtail_l_cmd,act.vtail_l,act.vtail_r_cmd,act.vtail_r,mix.roll,mix.pitch,mix.yaw,mix.thrust,act.motor
```

## What to record at each stage, and what the app checks

Each stage is checked on its own, on every sample. The file's *End to end* find opens a tab per stage; the Report's ready *End to end* writes a section per stage and a final table - which part has errors or limitations. A loop that is not in control in a mode (another channel flies it, or the speed weight hands it to another loop) is not counted there. Help ▸ Examples ▸ *guidance, control and navigation - end to end* has every stage, with a fault planted in each.

| Stage | Record | The app checks |
|---|---|---|
| 6-DOF on its own | `6dof.lat / lon / alt`, `6dof.att.*`, `6dof.vel.*`; also `alpha`, `beta`, `nz`, `p / q / r`, and the mass properties over time: `mass`, `thrust` (N), `Ixx` / `Iyy` / `Izz` (kg·m²), `cg_x` (m) | no missing values, time gaps or jumps; roll, pitch, alpha, beta, load factor, body rates and speed inside sane bounds (Settings ▸ Events found by themselves); not below where it started; no energy gained with the throttle at idle; the mass never growing; thrust never negative, the inertia physical at every moment, the CG inside the model's limits; its position agreeing with its velocity; a recording that ends in the air (a crash, a power loss) continued to the ground ballistically - where and when it lands |
| Model data | a parameters file beside the recording: `<name>.model.json` (or `.csv` name,value rows, or `.m`) - the template below | mass and moments of inertia > 0, each moment at most the sum of the other two, Ixz small; CLα 2…7 /rad, CD0 > 0, Cmα < 0, Cmq < 0, Clp < 0, Cnr < 0, Cnβ > 0, Clβ < 0; the static margin; the CG between its limits and ahead of the neutral point; thrust rising with throttle, falling with speed - each sound, doubtful or wrong, with the rule |
| Sensors | `gps.*`, `baro.alt`, `mag.heading`, `airspeed.ias`, `radalt.agl`, `imu.acc_* / gyro_*` | each against the truth: bias, noise, delay, rate and gaps |
| Navigation | `ins.*` / `ekf.*` / `nav.*` (one or several solutions) | each against the truth (position, velocity, attitude), against the other solutions, against itself and its IMU (position ↔ velocity ↔ accelerometers, attitude ↔ gyros), and against the IMU integrated to a track with the GPS |
| Guidance | `gdn.acc_y_cmd / gdn.acc_y`, `gdn.alt_cmd / gdn.alt`, `gdn.speed_cmd / gdn.speed`, `gdn.course_cmd / gdn.course`, `gdn.spd_weight`; `wp.lat / lon`, `target.lat / lon / alt` | each loop by its kind (acceleration per axis, altitude, climb, speed, course, path): how it follows, delay, overshoot, a response at its own rate limit; who holds height and who speed in each mode (the speed weight); the path: each waypoint's passing distance, the cross-track error between waypoints, the miss distance to the target |
| Control | `ctrl.roll_cmd / ctrl.roll`, `ctrl.p_cmd / ctrl.p` … | attitude and rate loops: the same, per mode |
| Actuators (servos) | `act.<surface>_cmd / act.<surface>` | command against feedback: delay, rate limit, saturation |
| Mixer | `mix.roll / pitch / yaw / thrust` and the outputs `act.*` | the mixing matrix fitted from the data, its type (quad X / +, hexa, octo, V-tail, elevon, conventional), each output's fit (R²) and saturation |
| Mission | a site file beside the recording: `<name>.site.json` or one `site.json` for the folder (structures, points to inspect, the sensor, the limits); the camera: `gimbal.pitch`, `gimbal.yaw`, `cam.shutter` | the points to inspect really seen (range, field of view, the surface's front, nothing in between, a photograph), the nearest to each body, and what the vehicle believes it covered against what it did |

The model's parameters file (the template - per radian, metres, kg, kg·m²):

```json
{
  "mass": 13.5,
  "inertia": {
    "Ixx": 1.25,
    "Iyy": 1.65,
    "Izz": 2.7,
    "Ixz": 0.06
  },
  "cg": {
    "x": 0.42,
    "y": 0,
    "z": 0.02,
    "x_min": 0.38,
    "x_max": 0.46,
    "x_np": 0.48
  },
  "aero": {
    "S": 0.95,
    "b": 3.1,
    "c": 0.31,
    "CL0": 0.28,
    "CLa": 5.1,
    "CD0": 0.032,
    "k": 0.045,
    "Cma": -0.95,
    "Cmq": -12.5,
    "Clp": -0.46,
    "Cnr": -0.11,
    "Cnb": 0.075,
    "Clb": -0.055,
    "CYb": -0.32
  },
  "thrust": {
    "speed": [
      0,
      10,
      20,
      30
    ],
    "throttle": [
      0,
      0.5,
      1
    ],
    "table": [
      [
        0,
        18,
        42
      ],
      [
        0,
        14,
        36
      ],
      [
        0,
        10,
        29
      ],
      [
        0,
        6,
        22
      ]
    ]
  }
}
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

- **Truth / simulation**: `phys`, `phy`, `physics`, `6dof`, `sixdof`, `six_dof`, `groundtruth`, `ground_truth`, `gt`, `truth`, `true`, `reference`, `sim`, `model`, `plant`, `dyn`
- **Navigation solution**: `nav`, `navigation`, `ins`, `ekf`, `ahrs`, `est`, `kf`, `filter`, `fusion`
- **Receiver**: `gps`, `gnss`, `gns`, `rtk`, `rcv`, `rx`, `pvt`, `ublox`, `novatel`, `septentrio`, `ppk`, `dgps`

### Units

In brackets at the end (`alt [m]`, `roll (deg)`) or as the last word: `deg`, `degs`, `degrees`, `rad`, `rads`, `radians`, `m`, `ft`, `meters`, `metres`, `feet`, `cm`, `mm`, `km`. A position in metres written in cm, mm, km or ft is not added without a conversion.

### Command and response

The same name with a command word before or after it - after `_` `-` `.` or in camel case - in the same file: `commanded`, `reference`, `setpoint`, `command`, `desired`, `demand`, `target`, `des`, `dem`, `cmd`, `tgt`, `ref`, `set`, `sp`. For example `roll_cmd` / `roll`, `cmd.roll` / `roll`, `DesRoll` / `Roll`, `RollCmd` / `Roll`, `alt.target` / `alt`. A group of commands (`cmd.`, `ref.`, `setpoint.`, `desired.`...) pairs across groups with the one signal named as its stem - `cmd.pos_cmd` / `plant.pos` (Simulink's buses) - never when two signals have that name; ArduPilot's bare `D` pairs in its own message: `CTUN.DAlt` / `CTUN.Alt`, `CTUN.DCRt` / `CTUN.CRt`. Each pair is a plot (the command dashed); where the response does not follow, an event.

### Names written another way

A name that says nothing as it is written is read in plain words, for the objects, the pairs and the stages alike: camel case is cut into words (`truthLat`, `insVelN`, `guidanceHeadingCmdDeg` / `guidanceHeadingDeg`); a response may say so (`actual`, `response`, `resp`, `measured`, `meas`, `feedback`, `fb`, `out`): `motor1_cmd` / `motor1_out`, `Position_Command` / `Position_Response`; words of other languages: `rollwinkel` roll, `nickwinkel` pitch, `gierwinkel` yaw, `rollrate` rollrate, `nickrate` pitchrate, `gierrate` yawrate, `querruder` aileron, `hoehenruder` elevator, `höhenruder` elevator, `seitenruder` rudder, `hoehe` alt, `höhe` alt, `geschwindigkeit` speed, `breitengrad` lat, `laengengrad` lon, `längengrad` lon, `kurs` course, `schub` thrust, `drehzahl` rpm, `beschleunigung` acc, `soll` setpoint, `sollwert` setpoint, `ist` actual, `istwert` actual, `wahrheit` truth, `regelung` ctrl, `ziel` target, `wegpunkt` waypoint, `roulis` roll, `tangage` pitch, `lacet` yaw, `vitesse` speed, `consigne` setpoint, `mesure` measured, `poussee` thrust, `poussée` thrust, `verite` truth, `vérité` truth, `alabeo` roll, `cabeceo` pitch, `guinada` yaw, `guiñada` yaw, `altura` alt, `velocidad` speed, `rumbo` course, `consigna` setpoint, `latitud` lat, `longitud` lon, `aleron` aileron, `alerón` aileron, `empuje` thrust, `verdad` truth, `קו_רוחב` lat, `קו_אורך` lon, `גובה` alt, `גלגול` roll, `עלרוד` pitch, `סבסוב` yaw, `כיוון` heading, `קצב_גלגול` rollrate, `קצב_עלרוד` pitchrate, `קצב_סבסוב` yawrate, `מהירות` speed, `תאוצה` acc, `פקודה` cmd, `רצוי` setpoint, `תגובה` response, `נמדד` measured, `אמת` truth, `ניווט` nav, `בקרה` ctrl, `הנחיה` guidance, `הגאים` servo, `מפעילים` actuators, `מאזנות` aileron, `הגה_גובה` elevator, `הגה_כיוון` rudder, `מצערת` throttle, `דחף` thrust, `מנוע` motor, `נקודת_ציון` waypoint, `מטרה` target, `מודל` model, `צפון` north, `מזרח` east. A source sent in several frames (`phys`, `phys_1`, `phys_2` of a CAN file) is one source when no field is in two of them. The names on the screen stay as you wrote them.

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

The example recording made this way: *Open the example
recording* in *Name your signals* (it was the menu entry *what the app finds by itself*; its abilities are in *Help → Examples → guidance, control and navigation - end to end*) - `examples/automations/platform_run.csv`, written by
`tools/make_automations_example.py`: a 6-DOF truth and an INS of the same platform (the INS drifts), three commands
and their responses, the flight phase as a text column, an accelerometer in two copies (the second drifts away after
150 s) and two actuators (the throttle saturates in the climb).
