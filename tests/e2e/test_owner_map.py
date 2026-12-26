"""What a GNC engineer met on the map of his own run (2026-12-25): his building could not be put on it and was drawn at a wrong
size, a ring and stacked names covered the aircraft, no view from the side, a hint that said another thing than the drag did,
tabs whose marks misled, and the next step hidden under *More*.

    python -m pytest tests/e2e/test_owner_map.py -q
"""
import math
import os
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, goto_folder, open_files, pg  # noqa: E402,F401
from test_open_drawn import EX, _drawn  # noqa: E402

LABELS = """(() => { const { widget: w, Cesium: C } = window.__svGlobe, out = []; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.LabelCollection && p.show) for (let k = 0; k < p.length; k++) if (p.get(k).show) out.push(p.get(k).text); } return out; })()"""
RINGS = """(() => { const { widget: w, Cesium: C } = window.__svGlobe, out = []; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.PointPrimitiveCollection) for (let k = 0; k < p.length; k++) if (String(p.get(k).id).startsWith('ring-') && p.get(k).show) out.push(p.get(k).id.slice(5)); } return out; })()"""
CAM = "(() => { const c = window.__svGlobe.widget.camera, d = 180 / Math.PI; return { pitch: c.pitch * d, heading: c.heading * d }; })()"
MODEL = """(id) => { const { widget: w, Cesium: C } = window.__svGlobe; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.Model && p.id === id && p.ready) return { show: p.show, least: p.minimumPixelSize, scale: p.scale, radius: p.boundingSphere.radius }; } return null; }"""


def box(path, x, y, z):
    v = [(a * x / 2, b * y / 2, c * z) for c in (0, 1) for b in (-1, 1) for a in (-1, 1)]
    f = [(1, 2, 4, 3), (5, 6, 8, 7), (1, 2, 6, 5), (3, 4, 8, 7), (1, 3, 7, 5), (2, 4, 8, 6)]
    Path(path).write_text("".join("v %g %g %g\n" % p for p in v) + "".join("f %d %d %d %d\n" % q for q in f))
    return str(path)


def run_on_the_map(pg, line="short"):
    _drawn(pg, line)
    data = Path(pg.env["data"])
    (data / "his_run.csv").write_text(open(EX, encoding="utf-8").read(), encoding="utf-8")
    open_files(pg, "his_run.csv", clear=False)
    pg.wait_for_function("(() => { const s = window.__sv.state(); return s.ws.tabs.length > 5 && s.ws.tabs.find(t => t.id === s.ws.activeTab).name === 'Map'; })()", timeout=60000)
    pg.wait_for_function(f"window.__svGlobe && {LABELS}.length > 3", timeout=90000)


def test_a_building_of_his_own_is_found_from_add_an_object_and_stands_at_its_true_size(pg):
    run_on_the_map(pg)
    box(Path(pg.env["data"]) / "hangar.obj", 20, 12, 8)
    pg.locator(".obj-add").click()                                                                      # 1
    card = pg.locator(".mos")
    assert "moves" in card.locator(".mos-moves").inner_text() and "stands still" in card.locator(".mos-stands").inner_text()
    card.locator(".mos-model").click()                                                                  # 2
    goto_folder(pg, pg.env["data"])
    pg.locator(".dialog .dialog-body .fs-row", has_text="hangar.obj").first.dblclick()                   # 3
    dlg = pg.locator(".place-dialog")
    dlg.locator(".place-model-size", has_text="20 × 12 × 8").wait_for(timeout=20000)
    assert dlg.locator(".place-kind-model.on").count() == 1 and dlg.locator(".place-icon.on").count() == 0
    assert dlg.locator(".place-pos").input_value()                                                      # it starts in the middle of the view
    dlg.locator(".place-pos").fill("32.7993, 35.6011")
    pg.wait_for_timeout(500)
    dlg.locator(".place-save").click()                                                                  # 4
    pg.wait_for_function("(window.__svModelsDrawn || []).includes('hangar')", timeout=30000)
    p = S(pg, "s.ws.places.find(p => p.name === 'hangar')")
    assert (p["lat"], p["lon"]) == (32.7993, 35.6011) and p["model"]["file"].endswith("hangar.obj")


