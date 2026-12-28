"""What changed first around a moment (investigation spec, step 4), and the lag between two signals.

first_change: a signal's usual level and noise are measured in a window well before the event (the
baseline); its first change is the first sample, from the end of the baseline to the end of the
event, that is
more than k times that noise from the usual level and stays there for `persist` samples. A signal
that is flat in the baseline counts any change; a state (few distinct values) counts a new value.
WCH-1: what is compared is the behaviour, not the level alone (`kind`): a climb that bends, a signal that shakes more or less,
one that froze; a regular motion that only goes on is no change (svcore/behaviour.py); and with too few samples before the
event to know what is usual the answer is "cannot tell" (status "unsure").
The result is a list of CANDIDATES in time order - earlier is not proof of cause.

lag: the normalised cross-correlation of two signals in a window, on one time grid: the shift of B
that matches A best, its strength, and whether another shift matches almost as well (a periodic
signal - the lag is then not one number).
"""
from typing import Dict, List, Optional, Tuple, TypedDict

import numpy as np

from svcore import behaviour


def _f(a) -> np.ndarray:
    return np.asarray(a, dtype=np.float64)


def _spark(t: np.ndarray, y: np.ndarray, lo: float, hi: float, n: int = 40) -> List[Optional[float]]:
    """A small picture of the signal from the baseline to the end of the event (for the list)."""
    if len(t) < 2 or hi <= lo:
        return []
    g = np.linspace(lo, hi, n)
    v = np.interp(g, t, y, left=np.nan, right=np.nan)
    return [None if not np.isfinite(x) else float(x) for x in v]


def default_baseline(a: float, b: float) -> Tuple[float, float]:
    """The usual level is read well before the event: what leads to it has often started before the
    span the user marked (the anomaly). The search starts max(L, 1 s) before it; the baseline is the
    max(L, 2 s) before that."""
    L = max(b - a, 1e-6)
    lead, length = max(L, 1.0), max(L, 2.0)
    return (a - lead - length, a - lead)


def fit_baseline(base: Tuple[float, float], a: float, start: float) -> Tuple[float, float]:
    """The default baseline when the data starts after it (a span early in the file, or a long one):
    it used to be read from before the first sample, so every signal had "no data" and the panel
    said nothing changed. Keep as much of it as the data allows - its length first, then the lead
    before the span; (start, start) when nothing is before the span."""
    lo, hi = base
    if lo >= start:
        return base
    room = a - start
    if room <= 0:
        return (start, start)
    length = hi - lo
    if room >= length:
        return (start, start + length)      # the lead gets shorter
    return (start, a)                       # all there is before the span


FEW = 8                 # samples of the baseline under which a noise is not known: it cannot be told
ENOUGH = 20             # a slow signal's baseline reaches further back until it has so many


def reach_back(t, base: Tuple[float, float]) -> Tuple[float, float]:
    """The default baseline of a slow signal (WCH-1): 3.5 s of a 1 Hz signal are 4 samples - it begins ENOUGH samples before its
    end, where the recording has them."""
    t = _f(t)
    i1 = int(np.searchsorted(t, base[1]))
    i0 = int(np.searchsorted(t, base[0]))
    return base if i1 - i0 >= ENOUGH or i1 < 1 else (min(base[0], float(t[max(0, i1 - ENOUGH)])), base[1])


