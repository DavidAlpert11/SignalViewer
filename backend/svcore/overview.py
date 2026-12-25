"""The overview strip of a run (investigation spec, step 7): its phases and automatic flags - places
worth a look, not faults. Conservative on purpose: a strip full of flags would be ignored.

  stuck       a signal that moves elsewhere holds one exact value for a long stretch (a frozen sensor) - also one that
              froze and stayed so to the recording's end, or repeats one short pattern (svcore/frozen.py);
  saturated   a signal sits flat at its own maximum or minimum (an actuator at its limit);
  gap         the recording has no samples for much longer than its usual step;
  dip         the level drops or rises at once, stays there a while and comes back the same way (a pressure lost for a second);
  spike       one or two samples jump far from both neighbours and come back (a glitch).
"""
import re
from typing import Dict, List, Optional, Tuple

import numpy as np

from svcore.frozen import frozen

PHASE_NAMES = re.compile(r"(^|[._ ])(mode|flight_?mode|phase|state|stage|fm)$", re.I)
MAX_FLAGS = 30
# A run's phases are a handful of stretches (takeoff, cruise, land). A text signal that changes value thousands of
# times - a decoded message stream's "message" (a type per message), a status bit - is not a phase: as the strip's
# automatic row it put one button per stretch on screen (50 000+), re-drawn on every zoom and cursor move (1.40).
MAX_PHASES = 300


def free_text(labels: Optional[Dict[str, str]]) -> bool:
    """A state signal that is a free-text log (a message per entry: "ArduCopter V4.6.2 (8b2c1d7e)", an event id), not a
    scenario's mode or phase: many distinct labels, and long ones."""
    vals = list((labels or {}).values())
    return len(vals) >= 8 and sum(len(str(v)) for v in vals) / len(vals) >= 12


def phase_candidates(names_labels: List[Tuple[str, bool]]) -> List[str]:
    """The signals that may name the run's phases, best first: the states named like a mode / phase, then the
    other signals with texts."""
    with_text = [n for n, has in names_labels if has]
    return [n for n in with_text if PHASE_NAMES.search(n)] + [n for n in with_text if not PHASE_NAMES.search(n)]


def phase_signal(names_labels: List[Tuple[str, bool]]) -> Optional[str]:
    """The signal that names the run's phases: a state named like a mode / phase, else the first
    signal with texts."""
    c = phase_candidates(names_labels)
    return c[0] if c else None


def changes(y) -> int:
    """How many times a state signal changes value (the number of its stretches, less one) - without building them."""
    y = np.asarray(y, float)
    return int(np.count_nonzero(y[1:] != y[:-1])) if len(y) > 1 else 0


def phases(t, y, labels: Dict[str, str], end: Optional[float] = None) -> List[dict]:
    """The stretches of one value of a state signal, as its lane on the plots draws them: each value
    holds until the next sample with another value, and the LAST one until the end of the run
    (`end`) - a mode logged only when it changes has its last sample long before the end."""
    t, y = np.asarray(t, float), np.asarray(y, float)
    n = len(t)
    if n == 0:
        return []
    last_t = float(t[-1]) if end is None else max(float(t[-1]), float(end))
    # where a new value starts (NaN never equals itself: each NaN its own stretch, left out below)
    starts = np.r_[0, np.flatnonzero(y[1:] != y[:-1]) + 1]
    ends = np.r_[starts[1:], n]
    out: List[dict] = []
    for a, e in zip(starts.tolist(), ends.tolist()):
        v = float(y[a])
        if np.isfinite(v):
            key = str(int(v)) if v.is_integer() else str(v)
            out.append({"a": float(t[a]), "b": float(t[e]) if e < n else last_t, "label": labels.get(key, key), "v": v})
    return out


