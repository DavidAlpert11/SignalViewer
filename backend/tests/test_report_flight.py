"""RG5 / RG6: the ready report *Flight end to end* on a recording joined from several files - what it is under the
title, and its trajectory in 3D with every object and the state changes."""
import pytest

from app.reportparts import expand_all, scan
from app.store import Store
from tests.test_recgroup import split_gnc


def _joined(tmp_path):
    st = Store()
    ids = [st.open_file(p).id for p in split_gnc(str(tmp_path))]
    st.set_groups([{"id": "g", "name": "mission", "members": ids}])
    return st


def test_the_scan_says_the_files_and_the_span(tmp_path):
    st = _joined(tmp_path)
    f = scan(st)["files"][0]
    assert f["members"] == ["mission_6dof.csv", "mission_sensors.csv", "mission_nav.csv", "mission_guidance.csv", "mission_control.csv"]
    assert f["span"][1] - f["span"][0] > 100


def test_the_trajectory_in_3d_has_every_object_and_the_states(tmp_path):
    """RG6: the truth, the navigation and the GPS in one scene (a live page; a picture in PDF / Word), the GPS as
    points, each object with its attitude where it has one; a dot where the mode changed, on the truth's track"""
    from app import scene3d
    st = _joined(tmp_path)
    items = [{"kind": "part", "part": "trajectory", "arg": "", "opts": ["3d"], "runs": ["g"]}]
    expand_all(st, "⟦0⟧", items, "en")                                 # the parts' plots are added to the items
    plots = [sp for it in items if it.get("kind") == "plots" for sp in it["plots"]]
    assert [sp["mode"] for sp in plots] == ["3d"]                    # no flat map beside it
    geo = plots[0]["geo"]
    objs = {o["cls"]: o for o in geo["objects"]}
    assert [o["cls"] for o in geo["objects"]] == ["truth", "receiver", "navigation", "navigation"]     # ins and ekf
    assert len({o["color"] for o in geo["objects"]}) == 4 and objs["receiver"]["track"] == "points"
    assert objs["truth"]["roll"].endswith("6dof.att.roll") and "roll" not in objs["receiver"]
    names = objs["truth"]["states"]                                  # WA-9: on the track itself, not a place over it
    assert names[:2] == [[0.0, "TAKEOFF"], [pytest.approx(20.0), "CLIMB"]]
    # REP: the aims the run was judged by are in it, the missed one said; and it opens at the heaviest departure
    aims = [q["name"] for q in geo["places"]]
    assert "1 · Waypoint 3 - missed by 150 m" in aims and [q["num"] for q in geo["places"] if q.get("num")][:1] == [1] and "Waypoint 1" in aims and "Target" in aims and geo["cursor"] == pytest.approx(139.9, abs=0.2)
    assert plots[0]["caption"].startswith("The whole run, the vehicle at the first departure: waypoint 3 missed, at 139.9 s")
    assert plots[0]["scene"]["primary"] == objs["truth"]["name"] and plots[0]["scene"]["secondary"] == geo["objects"][2]["name"]     # the navigation, not the GPS
    sd = scene3d.scene_data(st, plots[0])                            # the scene reads them (the page and the picture)
    assert len(sd["objects"]) == 4 and [e["text"] for e in sd["objects"][0]["events"]] == [x[1] for x in names]
    rel = sd["relief"]
    assert not rel["craft"] and rel["curtain"] is False and len(rel["drops"]) > 8 and all(a[2] > b[2] and a[:2] == b[:2] for a, b in rel["drops"]) and rel["side"][1] <= 0
    assert scene3d.render(sd, "png", size=(4.0, 3.0))[:4] == b"\x89PNG"
    flat = [{"kind": "part", "part": "trajectory", "arg": "", "opts": [], "runs": ["g"]}]
    expand_all(st, "⟦0⟧", flat, "en")
    assert [sp["mode"] for it in flat if it.get("kind") == "plots" for sp in it["plots"]] == ["3d"]     # WA-9: no flat map in a report


def test_body_rates_and_the_sensors_unit():
    """RG7: what an ideal gyro reads from the Euler angles - a coordinated turn banked 30° at 10°/s of heading gives
    q = ψ'·sin φ, r = ψ'·cos φ; the reference is put in the sensor's unit (its name, else its size)"""
    import numpy as np
    from app.reportparts_vectors import body_rates, in_unit_of
    t = np.linspace(0, 20, 2001)
    yaw = np.radians(10.0) * t
    pqr = body_rates(t, np.full_like(t, np.radians(30)), np.zeros_like(t), (yaw + np.pi) % (2 * np.pi) - np.pi)   # wrapped
    assert np.allclose(pqr[100:-100], [0.0, np.radians(10) * 0.5, np.radians(10) * np.cos(np.radians(30))], atol=1e-6)
    gyro_deg = np.degrees(pqr[:, 2]) + 0.01
    assert in_unit_of(gyro_deg, pqr[:, 2], (180 / np.pi, 1.0), "") == 180 / np.pi
    assert in_unit_of(pqr[:, 2], pqr[:, 2], (180 / np.pi, 1.0), "") == 1.0
    assert in_unit_of(gyro_deg, pqr[:, 2], (180 / np.pi, 1.0), "rad/s") == 1.0


