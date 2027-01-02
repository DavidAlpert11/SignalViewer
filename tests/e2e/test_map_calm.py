"""The map of a run as three advisers decided it (2026-12-25): a clean picture is clean, the curtain
stands on the ground (since M1, 2026-12-31, from the first look: test_height_at_a_glance.py), outlines only when asked and only of a recorded attitude, the whole body in the object's colour from far,
a ring only on what is chosen, fewer controls.

    python -m pytest tests/e2e/test_map_calm.py -q
"""
import math
import os
import shutil
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import until  # noqa: E402
from test_features import S, env, goto_folder, map_drawn, pg  # noqa: E402,F401
from test_owner_map import CAM, LABELS, RINGS, run_on_the_map  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
from drive import COUNT  # noqa: E402

PLOT = "s.ws.tabs[0].plots[0]"
# the lines of the curtain and of the outlines on the map: [from, to, the ground drawn there]
RELIEF = """(() => { const { widget: w, Cesium: C } = window.__svGlobe, out = []; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.PolylineCollection && p.svRelief && p.show) for (let k = 0; k < p.length; k++) { const L = p.get(k); if (!L.show) continue;
    const a = C.Cartographic.fromCartesian(L.positions[0]), b = C.Cartographic.fromCartesian(L.positions[1]); out.push([L.positions.length, a.height, b.height, w.scene.globe.getHeight(b) ?? null]); } } return out; })()"""
TINT = """(id) => { const { widget: w, Cesium: C } = window.__svGlobe; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.Model && p.id === id && p.ready) return p.customShader?.uniforms.u_all.value ?? null; } return null; }"""
SETTLED = "window.__svGlobe.widget.scene.globe.tilesLoaded"


def tools(pg, sel):
    if not pg.locator(".map-more-pop").count():
        pg.locator(".map-more-btn").click()
    pg.locator(f".map-more-pop {sel}").click()
    pg.keyboard.press("Escape")


def test_the_curtain_stands_on_the_ground_is_not_seen_from_above_and_a_clean_picture_has_none(pg):
    run_on_the_map(pg)
    until(pg, 150000, free=f"{RELIEF}.length > 30")                             # free: the curtain, and no outlines until they are asked for
    assert all(n == 2 or n > 20 for n, *_ in pg.evaluate(RELIEF))
    pg.locator(".g3-cam-above").click()
    pg.wait_for_function(f"{CAM}.pitch < -88", timeout=20000)
    pg.wait_for_function(f"{RELIEF}.length === 0", timeout=20000)
    pg.locator(".g3-cam-side").click()
    until(pg, 150000, from_the_side=f"{CAM}.pitch > -12", ground_there=SETTLED, curtain=f"{RELIEF}.length > 30")      # (all its ground: a minute and more by the processor)
    lines = [x for x in pg.evaluate(RELIEF) if x[0] == 2]
    assert len(lines) > 30 and all(g is None or abs(low - g) < 6 for _, _, low, g in lines), lines[:5]
    assert S(pg, f"{PLOT}.curtain ?? null") is None                              # the view's own, nothing kept
    tools(pg, ".map-along")
    pg.wait_for_function(f"{RELIEF}.some((x) => x[0] > 2 && x[0] < 20)", timeout=20000)
    pg.locator(".map-bar > .map-along.on").wait_for()                            # what is on and changes the picture is said on the bar
    tools(pg, ".map-clean")
    pg.wait_for_function(f"{RELIEF}.length === 0", timeout=20000)
    assert pg.locator(".map-bar > .map-along").count() == 0
    said = pg.evaluate(LABELS)
    assert said and all(x.isdigit() or x in "◆✚✕■" for x in said), said         # the aims and their numbers, no names
    pg.locator(".map-bar > .map-clean").click()
    pg.wait_for_function(f"{RELIEF}.length > 30", timeout=20000)


def test_a_curtain_on_a_ground_still_coarse_is_not_drawn(pg):
    """The world's coarse ground is 80 m off beside the Kinneret while the map arrives: the lines ended in mid-air."""
    run_on_the_map(pg)
    pg.locator(".g3-cam-side").click()
    until(pg, 150000, ground_there=SETTLED, curtain=f"{RELIEF}.length > 30")
    pg.evaluate("(() => { const g = window.__svGlobe.widget.scene.globe; window.__h = g.getHeight; g.getHeight = function (c) { const h = window.__h.call(this, c); return h === undefined ? h : h + 80; }; window.__svGlobe.widget.scene.requestRender(); })()")
    pg.wait_for_function(f"{RELIEF}.length === 0", timeout=20000)
    pg.evaluate("(() => { const w = window.__svGlobe.widget; delete w.scene.globe.getHeight; w.scene.requestRender(); })()")
    pg.wait_for_function(f"{RELIEF}.length > 30", timeout=20000)


