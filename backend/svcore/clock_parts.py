"""Where a column rises like a clock (owner, 2026-12-31): a clock that was reset and rose again, or "just a column
whose values jump, and then there is a stretch where time rises continuously". The parts are the STRETCHES THAT RISE
WITH A STEADY STEP (rows in the FILE's order, before any sort); what lies between them belongs to no part. `find`
says where, `arrange` reads the file that way: one stretch, all of them one after the other, or a counter that wrapped
unwrapped into one rising clock.

A stretch: the clock rises (repeats, missing samples, a pause and a few samples out of place allowed), at least ten
samples, and its step is the same along it - a sine or a speed chosen by mistake is no clock.

The import settings that say how a file was read (saved with a session):
  part_rows   [[first row, row after the last or None = to the end], ...] - the stretches
  segment     which of them this recording is (0 = the first)
  part_join   all of them, one after the other, with a state signal numbering them
  part_signal the name of that signal and of the word in a part's name ("part" / "קטע")
  time_unwrap the counter's size (65536, 2^32, a day) when the clock is one that wraps
  time_part   asked for by number (1 = the first) or "row" (a script, the command line): resolved into the above"""
import bisect
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

KEYS = ("part_rows", "segment", "part_join", "part_signal", "time_unwrap", "time_part")
MIN_PART = 10       # samples: a shorter stretch is no part
MOST = 30           # parts offered: the longest
LISTED = 1000       # parts told: the longest (an angle that goes round has thousands)
WHOLE = 0.98        # of the samples: what rises between falls and holds so much is the clock, whatever its step
JUMP = 5            # times the usual step: a step this big ends a stretch (two stretches of one step are joined again)
FAR = 3             # times the usual step: out of place by no more is sorted in, by more is left out
LOOK = 10           # samples: what may be taken in at a stretch's edge (twice it between two halves of one)
STEADY = 1.5        # the mean step of every quarter of a stretch is within this factor of the whole's
WRAPS = (65536.0, 4294967296.0, 86400.0, 86400000.0)        # a 16 / 32 bit counter; a time of day (s, ms)
PICTURE = 300       # buckets of the small picture (the lowest and highest of each: no point left out)


class ClockError(ValueError):
    """A part was asked of a file that has no such part."""


def asked(settings: Optional[dict]) -> bool:
    """Do these import settings read the file by its clock's parts?"""
    s = settings or {}
    return bool(s.get("part_rows") or s.get("part_join") or s.get("time_unwrap") or s.get("time_part") is not None)


def settings_of(settings: Optional[dict]) -> Dict[str, Any]:
    """The part settings of an import, those that say something (segment alone is OR-S7c's: the CSV loader's)."""
    s = settings or {}
    return {k: s[k] for k in KEYS if s.get(k) not in (None, False, "")} if asked(s) else {}


def kept(settings: Optional[dict]) -> Dict[str, Any]:
    """How the open file's clock is read: `settings_of`, or the lone `segment` of a session up to 1.65.1."""
    k = (settings or {}).get("segment")
    return settings_of(settings) or ({"segment": k} if k is not None else {})


def _median_step(d: np.ndarray) -> float:
    pos = d[d > 0]
    return float(np.median(pos)) if len(pos) else 0.0


def _flats(d: np.ndarray) -> np.ndarray:
    """The differences inside a flat too long to be a clock's repeats (a column that stood still)."""
    edge = np.flatnonzero(np.diff(np.r_[False, d == 0, False].astype(np.int8)))
    runs = edge[1::2] - edge[::2]
    limit = max(LOOK, 4 * float(np.median(runs))) if len(runs) >= 5 else LOOK
    out = np.zeros(len(d), bool)
    for a, b in zip(edge[::2][runs > limit], edge[1::2][runs > limit]):
        out[a:b] = True
    return out


