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
PARTS = ["states", "guidance", "aim", "objects", "truthnav", "pairs", "imu", "copies", "effort", "angles", "bytes"]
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
    return cols


def build(path, parts=DEFAULT_PARTS, position="lla", seed=20261126, variant=0.0, faults=False):
    """Write one recording with these parts (columns()) to `path`. variant: a run of a set (the envelope) - the same
    flight a little faster / with other noise (0 = the example). faults (N13, the end-to-end example): three things for
    the events to find - flown by hand 112-132 s (mode MANUAL: the roll follows the pilot, not ctrl.roll_cmd), the
    INS's velocity jumping 6 m/s north for 6 s from 170 s (its checks against the position and the IMU fail), and its
    position walking 25 m away from the truth between 185 and 200 s."""
    cols = columns(parts, position)
    want = set(cols)
    rnd = random.Random(seed)
    dt = 1.0 / RATE
    rows = [",".join(cols)]
    n = e = 0.0
    alt, roll, speed, yaw, pitch = ALT0, 0.0, 15.0, 30.0, 0.0       # a catapult launch: 15 m/s at once
    drift_n = drift_e = 0.0
    prev = None
    wp = None                                          # N10: the waypoint in force (lat, lon) and the phase it is for
    cos0 = math.cos(math.radians(LAT0))
    for i in range(RATE * DURATION + 1):
        t = i * dt
        rc, ac, sc = commands(t)
        sc += variant
        roll = lag(roll, rc, 0.8, dt)
        before = speed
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
        if "wp.lat" in want:
            if wp is None or wp[2] != phase(t):            # a new phase: the next waypoint 1.5 km along the course
                c = math.radians(yaw)
                wp = (lat + math.degrees(1500 * math.cos(c) / R_EARTH), lon + math.degrees(1500 * math.sin(c) / (R_EARTH * cos0)), phase(t))
            v["wp.lat"], v["wp.lon"] = f"{wp[0]:.8f}", f"{wp[1]:.8f}"
            v["target.lat"] = f"{LAT0 + math.degrees(3000 / R_EARTH):.8f}"
            v["target.lon"] = f"{LON0 + math.degrees(2000 / (R_EARTH * cos0)):.8f}"
            v["target.alt"] = f"{ALT0:.2f}"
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
    return path


END_TO_END = ["states", "guidance", "aim", "objects", "truthnav", "pairs", "imu", "effort"]


def gnc_example(out=None):
    """N13: the end-to-end example - every layer (guidance with its waypoints and target, control, actuators, a 6-DOF
    truth and its INS, one IMU, the modes) and three faults for the events to find (build(faults=True))."""
    path = build(os.path.join(out or REPO_EXAMPLES, "gnc_end_to_end", "mission_run.csv"), END_TO_END, faults=True)
    print("wrote", path)
    return path


def main(out=None):
    folder = os.path.join(out or REPO_EXAMPLES, "automations")
    path = build(os.path.join(folder, "platform_run.csv"))
    print("wrote", path)
    return path


if __name__ == "__main__":
    main()
