#!/usr/bin/env python3
"""
AU4 (owner, 2026-11-26: "suggest to the user what to record, so he knows it is worth producing such variables"):
one platform recorded the way the app recognises by itself - every *Found in this file* find lights up:

    6dof.*                    the simulation's truth (a 6-DOF model): lat / lon / alt, att.roll / pitch / yaw, vel.n / e / d
    ins.*                     the navigation system of the same platform: the truth plus a drift, a bias and noise
    ctrl.<x>_cmd / ctrl.<x>   commands and what the platform did (roll, alt, speed)
    mode                      a text column - the flight phase (TAKEOFF, CLIMB, CRUISE, TURN, DESCENT)
    imu[0].* / imu[1].*       two copies of one accelerometer; the second's x axis drifts away at 150 s
    act.*                     what drives it: the elevator servo, the throttle (saturates in the climb)

The flight: 240 s at 10 Hz - a take-off, a climb, a cruise, a turn, a descent. Seeded: the file is the same on
every run (byte for byte: fixed number formats).

    python tools/make_automations_example.py        # writes examples/automations/platform_run.csv
"""
import json
import math
import os
import random

from . import REPO_EXAMPLES

R_EARTH = 6378137.0
LAT0, LON0, ALT0 = 32.80, 35.60, 0.0
RATE, DURATION = 10, 240
G = 9.80665

PHASES = [(0, "TAKEOFF"), (20, "CLIMB"), (80, "CRUISE"), (140, "TURN"), (200, "DESCENT")]


def phase(t):
    return [p for t0, p in PHASES if t >= t0][-1]


def commands(t):
    """The commanded roll (deg), altitude (m) and speed (m/s) at time t."""
    m = phase(t)
    roll = 25.0 if m == "TURN" else (8.0 if 100 <= t < 110 else 0.0)        # a doublet in the cruise
    alt = {"TAKEOFF": 20.0, "CLIMB": 150.0, "CRUISE": 150.0, "TURN": 150.0, "DESCENT": 40.0}[m]
    speed = {"TAKEOFF": 18.0, "CLIMB": 22.0, "CRUISE": 25.0, "TURN": 23.0, "DESCENT": 20.0}[m]
    return roll, alt, speed


def _ecef(lat, lon, alt):
    a, e2 = 6378137.0, 6.69437999014e-3
    la, lo = math.radians(lat), math.radians(lon)
    n = a / math.sqrt(1 - e2 * math.sin(la) ** 2)
    return (n + alt) * math.cos(la) * math.cos(lo), (n + alt) * math.cos(la) * math.sin(lo), (n * (1 - e2) + alt) * math.sin(la)


def _body(fn, fe, fd, roll, pitch, yaw):
    """a north / east / down vector in the body (forward, right, down): R^T v, aerospace angles in degrees"""
    r, p, y = (math.radians(a) for a in (roll, pitch, yaw))
    cr, sr, cp, sp, cy, sy = math.cos(r), math.sin(r), math.cos(p), math.sin(p), math.cos(y), math.sin(y)
    R = ((cp * cy, sr * sp * cy - cr * sy, cr * sp * cy + sr * sy),
         (cp * sy, sr * sp * sy + cr * cy, cr * sp * sy - sr * cy),
         (-sp, sr * cp, cr * cp))
    return tuple(R[0][i] * fn + R[1][i] * fe + R[2][i] * fd for i in range(3))


def _quat(roll, pitch, yaw):
    """w, x, y, z (Hamilton) of aerospace angles in degrees - what svcore/formula.py q2roll / q2pitch / q2yaw undo"""
    r, p, y = (math.radians(a) / 2 for a in (roll, pitch, yaw))
    cr, sr, cp, sp, cy, sy = math.cos(r), math.sin(r), math.cos(p), math.sin(p), math.cos(y), math.sin(y)
    return (cr * cp * cy + sr * sp * sy, sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy)


def lag(prev, want, tau, dt):
    return prev + (want - prev) * (1 - math.exp(-dt / tau))


# MT4 (owner, 2026-12-08: "wherever the app finds things by itself, offer the user to build such a recording"): the
# recording made part by part - Help ▸ Name your signals ▸ *Make this recording* picks the finds it wants. The parts (the
# finds of found.ts), in the columns' order; DEFAULT_PARTS is the example recording (the same bytes as before MT4).
PARTS = ["states", "guidance", "aim", "objects", "truthnav", "pairs", "imu", "copies", "effort", "angles", "bytes",
         "sixdof", "sensors", "loops", "rates", "servos", "mixer"]
DEFAULT_PARTS = ["states", "objects", "truthnav", "pairs", "copies", "effort"]


