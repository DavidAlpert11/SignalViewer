"""Where else does it look like this? (flagship 3): the places of a signal that have the shape of a marked stretch.

A shape is the stretch's samples, at most MAX_POINTS of them (block means: every sample counts), and their step. A window
of a signal is compared with it by their correlation after each one's own offset AND slope are taken out, so a place on a
climb or at another level is found too. A window smaller than 1/AMPLITUDE of the shape is not a place (noise that happens to
wiggle alike); there is NO upper limit - the same fault ten times larger is found, and its size is said. The shape is also
tried at other speeds (SPEEDS) and, by time, at another sample rate. Places do not overlap and are ranked. A window over
missing data is not judged, and how much of a recording was not looked at is part of every answer: not judged is never 0.

Plain z-normalised distance was not enough (4 of 50 planted places on a wandering signal). The number is a likeness, never
a certainty: do not turn it into a percentage."""
from bisect import bisect_right
from typing import Any, Dict, List, NamedTuple, Optional, Sequence, Tuple

import numpy as np

from svcore import units as un

MAX_POINTS = 1000                       # what a kept shape holds: enough for its match, short enough for a checks file
MIN_POINTS = 8
DEFAULT_R = 0.75                        # how alike a place must be, unless said otherwise
LOOSEST_R = 0.5                         # the loosest the screen offers: looked for once, filtered on the page
STRICTEST_R = 0.95
AMPLITUDE = 2.5                          # smaller than 1/AMPLITUDE of the shape: not it
SPEEDS = (0.85, 1.0, 1.18)              # other speeds: the shape resampled to these lengths
MAX_PLACES = 2000                        # of the list the screen holds; the count is of all
_BLOCK = 1 << 17                        # window starts judged per FFT (small: the running sums stay exact)
_GAP = 5.0                              # typical steps without a sample: a gap


class Found(NamedTuple):
    places: List[Tuple[float, float, float, float]]   # (start, end, likeness, size against the shape), the most alike first
    missed: float                                     # seconds of the recording that could not be looked at


class ShapeError(ValueError):
    """Why there is nothing to look for, or nowhere to look. `code`: short | flat | gaps | long | coarse | unit | bad."""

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
    if _only_noise(v):
        raise ShapeError("flat", "There is no shape here, only a straight line and noise. Include a little before and after it.")
    return {"v": [float(f"{x:.7g}") for x in v], "dt": float(f"{step:.9g}")}


def _only_noise(v: np.ndarray) -> bool:
    """Flat, a straight line, or one of them with noise on it: what is left after the line is no larger than the sample to
    sample noise (from the second differences, which a line does not have)."""
    rest = _level(v)
    if len(np.unique(v)) < 3 or np.abs(rest).max() <= 1e-9 * max(1.0, float(np.abs(v).max())):
        return True
    if len(v) < 30:                                     # too few samples to tell noise from a shape
        return False
    d2 = np.abs(np.diff(v, 2))
    noise = (float(np.median(d2)) / 0.6745 or float(np.mean(d2)) / 0.8) / np.sqrt(6)
    return bool(np.sqrt(np.mean(rest * rest)) < 1.4 * noise and np.abs(rest).max() < 5 * noise)


def clean(shape: Any) -> Tuple[np.ndarray, float]:
    """A kept shape (a session, a checks file) as (values, step); ShapeError when it is none."""
    try:
        v = np.asarray(shape["v"], dtype=np.float64)
        dt = float(shape["dt"])
        ok = v.ndim == 1 and MIN_POINTS <= len(v) <= 4 * MAX_POINTS and bool(np.isfinite(v).all()) and dt > 0 and np.isfinite(dt) \
            and bool(np.abs(_level(v)).max() > 0) and isinstance(shape.get("unit") or "", str) \
            and (shape.get("r") is None or 0 < float(shape["r"]) <= 1)
    except (KeyError, TypeError, ValueError, AttributeError):
        ok = False
    if not ok:
        raise ShapeError("bad", 'This is not a kept shape ({"v": [at least 8 numbers], "dt": seconds}).')
    return v, dt


def upside(shape: Dict[str, Any]) -> Dict[str, Any]:
    """The shape turned upside down - what is found of it says how often a shape like this turns up without being meant."""
    return {**shape, "v": [-x for x in shape["v"]]}


def unbeaten(real: Sequence[Tuple], other: Sequence[Tuple]) -> List[Tuple]:
    """The places of `other` that no place of `real` at least as alike lies over (real: none over another)."""
    spans = sorted(real)
    ends = [p[1] for p in spans]
    out = []
    for p in other:
        k = bisect_right(ends, p[0])
        while k < len(spans) and spans[k][0] < p[1] and spans[k][2] < p[2]:
            k += 1
        if k >= len(spans) or spans[k][0] >= p[1]:
            out.append(p)
    return out


