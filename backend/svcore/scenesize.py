"""INS-L: what a 3D scene draws at a size of its own - a vehicle's model, the pole of a point - follows the size of the scene
it is in, so a 30 m site is not under a 15 m aeroplane and 30 m poles. The app's map has the same rule
(frontend/src/sceneSize.ts; shared cases: tests/data/scene_size_cases.json). Pure numpy."""
import math
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

M_DEG = 111194.9
NEAR = 300.0             # m: a place belongs to the scene of the tracks when it is this near to them; a larger scene needs no rule
POLE_MOST = 30.0


def _corners(p: Dict) -> List[Tuple[float, float, Optional[float]]]:
    pts = p.get("points") or [[p["lat"], p["lon"]]]
    out = [(float(a), float(b), p.get("alt")) for a, b in pts]
    return out + ([(out[0][0], out[0][1], float(p["top"]))] if p.get("top") is not None else [])


def scene_size(tracks: Sequence[Dict], places: Sequence[Dict]) -> float:
    """The size of a scene (m, corner to corner): its tracks (lat, lon, alt arrays) with the places beside them; with no
    track, its places."""
    cols = [np.concatenate([np.asarray(t[k], dtype=np.float64) if t.get(k) is not None else np.full(len(t["lat"]), np.nan) for t in tracks]) if tracks
            else np.zeros(0) for k in ("lat", "lon", "alt")]
    ok = np.isfinite(cols[0]) & np.isfinite(cols[1])
    la, lo, h = (c[ok] for c in cols)
    pts = []
    c0 = math.cos(math.radians((la.min() + la.max()) / 2)) if len(la) else 1.0
    for p in places:
        cs = _corners(p)
        if not len(la) or any(math.hypot(max(la.min() - a, a - la.max(), 0) * M_DEG, max(lo.min() - b, b - lo.max(), 0) * M_DEG * c0) <= NEAR for a, b, _ in cs):
            pts += cs
    la, lo = np.r_[la, [q[0] for q in pts]], np.r_[lo, [q[1] for q in pts]]
    h = np.r_[h[np.isfinite(h)], [q[2] for q in pts if q[2] is not None]]
    if not len(la):
        return 0.0
    c = math.cos(math.radians((la.min() + la.max()) / 2))
    return math.sqrt((float(np.ptp(la)) * M_DEG) ** 2 + (float(np.ptp(lo)) * M_DEG * c) ** 2 + (float(np.ptp(h)) ** 2 if len(h) else 0.0))


def pole_of(size: float) -> float:
    """how tall a point's pole stands: a tenth of the scene, 30 m at the most (and with nothing to measure by)"""
    return min(POLE_MOST, max(0.5, size / 10)) if size > 0 else POLE_MOST


def reach_of(own: float, size: float, stated: Optional[float] = None) -> float:
    """a vehicle's half size (m): as stated; else its model's own, never more than a fortieth of the scene"""
    return stated if stated else min(own, size / 40) if size > 0 else own


def drawn_px(base: float, true: float, gap: float) -> float:
    """How large (px, across) a vehicle is drawn: large enough to be seen (`base`), smaller where something else is `gap` px from it, never under
    its true size (frontend/src/sceneSize.ts drawnPx)."""
    return max(true, base) if gap < 3 else max(true, min(base, max(14.0, 0.7 * gap)))


def is_larger(px: float, true: float) -> bool:
    """Drawn larger than it is: the picture says "not to scale"."""
    return px > 1.15 * true


TINT_PX = (110.0, 260.0)


def whole_tint(px: float) -> float:
    """how much of the whole body takes the object's colour, by the size it is drawn at (`px` across its sphere; the body is
    about half of that): all of it from far, its accents alone near, blended between - the app's map has the same rule
    (frontend/src/components/globe3dParts.ts wholeTint)"""
    k = min(1.0, max(0.0, (TINT_PX[1] - px) / (TINT_PX[1] - TINT_PX[0])))
    return k * k * (3 - 2 * k)


def stands_still(track: Dict) -> bool:
    """a track that stays on one point for the whole recording (within a metre): what stands there is a structure, not a
    vehicle - a person's own model of it is drawn at its true size, never enlarged to be seen from far, never hidden near"""
    return len(track["lat"]) > 0 and scene_size([track], []) < 1
