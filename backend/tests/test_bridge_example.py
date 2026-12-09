"""IN3: the bridge-inspection example - one site file judges a simulation, 12 Monte-Carlo runs and the field test.
The story: the simulation is fine, the Monte-Carlo runs mostly are, the field test is not - while the INS of the field
test believes it photographed everything (svcore/site.py's belief check)."""
import csv
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from svcore import site  # noqa: E402

FOLDER = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "bridge_inspection"))
S = site.load(os.path.join(FOLDER, "site.json"))


def _read(name):
    with open(os.path.join(FOLDER, name), newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return {k: [float(r[k]) if r[k] not in ("", None) and k != "mode" else (None if k != "mode" else r[k]) for r in rows]
            for k in rows[0]}


def _inspect(d, ref, ins=False):
    p = "ins" if ins else ref
    return site.inspect(S, d["time"], d[p + ".lat"], d[p + ".lon"], d[p + ".alt"], yaw=d[p + ".att.yaw"],
                        cam_pitch=d["gimbal.pitch"], shutter=d["cam.shutter"])


def _plausible(d, ref):
    """what the app's end-to-end report finds absurd: a navigation error over 12 m, a truth faster than 6 m/s, an IMU out of range"""
    k = math.radians(1) * 6371008.8
    err = max(math.hypot((a - b) * k, (c - e) * k * math.cos(math.radians(32.4)))
              for a, b, c, e in zip(d["ins.lat"], d[ref + ".lat"], d["ins.lon"], d[ref + ".lon"]))
    assert err <= 12
    assert max(math.hypot(n, e) for n, e in zip(d[ref + ".vel.n"], d[ref + ".vel.e"])) <= 6
    assert max(abs(v) for v in d["imu.acc_x"] + d["imu.acc_y"]) <= 8
    assert all(-15.8 <= v <= -3.8 for v in d["imu.acc_z"])
    assert max(abs(v) for c in ("gyro_x", "gyro_y", "gyro_z") for v in d["imu." + c]) <= math.radians(150)   # rad/s


def test_site_file():
    assert S["name"] == "Bridge inspection"
    assert len(S["points"]) == 32 and len(S["structures"]) == 5
    assert S["sensor"]["range"] == pytest.approx(14)
    assert S["limits"]["collision"] == pytest.approx(0.6)


def test_simulation_covers_and_clears():
    d = _read("sim_run.csv")
    assert "6dof.att.yaw" in d and d["time"][1] - d["time"][0] == pytest.approx(0.1)
    _plausible(d, "6dof")
    r = _inspect(d, "6dof")
    assert r["coverage"] >= 90 and r["seen"] >= 30
    assert r["clearance"]["d"] >= 3


def test_field_test_misses_points_and_nearly_hits_a_pier():
    d = _read("field_test.csv")
    assert "truth.lat" in d and "6dof.lat" not in d
    _plausible(d, "truth")
    r = _inspect(d, "truth")
    assert 70 <= r["coverage"] <= 88
    assert 0.8 <= r["clearance"]["d"] <= 3
    assert r["clearance"]["d"] >= 0.6                      # near an abutment, not a collision
    believed = _inspect(d, "truth", ins=True)
    assert believed["coverage"] >= 94                     # the INS believes it saw what it did not
    assert any(not p["seen"] for p in r["points"])
    assert sum(1 for v in d["gps.lat"] if v is None) > 100  # the GPS is denied under the deck


def test_monte_carlo_runs():
    cov, clear = [], []
    for k in range(1, 13):
        d = _read(f"montecarlo/mc_{k:02d}.csv")
        assert d["time"][1] - d["time"][0] == pytest.approx(0.2)
        assert sum(d["cam.shutter"]) > 50                  # the shutter pulse survives the 5 Hz thinning
        k_ = math.radians(1) * 6371008.8
        assert max(math.hypot((a - b) * k_, (c - e) * k_ * math.cos(math.radians(32.4)))
                   for a, b, c, e in zip(d["ins.lat"], d["6dof.lat"], d["ins.lon"], d["6dof.lon"])) <= 12
        r = _inspect(d, "6dof")
        cov.append(r["coverage"])
        clear.append(r["clearance"]["d"])
    assert 6 <= sum(1 for c in cov if c >= 90) <= 10
    assert min(clear) < 3
    assert sum(1 for c in clear if c < 0.6) <= 1


def test_deterministic():
    from svcore.example_data import make_bridge_inspection as M
    a, b = M.simulate(M.mc_params(3)), M.simulate(M.mc_params(3))
    assert a["t.lat"] == b["t.lat"] and a["gps.lat"] == b["gps.lat"]
