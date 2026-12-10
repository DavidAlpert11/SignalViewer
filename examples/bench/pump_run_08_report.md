# Pump bench run 08: does it meet its requirements?

**The answer:** no - the flow dropped below 115 l/min and the motor passed 85 °C, both late in the hold; the speed, the pressure and the vibration stay inside their limits. Inspect the impeller and the inlet, then repeat run 08.

[[summary]]

## The verdict

The pump ran its schedule - idle, a ramp to 2900 rpm, a steady hold, stop - and the run is judged against the five requirements of `pump_run_08.checks.json` (the same file `signalviewer-cli check` reads in CI):

[[requirements]]

## What changed during the hold

Two requirements fail, and they fail for one reason. From about 330 s the pump wears: its flow falls, it draws more current, it vibrates harder and it runs hotter. The speed does not move - it is held at the command - so the cause is in the pump, not in the drive.

| Steady hold | Early (100 - 300 s) | Late (520 - 560 s) |
|---|---|---|
| Flow [l/min] | {{ mean(Flow, 100, 300) :.1f }} | {{ mean(Flow, 520, 560) :.1f }} |
| Current [A] | {{ mean(Current, 100, 300) :.1f }} | {{ mean(Current, 520, 560) :.1f }} |
| Vibration [g] | {{ mean(Vibration, 100, 300) :.2f }} | {{ mean(Vibration, 520, 560) :.2f }} |
| Motor temperature [°C] | {{ mean(MotorTemp, 100, 300) :.1f }} | {{ mean(MotorTemp, 520, 560) :.1f }} |
| Hydraulic power [kW] (flow x pressure / 600) | {{ mean(Flow * Pressure / 600, 100, 300) :.2f }} | {{ mean(Flow * Pressure / 600, 520, 560) :.2f }} |
| Efficiency [%] (hydraulic / electrical power) | {{ mean(Flow * Pressure / 600 / (Voltage * Current / 1000) * 100, 100, 300) :.1f }} | {{ mean(Flow * Pressure / 600 / (Voltage * Current / 1000) * 100, 520, 560) :.1f }} |

The efficiency falls by {{ mean(Flow * Pressure / 600 / (Voltage * Current / 1000) * 100, 100, 300) - mean(Flow * Pressure / 600 / (Voltage * Current / 1000) * 100, 520, 560) :.1f }} points: the same electricity moves less water. (No signal of the recording holds it - the app works it out from four of them, with the formula in the table.)

[[plot Flow]]

[[plot Current]]

[[plot Vibration]]

[[plot MotorTemp]]

## The phases

[[states Phase]]

## What the app found by itself

[[moments]]

## Did the speed follow its command?

Yes - the app paired `RPM_cmd` with `RPM` by their names. The pump follows its command about 1.5 s late (the largest error is on the ramps); in the hold the speed is the command, so the drive is not the cause.

[[tracking]]

## The recording

[[overview | plots 2]]

## Conclusion

- **Fail:** the flow dropped below 115 l/min and the motor passed 85 °C, both late in the hold; the speed, the pressure (a 0.1 s water-hammer spike at 412 s, to {{ max(Pressure) :.1f }} bar - below its limit) and the vibration stay inside theirs.
- **Next:** inspect the impeller and the inlet before the next run; repeat run 08 with the same checks file to show the repair.
