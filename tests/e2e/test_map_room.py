"""M5: the track between the panels over the 3D map, and what is written on it off each other, off the panels and off the window's edge.
Where there is room (1440x900, 1100x700) no place of a track is under a panel. Where there is none (900x600: a map 130-210 px high) the track
keeps 80 % of the size it has with no panels, and no more of it is covered than before. The first fit is made again only until the picture has
settled, and no longer once a person's pointer is on the map; after that only Fit moves the map, and an opened card stays where it is.

    python -m pytest tests/e2e/test_map_room.py -q
"""
import math
import os
import shutil

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import camera_rests, env, frames, open_files, pg, until  # noqa: E402,F401
from test_open_drawn import _drawn  # noqa: E402

EXAMPLES = os.path.join(os.path.dirname(__file__), "..", "..", "examples")
# the share of the tracks' places under a panel or off the map at 900x600 before M5 (56b9ed7c4; en, he), measured as here
BEFORE = {"gnc_end_to_end/mission_run.csv": (0.0, 0.0), "bridge_inspection/field_test.csv": (0.152, 0.019), "ardupilot_lanes.csv": (0.218, 0.180),
          "report_demo/mission_gust.csv": (0.0, 0.0), "gps_nmea/city_drive.nmea": (0.095, 0.0)}
PANELS = """const { widget: w, Cesium: C } = window.__svGlobe, me = w.canvas.getBoundingClientRect();
  const panels = [...document.querySelectorAll('.map-bar, .map-dock > *:not(.geo-readout), .g3-mini, .ground-note, .map-layers-btn')].map((e) => e.getBoundingClientRect()).filter((r) => r.width)
    .map((r) => ({ x: r.left - me.left, y: r.top - me.top, w: r.width, h: r.height }));
  const cross = (a, b) => a.x < b.x + b.w - 1 && b.x < a.x + a.w - 1 && a.y < b.y + b.h - 1 && b.y < a.y + a.h - 1;"""
# the places of the drawn tracks: how many are under a panel or outside the map, and how large they are drawn (the curtain is taken off: its foot is no track)
TRACK = "(() => {" + PANELS + """ let n = 0, bad = 0, x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
  for (let i = 0; i < w.scene.primitives.length; i++) { const c = w.scene.primitives.get(i); if (!(c instanceof C.PolylineCollection)) continue;
    for (let k = 0; k < c.length; k++) { const l = c.get(k); if (!l.show || l.positions.length < 3) continue;
      for (const p of l.positions) { const s = C.SceneTransforms.worldToWindowCoordinates(w.scene, p); if (!s) continue; n++;
        x0 = Math.min(x0, s.x); x1 = Math.max(x1, s.x); y0 = Math.min(y0, s.y); y1 = Math.max(y1, s.y);
        if (s.x < 0 || s.y < 0 || s.x > me.width || s.y > me.height || panels.some((r) => cross({ x: s.x - 1, y: s.y - 1, w: 2, h: 2 }, r))) bad++; } } }
  return { n, bad, w: x1 - x0, h: y1 - y0 }; })()"""
# the words with a ground of their own (how it ended, the tags, the heights) and the names: on each other, on a panel, over the edge
WORDS = "(() => {" + PANELS + """ const pen = document.createElement('canvas').getContext('2d'), said = [], bad = [];
  for (let i = 0; i < w.scene.primitives.length; i++) { const c = w.scene.primitives.get(i); if (!(c instanceof C.LabelCollection) || !c.show) continue;
    for (let k = 0; k < c.length; k++) { const l = c.get(k); if (!l.show || l.distanceDisplayCondition || !(l.showBackground || l.font.startsWith('600 13px'))) continue;
      const s = C.SceneTransforms.worldToWindowCoordinates(w.scene, l.position); if (!s) continue;
      pen.font = l.font; const rows = l.text.split('\\n'), wide = Math.max(...rows.map((r) => pen.measureText(r).width)), high = rows.length * parseFloat(l.font.split(' ')[1]);
      said.push({ t: l.text, w: wide, h: high, x: s.x + l.pixelOffset.x - (l.horizontalOrigin === C.HorizontalOrigin.CENTER ? wide / 2 : 0),
        y: s.y + l.pixelOffset.y - (l.verticalOrigin === C.VerticalOrigin.CENTER ? high / 2 : high) }); } }
  said.forEach((a, i) => { if (a.x < 0 || a.y < 0 || a.x + a.w > me.width || a.y + a.h > me.height) bad.push([a.t, 'edge']);
    if (panels.some((r) => cross(a, r))) bad.push([a.t, 'panel']); said.slice(i + 1).forEach((b) => { if (cross(a, b)) bad.push([a.t, b.t]); }); });
  return { n: said.length, bad }; })()"""
