"""Three faults of what is commanded, each told by its shape alone - no limit from outside:

`stopped`  it stands still while its command moves on (a jammed servo, a shaft, an engine that gives nothing)
`slowed`   from some moment it moves no faster than a rate it easily passed before
`by_rule`  what follows a command that is not its own pair (thrust and throttle): the rule between the two, learnt where it
           moves - so `stopped` can be asked of it too

Pure: series in, dicts out. Measured in tests/test_stopped.py (noise, walks, waves, steps, integers, healthy loops)."""
from typing import Any, Dict, List, Optional, Sequence

import numpy as np


def _noise(y: np.ndarray) -> float:
    """A signal's sample-to-sample noise (one sigma): what its second differences hold - 0 for a computed one."""
    d = np.diff(y, 2)
    return float(1.4826 * np.median(np.abs(d)) / np.sqrt(6.0)) if len(d) else 0.0


def _span(y: np.ndarray) -> float:
    lo, hi = np.percentile(y, [0.5, 99.5])
    return float(hi - lo)


def _span_of_all(Y: Sequence[np.ndarray]) -> float:
    """`_span` of all the signals' samples as one, exactly - and one signal's copy at a time."""
    total = sum(len(y) for y in Y)
    at = 0.005 * (total - 1)
    k = int(at)
    ends = []
    for way in (1, -1):
        low = np.concatenate([way * np.partition(way * np.asarray(y, dtype=float), min(len(y) - 1, k + 1))[:k + 2] for y in Y]) * way
        low = np.partition(low, k + 1)
        ends.append(way * float(low[k] + (low[k + 1] - low[k]) * (at - k)))
    return ends[1] - ends[0]


