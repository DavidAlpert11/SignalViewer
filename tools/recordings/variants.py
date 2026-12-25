"""Recordings of other vehicles, ways and seeds, healthy and with one fault of a random place and size: what the finders are
measured on. python tools/recordings/variants.py FOLDER [healthy N] [faults N]"""
import json
import math
import os
import sys

import numpy as np
import pandas as pd

import make
import sim
from sim import gnss, lla, nav

D = np.degrees


def way(r):
    """5 - 7 waypoints, each 500 - 1100 m from the last, at 70 - 130 m."""
    n = e = 0.0
    a = r.uniform(0, 2 * math.pi)
    out = []
    for _ in range(int(r.integers(5, 8))):
        a += r.uniform(-2.0, 2.0)
        d = r.uniform(500, 1100)
        n, e = n + d * math.cos(a), e + d * math.sin(a)
        out.append((round(n), round(e), int(r.integers(70, 131))))
    return out


def quad_frame(q, seed):
    nq, gq = nav(q, seed + 1, sig=.15), gnss(q, seed + 2)
    a, b = lla(q["n"], q["e"], 40.4, -3.7)
    na, nb = lla(nq["n"], nq["e"], 40.4, -3.7)
    (ax, ay, az), (gx, gy, gz) = make.imu(q, seed + 3)
    gq["lat"], gq["lon"] = lla(gq["n"], gq["e"], 40.4, -3.7)
    c = {"time": q["t"], "truth.lat": a, "truth.lon": b, "truth.alt": q["h"], "truth.vn": q["vn"], "truth.ve": q["ve"], "truth.vd": q["vd"], "ekf.lat": na, "ekf.lon": nb, "ekf.alt": nq["h"],
         "ekf.vn": nq["vn"], "ekf.ve": nq["ve"], "ekf.vd": nq["vd"], "imu.acc_x": ax, "imu.acc_y": ay, "imu.acc_z": az, "imu.gyro_x": gx, "imu.gyro_y": gy, "imu.gyro_z": gz,
         "gps.lat": make.on(q["t"], gq, "lat"), "gps.lon": make.on(q["t"], gq, "lon"), "gps.alt": make.on(q["t"], gq, "h"), "guidance.alt_cmd": q["h_c"], "guidance.alt": nq["h"], "guidance.vn_cmd": q["vn_c"], "guidance.vn": nq["vn"]}
    for k in ("roll", "pitch", "yaw"):
        c["truth.%s" % k], c["ekf.%s" % k], c["ctrl.%s_cmd" % k], c["ctrl.%s" % k] = D(q[k]), D(nq[k]), D(q[k + "_c"]), D(nq[k])
    for k in "pqr":
        c["rate.%s_cmd" % k], c["rate.%s" % k] = q[k + "_c"], q[k]
    for j in "1234":
        c["motor.m%s_cmd" % j], c["motor.m%s" % j] = q["m%s_c" % j], q["m" + j]
    return pd.DataFrame(c)


def rover_frame(v, seed):
    nr = nav(v, seed + 1, sig=.2)
    a, b = lla(v["n"], v["e"], 52.2, 21.0)
    na, nb = lla(nr["n"], nr["e"], 52.2, 21.0)
    wa, wb = lla(v["wpn"], v["wpe"], 52.2, 21.0)
    return pd.DataFrame({"time": v["t"], "truth.lat": a, "truth.lon": b, "truth.alt": v["h"], "truth.yaw": D(v["yaw"]), "truth.vn": v["vn"], "truth.ve": v["ve"], "truth.vd": v["vd"], "ins.lat": na, "ins.lon": nb,
                         "ins.alt": nr["h"], "ins.yaw": D(nr["yaw"]), "ins.vn": nr["vn"], "ins.ve": nr["ve"], "ins.vd": nr["vd"], "wp.lat": wa, "wp.lon": wb, "guidance.heading_cmd": D(v["yaw_c"]), "guidance.heading": D(nr["yaw"]),
                         "ctrl.speed_cmd": v["v_c"], "ctrl.speed": v["v"], "ctrl.yawrate_cmd": v["r_c"], "ctrl.yawrate": v["r_m"], "servo.steer_cmd": D(v["steer_c"]), "servo.steer": D(v["steer"]), "servo.throttle_cmd": v["thr_c"], "servo.throttle": v["thr"],
                         "imu.acc_x": v["ax"], "imu.acc_y": v["ay"], "imu.gyro_z": v["r"]})


