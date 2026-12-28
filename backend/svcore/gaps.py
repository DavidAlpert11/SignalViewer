"""WA-10: every gap of a recording on one clock, and which of them belong together - for ANY recording.

A *channel* is something that should be small and is not always: a loop's error against its command, a navigation
solution's error against the reference, a signal's own flags (a spike, a short drop, a frozen value), samples missing.
`episodes` finds when a channel left its own quiet level - no limit is given from outside.

`links` asks of two channels whether one follows the other more than chance would have it. The null is the recording
itself: one of them is moved round the clock by every other shift, and the agreement at the true time must beat them.
So two things that happened once at about the same time are never called a relation (almost any two could) - they are
said as "at the same time", and what speaks against a relation (it happened without the other) is counted and said.
Nothing here says "caused": the words are the caller's, and they are *followed*, *together*, *once*."""
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

GRID = 4000                 # points of the common clock
SURE = 0.01                 # the chance of an agreement as good, over all the pairs asked


def clock(t0: float, t1: float) -> np.ndarray:
    return np.linspace(t0, t1, GRID)


def on_clock(g: np.ndarray, t: np.ndarray, e: np.ndarray) -> np.ndarray:
    """The largest of the channel in each step of the clock (a one-sample spike counts); between samples, the last one."""
    ok = np.isfinite(t) & np.isfinite(e)
    t, e = t[ok], np.abs(e[ok])
    if not len(t):
        return np.zeros(len(g))
    out = e[np.clip(np.searchsorted(t, g, "right") - 1, 0, len(e) - 1)].astype(np.float64)
    out[(g < t[0]) | (g > t[-1])] = 0.0
    k = np.clip(np.round((t - g[0]) / (g[1] - g[0])).astype(int), 0, len(g) - 1)
    np.maximum.at(out, k, e)
    return out


def sampled(g: np.ndarray, t: np.ndarray, e: np.ndarray) -> np.ndarray:
    """The channel's size as it stood at each point of the clock: what is usual of it does not depend on how long the
    recording is, as the largest of each step does."""
    ok = np.isfinite(t) & np.isfinite(e)
    t, e = t[ok], np.abs(e[ok])
    out = np.full(len(g), np.nan)
    if len(t):
        on = (g >= t[0]) & (g <= t[-1])
        out[on] = e[np.clip(np.searchsorted(t, g[on], "right") - 1, 0, len(e) - 1)]
    return out


def episodes(g: np.ndarray, e: np.ndarray, floor: float = 0.0, most: int = 12) -> Tuple[float, List[Dict[str, float]]]:
    """(the level it is out of, the stretches over it): the level is the channel's own - its middle and seven times its
    usual spread, never under `floor`. A channel out of it for over a third of the time has no quiet level: no episodes."""
    mid = float(np.median(e))
    level = max(mid + 7.0 * 1.4826 * float(np.median(np.abs(e - mid))), floor)
    over = e > level
    if not over.any() or over.mean() > 1 / 3:
        return level, []
    edge = np.flatnonzero(np.diff(np.r_[0, over.astype(int), 0]))
    runs = [[int(a), int(b)] for a, b in zip(edge[::2], edge[1::2])]
    join = max(2, int(0.004 * len(g)))
    out = [runs[0]]
    for a, b in runs[1:]:
        if a - out[-1][1] <= join:
            out[-1][1] = b
        else:
            out.append([a, b])
    if len(out) > 3 * most:                              # it comes and goes all the time: how the signal works
        return level, []
    eps = [{"t0": float(g[a]), "t1": float(g[b - 1]), "peak": float(e[a:b].max()), "at": float(g[a + int(np.argmax(e[a:b]))])} for a, b in out]
    eps = sorted(eps, key=lambda q: -q["peak"])[:most]
    return level, sorted(eps, key=lambda q: q["t0"])


