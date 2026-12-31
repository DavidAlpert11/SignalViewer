"""Objects on the map: added through the dialog (signals filled in from their names, from any
file), drawn at the timeline's time pointing where they head, followed, removed with their file.

    python -m pytest tests/e2e/test_map_objects.py -q
"""
import os

import shutil
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, frames, map_drawn, menu_item, open_files, pg, S, object_form, save_as  # noqa: E402,F401


@pytest.fixture(autouse=True)
def _files(pg):
    d = pg.env["data"]
    path = os.path.join(d, "obj_aircraft.csv")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write("Time,GPS.Lat,GPS.Lng,GPS.Alt,ATT.Yaw,ATT.Pitch,ATT.Roll\n")
            for i in range(600):
                t = i * 0.5
                f.write(f"{t},{32.0 + i * 1e-4:.6f},{34.8:.6f},{1000 + i},{90.0:.1f},0,0\n")   # moving north, nose east
        with open(os.path.join(d, "obj_ship.csv"), "w") as f:
            f.write("Time,lat,lon\n")
            for i in range(300):
                f.write(f"{i * 1.0},{32.05:.6f},{34.70 + i * 1e-4:.6f}\n")                     # moving east
    yield


def _map_with_objects(pg):
    open_files(pg, "obj_aircraft.csv", "obj_ship.csv")
    pg.locator(".plot .mode-btn").first.click(); pg.locator(".menu.ctx button", has_text="Map").first.click()
    pg.locator(".obj-add").click(); object_form(pg)
    # each role: a signal typed by name (SignalField) - the one guessed from the names is shown in it
    filled = pg.evaluate("[...document.querySelectorAll('.obj-role .picker-val')].map(e => e.querySelector('.ph') ? '' : e.textContent.trim())")
    assert filled == ["GPS.Lat", "GPS.Lng", "GPS.Alt", "ATT.Yaw", "ATT.Pitch", "ATT.Roll"]
    pg.locator(".obj-dialog .btn.primary").click()
    pg.locator(".obj-add").click(); object_form(pg)                              # the ship: the found row not added yet
    pg.locator(".obj-kind", has_text="Ship").click()
    pg.select_option(".obj-main select", label="obj_ship.csv")
    assert pg.locator(".obj-dialog .obj-name input").input_value() == "obj_ship"     # N5: the found name (no prefix: the file's) stays
    pg.locator(".obj-dialog .btn.primary").click()
    pg.wait_for_selector(".obj-chip >> nth=1")
    return S(pg, "s.ws.tabs[0].plots[0].objects")


def test_add_objects_from_two_files(pg):
    objs = _map_with_objects(pg)
    assert [o["kind"] for o in objs] == ["aircraft", "ship"]
    assert objs[1]["lat"].endswith("/lat") and objs[1]["yaw"] is None          # heading from motion
    assert pg.locator(".obj-chip").count() == 2


def test_object_position_and_heading_at_the_time(pg):
    objs = _map_with_objects(pg)
    # the server's track: aircraft heading from its yaw (90 = east), ship from its motion (east)
    tr = pg.evaluate(f"""fetch('/api/object_track', {{ method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{ lat: '{objs[1]['lat']}', lon: '{objs[1]['lon']}' }}) }}).then(r => r.json())""")
    import base64
    import struct
    course = struct.unpack(f"<{tr['n']}f", base64.b64decode(tr["course"]))
    assert all(abs(c - 90) < 1 for c in course[5:-5])
    # the models are drawn where the objects are at the timeline's time: the ship's place moves east as time moves
    map_drawn(pg, "obj_ship")
    where = """((t) => { const { widget: w, Cesium: C } = window.__svGlobe; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
        if (p instanceof C.LabelCollection) for (let k = 0; k < p.length; k++) if (p.get(k).text === 'obj_ship') return C.Math.toDegrees(C.Cartographic.fromCartesian(p.get(k).position).longitude); } })()"""
    for t in (10, 250):
        pg.evaluate(f"window.__sv.setState({{ cursor: {{ ...window.__sv.state().cursor, on: true, t1: {t} }} }})")
        frames(pg, 3)
        assert abs(pg.evaluate(where) - (34.70 + t * 1e-4)) < 2e-5


