"""A clock that starts again (owner, 2026-12-31): a column that rose, was reset and rose again - several stretches in
one file. `find` says where (rows in the FILE's order, before any sort), `arrange` reads the file that way: one part,
the parts one after the other, or a counter that wrapped unwrapped into one rising clock.

What is a new part: the clock falls by much more than its usual step and then rises on from there. A sample or a few
out of order (the clock comes back) is a disorder of the clock, sorted and said as before. A stretch that falls sample
by sample (a triangle) is no part: left out and counted.

The import settings that say how a file was read (saved with a session):
  part_rows   [[first row, row after the last or None = to the end], ...] - the parts
  segment     which of them this recording is (0 = the first)
  part_join   all of them, one after the other, with a state signal numbering them
  part_signal the name of that signal and of the word in a part's name ("part" / "קטע")
  time_unwrap the counter's size (65536, 2^32, a day) when the clock is one that wraps
  time_part   asked for by number (1 = the first) or "row" (a script, the command line): resolved into the above"""
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

KEYS = ("part_rows", "segment", "part_join", "part_signal", "time_unwrap", "time_part")
MIN_PART = 10       # samples: a shorter piece is said, not offered
MOST = 30           # parts offered: the longest
FAR = 10            # times the usual step: a fall this big is no jitter
FALL_RUN = 5        # backward steps in a row: a stretch that really falls
LOOK = 10           # samples after a fall: back to where it was within these is a disorder, not a new part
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


def _falling(d: np.ndarray, far: float) -> List[Tuple[int, int]]:
    """Stretches that fall sample by sample, as (first difference, after the last) over `d`."""
    down = d <= 0
    edge = np.flatnonzero(np.diff(np.r_[False, down, False].astype(np.int8)))
    out = []
    back = np.r_[0, np.cumsum(d < 0)]
    for a, b in zip(edge[::2], edge[1::2]):
        if back[b] - back[a] < FALL_RUN:
            continue
        inner = np.flatnonzero(d[a:b] < 0)                    # (flats at either end belong to the rising sides)
        i, j = int(a + inner[0]), int(a + inner[-1] + 1)
        if -float(d[i:j].sum()) > far:
            out.append((i, j))
    return out


def _cuts(v: np.ndarray, d: np.ndarray, step: float, far: float, falls: Sequence[Tuple[int, int]]) -> List[int]:
    """The samples a new start begins at (indexes into `v`)."""
    out: List[int] = []
    inside = np.zeros(len(d), bool)
    for a, b in falls:
        inside[a:b] = True
    for i in map(int, np.flatnonzero((d < -1.5 * step) & ~inside)):
        low, high = float(v[i + 1]), float(v[i])
        if out and i + 1 - out[-1] < LOOK and low <= float(v[out[-1]]) + step:
            out.append(i + 1)                                 # reset again at once: the short piece stands alone
            continue
        if high - low <= far:
            continue
        if np.any(v[i + 1:i + 1 + LOOK] >= high):
            continue                                          # it comes back: samples out of order
        if i >= 1 and high - float(v[i - 1]) > far and low >= float(v[i - 1]):
            continue                                          # one sample jumped up: the clock goes on from before it
        out.append(i + 1)
    return out


def _wrap_of(v: np.ndarray, cuts: List[int], step: float) -> float:
    """The counter's size when every new start is a wrap of it: from just under it to just over 0."""
    top, bottom = float(v.max()), float(v.min())
    for w in WRAPS:
        near = max(20 * step, 60.0 * (w / 86400.0) if w in (86400.0, 86400000.0) else 0.0)
        if bottom >= 0 and top <= w and all(v[c - 1] >= w - near and v[c] <= near for c in cuts):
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
        out.append({"rows": [a, b], "start": float(v.min()),
                    "length": float(v.max() - v.min()), "n": int(len(v)), "offered": True})
    if len(out) > MOST:
        keep = set(sorted(range(len(out)), key=lambda i: -out[i]["n"])[:MOST])
        for i, p in enumerate(out):
            p["offered"] = i in keep
    return out


