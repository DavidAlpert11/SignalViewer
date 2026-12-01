"""
IMU navigation (operation "ins"): position and velocity from accelerometers + attitude, alone (dead reckoning)
or aided by a GPS (a Kalman filter, smoothed backwards when the whole recording is there).

As with "frame", one derived signal = one output axis (params.out "pos" / "vel", params.frame, params.axis), so
sessions, autosave and live recompute need nothing new; the solution is computed once and kept (a small cache
keyed by the sources' values and the parameters without the axis), so the six outputs of one solver cost one run.

Sources, in this order:
  - the specific force (what an accelerometer measures: at rest and level it reads -g on a down axis), three
    body axes. params.axes "frd" (forward-right-down, ArduPilot / PX4; default) or "flu"; params.acc_unit
    "mps2" (default) or "g";
  - the attitude, params.att:
      "euler"  roll / pitch / yaw (body -> NED, aerospace order; params.unit "deg" / "rad"), as "frame";
      "quat"   a Hamilton w-first quaternion;
      "gyro"   three body rates (params.gyro_unit "rad" (rad/s, default) / "deg"), integrated here from an
               initial attitude: roll and pitch levelled from the accelerometers at the start, the heading
               params.yaw0 (degrees) or, with a GPS, the heading that best matches the GPS's turns ("auto");
  - params.aid "gps": three more sources - latitude, longitude (degrees), altitude (m) of a GPS; "gpsvel": and
    three more - its north / east / down velocity (m/s). "none" (default): dead reckoning from rest.
Without a GPS the place on Earth is params.ref "manual" (ref_lat, ref_lon, ref_alt) or "none" (a local track
only: metres from the start, in NED / ENU); with one, its first valid sample.

Simulation data (owner, 2026-12-01: "some values come from a simulation, not a flight"): params.acc_kind
"kinematic" - the acceleration itself, without gravity (a model's output) - instead of "specific" (what an
accelerometer measures, the default); "auto": specific when the median |a| is near g (an accelerometer always
feels gravity), else kinematic - the report says which; params.acc_frame "ned" / "enu" - already in the navigation frame, so
params.att "none" and no attitude sources (default "body").

Stops (params.zupt, dead reckoning only): stretches of at least params.zupt_min s (default 1) where the
acceleration is flat (its deviation from rest, averaged over 0.5 s, under params.zupt_acc m/s^2, default 0.2; with
gyros also under 0.05 rad/s) AND the speed integrated since the last stop is small (so steady motion of a noise-free
simulation is not taken for a stop) are held at zero velocity; the velocity drift before each stop is removed in a
straight line (an accelerometer bias gives exactly that). All O(n), from one cumulative integral.

A GPS outage (params.gps_off [from, to] s): the GPS samples inside are left out, to see how far the IMU alone drifts
- the report gives the drift at the first GPS sample after it (from the filter, before that sample corrects it).

6DOF (owner, 2026-12-01: "6DOF needs the gyros, the accelerometers and initial conditions"): att "gyro" is the
full strapdown solution - the gyros give the attitude, the accelerometers (rotated by it) the velocity and position;
params.out "att" gives that attitude back as roll / pitch / yaw (degrees).

Initial conditions (owner, 2026-12-01: an integration is only as good as where it starts):
  - params.t_start (s, optional): the solution starts here (e.g. on the pad before take-off), not at the
    first sample; params.still (s): that many seconds from the start are known to be at rest - they give the
    accelerometer bias (and the gyro bias) and level the attitude;
  - position: the starting point above (ref), or the GPS's first sample;
  - velocity: params.v0 [north, east, down] m/s (default at rest; with a GPS velocity, its first sample);
  - attitude (gyros only): params.roll0 / params.pitch0 (degrees; default levelled from the accelerometers
    while still) and params.yaw0 (degrees; with a GPS, "auto").

The maths (attitude given, so everything is linear): a_n = R_nb (f - b) + g in NED, with b an accelerometer
bias in body axes. Between two GPS samples the motion is integrated in closed form from cumulative integrals
of a_n and of R_nb, so the Kalman filter steps once per GPS sample (9 states: position, velocity, bias), not
once per IMU sample; params.smooth (default true) runs the Rauch-Tung-Striebel smoother backwards over it.
Not modelled (short, low-grade recordings): the Earth's rotation (Coriolis, transport rate), gravity changing
with height, lever arm between IMU and GPS antenna, misalignment. Pure dead reckoning drifts with the square
of time - the docs say so and the trust report keeps the numbers.
"""
import hashlib
import json
import math
from collections import OrderedDict
from typing import Dict, List, Optional, Tuple

