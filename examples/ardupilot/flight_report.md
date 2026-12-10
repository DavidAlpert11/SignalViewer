# A flight log, start to finish

**The question:** was the flight sound, and is there anything to fix before the next one?

**The answer:** sound - the modes, the altitude and the attitude followed their commands; inspect the propellers before the next flight: one vibration burst mid-mission (137 - 143 s) is the only thing the check marks.

[[summary]]

## The flight

A 4-minute quad-copter flight from a field by the Sea of Galilee: a hand take-off in STABILIZE, ALT_HOLD, LOITER, an AUTO mission of five waypoints at 40 m in a 3 m/s westerly, then RTL and LAND. The recording is in the real ArduPilot DataFlash format (`copter_flight.bin`, generated for this example); everything below was written by the app from it, with no setting made.

The copter climbed to {{ max({CTUN.Alt [m]}) :.1f }} m and flew as fast as {{ max({GPS[0].Spd [m/s]}) :.1f }} m/s. The battery went from {{ max({BAT[0].Volt [V]}) :.1f }} V to {{ min({BAT[0].Volt [V]}) :.1f }} V and {{ final({BAT[0].CurrTot [Ah]}) :.2f }} Ah were used.

[[trajectory]]

## The flight modes

[[states]]

## Altitude against what was commanded

The altitude followed its command to {{ rms({CTUN.Alt [m]} - {CTUN.DAlt [m]}) :.2f }} m RMS (at most {{ absmax({CTUN.Alt [m]} - {CTUN.DAlt [m]}) :.2f }} m): the two lines lie on each other. The inner rate loop is where the effort shows - the command twitches at every turn and the copter follows it.

[[plot CTUN.DAlt, CTUN.Alt]]

[[plot RATE.RDes, RATE.R]]

## Attitude against its command

The app paired each command with its response by their names (`DesRoll` with `Roll`, and so on) and measured how well the copter followed: the error, the delay, the overshoot after each step.

[[tracking ATT]]

## Health

The app's own check of a flight log, as in the Checks panel: vibration, accelerometer clipping, GPS, battery, EKF, motors, board power and the log's own messages.

[[health]]

One thing to look at: the vibration. In the middle of the AUTO mission, at 137 - 143 s, the vibration rises to {{ max({VIBE[0].VibeZ [m/s/s]}) :.1f }} m/s/s (its limit for a healthy copter is 30), the accelerometer clips {{ max({VIBE[0].Clip}) :.0f }} times and the log says *Vibration compensation ON*. The attitude and the rates twitch with it - the signature of a loose or damaged propeller.

[[plot VIBE[0].VibeX [m/s/s], VIBE[0].VibeY [m/s/s], VIBE[0].VibeZ [m/s/s] | 120..160]]

[[plot ATT.Roll, ATT.DesRoll | 120..160]]

## Conclusion

- The flight itself was sound: the modes changed as planned, the altitude and the attitude followed their commands, the GPS held its 3D fix and the battery ended at {{ final({BAT[0].Volt [V]}) :.1f }} V.
- **Before the next flight:** inspect the propellers - the one vibration burst, mid-leg, is the only thing the check marks.
- Open the same layout on any ArduPilot log: *Templates* applies it, *Report* writes this text again from the new flight.
