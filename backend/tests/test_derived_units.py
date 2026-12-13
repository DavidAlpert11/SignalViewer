"""M3 (student review): a made signal carries the unit that follows from its sources."""
import numpy as np
import pytest
from fastapi.testclient import TestClient

from svcore.derived_units import infer_unit


@pytest.mark.parametrize("op,params,units,want", [
    ("expr", {"expr": "v0 * pi / 180"}, ["deg"], "rad"),
    ("expr", {"expr": "rad(v0)"}, [None], "rad"),
    ("expr", {"expr": "v0 * 180 / pi"}, ["rad"], "deg"),
    ("expr", {"expr": "v0 - v1 / 30"}, ["m", "m"], "m"),
    ("expr", {"expr": "lowpass(v0, 5) * 2"}, ["m/s"], "m/s"),
    ("expr", {"expr": "v0 * v1"}, ["m", "m"], None),
    ("expr", {"expr": "deriv(v0)"}, ["m/s"], "m/s²"),
    ("derivative", {}, ["m"], "m/s"),
    ("integral", {}, ["m/s"], "m"),
    ("sub", {}, ["V", "V"], "V"),
    ("sub", {}, ["V", "A"], None),
    ("abs", {}, [None], None),
])
def test_infer_unit(op, params, units, want):
    assert infer_unit(op, params, units) == want


def test_create_with_unit(tmp_path):
    from app.main import app
    c = TestClient(app)
    p = tmp_path / "m.csv"
    t = np.arange(0, 1, 0.1)
    np.savetxt(p, np.c_[t, t * 10], delimiter=",", header="t [s],pitch [deg]", comments="")
    rid = c.post("/api/files/open", json={"paths": [str(p)]}).json()["opened"][0]["id"]
    src = f"{rid}/pitch [deg]"
    auto = c.post("/api/derived", json={"op": "expr", "sources": [src], "params": {"expr": "v0 * pi / 180"},
                                        "name": "pitch_rad", "unit": "auto"}).json()
    assert auto["name"] == "pitch_rad [rad]"
    given = c.post("/api/derived", json={"op": "expr", "sources": [src], "params": {"expr": "v0 * 2"},
                                         "name": "twice", "unit": "m/s"}).json()
    assert given["name"] == "twice [m∕s]"
    kept = c.post("/api/derived", json={"op": "expr", "sources": [src], "params": {"expr": "v0 * 2"},
                                        "name": "plain"}).json()
    assert kept["name"] == "plain"                       # a caller's name without unit= is kept exactly
    none = c.post("/api/derived", json={"op": "abs", "sources": [src], "unit": ""}).json()
    assert "[" not in none["name"].replace(src.split("/", 1)[1], "")
