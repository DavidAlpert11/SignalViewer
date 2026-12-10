---
description: "A lecture example in exterior ballistics: a point-mass model you can read in one sitting, checked against a vacuum solution, its own energy balance and a measured firing - in the app's views and in a report the app writes itself."
---

# Exterior ballistics: a model checked against a firing

**Help → Examples → A model against its requirements and reality → exterior ballistics - a model against a firing (lecture)** opens a complete lecture: four flights of one
shell, five prepared tabs and a written report with its numbers filled in from the data. Everything is computed by a
short Python model that is in the example's folder (`examples/ballistics/ballistic_model.py`), so the students can
read the code behind every curve. It works offline and gives the same numbers on every computer.

The shell, the range and the weather are textbook values (a generic 155 mm class shell fired at sea), not those of
any real system.

## The model in one page

A point of mass m with a drag force along its velocity relative to the air:

```text
dr/dt = v
dv/dt = -(rho(h) S Cd(M) / 2m) |v - w| (v - w)  +  g   [ - 2 Omega x v ]

M = |v - w| / a(h)      S = pi d^2 / 4      w = the wind      g = (0, 0, -9.80665) m/s^2
```

| Part | In the model |
|---|---|
| Frame | flat Earth, East-North-Up, origin at the muzzle |
| Air | the International Standard Atmosphere: -6.5 K/km to 11 km, isothermal above; rho = p / RT, a = sqrt(gamma R T) |
| Drag | a table of Cd against Mach (flat below 0.8, a steep rise through Mach 1, a slow fall after it), linear between points, times a scale factor |
| Wind | constant, the same at every height |
| Coriolis | optional, Omega = omega_E (0, cos lat, sin lat) |
| Integration | classical RK4 with a fixed step (0.01 s); the last step is shortened so the shell ends exactly on the ground |
| Self-check | the work done by drag is integrated with the state, so e(t) - e(0) - W_drag(t) must stay at round-off (e = v²/2 + g h) |

What it leaves out: lift, yaw of repose, spin drift (Magnus), wind that changes with height, a round Earth and
gravity that changes with height. The questions at the end of the report start from these.

## The four flights

| File | What it is |
|---|---|
| `vacuum.csv` | no air: the model against the closed-form parabola (`analytic.*`, `check.*`) |
| `model_nominal.csv` | the model in standard air, no wind - what the firing table predicts |
| `radar_track.csv` | the "measured" flight: the real shell drags 2 % more, left the muzzle 4 m/s slower, and a 15 m/s wind blew from 250°; tracked by a radar with a few metres of correlated noise. `miss.*` is radar minus model at the same time |
| `model_with_met.csv` | the model again, with the wind from a met message - it closes part of the miss, not all of it (`miss_met.*`) |
| `firing_table.csv` | range against elevation for five muzzle velocities, in standard and in uniform air - open `firing_table.svsweep` in **Sweeps** |

The key numbers (elevation 45°, 800 m/s):

| | Vacuum | Model | Radar | Model + met |
|---|---|---|---|---|
| Range [m] | 65,262 | 22,173 | 21,057 | 21,426 |
| Time of flight [s] | 115.4 | 77.6 | 76.4 | 77.2 |
| Apex [m] | 16,315 | 7,595 | 7,410 | 7,541 |
| Impact speed [m/s] | 800 | 334 | 327 | 328 |
| Impact angle [°] | 45.0 | 62.1 | 63.6 | 63.8 |

In vacuum the model's range is within 1e-8 m of v0² sin 2θ / g; the energy residual stays near 1e-9 J/kg.

## A 45-minute lecture

1. **Vacuum first (5 min).** Tab *Model checks*: the vacuum flight minus the closed-form parabola, and the energy
   residual of every flight - both at round-off. "Before we trust a model with air, we check it where we know the answer."