def test_follow_and_remove_with_its_file(pg):
    _map_with_objects(pg)
    pg.locator(".obj-chip").first.click(button="right"); pg.locator(".menu button", has_text="Keep it in the middle").click()
    assert S(pg, "s.ws.tabs[0].plots[0].followObject") is not None
    pg.locator(".obj-chip").first.click(button="right"); pg.locator(".menu button", has_text="Keep it in the middle").click()
    assert S(pg, "s.ws.tabs[0].plots[0].followObject") is None
    # closing the ship's file (the file panel's menu) removes the ship - its position is gone - and
    # keeps the aircraft
    pg.locator(".run-head", has_text="obj_ship.csv").click(button="right")
    menu_item(pg, "Close this file")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].objects.length === 1")
    assert [o["kind"] for o in S(pg, "s.ws.tabs[0].plots[0].objects")] == ["aircraft"]


def test_edit_and_remove_object(pg):
    _map_with_objects(pg)
    pg.locator(".obj-chip-main").first.click()
    pg.wait_for_selector(".obj-dialog")
    pg.locator(".obj-dialog .obj-name input").fill("Heron 7")
    pg.locator(".obj-kind", has_text="UAV").click()
    pg.locator(".obj-dialog .btn.primary").click()
    o = S(pg, "s.ws.tabs[0].plots[0].objects[0]")
    assert o["name"] == "Heron 7" and o["kind"] == "uav"
    pg.locator(".obj-chip").first.locator("button[aria-label^='Remove']").click()
    assert len(S(pg, "s.ws.tabs[0].plots[0].objects")) == 1
    pg.keyboard.press("Control+z")                                              # undo brings it back
    assert len(S(pg, "s.ws.tabs[0].plots[0].objects")) == 2


def _three(pg):
    import shutil
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    shutil.copy(os.path.join(root, "examples", "three_objects.csv"), pg.env["data"])
    open_files(pg, "three_objects.csv")
    pg.locator(".plot .mode-btn").first.click(); pg.locator(".menu.ctx button", has_text="Map").first.click()


def test_found_objects_add_all_in_one_undo(pg):
    """N5: the three objects of the fixture are found, classified, from their own prefixes, and added in
    one click and one Undo; *Why?* says why in plain words."""
    _three(pg)
    pg.locator(".obj-add").click()
    pg.wait_for_selector(".obj-found")
    rows = pg.locator(".obj-found-row")
    assert [rows.nth(i).locator(".obj-found-name").input_value() for i in range(3)] == ["phys", "nav", "gps"]
    assert pg.locator(".obj-found .obj-cls").all_inner_texts() == ["truth", "navigation", "receiver"]
    assert rows.nth(1).locator(".obj-chip-sig").all_inner_texts() == ["nav.lat", "nav.lon", "nav.alt", "nav.att.roll", "nav.att.pitch", "nav.att.yaw"]
    rows.nth(1).locator(".obj-why").click()
    why = rows.nth(1).locator(".obj-why-lines").inner_text()
    assert "names under the prefix nav" in why and "sub-group att of nav" in why and "the word 'nav'" in why
    rows.nth(2).locator(".obj-why").click()
    assert "course over ground" in rows.nth(2).locator(".obj-why-lines").inner_text()     # gps: position only
    assert "How to name your signals" in pg.locator(".obj-naming").inner_text()
    n0 = len(S(pg, "window.__sv.state().ws.tabs[0].plots[0].objects ?? []"))
    pg.locator(".obj-add-all", has_text="Add all (3)").click()
    pg.wait_for_selector(".obj-found", state="detached")
    objs = S(pg, "s.ws.tabs[0].plots[0].objects")
    assert [o["name"] for o in objs] == ["phys", "nav", "gps"] and n0 == 0
    assert objs[0]["roll"].endswith("/phys.att.roll") and objs[2]["yaw"] is None   # no mixed sources
    assert len({o["color"] for o in objs}) == 3
    pg.keyboard.press("Control+z")                                              # one Undo takes all three
    pg.wait_for_function("(window.__sv.state().ws.tabs[0].plots[0].objects ?? []).length === 0")


