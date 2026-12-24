"""What a person can choose on ANY map of his own (owner, 2026-12-24: "every demonstration is something a user can make with his
own data"): the vehicle's attitude along the track and the curtain to the ground (Tools), *Track up*, moving off a followed
object and back, what a ring means, the ends of a lon / lat line and the second cursor; and the line over the map - one short
line by default, more on a press, taken off and brought back, kept in the session.

    python -m pytest tests/e2e/test_map_choices.py -q
"""
import json
import math
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import MAP_LABELS, S, env, goto_folder, map_drawn, menu_item, open_files, pg, save_as, sig  # noqa: E402,F401
from test_open_drawn import EX, _drawn  # noqa: E402

PLOT = "s.ws.tabs[0].plots[0]"
LINES = """(() => { const { widget: w, Cesium: C } = window.__svGlobe; let n = 0; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.PolylineCollection) for (let k = 0; k < p.length; k++) if (p.get(k).show) n++; } return n; })()"""
CAM = "(() => { const c = window.__svGlobe.widget.camera, d = 180 / Math.PI; return { h: ((c.heading * d) % 360 + 360) % 360, p: c.pitch * d }; })()"
MID = """((name) => { const { widget: w, Cesium: C } = window.__svGlobe; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.LabelCollection) for (let k = 0; k < p.length; k++) if (p.get(k).text === name) { const s = C.SceneTransforms.worldToWindowCoordinates(w.scene, p.get(k).position), b = w.canvas.getBoundingClientRect();
    return [s.x + b.left, s.y + b.top, s.x - b.width / 2, s.y - b.height / 2]; } } })"""


def _shot(page, name):
    if os.environ.get("SV_SHOTS"):
        page.wait_for_function("window.__svGlobe.widget.scene.globe.tilesLoaded", timeout=90000)
        page.wait_for_timeout(4000)
        page.screenshot(path=os.path.join(os.environ["SV_SHOTS"], name))


@pytest.fixture()
def own(pg):
    """A map a person makes: two of his own objects, with an attitude, flying a circle at 300 m."""
    with open(os.path.join(pg.env["data"], "own.csv"), "w") as f:
        f.write("Time,A.lat,A.lon,A.alt,A.yaw,A.pitch,A.roll,B.lat,B.lon,B.alt\n")
        for i in range(400):
            a = i / 400 * 2 * math.pi
            f.write(f"{i * 0.5},{32.75 + 0.01 * math.sin(a):.7f},{35.4 + 0.012 * math.cos(a):.7f},700,{(360 - math.degrees(a)) % 360:.3f},3,-20,{32.752 + 0.01 * math.sin(a):.7f},{35.4 + 0.012 * math.cos(a):.7f},700\n")
    open_files(pg, "own.csv")
    pg.evaluate("""(() => { const s = window.__sv.state(), r = s.runs.find((x) => x.name === 'own.csv').id, ws = structuredClone(s.ws), p = ws.tabs[0].plots[0];
      const o = (n, c, k) => ({ id: n, name: n, kind: 'uav', color: c, lat: r + '/' + n + '.lat', lon: r + '/' + n + '.lon', alt: r + '/' + n + '.alt', ...k });
      Object.assign(p, { mode: '3d', signals: [], relHidden: true, showReadout: false, objects: [o('A', '#1F6FC5', { yaw: r + '/A.yaw', pitch: r + '/A.pitch', roll: r + '/A.roll' }), o('B', '#D55E00', {})], primaryObject: 'A', relatedObjects: ['B'] });
      window.__sv.setState({ geoBase: 'offline', ws, cursor: { ...s.cursor, on: true, t1: 50 } }); })()""")
    map_drawn(pg, "A", "B")
    return pg


def _tools(page, sel):
    if not page.locator(".map-more-pop").count():
        page.locator(".map-more-btn").click()
    page.locator(sel).click()
    page.keyboard.press("Escape")