BOX = WORDS.replace("(() => {", "((name) => {", 1).replace("return { n: said.length, bad }; })()", "return said.find((x) => x.t.startsWith(name)); })")
PLACES = "(() => {" + PANELS + """ const out = [];
  for (let i = 0; i < w.scene.primitives.length; i++) { const c = w.scene.primitives.get(i); if (!(c instanceof C.PolylineCollection)) continue;
    for (let k = 0; k < c.length; k++) { const l = c.get(k); if (l.show && l.positions.length > 2) for (const p of l.positions) { const s = C.SceneTransforms.worldToWindowCoordinates(w.scene, p); if (s) out.push([s.x, s.y]); } } }
  return out; })()"""
CAMERA = "(() => { const c = window.__svGlobe.widget.camera; return [c.positionWC.x, c.positionWC.y, c.positionWC.z, c.heading, c.pitch].map((v) => Math.round(v * 100) / 100); })()"
HIDE = ".map-bar, .map-dock > *, .g3-mini, .g3-cam-hint, .g3-measure, .g3-own, .ground-note, .map-layers-btn, .globe3d-credits { display: none !important }"


def _first_look(pg, path):
    name = os.path.basename(path)
    shutil.copy(os.path.join(EXAMPLES, path), os.path.join(pg.env["data"], name))
    _drawn(pg, "short")
    open_files(pg, name, clear=False)
    pg.wait_for_function("window.__svGlobe?.widget.scene.globe.tilesLoaded && document.querySelector('.ground-note')", timeout=150000)
    pg.evaluate("window.__sv.state().commit((ws) => { for (const p of ws.tabs.find((t) => t.id === ws.activeTab).plots) p.curtain = false; return ws; })")


def _fit(pg):
    frames(pg, 4)
    pg.locator(".globe3d").focus()
    pg.keyboard.press("0")
    frames(pg, 4)
    camera_rests(pg)


def _look(pg, lang, size):
    pg.evaluate("(l) => window.__sv.setState({ lang: l })", lang)
    pg.set_viewport_size({"width": size[0], "height": size[1]})
    _fit(pg)


def _settled(pg):
    pg.wait_for_function("window.__svGlobe.widget.scene.globe.tilesLoaded && !document.querySelector('.globe3d[data-settling]')", timeout=60000)
    camera_rests(pg)


def _words_apart(pg):
    until(pg, f"(() => {{ const got = {WORDS}; return got.n > 0 && !got.bad.length; }})()", timeout=20000)


def _free_size(pg):
    """how large the track is drawn by a fit with no panel in its way"""
    style = pg.add_style_tag(content=HIDE)
    _fit(pg)
    free = pg.evaluate(TRACK)
    style.evaluate("(e) => e.remove()")
    _fit(pg)
    return free


@pytest.mark.parametrize("path", list(BEFORE))
def test_the_first_look_has_the_track_between_the_panels(pg, path):
    _first_look(pg, path)
    _settled(pg)                                                             # (the first look, as it comes: nothing pressed)
    until(pg, f"(() => {{ const t = {TRACK}; return t.n > 100 && !t.bad; }})()", timeout=20000)
    for i, lang in enumerate(("en", "he")):
        for size in ((1440, 900), (1100, 700)):
            _look(pg, lang, size)
            until(pg, f"(() => {{ const t = {TRACK}; return t.n > 100 && !t.bad; }})()", timeout=40000)
            _words_apart(pg)
        _look(pg, lang, (900, 600))
        until(pg, f"(() => {{ const t = {TRACK}; return t.n > 100 && t.bad <= {BEFORE[path][i] + 0.005} * t.n; }})()", timeout=40000)
        _words_apart(pg)
        got, free = pg.evaluate(TRACK), _free_size(pg)
        assert got["w"] >= 0.78 * free["w"] and got["h"] >= 0.78 * free["h"], (lang, got, free)      # (80 %, less the thinned places the fit reads)
        print("SHARE", path, lang, round(got["bad"] / got["n"], 3), "SIZE", round(got["w"] / free["w"], 2), round(got["h"] / free["h"], 2))


def test_a_pointer_over_the_map_moves_nothing(pg):
    pg.set_viewport_size({"width": 900, "height": 600})                      # (low: the pointer's box stands over the track)
    _first_look(pg, "ardupilot_lanes.csv")
    camera_rests(pg)
    was = pg.evaluate(CAMERA)
    box = pg.locator(".globe3d-host").bounding_box()
    for x, y in ((0.3, 0.6), (0.5, 0.6), (0.6, 0.7), (0.55, 0.65)):           # the pointer's position gets its box
        pg.mouse.move(box["x"] + x * box["width"], box["y"] + y * box["height"], steps=4)
    pg.locator(".g3-readout").wait_for()
    frames(pg, 30)
    camera_rests(pg)
    assert pg.evaluate(CAMERA) == was


