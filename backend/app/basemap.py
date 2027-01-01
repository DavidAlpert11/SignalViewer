"""
The offline basemap: map tiles drawn by the app from data that ships with it (built by
tools/make_basemap.py), so the map shows terrain, water, roads and places with no internet at all.

  * elevation: world (~11 km), Israel and surroundings (~500 m), Israel (~130 m) - hill shading and
    a colour per height
  * water: everything that is not land (Natural Earth), and lakes (incl. the Dead Sea and Kinneret)
  * rivers, main roads (Natural Earth); in Israel and around it the roads of OpenStreetMap (main
    roads in the region, down to regional roads in Israel) and runways
Place names are not drawn into the tiles: the map draws them (crisp, in the UI language) from
places(). Tiles are cached on disk; the data does not change, so the cache is kept until it does.
"""
import gzip
import io
import json
import math
import os
import threading
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "basemap_data")
DEEP_ZOOM = 18          # the drawing goes this deep, in a report (A4) and in the app (M2: a new session opens on it) - the data is no finer than
                        # at 14, but a 200 m flight's runway and roads come out as sharp lines, not a zoom-14 tile stretched 16 times
LAND_ZOOM = 20
STYLES = ("offline_topo", "offline_topo_dark", "offline_land", "offline_land_dark")      # land: app/natural.py
REGION = (27.5, 31.5, 35.5, 39.0)                 # the built-in pack (Israel and around): s, w, n, e
PACKS = "packs"                                    # more detailed areas: basemap_data/packs/<name>/ (tools/make_basemap.py --pack)
ATTRIBUTION = ("Natural Earth · Terrain Tiles (Mapzen: SRTM, GMTED2010, ETOPO1) · "
               "© OpenStreetMap contributors (ODbL)")

_lock = threading.Lock()
_grids: Optional[List[dict]] = None
_layers: Optional[Dict[str, object]] = None
_pack_boxes: List[Tuple[float, float, float, float]] = []      # where detailed (OpenStreetMap) data replaces the world's


def top_zoom(style: str) -> int:
    """The closest zoom a style is drawn at: past the data's own detail its lines stay sharp, and the landscape's fields go on."""
    return LAND_ZOOM if style.startswith("offline_land") else DEEP_ZOOM


def available() -> bool:
    return os.path.isfile(os.path.join(DATA, "dem_world.npz"))


def data_version() -> str:
    """Changes when the bundled data changes (part of the tile cache path)."""
    try:
        parts = sorted((os.path.relpath(os.path.join(d, f), DATA), os.path.getsize(os.path.join(d, f)))
                       for d, _sub, fs in os.walk(DATA) for f in fs)
    except OSError:
        return "none"
    import hashlib                                               # (hash() differs between runs)
    return hashlib.md5(repr(parts).encode()).hexdigest()[:10] if parts else "none"


# ------------------------------------------------------------------ loading
class Chunks:
    """The world's finer heights (tools/make_basemap.py write_fine), read from the disk a 5 degree square at a time: the
    whole would be 110 MB in memory, the last KEEP squares are 3. Cut like an array: cut(r0, r1, c0, c1)."""
    KEEP = 64

    def __init__(self, path: str):
        self.path = path
        with open(path, "rb") as f:
            n = int.from_bytes(f.read(4), "little")
            self.head = json.loads(f.read(n))
        self.at0, self.k = 4 + n, int(self.head["chunk"])
        self.shape = tuple(self.head["shape"])
        self.cols = -(-(self.shape[1] - 1) // self.k)
        self.mem: Dict[int, np.ndarray] = {}
        self.lock = threading.Lock()

    def _chunk(self, i: int) -> np.ndarray:
        with self.lock:
            got = self.mem.pop(i, None)
            if got is None:
                import lzma
                at, size, q, h, w = self.head["index"][i]
                with open(self.path, "rb") as f:
                    f.seek(self.at0 + at)
                    raw = np.frombuffer(lzma.decompress(f.read(size)), dtype=np.uint8)
                d = (raw[:h * w].astype(np.uint16) | (raw[h * w:].astype(np.uint16) << 8)).astype(np.int16).reshape(h, w)
                got = (np.cumsum(np.cumsum(d, axis=0, dtype=np.int32), axis=1) * q).astype(np.int16)
                while len(self.mem) >= self.KEEP:
                    self.mem.pop(next(iter(self.mem)))
            self.mem[i] = got                                      # (the last used at the end)
            return got

    def cut(self, r0: int, r1: int, c0: int, c1: int) -> np.ndarray:
        out = np.zeros((r1 - r0, c1 - c0), dtype=np.int16)
        k = self.k
        for a in range(r0 // k, min((r1 - 1) // k, (self.shape[0] - 2) // k) + 1):
            for b in range(c0 // k, min((c1 - 1) // k, self.cols - 1) + 1):
                g = self._chunk(a * self.cols + b)
                ra, rb, ca, cb = max(r0, a * k), min(r1, a * k + g.shape[0]), max(c0, b * k), min(c1, b * k + g.shape[1])
                if ra < rb and ca < cb:
                    out[ra - r0:rb - r0, ca - c0:cb - c0] = g[ra - a * k:rb - a * k, ca - b * k:cb - b * k]
        return out


def _cells(h, r0: np.ndarray, c0: np.ndarray):
    """(the part of the grid `h` that holds the cells r0 / c0, where it begins)"""
    ra, ca = int(r0.min()), int(c0.min())
    if isinstance(h, Chunks):
        return h.cut(ra, int(r0.max()) + 2, ca, int(c0.max()) + 2), ra, ca
    return h, 0, 0


def _packs() -> List[dict]:
    """The detailed areas: the built-in one (Israel and around, files at the top of the data folder)
    and every folder under packs/ with a pack.json {name, bounds: [s, w, n, e]}, dem_*.npz and
    vectors.json.gz."""
    out = [{"name": "israel", "bounds": REGION, "dems": [os.path.join(DATA, f"dem_{n}.npz") for n in ("region", "israel")],
            "vectors": os.path.join(DATA, "vectors_israel.json.gz")}]
    root = os.path.join(DATA, PACKS)
    if os.path.isdir(root):
        for name in sorted(os.listdir(root)):
            d = os.path.join(root, name)
            try:
                with open(os.path.join(d, "pack.json"), encoding="utf-8") as f:
                    meta = json.load(f)
                b = tuple(float(v) for v in meta["bounds"])
            except (OSError, ValueError, KeyError, TypeError):
                continue                                          # not a pack (or a broken one): skipped
            out.append({"name": meta.get("name", name), "bounds": b,
                        "dems": sorted(os.path.join(d, f) for f in os.listdir(d) if f.startswith("dem") and f.endswith(".npz")),
                        "vectors": os.path.join(d, "vectors.json.gz")})
    return out


def _layer(items) -> dict:
    """One layer = one coordinate array + where each feature starts + its box and attributes (an object
    per feature took ~230 MB for all layers; this takes a fraction)."""
    coords = [np.asarray(it["c"] if isinstance(it, dict) else it, dtype=np.float32).reshape(-1, 2) / np.float32(1e5) for it in items]
    lens = np.array([len(c) for c in coords], dtype=np.int64)
    off = np.concatenate([[0], np.cumsum(lens)])
    xy = np.concatenate(coords) if coords else np.zeros((0, 2), np.float32)
    box = np.array([[c[:, 0].min(), c[:, 1].min(), c[:, 0].max(), c[:, 1].max()] for c in coords]).reshape(-1, 4)
    get = lambda key, d: np.array([it.get(key, d) if isinstance(it, dict) else d for it in items], dtype=np.int16)
    return {"xy": xy, "off": off, "box": box, "k": get("k", 0), "r": get("r", 9)}


def _load():
    global _grids, _layers, _pack_boxes
    with _lock:
        if _grids is not None:
            return
        grids = []
        p = os.path.join(DATA, "dem_world.npz")
        dems = [("world", p)] if os.path.isfile(p) else []
        packs = _packs()
        for pk in packs:
            dems += [(pk["name"], f) for f in pk["dems"] if os.path.isfile(f)]
        for name, f in dems:
            z = np.load(f)
            grids.append({"name": name, "h": z["h"], "b": tuple(float(v) for v in z["bounds"]),   # int16: half the memory
                          "step": float(z["step"])})
        p = os.path.join(DATA, "dem_fine.bin")
        if os.path.isfile(p):
            c = Chunks(p)
            s_, w_, n_, e_ = c.head["bounds"]
            grids.append({"name": "world_fine", "h": c, "b": (float(s_), float(w_), float(n_), float(e_)), "step": float(c.head["step"])})
        grids.sort(key=lambda g: -g["step"])                       # coarse to fine (the finest wins where it has data)
        layers: Dict[str, object] = {}
        p = os.path.join(DATA, "vectors_world.json.gz")
        if os.path.isfile(p):
            with gzip.open(p, "rt", encoding="utf-8") as f:
                d = json.load(f)
            for k, items in d.items():
                layers["ne_" + k] = items if k in ("places", "airports") else _layer(items)
        p = os.path.join(DATA, "vectors_cover.json.gz")
        if os.path.isfile(p):
            with gzip.open(p, "rt", encoding="utf-8") as f:
                for k, items in json.load(f).items():
                    layers["ne_" + k] = _layer(items)
        # the packs' OpenStreetMap layers, together
        osm: Dict[str, list] = {}
        boxes = []
        for pk in packs:
            if not os.path.isfile(pk["vectors"]):
                continue
            boxes.append(pk["bounds"])
            with gzip.open(pk["vectors"], "rt", encoding="utf-8") as f:
                for k, items in json.load(f).items():
                    osm.setdefault(k, []).extend(items)
        for k, items in osm.items():
            layers["osm_" + k] = items if k in ("places", "airports") else _layer(items)
        _grids, _layers, _pack_boxes = grids, layers, boxes


# ------------------------------------------------------------------ geometry
def _tile_bounds(z: int, x: int, y: int) -> Tuple[float, float, float, float]:
    n = 2 ** z
    lon0, lon1 = x / n * 360 - 180, (x + 1) / n * 360 - 180
    lat0 = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1) / n))))
    lat1 = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    return lat0, lon0, lat1, lon1                                  # s, w, n, e