def _runs(mask: np.ndarray) -> List[Tuple[int, int]]:
    d = np.diff(np.r_[False, mask, False].astype(np.int8))
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def scan(name: str, t, y, discrete: bool) -> List[dict]:
    t, y = np.asarray(t, float), np.asarray(y, float)
    ok = np.isfinite(y)
    if ok.sum() < 20:
        return []
    dur = float(t[-1] - t[0]) if len(t) > 1 else 0.0
    yy = y[ok]
    lo, hi = float(yy.min()), float(yy.max())
    if hi == lo or discrete:
        return []
    dt = np.diff(t)
    pos = dt[dt > 0]
    # US-1: a stretch with no samples is a gap (gaps()), not a held value - the same value on both sides of it does
    # not join into one stretch, and the time without samples is not counted
    hole = np.r_[False, dt > max(20 * float(np.median(pos)), 0.5)] if len(pos) else np.zeros(len(t), dtype=bool)
    # NC-2: a sensor that froze (also a coarse one, that repeats its last reading often - and to the recording's very end)
    froze: List[dict] = [{"kind": "stuck", "signal": name, "a": g["a"], "b": g["b"], "value": g["value"], "score": g["b"] - g["a"],
                          "end": g["end"], **({"period": g["period"]} if g["period"] else {})} for g in frozen(t[ok], yy, hole[ok])]
    # only signals that normally move from sample to sample (a sensor, an actuator output): a held set
    # point, a stick at centre or a counter holding a value is normal, not a frozen sensor
    moving = np.diff(yy) != 0
    if moving.mean() < 0.8:
        return froze
    flags: List[dict] = list(froze)
    t0, t1 = float(t[0]), float(t[-1])
    inside = lambda a, b: a > t0 + 0.05 * dur and b < t1 - 0.05 * dur        # noqa: E731 - not the run's ends (ground, idle)
    # stuck: exactly the same value for max(2 s, 5% of the run), not at its limits (that is "saturated")
    same = np.r_[False, np.diff(y) == 0] & ok & ~hole
    for a, b in _runs(same):
        a0 = max(0, a - 1)
        # it holds until the sample that differs - or until its last sample before a hole
        ta, tb = float(t[a0]), float(t[b if b < len(t) and not hole[b] else b - 1])
        v = y[a0]
        # TM2 (spec ★ A5): rounding noise around zero (-2.1e-14) is a computed value at rest - a vertical speed in level
        # flight - not a frozen sensor; an exact value (0.0 included) a sensor holds still is
        at_rest = v != 0 and abs(v) <= 1e-9 * max(abs(lo), abs(hi))
        if tb - ta >= max(2.0, 0.05 * dur) and lo < v < hi and inside(ta, tb) and not at_rest and not any(
                g["a"] <= tb and g["b"] >= ta for g in froze):
            flags.append({"kind": "stuck", "signal": name, "a": ta, "b": tb, "value": float(v), "score": tb - ta})
    # saturated: flat at the very maximum / minimum (>= 0.3 s, >= 10 samples), rarely there (<= 10% of the run)
    for edge, kind in ((hi, "max"), (lo, "min")):
        at = ok & (y == edge)
        if at.mean() > 0.10:
            continue
        for a, b in _runs(at):
            ta, tb = float(t[a]), float(t[min(b, len(t) - 1)])
            if b - a >= 10 and tb - ta >= 0.3 and inside(ta, tb) and not turning(y, a, b, float(edge)):
                flags.append({"kind": "saturated", "signal": name, "a": ta, "b": tb, "value": float(edge), "edge": kind, "score": tb - ta})
    # spike: a few samples far from both sides (8x the usual sample-to-sample change), and back. 1.50: not only one
    # or two samples - a burst of up to a quarter of a second (16 samples at most) too: a pressure jumping for ten
    # samples was in no list. Each width w looks w samples to each side; a burst is one flag, from its start to its end.
    # FI 9: up to 32 samples (a quarter of a second at 128 Hz) - capped at 16, a 0.2 s burst at 100 Hz was missed.
    d = np.diff(yy)
    noise = float(np.median(np.abs(d - np.median(d)))) * 1.4826
    # (a spike is `far` from both sides: where the whole signal spans no more than that - plain noise - there is
    # none to find, and the passes over every width are not made; the answer is the same)
    if noise > 0 and len(yy) > 4 and (hi - lo) > 8 * noise + 0.02 * (hi - lo):
        idx = np.flatnonzero(ok)
        ys = yy
        tt = t[idx]
        step = float(np.median(np.diff(tt))) if len(tt) > 1 else 0.0
        widest = int(min(32, max(1, round(0.25 / step)))) if step > 0 else 1
        far = 8 * noise + 0.02 * (hi - lo)
        mark = np.zeros(len(ys), dtype=bool)
        size = np.zeros(len(ys))
        for w in sorted({x for x in (1, 2, 4, 8, 16, 32) if x <= widest} | {widest}):
            if 2 * w >= len(ys):
                break
            prev, nxt, mid = ys[:-2 * w], ys[2 * w:], ys[w:-w]
            jump = np.minimum(np.abs(mid - prev), np.abs(mid - nxt))
            h = (jump > far) & (np.abs(nxt - prev) < 4 * noise)
            mark[w:-w] |= h
            size[w:-w] = np.maximum(size[w:-w], np.where(h, jump, 0.0))
            # US-1: "back" on a signal that itself moves between the two sides (a 0.5 Hz ripple under a 4-sample spike):
            # the level w samples after is where the trend of the samples outside puts it - the step from before to
            # after less the two steps just outside is within the noise. A flat signal with a pulse is judged as above.
            if 4 * w < len(ys):
                p2, p1, m0, n1, n2 = ys[:-4 * w], ys[w:-3 * w], ys[2 * w:-2 * w], ys[3 * w:-w], ys[4 * w:]
                j2 = np.minimum(np.abs(m0 - p1), np.abs(m0 - n1))
                h2 = (j2 > far) & (np.abs((n1 - p1) - ((p1 - p2) + (n2 - n1))) < 4 * noise) & (np.abs(n1 - p1) < 0.25 * j2)
                mark[2 * w:-2 * w] |= h2
                size[2 * w:-2 * w] = np.maximum(size[2 * w:-2 * w], np.where(h2, j2, 0.0))
        # FI 9: the before / after test of one sample can fail by its noise alone (3 noise: one in ~300) and broke a
        # burst into pieces none of which leaves in one sample - a hole of one or two samples inside a burst is closed
        m = mark.copy()
        m[1:-1] |= mark[:-2] & mark[2:]
        m[1:-2] |= mark[:-3] & mark[3:]
        m[2:-1] |= mark[:-3] & mark[3:]
        mark = m
        n_flags = 0
        for a, b in _runs(mark):
            if b - a > widest or n_flags >= 5:
                continue
            # it leaves and comes back in one sample each (a glitch, a burst); a quick manoeuvre - an attitude
            # doublet - takes several samples to get there and is not one
            if a < 1 or b >= len(ys) or abs(ys[a] - ys[a - 1]) < far / 2 or abs(ys[b - 1] - ys[b]) < far / 2:
                continue
            # FI 9: and the samples just outside are the signal's own level, not the rest of a longer event
            if (abs(ys[a - 1] - np.median(ys[max(0, a - widest):a])) > far / 2
                    or abs(ys[b] - np.median(ys[b:b + widest])) > far / 2):
                continue
            k = a + int(np.argmax(size[a:b]))
            if not inside(float(tt[a]), float(tt[b - 1])):
                continue
            n_flags += 1
            flags.append({"kind": "spike", "signal": name, "a": float(tt[a]), "b": float(tt[b - 1]), "value": float(ys[k]),
                          "score": float(size[k] / noise)})
        flags += _dips(name, tt, ys, noise, far, widest, dur, inside)
    return flags


