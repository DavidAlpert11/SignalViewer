"""CC11: requirements beyond a range - what a simulation or a test is judged by. Each kind takes the signal's samples
(t, y) inside the check's window and returns one verdict:

    {"pass": bool, "value": float | None, "limit": float, "at": float | None, "message": str}

`value` is the measured quantity (seconds, %, units), `limit` what it may be, `at` the time worth looking at. `seen` (settle,
overshoot, track): where on the signal the answer was read - times and values, for the picture (app/on_the_line.py).

Kinds (a checks file's entry, beside "signal"; target = a number, or "ref": another signal whose final value in the
window is the target):
    settle    {"band": 2, "band_pct": 2, "by": 3.0}    within the band around the target from `by` s (after the window's
                                                     start) on; value = the settling time
    overshoot {"max_pct": 10}                        beyond the target, as % of the step (target - the start value: the
                                                     median of the samples before the response leaves it)
    rise      {"within": 0.5}                        10 % -> 90 % of the step within `within` s
    sserror   {"max": 0.1, "last": 1.0}               |mean of the last `last` s - target| at most `max`
    rate      {"max": 50}                            |dy/dt| at most `max` (units per second)
    track     {"ref": "Cmd", "abs": 0.5, "pct": 2}    |y - ref| within max(abs, pct % of |ref|) at every sample
    order     {"first": {"signal": "A", "above": 1}, "then": {"signal": "B", "below": 0}}   A's moment before B's
    places    {"like": "name", "at_most": 0} (or "at_least": 3)   places that look like a kept shape (svcore/shape.py);
                                                     value = how many

Numbers are computed on every sample (CLAUDE.md: nothing left out). Messages are for an engineer in the field:
what was measured, against what, when."""
from typing import Any, Dict, List, Optional

import numpy as np

from svcore import shape as sh
from svcore.docfields import format_value

KINDS = ("range", "settle", "overshoot", "rise", "sserror", "rate", "track", "order", "places")


class RequirementError(ValueError):
    """The requirement cannot be judged on these samples (too few, a flat step) - said, not guessed."""


def _f(x: float) -> str:
    """A value as a message shows it (R48-G3): the report formatter's about four significant digits, a tiny one in plain
    decimals (0.00009862, not 9.862e-05). Display only - the verdict's numbers stay whole."""
    x = float(x)
    s = format_value(x)
    if "e" in s and x != 0 and np.isfinite(x) and abs(x) >= 1e-9:
        s = f"{x:.{max(0, 3 - int(np.floor(np.log10(abs(x)))))}f}"   # a big one (a Unix time, 1.7e9): no decimals
    return s


def _y0(y0: float, step: float) -> str:
    """The value a step starts from; one that is only noise next to the step (6e-05 of a 10 step) reads as 0."""
    return _f(0.0 if abs(y0) <= 1e-4 * abs(step) else y0)


