"""Where a signal is not recorded because the state says its source is off: a guidance command in MANUAL, a loop's error while
the loop is disengaged. Its missing stretches are then the stretches of those states - all of them, edge to edge - and that is
how the machine works, not lost samples: said once, never a finding.

One rule for any recording: nothing here knows a mode's name. A sensor is never excused (its loss may be what changed the
mode: GPS lost -> dead reckoning), nor a signal that is there in some stretch of the same state."""
import re
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

State = Tuple[np.ndarray, np.ndarray, Dict[int, str]]    # times, codes, the codes' words
# a signal that measures the world: by its first word (the list of svcore/gaps.py's chain) or its class as an object
_SENSOR = re.compile(r"^(?:gps|gnss|imu|gyro|acc(?:el)?|baro|mag|airspeed|sensors?|ubx|gga|rmc|lidar|radar|rangefinder)\d*$", re.I)


def is_sensor(name: str) -> bool:
    from svcore.objects import classify
    first = re.split(r"[./\[ ]", name)[0]
    return bool(_SENSOR.match(first)) or classify(first.lower())["cls"] == "receiver"


def off_states(t: np.ndarray, y: np.ndarray, states: Sequence[State]) -> Optional[List[str]]:
    """The states in which y is empty from edge to edge and in every stretch of them; None: its holes are holes."""
    full = np.isfinite(y)
    good = np.flatnonzero(full)
    if len(good) < 2 or len(t) < 3 or len(good) == good[-1] - good[0] + 1:
        return None
    d = np.diff(np.r_[False, ~full, False].astype(np.int8))
    holes = [(a, b) for a, b in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)) if a > good[0] and b <= good[-1]]
    if len(holes) > 200:                                  # a slower signal's empty cells
        return None
    tol = 2.5 * float(np.median(np.diff(t)))
    spans = [(float(t[a]), float(t[b])) for a, b in holes]       # the first empty sample, the first full one after
    for ts, code, words in states:
        cut = np.flatnonzero(np.diff(code) != 0) + 1
        if not len(cut) or len(cut) > 2000:
            continue
        a = np.r_[ts[0], ts[cut]]
        b = np.r_[ts[cut], ts[-1]]
        c = code[np.r_[0, cut]]
        near = ts[cut]
        if not all(np.min(np.abs(near - t0)) <= tol and np.min(np.abs(near - t1)) <= tol for t0, t1 in spans):
            continue
        inside = np.zeros(len(a), dtype=bool)
        for t0, t1 in spans:
            inside |= (a >= t0 - tol) & (b <= t1 + tol)
        off = list(dict.fromkeys(c[inside].tolist()))
        # every stretch of these states, inside the time the signal is there at all, is empty
        live = (b > float(t[good[0]]) + tol) & (a < float(t[good[-1]]) - tol)
        if off and not np.any(np.isin(c, off) & live & ~inside):
            return [words.get(int(x), str(int(x))) for x in off]
    return None


def states_of(run) -> List[State]:
    """The recording's text-valued states, on the time as shown."""
    shift = float(getattr(run, "time_offset", 0.0) or 0.0)
    out = []
    for s in run.signals.values():
        if getattr(s, "labels", None):
            t = s.time if s.time is not None else run.time
            if t is not None and len(t) == len(s.data):
                out.append((np.asarray(t, dtype=np.float64) + float(getattr(s, "time_offset", 0.0) or 0.0) + shift, np.asarray(s.data), s.labels))
    return out


def off_in(run) -> Dict[str, List[str]]:
    """{signal: the states it is not recorded in} of a recording - its commands and what is computed, never a sensor."""
    states = states_of(run)
    out: Dict[str, List[str]] = {}
    if not states:
        return out
    shift = float(getattr(run, "time_offset", 0.0) or 0.0)
    for n, s in run.signals.items():
        if getattr(s, "labels", None) or not getattr(s, "loaded", True) or np.asarray(s.data).dtype.kind != "f" or is_sensor(n):
            continue
        t = s.time if s.time is not None else run.time
        if t is None or len(t) != len(s.data):
            continue
        got = off_states(np.asarray(t, dtype=np.float64) + float(getattr(s, "time_offset", 0.0) or 0.0) + shift, np.asarray(s.data), states)
        if got:
            out[n] = got
    return out

