"""What every JSON route of the map's objects and of the map answers, written down before the answers had declared types (ARCH-2):
the exact text, on recordings of examples/, on files made here, empty, and refused. test_maps_same.py holds the code to it.

    cd backend && python tests/maps_recorder.py tests/data/objects_maps_1_64.json [folder]     # only to ADD a question
    (folder: also each answer's exact bytes there - to compare two versions on one computer: diff -r)"""
import contextlib
import json
import math
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import types
import uuid
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
EX = os.path.normpath(os.path.join(HERE, "..", "..", "examples"))
RECORDINGS = ["copter_flight.bin", "ardupilot_lanes.csv", "three_objects.csv", "local_frames.csv", "uav_flight.csv", "inspection_local/flight_1.csv", "bridge_inspection/field_test.csv",
              "nav_fault/fault.csv", "gps_nmea/city_drive.nmea", "gnc_split/faults_nav.csv", "ballistics/radar_track.csv", "drones/drone_a.csv",
              "sim_vs_flight/sim_attitude_doublets.mat", "homework/step_measured.csv"]
FRAMES = ["ned", "enu", "ecef", "lla", "track"]
PLACES = [{"id": "a", "name": "Home", "kind": "point", "lat": 32, "lon": 34.8, "icon": "home", "alt": 12, "note": "here", "color": "#123456"},
          {"id": "b", "name": "Bridge", "kind": "area", "points": [[32.1, 34.8], [32.2, 34.8], [32.2, 34.9]], "alt": 3, "top": 20.5, "hidden": True},
          {"id": "c", "name": "Way", "kind": "line", "points": [[32.1, 34.8], [32.2, 34.8]]},
          {"id": "d", "name": "Look", "kind": "view", "lat": 1, "lon": 2, "view": {"heading": 10, "pitch": -20.5}},
          {"id": "e", "name": "Crane", "kind": "point", "lat": 1.5, "lon": 2.5, "model": {"file": "crane.obj", "heading": 90, "scale": 2, "site": True, "clearance": 4}},
          {"id": "f", "name": "Nowhere", "lat": None}, {"id": "a", "name": "The same id", "lat": 3, "lon": 4}, {}]


def _made(folder):
    """Files of the hard kind: a names file beside a recording, a path with holes and a run of zeros, a held target, a flat name."""
    def csv(name, head, rows):
        p = os.path.join(folder, name)
        with open(p, "wb") as f:
            f.write((",".join(head) + "\n" + "\n".join(",".join("" if v is None else repr(v) for v in r) for r in rows) + "\n").encode())
        return p
    n = range(300)
    hole = {i: None for i in range(120, 180)}
    a = csv("named.csv", ["Time", "breite", "laenge", "hoehe", "gps.lat", "gps.lon", "gps.alt_cm", "q0", "q1", "q2", "q3"],
            [[i * 0.1, 32.0 + i * 1e-5, 34.8, 100.0 + i, 32.0 + i * 1e-5, 34.8001, 10000.0, 1.0, 0.0, 0.0, 0.0] for i in n])
    with open(os.path.join(folder, "named.names.json"), "w", encoding="utf-8") as f:
        json.dump({"kind": "signalviewer.names", "version": 1, "roles": {"gps": "truth"},
                   "objects": [{"name": "Own", "lat": "breite", "lon": "laenge", "alt": "hoehe"}]}, f)
    b = csv("holes.csv", ["Time", "nav.lat", "nav.lon", "nav.alt", "nav.vn", "nav.ve", "nav.vd", "target.lat", "target.lon", "posx", "posy", "posz", "posx_cmd", "lat_only.lat"],
            [[i * 0.1, hole.get(i, 32.0 + i * 1e-5), hole.get(i, 34.8 + i * 2e-5), hole.get(i, 100.0 + i % 7), 1.0, 2.0, 0.0, 32.0 + i // 100, 34.8,
              i * 1.0, i * 2.0, -5.0, 0.0, 1.0] for i in n])
    c = csv("frames.csv", ["Time", "ref.lat", "ref.lon", "ref.alt", "nav.pos_ned.x [m]", "nav.pos_ned.y [m]", "nav.pos_ned.z [m]", "ekf.pos.north [cm]", "ekf.pos.east [cm]", "ekf.pos.down [cm]",
                           "sat_x_ecef", "sat_y_ecef", "sat_z_ecef", "nav.qw", "nav.qx", "nav.qy", "nav.qz"],
            [[i * 0.1, 32.0, 34.8, 10.0, i * 1.0, i * 0.5, -10.0, i * 1.0, 0.0, 0.0, 4.4e6 + i, 3.0e6, 3.3e6, 1.0, 0.0, 0.0, 0.0] for i in n])

    def turned(i):                                                     # 40 degrees nose up, turning about the vertical; the scalar last
        h, p = i * 0.02, math.radians(40)
        a, b, c_, d_ = math.cos(h / 2), math.sin(h / 2), math.cos(p / 2), math.sin(p / 2)
        w = 0.4
        return [i * 0.05, -b * d_, a * d_, b * c_, a * c_, -w * math.sin(p), 0.0, w * math.cos(p),
                20 * math.cos(p) * math.cos(h), 20 * math.cos(p) * math.sin(h), -20 * math.sin(p)]
    d = csv("turned.csv", ["Time", "att_q1", "att_q2", "att_q3", "att_q4", "gyro_x", "gyro_y", "gyro_z", "vel_n", "vel_e", "vel_d"], [turned(i) for i in n])
    con = sqlite3.connect(os.path.join(folder, "map.mbtiles"))
    con.execute("CREATE TABLE metadata (name text, value text)")
    con.execute("CREATE TABLE tiles (zoom_level integer, tile_column integer, tile_row integer, tile_data blob)")
    con.executemany("INSERT INTO metadata VALUES (?, ?)", [("name", "Base"), ("format", "png"), ("minzoom", "0"), ("maxzoom", "12"), ("bounds", "34,31,35.5,32"), ("attribution", "© GIS")])
    con.execute("INSERT INTO tiles VALUES (3, 4, 5, x'89504E47')")
    con.commit()
    con.close()
    with open(os.path.join(folder, "bad.kml"), "wb") as fb:
        fb.write(b"<kml")
    with open(os.path.join(folder, "bad.json"), "wb") as fb:
        fb.write(b'{"structures": [{"name": "x"}]}')
    return [a, b, c, d]


