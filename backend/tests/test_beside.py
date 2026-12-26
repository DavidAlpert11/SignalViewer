"""What a person set in the window kept as a file beside his recording, and a file he has put there (app/beside.py): the checks, the
site, the model's data - read back by the judges that read one written by hand."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402

import own_model_files as mine  # noqa: E402
from app.main import app  # noqa: E402
from app.reportparts_chain import run_chain  # noqa: E402
from app.store import store  # noqa: E402
from svcore import site as st_  # noqa: E402

client = TestClient(app)


@pytest.fixture()
def flown(tmp_path):
    (tmp_path / "data").mkdir()
    rid = store.open_file(str(mine.flight(tmp_path / "data" / "square.csv"))).id
    yield rid, tmp_path / "data", tmp_path
    store.remove(rid)


def put(rid, code=200, **body):
    r = client.post(f"/api/runs/{rid}/beside", json=body)
    assert r.status_code == code, r.text
    return r.json()


def test_limits_set_in_the_window_become_the_checks_file(flown):
    rid, d, _ = flown
    assert client.get(f"/api/runs/{rid}/beside").json() == {"checks": {"file": None}, "site": {"file": None}, "model": {"file": None}, "stem": "square"}
    assert "Limits" in put(rid, 400, kind="checks", limits=[{"signal": "motor_1"}])["detail"] and not list(d.glob("*.json"))
    got = put(rid, kind="checks", limits=[{"signal": "motor_1", "lo": None, "hi": 0.55, "scale": 1, "offset": 0}, {"signal": "att.roll", "lo": -10, "hi": 10}])
    assert (got["saved"], got["kept"]) == (2, 0) and json.loads((d / "square.checks.json").read_text()) == {
        "checks": [{"signal": "motor_1", "hi": 0.55}, {"signal": "att.roll", "lo": -10, "hi": 10}]}
    res = client.get(f"/api/runs/{rid}/checks-file").json()["results"]
    assert [r["status"] for r in res] == ["fail", "pass"]


def test_a_folders_requirements_stay_with_the_new_limits(flown):
    rid, d, _ = flown
    (d / "checks.json").write_text(json.dumps({"checks": [{"signal": "motor_1", "hi": 9}, {"signal": "motor_1", "hi": 1, "t0": 5}, {"kind": "rate", "signal": "motor_2", "max": 4}]}))
    got = put(rid, kind="checks", limits=[{"signal": "motor_1", "hi": 2}])
    assert got["kept"] == 2 and [c.get("hi") for c in json.loads((d / "square.checks.json").read_text())["checks"]] == [1, None, 2]
    assert json.loads((d / "checks.json").read_text())["checks"][0]["hi"] == 9                  # the folder's own file is not touched


def test_a_file_he_has_is_checked_then_put_beside_the_recording(flown):
    rid, d, tmp = flown
    (tmp / "class.json").write_text(json.dumps({"checks": [{"signal": "motor_1", "hi": 9}]}))
    (tmp / "bad.json").write_text(json.dumps({"checks": [{"hi": 9}]}))
    assert "bad.json" in put(rid, 400, kind="checks", path=str(tmp / "bad.json"))["detail"] and not (d / "square.checks.json").exists()
    assert put(rid, kind="checks", path=str(tmp / "class.json"))["file"] == str(d / "square.checks.json")
    assert put(rid, kind="checks", path=str(tmp / "class.json"))["exists"] == str(d / "square.checks.json")       # never over his without a yes
    (tmp / "class.json").write_text(json.dumps({"checks": [{"signal": "motor_1", "hi": 8}]}))
    put(rid, kind="checks", path=str(tmp / "class.json"), replace=True)
    assert json.loads((d / "square.checks.json").read_text())["checks"][0]["hi"] == 8


TOWER = {"id": "pl1", "name": "Tower", "kind": "area", "lat": 32.7001, "lon": 35.1001, "points": [[32.7001, 35.1001], [32.7002, 35.1001], [32.7002, 35.1002]], "alt": 40, "top": 100, "color": "#8b949e"}


def test_the_places_of_the_map_become_the_site_file_and_are_judged(flown):
    rid, d, tmp = flown
    mine.obj(tmp / "quad.obj")
    mast = {"id": "pl2", "name": "Mast", "kind": "point", "lat": 32.7004, "lon": 35.1004, "alt": 80, "model": {"file": str(tmp / "quad.obj"), "scale": 0.01, "site": True, "clearance": 30}}
    look = {"id": "pl3", "name": "Look", "kind": "point", "lat": 32.7004, "lon": 35.1, "alt": 20, "model": {"file": str(tmp / "quad.obj"), "scale": 0.01}}
    see = {"id": "pl4", "name": "P1", "kind": "point", "lat": 32.7002, "lon": 35.1003, "alt": 60, "icon": "camera"}
    pin = {"id": "pl5", "name": "Home", "kind": "point", "lat": 32.7, "lon": 35.1, "icon": "pin"}
    assert "camera" in put(rid, 400, kind="site", places=[pin])["detail"]
    got = put(rid, kind="site", places=[TOWER, mast, look, see, pin])
    assert (got["saved"], got["left"], sorted(got["used"])) == (4, 1, ["pl1", "pl2", "pl3", "pl4"])
    s = st_.load(str(d / "square.site.json"))
    assert [b["name"] for b in s["structures"]] == ["Tower"] and (s["structures"][0]["base"], s["structures"][0]["top"]) == (40, 100)
    assert [(m["name"], m["look"], m.get("clearance")) for m in s["models"]] == [("Mast", False, 30.0), ("Look", True, None)] and s["points"][0]["name"] == "P1"
    els = run_chain(store, rid)["stages"]["mission"]["elements"]
    assert {b["name"] for e in els if e["kind"] == "clearance" for b in e["numbers"]["bodies"]} == {"Tower", "Mast"}
    assert {p["name"] for p in got["places"]} == {"Tower", "Mast", "Look", "P1"} and all(p["id"].startswith("site-") for p in got["places"])


def test_what_the_file_says_beside_the_places_stays(flown):
    """The sensor, the limits, the side a point faces, a body in metres of the origin that was not moved, and what the map does not show"""
    rid, d, _ = flown
    old = {"origin": [32.7, 35.1, 50], "vehicle": "drone", "sensor": {"range": 9}, "limits": {"clearance": 4},
           "structures": [{"name": "Deck", "xy": [[0, 0], [10, 0], [10, 5]], "base": 1, "top": 3}, {"name": "Pier", "xy": [[20, 0], [25, 0], [25, 5]], "top": 2}],
           "points": [{"name": "A", "east": 1, "north": 2, "up": 3, "facing": 180}]}
    (d / "site.json").write_text(json.dumps(old))
    on_map = st_.file_places(st_.load(str(d / "site.json")), str(d / "site.json"))
    deck, _pier, a = on_map
    put(rid, kind="site", places=[deck, {**a, "alt": 57}, TOWER])                           # the deck as it was, a point raised, one more
    doc = json.loads((d / "square.site.json").read_text())
    assert doc["structures"][:2] == old["structures"] and doc["structures"][2]["top"] == 50     # above the file's origin, as it writes heights
    assert doc["points"] == [{"name": "A", "facing": 180, "lat": a["lat"], "lon": a["lon"], "alt": 57}]
    assert (doc["sensor"], doc["limits"], doc["vehicle"]) == (old["sensor"], old["limits"], "drone")
    s = st_.load(str(d / "square.site.json"))
    assert s["structures"][2]["top"] == 100 and client.get("/api/runs").status_code == 200


def test_a_model_file_to_fill_in_holds_no_number_that_is_not_his(flown, tmp_path):
    rid, d, tmp = flown
    got = put(rid, kind="model")
    doc = json.loads((d / "square.model.json").read_text())
    assert got["filled"] == 0 and doc["mass"] is None and set(doc["aero"].values()) == {None} and doc["thrust"]["table"] == []
    els = run_chain(store, rid)["stages"]["model"]["elements"]
    assert [e["status"] for e in els] == ["none"]                                                 # empty: said, never "sound"
    assert "already" in put(rid, 400, kind="model")["detail"]
    (tmp / "uav.csv").write_text("mass,12\ninertia.Ixx,1\ninertia.Iyy,1\ninertia.Izz,5\n")
    assert put(rid, kind="model", path=str(tmp / "uav.csv"))["exists"].endswith("square.model.json")
    put(rid, kind="model", path=str(tmp / "uav.csv"), replace=True)
    assert {e["status"] for e in run_chain(store, rid)["stages"]["model"]["elements"]} >= {"ok", "error"}    # an impossible inertia is found
    assert (d / "square.model.json.old").exists()
    # the numbers a recording carries itself
    p = tmp / "own.csv"
    p.write_text("time,gps.lat,gps.lon,mass,aero.CLa\n" + "".join(f"{k},32.{k:04d},35,13.5,5.1\n" for k in range(20)))
    r2 = store.open_file(str(p)).id
    try:
        assert put(r2, kind="model")["filled"] == 2 and json.loads((tmp / "own.model.json").read_text())["aero"]["CLa"] == 5.1
    finally:
        store.remove(r2)
