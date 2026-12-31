"""N6: an easy map - the time moving the objects without re-rendering the panels. (Its keys, buttons and cameras:
test_globe3d.py, test_no_flat_map.py.)

    python -m pytest tests/e2e/test_map_smooth.py -q
"""
import os
import shutil

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, map_drawn, open_files, pg, plot_one  # noqa: E402,F401

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def add_all(pg):
    """*Add all* of *Found in this file*, alone on the screen: on an empty tab the view is offered in the empty plot, so one
    signal stands there first, and its plot is taken away again."""
    plot_one(pg)
    pg.locator(".obj-suggest-add").click()
    pg.wait_for_function("window.__sv.state().ws.tabs.some((t) => t.plots.some((p) => p.objects?.length))")
    pg.evaluate("""window.__sv.state().commit((w) => { const t = w.tabs.find((x) => x.plots.some((p) => p.objects?.length));
      t.plots = t.plots.filter((p) => p.objects?.length); t.rows = 1; t.cols = 1; t.active = 0; w.activeTab = t.id; return w; })""")


@pytest.fixture()
def three(pg):
    shutil.copy(os.path.join(ROOT, "examples", "three_objects.csv"), pg.env["data"])
    open_files(pg, "three_objects.csv")
    add_all(pg)
    map_drawn(pg, "phys", "nav", "gps")
    return pg


def test_playback_redraws_the_map_without_the_panels(three):
    """N6: during playback the panels and the plot's head are not rendered again each frame."""
    pg = three
    # playback runs by the clock: at 10x the 120 s recording was over in 12 s, and a machine that draws slower than 1.7 a second never
    # reached 20 pictures. At 1x it lasts longer than the wait below
    pg.evaluate("window.__sv.setState({ playSpeed: 1, cursor: { ...window.__sv.state().cursor, on: true } })")
    pg.keyboard.press("Home")
    pg.evaluate("window.__svRenders = {}")
    pg.evaluate("window.__sv.setState({ playing: true })")
    # until there are 20 pictures or the recording is over: how fast this machine draws is not what is checked here
    pg.wait_for_function("(window.__svRenders.Timeline || 0) > 20 || !window.__sv.state().playing", timeout=150000)
    pg.evaluate("window.__sv.setState({ playing: false })")
    r = pg.evaluate("window.__svRenders")
    pg.evaluate("window.__svRenders = undefined")
    assert r.get("Timeline", 0) > 20                                  # the time did move, every frame
    for k in ("App", "DataPanel", "PlotView", "StageBar", "TemplateStrip", "Inspector"):
        assert r.get(k, 0) <= 3, (k, r)


def test_a_vehicle_moves_on_a_smooth_curve_and_its_numbers_stay_as_recorded(pg):
    """MAP-1: a 5 Hz receiver with 0.3 m of noise - drawn on a straight line between two samples its direction jumped by more than 20 degrees at a
    sample; on the curve through them it does not. What is written stays the straight line's: the recording's."""
    import numpy as np
    rng = np.random.default_rng(3)
    t = np.arange(0, 60, 0.2)
    lat, lon = 32 + (150 * np.cos(t * 2 / 15) + rng.normal(0, 0.3, len(t))) / 111320, 35 + (150 * np.sin(t * 2 / 15) + rng.normal(0, 0.3, len(t))) / 111320 / np.cos(np.radians(32))
    np.savetxt(os.path.join(pg.env["data"], "noisy.csv"), np.c_[t, lat, lon, 500 + 0 * t], delimiter=",", fmt="%.9f", header="time,uav.lat,uav.lon,uav.alt", comments="")
    open_files(pg, "noisy.csv")
    add_all(pg)
    map_drawn(pg, "uav")
    at = np.array(pg.evaluate("""() => { const { widget: w, Cesium: C } = window.__svGlobe, out = []; const find = () => { for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
        if (p instanceof C.LabelCollection) for (let k = 0; k < p.length; k++) if (p.get(k).text === 'uav') return p.get(k); } };
      for (let k = 0; k < 1200; k++) { window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, t1: 10 + k / 60 } }); const c = C.Cartographic.fromCartesian(find().position); out.push([C.Math.toDegrees(c.latitude), C.Math.toDegrees(c.longitude)]); } return out; }"""))

    def turns(la, lo):
        v = np.diff(np.c_[la * 111320, lo * 111320 * np.cos(np.radians(32))], axis=0)
        a = np.diff(np.arctan2(v[:, 1], v[:, 0]))
        return np.degrees(np.abs(np.arctan2(np.sin(a), np.cos(a)))).max()
    q = 10 + np.arange(1200) / 60
    line = np.interp(q, t, lat), np.interp(q, t, lon)
    assert turns(*line) > 15 and turns(*at.T) < 8, (turns(*line), turns(*at.T))
    k = np.argmin(np.abs(q - t[:, None]), axis=1)
    k = k[np.abs(q[k] - t) < 1e-6]                                            # the pictures that fall on a sample
    assert len(k) > 50 and np.allclose(at[k, 0], np.interp(q[k], t, lat), atol=1e-8)
    pg.wait_for_function("document.querySelector('.globe3d-readout')")
    x = pg.evaluate("window.__sv.state().cursor.t1")
    assert f"{np.interp(x, t, lat):.4f}"[:6] in pg.inner_text(".globe3d-readout")


