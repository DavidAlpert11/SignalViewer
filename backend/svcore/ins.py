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

Choices to compare (owner, 2026-12-01: "with or without a GPS, with which Kalman filter, and compare"): params.aid
none / gps / gpsvel; params.kf_states "15" (default with gyros: the attitude error and the gyro bias are states)
or "9" (the gyro attitude is taken as it is); params.smooth; params.ref "signals" without aiding - the starting point
from a GPS's first sample (3 more sources), so dead reckoning lands on the same map as the aided solutions.

Step and rate (owner, 2026-12-02): params.dt (s) integrates the IMU averaged over windows of dt (default: its own
rate); params.kf_every (s) updates the Kalman filter with one GPS sample per interval (default: every sample).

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
of a_n and of R_nb, so the Kalman filter steps once per GPS sample (9 states: position, velocity, bias - or 15 with
the gyros: + the attitude error and the gyro bias), not once per IMU sample; params.smooth (default true) runs the Rauch-Tung-Striebel smoother backwards over it.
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
PASSES_MAX = 4        # with 15 states, smoothed: forward-backward again from the start it found, at most
CHUNK_S = 5.0          # the closed-loop filter feeds the attitude and gyro bias back this often (s)


class InsError(ValueError):
    pass


def ins_sources(params: Dict) -> int:
    """How many sources the solver takes: 3 accelerometers + the attitude (+ GPS position) (+ GPS velocity)."""
    aid = params.get("aid", "none")
    n_att = 0 if params.get("att") == "none" else 4 if params.get("att") == "quat" else 3
    start_gps = aid == "none" and params.get("ref") == "signals"        # a starting point from a GPS, not aiding
    return 3 + n_att + (3 if start_gps else 0) + (3 if aid in ("gps", "gpsvel") else 0) + (3 if aid == "gpsvel" else 0)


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


