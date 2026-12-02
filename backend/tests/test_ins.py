"""IMU navigation ("ins"): dead reckoning with initial conditions, gyro attitude, GPS-aided filter / smoother."""
import math

import numpy as np
import pytest

from svcore import ins as insmod
from svcore.analysis import OpError, compute, ecef_to_lla, lla_to_ecef, _ecef_to_ned

G = insmod._normal_gravity(32.0)
REF = (32.0, 34.8, 50.0)


def circle(hz=100.0, dur=60.0, r=40.0, period=30.0, speed_up=False):
    """A car on flat ground going round a circle (NED), heading along the velocity, level."""
    t = np.arange(0, dur, 1 / hz)
    w = 2 * math.pi / period
    th = w * t
    p = np.vstack([r * np.sin(th), r * (1 - np.cos(th)), np.zeros_like(t)])
    v = np.vstack([r * w * np.cos(th), r * w * np.sin(th), np.zeros_like(t)])
    a = np.vstack([-r * w * w * np.sin(th), r * w * w * np.cos(th), np.zeros_like(t)])
    yaw = th                                                     # heading = direction of travel
    # specific force in body (FRD): R^T (a - g)
    c, s = np.cos(yaw), np.sin(yaw)
    an = a - np.array([[0.0], [0.0], [G]])
    fb = np.vstack([c * an[0] + s * an[1], -s * an[0] + c * an[1], an[2]])
    return t, p, v, fb, yaw, w


def sigs(t, rows):
    return [(t, np.asarray(r, dtype=float)) for r in rows]


def lla_of(p):
    ecef = lla_to_ecef(*REF)[:, None] + _ecef_to_ned(REF[0], REF[1]).T @ p
    return np.vstack(ecef_to_lla(*ecef))


def track(signals, params):
    return [compute("ins", signals, {**params, "axis": k}) for k in range(3)]


def test_dead_reckoning_needs_its_initial_velocity():
    t, p, v, fb, yaw, _ = circle()
    s = sigs(t, [*fb, np.zeros_like(t), np.zeros_like(t), np.degrees(yaw)])
    base = {"att": "euler", "ref": "manual", "ref_lat": REF[0], "ref_lon": REF[1], "ref_alt": REF[2]}
    got = track(s, {**base, "out": "pos", "frame": "ned", "v0": list(v[:, 0])})
    err = np.max(np.abs(np.vstack([g[1] for g in got]) - p))
    assert err < 0.5
    # at rest is the wrong start here: the track runs away
    wrong = track(s, {**base, "out": "pos", "frame": "ned"})
    assert np.max(np.abs(np.vstack([g[1] for g in wrong]) - p)) > 50
    # the velocity in the body frame: forward speed, nothing sideways
    _, fwd = compute("ins", s, {**base, "out": "vel", "frame": "body", "axis": 0, "v0": list(v[:, 0])})
    _, side = compute("ins", s, {**base, "out": "vel", "frame": "body", "axis": 1, "v0": list(v[:, 0])})
    assert np.allclose(fwd, np.hypot(v[0], v[1]), atol=0.05)
    assert np.max(np.abs(side)) < 0.05
    # LLA through the manual starting point
    lat = compute("ins", s, {**base, "out": "pos", "frame": "lla", "axis": 0, "v0": list(v[:, 0])})[1]
    assert np.allclose(lat, lla_of(p)[0], atol=1e-5)


