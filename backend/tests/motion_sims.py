"""Flights whose end is known, for tests/test_motion_estimate.py: a point mass flown by simple commands, then recorded as a cheap receiver and
an attitude sensor would (as docs/dev/sketches/v165/energy.py): a GPS error of 0.5 m that wanders over 10 s, 5 cm of jitter, a heading 1 degree off."""
import math

import numpy as np

G, R = 9.80665, 6378137.0
LAT, LON = 32.6, 35.2
WIND = (5.0, -3.0)                               # where the air goes: north, east (m/s)
DT = 0.02


def drag(V, n):
    """of the weight: the best glide of 12.6 at 25 m/s"""
    return 0.045 / 625 * V * V + 0.035 * 625 * n * n / (V * V)


def winged(legs, wind=WIND, h0=500.0, up=0.0):
    """legs: (seconds, "level" | "glide" | a descent angle in degrees with the motor, bank in degrees). Until the ground, 0 m."""
    x = y = psi = gam = t = 0.0
    h, V, rows = h0, 25.0, []
    for T, what, bank in legs:
        for _ in range(int(T / DT)):
            b = math.radians(bank)
            n = math.cos(gam) / math.cos(b)
            D = drag(V, n)
            if what == "glide":
                want, tw = math.asin(max(-.5, min(.5, -D - .05 * (25 - V)))), 0.0
            else:
                want = 0.0 if what == "level" else -math.radians(what)
                tw = max(0.0, D + math.sin(gam) + .05 * (25 - V))
            gam += (want - gam) * DT / 1.5
            V += G * (tw - D - math.sin(gam)) * DT
            psi += G * math.tan(b) / V * DT
            x += (V * math.cos(gam) * math.cos(psi) + wind[0]) * DT
            y += (V * math.cos(gam) * math.sin(psi) + wind[1]) * DT
            h += (V * math.sin(gam) + (up if what == "glide" else 0.0)) * DT
            t += DT
            rows.append((t, x, y, h, psi))
            if h <= 0:
                return np.array(rows)
    return np.array(rows)


CIRCUIT = [(40, "level", 0), (30, "level", 24), (50, "level", 0), (35, "level", -22), (40, "level", 0), (30, "level", 20), (20, "level", 0)]


def glider():
    """circuits with the motor; it stops at 245 s, one turn, down to the ground"""
    return winged(CIRCUIT + [(60, "glide", 0), (25, "glide", -20), (600, "glide", 0)])


def motor_on():
    """circuits, then an approach at 4 degrees under power, with the last turn at 200 m"""
    return winged([(a, b, c) for a, b, c in CIRCUIT] + [(170, 4.0, 0), (25, 4.0, 15), (600, 4.0, 0)])


def missile(wind=(0.0, 0.0)):
    """14 s of motor, then a body with its drag (3000 kg/m2) in the standard atmosphere"""
    from svcore.ballistic import density
    v = np.array([60.0, 20.0, 110.0]); p = np.array([0.0, 0.0, 1.0]); t = 0.0; rows = []
    w = np.array([wind[0], wind[1], 0.0])
    while p[2] > 0:
        a = v - w
        s = float(np.linalg.norm(a))
        acc = np.array([0, 0, -G]) - float(density(p[2])) * s * a / 6000.0 + (40.0 * a / s if t < 14 else 0.0)
        v = v + acc * DT; p = p + v * DT; t += DT
        rows.append((t, *p, math.atan2(v[1], v[0])))
    return np.array(rows)


def _drone(goals):
    """a multirotor led from goal to goal: (north, east, up, speed); it stands `wait` seconds at each when a fifth number says so"""
    p = np.array([0.0, 0.0, 0.0]); v = np.zeros(3); t = 0.0; rows = []; yaw = 0.0
    for g in goals:
        to, speed, wait = np.array(g[:3], dtype=float), g[3], g[4] if len(g) > 4 else 0.0
        left = wait
        while True:
            d = to - p; far = float(np.linalg.norm(d))
            want = d / max(far, 1e-6) * min(speed, far / 1.0 + (0.3 if to[2] <= 0 else 0.0)) if wait or to[2] <= 0 else d / max(far, 1e-6) * speed
            v = v + np.clip((want - v) / 1.0, -5, 5) * DT
            p = p + v * DT; t += DT
            if math.hypot(v[0], v[1]) > 1:
                yaw = math.atan2(v[1], v[0])
            rows.append((t, *p, yaw))
            if p[2] <= 0 and to[2] <= 0:
                return np.array(rows)
            if far < max(1.0, speed if not wait else 1.0):
                left -= DT
                if left <= 0:
                    break
    return np.array(rows)


def hovers():
    return _drone([(0, 0, 40, 4, 5), (200, 0, 60, 10, 10), (200, 150, 60, 10, 10), (0, 0, 30, 10, 5), (0, 0, 0, 2.5)])


def fast():
    """never stands: 15 m/s all the way, and into the ground at 11 degrees"""
    return _drone([(40, 0, 60, 12), (500, 0, 120, 15), (500, 500, 120, 15), (-300, 500, 120, 15), (-300, 0, 120, 15), (300, 0, 0, 15)])


def recorded(P, seed=0, rate=5.0, slow=0.5, jitter=0.05, yaw_deg=1.0, alt0=0.0):
    """(lat, lon, alt) series and the heading (radians), as recorded; slow = 0 and jitter = 0: the truth"""
    rng = np.random.default_rng(seed)
    P = P[:: max(1, int(round(1 / rate / DT)))]
    n = len(P); w = np.zeros((n, 3)); a = math.exp(-1 / rate / 10.0)
    e = rng.normal(size=(n, 3)) * slow * math.sqrt(1 - a * a)
    for i in range(1, n):
        w[i] = a * w[i - 1] + e[i]
    q = P[:, 1:4] + w + rng.normal(0, jitter, (n, 3)) if jitter or slow else P[:, 1:4]
    t = P[:, 0]
    lat, lon = place(q[:, 0], q[:, 1])
    yaw = (P[:, 4] + np.radians(rng.normal(0, yaw_deg, n)) + math.pi) % (2 * math.pi) - math.pi
    return [(t, lat), (t, lon), (t, q[:, 2] + alt0)], (t, yaw)


def place(n, e):
    return LAT + np.degrees(np.asarray(n) / R), LON + np.degrees(np.asarray(e) / (R * math.cos(math.radians(LAT))))
