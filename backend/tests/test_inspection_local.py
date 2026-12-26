"""INS-L: a mission in local metres - judged as the same one in latitude / longitude, never "0 collisions" of what nobody
checked, and a camera that was only assumed is never said as measured."""
import json
import os

import numpy as np
import pytest

from app.reportparts import expand_all
from app.reportparts_chain import run_chain
from app.store import Store
import inspection_boxes as box
from svcore.example_data import make_inspection_local as ex
from svcore.objects import as_lla, detect, find_objects, with_site

EXAMPLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "examples", "inspection_local")


def _write(folder, name, head, rows, site=True):
    folder.mkdir(exist_ok=True)
    p = folder / name
    p.write_text(head + "\n" + "\n".join(",".join("%.9f" % v for v in r) for r in rows) + "\n", encoding="utf-8")
    if site:
        (folder / "site.json").write_text(json.dumps(box.site() if site is True else site), encoding="utf-8")
    return str(p)


def _open(*paths):
    s = Store()
    return s, [s.open_file(p).id for p in paths]


def _mission(s, rid, lang="en"):
    return {e["kind"]: e for e in run_chain(s, rid, None, lang)["stages"]["mission"]["elements"]}


def _part(s, rids, lang="en"):
    return expand_all(s, "⟦0⟧", [{"kind": "part", "part": "chain", "arg": "mission", "opts": ["table"], "runs": rids}], lang)[0]


ROWS = box.run(*box.RUNS["run2"])[::20]
NO_ORIGIN = {"structures": [{"name": "A", "points": [[32, 35], [32, 35.001], [32.001, 35]], "top": 10}], "points": []}
HEAD = "time,truth.enu.x,truth.enu.y,truth.enu.z,nav.enu.x,nav.enu.y,nav.enu.z"


SITE = {"at": [32.0, 35.0, 10.0], "via": "site.json", "above": True}


def _names(*names, site=SITE):
    d = with_site(detect([(f"r/{n}", n) for n in names], "r", "a.csv"), site)
    return {c["name"]: (c["cls"], c.get("aim")) for c in d["candidates"]}


def _xyz(p):
    return [p + a for a in "xyz"]


def test_a_plain_xyz_is_a_position_only_where_a_site_file_gives_the_origin():
    names = [*_xyz("truth_"), *_xyz("ins2."), *_xyz("target_"), *_xyz("uav.sim."), *_xyz("veh.pos.")]
    assert _names(*names) == {"truth": ("truth", None), "ins2": ("navigation", None), "target": ("other", "target"), "uav.sim": ("truth", None), "veh": ("other", None)}
    assert _names(*names, site=None) == {}
    d = detect([(f"r/{n}", n) for n in names], "r", "a.csv")
    assert len(d["bare"]) == 5 and not d["candidates"]                                     # the object dialog offers them, to be placed by hand


def test_another_quantity_or_an_unknown_word_is_never_a_position():
    for p in ("vel_true_", "nav_err_", "ekf_sigma_", "truth.vel.", "nav.acc.", "sim_gyro_", "force_", "imu_", "err_", "tank_", "acc_cmd_", "truth_axis_", ""):
        assert _names(*_xyz(p)) == {}, p
    assert _names("truth_x", "truth_y") == {}


def test_a_written_frame_or_a_latitude_wins_over_the_plain_xyz():
    got = with_site(detect([(f"r/{n}", n) for n in [*_xyz("truth_"), "truth_lat", "truth_lon", "truth_alt", *_xyz("nav_"), *_xyz("nav.ned.")]], "r", "a.csv"), SITE)
    by = {c["name"]: c for c in got["candidates"]}
    assert by["truth"]["pos"] == "lla" and by["nav"]["pos"] == "ned" and "frameGuess" not in by["nav"]


@pytest.mark.parametrize("z, site, frame, by", [
    ((-3, 3), {}, "enu", "site"), ((2, 9), {}, "enu", "site"),          # nothing written: as the site's own metres
    ((-9, -2), {}, "ned", "values"),                                     # the site stands above its origin, the path under it: z is down
    ((-9, -2), {"above": False}, "enu", "site"),                         # an origin on the deck: under it is under it
    ((2, 9), {"frame": "ned"}, "ned", "site"), ((-9, -2), {"frame": "enu"}, "enu", "site"),
    ((6.37e6, 6.38e6), {"frame": "enu"}, "ecef", "values")])
def test_the_frame_is_the_site_files_unless_the_values_say_otherwise(tmp_path, z, site, frame, by):
    doc = {k: v for k, v in site.items() if k == "frame"}
    up = 5 if site.get("above", True) else -5
    (tmp_path / "site.json").write_text(json.dumps({"origin": [32, 35, 10], "points": [{"east": 0, "north": 0, "up": up}], "sensor": {}, **doc}), encoding="utf-8")
    t = np.arange(50.0)
    c, = find_objects([(f"r/{n}", n) for n in _xyz("truth_")], "r", "a.csv", lambda i: (t, np.linspace(*z, 50) if i.endswith("z") else t), str(tmp_path / "a.csv"))["candidates"]
    assert (c["pos"], c["frameBy"]) == (frame, by) and ("origin" in c) == (frame != "ecef")


