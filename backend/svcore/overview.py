"""The overview strip of a run (investigation spec, step 7): its phases and automatic flags - places
worth a look, not faults. Conservative on purpose: a strip full of flags would be ignored.

  stuck       a signal that moves elsewhere holds one exact value for a long stretch (a frozen sensor) - also one that
              froze and stayed so to the recording's end, or repeats one short pattern (svcore/frozen.py);
  saturated   a signal sits flat at its own maximum or minimum (an actuator at its limit);
  gap         the recording has no samples for much longer than its usual step;
  dip         it leaves its own local movement, stays away a while and comes back (a pressure lost for a second);
  spike       the same, a glitch or a burst of a quarter of a second at most (both: svcore/stands_out.py).
"""
import re
from typing import Dict, List, Optional, Tuple

import numpy as np

from svcore import stands_out
from svcore.frozen import frozen
from svcore.holes import holes, usual_step

PHASE_NAMES = re.compile(r"(^|[._ ])(mode|flight_?mode|phase|state|stage|fm)$", re.I)
MAX_FLAGS = 30
FLAGS_ALIKE = 5             # of one thing that came again and again: marks enough, the count is said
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
    every = bool(ok.all())                               # (a long recording is not held twice)
    if ok.sum() < 20:
        return []
    dur = float(t[-1] - t[0]) if len(t) > 1 else 0.0
    yy = y if every else y[ok]
    lo, hi = float(yy.min()), float(yy.max())
    if hi == lo or discrete:
        return []
    # US-1: a stretch with no samples is a gap (gaps()), not a held value - the same value on both sides of it does
    # not join into one stretch, and the time without samples is not counted
    hole = np.zeros(len(t), dtype=bool)
    ends = [g["b"] for g in gaps(t)]
    for a, b in zip(np.searchsorted(t, ends, "left"), np.searchsorted(t, ends, "right")):
        hole[a:b] = True
    tk, hk = (t, hole) if every else (t[ok], hole[ok])
    # NC-2: a sensor that froze (also a coarse one, that repeats its last reading often - and to the recording's very end)
    froze: List[dict] = [{"kind": "stuck", "signal": name, "a": g["a"], "b": g["b"], "value": g["value"], "score": g["b"] - g["a"],
                          "end": g["end"], **({"period": g["period"]} if g["period"] else {})} for g in frozen(tk, yy, hk)]
    # only signals that normally move from sample to sample (a sensor, an actuator output): a held set
    # point, a stick at centre or a counter holding a value is normal, not a frozen sensor
    moving = yy[1:] != yy[:-1]
    if moving.mean() < 0.8:
        return froze
    flags: List[dict] = list(froze)
    t0, t1 = float(t[0]), float(t[-1])
    inside = lambda a, b: a > t0 + 0.05 * dur and b < t1 - 0.05 * dur        # noqa: E731 - not the run's ends (ground, idle)
    # stuck: exactly the same value for max(2 s, 5% of the run), not at its limits (that is "saturated")
    same = np.zeros(len(y), dtype=bool)
    same[1:] = y[1:] == y[:-1]
    same &= ok
    same[hole] = False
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
    del ok, hole, hk, moving, same                        # (the finder works on the signal: what was read above is not kept beside it)
    return flags + _away(name, tk, yy, inside)


def _away(name: str, t: np.ndarray, y: np.ndarray, inside) -> List[dict]:
    """What left the signal's own local movement and came back (svcore/stands_out.py): a `spike` when it is a glitch or a
    burst (a quarter of a second at most), else a `dip`. `value`: the sample farthest from the level it left. Of what came more
    than once - whatever the size of each - every flag says how often (`times`), the farthest it went (`most`), when the first was
    (`first`), and whether that is surely all of them (`sure`). At most five are flags. `between`: it goes between two levels it works at."""
    if len(t) < 2 or np.count_nonzero(t[1:] > t[:-1]) < 0.5 * len(t):
        return []                                            # a table of runs: its rows are no moments, and nothing jumps between them
    step = usual_step(t)
    far = np.flatnonzero(np.diff(t) > max(8 * step, 0.5)) + 1 if step > 0 else np.zeros(0, int)
    found = [{**e, "j": min(e["j"], len(y) - 1)} for e in stands_out.events(y, far)]                        # the strongest first
    every: Dict[str, List[dict]] = {"spike": [], "dip": []}
    works: List[dict] = []
    for one in dict.fromkeys(e["of"] for e in found):
        like = [e for e in found if e["of"] == one]
        if not any(inside(float(t[e["i"]]), float(t[e["j"]])) for e in like):
            continue
        mid = sorted(like, key=lambda e: e["j"] - e["i"])[len(like) // 2]
        brief = mid["j"] - mid["i"] < 32 and (mid["j"] == mid["i"] or float(t[mid["j"]] - t[mid["i"]]) <= 0.25)
        for e in like:
            i, j = e["i"], e["j"]
            sharp = i > 0 and abs(y[i] - y[i - 1]) >= 0.6 * e["step"]
            w = max(8, (j - i) // 4)                         # (one that ramped in: its level is what it was before the way there)
            before = y[max(0, i - 9):max(1, i - 1)] if sharp else y[max(0, i - 3 * w):max(1, i - w)]
            level = float(np.median(before)) if len(before) else float(y[0])
            k = i + int(np.argmax(np.abs(y[i:j + 1] - level)))
            if abs(y[j] - y[i]) > e["step"]:                 # it goes on moving inside: where it jumped to is what is said
                k = i
            end = j if brief or j + 1 >= len(t) else j + 1            # (a dip lasts until the sample that is back)
            f = {"kind": "spike" if brief else "dip", "signal": name, "a": float(t[i]), "b": float(t[end]), "value": float(y[k]), "level": level, "score": e["z"]}
            if "works" in e:
                works.append({**f, "kind": "between", "value": float(np.median(y[i:j + 1])), "times": e["times"]})
                break
            every[f["kind"]].append({**f, "_times": e["times"], "_of": one, "_step": e["step"], "_sure": e["sure"]})
    out: List[dict] = []
    for got in every.values():
        got.sort(key=lambda f: f["a"])
        times = max([len(got), *(f["_times"] for f in got)])      # what was found, or what the jumps of one size say where that is more
        few = got[:FLAGS_ALIKE]
        top = max(got, key=lambda f: f["_step"], default=None)
        if top is not None and top["_step"] * stands_out.LIKE > max(f["_step"] for f in few):
            few = [*few[:-1], top]                           # (the farthest is a flag, wherever it is)
        if times > 1 and top is not None:
            most = max(got, key=lambda f: abs(f["value"] - f["level"]))
            more = {"times": times, "most": most["value"], "first": got[0]["a"], "sure": bool(times == len(got) and all(f["_sure"] for f in got))}
            few = [{**f, **more} for f in few]
        out += [{k: v for k, v in f.items() if not k.startswith("_")} for f in few]
    return sorted(out + works, key=lambda f: f["a"])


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


def gaps(t, name: str = "") -> List[dict]:
    """The pictures' own holes (svcore/holes.py), those of half a second and more."""
    t = np.asarray(t, float)
    found = [(a, b) for a, b in holes(t) if b - a > 0.5]
    step = usual_step(t) if found and len(t) > 2 else 0.0
    return [{"kind": "gap", "signal": name, "a": float(a), "b": float(b), "score": float((b - a) / step)} for a, b in found]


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