def still_running(t, y, at: float) -> Optional[bool]:
    """Does a signal that moved before `at` still move after it? None: it hardly moved before."""
    t, y = np.asarray(t, float), np.asarray(y, float)
    a, b = np.diff(y[t < at]), np.diff(y[t >= at])
    if len(a) < 20 or len(b) < 10 or np.mean(a != 0) < 0.8:
        return None
    return bool(np.mean(b != 0) > 0.5)


def turning(y: np.ndarray, a: int, b: int, edge: float, near: float = 0.0) -> bool:
    """A flat top that is only the resolution of the numbers: a slow swing written to 0.001 stands still at its own peak for
    two seconds, and no limit was reached. It leaves the top as a parabola does: over as many samples again as it stood
    there it is a few of its own smallest steps away - a signal held by a stop comes to it at the speed it was moving. The one rule for "a crest is not a limit": the recording's
    flags here (and what reads them: the line, the report's departures), and the share of the time at a stop in chain.py /
    chain_guid.py, which take a value `near` the end for the end - then that much stands for the resolution."""
    n = b - a
    side = np.r_[y[max(0, a - n):a], y[b:b + n]]
    side = side[np.isfinite(side)]
    d = np.abs(np.diff(y[max(0, a - 2 * n):b + 2 * n]))
    d = d[np.isfinite(d) & (d > 1e-9 * max(1.0, abs(edge)))]
    # half the flat is where one step is lost: twice as wide a parabola is 8 steps down at the far side, 3 / 2 of it 9 x half a step
    return bool(len(side) and len(d) and float(np.max(np.abs(side - edge))) <= 10.0 * max(float(np.min(d)), near))


