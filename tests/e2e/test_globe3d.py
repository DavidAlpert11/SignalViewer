"""The 3D view: loads without the internet, puts the objects' 3D models where they are at the
timeline's time with the right heading / pitch / roll, shows height above ground.

    python -m pytest tests/e2e/test_globe3d.py -q
(WebGL in headless Chromium is software-rendered here: slow, hence the long waits.)
"""
import json
import os
import tempfile
import urllib.request

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import empty_start, until  # noqa: E402
from test_features import menu_item, env, frames, camera_rests  # noqa: E402,F401


def more(pg, bar=".map-bar"):
    """RV9: the map bar's rest is under one ⋯ - open it (once) before using what is there."""
    if not pg.locator(f"{bar} .map-more-pop").count():
        pg.locator(f"{bar} .map-more-btn").first.click()


@pytest.fixture
def g3(env, gl_browser):
    d = env["data"]
    with open(os.path.join(d, "att_case.csv"), "w") as f:
        f.write("Time,GPS.Lat,GPS.Lng,GPS.Alt,ATT.Yaw,ATT.Pitch,ATT.Roll\n")
        for i in range(120):                                   # still, at 300 m over the sea; yaw 90, pitch 20, roll 30 (degrees)
            f.write(f"{i * 0.5},32.5,34.5,300,90,20,30\n")
    for r in json.loads(urllib.request.urlopen(env["url"] + "/api/runs").read()):
        urllib.request.urlopen(urllib.request.Request(env["url"] + f"/api/runs/{r['id']}", method="DELETE"))
    urllib.request.urlopen(urllib.request.Request(env["url"] + "/api/files/open", json.dumps({"paths": [os.path.join(d, "att_case.csv")]}).encode(),
                                                  {"Content-Type": "application/json"}))
    auto = os.path.join(env["home"], ".signalviewer", "autosave.json")
    for f in (auto, auto.replace("autosave.json", "ui_settings.json")):   # T18: settings too - each test starts like a new user
        if os.path.exists(f):
            os.remove(f)
    empty_start(env["home"])
    ctx = gl_browser.new_context(viewport={"width": 1100, "height": 800}, locale="en-US")
    pg = ctx.new_page()
    external = []
    pg.on("request", lambda r: external.append(r.url) if not r.url.startswith(env["url"]) and not r.url.startswith(("data:", "blob:")) else None)
    pg.goto(env["url"])
    pg.wait_for_selector(".app")
    pg.evaluate("fetch('/api/runs').then(r => r.json()).then(runs => window.__sv.setState({ runs }))")
    pg.wait_for_selector(".sig")
    rid = pg.evaluate("window.__sv.state().runs[0].id")
    pg.evaluate(f"""window.__sv.setState({{ geoBase: 'offline', ws: (() => {{ const ws = structuredClone(window.__sv.state().ws); const p = ws.tabs[0].plots[0];
        p.mode = '3d'; p.objects = [{{ id: 'a', name: 'Test', kind: 'aircraft', color: '#ff3030', lat: '{rid}/GPS.Lat', lon: '{rid}/GPS.Lng',
          alt: '{rid}/GPS.Alt', yaw: '{rid}/ATT.Yaw', pitch: '{rid}/ATT.Pitch', roll: '{rid}/ATT.Roll' }}]; return ws; }})() }})""")
    pg.wait_for_function("!!window.__svGlobe", timeout=90000)
    pg.wait_for_selector(".globe3d-readout", timeout=60000)
    pg.wait_for_function("document.querySelector('.globe3d-readout').textContent.includes('Roll')", timeout=60000)
    yield pg, external
    ctx.close()


MODEL_AXES = """(() => { const { widget: w, Cesium: C } = window.__svGlobe; let m = null;
  for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i); if (p instanceof C.Model) m = p; }
  const pos = C.Matrix4.getTranslation(m.modelMatrix, new C.Cartesian3());
  const carto = C.Cartographic.fromCartesian(pos);
  const inv = C.Matrix4.getMatrix3(C.Matrix4.inverse(C.Transforms.eastNorthUpToFixedFrame(pos), new C.Matrix4()), new C.Matrix3());
  const axis = (v) => { const r = C.Matrix3.multiplyByVector(C.Matrix4.getMatrix3(m.modelMatrix, new C.Matrix3()), v, new C.Cartesian3());
    const e = C.Matrix3.multiplyByVector(inv, r, new C.Cartesian3()); return [e.x, e.y, e.z]; };
  return { nose: axis(new C.Cartesian3(1, 0, 0)), right: axis(new C.Cartesian3(0, -1, 0)),
           lat: C.Math.toDegrees(carto.latitude), lon: C.Math.toDegrees(carto.longitude), h: carto.height }; })()"""


def test_model_heading_pitch_roll_and_place(g3):
    pg, _ = g3
    a = pg.evaluate(MODEL_AXES)
    (e, n, u), (re_, rn, ru) = a["nose"], a["right"]
    # heading 90 = east, pitch +20 = nose up
    assert e > 0.9 and abs(n) < 0.05 and abs(u - __import__("math").sin(__import__("math").radians(20))) < 0.02, a
    # roll +30 = right wing down (the right wing points south when heading east)
    assert rn < -0.5 and ru < -0.3, a
    assert abs(a["lat"] - 32.5) < 1e-6 and abs(a["lon"] - 34.5) < 1e-6 and abs(a["h"] - 300) < 0.5


def test_readout_and_nothing_from_the_internet(g3):
    pg, external = g3
    txt = pg.locator(".globe3d-readout").inner_text()
    assert "Alt 300.0 m" in txt and "AGL 300.0 m" in txt                  # over the sea: ground 0
    assert "Hdg 90.0°" in txt and "Pitch 20.0°" in txt and "Roll 30.0°" in txt   # R48-E3: one decimal per kind
    pg.wait_for_timeout(1500)                                              # guards "nothing happens": nothing is asked of the internet
    assert external == []


def test_small_pane_cards_are_chips_clear_of_the_bar(g3):
    """R48-E1: on a small pane the docks' cards are one-line chips that open on click (one at a time) and nothing
    lies over the camera bar; every value stays reachable."""
    pg, _ = g3
    pg.set_viewport_size({"width": 700, "height": 560})
    pg.wait_for_selector(".map-dock .dock-chip", timeout=15000)
    assert pg.locator(".globe3d-readout").count() == 0                       # collapsed to its chip
    box = lambda sel: pg.locator(sel).first.bounding_box()
    bar = box(".map-bar")
    for dock in pg.locator(".map-dock").all():
        d = dock.bounding_box()
        if d and d["height"]:
            assert d["y"] >= bar["y"] + bar["height"] - 1, (d, bar)            # the dock starts under the bar
    pg.locator(".map-dock-start .dock-chip").first.click()
    pg.wait_for_selector(".globe3d-readout")
    assert "Roll 30.0°" in pg.locator(".globe3d-readout").inner_text()
    pg.set_viewport_size({"width": 1100, "height": 800})                      # big again: the card is back as it was
    pg.wait_for_selector(".globe3d-readout")
    pg.wait_for_function("!document.querySelector('.map-dock .dock-chip')", timeout=15000)