def test_start_time_and_still_bias():
    t, p, v, fb, yaw, _ = circle()
    # 10 s parked before the drive (heading 0), with an accelerometer bias
    pre = np.arange(-10, 0, 0.01)
    bias = np.array([0.08, -0.05, 0.1])
    tt = np.concatenate([pre, t])
    f = np.hstack([np.vstack([np.zeros_like(pre), np.zeros_like(pre), -G * np.ones_like(pre)]), fb]) + bias[:, None]
    yy = np.concatenate([np.zeros_like(pre), np.degrees(yaw)])
    zero = np.zeros_like(tt)
    s = sigs(tt, [*f, zero, zero, yy])
    # the solution starts parked: the still stretch gives the bias (z also takes the local gravity's difference
    # from standard g - no starting point here) and the parked stretch stays put
    got = compute("ins", s, {"att": "euler", "out": "pos", "frame": "ned", "axis": 0, "t_start": -10, "still": 8})
    rep: dict = {}
    compute("ins", s, {"att": "euler", "out": "pos", "frame": "ned", "axis": 0, "t_start": -10, "still": 8}, report=rep)
    assert np.allclose(rep["ins"]["bias"][:2], bias[:2], atol=1e-6)
    assert rep["ins"]["bias"][2] == pytest.approx(bias[2] + insmod.G0 - G, abs=1e-6)
    parked = got[0] < 0
    assert np.max(np.abs(got[1][parked])) < 1e-6
    # without the still stretch the bias drifts it away
    raw = compute("ins", s, {"att": "euler", "out": "pos", "frame": "ned", "axis": 0, "t_start": -10})
    assert abs(raw[1][raw[0] < 0][-1]) > 2.0
    # t_start crops the output
    late = compute("ins", s, {"att": "euler", "out": "pos", "frame": "ned", "axis": 0, "t_start": 5})
    assert late[0][0] >= 5 and late[1][0] == 0


MANUAL = {"ref": "manual", "ref_lat": REF[0], "ref_lon": REF[1], "ref_alt": REF[2]}


def test_gyros_with_a_start_heading():
    t, p, v, fb, yaw, w = circle(hz=200)
    zero = np.zeros_like(t)
    s = sigs(t, [*fb, zero, zero, np.full_like(t, w)])
    got = track(s, {**MANUAL, "att": "gyro", "out": "pos", "frame": "ned", "v0": list(v[:, 0]), "yaw0": 0, "roll0": 0, "pitch0": 0})
    assert np.max(np.abs(np.vstack([g[1] for g in got]) - p)) < 0.5
    # levelled from the accelerometers while already turning: the sideways pull reads as a roll of ~10 deg -
    # why the start attitude wants a still stretch (or roll0 / pitch0)
    rep: dict = {}
    compute("ins", s, {**MANUAL, "att": "gyro", "out": "pos", "frame": "ned", "axis": 0, "v0": list(v[:, 0]), "yaw0": 0}, report=rep)
    assert abs(rep["ins"]["roll0"]) > 8
    # a wrong start heading turns the whole track
    off = compute("ins", s, {**MANUAL, "att": "gyro", "out": "pos", "frame": "ned", "axis": 1, "v0": list(v[:, 0]), "yaw0": 30})
    assert np.max(np.abs(off[1] - p[1])) > 10


def gps_of(t, p, v, every=20, noise=1.5, seed=3):
    rng = np.random.default_rng(seed)
    k = np.arange(0, len(t), every)
    lla = lla_of(p[:, k] + rng.normal(0, noise, (3, len(k))))
    return t[k], lla, v[:, k] + rng.normal(0, 0.1, (3, len(k)))


def test_gps_aided_beats_both():
    t, p, v, fb, yaw, _ = circle(hz=100, dur=120)
    rng = np.random.default_rng(1)
    bias = np.array([0.15, -0.1, 0.2])
    f = fb + bias[:, None] + rng.normal(0, 0.05, fb.shape)
    zero = np.zeros_like(t)
    tg, lla, vg = gps_of(t, p, v)
    s = sigs(t, [*f, zero, zero, np.degrees(yaw)]) + [(tg, lla[0]), (tg, lla[1]), (tg, lla[2])]
    rep: dict = {}
    got = [compute("ins", s, {"att": "euler", "aid": "gps", "out": "pos", "frame": "lla", "axis": k}, report=rep) for k in range(3)]
    ecef = lla_to_ecef(*[g[1] for g in got])
    ned = _ecef_to_ned(REF[0], REF[1]) @ (ecef - lla_to_ecef(*REF)[:, None])
    i0 = np.searchsorted(t, got[0][0][0])
    truth = p[:, i0:]
    shift = lla_of(p[:, :1])        # the solution's origin is the first GPS sample, compare in absolute NED
    del shift
    err = np.linalg.norm((ned - truth)[:2], axis=0)
    assert np.sqrt(np.mean(err ** 2)) < 1.0                         # GPS alone: 1.5 m per axis
    assert rep["ins"]["mode"] == "gps-smoothed" and rep["ins"]["gps_rejected"] == 0
    assert np.allclose(rep["ins"]["bias"][:2], bias[:2], atol=0.05)
    # the IMU-rate track is continuous (no steps at the GPS samples)
    assert np.max(np.abs(np.diff(ned[0]))) < 0.2