def first_change(t, y, a: float, b: float, base: Tuple[float, float], k: float = 4.0, persist: int = 3,
                 discrete: bool = False) -> Dict[str, object]:
    """The first change of a signal's behaviour (`kind`: level / value (a state) / slope / cycle / scatter / frozen), {status: changed /
    same / unsure / nodata, t, rel, up, strength (in times the noise; of: "steps" for a baseline with none), stay, ...}."""
    t, y = _f(t), _f(y)
    r = _level(t, y, a, b, base, k, persist, discrete)
    if r["status"] == "nodata" or r.get("skip") or discrete:
        return {**r, "kind": "value"} if r["status"] == "changed" else r
    ok = np.isfinite(y)
    tt, yy = (t, y) if ok.all() else (t[ok], y[ok])
    n = int(np.searchsorted(tt, base[1]) - np.searchsorted(tt, base[0]))
    if n < FEW:
        return {**{key: r[key] for key in ("rate", "spark") if key in r}, "status": "unsure", "why": "few", "n": n}
    if base[1] < a:
        was = _changed_before(tt, yy, base, k)
        if was is not None:                            # (a step at 10 s in a baseline of 0 - 12 s was "the first change, at 12 s")
            return first_change(t, y, a, b, (was, base[1]), k, persist, discrete)
    found: List[Dict[str, object]] = []
    if r["status"] == "changed":
        r["kind"] = "level"
        found.append(r)
    shakes = behaviour.scatter(tt, yy, base, b)
    bends = behaviour.slope(tt, yy, base, b, k)
    stands = behaviour.frozen(tt, yy, base, b)
    if shakes and found and _middle_stays(tt, yy, r, b):
        found.clear()                                  # its samples left the level only by shaking: the middle of them did not
    if bends:
        # the course is what is compared, not where a climb has got to: the level's own time was its lead over a flat line
        found = [{"kind": "level" if bends["step"] else "slope", "t": bends["t"], "tUncertainty": bends["tUncertainty"], "up": bends["up"],
                  "strength": bends["z"], "stay": bends["stay"], "slopes": [bends["before"], bends["after"]]}]
    motion = behaviour.goes_on(tt, yy, base, b, k)
    if motion and (motion["goes"] or not bends):       # a regular motion: only leaving it is a change, wherever it has swung to
        found = [] if motion["goes"] else [{"kind": "cycle", "t": motion["t"], "up": motion["up"], "strength": motion["z"], "stay": motion["stay"]}]
    if shakes:
        found.append({"kind": "scatter", "t": shakes["t"], "tUncertainty": shakes["tUncertainty"], "up": shakes["up"], "strength": shakes["z"],
                      "times": shakes["ratio"] if np.isfinite(shakes["ratio"]) else None, "stay": shakes["stay"]})
    if stands:
        found.append({"kind": "frozen", "t": stands["t"], "up": False, "strength": k * stands["n"] / max(1, stands["before"]), "stay": stands["stay"],
                      "value": stands["value"], "seconds": stands["seconds"]})
    out = {key: v for key, v in r.items() if key in ("rate", "spark") or (key in ("strength", "of") and (found or r["status"] == "same"))}
    if not found:
        return {**out, "status": "same"}
    # what is said is the earliest - and of those at one moment the most telling: a step shakes the block it is in, too
    start = min(float(x["t"]) for x in found)                         # type: ignore[arg-type]
    at_once = [x for x in found if float(x["t"]) - start <= max(float(x.get("tUncertainty") or 0.0), 0.02 * (b - base[1]))]    # type: ignore[arg-type]
    course = [float(x["t"]) for x in at_once if x["kind"] not in ("frozen", "scatter")]     # type: ignore[arg-type]
    first = min(at_once, key=lambda x: 1 if x["kind"] not in ("frozen", "scatter") else 2 if x["kind"] == "scatter"
                else 0 if all(float(x["t"]) <= c for c in course) else 3)     # type: ignore[arg-type]    # (it stopped, and so left its course)
    yb = yy[np.searchsorted(tt, base[0]):np.searchsorted(tt, base[1])]
    level = float(np.median(yb))
    also = [x["kind"] for x in found if x is not first]
    return {"level": level, "noise": float(np.median(np.abs(yb - level)) * 1.4826) or float(np.std(yb)), **out, **first, "status": "changed",
            "rel": float(first["t"]) - a, **({"also": also} if also else {})}     # type: ignore[arg-type]


def _changed_before(t: np.ndarray, y: np.ndarray, base: Tuple[float, float], k: float) -> Optional[float]:
    """The moment inside the baseline from which a signal stands at another level to its end - it had changed before the event was looked for; None: it
    had not. A step between two quiet levels alone: a swing or a climb is told by its behaviour."""
    i0, i1 = np.searchsorted(t, base[0]), np.searchsorted(t, base[1])
    v = y[i0:i1]
    if len(v) < 2 * FEW:
        return None
    level = float(np.median(v))
    noise = max(behaviour.fast_noise(v), 1e-9 * max(1e-300, float(np.max(np.abs(v)))))
    off = np.abs(v - level) > k * noise
    if not off[-FEW:].all():
        return None
    j = len(v) - int(np.argmin(off[::-1])) if not off.all() else 0
    after, before = v[j:], v[:j]
    if j < FEW or not (np.ptp(after) <= 3 * k * noise and np.ptp(before[-len(after):]) <= 3 * k * noise):
        return None
    # at once, and all of it: a swing passes from one side to the other
    if abs(float(np.median(v[j:j + FEW])) - float(np.median(before[-FEW:]))) < 0.8 * abs(float(np.median(after)) - float(np.median(before))) or np.ptp(before) > 3 * k * noise:
        return None
    return float(t[i0 + j])


