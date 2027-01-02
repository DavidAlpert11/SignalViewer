"""Why did this signal jump here? (docs/dev/briefs/WHY_HERE.md; the cases: docs/dev/reviews/2_0/why_here_adi.md; the limits: ACCURACY.md row 16)

About ONE signal and a stretch: its jump (how much, when, within what) or that there is none; every other signal that moved, in the order of time and
only as far as the times are known - before / with / after / cannot tell; what a made signal's jump is made of, by putting each input back; and its other
jumps in this recording, with what may be said against chance. *Before* is all that is ever said: something not recorded may have moved both.

The rules here are pure functions on what svcore/jumps.py finds; `why_here` at the end reads the signals through a Source (svcore/investigate.py)."""
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from math import exp, lgamma, log
from typing import Any, Dict, List, Optional, Tuple, TypedDict

import numpy as np

from svcore import jumps as J
from svcore.jump_short import brief
from svcore.jumps import Jump, Jumps
from svcore.units import turn

GROUPS = ("before", "with", "after", "cannotTell")
SURE = .01              # chance, over all the candidates together
STEADY = .25            # gaps scattered under this share of the usual one: a cycle
BUSY = .5               # a change in the seconds before at this share of all moments: it says nothing
NEAR = 5                # times the seconds looked back: a jump's own surroundings
CLEARLY = 1.5           # times the largest that was surely before: what may be in the jump's own moment is then what there is to say of it
TIE = .1                # of a sample time: two that are so near each other are one
HIDDEN = .5             # of a sample time: for so long before the last sample that seems still, noise may hide the first of a move
CLOSER = 3              # ... the closer ones, over all the signals together
NEED = 2                # samples of the slower signal: no more than so many between two bands, and it is no order (a beginning is often seen a sample or two late)
MOVING = .1             # of its own range: one that moved by so much is not said to have stood
CLOSE = 60              # jumps of the signal up to which every candidate's time beside each is worked out exactly


class Change(TypedDict):
    """One jump, as the screen draws it."""
    t: float
    lo: float
    hi: float
    kind: str            # step / ramp / spike / state
    size: float
    before: float
    after: float
    rise: float
    why: str             # what makes the band: sample / gap / noise
    samples: int


class Tally(TypedDict, total=False):
    same: int            # of a state or a value that is set: at how many of the n it changed WITH the jump (`order`), a plain tally
    either: int          # ... and at how many before it or with it


class Count(Tally):
    """Of its n jumps (like the one asked about), before how many the candidate moved; how often it did with no jump after."""
    k: int
    n: int
    without: int
    close: int           # of these k, at how many no more than NEED samples lie between the two: first seen, and no order
    cover: float         # the share of moments with a change of it in the seconds before
    chance: float        # k or more of n by chance, over all candidates (1: not worked out)
    every: bool
    more: bool           # more often than chance
    steady: bool         # both repeat by themselves: nothing can be said
    said: str            # one / none / both / count / more / every / steady: the words' key


def as_change(x: Jump) -> Change:
    return {"t": float(x.t), "lo": float(x.lo), "hi": float(x.hi), "kind": x.kind, "size": float(x.size), "before": float(x.before), "after": float(x.after),
            "rise": float(x.rise), "why": x.why, "samples": int(x.samples)}


# ------------------------------------------------------------------ (a) the jump
def _goes_on(was: Optional[Jump], x: Jump, dt: float) -> bool:
    """Whether this is only a later part of the climb before it (a long one that bends is seen in pieces), not a jump of its own."""
    if was is None or was.kind != "ramp" or x.kind != "ramp" or was.size * x.size <= 0:
        return was is not None and was.t == x.t
    return x.lo <= was.t + 1.3 * was.rise + 2 * dt and abs(x.size) * was.rise <= 2 * abs(was.size) * x.rise


def in_stretch(f: Jumps, a: float, b: float) -> List[int]:
    """Which of its jumps may have begun inside [a, b]: by the time that is told of each, not by where it was first seen (a slow rise is seen seconds after it began)."""
    if not len(f):
        return []
    n, far = len(f.t), 3 * f.widest + 50 * f.dt
    near = (f.t[np.maximum(f.first - f.win, 0)] <= b + far) & (f.t[np.minimum(f.last + f.win, n - 1)] >= a - far)
    out: List[int] = []
    for k in map(int, np.flatnonzero(near)):
        x = f.fit(k)
        before = f.fit(k - 1) if f.state and out and out[-1] == k - 1 else None
        if before and before.kind == "spike" and before.j == f.first[k]:   # (a state that came and went: its going is told with it)
            continue
        if x and x.hi >= a and x.lo <= b and not (k and _goes_on(f.fit(k - 1), x, f.dt)):
            out.append(k)
    return out


def leap_of(f: Jumps, k: int) -> Optional[int]:
    """The leap that this jump is only the way back of: one the other way just before it, quicker than it, and held for no longer than a spike is, and its way back takes. What moved is told by the
    leap: the way back of a kick begins when the kick is over, and everything else that moved in that one moment would seem to come before it."""
    x, leap = f.fit(k), f.fit(k - 1) if k and not f.state else None
    if not x or not leap or leap.size * x.size >= 0 or abs(leap.size) < .3 * abs(x.size) or x.kind == "spike" or leap.slow:
        return None
    held = x.i - max(leap.j - (leap.kind != "ramp"), leap.i)               # (from its top to where the way back begins)
    return k - 1 if held <= J.SPIKE + max(0, x.j - x.i) and leap.rise <= max(2 * f.dt, .5 * x.rise) else None


ON_THE_WAY = 12         # jumps back from the pointer that are looked at for one that is still on its way there


def on_its_way(f: Jumps, at: float) -> Optional[int]:
    """The jump whose rise the pointer stands on, however long ago it began: the largest of them."""
    out: Dict[int, float] = {}
    if not f.state:
        for k in map(int, np.flatnonzero(f.t[np.maximum(f.first - f.win, 0)] <= at)[-ON_THE_WAY:]):
            x = f.fit(k)
            if not x or x.slow or not x.lo <= at <= x.t + x.rise:
                continue
            size = abs(x.size)
            while k and (was := f.fit(k - 1)) and _goes_on(was, x, f.dt):  # (a later part of a climb: the climb, from where it began)
                k, x = k - 1, was
            if not x.slow:
                out[k] = max(size, out.get(k, 0.0))
    return max(out, key=lambda k: out[k]) if out else None


