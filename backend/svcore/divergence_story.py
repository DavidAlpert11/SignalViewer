"""IV9: the story of a divergence - the EVENTS on the way, read from the two runs' series and the divergence result
(svcore/divergence.py) alone, and one time-ordered account of them with the partings: the full story, each line
marked `brief` or not.

One run is the reference (the one that is fine; "A" by default): an event is something the OTHER run does that the
reference does not, unless its kind says which run (`run`). Every threshold is a divergence item's own (each signal's
threshold, regime, rate) or a ratio of the data's own scales - never a fixed percent of a value - and the per-signal
kinds are looked for only on signals that PARTED, so two recordings with nothing different tell no story. No rule
knows any domain: names are read only to word a line, to fold the components of a vector into one line, and for the
EXPLANATIONS a known mathematical structure gives (an Euler triple's singular attitude, a quaternion's angle).

Every line: {t (s, B's time), kind, signals: [names], brief: bool, ...}; `run` "A" | "B" where the kind has one.
    parted    a group of the ranking (a tie is one line): tUncertainty, up [A above B there, per signal], group,
              artefact [names], afterCascade; first (the first parting); a brief one: then [{t, signals}] - the
              partings after it up to the next told event; vgroups [{label, names}] - a vector's components as one (the label
              names only the components the line holds; one component: its own name)
    outside   the other run's value, in the range, leaves everything the reference ever did (its whole run, whatever
              the window; beyond its min .. max by more than the signal's threshold, for `persist` samples): run, value, refRange [lo, hi], side above / below,
              extreme, beyond (its largest excursion as a share of the reference's range), back (when back inside;
              null: not in the range), vgroups
    relation  two signals of one run (same unit, or both none) that track each other in the reference (the scatter of
              x - y at most TRACK of each one's) - x - y in the other run leaves everything it did in the reference
              and stays out: run, value (x - y then), refRange, extreme, beyond, back, pairs [[x, y]] (relations breaking
              together or sharing a signal are one line)
    jump      a sample-to-sample change in one run only, beyond JUMP_REF x the reference's largest and JUMP_OWN x this
              run's 99th percentile and the signal's threshold: run, size, from, to, refMaxStep, more [{signals, t,
              size}] (jumps of one run within one window are one line); explained "singular" when the singular line
              explains it (then told under it)
    limit     the other run comes to rest on its extreme value (FLAT_RUN equal values or more, its min or max), having
              travelled there since the runs parted and arrived at once (a noise-free signal: a last change larger
              than its threshold - a settle arrives by single digits), while the reference moves: run, value, side
              upper / lower, duration, until (null: to the end)
    state     a level signal (texts, a few whole values, or at most 32 distinct numbers - a scheduled gain, a flag)
              whose HELD values differ: run (the one that switched), was, a, b, textA, textB, otherSwitch (when the
              other run makes the same switch - later or earlier; null: a value it does not have then), lag, back (the
              same again from; null: not in the range), rank (its place in the ranking - no parted line for it),
              scheduledBy {name, levels: [{from, to, at}]} (the one parted signal on whose crossing of one level each
              switch comes in both runs); level signals switching alike together are one line
    runaway   |A - B| keeps doubling at a steady pace (an exponential, not a ramp): doubling (s), factor, run
    nodata    a signal's numbers stop ("nosamples") in one run only while the other has numbers after: run, cause; or one
              run has a hole in its numbers inside the range where the other has samples - a hole both have is no line
              (cause "gap", from the item's `gaps` - svcore/divergence.py `gaps`): t0, t1 (the hole; with count > 1
              holes, the longest), count
    ends      one run ends early: run, by (s), end, otherEnd
    singular  an EXPLANATION: the middle angle of an Euler triple (roll, pitch, yaw by name) within vectors.LOCK_DEG of
              +-90 in one run only: run, value (deg), margin, triple {roll, pitch, yaw}, artefacts [{t, kind,
              signals}] - the other two angles' partings and jumps from there, folded under it (their ranked items
              `artefact: "singular"`). The account notices the break without it (the jumps)
    cascade   from more than one window after the first parting, the moment from which more than half of the signals
              not yet parted (and at least 3) part within one window - unless a signal both runs share moves there far
              more than it usually does (the two systems answering a common input): t1, count, of, window; ranked items
              after it afterCascade; no parted / outside / runaway line of their own from its start (`storyLeft`)
    drift     signals whose A - B is a random walk (`_walk`: two sums of independent noise - a charge counted from a noisy
              current - part truly, by nothing that happened): one quiet line of them all, at the first one's parting;
              no other event of theirs, not counted in the cascade, `first` only when nothing else parted; their ranked
              items `drift: "walk"`
    copy      signals whose two runs were exact copies of each other until t and stop being copies there (the core's
              `copy`: a duplicated log that then carries its own noise) - never a change of level: one line for those
              that stop at one moment (signals, tUncertainty); a fair first parting ("one recording until t")
    Every state / limit / outside / runaway / relation / jump line may carry `after` {kind, signals, t, dt}: the
    nearest earlier event or parting among the signals related to it by the data (itself, what its difference
    follows in the ranking, its chain predecessors, its scheduler) - an order, never a cause.

The brief account (`brief: true`, `account`): every state, relation, jump, singular, limit, runaway, cascade, ends,
nodata, drift; one outside (the first at least OUTSIDE_BRIEF beyond the reference's range); the partings between two told
events as one line. At most 2 E + 1 lines (E its other events), a subset of the full story in its order.
`lookFirst` {parted, event}: the first parting, and the first thing the other run did that the reference never did.

An order of events, never a cause: the first parting and the first event are where to look."""
import re
from typing import Callable, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np

from svcore.divergence import FLAT_RUN, difference, first_run
from svcore.vectors import LOCK_DEG, near_lock, quat_angle

Series = Tuple[np.ndarray, np.ndarray]

OUTSIDE_BRIEF = 0.5     # an `outside` in the brief account: its largest excursion beyond the reference's range is at
                        # least this share of that range (half of all the reference spans again: another operating
                        # region, not a margin) - what is TOLD; every outside is detected and in the full story
CASCADE_SHARE = 0.5     # the cascade: more than this share of the signals not yet parted ...
CASCADE_MIN = 3         # ... and at least this many ...
CASCADE_WINDOW = 0.02   # ... part within this share of the range (at least CASCADE_PERIODS coarser sample periods)
CASCADE_PERIODS = 5
DOUBLINGS = 6           # runaway: this many doublings of |A - B| in a row ...
PACE = (0.6, 1.5)       # ... each taking between these times the one before ...
DRIFT = 1.5             # ... and the last at most this times the first: a steady pace, an exponential (a power of time
                        # t^n slows each doubling by 2^(1/n): over 6 doublings t^4 slows 2.4 x, t^8 1.5 x - not a runaway)
ENDS_PERIODS = 5        # a run (or a signal's samples) ending more than this many sample periods before the other's
QUAT_NAME = "attitude angle A to B ({}) [deg]"


def _f(x) -> np.ndarray:
    return np.asarray(x, dtype=np.float64)


def _in(t: np.ndarray, r0: float, r1: float) -> np.ndarray:
    return (t >= r0) & (t <= r1)


def _at(t: np.ndarray, y: np.ndarray, at: float) -> Optional[float]:
    """The value held at `at` (the last sample at or before it)."""
    i = int(np.searchsorted(t, at, side="right")) - 1
    return float(y[i]) if 0 <= i < len(y) and np.isfinite(y[i]) else None


def _before(t: np.ndarray, y: np.ndarray, at: float) -> Optional[float]:
    """The value held just before `at`: the last sample BEFORE it - an index, never `at` minus a constant (at epoch
    times, 1.7e9 s, a step of 1e-9 s is below the float's spacing and is `at` itself)."""
    i = int(np.searchsorted(t, at, side="left")) - 1
    return float(y[i]) if 0 <= i < len(y) and np.isfinite(y[i]) else None


# ------------------------------------------------------------------ the attitude, by the signals' names
def _key(name: str) -> Optional[Tuple[str, str, Optional[str]]]:
    """(the group's key, its role, its unit) of an attitude signal's name, as the objects' detection reads names."""
    from svcore.objects import parse_name
    hit = parse_name(name).get("hit")
    if not hit or hit["role"] not in ("roll", "pitch", "yaw", "qw", "qx", "qy", "qz"):
        return None
    key = ".".join(x for x in (hit.get("prefix"), hit.get("sub")) if x)
    return key, hit["role"], (hit.get("unit") or {}).get("unit")


def groups(names: Sequence[str]) -> Dict[str, Dict[str, Tuple[str, Optional[str]]]]:
    """{key: {role: (name, unit)}} of the attitude signals among these names (the first name of each role)."""
    out: Dict[str, Dict[str, Tuple[str, Optional[str]]]] = {}
    for n in names:
        k = _key(n)
        if k:
            out.setdefault(k[0], {}).setdefault(k[1], (n, k[2]))
    return out


