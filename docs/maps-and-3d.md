---
description: "Recordings with positions on an offline map, satellite photos or in 3D over the real terrain; tracks, aim points, trails, IMU to track with a Kalman filter."
---

# Offline map and 3D view

## The network { #the-network }

The map's default background, *Offline*, is the **offline map** the app draws from data it ships with:
nothing is sent. The online backgrounds - marked ☁ in the *Map* background picker in the corner of every map
(streets: OpenStreetMap or Esri; light / dark grey, satellite and *Satellite + roads*: Esri; topographic:
OpenTopoMap) - are used only when you choose one (opening the picker downloads nothing: its pictures come
from the tiles already on the disk); the app then requests the tiles of the area on screen from that provider - through its own
server, so the page itself never talks to the internet - and keeps them in `~/.signalviewer/tiles`.
Such a request carries the tile's coordinates (roughly where you are looking) and the app's name.
While online tiles are in use the plot shows an amber **Online map** sign.

**Never use the network** (*Settings*), or `SV_OFFLINE=1` in the environment (it locks the setting on,
for a whole installation): the online maps are greyed out in the picker with the reason, a session that
chose one shows the offline map, and the server refuses every download (`app/tiles.py` checks it before any
request) - tiles already on the disk are still shown. A map server of your own (*My maps*) on this PC or a
private (local-network) address is not the internet and stays allowed; one on the internet is blocked. Nothing else in the app uses the network: the 3D view's
terrain and imagery are the bundled ones (no Cesium ion), and there is no update check or telemetry.

## Offline map data

