---
description: "An inspection mission end to end: what to record in the simulation and in the field test, the site file with the structure and the points to inspect, the Mission stage (coverage, clearance, what the vehicle believes), and the model against reality."
---

# An inspection mission, from the simulation to the field test

A vehicle is sent to inspect a structure - a bridge, a mast, a tank. The plan is made in a simulation, the simulation
is run many times with its uncertainties drawn at random, and at the end the real vehicle flies the mission. Three
questions decide whether it worked, and none of them is a control loop's question:

1. **Were the points inspected?** Not "was the waypoint reached" - was each point inside the sensor's range and field
   of view, from the front of its surface, with nothing of the structure in between, when a photograph was taken.
2. **How near did it come to the structure?** The nearest to each body, when, and for how long inside the distance to
   keep.
3. **Does the vehicle know?** Under a deck there is no GPS and steel bends a compass. The navigation drifts, the
   controller flies the drifted position along the plan, and the vehicle *believes* it photographed points it never
   saw. This is the execution uncertainty that planning has to allow for.

Signal Viewer answers the three from the recording and one small file beside it - the **site file** - as the last
stage of *End to end*: **Mission**. A fourth question comes with every simulation:

4. **Is the model right?** The same measures taken on the simulation and on the test, side by side, the different ones
   first with what in the model to look at: the report part **The model against reality**.

The example **Help → Examples → A model against its requirements and reality → a bridge inspection - simulation and field test** (`examples/bridge_inspection/`) has
all of it: `sim_run.csv`, twelve Monte-Carlo runs in `montecarlo/`, `field_test.csv` and one `site.json` for them all.

## What to record

Record the same names in the simulation and on the vehicle, so one report reads both. The names are the ones of
[Name your signals](naming.md); what matters for an inspection mission:

| What | Names | In the simulation | In the field test | Why |
|---|---|---|---|---|
| **The truth** | `6dof.lat / lon / alt`, `6dof.att.roll / pitch / yaw`, `6dof.vel.n / e / d` (or `truth.*`) | the model's own state | the best reference you can get, processed after the flight: RTK, a total station, motion capture | the mission is judged on where the vehicle really was; without it, it is judged on what the vehicle believes (and the report says so) |
| **The navigation** | `ins.lat / lon / alt`, `ins.att.*`, `ins.vel.*`, and its own uncertainty `ins.pos_std` | the filter that will fly | the same filter's log | what the vehicle believes; its error against the truth is the execution uncertainty |
| **The sensors, raw** | `gps.lat / lon / alt`, `gps.sats`, `baro.alt`, `mag.heading`, `imu.acc_x..z`, `imu.gyro_x..z`, `lidar.range` | each sensor's model output | the raw logs, at their own rate | where the GPS is lost and for how long, the compass near steel, the noise - each is a parameter of the simulation that the test corrects |
| **The plan** | `wp.lat / lon / alt` (the waypoint in force), `mode` as text | from the planner | from the autopilot | the path against its waypoints; the phases as bands over every plot |
| **Guidance and control** | `gdn.alt_cmd` / `gdn.alt`, `gdn.speed_cmd` / `gdn.speed`, `gdn.heading_cmd` / `gdn.heading`, `ctrl.roll_cmd` / `ctrl.roll` …, `ctrl.p_cmd` / `ctrl.p` … | every loop: its command and what it got | the same | delay, overshoot and error of each loop - compared between the model and the vehicle |
| **Actuators** | `mix.roll / pitch / yaw / thrust`, `act.motor1_cmd` / `act.motor1` … | the mixer and the motor model | commands and the ESC's feedback (RPM) | saturation, the motor's lag, the level the thrust works at (mass, battery) |
| **The payload** | `gimbal.pitch` (and `gimbal.yaw`), `cam.shutter` | where the camera model points, when it fires | the gimbal's feedback, the shutter's pulse | a point counts only if it was in view *when a photograph was taken* |
| **The environment** | `wind.n / e`, `batt.voltage`, `batt.current` | what was drawn for this run | the estimate, the measurement | explains a difference before the model is blamed |
| **The site** | `site.json` beside the recordings | the same file | the same file | the structure, the points, the sensor and the limits the mission is judged by |

For the Monte-Carlo runs a lean recording is enough: the truth, the navigation, the camera's signals. Put each run's
drawn parameters in its file name (`mc_bias_0.03_wind_4.csv`) and `signalviewer-cli summarize` makes the table of
runs for Sweeps.

## The site file

`<recording>.site.json` beside one recording, or one `site.json` for every recording of a folder (and of the folders in it - the Monte-Carlo runs in `montecarlo/`):

