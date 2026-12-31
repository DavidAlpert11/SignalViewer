"""Where else does it look like this? (flagship 3): the places of a signal that have the shape of a marked stretch.

A shape is the stretch's samples, at most MAX_POINTS of them (block means: every sample counts), and their step. A window
of a signal is compared with it by their correlation after each one's own offset AND slope are taken out, so a place on a
climb or at another level is found too; its size must be within x AMPLITUDE of the shape's, so noise that happens to
wiggle alike is not a place. The shape is also tried at other speeds (SPEEDS) and, by time, at another sample rate.
Places do not overlap and are ranked. A window over missing data is not judged.

Plain z-normalised distance was not enough (4 of 50 planted places on a wandering signal). The number is a likeness, never
a certainty: do not turn it into a percentage."""
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

MAX_POINTS = 1000                       # what a kept shape holds: enough for its match, short enough for a checks file
MIN_POINTS = 8
DEFAULT_R = 0.75                        # how alike a place must be, unless said otherwise
LOOSEST_R = 0.5                         # the loosest the screen offers: looked for once, filtered on the page
STRICTEST_R = 0.95
AMPLITUDE = 2.5
SPEEDS = (0.85, 1.0, 1.18)              # other speeds: the shape resampled to these lengths
MAX_PLACES = 2000
_BLOCK = 1 << 17                        # window starts judged per FFT (small: the running sums stay exact)
_GAP = 5.0                              # typical steps without a sample: a gap


