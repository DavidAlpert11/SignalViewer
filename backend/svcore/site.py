"""IN1 (owner, 2026-12-09): the site a vehicle works at and the mission it has there - an inspection of a structure
(a bridge, a mast, a tank), read from a site file kept beside the recording and checked against the path flown:

    coverage    which of the points to inspect the sensor really saw - inside its range and field of view, from the
                front of the surface, with nothing of the structure in between (and, when the shutter is recorded, in a
                photograph)
    clearance   the nearest the vehicle came to each body, when and where; touching one is a collision
    belief      with the truth AND a navigation solution: what the vehicle believes it covered against what it did -
                the drift of a navigation with no GPS under a deck turns into points believed seen and never seen

The site file - `<recording>.site.json`, `<recording>_site.json`, or one `site.json` for every recording of a folder
and of the folders in it (a simulation, its Monte-Carlo runs and the field test judged by the same file)::

    {"name": "Bridge",
     "structures": [{"name": "Deck", "points": [[lat, lon], ...], "base": 18, "top": 20, "color": "#8b949e"}],
     "points":     [{"name": "P01", "lat": .., "lon": .., "alt": .., "facing": 90}],
     "sensor":     {"range": 12, "minRange": 1.5, "fov": 70, "yaw": 0, "pitch": 0, "incidence": 70},
     "limits":     {"clearance": 3, "collision": 0.6, "coverage": 90}}

A structure is a body: a footprint (latitude, longitude) between two heights above sea level (`base` left out: from
the ground up). A point's `facing` is the compass direction its surface looks at (left out: seen from any side).
Positions may also be local metres: `"origin": [lat, lon, alt]` with `"xy": [[east, north], ...]` for a footprint,
`"east" / "north" / "up"` for a point and heights above the origin. A recording whose position is in the same metres is
placed by that origin; `"frame": "ned"` when its x / y / z are north / east / down ("enu", east / north / up, when left out).
`"vehicle"` (KINDS) is only how the maps draw it, at the size `"collision"` gives.

A 3D model is a body too - an OBJ or STL file from a CAD tool placed by an origin: `"models": [{"name": "Bridge",
"file": "bridge.obj", "lat": .., "lon": .., "alt": .., "heading": 0, "scale": 1, "up": "z", "color": "#8b949e",
"look": false, "clearance": 5}]` (`file` beside the site file or absolute; svcore/mesh.py says how the axes are read). It is checked
like a structure - its nearest distance, a point hidden behind it - unless `"look": true`: then it is only drawn (use it
when the structures already describe the same thing for the checks). `"clearance"` of a model or a structure is the distance
to keep from that one, instead of the limits'. A model placed by hand on the map and marked as a structure to keep away
from (app/sites.py) is the same dict, joined to the site by `with_models`.

The same bodies and points are places on every map (`places`: svcore/places.py's dicts - an area with `alt` and
`top` is drawn as a body). Pure numpy, no app imports."""
from __future__ import annotations

import json
import math
import os
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import mesh

SENSOR: Dict[str, float] = {"range": 15.0, "minRange": 0.0, "fov": 60.0, "yaw": 0.0, "pitch": 0.0, "incidence": 75.0}
LIMITS: Dict[str, float] = {"clearance": 3.0, "collision": 0.5, "coverage": 90.0}
KINDS = ("aircraft", "uav", "drone", "missile", "ship", "vehicle")       # the maps' models (frontend/public/models)
MAX_BODIES, MAX_POINTS, MAX_CORNERS, MAX_MODELS = 400, 5000, 500, 50
COLOR_BODY, COLOR_POINT = "#8b949e", "#0072b2"


class SiteError(ValueError):
    """The site file itself is wrong - said to the user; the mission is not checked."""


def find_site_file(recording: Optional[str]) -> Optional[str]:
    """the site file of a recording: <stem>.site.json, <stem>_site.json, else site.json in its folder or the one above"""
    if not recording or recording.startswith("python:"):
        return None
    folder, base = os.path.split(os.path.abspath(recording))
    stem = os.path.splitext(base)[0]
    # the last: the folder above - a campaign's runs kept in a folder of their own (montecarlo/) beside its site file
    for p in (os.path.join(folder, f"{stem}.site.json"), os.path.join(folder, f"{stem}_site.json"), os.path.join(folder, "site.json"),
              os.path.join(os.path.dirname(folder), "site.json")):
        if os.path.isfile(p):
            return p
    return None