def the_jump(f: Jumps, a: float, b: float, at: Optional[float] = None) -> Optional[int]:
    """The jump asked about: the largest that began in the stretch (of those about as large: the one at the mouse, else the first). Nothing began there, and the mouse
    stands on a rise that began before: that one - a long rise is pointed at anywhere along it."""
    began = in_stretch(f, a, b)
    ks = [k for k in began if not f.fit(k).slow]                           # type: ignore[union-attr]
    if not ks:
        return None if began or at is None else on_its_way(f, at)
    size = {k: abs(f.fit(k).size) for k in ks}                             # type: ignore[union-attr]
    top = max(size.values())
    like = [k for k in ks if size[k] >= .8 * top]
    k = min(like, key=lambda k: abs(f.fit(k).t - at)) if at is not None else like[0]          # type: ignore[union-attr]
    leap = leap_of(f, k)
    return leap if leap in ks else k


def came_back(f: Jumps, k: int) -> Optional[dict]:
    """It returned to the level it had before an earlier jump: {t, lo, hi, level} of that one."""
    x = f.fit(k)
    if not x or not k or x.kind == "spike":
        return None
    for q in range(k - 1, max(-1, k - 6), -1):
        e = f.fit(q)
        if e and e.kind != "spike" and e.size * x.size < 0 and abs(abs(e.size) - abs(x.size)) < .25 * abs(x.size) and abs(e.before - x.after) < .25 * abs(x.size):
            return {"t": e.t, "lo": e.lo, "hi": e.hi, "level": e.before}
    return None


# ------------------------------------------------------------------ (b) before, with, after
def _stepped(x: Jump, own: float) -> bool:
    """From one of its samples to the next (an entry: in its own moment): its band is the time between those two, and no guess."""
    return x.lo == x.hi or x.kind in ("step", "state") and (not x.fitted or x.hi - x.lo <= 1.001 * own)


def seen(p: Jump, s: Jump, dt_p: float, dt_s: float) -> str:
    """Which of the two was seen first, as far as their bands say: before / with / after / cannotTell. No order yet (`order`); over many jumps it is counted (`count`).
    dt: the sample time of each; 0: it is written only when it changes, at that very moment (lo = hi)."""
    dt = min(dt_p or dt_s, dt_s or dt_p)
    # an entry written at the sample in which the other first differs (or just beside it): one moment to anyone who reads the log, whichever of the two is the entry
    an_entry = p.lo == p.hi or s.lo == s.hi
    tie = same = an_entry and abs(p.hi - s.hi) <= TIE * dt
    # ... and so is the last sample at which a noisy signal still seems to stand: a little of its move may be in it already
    for entry, x in ((p, s), (s, p)):
        tie = tie or entry.lo == entry.hi and x.fitted and -TIE * dt <= x.lo - entry.hi <= HIDDEN * dt
    gap, apart = "gap" in (p.why, s.why), max(p.hi - s.lo, s.hi - p.lo)     # they may be so far apart, at the most
    # one sample apart is one moment: of two that are worked out in one step the one is often seen in the next, and a slope reaches a sample ahead. So it is asked of the
    # two bands together, before whether they touch; and wide ones are an order only with a whole sample between them: what is a sample off says no more of a wide band than of a narrow one
    if not an_entry and apart <= 2.001 * dt and not gap:
        return "with"
    # (an entry has its own time, and beside a step it stands; a ramp or a soft start is seen only a sample after it set off, for it sets off from a height of 0)
    between = 0.0 if _stepped(p, dt_p) and _stepped(s, dt_s) or an_entry and "ramp" not in (p.kind, s.kind) else .99 * dt
    if s.lo - p.hi >= between and not tie:
        return "before"
    if p.lo - s.hi >= between and not tie:
        return "after"
    # (an entry was written at its own moment: one sample, unless that is the very one that differs)
    return "with" if an_entry and apart <= ((2 if same else 1) * 1.001 + TIE) * dt and not gap else "cannotTell"


def pause(f: Jumps, x: Jump, lo: float, hi: float) -> float:
    """The largest step that was really recorded at the band of its change x (touching it) or between lo and hi: the usual one says nothing of a recorder that slowed down, or writes in
    bursts, and a beginning may have fallen into any of these. 0: it is written only when it changes."""
    if not f.step:
        return 0.0
    i, j = int(np.searchsorted(f.t, min(x.lo, lo) - 1e-6 * f.dt)), int(np.searchsorted(f.t, max(x.hi, hi) + 1e-6 * f.dt, "right"))
    return float(np.diff(f.t[max(0, i - 1):j + 1]).max(initial=0.0)) or f.step


def order_of(f: Jumps, p: Jump, g: Jumps, s: Jump) -> Tuple[str, str]:
    """`order`, in the sample times there really were about the two."""
    lo, hi = (p.hi, s.lo) if p.hi <= s.lo else (s.hi, p.lo)
    return order(p, s, f.step, g.step, max(pause(f, p, lo, hi), pause(g, s, lo, hi)) if lo <= hi else None)


def order(p: Jump, s: Jump, dt_p: float, dt_s: float, slow: Optional[float] = None) -> Tuple[str, str]:
    """(group, why it cannot be told) of a candidate's change beside the jump: by the bands their times are known in, never by the best guess.
    An order needs more than NEED samples of the slower of the two between the bands, for a band says where a beginning lies if it is seen as soon as it is there: one that starts softly,
    or is recorded slowly, is seen a sample or two later. Of two that stepped, each from one of its samples to the next, one sample is enough.
    slow: the sample time of the slower there, where it is not the usual one (`pause`)."""
    told, slow = seen(p, s, dt_p, dt_s), max(dt_p, dt_s) if slow is None else slow
    between = max(s.lo - p.hi, p.lo - s.hi)
    if told in ("before", "after"):
        # (a step over a pause may be any part of a climb)
        if between >= .99 * slow if _stepped(p, dt_p) and _stepped(s, dt_s) and "gap" not in (p.why, s.why) else between > 1.001 * NEED * slow:
            return told, ""
        # (an entry a sample before the other steps: one moment, as of any two)
        if (p.lo == p.hi or s.lo == s.hi) and max(p.hi - s.lo, s.hi - p.lo) <= (1.001 + TIE) * (min(dt_p, dt_s) or slow) and "gap" not in (p.why, s.why):
            return "with", ""
    elif told == "with":
        return "with", ""
    if "gap" in (p.why, s.why):
        return "cannotTell", "gap"
    return "cannotTell", "near" if between >= 0 else p.why if p.hi - p.lo >= s.hi - s.lo else s.why


