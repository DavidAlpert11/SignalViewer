"""TB3 / TB4 (owner, 2026-12-02: "plots like contourf with x-y-z, and a histogram - in Recordings too"): the numbers
behind two pictures, computed on every point (CLAUDE.md: no point is left out of a picture).

- `histograms`: the counts of several series on shared bin edges (so their bars compare), with each series' n, mean,
  standard deviation and median.
- `xyz_grid`: Z as a function of X and Y on a regular grid, for filled contours. Every point counts: they are first
  averaged per small cell (all of them, O(n)), then the cells' centres are joined by a linear interpolation over their
  triangulation (what a contourf of scattered points does) - inside their hull, and not across a triangle far longer
  than the points' own spacing (a gap with no points); there it stays empty (NaN).
"""
from typing import Dict, List, Optional, Sequence

import numpy as np

MAX_BINS = 400


def _auto_bins(vals: List[np.ndarray], lo: float, hi: float) -> int:
    """Freedman-Diaconis (robust to outliers), kept between 10 and 200 bins. The quartiles are read from a fine count
    (4096 bins, one O(n) pass, no sort): they only choose how many bars - every count is still exact."""
    n = sum(len(v) for v in vals)
    if n < 2 or hi <= lo:
        return 10
    fine = sum(np.histogram(v, bins=4096, range=(lo, hi))[0] for v in vals)
    c = np.cumsum(fine)
    step = (hi - lo) / 4096
    q25, q75 = (lo + step * (np.searchsorted(c, q * c[-1]) + 0.5) for q in (0.25, 0.75))
    w = 2 * (q75 - q25) / np.cbrt(n)
    n = int(np.ceil((hi - lo) / w)) if w > 0 else int(np.sqrt(n))
    return int(min(200, max(10, n)))


def histograms(series: Sequence[np.ndarray], bins: Optional[int] = None,
               lo: Optional[float] = None, hi: Optional[float] = None) -> Dict:
    """Counts of each series on one set of edges. `bins` None: chosen from the data; `lo` / `hi`: the range (default:
    every finite value). Values outside the range are counted apart (below / above), never dropped silently."""
    vals = [np.asarray(s, dtype=np.float64) for s in series]
    vals = [v if np.isfinite(v).all() else v[np.isfinite(v)] for v in vals]       # a copy only when there are NaNs
    if not any(len(v) for v in vals):
        raise ValueError("No values to count: the signals have no finite samples in this range.")
    a = min(float(v.min()) for v in vals if len(v)) if lo is None else float(lo)
    b = max(float(v.max()) for v in vals if len(v)) if hi is None else float(hi)
    if b - a <= 1e-9 * max(abs(a), abs(b)):    # one value only (RG12: or one within rounding - a period of exactly
        m = (a + b) / 2                        # 20 ms read as 20 ± 3e-12): one bin around it, as wide as the value is small
        w = abs(m) * 0.01 if m else 0.5
        a, b = m - w, m + w
    n = int(bins) if bins else _auto_bins(vals, a, b)
    n = int(min(MAX_BINS, max(1, n)))
    edges = np.linspace(a, b, n + 1)
    out: List[Dict] = []
    for v in vals:
        # equal bins over (a, b): numpy's direct path (no search per value); the last bin holds b, as np.histogram does
        c = np.histogram(v, bins=n, range=(a, b))[0] if len(v) else np.zeros(n, dtype=np.int64)
        out.append({"counts": c.astype(np.int64), "n": int(len(v)), "below": int(np.sum(v < a)), "above": int(np.sum(v > b)),
                    "mean": float(v.mean()) if len(v) else None, "std": float(v.std()) if len(v) else None,
                    "median": float(np.median(v)) if len(v) else None})
    return {"edges": edges, "series": out}