def test_the_attitude_and_the_curtain_are_a_persons_choice_and_are_saved(own):
    pg = own
    plain = pg.evaluate(LINES)
    _tools(pg, ".map-along")
    pg.wait_for_function(f"{LINES} === {plain + 16}")                            # eight outlines, each of two strokes
    assert S(pg, f"{PLOT}.attitudeTrack") is True
    _tools(pg, ".map-curtain")
    pg.wait_for_function(f"{LINES} > {plain + 60}")
    _shot(pg, "r2_own_map_attitude.png")
    pg.keyboard.press("Control+s"); save_as(pg, "own_choices")
    pg.wait_for_selector(".toast:has-text('Saved')")
    with open(os.path.join(pg.env["out"], "own_choices.svsession"), encoding="utf-8") as f:
        p = json.load(f)["ws"]["tabs"][0]["plots"][0]
    assert p["attitudeTrack"] is True and p["curtain"] is True and "relief" not in p
    _tools(pg, ".map-along"); _tools(pg, ".map-curtain")
    pg.wait_for_function(f"{LINES} === {plain}")


def test_track_up_from_above_and_back(own):
    pg = own
    pg.locator(".g3-cam-object").click()
    pg.wait_for_timeout(1500)
    pg.locator(".geo-up").click()
    pg.wait_for_function(f"(() => {{ const c = {CAM}; return c.p < -89 && Math.abs(c.h - 270) < 1; }})()", timeout=20000)      # a quarter of the circle: heading west
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, t1: 100 } })")
    pg.wait_for_function(f"Math.abs({CAM}.h - 180) < 1", timeout=20000)                                                      # south now: the map turned with it
    assert S(pg, f"{PLOT}.mapUp") == "track"
    pg.wait_for_function("document.querySelector('.map-north i')?.style.transform === 'rotate(-180deg)'")                       # and N says so
    _shot(pg, "r2_track_up.png")
    pg.locator(".geo-up").click()
    assert S(pg, f"{PLOT}.mapUp ?? null") is None
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, t1: 50 } })")
    pg.wait_for_timeout(500)
    assert abs(pg.evaluate(CAM)["h"] - 180) < 1                                                                               # no longer turns


def test_a_drag_moves_off_the_object_and_back_to_following(own):
    pg = own
    pg.locator(".g3-cam-object").click()
    pg.wait_for_function(f"(() => {{ const m = {MID}('A'); return Math.hypot(m[2], m[3]) < 6; }})()", timeout=20000)
    pg.wait_for_timeout(1200)
    box = pg.locator(".globe3d-host canvas").bounding_box()
    x, y = box["x"] + box["width"] / 2 + 60, box["y"] + box["height"] / 2 + 60
    pg.keyboard.down("Shift")
    pg.mouse.move(x, y); pg.mouse.down()
    for i in range(1, 9):
        pg.mouse.move(x + 20 * i, y)
    pg.mouse.up(); pg.keyboard.up("Shift")
    pg.locator(".geo-back").wait_for()
    m = pg.evaluate(f"{MID}('A')")
    assert abs(m[2] - 160) < 25 and abs(m[3]) < 25, m                             # the map went with the hand
    assert S(pg, f"{PLOT}.followObject") == "A"                                   # still on it: the time carries both
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, t1: 80 } })")
    pg.wait_for_timeout(600)
    m = pg.evaluate(f"{MID}('A')")
    assert abs(m[2] - 160) < 40, m
    pg.locator(".geo-back").click()
    pg.wait_for_function(f"(() => {{ const m = {MID}('A'); return Math.hypot(m[2], m[3]) < 6; }})()", timeout=20000)
    assert pg.locator(".geo-back").count() == 0


