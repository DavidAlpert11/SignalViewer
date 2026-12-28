"""Are two samples of a signal different - said only against what two samples of the same thing differ by.

That is read from the recordings themselves, never from a fixed share of a range: the noise of A - B, or the digits the
values are written with when there is none (svcore/divergence.py - the engine of Where they parted, so Compare, the
report and Investigate give one answer); and, when enough runs are open, how far the runs differ among themselves
(`repeats`). The answers:

  different   beyond its noise: `times` it (`of` "noise"; "digits": noise-free, times its last written digit)
  same        within it - "nothing seen", with what was looked at, never "proved equal"
  usual       beyond its noise, but no further than the other runs open are from each other (`repeats`)
  unknown     it cannot be told: `why` says what is missing ("missing": data, for `missing` % of the time - CMP-1)

`delay`, on a difference: B is A, only later (`delay`). `missing`: % of the time with no data in one of them.

A person's own tolerance (svcore/tolerances.py) is another question - is it good enough - and stays beside this."""
from typing import Any, Dict, Optional, Sequence, Tuple

import numpy as np

from svcore import divergence as dv
from svcore import time_shift
from svcore.compare import _on, _unwrap, angle_period
from svcore.divergence import Series
from svcore.holes import holes, inside, share_of

FLOOR_X = 4.0               # a tolerance's floor: this many times the noise (the engine's own k), or 1.5 x the last written digit
LINED_UP = 1e-3             # a noise-free pair moved together: under this share of what their difference was
CHANCE = 0.01               # the chance, for one more run of the same kind, to lie as far from the others (`repeats`)


