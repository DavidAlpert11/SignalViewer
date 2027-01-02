"""How high it flew, from the first look at the map (M1, 2026-12-31: a flight of 40 m looked painted on the ground), and the calm drawing it opens on (M2).
One scene: two flights that cross and a boat, over the Kinneret - asked of the scene's own data, not of its pixels.

    python -m pytest tests/e2e/test_height_at_a_glance.py -q
"""
import json
import math
import os
import re

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import until  # noqa: E402
from test_features import MAP_LABELS, S, camera_rests, env, frames, map_drawn, open_files, pg, save_as  # noqa: E402,F401
from test_map_calm import RELIEF, tools  # noqa: E402

PLOT = "s.ws.tabs[0].plots[0]"
CLOTH = """(() => { const { widget: w, Cesium: C } = window.__svGlobe; let n = 0; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.Primitive && p.show && p.appearance instanceof C.PerInstanceColorAppearance && p.allowPicking === false) n++; } return n; })()"""
SAID = f"{MAP_LABELS}.filter((x) => /above the|more crossings/.test(x) && !/ends here/.test(x)).map((x) => x.replace(/[\\u2066-\\u2069\\u200e\\u200f]/g, ''))"


# how many pairs of the words with a ground of their own (how it ended, each point's tag, the heights) and the panels lie on each other
OVER = """(() => { const { widget: w, Cesium: C } = window.__svGlobe, me = w.canvas.getBoundingClientRect(), out = [];
  for (let i = 0; i < w.scene.primitives.length; i++) { const c = w.scene.primitives.get(i); if (c instanceof C.LabelCollection) for (let k = 0; k < c.length; k++) { const l = c.get(k), t = l.text;
    if (!l.show || l.distanceDisplayCondition || !l.showBackground || !/ends here|above the|✓|✕/.test(t)) continue;
    const s = C.SceneTransforms.worldToWindowCoordinates(w.scene, l.position), rows = t.split('\\n'), W = Math.max(...rows.map((r) => r.length)) * 6, H = rows.length * 14;
    if (s) out.push([t, s.x + l.pixelOffset.x - W / 2, s.y + l.pixelOffset.y - H / 2, W, H]); } }
  for (const e of document.querySelectorAll('.map-bar, .map-dock > *')) { const r = e.getBoundingClientRect(); if (r.width) out.push(['panel', r.left - me.left, r.top - me.top, r.width, r.height]); }
  const bad = []; out.forEach((a, i) => out.slice(i + 1).forEach((b) => { if ((a[0] !== 'panel' || b[0] !== 'panel') && a[1] < b[1] + b[3] && b[1] < a[1] + a[3] && a[2] < b[2] + b[4] && b[2] < a[2] + a[4]) bad.push([a[0], b[0]]); }));
  return { words: out.filter((x) => x[0] !== 'panel').map((x) => x[0]), bad }; })()"""


@pytest.fixture()
def three(pg):
    """Over the lake, 210 m under the sea: A rises 120 m (its heights above where it began) and comes down; B crosses it 300 m over the sea; C sails under them."""
    with open(os.path.join(pg.env["data"], "three.csv"), "w") as f:
        f.write("Time," + ",".join(f"{n}.{c}" for n in "ABCW" for c in ("lat", "lon", "alt")) + "\n")
        for i in range(300):
            k = i / 299
            f.write(f"{i * 0.5},{32.785 + 0.02 * k:.7f},35.6000000,{120 * math.sin(math.pi * k):.2f},{32.795:.7f},{35.59 + 0.02 * k:.7f},300,{32.79 + 0.01 * k:.7f},{35.595 + 0.01 * k:.7f},{-209 + 2 * math.sin(9 * k):.2f},{32.79 if k < 0.5 else 32.80},35.6000000,60\n")
    open_files(pg, "three.csv")
    assert S(pg, "s.geoBase") == "auto"                                          # nobody chose a ground: the drawing
    pg.evaluate("""(() => { const s = window.__sv.state(), r = s.runs.find((x) => x.name === 'three.csv').id, ws = structuredClone(s.ws), p = ws.tabs[0].plots[0];
      const o = (n, c, k) => ({ id: n, name: n, kind: 'uav', kindSet: true, color: c, lat: r + '/' + n + '.lat', lon: r + '/' + n + '.lon', alt: r + '/' + n + '.alt', ...k });
      Object.assign(p, { mode: '3d', signals: [], relHidden: true, objects: [o('A', '#1F6FC5', { altRef: 'home' }), o('B', '#D55E00', {}), o('C', '#2E7D32', { kind: 'ship' }), o('W', '#8A5A00', { aim: 'waypoint', altRef: 'home' })], primaryObject: 'A' });
      window.__sv.setState({ ws, cursor: { ...s.cursor, on: true, t1: 74.75 } }); })()""")
    map_drawn(pg, "A", "B", "C")
    return pg