def test_modes_are_dots_on_the_track_their_names_on_hover(pg):
    run_on_the_map(pg)
    dots = "(() => { const { widget: w, Cesium: C } = window.__svGlobe, out = []; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i); if (p instanceof C.PointPrimitiveCollection) for (let k = 0; k < p.length; k++) if (String(p.get(k).id).startsWith('event-')) { const s = C.SceneTransforms.worldToWindowCoordinates(w.scene, p.get(k).position); out.push([s.x, s.y]); } } return out; })()"
    pg.wait_for_function(f"{dots}.length > 3", timeout=20000)
    assert not {"CLIMB", "CRUISE"} & set(pg.evaluate(LABELS))
    b = pg.locator(".globe3d-host").bounding_box()
    x, y = pg.evaluate(dots)[1]
    pg.mouse.move(b["x"] + x + 1, b["y"] + y); pg.mouse.move(b["x"] + x, b["y"] + y)
    pg.locator(".ev-tip", has_text="CLIMB").wait_for(timeout=10000)
    pg.mouse.move(5, 5)
    pg.locator(".map-more-btn").click()
    pg.locator(".map-more-pop .g3-events").select_option("names")
    pg.wait_for_function(f"{LABELS}.includes('CLIMB')", timeout=20000)


def test_a_vehicle_on_the_map_is_seen_as_it_is_from_every_distance(pg):
    """The owner, 2026-12-26: from most distances the whole body was one colour. It is drawn 109 px at least, so it keeps its own colours; the object's is
    on its accents and its edge."""
    run_on_the_map(pg)
    pg.wait_for_function("document.querySelectorAll('.job').length === 0 && window.__sv.state().busy === 0", timeout=60000)
    pg.wait_for_timeout(1500)
    me = S(pg, f"{PLOT}.objects[0].id")
    pg.wait_for_function(f"({TINT})('{me}') < 0.35", timeout=20000)
    seen = []
    pg.evaluate("""(id) => { const { widget: w, Cesium: C } = window.__svGlobe; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
      if (p instanceof C.Model && p.id === id) window.__m = p; } }""", me)
    for k in range(12):                                                           # nearer step by step: it blends, no jump
        pg.evaluate("(d) => { const { widget: w, Cesium: C } = window.__svGlobe; w.camera.lookAt(window.__m.boundingSphere.center, new C.HeadingPitchRange(0, -0.4, d)); w.scene.requestRender(); }", 260 * 0.8 ** k)
        pg.wait_for_timeout(250)
        seen.append(pg.evaluate(TINT, me))
    assert seen == sorted(seen, reverse=True) and seen[0] < 0.35 and seen[-1] == 0, seen


def test_a_ring_is_what_is_chosen_the_reference_has_a_flag(pg):
    run_on_the_map(pg)
    assert pg.evaluate(RINGS) == [] and pg.locator(".obj-chips svg circle[stroke='var(--amber)']").count() == 0
    chip = pg.locator(".obj-chip.primary")
    assert chip.locator(".pair-icon").count() == 1 and "reference" in chip.get_attribute("title").lower()
    assert pg.locator(".obj-chip", has_text="wp").locator(".trust").count() == 0 and chip.locator(".trust").count() == 0    # nothing doubtful there


def test_the_first_map_has_few_controls(pg):
    """The budget of the map's plot (its head, chips and bar), of the bar alone, and every tool by its name in Ctrl+K."""
    run_on_the_map(pg)
    pg.evaluate("window.__sv.setState({ toasts: [] })"); pg.mouse.move(5, 5)
    pg.wait_for_function("[...document.querySelectorAll('.g3-cam-hint')].every((x) => getComputedStyle(x).opacity === '0')", timeout=60000)      # (what a drag does is said once, for five seconds)
    pg.locator(".ground-note", has_text="Near Ein Gev").wait_for(timeout=60000)      # (where this is comes last of all: counted before it, 5 words were missing)
    plot, bar = (pg.evaluate(f"({COUNT})('{s}')") for s in (".plot", ".map-bar"))
    n = pg.locator(".obj-chip").count()                                           # each object: its eye, its name, ×
    print(plot["names"])
    print("plot", plot["controls"], plot["words"], "bar", bar["controls"])
    # (45: 36, and the 9 words that say where this is and that the vehicles are not to scale - three giants on one spot hid an 87 m miss)
    # (M4, asked for by the map's plan: the largest gap between navigation and truth is said at the first look, 13 words, and a press goes there, one control: 39 -> 52, 31 -> 32; with the place's own 5 words, which that count had missed: 57)
    assert plot["controls"] <= 17 + 3 * n and plot["words"] <= 57 and bar["controls"] <= 9, (plot, bar)
    assert not any("ground" in n for n in plot["names"])                          # the predicted fall waits in Tools
    for typed, cmd in (("third object", "map-third"), ("relation", "map-relation"), ("own time", "map-owntime"), ("measure distance", "map-measure"),
                       ("events on the map", "map-events"), ("ring", "map-rings"), ("height profile", "map-profile"), ("predicted fall", "map-fall"), ("curtain", "map-curtain")):
        pg.keyboard.press("Control+k")
        pg.locator("[role=dialog] input").first.fill(typed)
        pg.locator(f".pal-item[data-cmd='{cmd}']").wait_for(timeout=5000)
        pg.keyboard.press("Escape")
        pg.keyboard.press("Escape")
