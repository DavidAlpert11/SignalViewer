# Exterior ballistics: a model checked against a firing

**What you will learn:** how a point-mass model of a shell is checked - first as a program (the vacuum case, its energy), then as a prediction against a measured firing - and what the miss that remains says about the wind, the drag and the muzzle velocity.

**The answer:** the model is right as a program but incomplete as a prediction: without the wind it misses the measured range by {{ abs(final({radar.downrange [m]}) - final({model.downrange [m]})) :,.0f }} m; given the met message, by {{ abs(final({radar.downrange [m]}) - final({met.downrange [m]})) :,.0f }} m.

## What is checked, and how

A point-mass model of a shell's flight (`ballistic_model.py`, beside the recordings) is run four ways and compared:

1. **In vacuum** - the same integrator with no air: it must reproduce the analytic parabola to round-off.
2. **The model under test** - drag from a table of Cd against Mach, the standard atmosphere, no wind.
3. **The firing as measured** - a tracking radar's record of the real flight. (Here it is simulated: a head-and-cross wind of 15 m/s, a shell that drags 2 % more than the table, a muzzle velocity 4 m/s lower, the Earth's rotation, radar noise.)
4. **The model with the met message** - the model given the measured wind and the Earth's rotation.

The shell: 43.5 kg, calibre 155 mm, fired at 800 m/s and 45° elevation toward azimuth 285°, from sea level. A generic shell on a generic range - textbook numbers, not a real system.

### The model in words

- The shell is a point of mass $m$. Its acceleration is gravity, a drag force along its velocity relative to the air $\mathbf{w}$, and (optionally) the Coriolis term:

$$\dot{\mathbf{v}} = -\frac{\rho(h)\, S\, C_D(M)}{2m}\,|\mathbf{v}-\mathbf{w}|\,(\mathbf{v}-\mathbf{w}) + \mathbf{g} - 2\,\Omega \times \mathbf{v}, \qquad \dot{\mathbf{r}} = \mathbf{v}$$

- $\rho$ and the speed of sound $a$ come from the International Standard Atmosphere; $M = |\mathbf{v}-\mathbf{w}|\,/\,a(h)$; $S = \pi d^2/4$.
- $C_D(M)$ is a table: low and flat below Mach 0.8, a steep rise through the sound barrier, a slow fall above it.
- Integrated with fourth-order Runge-Kutta at 0.01 s; the last step is shortened so the flight ends exactly on the ground.

### Assumptions

- A flat Earth; constant gravity; wind constant with height.
- No lift, no yaw of repose, no spin drift; the body points along its velocity (its pitch is the flight-path angle).

## The trajectories on the map

[[trajectory]]

## Key numbers

| | Vacuum | Model | Measured (radar) | Model + met |
|---|---|---|---|---|
| Range [m] | {{ final({vacuum.downrange [m]}) :,.0f }} | {{ final({model.downrange [m]}) :,.0f }} | {{ final({radar.downrange [m]}) :,.0f }} | {{ final({met.downrange [m]}) :,.0f }} |
| Time of flight [s] | {{ duration({vacuum.speed [m/s]}) :.1f }} | {{ duration({model.speed [m/s]}) :.1f }} | {{ duration({radar.speed [m/s]}) :.1f }} | {{ duration({met.speed [m/s]}) :.1f }} |
| Apex [m] | {{ max({vacuum.alt [m]}) :,.0f }} | {{ max({model.alt [m]}) :,.0f }} | {{ max({radar.alt [m]}) :,.0f }} | {{ max({met.alt [m]}) :,.0f }} |
| Impact speed [m/s] | {{ final({vacuum.speed [m/s]}) :.0f }} | {{ final({model.speed [m/s]}) :.0f }} | {{ final({radar.speed [m/s]}) :.0f }} | {{ final({met.speed [m/s]}) :.0f }} |
| Impact angle [°] | {{ -final({vacuum.att.pitch [deg]}) :.1f }} | {{ -final({model.att.pitch [deg]}) :.1f }} | {{ -final({radar.att.pitch [deg]}) :.1f }} | {{ -final({met.att.pitch [deg]}) :.1f }} |
| Drift, right + [m] | {{ final({vacuum.crossrange [m]}) :.0f }} | {{ final({model.crossrange [m]}) :.0f }} | {{ final({radar.crossrange [m]}) :.0f }} | {{ final({met.crossrange [m]}) :.0f }} |

