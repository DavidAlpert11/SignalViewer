---
name: signalviewer-map
description: Put recordings on a map with Signal Viewer - the objects found in a file (positions in latitude / longitude or local metres with their origin), objects named by their signals or a names file, places (points, lines, areas from KML / GeoJSON / CSV), and export the map as an offline interactive HTML page, a picture (PNG / SVG), a 3D view on the terrain, or KML for Google Earth. Use when the user wants a map, a track, a trajectory, where a vehicle was, or a map to share.
license: MIT
---

# Maps

Find the command as the `signalviewer` skill says. Everything works offline (the map data ships with Signal Viewer).

## Steps

1. **Which objects.** `signalviewer-cli objects FILE --json` - each object found (name, class, frame, origin) and
   why; `--all` also those not drawn by default (a position in metres without an origin, a wrong unit).
2. **An object the names do not tell** - give it by its signals (latitude and longitude in degrees, altitude in
   metres; roll, pitch, yaw for the 3D view):
   `signalviewer-cli map FILE --object "Truck=gps_lat,gps_lon,gps_alt" --out map.html`. To keep it for every tool
   (the app, reports, `compare-objects`), write the names file beside the recording, `<name>.names.json`:
   `{"objects": [{"name": "Truck", "lat": "gps_lat", "lon": "gps_lon", "alt": "gps_alt"}]}` (or `--names FILE`).
3. **The map.** `signalviewer-cli map FILE [--objects "A, B"] --out OUT [--title T] [--places FILE] --json`:
   - `.html` - the live 3D page, opens offline (the terrain, the models with their attitude, a time slider, *From above*):
     send it to anyone;
   - `.png` / `.svg` - a picture of it (`--cursor S`: the objects where they were at that time; `--above`: from straight
     above, north up, with a scale); look at it;
   - `.kml` - Google Earth (a timed track when the recording has real dates).
   `--places`: a `.kml` / `.kmz`, `.geojson` or `.csv` (`name, lat, lon`) of points, lines and areas.
4. **See that it loaded.** Add `--check`: a headless Chrome / Edge opens the page offline, as its reader will, and
   writes what it drew beside it (`map.check.png`) - look at it: the ground, the tracks, the names. Exit 1 when the
   page looks blank or its script failed. (`signalviewer-cli snapshot map.html` does the same for any page.)
5. **Errors between objects** (a navigation against its truth): `signalviewer-compare` (`compare-objects --map-html`).

## Python

```python
import signalviewer as sv
rec = sv.load("drive.csv")
rec.add_object("Truck", lat="gps_lat", lon="gps_lon", alt="gps_alt")
sv.map_html(rec, path="map.html", title="Test drive", places=[{"name": "Gate", "kind": "point", "lat": 32.0, "lon": 34.8}])
sv.scene_html(rec, path="view3d.html"); sv.kml(rec, path="drive.kml"); sv.tacview_csv(rec, folder="tacview")
```

## Try it

```bash
signalviewer-cli objects examples/ardupilot_lanes.csv
signalviewer-cli map examples/ardupilot_lanes.csv --objects "POS, GPS[0]" --out lanes.png --title "Lanes"
signalviewer-cli map examples/ardupilot_lanes.csv --out lanes.html
signalviewer-cli map examples/ardupilot_lanes.csv --out lanes_checked.html --check
```

## Tell the user

Which objects are on the map (and any left out and why), where the file is, and that the HTML page opens offline in
any browser. Offer the 3D view or `signalviewer-show` to open the recording in the app.
