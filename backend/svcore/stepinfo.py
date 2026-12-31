"""Step-response numbers of one signal, as MATLAB's `stepinfo` gives them (student review M1).

The measures themselves are `svcore/requirements.py`'s (overshoot, rise 10 -> 90 %, settle in a band) - the same
numbers the command line's `check` gives; this module only finds what they need from a plain signal:
  - the moment of the step: given, else the jump of a command signal (a `u` / `cmd` beside the response), else the
    last sample before the response leaves its starting value (said as "detected");
  - the value before the step: the median of the samples before it (one noisy first sample does not move it);
  - the final value: a target given, else the mean of the window's last 5 %.
Settling and peak times are counted from the step, as a course's hand calculation does.
"""
from typing import Any, Dict, Optional, Tuple

import numpy as np

from svcore import requirements as req
from svcore.requirements import RequirementError

INF = float("inf")


def _window(t, y, t0: Optional[float], t1: Optional[float]) -> Tuple[np.ndarray, np.ndarray]:
    t = np.asarray(t, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    ok = np.isfinite(t) & np.isfinite(y)
    if t0 is not None:
        ok &= t >= t0
    if t1 is not None:
        ok &= t <= t1
    t, y = t[ok], y[ok]
    if len(t) < 3:
        raise RequirementError("fewer than three samples in the window - widen it (cursors or zoom)")
    return t, y


def _tail_mean(t: np.ndarray, y: np.ndarray) -> float:
    span = t[-1] - t[0]
    tail = y[t >= t[-1] - 0.05 * span]
    return float(np.mean(tail if len(tail) else y[-1:]))


def command_jump(t, y, t0: Optional[float] = None, t1: Optional[float] = None) -> Optional[float]:
    """The moment a step-like signal jumps (the first sample at its new level), or None when it does not look like a
    step: its largest one-sample change must be most of its range in the window."""
    try:
        t, y = _window(t, y, t0, t1)
    except RequirementError:
        return None
    rng = float(np.max(y) - np.min(y))
    if rng <= 0:
        return None
    d = np.abs(np.diff(y))
    k = int(np.argmax(d))
    return float(t[k + 1]) if d[k] >= 0.6 * rng else None


def has_step(t, y, bins: int = 400) -> bool:
    """Does the signal make a step anywhere: a level held, then within a seventh of the time another level held, the two apart by
    most of what the signal does? (For showing the step-response tools, never for a number.) Read on means of `bins` equal
    parts, so a long recording costs one pass."""
    t, y = np.asarray(t), np.asarray(y, dtype=np.float64)
    ok = np.isfinite(y)
    if not ok.all():
        y = y[ok]
    if len(y) < 50 or np.any(np.abs(np.abs(np.diff(y)) - 360.0) < 20.0):     # (a heading that wraps)
        return False
    n = min(bins, len(y) // 5)
    m = np.add.reduceat(y, np.linspace(0, len(y), n, endpoint=False).astype(int)) / np.diff(np.r_[np.linspace(0, len(y), n, endpoint=False).astype(int), len(y)])
    lo, hi = np.percentile(m, [1, 99])
    lo, hi = min(lo, float(m[0])), max(hi, float(m[-1]))
    if not hi > lo:
        return False
    w = max(3, n // 40)                                             # the levels beside the jump
    for g in (max(1, n // 50), n // 20, n // 7):                    # the time it takes: a command's jump, a loop's response (most of it at once: a ramp is none)
        for k in range(w, n - w - g):
            a, b = m[k - w:k], m[k + g:k + g + w]
            jump = abs(float(b.mean() - a.mean()))
            q = m[k:k + max(1, g // 4) + 1]
            if jump >= 0.5 * (hi - lo) and max(np.ptp(a), np.ptp(b)) <= (0.15 if g <= n // 50 else 0.08) * jump \
                    and (g <= n // 50 or np.max(np.abs(q - a.mean())) >= 0.5 * jump):
                return True
    return False


def detect_onset(t, y, t0: Optional[float] = None, t1: Optional[float] = None) -> float:
    """The last sample before the response leaves its starting value by more than 2 % of the step (or its noise)."""
    t, y = _window(t, y, t0, t1)
    head = y[: max(3, len(y) // 50)]
    final = _tail_mean(t, y)
    step = final - float(np.median(head))
    noise = float(np.std(np.diff(head))) if len(head) > 2 else 0.0
    band = max(0.02 * abs(step), 4 * noise)
    out = np.flatnonzero(np.abs(y - float(np.median(head))) > band)
    if not len(out) or out[0] == 0:
        return float(t[0])
    return float(t[out[0] - 1])


def _two_pole(tau: np.ndarray, wn: float, z: float) -> np.ndarray:
    """The unit step response of wn^2 / (s^2 + 2 z wn s + wn^2), tau seconds after the step (0 before it). A large z is a
    first-order lag."""
    tau = np.maximum(tau, 0.0)
    if abs(z - 1.0) < 1e-4:
        z = 1.0001
    r = np.sqrt(complex(z * z - 1.0))
    s1, s2 = wn * (-z + r), wn * (-z - r)
    return 1.0 - np.real((s2 * np.exp(s1 * tau) - s1 * np.exp(s2 * tau)) / (s2 - s1))


def onset(t, y, t0: Optional[float] = None, t1: Optional[float] = None) -> float:
    """Where the response begins to move. `detect_onset` sees it only once it is 2 % of the step away, too late for peak and
    settling times of a slow start: here a second-order (or lag) start is fitted to the first rise and carried back to the
    level before. detect_onset's moment stays where no such curve goes through the samples (a jump, a ramp)."""
    from scipy.optimize import least_squares
    seen = detect_onset(t, y, t0, t1)
    t, y = _window(t, y, t0, t1)
    k = int(np.searchsorted(t, seen))
    y0 = float(np.median(y[: max(1, k + 1)]))
    step = _tail_mean(t, y) - y0
    if step == 0 or k + 1 >= len(t):
        return seen
    far = np.flatnonzero((y[k:] - y0) / step >= 0.9)
    if not len(far) or far[0] < 6:                          # it never gets there, or in a few samples: a jump
        return seen
    rise = float(t[k + far[0]] - seen)
    a, b = np.searchsorted(t, [seen - 2 * rise, seen + 2 * rise])
    at = np.unique(np.linspace(a, min(b, len(t) - 1), 2000).astype(np.int64))
    tt, yy = t[at] - seen, (y[at] - y0) / step              # in steps, from the moment seen
    head = y[: max(3, k + 1)]
    noise = float(np.std(np.diff(head))) / np.sqrt(2.0) / abs(step) if len(head) > 2 else 0.0

    def miss(p):
        return p[3] * _two_pole(tt - p[0], np.exp(p[1]), np.exp(p[2])) - yy
    low = [-3 * rise, np.log(0.05 / rise), np.log(0.02), 0.5]
    high = [rise, np.log(500.0 / rise), np.log(50.0), 1.5]
    fits = [least_squares(miss, [-0.1 * rise, np.log(2.0 / rise), np.log(z), 1.0], bounds=(low, high), x_scale=[rise, 1, 1, 0.1])
            for z in (0.5, 3.0)]
    best = min(fits, key=lambda f: f.cost)
    lead = float(best.x[0])
    if np.sqrt(np.mean(best.fun ** 2)) > max(1.3 * noise, 0.004) or not -2 * rise <= lead <= 0:
        return seen
    return max(float(t[0]), seen + lead)


def step_info(t, y, t0: Optional[float] = None, t1: Optional[float] = None, step_at: Optional[float] = None,
              target: Optional[float] = None, band_pct: float = 2.0,
              step_source: str = "given") -> Dict[str, Any]:
    """The step-response numbers of (t, y) in [t0, t1]. Raises RequirementError with a message for the user."""
    t, y = _window(t, y, t0, t1)
    if step_at is None:
        step_at, step_source = onset(t, y), "detected"
    if not t[0] <= step_at < t[-1]:
        raise RequirementError("the step's moment is outside the window - move the cursors to hold it")
    before = y[t < step_at]
    y0 = float(np.median(before)) if len(before) else float(y[0])
    after = t >= step_at
    tt, yy = t[after], y[after]
    if tt[0] > step_at:
        tt, yy = np.r_[step_at, tt], np.r_[y0, yy]
    else:
        yy = yy.copy()
        yy[0] = y0
    measured_final = _tail_mean(tt, yy)
    final = float(target) if target is not None else measured_final
    step = final - y0
    if abs(step) <= 1e-12 * max(1.0, abs(final)):
        raise RequirementError("no step: the signal ends where it starts")
    band = abs(step) * float(band_pct) / 100.0
    ov = req.overshoot(tt, yy, final, INF, y0)
    ri = req.rise(tt, yy, final, INF, y0)
    se = req.settle(tt, yy, final, band, INF)
    k = int(np.argmax((yy - final) * np.sign(step)))
    return {
        "stepAt": float(step_at), "stepSource": step_source,
        "initial": y0, "final": final, "finalSource": "target" if target is not None else "end",
        "step": float(step),
        "overshootPct": ov["value"],
        "peak": float(yy[k]), "peakTime": float(tt[k] - step_at),
        "riseTime": ri["value"],                                    # None: never reaches 90 %
        "settlingTime": se["value"],                                # None: still outside the band at the end
        "bandPct": float(band_pct),
        "ssError": abs(measured_final - float(target)) if target is not None else None,
        "end": float(t[-1]),
    }
