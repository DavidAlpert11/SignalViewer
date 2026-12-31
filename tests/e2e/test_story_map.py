"""The map of a run, as one opening of it: what a GNC engineer met on his own (2026-12-25 - his building on it at its true size, a number
typed where a signal is asked, nothing over the aircraft, a view from the side, the stages' marks and the next step) and the map as
three advisers decided it (a clean picture is clean, the curtain is the side view's and stands on the ground, a ring only on what is
chosen, fewer controls). Then a building that stands still, at three sizes.

    python -m pytest tests/e2e/test_story_map.py -q          (one check: SV_CHECK="part of its name")
"""
import math
import os
import shutil
import sys
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import until  # noqa: E402
from stories import story  # noqa: E402,F401
from test_features import S, env, goto_folder, map_drawn, open_files, pg  # noqa: E402,F401
from test_open_drawn import EX, _drawn  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
from drive import COUNT  # noqa: E402

LABELS = """(() => { const { widget: w, Cesium: C } = window.__svGlobe, out = []; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.LabelCollection && p.show) for (let k = 0; k < p.length; k++) if (p.get(k).show) out.push(p.get(k).text); } return out; })()"""
RINGS = """(() => { const { widget: w, Cesium: C } = window.__svGlobe, out = []; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.PointPrimitiveCollection) for (let k = 0; k < p.length; k++) if (String(p.get(k).id).startsWith('ring-') && p.get(k).show) out.push(p.get(k).id.slice(5)); } return out; })()"""
CAM = "(() => { const c = window.__svGlobe.widget.camera, d = 180 / Math.PI; return { pitch: c.pitch * d, heading: c.heading * d }; })()"
MODEL = """(id) => { const { widget: w, Cesium: C } = window.__svGlobe; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.Model && p.id === id && p.ready) return { show: p.show, least: p.minimumPixelSize, scale: p.scale, radius: p.boundingSphere.radius }; } return null; }"""


PLOT = "s.ws.tabs[0].plots[0]"
# the lines of the curtain and of the outlines on the map: [from, to, the ground drawn there]
RELIEF = """(() => { const { widget: w, Cesium: C } = window.__svGlobe, out = []; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.PolylineCollection && p.svRelief && p.show) for (let k = 0; k < p.length; k++) { const L = p.get(k); if (!L.show) continue;
    const a = C.Cartographic.fromCartesian(L.positions[0]), b = C.Cartographic.fromCartesian(L.positions[1]); out.push([L.positions.length, a.height, b.height, w.scene.globe.getHeight(b) ?? null]); } } return out; })()"""
TINT = """(id) => { const { widget: w, Cesium: C } = window.__svGlobe; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.Model && p.id === id && p.ready) return p.customShader?.uniforms.u_all.value ?? null; } return null; }"""
SETTLED = "window.__svGlobe.widget.scene.globe.tilesLoaded"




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


def tools(pg, sel):
    if not pg.locator(".map-more-pop").count():
        pg.locator(".map-more-btn").click()
    pg.locator(f".map-more-pop {sel}").click()
    pg.keyboard.press("Escape")


def fresh(pg):
    """The map anew, as it opens: what it keeps for itself (the view chosen, the camera) is not of the app's state, so a story's
    way back does not put it back."""
    pg.locator(".tab", has_text="Control").click()
    pg.wait_for_function("!window.__svGlobe", timeout=30000)
    pg.locator(".tab", has_text="Map").first.click()
    pg.wait_for_function(f"window.__svGlobe && {LABELS}.length > 3", timeout=90000)
    # as long drawn as a map just opened is, ground and all: "nothing of it is there" said of a map still arriving says nothing
    until(pg, 150000, ground_there=SETTLED, idle="window.__sv.state().busy === 0 && !document.querySelector('.job')")
    pg.wait_for_timeout(1500)