def test_a_frame_or_a_vehicle_nobody_knows_is_said(tmp_path):
    from svcore.site import SiteError, clean
    for bad in ({"frame": "xyz"}, {"vehicle": "submarine"}):
        with pytest.raises(SiteError, match=next(iter(bad))):
            clean({**box.site(), **bad})


@pytest.mark.parametrize("frame", ["enu", "ned"])
def test_any_columns_beside_a_site_file_are_judged_as_the_example_is(tmp_path, frame):
    """other names, another order, columns of its own - the same flight, the same verdict"""
    v = ex.fly(*ex.RUNS["flight_3"])[::4]
    site = {**ex.site(), "frame": frame}
    del site["vehicle"]
    (tmp_path / "s").mkdir()
    ex.write_bridge_obj(str(tmp_path / "s" / "bridge.obj"))
    xyz = lambda a: a if frame == "enu" else np.c_[a[:, 1], a[:, 0], -a[:, 2]]      # noqa: E731
    mine = _write(tmp_path / "s", "my run.csv", "t,battery,ins_z,ins_y,ins_x,note_x,reference_y,groundtruth_x,groundtruth_y,groundtruth_z,rpm",
                  np.c_[v[:, 0], v[:, 0] * 0 + 12, xyz(v[:, 4:7])[:, ::-1], v[:, 0], v[:, 0], xyz(v[:, 1:4]), v[:, 0]], site=site)
    s, rids = _open(mine, os.path.join(EXAMPLE, "flight_3.csv"))
    a, b = (_mission(s, r) for r in rids)
    assert a["clearance"]["status"] == b["clearance"]["status"] == "error" and a["clearance"]["numbers"]["body"] == "Bridge"
    assert a["coverage"]["numbers"]["track"] == "groundtruth" and a["coverage"]["numbers"]["seen"] == b["coverage"]["numbers"]["seen"]
    assert a["clearance"]["numbers"]["believed"] == pytest.approx(b["clearance"]["numbers"]["believed"], abs=0.1)
    assert "≤ 16 / 16" in _part(s, rids)


def test_the_same_flight_in_metres_and_in_degrees_is_judged_the_same(tmp_path):
    t, tr, nv = ROWS[:, 0], ROWS[:, 2:5], ROWS[:, 5:8]
    a = _write(tmp_path / "enu", "a.csv", HEAD, np.c_[t, tr, nv])
    ned = _write(tmp_path / "ned", "a.csv", HEAD.replace("enu.x", "ned.x").replace("enu.y", "ned.y").replace("enu.z", "ned.z"),
                 np.c_[t, tr[:, 1], tr[:, 0], -tr[:, 2], nv[:, 1], nv[:, 0], -nv[:, 2]])
    cols = []
    for v in (tr, nv):
        c = {"pos": "enu", "picks": {"p" + k: {"id": k} for k in "xyz"}}
        q, read = as_lla(c, lambda i, v=v: (t, v[:, "xyz".index(i)]), box.ORIGIN)
        cols += [read(q["picks"][k]["id"])[1] for k in ("lat", "lon", "alt")]
    b = _write(tmp_path / "lla", "a.csv", "time,truth.lat,truth.lon,truth.alt,nav.lat,nav.lon,nav.alt", np.c_[t, np.array(cols).T])
    s, rids = _open(a, ned, b)
    m = [_mission(s, r) for r in rids]
    for x in m[:2]:
        assert x["coverage"]["numbers"]["coverage"] == m[2]["coverage"]["numbers"]["coverage"]
        assert x["clearance"]["numbers"]["d"] == pytest.approx(m[2]["clearance"]["numbers"]["d"], abs=0.02) and x["clearance"]["numbers"]["body"] == m[2]["clearance"]["numbers"]["body"]


def test_nothing_checked_is_never_zero_collisions(tmp_path):
    # tracks in metres, and a site file that does not say where they start: no recording can be judged
    paths = [_write(tmp_path / "s", f"r{k}.csv", HEAD, np.c_[ROWS[:, 0], ROWS[:, 2:8]], site=False) for k in range(3)]
    (tmp_path / "s" / "site.json").write_text(json.dumps(NO_ORIGIN), encoding="utf-8")
    s, rids = _open(*paths)
    en, he = _part(s, rids), _part(s, rids, "he")
    assert "A collision in" not in en and "95 % interval" not in en
    assert "not checked in any of the 3 recordings" in en and "לא נבדק באף אחת מ-3" in he and "התנגשות ב-" not in he