def columns(parts, position="lla"):
    """The header of a recording with these parts; position: "lla" (lat / lon / alt), "xyz" (posx / posy / posz in
    metres, NED, from an origin group) or "ecef" (posx / posy / posz from the Earth's centre, no origin - N1)."""
    parts = set(parts)
    if "truthnav" in parts:
        parts.add("objects")                       # truth vs navigation: two objects of one platform
    cols = ["time"]
    if "states" in parts:
        cols.append("mode")
    if "guidance" in parts:                        # N9: what guidance asks of control - its own command / response pair too
        cols += ["gdn.wp", "gdn.dist_wp", "gdn.course_cmd", "gdn.course"]

    def obj(p):
        pos = [f"{p}.lat", f"{p}.lon", f"{p}.alt"] if position == "lla" else [f"{p}.posx", f"{p}.posy", f"{p}.posz"]
        return pos + [f"{p}.att.roll", f"{p}.att.pitch", f"{p}.att.yaw"] + \
            ([f"{p}.vel.n", f"{p}.vel.e", f"{p}.vel.d"] if "truthnav" in parts else [])
    if "aim" in parts:                             # N10: points aimed at - a waypoint per phase, one fixed target
        cols += ["wp.lat", "wp.lon", "target.lat", "target.lon", "target.alt"]
    if "objects" in parts:
        cols += obj("6dof")
        if "truthnav" in parts:
            cols += obj("ins")
        if position == "xyz":                      # a local position is placed by its origin; ECEF needs none
            cols += ["origin.lat", "origin.lon", "origin.alt"]
    if "pairs" in parts:
        cols += ["ctrl.roll_cmd", "ctrl.roll", "ctrl.alt_cmd", "ctrl.alt", "ctrl.speed_cmd", "ctrl.speed"]
    if "imu" in parts:                             # N7: one IMU in the body (m/s², rad/s) - the navigation checks use it
        cols += ["imu.acc_x", "imu.acc_y", "imu.acc_z", "imu.gyro_x", "imu.gyro_y", "imu.gyro_z"]
    if "copies" in parts:
        cols += ["imu[0].ax", "imu[0].ay", "imu[0].az", "imu[1].ax", "imu[1].ay", "imu[1].az"]
    if "effort" in parts:
        cols += ["act.servo_elevator", "act.throttle"]
    if "angles" in parts:                          # N3: an attitude as a quaternion only (no angles of its own)
        cols += ["ahrs.qw", "ahrs.qx", "ahrs.qy", "ahrs.qz"]
    if "bytes" in parts:
        cols += [f"byte_{i}" for i in range(8)]
    # N16: the chain end to end - the 6-DOF's own extras, sensors, guidance loops, attitude / rate loops, servos, a mixer
    if "sixdof" in parts:                          # beside the 6-DOF's position and attitude (objects)
        cols += ["6dof.alpha", "6dof.beta", "6dof.nz", "6dof.p", "6dof.q", "6dof.r", "6dof.mass",
                 "6dof.thrust", "6dof.Ixx", "6dof.Iyy", "6dof.Izz", "6dof.cg_x"]     # N16b: the mass properties too
    if "sensors" in parts:
        cols += ["gps.lat", "gps.lon", "gps.alt", "baro.alt", "mag.heading", "airspeed.ias"]
    if "loops" in parts:
        cols += ["gdn.acc_y_cmd", "gdn.acc_y", "gdn.alt_cmd", "gdn.alt", "gdn.speed_cmd", "gdn.speed", "gdn.spd_weight"]
    if "rates" in parts:
        cols += ["ctrl.roll_cmd", "ctrl.roll", "ctrl.pitch_cmd", "ctrl.pitch", "ctrl.p_cmd", "ctrl.p", "ctrl.q_cmd", "ctrl.q"]
    if "servos" in parts:
        for x in SURFACES:
            cols += [f"act.{x}_cmd", f"act.{x}"]
    if "mixer" in parts:
        cols += ["mix.roll", "mix.pitch", "mix.yaw", "mix.thrust"] + [f"act.{x}_cmd" for x in SURFACES] + ["act.motor"]
    if "lanes" in parts:                           # GN8: a second navigation solution (its roll logged in radians)
        cols += ["ekf.lat", "ekf.lon", "ekf.alt", "ekf.att.roll", "ekf.att.pitch", "ekf.att.yaw", "ekf.vel.n", "ekf.vel.e", "ekf.vel.d"]
    return list(dict.fromkeys(cols))             # a column two parts share is written once


