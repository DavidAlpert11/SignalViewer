"""T11b: template matching lives in svcore/templates.py (one implementation for the UI and the
command line). It must answer exactly as the TypeScript version did - the recorded answers are in
tests/data/template_matching_ts.json:  python -m pytest backend/tests/test_template_matching.py"""
import json
import os
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))
from svcore import templates as T  # noqa: E402

DATA = json.load(open(os.path.join(HERE, "data", "template_matching_ts.json"), encoding="utf-8"))
ALL = T.builtin_templates() + DATA["templates"]


@pytest.mark.parametrize("case", DATA["cases"], ids=lambda c: f"{c['template']}-{len(c['runs'])}runs-{c['prefer']}")
def test_same_answers_as_the_typescript_version(case):
    t = next(x for x in ALL if x["id"] == case["template"])
    e = T.expand(t, ALL)
    assert T.auto_bind(e, case["runs"], case["prefer"]) == case["expected"]["bind"]
    f = T.fit(t, ALL, case["runs"])
    exp = case["expected"]["fit"]
    # an objects-only generator: the UI decides with its position roles (None here)
    assert (f is None and t.get("generator") == "objects") or f == pytest.approx(exp)
    assert [T.match_signal(n, w) for n, w in case["match"]] == case["expected"]["matches"]


def test_resolve_builds_tabs_with_signal_ids():
    runs = [{"id": "r1", "path": "/a/run_a.csv", "format": "csv", "signals": [{"name": n} for n in ("Speed", "RPM", "Gear")]},
            {"id": "r2", "path": "/b/run_b.csv", "format": "csv", "signals": [{"name": n} for n in ("Speed", "Temp")]}]
    one = next(x for x in DATA["templates"] if x["id"] == "m-one")
    r = T.resolve(one, ALL, {"main": "r1"}, runs)
    assert [s["sig"] for s in r["tabs"][0]["plots"][0]["signals"]] == ["r1/Speed", "r1/Gear"]
    assert r["missing"] == [] and r["dropped"] == []
    r = T.resolve(one, ALL, {"main": T.ALL}, runs)                 # all files: Speed from both, colour left to the caller
    sp = r["tabs"][0]["plots"][0]["signals"]
    assert [s["sig"] for s in sp] == ["r1/Speed", "r2/Speed", "r1/Gear"] and sp[0]["color"] is None
    r = T.resolve(one, ALL, {"main": "r2"}, runs)                 # no RPM in run_b: that plot is dropped, Gear missing
    assert r["dropped"] == ["T › R"] and set(r["missing"]) == {"Gear", "RPM"}
    assert r["tabs"][0]["rows"] == 1                              # one plot left of two
    filled = T.fill_colors(T.resolve(one, ALL, {"main": T.ALL}, runs))
    assert all(s["color"] for s in filled["tabs"][0]["plots"][0]["signals"])
    extra = [{"name": "Q", "rows": 1, "cols": 1, "plots": [{"title": "t", "signals": [{"name": "Temp", "slot": "main"}]}]}]
    r = T.resolve(one, ALL, {"main": "r2"}, runs, chosen=[], extra_tabs=extra)   # generator tabs from the UI
    assert [t["name"] for t in r["tabs"]] == ["Q"] and r["tabs"][0]["plots"][0]["signals"][0]["sig"] == "r2/Temp"


def test_objects_need_a_position():
    runs = [{"id": "r1", "path": "/f.BIN", "format": "bin", "signals": [{"name": n} for n in ("GPS.Lat", "GPS.Lng", "GPS.Alt", "ATT.Yaw")]}]
    t = next(x for x in ALL if x["id"] == "bi-ap-flight")
    r = T.resolve(t, ALL, {"main": "r1"}, runs)
    o = r["tabs"][0]["plots"][0]["objects"][0]
    assert (o["lat"], o["lon"], o["alt"], o["yaw"], o["roll"]) == ("r1/GPS.Lat", "r1/GPS.Lng", "r1/GPS.Alt", "r1/ATT.Yaw", None)
    no_pos = [{"id": "r1", "path": "/f.BIN", "format": "bin", "signals": [{"name": "ATT.Yaw"}]}]
    assert T.resolve(t, ALL, {"main": "r1"}, no_pos)["tabs"] == []


