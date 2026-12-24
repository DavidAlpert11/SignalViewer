"""INS-L: a mission in local metres - judged as the same one in latitude / longitude, never "0 collisions" of what nobody
checked, and a camera that was only assumed is never said as measured."""
import json
import os

import numpy as np
import pytest

from app.reportparts import expand_all
from app.reportparts_chain import run_chain
from app.store import Store
from svcore.example_data import make_inspection_local as ex
from svcore.objects import as_lla, detect

EXAMPLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "examples", "inspection_local")


def _write(folder, name, head, rows, site=True):
    folder.mkdir(exist_ok=True)
    p = folder / name
    p.write_text(head + "\n" + "\n".join(",".join("%.9f" % v for v in r) for r in rows) + "\n", encoding="utf-8")
    if site:
        (folder / "site.json").write_text(json.dumps(ex.site()), encoding="utf-8")
    return str(p)


def _open(*paths):
    s = Store()
    return s, [s.open_file(p).id for p in paths]


def _mission(s, rid, lang="en"):
    return {e["kind"]: e for e in run_chain(s, rid, None, lang)["stages"]["mission"]["elements"]}


def _part(s, rids, lang="en"):
    return expand_all(s, "⟦0⟧", [{"kind": "part", "part": "chain", "arg": "mission", "opts": ["table"], "runs": rids}], lang)[0]


ROWS = ex.run(*ex.RUNS["run2"])[::20]
NO_ORIGIN = {"structures": [{"name": "A", "points": [[32, 35], [32, 35.001], [32.001, 35]], "top": 10}], "points": []}
HEAD = "time,truth.enu.x,truth.enu.y,truth.enu.z,nav.enu.x,nav.enu.y,nav.enu.z"


def test_the_exact_header_is_known_and_a_bare_xyz_is_not():
    names = ex.HEADER.split(",")[1:]
    got = {c["name"]: (c["cls"], c["pos"]) for c in detect([(f"r/{n}", n) for n in names], "r", "a.csv")["candidates"]}
    assert got["true"] == ("truth", "enu") and got["nav"] == ("navigation", "enu") and "target" in got
    assert detect([(f"r/{n}", n) for n in names if n != "ekf_sigma_x"], "r", "a.csv")["candidates"] == []        # one column short: not that file
    assert detect([("r/x", "x"), ("r/y", "y"), ("r/z", "z")], "r", "a.csv")["candidates"] == []


def test_the_same_flight_in_metres_and_in_degrees_is_judged_the_same(tmp_path):
    t, tr, nv = ROWS[:, 0], ROWS[:, 2:5], ROWS[:, 5:8]
    a = _write(tmp_path / "enu", "a.csv", HEAD, np.c_[t, tr, nv])
    ned = _write(tmp_path / "ned", "a.csv", HEAD.replace("enu.x", "ned.x").replace("enu.y", "ned.y").replace("enu.z", "ned.z"),
                 np.c_[t, tr[:, 1], tr[:, 0], -tr[:, 2], nv[:, 1], nv[:, 0], -nv[:, 2]])
    cols = []
    for v in (tr, nv):
        c = {"pos": "enu", "picks": {"p" + k: {"id": k} for k in "xyz"}}
        q, read = as_lla(c, lambda i, v=v: (t, v[:, "xyz".index(i)]), ex.ORIGIN)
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


def test_the_example_is_what_its_generator_writes_and_its_camera_is_only_assumed(tmp_path):
    ex.main(str(tmp_path))
    for n in ("location_error_run1.csv", "location_error_run2.csv", "location_error_run3.csv", "site.json"):
        assert (tmp_path / n).read_bytes() == open(os.path.join(EXAMPLE, n), "rb").read().replace(b"\r\n", b"\n"), n
    head = (tmp_path / "location_error_run1.csv").read_text(encoding="utf-8").splitlines()
    assert head[0] == ex.HEADER and head[2].startswith("0.01,1,")
    s, rids = _open(*[os.path.join(EXAMPLE, f"location_error_run{k}.csv") for k in (1, 2, 3)])
    m = [_mission(s, r) for r in rids]
    assert [x["clearance"]["status"] for x in m] == ["ok", "limit", "error"]
    assert all(x["coverage"]["status"] == "doubt" and "assumed" in x["coverage"]["text"] and "belief" not in x for x in m)
    md = _part(s, rids)
    assert "≤ 27 / 27" in md and "upper bound" in md and "coverage required" not in md and "A collision in 1 of 3 recordings" in md
