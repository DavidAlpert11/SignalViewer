# A GPS receiver under a bridge

**The question:** can the receiver's position be trusted under a bridge and just after it?

**The answer:** under it, yes - it said it had no fix (fix void, HDOP up) rather than guess; just after it, no - for a few seconds it reported a confident position 30 m off the road. Weigh the position by its HDOP and satellites, and distrust the first seconds after a fix returns.

## What was recorded

A car's GPS receiver on a {{ duration({GGA.sats}) / 60 :.1f }}-minute city drive: its NMEA output as it was logged (`city_drive.nmea` - position, altitude, speed, satellites, accuracy, at 5 Hz) and, for the minute around a bridge, the same receiver's serial port byte by byte (`city_drive_uart.csv`). Its requirements are in `city_drive.checks.json` beside it.

[[summary]]

## The drive

[[trajectory]]

| | |
|---|---|
| Top speed | {{ max({VTG.speed_kmh [km/h]}) :.0f }} km/h |
| Satellites in use | {{ max({GGA.sats}) :.0f }} at most, {{ min({GGA.sats}) :.0f }} at {{ tmin({GGA.sats}) :.1f }} s |
| HDOP | {{ min({GGA.hdop}) :.1f }} at best, {{ max({GGA.hdop}) :.1f }} at {{ tmax({GGA.hdop}) :.1f }} s |
| Altitude | {{ min({GGA.alt [m]}) :.0f }} - {{ max({GGA.alt [m]}) :.0f }} m |

## The requirements

[[requirements]]

## What happened under the bridge

- **Before it** (from about 64 s) the street narrows between buildings and the bridge's edge: the satellites in use fall from 12 to 7 and the HDOP climbs past 2.5. The receiver drops from a differential fix (quality 2) to a plain one (1).
- **Under it** (71 - 75 s) the sky is gone: no position at all - GGA's fields are empty, RMC says `V` (void), GSA says no fix.
- **After it** the receiver's first fixes use few satellites and the reflections off the bridge: the position jumps about 30 m off the road and the altitude about 15 m up, then both settle within about 7 s. The altitude's rate (a car does not climb 5 m/s) is the requirement that catches it.

[[plot GGA.sats, GGA.hdop | 55..95]]

[[plot GGA.alt | 55..95]]

The fix as a time line - `A` valid, `V` void:

[[states RMC.status]]

## The serial port

The same receiver's bytes for 50 - 110 s, as a logger on its serial port caught them. Decoded as messages they hold the same sentences - and one the NMEA reader skipped: `$PRCVS`, the maker's own status (the mean signal strength C/N0 in dB-Hz, a jamming indicator, the antenna). Its C/N0 falls under the bridge while the jamming indicator stays where it was: the sky was blocked, nobody jammed the receiver. One sentence was damaged on the wire (its checksum does not match). The capture: {{ samples({rx_byte}) :,.0f }} bytes in {{ duration({rx_byte}) :.0f }} s.

[[plot rx_byte | 70..72]]

[[messages rx_byte]]

## Conclusions

- The receiver did what receivers do under a bridge: it said so (fix void, HDOP up) rather than guess - except for the first few seconds after it, when it reported a confident position 30 m off the road.
- Anything that uses this position (a map, a navigation filter) should weigh it by its HDOP and the number of satellites, and distrust the first seconds after a fix comes back.
