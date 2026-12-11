"""REV-S3 (owner, 2026-12-11): one place to correct what was guessed from the signals' names - the names file kept with
a recording; every pair finder (the chain, Checks, the report's parts, the any-data check) reads it."""
import json
import os

import numpy as np
from fastapi.testclient import TestClient

from app.main import app
from app.store import store
from svcore import names as nm
from svcore import reportparts as rp


def _csv(path, n=400):
    t = np.arange(n) * 0.02
    cmd = np.where(t > 2, 10.0, 0.0)
    resp = np.convolve(cmd, np.ones(10) / 10, mode="full")[:n]
    with open(path, "w", newline="\n") as f:
        f.write("time,cmd_roll_rate,RATE.R,ATT.DesYaw,ATT.Yaw,Alt\n")
        for i in range(n):
            f.write(f"{t[i]:.3f},{cmd[i]:.4f},{resp[i]:.4f},{cmd[i]:.4f},{resp[i]:.4f},{np.sin(t[i]) * 30 + 100:.4f}\n")


def test_apply_adds_named_pairs_and_leaves_out_what_is_not_one():
    ids = ["a/cmd", "a/resp", "a/X.Des", "a/X", "b/cmd", "b/resp"]
    guessed = [{"setpoint": "a/X.Des", "measured": "a/X"}, {"setpoint": "a/cmd", "measured": "a/X"}]
    out = nm.apply(guessed, ids, {"a": {"pairs": [("cmd", "resp")], "notPairs": [("X.Des", "X")]}})
    assert out == [{"setpoint": "a/cmd", "measured": "a/resp", "by": "names"}]     # the named pair wins over a guess
    assert nm.apply(guessed, ids, {}) == guessed
    assert nm.apply([], ["a/cmd"], {"a": {"pairs": [("cmd", "gone")]}}) == []      # a name the file has not: nothing


def test_the_file_beside_a_recording_corrects_every_pair_finder(tmp_path):
    rec = str(tmp_path / "flight.csv")
    _csv(rec)
    c = TestClient(app)
    rid = c.post("/api/files/open", json={"paths": [rec]}).json()["opened"][0]["id"]
    try:
        d = c.get(f"/api/runs/{rid}/names").json()
        assert d["file"] is None and d["canKeep"] and d["wouldWrite"].endswith("flight.names.json")
        assert [(p["setpoint"], p["measured"], p["by"]) for p in d["found"]] == [("ATT.DesYaw", "ATT.Yaw", "guess")]
        # the user's two corrections: a pair the names do not tell, a guessed one that is not a pair
        d = c.put(f"/api/runs/{rid}/names", json={"pairs": [["cmd_roll_rate", "RATE.R"]], "notPairs": [["ATT.DesYaw", "ATT.Yaw"]]}).json()
        assert d["own"] and d["file"].endswith("flight.names.json")
        assert [(p["setpoint"], p["measured"], p["by"]) for p in d["found"]] == [("cmd_roll_rate", "RATE.R", "names")]
        with open(d["file"], encoding="utf-8") as f:
            assert json.load(f)["kind"] == "signalviewer.names"
        # the server's other finders: the chain's loops, the report's pairs, the run's info for the page
        ids = [f"{rid}/{n}" for n in ("cmd_roll_rate", "RATE.R", "ATT.DesYaw", "ATT.Yaw")]
        assert rp.setpoint_pairs(ids) == [{"setpoint": f"{rid}/cmd_roll_rate", "measured": f"{rid}/RATE.R", "by": "names"}]
        from svcore import chain
        loops = chain.plan(ids)["loops"]
        assert [(x["setpoint"], x["measured"]) for x in loops] == [(f"{rid}/cmd_roll_rate", f"{rid}/RATE.R")]
        info = next(r for r in c.get("/api/runs").json() if r["id"] == rid)
        assert info["names"]["pairs"] == [["cmd_roll_rate", "RATE.R"]]
        # the any-data check judges the named pair's step (it found none by the names alone)
        h = c.get(f"/api/runs/{rid}/health").json()
        assert any("cmd_roll_rate" in json.dumps(f) for f in h["findings"]), h["findings"]
        # a broken file is said, and not used
        with open(d["file"], "w", encoding="utf-8") as f:
            f.write('{"pairs": "cmd_roll_rate"}')
        d = c.get(f"/api/runs/{rid}/names").json()
        assert "must be a list" in d["error"] and [p["by"] for p in d["found"]] == ["guess"]
        # removed: guessed again
        d = c.delete(f"/api/runs/{rid}/names").json()
        assert d["file"] is None and not os.path.exists(str(tmp_path / "flight.names.json"))
    finally:
        c.delete(f"/api/runs/{rid}")


