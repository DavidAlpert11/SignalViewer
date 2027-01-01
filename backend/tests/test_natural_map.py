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


def _tile(z, x, y, style="offline_land", **kw):
    return np.asarray(Image.open(io.BytesIO(basemap.render_tile(style, z, x, y, **kw))).convert("RGB"), dtype=float)


def _at(lat, lon, z):
    n = 2 ** z
    return int((lon + 180) / 360 * n), int((1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * n)


@pytest.mark.parametrize("lat, lon, z", [(32.75, 35.25, 14), (32.75, 35.25, 16), (32.83, 34.9, 11), (32.9, 34.6, 12), (30.6, 34.8, 13)])
def test_tiles_meet_without_a_seam(lat, lon, z):
    x, y = _at(lat, lon, z)
    a, b, c = _tile(z, x, y), _tile(z, x + 1, y), _tile(z, x, y + 1)
    for side, inside in ((np.abs(a[:, -1] - b[:, 0]), np.abs(np.diff(a[:, -16:], axis=1))), (np.abs(a[-1] - c[0]), np.abs(np.diff(a[-16:], axis=0)))):
        assert side.mean() < 2.0 * inside.mean() + 3, (side.mean(), inside.mean())


@pytest.mark.parametrize("lat, lon, z", [(47.4, 8.5, 13), (45.95, 7.6, 11), (26.5, 8.0, 12), (30.9, 31.1, 12), (22.0, 90.0, 10), (36.4, 25.43, 15), (36.41, 25.52, 12), (-3.2, -60.2, 15), (64.4, -17.3, 9)])
def test_no_seam_anywhere_on_earth_at_the_maps_own_sharpness(lat, lon, z):
    x, y = _at(lat, lon, z)
    a, b = _tile(z, x, y, size=512), _tile(z, x + 1, y, size=512)
    assert a.shape == (512, 512, 3)
    side, inside = np.abs(a[:, -1] - b[:, 0]), np.abs(np.diff(a, axis=1))
    assert side.mean() < 1.7 * inside.mean() + 3, (side.mean(), inside.mean())


def test_the_colours_are_where_they_belong():
    green, desert, sea = (_tile(13, *_at(*p, 13)).mean(axis=(0, 1)) for p in ((32.75, 35.25), (30.6, 34.8), (32.6, 34.3)))
    assert green[1] > green[0] > green[2] and desert[0] > desert[1] > desert[2] and sea[2] > sea[1] > sea[0]
    forest, sahara, snow, deep, shoal = (_tile(z, *_at(*p, z)).mean(axis=(0, 1)) for p, z in
                                         (((-3.2, -60.2), 12), ((26.5, 8.0), 12), ((45.93, 7.85), 13), ((20.0, -40.0), 9), ((24.5, -77.8), 9)))
    assert forest[1] > forest[0] + 15 and forest.mean() < 80 and sahara[0] > sahara[2] + 50 and snow.min() > 165
    assert deep.mean() < 90 and shoal[1] > deep[1] + 25                                   # the Atlantic's deep, the Bahamas' bank


def test_it_is_never_a_tile_enlarged():
    """From 300 km to 30 m above it there is always something as fine as a pixel (the drawing's tiles past 14 were a blur)."""
    for z in (9, 13, 17, 20):
        a = _tile(z, *_at(32.6, 35.3, z), size=512).mean(axis=2)
        assert np.abs(np.diff(a, axis=1)).mean() > 0.6, z


def test_towns_and_roads_only_where_the_data_has_them():
    """A town's pale roofs are in Paris; nowhere in the Sahara or the Amazon - and the ice of the data's pale towns never lies in Paris."""
    paris = _tile(12, *_at(48.86, 2.35, 12), size=512)
    assert paris.std(axis=2).mean() < 26 and (paris.min(axis=2) > 205).mean() < 0.02
    assert _tile(12, *_at(-3.9, -63.5, 12), size=512).std(axis=2).mean() > 14


def test_a_morning_is_lit_from_the_east():
    z, (x, y) = 13, _at(30.6, 34.8, 13)
    d = _tile(z, x, y).mean(axis=2) - _tile(z, x, y, east=True).mean(axis=2)
    rises = np.gradient(basemap._heights(z, x, y, 256)[0], axis=1)                        # to the east: a slope that faces west
    assert np.corrcoef(d.ravel(), rises.ravel())[0, 1] > 0.6 and abs(d.mean()) < 14


def test_the_finer_heights_agree_with_the_coarse_and_stay_out_of_memory():
    basemap._load()
    fine = next(g for g in basemap._grids if g["name"] == "world_fine")["h"]
    la, lo = np.array([45.95, 27.99, 0.0, -25.0]), np.array([7.6, 86.92, 25.0, 130.0])
    h = basemap.ground_at(la, lo, fetch=False)
    assert h[0] > 2300 and h[1] > 5500 and 200 < h[2] < 900 and 200 < h[3] < 1000
    basemap._sample_grid(np.linspace(60, -60, 300), np.linspace(-170, 170, 300), 0.09)       # many squares asked for
    assert len(fine.mem) <= fine.KEEP and sum(v.nbytes for v in fine.mem.values()) < 4_000_000


def test_the_grounds_data_is_small():
    new = ("dem_fine.bin", "cover.webp", "cover_red.webp", "vectors_cover.json.gz")
    size = {f: os.path.getsize(os.path.join(basemap.DATA, f)) / 1e6 for f in new}
    assert sum(size.values()) < 20, size


def test_the_same_place_every_time_and_dark_is_darker():
    x, y = _at(32.08, 34.79, 15)
    assert basemap.render_tile("offline_land", 15, x, y) == basemap.render_tile("offline_land", 15, x, y)
    assert _tile(15, x, y, "offline_land_dark").mean() < 0.6 * _tile(15, x, y).mean()


def test_it_goes_closer_than_the_data_and_never_to_the_network(monkeypatch):
    monkeypatch.setattr(tiles, "network_allowed", lambda: (_ for _ in ()).throw(AssertionError("asked the network")))
    x, y = _at(32.75, 35.25, 20)
    assert tiles.addressable("offline_land", 20, x, y) and tiles.tile("offline_land", 20, x, y, size=512)
    assert tiles.addressable("offline_topo", 18, *_at(32.75, 35.25, 18)) and not tiles.addressable("offline_topo", 19, *_at(32.75, 35.25, 19))
    data, src = mapimage.tile_bytes("land", False, 14, *_at(32.75, 35.25, 14))
    assert data and src == "land"


def test_a_report_says_it_is_drawn():
    assert mapimage.attribution("land").startswith("Drawn landscape, not a photo")
    assert mapimage.attribution_in(mapimage.attribution("land"), "he").startswith("נוף מצויר, לא תצלום")


def test_from_near_nothing_made_up_can_be_taken_for_real(monkeypatch):
    """Fields and blocks are parcels of made-up land: a texture from a distance, fading as one comes near, not there at all from near."""
    from app import natural
    asked, own = [], natural.parcels
    monkeypatch.setattr(natural, "parcels", lambda *a: asked.append(1) or own(*a))
    for at, gone in (((31.80, 35.21), 18), ((32.6, 35.3), 17), ((47.4, 8.5), 18)):          # (a town's streets go last)
        for z, some in ((14, True), (gone, False), (19, False)):
            asked.clear()
            _tile(z, *_at(*at, z), size=512)
            assert bool(asked) == some, (at, z)
    steps = [1 - natural.fade(px, 5.0, 0.7) for px in (4.0, 2.0, 1.0)]                    # three levels: it fades, no style flips between two
    assert steps == sorted(steps, reverse=True) and max(-np.diff(steps)) < 0.7


def test_a_town_is_calm_and_as_bright_from_near_as_from_far():
    for at in ((47.4, 8.5), (36.1, -115.2)):
        means = [_tile(z, *_at(*at, z), size=512).mean() for z in (12, 13, 14, 15)]
        assert max(means) - min(means) < 14, means
        assert np.percentile(_tile(14, *_at(*at, 14), size=512), 99.9) < 205                          # no white roof


def test_the_sea_is_no_black_slab():
    assert _tile(12, *_at(20.0, -40.0, 12), size=512).mean() > 68


def test_a_town_reads_as_a_town_from_far_wherever_it_is():
    """A town in Israel, whose edge is ragged and whose streets are known, read as one; Zurich and Las Vegas, one outline each, were an empty
    plain. Its quarters and streets are a pattern (things of 50 - 500 m), and no roof stands out of it."""
    from scipy.ndimage import gaussian_filter
    for at in ((31.80, 35.21), (47.4, 8.5), (36.1, -115.2), (48.86, 2.35)):
        for z in (12, 13, 14):
            a = _tile(z, *_at(*at, z), size=512).mean(axis=2)
            m = 40075016.7 / 2 ** z / 512
            pattern = gaussian_filter(a, max(0.8, 30 / m)) - gaussian_filter(a, 400 / m)
            assert 3.0 < pattern.std() < 26, (at, z, pattern.std())
            assert np.percentile(a, 99.5) < 200, (at, z)