def test_found_objects_add_selected_and_shown_as_added(pg):
    _three(pg)
    pg.locator(".obj-add").click()
    pg.wait_for_selector(".obj-found")
    pg.locator(".obj-found-row").nth(2).locator(".obj-found-check").uncheck()
    pg.locator(".obj-found-row").nth(0).locator(".obj-found-name").fill("Truth")
    pg.locator(".obj-add-sel").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].objects.length === 2")
    assert [o["name"] for o in S(pg, "s.ws.tabs[0].plots[0].objects")] == ["Truth", "nav"]
    pg.locator(".obj-add").click()
    pg.wait_for_selector(".obj-found")
    assert pg.locator(".obj-found-row.added").count() == 2 and pg.locator(".obj-add-all").inner_text() == "Add"


def test_suggestion_bar_adds_every_object_with_its_look(pg):
    """N5: opening a file with objects shows "3 objects found: phys, nav, gps"; Add all puts them on a new
    map (the tab has none), each with its class's look - navigation dashed, the receiver as points and
    drawn by its motion; one Undo takes them back; × hides the bar for the file."""
    import shutil
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    shutil.copy(os.path.join(root, "examples", "three_objects.csv"), pg.env["data"])
    open_files(pg, "three_objects.csv")
    bar = pg.locator(".obj-suggest")
    bar.wait_for()
    assert "3 objects found: phys, nav, gps" in bar.inner_text()
    bar.locator(".obj-suggest-add").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots.some((p) => (p.mode === 'geo' || p.mode === '3d') && (p.objects ?? []).length === 3)")
    objs = S(pg, "s.ws.tabs[0].plots.find((p) => (p.mode === 'geo' || p.mode === '3d')).objects")
    look = {o["name"]: (o.get("cls"), o.get("track"), o.get("attitudeSource")) for o in objs}
    assert look == {"phys": ("truth", None, None), "nav": ("navigation", "dash", None), "gps": ("receiver", "points", "motion")}
    pg.wait_for_selector(".obj-suggest:not(.obj-compare-offer)", state="detached")   # nothing new to suggest
    assert "Compare the objects with phys" in pg.locator(".obj-compare-offer").inner_text()   # N7: but their comparison
    gps_chip = pg.locator(".obj-chip", has_text="gps")
    assert gps_chip.locator(".obj-att-badge").count() == 1                      # ≈: its attitude is from motion
    assert pg.locator(".obj-chip", has_text="nav").locator(".obj-att-badge").count() == 0
    pg.locator(".toast button", has_text="Undo").click()
    pg.wait_for_function("!window.__sv.state().ws.tabs[0].plots.some((p) => (p.objects ?? []).length)")
    bar.wait_for()
    bar.locator(".obj-suggest-hide").click()
    pg.wait_for_selector(".obj-suggest", state="detached")


def test_found_list_borrows_an_attitude(pg):
    """N5: a position-only row may borrow the angles of another row; the object then points as that one
    does (its chip shows ≈), and editing it offers the source again (one commit)."""
    _three(pg)
    pg.locator(".obj-add").click()
    pg.wait_for_selector(".obj-found")
    gps = pg.locator(".obj-found-row").nth(2)
    gps.locator(".obj-found-att select").select_option(label="from nav")
    gps.locator(".obj-why").click()
    assert "borrowed from nav" in gps.locator(".obj-why-lines").inner_text()
    pg.locator(".obj-add-all").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].objects.length === 3")
    objs = {o["name"]: o for o in S(pg, "s.ws.tabs[0].plots[0].objects")}
    assert objs["gps"]["attitudeSource"] == {"object": objs["nav"]["id"]}
    chip = pg.locator(".obj-chip", has_text="gps")
    assert "borrowed from nav" in chip.locator(".obj-att-badge").get_attribute("aria-label")
    chip.locator(".obj-chip-main").click()
    pg.wait_for_selector(".obj-dialog")
    sel = pg.locator(".obj-att-source")
    assert sel.evaluate("e => e.options[e.selectedIndex].text") == "from nav"
    sel.select_option("motion")
    pg.locator(".obj-min-speed").fill("2.5")
    pg.locator(".obj-save").click()
    o = [x for x in S(pg, "s.ws.tabs[0].plots[0].objects") if x["name"] == "gps"][0]
    assert o["attitudeSource"] == "motion" and o["minSpeed"] == 2.5


