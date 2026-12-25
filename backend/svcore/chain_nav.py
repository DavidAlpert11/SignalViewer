"""GN2 (owner, 2026-12-15): navigation in full - pure numbers on every sample, no app imports.

Every navigation solution found (any name the words point to; a position in metres from an origin is placed on Earth
first) against the truth in position (horizontal and height apart), velocity and attitude (heading included, wrapped):
RMS, the largest and when, and the drift (how the error grows with time); the solutions against each other and their
spread; which solution the vehicle flew on and when it switched (the one nearest its main output); resets (a jump in
position its velocity does not explain). Each sensor against the truth: bias, scale factor, delay (cross-correlation)
and noise - the gyros against the truth's body rates, the accelerometers against the specific force the truth's motion
makes, the magnetometer as a heading (tilt-compensated). Without a truth: the innovations and test ratios a filter
records, and the spread of the solutions."""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.navcheck import metres

G = 9.80665
Series = Tuple[np.ndarray, np.ndarray]


def _f(x) -> np.ndarray:
    return np.asarray(x, dtype=np.float64)


def on(t: np.ndarray, s: Series) -> np.ndarray:
    """a series at times t (not a number outside its own span)"""
    return np.interp(t, _f(s[0]), _f(s[1]), left=np.nan, right=np.nan)


def wrap(d: np.ndarray, period: float = 360.0) -> np.ndarray:
    return (d + period / 2) % period - period / 2


def stats(t: np.ndarray, e: np.ndarray) -> Dict[str, Optional[float]]:
    """an error over time: RMS, mean, the largest (absolute) and when, the drift - the slope of |error| against time,
    per minute (a solution left alone grows; a sound one does not)"""
    ok = np.isfinite(e) & np.isfinite(t)
    if ok.sum() < 3:
        return {"rms": None, "mean": None, "max": None, "tMax": None, "drift": None}
    t, e = t[ok], e[ok]
    a = np.abs(e)
    k = int(np.argmax(a))
    span = float(t[-1] - t[0])
    drift = float(np.polyfit(t - t[0], a, 1)[0] * 60.0) if span > 0 else None
    return {"rms": float(np.sqrt(np.mean(e ** 2))), "mean": float(np.mean(e)), "max": float(a[k]), "tMax": float(t[k]), "drift": drift}


def lla_errors(truth: Sequence[Series], nav: Sequence[Series]) -> Dict[str, Any]:
    """a solution's position against the truth's, on the truth's samples: north, east, horizontal, height (m)"""
    g = _f(truth[0][0])
    la_t, lo_t = _f(truth[0][1]), _f(truth[1][1])
    la_n, lo_n = on(g, nav[0]), on(g, nav[1])
    lat0 = float(np.nanmedian(la_t))
    dn, de = metres(la_n - la_t, lo_n - lo_t, lat0)
    dh = (on(g, nav[2]) - _f(truth[2][1])) if len(truth) > 2 and len(nav) > 2 else None
    return {"t": g, "n": dn, "e": de, "horiz": np.hypot(dn, de), "height": dh}


def axis_errors(ref: Sequence[Series], s: Sequence[Series], period: Optional[float] = None) -> List[Dict[str, Optional[float]]]:
    """per axis: the series against its reference on the reference's samples (angles wrapped when a period is given)"""
    out = []
    for r, x in zip(ref, s):
        t = _f(r[0])
        e = on(t, x) - _f(r[1])
        if period:
            e = wrap(e, period)
        out.append(stats(t, e))
    return out


def spread(tracks: Dict[str, Sequence[Series]], dt: float = 1.0) -> Optional[Dict[str, Any]]:
    """the solutions' spread: on a common clock, the largest distance between any two of them (horizontal, m) - the
    one measure of navigation a recording without truth still gives"""
    names = [k for k, v in tracks.items() if len(v) >= 2]
    if len(names) < 2:
        return None
    t0 = max(float(_f(tracks[k][0][0])[0]) for k in names)
    t1 = min(float(_f(tracks[k][0][0])[-1]) for k in names)
    if t1 <= t0:
        return None
    t = np.arange(t0, t1, dt)
    lat0 = float(np.nanmedian(_f(tracks[names[0]][0][1])))
    pos = {}
    for k in names:
        la, lo = on(t, tracks[k][0]), on(t, tracks[k][1])
        pos[k] = metres(la - lat0, lo, lat0)
    d = np.zeros(len(t))
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            d = np.fmax(d, np.hypot(pos[a][0] - pos[b][0], pos[a][1] - pos[b][1]))
    return {"names": names, **stats(t, d), "t": t, "d": d}


