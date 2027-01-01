"""
What stands on the drawn landscape (MAP M7, docs/dev/briefs/MAP_2_0.md): houses, trees and bridges by rule, anywhere in the world, from what comes with
the app and nothing else. NONE OF IT IS REAL but the crossing under a bridge: it is a landscape, says so on the picture, keeps off the track, and
nothing in the app may measure from it, count it or write of it (only the map's own route imports this file; tests/test_scenery.py).

  * stand(x, y): everything of one tile, by the place alone. It reads what the ground is drawn from (basemap.land_facts, natural.lie, natural.lots),
    so a house stands on its drawn lot and a tree in its drawn wood; the same place gives the same things on every computer
  * clear(): what may stay beside a track: nothing within ASIDE_M of it, and within AROUND_M nothing higher than SHARE of its height there
  * around(): both, and fewer the farther from the track (none past NEAR_M)
  * glb(): a tile's things as one glTF mesh in quantised numbers, so that the page only loads it
"""
import hashlib
import json
import math
import struct
import threading
from dataclasses import dataclass, fields
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from app import basemap, natural
from svcore.recent import Recent

LEVEL = 15                       # the tiles of things: of the web-Mercator plane, 1.2 km at the equator
SIZE, PAD = 256, 56              # pixels a tile's facts are read at (4.8 m of the plane each), and round it
NEAR_M, FULL_M = 2_000.0, 500.0  # nothing stands farther from the track than this; to FULL_M everything, from there fewer
LIGHT_NEAR_M, LIGHT_FULL_M = 700.0, 0.0              # with no graphics card
ASIDE_M, AROUND_M, SHARE = 30.0, 150.0, 0.5              # the contract with the flight (the module's head)
LOW_M, RISE = 7.0, 0.02          # past AROUND_M a thing may be this much higher at once, and with each metre: a track lies in a bowl, seen from the side
STEP_M = 8.0                     # a track is looked at every so many metres, at least
FEW = 250                        # trees of a tile that are never made fewer
STEEP = 0.25                     # no house on a steeper slope (metres up to one along)
FLOOR_M = 3.1
BEACH_M = 35.0                   # the sand at the sea or a lake is open
KEPT = 70                        # tiles kept in memory: some 35 MB of the densest wood; what stands round a place is 20 - 60 of them
KINDS = ("house", "block", "tower", "tree", "palm", "conifer", "bridge")
HOUSE, BLOCK, TOWER, TREE, PALM, CONIFER, BRIDGE = range(7)
M_LAT, EARTH_M = 111_320.0, 6_371_000.0
TERRAIN_LEVEL = 15               # the ground's triangles near a camera some 1 km off: 10 m


@dataclass
class Things:
    """Columns, one row a thing."""
    kind: np.ndarray                                     # of KINDS
    at: np.ndarray                                       # lon, lat of its middle
    size: np.ndarray                                     # metres along and across
    turn: np.ndarray                                     # of its length, radians from east to north
    h: np.ndarray                                        # metres over its floor, a roof's ridge included
    floor: np.ndarray                                    # the lowest ground under it, m above the sea
    roof: np.ndarray                                     # of h, what a pitched roof takes (0: a flat one)
    tone: np.ndarray                                     # 0..1, its own
    dry: np.ndarray                                      # of its place, 0..1
    snow: np.ndarray
    ends: np.ndarray                                     # a bridge's piece: the height of its deck at its two ends, and 1 where a pier stands under the first
    span: np.ndarray                                     # ... and where the whole bridge begins and ends: lon, lat, lon, lat

    def __len__(self) -> int:
        return len(self.kind)

    def __getitem__(self, i: Any) -> "Things":
        return Things(*(getattr(self, f.name)[i] for f in fields(self)))

    def names(self) -> np.ndarray:
        return np.array(KINDS)[self.kind] if len(self) else np.zeros(0, dtype="<U7")

    def mark(self) -> str:
        """Says whether two are the same things (to a centimetre)."""
        return hashlib.md5(b"".join(np.rint(getattr(self, f.name) * (1e7 if f.name in ("at", "span") else 100)).astype("<i8").tobytes() for f in fields(self))).hexdigest()

    @property
    def nbytes(self) -> int:
        return sum(getattr(self, f.name).nbytes for f in fields(self))

    @staticmethod
    def of(kind: Any, lon: Any, lat: Any, size: Any, h: Any, floor: Any, turn: Any = 0.0, roof: Any = 0.0, tone: Any = 0.5, dry: Any = 0.0, snow: Any = 0.0, ends: Any = None, span: Any = None) -> "Things":
        n = len(lon)
        fill = lambda v, t=np.float32: np.broadcast_to(np.asarray(v, dtype=t), (n,)).copy()      # noqa: E731
        k = fill(KINDS.index(kind) if isinstance(kind, str) else kind, np.int8)
        return Things(k, np.column_stack([lon, lat]).astype(np.float64).reshape(n, 2), np.asarray(size, dtype=np.float32).reshape(n, 2), fill(turn), fill(h), fill(floor), fill(roof), fill(tone), fill(dry), fill(snow),
                      np.zeros((n, 3), np.float32) if ends is None else np.asarray(ends, dtype=np.float32), np.zeros((n, 4)) if span is None else np.asarray(span, dtype=np.float64))


NONE = Things.of("tree", [], [], np.zeros((0, 2)), [], [])


def _join(parts: List[Things]) -> Things:
    parts = [p for p in parts if len(p)]
    return Things(*(np.concatenate([getattr(p, f.name) for p in parts]) for f in fields(Things))) if parts else NONE


def corners(t: Things) -> np.ndarray:
    """The four corners of each thing's footprint, lon and lat (n, 4, 2)."""
    a = t.size[:, None, :] / 2 * np.array([(1, 1), (-1, 1), (-1, -1), (1, -1)])
    co, si = np.cos(t.turn)[:, None], np.sin(t.turn)[:, None]
    e, n = a[..., 0] * co - a[..., 1] * si, a[..., 0] * si + a[..., 1] * co
    k = np.maximum(0.02, np.cos(np.radians(t.at[:, 1])))[:, None] * M_LAT
    return t.at[:, None, :] + np.stack([e / k, n / M_LAT], axis=-1)


# ------------------------------------------------------------------ the ground they stand on
@lru_cache(maxsize=96)
def _ground_tile(x: int, y: int, _version: tuple) -> np.ndarray:
    data = basemap.terrain_tile(TERRAIN_LEVEL, x, y, fetch=False)
    n = basemap.TERRAIN_SIZE
    return np.frombuffer(data, dtype=np.float32).reshape(n, n) if data else np.zeros((n, n), np.float32)


def drawn_ground(lat: Any, lon: Any) -> np.ndarray:
    """The ground's height as the 3D view draws it from near (basemap.terrain_tile): what stands there neither floats nor sinks."""
    lat, lon = np.atleast_1d(np.asarray(lat, dtype=np.float64)), (np.atleast_1d(np.asarray(lon, dtype=np.float64)) + 180) % 360 - 180
    d, last = 180 / 2 ** TERRAIN_LEVEL, basemap.TERRAIN_SIZE - 1
    fx, fy = (lon + 180) / d, (90 - np.clip(lat, -89.9, 89.9)) / d
    tx, ty = np.minimum(np.floor(fx).astype(int), 2 ** (TERRAIN_LEVEL + 1) - 1), np.floor(fy).astype(int)
    out, now = np.zeros(len(lat), np.float32), basemap.ground_version()
    for x, y in set(zip(tx.tolist(), ty.tolist())):
        q = (tx == x) & (ty == y)
        out[q] = basemap._bilinear(_ground_tile(x, y, now), (fy[q] - y) * last, (fx[q] - x) * last)
    return out


# ------------------------------------------------------------------ the towns' middles
TOWN_LEVEL, TOWN_PX = 9, 384     # a town is measured on tiles of 78 km and what is round them, in pixels of some 200 m