def test_an_object_without_its_position_does_not_make_a_template_fit():
    """A log with attitude and no GPS: the map and 3D template would open nothing (its objects need a
    position), so it must not be suggested - the template strip offered it and the click said
    'Nothing to open'. (UR2: the Flight tab plots ATT.Roll too - the object's other attitude roles alone still fit nothing.)"""
    t = next(x for x in ALL if x["id"] == "bi-ap-flight")
    att = [{"id": "r1", "path": "/f.BIN", "format": "bin", "signals": [{"name": n} for n in ("ATT.Pitch", "ATT.Yaw")]}]
    assert T.fit(t, ALL, att) == 0.0
    gps = [{"id": "r1", "path": "/f.BIN", "format": "bin",
            "signals": [{"name": n} for n in ("ATT.Roll", "ATT.Pitch", "ATT.Yaw", "GPS.Lat", "GPS.Lng", "GPS.Alt", "CTUN.Alt", "VIBE.VibeZ")]}]
    assert T.fit(t, ALL, gps) > 0.5


def test_ardupilot_flight_tab_is_a_map_beside_plots_with_the_track_coloured_by_mode():
    """UR2: the ArduPilot review opens on Flight - a 2 x 2 tab, the map's track coloured by MODE.Mode, linked time axes."""
    runs = [{"id": "r1", "path": "/a/f.bin", "format": "bin", "signals": [{"name": n} for n in (
        "GPS.Lat", "GPS.Lng", "GPS.Alt", "ATT.Roll", "ATT.DesRoll", "ATT.Pitch", "ATT.Yaw", "CTUN.Alt", "CTUN.DAlt",
        "VIBE.VibeX", "VIBE.VibeY", "VIBE.VibeZ", "MODE.Mode")]}]
    review = next(x for x in ALL if x["id"] == "bi-ap-review")
    assert review["defaultTabs"][0] == "Flight" and review["includes"][0] == "bi-ap-flight"
    r = T.resolve(next(x for x in ALL if x["id"] == "bi-ap-flight"), ALL, {"main": "r1"}, runs)
    tab = r["tabs"][0]
    assert (tab["rows"], tab["cols"], tab["linkX"]) == (2, 2, True) and len(tab["plots"]) == 4
    obj = tab["plots"][0]["objects"][0]
    assert obj["trackColor"] == "state" and obj["colorSig"] == "r1/MODE.Mode"
    runs[0]["signals"] = [s for s in runs[0]["signals"] if s["name"] != "MODE.Mode"]    # no mode: the plain track
    obj = T.resolve(next(x for x in ALL if x["id"] == "bi-ap-flight"), ALL, {"main": "r1"}, runs)["tabs"][0]["plots"][0]["objects"][0]
    assert "trackColor" not in obj


def test_guidance_loops_plane_and_copter():
    """GL1 (owner, 2026-12-02: "the guidance loops too - L1 and the rest - not only the control"): the Guidance loops
    collection gives a Plane log its L1 navigation and TECS tabs, a Copter log its position controller (the PSC* of 4.1+
    or the older NTUN), each with what the log has; the tabs of the other vehicle are left out."""
    g = next(x for x in ALL if x["id"] == "bi-ap-guidance")
    plane = [{"id": "p", "path": "/plane.BIN", "format": "bin", "signals": [{"name": n} for n in (
        "NTUN.XT", "NTUN.XTi", "NTUN.NavBrg", "NTUN.TBrg", "NTUN.Dist", "CTUN.NavRoll", "CTUN.Roll", "MODE.Mode",
        "TECS.h", "TECS.hdem", "TECS.dh", "TECS.dhdem", "TECS.sp", "TECS.spdem", "TECS.th", "TECS.ph")]}]
    r = T.resolve(g, ALL, {"main": "p"}, plane)
    names = [t["name"] for t in r["tabs"]]
    assert names == ["Navigation (L1)", "TECS"], names
    l1 = r["tabs"][0]["plots"]
    assert [s["sig"] for s in l1[0]["signals"]] == ["p/NTUN.XT", "p/NTUN.XTi"] and len(l1) == 4
    # a newer Plane's names (WpDist, TargBrg) by the alternatives
    newer = [{"id": "q", "path": "/p2.BIN", "format": "bin", "signals": [{"name": n} for n in ("NTUN.XT", "NTUN.WpDist", "NTUN.TargBrg", "NTUN.NavBrg")]}]
    q = T.resolve(g, ALL, {"main": "q"}, newer)
    sigs = [s["sig"] for p in q["tabs"][0]["plots"] for s in p["signals"]]
    assert "q/NTUN.WpDist" in sigs and "q/NTUN.TargBrg" in sigs
    copter = [{"id": "c", "path": "/copter.BIN", "format": "bin", "signals": [{"name": n} for n in (
        "PSCN.TPN", "PSCN.PN", "PSCN.TVN", "PSCN.VN", "PSCE.TPE", "PSCE.PE", "PSCE.TVE", "PSCE.VE",
        "PSCD.TPD", "PSCD.PD", "PSCD.TVD", "PSCD.VD", "CTUN.DAlt", "CTUN.Alt", "CTUN.DCRt", "CTUN.CRt")]}]
    c = T.resolve(g, ALL, {"main": "c"}, copter)
    assert [t["name"] for t in c["tabs"]] == ["Position controller", "Altitude"] and len(c["tabs"][0]["plots"]) == 6
    old = [{"id": "o", "path": "/old.BIN", "format": "bin", "signals": [{"name": n} for n in ("NTUN.DPosX", "NTUN.PosX", "NTUN.DVelX", "NTUN.VelX")]}]
    o = T.resolve(g, ALL, {"main": "o"}, old)
    assert [s["sig"] for s in o["tabs"][0]["plots"][0]["signals"]] == ["o/NTUN.DPosX", "o/NTUN.PosX"]


