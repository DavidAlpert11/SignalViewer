"""What a loop usually does in THIS recording, and where it did something else (owner, 2026-12-24: no limit from outside).

A response is late after every step of its command: that is how a loop works, not a fault. So its own answer is learnt first -
delay, speed, damping, the rate it cannot pass: a second-order answer with a rate limit, the one of a grid that fits best -
and what is left (`r`, measured minus that answer) is judged against what is usually left: `a` where the command rests, in
the recording's quieter part, and `b` of the command's own movement where it moves. A departure is a stretch over `TIMES` of it.
`follows` False: too loose a loop to be judged so; `off`: away from its command all along - the caller's own limits say it."""
import hashlib
import threading
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

TIMES = 6.0                 # over its usual
PARTS = 40                  # the recording's parts a usual is read from
SMALL = 0.05                # of the command's span: less is not worth a word
TAIL = 0.3                  # the end of an answer (an integrator's): this much of a step is still in it, for three settling times more
MOST_B = 0.35               # an answer that leaves more than this of its command's step is not the loop's usual
GRID = 12000
FIT = 1200


def _run(dt: float, cc: np.ndarray, yy: np.ndarray, ok: np.ndarray, W, Z, R, lags: np.ndarray) -> np.ndarray:
    """How far the answers of a grid of loops, worked out at once, stayed from the response."""
    pos, vel, cost = np.full(len(W), yy[0]), np.zeros(len(W)), np.zeros(len(W))
    rest, slow = np.zeros(len(W)), 1.0 / (0.04 * len(cc))                      # what is left steadily - a loop that stands off its command - says nothing of how it answers
    size = max(1e-12, 0.1 * float(np.percentile(np.abs(yy[ok] - np.median(yy[ok])), 90)))
    a, b = dt * W * W, 1.0 / (1.0 + 2 * Z * W * dt + dt * dt * W * W)
    fast = W * dt >= 5.0                                 # quicker than its samples: the command itself
    kinds = np.unique(lags)
    given = cc[np.maximum(0, np.arange(len(cc))[:, None] - kinds[None, :])]
    which = np.searchsorted(kinds, lags)
    fresh = (~ok | np.r_[True, ~ok[:-1]]).tolist()
    for i, begin in enumerate(fresh):
        if begin:
            pos, vel = np.full(len(W), yy[i]), np.zeros(len(W))
            continue
        u = given[i][which]
        vel = np.minimum(np.maximum((vel + a * (u - pos)) * b, -R), R)
        pos = np.where(fast, u, pos + dt * vel)
        e = yy[i] - pos
        rest += slow * (e - rest)
        cost += np.minimum(np.abs(e - rest), size)       # a fault does not bend the answer to itself
    return cost


def _one(dt: float, cc: np.ndarray, yy: np.ndarray, ok: np.ndarray, how: Dict[str, float]) -> np.ndarray:
    """The answer of one loop, at every sample."""
    w, z, r, lag = how["w"], how["zeta"], how["rate"], int(round(how["delay"] / dt))
    u_ = np.r_[np.full(min(lag, len(cc)), cc[0]), cc[:max(0, len(cc) - lag)]]
    if w * dt >= 5.0:
        return np.where(ok, u_, yy)
    a, b = dt * w * w, 1.0 / (1.0 + 2 * z * w * dt + dt * dt * w * w)
    fresh = (~ok | np.r_[True, ~ok[:-1]]).tolist()
    us, ys = u_.tolist(), yy.tolist()
    pos, vel, out = ys[0], 0.0, []
    for i, begin in enumerate(fresh):
        if begin:
            pos, vel = ys[i], 0.0
        else:
            vel = (vel + a * (us[i] - pos)) * b
            vel = r if vel > r else -r if vel < -r else vel
            pos += dt * vel
        out.append(pos)
    return np.array(out)


