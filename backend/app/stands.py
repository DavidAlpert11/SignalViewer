"""
What really stands there (MAP M6, a trial): the buildings, masts, woods and bridges round a track on the 3D map.

The PLACES are real (Overture Maps / OpenStreetMap, packed by tools/make_stands.py); so is a height, where one is written. Most have none:
those are drawn at a usual height and paler, and no number is ever made of them (`nearest`). Only the SHAPE is by rule.

  * the file: cells of CELL degrees, each its own LZMA block (a country is opened a few cells at a time): columns of whole numbers of STEP_M
  * choose(): what is within NEAR_M of a track, never more than MAX_THINGS, what a flight can hit first; what is left out is counted
  * glb(): all of it as one glTF - a mesh to a cell in quantised numbers, masts and trees as instances - so that the page only loads it
  * nearest(): how near a track came to one of them
"""
import json
import lzma
import math
import os
import struct
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

import numpy as np

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "basemap_data", "stands")
EXT = ".svs"
MAGIC = b"SVS1"
CELL = 0.05                      # degrees
STEP_M = 0.3
NEAR_M, LIGHT_M = 2_000.0, 300.0
MAX_THINGS, LIGHT_BUILDINGS = 20_000, 1_500
TREES, TREE_APART_M, TREE_OFF_M = 4_000, 14.0, 50.0       # most of them, how far apart, and never nearer to the track than this (each alone is no real tree)
M_LAT, EARTH_M = 111_320.0, 6_371_000.0
LAYERS = ("buildings", "masts", "woods", "bridges")
HOW = (None, "height", "floors")
FLOOR_M = 3.1
Thing = Dict[str, Any]           # rings: [(lon, lat) ...] each, the first the outline; h: metres or None; how: what said it; kind


@dataclass
class Area:
    """What a file, or the cells of it that were asked for, holds."""
    buildings: List[Thing] = field(default_factory=list)
    masts: List[Thing] = field(default_factory=list)
    woods: List[Thing] = field(default_factory=list)
    bridges: List[Thing] = field(default_factory=list)


# ------------------------------------------------------------------ the file
def _planes(v: Any) -> bytes:
    """Whole numbers as four planes of bytes, the small ones of either sign first: what LZMA packs best."""
    a = np.asarray(v, dtype=np.int64)
    z = ((a << 1) ^ (a >> 63)).astype("<u4")
    return z.view(np.uint8).reshape(-1, 4).T.tobytes()


def _unplane(b: bytes, n: int) -> np.ndarray:
    z = np.frombuffer(b, dtype=np.uint8).reshape(4, n).T.copy().view("<u4").reshape(n).astype(np.int64)
    return (z >> 1) ^ -(z & 1)


def _steps(cell: Tuple[int, int]) -> Tuple[float, float]:
    """Degrees of longitude and latitude to STEP_M, in this cell."""
    return STEP_M / (M_LAT * max(0.02, math.cos(math.radians((cell[1] + 0.5) * CELL)))), STEP_M / M_LAT