def test_the_first_look_says_how_high_and_a_persons_choice_is_kept(three):
    pg = three
    note = pg.locator(".ground-note")
    # the first picture: the drawing, the curtain of the reference alone, the height at its highest point
    until(pg, 150000, curtain=f"{RELIEF}.length > 30", cloth=f"{CLOTH} === 1", said=f"{SAID}.length === 1")
    assert not note.count() or "Illustrated" not in note.inner_text()
    (said,) = pg.evaluate(SAID)
    h = int(re.fullmatch(r"Highest: (\d+) m above the ground", said).group(1))
    assert 110 < h < 130 and S(pg, f"{PLOT}.curtain ?? null") is None
    assert pg.locator(".map-bar > .map-curtain").count() == 0                     # there by itself: no button more on the bar
    # Alt is the plot's number, and above what
    card = pg.locator(".globe3d-readout").inner_text().replace("\n", " ")
    assert "Alt 120.0 m above the start" in card and "AGL" in card, card

    pg.evaluate("window.__sv.setState((s) => ({ cursor: { ...s.cursor, on: false } }))")      # (the whole recording: how it ended is said)
    until(pg, 30000, how_it_ended=f"{OVER}.words.some((x) => x.includes('ends here'))", apart=f"{OVER}.bad.length === 0")

    asked = []
    pg.on("request", lambda r: asked.append(r.url) if r.url.endswith("/api/track_heights") else None)
    # from above: no curtain (it is seen end on), and who is the higher where the two cross - not the boat
    pg.locator(".g3-cam-above").click()
    until(pg, 60000, no_curtain=f"{RELIEF}.length === 0 && {CLOTH} === 0", crossing=f"{SAID}.length === 2", apart=f"{OVER}.bad.length === 0")
    cross = next(x for x in pg.evaluate(SAID) if not x.startswith("Highest")).split("\n")
    assert [x.split(" · ")[0] for x in cross] == ["B", "A"] and cross[1].endswith("above the ground"), cross
    b, a = (int(re.search(r"· (\d+) m", x).group(1)) for x in cross)
    assert b > a > 0

    # taken off, it is off in every view; put back, it is on
    pg.locator(".g3-cam-free").click()
    until(pg, 60000, back=f"{RELIEF}.length > 30 && {CLOTH} === 1")
    assert asked == []                                                            # (the same tracks: a press on a view asks nothing again)
    tools(pg, ".map-curtain")
    until(pg, 20000, off=f"{RELIEF}.length === 0 && {CLOTH} === 0")
    assert S(pg, f"{PLOT}.curtain") is False
    pg.locator(".g3-cam-side").click()
    pg.wait_for_function("window.__svGlobe.widget.camera.pitch * 57.3 > -12", timeout=20000)
    assert pg.evaluate(RELIEF) == [] and S(pg, f"{PLOT}.curtain") is False
    pg.keyboard.press("Control+s"); save_as(pg, "taken_off")
    pg.wait_for_selector(".toast:has-text('Saved')")
    with open(os.path.join(pg.env["out"], "taken_off.svsession"), encoding="utf-8") as f:
        kept = json.load(f)
    assert kept["ws"]["tabs"][0]["plots"][0]["curtain"] is False and kept["ui"]["geoBase"] == "auto"
    tools(pg, ".map-curtain")
    until(pg, 60000, on=f"{RELIEF}.length > 30")
    assert S(pg, f"{PLOT}.curtain") is True

    # a clean picture has no words and no curtain; the boat as the reference has neither
    pg.evaluate("window.__sv.state().commit((ws) => { ws.tabs[0].plots[0].clean = true; return ws; })")
    until(pg, 20000, clean=f"{RELIEF}.length === 0 && {SAID}.length === 0")
    with pg.expect_response(lambda r: r.url.endswith("/api/track_heights")):        # (asked anew: another reference)
        pg.evaluate("window.__sv.state().commit((ws) => { const p = ws.tabs[0].plots[0]; delete p.clean; delete p.curtain; p.primaryObject = 'C'; return ws; })")
    pg.locator(".g3-cam-free").click()
    pg.wait_for_function(f"{MAP_LABELS}.some((x) => x.includes('C'))", timeout=20000)
    camera_rests(pg); frames(pg)
    assert pg.evaluate(RELIEF) == [] and pg.evaluate(SAID) == []

    # in another language the map is there with its words (its points' tags belonged to a picture taken away, and the whole map went)
    pg.evaluate("window.__sv.state().commit((ws) => { ws.tabs[0].plots[0].primaryObject = 'A'; return ws; })")
    pg.wait_for_function(f"{MAP_LABELS}.some((x) => x.includes('✓') || x.includes('✕') || / · /.test(x))", timeout=20000)
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    pg.wait_for_function(f"{MAP_LABELS}.some((x) => x.includes('{'הכי גבוה'[::-1]}'))", timeout=20000)
    pg.evaluate("window.__sv.setState({ lang: 'en' })")
    pg.wait_for_function(f"{SAID}.length === 1", timeout=20000)

    # the landscape is one press away where it was, says that it is made up, and is kept with the work
    pg.locator(".map-layers-btn").click()
    assert pg.locator(".ml-kinds .ml-card.on").get_attribute("data-base") == "auto"
    pg.locator(".ml-kinds .ml-card[data-base=land] .ml-pick").click()
    note.filter(has_text="Illustrated ground").wait_for(timeout=20000)
    assert S(pg, "s.geoBase") == "land"