def test_gps_jump_is_left_out_and_said():
    t, p, v, fb, yaw, _ = circle(hz=100, dur=60)
    zero = np.zeros_like(t)
    tg, lla, _ = gps_of(t, p, v, noise=0.5)
    lla = lla.copy()
    lla[0, 40] += 0.002                                             # ~220 m north for one sample
    s = sigs(t, [*fb, zero, zero, np.degrees(yaw)]) + [(tg, lla[0]), (tg, lla[1]), (tg, lla[2])]
    rep: dict = {}
    compute("ins", s, {"att": "euler", "aid": "gps", "out": "pos", "frame": "ned", "axis": 0}, report=rep)
    assert rep["ins"]["gps_rejected"] == 1


def test_gyros_heading_found_from_the_gps():
    t, p, v, fb, yaw, w = circle(hz=200, dur=60)
    zero = np.zeros_like(t)
    tg, lla, vg = gps_of(t, p, v, every=40, noise=1.0)
    s = (sigs(t, [*fb, zero, zero, np.full_like(t, w)]) + [(tg, lla[0]), (tg, lla[1]), (tg, lla[2])]
         + [(tg, vg[0]), (tg, vg[1]), (tg, vg[2])])
    rep: dict = {}
    # levelled right (the car turns from the first sample: levelling from it would read the sideways pull as roll)
    ic = {"att": "gyro", "aid": "gpsvel", "roll0": 0, "pitch0": 0}
    _, vn = compute("ins", s, {**ic, "out": "vel", "frame": "ned", "axis": 0}, report=rep)
    assert abs(rep["ins"]["yaw0"]) < 3
    assert np.sqrt(np.mean((vn - np.interp(_, t, v[0])) ** 2)) < 0.3


def test_messages_for_wrong_set_ups():
    t, p, v, fb, yaw, _ = circle(dur=5)
    zero = np.zeros_like(t)
    s = sigs(t, [*fb, zero, zero, np.degrees(yaw)])
    with pytest.raises(OpError, match="no place on Earth"):
        compute("ins", s, {"att": "euler", "out": "pos", "frame": "lla", "axis": 0})
    with pytest.raises(OpError, match="needs 9 signals"):
        compute("ins", s, {"att": "euler", "aid": "gps", "out": "pos", "frame": "ned", "axis": 0})
    with pytest.raises(OpError, match="starting velocity"):
        compute("ins", s, {"att": "euler", "out": "pos", "frame": "ned", "axis": 0, "v0": [1, 2]})
    with pytest.raises(OpError, match="frame"):
        compute("ins", s, {"att": "euler", "out": "vel", "frame": "lla", "axis": 0})


def test_one_solution_for_every_axis(monkeypatch):
    t, p, v, fb, yaw, _ = circle(dur=5)
    zero = np.zeros_like(t)
    s = sigs(t, [*fb, zero, zero, np.degrees(yaw)])
    calls = []
    real = insmod._solve
    monkeypatch.setattr(insmod, "_solve", lambda *a: calls.append(1) or real(*a))
    insmod._CACHE.clear()
    for out, frame in (("pos", "ned"), ("vel", "enu")):
        track(s, {"att": "euler", "out": out, "frame": frame, "v0": [1, 0, 0]})
    assert len(calls) == 1


# ------------------------------------------------------------------ simulation data, stops, a GPS outage
def stop_and_go(hz=100.0, bias=(0.05, -0.04, 0.0), noise=0.02, seed=2):
    """Drive north 0 -> 10 m/s -> 0 three times, standing 3 s between (a kinematic NED acceleration)."""
    rng = np.random.default_rng(seed)
    one = np.r_[np.zeros(int(3 * hz)), np.full(int(5 * hz), 2.0), np.zeros(int(4 * hz)), np.full(int(5 * hz), -2.0)]
    an = np.r_[np.tile(one, 3), np.zeros(int(3 * hz))]
    t = np.arange(len(an)) / hz
    vt = np.r_[0, np.cumsum(0.5 * (an[1:] + an[:-1]) / hz)]
    pt = np.r_[0, np.cumsum(0.5 * (vt[1:] + vt[:-1]) / hz)]
    meas = np.vstack([an, 0 * t, 0 * t]) + np.array(bias)[:, None] + rng.normal(0, noise, (3, len(t)))
    return t, meas, vt, pt


