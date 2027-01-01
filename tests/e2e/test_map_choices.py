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
from conftest import settings_section  # noqa: E402
from conftest import plain  # noqa: E402
from test_features import MAP_LABELS, S, env, goto_folder, map_drawn, menu_item, open_files, pg, save_as, save_as_template, sig, camera_rests  # noqa: E402,F401
from test_open_drawn import EX, _drawn  # noqa: E402

PLOT = "s.ws.tabs[0].plots[0]"
LINES = """(() => { const { widget: w, Cesium: C } = window.__svGlobe; let n = 0; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.PolylineCollection) for (let k = 0; k < p.length; k++) if (p.get(k).show) n++; } return n; })()"""
CAM = "(() => { const c = window.__svGlobe.widget.camera, d = 180 / Math.PI; return { h: ((c.heading * d) % 360 + 360) % 360, p: c.pitch * d }; })()"
MID = """((name) => { const { widget: w, Cesium: C } = window.__svGlobe; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.LabelCollection) for (let k = 0; k < p.length; k++) if (p.get(k).text.split(' · ')[0] === name) { const s = C.SceneTransforms.worldToWindowCoordinates(w.scene, p.get(k).position), b = w.canvas.getBoundingClientRect();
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
    page.locator(f".map-more-pop {sel}").click()
    page.keyboard.press("Escape")


def _events(page, how):
    page.locator(".map-more-btn").click()
    page.locator(".g3-events").select_option(how)
    page.keyboard.press("Escape")


def test_the_attitude_and_the_curtain_are_a_persons_choice_and_are_saved(own):
    pg = own
    # (on the ground that stays, and counted in the same look: while the ground arrives the curtain is drawn, taken off and drawn again,
    # and the count asked for a moment later was 3 - seen with a slowed browser, 2027-01-01)
    with_curtain = pg.wait_for_function(f"(() => {{ const n = {LINES}; return window.__svGlobe.widget.scene.globe.tilesLoaded && n > 60 && n; }})()", timeout=60000).json_value()
    _tools(pg, ".map-curtain")                                                    # (they fly: it is there by itself, and a press takes it off)
    pg.wait_for_function(f"{LINES} < {with_curtain} - 40")
    plain = pg.evaluate(LINES)
    assert S(pg, f"{PLOT}.curtain") is False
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
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].followObject")
    camera_rests(pg)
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
    pg.wait_for_timeout(500)                                               # guards "nothing happens": the map does not turn any more
    assert abs(pg.evaluate(CAM)["h"] - 180) < 1                                                                               # no longer turns


def test_a_drag_moves_off_the_object_and_back_to_following(own):
    pg = own
    pg.locator(".g3-cam-object").click()
    pg.wait_for_function(f"(() => {{ const m = {MID}('A'); return Math.hypot(m[2], m[3]) < 6; }})()", timeout=20000)
    camera_rests(pg)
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
    pg.wait_for_timeout(600)                                               # guards "nothing happens": the hand's offset stays while the time moves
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
    assert "Full flag" in pg.locator(".ring-tip").inner_text()
    x, y = pg.evaluate(f"{MID}('B')")[:2]
    pg.mouse.move(x, y)
    pg.locator(".ring-tip", has_text="Empty flag").wait_for(timeout=10000)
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
    text = lambda: plain(bar.inner_text())
    assert bar.locator(".ra-one").count() == 1 and "Waypoint 3 was passed 150 m away, at 139.9 s" in text() and "target" not in text(), text()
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
    settings_section(pg, "work")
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


def test_the_map_arrives_calmly_no_names_before_the_ground(pg):
    """The map's first seconds: a quiet land, never the whole earth from far with the countries' names on white. Watched
    every frame from before the map is asked for."""
    pg.evaluate("""() => { const seen = window.__svSeen = { early: 0, bare: 0, frames: 0 }; const look = () => {
      const h = document.querySelector('.globe3d-host'), g = window.__svGlobe;
      if (h && g && !g.widget.isDestroyed()) { seen.frames++;
        const w = g.widget, on = getComputedStyle(h.querySelector('canvas')).opacity !== '0' && !h.classList.contains('arriving'), layers = w.scene.imageryLayers;
        if ((window.__svGlobeBorders?.names.length ?? 0) > 0 && !(layers.length && layers.get(0).alpha === 1)) seen.early++;
        if (on && w.camera.positionCartographic.height > 1e6) seen.bare++; }
      if (!seen.done) requestAnimationFrame(look); }; look(); }""")
    with open(os.path.join(pg.env["data"], "calm.csv"), "w") as f:
        f.write("Time,A.lat,A.lon,A.alt\n" + "".join(f"{i},{32.75 + i * 1e-4:.6f},{35.4 + i * 1e-4:.6f},700\n" for i in range(200)))
    open_files(pg, "calm.csv")
    pg.evaluate("""(() => { const s = window.__sv.state(), r = s.runs.find((x) => x.name === 'calm.csv').id, ws = structuredClone(s.ws);
      Object.assign(ws.tabs[0].plots[0], { mode: '3d', signals: [], objects: [{ id: 'A', name: 'A', kind: 'uav', color: '#1F6FC5', lat: r + '/A.lat', lon: r + '/A.lon', alt: r + '/A.alt' }] });
      window.__sv.setState({ geoBase: 'offline', ws }); })()""")
    map_drawn(pg, "A")
    pg.wait_for_function("!document.querySelector('.globe3d-host').classList.contains('arriving') && window.__svGlobe.widget.scene.imageryLayers.get(0).alpha === 1", timeout=90000)
    seen = pg.evaluate("Object.assign(window.__svSeen, { done: true })")
    assert seen["frames"] > 3 and seen["early"] == 0 and seen["bare"] == 0, seen


EVENTS = "(() => { const { widget: w, Cesium: C } = window.__svGlobe, out = []; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i); if (p instanceof C.LabelCollection) for (let k = 0; k < p.length; k++) out.push(p.get(k).text); } return out; })()"


@pytest.fixture()
def quad(pg):
    """A person's own quadrotor: four motor outputs, a mode with names, a target, an object with no class - on a map he makes."""
    with open(os.path.join(pg.env["data"], "quad.csv"), "w") as f:
        f.write("Time,mode,A.lat,A.lon,A.alt,A.roll,A.pitch,A.yaw,B.lat,B.lon,B.alt,v.x,v.y,RCOU.C1,RCOU.C2,RCOU.C3,RCOU.C4,T.lat,T.lon\n")
        for i in range(300):
            f.write(f"{i * 0.5},{'CLIMB' if i < 100 else 'SURVEY' if i < 220 else 'RETURN'},{32.75 + i * 5e-5:.7f},35.4,{300 + min(i, 100)},2,3,0,{32.75 + i * 5e-5:.7f},35.402,400,11.1,0,1500,1510,1520,{1500 + i % 50},32.77,35.41\n")
    open_files(pg, "quad.csv")
    pg.evaluate("""(() => { const s = window.__sv.state(), r = s.runs.find((x) => x.name === 'quad.csv').id, ws = structuredClone(s.ws), p = ws.tabs[0].plots[0];
      const o = (n, c, k) => ({ id: n, name: n, kind: 'aircraft', color: c, lat: r + '/' + n + '.lat', lon: r + '/' + n + '.lon', alt: r + '/' + n + '.alt', ...k });
      Object.assign(p, { mode: '3d', signals: [], showReadout: false, objects: [o('A', '#1F6FC5', { yaw: r + '/A.yaw', pitch: r + '/A.pitch', roll: r + '/A.roll' }), o('B', '#D55E00', {}),
        o('T', '#E03131', { alt: null, aim: 'target', trail: false })], primaryObject: 'A' });
      window.__sv.setState({ geoBase: 'offline', ws, cursor: { ...s.cursor, on: true, t1: 50 } }); })()""")
    map_drawn(pg, "A", "B")
    return pg