import numpy as np

Signal = Tuple[np.ndarray, np.ndarray]

ATT_KINDS = ("euler", "quat", "gyro", "none")
ACC_FRAMES = ("body", "ned", "enu")
AIDS = ("none", "gps", "gpsvel")
POS_FRAMES = ("ned", "enu", "ecef", "lla")
VEL_FRAMES = ("ned", "enu", "body", "ecef")
G0 = 9.80665

_CACHE: "OrderedDict[str, Dict]" = OrderedDict()
_CACHE_MAX = 3


class InsError(ValueError):
    pass


def ins_sources(params: Dict) -> int:
    """How many sources the solver takes: 3 accelerometers + the attitude (+ GPS position) (+ GPS velocity)."""
    aid = params.get("aid", "none")
    n_att = 0 if params.get("att") == "none" else 4 if params.get("att") == "quat" else 3
    return 3 + n_att + (3 if aid in ("gps", "gpsvel") else 0) + (3 if aid == "gpsvel" else 0)


AXES = {"ned": ("N", "E", "D"), "enu": ("E", "N", "U"), "body": ("X", "Y", "Z"), "ecef": ("X", "Y", "Z"),
        "lla": ("lat", "lon", "alt"), "euler": ("roll", "pitch", "yaw")}


def ins_name(n: List[str], p: Dict) -> str:
    frame = str(p.get("frame", "ned"))
    lbl = AXES.get(frame, ("?", "?", "?"))[int(p.get("axis", 0) or 0) % 3]
    what = {"vel": "vel", "att": "att"}.get(str(p.get("out")), "pos")
    aid = " +GPS" if p.get("aid") in ("gps", "gpsvel") else ""
    return f"{lbl} {what} {frame.upper()} INS({', '.join(n[:3])}{aid})"


# ------------------------------------------------------------------------------------------------ helpers
def _f64(a) -> np.ndarray:
    return np.asarray(a, dtype=np.float64)


