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
from test_features import S, env, map_drawn, menu_item, open_files, pg, camera_rests, frames, until  # noqa: E402,F401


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
    frames(pg, 4)
    return Image.open(io.BytesIO(pg.locator(".globe3d-host").screenshot())).convert("RGB")


def _magenta(im):
    n = sum(1 for r, g, b in im.resize((120, 80)).getdata() if r > 120 and b > 110 and g < 0.55 * r)
    return n / 9600


def test_a_sky_behind_the_ground_and_nothing_asked_of_the_internet(flown):
    pg = flown
    pg.locator(".g3-cam-side").click()
    pg.wait_for_function("window.__svGlobe.widget.camera.pitch > -0.21", timeout=30000)
    camera_rests(pg)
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
    until(pg, "fetch('/api/photo/here?lat=32.755&lon=35.255').then((r) => r.json()).then((d) => !!d.src)", timeout=30000)   # (the server reads what there is every few seconds)
    pg.locator(".map-layers-btn").click()
    pg.locator(".ml-kinds .ml-card[data-base=auto] .ml-pick").click()                 # Map: the drawing, no photo over it, no caption
    pg.wait_for_function("window.__sv.state().geoBase === 'offline' && !document.querySelector('.ground-note')?.innerText.includes('Illustrated')")
    pg.locator(".ml-kinds .ml-card[data-base=land] .ml-pick").click()                 # Landscape
    pg.keyboard.press("Escape")
    pg.wait_for_function(f"{layers} === 2", timeout=20000)
    pg.locator(".g3-cam-above").click()
    pg.wait_for_function("window.__svGlobe.widget.camera.pitch < -1.55", timeout=30000)
    camera_rests(pg)
    assert _magenta(_pixels(pg)) > 0.25
    pg.locator(".map-layers-btn").click()
    pg.locator(".ml-photo input").uncheck()
    pg.wait_for_function(f"{layers} === 1", timeout=20000)
    assert S(pg, "s.geoPhoto") is False and pg.outside == [], pg.outside


def test_the_drawn_ground_says_so_on_every_picture_of_it(flown, tmp_path):
    """Three advisers, 2026-12-25: none of the pictures said that the houses are made up. On the map itself, in a clean picture, in the
    saved one, in Hebrew; not over the drawing."""
    pg = flown
    note = pg.locator(".ground-note")
    note.filter(has_text="Vehicles not to scale").wait_for(timeout=60000)      # (said once the vehicle is drawn)
    assert note.inner_text() == "Illustrated ground: houses, bridges, streets, fields, trees are not real · Vehicles not to scale"
    pg.evaluate("window.__sv.state().commit((ws) => { ws.tabs[0].plots[0].clean = true; return ws; })")
    assert note.is_visible()
    _pixels(pg)
    sizes = {}
    for base in ("land", "offline"):
        pg.evaluate("(b) => window.__sv.setState({ geoBase: b })", base)
        pg.wait_for_function("(on) => document.querySelector('.ground-note')?.innerText.includes('Illustrated') === on", arg=base == "land")
        out = str(tmp_path / f"{base}.png")
        pg.locator(".plot:has(.globe3d) .plot-more").click()
        menu_item(pg, "Save image")
        pg.locator(".dialog-foot input").fill(out)
        pg.locator(".dialog-foot .btn.primary").click()
        for _ in range(240):
            if os.path.exists(out):
                break
            pg.wait_for_timeout(250)
        pg.wait_for_timeout(300)
        im = Image.open(out).convert("RGB")
        w, h = im.size
        # (wide of the middle: over the drawing the line is only of the vehicles' size)
        row = im.crop((int(w * .36), h - 17, int(w * .42), h - 9)).convert('L')
        sizes[base] = (sum(v > 200 for v in row.getdata()) / (row.width * row.height), min(row.getdata()))
    assert sizes["land"][0] > 0.5 and sizes["land"][1] < 110 and sizes["offline"][1] > sizes["land"][1] + 40, sizes      # a light band with dark words on it
    pg.evaluate("window.__sv.setState({ geoBase: 'land', lang: 'he' })")
    pg.wait_for_function("document.querySelector('.ground-note')?.innerText.includes('קרקע מאוירת')")


