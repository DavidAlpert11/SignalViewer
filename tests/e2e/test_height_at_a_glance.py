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
from test_features import MAP_LABELS, S, env, map_drawn, open_files, pg, save_as  # noqa: E402,F401
from test_map_calm import RELIEF, tools  # noqa: E402

PLOT = "s.ws.tabs[0].plots[0]"
CLOTH = """(() => { const { widget: w, Cesium: C } = window.__svGlobe; let n = 0; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.Primitive && p.show && p.appearance instanceof C.PerInstanceColorAppearance && p.allowPicking === false) n++; } return n; })()"""
SAID = f"{MAP_LABELS}.filter((x) => /above the|more crossings/.test(x)).map((x) => x.replace(/[\\u2066-\\u2069\\u200e\\u200f]/g, ''))"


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

    # from above: no curtain (it is seen end on), and who is the higher where the two cross - not the boat
    pg.locator(".g3-cam-above").click()
    until(pg, 60000, no_curtain=f"{RELIEF}.length === 0 && {CLOTH} === 0", crossing=f"{SAID}.length === 2")
    cross = next(x for x in pg.evaluate(SAID) if not x.startswith("Highest")).split("\n")
    assert [x.split(" · ")[0] for x in cross] == ["B", "A"] and cross[1].endswith("above the ground"), cross
    b, a = (int(re.search(r"· (\d+) m", x).group(1)) for x in cross)
    assert b > a > 0

    # taken off, it is off in every view; put back, it is on
    pg.locator(".g3-cam-free").click()
    until(pg, 60000, back=f"{RELIEF}.length > 30 && {CLOTH} === 1")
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
    pg.evaluate("window.__sv.state().commit((ws) => { const p = ws.tabs[0].plots[0]; delete p.clean; delete p.curtain; p.primaryObject = 'C'; return ws; })")
    pg.locator(".g3-cam-free").click()
    pg.wait_for_function(f"{MAP_LABELS}.some((x) => x.includes('C'))", timeout=20000)
    pg.wait_for_timeout(600)                                                      # (nothing is to come: a moment for it to come)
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