ONE_THING = .01         # of the jump: two whose samples lie so near one straight line against each other are one thing written twice


def twins(f: Jumps, p: Jump, g: Jumps, s: Jump) -> bool:
    """The candidate is the signal itself, turned over or in another unit: the very same band, and the same samples but for a factor and a level. However little is known of when the
    jump began, the two began together. (The same band alone may be chance; two that are measured each with its own noise stay unknown.)"""
    near = TIE * min(f.dt, g.dt)
    if f.state or g.state or abs(p.lo - s.lo) > near or abs(p.hi - s.hi) > near:
        return False
    (a, b), (c, d) = ((max(0, int(np.searchsorted(h.t, s.lo - near)) - J.FEW), int(np.searchsorted(h.t, max(s.hi, s.t + s.rise) + near)) + J.FEW) for h in (f, g))
    x, y = g.y[c:d], f.y[a:b]
    if len(x) != len(y) or len(x) < J.FEW or np.abs(f.t[a:b] - g.t[c:d]).max() > near:
        return False
    x, y = x - x.mean(), y - y.mean()
    k = float(x @ y) / float(x @ x) if x.any() else 0.0
    if not k:
        return False
    # (on a long climb a few samples late are less than that off: fitted with a shift as well, it must not be a whole sample)
    slope = np.gradient(x)
    (factor, shift), *_ = np.linalg.lstsq(np.column_stack([x, slope - slope.mean()]), y, rcond=None)
    if abs(shift) >= abs(factor):
        return False
    # (each is written to its own last digit: as much as that alone leaves, a third of it in the mean)
    return float(np.sqrt(np.mean((y - k * x) ** 2))) <= ONE_THING * abs(p.size) + .3 * (J.digit_of(f.y[a:b]) + abs(k) * J.digit_of(g.y[c:d]))


def place(f: Jumps, p: Jump, g: Jumps, s: Jump) -> Tuple[str, str]:
    """`order`, and one signal written twice is with itself."""
    told = order_of(f, p, g, s)
    return ("with", "") if told[0] == "cannotTell" and twins(f, p, g, s) else told


def first_seen(f: Jumps, p: Jump, g: Jumps, s: Jump) -> bool:
    """Seen before the jump, if only in the sample before or by too little to be an order: of one jump it says nothing, but over many it is one thing that always comes first, and is counted."""
    told = seen(p, s, f.step, g.step)
    return told == "before" or told == "with" and p.hi <= s.lo and (p.lo < p.hi or s.kind == "ramp")


def made_from(f: Jumps, p: Jump, g: Jumps, s: Jump) -> str:
    """A candidate whose rise lies evenly round the jump of S may be S itself, smoothed (a filter with no delay). "yes": what little S does while nothing
    happens is in it too, smoothed over as long (or neither has a noise, and its form is just that); "maybe": too little beside it to look at; "": it is not."""
    end = max(p.t + p.rise, float(f.t[min(p.j, len(f.t) - 1)]))
    if p.kind in ("step", "ramp") and end - p.lo < 6 * f.dt and p.lo < s.t <= end + f.dt and s.rise <= end - p.lo:
        # three samples of a rise that began before the jump and ended after it: too few to see its form, enough to see that its middle is the jump
        i = np.searchsorted(f.t, s.t)
        x = f.y[max(0, i - 6):i + 6]
        mid = float(np.interp((s.lo + s.hi) / 2, f.t, f.y))
        return "maybe" if len(x) and .25 < abs(mid - float(np.median(x[:3]))) / max(1e-300, abs(float(np.median(x[-3:]) - np.median(x[:3])))) < .75 else ""
    if p.kind != "ramp" or not (p.lo < s.t <= end + f.dt) or s.rise > p.rise:
        return ""
    own = s.t + s.rise / 2 if s.rise else (s.lo + s.hi) / 2
    # where it is half way, and how evenly the two halves lie about the jump
    half = max(own - p.t, end - own)
    i0, i1 = np.searchsorted(f.t, [own - 1.3 * half, own + 1.3 * half])
    x, y = f.t[i0:i1], f.y[i0:i1]
    if len(x) < 5:
        return ""
    off = np.linspace(0, 1.2 * half, 49)
    both = np.interp(own + off, x, y) + np.interp(own - off, x, y)
    uneven = float(np.sqrt(np.mean((both - np.median(both)) ** 2)))
    if uneven > .1 * abs(p.size) + 2 * f.noise or abs(float(np.median(both)) - p.before - p.after) > .25 * abs(p.size) + 2 * f.noise:
        return ""
    digit = J.digit_of(y)
    c, gt = np.concatenate([[0.0], np.cumsum(g.y - g.y[0])]), g.t

    def smooth(x: np.ndarray, half: float) -> np.ndarray:
        a, b = np.searchsorted(gt, x - half, "left"), np.searchsorted(gt, x + half, "right")
        b = np.minimum(np.maximum(b, a + 1), len(gt))
        a = np.minimum(a, b - 1)
        return (c[b] - c[a]) / (b - a)
    even = uneven < .02 * abs(p.size) + digit
    if not g.noise:
        even = uneven < .006 * abs(p.size) + digit                          # (with no noise a copy is even to the digit, and two that only happen to lie so are not)
        # neither has a noise to know it by (any the candidate has is its own): then by its form
        return "" if not even or f.noise > digit + .01 * abs(p.size) else "maybe" if uneven > .1 * digit + 1e-6 * abs(p.size) and digit else "yes"
    for lo, hi in ((p.lo - 12 * p.rise, p.lo - .6 * p.rise), (p.t + 1.7 * p.rise, p.t + 13 * p.rise)):
        i0, i1 = np.searchsorted(f.t, [max(lo, gt[0], f.t[0]), min(hi, gt[-1], f.t[-1])])
        if i1 - i0 >= 20:
            break
    else:
        return "maybe"
    x, y = f.t[i0:i1], f.y[i0:i1]
    m, best = max(1, int(p.rise / f.dt)), 0.0
    for share in (.12, .25, .5, .75, 1.0):
        q = smooth(x, max(g.dt, share * p.rise / 2))
        u, v = q - np.mean(q), y - np.mean(y)
        if len(u) > 6 * m:                                                # (the slow part, that any two may share, taken away)
            k = np.ones(2 * m + 1) / (2 * m + 1)
            u, v = (z - np.convolve(np.pad(z, m, "edge"), k, "valid") for z in (u, v))
        den = float(np.sqrt((u @ u) * (v @ v)))
        best = max(best, abs(float(u @ v)) / den if den else 0.0)
    # what S does while nothing happens would be lost in the candidate's last digit: its form is all there is
    hidden = g.noise / np.sqrt(max(1.0, p.rise / g.dt / 2)) * abs(p.size / s.size) < 1.5 * digit
    return "yes" if best > .6 else "maybe" if even and (hidden or best > .4) or uneven < .05 * abs(p.size) and best > .4 else ""