def test_two_objects_at_one_point_have_one_label(g3):
    """Two objects at the same point (a comparison of two flights at their start): one label with both names - stacked, a name stood
    beside another object."""
    pg, _ = g3
    pg.evaluate("""(() => { const ws = structuredClone(window.__sv.state().ws); const p = ws.tabs[0].plots[0];
        p.objects = [p.objects[0], { ...p.objects[0], id: 'b', name: 'Second', color: '#30a0ff' }]; window.__sv.setState({ ws }); })()""")
    shown = """(() => { const { widget: w, Cesium: C } = window.__svGlobe; const out = [];
        for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
          if (p instanceof C.LabelCollection) for (let j = 0; j < p.length; j++) { const l = p.get(j); if (l.show && /Test|Second/.test(l.text)) out.push(l.text); } }
        return out; })()"""
    pg.wait_for_function(f"JSON.stringify({shown}) === JSON.stringify(['Test · Second'])", timeout=30000)


def test_follow_centres_the_camera_on_the_object(g3):
    pg, _ = g3
    pid = pg.evaluate("window.__sv.state().ws.tabs[0].plots[0].id")
    pg.evaluate(f"""window.__sv.setState({{ ws: (() => {{ const ws = structuredClone(window.__sv.state().ws);
        ws.tabs[0].plots[0].followObject = 'a'; return ws; }})() }})""")
    # the point in the middle of the view is the object (the camera looks straight at it) - once the flight ends
    centred = """(() => { const { widget: w, Cesium: C } = window.__svGlobe; let m = null;
      for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i); if (p instanceof C.Model) m = p; }
      const pos = C.Matrix4.getTranslation(m.modelMatrix, new C.Cartesian3());
      const dir = C.Cartesian3.normalize(C.Cartesian3.subtract(pos, w.camera.positionWC, new C.Cartesian3()), new C.Cartesian3());
      return C.Cartesian3.dot(dir, w.camera.directionWC); })()"""
    pg.wait_for_function(f"{centred} > 0.999", timeout=15000)
    r = pg.evaluate(centred)
    assert r > 0.999                                                # within ~2.5 degrees of the view's centre


def test_light_settings_without_graphics_acceleration(g3):
    pg, _ = g3
    soft = pg.evaluate("""(() => { const gl = document.createElement('canvas').getContext('webgl'); const e = gl.getExtension('WEBGL_debug_renderer_info');
      return /swiftshader|llvmpipe|softpipe|basic render|software/i.test(String(gl.getParameter(e ? e.UNMASKED_RENDERER_WEBGL : gl.RENDERER))); })()""")
    shown = pg.locator(".globe3d.light-mode").count() == 1
    assert shown == soft                                            # the badge exactly when drawing is in software
    if soft:
        assert pg.evaluate("window.__svGlobe.widget.scene.msaaSamples") == 1
        assert pg.evaluate("window.__svGlobe.widget.scene.globe.maximumScreenSpaceError") == 4


@pytest.fixture
def g3multi(env, gl_browser, request):
    """(a parameter: the hour, UTC, on the user's own clock) Three still objects: A at 32.5, 34.5, 300 m; B 0.01 deg east at 500 m; C 0.01 deg north at 300 m."""
    d = env["data"]
    for name, lat, lon, alt in (("obj_A.csv", 32.5, 34.5, 300), ("obj_B.csv", 32.5, 34.51, 500), ("obj_C.csv", 32.51, 34.5, 300)):
        with open(os.path.join(d, name), "w") as f:
            f.write("Time,Lat,Lon,Alt\n" + "".join(f"{i * 0.5},{lat},{lon},{alt}\n" for i in range(120)))
    for r in json.loads(urllib.request.urlopen(env["url"] + "/api/runs").read()):
        urllib.request.urlopen(urllib.request.Request(env["url"] + f"/api/runs/{r['id']}", method="DELETE"))
    urllib.request.urlopen(urllib.request.Request(env["url"] + "/api/files/open", json.dumps(
        {"paths": [os.path.join(d, n) for n in ("obj_A.csv", "obj_B.csv", "obj_C.csv")]}).encode(), {"Content-Type": "application/json"}))
    auto = os.path.join(env["home"], ".signalviewer", "autosave.json")
    for f in (auto, auto.replace("autosave.json", "ui_settings.json")):   # T18: settings too - each test starts like a new user
        if os.path.exists(f):
            os.remove(f)
    empty_start(env["home"])
    ctx = gl_browser.new_context(viewport={"width": 1200, "height": 800}, locale="en-US")
    pg = ctx.new_page()
    if getattr(request, "param", None) is not None:
        pg.clock.set_fixed_time(f"2026-12-24T{request.param:02d}:00:00Z")
    pg.goto(env["url"])
    pg.wait_for_selector(".app")
    pg.evaluate("fetch('/api/runs').then(r => r.json()).then(runs => window.__sv.setState({ runs }))")
    pg.wait_for_selector(".sig")
    ids = pg.evaluate("Object.fromEntries(window.__sv.state().runs.map(r => [r.name, r.id]))")
    objs = ",".join(f"{{ id: '{k}', name: '{k}', kind: 'aircraft', color: '{c}', lat: '{ids[f'obj_{k}.csv']}/Lat', lon: '{ids[f'obj_{k}.csv']}/Lon', alt: '{ids[f'obj_{k}.csv']}/Alt' }}"
                    for k, c in (("A", "#ff3030"), ("B", "#30a0ff"), ("C", "#30d070")))
    pg.evaluate(f"""window.__sv.setState({{ geoBase: 'offline', ws: (() => {{ const ws = structuredClone(window.__sv.state().ws); const p = ws.tabs[0].plots[0];
        p.mode = '3d'; p.objects = [{objs}]; return ws; }})() }})""")
    pg.wait_for_function("!!window.__svGlobe", timeout=90000)
    pg.wait_for_selector(".globe3d-readout", timeout=60000)
    yield pg
    ctx.close()


def test_related_objects_distance_line_and_box(g3multi):
    pg = g3multi
    assert pg.locator(".globe3d-readout b").inner_text() == "A"                # the first object is the primary
    # 1.26: the pair is chosen in the relation box, as on the 2D map; the compared object's numbers are there
    pg.locator(".globe3d .rel-panel select[aria-label='Compared with']").select_option("B")
    pg.locator(".globe3d .rel-panel .rel-view").click()                       # as a list
    more(pg, ".globe3d-bar"); pg.locator(".globe3d-bar select[aria-label='Third']").select_option("C")
    # A -> B on the WGS84 ellipsoid: 0.01 deg of longitude at 32.5 N = N cos(lat) dlon = 940 m; 200 m higher;
    # slant sqrt(940^2 + 200^2) = 961 m; bearing east
    pg.wait_for_function("(document.querySelector('.globe3d .rel-panel .rel-body') || {}).innerText?.includes('961')")
    box = pg.locator(".globe3d .rel-panel .rel-body").inner_text()
    assert "961 m" in box and "940 m" in box and "+200 m" in box and "90°" in box, box
    # A -> C (the third object) stays in the data box: 0.01 deg of latitude at 32.5 N = 1.109 km, same height, north
    pg.wait_for_function("document.querySelectorAll('.globe3d-readout .g3-rel').length === 1")
    rel = pg.locator(".globe3d-readout .g3-rel").all_inner_texts()
    assert rel[0].startswith("C: 1.11 km") and "Δh +0 m" in rel[0] and " 0°" in rel[0], rel[0]
    lines = pg.evaluate("""(() => { const { widget: w, Cesium: C } = window.__svGlobe; let n = 0;
      for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
        if (p instanceof C.PolylineCollection) for (let k = 0; k < p.length; k++) if (p.get(k).material.type === 'PolylineDash') n++; } return n; })()""")
    assert lines == 2                                                           # a dashed line to each
    more(pg, ".globe3d-bar"); pg.locator(".globe3d-bar button", has_text="Data").click()                 # the box can be hidden
    pg.wait_for_selector(".globe3d-readout", state="detached")
    assert pg.evaluate("window.__sv.state().ws.tabs[0].plots[0].showReadout") is False


