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
