"""N16: the guidance-navigation-control chain end to end (svcore/chain.py, app/reportparts_chain.py) - each stage on
signals whose answer is known, and the end-to-end example: every planted fault found, in its stage, and nothing else
called an error."""
import json
import math
import os

import numpy as np
import pytest

from app.reportparts import expand_all, scan
from app.reportparts_chain import run_chain, why_text, WHY
from app.store import Store
from svcore import chain as ch

HERE = os.path.dirname(os.path.abspath(__file__))
E2E = os.path.join(HERE, "..", "..", "examples", "gnc_end_to_end", "mission_run.csv")


def reader(d):
    return lambda sid: d[sid]


# ------------------------------------------------------------------------------------------------ the names

def test_kinds_and_layers_from_the_names():
    ids = ["r/" + n for n in ("gdn.acc_y_cmd", "gdn.acc_y", "ctrl.roll_cmd", "ctrl.roll", "ctrl.p_cmd", "ctrl.p", "RATE.RDes", "RATE.R",
                              "TECS.hdem", "TECS.h", "act.vtail_r_cmd", "act.vtail_r", "TECS.spdweight", "mix.roll", "mix.thrust",
                              "act.motor", "baro.alt", "mag.heading", "airspeed.ias", "imu.acc_x", "aero.CLa")]
    p = ch.plan(ids)
    got = {lp["name"]: (lp["kind"], lp["layer"]) for lp in p["loops"]}
    assert got == {"gdn.acc_y": ("accel", "guidance"), "ctrl.roll": ("attitude", "control"), "ctrl.p": ("rate", "control"),
                   "RATE.R": ("rate", "control"), "TECS.h": ("altitude", "guidance"),
                   "act.vtail_r": ("actuator", "actuators")}      # "_r" is a side, not the yaw rate
    assert p["speedWeight"] == "r/TECS.spdweight"
    assert p["outputs"] == ["r/act.motor"] and p["mixer"]["inputs"] == {"roll": "r/mix.roll", "thrust": "r/mix.thrust"}
    assert p["mixer"]["outputs"] == ["r/act.vtail_r_cmd", "r/act.motor"]
    assert {(s["sensor"], s["quantity"]) for s in p["sensors"]} == {("baro", "alt"), ("mag", "heading"), ("airspeed", "speed"), ("imu", "acc")}
    assert p["model"] == ["r/aero.CLa"]
    assert p["stages"] == ["model", "sensors", "guidance", "control", "actuators", "mixer"]


def test_the_words_are_one_file_for_the_app_and_the_server():
    words = json.load(open(os.path.join(HERE, "..", "svcore", "chain_names.json"), encoding="utf-8"))
    for k in ("layers", "kinds", "rate_groups", "speed_weight", "mixer_axes", "sensors", "sensor_quantities"):
        assert words[k]
    assert set(WHY["en"]) == set(WHY["he"])


# ------------------------------------------------------------------------------------------------ loops

T = np.arange(0, 60, 0.02)


def _loop(name="ctrl.roll", kind="attitude", layer="control"):
    return {"setpoint": f"r/{name}_cmd", "measured": f"r/{name}", "kind": kind, "layer": layer, "name": name}


def test_a_loop_that_follows_is_sound_and_one_that_rings_is_an_error():
    cmd = np.where((T > 10) & (T < 30), 10.0, 0.0)
    y = np.zeros_like(T)
    for k in range(1, len(T)):
        y[k] = y[k - 1] + (cmd[k] - y[k - 1]) * (1 - math.exp(-0.02 / 0.1))
    d = {"r/ctrl.roll_cmd": (T, cmd), "r/ctrl.roll": (T, y)}
    r = ch.check_loop(_loop(), reader(d), lambda s: False, None, ch.DEFAULTS)
    assert r["status"] == "ok" and r["why"][0][0] == "follows"
    ring = y + np.where((T > 40) & (T < 50), 5 * np.sin(2 * np.pi * 2 * T), 0.0)
    d["r/ctrl.roll"] = (T, ring)
    r = ch.check_loop(_loop(), reader(d), lambda s: False, None, ch.DEFAULTS)
    assert r["status"] == "error" and r["why"][0][0] == "poor"
    assert r["why"][0][1]["t0"] == pytest.approx(40, abs=0.3) and r["why"][0][1]["t1"] == pytest.approx(50, abs=0.3)


