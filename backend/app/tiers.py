"""The order of what stands out in a recording (app/departures.py): by tier, not by one score (three advisers alike,
2026-12-25) - 1 an aim the run missed, 2 the navigation, 3 what did not follow its command or left its own level, 4 a limit
reached and samples missing. Inside a tier: the peak against the signal's own usual OUTSIDE the event; how long it lasted
only breaks a tie, so quiet minutes added to a recording change nothing.

A limit reached while something of a higher tier was off is said WITH it ("at the same time" - never why). It is of tier 3
where its own loop was over three times its usual while it stood there: then the limit was felt."""
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

AIM, NAVIGATION, TRACKING, LIMITS = 1, 2, 3, 4
FELT = 3.0                  # times its usual: the error of the loop while its actuator stood at the end
MOST = 10.0                 # of a size read off a text: past this it is a quieter usual, not a worse departure
LIMIT = ("stand", "saturated")
SENSOR = (*LIMIT, "missing", "gap", "stuck", "spike", "bias")
BROKE = ("stopped", "lost", "slowed", "odd", "held")     # what no longer answers its command: it leads the loops that left with it
SHORT = 2.0                 # s: what a hole or a frozen value is counted in - it has no peak, its length is its size

# which loops an actuator serves, by its name; one that says nothing serves them all
_SERVES = [(r"ail", r"roll|bank|(^|[._])p($|_)"), (r"elev(?!at)|\bele\b", r"pitch|theta|alt|height|climb|(^|[._])q($|_)"), (r"rud", r"yaw|heading|course|beta|(^|[._])r($|_)"),
           (r"thr|throttle", r"speed|vel|airspeed|alt|climb|rpm"), (r"steer", r"yaw|heading|course|steer")]


def tier(q: Dict[str, Any]) -> int:
    if q["aim"]:
        return AIM
    if q["kind"] in SENSOR or q["stage"] == "sensors" or q["kind"] == "check" and q.get("level") != "error":
        return LIMITS
    return NAVIGATION if q["stage"] == "navigation" else TRACKING


def _usual(e: np.ndarray, out: np.ndarray, level: float) -> float:
    """The middle of an error where nothing was off. A twentieth of the level it has to leave at the least: a simulation
    follows its command to the last digit, and that makes no departure a thousand times worse."""
    rest = e[~out] if (~out).any() else e
    rest = rest[np.isfinite(rest)]
    if not len(rest):
        return max(level / 20.0, 1e-12)
    return max(float(np.median(rest)), level / 20.0, 1e-12)


def _of_signal(m, q: Dict[str, Any]) -> Optional[float]:
    """A signal with no command: how far it went from its own middle, against how far it usually is."""
    if q["t0"] is None or not q["signals"]:
        return None
    raw = m.store.signal("%s/%s" % (m.rid, q["signals"][-1]))
    t, y = np.asarray(raw[0], dtype=np.float64), np.asarray(raw[1], dtype=np.float64)
    ok = np.isfinite(y)
    if not ok.all():                                     # (a long recording is not held twice)
        t, y = t[ok], y[ok]
    on = (t >= q["t0"] - 1e-9) & (t <= q["t1"] + 1e-9)
    if not on.any() or on.all():
        return None
    rest = y[~on]                                         # (one copy, worked in place: the order of its values does not matter)
    level = 0.05 * float(np.ptp(rest))
    mid = np.median(rest, overwrite_input=True)
    rest -= mid
    np.abs(rest, out=rest)
    usual = max(float(np.median(rest, overwrite_input=True)), level / 20.0, 1e-12)        # as _usual
    del rest
    return float(np.max(np.abs(y[on] - mid))) / usual


def _error(c: Dict[str, Any]) -> np.ndarray:
    """A channel's error at each point of the clock - not the largest of each step, which grows with the length of the recording."""
    return c["sampled"] if c.get("sampled") is not None else c["e"]


def weight(m, q: Dict[str, Any]) -> float:
    """The peak against the usual outside the event."""
    c = q.get("channel")
    if c is not None and q["t0"] is not None:
        g = np.linspace(m.t0, m.t1, len(c["e"]))
        on = (g >= q["t0"] - 1e-9) & (g <= q["t1"] + 1e-9)
        peak = float(c["e"][on].max()) if on.any() else float(c["level"])
        return peak / _usual(_error(c), on, float(c["level"]))
    if q["kind"] in ("missing", "gap", "stuck", *LIMIT) and q["t0"] is not None:
        return (q["t1"] - q["t0"]) / SHORT
    if q["kind"] in ("dip", "spike", "bound"):
        own = _of_signal(m, q)
        if own is not None:
            return own
    return min(MOST, float(q["times"]))


