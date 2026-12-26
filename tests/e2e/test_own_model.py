"""A person's own 3D file as the model of what moves on the map: picked in the object's window (its size, its front, the parts that
turn), drawn at its size and turned as the vehicle is, kept by a template - and the app's own model when the file is gone.

    python -m pytest tests/e2e/test_own_model.py -q
"""
import os
import sys
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "..", "backend", "tests"))      # (at the end: it has a conftest of its own)
import own_model_files as mine  # noqa: E402
from test_features import env, goto_folder, menu_item, open_files, pg, S, save_as_template  # noqa: E402,F401

MODEL = """(() => { const g = window.__svGlobe; if (!g) return null; const { widget: w, Cesium: C } = g; let m = null, n = 0;
  for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i); if (p instanceof C.Model && p.show && p.ready) { m = p; n++; } }
  if (!m) return null; let rotor = null; try { const k = m.getNode('rotor_1'); rotor = k ? Array.from(k.matrix) : null; } catch { /* none */ }
  return { n, radius: m.boundingSphere.radius, scale: m.scale, rotor }; })()"""


def on_map(pg):
    pg.evaluate("window.__sv.setState({ startOpen: false })")
    pg.evaluate("""() => { const st = window.__sv.state(), r = st.runs.find(x => x.name.startsWith('square')).id;
      st.commit((ws) => { const p = ws.tabs[0].plots[0]; p.mode = '3d'; p.signals = []; p.objects = [{ id: 'q', name: 'Quad', kind: 'drone', kindSet: true, color: '#2266cc', trail: true,
        lat: r + '/gps.lat', lon: r + '/gps.lon', alt: r + '/gps.alt', roll: r + '/att.roll', pitch: r + '/att.pitch', yaw: r + '/att.yaw' }]; ws.activeTab = ws.tabs[0].id; return ws; }); }""")
    pg.wait_for_function(f"{MODEL} !== null", timeout=90000)


def pick(pg, folder, name):
    goto_folder(pg, folder)
    pg.locator(".dialog .dialog-body .fs-row", has_text=name).first.dblclick()