def test_a_rate_limited_climb_is_a_limitation_and_another_mode_is_not_counted():
    cmd = np.where(T > 5, 100.0, 0.0)
    y = np.clip((T - 5) * 4.0, 0, 100)                   # 4 m/s at most: it closes at a steady rate
    d = {"r/gdn.alt_cmd": (T, cmd), "r/gdn.alt": (T, y)}
    r = ch.check_loop(_loop("gdn.alt", "altitude", "guidance"), reader(d), lambda s: False, None, ch.DEFAULTS)
    # its own answer, learnt from the recording, has the rate in it: nothing is off, nothing is a limitation (owner, 2026-12-25)
    assert r["status"] == "ok" and r["why"][0][0] == "follows"
    # with a limit of the person's own the stretch is judged by it, and said as what it is
    own = ch.check_loop(_loop("gdn.alt", "altitude", "guidance"), reader(d), lambda s: False, None, {**ch.DEFAULTS, "trkFrac": 9.0})
    assert own["status"] == "limit" and own["why"][0][0] == "closing" and own["why"][0][1]["rate"] == pytest.approx(4, rel=0.25)
    # the same climb where the speed weight says pitch holds the speed: not the altitude loop's error
    d["r/gdn.alt"] = (T, np.where(T > 5, 20.0, 0.0))
    modes = (np.array([0.0, 30.0]), ["TAKEOFF", "CLIMB"])
    r = ch.check_loop(_loop("gdn.alt", "altitude", "guidance"), reader(d), lambda s: False, modes, ch.DEFAULTS, excused=["TAKEOFF"])
    assert all(s["status"] == "inactive" for s in r["spans"] if s["t1"] < 30)


def test_a_servo_saturated_and_rate_limited():
    cmd = np.clip(30 * np.sign(np.sin(2 * np.pi * T / 20)), -20, 20)
    y = np.zeros_like(T)
    for k in range(1, len(T)):
        y[k] = y[k - 1] + np.clip(cmd[k] - y[k - 1], -0.5, 0.5)      # 25 deg/s at most
    d = {"r/act.ail_cmd": (T, cmd), "r/act.ail": (T, y)}
    r = ch.check_loop(_loop("act.ail", "actuator", "actuators"), reader(d), lambda s: False, None, ch.DEFAULTS)
    codes = [w[0] for w in r["why"]]
    assert r["status"] == "limit" and "saturated" in codes and "ratelimit" in codes
    assert r["numbers"]["rateMax"] == pytest.approx(25, rel=0.05)


def test_a_servo_whose_command_is_at_its_limit_is_never_plain_sound():
    """its position is measured with noise, so it never stands still at its stop - the command does"""
    cmd = np.clip(30 * np.sin(2 * np.pi * T / 20), -20, 20)
    y = cmd + np.random.default_rng(0).normal(0, 0.05, len(T))
    r = ch.check_loop(_loop("act.ail", "actuator", "actuators"), reader({"r/act.ail_cmd": (T, cmd), "r/act.ail": (T, y)}), lambda s: False, None, ch.DEFAULTS)
    assert r["status"] == "limit" and [w[0] for w in r["why"]] == ["cmdLimit", "follows"]
    assert "% of the time" in why_text(*r["why"][0], "en")
    free = 15 * np.sin(2 * np.pi * T / 20)                 # the crest of a wave is no limit
    r = ch.check_loop(_loop("act.ail", "actuator", "actuators"), reader({"r/act.ail_cmd": (T, free), "r/act.ail": (T, free + y - cmd)}), lambda s: False, None, ch.DEFAULTS)
    assert r["status"] == "ok"
    # his own recording: at rest, a deflection held at the stop for a turn, at rest again
    turn = np.where((T > 20) & (T < 40), 20.0, 0.0) - np.where(T >= 40, 40 * np.exp(-(T - 40)), 0.0).clip(max=20) * (T >= 40)
    r = ch.check_loop(_loop("act.ail", "actuator", "actuators"), reader({"r/act.ail_cmd": (T, turn), "r/act.ail": (T, turn + y - cmd)}), lambda s: False, None, ch.DEFAULTS)
    assert "cmdLimit" in [w[0] for w in r["why"]] and r["status"] == "limit"
    valve = np.where((T > 20) & (T < 40), 1.0, 0.0)         # open because it was asked to be
    r = ch.check_loop(_loop("act.valve", "actuator", "actuators"), reader({"r/act.ail_cmd": (T, valve), "r/act.ail": (T, valve), "r/act.valve_cmd": (T, valve), "r/act.valve": (T, valve + 0.02 * (y - cmd))}), lambda s: False, None, ch.DEFAULTS)
    assert "cmdLimit" not in [w[0] for w in r["why"]]


