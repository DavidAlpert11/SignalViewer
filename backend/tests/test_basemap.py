"""The offline map: tiles drawn from bundled data, correct water / land, names in Hebrew."""
import io
import math
import os
import shutil
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402

import numpy as np  # noqa: E402
from app import basemap  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)
pytestmark = pytest.mark.skipif(not basemap.available(), reason="offline map data not built")
WATER = basemap._WATER[False]                  # M5: the light map's water (the look's own colour)


def _tile_xy(lat, lon, z):
    n = 2 ** z
    x = (lon + 180) / 360 * n
    y = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def _pixel(lat, lon, z):
    """Colour of the offline map at a place."""
    from PIL import Image
    fx, fy = _tile_xy(lat, lon, z)
    x, y = int(fx), int(fy)
    img = Image.open(io.BytesIO(basemap.render_tile("offline_topo", z, x, y))).convert("RGB")
    return img.getpixel((min(255, int((fx - x) * 256)), min(255, int((fy - y) * 256))))


def _is_water(c):
    return all(abs(a - b) <= 12 for a, b in zip(c, WATER))


@pytest.mark.parametrize("name,lat,lon,z,water", [
    ("Mediterranean off Tel Aviv", 32.10, 34.60, 10, True),
    ("Jerusalem", 31.77, 35.21, 10, False),
    ("Dead Sea (a lake below sea level)", 31.50, 35.48, 10, True),
    ("Jericho (land below sea level)", 31.86, 35.45, 10, False),
    ("Kinneret", 32.82, 35.59, 11, True),
    ("Gulf of Eilat", 29.40, 34.92, 10, True),
    ("Negev", 30.60, 34.80, 9, False),
    ("Atlantic (world layer)", 40.0, -40.0, 3, True),
    ("Sahara (world layer)", 24.0, 12.0, 4, False),
])
def test_water_and_land_where_they_are(name, lat, lon, z, water):
    assert _is_water(_pixel(lat, lon, z)) == water, name


def test_tiles_are_served_and_kept(tmp_path, monkeypatch):
    from app import tiles
    monkeypatch.setattr(tiles, "CACHE", str(tmp_path))
    r = client.get("/api/tiles/offline_topo/9/305/209")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg" and len(r.content) > 2000
    kept = [os.path.join(d, f) for d, _s, fs in os.walk(tmp_path) for f in fs]
    assert len(kept) == 1 and kept[0].endswith(os.path.join("9", "305", "209.jpg"))
    assert client.get("/api/tiles/offline_topo_dark/9/305/209").status_code == 200
    assert client.get("/api/tiles/offline_topo/19/0/0").status_code == 404       # beyond what is drawn


def test_places_have_hebrew_names():
    p = client.get("/api/basemap/places").json()
    by_he = {x["h"]: x for x in p["places"] if x["h"]}
    for he in ("ירושלים", "חיפה", "באר שבע"):
        assert he in by_he, he
    assert any(x.get("a") for x in p["places"])                                  # airports too
    assert "OpenStreetMap" in p["attribution"]


def test_more_area_packs_are_picked_up(tmp_path, monkeypatch):
    """A pack folder (pack.json + dem*.npz + vectors.json.gz) adds detail where it covers; a folder
    without a valid pack.json is skipped."""
    import gzip
    import json
    import numpy as np
    data = tmp_path / "data"
    (data / "packs" / "testland").mkdir(parents=True)
    (data / "packs" / "broken").mkdir()
    for f in os.listdir(basemap.DATA):                       # the real world data next to the pack
        if not os.path.isdir(os.path.join(basemap.DATA, f)):
            try:
                os.symlink(os.path.join(basemap.DATA, f), data / f)
            except OSError:          # Windows: symlinks need admin rights or Developer Mode
                shutil.copy(os.path.join(basemap.DATA, f), data / f)
    # a 1000 m plateau in the open sea (33.0-33.2 N, 30.0-30.2 E) with one main road across it
    b = [33.0, 30.0, 33.2, 30.2]
    np.savez_compressed(data / "packs" / "testland" / "dem.npz", h=np.full((161, 161), 1000, dtype=np.int16),
                        bounds=np.array(b, dtype=np.float64), step=np.float64(0.00125))
    road = [[int(v * 1e5) for v in pt] for pt in ((30.0, 33.1), (30.2, 33.1))]
    with gzip.open(data / "packs" / "testland" / "vectors.json.gz", "wt", encoding="utf-8") as f:
        json.dump({"roads": [{"k": 1, "c": [c for pt in road for c in pt]}], "places": [{"x": 30.1, "y": 33.1, "n": "Testville", "h": "בדיקה", "k": 1, "p": 500000}],
                   "airports": [], "runways": []}, f)
    (data / "packs" / "testland" / "pack.json").write_text(json.dumps({"name": "testland", "bounds": b}))
    (data / "packs" / "broken" / "pack.json").write_text("{ not json")
    monkeypatch.setattr(basemap, "DATA", str(data))
    monkeypatch.setattr(basemap, "_grids", None)
    monkeypatch.setattr(basemap, "_layers", None)
    assert [p["name"] for p in basemap._packs()] == ["israel", "testland"]
    assert abs(float(basemap.ground_at(np.array([33.1]), np.array([30.1]))[0]) - 1000) < 1
    assert any(p["n"] == "Testville" and p["h"] == "בדיקה" for p in basemap.places()["places"])
    # the road is drawn where the pack says, at zoom 11: lighter than the ground beside it
    from PIL import Image
    fx, fy = _tile_xy(33.1, 30.1, 11)
    img = np.asarray(Image.open(io.BytesIO(basemap.render_tile("offline_topo", 11, int(fx), int(fy)))).convert("RGB")).astype(int)
    row = int((fy - int(fy)) * 256)
    band, beside = img[max(0, row - 3):row + 4].sum(axis=2), np.median(img[max(0, row - 30):max(0, row - 10)].sum(axis=2))
    assert np.median(band.max(axis=0)) > beside + 12


