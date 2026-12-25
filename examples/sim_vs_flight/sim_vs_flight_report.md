# A model against its flight

**The question:** does the simulation model fly like the vehicle?

**The answer:** in pitch, yes; in roll, no - the vehicle is less damped (about 0.5 against the model's 0.8, so the roll angle and rate fail their tolerances) and answers about 25 ms later. Raise the model's roll damping, add the lag, and run the same check again.

## The test and the question

The same attitude test was flown twice: in the simulation (a Simulink run, `sim_attitude_doublets.mat`, 100 Hz from 0 s) and on the vehicle (an ArduPilot log, `flight_attitude_doublets.bin`, 50 Hz, time counted from boot). In ALT_HOLD the pilot flies roll doublets of 10, 15 and 20 degrees and then pitch doublets; both sides follow the same commands. Question: does the model predict the vehicle - within the tolerances in `tolerances.json` (3 degrees on the angles, 30 degrees per second on the rates)?

## Two clocks

The simulation's time starts at 0 s; the flight's counts from boot, and the test began 104.37 s after it. Plotted together the doublets sit apart. Aligning the two on the **command** (`ATT.DesRoll`) - not on a response, which carries the vehicle's own delay, one of the things to measure - brings them together at a shift of -104.37 s. The verdict below aligns the two on that command by itself (`alignOn` in `tolerances.json`) and judges each signal against the tolerance declared for it beforehand. The differences after it are made on the clock you have set - align first (before that the two files share no time).

## The model against its tolerances

[[fidelity]]

## Where the model and the flight differ

[[differences]]

## What was found

Aligned, the files differ most in the roll doublets: the central region of the change is 27 to 36 s, the 20 degree doublet. The yaw stands slightly apart from the start (it was not commanded); of the test's own signals the roll leaves its noise first, at the first doublet (5 s).

- **Roll is less damped in flight.** The simulation's roll follows the doublets and settles; the vehicle overshoots each one by about 15 % and rings once (the 20 degree doublet reaches about 24 degrees). The model assumes a damping ratio of 0.8; the vehicle behaves like 0.5. The roll angle and the roll rate **fail** their tolerances.
- **Pitch is as the model.** Natural frequency 7 rad/s, damping 0.8 in both: the pitch angle and rate **pass**.
- **The vehicle answers about 25 ms later** than the model - the ESC and motor lag the model leaves out.
- **A motor vibration at 82 Hz** on the IMU that the model has no source for: look at the vertical acceleration (the last tab) or its spectrum.

[[plot ATT.Roll]]

[[plot ATT.Pitch]]

## What to do next

Raise the model's roll damping to about 0.5 (or lower the roll gains in the vehicle), add the 25 ms lag, and run the same check again: `signalviewer-cli compare sim_attitude_doublets.mat flight_attitude_doublets.bin --align auto --align-on ATT.DesRoll --tolerances tolerances.json` gives the pass / fail for a pipeline.