def _num(v: Any) -> Optional[float]:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)):
        return None
    return float(v)


def _radii(lat: float, h: float = 0.0) -> Tuple[float, float]:
    """The Earth's own radii at a latitude, along the meridian and across it (WGS84) - as the app places a recording's local
    metres (analysis.py "frame"): on a sphere a structure would stand 0.3 % off the path flown past it, 1.5 m at 500 m"""
    e2 = 6.69437999014e-3
    s2 = 1 - e2 * math.sin(math.radians(lat)) ** 2
    return 6378137.0 * (1 - e2) / s2 ** 1.5 + h, 6378137.0 / math.sqrt(s2) + h


def _lla(east: float, north: float, origin: Sequence[float]) -> Tuple[float, float]:
    ns, ew = _radii(origin[0], origin[2] if len(origin) > 2 else 0.0)
    return origin[0] + math.degrees(north / ns), origin[1] + math.degrees(east / (ew * math.cos(math.radians(origin[0]))))


def is_site(doc: Any) -> bool:
    return isinstance(doc, dict) and (isinstance(doc.get("structures"), list) or isinstance(doc.get("models"), list)
                                      or (isinstance(doc.get("points"), list) and "sensor" in doc))


_SITES: Dict[Tuple[str, float], Tuple[Dict[str, Any], list]] = {}     # -> (the site, its model files as they were)


def _beside(recording: Optional[str]) -> Tuple[str, Dict[str, Any]]:
    """the site file beside a recording: (its name, the site); ("", {}) with none, or one that cannot be read (the mission
    stage says what is wrong with it)"""
    path = find_site_file(recording) if recording else None
    if not path:
        return "", {}
    try:
        key = (path, os.path.getmtime(path))
        kept = _SITES.get(key)
        if kept is None or any(mesh.stamp(f) != at for f, at in kept[1]):         # (a model beside it written again)
            if len(_SITES) > 200:
                _SITES.clear()
            s = load(path)
            tops = [b["top"] for b in s["structures"]] + [q["alt"] for q in s["points"]]
            read = [(m["file"], mesh.stamp(m["file"])) for m in s["models"]]
            for m in s["models"]:
                v = mesh.place(mesh.load_cached(m["file"])[0], m["heading"], m["scale"], m["up"])
                tops.append(m["alt"] + float(v[:, 2].max()))
            kept = _SITES[key] = {**s, "above": bool(s["origin"]) and float(np.median(tops)) > s["origin"][2]}, read
        return os.path.basename(path), kept[0]              # (in hand: another request may empty the memory meanwhile)
    except (OSError, ValueError, SiteError, TypeError, KeyError, AttributeError, IndexError):      # (another tool's site.json: no recording near it opened)
        return "", {}


_ORIGIN = re.compile(r"origin\W*\s*([-+]?\d{1,2}(?:\.\d+)?)\s*(?:°|deg)?\s*([NS])?[\s,;/]+(?:lon\w*\W*)?([-+]?\d{1,3}(?:\.\d+)?)\s*(?:°|deg)?\s*([EW])?(?:[\s,;/]+(?:alt\w*\W*)?([-+]?\d+(?:\.\d+)?)\b(?![.:/-]\d)\s*(ft|feet)?)?", re.I)
_NOTES: Dict[Tuple[str, float, int], Optional[List[float]]] = {}


