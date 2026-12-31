"""No 2D map (owner, 2026-12-24: "there is no reason at all for a 2D map; every 3D map can be seen from above"): the files of
1.62.0 with flat maps (data/compat162, saved by 1.62.0 itself) open in 3D, seen from above; From above on the bar, by T and in
Ctrl+K; what the flat map had - the scale, the lines between objects, the error's colours without a graphics card, the numbered
waypoints; and a computer without WebGL gets the scene as a still picture that says why.

    python -m pytest tests/e2e/test_no_flat_map.py -q
"""
import json
import os
import shutil

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import settings_section  # noqa: E402
from conftest import PLAIN  # noqa: E402
from test_compat_157 import LOG_TOASTS, _open  # noqa: E402
from test_features import S, env, menu_item, open_files, pg  # noqa: E402,F401
from test_globe3d import more  # noqa: E402

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "compat162")
CAMERA = """(() => { const g = window.__svGlobe, c = g.widget.camera, d = g.Cesium.Math.toDegrees;
  return { pitch: d(c.pitch), north: Math.cos(c.heading) > 0.999, lat: d(c.positionCartographic.latitude), lon: d(c.positionCartographic.longitude) }; })()"""
LABELS = """(() => { const { widget: w, Cesium: C } = window.__svGlobe, out = [];
  for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
    if (p instanceof C.LabelCollection) for (let k = 0; k < p.length; k++) if (p.get(k).show) out.push(p.get(k).text); } return out; })()"""
_pg = getattr(pg, "__wrapped__", None) or pg.__pytest_wrapped__.obj          # the fixture's own function, for another browser
# the distances on the map's lines, seen or not: one that would lie on two objects at one point is not drawn over them (the
# relation box says it) - its line is
LINKS = """(() => { const { widget: w, Cesium: C } = window.__svGlobe, out = [];
  for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
    if (p instanceof C.LabelCollection) for (let k = 0; k < p.length; k++) if (String(p.get(k).id ?? '').startsWith('distance ')) out.push([p.get(k).id.split(' ').pop(), p.get(k).show]); } return out; })()"""
DOWN = "window.__svGlobe && window.__svGlobe.widget.camera.positionCartographic.height < 1e5 && window.__svGlobe.widget.camera.pitch < -1.56 && !!document.querySelector('.map-scale')"
SLANT = "window.__svGlobe.widget.camera.pitch > -1.2 && !document.querySelector('.map-scale')"


@pytest.fixture()
def gl(env, gl_browser):
    """`pg` in a browser that draws 3D."""
    yield from _pg(env, gl_browser)


def _tiles(page):
    page.wait_for_function("window.__svGlobe.widget.scene.globe.tilesLoaded", timeout=90000)
    page.wait_for_timeout(8000)


def _old(page):
    dst = os.path.join(page.env["out"], "compat162")
    shutil.copytree(FIX, dst, dirs_exist_ok=True)
    return dst


def test_a_session_of_1_62_with_flat_maps_opens_in_3d_from_above(gl):
    folder = _old(gl)
    with open(os.path.join(folder, "flat_map.svsession"), encoding="utf-8") as f:
        saved = json.load(f)["ws"]["tabs"][0]["plots"]
    shutil.copy(os.path.join(folder, "ui_settings.json"), os.path.join(gl.env["home"], ".signalviewer", "ui_settings.json"))    # *Always flat*
    gl.reload()
    gl.wait_for_selector(".app")
    gl.evaluate(LOG_TOASTS)
    _open(gl, folder, "flat_map")
    gl.wait_for_function("document.querySelectorAll('.globe3d-host canvas').length === 2", timeout=90000)
    gl.wait_for_function("document.querySelectorAll('.map-scale').length === 2 && window.__svGlobe.widget.camera.positionCartographic.height < 20000", timeout=60000)          # both look straight down
    cam = gl.evaluate(CAMERA)
    assert cam["pitch"] < -89 and cam["north"] and 32.0 < cam["lat"] < 32.007 and 34.8 < cam["lon"] < 34.808
    assert [t for t in gl.evaluate("window.__toasts") if t["kind"] == "error"] == []
    assert "Lat" in gl.evaluate(LABELS) or "Car" in gl.evaluate(LABELS)
    # the saved fields as they were: nothing renamed, nothing converted
    now = S(gl, "s.ws.tabs[0].plots")
    for a, b in zip(saved, now):
        assert {k: b.get(k) for k in ("mode", "mapUp", "camera", "title")} == {k: a.get(k) for k in ("mode", "mapUp", "camera", "title")}
        assert [x["sig"].split("/")[1] for x in b["signals"]] == [x["sig"].split("/")[1] for x in a["signals"]] and len(b.get("objects") or []) == len(a.get("objects") or [])
    # Settings no longer ask how to draw it
    gl.keyboard.press("Control+,")
    settings_section(gl, "map")
    gl.wait_for_selector(".set-map")
    assert "flat" not in gl.locator(".set-map").inner_text().lower()
    gl.keyboard.press("Escape")
    if os.environ.get("SV_SHOTS"):
        _tiles(gl)
        gl.screenshot(path=os.path.join(os.environ["SV_SHOTS"], "old_session.png"))


