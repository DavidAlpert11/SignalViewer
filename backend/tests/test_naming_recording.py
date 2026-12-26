"""MT4: Help ▸ Name your signals ▸ Make this recording - the recording built part by part, and the app finds in it what
was asked for (objects by posx / posy / posz too)."""
import csv
import os

import pytest
from svcore import objects
from svcore.example_data import make_automations_example as auto


def _header(path):
    with open(path, newline="") as fh:
        return next(csv.reader(fh))


def test_default_parts_are_the_example_recording(tmp_path):
    p = auto.build(str(tmp_path / "a.csv"))
    ex = os.path.join(auto.REPO_EXAMPLES, "automations", "platform_run.csv")
    with open(p, "rb") as a, open(ex, "rb") as b:
        assert a.read() == b.read()


def test_only_the_parts_asked_for(tmp_path):
    p = auto.build(str(tmp_path / "b.csv"), ["pairs", "states"])
    assert _header(p) == ["time", "mode", "ctrl.roll_cmd", "ctrl.roll", "ctrl.alt_cmd", "ctrl.alt", "ctrl.speed_cmd", "ctrl.speed"]


def test_objects_by_posx_found_with_their_origin(tmp_path):
    p = auto.build(str(tmp_path / "c.csv"), ["objects", "truthnav"], "xyz")
    cols = _header(p)
    assert "6dof.posx" in cols and "ins.posz" in cols and "origin.lat" in cols and "6dof.vel.n" in cols
    found = objects.detect([(f"r/{c}", c) for c in cols], "r", "c.csv")["candidates"]
    by = {c["prefix"]: c for c in found}
    assert by["6dof"]["pos"] == "ned" and by["6dof"]["frameGuess"] and objects.addable(by["6dof"])
    assert by["ins"]["origin"]["via"] == "origin"


def test_bytes_one_message_a_row(tmp_path):
    p = auto.build(str(tmp_path / "d.csv"), ["bytes"])
    with open(p, newline="") as fh:
        rows = list(csv.reader(fh))
    assert rows[0] == ["time"] + [f"byte_{i}" for i in range(8)]
    b = [int(x) for x in rows[5][1:]]
    assert b[0] == 0xA5 and b[7] == sum(b[:7]) & 0xFF


def test_endpoint_writes_and_envelope_makes_three(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.routes import fs
    client = TestClient(app)
    monkeypatch.setattr(fs, "NAMED_DIR", str(tmp_path))
    r = client.post("/api/naming/recording", json={"parts": ["states", "envelope"], "position": "lla"})
    assert r.status_code == 200
    paths = r.json()["paths"]
    assert len(paths) == 3 and all(os.path.isfile(x) for x in paths)
    assert client.post("/api/naming/recording", json={"parts": [], "position": "lla"}).status_code == 400
    assert client.post("/api/naming/recording", json={"parts": ["states"], "position": "polar"}).status_code == 400


def test_columns_are_the_apps_header():
    """frontend/src/found.test.ts checks the app's namingHeader() against the same two strings"""
    import re
    src = open(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "src", "found.test.ts"), encoding="utf-8").read()
    want = re.findall(r'toBe\("(time,[^"]*)"\)', src)
    assert ",".join(auto.columns(auto.DEFAULT_PARTS)) in want
    assert ",".join(auto.columns(["objects", "truthnav", "bytes", "states"], "xyz")) in want
    assert ",".join(auto.columns(auto.END_TO_END)) in want                           # N16: the chain end to end


def test_posx_frame_by_its_values():
    """N1: posx / posy / posz - about the Earth's radius is ECEF (no origin needed), z mostly above 0 is ENU, else NED"""
    import numpy as np
    from svcore.objects import guess_frame, resolve_frames
    n = np.linspace(0, 100, 50)
    assert guess_frame(4.4e6 + n, 3.1e6 + n, 3.4e6 + n) == "ecef"
    assert guess_frame(n, n, -50 - n) == "ned"
    assert guess_frame(n, n, 50 + n) == "enu"
    assert guess_frame([], [], []) is None
    cols = ["posx", "posy", "posz"]
    c = objects.detect([(f"r/{x}", x) for x in cols], "r", "e.csv")["candidates"][0]
    assert c["frameGuess"] and not objects.addable(c)                   # no origin: local can't be placed
    vals = {"r/posx": 4.4e6 + n, "r/posy": 3.1e6 + n, "r/posz": 3.4e6 + n}
    e = resolve_frames([c], lambda sid: (n, vals[sid]))[0]
    assert e["pos"] == "ecef" and e["frameBy"] == "values" and objects.addable(e)