def _to_px(xy: np.ndarray, z: int, x: int, y: int, size: int) -> np.ndarray:
    n = 2 ** z
    lat = np.clip(xy[:, 1], -85.05, 85.05)
    px = ((xy[:, 0] + 180) / 360 * n - x) * size
    py = ((1 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2 * n - y) * size
    return np.stack([px, py], axis=1)


def _soft(v: np.ndarray, sigma: float) -> np.ndarray:
    """A Gaussian blur; a wide one as three running means - the same to the eye, at a cost that does not grow with it."""
    from scipy.ndimage import gaussian_filter, uniform_filter
    if sigma < 5:
        return gaussian_filter(v, sigma, mode="nearest")
    w = int(round(math.sqrt(4 * sigma * sigma + 1))) | 1
    for _ in range(3):
        v = uniform_filter(v, w, mode="nearest")
    return v


def _heights(z: int, x: int, y: int, size: int, pad: int = 0) -> Tuple[np.ndarray, np.ndarray]:
    """Height (m) of each pixel, and which grid gave it (0 world, 1 region, 2 Israel): the coarse grid
    everywhere, finer grids where they exist and the zoom is close enough for their detail (a much
    finer grid than the pixels would only add noise). `pad` pixels around the tile are included, so
    smoothing and shading do not leave seams between tiles."""
    n = 2 ** z
    cols = (np.arange(-pad, size + pad) + 0.5) / size
    lon = ((x + cols) / n) * 360 - 180
    lat = np.degrees(np.arctan(np.sinh(math.pi * (1 - 2 * np.clip(y + cols, 0, n) / n))))
    return _sample_grid(lat, lon, 360 / (n * size))


def _sample_grid(lat: np.ndarray, lon: np.ndarray, px_deg: float) -> Tuple[np.ndarray, np.ndarray]:
    """Heights on the grid of `lat` (rows) x `lon` (columns), `px_deg` apart: see _heights."""
    _load()
    H = np.zeros((len(lat), len(lon)), dtype=np.float32)
    G = np.zeros(H.shape, dtype=np.int8)
    filled = np.zeros(H.shape, dtype=bool)
    # finest first: a coarser grid only fills what the finer ones left (inside Israel the world and
    # region grids are not computed - nor smoothed - at all)
    for g in reversed(_grids or []):
        if filled.all():
            break
        if g["name"] != "world" and px_deg > g["step"] * 3:
            continue
        s, w, nn, e = g["b"]
        ci = (lon - w) / g["step"]
        ri = (nn - lat) / g["step"]
        inx = (ci >= 0) & (ci <= g["h"].shape[1] - 1)
        iny = (ri >= 0) & (ri <= g["h"].shape[0] - 1)
        if not inx.any() or not iny.any():
            continue
        c0 = np.clip(np.floor(ci).astype(int), 0, g["h"].shape[1] - 2)
        r0 = np.clip(np.floor(ri).astype(int), 0, g["h"].shape[0] - 2)
        fc, fr = np.clip(ci - c0, 0, 1)[None, :], np.clip(ri - r0, 0, 1)[:, None]
        h, r_, c_ = _cells(g["h"], r0, c0)
        r0, c0 = r0 - r_, c0 - c_
        a, b = h[np.ix_(r0, c0)].astype(np.float32), h[np.ix_(r0, c0 + 1)].astype(np.float32)
        c, d = h[np.ix_(r0 + 1, c0)].astype(np.float32), h[np.ix_(r0 + 1, c0 + 1)].astype(np.float32)
        v = a * (1 - fc) * (1 - fr) + b * fc * (1 - fr) + c * (1 - fc) * fr + d * fc * fr
        m = iny[:, None] & inx[None, :] & ~filled
        if not m.any():
            continue
        # smoothing in proportion to the magnification: a bilinear surface shaded shows its grid cells
        mag = g["step"] / px_deg
        if mag > 2.5:
            v = _soft(v, min(24.0, mag * 0.45))
        H[m] = v[m]
        G[m] = 0 if g["name"].startswith("world") else 1
        filled |= m
    return H, G


# Below-sea-level LAND: the Jordan rift (the Dead Sea and the Kinneret themselves come from the lakes)
_RIFT = (29.6, 35.15, 33.2, 35.85)                               # s, w, n, e


# ------------------------------------------------------------------ colours
# M5 (the redesign, plan §5.4): a quiet map under the data - the land a step off the app's surfaces (index.css
# tokens: dark --bg #0e131a / --panel #141b24, light --bg #eef1f5 / --panel #fbfcfd), the relief in low
# contrast, water a cool tint of the same, roads muted in their order (main ones warm). The tracks and objects,
# drawn by the map on top, carry the colour. LOOK is in the tile cache's path: a new look draws new tiles.
LOOK = "m6"
LOOK_LAND = "t5"                                    # the landscape's own (app/natural.py)
_STOPS_LIGHT = [(-500, (214, 224, 210)), (0, (222, 230, 216)), (200, (230, 234, 220)), (500, (236, 233, 218)),
                (900, (232, 224, 206)), (1400, (224, 212, 194)), (2000, (214, 204, 192)), (3000, (206, 202, 198)),
                (4500, (236, 236, 236)), (6500, (250, 250, 250))]
_STOPS_DARK = [(-500, (24, 33, 32)), (0, (27, 37, 35)), (300, (34, 42, 38)), (800, (42, 46, 41)),
               (1500, (50, 50, 46)), (2500, (60, 60, 62)), (4500, (88, 90, 96)), (6500, (118, 122, 128))]
_WATER = {False: (192, 212, 230), True: (17, 30, 43)}
# The background never beats the data: a line has no hue a track, an error or a finding may have, and is near the ground's own brightness. A highway is
# told by being a little wider (_ROAD_WIDE), not by a colour.
_ROADS = {   # class: (fill, casing) - 1 motorway / trunk, 2 primary, 3 secondary / tertiary, 4 the rest
    False: {1: ((246, 246, 241), (196, 200, 194)), 2: ((245, 245, 240), (202, 206, 200)), 3: ((241, 243, 237), None), 4: ((239, 241, 235), None)},
    True: {1: ((66, 74, 74), (20, 27, 27)), 2: ((60, 68, 68), (20, 27, 27)), 3: ((54, 62, 62), None), 4: ((50, 58, 58), None)},
}
_ROAD_WIDE = {1: 2.6, 2: 2.0, 3: 1.5, 4: 1.2}        # of 256 pixels to a tile, from zoom 13 on: from near it stays a line
_RUNWAY = {False: (190, 195, 192), True: (64, 72, 73)}


def _tint(H: np.ndarray, stops) -> np.ndarray:
    xs = np.array([s[0] for s in stops], dtype=np.float32)
    out = np.empty(H.shape + (3,), dtype=np.float32)
    for k in range(3):
        out[..., k] = np.interp(H, xs, np.array([s[1][k] for s in stops], dtype=np.float32))
    return out


def _shade(H: np.ndarray, z: int, lat_mid: float, size: int) -> np.ndarray:
    """Lambert hill shading, light from the north-west; exaggerated when zoomed out."""
    m_per_px = 40075016.7 * math.cos(math.radians(lat_mid)) / (2 ** z * size)
    exag = max(1.0, 2 ** ((11 - z) * 0.45))
    gy, gx = np.gradient(H * exag, m_per_px)
    slope = np.arctan(np.hypot(gx, gy))
    aspect = np.arctan2(-gx, gy)
    az, alt = math.radians(315), math.radians(45)
    s = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)
    return np.clip(s, 0, 1)