# ------------------------------------------------------------------------------------------------ the mixer

def _mix(rows):
    rnd = np.random.default_rng(1)
    t = np.arange(0, 100, 0.05)
    ins = {a: rnd.normal(0, 1, len(t)) for a in ("roll", "pitch", "yaw", "thrust")}
    outs = {f"o{k}": (t, sum(c * ins[a] for a, c in r.items())) for k, r in enumerate(rows)}
    return ch.mixer_fit({a: (t, v) for a, v in ins.items()}, outs)


@pytest.mark.parametrize("rows,kind", [
    ([{"roll": -1, "pitch": 1, "yaw": 1, "thrust": 1}, {"roll": 1, "pitch": -1, "yaw": 1, "thrust": 1},
      {"roll": 1, "pitch": 1, "yaw": -1, "thrust": 1}, {"roll": -1, "pitch": -1, "yaw": -1, "thrust": 1}], "quad X"),
    ([{"pitch": 1, "yaw": 1, "thrust": 1}, {"pitch": -1, "yaw": 1, "thrust": 1}, {"roll": 1, "yaw": -1, "thrust": 1},
      {"roll": -1, "yaw": -1, "thrust": 1}], "quad +"),
    ([{"roll": math.cos(a), "pitch": math.sin(a), "yaw": (-1) ** k, "thrust": 1} for k, a in enumerate(np.radians(np.arange(30, 360, 60)))], "hexa"),
    ([{"roll": 1}, {"roll": -1}, {"pitch": 1, "yaw": 1}, {"pitch": 1, "yaw": -1}], "V-tail"),
    ([{"roll": 1, "pitch": 1}, {"roll": -1, "pitch": 1}], "elevon"),
    ([{"roll": 1}, {"roll": -1}, {"pitch": 1}, {"yaw": 1}], "conventional"),
])
def test_the_mixer_type_is_found_from_its_data(rows, kind):
    f = _mix(rows)
    assert f["type"] == kind
    assert all(r["r2"] > 0.999 for r in f["outputs"])


# ------------------------------------------------------------------------------------------------ the model, the path, the 6-DOF

def test_the_model_checked_physically():
    good = {"mass": 10, "inertia.Ixx": 1, "inertia.Iyy": 1.5, "inertia.Izz": 2.3, "inertia.Ixz": 0.05, "aero.CLa": 5.0, "aero.CD0": 0.03,
            "aero.Cma": -0.8, "aero.Cmq": -10, "aero.Clp": -0.4, "aero.Cnr": -0.1, "aero.Cnb": 0.07, "aero.Clb": -0.05,
            "cg.x": 0.4, "cg.x_min": 0.35, "cg.x_max": 0.45, "cg.x_np": 0.47, "aero.c": 0.3,
            "thrust.speed": [0, 20], "thrust.throttle": [0, 1], "thrust.table": [[0, 30], [0, 20]]}
    assert {r["status"] for r in ch.model_check(good)} == {"ok"}
    bad = {**good, "inertia.Izz": 3.0, "aero.Cma": 0.3, "aero.Cnb": -0.07, "cg.x": 0.5, "thrust.table": [[0, 30], [0, 40]], "aero.CLa": 0.09}
    st = {r["element"]: r["status"] for r in ch.model_check(bad)}
    assert st["inertia (Ixx + Iyy ≥ Izz …)"] == "error" and st["aero.Cma"] == "error" and st["aero.Cnb"] == "error"
    assert st["cg.x"] == "error" and st["cg.x ahead of the neutral point"] == "error" and st["static margin"] == "error"
    assert st["thrust vs speed"] == "doubt" and st["aero.CLa"] == "doubt"            # per degree?


