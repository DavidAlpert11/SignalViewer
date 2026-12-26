"""Are two samples of a signal different - said only against what two samples of the same thing differ by.

That is read from the recordings themselves, never from a fixed share of a range: the noise of A - B, or the digits the
values are written with when there is none (svcore/divergence.py - the engine of Where they parted, so Compare, the
report and Investigate give one answer); and, when enough runs are open, how far the runs differ among themselves
(`repeats`). The answers:

  different   beyond its noise: `times` it (`of` "noise"; "digits": noise-free, times its last written digit)
  same        within it - "nothing seen", with what was looked at, never "proved equal"
  usual       beyond its noise, but no further than the other runs open are from each other (`repeats`)
  unknown     it cannot be told: `why` says what is missing

A person's own tolerance (svcore/tolerances.py) is another question - is it good enough - and stays beside this."""
from typing import Any, Dict, Optional, Sequence

import numpy as np

from svcore import divergence as dv
from svcore.divergence import Series

CHANCE = 0.01               # the chance, for one more run of the same kind, to lie as far from the others (`repeats`)


def verdict(a: Series, b: Series, name: str = "", item: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """{verdict, why, times, of, t, tUncertainty, up, noise}: B against A, on the time both have. `item`: the answer of
    `divergence.part_one` on them when it is known already."""
    x = dv.part_one(a, b, name, -np.inf, np.inf) if item is None else item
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