@contextlib.contextmanager
def _world(folder):
    """The app on files of its own, offline, with the same ids and the same clock every time."""
    from app import basemap, mymaps, photo, prefs, tilekeep, tiles
    n = [0]

    def uid():
        n[0] += 1
        return types.SimpleNamespace(hex=f"{n[0]:032x}"[::-1])
    now = types.SimpleNamespace(**{k: getattr(time, k) for k in ("time", "sleep", "monotonic")}, strftime=lambda f: "2026-12-27 10:00")
    ids = types.SimpleNamespace(uuid4=uid)
    from svcore import places
    with mock.patch.object(tiles, "CACHE", os.path.join(folder, "tiles")), mock.patch.object(prefs, "APP_DIR", folder), \
            mock.patch.object(tilekeep, "uuid", ids), mock.patch.object(mymaps, "uuid", ids), mock.patch.object(places, "uuid", ids), \
            mock.patch.object(tilekeep, "time", now), mock.patch.dict(os.environ, {"SV_OFFLINE": "1"}), \
            mock.patch.dict(tilekeep._job, {"running": False}, clear=True), mock.patch.dict(basemap._TR_MEM, clear=True), mock.patch.dict(basemap._HGT, clear=True), \
            mock.patch.object(basemap, "_terrain_version", 0), mock.patch.object(tiles, "_offline_until", 0.0), mock.patch.dict(tiles._policy_cache, clear=True), \
            mock.patch.dict(photo._seen, {"at": 0.0, "src": []}, clear=True):      # (what the tests before this one left in the app's memory)
        yield