def stopped(t: np.ndarray, c: np.ndarray, y: np.ndarray, usual: float = 0.0) -> Optional[Dict[str, Any]]:
    """The longest stretch in which `y` stood still although its command had gone elsewhere: {t0, t1, v (where it stands), err
    (how far its command went from it), end (to the end of the recording)}. Still: within its own noise and a hundredth of its
    span. Elsewhere: a tenth of the span away, and over what it usually is behind (`usual`), for as long as it takes it to
    answer. Not: held at the end of its range by a command that asks for more (a limit), a loop at rest."""
    ok = np.isfinite(t) & np.isfinite(c) & np.isfinite(y)
    t, c, y = t[ok], c[ok], y[ok]
    n = len(t)
    if n < 100 or not t[-1] > t[0]:
        return None
    sy, sc = _span(y), _span(c)
    if not sy > 0 or not sc > 0:
        return None
    sig = _noise(y)
    tol = max(5.0 * sig, 0.003 * sy, 4.0 * float(np.median(np.abs(np.diff(np.unique(y))))) if len(np.unique(y)) < 50 else 0.0)
    if tol > 0.1 * sy:
        return None                                      # its own noise is as large as its movement: nothing can be said
    away = np.abs(c - y) > max(0.1 * max(sc, sy), 3.0 * usual)
    if not away.any():
        return None
    k_ = max(1, n // 60000)                              # a long recording: the largest and smallest of every few samples
    cut = np.arange(0, n, k_)
    hi_, lo_ = np.maximum.reduceat(y, cut).tolist(), np.minimum.reduceat(y, cut).tolist()
    runs: List[List[int]] = []                           # where it stayed within the tolerance of one place
    a, top, bot = 0, hi_[0], lo_[0]
    for k in range(1, len(cut)):
        t2, b2 = hi_[k] if hi_[k] > top else top, lo_[k] if lo_[k] < bot else bot
        if t2 - b2 > 2 * tol:
            runs.append([a, k])
            a, top, bot = k, hi_[k], lo_[k]
        else:
            top, bot = t2, b2
    runs.append([a, len(cut)])
    dt = float(np.median(np.diff(t)))
    least = max(0.4, 10 * dt)
    gone = np.r_[0, np.cumsum(away)]
    lo, hi = float(np.percentile(y, 0.5)), float(np.percentile(y, 99.5))
    rows: List[Dict[str, Any]] = []
    for a, b in runs:
        i, j = int(cut[a]), int(cut[b]) if b < len(cut) else n
        if t[j - 1] - t[i] < least or gone[j] - gone[i] < 3:
            continue
        v = float(np.median(y[i:j]))
        while i > 0 and abs(y[i - 1] - v) <= tol:
            i -= 1
        while j < n and abs(y[j] - v) <= tol:
            j += 1
        off = away[i:j]
        out = (c[i:j] - v)[off]
        if (v >= hi - 2 * tol and np.all(out > 0)) or (v <= lo + 2 * tol and np.all(out < 0)):
            continue                                     # asked for more than it has
        long = float(off.sum()) / (j - i) * float(t[j - 1] - t[i])                 # how long of it the command was elsewhere
        first = i + int(np.argmax(off))
        rows.append({"i": i, "j": j, "v": v, "long": long, "share": float(off.mean()), "from": first, "err": float(np.max(np.abs(out)))})
    if not rows:
        return None
    answer = _answers(t, c, y, sc)
    rows = [r for r in rows if r["err"] > 0.2 * sc and r["long"] >= max(least, 4.0 * answer) and r["share"] >= 0.25]
    if not rows:
        return None
    r = max(rows, key=lambda q: q["long"])
    # what stands still that way again and again is how it works (a brake, a dead band)
    if sum(q["long"] >= 0.5 * r["long"] for q in rows) > 3:
        return None
    # it stood before its command moved: that is rest, not a stop. From when its command left it
    t0 = float(t[r["from"]]) if t[r["from"]] - t[r["i"]] > 0.5 * r["long"] else float(t[r["i"]])
    end = r["j"] >= n - 1
    return {"t0": t0, "t1": float(t[-1] if end else t[r["j"]]), "v": r["v"], "err": r["err"], "end": end, "away": r["long"],
            "nothing": bool(abs(r["v"]) <= 0.01 * max(sy, float(np.percentile(np.abs(y), 99))))}


def _answers(t: np.ndarray, c: np.ndarray, y: np.ndarray, sc: float) -> float:
    """How long it usually takes before it has begun to move after its command jumped (s): 0 when it never jumps."""
    dt = float(np.median(np.diff(t)))
    k = max(1, int(round(0.05 / dt)))
    jump = np.abs(c[k:] - c[:-k])
    at = np.flatnonzero(jump > 0.2 * sc)
    if not len(at):
        return 0.0
    first = at[np.r_[True, np.diff(at) > max(5, int(round(0.5 / dt)))]]
    took = []
    for i in first[:50].tolist():
        w = slice(i, min(len(t), i + int(round(10.0 / dt))))
        e = np.abs(y[w] - y[i])
        hit = np.flatnonzero(e > 0.05 * sc)
        if len(hit):
            took.append(float(t[w][hit[0]] - t[i]))
    return float(np.median(took)) if took else 0.0


def slowed(t: np.ndarray, c: np.ndarray, y: np.ndarray) -> Optional[Dict[str, float]]:
    """From some moment to the end `y` moves at one rate at most while its command runs ahead of it, and it passed that rate by three times before: {t0, t1, rate, before}."""
    ok = np.isfinite(t) & np.isfinite(c) & np.isfinite(y)
    t, c, y = t[ok], c[ok], y[ok]
    if len(t) < 400 or not t[-1] > t[0]:
        return None
    dt = np.diff(t)
    if not np.median(dt) > 0:
        return None
    v = np.abs(np.diff(y)) / np.where(dt > 0, dt, np.nan)
    v = np.nan_to_num(v)
    noise = _noise(y) * np.sqrt(2.0) / float(np.median(dt))
    parts = np.array_split(np.arange(len(v)), 40)
    top = np.array([np.sort(v[p])[-3:].min() for p in parts])
    behind = np.abs(c[1:] - y[1:]) > 0.02 * _span(c)
    # flat on top: many samples at the part's largest rate - a moving thing meets it for an instant only
    flat = np.array([float(np.sum((v[p] >= 0.93 * m) & behind[p])) if m > 0 else 0.0 for p, m in zip(parts, top)])
    best = None
    for i in range(1, len(parts) - 3):
        cap = float(np.max(top[i:]))
        if not cap > 5 * noise or flat[i:].sum() < 10 or np.max(top[:i]) < 3.0 * cap:
            continue
        w = slice(int(parts[i][0]), None)
        level = np.sum((v[w] >= 0.93 * cap) & (v[w] <= 1.02 * cap) & behind[w])
        near = np.sum((v[w] >= 0.7 * cap) & (v[w] < 0.93 * cap))
        if level >= 10 and level >= 2.0 * near and np.max(np.abs(c - y)[w]) > 0.1 * _span(c):
            best = (i, cap)
            break
    if best is None:
        return None
    i, cap = best
    held = (v >= 0.93 * cap) & (v <= 1.02 * cap) & behind & (np.arange(len(v)) >= parts[i][0])
    run = np.flatnonzero(np.convolve(held.astype(int), np.ones(3, int), "valid") == 3)
    t0 = float(t[run[0]]) if len(run) else float(t[parts[i][0]])               # the first time it was held back by it
    after = float(np.max(v[t[1:] > t0]))                 # what is said is the largest of the samples (the third was to find it); one glitch is no speed it moves at
    return {"t0": t0, "t1": float(t[-1]), "rate": after if after <= 1.15 * cap else cap, "before": float(np.max(v[t[1:] <= t0]))}


def by_rule(t: np.ndarray, c: np.ndarray, y: np.ndarray) -> Optional[np.ndarray]:
    """What `y` should be by its command: a line learnt where `y` moves, held in both halves of those samples; None: no rule
    (nothing is asked of two signals that merely share a recording)."""
    ok = np.isfinite(c) & np.isfinite(y)
    moves = ok & (np.abs(np.gradient(np.where(ok, y, 0.0))) > 1e-9 * max(1.0, float(np.nanmax(np.abs(y)))))
    if moves.sum() < 100:
        return None
    x, z = c[moves], y[moves]
    if not np.std(x) > 0 or not np.std(z) > 0:
        return None
    half = len(x) // 2
    fits = [np.polyfit(x[w], z[w], 1) if np.std(x[w]) > 0 else (0.0, 0.0) for w in (slice(0, half), slice(half, None), slice(None))]
    if abs(np.corrcoef(x, z)[0, 1]) < 0.85 or fits[2][0] == 0 or any(not 0.6 < f[0] / fits[2][0] < 1.6 for f in fits[:2]):
        return None
    return np.where(ok, fits[2][0] * c + fits[2][1], np.nan)


def _together(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.corrcoef(a, b)[0, 1]) if len(a) > 20 and np.std(a) > 0 and np.std(b) > 0 else 0.0


def odd_one(t: np.ndarray, Y: Sequence[np.ndarray]) -> Optional[Dict[str, Any]]:
    """Of four or more of a kind that move together (the motors of a multirotor, the cells of a pack, the cylinders of an
    engine) the ONE that left the others and stayed away: {k, t0, t1, v (its level there), others (theirs), times}. Read over
    2 s or a fiftieth of the recording: what differs between them for a moment is how they steer. Two that left are none -
    fins and ailerons work in pairs."""
    ok = np.ones(len(t), dtype=bool)
    for y in Y:
        ok &= np.isfinite(y)
    if not ok.all() and ok.sum() >= 200:                 # all of them end (a recording whose numbers stop), or a row is blank
        t, Y, ok = t[ok], [y[ok] for y in Y], ok[ok]
    m, n = len(Y), len(t)
    if m < 4 or n < 200 or not ok.all() or not t[-1] > t[0]:
        return None
    dt = float(np.median(np.diff(t)))
    k = max(1, int(round(max(2.0, 0.02 * (t[-1] - t[0])) / dt)))
    # the means are read at places a two-hundredth of their width apart (every sample is in them); a long recording is not
    # held many times over, and one signal's running sum at a time
    i = np.arange(0, n, max(1, k // 200))
    lo, hi = np.maximum(i - k // 2, 0), np.minimum(i + k // 2 + 1, n)
    S = np.empty((m, len(i)))
    for q, y in enumerate(Y):
        c = np.zeros(n + 1)
        np.cumsum(y, out=c[1:])
        S[q] = (c[hi] - c[lo]) / (hi - lo)
    span = _span_of_all(Y)                                # (of all of them together: how far apart they stand is the scale of one that left)
    t, n = t[i], len(i)
    each = []
    for q in range(m):
        o = np.median(np.delete(S, q, 0), axis=0)
        d = S[q] - o
        far = np.abs(d - np.median(d[: n // 5]))
        each.append((o, far, float(np.percentile([np.max(p) for p in np.array_split(far, 20)], 30))))
    usual = max(float(np.median([u for _o, _f, u in each])), 1e-9 * max(1.0, span))       # what is usual between them: one that left does not set it
    found, alike = [], 0
    for q, (o, far, _u) in enumerate(each):
        over = far > max(5.0 * usual, 0.08 * span)
        near = ~over
        half = np.cumsum(near) <= near.sum() / 2
        alike += bool(near.sum() >= 100 and all(_together(S[q][near & h], o[near & h]) >= 0.6 for h in (half, ~half)))      # (two slow walks are alike for a while, not twice)
        e = np.flatnonzero(np.diff(np.r_[0, over.astype(int), 0]))
        runs = list(zip(e[::2].tolist(), e[1::2].tolist()))
        if not runs:
            continue
        a, b = max(runs, key=lambda x: x[1] - x[0])
        if t[b - 1] - t[a] > 0.15 * (t[-1] - t[0]) or t[b - 1] - t[a] > max(3.0, 0.05 * (t[-1] - t[0])) and far[a:b].max() > 20.0 * usual:      # (far beyond: it had no time to stay)
            found.append({"k": q, "t0": float(t[a]), "t1": float(t[b - 1]), "v": float(np.median(S[q][a:b])), "others": float(np.median(o[a:b])), "times": float(far[a:b].max() / usual)})
    if alike < m - 1:
        return None                                      # they do not move together: channels that share a name
    return found[0] if len(found) == 1 and found[0]["times"] >= 10 else None


def held(t: np.ndarray, c: np.ndarray, aim: np.ndarray) -> Optional[Dict[str, Any]]:
    """A command that is worked out anew at every sample from an aim (a course to a waypoint) and from one moment holds one exact
    value while the aim goes on moving: {t0, t1, v, usual (the longest it ever held before or after, s), moved (the aim's)}. `aim`: the
    bearing to the point, in the command's unit, unwrapped. A command of a few levels - a course set by leg, an autopilot that
    writes only what changed - holds all the time: it has other holds as long, and is none."""
    ok = np.isfinite(t) & np.isfinite(c) & np.isfinite(aim)
    t, c, aim = t[ok], c[ok], aim[ok]
    if len(t) < 200 or not t[-1] > t[0]:
        return None
    d = np.diff(np.r_[False, np.diff(c) == 0, False].astype(np.int8))
    a, b = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    if not len(a):
        return None
    long = t[b] - t[a]
    k = int(np.argmax(long))
    rest = float(np.max(np.delete(long, k))) if len(long) > 1 else 0.0
    dt = float(np.median(np.diff(t)))
    i, j = int(a[k]), int(b[k])
    if long[k] < max(3.0, 0.02 * (t[-1] - t[0]), 25 * dt) or long[k] < 5.0 * rest or np.mean(np.diff(c) != 0) < 0.4:
        return None
    moved = float(np.ptp(aim[i:j + 1]))
    if moved < 0.5 or c[i] in (float(c.min()), float(c.max())) and long[k] < 0.05 * (t[-1] - t[0]):      # (deg) nothing it had to follow
        return None
    return {"t0": float(t[i]), "t1": float(t[j]), "v": float(c[i]), "usual": max(rest, dt), "moved": moved}


def _flat(t: np.ndarray, c: np.ndarray, side: float) -> Optional[float]:
    """From when a command stood flat at the farthest it went to that `side` (its limit, whatever set it); None: it only touched it."""
    top = float(np.max(c * side))
    at = np.flatnonzero(c * side >= top - 1e-6 * max(1.0, abs(top)))
    run = np.split(at, np.flatnonzero(np.diff(at) > 1) + 1)[0]
    return float(t[run[0]]) if len(run) >= 10 and t[run[-1]] - t[run[0]] >= 0.1 * (t[-1] - t[0]) else None


def against(t: np.ndarray, c: np.ndarray, y: np.ndarray) -> Optional[Dict[str, Any]]:
    """From one moment `y` went the other way than its command, far, and not for as long only as it takes it to answer: {t0, t1, y0, far (the
    farthest it went from where it was then), v (where that is), at, err (the farthest from its command), c (how far that went the other way), held (from when it stood flat there: a limit), span}. The longest of them; None where it does so again and again (that is how it
    answers: a height that first dips)."""
    ok = np.isfinite(t) & np.isfinite(c) & np.isfinite(y)
    t, c, y = t[ok], c[ok], y[ok]
    if len(t) < 100 or not t[-1] > t[0]:
        return None
    sc, dt = _span(c), float(np.median(np.diff(t)))
    if not sc > 0 or not dt > 0:
        return None
    e = y - c
    least = max(0.3, 10 * dt, 4.0 * _answers(t, c, y, sc))
    near = np.flatnonzero(np.abs(e) <= max(0.05 * sc, 3.0 * _noise(y)))
    away = np.abs(e) > 0.25 * sc
    edge = np.flatnonzero(np.diff(np.r_[0, away.astype(np.int8), 0]))
    rows: List[Dict[str, Any]] = []
    for i, j in zip(edge[::2].tolist(), edge[1::2].tolist()):
        k = int(np.searchsorted(near, i)) - 1
        if k < 0 or t[j - 1] - t[i] < least:
            continue
        o = int(near[k])
        if t[i] - t[o] > 5.0 * least:                    # it drifted off, it did not run
            continue
        dy, dc = y[i:j] - y[o], c[i:j] - c[o]
        opp = (dy * dc < 0) & (np.abs(dy) >= 0.15 * sc) & (np.abs(dc) >= 0.15 * sc)
        lasted = float(opp.sum()) * dt
        if lasted < least or opp.mean() < 0.5:
            continue
        side = float(np.sign(np.sum(dy[opp])))
        p = i + int(np.argmax(np.where(opp, dy * side, -np.inf)))
        rows.append({"t0": float(t[o]), "t1": float(t[j - 1]), "y0": float(y[o]), "v": float(y[p]), "at": float(t[p]), "far": float(abs(y[p] - y[o])), "err": float(np.max(np.abs(e[i:j]))), "span": sc,
                     "c": float(c[i + int(np.argmax(np.where(opp, -dc * side, -np.inf)))]), "long": lasted, "end": j >= len(t) - 1, "held": _flat(t[i:j], c[i:j], -side)})
    if not rows or len(rows) > 2:
        return None
    return max(rows, key=lambda q: q["long"])
