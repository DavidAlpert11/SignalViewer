"""What a map says of its tracks' heights: is each off the ground, the reference's highest point, and where two tracks cross seen from above
(svcore/aloft.py has the rules). The app's map asks for it (/api/track_heights) and the report's 3D view reads the same."""
import math
from typing import Any, Dict, List, Optional

import numpy as np

from app import basemap
from app.ground_doubt import SOURCE_M, ground_doubt
from app.heightprofile import zeros_before_fix
from app.scene_geometry import R_EARTH, one_vehicle
from svcore import aloft, under as under_
from svcore.decimate import path_thin

MOST = 4                 # crossings named on one picture; the rest are counted
POINTS = 3000            # of a track, its extremes kept: as many as are drawn


def seen(objs: List[Dict[str, Any]], reference: Optional[str], plain: bool = False) -> Dict[str, Any]:
    """`objs`: {"id", "t", "lat", "lon", "alt" (above the sea; as it is drawn), "kind", "ref" (what its heights were recorded above), "aim"}, `alt` None where it
    recorded none; `plain`: no place is known, so the ground is the level 0.
    {"aloft": {id: bool}, "under": {id: {...}}, "peak": {...} | None, "crossings": [...], "left": how many more there are}."""
    air: Dict[str, bool] = {}
    low: Dict[str, Dict[str, Any]] = {}
    peak: Optional[Dict[str, Any]] = None
    flown: List[Dict[str, Any]] = []
    for o in objs:
        if o.get("alt") is None or o.get("aim") or len(o["t"]) < 2:
            air[o["id"]] = False
            continue
        k = zeros_before_fix(o["t"], o["alt"]) if (o.get("ref") or "msl") == "msl" else 0
        if k:                                                        # no heights: beside the Kinneret they stand 213 m over the ground
            o = {**o, "alt": np.r_[np.full(k, np.nan), o["alt"][k:]]}
        zero = np.zeros(len(o["t"]))
        g, step = (zero, np.full(len(zero), np.nan)) if plain else basemap.ground_and_step(o["lat"], o["lon"])
        g = np.asarray(g, dtype=np.float64)
        air[o["id"]] = aloft.aloft(o["t"], o["alt"], g, o.get("kind") or "", o.get("ref") or "msl", None if plain else basemap.ground_spread(o["lat"], o["lon"]))
        flown.append(o)
        u = None if plain else under(o["t"], o["lat"], o["lon"], o["alt"], o.get("ref") or "msl")
        if u:
            edge = np.flatnonzero(np.diff(np.r_[0, u.pop("rows").astype(int), 0]))
            low[o["id"]] = {**u, "spans": [[float(o["t"][a]), float(o["t"][b - 1])] for a, b in zip(edge[::2], edge[1::2])]}
        if o["id"] == reference and air[o["id"]]:
            top = aloft.peak(np.where(np.isfinite(o["lat"]) & np.isfinite(o["lon"]), o["alt"], np.nan), g)
            if top:
                i, over = top
                peak = {"id": o["id"], "t": float(o["t"][i]), "lat": float(o["lat"][i]), "lon": float(o["lon"][i]), "h": float(o["alt"][i]), "over": over, "step": _step(step[i])}
    flown.sort(key=lambda o: o["id"] != reference)
    crossed, left = _crossings(flown, air, plain)
    return {"aloft": air, "under": low, "peak": peak, "crossings": crossed, "left": left}


