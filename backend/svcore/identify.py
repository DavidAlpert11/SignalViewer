"""The vehicle's physical model identified from a recording (IN6, owner 2026-12-09: "can the experiment strengthen the
models, something automatic?").

A recording of the chain holds both sides of the equations of motion: what was commanded (the mixer's thrust and
moments, each loop's command) and what the body then did (the accelerometers, the gyros, the velocity, each loop's
response). Each relation below is a straight line between the two, fitted by least squares on every sample:

- thrust:   the specific force along the body's thrust axis = gain · command + offset     -> gain, the hover command
- drag:     the specific force along body x / y = -c · the body's speed on that axis      -> c forward, c sideways
- moments:  the change of a body rate = authority · the mixer's input - damping · the rate -> authority, damping per axis
- response: the change of a response = (command - response) / time constant               -> the time constant per loop

The same fit on the model's simulation gives the value the model really flies with, whatever its own structure and
parameter names are: the flight's value over the simulation's is the factor to put on the model's parameter. Each value
comes with a 95 % interval (widened for the residual's correlation in time), R² and R² on the stretches of the
recording the fit did not see - a relation that does not hold there is said to be not found, never reported as a number.

Pure numpy, no app imports."""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import chain as ch
from svcore import navcheck as nc

Series = Tuple[np.ndarray, np.ndarray]
Reader = Callable[[str], Series]

R2_MIN = 0.3            # below it (on the fit, or on the part the fit did not see) the relation is "not found"
CI_MAX = 0.3            # ... and so is a value whose 95 % interval is wider than this share of it
WINDOW = 0.5            # seconds each change is taken over (moments, responses): long enough to rise above the noise
WRAPPING = ("yaw", "heading", "course")


def _f(x) -> np.ndarray:
    return np.asarray(x, dtype=np.float64)