def record() -> dict:
    """{question: [status, the answer's text]}, the folder of this run and the ids of its recordings written in words."""
    from fastapi.testclient import TestClient

    from app.main import app
    from app.store import store
    client = TestClient(app, raise_server_exceptions=False)
    out = {}
    with tempfile.TemporaryDirectory() as folder, _world(folder):
        swap = {}

        def said(text):
            for a, b in swap.items():
                text = text.replace(a, b)
            return text

        def ask(key, method, url, body=None):
            r = client.request(method, url, **({} if body is None else {"json": body}))
            assert key not in out, key
            out[key] = [r.status_code, said(r.text)]
            try:
                return r.json()
            except ValueError:
                return None
        swap[json.dumps(folder)[1:-1]] = "<folder>"
        swap[json.dumps(EX)[1:-1]] = "<examples>"
        made = _made(folder)
        ask("detect|nothing open", "POST", "/api/objects/detect", {})
        runs = []
        for p in [os.path.join(EX, *r.split("/")) for r in RECORDINGS] + made:
            q = os.path.join(folder, os.path.basename(p))            # a copy: nothing is written beside an example, and nothing beside it is missed
            if not os.path.exists(q):
                shutil.copy(p, q)
                site = os.path.join(os.path.dirname(p), "site.json")
                sub = os.path.join(folder, os.path.basename(os.path.dirname(p)))
                if os.path.isfile(site):
                    shutil.copytree(os.path.dirname(p), sub, ignore=lambda d, names: [x for x in names if x not in ("site.json", "bridge.obj", os.path.basename(p))])
                    q = os.path.join(sub, os.path.basename(p))
            r = client.post("/api/files/open", json={"paths": [q]}).json()["opened"][0]
            swap[r["id"]] = f"<{os.path.basename(p)}>"
            runs.append((r["id"], os.path.basename(p)))
        for rid, name in runs:
            _of_recording(ask, rid, name)
        ask("detect|two files", "POST", "/api/objects/detect", {"runs": [runs[2][0], runs[4][0]]})
        ask("compare|two files", "POST", "/api/objects/compare", {"runs": [runs[2][0], runs[4][0]], "reference": "nav", "points": 5})
        _of_objects_refused(ask, runs[2][0], folder)
        _of_places(ask, client, folder)
        _of_map(ask, client, folder)
        for rid, _ in runs:
            store.remove(rid)
    return out


def _of_recording(ask, rid, name):
    found = ask(f"detect|{name}|all", "POST", "/api/objects/detect", {"runs": [rid], "all": True})["files"][0]["objects"]
    ask(f"detect|{name}", "POST", "/api/objects/detect", {"runs": [rid]})
    for loose in (False, True):
        ask(f"similar|{name}|{loose}", "POST", "/api/objects/similar", {"run": rid, "loose": loose})
    ask(f"quaternions|{name}", "GET", f"/api/runs/{rid}/quaternions")
    ids = [{r: p["id"] for r, p in c["picks"].items()} for c in found]
    xyz = [[i[r] for r in ("px", "py", "pz")] for i in ids if "px" in i]
    ask(f"frames|{name}", "POST", "/api/objects/frames", {"objects": xyz})
    ask(f"frames|{name}|site", "POST", "/api/objects/frames", {"objects": xyz, "site": [True] * len(xyz)})
    lla = [(c["name"], i) for c, i in zip(found, ids) if "lat" in i]
    ask(f"held|{name}", "POST", "/api/objects/held", {"objects": [[i["lat"], i["lon"]] for _, i in lla]})
    if len(found) > 1:
        for f in FRAMES:
            ask(f"compare|{name}|{f}", "POST", "/api/objects/compare", {"runs": [rid], "reference": found[0]["name"], "frame": f, "points": 6 if f == "ned" else 0})
    for who, i in lla[:3]:
        at = {"lat": i["lat"], "lon": i["lon"], "alt": i.get("alt")}
        for ref in ("msl", "agl", "home"):
            ask(f"profile|{name}|{who}|{ref}", "POST", "/api/profile", {**at, "altRef": ref, "n": 50})
        ask(f"profile|{name}|{who}|no height", "POST", "/api/profile", {**at, "alt": None, "n": 1})
        if "alt" in i:
            ask(f"drag|{name}|{who}", "POST", "/api/objects/drag", {"sources": [i["lat"], i["lon"], i["alt"]]})
        if "vn" in i and "ve" in i:
            if "vd" in i and "alt" in i:
                ask(f"drag|{name}|{who}|velocity", "POST", "/api/objects/drag", {"sources": [i[r] for r in ("lat", "lon", "alt", "vn", "ve", "vd")]})
            for ref in ("msl", "home"):
                ask(f"vectors|{name}|{who}|{ref}", "POST", "/api/vectors", {**at, "altRef": ref, "vn": i["vn"], "ve": i["ve"], "n": 6})