def active(main: Sequence[Series], lanes: Dict[str, Sequence[Series]], dt: float = 1.0, least: float = 3.0) -> Optional[Dict[str, Any]]:
    """which solution the vehicle flew on: per second, the one nearest its main output (the solution the autopilot
    publishes, e.g. POS); a switch is a change that lasts `least` s or more. None when the lanes are indistinguishable
    (all within 0.1 m of the main output)."""
    names = [k for k, v in lanes.items() if len(v) >= 2]
    if len(names) < 2:
        return None
    tm = _f(main[0][0])
    t = np.arange(tm[0], tm[-1], dt)
    if len(t) < 2:
        return None
    lat0 = float(np.nanmedian(_f(main[0][1])))
    la, lo = on(t, main[0]), on(t, main[1])
    dist = []
    for k in names:
        dn, de = metres(on(t, lanes[k][0]) - la, on(t, lanes[k][1]) - lo, lat0)
        dist.append(np.hypot(dn, de))
    D = np.vstack(dist)
    good = np.isfinite(D).any(axis=0)
    if not good.any() or float(np.nanmax(np.nanmax(D[:, good], axis=0) - np.nanmin(D[:, good], axis=0))) < 0.1:
        return None
    best = np.full(len(t), -1)
    best[good] = np.nanargmin(np.where(np.isfinite(D[:, good]), D[:, good], np.inf), axis=0)
    segs: List[Dict[str, Any]] = []
    for i in range(len(t)):
        if best[i] < 0:
            continue
        if segs and segs[-1]["k"] == best[i]:
            segs[-1]["t1"] = float(t[i])
        else:
            segs.append({"k": int(best[i]), "t0": float(t[i]), "t1": float(t[i])})
    # a stretch shorter than `least` joins the one before it (two lanes that agree swap the nearest from second to second)
    merged: List[Dict[str, Any]] = []
    for s in segs:
        if merged and (s["k"] == merged[-1]["k"] or s["t1"] - s["t0"] < least):
            merged[-1]["t1"] = s["t1"]
        else:
            merged.append(dict(s))
    out = [{"name": names[s["k"]], "t0": s["t0"], "t1": s["t1"]} for s in merged]
    return {"segments": out, "switches": [{"t": s["t0"], "from": out[i - 1]["name"], "to": s["name"]} for i, s in enumerate(out) if i]}


def resets(t: np.ndarray, n: np.ndarray, e: np.ndarray, thr: Optional[float] = None, written: float = 0.0) -> List[Dict[str, float]]:
    """jumps in position: a step from one sample to the next beyond what the motion around it (the median step of the
    samples around) explains - a filter's reset, a GPS glitch taken in. Beyond: more than twice the way flown in that
    time, seven times the usual scatter of these steps, and three of the steps the position is written with (`written`, m).
    `thr`: a person's own limit (m) instead."""
    if len(t) < 5:
        return []
    step = np.hypot(np.diff(n), np.diff(e))
    k = 5
    pad = np.r_[np.full(k, np.nan), step, np.full(k, np.nan)]
    around = np.array([np.nanmedian(np.r_[pad[i:i + k], pad[i + k + 1:i + 2 * k + 1]]) for i in range(len(step))])
    flown = np.nan_to_num(around)
    over = step - flown
    if thr is None:
        lim = np.maximum(np.maximum(flown, 7.0 * 1.4826 * float(np.nanmedian(np.abs(over - np.nanmedian(over))))), 3.0 * written)
    else:
        lim = np.full(len(over), thr)
    out = []
    for i in np.flatnonzero(over > lim):
        out.append({"t": float(t[i + 1]), "jump": float(over[i])})
    return out[:50]


