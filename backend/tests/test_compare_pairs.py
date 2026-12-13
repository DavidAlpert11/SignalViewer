"""M2 (student review): Compare pairs a simulation's y with a measurement's pitch_deg (by hand, kept in the
tolerances as {"as": ...}, with a gain); time vectors are not listed as signals."""
import numpy as np
from fastapi.testclient import TestClient


def test_pair_signals_named_differently(tmp_path):
    from app.main import app
    c = TestClient(app)
    t = np.arange(0, 5, 0.01)
    y = 1 - np.exp(-2 * t)
    np.savetxt(tmp_path / "sim.csv", np.c_[t, t, y], delimiter=",", header="time,tout,y", comments="")
    np.savetxt(tmp_path / "meas.csv", np.c_[t, 30 * y], delimiter=",", header="time,pitch_deg", comments="")
    opened = c.post("/api/files/open", json={"paths": [str(tmp_path / "sim.csv"), str(tmp_path / "meas.csv")]}).json()["opened"]
    a, b = opened[0]["id"], opened[1]["id"]
    plain = c.post("/api/compare/all", json={"runs": [a, b], "baselineRun": a}).json()["signals"]
    assert not [r for r in plain if r["name"] in ("tout", "time")]          # time vectors are not compared
    tol = {"default": {"pct": 1}, "signals": {"y": {"as": "pitch_deg", "gain": 1 / 30}}}
    rows = c.post("/api/compare/all", json={"runs": [a, b], "baselineRun": a, "tolerances": tol}).json()["signals"]
    row = next(r for r in rows if r["name"] == "y")
    assert row["sigs"] == {a: "y", b: "pitch_deg"} and row["paired"] == {b: "pitch_deg"}
    assert row["pass"] is True and row["matchPct"] > 99
