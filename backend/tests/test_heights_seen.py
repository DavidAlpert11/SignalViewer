"""What the map says of its tracks' heights (app/heights_seen.py) - on recordings, through the app's own answer; and the same in the report's 3D view."""
import math
import os

import numpy as np
import pytest

from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)
EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples")


def _open(path):
    return client.post("/api/files/open", json={"paths": [str(path)]}).json()["opened"][0]["id"]


def _csv(path, names, cols):
    with open(path, "w") as f:
        f.write(",".join(names) + "\n")
        for row in zip(*cols):
            f.write(",".join("" if isinstance(v, float) and math.isnan(v) else f"{v:.8f}" for v in row) + "\n")
    return path


def _ask(objects, reference=None, **kw):
    r = client.post("/api/track_heights", json={"objects": objects, "reference": reference or objects[0]["id"], **kw})
    assert r.status_code == 200, r.text
    return r.json()


def _obj(rid, name, **kw):
    return {"id": name, "lat": f"{rid}/{name}.lat", "lon": f"{rid}/{name}.lon", "alt": f"{rid}/{name}.alt", **kw}


@pytest.fixture()
def two(tmp_path):
    """Beside the Kinneret: A to the east at 300 m above the sea, B across it at 200, N the solution of A two metres beside it."""
    t = np.arange(0, 100, 0.5)
    k = t / 100
    rid = _open(_csv(tmp_path / "two.csv", ["Time"] + [f"{n}.{c}" for n in "ABN" for c in ("lat", "lon", "alt")],
                     [t, np.full(200, 32.8), 35.66 + 0.02 * k, np.full(200, 300.0), 32.79 + 0.02 * k, np.full(200, 35.67), np.full(200, 200.0),
                      np.full(200, 32.80002), 35.66 + 0.02 * k, np.full(200, 301.0)]))
    yield rid
    client.delete(f"/api/runs/{rid}")


def test_two_tracks_cross_once_the_upper_first_and_one_vehicle_is_there_once(two):
    a = _ask([_obj(two, "A", cls="truth"), _obj(two, "N", cls="navigation"), _obj(two, "B")])
    assert a["aloft"] == {"A": True, "N": True, "B": True} and a["left"] == 0
    (c,) = a["crossings"]                                                       # (N crosses B too, two metres on: the same vehicle)
    assert (c["lat"], c["lon"]) == pytest.approx((32.8, 35.67), abs=1e-4)
    assert [(q["id"], round(q["h"])) for q in c["of"]] == [("A", 300), ("B", 200)]
    assert c["of"][0]["over"] - c["of"][1]["over"] == pytest.approx(100, abs=0.1) and c["step"] < 200


def test_over_a_car_or_a_boat_no_height_is_said(two):
    assert _ask([_obj(two, "A"), _obj(two, "B", kind="ship")])["crossings"] == []
    a = _ask([_obj(two, "A", kind="vehicle"), _obj(two, "B", kind="ship")])
    low = a.pop("under")                                                         # the boat's 200 m go through a hill of 277; the car 17.5 m under what is known to 14.5 is not said
    assert a == {"aloft": {"A": False, "B": False}, "peak": None, "crossings": [], "left": 0}
    assert set(low) == {"B"} and low["B"]["by"] > 4 * low["B"]["doubt"] and 0 < low["B"]["share"] < 1 and low["B"]["spans"]


def test_no_height_recorded_none_said(two):
    a = _ask([_obj(two, "A", alt=None), _obj(two, "B")], "A")
    assert a["aloft"]["A"] is False and a["peak"] is None and a["crossings"] == []


def test_an_object_whose_file_was_closed_is_not_in_the_answer(two):
    a = _ask([_obj(two, "A"), {"id": "gone", "lat": "nope/x", "lon": "nope/y", "alt": None}])
    assert set(a["aloft"]) == {"A"} and a["peak"]["id"] == "A"


def test_on_a_plain_ground_heights_are_over_its_level(two):
    a = _ask([_obj(two, "A")], plain=True)
    assert a["peak"]["over"] == pytest.approx(300) and a["peak"]["step"] is None


