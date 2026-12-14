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


def step_info(t, y, t0: Optional[float] = None, t1: Optional[float] = None, step_at: Optional[float] = None,
              target: Optional[float] = None, band_pct: float = 2.0,
              step_source: str = "given") -> Dict[str, Any]:
    """The step-response numbers of (t, y) in [t0, t1]. Raises RequirementError with a message for the user."""
    t, y = _window(t, y, t0, t1)
    if step_at is None:
        step_at, step_source = detect_onset(t, y), "detected"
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
