"""How a track stands over the ground: is the vehicle off it, how high was it at its highest, and where two tracks cross as seen from above.

One place decides: the app's map asks (/api/track_heights) and the report's 3D view reads the same (app/scene3d.py). Heights in metres above
the sea, as they are drawn; the ground under them from the offline map. Known answers: tests/test_aloft.py."""
from typing import List, Optional, Sequence, Tuple

import numpy as np

FLIES = ("drone", "uav", "missile")
DRIVES = ("vehicle", "ship")
RISES, RISES_UNNAMED = 5.0, 30.0      # m over the lowest it was: one that flies leaves the ground at 5 (as story.py's takeoff); the ground known every 139 m is a dozen metres off, both ways
OVER_UNNAMED = 15.0                   # m over the ground itself, besides: at the mouth of a tunnel the known ground is a dozen metres off
UP, UP_UNNAMED = 50.0, 150.0          # m over the ground all the way, never lower: past a receiver's own zero (the geoid is up to 107 m from the ellipsoid)
HOLD = 3.0                            # s, or a tenth of the recording: not one wild sample

Line = Tuple[np.ndarray, np.ndarray, np.ndarray]      # east, north, height
Crossing = Tuple[float, float, float, float]          # east, north, the first one's height, the second one's


def _middle(v: np.ndarray) -> np.ndarray:
    """Each value the median of the five round it: one wild sample is no height."""
    if len(v) < 5:
        return v
    w = np.lib.stride_tricks.sliding_window_view(np.pad(v, 2, mode="edge"), 5)
    return np.median(w, axis=1)


def aloft(t: np.ndarray, h: np.ndarray, ground: np.ndarray, kind: str = "", ref: str = "msl", spread: Optional[np.ndarray] = None) -> bool:
    """Was it off the ground? `h` and `ground` above the sea; `ref`: what its heights were recorded above - from the ground ("agl") or from where
    it began ("home") their zero is known, above the sea it is the lowest it was. `kind`: "" when nothing says what it is (then it has to rise more); `spread`: how
    much the ground may differ from `ground` where its heights are kilometres apart (basemap.ground_spread)."""
    if kind in DRIVES:
        return False
    t, h, ground = (np.asarray(v, dtype=np.float64) for v in (t, h, ground))
    wide = np.zeros(len(t)) if spread is None or ref == "agl" else np.nan_to_num(np.asarray(spread, dtype=np.float64))
    ok = np.isfinite(t) & np.isfinite(h) & np.isfinite(ground)
    if ok.sum() < 2:
        return False
    t, over = t[ok], _middle((h - ground)[ok])
    sure = over - wide[ok]
    known = kind in FLIES
    zero = 0.0 if ref in ("home", "agl") else float((over + wide[ok]).min())      # (the ground may be wrong there too)
    up = (sure >= zero + (RISES if known else RISES_UNNAMED)) | (sure >= (UP if known else UP_UNNAMED))
    up &= over >= (RISES if known else OVER_UNNAMED)               # (out of a tunnel, or up from under the water: a rise, and not over the ground)
    edge = np.flatnonzero(np.diff(np.r_[0, up.astype(int), 0]))
    a, b = edge[::2], edge[1::2] - 1
    need = min(HOLD, 0.1 * float(t[-1] - t[0]))
    return bool(((b > a) & (t[b] - t[a] >= need)).any())


def _wild(h: np.ndarray) -> np.ndarray:
    """Single samples that stand out of both their neighbours by far more than the track changes from one sample to the next."""
    ok = np.flatnonzero(np.isfinite(h))
    out = np.zeros(len(h), dtype=bool)
    v = h[ok]
    if len(v) < 4:
        return out
    step = np.abs(np.diff(v))
    usual = float(np.median(step[step > 0])) if (step > 0).any() else 0.0
    beside = np.maximum(np.r_[-np.inf, v[:-1]], np.r_[v[1:], -np.inf])
    out[ok] = v - beside > 10 * usual + 5
    return out