def _pack(cell: Tuple[int, int], layers: List[List[Thing]], kinds: Dict[str, int]) -> bytes:
    out = []
    dx, dy = _steps(cell)
    for things in layers:
        q = [[np.rint((np.asarray(r, dtype=np.float64) - (cell[0] * CELL, cell[1] * CELL)) / (dx, dy)).astype(np.int64) for r in t["rings"]] for t in things]
        order = sorted(range(len(q)), key=lambda i: (q[i][0][0][0] // 400, q[i][0][0][1]))         # (neighbours follow each other: small steps between them)
        rings = [r for i in order for r in q[i]]
        xy = np.concatenate(rings) if rings else np.zeros((0, 2), dtype=np.int64)
        # each corner from the one before it, a ring's first from the first of the ring before: the two are told apart, they are of different sizes
        first = np.array([r[0] for r in rings], dtype=np.int64).reshape(-1, 2)
        ends = np.cumsum([len(r) for r in rings]).astype(np.int64)
        d = np.diff(xy, axis=0, prepend=np.zeros((1, 2), dtype=np.int64))
        inner = np.ones(len(xy), dtype=bool)
        inner[np.concatenate([[0], ends[:-1]]).astype(np.int64) if len(ends) else []] = False
        f = np.diff(first, axis=0, prepend=np.zeros((1, 2), dtype=np.int64))
        cols: List[Any] = [[len(q[i]) for i in order], [len(r) for r in rings], f[:, 0], f[:, 1], d[inner, 0], d[inner, 1],
                [0 if things[i]["h"] is None else max(1, round(things[i]["h"] * 10)) for i in order], [HOW.index(things[i].get("how")) if things[i]["h"] is not None else 0 for i in order],
                [kinds.setdefault(things[i].get("kind") or "", len(kinds)) for i in order]]
        for c in cols:
            out.append(struct.pack("<I", len(c)) + _planes(c))
    return lzma.compress(b"".join(out), format=lzma.FORMAT_ALONE, preset=9 | lzma.PRESET_EXTREME)


def encode(buildings: List[Thing], masts: List[Thing], woods: List[Thing], bridges: List[Thing], **about: Any) -> bytes:
    """A file's bytes. A mast is a thing with lon and lat (a place alone)."""
    cells: Dict[Tuple[int, int], List[List[Thing]]] = {}
    for k, layer in enumerate((buildings, masts, woods, bridges)):
        for t in layer:
            if "rings" not in t:
                t = {**t, "rings": [[(t["lon"], t["lat"])]]}
            t = {"h": None, "how": None if t.get("h") is None else "height", **t}
            lo, la = t["rings"][0][0]
            cells.setdefault((math.floor(lo / CELL), math.floor(la / CELL)), [[] for _ in LAYERS])[k].append(t)
    kinds: Dict[str, int] = {"": 0}
    blocks = {c: _pack(c, cells[c], kinds) for c in sorted(cells)}
    index, at = [], 0
    for c, b in blocks.items():
        index.append([*c, at, len(b)])
        at += len(b)
    head = json.dumps({"cells": index, "kinds": list(kinds), "counts": [len(buildings), len(masts), len(woods), len(bridges)], **about}, separators=(",", ":")).encode()
    return MAGIC + struct.pack("<I", len(head)) + head + b"".join(blocks.values())


def _head(data: bytes) -> Tuple[dict, int]:
    if data[:4] != MAGIC:
        raise ValueError("Not a file of what stands there (.svs, stands), or one of a later version of the app.")
    try:
        n = struct.unpack("<I", data[4:8])[0]
        return json.loads(data[8:8 + n]), 8 + n
    except (struct.error, ValueError):
        raise ValueError("This file of what stands there (.svs, stands) is cut short: copy it again.") from None


def _unpack(cell: Tuple[int, int], block: bytes, kinds: List[str], into: Area) -> None:
    raw, at = lzma.decompress(block), 0
    dx, dy = _steps(cell)

    def col() -> np.ndarray:
        nonlocal at
        n = struct.unpack_from("<I", raw, at)[0]
        at += 4 + 4 * n
        return _unplane(raw[at - 4 * n:at], n)
    for name in LAYERS:
        nr, nc, fx, fy, ix, iy, h, how, kind = (col() for _ in range(9))
        start = np.concatenate([[0], np.cumsum(nc)]).astype(np.int64)
        d = np.zeros((int(start[-1]), 2), dtype=np.int64)
        inner = np.ones(len(d), dtype=bool)
        inner[start[:-1]] = False
        d[inner] = np.column_stack([ix, iy])
        xy = np.cumsum(d, axis=0)
        if len(nc):
            xy += np.repeat(np.cumsum(np.column_stack([fx, fy]), axis=0) - xy[start[:-1]], nc, axis=0)
        ll = xy * (dx, dy) + (cell[0] * CELL, cell[1] * CELL)
        out, r = getattr(into, name), 0
        for i in range(len(nr)):
            k = int(nr[i])
            t: Thing = {"rings": [ll[start[j]:start[j + 1]] for j in range(r, r + k)], "h": round(int(h[i]) / 10, 1) if h[i] else None, "how": HOW[int(how[i])], "kind": kinds[int(kind[i])]}
            if name == "masts":
                t["lon"], t["lat"] = float(t["rings"][0][0][0]), float(t["rings"][0][0][1])
            out.append(t)
            r += k


def decode(data: bytes, box: Optional[Tuple[float, float, float, float]] = None) -> Area:
    """What a file's bytes hold; with `box` (south, west, north, east) only the cells that touch it."""
    head, at0 = _head(data)
    out = Area()
    for cx, cy, at, n in head["cells"]:
        if box and not (cy * CELL <= box[2] and (cy + 1) * CELL >= box[0] and cx * CELL <= box[3] and (cx + 1) * CELL >= box[1]):
            continue
        try:
            _unpack((cx, cy), data[at0 + at:at0 + at + n], head["kinds"], out)
        except (lzma.LZMAError, struct.error, ValueError, EOFError):
            raise ValueError("This file of what stands there (.svs, stands) is cut short: copy it again.") from None
    return out


def read(path: str, box: Optional[Tuple[float, float, float, float]] = None) -> Area:
    with open(path, "rb") as f:
        return decode(f.read(), box)


def near(lat: Any, lon: Any, within: float = NEAR_M) -> Area:
    """Everything the bundled files know round these places (their box)."""
    la, lo = _places(lat, lon)
    if not len(la) or not os.path.isdir(DATA):
        return Area()
    dy = within / M_LAT
    dx = dy / max(0.02, math.cos(math.radians(float(np.abs(la).max()))))
    # (rounded out to a hundredth of a degree: the same flight asked for again is answered from memory)
    box = (math.floor((la.min() - dy) * 100) / 100, math.floor((lo.min() - dx) * 100) / 100, math.ceil((la.max() + dy) * 100) / 100, math.ceil((lo.max() + dx) * 100) / 100)
    return _near(box, tuple(sorted((f, os.path.getmtime(os.path.join(DATA, f))) for f in os.listdir(DATA) if f.endswith(EXT))))


@lru_cache(maxsize=2)
def _near(box: Tuple[float, float, float, float], files: Tuple[Tuple[str, float], ...]) -> Area:
    out = Area()
    for f, _when in files:
        a = read(os.path.join(DATA, f), box)
        for k in LAYERS:
            getattr(out, k).extend(getattr(a, k))
    return out


# ------------------------------------------------------------------ what is drawn
@dataclass
class Pick:
    buildings: List[Thing] = field(default_factory=list)
    masts: List[Thing] = field(default_factory=list)
    bridges: List[Thing] = field(default_factory=list)
    tree_at: np.ndarray = field(default_factory=lambda: np.zeros((0, 2)))         # lon, lat
    left: int = 0                                                                  # near enough, and not drawn: over the budget
    off: np.ndarray = field(default_factory=lambda: np.zeros(0))                   # how far each building is from the track, m

    @property
    def trees(self) -> int:
        return len(self.tree_at)

    @property
    def things(self) -> int:
        return len(self.buildings) + len(self.masts) + len(self.bridges) + self.trees


def _places(lat: Any, lon: Any) -> Tuple[np.ndarray, np.ndarray]:
    la, lo = np.asarray(lat, dtype=np.float64), np.asarray(lon, dtype=np.float64)
    ok = np.isfinite(la) & np.isfinite(lo) & (np.abs(la) <= 89)
    return la[ok], lo[ok]


def _along(lat: Any, lon: Any, step: float) -> np.ndarray:
    """The track's places, lon and lat, no further apart than `step` metres; nothing between two samples that have none between them (a hole)."""
    la, lo = np.asarray(lat, dtype=np.float64), np.asarray(lon, dtype=np.float64)
    if len(la) < 2:
        la, lo = _places(la, lo)
        return np.column_stack([lo, la])
    with np.errstate(invalid="ignore"):
        d = np.hypot(np.diff(la), np.diff(lo) * np.cos(np.radians(la[:-1]))) * M_LAT
    n = np.where(np.isfinite(d), np.clip(np.ceil(np.nan_to_num(d) / step), 1, 2000), 1).astype(np.int64)
    i = np.repeat(np.arange(len(n)), n)
    f = (np.arange(len(i)) - np.repeat(np.cumsum(n) - n, n)) / n[i]
    out = np.column_stack([lo[i] + (np.where(f > 0, lo[i + 1], lo[i]) - lo[i]) * f, la[i] + (np.where(f > 0, la[i + 1], la[i]) - la[i]) * f])
    out = np.vstack([out, [lo[-1], la[-1]]])
    return out[np.isfinite(out).all(axis=1)]


def _apart(things: List[Thing], track: np.ndarray) -> np.ndarray:
    """How far each thing's outline (its corners) is from the track, metres."""
    from scipy.spatial import cKDTree
    if not things or not len(track):
        return np.full(len(things), np.inf)
    k = np.array([math.cos(math.radians(float(track[:, 1].mean()))), 1.0]) * M_LAT
    n = np.array([len(t["rings"][0]) for t in things])
    d = cKDTree(track * k).query(np.concatenate([t["rings"][0] for t in things]) * k)[0]
    return np.minimum.reduceat(d, np.cumsum(n) - n)


def _inside(p: np.ndarray, rings: List[np.ndarray]) -> np.ndarray:
    """Which of the points are inside the outline and in none of its holes (even - odd)."""
    odd = np.zeros(len(p), dtype=bool)
    for r in rings:
        a, b = np.asarray(r), np.roll(np.asarray(r), -1, axis=0)
        for (ax, ay), (bx, by) in zip(a, b):
            if ay != by:
                odd ^= ((ay > p[:, 1]) != (by > p[:, 1])) & (p[:, 0] < (bx - ax) * (p[:, 1] - ay) / (by - ay) + ax)
    return odd


def _trees(woods: List[Thing], track: np.ndarray, most: int) -> np.ndarray:
    """Trees by rule inside the real outline of a wood, on a grid that is a little out of line; the same ones every time. Too many for the budget:
    wider apart, everywhere alike."""
    from scipy.spatial import cKDTree
    near_ = [w for w, d in zip(woods, _apart(woods, track)) if d <= NEAR_M]
    if not near_ or most <= 0:
        return np.zeros((0, 2))
    lat0 = float(track[:, 1].mean())
    k = np.array([math.cos(math.radians(lat0)), 1.0]) * M_LAT
    tree, apart = cKDTree(track * k), TREE_APART_M
    while True:
        out = []
        for w in near_:
            m = [np.asarray(r) * k / apart for r in w["rings"]]
            lo, hi = np.floor(m[0].min(0)).astype(np.int64), np.ceil(m[0].max(0)).astype(np.int64)
            at = (track * k / apart)
            lo, hi = np.maximum(lo, np.floor(at.min(0) - NEAR_M / apart).astype(np.int64)), np.minimum(hi, np.ceil(at.max(0) + NEAR_M / apart).astype(np.int64))
            if (hi <= lo).any() or float(np.prod((hi - lo).astype(float))) > 4e6:
                continue
            g = np.stack(np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1])), axis=-1).reshape(-1, 2)
            h = (g[:, 0] * 73_856_093) ^ (g[:, 1] * 19_349_663)
            p = g + 0.5 + np.column_stack([(h % 97) / 97 - 0.5, ((h // 97) % 89) / 89 - 0.5]) * 0.8
            p = p[_inside(p, m)] * apart
            d = tree.query(p)[0] if len(p) else np.zeros(0)
            out.append(p[(d <= NEAR_M) & (d >= TREE_OFF_M)])
        got = np.unique(np.vstack(out), axis=0) if out else np.zeros((0, 2))
        if len(got) <= most:
            return got / k
        apart *= max(1.1, math.sqrt(len(got) / most))


def choose(area: Area, lat: Any, lon: Any, light: bool = False, most: int = MAX_THINGS) -> Pick:
    """What is drawn round a track. What a flight can hit first; then the buildings, the nearest first; what is left of the budget to the woods.
    `light` (no graphics card): what can be hit, and the nearest buildings."""
    track = _along(lat, lon, 50.0)
    out = Pick()
    if not len(track):
        return out

    def within(things: List[Thing], reach: float) -> Tuple[List[Thing], np.ndarray]:
        d = _apart(things, track)
        i = np.flatnonzero(d <= reach + STEP_M)
        i = i[np.argsort(d[i], kind="stable")]
        return [things[j] for j in i], d[i]
    masts, bridges = within(area.masts, NEAR_M)[0], within(area.bridges, NEAR_M)[0]
    out.masts = masts[:most]
    out.bridges = bridges[:most - len(out.masts)]
    buildings, off = within(area.buildings, LIGHT_M if light else NEAR_M)
    room = most - len(out.masts) - len(out.bridges)
    out.buildings = buildings[:min(room, LIGHT_BUILDINGS) if light else room]
    out.off = off[:len(out.buildings)]
    out.left = len(masts) + len(bridges) + len(buildings) - out.things
    if not light:
        out.tree_at = _trees(area.woods, track, min(TREES, most - out.things))
    return out


# ------------------------------------------------------------------ the shapes
def _ring(r: np.ndarray, ccw: bool) -> np.ndarray:
    """A ring with no corner twice in a row, turning the way asked for."""
    keep = np.any(np.abs(r - np.roll(r, 1, axis=0)) > 1e-9, axis=1)
    r = r[keep]
    x, y = r[:, 0], r[:, 1]
    a = float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)) if len(r) else 0.0
    return r if (a > 0) == ccw else r[::-1]


def _ears(p: List[Tuple[float, float]]) -> List[Tuple[int, int, int]]:
    """The triangles of a simple polygon that turns left (ear clipping). One that crosses itself: as many as there are, never an endless search."""
    left, out = list(range(len(p))), []
    i = tries = 0
    while len(left) > 3 and tries < len(left):
        n = len(left)
        a, b, c = left[i % n - 1], left[i % n], left[(i + 1) % n]
        (ax, ay), (bx, by), (cx, cy) = p[a], p[b], p[c]
        turn = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        ok = turn >= -1e-9
        if ok and turn > 1e-9:
            for j in left:
                q = p[j]
                if q == p[a] or q == p[b] or q == p[c]:
                    continue
                x, y = q
                if (bx - ax) * (y - ay) - (by - ay) * (x - ax) >= 0 and (cx - bx) * (y - by) - (cy - by) * (x - bx) >= 0 and (ax - cx) * (y - cy) - (ay - cy) * (x - cx) >= 0:
                    ok = False
                    break
        if ok:
            if turn > 1e-9:
                out.append((a, b, c))
            left.pop(i % n)
            tries = 0
        else:
            i, tries = i + 1, tries + 1
    if len(left) == 3:
        (ax, ay), (bx, by), (cx, cy) = (p[j] for j in left)
        if (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) > 1e-9:
            out.append((left[0], left[1], left[2]))
    return out


def triangles(rings: List[np.ndarray]) -> Tuple[np.ndarray, np.ndarray]:
    """(the corners, the triangles over them) of a footprint with its courtyards: they face up and cover it, no more and no less."""
    out = _ring(np.asarray(rings[0], dtype=np.float64), True)
    if len(out) < 3:
        return out, np.zeros((0, 3), dtype=np.int64)
    holes = [h for h in (_ring(np.asarray(r, dtype=np.float64), False) for r in rings[1:]) if len(h) > 2]
    if not holes:
        nxt, prv = np.roll(out, -1, axis=0) - out, out - np.roll(out, 1, axis=0)
        if (prv[:, 0] * nxt[:, 1] - prv[:, 1] * nxt[:, 0] >= 0).all():
            if len(out) == 4 or (prv[:, 0] * nxt[:, 1] - prv[:, 1] * nxt[:, 0] > 1e-9).all():
                i = np.arange(1, len(out) - 1)
                return out, np.column_stack([np.zeros_like(i), i, i + 1])
    pts = [(float(x), float(y)) for x, y in out]
    todo = [[(float(x), float(y)) for x, y in h] for h in sorted(holes, key=lambda r: -float(r[:, 0].max()))]
    for hp in todo:                                                  # a courtyard is joined to the outline by a cut, the rightmost first
        m = max(range(len(hp)), key=lambda j: hp[j][0])
        j = _bridge(pts, hp[m], todo)
        pts = pts[:j + 1] + hp[m:] + hp[:m + 1] + pts[j:]
    tri = _ears(pts)
    return np.array(pts), np.array(tri, dtype=np.int64).reshape(-1, 3)


def _bridge(p: List[Tuple[float, float]], m: Tuple[float, float], holes: List[List[Tuple[float, float]]]) -> int:
    """The nearest corner of the outline that the point `m` inside it sees: the line to it crosses no wall, and leaves it to the inside (a corner an
    earlier cut made two of is seen from one of them only)."""
    def turn(a: Tuple[float, float], b: Tuple[float, float], c: Tuple[float, float]) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    walls = [(r[i - 1], r[i]) for r in [p, *holes] for i in range(len(r))]
    order = sorted(range(len(p)), key=lambda i: math.hypot(p[i][0] - m[0], p[i][1] - m[1]))
    for i in order:
        q, was, nxt = p[i], p[i - 1], p[(i + 1) % len(p)]
        into = (turn(was, q, m) > 0 and turn(q, nxt, m) > 0) if turn(was, q, nxt) >= 0 else (turn(was, q, m) > 0 or turn(q, nxt, m) > 0)
        if into and not any(q not in w and m not in w and turn(q, m, w[0]) * turn(q, m, w[1]) <= 0 and turn(w[0], w[1], q) * turn(w[0], w[1], m) <= 0 for w in walls):
            return i
    return order[0]


# ------------------------------------------------------------------ one glTF of it all
# calm: near the ground's own colour (basemap._STOPS_*), no hue of a track, an error or a finding. What has no known height is paler still
_INK = {False: {"known": ((240, 239, 234), (196, 200, 198)), "usual": ((231, 234, 226), (211, 217, 208)), "deck": ((214, 216, 212), (190, 194, 190)), "mast": ((120, 128, 132), (120, 128, 132)),
                "tree": ((178, 198, 172), (160, 182, 156))},
        True: {"known": ((72, 80, 84), (47, 54, 58)), "usual": ((50, 59, 60), (38, 47, 47)), "deck": ((62, 70, 72), (46, 53, 55)), "mast": ((150, 158, 164), (150, 158, 164)),
               "tree": ((40, 56, 48), (32, 46, 40))}}
_LAND = {False: (224, 231, 217), True: (29, 39, 37)}                                # the ground they fade into
FADE_M, FADE = (200.0, 1200.0), 0.6                                                # from here on they fade, to this share of it there: the eye stays with the track
USUAL_M, USUAL_MAST = 4.0, {"power_tower": 30.0, "communication_tower": 35.0, "mobile_phone_tower": 30.0, "water_tower": 20.0, "pylon": 25.0, "minaret": 25.0, "chimney": 40.0, "wind_turbine": 80.0, "crane": 40.0}
TILE = 0.02                      # degrees: one mesh, one call to the graphics card
Mesh = Tuple[np.ndarray, np.ndarray, np.ndarray]           # corners (m), colours, triangles


def _usual(buildings: List[Thing]) -> np.ndarray:
    """Each building's height as drawn: its own; else the middle one of those known within 500 m (five of them at least), else one floor and a roof."""
    from scipy.spatial import cKDTree
    h = np.array([np.nan if b["h"] is None else b["h"] for b in buildings], dtype=np.float64)
    if not len(h):
        return h
    at = np.array([b["rings"][0][0] for b in buildings]) * (math.cos(math.radians(float(buildings[0]["rings"][0][0][1]))), 1.0) * M_LAT
    known, todo = np.flatnonzero(np.isfinite(h)), np.flatnonzero(~np.isfinite(h))
    out = h.copy()
    out[todo] = USUAL_M
    if len(known) >= 5 and len(todo):
        d, j = cKDTree(at[known]).query(at[todo], k=min(15, len(known)), distance_upper_bound=500.0)
        v = np.where(np.isfinite(d), np.append(h[known], np.nan)[np.minimum(j, len(known))], np.nan)
        ok = np.isfinite(v).sum(axis=1) >= 5
        out[todo[ok]] = np.nanmedian(v[ok], axis=1)
    for i in todo:                                         # a shed is no house
        r = buildings[i]["rings"][0]
        if np.prod(np.ptp(r, axis=0) * (0.84 * M_LAT, M_LAT)) < 30:
            out[i] = min(out[i], 2.5)
    return out


def _walls(rings: List[np.ndarray], low: np.ndarray, top: np.ndarray, ink: np.ndarray) -> Mesh:
    """The walls of all the rings at once, each lit by where it looks (from the north-west, as the map's hills) and darker at its foot."""
    n = np.array([len(r) for r in rings])
    a = np.concatenate(rings)
    nxt = np.arange(len(a)) + 1
    nxt[np.cumsum(n) - 1] = np.cumsum(n) - n
    b, lo, hi, c = a[nxt], np.repeat(low, n), np.repeat(top, n), np.repeat(ink, n, axis=0)
    e = b - a
    out = np.column_stack([e[:, 1], -e[:, 0]]) / np.maximum(np.hypot(*e.T), 1e-9)[:, None]
    lit = (1.0 + 0.10 * (out @ (-0.7071, 0.7071)))[:, None]
    v = np.stack([np.column_stack([a, lo]), np.column_stack([b, lo]), np.column_stack([b, hi]), np.column_stack([a, hi])], axis=1).reshape(-1, 3)
    col = np.stack([c * lit * 0.93, c * lit * 0.93, c * lit, c * lit], axis=1).reshape(-1, 3)
    k = np.arange(len(a))[:, None] * 4
    return v, col, np.concatenate([k + (0, 1, 2), k + (0, 2, 3)])


def _hip(r: np.ndarray, top: float, ink: np.ndarray) -> Mesh:
    """A small house's roof: four slopes, its ridge at the height of the house and its eaves a quarter lower."""
    if np.hypot(*(r[1] - r[0])) < np.hypot(*(r[2] - r[1])):
        r = np.roll(r, -1, axis=0)
    m, n = (r[3] + r[0]) / 2, (r[1] + r[2]) / 2
    w = np.hypot(*(r[2] - r[1])) / 2 / max(np.hypot(*(n - m)), 1e-9)
    p, q = m + (n - m) * min(w, 0.45), n - (n - m) * min(w, 0.45)
    v: List[Tuple[float, float, float]] = []
    c: List[np.ndarray] = []
    f: List[Tuple[int, int, int]] = []
    for face in ((r[0], r[1], q, p), (r[1], r[2], q), (r[2], r[3], p, q), (r[3], r[0], p)):
        e = face[1] - face[0]
        lit = 1.0 + 0.055 * float(np.dot((e[1], -e[0]), (-0.7071, 0.7071))) / max(float(np.hypot(*e)), 1e-9)
        k = len(v)
        for i, s in enumerate(face):
            v.append((s[0], s[1], top if i > 1 else top - 1))
            c.append(ink * lit)
        f += [(k, k + 1, k + 2)] + ([(k, k + 2, k + 3)] if len(face) > 3 else [])
    return np.array(v), np.array(c), np.array(f)


def _join(parts: Iterable[Mesh]) -> Mesh:
    v, c, f, n = [], [], [], 0
    for pv, pc, pf in parts:
        v.append(pv)
        c.append(pc)
        f.append(pf + n)
        n += len(pv)
    return np.concatenate(v), np.concatenate(c), np.concatenate(f)


def _frame(lat: float, lon: float) -> np.ndarray:
    """East, north, up at a place on the ellipsoid, as Cesium's eastNorthUpToFixedFrame."""
    a, e2 = 6_378_137.0, 6.69437999014e-3
    p, l = math.radians(lat), math.radians(lon)
    n = a / math.sqrt(1 - e2 * math.sin(p) ** 2)
    m = np.eye(4)
    m[:3, 0] = -math.sin(l), math.cos(l), 0
    m[:3, 1] = -math.sin(p) * math.cos(l), -math.sin(p) * math.sin(l), math.cos(p)
    m[:3, 2] = math.cos(p) * math.cos(l), math.cos(p) * math.sin(l), math.sin(p)
    m[:3, 3] = n * math.cos(p) * math.cos(l), n * math.cos(p) * math.sin(l), n * (1 - e2) * math.sin(p)
    return m


def _metres(lat0: float) -> np.ndarray:
    """Metres to a degree of longitude and latitude there, on the ellipsoid."""
    p, e2, a = math.radians(lat0), 6.69437999014e-3, 6_378_137.0
    w = 1 - e2 * math.sin(p) ** 2
    return np.array([a / math.sqrt(w) * math.cos(p), a * (1 - e2) / w ** 1.5]) * math.pi / 180


def _meshes(pick: Pick, dark: bool, ground: Callable[[Any, Any], np.ndarray]) -> Dict[Tuple[int, int], Mesh]:
    """A mesh to a tile, in metres east, north and up of the tile's middle."""
    ink = {k: np.array(v, dtype=np.float64) for k, v in _INK[dark].items()}
    things = pick.buildings + pick.bridges
    hs = np.concatenate([_usual(pick.buildings), [6.0] * len(pick.bridges)])
    if not things:
        return {}
    ends = np.cumsum([len(t["rings"][0]) for t in things])
    at = np.concatenate([t["rings"][0] for t in things])
    g = np.nan_to_num(np.asarray(ground(at[:, 1], at[:, 0]), dtype=np.float64))
    low, mid = np.minimum.reduceat(g, ends - [len(t["rings"][0]) for t in things]), np.add.reduceat(g, ends - [len(t["rings"][0]) for t in things]) / [len(t["rings"][0]) for t in things]
    tiles: Dict[Tuple[int, int], List[int]] = {}
    for i, t in enumerate(things):
        lo, la = t["rings"][0][0]
        tiles.setdefault((math.floor(lo / TILE), math.floor(la / TILE)), []).append(i)
    out = {}
    for key, mine in tiles.items():
        o = (np.array(key) + 0.5) * TILE
        k = _metres(o[1])
        rings, lows, tops, inks, roofs = [], [], [], [], []
        for i in mine:
            t, top = things[i], mid[i] + hs[i]
            bridge = i >= len(pick.buildings)
            fade = 0.0 if bridge else FADE * min(1.0, max(0.0, (pick.off[i] - FADE_M[0]) / (FADE_M[1] - FADE_M[0])))
            roof, wall = ink["deck" if bridge else "usual" if t["h"] is None else "known"] * (1 - fade) + np.array(_LAND[dark]) * fade
            v, f = triangles([(np.asarray(r) - o) * k for r in t["rings"]])
            if not len(f):
                continue
            own = [_ring((np.asarray(r) - o) * k, j == 0) for j, r in enumerate(t["rings"])]
            eave = top
            if not bridge and len(t["rings"]) == 1 and len(v) == 4 and hs[i] <= 6 and 50 < _area(v) < 260:
                eave = top - 1                             # (a small low house: a roof of four slopes, its ridge at the same height)
                roofs.append(_hip(v, top, roof))
            else:
                roofs.append((np.column_stack([v, np.full(len(v), top)]), np.tile(roof, (len(v), 1)), f))
            for r in own:
                if len(r) > 2:
                    rings.append(r)
                    lows.append(top - 1.2 if bridge else low[i] - 2)
                    tops.append(eave)
                    inks.append(wall)
        if rings:
            m = _join([_walls(rings, np.array(lows), np.array(tops), np.array(inks)), *roofs])
            m[0][:, 2] -= np.sum(m[0][:, :2] ** 2, axis=1) / 2 / EARTH_M              # (the tile is flat, the earth is not: 0.17 m at its corner)
            out[key] = m
    return out


def _area(r: np.ndarray) -> float:
    return abs(float(np.sum(r[:, 0] * np.roll(r[:, 1], -1) - np.roll(r[:, 0], -1) * r[:, 1]))) / 2


def _mast(ink: np.ndarray) -> Mesh:
    """One metre high and as wide as a tower is at its foot, thinner to its top: three sides."""
    a = np.radians([90, 210, 330])
    v, c, f = _walls([np.column_stack([np.cos(a), np.sin(a)]) * 0.045], np.zeros(1), np.ones(1), ink[None])
    v[v[:, 2] > 0.5, :2] *= 0.3
    return v, c, f


def _tree(roof: np.ndarray, wall: np.ndarray) -> Mesh:
    """One metre high: a round crown of two rings of five corners and its top, its dark side to the south-east."""
    v, c, f = [(0.0, 0.0, 1.0)], [roof], []
    for z, r in ((0.72, 0.30), (0.34, 0.36), (0.0, 0.10)):
        for i in range(5):
            b = math.radians(72 * i + (36 if z == 0.34 else 0))
            v.append((r * math.cos(b), r * math.sin(b), z))
            c.append(roof if z > 0.5 and math.cos(b - math.radians(135)) > 0 else wall * (1.0 if z > 0 else 0.9))
    f += [(0, 1 + i, 1 + (i + 1) % 5) for i in range(5)]
    for k in (1, 6):
        for i in range(5):
            a, b, d, e = k + i, k + (i + 1) % 5, k + 5 + i, k + 5 + (i + 1) % 5
            f += [(a, d, b), (b, d, e)]
    return np.array(v), np.array(c), np.array(f)


class _Glb:
    """A binary glTF as it is written."""
    def __init__(self) -> None:
        self.bin = bytearray()
        self.views: List[dict] = []
        self.accessors: List[dict] = []
        self.meshes: List[dict] = []
        self.nodes: List[dict] = []

    def put(self, a: np.ndarray, kind: int, shape: str, target: Optional[int] = None, norm: bool = False, stride: int = 0) -> int:
        self.bin += b"\0" * (-len(self.bin) % 4)
        self.views.append({"buffer": 0, "byteOffset": len(self.bin), "byteLength": a.nbytes, **({"target": target} if target else {}), **({"byteStride": stride} if stride else {})})
        self.bin += a.tobytes()
        wide = {"SCALAR": 1, "VEC3": 3}[shape]
        b = a.reshape(len(a), -1)[:, :wide]
        self.accessors.append({"bufferView": len(self.views) - 1, "componentType": kind, "count": len(a), "type": shape, **({"normalized": True} if norm else {}),
                               **({"min": b.min(0).tolist(), "max": b.max(0).tolist()} if shape == "VEC3" and not norm else {})})
        return len(self.accessors) - 1

    def mesh(self, m: Mesh) -> Tuple[int, np.ndarray, np.ndarray]:
        """(its number, where its box begins, the size of a step): corners in 16 bits over the box, colours in 8."""
        v, c, f = m
        lo, step = v.min(0), np.maximum(np.ptp(v, axis=0), 1e-3) / 65535
        pos = np.zeros((len(v), 4), dtype="<u2")
        pos[:, :3] = np.rint((v - lo) / step)
        col = np.full((len(v), 4), 255, dtype=np.uint8)
        col[:, :3] = np.clip(np.rint(255 * (np.clip(c, 0, 255) / 255) ** 2.2), 0, 255)            # (a glTF's colours are linear)
        ids = f.reshape(-1).astype("<u2" if len(v) < 65535 else "<u4")
        self.meshes.append({"primitives": [{"attributes": {"POSITION": self.put(pos, 5123, "VEC3", 34962, stride=8), "COLOR_0": self.put(col, 5121, "VEC3", 34962, True, 4)},
                                            "indices": self.put(ids, 5123 if ids.dtype == np.dtype("<u2") else 5125, "SCALAR", 34963), "material": 0}]})
        return len(self.meshes) - 1, lo, step

    def many(self, m: Mesh, at: np.ndarray, size: np.ndarray) -> None:
        """One small mesh many times: 24 bytes each."""
        n, lo, step = self.mesh(m)
        # (each stands where its own box begins: the step and the beginning go into its size and place)
        self.nodes.append({"mesh": n, "extensions": {"EXT_mesh_gpu_instancing": {"attributes": {
            "TRANSLATION": self.put((at + lo * size).astype("<f4"), 5126, "VEC3"), "SCALE": self.put((size * step).astype("<f4"), 5126, "VEC3")}}}})

    def bytes(self, extras: dict) -> bytes:
        self.bin += b"\0" * (-len(self.bin) % 4)
        used = ["KHR_mesh_quantization", "KHR_materials_unlit"] + (["EXT_mesh_gpu_instancing"] if any("extensions" in n for n in self.nodes) else [])
        doc = {"asset": {"version": "2.0", "generator": "Signal Viewer"}, "scene": 0, "scenes": [{"nodes": list(range(len(self.nodes)))}], "nodes": self.nodes, "meshes": self.meshes,
               "materials": [{"pbrMetallicRoughness": {"metallicFactor": 0}, "extensions": {"KHR_materials_unlit": {}}}], "extensionsUsed": used, "extensionsRequired": used[:1] + used[2:],
               "accessors": self.accessors, "bufferViews": self.views, "buffers": [{"byteLength": len(self.bin)}], "extras": extras}
        j = json.dumps(doc, separators=(",", ":")).encode()
        j += b" " * (-len(j) % 4)
        return struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(self.bin)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(self.bin), b"BIN\0") + bytes(self.bin)


def glb(pick: Pick, dark: bool, ground: Callable[[Any, Any], np.ndarray]) -> Tuple[bytes, dict]:
    """(a binary glTF, what is in it): its frame is east, north, up at `lat`, `lon` on the ellipsoid."""
    places = np.array([t["rings"][0][0] for t in pick.buildings + pick.masts + pick.bridges] + [tuple(p) for p in pick.tree_at]).reshape(-1, 2)
    o = (places.min(0) + places.max(0)) / 2
    here = np.linalg.inv(_frame(o[1], o[0]))
    g = _Glb()
    for key, m in _meshes(pick, dark, ground).items():
        n, lo, step = g.mesh(m)
        box = np.eye(4)
        box[:3, :3], box[:3, 3] = np.diag(step), lo
        c = (np.array(key) + 0.5) * TILE
        g.nodes.append({"mesh": n, "matrix": (here @ _frame(c[1], c[0]) @ box).T.reshape(-1).tolist()})
    k, ink = _metres(o[1]), {a: np.array(b, dtype=np.float64) for a, b in _INK[dark].items()}

    def stand(ll: np.ndarray) -> np.ndarray:
        """Places on the ground, in the frame (the earth's own curve taken off)."""
        xy = (ll - o) * k
        return np.column_stack([xy, np.nan_to_num(np.asarray(ground(ll[:, 1], ll[:, 0]), dtype=np.float64)) - np.sum(xy ** 2, axis=1) / 2 / EARTH_M])
    for known in (True, False):
        some = [m for m in pick.masts if (m["h"] is not None) == known]
        if some:
            high = np.array([m["h"] if known else USUAL_MAST.get(m["kind"], 10.0) for m in some])
            g.many(_mast(ink["mast"][0] if known else (ink["mast"][0] + ink["usual"][1]) / 2), stand(np.array([(m["lon"], m["lat"]) for m in some])), np.column_stack([high, high, high]))
    if pick.trees:
        at = stand(pick.tree_at)
        high = 5.0 + (np.abs(np.rint(at[:, 0] * 31 + at[:, 1] * 17)) % 40) / 10
        g.many(_tree(*ink["tree"]), at, np.column_stack([high, high, high]))
    known_ = sum(b["h"] is not None for b in pick.buildings)
    about = {"lat": round(float(o[1]), 7), "lon": round(float(o[0]), 7), "buildings": len(pick.buildings), "known": known_, "masts": len(pick.masts), "bridges": len(pick.bridges), "trees": pick.trees,
             "things": pick.things, "left": pick.left}
    return g.bytes(about), about


# ------------------------------------------------------------------ how near it came
def nearest(area: Area, t: np.ndarray, lat: np.ndarray, lon: np.ndarray, alt: Optional[np.ndarray], ground: Callable[[Any, Any], np.ndarray]) -> Optional[Dict[str, Any]]:
    """How near the track came to a building or a mast within NEAR_M of it; None: there is none, or no track. Every sample, and the straight
    line between two (never over a hole). What is not known is not made up:

      d, t      metres through space to the nearest one WHOSE HEIGHT IS KNOWN, and when (None: there is none, or the track has no height)
      beside    metres sideways to the nearest of all: it was never nearer than that to any of them, whatever their heights (beside_t: when)
      known     what said the height of the one in d: height, floors (3.1 m each), none
      unknown   the nearest one of no known height, when there is one: {beside, t, kind}"""
    t, la, lo = (np.asarray(v, dtype=np.float64) for v in (t, lat, lon))
    z = np.full(len(t), np.nan) if alt is None else np.asarray(alt, dtype=np.float64)
    ok = np.isfinite(la) & np.isfinite(lo)
    things = area.buildings + area.masts
    if not ok.any() or not things:
        return None
    k = np.array([math.cos(math.radians(float(la[ok].mean()))), 1.0]) * M_LAT
    o = np.array([float(lo[ok].mean()), float(la[ok].mean())])
    rings = [[(np.asarray(r) - o) * k for r in th["rings"]] for th in things]
    mid = np.array([r[0].mean(0) for r in rings])
    far = np.array([np.hypot(*(r[0] - m).T).max() for r, m in zip(rings, mid)])
    hs = np.array([np.nan if th["h"] is None else float(th["h"]) for th in things])
    ll = mid / k + o
    top = hs + np.asarray(ground(ll[:, 1], ll[:, 0]), dtype=np.float64)
    p = (np.column_stack([lo, la]) - o) * k
    i = np.flatnonzero(ok)
    j = np.where(np.append(ok[1:], False), np.arange(1, len(ok) + 1), np.arange(len(ok)))[i]        # (a sample alone is a line of no length)
    a, b = p[i], p[j]
    long_ = np.hypot(*(b - a).T)
    best: Dict[str, Tuple[float, float, int]] = {w: (NEAR_M, math.nan, -1) for w in ("all", "unknown", "space")}

    def sooner(d: float, when: float, was: Tuple[float, float, int]) -> bool:
        """Nearer; or as near, and before it: of several times over one roof the first is told."""
        return d < was[0] - 1e-6 or (was[2] >= 0 and d <= was[0] + 1e-6 and when < was[1])
    for s in range(0, len(i), 512):                                 # the nearest it can be to each: what cannot beat the best so far is not walked
        m = (a[s:s + 512] + b[s:s + 512]) / 2
        low = np.hypot(m[:, None, 0] - mid[None, :, 0], m[:, None, 1] - mid[None, :, 1]) - far[None] - long_[s:s + 512, None] / 2
        for f in np.argsort(low, axis=None):
            u, n = divmod(int(f), len(things))
            lim = max(best["all"][0], best["unknown"][0], best["space"][0])
            if low[u, n] >= lim:
                break
            blind = math.isnan(top[n])
            if low[u, n] >= max(best["all"][0], best["unknown"][0] if blind else best["space"][0]):
                continue
            u += s
            w = np.linspace(0, 1, max(1, math.ceil(long_[u] / 0.25)) + 1)
            at = a[u] + (b[u] - a[u]) * w[:, None]
            side = _beside(at, rings[n])
            tt = t[i[u]] + (t[j[u]] - t[i[u]]) * w
            e = int(np.argmin(side))
            for name in ("all", "unknown") if blind else ("all",):
                if sooner(side[e], tt[e], best[name]):
                    best[name] = (float(side[e]), float(tt[e]), n)
            if not blind:
                up = np.maximum(0.0, z[i[u]] + (z[j[u]] - z[i[u]]) * w - top[n])
                d = np.hypot(side, up)
                if np.isfinite(d).any():
                    e = int(np.nanargmin(d))
                    if sooner(d[e], tt[e], best["space"]):
                        best["space"] = (float(d[e]), float(tt[e]), n)
    if best["all"][2] < 0:
        return None
    got = best["space"] if best["space"][2] >= 0 else None
    out: Dict[str, Any] = {"d": got and got[0], "t": got[1] if got else best["all"][1], "beside": best["all"][0], "beside_t": best["all"][1],
                           "known": things[got[2]]["how"] if got else "none", "kind": things[(got or best["all"])[2]]["kind"]}
    if best["unknown"][2] >= 0:
        out["unknown"] = {"beside": best["unknown"][0], "t": best["unknown"][1], "kind": things[best["unknown"][2]]["kind"]}
    return out


def _beside(p: np.ndarray, rings: List[np.ndarray]) -> np.ndarray:
    """Metres sideways from each point to a footprint; 0 over it."""
    out = np.full(len(p), np.inf)
    for r in rings:
        a, e = r, np.roll(r, -1, axis=0) - r
        q = p[:, None] - a[None]
        w = np.clip(np.sum(q * e, axis=2) / np.maximum(np.sum(e * e, axis=1), 1e-12), 0, 1)
        out = np.minimum(out, np.sqrt(np.min(np.sum((q - w[..., None] * e) ** 2, axis=2), axis=1)))
    if len(rings[0]) > 2:
        out[_inside(p, rings)] = 0.0
    return out