def _runs(breaks: np.ndarray, lo: int, hi: int):
    """(first, after the last) of the stretches of samples lo..hi of MIN_PART or more, cut where `breaks` says."""
    at = np.r_[lo, lo + np.flatnonzero(breaks) + 1, hi]
    keep = np.flatnonzero(np.diff(at) >= MIN_PART)
    return zip(at[keep].tolist(), at[keep + 1].tolist())


def _pieces(v: np.ndarray, d: np.ndarray) -> List[Tuple[int, int, float]]:
    """(first, after the last, usual step) of every run that only rises, with no jump."""
    out: List[Tuple[int, int, float]] = []
    for a, b in _runs((d < 0) | _flats(d), 0, len(v)):
        inner = d[a:b - 1]
        step = _median_step(inner)
        if step > 0:
            out.extend((c, e, _median_step(d[c:e - 1]) or step) for c, e in _runs(inner > JUMP * step, a, b))
    return out


def _joined(v: np.ndarray, pieces) -> List[Tuple[int, int, float]]:
    """Pieces of one stretch put together again: a few samples out of place, or a pause, between them."""
    out: List[Tuple[int, int, float]] = []
    for a, b, s in pieces:
        if out:
            p, q, r = out[-1]
            if a - q <= 2 * LOOK and v[a] >= v[q - 1] - FAR * r and max(r, s) <= 2 * min(r, s):
                out[-1] = (p, b, r if q - p >= b - a else s)
                continue
        out.append((a, b, s))
    return out


def _stretches(v: np.ndarray, d: np.ndarray) -> List[Tuple[int, int, float]]:
    """(first, after the last, usual step) of what rises like a clock. A clock may change its rate or miss a while: steady
    pieces with no fall between them are one stretch. A clock with no usual step at all (a variable-step solver's) has no
    steady pieces: when what rises between the falls holds nearly every sample, those are the stretches."""
    steady: List[Tuple[int, int, float]] = []
    for a, b, s in _grown(v, _joined(v, _pieces(v, d))):
        if not _steady(v[a:b], s):
            continue
        if steady and steady[-1][1] == a and v[a] >= v[a - 1]:
            p, _q, r = steady[-1]
            steady[-1] = (p, b, r if a - p >= b - a else s)
        else:
            steady.append((a, b, s))
    if sum(b - a for a, b, _s in steady) >= WHOLE * len(v):
        return steady
    runs = [(a, b, _median_step(d[a:b - 1])) for a, b in _runs((d < 0) | _flats(d), 0, len(v))]
    if sum(b - a for a, b, _s in runs) >= WHOLE * len(v) and all(s > 0 for _a, _b, s in runs):
        return _joined(v, runs)
    return steady


def _grown(v: np.ndarray, parts) -> List[Tuple[int, int, float]]:
    """Each stretch takes the samples beside it that are nearly where it would have them."""
    out: List[Tuple[int, int, float]] = []
    for k, (a, b, s) in enumerate(parts):
        low = out[-1][1] if out else 0
        high = parts[k + 1][0] if k + 1 < len(parts) else len(v)
        first, last = a, b
        while a > max(low, first - LOOK) and abs(v[a - 1] - (v[first] - (first - a + 1) * s)) <= JUMP * s:
            a -= 1
        while b < min(high, last + LOOK) and abs(v[b] - (v[last - 1] + (b - last + 1) * s)) <= JUMP * s:
            b += 1
        out.append((a, b, s))
    return out


