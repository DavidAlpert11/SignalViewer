---
description: "A CAN bus with its DBC: a car's candump log decoded by the .dbc beside it - named signals with units, value tables, a multiplexed message, Motorola byte order - a wheel-speed sensor that drops out found by the requirements, and what it cost."
---

# A CAN bus with its DBC

**Help → Examples → Bytes, messages and buses → a CAN bus with its DBC** opens a generic electric car's vehicle bus,
recorded with `candump -l` on a 2.7-minute drive, decoded by the database beside it - on four prepared tabs and a
written report. A guide line under the tabs leads to the checks, the fault and the report. Everything is made by code
(`tools/make_can_bus.py`, plain Python - no CAN library) and works offline. The format support:
[CAN log viewer with DBC](../can-log-viewer.md).

## What is in the folder (`examples/can_bus/`)

| File | What it is |
|---|---|
| `vehicle.log` | the bus as candump writes it: `(1796803200.000855) can0 0C8#0000000000000000` - one frame per line |
| `vehicle.dbc` | the database the reader finds beside the log (a `.dbc` in the same folder, or in your readers folder) |
| `vehicle.checks.json` | the vehicle's requirements - found beside the log by Checks, `[[requirements]]` and `signalviewer-cli check` |
| `vehicle.template.json` / `.he.json`, `vehicle_report.md` / `.he.md` | the layout (en / he) and its report text (also for `signalviewer-cli report --doc`) |

The messages, each at its own rate:

| Id | Message | Rate | Signals | What it shows of the DBC |
|---|---|---|---|---|
| 0x0C8 | `WheelSpeeds` | 50 Hz | `fl`, `fr`, `rl`, `rr` [km/h] | factor 0.01 |
| 0x0D0 | `Motor` | 50 Hz | `speed` [rpm], `torque`, `torque_cmd` [Nm] | signed values; a command beside its response |
| 0x110 | `Drive` | 10 Hz | `mode`, `gear`, `accel_pedal` [%], `vehicle_speed` [km/h] | value tables: ECO / NORMAL / SPORT, P / R / N / D |
| 0x120 | `Brake` | 50 Hz | `pressure` [bar], `pedal` [%], `abs_state`, `wss_fault` | value tables: READY / ACTIVE / DISABLED, OK / FL / FR / RL / RR |
| 0x130 | `Steering` | 25 Hz | `angle` [deg], `rate` [deg/s] | Motorola (big-endian) byte order, signed |
| 0x2F0 | `Battery` | 10 Hz | `voltage` [V], `current` [A], `soc` [%], `temp` [degC] | offset -40 |
| 0x310 | `Thermal` | 4 Hz | page 0: `motor_temp`, `inverter_temp`; page 1: `coolant_temp`, `cabin_temp` | a multiplexed message |
| 0x400 | `GPS` | 5 Hz | `lat`, `lon` [deg], `alt` [m] | 28-bit signed fields; the group the map finds by its name |

A diagnostic tester's request and reply (0x7DF / 0x7E8) are in no database: they are counted, not decoded.

## What it shows: the answer planted in the data

- **The sensor** - at 95.0 s, at 85 km/h with no one braking, the front-left wheel speed reads 0 for 1.0 s while the
  other wheels go on.
- **The ABS** - it latches the sensor fault (`Brake.wss_fault` = FL) at 95.12 s and switches itself off
  (`Brake.abs_state` = DISABLED) for the rest of the drive.
- **The price** - in the hard stop at 125 s (from 70 km/h, 76 bar) the front-right wheel locks for about 0.6 s.
- **The bus** - the battery controller's message is missing for 1.5 s at 142 s (it restarted); the data quality of
  `[[overview]]` finds the gap by itself.
- Requirements that pass: the rear wheels agree, the motor follows its command within 25 Nm, the car stands still in
  **P** and keeps to 52 km/h in **ECO** (conditions named by the DBC's value tables), the battery's current and
  temperature, the motor's temperature.

## The tabs

1. **The drive** - the GPS track on the map coloured by the vehicle's speed, the motor's torque against its command,
   the four wheel speeds, the battery's voltage and current; the gear and the drive mode as lanes.
2. **Wheels and brakes** - the wheel speeds (the dropout at 95 s, the lock at 125 s), the brake pressure and pedal, the
   steering angle; the ABS state and the sensor fault as lanes.
3. **Powertrain** - torque and command, motor speed, accelerator pedal, battery current.
4. **Battery and temperatures** - voltage and current, state of charge, the multiplexed temperatures and the battery's.

## The guide's steps

1. **Check the vehicle** - Checks opens on `vehicle.checks.json`: two requirements fail, both at 95 s.
2. **Show the fault** - the *Wheels and brakes* tab zoomed to 90 - 130 s with the cursors around the fault: the front-left
   wheel at 0, the ABS turning DISABLED - and, in the hard stop at 125 s, the front-right wheel locking for 0.6 s.
3. **Open the report** - the messages and their rates, the requirements, the fault and its price, the motor against its
   command (`[[tracking]]`), the states, the moments and the battery's silence.

## Try it on your own data

Put your `.dbc` beside the log (candump `.log`, Vector `.asc` or a CAN `.csv` with time, id and data) - or in your
readers folder for every log - and open the log: every frame becomes a named signal with its unit, value tables become
states (lanes, conditions, `during` in a checks file), frames of unknown ids are counted. A `<name>.checks.json`
beside the log judges every drive the same way.