def through(f: Jumps, p: Jump, s: Jump) -> Optional[Jump]:
    """A filter dips a little before it rises: when that dip is the change that was seen first, the whole rise about the jump of S, as one; None: there is no more to it."""
    own = s.t + s.rise / 2 if s.rise else (s.lo + s.hi) / 2
    end = 2 * own - p.lo
    i, j = np.searchsorted(f.t, [p.lo, end], "right")
    if p.kind not in ("step", "ramp") or not p.lo < own or i < 1 or j >= len(f.t):
        return None
    was, now = float(np.median(f.y[max(0, i - 6):i])), float(np.median(f.y[j:j + 6]))
    if abs(now - was) < 2 * abs(p.size):
        return None
    return Jump(p.t, p.lo, p.hi, "ramp", now - was, was, now, max(end - p.t, 0.0), p.why, i=p.i, j=int(j))


# ------------------------------------------------------------------ (d) the other jumps, against chance
def tail(k: int, n: int, p: float) -> float:
    """k or more of n, each with the chance p"""
    if k <= 0 or p >= 1:
        return 1.0
    if p <= 0:
        return 0.0
    # (by logarithms: a thousand jumps have more ways than a number holds)
    way = lambda j: lgamma(n + 1) - lgamma(j + 1) - lgamma(n - j + 1) + j * log(p) + (n - j) * log(1 - p)     # noqa: E731
    return min(1.0, float(sum(exp(way(j)) for j in range(k, n + 1))))


def steady(times: np.ndarray) -> bool:
    """Four or more at nearly equal gaps (one missing, or one more, hides it not): it repeats by itself."""
    if len(times) < 4:
        return False
    g = np.diff(np.sort(times))
    return bool(np.std(g) < STEADY * np.mean(g) or np.mean(np.abs(g - np.median(g)) < STEADY * np.median(g)) >= .8)


def cover(times: np.ndarray, w: float, start: float, end: float) -> float:
    """The share of [start, end] with one of these in the w seconds before."""
    if not len(times) or end <= start:
        return 0.0
    till = np.minimum(np.minimum(np.append(times[1:], np.inf), times + w), end)
    return float(np.maximum(till - times, 0).sum() / (end - start))


def cover_near(times: np.ndarray, jumps: np.ndarray, w: float, far: float = NEAR) -> float:
    """The same, only round the jumps themselves (their very seconds left out): where everything moves in the same busy stretches, it is there that a change
    before a jump is to be expected."""
    off = np.linspace(-far * w, far * w, 81)
    off = off[(off < -w) | (off > 1.6 * w)]
    x = (jumps[:, None] + off[None, :]).ravel()
    i = np.searchsorted(times, x) - 1
    return float(np.mean((i >= 0) & (x - times[np.maximum(i, 0)] <= w))) if len(times) else 0.0


def span_of(f: Jumps, span: Tuple[float, float]) -> Tuple[float, float]:
    """The time a signal is known in: from its first sample to its last - an event log's whole recording, for its last entry is its last change and not its end."""
    return span if f.on_change else (float(f.t[0]), float(f.t[-1]))