def test_after_the_first_picture_only_fit_moves_the_map(pg):
    _first_look(pg, "ardupilot_lanes.csv")
    _settled(pg)
    was = pg.evaluate(CAMERA)
    pg.set_viewport_size({"width": 900, "height": 600})                      # other panels, another shape: nobody asked to be moved
    frames(pg, 30)
    camera_rests(pg)
    assert pg.evaluate(CAMERA) == was
    # the words are placed by where the track is in the map as it is now (the camera did not move: they were placed by where it had been)
    until(pg, f"(() => {{ const h = {BOX}('Highest'), on = {PLACES}; return h && !on.some(([x, y]) => x > h.x && x < h.x + h.w && y > h.y && y < h.y + h.h); }})()", timeout=20000)
    _fit(pg)
    assert pg.evaluate(CAMERA) != was


def test_fit_leaves_an_open_card_where_it_is(pg):
    pg.set_viewport_size({"width": 900, "height": 600})
    _first_look(pg, "bridge_inspection/field_test.csv")
    pg.locator(".ground-note .strong").wait_for(timeout=60000)                # (the words below are all there)
    _settled(pg)
    pg.evaluate("window.__sv.state().commit((ws) => { for (const p of ws.tabs.find((t) => t.id === ws.activeTab).plots) p.relHidden = false; return ws; })")
    for lang in ("en", "he"):
        _look(pg, lang, (900, 600))
    chip = pg.locator(".map-dock-away .dock-chip[data-card=rel]")             # (the fit moved it out of the track's way)
    chip.click()
    card = pg.locator(".map-dock-away .dock-open .rel-panel")
    card.wait_for()
    was = [chip.bounding_box(), card.bounding_box()]
    _fit(pg)
    assert [chip.bounding_box(), card.bounding_box()] == was


def _many(pg):
    """19 vehicles and a hundred points aimed at, on one map"""
    names = [f"v{i}" for i in range(19)]
    with open(os.path.join(pg.env["data"], "many.csv"), "w") as f:
        f.write("Time," + ",".join(f"{n}.{c}" for n in [*names, "w"] for c in ("lat", "lon", "alt")) + "\n")
        for i in range(600):
            k = i / 599
            row = [f"{32.70 + 0.03 * k + 0.0006 * j:.6f},{35.50 + 0.03 * math.sin(3 * k + j / 9):.6f},{100 + 5 * j + 40 * k:.1f}" for j in range(19)]
            row.append(f"{32.70 + 0.04 * (i // 6) / 99:.6f},{35.52 + 0.01 * ((i // 6) % 2):.6f},150")
            f.write(f"{i * 0.5}," + ",".join(row) + "\n")
    open_files(pg, "many.csv")
    pg.evaluate("""(() => { const s = window.__sv.state(), r = s.runs.find((x) => x.name === 'many.csv').id, ws = structuredClone(s.ws), p = ws.tabs[0].plots[0];
      const o = (n, k) => ({ id: n, name: n, kind: 'uav', kindSet: true, color: '#1F6FC5', lat: r + '/' + n + '.lat', lon: r + '/' + n + '.lon', alt: r + '/' + n + '.alt', ...k });
      Object.assign(p, { mode: '3d', signals: [], objects: [...Array.from({ length: 19 }, (_, i) => o('v' + i, {})), o('w', { aim: 'waypoint' })], primaryObject: 'v0' });
      window.__sv.setState({ ws }); })()""")

def test_many_objects_and_a_hundred_waypoints(pg):
    _many(pg)
    pg.wait_for_function("window.__svGlobe?.widget.scene.globe.tilesLoaded", timeout=150000)
    _settled(pg)
    until(pg, f"(() => {{ const t = {TRACK}; return t.n > 100 && !t.bad; }})()", timeout=40000)
    _words_apart(pg)


def test_a_view_that_was_touched_stays_until_fit(pg):
    _first_look(pg, "ardupilot_lanes.csv")
    camera_rests(pg)
    pg.locator(".globe3d-host").click(position={"x": 30, "y": 150})        # a person's press: the view is theirs from here
    camera_rests(pg)
    was = pg.evaluate(CAMERA)
    pg.set_viewport_size({"width": 1100, "height": 700})
    frames(pg, 4)
    camera_rests(pg)
    assert pg.evaluate(CAMERA) == was
    _fit(pg)                                                              # Fit: again between the panels there are now
    until(pg, f"(() => {{ const t = {TRACK}; return t.n > 100 && !t.bad; }})()", timeout=40000)
