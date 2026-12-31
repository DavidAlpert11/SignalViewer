"""
The map's 3D view outside the app (1.26): a 3D plot of a tab (a Map seen in 3D) in reports, the replay page
and its own offline HTML file. Beside `mapimage.py` (the tiles, credits and words of a map's pages); report.py, the export
route and the Python API call it.

Two outputs from one scene (`scene_data`):
- `render`: a picture (PNG / SVG) drawn by matplotlib - PDF, Word, PNG reports, the CLI; also the page's
  fallback where the browser has no WebGL.
- `build_html`: a live page (report_assets/scene3d.html) drawn by three.js (r159, MIT, embedded - no network):
  the ground (the offline map draped on the bundled terrain), each object's track with a curtain down to the
  ground, its 3D model at the time with its heading, pitch and roll, orbit / zoom / follow, a time slider -
  and, inside a replay or a live report, the page's one time.

The objects come as the app's views fetch them (mapObjects.ts `trackRequest`: a borrowed attitude already
resolved) and are read exactly as the Tacview export reads them (`routes.export.acmi_objects`): altitude by
its reference, angles in degrees. CesiumJS (the app's 3D view) is not used here: it cannot be put in one file.

The scene is local: east / north / up metres around the middle of the tracks (a flat earth - the tracks of a
flight test span kilometres, not hundreds of them).
"""
import base64
import functools
import io
import json
import math
import os
import struct
import textwrap
from typing import Dict, List, Optional, Tuple

import numpy as np

from app.outcomes import of_track
from app import basemap, heights_seen, mapimage
from svcore import aloft
from svcore.decimate import path_thin
from svcore.scenesize import TINT_PX, drawn_px, is_larger, pole_of, reach_of, scene_size, stands_still, whole_tint

R_EARTH = 6378137.0
GRID = 129                     # terrain heights: GRID x GRID over the padded box (and over the far ground)
FAR_MIN, FAR_MAX = 40_000.0, 200_000.0   # P5: the far ground's side (m): 8 x the near side, within these
TEX_PX = 1024                  # the ground picture's longest side
POINTS = 3000                  # a track: at most this many points
ASSETS = os.path.join(os.path.dirname(__file__), "report_assets")
_FRONT = os.path.join(os.path.dirname(__file__), "..", "..", "frontend")
# the app's models: where the app serves them from (SV_DIST in the packaged app), else the source tree
MODEL_DIRS = [d for d in (os.path.join(os.environ["SV_DIST"], "models") if os.environ.get("SV_DIST") else "",
                          os.path.join(_FRONT, "dist", "models"), os.path.join(_FRONT, "public", "models")) if d]
# half the size of each built-in model (m, to its farthest point; test_no_place.py reads the models)
HALF = {"aircraft": 21.14, "drone": 0.71, "uav": 8.62, "ship": 32.41, "vehicle": 2.55, "missile": 2.5, "target": 1.38}
with open(os.path.join(os.path.dirname(os.path.abspath(aloft.__file__)), "error_scale.json"), encoding="utf-8") as _f:
    ERROR_COLORS: List[str] = json.load(_f)["colors"]          # of a gap between two tracks, none to the most: one scale for the app's map and this page
KINDS = ("aircraft", "drone", "uav", "ship", "vehicle", "missile", "target")


# ---- the scene ----------------------------------------------------------------------------------

def sun_position(epoch_s: float, lat: float, lon: float) -> Tuple[float, float]:
    """P9: where the sun is - (azimuth from north, clockwise; elevation above the horizon), degrees - at a
    Unix time over a point. NOAA's low-precision formulas (their "General Solar Position Calculations":
    the fractional year, the equation of time and the declination as Fourier series; within ~0.5°)."""
    import datetime as _dt
    d = _dt.datetime.fromtimestamp(float(epoch_s), tz=_dt.timezone.utc)
    days = 366 if (d.year % 4 == 0 and (d.year % 100 != 0 or d.year % 400 == 0)) else 365
    hour = d.hour + d.minute / 60 + d.second / 3600
    g = 2 * math.pi / days * (d.timetuple().tm_yday - 1 + (hour - 12) / 24)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g) + 0.000907 * math.sin(2 * g)
            - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    tst = hour * 60 + eqt + 4 * lon                      # true solar time, minutes
    ha = math.radians(tst / 4 - 180)
    phi = math.radians(lat)
    cz = max(-1.0, min(1.0, math.sin(phi) * math.sin(decl) + math.cos(phi) * math.cos(decl) * math.cos(ha)))
    zen = math.acos(cz)
    az = math.degrees(math.atan2(math.sin(ha), math.cos(ha) * math.sin(phi) - math.tan(decl) * math.cos(phi))) + 180
    return az % 360, 90 - math.degrees(zen)


def scene_sun(t0: float, lat: float, lon: float) -> Dict:
    """P9: the light of a scene - where the sun was when the recording has real dates (Unix seconds, as
    write_acmi tests them: > 1e9), else a fixed early-afternoon sun (14:00 local solar time at an
    equinox: from the west, as the ground is shaded)."""
    dated = math.isfinite(t0) and t0 > 1e9
    if not dated:
        import datetime as _dt
        noon = _dt.datetime(2026, 3, 20, 12, tzinfo=_dt.timezone.utc).timestamp()
        t0 = noon + 2 * 3600 - lon / 15 * 3600
    az, el = sun_position(t0, lat, lon)
    return {"az": round(az, 2), "el": round(el, 2), "dated": dated}


def _story(objs: List[Dict], sc: Dict, geo: Dict) -> List[Dict]:
    """P10: the Story's moments of this scene alone (no log marks: the live report adds them) - D.story."""
    from svcore.story import moments
    try:
        return moments([{"name": o["name"], "t": o["t"], "lat": o["lat"], "lon": o["lon"], "alt": o["alt"], "ground": None,
                         "roll": o["roll"]} for o in objs if not o.get("hidden")], [],
                       {"primary": sc.get("primary") or geo.get("primary"), "secondary": sc.get("secondary") or geo.get("secondary")},
                       units="imperial" if geo.get("units") == "imperial" else "metric")
    except Exception:                                    # the story is a bonus: never the reason a page fails
        return []


def _enu(lat, lon, lat0: float, lon0: float):
    e = np.radians(np.asarray(lon, dtype=np.float64) - lon0) * R_EARTH * math.cos(math.radians(lat0))
    n = np.radians(np.asarray(lat, dtype=np.float64) - lat0) * R_EARTH
    return e, n


def _course(e: np.ndarray, n: np.ndarray) -> np.ndarray:
    """Direction of travel (degrees from north), held where the object does not move."""
    de, dn = np.gradient(e), np.gradient(n)
    c = np.degrees(np.arctan2(de, dn))
    still = np.hypot(de, dn) < 1e-6
    if still.any() and (~still).any():
        idx = np.where(~still, np.arange(len(c)), 0)
        np.maximum.accumulate(idx, out=idx)
        first = int(np.argmax(~still))
        idx[:first] = first
        c = c[idx]
    return c


def nowhere(store, geo: Dict, objs: List[Dict]) -> bool:
    """A recording in local metres that nothing places: the app's map says so (ground "grid"), or every track was made with its start at
    latitude 0, longitude 0 (svcore/objects: no place). It is on no map: not at sea, not over "coarse heights"."""
    if geo.get("ground") == "grid":
        return True
    ids = [str(o.get("lat") or "") for o in objs]
    if not ids or not all(i.startswith("derived/") for i in ids):
        return False
    try:
        made = [store.derived[i.split("/", 1)[1]].params or {} for i in ids]
    except (KeyError, AttributeError):                    # a store of a test, a signal gone
        return False
    return all(p.get("ref_lat") == 0 and p.get("ref_lon") == 0 for p in made)


def _squares(bounds, step: float, dark: bool, width: int) -> np.ndarray:
    """The plain ground: squares of `step` metres, every fifth line stronger - as the app draws it (components/mapGrid.ts)."""
    s_, w_, n_, e_ = bounds
    k = math.radians(1) * R_EARTH
    W, H = (e_ - w_) * k, (n_ - s_) * k
    px = max(W, H) / width
    c, r = max(2, int(round(W / px))), max(2, int(round(H / px)))
    x, y = w_ * k + (np.arange(c) + 0.5) * px, n_ * k - (np.arange(r) + 0.5) * px
    paper, ink = (np.array(v, dtype=np.float32) for v in (((28, 36, 48), (142, 156, 173)) if dark else ((247, 249, 251), (90, 105, 121))))
    line = np.zeros((r, c), dtype=np.float32)
    for every, a, wide in ((step, 0.3, 1.3), (5 * step, 0.6, 1.8)):
        if every / px < 6:
            continue
        for v, ax in ((x, 0), (y, 1)):
            on = (np.abs((v + every / 2) % every - every / 2) < wide * px / 2) * np.float32(a)
            line = np.maximum(line, on[None, :] if ax == 0 else on[:, None])
    return np.clip(paper + (ink - paper) * line[..., None], 0, 255).astype(np.uint8)


def _ground_image(bounds, base: str, dark: bool, width: int = TEX_PX) -> Tuple[Optional[np.ndarray], set]:
    """The map tiles over `bounds` (s, w, n, e) stitched into one picture, north up, cropped to the box."""
    s_, w_, n_, e_ = bounds
    if base.startswith("grid:"):
        return _squares(bounds, float(base[5:]), dark, width), {"grid"}
    x0, x1, y0, y1 = float(mapimage.mx(w_)), float(mapimage.mx(e_)), float(mapimage.my(n_)), float(mapimage.my(s_))
    maxz = mapimage.max_zoom(base)
    z = max(1, min(maxz, int(math.floor(math.log2(width / ((x1 - x0) * mapimage.TILE))))))
    n = 2 ** z
    tx0, tx1 = int(math.floor(x0 * n)), int(math.floor(x1 * n))
    ty0, ty1 = max(0, int(math.floor(y0 * n))), min(n - 1, int(math.floor(y1 * n)))
    if (tx1 - tx0 + 1) * (ty1 - ty0 + 1) > 64:
        return None, set()
    T = mapimage.TILE
    canvas = np.zeros(((ty1 - ty0 + 1) * T, (tx1 - tx0 + 1) * T, 3), dtype=np.uint8)
    used, got = set(), False
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            data, src = mapimage.tile_bytes(base, dark, z, tx % n, ty)
            if not data:
                continue
            img = mapimage._image(data)
            if img.shape[:2] != (T, T):
                continue
            canvas[(ty - ty0) * T:(ty - ty0 + 1) * T, (tx - tx0) * T:(tx - tx0 + 1) * T] = img
            used.update(src.split("+"))
            got = True
    if not got:
        return None, set()
    px0, px1 = int(round((x0 * n - tx0) * T)), int(round((x1 * n - tx0) * T))
    py0, py1 = int(round((y0 * n - ty0) * T)), int(round((y1 * n - ty0) * T))
    return canvas[py0:max(py1, py0 + 1), px0:max(px1, px0 + 1)], used