def test_a_number_typed_where_a_signal_is_asked_leads_to_a_fixed_point(pg):
    run_on_the_map(pg)
    pg.locator(".obj-add").click()
    if pg.locator(".obj-byhand").count():
        pg.locator(".obj-byhand").click()
    lon = pg.locator(".obj-dialog .obj-role .picker-btn").nth(1)
    lon.click()
    pg.keyboard.type("35.6011")
    pg.locator(".pick-number").click()
    dlg = pg.locator(".place-dialog")
    dlg.wait_for()
    assert "35.6011" in dlg.locator(".place-pos").input_value()
    dlg.locator(".mos-moves").click()                                                                   # and back
    pg.locator(".obj-found, .obj-dialog").first.wait_for()


@pytest.mark.parametrize("size", [(2, 2, 2), (20, 12, 8), (500, 300, 80)])
def test_a_model_on_a_point_that_does_not_move_is_never_enlarged_nor_hidden(pg, size):
    """his way round: four constant signals made an object of the building - 20 m was drawn 450 m long, and gone when near"""
    d = Path(pg.env["data"])
    f = box(d / "box.obj", *size)
    rows = [f"{t / 10},{32.8 + t * 1e-6:.7f},35.6,100,32.7993,35.6011,50" for t in range(600)]
    (d / "still.csv").write_text("time,uav.lat,uav.lon,uav.alt,box.lat,box.lon,box.alt\n" + "\n".join(rows) + "\n")
    open_files(pg, "still.csv")
    pg.evaluate("window.__sv.setState({ startOpen: false })")
    pg.evaluate("""(file) => { const st = window.__sv.state(), r = st.runs.find(x => x.name.startsWith('still')).id;
      const ob = (id, more) => ({ id, name: id, kind: 'uav', color: '#2266cc', trail: true, lat: `${r}/${id}.lat`, lon: `${r}/${id}.lon`, alt: `${r}/${id}.alt`, ...more });
      st.commit((ws) => { const p = ws.tabs[0].plots[0]; p.mode = '3d'; p.signals = []; p.objects = [ob('uav', {}), ob('box', { model: { file, up: 'z', heading: 270, scale: 1 } })]; ws.activeTab = ws.tabs[0].id; return ws; }); }""", f)
    pg.wait_for_function(f"window.__svGlobe && ({MODEL})('box')?.show", timeout=90000)
    m = pg.evaluate(MODEL, "box")
    true = math.dist((0, 0, 0), size) / 2
    assert m["least"] == 0 and m["scale"] == 1 and m["radius"] == pytest.approx(true, rel=0.1), m
    assert pg.evaluate(MODEL, "uav")["least"] > 20                                                       # what moves is still seen from far
    pg.evaluate("(() => { const s = window.__sv.state(); s.commit((ws) => { ws.tabs[0].plots[0].followObject = 'box'; return ws; }); })()")
    pg.wait_for_timeout(1500)
    for _ in range(14):
        pg.locator(".geo-zoom-in").click()
    pg.wait_for_timeout(800)
    assert pg.evaluate(MODEL, "box")["show"]


def test_nothing_covers_the_aircraft_and_a_clean_picture_is_one_press(pg):
    run_on_the_map(pg)
    assert pg.evaluate(RINGS) == []                                                                    # at rest: no ring
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, t1: 60 } })")
    pg.wait_for_function(f"{LABELS}.some((x) => x.endsWith('straight to target'))", timeout=20000)
    said = pg.evaluate(LABELS)
    assert any(x.startswith("6dof · ins") for x in said) and "ins" not in said, said                    # one place, one label
    pg.evaluate("window.__sv.state().commit((ws) => { const p = ws.tabs[0].plots[0]; p.followObject = p.objects[0].id; return ws; })")
    pg.wait_for_function(f"{RINGS}.length === 1", timeout=20000)
    pg.evaluate("window.__sv.state().commit((ws) => { ws.tabs[0].plots[0].followObject = null; return ws; })")
    pg.locator(".map-more-btn").click()
    pg.locator(".map-more-pop .map-clean").click()
    pg.wait_for_function(f"(() => {{ const s = {LABELS}; return !s.some((x) => /6dof|wp|TAKEOFF|CLIMB|target/.test(x)); }})()", timeout=20000)
    assert pg.evaluate(RINGS) == []
    pg.locator(".map-bar > .map-clean").click()
    pg.wait_for_function(f"{LABELS}.some((x) => x.includes('6dof'))", timeout=20000)