# ------------------------------------------------------------------ drawing
def _visible(name, b, pad, keep=None):
    """[(coordinates, class, rank)] of the features of a layer whose box meets the tile (+ pad);
    keep(class, rank) -> bool arrays can drop some."""
    L = (_layers or {}).get(name)
    if not L or not len(L["box"]):
        return []
    s, w, n, e = b
    bx = L["box"]
    m = (bx[:, 0] <= e + pad) & (bx[:, 2] >= w - pad) & (bx[:, 1] <= n + pad) & (bx[:, 3] >= s - pad)
    if keep is not None:
        m &= keep(L["k"], L["r"], bx)
    off, xy = L["off"], L["xy"]
    return [(xy[off[i]:off[i + 1]].astype(np.float64), int(L["k"][i]), int(L["r"][i])) for i in np.flatnonzero(m)]


_ROADS_LAND = {1: (88, 87, 87), 2: (96, 95, 93), 3: (108, 105, 100), 4: (120, 116, 108)}      # on the landscape: asphalt


def _streets(b, z: int, x: int, y: int, S: int, P: int) -> Optional[np.ndarray]:
    """How built up each pixel is, 0..1, from how dense the small roads are round it (None: no detailed roads here)."""
    from PIL import Image, ImageDraw
    from scipy.ndimage import gaussian_filter
    m_px = 40075016.7 * math.cos(math.radians((b[0] + b[2]) / 2)) / (2 ** z * S)
    if m_px > 80:
        return None
    f = max(1, int(round(16 / m_px)))                    # on a grid of about 16 m, 700 m round the tile: the same at every zoom
    more = int(math.ceil(700 / (m_px * f)))
    n = (S + 2 * P) // f + 1 + 2 * more
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    for xy, kind, _r in _visible("osm_roads", b, (P + more * f) * m_px / 90000.0):
        if kind >= 3:
            d.line([tuple(v) for v in (_to_px(xy, z, x, y, S) + P) / f + more], fill=255, width=1)
    a = gaussian_filter(np.asarray(im, dtype=np.float32) / 255 * (f * m_px / 16), 210 / (f * m_px))
    if a.max() < 0.02:
        return None
    from scipy.ndimage import map_coordinates
    c = (np.arange(S + 2 * P) + 0.5) / f + more - 0.5
    return np.clip((map_coordinates(a, np.meshgrid(c, c, indexing="ij"), order=1, mode="nearest") - 0.045) / 0.05, 0, 1).astype(np.float32)


_cover: Dict[str, np.ndarray] = {}