def missile_frame(m, seed):
    r = np.random.default_rng(seed)
    w = np.cumsum(r.standard_normal((3, len(m["t"]))) * .01, axis=1)
    a, b = lla(m["n"], m["e"], 31.0, 34.9)
    na, nb = lla(m["n"] + w[0], m["e"] + w[1], 31.0, 34.9)
    ta, tb = lla(m["tn"], m["te"], 31.0, 34.9)
    c = {"time": m["t"], "truth.lat": a, "truth.lon": b, "truth.alt": m["h"], "truth.vn": m["vn"], "truth.ve": m["ve"], "truth.vd": m["vd"], "nav.lat": na, "nav.lon": nb, "nav.alt": m["h"] + w[2], "nav.vn": m["vn"], "nav.ve": m["ve"], "nav.vd": m["vd"],
         "target.lat": ta, "target.lon": tb, "target.alt": m["th"], "guidance.range": m["range"], "guidance.acc_y_cmd": m["ay_c"], "guidance.acc_y": m["ay_m"], "guidance.acc_z_cmd": m["az_c"], "guidance.acc_z": m["az_m"]}
    for j in "1234":
        c["fins.fin%s_cmd" % j], c["fins.fin%s" % j] = m["f%s_c" % j], m["f" + j]
    return pd.DataFrame(c)


def plane(k, r, fault=None, T=None):
    s = sim.fixed_wing(way(r), T=T or float(r.uniform(120, 260)), seed=1000 + k, V=float(r.uniform(18, 28)), wind=(float(r.uniform(-4, 4)), float(r.uniform(-4, 4))), fault=fault)
    return s


def healthy(k):
    r = np.random.default_rng(5000 + k)
    kind = ("plane", "plane", "quad", "rover", "missile", "plane")[k % 6]
    if kind == "plane":
        s = plane(k, r)
        return kind, make.full_fw(s, nav(s, k + 1), gnss(s, k + 2), make.dots)
    if kind == "quad":
        pts = [(0, 0, 0, 0), (3, 0, 0, 20)]
        for _ in range(5):
            pts.append((pts[-1][0] + float(r.uniform(15, 28)), float(r.uniform(-80, 80)), float(r.uniform(-80, 80)), float(r.uniform(12, 32))))
        return kind, quad_frame(sim.quad(pts, T=pts[-1][0] + 25, seed=k), k)
    if kind == "rover":
        return kind, rover_frame(sim.rover([(float(r.uniform(-150, 150)), float(r.uniform(-150, 150)), float(r.uniform(4, 9))) for _ in range(6)], seed=k), k)
    return kind, missile_frame(sim.missile(seed=k, fault=None, target=(float(r.uniform(6900, 7900)), float(r.uniform(700, 1500)), float(r.uniform(1500, 1900))))[0], k)


FAULTS = ("ail_stuck", "ele_rate", "engine", "roll_bias", "course_stuck", "nav", "gnss", "motor3", "steer_stuck", "clock", "fin2")