def test_over_coarse_heights_no_bare_height_above_the_ground(pg):
    """In the Alps the app's own heights are 3.7 km apart: every readout over them says so. From far the globe's own answer under the
    mouse is a chord of its triangles, kilometres under the sea: the server's is shown."""
    with open(os.path.join(pg.env["data"], "f.csv"), "w") as f:
        f.write("t,A.lat,A.lon,A.alt,A.yaw\n" + "".join(f"{k},{46.6 + k * 5e-5:.6f},{8.0 + k * 5e-5:.6f},{4200 + k * .2:.1f},45\n" for k in range(200)))
    open_files(pg, "f.csv")
    pg.evaluate("""(() => { const s = window.__sv.state(), r = s.runs[0].id, ws = structuredClone(s.ws), p = ws.tabs[0].plots[0];
      Object.assign(p, { mode: '3d', signals: [], showReadout: true, objects: [{ id: 'A', name: 'A', kind: 'uav', color: '#1F6FC5', trail: true, lat: r + '/A.lat', lon: r + '/A.lon', alt: r + '/A.alt', yaw: r + '/A.yaw' }] });
      window.__sv.setState({ ws, cursor: { ...s.cursor, on: true, t1: 60 } }); })()""")
    map_drawn(pg, "A")
    pg.wait_for_selector(".globe3d-readout", timeout=60000)
    pg.wait_for_function("document.querySelector('.globe3d-readout')?.innerText.includes('above coarse terrain (3.7 km), approximate')", timeout=30000)
    assert "AGL" not in pg.locator(".globe3d-readout").inner_text()
    pg.evaluate("window.__sv.state().commit((ws) => { ws.tabs[0].plots[0].showProfile = true; return ws; })")
    pg.wait_for_function("document.querySelector('.hprof')?.innerText.includes('above coarse terrain (3.7 km)')", timeout=30000)
    box = pg.locator(".globe3d-host").bounding_box()
    pg.mouse.move(box["x"] + box["width"] * .6, box["y"] + box["height"] * .5)
    pg.wait_for_function("/ground ≈ .*\\(coarse terrain, 3\\.7 km\\)/.test(document.querySelector('.g3-readout')?.innerText || '')", timeout=30000)
    # over the sea off Tel Aviv, from very far: 0 m, whatever the globe's triangles say
    pg.evaluate("(() => { const { widget: w, Cesium: C } = window.__svGlobe; w.camera.setView({ destination: C.Cartesian3.fromDegrees(33.5, 32.1, 9e6) }); })()")
    frames(pg, 4)
    own = pg.evaluate("(() => { const { widget: w, Cesium: C } = window.__svGlobe; return w.scene.globe.getHeight(C.Cartographic.fromDegrees(33.5, 32.1)); })()")
    print("the globe's own height there:", own)
    pg.mouse.move(box["x"] + box["width"] * .5, box["y"] + box["height"] * .5)
    pg.wait_for_function("/ground (≈ )?0(\\.0)? m/.test(document.querySelector('.g3-readout')?.innerText || '')", timeout=30000)


def test_a_plot_dragged_out_of_the_window_takes_the_maps_picture_with_its_words(flown):
    """The picture another program gets by a drag was the canvas's own pixels, gone by then: an empty one, and nothing on it said that
    the houses are drawn."""
    pg = flown
    _pixels(pg)
    html = pg.evaluate("""() => { const el = [...document.querySelectorAll('.plot [draggable=true]')].find((x) => x.textContent.includes('⠿')), d = new DataTransfer();
      el.dispatchEvent(new DragEvent('dragstart', { bubbles: true, dataTransfer: d })); return d.getData('text/html'); }""")
    import base64
    import re
    im = Image.open(io.BytesIO(base64.b64decode(re.search(r"base64,([^\"]+)", html).group(1)))).convert("L")
    w, h = im.size
    row = list(im.crop((int(w * .42), h - 17, int(w * .58), h - 9)).getdata())
    assert min(row) < 110 and sum(v > 200 for v in row) > 0.5 * len(row)                         # the band and its words
    assert im.resize((40, 30)).getextrema()[1] - im.resize((40, 30)).getextrema()[0] > 60          # and a map under them


def test_heights_above_coarse_ground_say_so_where_they_are_set(pg):
    with open(os.path.join(pg.env["data"], "f.csv"), "w") as f:
        f.write("t,A.lat,A.lon,A.alt\n" + "".join(f"{k},{46.6 + k * 5e-5:.6f},{8.0 + k * 5e-5:.6f},{100 + k * .2:.1f}\n" for k in range(200)))
    open_files(pg, "f.csv")
    pg.evaluate("""(() => { const s = window.__sv.state(), r = s.runs[0].id, ws = structuredClone(s.ws), p = ws.tabs[0].plots[0];
      Object.assign(p, { mode: '3d', signals: [], objects: [{ id: 'A', name: 'A', kind: 'uav', color: '#1F6FC5', trail: true, lat: r + '/A.lat', lon: r + '/A.lon', alt: r + '/A.alt' }] });
      window.__sv.setState({ ws, objectDialog: { plotId: p.id, objectId: 'A' } }); })()""")
    pick = pg.locator("select:has(option[value=agl])")
    pick.wait_for()
    assert pg.locator(".obj-alt-coarse").count() == 0
    pick.select_option("agl")
    pg.wait_for_function("document.querySelector('.obj-alt-coarse')?.innerText.includes('only every 3.7 km')", timeout=30000)