def cover_at(lat: np.ndarray, lon: np.ndarray, px: float, X: np.ndarray, Y: np.ndarray) -> Dict[str, np.ndarray]:
    """What covers the land (trees, dry, ice, red: 0..1) and how rough it is (metres between the heights round it), at each pixel of
    the grid: the data has a value every 5 km - its cells are bent by noise, so no cell's edge is seen."""
    from app.natural import rough
    with _lock:
        if not _cover:
            from PIL import Image
            for name, keys in (("cover", ("trees", "dry", "ice")), ("cover_red", ("red",))):
                p = os.path.join(DATA, name + ".webp")
                if os.path.isfile(p):
                    im = np.asarray(Image.open(p).convert("RGB"))
                    _cover.update({k: im[..., i].copy() for i, k in enumerate(keys)})
            w = next((g for g in (_grids or []) if g["name"] == "world"), None)
            if w is not None:                                      # from the coarse grid: the highest less the lowest of 3 x 3
                from scipy.ndimage import maximum_filter, minimum_filter
                h = np.maximum(w["h"], 0)
                _cover["rough"] = np.clip((maximum_filter(h, 3) - minimum_filter(h, 3)) // 12, 0, 255).astype(np.uint8)
    LA, LO = np.broadcast_to(lat[:, None], X.shape), np.broadcast_to(lon[None, :], X.shape)
    if px < 1500:
        bend = 0.045
        LA = LA + bend * (rough(X, Y, 7000, 401, px, 4) - 0.5) * 2
        LO = LO + bend * (rough(X, Y, 7000, 411, px, 4) - 0.5) * 2 / max(0.2, math.cos(math.radians(float(lat.mean()))))
    out = {}
    for k, v in _cover.items():
        top = 85.0 if k == "rough" else 90.0                       # (one is values at points from 85 N, the others cells from 90)
        rows, cols = v.shape
        r = (top - LA) / 0.1 if k == "rough" else (90 - LA) / 180 * rows - 0.5
        c = (LO + 180) / 0.1 if k == "rough" else (LO + 180) / 360 * cols - 0.5
        r = np.clip(r, 0, rows - 1.001)
        r0, c0 = np.floor(r).astype(int), np.floor(c).astype(int)
        fr, fc = (r - r0).astype(np.float32), (c - c0).astype(np.float32)
        a, b = c0 % cols, (c0 + 1) % cols
        got = ((v[r0, a] * (1 - fc) + v[r0, b] * fc) * (1 - fr) + (v[r0 + 1, a] * (1 - fc) + v[r0 + 1, b] * fc) * fr)
        out[k] = (got * 12 if k == "rough" else got / 255).astype(np.float32)
    return out


def _filled(name: str, b, z: int, x: int, y: int, n: int, off: int, keep=None) -> np.ndarray:
    """A layer's polygons filled, 0 / 1, on n x n pixels (the tile's own begin `off` pixels in)."""
    from PIL import Image, ImageDraw
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    for xy, _k, rank in _visible(name, b, (b[3] - b[1]) * 0.25):
        if keep is None or keep(rank):
            p = _to_px(xy, z, x, y, n - 2 * off) + off
            if len(p) >= 3:
                d.polygon([tuple(v) for v in p], fill=1)
    return np.asarray(im, dtype=bool)


def _winding(xy: np.ndarray) -> np.ndarray:
    """A river between its known points (some 500 m apart, joined by straight lines): bent from side to side, the same every time."""
    p = xy
    for _ in range(3):
        a, b = p[:-1], p[1:]
        h = np.modf(np.abs(np.sin(a[:, 0] * 127.1 + a[:, 1] * 311.7 + b[:, 0] * 74.7) * 43758.5453))[0] - 0.5
        d = b - a
        mid = (a + b) / 2 + np.stack([-d[:, 1], d[:, 0]], axis=1) * h[:, None] * 0.36
        out = np.empty((len(p) + len(mid), 2))
        out[0::2], out[1::2] = p, mid
        p = out
    for _ in range(2):                                             # no river has corners
        a, b = p[:-1], p[1:]
        out = np.empty((2 * len(a) + 2, 2))
        out[0], out[-1], out[1:-1:2], out[2:-1:2] = p[0], p[-1], a * 0.75 + b * 0.25, a * 0.25 + b * 0.75
        p = out
    return p


# the widths things have on the ground (m): roads by class, a runway; rivers by their rank
_WIDE = {1: 26.0, 2: 14.0, 3: 9.0, 4: 6.0}


def _seen(p: List[tuple], n: int, wide: float) -> List[List[tuple]]:
    """The parts of a line that are in a picture of n x n pixels, or beside it: a river of a whole country took a second to draw."""
    if len(p) < 2:
        return []
    a = np.array(p)
    lo, hi = np.minimum(a[:-1], a[1:]), np.maximum(a[:-1], a[1:])
    i = np.flatnonzero(((hi >= -2 * wide - 4) & (lo <= n + 2 * wide + 4)).all(axis=1))
    return [p[j[0]:j[-1] + 2] for j in np.split(i, np.flatnonzero(np.diff(i) > 1) + 1)] if len(i) else []


def river_wide(rank: int) -> float:
    """A river's width on the ground as it is drawn, metres."""
    return max(28.0, 420.0 / max(1, rank) ** 0.9)


@dataclass
class LandFacts:
    """What the data has of a tile (and `P` pixels round it), before anything is drawn: app/scenery.py stands its things on the same."""
    b: Tuple[float, float, float, float]
    lat: np.ndarray
    lon: np.ndarray
    m: float                          # metres on the ground to a pixel
    H: np.ndarray
    known: np.ndarray                 # 1 where the heights are fine
    whole: np.ndarray                 # land (False: the sea or a lake)
    dry_land: np.ndarray              # land or a lake
    lake: np.ndarray
    to_sea: Optional[np.ndarray]      # metres from the water; None: there is none
    town: Optional[np.ndarray]
    outline: Optional[np.ndarray]     # inside a known outline of a town; None: none here
    cover: Dict[str, np.ndarray]
    stream: Optional[np.ndarray]      # how much of a pixel is a river, 0..1


def land_facts(z: int, x: int, y: int, S: int, P: int) -> LandFacts:
    from PIL import Image, ImageDraw
    from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
    from app import natural
    _load()
    n2 = 2 ** z
    b = _tile_bounds(z, x, y)
    cols = (np.arange(-P, S + P) + 0.5) / S
    lon, lat = (x + cols) / n2 * 360 - 180, np.degrees(np.arctan(np.sinh(math.pi * (1 - 2 * np.clip(y + cols, 0, n2) / n2))))
    px = natural.EARTH / (n2 * S)
    m = px * max(0.05, math.cos(math.radians((b[0] + b[2]) / 2)))
    # what changes over kilometres is worked out every 8th pixel and drawn out between: the same nodes in the next tile
    F = 8
    full = S + 2 * P
    c8 = (np.arange(-P, S + P + F, F) + 0.5) / S
    lon8, lat8 = (x + c8) / n2 * 360 - 180, np.degrees(np.arctan(np.sinh(math.pi * (1 - 2 * np.clip(y + c8, 0, n2) / n2))))
    H, G = _heights(z, x, y, S, P)
    known = (G > 0).astype(np.float32)
    if not known.all() and m < 1500 and elevation_files():                           # the person's own heights (SRTM): real relief under made-up colour
        LA, LO = np.meshgrid(lat, lon, indexing="ij")
        q = G == 0
        v = np.full(H.shape, np.nan, dtype=np.float32)
        v[q] = _hgt_heights(LA[q], LO[q])
        if np.isfinite(v).any():
            H, known = np.where(np.isfinite(v), v, H), np.maximum(known, np.isfinite(v))
    # the water: lakes, and the sea by the coast's outline (where the heights are fine, by them - as render_tile)
    lake = _filled("ne_lakes", b, z, x, y, S + 2 * P, P, lambda r: r <= z + 3)
    dry_land = _land_of(H, G, lat, lon, lake, lambda: _filled("ne_land", b, z, x, y, S + 2 * P, P))
    whole = dry_land & ~lake
    if m < 700 and not whole.all() and whole.any():
        # the outline is known to some 400 m and drawn with straight lines: between its points the shore bends as shores do
        bend = min(170.0, P * m * 0.4)
        gx_, gy_ = np.meshgrid((x + cols) / n2 * natural.EARTH, (y + cols) / n2 * natural.EARTH)
        away = (distance_transform_edt(whole) - distance_transform_edt(~whole)).astype(np.float32) * m
        by_line = G == 0                                           # (not a shore known by its heights - but a lake's is a line everywhere)
        if lake.any() and not by_line.all():
            by_line = by_line | (distance_transform_edt(~lake) * m < 1.5 * bend)
        whole = away + (natural.rough(gx_, gy_, 900, 501, px, 6) - 0.5) * 2.6 * bend * by_line > 0
        dry_land, lake = np.where(lake & ~whole, dry_land, whole), lake & ~whole
    to_sea = distance_transform_edt(whole) * m if not whole.all() else None
    town, outline = _streets(b, z, x, y, S, P), None
    if m < 2500:
        polys = _filled("ne_towns", b, z, x, y, S + 2 * P, P)
        if polys.any():
            outline = polys
            soft = _soft(polys.astype(np.float32), min(18.0, 250.0 / m))
            town = soft if town is None else np.maximum(town, soft * (G == 0))
    X8, Y8 = np.meshgrid((x + c8) / n2 * natural.EARTH, (y + c8) / n2 * natural.EARTH)
    cover = {k: natural.grow(v, F, full) for k, v in cover_at(lat8, lon8, px, X8, Y8).items()}
    ice = _filled("ne_glaciers", b, z, x, y, S + 2 * P, P)
    if ice.any():
        soft = gaussian_filter(ice.astype(np.float32), min(12.0, 200.0 / m))
        gx_, gy_ = np.meshgrid((x + cols) / n2 * natural.EARTH, (y + cols) / n2 * natural.EARTH)
        r_, c_ = np.indices(H.shape, dtype=np.float32)                # an outline of few points: its straight edges are bent
        far = 2 * min(22.0, 450.0 / m)
        cover["ice"] = np.maximum(cover.get("ice", np.zeros(H.shape, np.float32)), map_coordinates(soft, (
            r_ + (natural.rough(gx_, gy_, 1300, 511, px, 6) - 0.5) * far, c_ + (natural.rough(gx_, gy_, 1300, 521, px, 6) - 0.5) * far), order=1, mode="nearest"))
    pad, big = (b[3] - b[1]) * 0.2, 2 * full
    streams = Image.new("L", (big, big), 0)                        # the rivers: water, where there is land for them to run in
    r = ImageDraw.Draw(streams)
    for xy, _k, rank in _visible("ne_rivers", b, pad, lambda kk, rr, bx: rr <= z + 1):
        p = [tuple(v) for v in _to_px(_winding(xy) if m < 400 else xy, z, x, y, S * 2) + 2 * P]
        w = 2 * river_wide(rank) / m
        for q in _seen(p, big, w):
            r.line(q, fill=int(255 * min(1.0, 0.25 + 0.75 * w / 2.2)), width=max(1, int(round(w))), joint="curve")
    stream = np.asarray(streams.resize((full, full), Image.Resampling.BOX), dtype=np.float32) / 255 * whole if streams.getbbox() else None
    return LandFacts(b, lat, lon, m, H, known, whole, dry_land, lake, to_sea, town, outline, cover, stream)


def render_land(z: int, x: int, y: int, dark: bool, size: int, east: bool = False) -> bytes:
    """A tile of the landscape (app/natural.py) at `size` pixels: the ground, the water by its depth, and what the data really has on
    it - towns, rivers and roads - at the width they have on the ground."""
    from PIL import Image, ImageDraw
    from scipy.ndimage import distance_transform_edt, gaussian_filter
    from app import natural
    S, P = size, 56 if z < 19 else 120                                  # P: round the tile, so that nothing shows where two meet
    f = land_facts(z, x, y, S, P)
    b, m, H, known, whole, dry_land, lake, to_sea, town, cover, stream = f.b, f.m, f.H, f.known, f.whole, f.dry_land, f.lake, f.to_sea, f.town, f.cover, f.stream
    full = S + 2 * P
    # lines on a layer of their own, at twice the size: smooth, and as faint as a pixel's share of them
    big = 2 * full                                                 # (with the margin: a road beside the tile keeps its roofs off too)
    layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    tone = (lambda c: tuple(int(v * q) for v, q in zip(c, (.34, .42, .55)))) if dark else (lambda c: c)

    def lines(items, colour, wide, edge=None):
        w = max(2 * wide / m, 2.6 if edge and m < 60 else 0)         # (a real road is seen among made-up roofs)
        a = int(255 * min(1.0, 0.25 + 0.75 * w / 2.2))
        for xy, *_r in items:
            p = [tuple(v) for v in _to_px(xy, z, x, y, S * 2) + 2 * P]
            if len(p) > 1:
                if edge and m < 60:
                    d.line(p, fill=tone(edge) + (a,), width=int(round(max(w * 1.35, w + 2.4))), joint="curve")
                d.line(p, fill=tone(colour) + (a,), width=max(1, int(round(w))), joint="curve")
    pad = (b[3] - b[1]) * 0.2

    def outside(kk, rr, bx):
        cx, cy = (bx[:, 0] + bx[:, 2]) / 2, (bx[:, 1] + bx[:, 3]) / 2
        out = np.ones(len(bx), dtype=bool)
        for s_, w_, n_, e_ in _pack_boxes:
            out &= ~((w_ <= cx) & (cx <= e_) & (s_ <= cy) & (cy <= n_))
        return out
    roads = _visible("osm_roads", b, pad) + _visible("ne_roads", b, pad, outside)
    for cls in (4, 3, 2, 1):
        if z >= {1: 7, 2: 9, 3: 11, 4: 12}[cls]:
            # (at night a road is the lighter of the two: dark on dark it was lost)
            lines([it for it in roads if it[1] == cls], _ROADS_LAND[cls] if not dark else (212, 204, 186), _WIDE[cls], ((182, 174, 154) if not dark else (70, 70, 70)) if cls < 4 else None)
    if z >= 11:
        lines(_visible("osm_runways", b, pad), (96, 98, 102), 45.0)
    line_px = layer.resize((full, full), Image.Resampling.BOX) if layer.getbbox() else None
    clear = None
    if m < 9 and (line_px is not None or stream is not None):
        way = np.zeros((full, full), np.float32) if line_px is None else np.asarray(line_px)[..., 3].astype(np.float32) / 255
        clear = np.clip(gaussian_filter(way if stream is None else np.maximum(way, stream), min(12.0, 1.5 / m)) * 3, 0, 1)
    rgb = natural.land(H, z, x, y, S, P, dark, town, cover, None if to_sea is None else np.where(dry_land, to_sea, 0), east, known, clear)[P:-P, P:-P]
    cut = (slice(P, P + S), slice(P, P + S))
    if to_sea is not None:
        shore = distance_transform_edt(~whole)[cut] * m if whole.any() else np.full((S, S), 1e5)
        seas = (~lake)[cut].astype(np.float32)
        wet = natural.water(shore, z, x, y, S, dark, -H[cut], seas, P * m)
        w = gaussian_filter(whole.astype(np.float32), 0.7)[cut][..., None]
        rgb = rgb * w + wet * (1 - w)
    if stream is not None:
        w = stream[cut][..., None]
        rgb = rgb * (1 - w) + np.array(tone((58, 98, 114)), dtype=np.float32) * w
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")
    if line_px is not None:
        img = Image.alpha_composite(img.convert("RGBA"), line_px.crop((P, P, P + S, P + S))).convert("RGB")
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=84)
    return buf.getvalue()


