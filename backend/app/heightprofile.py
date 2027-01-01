"""
F5 - the *height profile* of anything with a position: its height and the ground under it along the distance
travelled (any format: a log's GPS, a CSV's lat / lon, a simulation's LLA). The ground comes from the offline
map's elevation (app/basemap.py: the bundled grids, the user's .hgt files, Terrain Tiles kept on the disk or
fetched when the network is allowed); `step_m` says how fine it is where the track runs, and `why` says what to
do when it is coarse or missing. Heavy work stays here: the UI gets at most `n` points.
"""
import math
from typing import Dict, Optional

import numpy as np

from app import basemap
from svcore.holes import holes, rows_marked

R_EARTH = 6_371_008.8
COARSE_M = basemap.COARSE_M


def _dist(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """Distance along the track (m), haversine between successive points."""
    la, lo = np.radians(lat), np.radians(lon)
    dla, dlo = np.diff(la), np.diff(lo)
    a = np.sin(dla / 2) ** 2 + np.cos(la[:-1]) * np.cos(la[1:]) * np.sin(dlo / 2) ** 2
    seg = 2 * R_EARTH * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
    return np.concatenate([[0.0], np.cumsum(seg)])


def profile(t: np.ndarray, lat: np.ndarray, lon: np.ndarray, alt: Optional[np.ndarray] = None,
            n: int = 800, radians: bool = False, alt_ref: str = "msl") -> Dict:
    """{t, d, alt, ground, agl: lists of at most n points, length_m, step_m, source, why}. ValueError when the
    track has no position (the UI then does not offer the profile)."""
    t = np.asarray(t, dtype=np.float64)
    lat = np.asarray(lat, dtype=np.float64)
    lon = np.asarray(lon, dtype=np.float64)
    if radians:
        lat, lon = np.degrees(lat), np.degrees(lon)
    m = min(len(t), len(lat), len(lon))
    t, lat, lon = t[:m], lat[:m], lon[:m]
    a = None if alt is None else np.asarray(alt, dtype=np.float64)[:m]
    ok = np.isfinite(t) & np.isfinite(lat) & np.isfinite(lon) & (np.abs(lat) <= 90) & (np.abs(lon) <= 180) & ~((lat == 0) & (lon == 0))
    if ok.sum() < 2:
        raise ValueError("No position to draw a profile of: the latitude / longitude have fewer than two valid points.")
    hs = holes(t[ok], lat[ok])                                       # where it was not measured: neither its height nor the ground under it
    t, lat, lon = t[ok], lat[ok], lon[ok]
    a = None if a is None else a[ok]
    d = _dist(lat, lon)
    if len(d) > n:                                                   # evenly along the distance, ends kept
        idx = np.unique(np.searchsorted(d, np.linspace(0, d[-1], n)).clip(0, len(d) - 1))
        idx = np.union1d(idx, np.flatnonzero(np.isin(t, hs)))
        t, lat, lon, d = t[idx], lat[idx], lon[idx], d[idx]
        a = None if a is None else a[idx]
    spacing = float(d[-1] / max(1, len(d) - 1)) if len(d) > 1 else None
    g, steps = basemap.ground_and_step(lat, lon, step_m=spacing)
    g = np.asarray(g, dtype=np.float64)
    step = float(np.nanmax(steps)) if np.isfinite(steps).any() else None              # (the furthest apart under any of it)
    has_ground = bool(np.isfinite(g).any())
    if a is not None and has_ground and alt_ref in ("agl", "home"):   # the object's height given over the ground / the start
        a = a + (g if alt_ref == "agl" else (g[np.isfinite(g)][0]))
    if not has_ground:
        why = "No ground heights here: the offline map's elevation data is missing."
    elif step is not None and step > COARSE_M:
        why = (f"The ground is coarse here (a point every {basemap.step_words(step)}): add .hgt elevation files (Settings > Map), "
               "or keep the area's ground heights offline (Map > Keep this area offline…).")
    else:
        why = ""
    length = float(d[-1])
    if len(hs):
        t, (lat, d, g, a_), _ = rows_marked(t, (lat, d, g, a if a is not None else g), hs)
        a = a_ if a is not None else None
        out = np.flatnonzero(np.isnan(d))
        d[out] = (d[out - 1] + d[out + 1]) / 2

    def clean(v: Optional[np.ndarray]):
        if v is None:
            return None
        return [None if not math.isfinite(x) else round(float(x), 2) for x in v]
    agl = None if a is None or not has_ground else a - g
    return {"t": [round(float(x), 4) for x in t], "d": [round(float(x), 1) for x in d], "alt": clean(a),
            "ground": clean(g) if has_ground else None, "agl": clean(agl), "length_m": round(length, 1),
            "step_m": step, "why": why}


AT_ZERO = 5.0                                            # m: heights that begin within this begin at zero
NO_CLIMB = 100.0                                         # m/s: a height that changes faster from one sample to the next was not climbed
UNDER = 15.0                                             # m: the offline ground is coarse; nearer than this says nothing


def zeros_before_fix(t: np.ndarray, alt: np.ndarray) -> int:
    """How many samples at the start are a receiver's zeros before its first fix: exactly 0, and then a jump nothing climbs."""
    ok = np.flatnonzero(np.isfinite(alt) & np.isfinite(t))
    t, alt = np.asarray(t, dtype=np.float64)[ok], np.asarray(alt, dtype=np.float64)[ok]
    if not len(alt) or alt[0] != 0 or not (alt != 0).any():
        return 0
    k = int(np.argmax(alt != 0))
    return int(ok[k]) if abs(alt[k]) > max(UNDER, NO_CLIMB * float(t[k] - t[k - 1])) else 0


def _from_zero(t: np.ndarray, alt: np.ndarray, a: np.ndarray, g: np.ndarray) -> bool:
    """Heights that begin at zero where the ground is far under the sea (the Kinneret, the Dead Sea) and rise from there: such a flight did not begin
    that high over it. Nothing in them says so, it is a guess (`guess`), and only where nothing speaks against it: read so, the track may not go under
    the ground (a barometer drifts some metres by the landing), and zeros that end in a jump are a receiver's before its first fix. `a`, `g`: places along the way, `alt`: every sample."""
    if not (float(g[0]) < -UNDER and abs(float(alt[0])) <= AT_ZERO):
        return False
    if zeros_before_fix(t, alt):
        return False
    return float(a.max()) >= UNDER and float(np.mean(g[0] + a - g < -UNDER)) <= 0.02


def under_as_home(alt: np.ndarray, ground: np.ndarray) -> bool:
    """Would these heights, read as above where they began, put the track under the ground?"""
    ok = np.isfinite(alt) & np.isfinite(ground)
    return bool(ok.any()) and float(np.median((ground[ok][0] + alt - ground)[ok])) < -UNDER


def heights_read(t: np.ndarray, lat: np.ndarray, lon: np.ndarray, alt: np.ndarray, kind: str = "") -> Dict:
    """What a recording's heights are heights above, where nothing says (GEN 7: a track is never drawn under the ground): above
    the sea - unless that puts most of its way under the ground; then above the place it began ("home"), and a vehicle that
    drives is on the ground ("ground"). So too, as a guess (`guess`), where they begin at
    zero and the ground there is far under the sea (_from_zero). {ref, under (m: how deep the sea level's reading would put it), base (the ground where it
    began, m), step (m: how far apart the heights it was read from are)}. The heights kept on this computer only: nothing is fetched for a guess."""
    out: Dict = {"ref": "msl", "under": 0.0, "base": 0.0}
    t, lat, lon, alt = (np.asarray(v, dtype=np.float64) for v in (t, lat, lon, alt))
    ok = np.isfinite(t) & np.isfinite(lat) & np.isfinite(lon) & np.isfinite(alt) & (np.abs(lat) <= 90) & (np.abs(lon) <= 180) & ~((lat == 0) & (lon == 0))
    if ok.sum() < 20 or not basemap.available():
        return out
    k = np.unique(np.linspace(0, int(ok.sum()) - 1, 200).astype(int))              # (places along the way asked for their ground)
    la, lo, a = lat[ok][k], lon[ok][k], alt[ok][k]
    got, steps = basemap.ground_and_step(la, lo, fetch=False)
    g = np.asarray(got, dtype=np.float64)
    see = np.isfinite(g)
    if see.sum() < 20:
        return out
    out["step"] = float(np.nanmax(steps))
    over = (a - g)[see]
    if _from_zero(t[ok], alt[ok], a[see], g[see]):
        return {"ref": "ground" if kind == "vehicle" else "home", "under": 0.0, "base": float(g[see][0]), "step": out["step"], "guess": True}
    if float(np.median(over)) > -UNDER or float(np.mean(over < 0)) < 0.5:
        return out
    return {"ref": "ground" if kind == "vehicle" else "home", "under": float(-np.median(over)), "base": float(g[see][0]), "step": out["step"]}


def vectors_along(t: np.ndarray, lat: np.ndarray, lon: np.ndarray, vn: np.ndarray, ve: np.ndarray,
                  alt: Optional[np.ndarray] = None, n: int = 40, radians: bool = False, alt_ref: str = "msl") -> Dict:
    """F6: any two signals (north, east components - a wind, a velocity, a force) as arrows along the track: n
    places evenly along the distance, each with its components at that moment. {t, lat, lon, alt, vn, ve, max}."""
    t = np.asarray(t, dtype=np.float64)
    lat = np.asarray(lat, dtype=np.float64)
    lon = np.asarray(lon, dtype=np.float64)
    if radians:
        lat, lon = np.degrees(lat), np.degrees(lon)
    m = min(len(t), len(lat), len(lon), len(vn), len(ve))
    t, lat, lon = t[:m], lat[:m], lon[:m]
    vn, ve = np.asarray(vn, dtype=np.float64)[:m], np.asarray(ve, dtype=np.float64)[:m]
    a = None if alt is None else np.asarray(alt, dtype=np.float64)[:m]
    ok = (np.isfinite(t) & np.isfinite(lat) & np.isfinite(lon) & np.isfinite(vn) & np.isfinite(ve)
          & (np.abs(lat) <= 90) & (np.abs(lon) <= 180) & ~((lat == 0) & (lon == 0)))
    if ok.sum() < 2:
        raise ValueError("No arrows to draw: the position and the two components have fewer than two valid samples together.")
    t, lat, lon, vn, ve = t[ok], lat[ok], lon[ok], vn[ok], ve[ok]
    a = None if a is None else a[ok]
    d = _dist(lat, lon)
    idx = np.unique(np.searchsorted(d, np.linspace(0, d[-1], max(2, n))).clip(0, len(d) - 1))
    t, lat, lon, vn, ve = t[idx], lat[idx], lon[idx], vn[idx], ve[idx]
    a = None if a is None else a[idx]
    if a is not None and alt_ref in ("agl", "home") and basemap.available():
        g = np.asarray(basemap.ground_at(lat, lon, fetch=False), dtype=np.float64)
        if np.isfinite(g).any():
            a = a + (np.nan_to_num(g, nan=float(np.nanmedian(g))) if alt_ref == "agl" else g[np.isfinite(g)][0])
    r = lambda v, k: [round(float(x), k) for x in v]   # noqa: E731
    return {"t": r(t, 4), "lat": r(lat, 7), "lon": r(lon, 7), "alt": None if a is None else r(a, 2), "vn": r(vn, 3), "ve": r(ve, 3),
            "max": round(float(np.max(np.hypot(vn, ve))), 3)}