The air takes away about two thirds of the vacuum range: the model lands at {{ final({model.downrange [m]}) / final({vacuum.downrange [m]}) * 100 :.0f }} % of it, and arrives at {{ final({model.speed [m/s]}) :.0f }} m/s instead of 800 m/s.

[[plot xy model.downrange, model.alt]]

## How the flight unfolds

The speed falls fast while the shell is supersonic and the air is dense. It crosses the sound barrier on the way up - $C_D$ peaks there, near Mach 1.05 - flies over the apex subsonic in thin air, and gains speed again on the way down, back toward Mach 1.

[[plot model.speed, radar.speed]]

[[plot model.mach]]

[[plot model.cd]]

[[plot model.drag]]

## The model against the measurement

| | Model | Model + met |
|---|---|---|
| Miss in range: radar − model [m] | {{ final({radar.downrange [m]}) - final({model.downrange [m]}) :+,.0f }} | {{ final({radar.downrange [m]}) - final({met.downrange [m]}) :+,.0f }} |
| Miss in drift: radar − model [m] | {{ final({radar.crossrange [m]}) - final({model.crossrange [m]}) :+,.0f }} | {{ final({radar.crossrange [m]}) - final({met.crossrange [m]}) :+,.0f }} |
| Time of flight: radar − model [s] | {{ duration({radar.speed [m/s]}) - duration({model.speed [m/s]}) :+.2f }} | {{ duration({radar.speed [m/s]}) - duration({met.speed [m/s]}) :+.2f }} |

Why the model misses:

- **The wind.** The model flew in still air; the firing had a 15 m/s wind from 250° - a head wind that shortens the range and a cross wind that pushes the shell to the right. Given the measured wind (the met message), the model closes most of the gap in range and nearly all of it in drift.
- **The drag and the muzzle velocity.** What is left after the met correction is the shell itself: it drags 2 % more than the table and left the muzzle 4 m/s slower. Both shorten the range; the met message cannot see them - a calibration firing can.
- **The Earth's rotation.** Coriolis moves the impact by a few tens of metres at this range - small, but not zero.

The gap along the flight (the radar minus each model at the same time of flight):

[[plot miss.downrange, miss.crossrange, miss.alt]]

[[plot miss_met.downrange, miss_met.crossrange, miss_met.alt]]

## The model's own checks

- **Against the analytic parabola.** In vacuum the range is $R = v_0^2 \sin 2\theta\,/\,g$ = {{ first({check.range_analytic [m]}) :,.2f }} m; the model's is {{ final({vacuum.downrange [m]}) :,.2f }} m (a difference of {{ first({check.range_error [m]}) :.1e }} m). Along the whole flight the largest difference is {{ absmax({check.d_downrange [m]}) :.1e }} m in range and {{ absmax({check.d_alt [m]}) :.1e }} m in height.
- **The energy balance.** The specific energy $e = v^2/2 + g\,h$ falls only by the work of the drag, $e(t) - e(0) - W_{drag}(t) = 0$; the residual stays at {{ absmax({model.energy_resid [J/kg]}) :.1e }} J/kg of {{ first({model.energy [J/kg]}) :,.0f }} J/kg.
- **The step.** Halving the step (0.01 → 0.005 s) changes the range by less than a millimetre (the example's tests check it).

[[plot check.d_downrange, check.d_alt]]

[[plot vacuum.energy_resid, model.energy_resid, met.energy_resid]]

## Conclusions, and questions for the students

- The model is right as a program: it meets the analytic case and conserves energy to round-off.
- It is incomplete as a prediction: without the wind it misses by {{ final({radar.downrange [m]}) - final({model.downrange [m]}) :+,.0f }} m in range and {{ final({radar.crossrange [m]}) - final({model.crossrange [m]}) :+,.0f }} m in drift; with the met message by {{ final({radar.downrange [m]}) - final({met.downrange [m]}) :+,.0f }} m and {{ final({radar.crossrange [m]}) - final({met.crossrange [m]}) :+,.0f }} m.

Questions:

1. Why does the speed fall fastest in the first seconds, and why does the shell speed up again after the apex for a while?
2. $C_D$ is largest near 22 s, yet the drag force is largest at the muzzle. Why? Where is the dynamic pressure largest?
3. Estimate by hand how much of the remaining miss the 2 % drag error explains, and how much the 4 m/s - then check it with `ballistic_model.py`.
4. In the firing table (Sweeps), which elevation gives the most range at each muzzle velocity? Why is it below 45° in uniform air, and above 45° for a fast shell in the standard atmosphere?
5. Which measurement would you add to the firing to separate the drag error from the muzzle-velocity error?