def test_camera_on_the_object_zooms_towards_it(g3multi):
    pg = g3multi
    pg.locator(".globe3d .rel-panel select[aria-label='Compared with']").select_option("B")
    pg.locator(".globe3d .rel-panel .rel-swap").click()
    pg.locator(".globe3d-bar .g3-cam-object").click()                          # On the object
    probe = """(() => { const { widget: w, Cesium: C } = window.__svGlobe;
      const pos = C.Cartesian3.fromDegrees(34.51, 32.5, 500);
      const dir = C.Cartesian3.normalize(C.Cartesian3.subtract(pos, w.camera.positionWC, new C.Cartesian3()), new C.Cartesian3());
      return { d: C.Cartesian3.distance(w.camera.positionWC, pos), centre: C.Cartesian3.dot(dir, w.camera.directionWC) }; })()"""
    # the camera's flight to B has ended: B in the middle, and as far as it was a second ago (half way there it is in the middle too)
    pg.wait_for_function(f"(() => {{ const b = {probe}, t = performance.now(), w = window.__was; if (!w || Math.abs(w.d - b.d) > 1) {{ window.__was = {{ d: b.d, t }}; return false; }} return t - w.t > 1000 && b.centre > 0.999; }})()", timeout=60000)
    a = pg.evaluate(probe)
    assert a["centre"] > 0.999, a                                              # B in the middle
    # zoom in with the wheel away from the middle: the camera still goes towards B
    box = pg.locator(".globe3d-host").bounding_box()
    x, y = box["x"] + box["width"] * 0.2, box["y"] + box["height"] * 0.5       # (on the right the relation box begins a few pixels lower, and higher with other fonts)
    assert pg.evaluate("([x, y]) => document.elementFromPoint(x, y).tagName", [x, y]) == "CANVAS"
    pg.mouse.move(x, y)
    for _ in range(4):
        pg.mouse.wheel(0, -400)
    until(pg, 90000, nearer=f"{probe}.d < {a['d']} * 0.8", in_the_middle=f"{probe}.centre > 0.999")
    b = pg.evaluate(probe)
    assert b["d"] < a["d"] * 0.8 and b["centre"] > 0.999, (a, b)
    # another primary while centred: the camera moves to it
    pg.locator(".globe3d .rel-panel select[aria-label='Reference']").select_option("C")
    assert pg.evaluate("window.__sv.state().ws.tabs[0].plots[0].followObject") == "C"


@pytest.fixture
def g3move(env, gl_browser):
    """One object moving north: latitude 32.0 + t * 1e-4 (t = 0..100 s), at 300 m."""
    pg = _g3move(env, gl_browser)
    yield pg
    pg.context.close()


# the GPU's name as a graphics card's: the full effects (P9 - the last 10 s, the drop line) instead of the light mode
FAKE_GPU = """(() => { const f = WebGLRenderingContext.prototype.getParameter;
  WebGLRenderingContext.prototype.getParameter = function (p) { return (p === 0x9246 || p === 0x1F01) ? 'ANGLE (NVIDIA GeForce)' : f.call(this, p); }; })()"""


def _g3move(env, gl_browser, gpu=False):
    d = env["data"]
    with open(os.path.join(d, "obj_move.csv"), "w") as f:
        f.write("Time,Lat,Lon,Alt\n" + "".join(f"{i * 0.5},{32.0 + i * 0.5e-4:.6f},34.5,300\n" for i in range(201)))
    for r in json.loads(urllib.request.urlopen(env["url"] + "/api/runs").read()):
        urllib.request.urlopen(urllib.request.Request(env["url"] + f"/api/runs/{r['id']}", method="DELETE"))
    urllib.request.urlopen(urllib.request.Request(env["url"] + "/api/files/open", json.dumps({"paths": [os.path.join(d, "obj_move.csv")]}).encode(),
                                                  {"Content-Type": "application/json"}))
    auto = os.path.join(env["home"], ".signalviewer", "autosave.json")
    for f in (auto, auto.replace("autosave.json", "ui_settings.json")):   # T18: settings too - each test starts like a new user
        if os.path.exists(f):
            os.remove(f)
    empty_start(env["home"])
    ctx = gl_browser.new_context(viewport={"width": 1200, "height": 800}, locale="en-US")
    pg = ctx.new_page()
    if gpu:
        pg.add_init_script(FAKE_GPU)
    pg.goto(env["url"])
    pg.wait_for_selector(".app")
    pg.evaluate("fetch('/api/runs').then(r => r.json()).then(runs => window.__sv.setState({ runs }))")
    pg.wait_for_selector(".sig")
    rid = pg.evaluate("window.__sv.state().runs[0].id")
    pg.evaluate(f"""window.__sv.setState({{ geoBase: 'offline', cursor: {{ ...window.__sv.state().cursor, on: true, t1: 20 }},
        ws: (() => {{ const ws = structuredClone(window.__sv.state().ws); const p = ws.tabs[0].plots[0];
        p.mode = '3d'; p.objects = [{{ id: 'm', name: 'M', kind: 'drone', color: '#ff3030', lat: '{rid}/Lat', lon: '{rid}/Lon', alt: '{rid}/Alt' }}]; return ws; }})() }})""")
    pg.wait_for_function("!!window.__svGlobe", timeout=90000)
    pg.wait_for_selector(".globe3d-readout", timeout=60000)
    return pg


# the shown lines of the scene that end at the object (the glow of its last 10 s, the drop line to the ground)
AT_OBJECT = """(() => { const { widget: w, Cesium: C } = window.__svGlobe; let m = null; const cols = [];
  for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i); if (p instanceof C.Model && p.show) m = p; if (p instanceof C.PolylineCollection) cols.push(p); }
  const at = m ? C.Matrix4.getTranslation(m.modelMatrix, new C.Cartesian3()) : null; let n = 0;
  for (const c of cols) for (let i = 0; i < c.length; i++) { const l = c.get(i); if (!l.show || l.positions.length < 2) continue;
    if (at && l.positions.some((q) => C.Cartesian3.distance(q, at) < 0.5) && l.positions.length < 40) n++; }
  return { model: !!m, n, lines: cols.reduce((k, c) => { for (let i = 0; i < c.length; i++) if (c.get(i).show) k.push(c.get(i).positions.length); return k; }, []) }; })()"""


def test_no_trail_left_behind_when_the_time_leaves_the_track(env, gl_browser):
    """FI 17 (owner, 2026-12-10: scrubbing back and forth left pieces of trail drawn before): where the object has no
    place - past its end, before its start - its glow of the last 10 s and its drop line go with its model, and they
    come back at the new place when the time is on the track again."""
    pg = _g3move(env, gl_browser, gpu=True)
    try:
        pg.wait_for_function("Object.values(window.__svWow || {}).some((v) => v.light === false)", timeout=30000)
        at_lat(pg, 32.0 + 20 * 1e-4)
        pg.wait_for_function(f"{AT_OBJECT}.n >= 2", timeout=20000)          # the glow and the drop line, at the object
        shown = pg.evaluate(AT_OBJECT)["lines"]
        pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, t1: 150 } })")   # past the end (100 s)
        pg.wait_for_function(f"!{AT_OBJECT}.model", timeout=20000)
        frames(pg, 3)
        after = pg.evaluate(AT_OBJECT)["lines"]
        assert len(after) <= len(shown) - 2, (shown, after)                 # the glow and the drop line went too
        pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, t1: 60 } })")
        at_lat(pg, 32.0 + 60 * 1e-4)
        pg.wait_for_function(f"{AT_OBJECT}.n >= 2", timeout=20000)          # back, at the new place
    finally:
        pg.context.close()