def test_a_parameters_file_in_three_forms(tmp_path):
    (tmp_path / "a.json").write_text(json.dumps({"aero": {"CLa": 5.0}, "inertia": {"Ixx": 1.0}}))
    (tmp_path / "b.csv").write_text("aero.CLa,5.0\ninertia.Ixx,1.0\n")
    (tmp_path / "c.m").write_text("% a model\naero.CLa = 5.0;\ninertia.Ixx = 1.0;\nthrust.table = [0 10; 0 8];\n")
    for f in ("a.json", "b.csv", "c.m"):
        m = ch.model_from_file(str(tmp_path / f))
        assert m["aero.CLa"] == 5.0 and m["inertia.Ixx"] == 1.0
    assert ch.model_from_file(str(tmp_path / "c.m"))["thrust.table"] == [[0, 10], [0, 8]]
    (tmp_path / "run.csv").write_text("time,x\n0,1\n")
    (tmp_path / "run.model.m").write_text("mass = 3;")
    assert ch.find_model_file(str(tmp_path / "run.csv")).endswith("run.model.m")


def test_the_path_against_its_waypoints_and_target():
    # straight north at 20 m/s for 100 s; waypoints at 500 m and 1000 m (the second 80 m to the east), a target at 2000 m
    t = np.arange(0, 100, 0.1)
    lat = 32 + np.degrees(20 * t / 6378137.0)
    lon = np.full_like(t, 35.0)
    deg_e = np.degrees(80 / (6378137.0 * math.cos(math.radians(32))))
    wps = [{"lat": 32 + np.degrees(500 / 6378137.0), "lon": 35.0, "t0": 0, "t1": 25},
           {"lat": 32 + np.degrees(1000 / 6378137.0), "lon": 35.0 + deg_e, "t0": 25, "t1": 50}]
    r = ch.path_check([(t, lat), (t, lon)], wps, [{"lat": 32 + np.degrees(2000 / 6378137.0), "lon": 35.0}], ch.DEFAULTS)
    assert r["legs"][0]["pass"] < 1 and r["legs"][0]["status"] == "ok"
    assert r["legs"][1]["pass"] == pytest.approx(80, abs=1) and r["legs"][1]["status"] == "error"
    assert r["legs"][1]["xtrack"] == pytest.approx(80, abs=2)
    assert r["targets"][0]["miss"] == pytest.approx(2, abs=0.5)      # the closest: its last sample, 1998 m


def test_the_6dof_on_its_own():
    t = np.arange(0, 100, 0.1)
    truth = {"name": "6dof", "prefix": "6dof", "picks": {r: {"id": f"r/6dof.{r}"} for r in ("lat", "lon", "alt", "roll", "pitch", "yaw", "vn", "ve", "vd")}}
    v = 20.0
    d = {"r/6dof.lat": (t, 32 + np.degrees(v * t / 6378137.0)), "r/6dof.lon": (t, np.full_like(t, 35.0)), "r/6dof.alt": (t, 100 + 0 * t),
         "r/6dof.roll": (t, 5 * np.sin(t / 5)), "r/6dof.pitch": (t, 2 + 0 * t), "r/6dof.yaw": (t, 0 * t),
         "r/6dof.vn": (t, v + 0 * t), "r/6dof.ve": (t, 0 * t), "r/6dof.vd": (t, 0 * t), "r/6dof.alpha": (t, 3 + 0 * t),
         "r/6dof.p": (t, np.radians(np.cos(t / 5))), "r/thr": (t, 50 + 0 * t)}
    extra = ch.sixdof_extra(truth, list(d))
    assert extra == {"alpha": "r/6dof.alpha", "p": "r/6dof.p"}
    r = ch.sixdof(truth, extra, reader(d), "r/thr", ch.DEFAULTS)
    assert r["status"] == "ok" and "energy" in r["checked"] and "rate" in r["checked"]     # p in rad/s: read as such
    d["r/6dof.alpha"] = (t, np.where((t > 50) & (t < 51), 25.0, 3.0))
    d["r/6dof.alt"] = (t, np.where(t > 80, 90.0, 100.0))                                 # under the start
    d["r/6dof.lat"][1][600] += 0.01                                                        # a jump of a km
    r = ch.sixdof(truth, extra, reader(d), "r/thr", ch.DEFAULTS)
    assert r["status"] == "error" and {"alpha", "below", "jump"} <= {e["what"] for e in r["events"]}


