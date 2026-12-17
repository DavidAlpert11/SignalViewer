"""IV9: the story of a divergence - the EVENTS on the way from two runs' series and the divergence result
(svcore/divergence.py), read from the data alone, and one time-ordered account of them with the partings.

One run is the reference (the one that is fine; "A" by default): an event is something the OTHER run does that the
reference does not, unless its kind says which run. Every threshold comes from the divergence items (each signal's own
threshold, regime, rate) - never a fixed percent - and the per-signal kinds are looked for only on signals that PARTED:
a signal the divergence calls the same has no story, so two recordings with nothing different have none.

Kinds (each event: {t, kind, signals: [names], ...}; times on B's clock, as the ranking):
    parted    a group of the ranking (a tie is one line): tUncertainty, up [A above B there, per signal], group,
              first (the first parting), artefact [names marked], afterCascade
    outside   the other run's value leaves everything the reference did in the range (beyond its min .. max by more
              than the signal's threshold, held `persist` samples): run, value, refRange [lo, hi], side above / below
    limit     the other run comes to rest on its extreme value (FLAT_RUN equal values or more, its min or max in the
              range) while the reference moves there: run, value, side upper / lower, duration (s)
    singular  the middle angle of an Euler triple (roll, pitch, yaw by name) within vectors.LOCK_DEG of +-90 in ONE
              run only (either: the angles' artefact concerns the data, whichever run is the reference): run, value (deg), margin (deg), triple {roll, pitch, yaw}; the two other angles' partings
              from there on are marked artefact "singular" on the ranked items. A quaternion both runs have: the angle
              between their attitudes is ranked as a signal of its own (`attitude_angles`)
    nodata    a signal's samples stop (cause "nosamples") or turn not-a-number (cause "nan") in one run while the
              other still has them: run
    ends      one run ends early: run, by (s), end, otherEnd
    state     a level signal (texts, a few whole values, or at most 32 distinct numbers - a scheduled gain, a flag)
              parts: run (the one that switched then), was (its value before), a, b (both values then), textA, textB,
              otherSwitch (when the other run makes the same switch - later, or earlier - else null: a value it does
              not have then), lag (otherSwitch - t), rank (its place in the ranking: the parting and this line are one
              fact - the account has no parted line for it)
    runaway   |A - B| keeps doubling at a steady pace (an exponential, not a ramp): doubling (s), factor (how much it
              grew while doubling steadily), run (the one whose own value moved away more)
    cascade   the moment from which most of the signals not yet parted part within a short time: t1 (its window's
              end), count (partings in it), of (signals not parted before it), window (s); ranked items after its
              start get afterCascade: true - what parts after it is a consequence

An order of events, never a cause: the first parting and the first event are where to look."""
from typing import Dict, List, Optional, Sequence, Set, Tuple

import numpy as np

from svcore.divergence import FLAT_RUN, difference, first_run
from svcore.vectors import LOCK_DEG, near_lock, quat_angle

Series = Tuple[np.ndarray, np.ndarray]

STORY_PARTINGS = 10     # parting lines before the cascade given in full; the rest are counted (`storyLeft`)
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
    from svcore.divergence import ties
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
        u = np.union1d(sa[0][0][_in(sa[0][0], lo, hi)], sb[0][0][_in(sb[0][0], lo, hi)])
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
    tr, yr = ref
    to, yo = oth
    mr, mo = _in(tr, r0, r1) & np.isfinite(yr), _in(to, r0, r1)
    if not mr.any() or not mo.any():
        return None
    lo, hi, thr = float(yr[mr].min()), float(yr[mr].max()), float(x.get("threshold") or 0.0)
    yy, tt = yo[mo], to[mo]
    with np.errstate(invalid="ignore"):
        over = (yy > hi + thr) | (yy < lo - thr)
    i = first_run(over, 0, len(yy), persist)
    if i is None:
        return None
    return {"t": float(tt[i]), "kind": "outside", "signals": [name], "run": run, "value": float(yy[i]),
            "refRange": [lo, hi], "side": "above" if yy[i] > hi else "below"}