def test_a_persons_own_file_flies_on_the_map(pg):
    d = Path(pg.env["data"]) / "own"
    d.mkdir(exist_ok=True)
    mine.obj(d / "quad.obj")
    mine.glb(d / "quad.glb")
    mine.flight(Path(pg.env["data"]) / "square.csv")
    open_files(pg, "square.csv")
    on_map(pg)
    builtin = pg.evaluate(MODEL)["radius"]
    pg.locator(".obj-chip-main").first.click()
    dlg = pg.locator(".obj-dialog")
    dlg.locator(".obj-own-add").click()
    pick(pg, str(d), "quad.obj")
    dlg.locator(".place-model-size", has_text="1,200 × 1,000 × 290").wait_for(timeout=20000)        # millimetres: seen at once
    dlg.locator(".place-scale").fill("0.001")
    dlg.locator(".place-model-size", has_text="1.2 × 1 × 0.29").wait_for()
    dlg.locator(".obj-own-front button", has_text="+Y").click()                                     # a wrong front: its width is its length
    dlg.locator(".place-model-size", has_text="1 × 1.2 × 0.29").wait_for(timeout=20000)
    dlg.locator(".obj-own-front button", has_text="+X").click()
    assert "rotor_1 … rotor_4" in dlg.locator(".obj-own-facts").inner_text()                        # no named parts: how to have them
    pg.wait_for_function("(() => { const c = document.querySelector('.obj-own-preview'); return !!c && c.getContext('2d').getImageData(0, 0, c.width, c.height).data.some((v, i) => i % 4 === 3 && v > 0); })()", timeout=20000)
    assert dlg.locator(".obj-kind.on").inner_text().strip()                                         # the kind stays chosen beside it
    with pg.expect_request(lambda r: r.url.endswith("/api/objects/drawn")) as told:                  # the automatic report draws the same
        dlg.locator(".obj-save").click()
    assert told.value.post_data_json["objects"][0]["model"]["file"].endswith("quad.obj")
    pg.wait_for_function(f"(() => {{ const m = {MODEL}; return m && m.n === 1 && m.scale === 1 && m.radius < 1; }})()", timeout=30000)       # metres, its own size
    m = S(pg, "s.ws.tabs[0].plots[0].objects[0].model")
    assert m["file"].endswith("quad.obj") and (m["scale"], m["heading"], m["up"]) == (0.001, 270, "z") and builtin > 0
    # the glTF with its rotors named: they turn with the recording's motors
    pg.locator(".obj-chip-main").first.click()
    dlg.locator(".place-model-choose").click()
    pick(pg, str(d), "quad.glb")
    dlg.locator(".place-up button", has_text="Y").click()
    dlg.locator(".place-scale").fill("1")
    dlg.locator(".obj-own-front button", has_text="+Z").click()
    dlg.locator(".place-model-size", has_text="1.2 × 1 × 0.29").wait_for(timeout=20000)
    assert "rotor_1, rotor_2, rotor_3, rotor_4" in dlg.locator(".obj-own-facts").inner_text()
    dlg.locator(".obj-save").click()
    pg.wait_for_function(f"(() => {{ const m = {MODEL}; return m && m.n === 1 && !!m.rotor; }})()", timeout=30000)
    pg.evaluate("window.__sv.state().goToTime?.(10)")
    a = pg.evaluate(MODEL)["rotor"]
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, t1: 10.13 } })")
    pg.wait_for_function(f"(a) => {{ const m = {MODEL}; return m && m.rotor && m.rotor.some((v, i) => Math.abs(v - a[i]) > 0.01); }}", arg=a, timeout=20000)
    # the file is gone: said, and the app's own model of its kind
    (d / "quad.glb").rename(d / "away.glb")
    pg.evaluate("window.__sv.state().commit((ws) => { ws.tabs[0].plots[0].objects = ws.tabs[0].plots[0].objects.map(o => ({ ...o, color: '#118844' })); return ws; })")
    pg.locator(".toast", has_text="quad.glb").first.wait_for(timeout=30000)
    pg.wait_for_function(f"(() => {{ const m = {MODEL}; return m && m.n === 1 && Math.abs(m.radius - {builtin}) < 0.05; }})()", timeout=30000)


def test_a_template_brings_the_pair_and_the_follow_to_another_recording(pg):
    data = Path(pg.env["data"])
    text = mine.flight(data / "square.csv").read_text().split("\n")
    head = text[0].split(",")
    two = [text[0] + ",ins.lat,ins.lon,ins.alt"] + [r + "," + ",".join(f"{float(r.split(',')[head.index(k)]) + dv:.8f}" for k, dv in (("gps.lat", 3e-5), ("gps.lon", 3e-5), ("gps.alt", 4))) for r in text[1:] if r]
    for n in ("pair_a.csv", "pair_b.csv"):
        (data / n).write_text("\n".join(two) + "\n")
    open_files(pg, "pair_a.csv")
    pg.evaluate("window.__sv.setState({ startOpen: false })")
    pg.evaluate("""() => { const st = window.__sv.state(), r = st.runs.find(x => x.name.startsWith('pair_a')).id;
      const ob = (id, p, more) => ({ id, name: p, kind: 'drone', color: id === 'g' ? '#2266cc' : '#cc6622', lat: `${r}/${p}.lat`, lon: `${r}/${p}.lon`, alt: `${r}/${p}.alt`, ...more });
      st.commit((ws) => { const t = ws.tabs[0]; t.name = 'My map'; Object.assign(t.plots[0], { mode: '3d', signals: [], primaryObject: 'i', relatedObjects: ['g'], followObject: 'i',
        objects: [ob('g', 'gps', { roll: r + '/att.roll', pitch: r + '/att.pitch', yaw: r + '/att.yaw' }), ob('i', 'ins', { attitudeSource: { object: 'g' } })] }); ws.activeTab = t.id; return ws; }); }""")
    save_as_template(pg)
    pg.wait_for_selector(".tpl-editor")
    pg.locator(".tpl-editor input").first.fill("Pair kept")
    pg.locator(".tpl-editor .btn.primary").click()
    pg.wait_for_selector(".tpl-details h3:has-text('Pair kept')")
    tpl = pg.evaluate("fetch('/api/templates').then(r => r.json()).then(r => r.templates.find(t => t.name === 'Pair kept'))")
    assert tpl["tabs"][0]["plots"][0]["refs"] == {"primary": "o2", "related": ["o1"], "follow": "o2"}
    pg.keyboard.press("Escape")
    pg.locator(".run-head", has_text="pair_a.csv").click(button="right"); menu_item(pg, "Close this file")
    pg.wait_for_function("!window.__sv.state().runs.some(r => r.format !== 'derived')")
    open_files(pg, "pair_b.csv", clear=False)
    pg.click(".stage-bar .more-tabs"); menu_item(pg, "Open a template")
    pg.locator(".tpl-item", has_text="Pair kept").click()
    pg.locator(".tpl-actions .btn.primary").click()
    pg.wait_for_function("window.__sv.state().ws.tabs.at(-1).plots[0].objects?.[0]?.lat.startsWith(window.__sv.state().runs.find(x => x.name.startsWith('pair_b')).id)", timeout=20000)
    p = S(pg, "s.ws.tabs.at(-1).plots[0]")
    g, i = p["objects"]
    assert (g["name"], i["name"]) == ("gps", "ins") and (p["primaryObject"], p["relatedObjects"], p["followObject"]) == (i["id"], [g["id"]], i["id"])
    assert i["attitudeSource"] == {"object": g["id"]}