def _qmul(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Hamilton products a (x) b of (4, n) w-first quaternions."""
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return np.array([aw * bw - ax * bx - ay * by - az * bz, aw * bx + ax * bw + ay * bz - az * by,
                     aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw])


def _gyro_turns(t: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Body rates (rad/s, (3, n)) -> the rotation from the start, (3, 3, n): R(t) = R(0) . this (body-frame rates).
    One small rotation per step at the mean rate of its two ends; their running product as a parallel prefix scan
    (log2(n) vectorised rounds instead of a Python loop of n steps - speed: owner, 2026-12-01)."""
    n = w.shape[1]
    mid = 0.5 * (w[:, 1:] + w[:, :-1]) * np.diff(t)              # rotation vector per step
    ang = np.linalg.norm(mid, axis=0)
    s = np.where(ang > 1e-12, np.sin(0.5 * ang) / np.where(ang > 1e-12, ang, 1), 0.5)
    q = np.empty((4, n))
    q[:, 0] = (1.0, 0.0, 0.0, 0.0)
    q[0, 1:], q[1:, 1:] = np.cos(0.5 * ang), mid * s
    d = 1
    while d < n:                                                  # inclusive scan: q[k] = q[0] (x) ... (x) q[k]
        q[:, d:] = _qmul(q[:, :-d], q[:, d:])
        q /= np.linalg.norm(q, axis=0)
        d *= 2
    return _quat_rotation(q)


def _level(roll0: float, pitch0: float) -> np.ndarray:
    """Body -> NED at roll / pitch (radians), heading 0."""
    cr, sr, cp, sp = math.cos(roll0), math.sin(roll0), math.cos(pitch0), math.sin(pitch0)
    return np.array([[cp, sr * sp, cr * sp], [0.0, cr, -sr], [-sp, sr * cp, cr * cp]])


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
    t, f, a = _resample(t, f, a, params)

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
        R = np.einsum("ij,jkn->ikn", _level(roll0, pitch0), _gyro_turns(t, a))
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
        every = _pos_param(params, "kf_every", "The Kalman update interval (s)")
        if every:                                                # a sparser GPS: the first sample of each interval
            slot = np.floor((tg - tg[0]) / every + 1e-9)
            keep = np.r_[True, np.diff(slot) > 0]
            info["kf_every"] = [every, int(keep.sum())]
            tg, m = tg[keep], m[:, keep]
            if len(tg) < 2:
                raise InsError("Updating the filter that seldom leaves fewer than two GPS samples - choose a shorter interval.")
        ref = (float(m[0, 0]), float(m[1, 0]), float(m[2, 0]))
        ref_ecef, Ren = lla_to_ecef(*ref), _ecef_to_ned(ref[0], ref[1])
        gps = {"t": tg, "p": Ren @ (lla_to_ecef(*m[:3]) - ref_ecef[:, None]), "v": m[3:6] if aid == "gpsvel" else None}
    elif params.get("ref") == "signals":
        # the starting point is the GPS's first valid sample while the IMU records - the GPS does not correct
        # anything (to compare dead reckoning with an aided solution on one map)
        (tla, la), (tlo, lo), (tal, al) = [(_f64(ts), _f64(ys)) for ts, ys in signals[3 + n_att:6 + n_att]]
        m = np.vstack([la, _lin(tla, tlo, lo), _lin(tla, tal, al)])
        good = np.flatnonzero(np.isfinite(m).all(axis=0) & (tla >= t[0]) & (np.abs(m[0]) <= 90))
        if not len(good):
            raise InsError("The GPS has no valid sample while the IMU records - it can not give the starting point.")
        g0 = good[0]
        ref = (float(m[0, g0]), float(m[1, g0]), float(m[2, g0]))
        if tla[g0] - t[0] > 1.0:
            info["start_gps_late_s"] = round(float(tla[g0] - t[0]), 2)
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
        kf = str(params.get("kf_states", "15"))
        if kf not in ("9", "15"):
            raise InsError("The Kalman filter has 15 states (it corrects the attitude and the gyro bias) or 9.")
        p, v, t, R = _aided(t, f, R, gvec, gps, params, info, v0, att15=att == "gyro" and kf == "15",
                            still_gyro="gyro_bias" in info, w=a if att == "gyro" else None)
    sol = {"t": t, "p": p, "v": v, "R": R, "ref": ref, "info": info}
    return sol


def _pos_param(params: Dict, name: str, what: str) -> Optional[float]:
    v = params.get(name)
    if v in (None, "", 0):
        return None
    try:
        out = float(v)
    except (TypeError, ValueError):
        raise InsError(f"{what} is a number of seconds.") from None
    if not out > 0:
        raise InsError(f"{what} must be above 0.")
    return out


def _resample(t: np.ndarray, f: np.ndarray, a: np.ndarray, params: Dict):
    """params.dt (s): the IMU averaged over windows of dt before integrating (owner, 2026-12-02: control the step;
    keep the app fast). An average keeps each window's velocity and angle change - only the shape inside a window
    is lost - so the track barely moves while the work drops by the factor. A dt at or under the IMU's own step
    changes nothing."""
    dt = _pos_param(params, "dt", "The integration step")
    if not dt or len(t) < 3:
        return t, f, a
    own = float(np.median(np.diff(t)))
    if dt <= own * 1.01:
        return t, f, a
    slot = np.floor((t - t[0]) / dt + 1e-9).astype(np.int64)
    starts = np.r_[0, np.flatnonzero(np.diff(slot)) + 1]
    cnt = np.diff(np.r_[starts, len(t)]).astype(np.float64)
    mean = lambda x: np.add.reduceat(x, starts, axis=-1) / cnt           # noqa: E731 - per window
    tn = mean(t)
    if len(tn) < 3:
        raise InsError("The integration step is longer than the recording - choose a shorter one.")
    return tn, mean(f), (mean(a) if a.shape[0] else np.zeros((0, len(tn))))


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
    # velocity changes over about a second (per GPS sample they are mostly the GPS's noise)
    step = max(1, int(round(1.0 / max(float(np.median(np.diff(tg))), 1e-6)))) if len(tg) > 1 else 1
    tg, vg = tg[::step], vg[:, ::step]
    va = _cumtrapz(t, a_n[:2])
    vi = np.vstack([np.interp(tg, t, va[k]) for k in range(2)])
    di, dg = np.diff(vi, axis=1), np.diff(vg, axis=1)
    # only the start: there the gyros have not drifted yet - enough to see 30 m/s of velocity change (at least 10 s)
    seen = np.cumsum(np.hypot(dg[0], dg[1]))
    enough = np.flatnonzero((seen >= 30.0) & (tg[1:] - tg[0] >= 10.0))
    if len(enough):
        di, dg = di[:, :enough[0] + 1], dg[:, :enough[0] + 1]
    cross = float(np.sum(di[0] * dg[1] - di[1] * dg[0]))
    dot = float(np.sum(di[0] * dg[0] + di[1] * dg[1]))
    return math.atan2(cross, dot) if (cross or dot) else 0.0


def _num(params: Dict, name: str, default: float, what: str) -> float:
    v = params.get(name)
    if v in (None, ""):
        return default
    try:
        out = float(v)
    except (TypeError, ValueError):
        raise InsError(f"{what} is a number.") from None
    if not out > 0:
        raise InsError(f"{what} must be above 0.")
    return out


def kalman_settings(params: Dict, att15: bool, gps_vel: bool, v0_given: bool, still_gyro: bool) -> Dict:
    """The filter's initial conditions and noise (owner, 2026-12-01: "the Kalman matrices need initial conditions
    too"). P0 is diagonal - how sure each state is at the start (1 sigma); Q how much the motion may wander per
    second; R how far a GPS sample may be. Every one has a default that fits the case (a still start levels the
    attitude and reads the gyro bias, a typed velocity is surer than none) and may be typed in."""
    sp = _num(params, "sigma_gps", 2.5, "The GPS position noise (m)")
    sv = _num(params, "sigma_gpsvel", 0.3, "The GPS velocity noise (m/s)")
    out = {
        "sigma_acc": _num(params, "sigma_acc", 0.5, "The accelerometer noise (m/s² per √Hz)"),
        "sigma_bias": _num(params, "sigma_bias", 0.005, "The accelerometer bias walk (m/s² per √s)"),
        "sigma_gps": sp, "sigma_gpsvel": sv,
        "p0_pos": _num(params, "kf_p0_pos", sp, "The starting position's uncertainty (m)"),
        "p0_vel": _num(params, "kf_p0_vel", sv if gps_vel else 1.0 if v0_given else 5.0, "The starting velocity's uncertainty (m/s)"),
        "p0_ba": _num(params, "kf_p0_ba", 0.3, "The accelerometer bias's uncertainty (m/s²)"),
    }
    if att15:
        out.update({
            "sigma_gyro": _num(params, "sigma_gyro", 0.05, "The gyro noise (°/s per √Hz)"),
            "sigma_gbias": _num(params, "sigma_gbias", 0.001, "The gyro bias walk (°/s per √s)"),
            # levelled while still: sure; typed: fairly; levelled from the first samples while maybe moving: not
            "p0_att": _num(params, "kf_p0_att", 1.0 if still_gyro else 2.0 if params.get("roll0") not in (None, "", "auto")
                           else 5.0, "The starting roll / pitch uncertainty (°)"),
            # a heading found from the GPS's first turns is less sure than one typed in
            "p0_yaw": _num(params, "kf_p0_yaw", 30.0 if params.get("yaw0", "auto") in ("auto", None, "") else 10.0,
                           "The starting heading uncertainty (°)"),
            "p0_bg": _num(params, "kf_p0_bg", 0.05 if still_gyro else 0.5, "The gyro bias's uncertainty (°/s)"),
        })
    return out


def _local(t, f, R, gvec, att15) -> Dict:
    """Cumulative integrals over one stretch (a few seconds): of the acceleration (VA, PA), of the rotation (VR, PR)
    and, with the attitude a state, of the specific force in NED (VF, PF) and of [f_n x] VR (GV, GP). Kept for a
    stretch at a time, so the memory does not grow with the recording."""
    fn = np.einsum("ijn,jn->in", R, f)
    VA = _cumtrapz(t, fn + gvec)
    VR = _cumtrapz(t, R)
    L = {"VA": VA, "PA": _cumtrapz(t, VA), "VR": VR, "PR": _cumtrapz(t, VR)}
    if att15:
        VF = _cumtrapz(t, fn)
        GV = _cumtrapz(t, np.stack([np.cross(fn, VR[:, c], axis=0) for c in range(3)], axis=1))
        L.update({"VF": VF, "PF": _cumtrapz(t, VF), "GV": GV, "GP": _cumtrapz(t, GV)})
    return L


def _skews(v: np.ndarray) -> np.ndarray:
    """(K, 3, 3) cross-product matrices of the rows of v (K, 3)."""
    z = np.zeros(len(v))
    return np.stack([np.stack([z, -v[:, 2], v[:, 1]], -1), np.stack([v[:, 2], z, -v[:, 0]], -1),
                     np.stack([-v[:, 1], v[:, 0], z], -1)], 1)


def _steps(t, il, L, ks, att15):
    """F, Q and the input U of every step between the GPS samples il (local indices) of one stretch, at once.
    The motion between two samples is linear in the states, so the step is exact for the measured IMU:
    v_j = v_i + dVA - dVR b_a - [dVF x] phi + dGV' b_g, p alike, phi_j = phi_i - dVR b_g."""
    ns, ia = (15, 9) if att15 else (9, 6)
    i, j = il[:-1], il[1:]
    dt = t[j] - t[i]
    VRi = np.moveaxis(L["VR"][:, :, i], 2, 0)
    dVR = np.moveaxis(L["VR"][:, :, j], 2, 0) - VRi
    dPR = np.moveaxis(L["PR"][:, :, j] - L["PR"][:, :, i], 2, 0) - VRi * dt[:, None, None]
    I3 = np.eye(3)
    m = len(dt)
    F = np.broadcast_to(np.eye(ns), (m, ns, ns)).copy()
    F[:, 0:3, 3:6] = dt[:, None, None] * I3
    F[:, 0:3, ia:ia + 3] = -dPR
    F[:, 3:6, ia:ia + 3] = -dVR
    Q = np.zeros((m, ns, ns))
    q = ks["sigma_acc"] ** 2
    Q[:, 0:3, 0:3] = (q * dt ** 3 / 3)[:, None, None] * I3
    Q[:, 0:3, 3:6] = Q[:, 3:6, 0:3] = (q * dt ** 2 / 2)[:, None, None] * I3
    Q[:, 3:6, 3:6] = (q * dt)[:, None, None] * I3
    Q[:, ia:ia + 3, ia:ia + 3] = (ks["sigma_bias"] ** 2 * dt)[:, None, None] * I3
    if att15:
        VF, PF = L["VF"], L["PF"]
        SV = _skews((VF[:, j] - VF[:, i]).T)
        SP = _skews((PF[:, j] - PF[:, i] - VF[:, i] * dt).T)
        GVi = np.moveaxis(L["GV"][:, :, i], 2, 0)
        F[:, 0:3, 6:9] = -SP
        F[:, 3:6, 6:9] = -SV
        F[:, 0:3, 12:15] = np.moveaxis(L["GP"][:, :, j] - L["GP"][:, :, i], 2, 0) - GVi * dt[:, None, None] - SP @ VRi
        F[:, 3:6, 12:15] = np.moveaxis(L["GV"][:, :, j], 2, 0) - GVi - SV @ VRi
        F[:, 6:9, 12:15] = -dVR
        sg, sgb = math.radians(ks["sigma_gyro"]), math.radians(ks["sigma_gbias"])
        Q[:, 6:9, 6:9] = (sg * sg * dt)[:, None, None] * I3
        Q[:, 12:15, 12:15] = (sgb * sgb * dt)[:, None, None] * I3
    U = np.zeros((m, ns))
    U[:, 0:3] = (L["PA"][:, j] - L["PA"][:, i] - L["VA"][:, i] * dt).T
    U[:, 3:6] = (L["VA"][:, j] - L["VA"][:, i]).T
    return F, Q, U


def _along(t, il, L, xs, att15, last):
    """The states at every sample of one stretch, from the state at the GPS sample before it (the same closed form as
    the step). Samples il[0] .. il[-1] - 1, and to the stretch's end when it is the last one. Returns p, v, phi."""
    ia, ig = (9, 12) if att15 else (6, -1)
    end = len(t) if last else il[-1]
    s = np.arange(il[0], end)
    seg = np.clip(np.searchsorted(il, s, "right") - 1, 0, len(il) - 1)
    i0 = il[seg]
    dt = t[s] - t[i0]
    xk = xs[seg].T
    VA, PA, VR, PR = L["VA"], L["PA"], L["VR"], L["PR"]
    e = lambda M, x: np.einsum("ijn,jn->in", M, x)                       # noqa: E731 - (3, 3, n) times (3, n)
    ba = xk[ia:ia + 3]
    dVR = VR[:, :, s] - VR[:, :, i0]
    v = xk[3:6] + VA[:, s] - VA[:, i0] - e(dVR, ba)
    p = xk[0:3] + xk[3:6] * dt + PA[:, s] - PA[:, i0] - VA[:, i0] * dt - e(PR[:, :, s] - PR[:, :, i0] - VR[:, :, i0] * dt, ba)
    phi = None
    if att15:
        bg = xk[ig:ig + 3]
        VF, PF, GV, GP = L["VF"], L["PF"], L["GV"], L["GP"]
        dVF = VF[:, s] - VF[:, i0]
        dPF = PF[:, s] - PF[:, i0] - VF[:, i0] * dt
        rb = e(VR[:, :, i0], bg)
        phi = xk[6:9] - e(dVR, bg)
        v += -np.cross(dVF, xk[6:9], axis=0) + e(GV[:, :, s] - GV[:, :, i0], bg) - np.cross(dVF, rb, axis=0)
        p += -np.cross(dPF, xk[6:9], axis=0) + e(GP[:, :, s] - GP[:, :, i0] - GV[:, :, i0] * dt, bg) - np.cross(dPF, rb, axis=0)
    return s, seg, p, v, phi


def _attitude_offset(R_from: np.ndarray, R_to: np.ndarray) -> np.ndarray:
    """The small rotation vector phi with exp([phi x]) R_from = R_to (NED axes)."""
    D = R_to @ R_from.T
    ang = math.acos(max(-1.0, min(1.0, (np.trace(D) - 1) / 2)))
    vec = np.array([D[2, 1] - D[1, 2], D[0, 2] - D[2, 0], D[1, 0] - D[0, 1]])
    return vec * (ang / (2 * math.sin(ang))) if ang > 1e-12 else vec / 2


def _rotate_small(phi: np.ndarray, R: np.ndarray) -> np.ndarray:
    """exp([phi x]) R at every sample (Rodrigues): the attitude corrected by the estimated error."""
    th = np.linalg.norm(phi, axis=0)
    safe = np.where(th > 1e-12, th, 1.0)
    k = phi / safe
    s, c = np.where(th > 1e-12, np.sin(th), 0.0), np.where(th > 1e-12, 1 - np.cos(th), 0.0)
    z = 0 * k[0]
    K = np.array([[z, -k[2], k[1]], [k[2], z, -k[0]], [-k[1], k[0], z]])
    E = np.eye(3)[:, :, None] + s * K + c * np.einsum("ijn,jkn->ikn", K, K)
    return np.einsum("ijn,jkn->ikn", E, R)


def _aided(t, f, R, gvec, gps, params, info, v0=None, att15=False, still_gyro=False, w=None):
    """GPS-aided: a Kalman filter stepped once per GPS sample, the motion between samples in closed form; then
    (smooth) Rauch-Tung-Striebel backwards, and the IMU-rate track rebuilt from the states.
    9 states (the attitude given: p, v, b_a) or 15 (6DOF from the gyros: + the attitude error phi and the gyro bias).
    With 15 the filter is closed-loop (an error-state filter): every CHUNK_S seconds the estimated attitude error and
    gyro bias are fed back - the gyros integrated again from the corrected attitude with the bias taken off - so the
    linearisation never drifts far, however long the recording or large the gyro bias. The feedback is a known
    shift of the states, carried as an input of the next step, so the smoother runs over it unchanged."""
    tg = gps["t"]
    near = np.clip(np.searchsorted(t, tg), 1, len(t) - 1)     # one GPS sample per IMU sample: the nearest
    near = np.where(np.abs(t[near - 1] - tg) <= np.abs(t[near] - tg), near - 1, near)
    near, first = np.unique(near, return_index=True)
    zp = gps["p"][:, first]
    zv = gps["v"][:, first] if gps["v"] is not None else None
    start = int(near[0])
    t, f = t[start:], f[:, start:]
    R = R[:, :, start:]
    if w is not None:
        w = w[:, start:]
    idx = near - start
    n, K = len(t), len(idx)
    ks = kalman_settings(params, att15, zv is not None, v0 is not None, still_gyro)
    ns, ia = (15, 9) if att15 else (9, 6)
    p0 = [ks["p0_pos"]] * 2 + [1.5 * ks["p0_pos"] if params.get("kf_p0_pos") in (None, "") else ks["p0_pos"]]
    p0 += [ks["p0_vel"]] * 3
    if att15:
        p0 += [math.radians(ks["p0_att"])] * 2 + [math.radians(ks["p0_yaw"])]
    p0 += [ks["p0_ba"]] * 3
    if att15:
        p0 += [math.radians(ks["p0_bg"])] * 3
    off = _gps_off(params)
    after = int(np.searchsorted(t[idx], off[1], "right")) if off else -1   # the first GPS sample after an outage
    smooth = params.get("smooth", True) is not False
    m = 6 if zv is not None else 3                               # the GPS measures the first m states
    Z = np.vstack([zp, zv]).T if zv is not None else zp.T
    sp, sv = ks["sigma_gps"], ks["sigma_gpsvel"]
    Rm = np.diag([sp ** 2, sp ** 2, (1.5 * sp) ** 2] + ([sv * sv] * 3 if zv is not None else []))
    gate = 9.0 * (m + 8)

    # stretches of about CHUNK_S seconds between GPS samples (closed loop: the attitude fed back at their ends)
    cuts = [0]
    span = CHUNK_S if att15 else 60.0
    for k in range(1, K):
        if t[idx[k]] - t[idx[cuts[-1]]] >= span or k == K - 1:
            cuts.append(k)
    if len(cuts) == 1:
        cuts.append(0)
    chunks = list(zip(cuts[:-1], cuts[1:]))

    inv = np.linalg.inv

    def nominal(a, b, R_start, bh):
        if not att15 or w is None:
            return R[:, :, a:b]
        return np.einsum("ij,jkn->ikn", R_start, _gyro_turns(t[a:b], w[:, a:b] - bh[:, None]))

    def forward(R_init, bh_init, x0):
        """One forward pass (closed loop with 15 states) and the smoother over it."""
        x = x0.copy()
        P = np.diag(np.square(p0))
        xf, xp = np.zeros((K, ns)), np.zeros((K, ns))
        xf[0] = xp[0] = x
        C = np.zeros((max(K - 1, 0), ns, ns))                        # the smoother's gains, made a stretch at a time
        R_start, bh = R_init.copy(), bh_init.copy()
        plan = []                                                     # per stretch: its start attitude, bias, reset
        reset = np.zeros(ns)
        used, rejected = 1, 0
        resid: List[float] = []


        for ci, (k0, k1) in enumerate(chunks):
            last = ci == len(chunks) - 1
            a, b = idx[k0], (n if last else idx[k1] + 1)
            Rc = nominal(a, b, R_start, bh)
            il = idx[k0:k1 + 1] - a
            L = _local(t[a:b], f[:, a:b], Rc, gvec, att15)
            F, Q, U = _steps(t[a:b], il, L, ks, att15)
            if len(U):
                U[0] -= F[0] @ reset                                  # the feedback at the stretch's start
            plan.append((R_start.copy(), bh.copy(), reset.copy()))
            Pf_loc, Pp_loc = [P], []
            for q in range(len(U)):
                k = k0 + q + 1
                x = F[q] @ x + U[q]
                P = F[q] @ P @ F[q].T + Q[q]
                xp[k] = x
                Pp_loc.append(P)
                y = Z[k] - x[:m]
                if k == after:
                    info["outage_drift_m"] = round(float(np.linalg.norm(y[:3])), 2)
                Si = inv(P[:m, :m] + Rm)
                if float(y @ Si @ y) > gate:                           # a GPS jump: left out (said in the report)
                    rejected += 1
                else:
                    Kg = P[:, :m] @ Si
                    x = x + Kg @ y
                    P = P - Kg @ P[:m, :]
                    used += 1
                    resid.append(float(np.sqrt(y[0] ** 2 + y[1] ** 2 + y[2] ** 2)))
                xf[k] = x
                Pf_loc.append(P)
            if smooth and len(U):
                C[k0:k1] = np.array(Pf_loc[:-1]) @ np.swapaxes(F, 1, 2) @ inv(np.array(Pp_loc))
            if att15 and w is not None and not last:                  # feed the attitude error and gyro bias back
                reset = np.zeros(ns)
                reset[6:9], reset[12:15] = x[6:9], x[12:15]
                R_start = _rotate_small(x[6:9, None], Rc[:, :, -1:])[:, :, 0]
                bh = bh + x[12:15]

        xs = xf.copy()
        if smooth:
            for k in range(K - 2, -1, -1):
                xs[k] = xf[k] + C[k] @ (xs[k + 1] - xp[k + 1])
        return xs, plan, used, rejected, resid

    x0 = np.zeros(ns)
    x0[0:3] = zp[:, 0]
    x0[3:6] = zv[:, 0] if zv is not None else v0 if v0 is not None else 0.0
    R1, b1 = R[:, :, 0].copy(), np.zeros(3)
    xs, plan, used, rejected, resid = forward(R1, b1, x0)
    passes = 1
    while att15 and w is not None and smooth and passes < PASSES_MAX and \
            max(np.max(np.abs(xs[0, 6:9])), np.max(np.abs(xs[0, 12:15])) * 60) > math.radians(0.2):
        # the pass started off (a wrong start attitude, a large gyro bias): again from what the smoother found at
        # the start - its attitude and gyro bias - so the early part is linearised about a good attitude too
        x1 = x0.copy()
        R1 = _rotate_small(xs[0, 6:9, None], R1[:, :, None])[:, :, 0]
        b1 = b1 + xs[0, 12:15]
        x1[6:9] = -np.asarray(_attitude_offset(R[:, :, 0], R1))   # the same prior, about the new start
        x1[12:15] = -b1
        xs, plan, used, rejected, resid = forward(R1, b1, x1)
        passes += 1
    info["passes"] = passes

    # the IMU-rate track, a stretch at a time from the same nominal; smoothed, the small mismatch between the end of
    # one GPS interval and the next state is spread along it, so the track is continuous
    p, v = np.zeros((3, n)), np.zeros((3, n))
    R_out = np.empty((3, 3, n)) if att15 else R
    for ci, (k0, k1) in enumerate(chunks):
        last = ci == len(chunks) - 1
        a, b = idx[k0], (n if last else idx[k1] + 1)
        R_start, bh, reset = plan[ci]
        Rc = nominal(a, b, R_start, bh)
        il = idx[k0:k1 + 1] - a
        L = _local(t[a:b], f[:, a:b], Rc, gvec, att15)
        xl = xs[k0:k1 + 1].copy()
        xl[0] -= reset                                            # its first state as the new nominal sees it
        s, seg, pp, vv, phi = _along(t[a:b], il, L, xl, att15, last)
        if smooth and k1 > k0:
            F, _, U = _steps(t[a:b], il, L, ks, att15)
            if ci > 0 and att15:
                U[0] -= F[0] @ reset
            pred = np.einsum("kij,kj->ki", F, xs[k0:k1]) + U          # each interval's end, from its start
            miss = xs[k0 + 1:k1 + 1] - pred                             # (k1 - k0, ns)
            inside = seg < k1 - k0
            tl = t[a:b]
            j = il[np.minimum(seg + 1, k1 - k0)]
            i0 = il[seg]
            frac = np.where(inside & (tl[j] > tl[i0]), (tl[s] - tl[i0]) / np.where(tl[j] > tl[i0], tl[j] - tl[i0], 1), 0.0)
            mk = miss[np.minimum(seg, k1 - k0 - 1)].T * frac
            pp, vv = pp + mk[0:3], vv + mk[3:6]
            if phi is not None:
                phi = phi + mk[6:9]
        p[:, a + s], v[:, a + s] = pp, vv
        if att15:
            assert phi is not None
            R_out[:, :, a + s] = _rotate_small(phi, Rc[:, :, s])
    bias_g = None
    if att15:
        # the whole gyro bias at the end: read while still + fed back + the last state's own estimate
        bias_g = np.array(info.get("gyro_bias") or [0.0, 0.0, 0.0]) + plan[-1][1] + xs[-1, 12:15]
        info["gyro_bias_dps"] = [round(math.degrees(float(z)), 5) for z in bias_g]
    info.update({"mode": "gps-smoothed" if smooth else "gps-filter", "gps_used": used, "gps_rejected": rejected,
                 "gps_residual_rms": float(np.sqrt(np.mean(np.square(resid)))) if resid else None,
                 "bias": [float(z) for z in xs[-1, ia:ia + 3]],
                 "kalman": {"states": ns, **{k: round(float(v), 6) for k, v in ks.items()}}})
    return p, v, t, R_out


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