def under(t: np.ndarray, lat: np.ndarray, lon: np.ndarray, alt: np.ndarray, ref: str = "msl", fetch: bool = True) -> Optional[Dict[str, Any]]:
    """Does this track (its heights as they are drawn, above the sea) go under the ground that is known there, by more than both can be wrong by
    (svcore/under.py)? None: no, or not known: no ground known, the sea (its bed is not in the data), heights so far apart that a valley is not in
    them, and a height that was measured from the ground itself."""
    t, lat, lon, alt = (np.asarray(v, dtype=np.float64) for v in (t, lat, lon, alt))
    if ref == "agl" or len(t) < 3:
        return None
    g, step = (np.asarray(v, dtype=np.float64) for v in basemap.ground_and_step(lat, lon, fetch=fetch))
    ok = np.flatnonzero(np.isfinite(t) & np.isfinite(alt) & np.isfinite(g) & (g != 0) & (step <= basemap.COARSE_M))
    if len(ok) < 3:
        return None
    start = 0.0                                                      # a height above the start rests on the ground there: that one's doubt is in all of it
    if ref == "home":
        known = np.flatnonzero(np.isfinite(alt) & np.isfinite(g))[:1]
        start = math.sqrt(max(0.0, float(ground_doubt(lat[known], lon[known], fetch)[0]) ** 2 - SOURCE_M ** 2))      # (the source's own is the same at both)
    la, lo = lat[ok], lon[ok]
    east = (np.diff(lo) + 180) % 360 - 180
    way = np.r_[0.0, np.cumsum(np.hypot(np.diff(la), east * np.cos(np.radians(la[1:]))))] * math.radians(1) * R_EARTH
    got = under_.under(t[ok], way, alt[ok] - g[ok], step[ok], lambda k: np.sqrt(ground_doubt(la[k], lo[k], fetch) ** 2 + under_.HEIGHT ** 2 + start ** 2))
    if got is None:
        return None
    i, rows = int(ok[got["i"]]), np.zeros(len(t), dtype=bool)
    rows[ok] = got["under"]
    return {"rows": rows, "i": i, "t": float(t[i]), "lat": float(lat[i]), "lon": float(lon[i]), "h": float(alt[i]), "by": float(g[i] - alt[i]),
            "share": got["share"], "doubt": got["doubt"], "step": float(step[i])}


def _east_of(lon: np.ndarray, lon0: float) -> np.ndarray:
    """Degrees east of `lon0`, the short way round: a track over the 180th meridian goes on, it does not go back round the world."""
    return (np.asarray(lon, dtype=np.float64) - lon0 + 180.0) % 360.0 - 180.0


def _there(o: Dict[str, Any]) -> Dict[str, Any]:
    """Only the samples it has a place at."""
    ok = np.isfinite(o["lat"]) & np.isfinite(o["lon"])
    return {**o, **{k: np.asarray(o[k], dtype=np.float64)[ok] for k in ("t", "lat", "lon", "alt")}}


def _step(v: float) -> Optional[float]:
    return float(v) if math.isfinite(v) else None


def _crossings(flown: List[Dict[str, Any]], air: Dict[str, bool], plain: bool) -> Any:
    """One vehicle by several sources is there once (its first: the reference). Only of two that were off the ground: over one that drives or sails, who is the higher is no question."""
    alone: List[Dict[str, Any]] = []
    for o in flown:
        q = _there(o)
        if len(q["t"]) > 1 and not any(one_vehicle(_there(p), q) or one_vehicle(q, _there(p)) for p in alone):
            alone.append(o)
    flown = alone
    if len(flown) < 2:
        return [], 0
    la0, lo0 = float(np.nanmean(np.concatenate([o["lat"] for o in flown]))), float(next(v for v in flown[0]["lon"] if np.isfinite(v)))
    east, north = math.radians(1) * R_EARTH * math.cos(math.radians(la0)), math.radians(1) * R_EARTH
    lines = []
    for o in flown:
        k = np.arange(len(o["t"]))
        if len(k) > POINTS:
            gone = np.flatnonzero(~np.isfinite(o["lat"]) | ~np.isfinite(o["lon"]))       # (its holes stay holes)
            k = np.union1d(path_thin([o["lat"], o["lon"], o["alt"]], POINTS), gone)
        lines.append((_east_of(o["lon"][k], lo0) * east, (o["lat"][k] - la0) * north, np.asarray(o["alt"], dtype=np.float64)[k]))
    found: List[Any] = []
    whose: Dict[Any, Any] = {}
    for i, a in enumerate(flown):
        for j in range(i + 1, len(flown)):
            b = flown[j]
            if not (air[a["id"]] and air[b["id"]]):
                continue
            x = aloft.crossings(lines[i], lines[j])
            found += x
            whose.update({c: (a["id"], b["id"]) for c in x})
    size = max(max(float(np.nanmax(q[m])) for q in lines) - min(float(np.nanmin(q[m])) for q in lines) for m in (0, 1))
    shown, left = aloft.apart(found, size, MOST)
    out = []
    for c in shown:
        la, lo = la0 + c[1] / north, float(_east_of(np.array([lo0 + c[0] / east]), 0.0)[0])
        g, step = (np.zeros(1), np.full(1, np.nan)) if plain else basemap.ground_and_step(np.array([la]), np.array([lo]))
        both = sorted(zip(whose[c], (c[2], c[3])), key=lambda q: -q[1])                    # the upper one first, as it stands
        out.append({"lat": la, "lon": lo, "of": [{"id": i, "h": h, "over": float(h - g[0]) if math.isfinite(float(g[0])) else None} for i, h in both], "step": _step(step[0])})
    return out, left