def _dips(name: str, t: np.ndarray, y: np.ndarray, noise: float, far: float, widest: int, dur: float, inside) -> List[dict]:
    """WA-8: the level drops (or rises) in one or two samples, stays there longer than a spike, and comes back the same way
    to where it was - a pressure lost for a second in a quarter of an hour. At most a fiftieth of the recording long, and
    at most three of them: more is how the signal works (a pulse train), not an event. A manoeuvre takes its time to get
    there and back, and is none."""
    two = y[2:] - y[:-2]                                   # over two samples: an edge may catch one sample half way
    e = np.r_[0.0, two, 0.0]
    edge = np.flatnonzero(np.abs(e) > 1.3 * far)
    if not len(edge) or len(edge) > 400:
        return []
    most = max(0.02 * dur, 0.0)
    out: List[dict] = []
    k = 8                                                  # samples of each side that say its level
    i = 0
    while i < len(edge):
        a = int(edge[i])
        j = next((q for q in range(i + 1, len(edge)) if edge[q] - a > max(widest, 3)
                  and np.sign(e[edge[q]]) == -np.sign(e[a]) and t[edge[q]] - t[a] <= most), None)
        i += 1
        if j is None:
            continue
        b = int(edge[j])
        before, after, mid = y[max(0, a - k - 1):a - 1], y[b + 2:b + 2 + k], y[a + 2:b - 1]
        if len(before) < 4 or len(after) < 4 or len(mid) < 2 or not t[b] > t[a]:
            continue
        lb, la, lm = float(np.median(before)), float(np.median(after)), float(np.median(mid))
        depth = abs(lm - lb)
        # back where it was; away the whole time; each side quiet against the drop (not a stretch of a busy signal)
        if (abs(la - lb) > max(4 * noise, 0.1 * depth) or depth < 1.3 * far or np.min(np.abs(mid - lb)) < 0.5 * depth
                or max(np.ptp(before), np.ptp(after)) > 0.35 * depth or not inside(float(t[a]), float(t[b]))):
            continue
        w = y[a:b + 1]
        out.append({"kind": "dip", "signal": name, "a": float(t[a]), "b": float(t[b]), "value": float(w[int(np.argmax(np.abs(w - lb)))]),
                    "level": lb, "score": float(depth / noise)})
        i = j + 1
    return out if len(out) <= 3 else []


def gaps(t, name: str = "") -> List[dict]:
    t = np.asarray(t, float)
    if len(t) < 3:
        return []
    d = np.diff(t)
    pos = d[d > 0]
    if not len(pos):
        return []
    step = float(np.median(pos))
    out = []
    for i in np.flatnonzero(d > max(20 * step, 0.5)):
        out.append({"kind": "gap", "signal": name, "a": float(t[i]), "b": float(t[i + 1]), "score": float(d[i] / step)})
    return out


def together(flags: List[dict]) -> List[dict]:
    """NC-7: what happens in several signals at once is one event: a pressure and its flow lost for the same six seconds
    are one line to read, not two findings. Each flag gets `event`, the number of its event (flags of one kind that start
    and end together; a hole in the recording is one by itself)."""
    first: List[dict] = []
    for f in sorted(flags, key=lambda f: -f.get("score", 0)):
        d = max(f["b"] - f["a"], 0.0)
        k = next((i for i, g in enumerate(first) if g["kind"] == f["kind"] != "gap" and g["signal"] != f["signal"]
                  and abs(g["a"] - f["a"]) <= 0.15 * max(d, g["b"] - g["a"]) + 1e-9 + g["_step"]
                  and abs(g["b"] - f["b"]) <= 0.15 * max(d, g["b"] - g["a"]) + 1e-9 + g["_step"]), None)
        if k is None:
            k = len(first)
            first.append({**f, "_step": 3 * f.get("step", 0.0)})
        f["event"] = k
    for f in flags:
        f.pop("step", None)
    return flags


def rank(flags: List[dict]) -> List[dict]:
    """The strongest few, one per kind and signal within a second of each other."""
    flags = sorted(flags, key=lambda f: -f.get("score", 0))
    kept: List[dict] = []
    for f in flags:
        if any(k["kind"] == f["kind"] and k["signal"] == f["signal"] and abs(k["a"] - f["a"]) < 1.0 for k in kept):
            continue
        kept.append(f)
        if len(kept) >= MAX_FLAGS:
            break
    return sorted(kept, key=lambda f: f["a"])