def test_the_modes_and_the_moving_parts_are_on_any_map(quad):
    """What the map of a run the app opened shows by itself, on a map a person made: where the mode changed, on and off;
    the parts that turn stand still when asked."""
    pg = quad
    assert "SURVEY" not in pg.evaluate(EVENTS)
    _events(pg, "names")
    pg.wait_for_function(f"['CLIMB', 'SURVEY', 'RETURN'].every((m) => {EVENTS}.includes(m))", timeout=20000)
    _shot(pg, "own_map_modes.png")
    pg.locator(".map-more-btn").click()
    assert pg.locator(".g3-events").input_value() == "names" and pg.locator(".map-parts").get_attribute("aria-pressed") == "true"
    pg.keyboard.press("Escape")
    _events(pg, "off")
    pg.wait_for_function(f"!{EVENTS}.includes('SURVEY')")
    assert S(pg, f"{PLOT}.showEvents") is False
    _tools(pg, ".map-parts")
    assert S(pg, f"{PLOT}.partsStill") is True
    _tools(pg, ".map-parts")
    assert S(pg, f"{PLOT}.partsStill ?? null") is None


def _edit(pg, name):
    pg.evaluate(f"window.__sv.setState({{ objectDialog: {{ plotId: window.__sv.state().ws.tabs[0].plots[0].id, objectId: '{name}' }} }})")
    pg.wait_for_selector(".obj-dialog")


def _pick_vel(pg, i, name):
    pg.locator(".obj-velocity .picker-btn").nth(i).click()
    pg.locator(".picker-pop input").fill(name)
    pg.keyboard.press("Enter")