def test_an_ecef_recording_is_found_as_ecef(tmp_path):
    """N1: the builder's posx / posy / posz from the Earth's centre - no origin, ECEF by the values, added as it is"""
    import numpy as np
    from svcore.objects import resolve_frames
    p = auto.build(str(tmp_path / "e.csv"), ["objects"], "ecef")
    with open(p, newline="") as fh:
        rows = list(csv.reader(fh))
    cols, data = rows[0], np.array(rows[1:], dtype=float)
    c = objects.detect([(f"r/{x}", x) for x in cols], "r", "e.csv")["candidates"][0]
    e = resolve_frames([c], lambda sid: (data[:, 0], data[:, cols.index(sid[2:])]))[0]
    assert "origin.lat" not in cols and e["pos"] == "ecef" and objects.addable(e)


def test_the_quaternion_part_gives_back_the_angles(tmp_path):
    """N3: the builder's ahrs.q* are the flight's roll / pitch / yaw - the formulas q2roll / q2pitch / q2yaw undo them"""
    import numpy as np
    from svcore.analysis import compute
    p = auto.build(str(tmp_path / "q.csv"), ["objects", "angles"])
    with open(p, newline="") as fh:
        rows = list(csv.reader(fh))
    cols, data = rows[0], np.array(rows[1:], dtype=float)
    q = [data[:, cols.index(f"ahrs.{k}")] for k in ("qw", "qx", "qy", "qz")]
    t = data[:, 0]
    for a in ("roll", "pitch", "yaw"):
        got = compute("expr", [(t, x) for x in q], {"expr": f"q2{a}(v0, v1, v2, v3)"})[1]
        want = data[:, cols.index(f"6dof.att.{a}")]
        d = (got - want + 180) % 360 - 180
        assert np.nanmax(np.abs(d)) < 1e-3, a


