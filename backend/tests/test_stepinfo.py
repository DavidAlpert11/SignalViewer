"""M1 (student review): step-response numbers like MATLAB's stepinfo, measured from the step."""
import numpy as np
import pytest

from svcore.requirements import RequirementError
from svcore.stepinfo import command_jump, step_info

WN, Z = 4.0, 0.3


def _second_order(t, t_step=1.0):
    wd = WN * np.sqrt(1 - Z ** 2)
    s = np.clip(t - t_step, 0, None)
    y = 1 - np.exp(-Z * WN * s) * (np.cos(wd * s) + Z / np.sqrt(1 - Z ** 2) * np.sin(wd * s))
    return np.where(t >= t_step, y, 0.0)


def test_numbers_match_the_hand_calculation():
    t = np.arange(0, 10, 0.01)
    y, u = _second_order(t), (t >= 1.0).astype(float)
    r = step_info(t, y, step_at=command_jump(t, u), step_source="command")
    assert r["stepAt"] == pytest.approx(1.0)
    assert r["overshootPct"] == pytest.approx(37.2, abs=0.1)
    assert r["settlingTime"] == pytest.approx(2.81, abs=0.02)
    assert r["riseTime"] == pytest.approx(0.33, abs=0.02)
    assert r["peakTime"] == pytest.approx(np.pi / (WN * np.sqrt(1 - Z ** 2)), abs=0.02)
    five = step_info(t, y, step_at=1.0, band_pct=5)
    assert five["settlingTime"] == pytest.approx(2.54, abs=0.02)


def test_detected_step_and_target_in_other_units():
    t = np.arange(0, 10, 0.02)
    rng = np.random.default_rng(1)
    y = 30 * 1.02 * _second_order(t, 1.05) + rng.normal(0, 0.05, len(t))
    r = step_info(t, y, target=30.0)
    assert r["stepSource"] == "detected" and 1.0 <= r["stepAt"] <= 1.15
    assert abs(r["initial"]) < 0.1                      # the median before the step, not one noisy sample
    assert r["ssError"] == pytest.approx(0.6, abs=0.1)
    assert r["overshootPct"] == pytest.approx(37.2 + 2 * 1.372, abs=2)


def test_no_step_says_so():
    t = np.arange(0, 1, 0.01)
    with pytest.raises(RequirementError):
        step_info(t, np.ones_like(t), step_at=0.5)


def test_route_finds_the_command_beside_the_response(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    t = np.arange(0, 10, 0.01)
    p = tmp_path / "step_sim.csv"
    np.savetxt(p, np.c_[t, (t >= 1).astype(float), _second_order(t)], delimiter=",", header="time,u,y", comments="")
    c = TestClient(app)
    rid = c.post("/api/files/open", json={"paths": [str(p)]}).json()["opened"][0]["id"]
    r = c.post("/api/stepinfo", json={"signal": f"{rid}/y"}).json()
    assert r["command"] == f"{rid}/u" and r["stepSource"] == "command"
    assert r["settlingTime"] == pytest.approx(2.81, abs=0.02)
    bad = c.post("/api/stepinfo", json={"signal": f"{rid}/u", "t0": 5, "t1": 6})
    assert bad.status_code == 422 and "Step response" in bad.json()["detail"]