def attitude_angles(pairs: Sequence[Tuple[str, Series, Series]], res: Dict) -> List[str]:
    """For each quaternion (w, x, y, z by name) both runs have, one of whose components parted: the angle between the
    two runs' attitudes, ranked as a signal of its own (`pseudo: "attitudeAngle"`, `of` its four names). It parts
    when its first component parts (the attitudes differ when any component does: the same time, uncertainty and
    regime); its size is the angle (deg, `peak` / `atEnd`), on both runs' samples (A already on B's clock). Not a
    divergence of its own: an angle is never below 0, so a running level of it would read noise as a parting. The
    ranking's ties are made again. Returns the names added."""
    by = {n: (a, b) for n, a, b in pairs}
    parted = {x["name"]: x for x in res["ranked"]}
    added = []
    for key, g in groups(list(by)).items():
        roles = ("qw", "qx", "qy", "qz")
        if not all(r in g for r in roles):
            continue
        names = [g[r][0] for r in roles]
        first = min((parted[n] for n in names if n in parted), key=lambda x: x["t"], default=None)
        if first is None:
            continue
        sa = [(_f(by[n][0][0]), _f(by[n][0][1])) for n in names]
        sb = [(_f(by[n][1][0]), _f(by[n][1][1])) for n in names]
        lo = max(max(float(s[0][0]) for s in sa), max(float(s[0][0]) for s in sb))
        hi = min(min(float(s[0][-1]) for s in sa), min(float(s[0][-1]) for s in sb))
        u = _union(sa[0][0][_in(sa[0][0], lo, hi)], sb[0][0][_in(sb[0][0], lo, hi)])
        ang = quat_angle(np.array([np.interp(u, t, y) for t, y in sa]), np.array([np.interp(u, t, y) for t, y in sb]))
        m = _in(u, res["range"]["t0"], res["range"]["t1"]) & np.isfinite(ang) if "range" in res else np.isfinite(ang)
        if not m.any():
            continue
        j, e = int(np.flatnonzero(m)[np.argmax(ang[m])]), int(np.flatnonzero(m)[-1])
        name = QUAT_NAME.format(key or "attitude")
        res["ranked"].append({"name": name, "status": "parted", "pseudo": "attitudeAngle", "of": names,
                              "t": first["t"], "tUncertainty": first.get("tUncertainty", 0.0), "up": True,
                              "by": "components", "regime": first.get("regime"), "rate": first.get("rate"),
                              "peak": {"t": float(u[j]), "d": float(ang[j])}, "atEnd": {"t": float(u[e]), "d": float(ang[e])}})
        added.append(name)
    if added:
        from svcore.divergence import ties
        res["ranked"].sort(key=lambda x: (x["t"], x["name"]))
        res["groups"] = ties(res["ranked"])
    return added


def _degrees(ys: Sequence[np.ndarray], unit: Optional[str]) -> bool:
    """Whether a triple is in radians: by its unit, else by its size (every value within +-3.3: radians)."""
    if unit:
        return unit.lower().startswith("rad")
    return all(float(np.nanmax(np.abs(y))) <= 3.3 for y in ys if len(y) and np.isfinite(y).any())


# ------------------------------------------------------------------ the kinds
def _outside(name: str, ref: Series, oth: Series, x: Dict, r0: float, r1: float, persist: int, run: str) -> Optional[Dict]:
    """The other run, within the range looked at, beyond everything the reference EVER did - its whole run as opened,
    whatever the window (a span asked for, up to an event): "left everything A did" is a claim about the recording,
    and a window must not make it stronger. (A file cropped before it is opened is all the reference there is.)"""
    tr, yr = ref
    to, yo = oth
    mr, mo = np.isfinite(yr), _in(to, r0, r1)
    if not mr.any() or not mo.any():
        return None
    lo, hi, thr = float(yr[mr].min()), float(yr[mr].max()), float(x.get("threshold") or 0.0)
    yy, tt = yo[mo], to[mo]
    with np.errstate(invalid="ignore"):
        over = (yy > hi + thr) | (yy < lo - thr)
    i = first_run(over, 0, len(yy), persist)
    if i is None:
        return None
    with np.errstate(invalid="ignore"):
        excess = np.fmax(yy - hi, lo - yy)
    j = i + int(np.nanargmax(excess[i:]))
    back = first_run(~over & np.isfinite(yy), i, len(yy), persist)
    return {"t": float(tt[i]), "kind": "outside", "signals": [name], "run": run, "value": float(yy[i]),
            "refRange": [lo, hi], "side": "above" if yy[i] > hi else "below", "extreme": float(yy[j]),
            "beyond": float(excess[j]) / _scale(lo, hi, thr), "back": None if back is None else float(tt[back])}


def _scale(lo: float, hi: float, thr: float) -> float:
    """The reference's own scale for "how far beyond": the width of its range, else (a constant) its size."""
    return (hi - lo) if hi > lo else max(abs(lo), abs(hi), thr, 1e-300)


