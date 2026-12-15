"""GN2: navigation in full (svcore/chain_nav.py, chain.check_navigation) - signals whose answer is known, a needle, a
SITL-like recording (SIM truth, two EKF lanes in metres from an origin, the published POS) and a filter with nothing
to find."""
import math

import numpy as np
import pytest

from svcore import chain as ch
from svcore import chain_nav as cn
from svcore.analysis import compute
from svcore.objects import detect

R = 6378137.0
LAT0, LON0, ALT0 = 32.0, 35.0, 50.0


def test_stats_and_drift():
    t = np.arange(0, 600, 1.0)
    s = cn.stats(t, 0.5 * t / 60)                     # grows 0.5 m a minute
    assert s["drift"] == pytest.approx(0.5, rel=1e-6) and s["tMax"] == 599


def test_a_sensor_fit_finds_bias_scale_delay_and_noise():
    t = np.arange(0, 100, 0.01)
    ref = 20 * np.sin(t / 3)
    rng = np.random.default_rng(1)
    sens = 1.02 * 20 * np.sin((t - 0.2) / 3) + 0.5 + rng.normal(0, 0.1, len(t))
    f = cn.sensor_fit((t, sens), (t, ref), lag=0.2)
    assert f["scale"] == pytest.approx(1.02, abs=0.005) and f["bias"] == pytest.approx(0.5, abs=0.02)
    assert f["noise"] == pytest.approx(0.1, abs=0.01)


def test_the_specific_force_and_a_magnetometer_heading():
    t = np.arange(0, 10, 0.1)
    z = np.zeros(len(t))
    f = cn.specific_force(t, 20 + z, z, z, z, z, z)
    assert np.allclose(f[5], [0, 0, -cn.G])          # level, steady: the accelerometer feels -g on its z
    # a field pointing north and down, the body turned 90° to the east: the magnetometer sees it on -y
    h = cn.mag_heading(np.array([0.0]), np.array([-0.2]), np.array([0.4]), np.array([0.0]), np.array([0.0]))
    assert h[0] == pytest.approx(90.0, abs=1e-6)


def track(t, n, e, d):
    return [(t, LAT0 + np.degrees(n / R)), (t, LON0 + np.degrees(e / (R * math.cos(math.radians(LAT0))))), (t, ALT0 - d)]


def test_the_active_lane_and_a_reset_needle():
    t = np.arange(0, 120, 0.1)
    n, e, d = 20 * t, np.zeros(len(t)), np.zeros(len(t))
    a, b = track(t, n + 4, e, d), track(t, n - 4, e, d)
    main = track(t, np.where(t < 60, n + 4, n - 4), e, d)
    act = cn.active(main, {"A": a, "B": b})
    assert [s["name"] for s in act["segments"]] == ["A", "B"] and act["switches"][0]["t"] == pytest.approx(60, abs=1.5)
    jump = n.copy()
    jump[700:] += 10.0                                # one step of 10 m in 1200 samples
    rs = cn.resets(t, jump, e, 5.0)
    assert len(rs) == 1 and rs[0]["t"] == pytest.approx(70.0, abs=0.11) and rs[0]["jump"] == pytest.approx(10, abs=0.5)
    assert not cn.resets(t, n, e, 5.0)


def sitl(innov_bad=False):
    """SIM (truth, lat / lon), XKF1[0] / XKF1[1] (NED from ORGN; lane 1 3 m north of the truth), POS = lane 0"""
    t = np.arange(0, 100, 0.1)
    n, e, d = 15 * t, 5 * np.sin(t / 10), -20 - 0.0 * t
    sig = {}
    o = [(t, LAT0 + 0 * t), (t, LON0 + 0 * t), (t, ALT0 + 0 * t)]
    lla = [compute("frame", [(t, n), (t, e), (t, d), *o], {"qty": "position", "src": "ned", "dst": "lla", "ref": "signals", "axis": k})
           for k in range(3)]                             # the truth placed by the app's own frame (WGS-84)
    for nm, tr in (("SIM", lla), ("POS", lla)):
        sig[f"r/{nm}.Lat"], sig[f"r/{nm}.Lng"], sig[f"r/{nm}.Alt"] = tr
    for k, off in ((0, 0.0), (1, 3.0)):
        sig[f"r/XKF1[{k}].PN"], sig[f"r/XKF1[{k}].PE"], sig[f"r/XKF1[{k}].PD"] = (t, n + off), (t, e), (t, d)
        sig[f"r/XKF1[{k}].VN"], sig[f"r/XKF1[{k}].VE"], sig[f"r/XKF1[{k}].VD"] = (t, 15 + 0 * t), (t, 0.5 * np.cos(t / 10)), (t, 0 * t)
    sig["r/ORGN[0].Lat"], sig["r/ORGN[0].Lng"], sig["r/ORGN[0].Alt"] = (t, LAT0 + 0 * t), (t, LON0 + 0 * t), (t, ALT0 + 0 * t)
    ratio = np.where((t > 40) & (t < 55), 1.5, 0.3) if innov_bad else 0.3 + 0 * t
    sig["r/XKF4[0].SV"], sig["r/XKF3[0].IVN"] = (t, ratio), (t, 0.1 * np.sin(t))
    return sig


def run(sig):
    ids = list(sig)
    objs = detect([(i, i.split("/", 1)[1]) for i in ids], "r")["candidates"]
    p = ch.plan(ids, objs)
    return p, ch.check_navigation(p, lambda i: sig[i], ch.DEFAULTS, ids)


def test_a_sitl_like_recording_every_lane_against_the_truth():
    p, els = run(sitl())
    assert p["truth"]["name"] == "SIM"
    by = {e["element"]: e for e in els}
    lane1 = by["XKF1[1]"]
    assert lane1["numbers"]["horiz"]["rms"] == pytest.approx(3.0, abs=0.05)      # NED placed on Earth from ORGN
    assert by["XKF1[0]"]["numbers"]["horiz"]["rms"] < 0.05 and by["XKF1[0]"]["numbers"]["horiz"]["drift"] < 0.05
    assert by["XKF1[0]"]["numbers"]["velRms"][0] < 0.1                          # against the truth's derived velocity
    sol = by["solutions"]
    assert sol["numbers"]["spread"]["max"] == pytest.approx(3.0, abs=0.1) and sol["status"] == "ok"
    inn = next(e for e in els if e.get("kind") == "innovations")
    assert inn["status"] == "ok"


def test_a_filter_whose_test_ratio_goes_over_its_gate():
    _, els = run(sitl(innov_bad=True))
    inn = next(e for e in els if e.get("kind") == "innovations" and "XKF4" in e["element"])
    assert inn["status"] == "doubt" and inn["numbers"]["ratios"]["SV"]["over"] == pytest.approx(0.15, abs=0.01)