SURFACES = ["aileron_l", "aileron_r", "vtail_l", "vtail_r"]
LIMITS = {"aileron_l": 20.0, "aileron_r": 20.0, "vtail_l": 25.0, "vtail_r": 25.0}   # each surface's stop (deg)
SERVO_RATE = 120.0                                                                  # deg/s


def _truth_steps(variant=0.0):
    """The truth's own motion, step by step (no randomness): t, the commands, and roll / speed / alt / climb / pitch /
    yaw / north / east - what build() flies, so the waypoints can be placed on the path flown before it is written."""
    dt = 1.0 / RATE
    n = e = 0.0
    alt, roll, speed, yaw = ALT0, 0.0, 15.0, 30.0
    for i in range(RATE * DURATION + 1):
        t = i * dt
        rc, ac, sc = commands(t)
        sc += variant
        roll = lag(roll, rc, 0.8, dt)
        speed = lag(speed, sc, 4.0, dt)
        climb = max(-4.0, min(5.0, 0.15 * (ac - alt)))
        alt += climb * dt
        pitch = math.degrees(math.atan2(climb, max(speed, 1.0)))
        yaw = (yaw + math.degrees(G * math.tan(math.radians(roll)) / max(speed, 1.0)) * dt) % 360
        n += speed * math.cos(math.radians(yaw)) * dt
        e += speed * math.sin(math.radians(yaw)) * dt
        yield t, (rc, ac, sc), (roll, speed, alt, climb, pitch, yaw, n, e)


def waypoints(variant=0.0, faults=False):
    """N16: one waypoint per phase - where the vehicle is at the phase's end (the path flown passes through it), the
    target where it ends up; faults: the cruise's waypoint 150 m to the right of where the vehicle passes (a waypoint
    missed, and the leg to it off its line)."""
    cos0 = math.cos(math.radians(LAT0))
    ends = {}
    last = None
    for t, _, s in _truth_steps(variant):
        ends[phase(t)] = s
        last = s
    out = {}
    for ph, (_, _, alt, _, _, yaw, n, e) in ends.items():
        if faults and ph == "CRUISE":
            c = math.radians(yaw + 90.0)
            n, e = n + 150.0 * math.cos(c), e + 150.0 * math.sin(c)
        out[ph] = (LAT0 + math.degrees(n / R_EARTH), LON0 + math.degrees(e / (R_EARTH * cos0)))
    _, _, alt, _, _, _, n, e = last
    target = (LAT0 + math.degrees((n + 12.0) / R_EARTH), LON0 + math.degrees(e / (R_EARTH * cos0)), alt)
    return out, target