MODEL_LAT = """(() => { const { widget: w, Cesium: C } = window.__svGlobe; let m = null;
  for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i); if (p instanceof C.Model) m = p; }
  return C.Math.toDegrees(C.Cartographic.fromCartesian(C.Matrix4.getTranslation(m.modelMatrix, new C.Cartesian3())).latitude); })()"""


def at_lat(pg, lat, timeout=10000):
    """T2: the model is drawn at this latitude (instead of a fixed sleep)."""
    pg.wait_for_function(f"Math.abs({MODEL_LAT} - {lat}) < 2e-6", timeout=timeout)


ON = """(() => { const { widget: w, Cesium: C } = window.__svGlobe; let m = null;
  for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i); if (p instanceof C.Model) m = p; }
  const at = C.Matrix4.getTranslation(m.modelMatrix, new C.Cartesian3());
  const dir = C.Cartesian3.normalize(C.Cartesian3.subtract(at, w.camera.positionWC, new C.Cartesian3()), new C.Cartesian3());
  return { d: C.Cartesian3.distance(w.camera.positionWC, at), centre: C.Cartesian3.dot(dir, w.camera.directionWC), shown: m.show,
           hdg: C.Math.toDegrees(w.camera.heading), lat: C.Math.toDegrees(C.Cartographic.fromCartesian(at).latitude) }; })()"""


def test_on_the_object_down_to_sitting_on_it(g3move):
    """Owner, 2026-11-16: On the object - the camera stays on it while the replay moves it; the wheel goes
    towards the object itself, all the way to sitting on it (its own model hidden there); a drag turns the
    look around it, and the turn is kept as it moves."""
    pg = g3move
    at_lat(pg, 32.0 + 20 * 1e-4)
    pg.locator(".globe3d-bar .g3-cam-object").click()
    pg.wait_for_function(f"{ON}.centre > 0.999", timeout=20000)
    b = pg.locator(".globe3d-host").bounding_box()
    cx, cy = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
    pg.mouse.move(b["x"] + b["width"] * 0.8, b["y"] + b["height"] * 0.3)   # away from the middle: still towards it
    for _ in range(80):
        pg.mouse.wheel(0, -600); pg.wait_for_timeout(100)
        now = pg.evaluate(ON)
        if now["d"] < 4 and not now["shown"]:                                    # (at its body, 15 m at most: 2026-12-26)
            break
    pg.wait_for_function(f"(() => {{ const c = {ON}; return c.d < 4 && !c.shown; }})()", timeout=20000)   # on it, its model hidden
    for _ in range(3):
        pg.locator(".globe3d-bar .geo-zoom-in").click()                         # + never goes past it
    pg.wait_for_timeout(300)                                               # guards "nothing happens": + does not carry the camera past it
    c = pg.evaluate(ON)
    assert 0.5 < c["d"] < 4 and c["centre"] > 0.99, c
    # sitting on it: the flight display by default - a picture: the wheel goes through it to the map
    pg.wait_for_selector(".g3-fd")
    assert pg.evaluate("getComputedStyle(document.querySelector('.g3-fd')).pointerEvents") == "none"
    # a drag turns the look around it
    h0 = c["hdg"]
    pg.mouse.move(cx, cy)
    pg.mouse.down()
    pg.mouse.move(cx - 250, cy, steps=10)
    pg.mouse.up()
    pg.wait_for_function(f"(() => {{ const c = {ON}; const d = Math.abs(((c.hdg - {h0}) % 360 + 540) % 360 - 180); return d > 20; }})()", timeout=10000)
    c = pg.evaluate(ON)
    assert c["d"] < 4, c
    # the replay moves the object: the camera goes with it, turned the same way
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, t1: 80 } })")
    at_lat(pg, 32.0 + 80 * 1e-4)
    pg.wait_for_function(f"(() => {{ const c = {ON}; return c.d < 4 && Math.abs(c.lat - {32.0 + 80 * 1e-4}) < 1e-6; }})()", timeout=20000)
    c2 = pg.evaluate(ON)
    assert abs(((c2["hdg"] - c["hdg"]) % 360 + 540) % 360 - 180) < 1, (c, c2)
    # out again with the wheel: the model shows
    pg.mouse.move(cx, cy)
    for _ in range(10):
        pg.mouse.wheel(0, 600)
    pg.wait_for_function(f"(() => {{ const c = {ON}; return c.d > 30 && c.shown; }})()", timeout=20000)


def test_own_time_is_independent_of_the_timeline(g3move):
    pg = g3move
    at_lat(pg, 32.0 + 20 * 1e-4)
    assert abs(pg.evaluate(MODEL_LAT) - (32.0 + 20 * 1e-4)) < 2e-6                # shared: at the timeline's t = 20
    more(pg, ".globe3d-bar"); pg.locator(".globe3d-bar button", has_text="Own time").click()
    pg.wait_for_selector(".g3-own")
    assert pg.evaluate("window.__sv.state().ws.tabs[0].plots[0].ownTime") == 20     # starts where the timeline was
    # the timeline moves: this view does not
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, t1: 80 } })")
    frames(pg, 3)                                                                     # (T2) drawn
    assert abs(pg.evaluate(MODEL_LAT) - (32.0 + 20 * 1e-4)) < 2e-6
    # its own playback moves it; the timeline's time stays
    pg.locator(".g3-own select").select_option("10")
    pg.locator(".g3-own .iconbtn").click()
    pg.wait_for_function(f"{MODEL_LAT} > {32.0 + 25 * 1e-4}", timeout=15000)       # its own playback moved it
    pg.locator(".g3-own .iconbtn").click()
    lat = pg.evaluate(MODEL_LAT)
    assert lat > 32.0 + 25 * 1e-4, lat
    assert pg.evaluate("window.__sv.state().cursor.t1") == 80
    own = pg.evaluate("window.__sv.state().ws.tabs[0].plots[0].ownTime")
    assert own > 25                                                                 # kept when paused
    # dragging its own bar to the start
    pg.locator(".g3-own input[type=range]").fill("0")
    at_lat(pg, 32.0)
    assert abs(pg.evaluate(MODEL_LAT) - 32.0) < 2e-6
    # shared again: back on the timeline's time
    more(pg, ".globe3d-bar"); pg.locator(".globe3d-bar button", has_text="Own time").click()                       # pressed again: the time line's
    pg.wait_for_selector(".g3-own", state="detached")
    at_lat(pg, 32.0 + 80 * 1e-4)
    assert abs(pg.evaluate(MODEL_LAT) - (32.0 + 80 * 1e-4)) < 2e-6
    assert pg.evaluate("window.__sv.state().ws.tabs[0].plots[0].ownTime") is None