def _land_of(H: np.ndarray, G: np.ndarray, lat: np.ndarray, lon: np.ndarray, lake: np.ndarray, outline) -> np.ndarray:
    """Where the land is: by the coast's outline (~1 km), and where the heights are fine (Israel and around) by them (~130 m) - the
    sea is below 0 m there, except in the Jordan rift, and is not a speck."""
    land = outline() if not (G > 0).all() else np.ones(H.shape, dtype=bool)
    if (G > 0).any():
        from scipy.ndimage import binary_opening
        rift = ((lat >= _RIFT[0]) & (lat <= _RIFT[2]))[:, None] & ((lon >= _RIFT[1]) & (lon <= _RIFT[3]))[None, :]
        sea = binary_opening((H < -1.5) & ~rift, iterations=3)
        sea[:4], sea[-4:], sea[:, :4], sea[:, -4:] = sea[4], sea[-5], sea[:, 4:5], sea[:, -5:-4]      # the opening eats a rim
        land = np.where(G > 0, ~sea & ~lake, land)
    return land


def render_tile(style: str, z: int, x: int, y: int, deep: bool = False, size: int = 256, east: bool = False) -> Optional[bytes]:
    """`size`: 256 pixels, or 512 (the app's map: as sharp from near as the screen is); `east`: the landscape lit from the east."""
    if style not in STYLES or not (0 <= z <= (DEEP_ZOOM if deep else top_zoom(style))) or not (0 <= x < 2 ** z) or not (0 <= y < 2 ** z):
        return None
    if not available():
        return None
    from PIL import Image, ImageDraw
    _load()
    dark = style.endswith("dark")
    if style.startswith("offline_land"):
        return render_land(z, x, y, dark, size, east)
    S = 512                                                       # drawn at 2x, then scaled down (smooth lines)
    P = 48                                                        # margin around the tile (no seams)
    b = _tile_bounds(z, x, y)
    lat_mid = (b[0] + b[2]) / 2
    Hp, Gp = _heights(z, x, y, S, P)
    sh = _shade(Hp, z, lat_mid, S)[P:-P, P:-P]
    H, G = Hp[P:-P, P:-P], Gp[P:-P, P:-P]
    rgb = _tint(H, _STOPS_DARK if dark else _STOPS_LIGHT)
    rgb *= (0.72 + 0.36 * sh)[..., None] if not dark else (0.7 + 0.42 * sh)[..., None]       # M5: relief, quieter
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")

    water = _WATER[dark]
    pad = (b[3] - b[1]) * 0.05
    # land: everything else is water
    # (its outline is a continent's, a third of a tile's time: not drawn where the detailed grid says every pixel)
    lake = _filled("ne_lakes", b, z, x, y, S, 0, lambda r: r <= z + 3)
    n2 = 2 ** z
    cols = (np.arange(S) + 0.5) / S
    lon, lat = ((x + cols) / n2) * 360 - 180, np.degrees(np.arctan(np.sinh(math.pi * (1 - 2 * (y + cols) / n2))))
    land = _land_of(H, G, lat, lon, lake, lambda: _filled("ne_land", b, z, x, y, S, 0)) & ~lake
    mask = Image.fromarray((land * 255).astype(np.uint8), "L")
    sea_img = Image.new("RGB", (S, S), water)
    img = Image.composite(img, sea_img, mask)
    d = ImageDraw.Draw(img)
    k = S / 256

    def lines(items, colour, width, casing=None):
        for xy, *_r in items:
            p = [tuple(v) for v in _to_px(xy, z, x, y, S)]   # (xy, class, rank)
            if len(p) < 2:
                continue
            if casing:
                d.line(p, fill=casing, width=int(round(width + 2 * k)), joint="curve")
            d.line(p, fill=colour, width=max(1, int(round(width))), joint="curve")

    rivers = _visible("ne_rivers", b, pad, lambda kk, rr, bx: rr <= z + 2)
    lines(rivers, water, (1.0 if z < 8 else 1.6) * k)
    # Natural Earth roads only outside the detailed areas (inside them OpenStreetMap's are drawn)
    def outside(kk, rr, bx):
        cx, cy = (bx[:, 0] + bx[:, 2]) / 2, (bx[:, 1] + bx[:, 3]) / 2
        out = np.ones(len(bx), dtype=bool)
        for s_, w_, n_, e_ in _pack_boxes:
            out &= ~((w_ <= cx) & (cx <= e_) & (s_ <= cy) & (cy <= n_))
        return out
    ne_roads = _visible("ne_roads", b, pad, outside)
    osm_roads = _visible("osm_roads", b, pad)
    pal = _ROADS[dark]
    min_zoom = {1: 5, 2: 7, 3: 10, 4: 11}
    for cls in (4, 3, 2, 1):                                     # main roads on top
        if z < min_zoom[cls]:
            continue
        w = k * _ROAD_WIDE[cls] * min(1.0, 0.6 + max(0, z - 9) * 0.1)
        cas = pal[cls][1] if z >= 9 else None
        lines([it for it in osm_roads if it[1] == cls], pal[cls][0], w, cas)
        if cls <= 2:
            lines([it for it in ne_roads if it[1] == cls], pal[cls][0], w, cas)
    if z >= 10:
        lines(_visible("osm_runways", b, pad), _RUNWAY[dark], k * min(4.0, 2 + (z - 10) * 0.5))

    if size != S:
        img = img.resize((size, size), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=88, optimize=True)
    return buf.getvalue()