def build(path, parts=DEFAULT_PARTS, position="lla", seed=20261126, variant=0.0, faults=False, gn8=False):
    """Write one recording with these parts (columns()) to `path`. variant: a run of a set (the envelope) - the same
    flight a little faster / with other noise (0 = the example). faults (N13, the end-to-end example): three things for
    the events to find - flown by hand 112-132 s (mode MANUAL: the roll follows the pilot, not ctrl.roll_cmd), the
    INS's velocity jumping 6 m/s north for 6 s from 170 s (its checks against the position and the IMU fail), and its
    position walking 25 m away from the truth between 185 and 200 s. gn8 (the GN round): every chain check something to
    find - a second navigation solution with a reset and its roll in radians (the planted unit mix-up), a frequency sweep
    in the roll-rate command (82-98 s), the command chain changing with the mode (MANUAL: straight to the surfaces;
    ATT_HOLD: through the attitude, no acceleration command), the model file's mixer (svcore/chain_mix)."""
    cols = columns(parts, position)
    want = set(cols)
    rnd = random.Random(seed)
    rnd2 = random.Random(seed + 16)                 # N16's parts draw from their own stream: the older parts' bytes stay
    rnd3 = random.Random(seed + 32)                 # GN8's: the same
    dt = 1.0 / RATE
    wps, target = waypoints(variant, faults) if "wp.lat" in want else ({}, None)
    chain = {"roll_m": 0.0, "pitch_m": 0.0, "srv": {x: 0.0 for x in SURFACES}, "gps": None, "base": None, "gn8": gn8}
    rows = [",".join(cols)]
    n = e = 0.0
    alt, roll, speed, yaw, pitch = ALT0, 0.0, 15.0, 30.0, 0.0       # a catapult launch: 15 m/s at once
    drift_n = drift_e = 0.0
    prev = None
    cos0 = math.cos(math.radians(LAT0))
    for i in range(RATE * DURATION + 1):
        t = i * dt
        rc, ac, sc = commands(t)
        sc += variant
        roll = lag(roll, rc, 0.8, dt)
        speed = lag(speed, sc, 4.0, dt)
        climb = max(-4.0, min(5.0, 0.15 * (ac - alt)))
        alt += climb * dt
        pitch = math.degrees(math.atan2(climb, max(speed, 1.0)))
        yaw = (yaw + math.degrees(G * math.tan(math.radians(roll)) / max(speed, 1.0)) * dt) % 360
        vn, ve, vd = speed * math.cos(math.radians(yaw)), speed * math.sin(math.radians(yaw)), -climb
        n += vn * dt
        e += ve * dt
        lat = LAT0 + math.degrees(n / R_EARTH)
        lon = LON0 + math.degrees(e / (R_EARTH * cos0))
        # the INS: a slow drift, a heading bias, noise
        drift_n += rnd.gauss(0.0, 0.02)
        drift_e += rnd.gauss(0.0, 0.02)
        in_n, in_e = n + drift_n + 0.01 * t, e + drift_e
        ilat = LAT0 + math.degrees(in_n / R_EARTH)
        ilon = LON0 + math.degrees(in_e / (R_EARTH * cos0))
        ins = [ilat, ilon, alt + rnd.gauss(0.0, 0.6), roll + rnd.gauss(0.0, 0.3), pitch + rnd.gauss(0.0, 0.3),
               (yaw + 0.8 + rnd.gauss(0.0, 0.2)) % 360, vn + rnd.gauss(0.0, 0.15), ve + rnd.gauss(0.0, 0.15),
               vd + rnd.gauss(0.0, 0.1)]
        # N7: what an IMU on the platform feels - the specific force in the body (forward, right, down) and the body rates,
        # from the truth's own motion, so the navigation checks pass on it (before N7: a rough forward / sideways guess)
        if prev is None:
            prev = (vn, ve, vd, roll, pitch, yaw)
        an, ae, ad = (vn - prev[0]) / dt, (ve - prev[1]) / dt, (vd - prev[2]) / dt
        ax, ay, az = _body(an, ae, ad - G, roll, pitch, yaw)
        dr, dp = math.radians(roll - prev[3]) / dt, math.radians(pitch - prev[4]) / dt
        dy = math.radians((yaw - prev[5] + 180) % 360 - 180) / dt
        sr, cr, sp_, cp_ = math.sin(math.radians(roll)), math.cos(math.radians(roll)), math.sin(math.radians(pitch)), math.cos(math.radians(pitch))
        gyro = (dr - dy * sp_, dp * cr + dy * cp_ * sr, -dp * sr + dy * cp_ * cr)
        prev = (vn, ve, vd, roll, pitch, yaw)
        imu0 = [ax + rnd.gauss(0.0, 0.05), ay + rnd.gauss(0.0, 0.05), az + rnd.gauss(0.0, 0.05)]
        bad = 0.02 * (t - 150.0) if t > 150.0 else 0.0                         # the second copy drifts away
        imu1 = [ax + bad + rnd.gauss(0.0, 0.05), ay + rnd.gauss(0.0, 0.05), az + rnd.gauss(0.0, 0.05)]
        elev = max(-25.0, min(25.0, -2.0 * climb + rnd.gauss(0.0, 0.3)))
        thr = max(0.0, min(100.0, 45.0 + 4.0 * (sc - speed) + 12.0 * climb))
        if position == "ecef":                         # N1: the same flight from the Earth's centre (WGS-84)
            ex, ey, ez = _ecef(lat, lon, alt)
            ix, iy, iz = _ecef(ilat, ilon, ins[2])
        else:
            ex = ey = ez = ix = iy = iz = 0.0
        roll_meas = roll + rnd.gauss(0.0, 0.2)           # drawn every row, used or not: one random stream for every part
        v = {"time": f"{t:.1f}", "mode": phase(t),
             "6dof.lat": f"{lat:.8f}", "6dof.lon": f"{lon:.8f}", "6dof.alt": f"{alt:.2f}",
             "6dof.posx": f"{ex:.3f}" if position == "ecef" else f"{n:.3f}", "6dof.posy": f"{ey:.3f}" if position == "ecef" else f"{e:.3f}",
             "6dof.posz": f"{ez:.3f}" if position == "ecef" else f"{-(alt - ALT0):.3f}",
             "6dof.att.roll": f"{roll:.3f}", "6dof.att.pitch": f"{pitch:.3f}", "6dof.att.yaw": f"{yaw:.3f}",
             "6dof.vel.n": f"{vn:.3f}", "6dof.vel.e": f"{ve:.3f}", "6dof.vel.d": f"{vd:.3f}",
             "ins.lat": f"{ins[0]:.8f}", "ins.lon": f"{ins[1]:.8f}", "ins.alt": f"{ins[2]:.3f}",
             "ins.posx": f"{ix:.3f}" if position == "ecef" else f"{in_n:.3f}", "ins.posy": f"{iy:.3f}" if position == "ecef" else f"{in_e:.3f}",
             "ins.posz": f"{iz:.3f}" if position == "ecef" else f"{-(ins[2] - ALT0):.3f}",
             "ins.att.roll": f"{ins[3]:.3f}", "ins.att.pitch": f"{ins[4]:.3f}", "ins.att.yaw": f"{ins[5]:.3f}",
             "ins.vel.n": f"{ins[6]:.3f}", "ins.vel.e": f"{ins[7]:.3f}", "ins.vel.d": f"{ins[8]:.3f}",
             "origin.lat": f"{LAT0:.8f}", "origin.lon": f"{LON0:.8f}", "origin.alt": f"{ALT0:.2f}",
             "ctrl.roll_cmd": f"{rc:.1f}", "ctrl.roll": f"{roll_meas:.3f}", "ctrl.alt_cmd": f"{ac:.1f}", "ctrl.alt": f"{alt:.2f}",
             "ctrl.speed_cmd": f"{sc:.1f}", "ctrl.speed": f"{speed:.3f}",
             "imu[0].ax": f"{imu0[0]:.4f}", "imu[0].ay": f"{imu0[1]:.4f}", "imu[0].az": f"{imu0[2]:.4f}",
             "imu[1].ax": f"{imu1[0]:.4f}", "imu[1].ay": f"{imu1[1]:.4f}", "imu[1].az": f"{imu1[2]:.4f}",
             "act.servo_elevator": f"{elev:.2f}", "act.throttle": f"{thr:.1f}"}
        if "gdn.wp" in want:
            k_wp = [p for _, p in PHASES].index(phase(t))
            t_next = next((t0 for t0, _ in PHASES if t0 > t), DURATION)
            v["gdn.wp"] = str(k_wp)
            v["gdn.dist_wp"] = f"{max(0.0, (t_next - t) * speed):.1f}"
            v["gdn.course_cmd"] = f"{(yaw + 2.0 * (rc - roll)) % 360:.2f}"   # a course asked ahead while the bank builds
            v["gdn.course"] = f"{yaw:.3f}"
        if "wp.lat" in want and target is not None:    # N16: the waypoint of this phase - on the path flown
            wla, wlo = wps[phase(t)]
            v["wp.lat"], v["wp.lon"] = f"{wla:.8f}", f"{wlo:.8f}"
            v["target.lat"], v["target.lon"], v["target.alt"] = f"{target[0]:.8f}", f"{target[1]:.8f}", f"{target[2]:.2f}"
        _chain(v, chain, rnd2, t, dt, (rc, ac, sc), (roll, speed, alt, climb, pitch, yaw, lat, lon), gyro, faults)
        if "imu.acc_x" in want:
            for k, x in zip(("acc_x", "acc_y", "acc_z", "gyro_x", "gyro_y", "gyro_z"), (ax, ay, az, *gyro)):
                v[f"imu.{k}"] = f"{x:.4f}"
        if "ahrs.qw" in want:
            for k, q in zip(("qw", "qx", "qy", "qz"), _quat(roll, pitch, yaw)):
                v[f"ahrs.{k}"] = f"{q:.6f}"
        if "byte_0" in want:
            # one status message per row: a sync byte, an id, a counter, the phase, the altitude (dm, int16 LE), the
            # throttle, a checksum (the sum of the others, modulo 256) - Messages finds the framing by itself
            a = max(-32768, min(32767, int(round(alt * 10)))) & 0xFFFF
            msg = [0xA5, 0x10, i & 0xFF, [p for _, p in PHASES].index(phase(t)), a & 0xFF, a >> 8, int(thr) & 0xFF]
            msg.append(sum(msg) & 0xFF)
            for k, b in enumerate(msg):
                v[f"byte_{k}"] = str(b)
        if gn8:
            _gn8(v, rnd3, t, (lat, lon, alt, roll, pitch, yaw, vn, ve, vd), want)
        if faults:
            if 112.0 <= t < 132.0:                      # flown by hand: another channel, the loop's command not followed
                if "mode" in v:
                    v["mode"] = "MANUAL"
                v["ctrl.roll"] = f"{15.0 * math.sin(0.9 * (t - 112.0)):.3f}"
            if 170.0 <= t < 176.0 and "ins.vel.n" in want:
                v["ins.vel.n"] = f"{ins[6] + 6.0:.3f}"
            if 185.0 <= t < 200.0 and "ins.lat" in want:
                off = 25.0 * (t - 185.0) / 15.0
                v["ins.lat"] = f"{ins[0] + math.degrees(off / R_EARTH):.8f}"
        rows.append(",".join(v[c] for c in cols))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", newline="\n") as fh:
        fh.write("\n".join(rows) + "\n")
    if faults and "6dof.alpha" in want:
        write_model(os.path.join(os.path.dirname(os.path.abspath(path)), os.path.splitext(os.path.basename(path))[0] + ".model.json"), faults=True, mixer=gn8)
    return path