def _jpeg(img: np.ndarray, side: int = TEX_PX) -> str:
    from PIL import Image
    im = Image.fromarray(img)
    k = side / max(im.size)
    if k < 1:
        im = im.resize((max(1, int(im.size[0] * k)), max(1, int(im.size[1] * k))), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def _photo(png: bytes) -> str:
    """The still picture inside a page (seen where 3D cannot be drawn), as a JPEG: the ground is like a photo, a third of its PNG."""
    from PIL import Image
    try:
        buf = io.BytesIO()
        Image.open(io.BytesIO(png)).convert("RGB").save(buf, "JPEG", quality=86)
        if buf.tell() < len(png):
            return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except OSError:
        pass
    return "data:image/png;base64," + base64.b64encode(png).decode()


def scene_data(store, spec: Dict) -> Dict:
    """The 3D plot's scene: tracks in local metres with attitude, the terrain grid, the ground pictures."""
    from fastapi import HTTPException
    from app.routes.export import acmi_objects
    sc = spec.get("scene") or {}
    geo = spec.get("geo") or {}
    want = [_as_drawn(store, o) for o in sc.get("objects") or geo.get("objects") or []]
    try:
        raw = acmi_objects([o for o in want if o.get("lat") and o.get("lon")], store)
    except (HTTPException, KeyError) as err:
        raise ValueError(f"A 3D view's object could not be read: {getattr(err, 'detail', err)}") from err
    sizes = {o.get("name"): o.get("size") for o in want}
    reaches = {o.get("name"): o.get("reach") for o in want}        # INS-L: the vehicle's half size (m), where it is known
    hidden = {o.get("name") for o in want if o.get("hidden")}      # P6
    looks = {o.get("name"): o.get("track") for o in want}
    refs = {o.get("name"): o.get("altRef") for o in want if o.get("alt")}
    grounded = {o.get("name") for o in want if o.get("aim") == "impact" and not o.get("alt")}      # IMP-1: where something comes down is on the ground
    measured = {o.get("name") for o in want if o.get("cls") in ("truth", "navigation", "receiver")}
    models: Dict[str, Tuple[Dict, Optional[str]]] = {str(o.get("name")): (o["model"], o.get("run")) for o in want if o.get("model") and not o.get("aim")}
    grid = nowhere(store, geo, [o for o in want if o.get("lat")])
    paper = grid and not sc.get("relief")                     # XY-1: a drawing on a plain ground - close on the tracks, from above
    objs: List[Dict] = []
    for o in raw:
        t, lat, lon, alt = (np.asarray(o[k], dtype=np.float64) for k in ("t", "lat", "lon", "alt"))
        lon = np.where((lon > 180) & (lon <= 360), lon - 360, lon)       # a longitude given as 0..360
        ok = np.isfinite(t) & np.isfinite(lat) & np.isfinite(lon) & (np.abs(lat) <= 90) & (np.abs(lon) <= 180)
        if np.isfinite(alt).any():                                       # a height it has, lost for a while: not on the ground meanwhile
            has = np.flatnonzero(np.isfinite(alt))
            ok &= np.isfinite(alt) | (np.arange(len(t)) < has[0]) | (np.arange(len(t)) > has[-1])
        if ok.sum() < 2:
            continue
        gone = np.cumsum(~ok)[ok]                                        # (grows over the rows without a place: the track is cut there)
        cols = [t[ok], lat[ok], lon[ok], np.where(np.isfinite(alt[ok]), alt[ok], np.nan)]
        for r in ("roll", "pitch", "yaw"):
            cols.append(np.asarray(o[r], dtype=np.float64)[ok] if o[r] is not None else np.full(int(ok.sum()), np.nan))
        cut = np.flatnonzero(np.diff(gone) > 0)
        keep = np.union1d(path_thin(cols[1:4], POINTS), np.r_[cut, cut + 1])
        d = [c[keep] for c in cols]
        objs.append({"name": o["name"], "color": o["color"] or "#3d8bfd", "kind": o["kind"] if o["kind"] in KINDS else "aircraft",
                     "size": float(sizes.get(o["name"]) or 26), "reach": reaches.get(o["name"]) or None,
                     "track": looks.get(o["name"]) if looks.get(o["name"]) in ("dash", "points") else None, "t": d[0], "lat": d[1], "lon": d[2], "alt": d[3],
                     "cuts": np.searchsorted(keep, cut),                # after which of its points it has no place until the next one
                     "roll": d[4], "pitch": d[5], "yaw": d[6], "own": o["yaw"] is not None, "hidden": o["name"] in hidden, "paper": paper, "one_of": o["name"] in measured,
                     "own_model": _own_model(store, *models[o["name"]]) if o["name"] in models else None})
        objs[-1]["still"] = objs[-1]["own_model"] is not None and stands_still(objs[-1])      # a building: at its true size, always (as the app's map)
    _setpoints(objs)
    if not objs:
        raise ValueError("The 3D view has no object with a position to draw.")
    shown = [o for o in objs if not o["hidden"]] or objs       # P6: the box (Fit) leaves hidden objects out
    lat_all = np.concatenate([o["lat"] for o in shown])
    lon_all = np.concatenate([o["lon"] for o in shown])
    box = mapimage._padded((float(lat_all.min()), float(lon_all.min()), float(lat_all.max()), float(lon_all.max())), frac=0.45,
                          min_m=float(geo.get("minSpan") or (10.0 if paper else 3000.0)))        # IN9: a small site (a structure) asks for a near box
    s_, w_, n_, e_ = box
    lat0, lon0 = (s_ + n_) / 2, (w_ + e_) / 2
    # the terrain: heights above sea level, north row first, west to east (as the picture's pixels)
    glat = np.linspace(n_, s_, GRID)
    glon = np.linspace(w_, e_, GRID)
    LA, LO = np.meshgrid(glat, glon, indexing="ij")
    near_side = max(float(_enu(s_, e_, lat0, lon0)[0] - _enu(s_, w_, lat0, lon0)[0]), float(_enu(n_, w_, lat0, lon0)[1] - _enu(s_, w_, lat0, lon0)[1]))
    H = np.asarray(basemap.ground_at(LA.ravel(), LO.ravel(), step_m=near_side / (GRID - 1)), dtype=np.float64).reshape(GRID, GRID)
    if grid or not np.isfinite(H).any():
        H = np.zeros_like(H)
    H = np.where(np.isfinite(H), H, np.nanmin(H))
    # P5: the ground to the horizon - a square around the same centre, 8 x the near side (40 to 200 km),
    # under the near one; fog hides its edge
    far_side = float(min(FAR_MAX, max(8 * near_side, FAR_MIN)))
    dlat = math.degrees(far_side / 2 / R_EARTH)
    dlon = math.degrees(far_side / 2 / (R_EARTH * max(0.05, math.cos(math.radians(lat0)))))
    far_box = (lat0 - dlat, lon0 - dlon, lat0 + dlat, lon0 + dlon)
    FL, FO = np.meshgrid(np.linspace(lat0 + dlat, lat0 - dlat, GRID), np.linspace(lon0 - dlon, lon0 + dlon, GRID), indexing="ij")
    HF = np.asarray(basemap.ground_at(FL.ravel(), FO.ravel(), step_m=far_side / (GRID - 1)), dtype=np.float64).reshape(GRID, GRID)
    HF = np.where(np.isfinite(HF), HF, float(np.nanmin(H))) if not grid else np.zeros_like(HF)
    cur = geo.get("cursor", sc.get("cursor"))
    for o in objs:
        e, n = _enu(o["lat"], o["lon"], lat0, lon0)
        got, steps = basemap.ground_and_step(o["lat"], o["lon"])
        if grid:
            got, steps = np.zeros(len(o["lat"])), np.full(len(o["lat"]), np.nan)
        o["step"] = float(np.nanmax(steps)) if np.isfinite(steps).any() else None       # how far apart the heights under it are: what is read over them says so
        g = np.asarray(got, dtype=np.float64)
        g = np.where(np.isfinite(g), g, float(np.median(H)))
        u = g.copy() if o["name"] in grounded else np.where(np.isfinite(o["alt"]), o["alt"], g + 2.0)
        if not np.isfinite(o["yaw"]).any():
            o["yaw"] = _course(e, n)                      # no angles at all: it points along its course
        o.update(e=e, n=n, u=u, g=g)
        # what its heights were recorded above, and where that is: the page says the recording's own number (Globe3D: ObjState.rec)
        has = np.flatnonzero(np.isfinite(o["alt"]))
        o["ref"] = refs.get(o["name"]) if refs.get(o["name"]) in ("home", "agl") and not grid else "msl"
        o["base"] = float(g[has[0]]) if o["ref"] == "home" and len(has) else 0.0
        o["at"] = len(o["t"]) - 1 if cur is None else int(np.clip(np.searchsorted(o["t"], float(cur)), 0, len(o["t"]) - 1))
        if cur is not None and o["at"] - 1 in o["cuts"] and float(cur) < o["t"][o["at"]]:
            o["at"] -= 1                                  # (inside a hole: at the last place there was)
    E0, N0 = _enu(s_, w_, lat0, lon0)
    E1, N1 = _enu(n_, e_, lat0, lon0)
    # P7: the places inside the far ground - local metres; a point at its height (else the ground), a line /
    # an area 2 m over the ground under each vertex
    places = []
    for p in mapimage.page_places(geo):
        pts = p.get("points") or [[p["lat"], p["lon"]]]
        la, lo = np.asarray([q[0] for q in pts], dtype=np.float64), np.asarray([q[1] for q in pts], dtype=np.float64)
        if not ((np.abs(la - lat0) <= dlat) & (np.abs(lo - lon0) <= dlon)).any():
            continue
        e, n = _enu(la, lo, lat0, lon0)
        g = np.asarray(basemap.ground_at(la, lo), dtype=np.float64)
        g = np.where(np.isfinite(g), g, float(np.median(H)))
        u = np.full(len(g), float(p["alt"])) if (p["kind"] == "point" and p.get("alt") is not None) else g + (0.0 if p["kind"] == "point" else 2.0)
        places.append({**p, "e": e, "n": n, "u": u, "g": g, "tris": _solid(p, e, n, g)})
    by_name = {str(w.get("name")): w for w in want}
    _layers(store, objs, want, sc, lat0, lon0)
    _outcomes(store, objs, want, str(sc.get("primary") or shown[0]["name"]))
    if sc.get("comesDown"):
        _coming_down(store, objs, want, lat0, lon0, grid)
    if not sc.get("partsStill"):                          # (the map's Tools: the parts stand still)
        _moving(store, objs, want)
    seen: Dict = next((o for o in objs if o["name"] == sc.get("primary")), shown[0])
    # WA-7 / the map's Tools: the curtain to the ground and the attitude along the track, each its own choice - as the app's
    # map has them by itself (Globe3D.tsx, globe/relief.ts): the outlines only when asked, the curtain only from the side unless asked or turned off;
    # `relief`: a run the app opened itself - the picture framed from the track's side
    # M1: ... and in the free view of a vehicle that was off the ground (`auto`); never by itself of one that drives (globe/heights.ts curtainByItself)
    curtain, along = sc.get("curtain"), bool(sc.get("attitudeTrack"))
    said = heights_seen.seen([_with_holes(o, by_name.get(o["name"]) or {}) for o in objs if not o["hidden"]], seen["name"], grid)
    auto = curtain is None and bool(said["aloft"].get(seen["name"])) and seen["kind"] not in aloft.DRIVES
    relief = _relief(seen) if curtain or auto or along or sc.get("relief") else None
    if relief:
        falls = curtain is True or auto or curtain is None and bool(sc.get("relief")) and seen["kind"] not in aloft.DRIVES
        relief = {"drops": relief["drops"] if falls else [], "ground": relief["ground"] if falls else [], "top": relief["top"] if falls else [], "auto": auto, "craft": relief["craft"] if along else [],
                  "side": relief["side"] if sc.get("relief") else None, "curtain": curtain is True}
    base, squares = str(geo.get("base") or "offline"), 0.0
    if grid:                                             # about eight squares across the track: 1, 2 or 5 times a power of ten
        far_, w8 = max(float(E1 - E0), float(N1 - N0)) / 1.9 / 8, 0.0
        w8 = 10.0 ** math.floor(math.log10(max(far_, 1e-3)))
        squares = min((q * w8 for q in (1, 2, 5, 10)), key=lambda v: abs(math.log(v / max(far_, 1e-3))))
        base = f"grid:{squares:g}"
    plain = base.replace("+photo", "")
    base = base if grid or plain in mapimage.ATTRIB or mapimage._mine(plain) else "offline"
    return {"title": spec.get("title") or "", "lang": spec.get("lang") or "en", "objects": objs, "profile": bool(sc.get("profile")), "origin": (lat0, lon0), "bounds": box,
            "extent": (float(E0), float(E1), float(N0), float(N1)), "heights": H, "cursor": cur, "base": base, "paper": paper,
            "far": {"bounds": far_box, "extent": (-far_side / 2, far_side / 2, -far_side / 2, far_side / 2), "heights": HF},
            "step": None if grid else max([o["step"] for o in shown if o["step"]], default=basemap.step_at(lat0, lon0)), "squares": squares, "places": places, "size": scene_size(shown, places), "relief": relief, "said": [] if sc.get("clean") else _heights_said(said, objs, lat0, lon0, grid, str(geo.get("units") or "metric"), str(spec.get("lang") or "en")), **mapimage.page_look(geo), **mapimage.page_trail(geo),
            "story": _story(objs, sc, geo),
            "sun": scene_sun(float(cur) if cur is not None else float(min(float(o["t"][0]) for o in objs)), lat0, lon0),
            "follow": sc.get("follow"), "eventNames": bool(sc.get("eventNames")), "brief": sc.get("brief") if isinstance(sc.get("brief"), dict) else None, "primary": sc.get("primary"), "secondary": sc.get("secondary"),
            "aspect": min(3.0, max(0.5, float(sc["aspect"]))) if isinstance(sc.get("aspect"), (int, float)) else None,
            "above": bool(sc.get("above", paper or spec.get("mode") == "geo")),      # a map saved flat by an older version: seen from above
            "camera": sc.get("camera") if sc.get("camera") in ("free", "centre") else None}


def _with_holes(o: Dict, w: Dict) -> Dict:
    """An object as heights_seen reads it: an empty row in each hole, no height where none was recorded."""
    t, lat, lon, alt = _cut(o, slice(None), o["t"], o["lat"], o["lon"], o["alt"])
    return {**o, "id": o["name"], "t": t, "lat": lat, "lon": lon, "alt": alt if w.get("alt") else None, "ref": w.get("altRef")}


def _over_words(lang: str) -> Dict[str, str]:
    return dict(STRINGS["he" if lang == "he" else "en"]["over"])          # type: ignore[arg-type]


def _heights_said(said: Dict, objs: List[Dict], lat0: float, lon0: float, plain: bool, units: str, lang: str) -> List[Dict]:
    """The highest point and the crossings in words, as the app's map writes them (globe/heights.ts), in the scene's metres."""
    from svcore.story import _said, fmt_dist
    W, color = STRINGS["he" if lang == "he" else "en"], {o["name"]: o["color"] for o in objs}

    def far(m: float, step: Optional[float]) -> str:             # (whole metres or feet, as the app's map: a tenth is not known)
        ft = units == "imperial"
        near = _said(f"{m / 0.3048:.0f} ft" if ft else f"{m:.0f} m", lang) if abs(m) < (1852 if ft else 1000) else fmt_dist(m, units, lang)
        return ("≈ " if (step or 0) > basemap.COARSE_M else "") + near
    out: List[Dict] = []

    def put(kind: str, lat: float, lon: float, h: float, text: List[str], who: str) -> None:
        e, n = _enu(np.array([lat]), np.array([lon]), lat0, lon0)
        out.append({"kind": kind, "e": round(float(e[0]), 1), "n": round(float(n[0]), 1), "u": round(h, 1), "text": text, "color": color[who]})
    p = said["peak"]
    if p:
        put("peak", p["lat"], p["lon"], p["h"], [str(W["peakPlain" if plain else "peakOver"]).format(h=far(p["over"], p["step"]))], p["id"])
    for k, c in enumerate(said["crossings"]):
        over = all(q["over"] is not None and q["over"] >= 0 for q in c["of"])      # (one under the ground known here: above the sea, both)
        text = [f"{q['id']} · {far(q['over'] if over else q['h'], c['step'])}" for q in c["of"]]
        text[1] += " " + str(W["overPlain"] if plain else _over_words(lang)["agl" if over else "msl"])
        if said["left"] and k == len(said["crossings"]) - 1:
            text.append(str(W["crossMore"]).format(n=said["left"]))
        put("cross", c["lat"], c["lon"], c["of"][0]["h"], text, c["of"][0]["id"])
    return out


def _apart(o: Dict, q: Dict) -> float:
    """How far two tracks are from each other most of the time (the median, m); infinite when they share no time."""
    if len(q["t"]) < 2:
        return math.inf
    lat, lon, alt = (np.interp(o["t"], q["t"], q[k], left=np.nan, right=np.nan) for k in ("lat", "lon", "alt"))
    e, n = _enu(o["lat"], o["lon"], float(o["lat"][0]), float(o["lon"][0]))
    e2, n2 = _enu(lat, lon, float(o["lat"][0]), float(o["lon"][0]))
    d = np.sqrt((e - e2) ** 2 + (n - n2) ** 2 + np.nan_to_num(np.asarray(o["alt"]) - alt) ** 2)
    return float(np.nanmedian(d)) if np.isfinite(d).sum() > 2 else math.inf


def _one_vehicle(o: Dict, q: Dict) -> bool:
    """One vehicle by two sources, as the app's map has it (components/globe/tracks.ts useKinds, mayBeOne)."""
    if o.get("paper") and not (o.get("one_of") and q.get("one_of")):
        return False
    return _apart(o, q) < (100 if o.get("one_of") and q.get("one_of") else 20)


def _setpoints(objs: List[Dict]) -> None:
    """A "target" that goes where the vehicle goes (under 20 m from it most of the time) is where it was told to be, not something flown at: the
    vehicle's own shape, as the app's map draws it - a ball there would cover it."""
    for o in objs:
        for q in objs if o["kind"] == "target" else []:
            if q["kind"] == "target":
                continue
            if _apart(o, q) < 20:
                o["kind"], o["reach"] = q["kind"], q["reach"]
                break


def _as_drawn(store, o: Dict) -> Dict:
    """An object with the kind nobody chose for it ("aircraft" by default, or none): as the app's map draws it - one rule
    (sites.vehicle_drawn). The app sends what it shows."""
    rid = str(o.get("run") or str(o.get("lat") or "").split("/", 1)[0])
    if o.get("kind") not in (None, "", "aircraft") or o.get("kindSet") or not rid:
        return o
    from app.sites import vehicle_drawn
    try:
        d = vehicle_drawn(store, rid, str(o.get("lat") or ""), str(o.get("name") or ""))
    except (KeyError, AttributeError):                    # a made signal's object, a store of a test
        return o
    return {**o, "kind": d["kind"], "run": rid, **({"model": d["model"]} if d.get("model") and not o.get("model") else {}),
            **({"reach": d["reach"]} if d["reach"] and not o.get("reach") else {})}


def _own_model(store, m: Dict, rid: Optional[str]) -> Optional[Dict]:
    """The person's own 3D file of a vehicle (svcore/vehicle_model.py) unpacked for the page; None: it cannot be read - the
    built-in model of its kind is drawn, and the app has said why."""
    from svcore.vehicle_model import MOST_PAGE, made
    try:
        folders = store.folders_of(rid) if hasattr(store, "folders_of") else ()
        got = made(m, folders, MOST_PAGE)
        return {**_unpacked(got["glb"]), "size": got["size"], "nodes": got["parts"], "still": _triangles(_unpacked(made(m, folders, 4000)["glb"]))}
    except (ValueError, OSError, TypeError, struct.error):
        return None


def _triangles(m: Dict) -> Tuple[np.ndarray, List[Optional[str]]]:
    """A packed model as triangles (M, 3, 3) - its nose, up, right - and each one's colour (None: the object's)."""
    tris, cols = [], []
    for q in m["parts"]:
        p = np.frombuffer(base64.b64decode(q["p"]), "<i2").reshape(-1, 3) * q["k"]
        x, y, z, w = q["q"]
        r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        t = (p @ r.T + np.asarray(q["at"]))[np.frombuffer(base64.b64decode(q["i"]), "<u2").reshape(-1, 3)]
        tris.append(t)
        cols += [None if q["tint"] else q["color"]] * len(t)
    return np.concatenate(tris), cols


def moving_of(store, rid: str, kind: str, t: np.ndarray) -> List[Dict]:
    """WA-14: the vehicle's moving parts at the times `t`, from this recording's own signals (svcore/moving.py)."""
    from svcore import moving
    lr = store.get(rid)
    names = [n for n, sg in lr.run.signals.items() if not sg.labels and getattr(sg, "loaded", True)]
    return moving.turned(names, lambda n: store.signal(f"{rid}/{n}"), kind, t, lambda n: lr.run.signals[n].unit or "")


def _moving(store, objs: List[Dict], want: List[Dict]) -> None:
    """The recording's own vehicle: an object with an attitude, or the only one of its recording (a car's GPS)."""
    by_name = {str(w.get("name")): w for w in want}
    runs = [str(w.get("run") or str(w.get("lat") or "").split("/", 1)[0]) for w in want if not w.get("aim")]
    for o in objs:
        w = by_name.get(o["name"]) or {}
        rid = str(w.get("run") or str(w.get("lat") or "").split("/", 1)[0])
        o["moving"] = []
        if rid and not w.get("aim") and (any(w.get(k) for k in ("roll", "pitch", "yaw", "qw")) or runs.count(rid) == 1):
            try:
                o["moving"] = [q for q in moving_of(store, rid, o["kind"], o["t"]) if not o.get("own_model") or q["node"] in o["own_model"]["nodes"]]
            except (KeyError, ValueError):                # the model then stands still: never the page's end
                pass


def _layers(store, objs: List[Dict], want: List[Dict], sc: Dict, lat0: float, lon0: float) -> None:
    """RP 6: what the app's map draws over the tracks, for the page - each object's track coloured by a state (a
    colour per value, with its key) or a value (a colour scale), a point aimed at (its mark and the points it held),
    the log's events on the track (modes, warnings, errors) and two signals (north, east) as arrows along it.
    Each is a bonus: a signal that cannot be read leaves that layer out, never the page."""
    from app.heightprofile import vectors_along
    from svcore.analysis import align_to
    by_name = {str(w.get("name")): w for w in want}
    for o in objs:
        w = by_name.get(o["name"]) or {}
        o["aim"] = w.get("aim") if w.get("aim") in mapimage.AIM_MARK else None
        o["aimFrom"] = w.get("aimFrom") if o["aim"] else None
        mode, sig = w.get("trackColor"), w.get("colorSig")
        if mode in ("state", "value") and isinstance(sig, str) and sig:
            try:
                ts, ys = store.signal(sig)
                v = align_to(o["t"], np.asarray(ts, dtype=np.float64), np.asarray(ys, dtype=np.float64), "hold" if mode == "state" else "linear")
                if np.isfinite(v).any():
                    o["cmode"], o["cval"] = mode, v
                    o["cname"] = sig.split("/", 1)[-1]
                    if mode == "state":
                        labels = store.labels(sig) or {}
                        seen: List[float] = []
                        for x in v[np.isfinite(v)]:
                            if float(x) not in seen:
                                seen.append(float(x))
                                if len(seen) >= 24:
                                    break
                        o["ckey"] = [[x, labels.get(int(x), f"{x:g}") if float(x).is_integer() else f"{x:g}"] for x in seen]
            except (KeyError, ValueError):
                pass
        vn, ve = w.get("vecN"), w.get("vecE")
        if vn and ve and w.get("lat") and w.get("lon"):
            try:
                t, la = store.signal(w["lat"])
                _, lo = store.signal(w["lon"])
                t = np.asarray(t, dtype=np.float64)
                def on(sid: str) -> np.ndarray:
                    ts, ys = store.signal(sid)
                    return align_to(t, np.asarray(ts, dtype=np.float64), np.asarray(ys, dtype=np.float64), "linear")
                vv = vectors_along(t, np.asarray(la, dtype=np.float64), np.asarray(lo, dtype=np.float64), on(vn), on(ve), None, 40)
                e, n = _enu(vv["lat"], vv["lon"], lat0, lon0)
                u = np.interp(np.asarray(vv["t"], dtype=np.float64), o["t"], o["u"])
                o["vec"] = {"e": e, "n": n, "u": u, "vn": np.asarray(vv["vn"], dtype=np.float64), "ve": np.asarray(vv["ve"], dtype=np.float64),
                            "max": float(vv["max"] or 0)}
            except (KeyError, ValueError, TypeError):
                pass
        o["events"] = []
        run = str(w.get("lat") or "").split("/", 1)[0]
        if sc.get("events", True) and run and hasattr(store, "log_info"):
            info = store.log_info(run) or {}
            off = float(info.get("timeOffset") or 0.0)
            for ev in info.get("events") or []:
                kind = "mode" if ev.get("kind") == "mode" else ev.get("level") if ev.get("level") in ("error", "warning") else None
                te = float(ev.get("t", math.nan)) + off
                if kind and math.isfinite(te) and o["t"][0] <= te <= o["t"][-1] and len(o["events"]) < 200:
                    o["events"].append({"t": te, "kind": kind, "text": str(ev.get("text") or "")[:60]})
        if not any(ev["kind"] == "mode" for ev in o["events"]):     # a log says its modes itself: never twice
            o["events"] += [{"t": float(a), "kind": "mode", "text": str(b)[:60]} for a, b in list(w.get("states") or []) if o["t"][0] <= float(a) <= o["t"][-1]]


DOWN_WORDS = {
    "en": {"title": "Where it would come down", "point": "if it goes on as now", "cross": "if nothing carries it from now",
           "sinks": "as it sinks now: {g} m ahead for each metre down ({r})", "own": "not coming down: a glide as it had before, {g} m ahead for each metre down ({r})",
           "typical": "not coming down: a typical glide, {g} m ahead for each metre down ({r}) - its own is not known",
           "drag": "nothing carries it: it falls, with the drag it shows", "noDrag": "nothing carries it: it falls, no drag seen yet",
           "pushed": "nothing carries it, a motor still pushes it: the fall if the motor stops now", "hovered": "it stood in the air before, so no glide is assumed: only the ✕",
           "ground": "on the ground", "unknown": "not enough of its motion yet", "landed": "{d} from where it really landed", "impact": "{d} from where it really hit the ground",
           "lines": "Full line: the point may be anywhere in it. Dashed: as far as it can glide.",
           "note": "An estimate: it goes on as now - a turn or a descent still to come is not in it. No motor is assumed."},
    "he": {"title": "איפה ירד לקרקע", "point": "אם ימשיך כמו עכשיו", "cross": "אם שום דבר לא מחזיק אותו מעכשיו",
           "sinks": "כמו שהוא יורד עכשיו: {g} מ׳ קדימה על כל מטר ירידה ({r})", "own": "לא יורד עכשיו: גלישה כמו שכבר הייתה לו, {g} מ׳ קדימה על כל מטר ירידה ({r})",
           "typical": "לא יורד עכשיו: גלישה רגילה, {g} מ׳ קדימה על כל מטר ירידה ({r}) - שלו לא ידועה",
           "drag": "שום דבר לא מחזיק אותו: הוא נופל, עם הגרר שרואים", "noDrag": "שום דבר לא מחזיק אותו: הוא נופל, גרר עוד לא נראה",
           "pushed": "שום דבר לא מחזיק אותו ומנוע עוד דוחף: הנפילה אם המנוע ייעצר עכשיו", "hovered": "הוא כבר עמד באוויר, ולכן לא מניחים גלישה: רק ה־✕",
           "ground": "על הקרקע", "unknown": "עוד אין מספיק מהתנועה שלו", "landed": "{d} מהמקום שבו באמת נחת", "impact": "{d} מהמקום שבו באמת פגע בקרקע",
           "lines": "קו מלא: הנקודה יכולה להיות בכל מקום בתוכו. קו מקווקו: עד לאן יוכל לגלוש.",
           "note": "הערכה: הוא ממשיך כמו עכשיו - פנייה או ירידה שעוד יבואו לא נכללות. לא מניחים מנוע."}}


# (as many moments as the app's map asks for: one more rarely known would say another distance at the same time)
def _coming_down(store, objs: List[Dict], want: List[Dict], lat0: float, lon0: float, flat: bool) -> None:
    """IMP-2: where each object would come down from each moment (`down`), as the app's map draws it (components/globe/comesDown.ts): the
    answers of /api/objects/estimate, in the scene's metres; one for each vehicle. A bonus, as the layers."""
    from fastapi import HTTPException
    from app.routes.objects import EstimateRequest, _estimate
    by_name = {str(w.get("name")): w for w in want}
    done: List[Dict] = []
    for o in objs:
        w = by_name.get(o["name"]) or {}
        if o.get("hidden") or o.get("aim") or o["kind"] in ("vehicle", "ship") or not w.get("alt") or any(_one_vehicle(q, o) for q in done):
            continue
        vel = w.get("vel") or []
        try:
            r = _estimate(EstimateRequest(lat=w["lat"], lon=w["lon"], alt=w["alt"], kind=o["kind"], points=1500, velocity=vel if len(vel) == 3 and all(vel) else None,
                                          angleUnit=w["angleUnit"] if w.get("angleUnit") in ("deg", "rad") else None, **{k: w.get(k) for k in ("yaw", "qw", "qx", "qy", "qz")}))
        except (HTTPException, KeyError, ValueError):
            continue
        if not r["t"]:
            continue
        done.append(o)

        def place(p: Dict) -> List[Optional[List[float]]]:
            la, lo = (np.array([math.nan if v is None else v for v in p[k]], dtype=np.float64) for k in ("lat", "lon"))
            e, n = _enu(la, lo, lat0, lon0)
            g = np.zeros(len(la)) if flat else np.asarray(basemap.ground_at(np.nan_to_num(la, nan=lat0), np.nan_to_num(lo, nan=lon0)), dtype=np.float64)
            return [[round(float(a), 1), round(float(b), 1), round(float(c), 1)] if math.isfinite(a + b + c) else None for a, b, c in zip(e, n, g)]
        how = [{"falls": h, "sinks": "sinks", "holds": h}.get(s, s) for s, h in zip(r["state"], r["how"])]
        b, g_ = r["band"], r["glide"]
        o["down"] = {"t": r["t"], "how": how, "glide": [[g_["mid"][i], g_["low"][i], g_["high"][i]] for i in range(len(how))], "point": place(r["point"]), "cross": place(r["cross"]),
                     "band": [None if b["far"][i] is None else [b[k][i] for k in ("near", "far", "bearing", "half")] for i in range(len(how))], "area": r["area"],
                     "off": r["landing"]["off"] if r["landing"] else None, "end": r["landing"]["kind"] if r["landing"] else None}


def _outcomes(store, objs: List[Dict], want: List[Dict], primary: str) -> None:
    """PT-1: what became of each point aimed at (on the point's object: `done`, by the points it held) and how a recording ended (`end`) -
    app/outcomes.py, the app's map's own answer. A bonus, as the layers: what cannot be read is left out."""
    by_name = {str(w.get("name")): w for w in want}
    for o in objs:
        w = by_name.get(o["name"]) or {}
        if o.get("aim") or o.get("track") or not (w.get("lat") and w.get("lon")):
            continue
        aims = [a for a in objs if a.get("aim") in ("target", "waypoint", "command") and (a.get("aimFrom") or primary) == o["name"]]
        try:
            got = of_track(store, w["lat"], w["lon"], w.get("alt"), [{"id": a["name"], "role": a["aim"], **{k: by_name[a["name"]].get(k) for k in ("lat", "lon", "alt")}} for a in aims])
        except Exception:
            continue
        for a in aims:
            first = np.flatnonzero(np.r_[True, (np.diff(a["lat"]) != 0) | (np.diff(a["lon"]) != 0)])
            done: List[Optional[Dict]] = [None] * len(first)
            for p in got["points"]:
                k = np.flatnonzero((np.abs(a["lat"][first] - p["lat"]) < 1e-5) & (np.abs(a["lon"][first] - p["lon"]) < 1e-5))
                if p["id"] == a["name"] and len(k) and p["state"] != "open" and p["t"] is not None and len(first) <= 60:
                    done[int(k[0]) if done[int(k[0])] is None else int(k[-1])] = {k_: p.get(k_) for k_ in ("state", "pass", "t", "target", "last")}
            if any(done):
                a["done"] = done
        e = got["end"]
        if e and e["kind"] != "landed":
            o["end"] = {"kind": e["kind"], "t": e["t"], "by": e["by"], "up": e.get("up"), "text": str(e.get("text") or "")[:60],
                        "v": round(math.hypot(e.get("speed") or 0.0, e.get("sink") or 0.0))}


def _turned(yaw: float, pitch: float, roll: float, f, right, up):
    """A vehicle's own axes (its nose, right, up; radians) as east, north, up: roll + = the right wing down, pitch + = the nose up."""
    r1, u1 = right * math.cos(roll) + up * math.sin(roll), -right * math.sin(roll) + up * math.cos(roll)
    f2, u2 = f * math.cos(pitch) - u1 * math.sin(pitch), f * math.sin(pitch) + u1 * math.cos(pitch)
    return f2 * math.sin(yaw) + r1 * math.cos(yaw), f2 * math.cos(yaw) - r1 * math.sin(yaw), u2


OUTLINE: List[List[Tuple[float, float, float]]] = [[(1, 0, 0), (-.8, .8, 0), (-.4, 0, 0), (-.8, -.8, 0), (1, 0, 0)], [(-.4, 0, 0), (-.9, 0, .45), (-.8, 0, 0)]]   # as the app's relief.ts


def _relief(o: Dict) -> Optional[Dict]:
    """WA-9: a track read in space, as the app's map draws it (frontend/src/relief.ts): a curtain down to the ground, the
    line on the ground under it and the craft's outline along the way with its yaw, pitch and roll - evenly along the
    DISTANCE, not the time. Metres, {drops, ground, craft: lines}; `side`: the direction (east, north) it is best seen from."""
    e, n, u = o["e"], o["n"], o["u"]
    way = np.r_[0.0, np.cumsum(np.hypot(np.diff(e), np.diff(n)))]
    if not way[-1] > 0:
        return None
    low = np.minimum(o["g"] + 1.0, u)
    def every(k: int) -> np.ndarray:
        return np.unique(np.clip(np.searchsorted(way, (np.arange(k) + 0.5) / k * way[-1]), 0, len(e) - 1))
    drops = [[[e[i], n[i], u[i]], [e[i], n[i], low[i]]] for i in every(48) if u[i] - low[i] > 1]
    way_at = every(400)
    stretch = np.searchsorted(o["cuts"], way_at, side="left")                     # (no line on the ground where it has no place)
    ground = [[[e[i], n[i], low[i]] for i in way_at[stretch == k]] for k in np.unique(stretch)]
    craft: List[List[List[float]]] = []
    size = max(1.0, float(np.hypot(np.ptp(e), np.ptp(n))) * 0.011)
    if o.get("own"):
        for i in every(8):
            if not np.isfinite(o["yaw"][i]):
                continue
            y, p, r = (math.radians(float(v[i])) if np.isfinite(v[i]) else 0.0 for v in (o["yaw"], o["pitch"], o["roll"]))
            for part in OUTLINE:
                pts = []
                for f, right, up in part:
                    de, dn, du = _turned(y, p, r, f, right, up)
                    pts.append([e[i] + size * de, n[i] + size * dn, u[i] + size * du])
                craft.append(pts)
    # across its longest direction, from the south: the map keeps its north up there
    _val, vec = np.linalg.eigh(np.cov(np.vstack([e, n])))
    side = vec[:, 0] if vec[1, 0] <= 0 else -vec[:, 0]
    top = [[float(u[i]) for i in way_at[stretch == k]] for k in np.unique(stretch)]
    return {"drops": drops, "ground": ground, "top": top, "craft": craft, "side": [float(side[0]), float(side[1])]}


def _cut(o: Dict, part: slice, *cols: np.ndarray) -> List[np.ndarray]:
    """The points of a track to draw as a line, broken where the object has no place (its `cuts`)."""
    k = np.arange(len(o["t"]))[part]
    at = np.flatnonzero(np.isin(k[:-1], o["cuts"])) + 1
    return [np.insert(np.asarray(c, dtype=np.float64)[part], at, np.nan) for c in cols]


def _alone(o: Dict) -> np.ndarray:
    """Which points of a track have no place before nor after them: no line reaches them, they are drawn as dots."""
    n, cuts = len(o["t"]), o["cuts"]
    return np.asarray([i for i in {*cuts, *(cuts + 1)} if (i in cuts or i == n - 1) and (i - 1 in cuts or i == 0)], dtype=int)


def _placed(o: Dict, t: float) -> float:
    """Where on its track something at `t` is drawn: inside a hole, at the last place there was."""
    k = int(np.searchsorted(o["t"], t, side="right")) - 1
    return float(o["t"][k]) if k in o["cuts"] else t


# ---- the picture ----------------------------------------------------------------------------------

SOLID_TRIS = 12000             # a place's solid in the scene: at most this many triangles (a finer mesh is thinned)


def _solid(p: Dict, e: np.ndarray, n: np.ndarray, g: np.ndarray) -> Optional[np.ndarray]:
    """IN9: a place that is a solid, as triangles (M, 3, 3) of east / north / up metres in the scene - an area with a
    top (a body: its walls and its two caps, from its base or the ground) or a point with a 3D model (svcore/mesh.py,
    its origin at the place). None: a flat place, or a model that cannot be read (the place is then drawn as a point)."""
    if p["kind"] == "area" and p.get("top") is not None and len(e) >= 3:
        lo = float(p["alt"]) if p.get("alt") is not None else float(np.min(g))
        hi = float(p["top"])
        k = len(e)
        ce, cn = float(np.mean(e)), float(np.mean(n))
        tris = []
        for i in range(k):
            j = (i + 1) % k
            a, b = (e[i], n[i]), (e[j], n[j])
            tris += [[(*a, lo), (*b, lo), (*b, hi)], [(*a, lo), (*b, hi), (*a, hi)],
                     [(ce, cn, hi), (*a, hi), (*b, hi)], [(ce, cn, lo), (*b, lo), (*a, lo)]]
        return np.asarray(tris, dtype=np.float64)
    m = p.get("model")
    if p["kind"] == "point" and isinstance(m, dict) and m.get("file"):
        try:
            from svcore import mesh as mesh_mod
            v, f = mesh_mod.load_cached(str(m["file"]))
            v = mesh_mod.place(v, float(m.get("heading") or 0.0), float(m.get("scale") or 1.0), str(m.get("up") or "z"))
        except (ValueError, OSError):
            return None
        if len(f) > SOLID_TRIS:
            f = f[:: int(math.ceil(len(f) / SOLID_TRIS))]
        base = float(p["alt"]) if p.get("alt") is not None else float(g[0])
        return v[f] + np.array([float(e[0]), float(n[0]), base])
    return None


def _exaggeration(sd: Dict) -> float:
    """Heights drawn this many times: enough that a flight over flat ground still shows its climb."""
    E0, E1, N0, N1 = sd["extent"]
    span = max(E1 - E0, N1 - N0)
    lo = min(float(sd["heights"].min()), min(float(np.nanmin(o["u"])) for o in sd["objects"]))
    hi = max(float(sd["heights"].max()), max(float(np.nanmax(o["u"])) for o in sd["objects"]))
    dz = max(hi - lo, 1.0)
    if any(p.get("tris") is not None for p in sd.get("places") or []):
        return 1.0                                     # a structure keeps its true shape
    return float(min(10.0, max(1.0, round(0.18 * span / dz))))


def _frame(sd: Dict, aspect: Optional[float] = None) -> Tuple[float, float, float, float]:
    """The ground a picture shows (east from, to, north from, to; metres): the shown tracks and the places among them, with a
    margin - a 200 m flight and a 200 km one fill it alike. `aspect` (seen from above): as wide as the page is."""
    shown = [o for o in sd["objects"] if not o.get("hidden")] or sd["objects"]
    E0, E1, N0, N1 = sd["extent"]
    e, n = (np.concatenate([o[q] for o in shown] + [p[q] for p in sd.get("places") or []
                                                   if E0 <= float(np.mean(p["e"])) <= E1 and N0 <= float(np.mean(p["n"])) <= N1]) for q in ("e", "n"))
    m = 0.2 * max(float(np.ptp(e)), float(np.ptp(n)), 100.0)
    e0, e1, n0, n1 = float(e.min()) - m, float(e.max()) + m, float(n.min()) - m, float(n.max()) + m
    if aspect:
        w, h = max(e1 - e0, (n1 - n0) * aspect), max(n1 - n0, (e1 - e0) / aspect)
        ce, cn = (e0 + e1) / 2, (n0 + n1) / 2
        e0, e1, n0, n1 = ce - w / 2, ce + w / 2, cn - h / 2, cn + h / 2
    return e0, e1, n0, n1


def render(sd: Dict, fmt: str = "png", theme: str = "light", scale: float = 1.0, size=(9.0, 6.0), above: Optional[bool] = None) -> bytes:
    """The 3D scene as a picture: the ground (map draped on the terrain), tracks with their shadow, the objects
    at the cursor with their names, a north arrow, the height scale and the attribution. `above` (absent: as the scene
    asks): seen from straight above, north up, with a scale bar."""
    from app.report import _pyplot
    plt = _pyplot()
    from matplotlib import patheffects
    if sd.get("aspect"):                               # as wide as the place it is shown in
        size = (size[0], size[0] / sd["aspect"])
    dark = theme == "dark"
    ink, paper = ("#e6edf3", "#151b23") if dark else ("#1f2a36", "#ffffff")
    fig = plt.figure(figsize=size, dpi=int(110 * scale), facecolor=paper)
    ax = fig.add_axes((0, 0, 1, 1), projection="3d", computed_zorder=False)   # the ground under the tracks, always
    ax.set_facecolor(paper)
    ax.set_axis_off()
    E0, E1, N0, N1 = sd["extent"]
    above = bool(sd.get("above")) if above is None else above
    ex = 1.0 if above else _exaggeration(sd)
    # the ground: a coarser grid (matplotlib draws one polygon per cell), coloured from the map picture
    k = 49 if fmt == "svg" else 193 if above else 97                    # (an SVG holds every cell as a path of its own)
    ri0, ri1, ci0, ci1 = 0.0, 1.0, 0.0, 1.0            # the part of the ground drawn, as shares of its box
    site = not above and any(q.get("tris") is not None for q in sd.get("places") or [])    # IN9: a structure - the near box, no poles
    rel = sd.get("relief")
    aside = bool(rel and rel["side"])                  # framed from the track's side
    if not site:                                       # WA-9: the track fills the picture - the ground round it only
        f0, f1, g0, g1 = _frame(sd, size[0] / size[1] if above else None)
        ci0, ci1 = ((v - E0) / (E1 - E0) for v in (f0, f1))        # (past the box's edge: its last height goes on)
        ri0, ri1 = ((N1 - v) / (N1 - N0) for v in (g1, g0))
    rows, cols = np.linspace(ri0, ri1, k), np.linspace(ci0, ci1, k)
    Es, Ns = E0 + cols * (E1 - E0), N1 - rows * (N1 - N0)
    g_ = np.arange(GRID) / (GRID - 1)
    across = np.vstack([np.interp(cols, g_, row) for row in sd["heights"]])
    Hs = np.vstack([np.interp(rows, g_, c) for c in across.T]).T
    E0, E1, N0, N1 = float(Es[0]), float(Es[-1]), float(Ns[-1]), float(Ns[0])
    EE, NN = np.meshgrid(Es, Ns)
    s_, w_, n_, e_ = sd["bounds"]
    box = (n_ - ri1 * (n_ - s_), w_ + ci0 * (e_ - w_), n_ - ri0 * (n_ - s_), w_ + ci1 * (e_ - w_))
    img, used = _ground_image(box, sd["base"], dark, 1024 if fmt == "svg" else 1500)
    if img is None:
        img = np.broadcast_to(np.array([140, 158, 128] if not dark else [51, 61, 56], dtype=np.uint8), (8, 8, 3))
    marks: List[Tuple[float, float, float, str]] = []
    names: List[Tuple[float, float, float, str]] = []
    for o in sd["objects"]:
        if o.get("hidden"):
            continue                                   # P6: a hidden object is not drawn
        a, z = o["at"], o["u"] * ex
        lw = scale * sd.get("trackWidth", 2.5) / 2.5
        if sd.get("names", True) and not aside:        # (several solutions end at one place: the legend names them) P8: Names on the Map
            names.append((o["e"][a], o["n"][a], z[a], o["name"]))
        if o.get("aim"):                               # N10: a point aimed at - what it held, faint, and the one in force by its kind
            keep = np.r_[True, (np.diff(o["e"]) != 0) | (np.diff(o["n"]) != 0)]
            if keep.sum() > 60:                        # (one that moves all the time is a path, not points held)
                ax.plot(*_cut(o, slice(None), o["e"], o["n"], z), color=o["color"], lw=0.8 * lw, alpha=0.6, zorder=2.3)
            else:
                ax.scatter(o["e"][keep], o["n"][keep], z[keep], s=22 * scale * scale, facecolors="none", edgecolors=o["color"], alpha=0.6, zorder=3, depthshade=False)
            ax.scatter([o["e"][a]], [o["n"][a]], [z[a]], s=70 * scale * scale, c=paper, marker=mapimage.AIM_MARK[o["aim"]], edgecolors=o["color"], linewidths=1.8 * scale,
                       zorder=5, depthshade=False, label=o["name"])
            continue
        if o.get("down"):                              # IMP-2: where it would come down from here - an open ring if it goes on as now, ✕ if nothing carries it
            w, k = o["down"], int(np.searchsorted(o["down"]["t"], o["t"][a] + 1e-6, side="right")) - 1
            for q, face, mk in ((w["point"], "none", "o"), (w["cross"], o["color"], "x")):
                p = q[k] if k >= 0 else None
                if p is None or (mk == "o" and w["how"][k] in ("drag", "noDrag", "pushed")) or not (sd["extent"][0] <= p[0] <= sd["extent"][1] and sd["extent"][2] <= p[1] <= sd["extent"][3]):
                    continue                           # (a point further than the picture: not at its edge)
                ax.plot([o["e"][a], p[0]], [o["n"][a], p[1]], [z[a], p[2] * ex], color=o["color"], lw=0.9 * scale, ls="--", zorder=4)
                ax.scatter([p[0]], [p[1]], [p[2] * ex], s=60 * scale * scale, facecolors=face, **({"edgecolors": o["color"]} if mk == "o" else {}), marker=mk, linewidths=1.8 * scale, zorder=5, depthshade=False,
                           label=f"{o['name']}: {DOWN_WORDS['he' if sd['lang'] == 'he' else 'en']['point' if mk == 'o' else 'cross']}")
        tr = mapimage.trail_slice(o["t"], a, sd.get("tail"))    # the trail set in the app: only that part, the rest faint if asked
        if sd.get("tail") is not None and sd.get("tailGhost"):
            ax.plot(*_cut(o, slice(None), o["e"], o["n"], z), color=o["color"], lw=1.0 * scale, alpha=0.3, zorder=2)
        # each track by its look, so that none hides another: a receiver's points under the lines, a solution dashed over the
        # solid line of its truth
        if o["track"] == "points":
            ax.plot(*_cut(o, tr, o["e"], o["n"], z), color="white", lw=1.0 * scale, alpha=0.85, zorder=2.35)       # (one thin light line under them)
            ax.plot(o["e"][tr], o["n"][tr], z[tr], color=o["color"], ls="none", marker="o", ms=2.2 * lw, mew=0, alpha=0.9, zorder=2.4, label=o["name"])
        else:
            ax.plot(*_cut(o, tr, o["e"], o["n"], o["g"] * ex + 1), color="#000000", alpha=0.25, lw=1.0 * scale, zorder=2)
            ax.plot(*_cut(o, tr, o["e"], o["n"], z), color=o["color"], lw=1.8 * lw, ls=(0, (4, 2.5)) if o["track"] == "dash" else "-",
                    path_effects=None if o["track"] == "dash" else [patheffects.withStroke(linewidth=1.8 * lw + 1.6 * scale, foreground="white", alpha=0.85)],
                    zorder=3.1 if o["track"] == "dash" else 3, label=o["name"])
        one = _alone(o)
        one = one[(one >= (tr.start or 0)) & (one < (len(o["t"]) if tr.stop is None else tr.stop))]
        if len(one):
            ax.scatter(o["e"][one], o["n"][one], z[one], s=9 * scale * scale, c=o["color"], linewidths=0, zorder=3.2, depthshade=False)
        ax.plot([o["e"][a], o["e"][a]], [o["n"][a], o["n"][a]], [o["g"][a] * ex, z[a]], color=o["color"], lw=0.8 * scale, alpha=0.6, zorder=3)
    if rel:                                            # WA-9: the picture reads in space as the page does
        c0 = next((o["color"] for o in sd["objects"] if o["name"] == sd.get("primary")), sd["objects"][0]["color"])
        falls = rel["curtain"] or rel["auto"] and not above
        if falls:                                      # M1: the cloth between the track and the ground
            from mpl_toolkits.mplot3d.art3d import Poly3DCollection
            quads = [[(g0[0], g0[1], g0[2] * ex), (g1[0], g1[1], g1[2] * ex), (g1[0], g1[1], h1 * ex), (g0[0], g0[1], h0 * ex)]
                     for low, high in zip(rel["ground"], rel["top"]) for g0, g1, h0, h1 in zip(low, low[1:], high, high[1:])]
            if quads:
                ax.add_collection3d(Poly3DCollection(quads, facecolors=c0, edgecolors="none", alpha=0.16, zorder=2.45))
        for line, col, wid, al in ([(x, c0, .7, .45) for x in rel["drops"]] + [(x, c0, .9, .7) for x in rel["ground"]] if falls else []) + [(x, c0, .9, .85) for x in rel["craft"]]:
            if not len(line):
                continue
            q = np.asarray(line, dtype=np.float64)
            ax.plot(q[:, 0], q[:, 1], q[:, 2] * ex, color=col, lw=wid * scale, alpha=al, zorder=2.6)
    for o in sd["objects"]:
        for ev in (o.get("events") or []) if not o.get("hidden") else []:
            when = _placed(o, float(ev["t"]))
            at = [float(np.interp(when, o["t"], o[k])) for k in ("e", "n", "u")]
            ax.scatter([at[0]], [at[1]], [at[2] * ex], s=26 * scale * scale, c={"error": "#e5534b", "warning": "#f2a93b"}.get(ev["kind"], "#4f8cff"), edgecolors=paper, zorder=5, depthshade=False)
            marks.append((at[0], at[1], at[2] * ex, ev["text"]))
    for q in sd.get("said") or []:                      # M1: the highest point; where two cross, which is the higher - from above, where heights are not seen
        if q["kind"] == "peak" or above:
            ax.scatter([q["e"]], [q["n"]], [q["u"] * ex], s=22 * scale * scale, c="white", edgecolors=q["color"], linewidths=1.6 * scale, zorder=5.2, depthshade=False)
            marks.append((q["e"], q["n"], q["u"] * ex, "\n".join(_page_words(x, sd.get("lang") == "he") for x in q["text"])))
    pole = 0.0 if site or above else pole_of(sd["size"])
    for p in sd.get("places") or []:                    # P7
        if not site and not (E0 <= float(np.mean(p["e"])) <= E1 and N0 <= float(np.mean(p["n"])) <= N1):
            continue                                    # outside the ground shown
        pc = p.get("color") or "#d29922"
        if p.get("tris") is not None:                   # IN9: a body / a 3D model - its faces, lit from the north-west
            tr = p["tris"]
            if len(tr) > 4000:
                tr = tr[:: int(math.ceil(len(tr) / 4000))]
            _lit(ax, tr, tr * np.array([1.0, 1.0, ex]), [p.get("color") or "#8b949e"], 2.2)
            if p.get("name") and p["kind"] == "area":
                names.append((float(np.mean(p["e"])), float(np.mean(p["n"])), float(tr[:, :, 2].max()) * ex + pole, p["name"]))
            continue
        if p["kind"] == "point":
            if pole:
                ax.plot([p["e"][0]] * 2, [p["n"][0]] * 2, [p["g"][0] * ex, p["u"][0] * ex + pole], color=pc, lw=0.9 * scale, zorder=3)
            ax.scatter([p["e"][0]], [p["n"][0]], [p["u"][0] * ex + pole], s=30 * scale * scale, c=pc, marker="v", edgecolors=paper, zorder=5, depthshade=False)
        else:
            closed = p["kind"] == "area"
            ax.plot(list(p["e"]) + ([p["e"][0]] if closed else []), list(p["n"]) + ([p["n"][0]] if closed else []),
                    list(p["u"] * ex) + ([p["u"][0] * ex] if closed else []), color=pc, lw=1.4 * scale, zorder=2.5)
        names.append((p["e"][0], p["n"][0], p["u"][0] * ex + pole, p["name"]))
    zs = np.concatenate([sd["heights"].ravel() if site else Hs.ravel()] + [o["u"] for o in sd["objects"]]) * ex
    ax.set_xlim(E0, E1); ax.set_ylim(N0, N1); ax.set_zlim(float(zs.min()), float(zs.max()) + 1)
    if site:                                           # a structure fills the picture, seen from lower
        tz = np.concatenate([q["tris"][:, :, 2].ravel() for q in sd["places"] if q.get("tris") is not None]) * ex
        ax.set_zlim(float(min(zs.min(), tz.min())), float(max(zs.max(), tz.max())) + 1)
        zs = np.concatenate([zs, tz])
    ax.set_box_aspect((E1 - E0, N1 - N0, max(1.0, float(zs.max() - zs.min()))), zoom=1.7 if site else 1.0)
    if above:
        ax.set_proj_type("ortho")
        ax.view_init(elev=90, azim=-90)
        wide = size[0] / size[1]                       # (its square: the page's width, else the ground is cut at the page's height)
        ax.set_position((0, (1 - wide) / 2, 1, wide) if wide > 1 else ((1 - 1 / wide) / 2, 0, 1 / wide, 1))
        corners = np.array([ax.transAxes.inverted().transform(_on_page(ax, e, n, float(zs.min()))) for e, n in ((E0, N0), (E1, N1))])
        ax.set_box_aspect((E1 - E0, N1 - N0, max(1.0, float(zs.max() - zs.min()))), zoom=1.04 / float(np.max(corners[1] - corners[0])))
    else:
        if not site:                                   # its square is cut at its own edges: larger than the page, so nothing is
            ax.set_position((-0.3, -0.36, 1.6, 1.6))
        ax.view_init(elev=24 if site or aside else 34, azim=math.degrees(math.atan2(rel["side"][1], rel["side"][0])) if rel and aside and not site else -62)
        if not site:                                   # a small flight high over the ground is not cut at the page's edge: from further
            way = [(o["e"][i], o["n"][i], o["u"][i] * ex) for o in sd["objects"] if not o.get("hidden") for i in np.linspace(0, len(o["t"]) - 1, 60).astype(int)]
            for zoom in (1.0, 0.8, 0.65, 0.5, 0.4, 0.3):
                ax.set_box_aspect((E1 - E0, N1 - N0, max(1.0, float(zs.max() - zs.min()))), zoom=zoom)
                on = fig.transFigure.inverted().transform([_on_page(ax, *q) for q in way])
                if on.min() > 0.03 and on.max() < 0.97:
                    break
    _drape(fig, ax, img, (E0, E1, N0, N1), Hs * ex)
    larger = _vehicles(ax, sd, ex, max(E1 - E0, N1 - N0), paper, scale)       # (after the view is set: their size is one on the page)
    _names(fig, ax, names, marks, ink, paper, scale)
    leg = fig.legend(*ax.get_legend_handles_labels(), loc="upper left", fontsize=8 * scale, framealpha=0.85, facecolor=paper, edgecolor="none")
    for txt in leg.get_texts():
        txt.set_color(ink)
    behind = {"facecolor": paper, "alpha": 0.75, "edgecolor": "none", "pad": 1.5}
    # the credits keep to the right two thirds, on as many lines as they need; the scale has the left
    att = "\n".join(textwrap.wrap(" · ".join(a for a in (mapimage.attribution(s) for s in sorted(used or {"offline"})) if a), int(size[0] * 11.5)))
    fig.text(0.995, 0.006, att, ha="right", va="bottom", fontsize=6 * scale, color=ink, bbox=behind)
    fig.text(0.008, 0.01, f"heights x{ex:g}" if ex > 1 else "", ha="left", va="bottom", fontsize=7 * scale, color=ink, bbox=behind)
    if sd.get("squares"):
        from app.report import _bidi
        fig.text(0.995, 0.006, _bidi(_nowhere_words(sd, sd.get("lang") or "en")), ha="right", va="bottom", fontsize=7.5 * scale, color=ink, bbox=behind)
    W = STRINGS.get(sd.get("lang") or "en", STRINGS["en"])
    said = " · ".join(str(W[k]) for k, on in (("drawnGround", sd["base"].startswith("land")), ("notToScale", larger)) if on)
    if said:                                             # on the picture itself: it is copied without what is written round it
        from app.report import _bidi
        fig.text(0.5, 0.055, _bidi(said), ha="center", va="bottom", fontsize=8.5 * scale, color=ink, bbox=behind, zorder=20)
    _north(fig, ax, (E0, E1, N0, N1, float(zs.min())), ink, paper, scale)
    if above:
        _scale_bar(fig, (E1 - E0) / 1.04, ink, paper, scale)
    if sd.get("title") and not aside:                    # a report's plot has its title over it already: not twice
        fig.text(0.5, 0.985, sd["title"], ha="center", va="top", fontsize=11 * scale, color=ink, fontweight="bold", bbox=behind)
    buf = io.BytesIO()
    fig.savefig(buf, format=fmt, facecolor=paper)
    plt.close(fig)
    return buf.getvalue()


def _drape(fig, ax, img: np.ndarray, box: Tuple[float, float, float, float], H: np.ndarray) -> None:
    """The ground under the scene: the map's picture laid over the heights `H` (rows from the north), point by point from the farthest
    to the nearest - as sharp as the picture is (matplotlib's own surface was a mosaic of a hundred cells across)."""
    from scipy.ndimage import map_coordinates
    from mpl_toolkits.mplot3d import proj3d
    e0, e1, n0, n1 = box
    ax.apply_aspect()                                              # (its box as it will be drawn)
    W, Hh = int(round(fig.bbox.width)), int(round(fig.bbox.height))
    m = int(min(2200, max(600, 1.5 * W)))
    u = (np.arange(m) + 0.5) / m
    r, c = np.meshgrid(u, u, indexing="ij")
    z = map_coordinates(H, (r * (H.shape[0] - 1), c * (H.shape[1] - 1)), order=1, mode="nearest", output=np.float32)
    col = img[np.minimum((r * img.shape[0]).astype(int), img.shape[0] - 1), np.minimum((c * img.shape[1]).astype(int), img.shape[1] - 1)]
    x, y, d = proj3d.proj_transform((e0 + c * (e1 - e0)).ravel(), (n1 - r * (n1 - n0)).ravel(), z.ravel(), ax.get_proj())
    pts = ax.transData.transform(np.column_stack([x, y]))
    px, py = np.floor(pts[:, 0]).astype(int), np.floor(pts[:, 1]).astype(int)
    ok = (px >= 0) & (px < W - 1) & (py >= 0) & (py < Hh - 1)
    order = np.flatnonzero(ok)[np.argsort(d[ok])[::-1]]
    out = np.zeros((Hh, W, 4), dtype=np.uint8)
    q = np.concatenate([col.reshape(-1, 3), np.full((m * m, 1), 255, dtype=np.uint8)], axis=1)[order]
    for a, b in ((1, 1), (1, 0), (0, 1), (0, 0)):                  # (a point fills the pixel beside it too: no holes on a near slope)
        out[py[order] + a, px[order] + b] = q
    under = fig.add_axes((0, 0, 1, 1), zorder=-1)
    under.imshow(out, origin="lower", extent=(0, W, 0, Hh), aspect="auto", interpolation="nearest")
    under.set_axis_off()
    ax.patch.set_alpha(0)


def _lit(ax, true: np.ndarray, drawn: np.ndarray, colours: List[str], zorder: float) -> None:
    """Triangles as a solid lit from the north-west (`true`: their shape with no exaggeration; a colour for all, or one each)."""
    from matplotlib.colors import to_rgb
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    nrm = np.cross(true[:, 1] - true[:, 0], true[:, 2] - true[:, 0])
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    lit = 0.55 + 0.45 * np.abs(nrm @ np.array([-0.4, 0.5, 0.77]))
    ax.add_collection3d(Poly3DCollection(drawn, facecolors=np.clip(lit[:, None] * np.array([to_rgb(c) for c in colours]), 0, 1), edgecolors="none", zorder=zorder))


def _vehicles(ax, sd: Dict, ex: float, span: float, paper: str, scale: float) -> bool:
    """Every vehicle at its moment, by the size rule of the app's map and the page (scenesize.drawn_px); True: one is larger than it is."""
    shown = [o for o in sd["objects"] if not o.get("hidden")]
    k = 96 / ax.figure.dpi
    spots = [np.array([o["e"][o["at"]], o["n"][o["at"]], o["u"][o["at"]] * ex]) for o in shown]
    on = [np.array(_on_page(ax, *c)) * k for c in spots]
    larger = False
    for i, o in enumerate(shown):
        if o.get("aim"):
            continue
        per_m = max(math.dist(on[i], np.array(_on_page(ax, *(spots[i] + d))) * k) for d in np.eye(3) * span / 100) / (span / 100)
        mine = [j == i or not q.get("aim") and _one_vehicle(o, q) for j, q in enumerate(shown)]        # (all its sources at one size: sceneSize.ts gapOf)
        gap = min([math.dist(on[k_], on[j]) for j in range(len(shown)) if not mine[j] for k_ in range(len(shown)) if mine[k_]], default=math.inf)
        if o.get("own_model"):                         # the person's own model, at its size or as large as is seen
            true = 2 * float(np.linalg.norm(o["own_model"]["still"][0].reshape(-1, 3), axis=1).max()) * per_m
            px = true if o.get("still") else drawn_px(0.1 * span * per_m, true, gap)
            _draw_own(ax, o, o["at"], spots[i][2], 0.0 if o.get("still") else px / 2 / per_m)
        else:                                          # a dot: under what the rule leaves a vehicle beside another already
            true, dot = 2 * reach_of(HALF[o["kind"]], sd["size"], o.get("reach")) * per_m, 40 * scale * scale
            px = math.sqrt(dot) * 96 / 72
            ax.scatter(*([v] for v in spots[i]), s=dot, c=o["color"], edgecolors=paper, linewidths=1.2 * scale, zorder=5, depthshade=False)
        larger = larger or is_larger(px, true)
    return larger


def _draw_own(ax, o: Dict, a: int, z: float, least: float) -> None:
    """A person's own model in the still picture, turned as the vehicle is at that moment; at least `least` metres to its edge."""
    from matplotlib.colors import to_hex, to_rgb
    tris, cols = o["own_model"]["still"]
    yaw, pitch, roll = (math.radians(float(o[k][a])) if np.isfinite(o[k][a]) else 0.0 for k in ("yaw", "pitch", "roll"))
    k = max(1.0, least / max(float(np.linalg.norm(tris.reshape(-1, 3), axis=1).max()), 1e-9))
    t = np.stack(_turned(yaw, pitch, roll, tris[..., 0] * k, tris[..., 2] * k, tris[..., 1] * k), axis=-1) + np.array([o["e"][a], o["n"][a], z])
    # from far the whole body in the object's colour, as on the map (its size here: across its sphere, in screen pixels)
    c0 = np.array([o["e"][a], o["n"][a], z])
    r = float(np.linalg.norm(t.reshape(-1, 3) - c0, axis=1).max())
    p0 = _on_page(ax, *c0)
    px = 2 * max(math.dist(p0, _on_page(ax, *(c0 + d))) for d in np.eye(3) * r) * 96 / ax.figure.dpi
    own = np.array(to_rgb(o["color"]))
    far = whole_tint(px)
    mixed = {c: to_hex((1 - far) * np.array(to_rgb(c)) + far * own * (0.45 + 0.55 * max(to_rgb(c)))) for c in set(cols) if c}
    _lit(ax, t, t, [mixed[c] if c else o["color"] for c in cols], 5)


def _on_page(ax, x: float, y: float, z: float) -> Tuple[float, float]:
    """Where a point of the scene is on the page (pixels)."""
    from mpl_toolkits.mplot3d import proj3d
    a, b = ax.transData.transform(proj3d.proj_transform(x, y, z, ax.get_proj())[:2])
    return float(a), float(b)


def _north(fig, ax, box: Tuple[float, float, float, float, float], ink: str, paper: str, scale: float) -> None:
    """The arrow to the north, bottom right over the credits, as the picture is turned."""
    e0, e1, n0, n1, z = box
    c, d = (e0 + e1) / 2, (n1 - n0) / 10
    a, b = np.array(_on_page(ax, c, (n0 + n1) / 2, z)), np.array(_on_page(ax, c, (n0 + n1) / 2 + d, z))
    v = (b - a) / max(float(np.hypot(*(b - a))), 1e-9) * 17 * scale * fig.dpi / 72
    W, H = fig.bbox.width, fig.bbox.height
    m = np.array([W - 30 * scale * fig.dpi / 72, 46 * scale * fig.dpi / 72])
    fig.add_artist(_arrow((m - v / 2) / (W, H), (m + v / 2) / (W, H), ink, scale))
    at = (m + v * 0.95) / (W, H)
    fig.text(at[0], at[1], "N", color=ink, fontsize=8.5 * scale, fontweight="bold", ha="center", va="center",
             bbox={"facecolor": paper, "alpha": 0.6, "edgecolor": "none", "pad": 0.8})


def _arrow(a, b, ink: str, scale: float):
    from matplotlib.patches import FancyArrowPatch
    return FancyArrowPatch(tuple(a), tuple(b), arrowstyle="-|>", mutation_scale=11 * scale, color=ink, lw=1.5 * scale, zorder=21)


def _scale_bar(fig, across: float, ink: str, paper: str, scale: float) -> None:
    """Seen from above every metre is the same: a bar of a round length (`across`: the page's width in metres)."""
    from matplotlib.lines import Line2D
    L = mapimage._scale_len(across / 5)
    fig.add_artist(Line2D([0.02, 0.02 + L / across], [0.025, 0.025], color=ink, lw=2.5 * scale, zorder=21))
    fig.text(0.02, 0.034, f"{L / 1000:g} km" if L >= 1000 else f"{L:g} m", color=ink, fontsize=8 * scale, va="bottom",
             bbox={"facecolor": paper, "alpha": 0.7, "edgecolor": "none", "pad": 1})


def _page_words(text: str, rtl: bool) -> str:
    from app.report import _bidi
    return str(_bidi(text, rtl))


def _names(fig, ax, names, marks, ink: str, paper: str, scale: float) -> None:
    """The names on the picture, none over another: `names` that stand at one spot (several solutions of one vehicle) are one
    line, "a · b · c"; each to the right of its mark, else a little lower or higher. `marks` (the events) come after them."""
    fig.canvas.draw()
    near = 12 * fig.dpi / 72
    spots: List[Tuple[float, float, List[str]]] = []
    for x, y, z, text in names:
        px, py = _on_page(ax, float(x), float(y), float(z))
        same = next((q for q in spots if math.hypot(q[0] - px, q[1] - py) < near), None)
        if same is None:
            spots.append((px, py, [text]))
        elif text not in same[2]:
            same[2].append(text)
    every = [(px, py, " · ".join(t[:4]) + (f" +{len(t) - 4}" if len(t) > 4 else "")) for px, py, t in spots]
    every += [(*_on_page(ax, x, y, z), text) for x, y, z, text in marks]
    taken: List[Tuple[float, float, float, float]] = []
    W, H = fig.bbox.width, fig.bbox.height
    for px, py, text in every:
        pt = scale * fig.dpi / 72
        rows = text.split("\n")
        w, line, off = (max(len(x) for x in rows) * 4.2 + 6) * pt, 11.5 * pt, 7 * pt
        h = line * len(rows)
        left = px - off - w if px + off + w > W and px - off - w > 0 else px + off         # at the right edge: on the other side of its mark
        for k in (0, -1, 1, -2, 2, -3, 3):
            box = (left, py + k * h, left + w, py + (k + 1) * h)
            if box[1] < 0 or box[3] > H or any(box[0] < q[2] and box[2] > q[0] and box[1] < q[3] and box[3] > q[1] for q in taken):
                continue
            taken.append(box)
            fig.text(box[0] / W, (box[1] + line * .3) / H, text, color=ink, fontsize=7.5 * scale, zorder=20,
                     bbox={"facecolor": paper, "alpha": .7, "edgecolor": "none", "pad": 1})
            break


# ---- the live page --------------------------------------------------------------------------------

def _b64(a: np.ndarray, kind: str) -> str:
    return base64.b64encode(np.asarray(a).astype(kind).tobytes()).decode()


@functools.lru_cache(maxsize=None)
def model(kind: str) -> Optional[Dict]:
    """The app's 3D model of a kind (frontend/public/models/<kind>.glb) as triangles: parts of
    {node: the moving part it is of ("base": none; svcore/moving.py), at: its hinge, q: how the hinge's axes are turned, color, rough, metal,
    tint: drawn in the object's colour (the material "accent") or not} and, packed for the page (base64), p: positions in `k` metres (int16),
    n: normals (int8), a: the contact shadow (uint8, one a point; "" without), i: indices (uint16).
    A .glb is a JSON header and one binary block - read with struct / numpy, no glTF library."""
    path = next((p for p in (os.path.join(d, f"{kind}.glb") for d in MODEL_DIRS) if os.path.exists(p)), "")
    try:
        with open(path, "rb") as f:
            return _unpacked(f.read())
    except (OSError, KeyError, IndexError, ValueError, struct.error):
        return None                                   # a missing / unreadable model: the page draws a dart


def _unpacked(b: bytes) -> Dict:
    """A .glb of these conventions as `model` says."""
    jl = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + jl])
    bin_ = b[20 + jl + 8:]
    types = {5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8}
    sizes = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}

    def acc(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        off = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        dt = types[a["componentType"]]
        n = a["count"] * sizes[a["type"]]
        return np.frombuffer(bin_, dtype=dt, count=n, offset=off)
    parts = []
    where = [(n, prim) for n in j["nodes"] if "mesh" in n for prim in j["meshes"][n["mesh"]]["primitives"]]
    for node, prim in where:
        mat = j.get("materials", [{}])[prim.get("material", 0)] if j.get("materials") else {}
        pbr = mat.get("pbrMetallicRoughness") or {}
        col = np.array((pbr.get("baseColorFactor") or [1, 1, 1, 1])[:3], dtype=np.float64)
        col = np.where(col <= 0.0031308, col * 12.92, 1.055 * np.power(col, 1 / 2.4) - 0.055)          # the file's colours are linear
        at = prim["attributes"]
        p, nn = acc(at["POSITION"]), acc(at["NORMAL"])
        shade = acc(at["COLOR_0"])[::4] if "COLOR_0" in at else np.zeros(0, np.uint8)
        k = float(np.abs(p).max()) / 32000 or 1.0
        parts.append({"node": node.get("name") or "", "at": node.get("translation") or [0, 0, 0], "q": node.get("rotation") or [0, 0, 0, 1], "k": k,
                      "p": _b64(np.round(p / k), "<i2"), "n": _b64(np.round(nn * 127), "i1"), "a": _b64(shade, "u1"), "i": _b64(acc(prim["indices"]), "<u2"),
                      "tint": mat.get("name") == "accent", "color": "#%02x%02x%02x" % tuple(int(round(255 * c)) for c in np.clip(col, 0, 1)),
                      "rough": pbr.get("roughnessFactor", 1), "metal": pbr.get("metallicFactor", 1)})
    return {"parts": parts}


def _layer_data(o: Dict) -> Dict:
    """RP 6: an object's layers as the page reads them (absent when it has none)."""
    out: Dict = {}
    if o.get("aim"):
        out["aim"] = o["aim"]
        if o.get("aimFrom"):
            out["aimFrom"] = o["aimFrom"]
    if o.get("cmode"):
        out["cmode"], out["cval"], out["cname"] = o["cmode"], _nan_none(o["cval"], 4), o["cname"]
        if o.get("ckey"):
            out["ckey"] = o["ckey"]
    if o.get("vec") and o["vec"]["max"] > 0:
        v = o["vec"]
        out["vec"] = {"e": _r(v["e"], 1), "n": _r(v["n"], 1), "u": _r(v["u"], 1), "vn": _nan_none(v["vn"], 3), "ve": _nan_none(v["ve"], 3), "max": v["max"]}
    if o.get("events"):
        out["events"] = o["events"]
    for k in ("done", "end", "down"):
        if o.get(k):
            out[k] = o[k]
    if o.get("moving"):
        out["moving"] = [{"node": q["node"], "axis": q["axis"], "deg": _r(q["deg"], 1 if np.ptp(q["deg"]) < 400 else 0)} for q in o["moving"]]
    return out


def _r(a, d):
    return np.round(np.asarray(a, dtype=np.float64), d).tolist()


def _nan_none(a, d):
    a = np.asarray(a, dtype=np.float64)
    return [None if not math.isfinite(v) else v for v in np.round(a, d).tolist()]


STRINGS = mapimage.PAGE_STRINGS


def _nowhere_words(sd: Dict, lang: str) -> str:
    q = float(sd["squares"])
    size = f"{q / 1000:g} km" if q >= 1000 else f"{q:g} m"
    if lang == "he":
        size = f"{q / 1000:g} ק\"מ" if q >= 1000 else f"{q:g} מ'"
    return str(STRINGS.get(lang, STRINGS["en"])["nowhere"]).format(d=size)


def build_html(sd: Dict, theme: str = "light", lang: str = "en", fallback_png: Optional[bytes] = None) -> str:
    """The scene as one page that opens anywhere with no network (three.js and every picture embedded)."""
    dark = theme == "dark"
    tex: Dict[str, str] = {}
    used: set = set()
    far_tex: Dict[str, str] = {}
    for th in ("light", "dark"):
        img, u = _ground_image(sd["bounds"], sd["base"], th == "dark")
        if img is not None:
            tex[th] = _jpeg(img)
            used |= u
        if sd.get("far"):
            img, u = _ground_image(sd["far"]["bounds"], "offline" if sd["base"] == "offline" else sd["base"], th == "dark")
            if img is not None:
                far_tex[th] = _jpeg(img)
                used |= u
    kinds = sorted({o["kind"] for o in sd["objects"] if not o.get("own_model")})
    own = {id(o): f"own{k}" for k, o in enumerate(sd["objects"]) if o.get("own_model")}
    data = {
        "title": sd["title"], "extent": list(sd["extent"]), "origin": list(sd["origin"]), "grid": GRID,
        "heights": _r(sd["heights"].ravel(), 1), "textures": tex, "cursor": sd["cursor"], "dark": dark, "tail": sd.get("tail"), "tailGhost": bool(sd.get("tailGhost")),
        "follow": sd.get("follow"), "brief": sd.get("brief"), "eventNames": bool(sd.get("eventNames")), "camera": sd.get("camera"), "pair": {"primary": sd.get("primary"), "secondary": sd.get("secondary")},
        "models": {**{k: model(k) for k in kinds}, **{own[id(o)]: {"parts": o["own_model"]["parts"], "own": True} for o in sd["objects"] if id(o) in own}}, "ex": 1,
        "far": ({"extent": list(sd["far"]["extent"]), "heights": _r(sd["far"]["heights"].ravel(), 1), "textures": far_tex}
                if sd.get("far") else None),
        "step": sd.get("step"), "stepWords": basemap.step_words(sd.get("step"), lang), "coarse": (sd.get("step") or 0) > basemap.COARSE_M,
        "drawn": sd["base"].startswith("land"), "nowhere": _nowhere_words(sd, lang) if sd.get("squares") else None, "sun": sd.get("sun"), "story": sd.get("story") or [],
        "places": [{"name": p["name"], "kind": p["kind"], "color": p.get("color") or "#d29922", "img": p.get("img"), **({"num": p["num"]} if p.get("num") else {}),
                    "e": _r(p["e"], 1), "n": _r(p["n"], 1), "u": _r(p["u"], 1), "g": _r(p["g"], 1),
                    "tris": _r(p["tris"].ravel(), 2) if p.get("tris") is not None else None} for p in sd.get("places") or []],
        "relief": {k: v if k in ("side", "curtain", "auto") else [_r(x, 1) for x in v] for k, v in sd["relief"].items()} if sd.get("relief") else None,
        "above": bool(sd.get("above")), "pole": pole_of(sd["size"]), "reachMost": reach_of(math.inf, sd["size"]) if sd["size"] > 0 else None,
        "attribution": mapimage.attribution_in(" · ".join(a for a in (mapimage.attribution(s) for s in sorted(used or {"offline"})) if a), lang),
        "S": {**STRINGS.get(lang, STRINGS["en"]), "units": sd.get("units", "metric"), "down": DOWN_WORDS["he" if lang == "he" else "en"]},
        "said": sd.get("said") or [], "err": ERROR_COLORS, "names": sd.get("names", True), "trackWidth": sd.get("trackWidth", 2.5),
        "fallback": _photo(fallback_png if fallback_png is not None else render(sd, "png", theme, 1.4)),
        "objects": [{"name": o["name"], "color": o["color"], "kind": o["kind"], "oneOf": bool(o.get("one_of")), "size": o["size"], **({"model": own[id(o)], **({"still": True} if o.get("still") else {})} if id(o) in own else {"reach": o["reach"]} if o["reach"] else {}), "track": o["track"], "hidden": bool(o.get("hidden")), "t": _r(o["t"], 3),
                     "e": _r(o["e"], 2), "n": _r(o["n"], 2), "u": _r(o["u"], 2), "g": _r(o["g"], 1), "coarse": basemap.step_words(o["step"], lang) if (o.get("step") or 0) > basemap.COARSE_M else None,
                     "cuts": np.asarray(o["cuts"]).tolist(), "ref": o["ref"], "base": round(o["base"], 2),
                     "roll": _nan_none(o["roll"], 2), "pitch": _nan_none(o["pitch"], 2), "yaw": _nan_none(o["yaw"], 2),
                     **_layer_data(o)} for o in sd["objects"]],
        "profile": bool(sd.get("profile")), "paper": bool(sd.get("paper")), "tintPx": TINT_PX,
    }
    step = sd.get("step")
    note = (f"Embedded: three.js r159 (MIT), the ground picture ({', '.join(tex) or 'none'}), terrain {GRID} x {GRID}"
            + (f" (read from a height every {basemap.step_words(step)})" if step else "") + ", "
            f"{len(data['objects'])} tracks of at most {POINTS} points, models: {', '.join(kinds)}.")
    S = data["S"]
    shown = S["embedded3d"].format(tex=", ".join(S[k] for k in tex) or S["none"], grid=GRID,
                                   step=S["gridOf"].format(w=basemap.step_words(step, lang)) if step else "", n=len(data["objects"]), pts=POINTS,
                                   kinds=", ".join([S["kinds"].get(k, k) for k in kinds] + ([S["ownModel"]] if own else [])))
    with open(os.path.join(ASSETS, "scene3d.html"), encoding="utf-8") as f:
        page = f.read()
    with open(os.path.join(ASSETS, "three.min.js"), encoding="utf-8") as f:
        three = f.read()
    three = three.replace("</script", "<\\/script")
    page = mapimage.page_parts(page)
    return (page.replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":")).replace("</", "<\\/"))
                .replace("<!--__NOTE__-->", f"<!-- {note} -->")
                .replace("__NOTE_TEXT__", mapimage._esc(shown))
                .replace("__TITLE__", mapimage._esc(sd["title"] or "3D"))
                .replace("__LANG__", "he" if lang == "he" else "en")
                .replace("__DIR__", "rtl" if lang == "he" else "ltr")
                .replace("/*__THREE__*/", three))
