"""The curves of *Why did this signal jump here?* (docs/dev/briefs/LEAP.md, B): each row's signal round the jump, and behind it round every other jump of the
signal asked about, laid on it by that jump's own time. Only the curves: when each began, and what may be said of it, is the answer's (svcore/jump_here.py).

Each piece is reduced to the smallest and the largest value of every pixel (svcore/decimate.py): no point is left out of the picture. Where the signal was not
measured the line breaks (svcore/holes.py). An angle that passed the end of its turn goes on past it, as the answer reads it, and is no leap."""
import zlib
from dataclasses import replace
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.decimate import _minmax_range
from svcore.holes import broken, holes
from svcore.jumps import turn_of
from svcore.units import turn

MOST = 40               # other jumps laid behind: the nearest to this one (the screen says how many of how many)
SOME = 4096             # samples of a span that its stamp is made of
BINS = 8000             # pixels of them all in one row: with very many of them each is reduced over more than one


def stamp(t, y, span: Sequence[float]) -> int:
    """What these samples are over a span of time: another number once one of them is another (or none, or later). Of very many, some: it is no picture."""
    t = np.asarray(t, dtype=np.float64)
    i, j = (int(q) for q in np.searchsorted(t, [span[0], np.nextafter(span[1], np.inf)]))
    at = np.arange(i, j) if j - i <= SOME else np.linspace(i, j - 1, SOME).astype(np.int64)
    return zlib.crc32(np.asarray(y)[at].astype(np.float64).tobytes(), zlib.crc32(t[at].tobytes(), j - i))


def reading(src, signal: str, a: float, b: float) -> Tuple[Any, List[float], Dict[str, int]]:
    """(a source that reads as this one and notes what it has read, the span it notes, {id: the stamp}): the curves of an answer are drawn only of the samples it was given of.
    The span is the stretch asked about, and no later than the signal ends now: a recording that grows is the same where it was read. KeyError: the signal is not open."""
    t = np.asarray(src.signal(signal)[0], dtype=np.float64)
    span, seen = [float(a), float(min(b, t[-1])) if len(t) else float(b)], {}

    def read(sid: str):
        t, y = src.signal(sid)
        seen[sid] = stamp(t, y, span)
        return t, y
    return replace(src, signal=read), span, seen


class _Signal:
    """What the pieces of one signal share."""

    def __init__(self, src, sid: str):
        t, y = src.signal(sid)
        self.t, self.y = np.asarray(t, dtype=np.float64), np.asarray(y)
        self.held = bool(src.discrete(sid))
        self.holes = None if self.held else holes(self.t, self.y)
        u = src.unit(sid)
        full = turn(u) if u else None
        self.turn: Optional[float] = None
        if not self.held and len(self.y) and not (u and full is None):
            lo, hi = float(np.fmin.reduce(self.y)), float(np.fmax.reduce(self.y))
            if any(.8 * p < hi - lo <= 1.02 * p for p in ((full,) if full else (360.0, 2 * np.pi))):       # (else it is no angle that turns: `turn_of`, at once)
                v = self.y[np.isfinite(self.y)]
                self.turn = turn_of(v.astype(np.float64, copy=False), full, False)


def _piece(s: _Signal, at: float, a: float, b: float, px: int, near: Optional[float] = None, quiet: Optional[float] = None) -> Dict[str, Any]:
    """The signal over [at + a, at + b], with the sample before and the one after (the line reaches both edges), its time told from `at`.
    near: the value to lie beside, whole turns of an angle away from the one that was recorded (None: the one that was).
    quiet: so far into the window nothing had begun yet: `start` is the level there, and what is laid on another lies on its start."""
    start = None if s.turn or s.held or quiet is None else _level(s, at + a, at + quiet)
    i, j = max(0, int(np.searchsorted(s.t, at + a, "left")) - 1), min(len(s.t), int(np.searchsorted(s.t, at + b, "right")) + 1)
    t, y = s.t, s.y
    if s.turn:
        if near is None:
            was = s.y[i:max(i + 1, int(np.searchsorted(s.t, at, "right")))]
            was = was[np.isfinite(was)]
            near = float(was[-1]) if len(was) else None
        y = s.y[i:j].astype(np.float64)
        ok = np.isfinite(y)
        y[ok] = np.unwrap(y[ok], period=s.turn)
        t, i, j = s.t[i:j], 0, j - i
    idx = _minmax_range(y, i, j, 2 * max(2, px))
    x, v = np.asarray(t[idx], dtype=np.float64), np.asarray(y[idx], dtype=np.float64)
    if s.holes is not None and len(s.holes) and len(x):
        hs = s.holes[(s.holes[:, 1] > x[0]) & (s.holes[:, 0] < x[-1])]
        x, v = broken(x, v, t, y, hs)
    was = np.flatnonzero(np.isfinite(v) & (x <= at)) if len(x) else np.zeros(0, int)
    level = float(v[was[-1]]) if len(was) else None
    if s.turn and near is not None and level is not None:
        v = v - s.turn * round((level - near) / s.turn)
        level -= s.turn * round((level - near) / s.turn)
    # (to a ten thousandth of a pixel or so: the whole of a number is three times the text)
    some = v[np.isfinite(v)]
    far = float(np.ptp(some)) if len(some) else 0.0
    return {"t": _short(x - at, b - a), "y": [q if np.isfinite(q) else None for q in _short(v, far)], "level": level, "start": start}


def _level(s: _Signal, lo: float, hi: float) -> Optional[float]:
    """The middle of its values in [lo, hi] (none there: the last one before)."""
    i, j = int(np.searchsorted(s.t, lo, "left")), int(np.searchsorted(s.t, hi, "right"))
    v = s.y[i:j] if j > i else s.y[max(0, i - 1):i]
    v = v[np.isfinite(v)]
    return float(np.median(v)) if len(v) else None


def _short(v: np.ndarray, span: float) -> List[float]:
    return (np.round(v, min(300, max(0, 7 - int(np.ceil(np.log10(span)))))) if span > 0 else v).tolist()


def nearest(others: Sequence[float], at: float) -> List[float]:
    """Of very many jumps, those nearest to this one in the recording; in the order of time."""
    return sorted(sorted(others, key=lambda x: abs(x - at))[:MOST])


def curves(src, ids: Sequence[str], at: float, others: Sequence[float], a: float, b: float, px: int, quiet: Optional[float] = None, span: Optional[Sequence[float]] = None) -> Dict[str, Any]:
    """{drawn: the other jumps laid behind, rows: {id: {own, behind: [..], turn: of an angle, a full turn, read: the stamp of the very samples drawn, over `span`}}}.
    KeyError: a signal is not open."""
    drawn = nearest(others, at)
    each = min(px, max(50, BINS // max(1, len(drawn))))
    rows = {}
    for i in ids:
        s = _Signal(src, i)
        own = _piece(s, at, a, b, px, None, quiet)
        rows[i] = {"own": own, "behind": [_piece(s, x, a, b, each, own["level"], quiet) for x in drawn], "turn": s.turn, "read": stamp(s.t, s.y, span) if span else None}
    return {"drawn": drawn, "rows": rows}