def _flat(y: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The runs of equal values of FLAT_RUN samples or more: (starts, ends exclusive, values)."""
    if len(y) < FLAT_RUN:
        return np.zeros(0, int), np.zeros(0, int), np.zeros(0)
    new = np.r_[True, y[1:] != y[:-1]]
    starts = np.flatnonzero(new)
    ends = np.r_[starts[1:], len(y)]
    keep = (ends - starts) >= FLAT_RUN
    return starts[keep], ends[keep], y[starts[keep]]


def _inner_hold(y: np.ndarray) -> int:
    """The longest run of equal values (FLAT_RUN or more) at a value that is not the series' own min or max."""
    if not len(y):
        return 0
    s, e, v = _flat(y)
    lo, hi = float(np.min(y)), float(np.max(y))
    return max((int(b - a) for a, b, val in zip(s, e, v) if val not in (lo, hi)), default=0)


def _limit(name: str, ref: Series, oth: Series, r0: float, r1: float, run: str, x: Dict) -> Optional[Dict]:
    tr, yr = ref
    to, yo = oth
    m = _in(to, r0, r1) & np.isfinite(yo)
    if m.sum() < FLAT_RUN:
        return None
    tt, yy = to[m], yo[m]
    s, e, v = _flat(yy)
    lo, hi = float(yy.min()), float(yy.max())
    # holding a value is this signal's ordinary behaviour when it holds values that are not its extremes for as long,
    # in either run (a nose held while hovering, a sample-and-hold value): resting on its lowest then is no limit - a
    # limit holds longer than the signal ever holds a value between its extremes
    mr = _in(tr, r0, r1) & np.isfinite(yr)
    usual = max(_inner_hold(yy), _inner_hold(yr[mr]))
    for a, b, val in zip(s, e, v):
        if val not in (lo, hi) or b - a <= usual:
            continue
        t0, t1 = float(tt[a]), float(tt[b - 1])
        # it TRAVELLED there after the runs parted (a run that only stays where both were - its extreme by chance - is
        # not resting on a limit: the other one left)
        was = _at(to, yo, x["t"])
        thr = float(x.get("threshold") or 0.0)
        if t0 < x["t"] or was is None or abs(was - float(val)) <= thr:
            continue
        # and it arrived at once (cut off), not by settling: a noise-free signal settling onto a value arrives in
        # steps of one written digit, below its threshold (1.5 of them); a limit cuts a change larger than that
        if x.get("regime") == "noiseFree" and a > 0 and abs(float(yy[a]) - float(yy[a - 1])) <= thr:
            continue
        # the reference there: moving (not resting) for most of the stretch - a level both hold is no limit
        w = _in(tr, t0, t1) & np.isfinite(yr)
        if w.sum() >= 2 and float(np.mean(np.diff(yr[w]) != 0)) > 0.5:
            return {"t": t0, "kind": "limit", "signals": [name], "run": run, "value": float(val),
                    "side": "upper" if val == hi else "lower", "duration": t1 - t0,
                    "until": t1 if b < len(yy) else None}
    return None


def _singular(g: Dict[str, Tuple[str, Optional[str]]], by: Dict[str, Tuple[Series, Series]], ref: int,
              r0: float, r1: float, run: str) -> Optional[Dict]:
    names = [g[r][0] for r in ("roll", "pitch", "yaw")]
    pr, po = by[names[1]][ref], by[names[1]][1 - ref]
    rad = _degrees([by[n][i][1] for n in names for i in (0, 1)], g["pitch"][1])

    def lock(s: Series) -> np.ndarray:
        y = s[1]
        z = np.zeros(len(y))
        return near_lock(np.vstack([z, y, z]), "321", rad) & _in(s[0], r0, r1)
    lr, lo_ = lock(pr), lock(po)
    if lr.any() == lo_.any():
        return None                                    # neither, or both: nothing one run does alone
    if lr.any():                                       # the reference itself: said all the same (the angles' artefact
        po, lo_, run = pr, lr, ("A" if ref == 0 else "B")   # concerns the data, whichever run is the reference)
    lk = lo_
    i = int(np.argmax(lk))
    val = float(np.degrees(po[1][i]) if rad else po[1][i])
    return {"t": float(po[0][i]), "kind": "singular", "signals": names, "run": run, "value": val, "margin": LOCK_DEG,
            "triple": {"roll": names[0], "pitch": names[1], "yaw": names[2]}}


def _gaps(x: Dict, r0: float, r1: float, pair: Optional[Tuple[Series, Series]] = None) -> List[Dict]:
    """A judged item's holes (`gaps`, svcore/divergence.py: where one run had no samples for far longer than usual -
    no data, never compared) that begin inside [r0, r1) and where the OTHER run has samples (a hole both runs have at
    that moment is nobody's: no line): one nodata line a run - the hole, or with many the count and the longest - at
    the first one's start."""
    out = []
    for run in ("A", "B"):
        hs = [g for g in x.get("gaps") or [] if g["run"] == run and r0 <= g["t0"] < r1]
        if pair is not None:
            to, yo = pair[1] if run == "A" else pair[0]
            hs = [g for g in hs if not _also_hole(to[np.isfinite(yo)], g["t0"], g["t1"])]
        if hs:
            big = max(hs, key=lambda g: g["t1"] - g["t0"])
            out.append({"t": float(hs[0]["t0"]), "kind": "nodata", "signals": [x["name"]], "run": run, "cause": "gap",
                        "t0": float(big["t0"]), "t1": float(big["t1"]), "count": len(hs)})
    return out


def _also_hole(tf: np.ndarray, t0: float, t1: float) -> bool:
    """Whether the other run's SAME signal has a hole of its own there: among its numbers' times from the last at or
    before t0 to the first at or after t1, a step of half the hole or more (a resampled copy's grid puts its hole's
    edges a sample apart - the same hole, not numbers inside it)."""
    i, j = int(np.searchsorted(tf, t0, "right")) - 1, int(np.searchsorted(tf, t1, "left"))
    seg = tf[max(i, 0):min(j, len(tf) - 1) + 1]
    if len(seg) < 2:
        return True
    return float(np.max(np.diff(seg))) >= 0.5 * (t1 - t0) or float(seg[0]) > t0 + 0.5 * (t1 - t0) or \
        float(seg[-1]) < t1 - 0.5 * (t1 - t0)


def _nodata(name: str, a: Series, b: Series, r0: float, r1: float, period: float) -> List[Dict]:
    """A signal's numbers stop ("nosamples") in one run only - told only while the OTHER run still has numbers after
    that moment: where both have stopped, nothing is one run's (a run that ended is the `ends` line, once; an export
    pads a slow signal with NaN up to the common end). A stretch of not-a-number inside the run is a hole in its
    numbers - the analysis's own `gaps` (`_gaps`), read on its numbers' times: rows of another signal between a
    signal's own (an interleaved CSV) are no hole."""
    out = []
    last = {}
    for run, (t, y) in (("A", a), ("B", b)):
        ok = np.flatnonzero(np.isfinite(y))
        last[run] = float(t[ok[-1]]) if len(ok) else -np.inf          # its last number
    for run, (t, y) in (("A", a), ("B", b)):
        o = "B" if run == "A" else "A"
        if len(t) and last[o] - last[run] > ENDS_PERIODS * period and r0 <= last[run] < r1:
            out.append({"t": last[run], "kind": "nodata", "signals": [name], "run": run, "cause": "nosamples"})
    return out


def _union(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """np.union1d(x, y) - the sorted distinct times of both; when both are one strictly increasing grid (two runs of
    one simulation), that grid itself, without sorting two million times (IV perf)."""
    if len(x) == len(y) and np.array_equal(x, y) and bool(np.all(x[1:] > x[:-1])):
        return np.asarray(x)
    return np.union1d(x, y)


def _held(t: np.ndarray, y: np.ndarray, u: np.ndarray) -> np.ndarray:
    """A level signal's value held at the times `u` (its last sample at or before each). When `u` are its own last
    samples (two runs on one grid), those samples' values - the same numbers without a search per time (IV perf)."""
    k = len(t) - len(u)
    if (k >= 0 and len(u) and np.array_equal(t[k:], u) and bool(np.all(t[k + 1:] > t[k:-1]))
            and bool(np.all(t[1:k + 1] >= t[:k]))):           # sorted, its last ones strictly: the search finds each
        return y[k:]
    return y[np.clip(np.searchsorted(t, u, side="right") - 1, 0, len(y) - 1)]


def _entries(t: np.ndarray, y: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """When a level signal enters each of its values: (times, values) - its first sample, then every change."""
    ok = np.isfinite(y)
    t, y = t[ok], y[ok]
    if not len(y):
        return t, y
    i = np.r_[0, np.flatnonzero(np.diff(y) != 0) + 1]
    return t[i], y[i]


def _state(name: str, a: Series, b: Series, x: Dict, labels: Dict[str, Tuple[Dict, Dict]], rank: int,
           persist: int) -> Optional[Dict]:
    """A level signal's parting told as values: the run that switched at the parting (`run`), from what (`was`) to
    what, the other run's value then; when the other run makes the same switch later (or made it earlier, before the
    switching run entered the value it left), `otherSwitch` (its time) and `lag` (otherSwitch - t): a switch EARLIER
    or LATER - else `otherSwitch` null: a value the other run does not have then. The ranked item it is: `rank`."""
    # a level signal holds its value between samples: the parting is where the HELD values first differ (the ranking
    # compares on both runs' samples by linear interpolation - a step sampled at two times differs between them);
    # looked for from a little before the ranking's time; none: no state line (the parting stays a parted line)
    per = max(float(np.median(np.diff(a[0]))) if len(a[0]) > 1 else 0.0, float(np.median(np.diff(b[0]))) if len(b[0]) > 1 else 0.0)
    t0 = x["t"] - (x.get("tUncertainty") or 0.0) - 2 * per
    if len(a[0]) and len(b[0]):
        t0 = max(t0, float(a[0][0]), float(b[0][0]))     # never before both runs have a sample (M9: "is - in B")
    u = _union(a[0][a[0] >= t0], b[0][b[0] >= t0])
    if not len(u):
        return None
    ha, hb = _held(a[0], a[1], u), _held(b[0], b[1], u)
    diff = np.flatnonzero((ha != hb) & np.isfinite(ha) & np.isfinite(hb))
    if not len(diff):
        return None
    t = float(u[diff[0]])
    la, lb = labels.get(name) or ({}, {})
    va, vb = _at(a[0], a[1], t), _at(b[0], b[1], t)

    def before(s: Series) -> Optional[float]:
        return _before(s[0], s[1], t)
    run = "B" if before(b) != vb or before(a) == va else "A"
    mine, theirs = (b, a) if run == "B" else (a, b)
    new, was = (vb, before(b)) if run == "B" else (va, before(a))
    te, ve = _entries(*mine)
    since = float(te[te < t][-1]) if (te < t).any() else -np.inf        # when the switching run entered `was`
    to, vo = _entries(*theirs)
    hit = to[(to > since) & (vo == new) & (to != t)] if new is not None else to[:0]
    other = float(hit[0]) if len(hit) else None

    def text(v: Optional[float], lab: Dict) -> Optional[str]:
        return lab.get(int(v)) if v is not None and float(v).is_integer() else None
    # when the two agree again (the same value, both runs, for `persist` of their samples): an event that ENDS
    u = _union(a[0][a[0] >= t], b[0][b[0] >= t])
    back = None
    if len(u):
        k = first_run(_held(a[0], a[1], u) == _held(b[0], b[1], u), 0, len(u), persist)
        back = None if k is None else float(u[k])
    return {"t": t, "kind": "state", "signals": [name], "run": run, "a": va, "b": vb, "textA": text(va, la),
            "textB": text(vb, lb), "was": was, "otherSwitch": other, "lag": None if other is None else other - t,
            "back": back, "tUncertainty": 0.0, "rank": rank}


WALK_MIN = 30           # a random walk is judged on at least this many increments of the difference
WALK_TREND = 3.0        # no trend: |mean increment| at most this many standard errors (sigma / sqrt(n)) - a ramp is a trend
WALK_LAG = 0.3          # independent increments: |lag-1 autocorrelation| at most this (plain noise differenced: -0.5; a
                        # curve: near 1; independent noise: 0 within 1 / sqrt(n))
WALK_EVENT = 6.0        # no event: no increment beyond this many robust sigmas from the median (a step, a jump)
WALK_SIZE = 3.0         # and the walk explains its size: the difference stays within this many sigma x sqrt(n) of its start
WALK_GROWS = (0.4, 2.5)  # and it grows like a walk: over a tenth of the run its changes' variance is this share of what that
                        # many independent increments give (a walk: 1, spread +-0.4; a slow wander that comes back -
                        # filtered noise - stays far below: 0.2)


def _walk(a: Series, b: Series, r0: float, r1: float) -> Optional[Dict]:
    """Whether A - B is a random walk - the running sum of independent noise, as two integrals of each run's own noise
    (a charge counted from a noisy current, a distance from a noisy speed) always are: they part, truly, and by
    nothing that happened. Read on the coarser run's own samples (an interpolation between samples would correlate
    the increments): the difference's increments have no trend (|mean| <= WALK_TREND standard errors), are independent
    (|lag-1 autocorrelation| <= WALK_LAG), hold no event (none beyond WALK_EVENT robust sigmas) and explain its size
    (|d - d0| <= WALK_SIZE sigma sqrt(n)), and it grows as a walk does (the variance ratio over a tenth of the run,
    WALK_GROWS - filtered noise that wanders and comes back is no walk). {sigma, n} or None. A real ramp is a trend, a step or a jump is an event,
    plain measurement noise differenced is anti-correlated (-0.5): none of them is a walk."""
    (ta, ya), (tb, yb) = a, b
    lo, hi = max(r0, float(ta[0]) if len(ta) else np.inf, float(tb[0]) if len(tb) else np.inf), \
        min(r1, float(ta[-1]) if len(ta) else -np.inf, float(tb[-1]) if len(tb) else -np.inf)
    ma, mb = _in(ta, lo, hi), _in(tb, lo, hi)
    g = ta[ma] if ma.sum() <= mb.sum() else tb[mb]
    if len(g) < WALK_MIN + 1:
        return None
    d = np.interp(g, ta, ya) - np.interp(g, tb, yb)
    if not np.isfinite(d).all():
        return None
    s_ = float(np.max(np.abs(d))) or 1.0          # every test below is a ratio: read on d / its size (1e300 overflows)
    d = d / s_
    inc = np.diff(d)
    n = len(inc)
    sig = float(np.std(inc))
    mad = 1.4826 * float(np.median(np.abs(inc - np.median(inc))))
    if sig <= 0 or mad <= 0:
        return None
    if abs(float(np.mean(inc))) > WALK_TREND * sig / np.sqrt(n):
        return None
    lag = float(np.mean((inc[:-1] - inc.mean()) * (inc[1:] - inc.mean()))) / sig ** 2
    if abs(lag) > WALK_LAG or float(np.max(np.abs(inc - np.median(inc)))) > WALK_EVENT * mad:
        return None
    if float(np.max(np.abs(d - d[0]))) > WALK_SIZE * sig * np.sqrt(n):
        return None
    L = max(4, n // 10)
    vr = float(np.var(d[L:] - d[:-L])) / (L * sig ** 2)
    if not WALK_GROWS[0] <= vr <= WALK_GROWS[1]:
        return None
    return {"sigma": sig * s_, "n": n}


def few_levels(a: Series, b: Series) -> bool:
    """A level signal by its values: at most DISCRETE_LEVELS distinct values in both runs together (the resolution
    code's notion of levels: a gain scheduled in steps, a flag, a mode as a number)."""
    from svcore.divergence import DISCRETE_LEVELS
    # IV perf: a strided look first - more distinct values in a part than levels allow means more in the whole (the
    # same answer); a continuous signal is told by it without sorting all its samples (half the story's time at scale)
    for y in (a[1], b[1]):
        part = y[::max(1, len(y) // LEVELS_PEEK)]
        if len(np.unique(part[np.isfinite(part)])) > DISCRETE_LEVELS:
            return False
    v = np.concatenate([a[1][np.isfinite(a[1])], b[1][np.isfinite(b[1])]])
    return 1 < len(np.unique(v)) <= DISCRETE_LEVELS if len(v) else False


LEVELS_PEEK = 1024      # samples few_levels looks at first


def _runaway(name: str, a: Series, b: Series, x: Dict, r1: float) -> Optional[Dict]:
    ta, ya, tb, yb = _f(a[0]), _f(a[1]), _f(b[0]), _f(b[1])
    if len(ta) < 2 or len(tb) < 2:
        return None
    lo, hi = max(float(ta[0]), float(tb[0])), min(float(ta[-1]), float(tb[-1]), r1)
    if hi <= x["t"]:
        return None
    _, u, va, vb, d = difference(ta, ya, tb, yb, lo, hi, name)
    k0 = int(np.searchsorted(u, x["t"]))
    m = np.maximum.accumulate(np.where(np.isfinite(d[k0:]), np.abs(d[k0:]), 0.0))
    thr = float(x.get("threshold") or 0.0)
    if not len(m) or thr <= 0 or m[-1] <= 2 * thr:
        return None
    n = int(np.floor(np.log2(m[-1] / thr)))
    levels = thr * 2.0 ** np.arange(1, n + 1)
    tk = u[k0 + np.searchsorted(m, levels)]
    dt = np.diff(tk)
    per = 1.0 / (x.get("rate") or 1e9)
    for j in range(len(dt) - DOUBLINGS + 1):
        w = dt[j:j + DOUBLINGS]
        if (w <= 1.5 * per).any():
            continue
        r = w[1:] / w[:-1]
        if (r >= PACE[0]).all() and (r <= PACE[1]).all() and w[-1] <= DRIFT * w[0]:
            e = j + DOUBLINGS
            while e < len(dt) and dt[e] > 1.5 * per and PACE[0] <= dt[e] / dt[e - 1] <= PACE[1] and dt[e] <= DRIFT * dt[j]:
                e += 1
            i0, i1 = (int(np.searchsorted(u, tk[j])), int(np.searchsorted(u, tk[e])))
            i1 = min(i1, len(u) - 1)
            run = "A" if abs(va[i1] - va[i0]) >= abs(vb[i1] - vb[i0]) else "B"
            return {"t": float(tk[j]), "kind": "runaway", "signals": [name], "run": run,
                    "doubling": float(np.median(dt[j:e])), "factor": float(2.0 ** (e - j))}
    return None


SHARED_JUMP = 3.0       # a shared signal "moves" at a moment when its change across one window there is more than this
                        # many times its median change across windows of that length (a step of a common input)


def _shared_moves(same: Sequence[Tuple[Series, Series]], r0: float, r1: float, win: float) -> Callable[[float], bool]:
    """Whether a signal both runs have alike (a common input, a command) moves at a moment much more than it usually
    does over one window - in BOTH runs (a common input is common: read in one run only, the answer would depend on
    which run is A): a burst of partings there is the two systems answering that common change, not a cascade.
    The usual change: the median |change| over windows of that length along the range."""
    def test(t: np.ndarray, y: np.ndarray) -> Optional[Tuple[np.ndarray, np.ndarray, float]]:
        m = _in(t, r0, r1) & np.isfinite(y)
        if m.sum() < 4:
            return None
        tt, yy = t[m], y[m]
        grid = np.arange(tt[0], tt[-1] - win, win)
        if len(grid) < 3:
            return None
        steps = np.abs(np.interp(grid + win, tt, yy) - np.interp(grid, tt, yy))
        return tt, yy, float(np.median(steps))
    tests = []
    for sa, sb in same:
        ta, tb = test(*sa), test(*sb)
        if ta is not None and tb is not None:
            tests.append((ta, tb))

    def one(tst: Tuple[np.ndarray, np.ndarray, float], at: float) -> bool:
        tt, yy, usual = tst
        d = abs(float(np.interp(at + 0.5 * win, tt, yy)) - float(np.interp(at - win, tt, yy)))
        return d > SHARED_JUMP * usual and d > 0

    def moves(at: float) -> bool:
        return any(one(ta, at) and one(tb, at) for ta, tb in tests)
    return moves


def _cascade(ranked: List[Dict], compared: int, before: int, r0: float, r1: float,
             shared: Optional[Sequence[Tuple[Series, Series]]] = None) -> Optional[Dict]:
    """The earliest parting more than one window after the first parting from which more than half of the signals not
    parted before it, and at least CASCADE_MIN, part within the window. A chain parting one by one never makes one;
    what parts within one window of the first parting is that parting's own spread (a step that reaches every signal
    of a loop at once), not a cascade; nor is a burst at a moment a signal both runs share moves far more than it
    usually does (`_shared_moves`: the two systems answering a common input, a command's step)."""
    if len(ranked) < CASCADE_MIN:
        return None
    per = max(1.0 / (x.get("rate") or 1e9) for x in ranked)
    win = max(CASCADE_WINDOW * (r1 - r0), CASCADE_PERIODS * per)
    ts = np.array([x["t"] for x in ranked])
    moves = _shared_moves(shared or [], r0, r1, win)
    g0 = ranked[0].get("group", 0)
    for i, x in enumerate(ranked):
        if x.get("group", 0) == g0 or x["t"] - ranked[0]["t"] <= win:
            continue                                          # the first parting's own spread, not a cascade
        left = compared - before - i                          # not parted before this one
        n = int(np.searchsorted(ts, x["t"] + win, side="right")) - i
        if n >= CASCADE_MIN and n > CASCADE_SHARE * left and not moves(x["t"]):
            return {"t": float(x["t"]), "kind": "cascade", "signals": [y["name"] for y in ranked[i:i + n]],
                    "t1": float(x["t"] + win), "count": n, "of": left, "window": win}
    return None


def _together(xs: List[Dict], step: float) -> List[List[Dict]]:
    """Items in time order, in groups of those within one coarsest sample (or their uncertainty) of the group's first."""
    out: List[List[Dict]] = []
    for x in sorted(xs, key=lambda x: x["t"]):
        if out and x["t"] - out[-1][0]["t"] <= max(step, float(out[-1][0].get("tUncertainty") or 0.0)) * (1 + 1e-9):
            out[-1].append(x)
        else:
            out.append([x])
    return out


def _identical(sa: Series, sb: Series) -> bool:
    """The two runs hold the very same samples where both have them (one run may be longer)."""
    (ta, ya), (tb, yb) = sa, sb
    if not len(ta) or not len(tb):
        return False
    lo, hi = max(float(ta[0]), float(tb[0])), min(float(ta[-1]), float(tb[-1]))
    tol = 1e-9 * max(1.0, abs(lo), abs(hi))
    ia = slice(int(np.searchsorted(ta, lo - tol)), int(np.searchsorted(ta, hi + tol, "right")))
    ib = slice(int(np.searchsorted(tb, lo - tol)), int(np.searchsorted(tb, hi + tol, "right")))
    return (ia.stop - ia.start == ib.stop - ib.start > 1 and np.array_equal(ya[ia], yb[ib])
            and bool(np.all(np.abs(ta[ia] - tb[ib]) <= tol)))


def copies(by: Dict[str, Tuple[Series, Series]]) -> Set[str]:
    """The names whose two runs' samples are exactly those of an earlier name (a signal recorded twice: BAT.Volt /
    VoltR) - one fact, counted once. Linear: a key of a few samples each, the whole arrays compared only within a key."""
    seen: Dict[tuple, List[str]] = {}
    out: Set[str] = set()
    for name, ((ta, ya), (tb, yb)) in by.items():
        key = tuple((len(y), y[:: max(1, len(y) // 8)][:9].tobytes()) for y in (ta, ya, tb, yb))
        for o in seen.get(key, []):
            (oa, oya), (ob, oyb) = by[o]
            if all(np.array_equal(p, q, equal_nan=True) for p, q in ((ta, oa), (ya, oya), (tb, ob), (yb, oyb))):
                out.add(name)
                break
        else:
            seen.setdefault(key, []).append(name)
    return out


# ------------------------------------------------------------------ the account
def story(pairs: Sequence[Tuple[str, Series, Series]], res: Dict, r0: float, r1: float, *, reference: str = "A",
          persist: int = 3, labels: Optional[Dict[str, Tuple[Dict, Dict]]] = None, states: Optional[Set[str]] = None,
          ends: Optional[Dict[str, float]] = None, k: float = 4.0, floor: float = 0.0) -> Dict:
    """The events and the account: {"story": [events in time order], "storyLeft": partings not given a line of their
    own}. Marks the ranked items (`artefact`, `afterCascade`). `pairs` as divergence() got them (A on B's clock);
    `labels` the state signals' texts by name (A's, B's: their codes may differ), `states` the names of state signals, `ends` where each run ends."""
    labels, states = labels or {}, set(states or ())
    ref = 0 if reference == "A" else 1
    other = "B" if ref == 0 else "A"
    ranked = res["ranked"]
    by = {n: ((_f(a[0]), _f(a[1])), (_f(b[0]), _f(b[1]))) for n, a, b in pairs}
    parted = {x["name"]: x for x in ranked}
    lv: Dict[str, bool] = {}

    def few(name: str) -> bool:               # IV perf: few_levels once per signal (the relations ask again)
        if name not in lv:
            lv[name] = few_levels(*by[name])
        return lv[name]
    events: List[Dict] = []
    period = max([1.0 / x["rate"] for key in ("ranked", "same", "already") for x in res[key] if x.get("rate")] or [0.0])
    for g in groups(list(by)).values():
        if all(r in g for r in ("roll", "pitch", "yaw")) and g["pitch"][0] in parted:
            ev = _singular(g, by, ref, r0, r1, other)
            if ev:
                events.append(ev)
                for r in ("roll", "yaw"):
                    y = parted.get(g[r][0])
                    if y is not None and y["t"] >= ev["t"] - (y.get("tUncertainty") or 0.0):
                        y["artefact"] = "singular"
    walks: List[str] = []
    exact: Dict[str, float] = {}             # a level signal's switch, exact to the sample: the ranking says the same
    copied = [x for x in ranked if x.get("copy")]    # copies until t (the core's `copy`): said as that, nothing else
    for name, x in parted.items():
        if name not in by or x.get("copy"):
            continue
        sa, sb = by[name]
        s_ref, s_oth = (sa, sb) if ref == 0 else (sb, sa)
        if not x.get("artefact") and not x.get("pseudo") and name not in states and not few(name) \
                and _walk(sa, sb, r0, r1) is not None:
            walks.append(name)                       # two sums of noise drifting apart: one quiet line, no events
            continue
        if not x.get("artefact") and (name in states or few(name)):   # levels: values, never a range or a growth
            ev = _state(name, sa, sb, x, labels, ranked.index(x) + 1, persist)
            if ev is not None:
                states.add(name)
                events.append(ev)
                if ev["t"] >= r0:
                    exact[name] = ev["t"]
            else:
                states.discard(name)
            continue
        for ev in (_outside(name, s_ref, s_oth, x, r0, r1, persist, other), _limit(name, s_ref, s_oth, r0, r1, other, x),
                   _runaway(name, sa, sb, x, r1), _jump(name, s_ref, s_oth, r0, r1, other, x)):
            if ev:
                events.append(ev)
    for xs in _together(copied, period):     # copies that stop being copies at one moment: one line, with the count
        events.append({"t": min(x["t"] for x in xs), "kind": "copy", "signals": [x["name"] for x in xs],
                       "tUncertainty": max(float(x.get("tUncertainty") or 0.0) for x in xs)})
    if exact:                                # one source for the table and the account (N-M3)
        from svcore.divergence import ties
        for name, t in exact.items():
            parted[name]["t"], parted[name]["tUncertainty"] = t, 0.0
        ranked.sort(key=lambda x: (x["t"], x["name"]))
        res["groups"] = ties(ranked)
        for e in events:
            if e["kind"] == "state":
                e["rank"] = ranked.index(parted[e["signals"][0]]) + 1
    nd: Dict[Tuple[str, str, float], Dict] = {}
    holes = [ev for key in ("ranked", "same", "already") for x in res[key] for ev in _gaps(x, r0, r1, by.get(x["name"]))]
    for name, (sa, sb) in by.items():
        for ev in _nodata(name, sa, sb, r0, r1, period) + [e for e in holes if e["signals"] == [name]]:
            key = (ev["run"], ev["cause"], float(round(ev["t"] / max(period, 1e-9))))
            if key in nd:
                nd[key]["signals"].append(name)
            else:
                nd[key] = ev
    events += list(nd.values())
    if ends and period > 0 and abs(ends["A"] - ends["B"]) > ENDS_PERIODS * period:
        early = "A" if ends["A"] < ends["B"] else "B"
        late = "B" if early == "A" else "A"
        events.append({"t": ends[early], "kind": "ends", "signals": [], "run": early, "by": ends[late] - ends[early],
                       "end": ends[early], "otherEnd": ends[late]})
    events += _relations(by, res, ref, r0, r1, k=k, floor=floor, persist=persist, levels=states, few=few)
    # the cascade counts distinct facts: a signal recorded twice under two names (the same values in both runs) is one
    dup = copies(by) | set(walks)                    # (a walk is no fact with a moment: not counted either)
    # - nor a signal whose two runs hold the very same samples (an input both runs were given, a constant written as a
    # column): it cannot part, and counted among those not yet parted it decided whether 6 of 11 or 6 of 12 parted
    dup |= {n for n, (sa, sb) in by.items() if _identical(sa, sb)}
    compared = sum(1 for k in ("ranked", "same", "already") for x in res[k] if x["name"] not in dup)
    shared = [by[x["name"]] for x in res["same"] if x["name"] in by]
    cas = _cascade([x for x in ranked if x["name"] not in dup], compared,
                   sum(1 for x in res["already"] if x["name"] not in dup), r0, r1, shared)
    for x in ranked:
        if cas and x["t"] > cas["t"]:
            x["afterCascade"] = True
    # a level signal's scheduler: a parted signal that crosses one level at its switches in BOTH runs
    cands = {n: by[n] for n, x in parted.items() if n in by and n not in states and not x.get("pseudo") and not x.get("artefact")}
    sch = _schedulers({e["signals"][0]: by[e["signals"][0]] for e in events if e["kind"] == "state" and e["signals"][0] in by},
                      cands)
    for e in events:
        if e["kind"] == "state" and e["signals"][0] in sch:
            e["scheduledBy"] = sch[e["signals"][0]]
    if walks:
        xs = [parted[n] for n in walks]
        w0 = min(xs, key=lambda x: x["t"])
        events.append({"t": w0["t"], "kind": "drift", "signals": walks, "tUncertainty": w0.get("tUncertainty") or 0.0})
        for x in xs:
            x["drift"] = "walk"
        for x in ranked:                     # a drift has no moment: nothing follows it, it follows nothing (N-M5)
            if x["name"] in walks or (x.get("follows") or {}).get("name") in walks:
                x.pop("follows", None)
    near = max(CASCADE_WINDOW * (r1 - r0), CASCADE_PERIODS * (period or 0.0))
    out = account(events, ranked, res.get("groups") or [], cas, states | set(walks) | {x["name"] for x in copied},
                  vector_groups(list(by)), near,
                  step=period or 0.0)
    _link(out["story"], ranked, res.get("chain") or {})
    out["lookFirst"] = look_first(out["story"], reference)
    return out


# ------------------------------------------------------------------ one fact, one line: vectors
AXES = ("xyz", "ned", "wxyz", "0123", "123", "012")


def vector_groups(names: Sequence[str]) -> List[Dict]:
    """The components of one vector or quaternion by their names alone: names alike but for a last letter or digit
    of one axis set (x / y / z, n / e / d, w / x / y / z, 0..3), at least three of them, the same unit:
    [{label, names, axes {name: axis}}]."""
    by: Dict[Tuple[str, str], List[Tuple[str, str]]] = {}
    for n in names:
        m = re.match(r"^(.*?)\s*(\[[^\]]*\])?\s*$", n)
        bare, unit = (m.group(1), m.group(2) or "") if m else (n, "")
        # an axis letter, or a digit after a letter (q0..q3 - never the digits of a numbered name, s10 .. s13)
        if len(bare) >= 2 and (bare[-1].lower() in "xyzwned" or (bare[-1] in "0123" and bare[-2].isalpha())):
            by.setdefault((bare[:-1], unit), []).append((bare[-1].lower(), n))
    out = []
    for (stem, _unit), got in by.items():
        axes = "".join(sorted(a for a, _ in got))
        if len(got) >= 3 and any(set(axes) <= set(ax) for ax in AXES):
            order = next(ax for ax in AXES if set(axes) <= set(ax))
            got.sort(key=lambda g: order.index(g[0]))
            out.append({"label": _vlabel(stem, [a for a, _ in got]), "names": [nm for _, nm in got],
                        "axes": {nm: a for a, nm in got}})
    return out


def _vlabel(stem: str, axes: Sequence[str]) -> str:
    return f"{stem.rstrip('._- ') or stem} ({', '.join(axes)})"


# ------------------------------------------------------------------ a relation that holds in the reference and breaks
TRACK = 0.1             # x and y track each other in the reference when the scatter of x - y is at most this share of the
                        # scatter of each (the two share at least 99 % of their variance: one is the other up to an
                        # error a tenth of its movement)
REL_SIGNALS = 40        # candidates: per unit, at most this many signals (the earliest parted first) ...
REL_PAIRS = 200         # ... and at most this many pairs in all, one of the two parted (the cost stays linear-ish)
SCREEN_POINTS = 20000   # the tracking screen reads the reference on this many moments
STAY = 0.5              # a broken relation stays broken: x - y outside the reference's range for at least this share of
                        # the time from the break to the range's end (a transient that comes back is not a break)


def _unit(name: str) -> str:
    m = re.search(r"\[([^\]]*)\]\s*$", name)
    return m.group(1).strip() if m else ""


def _diff_series(x: Series, y: Series, name: str, r0: float, r1: float) -> Optional[Series]:
    """x - y on both signals' samples in [r0, r1] (an angle the short way round)."""
    tx, yx, ty, yy = _f(x[0]), _f(x[1]), _f(y[0]), _f(y[1])
    if len(tx) < 2 or len(ty) < 2:
        return None
    lo, hi = max(float(tx[0]), float(ty[0]), r0), min(float(tx[-1]), float(ty[-1]), r1)
    if hi <= lo:
        return None
    _, u, _, _, d = difference(tx, yx, ty, yy, lo, hi, name)
    return u, d


def _relations(by: Dict[str, Tuple[Series, Series]], res: Dict, ref: int, r0: float, r1: float, *, k: float,
               floor: float, persist: int, levels: Set[str], few: Callable[[str], bool]) -> List[Dict]:
    """A relation between two signals of one run that holds in the reference and breaks in the other - found from
    the data alone (an estimate and its truth, a command and its response, two redundant sensors, a filtered signal
    and its raw): same unit (or both none); in the reference the scatter of x - y is at most TRACK of the scatter of x
    and of y; in the other run x - y parts from the reference's x - y (the divergence's own rules, `part_one`, with the
    pair's own threshold), then leaves everything it did in the reference (the `outside` rule on the difference) and
    stays out for at least STAY of the rest. Names only word the line."""
    from svcore.divergence import part_one
    other = "B" if ref == 0 else "A"
    order = {x["name"]: x["t"] for x in res["ranked"] if not x.get("pseudo")}
    compared = [x["name"] for key in ("ranked", "same") for x in res[key] if x["name"] in by and not x.get("pseudo")]
    units: Dict[str, List[str]] = {}
    for n in compared:
        if n not in levels and not few(n):
            units.setdefault(_unit(n), []).append(n)
    cands = []
    for names in units.values():
        names = sorted(names, key=lambda n: order.get(n, np.inf))[:REL_SIGNALS]
        for i, x in enumerate(names):
            for y in names[i + 1:]:
                if x in order or y in order:
                    cands.append((min(order.get(x, np.inf), order.get(y, np.inf)), x, y))
    out = []
    for _, x, y in sorted(cands)[:REL_PAIRS]:
        name = f"{x} - {y}"
        # the screen: scatters read on SCREEN_POINTS evenly spaced moments (a test of whether to look, not a number
        # shown - every sample counts in what follows)
        g = np.linspace(r0, r1, SCREEN_POINTS)
        vx, vy = np.interp(g, *by[x][ref]), np.interp(g, *by[y][ref])
        if min(int(np.isfinite(vx).sum()), int(np.isfinite(vy).sum()), int(np.isfinite(vx - vy).sum())) < 2:
            continue                                  # (a signal of NaN between its numbers - a sparse column): no scatter
        sx, sy = float(np.nanstd(vx)), float(np.nanstd(vy))
        if not (min(sx, sy) > 0 and float(np.nanstd(vx - vy)) <= TRACK * min(sx, sy)):
            continue
        dr = _diff_series(by[x][ref], by[y][ref], x, r0, r1)
        if dr is None or len(dr[0]) < 3:
            continue
        do = _diff_series(by[x][1 - ref], by[y][1 - ref], x, r0, r1)
        if do is None or len(do[0]) < 3:
            continue
        item = part_one(dr, do, name, r0, r1, k=k, floor=floor, persist=persist)
        if item["status"] != "parted":
            continue
        whole = _diff_series(by[x][ref], by[y][ref], x, -np.inf, np.inf)    # what the reference ever did: its whole run
        ev = _outside(name, whole or dr, do, item, r0, r1, persist, other)
        if ev is None:
            continue
        stay_to = ev["back"] if ev["back"] is not None else r1
        if r1 > ev["t"] and (stay_to - ev["t"]) < STAY * (r1 - ev["t"]):
            continue
        out.append({**ev, "kind": "relation", "signals": [x, y], "tUncertainty": 0.0})
    return out


# ------------------------------------------------------------------ a discontinuity in one run only
JUMP_REF = 2.0          # a jump: one sample-to-sample change more than this times the largest the reference makes ...
JUMP_OWN = 5.0          # ... and more than this times what this run does in 99 % of its own steps


def _steps(t: np.ndarray, y: np.ndarray, r0: float, r1: float, period: Optional[float]) -> Tuple[np.ndarray, np.ndarray]:
    m = _in(t, r0, r1) & np.isfinite(y)
    tt, yy = t[m], y[m]
    d = np.diff(yy)
    if period:
        d = (d + period / 2) % period - period / 2
    return tt[1:], d


def _jump(name: str, ref: Series, oth: Series, r0: float, r1: float, run: str, x: Dict) -> Optional[Dict]:
    """A discontinuity in one run only: a sample-to-sample change in the other run more than JUMP_REF times the
    largest the reference makes anywhere in the range and JUMP_OWN times the 99th percentile of the other run's own
    changes, and more than the signal's own threshold. A step both runs share is in the reference's largest change,
    so it is never a jump; a level signal's switch is a `state`. An angle's change is taken the short way round.
    A sample-and-hold value (a slow value repeated on a faster grid: the times between its changes are, as a rule,
    longer than its sample period) changes at its own updates: each is compared with the largest change the reference
    makes over the same time (from the run's previous update to this one) - never with one fast sample's change (an
    ordinary update is no jump)."""
    from svcore.compare import angle_period
    period = angle_period(name, [ref[1], oth[1]])
    _, dr = _steps(ref[0], ref[1], r0, r1, period)
    to, do = _steps(oth[0], oth[1], r0, r1, period)
    if len(dr) < 3 or len(do) < 3:
        return None
    big = np.abs(do)
    # and beyond the signal's own threshold (a signal at rest in both runs has no usual change to compare with)
    lim = max(JUMP_REF * float(np.max(np.abs(dr))), JUMP_OWN * float(np.percentile(big, 99)), float(x.get("threshold") or 0.0))
    hit = np.flatnonzero(big > lim)
    if not len(hit):
        return None
    m = _in(oth[0], r0, r1) & np.isfinite(oth[1])
    yy, tt = oth[1][m], oth[0][m]
    moved = np.flatnonzero(do != 0)                     # the run's updates (the steps that change it), by index
    held = len(moved) > 2 and float(np.median(np.diff(to[moved]))) > 1.5 * float(np.median(np.diff(tt)))
    if held:
        mr = _in(ref[0], r0, r1) & np.isfinite(ref[1])
        tr, yr = ref[0][mr], ref[1][mr]
    for i in (int(h) for h in hit[:JUMP_HELD_LOOKS]):
        if held:
            k = int(np.searchsorted(moved, i)) - 1
            since = float(to[i] - (to[moved[k]] if k >= 0 else tt[0]))
            ahead = tr + since
            w = ahead <= tr[-1]
            if w.any():
                dd = np.interp(ahead[w], tr, yr) - yr[w]
                if period:
                    dd = (dd + period / 2) % period - period / 2
                if big[i] <= JUMP_REF * float(np.max(np.abs(dd))):
                    continue
        return {"t": float(to[i]), "kind": "jump", "signals": [name], "run": run, "size": float(do[i]),
                "from": float(yy[i]), "to": float(yy[i + 1]), "refMaxStep": float(np.max(np.abs(dr)))}
    return None


JUMP_HELD_LOOKS = 64    # a jump: at most this many candidate changes looked at (a sample-and-hold one's each read the
                        # reference once more - the cost stays linear)


# ------------------------------------------------------------------ what a level signal switches by
def _schedulers(levels: Dict[str, Tuple[Series, Series]], cands: Dict[str, Tuple[Series, Series]]) -> Dict[str, Dict]:
    """For each level signal: the one parted signal on whose crossing of ONE level each of its switches comes, in BOTH
    runs - read only where at least one switch comes at another time in the two runs (else any signal alike in both
    would fit). For each switch (from -> to, its first occurrence in each run): the candidate's values a sample period
    of the level signal before and at the switch bracket an interval in each run; the two intervals must overlap (a
    common level `at`), and in each run the candidate must stay on one side of that level from the previous switch up
    to this one and on the other side from it to the next switch (a clean crossing - a noisy or constant signal never
    fits). Two candidates that fit, or none: none said - only when sure. {level signal: {name, levels: [{from, to,
    at}]}}. IV perf: each candidate is read at every level signal's switches in one call per run, and the candidates
    whose intervals do not even overlap at a level signal's first switch are set aside in one array comparison - only
    the few left are looked at one by one (state signals x parted signals was a Python loop: 0.5 s at 1000 signals)."""
    def trans(s: Series) -> Dict[Tuple[float, float], Tuple[float, float, float]]:
        te, ve = _entries(*s)
        out: Dict[Tuple[float, float], Tuple[float, float, float]] = {}
        for k in range(1, len(te)):
            nxt = float(te[k + 1]) if k + 1 < len(te) else float(s[0][-1])
            out.setdefault((float(ve[k - 1]), float(ve[k])), (float(te[k - 1]), float(te[k]), nxt))
        return out
    todo = []                                  # (level signal, its period, its switches in A / in B, the common ones, offset)
    xa: List[float] = []
    xb: List[float] = []
    for lname, (la, lb) in levels.items():
        dt = np.diff(la[0])
        per = float(np.median(dt)) if len(dt) else 0.0
        ta, tb = trans(la), trans(lb)
        common = [k for k in ta if k in tb]
        if not common or not any(abs(ta[k][1] - tb[k][1]) > 2 * per for k in common):
            continue
        todo.append((lname, per, ta, tb, common, len(xa)))
        xa += [w for k in common for w in (ta[k][1] - per, ta[k][1])]
        xb += [w for k in common for w in (tb[k][1] - per, tb[k][1])]
    if not todo or not cands:
        return {}
    names = list(cands)
    va_all = np.array([np.interp(xa, cands[n][0][0], cands[n][0][1]) for n in names])
    vb_all = np.array([np.interp(xb, cands[n][1][0], cands[n][1][1]) for n in names])

    def clean(c: Series, w: Tuple[float, float, float], at: float, per: float) -> bool:
        t, y = c
        before = y[(t >= w[0]) & (t <= w[1] - 0.5 * per)] - at
        after = y[(t >= w[1]) & (t <= w[2] - 0.5 * per)] - at
        if not len(before) or not len(after):
            return False
        return bool(((before < 0).all() and (after > 0).all()) or ((before > 0).all() and (after < 0).all()))
    out: Dict[str, Dict] = {}
    for lname, per, ta, tb, common, o in todo:
        # the first switch's intervals overlap - or a value is missing (NaN: decided one by one below, as Python's
        # min and max take it)
        a0, a1, b0, b1 = va_all[:, o], va_all[:, o + 1], vb_all[:, o], vb_all[:, o + 1]
        with np.errstate(invalid="ignore"):
            lo0 = np.maximum(np.minimum(a0, a1), np.minimum(b0, b1))
            hi0 = np.minimum(np.maximum(a0, a1), np.maximum(b0, b1))
            maybe = (np.isfinite(lo0) & np.isfinite(hi0) & (lo0 <= hi0)) | np.isnan(np.c_[a0, a1, b0, b1]).any(axis=1)
        fits = []
        for c in np.flatnonzero(maybe):
            name = names[c]
            ca, cb = cands[name]
            va, vb = va_all[c, o:], vb_all[c, o:]
            lv = []
            for j, k in enumerate(common):
                wa, wb = ta[k], tb[k]
                ia = (float(va[2 * j]), float(va[2 * j + 1]))
                ib = (float(vb[2 * j]), float(vb[2 * j + 1]))
                lo, hi = max(min(ia), min(ib)), min(max(ia), max(ib))
                at = 0.5 * (lo + hi)
                if not (np.isfinite(lo) and np.isfinite(hi)) or lo > hi or not (clean(ca, wa, at, per) and clean(cb, wb, at, per)):
                    break
                lv.append({"from": k[0], "to": k[1], "at": at})
            else:
                fits.append({"name": name, "levels": lv})
        if len(fits) == 1:
            out[lname] = fits[0]
    return out


# ------------------------------------------------------------------ the account
BRIEF_ALWAYS = ("state", "relation", "jump", "singular", "limit", "runaway", "cascade", "ends", "nodata", "drift", "copy")


def account(events: List[Dict], ranked: List[Dict], groups_: List[Dict], cas: Optional[Dict], states: Set[str],
            vgroups: List[Dict], near: float, step: float = 0.0) -> Dict:
    """One list in time order - every event (the full story); each marked `brief` or not (the brief account).

    The full story: each group of the ranking a `parted` line, the other events, the cascade. One fact, one line: a
    state's or an estimate-against-truth's parting is its own line (no parted line); the components of one vector or
    quaternion are one line under its `vgroup` label (the attitude angle with them when there is one) - their later
    partings and outsides fold into its first; signals that part together (a tie) are one line; an outside / runaway /
    limit of an angle marked as the angles' artefact has no line (the singular line says it); from the cascade's
    start no parting, outside or runaway line (the cascade's count and `storyLeft` hold them); `nodata` of one cause
    and run at one moment is one line.

    The brief account (`brief: true`), rules without any domain: every state, relation, jump, singular, limit, runaway,
    cascade, ends and nodata; ONE outside - the first whose largest excursion is at least OUTSIDE_BRIEF of the
    reference's range (`beyond`): the moment the other run left the reference's operating region; the later ones are
    that same departure seen in other signals (all in the full story); the partings between two told events as ONE line - the first of the run, `then` listing the rest
    [{t, signals}] - except a parting or a jump of angles marked as the singular attitude's artefact: told under its
    singular line (`artefacts` [{t, kind, signals}]; the line itself `explained: "singular"`, not brief) - the jump is
    found without knowing about angles, the singular line explains it. So it holds at most 2 E + 1 lines, E its events other than partings; and it is a subset of the
    full story, in the same order."""
    by = {x["name"]: x for x in ranked}
    member = {n: g for g in vgroups for n in g["names"]}
    for g in vgroups:                                  # the attitude angle of a quaternion joins its group
        for x in ranked:
            if x.get("pseudo") == "attitudeAngle" and set(x.get("of") or []) == set(g["names"]):
                member[x["name"]] = g
    sing = {n: e["t"] for e in events if e["kind"] == "singular" for n in e["signals"]}
    skip = set(states)
    lines: List[Dict] = []
    for gi, g in enumerate(groups_):
        names = [n for n in g["names"] if n not in skip]
        if not names:
            continue
        xs = [by[n] for n in names if n in by]
        lines.append({"t": min((x["t"] for x in xs), default=g["t0"]), "kind": "parted", "signals": names, "group": gi, **({"vague": True} if g.get("vague") else {}),
                      "tUncertainty": max((x.get("tUncertainty") or 0.0) for x in xs) if xs else 0.0,
                      # together: the window all of them left in (the answer's own: svcore/parted_answer.py)
                      **({"between": [min(x["t"] - (x.get("tUncertainty") or 0.0) for x in xs), max(x["t"] + (x.get("tUncertainty") or 0.0) for x in xs)]}
                         if len(xs) > 1 and any(x.get("tUncertainty") for x in xs) else {}),
                      "up": [bool(x.get("up")) for x in xs],
                      "artefact": [x["name"] for x in xs if x.get("artefact")],
                      **({"afterCascade": True} if xs and all(x.get("afterCascade") for x in xs) else {})})
    order = {"ends": 0, "nodata": 1, "parted": 2, "state": 3, "relation": 4, "outside": 5, "singular": 6, "jump": 7, "limit": 7,
             "runaway": 8, "cascade": 9, "drift": 10, "copy": 2}
    every = sorted(lines + events + ([cas] if cas else []), key=lambda e: (e["t"], order.get(e["kind"], 10)))
    out: List[Dict] = []
    seen = set()
    told: Dict[Tuple[str, str], Dict] = {}            # (kind, vector group label) -> its line
    nd: Dict[Tuple[str, str, int], Dict] = {}
    left = 0
    first = True
    for e in every:
        key = (e["kind"], tuple(e["signals"]))
        if key in seen:
            continue
        seen.add(key)
        late = cas is not None and e is not cas and e["t"] >= cas["t"] and e["kind"] in ("parted", "outside", "runaway")
        if e["kind"] in ("outside", "runaway", "limit") and all(by.get(n, {}).get("artefact") and e["t"] >= sing.get(n, np.inf)
                                                                for n in e["signals"]):
            continue                                    # the angles' artefact: the singular line says it
        if e["kind"] in ("parted", "outside"):          # the components of one vector: one line
            kept = []
            for n in e["signals"]:
                grp = member.get(n)
                if grp is None:
                    kept.append(n)
                    continue
                got = told.get((e["kind"], grp["label"]))
                if got is None:
                    told[(e["kind"], grp["label"])] = e
                    e.setdefault("vgroups", []).append({"label": grp["label"], "names": [n]})
                    kept.append(n)
                elif got is not e:
                    next(v for v in got["vgroups"] if v["label"] == grp["label"])["names"].append(n)
                    got["signals"] = got["signals"] + [n]
                else:
                    next(v for v in e["vgroups"] if v["label"] == grp["label"])["names"].append(n)
                    kept.append(n)
            if not kept:
                continue
            if len(kept) < len(e["signals"]) and e["kind"] == "parted":
                keep = [i for i, n in enumerate(e["signals"]) if n in kept]
                e = {**e, "signals": kept, "up": [e["up"][i] for i in keep]}
        if e["kind"] in ("parted", "state", "copy") and first and not e.get("vague"):   # the first parting, whichever line tells it
            e["first"] = True
            first = False
        if late:
            if e["kind"] == "parted":
                left += 1
            continue
        if e["kind"] == "state":                         # level signals switching alike, together: one line
            twin = next((o for o in out if o["kind"] == "state" and o["t"] == e["t"] and o.get("run") == e.get("run")
                         and (o.get("a"), o.get("b"), o.get("back")) == (e.get("a"), e.get("b"), e.get("back"))), None)
            if twin is not None:
                twin["signals"] = twin["signals"] + e["signals"]
                continue
        if e["kind"] == "relation":                      # relations breaking together or sharing a signal: one line
            line = next((o for o in out if o["kind"] == "relation" and o["run"] == e["run"]
                         and (set(o["signals"]) & set(e["signals"]) or e["t"] - o["t"] <= near)), None)
            if line is not None:
                line["pairs"].append(list(e["signals"]))
                line["signals"] = line["signals"] + [n for n in e["signals"] if n not in line["signals"]]
                continue
            e["pairs"] = [list(e["signals"])]
        if e["kind"] == "jump":                          # jumps of one run at one sample (the coarsest step): one line
            line = next((o for o in out if o["kind"] == "jump" and o["run"] == e["run"]
                         and abs(o["t"] - e["t"]) <= step * (1 + 1e-9)), None)
            if line is not None:
                line["signals"] = line["signals"] + e["signals"]
                line.setdefault("more", []).append({"signals": e["signals"], "t": e["t"], "size": e["size"]})
                continue
        if e["kind"] == "nodata":
            k = (e["run"], e["cause"], int(round(e["t"] / max(near, 1e-12))))
            if k in nd:
                nd[k]["signals"] = nd[k]["signals"] + e["signals"]
                continue
            nd[k] = e
        out.append(e)
    if first:                                          # only sums of noise drifted apart: that is the first parting
        for e in out:
            if e["kind"] == "drift":
                e["first"] = True
                break
    head: Optional[Dict] = None                        # the brief account
    outside_told = False
    for e in out:
        arte = set(e.get("artefact") or []) if e["kind"] == "parted" else \
            {n for n in e["signals"] if by.get(n, {}).get("artefact") and e["t"] >= sing.get(n, np.inf)} if e["kind"] == "jump" else set()
        if e["signals"] and set(e["signals"]) <= arte:
            sg = next((o for o in reversed(out[:out.index(e)]) if o["kind"] == "singular"
                       and set(e["signals"]) & set(o["signals"])), None)
            if sg is not None:                          # the angles' artefact: told under the singular line
                sg.setdefault("artefacts", []).append({"t": e["t"], "kind": e["kind"], "signals": e["signals"]})
                e["brief"], e["explained"] = False, "singular"
                continue
        if e["kind"] == "parted" and e.get("vague"):     # known only to a wide window: its own line, never "then" (WCH-1)
            e["brief"] = True
            continue
        if e["kind"] == "parted":
            if head is None:
                head = e
                e["brief"], e["then"] = True, []
            else:
                head["then"].append({"t": e["t"], "signals": e["signals"]})
                e["brief"] = False
            continue
        if e["kind"] == "drift":                         # told quietly, once: the partings around it fold on
            e["brief"] = True
            continue
        e["brief"] = e["kind"] in BRIEF_ALWAYS or (e["kind"] == "outside" and not outside_told
                                                   and e.get("beyond", 0.0) >= OUTSIDE_BRIEF)
        outside_told = outside_told or (e["kind"] == "outside" and e["brief"])
        if e["brief"]:
            head = None
    _relabel(out, vgroups)
    return {"story": out, "storyLeft": left}


def _relabel(lines: List[Dict], vgroups: List[Dict]) -> None:
    """A folded line names only the components it holds - "ins.vel (n, e)" when n and e parted, all of them only when
    all did, and one component by its own name ("ins.vel.n"): a vector's label is its whole set, and the line's fact
    is true of its own components alone."""
    whole = {g["label"]: g for g in vgroups}
    for e in lines:
        if not e.get("vgroups"):
            continue
        keep = []
        for v in e["vgroups"]:
            g = whole[v["label"]]
            axes = [g["axes"][n] for n in g["names"] if n in v["names"]]
            if len(axes) > 1:                           # one component (or the attitude angle alone): its own name
                keep.append({**v, "label": _vlabel(g["label"].rsplit(" (", 1)[0], axes)})
        e["vgroups"] = keep


def _link(story: List[Dict], ranked: List[Dict], chain: Dict) -> None:
    """Each state / limit / outside / runaway / relation / jump line gets `after`: the nearest EARLIER event or parting
    among the signals it is related to by the data - itself, the signal its difference `follows` in the ranking, its
    predecessors in the chain, a level signal's scheduler - {kind, signals, t, dt}. An order, never a cause."""
    by = {x["name"]: x for x in ranked}
    pred: Dict[str, Set[str]] = {}
    for ed in chain.get("edges") or []:
        pred.setdefault(ed["b"], set()).add(ed["a"])
    for e in story:
        if e["kind"] not in ("state", "limit", "outside", "runaway", "relation", "jump"):
            continue
        rel = set(e["signals"])
        for n in e["signals"]:
            f = (by.get(n) or {}).get("follows")
            if f:
                rel.add(f["name"])
            rel |= pred.get(n, set())
        if e.get("scheduledBy"):
            rel.add(e["scheduledBy"]["name"])
        best: Optional[Dict] = None
        for n in rel:
            x = by.get(n)
            if x is not None and not x.get("drift") and x["t"] < e["t"] and (best is None or x["t"] > best["t"]):
                best = {"kind": "parted", "signals": [n], "t": x["t"]}
        for o in story:
            if o is e or o["kind"] in ("parted", "cascade", "drift") or o["t"] >= e["t"] or not rel & set(o["signals"]):
                continue
            if best is None or o["t"] > best["t"] or (o["t"] == best["t"] and best["kind"] == "parted"):
                best = {"kind": o["kind"], "signals": o["signals"], "t": o["t"]}
        if best is not None:
            e["after"] = {**best, "dt": e["t"] - best["t"]}


def look_first(story: List[Dict], reference: str = "A") -> Dict:
    """Where to look first: the first parting, and the first thing the other run did that the reference never did
    (the first event of the other run that is not a parting, nor a switch the reference also makes, nor the
    cascade, nor a hole in its data it comes back from - only a signal whose numbers stop is "lost its data")."""
    other = "B" if reference == "A" else "A"
    first = next((e for e in story if e.get("first")), None)
    ev = next((e for e in story if e is not first and e["kind"] not in ("parted", "cascade") and e.get("run") == other
               and not (e["kind"] == "state" and e.get("otherSwitch") is not None)
               and not (e["kind"] == "nodata" and e.get("cause") != "nosamples")), None)

    def short(e: Optional[Dict]) -> Optional[Dict]:
        return None if e is None else {k: v for k, v in e.items() if k in ("t", "kind", "signals", "run", "tUncertainty")}
    return {"parted": short(first), "event": short(ev)}