# ------------------------------------------------------------------------------------------------ the example, end to end

@pytest.fixture(scope="module")
def e2e():
    s = Store()
    rid = s.open_file(E2E).id
    return s, rid


def test_the_example_finds_each_planted_fault_in_its_stage(e2e):
    s, rid = e2e
    r = run_chain(s, rid, None, "en")
    assert r["plan"]["stages"] == list(ch.STAGES[:-1]) and r["plan"]["modelFile"].endswith("mission_run.model.json")
    errors = {(x["stage"], x["element"]) for x in r["table"] if x["status"] == "error"}
    assert errors == {("sixdof", "6dof"), ("model", "aero.Cnb"), ("sensors", "mag.heading"), ("navigation", "ins"), ("navigation", "ekf"),
                      ("guidance", "waypoints"), ("control", "ctrl.q")}
    st = {(x["stage"], x["element"]): x for x in r["table"]}
    assert [e["what"] for e in r["stages"]["sixdof"]["elements"][0]["events"]] == ["alpha"]
    assert st[("sensors", "gps")]["status"] == "limit" and "4.1 s" in st[("sensors", "gps")]["text"]
    assert st[("actuators", "act.aileron_r")]["status"] == "limit" and "30" in st[("actuators", "act.aileron_r")]["text"]
    assert st[("mixer", "type")]["text"] == "a V-tail mixer of roll, pitch, yaw, thrust"
    assert st[("mixer", "act.aileron_l_cmd")]["status"] == "limit"                         # at its stop in the turn
    assert st[("control", "ctrl.roll")]["status"] == "ok"        # GN8: MANUAL records no attitude command (straight to the surfaces)
    # TM2 (spec ★ A6): the loops are judged only while airborne - the takeoff roll and climb on the ground are outside
    assert r["window"]["how"] == "airborne" and st[("guidance", "gdn.alt")]["status"] != "error"
    assert st[("guidance", "target")]["status"] == "ok"
    he = run_chain(s, rid, None, "he")
    assert he["table"][0]["text"] and he["stageWords"]["guidance"] == "הנחיה"


def test_one_document_runs_the_chain_once(e2e, monkeypatch):
    """A ready End-to-end report has a dozen [[chain ...]] parts: the chain is found once for the document (it took
    ~40 s in the app's preview when each part ran it again), and each part's words are the same as on their own."""
    import app.reportparts_chain as rc
    s, rid = e2e
    stages = ["strip", "method", "sixdof", "navigation", "control", "response", "mixer", "table"]
    alone = [expand_all(s, "⟦0⟧", [{"kind": "part", "part": "chain", "arg": a, "opts": [], "runs": [rid]}], "en")[0] for a in stages]
    calls = []
    real = rc.run_chain
    monkeypatch.setattr(rc, "run_chain", lambda *a, **k: calls.append(1) or real(*a, **k))
    items = [{"kind": "part", "part": "chain", "arg": a, "opts": [], "runs": [rid]} for a in stages]
    out, _ = expand_all(s, "\n\n".join("⟦%d⟧" % k for k in range(len(stages))), items, "en")
    assert len(calls) == 1
    import re
    lines = set(re.sub(r"⟦\d+⟧", "", out).splitlines())
    for a, one in zip(stages, alone):
        if a != "strip":                                 # the strip links to where each stage's section is in the document
            bare = lambda xs: {re.sub(r"^#+ ", "", x) for x in xs}                       # noqa: E731 - (a heading's level is the document's)
            assert bare(re.sub(r"⟦\d+⟧", "", one).splitlines()) <= bare(lines), a