@pytest.mark.parametrize("style", ["offline_topo", "offline_topo_dark"])
@pytest.mark.parametrize("z", [9, 11, 13, 15, 17, 18])
def test_the_drawings_lines_are_quieter_than_the_data(monkeypatch, style, z):
    """The manager on the first pictures (M2): an orange band was the strongest thing on them, in the hue of the second track and of the large error.
    A line of the drawing has no hue of its own, is near the ground's brightness, still seen, and from near it stays a line - here as the same tile
    with and without its lines. Places: the road along the Kinneret, a city, an airport."""
    from PIL import Image
    seen = 0
    for lat, lon in ((32.7845, 35.6405), (32.0735, 34.7905), (32.005, 34.885)):
        x, y = (int(v) for v in _tile_xy(lat, lon, z))
        read = lambda: np.asarray(Image.open(io.BytesIO(basemap.render_tile(style, z, x, y, size=512))).convert("RGB")).astype(int)      # noqa: E731
        real = basemap._visible
        whole = read()
        monkeypatch.setattr(basemap, "_visible", lambda name, *a: [] if name in ("ne_roads", "osm_roads", "osm_runways") else real(name, *a))
        ground = read()
        monkeypatch.setattr(basemap, "_visible", real)
        diff = np.abs(whole - ground).max(axis=2)
        line = diff > 8
        if line.sum() < 200:
            continue
        seen += 1
        assert np.percentile(np.ptp(whole[line], axis=1), 95) <= 26, "a hue of its own"
        assert np.percentile(diff[line], 95) <= 48 and np.percentile(diff[line], 90) >= 12, "as quiet as the ground, and seen"
        if z >= 15:                                             # no square of it is all line: 14 px at most, of a tile shown about as large
            whole_squares = np.lib.stride_tricks.sliding_window_view(line, (18, 18))[::3, ::3].all(axis=(2, 3))
            assert not whole_squares.any(), "a field, not a line"
    assert seen >= 1


def test_the_world_outline_is_not_drawn_where_the_detailed_grid_covers_the_tile(monkeypatch):
    """The outline of a continent was filled for every tile and then overwritten by the detailed heights - almost half of
    a report's map (the first preview of the ballistics report took a minute). Outside that grid it still makes the coast."""
    asked, real = [], basemap._visible
    monkeypatch.setattr(basemap, "_visible", lambda name, *a: asked.append(name) or real(name, *a))

    def drawn(z, lat, lon):
        asked.clear()
        n = 2 ** z
        assert basemap.render_tile("offline_topo", z, int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n))
        return "ne_land" in asked
    assert not drawn(12, 32.7, 34.9) and not drawn(12, 32.7, 34.45)          # Israel: land and sea
    assert drawn(7, 41.4, 2.2) and drawn(4, 32.7, 34.9)                      # Barcelona; a tile wider than the detailed grid


def test_the_grounds_tiles_meet_without_a_crack():
    """From near, two tiles of the 3D ground ended up to a metre apart at their common edge: the sky was seen between them."""
    for lat, lon, z in ((32.785, 35.647, 16), (32.785, 35.647, 19), (47.4, 8.5, 14), (45.95, 7.6, 11), (0.0, 25.0, 9)):
        n = 2 ** z
        x, y = int((lon + 180) / 180 * n), int((90 - lat) / 180 * n)
        a, b, c = (np.frombuffer(basemap.terrain_tile(z, *q), dtype=np.float32).reshape(65, 65) for q in ((x, y), (x + 1, y), (x, y + 1)))
        assert np.abs(a[:, -1] - b[:, 0]).max() < 0.02 and np.abs(a[-1] - c[0]).max() < 0.02, z
