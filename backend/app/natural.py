"""WA-11 (owner, 2026-12-24: "offline too, a made-up layer that looks beautiful"; 2026-12-25: "it must look realistic offline too,
without needing a lot of map memory"): the ground drawn as a landscape, everywhere on earth, from little data.

What is REAL in it (app/basemap.py, app/basemap_data): the heights, the shore, the lakes, the rivers, the main roads, where the
towns and the glaciers are, and what covers the land (trees, grass, desert, ice - Natural Earth, every 5 km).
What is MADE UP from rules: everything finer - the fields and their colours, the towns' quarters, streets and roofs, the rock's bands, the dunes, the small
ridges between two known heights, the waves; no single tree, and from near no made-up thing at all (`apart` in land()); what
stands on it round a track - houses, trees, bridges - is app/scenery.py, by the same functions. So its attribution says "drawn, not a photo", nothing in the app may measure
from it, and a road or a town is never drawn where the data has none.

Every texture comes from the place's own coordinates (metres on the web-Mercator plane), never from the tile: the same place looks
the same at every zoom, in the app, in 3D and in a report, tiles meet without a seam, and there is always something as fine as a
pixel - it is never a tile enlarged."""
import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np

EARTH = 40075016.7


def _hash(ix: np.ndarray, iy: np.ndarray, seed: int) -> np.ndarray:
    """0..1 for a cell of the plane - the same on every computer (integers only)."""
    h = ix.astype(np.int32).view(np.uint32) * np.uint32(374761393) + iy.astype(np.int32).view(np.uint32) * np.uint32(668265263) + np.uint32(seed * 1442695041 & 0xFFFFFFFF)
    h ^= h >> np.uint32(13)
    h *= np.uint32(1274126177)
    h ^= h >> np.uint32(16)
    return (h & np.uint32(0xFFFFFF)).astype(np.float32) / np.float32(0xFFFFFF)


_TABLE: List[np.ndarray] = []


def _table() -> np.ndarray:
    """64 x 64 cells of smooth noise, 8 values to a cell, that goes round at its edges."""
    if not _TABLE:
        n, m = 64, 8
        gx, gy = np.meshgrid(np.arange(n), np.arange(n))
        v = _hash(gx, gy, 5)
        t = np.arange(m, dtype=np.float32) / m
        t = t * t * t * (t * (6 * t - 15) + 10)
        a = (v[:, :, None] * (1 - t) + np.roll(v, -1, 1)[:, :, None] * t).reshape(n, n * m)
        _TABLE.append((a[:, None, :] * (1 - t)[None, :, None] + np.roll(a, -1, 0)[:, None, :] * t[None, :, None]).reshape(n * m, n * m))
    return _TABLE[0]


def noise(X: np.ndarray, Y: np.ndarray, size: float, seed: int, smooth: bool = False) -> np.ndarray:
    """Smooth noise 0..1 with features `size` metres across, turned by an angle of its own (no two along the map's axes). A broad one
    is worked out every 4th or 8th pixel; `smooth`: more finely - its slope is looked at."""
    px = float(X[0, 1] - X[0, 0])
    f = (4 if size > 64 * px else 1) if smooth else 8 if size > 40 * px else 4 if size > 14 * px else 1
    if f > 1 and X.shape[0] > 64 and X.shape[0] == X.shape[1]:
        n = X.shape[0]
        at = np.arange(0, n + f, f)
        x, y = X[0, 0] + at * px, Y[0, 0] + at * float(Y[1, 0] - Y[0, 0])
        gx, gy = np.meshgrid(x, y)
        return grow(noise(gx, gy, size, seed, True), f, n)
    from scipy.ndimage import map_coordinates
    T = _table()
    a = 0.6 + seed * 2.399963
    co, si, k = math.cos(a), math.sin(a), len(T) / 64 / size
    x0, y0 = float(X[0, 0]), float(Y[0, 0])
    fx, fy = ((X[0] - x0) * k).astype(np.float32), ((Y[:, 0] - y0) * k).astype(np.float32)[:, None]
    u0, v0 = ((x0 * co + y0 * si) * k + seed * 37.7) % len(T), ((y0 * co - x0 * si) * k + seed * 91.3) % len(T)
    return map_coordinates(T, (fy * co - fx * si + v0, fx * co + fy * si + u0), order=1, mode="grid-wrap", output=np.float32)