def _clean(t: np.ndarray, y: np.ndarray):
    t = np.asarray(t, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    ok = np.isfinite(t) & np.isfinite(y)
    t, y = t[ok], y[ok]
    if len(t) < 2:
        raise RequirementError("fewer than two samples in the window")
    return t, y


def start_value(y: np.ndarray, target: float) -> float:
    """The value a step starts from (student review N1): the median of the samples before the response leaves its start
    by more than its own noise (or 0.1 % of the step) - one noisy first sample does not move it. A clean signal
    gives its first sample."""
    y = np.asarray(y, dtype=np.float64)
    head = y[: max(5, len(y) // 50)]
    y0 = float(np.median(head))
    noise = float(np.std(np.diff(head))) / np.sqrt(2) if len(head) > 2 else 0.0
    band = max(4 * noise, 1e-3 * abs(target - y0))
    away = (np.abs(y - y0) > band).astype(np.int8)
    run = np.convolve(away, np.ones(5, dtype=np.int8), "valid")      # left for good: 5 samples in a row (not one spike)
    out = np.flatnonzero(run == 5)
    k = int(out[0]) if len(out) else len(y)
    if k < 3 or noise <= 1e-9 * max(1.0, abs(target - y0)):
        return float(y[0])
    return float(np.median(y[:k]))


def _step(y: np.ndarray, target: float, y0: Optional[float] = None):
    y0 = start_value(y, target) if y0 is None else float(y0)
    step = target - y0
    if step == 0 or not np.isfinite(step):
        raise RequirementError(f"no step: the signal starts at its target ({_f(target)})")
    return y0, step


def _verdict(ok: bool, value: Optional[float], limit: float, at: Optional[float], message: str,
             seen: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {"pass": bool(ok), "value": None if value is None else float(value), "limit": float(limit),
            "at": None if at is None else float(at), "message": message, **({"seen": seen} if seen else {})}


def _outer(t: np.ndarray, bad: np.ndarray) -> Optional[List[float]]:
    """From the last sample inside before the first one outside, to the first inside after the last one outside."""
    k = np.flatnonzero(bad)
    return [float(t[max(0, k[0] - 1)]), float(t[min(len(t) - 1, k[-1] + 1)])] if len(k) else None


def settle(t, y, target: float, band: float, by: float) -> Dict[str, Any]:
    t, y = _clean(t, y)
    out = np.abs(y - target) > band
    seen = {"from": float(t[0]), "to": float(t[-1]), "target": float(target), "band": float(band), "settled": None, "due": float(t[0] + by)}
    if not out.any():
        ts = 0.0
    else:
        last = int(np.flatnonzero(out)[-1])
        if last == len(t) - 1:
            return _verdict(False, None, by, float(t[-1]),
                            f"never settles within ±{_f(band)} of {_f(target)} (still outside at the end, {_f(t[-1])} s)", seen)
        ts = float(t[last + 1] - t[0])
    ok = ts <= by
    seen["settled"] = float(t[0] + ts)
    # lecturer review 3.1: the band and the moment it counts from are said, so the number can be set beside others
    return _verdict(ok, ts, by, float(t[0] + ts), f"settles within ±{_f(band)} of {_f(target)} after {_f(ts)} s "
                    f"counted from {_f(t[0])} s ({'at most' if ok else 'more than'} {_f(by)} s)", seen)


def overshoot(t, y, target: float, max_pct: float, y0: Optional[float] = None) -> Dict[str, Any]:
    t, y = _clean(t, y)
    y0, step = _step(y, target, y0)
    beyond = (y - target) * np.sign(step)
    k = int(np.argmax(beyond))
    pct = max(0.0, float(beyond[k]) / abs(step) * 100)
    ok = pct <= max_pct
    # `left`: where the response left its start for good before the peak (10 % of the step, as the rise time counts)
    start = np.flatnonzero((y[:k + 1] - y0) / step <= 0.1)
    seen = {"from": float(t[0]), "to": float(t[-1]), "left": float(t[start[-1]] if len(start) else t[0]), "start": float(y0), "target": float(target),
            "limit": float(target + np.sign(step) * abs(step) * max_pct / 100), "peak": [float(t[k]), float(y[k])] if pct > 0 else None,
            "beyond": None if ok else _outer(t, beyond / abs(step) * 100 > max_pct)}
    return _verdict(ok, pct, max_pct, float(t[k]) if pct > 0 else None,
                    f"overshoot {_f(pct)} % of the step {_y0(y0, step)} → {_f(target)}" + (f" at {_f(t[k])} s" if pct > 0 else "")
                    + f" ({'at most' if ok else 'more than'} {_f(max_pct)} %)", seen)


def rise(t, y, target: float, within: float, y0: Optional[float] = None) -> Dict[str, Any]:
    t, y = _clean(t, y)
    y0, step = _step(y, target, y0)
    frac = (y - y0) / step
    lo, hi = np.flatnonzero(frac >= 0.1), np.flatnonzero(frac >= 0.9)
    if not len(hi):
        return _verdict(False, None, within, None, f"never reaches 90 % of the step {_y0(y0, step)} → {_f(target)}")
    tr = float(t[hi[0]] - t[lo[0]])
    ok = tr <= within
    return _verdict(ok, tr, within, float(t[hi[0]]), f"rise time (10 → 90 %) {_f(tr)} s "
                    f"({'at most' if ok else 'more than'} {_f(within)} s)")


def sserror(t, y, target: float, max_err: float, last: float) -> Dict[str, Any]:
    t, y = _clean(t, y)
    tail = y[t >= t[-1] - last]
    err = abs(float(np.mean(tail)) - target)
    ok = err <= max_err
    return _verdict(ok, err, max_err, float(t[-1]), f"steady-state error {_f(err)} over the last {_f(last)} s "
                    f"({'at most' if ok else 'more than'} {_f(max_err)})")


def rate(t, y, max_rate: float) -> Dict[str, Any]:
    t, y = _clean(t, y)
    dt = np.diff(t)
    good = dt > 0
    if not good.any():
        raise RequirementError("the time does not advance")
    r = np.abs(np.diff(y)[good] / dt[good])
    k = int(np.argmax(r))
    worst = float(r[k])
    ok = worst <= max_rate
    at = float(t[1:][good][k])
    return _verdict(ok, worst, max_rate, at, f"fastest change {_f(worst)} per s at {_f(at)} s "
                    f"({'at most' if ok else 'more than'} {_f(max_rate)} per s)")


def track(t, y, tr, yr, abs_tol: float = 0.0, pct: float = 0.0, period: Optional[float] = None) -> Dict[str, Any]:
    """period: of an angle (360, 2 pi) - the difference is the short way round, and the reference is read between its samples that way."""
    t, y = _clean(t, y)
    tr, yr = _clean(tr, yr)
    inside = (t >= tr[0]) & (t <= tr[-1])               # compared only where both exist
    if inside.sum() < 2:
        raise RequirementError("the signal and its reference do not overlap in time")
    t, y = t[inside], y[inside]
    ref = np.interp(t, tr, yr if period is None else np.unwrap(yr, period=period))
    if period is not None:
        low = float(np.min(yr))
        ref = np.mod(ref - low, period) + low
    tol = np.maximum(abs_tol, np.abs(ref) * pct / 100)
    off = y - ref if period is None else np.mod(y - ref + period / 2, period) - period / 2
    err = np.abs(off)
    bad = err > tol
    k = int(np.argmax(err - tol))
    limit = float(abs_tol) if not pct else float(tol[k])
    far = k if bad.any() else int(np.argmax(err))        # met: the farthest it was; not met: the farthest beyond what is allowed there
    if pct and not bad.any():
        far = int(np.argmin(tol - err))                      # a tolerance that moves with the command: where the least room was
    seen = {"room": float(np.min(tol - err)), "from": float(t[0]), "to": float(t[-1]), "abs": float(abs_tol), "pct": float(pct), "tol": float(tol[far]), "peak": [float(t[far]), float(y[far])],
            "ref": float(y[far] - off[far]), "period": period, "outer": _outer(t, bad), "stretch": None}
    if not bad.any():
        return _verdict(True, float(err.max()), limit, None, f"follows its reference within the tolerance (largest error {_f(err.max())})", seen)
    inn = np.flatnonzero(~bad)                           # the stretch the farthest is in, from the sample inside before it to the one after
    j = int(np.searchsorted(inn, k))
    seen["stretch"] = [float(t[inn[j - 1]] if j else t[0]), float(t[inn[j]] if j < len(inn) else t[-1])]
    first = float(t[np.flatnonzero(bad)[0]])
    out_s = float(np.sum(np.diff(t, append=t[-1])[bad]))
    seen.update(out=out_s, first=first, last=float(t[min(len(t) - 1, int(np.flatnonzero(bad)[-1]) + 1)]), times=int(np.sum(np.diff(bad.astype(np.int8), prepend=0) == 1)))
    return _verdict(False, float(err[k]), limit, float(t[k]), f"off its reference by up to {_f(err[k])} at {_f(t[k])} s "
                    f"(tolerance {_f(tol[k])}); outside for {_f(out_s)} s from {_f(first)} s", seen)


def moment(t, y, cond: Dict[str, Any]) -> Optional[float]:
    """The first time a condition holds: {"above": x} / {"below": x} / {"equals": x}."""
    t, y = _clean(t, y)
    if "above" in cond:
        hit = y > float(cond["above"])
    elif "below" in cond:
        hit = y < float(cond["below"])
    elif "equals" in cond:
        hit = np.isclose(y, float(cond["equals"]))
    else:
        raise RequirementError('a moment needs "above", "below" or "equals"')
    idx = np.flatnonzero(hit)
    return float(t[idx[0]]) if len(idx) else None


def order(ta: Optional[float], tb: Optional[float], a: str, b: str) -> Dict[str, Any]:
    if ta is None:
        return _verdict(False, None, 0, tb, f"{a} never happens")
    if tb is None:
        return _verdict(True, None, 0, ta, f"{a} at {_f(ta)} s; {b} never happens")
    ok = ta < tb
    return _verdict(ok, tb - ta, 0, ta if ok else tb, f"{a} at {_f(ta)} s, {b} at {_f(tb)} s"
                    + ("" if ok else f" - {b} came first"))


def places(t, y, shape: Dict[str, Any], name: str, at_most: Optional[int] = None, at_least: Optional[int] = None,
           unit: Optional[str] = None) -> Dict[str, Any]:
    """How many places look like a kept shape - a count, never a certainty. All the data or no pass: where the answer
    could change with what was not looked at (ShapeError: not evaluated), it is not given."""
    found = sh.find(np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64), shape,
                    float(shape.get("r") or sh.DEFAULT_R), unit=unit)
    n = len(found.places)
    over = at_most is not None and n > at_most
    under = at_least is not None and n < at_least
    wanted = [f"at most {at_most}"] if at_most is not None else []
    wanted += [f"at least {at_least}"] if at_least is not None else []
    said = f'{n} {"place" if n == 1 else "places"} like "{name}" ({", ".join(wanted)})'
    first = min((p[0] for p in found.places), default=None)
    if first is not None:
        said += f", the first at {_f(first)} s"
    big = max((p[3] for p in found.places), default=0.0)
    if big >= 1.5:
        said += f"; larger than the one kept: x{float(f'{big:.2g}'):g}"
    said += f"; smaller than 1/{sh.AMPLITUDE:g} of it is not counted"
    # missing data can only hide places: more than allowed is a fail anyway, "at least" already met stays met
    if found.missed and not over and (under or at_most is not None):
        raise sh.ShapeError("gaps", f"{said}; {_f(found.missed)} s of missing data were not looked at")
    if found.missed:
        said += f"; {_f(found.missed)} s of missing data were not looked at"
    limit = at_most if at_most is not None and (over or at_least is None) else at_least
    return _verdict(not (over or under), n, float(limit or 0), first, said)


def validate(c: Dict[str, Any]) -> Optional[str]:
    """What is missing in a requirement, said for the checks file - or None."""
    kind = c.get("kind", "range")
    if kind not in KINDS:
        return f'unknown "kind" {kind!r} (one of: {", ".join(KINDS)})'
    need = {"settle": ("by",), "overshoot": ("max_pct",), "rise": ("within",), "sserror": ("max",), "rate": ("max",),
            "track": ("ref",), "order": ("first", "then")}.get(kind, ())
    miss = [k for k in need if c.get(k) is None]
    if miss:
        return f'"{kind}" needs ' + ", ".join(f'"{m}"' for m in miss)
    if kind in ("settle", "overshoot", "rise", "sserror") and c.get("target") is None and c.get("ref") is None:
        return f'"{kind}" needs a "target" (a number) or a "ref" (a signal whose final value is the target)'
    if kind == "settle" and c.get("band") is None and c.get("band_pct") is None:
        return '"settle" needs "band" (units) or "band_pct" (% of the step)'
    if kind == "track" and not c.get("abs") and not c.get("pct"):
        return '"track" needs "abs" or "pct" (the tolerance)'
    if kind == "order":
        for k in ("first", "then"):
            m = c.get(k)
            if not isinstance(m, dict) or not m.get("signal") or not any(x in m for x in ("above", "below", "equals")):
                return f'"order": "{k}" needs "signal" and one of "above", "below", "equals"'
    if kind == "places":
        if not c.get("like"):
            return '"places" needs "like" (the name of a kept shape)'
        wanted = [c.get(k) for k in ("at_most", "at_least") if c.get(k) is not None]
        if not wanted or not all(isinstance(v, int) and v >= 0 for v in wanted):
            return '"places" needs "at_most" or "at_least" (a whole number)'
    if kind == "range" and c.get("lo") is None and c.get("hi") is None:
        return 'neither "lo" nor "hi"'
    return None


def judge(c: Dict[str, Any], t, y, target: Optional[float] = None, ref=None, unit: Optional[str] = None,
          period: Optional[float] = None) -> Dict[str, Any]:
    """One requirement on one window's samples. target: already resolved (a number, or the ref's final value);
    ref: (t, y) of the reference signal for "track"; unit: the signal's, for "places"; period: an angle's, for "track"."""
    kind = c.get("kind", "range")
    if kind == "settle":
        assert target is not None
        band = c.get("band")
        if band is None:
            yy = _clean(t, y)[1]
            y0 = start_value(yy, target)
            band = abs(target - y0) * float(c["band_pct"]) / 100
        return settle(t, y, target, float(band), float(c["by"]))
    if kind == "overshoot":
        assert target is not None
        return overshoot(t, y, target, float(c["max_pct"]))
    if kind == "rise":
        assert target is not None
        return rise(t, y, target, float(c["within"]))
    if kind == "sserror":
        assert target is not None
        return sserror(t, y, target, float(c["max"]), float(c.get("last", 1.0)))
    if kind == "places":
        if not c.get("_shape"):
            raise RequirementError(f'there is no kept shape named "{c.get("like")}"')
        return places(t, y, c["_shape"], c["like"], c.get("at_most"), c.get("at_least"), unit)
    if kind == "rate":
        return rate(t, y, float(c["max"]))
    if kind == "track":
        assert ref is not None
        return track(t, y, ref[0], ref[1], float(c.get("abs") or 0), float(c.get("pct") or 0), period)
    raise RequirementError(f"{kind} is judged elsewhere")
