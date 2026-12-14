# Homework: a second-order step

**The question:** does the system meet the assignment's requirements - in the simulation, and on the bench?

**The answer:** the model meets all four; the measured system overshoots about twice as much and settles too late. It is less damped than the model ($\zeta \approx 0.45$ against 0.6).

## 1. The task

The plant is modelled as a standard second-order system,

$$G(s) = \frac{\omega_n^2}{s^2 + 2\zeta\omega_n s + \omega_n^2}, \qquad \zeta = 0.6, \quad \omega_n = 5\ \mathrm{rad/s}$$

A unit step is applied at $t = 1$ s. The requirements (`checks.json`, beside the two files):

| Requirement | Limit |
|---|---|
| Overshoot | at most 10 % |
| Rise time, 10 to 90 % | at most 0.4 s |
| Settling time, within 2 % | at most 1.5 s |
| Steady-state error | at most 0.02 |

**Theory.** For this $\zeta$, $M_p = e^{-\pi\zeta/\sqrt{1-\zeta^2}} = 9.5\ \%$, $t_s \approx 4/(\zeta\omega_n) = 1.33$ s and $t_r \approx (1 - 0.42\zeta + 2.92\zeta^2)/\omega_n = 0.36$ s: the design meets every requirement on paper.

## 2. Method

- **Simulation:** `lsim` of $G(s)$ at 500 Hz, saved from MATLAB as `step_sim.mat` (`t`, `u`, `y`).
- **Measurement:** the same step on the bench, logged at 100 Hz to `step_measured.csv` (`time`, `u`, `y`).
- Both files opened in Signal Viewer; the step numbers read with the Inspector's *Step response*, the two files set side by side with *Compare*, and the requirements checked on every sample by *Checks* (the verdict below).

## 3. Results

[[requirements | table]]

[[plot u, y | 0..5]]

| Measure | Theory | Simulation | Measurement | Required |
|---|---|---|---|---|
| Overshoot | 9.5 % | 9.48 % | 20.2 % | at most 10 % |
| Rise time, 10 to 90 % | 0.36 s | 0.372 s | 0.31 s | at most 0.4 s |
| Settling time, 2 % | 1.33 s | 1.19 s | 1.73 s | at most 1.5 s |
| Steady-state error | 0 | 0.0000 | 0.005 | at most 0.02 |

Times are counted from the step. The peak: {{ max({step_measured.csv:y}) :.3f }} measured (at 0.74 s), {{ max({step_sim.mat:y}) :.3f }} simulated (at 0.79 s); over the last second the measurement holds {{ mean({step_measured.csv:y}, 4, 5) :.4f }}, the simulation {{ mean({step_sim.mat:y}, 4, 5) :.4f }}.

## 4. Discussion

- **The model is too well damped.** The damping ratio that gives the measured overshoot, $\zeta = -\ln M_p / \sqrt{\pi^2 + \ln^2 M_p}$, is about **0.45** - not the model's 0.6. Less damping means more overshoot and a longer ring-down: the two requirements that fail.
- **Rise time and steady-state error hold** in both. The measurement starts about 20 ms late (the bench's delay) and ends 0.5 % short of the command (a DC gain of 0.995) - well inside the 0.02 allowed.
- **The noise** (about 0.003, the sensor) does not change the verdict: the 2 % band is 0.02, about seven times the noise.

## 5. Conclusion

The design meets the requirements only on paper: on the bench the overshoot is about 20 % (limit 10 %) and the settling time 1.73 s (limit 1.5 s). Redesign for the measured damping (more derivative action, or a pre-filter on the command) and measure again: the same `checks.json` judges the new run.
