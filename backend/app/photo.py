"""A real photo of the ground that is ALREADY on this computer - the person's own MBTiles in *My maps*, or satellite tiles kept
from before - laid over the drawn ground by itself where it covers the place. Nothing here asks the network, ever.

A tile comes back with soft edges: where the photo's cover ends it fades into the ground under it, over a third of a tile. Closer
than the photo's last level, that level is enlarged."""
import io
import os
import time
from typing import Dict, List, Optional, Tuple

import numpy as np

from app import mymaps, tiles

KEPT = "satellite"
UP = 5                                # how many levels a photo is enlarged past its last one
_seen: Dict[str, object] = {"at": 0.0, "src": []}


def sources() -> List[Tuple[str, int, int]]:
    """The photos there are, the person's own first: (layer, its first level, its last). Read again every few seconds."""
    if time.time() - float(_seen["at"]) < 5:                       # type: ignore[arg-type]
        return _seen["src"]                                        # type: ignore[return-value]
    out: List[Tuple[str, int, int]] = []
    for m in mymaps._maps():
        if m.get("kind") == "mbtiles" and m.get("format") in ("jpg", "jpeg", "webp") and os.path.isfile(str(m.get("path"))):      # (a drawn map is png)
            out.append((mymaps.PREFIX + m["id"], int(m.get("minzoom") or 0), int(m.get("maxzoom") or 18)))
    folder = os.path.join(tiles.CACHE, KEPT)
    try:
        zs = sorted(int(z) for z in os.listdir(folder) if z.isdigit())
        if zs:
            out.append((KEPT, max(zs[0], 11), zs[-1]))             # (from far, a few kept tiles are only patches)
    except OSError:
        pass
    _seen.update(at=time.time(), src=out)
    return out


def _raw(src: str, z: int, x: int, y: int) -> Optional[bytes]:
    from app import mapimage
    n = 2 ** z
    if not (0 <= y < n):
        return None
    if src == KEPT and os.path.isfile(os.path.join(tiles.CACHE, KEPT, str(z), str(x % n), f"{y}.jpg.nodata")):
        return None
    return mapimage._cached_online(src, z, x % n, y)


def _level(src: str, z0: int, z1: int, z: int, x: int, y: int) -> Optional[int]:
    """The closest level that has a picture of this tile, or None."""
    for q in range(min(z, z1), max(z0, z - UP) - 1, -1):
        if _raw(src, q, x >> (z - q), y >> (z - q)):
            return q
    return None


def find(z: int, x: int, y: int) -> Optional[Tuple[str, int]]:
    for src, z0, z1 in sources():
        if z >= z0:
            q = _level(src, z0, z1, z, x, y)
            if q is not None:
                return src, q
    return None


def tile(z: int, x: int, y: int, dark: bool = False) -> Optional[Tuple[np.ndarray, str]]:
    """(256 x 256 RGBA, the layer it is from), or None where there is no photo."""
    got = find(z, x, y)
    if got is None:
        return None
    from PIL import Image
    src, q = got
    up = z - q
    X, Y, f = x >> up, y >> up, 2 ** up
    try:
        im = Image.open(io.BytesIO(_raw(src, q, X, Y) or b"")).convert("RGB")
    except OSError:
        return None
    w, h = im.size
    ox, oy = x - X * f, y - Y * f
    box = (ox * w / f, oy * h / f, (ox + 1) * w / f, (oy + 1) * h / f)
    rgb = np.asarray(im.resize((256, 256), Image.Resampling.BICUBIC, box=box))
    if dark:
        rgb = (rgb * 0.62).astype(np.uint8)
    # towards a side with no picture the photo fades; a corner by its own tile
    c = (np.arange(256) + 0.5) / 256
    u, v = (ox + c) / f, (oy + c) / f                              # where in the photo's own tile
    ramp = lambda d: np.clip(d / 0.34, 0, 1) ** 2 * (3 - 2 * np.clip(d / 0.34, 0, 1))      # noqa: E731
    gone = {(i, j): _raw(src, q, X + i, Y + j) is None for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j}
    a = np.ones((256, 256))
    for (i, j), no in gone.items():
        if not no:
            continue
        dx = u if i < 0 else 1 - u if i > 0 else np.zeros(256)
        dy = v if j < 0 else 1 - v if j > 0 else np.zeros(256)
        a = np.minimum(a, ramp(np.hypot(dx[None, :], dy[:, None])))
    return np.dstack([rgb, np.round(a * 255).astype(np.uint8)]), src


def png(z: int, x: int, y: int, dark: bool = False) -> Optional[bytes]:
    from PIL import Image
    got = tile(z, x, y, dark)
    if got is None:
        return None
    buf = io.BytesIO()
    Image.fromarray(got[0], "RGBA").save(buf, "WEBP", quality=86)
    return buf.getvalue()


def over(ground: bytes, z: int, x: int, y: int, dark: bool = False) -> Tuple[bytes, Optional[str]]:
    """A drawn tile with the photo over it, for a picture or a page (and the photo's layer, for its credit)."""
    got = tile(z, x, y, dark)
    if got is None:
        return ground, None
    from PIL import Image
    g = np.asarray(Image.open(io.BytesIO(ground)).convert("RGB").resize((256, 256)), dtype=np.float32)
    a = got[0][..., 3:].astype(np.float32) / 255
    buf = io.BytesIO()
    Image.fromarray((got[0][..., :3] * a + g * (1 - a)).astype(np.uint8), "RGB").save(buf, "JPEG", quality=88)
    return buf.getvalue(), got[1]


def covers(lat: float, lon: float) -> Optional[str]:
    """The photo that shows a place from near, or None."""
    import math
    for z in (17, 15, 13):
        n = 2 ** z
        x, y = int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(max(-85.0, min(85.0, lat))))) / math.pi) / 2 * n)
        got = find(z, x, y)
        if got:
            return got[0]
    return None
