"""MT4: Help ▸ Name your signals ▸ Make this recording - the recording built part by part, and the app finds in it what
was asked for (objects by posx / posy / posz too)."""
import csv
import os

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