def test_a_ring_says_what_it_means_and_the_second_cursor_is_marked(own):
    pg = own
    x, y = pg.evaluate(f"{MID}('A')")[:2]
    pg.mouse.move(x + 1, y); pg.mouse.move(x, y)
    pg.wait_for_selector(".ring-tip", timeout=10000)
    assert "Solid ring" in pg.locator(".ring-tip").inner_text()
    x, y = pg.evaluate(f"{MID}('B')")[:2]
    pg.mouse.move(x, y)
    pg.locator(".ring-tip", has_text="Dashed ring").wait_for(timeout=10000)
    pg.mouse.move(5, 5)
    pg.wait_for_selector(".ring-tip", state="detached")
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, dual: true, t2: 120 } })")
    pg.wait_for_function(f"{MAP_LABELS}.filter((x) => x === '2').length === 2", timeout=20000)


def test_a_lon_lat_line_shows_where_it_began_and_ended(pg):
    open_files(pg, "geo.csv")
    sig(pg, "Lat").click(); sig(pg, "Lon").click()
    pg.locator(".plot .mode-btn").first.click(); pg.locator(".menu.ctx button", has_text="Map").first.click()
    map_drawn(pg, "Lat")
    assert pg.evaluate(f"{MAP_LABELS}.filter((x) => x === '●').length") == 2


def test_one_short_line_over_the_map_more_on_a_press_off_and_back(pg):
    pg = _drawn(pg, None)                                                        # nothing chosen: the short line is the default
    with open(os.path.join(pg.env["data"], "short.csv"), "w", encoding="utf-8") as f:
        f.write(open(EX, encoding="utf-8").read())
    open_files(pg, "short.csv", clear=False)
    bar = pg.locator(".run-answer[data-step=map]")
    bar.wait_for(timeout=90000)
    text = lambda: "".join(c for c in bar.inner_text() if not "\u2066" <= c <= "\u2069")
    assert bar.locator(".ra-one").count() == 1 and "ins was off by up to 26 m, at 200 s" in text() and "target" not in text(), text()
    assert bar.bounding_box()["height"] < 50
    map_drawn(pg, "6dof")
    _shot(pg, "r2_short_line.png")
    bar.locator(".ra-more").click()
    assert "The recording ends 12 m from the target" in text() and bar.locator(".ra-next").count() == 1
    bar.locator(".ra-less").click()
    bar.locator(".ra-close").click()
    pg.wait_for_selector(".run-answer", state="detached")
    tab = "s.ws.tabs.find((t) => t.id === s.ws.activeTab)"
    assert S(pg, f"{tab}.runLine") == "hidden"
    pg.keyboard.press("Control+s"); save_as(pg, "no_line")
    pg.wait_for_selector(".toast:has-text('Saved')")
    with open(os.path.join(pg.env["out"], "no_line.svsession"), encoding="utf-8") as f:
        assert '"runLine": "hidden"' in f.read().replace('"runLine":"hidden"', '"runLine": "hidden"')
    pg.locator(".plot .plot-more").first.click()                                   # back, from the map's menu
    pg.locator(".menu.ctx button[data-cmd='plot-this']").hover()
    menu_item(pg, "What stands out, over the plots")
    bar.wait_for()
    # Settings: none - for a tab that was not asked; in full
    pg.evaluate("window.__sv.setState({ runLineAs: 'none', ws: (() => { const ws = structuredClone(window.__sv.state().ws); ws.tabs.forEach((t) => delete t.runLine); return ws; })() })")
    pg.wait_for_selector(".run-answer", state="detached")
    pg.keyboard.press("Control+,")
    pg.locator(".set-run-line button", has_text="In full").click()
    pg.keyboard.press("Escape")
    pg.locator(".run-answer .ra-head", has_text="ends 12 m from the target").wait_for()


def test_the_line_can_be_asked_for_on_a_persons_own_map(own):
    pg = own
    assert pg.locator(".run-answer").count() == 0
    pg.locator(".plot .plot-more").first.click()
    pg.locator(".menu.ctx button[data-cmd='plot-this']").hover()
    menu_item(pg, "What stands out, over the plots")
    pg.locator(".run-answer[data-step=look]").wait_for(timeout=30000)