def _best(dt: float, c: np.ndarray, y: np.ndarray, ok: np.ndarray, top: float) -> Dict[str, float]:
    rates = [np.inf] + [q * top for q in (1.05, 0.7, 0.5, 0.35)] if top > 0 else [np.inf]
    lags = sorted({0, 1, 2, int(round(0.2 / dt)), int(round(0.5 / dt)), int(round(1.0 / dt))})
    lags = [x for x in lags if x * dt <= 1.5 or x <= 1]
    W, Z, R, K = (x.ravel() for x in np.meshgrid(np.r_[np.geomspace(0.15, max(0.3, 1.5 / dt), 11), 5.0 / dt], [0.5, 0.75, 1.1, 2.0], rates, lags, indexing="ij"))
    cost = _run(dt, c, y, ok, W, Z, R, K.astype(int))
    k = int(np.argmin(cost))
    return {"w": float(W[k]), "zeta": float(Z[k]), "rate": float(R[k]), "delay": float(K[k] * dt)}


def answer(g: np.ndarray, c: np.ndarray, y: np.ndarray) -> Tuple[np.ndarray, Dict[str, float]]:
    """The loop's own answer to its command on a regular clock: (the answer, {w, zeta, rate, delay}). Where either is not a
    number the answer starts again from what is measured. Looked for on a coarse clock of the whole recording, and for a
    loop quicker than that clock on the stretches where its command moves most, at every sample."""
    dt = float(g[1] - g[0])
    ok = np.isfinite(c) & np.isfinite(y)
    cc, yy = np.where(ok, c, 0.0), np.where(ok, y, 0.0)
    v = np.abs(np.diff(yy))[ok[1:] & ok[:-1]] / dt
    top = float(np.percentile(v, 99.8)) if len(v) else 0.0
    q = max(1, len(g) // FIT)
    how = _best(dt * q, cc[::q], yy[::q], ok[::q], top)
    if q > 1 and how["w"] * dt * q > 0.6:
        n = FIT // 6
        at: List[int] = []                               # of each sixth of the recording the liveliest stretch: a fault takes one of them
        for part in np.array_split(np.arange(0, len(g) - n, max(1, n // 2)), 6):
            live = [(float(np.ptp(cc[i:i + n])), int(i)) for i in part if ok[i:i + n].all()]
            if live and max(live)[0] > 0:
                at.append(max(live)[1])
        if at:
            pick = [np.arange(i, i + n) for i in sorted(at)]
            cs, ys, oks = (np.concatenate([np.r_[f(x), last] for x in pick]) for f, last in ((lambda x: cc[x], 0.0), (lambda x: yy[x], 0.0), (lambda x: ok[x], False)))
            how = _best(dt, cs, ys, oks.astype(bool), top)
    return np.where(ok, _one(dt, cc, yy, ok, how), np.nan), how


def moved(c: np.ndarray, back: int) -> np.ndarray:
    """How much the command moved in the last `back` steps of the clock."""
    x = np.where(np.isfinite(c), c, np.nan)
    ok = np.isfinite(x)
    if not ok.any():
        return np.zeros(len(c))
    x = np.interp(np.arange(len(x)), np.flatnonzero(ok), x[ok])
    hi, lo, k = x.copy(), x.copy(), 1
    while k < back:                                      # doubling: the largest of the last k, then of the last 2k
        s = min(k, back - k)
        hi[s:] = np.maximum(hi[s:], hi[:-s])
        lo[s:] = np.minimum(lo[s:], lo[:-s])
        k += s
    return hi - lo


_DONE: "OrderedDict[bytes, Dict[str, Any]]" = OrderedDict()              # the check, the list and the page ask for the same loops
# One at a time. It is thousands of small numpy calls, and each gives the interpreter away and waits to get it back: two at once took 9 times one,
# five 90 times (29 s for 0.3 s of work) - the whole app stood still. Whoever asks for the same waits for the one answer (2026-12-27).
_ONE = threading.Lock()


def judge(t: np.ndarray, c: np.ndarray, y: np.ndarray, period: Optional[float] = None, floor: float = 0.0, min_s: float = 0.5) -> Dict[str, Any]:
    """{follows, off, a, b, span, how, episodes: [{t0, t1, at, times, err, off}]}: the stretches where the response was over TIMES of its
    usual away from its own answer. `c`, `y` on the same times; `period`: an angle's turn; `floor`: nothing smaller is one."""
    h = hashlib.blake2b(repr((period, floor, min_s)).encode(), digest_size=16)
    for x in (t, c, y):
        h.update(np.ascontiguousarray(x, dtype=np.float64).tobytes())
    k = h.digest()
    with _ONE:
        got = _DONE.get(k)
        if got is None:
            got = _DONE[k] = _judge(t, c, y, period, floor, min_s)
            while len(_DONE) > 200:
                _DONE.popitem(last=False)
    return got


def own_spans(sp, ms, name: str, state: bool, spans: List[Dict[str, Any]], modes=None) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """The stretches a loop was off its command (reportparts.poor_tracking's `spans`) as they stand against its own usual: where it
    is not in control they are kept, else only where it did something it does not usually do. (the stretches, `judge`'s answer) -
    one rule for the chain, the events and the list of departures. A loop that never follows keeps the ones found."""
    from svcore import reportparts as rp
    ts, ys, tm, ym = (np.asarray(v, dtype=np.float64) for v in (*sp, *ms))
    given, period = rp.command_at(ts, ys, tm, state), rp.loop_angle_period(name, [ys, ym])
    got = judge(tm, given, ym, period)
    away = ym - given
    if period:
        away = (away + period / 2) % period - period / 2
    if got["off"]:
        return spans, got
    out = [s for s in spans if s["status"] == "inactive"]
    for q in [] if got["often"] else got["episodes"]:
        if any(s["t0"] <= q["at"] <= s["t1"] for s in out if s["status"] == "inactive"):
            continue
        s = {"t0": q["t0"], "t1": q["t1"], **(rp.gap_said(tm, away, q["t0"], q["t1"]) or {"peak": q["err"], "tPeak": q["at"]}), "times": q["times"], "status": "error"}
        if modes is not None and len(modes[0]):
            m = rp._mode_at(modes, np.array([q["at"]]))[0]
            s.update({"mode": m} if m is not None else {})
        out.append(s)
    return sorted(out, key=lambda s: s["t0"]), got


def _judge(t: np.ndarray, c: np.ndarray, y: np.ndarray, period: Optional[float], floor: float, min_s: float) -> Dict[str, Any]:
    ok = np.isfinite(t)
    t, c, y = t[ok], c[ok], y[ok]
    none: Dict[str, Any] = {"follows": False, "often": False, "off": False, "a": None, "b": None, "episodes": []}
    both = np.isfinite(c) & np.isfinite(y)
    if both.sum() < 50:
        return none
    if period:
        e = (y - c + period / 2) % period - period / 2   # the nearest turn of the response to its command
        c = np.where(both, _unwrap(np.where(both, c, np.nan), period), np.nan)
        y = c + e
    g = np.linspace(t[0], t[-1], min(GRID, len(t)))
    dt = float(g[1] - g[0])
    if not dt > 0:
        return none
    k = np.clip(np.searchsorted(t, g, "right") - 1, 0, len(t) - 1)
    gc, gy = c[k].copy(), y[k].copy()
    span = float(np.ptp(np.percentile(gc[np.isfinite(gc)], [0.5, 99.5]))) if np.isfinite(gc).any() else 0.0
    own = span
    if not period:                                       # a command that is held: against its own size
        span = max(span, 0.1 * abs(float(np.nanmedian(gc))))
    if not span > 0:
        return none
    ans, how = answer(g, gc, gy)
    r = np.abs(gy - ans)
    r = np.where(np.isfinite(r), r, 0.0)
    if len(t) > len(g):                                  # every sample counts: the largest of each step of the clock
        near = np.interp(t, g, np.where(np.isfinite(ans), ans, 0.0))
        e = np.where(both & np.isfinite(ans[np.clip(np.searchsorted(g, t), 0, len(g) - 1)]), np.abs(y - near), 0.0)
        np.maximum.at(r, np.clip(np.searchsorted(g, t, "right") - 1, 0, len(g) - 1), e)
    settle = 5.0 / how["w"] + how["delay"] + (span / how["rate"] if np.isfinite(how["rate"]) and how["rate"] > 0 else 0.0)
    back = int(np.clip(round(settle / dt), 12, len(g) // 4))
    m = np.maximum(moved(gc, back), TAIL * moved(gc, min(len(g) // 2, 4 * back)))
    given = np.isfinite(gc) & np.isfinite(gy)
    for i in np.flatnonzero(given & ~np.r_[False, given[:-1]])[:50].tolist():        # taken into control away from its command: a step as well
        far = abs(gy[i] - gc[i])
        m[i:i + back] = np.maximum(m[i:i + back], far)
        m[i:i + 4 * back] = np.maximum(m[i:i + 4 * back], TAIL * far)
    parts = np.array_split(np.arange(len(g)), PARTS)
    top = [(float(np.max(_calm(r[p]))), float(np.max(m[p]))) for p in parts]
    low = [float(np.percentile(r[p], 90)) for p, (_x, y_) in zip(parts, top) if y_ <= 0.15 * span] or [float(np.percentile(r[p], 90)) for p in parts]
    rest = [x for x, y_ in top if y_ <= 0.15 * span]
    # (a command that is held all along: only what disturbs it moves the response, and that comes in gusts)
    a = max(0.003 * span, float(np.percentile(low, 65 if own < span else 25 if len(rest) >= 5 else 20)))
    act = [max(0.0, x - a) / y_ for x, y_ in top if y_ > 0.15 * span]
    b = float(np.percentile(act, 60)) if act else 0.02
    j_ = np.abs(np.diff(gc))
    steps = bool(np.sum(j_ > 0.1 * span) >= 1)           # it jumps, somewhere: a command that is stepped, not drawn
    low_b, two = float(np.percentile(act, 20)) if act else b, False
    if b > 3.0 * low_b and (b > MOST_B or low_b < 0.1):
        # two ways of answering, one after the other - not a hard step here and there: how it did well is its usual
        worse = np.flatnonzero(np.array(act) > max(3.0 * low_b, 0.1))
        if len(worse) and len(worse) >= 0.75 * (worse[-1] - worse[0] + 1):
            b, two = max(0.1, 1.5 * low_b), True
        elif b > MOST_B and np.percentile(act, 25) <= 0.15:
            b = float(np.percentile(act, 25))
    off = a > (0.1 if own == span else 3.0) * span or own == span and bool(act) and float(np.percentile(act, 25)) > 0.5                  # away from its command all along, or no answer to it at all
    follows = not off and b <= MOST_B
    b = float(np.clip(b, 0.1 if steps or 0 < len(act) < 6 else 0.004, MOST_B))          # an answer to a step is never the model's exactly
    if follows and act and not two:                                  # some of its steps are harder than others: up to the hardest of what comes again
        b = min(max(b, float(np.percentile(act, 85))), 3.0 * b)
    usual = a + b * m
    over = (r > TIMES * usual) & (r > max(SMALL * span, floor))
    eps: List[Dict[str, float]] = []
    if follows and over.any():
        edge = np.flatnonzero(np.diff(np.r_[0, over.astype(int), 0]))
        runs = [[int(i), int(j)] for i, j in zip(edge[::2], edge[1::2])]
        join = max(2, back // 2)
        out = [runs[0]]
        for i, j in runs[1:]:
            if i - out[-1][1] <= join:
                out[-1][1] = j
            else:
                out.append([i, j])
        first = max(0.01 * (g[-1] - g[0]), min(0.05 * (g[-1] - g[0]), back * dt))
        still = _calm(r) > 1.5 * usual           # it began and ended where it was well away already, not where it was farthest
        for k_, (i, j) in enumerate(out):
            if over[i:j].sum() * dt < min_s or j - i < 3 or g[i] <= g[0] + first:          # a moment; settling at the start
                continue
            before, after = out[k_ - 1][1] if k_ else 0, out[k_ + 1][0] if k_ + 1 < len(out) else len(g)
            while i > before and still[i - 1]:
                i -= 1
            while j < after and still[j]:
                j += 1
            q = i + int(np.argmax(np.where(over[i:j], r[i:j], 0.0)))
            if eps and g[i] <= eps[-1]["t1"] + min(2 * back * dt, 0.02 * (g[-1] - g[0])):          # grown into the one before it; back only while it answered a step
                i, old = int(np.searchsorted(g, eps[-1]["t0"])), eps.pop()
                q = q if r[q] >= old["off"] else int(np.searchsorted(g, old["at"]))
            eps.append({"t0": float(g[i]), "t1": float(g[j - 1]), "at": float(g[q]), "times": float(r[q] / usual[q]), "err": float(abs(gy[q] - gc[q])), "off": float(r[q])})
    eps = _stayed(eps, g, gy - ans, back)
    # it answers, and from one moment stands off its command to the end (a bias): with more than half of the recording behind it the
    # offset is what the usual was learnt from, so it is asked by itself - did the middle of the difference move, once, and stay?
    st = stood_off(gy - ans if not off else gy - gc)
    if st and not (len(eps) < 3 and mostly_said(eps, g, st)) and st["step"] > max(SMALL * span, floor) and own == span:
        i, j = st["i"], st["j"]
        d = np.abs(gy[i:j] - gc[i:j])
        q = i + int(np.nanargmax(np.where(np.isfinite(d), np.minimum(d, 3.0 * st["step"]), 0.0)))
        eps = [x for x in eps if x["t1"] < g[i] or x["t0"] > g[j - 1]]
        eps.append({"t0": float(g[i]), "t1": float(g[j - 1]), "at": float(g[q]), "times": float(min(st["times"], 20.0) * TIMES / 4.0), "err": st["step"], "off": st["step"], "steady": True})
        eps.sort(key=lambda x: x["t0"])
        follows, off = True, False
    # three times and more, alike, short, through the recording: how it works - or what keeps following something else, which is
    # asked elsewhere (app/run_gaps.py): the stretches are given, and `often` says it
    steady = any(q.get("steady") for q in eps)
    often = not steady and len(eps) >= 3 and sum(q["t1"] - q["t0"] for q in eps) < 0.1 * (g[-1] - g[0])
    if often:
        often = eps[-1]["t0"] - eps[0]["t0"] > 0.4 * (g[-1] - g[0]) and max(q["off"] for q in eps) < 2.0 * float(np.median([q["off"] for q in eps]))
    if not steady and len(eps) >= 4 and eps[-1]["t0"] - eps[0]["t0"] > 0.4 * (g[-1] - g[0]) and max(q["off"] for q in eps) < 2.0 * float(np.median([q["off"] for q in eps])):
        eps = []                                         # again and again through the recording, alike: how it works
    return {"follows": follows, "often": bool(often), "off": off, "a": a, "b": b, "span": span, "how": how, "episodes": eps}


def _stayed(eps: List[Dict[str, float]], g: np.ndarray, d: np.ndarray, back: int) -> List[Dict[str, float]]:
    """A stretch begins and ends where the loop left its own answer and came back to it - not where a step of the command, or a turn,
    hid for a moment that it was still as far off, to the same side. `d`: the response less its answer. Stretches that meet are one."""
    half, dt = max(2, back // 2), float(g[1] - g[0])
    if not eps or len(d) < 4 * half:
        return eps
    x = np.where(np.isfinite(d), d, 0.0)
    n = max(1, half // 4)
    at = np.arange(0, len(x), n)
    run = np.array([np.median(x[max(0, k - half):k + half + 1]) for k in at])
    out: List[Dict[str, float]] = []
    for q in eps:
        i, j = np.searchsorted(at, np.searchsorted(g, [q["t0"], q["t1"]]))
        mine = run[i:j + 1]
        if (q["t1"] - q["t0"]) >= 3 * back * dt and len(mine) >= 4 and min(np.mean(mine > 0), np.mean(mine < 0)) < 0.1:       # to one side all along: a stand-off, no swing
            off = float(np.median(mine))
            same = run * np.sign(off) >= 0.5 * abs(off)
            a, b = int(i), int(min(j, len(at) - 1))
            while a > 0 and same[a - 1]:
                a -= 1
            while b + 1 < len(at) and same[b + 1]:
                b += 1
            q = {**q, "t0": min(q["t0"], float(g[at[a]])), "t1": max(q["t1"], float(g[-1] if b == len(at) - 1 else g[at[b]]))}
        if out and q["t0"] <= out[-1]["t1"]:
            big, old = (q, out[-1]) if q["off"] >= out[-1]["off"] else (out[-1], q)
            out[-1] = {**big, "t0": min(q["t0"], old["t0"], big["t0"]), "t1": max(q["t1"], old["t1"], big["t1"])}
        else:
            out.append(q)
    return out


def mostly_said(eps: List[Dict[str, float]], g: np.ndarray, st: Dict[str, Any]) -> bool:
    """Is most of the stretch said by the ones found already?"""
    a, b = float(g[st["i"]]), float(g[st["j"] - 1])
    return sum(max(0.0, min(b, q["t1"]) - max(a, q["t0"])) for q in eps) > 0.6 * (b - a)


APART = 2.7             # times what the parts of a side differ by among themselves


def stood_off(e: np.ndarray) -> Optional[Dict[str, Any]]:
    """The middle of a difference that moved once and stayed: {i, j (where it stands off: the side farther from zero), step, times}.
    Read as the medians of PARTS parts: a transient does not move them, noise neither."""
    parts = np.array_split(np.arange(len(e)), PARTS)
    if len(e) < 10 * PARTS or any(np.isfinite(e[p]).sum() < 5 for p in parts):
        return None
    m = np.array([np.nanmedian(e[p]) for p in parts])
    cost = [(np.abs(m[:s] - np.median(m[:s])).sum() + np.abs(m[s:] - np.median(m[s:])).sum(), s) for s in range(6, PARTS - 5)]
    s = min(cost)[1]
    a, b = float(np.median(m[:s])), float(np.median(m[s:]))
    wide = max(float(np.percentile(np.abs(m[:s] - a), 80)), float(np.percentile(np.abs(m[s:] - b), 80)))
    lo, hi = sorted((abs(a), abs(b)))
    if abs(b - a) <= APART * wide or lo > 0.25 * hi:         # (the good side stands on its command)
        return None
    late = abs(b) > abs(a)
    # the moment, inside the part it fell in: where the running middle passes half way
    k = max(3, len(parts[0]) // 4)
    c0, c1 = int(parts[s - 1][0]), int(parts[min(s, PARTS - 1)][-1]) + 1
    run = np.array([np.nanmedian(e[max(0, x - k):x + k + 1]) if np.isfinite(e[max(0, x - k):x + k + 1]).any() else np.nan for x in range(c0, c1, max(1, k // 4))])
    past = np.flatnonzero((np.abs(run - a) > 0.5 * abs(b - a)) & np.isfinite(run))
    at = c0 + int(past[0]) * max(1, k // 4) if len(past) else int(parts[s][0])
    return {"i": at if late else 0, "j": len(e) if late else at, "step": abs(b - a), "times": abs(b - a) / max(wide, 1e-9)}


def _calm(x: np.ndarray) -> np.ndarray:
    """Without what is there for one sample."""
    return np.median(np.lib.stride_tricks.sliding_window_view(np.r_[x[0], x, x[-1]], 3), axis=1)


def _unwrap(y: np.ndarray, period: float) -> np.ndarray:
    ok = np.isfinite(y)
    out = y.copy()
    out[ok] = np.unwrap(y[ok], period=period)
    return out
