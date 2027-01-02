"""M5: the whole track is seen between the panels over the 3D map, and what is written on it keeps off each other, off the panels and off the
window's edge - at every size, in both languages; a view a person touched is left as it is.

    python -m pytest tests/e2e/test_map_room.py -q
"""
import os
import shutil

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import camera_rests, env, frames, open_files, pg, until  # noqa: E402,F401
from test_open_drawn import _drawn  # noqa: E402

EXAMPLES = os.path.join(os.path.dirname(__file__), "..", "..", "examples")
PANELS = """const { widget: w, Cesium: C } = window.__svGlobe, me = w.canvas.getBoundingClientRect();
  const panels = [...document.querySelectorAll('.map-bar, .map-dock > *, .g3-mini, .ground-note, .map-layers-btn')].map((e) => e.getBoundingClientRect()).filter((r) => r.width)
    .map((r) => ({ x: r.left - me.left, y: r.top - me.top, w: r.width, h: r.height }));
  const cross = (a, b) => a.x < b.x + b.w - 1 && b.x < a.x + a.w - 1 && a.y < b.y + b.h - 1 && b.y < a.y + a.h - 1;"""
# the places of the drawn tracks that are under a panel or outside the map (the curtain is taken off: its foot is no track)
UNDER = "(() => {" + PANELS + """ let n = 0, bad = 0;
  for (let i = 0; i < w.scene.primitives.length; i++) { const c = w.scene.primitives.get(i); if (!(c instanceof C.PolylineCollection)) continue;
    for (let k = 0; k < c.length; k++) { const l = c.get(k); if (!l.show || l.positions.length < 3) continue;
      for (const p of l.positions) { const s = C.SceneTransforms.worldToWindowCoordinates(w.scene, p); if (!s) continue; n++;
        if (s.x < 0 || s.y < 0 || s.x > me.width || s.y > me.height || panels.some((r) => cross({ x: s.x - 1, y: s.y - 1, w: 2, h: 2 }, r))) bad++; } } }
  return n > 100 ? bad : -1; })()"""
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
CAMERA = "(() => { const c = window.__svGlobe.widget.camera; return [c.positionWC.x, c.positionWC.y, c.positionWC.z, c.heading, c.pitch].map((v) => Math.round(v * 100) / 100); })()"


def _first_look(pg, path):
    name = os.path.basename(path)
    shutil.copy(os.path.join(EXAMPLES, path), os.path.join(pg.env["data"], name))
    _drawn(pg, "short")
    open_files(pg, name, clear=False)
    pg.wait_for_function("window.__svGlobe?.widget.scene.globe.tilesLoaded && document.querySelector('.ground-note .strong')", timeout=150000)
    pg.evaluate("window.__sv.state().commit((ws) => { for (const p of ws.tabs.find((t) => t.id === ws.activeTab).plots) p.curtain = false; return ws; })")


def _clear(pg, what):
    camera_rests(pg)
    until(pg, f"{UNDER} === 0", timeout=40000)
    until(pg, f"(() => {{ const got = {WORDS}; return got.n > 0 && !got.bad.length; }})()", timeout=20000)
    assert not pg.evaluate(WORDS)["bad"], what


@pytest.mark.parametrize("path", ["bridge_inspection/field_test.csv", "ardupilot_lanes.csv"])
def test_the_first_look_has_the_whole_track_between_the_panels(pg, path):
    _first_look(pg, path)
    for lang in ("en", "he"):
        pg.evaluate("(l) => window.__sv.setState({ lang: l })", lang)
        for size in ((1440, 900), (1100, 700), (900, 600)):
            pg.set_viewport_size({"width": size[0], "height": size[1]})
            frames(pg)
            _clear(pg, f"{lang} {size}")


def test_a_view_that_was_touched_stays_until_fit(pg):
    _first_look(pg, "ardupilot_lanes.csv")
    _clear(pg, "first")
    pg.locator(".globe3d-host").click(position={"x": 30, "y": 150})        # a person's press: the view is theirs from here
    camera_rests(pg)
    was = pg.evaluate(CAMERA)
    pg.set_viewport_size({"width": 1100, "height": 700})
    frames(pg, 4)
    camera_rests(pg)
    assert pg.evaluate(CAMERA) == was
    pg.keyboard.press("0")                                                   # Fit: again between the panels there are now
    _clear(pg, "fit")
