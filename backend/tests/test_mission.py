"""IN1 / IN4: the Mission stage of the chain and the model against reality, on the bridge inspection example
(examples/bridge_inspection: a simulation, twelve Monte-Carlo runs, the field test, one site.json) and on a multirotor's
angles - its heading is not its course."""
import glob
import os

import numpy as np
import pytest

from app.reportparts import expand_all, scan
from app.reportparts_chain import _change, run_chain
from app.store import Store
from svcore import chain as ch

HERE = os.path.dirname(os.path.abspath(__file__))
BRIDGE = os.path.join(HERE, "..", "..", "examples", "bridge_inspection")


@pytest.fixture(scope="module")
def bridge():
    s = Store()
    return s, s.open_file(os.path.join(BRIDGE, "sim_run.csv")).id, s.open_file(os.path.join(BRIDGE, "field_test.csv")).id


def _part(arg, runs, opts=()):
    return {"kind": "part", "part": "chain", "arg": arg, "opts": list(opts), "runs": list(runs)}


def _mission(r):
    return {e["kind"]: e for e in r["stages"]["mission"]["elements"]}


def test_the_field_test_missed_points_it_believes_it_inspected(bridge):
    s, sim, field = bridge
    r = run_chain(s, field, None, "en")
    assert r["plan"]["stages"][-1] == "mission" and r["site"]["file"].endswith("site.json") and not r["site"]["error"]
    assert [p["kind"] for p in r["site"]["places"]].count("area") == 5 and all("top" in p for p in r["site"]["places"] if p["kind"] == "area")
    m = _mission(r)
    cov, clr, bel = m["coverage"], m["clearance"], m["belief"]
    assert cov["status"] == "error" and 70 <= cov["numbers"]["coverage"] < 90 and cov["numbers"]["photos"] and cov["numbers"]["byTruth"]
    missed = [q for q in cov["numbers"]["points"] if not q["seen"]]
    assert missed and all(q["why"] in ("far", "aim", "side", "hidden", "noPhoto") for q in missed)
    assert clr["status"] == "limit" and 0.6 <= clr["numbers"]["d"] < 3 and clr["numbers"]["near"]["dur"] > 0     # near a body, no collision
    assert bel["status"] == "error" and bel["numbers"]["believed"] >= 94 and set(bel["numbers"]["wrong"]) <= {q["name"] for q in missed}
    assert "believes it inspected" in bel["text"] and "points inspected" in cov["text"]
    rows = {(x["stage"], x["element"]) for x in r["table"] if x["status"] == "error"}
    assert ("mission", "coverage") in rows and ("mission", "ins") in rows
    assert "_mission" not in r and "משימה" == run_chain(s, field, None, "he")["stageWords"]["mission"]


def test_the_simulation_said_the_mission_would_succeed(bridge):
    s, sim, field = bridge
    m = _mission(run_chain(s, sim, None, "en", series=True))
    assert m["coverage"]["status"] == "ok" and m["clearance"]["status"] == "ok" and m["belief"]["status"] == "ok"
    r = run_chain(s, sim, None, "en", series=True)
    t, y = r["_mission"]["tCoverage"], r["_mission"]["yCoverage"]
    assert len(t) == len(y) and y[0] == 0 and y[-1] == pytest.approx(m["coverage"]["numbers"]["coverage"]) and np.all(np.diff(y) >= 0)


def test_the_report_parts_mission_runs_and_fidelity(bridge):
    s, sim, field = bridge
    assert scan(s, None)["site"] is True
    items = [_part("mission", [sim, field]), _part("fidelity", [sim, field])]
    md, _ = expand_all(s, "⟦0⟧\n\n⟦1⟧", items, "en")
    assert "The mission over 2 recordings" in md and "95 % interval" in md and "The path around the structure" in str(items)
    geo = next(i["plots"][0]["geo"] for i in items if i["kind"] == "plots" and i["plots"][0]["mode"] == "geo")
    assert sum(1 for p in geo["places"] if p["kind"] == "area") == 5 and geo["minSpan"] == 40
    assert "is taken as the model" in md and "What to check in the model" in md
    assert "mag.heading" in md and "the mission did worse than the simulation said" in md
    he = expand_all(s, "⟦0⟧", [_part("fidelity", [sim, field])], "he")[0]
    assert "מה לבדוק במודל" in he