def test_the_report_part_and_the_library(e2e):
    s, rid = e2e
    assert scan(s, [rid])["chain"] == ["mission_run.csv"]
    items = [{"kind": "part", "part": "chain", "arg": "", "opts": [], "runs": [rid]}, {"kind": "part", "part": "summary", "arg": "", "opts": [], "runs": [rid]}]
    out, extra = expand_all(s, "⟦0⟧\n\n⟦1⟧", items, "en")
    assert "### Guidance" in out and "### Every stage, every element" in out and "a V-tail mixer" in out
    assert "**Observed: 7 off, " in out and "✖" not in out.split("### Every stage, every element")[1].split("**Observed")[0]
    assert "mag.heading" in out.split("What to look at")[-1] if "What to look at" in out else True
    items = [{"kind": "part", "part": "chain", "arg": "model", "opts": [], "runs": [rid]}]
    out, _ = expand_all(s, "⟦0⟧", items, "he")
    assert "Cnβ > 0" in out and "### " not in out
    items = [{"kind": "part", "part": "chain", "arg": "nonsense", "opts": [], "runs": [rid]}]
    expand_all(s, "⟦0⟧", items, "en")
    assert items[0]["kind"] == "error" and "sixdof" in items[0]["error"]


def test_a_file_with_no_chain_says_so(tmp_path):
    p = tmp_path / "x.csv"
    p.write_text("time,a,b\n0,1,2\n1,2,3\n")
    s = Store()
    rid = s.open_file(str(p)).id
    items = [{"kind": "part", "part": "chain", "arg": "", "opts": [], "runs": [rid]}]
    out, _ = expand_all(s, "⟦0⟧", items, "en")
    assert "No stage of the guidance-navigation-control chain" in out


def test_why_words_fill_their_values():
    assert why_text("saturated", {"share": 0.25, "edge": "max", "v": 20.0, "t": None}, "en") == "at its maximum (20.0) 25.0 % of the time"
    assert why_text("wpMissed", {"k": 3, "d": 150.0, "t": 139.9, "lim": 50.0}, "he").startswith("נקודת ציון 3")


def test_the_route():
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store
    rid = store.open_file(E2E).id
    c = TestClient(app)
    r = c.post("/api/chain", json={"runId": rid, "lang": "he"})
    assert r.status_code == 200
    j = r.json()
    assert j["plan"]["truth"] == "6dof" and j["stageWords"]["mixer"] == "מיקסר" and len(j["table"]) > 20
    assert c.post("/api/chain", json={"runId": "nope"}).status_code == 404
    assert c.post("/api/chain", json={"runId": rid, "model": "/no/such.json"}).status_code == 404


# ------------------------------------------------------------------------------------------------ N16b

def test_a_ballistic_fall_lands_where_physics_says(monkeypatch):
    from svcore import ballistic as bl
    monkeypatch.setattr(bl, "GROUND", None)              # level ground, as physics' own example (the terrain: test_fall_ground.py)
    # 100 m up, 20 m/s north, level: no drag - t = sqrt(2h/g), x = v t
    s = {"t": 10.0, "lat": 32.0, "lon": 35.0, "alt": 100.0, "vn": 20.0, "ve": 0.0, "vd": 0.0}
    r = bl.fly(s, 0.0)
    tf = math.sqrt(2 * 100 / 9.80665)
    assert r["impact"]["fall"] == pytest.approx(tf, abs=0.03) and r["impact"]["distance"] == pytest.approx(20 * tf, abs=0.5)
    assert r["impact"]["speed"] == pytest.approx(math.hypot(20, 9.80665 * tf), abs=0.3) and r["alt"][-1] == pytest.approx(0)
    # drag: shorter and slower
    d = bl.fly(s, 0.0, bc=50.0)["impact"]
    assert d["distance"] < 20 * tf and d["speed"] < r["impact"]["speed"]
    # the derived signal from a recording cut in the air: it starts where the recording ends
    t = np.arange(0, 20, 0.1)
    lat = 32 + np.degrees(20 * t / 6378137.0)
    sig = [(t, lat), (t, np.full_like(t, 35.0)), (t, np.where(t < 1, 0.0, 100.0))]
    tt, alt = bl.ballistic(sig, {"out": "alt"})
    assert tt[0] == pytest.approx(19.9) and alt[0] == pytest.approx(100) and alt[-1] == pytest.approx(0)
    with pytest.raises(bl.BallisticError):
        bl.ballistic(sig, {"out": "alt", "ground": 200})
    assert bl.ends_in_air(t, np.where(t < 1, 0.0, 100.0), None)["height"] == pytest.approx(100)
    assert bl.ends_in_air(t, np.zeros_like(t), None) is None


