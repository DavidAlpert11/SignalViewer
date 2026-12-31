"""M1 (student review): step-response numbers like MATLAB's stepinfo, measured from the step."""
import numpy as np
import pytest

from svcore.requirements import RequirementError
from svcore.stepinfo import command_jump, detect_onset, onset, step_info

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


def _so(z, wn, tau):
    wd, tau = wn * np.sqrt(1 - z * z), np.maximum(tau, 0.0)
    return 1 - np.exp(-z * wn * tau) * (np.cos(wd * tau) + z / np.sqrt(1 - z * z) * np.sin(wd * tau))


@pytest.mark.parametrize("z", [0.1, 0.3, 0.5, 0.7])
@pytest.mark.parametrize("wn", [2.0, 10.0])
@pytest.mark.parametrize("fs", [100.0, 1000.0])
def test_without_a_command_times_are_from_the_onset(z, wn, fs):
    """ACCURACY row 7: the onset was taken 2 % of the step up - peak and settling times came out short."""
    end = 12.0 / (z * wn)
    t = np.arange(int((1.0 + end) * fs) + 1) / fs
    r = step_info(t, 2.0 + 5.0 * _so(z, wn, t - 1.0))
    tau = np.arange(0, end, 1e-5)
    settle = tau[np.flatnonzero(np.abs(_so(z, wn, tau) - 1) > 0.02)[-1]]
    for got, ref in ((r["peakTime"], np.pi / (wn * np.sqrt(1 - z * z))), (r["settlingTime"], settle)):
        assert got == pytest.approx(ref, abs=max(0.01 * ref, 1 / fs))


@pytest.mark.parametrize("noise", [0.01, 0.03])
def test_with_noise_the_onset_is_no_worse_than_the_first_move_seen(noise):
    for seed, (z, wn, fs) in enumerate([(0.1, 2, 100), (0.3, 10, 1000), (0.5, 2, 1000), (0.7, 10, 100)]):
        t = np.arange(int((1.0 + 12.0 / (z * wn)) * fs) + 1) / fs
        y = 2.0 + 5.0 * _so(z, wn, t - 1.0) + 5.0 * noise * np.random.default_rng(seed).standard_normal(len(t))
        err = abs(onset(t, y) - 1.0)
        assert err <= abs(detect_onset(t, y) - 1.0) and err * wn < 0.25


def test_a_jump_or_a_ramp_keeps_the_moment_it_is_seen_to_move():
    t = np.arange(0, 10, 0.01)
    for y in ((t >= 2).astype(float), np.clip((t - 2) / 2, 0, 1)):
        assert onset(t, y) == detect_onset(t, y)


def test_the_onset_is_where_the_response_has_left_by_two_percent():
    """a slow straight rise from 1 s: seen to move 2 % of the step later, not when it is well on its way"""
    t = np.arange(0, 10, 0.01)
    y = np.clip((t - 1.0) / 4.0, 0.0, 1.0)                                   # 2 % of the step at 1.08 s
    assert detect_onset(t, y) == pytest.approx(1.08, abs=0.011)