def verdict(a: Series, b: Series, name: str = "", item: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """{verdict, why, times, of, t, tUncertainty, up, noise}: B against A, on the time both have. `item`: the answer of
    `divergence.part_one` on them when it is known already."""
    x = dv.part_one(a, b, name, -np.inf, np.inf) if item is None else item
    lost = share_of([np.array([[g["t0"], g["t1"]] for g in x["gaps"]])], *x["overlap"]) if x.get("gaps") and "overlap" in x else None
    v = _verdict(a, b, x)
    if v["verdict"] == "different" and v["why"] in ("noise", "digits"):
        late = delay(a, b, name)
        if late:
            v["delay"] = late
    return with_missing(v, lost[0] if lost else None)


def delay(a: Series, b: Series, name: str = "") -> Optional[Dict[str, Any]]:
    """CMP-1 (e): B is A some time later (or earlier), and that is the difference: {later (s), uncertainty, left - the verdict
    once they are lined up}. A delay is said by itself, never as "300 x its noise". None when no one shift is clear
    (svcore/time_shift.py: a periodic shape has several, a flat one none) or it does not take the difference away."""
    v = time_shift.vote(name, a, b)
    if "later" not in v or abs(v["later"]) <= max(time_shift.TOL * v["uncertainty"], v["floor"]):
        return None
    later = time_shift.place(a, b, v["later"], v["step"])
    if not time_shift.explains(a, b, later):
        return None
    moved = (np.asarray(a[0], dtype=np.float64) + later, a[1])
    left = _verdict(moved, b, dv.part_one(moved, b, name, -np.inf, np.inf))
    if left["verdict"] == "different" and left.get("of") == "digits" and time_shift.gain(a, b, later)[0] < LINED_UP:
        left = {"verdict": "same", "why": "digits"}        # (a shift is not known to the last digit: what that leaves is no difference)
    return {"later": float("%.6g" % later), "uncertainty": float("%.3g" % v["uncertainty"]), "left": left}


def _verdict(a: Series, b: Series, x: Dict[str, Any]) -> Dict[str, Any]:
    st = x["status"]
    if st == "nodata":
        return {"verdict": "unknown", "why": "nodata"}
    if st == "skip":
        if x["skip"] == "constantDiffers":
            return {"verdict": "different", "why": "constant", "a": x["a"], "b": x["b"]}
        return {"verdict": "same", "why": "constant"} if x["skip"] == "constant" else {"verdict": "unknown", "why": "clock"}
    measured = x["regime"] == "measured"
    out: Dict[str, Any] = {"noise": x["noise"]} if measured else {}
    if x.get("few") and (st != "same" or measured):       # too few samples to tell noise from none (equal ones are equal)
        return {"verdict": "unknown", "why": "short", "n": x["few"]}
    size = {"times": x.get("times"), "of": x.get("timesOf", "noise")}
    if st in ("parted", "already"):
        return {"verdict": "different", "why": "noise" if measured else "digits", **size, "t": x["t"],
                "tUncertainty": x.get("tUncertainty", 0.0), "up": x["up"], **out}
    if x.get("short") and _one_step(a, b, x):            # a value rounded to steps flickers by one now and then: its noise
        return {"verdict": "same", "why": "step", **out}
    if x.get("short"):                                   # one or two samples: a glitch is a difference too, said as that
        return {"verdict": "different", "why": "brief", **size, "t": x["short"]["t"], "count": x["short"]["count"], **out}
    if x.get("unrelated"):
        return {"verdict": "unknown", "why": "unrelated", **out}
    if x.get("wanders"):
        return {"verdict": "unknown", "why": "wanders", **out}
    return {"verdict": "same", "why": "level" if x.get("onlyNoise") else "noise" if measured else "digits", **out}


def shaking(t: np.ndarray, y: np.ndarray, u: np.ndarray, blocks: int = 24) -> np.ndarray:
    """One signal's noise from sample to sample (one standard deviation) at the times `u`, block by block: by its second differences, and by the calmer
    ones of them - a value dropped now and then is not its noise. A swing of ten samples or more is none of it."""
    ok = np.isfinite(t) & np.isfinite(y)
    t, y = t[ok], y[ok]
    if len(y) < 5:
        return np.zeros(len(u))
    d = np.abs(np.diff(y, 2)) / np.sqrt(6.0)
    n = max(30, int(np.ceil(len(d) / blocks)))
    at = [slice(i, min(len(d), i + n)) for i in range(0, len(d), n)]
    if len(at) > 1 and len(d) - at[-1].start < n // 2:
        at[-2:] = [slice(at[-2].start, len(d))]
    # (the quarter of them nearest 0 reaches 0.3186 of a normal noise's deviation, the half 0.6745)
    s = np.array([min(np.percentile(d[q], 25) / 0.3186, np.median(d[q]) / 0.6745) for q in at])
    return np.interp(u, [float(t[(q.start + q.stop) // 2]) for q in at], s)


def floor(a: Series, b: Series, name: str = "", by_sample: bool = True) -> Optional[Tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """CMP-1: the least difference between A and B that means anything, moment by moment: (times, 1.5 x the last written
    digit, FLOOR_X x the noise of A - B there - 0 for a noise-free pair, and where the samples are too few to know it).
    by_sample: no more than the two shake from sample to sample. A difference that swings or wanders reads as "noise" of A - B, and a tolerance
    under it passed whatever it was: +-2 within +-0.8.
    None when there is nothing to read it from (a constant, no time in common)."""
    p = dv.prepare(a, b, name)
    if "done" in p:
        return None
    period, u, va, vb, _, _ = p["_lined"]
    sc = p.get("scale", 1.0)
    x = dv.expand(p["base"], va, vb, period)
    few = min(int(np.count_nonzero((t >= p["lo"]) & (t <= p["hi"]))) for t in (np.asarray(s[0], dtype=np.float64) for s in (a, b))) < dv.LEAST
    noise = np.zeros(len(u)) if "local" not in x or few else FLOOR_X * np.asarray(x["local"])
    if by_sample and noise.any():
        noise = np.minimum(noise, FLOOR_X * np.hypot(*(shaking(np.asarray(s[0], dtype=np.float64), _unwrap(s[1], period) if period else np.asarray(s[1], dtype=np.float64), u) for s in (a, b))))
    return u, np.asarray(x["res"]) / sc, noise / sc


def with_missing(v: Dict[str, Any], pct: Optional[float]) -> Dict[str, Any]:
    """The verdict of a pair with no data for `pct` % of the time: "the same" only of what was there is not the same."""
    if not pct:
        return v
    return {**v, "missing": pct, **({"verdict": "unknown", "why": "missing"} if v["verdict"] in ("same", "usual") else {})}


def _one_step(a: Series, b: Series, item: Dict[str, Any]) -> bool:
    """Whether a signal of a few levels (a count, a mode, a coarse sensor) differs only by the step between two
    neighbouring levels, a sample or two at a time: a value near the edge between them falls on either side."""
    levels = np.unique(np.r_[np.unique(np.asarray(a[1], dtype=np.float64)), np.unique(np.asarray(b[1], dtype=np.float64))])
    levels = levels[np.isfinite(levels)]
    if not 2 <= len(levels) <= dv.DISCRETE_LEVELS:
        return False
    far = abs((item.get("peak") or {}).get("d") or 0.0)
    return bool(far <= float(np.diff(levels).min()) * (1 + 1e-6))


def repeats(values: Sequence[np.ndarray], base: int, k: int) -> Optional[Dict[str, float]]:
    """How far run `k` is from run `base` against how far the OTHER runs are from each other: {times, limit, n} - `times`
    their usual distance; beyond `limit` one more run like them would be that far with the chance CHANCE (Student's t:
    the fewer the others, the further). None with too few others to know (three at least) or when they do not differ at
    all. `values`: every run on one time axis (NaN where it has no data)."""
    others = [j for j in range(len(values)) if j not in (base, k)]
    if len(others) < 3:
        return None
    v = np.stack([np.asarray(values[j], dtype=np.float64) for j in others])
    ok = np.isfinite(v).all(axis=0) & np.isfinite(values[base]) & np.isfinite(values[k])
    if ok.sum() < 3:
        return None
    usual = float(np.sqrt(2.0 * np.mean(np.var(v[:, ok], axis=0, ddof=1))))
    far = float(np.sqrt(np.mean((np.asarray(values[k])[ok] - np.asarray(values[base])[ok]) ** 2)))
    if not usual > 0:
        return None
    from scipy.stats import t as student
    return {"times": far / usual, "limit": float(student.ppf(1.0 - CHANCE / 2.0, len(others) - 1)), "n": len(others)}


def against_others(said: Dict[str, Dict[str, Any]], series: Dict[str, Series], base: str) -> None:
    """With enough runs open (`repeats`): a run that differs from `base` beyond its noise, but is no further from it than
    the other runs are from each other, is "usual". Changes `said` ({run: verdict}) in place."""
    far = [r for r, v in said.items() if v["verdict"] == "different" and v["why"] in ("noise", "digits")]
    if len(series) < 5 or not far:
        return
    g = np.asarray(series[base][0], dtype=np.float64)
    order = list(series)
    on = [np.interp(g, np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64), left=np.nan, right=np.nan) for t, y in series.values()]
    for r in far:
        got = repeats(on, order.index(base), order.index(r))
        if got:
            said[r]["repeats"] = got
            if got["times"] <= got["limit"]:
                said[r]["verdict"] = "usual"


def propose(series: Sequence[Series], name: str = "") -> Optional[Dict[str, Any]]:
    """CMP-1 (d): a tolerance for one signal, learned from runs a person calls good: {abs, by, n} - rounded up to two digits, to
    accept or change. `by` "runs" (three or more): the largest difference between any two of them at one moment - each of them
    passes against any other. "noise" (two: whether they are alike is the question itself): the floor, 4 x the usual noise of
    their difference (where it is louder the floor itself is wider). None with no time in common; 0 where they are equal (then the written digits judge)."""
    ok = [(np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64)) for t, y in series if len(t) > 1]
    if len(ok) < 2:
        return None
    if len(ok) == 2:
        got = floor(ok[0], ok[1], name, by_sample=False)
        if got is None:
            return None
        return {"abs": round_up(float(np.median(np.maximum(got[1], got[2])))), "by": "noise", "n": 2}
    lo, hi = max(t[0] for t, _ in ok), min(t[-1] for t, _ in ok)
    if hi <= lo:
        return None
    u = np.unique(np.concatenate([t[(t >= lo) & (t <= hi)] for t, _ in ok]))
    period = angle_period(name, [y for _, y in ok])
    first = None
    low, high = np.full(len(u), np.inf), np.full(len(u), -np.inf)
    for t, y in ok:
        v = np.where(inside(holes(t, y), u), np.nan, _on(u, t, y, "linear", period))
        first = v if first is None else first
        v = v if not period else (v - first + period / 2) % period - period / 2             # an angle: the short way round
        low, high = np.fmin(low, v), np.fmax(high, v)
    apart = (high - low)[np.isfinite(high - low)]
    return {"abs": round_up(float(apart.max())), "by": "runs", "n": len(ok)} if len(apart) else None


def round_up(v: float) -> float:
    """`v` at two digits, never less: 0.8412 is 0.85."""
    if not v > 0:
        return 0.0
    step = 10.0 ** (np.floor(np.log10(v)) - 1)
    return float("%.6g" % (np.ceil(v / step - 1e-9) * step))


def worst(vs: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Of several runs' verdicts for one signal, the one that speaks for it: a difference before a doubt before the same,
    the largest first."""
    rank = {"different": 0, "unknown": 1, "usual": 2, "same": 3}
    return min(vs, key=lambda v: (rank[v["verdict"]], v.get("of") != "digits", -(v.get("times") or 0.0)), default=None)


def counts(vs: Sequence[Dict[str, Any]]) -> Dict[str, int]:
    out = {"different": 0, "usual": 0, "same": 0, "unknown": 0}
    for v in vs:
        out[v["verdict"]] += 1
    return out