@lru_cache(maxsize=6)
def _towns(x: int, y: int) -> np.ndarray:
    """How much of a city each place of a tile is, 0..1: highest at the named places inside an outline, by how far the outline reaches round them - a
    village has no towers, and a city's edge has few."""
    from scipy.ndimage import distance_transform_edt, label, maximum
    s = TOWN_PX
    w = basemap._tile_bounds(TOWN_LEVEL, x - 1, y + 1)[:2] + basemap._tile_bounds(TOWN_LEVEL, x + 1, max(0, y - 1))[2:]
    inside = basemap._filled("ne_towns", w, TOWN_LEVEL, x, y, 3 * s, s)
    if not inside.any():
        return np.zeros((s, s), np.float32)
    lat = (basemap._tile_bounds(TOWN_LEVEL, x, y)[0] + basemap._tile_bounds(TOWN_LEVEL, x, y)[2]) / 2
    m = natural.EARTH / 2 ** TOWN_LEVEL / s * max(0.05, math.cos(math.radians(lat)))
    deep = distance_transform_edt(inside) * m
    part, n = label(inside)
    wide = np.concatenate([[0.0], np.atleast_1d(maximum(deep, part, np.arange(1, n + 1)))])[part]           # the town's own half width, m
    gy, gx = np.mgrid[0:3 * s, 0:3 * s].astype(np.float32)
    near, named = np.zeros(inside.shape, np.float32), np.zeros(n + 1, bool)
    for p in _middles():
        px, py = basemap._to_px(np.array([[p[0], p[1]]]), TOWN_LEVEL, x, y, s)[0] + s
        i, j = int(round(py)), int(round(px))
        if 0 <= i < 3 * s and 0 <= j < 3 * s and part[i, j]:
            reach = 500 + 0.3 * wide[i, j]
            near = np.maximum(near, np.exp(-((gx - px) ** 2 + (gy - py) ** 2) * (m / reach) ** 2) * max(0.35, 1.0 - 0.09 * p[2]))
            named[part[i, j]] = True
    middle = np.where(named[part], np.maximum(near, 0.25 * (deep / np.maximum(wide, 1)) ** 2), 0.7 * (deep / np.maximum(wide, 1)) ** 2)
    return (middle * np.minimum(1, wide / 8000) ** 0.7 * inside)[s:2 * s, s:2 * s].astype(np.float32)


@lru_cache(maxsize=1)
def _middles() -> Tuple[Tuple[float, float, int], ...]:
    return tuple((p["x"], p["y"], p["r"]) for p in basemap.places()["places"] if not p.get("a"))