def test_from_the_side_and_what_a_drag_does(pg):
    run_on_the_map(pg)
    pg.locator(".g3-cam-side").click()
    pg.wait_for_function(f"{CAM}.pitch > -12", timeout=20000)
    pg.locator(".g3-cam-side[aria-checked=true]").wait_for()
    pg.locator(".g3-cam-above").click()
    pg.wait_for_function(f"{CAM}.pitch < -88", timeout=20000)
    pg.locator(".g3-cam-object").click()
    pg.locator(".g3-cam-hint", has_text="drag to move the map").wait_for()                              # from above a drag moves it
    pg.wait_for_timeout(1500)
    b = pg.locator(".globe3d-host").bounding_box()
    x, y = b["x"] + b["width"] / 2 + 120, b["y"] + b["height"] / 2
    pg.keyboard.down("Control"); pg.mouse.move(x, y); pg.mouse.down(); pg.mouse.move(x, y - 160, steps=12); pg.mouse.up(); pg.keyboard.up("Control")
    pg.wait_for_function(f"{CAM}.pitch > -75", timeout=10000)                                           # Ctrl+drag tilts, as the hint says
    pg.locator(".g3-cam-hint", has_text="turn around the object").wait_for()


@pytest.mark.parametrize("lang, width, line", [("en", 1440, "short"), ("he", 1440, "short"), ("he", 1100, "short"), ("en", 1100, "full")])
def test_every_stage_has_a_mark_and_the_next_step_stands_at_one_place(pg, lang, width, line):
    """Its place is the far end of the line's first row: a sentence too long for the row goes on under itself, never pushes the button down."""
    pg.set_viewport_size({"width": width, "height": 900})
    run_on_the_map(pg, line)
    pg.evaluate("(lang) => window.__sv.setState({ lang })", lang)
    pg.wait_for_function("(rtl) => (document.documentElement.dir === 'rtl') === rtl", arg=lang == "he")
    pg.wait_for_timeout(1500)                                     # (the answers are asked again in the other language)
    names = S(pg, "s.ws.tabs.filter(t => t.check && t.check !== 'map').map(t => t.name)")
    assert names and all(n[0] in "✔✖◐?" for n in names), names
    titles = S(pg, "s.ws.tabs.flatMap(t => t.plots.map(p => p.title + '|' + p.signals.length))")
    assert not [x for x in titles if "(achieved)" in x and x.endswith("|1")], titles
    seen, at = [], []
    while pg.locator(".ra-next:not(.ra-report)").count():
        r = pg.locator(".ra-next:not(.ra-report)").bounding_box()
        at.append((round(r["x"] if lang == "he" else r["x"] + r["width"]), round(r["y"])))
        seen.append(S(pg, "s.ws.tabs.find(t => t.id === s.ws.activeTab).check"))
        pg.locator(".ra-next:not(.ra-report)").click()
        pg.wait_for_function("(was) => { const s = window.__sv.state(); return s.ws.tabs.find(t => t.id === s.ws.activeTab).check !== was; }", arg=seen[-1])
        pg.locator(".run-answer").wait_for()
    assert seen == ["map", "navigation", "sensors", "guidance", "control", "actuators", "mixer"], seen
    assert len(set(at)) == 1, at


def test_the_errors_of_the_navigation_do_not_change_the_tab_one_stands_in(pg):
    run_on_the_map(pg)
    pg.locator(".tab", has_text="Control").click()
    before = S(pg, "s.ws.tabs.map(t => t.plots.length)")
    fold = pg.locator(".found-bar .found-fold[aria-expanded='false']")
    if fold.count():
        assert "more" in fold.inner_text()
        fold.click()
    offer = pg.locator(".obj-compare-close")
    if offer.count():
        offer.first.click()
    pg.locator(".found-truthnav").click()
    pg.wait_for_selector(".cmpobj")
    assert S(pg, "s.ws.tabs.map(t => t.plots.length)") == before