```json
{
  "name": "Bridge inspection",
  "structures": [
    {"name": "Deck",   "points": [[32.39996, 34.86957], [32.39996, 34.87043], [32.40004, 34.87043], [32.40004, 34.86957]], "base": 28, "top": 30},
    {"name": "Pier 1", "points": [[32.39997, 34.86977], [32.39997, 34.86980], [32.40003, 34.86980], [32.40003, 34.86977]], "top": 28}
  ],
  "points": [
    {"name": "S1", "lat": 32.39996, "lon": 34.86963, "alt": 29, "facing": 180}
  ],
  "sensor": {"range": 14, "minRange": 1.5, "fov": 80, "yaw": 0, "pitch": 0, "incidence": 75},
  "limits": {"clearance": 3, "collision": 0.6, "coverage": 90}
}
```

- A **structure** is a body: a footprint (latitude, longitude) between two heights above sea level. `base` left out:
  from the ground up (a pier); with a `base`: a body in the air (a deck) - the vehicle may pass under it.
- A **point** to inspect has a position and, when its surface matters, `facing`: the compass direction the surface
  looks at (180 = it faces south). Left out, the point may be seen from any side (the underside of a deck).
- The **sensor** looks along the vehicle's heading, turned by `yaw` and raised by `pitch` (degrees); a recorded
  gimbal (`gimbal.pitch`, `gimbal.yaw`) is added to them. `fov` is the full angle of its cone; `incidence` the largest
  angle between the line of sight and the surface's front.
- The **limits**: the distance to keep from every body, the vehicle's own size (nearer than that is a collision),
  the share of the points required. When `collision` is written, the maps and the report's 3D scene draw the vehicle
  that large - from its centre to its edge.
- `"vehicle"` (may be left out): what they draw - `aircraft`, `uav`, `drone`, `missile`, `ship` or `vehicle` (a car). Left out,
  the recording's names suggest it.
- A simulation in local metres: `"origin": [lat, lon, alt]`, a footprint as `"xy": [[east, north], ...]`, a point as
  `"east"`, `"north"`, `"up"`, heights above the origin. The same origin places a recording whose own position is in
  metres (`truth.enu.x / y / z`, `nav.ned.x / y / z`) and has no origin signals. Beside such a site file plain columns
  are enough: x, y, z after a word that says whose place it is (`truth_x`, `nav.x`, `ekf2_x`, `target_x`; the words are in
  [Name your signals](naming.md)) or after `pos` (`truth.pos.x`). They are read as the site's own metres - x east, y north,
  z up. Is z down in your recording (x north, y east)? Write `"frame": "ned"`. Left out, a path that lies under the origin of a
  site that stands above it is read so by itself; *Why?* in *+ Add an object* says what was taken. With no site file the same
  dialog lists such columns, and *Advanced…* takes the frame and the origin by hand. Try `examples/inspection_local` (synthetic:
  a small bridge, a multirotor under it, three flights).

The same file is a map layer: **End to end** adds its bodies and points to every map of the session, and
*Places → Import…* reads it as it reads KML or GeoJSON. A place of kind *area* with a **top height** is drawn as a
body on the 3D map (a building, a deck); Places lets you draw one by hand.

**From the map to a site file, without writing one.** *Checks ▸ Files kept beside the recording ▸ Site*:

- **Save the map's places** writes `<recording>.site.json` from this session's places. An area with a top height becomes a structure. A 3D
  model becomes a model (one that is only drawn when *A structure to keep away from* is not ticked). A point with the camera's mark becomes a point to inspect.
  Other places are left out, and the app says how many. If there is a site file already, its sensor, limits, vehicle and origin
  stay, and so does everything in it that is not on the map.
- **Use a file…** takes a site file from anywhere, checks it, and puts a copy beside the recording under the recording's name. It asks before it replaces one.

The sensor, the limits and the side a point faces have no fields in the app yet: a new file has the default sensor (15 m, 60°) and limits (3 m, 0.5 m, 90 %). Write
your own in the file, as above.

## The Mission stage

*Found in this file ▸ End to end* (or `[[chain mission]]` in a report) writes, for each recording with a site file:

- **coverage** - how many of the points were inspected, against the share required, and for every point not seen the
  reason: never inside the range (and how near it came), never inside the field of view, seen only from the side of
  its surface, a body in between, in view with no photograph taken then. **With no recorded attitude** where the camera
  looked is not known: it is assumed to look at each point, so the number is an upper bound (≤) and is said as one;
- **clearance** - the nearest to each body, when, the time spent inside the distance to keep; nearer than the
  vehicle's own size is a collision;