def find(values, spans: Optional[Sequence[Sequence[Optional[int]]]] = None) -> Optional[dict]:
    """The parts of this clock (rows in the file's order): None when it never starts again and no stretch of it
    falls. With `spans` (the person's own cuts) those are the parts, measured."""
    t = np.asarray(values, dtype=np.float64)
    fin = np.flatnonzero(np.isfinite(t))
    if len(fin) < 3:
        return None
    v = t[fin]
    d = np.diff(v)
    if spans is None and not np.any(d < 0):
        return None
    pos = d[d > 0]
    if not len(pos):
        return None
    step = float(np.median(pos))
    far = FAR * step
    neg = -d[d < 0]
    if len(neg) > 0.1 * len(d):                               # a jittering clock: further than its own jitter
        far = max(far, 4 * float(np.median(neg)))
    falls = _falling(d, far)
    cuts = _cuts(v, d, step, far, falls)
    wrap = _wrap_of(v, cuts, step) if cuts and not falls else 0.0
    if spans is None:
        if not cuts and not falls:
            return None
        inside = sum(int(np.sum(d[a:b] < 0)) for a, b in falls)
        if len(neg) - inside - len(cuts) > 0.1 * len(d):      # it goes back all the time: not a clock at all
            return None
    # the pieces that rise: between the new starts, the falling stretches taken out (their peak and bottom stay)
    stops = sorted([(c, c) for c in cuts] + [(a + 1, b) for a, b in falls])
    pieces, at = [], 0
    for a, b in stops:
        if a > at:
            pieces.append((at, a))
        at = max(at, b)
    pieces.append((at, len(v)))
    long = [(a, b) for a, b in pieces if b - a >= MIN_PART]
    short = [(a, b) for a, b in pieces if 0 < b - a < MIN_PART]
    if spans is None:
        spans = [[int(fin[a]), None if b == len(v) else int(fin[b - 1]) + 1] for a, b in long]
    return {"rows": int(len(t)), "step": step, "restarts": len(cuts), "falling": int(sum(b - a - 1 for a, b in falls)),
            "short": len(short), "shortSamples": int(sum(b - a for a, b in short)), "wrap": wrap,
            "parts": _stats(t, spans), "picture": picture(t)}


def arrange(values, settings: Optional[dict]) -> Optional[dict]:
    """Read the clock as the settings say. None: they say nothing of parts. Else {"rows": the file's rows to keep, in
    their new order, "time": their times, "part": the number of each (part_join) or None, "settings": what to keep in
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
        v = v + w * np.r_[0, np.cumsum(np.diff(v) < -w / 2)]
        order = np.argsort(v, kind="stable")
        out.update(rows=rows[order], time=v[order], settings={"time_unwrap": w})
        out["report"] = {"unwrapped": int(round(float((v - t[rows]).max()) / w))}
        return out
    spans = _spans(s.get("part_rows") or [], len(t))
    if not spans:
        raise ClockError("The parts of this file are not there any more (it has fewer rows): read the whole file again.")
    keep["part_rows"] = [list(x) for x in s["part_rows"]]
    pieces = []
    falls = 0
    for a, b in spans:
        rows = a + np.flatnonzero(np.isfinite(t[a:b]))
        v = t[rows]
        back = int(np.sum(np.diff(v) < 0))
        if back:                                              # a few out of order inside a part: sorted, and said
            order = np.argsort(v, kind="stable")
            rows, v, falls = rows[order], v[order], falls + back
        pieces.append((rows, v))
    if falls:
        report.update(sorted=True, timeFalls=falls)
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
        k = max(0, min(int(s.get("segment") or 0), len(pieces) - 1))
        out.update(rows=pieces[k][0], time=pieces[k][1])
        keep["segment"] = k
        report["segment"] = [k, len(pieces)]
    out.update(settings=keep, report=report)
    return out


def free_name(name: str, taken) -> str:
    """`name`, or name_2... when the file has a column of that name."""
    out, k = name, 2
    while out in taken:
        out, k = f"{name}_{k}", k + 1
    return out