def _of_objects_refused(ask, rid, folder):
    gone = {"lat": "x/lat", "lon": "x/lon"}
    ask("detect|gone", "POST", "/api/objects/detect", {"runs": ["gone"]})
    ask("detect|wrong", "POST", "/api/objects/detect", {"runs": "gone"})
    ask("frames|gone", "POST", "/api/objects/frames", {"objects": [["x/a", "x/b", "x/c"], [f"{rid}/a"], []]})
    ask("frames|none", "POST", "/api/objects/frames", {"objects": []})
    ask("held|gone", "POST", "/api/objects/held", {"objects": [["x/a", "x/b"], []]})
    ask("drag|two", "POST", "/api/objects/drag", {"sources": ["a", "b"]})
    ask("drag|gone", "POST", "/api/objects/drag", {"sources": ["a/b", "a/b", "a/b"]})
    ask("compare|no such", "POST", "/api/objects/compare", {"runs": [rid], "reference": "nobody"})
    ask("compare|no such other", "POST", "/api/objects/compare", {"runs": [rid], "reference": "phys", "objects": ["nobody"]})
    ask("compare|frame", "POST", "/api/objects/compare", {"runs": [rid], "reference": "phys", "frame": "moon"})
    ask("compare|what", "POST", "/api/objects/compare", {"runs": [rid], "reference": "phys", "what": ["mass"]})
    ask("compare|csv", "POST", "/api/objects/compare", {"runs": [rid], "reference": "phys", "what": ["attitude"], "points": 0, "csv": os.path.join(folder, "no such folder", "x.csv")})
    ask("compare|csv written", "POST", "/api/objects/compare", {"runs": [rid], "reference": "phys", "what": ["position"], "points": 0, "csv": os.path.join(folder, "x.csv")})
    ask("compare|missing field", "POST", "/api/objects/compare", {"runs": [rid]})
    ask("similar|gone", "POST", "/api/objects/similar", {"run": "gone"})
    ask("quaternions|gone", "GET", "/api/runs/gone/quaternions")
    ask("profile|gone", "POST", "/api/profile", gone)
    ask("vectors|gone", "POST", "/api/vectors", {**gone, "vn": "x/a", "ve": "x/b"})


def _of_places(ask, client, folder):
    ask("places|none", "GET", "/api/places")
    ask("places|put", "PUT", "/api/places", {"places": PLACES})
    ask("places|mine", "GET", "/api/places")
    ask("places|put none", "PUT", "/api/places", {})
    ask("places|put wrong", "PUT", "/api/places", {"places": ["x"]})
    data = os.path.join(HERE, "data", "places")
    files = [os.path.join(data, f"places.{e}") for e in ("kml", "kmz", "geojson", "csv")]
    files += [os.path.join(EX, d, "site.json") for d in ("inspection_local", "bridge_inspection")]
    files += [os.path.join(folder, x) for x in ("bad.kml", "bad.json", "gone.kml", "named.csv")]
    for p in files:
        ask(f"places|import|{os.path.basename(os.path.dirname(p)) if 'site' in p else ''}{os.path.basename(p)}", "POST", "/api/places/import", {"path": p})
    ask("places|export", "POST", "/api/places/export", {"path": os.path.join(folder, "out"), "places": PLACES, "title": "T"})
    ask("places|export|no folder", "POST", "/api/places/export", {"path": os.path.join(folder, "gone", "out.kml"), "places": []})
    for q in ("", "32.687, 35.39", "32 35", "32°41'13\"N 35°23'24\"E", "N32 41 13 E35 23 24", "35.39E 32.687N", "91, 0", "hello"):
        ask(f"parse|{q}", "GET", "/api/places/parse?q=" + "".join(f"%{b:02X}" for b in q.encode()))
    for at in ((31.5, 35.45), (32, 34), (0, -140), (89.9, 0), (64.1, -21.9)):
        ask(f"ground|{at}", "GET", f"/api/ground?lat={at[0]}&lon={at[1]}")
    ask("ground|wrong", "GET", "/api/ground?lat=a&lon=1")


