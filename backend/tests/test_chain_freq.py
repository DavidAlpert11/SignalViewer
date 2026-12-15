"""GN7: frequency sweeps - svcore/chain_freq.py and chain.sweeps on a known loop"""
import numpy as np
from scipy import signal as sg

from svcore import chain as ch
from svcore import chain_freq as cf

FS = 100
T = np.arange(0, 90, 1 / FS)


def chirp(f0=0.3, f1=8.0, t0=10.0, t1=70.0):
    x = np.zeros_like(T)
    k = (T >= t0) & (T < t1)
    d = t1 - t0
    x[k] = np.sin(2 * np.pi * f0 * d / np.log(f1 / f0) * (np.exp((T[k] - t0) / d * np.log(f1 / f0)) - 1))
    return x


def loop(x, wn_hz=2.0, z=0.5, tau=0.0):
    wn = 2 * np.pi * wn_hz
    _, y, _ = sg.lsim(([wn ** 2], [1, 2 * z * wn, wn ** 2]), x, T)
    return np.interp(T - tau, T, y) + np.random.default_rng(0).normal(0, 0.005, len(T))


def test_a_chirp_is_found_and_a_sine_or_noise_is_not():
    c = cf.find_chirps(T, 0.2 * T + chirp())
    assert len(c) == 1 and abs(c[0]["t0"] - 10) < 1 and abs(c[0]["f0"] - 0.3) < 0.1 and abs(c[0]["f1"] - 8) < 1.5
    assert cf.find_chirps(T, np.sin(2 * np.pi * 0.5 * T)) == []
    assert cf.find_chirps(T, np.random.default_rng(2).normal(0, 1, len(T))) == []


def test_a_pure_delay_and_its_gain():
    x = chirp()
    k = (T >= 10) & (T < 70)
    r = cf.frf(T[k], x[k], 2 * np.interp(T[k] - 0.04, T, x), 0.3, 8)
    assert np.allclose(r["gain"][:-3], 20 * np.log10(2), atol=0.3)
    assert abs(cf.delay(r, 0.6) - 0.04) < 0.01


def test_second_order_loop_bandwidth_margins_and_peaking():
    x = chirp()
    k = (T >= 10) & (T < 70)
    r = cf.frf(T[k], x[k], loop(x)[k], 0.3, 8)
    bw = cf.bandwidth(r, 0.6)
    assert abs(bw["g0"]) < 0.5 and 1.8 < bw["f"] < 2.8          # ζ 0.5: about 1.27 ωn
    assert cf.resonances(r, 0.6, 6) == []
    peaky = cf.frf(T[k], x[k], loop(x, z=0.1)[k], 0.3, 8)
    res = cf.resonances(peaky, 0.6, 6)
    assert res and abs(res[0]["f"] - 2.0) < 0.3
    m = cf.margins(cf.frf(T[k], x[k], loop(x, z=0.3, tau=0.05)[k], 0.3, 8), 0.6)
    assert m["pm"] is not None and m["pm"] < 45


def test_repeatability_and_the_plan():
    x = chirp()
    k = (T >= 10) & (T < 70)
    a = cf.frf(T[k], x[k], loop(x)[k], 0.3, 8)
    b = cf.frf(T[k], x[k], 1.6 * loop(x)[k], 0.3, 8)
    assert cf.repeat(a, a, 0.6)["gain"] < 0.01 and cf.repeat(a, b, 0.6)["gain"] > 3
    assert cf.plan_vs_done({"f0": 0.3, "f1": 8, "dur": 60}, {"f0": 0.31, "f1": 5.0, "dur": 60}) == ["f1"]


def _plan(sp, meas):
    sig = {"r/ctrl.p_cmd": (T, sp), "r/ctrl.p": (T, meas)}
    p = {"loops": [{"setpoint": "r/ctrl.p_cmd", "measured": "r/ctrl.p", "kind": "rate", "layer": "control", "name": "ctrl.p"}]}
    return ch.sweeps(p, sig.__getitem__, list(sig), ch.options({}))


def test_sweeps_in_a_loop_command():
    x = 10 * chirp()
    out = _plan(x, loop(x, z=0.3, tau=0.05))
    el = out["control"][0]
    assert el["element"] == "sweep ctrl.p_cmd → ctrl.p" and el["why"][0][0] == "sweepOk"
    assert el["status"] == "limit" and any(c == "sweepMargin" for c, _ in el["why"])
    assert el["numbers"]["bw"]["f"] > 1


def test_no_sweep_finds_nothing():
    x = 5 * np.sin(2 * np.pi * 0.2 * T)
    assert _plan(x, loop(x)) == {}


def test_ardupilot_system_id():
    x = 10 * chirp(1.0, 10.0, 20.0, 60.0)
    f = np.where((T >= 20) & (T < 60), 1.0 + 9.0 * (T - 20) / 40, 0.0)
    sig = {"r/SIDD.Targ": (T, x), "r/SIDD.F": (T, f), "r/SIDD.Gx": (T, loop(x, 3.0, 0.7)),
           "r/SIDS.Ax": (T[:5], np.full(5, 4.0)), "r/SIDS.FSt": (T[:5], np.full(5, 1.0)), "r/SIDS.FSp": (T[:5], np.full(5, 15.0)),
           "r/SIDS.TR": (T[:5], np.full(5, 40.0))}
    out = ch.sweeps({"loops": []}, sig.__getitem__, list(sig), ch.options({}))
    el = out["control"][0]
    assert el["element"] == "sweep SIDD.Targ → SIDD.Gx"
    assert any(c == "sweepPlan" and "f1" in v["items"] for c, v in el["why"])      # planned to 15 Hz, swept to 10