def test_measure_two_points_on_the_ground(g3multi):
    pg = g3multi
    # the ground's detail first: while only the coarse terrain is in, heights there are smeared from far
    # mountains and a click lands on that (a globe measures what it shows)
    pg.wait_for_function("(() => { const w = window.__svGlobe.widget; w.scene.requestRender(); return w.scene.globe.tilesLoaded; })()",
                         timeout=90000, polling=500)
    more(pg, ".globe3d-bar"); pg.locator(".globe3d-bar button", has_text="Measure").click()
    pg.wait_for_selector(".g3-measure:has-text('first point')")
    # where two known places are on the screen: 32.5 N and 32.51 N at 34.5 E (sea: height 0).
    # They must BE on the screen: how much the camera shows depends on the view's shape (e.g. the
    # Inspector open or closed), so zoom out until both are inside - a ground distance does not
    # depend on the zoom.
    where = """(() => { const { widget: w, Cesium: C } = window.__svGlobe; const r = w.scene.canvas.getBoundingClientRect();
      const T = C.SceneTransforms.worldToWindowCoordinates || C.SceneTransforms.wgs84ToWindowCoordinates;
      const pts = [[34.5, 32.5], [34.5, 32.51]].map(([lo, la]) => { const p = T(w.scene, C.Cartesian3.fromDegrees(lo, la, 0)); return p ? [r.left + p.x, r.top + p.y] : null; });
      const m = 20, inside = pts.every((p) => p && p[0] > r.left + m && p[0] < r.right - m && p[1] > r.top + m && p[1] < r.bottom - m);
      return { pts, inside }; })()"""
    for _ in range(6):
        got = pg.evaluate(where)
        if got["inside"]:
            break
        pg.evaluate("(() => { const w = window.__svGlobe.widget; w.camera.zoomOut(w.camera.positionCartographic.height * 0.4); w.scene.requestRender(); })()")
        pg.wait_for_function("(() => { const w = window.__svGlobe.widget; w.scene.requestRender(); return w.scene.globe.tilesLoaded; })()",
                             timeout=90000, polling=500)
    assert got["inside"], got
    pts = got["pts"]
    for x, y in pts:
        pg.mouse.click(x, y)
    pg.wait_for_function("/Ground [\\d.,]+ k?m/.test(document.querySelector('.g3-measure')?.textContent || '')")
    txt = pg.locator(".g3-measure").inner_text()
    import re
    ground = re.search(r"Ground ([\d.,]+) (k?m)", txt)
    metres = float(ground.group(1).replace(",", "")) * (1000 if ground.group(2) == "km" else 1)
    assert abs(metres - 1109) < 25, txt                          # 0.01 deg of latitude at 32.5 N on WGS84
    assert pg.evaluate("""(() => { const { widget: w, Cesium: C } = window.__svGlobe; let n = 0;
      for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i); if (p instanceof C.PointPrimitiveCollection) n += p.length; } return n; })()""") >= 2
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".g3-measure", state="detached")


@pytest.mark.parametrize("g3multi", [9, 21], indirect=True, ids=["morning", "night"])
def test_log_events_on_the_track_and_image(g3multi):
    """... at any hour of the user's day: without graphics acceleration the models were lit by the computer's own clock's sun"""
    pg = g3multi
    rid = pg.evaluate("window.__sv.state().runs.find(r => r.name === 'obj_A.csv').id")
    # events of A's file (as a flight log would give them): an error and a mode change
    pg.evaluate(f"""window.__sv.setState({{ logs: {{ ...window.__sv.state().logs, '{rid}': {{ timeOffset: 0, params: [], events: [
        {{ t: 10, kind: 'error', text: 'GPS glitch', level: 'error' }}, {{ t: 30, kind: 'mode', text: 'LOITER', level: 'info' }},
        {{ t: 40, kind: 'msg', text: 'just info', level: 'info' }}] }} }} }})""")
    more(pg, ".globe3d-bar"); pg.locator(".globe3d-bar .g3-events").wait_for()
    count = """(() => { const { widget: w, Cesium: C } = window.__svGlobe; let n = 0;
      for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i); if (p instanceof C.LabelCollection)
        for (let k = 0; k < p.length; k++) if (['GPS glitch', 'LOITER'].includes(p.get(k).text)) n++; } return n; })()"""
    pg.wait_for_function(count + " === 1")                        # the error by its text, the mode change as a dot (its name on a hover)
    more(pg, ".globe3d-bar"); pg.locator(".globe3d-bar .g3-events").select_option("names")
    pg.wait_for_function(count + " === 2")                        # both; not the plain message
    more(pg, ".globe3d-bar"); pg.locator(".globe3d-bar .g3-events").select_option("off")
    pg.wait_for_function(count + " === 0")
    # the view as a PNG file
    # F36: a folder of its own, given as a full path in the name box (the dialog takes a full path
    # as it is). Typing the folder into the address box and saving at once can race the folder's
    # listing - on Windows the shared Temp folder has thousands of files and lists slowly, and the
    # picture then goes to the folder the dialog is still in (the likely cause of the owner's run).
    out = os.path.join(tempfile.mkdtemp(prefix="sv_g3_"), "g3_view_test.png")
    pg.locator(".plot:has(.globe3d) .plot-more").click()                      # 26.U3: in the plot's ⋯ menu
    pg.locator(".menu.ctx button", has_text="Save / export").hover()             # review: in its Save / export submenu
    pg.locator(".menu.ctx button", has_text="high resolution").click()          # twice the pixels, for a report
    pg.wait_for_selector(".dialog-foot input")
    pg.locator(".dialog-foot input").fill(out)
    pg.locator(".dialog-foot .btn.primary").click()
    for _ in range(120):                    # software WebGL under load: the picture can take a while
        if os.path.exists(out):
            break
        pg.wait_for_timeout(250)
    if not os.path.exists(out):                 # say what the app said (an error toast), not only "no file"
        raise AssertionError(f"no {out}; toasts: {pg.locator('.toast').all_inner_texts()}")
    data = open(out, "rb").read()
    assert data.startswith(b"\x89PNG")
    # a real picture, not an empty canvas: many colours, and object A's red model in it
    import numpy as np
    from PIL import Image
    im = np.asarray(Image.open(out).convert("RGB")).astype(int).reshape(-1, 3)
    assert len(np.unique(im, axis=0)) > 100
    assert ((im[:, 0] > 180) & (im[:, 1] < 90) & (im[:, 2] < 90)).sum() > 20


def test_remove_the_3d_view_and_undo(g3multi):
    pg = g3multi
    P = "window.__sv.state().ws.tabs[0].plots[0]"
    pg.locator(".plot:has(.globe3d) .plot-more").click()                      # 26.U3: in the plot's ⋯ menu
    menu_item(pg, "Remove the 3D view")
    pg.wait_for_selector(".globe3d", state="detached")
    assert pg.evaluate(f"[{P}.mode, {P}.objects.length]") == ["time", 0]
    pg.keyboard.press("Control+z")                                              # back, with its objects
    pg.wait_for_selector(".globe3d-bar", timeout=60000)
    assert pg.evaluate(f"[{P}.mode, {P}.objects.length]") == ["3d", 3]
    # "Remove all lines (keep the plot)" (was Clear plot) works on a plot that holds only objects (it was disabled for it)
    pg.locator(".plot .plot-more").first.click()
    pg.locator(".menu.ctx button[data-cmd='plot-lines']").hover()      # (DS2: Its lines ▸)
    item = pg.locator(".menu.ctx.sub button[data-cmd='plot-clear']")
    assert item.is_enabled()
    item.click()
    assert pg.evaluate(f"[{P}.mode, {P}.objects.length]") == ["3d", 0]