def _objects(page, name, objs, **plot):
    """A 3D map of `objs` ({name: {...}}, columns of the file) in the first plot."""
    page.evaluate("""([name, objs, plot]) => { const s = window.__sv.state(), r = s.runs.find((x) => x.name.startsWith(name)).id, ws = structuredClone(s.ws), p = ws.tabs[0].plots[0];
      const sig = (v) => r + '/' + v;
      Object.assign(p, { mode: '3d', signals: [], objects: Object.entries(objs).map(([id, o]) => ({ kind: 'aircraft', color: '#ff3030', ...o, id, name: id, lat: sig(o.lat), lon: sig(o.lon), ...(o.alt ? { alt: sig(o.alt) } : {}), ...(o.yaw ? { yaw: sig(o.yaw) } : {}) })) }, plot);
      window.__sv.setState({ geoBase: 'offline', ws }); }""", [name, objs, plot])
    page.wait_for_function("window.__svGlobe && document.querySelector('.g3-cam-above')", timeout=90000)
    page.wait_for_selector(".globe3d-readout, .pair-table", timeout=60000)


def test_from_above_on_the_bar_by_t_and_in_the_palette(gl):
    open_files(gl, "geo.csv")
    _objects(gl, "geo", {"A": {"lat": "Lat", "lon": "Lon"}})
    gl.wait_for_function(SLANT, timeout=60000)                                   # a map of today opens at an angle
    gl.locator(".g3-cam-above").click()
    gl.wait_for_function(DOWN, timeout=60000)
    cam = gl.evaluate(CAMERA)
    assert cam["pitch"] < -89 and cam["north"] and gl.locator(".g3-cam-above").get_attribute("aria-checked") == "true"
    assert gl.locator(".map-scale-bar").inner_text().split()[1] in ("m", "km") and "N" in gl.locator(".map-north").inner_text()
    if os.environ.get("SV_SHOTS"):
        _tiles(gl)
        gl.screenshot(path=os.path.join(os.environ["SV_SHOTS"], "from_above.png"))
    gl.locator(".g3-cam-free").click()                                           # back at an angle
    gl.wait_for_function(SLANT, timeout=60000)
    gl.locator(".g3-cam-object").click()                                         # from On the object too: one press
    gl.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].followObject === 'A'")
    gl.locator(".globe3d").focus()
    gl.keyboard.press("t")
    gl.wait_for_function(DOWN, timeout=60000)
    assert S(gl, "s.ws.tabs[0].plots[0].followObject") is None
    gl.keyboard.press("0")                                                       # Fit keeps the camera where it is: above
    gl.wait_for_timeout(1500)                                                    # guards "nothing happens": the camera stays above
    assert gl.evaluate(CAMERA)["pitch"] < -89
    gl.keyboard.press("t")
    gl.wait_for_function(SLANT, timeout=60000)
    gl.keyboard.press("Control+k")
    gl.fill(".palette-input", "Map camera: From above")
    gl.locator('.pal-item[data-cmd="camabove"]').click()
    gl.wait_for_function(DOWN, timeout=60000)


def _pair_file(page):
    with open(os.path.join(page.env["data"], "pair.csv"), "w") as f:
        f.write("Time,true.lat,true.lon,true.alt,nav.lat,nav.lon,nav.alt,far.lat,far.lon,far.alt,wp.lat,wp.lon\n")
        for i in range(200):
            la, lo = 32.6 + i * 2e-5, 35.2 + i * 1e-5
            f.write(f"{i * 0.5},{la},{lo},400,{la + i * 3e-7},{lo},400,{la + 0.01},{lo},500,{32.601 + (i // 50) * 1e-3},35.203\n")
    open_files(page, "pair.csv")


THREE = {"true": {"color": "#8040c0", "lat": "true.lat", "lon": "true.lon", "alt": "true.alt", "cls": "truth"},
         "nav": {"lat": "nav.lat", "lon": "nav.lon", "alt": "nav.alt", "cls": "navigation", "color": "#2060ff"},
         "far": {"lat": "far.lat", "lon": "far.lon", "alt": "far.alt", "color": "#20c060"}}