def _steady(v: np.ndarray, s: float) -> bool:
    """Is the step the same along the stretch? Quarter by quarter (halves of a short one)."""
    if len(np.unique(v[:: max(1, len(v) // 1000)])) < 5:
        return False
    d = np.clip(np.diff(v), 0, JUMP * s)
    whole = float(d.mean())
    return all(whole / STEADY <= float(q.mean()) <= whole * STEADY
               for q in np.array_split(d, 4 if len(d) >= 12 else 2))


def _rising(v: np.ndarray) -> np.ndarray:
    """What rises inside one stretch, as places in `v` in their new order: the longest rising run of samples; the
    others are sorted in where they are nearly in their place and left out where they are not."""
    if not np.any(np.diff(v) < 0):
        return np.arange(len(v))
    tails: List[float] = []
    at: List[int] = []
    back = [-1] * len(v)
    for i, x in enumerate(v.tolist()):
        k = bisect.bisect_right(tails, x)
        back[i] = at[k - 1] if k else -1
        if k == len(tails):
            tails.append(x)
            at.append(i)
        else:
            tails[k], at[k] = x, i
    chain = []
    i = at[-1]
    while i >= 0:
        chain.append(i)
        i = back[i]
    places = np.array(chain[::-1])
    up = v[places]
    step = _median_step(np.diff(up))
    # an end of the run that only jumps into it is no part of it
    jumps = np.flatnonzero(np.diff(up) > 2 * JUMP * step)
    head = jumps[jumps < LOOK]
    lo = int(head.max()) + 1 if len(head) else 0
    tail = jumps[jumps >= max(lo, len(up) - 1 - LOOK)]
    places = places[lo: int(tail.min()) + 1 if len(tail) else len(up)]
    up = v[places]
    near = np.searchsorted(places, np.arange(len(v)))
    before = np.where(near > 0, up[np.maximum(near - 1, 0)], up[0] - step)
    after = np.where(near < len(up), up[np.minimum(near, len(up) - 1)], up[-1] + step)
    ok = (v >= before - FAR * step) & (v <= after + FAR * step)
    ok[places] = True
    rows = np.flatnonzero(ok)
    return rows[np.argsort(v[rows], kind="stable")]


def _wrap_of(v: np.ndarray, parts, step: float) -> float:
    """The counter's size when every new start is a wrap of it: from just under it to just over 0, nothing else."""
    if len(parts) < 2 or parts[0][0] != 0 or parts[-1][1] != len(v) or any(q[0] - p[1] > 2 for p, q in zip(parts, parts[1:])):
        return 0.0
    top, bottom = float(v.max()), float(v.min())
    for w in WRAPS:
        near = max(20 * step, 60.0 * (w / 86400.0) if w in (86400.0, 86400000.0) else 0.0)
        if bottom >= 0 and top <= w and all(v[a - 3:a].max() >= w - near and v[a:a + 3].min() <= near for a, _b, _s in parts[1:]):
            return w
    return 0.0


def picture(t: np.ndarray) -> List[List[float]]:
    """[row, value] points of the clock against the row: every bucket's lowest and highest."""
    n = len(t)
    fin = np.flatnonzero(np.isfinite(t))
    if n <= 2 * PICTURE:
        return [[int(i), float(t[i])] for i in fin]
    out: List[List[float]] = []
    edges = np.linspace(0, len(fin), PICTURE + 1).astype(np.int64)
    for a, b in zip(edges[:-1], edges[1:]):
        if b <= a:
            continue
        rows = fin[a:b]
        v = t[rows]
        for i in sorted({int(v.argmin()), int(v.argmax()), 0, len(v) - 1}):
            out.append([int(rows[i]), float(v[i])])
    return out


def _spans(spans, n: int) -> List[Tuple[int, int]]:
    out = []
    for a, b in spans:
        a, b = max(0, int(a)), n if b is None else min(n, int(b))
        if b > a:
            out.append((a, b))
    return out


def _stats(t: np.ndarray, spans: Sequence[Sequence[Optional[int]]]) -> List[dict]:
    out: List[Dict[str, Any]] = []
    for a, b in _spans(spans, len(t)):
        v = t[a:b]
        v = v[np.isfinite(v)]
        if not len(v):
            continue
        up = v[_rising(v)]
        out.append({"rows": [a, b], "start": float(up[0]), "length": float(up[-1] - up[0]), "n": int(len(up)),
                    "left": int(len(v) - len(up)), "offered": True})
    for p in out:
        p["offered"] = p["n"] > 1                  # (nothing rises in it: no time)
    if len(out) > MOST:
        keep = set(sorted(range(len(out)), key=lambda i: -out[i]["n"])[:MOST])
        for i, p in enumerate(out):
            p["offered"] = p["offered"] and i in keep
    return out


def find(values, spans: Optional[Sequence[Sequence[Optional[int]]]] = None) -> Optional[dict]:
    """The stretches of this column that rise like a clock. None when there is nothing to say: it rises as one
    stretch, all of it. With `spans` (the person's own marks) those are the stretches, measured."""
    t = np.asarray(values, dtype=np.float64)
    fin = np.flatnonzero(np.isfinite(t))
    if len(fin) < 3:
        return None
    v = t[fin]
    d = np.diff(v)
    back = int(np.sum(d < 0))
    if spans is None and not back and v[0] != v[-1] and not _flats(d).any():
        return None                             # it only rises: a clock, however uneven its step
    found = _stretches(v, d)
    step, wrap = _median_step(d), 0.0
    if found:
        step = _median_step(np.concatenate([d[a:b - 1] for a, b, _s in found]))
    more = 0
    if spans is None:
        wrap = _wrap_of(v, found, step)
        if len(found) > LISTED:
            more = len(found) - LISTED
            found = sorted(sorted(found, key=lambda p: p[0] - p[1])[:LISTED])
        if not found and not back and v[0] != v[-1]:
            return None
        parts = _stats(t, [[int(fin[a]), None if b == len(v) else int(fin[b - 1]) + 1] for a, b, _s in found])
        if len(parts) == 1 and parts[0]["n"] == len(fin):
            return None
    else:
        parts = _stats(t, spans)
    return {"rows": int(len(t)), "total": int(len(fin)), "step": step, "back": back, "wrap": wrap, "more": more,
            "restarts": sum(1 for p, q in zip(parts, parts[1:]) if q["start"] < p["start"] + p["length"]),
            "inside": int(sum(p["n"] for p in parts)), "parts": parts, "picture": picture(t)}


def arrange(values, settings: Optional[dict]) -> Optional[dict]:
    """Read the clock as the settings say. None: they say nothing of parts. Else {"rows": the file's rows to keep, in
    their new order, "time": their times, "shift": what was added to each one's own time, "part": the number of each (part_join) or None, "settings": what to keep in
    the import settings, "report": what to say}."""
    s = dict(settings or {})
    if not asked(s):
        return None
    t = np.asarray(values, dtype=np.float64)
    name = str(s.get("part_signal") or "part")
    out: Dict[str, Any] = {"part": None}
    report: Dict[str, Any] = {}
    keep: Dict[str, Any] = {"part_signal": name}
    if s.get("time_part") is not None and not s.get("part_rows") and not s.get("time_unwrap"):
        got = find(t)
        parts = [p["rows"] for p in got["parts"]] if got else []
        if not got or not parts:
            raise ClockError("The time of this file does not start again: it has no parts. Open it without a part.")
        if str(s["time_part"]) == "row":
            s["part_join"] = True
        else:
            try:
                k = int(s["time_part"]) - 1
            except (TypeError, ValueError):
                k = -1
            if not 0 <= k < len(parts):
                raise ClockError(f"This file's time has {len(parts)} part(s): ask for 1 to {len(parts)}, or \"row\" "
                                 "for all of them one after the other.")
            s["segment"] = k
        s["part_rows"] = [[a, None if b == got["rows"] else b] for a, b in parts]
    if s.get("time_unwrap"):
        w = float(s["time_unwrap"])
        rows = np.flatnonzero(np.isfinite(t))
        v = t[rows]
        # a turn begins where a stretch does (a lone 0 in the middle of one is no turn)
        starts = [a for a, _b, _s in _stretches(v, np.diff(v))[1:] if v[max(0, a - 3):a].max() - v[a:a + 3].min() > w / 2]
        turn = np.zeros(len(v))
        turn[starts] = 1
        turn = np.cumsum(turn)
        for a in starts:                                      # out of order just where it wraps: the other side's
            i = np.arange(max(0, a - LOOK), min(len(v), a + LOOK))
            turn[i[(i < a) & (v[i] < w * 0.25)]] += 1
            turn[i[(i >= a) & (v[i] > w * 0.75)]] -= 1
        v = v + w * turn
        use = _rising(v) if len(v) else np.arange(0)
        out.update(rows=rows[use], time=v[use], shift=w * turn[use], settings={"time_unwrap": w})
        out["report"] = {"unwrapped": len(starts), **({"notRising": len(v) - len(use)} if len(use) < len(v) else {})}
        return out
    spans = _spans(s.get("part_rows") or [], len(t))
    if not spans:
        raise ClockError("The parts of this file are not there any more (it has fewer rows): read the whole file again.")
    keep["part_rows"] = [list(x) for x in s["part_rows"]]
    pieces = []
    falls = left = 0
    most = 0.0
    for a, b in spans:
        rows = a + np.flatnonzero(np.isfinite(t[a:b]))
        use = _rising(t[rows]) if len(rows) else rows
        left += len(rows) - len(use)
        falls += int(np.sum(np.diff(use) < 0))                # a few out of order inside: sorted, and said
        if len(use) > 1:
            most = max(most, float(-np.diff(t[rows[np.sort(use)]]).min()))
        pieces.append((rows[use], t[rows[use]]))
    if falls:
        report.update(sorted=True, timeFalls=falls, largestFall=most)
    if left:
        report["notRising"] = int(left)
    if s.get("part_join"):
        d = np.concatenate([np.diff(v) for _r, v in pieces])
        step = float(np.median(d[d > 0])) if np.any(d > 0) else 1.0
        times, end = [], None
        for _rows, v in pieces:
            if len(v):
                v = v if end is None else v - v[0] + end + step
                end = float(v[-1])
            times.append(v)
        out.update(rows=np.concatenate([r for r, _v in pieces]), time=np.concatenate(times),
                   part=np.concatenate([np.full(len(r), k + 1.0) for k, (r, _v) in enumerate(pieces)]))
        keep["part_join"] = True
        report["joinedParts"] = [len(pieces), step]
    else:
        k = max(0, int(s.get("segment") or 0))
        if k >= len(pieces) or len(pieces[k][0]) < 2:          # (another part in its place would pass for it)
            raise ClockError(f"Part {k + 1} of this file cannot be read: the file has fewer rows than it had, or nothing "
                             "rises in that part. Read the whole file again (Time axis...), or choose another part.")
        out.update(rows=pieces[k][0], time=pieces[k][1])
        keep["segment"] = k
        report["segment"] = [k, len(pieces)]
    out.update(settings=keep, report=report, shift=out["time"] - t[out["rows"]])
    return out


def own_time(own, read: Dict[str, Any]) -> np.ndarray:
    """The time of a signal that has its own (its rows already cut as `read` says), on the axis `read` made: moved with
    the file's clock when it starts again where that does; a clock that ran on through it is right as it is."""
    t, shift = np.asarray(own, dtype=np.float64), read["shift"]
    at = np.flatnonzero(np.abs(np.diff(shift)) > 0.5 * _median_step(np.diff(read["time"]))) + 1     # (not its rounding)
    fin = np.flatnonzero(np.isfinite(t))
    if not len(at) or not len(fin):
        return t + shift
    k = np.searchsorted(fin, at)                            # the first of its samples after each new start
    k = k[(k > 0) & (k < len(fin))]
    falls = np.count_nonzero(t[fin[k]] < t[fin[k - 1]])
    return t + shift if 2 * falls > len(k) else t


def free_name(name: str, taken) -> str:
    """`name`, or name_2... when the file has a column of that name."""
    out, k = name, 2
    while out in taken:
        out, k = f"{name}_{k}", k + 1
    return out