def rough(X: np.ndarray, Y: np.ndarray, size: float, seed: int, px: float, octaves: int = 5) -> np.ndarray:
    """Noise of several sizes - down to what a pixel of `px` metres can show, so a far view does not flicker."""
    out, total, amp = np.zeros(X.shape, dtype=np.float32), 0.0, 1.0
    for k in range(octaves):
        s = size / 2 ** k
        if s < 2.2 * px and k:
            break
        out += amp * noise(X, Y, s, seed + k)
        total += amp
        amp *= 0.55
    return out / total


def _mix(a: np.ndarray, b, w: np.ndarray) -> np.ndarray:
    if not w.any():
        return a
    d = np.asarray(b, dtype=np.float32) - a
    d *= w[..., None]
    d += a
    return d


def _step(v: np.ndarray, a: float, b: float) -> np.ndarray:
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def fade(px: float, gone: float, full: float) -> float:
    """How much of a detail to draw at pixels of `px` metres: 0 where it is finer than they can show, 1 where it is seen well -
    so that a closer tile beside a farther one has no edge."""
    t = min(1.0, max(0.0, (math.log(gone) - math.log(px)) / (math.log(gone) - math.log(full))))
    return t * t * (3 - 2 * t)


def grow(a: np.ndarray, f: int, n: int) -> np.ndarray:
    """Values known every `f` pixels (the first at pixel 0) at each of n x n pixels between them."""
    p = np.arange(n) / f
    i = np.minimum(p.astype(int), a.shape[0] - 2)
    t = (p - i).astype(np.float32)
    top = a[:, i] * (1 - t) + a[:, i + 1] * t
    return top[i] * (1 - t[:, None]) + top[i + 1] * t[:, None]