def places() -> dict:
    """Names for the map to draw: cities and towns of the world (Natural Earth, with Hebrew names),
    and in Israel and around it those of OpenStreetMap (down to villages in Israel), plus airports.
    Each: x lon, y lat, n English name, h Hebrew name, r rank (1 = most important), a = airport."""
    _load()
    L: Dict = _layers or {}            # (places / airports stay lists of small dicts)
    inside = lambda p: any(b[0] <= p["y"] <= b[2] and b[1] <= p["x"] <= b[3] for b in _pack_boxes)
    out = []
    for p in L.get("ne_places", []):
        if not inside(p):
            out.append({"x": p["x"], "y": p["y"], "n": p["n"], "h": p.get("h", ""), "r": min(9, p.get("r", 9))})
    for p in L.get("osm_places", []):
        k = p.get("k", 3)
        pop = p.get("p", 0)
        r = 2 if k == 1 and pop > 300000 else 3 if k == 1 else 5 if k == 2 else 8
        out.append({"x": p["x"], "y": p["y"], "n": p["n"], "h": p.get("h", ""), "r": r})
    for a in L.get("ne_airports", []):
        if not inside(a):
            out.append({"x": a["x"], "y": a["y"], "n": a["n"], "h": "", "r": 7, "a": 1})
    for a in L.get("osm_airports", []):
        if a.get("n"):
            out.append({"x": a["x"], "y": a["y"], "n": a["n"], "h": a.get("h", ""), "r": 6 if a.get("c") else 9, "a": 1})
    return {"places": out, "attribution": ATTRIBUTION}


# ------------------------------------------------------------------ 3D terrain / ground heights
TERRAIN_SIZE = 65


def _sea_level(H: np.ndarray, lat, lon) -> np.ndarray:
    """The sea at 0 m (the data keeps depths floored at -500): below 0 only in the Jordan rift,
    where the land and the lakes (Dead Sea, Kinneret) really are below sea level."""
    lat = np.asarray(lat, dtype=np.float64)
    lon = np.asarray(lon, dtype=np.float64)
    if lat.ndim == 1 and lon.ndim == 1 and H.ndim == 2:
        rift = ((lat >= _RIFT[0]) & (lat <= _RIFT[2]))[:, None] & ((lon >= _RIFT[1]) & (lon <= _RIFT[3]))[None, :]
    else:
        rift = (lat >= _RIFT[0]) & (lat <= _RIFT[2]) & (lon >= _RIFT[1]) & (lon <= _RIFT[3])
    return np.where((H < 0) & ~rift, 0, H)


def terrain_tile(z: int, x: int, y: int, fetch: bool = True) -> Optional[bytes]:
    """Heights for the 3D view: a 65 x 65 grid (north to south, west to east, edges included) for
    tile (x, y) of level z in the geographic tiling scheme (2 x 1 tiles at level 0), float32."""
    # (any level up to 30, tiles of centimetres: beyond the grids' detail it is interpolated - the 3D view must get an
    # answer for every tile it asks for, "no data" makes it ask again)
    if not available() or not (0 <= z <= 30) or not (0 <= x < 2 ** (z + 1)) or not (0 <= y < 2 ** z):
        return None
    d = 180 / 2 ** z
    w, n = -180 + x * d, 90 - y * d
    # with a margin: from near the known heights are smoothed between, and a tile smoothed by itself alone ended a metre off the
    # next - the sky was seen through the crack
    st, m = d / (TERRAIN_SIZE - 1), 72 if d / (TERRAIN_SIZE - 1) < 0.02 else 0
    k = np.arange(-m, TERRAIN_SIZE + m)
    H, G = _sample_grid(np.clip(n - k * st, -85, 85), w + k * st, st)
    cut = slice(m, m + TERRAIN_SIZE)
    H, G = H[cut, cut], G[cut, cut]
    lon, lat = (w + k * st)[cut], np.clip(n - k * st, -85, 85)[cut]
    step_m = d / (TERRAIN_SIZE - 1) * 111_320
    if step_m < 5_000 and (G == 0).any():                # P5: where only the world grid had it, finer sources
        LA, LO = np.meshgrid(lat, lon, indexing="ij")
        m = G == 0
        v = _extra_heights(LA[m].astype(np.float64), LO[m].astype(np.float64), step_m, fetch)
        H[m] = np.where(np.isfinite(v), v, H[m])
    return _sea_level(H, lat, lon).astype(np.float32).tobytes()


def ground_at(lat: np.ndarray, lon: np.ndarray, step_m: Optional[float] = None, fetch: bool = True) -> np.ndarray:
    """Ground height (m above sea level) under each point: a bundled fine grid, else the user's elevation
    files or terrarium tiles (P5; `step_m`: the spacing wanted - a coarse grid asks coarser tiles), else the
    bundled world grid. How far apart the heights behind each answer are: ground_and_step."""
    return ground_and_step(lat, lon, step_m, fetch)[0]


COARSE_M = 1_000.0                   # heights further apart than this cannot show a hill under a track: whatever rests on them says so


def ground_and_step(lat: np.ndarray, lon: np.ndarray, step_m: Optional[float] = None, fetch: bool = True) -> Tuple[np.ndarray, np.ndarray]:
    """ground_at, and for each point the spacing (m) of the heights it was read from - the source's own, not of the grid asked for."""
    lat = np.asarray(lat, dtype=np.float64)
    lon = np.asarray(lon, dtype=np.float64)
    out, step = np.full(len(lat), np.nan, dtype=np.float32), np.full(len(lat), np.nan, dtype=np.float32)
    if not available():
        return out, step
    _load()
    for g in reversed(_grids or []):
        if g["name"].startswith("world"):                          # (a person's own files before either of the world's grids)
            todo = np.isnan(out)
            if todo.any():
                out[todo], step[todo] = _extra_and_step(lat[todo], lon[todo], step_m, fetch)
        s, w, n, e = g["b"]
        todo = np.isnan(out) & np.isfinite(lat) & np.isfinite(lon) & (lat >= s) & (lat <= n) & (lon >= w) & (lon <= e)
        if not todo.any():
            continue
        ci = (lon[todo] - w) / g["step"]
        ri = (n - lat[todo]) / g["step"]
        h = g["h"]
        c0 = np.clip(np.floor(ci).astype(int), 0, h.shape[1] - 2)
        r0 = np.clip(np.floor(ri).astype(int), 0, h.shape[0] - 2)
        h, r_, c_ = _cells(h, r0, c0)
        r0, c0 = r0 - r_, c0 - c_
        fc, fr = np.clip(ci - c0 - c_, 0, 1), np.clip(ri - r0 - r_, 0, 1)
        v = (h[r0, c0] * (1 - fc) * (1 - fr) + h[r0, c0 + 1] * fc * (1 - fr)
             + h[r0 + 1, c0] * (1 - fc) * fr + h[r0 + 1, c0 + 1] * fc * fr)
        out[todo], step[todo] = v, round(g["step"] * 111_320)
    return _sea_level(out, lat, lon).astype(np.float32), step


