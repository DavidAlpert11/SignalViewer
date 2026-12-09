#!/usr/bin/env python3
"""
IN3 (owner, 2026-12-09): a multirotor inspects a bridge - one simulation, twelve Monte-Carlo simulation runs and the
field test of the same mission, all judged by ONE site file (svcore/site.py):

    site.json                      the bridge: a deck, two piers, two abutments, 32 points to photograph, the camera
    sim_run.csv                    the simulation (10 Hz, the whole chain: plan, 6-DOF truth, INS, GPS, sensors, IMU,
                                   guidance, attitude / rate loops, mixer, motors, gimbal, battery)
    field_test.csv                 the same mission flown for real: the reference is a post-processed track (`truth.*`),
                                   the wind, the lags and the GPS shadow under the deck are worse than the model's
    montecarlo/mc_01 ... mc_12.csv the simulation run 12 times with drawn parameters (5 Hz, the columns the site needs)

The story the files tell: the INS dead-reckons where the GPS is denied (under and beside the deck), so the vehicle
BELIEVES it flew the plan and photographed every point, while in the field the drift took it off the pier faces (and
nearly into one). The model is kinematic - the point is the navigation, not rotor physics: the controller flies the
navigation's position along the plan, so truth = plan (lagged) - navigation error + wind.

Local metres: x east, y north about (LAT0, LON0); the ground is 10 m above sea level. Seeded: byte for byte the same
on every run (plain Python, fixed number formats).

    python tools/make_bridge_inspection.py        # writes examples/bridge_inspection/
"""
import json
import math
import os
import random
from typing import Any, Dict, List, Sequence, Tuple

from . import REPO_EXAMPLES
from .make_automations_example import _body

R_EARTH = 6371008.8
LAT0, LON0 = 32.4000, 34.8700
GROUND = 10.0
G = 9.80665
DT = 0.1                                                    # 10 Hz

# ------------------------------------------------------------------------------------------------ the site


def latlon(x: float, y: float) -> Tuple[float, float]:
    """local metres east / north -> latitude, longitude (the flat conversion of svcore/site.py)"""
    return (LAT0 + math.degrees(y / R_EARTH), LON0 + math.degrees(x / (R_EARTH * math.cos(math.radians(LAT0)))))