def test_suggestion_bar_choose_opens_the_list_on_a_new_map(pg):
    """The bar's Choose… on a tab without a map makes one and opens the found list on it (it took the
    new plot's id while placePlot kept the empty plot's, so nothing opened)."""
    import shutil
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    shutil.copy(os.path.join(root, "examples", "three_objects.csv"), pg.env["data"])
    open_files(pg, "three_objects.csv")
    pg.locator(".obj-suggest-choose").click()
    pg.wait_for_selector(".obj-found")
    assert S(pg, "s.ws.tabs[0].plots.some((p) => (p.mode === 'geo' || p.mode === '3d'))")


def test_export_the_objects_for_tacview(pg):
    """N8: a map's objects saved as Tacview's ACMI 2.2 from the plot's menu - each object with its
    position and attitude (the receiver's from its motion)."""
    import shutil
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    shutil.copy(os.path.join(root, "examples", "three_objects.csv"), pg.env["data"])
    open_files(pg, "three_objects.csv")
    pg.locator(".obj-suggest .obj-suggest-add").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots.some((p) => (p.mode === 'geo' || p.mode === '3d') && (p.objects ?? []).length === 3)")
    i = S(pg, "s.ws.tabs[0].plots.findIndex((p) => (p.mode === 'geo' || p.mode === '3d'))")
    pg.locator(".plot-more").nth(i).click()
    pg.locator(".menu.ctx button", has_text="Save / export").hover()   # review: in Save / export                # P1: one submenu
    menu_item(pg, "Tacview (.acmi)…")
    pg.wait_for_selector(".dialog:has(.savename) .crumbs input")                      # the picker has loaded its folder
    save_as(pg, "flight")
    pg.wait_for_selector(".toast:has-text('3 object(s) saved for Tacview')", timeout=90000)
    with open(os.path.join(pg.env["out"], "flight.acmi"), encoding="utf-8-sig") as f:
        lines = f.read().splitlines()
    assert lines[:2] == ["FileType=text/acmi/tacview", "FileVersion=2.2"]
    named = [x for x in lines if ",CallSign=" in x]                                # P1: Name is the model
    assert [x.split(",CallSign=")[1].split(",")[0] for x in named] == ["phys", "nav", "gps"]
    assert all(",Name=C172," in x for x in named)
    assert all(len(x.split(",")[1][2:].split("|")) == 6 for x in named)       # position and attitude each


# FR12: from the owner's notes of 2026-11-03 (1.20; the file was test_owner_notes_1_20.py)
ROOT = os.path.join(os.path.dirname(__file__), "..", "..")


def test_map_track_coloured_by_the_flight_mode(pg):
    src = os.path.join(ROOT, "examples", "copter_flight.bin")
    shutil.copy(src, os.path.join(pg.env["data"], "copter_flight.bin"))
    open_files(pg, "copter_flight.bin")
    rid = S(pg, "s.runs[0].id")
    obj = {"id": "o1", "name": "Copter", "kind": "drone", "color": "#E5677A", "lat": f"{rid}/GPS[0].Lat [deg]",
           "lon": f"{rid}/GPS[0].Lng [deg]", "trail": True, "trackColor": "state", "colorSig": f"{rid}/MODE.Mode"}
    pg.evaluate("""(o) => window.__sv.state().commit((ws) => { const p = ws.tabs[0].plots[0];
        p.mode = 'geo'; p.xSignal = o.lon; p.signals = [{sig: o.lat, color: '#3D8BFD', width: 1.5, scale: 1, offset: 0}]; p.objects = [o]; return ws; })""", obj)
    pg.wait_for_selector(".track-key", timeout=30000)
    txt = pg.locator(".track-key").inner_text()
    assert "MODE.Mode" in txt and "AUTO" in txt and "LOITER" in txt
    # the object's dialog: the choice and its signal
    pg.locator(".obj-chip-main").first.click()
    assert pg.locator(".obj-trackcolor select").input_value() == "state"


