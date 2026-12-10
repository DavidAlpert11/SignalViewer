# A vehicle's CAN bus, decoded with its DBC

**The question:** what does the vehicle bus say about this drive - is anything wrong?

**The answer:** one fault: the front-left wheel-speed sensor dropped out at 95 s and the ABS stayed off for the rest of the drive - check its connector, wire and tone ring. The motor, the battery, the gear and the speed limit are fine; the battery controller restarted once.

## What was recorded

A generic electric car's vehicle bus, recorded with `candump -l` on a {{ duration({WheelSpeeds.fl [km/h]}) / 60 :.1f }}-minute drive (`vehicle.log`). The database beside it (`vehicle.dbc`) turned every frame into named signals with units: eight messages from six modules, each at its own rate - wheel speeds, the motor, the brakes and the ABS, the steering (Motorola byte order), the drive selector, the battery, the temperatures (a multiplexed message: two pages on one id) and the GPS. The diagnostic tester's frames (0x7DF / 0x7E8) are in no database: they are counted, not decoded. The vehicle's requirements are in `vehicle.checks.json` beside the log.

| | |
|---|---|
| Wheel speeds (50 Hz) | {{ samples({WheelSpeeds.fl [km/h]}) :,.0f }} frames |
| Motor (50 Hz) | {{ samples({Motor.torque [Nm]}) :,.0f }} frames |
| Steering (25 Hz) | {{ samples({Steering.angle [deg]}) :,.0f }} frames |
| Battery (10 Hz) | {{ samples({Battery.voltage [V]}) :,.0f }} frames |
| Thermal, page 0 / page 1 | {{ samples({Thermal.motor_temp [degC]}) :,.0f }} / {{ samples({Thermal.coolant_temp [degC]}) :,.0f }} frames |

[[summary]]

## The drive

[[trajectory]]

Top speed {{ max({Drive.vehicle_speed [km/h]}) :.0f }} km/h; the motor peaked at {{ max({Motor.speed [rpm]}) :,.0f }} rpm and {{ max({Motor.torque [Nm]}) :.0f }} Nm, the battery gave up to {{ max({Battery.current [A]}) :.0f }} A and took back {{ -min({Battery.current [A]}) :.0f }} A braking. The state of charge went from {{ first({Battery.soc [%]}) :.1f }} % to {{ final({Battery.soc [%]}) :.1f }} %.

The gear, the drive mode and the ABS as time lines (their names come from the DBC's value tables):

[[states]]

Every moment worth a look - the changes of state, the highest and farthest, the largest error of a command:

[[moments]]

## The requirements

[[requirements]]

## What happened at 95 s

- **The sensor.** At 95.0 s, at 85 km/h with no one braking, the front-left wheel speed fell to 0 for a second while the other three wheels went on - a wheel cannot stop that fast: its sensor (or its wire) dropped out.
- **The ABS.** It saw the implausible wheel, latched a sensor fault (`wss_fault` = FL) at 95.1 s and switched itself off (`abs_state` = DISABLED) - for the rest of the drive, as it should.
- **The price.** In the hard stop at 125 s (from 70 km/h, {{ max({Brake.pressure [bar]}) :.0f }} bar) the front-right wheel locked for about 0.6 s - an ABS would have released it. The same requirement that caught the sensor catches the lock.

[[plot WheelSpeeds.fl, WheelSpeeds.fr, WheelSpeeds.rl, WheelSpeeds.rr | 93..98]]

[[plot WheelSpeeds.fl, WheelSpeeds.fr, WheelSpeeds.rl, WheelSpeeds.rr | 123..130]]

## The motor and its command

[[tracking]]

## The bus itself

The battery controller's message (0x2F0, 10 Hz) is missing for 1.5 s at 142 s - it restarted. The other messages went on; a gap of one message is what a bus log shows of a module's reset.

[[plot Battery.voltage, Battery.current | 138..148]]

The app finds the gap by itself - the recording's data quality:

[[overview | plots 0]]

## Conclusions

- The front-left wheel-speed sensor needs a look (the connector, the wire, the tone ring): it dropped out once, and the ABS was off for the rest of the drive because of it.
- The motor follows its torque command, the battery stays within its current and temperature, the car stands still in P and keeps to ECO's speed.
- The battery controller restarted once: worth a look in its own log.
