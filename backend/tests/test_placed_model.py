"""One way to put a 3D model on the map: a model placed by hand and marked as a structure to keep away from is judged as one
written in a site file - by the same code, in the check, the line over the recording and the report (app/sites.py)."""
import json
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import sites  # noqa: E402
from app.autoreport import make  # noqa: E402
from app.reportparts_chain import run_chain  # noqa: E402
from app.run_line import line  # noqa: E402
from app.store import Store  # noqa: E402
from svcore import places, site as st_  # noqa: E402

M = 1 / 111194.9
T = np.arange(0, 100, 0.1)
OBJ = "\n".join(["v %d %d %d" % (x, y, z) for z in (0, 40) for y in (-5, 5) for x in (-5, 5)] +
                ["f 1 2 4 3", "f 5 6 8 7", "f 1 2 6 5", "f 3 4 8 7", "f 1 3 7 5", "f 2 4 8 6"]) + "\n"


@pytest.fixture()
def flown(tmp_path):
    """10 m/s north, 30 m high, past a tower whose near side is 7 m east of the way - no truth, no site file"""
    (tmp_path / "tower.obj").write_text(OBJ)
    p = tmp_path / "flight.csv"
    p.write_text("time,ins.lat,ins.lon,ins.alt\n" + "\n".join("%.1f,%.8f,35.0,30" % (t, 32 + 10 * t * M) for t in T) + "\n")
    s = Store()
    s.open_file(str(p))
    tower = {"name": "Tower", "file": str(tmp_path / "tower.obj"), "lat": 32 + 500 * M, "lon": 35 + 12 * M / np.cos(np.radians(32)), "alt": 0.0}
    return s, next(k for k in s.runs if k != "derived"), tower, tmp_path


def clear(s, rid):
    els = (run_chain(s, rid)["stages"].get("mission") or {}).get("elements") or []
    return next((e for e in els if e["kind"] == "clearance"), None)


def test_a_placed_model_is_judged_exactly_as_a_site_files(flown):
    s, rid, tower, tmp = flown
    assert clear(s, rid) is None and "mission" not in run_chain(s, rid)["stages"]      # nothing marked: nothing judged
    assert sites.set_models(s, [{**tower, "clearance": 10}]) == 1
    a = clear(s, rid)
    assert a["status"] == "limit" and a["numbers"]["d"] == pytest.approx(7, abs=0.1) and a["numbers"]["t"] == pytest.approx(50, abs=0.6)
    sites.set_models(s, [])
    assert clear(s, rid) is None
    (tmp / "flight.site.json").write_text(json.dumps({"models": [{**tower, "clearance": 10}]}))
    b = clear(s, rid)
    assert (b["status"], b["text"], b["numbers"]) == (a["status"], a["text"], a["numbers"])
    sites.set_models(s, [{**tower, "name": "Mast", "lon": 35.0}])                       # beside a site file: both count
    c = clear(s, rid)
    assert c["status"] == "error" and c["numbers"]["body"] == "Mast" and {q["name"] for q in c["numbers"]["bodies"]} == {"Tower", "Mast"}
    assert [q["name"] for q in run_chain(s, rid)["site"]["places"]] == ["Tower"]          # the placed one is on the map already


def test_each_body_keeps_its_own_distance(flown):
    s, rid, tower, _ = flown
    far = {**tower, "name": "Far", "lon": 35 + 40 * M / np.cos(np.radians(32))}
    sites.set_models(s, [{**tower, "clearance": 2}, {**far, "clearance": 50}])
    n = clear(s, rid)
    assert n["status"] == "limit" and n["numbers"]["body"] == "Far" and n["numbers"]["limit"] == 50     # the nearer one is far enough
    sites.set_models(s, [{**tower, "clearance": 2}, {**far, "clearance": 5}])
    assert clear(s, rid)["status"] == "ok" and clear(s, rid)["numbers"]["body"] == "Tower"


def test_the_line_and_the_report_say_it(flown):
    s, rid, tower, tmp = flown
    sites.set_models(s, [{**tower, "clearance": 10}])
    ln = line(s, rid)
    assert "7" in ln["head"] and "Tower" in ln["head"], ln["head"]
    from app.sites import solids_of
    assert [q["name"] for q in solids_of(s, rid)] == ["Tower"]
    out = str(tmp / "r.md")
    make(s, [rid], out)
    assert "Tower" in open(out, encoding="utf-8").read()


def test_a_place_keeps_the_mark_and_an_old_one_is_only_drawn():
    p = {"name": "x", "kind": "point", "lat": 1, "lon": 2, "model": {"file": "a.obj", "site": True, "clearance": 30}}
    assert places.clean(p)["model"]["site"] is True and places.clean(p)["model"]["clearance"] == 30
    old = places.clean({**p, "model": {"file": "a.obj"}})["model"]
    assert "site" not in old and "clearance" not in old
    q = st_.places(st_.clean({"models": [{"name": "m", "file": "a.obj", "lat": 1, "lon": 2, "look": True}, {"name": "n", "file": "a.obj", "lat": 1, "lon": 2}]}))
    assert [bool(x["model"].get("site")) for x in q] == [False, True]


def test_the_route(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app import main
    from app.store import store
    with TestClient(main.app, base_url="http://127.0.0.1") as c:
        try:
            r = c.put("/api/site/models", json={"models": [{"name": "Tower", "file": "t.obj", "lat": 1, "lon": 2, "alt": 0, "heading": 0, "scale": 1, "up": "z"}]})
            assert r.status_code == 200 and r.json() == {"models": 1} and store.site_models[0]["name"] == "Tower"
            assert c.put("/api/site/models", json={"models": [{"name": "Tower", "file": "t.obj"}]}).status_code == 400
        finally:
            sites.set_models(store, [])