def xyz_grid(x: np.ndarray, y: np.ndarray, z: np.ndarray, n: int = 120, cells: int = 200) -> Dict:
    """Z over an n x n grid of X and Y (row-major, y rows from y0 up), NaN outside the points' hull.
    `cells`: the averaging cells per axis before the interpolation."""
    x, y, z = (np.asarray(a, dtype=np.float64) for a in (x, y, z))
    ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(z)
    x, y, z = x[ok], y[ok], z[ok]
    if len(x) < 3:
        raise ValueError("Too few points for contours: at least 3 with an X, a Y and a Z are needed.")
    x0, x1, y0, y1 = float(x.min()), float(x.max()), float(y.min()), float(y.max())
    if x1 <= x0 or y1 <= y0:
        raise ValueError("X or Y does not change over these points: contours need both to vary.")
    n = int(min(400, max(10, n)))
    cells = int(min(1000, max(n, cells)))
    # 1. every point into its cell: the mean X, Y and Z of each occupied cell
    ix = np.minimum(((x - x0) / (x1 - x0) * cells).astype(np.int64), cells - 1)
    iy = np.minimum(((y - y0) / (y1 - y0) * cells).astype(np.int64), cells - 1)
    key = iy * cells + ix
    # counted straight into the cells (O(n), no sort)
    cnt = np.bincount(key, minlength=cells * cells)
    uniq = np.flatnonzero(cnt)
    cnt = cnt[uniq]
    mx = np.bincount(key, weights=x, minlength=cells * cells)[uniq] / cnt
    my = np.bincount(key, weights=y, minlength=cells * cells)[uniq] / cnt
    mz = np.bincount(key, weights=z, minlength=cells * cells)[uniq] / cnt
    gx = np.linspace(x0, x1, n)
    gy = np.linspace(y0, y1, n)
    GX, GY = np.meshgrid(gx, gy)
    # 2. the cells joined linearly over their triangulation (a contourf of scattered points)
    grid: Optional[np.ndarray] = None
    method = "linear"
    if len(uniq) >= 3:
        try:
            from scipy.interpolate import LinearNDInterpolator
            from scipy.spatial import Delaunay
            sx, sy = x1 - x0, y1 - y0         # scaled to a unit square: an axis in thousands does not flatten the triangles
            pts = np.column_stack([(mx - x0) / sx, (my - y0) / sy])
            tri = Delaunay(pts)
            qx, qy = (GX - x0) / sx, (GY - y0) / sy
            grid = LinearNDInterpolator(tri, mz)(qx, qy)
            # a triangle far longer than the points' own spacing bridges a gap with no points (a track's loop, a
            # sweep's missing corner): left empty, not painted as if measured. Long = its longest side above 20 % of
            # the plot, or 3 x the cells' usual distance to their nearest neighbour when the points are sparser (a
            # coarse grid of parameters); a gap between two neighbouring lines of measurements (an engine swept at
            # fixed speeds) is shorter and is filled, as a contourf of these points would
            from scipy.spatial import cKDTree
            nn = cKDTree(pts).query(pts, k=2)[0][:, 1] if len(pts) > 1 else np.array([0.0])
            longest = max(0.2, 3 * float(np.median(nn)))
            tp = pts[tri.simplices]
            edge = np.max(np.linalg.norm(tp - np.roll(tp, 1, axis=1), axis=2), axis=1)
            long_ = edge > longest
            if long_.any():
                simp = tri.find_simplex(np.column_stack([qx.ravel(), qy.ravel()])).reshape(qx.shape)
                grid[(simp >= 0) & long_[np.maximum(simp, 0)]] = np.nan
        except Exception:                      # the points on one line (Qhull): the cells' means as they are
            grid = None
    if grid is None:
        method = "cells"
        jx = np.minimum(((mx - x0) / (x1 - x0) * n).astype(np.int64), n - 1)
        jy = np.minimum(((my - y0) / (y1 - y0) * n).astype(np.int64), n - 1)
        s = np.zeros(n * n)
        c = np.zeros(n * n)
        np.add.at(s, jy * n + jx, mz)
        np.add.at(c, jy * n + jx, 1)
        with np.errstate(invalid="ignore", divide="ignore"):
            grid = (s / c).reshape(n, n)
    fin = grid[np.isfinite(grid)]
    return {"x0": x0, "x1": x1, "y0": y0, "y1": y1, "nx": n, "ny": n, "z": grid.astype(np.float32),
            "zlo": float(fin.min()) if len(fin) else float(z.min()), "zhi": float(fin.max()) if len(fin) else float(z.max()),
            "points": int(len(x)), "cells": int(len(uniq)), "method": method}