CAM = """(() => { const { widget: w, Cesium: C } = window.__svGlobe;
  const at = (lon, lat, h) => C.Cartesian3.fromDegrees(lon, lat, h);
  const toward = (p) => C.Cartesian3.dot(C.Cartesian3.normalize(C.Cartesian3.subtract(p, w.camera.positionWC, new C.Cartesian3()), new C.Cartesian3()), w.camera.directionWC);
  const A = at(34.5, 32.5, 300), B = at(34.51, 32.5, 500);
  const inv = C.Matrix4.getMatrix3(C.Matrix4.inverse(C.Transforms.eastNorthUpToFixedFrame(A), new C.Matrix4()), new C.Matrix3());
  const d = C.Matrix3.multiplyByVector(inv, w.camera.directionWC, new C.Cartesian3());
  return { a: toward(A), b: toward(B), e: d.x, n: d.y, u: d.z, dist: C.Cartesian3.distance(w.camera.positionWC, A) }; })()"""


def test_two_cameras(g3multi):
    """Owner, 2026-11-16: the camera is Free or On the object (and From above, 2026-12-24); the hint follows the mode."""
    pg = g3multi
    seg = pg.locator(".globe3d-bar .g3-seg").first
    assert seg.locator("button").all_inner_texts() == ["Free", "From above", "From the side", "On the object"]
    pg.locator(".globe3d-bar .g3-cam-object").click()
    assert pg.evaluate("[window.__sv.state().ws.tabs[0].plots[0].followObject, window.__sv.state().ws.tabs[0].plots[0].camera ?? null]") == ["A", None]
    pg.wait_for_function(f"(() => {{ const c = {CAM}; return c.a > 0.999; }})()", timeout=20000)   # A in the middle
    assert "turn around the object" in pg.locator(".g3-cam-hint").inner_text()
    pg.locator(".globe3d-bar .g3-cam-free").click()
    assert pg.evaluate("window.__sv.state().ws.tabs[0].plots[0].followObject") is None
    assert "drag to move" in pg.locator(".g3-cam-hint").inner_text()


def test_a_key_pressed_while_the_camera_flies_is_not_lost(g3multi):
    """2027-01-01 (red once on GitHub: 0, then an arrow, and the map stood still): a flight - Fit everything, to an object - held the camera to its
    end, and what was pressed meanwhile was taken back by its next picture. Each pair here is pressed at once, in the flight's first moment."""
    pg = g3multi
    P = "window.__sv.state().ws.tabs[0].plots[0]"
    HD = "(() => { const c = window.__svGlobe.widget.camera, p = c.positionCartographic; return { h: c.heading * 180 / Math.PI, lat: p.latitude * 180 / Math.PI, alt: p.height }; })()"
    turn = lambda a, b: (b - a + 540) % 360 - 180                               # noqa: E731
    step = lambda alt: max(20, alt / 6) / 111000                                # noqa: E731  (an arrow's: a sixth of the height, in degrees)
    def flying():
        return pg.evaluate("window.__svGlobe.widget.scene.tweens.length") > 0
    pg.locator(".globe3d").focus()
    camera_rests(pg)
    pg.keyboard.press("0"); camera_rests(pg)
    whole = pg.evaluate(HD)
    pg.keyboard.press("f"); camera_rests(pg)
    on_a = pg.evaluate(HD)
    # Fit everything and a step forward: everything in view, a step further north
    pg.keyboard.press("0"); assert flying()
    pg.keyboard.press("ArrowUp"); camera_rests(pg)
    now = pg.evaluate(HD)
    assert now["lat"] - whole["lat"] == pytest.approx(step(whole["alt"]), rel=0.1), (whole, now)
    # Fit everything and nearer
    pg.keyboard.press("f"); camera_rests(pg)
    pg.keyboard.press("0"); assert flying()
    pg.keyboard.press("+"); camera_rests(pg)
    assert pg.evaluate(HD)["alt"] < 0.85 * whole["alt"]
    # Fit everything and back on the object: on the object, by one flight, not two at once
    pg.keyboard.press("0"); assert flying()
    pg.keyboard.press("f"); assert not flying()
    camera_rests(pg)
    assert pg.evaluate(f"{P}.followObject") == "A"
    assert pg.evaluate(CAM)["a"] > 0.999
    # on the object and a look to the left: 10 degrees from where it looked (from everything, the way to A turns nothing)
    pg.keyboard.press("0"); camera_rests(pg)
    pg.keyboard.press("f"); camera_rests(pg)
    plain = pg.evaluate(HD)["h"]
    pg.keyboard.press("0"); camera_rests(pg)
    pg.keyboard.press("f"); pg.keyboard.press("ArrowLeft"); camera_rests(pg)
    assert turn(plain, pg.evaluate(HD)["h"]) == pytest.approx(-10, abs=1.5), (plain, on_a)
    assert pg.evaluate(CAM)["a"] > 0.999
    # free again and a step at once: no flight, and the step stays
    was = pg.evaluate(HD)
    pg.keyboard.press("f"); pg.keyboard.press("ArrowUp"); camera_rests(pg)
    assert pg.evaluate(f"{P}.followObject") is None
    d = pg.evaluate(HD)
    assert abs(d["lat"] - was["lat"]) > 0.7 * step(was["alt"]), (was, d)


def test_camera_keys_double_click_and_palette(g3multi):
    """2026-11-16: the 3D view's keys (F on the object / Free, arrows look around it or move over the ground,
    0 fits everything and sets Free), a double-click on an object puts the camera on it, Ctrl+K has the camera."""
    pg = g3multi
    P = "window.__sv.state().ws.tabs[0].plots[0]"
    HD = "(() => { const c = window.__svGlobe.widget.camera; return [c.heading * 180 / Math.PI, c.positionCartographic.latitude * 180 / Math.PI]; })()"
    pg.locator(".globe3d").focus()
    pg.keyboard.press("f")
    assert pg.evaluate(f"{P}.followObject") == "A"
    pg.wait_for_function(f"(() => {{ const c = {CAM}; return c.a > 0.999; }})()", timeout=20000)
    camera_rests(pg)                                                            # the flight there has ended
    h0 = pg.evaluate(HD)[0]
    pg.keyboard.press("ArrowLeft")                                              # look 10° to the left, still on A
    pg.wait_for_function(f"(() => {{ const d = ((({HD})[0] - {h0}) % 360 + 540) % 360 - 180; return Math.abs(d + 10) < 1.5; }})()", timeout=5000)
    assert pg.evaluate(CAM)["a"] > 0.999
    pg.keyboard.press("0")                                                      # Fit everything: Free
    assert pg.evaluate(f"{P}.followObject") is None
    camera_rests(pg)
    lat0 = pg.evaluate(HD)[1]
    pg.keyboard.press("ArrowUp")                                                # Free: forward over the ground
    pg.wait_for_function(f"Math.abs(({HD})[1] - {lat0}) > 1e-5", timeout=5000)
    # a double-click on C: the camera on C
    for _ in range(5):
        xy = pg.evaluate("""(() => { const { widget: w, Cesium: C } = window.__svGlobe;
            const p = C.SceneTransforms.worldToWindowCoordinates(w.scene, C.Cartesian3.fromDegrees(34.5, 32.51, 300));
            const b = w.scene.canvas.getBoundingClientRect(); return p ? [b.left + p.x, b.top + p.y] : null; })()""")
        pg.mouse.dblclick(xy[0], xy[1])
        try:
            pg.wait_for_function(f"{P}.followObject === 'C'", timeout=4000)
            break
        except Exception:
            continue
    assert pg.evaluate(f"{P}.followObject") == "C"
    # Ctrl+K: the camera on B, then Free
    # (the command clicked, not Enter: Enter can come before the list is filtered and run the recent one)
    pg.keyboard.press("Control+k"); pg.fill(".palette-input", "Map camera: on B"); pg.locator('.pal-item[data-cmd="camon-B"]').click()
    pg.wait_for_function(f"{P}.followObject === 'B'")
    pg.keyboard.press("Control+k"); pg.fill(".palette-input", "Map camera: Free"); pg.locator('.pal-item[data-cmd="camfree"]').click()
    pg.wait_for_function(f"{P}.followObject === null")