def _origin_said(recording: Optional[str]) -> Optional[Dict[str, Any]]:
    """GEN 7: with no site file - the origin a person typed for this recording (its names file), else the one written above the
    table by who recorded it ("origin 47.3921 N 9.6512 E 412 m")."""
    from svcore import names as nm
    if not recording or recording.startswith("python:") or not os.path.isfile(recording):
        return None
    n = nm.resolve(recording)
    if n.get("origin"):
        return {"at": n["origin"], "via": os.path.basename(n["file"]), "above": False}
    if os.path.splitext(recording)[1].lower() not in (".csv", ".txt", ".dat", ".tsv"):
        return None
    st = os.stat(recording)
    key = (recording, st.st_mtime, st.st_size)
    got = _NOTES.get(key, ...)
    if got is ...:
        from svcore.csv_loader import lead_lines
        if len(_NOTES) > 200:
            _NOTES.clear()
        got = None
        try:
            m = next((q for q in (_ORIGIN.search(x) for x in lead_lines(recording)[1]) if q), None)
        except (OSError, UnicodeError):
            m = None
        if m and "." in m.group(1) and "." in m.group(3):                       # whole numbers are as well a grid's
            lat, lon = float(m.group(1)) * (-1 if (m.group(2) or "").upper() == "S" else 1), float(m.group(3)) * (-1 if (m.group(4) or "").upper() == "W" else 1)
            got = [lat, lon, float(m.group(5) or 0.0) * (0.3048 if m.group(6) else 1.0)] if abs(lat) <= 90 and abs(lon) <= 180 else None
        _NOTES[key] = got
    return {"at": got, "via": os.path.basename(recording), "above": False} if got else None


def origin_beside(recording: Optional[str]) -> Optional[Dict[str, Any]]:
    """INS-L3: where the local metres of a recording start, when the site file beside it says: {"at": [lat, lon, alt], "via":
    the file's name, "frame": "enu" / "ned" when it is written, "above": the site stands above its origin}."""
    via, s = _beside(recording)
    if not s.get("origin"):
        return _origin_said(recording)
    return {"at": s["origin"], "via": via, "above": s["above"], **({"frame": s["frame"]} if s["frame"] else {})}


def vehicle_beside(recording: Optional[str]) -> Dict[str, Any]:
    """The vehicle as the site file beside a recording describes it, for the maps to draw: "kind" (one of KINDS) and "reach" -
    metres from its centre to its edge, the distance the file calls a collision. {}: nothing written."""
    v: Dict[str, Any] = _beside(recording)[1].get("vehicle") or {}
    return v


def solids_beside(recording: Optional[str]) -> List[Dict[str, Any]]:
    """What stands at the site beside a recording, as places to draw: its 3D models, else its bodies."""
    s = _beside(recording)[1]
    out = places(s) if s else []
    return [q for q in out if q.get("model")] or [q for q in out if q["kind"] == "area"]