def test_simulation_acceleration_in_ned_needs_no_attitude():
    t, p, v, fb, yaw, _ = circle()
    a = np.vstack([-40 * (2 * np.pi / 30) ** 2 * np.sin(yaw), 40 * (2 * np.pi / 30) ** 2 * np.cos(yaw), 0 * t])
    s = sigs(t, list(a))
    got = track(s, {"att": "none", "acc_frame": "ned", "acc_kind": "kinematic", "out": "pos", "frame": "ned",
                    "v0": list(v[:, 0])})
    assert np.max(np.abs(np.vstack([g[1] for g in got]) - p)) < 0.5
    # ENU in, the same track
    got = track(sigs(t, [a[1], a[0], -a[2]]), {"att": "none", "acc_frame": "enu", "acc_kind": "kinematic",
                                               "out": "pos", "frame": "ned", "v0": list(v[:, 0])})
    assert np.max(np.abs(np.vstack([g[1] for g in got]) - p)) < 0.5
    # body accelerations of a simulation (no gravity) with its attitude
    an = a
    c, s_ = np.cos(yaw), np.sin(yaw)
    fbk = np.vstack([c * an[0] + s_ * an[1], -s_ * an[0] + c * an[1], an[2]])
    got = track(sigs(t, [*fbk, 0 * t, 0 * t, np.degrees(yaw)]), {"att": "euler", "acc_kind": "kinematic",
                                                                "out": "pos", "frame": "ned", "v0": list(v[:, 0])})
    assert np.max(np.abs(np.vstack([g[1] for g in got]) - p)) < 0.5
    with pytest.raises(OpError, match="need no attitude|need the attitude"):
        compute("ins", sigs(t, [*a, 0 * t, 0 * t, 0 * t]), {"att": "euler", "acc_frame": "ned", "out": "pos", "frame": "ned", "axis": 0})


def test_stops_hold_the_velocity_at_zero():
    t, meas, vt, pt = stop_and_go()
    s = sigs(t, list(meas))
    base = {"att": "none", "acc_frame": "ned", "acc_kind": "kinematic", "out": "pos", "frame": "ned", "axis": 0}
    plain = compute("ins", s, base)[1]
    rep: dict = {}
    held = compute("ins", s, {**base, "zupt": True}, report=rep)[1]
    assert abs(plain[-1] - pt[-1]) > 20                                        # a 0.05 m/s^2 bias over 54 s
    assert abs(held[-1] - pt[-1]) < 2.0
    assert rep["ins"]["stops"]["count"] == 4                                   # the start, two between, the end
    # steady motion is not a stop: a noise-free cruise at 10 m/s (flat acceleration, but moving)
    tc = np.arange(0, 20, 0.01)
    cruise = sigs(tc, [0 * tc, 0 * tc, 0 * tc])
    rep2: dict = {}
    got = compute("ins", cruise, {**base, "zupt": True, "v0": [10, 0, 0]}, report=rep2)[1]
    assert got[-1] == pytest.approx(10 * tc[-1], rel=1e-6)
    assert rep2["ins"]["stops"]["count"] == 0 and rep2["ins"]["stops"]["rejected"] >= 1


def test_stops_from_an_accelerometer_at_rest():
    t, meas, vt, pt = stop_and_go(bias=(0.05, 0, 0))
    f = meas.copy()
    f[2] -= insmod.G0                                                          # what a level accelerometer reads
    s = sigs(t, [*f, 0 * t, 0 * t, 0 * t])
    rep: dict = {}
    held = compute("ins", s, {"att": "euler", "zupt": True, "out": "pos", "frame": "ned", "axis": 0}, report=rep)[1]
    assert rep["ins"]["stops"]["count"] == 4
    assert abs(held[-1] - pt[-1]) < 2.0


