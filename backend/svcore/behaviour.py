"""WCH-1: did a signal's BEHAVIOUR change in a window - not only its level (svcore/firstchange.py asks that).

  goes_on    a regular motion (a swing, a cycle) carried on past the window's start by what followed the same motion before:
             a signal that only goes on swinging has not changed, however far it is from where it was - and one that left a
             motion it had repeated (at least twice, alike) has, though its level says nothing
  slope      it was climbing (or falling) steadily and its course bent: faster, slower, turned, or stepped off the line
  scatter    it shakes more, or less, than it ever did before
  frozen     it stopped moving: the very same value, sample after sample, as it never held before

Each is judged against the signal's own past in this recording, from its start to the window's: what it did before is no
change. Bounded: at most PAST windows back. Times are the signal's own; nothing here knows what caused what."""
from typing import Dict, List, Optional, Tuple

import numpy as np

PAST = 20               # windows before the baseline that are looked at
LONGER = (1, 3, 8)      # times the baseline: how much of the course is looked for in the past
POINTS = 400            # samples of the course that is looked for in the past
LIKE = 0.03             # a motion goes on when it is within k x this share of its own range of what was foretold ...
OFF = 0.02              # ... but for this share of the samples
MOVES = 6.0             # a climb is one when it covers this many times its noise
SWINGS = 3.0            # ... and a course is a motion when its spread is this many times its fast noise
BLOCKS = 10             # the window's scatter is read in about this many blocks
SHAKE = 1.5             # scatter: at least so many times the usual ...
SHAKE_Z = 5.0           # ... by this many of a block's own standard errors, in two blocks in a row
SHAKE_PAST = 1.25       # ... and this many times the largest before
HELD = 3.0              # frozen: this many times the longest stand before, and at least HELD_LEAST samples
HELD_LEAST = 8


def fast_noise(y: np.ndarray) -> float:
    """The noise from one sample to the next (the course taken out by the second difference)."""
    d = np.diff(y, 2)
    d = d[np.isfinite(d)]
    return float(np.median(np.abs(d)) * 1.4826 / np.sqrt(6.0)) if len(d) else 0.0


def goes_on(t: np.ndarray, y: np.ndarray, base: Tuple[float, float], b: float, k: float) -> Optional[Dict]:
    """`_carried_on` by the baseline's own course, and where that says nothing - a slow swing under noise is hardly seen in two seconds of it -
    by a longer one that ends where it ends."""
    for longer in LONGER:
        lo = base[1] - longer * (base[1] - base[0])
        if longer > 1:                                               # (a drift seen for longer is no swing: a small dip in it would be lost in how far it went)
            i0, i1 = np.searchsorted(t, lo), np.searchsorted(t, base[1])
            if i1 - i0 < 20 or np.std(y[i0:i1] - np.polyval(np.polyfit(t[i0:i1] - lo, y[i0:i1], 1), t[i0:i1] - lo)) < SWINGS * fast_noise(y[i0:i1]):
                continue
        got = _carried_on(t, y, (lo, base[1]), b, k)
        if got:
            return got
    return None