def test_the_examples_flights_have_a_height_and_the_drives_none():
    """The copter 41 m over the ground it left from; a car in a city, on a CAN bus: nothing."""
    rid = _open(os.path.join(EX, "copter_flight.bin"))
    a = _ask([{"id": "c", "lat": f"{rid}/GPS[0].Lat [deg]", "lon": f"{rid}/GPS[0].Lng [deg]", "alt": f"{rid}/GPS[0].Alt [m]", "kind": "drone"}])
    assert a["aloft"]["c"] and 38 < a["peak"]["over"] < 45
    client.delete(f"/api/runs/{rid}")
    rid = _open(os.path.join(EX, "gps_nmea", "city_drive.nmea"))
    names = {s["name"].split(" ")[0]: s["id"] for r in client.get("/api/runs").json() if r["id"] == rid for s in r["signals"]}
    g = {k: next(v for n, v in names.items() if n.startswith("GGA") and k in n.lower()) for k in ("lat", "lon", "alt")}
    for kind in ("vehicle", "aircraft"):                                         # (also when nothing says that it is a car)
        assert _ask([{"id": "car", **g, "kind": kind}])["aloft"] == {"car": False}
    client.delete(f"/api/runs/{rid}")


def test_above_the_start_and_above_the_sea_are_one_height():
    """GNC end to end: 6dof.alt is 150 m at its highest, above where it began on the lake's shore, 213 m under the sea. Read so, it is 150 over the ground
    and -65 above the sea; read as above the sea, it would be 363 over the ground (the example says which: its template has altRef "home")."""
    rid = _open(os.path.join(EX, "gnc_end_to_end", "mission_run.csv"))
    a = _ask([_obj(rid, "6dof", kind="uav", altRef="home")])
    assert a["aloft"]["6dof"] and a["peak"]["over"] == pytest.approx(150, abs=6) and a["peak"]["h"] == pytest.approx(150 - 213, abs=6)
    assert _ask([_obj(rid, "6dof", kind="uav")])["peak"]["over"] == pytest.approx(363, abs=6)
    client.delete(f"/api/runs/{rid}")


def test_each_object_of_a_recording_has_its_own_zero(tmp_path):
    """A truth counted from its start beside a receiver above the sea: each is read by itself - and a waypoint, which says nothing, with the reference."""
    from app.basemap import ground_at
    t = np.arange(0, 600, 1.0)
    lat, lon = 31.5 + t * 1e-5, np.full(600, 35.48)
    g, up = np.asarray(ground_at(lat, lon, fetch=False), dtype=float), np.clip(np.minimum(t / 3, (600 - t) / 3), 0, 100)
    cols = {"Time": t, "truth.lat": lat, "truth.lon": lon, "truth.alt": up, "gnss.lat": lat + 1e-6, "gnss.lon": lon, "gnss.alt": g + up, "ins.lat": lat, "ins.lon": lon, "ins.alt": up + 0.5}
    p = tmp_path / "both.csv"
    p.write_text(",".join(cols) + "\n" + "\n".join(",".join(f"{v:.8f}" for v in r) for r in zip(*cols.values())), encoding="utf-8")
    rid = client.post("/api/files/open", json={"paths": [str(p)]}).json()["opened"][0]["id"]
    h = client.post("/api/chain", json={"runId": rid, "lang": "en"}).json()["answer"]["heights"]
    of = {k.split("/")[1].split(".")[0]: v for k, v in h["of"].items()}
    assert h["ref"] == "home" and h["guess"] and (of["truth"], of["ins"], of["gnss"]) == ("home", "home", "msl")


def test_two_tracks_over_the_180th_meridian(tmp_path):
    """A goes from 179.99 over the line to -179.97; B stands across it at -179.98, D at 179.97, which A never reaches: one crossing, where it is."""
    k = np.linspace(0, 1, 200)
    lon = (179.99 + 0.04 * k + 180) % 360 - 180
    cols = [k * 100, 10 + 0 * k, lon, 1300 + 0 * k, 9.99 + 0.02 * k, -179.98 + 0 * k, 1500 + 0 * k, 9.99 + 0.02 * k, 179.97 + 0 * k, 1500 + 0 * k]
    rid = _open(_csv(tmp_path / "line.csv", ["Time"] + [f"{n}.{c}" for n in "ABD" for c in ("lat", "lon", "alt")], cols))
    a = _ask([_obj(rid, n, kind="uav") for n in "ABD"])
    (c,) = a["crossings"]
    assert (c["lat"], c["lon"]) == pytest.approx((10, -179.98), abs=1e-3) and a["left"] == 0 and {q["id"] for q in c["of"]} == {"A", "B"}
    client.delete(f"/api/runs/{rid}")