def test_gps_outage_says_the_drift():
    t, p, v, fb, yaw, _ = circle(hz=100, dur=120)
    f = fb + np.array([[0.05], [0.05], [0.0]])
    zero = np.zeros_like(t)
    tg, lla, _ = gps_of(t, p, v, noise=0.5)
    s = sigs(t, [*f, zero, zero, np.degrees(yaw)]) + [(tg, lla[0]), (tg, lla[1]), (tg, lla[2])]
    rep: dict = {}
    compute("ins", s, {"att": "euler", "aid": "gps", "gps_off": [60, 90], "smooth": False,
                       "out": "pos", "frame": "ned", "axis": 0}, report=rep)
    assert rep["ins"]["gps_off"][2] > 100
    assert rep["ins"]["outage_drift_m"] > 0.5
    with pytest.raises(OpError, match="outage must end"):
        compute("ins", s, {"att": "euler", "aid": "gps", "gps_off": [90, 60], "out": "pos", "frame": "ned", "axis": 0})


def test_auto_tells_an_accelerometer_from_a_simulation():
    t, meas, vt, pt = stop_and_go()
    rep: dict = {}
    compute("ins", sigs(t, list(meas)), {"att": "none", "acc_frame": "ned", "acc_kind": "auto", "out": "pos", "frame": "ned", "axis": 0}, report=rep)
    assert rep["ins"]["acc_kind"] == "kinematic"
    f = meas.copy()
    f[2] -= insmod.G0
    compute("ins", sigs(t, list(f)), {"att": "none", "acc_frame": "ned", "acc_kind": "auto", "out": "pos", "frame": "ned", "axis": 0}, report=rep)
    assert rep["ins"]["acc_kind"] == "specific"


def test_six_dof_attitude_from_the_gyros():
    """6DOF: gyros + accelerometers + initial conditions -> attitude, velocity and position."""
    t, p, v, fb, yaw, w = circle(hz=200)
    zero = np.zeros_like(t)
    s = sigs(t, [*fb, zero, zero, np.full_like(t, w)])
    ic = {**MANUAL, "att": "gyro", "v0": list(v[:, 0]), "yaw0": 0, "roll0": 0, "pitch0": 0}
    tt, yw = compute("ins", s, {**ic, "out": "att", "axis": 2})
    assert np.allclose(np.unwrap(np.radians(yw)), yaw[:len(yw)], atol=1e-3)
    assert np.max(np.abs(compute("ins", s, {**ic, "out": "att", "axis": 0})[1])) < 1e-6
    # a start heading of 90 deg turns the attitude by the same
    yw90 = compute("ins", s, {**ic, "yaw0": 90, "out": "att", "axis": 2})[1]
    assert np.allclose(np.radians(yw90[:100]), yaw[:100] + np.pi / 2, atol=1e-3)


def _gyro_run(bias_dps=(0.1, -0.05, 0.2), dur=120.0, hz=100, seed=5):
    """A drive with changing speed and turn rate (a constant circle cannot tell a tilt gyro bias from an
    accelerometer bias - the two make the same sinusoid), gyros with a bias, a GPS with velocity."""
    t = np.arange(0, dur, 1 / hz)
    sp, dsp = 8 + 3 * np.sin(0.21 * t), 3 * 0.21 * np.cos(0.21 * t)
    psir = 0.25 * np.sin(0.13 * t) + 0.15 * np.sin(0.37 * t + 1)
    psi = np.r_[0, np.cumsum(0.5 * (psir[1:] + psir[:-1]) / hz)]
    a = np.vstack([dsp * np.cos(psi) - sp * psir * np.sin(psi), dsp * np.sin(psi) + sp * psir * np.cos(psi), 0 * t])
    v = np.vstack([sp * np.cos(psi), sp * np.sin(psi), 0 * t])
    p = np.vstack([np.r_[0, np.cumsum(0.5 * (v[k, 1:] + v[k, :-1]) / hz)] for k in range(3)])
    c, s_ = np.cos(psi), np.sin(psi)
    an = a - np.array([[0.0], [0.0], [G]])
    fb = np.vstack([c * an[0] + s_ * an[1], -s_ * an[0] + c * an[1], an[2]])
    rng = np.random.default_rng(seed)
    gyro = np.vstack([0 * t, 0 * t, psir]) + np.radians(np.array(bias_dps))[:, None] + rng.normal(0, 1e-3, (3, len(t)))
    k = np.arange(0, len(t), 20)
    lla = lla_of(p[:, k] + rng.normal(0, 1.0, (3, len(k))))
    vg = v[:, k] + rng.normal(0, 0.1, (3, len(k)))
    tg = t[k]
    s = sigs(t, [*fb, *gyro]) + [(tg, lla[0]), (tg, lla[1]), (tg, lla[2]), (tg, vg[0]), (tg, vg[1]), (tg, vg[2])]
    return t, p, v, psi, s