def test_my_own_columns_in_metres_and_my_own_model_placed_from_their_origin(pg):
    """INS-L: a user's file (its own names and extra columns) beside a site file with an origin is on the map by itself, its
    vehicle as the site file says; their own OBJ starts at that origin, is placed in metres of it, turned, scaled"""
    import json
    from test_features import found_chip, goto_folder
    d = os.path.join(pg.env["data"], "metres")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "mine.csv"), "w") as f:
        f.write("t,volts,ins_z,ins_y,ins_x,gt_x,gt_y,gt_z\n" + "".join(f"{i * 0.1:.1f},12,{5 + i * 0.01:.2f},{i * 0.05:.2f},{i * 0.1:.2f},{i * 0.1 + 0.2:.2f},{i * 0.05:.2f},{5 + i * 0.01:.2f}\n" for i in range(200)))
    with open(os.path.join(d, "site.json"), "w") as f:
        json.dump({"origin": [32.6, 35.3, 55], "vehicle": "drone", "limits": {"collision": 0.4}, "sensor": {},
                   "points": [{"name": "P1", "east": 10, "north": 3, "up": 6}]}, f)
    with open(os.path.join(d, "box.obj"), "w") as f:                            # 2 x 3 x 4 in the file's unit
        f.write("".join(f"v {x} {y} {z}\n" for x in (0, 2) for y in (0, 3) for z in (0, 4)) + "f 1 2 4 3\nf 5 6 8 7\nf 1 2 6 5\nf 3 4 8 7\nf 1 3 7 5\nf 2 4 8 6\n")
    pg.keyboard.press("Control+o")
    goto_folder(pg, d)
    pg.locator(".dialog .dialog-body .fs-row", has_text="mine.csv").first.dblclick()
    pg.locator(".plot-empty-start .empty-map").click()                               # Map and full check: a truth, a navigation, a site to be judged against
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.plots.some(p => (p.objects || []).length === 2))", timeout=60000)
    run = S(pg, "s.runs.find(r => r.name === 'mine.csv')")
    assert (run["siteOrigin"]["at"], run["vehicle"], run["vehicleReach"]) == ([32.6, 35.3, 55], "drone", 0.4)
    names = S(pg, "s.ws.tabs.flatMap(t => t.plots).find(p => (p.objects || []).length === 2).objects.map(o => o.name)")
    assert sorted(names) == ["gt", "ins"]
    pid = S(pg, "s.ws.tabs.flatMap(t => t.plots).find(p => (p.objects || []).length === 2).id")
    pg.evaluate("(id) => window.__sv.setState({ placesPanel: id })", pid)
    pg.locator(".pl-add-model").click()
    goto_folder(pg, d)
    pg.locator(".dialog .dialog-body .fs-row", has_text="box.obj").first.dblclick()
    dlg = pg.locator(".place-dialog")
    dlg.locator(".place-model-size", has_text="2 × 3 × 4").wait_for(timeout=20000)
    assert dlg.locator(".place-pos").input_value() == "32.6, 35.3" and dlg.locator(".place-alt").input_value() == "55"
    dlg.locator(".place-scale").fill("0.5")
    dlg.locator(".place-model-size", has_text="1 × 1.5 × 2").wait_for()
    dlg.locator(".place-heading").fill("90")
    dlg.locator(".place-m0").fill("12.5")
    dlg.locator(".place-m2").fill("1.5")
    assert dlg.locator(".place-m0").input_value() == "12.5" and dlg.locator(".place-alt").input_value() == "56.5"
    dlg.locator(".place-save").click()
    pg.wait_for_function("(window.__sv.state().ws.places || []).some(p => p.model && p.name === 'box')", timeout=20000)
    p = S(pg, "s.ws.places.find(p => p.name === 'box')")
    assert abs(p["lat"] - 32.6) < 1e-6 and abs((p["lon"] - 35.3) * 93900 - 12.5) < 0.05 and p["alt"] == 56.5
    assert p["model"]["heading"] == 90 and p["model"]["scale"] == 0.5 and p["model"]["file"].endswith("box.obj")