def test_a_folders_file_and_unknown_fields_are_kept(tmp_path):
    rec = str(tmp_path / "a.csv")
    _csv(rec)
    folder = tmp_path / "names.json"
    folder.write_text(json.dumps({"pairs": [["cmd_roll_rate", "RATE.R"]], "roles": {"x": "truth"}}), encoding="utf-8")
    assert nm.file_for(rec) == str(folder)
    nm.save(str(folder), [["cmd_roll_rate", "RATE.R"]], [["ATT.DesYaw", "ATT.Yaw"]])
    d = json.loads(folder.read_text(encoding="utf-8"))
    assert d["roles"] == {"x": "truth"} and d["notPairs"] == [["ATT.DesYaw", "ATT.Yaw"]]   # a newer app's field kept
    assert nm.resolve(rec)["notPairs"] == [("ATT.DesYaw", "ATT.Yaw")]


def test_a_signal_left_out_or_named_a_state(tmp_path):
    """REV-S3 roles: `ignore` leaves a signal out of everything found (pairs, the chain); `states` makes it a state
    (under the session's own *Read as*), so it is in no loop either."""
    rec = str(tmp_path / "roles.csv")
    _csv(rec)
    c = TestClient(app)
    rid = c.post("/api/files/open", json={"paths": [rec]}).json()["opened"][0]["id"]
    try:
        ids = [f"{rid}/{n}" for n in ("cmd_roll_rate", "RATE.R", "ATT.DesYaw", "ATT.Yaw")]
        assert store.is_discrete(f"{rid}/Alt") is False
        d = c.put(f"/api/runs/{rid}/names", json={"pairs": [["cmd_roll_rate", "RATE.R"]], "ignore": ["RATE.R"],
                                                   "states": ["Alt"]}).json()
        assert d["ignore"] == ["RATE.R"] and d["states"] == ["Alt"]
        assert [(f["setpoint"], f["measured"]) for f in d["found"]] == [("ATT.DesYaw", "ATT.Yaw")]
        assert [p["measured"] for p in rp.setpoint_pairs(ids + [f"{rid}/Alt"])] == [f"{rid}/ATT.Yaw"]
        from svcore import chain
        used = json.dumps(chain.plan(ids + [f"{rid}/Alt"]))
        assert "RATE.R" not in used and f"{rid}/Alt\"" not in used.split('"states"')[0]
        assert store.is_discrete(f"{rid}/Alt") is True
        info = next(r for r in c.get("/api/runs").json() if r["id"] == rid)
        assert next(s for s in info["signals"] if s["name"] == "Alt")["discrete"] is True
        store.read_as["Alt"] = "number"                 # the session's own choice wins
        try:
            assert store.is_discrete(f"{rid}/Alt") is False
        finally:
            store.read_as.pop("Alt", None)
    finally:
        c.delete(f"/api/runs/{rid}")