def test_finer_ground_arriving_does_not_blank_the_globe(g3multi):
    """Owner, 2026-11-16: "every ~10 s the map turns black" - finer heights arriving in the background (a new
    terrain version) replaced the terrain provider, which drops every tile on screen. Now the provider stays;
    the tiles asked afterwards carry the new version."""
    pg = g3multi
    n = {"v": 100}

    def version(route):
        n["v"] += 1
        route.fulfill(status=200, content_type="application/json", body=json.dumps({"version": n["v"]}))
    pg.route("**/api/terrain/version", version)
    asked = []
    pg.on("request", lambda r: asked.append(r.url) if "/api/terrain/" in r.url and "version" not in r.url else None)
    pg.evaluate("window.__tp = window.__svGlobe.widget.scene.terrainProvider")
    pg.wait_for_function("window.__svGlobe.widget.scene.globe.tilesLoaded", timeout=60000)
    for _ in range(2):                                                          # two polls, each a newer version
        pg.wait_for_event("response", lambda r: "/api/terrain/version" in r.url, timeout=30000)
    frames(pg)
    assert n["v"] >= 102
    assert pg.evaluate("window.__svGlobe.widget.scene.terrainProvider === window.__tp")
    asked.clear()
    pg.locator(".globe3d-bar .g3-cam-free").click()                            # somewhere new: new tiles
    pg.evaluate("""(() => { const { widget: w, Cesium: C } = window.__svGlobe;
      w.camera.setView({ destination: C.Cartesian3.fromDegrees(35.3, 33.1, 4000) }); w.scene.requestRender(); })()""")
    for _ in range(60):
        if any("v=10" in u for u in asked):
            break
        pg.wait_for_timeout(500)
    assert any("v=10" in u for u in asked), asked[:5]                            # asked with the newer version


def test_primary_secondary_in_3d(g3multi):
    """N7: a click on an object makes it the primary (Shift+click the secondary) and puts a thin ring around it - at rest there
    is none, it covered the vehicle; X swaps them while the view has the focus; the box shows the closure and the aspect."""
    pg = g3multi
    rings = "window.__svGlobe.widget.scene.primitives._primitives.find((p) => p.length !== undefined && p.get && p.length && p.get(0).id && String(p.get(0).id).startsWith('ring-'))"
    pg.locator(".globe3d .rel-panel select[aria-label='Compared with']").select_option("B")      # (one object until a second is chosen)
    pg.locator(".globe3d .rel-panel .rel-view").click()
    pg.locator(".globe3d .rel-panel .rel-body").wait_for(timeout=20000)
    assert not pg.evaluate(f"!!{rings}")
    assert "Aspect" in pg.locator(".globe3d .rel-panel .rel-body").inner_text()       # (closure: none, at the end of still tracks)
    # click on C: its place on the screen - asked again while the camera may still be settling (slow software GL)
    for _ in range(5):
        xy = pg.evaluate("""(() => { const { widget: w, Cesium: C } = window.__svGlobe;
            const p = C.SceneTransforms.worldToWindowCoordinates(w.scene, C.Cartesian3.fromDegrees(34.5, 32.51, 300));
            const b = w.scene.canvas.getBoundingClientRect(); return p ? [b.left + p.x, b.top + p.y] : null; })()""")
        assert xy
        pg.mouse.click(xy[0], xy[1])
        try:
            pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].primaryObject === 'C'", timeout=4000)
            break
        except Exception:
            continue
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].primaryObject === 'C'", timeout=20000)
    pg.wait_for_function(f"{rings}?.length === 1 && {rings}.get(0).id === 'ring-C'", timeout=20000)
    pg.keyboard.press("x")                                     # the click gave the view the focus
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].primaryObject === 'B'", timeout=20000)
    assert pg.evaluate("window.__sv.state().ws.tabs[0].plots[0].relatedObjects[0]") == "C"


def test_the_map_from_above_and_the_mouse_readout(g3):
    """P4: a 2D-era map (mode "geo" with objects) is drawn by the 3D view (Free since the two cameras); the
    mouse's readout shows the latitude / longitude under it - within 0.01° of the object under the mouse -
    the ground height there, and hides when the mouse leaves."""
    pg, _ = g3
    pg.evaluate("window.__sv.setState({ ws: (() => { const ws = structuredClone(window.__sv.state().ws); ws.tabs[0].plots[0].mode = 'geo'; return ws; })() })")
    pg.wait_for_function("""(() => { const g = window.__svGlobe; return g && g.widget && !g.widget.isDestroyed(); })()""", timeout=90000)
    pg.wait_for_selector(".globe3d-readout", timeout=60000)
    # the ground settled first (finer tiles arrive for a while): the readout is the pick at the moment the mouse moved
    pg.wait_for_function("window.__svGlobe.widget.scene.globe.tilesLoaded", timeout=60000)
    xy = pg.evaluate("""(() => { const { widget: w, Cesium: C } = window.__svGlobe;
      const T = C.SceneTransforms.worldToWindowCoordinates || C.SceneTransforms.wgs84ToWindowCoordinates;
      const p = T(w.scene, C.Cartesian3.fromDegrees(34.5, 32.5, 0)); const b = w.canvas.getBoundingClientRect();
      return [b.left + p.x, b.top + p.y]; })()""")
    pg.mouse.move(xy[0], xy[1])
    pg.wait_for_function("window.__svReadout && document.querySelector('.g3-readout')", timeout=30000)
    pg.wait_for_function("window.__svGlobe.widget.scene.globe.tilesLoaded", timeout=60000)
    pg.mouse.move(xy[0] + 1, xy[1]); pg.mouse.move(xy[0], xy[1])                             # read again on that ground
    pg.wait_for_function("document.querySelector('.g3-readout')?.textContent.includes('ground')", timeout=20000)          # (asked of the server)
    r = pg.evaluate("window.__svReadout")
    # the readout is the ground under the mouse: the globe's own pick there. Near the object, not on it: with
    # finer heights fetched (the network allowed) the sea floor here is 2.6 km down, and the point aimed at 0 m
    # meets that ground about 0.025 deg away in this tilted view (it failed in full runs only)
    g = pg.evaluate("""(([x, y]) => { const { widget: w, Cesium: C } = window.__svGlobe; const b = w.canvas.getBoundingClientRect();
      const ray = w.camera.getPickRay(new C.Cartesian2(x - b.left, y - b.top)); const p = w.scene.globe.pick(ray, w.scene);
      const c = C.Cartographic.fromCartesian(p); return { lat: C.Math.toDegrees(c.latitude), lon: C.Math.toDegrees(c.longitude) }; })""", xy)
    assert abs(r["lat"] - g["lat"]) < 0.001 and abs(r["lon"] - g["lon"]) < 0.001, (r, g)
    assert abs(r["lat"] - 32.5) < 0.05 and abs(r["lon"] - 34.5) < 0.05, r
    pg.wait_for_function("document.querySelector('.g3-readout')?.textContent.includes('ground')", timeout=20000)          # (finer ground arrived: asked again)
    assert pg.locator(".map-bar .g3-cam-free.on").count() == 1
    pg.mouse.move(2, 2)
    pg.wait_for_function("!document.querySelector('.g3-readout')", timeout=10000)


