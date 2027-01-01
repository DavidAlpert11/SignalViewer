"""What the ground that is known is known to: how far off it may be at a place, by the shape of the heights round it (svcore/under.py reads it)."""
import numpy as np

from app import basemap

SOURCE_M = 10.0                      # m: what the sources of all these heights are off by themselves, 1 in 20 more (SRTM's own figure, relative: 10 m)
BENDS = {"israel": 2.0, "region": 1.6, "world_fine": 2.3}      # 1 in 20 places is further off than so many bends: measured against the real ground (reviews/2_0/map_under_ground.md)


def ground_doubt(lat: np.ndarray, lon: np.ndarray, fetch: bool = True) -> np.ndarray:
    """What the ground is known to (m; 1 in 20 places is further off): a ground between the points of a grid bends unseen by as much as it
    bends from one point to the next, over the two spacings round it. NaN where no height is known."""
    lat, lon = np.asarray(lat, dtype=np.float64), np.asarray(lon, dtype=np.float64)
    _, step = basemap.ground_and_step(lat, lon, fetch=fetch)
    d = np.nan_to_num(np.asarray(step, dtype=np.float64)) / 111_320
    by = np.arange(-2, 3)
    la, lo = (np.broadcast_to(v, (5, 5, len(lat))).ravel() for v in (lat + by[:, None, None] * d, lon + by[None, :, None] * d))
    q = np.asarray(basemap.ground_at(np.clip(la, -85, 85), lo, fetch=fetch), dtype=np.float64).reshape(5, 5, len(lat))
    bend = np.concatenate([(q[2:] + q[:-2] - 2 * q[1:-1]).reshape(15, -1), (q[:, 2:] + q[:, :-2] - 2 * q[:, 1:-1]).reshape(15, -1)])
    out = np.hypot(SOURCE_M, _bends(np.asarray(step)) * np.sqrt(np.mean(np.square(bend), axis=0)))
    return np.where(np.isfinite(step), out, np.nan)


def on_lake(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """Is each place inside one of the lakes the offline map knows? A lake's level changes over the years (some fell by tens of metres since the heights
    were measured), so its height in the data is not the water's today."""
    lat, lon = np.asarray(lat, dtype=np.float64), np.asarray(lon, dtype=np.float64)
    out, ok = np.zeros(len(lat), dtype=bool), np.isfinite(lat) & np.isfinite(lon)
    if not ok.any() or not basemap.available():
        return out
    basemap._load()
    for xy, _k, _r in basemap._visible("ne_lakes", (lat[ok].min(), lon[ok].min(), lat[ok].max(), lon[ok].max()), 0.0):
        x0, y0 = xy.min(axis=0)
        x1, y1 = xy.max(axis=0)
        k = np.flatnonzero(ok & ~out & (lon >= x0) & (lon <= x1) & (lat >= y0) & (lat <= y1))
        inside = np.zeros(len(k), dtype=bool)
        for (ax, ay), (bx, by) in zip(xy, np.roll(xy, -1, axis=0)):          # (a line to the east crosses its shore an odd number of times)
            if ay != by:
                over = (ay > lat[k]) != (by > lat[k])
                inside ^= over & (lon[k] < ax + (lat[k] - ay) * (bx - ax) / (by - ay))
        out[k] = inside
    return out


def _bends(step: np.ndarray) -> np.ndarray:
    """The factor of the grid each spacing is of."""
    return np.select([step < 300, step < basemap.COARSE_M], [BENDS["israel"], BENDS["region"]], BENDS["world_fine"])