def test_many_runs_are_a_row_each_and_a_probability_with_its_interval():
    s = Store()
    rids = [s.open_file(f).id for f in sorted(glob.glob(os.path.join(BRIDGE, "montecarlo", "*.csv")))]
    md = expand_all(s, "⟦0⟧", [_part("mission", rids, ["table"])], "en")[0]
    assert "The mission over 12 recordings" in md and md.count("mc_") == 12 and "Judged against" not in md
    assert "of 12 recordings" in md and "Wilson" in md


def test_a_vehicle_that_flies_sideways_keeps_its_angles_in_degrees():
    t = np.linspace(0, 60, 601)
    data = {"roll": (t, 5 * np.sin(t)), "pitch": (t, 3 * np.cos(t)), "yaw": (t, np.full(601, 90.0)),     # looking east,
            "vn": (t, np.full(601, 4.0)), "ve": (t, np.zeros(601))}                                         # flying north
    assert ch._att_rad(data) is False
    rad = {**data, "roll": (t, 0.1 * np.sin(t)), "pitch": (t, 0.05 * np.cos(t)), "yaw": (t, np.full(601, 0.0))}
    assert ch._att_rad(rad) is True                      # nothing past a radian's range, flying where it looks


def test_how_far_reality_is_from_the_model_is_said_in_a_readable_way():
    assert _change(2.0, 2.5) == "+25 %" and _change(0.0007, 0.014) == "×20" and _change(8.0, 2.0) == "÷4" and _change(0.0, 0.2) == "+0.2"


def test_the_structure_in_3d_in_the_report_its_model_and_its_bodies(bridge):
    """IN9: the mission's section ends with the path in 3D - the site's 3D model (else its bodies) as solids"""
    from app import scene3d
    s, sim, field = bridge
    r = run_chain(s, field, None, "en")
    pl = r["site"]["places"]
    model = next(q for q in pl if q.get("model"))
    assert os.path.isfile(model["model"]["file"]) and all(q.get("hidden") for q in pl if q["kind"] == "area")   # the app shows the model
    items = [_part("mission", [field])]
    expand_all(s, "⟦0⟧", items, "en")
    three = next(i["plots"][0] for i in items if i["kind"] == "plots" and i["plots"][0]["mode"] == "3d")
    kinds = [(q["kind"], bool(q.get("model"))) for q in three["geo"]["places"]]
    assert ("point", True) in kinds and ("area", False) not in kinds and three["geo"]["objects"][0]["kind"] == "drone"
    flat = next(i["plots"][0] for i in items if i["kind"] == "plots" and i["plots"][0]["mode"] == "geo")
    assert sum(1 for q in flat["geo"]["places"] if q["kind"] == "area" and not q.get("hidden")) == 5 and not any(q.get("model") for q in flat["geo"]["places"])
    e, n, g = np.array([0.0, 10.0, 10.0, 0.0]), np.array([0.0, 0.0, 4.0, 4.0]), np.zeros(4)
    box = scene3d._solid({"kind": "area", "top": 6.0, "alt": 2.0}, e, n, g)
    assert box.shape == (16, 3, 3) and box[:, :, 2].min() == 2.0 and box[:, :, 2].max() == 6.0
    mesh = scene3d._solid({**model, "alt": 10.0}, np.array([5.0]), np.array([7.0]), np.array([10.0]))
    assert mesh.shape[0] > 1000 and mesh[:, :, 2].min() == pytest.approx(10.0, abs=0.5) and abs(mesh[:, :, 0].mean() - 5.0) < 5
    assert scene3d._solid({"kind": "point", "model": {"file": "/no/such.obj"}}, e[:1], n[:1], g[:1]) is None       # drawn as a point
    assert scene3d._solid({"kind": "area"}, e, n, g) is None