def faulty(k):
    """(kind of fault, t0, t1, frame, the words a sentence about it must have: one of them)"""
    r = np.random.default_rng(9000 + k)
    f = FAULTS[k % len(FAULTS)]
    if f in ("ail_stuck", "ele_rate", "engine", "roll_bias", "course_stuck", "nav", "gnss", "clock"):
        T = 200.0
        t0 = float(r.uniform(50, 130))
        d = float(r.uniform(4, 10)) if f == "ail_stuck" else float(r.uniform(15, 30))
        t1 = t0 + d
        seed = np.random.default_rng(9000 + k)
        if f == "ail_stuck":                                       # while it is asked to move: 0.3 s into a turn
            base = plane(k, np.random.default_rng(9000 + k), T=T)
            on = np.abs(base["roll_c"]) > .25
            at = np.flatnonzero(on[1:] & ~on[:-1])
            at = at[base["t"][at] > 30]
            t0 = float(base["t"][at[int(r.integers(0, len(at)))]]) + .3 if len(at) else t0
            t1 = t0 + d
        s = plane(k, seed, None if f in ("nav", "gnss", "clock") else (f, t0, t1) if f in ("ail_stuck", "course_stuck") else (f, t0), T=T)
        size = float(r.uniform(15, 80))
        nv = nav(s, k + 1, drift=(t0, t1, size, 1.0) if f == "nav" else None)
        g = gnss(s, k + 2, out=(t0, t1) if f == "gnss" else None, clock=float(r.uniform(.5, 2.0)) if f == "clock" else 0.0)
        words = {"ail_stuck": ("aileron",), "ele_rate": ("elevator",), "engine": ("throttle", "thrust"), "roll_bias": ("roll",), "course_stuck": ("course", "Waypoint"), "nav": ("nav",), "gnss": ("gnss",), "clock": ("gnss", "late")}[f]
        return f, t0, t1 if f in ("ail_stuck", "course_stuck", "nav", "gnss") else float(s["t"][-1]), make.full_fw(s, nv, g, make.dots), words
    if f == "motor3":
        t0 = float(r.uniform(40, 90))
        sim.QF = float(r.uniform(.6, .75))
        q = sim.quad([(0, 0, 0, 0), (3, 0, 0, 20), (18, 60, 0, 20), (35, 60, 60, 25), (55, 0, 60, 25), (80, -30, 20, 28), (100, 0, 0, 20)], T=130, seed=k, fault=("motor3", t0))
        return f, t0, 130.0, quad_frame(q, k), ("m3",)
    if f == "steer_stuck":
        wp = [(float(r.uniform(-150, 150)), float(r.uniform(-150, 150)), float(r.uniform(5, 9))) for _ in range(6)]
        t0, t1 = make.turn(sim.rover(wp, seed=k), "steer_c", int(r.integers(2, 5)), .3, float(r.uniform(3, 6)))
        return f, t0, t1, rover_frame(sim.rover(wp, seed=k, fault=(f, t0, t1)), k), ("steer",)
    t0 = float(r.uniform(5, 12))
    m, _miss = sim.missile(seed=k, fault=("fin2", t0))
    return f, t0, float(m["t"][-1]), missile_frame(m, k), ("fin2", "target")


def slow_drift(k, planted=True):
    """A plane whose navigation has no receiver and logs no uncertainty, and (planted) leaves the truth slowly in one direction and
    stays: (axis, t0, t1, metres, frame)."""
    r = np.random.default_rng(13000 + k)
    T = float(r.uniform(150, 260))
    ax, t0 = "neh"[int(r.integers(0, 3))], float(r.uniform(0.25, 0.65)) * T
    t1, size = t0 + float(r.uniform(5, 40)), float(r.choice([-1, 1]) * r.uniform(4, 20))
    s = plane(k, np.random.default_rng(13500 + k), T=T)
    df = make.full_fw(s, nav(s, k + 1, left=(ax, t0, t1, size) if planted else None), gnss(s, k + 2), make.dots)
    return ax, t0, t1, size, df[[c for c in df.columns if not c.startswith(("gnss.", "baro.", "mag."))]]


if __name__ == "__main__":
    out = sys.argv[1]
    want = {"healthy": 30, "faults": 33, "from": 0}        # from: other seeds than the ones the rules were made on
    for i, a in enumerate(sys.argv[2:]):
        if a in want:
            want[a] = int(sys.argv[2:][i + 1])
    os.makedirs(out, exist_ok=True)
    said = {}
    for k in range(want["from"], want["from"] + want["healthy"]):
        kind, df = healthy(k)
        df.to_csv(os.path.join(out, "h%03d_%s.csv" % (k, kind)), index=False, float_format="%.7f")
    for k in range(want["from"], want["from"] + want["faults"]):
        f, t0, t1, df, words = faulty(k)
        n = "f%03d_%s.csv" % (k, f)
        df.to_csv(os.path.join(out, n), index=False, float_format="%.7f")
        said[n] = {"fault": f, "t0": t0, "t1": t1, "words": words}
    json.dump(said, open(os.path.join(out, "FAULTS.json"), "w"), indent=1)