def test_the_fall_uses_the_standard_atmosphere_and_the_tracks_own_drag():
    """owner, 2026-12-09: the fall in the standard atmosphere (as the lecture's model), and the drag estimated from the
    recording - a body's loss of energy gives its ballistic coefficient back; one that keeps its energy gives none."""
    from svcore import ballistic as bl
    assert float(bl.density(0.0)) == pytest.approx(1.225, abs=1e-3) and float(bl.density(11000.0)) == pytest.approx(0.3639, abs=1e-3)
    assert float(bl.density(20000.0)) == pytest.approx(0.0880, abs=1e-3)
    # a body thrown up and forward with bc = 300 kg/m²: its own flight as the recording
    r = bl.fly({"t": 0.0, "lat": 32.0, "lon": 35.0, "alt": 50.0, "vn": 120.0, "ve": 40.0, "vd": -90.0}, 0.0, bc=300.0, dt=0.02)
    sig = [(r["t"], r["lat"]), (r["t"], r["lon"]), (r["t"], r["alt"])]
    est = bl.estimate_bc(bl.states(sig), 0.0)                              # from the positions alone
    assert est["found"] and est["bc"] == pytest.approx(300.0, rel=0.05) and est["r2"] > 0.9
    # no drag at all, and a level flight at a constant speed (thrust holds the energy): nothing found
    v = bl.fly({"t": 0.0, "lat": 32.0, "lon": 35.0, "alt": 50.0, "vn": 120.0, "ve": 40.0, "vd": -90.0}, 0.0)
    assert not bl.estimate_bc(bl.states([(v["t"], v["lat"]), (v["t"], v["lon"]), (v["t"], v["alt"])]), 0.0)["found"]
    t = np.arange(0, 100, 0.1)
    level = [(t, 32 + np.degrees(30 * t / 6378137.0)), (t, np.full_like(t, 35.0)), (t, 100 + np.sin(t / 5))]
    assert not bl.estimate_bc(bl.states(level), 0.0)["found"]


def test_the_drag_endpoint():
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store
    rid = store.open_file(E2E).id
    c = TestClient(app)
    ids = [f"{rid}/6dof.{k}" for k in ("lat", "lon", "alt")]
    j = c.post("/api/objects/drag", json={"sources": ids}).json()
    assert set(j) == {"found", "bc", "r2", "n"} and j["n"] > 20
    assert c.post("/api/objects/drag", json={"sources": ids[:2]}).status_code == 400


def test_the_mass_properties_over_time():
    t = np.arange(0, 50, 0.1)
    truth = {"name": "6dof", "prefix": "6dof", "picks": {r: {"id": f"r/6dof.{r}"} for r in ("lat", "lon", "alt")}}
    d = {"r/6dof.lat": (t, 32 + 0 * t), "r/6dof.lon": (t, 35 + 0 * t), "r/6dof.alt": (t, 0 * t),
         "r/6dof.thrust": (t, np.where((t > 10) & (t < 12), -5.0, 20.0)), "r/6dof.Ixx": (t, 1 + 0 * t), "r/6dof.Iyy": (t, 1.5 + 0 * t),
         "r/6dof.Izz": (t, np.where(t > 40, 3.0, 2.3)), "r/6dof.cg_x": (t, 0.40 + 0.002 * t)}
    extra = ch.sixdof_extra(truth, list(d))
    assert set(extra) == {"thrust", "Ixx", "Iyy", "Izz", "cg_x"}
    r = ch.sixdof(truth, extra, reader(d), None, ch.DEFAULTS, {"cg.x_min": 0.38, "cg.x_max": 0.46})
    got = {e["what"]: e for e in r["events"]}
    assert got["thrust"]["t0"] == pytest.approx(10.1) and got["inertia"]["t0"] == pytest.approx(40.1)
    assert got["cg"]["t0"] == pytest.approx(30.1, abs=0.15)                       # 0.40 + 0.002 t passes 0.46 at 30 s