def _scores(seg: np.ndarray, shapes: List[np.ndarray], starts: int, size: int,
            kernels: List[np.ndarray]) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For each window start of this block: the best likeness over the lengths (-1: none), which length had it, its size."""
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
    times = np.zeros(starts)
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
        ok = (e > (norm / AMPLITUDE) ** 2) & (e > 1e-11 * sww)
        if holes is not None:
            ok &= holes[m:m + k] == holes[:k]
        dot = np.fft.irfft(spectrum * kernels[j], size)[:k]
        with np.errstate(invalid="ignore", divide="ignore"):
            r = np.where(ok, np.minimum(dot / (np.sqrt(np.abs(e)) * norm), 1.0), -1.0)
        up = r > best[:k]
        best[:k][up] = r[up]
        which[:k][up] = j
        times[:k][up] = np.sqrt(e[up]) / norm
    return best, which, times


def find(t: np.ndarray, y: np.ndarray, shape: Any, r_min: float = DEFAULT_R, speeds: Sequence[float] = SPEEDS,
         unit: Optional[str] = None) -> Found:
    """Every place of (t, y) that looks like the shape, none over another. `unit`: the signal's - a shape kept in another
    unit of its kind is brought to it; a shape or a signal that names none is compared as it is."""
    v, dt = clean(shape)
    kept = str(shape.get("unit") or "")
    if kept and unit and not un.same_unit(kept, unit):
        how = un.conversion(kept, unit)
        if not how:
            raise ShapeError("unit", f"The shape was kept in {kept} and this signal is in {unit}: these do not convert into each other.")
        v = v * how[0]                                  # (an offset is taken out with each window's own level)
    t = np.asarray(t, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    own = _typical_step(t) if len(t) > 1 else 0.0
    long = (len(v) - 1) * dt
    if not own or t[-1] - t[0] < long * min(speeds):
        raise ShapeError("long", f"The recording is shorter than the shape ({long:.6g} s).")
    step = max(own, dt)
    lengths = sorted({m for m in (int(round(long * f / step)) + 1 for f in speeds) if m >= MIN_POINTS})
    if long / own + 1 < MIN_POINTS - 0.5 or not lengths:
        raise ShapeError("coarse", f"The signal is sampled every {own:.6g} s: fewer than {MIN_POINTS} samples across the "
                         f"shape ({long:.6g} s) - too coarse to look for it.")
    at = np.arange(len(v)) * dt
    shapes = [_level(np.interp(np.linspace(0, long, m), at, v)) for m in lengths]
    if not all(np.abs(s).max() > 0 for s in shapes):
        raise ShapeError("coarse", "The signal is sampled too slowly to show this shape.")
    # Each stretch between two gaps by itself: the memory goes by the samples, never by what the clock says (a first
    # sample at 0 and the next at a date; bursts an hour apart).
    cut = np.flatnonzero(np.diff(t) > max(_GAP * own, 1.5 * step)) + 1
    missed = float(sum(t[k] - t[k - 1] - own for k in cut))
    out: List[Tuple[float, float, float, float]] = []
    looked = False
    for i0, i1 in zip(np.r_[0, cut], np.r_[cut, len(t)]):
        x = _grid(t[i0:i1], y[i0:i1], step, own) if i1 - i0 > 1 else y[i0:i1]
        runs = np.flatnonzero(np.diff(np.r_[False, np.isfinite(x), False].astype(np.int8)))
        covered = sum(b - a for a, b in zip(runs[::2], runs[1::2]) if b - a >= lengths[0])
        missed += (len(x) - covered) * step
        if covered:
            looked = True
            out += _in_part(x, float(t[i0]), step, shapes, lengths, r_min)
    if not looked:
        raise ShapeError("gaps", f"No stretch of the recording without missing data is as long as the shape ({long:.6g} s).")
    out.sort(key=lambda p: -p[2])
    return Found(out, missed if missed > 1.5 * step else 0.0)


def _in_part(x: np.ndarray, t0: float, step: float, shapes: List[np.ndarray], lengths: List[int],
             r_min: float) -> List[Tuple[float, float, float, float]]:
    longest = lengths[-1]
    size = 1 << int(np.ceil(np.log2(max(min(_BLOCK, len(x) + longest), 4 * longest))))
    block = size - longest + 1
    kernels = [np.conj(np.fft.rfft(s, size)) for s in shapes]
    starts = len(x) - lengths[0] + 1
    at_i: List[np.ndarray] = []
    score: List[np.ndarray] = []
    length: List[np.ndarray] = []
    times: List[np.ndarray] = []
    for a in range(0, starts, block):
        best, which, big = _scores(x[a:a + block + longest - 1], shapes, min(block, starts - a), size, kernels)
        peak = best >= r_min                             # the local peaks: a place is where the likeness is highest
        peak[1:] &= best[1:] >= best[:-1]
        peak[:-1] &= best[:-1] >= best[1:]
        k = np.flatnonzero(peak)
        at_i.append(a + k)
        score.append(best[k])
        length.append(np.asarray(lengths, dtype=np.int64)[which[k]])
        times.append(big[k])
    i, r, m, s = np.concatenate(at_i), np.concatenate(score), np.concatenate(length), np.concatenate(times)
    taken = np.zeros(len(x) + longest, dtype=bool)
    out: List[Tuple[float, float, float, float]] = []
    for k in np.argsort(-r, kind="stable"):
        a, n = int(i[k]), int(m[k])
        if taken[a:a + n].any():
            continue
        taken[a:a + n] = True
        out.append((t0 + a * step, t0 + (a + n - 1) * step, float(r[k]), float(s[k])))
    return out


def on_samples(t: np.ndarray, places: Sequence[Tuple]) -> np.ndarray:
    """1 on the samples of each place but its last, so that the stretch ends there and two places that touch stay two
    (svcore/conditions.py stretches: from the first sample on to the first one that is not)."""
    out = np.zeros(len(t))
    for p in places:
        i0 = int(np.searchsorted(t, p[0] - 1e-9, "left"))
        i1 = int(np.searchsorted(t, p[1] + 1e-9, "right")) - 1
        out[i0:max(i1, i0 + 1)] = 1.0
    return out