def test_an_objects_kind_its_aim_and_its_velocity_are_chosen_by_hand(quad):
    """The names of a quadrotor draw a quadrotor; a person can say it is an aeroplane. The line to a target starts at the
    object chosen, and a velocity its names do not tell is chosen in the form."""
    pg = quad
    _edit(pg, "A")
    kinds = pg.locator(".obj-kind")
    assert pg.locator(".obj-kind.on").inner_text() == "Drone"                      # what it is drawn as, by its names
    kinds.first.click()
    _pick_vel(pg, 0, "v.x")
    assert pg.locator(".obj-save").is_disabled() and "needs its north and its east" in pg.locator(".obj-dialog").inner_text()
    _pick_vel(pg, 1, "v.y")
    pg.screenshot(path=os.path.join(os.environ["SV_SHOTS"], "object_dialog.png")) if os.environ.get("SV_SHOTS") else None
    pg.locator(".obj-save").click()
    o = S(pg, f"{PLOT}.objects[0]")
    assert o["kind"] == "aircraft" and o["kindSet"] is True and [x.split("/")[1] for x in o["vel"][:2]] == ["v.x", "v.y"] and o["vel"][2] is None, o
    _edit(pg, "T")
    pg.locator(".obj-aim-from").select_option(label="B")
    pg.locator(".obj-save").click()
    assert S(pg, f"{PLOT}.objects[2].aimFrom") == "B"


def test_the_line_over_plots_and_a_saved_template_of_ones_own(quad):
    """The line of what stands out over a person's own plots, and his own template brings the map back as he drew it."""
    pg = quad
    _tools(pg, ".map-curtain"); _events(pg, "names")
    save_as_template(pg)
    pg.wait_for_selector(".tpl-editor")
    pg.locator(".tpl-editor input").first.fill("My map")
    pg.locator(".tpl-editor .btn.primary").click()
    pg.wait_for_selector(".tpl-details h3:has-text('My map')")
    pg.locator(".tpl-actions .btn.primary").click()                                # opened again, beside the first
    pg.wait_for_function("window.__sv.state().ws.tabs.length === 2")
    p = S(pg, "s.ws.tabs[1].plots[0]")
    assert p["curtain"] is False and p["showEvents"] is True and p["showReadout"] is False and [o["name"] for o in p["objects"]] == ["A", "B", "T"], p
    # the line, over plots of his own
    pg.evaluate("""(() => { const s = window.__sv.state(), r = s.runs.find((x) => x.name === 'quad.csv').id, ws = structuredClone(s.ws);
      ws.tabs = [{ ...ws.tabs[0], name: 'Mine', runLine: undefined, plots: [{ id: 'mine', title: '', signals: [{ sig: r + '/A.alt', color: '#1F6FC5', width: 1.5, scale: 1, offset: 0 }] }] }]; ws.activeTab = ws.tabs[0].id;
      window.__sv.setState({ ws }); })()""")
    pg.wait_for_selector(".plot .u-over")
    assert pg.locator(".run-answer").count() == 0
    pg.locator(".plot .plot-more").first.click()
    pg.locator(".menu.ctx button[data-cmd='plot-this']").hover()
    # an answer that failed says so and can be asked again: silence reads as "nothing stands out"
    line = "**/api/runs/*/line?*"
    pg.route(line, lambda r: r.abort())
    menu_item(pg, "What stands out, over the plots")
    pg.wait_for_selector(".ra-failed", timeout=30000)
    assert pg.locator(".run-answer").count() == 0
    pg.unroute(line)
    pg.locator(".ra-failed button").click()
    pg.locator(".run-answer[data-step=look]").wait_for(timeout=30000)
    assert pg.locator(".ra-failed").count() == 0
    pg.locator(".run-answer .ra-close").click()
    pg.wait_for_selector(".run-answer", state="detached")


def test_a_small_vehicle_is_looked_at_from_near_before_the_camera_sits_in_it(quad):
    """The owner, 2026-12-26: a drone vanished at 4 m, before a detail of it was seen. The wheel comes to its body, and only then into it."""
    pg = quad
    pg.evaluate("window.__sv.setState(s => { const ws = structuredClone(s.ws), p = ws.tabs[0].plots[0]; p.objects = p.objects.filter((o) => o.id === 'A'); p.followObject = 'A'; return { ws }; })")
    pg.wait_for_function("(() => { const { widget: w, Cesium: C } = window.__svGlobe; return !C.Matrix4.equals(w.camera.transform, C.Matrix4.IDENTITY); })()", timeout=30000)   # held to it
    camera_rests(pg)
    now = "(() => { const { widget: w, Cesium: C } = window.__svGlobe; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i); if (p instanceof C.Model) return [p.show, C.Cartesian3.magnitude(w.camera.position)]; } })()"
    box = pg.locator(".globe3d canvas").first.bounding_box()
    pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    seen = []
    for _ in range(60):
        pg.mouse.wheel(0, -200); pg.wait_for_timeout(150)
        seen.append(pg.evaluate(now))
        if not seen[-1][0]:
            break
    near = min(d for shown, d in seen if shown)
    assert near < 2.5, seen                                                        # seen from as near as this ...
    assert not seen[-1][0] and seen[-1][1] < 1.3, seen[-4:]                           # ... and then the view from it