def test_the_example_ends_in_the_air_and_is_continued_to_the_ground(e2e):
    s, rid = e2e
    r = run_chain(s, rid, None, "en")
    end = next(e for e in r["stages"]["sixdof"]["elements"] if e["element"] == "end of the recording")
    assert end["status"] == "none" and end["numbers"]["bc"] > 0 and 1 < end["numbers"]["fall"] < 6
    assert len(end["ids"]) == 6 and "reaches the ground" in end["text"]


def test_where_it_would_land_from_every_moment():
    from svcore import ballistic as bl
    # level at 100 m, 20 m/s north: from every moment the same fall - 4.52 s, 90.3 m ahead; on the ground: 0
    t = np.arange(0, 30, 0.1)
    lat = 32 + np.degrees(20 * t / 6378137.0)
    alt = np.where(t < 20, 100.0, 0.0)
    sig = [(t, lat), (t, np.full_like(t, 35.0)), (t, alt), (t, np.full_like(t, 20.0)), (t, 0 * t), (t, 0 * t)]
    tf = math.sqrt(2 * 100 / 9.80665)
    _, fall = bl.ballistic(sig, {"out": "impact_fall", "ground": 0})
    _, dist = bl.ballistic(sig, {"out": "impact_dist", "ground": 0})
    _, ilat = bl.ballistic(sig, {"out": "impact_lat", "ground": 0})
    assert fall[50] == pytest.approx(tf, abs=0.06) and dist[50] == pytest.approx(20 * tf, abs=1.2) and fall[250] == 0
    assert np.radians(ilat[50] - lat[50]) * 6378137.0 == pytest.approx(20 * tf, abs=1.2)
    # the same answer as one fall from that moment
    one = bl.fly({"t": 5.0, "lat": lat[50], "lon": 35.0, "alt": 100.0, "vn": 20.0, "ve": 0.0, "vd": 0.0}, 0.0)["impact"]
    assert one["fall"] == pytest.approx(fall[50], abs=0.06)
    # with no velocity recorded it is the position's own rate
    _, d3 = bl.ballistic(sig[:3], {"out": "impact_dist", "ground": 0})
    assert d3[50] == pytest.approx(dist[50], rel=0.02)


def test_a_chain_is_offered_only_with_its_evidence():
    """FI 6: the pump's bench run (loops and an output, nothing of a vehicle) is no chain; a vehicle's control loops alone are
    one with parts missing (owner, 2026-12-25); the end-to-end example and an ArduPilot log (its altitude loop is guidance) are."""
    from app.reportparts_chain import chain_files
    from app.store import Store
    ex = os.path.join(os.path.dirname(__file__), "..", "..", "examples")
    st = Store()
    got = {}
    for f in ("bench/pump_run_07.parquet", "investigate/heavy_payload.csv", "gnc_end_to_end/mission_run.csv", "copter_flight.bin"):
        rid = st.open_file(os.path.join(ex, f)).id
        got[f] = bool(chain_files(st, [rid]))
    assert got == {"bench/pump_run_07.parquet": False, "investigate/heavy_payload.csv": True,
                   "gnc_end_to_end/mission_run.csv": True, "copter_flight.bin": True}


def test_an_actuator_at_rest_before_take_off_is_not_saturated():
    """OR-S4b: motors at their minimum while disarmed (before take-off, after landing) are at rest - not "at its
    minimum 9.9 % of the time"; a stop held in flight still counts, and so does one the recording ends at."""
    from svcore.chain import saturation
    t = np.linspace(0, 100, 10001)
    fly = np.where(t < 10, 1000, 1500 + 300 * np.sin(t))
    fly = np.where(t > 95, 1000, fly)
    s = saturation(t, fly)
    assert s["share"] == 0 and abs(s["idle"] - 15) < 0.05
    held = fly.copy()
    held[(t > 40) & (t < 45)] = 1000                           # 5 s at the stop in flight, of 85 s flown
    s = saturation(t, held)
    assert s["edge"] == "min" and abs(s["share"] - 5 / 85) < 0.01
    clipped = np.clip(1500 + 600 * np.sin(t / 3), 1000, 2000)   # starts mid-way: nothing at rest
    s = saturation(t, clipped)
    assert "idle" not in s and s["share"] > 0.15
