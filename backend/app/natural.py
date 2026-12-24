"""WA-11 (owner, 2026-12-24: "offline too, a made-up layer that looks beautiful"): the offline map drawn as a landscape.

What is real in it: the heights, the shore, the lakes, the rivers and the roads (the data of app/basemap.py). What is
MADE UP: the fields, the trees, the rock and the sand - put where such things usually are, from the height, the slope and how
dry the place is. So its attribution says "drawn, not a photo", and nothing in the app may measure from it.

Every texture comes from the place's own coordinates (metres on the web-Mercator plane), never from the tile: the same
place looks the same at every zoom, in the app, in 3D and in a report, and tiles meet without a seam."""
import math
from typing import Optional, Tuple

import numpy as np

EARTH = 40075016.7
# The dry parts of the world (lat, lon, half height, half width in degrees) - coarse on purpose: it only picks a colour
_DRY = [(23, 5, 9.5, 24), (24, 44, 8.5, 14), (29.4, 35.0, 1.9, 3.2), (33, 57, 5, 7), (42, 60, 5, 9), (41, 103, 5, 13), (39, 83, 3.5, 8), (27, 71, 3, 3.5),
        (-25, 130, 7, 14), (-23, 17, 7, 5), (-23, -69.5, 7, 2.5), (-45, -69, 6, 3), (33, -113, 6, 6.5), (39.5, -116, 3, 4), (27, -104, 4.5, 3.5), (8, 46, 5, 5)]