def _flat(y: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The runs of equal values of FLAT_RUN samples or more: (starts, ends exclusive, values)."""
    if len(y) < FLAT_RUN:
        return np.zeros(0, int), np.zeros(0, int), np.zeros(0)
    new = np.r_[True, y[1:] != y[:-1]]
    starts = np.flatnonzero(new)
    ends = np.r_[starts[1:], len(y)]
    keep = (ends - starts) >= FLAT_RUN
    return starts[keep], ends[keep], y[starts[keep]]


def _limit(name: str, ref: Series, oth: Series, r0: float, r1: float, run: str) -> Optional[Dict]:
    tr, yr = ref
    to, yo = oth
    m = _in(to, r0, r1) & np.isfinite(yo)
    if m.sum() < FLAT_RUN:
        return None
    tt, yy = to[m], yo[m]
    s, e, v = _flat(yy)
    lo, hi = float(yy.min()), float(yy.max())
    for a, b, val in zip(s, e, v):
        if val not in (lo, hi):
            continue
        t0, t1 = float(tt[a]), float(tt[b - 1])
        # the reference there: moving (not resting) for most of the stretch - a level both hold is no limit
        w = _in(tr, t0, t1) & np.isfinite(yr)
        if w.sum() >= 2 and float(np.mean(np.diff(yr[w]) != 0)) > 0.5:
            return {"t": t0, "kind": "limit", "signals": [name], "run": run, "value": float(val),
                    "side": "upper" if val == hi else "lower", "duration": t1 - t0}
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


def _nodata(name: str, a: Series, b: Series, r0: float, r1: float, persist: int, period: float) -> List[Dict]:
    out = []
    for run, (t, y), (to, yo) in (("A", a, b), ("B", b, a)):
        m = _in(t, r0, r1)
        tt, yy = t[m], y[m]
        bad = ~np.isfinite(yy)
        i = first_run(bad, 0, len(yy), persist)
        if i is not None and _at(to, yo, float(tt[i])) is not None:
            out.append({"t": float(tt[i]), "kind": "nodata", "signals": [name], "run": run, "cause": "nan"})
            continue
        if len(t) and len(to) and float(to[-1]) - float(t[-1]) > ENDS_PERIODS * period and r0 <= float(t[-1]) < r1:
            out.append({"t": float(t[-1]), "kind": "nodata", "signals": [name], "run": run, "cause": "nosamples"})
    return out


def _entries(t: np.ndarray, y: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """When a level signal enters each of its values: (times, values) - its first sample, then every change."""
    ok = np.isfinite(y)
    t, y = t[ok], y[ok]
    if not len(y):
        return t, y
    i = np.r_[0, np.flatnonzero(np.diff(y) != 0) + 1]
    return t[i], y[i]


def _state(name: str, a: Series, b: Series, x: Dict, labels: Dict[str, Tuple[Dict, Dict]], rank: int) -> Dict:
    """A level signal's parting told as values: the run that switched at the parting (`run`), from what (`was`) to
    what, the other run's value then; when the other run makes the same switch later (or made it earlier, before the
    switching run entered the value it left), `otherSwitch` (its time) and `lag` (otherSwitch - t): a switch EARLIER
    or LATER - else `otherSwitch` null: a value the other run does not have then. The ranked item it is: `rank`."""
    t = x["t"]
    la, lb = labels.get(name) or ({}, {})
    va, vb = _at(a[0], a[1], t), _at(b[0], b[1], t)

    def before(s: Series) -> Optional[float]:
        return _at(s[0], s[1], t - 1e-9)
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
    return {"t": t, "kind": "state", "signals": [name], "run": run, "a": va, "b": vb, "textA": text(va, la),
            "textB": text(vb, lb), "was": was, "otherSwitch": other, "lag": None if other is None else other - t,
            "tUncertainty": x.get("tUncertainty", 0.0), "rank": rank}


def few_levels(a: Series, b: Series) -> bool:
    """A level signal by its values: at most DISCRETE_LEVELS distinct values in both runs together (the resolution
    code's notion of levels: a gain scheduled in steps, a flag, a mode as a number)."""
    from svcore.divergence import DISCRETE_LEVELS
    v = np.concatenate([a[1][np.isfinite(a[1])], b[1][np.isfinite(b[1])]])
    return 1 < len(np.unique(v)) <= DISCRETE_LEVELS if len(v) else False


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


def _cascade(ranked: List[Dict], compared: int, before: int, r0: float, r1: float) -> Optional[Dict]:
    """The earliest parting (after the first group) from which more than half of the signals not parted before it,
    and at least CASCADE_MIN, part within the window. A chain parting one by one never makes one; the first parting's
    own tie is the first parting, not a cascade."""
    if len(ranked) < CASCADE_MIN:
        return None
    per = max(1.0 / (x.get("rate") or 1e9) for x in ranked)
    win = max(CASCADE_WINDOW * (r1 - r0), CASCADE_PERIODS * per)
    ts = np.array([x["t"] for x in ranked])
    g0 = ranked[0].get("group", 0)
    for i, x in enumerate(ranked):
        if x.get("group", 0) == g0:
            continue
        left = compared - before - i                          # not parted before this one
        n = int(np.searchsorted(ts, x["t"] + win, side="right")) - i
        if n >= CASCADE_MIN and n > CASCADE_SHARE * left:
            return {"t": float(x["t"]), "kind": "cascade", "signals": [y["name"] for y in ranked[i:i + n]],
                    "t1": float(x["t"] + win), "count": n, "of": left, "window": win}
    return None


# ------------------------------------------------------------------ the account
def story(pairs: Sequence[Tuple[str, Series, Series]], res: Dict, r0: float, r1: float, *, reference: str = "A",
          persist: int = 3, labels: Optional[Dict[str, Tuple[Dict, Dict]]] = None, states: Optional[Set[str]] = None,
          ends: Optional[Dict[str, float]] = None) -> Dict:
    """The events and the account: {"story": [events in time order], "storyLeft": partings not given a line of their
    own}. Marks the ranked items (`artefact`, `afterCascade`). `pairs` as divergence() got them (A on B's clock);
    `labels` the state signals' texts by name (A's, B's: their codes may differ), `states` the names of state signals, `ends` where each run ends."""
    labels, states = labels or {}, set(states or ())
    ref = 0 if reference == "A" else 1
    other = "B" if ref == 0 else "A"
    ranked = res["ranked"]
    by = {n: ((_f(a[0]), _f(a[1])), (_f(b[0]), _f(b[1]))) for n, a, b in pairs}
    parted = {x["name"]: x for x in ranked}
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
    for name, x in parted.items():
        if name not in by:
            continue
        sa, sb = by[name]
        s_ref, s_oth = (sa, sb) if ref == 0 else (sb, sa)
        if not x.get("artefact") and (name in states or few_levels(sa, sb)):   # levels: values, never a range or a growth
            states.add(name)
            events.append(_state(name, sa, sb, x, labels, ranked.index(x) + 1))
            continue
        for ev in (_outside(name, s_ref, s_oth, x, r0, r1, persist, other), _limit(name, s_ref, s_oth, r0, r1, other),
                   _runaway(name, sa, sb, x, r1)):
            if ev:
                events.append(ev)
    nd: Dict[Tuple[str, str, float], Dict] = {}
    for name, (sa, sb) in by.items():
        for ev in _nodata(name, sa, sb, r0, r1, persist, period):
            k = (ev["run"], ev["cause"], round(ev["t"] / max(period, 1e-9)))
            if k in nd:
                nd[k]["signals"].append(name)
            else:
                nd[k] = ev
    events += list(nd.values())
    if ends and period > 0 and abs(ends["A"] - ends["B"]) > ENDS_PERIODS * period:
        early = "A" if ends["A"] < ends["B"] else "B"
        late = "B" if early == "A" else "A"
        events.append({"t": ends[early], "kind": "ends", "signals": [], "run": early, "by": ends[late] - ends[early],
                       "end": ends[early], "otherEnd": ends[late]})
    compared = sum(len(res[k]) for k in ("ranked", "same", "already"))
    cas = _cascade(ranked, compared, len(res["already"]), r0, r1)
    for x in ranked:
        if cas and x["t"] > cas["t"]:
            x["afterCascade"] = True
    per = period or 0.0
    return account(events, ranked, res.get("groups") or [], cas, states, max(CASCADE_WINDOW * (r1 - r0), CASCADE_PERIODS * per))


MERGED = ("outside", "limit", "runaway", "nodata")


def account(events: List[Dict], ranked: List[Dict], groups_: List[Dict], cas: Optional[Dict], states: Set[str],
            near: float) -> Dict:
    """One list in time order: each group of the ranking a `parted` line (a state's parting is its `state` line), the
    other events, the cascade. The rules that keep it short: events of one kind (MERGED) of the same run within `near`
    (the cascade's window) of the line's first are one line - `signals` lists them, `items` gives each one's numbers
    in the same order (the line's own fields are its first's); the first STORY_PARTINGS parting lines in full; from
    the cascade's start no parting, outside or runaway line of its own (the cascade's count holds them); an outside /
    runaway / limit of an angle marked as the angles' artefact, from the singular moment on, has no line (the
    singular line says it)."""
    by = {x["name"]: x for x in ranked}
    sing = {n: e["t"] for e in events if e["kind"] == "singular" for n in e["signals"]}
    lines: List[Dict] = []
    for gi, g in enumerate(groups_):
        names = [n for n in g["names"] if n not in states]
        if not names:
            continue
        xs = [by[n] for n in names if n in by]
        lines.append({"t": min((x["t"] for x in xs), default=g["t0"]), "kind": "parted", "signals": names, "group": gi,
                      "tUncertainty": max((x.get("tUncertainty") or 0.0) for x in xs) if xs else 0.0,
                      "up": [bool(x.get("up")) for x in xs],
                      "artefact": [x["name"] for x in xs if x.get("artefact")],
                      **({"afterCascade": True} if xs and all(x.get("afterCascade") for x in xs) else {})})
    order = {"ends": 0, "nodata": 1, "parted": 2, "state": 3, "outside": 4, "singular": 5, "limit": 6, "runaway": 7, "cascade": 8}
    every = sorted(lines + events + ([cas] if cas else []), key=lambda e: (e["t"], order.get(e["kind"], 9)))
    out: List[Dict] = []
    seen = set()
    left = shown = 0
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
        if e["kind"] in ("parted", "state") and first:    # the first parting, whichever line tells it
            e["first"] = True
            first = False
        if e["kind"] == "parted":
            if late or shown >= STORY_PARTINGS:
                left += 1
                continue
            shown += 1
        elif late:
            continue
        if e["kind"] in MERGED:
            mine = {k: v for k, v in e.items() if k not in ("t", "kind", "signals", "run")}
            into = next((o for o in reversed(out) if o["kind"] == e["kind"] and o.get("run") == e.get("run")
                         and e["t"] - o["t"] <= near), None)
            if into is not None:
                into["signals"] = into["signals"] + e["signals"]
                into["items"].append({"t": e["t"], "signals": e["signals"], **mine})
                continue
            e = {**e, "items": [{"t": e["t"], "signals": e["signals"], **mine}]}
        out.append(e)
    return {"story": out, "storyLeft": left}