def test_the_lines_choice_and_the_errors_colours_are_obeyed_in_3d(gl):
    """What only the flat map did: *Lines* of the relation box; and with no graphics card (no error surface) the compared
    track is coloured by its distance from the reference."""
    _pair_file(gl)
    _objects(gl, "pair", THREE, primaryObject="true", relatedObjects=["nav"])
    dist = lambda: [x for x in gl.evaluate(LABELS) if x.endswith((" m", " km"))]
    gl.wait_for_function(f"({LINKS}).length === 1", timeout=60000)               # the pair: 0 - 7 m apart, one point at this scale
    gl.wait_for_function(f"({LINKS}).every(([id, on]) => id === 'nav' && !on)", timeout=20000)
    assert dist() == []
    gl.locator(".rel-lines").select_option("all")
    gl.wait_for_function(f"({LINKS}).length === 2 && ({LABELS}).filter((x) => / k?m$/.test(x)).length === 1", timeout=20000)
    assert any(x.endswith("km") for x in dist())                                 # to the far one too
    gl.locator(".rel-lines").select_option("off")
    gl.wait_for_function(f"({LINKS}).length === 0 && ({LABELS}).filter((x) => / k?m$/.test(x)).length === 0", timeout=20000)
    # software drawing here is the light mode: the key of the colours stands by the map, and goes with the box's tick
    gl.wait_for_selector(".track-keys", timeout=20000)
    if os.environ.get("SV_SHOTS"):
        gl.wait_for_timeout(3000)
        gl.screenshot(path=os.path.join(os.environ["SV_SHOTS"], "error_colours.png"))
    gl.locator(".rel-err input").uncheck()
    gl.wait_for_selector(".track-keys", state="detached", timeout=20000)


def test_the_points_aimed_at_are_numbered_with_the_distance(gl):
    _pair_file(gl)
    _objects(gl, "pair", {"true": THREE["true"], "wp": {"lat": "wp.lat", "lon": "wp.lon", "aim": "waypoint", "color": "#2090d0"}}, primaryObject="true")
    gl.wait_for_function(f"['1', '2', '3', '4'].every((n) => ({LABELS}).some((x) => x.replace('⚑ ', '').split(' ')[0] === n))", timeout=60000)
    gl.wait_for_function(f"({LABELS}).some((x) => /m straight to wp$/.test(x))", timeout=20000)


@pytest.fixture()
def no3d(env, _browsers):
    """`pg` in a Chromium with its 3D off, as on a remote desktop or with a blocked driver."""
    yield from _pg(env, _browsers.get([*PLAIN, "--disable-gpu", "--disable-webgl", "--disable-3d-apis"]))


def test_a_computer_without_3d_gets_the_still_picture_and_why(no3d):
    """No WebGL: the server's picture of the same scene, at an angle or from above, following
    the cursor; one sentence says why and what to do."""
    pg = no3d
    open_files(pg, "geo.csv")
    assert pg.evaluate("!document.createElement('canvas').getContext('webgl')")
    pg.evaluate("""(() => { const s = window.__sv.state(), r = s.runs[0].id, ws = structuredClone(s.ws), p = ws.tabs[0].plots[0];
        Object.assign(p, { mode: '3d', objects: [{ id: 'a', name: 'Test', kind: 'uav', color: '#ff3030', lat: r + '/Lat', lon: r + '/Lon' }] });
        window.__sv.setState({ geoBase: 'offline', ws }); })()""")
    pic = lambda: pg.locator(".map-still img").get_attribute("src")
    pg.wait_for_function("document.querySelector('.map-still img')?.naturalWidth > 800", timeout=60000)
    why = pg.locator(".map-still-why").inner_text()
    assert "cannot draw 3D" in why and "hardware" in why
    assert pg.locator(".globe3d, .map-still .plot-empty").count() == 0
    first = pic()
    pg.locator(".map-still [role=radio]", has_text="From above").click()
    pg.wait_for_function("(u) => { const i = document.querySelector('.map-still img'); return i.src !== u && i.naturalWidth > 800; }", arg=first, timeout=60000)
    above = pic()
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, t1: 1 } })")
    pg.wait_for_function("(u) => { const i = document.querySelector('.map-still img'); return i.src !== u && i.naturalWidth > 800; }", arg=above, timeout=60000)
    if os.environ.get("SV_SHOTS"):
        pg.locator(".map-still [role=radio]", has_text="At an angle").click()
        pg.wait_for_timeout(6000)
        pg.screenshot(path=os.path.join(os.environ["SV_SHOTS"], "no_webgl.png"))
    # its menu: the picture and the page as in reports - nothing that needs the 3D view
    pg.locator(".plot .plot-more").first.click()
    assert "flat" not in pg.locator(".menu.ctx").inner_text().lower()