`backend/app/basemap_data/` (35 MB) is built by `python tools/make_basemap.py --all` on a machine
with internet (needs `pyshp` and `osmium` besides the app's libraries) and ships with the app:
elevation grids (world ~11 km and ~3.7 km, Israel and surroundings ~500 m, Israel ~130 m) from the AWS
"Terrain Tiles" (Mapzen / Tilezen: SRTM, GMTED2010, ETOPO1), Natural Earth (public domain), and
OpenStreetMap from Geofabrik extracts (© OpenStreetMap contributors, ODbL). The app draws map tiles
from them (`backend/app/basemap.py`, cached in `~/.signalviewer/tiles`); the map shows the
attribution. To refresh the data, run the tool again.

**The landscape: a realistic ground from little data** (`backend/app/natural.py`, *Map* ▸ *Landscape*; a new session opens on the drawing, a saved one on the ground it has). What is real in it: the heights,
the shore, lakes, rivers and main roads, where the towns and the glaciers are, and what covers the land. What is made up, by rules:
everything finer - fields, the grain of a town, rock bands, dunes, small ridges between two known heights, waves. Single things nobody
surveyed (a field with its edge, a block of roofs) fade out as one comes near - full where a pixel is 5 m of ground, gone at 0.7 m, a
town's made-up streets last, at 0.35 m - so
that from near there is only plain ground, its relief and the real roads. So it says *Drawn
landscape, not a photo* on the map and under a report's picture, nothing measures from it, and a town or a road is never drawn where
the data has none. The data it needs (17.4 MB, `make_basemap.py --land`):

| File | Size | What |
|---|---|---|
| `dem_fine.bin` | 14.3 MB | the world's heights every 1/30° (~3.7 km), in 5° squares read one by one: at most 64 in memory (3 MB) |
| `vectors_cover.json.gz` | 1.7 MB | outlines of towns and glaciers (Natural Earth) |
| `cover.webp`, `cover_red.webp` | 1.4 MB | trees, dryness, ice, how red a desert is, every 0.05° (Natural Earth I, land cover) |

Every texture comes from the place's own coordinates, so a place looks the same every time, tiles meet without a seam, and from 300 km
to a metre there is always something as fine as a pixel (tiles of 512 pixels down to zoom 20). A tile takes about 0.4 - 1.5 s of one core; the
app draws on all cores but one, and keeps up to 300 MB of drawn tiles on the disk (the oldest go). It is shaded from the west, or from
the east when the recording's own sun is there. Your own SRTM files (`~/.signalviewer/terrain`) give it real relief.

On every picture of it stands *Illustrated ground: houses, bridges, streets, fields, trees are not real* - also in a clean one, a saved one and a report.

**What a height above the ground rests on** (`basemap.ground_and_step`: the height, and how far apart the source's heights are): a pack or the
bundled Israel grid (139 m; its surroundings 557 m), your own `.hgt` files (30 - 90 m), Terrain Tiles kept before, else the world's (3.7 km).
Further apart than 1 km it is *coarse*, and whatever reads it says so (*above coarse terrain (3.7 km), approximate*); no takeoff, landing or
place's height is worked out from it. The invented relief of the landscape is in its picture only, never in a height.

**A real photo that is already on this computer** (`backend/app/photo.py`) lies over the drawn ground by itself where it covers the
place, with soft edges: an MBTiles of jpg / webp pictures in *My maps*, else satellite tiles seen before. Nothing is fetched for it;
*Map* ▸ *A real photo, where this computer has one* turns it off. Where there is none, the app offers one once, in a line that says that the
photo comes from the internet and tells a tile server where this is.

**More detailed areas (packs).** Any area can get the same detail as Israel: elevation (~130 m),
OpenStreetMap roads down to regional ones, places down to villages, airports and runways:

    python tools/make_basemap.py --pack cyprus --bbox 34.5,32.2,35.75,34.65 --countries europe/cyprus

`--bbox` is south,west,north,east; `--countries` the Geofabrik extracts covering it (comma-separated);
`--zoom 9` or `8` for coarser (smaller) elevation. The pack is written to
`backend/app/basemap_data/packs/<name>/` (`pack.json`, `dem.npz`, `vectors.json.gz`; ~1.4 MB for
Cyprus) and the app uses every pack in that folder - copy a pack folder there on an offline machine.

**Country borders.** The offline map and the satellite photos get the borders and the names of countries
and places from the app itself (Natural Earth 1:50m, simplified to about 3 km - good for seeing which country,
not for a border's exact line): *Borders*, in the *Map* background
picker, kept with a session. The borders lie on the ground (a layer drawn
in the app, nothing downloaded) and the names appear by the camera's distance, in the app's language, keeping
off the objects' own names. The street maps draw their own - and when one of them does not answer and the
offline map stands in, the borders and names come back by themselves.

## My maps and keeping an area offline (1.27)

**My maps** (*Map* picker → *Add a map…*): a raster **MBTiles** file (read on this PC, fully offline) or a
tile server of your own (XYZ, or TMS with its y axis flipped - for example a server on the local network).
It is a background like any other, in the map, exported pictures and offline map pages. The list lives in
`~/.signalviewer/mymaps.json`; *Remove from My maps* forgets one (the file or server is not touched).

**Keep this area offline…** (the same picker): before going to the field, download the tiles of the area on
screen at the zooms you choose. The number of tiles and the size are estimated first; the download runs in
the background with progress and Stop; the kept areas are listed with their size and *Delete* (a tile
another kept area also covers stays). Only where the map's terms allow bulk downloads: the ground heights
(open data) and your own servers. OpenStreetMap, Esri and OpenTopoMap forbid it - the dialog says so; the
places you look at are still kept in the cache as before. The list lives in `~/.signalviewer/kept_areas.json`.

## Height profile and arrows along the path (1.27)

**Height profile** (*Profile* under the map bar's *Tools* button): in a strip under the map (the map gives it room), the object's height and the ground under it
along the distance flown, for any recording with positions (`/api/profile`, the ground from the same heights
as the 3D terrain). The cursor's moment is marked; a click in the profile moves the cursor. Where the ground
data is coarse (outside the detailed areas) the profile says so and how to get finer ground: `.hgt` files
(*Settings → Map and objects*, the folder of your elevation files) or *Keep this area offline…*.

**Arrows along the path** (an object's settings): any two signals that are north and east components - a
wind, a velocity, a force - drawn as arrows along the object's track, on the map. The file's
own pair is offered by itself (an ArduPilot log's estimated wind, a CSV's north / east velocity).

## 3D view

CesiumJS (pinned, `frontend/package.json`) is loaded only when a plot is switched to 3D; its web
workers and data files are copied into the UI build under `/cesium/` (`frontend/vite.config.ts`),
nothing comes from the internet. Terrain heights come from `/api/terrain/{z}/{x}/{y}` (the same
bundled elevation grids as the offline map: sea at 0 m, the Jordan rift really below it). The
object models are made by `tools/make_models.py` into `frontend/public/models/` - every shape in Blender's Python
package (`pip install bpy` in an environment of its own; only whoever changes a model needs it, the app never does),
at their real size, about 110 - 325 KB each. An object's colour is on the parts made for it (the material `accent`: a tail and
engines, a drone's lid and arms, a hull, a car's paint); the rest keeps its own. The 2D icons are the same models
seen from above (`tools/make_map_icons.py`). Their moving
parts (surfaces, rotors, wheels) are turned by the recording's own signals, found by their names
(`backend/svcore/moving.py`): positive is the trailing edge down, a rotor turns slower than it really does.

### A building, a tower: what stands still { #stands-still }

*+ Add an object* on a map asks first: **something that moves** (its position comes from signals) or **something that stands still** - a
place, or **3D model from a file… (OBJ, STL, glTF)**: choose the file, type its position (`32.7993, 35.6011`), its heading, and *Save*. It is
drawn at its true size at every distance. (Only what moves has a least size on the screen, to be seen from far.)

### Houses, trees and bridges on the landscape { #scenery }

On *Map ▸ Landscape* the places round a track have houses, trees and bridges that stand, anywhere on earth, with no internet and no data added. **They are not
real:** a program puts them by rule on what the landscape already draws (`backend/app/scenery.py`).

- **Bridges** where a known road crosses a known river or a narrow arm of the sea: the crossing is real, its shape is not. All of a bridge stands, or none of it.
- **Houses** only inside the known outline of a town (or where its small streets are known): one or two floors at its edge, higher to the middle, by the town's size. None in water, on a road
  or on a steep slope. Flat roofs where it is dry, pitched ones where it rains.
- **Trees** as thick as the cover says: a palm, a round crown or a needle tree by the latitude, the height and the rain; in rows at fields and rivers. None
  above the trees' line, in a desert or on ice.

The same place looks the same every time and on every computer. **The flight stays clear:** nothing stands within 30 m of a track, and within 150 m nothing is higher than half the
track's height there. So round a takeoff, a landing or a drive the ground is open, and no picture shows a near miss that did not happen. The same 30 m are kept round
a place you put on the map, and round the line that is drawn of a very long track. With a live link the open strip goes with the vehicle. Something in front of a track or a vehicle lets it show through.

No number reads them: a height above the ground, a check, a distance and a report are the same with and without them. They stand within 2 km of the track (700 m with no graphics
card), only near the part of it on the screen; from far above there are none. Where a real photo lies on the landscape they are not drawn. The drawn map (*Offline*) has none of it, nor has a report's own 3D view: a
saved picture of the map has what was on the screen, with the line that says it is not real.

`python tools/measure_scenery.py` makes pictures of nine unlike places and measures what it costs.

### Your own model for what flies, drives or sails { #own-model }

In the object's window (its chip over the map, or *+ Add an object ▸ Advanced…*), under the kinds: **My own model… (OBJ, STL, glTF)**.
Choose the file, then:

- **Scale** - 1 for a file in metres, 0.001 for millimetres; the window says how long, wide and high the vehicle comes out.
- **Up axis** and **Forward axis** - which axes of the file point up and to the front. The picture shows the model with an arrow at its front.
- **The place** - the file's point (0, 0, 0) is the vehicle's position. When that point is far outside the model, the model's middle is used, and the window says so.
- **Colour** - the file keeps its own colours and the track has the object's. A material named `accent` takes the object's colour; so does
  a file with no colours at all.
- **Parts that turn** - only in a glTF (`.gltf`, `.glb`) whose nodes have these names: `rotor_1` … `rotor_4`, `prop`, `aileron_l`,
  `aileron_r`, `elevator_l`, `elevator_r`, `rudder`, `wheel_fl`, `wheel_fr`, `wheel_rl`, `wheel_rr`. Each turns about its node's origin, by the
  recording's own signals, as the app's own models do. The window lists the ones it found; any other file is drawn whole.

The kind chosen above it stays: it says what the recording is judged as and which signals turn the parts, and its model is drawn when
the file cannot be read (a message says why). The model is drawn at its own size, and never smaller than can be seen. The report draws
it too - live in the page, and in the picture of a PDF or a Word file - and so does the automatic report, as it does a kind you chose.

The session keeps the file's path, and also where the file is relative to the session: a folder copied whole to another computer opens with its models.
A file that is not at its path is also looked for beside the recording. A template keeps the model as well. A model of up to 400,000 triangles
is read; on the map it is drawn with at most 120,000 of them, in a report with 20,000 (nearby points are joined, so no part goes missing).
STEP and IGES are not read.

Graphics: with a graphics card Cesium draws at the display's frame rate; drawn in software (virtual
machines, remote desktop) it is slow - the app then uses one sample per pixel and less terrain
detail (about 3x faster) and shows a note.

**Outside the app** (1.26, `backend/app/scene3d.py`): the 3D view in reports, the replay page and its own
offline HTML file (its ⋯ menu; `signalviewer-cli map`, `sv.map_html` / `sv.map_image`). CesiumJS
cannot go into one file, so the page draws the same data with three.js r159 (MIT, embedded): the offline map
draped on the bundled terrain (97 × 97 heights over the tracks' box and a margin), each track drawn as the app draws it (a fixed
width on screen; a navigation solution dashed, a receiver as points), the app's models with heading, pitch
and roll, heights ×1 / ×2 / ×5. Its toolbar and relation box (`report_assets/relation.js`, `mappage.css`, the words in `mapimage.PAGE_STRINGS`): the camera *Free · On the object*
on a chosen object (as in the app: a drag turns around it, the wheel goes towards it down to sitting on it), + / −, *Fit*, *From above* (north up; again: at an angle), *Relation* (show / hide), light / dark; under the time slider the *Trail* slider and *Whole track*, as the app's row; an attitude indicator in 3D; the address keeps the view
(`#t=…&cam=…&obj=…`); *Closest in* moves the time (inside a report: the report's time, `replay-seek`); the box is the app's (range, horizontal, Δalt, bearing, relative bearing, closure, closest-in,
heading Δ) with the pair's rings and a dashed line with the distance. The objects are read as the Tacview export reads them. What the app's map draws over the tracks goes too (RP 6): a track coloured by a state (a colour per value, with its key) or by a value (a colour scale, low to high); a point aimed at (target, impact, waypoint, command) with its mark, the points it held numbered and its line from the object aiming at it with the distance; the log's events on the tracks (*Events* turns them off); two signals as arrows along a track (*Arrows*); the height profile under the scene when the map showed it. The footer says what only the app shows (the video and the cockpit view). Where the browser
has no WebGL the page shows the scene's picture (matplotlib, the same picture as in PDF / Word / PNG). The
scene is local east / north / up metres around the tracks' middle (a flat earth: fine for tracks of
kilometres, not for hundreds of them).

## What is a position (P2, 1.26)

One rule, in `track_of` (`backend/app/routes/analysis.py`, `no_position_as_gap`), used by every drawing and
export: a sample whose latitude **and** longitude are both exactly 0, or outside ±90 / ±180, or not finite,
is not a position - it is a gap. Receivers and autopilots write 0, 0 for "no fix" (ArduPilot's EAHR without
an external AHRS: 0, 0 for the whole flight; a GPS before its first fix). Detection still goes by names;
*Add all* and the found list then ask `/api/object_positions` and leave out an object with no position
(the message names it), and note one with under 2 % positions. An object already in a saved session that
turns out empty is drawn as nothing, left out of *Fit* and of every export, and its chip says *no position*.
A latitude of 0 alone (a place on the equator) is a position.

## The ground's heights (P5, 1.26)

`basemap.ground_at` and `terrain_tile` take the finest of: a bundled fine grid (the packs: Israel at 139 m)
→ the user's elevation files (SRTM `.hgt`, 1201² = 3" or 3601² = 1", in `~/.signalviewer/terrain/` or the
folder chosen in Settings; read with numpy) → terrarium tiles (Mapzen / AWS open data: SRTM, GMTED2010,
ETOPO1; level 12, ~30 m), fetched **only** when the network is allowed (not *Never use the network*, no
`SV_OFFLINE`) **and the map's background is an online layer** (the offline map sends nothing; the page tells the
server with `PUT /api/terrain/online`, and a server that was never told - the CLI - does not fetch) and kept in the tile cache with the same rules as online map tiles → the bundled world grid
(11 km). A fetch runs in the background: the answer comes from what is there, and `/api/terrain/version`
changes when finer heights arrived (the app's 3D view then asks its terrain again; the tile URLs carry the
version so the browser's cache does not keep the coarse one). `basemap.step_at(lat, lon)` is the step of
the best source at a point, never fetching.

The offline 3D page says what its ground is: the footer always ("terrain: 139 m grid"), and a line over the
scene when the step at its centre is over 1 km. Its ground reaches the horizon: the near mesh (the tracks'
box, 129 × 129) over a far one (8 × its side, 40 to 200 km, 129 × 129, 2 m lower and not drawn inside the
near box), fog from 0.6 × to 1.4 × the far side, a sky gradient, the sun 35° high from the north-west.
Heights ×1 by default (honest), ×2 / ×5 / ×10; "flat here" beside the choice when the relief is under 4 %
of the near side. The PDF / Word / PNG picture draws the ground round the track only, so that the track fills it whatever its size. The page is
a flat local frame: Earth's curvature is not drawn (at 100 km it would drop the horizon by ~800 m).

## Hiding an object (P6, 1.26)

One rule: a hidden object (`MapObject.hidden`) is not drawn, not part of *Fit*, and keeps its place in the
list (greyed, struck through). `shownObjects(plot)` (`mapObjects.ts`) is what the drawing loops of
`Globe3D.tsx` iterate (their track fetch, models, markers, labels, tracks, Fit); lookups
of another object (a borrowed attitude, the pair) use the whole list. A hidden one of the pair shows
"— hidden —" in the relation box; a camera on it goes to Free. Pictures skip it; the offline pages start
with it hidden and their legend rows are buttons (`svLegend` in `report_assets/relation.js`; click, Alt+click
= only this one). Exports (Tacview, CSV, KML) keep every object.

## Every map is 3D (P4, 1.26; the last flat ones gone, 2026-12-24)

There is one Map, and it is the 3D view; "every 3D map can be seen from above" (the owner). Saved values do not change:
`mode: "3d"` is a map; `mode: "geo"` is what versions until 1.62 called the flat map - it opens in 3D **seen from above**, and
its longitude and latitude signals (`xSignal`, `signals`), where it has them, are drawn as tracks (`withLineTracks`,
`mapDefaults.ts` - made for drawing, never written into the plot), a green dot where the line began and a red one where it ended. (A
line's own scale and offset are for a value axis: a position has none, and on the latitude alone they would only put the track
somewhere it was not.) The setting *Map drawing: Always flat* (`sv3.map.drawing`) of an older settings file is ignored. The app before
this one opens a session of this one as before.

**The camera** is *Free*, *From above*, or *On the object* (owner, 2026-11-16: "enough to mark whether the camera is free or on
the object"). *From above* (**T**, or Ctrl+K *Map camera: From above*) shows the whole track from straight above, north up, with
a scale and a north arrow (`MapScale.tsx`); *Fit* then stays above, and *Free*, or turning the view, leaves it. It is where the
camera is, not a saved choice. *On the object* (`followObject` set): the camera stays on it, a drag turns around it, the wheel /
+ − go towards the object itself down to 1 m, sitting on it (at its body, 15 m at most, its own model and any beside it are hidden).
`mapCamera` reads every older `camera` value (`"top"`, `"chase"`, `"cockpit"`, `"lookat"`) by `followObject` alone; Free writes
`camera: "free"`, On the object clears it.

*Track up* (on the bar while the camera is on an object or above; `mapUp: "track"`): the heading points up, from straight above to
begin with, and the map turns with it - with a free camera above, by the reference's heading. On the object, a drag with Shift (from
above any drag) moves the map off it; it keeps that distance as the time moves until *Back to following*. Pointing at an object says
what it is to the others (the reference, the compared one); with two cursors a mark *2* stands where each object was at the second.

![The quadrotor of the ArduPilot example from two metres, over the satellite photos: its rotors, its camera, its accents in the object's colour](images/86_vehicle_near.png){ .sv-shot loading=lazy }

![The window of an object: the seven kinds, each its own 3D model in the object's colour](images/87_platforms.png){ .sv-shot loading=lazy }

**In Tools, on any map** (saved with it): *Attitude along the track* (`attitudeTrack`; off until asked for) - eight small outlines of
the vehicle along the reference's track, in its colour, as it stood there; only where a heading was recorded, never from the course -
and *Curtain to the ground* (`curtain`: true, or false once it was taken off; absent: by itself, as below). A line of the curtain stands
on the ground drawn there or is not drawn (while the map arrives the ground is a coarse one). What is on beyond its view's own is
said on the bar, with × to turn it off. *Clean picture* leaves the tracks, the vehicle, what it aims at and your places.

**Colours and shapes.** A vehicle is seen as it is, its edge and accent parts in its object's colour; drawn very small (under 60 px across) all of it is, blended up to 120
(`wholeTint`; the report has the same rule). A ring is what you chose or the camera is on; the pair has flags (full: the reference,
empty: the compared one); a target is ✚, a waypoint ◆, a command ■, an impact ✕. *Events*: off, dots (the name on a hover), or with
names (`showEvents`: false, `"dots"`, true; absent: a log's events, and dots for a run's modes).

**Heights at a glance** (`components/globe/heights.ts`; the answers: `POST /api/track_heights`, `backend/app/heights_seen.py`, rules and limits in `backend/svcore/aloft.py`; the
report's page and picture read the same).
- **Largest gap**: how far the solution was from what it is compared with, sideways unless it says height. It is the number of the line over the map, and no fault by itself: it depends on the flight. One or two samples that stand alone are said beside it; your own limit reads every sample. A wide band on a track: no GNSS there.
- **A dashed stretch of a track** is under the ground we know, by more than that ground and the track's height are known to. One line on the map says how much of the track, how deep and how coarse the ground is; a press goes to the deepest place. It says that the
  two do not fit, not which of them is wrong. A stretch that a hill only hides is drawn faint. Where heights are more than 1 km apart (most of the world offline: 3.7 km) nothing is said, and what is hidden is only drawn faint.
  Over the sea and lakes nothing is said. About 1 in 60 of our test tracks was said falsely, mostly drives in steep country.
- *The curtain by itself*: of the reference alone, in *Free* when it was off the ground and *From the side*; not from above, not with the camera on an object, never of a car or a boat.
- *Off the ground*: a drone, a UAV or a missile that rose 5 m over the lowest it was over the ground; one that nothing names, 30 m - the ground under a road is known every 139 m, a dozen
  metres off both ways, and where it is known every few kilometres it has to rise past what the ground may be wrong by. Level all the way: 50 m, or 150 m unnamed. For 3 s, or a tenth of the recording: one wild sample is not a flight.
  So not seen: a hover at 3 m, and an unnamed one that keeps under 30 m. *Tools ▸ Curtain to the ground* shows it all the same.
- *The highest point* of the reference has its height over the ground there (*≈* where the ground is known every kilometre or more).
- *Where two that left the ground cross*, seen from above, each with its height, the upper first; at most four, those that pass nearest in height, and the last says how many more there are. One vehicle by several sources is there once.
  Where one of the two is under the ground known there, both are said above the sea.
- *Alt* is the recording's own number, with what it is above (`altRef`: the sea, the start, the ground). Two side by side that are not above the same start are both said above the sea.
- Heights that begin at zero where the ground is far below the sea (the Kinneret, the Dead Sea) and rise from there are read as above the start, unless that puts the track under the ground.
  It is a guess, and the map says so: *read as above the start* in the data box opens the object's window, where *Altitude is* changes it. Each object of a recording is read by itself: a receiver above the sea beside a truth counted from its start.
- An altitude in feet (or any length the unit says) is turned into metres; of one in a unit that is no length nothing is said.

A track with no altitude lies on the ground, and seen from above nothing is behind the terrain: in both cases the ground does not
hide the tracks.

![A mission on the map: waypoints reached with a ✓, one missed with its distance, where the recording ends, and the flight's numbers under the data box](images/90_flight_numbers.png){ .sv-shot loading=lazy }

**What became of each point** (`components/globe/outcomes.ts`, `svcore/outcomes.py`). The rule and the radius are the Checks' own (*Settings ▸ Events found by themselves ▸
The path*). Before the vehicle comes to a point it is only its number; then ✓, or the distance it was missed by; a point still ahead when the recording
ended has no verdict. **How it ended** is marked where the *Events* are on: *Hit the ground* needs evidence - a crash message of the log, or a sink rate of 6 m/s
and more at the ground - and a recording cut in the air only says how high it stopped. A landing has no mark.

**The attitude view** (a map's ⋯ ▸ *Attitudes in one place*; `components/AttitudeChart.tsx`, `attitudeGl.ts`): the map's vehicles about one centre, only turning - the same models, kinds and colours. The
reference is solid, the others see-through over it, so a difference of a degree is seen and none hides another. With no WebGL 2: outlines. What has no angles of its own (points aimed at, a
fall that was worked out) is not there.

**Two objects side by side** (`components/PairTable.tsx`). A map shows one object; *Compared with* (or Shift+click on it) chooses a second, and the relation box is then a table: the
reference, the difference, the compared one; over it range, closure and the time to the closest moment (a press goes there). The reference's own box gives way to it, unless a third object has its line
there. An underlined name plots the row for both. *As a list*: bearing, relative bearing, heading difference, aspect. *None* takes the second off. A truth and a navigation solution of the same
recording are a pair by themselves. On a small map the box is one line: the two names and the range.

**Flight numbers** (under the data box; `svcore/flightdata.py`). A quantity the recording has beside the object's position (`alpha`, `beta`, `nz`, `mach`…) is read from it - by its usual names in any case (`AoA`, `alfa`, `ALPHA_deg`, `Angle of Attack [rad]`; `SSA`, `sideslip`),
or the only one in the recording (`AOA.AOA`). Its unit is the one written with it; not written: what fits the track, else what its size can only be, else a guess, marked "?".
Without one it is worked out: the velocity from the track, turned by the attitude to the body's axes; the standard atmosphere by the altitude. No wind is known,
so those of the air are as in still air: in a wind of 10 m/s at 60 m/s the sideslip can be 9° off. The noise of the track is measured, and the window grows (1, 2, 4 s) until
the answer stands over it; past that there is no number. Checked against a flight whose values are known: angles within 0.1°, load within 2 %.

**When 3D cannot draw** (`hasWebGL()` false - `webgl.ts`, no CesiumJS loaded for the check - or the context lost in the light
mode too) the plot shows the same scene as a **still picture** (`MapStill.tsx`), made by the server with the code that draws it
for PDF and Word (`scene3d.render`): at an angle or from above, on the background chosen, at the cursor's time (drawn again when
the time rests). One line under it says why and what to do: turn on hardware acceleration, or update the graphics driver.

**Reports and pages:** a Map goes out on its camera (`plotSpec` → `mode: "3d"`, `scene.camera`: `"centre"` On the object, else
`"free"`; `scene.above` for a map saved flat) → `scene3d.render`, and the live page opens on it. A report that names a plot
`"geo"` (saved by an older version) is drawn as the same scene, from above.

**The picture** (`scene3d.render`): each track by its look, so that none hides another - a receiver as points under the lines, a
solution dashed over the solid line of its truth, a point aimed at as its mark with the points it held; names that stand at one
spot are one line ("6dof · ins · ekf"), and none is drawn over another; the credits wrap on the right, the heights' scale has the
left; a north arrow always, a scale bar from above.


## Places (P7, 1.26)

Named points, lines and areas on every Map, and saved camera views. Two lists: **Places of this session**
(`Workspace.places`, saved with the session and with a template made from it) and **My places** (the user's
own, in every session - the app keeps them in `~/.signalviewer/places.json`, a file that can be given to a
colleague). One panel holds them (the map plot's ⋯ menu → *Places…*); the command palette has *Go to a place…* and
*Add a place…*.

- **Positions** are read by one parser (`svcore/places.py` `parse_coords`): decimal degrees ("32.687, 35.39")
  or degrees-minutes-seconds (`32°41'13"N 35°23'24"E`, `N32 41 13 E35 23 24`); without hemisphere letters
  the order is latitude, longitude. A new point's height is the ground there (`/api/ground`).
- **Import**: `.kml` (points, lines, polygons - their outer ring), `.kmz` (the zip's KML), `.geojson`
  (Point / LineString / Polygon and their Multi- forms), `.csv` (`name, lat, lon[, alt]`, a header optional;
  degrees-minutes-seconds in the cells work). A shape with no valid position is left out and counted.
- **Drawing**: in 3D a point is its icon on a thin 30 m pole with its name; lines and areas are draped on the
  ground (Cesium ground primitives) - in the software-WebGL light mode, for the frame rate, plain lines 2 m
  over the ground under each vertex. The offline page and the pictures draw the same
  shapes. Places take part in *Fit* only when the Map has no objects.
- **Readout and relation**: the mouse readout adds the nearest shown place within 50 km; the relation box's
  *Compared with* list ends with the places (`Plot.relPlace`; a place is a fixed point).
- **Exports**: the KML file holds every shown place (a saved view as a `LookAt`); the ACMI file holds the
  points as stationary objects - `Type=Navaid+Static+Waypoint`, an airfield `Ground+Static+Aerodrome` (both
  from the ACMI 2.2 type list).

## Settings > Map and objects (P8, 1.26)

One module reads and writes these settings (`frontend/src/mapDefaults.ts`, keys `sv3.map.*`). They apply to
**new things only** - a new object, a new Map, the next export; an open session, a template or an object
already made is never changed by them. Drawn things (names, the track's width, units, coordinates) follow
the setting at once, in the app and in the pages and pictures made after.

| Setting | Choices (default first) |
|---|---|
| Icon of a new object, per class (truth / navigation / receiver / other) | aircraft · uav · drone · missile · ship · vehicle |
| Camera of a new Map | Free · On the object (an older Behind it reads as On the object, From above as Free) |
| Relation box on a new Map / Names on the Map | shown · hidden |
| Track width | 2.5 px · 1.5 · 4 |
| Model size of a new object | medium (26) · small (18) · large (36) |
| Distances and heights | m / km · ft / NM (below 1 NM in feet) |
| Coordinates | decimal degrees · degrees-minutes-seconds · MGRS (80° S to 84° N; the polar grid is not done) |
| Elevation files | a folder of SRTM `.hgt` files (empty: `~/.signalviewer/terrain`) |
| Export rate for Tacview / KML | 10 · 5 · 2 · 1 samples a second |
| Story | on · off; about 90 s · 45 s · 3 min |

## The wow (P9, 1.26)

- **Light**: the sun where it was - the recording's own time when its times are Unix dates, else 14:00 local
  solar time at an equinox (from the west, as the ground is shaded) (`scene3d.sun_position`, NOAA's low-precision formulas, ~0.5°). The app: sky
  atmosphere, lighting, fog; soft model shadows only while the camera is on an object.
- **In space**: a drop line and a dark disc under each object; its last 10 s brighter over the whole track.
- **Between two samples** a vehicle is drawn, and the camera on it looks, on a smooth curve through every sample (a parabola's slope at each; what stands still stands). A hole or a long gap is not bridged with a curve. The
  numbers - the box, distances, exports - are the recording's: the straight line between the two samples, as before. A receiver that gives a place once a second may be drawn a little beside the straight track line in a tight turn.
- **Lighter while it moves**: where the pictures come slower than 40 a second, shadows and the smoothing of edges (4 samples a pixel) rest while the time or the camera moves, and are back 0.4 s after it stops.
- **Flights**: every camera change eases there over ~1.2 s (none with the system's *reduce motion*).
- **On it**: On the object zoomed all the way in (to its body, 15 m at most) hides its own model (and any beside it) -
  the view from the object, turned by a drag (Cockpit until 2026-11-16).
- **Flight display** (*Display* in the bar, On the object) and a **mini-map** while the
  camera is near an object (a click flies there).
- **The error, drawn**: when the relation box's pair is one vehicle (median distance under 20 m) a
  see-through surface between the tracks, blue → orange at the distance's 95th percentile (one scale for the map and the report: `backend/svcore/error_scale.json`), with its
  scale and a toggle in the relation box. The app draws it while the camera is within 3 km (from further it
  is under a pixel).
- **Light mode** (software WebGL; said only where the map's background is chosen): the sky is a gradient under the canvas that
  follows the horizon (`sky.ts`, no cost), the ground is sampled more simply (+60 % frames a second), a model near the ground
  has a plain shadow; drop lines, the 10 s trail and the error surface are off (the compared track is coloured by the error instead);
  the display, mini-map, cockpit and flights stay (no GPU cost).

## Story mode (P10, 1.26)

`svcore/story.py` picks the moments: the page's marks (the log's errors and warnings, health findings, the
user's notes) and, from the reference object of the tab's first Map, takeoff / landing (the height above the
ground crossing 5 m for 3 s), the highest and fastest points, the steepest bank (over 30°), passing within
200 m of a place, and for the pair the largest error (one vehicle) or the closest and farthest moments. A
moment within 3 s of a stronger one is dropped; at most 12. The live page's player runs the time so the
recording takes about the Settings' length (×1 to ×60), at ×1 from 3 s before a moment to 2 s after, and
stops 4 s on it; the map frames fly to its object (the offline pages: Around it ~400 m; Behind it for a bank, an error, a
takeoff or a landing) and give the reader's camera back at the end.

## IMU → track { #imu-track }

*Create signals ▸ What to make ▸ IMU → track* turns an IMU into a track on the map: position and velocity from three
accelerometers and the attitude, alone or corrected by a GPS. The fields are filled from the names of the active
plot's file (`IMU.AccX`, `GyrX`, `xacc`, `acc_x`, the log's roll / pitch / yaw or quaternion, its GPS); check them.
A file with both logged angles and gyros says so beside the attitude's choice - one click integrates the gyros (6DOF);
with the axes set to NED / ENU (no attitude needed) the form says why, and *use the gyros* goes back to body axes. A
solution made here is also offered by the map's *Add an object*, beside the objects found in the files (1.43).

![The end-to-end example's IMU integrated twice: alone it drifts 320 m up by the end; corrected by the GPS it stays on the 6-DOF truth - on the map and in the altitude plot under it](images/63_imu_track.png){ .sv-shot loading=lazy }

To try it: open *Help → Examples → guidance, control and navigation - end to end*, make one solution with *Aiding: None* and one with the GPS on the same map, the file's 6-DOF beside them.

- **Acceleration**: on the body axes - forward-right-down (ArduPilot, PX4) or forward-left-up (ROS) - or already in
  NED / ENU (a simulation's output: then no attitude is needed); m/s² or g. *The acceleration is*: measured by an
  accelerometer (it feels gravity: at rest and level it reads −g on the down axis), the motion's own (a simulation,
  no gravity), or *found by itself* (default: an accelerometer's |a| stays near g) - the message after *Compute*
  says which it took.
- **Attitude**: the log's roll / pitch / yaw or quaternion (body → NED), or **Gyros - 6DOF**: the full 6DOF
  solution - the gyros are integrated into the attitude and the accelerometers, turned by it, into velocity and
  position. It needs the three initial conditions below (attitude, velocity, starting point); the attitude it flew
  on can be made as signals (*Attitude from the gyros*, `ins_att.roll / pitch / yaw`, degrees) and turns the object
  on the map.
- **Aiding**: none (dead reckoning), a GPS position, or a GPS position and velocity. With a GPS, a Kalman filter
  corrects the track at each GPS sample and estimates the accelerometer bias; *Smooth backwards* (default) uses the
  whole recording for every moment (a better track; not what the vehicle knew at the time). Between GPS samples, and
  after the GPS stops, the IMU carries the track. A GPS sample that jumps is left out; the signal's details count them.
  *GPS outage from / to* leaves the GPS out of a stretch on purpose and says how far the IMU alone drifted by its end
  (untick *Smooth backwards* to see the drift as the vehicle would have).
- **Stops** (without a GPS): where the vehicle stands still for at least a second - its acceleration flat at rest
  and the speed since the last stop small, so steady cruising is not taken for a stop - the velocity is held at
  zero and the drift before the stop removed. A car, a person, a robot that stops now and then keeps its track; a
  vehicle that never stops gains nothing.
- **Kalman filter** (with gyros and a GPS): *15 states* (default) - position, velocity, the attitude error, the
  accelerometer bias and the gyro bias: the GPS corrects the attitude too and the gyro bias is found (closed loop:
  the attitude and bias are fed back every few seconds, so a long recording or a large gyro bias stays right); or
  *9 states* - the gyro attitude as it is. *Kalman: initial conditions and noise* (folded) holds the filter's own
  starting values: P0 - how sure each state is at the start (position, velocity, roll / pitch, heading,
  accelerometer and gyro bias), Q - how much the IMU wanders (noise and bias walk of the accelerometers and gyros),
  R - how far a GPS sample may be. Empty fields are chosen by the case: a still start makes the attitude and gyro bias
  surer, a heading found from the GPS less sure than a typed one, levelling while moving less sure than a typed
  roll / pitch.
- **Step and rate**: *Integration step dt (s)* - empty: the IMU's own rate; longer: the IMU is averaged over each
  step first (its velocity and angle change are kept, only the shape inside the step is lost) - much faster on a
  long, fast recording. *Kalman update every (s)* - empty: every GPS sample; longer: one sample per interval (what a
  slower GPS would give). The solution name carries both (`…_dt0.02_kf1s`).
- **Initial conditions** - an integration is only as good as where it starts:
    - *Start at*: the solution starts here (e.g. on the pad), not at the first sample;
    - *Still for the first … s*: the vehicle stands still - this gives the accelerometer (and gyro) bias and levels the
      attitude. Without it, a gyro attitude is levelled from the first samples, which is wrong if the vehicle is
      already accelerating;
    - *Starting point*: typed in (latitude, longitude, altitude) or, with a GPS, its first sample. Without one the
      track is in metres from the start (NED / ENU) and cannot go on a map;
    - *Starting velocity* north / east / down (default at rest; with a GPS velocity, its first sample);
    - with gyros: *starting roll / pitch* (default levelled) and *heading* (with a GPS: found from the turns the GPS
      sees).
- **Make**: the position in NED, ENU, ECEF or LLA, the velocity in NED, ENU, body or ECEF - each a group of three
  derived signals (`ins_pos_ned.N/E/D`...) that update with their files and are kept in sessions - and the track as an
  object on a map or the 3D view (dashed: a navigation solution).

**Comparing solutions.** Each run has a *Solution name* (by default what it was made with: `ins_imu_only`,
`ins_gps`, `ins_gps_15st`, `ins_gps_9st`, `…_filter`), and its signals and object carry it - so the same recording
can be solved with and without the GPS, with 15 or 9 states, smoothed or not, and every solution stays. Without a GPS
the *Starting point* can be *the GPS's first sample* (the GPS is not used to correct), so dead reckoning lands on the
same map. *Add … (the file's own) to compare with* puts the solution already in the file - the vehicle's navigation,
a simulation's truth, else its GPS - on the map as the reference; *Compare…* in the message opens
[Compare objects](GUIDE.md) with it: positions, velocities and angles of every solution against it,
their errors and statistics.

Without aiding, the errors grow fast: an accelerometer bias of 0.01 g is about 50 m after 30 s, and a heading error
turns the whole track. See also the [limitations](limitations.md).

## The trail, several files, points aimed at and the attitude view (2026-12)

- **The trail's length.** A row under the timeline, as in Tacview, for every map of the tab, always there:
  the slider from no trail (left) through the last seconds (log scale, 1 s to the recording's length) to the whole way
  from the start (right) - each track drawn only up to where its object is at the time - the exact seconds typed
  beside it, *The rest faint* behind. **Whole track** (pressed to begin with) draws all of each track, what is still
  ahead too (as the timeline's *Show*); moving the slider leaves it. It holds at once, before Play or any move of the
  time (the objects then stand at the recording's end), and on a track coloured by the modes too. Saved with the maps
  and their templates, and **it goes into the report**: a picture draws the trail set (the rest faint if asked), the
  HTML pages start on it and have the same row under their own time slider.
- **Several files.** *Objects of all N files* beside *+ Object* adds every open file's objects at once, each named with
  its file.
- **Not to scale.** A vehicle is drawn large enough to be seen. Where another object, or a point aimed at, is nearer to it on the screen than
  that, it shrinks towards its true size, so that the gap is what is seen (two sources of one vehicle - its truth and a navigation - do not
  count as two). While anything is larger than it is, the line at the bottom says *Vehicles not to scale*; the report's 3D page does the same.
- **A target.** An object named *target* / *tgt* is drawn as a target (choose another kind in its window). A recording whose first finding is
  a missed target opens on the closest approach; *Fit* shows the whole track.
- **Points aimed at.** A target, an impact point, a waypoint or a commanded position (by name - see
  [Name your signals](naming.md)) whose values hold between steps is drawn as points: each point it held (waypoints
  numbered), the one in force marked (⊕ ⊗ ◆ ◎) with a dashed line from the primary and the distance. One that moves stays
  a track. *+ Object ▸ Advanced… ▸ Drawn as* changes it. Pictures and pages draw them as points.
- **Attitudes in one place.** The plot type *Attitude* (or a map's menu ▸ *Attitudes in one place*): every object at one
  centre, turned only by its roll / pitch / yaw at the time, so differences of attitude are seen at a glance. Drag to
  turn the view, *Behind* / *Side* / *Top* / *3/4*, *Relative to the reference*; a box with each object's angles and its
  differences. Each object is drawn as its own kind (aircraft, UAV, multirotor, missile, ship, vehicle - the icon chosen
  in *+ Object*). Opened on its own, **Use the map's objects (N)** beside *+ Add an object* brings the objects already
  set on the maps. The view is the app's: a report shows the map's 3D view instead.

## A recording in local metres { #local-metres }

Positions in metres from a corner (`x / y / z`, north / east / up) are placed by the origin written for them: a site file, a note above
the table (*origin 47.3921 N 9.6512 E 412 m*), or what you type. The line over the map says whose word it is and has **Where is this
place?** to change it (kept beside the recording). Where the origin's altitude does not fit the ground there, the heights are drawn as they
are written, above the ground at the corner. With no origin at all the track is drawn on a plain ground squared in metres - the side of a
square is written on it - and every distance, error and finding is the same.

**Only x and y, or metres with no origin.** In *+ Add an object* a pair such as `car1.x` / `car1.y` is offered as an object with no height, on the ground. It is not added by itself: an x and a y may be something else. x goes to the
right and y up, as on paper; `north` / `east` and `ned` names are read as they say, and *swap* turns a pair the other way. Neither such a pair nor a local NED / ENU position needs an origin: an empty map becomes a plain ground in metres,
seen from above, close on the tracks. By hand (*Add one by hand…*) the same: the third axis and the origin may stay empty. What has a real place cannot stand on the same map with what has none; there an origin is asked, as before.
**Where is it?** beside the size of a square moves everything on that ground to the real map in one step: the latitude, longitude and height of its (0, 0), and where its up points.

## Where it would come down, and a cut flight continued to the ground { #to-the-ground }

At any moment of a flight one may ask where the vehicle would come down from there. The map's *Tools* ▸ **Where it would come down** (also in the plot's ⋯
and in Ctrl+K) draws it for every object of the map that has a height, at the moment shown - play, or move the time, and it moves. Nothing is asked and
nothing is made: the same press takes it off. It is worked out from how the object moved **until that moment**, the same way for an aircraft, a missile or
a drone (what carries it is read from the track itself), and drawn as an estimate:

- an open ring - **if it goes on as now**. While it comes down steadily: as it sinks now. While it does not: a glide without a motor - as steep as one it
  already had, else a typical one, 10 m ahead for each metre down (6 - 18);
- a full line round it - its band: the point may be anywhere in it. In a turn it is a whole circle;
- a dashed line - as far as it can glide, to any side, without a motor;
- ✕ - **if nothing carries it from now**: a fall with the drag it shows. One that falls already has only this, with its band. One that was seen to stand in
  the air has only this too: no glide is assumed for it.

All of them stand on the ground below (where the app has no ground heights: the height the track started from, and it says so). The box beside it says in one
line how the point was worked out and, in a recording that comes to the ground, **how far the point is from the real landing** - so a flight that
landed tests the estimate by itself. What is not in it is said there too: a turn or a descent still to come; and no motor is assumed. How far it was off in
flights whose landing is known: [limitations](limitations.md).

One vehicle that is on the map by several sources (its truth, its navigation solution, its receiver) gets one answer, the first one's. A car and a ship have
none. An object you do not want it for is hidden with its eye. The report's 3D page shows the same, at the page's time; a PDF or a picture has the two points.

Until 1.64 this command was *Where it would land if it fell now*: only the ✕, as two made signals and an object for each track. In a session saved then they are
there as they were; now they stand on the ground.

A recording that ends in the air (its last altitude more than 10 m above the start, still moving) has its whole fall under the map's
*Tools* (*Predicted: …*) and in Ctrl+K (*The predicted fall on the map*) - it is not drawn by itself: the drag from the model's parameters file beside the recording, the fall as a dashed track on
the map down to the ground below it, and in the report the 6-DOF's section says where and when it lands. It is a prediction for a body with no lift and no
thrust - a vehicle still flying, gliding or under thrust lands elsewhere.

![A glide with the motor stopped, coming down steadily: the ring where it comes down if it goes on as now, its band and as far as it can glide, ✕ if nothing carries it](images/comes_down.png){ .sv-shot loading=lazy }