def _out(e: np.ndarray, level: float) -> np.ndarray:
    top = float(e.max())
    return np.clip((e - level) / (top - level), 0.0, 1.0) if top > level else np.zeros(len(e))


def follows(a: np.ndarray, b: np.ndarray, reach: int) -> Tuple[float, int, float]:
    """(how well b agrees with a 0 .. `reach` steps earlier, at which delay, the chance of it): against every other shift of
    b round the clock."""
    n = len(a)
    x, y = a - a.mean(), b - b.mean()
    size = float(np.sqrt((x @ x) * (y @ y)))
    if not size > 0:
        return 0.0, 0, 1.0
    c = np.fft.irfft(np.conj(np.fft.rfft(x)) * np.fft.rfft(y), n) / size       # c[k]: b is k steps after a
    w = np.lib.stride_tricks.sliding_window_view(np.r_[c, c[:reach]], reach + 1).max(axis=1)
    k = int(np.argmax(c[:reach + 1]))
    away = np.ones(n, dtype=bool)
    away[:2 * reach + 1] = away[-2 * reach - 1:] = False
    if away.sum() < 100:
        return float(c[k]), k, 1.0
    return float(c[k]), k, float((np.count_nonzero(w[away] >= c[k] * 0.9) + 1) / (away.sum() + 1))