def test_a_finding_set_aside_is_counted_apart_here_or_always(tmp_path):
    # OR-N2: *Not a problem here* / *Never for this signal* - kept in the names file, counted apart by the check and
    # the report, taken back by *Bring back*
    rec = str(tmp_path / "flight.csv")
    t = np.arange(0, 60, 0.01)
    a = np.sin(t)
    a[3000:3500] = np.nan                                        # missing values: a warning on A
    with open(rec, "w", newline="\n") as f:
        f.write("Time,A,B\n" + "".join(f"{t[k]:.2f},{'' if np.isnan(a[k]) else a[k]:.4},{np.cos(t[k]):.4f}\n".replace("nan", "")
                                        for k in range(len(t))))
    c = TestClient(app)
    rid = c.post("/api/files/open", json={"paths": [rec]}).json()["opened"][0]["id"]
    try:
        h = c.get(f"/api/runs/{rid}/health").json()
        f = next(x for x in h["findings"] if x["level"] != "ok" and x["signals"])
        n = h["errors"] + h["warnings"]
        assert c.post(f"/api/runs/{rid}/names/aside", json={"code": f["code"], "signals": f["signals"], "here": True}).status_code == 200
        h2 = c.get(f"/api/runs/{rid}/health").json()
        assert h2["errors"] + h2["warnings"] == n - 1 and [x["aside"] for x in h2["setAside"]] == ["here"]
        d = json.loads((tmp_path / "flight.names.json").read_text(encoding="utf-8"))
        assert d["setAside"] == [{"code": f["code"], "signals": f["signals"], "file": "flight.csv"}]
        from app.reportparts import expand_all
        md = expand_all(store, "⟦0⟧", [{"kind": "part", "part": "health", "arg": "", "opts": [], "runs": [rid]}], "en")[0]
        assert "1 finding set aside as not a problem (the names file)" in md
        # "here" holds for this recording only; "always" for any recording reading the file
        other = tmp_path / "other.csv"
        other.write_bytes(open(rec, "rb").read())
        assert nm.aside_matches(d["setAside"][0], f, str(other)) is False
        assert nm.aside_matches({"code": f["code"], "signals": f["signals"]}, f, str(other)) is True
        c.post(f"/api/runs/{rid}/names/aside", json={"code": f["code"], "signals": f["signals"], "here": True, "remove": True})
        h3 = c.get(f"/api/runs/{rid}/health").json()
        assert h3["errors"] + h3["warnings"] == n and h3["setAside"] == []
        assert "setAside" not in json.loads((tmp_path / "flight.names.json").read_text(encoding="utf-8"))
    finally:
        c.delete(f"/api/runs/{rid}")


def test_objects_and_roles_from_the_names_file(tmp_path):
    # REV-S3: an object the names do not tell, kept by its signals' names; a found object's class set by the file
    rec = str(tmp_path / "drive.csv")
    t = np.arange(0, 20, 0.1)
    with open(rec, "w", newline="\n") as f:
        f.write("Time,gps_lat,gps_lon,gps_alt,SIM.Lat,SIM.Lng,SIM.Alt\n" + "".join(
            f"{x:.1f},{32 + x * 1e-4:.6f},{35 + x * 1e-4:.6f},{100 + x:.2f},{32 + x * 1e-4:.6f},{35 + x * 1e-4:.6f},{100 + x:.2f}\n" for x in t))
    c = TestClient(app)
    rid = c.post("/api/files/open", json={"paths": [rec]}).json()["opened"][0]["id"]
    try:
        names = lambda: [o["name"] for o in c.post("/api/objects/detect", json={"runs": [rid]}).json()["files"][0]["objects"]]
        assert "Truck" not in names()
        d = c.post(f"/api/runs/{rid}/names/object", json={"object": {"name": "Truck", "lat": "gps_lat", "lon": "gps_lon", "alt": "gps_alt",
                                                                        "cls": "receiver"}}).json()
        assert d["objects"] == [{"name": "Truck", "cls": "receiver", "lat": "gps_lat", "lon": "gps_lon", "alt": "gps_alt"}]
        objs = c.post("/api/objects/detect", json={"runs": [rid]}).json()["files"][0]["objects"]
        truck = next(o for o in objs if o["name"] == "Truck")
        assert truck["by"] == "names" and truck["cls"] == "receiver" and truck["picks"]["alt"]["name"] == "gps_alt"
        sim = next(o for o in objs if o["name"] == "SIM")
        assert sim["cls"] == "truth"
        body = json.loads((tmp_path / "drive.names.json").read_text(encoding="utf-8"))
        body["roles"] = {"SIM": "navigation"}
        (tmp_path / "drive.names.json").write_text(json.dumps(body), encoding="utf-8")
        objs = c.post("/api/objects/detect", json={"runs": [rid]}).json()["files"][0]["objects"]
        assert next(o for o in objs if o["name"] == "SIM")["cls"] == "navigation"
        c.post(f"/api/runs/{rid}/names/object", json={"object": {"name": "Truck"}, "remove": True})
        assert "Truck" not in names()
    finally:
        c.delete(f"/api/runs/{rid}")
