"""What the report's 3D view and what is said of heights share: metres about a place, one vehicle by two sources, the curtain, and the heights
in words (the app's map: frontend/src/relief.ts, components/globe/heights.ts). Read by scene3d.py and heights_seen.py; it reads neither."""
import math
from typing import Dict, List, Optional, Tuple

import numpy as np

from app import basemap, mapimage
from svcore.story import _said, fmt_dist

R_EARTH = 6378137.0


def enu(lat, lon, lat0: float, lon0: float):
    e = np.radians(np.asarray(lon, dtype=np.float64) - lon0) * R_EARTH * math.cos(math.radians(lat0))
    n = np.radians(np.asarray(lat, dtype=np.float64) - lat0) * R_EARTH
    return e, n


def apart(o: Dict, q: Dict) -> float:
    """How far two tracks are from each other most of the time (the median, m); infinite when they share no time."""
    if len(q["t"]) < 2:
        return math.inf
    lat, lon, alt = (np.interp(o["t"], q["t"], q[k], left=np.nan, right=np.nan) for k in ("lat", "lon", "alt"))
    e, n = enu(o["lat"], o["lon"], float(o["lat"][0]), float(o["lon"][0]))
    e2, n2 = enu(lat, lon, float(o["lat"][0]), float(o["lon"][0]))
    d = np.sqrt((e - e2) ** 2 + (n - n2) ** 2 + np.nan_to_num(np.asarray(o["alt"]) - alt) ** 2)
    return float(np.nanmedian(d)) if np.isfinite(d).sum() > 2 else math.inf


def one_vehicle(o: Dict, q: Dict) -> bool:
    """One vehicle by two sources, as the app's map has it (components/globe/tracks.ts useKinds, mayBeOne)."""
    if o.get("paper") and not (o.get("one_of") and q.get("one_of")):
        return False
    return apart(o, q) < (100 if o.get("one_of") and q.get("one_of") else 20)


def cut(o: Dict, part: slice, *cols: np.ndarray) -> List[np.ndarray]:
    """The points of a track to draw as a line, broken where the object has no place (its `cuts`)."""
    k = np.arange(len(o["t"]))[part]
    at = np.flatnonzero(np.isin(k[:-1], o["cuts"])) + 1
    return [np.insert(np.asarray(c, dtype=np.float64)[part], at, np.nan) for c in cols]


def turned(yaw: float, pitch: float, roll: float, f, right, up):
    """A vehicle's own axes (its nose, right, up; radians) as east, north, up: roll + = the right wing down, pitch + = the nose up."""
    r1, u1 = right * math.cos(roll) + up * math.sin(roll), -right * math.sin(roll) + up * math.cos(roll)
    f2, u2 = f * math.cos(pitch) - u1 * math.sin(pitch), f * math.sin(pitch) + u1 * math.cos(pitch)
    return f2 * math.sin(yaw) + r1 * math.cos(yaw), f2 * math.cos(yaw) - r1 * math.sin(yaw), u2


OUTLINE: List[List[Tuple[float, float, float]]] = [[(1, 0, 0), (-.8, .8, 0), (-.4, 0, 0), (-.8, -.8, 0), (1, 0, 0)], [(-.4, 0, 0), (-.9, 0, .45), (-.8, 0, 0)]]   # as the app's relief.ts


def relief_of(o: Dict) -> Optional[Dict]:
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
                    de, dn, du = turned(y, p, r, f, right, up)
                    pts.append([e[i] + size * de, n[i] + size * dn, u[i] + size * du])
                craft.append(pts)
    # across its longest direction, from the south: the map keeps its north up there
    _val, vec = np.linalg.eigh(np.cov(np.vstack([e, n])))
    side = vec[:, 0] if vec[1, 0] <= 0 else -vec[:, 0]
    top = [[float(u[i]) for i in way_at[stretch == k]] for k in np.unique(stretch)]
    return {"drops": drops, "ground": ground, "top": top, "craft": craft, "side": [float(side[0]), float(side[1])]}


def with_holes(o: Dict, w: Dict) -> Dict:
    """An object as heights_seen reads it: an empty row in each hole, no height where none was recorded."""
    t, lat, lon, alt = cut(o, slice(None), o["t"], o["lat"], o["lon"], o["alt"])
    return {**o, "id": o["name"], "t": t, "lat": lat, "lon": lon, "alt": alt if w.get("alt") else None, "ref": w.get("altRef")}


def over_words(lang: str) -> Dict[str, str]:
    return dict(mapimage.PAGE_STRINGS["he" if lang == "he" else "en"]["over"])          # type: ignore[arg-type]


def _whole(m: float, units: str, lang: str) -> str:
    """A height in whole metres or feet, as the app's map has it: a tenth is not known."""
    ft = units == "imperial"
    return _said(f"{m / 0.3048:.0f} ft" if ft else f"{m:.0f} m", lang) if abs(m) < (1852 if ft else 1000) else fmt_dist(m, units, lang)


def under_said(low: Dict[str, Dict], names: List[str], units: str, lang: str) -> str:
    """The one line of a track that does not fit the ground, as the app's map writes it (globe/hidden.ts underSaid)."""
    W, of = mapimage.PAGE_STRINGS["he" if lang == "he" else "en"], sorted((n for n in names if n in low), key=lambda n: -low[n]["by"])
    if not of:
        return ""
    u, p = low[of[0]], round(100 * low[of[0]]["share"])
    text = str(W["underSaid"]).format(p=p if p >= 1 else "< 1", name=of[0], by=_whole(u["by"], units, lang), d=basemap.step_words(u["step"], lang))
    return text + (" " + str(W["underMore"]).format(n=len(of) - 1) if len(of) > 1 else "")


def heights_said(said: Dict, objs: List[Dict], lat0: float, lon0: float, plain: bool, units: str, lang: str) -> List[Dict]:
    """The highest point and the crossings in words, as the app's map writes them (globe/heights.ts), in the scene's metres."""
    W, color = mapimage.PAGE_STRINGS["he" if lang == "he" else "en"], {o["name"]: o["color"] for o in objs}

    def far(m: float, step: Optional[float]) -> str:
        return ("≈ " if (step or 0) > basemap.COARSE_M else "") + _whole(m, units, lang)
    out: List[Dict] = []

    def put(kind: str, lat: float, lon: float, h: float, text: List[str], who: str) -> None:
        e, n = enu(np.array([lat]), np.array([lon]), lat0, lon0)
        out.append({"kind": kind, "e": round(float(e[0]), 1), "n": round(float(n[0]), 1), "u": round(h, 1), "text": text, "color": color[who]})
    p = said["peak"]
    if p:
        put("peak", p["lat"], p["lon"], p["h"], [str(W["peakPlain" if plain else "peakOver"]).format(h=far(p["over"], p["step"]))], p["id"])
    for k, c in enumerate(said["crossings"]):
        over = all(q["over"] is not None and q["over"] >= 0 for q in c["of"])      # (one under the ground known here: above the sea, both)
        text = [f"{q['id']} · {far(q['over'] if over else q['h'], c['step'])}" for q in c["of"]]
        text[1] += " " + str(W["overPlain"] if plain else over_words(lang)["agl" if over else "msl"])
        if said["left"] and k == len(said["crossings"]) - 1:
            text.append(str(W["crossMore"]).format(n=said["left"]))
        put("cross", c["lat"], c["lon"], c["of"][0]["h"], text, c["of"][0]["id"])
    return out
