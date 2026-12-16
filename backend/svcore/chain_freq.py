"""GN7: frequency sweeps through the chain - pure functions. A sweep (a chirp: a sine whose frequency rises or falls) is
found in a command by its zero crossings; its response measured as a frequency response (Welch: gain, phase,
coherence), judged only where the coherence says the response is the sweep's; from it the bandwidth, the delay, the
resonances, the margins when the loop's open-loop response can be had, and the repeatability of two sweeps alike.
(Not the app's Sweeps area - a table of runs; this is one recording's frequency response.)"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence

import numpy as np


def _uniform(t: np.ndarray, *ys: np.ndarray):
    dt = float(np.median(np.diff(t))) if len(t) > 1 else 0.0
    if dt <= 0:
        return None
    g = np.arange(t[0], t[-1], dt)
    return g, dt, [np.interp(g, t, y) for y in ys]


def _baseline(y: np.ndarray, n: int) -> np.ndarray:
    n = max(3, min(n, len(y)))
    c = np.cumsum(np.insert(y, 0, 0.0))
    m = (c[n:] - c[:-n]) / n
    pad = n // 2
    return np.concatenate([np.full(pad, m[0]), m, np.full(len(y) - len(m) - pad, m[-1])])


def find_chirps(t: np.ndarray, y: np.ndarray, min_cycles: int = 8, min_ratio: float = 3.0, slow: float = 10.0) -> List[Dict[str, Any]]:
    """the sweeps in a signal: stretches whose half-periods shorten (or lengthen) steadily - the frequency at least
    `min_ratio` times over at least `min_cycles` cycles, its log rising with the crossings (r ≥ 0.9). The signal's own
    slow motion (a `slow`-second mean) is taken out first. Each: {t0, t1, f0, f1, cycles, amp}"""
    u = _uniform(np.asarray(t, float), np.asarray(y, float))
    if u is None:
        return []
    g, dt, (v,) = u
    ok = np.isfinite(v)
    if ok.sum() < 50:
        return []
    v = np.where(ok, v, 0.0)
    v = v - _baseline(v, int(slow / dt))
    s = np.sign(v)
    z = np.flatnonzero((s[:-1] < 0) & (s[1:] >= 0) | (s[:-1] > 0) & (s[1:] <= 0))
    if len(z) < 2 * min_cycles:
        return []
    tz = g[z]
    half = np.diff(tz)
    amp = np.array([float(np.max(np.abs(v[a:b + 1]))) for a, b in zip(z[:-1], z[1:])])
    f = 1.0 / (2.0 * np.maximum(half, dt))
    out: List[Dict[str, Any]] = []
    k = 0
    while k < len(f) - 1:
        j = k
        ref = float(np.median(amp[k:k + 6])) or 1.0
        while j + 1 < len(f) and 0.75 * f[j] <= f[j + 1] <= 1.5 * f[j] and amp[j + 1] >= 0.3 * ref:
            j += 1
        down = j
        jd = k
        while jd + 1 < len(f) and 0.67 * f[jd] <= f[jd + 1] <= 1.33 * f[jd] and amp[jd + 1] >= 0.3 * ref:
            jd += 1
        end = max(down, jd)
        if end - k >= 2 * min_cycles:
            lf = np.log(f[k:end + 1])
            r = float(np.corrcoef(np.arange(len(lf)), lf)[0, 1]) if np.std(lf) > 0 else 0.0
            f0, f1 = float(np.median(f[k:k + 3])), float(np.median(f[end - 2:end + 1]))
            if abs(r) >= 0.9 and max(f0, f1) / min(f0, f1) >= min_ratio:
                out.append({"t0": float(tz[k]), "t1": float(tz[end + 1]), "f0": f0, "f1": f1, "cycles": (end - k + 1) / 2.0,
                            "amp": float(np.median(amp[k:end + 1]))})
                k = end + 1
                continue
        k += 1
    return out


def frf(t: np.ndarray, x: np.ndarray, y: np.ndarray, f0: float, f1: float, n: int = 24) -> Optional[Dict[str, Any]]:
    """the frequency response y / x over the sweep (H1 = Pxy / Pxx, Welch: a quarter of the sweep per segment, 3/4
    overlapping), on a log grid from f0 to f1: gain (dB), phase (deg, unwrapped from the low end), coherence"""
    from scipy import signal as sg
    u = _uniform(np.asarray(t, float), np.asarray(x, float), np.asarray(y, float))
    if u is None:
        return None
    _, dt, (xx, yy) = u
    ok = np.isfinite(xx) & np.isfinite(yy)
    if ok.sum() < 64:
        return None
    xx, yy = xx[ok] - np.mean(xx[ok]), yy[ok] - np.mean(yy[ok])
    fs = 1.0 / dt
    nper = max(32, len(xx) // 4)
    fr, pxy = sg.csd(xx, yy, fs=fs, nperseg=nper, noverlap=3 * nper // 4)
    _, pxx = sg.welch(xx, fs=fs, nperseg=nper, noverlap=3 * nper // 4)
    _, coh = sg.coherence(xx, yy, fs=fs, nperseg=nper, noverlap=3 * nper // 4)
    lo, hi = max(min(f0, f1), 2.0 * fr[1] if len(fr) > 1 else 0.0), min(max(f0, f1), 0.45 * fs)
    if hi <= lo:
        return None
    H = pxy / np.where(pxx > 0, pxx, np.nan)
    grid = np.geomspace(lo, hi, n)
    k = (fr >= lo * 0.8) & (fr <= hi * 1.2)
    ph = np.degrees(np.unwrap(np.angle(H[k])))
    return {"f": grid.tolist(), "gain": (20 * np.log10(np.interp(grid, fr[k], np.abs(H[k])) + 1e-300)).tolist(),
            "phase": np.interp(grid, fr[k], ph).tolist(), "coh": np.interp(grid, fr, coh).tolist()}


def judged(r: Dict[str, Any], coh_min: float) -> np.ndarray:
    return np.asarray(r["coh"]) >= coh_min


def bandwidth(r: Dict[str, Any], coh_min: float) -> Optional[Dict[str, float]]:
    """the -3 dB bandwidth against the low-frequency gain (the first three judged points): {f, g0} - None when it does
    not drop 3 dB inside the judged band"""
    ok = judged(r, coh_min)
    f, g = np.asarray(r["f"]), np.asarray(r["gain"])
    if ok.sum() < 4:
        return None
    g0 = float(np.median(g[ok][:3]))
    for i in range(1, len(f)):
        if ok[i] and ok[i - 1] and g[i] < g0 - 3 <= g[i - 1]:
            w = (g0 - 3 - g[i - 1]) / (g[i] - g[i - 1])
            return {"f": float(math.exp(math.log(f[i - 1]) + w * (math.log(f[i]) - math.log(f[i - 1])))), "g0": g0}
    return {"f": None, "g0": g0}                         # type: ignore[dict-item]


def delay(r: Dict[str, Any], coh_min: float) -> Optional[float]:
    """the equivalent delay (s): the phase's slope against ω over the upper third of the judged band (where a lag's own
    phase has mostly settled; what is left falling is the delay)"""
    ok = judged(r, coh_min)
    f, ph = np.asarray(r["f"])[ok], np.asarray(r["phase"])[ok]
    if len(f) < 4:
        return None
    h = f >= f[0] * (f[-1] / f[0]) ** (2 / 3)
    if h.sum() < 3:
        return None
    slope = np.polyfit(2 * math.pi * f[h], np.radians(ph[h]), 1)[0]
    return float(max(0.0, -slope))


def resonances(r: Dict[str, Any], coh_min: float, rise_db: float) -> List[Dict[str, float]]:
    """gain peaks standing `rise_db` over the low-frequency gain (a closed loop's peaking) or over the median of half a
    decade around them (a structural mode), where judged"""
    ok = judged(r, coh_min)
    f, g = np.asarray(r["f"]), np.asarray(r["gain"])
    out: List[Dict[str, float]] = []
    if ok.sum() < 4:
        return out
    g0 = float(np.median(g[ok][:3]))
    for i in range(1, len(f) - 1):
        if not ok[i] or g[i] < g[i - 1] or g[i] < g[i + 1]:
            continue
        w = (f >= f[i] / 10 ** 0.25) & (f <= f[i] * 10 ** 0.25) & ok
        rise = max(float(g[i] - np.median(g[w])), float(g[i] - g0))
        if rise >= rise_db:
            out.append({"f": float(f[i]), "rise": rise, "gain": float(g[i])})
    return out


def margins(r: Dict[str, Any], coh_min: float) -> Optional[Dict[str, Any]]:
    """the stability margins from a closed loop's response T (unity feedback: L = T / (1 - T)) - None when the low
    frequencies are not 0 dB within 2 dB (then the feedback is not unity and L cannot be had this way)"""
    ok = judged(r, coh_min)
    if ok.sum() < 4:
        return None
    f = np.asarray(r["f"])
    T = 10 ** (np.asarray(r["gain"]) / 20) * np.exp(1j * np.radians(np.asarray(r["phase"])))
    if abs(float(np.median(np.asarray(r["gain"])[ok][:3]))) > 2.0:
        return None
    L = T / (1 - T)
    mag, ph = np.abs(L), np.degrees(np.unwrap(np.angle(L)))
    pm = gm = fc = fp = None
    for i in range(1, len(f)):
        if not (ok[i] and ok[i - 1]):
            continue
        if fc is None and mag[i - 1] >= 1 > mag[i]:
            w = (0 - math.log(mag[i - 1])) / (math.log(mag[i]) - math.log(mag[i - 1]))
            fc, pm = float(f[i - 1] * (f[i] / f[i - 1]) ** w), float(180 + ph[i - 1] + w * (ph[i] - ph[i - 1]))
        k180 = [-180 - 360 * m for m in range(3)]
        for p0 in k180:
            if fp is None and (ph[i - 1] - p0) * (ph[i] - p0) <= 0 and ph[i] != ph[i - 1]:
                w = (p0 - ph[i - 1]) / (ph[i] - ph[i - 1])
                fp = float(f[i - 1] * (f[i] / f[i - 1]) ** w)
                gm = float(-20 * math.log10(mag[i - 1] * (mag[i] / mag[i - 1]) ** w))
    return {"pm": pm, "fc": fc, "gm": gm, "fp": fp}


def repeat(a: Dict[str, Any], b: Dict[str, Any], coh_min: float) -> Optional[Dict[str, float]]:
    """two sweeps of one path: the largest gain (dB) and phase (deg) difference where both are judged, on a's grid"""
    fa = np.asarray(a["f"])
    gb = np.interp(fa, b["f"], b["gain"])
    pb = np.interp(fa, b["f"], b["phase"])
    cb = np.interp(fa, b["f"], b["coh"])
    ok = judged(a, coh_min) & (cb >= coh_min) & (fa >= min(b["f"])) & (fa <= max(b["f"]))
    if ok.sum() < 3:
        return None
    return {"gain": float(np.max(np.abs(np.asarray(a["gain"])[ok] - gb[ok]))),
            "phase": float(np.max(np.abs(np.asarray(a["phase"])[ok] - pb[ok]))), "n": int(ok.sum())}


def closed_by_coherence(t: np.ndarray, x: np.ndarray, c: np.ndarray, f0: float, f1: float, coh_min: float) -> bool:
    """is the loop closed around a sweep put in below it? Its own command (c) answers the sweep (x) - coherent over
    the sweep - only when its feedback carries the sweep's effect back to it"""
    r = frf(t, x, c, f0, f1, 12)
    return bool(r and np.median(r["coh"]) >= coh_min)


def plan_vs_done(plan: Dict[str, float], done: Dict[str, float], tol: float = 0.1) -> List[str]:
    """what the plan said (f0, f1, dur) against what the recording did - the items more than `tol` off"""
    bad = []
    for k in ("f0", "f1", "dur"):
        p, d = plan.get(k), done.get(k)
        if p and d is not None and abs(d / p - 1) > tol:
            bad.append(k)
    return bad


def grid_rows(r: Dict[str, Any], coh_min: float, picks: Sequence[float] = ()) -> List[Dict[str, Any]]:
    """a few points of the response for a table: every third grid point (and the ones asked)"""
    idx = sorted(set(list(range(0, len(r["f"]), 3)) + [int(np.argmin(np.abs(np.asarray(r["f"]) - p))) for p in picks if p]))
    return [{"f": r["f"][i], "gain": r["gain"][i], "phase": r["phase"][i], "coh": r["coh"][i], "judged": r["coh"][i] >= coh_min}
            for i in idx]


def frequency_response(ta, xa, tb, yb, t0: Optional[float] = None, t1: Optional[float] = None,
                       n: int = 200) -> Dict[str, Any]:
    """ANC C5: the frequency response of B against A (input A, output B) over [t0, t1] (None: the time they share) -
    `frf` above (H1 = Pxy / Pxx, Welch) from twice the lowest resolved frequency to 0.45 of the sample rate, on a log
    grid of n points: gain (dB), phase (deg), coherence (0..1; trust the gain and phase where it is high). B is read
    on A's samples. {"status": "ok", f, gain, phase, coh, fs} or {"status": "short" | "nooverlap"}."""
    ta, xa, tb, yb = (np.asarray(v, dtype=np.float64) for v in (ta, xa, tb, yb))
    if not len(ta) or not len(tb):
        return {"status": "nooverlap"}
    lo = max(float(ta[0]), float(tb[0]), -np.inf if t0 is None else float(t0))
    hi = min(float(ta[-1]), float(tb[-1]), np.inf if t1 is None else float(t1))
    if not hi > lo:
        return {"status": "nooverlap"}
    k = (ta >= lo) & (ta <= hi)
    t, x = ta[k], xa[k]
    if len(t) < 64:
        return {"status": "short"}
    y = np.interp(t, tb, yb, left=np.nan, right=np.nan)
    r = frf(t, x, y, 0.0, np.inf, max(8, min(int(n), 1000)))
    if r is None:
        return {"status": "short"}
    return {"status": "ok", **r, "fs": float(1.0 / np.median(np.diff(t)))}