class ShapeError(ValueError):
    """Why there is nothing to look for, or nowhere to look. `code`: short | flat | gaps | long (the page says each)."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _typical_step(t: np.ndarray) -> float:
    d = np.diff(t)
    d = d[::max(1, len(d) // 200_000)]
    d = d[d > 0]
    return float(np.median(d)) if len(d) else 0.0


def _grid(t: np.ndarray, y: np.ndarray, step: float, own: float) -> np.ndarray:
    """The signal at t[0], t[0] + step...: as it is when its clock is even at that step, block means where the step is
    coarser than its own (`own`), else by time; NaN inside a gap."""
    n = int((t[-1] - t[0]) / step + 0.5) + 1
    if n == len(t) and abs(step - own) <= 1e-3 * own and np.abs(t - t[0] - np.arange(n) * step).max() <= 0.1 * step:
        return y
    at = t[0] + np.arange(n) * step
    if step > 1.5 * own:
        k = np.clip(((t - t[0]) / step + 0.5).astype(np.int64), 0, n - 1)
        count = np.bincount(k, minlength=n)
        with np.errstate(invalid="ignore"):
            out = np.bincount(k, weights=y, minlength=n) / count
        empty = count == 0
        out[empty] = np.interp(at[empty], t, y)
    else:
        out = np.interp(at, t, y)
    for k in np.flatnonzero(np.diff(t) > max(_GAP * own, 1.5 * step)):
        out[(at > t[k] + step / 2) & (at < t[k + 1] - step / 2)] = np.nan
    return out


def _level(v: np.ndarray) -> np.ndarray:
    """v without its own offset and slope (its least-squares line)."""
    k = np.arange(len(v)) - (len(v) - 1) / 2
    v = v - v.mean()
    return v - k * (np.dot(k, v) / np.dot(k, k))


def make(t: np.ndarray, y: np.ndarray, a: float, b: float) -> Dict[str, Any]:
    """The shape of the stretch [a, b]: {"v": [...], "dt": s}."""
    t = np.asarray(t, dtype=np.float64)
    i0, i1 = np.searchsorted(t, a, "left"), np.searchsorted(t, b, "right")
    t, y = t[i0:i1], np.asarray(y[i0:i1], dtype=np.float64)
    if len(t) < MIN_POINTS:
        raise ShapeError("short", f"The marked stretch has {len(t)} samples - mark a longer one (at least {MIN_POINTS}).")
    own = _typical_step(t)
    if not own or not np.isfinite(y).all() or np.diff(t).max() > _GAP * own:
        raise ShapeError("gaps", "The marked stretch has missing data - mark a stretch without gaps.")
    step = own if (t[-1] - t[0]) / own < MAX_POINTS else (t[-1] - t[0]) / (MAX_POINTS - 1)
    v = _grid(t, y, step, own)
    rest = _level(v)
    if len(np.unique(v)) < 3 or np.abs(rest).max() <= 1e-9 * max(1.0, float(np.abs(v).max())):
        raise ShapeError("flat", "There is no shape in the marked stretch: it is flat or a straight line.")
    return {"v": [float(f"{x:.7g}") for x in v], "dt": float(f"{step:.9g}")}


def clean(shape: Any) -> Tuple[np.ndarray, float]:
    """A kept shape (a session, a checks file) as (values, step); ShapeError when it is none."""
    try:
        v = np.asarray(shape["v"], dtype=np.float64)
        dt = float(shape["dt"])
        ok = v.ndim == 1 and MIN_POINTS <= len(v) <= 4 * MAX_POINTS and np.isfinite(v).all() and dt > 0 and np.abs(_level(v)).max() > 0
    except (KeyError, TypeError, ValueError):
        ok = False
    if not ok:
        raise ShapeError("flat", 'This is not a kept shape ({"v": [numbers], "dt": seconds}).')
    return v, dt


def _scores(seg: np.ndarray, shapes: List[np.ndarray], starts: int, size: int, kernels: List[np.ndarray]) -> Tuple[np.ndarray, np.ndarray]:
    """For each window start of this block: the best likeness over the lengths and which length had it (-1: none)."""
    bad = ~np.isfinite(seg)
    holes = None
    if bad.any():
        holes = np.concatenate(([0], np.cumsum(bad)))
        seg = np.where(bad, seg[~bad].mean() if not bad.all() else 0.0, seg)
    seg = seg - seg.mean()
    c1 = np.concatenate(([0.0], np.cumsum(seg)))
    c2 = np.concatenate(([0.0], np.cumsum(seg * seg)))
    ci = np.concatenate(([0.0], np.cumsum(seg * np.arange(len(seg)))))
    spectrum = np.fft.rfft(seg, size)
    best = np.full(starts, -1.0)
    which = np.zeros(starts, dtype=np.int8)
    for j, s in enumerate(shapes):
        m = len(s)
        k = min(starts, len(seg) - m + 1)
        if k <= 0:
            continue
        sw = c1[m:m + k] - c1[:k]
        sww = c2[m:m + k] - c2[:k]
        swk = ci[m:m + k] - ci[:k] - (np.arange(k) + (m - 1) / 2) * sw
        e = sww - sw * sw / m - swk * swk / (m * (m * m - 1.0) / 12)     # what is left of the window without its line
        norm = float(np.linalg.norm(s))
        ok = (e > (norm / AMPLITUDE) ** 2) & (e < (norm * AMPLITUDE) ** 2) & (e > 1e-11 * sww)
        if holes is not None:
            ok &= holes[m:m + k] == holes[:k]
        dot = np.fft.irfft(spectrum * kernels[j], size)[:k]
        with np.errstate(invalid="ignore", divide="ignore"):
            r = np.where(ok, dot / (np.sqrt(np.abs(e)) * norm), -1.0)
        up = r > best[:k]
        best[:k][up] = r[up]
        which[:k][up] = j
    return best, which


def find(t: np.ndarray, y: np.ndarray, shape: Any, r_min: float = DEFAULT_R,
         speeds: Sequence[float] = SPEEDS) -> List[Tuple[float, float, float]]:
    """[(start, end, likeness)] of the places of (t, y) that look like the shape, the most alike first, none over another."""
    v, dt = clean(shape)
    t = np.asarray(t, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    own = _typical_step(t) if len(t) > 1 else 0.0
    long = (len(v) - 1) * dt
    if not own or t[-1] - t[0] < long * min(speeds):
        raise ShapeError("long", f"The recording is shorter than the shape ({long:.6g} s).")
    step = max(own, dt)
    x = _grid(t, y, step, own)
    at = np.arange(len(v)) * dt
    lengths = sorted({max(MIN_POINTS, int(round(long * f / step)) + 1) for f in speeds})
    shapes = [_level(np.interp(np.linspace(0, long, m), at, v)) for m in lengths]
    if not any(np.abs(s).max() > 0 for s in shapes):
        raise ShapeError("flat", "The signal is sampled too slowly to show this shape.")
    longest = lengths[-1]
    size = 1 << int(np.ceil(np.log2(max(_BLOCK, 4 * longest))))
    block = size - longest + 1
    kernels = [np.conj(np.fft.rfft(s, size)) for s in shapes]
    at_i: List[np.ndarray] = []
    score: List[np.ndarray] = []
    length: List[np.ndarray] = []
    for a in range(0, len(x) - lengths[0] + 1, block):
        best, which = _scores(x[a:a + block + longest - 1], shapes, min(block, len(x) - lengths[0] + 1 - a), size, kernels)
        peak = best >= r_min                             # the local peaks: a place is where the likeness is highest
        peak[1:] &= best[1:] >= best[:-1]
        peak[:-1] &= best[:-1] >= best[1:]
        k = np.flatnonzero(peak)
        at_i.append(a + k)
        score.append(best[k])
        length.append(np.asarray(lengths, dtype=np.int64)[which[k]])
    if not at_i:
        return []
    i, r, m = np.concatenate(at_i), np.concatenate(score), np.concatenate(length)
    taken = np.zeros(len(x) + longest, dtype=bool)
    out: List[Tuple[float, float, float]] = []
    for k in np.argsort(-r, kind="stable"):
        a, n = int(i[k]), int(m[k])
        if taken[a:a + n].any():
            continue
        taken[a:a + n] = True
        out.append((float(t[0] + a * step), float(t[0] + (a + n - 1) * step), float(r[k])))
        if len(out) >= MAX_PLACES:
            break
    return out


def on_samples(t: np.ndarray, places: Sequence[Tuple[float, float, float]]) -> np.ndarray:
    """1 on the samples of each place but its last, so that the stretch ends there and two places that touch stay two
    (svcore/conditions.py stretches: from the first sample on to the first one that is not)."""
    out = np.zeros(len(t))
    for a, b, _r in places:
        i0 = int(np.searchsorted(t, a - 1e-9, "left"))
        i1 = int(np.searchsorted(t, b + 1e-9, "right")) - 1
        out[i0:max(i1, i0 + 1)] = 1.0
    return out
