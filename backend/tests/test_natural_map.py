"""WA-11: the offline landscape - drawn from the bundled data, the same place the same everywhere, no seams, and said to be drawn."""
import io
import os
import sys

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import basemap, mapimage, natural, tiles  # noqa: E402

pytestmark = pytest.mark.skipif(not basemap.available(), reason="no basemap data")


def _tile(z, x, y, style="offline_land"):
    return np.asarray(Image.open(io.BytesIO(basemap.render_tile(style, z, x, y))).convert("RGB"), dtype=float)


def _at(lat, lon, z):
    n = 2 ** z
    return int((lon + 180) / 360 * n), int((1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * n)


@pytest.mark.parametrize("lat, lon, z", [(32.75, 35.25, 14), (32.75, 35.25, 16), (32.83, 34.9, 11), (32.9, 34.6, 12), (30.6, 34.8, 13)])
def test_tiles_meet_without_a_seam(lat, lon, z):
    x, y = _at(lat, lon, z)
    a, b, c = _tile(z, x, y), _tile(z, x + 1, y), _tile(z, x, y + 1)
    for side, inside in ((np.abs(a[:, -1] - b[:, 0]), np.abs(np.diff(a, axis=1))), (np.abs(a[-1] - c[0]), np.abs(np.diff(a, axis=0)))):
        assert side.mean() < 2.0 * inside.mean() + 3, (side.mean(), inside.mean())


def test_the_colours_are_where_they_belong():
    green, desert, sea = (_tile(13, *_at(*p, 13)).mean(axis=(0, 1)) for p in ((32.75, 35.25), (30.6, 34.8), (32.6, 34.3)))
    assert green[1] > green[0] > green[2] and desert[0] > desert[1] > desert[2] and sea[2] > sea[1] > sea[0]
    dry = natural.dryness(np.array([23.0, 51.5, 30.0, 32.8]), np.array([5.0, 0.0, 35.0]))
    assert dry[0, 0] == 1 and dry[1, 1] == 0 and dry[2, 2] == 1 and dry[3, 2] < 0.05      # Sahara, London, Negev, Galilee


def test_the_same_place_every_time_and_dark_is_darker():
    x, y = _at(32.08, 34.79, 15)
    assert basemap.render_tile("offline_land", 15, x, y) == basemap.render_tile("offline_land", 15, x, y)
    assert _tile(15, x, y, "offline_land_dark").mean() < 0.6 * _tile(15, x, y).mean()


def test_it_goes_closer_than_the_data_and_never_to_the_network(monkeypatch):
    monkeypatch.setattr(tiles, "network_allowed", lambda: (_ for _ in ()).throw(AssertionError("asked the network")))
    x, y = _at(32.75, 35.25, 17)
    assert tiles.addressable("offline_land", 17, x, y) and tiles.tile("offline_land", 17, x, y)
    assert not tiles.addressable("offline_topo", 17, x, y)
    data, src = mapimage.tile_bytes("land", False, 14, *_at(32.75, 35.25, 14))
    assert data and src == "land"


def test_a_report_says_it_is_drawn():
    assert mapimage.attribution("land").startswith("Drawn landscape, not a photo")
    assert mapimage.attribution_in(mapimage.attribution("land"), "he").startswith("נוף מצויר, לא תצלום")