def _of_map(ask, client, folder):
    from app import tilekeep
    got = ask("terrain|version", "GET", "/api/terrain/version")
    assert isinstance(got["version"], int)
    for on in (True, False):
        ask(f"terrain|online|{on}", "PUT", "/api/terrain/online", {"on": on})
    ask("terrain|online|nothing", "PUT", "/api/terrain/online", {})
    ask("basemap|places", "GET", "/api/basemap/places")
    for src in ("osm", "offline", "my:gone", "nobody"):
        ask(f"reach|{src}", "GET", f"/api/tiles/reach?src={src}")
    ask("photo|none", "GET", "/api/photo/here?lat=10.5&lon=10.5")
    ask("mymaps|none", "GET", "/api/mymaps")
    mb = os.path.join(folder, "map.mbtiles")
    one = ask("mymaps|add file", "POST", "/api/mymaps", {"kind": "mbtiles", "path": mb})
    two = ask("mymaps|add server", "POST", "/api/mymaps", {"kind": "tms", "url": "https://maps.example/{z}/{x}/{y}.png", "maxzoom": 5, "attribution": "me"})
    ask("mymaps|add local", "POST", "/api/mymaps", {"kind": "xyz", "url": "http://127.0.0.1:9/{z}/{x}/{y}.png", "name": "Near"})
    ask("mymaps|add wrong", "POST", "/api/mymaps", {"kind": "xyz", "url": "ftp://x"})
    ask("mymaps|add gone", "POST", "/api/mymaps", {"kind": "mbtiles", "path": mb + "x"})
    ask("mymaps|all", "GET", "/api/mymaps")
    ask("photo|mine", "GET", "/api/photo/here?lat=31.5&lon=34.5")
    box = {"bounds": [32, 34.8, 32.01, 34.82], "zmin": 10, "zmax": 12}
    for src in ("osm", "terrarium", "satellite", one["src"], two["src"], "nobody"):
        ask(f"keep|estimate|{src}", "POST", "/api/tiles/keep/estimate", {"src": src, **box})
    ask("keep|estimate|world", "POST", "/api/tiles/keep/estimate", {"src": "terrarium", "bounds": [-80, -179.5, 80, 179.5], "zmin": 0, "zmax": 30})
    ask("keep|estimate|empty", "POST", "/api/tiles/keep/estimate", {"src": "osm", "bounds": [1, 2, 0, 3]})
    ask("keep|progress|none", "GET", "/api/tiles/keep/progress")
    ask("keep|refused", "POST", "/api/tiles/keep", {"src": "osm", **box})
    ask("keep|offline", "POST", "/api/tiles/keep", {"src": "terrarium", **box})
    near = client.get("/api/mymaps").json()["maps"][-1]["src"]
    with mock.patch("app.tiles.tile", lambda src, z, x, y: (b"x", "image/png") if x % 2 else None):
        area = ask("keep|start", "POST", "/api/tiles/keep", {"src": near, **box, "name": "Field"})
        for _ in range(200):
            if not tilekeep.progress().get("running"):
                break
            time.sleep(0.02)
    ask("keep|progress|done", "GET", "/api/tiles/keep/progress")
    ask("keep|stop", "POST", "/api/tiles/keep/stop", {})
    ask("areas", "GET", "/api/tiles/areas")
    ask("areas|delete", "DELETE", f"/api/tiles/areas/{area['id']}")
    ask("areas|delete gone", "DELETE", "/api/tiles/areas/gone")
    ask("areas|none", "GET", "/api/tiles/areas")
    os.remove(mb)
    ask("mymaps|file gone", "GET", "/api/mymaps")
    ask("mymaps|remove", "DELETE", f"/api/mymaps/{one['src']}")
    ask("mymaps|remove gone", "DELETE", "/api/mymaps/gone")


def short(v):
    """A long list as its length, its ends and what it holds, so that the record stays small."""
    if isinstance(v, dict):
        return {k: short(x) for k, x in v.items()}
    if isinstance(v, list):
        if len(v) > 12 and all(x is None or isinstance(x, (int, float)) for x in v):
            some = [x for x in v if x is not None]
            return {"n": len(v), "none": len(v) - len(some), "first": v[:3], "last": v[-3:], "sum": sum(some)}
        return [short(x) for x in v] if len(v) <= 60 else {"n": len(v), "first": [short(x) for x in v[:8]], "last": [short(x) for x in v[-8:]]}
    return v


def answers(raw: dict) -> dict:
    return {k: [status, short(json.loads(text)) if text[:1] in "{[" else text] for k, (status, text) in raw.items()}


if __name__ == "__main__":
    sys.path.insert(0, os.environ.get("SV_BACKEND") or os.path.dirname(HERE))
    sys.path.insert(1, HERE)
    import conftest  # noqa: F401  (its folders and its shut door to the internet)
    got = record()
    with open(sys.argv[1], "wb") as f:
        f.write(("{\n" + ",\n".join(f"{json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False, separators=(',', ':'))}" for k, v in answers(got).items()) + "\n}\n").encode())
    if len(sys.argv) > 2:
        os.makedirs(sys.argv[2], exist_ok=True)
        for i, (k, v) in enumerate(got.items()):
            with open(os.path.join(sys.argv[2], f"{i:04d}"), "wb") as f:
                f.write(f"{k}\n{v[0]}\n{v[1]}".encode())
    print(len(got), "answers,", sum(v[0] >= 400 for v in got.values()), "refusals,", sum(v[0] == 500 for v in got.values()), "errors")