def test_fifteen_states_find_the_gyro_bias_and_the_attitude():
    t, p, v, yaw, s = _gyro_run()
    ic = {"att": "gyro", "aid": "gpsvel", "roll0": 2.0, "pitch0": -1.5}          # a wrong starting attitude
    rep: dict = {}
    tt, yw = compute("ins", s, {**ic, "out": "att", "axis": 2}, report=rep)
    info = rep["ins"]
    assert info["kalman"]["states"] == 15
    assert np.allclose(info["gyro_bias_dps"], [0.1, -0.05, 0.2], atol=0.015)
    truth = np.degrees(np.interp(tt, t, yaw))
    err = (yw - truth + 180) % 360 - 180
    assert np.max(np.abs(err[len(err) // 10:])) < 1.0                           # 24 deg of gyro drift taken out
    roll = compute("ins", s, {**ic, "out": "att", "axis": 0})[1]
    assert np.max(np.abs(roll[len(roll) // 10:])) < 0.5                          # the 2 deg start error found
    got = [compute("ins", s, {**ic, "out": "pos", "frame": "lla", "axis": k})[1] for k in range(3)]
    ned = _ecef_to_ned(REF[0], REF[1]) @ (lla_to_ecef(*got) - lla_to_ecef(*REF)[:, None])   # absolute, not from the GPS's first fix
    err = np.linalg.norm(ned[:2] - np.vstack([np.interp(tt, t, p[k]) for k in range(2)]), axis=0)
    assert np.sqrt(np.mean(err ** 2)) < 1.0                                      # the GPS alone: 1 m per axis
    # no roll / pitch given: levelled from the first samples while accelerating (a few degrees off), P0 follows
    rep2: dict = {}
    tt2, yw2 = compute("ins", s, {"att": "gyro", "aid": "gpsvel", "out": "att", "axis": 2}, report=rep2)
    assert rep2["ins"]["kalman"]["p0_att"] == 5.0
    err2 = (yw2 - np.degrees(np.interp(tt2, t, yaw)) + 180) % 360 - 180
    assert np.sqrt(np.mean(err2 ** 2)) < 0.5
    # 9 states take the gyro attitude as it is: the heading drifts with the bias
    yw9 = compute("ins", s, {**ic, "kf_states": "9", "out": "att", "axis": 2})[1]
    err9 = (yw9 - truth + 180) % 360 - 180
    assert np.max(np.abs(err9)) > 10


def test_kalman_initial_conditions_matter():
    t, p, v, yaw, s = _gyro_run()
    ic = {"att": "gyro", "aid": "gpsvel", "roll0": 0, "pitch0": 0}
    rep: dict = {}
    # "the gyro bias is known to be zero" (P0 tiny, no walk): the filter cannot take the drift out
    compute("ins", s, {**ic, "kf_p0_bg": 1e-4, "sigma_gbias": 1e-6, "out": "att", "axis": 2}, report=rep)
    assert np.max(np.abs(rep["ins"]["gyro_bias_dps"])) < 0.01
    assert rep["ins"]["kalman"]["p0_bg"] == pytest.approx(1e-4)
    # the defaults follow the case: a still start reads the gyro bias, so P0 is tighter
    assert insmod.kalman_settings({}, True, False, False, True)["p0_bg"] < insmod.kalman_settings({}, True, False, False, False)["p0_bg"]
    with pytest.raises(OpError, match="must be above 0"):
        compute("ins", s, {**ic, "kf_p0_yaw": -1, "out": "att", "axis": 2})
    with pytest.raises(OpError, match="15 states"):
        compute("ins", s, {**ic, "kf_states": "12", "out": "att", "axis": 2})


def test_dead_reckoning_starts_at_the_gps_without_using_it():
    t, p, v, yaw, s = _gyro_run(bias_dps=(0, 0, 0))
    imu, gps = s[:6], s[6:9]
    rep: dict = {}
    lat = compute("ins", imu + gps, {"att": "gyro", "ref": "signals", "roll0": 0, "pitch0": 0, "yaw0": 0,
                                     "v0": list(v[:, 0]), "out": "pos", "frame": "lla", "axis": 0}, report=rep)[1]
    assert lat[0] == pytest.approx(gps[0][1][0], abs=1e-9)
    assert rep["ins"]["mode"] == "dead-reckoning"


def test_integration_step_and_kalman_rate():
    """dt: the IMU averaged over windows before integrating - fewer samples, nearly the same track;
    kf_every: one GPS sample per interval."""
    t, p, v, yaw, s = _gyro_run(dur=120, hz=400)
    ic = {"att": "gyro", "aid": "gpsvel", "roll0": 0, "pitch0": 0}
    rep: dict = {}
    t1, yw = compute("ins", s, {**ic, "dt": 0.02, "out": "att", "axis": 2}, report=rep)
    assert rep["ins"]["samples"] == pytest.approx(120 / 0.02, rel=0.01)          # 48000 -> 6000
    err = (yw - np.degrees(np.interp(t1, t, yaw)) + 180) % 360 - 180
    assert np.sqrt(np.mean(err ** 2)) < 0.5
    assert np.allclose(rep["ins"]["gyro_bias_dps"], [0.1, -0.05, 0.2], atol=0.02)
    pn = compute("ins", s, {**ic, "dt": 0.02, "out": "vel", "frame": "ned", "axis": 0})[1]
    assert np.sqrt(np.mean((pn - np.interp(t1, t, v[0])) ** 2)) < 0.1
    # a step under the IMU's own changes nothing
    rep2: dict = {}
    compute("ins", s, {**ic, "dt": 0.001, "out": "att", "axis": 2}, report=rep2)
    assert rep2["ins"]["samples"] == len(t)
    # the filter updated once a second instead of 20 times
    rep3: dict = {}
    compute("ins", s, {**ic, "kf_every": 1.0, "out": "att", "axis": 2}, report=rep3)
    assert rep3["ins"]["kf_every"][1] == pytest.approx(120, abs=2)
    assert rep3["ins"]["gps_used"] <= 121
    with pytest.raises(OpError, match="must be above 0"):
        compute("ins", s, {**ic, "dt": -1, "out": "att", "axis": 2})


def test_a_solution_comes_back_from_a_session(tmp_path):
    """Sessions keep the recipe, not the numbers: an IMU solution made, removed and restored is the same."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store
    t, p, v, yaw, s = _gyro_run(dur=30, hz=100)
    path = tmp_path / "imu.csv"
    names = ["IMU.AccX", "IMU.AccY", "IMU.AccZ", "IMU.GyrX", "IMU.GyrY", "IMU.GyrZ"]
    np.savetxt(path, np.column_stack([t] + [y for _, y in s[:6]]), delimiter=",", header=",".join(["Time"] + names),
               comments="", fmt="%.10g")
    client = TestClient(app)
    run = client.post("/api/files/open", json={"paths": [str(path)]}).json()["opened"][0]
    srcs = [f"{run['id']}/{n}" for n in names]
    params = {"att": "gyro", "roll0": 0, "pitch0": 0, "yaw0": 0, "v0": list(v[:, 0]), "dt": 0.02,
              "out": "pos", "frame": "ned", "axis": 0, "group": "sess"}
    r = client.post("/api/derived", json={"op": "ins", "sources": srcs, "params": params, "name": "sess.N"})
    assert r.status_code == 200, r.text
    before = store.signal("derived/sess.N")[1].copy()
    assert client.delete("/api/derived/sess.N").status_code == 200
    r = client.post("/api/derived/restore", json={"items": [{"op": "ins", "sources": srcs, "params": params, "name": "sess.N"}]})
    assert r.status_code == 200 and not r.json().get("failed"), r.text
    assert np.allclose(store.signal("derived/sess.N")[1], before)
    client.delete("/api/derived/sess.N")
