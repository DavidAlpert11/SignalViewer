"""Three faults of what is commanded, each told by its shape alone - no limit from outside:

`stopped`  it stands still while its command moves on (a jammed servo, a shaft, an engine that gives nothing)
`slowed`   from some moment it moves no faster than a rate it easily passed before
`by_rule`  what follows a command that is not its own pair (thrust and throttle): the rule between the two, learnt where it
           moves - so `stopped` can be asked of it too

Pure: series in, dicts out. Measured in tests/test_stopped.py (noise, walks, waves, steps, integers, healthy loops)."""
from typing import Any, Dict, List, Optional

import numpy as np


def _noise(y: np.ndarray) -> float:
    """A signal's sample-to-sample noise (one sigma): what its second differences hold - 0 for a computed one."""
    d = np.diff(y, 2)
    return float(1.4826 * np.median(np.abs(d)) / np.sqrt(6.0)) if len(d) else 0.0


def _span(y: np.ndarray) -> float:
    lo, hi = np.percentile(y, [0.5, 99.5])
    return float(hi - lo)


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
    q_ = max(1, n // 60000)                              # a long recording: the largest and smallest of every few samples
    dt = float(np.median(np.diff(t)))
    d = np.diff(np.r_[0, away.astype(int), 0])
    best: Optional[Dict[str, Any]] = None
    lo, hi = float(np.percentile(y, 0.5)), float(np.percentile(y, 99.5))
    rows: List[Dict[str, Any]] = []
    for i, j in zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()):
        # inside the stretch away from the command: the longest run within the tolerance of one place
        a = i
        k = i
        top = bot = float(y[i])
        while k < j:
            some = y[k:min(j, k + q_)]
            hi_, lo_ = (float(some[0]),) * 2 if q_ == 1 else (float(some.max()), float(some.min()))
            t2, b2 = max(top, hi_), min(bot, lo_)
            if t2 - b2 > 2 * tol:
                rows.append({"i": a, "j": k})
                a = k
                top, bot = hi_, lo_
            else:
                top, bot = t2, b2
            k += q_
        rows.append({"i": a, "j": j})
    for r in rows:
        i, j = r["i"], r["j"]
        if j - i < 5:
            continue
        v = float(np.median(y[i:j]))
        a = i
        while a > 0 and abs(y[a - 1] - v) <= tol:        # it stood already before its command had gone far enough
            a -= 1
        b = j
        while b < n and abs(y[b] - v) <= tol:
            b += 1
        r.update(v=v, a=a, b=b, long=float(t[min(j, n - 1)] - t[i]))
        out = c[i:j] - v
        if (v >= hi - 2 * tol and np.all(out > 0)) or (v <= lo + 2 * tol and np.all(out < 0)):
            r["edge"] = True                             # asked for more than it has
    rows = [r for r in rows if "long" in r]
    if not rows:
        return None
    answer = _answers(t, c, y, sc)
    rows = [r for r in rows if not r.get("edge") and np.max(np.abs(c[r["i"]:r["j"]] - r["v"])) > 0.2 * sc and r["long"] >= max(0.4, 10 * dt, 4.0 * answer)]
    if not rows:
        return None
    r = max(rows, key=lambda q: q["long"])
    # what stands still that way again and again is how it works (a brake, a dead band)
    if sum(q["long"] >= 0.5 * r["long"] for q in rows) > 3:
        return None
    i, j = r["i"], r["j"]
    best = {"t0": float(t[r["a"]]), "t1": float(t[min(r["b"], n - 1)]), "v": r["v"], "err": float(np.max(np.abs(c[i:j] - r["v"]))), "end": bool(r["b"] >= n - 1), "away": r["long"],
            "nothing": bool(abs(r["v"]) <= 0.01 * max(sy, float(np.percentile(np.abs(y), 99))))}
    # it stood before its command moved: that is rest. From when its command left it
    if t[i] - best["t0"] > 0.5 * r["long"]:
        best["t0"] = float(t[i])
    return best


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
    want = np.abs(np.diff(c)) / np.where(dt > 0, dt, np.nan)
    want = np.nan_to_num(want)
    parts = np.array_split(np.arange(len(v)), 40)
    top = np.array([np.sort(v[p])[-3:].min() for p in parts])
    asks = np.array([np.sort(want[p])[-3:].min() for p in parts])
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
        if level >= 10 and level >= 2.0 * near and np.max(asks[i:]) >= 1.5 * cap:
            best = (i, cap)
            break
    if best is None:
        return None
    i, cap = best
    held = (v >= 0.93 * cap) & (v <= 1.02 * cap) & behind & (np.arange(len(v)) >= parts[i][0])
    run = np.flatnonzero(np.convolve(held.astype(int), np.ones(3, int), "valid") == 3)
    t0 = float(t[run[0]]) if len(run) else float(t[parts[i][0]])               # the first time it was held back by it
    return {"t0": t0, "t1": float(t[-1]), "rate": cap, "before": float(np.sort(v[: parts[i][0]])[-3])}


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


def odd_one(t: np.ndarray, Y: np.ndarray) -> Optional[Dict[str, Any]]:
    """Of four or more of a kind that move together (the motors of a multirotor, the cells of a pack, the cylinders of an
    engine) the ONE that left the others and stayed away: {k, t0, t1, v (its level there), others (theirs), times}. Read over
    2 s or a fiftieth of the recording: what differs between them for a moment is how they steer. Two that left are none -
    fins and ailerons work in pairs."""
    m, n = Y.shape
    if m < 4 or n < 200 or not np.isfinite(Y).all() or not t[-1] > t[0]:
        return None
    dt = float(np.median(np.diff(t)))
    k = max(1, int(round(max(2.0, 0.02 * (t[-1] - t[0])) / dt)))
    c = np.cumsum(np.pad(Y, ((0, 0), (1, 0))), axis=1)
    i = np.arange(n)
    lo, hi = np.maximum(i - k // 2, 0), np.minimum(i + k // 2 + 1, n)
    S = (c[:, hi] - c[:, lo]) / (hi - lo)
    span = _span(Y.ravel())
    found = []
    for q in range(m):
        o = np.median(np.delete(S, q, 0), axis=0)
        d = S[q] - o
        first = d[: n // 5]
        far = np.abs(d - np.median(first))
        parts = [float(np.max(far[p])) for p in np.array_split(i, 20)]
        usual = max(float(np.percentile(parts, 30)), 1e-9 * max(1.0, span))
        over = far > max(5.0 * usual, 0.08 * span)
        near = ~over
        if near.sum() < 100 or not np.std(S[q][near]) > 0 or not np.std(o[near]) > 0 or np.corrcoef(S[q][near], o[near])[0, 1] < 0.5:
            return None                                  # they do not move together: channels that share a name
        e = np.flatnonzero(np.diff(np.r_[0, over.astype(int), 0]))
        runs = list(zip(e[::2].tolist(), e[1::2].tolist()))
        if not runs:
            continue
        a, b = max(runs, key=lambda x: x[1] - x[0])
        if t[b - 1] - t[a] > 0.15 * (t[-1] - t[0]):
            found.append({"k": q, "t0": float(t[a]), "t1": float(t[b - 1]), "v": float(np.median(S[q][a:b])), "others": float(np.median(o[a:b])), "times": float(far[a:b].max() / usual)})
    return found[0] if len(found) == 1 and found[0]["times"] >= 10 else None