def clean(doc: Any) -> Dict[str, Any]:
    """A site as the checks use it (positions in latitude / longitude, heights above sea level, every number a number),
    or SiteError saying what is wrong and where."""
    if not isinstance(doc, dict):
        raise SiteError("a site file is a JSON object with \"structures\" and \"points\"")
    for k_ in ("structures", "points", "models"):
        if doc.get(k_) is not None and not isinstance(doc[k_], list):
            raise SiteError(f"\"{k_}\" must be a list")
    origin = None
    if doc.get("origin") is not None:
        o = doc["origin"]
        if not (isinstance(o, (list, tuple)) and len(o) >= 2 and all(_num(x) is not None for x in o[:3])):
            raise SiteError("\"origin\" must be [latitude, longitude, altitude]")
        origin = [float(o[0]), float(o[1]), float(o[2]) if len(o) > 2 else 0.0]
    h0 = origin[2] if origin else 0.0
    frame = doc.get("frame")
    if frame not in (None, "", "enu", "ned"):
        raise SiteError("\"frame\" is \"enu\" (x east, y north, z up) or \"ned\" (x north, y east, z down) - how the recordings' local metres are written")
    kind = doc.get("vehicle")
    if kind not in (None, "", *KINDS):
        raise SiteError(f"\"vehicle\" is one of {', '.join(KINDS)} - what the maps draw")
    bodies: List[Dict[str, Any]] = []
    for k, s in enumerate((doc.get("structures") or [])[:MAX_BODIES]):
        if not isinstance(s, dict):
            raise SiteError(f"structure {k + 1} is not an object")
        name = str(s.get("name") or f"Structure {k + 1}")[:120]
        pts: List[List[float]] = []
        if isinstance(s.get("xy"), list):
            if origin is None:
                raise SiteError(f"structure \"{name}\" is in metres (\"xy\") - the file needs an \"origin\": [lat, lon, alt]")
            for q in s["xy"][:MAX_CORNERS]:
                if isinstance(q, (list, tuple)) and len(q) >= 2 and _num(q[0]) is not None and _num(q[1]) is not None:
                    pts.append(list(_lla(float(q[0]), float(q[1]), origin)))
        else:
            for q in (s["points"] if isinstance(s.get("points"), list) else [])[:MAX_CORNERS]:
                if isinstance(q, (list, tuple)) and len(q) >= 2 and _num(q[0]) is not None and _num(q[1]) is not None \
                        and abs(q[0]) <= 90 and abs(q[1]) <= 180:
                    pts.append([float(q[0]), float(q[1])])
        if len(pts) < 3:
            raise SiteError(f"structure \"{name}\" needs a footprint of 3 corners or more (\"points\": [[lat, lon], ...])")
        top, base = _num(s.get("top")), _num(s.get("base"))
        if top is None:
            raise SiteError(f"structure \"{name}\" needs \"top\": its height above sea level, in metres")
        if base is not None and base >= top:
            raise SiteError(f"structure \"{name}\": \"base\" ({base:g}) must be below \"top\" ({top:g})")
        b: Dict[str, Any] = {"name": name, "points": [[round(a, 8), round(c, 8)] for a, c in pts], "top": top + h0}
        if base is not None:
            b["base"] = base + h0
        if isinstance(s.get("color"), str):
            b["color"] = s["color"]
        if (_num(s.get("clearance")) or 0) > 0:
            b["clearance"] = float(s["clearance"])
        bodies.append(b)
    points: List[Dict[str, Any]] = []
    for k, q in enumerate((doc.get("points") or [])[:MAX_POINTS]):
        if not isinstance(q, dict):
            raise SiteError(f"point {k + 1} is not an object")
        name = str(q.get("name") or f"P{k + 1:02d}")[:120]
        if _num(q.get("east")) is not None and _num(q.get("north")) is not None:
            if origin is None:
                raise SiteError(f"point \"{name}\" is in metres (east / north) - the file needs an \"origin\": [lat, lon, alt]")
            lat, lon = _lla(float(q["east"]), float(q["north"]), origin)
            alt = (_num(q.get("up")) or 0.0) + h0
        else:
            la, lo, al = _num(q.get("lat")), _num(q.get("lon")), _num(q.get("alt"))
            if la is None or lo is None or abs(la) > 90 or abs(lo) > 180:
                raise SiteError(f"point \"{name}\" needs \"lat\" and \"lon\" (or east / north with an origin)")
            if al is None:
                raise SiteError(f"point \"{name}\" needs \"alt\": its height above sea level, in metres")
            lat, lon, alt = la, lo, al
        p: Dict[str, Any] = {"name": name, "lat": round(lat, 8), "lon": round(lon, 8), "alt": round(alt, 3)}
        f = _num(q.get("facing"))
        if f is not None:
            p["facing"] = f % 360.0
        points.append(p)
    models: List[Dict[str, Any]] = []
    for k, m in enumerate((doc.get("models") or [])[:MAX_MODELS]):
        if not isinstance(m, dict):
            raise SiteError(f"model {k + 1} is not an object")
        name = str(m.get("name") or f"Model {k + 1}")[:120]
        if not isinstance(m.get("file"), str) or not m["file"].strip():
            raise SiteError(f"model \"{name}\" needs \"file\": the name of an .obj or .stl file")
        if _num(m.get("east")) is not None and _num(m.get("north")) is not None:
            if origin is None:
                raise SiteError(f"model \"{name}\" is in metres (east / north) - the file needs an \"origin\": [lat, lon, alt]")
            lat, lon = _lla(float(m["east"]), float(m["north"]), origin)
            alt = (_num(m.get("up")) or 0.0) + h0
        else:
            la, lo, al = _num(m.get("lat")), _num(m.get("lon")), _num(m.get("alt"))
            if la is None or lo is None or abs(la) > 90 or abs(lo) > 180:
                raise SiteError(f"model \"{name}\" needs \"lat\" and \"lon\" - where the model's origin stands")
            lat, lon, alt = la, lo, al if al is not None else 0.0
        scale = _num(m.get("scale"))
        if m.get("scale") is not None and (scale is None or scale <= 0):
            raise SiteError(f"model \"{name}\": \"scale\" must be a number above 0 (the file's unit in metres: 0.001 for millimetres)")
        up_ = m.get("up")
        if up_ in (None, "") or _num(up_) is not None:     # no axis given (a number is the height above the origin)
            up_ = mesh.default_up(str(m.get("file") or ""))      # glTF is y up by its standard
        if up_ not in ("z", "y"):
            raise SiteError(f"model \"{name}\": \"up\" is \"z\" or \"y\" - the axis that points up in the file")
        md: Dict[str, Any] = {"name": name, "file": m["file"].strip(), "lat": round(lat, 8), "lon": round(lon, 8), "alt": round(alt, 3),
                              "heading": _num(m.get("heading")) or 0.0, "scale": scale if scale is not None else 1.0,
                              "up": up_, "look": bool(m.get("look"))}
        if isinstance(m.get("color"), str):
            md["color"] = m["color"]
        if (_num(m.get("clearance")) or 0) > 0:
            md["clearance"] = float(m["clearance"])
        models.append(md)
    if not bodies and not points and not models:
        raise SiteError("the site file has no \"structures\", no \"models\" and no \"points\"")

    def numbers(key: str, defaults: Dict[str, float]) -> Dict[str, float]:
        got = doc.get(key)
        raw: Dict[str, Any] = got if isinstance(got, dict) else {}
        out = dict(defaults)
        for name_, v in raw.items():
            if name_ in defaults and _num(v) is not None:
                out[name_] = float(v)
        return out
    sensor, limits = numbers("sensor", SENSOR), numbers("limits", LIMITS)
    if sensor["range"] <= 0 or not 0 < sensor["fov"] <= 360:
        raise SiteError("\"sensor\": \"range\" must be above 0 m and \"fov\" between 0 and 360 degrees")
    given = doc["limits"].get("collision") if isinstance(doc.get("limits"), dict) else None      # written, not the default
    vehicle = {**({"kind": kind} if kind else {}), **({"reach": limits["collision"]} if _num(given) and limits["collision"] > 0 else {})}
    return {"name": str(doc.get("name") or "")[:120], "origin": origin, "frame": frame or None, "vehicle": vehicle, "structures": bodies, "models": models, "points": points, "sensor": sensor, "limits": limits}