def dryness(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """0 green .. 1 desert, over a grid (rows lat, columns lon)."""
    out = np.zeros((len(lat), len(lon)), dtype=np.float32)
    for la, lo, hh, hw in _DRY:
        d = np.hypot((lat[:, None] - la) / hh, (lon[None, :] - lo) / hw)
        out = np.maximum(out, np.clip((1.12 - d) / 0.42, 0, 1))
    return out


def _hash(ix: np.ndarray, iy: np.ndarray, seed: int) -> np.ndarray:
    """0..1 for a cell of the plane - the same on every computer (integers only)."""
    h = ix.astype(np.int32).view(np.uint32) * np.uint32(374761393) + iy.astype(np.int32).view(np.uint32) * np.uint32(668265263) + np.uint32(seed * 1442695041 & 0xFFFFFFFF)
    h ^= h >> np.uint32(13)
    h *= np.uint32(1274126177)
    h ^= h >> np.uint32(16)
    return (h & np.uint32(0xFFFFFF)).astype(np.float32) / np.float32(0xFFFFFF)


def noise(X: np.ndarray, Y: np.ndarray, size: float, seed: int) -> np.ndarray:
    """Smooth noise 0..1 with features `size` metres across."""
    # its cells are the same along a row and down a column: hashed once per cell, not per pixel
    x, y = X[0] / size, Y[:, 0] / size
    ix, iy = np.floor(x), np.floor(y)
    if (ix[-1] - ix[0] + 2) * (iy[-1] - iy[0] + 2) < X.size:
        cx, cy = np.arange(ix[0], ix[-1] + 2), np.arange(iy[0], iy[-1] + 2)
        v = _hash(np.broadcast_to(cx, (len(cy), len(cx))), np.broadcast_to(cy[:, None], (len(cy), len(cx))), seed)
        fx, fy = (x - ix).astype(np.float32), (y - iy).astype(np.float32)
        fx, fy = fx * fx * (3 - 2 * fx), (fy * fy * (3 - 2 * fy))[:, None]
        jx, jy = (ix - ix[0]).astype(int), (iy - iy[0]).astype(int)
        top = v[:, jx] * (1 - fx) + v[:, jx + 1] * fx
        return top[jy] * (1 - fy) + top[jy + 1] * fy
    x, y = X / size, Y / size
    ix, iy = np.floor(x), np.floor(y)
    fx, fy = (x - ix).astype(np.float32), (y - iy).astype(np.float32)
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b, c, d = (_hash(ix + i, iy + j, seed) for j in (0, 1) for i in (0, 1))
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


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


def fields(X: np.ndarray, Y: np.ndarray, size: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Farm land: (a number per field, how near its edge 0..1, the rows of its crop)."""
    turn = 0.32
    x, y = (X * math.cos(turn) + Y * math.sin(turn)) / size, (-X * math.sin(turn) + Y * math.cos(turn)) / (size * 0.62)
    ix, iy = np.floor(x), np.floor(y)
    lo_x, lo_y = float(ix.min()) - 1, float(iy.min()) - 1
    nx, ny = int(ix.max() - lo_x) + 2, int(iy.max() - lo_y) + 2
    gx, gy = np.meshgrid(lo_x + np.arange(nx), lo_y + np.arange(ny))
    A, B, C = (_hash(gx, gy, k) for k in (11, 12, 13))    # once per field
    jx, jy = (ix - lo_x).astype(int), (iy - lo_y).astype(int)
    fx, fy = (x - ix).astype(np.float32), (y - iy).astype(np.float32)
    d1, d2 = np.full(X.shape, 9e9, dtype=np.float32), np.full(X.shape, 9e9, dtype=np.float32)
    who = np.zeros(X.shape, dtype=np.float32)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            q = (jy + j, jx + i)
            d = np.maximum(np.abs(fx - i - 0.22 - 0.56 * A[q]), np.abs(fy - j - 0.22 - 0.56 * B[q]))
            near = d < d1
            d2 = np.where(near, d1, np.minimum(d2, d))
            who = np.where(near, C[q], who)
            d1 = np.where(near, d, d1)
    ang = who * math.pi
    rows = np.sin((X * np.cos(ang) + Y * np.sin(ang)) * (2 * math.pi / 14.0)).astype(np.float32)
    return who, np.clip((d2 - d1) * size / 9.0, 0, 1), rows


def _mix(a: np.ndarray, b, w: np.ndarray) -> np.ndarray:
    return a + (np.asarray(b, dtype=np.float32) - a) * w[..., None]


def _step(v: np.ndarray, a: float, b: float) -> np.ndarray:
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


CROPS = np.array([(122, 138, 74), (150, 150, 88), (176, 160, 104), (98, 124, 66), (140, 120, 84), (112, 134, 80), (186, 172, 122), (128, 108, 78)], dtype=np.float32)


def land(H: np.ndarray, z: int, x: int, y: int, size: int, pad: int, dark: bool, town: Optional[np.ndarray] = None) -> np.ndarray:
    """The ground's colours (float, 0..255) of a tile with `pad` pixels round it: colour, relief and tree shadows."""
    n = 2 ** z
    c = (np.arange(-pad, size + pad) + 0.5) / size
    X, Y = np.meshgrid((x + c) / n * EARTH, (y + c) / n * EARTH)
    H = H.astype(np.float32)
    lon, lat = (x + c) / n * 360 - 180, np.degrees(np.arctan(np.sinh(math.pi * (1 - 2 * np.clip(y + c, 0, n) / n))))
    k = max(0.05, math.cos(math.radians(float(lat.mean()))))
    px = EARTH / (n * size)                              # metres of the plane a pixel is; `k` of them on the ground
    dry = dryness(lat, lon)
    big, mid = rough(X, Y, 5200, 1, px), rough(X, Y, 640, 21, px)
    fine = rough(X, Y, 60, 41, px, 4) if px < 40 else np.full(H.shape, 0.5, dtype=np.float32)
    gy, gx = np.gradient(H, px * k)
    slope = np.hypot(gx, gy)
    dry = np.clip(dry + (big - 0.5) * 0.5 * (dry > 0) * (dry < 1), 0, 1)
    # grass, then what grows or lies on it
    rgb = _mix(np.broadcast_to(np.array((132, 142, 88), dtype=np.float32), H.shape + (3,)), (162, 158, 108), _step(mid, 0.35, 0.75))
    rgb = _mix(rgb, (104, 122, 70), _step(big, 0.45, 0.75) * 0.6)
    flat = 1 - _step(slope, 0.03, 0.09)
    farm = flat * (1 - _step(dry, 0.25, 0.7)) * _step(big + 0.25 * mid, 0.42, 0.6) * (1 - _step(H, 700, 1200))
    built = np.zeros(H.shape, dtype=np.float32) if town is None else _step(town + (mid - 0.5) * 0.35, 0.25, 0.65)
    farm = farm * (1 - built)
    if px < 90:
        who, edge, rows = fields(X, Y, 420.0)
        crop = CROPS[(who * 7.999).astype(int)] * (0.94 + 0.12 * mid)[..., None]
        if px < 6:
            crop = crop * (1 + 0.05 * rows)[..., None]
        rgb = rgb * (1 - farm[..., None]) + crop * farm[..., None]
        rgb = _mix(rgb, (92, 104, 62), farm * (1 - edge) * 0.75)
    else:
        rgb = _mix(rgb, (146, 144, 92), farm * 0.6)
    # the desert: sand, darker stony ground, wadis lighter in the low lines
    sand = _mix(np.broadcast_to(np.array((206, 182, 138), dtype=np.float32), H.shape + (3,)), (184, 152, 112), _step(mid, 0.4, 0.75))
    sand = _mix(sand, (160, 128, 96), _step(slope, 0.12, 0.5) * 0.8)
    if px < 90:
        sand = sand * (1 + 0.035 * np.sin((X * 0.8 + Y * 0.6 + 260 * mid) * 2 * math.pi / 190))[..., None]
    rgb = rgb * (1 - dry[..., None]) + sand * dry[..., None]
    # woods on the slopes and in patches, never on farm land or in a desert
    cover = _step(mid * 0.55 + big * 0.35 + np.clip(slope, 0, 0.35) * 0.7, 0.5, 0.64) * (1 - farm) * (1 - 0.94 * built) * (1 - _step(dry, 0.1, 0.5)) * (1 - _step(H, 1700, 2300))
    lift = np.zeros(H.shape, dtype=np.float32)
    if px < 14:                                          # single trees: a crown in most cells of the plane, with its height
        for s, seed in ((17.0, 71), (11.0, 81)):
            ix, iy = np.floor(X / s), np.floor(Y / s)
            dx, dy = X / s - ix - 0.3 - 0.4 * _hash(ix, iy, seed), Y / s - iy - 0.3 - 0.4 * _hash(ix, iy, seed + 1)
            r = 0.24 + 0.2 * _hash(ix, iy, seed + 2)
            there = _hash(ix, iy, seed + 3) < np.clip(cover * 0.95 + 0.035 * (1 - dry) * (1 - farm) + 0.004 * dry, 0, 0.95)
            crown = np.sqrt(np.clip(1 - (dx * dx + dy * dy) / (r * r), 0, 1)) * there
            lift = np.maximum(lift, (crown * r * s * 1.3).astype(np.float32))
        tree = _step(lift, 0.2, 1.2)
        green = _mix(np.broadcast_to(np.array((66, 88, 46), dtype=np.float32), H.shape + (3,)), (92, 110, 58), fine)
        rgb = _mix(rgb, (110, 116, 72), cover * 0.55)
        rgb = rgb * (1 - tree[..., None]) + green * tree[..., None]
    else:
        rgb = _mix(rgb, (82, 100, 56), cover * 0.8)
    if built.any():                                      # a town: pale ground, and made-up roofs when they can be seen
        rgb = _mix(rgb, (176, 168, 152), built * (0.75 - 0.45 * _step(fine, 0.5, 0.8)) * (1 - _step(lift, 0.2, 1.2)))
        if px < 9:
            turn = 0.28
            u, v = (X * math.cos(turn) + Y * math.sin(turn)) / 27.0, (-X * math.sin(turn) + Y * math.cos(turn)) / 23.0
            iu, iv = np.floor(u), np.floor(v)
            roof = ((np.abs(u - iu - 0.5) < 0.2 + 0.16 * _hash(iu, iv, 51)) & (np.abs(v - iv - 0.5) < 0.2 + 0.16 * _hash(iu, iv, 52)) & (_hash(iu, iv, 53) < built * 0.86)).astype(np.float32)
            tone = _hash(iu, iv, 54)
            colour = _mix(np.broadcast_to(np.array((214, 208, 196), dtype=np.float32), H.shape + (3,)), (182, 112, 84), (tone > 0.72).astype(np.float32)) * (0.86 + 0.2 * _hash(iu, iv, 55))[..., None]
            rgb = rgb * (1 - roof[..., None]) + colour * roof[..., None]
            lift = np.where(roof > 0, (5 + 9 * tone).astype(np.float32), lift)
        elif px < 40:
            rgb = rgb * (1 + built * 0.22 * (rough(X, Y, 90, 57, px, 2) - 0.5))[..., None]
    rock = _step(slope + (fine - 0.5) * 0.25, 0.42, 0.85)
    rgb = _mix(rgb, (150, 140, 124), rock * 0.85)
    snow = 5300 - 52 * np.abs(lat[:, None]) + (mid - 0.5) * 500
    rgb = _mix(rgb, (240, 243, 248), _step(H - snow, -120, 220))
    rgb = rgb * (0.93 + 0.14 * fine)[..., None]
    # the light, from the north-west: the ground's own relief (stronger from afar), and the crowns
    relief = H * max(1.0, 2 ** ((11.5 - z) * 0.4)) + lift + (fine - 0.5) * 2.0 * (px < 40)
    gy, gx = np.gradient(relief, px * k)
    lit = (0.62 * gx + 0.62 * gy + 0.95) / np.sqrt(1 + gx * gx + gy * gy)      # rows go south: +gy faces north
    rgb = rgb * np.clip(0.36 + 0.68 * lit, 0.3, 1.32)[..., None] * np.array((1.03, 1.0, 0.95), dtype=np.float32)
    if dark:
        rgb = rgb * np.array((0.34, 0.40, 0.50), dtype=np.float32)
    return rgb


def water(shore: np.ndarray, z: int, x: int, y: int, size: int, dark: bool) -> np.ndarray:
    """The water's colours: lighter at the shore (`shore`: pixels from land, no more than the tile knows round it), deep blue away from it, a light swell."""
    n = 2 ** z
    c = (np.arange(size) + 0.5) / size
    X, Y = np.meshgrid((x + c) / n * EARTH, (y + c) / n * EARTH)
    px = EARTH / (n * size)
    deep = _step(shore, 0, 48) ** 0.6
    rgb = _mix(np.broadcast_to(np.array((98, 158, 164), dtype=np.float32), shore.shape + (3,)), (30, 74, 108), deep)
    rgb = rgb * (0.94 + 0.12 * rough(X, Y, 2600, 91, px, 3))[..., None]
    if px < 14:
        warp = rough(X, Y, 300, 95, px, 3) * 120
        rgb = rgb * (1 + 0.022 * np.sin((X * 0.5 + Y * 0.86 + warp) * 2 * math.pi / 46) + 0.018 * (rough(X, Y, 34, 97, px, 2) - 0.5))[..., None]
        rgb = _mix(rgb, (226, 234, 230), np.exp(-shore * px / 9.0) * 0.55)
    return rgb * np.array((0.34, 0.42, 0.55), dtype=np.float32) if dark else rgb