def test_a_mix_counts_only_what_was_checked(tmp_path):
    good = [_write(tmp_path / "s", f"a{k}.csv", HEAD, np.c_[ROWS[:, 0], ROWS[:, 2:8]]) for k in range(2)]
    t = np.arange(0, 20, 0.1)
    s, rids = _open(*good, _write(tmp_path / "s", "b.csv", "time,gdn.alt_cmd,gdn.alt,ctrl.roll_cmd,ctrl.roll", np.c_[t, 100 + t, 100 + t, np.sin(t), np.sin(t)]))
    md = _part(s, rids)
    assert "A collision in 0 of 2 recordings" in md and "1 of 3 recordings were not checked" in md and "nearer than the distance to keep in 2" in md


def test_with_no_origin_it_says_what_to_add(tmp_path):
    p = _write(tmp_path / "s", "a.csv", HEAD, np.c_[ROWS[:, 0], ROWS[:, 2:8]], site=False)
    (tmp_path / "s" / "site.json").write_text(json.dumps(NO_ORIGIN), encoding="utf-8")
    s, (rid,) = _open(p)
    assert "origin" in _mission(s, rid)["coverage"]["text"]


def test_with_plain_columns_and_no_origin_it_says_what_to_add(tmp_path):
    p = _write(tmp_path / "s", "a.csv", "t,truth_x,truth_y,truth_z", ROWS[:, [0, 2, 3, 4]], site=NO_ORIGIN)
    s, (rid,) = _open(p)
    text = _mission(s, rid)["coverage"]["text"]
    assert "truth" in text and "origin" in text


def test_a_structure_and_a_path_in_metres_stay_together_far_from_the_origin():
    from svcore.site import _lla
    for east, north in ((500.0, 0.0), (0.0, 500.0), (-400.0, 300.0)):
        t = np.zeros(1)
        q, read = as_lla({"pos": "enu", "picks": {"p" + k: {"id": k} for k in "xyz"}}, lambda i: (t, np.array([{"x": east, "y": north, "z": 0.0}[i]])), box.ORIGIN)
        lat, lon = (float(read(q["picks"][k]["id"])[1][0]) for k in ("lat", "lon"))
        la, lo = _lla(east, north, box.ORIGIN)
        assert np.hypot((lat - la) * 111000, (lon - lo) * 94000) < 0.05


def test_the_example_is_what_its_generator_writes(tmp_path):
    ex.main(str(tmp_path))
    for n in (*(f"{k}.csv" for k in ex.RUNS), "site.json", "bridge.obj"):
        assert (tmp_path / n).read_bytes() == open(os.path.join(EXAMPLE, n), "rb").read().replace(b"\r\n", b"\n"), n


def test_the_example_is_one_clear_one_near_one_hit_and_its_camera_is_only_assumed():
    s, rids = _open(*[os.path.join(EXAMPLE, f"{k}.csv") for k in ex.RUNS])
    m = [_mission(s, r) for r in rids]
    assert [x["clearance"]["status"] for x in m] == ["ok", "limit", "error"]
    assert all(x["coverage"]["status"] == "doubt" and "assumed" in x["coverage"]["text"] and "belief" not in x for x in m)
    md = _part(s, rids)
    assert "≤ 16 / 16" in md and "upper bound" in md and "coverage required" not in md and "A collision in 1 of 3 recordings" in md
    d = s.describe(s.get(rids[0]))
    assert d["siteOrigin"] == {"at": ex.ORIGIN, "via": "site.json"} and d["vehicle"] == "drone" and d["vehicleReach"] == 0.3


def test_the_automatic_report_opens_with_the_scene_of_a_run_in_metres():
    from app.reportparts import scan
    s, rids = _open(os.path.join(EXAMPLE, "flight_3.csv"))
    assert scan(s, rids)["tracks"] == 3
    items = [{"kind": "part", "part": "trajectory", "arg": "", "opts": ["map"], "runs": rids}]
    expand_all(s, "⟦0⟧", items, "en")
    assert not [i for i in items if i["kind"] == "error"]
    geo = next(p for i in items for p in i.get("plots", []) if p.get("mode") == "3d")["geo"]
    objs = geo["objects"]
    mission = [{"kind": "part", "part": "chain", "arg": "mission", "opts": [], "runs": rids}]
    expand_all(s, "⟦0⟧", mission, "en")
    assert next(p for i in mission for p in i.get("plots", []) if p.get("mode") == "3d")["geo"]["objects"][0]["reach"] == 0.3
    assert [q["name"] for q in geo["places"]] == ["Bridge", "1"]       # the structure, and where it was hit
    assert [o["name"] for o in objs] == ["true", "nav", "target"] and [(o["kind"], o["reach"]) for o in objs] == [("drone", 0.3), ("drone", 0.3), ("target", None)]