# ------------------------------------------------------------------ one tile
class _Tile:
    """What the ground of a tile is drawn from, asked at places of the plane (metres)."""

    def __init__(self, x: int, y: int):
        self.x, self.y = x, y
        f = self.f = basemap.land_facts(LEVEL, x, y, SIZE, PAD)
        n = 2 ** LEVEL
        self.px = natural.EARTH / n / SIZE
        c = (np.arange(-PAD, SIZE + PAD) + 0.5) / SIZE
        self.X, self.Y = np.meshgrid((x + c) / n * natural.EARTH, (y + c) / n * natural.EARTH)
        lat = np.degrees(np.arctan(np.sinh(math.pi * (1 - 2 * np.clip(y + c, 0, n) / n))))
        self.k = max(0.05, math.cos(math.radians(float(lat.mean()))))      # metres on the ground to one of the plane
        self.lie = natural.lie(f.H.astype(np.float32), self.X, self.Y, lat, self.k, self.px, f.town, f.cover, f.known)
        self.x0, self.y0 = float(self.X[0, 0]), float(self.Y[0, 0])
        from scipy.ndimage import distance_transform_edt
        self.to_water = np.full(f.whole.shape, 1e4, np.float32) if f.whole.all() else distance_transform_edt(f.whole).astype(np.float32) * self.px * self.k      # m
        self.in_water = np.zeros(f.whole.shape, np.float32) if f.whole.all() else distance_transform_edt(~f.whole).astype(np.float32) * self.px * self.k
        self.ways = self._ways("osm_roads") + self._ways("ne_roads")
        self.streams = [(self._plane(basemap._winding(xy)), basemap.river_wide(r), r) for xy, _k, r in basemap._visible("ne_rivers", f.b, self._pad(), lambda kk, rr, bx: rr <= LEVEL + 1)]
        self.way_tree = _beads([(p, basemap._WIDE[c]) for p, c in self.ways], self)
        self.stream_tree = _beads([(p, w) for p, w, _r in self.streams], self)

    def _pad(self) -> float:
        return (self.f.b[3] - self.f.b[1]) * 0.2

    def _ways(self, name: str) -> List[Tuple[np.ndarray, int]]:
        """The roads the ground draws here (as render_land: the world's own only where no finer ones are known)."""
        out = []
        for xy, cls, _r in basemap._visible(name, self.f.b, self._pad()):
            if name == "ne_roads":
                cx, cy = (xy[:, 0].min() + xy[:, 0].max()) / 2, (xy[:, 1].min() + xy[:, 1].max()) / 2
                if any(s <= cy <= n and w <= cx <= e for s, w, n, e in basemap._pack_boxes):
                    continue
            if cls in basemap._WIDE:
                out.append((self._plane(xy), cls))
        return out

    @staticmethod
    def _plane(ll: np.ndarray) -> np.ndarray:
        return basemap._to_px(ll, 0, 0, 0, 1) * natural.EARTH

    def ll(self, X: np.ndarray, Y: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        return X / natural.EARTH * 360 - 180, np.degrees(np.arctan(np.sinh(math.pi * (1 - 2 * Y / natural.EARTH))))

    def mine(self, X: np.ndarray, Y: np.ndarray) -> np.ndarray:
        """In this tile itself: a thing has one tile, the one its middle is in."""
        w = natural.EARTH / 2 ** LEVEL
        return (np.floor(X / w) == self.x) & (np.floor(Y / w) == self.y)

    def pixel(self, X: np.ndarray, Y: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        n = SIZE + 2 * PAD - 1
        return np.clip(np.rint((Y - self.y0) / self.px).astype(int), 0, n), np.clip(np.rint((X - self.x0) / self.px).astype(int), 0, n)

    def off_ways(self, X: np.ndarray, Y: np.ndarray) -> np.ndarray:
        """Metres from the edge of the nearest known road or river (negative: on it), or from other water."""
        out = self.to_water[self.pixel(X, Y)] - self.px * self.k
        for tree in (self.way_tree, self.stream_tree):
            if tree is not None:
                out = np.minimum(out, _off(tree, X, Y, self.k))
        return out


def _beads(lines: List[Tuple[np.ndarray, float]], tile: _Tile) -> Any:
    """The lines near a tile as points 4 m apart, by their width on the ground: [(width, a tree of them)]."""
    from scipy.spatial import cKDTree
    lo, hi = np.array([tile.x0, tile.y0]), np.array([float(tile.X[-1, -1]), float(tile.Y[-1, -1])])
    by: Dict[float, List[np.ndarray]] = {}
    for p, wide in lines:
        a, b = p[:-1], p[1:]
        for u, v in zip(a[((np.maximum(a, b) >= lo - 60) & (np.minimum(a, b) <= hi + 60)).all(1)], b[((np.maximum(a, b) >= lo - 60) & (np.minimum(a, b) <= hi + 60)).all(1)]):
            e = v - u                                    # (only the part of a long line that is here)
            with np.errstate(divide="ignore", invalid="ignore"):
                s0, s1 = (lo - 60 - u) / e, (hi + 60 - u) / e
            t0, t1 = np.nanmax(np.append(np.where(e != 0, np.minimum(s0, s1), 0), 0)), np.nanmin(np.append(np.where(e != 0, np.maximum(s0, s1), 1), 1))
            if t1 >= t0:
                n = int(np.hypot(*e) * (t1 - t0) / 4) + 2
                by.setdefault(wide, []).append(u + e * np.linspace(t0, t1, n)[:, None])
    return [(w, cKDTree(np.vstack(q))) for w, q in by.items()] or None


def _off(trees: Any, X: np.ndarray, Y: np.ndarray, k: float = 1.0) -> np.ndarray:
    out = np.full(np.shape(X), 1e4)
    p = np.stack([X, Y], axis=-1)
    for wide, tree in trees:
        out = np.minimum(out, tree.query(p)[0] * k - wide / 2)
    return out


def _chance(a: np.ndarray, b: np.ndarray, seed: int) -> np.ndarray:
    return natural._hash(np.asarray(a).astype(np.int64).astype(np.int32), np.asarray(b).astype(np.int64).astype(np.int32), seed)


def _lot_cuts(k: float) -> int:
    """The plane is stretched towards the poles: a lot is two drawn ones there, or four, so that it stays 500 - 1000 m2 of ground."""
    return natural.LOT_CUTS - (0 if k >= 0.75 else 1 if k >= 0.53 else 2)


def _houses(q: _Tile) -> Things:
    """One building to a drawn lot, along its sides: a house with a yard at a town's edge, a block over most of its lot towards the middle, towers in the
    middle of a city."""
    L, f, k, X, Y = q.lie, q.f, q.k, q.X, q.Y
    if L.built.max() < 0.5:
        return NONE
    who_, at = natural.patches(X, Y, *natural.TOWN_PATCH)
    # every lot that has a pixel here: its middle from that pixel, each lot once
    s = (slice(None, None, 2), slice(None, None, 2))
    on = L.built[s] > 0.45
    ox, oy, co, si, num = (np.array([v[j] for v in at])[who_[s][on]] for j in range(5))
    gx, gy = X[s][on] - q.x0 - ox, Y[s][on] - q.y0 - oy
    U, V = gx * co + gy * si, gy * co - gx * si
    n_ = num.astype(np.int32)
    who, along, across, W, D = natural.lots(U, V, n_, *natural.TOWN, _lot_cuts(k), natural.TOWN_SEED)
    u, v = U - along + W / 2, V - across + D / 2
    _, first = np.unique(num.astype(np.int64) % 65521 * 2 ** 44 + (np.rint(u * 4).astype(np.int64) + 2 ** 20) * 2 ** 22 + np.rint(v * 4).astype(np.int64) + 2 ** 20, return_index=True)
    u, v, W, D, who, n_, ox, oy, co, si, patch = (a[first] for a in (u, v, W, D, who, n_, ox, oy, co, si, who_[s][on]))
    a, b = np.rint(u * 4), np.rint(v * 4) + 131 * n_                       # the lot's own number: whatever pixel found it
    c1, c2, c3, c4, c5 = (_chance(a, b, j) for j in range(301, 306))
    mx, my = q.x0 + ox + u * co - v * si, q.y0 + oy + u * si + v * co
    j = q.pixel(mx, my)
    city, dry = _city(q, mx, my), L.dry[j]
    w, d = W * k - 7, D * k - 7                                            # (what the ground draws as its roof is 2 - 3.5 m inside)
    small = city < 0.10
    # floors: one or two at the edge; towards the middle more, and there some much more than others
    floors = np.where(small, 1 + (c1 < 0.35 + 2 * city), np.maximum(1, np.rint((1.5 + 8 * city) * (0.45 + 0.75 * c1) + (c2 > 0.88) * (6 + 14 * c3) * np.clip(1.6 * city - 0.4, 0, 1)))).astype(float)
    shed = (c2 < 0.10) & (np.minimum(w, d) > 16) & (city < 0.25)
    lw = np.where(small & ~shed, np.minimum(w, 9 + 6 * c3), np.where(floors > 8, np.minimum(w, 17 + 12 * c3), np.minimum(w, 44.0)))
    ld = np.where(small & ~shed, np.minimum(d, 8 + 4 * c4), np.where(floors > 8, np.minimum(d, 16 + 9 * c4), np.minimum(d, 13 + 8 * c4)))
    long_ = D > W                                                          # a slab lies along the longer side of its lot
    swap = long_ & ~(small & ~shed)
    lw, ld = np.where(swap, np.where(floors > 8, np.minimum(w, 16 + 9 * c4), np.minimum(w, 13 + 8 * c4)), lw), np.where(swap, np.where(floors > 8, np.minimum(d, 17 + 12 * c3), np.minimum(d, 44.0)), ld)
    lw, ld = np.where(shed, np.minimum(w, 48.0), lw), np.where(shed, np.minimum(d, 34.0), ld)
    high = np.where(shed, 5.5 + 2 * c1, floors * FLOOR_M)
    wet = (dry < 0.28 + 0.1 * (c5 - 0.5)) | (np.abs(L.al[j[0], 0]) > 50)
    pitched = wet & ~shed & (floors <= 3) & (np.minimum(lw, ld) < 15)
    roof = np.where(pitched, 0.28 * np.minimum(lw, ld), 0)
    # not in the very middle of its lot
    du, dv = (w - lw) / k * (c3 - 0.5) * 0.7, (d - ld) / k * (c4 - 0.5) * 0.7
    mx, my = mx + du * co - dv * si, my + du * si + dv * co
    ok = (np.minimum(lw, ld) >= 6) & (c5 < 0.90) & q.mine(mx, my)
    tall = np.maximum(high, 0) + roof
    turn = -np.arctan2(si, co)                                             # (the plane's second axis goes south)
    pts = np.array([(0, 0), (1, 1), (-1, 1), (-1, -1), (1, -1), (1, 0), (0, 1), (-1, 0), (0, -1)]) / 2
    eu, ev = lw[:, None] / k * pts[:, 0], ld[:, None] / k * pts[:, 1]
    rx, ry = mx[:, None] + eu * co[:, None] - ev * si[:, None], my[:, None] + eu * si[:, None] + ev * co[:, None]
    p = q.pixel(rx, ry)
    town = np.zeros(f.whole.shape, bool) if f.outline is None else f.outline
    if not town.all() and town.any():                                      # (the outline to the metre, not to the pixel)
        from scipy.ndimage import binary_erosion
        town = binary_erosion(town, iterations=2, border_value=1)
    ok &= (town | ((f.known > 0) & (L.built > 0.5)))[p].all(1) & (L.built[j] > 0.45) & (who_[p] == patch[:, None]).all(1)
    ok &= (L.white[j] < 0.5) & (q.to_water[j] > BEACH_M) & (np.hypot(L.hx[j], L.hy[j]) <= STEEP)
    ok[ok] = (q.off_ways(rx[ok], ry[ok]) > 3).all(1)
    i = np.flatnonzero(ok)
    if not len(i):
        return NONE
    lon, lat = q.ll(rx[i], ry[i])
    g = drawn_ground(lat.ravel(), lon.ravel()).reshape(lat.shape)
    flat = np.ptp(g, axis=1) <= STEEP * np.hypot(lw[i], ld[i])
    i, lon, lat, g = i[flat], lon[flat], lat[flat], g[flat]
    lift = g.max(1) - g.min(1)                                             # (its floor is the lowest ground; its door is not under the highest)
    return Things.of(np.where(tall[i] > 24, TOWER, np.where(small[i] & ~shed[i], HOUSE, BLOCK)), lon[:, 0], lat[:, 0], np.column_stack([lw[i], ld[i]]), tall[i] + np.minimum(lift, 2), g.min(1), turn[i], roof[i], c4[i], dry[i], L.white[j][i])


def _city(q: _Tile, X: np.ndarray, Y: np.ndarray) -> np.ndarray:
    from scipy.ndimage import map_coordinates
    f = 2 ** (LEVEL - TOWN_LEVEL)
    grid, s = _towns(q.x // f, q.y // f), TOWN_PX
    w = natural.EARTH / 2 ** TOWN_LEVEL / s
    return map_coordinates(grid, ((Y / w - q.y // f * s) - 0.5, (X / w - q.x // f * s) - 0.5), order=1, mode="nearest")


TREE_M, ROW_M, CLUMP_M = 13.0, 9.0, 75.0                                    # how far apart trees stand in a wood, and in a row; how wide a clump of them is
# its height (m): the lowest and how much more; the width of its crown to its height
_GROWS = {TREE: (7.0, 8.0, 0.75), PALM: (7.0, 6.0, 0.55), CONIFER: (9.0, 10.0, 0.36)}


def _trees(q: _Tile) -> Things:
    """Woods where the ground draws them; rows at the edges of fields, along rivers and in gardens, where it rains enough."""
    L, k = q.lie, q.k
    if L.dry.min() > 0.6 or not ((L.wood > 0.05) | (L.farm > 0.3) | (L.built > 0.5) | (q.to_water < 1e4)).any() and not q.streams:
        return NONE
    parts = []
    for row, every in ((False, TREE_M), (True, ROW_M)):
        c = every * 2 ** (round(4 * math.log2(1 / k)) / 4)                 # (the plane's metres, in steps: the next tile's grid is this one)
        x0, x1 = float(q.X[0, PAD]), float(q.X[0, -PAD - 1])
        y0, y1 = float(q.Y[PAD, 0]), float(q.Y[-PAD - 1, 0])
        gx, gy = np.meshgrid(np.arange(math.floor(x0 / c) - 1, math.ceil(x1 / c) + 2), np.arange(math.floor(y0 / c) - 1, math.ceil(y1 / c) + 2))
        ix, iy = gx.ravel(), gy.ravel()
        seed = 331 + 10 * row
        X, Y = (ix + 0.15 + 0.7 * _chance(ix, iy, seed)) * c, (iy + 0.15 + 0.7 * _chance(ix, iy, seed + 1)) * c
        on = q.mine(X, Y)
        ix, iy, X, Y = ix[on], iy[on], X[on], Y[on]
        luck = _chance(ix, iy, seed + 2)
        j = q.pixel(X, Y)
        clump = np.full(len(X), 0.5)
        rain = np.clip(1 - (L.dry[j] - 0.15) / 0.4, 0, 1)                  # none where it is dry
        if not row:
            # in clumps, the trees of one clump higher than another's: a wood seen from above is heaps and hollows
            clump = natural.noise(q.X, q.Y, CLUMP_M / k, 341)[j]
            want = L.wood[j] * (L.wood[j] > 0.15) * (0.08 + 0.92 * natural._step(clump, 0.42, 0.62))
        else:
            want = np.zeros(len(X))
            if L.farm.max() > 0.5:
                U, V, N = natural.regions(q.X, q.Y, *natural.FIELD_PATCH)
                who, edge = natural.parcels(U[j], V[j], N[j], *natural.FIELD)
                want = np.where((L.farm[j] > 0.5) & (edge * k < 6) & (_chance(who * 2 ** 20, who * 2 ** 10, 351) < 0.5), 0.9 * rain, want)
            if q.stream_tree is not None:
                off = _off(q.stream_tree, X, Y, k)
                want = np.where((off > 4) & (off < 16) & (L.built[j] < 0.5), np.maximum(want, 0.55 * rain), want)
            if L.built.max() > 0.5:
                _w, edge = lot_at(X, Y, q)
                want = np.where((L.built[j] > 0.5) & (edge < 2.5), 0.4 * rain * (1 - np.clip(2 * _city(q, X, Y), 0, 0.8)), want)
        keep = (luck < want) & (q.to_water[j] > BEACH_M) & (L.dry[j] < 0.6) & (L.white[j] < 0.3) & (L.ground[j] < L.line[j]) & (q.f.H[j] < L.line[j]) & (np.hypot(L.hx[j], L.hy[j]) < 0.9)
        keep[keep] &= q.off_ways(X[keep], Y[keep]) > 3
        clump = clump[keep]
        X, Y, ix, iy, j = X[keep], Y[keep], ix[keep], iy[keep], (j[0][keep], j[1][keep])
        if not len(X):
            continue
        c1, c2, tone = (_chance(ix, iy, seed + s) for s in (3, 4, 5))
        al, dry, high = L.al[j[0], 0], L.dry[j], L.line[j] - L.ground[j]
        # a needle tree in the north and near the trees' line; a palm where it is warm, and low, and either dry or by the sea; else a round crown
        cold = np.maximum(np.clip((al - 50) / 10, 0, 1), np.clip((900 - high) / 600, 0, 1) * (al > 20))
        warm = np.clip((34 - al) / 6, 0, 1) * (q.f.H[j] < 700) * np.maximum(np.clip((dry - 0.15) / 0.2, 0, 1), 0.5 * (q.to_water[j] < 400))
        kind = np.where(c1 < cold, CONIFER, np.where((c1 > 1 - 0.8 * warm) & (al < 36), PALM, TREE))
        low, more, wide = (np.array([_GROWS[i][a] for i in (TREE, PALM, CONIFER)])[kind - TREE] for a in range(3))
        h = (low + more * (0.35 * c2 + 0.65 * c2 ** 3)) * (0.75 + 0.6 * np.clip(clump, 0, 1)) * np.where((kind == TREE) & (al < 20) & (dry < 0.3) & (not row), 1.35, 1.0) * np.where(row, 0.75, 1.0) * np.where(high < 400, 0.7, 1.0)
        crown = h * wide * (0.9 + 0.4 * tone) * np.where((kind == TREE) & (al < 20) & (not row), 1.25, 1.0)
        lon, lat = q.ll(X, Y)
        parts.append(Things.of(kind, lon, lat, np.column_stack([crown, crown]), h, drawn_ground(lat, lon), 6.283 * tone, 0, tone, dry, L.white[j]))
    return _join(parts)


def lot_at(X: np.ndarray, Y: np.ndarray, q: _Tile) -> Tuple[np.ndarray, np.ndarray]:
    """(the number of the drawn lot each place of the plane is on, metres to its edge)"""
    who, at = natural.patches(q.X, q.Y, *natural.TOWN_PATCH)
    ox, oy, co, si, num = (np.array([v[j] for v in at])[who[q.pixel(X, Y)]] for j in range(5))
    gx, gy = X - q.x0 - ox, Y - q.y0 - oy
    return natural.parcels(gx * co + gy * si, gy * co - gx * si, num.astype(np.int32), *natural.TOWN, natural.LOT_CUTS, natural.TOWN_SEED)


DECK_STEP, DECK_UP, BANK_M, INLET_M = 16.0, 5.0, 14.0, 250.0               # a bridge's piece (m of the plane), how high it is over the ground, how far over the bank it begins, the widest arm of the sea


def _depths(x: int, y: int, q: Optional[_Tile] = None) -> Dict[tuple, Tuple[np.ndarray, np.ndarray]]:
    """How far into the water each place of each known road is (m; negative: on land), at places DECK_STEP apart from the road's own start, by the road:
    those on this tile and one more round it. A place's depth is the one its OWN tile says: whoever builds a bridge there, they all say the same."""
    def make() -> Dict[tuple, Tuple[np.ndarray, np.ndarray]]:
        from scipy.spatial import cKDTree
        t = q or _Tile(x, y)
        out: Dict[tuple, Tuple[np.ndarray, np.ndarray]] = {}
        if not t.ways or (t.stream_tree is None and t.in_water.max() == 0):
            return out
        lo, hi = np.array([t.x0, t.y0]), np.array([float(t.X[-1, -1]), float(t.Y[-1, -1])])
        flow = []                                                          # where the rivers are, which way they run, how wide
        for p, wide, _r in t.streams:
            near = ((np.maximum(p[:-1], p[1:]) >= lo - 300) & (np.minimum(p[:-1], p[1:]) <= hi + 300)).all(1)
            for u, v in zip(p[:-1][near], np.diff(p, axis=0)[near]):
                n = int(np.hypot(*v) / 4) + 1
                flow.append(np.column_stack([u + v * (np.arange(n) / n)[:, None], np.tile([*(v / max(np.hypot(*v), 1e-9)), wide], (n, 1))]))
        river = np.vstack(flow) if flow else np.zeros((0, 5))
        tree = cKDTree(river[:, :2]) if len(river) else None
        for p, cls in t.ways:
            s = np.append(0, np.cumsum(np.hypot(*np.diff(p, axis=0).T)))   # along the road from its own start: every tile has the same places
            seg = np.flatnonzero(((np.maximum(p[:-1], p[1:]) >= lo) & (np.minimum(p[:-1], p[1:]) <= hi)).all(1))
            if not len(seg):
                continue
            i = np.unique(np.concatenate([np.arange(math.ceil(s[g] / DECK_STEP), math.floor(s[g + 1] / DECK_STEP) + 1) for g in seg]))
            X, Y = np.interp(i * DECK_STEP, s, p[:, 0]), np.interp(i * DECK_STEP, s, p[:, 1])
            here = (X >= lo[0]) & (X <= hi[0]) & (Y >= lo[1]) & (Y <= hi[1])
            i, X, Y = i[here], X[here], Y[here]
            if not len(i):
                continue
            j = t.pixel(X, Y)
            deep = np.full(len(i), -1e4)
            if tree is not None:
                d, r = tree.query(np.column_stack([X, Y]))
                way = np.column_stack([np.interp((i + 1) * DECK_STEP, s, p[:, a]) - np.interp((i - 1) * DECK_STEP, s, p[:, a]) for a in (0, 1)])
                way /= np.maximum(np.hypot(*way.T), 1e-9)[:, None]
                cross = np.abs(way[:, 0] * river[r, 3] - way[:, 1] * river[r, 2])       # (a road that runs along a river in the data is no bridge)
                deep = np.where((cross > 0.35) & (t.to_water[j] > 0), river[r, 4] / 2 - d * t.k, deep)
            inlet = np.where(t.f.whole[j], -t.to_water[j], t.in_water[j])
            for first, end in _runs(inlet > 0, i):                         # an arm of the water, with both its banks seen from here
                if first > 0 and end < len(i) and (end - first) * DECK_STEP <= INLET_M and inlet[first:end].max() > 8:
                    m = slice(max(0, first - 2), end + 2)
                    deep[m] = np.maximum(deep[m], inlet[m])
            w, rim = natural.EARTH / 2 ** LEVEL, DECK_STEP * 1.01
            mine = (X >= x * w - rim) & (X < (x + 1) * w + rim) & (Y >= y * w - rim) & (Y < (y + 1) * w + rim)
            if (deep[mine] > -BANK_M).any():
                out[_road(p, cls)] = (i[mine], deep[mine])
        return out
    return _deep.once((x, y, basemap.ground_version()), make)


def _road(p: np.ndarray, cls: int) -> tuple:
    return cls, len(p), *p[0].tolist(), *p[-1].tolist()


def _bridges(q: _Tile) -> Tuple[Things, Things]:
    """A deck wherever a known road is over a known river, or over an arm of the sea or a lake with land at both its ends: pieces of the road, each end of
    one as high as the next begins. The crossing is real; its shape is by rule. A bridge is followed from bank to bank, out of this tile too: (the
    pieces that are of this tile, every piece of the bridges whose middle one is)."""
    k, mine, whole = q.k, [], []
    roads = {_road(p, cls): (p, cls) for p, cls in q.ways}
    w = natural.EARTH / 2 ** LEVEL
    for key, (i, deep) in _depths(q.x, q.y, q).items():
        p, cls = roads[key]
        s = np.append(0, np.cumsum(np.hypot(*np.diff(p, axis=0).T)))
        known: Dict[int, float] = {}

        def wet(n: int) -> float:
            """What the place's own tile says of it; far on land: nothing known there, or past the road's end."""
            if n not in known:
                if not 0 <= n * DECK_STEP <= s[-1]:
                    return -1e4
                X, Y = np.interp(n * DECK_STEP, s, p[:, 0]), np.interp(n * DECK_STEP, s, p[:, 1])
                i_, d_ = _depths(min(int(X // w), 2 ** LEVEL - 1), int(Y // w)).get(key, ((), ()))
                known.update((int(a), float(b)) for a, b in zip(i_, d_) if (np.interp(a * DECK_STEP, s, p[:, 0]) // w, np.interp(a * DECK_STEP, s, p[:, 1]) // w) == (X // w, Y // w))
                known.setdefault(n, -1e4)
            return known[n]
        past = -1                                                          # (the last place of the bridge before)
        for n in i[deep > -BANK_M].tolist():
            if n <= past or wet(n) <= -BANK_M:
                continue
            a = b = n
            while wet(a - 1) > -BANK_M:
                a -= 1
            while wet(b + 1) > -BANK_M:
                b += 1
            past = b
            at = np.arange(a, b + 1)
            d = np.array([wet(m) for m in at.tolist()])
            if len(at) < 2 or d.max() < 3:
                continue
            x, y = np.interp(at * DECK_STEP, s, p[:, 0]), np.interp(at * DECK_STEP, s, p[:, 1])
            lon, lat = q.ll(x, y)
            g = drawn_ground(lat, lon)
            base = np.maximum.reduce([np.append(g[1:], g[-1]), g, np.insert(g[:-1], 0, g[0])])         # (level over a dip of our ground)
            top = base + 0.4 + DECK_UP * natural._step(d, -BANK_M, BANK_M)
            mx, my = (x[:-1] + x[1:]) / 2, (y[:-1] + y[1:]) / 2
            ex, ey = np.diff(x), -np.diff(y)
            mlon, mlat = q.ll(mx, my)
            floor = np.minimum(g[:-1], g[1:])
            pier = ((at[:-1] % 3) == 0) & (d[:-1] > 0)
            t = Things.of(BRIDGE, mlon, mlat, np.column_stack([np.hypot(ex, ey) * k, np.full(len(mx), basemap._WIDE[cls] + 2)]), np.maximum(top[:-1], top[1:]) - floor, floor, np.arctan2(ey, ex), 0, 0.5, q.lie.dry[q.pixel(mx, my)], q.lie.white[q.pixel(mx, my)],
                          np.column_stack([top[:-1], top[1:], pier]), np.tile([lon[0], lat[0], lon[-1], lat[-1]], (len(mx), 1)))
            here = q.mine(mx, my)
            if here.any():
                mine.append(t[here])
            if here[len(here) // 2]:
                whole.append(t)
    return _join(mine), _join(whole)


def _runs(on: np.ndarray, i: np.ndarray) -> List[Tuple[int, int]]:
    """Where `on` holds without a break (and the pieces follow each other): [(first, past the last)]."""
    out, a = [], None
    for j in range(len(on)):
        if a is not None and (not on[j] or i[j] != i[j - 1] + 1):
            out.append((a, j))
            a = None
        if on[j] and a is None:
            a = j
    return out + ([(a, len(on))] if a is not None else [])


_kept = Recent(KEPT)               # (a tile's things, the whole of the bridges it gives)
_deep = Recent(4 * KEPT)           # (small: the places of a road by a river)
_pen = threading.Semaphore(2)    # tiles worked out at once: the ground's own are drawn beside them


def forget() -> None:
    _kept.clear()
    _deep.clear()
    _ground_tile.cache_clear()
    _towns.cache_clear()


def kept_bytes() -> int:
    return sum(t.nbytes + b.nbytes for t, b in _kept.values()) + _ground_tile.cache_info().currsize * 4 * basemap.TERRAIN_SIZE ** 2 + _towns.cache_info().currsize * 4 * TOWN_PX ** 2


def stand(x: int, y: int) -> Things:
    """Everything that stands on a tile, by the place alone (no track yet)."""
    return _stand(x, y)[0]


def _stand(x: int, y: int) -> Tuple[Things, Things]:
    """... and the bridges whose middle piece is on it, each from its one end to its other, out of the tile too."""
    n = 2 ** LEVEL
    if not (0 <= x < n and 0 <= y < n) or not basemap.available():
        return NONE, NONE

    def make() -> Tuple[Things, Things]:
        with _pen:
            basemap._load()
            q = _Tile(x, y)
            mine, whole = _bridges(q)
            return _join([mine, _houses(q), _trees(q)]), whole
    return _kept.once((x, y, basemap.ground_version()), make)


def tiles_round(lat: float, lon: float, r: float) -> List[Tuple[int, int]]:
    """The tiles that have a place within `r` metres, the nearest first."""
    n = 2 ** LEVEL
    k = max(0.05, math.cos(math.radians(lat)))
    w = natural.EARTH / n * k
    fx, fy = basemap._to_px(np.array([[lon, lat]]), LEVEL, 0, 0, 1)[0]
    out = []
    for j in range(int(math.floor(fy - r / w)), int(math.floor(fy + r / w)) + 1):
        for i in range(int(math.floor(fx - r / w)), int(math.floor(fx + r / w)) + 1):
            d = math.hypot(max(i - fx, 0, fx - i - 1), max(j - fy, 0, fy - j - 1)) * w
            if d <= r and 0 <= j < n:
                out.append((d, i % n, j))
    return [(i, j) for _d, i, j in sorted(out)]


# ------------------------------------------------------------------ the track
def _from(lon: np.ndarray, lat: np.ndarray, lon0: float, lat0: float) -> np.ndarray:
    """Metres east and north of a place; over the 180th meridian too."""
    return np.stack([((lon - lon0 + 180) % 360 - 180) * M_LAT * max(0.02, math.cos(math.radians(lat0))), (lat - lat0) * M_LAT], axis=-1)


def _beside(t: Things, p: np.ndarray, o: Tuple[float, float]) -> np.ndarray:
    """Metres from each place (m, in the frame of `o`) to each thing's footprint; 0 over it. (things, places)"""
    c = _from(t.at[:, 0], t.at[:, 1], *o)
    dx, dy = p[None, :, 0] - c[:, None, 0], p[None, :, 1] - c[:, None, 1]
    co, si = np.cos(t.turn)[:, None], np.sin(t.turn)[:, None]
    return np.hypot(np.maximum(np.abs(dx * co + dy * si) - t.size[:, :1] / 2, 0), np.maximum(np.abs(dy * co - dx * si) - t.size[:, 1:] / 2, 0))


def clear(t: Things, lat: np.ndarray, lon: np.ndarray, agl: np.ndarray, ground: np.ndarray, off: float = 0.5) -> Things:
    """What may stay beside a track whose places are no more than STEP_M apart. `agl`: its height over the ground there (not known: none), `ground`:
    that ground; `off`: metres by which a place of the track may lie off the ones given (between two of them, or taken together).

      within ASIDE_M of it: nothing
      within AROUND_M: nothing higher than SHARE of the track's height - over the ground under it, and over the thing's own - past that
      LOW_M more, and RISE with each metre: a low town goes on, a tall one does not stand before the flight seen from the side. A block or a tower is lowered by whole floors; a house, a bridge is there or not; a tree a little smaller than it was, or not."""
    if not len(t) or not len(lat):
        return t
    o = (float(t.at[0, 0]), float(t.at[0, 1]))
    p = _from(np.asarray(lon, dtype=np.float64), np.asarray(lat, dtype=np.float64), *o)
    high = np.nan_to_num(np.asarray(agl, dtype=np.float64), nan=0.0, posinf=0.0, neginf=0.0)
    over = high + np.asarray(ground, dtype=np.float64)                     # above the sea
    near, most = np.full(len(t), np.inf), np.full(len(t), np.inf)
    for i in range(0, len(p), 512):
        d = _beside(t, p[i:i + 512], o) - off
        near = np.minimum(near, d.min(1))
        room = SHARE * np.maximum(0, np.minimum(high[None, i:i + 512], over[None, i:i + 512] - t.floor[:, None]))
        most = np.minimum(most, (np.maximum(0, room - 0.04) + np.where(d > AROUND_M + STEP_M, LOW_M + RISE * (d - AROUND_M), 0)).min(1))                     # (STEP_M, and 4 cm: what is between two places of the track)
    h = t.h.copy()
    low = h > most
    block, tree = np.isin(t.kind, (BLOCK, TOWER)), np.isin(t.kind, (TREE, PALM, CONIFER))
    h = np.where(low & block, np.floor(np.minimum(most, 1e6) / FLOOR_M) * FLOOR_M, np.where(low & tree, most, h)).astype(np.float32)
    h = np.minimum(h, np.nextafter(np.where(low, most, np.inf).astype(np.float32), np.float32(0)))      # (never over it by a rounding)
    stay = (near > ASIDE_M) & np.where(low, np.where(block, h >= FLOOR_M * 0.999, tree & (h >= 0.65 * t.h)), True)
    out = t[stay]
    shrunk = (h / np.maximum(t.h, 1e-6))[stay]
    out.h = h[stay]
    out.size = np.where(tree[stay, None], out.size * shrunk[:, None], out.size)
    out.roof = np.where(shrunk < 1, 0, out.roof).astype(np.float32)
    return out


def _bridges_left(t: Things, lat: np.ndarray, lon: np.ndarray, alt: np.ndarray, near: float, off: float) -> Things:
    """Those of these whole bridges that stand: a bridge with a hole in it is none, so all of it stands or nothing. Each is asked of by itself - its own
    frame, its own places of the track. None of a bridge that goes on farther than `near` from the track, where nothing stands."""
    left = np.zeros(len(t), bool)
    for e in np.unique(t.span, axis=0):
        mine = (t.span == e).all(1)
        b = t[mine]
        o = (float(e[0]), float(e[1]))
        p, c = _from(lon, lat, *o), _from(b.at[:, 0], b.at[:, 1], *o)
        far = np.full(len(b), np.inf)
        here = np.flatnonzero(((p >= c.min(0) - near) & (p <= c.max(0) + near)).all(1))
        for i in range(0, len(here), 4096):
            far = np.minimum(far, np.hypot(*(p[None, here[i:i + 4096]] - c[:, None]).transpose(2, 0, 1)).min(1))
        if far.max() > near:
            continue
        reach = AROUND_M + STEP_M + off + max(0.0, float(b.h.max()) - LOW_M) / RISE + float(b.size.max())
        here = np.flatnonzero(((p >= c.min(0) - reach) & (p <= c.max(0) + reach)).all(1))
        g = basemap.ground_at(lat[here], lon[here], fetch=False).astype(np.float64) if len(here) else np.zeros(0)
        left[mine] = len(clear(b, lat[here], lon[here], np.where(np.isfinite(alt[here]), alt[here] - g, 0.0), g, off)) == len(b)
    return t[left]


def _places(lat: Any, lon: Any, alt: Any) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The track's places (lat, lon, height above the sea or nan), no further apart than STEP_M; nothing over a hole."""
    la, lo = (np.array([np.nan if v is None else v for v in a] if isinstance(a, (list, tuple)) else a, dtype=np.float64).reshape(-1) for a in (lat, lon))
    z = np.full(len(la), np.nan) if alt is None else np.array([np.nan if v is None else v for v in alt] if isinstance(alt, (list, tuple)) else alt, dtype=np.float64).reshape(-1)
    ok = np.isfinite(la) & np.isfinite(lo) & (np.abs(la) <= 90)
    if not ok.any():
        return la[:0], lo[:0], z[:0]
    dlo = (np.diff(lo) + 180) % 360 - 180
    with np.errstate(invalid="ignore"):
        d = np.hypot(np.diff(la), dlo * np.cos(np.radians(la[:-1]))) * M_LAT
    n = np.where(ok[:-1] & ok[1:], np.clip(np.ceil(np.nan_to_num(d, nan=1, posinf=1) / STEP_M), 1, 100_000), 1).astype(np.int64)
    i = np.append(np.repeat(np.arange(len(n)), n), len(la) - 1)
    f = np.append((np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)) / n[i[:-1]] if len(n) else [], 0.0)
    j = np.minimum(i + 1, len(la) - 1)
    mix = lambda a, b: np.where(f > 0, a + b * f, a)     # noqa: E731
    step = np.append(dlo, 0.0)
    la, lo, z = mix(la[i], la[j] - la[i]), mix(lo[i], step[i]), mix(z[i], z[j] - z[i])
    keep = np.isfinite(la) & np.isfinite(lo) & ok[i]
    return la[keep], lo[keep], z[keep]


def around(x: int, y: int, lat: Any, lon: Any, alt: Any, light: bool = False, apart: float = 0.0, thin: float = 1.0) -> Things:
    """A tile's things that stand with a track: near it everything that may (clear), farther fewer, none past NEAR_M. `alt`: metres above the sea; not
    known: as if it were on the ground; `apart`: metres a place of the track may lie off the ones given; `thin`:
    a share of them, everywhere alike (more would stand at once than a page may hold).

    A bridge is given whole by ONE tile, the one its middle piece is on, and the others it lies over say nothing of it: a page asks its tiles at different
    moments of a live flight, and two that each gave their own pieces left half a bridge standing."""
    t, whole = _stand(x, y)
    la, lo, z = _places(lat, lon, alt)
    if not len(t) or not len(la):
        return NONE
    near, full = (LIGHT_NEAR_M, LIGHT_FULL_M) if light else (NEAR_M, FULL_M)
    off = STEP_M ** 2 / 8 / ASIDE_M + 0.2 + apart
    return _join([_bridges_left(whole, la, lo, z, near, off), _beside_it(t[t.kind != BRIDGE], la, lo, z, near, full, light, off, thin)])


def bridges_away(x: int, y: int, t: Things) -> bool:
    """Is a bridge that this tile gives not among the things that stand there now (around)?"""
    return len(np.unique(_stand(x, y)[1].span, axis=0)) > len(np.unique(t.span[t.kind == BRIDGE], axis=0))


def _beside_it(t: Things, la: np.ndarray, lo: np.ndarray, z: np.ndarray, near: float, full: float, light: bool, off: float, thin: float) -> Things:
    """The houses and trees of around()."""
    if not len(t):
        return NONE
    o = (float(t.at[0, 0]), float(t.at[0, 1]))
    p, c = _from(lo, la, *o), _from(t.at[:, 0], t.at[:, 1], *o)
    here = ((p >= c.min(0) - near) & (p <= c.max(0) + near)).all(1)
    la, lo, z, p = la[here], lo[here], z[here], p[here]
    if not len(p):
        return NONE
    from scipy.spatial import cKDTree
    d = cKDTree(p).query(c)[0]
    w = np.clip((d - full) / (near - full), 0, 1)
    tall, tree = (t.h > 20) & (t.kind <= TOWER), (t.kind >= TREE) & (t.kind <= CONIFER)
    share = np.where(tall, 1 - 0.3 * w, 1 - np.where(t.kind <= TOWER, 0.8 * w ** 0.8, 0.9 * np.sqrt(w)))        # (the tall houses are a town's outline from afar)
    if light:
        share = np.where(t.kind <= TOWER, 0.95 - 0.75 * w ** 1.2, 0.8 - 0.7 * w ** 0.8)
    share = np.where(tree, np.maximum(share * thin, thin * FEW / max(1, int(tree.sum()))), share * thin)            # (a row of trees at a field is few: all of it)
    t = t[(d <= near) & (_chance(np.rint(t.at[:, 0] * 2e5), np.rint(t.at[:, 1] * 2e5), 391) < share)]
    if not len(t):
        return NONE
    reach = min(NEAR_M, AROUND_M + float(t.h.max()) / RISE)                        # past this nothing is asked of a thing
    near_ = ((p >= c.min(0) - reach) & (p <= c.max(0) + reach)).all(1)
    la, lo, z, p = la[near_], lo[near_], z[near_], p[near_]
    if not len(p):
        return t
    g = basemap.ground_at(la, lo, fetch=False).astype(np.float64)
    high = np.where(np.isfinite(z), z - g, 0.0)
    if len(p) > 4000:                                                      # a way flown over and over: the lowest of each 6 m square
        cell = np.floor(p / 6).astype(np.int64)
        order = np.argsort(high, kind="stable")
        _, first = np.unique(cell[order], axis=0, return_index=True)
        m = order[first]
        la, lo, high, g, off = la[m], lo[m], high[m], g[m], off + 6 * math.sqrt(2)
    return clear(t, la, lo, high, g, off)


# ------------------------------------------------------------------ the shapes
# pale and local, near the landscape's own town (natural.land); nothing as strong as a track, an error or a finding
WALLS = np.array([(196, 189, 176), (186, 179, 167), (204, 199, 190), (181, 172, 158), (192, 190, 186)], dtype=np.float64)
DRY_WALLS = np.array([(204, 190, 166), (196, 180, 154), (210, 200, 180), (190, 174, 150), (200, 188, 170)], dtype=np.float64)
TILES = np.array([(139, 120, 106), (126, 116, 109), (116, 113, 112), (146, 127, 110), (122, 108, 98)], dtype=np.float64)       # a pitched roof
FLAT, DRY_FLAT, GLASS, DECK = (160, 157, 150), (186, 174, 152), (172, 178, 180), (158, 155, 149)
LEAVES = {TREE: ((72, 90, 50), (80, 98, 56), (64, 84, 46)), PALM: ((92, 108, 64), (82, 100, 58), (100, 110, 70)), CONIFER: ((54, 72, 50), (48, 64, 46), (62, 78, 54))}
SNOW_ON = (218, 222, 228)
NIGHT = (0.36, 0.42, 0.50)       # near the ground at night (basemap.render_land), a little less blue: a grey wall stays grey
Mesh = Tuple[np.ndarray, np.ndarray, np.ndarray]           # corners (m), colours, triangles


def inks(dark: bool) -> List[Tuple[float, ...]]:
    """Every colour a thing may have before it is lit."""
    every = [*WALLS, *DRY_WALLS, *TILES, FLAT, DRY_FLAT, GLASS, DECK, *(c for v in LEAVES.values() for c in v), SNOW_ON]
    return [tuple(float(a * b) for a, b in zip(c, NIGHT if dark else (1, 1, 1))) for c in every]


def _lit(nx: np.ndarray, ny: np.ndarray, east: bool) -> np.ndarray:
    """A wall's light by where it looks: the sun in the north-west, or in the north-east (as the ground's own hills)."""
    return 0.86 + 0.20 * ((0.8 if east else -0.8) * nx + 0.6 * ny)


def _boxes(t: Things, c: np.ndarray, g: np.ndarray, ink: np.ndarray, top_ink: np.ndarray, east: bool) -> List[Mesh]:
    """Walls and roofs: `c` the corners (n, 4, 2; turning left), `g` the floor."""
    n, eave = len(t), g + t.h - t.roof
    a, b = c, np.roll(c, -1, axis=1)
    e = b - a
    L = np.maximum(np.hypot(e[..., 0], e[..., 1]), 1e-6)
    lit = _lit(e[..., 1] / L, -e[..., 0] / L, east)[..., None]
    low, up = np.broadcast_to((g - 1.5)[:, None], (n, 4)), np.broadcast_to(eave[:, None], (n, 4))
    v = np.stack([np.dstack([a, low]), np.dstack([b, low]), np.dstack([b, up]), np.dstack([a, up])], axis=2).reshape(-1, 3)
    w = ink[:, None, :] * lit
    col = np.stack([w * 0.78, w * 0.78, w, w], axis=2).reshape(-1, 3)      # (darker at its foot)
    k = np.arange(n * 4)[:, None] * 4
    out: List[Mesh] = [(v, col, np.concatenate([k + (0, 1, 2), k + (0, 2, 3)]))]
    f = np.flatnonzero(t.roof <= 0)
    if len(f):
        k = np.arange(len(f))[:, None] * 4
        out.append((np.dstack([c[f], np.broadcast_to(eave[f][:, None], (len(f), 4))]).reshape(-1, 3), np.repeat(top_ink[f], 4, axis=0), np.concatenate([k + (0, 1, 2), k + (0, 2, 3)])))
    f = np.flatnonzero(t.roof > 0)
    if len(f):                                                             # two slopes along the longer side, a little over the walls, and the two gables
        q = np.where((t.size[f, 0] >= t.size[f, 1])[:, None, None], c[f], np.roll(c[f], -1, axis=1))
        m1, m2, r, z = (q[:, 3] + q[:, 0]) / 2, (q[:, 1] + q[:, 2]) / 2, (g + t.h)[f], eave[f]
        along = (q[:, 0] - q[:, 1]) / np.maximum(np.hypot(*(q[:, 0] - q[:, 1]).T), 1e-6)[:, None] * 0.5
        side = (q[:, 0] - q[:, 3]) / np.maximum(np.hypot(*(q[:, 0] - q[:, 3]).T), 1e-6)[:, None] * 0.5
        for p0, p1, r0, r1, s, x in ((q[:, 0], q[:, 1], m1, m2, side, along), (q[:, 2], q[:, 3], m2, m1, -side, -along)):
            no = s / 0.5
            shade = 0.94 + 0.16 * ((0.8 if east else -0.8) * no[:, 0] + 0.6 * no[:, 1])
            face = np.stack([np.column_stack([p0 + s + x, z - 0.25]), np.column_stack([p1 + s - x, z - 0.25]), np.column_stack([r1 - x, r]), np.column_stack([r0 + x, r])], axis=1)
            k = np.arange(len(f))[:, None] * 4
            out.append((face.reshape(-1, 3), np.repeat(top_ink[f] * shade[:, None], 4, axis=0), np.concatenate([k + (0, 1, 2), k + (0, 2, 3)])))
        for p0, p1, m in ((q[:, 3], q[:, 0], m1), (q[:, 1], q[:, 2], m2)):
            e = p1 - p0
            shade = _lit(e[:, 1] / np.maximum(np.hypot(*e.T), 1e-6), -e[:, 0] / np.maximum(np.hypot(*e.T), 1e-6), east)
            tri = np.stack([np.column_stack([p0, z]), np.column_stack([p1, z]), np.column_stack([m, r - 0.1])], axis=1)
            out.append((tri.reshape(-1, 3), np.repeat(ink[f] * shade[:, None], 3, axis=0), np.arange(len(f) * 3).reshape(-1, 3)))
    return out


def _crown(kind: int, light: bool = False) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """One tree of height 1 and width 1: (corners, how light each is to (west, north, all), triangles)."""
    v: List[Tuple[float, float, float]] = []
    f: List[Tuple[int, int, int]] = []

    def ring(r: float, z: float, n: int, turn: float = 0.0) -> int:
        at = len(v)
        v.extend((r * math.cos(turn + 2 * math.pi * i / n), r * math.sin(turn + 2 * math.pi * i / n), z) for i in range(n))
        return at
    if light and kind == CONIFER:                                          # (with no graphics card: a third of the corners)
        a = ring(0.5, 0.12, 5)
        v.append((0, 0, 1.0))
        f += [(a + i, a + (i + 1) % 5, a + 5) for i in range(5)]
    elif light and kind == TREE:
        a, b = ring(0.42, 0.2, 4), ring(0.46, 0.66, 4, 0.785)
        v.append((0, 0, 1.0))
        f += [q for i in range(4) for q in ((a + i, a + (i + 1) % 4, b + i), (a + (i + 1) % 4, b + (i + 1) % 4, b + i), (b + i, b + (i + 1) % 4, b + 4))]
    elif kind == CONIFER:
        for r, z, top in ((0.5, 0.12, 0.66), (0.34, 0.48, 1.0)):
            a = ring(r, z, 6)
            v.append((0, 0, top))
            f += [(a + i, a + (i + 1) % 6, len(v) - 1) for i in range(6)]
    elif kind == PALM:
        a = ring(0.035, 0, 3)
        v.append((0, 0, 0.9))
        f += [(a + i, a + (i + 1) % 3, len(v) - 1) for i in range(3)]
        for i in range(7):                                                 # leaves that hang
            way = 2 * math.pi * i / 7
            v += [(0, 0, 0.9), *((r * math.cos(way + d), r * math.sin(way + d), z) for r, z, d in ((0.28, 1.0, -0.35), (0.5, 0.78, 0.0), (0.28, 1.0, 0.35)))]
            f += [(len(v) - 4, len(v) - 3, len(v) - 2), (len(v) - 4, len(v) - 2, len(v) - 1)]
    else:
        a, b, c = ring(0.06, 0.0, 6), ring(0.5, 0.42, 6, 0.3), ring(0.38, 0.8, 6, 0.8)
        v.append((0, 0, 1.0))
        for lo, up in ((a, b), (b, c)):
            f += [q for i in range(6) for q in ((lo + i, lo + (i + 1) % 6, up + i), (lo + (i + 1) % 6, up + (i + 1) % 6, up + i))]
        f += [(c + i, c + (i + 1) % 6, len(v) - 1) for i in range(6)]
    p = np.array(v)
    return p, np.column_stack([-p[:, 0] * 2, p[:, 1] * 2, 0.62 + 0.5 * p[:, 2]]), np.array(f)


CROWNS = {(k, light): _crown(k, light) for k in (TREE, PALM, CONIFER) for light in (False, True)}


def _wood(t: Things, kind: int, xy: np.ndarray, g: np.ndarray, east: bool, simple: bool) -> Mesh:
    p, light, f = CROWNS[kind, simple]
    co, si = np.cos(t.turn)[:, None], np.sin(t.turn)[:, None]
    w, h = t.size[:, :1].astype(np.float64), t.h[:, None].astype(np.float64)
    x, y = p[None, :, 0] * w, p[None, :, 1] * w
    v = np.stack([xy[:, :1] + x * co - y * si, xy[:, 1:] + x * si + y * co, g[:, None] - 0.3 + p[None, :, 2] * (h + 0.3)], axis=-1)
    lx, ly = -light[:, 0] / 2, light[:, 1] / 2                             # (which way each corner looks, turned with its tree)
    nx, ny = lx[None] * co - ly[None] * si, lx[None] * si + ly[None] * co
    shade = light[None, :, 2] + 0.22 * ((0.8 if east else -0.8) * nx + 0.6 * ny) * 2
    ink = np.array(LEAVES[kind], dtype=np.float64)[np.minimum((t.tone * 3).astype(int), 2)]
    if kind == TREE:                                                       # as dark as the drawn wood they stand in (natural.land): the jungle's, or a colder one's
        wet = np.clip((27 - np.abs(t.at[:, 1])) / 15, 0, 1) * (1 - np.clip(3 * t.dry, 0, 1))
        ink = ink * (np.array((1.0, 1.0, 1.0)) + (np.array((0.66, 0.84, 0.72)) - 1.0) * wet[:, None])
    ink = ink + (np.array(SNOW_ON) - ink) * (0.6 * t.snow)[:, None]
    n = len(p)
    return v.reshape(-1, 3), (ink[:, None, :] * shade[..., None]).reshape(-1, 3), (f[None] + (np.arange(len(t)) * n)[:, None, None]).reshape(-1, 3)


def _deck(t: Things, c: np.ndarray, top: np.ndarray, g: np.ndarray, east: bool) -> List[Mesh]:
    """Pieces of a deck 1.2 m thick with low sides, and the piers under them. `c`: the corners; the first and the last are at a piece's far end."""
    n, ink = len(t), np.array(DECK, dtype=np.float64)
    z = np.stack([top[:, 1], top[:, 0], top[:, 0], top[:, 1]], axis=1)
    out: List[Mesh] = []
    k4 = np.arange(n)[:, None] * 4
    out.append((np.dstack([c, z]).reshape(-1, 3), np.tile(ink * 0.92, (4 * n, 1)), np.concatenate([k4 + (0, 1, 2), k4 + (0, 2, 3)])))
    for a, b in ((0, 1), (2, 3)):                                          # its two long sides, with a parapet
        e = c[:, b] - c[:, a]
        L = np.maximum(np.hypot(*e.T), 1e-6)
        lit = _lit(e[:, 1] / L, -e[:, 0] / L, east)
        for turn in (False, True):                                         # (the parapet is seen from the road too)
            p, r = (b, a) if turn else (a, b)
            lo = 0.0 if turn else -1.2
            v = np.stack([np.column_stack([c[:, p], z[:, p] + lo]), np.column_stack([c[:, r], z[:, r] + lo]), np.column_stack([c[:, r], z[:, r] + 0.9]), np.column_stack([c[:, p], z[:, p] + 0.9])], axis=1)
            out.append((v.reshape(-1, 3), np.repeat(ink * (np.ones((n, 1)) if turn else lit[:, None]), 4, axis=0), np.concatenate([k4 + (0, 1, 2), k4 + (0, 2, 3)])))
    i = np.flatnonzero(t.ends[:, 2] > 0)
    if len(i):
        co, si = np.cos(t.turn[i]), np.sin(t.turn[i])
        m = (c[i, 1] + c[i, 2]) / 2
        half = np.column_stack([np.full(len(i), 0.8), t.size[i, 1] * 0.32])
        q = half[:, None, :] * np.array([(1, 1), (-1, 1), (-1, -1), (1, -1)])
        cc = m[:, None] + np.stack([q[..., 0] * co[:, None] - q[..., 1] * si[:, None], q[..., 0] * si[:, None] + q[..., 1] * co[:, None]], axis=-1)
        pier = t[i]
        pier.h, pier.roof = (top[i, 0] - 1.0 - g[i]).astype(np.float32), np.zeros(len(i), np.float32)
        out += _boxes(pier, cc, g[i], np.tile(ink * 0.85, (len(i), 1)), np.tile(ink * 0.8, (len(i), 1)), east)
    return out


def _frame(lat: float, lon: float) -> np.ndarray:
    """Metres to a degree of longitude and latitude there, on the ellipsoid."""
    p, e2, a = math.radians(lat), 6.69437999014e-3, 6_378_137.0
    w = 1 - e2 * math.sin(p) ** 2
    return np.array([a / math.sqrt(w) * math.cos(p), a * (1 - e2) / w ** 1.5]) * math.pi / 180


def glb(t: Things, dark: bool, east: bool = False, light: bool = False) -> Tuple[bytes, Dict[str, Any]]:
    """(a binary glTF, what is in it): one mesh, its frame east, north and up at `lat`, `lon` on the ellipsoid."""
    o = (t.at.min(0) + t.at.max(0)) / 2
    k = _frame(o[1], o[0])
    c = (corners(t) - o) * k
    xy = (t.at - o) * k
    g = t.floor.astype(np.float64) - np.sum(xy ** 2, axis=1) / 2 / EARTH_M                     # (the tile is flat, the earth is not)
    parts: List[Mesh] = []
    built = np.flatnonzero(t.kind <= TOWER)
    if len(built):
        b = t[built]
        pick = np.minimum((b.tone * 5).astype(int), 4)
        dry = b.dry.astype(np.float64)[:, None]
        walls = WALLS[pick] + (DRY_WALLS[pick] - WALLS[pick]) * np.clip(dry * 1.6, 0, 1)
        walls = np.where((b.kind == TOWER)[:, None] & (pick % 2 == 0)[:, None], walls * 0.45 + np.array(GLASS) * 0.55, walls)
        flat = np.array(FLAT) + (np.array(DRY_FLAT) - np.array(FLAT)) * np.clip(dry * 1.6, 0, 1)
        roof = np.where((b.roof > 0)[:, None], TILES[pick], flat * (0.92 + 0.16 * b.tone)[:, None])
        roof = roof + (np.array(SNOW_ON) - roof) * np.clip(1.5 * b.snow, 0, 1)[:, None]
        parts += _boxes(b, c[built], g[built], walls, roof, east)
    for kind in (TREE, PALM, CONIFER):
        i = np.flatnonzero(t.kind == kind)
        if len(i):
            parts.append(_wood(t[i], kind, xy[i], g[i], east, light))
    i = np.flatnonzero(t.kind == BRIDGE)
    if len(i):
        sink = (t.floor[i] - g[i]).astype(np.float64)[:, None]
        parts += _deck(t[i], c[i], t.ends[i, :2] - sink, g[i], east)
    v, col, f, n = [], [], [], 0
    for pv, pc, pf in parts:
        v.append(pv)
        col.append(pc)
        f.append(pf + n)
        n += len(pv)
    mesh = (np.concatenate(v), np.concatenate(col) * (NIGHT if dark else (1, 1, 1)), np.concatenate(f))
    names = t.names().tolist()
    about = {"lat": round(float(o[1]), 7), "lon": round(float(o[0]), 7), "things": len(t), **{q: names.count(q) for q in KINDS}}
    if len(i):
        about["spans"] = _boxes_of(t[i])
    return _bytes(mesh, about), about


def _boxes_of(t: Things) -> List[List[float]]:
    """Where each bridge is, which may go on out of its tile: the middle of its box (lat, lon), and half of it to the north and to the east, metres."""
    out = []
    for e in np.unique(t.span, axis=0):
        c = corners(t[(t.span == e).all(1)]).reshape(-1, 2)
        lon, lat = (c.min(0) + c.max(0)) / 2
        half = _from(c[:, 0], c[:, 1], lon, lat).max(0)
        out.append([round(float(lat), 7), round(float(lon), 7), math.ceil(half[1]), math.ceil(half[0])])
    return out


def _bytes(m: Mesh, extras: Dict[str, Any]) -> bytes:
    """A mesh as a binary glTF: corners in 16 bits over its box, colours in 8."""
    v, c, f = m
    lo, step = v.min(0), np.maximum(np.ptp(v, axis=0), 1e-3) / 65535
    pos = np.zeros((len(v), 4), dtype="<u2")
    pos[:, :3] = np.rint((v - lo) / step)
    col = np.full((len(v), 4), 255, dtype=np.uint8)
    col[:, :3] = np.clip(np.rint(255 * (np.clip(c, 0, 255) / 255) ** 2.2), 0, 255)             # (a glTF's colours are linear)
    ids = f.reshape(-1).astype("<u2" if len(v) < 65535 else "<u4")
    blob, views, acc = bytearray(), [], []
    for a, kind, shape, target, more in ((pos, 5123, "VEC3", 34962, {"byteStride": 8}), (col, 5121, "VEC3", 34962, {"byteStride": 4}), (ids, 5123 if ids.dtype == np.dtype("<u2") else 5125, "SCALAR", 34963, {})):
        blob += b"\0" * (-len(blob) % 4)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": a.nbytes, "target": target, **more})
        blob += a.tobytes()
        acc.append({"bufferView": len(views) - 1, "componentType": kind, "count": len(a), "type": shape})
    acc[0].update(min=pos[:, :3].min(0).tolist(), max=pos[:, :3].max(0).tolist())
    acc[1]["normalized"] = True
    blob += b"\0" * (-len(blob) % 4)
    box = np.eye(4)
    box[:3, :3], box[:3, 3] = np.diag(step), lo
    used = ["KHR_mesh_quantization", "KHR_materials_unlit"]
    doc = {"asset": {"version": "2.0", "generator": "Signal Viewer"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "matrix": box.T.reshape(-1).tolist()}],
           "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "COLOR_0": 1}, "indices": 2, "material": 0}]}],
           "materials": [{"pbrMetallicRoughness": {"metallicFactor": 0}, "extensions": {"KHR_materials_unlit": {}}}], "extensionsUsed": used, "extensionsRequired": used[:1],
           "accessors": acc, "bufferViews": views, "buffers": [{"byteLength": len(blob)}], "extras": extras}
    j = json.dumps(doc, separators=(",", ":")).encode()
    j += b" " * (-len(j) % 4)
    return struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(blob)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob)