def test_the_camera_on_an_object_keeps_its_angle(three):
    """MAP-1: it rose while playing - from 35 to 70 degrees above a vehicle 3.8 km away in 1,800 pictures"""
    pg = three
    pg.evaluate("(() => { const s = window.__sv.state(), ws = structuredClone(s.ws), p = ws.tabs.flatMap((t) => t.plots).find((q) => q.objects?.length); p.followObject = p.objects[0].id; window.__sv.setState({ ws, cursor: { ...s.cursor, on: true, t1: 10 } }); })()")
    pg.wait_for_function("!window.__svGlobe.Cesium.Matrix4.equals(window.__svGlobe.widget.camera.transform, window.__svGlobe.Cesium.Matrix4.IDENTITY)", timeout=30000)
    pg.wait_for_timeout(2500)                                                 # (it flies there)
    a, b = pg.evaluate("""() => { const c = window.__svGlobe.widget.camera, at = () => { const p = c.position, r = Math.hypot(p.x, p.y, p.z); return [Math.asin(p.z / r) * 180 / Math.PI, Math.atan2(p.x, p.y) * 180 / Math.PI, r]; }, a = at();
      for (let k = 0; k < 900; k++) window.__sv.setState({ cursor: { ...window.__sv.state().cursor, t1: 10 + (k % 2) * 1e-6 } }); return [a, at()]; }""")
    assert abs(a[0] - b[0]) < 0.01 and abs(a[2] - b[2]) < 0.1, (a, b)


def test_on_a_slow_computer_the_effects_are_lighter_while_it_moves(env, gl_browser):    # noqa: F811
    """MAP-1: drawn by the processor in the full mode (its name hidden from the app) - one sample a pixel and no shadows while playing, all back at rest"""
    import test_no_flat_map as nf
    for pg in nf._pg(env, gl_browser):
        pg.add_init_script("""(() => { for (const K of [WebGLRenderingContext, WebGL2RenderingContext]) { const g = K.prototype.getParameter;
          K.prototype.getParameter = function (p) { const v = g.call(this, p); return typeof v === 'string' && /swiftshader/i.test(v) ? 'Some GPU' : v; }; } })()""")
        pg.reload()
        pg.wait_for_selector(".app")
        shutil.copy(os.path.join(ROOT, "examples", "three_objects.csv"), pg.env["data"])
        open_files(pg, "three_objects.csv")
        nf._objects(pg, "three_objects.csv", {"phys": {"lat": "phys.lat", "lon": "phys.lon", "alt": "phys.alt"}}, primaryObject="phys", followObject="phys")
        assert pg.locator(".globe3d.light-mode").count() == 0
        look = "(() => { const s = window.__svGlobe.widget.scene; return [s.msaaSamples, s.shadowMap.enabled]; })()"
        pg.wait_for_function(f"{look}.join() === '4,true'", timeout=60000)
        pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, t1: 10 }, playing: true })")
        pg.wait_for_function(f"{look}.join() === '1,false'", timeout=60000)
        pg.evaluate("window.__sv.setState({ playing: false })")
        pg.wait_for_function(f"{look}.join() === '4,true'", timeout=60000)