- **what the vehicle believes** (a recording with the truth and a navigation solution) - the same coverage computed
  on the navigation's own position and heading. A point believed inspected and never seen is an error: the mission
  report the vehicle would hand in is wrong.

End to end also opens a **Mission** tab with the coverage (% of the points seen so far) and the clearance (metres to
the nearest body) as signals over time, the required coverage as the first one's limit: the moment a point was
missed or the vehicle came near is under the cursor, beside the other tabs' signals.

With several recordings open - the Monte-Carlo runs - the part ends with one row per recording and the two numbers a
plan is chosen by: **in how many runs the coverage required was reached, in how many there was a collision**, each
with its 95 % interval (Wilson's). Twelve runs that all succeed still leave the probability of a failure anywhere
below 24 %: the interval says how many runs the claim needs.

## A 3D model of the structure (OBJ, STL, glTF)

A structure can also be a **3D model from a file**: a Wavefront OBJ, an STL (binary or text) or a glTF 2.0 (`.gltf` with
its buffers, or one `.glb`) - STEP and IGES are not read; export the model as one of these. A glTF's node tree is
applied, and it is placed y up unless the place says otherwise (glTF's standard). Colours come with the model: an
OBJ's materials (`Kd` in its `.mtl`) and a glTF's base colours, each part of the mesh in its colour on the 3D map (a
texture gives its mean colour; the picture itself is not drawn); a model with none is drawn in the place's colour. The model is one more place with
a latitude, a longitude and a height: **its point (0, 0, 0) is put there**, turned by a heading (degrees clockwise seen
from above) and scaled into metres (1 for a file in metres, 0.001 for millimetres); a file whose up axis is Y says so.

- **In the app**: a map's menu ▸ *Places…* ▸ **3D model from a file… (OBJ, STL, glTF)** - choose the file, then set the
  origin, the heading, the scale and the up axis in the place's dialog. It says how large the model comes out in metres. In a
  map of a recording in local metres it starts at that recording's origin, and takes metres east, north and up of it. Add as
  many models as you need, each at its own place. Tick **A structure to keep away from** (and *Keep at least*, in metres;
  3 when left empty) and it counts exactly as a model of a site file: the nearest distance of every open recording is judged by the
  same check, with or without a site file, over the map and in the report. Not ticked, it is only drawn. It is drawn as the mesh on the
  map, saved with the session and undone like any place.
- **In a site file**, beside or instead of `structures`:

```json
"models": [
  {"name": "Bridge", "file": "bridge.obj", "lat": 32.4, "lon": 34.87, "alt": 10,
   "heading": 0, "scale": 1, "up": "z", "look": false, "clearance": 5}
]
```

  `file` is relative to the site file. The mission is then judged against the mesh itself: the nearest distance is to
  its surface, and a point to inspect is hidden when the mesh stands on the line of sight. `"clearance"` (of a
  model or a structure) is the distance to keep from that one, instead of the limits'. `"look": true` only draws
  the model - for when simple bodies already describe the structure for the checks (the example does this: five
  bodies for the checks, a detailed bridge for the eye; in the app the bodies are then hidden, their eye is in the
  Places panel). A model of up to 400,000 triangles is read; simplify a heavier one in the CAD tool or in MeshLab.

The mission's section of the report ends with **the structure and the path in 3D**: a picture in a PDF or a Word
file, and in the page a scene to turn and zoom, with a time slider, the vehicle at each moment and the navigation's
error drawn between what it believed and where it was.

## The model against reality

Open the simulation first and the test second; **Report → library → End to end → The model against reality**
(`[[chain fidelity]]`). Every element the two recordings share is measured in each on its own - each loop's delay,
error and overshoot, each actuator's fastest rate and time at its stop, each sensor's noise, bias and longest gap,
the navigation's error against the truth, the level the thrust works at, the mission's coverage and clearance - and
the measures that differ by more than 30 % (*Settings ▸ Events found by themselves ▸ The model against reality*, or
`fidelityTol` in the test's thresholds file) are listed, the largest first, each with what in the model to check:

| The test shows | Look in the model at |
|---|---|
| a loop answers later | a time constant or a transport delay: actuator, motor, the estimator's filter, the link |
| more overshoot | inertia, the damping terms, a delay missing in the loop |
| a noisier sensor | the sensor model's noise - the table gives the level to set |
| a bias the simulation does not have | calibration, installation, a local disturbance (steel near the compass, pressure under the deck) |
| a larger navigation error | the IMU's errors, and where and for how long the GPS is lost |
| the thrust works at a higher level | the mass, the thrust curve, the battery's sag |
| the mission did worse, or came nearer | the uncertainty the plan allowed for was too small - start from the navigation and sensor rows |

The navigation's own uncertainty is judged as well, in every recording with a truth: its error against the truth in
its own sigmas (`ins.pos_std`, or `hAcc`, `eph`, `pos_sigma` beside it). A filter that keeps its error within 3 sigma
is consistent; one whose error is beyond 3 sigma more than a tenth of the time **trusts itself too much** - the
plan's margins, and any fusion that weighs it, are built on a number that is too small; one whose error never
reaches a third of its sigma gives up accuracy it has.

The measures are taken on each recording separately, so the two need not be aligned in time or flown at the same
speed. To look at one loop's response itself, both recordings on one plot: *Compare* with *Align*
([a simulation against its flight](sim-vs-flight.md)).

## The physical model from the flight

The part above says where the test and the simulation behave differently. **Report → library → End to end → The
physical model from the flight** (`[[chain identify]]`) goes one step further and fits the vehicle's physics from the
recording itself. A recording of the chain holds both sides of the equations of motion - what was commanded and what
the body then did - and each relation is a straight line between the two, fitted on every sample:

| Relation | What is fitted | Needs |
|---|---|---|
| thrust | the force along the thrust axis against the mixer's thrust: thrust per unit of command, the command that holds the weight | attitude and velocity, `mix.thrust`, better with `imu.acc_*` |
| drag | the force along the body, forward and sideways, against the speed on that axis | attitude and velocity, better with `imu.acc_*` |
| moments | the change of each body rate against the mixer's input and the rate: the axis's authority and its damping | `mix.roll` / `pitch` / `yaw`, better with `imu.gyro_*` |
| response | each loop's and actuator's time constant | the command and the response (`ctrl.roll_cmd`, `ctrl.roll`) |
| sensor noise | each sensor's noise (1 sigma of its error against the truth, its bias and delay out) - the level to set in its model | the sensor (`baro.alt`, `mag.heading`, `lidar.range` ...) and the truth |

Every value comes with its 95 % interval and with how much of the motion the relation explains, on the whole recording
and on the stretches the fit did not see. A relation the recording does not move along enough is said to be **not
found** - never given as a number: fly a short excitation (steps in roll, pitch, yaw and climb) to find it.

With the simulation open first and the flight second, the same relations are fitted in both. The simulation's value is
what the model really flies with, whatever its own parameters are called, so **the flight's value over it is the
factor to put on the model's parameter**; the part lists the parameters that differ, what each usually means (a
heavier vehicle, more drag than the bare frame, a larger inertia, a slower motor) and the corrections as data:

```json
{"thrust.hover": {"multiply": 1.164, "flight": 0.5833, "simulation": 0.501, "interval": 0.00025},
 "drag.y": {"multiply": 1.573, "flight": 0.4019, "simulation": 0.2555, "interval": 0.0054}}
```

Apply the factors in the model, simulate the same mission again and run the part again: the factors come back as 1
when the model has caught up. A fit says what the flight did, not why - a factor on the thrust can be the mass, the
propellers or the battery - and one flight corrects the model for that day's vehicle and weather: keep a correction
when a second flight gives the same factor. Whether the 6-DOF's own output is sound (no jumps, its velocity the
derivative of its position, its energy, its mass properties) is the first stage of *End to end*, *6-DOF on its own*.

## From the command line

```bash
# one recording, every stage and the mission
signalviewer-cli report examples/bridge_inspection/field_test.csv --doc mission.md --out field.html
# the Monte-Carlo runs: one row each, the probabilities with their intervals
signalviewer-cli report "examples/bridge_inspection/montecarlo/*.csv" --doc runs.md --out runs.html
# the simulation against the test
signalviewer-cli report examples/bridge_inspection/sim_run.csv examples/bridge_inspection/field_test.csv --doc fidelity.md --out fidelity.html
```

with `mission.md` holding `[[chain]]`, `runs.md` holding `[[chain mission | table]]` and `fidelity.md` holding
`[[chain fidelity]]` and, under it, `[[chain identify]]`.

## What it does not do

- A structure is a set of straight-sided bodies between two heights, or a mesh from an OBJ / STL / glTF file. STEP,
  IGES and point clouds are not read; a mesh's textures are drawn as their mean colour (on the 3D map; the report's
  3D scene draws the model in one colour);
  a sloped or curved surface is approximated by several bodies.
- The site is taken as flat over its extent (hundreds of metres), and the sensor as a cone.
- The line of sight is tested at 14 places along it: a body thinner than about a fourteenth of the range can be
  stepped over.
- The model against reality says *where* the model differs and what to look at; it does not fit the model's
  parameters (the next part, below, does).
