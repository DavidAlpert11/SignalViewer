"""TM6 (spec ★ section 7): how well a simulation predicts a test, beyond the pointwise difference (app/checks.run_compare,
svcore/compare): the lag that brings one signal onto the other, and Theil's inequality coefficient with its split into
bias, variance and covariance - the appendix's numbers (a large bias share: an offset; variance: a wrong gain or
damping; covariance: noise the model does not have). Verdicts come only from declared tolerances, never from these."""
from typing import Dict, Optional, Tuple

import numpy as np

MAX_LAG = 1.0                     # s: the largest lag searched either way


def common(ta, ya, tb, yb) -> Optional[Tuple[np.ndarray, np.ndarray, np.ndarray, float]]:
    """Both signals on one even grid over their overlap, at the finer of their steps: (t, a, b, dt); None: no overlap."""
    ta, ya, tb, yb = (np.asarray(x, dtype=np.float64) for x in (ta, ya, tb, yb))
    ka, kb = np.isfinite(ya), np.isfinite(yb)
    ta, ya, tb, yb = ta[ka], ya[ka], tb[kb], yb[kb]
    if len(ta) < 3 or len(tb) < 3:
        return None
    t0, t1 = max(ta[0], tb[0]), min(ta[-1], tb[-1])
    if t1 <= t0:
        return None
    dt = min(float(np.median(np.diff(ta))), float(np.median(np.diff(tb))))
    if not dt > 0:
        return None
    n = int(min(200000, (t1 - t0) / dt + 1))
    t = np.linspace(t0, t1, max(n, 3))
    return t, np.interp(t, ta, ya), np.interp(t, tb, yb), float(t[1] - t[0])


def lag(ta, ya, tb, yb, most: float = MAX_LAG) -> Optional[Dict[str, float]]:
    """The shift (s) that best lays b onto a - positive: b comes later - and the correlation there (on the movement:
    each side's mean taken off). None: no overlap, or a side that does not move."""
    c = common(ta, ya, tb, yb)
    if c is None:
        return None
    t, a, b, dt = c
    a, b = a - a.mean(), b - b.mean()
    na, nb = float(np.sqrt(np.dot(a, a))), float(np.sqrt(np.dot(b, b)))
    if na == 0 or nb == 0:
        return None
    k = int(min(most / dt, len(t) // 4))

    def corr(s: int) -> float:
        x, y = (a[: len(a) - s], b[s:]) if s >= 0 else (a[-s:], b[: len(b) + s])
        return float(np.dot(x, y) / (np.sqrt(np.dot(x, x)) * np.sqrt(np.dot(y, y)) or 1.0)) if len(x) >= 3 else -2.0
    rs = {s: corr(s) for s in range(-k, k + 1)}
    at = max(rs, key=lambda s: rs[s])
    frac = 0.0
    if -k < at < k:                                      # between samples: the parabola through the peak and its neighbours
        y0, y1, y2 = rs[at - 1], rs[at], rs[at + 1]
        den = y0 - 2 * y1 + y2
        frac = 0.5 * (y0 - y2) / den if den < 0 else 0.0
    return {"seconds": (at + frac) * dt, "corr": rs[at]}


def theil(ta, ya, tb, yb) -> Optional[Dict[str, float]]:
    """Theil's U (0: the same, 1: no relation) and its split UM (bias) + US (variance) + UC (covariance) = 1."""
    c = common(ta, ya, tb, yb)
    if c is None:
        return None
    _, a, b, _ = c
    mse = float(np.mean((a - b) ** 2))
    den = float(np.sqrt(np.mean(a ** 2)) + np.sqrt(np.mean(b ** 2)))
    if den == 0:
        return None
    if mse == 0:
        return {"U": 0.0, "UM": 0.0, "US": 0.0, "UC": 0.0}
    sa, sb = float(a.std()), float(b.std())
    r = float(np.corrcoef(a, b)[0, 1]) if sa > 0 and sb > 0 else 0.0
    return {"U": float(np.sqrt(mse)) / den, "UM": float((a.mean() - b.mean()) ** 2 / mse), "US": (sa - sb) ** 2 / mse,
            "UC": 2 * (1 - r) * sa * sb / mse}