def links(g: np.ndarray, channels: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """`channels`: {id, e (on the clock), level, episodes, order (its place in the chain, None: none)}. Of every two that
    were ever out within reach of each other: {a, b, lag, n (times b followed a), alone (a without b), other (b without
    a), p, sure}: `sure` - it happened three times or more, and chance would not give it over all the pairs asked."""
    live = [c for c in channels if c["episodes"]]
    step = float(g[1] - g[0]) if len(g) > 1 else 0.0
    if not step > 0:
        return []
    reach = max(3, int(round(max(1.0, 0.01 * (g[-1] - g[0])) / step)))
    slack = 2 * step
    found = []
    asked = 0
    for i, a in enumerate(live):
        for j, b in enumerate(live):
            if i == j:
                continue
            up, down = a.get("order"), b.get("order")
            if up is not None and down is not None and up > down:
                continue                                 # what comes later in the chain is not asked to lead
            asked += 1
            near = [[q for q in a["episodes"] if -slack <= x["t0"] - q["t0"] <= reach * step] for x in b["episodes"]]
            n = sum(bool(v) for v in near)
            if not n:
                continue
            r, k, p = follows(_out(a["e"], a["level"]), _out(b["e"], b["level"]), reach)
            used = {id(q) for v in near for q in v}
            lag = float(np.median([x["t0"] - v[-1]["t0"] for x, v in zip(b["episodes"], near) if v]))
            found.append({"a": a["id"], "b": b["id"], "lag": max(0.0, lag), "n": n, "alone": len(a["episodes"]) - len(used), "other": len(b["episodes"]) - n, "r": r, "p": p,
                          "t": [x["t0"] for x, v in zip(b["episodes"], near) if v]})
    for q in found:
        q["sure"] = q["n"] >= 3 and q["n"] > q["other"] and q["n"] >= q["alone"] and q["p"] * asked <= SURE * max(1, len(live))
    # of a pair asked both ways, the way the chain runs, else the earlier first
    out: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for q in found:
        key = (min(q["a"], q["b"]), max(q["a"], q["b"]))
        old = out.get(key)
        if old is None or (q["sure"], q["lag"], q["n"]) > (old["sure"], old["lag"], old["n"]):
            out[key] = q
    return sorted(out.values(), key=lambda q: (not q["sure"], q["p"]))


def story(channels: Sequence[Dict[str, Any]], found: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The gaps as chains: each starts with a channel that follows nothing surely, then what surely followed it, in the
    chain's order; the rest alone. {first, then: [link...]}"""
    sure = [q for q in found if q["sure"]]
    best: Dict[str, Dict[str, Any]] = {}
    for q in sure:                                       # one leader each: the one it agrees with best
        if q["b"] not in best or q["r"] > best[q["b"]]["r"]:
            best[q["b"]] = q
    out, seen = [], set()

    def walk(c: str) -> List[Dict[str, Any]]:
        got = []
        for q in sorted((q for q in best.values() if q["a"] == c and q["b"] not in seen), key=lambda q: q["lag"]):
            seen.add(q["b"])
            got += [q] + walk(q["b"])
        return got
    names = [c["id"] for c in channels if c["episodes"]]
    for c in [x for x in names if x not in best] + names:
        if c not in seen:
            seen.add(c)
            out.append({"first": c, "then": walk(c)})
    return sorted(out, key=lambda x: -len(x["then"]))


def quiet(g: np.ndarray, e: np.ndarray, level: float) -> Optional[float]:
    """The channel's usual size - the middle of it while it was not out."""
    ok = e <= level
    return float(np.median(e[ok])) if ok.any() else None


# ---- a gap that happened once: does something else in the recording foretell its size? ----------------------------------

LEARNT = 0.25               # the share of the quiet movement a relation must hold before it may be asked about the gap
HELD = 0.6                  # the share of the gap it must foretell


def _fit(a: np.ndarray, b: np.ndarray, use: np.ndarray, reach: int) -> Tuple[float, float, int]:
    """(the share of b's movement a holds, the gain, the delay in steps - positive: a first), over the points `use`."""
    best = (0.0, 0.0, 0)
    n = len(a)
    for lag in range(-reach, reach + 1):
        i, j = max(lag, 0), max(n + min(lag, 0), 0)            # (where b has a point of a's, so much later)
        ok = use[i:j]
        u, v = a[i - lag:j - lag][ok], b[i:j][ok]
        if len(u) < 200:
            continue
        u, v = u - u.mean(), v - v.mean()
        uu, vv, uv = float(u @ u), float(v @ v), float(u @ v)
        if uu > 0 and vv > 0 and uv * uv / (uu * vv) > best[0]:
            best = (uv * uv / (uu * vv), uv / uu, lag)
    return best


def foretold(a: np.ndarray, b: np.ndarray, out: np.ndarray, ep: Tuple[int, int], reach: int) -> Dict[str, Any]:
    """`a`, `b` signed, on the clock; `out`: where b is out of its level (all its episodes); `ep`: the one asked about.
    The relation is learnt with b's gaps left out - in each half of what is left by itself: a relation that is not the same in
    both is a chance likeness of two slow signals - and then asked how much of the gap it foretells.
    {state: "unlearnt" (nothing to compare with) | "no" | "yes", share, gain, lag, learnt}"""
    n = len(a)
    near = np.convolve(out.astype(float), np.ones(2 * reach + 1), "same") > 0.5
    use = ~near & np.isfinite(a) & np.isfinite(b)
    if use.sum() < 0.3 * n or not np.std(a[use]) > 0:
        return {"state": "unlearnt"}
    r2, k, lag = _fit(a, b, use, reach)
    if r2 < LEARNT:
        return {"state": "unlearnt", "learnt": r2}
    half = np.cumsum(use) <= use.sum() / 2
    parts = [_fit(a, b, use & h, reach) for h in (half, ~half)]
    if any(p[0] < 0.6 * LEARNT or p[1] * k <= 0 or not 0.5 < p[1] / k < 2.0 for p in parts):
        return {"state": "unlearnt", "learnt": r2}
    x = np.roll(a, lag)
    base_a, base_b = float(np.mean(x[use])), float(np.mean(b[use]))
    i, j = ep
    want, got = b[i:j] - base_b, k * (x[i:j] - base_a)
    power = float(want @ want)
    share = 1.0 - float((want - got) @ (want - got)) / power if power > 0 else 0.0
    return {"state": "yes" if share >= HELD else "no", "share": max(0.0, share), "gain": k, "lag": lag, "learnt": r2}