def _box(x0: float, x1: float, y0: float, y1: float) -> List[List[float]]:
    return [[round(v, 8) for v in latlon(x, y)] for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def site_doc() -> Dict[str, Any]:
    structures = [
        {"name": "Deck", "points": _box(-40, 40, -4, 4), "base": 28, "top": 30, "color": "#8b949e"},
        {"name": "Pier 1", "points": _box(-21.5, -18.5, -3, 3), "top": 28},
        {"name": "Pier 2", "points": _box(18.5, 21.5, -3, 3), "top": 28},
        {"name": "West abutment", "points": _box(-44, -40, -4, 4), "top": 30},
        {"name": "East abutment", "points": _box(40, 44, -4, 4), "top": 30},
    ]
    pts: List[Tuple[str, float, float, float, Any]] = []  # name, x, y, alt, facing
    xs = list(range(-35, 36, 10))
    pts += [(f"S{i + 1}", x, -4, 29, 180) for i, x in enumerate(xs)]
    pts += [(f"N{i + 1}", x, 4, 29, 0) for i, x in enumerate(xs)]
    for n, x0 in ((1, -20), (2, 20)):
        for side, dx, face in (("W", -1.5, 270), ("E", 1.5, 90)):
            for lvl, lvl_alt in (("lo", 16), ("hi", 24)):
                pts.append((f"P{n}{side}-{lvl}", x0 + dx, 0, lvl_alt, face))
        pts += [(f"P{n}S", x0, -3, 20, 180), (f"P{n}N", x0, 3, 20, 0)]
    pts += [(f"U{i + 1}", x, 0, 28, None) for i, x in enumerate((-30, -10, 10, 30))]
    points = []
    for name, px, py, palt, face in pts:
        la, lo = latlon(px, py)
        p: Dict[str, Any] = {"name": name, "lat": round(la, 8), "lon": round(lo, 8), "alt": round(palt, 2)}
        if face is not None:
            p["facing"] = face
        points.append(p)
    la0, lo0 = latlon(0, 0)
    # the model is only drawn (look): the prisms above are what the clearance and the hidden points are judged on
    models = [{"name": "Bridge (model)", "file": "bridge.obj", "lat": round(la0, 8), "lon": round(lo0, 8), "alt": GROUND, "look": True}]
    return {"name": "Bridge inspection", "structures": structures, "models": models, "points": points,
            "sensor": {"range": 14, "minRange": 1.5, "fov": 80, "yaw": 0, "pitch": 0, "incidence": 75},
            "limits": {"clearance": 3, "collision": 0.6, "coverage": 90}}


# ------------------------------------------------------------------------------------------------ the 3D model

def bridge_mesh() -> Tuple[List[Tuple[float, float, float]], List[Tuple[int, int, int]]]:
    """A bridge for the maps (IN3 + the 3D models): the same dimensions as the site's prisms, in metres, z up, x east,
    y north, its origin on the ground at the site's origin. Cambered deck slab, two girders and cross-beams under it,
    curbs, posts and a handrail along both edges, two piers (footing, shaft, cap), two abutments with wing walls. Every
    part stays inside the prism of the same name (deck 18-20 m above the ground, piers to 18 m, abutments to 20 m), so
    what the vehicle is judged on is what the picture shows."""
    verts: List[Tuple[float, float, float]] = []
    faces: List[Tuple[int, int, int]] = []

    def box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> None:
        i = len(verts)
        verts.extend((x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1))     # bit 0 = x, 1 = y, 2 = z
        for a, b, c, d in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
            faces.extend([(i + a, i + b, i + c), (i + a, i + c, i + d)])
    # the slab: a grid across and along, its top cambered (0.15 m higher at the middle of the width)
    nx, ny = 40, 6
    x_at = [-40.0 + 80.0 * i / nx for i in range(nx + 1)]
    y_at = [-3.7 + 7.4 * j / ny for j in range(ny + 1)]
    top0, bot = 19.4, 18.8
    i0 = len(verts)
    verts.extend((x, y, top0 + 0.15 * (1.0 - (y / 3.7) ** 2)) for x in x_at for y in y_at)
    i1 = len(verts)
    verts.extend((x, y, bot) for x in x_at for y in y_at)
    w = ny + 1
    for i in range(nx):
        for j in range(ny):
            a, b, c, d = i * w + j, i * w + j + 1, (i + 1) * w + j, (i + 1) * w + j + 1
            faces.extend([(i0 + a, i0 + c, i0 + b), (i0 + b, i0 + c, i0 + d), (i1 + a, i1 + b, i1 + c), (i1 + b, i1 + d, i1 + c)])
        faces.extend([(i0 + i * w, i1 + i * w, i0 + (i + 1) * w), (i0 + (i + 1) * w, i1 + i * w, i1 + (i + 1) * w)])             # side y-
        e, f = i * w + ny, (i + 1) * w + ny
        faces.extend([(i0 + e, i0 + f, i1 + e), (i0 + f, i1 + f, i1 + e)])                                                      # side y+
    for j in range(ny):                                                                                                         # the two ends
        a, b = j, j + 1
        faces.extend([(i0 + a, i0 + b, i1 + a), (i0 + b, i1 + b, i1 + a)])
        a, b = nx * w + j, nx * w + j + 1
        faces.extend([(i0 + b, i0 + a, i1 + b), (i0 + a, i1 + a, i1 + b)])
    for sy in (-2.0, 2.0):                                      # two girders along the span, cross-beams between them
        box(-40, 40, sy - 0.3, sy + 0.3, 18.0, bot)
    for k in range(-4, 5):
        box(10 * k - 0.15, 10 * k + 0.15, -2.0, 2.0, 18.25, bot)
    for sy in (-3.85, 3.85):                                    # curb, posts every 2 m, handrail
        box(-40, 40, sy - 0.15, sy + 0.15, 19.4, 19.8)
        for x in range(-40, 41, 2):
            box(x - 0.05, x + 0.05, sy - 0.05, sy + 0.05, 19.8, 20.0)
        box(-40, 40, sy - 0.06, sy + 0.06, 19.9, 20.0)
    for px in (-20.0, 20.0):                                    # a pier: footing, shaft, cap (the prism is 3 x 6 m)
        box(px - 1.5, px + 1.5, -3.0, 3.0, 0.0, 1.0)
        box(px - 0.9, px + 0.9, -1.3, 1.3, 1.0, 17.2)
        box(px - 1.5, px + 1.5, -3.0, 3.0, 17.2, 18.0)
    for sx in (-1.0, 1.0):                                      # an abutment: footing, stem, bearing shelf, wing walls
        def xs(a: float, b: float) -> Tuple[float, float]:
            return (min(sx * a, sx * b), max(sx * a, sx * b))
        box(*xs(40.0, 44.0), -4.0, 4.0, 0.0, 1.0)
        box(*xs(40.3, 42.5), -3.5, 3.5, 1.0, 18.8)
        box(*xs(40.0, 41.5), -3.7, 3.7, 17.5, 19.4)
        for wy in (-3.85, 3.85):
            box(*xs(40.3, 44.0), wy - 0.15, wy + 0.15, 1.0, 20.0)
    return verts, faces


def write_bridge_obj(path: str) -> None:
    verts, faces = bridge_mesh()
    lines = ["# Bridge of the Signal Viewer bridge-inspection example: metres, z up, x east, y north, origin on the ground"]
    lines += [f"v {x:.3f} {y:.3f} {z:.3f}" for x, y, z in verts]
    lines += [f"f {a + 1} {b + 1} {c + 1}" for a, b, c in faces]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


# ------------------------------------------------------------------------------------------------ the plan

HOME = (-52.0, -20.0, GROUND)
# (x, y, alt, speed m/s, yaw deg from north, gimbal pitch deg, mode) - each leg goes from the previous waypoint to this one
PLAN: List[Tuple[float, float, float, float, float, float, str]] = [
    (-52, -20, 29, 1.5, 0, 0, "TAKEOFF"),
    (-45, -12, 29, 3.0, 0, 0, "TRANSIT"),
    (45, -12, 29, 2.0, 0, 0, "INSPECT_DECK"),
    (52, -12, 29, 2.0, 90, 0, "INSPECT_DECK"),
    (52, 12, 29, 2.0, 180, 0, "INSPECT_DECK"),
    (-45, 12, 29, 2.0, 180, 0, "INSPECT_DECK"),
    (-34, 14, 20, 1.5, 180, 0, "INSPECT_PIERS"),
    (-34, -14, 20, 1.5, 90, 0, "INSPECT_PIERS"),
    (-5.5, -14, 20, 1.5, 0, 0, "INSPECT_PIERS"),
    (-5.5, 14, 20, 1.5, 270, 0, "INSPECT_PIERS"),
    (6, 14, 20, 1.5, 180, 0, "INSPECT_PIERS"),
    (6, -14, 20, 1.5, 90, 0, "INSPECT_PIERS"),
    (34.5, -14, 20, 1.5, 0, 0, "INSPECT_PIERS"),
    (34.5, 14, 20, 1.5, 270, 0, "INSPECT_PIERS"),
    (-34, 14, 20, 1.5, 180, 0, "INSPECT_PIERS"),
    (-38.0, -10.5, 21.5, 2.0, 0, 40, "INSPECT_SOFFIT"),
    (38.0, -10.5, 21.5, 2.0, 0, 40, "INSPECT_SOFFIT"),
    (-52, -20, 29, 3.0, 0, 0, "RETURN"),
    (-52, -20, 10.3, 1.0, 0, 0, "LAND"),
]
SLEW_YAW, SLEW_GIMBAL, POS_TAU = 45.0, 30.0, 0.6
# the INS's drift grows as 0.5 * bias * tau^2 for this long, then stays: the rangefinder / optical-flow aiding of a real
# multirotor holds the rest (without it a 40 s soffit leg drifts tens of metres - a crash in half the Monte-Carlo runs)
DRIFT_TAU_MAX = 20.0
LEG_ACC, CORNER_SPEED = 1.0, 0.8           # the commanded point's acceleration (m/s^2) and its speed through a corner
NAV_RETURN_TAU = 4.0                       # when the GPS returns the navigation error dies away with this time constant (s)


RATE_DAMPING = 3.0      # 1/s: how fast a body rate dies with no moment


def _slew(cur: float, want: float, rate: float) -> float:
    d = (want - cur + 180.0) % 360.0 - 180.0
    return cur + max(-rate * DT, min(rate * DT, d))


_PLAN_CACHE: List[Dict[str, Any]] = []


def plan_series() -> List[Dict[str, Any]]:
    """The commanded path at 10 Hz: the point moves along each leg at its speed (speeding up and slowing down at
    LEG_ACC, and to CORNER_SPEED where the direction turns by more than 30 degrees); yaw and gimbal slew toward the leg's."""
    if _PLAN_CACHE:
        return _PLAN_CACHE
    pts = [HOME] + [(w[0], w[1], w[2]) for w in PLAN]
    units = []
    for j in range(len(PLAN)):
        d = [pts[j + 1][k] - pts[j][k] for k in range(3)]
        L = math.sqrt(sum(v * v for v in d))
        units.append((L, [v / L for v in d]))
    yaw = gim = 0.0
    v0 = 0.25
    out: List[Dict[str, Any]] = []
    for j, (wx, wy, wa, sp, wyaw, wgim, mode) in enumerate(PLAN):
        L, u = units[j]
        if j + 1 < len(PLAN):
            dot = sum(u[k] * units[j + 1][1][k] for k in range(3))
            v1 = min(sp, PLAN[j + 1][3]) if dot > 0.866 else min(sp, CORNER_SPEED)
        else:
            v1 = 0.25
        s = 0.0
        while s < L:
            v = max(0.25, min(sp, math.sqrt(v0 * v0 + 2 * LEG_ACC * s), math.sqrt(v1 * v1 + 2 * LEG_ACC * (L - s))))
            yaw, gim = _slew(yaw, wyaw, SLEW_YAW), _slew(gim, wgim, SLEW_GIMBAL)
            out.append({"x": pts[j][0] + u[0] * s, "y": pts[j][1] + u[1] * s, "a": pts[j][2] + u[2] * s, "yaw": yaw, "gim": gim,
                        "mode": mode, "wp": (wx, wy, wa), "speed": v, "yaw_cmd": wyaw})
            s += v * DT
        v0 = v1
    last = dict(out[-1], x=PLAN[-1][0], y=PLAN[-1][1], a=PLAN[-1][2])
    for _ in range(40):                                      # 4 s on the ground
        out.append(dict(last))
    _PLAN_CACHE.extend(out)
    return out


# ------------------------------------------------------------------------------------------------ the run

SIM = {"seed": 1, "acc_bias": 0.020, "drift_dir": 20.0, "deny_y": 6.0, "yaw_bias": 2.0, "wind": 0.0, "att_lag": 0.15,
       "motor_lag": 0.05, "hover": 0.50, "drag": 0.25, "authority": 400.0, "noise": 1.0, "baro_bias": 0.0, "gps_out": None, "aid_tau": DRIFT_TAU_MAX}
FIELD = {"seed": 7, "acc_bias": 0.032, "drift_dir": 300.0, "deny_y": 11.0, "yaw_bias": 9.0, "wind": 2.0, "att_lag": 0.30,
         "motor_lag": 0.12, "hover": 0.58, "drag": 0.40, "authority": 320.0, "noise": 2.0, "baro_bias": 1.5, "gps_out": (100.0, 104.0), "aid_tau": 25.0}


def mc_params(k: int) -> Dict[str, Any]:
    """Monte-Carlo run k (1..12): the simulation with the navigation's parameters drawn."""
    r = random.Random(100 + k)
    p = dict(SIM)
    p.update(seed=100 + k, acc_bias=r.uniform(0.01, 0.06), drift_dir=r.uniform(0.0, 360.0), deny_y=r.uniform(5.0, 11.0),
             yaw_bias=r.gauss(0.0, 4.0))
    return p


def _smooth(s: float) -> float:
    s = max(0.0, min(1.0, s))
    return s * s * (3 - 2 * s)


def _lag(prev: float, want: float, tau: float) -> float:
    return prev + (want - prev) * (1 - math.exp(-DT / tau))


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _deriv(v: Sequence[float], wrap: bool = False) -> List[float]:
    """backward difference per second (the first sample copies the second); wrap: angles in degrees, unwrapped"""
    d = [0.0] * len(v)
    for j in range(1, len(v)):
        q = v[j] - v[j - 1]
        d[j] = ((q + 180.0) % 360.0 - 180.0 if wrap else q) / DT
    d[0] = d[1]
    return d


def simulate(P: Dict[str, Any]) -> Dict[str, List[Any]]:
    """One run -> columns (name -> list of values, None where the cell is empty); the truth's columns are named `t.*`.

    Consistency by construction: the INS position is the commanded (lagged) path, its velocity the derivative of it, and
    the IMU measures the acceleration of that path (the truth's plus the accelerometer bias that makes the drift)."""
    rng = random.Random(P["seed"])
    plan = plan_series()
    n = len(plan)
    ph = [rng.uniform(0, 2 * math.pi) for _ in range(6)]
    sc = P["noise"]
    dr = math.radians(P["drift_dir"])
    wind_dir = math.radians(45.0)
    lx, ly, la = HOME
    tau, mag, std, under = 0.0, 0.0, 0.3, 0.0
    LX, LY, LA, WX, WY = ([] for _ in range(5))             # the commanded path and the wind's push
    X, Y, A, YAW, IYAW, STD, EU, ALIVE = ([] for _ in range(8))
    for i, s in enumerate(plan):
        t = i * DT
        lx, ly, la = _lag(lx, s["x"], POS_TAU), _lag(ly, s["y"], POS_TAU), _lag(la, s["a"], POS_TAU)
        out_ = P["gps_out"] is not None and P["gps_out"][0] <= t < P["gps_out"][1]
        denied = (abs(lx) < 42 and abs(ly) < P["deny_y"] and la < 30) or out_
        if denied:
            tau += DT
            mag = 0.5 * P["acc_bias"] * min(tau, P["aid_tau"]) ** 2
            std = 0.3 + 0.5 * 0.03 * tau * tau
        else:
            tau = 0.0
            mag *= math.exp(-DT / NAV_RETURN_TAU)
            std = 0.3 + (std - 0.3) * math.exp(-DT / NAV_RETURN_TAU)
        ee = mag * math.sin(dr) + 0.15 * math.sin(2 * math.pi * t / 37.0 + ph[0])
        en = mag * math.cos(dr) + 0.15 * math.sin(2 * math.pi * t / 53.0 + ph[1])
        wnd = P["wind"] * _smooth((t - 150.0) / 40.0)
        wx, wy = wnd * math.sin(wind_dir), wnd * math.cos(wind_dir)
        under += ((1.0 if (abs(lx) < 40 and abs(ly) < 8 and la < 27) else 0.0) - under) * (1 - math.exp(-DT / 1.0))
        eu = P["baro_bias"] * under
        dx, dy = max(abs(lx) - 40.0, 0.0), max(abs(ly) - 4.0, 0.0)
        w = 1.0 if math.hypot(dx, dy) <= 15 else max(0.0, 1.0 - (math.hypot(dx, dy) - 15.0) / 15.0)
        LX.append(lx); LY.append(ly); LA.append(la); WX.append(wx); WY.append(wy)
        X.append(lx - ee + wx); Y.append(ly - en + wy); A.append(la - eu)
        YAW.append(s["yaw"] - P["yaw_bias"] * w); IYAW.append(s["yaw"])
        STD.append(std); EU.append(eu); ALIVE.append(not denied)
    # the INS: the commanded path (a baro wander on the height); its velocity is the derivative of it
    IA = [la_ + 0.1 * sc * (math.sin(2 * math.pi * k * DT / 7.0 + ph[2]) + math.sin(2 * math.pi * k * DT / 11.0 + ph[3])) / 2
          for k, la_ in enumerate(LA)]
    ivn, ive, ivu = _deriv(LY), _deriv(LX), _deriv(IA)
    vn, ve, vu = _deriv(Y), _deriv(X), _deriv(A)
    # the IMU: the acceleration of the truth plus the bias that drives the drift = that of the commanded path (and the wind)
    an, ae, au = (_deriv(_deriv([a_ + b_ for a_, b_ in zip(LY, WY)])), _deriv(_deriv([a_ + b_ for a_, b_ in zip(LX, WX)])),
                  _deriv(_deriv(IA)))
    tn, te = _deriv(vn), _deriv(ve)                          # the truth's own acceleration: what the attitude follows
    yrate = _deriv(YAW, True)
    c: Dict[str, List[Any]] = {}

    def put(k: str, v: Any) -> None:
        c.setdefault(k, []).append(v)
    roll = pitch = 0.0
    roll_prev = pitch_prev = 0.0
    p_last = q_last = 0.0
    motors = [P["hover"]] * 4
    gim = gspeed = 0.0
    tend = (n - 1) * DT
    for i, s in enumerate(plan):
        t = i * DT
        yaw = YAW[i]
        yr = math.radians(yaw)
        a_fwd = tn[i] * math.cos(yr) + te[i] * math.sin(yr)
        a_right = -tn[i] * math.sin(yr) + te[i] * math.cos(yr)
        # the tilt carries the acceleration and the rotors' drag (linear in the speed: P["drag"], 1/s)
        v_fwd = vn[i] * math.cos(yr) + ve[i] * math.sin(yr)
        v_right = -vn[i] * math.sin(yr) + ve[i] * math.cos(yr)
        pitch_cmd = _clip(-math.degrees((a_fwd + P["drag"] * v_fwd) / G), -20, 20)
        roll_cmd = _clip(math.degrees((a_right + P["drag"] * v_right) / G), -20, 20)
        roll, pitch = _lag(roll, roll_cmd, P["att_lag"]), _lag(pitch, pitch_cmd, P["att_lag"])
        p_rate, q_rate = (roll - roll_prev) / DT if i else 0.0, (pitch - pitch_prev) / DT if i else 0.0
        roll_prev, pitch_prev = roll, pitch
        p_cmd, q_cmd = _clip(1.06 * p_rate, -120, 120), _clip(1.06 * q_rate, -120, 120)   # the rate loops follow, a little short
        yaw_err = (s["yaw"] - IYAW[i] + 180.0) % 360.0 - 180.0
        # the physics the mixer's inputs answer to: the thrust holds the weight and the climb along the tilted axis; a
        # moment turns the body against its damping (P["authority"], deg/s2 per unit; RATE_DAMPING, 1/s)
        thrust = P["hover"] * (G + au[i]) / (G * math.cos(math.radians(roll)) * math.cos(math.radians(pitch)))
        mr = _clip(((p_rate - p_last) / DT + RATE_DAMPING * p_rate) / P["authority"], -1, 1)
        mp = _clip(((q_rate - q_last) / DT + RATE_DAMPING * q_rate) / P["authority"], -1, 1)
        p_last, q_last = p_rate, q_rate
        my = _clip(yaw_err / 90.0, -1, 1)
        cmds = [_clip(thrust + (sr * mr + sp * mp + sy * my) * 0.1, 0.0, 1.0)
                for sr, sp, sy in ((-1, 1, 1), (1, -1, 1), (1, 1, -1), (-1, -1, -1))]
        motors = [_lag(m, cm, P["motor_lag"]) for m, cm in zip(motors, cmds)]
        gim = _lag(gim, s["gim"], 0.15)
        shutter = 1 if (s["mode"].startswith("INSPECT") and i % 10 == 0) else 0
        lat, lon = latlon(X[i], Y[i])
        ilat, ilon = latlon(LX[i], LY[i])
        cur = 8.0 + 32.0 * sum(motors) / 4.0 + rng.gauss(0, 0.3 * sc)
        gspeed = _lag(gspeed, math.sqrt(ivn[i] ** 2 + ive[i] ** 2 + ivu[i] ** 2), 0.2)
        put("time", t); put("mode", s["mode"])
        wlat, wlon = latlon(s["wp"][0], s["wp"][1])
        put("wp.lat", wlat); put("wp.lon", wlon); put("wp.alt", s["wp"][2])
        put("t.lat", lat); put("t.lon", lon); put("t.alt", A[i])
        put("t.att.roll", roll); put("t.att.pitch", pitch); put("t.att.yaw", yaw % 360.0)
        put("t.vel.n", vn[i]); put("t.vel.e", ve[i]); put("t.vel.d", -vu[i])
        put("ins.lat", ilat); put("ins.lon", ilon); put("ins.alt", IA[i])
        put("ins.att.roll", roll); put("ins.att.pitch", pitch); put("ins.att.yaw", IYAW[i] % 360.0)
        put("ins.vel.n", ivn[i] + rng.gauss(0, 0.01 * sc)); put("ins.vel.e", ive[i] + rng.gauss(0, 0.01 * sc))
        put("ins.vel.d", -ivu[i] + rng.gauss(0, 0.01 * sc)); put("ins.pos_std", STD[i])
        if ALIVE[i]:
            gla, glo = latlon(X[i] + rng.gauss(0, 0.4 * sc), Y[i] + rng.gauss(0, 0.4 * sc))
            put("gps.lat", gla); put("gps.lon", glo); put("gps.alt", A[i] + rng.gauss(0, 0.8 * sc)); put("gps.sats", 14)
        else:
            put("gps.lat", None); put("gps.lon", None); put("gps.alt", None); put("gps.sats", rng.randint(0, 5))
        put("baro.alt", A[i] + EU[i] + rng.gauss(0, 0.1 * sc)); put("mag.heading", (s["yaw"] + rng.gauss(0, 1.0 * sc)) % 360.0)
        put("lidar.range", A[i] - GROUND + rng.gauss(0, 0.05))
        ax, ay, az = _body(an[i], ae[i], -au[i] - G, roll, pitch, yaw)
        put("imu.acc_x", ax + rng.gauss(0, 0.05 * sc)); put("imu.acc_y", ay + rng.gauss(0, 0.05 * sc)); put("imu.acc_z", az + rng.gauss(0, 0.05 * sc))
        rr, pp = math.radians(roll), math.radians(pitch)
        gx_ = p_rate - yrate[i] * math.sin(pp)                                       # Euler rates -> body rates
        gy_ = q_rate * math.cos(rr) + yrate[i] * math.cos(pp) * math.sin(rr)
        gz_ = -q_rate * math.sin(rr) + yrate[i] * math.cos(pp) * math.cos(rr)
        put("imu.gyro_x", math.radians(gx_ + rng.gauss(0, 0.3 * sc))); put("imu.gyro_y", math.radians(gy_ + rng.gauss(0, 0.3 * sc)))
        put("imu.gyro_z", math.radians(gz_ + rng.gauss(0, 0.3 * sc)))               # rad/s, as the navigation checks read them
        put("gdn.alt_cmd", s["wp"][2]); put("gdn.alt", IA[i]); put("gdn.speed_cmd", s["speed"])
        put("gdn.speed", gspeed); put("gdn.heading_cmd", s["yaw_cmd"] % 360.0); put("gdn.heading", IYAW[i] % 360.0)
        put("ctrl.roll_cmd", roll_cmd); put("ctrl.roll", roll); put("ctrl.pitch_cmd", pitch_cmd); put("ctrl.pitch", pitch)
        put("ctrl.yaw_cmd", s["yaw"] % 360.0); put("ctrl.yaw", IYAW[i] % 360.0)
        put("ctrl.p_cmd", p_cmd); put("ctrl.p", p_rate); put("ctrl.q_cmd", q_cmd); put("ctrl.q", q_rate)
        put("mix.roll", mr); put("mix.pitch", mp); put("mix.yaw", my); put("mix.thrust", thrust)
        for m in range(4):
            put(f"act.motor{m + 1}_cmd", cmds[m]); put(f"act.motor{m + 1}", motors[m])
        put("gimbal.pitch_cmd", s["gim"]); put("gimbal.pitch", gim); put("cam.shutter", shutter)
        put("batt.voltage", 16.8 - 1.8 * t / tend - 0.02 * cur + rng.gauss(0, 0.01 * sc)); put("batt.current", cur)
    return c


# ------------------------------------------------------------------------------------------------ the files

FMT = {"time": "%.1f", "mode": "%s"}


def _fmt(name: str) -> str:
    if name in FMT:
        return FMT[name]
    if name.endswith(".lat") or name.endswith(".lon"):
        return "%.8f"
    if name == "gps.sats":
        return "%d"
    if name in ("cam.shutter",):
        return "%d"
    if name.startswith(("act.", "mix.")):
        return "%.3f"
    if name.startswith("imu.gyro"):
        return "%.4f"
    if name.startswith("imu.") or ".vel." in name or name.startswith("ctrl."):
        return "%.3f"
    return "%.2f"


def full_columns(ref: str) -> List[str]:
    cols = ["time", "mode", "wp.lat", "wp.lon", "wp.alt"]
    cols += [f"{ref}.{k}" for k in ("lat", "lon", "alt", "att.roll", "att.pitch", "att.yaw", "vel.n", "vel.e", "vel.d")]
    cols += [f"ins.{k}" for k in ("lat", "lon", "alt", "att.roll", "att.pitch", "att.yaw", "vel.n", "vel.e", "vel.d", "pos_std")]
    cols += ["gps.lat", "gps.lon", "gps.alt", "gps.sats", "baro.alt", "mag.heading", "lidar.range"]
    cols += ["imu.acc_x", "imu.acc_y", "imu.acc_z", "imu.gyro_x", "imu.gyro_y", "imu.gyro_z"]
    cols += ["gdn.alt_cmd", "gdn.alt", "gdn.speed_cmd", "gdn.speed", "gdn.heading_cmd", "gdn.heading"]
    cols += ["ctrl.roll_cmd", "ctrl.roll", "ctrl.pitch_cmd", "ctrl.pitch", "ctrl.yaw_cmd", "ctrl.yaw", "ctrl.p_cmd", "ctrl.p", "ctrl.q_cmd", "ctrl.q"]
    cols += ["mix.roll", "mix.pitch", "mix.yaw", "mix.thrust"]
    cols += [f"act.motor{m}{s}" for m in range(1, 5) for s in ("_cmd", "")]
    cols += ["gimbal.pitch_cmd", "gimbal.pitch", "cam.shutter", "batt.voltage", "batt.current"]
    return cols


LEAN = ["time", "mode", "6dof.lat", "6dof.lon", "6dof.alt", "6dof.att.yaw", "ins.lat", "ins.lon", "ins.alt", "ins.att.yaw",
        "ins.pos_std", "gps.sats", "gimbal.pitch", "cam.shutter", "wp.lat", "wp.lon"]


def write_csv(path: str, run: Dict[str, List[Any]], cols: Sequence[str], ref: str, every: int = 1) -> int:
    """the run's columns (the truth named `ref`) at every `every`-th sample; the shutter pulse is on even samples"""
    os.makedirs(os.path.dirname(path), exist_ok=True)

    def src(name: str) -> List[Any]:
        return run["t." + name[len(ref) + 1:]] if name.startswith(ref + ".") else run[name]
    data = [src(k) for k in cols]
    fm = [_fmt(k) for k in cols]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(",".join(cols) + "\n")
        for i in range(0, len(data[0]), every):
            f.write(",".join("" if col[i] is None else fo % col[i] for col, fo in zip(data, fm)) + "\n")
    return os.path.getsize(path)


def main(out=None) -> None:
    folder = out or os.path.join(REPO_EXAMPLES, "bridge_inspection")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "site.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(site_doc(), f, indent=1)
        f.write("\n")
    write_bridge_obj(os.path.join(folder, "bridge.obj"))
    write_csv(os.path.join(folder, "sim_run.csv"), simulate(SIM), full_columns("6dof"), "6dof")
    write_csv(os.path.join(folder, "field_test.csv"), simulate(FIELD), full_columns("truth"), "truth")
    for k in range(1, 13):
        write_csv(os.path.join(folder, "montecarlo", f"mc_{k:02d}.csv"), simulate(mc_params(k)), LEAN, "6dof", every=2)
    print("wrote", folder)


if __name__ == "__main__":
    main()
