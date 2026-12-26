"""A real photo already on this computer lies over the drawn ground by itself, with soft edges - and nothing is ever fetched for it."""
import io
import os
import sqlite3
import sys

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import basemap, mapimage, mymaps, photo, prefs, tiles  # noqa: E402

pytestmark = pytest.mark.skipif(not basemap.available(), reason="no basemap data")
Z = 14


def _at(lat, lon, z=Z):
    n = 2 ** z
    return int((lon + 180) / 360 * n), int((1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * n)


@pytest.fixture()
def ortho(tmp_path, monkeypatch):
    """An orthophoto of 2 x 2 tiles at level 14, jpg: magenta, so it is known where it lies."""
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path))
    monkeypatch.setattr(tiles, "CACHE", str(tmp_path / "tiles"))
    monkeypatch.setattr(tiles, "network_allowed", lambda: (_ for _ in ()).throw(AssertionError("asked the network")))
    x, y = _at(32.75, 35.25)
    p = tmp_path / "field.mbtiles"
    con = sqlite3.connect(p)
    con.execute("CREATE TABLE metadata (name TEXT, value TEXT)")
    con.execute("CREATE TABLE tiles (zoom_level INT, tile_column INT, tile_row INT, tile_data BLOB)")
    con.executemany("INSERT INTO metadata VALUES (?, ?)", [("name", "My field"), ("format", "jpg"), ("minzoom", "14"), ("maxzoom", "14")])
    buf = io.BytesIO()
    Image.new("RGB", (256, 256), (230, 40, 220)).save(buf, "JPEG")
    for i in (0, 1):
        for j in (0, 1):
            con.execute("INSERT INTO tiles VALUES (14, ?, ?, ?)", (x + i, 2 ** 14 - 1 - (y + j), buf.getvalue()))
    con.commit()
    con.close()
    mymaps.add("mbtiles", str(p))
    photo._seen["at"] = 0.0
    yield x, y
    photo._seen["at"] = 0.0


def test_it_is_found_and_its_edge_is_soft(ortho):
    x, y = ortho
    assert photo.covers(32.75, 35.25).startswith("my:") and photo.covers(31.0, 34.0) is None
    a = np.asarray(Image.open(io.BytesIO(photo.png(14, x, y))).convert("RGBA"))[..., 3].astype(int)
    assert a[128, 2] < 20 and a[2, 128] < 20 and a[128, 253] == 255 and a[253, 128] == 255              # out to the west and north, whole inside
    assert np.abs(np.diff(a[128])).max() < 12                                                         # no step
    assert photo.png(14, x + 2, y) is None and photo.png(13, x // 2, y // 2) is None


def test_closer_than_its_last_level_it_is_enlarged_and_meets_itself(ortho):
    x, y = ortho
    a, b = (np.asarray(Image.open(io.BytesIO(photo.png(16, 4 * x + i, 4 * y + 6))).convert("RGBA")).astype(int) for i in (0, 1))
    assert np.abs(a[:, -1, 3] - b[:, 0, 3]).max() <= 6
    assert photo.png(14 + photo.UP + 1, x << 6, y << 6) is None


def test_a_picture_for_a_report_has_it_and_says_whose_it_is(ortho):
    x, y = ortho
    data, src = mapimage.tile_bytes("land+photo", False, 14, x + 1, y + 1)
    mid = np.asarray(Image.open(io.BytesIO(data)).convert("RGB"))[100:140, 60:100].mean(axis=(0, 1))
    assert src.startswith("land+my:") and mid[0] > 200 and mid[1] < 80
    assert mapimage.tile_bytes("land+photo", False, 14, x + 5, y)[1] == "land" and mapimage.tile_bytes("land", False, 14, x + 1, y + 1)[1] == "land"
    assert mapimage.max_zoom("land+photo") == mapimage.max_zoom("land")


def test_the_drawn_tiles_kept_on_the_disk_have_a_limit(ortho, monkeypatch):
    folder = os.path.join(tiles.CACHE, "offline_land-old", "3", "1")
    os.makedirs(folder)
    for k in range(10):
        with open(os.path.join(folder, f"{k}.jpg"), "wb") as f:
            f.write(b"x" * 1000)
        os.utime(os.path.join(folder, f"{k}.jpg"), (1000 + k, 1000 + k))
    monkeypatch.setattr(tiles, "DRAWN_MAX", 5000)
    monkeypatch.setitem(tiles._drawn, "n", 400)
    tiles._tidy_drawn()
    left = sorted(os.listdir(folder))
    assert len(left) == 4 and left == ["6.jpg", "7.jpg", "8.jpg", "9.jpg"]                             # the oldest went


def test_a_map_filling_up_leaves_the_app_answering(ortho, monkeypatch):
    """Thirty tiles asked for at once: something else that needs a thread of the common pool is answered at once (it waited 8 s and more)."""
    import asyncio
    import time

    from app.routes.maps import map_tile
    monkeypatch.setattr(basemap, "render_tile", lambda *a, **k: time.sleep(0.15) or b"x")

    async def both():
        many = [asyncio.create_task(map_tile("offline_land", 12, 2400 + k, 1600, hd=1)) for k in range(30)]
        await asyncio.sleep(0.05)
        t = time.monotonic()
        await asyncio.to_thread(lambda: None)
        took = time.monotonic() - t
        await asyncio.gather(*many)
        return took
    assert asyncio.run(both()) < 0.5 and tiles.PENS <= 4