def peak(h: np.ndarray, ground: np.ndarray) -> Optional[Tuple[int, float]]:
    """(which sample is the highest, its height over the ground there); None: no height, no ground known under it, or it is
    not over the ground there. One wild sample is not the highest."""
    h, ground = np.asarray(h, dtype=np.float64), np.asarray(ground, dtype=np.float64)
    h = np.where(_wild(h), np.nan, h) if len(h) else h
    if not np.isfinite(h).any():
        return None
    i = int(np.nanargmax(h))
    return (i, float(h[i] - ground[i])) if h[i] - ground[i] > 0 else None


def crossings(a: Line, b: Line) -> List[Crossing]:
    """Where two tracks cross seen from above, in the order of the first. A sample is of the stretch that begins with it, so a crossing at one is
    one; along each other is not across; none where either has no place or no height (a NaN row)."""
    ax, ay, ah = (np.asarray(v, dtype=np.float64) for v in a)
    bx, by, bh = (np.asarray(v, dtype=np.float64) for v in b)
    if len(ax) < 2 or len(bx) < 2:
        return []
    out: List[Tuple[float, Crossing]] = []
    STEP = 64                                                       # (the stretches by 64: only boxes that meet are looked into)
    ends = lambda v, i: v[i:i + STEP + 1]                           # noqa: E731
    boxes = []
    for j in range(0, len(bx) - 1, STEP):
        x, y = ends(bx, j), ends(by, j)
        if np.isfinite(x).any():
            boxes.append((j, np.nanmin(x), np.nanmax(x), np.nanmin(y), np.nanmax(y)))
    for i in range(0, len(ax) - 1, STEP):
        x, y, h = ends(ax, i), ends(ay, i), ends(ah, i)
        if not np.isfinite(x).any():
            continue
        x0, x1, y0, y1 = np.nanmin(x), np.nanmax(x), np.nanmin(y), np.nanmax(y)
        rx, ry = np.diff(x)[:, None], np.diff(y)[:, None]
        for j, p0, p1, q0, q1 in boxes:
            if p1 < x0 or p0 > x1 or q1 < y0 or q0 > y1:
                continue
            u, v, k = ends(bx, j), ends(by, j), ends(bh, j)
            sx, sy = np.diff(u)[None, :], np.diff(v)[None, :]
            with np.errstate(invalid="ignore", divide="ignore"):
                det = rx * sy - ry * sx
                dx, dy = u[None, :-1] - x[:-1, None], v[None, :-1] - y[:-1, None]
                f, g = (dx * sy - dy * sx) / det, (dx * ry - dy * rx) / det
                last_a, last_b = i + np.arange(len(x) - 1) == len(ax) - 2, j + np.arange(len(u) - 1) == len(bx) - 2
                hit = (det != 0) & (f >= 0) & (g >= 0) & ((f < 1) | (f == 1) & last_a[:, None]) & ((g < 1) | (g == 1) & last_b[None, :])
            for m, n in zip(*np.nonzero(hit)):
                fa, fb = float(f[m, n]), float(g[m, n])
                ha, hb = h[m] + fa * (h[m + 1] - h[m]), k[n] + fb * (k[n + 1] - k[n])
                if np.isfinite(ha) and np.isfinite(hb):
                    out.append((i + m + fa, (float(x[m] + fa * (x[m + 1] - x[m])), float(y[m] + fa * (y[m + 1] - y[m])), float(ha), float(hb))))
    return [c for _, c in sorted(out)]


def apart(found: Sequence[Crossing], size: float, most: int) -> Tuple[List[Crossing], int]:
    """At most `most` of them, none nearer to another than a twelfth of the picture (`size`): (the shown, how many were left out). Those where the
    two pass nearest in height first - there one asks which was above."""
    shown: List[Crossing] = []
    for c in sorted(found, key=lambda q: abs(q[2] - q[3])):
        if len(shown) < most and all(np.hypot(c[0] - s[0], c[1] - s[1]) >= size / 12 for s in shown):
            shown.append(c)
    return shown, len(found) - len(shown)