def left_usual(t: np.ndarray, e: np.ndarray, smooth_s: float = 1.0) -> Dict[str, Any]:
    """An error against the truth with no limit from outside: {usual (its size in its quietest part), spans (where it is
    LEFT times that, a second or more), offset / offsetTimes (a steady offset: on one side of the truth nearly all the
    time, beyond seven times its own scatter), else None}. Read over a second: a logged value's noise is no gap."""
    from svcore import navcheck as nc
    from svcore.reference import LEFT, _quiet, quietest
    ok = np.isfinite(e) & np.isfinite(t)
    t, e = t[ok], e[ok]
    out: Dict[str, Any] = {"usual": 0.0, "spans": [], "offset": None, "offsetTimes": None}
    if len(t) < 20:
        return out
    step = float(np.median(np.diff(t)))
    k = max(1, int(round(smooth_s / step))) if step > 0 else 1
    c = np.r_[0.0, np.cumsum(e)]
    i = np.arange(len(e))
    lo, hi = np.maximum(i - k // 2, 0), np.minimum(i + k // 2 + 1, len(e))
    s = (c[hi] - c[lo]) / (hi - lo)
    # one of the quieter parts, not the quietest: an angle's error wanders, and its best moment is not what is usual
    out["usual"] = usual = max(quietest(t, s), min(_quiet(t, np.abs(s)), float(np.median(np.abs(s))) * 2))
    if usual > 1e-9 * max(1.0, float(np.max(np.abs(e)))):
        out["spans"] = nc.stretches(t, s, LEFT * usual, 1.0)
    mid = float(np.median(e))
    scatter = 1.4826 * float(np.median(np.abs(e - mid)))
    if abs(mid) > 7.0 * scatter and float(np.mean(np.sign(e) == np.sign(mid))) > 0.99 and abs(mid) > 0:
        out["offset"], out["offsetTimes"] = abs(mid), abs(mid) / scatter if scatter > 0 else None
    return out


def sensor_fit(s: Series, ref: Series, lag: float = 0.0, period: Optional[float] = None) -> Dict[str, Optional[float]]:
    """a sensor against its reference (the delay taken out first): sensor = scale · reference + bias, the noise the
    spread of what is left; the scale only when the reference moves enough to tell it (its spread over 5 % of its
    mean level, else 1 and the bias is the mean error)"""
    tr = _f(ref[0]) + lag
    yr = _f(ref[1])
    ys = on(tr, s)
    ok = np.isfinite(ys) & np.isfinite(yr)
    if ok.sum() < 5:
        return {"bias": None, "scale": None, "noise": None}
    x, y = yr[ok], ys[ok]
    if period:
        y = x + wrap(y - x, period)
    moves = float(np.std(x)) > 0.05 * max(abs(float(np.mean(x))), 1e-9) and float(np.ptp(x)) > 0 and not period
    if moves:
        A = np.column_stack([x, np.ones(len(x))])
        (sc, b), *_ = np.linalg.lstsq(A, y, rcond=None)
        res = y - (sc * x + b)
        return {"bias": float(b), "scale": float(sc), "noise": float(np.std(res)), "meanErr": float(np.mean(y - x))}
    e = y - x
    return {"bias": float(np.mean(e)), "scale": None, "noise": float(np.std(e - np.mean(e))), "meanErr": float(np.mean(e))}


def dcm(roll: np.ndarray, pitch: np.ndarray, yaw: np.ndarray) -> np.ndarray:
    """body -> NED rotation matrices (N, 3, 3) from Euler angles in radians (yaw, pitch, roll)"""
    cr, sr, cp, sp, cy, sy = np.cos(roll), np.sin(roll), np.cos(pitch), np.sin(pitch), np.cos(yaw), np.sin(yaw)
    return np.stack([
        np.stack([cp * cy, sr * sp * cy - cr * sy, cr * sp * cy + sr * sy], -1),
        np.stack([cp * sy, sr * sp * sy + cr * cy, cr * sp * sy - sr * cy], -1),
        np.stack([-sp, sr * cp, cr * cp], -1)], -2)


def specific_force(t: np.ndarray, vn: np.ndarray, ve: np.ndarray, vd: np.ndarray, roll: np.ndarray, pitch: np.ndarray,
                   yaw: np.ndarray) -> np.ndarray:
    """what an ideal accelerometer feels (m/s², body axes, N x 3) from the truth's motion: the NED acceleration minus
    gravity, turned into the body - angles in radians"""
    a = np.column_stack([np.gradient(vn, t), np.gradient(ve, t), np.gradient(vd, t) - G])
    C = dcm(roll, pitch, yaw)
    return np.einsum("nji,nj->ni", C, a)


def mag_heading(mx: np.ndarray, my: np.ndarray, mz: np.ndarray, roll: np.ndarray, pitch: np.ndarray) -> np.ndarray:
    """the heading (deg, 0-360, magnetic) a three-axis magnetometer in body axes gives, levelled by roll and pitch (rad)"""
    hx = mx * np.cos(pitch) + my * np.sin(roll) * np.sin(pitch) + mz * np.cos(roll) * np.sin(pitch)
    hy = my * np.cos(roll) - mz * np.sin(roll)
    return np.degrees(np.arctan2(-hy, hx)) % 360.0


def innovations(series: Dict[str, Series], ratio: bool) -> Dict[str, Any]:
    """a filter's own record of how its measurements fit its prediction: each innovation's RMS and largest; for test
    ratios (1 = the gate) the share of time over 1 and the largest"""
    out: Dict[str, Any] = {}
    for name, (t, y) in series.items():
        y = _f(y)
        ok = np.isfinite(y)
        if ok.sum() < 3:
            continue
        a = np.abs(y[ok])
        k = int(np.argmax(a))
        row = {"rms": float(np.sqrt(np.mean(a ** 2))), "max": float(a[k]), "tMax": float(_f(t)[ok][k])}
        if ratio:
            row["over"] = float(np.mean(a > 1.0))
        out[name] = row
    return out


DRIFT_AT = (10.0, 30.0, 60.0, 120.0)


def drift(tau: np.ndarray, dn: np.ndarray, de: np.ndarray, dd: np.ndarray, lim: float,
          vel: Optional[Sequence[np.ndarray]] = None) -> Dict[str, Any]:
    """INS1: the IMU integrated alone against the navigation solution - how far it is off after 10 / 30 / 60 / 120 s
    (horizontal and vertical), how long it stays within `lim` (m), each axis's largest, and the accelerometer bias the
    horizontal drift is worth: an error of ½·b·t² fitted by least squares (b = 2·Σh·t² / Σt⁴) - what a constant bias
    gives, so a much larger growth says the attitude or the axes are off rather than the sensor. `tau`: seconds from
    the start of the integration; `vel`: the velocity's differences N / E / D (m/s) when the solution has a velocity."""
    ok = np.isfinite(tau) & np.isfinite(dn) & np.isfinite(de) & np.isfinite(dd)
    if ok.sum() < 5:
        return {"n": 0}
    tau, dn, de, dd = tau[ok], dn[ok], de[ok], dd[ok]
    h = np.hypot(dn, de)
    span = float(tau[-1] - tau[0])
    at = [{"t": s, "h": float(np.interp(s, tau, h)), "v": float(np.interp(s, tau, np.abs(dd)))} for s in DRIFT_AT if s <= span]
    over = np.flatnonzero(h > lim)
    within = float(tau[over[0]]) if len(over) else span
    t4 = float(np.sum(tau ** 4))
    bias = float(2.0 * np.sum(h * tau ** 2) / t4) if t4 > 0 else None
    out: Dict[str, Any] = {"n": int(ok.sum()), "span": span, "at": at, "within": within, "lim": float(lim), "held": not len(over),
                           "bias": bias, "final": float(h[-1]), "finalV": float(abs(dd[-1])),
                           "axes": {k: float(np.max(np.abs(x))) for k, x in (("N", dn), ("E", de), ("D", dd))}}
    if vel is not None:
        vv = [np.asarray(x, dtype=np.float64)[ok] for x in vel]
        out["vel"] = {k: float(np.nanmax(np.abs(x))) if np.isfinite(x).any() else None for k, x in zip("NED", vv)}
    return out