def test_a_model_placed_as_a_structure_to_keep_away_from_is_judged(pg):
    """one way to put a 3D model on the map: marked, it counts as a site file's model - the line over the recording says how
    near it came; Undo takes the judgement back"""
    from test_features import goto_folder
    d = os.path.join(pg.env["data"], "tower")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "past_tower.csv"), "w") as f:                      # north at 10 m/s, 30 m high
        f.write("time,ins.lat,ins.lon,ins.alt\n" + "".join(f"{i * 0.1:.1f},{32 + i / 111194.9:.8f},35.0,30\n" for i in range(1000)))
    with open(os.path.join(d, "tower.obj"), "w") as f:
        f.write("".join(f"v {x} {y} {z}\n" for x in (-5, 5) for y in (-5, 5) for z in (0, 40)) + "f 1 2 4 3\nf 5 6 8 7\nf 1 2 6 5\nf 3 4 8 7\nf 1 3 7 5\nf 2 4 8 6\n")
    pg.evaluate("fetch('/api/settings', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({changes: {'sv3.openView': 'drawn', runLineAs: 'full'}})})")
    pg.wait_for_timeout(300)
    pg.reload()
    pg.wait_for_selector(".app")
    pg.keyboard.press("Control+o")
    goto_folder(pg, d)
    pg.locator(".dialog .dialog-body .fs-row", has_text="past_tower.csv").first.dblclick()
    line = pg.locator(".run-answer .ra-head")
    line.filter(has_text="Nothing to compare the navigation with").wait_for(timeout=60000)
    pid = S(pg, "s.ws.tabs.flatMap(t => t.plots).find(p => (p.objects || []).length).id")
    file = os.path.join(d, "tower.obj")
    pg.evaluate("""([plotId, file]) => window.__sv.setState({ placeEdit: { plotId, place: { kind: 'point', name: 'Tower', lat: 32 + 500 / 111194.9, lon: 35 + 12 / 94300, alt: 0, model: { file } } } })""", [pid, file])
    dlg = pg.locator(".place-dialog")
    assert not dlg.locator(".place-solid input").is_checked() and dlg.locator(".place-keep").count() == 0      # only drawn, unless it is said
    dlg.locator(".place-solid input").check()
    dlg.locator(".place-keep").fill("10")
    dlg.locator(".place-save").click()
    line.filter(has_text="from Tower").wait_for(timeout=30000)
    assert "nearer than the 10 m to keep" in line.inner_text(), line.inner_text()
    p = S(pg, "s.ws.places.find(p => p.name === 'Tower').model")
    assert (p["site"], p["clearance"]) == (True, 10)
    pg.evaluate("window.__sv.state().undo()")                    # (the focus is in the places' own search box)
    line.filter(has_text="Nothing to compare the navigation with").wait_for(timeout=30000)


def test_a_map_at_rest_is_not_drawn(pg):
    """Reading the camera's heading turned it by a last digit, so the map was drawn again for ever (steadyCamera.ts): a computer
    with no graphics card had no time left for anything else."""
    shutil.copy(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "three_objects.csv"), pg.env["data"])
    open_files(pg, "three_objects.csv")
    pg.locator(".obj-suggest-add").click()
    pg.wait_for_function("window.__svGlobe?.widget.scene.globe.tilesLoaded && document.querySelector('.rel-panel')", timeout=120000)
    n = "window.__svGlobe.widget.scene.frameState.frameNumber"
    still = False
    for _ in range(20):                                  # (the last tiles and names come in: it settles)
        a = pg.evaluate(n)
        pg.wait_for_timeout(3000)
        still = pg.evaluate(n) == a
        if still:
            break
    assert still, "still drawn a minute after the last tile"