def test_feet_are_feet_and_a_unit_nobody_knows_says_nothing(tmp_path):
    """A flight 100 m over the ground in feet, its unit in the name; the same column called [bananas], and [bar]: no height of a length is said."""
    t = np.arange(0, 600, 1.0)
    up, lat, lon = np.clip(np.minimum(t / 3, (600 - t) / 3), 0, 100), 32.79 + t * 1e-6, np.full(600, 35.60)
    for unit, factor, says in (("ft", 1 / 0.3048, True), ("m", 1.0, True), ("km", 1e-3, True), ("bananas", 1.0, False), ("bar", 1.0, False)):
        rid = _open(_csv(tmp_path / f"{unit}.csv", ["Time", "u.lat [deg]", "u.lon [deg]", f"u.alt [{unit}]"], [t, lat, lon, (up - 210) * factor]))
        ids = [s["id"] for r in client.get("/api/runs").json() if r["id"] == rid for s in r["signals"]]
        o = {"id": "u", "lat": ids[0], "lon": ids[1], "alt": ids[2], "kind": "uav"}
        a = _ask([o])
        assert (a["peak"] is not None) == says, (unit, a)
        if says:
            assert a["peak"]["over"] == pytest.approx(100, abs=6), (unit, a)
            p = client.post("/api/profile", json={"lat": ids[0], "lon": ids[1], "alt": ids[2]}).json()
            assert max(v for v in p["agl"] if v is not None) == pytest.approx(100, abs=6)
        assert bool(_scene([{**o, "name": "u"}])["said"]) == says
        client.delete(f"/api/runs/{rid}")


@pytest.mark.parametrize("unit,factor", [("m", 1.0), ("ft", 1 / 0.3048), ("m MSL", 1.0), ("m (AMSL)", 1.0), ("ft AGL", 1 / 0.3048), ("-", 1.0), ("(ft)", 1 / 0.3048)])
def test_every_reader_of_a_height_reads_its_unit(tmp_path, unit, factor):
    """A target met exactly, where it comes down, how high the run went, when it flew: the same in any unit of a length, with what it is above beside it."""
    from app import validity
    from app.reportparts import _track_of, _track_of_obj, detect_objects
    from app.store import store
    t = np.arange(0, 300, 1.0)
    lat, lon = 32.0 + t * 1e-4, np.full(300, 34.8)
    h = 30 + np.clip(t - 20, 0, 100)
    head = ["Time", "u.lat [deg]", "u.lon [deg]", f"u.alt [{unit}]" if unit[0] != "(" else f"u.alt {unit}", "wp.lat", "wp.lon", f"wp.alt [{unit}]" if unit[0] != "(" else f"wp.alt {unit}"]
    rid = _open(_csv(tmp_path / "u.csv", head, [t, lat, lon, h * factor, np.full(300, lat[200]), lon, np.full(300, h[200] * factor)]))
    i = lambda n: f"{rid}/{n}"                                                   # noqa: E731
    r = client.post("/api/outcomes", json={"lat": i(head[1]), "lon": i(head[2]), "alt": i(head[3]), "aims": [{"id": "w", "role": "target", "lat": i("wp.lat"), "lon": i("wp.lon"), "alt": i(head[6])}]}).json()
    assert r["points"][0]["state"] == "reached" and r["points"][0]["pass"] < 1, r["points"]
    e = client.post("/api/objects/estimate", json={"lat": i(head[1]), "lon": i(head[2]), "alt": i(head[3]), "kind": "uav"}).json()
    k = min(range(len(e["t"])), key=lambda j: abs(e["t"][j] - 150))
    assert max(v for v in e["agl"] if v is not None) < 160, max(v for v in e["agl"] if v is not None)
    assert e["t"] and k
    assert _ask([{"id": "u", "lat": i(head[1]), "lon": i(head[2]), "alt": i(head[3]), "kind": "uav"}])["peak"] is not None
    if "[m (" in head[3]:                                   # (a bracket in a bracket: the finder of objects takes no height from it, a person does)
        client.delete(f"/api/runs/{rid}")
        return
    got = _track_of(store, rid)
    assert np.nanmax(got["alt"]) == pytest.approx(130, abs=0.1)
    c = next(o for o in detect_objects(store, [rid]) if o["name"] == "u")
    assert np.nanmax(_track_of_obj(store, c)["alt"]) == pytest.approx(130, abs=0.1)
    assert validity._above_ground(store, rid) == pytest.approx(100, abs=40)
    client.delete(f"/api/runs/{rid}")