def _cumtrapz(t: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Cumulative trapezoid along the last axis (starts at 0)."""
    out = np.zeros_like(y)
    dt = np.diff(t)
    np.cumsum(0.5 * (y[..., 1:] + y[..., :-1]) * dt, axis=-1, out=out[..., 1:])
    return out


def _normal_gravity(lat_deg: float) -> float:
    """Somigliana's formula (WGS84) at the ellipsoid."""
    s2 = math.sin(math.radians(lat_deg)) ** 2
    return 9.7803253359 * (1 + 0.00193185265241 * s2) / math.sqrt(1 - 0.00669437999013 * s2)


def _key(signals: List[Signal], params: Dict) -> str:
    h = hashlib.blake2b(digest_size=16)
    for t, y in signals:
        for a in (t, y):
            a = np.ascontiguousarray(_f64(a))
            h.update(str(a.shape).encode())
            h.update(a.tobytes())
    same = {k: v for k, v in params.items() if k not in ("axis", "out", "frame", "group", "alignment")}
    h.update(json.dumps(same, sort_keys=True, default=str).encode())
    return h.hexdigest()


def _quat_rotation(q: np.ndarray) -> np.ndarray:
    w, x, y, z = q / np.linalg.norm(q, axis=0)
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
        [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
        [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def _integrate_gyro(t: np.ndarray, w: np.ndarray, roll0: float, pitch0: float) -> np.ndarray:
    """Body rates (rad/s, (3, n)) -> w-first quaternions body -> NED, starting level at roll0 / pitch0, yaw 0.
    One small rotation per step at the mean rate of its two ends."""
    cr, sr, cp, sp = math.cos(roll0 / 2), math.sin(roll0 / 2), math.cos(pitch0 / 2), math.sin(pitch0 / 2)
    qw, qx, qy, qz = cp * cr, cp * sr, sp * cr, -sp * sr          # Ry(pitch) . Rx(roll), yaw 0
    n = w.shape[1]
    out = np.empty((4, n))
    out[:, 0] = qw, qx, qy, qz
    dt = np.diff(t)
    mid = 0.5 * (w[:, 1:] + w[:, :-1]) * dt                       # rotation vector per step
    ang = np.linalg.norm(mid, axis=0)
    half = 0.5 * ang
    s = np.where(ang > 1e-12, np.sin(half) / np.where(ang > 1e-12, ang, 1), 0.5)
    dw, dx, dy, dz = np.cos(half).tolist(), (mid[0] * s).tolist(), (mid[1] * s).tolist(), (mid[2] * s).tolist()
    ow, ox, oy, oz = [qw], [qx], [qy], [qz]
    for k in range(n - 1):                                         # q_{k+1} = q_k (x) dq (body-frame rates)
        a, b, c, d = dw[k], dx[k], dy[k], dz[k]
        qw, qx, qy, qz = (qw * a - qx * b - qy * c - qz * d, qw * b + qx * a + qy * d - qz * c,
                          qw * c - qx * d + qy * a + qz * b, qw * d + qx * c - qy * b + qz * a)
        if k % 64 == 63:
            m = math.sqrt(qw * qw + qx * qx + qy * qy + qz * qz)
            qw, qx, qy, qz = qw / m, qx / m, qy / m, qz / m
        ow.append(qw); ox.append(qx); oy.append(qy); oz.append(qz)
    out[0], out[1], out[2], out[3] = ow, ox, oy, oz
    return out


def _rz(psi: float) -> np.ndarray:
    c, s = math.cos(psi), math.sin(psi)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def _lin(t: np.ndarray, ts: np.ndarray, ys: np.ndarray) -> np.ndarray:
    return np.interp(t, _f64(ts), _f64(ys), left=np.nan, right=np.nan)


# ------------------------------------------------------------------------------------------------ the solver
def solve(signals: List[Signal], params: Dict) -> Dict:
    """The whole solution (cached): t, p (3, n) NED metres from the reference, v (3, n) NED m/s, R (3, 3, n)
    body -> NED, ref (lat, lon, alt) or None, info (what the report says)."""
    key = _key(signals, params)
    if key in _CACHE:
        _CACHE.move_to_end(key)
        return _CACHE[key]
    sol = _solve(signals, params)
    _CACHE[key] = sol
    while len(_CACHE) > _CACHE_MAX:
        _CACHE.popitem(last=False)
    return sol


def _solve(signals: List[Signal], params: Dict) -> Dict:
    from svcore.analysis import _continuous_quat, _ecef_to_ned, _rotation, _unwrap, lla_to_ecef

    att = params.get("att", "euler")
    aid = params.get("aid", "none")
    if att not in ATT_KINDS:
        raise InsError("Choose how the attitude is given: roll / pitch / yaw, a quaternion or the gyros.")
    if aid not in AIDS:
        raise InsError("Choose the aiding: none, a GPS position, or a GPS position and velocity.")
    need = ins_sources(params)
    if len(signals) != need:
        raise InsError(f"The IMU solver needs {need} signals here: three accelerometers, the attitude"
                       + (" and the GPS" if aid != "none" else "") + ".")
    acc_frame = params.get("acc_frame", "body")
    if acc_frame not in ACC_FRAMES:
        raise InsError("The acceleration's axes are body, NED or ENU.")
    if (acc_frame == "body") == (att == "none"):
        raise InsError("Body-axis accelerations need the attitude; NED / ENU ones need none." if acc_frame == "body"
                       else "Accelerations already in NED / ENU need no attitude.")
    acc_kind = params.get("acc_kind", "specific")
    if acc_kind not in ("specific", "kinematic", "auto"):
        raise InsError("The acceleration is measured by an accelerometer (specific), the motion's own (kinematic) or auto.")
    kinematic = acc_kind == "kinematic"
    n_att = 0 if att == "none" else 4 if att == "quat" else 3
    imu = [(_f64(ts), _f64(ys)) for ts, ys in signals[:3 + n_att]]
    t_acc = imu[0][0]
    t0, t1 = max(ts[0] for ts, _ in imu), min(ts[-1] for ts, _ in imu)
    if not len(t_acc) or t1 <= t0:
        raise InsError("The accelerometers and the attitude do not overlap in time.")
    if params.get("t_start") not in (None, ""):
        try:
            t0 = max(t0, float(params["t_start"]))
        except (TypeError, ValueError):
            raise InsError("The start time is a number of seconds.") from None
        if t1 <= t0:
            raise InsError("The start time is after the end of the IMU recording.")
    t = t_acc[np.searchsorted(t_acc, t0, "left"):np.searchsorted(t_acc, t1, "right")]
    f = np.vstack([_lin(t, ts, ys) for ts, ys in imu[:3]])
    if params.get("acc_unit") == "g":
        f = f * G0
    flu = params.get("axes") == "flu" and acc_frame == "body"
    if flu:
        f = f * np.array([[1.0], [-1.0], [-1.0]])
    if acc_frame == "enu":
        f = np.vstack([f[1], f[0], -f[2]])
    if acc_kind == "auto":                                       # an accelerometer feels g all the time
        norm = np.sqrt(np.nansum(f * f, axis=0))
        kinematic = bool(abs(float(np.nanmedian(norm)) - G0) > 3.0) if np.isfinite(norm).any() else False

    rows = imu[3:]
    if att == "euler":
        unit = params.get("unit", "deg")
        full = 360.0 if unit != "rad" else 2 * np.pi
        a = np.vstack([_lin(t, ts, _unwrap(ys, full)) for ts, ys in rows])
    elif att == "none":
        a = np.zeros((0, len(t)))
    elif att == "quat":
        same_base = len({len(ts) for ts, _ in rows}) == 1
        q = _continuous_quat(np.vstack([ys for _, ys in rows])) if same_base else [ys for _, ys in rows]
        a = np.vstack([_lin(t, rows[k][0], q[k]) for k in range(4)])
    else:
        w = np.vstack([_lin(t, ts, ys) for ts, ys in rows])
        if params.get("gyro_unit") == "deg":
            w = np.radians(w)
        if flu:
            w = w * np.array([[1.0], [-1.0], [-1.0]])
        a = w
    ok = np.isfinite(f).all(axis=0) & np.isfinite(a).all(axis=0)
    if ok.sum() < 3:
        raise InsError("The accelerometers and the attitude have too few valid samples in common.")
    t, f, a = t[ok], f[:, ok], a[:, ok]

    still = max(float(params.get("still") or 0), 0.0)
    in_still = t <= t[0] + still if still > 0 else np.zeros(len(t), dtype=bool)
    lead = in_still if in_still.sum() >= 2 else (np.arange(len(t)) < min(20, len(t)))
    info: Dict = {"samples": int(len(t)), "acc_kind": "kinematic" if kinematic else "specific"}

    if att == "gyro":
        if still > 0:                                            # a gyro at rest reads its bias
            gb = a[:, in_still].mean(axis=1) if in_still.sum() >= 2 else np.zeros(3)
            a = a - gb[:, None]
            info["gyro_bias"] = [float(x) for x in gb]
        fm = f[:, lead].mean(axis=1)                             # level: only an accelerometer feels gravity
        roll0 = _deg_param(params, "roll0", 0.0 if kinematic else math.degrees(math.atan2(-fm[1], -fm[2])))
        pitch0 = _deg_param(params, "pitch0", 0.0 if kinematic else math.degrees(math.atan2(fm[0], math.hypot(fm[1], fm[2]))))
        info["roll0"], info["pitch0"] = roll0, pitch0
        roll0, pitch0 = math.radians(roll0), math.radians(pitch0)
        R = _quat_rotation(_integrate_gyro(t, a, roll0, pitch0))
    elif att == "none":                                          # already NED: no rotation (a view, no memory)
        R = np.broadcast_to(np.eye(3)[:, :, None], (3, 3, len(t)))
    else:
        R = _rotation(att, a, params.get("unit", "deg"))

    # the GPS: its samples inside the IMU's time, in NED metres from its first valid sample
    ref: Optional[Tuple[float, float, float]] = None
    gps = None
    if aid != "none":
        (tla, la), (tlo, lo), (tal, al) = [(_f64(ts), _f64(ys)) for ts, ys in signals[3 + n_att:6 + n_att]]
        tg = tla
        m = np.vstack([la, _lin(tg, tlo, _unwrap(lo, 360.0)), _lin(tg, tal, al)])
        if aid == "gpsvel":
            m = np.vstack([m] + [_lin(tg, ts, ys) for ts, ys in
                                  [(_f64(ts), _f64(ys)) for ts, ys in signals[6 + n_att:9 + n_att]]])
        good = np.isfinite(m).all(axis=0) & (tg >= t[0]) & (tg <= t[-1]) & (np.abs(m[0]) <= 90)
        if good.sum() < 2:
            raise InsError("The GPS has fewer than two valid samples while the IMU records.")
        tg, m = tg[good], m[:, good]
        off = _gps_off(params)
        if off:
            keep = (tg < off[0]) | (tg > off[1])
            keep[0] = True                                       # the first sample is the starting point
            info["gps_off"] = [off[0], off[1], int((~keep).sum())]
            tg, m = tg[keep], m[:, keep]
            if len(tg) < 2:
                raise InsError("Without the GPS of the outage there are fewer than two GPS samples left.")
        ref = (float(m[0, 0]), float(m[1, 0]), float(m[2, 0]))
        ref_ecef, Ren = lla_to_ecef(*ref), _ecef_to_ned(ref[0], ref[1])
        gps = {"t": tg, "p": Ren @ (lla_to_ecef(*m[:3]) - ref_ecef[:, None]), "v": m[3:6] if aid == "gpsvel" else None}
    elif params.get("ref") == "manual":
        try:
            ref = (float(params["ref_lat"]), float(params["ref_lon"]), float(params["ref_alt"]))
        except (KeyError, TypeError, ValueError):
            raise InsError("Enter the starting point: latitude, longitude (degrees) and altitude (m).") from None
        if not all(np.isfinite(ref)) or abs(ref[0]) > 90:
            raise InsError("The starting latitude must be between -90 and 90 degrees.")

    g = _normal_gravity(ref[0]) if ref else G0
    gvec = np.array([0.0, 0.0, 0.0 if kinematic else g])[:, None]

    if att == "gyro" and gps is not None and params.get("yaw0", "auto") in ("auto", None, ""):
        psi = _heading_from_gps(t, np.einsum("ijn,jn->in", R, f) + gvec, gps)
        info["yaw0"] = math.degrees(psi)
        R = np.einsum("ij,jkn->ikn", _rz(psi), R)
    elif att == "gyro":
        try:
            psi = math.radians(float(params.get("yaw0") or 0))
        except (TypeError, ValueError):
            raise InsError("The starting heading (yaw0) is a number of degrees, or auto with a GPS.") from None
        R = np.einsum("ij,jkn->ikn", _rz(psi), R)

    v0 = _v0(params)
    if gps is None:
        p, v = _dead_reckoning(t, f, R, gvec, in_still, info, v0, params, a if att == "gyro" else None)
    else:
        p, v, t, R = _aided(t, f, R, gvec, gps, params, info, v0)
    sol = {"t": t, "p": p, "v": v, "R": R, "ref": ref, "info": info}
    return sol


def _deg_param(params: Dict, name: str, default: float) -> float:
    v = params.get(name)
    if v in (None, "", "auto"):
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        raise InsError(f"The starting {name[:-1]} is a number of degrees.") from None


def _v0(params: Dict) -> Optional[np.ndarray]:
    """The starting velocity [north, east, down] m/s, or None (at rest / from the GPS)."""
    v = params.get("v0")
    if v in (None, "", []):
        return None
    try:
        out = np.array([float(x) for x in v], dtype=np.float64)
    except (TypeError, ValueError):
        raise InsError("The starting velocity is three numbers: north, east, down (m/s).") from None
    if out.shape != (3,) or not np.isfinite(out).all():
        raise InsError("The starting velocity is three numbers: north, east, down (m/s).")
    return out


def _gps_off(params: Dict) -> Optional[Tuple[float, float]]:
    v = params.get("gps_off")
    if v in (None, "", []):
        return None
    try:
        a, b = (float(x) for x in v)
    except (TypeError, ValueError):
        raise InsError("The GPS outage is two times in seconds: from and to.") from None
    if not b > a:
        raise InsError("The GPS outage must end after it starts.")
    return a, b


def _stop_candidates(t, a, w, params) -> np.ndarray:
    """Where the vehicle may stand still: the navigation-frame acceleration (gravity removed) small over 0.5 s,
    and the gyros quiet. A mask; the speed test is in _zupt."""
    from svcore.analysis import time_moving_average
    try:
        thr = float(params.get("zupt_acc", 0.2))
    except (TypeError, ValueError):
        raise InsError("The stop threshold is a number of m/s².") from None
    ok = time_moving_average(t, np.sqrt(np.sum(a * a, axis=0)), 0.5) < thr
    if w is not None and w.shape[0] == 3:
        ok &= time_moving_average(t, np.sqrt(np.sum(w * w, axis=0)), 0.5) < 0.05
    return ok


def _zupt(t, a, v0, cand, min_dur, info) -> np.ndarray:
    """Velocity with zero at the stops: each candidate stretch is a stop only when the speed integrated since the
    last stop is small there (under 1 m/s, or 0.1 m/s per second of motion) - steady motion has a flat
    acceleration too. The drift before an accepted stop is removed in a straight line."""
    VA = _cumtrapz(t, a)
    v = VA + (v0[:, None] if v0 is not None else 0.0)
    edges = np.flatnonzero(np.diff(np.r_[0, cand.astype(np.int8), 0]))
    runs = [(int(s), int(e) - 1) for s, e in zip(edges[::2], edges[1::2]) if t[int(e) - 1] - t[int(s)] >= min_dur]
    i, vi = 0, (v0 if v0 is not None else np.zeros(3))
    stops, rejected, still_s = 0, 0, 0.0
    for s, e in runs:
        s = max(s, i)
        # the stop starts where the speed since the last stop is small (a flat stretch may begin while cruising)
        speed = np.linalg.norm(vi[:, None] + VA[:, s:e + 1] - VA[:, i:i + 1], axis=0)
        slow = np.flatnonzero(speed <= np.maximum(1.0, 0.1 * (t[s:e + 1] - t[i])))
        if not len(slow) or t[e] - t[s + int(slow[0])] < min_dur:
            rejected += 1
            continue
        s += int(slow[0])
        vs = vi + VA[:, s] - VA[:, i]
        seg = slice(i, s + 1)
        frac = (t[seg] - t[i]) / (t[s] - t[i]) if t[s] > t[i] else np.zeros(s + 1 - i)
        v[:, seg] = vi[:, None] + VA[:, seg] - VA[:, i:i + 1] - vs[:, None] * frac
        v[:, s:e + 1] = 0.0
        i, vi = e, np.zeros(3)
        stops += 1
        still_s += float(t[e] - t[s])
    v[:, i:] = vi[:, None] + VA[:, i:] - VA[:, i:i + 1]
    info["stops"] = {"count": stops, "seconds": round(still_s, 2), "rejected": rejected}
    return v


def _dead_reckoning(t, f, R, gvec, in_still, info, v0=None, params=None, w=None) -> Tuple[np.ndarray, np.ndarray]:
    """From the starting point with the starting velocity (default at rest). A still stretch at the start gives the bias (in body axes, so it stays right
    when the vehicle turns afterwards)."""
    if in_still.sum() >= 2:
        an = np.einsum("ijn,jn->in", R[:, :, in_still], f[:, in_still]) + gvec
        # at rest R (f - b) + g = 0  ->  b = f + R^T g, averaged
        b = (f[:, in_still] + np.einsum("jin,jn->in", R[:, :, in_still], np.repeat(gvec, in_still.sum(), axis=1))).mean(axis=1)
        info["bias"] = [float(x) for x in b]
        info["still_residual"] = float(np.sqrt(np.mean(an ** 2)))
        f = f - b[:, None]
    a = np.einsum("ijn,jn->in", R, f) + gvec
    if (params or {}).get("zupt"):
        stops = _stop_candidates(t, a, w, params or {})
        try:
            min_dur = float((params or {}).get("zupt_min", 1.0))
        except (TypeError, ValueError):
            raise InsError("The shortest stop is a number of seconds.") from None
        v = _zupt(t, a, v0, stops, min_dur, info)
    else:
        v = _cumtrapz(t, a) + (v0[:, None] if v0 is not None else 0.0)
    p = _cumtrapz(t, v)
    info["mode"] = "dead-reckoning"
    return p, v


def _heading_from_gps(t, a_n, gps) -> float:
    """The heading offset of a gyro-integrated attitude: the rotation about down that best maps the IMU's
    velocity changes onto the GPS's, between GPS samples (needs the vehicle to accelerate sideways at least
    once - a straight line at constant speed says nothing about heading)."""
    tg = gps["t"]
    if gps["v"] is not None:
        vg = gps["v"][:2]
    else:
        vg = np.vstack([np.gradient(gps["p"][k], tg) for k in range(2)])
    va = _cumtrapz(t, a_n[:2])
    vi = np.vstack([np.interp(tg, t, va[k]) for k in range(2)])
    di, dg = np.diff(vi, axis=1), np.diff(vg, axis=1)
    cross = float(np.sum(di[0] * dg[1] - di[1] * dg[0]))
    dot = float(np.sum(di[0] * dg[0] + di[1] * dg[1]))
    return math.atan2(cross, dot) if (cross or dot) else 0.0


def _aided(t, f, R, gvec, gps, params, info, v0=None):
    """Kalman filter at the GPS samples (states p, v in NED, b in body), the motion between them integrated in
    closed form; then (smooth) Rauch-Tung-Striebel backwards, and the IMU-rate track rebuilt from the states."""
    tg = gps["t"]
    # one GPS sample per IMU sample: the nearest; keep the first of a run
    near = np.clip(np.searchsorted(t, tg), 1, len(t) - 1)
    near = np.where(np.abs(t[near - 1] - tg) <= np.abs(t[near] - tg), near - 1, near)
    near, first = np.unique(near, return_index=True)
    zp = gps["p"][:, first]
    zv = gps["v"][:, first] if gps["v"] is not None else None
    idx = near
    start = int(idx[0])
    t, f, R = t[start:], f[:, start:], R[:, :, start:]
    idx = idx - start
    n = len(t)
    A = np.einsum("ijn,jn->in", R, f) + gvec                     # NED acceleration without the bias
    VA = _cumtrapz(t, A)
    PA = _cumtrapz(t, VA)
    VR = np.empty((3, 3, len(idx)))
    PR = np.empty((3, 3, len(idx)))
    for r in range(3):
        for c in range(3):
            vr = _cumtrapz(t, R[r, c])
            VR[r, c] = vr[idx]
            PR[r, c] = _cumtrapz(t, vr)[idx]
    T = np.diff(t[idx])

    sa = float(params.get("sigma_acc", 0.5))                     # m/s^2 / sqrt(Hz): velocity random walk
    sb = float(params.get("sigma_bias", 0.005))                  # m/s^2 / sqrt(s): bias random walk
    sp = float(params.get("sigma_gps", 2.5))                     # m, horizontal (vertical x1.5)
    sv = float(params.get("sigma_gpsvel", 0.3))                  # m/s
    if min(sa, sb, sp, sv) <= 0:
        raise InsError("The noise levels must be above 0.")
    Rm_p = np.diag([sp ** 2, sp ** 2, (1.5 * sp) ** 2])
    I3, Z3 = np.eye(3), np.zeros((3, 3))
    K = len(idx)
    x = np.zeros(9)
    x[0:3] = zp[:, 0]
    if zv is not None:
        x[3:6] = zv[:, 0]
    elif v0 is not None:
        x[3:6] = v0
    sv0 = sv if zv is not None else 1.0 if v0 is not None else 5.0     # how sure the starting velocity is
    P = np.diag([sp ** 2] * 2 + [(1.5 * sp) ** 2] + [sv0 ** 2] * 3 + [0.3 ** 2] * 3)
    xf, Pf, xp, Pp, Fs = (np.zeros((K, 9)), np.zeros((K, 9, 9)), np.zeros((K, 9)), np.zeros((K, 9, 9)),
                          np.zeros((K, 9, 9)))
    xf[0], Pf[0], xp[0], Pp[0] = x, P, x, P
    used, rejected = 1, 0
    resid: List[float] = []
    off = _gps_off(params)
    after = int(np.searchsorted(t[idx], off[1], "right")) if off else -1   # the first GPS sample after an outage
    for k in range(1, K):
        i, j, dt = idx[k - 1], idx[k], T[k - 1]
        dVR = VR[:, :, k] - VR[:, :, k - 1]
        dPR = PR[:, :, k] - PR[:, :, k - 1] - VR[:, :, k - 1] * dt
        F = np.block([[I3, dt * I3, -dPR], [Z3, I3, -dVR], [Z3, Z3, I3]])
        u = np.concatenate([PA[:, j] - PA[:, i] - VA[:, i] * dt, VA[:, j] - VA[:, i], np.zeros(3)])
        Q = np.zeros((9, 9))
        Q[0:3, 0:3] = sa * sa * dt ** 3 / 3 * I3
        Q[0:3, 3:6] = Q[3:6, 0:3] = sa * sa * dt ** 2 / 2 * I3
        Q[3:6, 3:6] = sa * sa * dt * I3
        Q[6:9, 6:9] = sb * sb * dt * I3
        x = F @ x + u
        P = F @ P @ F.T + Q
        xp[k], Pp[k], Fs[k] = x, P, F
        if zv is not None:
            H = np.hstack([np.eye(6), np.zeros((6, 3))])
            z = np.concatenate([zp[:, k], zv[:, k]])
            Rm = np.block([[Rm_p, Z3], [Z3, sv * sv * I3]])
        else:
            H = np.hstack([I3, np.zeros((3, 6))])
            z, Rm = zp[:, k], Rm_p
        y = z - H @ x
        if k == after:
            info["outage_drift_m"] = round(float(np.linalg.norm(y[:3])), 2)
        S = H @ P @ H.T + Rm
        Si = np.linalg.inv(S)
        d2 = float(y @ Si @ y)
        if d2 > 9.0 * (len(y) + 8):                              # a GPS jump: left out (said in the report)
            rejected += 1
        else:
            Kg = P @ H.T @ Si
            x = x + Kg @ y
            P = (np.eye(9) - Kg @ H) @ P
            used += 1
            resid.append(float(np.linalg.norm(y[:3])))
        xf[k], Pf[k] = x, P

    smooth = params.get("smooth", True) is not False
    xs = xf.copy()
    if smooth and K > 1:
        for k in range(K - 2, -1, -1):
            C = Pf[k] @ Fs[k + 1].T @ np.linalg.inv(Pp[k + 1])
            xs[k] = xf[k] + C @ (xs[k + 1] - xp[k + 1])

    # IMU-rate track: each stretch integrated from its starting state; smoothed: the small mismatch with the
    # next state spread along the stretch, so the track is continuous
    seg = np.clip(np.searchsorted(idx, np.arange(n), "right") - 1, 0, K - 1)
    i0 = idx[seg]
    dt = t - t[i0]
    xk = xs[seg]
    b = xk[:, 6:9].T
    v = xk[:, 3:6].T + (VA - VA[:, i0])
    p = xk[:, 0:3].T + xk[:, 3:6].T * dt + (PA - PA[:, i0] - VA[:, i0] * dt)
    for r in range(3):
        for c in range(3):
            vr = _cumtrapz(t, R[r, c])
            pr = _cumtrapz(t, vr)
            v[r] -= (vr - vr[i0]) * b[c]
            p[r] -= (pr - pr[i0] - vr[i0] * dt) * b[c]
    if smooth and K > 1:
        nxt = np.minimum(seg + 1, K - 1)
        inside = seg < K - 1
        j = idx[nxt]
        frac = np.where(inside & (t[j] > t[i0]), dt / np.where(t[j] > t[i0], t[j] - t[i0], 1), 0.0)
        miss_p = np.zeros((3, n))
        miss_v = np.zeros((3, n))
        ends = idx[1:]
        miss_p_k = xs[1:, 0:3].T - p[:, ends]
        miss_v_k = xs[1:, 3:6].T - v[:, ends]
        miss_p[:, inside] = miss_p_k[:, seg[inside]]
        miss_v[:, inside] = miss_v_k[:, seg[inside]]
        p = p + miss_p * frac
        v = v + miss_v * frac
    info.update({"mode": "gps-smoothed" if smooth else "gps-filter", "gps_used": used, "gps_rejected": rejected,
                 "gps_residual_rms": float(np.sqrt(np.mean(np.square(resid)))) if resid else None,
                 "bias": [float(z) for z in xs[-1, 6:9]]})
    return p, v, t, R


# ------------------------------------------------------------------------------------------------ one output
def ins(signals: List[Signal], params: Dict, report: Optional[Dict] = None) -> Tuple[np.ndarray, np.ndarray]:
    from svcore.analysis import _ecef_to_ned, _swap, ecef_to_lla, lla_to_ecef

    out, frame, axis = params.get("out", "pos"), params.get("frame", "ned"), params.get("axis", 0)
    if out not in ("pos", "vel", "att"):
        raise InsError("Choose what to make: position, velocity or attitude.")
    if axis not in (0, 1, 2):
        raise InsError("The output axis must be 0, 1 or 2.")
    if out == "att":
        # 6DOF: the attitude the solver flew on (integrated from the gyros, or the one given), as roll / pitch / yaw
        # in degrees (body -> NED, aerospace order: the same convention as the inputs)
        sol = solve(signals, params)
        if report is not None:
            report["ins"] = sol["info"]
        R = sol["R"]
        ang = (np.arctan2(R[2, 1], R[2, 2]), -np.arcsin(np.clip(R[2, 0], -1, 1)), np.arctan2(R[1, 0], R[0, 0]))
        return sol["t"], np.degrees(np.asarray(ang[axis], dtype=np.float64))
    if frame not in (POS_FRAMES if out == "pos" else VEL_FRAMES):
        raise InsError("Choose the frame: NED, ENU, ECEF or LLA for a position; NED, ENU, body or ECEF for a velocity.")
    sol = solve(signals, params)
    if report is not None:
        report["ins"] = sol["info"]
    t, p, v, R, ref = sol["t"], sol["p"], sol["v"], sol["R"], sol["ref"]
    if frame in ("ecef", "lla") and ref is None:
        raise InsError("A track from the IMU alone has no place on Earth - give the starting point (Manual) "
                       "or a GPS, or choose NED / ENU (metres from the start).")
    if out == "vel":
        if frame == "ned":
            return t, v[axis]
        if frame == "enu":
            return t, _swap(v)[axis]
        if frame == "body":
            return t, np.einsum("jin,jn->in", R, v)[axis]
        assert ref is not None
        return t, (_ecef_to_ned(ref[0], ref[1]).T @ v)[axis]
    if frame == "ned":
        return t, p[axis]
    if frame == "enu":
        return t, _swap(p)[axis]
    assert ref is not None
    ecef = lla_to_ecef(*ref)[:, None] + _ecef_to_ned(ref[0], ref[1]).T @ p
    if frame == "ecef":
        return t, ecef[axis]
    return t, np.vstack(ecef_to_lla(*ecef))[axis]