def busier(found: Dict[str, Jumps], jumps: List[Jump], w: float, span: Tuple[float, float]) -> Dict[str, float]:
    """For each candidate: how many times busier the OTHER signals are round these jumps than elsewhere. A few changes of one signal cannot say it; all of
    them together do. Read where nothing that leads to the jump can be: in the same seconds AFTER it, and a little farther on both sides. In a manoeuvre, however
    short, everything moves after the jump as it did before it; before a jump that something led to, there is more."""
    at = np.array([x.t for x in jumps[:: max(1, len(jumps) // 100)]])
    whole = {i: cover(f.at, w, *span_of(f, span)) for i, f in found.items() if len(f)}
    near = {i: cover_near(found[i].at, at, w, CLOSER) for i in whole}
    on = {i: _onward(found[i], w) for i in whole}
    usual = {i: cover(on[i], w, *span_of(found[i], span)) for i in whole}
    after = {i: float(np.mean(_within(on[i], at, at + w))) for i in whole}
    sums = [sum(x.values()) for x in (whole, near, after, usual)]
    out = {}
    n = max(1, len(at))
    for i in whole:
        rest, rest_on = sums[0] - whole[i], sums[3] - usual[i]
        out[i] = max(1.0, (sums[1] - near[i]) / rest if rest > 0 else 1.0, _at_most(sums[2] - after[i], n) / rest_on if rest_on > 0 else 1.0)
    return out


def most_before(found: Dict[str, Jumps], jumps: List[Jump], w: float) -> Dict[str, float]:
    """For each candidate: before what share of these jumps the middle one of the OTHER signals that ever move moved too, whichever way. In a stretch in which
    everything is busy most of them did, and to have moved before every jump is then no sign, however seldom it is elsewhere.
    But where the jump is the very last of all that moves, time after time, it is no such stretch: there it would be the last of m + 1 once in m + 1."""
    some = jumps[:: max(1, len(jumps) // 100)]
    at, lo, hi = (np.array(x) for x in zip(*((x.t, x.lo, x.hi) for x in some)))
    moving = {i: f for i, f in found.items() if len(f)}
    if len(moving) < 2:
        return {i: 0.0 for i in moving}
    share, near, last = {}, np.zeros(len(some)), np.ones(len(some), bool)
    for i, f in moving.items():
        a, b, c, d = (np.searchsorted(f.at, x, "right") for x in (at - w, lo, hi, at + w))
        before, after = np.maximum(b - a, 0), np.maximum(d - c, 0)
        share[i] = float(np.mean(before > 0))
        # (out before it and back after it, once: that is one thing, and it began before)
        back = (before == 1) & (after == 1) & (f.up[np.maximum(b - 1, 0)] == -f.up[np.minimum(c, len(f) - 1)])
        near += before + after > 0
        last &= (after == 0) | back
    if last.all() and float(np.prod(1 / (near + 1))) <= SURE:
        return {i: 0.0 for i in moving}
    return {i: float(np.median([v for k, v in share.items() if k != i])) for i in moving}


def _at_most(mean: float, n: int) -> float:
    """So many were counted over n jumps (their mean); by chance it may have been a few more."""
    return mean + float(np.sqrt(max(0.0, mean) / n))


def _onward(f: Jumps, w: float) -> np.ndarray:
    """When it moved, but for the way back of what it had just done: a gust that dies down says nothing of a new one."""
    back = np.concatenate([[False], (f.up[1:] == -f.up[:-1]) & (np.diff(f.at) <= 2 * w)])
    return f.at[~back]


def _within(times: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """Whether one of these times is in each (lo, hi]."""
    return np.searchsorted(times, hi, "right") > np.searchsorted(times, lo, "right")


def count(f: Jumps, mine: int, jumps: List[Jump], w: float, span: Tuple[float, float], candidates: int, s_steady: bool, exact: bool, busy: float = 1.0, least: float = 0.0,
          asked_of: Optional[Jumps] = None) -> Count:
    """Before how many of these jumps the candidate moved as it did now (the same way; a state: any change; one that was only seen first counts: `first_seen`), and whether that is
    more than chance.
    busy, least: what the other signals say of these seconds (`busier`, `most_before`); asked_of: the signal asked about, whose jumps these are."""
    step = asked_of.step if asked_of else 0.0
    of = asked_of or Jumps(np.zeros(0), np.zeros(0), 0.0)                      # (not given: its jumps have their own times)
    any_way = f.state and len(np.unique(f.y[f.first])) > 2                     # (a mode: into another one; on and off: the way it went now)
    like = np.ones(len(f), bool) if any_way else f.up == f.up[mine]
    times = f.at[like]
    which = np.flatnonzero(like)
    n, k, close = len(jumps), 0, 0
    # (a state, an entry, a value that stands still but for its steps: also told at how many of the jumps it changed with them - no chance is worked out from that)
    tally = f.state or f.on_change or not f.noise
    same = either = 0
    used = np.zeros(len(times), bool)
    # its own time as `fit` tells it, only where it matters: beside a jump
    for s in jumps:
        i0, i1 = np.searchsorted(times, s.t - 1.5 * w), np.searchsorted(times, s.hi + .5 * w, "right")
        found = beside = clear = False
        for q in range(i1 - 1, i0 - 1, -1):
            e = f.fit(int(which[q])) if tally else None
            beside = beside or bool(e and place(f, e, of, s)[0] == "with")
            x = f.fit(int(which[q])) if exact else None
            if exact and x is None:
                continue
            t = x.t if x else float(times[q])
            if t >= s.t - w and t <= s.hi + max(f.step, TIE * step):
                used[q] = True
            if t >= s.t - w and (first_seen(f, x, of, s) if x else t < s.lo):
                found = True
                clear = clear or bool(x and place(f, x, of, s)[0] == "before")
        k += found
        close += found and not clear
        same += beside
        either += found or beside
    c = max(least, busy * cover(times, w, *span), cover_near(times, np.array([s.t for s in jumps]), w))
    ways = 1 if any_way or len(f) == len(times) else 2                       # (the way it moved now was not known beforehand)
    chance = min(1.0, tail(k, n, c) * ways * max(1, candidates)) if n > 1 else 1.0
    # two that each repeat by themselves meet the same way every time, or never: no count tells anything. One alone meets the other as chance has it
    cyc = n > 1 and s_steady and (steady(times) or steady(f.at))
    # and its own: a signal that moves as often in the seconds after them is no sign of what comes before
    follows = int(_within(times, np.array([s.hi for s in jumps]), np.array([s.t + w for s in jumps])).sum())
    more = n >= 3 and chance <= SURE and not cyc and 2 * follows <= k
    every = more and k == n
    said = "one" if n == 1 else "none" if not k else "every" if every else "more" if more else "steady" if cyc and k > 1 else "both" if n == 2 and k == 2 else "count"
    out: Count = {"k": k, "n": n, "without": int((~used).sum()), "close": close, "cover": c, "chance": chance, "every": every, "more": more, "steady": cyc, "said": said}
    if tally:
        out["same"], out["either"] = same, either
    return out


def speaks(f: Jumps, near: Dict[int, Jump], told: Dict[int, Tuple[str, str]]) -> Tuple[int, List[int]]:
    """(the change that speaks for a candidate, its large ones). Of its large ones (a spike counts half): the one in the very moment of the jump, else the last that surely came before it -
    one that only may be in its moment does not hide that, and is told beside it, unless it is clearly the larger: then it is the other way round -, else one that cannot be told; else the first after."""
    weight = {q: abs(x.size) * (.5 if x.kind == "spike" else 1) for q, x in near.items()}
    large = [q for q in near if weight[q] >= .5 * max(weight.values())]
    by = {g: [q for q in large if told[q][0] == g] for g in ("with", "before", "cannotTell")}
    clearly = [q for q in by["cannotTell"] if by["before"] and weight[q] >= CLEARLY * max(weight[z] for z in by["before"])]
    lead = by["with"] or clearly or by["before"] or by["cannotTell"]
    q = lead[-1] if lead else large[0]
    leap = leap_of(f, q)
    if leap is None or leap not in near:
        return q, large
    # (a kick's way back is told with the kick; but one that goes clearly farther than it went, in the jump's moment, is a move of its own, and the kick is told beside it)
    if told[leap][0] == "before" and told[q][0] in ("with", "cannotTell") and weight[q] >= CLEARLY * weight[leap]:
        return q, sorted({*large, leap})
    return leap, large


def like_jumps(f: Jumps, k: int) -> Tuple[List[int], int]:
    """The jumps of the signal like this one (the same way, at least half its size), itself among them; and how many went the other way."""
    x = f.fit(k)
    assert x is not None
    big = f.rough >= .3 * abs(x.size) if f.win[k] else np.ones(len(f), bool)
    same = [int(q) for q in np.flatnonzero(big & (f.up == f.up[k]))]
    if len(same) > 20 * CLOSE:
        return same, int((big & (f.up != f.up[k])).sum())
    fit = {int(q): f.fit(int(q)) for q in np.flatnonzero(big)}
    ok = [int(q) for q, e in fit.items() if e and abs(e.size) >= .5 * abs(x.size)]
    return sorted({k, *(q for q in ok if f.up[q] == f.up[k])}), sum(1 for q in ok if f.up[q] != f.up[k])


# ------------------------------------------------------------------ the answer
def _apart(f: Jumps, x: Jump, h: Jumps, z: Jump, most: float) -> bool:
    """Whether an order may be said of two candidates: the same rule. most: the largest step of any of them there (farther apart than two of those the bands say it at once, and there may be thousands)."""
    between = max(z.lo - x.hi, x.lo - z.hi)
    return between >= 0 and (between > 1.001 * NEED * most or order_of(f, x, h, z)[0] in ("before", "after"))


def _in_order(out: Dict[str, Any], of: Dict[str, Jumps], bands: Dict[str, Jump]) -> None:
    """Each group in the order of time, and beside each candidate those that it cannot be told apart from."""
    ends = [e for x in bands.values() for e in (x.lo, x.hi)]
    most = max((pause(of[i], x, min(ends), max(ends)) for i, x in bands.items()), default=0.0)
    for group in GROUPS:
        out[group].sort(key=lambda x: (x["change"]["hi"], x["change"]["t"]))   # (by when each surely had begun: the likeliest moment of a noisy one is a guess)
        for x in out[group]:
            x["together"] = [z["name"] for z in out[group] if z is not x and not _apart(of[x["id"]], bands[x["id"]], of[z["id"]], bands[z["id"]], most)]


def moved(f: Jumps, lo: float, hi: float) -> bool:
    """Whether it was somewhere else at some time in [lo, hi], though no move of it began there (it was on its way, or goes slowly): by a tenth of all its range, and by more than its noise makes of it."""
    y = f.y[max(0, int(np.searchsorted(f.t, lo, "right")) - 1):int(np.searchsorted(f.t, hi, "right"))]
    if len(y) < 2:
        return False
    m = max(1, len(y) // 16)
    means = np.add.reduceat(y, np.arange(0, len(y) - m + 1, m))[:len(y) // m]
    means[-1] = y[(len(means) - 1) * m:].sum() * m / (len(y) - (len(means) - 1) * m)          # (the last block holds what is left over)
    far = float(np.ptp(means)) / m
    return far >= MOVING * float(np.ptp(f.y)) and far > 8 * f.noise / np.sqrt(m)


@dataclass
class Asked:
    signal: str
    a: float
    b: float
    at: Optional[float] = None              # where the mouse was, of several jumps in the stretch
    sigs: List[str] = field(default_factory=list)
    runs: List[str] = field(default_factory=list)


def none_here(asked: Asked, name: str, why: str, looked: Optional[dict] = None, **more) -> Dict[str, Any]:
    """There is no jump to ask about - and so nothing under it."""
    return {"about": {"id": asked.signal, "name": name}, "stretch": [asked.a, asked.b], "looked": looked, "jump": None, "none": why, **{g: [] for g in GROUPS},
            "busy": [], "madeFrom": [], "moving": [], "still": 0, "noData": [], "looked_at": 0, "made": None, "others": None, "short": None, **more}


def _nearest(f: Jumps, a: float, b: float) -> Optional[float]:
    """The signal's jump nearest to the stretch, to be offered instead."""
    order_ = np.argsort(np.abs(f.at - (a + b) / 2))[:5]
    return next((x.t for x in (f.fit(int(k)) for k in order_) if x and not x.slow), None)


def _too_little_before(g: Jumps, s: Jump, others: Dict[str, Jumps]) -> bool:
    """Under FEW samples before the jump: what is usual is not known. One that is written only when it changes has one entry for each change, however long it stood: for
    it the time it stood in is measured, in samples of what was recorded beside it."""
    if not g.on_change:
        return s.i < J.FEW
    steps = [f.step for f in others.values() if f.step]
    return bool(steps) and s.t - float(g.t[0]) < J.FEW * float(np.median(steps))


def answer(asked: Asked, name: str, g: Jumps, others: Dict[str, Jumps], names: Dict[str, str], clocks: Dict[str, str], made_of_it: List[str]) -> Dict[str, Any]:
    """The whole answer but for what a made signal is made of. `others`: the candidates' jumps by id; `clocks`: whose clock each is on; `made_of_it`:
    those made from S, known by their recipe."""
    a, b = asked.a, asked.b
    if len(g.t) < 2 or g.t[-1] < a or g.t[0] > b:
        return none_here(asked, name, "nodata")
    k = the_jump(g, a, b, asked.at)
    if k is None:
        turned = g.turned[(g.turned >= a) & (g.turned <= b)]
        if len(turned):
            return none_here(asked, name, "wrap", at=float(turned[0]), nearest=_nearest(g, a, b))
        climbs = in_stretch(g, a, b)
        if climbs:
            return none_here(asked, name, "slow", at=g.fit(climbs[0]).t, nearest=_nearest(g, a, b))       # type: ignore[union-attr]
        shaking = J.burst(g, a, b)
        if shaking:                                                       # no jump - but not "nothing happens here" either
            return none_here(asked, name, "shakes", at=shaking["from"], until=shaking["to"], shakes=shaking["times"], nearest=_nearest(g, a, b))
        return none_here(asked, name, "none", nearest=_nearest(g, a, b))
    s = g.fit(k)
    assert s is not None
    if _too_little_before(g, s, others):
        return none_here(asked, name, "few", at=s.t)
    w = max(1.0, b - a, s.lo - a, 5 * g.step, s.t - s.lo)                  # (at least to where it may have begun)
    begin = min([float(g.t[0]), *(float(f.t[0]) for f in others.values() if len(f.t))])
    end = max([float(g.t[-1]), *(float(f.t[-1]) for f in others.values() if len(f.t))])
    own = float(g.t[0])                                                    # where the signal itself begins: before it, what is usual of it is not known
    looked: Dict[str, Any] = {"from": max(begin, s.t - w), "to": max(b, s.hi) if s.hi >= a else s.hi, "seconds": min(w, s.t - begin), "begins": own, "cut": bool(s.t - 1.25 * w < own),
              # pointed at on its way up: it began so long before the stretch, out of what was pointed at
              "ago": a - s.t if s.hi < a else None,
              # ... and past the end of it: what is told is the first part of a climb that goes on to there
              "goesOn": bool(s.hi < a and asked.at is not None and asked.at > s.t + s.rise + TIE * g.dt)}
    same, against = like_jumps(g, k)
    exact = len(same) <= CLOSE
    if len(same) <= 20 * CLOSE:
        jumps = [x for x in (g.fit(q) for q in same) if x]
    else:                                                                 # thousands: told by the moment each was seen at, none left out
        jumps = [s if q == k else Jump(float(g.at[q]), float(g.at[q]), float(g.at[q]), s.kind, float(g.rough[q] * g.up[q]), 0.0, 0.0, 0.0, "noise") for q in same]
    s_steady = steady(np.array([x.t for x in jumps])) or steady(g.at)
    asked_of = {i: f for i, f in others.items() if not f.flat and len(f.t) >= 2 and i not in made_of_it}
    out: Dict[str, Any] = {x: [] for x in GROUPS}
    moving: List[Dict[str, Any]] = []
    bands: Dict[str, Jump] = {}
    made, busy = [{"id": i, "name": names[i], "how": "recipe"} for i in made_of_it], []
    chances = []
    how_busy = busier(asked_of, jumps, w, (begin, end)) if len(jumps) > 1 else {}
    least = most_before(asked_of, jumps, w) if len(jumps) > 1 else {}
    for i, f in asked_of.items():
        other_clock = clocks.get(i) != clocks.get(asked.signal)
        known = span_of(f, (begin, end))
        c = cover(f.at, w, *known)
        if c < BUSY:                                                      # (one that always moves says nothing here either)
            chances.append(c)
        near = {q: x for q in in_stretch(f, s.t - w, looked["to"]) if (x := f.fit(q)) and x.hi >= s.lo - w}
        if not near:
            if moved(f, looked["from"], looked["to"]):
                moving.append({"id": i, "name": names[i]})
            continue
        if c >= BUSY and len(f) >= 8:
            busy.append({"id": i, "name": names[i], "n": len(f), "seconds": known[1] - known[0]})
            continue
        told = {q: place(f, x, g, s) for q, x in near.items()}
        def tally(q: int) -> Count:
            return count(f, q, jumps if not other_clock else [s], w, known, len(asked_of), s_steady, exact, how_busy.get(i, 1.0), least.get(i, 0.0), g)
        q, large = speaks(f, near, told)
        p = near[q]
        # only what began before it can be a smoothed copy: an answer never begins before what it answers
        copy = ""
        if not other_clock and (told[q][0] == "before" or told[q][0] == "cannotTell" and p.lo < s.lo and p.t < s.t):
            whole = through(f, p, s)
            copy = made_from(f, p, g, s)
            if whole and not copy:
                # (half way through at the very jump of S, after a dip: too like a filter to be told from one, however coarse its samples)
                half = (float(np.interp(s.t + s.rise / 2 if s.rise else (s.lo + s.hi) / 2, f.t, f.y)) - whole.before) / whole.size
                copy = "maybe" if .25 < half < .75 else ""
        if copy == "yes":
            made.append({"id": i, "name": names[i], "how": "smoothed"})
            continue
        group, why = ("cannotTell", "clock") if other_clock else ("cannotTell", "smoothed") if copy else told[q]
        n = tally(q)
        bands[i] = p
        itself = group == "with" and order_of(f, p, g, s)[0] == "cannotTell"        # (`twins`)
        out[group].append({"id": i, "name": names[i], "group": group, "why": why, "earlier": group == "with" and first_seen(f, p, g, s), "change": as_change(p), "rel": 0.0 if itself else p.t - s.t, "relLo": 0.0 if itself else p.lo - s.hi, "relHi": 0.0 if itself else p.hi - s.lo, "itself": itself,
                           "times": len(near), "count": n, "together": [],
                           # of the candidate as found: how large beside its own noise (None: it has none), and whether it is written only when it changes
                           "scatter": abs(p.size) / f.noise if f.noise else None, "written": bool(f.on_change),
                           # its other large changes beside the jump (the way back after a rise): not hidden behind the one it stands by
                           "also": [{"t": float(e.t), "rel": float(e.t - s.t), "size": float(e.size), "group": told[z][0]}
                                    for z, e in sorted(((z, near[z]) for z in large if z != q), key=lambda ze: abs(ze[1].t - s.t))[:3]]})
    _in_order(out, asked_of, bands)
    told_of = sum(len(out[x]) for x in GROUPS) + len(busy) + len(made) + len(moving)
    jump: Dict[str, Any] = {**as_change(s), "noise": g.noise, "times": abs(s.size) / g.noise if g.noise else None, "drift": J.drift_before(g, s, k), "cameBack": came_back(g, k)}
    res = {"about": {"id": asked.signal, "name": name}, "stretch": [a, b], "looked": looked, "jump": jump, "none": None, **out, "busy": busy, "madeFrom": made, "moving": moving,
            "still": len(others) - told_of - sum(1 for i in made_of_it if i not in others), "noData": [], "looked_at": len(asked_of), "made": None,
            "others": {"n": len(jumps), "against": against, "steady": s_steady, "jumps": [{**as_change(x), "asked": x is s} for x in jumps[:500]],
                       # with one jump there is no strength: only how many would have moved by chance all the same
                       "byChance": float(1 - np.prod([1 - min(1.0, c) for c in chances])) if chances else 0.0}}
    res["short"] = brief(res)                                              # what to look at first: svcore/jump_short.py
    return res


# ------------------------------------------------------------------ (c) what a made signal is made of
def _level(t: np.ndarray, y: np.ndarray, lo: float, hi: float) -> Optional[float]:
    v = y[np.searchsorted(t, lo, "left"):np.searchsorted(t, hi, "right")]
    v = v[np.isfinite(v)]
    return float(np.median(v)) if len(v) else None


def put_back(t, x, own: Optional[Jump], s: Jump) -> Tuple[np.ndarray, float]:
    """(an input's values with everything from its own change on - else from the jump on - held at what it was before, that value)"""
    t, x = np.asarray(t, dtype=np.float64), np.asarray(x, dtype=np.float64)
    i = int(np.searchsorted(t, own.lo if own else s.lo, "right"))
    if own and own.kind == "state":
        i = own.i
    before = x[max(0, i - 6):i]
    before = before[np.isfinite(before)]
    y = x.copy()
    was = float(np.median(before)) if len(before) else float("nan")
    if len(before):
        y[i:] = was
    return y, was


def shares(src, sid: str, g: Jumps, s: Jump, found: Dict[str, Jumps], w: float) -> Optional[Dict[str, Any]]:
    """Each input put back, one at a time, and the rest worked out: how much of the jump goes with it. None: it is not a made signal."""
    parts = src.made(sid) if src.made else None
    if not parts or not src.remade:
        return None
    t, y = src.signal(sid)
    t, y = np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64)
    end = max(s.hi, s.t + s.rise)
    room = max(5 * g.step, min(.25, .25 * w))
    # the level just before and just after, read at the same moments of every version (a spike: its top)
    before, after = (s.lo - room, s.lo), (s.t, s.t + (max(0, s.samples - 1) * g.dt)) if s.kind == "spike" else (end, end + room)

    def height(t_, y_) -> Optional[float]:
        lo_, hi_ = _level(t_, y_, *before), _level(t_, y_, *after)
        return None if lo_ is None or hi_ is None else hi_ - lo_
    whole = height(t, y)
    if not whole:
        return None
    out = []
    for p in dict.fromkeys(parts):
        item: Dict[str, Any] = {"id": p, "name": p.partition("/")[2], "share": None, "left": None, "change": None, "error": None}
        out.append(item)
        try:
            tp, yp = src.signal(p)
            f = found.get(p)
            if f is None:
                f = J.find(tp, yp, src.discrete(p), max(1.0, w / 2))
            near = [f.fit(q) for q in in_stretch(f, s.t - w, end)]
            mine = [x for x in near if x and x.lo <= s.hi]
            own = max(mine, key=lambda x: abs(x.size)) if mine else None
            item["change"] = as_change(own) if own else None
            back, _was = put_back(tp, yp, own, s)
            left = height(*src.remade(sid, {p: (tp, back)}))
        except (KeyError, ValueError) as e:
            item["error"] = str(e).strip("'\"")
            continue
        if left is not None:
            item["left"], item["share"] = left, (whole - left) / whole
    known = [x["share"] for x in out if x["share"] is not None]
    # (inputs that are multiplied: each alone may take more or less than the whole away - the rest says so)
    return {"size": whole, "inputs": sorted(out, key=lambda x: -abs(x["share"] or 0)), "rest": 1 - sum(known) if len(known) == len(out) else None}


# ------------------------------------------------------------------ through the open files
def why_here(src, asked: Asked) -> Dict[str, Any]:
    """The answer of /api/jumphere and `signalviewer-cli changed --about`. src: svcore/investigate.py's Source. KeyError: the signal is not open."""
    name = asked.signal.partition("/")[2]
    ids = [i for i in dict.fromkeys([*asked.sigs, *(f"{r}/{n}" for r in asked.runs for n in (src.signals(r) or {}))]) if i != asked.signal]
    widest = max(1.0, (asked.b - asked.a) / 2)

    def read(i: str) -> Jumps:
        t, y = src.signal(i)
        u = src.unit(i)
        full = turn(u) if u else None
        return J.find(t, y, src.discrete(i), widest, full, bool(u) and full is None)
    g = read(asked.signal)
    made_of_it = [i for i in ids if asked.signal in ancestors(src, i)]
    found: Dict[str, Jumps] = {}
    no_data: List[str] = []

    def one(i: str):
        try:
            return i, read(i)
        except (KeyError, ValueError, TypeError):
            return i, None
    ids = [i for i in ids if i not in made_of_it]
    if the_jump(g, asked.a, asked.b, asked.at) is not None:
        with ThreadPoolExecutor(max(1, min(4, os.cpu_count() or 1))) as pool:
            for i, f in pool.map(one, ids):
                if f is None or len(f.t) < 2:
                    no_data.append(i.partition("/")[2])
                else:
                    found[i] = f
    home = {asked.signal: src.clock_of(asked.signal), **{i: src.clock_of(i) for i in found}}
    out = answer(asked, name, g, found, {i: i.partition("/")[2] for i in [*found, *made_of_it]}, home, made_of_it)
    out["noData"] = no_data
    if no_data and (out["short"] or {}).get("said") in ("nothing", "moving"):   # (what could not be read is not said not to have moved, or not to have set off)
        out["short"]["said"] = "alone"
    if out["jump"]:
        k = the_jump(g, asked.a, asked.b, asked.at)
        s = g.fit(k) if k is not None else None
        out["made"] = shares(src, asked.signal, g, s, found, out["looked"]["seconds"]) if s else None
    return out


def ancestors(src, sid: str) -> set:
    """Everything a made signal is made of, all the way back."""
    out: set = set()
    todo = [sid] if src.made else []
    while todo:
        for p in src.made(todo.pop()) or []:
            if p not in out:
                out.add(p)
                todo.append(p)
    return out