def test_zeros_before_the_first_fix_are_not_the_highest_point(tmp_path):
    """Beside the Kinneret the sea's level is 213 m over the ground: five seconds of 0 before the fix stood over the flight's own 147 m."""
    from app.basemap import ground_at
    t = np.arange(0, 600, 1.0)
    lat, lon = 32.80 + t * 1e-5, np.full(600, 35.60)
    up = np.clip(np.minimum(t / 2, (600 - t) / 2), 0, 147)
    h = np.where(t < 5, 0.0, np.asarray(ground_at(lat, lon), dtype=float) + up)
    stood = np.where(t < 5, 0.0, np.asarray(ground_at(lat, lon), dtype=float))
    rid = _open(_csv(tmp_path / "z.csv", ["Time", "u.lat", "u.lon", "u.alt", "s.lat", "s.lon", "s.alt"], [t, lat, lon, h, lat, lon, stood]))
    a = _ask([_obj(rid, "u", kind="uav"), _obj(rid, "s", kind="uav")])
    assert a["peak"]["over"] == pytest.approx(147, abs=3) and a["peak"]["t"] > 100
    assert a["aloft"]["s"] is False                                              # one that stood all along did not fly for its zeros
    client.delete(f"/api/runs/{rid}")


# ---- the report's 3D view says the same
def _scene(objects, **sc):
    from app import scene3d
    from app.store import store
    return scene3d.scene_data(store, {"title": "", "lang": sc.pop("lang", "en"), "mode": "3d", "geo": {}, "scene": {"objects": [{"name": o["id"], "color": "#1f6fc5", "kindSet": True, "kind": "uav", **o} for o in objects], "primary": objects[0]["id"], **sc}})


def test_the_reports_view_writes_the_same_heights(two):
    objs = [_obj(two, "A", cls="truth"), _obj(two, "B")]
    said = _ask([{**o, "kind": "uav"} for o in objs])
    sd = _scene(objs)
    peak, cross = sd["said"]
    assert peak["kind"] == "peak" and peak["text"] == [f"Highest: {said['peak']['over']:.0f} m above the ground"] and peak["u"] == pytest.approx(said["peak"]["h"], abs=0.1)
    assert said["crossings"][0]["of"][1]["over"] < 0                             # (B is under the ground known there: both above the sea)
    assert cross["text"] == ["A · 300 m", "B · 200 m above the sea"]
    assert "הכי גבוה" in _scene(objs, lang="he")["said"][0]["text"][0]
    assert _scene(objs, clean=True, curtain=False)["said"] == []                 # a picture for others: no words
    assert _scene([{**o, "kind": "vehicle"} for o in objs])["said"] == []


def test_the_page_has_the_one_scale_and_the_recordings_own_heights():
    import json
    from app import scene3d
    rid = _open(os.path.join(EX, "gnc_end_to_end", "mission_run.csv"))
    sd = _scene([_obj(rid, "6dof", altRef="home"), _obj(rid, "ins")])
    six, ins = sd["objects"]
    alt = six["u"] - six["base"]
    assert (six["ref"], ins["ref"], ins["base"]) == ("home", "msl", 0.0) and alt.max() == pytest.approx(150, abs=0.1) and alt[-1] == pytest.approx(41.45, abs=0.1)
    page = scene3d.build_html(sd, fallback_png=b"x")
    colors = json.load(open(os.path.join(os.path.dirname(__file__), "..", "svcore", "error_scale.json"), encoding="utf-8"))["colors"]
    assert json.dumps(colors, separators=(",", ":")) in page and "#2da44e, #f2a93b" not in page
    client.delete(f"/api/runs/{rid}")