def _carried_on(t: np.ndarray, y: np.ndarray, base: Tuple[float, float], b: float, k: float) -> Optional[Dict]:
    """{goes: True} when the window (base[1], b] is what the same course led to before: the baseline's course is looked for in the past
    (any shift by at least the whole window, a constant offset allowed), and what followed it there is laid on the window.
    {goes: False, t, up, z, stay} when it is not, though two places of the past or more foretold the same. None: no such motion."""
    lo, hi = base
    dt = float(np.median(np.diff(t))) if len(t) > 2 else 0.0
    if not dt > 0 or not hi > lo:
        return None
    m = max(1, int(np.ceil((hi - lo) / dt / POINTS)))
    step = m * dt
    start = max(float(t[0]), lo - PAST * (b - lo))
    n, ahead = int((hi - lo) / step), int(np.ceil((b - hi) / step))
    if n < 12:
        return None
    # the course on one even grid that ends at the baseline's end (averaged over `m` samples: less noise)
    back = int((hi - start) / step)
    if back < 2 * n + 1 or ahead < 1:
        return None
    g = hi - step * np.arange(back, -ahead - 1, -1)
    c = np.r_[0.0, np.cumsum(y)]
    i = np.searchsorted(t, g)
    i0, i1 = np.clip(i - m // 2, 0, len(y) - 1), np.clip(i - m // 2 + m, 1, len(y))
    v = (c[i1] - c[i0]) / np.maximum(i1 - i0, 1)
    now, after = v[back - n:back + 1], v[back + 1:]
    noise = fast_noise(v[:back + 1])
    if np.std(now) < SWINGS * noise or np.ptp(now) <= 0:
        return None
    # the misfit at every place of the past whose sequel is past too (it ends before the window begins)
    last = back - ahead - n
    if last < 1:
        return None
    w = np.lib.stride_tricks.sliding_window_view(v[:last + n], n + 1)
    z = now - now.mean()
    miss = np.sqrt(np.mean((w - w.mean(axis=1, keepdims=True) - z) ** 2, axis=1))
    whole = float(np.ptp(v[:back + 1]))
    told: List[Tuple[np.ndarray, float]] = []
    for j in _best(miss, n):
        if miss[j] > max(2.0 * noise, LIKE * np.ptp(now)) * 1.5:
            break
        # between the grid's points: the past course moved by a fraction of a step
        foretold = None
        for f in np.linspace(-1, 1, 9):
            x = np.interp(np.arange(j, j + n + 1 + ahead) + f, np.arange(back + 1), v[:back + 1])
            e = x[:n + 1] - now
            r = float(np.std(e))
            if foretold is None or r < foretold[0]:
                foretold = (r, x[n + 1:] - e.mean())
        assert foretold is not None
        tol = k * max(np.sqrt(2.0) * noise, foretold[0], LIKE * whole)
        if np.mean(np.abs(after[:len(foretold[1])] - foretold[1][:len(after)]) > tol) <= OFF:
            return {"goes": True}
        told.append((foretold[1], tol))
    n_ = min([len(after)] + [len(x) for x, _ in told])
    if len(told) < 2 or n_ < 5 or any(np.mean(np.abs(x[:n_] - told[0][0][:n_]) > 0.5 * told[0][1]) > OFF for x, _ in told[1:]):
        return None                                                  # it never did the same twice: nothing was foretold
    d = (after[:n_] - told[0][0][:n_]) / told[0][1]
    over = np.abs(d) > 1
    hits = np.flatnonzero(over[:-2] & over[1:-1] & over[2:])
    if not len(hits):
        return None
    j = int(hits[0])
    return {"goes": False, "t": float(g[back + 1 + j]), "up": bool(d[j] > 0), "z": float(k * np.max(np.abs(d))), "stay": float(over[j:].mean())}


def _best(miss: np.ndarray, apart: int, most: int = 3) -> List[int]:
    """The places of the least misfit, no two of them one place."""
    out: List[int] = []
    for j in np.argsort(miss):
        if all(abs(int(j) - o) > apart // 4 for o in out):
            out.append(int(j))
            if len(out) == most:
                break
    return out


def _line(t: np.ndarray, y: np.ndarray) -> Tuple[float, float, float, float]:
    """(middle time, value there, slope, robust noise about it)."""
    tm = float(t.mean())
    s, c = np.polyfit(t - tm, y, 1)
    r = y - (c + s * (t - tm))
    return tm, float(c), float(s), float(np.median(np.abs(r - np.median(r))) * 1.4826) or float(np.std(r))


def slope(t: np.ndarray, y: np.ndarray, base: Tuple[float, float], b: float, k: float) -> Optional[Dict]:
    """A steady climb in the baseline whose course bent in the window: {t, tUncertainty, up, z, before, after, stay, step}."""
    i0, i1, i2 = (
        np.searchsorted(t, base[0]), np.searchsorted(t, base[1]), np.searchsorted(t, b, "right"))
    tb, yb, ts, ys = t[i0:i1], y[i0:i1], t[i1:i2], y[i1:i2]
    if len(tb) < 20 or len(ts) < 8 or not np.ptp(tb) > 0:
        return None
    tm, c, s, noise = _line(tb, yb)
    sxx = float(np.sum((tb - tm) ** 2))
    climbs = abs(s) * float(np.ptp(tb))
    q = yb - np.polyval(np.polyfit(tb - tm, yb, 2), tb - tm)
    curved = (float(np.median(np.abs(q - np.median(q))) * 1.4826) or float(np.std(q))) < 0.5 * noise
    noise = max(noise, 1e-9 * max(1e-300, float(np.max(np.abs(yb)))))
    if climbs < MOVES * noise or curved:
        return None
    off = ys - (c + s * (ts - tm))
    z = off / (noise * np.sqrt(1 + 1 / len(tb) + (ts - tm) ** 2 / sxx))
    over = np.abs(z) > k
    tail = max(5, len(z) // 5)
    if over[-tail:].mean() < 0.8:                                   # it came back to its line: a blip, the level's to say
        return None
    # the start of the stretch that stays off
    calm = np.flatnonzero(~over)
    need = max(3, len(z) // 100)
    run = np.convolve(over.astype(int), np.ones(need, dtype=int), "valid")
    hits = np.flatnonzero(run >= need)
    if not len(hits):
        return None
    j = int(hits[0])
    # the same question asked of the past: a course that has bent like this before has not changed its behaviour
    far = float(np.median(np.abs(off[-tail:])))
    if _bent_before(t, y, base, b, far):
        return None
    after = _line(ts[j:], ys[j:])
    # where the two lines meet - no later than where it was seen, no earlier than the last sample that was well on the line
    seen = float(ts[j])
    before_ = calm[calm < j]
    early = float(ts[before_[-1]]) if len(before_) else float(ts[0])
    meets = seen
    if abs(after[2] - s) > 0:
        x = (after[1] - after[2] * after[0] - c + s * tm) / (s - after[2])
        room = max(3 * (seen - early), 0.1 * (b - base[1]))
        meets = float(np.clip(x, max(float(ts[0]), seen - room), seen))
    jump = float(np.median(off[j:j + 5]))
    bend = abs(after[2] - s) * float(ts[-1] - ts[j])
    return {"t": meets, "tUncertainty": seen - meets, "up": bool(np.median(off[-tail:]) > 0), "z": float(np.max(np.abs(z))),
            "before": s, "after": after[2], "stay": float(over[j:].mean()), "step": bool(abs(jump) > 2 * bend)}


def _bent_before(t: np.ndarray, y: np.ndarray, base: Tuple[float, float], b: float, far: float) -> bool:
    """Whether the line of an earlier baseline was left by half as much, in the window after it."""
    move = max((b - base[1]) / 2, 1e-9)
    for n in range(1, 2 * PAST + 1):
        d = n * move
        if base[0] - d < t[0]:
            return False
        if b - d > base[1]:                                         # (the window itself is not its own past)
            continue
        i0, i1, i2 = np.searchsorted(t, [base[0] - d, base[1] - d, b - d])
        if i1 - i0 < 8 or i2 - i1 < 4:
            continue
        tm, c, s, _ = _line(t[i0:i1], y[i0:i1])
        off = np.abs(y[i1:i2] - (c + s * (t[i1:i2] - tm)))
        if float(np.median(off[-max(5, len(off) // 5):])) > 0.5 * far:
            return True
    return False


def _blocks(t: np.ndarray, y: np.ndarray, n: int, edge: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The scatter about its own bend (a parabola: a swing is no scatter) in each block of `n` samples, blocks counted both ways from the sample `edge`: (first
    sample of each, scatter, what is left of the bend at every sample)."""
    first = np.arange(edge % n, len(y) - n + 1, n)
    x = np.arange(n) - (n - 1) / 2.0
    w = y[first[:, None] + np.arange(n)]
    s = (w * x).sum(axis=1) / float((x * x).sum())
    q = x * x - (x * x).mean()
    c = (w * q).sum(axis=1) / float((q * q).sum())
    r = w - w.mean(axis=1, keepdims=True) - s[:, None] * x - c[:, None] * q
    return first, np.sqrt((r * r).sum(axis=1) / (n - 3)), r


def scatter(t: np.ndarray, y: np.ndarray, base: Tuple[float, float], b: float) -> Optional[Dict]:
    """It shakes more (or less) than ever before: {t, tUncertainty, up, ratio, z, stay}."""
    lo = np.searchsorted(t, max(float(t[0]), base[0] - PAST * (b - base[1])))
    t, y = t[lo:np.searchsorted(t, b, "right")], y[lo:np.searchsorted(t, b, "right")]
    e = int(np.searchsorted(t, base[1]))
    n = int(np.clip((len(t) - e) // BLOCKS, 8, 2000))
    if len(t) - e < 3 * n or e < 3 * n:
        return None
    first, s, r = _blocks(t, y, n, e)
    was, now = s[first < e], s[first >= e]
    usual, most, least = float(np.median(was)), float(was.max()), float(was.min())
    step = float(np.min(np.abs(np.diff(np.unique(y[:4096]))))) if len(np.unique(y[:4096])) > 1 else 0.0
    sure = np.exp(SHAKE_Z / np.sqrt(2.0 * n))
    k0 = int(np.flatnonzero(first >= e)[0])
    more = now > max(usual * max(SHAKE, sure), most * SHAKE_PAST, step)
    two = np.flatnonzero(more[:-1] & more[1:])
    less = now < min(usual / max(SHAKE, sure), least / SHAKE_PAST)                  # (never less than none)
    up = True
    if len(two):
        j = int(two[0])
        size = float(np.median(now[j:][more[j:]]))
        stay = float(more[j:].mean())
    else:
        if not less[-1]:
            return None
        j = len(now) - int(np.argmin(less[::-1])) if not less.all() else 0        # less from here to the end
        if len(now) - j < 3:
            return None
        up, size, stay = False, float(np.median(now[j:])), 1.0
    # the moment: where the squares of what is left change, in the block before, this one and the next
    a0 = k0 + j - 1
    seg = r[a0:a0 + 3].ravel()
    at = _variance_change(seg)
    return {"t": float(t[first[a0] + at]), "tUncertainty": float(t[min(first[a0] + at + max(2, n // 8), len(t) - 1)] - t[first[a0] + at]), "up": up,
            "ratio": size / usual if usual > 0 else np.inf, "z": float(abs(np.log(max(size, 1e-300) / max(usual, 1e-300))) * np.sqrt(2.0 * n)), "stay": stay}


def _variance_change(r: np.ndarray) -> int:
    """The sample after which the scatter is another: the likeliest split of `r` into two scatters."""
    c = np.cumsum(r * r)
    n = np.arange(1, len(r))
    a, b = c[:-1] / n, (c[-1] - c[:-1]) / (len(r) - n)
    tiny = 1e-12 * max(c[-1] / len(r), 1e-300)
    cost = n * np.log(a + tiny) + (len(r) - n) * np.log(b + tiny)
    cost[:2] = cost[-2:] = np.inf
    return int(np.argmin(cost)) + 1


def frozen(t: np.ndarray, y: np.ndarray, base: Tuple[float, float], b: float) -> Optional[Dict]:
    """It stopped moving in the window: {t, value, seconds, n, before (the longest stand before, samples), stay}."""
    end = int(np.searchsorted(t, b, "right"))
    e = int(np.searchsorted(t, base[1]))
    if e < HELD_LEAST or end - e < HELD_LEAST:
        return None
    cut = np.r_[0, np.flatnonzero(np.diff(y[:end]) != 0) + 1, end]
    n = np.diff(cut)
    past = n[cut[:-1] < e]
    if not len(past) or not np.ptp(y[np.searchsorted(t, base[0]):e]) > 0:                # it stood still already
        return None
    most = int(past.max())
    for i in np.flatnonzero(cut[:-1] >= e):
        if n[i] >= max(HELD_LEAST, HELD * most):
            j = int(cut[i])
            return {"t": float(t[j]), "value": float(y[j]), "seconds": float(t[cut[i + 1] - 1] - t[j]), "n": int(n[i]), "before": most,
                    "stay": float(n[i] / (end - j))}
    return None