def _spans(q: Dict[str, Any]) -> List[Tuple[float, float]]:
    return q.get("spans") or ([(q["t0"], q["t1"])] if q["t0"] is not None else [])


def _serves(name: str, loop: str) -> bool:
    for act, axis in _SERVES:
        if re.search(act, name.lower()):
            return bool(re.search(axis, loop.lower()))
    return True


def _felt(m, q: Dict[str, Any], ch: Sequence[Dict[str, Any]]) -> Optional[Tuple[float, Dict[str, Any]]]:
    """(times over its usual, the loop): the loop of the actuator that was off most while it stood at the end."""
    best: Optional[Tuple[float, Dict[str, Any]]] = None
    for c in ch:
        if c["kind"] != "loop" or not _serves(q["signals"][0], c["signals"][-1]):
            continue
        g = np.linspace(m.t0, m.t1, len(c["e"]))
        on = np.zeros(len(g), dtype=bool)
        for a, b in _spans(q):
            on |= (g >= a) & (g <= b)
        if not on.any() or on.all():
            continue
        e = _error(c)
        k = float(np.nanmedian(e[on])) / _usual(e, on, float(c["level"]))
        if best is None or k > best[0]:
            best = (k, c)
    return best


def _last(q: Dict[str, Any]) -> bool:
    return q["tier"] == TRACKING and q["kind"] in ("dip", "bound", "check") or q["kind"] == "spike"


def _ranked(items: Sequence[Dict[str, Any]], first: Sequence[str] = ()) -> List[Dict[str, Any]]:
    """By tier; inside it what has a command and left it before what only left its own level, a glitch of a sample or two after
    what lasted; then by weight - and within a tenth of each other (a peak is no more exact than that) the longer first.
    `first`: kinds that stand before their whole tier."""
    long = lambda q: (q["t1"] or 0.0) - (q["t0"] or 0.0)                                              # noqa: E731
    left = sorted(items, key=lambda q: (q["tier"], q["kind"] not in first, _last(q), -q["weight"]))
    out: List[Dict[str, Any]] = []
    while left:
        a = left[0]
        k = 1
        while k < len(left) and (left[k]["tier"], left[k]["kind"] in first, _last(left[k])) == (a["tier"], a["kind"] in first, _last(a)) and left[k]["weight"] >= 0.9 * a["weight"]:
            k += 1
        out += sorted(left[:k], key=lambda q: -long(q))
        left = left[k:]
    return out


def order(m, items: List[Dict[str, Any]], moment: Callable[[List[Dict[str, Any]]], List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """The items in their order, each with `tier`, `weight` and what was off `with` it; `moment`: departures of one stretch
    made one."""
    for q in items:
        q["tier"], q["weight"] = tier(q), weight(m, q)
    limits = [q for q in items if q["kind"] in LIMIT and q["t0"] is not None]
    if limits:
        from app.run_gaps import channels
        ch = channels(m.store, m.rid)[1]
        for q in limits:
            felt = _felt(m, q, ch)
            q["loop"] = felt[1]["signals"][-1] if felt else None
            if felt and felt[0] > FELT:
                q["tier"], q["weight"] = TRACKING, felt[0]
    out = moment(_ranked([q for q in items if not any(q is x for x in limits)], BROKE))
    for q in out:
        q["weight"] = max([q["weight"], *(x["weight"] for x in q["with"] if q["kind"] in BROKE and x["tier"] == q["tier"])])
    alone = []
    for q in _ranked(limits):
        over = [x for x in out if x["t0"] is not None and any(min(b, x["t1"]) - max(a, x["t0"]) >= 0 for a, b in _spans(q))
                and (x["tier"] < q["tier"] or q["loop"] in x["signals"])]
        # a limit that was felt is an item of its own - unless its own loop's departure is: that one leads
        host = next((x for x in over if q["loop"] in x["signals"]), None) or (over[0] if over and q["tier"] == LIMITS else None)
        if host is not None:
            # (a second reading of a signal that is in it already says nothing new)
            if not set(q["signals"]) & {n for x in [host, *host["with"]] for n in x["signals"]}:
                host["with"].append(q)
        else:
            alone.append({**q, "with": []})
    return _ranked(out + alone)