def regions(X: np.ndarray, Y: np.ndarray, size: float, seed: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The plane in patches about `size` metres across, each with its own direction: (metres along, metres across, the patch's number)."""
    who, at = patches(X, Y, size, seed)
    ox, oy, co, si, num = (np.array([q[k] for q in at])[who] for k in range(5))
    gx, gy = (X - float(X[0, 0])).astype(np.float32) - ox.astype(np.float32), (Y - float(Y[0, 0])).astype(np.float32) - oy.astype(np.float32)
    co, si = co.astype(np.float32), si.astype(np.float32)
    return gx * co + gy * si, gy * co - gx * si, num.astype(np.int32)


def patches(X: np.ndarray, Y: np.ndarray, size: float, seed: int) -> Tuple[np.ndarray, List[Tuple[float, float, float, float, int]]]:
    """(which patch each pixel is in, the patches: where its own (0, 0) is from the first pixel (m), its direction's cosine and sine, its number)"""
    x_, y_ = float(X[0, 0]), float(Y[0, 0])
    fx, fy = (X - x_).astype(np.float32), (Y - y_).astype(np.float32)
    wx = fx + (0.22 * size) * (noise(X, Y, size * 0.6, seed + 7) - 0.5)      # (no straight line between two)
    wy = fy + (0.22 * size) * (noise(X, Y, size * 0.6, seed + 8) - 0.5)
    best, who = np.full(X.shape, np.inf, dtype=np.float32), np.zeros(X.shape, dtype=np.int32)
    at: List[Tuple[float, float, float, float, int]] = []
    for cy in range(int(math.floor(y_ / size)) - 1, int(math.floor(float(Y[-1, 0]) / size)) + 2):
        for cx in range(int(math.floor(x_ / size)) - 1, int(math.floor(float(X[0, -1]) / size)) + 2):
            a, b, c = (float(_hash(np.array([cx]), np.array([cy]), seed + k)[0]) for k in (0, 1, 2))
            x0, y0 = (cx + 0.15 + 0.7 * a) * size - x_, (cy + 0.15 + 0.7 * b) * size - y_
            d = (wx - np.float32(x0)) ** 2 + (wy - np.float32(y0)) ** 2
            np.putmask(who, d < best, len(at))
            np.minimum(best, d, out=best)
            at.append((x0, y0, math.cos(c * math.pi), math.sin(c * math.pi), (cx * 7919 + cy * 104729) & 0x3FFFFFFF))
    return who, at


def parcels(U: np.ndarray, V: np.ndarray, N: np.ndarray, w: float, h: float, cuts: int, seed: int) -> Tuple[np.ndarray, np.ndarray]:
    """Land shared out: rectangles of w x h metres, each cut in two `cuts` times, across its longer side, at a place of its own.
    (a number 0..1 for each parcel, metres to its edge)"""
    who, x, y, W, Hh = lots(U, V, N, w, h, cuts, seed)
    return who, np.minimum(np.minimum(x, W - x), np.minimum(y, Hh - y))


def lots(U: np.ndarray, V: np.ndarray, N: np.ndarray, w: float, h: float, cuts: int, seed: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """The parcels as rectangles: (a number 0..1 for each, how far into it along and across, its size along and across - metres)."""
    ix, iy = np.floor(U / w), np.floor(V / h)
    x, y = U - (ix * w).astype(np.float32), V - (iy * h).astype(np.float32)
    kx, ky = ix.astype(np.int32) + N, iy.astype(np.int32) * 3 + (N >> 5)
    W, Hh = np.full(U.shape, w, dtype=np.float32), np.full(U.shape, h, dtype=np.float32)
    for c in range(cuts):
        t = 0.3 + 0.4 * _hash(kx, ky, seed + c)
        wide = W > Hh
        at = t * np.where(wide, W, Hh)
        far = np.where(wide, x, y) >= at
        x, y = np.where(wide & far, x - at, x), np.where(~wide & far, y - at, y)
        W, Hh = np.where(wide, np.where(far, W - at, at), W), np.where(wide, Hh, np.where(far, Hh - at, at))
        kx, ky = kx * 2 + far, ky + 17 * far + 1
    return _hash(kx, ky, seed + 9), x, y, W, Hh


SNOW = ((0, 10, 20, 30, 38, 47, 60, 70, 80, 90), (4900, 5100, 5500, 5400, 4100, 2950, 1500, 700, 150, 0))      # the lasting snow, by the latitude
# how the made-up land is shared out: patches that go one way (m across, seed), and in them quarters cut into blocks and lots, or fields (m, m, cuts, seed)
TOWN_PATCH, TOWN, TOWN_SEED, BLOCK_CUTS, LOT_CUTS = (2600.0, 161), (1150.0, 820.0), 171, 6, 10
FIELD_PATCH, FIELD = (3600.0, 61), (780.0, 520.0, 3, 11)
GRASS, STRAW, WOOD, JUNGLE, TAIGA = (102, 116, 64), (158, 148, 98), (62, 80, 44), (44, 74, 38), (50, 66, 48)
CROPS = np.array([(104, 122, 62), (128, 134, 74), (164, 150, 96), (84, 108, 54), (134, 114, 80), (98, 118, 66), (176, 162, 112), (116, 96, 70)], dtype=np.float32)


@dataclass
class Lie:
    """What the land is at each pixel, before it has a colour: the ground drawn and the things that stand on it (app/scenery.py) read the same."""
    al: np.ndarray           # how far from the equator, degrees
    big: np.ndarray          # the broad, the middle and the fine unevenness of everything, 0..1
    mid: np.ndarray
    fine: np.ndarray
    ground: np.ndarray       # the heights with the small ridges made up between them, m
    slope: np.ndarray        # of that ground
    hx: np.ndarray           # the slope of the known heights
    hy: np.ndarray
    flat: np.ndarray         # ... and where that is gentle
    dry: np.ndarray
    red: np.ndarray
    trees: np.ndarray
    snowline: np.ndarray
    line: np.ndarray         # no tree above it, m
    built: np.ndarray        # 0..1 from here on: a town, farm land, a wood, snow or ice
    farm: np.ndarray
    wood: np.ndarray
    white: np.ndarray


def lie(H: np.ndarray, X: np.ndarray, Y: np.ndarray, lat: np.ndarray, k: float, px: float, town: Optional[np.ndarray] = None,
        cover: Optional[dict] = None, known: Optional[np.ndarray] = None) -> Lie:
    """See Lie; the arguments are land()'s. `k`: metres on the ground to one of the plane, `px`: metres of the plane to a pixel."""
    al = np.abs(lat)[:, None].astype(np.float32)
    cv = cover or {}
    zero = np.zeros(H.shape, dtype=np.float32)
    trees, dry, ice, red, wild = (cv.get(q, zero) for q in ("trees", "dry", "ice", "red", "rough"))
    big, mid = rough(X, Y, 5200, 1, px), rough(X, Y, 640, 21, px)
    fine = rough(X, Y, 60, 41, px, 4) if px < 40 else np.full(H.shape, 0.5, dtype=np.float32)
    # between two known heights: ridges as rough as the land round them is
    made = zero
    for near, high, here in ((3700.0, 0.15, None if known is None else 1 - known), (140.0, 0.010, known)):
        if px >= near * 0.6 or (here is None and near < 1000) or (here is not None and not here.any()):
            continue
        amp, up = 1.0, zero
        for o in range(9):
            sz = near * 1.3 / 2 ** o
            if sz < 2.5 * px:
                break
            r = 1 - np.abs(2 * noise(X, Y, sz, 301 + o, True) - 1)
            up = up + amp * r * r * min(1.0, sz / (2.5 * px) - 1 + 0.35)
            amp *= 0.5
        made = made + up * wild * (high if here is None else high * here)
    ground = H + made
    gy, gx = np.gradient(ground, px * k)
    slope = np.hypot(gx, gy)
    snowline = np.interp(al[:, 0], *SNOW)[:, None].astype(np.float32) + (mid - 0.5) * 420 + (big - 0.5) * 300
    dry = np.clip(dry + (big - 0.5) * 0.5 * (4 * dry * (1 - dry)) + (mid - 0.5) * 0.3 * (4 * dry * (1 - dry)), 0, 1)
    hy, hx = np.gradient(H, px * k)
    flat = 1 - _step(np.hypot(hx, hy), 0.035, 0.1)       # (by the known heights: a made-up ridge is no reason for a field to end)
    built = zero
    if town is not None and town.any():                  # its edge is ragged
        built = _step(town + (mid - 0.5) * 0.75 + (fine - 0.5) * 0.2, 0.32, 0.6)
    farm = flat * (1 - _step(dry, 0.3, 0.75)) * _step(0.62 * big + 0.38 * mid - 0.5 * trees, 0.33, 0.47) * (1 - _step(H, 900, 1700)) * (1 - _step(al, 55, 62)) * (1 - built)
    # woods: where trees grow, more of them on slopes, none on farm land, above their line or on rock
    line = snowline - 850
    want = np.clip(trees * 1.05 + 0.16 * (1 - _step(dry, 0.1, 0.5)) + 0.35 * np.clip(slope, 0, 0.4) * (1 - _step(dry, 0.1, 0.5)), 0, 1.05)
    wood = _step(mid * 0.55 + big * 0.45 + 0.75 * want, 0.72, 0.86) * (1 - farm) * (1 - 0.92 * built) * (1 - _step(dry, 0.25, 0.6)) * (1 - _step(ground - line, -250, 150))
    ice = ice * _step(ground - snowline, -1900, -1100)       # (a town is as pale as ice in the data: not where it never lies)
    white = np.clip(_step(ground - snowline, -160, 260) * (1 - 0.8 * _step(slope + (fine - 0.5) * 0.3, 0.5, 0.95)) + _step(ice + (mid - 0.5) * 0.7 + (big - 0.5) * 0.3, 0.4, 0.6) * (1 - 0.8 * _step(slope, 0.6, 1.0)), 0, 1)
    return Lie(al, big, mid, fine, ground, slope, hx, hy, flat, dry, red, trees, snowline, line, built, farm, wood, white)


def land(H: np.ndarray, z: int, x: int, y: int, size: int, pad: int, dark: bool, town: Optional[np.ndarray] = None, cover: Optional[dict] = None,
         coast: Optional[np.ndarray] = None, east: bool = False, known: Optional[np.ndarray] = None, clear: Optional[np.ndarray] = None) -> np.ndarray:
    """The ground's colours (float, 0..255) of a tile with `pad` pixels round it. `cover`: what grows there (basemap.cover_at: trees,
    dry, ice, red, rough - each 0..1, rough in metres), `coast`: metres to the sea, `east`: the sun is in the east, not the west,
    `known`: 1 where the heights are known every 140 m or finer, 0 where every 3.7 km (between them the small ridges are made up), `clear`: 1 where a road
    runs - no tree and no roof there."""
    n = 2 ** z
    c = (np.arange(-pad, size + pad) + 0.5) / size
    X, Y = np.meshgrid((x + c) / n * EARTH, (y + c) / n * EARTH)
    H = H.astype(np.float32)
    lat = np.degrees(np.arctan(np.sinh(math.pi * (1 - 2 * np.clip(y + c, 0, n) / n))))
    k = max(0.05, math.cos(math.radians(float(lat.mean()))))
    px = EARTH / (n * size)                              # metres of the plane a pixel is; `k` of them on the ground
    f_ = lie(H, X, Y, lat, k, px, town, cover, known)
    al, big, mid, fine, ground, slope, hx, hy, flat = f_.al, f_.big, f_.mid, f_.fine, f_.ground, f_.slope, f_.hx, f_.hy, f_.flat
    dry, red, trees, line, built, farm, wood, white = f_.dry, f_.red, f_.trees, f_.line, f_.built, f_.farm, f_.wood, f_.white
    zero = np.zeros(H.shape, dtype=np.float32)
    shape3 = H.shape + (3,)
    full = lambda col: np.broadcast_to(np.array(col, dtype=np.float32), shape3)      # noqa: E731
    # grass: greener where it rains, straw where it does not, dull in the north
    rgb = _mix(full(GRASS), STRAW, np.clip(_step(mid * 0.6 + big * 0.4, 0.35, 0.72) * 0.55 + _step(dry, 0.05, 0.5) * 0.6, 0, 1))
    rgb = _mix(rgb, (124, 116, 88), _step(al, 58, 68) * 0.75 + zero)
    # single things that nobody surveyed - a field with its edge, a block of roofs - are drawn while they are a texture (a pixel of 4 m)
    # and are gone where one could be taken for a real one (a pixel of 0.7 m: a view some 1 km wide)
    apart = 1 - fade(px * k, 5.0, 0.7)
    f = fade(px, 100, 30) * apart
    wet = 0.35 * (1 - _step(dry, 0.0, 0.25))
    whole = _mix(CROPS.mean(axis=0) * (0.93 + 0.14 * mid)[..., None], (92, 112, 56), wet)
    if f > 0 and farm.max() > 0.02:
        U, V, N = regions(X, Y, *FIELD_PATCH)
        who, edge = parcels(U, V, N, *FIELD)
        crop = _mix(CROPS[np.minimum((who * 8).astype(int), 7)] * (0.93 + 0.14 * mid)[..., None], (92, 112, 56), wet)
        crop = crop * 0.55 + whole * 0.45                    # (a patchwork, not a chessboard)
        crop = _mix(crop, (84, 94, 54), (1 - _step(edge, 2.0, 5.0 + 0.9 * px)) * 0.4)
        whole = whole * (1 - f) + crop * f
    rgb = rgb * (1 - farm[..., None]) + whole * farm[..., None]
    # the desert: sand and stony ground, its reds where they are; dunes on the flats, wadis pale
    sand = _mix(_mix(full((198, 172, 128)), (186, 134, 92), red * 0.75), (150, 126, 100), _step(mid * 0.5 + big * 0.5, 0.45, 0.72) * 0.55)
    sand = _mix(sand, (128, 104, 82), _step(slope, 0.08, 0.4) * 0.8)
    d = fade(px, 45, 15)
    if d > 0 and dry.max() > 0.3:
        warp = 300 * mid + 900 * big
        sand = sand * (1 + 0.075 * d * flat * np.sin((X * 0.8 + Y * 0.6 + warp) * (2 * math.pi / 230)) * _step(big, 0.35, 0.6))[..., None]
    rgb = rgb * (1 - dry[..., None]) + sand * dry[..., None]
    leaf = _mix(_mix(full(WOOD), JUNGLE, 1 - _step(al, 12, 27) + zero), TAIGA, _step(al, 47, 57) + zero)
    canopy = leaf * (0.8 + 0.4 * (fine if px < 40 else mid))[..., None]                  # (a wood is one mass: a tree drawn from above lies flat on the ground)
    rgb = rgb * (1 - 0.92 * wood[..., None]) + canopy * 0.92 * wood[..., None]
    lift = zero
    if built.any():
        # a town: quarters in three muted tones, blocks between their streets, the grain of roofs in a block - each seen from its own
        # distance, all of it made up and gone from near (`apart`); a photo from high up is this too: no roof stands out, a pattern does
        green = _step(trees + 0.3 * (1 - _step(dry, 0.05, 0.4)), 0.15, 0.5)[..., None]
        tones = [_mix(full(c), (158, 143, 118), 0.55 * dry) for c in ((142, 137, 127), (129, 121, 111), (150, 141, 127))]
        tones[1] = tones[1] * (1 - 0.4 * green) + np.array((112, 116, 92), dtype=np.float32) * 0.4 * green        # (gardens, where it rains)
        tone = _mix(tones[0], (120, 117, 108), _step(fine * 0.4 + mid * 0.6, 0.45, 0.75) * 0.4)
        lift = zero
        last = 1 - fade(px * k, 2.4, 0.35)                # (the streets go last - and go: they are made up as well)
        a, b, g = fade(px, 150, 45) * last, fade(px, 75, 28) * last, fade(px, 26, 9) * apart
        if a > 0:
            U, V, N = regions(X, Y, *TOWN_PATCH)         # (its streets run one way for some kilometres)
            quarter, avenue = parcels(U, V, N, *TOWN, 2, TOWN_SEED)
            pick = (quarter * 3).astype(int)[..., None]
            tone = tone * (1 - a) + a * np.where(pick == 0, tone, np.where(pick == 1, tones[1], tones[2]))
            if b > 0:
                block, street = parcels(U, V, N, *TOWN, BLOCK_CUTS, TOWN_SEED)      # (the same first cuts: a quarter's blocks are inside it)
                tone = tone * (1 + 0.16 * b * (block - 0.5))[..., None]
                if g > 0:
                    who, lot = parcels(U, V, N, *TOWN, LOT_CUTS, TOWN_SEED)
                    roof = _step(lot, 2.0, 3.5 + 0.7 * px) * _step(street, 7.0, 9.0 + 0.7 * px) * g
                    if clear is not None:
                        roof = roof * (1 - clear)
                    tone = tone * (1 + 0.36 * roof * (who - 0.42))[..., None]
                    lift = roof * built * (2 + 5 * who)
                way = b * (1 - _step(street, 4.0, 5.5 + 0.55 * px))
                tone = _mix(tone, (112, 109, 104), 0.5 * way)
            tone = _mix(tone, (108, 105, 100), 0.4 * a * (1 - _step(avenue, 9.0, 12.0 + 0.6 * px)))
        if last < 1:                                     # from near: asphalt, dust and green run into each other, nothing with an edge
            patch = rough(X, Y, 110, 211, px, 5)
            tone = _mix(_mix(tone, (124, 120, 112), (1 - last) * 0.5 * _step(patch, 0.48, 0.75)), tones[1] * 0.94, (1 - last) * 0.4 * _step(patch, 0.52, 0.2))
        rgb = _mix(rgb, tone, built * 0.92)
    # bare rock where it is too steep to hold soil, and above the trees; its bands follow the height
    rock = np.clip(_step(slope + (fine - 0.5) * 0.22, 0.45, 0.85) + _step(ground - line, 0, 500) * (0.45 + 0.4 * mid), 0, 1) * (1 - built)
    stone = _mix(full((126, 118, 106)), (156, 124, 98), dry * (0.4 + 0.6 * red))
    b = fade(px, 40, 12)
    if b > 0:
        stone = stone * (1 + 0.16 * b * np.sin(ground * (2 * math.pi / 23.0) + 5 * mid) * (0.35 + 0.65 * dry))[..., None]
    rgb = rgb * (1 - 0.9 * rock[..., None]) + stone * 0.9 * rock[..., None]
    if coast is not None:                                # a beach: tens of metres of sand, less where the shore is steep, and wet where the waves reach
        beach = (1 - _step(slope, 0.06, 0.16)) * (1 - _step(al, 50, 62)) * (1 - 0.8 * built) * 0.9
        rgb = _mix(rgb, (206, 190, 154), (1 - _step(coast, 18 + 60 * mid, 34 + 80 * mid)) * beach)
        rgb = _mix(rgb, (150, 134, 104), (1 - _step(coast, 4 + 6 * fine, 12 + 10 * fine)) * beach * fade(px, 16, 6))
    rgb = _mix(rgb, (216, 224, 236), white)
    g = fade(px, 0.9, 0.35)
    if g > 0:                                            # at one's feet: tufts, clods and stones
        rgb = rgb * (1 + 0.42 * g * (rough(X, Y, 2.4, 251, px, 5) - 0.5))[..., None]
    rgb = rgb * (0.92 + 0.16 * fine)[..., None]
    # the light, from the sun's side of the sky: the ground's own relief (stronger from afar), and what stands on it with its shadow
    far = 1 if z >= 11 else 2 ** ((11 - z) * 0.42)
    relief = ground * far + lift * 0.45 + (fine - 0.5) * (1.6 - 1.1 * built) * fade(px, 40, 12)
    gy, gx = np.gradient(relief, px * k)
    if built.any():                                      # (streets are level: a town lies on the known slopes, not on made-up ridges)
        gx, gy = gx + (hx * far - gx) * 0.7 * built, gy + (hy * far - gy) * 0.7 * built
    side = -0.62 if east else 0.62
    lit = (side * gx + 0.45 * gy + 0.95) / np.sqrt(1 + gx * gx + gy * gy)      # rows go south: +gy faces north
    shade = np.clip(0.34 + 0.7 * lit, 0.26, 1.36)
    rgb = rgb * shade[..., None] * np.array((1.02, 1.0, 0.97), dtype=np.float32)
    if dark:
        rgb = rgb * np.array((0.34, 0.40, 0.50), dtype=np.float32)
    return rgb


def water(shore: np.ndarray, z: int, x: int, y: int, size: int, dark: bool, depth: Optional[np.ndarray] = None, sea: Optional[np.ndarray] = None,
          sees: float = 1e5) -> np.ndarray:
    """The water's colours: by its depth (`depth`, metres; the known heights go on under the sea) - turquoise over warm shallows, green-grey
    over cold ones, dark blue where it is deep; a light swell, white at the shore (`shore`: metres from land). `sea`: 1 the sea, 0 a lake;
    `sees`: how far from the tile (m) a shore is known - further off the shore counts for nothing, so that two tiles agree."""
    n = 2 ** z
    c = (np.arange(size) + 0.5) / size
    X, Y = np.meshgrid((x + c) / n * EARTH, (y + c) / n * EARTH)
    px = EARTH / (n * size)
    al = np.abs(np.degrees(np.arctan(np.sinh(math.pi * (1 - 2 * np.clip(y + c, 0, n) / n)))))[:, None]
    shape3 = shore.shape + (3,)
    d = np.full(shore.shape, 60.0, dtype=np.float32) if depth is None else np.maximum(depth, 0).astype(np.float32)
    d = d + (np.minimum(d, 2 + shore * 0.25) - d) * (1 - _step(shore, 0.3 * sees, 0.95 * sees)) if px < 60 else d      # (the known depths are kilometres apart: at the very shore it is shallow)
    warm = 1 - _step(np.broadcast_to(al, shore.shape), 24, 40)
    shoal = _mix(np.broadcast_to(np.array((72, 108, 108), dtype=np.float32), shape3), (78, 150, 150), warm)
    rgb = _mix(shoal, (52, 102, 126), _step(np.sqrt(d), 1.0, 5.5))
    rgb = _mix(rgb, (38, 80, 112), _step(d, 25, 420))
    if sea is not None:
        rgb = rgb * sea[..., None] + np.array((58, 98, 114), dtype=np.float32) * (1 - sea[..., None])
    rgb = rgb * (0.88 + 0.24 * rough(X, Y, 2600, 91, px, 4))[..., None]
    f = fade(px, 16, 5)
    if f > 0:
        warp = rough(X, Y, 300, 95, px, 3) * 120
        swell = 0.03 * np.sin((X * 0.5 + Y * 0.86 + warp) * 2 * math.pi / 46) + 0.16 * (rough(X, Y, 34, 97, px, 5) - 0.5)
        rgb = rgb * (1 + f * swell)[..., None]
        foam = np.exp(-shore / 5.0) * 0.6 + (rough(X, Y, 14, 99, px, 2) > 0.5) * np.exp(-shore / 14.0) * 0.35
        rgb = _mix(rgb, (222, 230, 228), np.clip(foam, 0, 1) * f * (1 if sea is None else 0.25 + 0.75 * sea))
    return rgb * np.array((0.34, 0.42, 0.55), dtype=np.float32) if dark else rgb