def test_poor_tracking_stretches():
    """N4: a response that follows its command (with a steady lag) is not flagged; one that stops following is - once"""
    import numpy as np
    from svcore.reportparts import poor_tracking
    t = np.arange(0, 60, 0.05)
    cmd = np.where((t // 10) % 2 == 0, 10.0, -10.0)
    good = np.interp(t - 0.3, t, cmd)                                     # 0.3 s late, nothing else
    bad = good.copy()
    bad[(t > 30) & (t < 34)] = 0.0                                        # 4 s where it does not follow
    assert poor_tracking((t, cmd), (t, good))["spans"] == []
    r = poor_tracking((t, cmd), (t, bad))
    assert len(r["spans"]) == 1
    s = r["spans"][0]
    assert 29.9 <= s["t0"] <= 30.5 and 33.5 <= s["t1"] <= 34.1 and s["peak"] > 9


def test_poor_tracking_endpoint(tmp_path):
    import numpy as np
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store
    from svcore.csv_loader import load_csv
    t = np.arange(0, 20, 0.1)
    p = tmp_path / "trk.csv"
    with open(p, "w") as f:
        f.write("time,roll_cmd,roll\n")
        for x in t:
            f.write(f"{x:.1f},{5.0 if x < 10 else -5.0},{5.0 if x < 14 else -5.0}\n")
    client = TestClient(app)
    rid = store.add_pushed("trk", load_csv(str(p), [str(p)]))[0].id
    try:
        r = client.post("/api/tracking/poor", json={"pairs": [[f"{rid}/roll_cmd", f"{rid}/roll"]]}).json()["results"][0]
        assert len(r["spans"]) == 1 and 9.9 <= r["spans"][0]["t0"] <= 10.2
    finally:
        store.remove(rid)


def test_a_loop_not_in_control_is_told_from_an_error():
    """N6: in MANUAL the response goes its own way (another channel) - "inactive", by the mode; a frozen command too"""
    import numpy as np
    from svcore.reportparts import poor_tracking
    t = np.arange(0, 90, 0.05)
    cmd = 10 * np.sin(t / 3)
    resp = np.interp(t - 0.2, t, cmd)
    manual = (t >= 30) & (t < 60)
    resp[manual] = 25 * np.sin(t[manual] / 1.3)                          # flown by hand: nothing to do with the command
    resp[(t > 75) & (t < 79)] += 8                                        # a real error in AUTO
    modes = (np.array([0.0, 30.0, 60.0]), ["AUTO", "MANUAL", "AUTO"])
    r = poor_tracking((t, cmd), (t, resp), modes=modes)
    st = {(s["status"], s.get("mode")) for s in r["spans"]}
    assert ("inactive", "MANUAL") in st and ("error", "AUTO") in st
    assert [m["mode"] for m in r["modes"] if m["inactive"]] == ["MANUAL"]
    frozen = np.where(t < 40, cmd, cmd[np.searchsorted(t, 40)])          # the command left where it was
    resp2 = np.interp(t - 0.2, t, cmd)
    r2 = poor_tracking((t, frozen), (t, resp2))
    assert r2["spans"] and all(s["status"] == "inactive" and s["why"] == "frozen" for s in r2["spans"])


def test_a_held_command_the_loop_works_towards_stays_an_error():
    """N6: a climb to a new height that takes long (the error closes) or an oscillation around the command is the loop's
    own error - not "inactive"."""
    import numpy as np
    from svcore.reportparts import poor_tracking
    t = np.arange(0, 120, 0.05)
    cmd = np.where(t < 10, 20.0, 150.0)
    climb = np.minimum(150.0, 20 + np.maximum(0, t - 10) * 2.0)            # 65 s to get there
    assert all(s["status"] == "error" for s in poor_tracking((t, cmd), (t, climb))["spans"])
    osc = 150 + np.where(t > 10, 30 * np.sin(t * 2), 0) - np.where(t < 10, 130, 0)
    assert all(s["status"] == "error" for s in poor_tracking((t, cmd), (t, osc))["spans"])


def test_every_part_together(tmp_path):
    """the builder's parts all at once (guidance's waypoint and the aim's waypoint once shared a name)"""
    p = auto.build(str(tmp_path / "all.csv"), auto.PARTS, "lla")
    assert len(_header(p)) == len(auto.columns(auto.PARTS))


def test_poor_tracking_noise_floor_marks_only_the_real_stretches():
    """a threshold (10 % of the command's span) below the pair's own noise must not flag the whole run: the three
    ~0.8 s gusts of examples/investigate/heavy_payload.csv are what is marked"""
    import numpy as np
    from pathlib import Path
    from svcore.reportparts import poor_tracking
    rows = (Path(__file__).resolve().parents[2] / "examples/investigate/heavy_payload.csv").read_text().splitlines()
    hdr = rows[0].split(",")
    data = [r.split(",") for r in rows[1:]]
    t = np.array([float(r[0]) for r in data])
    cmd = np.array([float(r[hdr.index("DesRoll")]) for r in data])
    roll = np.array([float(r[hdr.index("Roll")]) for r in data])
    r = poor_tracking((t, cmd), (t, roll), "Roll", min_s=0.5)
    assert r["threshold"] > 0.4
    assert len(r["spans"]) == 3
    for s, g in zip(r["spans"], (38.46, 63.46, 91.46)):
        assert abs(s["t0"] - g) < 0.3 and s["t1"] - s["t0"] < 1.5


@pytest.mark.parametrize("name", ["6dof", "6DOF", "sixdof", "SixDOF", "six_dof", "sim.sixdof"])
def test_the_model_is_the_truth_under_each_of_its_names(name):
    """WA-1 (owner, 2026-12-24: "the 6dof model may also be called sixdof in a recording")"""
    ids = [f"r/{name}.{x}" for x in ("lat", "lon", "alt", "att.roll", "att.pitch", "att.yaw")] + [f"r/ins.{x}" for x in ("lat", "lon", "alt")]
    det = objects.detect([(i, i[2:]) for i in ids], "r", "r")
    assert [c["cls"] for c in det["candidates"] if c["name"] != "ins"] == ["truth"]