SWEEP = (82.0, 98.0, 0.2, 2.0, 6.0)                 # GN8: from, to (s), from, to (Hz), amplitude (deg/s)


def _sweep(t):
    """the chirp added to the roll-rate command (exponential, SWEEP) - 0 outside it"""
    t0, t1, f0, f1, a = SWEEP
    if not t0 <= t < t1:
        return 0.0
    d = t1 - t0
    return a * math.sin(2 * math.pi * f0 * d / math.log(f1 / f0) * (math.exp((t - t0) / d * math.log(f1 / f0)) - 1))


def _gn8(v, rnd, t, truth, want):
    """GN8's columns and changes of one row: the second solution (ekf.*: other noise, a 9 m reset at 120 s, its roll in
    radians), the mode's command chain (MANUAL: no acceleration, attitude or rate command - the pilot on the surfaces;
    ATT_HOLD 132-140 s: the attitude commanded with no acceleration command)"""
    lat, lon, alt, roll, pitch, yaw, vn, ve, vd = truth
    g = [rnd.gauss(0.0, 1.0) for _ in range(9)]
    walk = 9.0 if t < 120.0 else 0.0                   # it walks 9 m north, then resets onto the truth
    walk = min(walk, 9.0 * t / 120.0)
    v["ekf.lat"] = f"{lat + math.degrees((walk + 0.8 * g[0]) / R_EARTH):.8f}"
    v["ekf.lon"] = f"{lon + math.degrees(0.8 * g[1] / (R_EARTH * math.cos(math.radians(LAT0)))):.8f}"
    v["ekf.alt"] = f"{alt + 0.8 * g[2]:.3f}"
    v["ekf.att.roll"] = f"{math.radians(roll + 0.3 * g[3]):.5f}"       # the planted unit mix-up: radians among degrees
    v["ekf.att.pitch"] = f"{pitch + 0.3 * g[4]:.3f}"
    v["ekf.att.yaw"] = f"{(yaw + 0.3 * g[5]) % 360:.3f}"
    v["ekf.vel.n"], v["ekf.vel.e"], v["ekf.vel.d"] = (f"{x + 0.2 * gg:.3f}" for x, gg in zip((vn, ve, vd), g[6:9]))
    if 112.0 <= t < 132.0:
        for k in ("gdn.acc_y_cmd", "gdn.acc_y", "ctrl.roll_cmd", "ctrl.p_cmd"):
            v[k] = ""
    elif 132.0 <= t < 140.0:
        v["mode"] = "ATT_HOLD"
        v["gdn.acc_y_cmd"] = v["gdn.acc_y"] = ""