def test_the_sensors_three_in_a_row_and_the_navigation_three_by_two(tmp_path):
    """RG7: [[chain sensors]] draws each vector sensor three plots in a row against the navigation, the single sensors
    in one row; [[chain navigation]] each solution's position, velocity and attitude 3 x 2 - the value with the 6-DOF's,
    the error with its bound (the chain's thresholds); `| table` draws none"""
    st = _joined(tmp_path)
    items = [{"kind": "part", "part": "chain", "arg": a, "opts": [], "runs": ["g"]} for a in ("sensors", "navigation")]
    md = expand_all(st, "## S\n\n⟦0⟧\n\n## N\n\n⟦1⟧", items, "en")[0]
    grids = [it for it in items if it.get("kind") == "plots" and (it.get("grid") or {}).get("cols", 1) > 1]
    rows = [[sp["title"] for sp in g["plots"]] for g in grids if g["grid"]["cols"] == 3]
    assert [len(r) for r in rows] == [3, 3, 3, 3]
    assert rows[0][0] == "imu.acc_x: against the specific force of ins" and rows[1][2] == "imu.gyro_z: against the body rate of ins"
    assert rows[2][1] == "gps east: against ins" and rows[3][0] == "baro.alt: against the height of ins"
    nav = [g for g in grids if g["grid"]["cols"] == 2]
    assert len(nav) == 6 and all(len(g["plots"]) == 6 for g in nav)              # ins and ekf: position, velocity, attitude
    err = nav[0]["plots"][1]
    assert err["title"] == "ins north: error against 6dof" and [s["label"] for s in err["signals"]] == ["error"]      # no bound of a person's own: none is drawn
    assert "### The sensors against the navigation (ins)" in md and "### ins against 6dof: position, velocity, attitude" in md
    bare = [{"kind": "part", "part": "chain", "arg": "navigation", "opts": ["table"], "runs": ["g"]}]
    expand_all(st, "⟦0⟧", bare, "en")
    assert not any(it.get("grid") for it in bare)


def _flights(*stems):
    import glob
    import os
    st = Store()
    ex = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "gnc_split")
    for stem in stems:
        ids = [st.open_file(p).id for p in sorted(glob.glob(os.path.join(ex, stem + "_*.csv")))]
        st.set_groups([{"id": g, "name": g, "members": st.groups[g]["members"]} for g in st.groups] + [{"id": stem, "name": stem, "members": ids}])
    return st


def test_several_flights_each_its_own_section_then_the_comparison():
    """RG8: the flights chosen (the baseline first), each a ## with its stages as ### (`| of NAME`), then the comparison
    of the scenarios; one flight chosen of several is the one-flight layout limited to it"""
    from app import autoreport
    scan = {"files": [{"id": n, "name": n} for n in ("faults", "gusty", "nominal")], "pairs": [], "objects": [], "reference": None,
            "base": "nominal", "states": [{"name": "mode", "file": "nominal"}], "tracks": 3, "chain": ["faults", "gusty", "nominal"]}
    text = autoreport.ready_text("chain", scan, "en", {"flights": ["gusty", "nominal"]}, for_file=True)
    assert text.startswith("# Flight end to end - 2 flights: nominal, gusty\n")
    order = ["## nominal", "[[chain strip | of nominal]]", "### The trajectory · nominal", "[[trajectory | 3d, of nominal]]",
             "### Sensors · nominal", "[[chain sensors | of nominal]]", "## gusty", "## Comparison of the scenarios",
             "[[chain scenarios | of nominal, of gusty]]", "[[trajectory | map, of nominal, of gusty]]",
             "[[differences | base nominal, of nominal, of gusty]]", "[[chain fidelity | of nominal, of gusty]]"]
    assert [text.index(x) for x in order] == sorted(text.index(x) for x in order) and "faults" not in text
    one = autoreport.ready_text("chain", scan, "en", {"flights": ["gusty"]}, for_file=True)
    assert one.startswith("# Flight end to end - gusty\n") and "[[chain sensors | of gusty]]" in one and "## gusty" not in one
    assert "[[trajectory | 3d, of gusty]]" in one and "### The track\n" in one
    every = autoreport.ready_text("chain", scan, "en", {}, for_file=True)
    assert "# Flight end to end - 3 flights: nominal, faults, gusty" in every and "fidelity" not in every


def test_of_a_flight_and_the_scenarios_compared():
    """RG8: `| of NAME` limits any part to that recording (a name not open: said in place); [[chain scenarios]] -
    what differs in the parameters files (aero.Cnb: the faulty flight's sign), each stage per flight, what changed most"""
    st = _flights("nominal", "faults")
    items = [{"kind": "part", "part": "chain", "arg": "scenarios", "opts": ["of nominal", "of faults"], "runs": list(st.runs)},
             {"kind": "part", "part": "states", "arg": "", "opts": ["of faults"], "runs": list(st.runs)},
             {"kind": "part", "part": "states", "arg": "", "opts": ["of nowhere"], "runs": list(st.runs)}]
    md = expand_all(st, "## C\n\n⟦0⟧\n\n⟦1⟧\n\n⟦2⟧", items, "en")[0]
    cond = md[md.index("### What differs in the conditions"):md.index("### The results side by side")]
    assert "| Parameter | nominal | faults |" in cond and "| aero.Cnb | 0.075 | -0.075 |" in cond
    res = md[md.index("### The results side by side"):md.index("### What changed most")]
    assert "| Sensors |" in res and res.count("\n|---") == 1                 # one table
    most = md[md.index("### What changed most"):]
    assert "| Sensors | gps | longest gap (s) | 0 | 4.20 |" in most
    assert "faults" in md.split("### What changed most")[1] and items[2]["kind"] == "error" and "nowhere" in items[2]["error"]
