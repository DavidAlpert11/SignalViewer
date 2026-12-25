"""The map as realistic as it can be, offline (owner, 2026-12-25): a sky with its horizon behind the ground, a photo that is on this
computer already used by itself, no badge about the computer - and nothing asked of the internet by itself.

    python -m pytest tests/e2e/test_real_ground.py -q
"""
import io
import os
import sqlite3

import pytest

pytest.importorskip("playwright.sync_api")
from PIL import Image  # noqa: E402
from test_features import S, env, map_drawn, open_files, pg  # noqa: E402,F401


def _mbtiles(path, lat, lon, z=14, n=6):
    """A magenta orthophoto of n x n tiles round a place."""
    import math
    N = 2 ** z
    x, y = int((lon + 180) / 360 * N) - n // 2, int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * N) - n // 2
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE metadata (name TEXT, value TEXT)")
    con.execute("CREATE TABLE tiles (zoom_level INT, tile_column INT, tile_row INT, tile_data BLOB)")
    con.executemany("INSERT INTO metadata VALUES (?, ?)", [("name", "My field"), ("format", "jpg")])
    b = io.BytesIO()
    Image.new("RGB", (256, 256), (230, 40, 220)).save(b, "JPEG")
    con.executemany("INSERT INTO tiles VALUES (?, ?, ?, ?)", [(z, x + i, N - 1 - y - j, b.getvalue()) for i in range(n) for j in range(n)])
    con.commit()
    con.close()


@pytest.fixture()
def flown(pg):
    pg.outside = []
    pg.on("request", lambda r: pg.outside.append(r.url) if "127.0.0.1" not in r.url and not r.url.startswith(("data:", "blob:")) else None)
    with open(os.path.join(pg.env["data"], "f.csv"), "w") as f:
        f.write("t,A.lat,A.lon,A.alt,A.yaw\n" + "".join(f"{k},{32.75 + k * 5e-5:.6f},{35.25 + k * 5e-5:.6f},{420 + k * .2:.1f},45\n" for k in range(200)))
    open_files(pg, "f.csv")
    pg.evaluate("""(() => { const s = window.__sv.state(), r = s.runs[0].id, ws = structuredClone(s.ws), p = ws.tabs[0].plots[0];
      Object.assign(p, { mode: '3d', signals: [], showReadout: false, objects: [{ id: 'A', name: 'A', kind: 'uav', color: '#1F6FC5', trail: true, lat: r + '/A.lat', lon: r + '/A.lon', alt: r + '/A.alt', yaw: r + '/A.yaw' }] });
      window.__sv.setState({ geoBase: 'land', ws }); })()""")
    map_drawn(pg, "A")
    return pg


def _pixels(pg):
    pg.wait_for_function("window.__svGlobe.widget.scene.globe.tilesLoaded", timeout=240000)
    pg.wait_for_timeout(800)
    return Image.open(io.BytesIO(pg.locator(".globe3d-host").screenshot())).convert("RGB")


def _magenta(im):
    n = sum(1 for r, g, b in im.resize((120, 80)).getdata() if r > 120 and b > 110 and g < 0.55 * r)
    return n / 9600


def test_a_sky_behind_the_ground_and_nothing_asked_of_the_internet(flown):
    pg = flown
    pg.locator(".g3-cam-side").click()
    pg.wait_for_timeout(1500)
    im = _pixels(pg)
    w, h = im.size
    r, g, b = im.getpixel((w - 200, 60))
    assert b > r + 25 and b > 150, (r, g, b)                                       # a blue sky (it was a white pane)
    y = float(pg.evaluate("document.querySelector('.globe3d-host').style.getPropertyValue('--horizon')").rstrip("px"))
    assert 0 < y < h / 2
    pg.locator(".g3-cam-above").click()
    pg.wait_for_function("parseFloat(document.querySelector('.globe3d-host').style.getPropertyValue('--horizon')) < 0", timeout=20000)
    assert pg.locator(".globe3d-light").count() == 0                               # nothing about the computer over the map ...
    if pg.locator(".globe3d.light-mode").count():
        pg.locator(".map-layers-btn").click()
        assert "without a graphics card" in pg.locator(".ml-light").inner_text()     # ... it is said where the map is chosen
    assert pg.outside == [], pg.outside


def test_a_photo_already_on_this_computer_is_used_by_itself(flown, tmp_path):
    pg = flown
    layers = "window.__svGlobe.widget.scene.imageryLayers.length"
    assert pg.evaluate(layers) == 1 and _magenta(_pixels(pg)) < 0.01                 # the landscape alone, its borders in it
    p = str(tmp_path / "field.mbtiles")
    _mbtiles(p, 32.755, 35.255)
    pg.evaluate("(p) => fetch('/api/mymaps', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ kind: 'mbtiles', path: p }) })", p)
    pg.wait_for_timeout(5200)                                                        # (what there is, is read again every few seconds)
    pg.evaluate("window.__sv.setState({ geoBase: 'auto' })")
    pg.evaluate("window.__sv.setState({ geoBase: 'land' })")
    pg.wait_for_function(f"{layers} === 2", timeout=20000)
    pg.locator(".g3-cam-above").click()
    pg.wait_for_timeout(1500)
    assert _magenta(_pixels(pg)) > 0.25
    pg.locator(".map-layers-btn").click()
    pg.locator(".ml-photo input").uncheck()
    pg.wait_for_function(f"{layers} === 1", timeout=20000)
    assert S(pg, "s.geoPhoto") is False and pg.outside == [], pg.outside