def load(path: str) -> Dict[str, Any]:
    try:
        with open(path, encoding="utf-8-sig") as f:
            doc = json.load(f)
    except json.JSONDecodeError as e:
        raise SiteError(f"not valid JSON (line {e.lineno}: {e.msg})") from e
    site = clean(doc)
    folder = os.path.dirname(os.path.abspath(path))
    for m in site["models"]:                  # the file is beside the site file; a broken one is said now, not in the middle of a check
        m["file"] = m["file"] if os.path.isabs(m["file"]) else os.path.normpath(os.path.join(folder, m["file"]))
        try:
            mesh.load_cached(m["file"])
        except mesh.MeshError as e:
            raise SiteError(f"model \"{m['name']}\" ({os.path.basename(m['file'])}): {e}") from e
    return site


def is_site_file(path: str) -> bool:
    """A JSON file with a site's own lists (never GeoJSON, which says its `type`)."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        return False
    return isinstance(doc, dict) and "type" not in doc and any(isinstance(doc.get(k), list) for k in ("structures", "points", "models"))


def with_models(site: Optional[Dict[str, Any]], models: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """The site with more models in it (`clean`'s own dicts: placed by hand); none: a site of these alone."""
    return {**(site or clean({"models": [dict(m) for m in models]})), "models": [*((site or {}).get("models") or []), *models], "placed": len(models)}


def places(site: Dict[str, Any], key: str = "site") -> List[Dict[str, Any]]:
    """The site as places of a map (svcore/places.py): each body an area with its heights, each point to inspect a
    point. The ids are the same every time, so adding a site twice adds nothing."""
    out: List[Dict[str, Any]] = []
    for k, b in enumerate(site["structures"]):
        p: Dict[str, Any] = {"id": f"{key}-s{k}"[:40], "name": b["name"], "kind": "area", "lat": b["points"][0][0], "lon": b["points"][0][1],
                             "points": b["points"], "top": b["top"], "color": b.get("color") or COLOR_BODY}
        if "base" in b:
            p["alt"] = b["base"]
        out.append(p)
    for k, m in enumerate(site.get("models") or []):
        out.append({"id": f"{key}-m{k}"[:40], "name": m["name"], "kind": "point", "lat": m["lat"], "lon": m["lon"], "alt": m["alt"],
                    "color": m.get("color") or COLOR_BODY,
                    "model": {"file": m["file"], "heading": m["heading"], "scale": m["scale"], "up": m["up"], **({} if m.get("look") else {"site": True}),
                              **({"clearance": m["clearance"]} if m.get("clearance") else {})}})
    for k, q in enumerate(site["points"]):
        out.append({"id": f"{key}-p{k}"[:40], "name": q["name"], "kind": "point", "lat": q["lat"], "lon": q["lon"], "alt": q["alt"],
                    "icon": "camera", "color": COLOR_POINT})
    return out


def file_places(site: Dict[str, Any], path: str) -> List[Dict[str, Any]]:
    """A site file's places as the app adds them to the map: ids by its folder's name (the same file twice adds nothing)."""
    out = places(site, "site-" + re.sub(r"[^a-z0-9]+", "-", os.path.basename(os.path.dirname(path)).lower())[:20])
    if any(m.get("look") for m in site.get("models") or []):
        # IN9: a model that only shows the structure stands inside the bodies the checks use - in the app the bodies
        # are then there but not drawn (their eye in the Places panel), so the model is what is seen
        return [{**q, "hidden": True} if q["kind"] == "area" else q for q in out]
    return out


# ------------------------------------------------------------------------------------------------ geometry

def origin_of(site: Dict[str, Any]) -> Tuple[float, float]:
    pts = [q for b in site["structures"] for q in b["points"]] + [[q["lat"], q["lon"]] for q in site["points"]] \
        + [[m["lat"], m["lon"]] for m in site.get("models") or []]
    a = np.asarray(pts, dtype=np.float64)
    return float(a[:, 0].mean()), float(a[:, 1].mean())


def to_local(lat, lon, o: Tuple[float, float]) -> Tuple[np.ndarray, np.ndarray]:
    """east, north in metres about the site (flat: a site is hundreds of metres)"""
    lat, lon = np.asarray(lat, dtype=np.float64), np.asarray(lon, dtype=np.float64)
    ns, ew = _radii(o[0])
    return np.radians(lon - o[1]) * ew * math.cos(math.radians(o[0])), np.radians(lat - o[0]) * ns


def _inside(poly: np.ndarray, e: np.ndarray, n: np.ndarray) -> np.ndarray:
    """each point inside the footprint (even-odd rule)"""
    x0, y0 = poly[:, 0], poly[:, 1]
    x1, y1 = np.roll(x0, -1), np.roll(y0, -1)
    inside = np.zeros(e.shape, dtype=bool)
    for a, b, c, d in zip(x0, y0, x1, y1):
        if b == d:
            continue
        cross = ((b > n) != (d > n)) & (e < (c - a) * (n - b) / (d - b) + a)
        inside ^= cross
    return inside


def _edge_distance(poly: np.ndarray, e: np.ndarray, n: np.ndarray) -> np.ndarray:
    x0, y0 = poly[:, 0], poly[:, 1]
    x1, y1 = np.roll(x0, -1), np.roll(y0, -1)
    best = np.full(e.shape, np.inf)
    for a, b, c, d in zip(x0, y0, x1, y1):
        dx, dy = c - a, d - b
        L2 = dx * dx + dy * dy
        u = np.clip(((e - a) * dx + (n - b) * dy) / L2, 0.0, 1.0) if L2 > 0 else np.zeros(e.shape)
        best = np.minimum(best, np.hypot(e - (a + u * dx), n - (b + u * dy)))
    return best


def body_distance(body: Dict[str, Any], e: np.ndarray, n: np.ndarray, u: np.ndarray) -> np.ndarray:
    """metres from each point to the body's surface (0 inside a prism; a model: to its nearest triangle)"""
    if "_mesh" in body:
        return mesh.distance(body["_mesh"][0], body["_mesh"][1], np.column_stack([e, n, u]))
    poly = body["_xy"]
    dh = np.where(_inside(poly, e, n), 0.0, _edge_distance(poly, e, n))
    lo = body.get("base", -np.inf)
    dv = np.maximum(np.maximum(lo - u, u - body["top"]), 0.0)
    return np.hypot(dh, dv)


def _prepare(site: Dict[str, Any]) -> Tuple[Tuple[float, float], List[Dict[str, Any]]]:
    o = origin_of(site)
    bodies = []
    for b in site["structures"]:
        a = np.asarray(b["points"], dtype=np.float64)
        e, n = to_local(a[:, 0], a[:, 1], o)
        bodies.append({**b, "_xy": np.column_stack([e, n])})
    for m in site.get("models") or []:
        if m.get("look"):
            continue
        try:
            v, f = mesh.load_cached(m["file"])
        except mesh.MeshError as e:
            raise SiteError(f"model \"{m['name']}\": {e}") from e
        me, mn = to_local(m["lat"], m["lon"], o)
        enu = mesh.place(v, m["heading"], m["scale"], m["up"]) + np.array([float(me), float(mn), m["alt"]])
        bodies.append({"name": m["name"], "_mesh": (enu, f), **({"clearance": m["clearance"]} if m.get("clearance") else {})})
    return o, bodies


def _blocked(bodies: List[Dict[str, Any]], e, n, u, pe: float, pn: float, pu: float) -> np.ndarray:
    """whether a body stands between each position and the point: 14 places along the line of sight tested (the last
    8 % left out - the point is ON a surface)"""
    out = np.zeros(e.shape, dtype=bool)
    for b in bodies:
        if "_mesh" in b:                                 # exact: the segment against every triangle (its own margin at both ends)
            out |= mesh.blocked(b["_mesh"][0], b["_mesh"][1], np.column_stack([e, n, u]), np.array([pe, pn, pu]))
    for f in np.linspace(0.04, 0.92, 14):
        qe, qn, qu = e + f * (pe - e), n + f * (pn - n), u + f * (pu - u)
        for b in bodies:
            if "_mesh" in b:
                continue
            hit = (qu <= b["top"]) & (qu >= b.get("base", -np.inf))
            if hit.any():
                hit &= _inside(b["_xy"], qe, qn)
                out |= hit
    return out


def inspect(site: Dict[str, Any], t, lat, lon, alt, yaw=None, cam_yaw=None, cam_pitch=None, shutter=None) -> Dict[str, Any]:
    """One path against the site, on every sample. yaw: the vehicle's heading (deg from north; None: the sensor sees all
    around); cam_yaw / cam_pitch: a gimbal's angles (deg, relative to the body / above the horizon), added to the
    sensor's own; shutter: true at the samples a photograph was taken (None: the sensor sees all the time).

    -> {"points": [{name, seen, t, range, dur, why}], "seen", "of", "coverage" (%), "tCoverage", "yCoverage",
        "clearance": {d, t, body, lim} | None, "tClear", "yClear" (to the nearest body), "mClear" (what is left of the
        distance to keep, the least of them), "bodies": [{name, d, t, lim}], "omni"}"""
    t, lat, lon, alt = (np.asarray(v, dtype=np.float64) for v in (t, lat, lon, alt))
    ok = np.isfinite(lat) & np.isfinite(lon) & np.isfinite(alt) & np.isfinite(t)
    keep = np.flatnonzero(ok)
    t, lat, lon, alt = t[ok], lat[ok], lon[ok], alt[ok]

    def on(v) -> Optional[np.ndarray]:
        if v is None:
            return None
        a = np.asarray(v, dtype=np.float64)
        return a[keep] if len(a) == len(ok) else None
    yaw, cam_yaw, cam_pitch, shutter = on(yaw), on(cam_yaw), on(cam_pitch), on(shutter)
    o, bodies = _prepare(site)
    e, n = to_local(lat, lon, o)
    S = site["sensor"]
    dt = np.diff(t, append=t[-1] if len(t) else 0.0)
    if len(dt) > 1:
        dt[-1] = dt[-2]
    out: Dict[str, Any] = {"points": [], "of": len(site["points"]), "omni": yaw is None, "photos": shutter is not None}
    # the sensor's axis
    axis = None
    if yaw is not None:
        h = np.radians(yaw + S["yaw"] + (cam_yaw if cam_yaw is not None else 0.0))
        el = np.radians(S["pitch"] + (cam_pitch if cam_pitch is not None else 0.0)) * np.ones(len(t))
        axis = (np.sin(h) * np.cos(el), np.cos(h) * np.cos(el), np.sin(el))
    shot = (np.nan_to_num(shutter) > 0) if shutter is not None else None
    first: List[float] = []
    for q in site["points"]:
        pe_, pn_ = to_local(q["lat"], q["lon"], o)
        pe, pn, pu = float(pe_), float(pn_), float(q["alt"])
        de, dn, du = pe - e, pn - n, pu - alt
        r = np.sqrt(de * de + dn * dn + du * du)
        near = (r <= S["range"]) & (r >= S["minRange"]) & (r > 0)
        view = near.copy()
        if axis is not None and S["fov"] < 360:
            cosang = (de * axis[0] + dn * axis[1] + du * axis[2]) / np.where(r > 0, r, 1.0)
            view &= cosang >= math.cos(math.radians(S["fov"] / 2.0))
        front = view.copy()
        if "facing" in q:
            fa = math.radians(q["facing"])
            cosinc = (-de * math.sin(fa) - dn * math.cos(fa)) / np.where(r > 0, r, 1.0)
            front &= cosinc >= math.cos(math.radians(S["incidence"]))
        seen = front.copy()
        idx = np.flatnonzero(seen)
        if len(idx) and bodies:
            seen[idx[_blocked(bodies, e[idx], n[idx], alt[idx], pe, pn, pu)]] = False
        clear = seen.copy()
        if shot is not None:
            seen &= shot
        k = np.flatnonzero(seen)
        row: Dict[str, Any] = {"name": q["name"], "seen": bool(len(k)), "nearest": float(r.min()) if len(r) else None,
                               "tNearest": float(t[int(np.argmin(r))]) if len(r) else None}
        if len(k):
            row.update(t=float(t[k[0]]), range=float(r[k].min()), dur=float(dt[k].sum()))
            first.append(float(t[k[0]]))
        else:                                            # why not: the first test that nothing passed
            row["why"] = ("far" if not near.any() else "aim" if not view.any() else "side" if not front.any()
                          else "hidden" if not clear.any() else "noPhoto")
        out["points"].append(row)
    out["seen"] = len(first)
    out["coverage"] = 100.0 * len(first) / len(site["points"]) if site["points"] else None
    if site["points"] and len(t):
        ft = np.sort(np.asarray(first))
        out["tCoverage"] = t
        out["yCoverage"] = 100.0 * np.searchsorted(ft, t, side="right") / len(site["points"])
    # clearance
    out["clearance"], out["bodies"] = None, []
    if bodies and len(t):
        best, left = np.full(len(t), np.inf), np.full(len(t), np.inf)
        for b in bodies:
            d = body_distance(b, e, n, alt)
            i = int(np.argmin(d))
            lim = float(b.get("clearance", site["limits"]["clearance"]))
            out["bodies"].append({"name": b["name"], "d": round(float(d[i]), 2), "t": float(t[i]), "lim": lim})
            best, left = np.minimum(best, d), np.minimum(left, d - lim)
        # the one said: a body that was touched, else the one with the least left of its distance to keep
        near = min(out["bodies"], key=lambda q: q["d"])
        said = near if near["d"] < site["limits"]["collision"] else min(out["bodies"], key=lambda q: q["d"] - q["lim"])
        i = int(np.searchsorted(t, said["t"]))
        out["clearance"] = {"d": said["d"], "t": said["t"], "body": said["name"], "lim": said["lim"], "alt": float(alt[min(i, len(alt) - 1)])}
        out["tClear"], out["yClear"], out["mClear"] = t, best, left
    return out


def below(t: np.ndarray, d: np.ndarray, limit: float) -> Dict[str, Any]:
    """the time spent nearer than `limit`: seconds in all, the number of stretches, the first one's start"""
    m = d < limit
    if not m.any():
        return {"dur": 0.0, "n": 0, "t0": None}
    dt = np.diff(t, append=t[-1])
    edges = np.diff(np.r_[False, m, False].astype(np.int8))
    starts = np.flatnonzero(edges == 1)
    return {"dur": float(dt[m].sum()), "n": int(len(starts)), "t0": float(t[starts[0]])}


def wilson(k: int, n: int, z: float = 1.96) -> Tuple[float, float]:
    """the 95 % interval of a share seen k times in n runs (Wilson's - sound for few runs and for 0 or n)"""
    if n <= 0:
        return 0.0, 1.0
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, mid - half), min(1.0, mid + half)