def ols(X: np.ndarray, y: np.ndarray, intercept: bool = True) -> Optional[Dict[str, Any]]:
    """y = X · coef (+ offset): the coefficients (the offset last), their covariance widened by the residual's lag-1
    correlation, R², and R² on the half the fit did not see (the worse of the two halves). None: too few samples."""
    X = np.atleast_2d(_f(X).T).T
    y = _f(y)
    ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
    X, y = X[ok], y[ok]
    A = np.column_stack([X, np.ones(len(y))]) if intercept else X
    n, k = A.shape
    if n < max(30, 5 * k) or float(np.ptp(y)) <= 0:
        return None

    def solve(a, b):
        return np.linalg.lstsq(a, b, rcond=None)[0]

    def r2(a, b, c):
        tot = float(np.sum((b - b.mean()) ** 2))
        return 1.0 - float(np.sum((b - a @ c) ** 2)) / tot if tot > 0 else 0.0
    coef = solve(A, y)
    res = y - A @ coef
    s2 = float(res @ res) / (n - k)
    rho = float(np.clip(np.corrcoef(res[:-1], res[1:])[0, 1], 0.0, 0.98)) if n > 3 and np.ptp(res) > 0 else 0.0
    try:
        cov = s2 * np.linalg.inv(A.T @ A) * (1 + rho) / (1 - rho)
    except np.linalg.LinAlgError:
        return None
    # the unseen part: ten stretches of the recording, every other one fitted and the rest predicted, both ways (a
    # mission is not the same flight from start to end, so a plain first half / second half would compare two flights)
    odd = (np.arange(n) * 10 // n) % 2 == 1
    test = min(r2(A[odd], y[odd], solve(A[~odd], y[~odd])), r2(A[~odd], y[~odd], solve(A[odd], y[odd])))
    return {"coef": coef, "cov": cov, "r2": r2(A, y, coef), "r2test": float(test), "n": int(n)}


def _row(key: str, value: float, var: float, fit: Dict[str, Any], unit: str, **kw) -> Dict[str, Any]:
    found = fit["r2"] >= R2_MIN and fit["r2test"] >= R2_MIN and np.isfinite(value) and 1.96 * np.sqrt(max(var, 0.0)) <= CI_MAX * abs(value)
    return {"key": key, "value": float(value), "ci": float(1.96 * np.sqrt(max(var, 0.0))), "r2": float(fit["r2"]),
            "r2test": float(fit["r2test"]), "n": fit["n"], "unit": unit, "found": bool(found), **kw}


def _body(roll: np.ndarray, pitch: np.ndarray, yaw: np.ndarray, n: np.ndarray, e: np.ndarray, d: np.ndarray):
    """a north-east-down vector in body axes (x forward, y right, z down); the angles in radians"""
    cr, sr, cp, sp, cy, sy = np.cos(roll), np.sin(roll), np.cos(pitch), np.sin(pitch), np.cos(yaw), np.sin(yaw)
    x = cp * cy * n + cp * sy * e - sp * d
    y = (sr * sp * cy - cr * sy) * n + (sr * sp * sy + cr * cy) * e + sr * cp * d
    z = (cr * sp * cy + sr * sy) * n + (cr * sp * sy - sr * cy) * e + cr * cp * d
    return x, y, z


def _grad(y: np.ndarray, t: np.ndarray) -> np.ndarray:
    return np.gradient(y, t) if len(t) > 2 else np.zeros_like(y)


def _steps(t: np.ndarray) -> Tuple[int, float]:
    dt = float(np.nanmedian(np.diff(t))) if len(t) > 2 else 0.0
    return (max(2, int(round(WINDOW / dt))) if dt > 0 else 0), dt


def _cum(t: np.ndarray, y: np.ndarray) -> np.ndarray:
    """the running integral (trapezoid), 0 at the first sample; a missing value adds nothing"""
    y = np.where(np.isfinite(y), y, 0.0)
    return np.concatenate([[0.0], np.cumsum(0.5 * (y[1:] + y[:-1]) * np.diff(t))])


def _over(t: np.ndarray, k: int, *ys: np.ndarray) -> List[np.ndarray]:
    """each series integrated over windows of k samples, half a window apart"""
    return [(c[k:] - c[:-k])[::max(1, k // 2)] for c in (_cum(t, y) for y in ys)]


def state_of(p: Dict) -> Optional[Dict]:
    """the body's state the fit reads: the truth when the recording has one (a simulation, a reference system), else
    its first navigation solution (a flight)"""
    for o in [p.get("truth")] + list(p.get("navigation") or []):
        if o and all(o["picks"].get(r) for r in ("roll", "pitch", "yaw", "vn", "ve", "vd")):
            return o
    return None


def fit(p: Dict, read: Reader) -> Dict[str, Any]:
    """every relation the recording has both sides of. rows: {key, value, ci (95 % half-width), r2, r2test, n, unit,
    found, name? (a loop's)}; state: the object the body's motion was read from; imu: whether accelerometers were used
    (else the velocity's derivative); missing: what was not recorded, by relation."""
    rows: List[Dict[str, Any]] = []
    missing: List[str] = []
    obj = state_of(p)
    mix = (p.get("mixer") or {}).get("inputs") or {}
    out: Dict[str, Any] = {"rows": rows, "state": obj["name"] if obj else None, "imu": False, "missing": missing}
    if obj:
        pk = obj["picks"]
        data = {r: (_f(read(pk[r]["id"])[0]), _f(read(pk[r]["id"])[1])) for r in ("roll", "pitch", "yaw", "vn", "ve", "vd")}
        t = data["roll"][0]
        on = lambda s: np.interp(t, _f(s[0]), _f(s[1]))                       # noqa: E731
        rad = ch._att_rad(data)
        roll, pitch, yaw = (np.unwrap(a) for a in (on(data[r]) if rad else np.radians(on(data[r])) for r in ("roll", "pitch", "yaw")))
        vn, ve, vd = on(data["vn"]), on(data["ve"]), on(data["vd"])
        # the specific force in body axes: the accelerometers, or the velocity's derivative less gravity
        imu = ch._imu(p)
        if imu:
            scale = nc.G if imu["accUnit"] == "g" else 1.0
            fx, fy, fz = (scale * on(read(i)) for i in imu["acc"])
            out["imu"] = True
        else:
            fx, fy, fz = _body(roll, pitch, yaw, _grad(vn, t), _grad(ve, t), _grad(vd, t) - nc.G)
        up = -fz if np.nanmedian(fz) < 0 else fz                              # along the thrust axis, whichever way z points
        vx, vy, _vz = _body(roll, pitch, yaw, vn, ve, vd)
        if mix.get("thrust"):
            u = on(read(mix["thrust"]))
            f = ols(u, up)
            if f is not None and f["coef"][0] > 0:
                k, b = float(f["coef"][0]), float(f["coef"][1])
                rows.append(_row("thrust.gain", k, f["cov"][0, 0], f, "m/s² per unit"))
                hover = (nc.G - b) / k
                g = np.array([-(nc.G - b) / k ** 2, -1.0 / k])
                # the hover command is the level the thrust works at: found whenever the vehicle held its height at all
                fh = dict(f, r2=1.0, r2test=1.0) if abs(np.nanmedian(up) - nc.G) < 0.2 * nc.G else f
                rows.append(_row("thrust.hover", hover, float(g @ f["cov"] @ g), fh, "unit"))
        else:
            missing.append("thrust")
        for key, v, force in (("drag.x", vx, fx), ("drag.y", vy, fy)):
            if np.nanstd(v) < 0.3:
                continue                                                      # never flew along this axis: nothing to fit
            f = ols(v, force)
            if f is not None:
                rows.append(_row(key, -float(f["coef"][0]), f["cov"][0, 0], f, "1/s"))
        # moments: the body rates (the gyros, else the attitude's derivative) against the mixer's inputs
        if imu and imu.get("gyro"):
            w = [on(read(i)) for i in imu["gyro"]]
            if max(float(np.nanmax(np.abs(x))) for x in w) > 20.0:
                w = [np.radians(x) for x in w]
        else:
            w = [_grad(roll, t), _grad(pitch, t), _grad(yaw, t)]
        k, _dt = _steps(t)
        for ax, rate in zip(("roll", "pitch", "yaw"), w):
            if not mix.get(ax):
                missing.append(ax)
                continue
            if not k or len(t) < 6 * k:
                continue
            rate = np.degrees(rate)
            dw = (rate[k:] - rate[:-k])[::max(1, k // 2)]
            iu, iw = _over(t, k, on(read(mix[ax])), rate)
            f = ols(np.column_stack([iu, iw]), dw, intercept=False)
            if f is not None:
                rows.append(_row(f"moment.{ax}.gain", float(f["coef"][0]), f["cov"][0, 0], f, "°/s² per unit"))
                rows.append(_row(f"moment.{ax}.damping", -float(f["coef"][1]), f["cov"][1, 1], f, "1/s"))
    else:
        missing.append("state")
    # each loop's response to its command; the actuators of one kind together (four motors are one row)
    groups: Dict[str, List[Dict]] = {}
    for lp in p["loops"]:
        if lp["layer"] not in ("control", "actuators") or lp["kind"] in WRAPPING:
            continue
        groups.setdefault("actuators:" + lp["kind"] if lp["layer"] == "actuators" else "loop:" + lp["name"], []).append(lp)
    for gkey, lps in groups.items():
        X: List[np.ndarray] = []
        Y: List[np.ndarray] = []
        dt_min = 0.0
        for lp in lps:
            tu, u = read(lp["setpoint"])
            ty, y = read(lp["measured"])
            ty, y = _f(ty), _f(y)
            u = np.interp(ty, _f(tu), _f(u))
            k, dt = _steps(ty)
            if not k or len(ty) < 6 * k:
                continue
            dt_min = max(dt_min, 0.5 * dt)
            Y.append((y[k:] - y[:-k])[::max(1, k // 2)])
            X.append(_over(ty, k, u - y)[0])
        if not X:
            continue
        f = ols(np.concatenate(X), np.concatenate(Y), intercept=False)
        if f is None or f["coef"][0] <= 0:
            continue
        s = float(f["coef"][0])
        names = [lp["name"] for lp in lps]
        if 1.0 / s < dt_min:
            f = dict(f, r2test=0.0)                                           # faster than the recording's sampling can tell
        rows.append(_row("lag." + (names[0] if len(names) == 1 else gkey), 1.0 / s, float(f["cov"][0, 0]) / s ** 4, f, "s",
                         name=names[0] if len(names) == 1 else None, names=names, layer=lps[0]["layer"]))
    rows += sensor_noise(p, read)
    return out


_Q_UNIT = {"altitude": "m", "alt": "m", "range": "m", "heading": "°", "speed": "m/s", "airspeed": "m/s", "position": "m"}


def sensor_noise(p: Dict, read: Reader) -> List[Dict[str, Any]]:
    """IN6: each sensor's noise as its model would set it - the standard deviation of its error against the truth once its
    bias and delay are taken out (chain.sensor_numbers), with a 95 % interval from the error's own correlation (a noise
    that wanders is fewer independent samples than it has samples)"""
    truth = p.get("truth")
    rows: List[Dict[str, Any]] = []
    if not truth:
        return rows
    for s in p["sensors"]:
        q = s["quantity"]
        if q in ("acc", "gyro") or s["sensor"] == "gps":
            continue
        ref = ch._truth_series(truth, q, read)
        if ref is None:
            continue
        period = 360.0 if q == "heading" else None
        n = ch.sensor_numbers(read(s["id"]), ref, period)
        if not n.get("noise"):
            continue
        _t, e = ch._err_on(ref, read(s["id"]), period)
        e = e - float(np.mean(e))
        rho = float(np.clip(np.corrcoef(e[:-1], e[1:])[0, 1], 0.0, 0.98)) if len(e) > 3 and np.ptp(e) > 0 else 0.0
        n_eff = max(2.0, len(e) * (1 - rho) / (1 + rho))
        sd = float(n["noise"])
        var = (sd / np.sqrt(2.0 * (n_eff - 1))) ** 2
        rows.append(_row("noise." + s["name"], sd, var, {"r2": 1.0, "r2test": 1.0, "n": int(len(e))}, ch._unit(s["name"]) or _Q_UNIT.get(q, ""),
                         name=s["name"], quantity=q))
    return rows


def compare(model: Sequence[Dict], real: Sequence[Dict], least: float = 10.0) -> List[Dict[str, Any]]:
    """the flight's values against the simulation's, per parameter both found: the factor to put on the model's
    parameter, its 95 % interval, and whether the two differ (beyond both intervals and beyond `least` percent)"""
    a = {r["key"]: r for r in model}
    out = []
    for r in real:
        m = a.get(r["key"])
        if m is None:
            continue
        row = {"key": r["key"], "model": m, "real": r, "both": bool(m["found"] and r["found"]), "differs": False,
               "factor": None, "factorCi": None}
        if row["both"] and abs(m["value"]) > 1e-12:
            fac = r["value"] / m["value"]
            row["factor"] = float(fac)
            row["factorCi"] = float(abs(fac) * np.hypot(r["ci"] / max(abs(r["value"]), 1e-12), m["ci"] / abs(m["value"])))
            row["differs"] = bool(abs(r["value"] - m["value"]) > np.hypot(r["ci"], m["ci"]) and abs(fac - 1.0) * 100.0 > least)
        out.append(row)
    return out


def corrections(rows: Sequence[Dict]) -> Dict[str, Dict[str, float]]:
    """what to change in the model, as data: per parameter that differs - multiply by this (and the flight's value)"""
    return {r["key"]: {"multiply": round(r["factor"], 3), "flight": float("%.4g" % r["real"]["value"]),
                       "simulation": float("%.4g" % r["model"]["value"]), "interval": float("%.2g" % r["real"]["ci"])}
            for r in rows if r["differs"]}