def ground_spread(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """How much the ground may differ (m) from the answer of heights that are far apart: the most the heights one spacing away differ
    from it (0 where they are close together). Nothing is fetched."""
    lat, lon = np.asarray(lat, dtype=np.float64), np.asarray(lon, dtype=np.float64)
    g, step = ground_and_step(lat, lon, fetch=False)
    out = np.zeros(len(lat))
    far = np.isfinite(step) & (step > COARSE_M)
    if far.any():
        d = step[far] / 111_320
        k = np.maximum(0.05, np.cos(np.radians(lat[far])))
        for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            q = ground_at(np.clip(lat[far] + i * d, -85, 85), lon[far] + j * d / k, fetch=False)
            out[far] = np.fmax(out[far], np.abs(q - g[far]))
    return out


SOURCE_M = 10.0                      # m: what the sources of all these heights are off by themselves, 1 in 20 more (SRTM's own figure, relative: 10 m)
BENDS = {"israel": 2.0, "region": 1.6, "world_fine": 2.3}      # 1 in 20 places is further off than so many bends: measured against the real ground (reviews/2_0/map_under_ground.md)


def ground_doubt(lat: np.ndarray, lon: np.ndarray, fetch: bool = True) -> np.ndarray:
    """What the ground is known to (m; 1 in 20 places is further off): a ground between the points of a grid bends unseen by as much as it
    bends from one point to the next, over the two spacings round it. NaN where no height is known."""
    lat, lon = np.asarray(lat, dtype=np.float64), np.asarray(lon, dtype=np.float64)
    _, step = ground_and_step(lat, lon, fetch=fetch)
    d = np.nan_to_num(np.asarray(step, dtype=np.float64)) / 111_320
    by = np.arange(-2, 3)
    la, lo = (np.broadcast_to(v, (5, 5, len(lat))).ravel() for v in (lat + by[:, None, None] * d, lon + by[None, :, None] * d))
    q = np.asarray(ground_at(np.clip(la, -85, 85), lo, fetch=fetch), dtype=np.float64).reshape(5, 5, len(lat))
    bend = np.concatenate([(q[2:] + q[:-2] - 2 * q[1:-1]).reshape(15, -1), (q[:, 2:] + q[:, :-2] - 2 * q[:, 1:-1]).reshape(15, -1)])
    out = np.hypot(SOURCE_M, _bends(np.asarray(step)) * np.sqrt(np.mean(np.square(bend), axis=0)))
    return np.where(np.isfinite(step), out, np.nan)


def _bends(step: np.ndarray) -> np.ndarray:
    """The factor of the grid each spacing is of."""
    return np.select([step < 300, step < COARSE_M], [BENDS["israel"], BENDS["region"]], BENDS["world_fine"])


def step_words(step: Optional[float], lang: str = "en") -> str:
    """A spacing in words: '139 m', '3.7 km', '11 km' - in Hebrew with Hebrew units."""
    if not step or not math.isfinite(step):
        return ""
    from svcore.story import UNITS_HE
    m, km = (UNITS_HE["m"], UNITS_HE["km"]) if lang == "he" else ("m", "km")
    return f"{step:.0f} {m}" if step < 1000 else f"{step / 1000:.1f} {km}" if step < 9500 else f"{step / 1000:.0f} {km}"


# ------------------------------------------------------------------ P5: elevation beyond the bundled grids
# The ground is the finest of: a bundled fine grid (the packs) -> the user's elevation files (SRTM .hgt) ->
# terrarium tiles (fetched only when the network is allowed AND the map's background is an online layer -
# `set_ground_online`; kept in the tile cache like any online layer) -> the bundled coarse world grid (11 km). A fetch never blocks: an answer comes from what is
# there now and the next request is finer; `terrain_version()` changes when new heights arrived.
TERRARIUM_Z = 12                                      # ~38 m a pixel at the equator
_TR_MEM: "Dict[Tuple[int, int, int], Optional[np.ndarray]]" = {}
_TR_PENDING: set = set()
_TR_LOCK = threading.Lock()
_TR_THREADS: List[threading.Thread] = []
_terrain_version = 0
_ground_online = False                                # LM-1: is the background drawn an online layer (the UI says)
_HGT: "Dict[str, Tuple[float, Optional[np.ndarray]]]" = {}


def terrain_version() -> int:
    """Changes each time fetched elevation arrives (the 3D view asks its terrain again)."""
    return _terrain_version


def heights_stored() -> None:
    """A Terrain Tile was written to the tile cache (app/tiles.py, whoever asked for it)."""
    global _terrain_version
    _terrain_version += 1


def ground_version() -> tuple:
    """What the ground's heights are made of now, without reading any of them - a part of the key of what was worked out over them. A tile
    stored, or a .hgt file of the person's put, changed or taken away, is another value; reading them is not. (The packs are read once.)"""
    folder = elevation_folder()
    try:
        with os.scandir(folder) as it:
            files = sorted((e.name, e.stat().st_mtime, e.stat().st_size) for e in it if _hgt_key(e.name))
    except OSError:
        files = []
    return (_terrain_version, folder, tuple(files))


def ground_online() -> bool:
    return _ground_online


def set_ground_online(on: bool) -> None:
    """LM-1: ground heights are fetched from the internet only while the map's background is an online layer -
    the offline map sends nothing. The UI says which it is (the choice lives there, with the session); a server
    that was never told (a fresh start, the CLI) does not fetch. Turning it on asks the 3D view's terrain again."""
    global _ground_online, _terrain_version
    on = bool(on)
    if on and not _ground_online:
        _terrain_version += 1
    _ground_online = on


def elevation_folder() -> str:
    """The folder of the user's elevation files (Settings *Elevation files*; default ~/.signalviewer/terrain)."""
    from app import prefs
    try:
        f = prefs.ui_settings().get("elevationFolder")
    except Exception:
        f = None
    return os.path.expanduser(f) if isinstance(f, str) and f.strip() else os.path.join(prefs.APP_DIR, "terrain")


def elevation_files() -> List[dict]:
    """The .hgt files found (SRTM: 1201 x 1201 = 3", 3601 x 3601 = 1"): [{name, lat, lon, step}] - the
    Settings list them."""
    folder = elevation_folder()
    out = []
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return []
    for n in names:
        key = _hgt_key(n)
        if key is None:
            continue
        size = os.path.getsize(os.path.join(folder, n))
        side = {1201 * 1201 * 2: 1201, 3601 * 3601 * 2: 3601}.get(size)
        if side:
            out.append({"name": n, "lat": key[0], "lon": key[1], "step": round(111_320 / (side - 1), 1)})
    return out


def own_heights() -> str:
    """Changes with the person's own elevation files: a landscape drawn over them is another picture. "" with none."""
    import hashlib
    f = [(q["name"], q["step"]) for q in elevation_files()]
    return "-" + hashlib.md5(repr(f).encode()).hexdigest()[:6] if f else ""


def _hgt_key(name: str) -> Optional[Tuple[int, int]]:
    import re as _re
    m = _re.fullmatch(r"([NS])(\d{2})([EW])(\d{3})\.hgt", name, flags=_re.I)
    if not m:
        return None
    lat = int(m.group(2)) * (1 if m.group(1).upper() == "N" else -1)
    lon = int(m.group(4)) * (1 if m.group(3).upper() == "E" else -1)
    return lat, lon


def _hgt_name(lat0: int, lon0: int) -> str:
    return f"{'N' if lat0 >= 0 else 'S'}{abs(lat0):02d}{'E' if lon0 >= 0 else 'W'}{abs(lon0):03d}.hgt"


def _hgt(lat0: int, lon0: int) -> Optional[np.ndarray]:
    """The heights of one .hgt file (north row first), NaN for its voids; None when there is none."""
    folder = elevation_folder()
    path = os.path.join(folder, _hgt_name(lat0, lon0))
    if not os.path.isfile(path):
        path = os.path.join(folder, _hgt_name(lat0, lon0).lower())
        if not os.path.isfile(path):
            return None
    mt = os.path.getmtime(path)
    got = _HGT.get(path)
    if got and got[0] == mt:
        return got[1]
    raw = np.fromfile(path, dtype=">i2")
    side = int(round(math.sqrt(len(raw))))
    arr = None
    if side * side == len(raw) and side in (1201, 3601):
        arr = raw.reshape(side, side).astype(np.float32)
        arr[arr == -32768] = np.nan
    _HGT[path] = (mt, arr)
    return arr


def _hgt_heights(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    out = np.full(len(lat), np.nan, dtype=np.float32)
    ok = np.isfinite(lat) & np.isfinite(lon)
    if not ok.any() or not os.path.isdir(elevation_folder()):
        return out
    la0, lo0 = np.floor(lat[ok]).astype(int), np.floor(lon[ok]).astype(int)
    idx = np.flatnonzero(ok)
    for a, b in set(zip(la0.tolist(), lo0.tolist())):
        h = _hgt(a, b)
        if h is None:
            continue
        sel = (la0 == a) & (lo0 == b)
        n = h.shape[0] - 1
        r = (a + 1 - lat[idx[sel]]) * n
        c = (lon[idx[sel]] - b) * n
        out[idx[sel]] = _bilinear(h, r, c)
    return out


def _bilinear(h: np.ndarray, r: np.ndarray, c: np.ndarray) -> np.ndarray:
    r0 = np.clip(np.floor(r).astype(int), 0, h.shape[0] - 2)
    c0 = np.clip(np.floor(c).astype(int), 0, h.shape[1] - 2)
    fr, fc = np.clip(r - r0, 0, 1), np.clip(c - c0, 0, 1)
    return (h[r0, c0] * (1 - fc) * (1 - fr) + h[r0, c0 + 1] * fc * (1 - fr)
            + h[r0 + 1, c0] * (1 - fc) * fr + h[r0 + 1, c0 + 1] * fc * fr).astype(np.float32)


def _tr_path(z: int, x: int, y: int) -> str:
    from app import tiles
    return os.path.join(tiles.CACHE, "terrarium", str(z), str(x), f"{y}.png")


def _tr_decode(data: bytes) -> Optional[np.ndarray]:
    try:
        from PIL import Image
        import io as _io
        a = np.asarray(Image.open(_io.BytesIO(data)).convert("RGB"), dtype=np.float32)
    except Exception:
        return None
    return a[:, :, 0] * 256.0 + a[:, :, 1] + a[:, :, 2] / 256.0 - 32768.0


def _tr_tile(z: int, x: int, y: int, fetch: bool) -> Optional[np.ndarray]:
    """A terrarium tile's heights: memory, then the tile cache; when missing (and allowed), fetched in the
    background - this call answers None now."""
    key = (z, x, y)
    if key in _TR_MEM:
        return _TR_MEM[key]
    path = _tr_path(z, x, y)
    if os.path.isfile(path):
        with open(path, "rb") as f:
            arr = _tr_decode(f.read())
        if len(_TR_MEM) > 256:
            _TR_MEM.clear()
        _TR_MEM[key] = arr
        return arr
    if fetch:
        _tr_fetch_later(z, x, y)
    return None


def _tr_fetch_later(z: int, x: int, y: int) -> None:
    from app import tiles
    if not _ground_online or not tiles.network_allowed():
        return
    with _TR_LOCK:
        if (z, x, y) in _TR_PENDING or len(_TR_PENDING) > 64:
            return
        _TR_PENDING.add((z, x, y))

    def run():
        try:
            tiles.tile("terrarium", z, x, y)                # the cache, the policy, the fetch: one place (it says when it stored)
        finally:
            with _TR_LOCK:
                _TR_PENDING.discard((z, x, y))
    th = threading.Thread(target=run, daemon=True)
    _TR_THREADS.append(th)
    th.start()


def wait_terrain(timeout: float = 10.0) -> None:
    """Wait for the background fetches started so far (tests; a report that wants the finer ground)."""
    end = time.time() + timeout
    while _TR_THREADS:
        th = _TR_THREADS.pop()
        th.join(max(0.0, end - time.time()))


def _terrarium_z(step_m: Optional[float]) -> int:
    """The tile level whose pixel is about half of `step_m` (no finer than TERRARIUM_Z)."""
    if not step_m:
        return TERRARIUM_Z
    z = int(math.floor(math.log2(156_543.0 / max(step_m / 2, 1.0))))
    return max(0, min(TERRARIUM_Z, z))


def _terrarium_heights(lat: np.ndarray, lon: np.ndarray, z: int = TERRARIUM_Z, fetch: bool = True) -> np.ndarray:
    out = np.full(len(lat), np.nan, dtype=np.float32)
    ok = np.isfinite(lat) & np.isfinite(lon) & (np.abs(lat) < 85)
    if not ok.any():
        return out
    n = 2 ** z
    fx = (lon[ok] + 180) / 360 * n
    fy = (1 - np.arcsinh(np.tan(np.radians(lat[ok]))) / math.pi) / 2 * n
    tx, ty = np.floor(fx).astype(int) % n, np.clip(np.floor(fy).astype(int), 0, n - 1)
    idx = np.flatnonzero(ok)
    keys = set(zip(tx.tolist(), ty.tolist()))
    if len(keys) > 400:                               # far too many tiles for this level: the caller's grid is coarse
        return out
    for x, y in keys:
        h = _tr_tile(z, x, y, fetch)
        if h is None:
            continue
        sel = (tx == x) & (ty == y)
        size = h.shape[0]
        out[idx[sel]] = _bilinear(h, (fy[sel] - y) * size - 0.5, (fx[sel] - x) * size - 0.5)
    return out


def _extra_heights(lat: np.ndarray, lon: np.ndarray, step_m: Optional[float] = None, fetch: bool = True) -> np.ndarray:
    """The user's .hgt files, then terrarium tiles: NaN where neither has the point."""
    return _extra_and_step(lat, lon, step_m, fetch)[0]


def _extra_and_step(lat: np.ndarray, lon: np.ndarray, step_m: Optional[float] = None, fetch: bool = True) -> Tuple[np.ndarray, np.ndarray]:
    """_extra_heights, and the spacing (m) of the heights each point was read from."""
    out = _hgt_heights(lat, lon)
    step = np.full(len(out), np.nan, dtype=np.float32)
    got = np.isfinite(out)
    if got.any():
        a, b = np.floor(lat[got]).astype(int), np.floor(lon[got]).astype(int)
        side = {q: _hgt(*q) for q in set(zip(a.tolist(), b.tolist()))}
        size = {q: round(111_320 / (h.shape[0] - 1)) if h is not None else np.nan for q, h in side.items()}
        step[got] = [size[q] for q in zip(a.tolist(), b.tolist())]
    if not got.all():
        z = _terrarium_z(step_m)
        out[~got] = _terrarium_heights(lat[~got], lon[~got], z, fetch)
        far = ~got & np.isfinite(out)
        step[far] = np.round(156_543.0 * np.cos(np.radians(lat[far])) / 2 ** z)
    return out, step


def step_at(lat: float, lon: float) -> float:
    """The spacing in metres of the heights behind the ground at a point (ground_and_step). Never fetches."""
    step = ground_and_step(np.array([float(lat)]), np.array([float(lon)]), fetch=False)[1][0]
    return float(step) if np.isfinite(step) else 11_132.0