def test_small_pane_camera_bar_is_one_compact_row(g3):
    """R48-H2 / REV-S4: on a small pane the camera bar is one compact row - the track stays visible - and every camera action
    stays reachable (Free, On the object, + / - / fit, Story and the rest under ⋯)."""
    pg, _ = g3
    pg.set_viewport_size({"width": 700, "height": 560})
    pg.wait_for_selector(".map-dock .dock-chip", timeout=15000)
    pane = pg.locator(".globe3d").first.bounding_box()
    bar = pg.locator(".map-bar").first.bounding_box()
    print("PANE", pane, "BAR", bar)
    assert bar["height"] < pane["height"] / 4
    # REV-S4 (a): the pane is under 480 px - the bar is its ⋯ button alone, every camera action inside it
    assert pg.locator(".map-bar.map-bar-tiny").count()
    pg.locator(".map-bar .map-more-btn").first.click()
    for sel in (".g3-cam-free", ".g3-cam-above", ".g3-cam-object", ".geo-zoom-in", ".geo-zoom-out", ".geo-fit"):
        assert pg.locator(f".map-bar .map-more-pop {sel}").first.is_visible(), sel
    pg.locator(".map-bar .map-more-btn").first.click()


def test_borders_and_names_on_the_3d_map(g3):
    """FI 5b (owner: "what about the Offline map itself? There are no borders there"): the 3D map draws the country
    borders (drawn into the offline map's tiles - no layer more) and the names of countries and places, in the UI's language;
    the background picker's *Borders* switch takes both away and brings them back; a street map has neither (its
    tiles carry their own) - unless it does not answer and the offline map stands in for it."""
    pg, _ = g3
    down = {"v": False}
    pg.route("**/api/tiles/reach**", lambda route: route.fulfill(json={"down": down["v"]}))
    pg.route("**/api/tiles/osm/**", lambda route: route.fulfill(status=204, body=""))        # no real download in tests
    layers = "window.__svGlobe.widget.imageryLayers.length"
    pg.wait_for_function("window.__svGlobeBorders && window.__svGlobeBorders.layer === true", timeout=60000)
    assert pg.evaluate(layers) == 1                                        # the offline map, the borders in its tiles
    assert pg.evaluate("window.__svGlobeBorders.how") == "in the map"
    # the region from above: border tiles were drawn (in the page), the countries are named
    pg.evaluate("""(() => { const { widget: w, Cesium: C } = window.__svGlobe;
      w.camera.setView({ destination: C.Cartesian3.fromDegrees(34.5, 30.5, 1500000) }); w.scene.requestRender(); })()""")
    pg.wait_for_function("window.__svGlobeBorders.names.includes('Egypt') && window.__svGlobeBorders.names.includes('Jordan')", timeout=60000)
    pg.wait_for_function("(() => { const t = window.__svGlobeBorders.tiles; return t.drawn > t.empty && t.ms > 0; })()", timeout=60000)
    assert pg.evaluate("window.__svGlobeBorders.tiles.maxMs") < 500
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    pg.wait_for_function("window.__svGlobeBorders.layer && window.__svGlobeBorders.names.includes('מצרים')", timeout=60000)
    assert "Egypt" not in pg.evaluate("window.__svGlobeBorders.names")
    pg.evaluate("window.__sv.setState({ lang: 'en' })")
    pg.wait_for_function("window.__svGlobeBorders.names.includes('Egypt')", timeout=60000)
    # the switch
    pg.locator(".map-layers-btn").first.click()
    box = pg.locator(".map-layers-pop .ml-borders input")
    box.wait_for()
    assert box.is_checked()
    # (all of them in first: under load some were still being drawn when they were counted)
    pg.wait_for_function("(() => { const g = window.__svGlobe.widget; g.scene.requestRender(); return g.scene.globe.tilesLoaded; })()", timeout=60000)
    drawn = pg.evaluate("window.__svGlobeBorders.tiles.drawn")
    box.uncheck()
    pg.wait_for_function("window.__svGlobeBorders.layer === false && window.__svGlobeBorders.names.length === 0", timeout=30000)
    pg.wait_for_function("(() => { const g = window.__svGlobe.widget; g.scene.requestRender(); return g.scene.globe.tilesLoaded; })()", timeout=60000)
    assert pg.evaluate("window.__svGlobeBorders.tiles.drawn") == drawn         # the map's plain tiles: nothing drawn here
    box.check()
    pg.wait_for_function(f"window.__svGlobeBorders.layer === true && window.__svGlobeBorders.names.includes('Egypt') && window.__svGlobeBorders.tiles.drawn > {drawn}", timeout=60000)
    assert pg.evaluate(layers) == 1
    pg.keyboard.press("Escape")
    # a photo: the borders as a layer of their own over it (the photo's tiles come and fail by themselves)
    pg.route("**/api/tiles/satellite/**", lambda route: route.fulfill(status=204, body=""))
    pg.evaluate("window.__sv.setState({ geoBase: 'satellite' })")
    pg.wait_for_function(f"window.__svGlobeBorders.how === 'over' && window.__svGlobeBorders.names.includes('Egypt') && {layers} === 3", timeout=60000)
    # a street map: its own borders and names (no layer of ours, no switch)
    pg.evaluate("window.__sv.setState({ geoBase: 'osm' })")
    pg.wait_for_function(f"window.__svGlobeBorders.layer === false && window.__svGlobeBorders.names.length === 0 && {layers} === 2", timeout=30000)
    pg.locator(".map-layers-btn").first.click()
    pg.wait_for_selector(".map-layers-pop")
    assert pg.locator(".map-layers-pop .ml-borders").count() == 0
    pg.keyboard.press("Escape")
    # ... but when it does not answer, the offline map shows under it - with the borders and the names
    down["v"] = True
    pg.wait_for_function(f"window.__svGlobeBorders.layer === true && window.__svGlobeBorders.names.includes('Egypt') && {layers} === 2", timeout=60000)


def test_a_gltf_model_with_its_colours_at_a_place(g3, env):
    """IN6: a .glb (y up, two materials) at a place - drawn on the 3D map, one geometry instance per colour."""
    import sys
    sys.path.append(os.path.join(os.path.dirname(__file__), "..", "..", "backend", "tests"))
    from test_mesh import _glb                                   # the cube with two materials, its node tree
    pg, _ = g3
    path = _glb(__import__("pathlib").Path(env["data"]) / "block.glb")
    pg.evaluate(f"""window.__sv.setState(s => ({{ ws: {{ ...s.ws, places: [{{ id: 'm1', name: 'Block', kind: 'point', lat: 32.5, lon: 34.5, alt: 300,
        color: '#888888', model: {{ file: {json.dumps(path)} }} }}] }} }}))""")
    pg.wait_for_function("(window.__svModelsDrawn || []).includes('Block')", timeout=90000)
    assert pg.evaluate("window.__svModelParts.Block") == 2