def _middle_stays(t: np.ndarray, y: np.ndarray, r: Dict[str, object], b: float) -> bool:
    """Whether the signal's middle after a level change is within 2 x the noise of the level it had."""
    ys = y[np.searchsorted(t, float(r["t"])):np.searchsorted(t, b, "right")]       # type: ignore[arg-type]
    return len(ys) > 0 and abs(float(np.median(ys)) - float(r["level"])) < 2 * float(r["noise"])    # type: ignore[arg-type]


def _level(t: np.ndarray, y: np.ndarray, a: float, b: float, base: Tuple[float, float], k: float, persist: int,
           discrete: bool) -> Dict[str, object]:
    """When the signal left the level (or the value, or the steady line) it had in the baseline."""
    out: Dict[str, object] = {"status": "nodata"}
    if len(t) < 2:
        return out
    dts = np.diff(t)
    dts = dts[dts > 0]
    rate = float(1.0 / np.median(dts)) if len(dts) else 0.0
    out["rate"] = rate
    out["spark"] = _spark(t, y, base[0], b, SPARK_N)
    kind = uninformative(t, y, base[0], b)
    if kind:
        out["skip"] = kind
    bm = (t >= base[0]) & (t < base[1]) & np.isfinite(y)
    sm = (t >= min(base[1], a)) & (t <= b) & np.isfinite(y)   # from the end of the baseline: causes come first
    if bm.sum() < 2 or sm.sum() < 1:
        return out
    yb, ys, ts = y[bm], y[sm], t[sm]
    if discrete:
        vals, cnt = np.unique(yb, return_counts=True)
        usual = vals[np.argmax(cnt)]
        # a new state counts (k + 1 times the noise); its sign says whether the new value is above or
        # below the usual one (it used to be always "up")
        dev = (ys != usual).astype(float) * (k + 1) * np.where(ys < usual, -1.0, 1.0)
        noise, level = 1.0, float(usual)
    else:
        level = float(np.median(yb))
        noise = float(np.median(np.abs(yb - level)) * 1.4826) or float(np.std(yb))
        usual = np.full(len(ys), level)
        # a signal already drifting steadily in the baseline (a used-energy counter, a GPS time, a slow
        # climb) is judged against its own trend carried on, not a flat level - when the trend explains
        # the baseline much better than a level does (noisy flat signals keep the level). Its spread
        # around the level stays the yardstick, so only a change of its course counts.
        tb = t[bm]
        if len(yb) >= 5 and np.ptp(tb) > 0:
            tm = float(tb.mean())
            slope, icpt = np.polyfit(tb - tm, yb, 1)
            res = yb - (icpt + slope * (tb - tm))
            rnoise = float(np.median(np.abs(res - np.median(res))) * 1.4826) or float(np.std(res))
            q = yb - np.polyval(np.polyfit(tb - tm, yb, 2), tb - tm)       # a curve: not a steady drift
            qnoise = float(np.median(np.abs(q - np.median(q))) * 1.4826) or float(np.std(q))
            if rnoise < 0.25 * noise and qnoise > 0.5 * rnoise:
                usual = icpt + slope * (ts - tm)        # the yardstick stays the baseline's own spread:
                                                        # a smooth curve is not "noise-free" and changing
        if noise <= 0:
            # a perfectly flat baseline: any change counts, and how far it went is said in the signal's own written
            # steps - one step is k + 1 times the noise, as a new state's (a floor of span * 1e-3 made it 1e14 x)
            step = written_step(y, level)
            span = float(np.nanmax(np.abs(ys - level))) if len(ys) else 0.0
            out["of"] = "steps"                                # (WCH-1: there is no noise to count in, and it is not said)
            noise = step / (k + 1) if step > 0 else max(span * 1e-3, 1e-12)
        dev = (ys - usual) / noise
        # NC-4: a slow drift under noise (a tank warming up) leaves any level in the end, and led the answer "what changed
        # here?" - nothing did: when the baseline surely drifts and the window goes on along that very line, within what
        # the line can foretell, it did not change
        if (np.abs(dev) > k).any() and np.ndim(usual) and len(yb) >= 20 and np.ptp(tb) > 0:
            sxx = float(np.sum((tb - tm) ** 2))
            spread = max(rnoise, 1e-12)
            if abs(slope) * np.sqrt(sxx) > 6 * spread:
                far = spread * np.sqrt(1 + 1 / len(yb) + (ts - tm) ** 2 / sxx)
                on_line = (ys - (icpt + slope * (ts - tm))) / far
                if np.mean(np.abs(on_line) > k) < 0.02 and abs(float(np.median(on_line[-max(5, len(on_line) // 5):]))) < k / 2:
                    dev = np.clip(dev, -k, k)
    over = np.abs(dev) > k
    out["status"] = "same"
    out["strength"] = float(np.nanmax(np.abs(dev))) if len(dev) else 0.0
    if not over.any():
        return out
    # the first run of `persist` samples in a row beyond k (one sample when the window is that short)
    need = max(1, min(persist, len(over)))
    run = np.convolve(over.astype(int), np.ones(need, dtype=int), "valid")
    hits = np.flatnonzero(run >= need)
    if not len(hits):
        return out
    i = int(hits[0])
    # how long it stays changed: the share of the samples from the change to the end of the window
    # still beyond k (a step stays, a blip does not)
    stay = float(over[i:].mean()) if len(over[i:]) else 0.0
    out.update(status="changed", t=float(ts[i]), rel=float(ts[i] - a), up=bool(dev[i] > 0),
               level=level, noise=noise, stay=stay)
    return out


def written_step(y: np.ndarray, level: float) -> float:
    """The smallest step between a signal's written values near `level` (svcore/divergence.py `resolution`, the step
    of the decade it lies in); a signal of a few levels: the smallest gap between them. 0 for a signal of one value."""
    from svcore.divergence import _res_at, resolution        # divergence imports this module
    f = y[np.isfinite(y)]
    r = resolution(f)
    if len(r[0]):
        return float(_res_at(r, np.array([abs(level)]))[0])
    v = np.unique(f)
    return float(np.diff(v).min()) if len(v) > 1 else 0.0


SPARK_N = 120          # points of each signal's picture: the row's spark and the cluster's plot


def _few_values(y: np.ndarray, k: int) -> bool:
    """Whether `y` (finite) holds at most k distinct values - len(np.unique(y)) <= k without sorting a million values
    (IV perf: most of `uninformative`'s time): a continuous signal shows more in its first samples; else each value
    taken out in turn."""
    if len(np.unique(y[:256])) > k:
        return False
    for _ in range(k):
        if not len(y):
            return True
        y = y[y != y[0]]
    return not len(y)


def _ticks(tt: np.ndarray, yy: np.ndarray, d: np.ndarray, whole: bool = False) -> bool:
    """Monotonic with a constant step at a steady pace (a sequence number) or moving with time itself (a clock).
    whole: only time itself - a clock, or a count of samples (a whole step each sample)."""
    if not (np.all(d > 0) or np.all(d < 0)):
        return False
    rel = float(np.std(d) / abs(np.mean(d)))
    dt = np.diff(tt)
    # a constant step in value - or a value that moves with time itself (a clock: step / dt fixed)
    rate = d / np.where(dt > 0, dt, np.nan)
    mr = float(np.nanmean(rate)) if np.isfinite(rate).any() else 0.0
    rrel = float(np.nanstd(rate) / abs(mr)) if mr else np.inf
    # a sequence number: the same step every sample; a clock: it moves with time itself, at one
    # second (or ms, µs, ns) per second - an accumulator (used energy) moves at its own rate and
    # can change its slope, so it stays in
    clock = rrel < 0.02 and any(abs(abs(mr) / u - 1) < 0.02 for u in (1.0, 1e3, 1e6, 1e9))
    # a sequence number ticks with its stream: many samples at a steady pace - a state logged only when it
    # changes (a flight mode, an event, messages numbered by their texts) climbs by one at irregular times
    steady = len(dt) >= 8 and np.all(dt > 0) and float(np.std(dt) / np.mean(dt)) < 0.25
    count = rel < 1e-3 and steady and (not whole or bool(np.all(d == np.round(d))))
    return bool(count or clock)


def time_itself(t: np.ndarray, y: np.ndarray, lo: float, hi: float) -> bool:
    """T3-W4: what two runs cannot differ in meaningfully - a clock or a count of samples (the lining up accounts for
    time); a heartbeat, a ramp with a constant step, a counter of events are compared like any signal."""
    m = (t >= lo) & (t <= hi) & np.isfinite(y)
    yy, tt = y[m], t[m]
    return len(yy) >= 3 and _ticks(tt, yy, np.diff(yy), whole=True)


def uninformative(t: np.ndarray, y: np.ndarray, lo: float, hi: float) -> Optional[str]:
    """Q133: a signal that cannot tell anything about the event, in [lo, hi]: "constant"; "counter"
    (monotonic with a constant step at a steady pace - a time stamp, a sequence number; never a state that switches
    a few times); "heartbeat" (periodic toggling
    with the same period before and in the second half of the window). None: worth looking at."""
    m = (t >= lo) & (t <= hi) & np.isfinite(y)
    yy, tt = y[m], t[m]
    if len(yy) < 3:
        return None
    if np.ptp(yy) == 0:
        return "constant"
    d = np.diff(yy)
    if _ticks(tt, yy, d):
        return "counter"
    if _few_values(yy, 3):
        sw = tt[1:][d != 0]
        if len(sw) >= 6:
            iv = np.diff(sw)
            half = len(iv) // 2
            a1, a2 = iv[:half], iv[half:]
            if (len(a1) >= 2 and len(a2) >= 2 and np.std(iv) / np.mean(iv) < 0.15
                    and abs(np.mean(a1) - np.mean(a2)) / np.mean(iv) < 0.1):
                return "heartbeat"
    return None


# Q131: how a candidate's parts add up to its score - one place, each part 0..1 (shown in the "why").
WEIGHTS = {"strength": 1.0, "timing": 1.5, "stays": 1.0, "unique": 1.5, "shape": 1.0, "leads": 0.5}


def score_parts(x: Dict, a: float, start: float, in_ref: bool, shape: Optional[float], leads: float,
                k: float = 4.0) -> Dict[str, float]:
    """Each part 0..1 (1 = more likely a cause):
    strength - how far beyond the noise (log scale, 1 at 100x k);
    timing   - before the event's start, the earlier in the search window the more (a change after
               the start is a consequence: 0);
    stays    - the share of the window after it that it stays changed (a step 1, a blip ~0);
    unique   - not seen in the reference runs (1) / seen there (0);
    shape    - the lag's correlation with the event signal when it leads it (0 when it follows or no lag);
    leads    - the share of the other changes that come after it."""
    k = max(float(k), 1e-9)
    st = float(x.get("strength", 0.0))
    strength = float(np.clip(np.log10(max(st / k, 1.0)) / 2.0, 0.0, 1.0))
    rel = float(x.get("rel", 0.0))
    win = max(a - start, 1e-9)
    timing = float(np.clip(-rel / win, 0.0, 1.0)) * 0.7 + (0.3 if rel <= 0 else 0.0)
    return {"strength": strength, "timing": timing, "stays": float(x.get("stay", 0.0)),
            "unique": 0.0 if in_ref else 1.0, "shape": float(max(0.0, shape or 0.0)), "leads": float(leads)}


def score_of(parts: Dict[str, float]) -> float:
    return float(sum(WEIGHTS[k] * v for k, v in parts.items()) / sum(WEIGHTS.values()))


def clusters(items: List[Dict], a: float, b: float, start: float, frac: float = 0.02) -> List[Dict]:
    """Q130: the change times in clusters (1-D, by gaps): a new cluster when the gap to the previous
    change is more than max(3 x the coarser sample period of the two, `frac` of the search window).
    Each: t0, t1, its members (ids, in time order) and its first."""
    ch = sorted((x for x in items if x.get("status") == "changed"), key=lambda x: x["t"])
    span = max(b - start, 1e-9)
    out: List[Dict] = []
    prev: Optional[Dict] = None
    for x in ch:
        if prev is not None:
            per = max(1.0 / (prev.get("rate") or 1e9), 1.0 / (x.get("rate") or 1e9))
            if x["t"] - prev["t"] <= max(3 * per, frac * span):
                c = out[-1]
                c["ids"].append(x["id"])
                c["t1"] = x["t"]
                prev = x
                continue
        out.append({"t0": x["t"], "t1": x["t"], "ids": [x["id"]], "first": x["id"]})
        prev = x
    return out


class SelectionChange(TypedDict):
    score: float        # how unusual inside the selection, in times the usual noise
    up: bool            # above its usual level (else below)
    level: float        # the usual level
    threshold: float    # half way from the usual level to the selection's


def selection_change(t, y, a: float, b: float, base: Tuple[float, float]) -> Optional[SelectionChange]:
    """How far a signal is from its usual level INSIDE a selection [a, b], in times its usual noise
    (read in `base`, as for first_change): the selection is the thing the user marked, so most of it
    should be unusual - the 90th percentile of the deviation, not one noisy sample. With the level
    halfway from the usual level to there: a condition that finds stretches like it."""
    t, y = _f(t), _f(y)
    bm = (t >= base[0]) & (t < base[1]) & np.isfinite(y)
    im = (t >= a) & (t <= b) & np.isfinite(y)
    if bm.sum() < 2 or im.sum() < 1:
        return None
    yb, yi = y[bm], y[im]
    level = float(np.median(yb))
    noise = float(np.median(np.abs(yb - level)) * 1.4826) or float(np.std(yb))
    if noise <= 0:
        noise = max(float(np.max(np.abs(yi - level))) * 1e-3, 1e-12)
    hi, lo = float(np.percentile(yi, 90)), float(np.percentile(yi, 10))
    up = hi - level >= level - lo
    peak = hi if up else lo
    return {"score": abs(peak - level) / noise, "up": bool(up), "level": level, "threshold": level + (peak - level) / 2}


def lag(ta, ya, tb, yb, t0: float, t1: float, max_lag: Optional[float] = None) -> Dict[str, object]:
    """B against A in [t0, t1]: lag > 0 = B follows A by that many seconds."""
    ta, ya, tb, yb = _f(ta), _f(ya), _f(tb), _f(yb)
    lo, hi = max(t0, ta[0] if len(ta) else t0, tb[0] if len(tb) else t0), min(t1, ta[-1] if len(ta) else t1, tb[-1] if len(tb) else t1)
    if hi <= lo:
        return {"status": "nooverlap"}

    def step(t):
        m = (t >= lo) & (t <= hi)
        d = np.diff(t[m])
        d = d[d > 0]
        return float(np.median(d)) if len(d) else np.inf
    sa, sb = step(ta), step(tb)
    dt = max(min(sa, sb), (hi - lo) / 20000)
    if not np.isfinite(dt) or dt <= 0:
        return {"status": "nooverlap"}
    g = np.arange(lo, hi, dt)
    if len(g) < 8:
        return {"status": "short"}
    va = np.interp(g, ta, ya)
    vb = np.interp(g, tb, yb)
    ok = np.isfinite(va) & np.isfinite(vb)
    va, vb = np.where(ok, va, 0.0), np.where(ok, vb, 0.0)
    va, vb = va - va[ok].mean(), vb - vb[ok].mean()
    na, nb = float(np.sqrt((va ** 2).sum())), float(np.sqrt((vb ** 2).sum()))
    if na == 0 or nb == 0:
        return {"status": "flat"}
    n = len(g)
    m = int(min(n - 2, round((max_lag if max_lag else (hi - lo) / 4) / dt)))
    # c[L] = sum a[i] * b[i + L] (B later by L samples), by FFT; each shift normalised by the energy
    # of the samples that overlap at it (else large shifts look weaker than they are)
    size = 1 << int(np.ceil(np.log2(2 * n)))
    c = np.fft.irfft(np.conj(np.fft.rfft(va, size)) * np.fft.rfft(vb, size), size)
    Ls = np.arange(-m, m + 1)
    raw = np.array([c[L] if L >= 0 else c[size + L] for L in Ls])
    ea, eb = np.r_[0.0, np.cumsum(va ** 2)], np.r_[0.0, np.cumsum(vb ** 2)]
    ena = np.array([ea[n - L] - ea[0] if L >= 0 else ea[n] - ea[-L] for L in Ls])
    enb = np.array([eb[n] - eb[L] if L >= 0 else eb[n + L] - eb[0] for L in Ls])
    with np.errstate(all="ignore"):
        seg = np.where((ena > 0) & (enb > 0), raw / np.sqrt(ena * enb), 0.0)
    lags = Ls * dt
    k = int(np.argmax(np.abs(seg)))
    r = float(seg[k])
    best = abs(r)
    # another shift (away from this peak) that matches almost as well: a periodic signal
    far = np.abs(np.arange(len(seg)) - k) > max(3, len(seg) // 50)
    peaks = [i for i in range(1, len(seg) - 1) if far[i] and abs(seg[i]) >= abs(seg[i - 1]) and abs(seg[i]) >= abs(seg[i + 1])]
    ambiguous = any(abs(seg[i]) >= 0.9 * best for i in peaks)
    thin = max(1, len(seg) // 200)
    return {"status": "ok", "lag": float(lags[k]), "r": r, "ambiguous": bool(ambiguous), "weak": best < 0.5,
            "resolution": float(max(sa, sb)), "curve": {"lags": [float(x) for x in lags[::thin]], "r": [float(x) for x in seg[::thin]]}}


# ------------------------------------------------------------------ MR7: compared with another recording
# "Which came first" means something only inside one flight, so another recording is never mixed into the ranking:
# the same analysis runs on it against ITS OWN usual level, in a window lined up with the event's, and each signal's
# answer is shown beside the row (a column), by name.
ALIGNS = ("start", "aligned", "state")


def state_starts(t, y, value: float) -> List[float]:
    """The times a state signal enters `value` (the first sample too, when the recording starts in it)."""
    t, y = _f(t), _f(y)
    if not len(t):
        return []
    on = np.isclose(y, value)
    enter = np.flatnonzero(on & ~np.r_[False, on[:-1]])
    return [float(t[i]) for i in enter]


def value_at(t, y, at: float) -> Optional[float]:
    """The value a signal holds at `at` (its last sample at or before it; None before its first)."""
    t, y = _f(t), _f(y)
    i = int(np.searchsorted(t, at, side="right")) - 1
    return float(y[i]) if 0 <= i < len(y) and np.isfinite(y[i]) else None


def compare_shift(align: str, a: float, start_a: Optional[float], start_b: Optional[float],
                  enters_a: Optional[List[float]] = None, enters_b: Optional[List[float]] = None) -> Optional[float]:
    """How far the compared recording's window is moved from the event's [a, b] (B's time = A's time + shift).
    "aligned": as the files are shown (their time offsets already applied) - 0. "start": the same time from each one's
    start. "state": the same time from the start of the same state - the occurrence the event is in (the last start at
    or before a), the same occurrence in B (its last one when B has fewer). None: cannot be lined up (no start, the
    event is not in that state, B never enters it)."""
    if align == "aligned":
        return 0.0
    if align == "state":
        if not enters_a or not enters_b:
            return None
        before = [x for x in enters_a if x <= a]
        if not before:
            return None
        k = len(before) - 1
        return float(enters_b[min(k, len(enters_b) - 1)] - before[-1])
    if start_a is None or start_b is None:
        return None
    return float(start_b - start_a)


def compared_column(items: List[Dict], names: List[str]) -> Dict[str, Dict[str, object]]:
    """By name, what the compared recording says (status, t on its own clock, rel from its lined-up span start, up,
    strength, stay); "missing" for a name it does not have."""
    by = {str(x["name"]): x for x in items}
    out: Dict[str, Dict[str, object]] = {}
    for n in names:
        x = by.get(n)
        if x is None:
            out[n] = {"status": "missing"}
            continue
        out[n] = {k: x[k] for k in ("id", "status", "t", "rel", "up", "strength", "stay", "skip", "kind", "times", "seconds", "slopes", "of") if k in x}
    return out