def _chain(v, c, rnd, t, dt, cmd, truth, gyro, faults):
    """N16's columns of one row (every value drawn every row, used or not: one random stream for these parts). c: what
    carries from row to row (measured attitude, the servos' positions, the GPS's last fix). The faults, one per stage:
    the 6-DOF's alpha passing 20° at 150 s, the magnetometer 8° off, the GPS silent 60-64 s, the pitch-rate loop
    oscillating 160-170 s, the right aileron's servo moving at most 30°/s; the model file's Cnb with the wrong sign
    (write_model)."""
    rc, ac, sc = cmd
    roll, speed, alt, climb, pitch, yaw, lat, lon = truth
    g = [rnd.gauss(0.0, 1.0) for _ in range(16)]
    # the 6-DOF's extras: alpha from the lift the turn and the climb need, a small sideslip, the load factor, body rates
    nz = 1.0 / max(0.2, math.cos(math.radians(roll)))
    alpha = 1.5 + 4.0 * nz * (20.0 / max(speed, 5.0)) ** 2
    if faults and 150.0 <= t < 150.6:
        alpha = 24.0                                       # a stall warning: alpha past its bound
    v["6dof.alpha"], v["6dof.beta"], v["6dof.nz"] = f"{alpha:.3f}", f"{0.4 * math.sin(0.05 * t):.3f}", f"{nz:.4f}"
    v["6dof.p"], v["6dof.q"], v["6dof.r"] = (f"{x:.5f}" for x in gyro)
    mass = 13.5 - 0.002 * t                                # fuel burnt: the mass, its inertia and the CG move with it
    v["6dof.mass"] = f"{mass:.4f}"
    I = MODEL["inertia"]
    for k in ("Ixx", "Iyy", "Izz"):
        v[f"6dof.{k}"] = f"{I[k] * mass / MODEL['mass']:.4f}"
    v["6dof.cg_x"] = f"{MODEL['cg']['x'] + 0.015 * (MODEL['mass'] - mass):.4f}"
    m_thr0 = max(0.0, min(100.0, 45.0 + 4.0 * (sc - speed) + 12.0 * climb))
    v["6dof.thrust"] = f"{thrust_of(speed, m_thr0 / 100.0):.3f}"
    # sensors: a GPS at 5 Hz 0.2 s late, a barometer 2 m high, a magnetometer, an airspeed sensor
    hist = c.setdefault("hist", [])
    hist[:] = (hist + [(lat, lon, alt)])[-3:]
    old = hist[0]
    if c["gps"] is None or round(t * 10) % 2 == 0:
        c["gps"] = (old[0] + math.degrees(1.2 * g[0] / R_EARTH), old[1] + math.degrees(1.2 * g[1] / (R_EARTH * math.cos(math.radians(LAT0)))), old[2] + 2.0 * g[2])
    gps_off = faults and 60.0 <= t < 64.0
    v["gps.lat"], v["gps.lon"], v["gps.alt"] = ("", "", "") if gps_off else (f"{c['gps'][0]:.8f}", f"{c['gps'][1]:.8f}", f"{c['gps'][2]:.2f}")
    v["baro.alt"] = f"{alt + 2.0 + 0.5 * g[3]:.2f}"
    v["mag.heading"] = f"{(yaw + (8.0 if faults else 0.0) + 1.0 * g[4]) % 360:.2f}"
    v["airspeed.ias"] = f"{speed + 0.3 * g[5]:.3f}"
    # guidance: lateral acceleration, altitude and speed loops; TECS's speed weight per phase (take-off: speed first)
    v["gdn.acc_y_cmd"], v["gdn.acc_y"] = f"{G * math.tan(math.radians(rc)):.3f}", f"{G * math.tan(math.radians(roll)) + 0.1 * g[6]:.3f}"
    v["gdn.alt_cmd"], v["gdn.alt"] = f"{ac:.1f}", f"{alt + 0.3 * g[7]:.2f}"
    v["gdn.speed_cmd"], v["gdn.speed"] = f"{sc:.1f}", f"{speed + 0.1 * g[8]:.3f}"
    v["gdn.spd_weight"] = {"TAKEOFF": "2.0", "DESCENT": "0.5"}.get(phase(t), "1.0")
    # control: attitude loops (the measured attitude a little behind) and rate loops (deg/s)
    k = (1 - math.exp(-dt / 0.15)) / dt                    # the attitude loop: the measured attitude 0.15 s behind
    p_cmd, q_cmd = (roll - c["roll_m"]) * k, (pitch - c["pitch_m"]) * k      # the rates it asks for (deg/s)
    c["roll_m"] = lag(c["roll_m"], roll, 0.15, dt)
    c["pitch_m"] = lag(c["pitch_m"], pitch, 0.15, dt)
    c["p"] = lag(c.get("p", 0.0), p_cmd, 0.04, dt)        # the rate loops: a little slower still
    c["q"] = lag(c.get("q", 0.0), q_cmd, 0.04, dt)
    v["ctrl.pitch_cmd"], v["ctrl.pitch"] = f"{pitch:.3f}", f"{c['pitch_m'] + 0.1 * g[9]:.3f}"
    v["ctrl.roll_cmd"] = f"{rc:.1f}"
    v.setdefault("ctrl.roll", f"{roll + 0.2 * g[10]:.3f}")
    p_meas, q_meas = c["p"], c["q"]
    if c.get("gn8"):                                       # GN8: a frequency sweep in the roll-rate command, answered by
        x = _sweep(t)                                      # the rate loop as a second-order response (1 Hz, ζ 0.3)
        wn, z = 2 * math.pi * 1.0, 0.3
        y, yd = c.get("sw", (0.0, 0.0))
        for _ in range(20):
            ydd = wn * wn * (x - y) - 2 * z * wn * yd
            yd += ydd * dt / 20
            y += yd * dt / 20
        c["sw"] = (y, yd)
        p_cmd += x
        p_meas += y
    if faults and 160.0 <= t < 170.0:
        q_meas += 8.0 * math.sin(2 * math.pi * 1.5 * t)    # the pitch-rate loop rings: a gain too high
    v["ctrl.p_cmd"], v["ctrl.p"] = f"{p_cmd:.3f}", f"{p_meas + 0.05 * g[11]:.3f}"
    v["ctrl.q_cmd"], v["ctrl.q"] = f"{q_cmd:.3f}", f"{q_meas + 0.02 * g[12]:.3f}"
    # the mixer: roll / pitch / yaw / thrust demands -> two ailerons and a V-tail (each surface to its stop) and a motor
    m_roll = 4.0 * (rc - roll) + 0.8 * roll
    m_pitch = -2.0 * climb + 0.3 * g[13]
    m_yaw = 0.15 * roll
    m_thr = max(0.0, min(100.0, 45.0 + 4.0 * (sc - speed) + 12.0 * climb))
    v["mix.roll"], v["mix.pitch"], v["mix.yaw"], v["mix.thrust"] = f"{m_roll:.3f}", f"{m_pitch:.3f}", f"{m_yaw:.3f}", f"{m_thr:.2f}"
    want = {"aileron_l": m_roll, "aileron_r": -m_roll, "vtail_l": m_pitch + m_yaw, "vtail_r": m_pitch - m_yaw}
    for k, (x, d) in enumerate(want.items()):
        cmd_ = max(-LIMITS[x], min(LIMITS[x], d))
        rate = 30.0 if faults and x == "aileron_r" else SERVO_RATE        # a slow servo: the right aileron lags its command
        step = max(-rate * dt, min(rate * dt, cmd_ - c["srv"][x]))
        c["srv"][x] += step
        v[f"act.{x}_cmd"] = f"{cmd_:.3f}"
        v[f"act.{x}"] = f"{c['srv'][x] + 0.05 * g[14] * (1 if k % 2 else -1):.3f}"
    v["act.motor"] = f"{m_thr:.2f}"


