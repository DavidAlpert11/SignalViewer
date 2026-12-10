# A simulation against its requirements

**The question:** do two simulations - a servo and a heated tank - meet the requirements files beside them?

**The answer:** each fails one: the servo its overshoot (raise `Kd` or rate-limit the command), the tank staying within 1 °C of the set point after the inflow returns (add feed-forward from the inflow); every other requirement holds.

## The question

Two simulation outputs, each judged by a requirements file that sits beside it (`servo_step.checks.json`, `process_plant.checks.json`) - the same files *Checks* and `signalviewer-cli check` read:

1. **A servo** logged by Simulink (a MATLAB `.mat`): the command, the position at 1 kHz and the motor current at 200 Hz. The command steps from 0 to 10 at 1 s and back down by 5 at 4 s. Required: rise in 0.6 s, overshoot at most 8 %, settle within 2 % in 1.5 s, steady-state error at most 0.05, current within the drive's 60 A.
2. **A heated tank** (an HDF5 file): temperature, heater power and inflow at 10 Hz, the controller's set point and output at 1 Hz. Required: reach the new set point in 6 minutes, stay within 1 °C of it, heater within 4 kW.

## The verdict

[[requirements]]

## What the servo does

The step is 0 to 10, so 8 % is 10.8. The position peaks at {{ max({plant.pos}) :.2f }}: that is {{ (max({plant.pos}) - 10) * 10 :.1f }} % of the step - over the limit, so the overshoot requirement fails while the rise time, the settling and the steady-state error all hold. The current peaks at {{ max({drive.current}) :.1f }} A: during the rise the controller asks for more than the drive's 60 A and the drive saturates there - the current requirement holds, with no margin.

[[plot cmd.pos_cmd, plant.pos]]

The step measures, as *Checks* reads them from the position on every sample (the first step, 0 to 10 at 1 s):

| Measure | Measured | Required | |
|---|---|---|---|
| Rise time, 10 to 90 % | 0.478 s | at most 0.6 s | ✔ |
| Overshoot | 10.78 % at 1.913 s | at most 8 % | ✖ |
| Settling within 2 % | 1.127 s | at most 1.5 s | ✔ |
| Steady-state error, last 0.5 s | 0.0001 | at most 0.05 | ✔ |

The step back down (10 to 5 at 4 s) rings the same way.

The likely cause is in the gains: `Kp = 90`, `Kd = 7.2` for a 1 kg mass - a damping ratio of about 0.49 where an overshoot of 8 % needs about 0.63. More `Kd` closes it; rerun the model and open the new `.mat` beside this one to see it.

## The same check on a second kind of file

The tank is read from an HDF5 file with its time axes in two groups (`plant/` at 10 Hz, `controller/` at 1 Hz); the same requirements machinery judges it. The set point goes from 55 to 65 °C at 600 s and the tank reaches it in about 352 s - inside the 6 minutes. Then the inflow rises from 1.0 to 1.8 l/s at 1500 s: the temperature sags to 57.8 °C at 1738 s - 7.2 °C under the set point - and, when the inflow returns to normal at 1800 s, overshoots to 67.9 °C and takes minutes to come back, so the requirement to stay within 1 °C of the set point fails - the loop is too slow to reject the disturbance.

[[plot plant/temperature_C, controller/setpoint_C]]

[[plot plant/inflow_lps]]

## What to do next

- Servo: raise `Kd`, or slow the command with a rate limit; the overshoot limit is the only failing requirement.
- Tank: add feed-forward from the inflow, or raise the controller's gain; the settling requirement already holds.
- Keep the checks files with the models - every new run is judged by the same requirements: `signalviewer-cli check run.mat` for a pipeline.