def test_what_was_set_in_the_window_is_kept_as_files_beside_the_recording(pg):
    d = Path(pg.env["data"]) / "beside"
    d.mkdir(exist_ok=True)
    mine.flight(d / "judged.csv")
    pg.keyboard.press("Control+o")
    pick(pg, str(d), "judged.csv")
    pg.wait_for_function("window.__sv.state().runs.some(r => r.name.startsWith('judged'))", timeout=30000)
    pg.evaluate("""() => { const st = window.__sv.state(), r = st.runs.find(x => x.name.startsWith('judged')).id;
      st.commit((ws) => { const p = ws.tabs[0].plots[0]; p.signals = [{ sig: r + '/motor_1', color: '#3D8BFD', width: 1.5, scale: 1, offset: 0, limits: { lo: null, hi: 0.55 } }];
        ws.places = [{ id: 'pl1', name: 'Tower', kind: 'area', lat: 32.7001, lon: 35.1001, points: [[32.7001, 35.1001], [32.7002, 35.1001], [32.7002, 35.1002]], alt: 40, top: 100, color: '#8b949e' },
          { id: 'pl2', name: 'Home', kind: 'point', lat: 32.7, lon: 35.1, icon: 'pin' }]; return ws; });
      window.__sv.setState({ startOpen: false, panel: 'log', besideOpen: true }); }""")
    row = lambda k: pg.locator(f"[data-beside='{k}']")      # noqa: E731
    row("checks").wait_for(timeout=30000)
    assert row("checks").get_attribute("data-file") == ""
    pg.locator("[data-testid='bs-save-checks']").click()
    pg.locator("[data-beside='checks'][data-file='judged.checks.json']").wait_for(timeout=20000)
    pg.locator("[data-checks-file='judged.checks.json'] [data-check][data-status='fail']").wait_for(timeout=20000)       # judged by it at once
    pg.locator("[data-testid='bs-save-site']").click()
    pg.locator("[data-beside='site'][data-file='judged.site.json']").wait_for(timeout=20000)
    ids = S(pg, "s.ws.places.map(p => p.id)")
    assert "pl2" in ids and "pl1" not in ids and any(i.startswith("site-") for i in ids)
    pg.locator("[data-testid='bs-save-model']").click()
    pg.locator("[data-beside='model'][data-file='judged.model.json']").wait_for(timeout=20000)
    # a file of his own over the one there: asked first
    (d / "class.json").write_text('{"checks": [{"signal": "motor_1", "hi": 5}]}')
    pg.locator("[data-testid='bs-use-checks']").click()
    pick(pg, str(d), "class.json")
    pg.locator(".dialog-foot .btn", has_text="Replace").click()
    pg.locator("[data-checks-file='judged.checks.json'] [data-check][data-status='pass']").wait_for(timeout=20000)