def test_ly4_a_span_and_the_cells_under_it_come_back_from_a_template():
    """LY4: a template saved with a plot over its row keeps the span and the empty cell under it (the cells stay in
    place); when a plot of the tab finds no signal, the plots close up as before and the span goes."""
    from svcore.templates import resolve
    runs = [{"id": "r1", "name": "a.csv", "format": "csv", "signals": [{"id": "r1/x", "name": "x"}, {"id": "r1/y", "name": "y"}]}]
    sig = lambda n: {"name": n, "slot": "main", "color": None}     # noqa: E731
    tpl = {"id": "t", "name": "t", "slots": [{"id": "main", "name": "File"}], "tabs": [{"name": "T", "rows": 2, "cols": 2, "plots": [
        {"title": "A", "signals": [sig("x")], "colSpan": 2}, {"title": "", "signals": [], "cover": True},
        {"title": "C", "signals": [sig("y")]}, {"title": "D", "signals": [sig("x")]}]}]}
    tab = resolve(tpl, [tpl], {"main": "r1"}, runs)["tabs"][0]
    assert [p["title"] for p in tab["plots"]] == ["A", "", "C", "D"] and tab["plots"][0]["colSpan"] == 2 and tab["plots"][1]["cover"]
    tpl["tabs"][0]["plots"][2]["signals"] = [sig("nope")]
    tab = resolve(tpl, [tpl], {"main": "r1"}, runs)["tabs"][0]
    assert [p["title"] for p in tab["plots"]] == ["A", "D"] and "colSpan" not in tab["plots"][0]


def test_an_empty_cell_is_not_left_out_and_a_limit_is_of_the_converted_signal(tmp_path, monkeypatch):
    """NC2-A: "Left out (not in these files): Power, Speed error" was the grid's two empty cells; and a limit in rpm was
    judged by the command line against rad/s."""
    from app import batch, checks
    from svcore import templates as tplm
    t = {"version": 2, "id": "t", "name": "T", "slots": [{"id": "main", "name": "F"}], "inputs": [{"name": "Shaft [rad/s]", "transform": {"scale": 9.549297, "unit": "rpm"}}],
         "tabs": [{"name": "A", "rows": 1, "cols": 2, "plots": [{"title": "s", "signals": [{"name": "Shaft [rad/s]", "limits": {"hi": 1000}}]}, {"title": "", "signals": [], "empty": True}]}]}
    runs = [{"id": "a", "name": "a.csv", "path": "a.csv", "format": "csv", "signals": [{"id": "a/Shaft [rad/s]", "name": "Shaft [rad/s]"}]}]
    r = tplm.resolve(t, [t], {"main": "a"}, runs)
    assert r["dropped"] == [] and len(r["tabs"][0]["plots"]) == 2 and r["tabs"][0]["cols"] == 2
    assert tplm.resolve({**t, "tabs": [{**t["tabs"][0], "plots": t["tabs"][0]["plots"][1:]}]}, [], {"main": "a"}, runs)["tabs"] == []
    old = tplm.resolve({**t, "tabs": [{**t["tabs"][0], "plots": [t["tabs"][0]["plots"][0], {"title": "", "signals": []}]}]}, [], {"main": "a"}, runs)
    assert len(old["tabs"][0]["plots"]) == 1 and old["dropped"] == []                   # one of 1.62 opens as it did
    p = tmp_path / "a.csv"
    p.write_text("time,Shaft [rad/s]\n" + "".join("%g,%g\n" % (i / 10, 100 + i) for i in range(20)), encoding="utf-8")
    monkeypatch.setattr(batch, "all_templates", lambda: [t])
    monkeypatch.setattr(batch, "find_template", lambda ref, all_: t)
    c = checks.template_checks("T", str(p))
    assert c[0]["hi"] == 1000 and abs(c[0]["scale"] * 105 - 1002.7) < 0.1