def test_the_map_of_his_run(story):
    pg = story.pg
    story.opens("his run on the map", lambda: run_on_the_map(pg))

    @story.check("the curtain is the side view's, on the ground; a clean picture has none")
    def _():
        fresh(pg)
        assert pg.evaluate(RELIEF) == []                                            # free: neither the curtain nor the outlines
        pg.locator(".g3-cam-above").click()
        pg.wait_for_function(f"{CAM}.pitch < -88", timeout=20000)
        assert pg.evaluate(RELIEF) == []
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

    @story.check("a curtain on a ground still coarse is not drawn")
    def _():
        fresh(pg)
        # The world's coarse ground is 80 m off beside the Kinneret while the map arrives: the lines ended in mid-air.
        pg.locator(".g3-cam-side").click()
        until(pg, 150000, ground_there=SETTLED, curtain=f"{RELIEF}.length > 30")
        pg.evaluate("(() => { const g = window.__svGlobe.widget.scene.globe; window.__h = g.getHeight; g.getHeight = function (c) { const h = window.__h.call(this, c); return h === undefined ? h : h + 80; }; window.__svGlobe.widget.scene.requestRender(); })()")
        pg.wait_for_function(f"{RELIEF}.length === 0", timeout=20000)
        pg.evaluate("(() => { const w = window.__svGlobe.widget; delete w.scene.globe.getHeight; w.scene.requestRender(); })()")
        pg.wait_for_function(f"{RELIEF}.length > 30", timeout=20000)

    @story.check("modes are dots on the track, their names on hover")
    def _():
        fresh(pg)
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

    @story.check("a vehicle is seen as it is from every distance")
    def _():
        fresh(pg)
        # The owner, 2026-12-26: from most distances the whole body was one colour. It is drawn 109 px at least, so it keeps its own colours; the object's is
        # on its accents and its edge.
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

    @story.check("a ring is what is chosen, the reference has a flag")
    def _():
        fresh(pg)
        assert pg.evaluate(RINGS) == [] and pg.locator(".obj-chips svg circle[stroke='var(--amber)']").count() == 0
        chip = pg.locator(".obj-chip.primary")
        assert chip.locator(".pair-icon").count() == 1 and "reference" in chip.get_attribute("title").lower()
        assert pg.locator(".obj-chip", has_text="wp").locator(".trust").count() == 0 and chip.locator(".trust").count() == 0    # nothing doubtful there

    @story.check("the first map has few controls")
    def _():
        fresh(pg)
        # The budget of the map's plot (its head, chips and bar), of the bar alone, and every tool by its name in Ctrl+K.
        pg.evaluate("window.__sv.setState({ toasts: [] })"); pg.mouse.move(5, 5)
        pg.wait_for_function("[...document.querySelectorAll('.g3-cam-hint')].every((x) => getComputedStyle(x).opacity === '0')", timeout=60000)      # (what a drag does is said once, for five seconds)
        plot, bar = (pg.evaluate(f"({COUNT})('{s}')") for s in (".plot", ".map-bar"))
        n = pg.locator(".obj-chip").count()                                           # each object: its eye, its name, ×
        print(plot["names"])
        print("plot", plot["controls"], plot["words"], "bar", bar["controls"])
        # (45: 36, and the 9 words that say where this is and that the vehicles are not to scale - three giants on one spot hid an 87 m miss)
        assert plot["controls"] <= 16 + 3 * n and plot["words"] <= 45 and bar["controls"] <= 9, (plot, bar)
        assert not any("ground" in n for n in plot["names"])                          # the predicted fall waits in Tools
        for typed, cmd in (("third object", "map-third"), ("relation", "map-relation"), ("own time", "map-owntime"), ("measure distance", "map-measure"),
                           ("events on the map", "map-events"), ("ring", "map-rings"), ("height profile", "map-profile"), ("predicted fall", "map-fall"), ("curtain", "map-curtain")):
            pg.keyboard.press("Control+k")
            pg.locator("[role=dialog] input").first.fill(typed)
            pg.locator(f".pal-item[data-cmd='{cmd}']").wait_for(timeout=5000)
            pg.keyboard.press("Escape")
            pg.keyboard.press("Escape")

    @story.check("nothing covers the aircraft; a clean picture is one press")
    def _():
        fresh(pg)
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

    @story.check("from the side, and what a drag does")
    def _():
        fresh(pg)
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

    @story.check("a building of his own stands at its true size")
    def _():
        fresh(pg)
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

    @story.check("a number typed where a signal is asked leads to a fixed point")
    def _():
        fresh(pg)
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
        pg.keyboard.press("Escape")                                                                        # its window is not the app's state either
        pg.locator(".obj-dialog").wait_for(state="detached")

    @story.check("the errors of the navigation do not change the tab")
    def _():
        fresh(pg)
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

    for lang, width, line in [("en", 1440, "short"), ("he", 1440, "short"), ("he", 1100, "short"), ("en", 1100, "full")]:
        # its place is the far end of the line's first row: a sentence too long for the row goes on under itself, never pushes the button down
        @story.check(f"every stage has a mark, the next step at one place ({lang} {width} {line})")
        def _():
            pg.set_viewport_size({"width": width, "height": 900})
            pg.evaluate("([lang, line]) => window.__sv.setState({ lang, runLineAs: line })", [lang, line])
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


def test_a_building_that_stands_still(story):
    """his way round: four constant signals made an object of the building - 20 m was drawn 450 m long, and gone when near"""
    pg = story.pg

    def opened():
        rows = [f"{t / 10},{32.8 + t * 1e-6:.7f},35.6,100,32.7993,35.6011,50" for t in range(600)]
        (Path(pg.env["data"]) / "still.csv").write_text("time,uav.lat,uav.lon,uav.alt,box.lat,box.lon,box.alt\n" + "\n".join(rows) + "\n")
        open_files(pg, "still.csv")
        pg.evaluate("window.__sv.setState({ startOpen: false })")

    story.opens("still.csv", opened)
    for size in [(2, 2, 2), (20, 12, 8), (500, 300, 80)]:
        @story.check(f"a model of {size} m on a point that does not move is never enlarged nor hidden")
        def _():
            f = box(Path(pg.env["data"]) / f"box_{size[0]}.obj", *size)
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
