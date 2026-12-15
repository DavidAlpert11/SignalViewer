"""INS1: the IMU integrated alone (no GPS) against the navigation solution - svcore/chain.imu_alone, chain_nav.drift"""
import math
import os

import numpy as np
import pytest

from svcore import chain as ch
from svcore import chain_nav as cn

G = 9.80665
EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "gnc_end_to_end", "mission_run.csv")


def _flight(bias=0.0, spike_at=None, roll=0.0):
    """60 s flying north at 20 m/s, level; an ideal accelerometer (+ a bias on its x axis, + one sample's spike)"""
    t = np.arange(0.0, 60.0, 0.01)
    lat0, lon0 = 32.0, 34.8
    north = 20.0 * t
    sig = {"nav.lat": (t, lat0 + np.degrees(north / 6378137.0)), "nav.lon": (t, np.full_like(t, lon0)), "nav.alt": (t, np.full_like(t, 100.0)),
           "nav.vn": (t, np.full_like(t, 20.0)), "nav.ve": (t, np.zeros_like(t)), "nav.vd": (t, np.zeros_like(t)),
           "nav.roll": (t, np.full_like(t, roll)), "nav.pitch": (t, np.zeros_like(t)), "nav.yaw": (t, np.zeros_like(t)),
           "imu.ax": (t, np.full_like(t, bias)), "imu.ay": (t, np.zeros_like(t)), "imu.az": (t, np.full_like(t, -G))}
    if spike_at is not None:
        ax = sig["imu.ax"][1].copy()
        ax[int(spike_at / 0.01)] += 50.0                 # one sample: 0.5 m/s more, for ever
        sig["imu.ax"] = (t, ax)
    read = lambda i: sig[i]                              # noqa: E731
    imu = {"acc": ["imu.ax", "imu.ay", "imu.az"], "accUnit": "mps2"}
    pos = [read("nav.lat"), read("nav.lon"), read("nav.alt")]
    vel = [read("nav.vn"), read("nav.ve"), read("nav.vd")]
    return ch.imu_alone(read, imu, ["nav.roll", "nav.pitch", "nav.yaw"], pos, vel, 10.0)


def test_a_clean_imu_stays_on_the_solution():
    r = _flight()
    assert r["held"] and r["final"] < 1.0 and abs(r["bias"]) < 1e-3
    assert ch._ins_alone_why(r)[0] == "insAloneHeld"


def test_a_constant_bias_drifts_as_half_b_t_squared():
    r = _flight(bias=0.05)
    at = {x["t"]: x["h"] for x in r["at"]}
    assert at[10.0] == pytest.approx(0.5 * 0.05 * 100, rel=0.05) and at[30.0] == pytest.approx(0.5 * 0.05 * 900, rel=0.05)
    assert r["bias"] == pytest.approx(0.05, rel=0.05) and not r["held"]
    assert r["within"] == pytest.approx(math.sqrt(2 * 10.0 / 0.05), rel=0.05)      # ½·b·t² = 10 m
    assert r["axes"]["N"] > 50 and r["axes"]["E"] < 1.0
    code, v = ch._ins_alone_why(r)
    assert code == "insAlone" and v["ht"] == 30.0          # the recording is just under 60 s


def test_the_needle_one_sample_spike_is_a_velocity_step():
    """one 50 m/s² sample at 20 s (0.5 m/s) - seen as 0.5 m/s · (t - 20) of drift, and in the velocity"""
    r = _flight(spike_at=20.0)
    at = {x["t"]: x["h"] for x in r["at"]}
    assert at[10.0] < 0.2 and at[30.0] == pytest.approx(5.0, rel=0.1)
    assert r["vel"]["N"] == pytest.approx(0.5, rel=0.1)


def test_a_wrong_attitude_is_more_than_any_bias():
    """the attitude rolled 30° that the vehicle was not: gravity leaks into the horizontal - g·sin 30° of 'bias'"""
    r = _flight(roll=30.0)
    assert r["bias"] > 0.5


def test_the_drift_with_too_little():
    assert cn.drift(np.arange(3.0), np.zeros(3), np.zeros(3), np.zeros(3), 10.0) == {"n": 0}


def test_the_example_each_solution_with_its_imu_alone():
    from app.reportparts_chain import run_chain
    from app.store import Store
    st = Store()
    r = run_chain(st, st.open_file(EX).id, series=True)
    els = {e["element"]: e for e in r["stages"]["navigation"]["elements"]}
    assert els["ins · IMU alone"]["status"] == "ok" and els["ekf · IMU alone"]["status"] == "doubt"   # GN8: ekf's roll in radians
    assert "accelerometer's bias" in els["ekf · IMU alone"]["text"]
    assert set(r["_navSeries"]) == {"ins · IMU alone", "ekf · IMU alone"} and "_series" not in els["ins · IMU alone"]
    rh = run_chain(st, st.open_file(EX).id, lang="he")
    assert any(e["label"] == "ekf · IMU לבדו" for e in rh["stages"]["navigation"]["elements"])


def test_the_part_chain_imu():
    """[[chain imu]]: each solution with its IMU alone - the table at 10 / 30 / 60 / 120 s and a plot; a recording whose
    solution has no IMU says what to record"""
    from app.reportparts import expand_all
    from app.store import Store
    st = Store()
    rid = st.open_file(EX).id
    out, extra = expand_all(st, "⟦0⟧", [{"kind": "part", "part": "chain", "arg": "imu", "opts": [], "runs": [rid]}], "en")
    assert "**ins · IMU alone**" in out and "| After (s) | Horizontal (m) | Vertical (m) |" in out and "| 60.0 |" in out
    assert any("horizontal" in k for k in extra)
    he, _ = expand_all(st, "⟦0⟧", [{"kind": "part", "part": "chain", "arg": "imu", "opts": [], "runs": [rid]}], "he")
    assert "**ins · IMU לבדו**" in he and "אחרי (ש')" in he
    other = st.open_file(os.path.join(os.path.dirname(EX), "..", "three_objects.csv")).id
    none, _ = expand_all(st, "⟦0⟧", [{"kind": "part", "part": "chain", "arg": "imu", "opts": [], "runs": [other]}], "en")
    assert "no navigation solution with an IMU" in none
