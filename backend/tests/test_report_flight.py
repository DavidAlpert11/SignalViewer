"""RG5 / RG6: the ready report *Flight end to end* on a recording joined from several files - what it is under the
title, and its trajectory in 3D with every object and the state changes."""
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
    names = [q["name"] for q in geo["places"]]
    assert names[:2] == ["TAKEOFF · 0 s", "CLIMB · 20.0 s"] and all(q["kind"] == "point" and "alt" in q for q in geo["places"])
    assert "where mode changed (%d)" % len(names) in plots[0]["caption"]
    sd = scene3d.scene_data(st, plots[0])                            # the scene reads them (the page and the picture)
    assert len(sd["objects"]) == 4 and len(sd["places"]) == len(names)
    assert scene3d.render(sd, "png", size=(4.0, 3.0))[:4] == b"\x89PNG"
    flat = [{"kind": "part", "part": "trajectory", "arg": "", "opts": [], "runs": ["g"]}]
    expand_all(st, "⟦0⟧", flat, "en")
    assert [sp["mode"] for it in flat if it.get("kind") == "plots" for sp in it["plots"]] == ["geo"]     # as before without 3d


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
    assert err["title"] == "ins north: error against 6dof" and [s["label"] for s in err["signals"]] == ["error", "+10 m", "−10 m"]
    assert "### The sensors against the navigation (ins)" in md and "### ins against 6dof: position, velocity, attitude" in md
    bare = [{"kind": "part", "part": "chain", "arg": "navigation", "opts": ["table"], "runs": ["g"]}]
    expand_all(st, "⟦0⟧", bare, "en")
    assert not any(it.get("grid") for it in bare)