2. **The air (10 min).** Tab *Side view*: height against downrange for each flight (read the axes) - two thirds
   of the range is gone. Tab *Speed and drag*: the speed falls fast while the shell is supersonic, Cd peaks near Mach 1 on the way up, the
   shell passes the apex subsonic in thin air and speeds up again on the way down. Press Play and watch the cursor
   move through all the plots at once.
3. **The map (5 min).** Tab *Trajectory*: the four flights over the range, the target and where each one fell. Turn
   to 3D to show the height.
4. **Model against measurement (10 min).** Tab *Model vs measured*: the radar lands 1.1 km short and 370 m to the
   right. Ask why before showing the met run. The met message closes the drift and two thirds of the range miss; the
   rest is the shell itself (drag and muzzle velocity) - which only a calibration firing can find.
5. **The firing table (10 min).** In **Sweeps**, *Open a saved study* → `firing_table.svsweep` (the table
   `firing_table.csv` with its question - the best elevation for each muzzle velocity): for slow shells the best
   elevation is 45°, for fast shells in standard air it is *above* 45° (the shell climbs into thinner air), in uniform air it is *below*.
   Brush one muzzle velocity and read the best elevation.
6. **The report (5 min).** Open **Report**: the same story in words, every number read from the data. Change a word
   or a number format and see the page follow. Save it as HTML or PDF for the students.

The report is also in the folder, already made: `lecture_report.html` and `lecture_report.he.html` (open them in any
browser, no app needed).
Open it on this site: [English](live/ballistics-lecture.html), [Hebrew](live/ballistics-lecture.he.html).

**To give it as a lecture**: the same report as slides - `lecture_slides.html` / `lecture_slides.he.html` in the folder
([English](live/ballistics-lecture-slides.html), [Hebrew](live/ballistics-lecture-slides.he.html)): ← → to move, F full
screen, N your notes (the report's full paragraphs). In the app: Report ▸ *Export ▸ Presentation ▸ Lecture* - as slides
or as PowerPoint to edit.

## Change the model and run it again

The model is a single file with no dependency other than numpy. On its own:

```bash
python examples/ballistics/ballistic_model.py --v0 600 --elev 50 --out my_shot.csv
python examples/ballistics/ballistic_model.py --vacuum --out vacuum.csv
python examples/ballistics/ballistic_model.py --wind-east 10 --coriolis --lat 32.6 --out windy.csv
python examples/ballistics/ballistic_model.py --uniform-air --cd-scale 1.1 --out heavy_drag.csv
```

It prints the range, time of flight, apex, impact speed and angle and the drift, and writes a CSV
(`time, east, north, up, speed, mach, cd, drag, energy_resid, ...`) that you open with **Open** or drop on the window.
Open two such files to compare them on one plot; a student's own change (another drag table, a wind that grows with
height, a lift term) is a few lines in `acceleration()`.

To change the example itself (other conditions, another shell), edit `backend/svcore/example_data/make_ballistics.py`
(and the model in `backend/svcore/example_data/ballistic_model.py`) and run:

```bash
python tools/make_ballistics.py
```

It writes every file of `examples/ballistics/` again, the same on every run.

## Make the report

The report's text is `lecture_report.md` (Hebrew: `lecture_report.he.md`) - Markdown with values such as
`{{ final({model.downrange [m]}) :,.0f }}`, plots such as `[[plot xy model.downrange, model.alt]]` and the map part
`[[trajectory]]` (see [Writing a report](reports.md)). The command line makes the same report the app shows:

```bash
cd examples/ballistics
signalviewer-cli report vacuum.csv model_nominal.csv radar_track.csv model_with_met.csv \
    --doc lecture_report.md --out lecture_report.html
signalviewer-cli report vacuum.csv model_nominal.csv radar_track.csv model_with_met.csv \
    --doc lecture_report.he.md --out lecture_report.he.html --lang he
```

After `python tools/make_ballistics.py` with other conditions the same commands write the report again with the new
numbers. (A CSV of `ballistic_model.py` on its own has plain column names - `east`, `up`, `speed` - not the
`model.*` names the report reads.)