# N16: the model template (svcore/chain_model_template.json - the guide shows the same file)
MODEL = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "chain_model_template.json"), encoding="utf-8"))


def thrust_of(speed, throttle):
    """N16b: the model's thrust table (N) at a speed (m/s) and a throttle (0..1) - bilinear, held at its edges"""
    T = MODEL["thrust"]
    sp, th, tab = T["speed"], T["throttle"], T["table"]

    def idx(xs, x):
        x = max(xs[0], min(xs[-1], x))
        k = max(0, min(len(xs) - 2, next((i for i in range(len(xs) - 1) if x <= xs[i + 1]), len(xs) - 2)))
        return k, (x - xs[k]) / (xs[k + 1] - xs[k])
    i, a = idx(sp, speed)
    j, b = idx(th, throttle)
    row = lambda r: tab[r][j] + b * (tab[r][j + 1] - tab[r][j])          # noqa: E731
    return row(i) + a * (row(i + 1) - row(i))


def write_model(path, faults=False, mixer=False):
    """N16: the model's parameters file beside the recording; faults: Cnb with the wrong sign (directionally unstable);
    mixer (GN8): the vehicle's mixer as a matrix - each output's share of roll / pitch / yaw / thrust"""
    m = json.loads(json.dumps(MODEL))
    if faults:
        m["aero"]["Cnb"] = -0.075
    if mixer:
        m["mixer"] = {"aileron_l": {"roll": 1.0}, "aileron_r": {"roll": -1.0}, "vtail_l": {"pitch": 1.0, "yaw": 1.0},
                      "vtail_r": {"pitch": 1.0, "yaw": -1.0}, "motor": {"thrust": 1.0}}
    with open(path, "w", newline="\n", encoding="utf-8") as fh:
        fh.write(json.dumps(m, indent=2, ensure_ascii=False) + "\n")
    return path


END_TO_END = ["states", "guidance", "aim", "objects", "truthnav", "sixdof", "sensors", "imu", "loops", "rates", "servos", "mixer"]   # = the app's header (found.test.ts)


def gnc_example(out=None):
    """N13 / N16: the end-to-end example - every stage (the 6-DOF and its model file, sensors, a navigation solution,
    guidance loops with their waypoints and target, attitude and rate loops, servos, a V-tail mixer, the modes) and a
    fault in each for the checks to find (build(faults=True))."""
    path = build(os.path.join(out or REPO_EXAMPLES, "gnc_end_to_end", "mission_run.csv"), END_TO_END + ["lanes"], faults=True, gn8=True)
    print("wrote", path)
    return path


def main(out=None):
    folder = os.path.join(out or REPO_EXAMPLES, "automations")
    path = build(os.path.join(folder, "platform_run.csv"))
    print("wrote", path)
    return path


if __name__ == "__main__":
    main()
