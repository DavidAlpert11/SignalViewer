"""What a run's navigation is compared with, and how far it went from it (owner, 2026-12-24: "There is not always a precise
GNSS. Sometimes one simply compares with the GNSS that exists. And sometimes the recording has not even that, only a position").

`choose`: the truth (a simulation's 6-DOF, a reference system) - else the most precise GNSS receiver that rode along - else
the vehicle's own GNSS - else NOTHING, and that is said. A person's own choice (the names file's "reference") wins.
`compare`: each navigation solution against it. Against a truth the gap is the navigation's error. Against a receiver it is a
gap between the two: the receiver's delay is taken out, and a gap within what is usual between them is not said to be an error.
`together`: several solutions of one vehicle against each other - all that is left where there is no reference.
Pure: objects (svcore/objects.py) and a reader in, dicts out; the words are app/run_nav.py's."""
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np

from svcore.holes import beside
from svcore.objects import KNOWN_GROUPS, NAMES, base_of, class_of_segment
from svcore.wild import FEW, cleaned, repeats, step_of

Series = Tuple[np.ndarray, np.ndarray]
Reader = Callable[[str], Series]
Losses = Union[Sequence[Tuple[float, float]], Dict[str, List[Tuple[float, float]]]]
Track = List[np.ndarray]                                 # [t, lat, lon]
PRECISE_WORDS = set(NAMES["precise_words"])
FINER = 3.0                                              # a receiver is the more precise one when its own noise is this much smaller
PAUSE = 5.0                                              # a receiver without a fix for so many of its usual steps, and a second at least, has lost it
STANDS = 3.0                                             # a gap from a receiver is one when it is this many times the usual one
_ACC = re.compile(r"^(h_?acc|eph|hpe|pos_?acc|pos_?std|std_?pos|sigma_?pos)$", re.I)


def track(obj: Optional[Dict], read: Reader) -> Optional[Track]:
    """An object's track (t, lat, lon) where it has a position."""
    from svcore.chain import _position
    pos = _position(obj, read) if obj else None
    if not pos or len(pos) < 2:
        return None
    t, la = (np.asarray(v, dtype=np.float64) for v in pos[0])
    lo = np.interp(t, np.asarray(pos[1][0], dtype=np.float64), np.asarray(pos[1][1], dtype=np.float64))
    ok = np.isfinite(t) & np.isfinite(la) & np.isfinite(lo) & ((la != 0) | (lo != 0))
    return [t[ok], la[ok], lo[ok]] if ok.sum() >= 20 else None


def offsets(a: Track, b: Track, lag: float = 0.0) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Where b is from a (t, m north, m east), at b's samples inside a's time; lag: b is this much behind (below 0: a is)."""
    from svcore.chain import _local
    t = b[0]
    w = (t - lag >= a[0][0]) & (t - lag <= a[0][-1])
    n, e = _local(float(np.median(a[1])), float(np.median(a[2])), np.r_[a[1], b[1][w]], np.r_[a[2], b[2][w]])
    k = len(a[0])
    at = t[w] - lag
    dn, de = n[k:] - np.interp(at, a[0], n[:k]), e[k:] - np.interp(at, a[0], e[:k])
    # a hole in the reference is not a straight line flown: nothing is said inside it
    step = np.diff(a[0])
    if len(step):
        i = np.clip(np.searchsorted(a[0], at, "right") - 1, 0, len(step) - 1)
        ok = step[i] <= max(1.0, 5 * float(np.median(step)))
        return t[w][ok], dn[ok], de[ok]
    return t[w], dn, de


def apart(a: Track, b: Track, lag: float = 0.0) -> Tuple[np.ndarray, np.ndarray]:
    """How far b is from a (m, horizontal), at b's samples inside a's time; lag: b is this much behind (below 0: a is)."""
    t, dn, de = offsets(a, b, lag)
    return t, np.hypot(dn, de)


def fixes(tr: Track) -> Track:
    """A receiver's own fixes: a position repeated until the next one is one fix."""
    new = np.r_[True, (np.diff(tr[1]) != 0) | (np.diff(tr[2]) != 0)]
    return [x[new] for x in tr] if new.sum() >= 20 else tr


def own_noise(tr: Track) -> Optional[float]:
    """A receiver's own noise (m, one sigma, sample to sample): what its third differences hold beyond a smooth path."""
    from svcore.chain import _local
    f = fixes(tr)
    n, e = _local(float(np.median(f[1])), float(np.median(f[2])), f[1], f[2])
    d = np.r_[np.diff(n, 3), np.diff(e, 3)]
    return float(1.4826 * np.median(np.abs(d)) / np.sqrt(20.0))


def _accuracy(obj: Dict, read: Reader, ids: Sequence[str]) -> Optional[float]:
    """The horizontal accuracy the receiver itself recorded (its median), beside its latitude."""
    lat = ((obj.get("picks") or {}).get("lat") or {}).get("id")
    if not lat:
        return None
    head = re.split(r"[^./]+$", re.sub(r"\s*\[[^\]]*\]$", "", lat))[0]
    for i in ids:
        nm = re.sub(r"\s*\[[^\]]*\]$", "", i)
        if head and nm.startswith(head) and _ACC.match(nm[len(head):]):
            y = np.asarray(read(i)[1], dtype=np.float64)
            y = y[np.isfinite(y) & (y > 0)]
            if len(y):
                return float(np.median(y))
    return None


def kind_of(cls: Optional[str], asked: bool = False) -> str:
    """As what an object is compared with: a truth only where it is one - a receiver or a solution a person chose has an error of its own, and the distance
    from it is read as from a receiver (`compare`). The one place this is asked."""
    return "truth" if cls == "truth" else "gnss" if cls == "receiver" and not asked else "chosen"


def _word(name: str) -> bool:
    return any(re.sub(r"\d+$", "", w) in PRECISE_WORDS for w in re.split(r"[./_\[\]-]", name.lower()) if w)


def choose(objs: Sequence[Dict], read: Reader, ids: Sequence[str] = (), want: Optional[str] = None) -> Dict[str, Any]:
    """{obj, kind: truth | precise | gnss | chosen | none, why: accuracy | word | noise (of a precise one), track, choices, asked (a person's choice)}.
    `choices`: every object it could be, [{name, cls}], the ones of the usual order first."""
    have = [(o, track(o, read)) for o in objs if not o.get("aim") and o.get("cls") in ("truth", "receiver", "navigation")]
    placed = [(o, tr) for o, tr in have if tr]
    rank = {"truth": 0, "receiver": 1, "navigation": 2}
    out: Dict[str, Any] = {"obj": None, "kind": "none", "why": None, "track": None, "asked": False,
                           "choices": [{"name": o["name"], "cls": o["cls"]} for o, _t in sorted(placed, key=lambda x: rank[x[0]["cls"]])]}

    def take(o: Dict, tr: Track, kind: str, why: Optional[str] = None, asked: bool = False) -> Dict[str, Any]:
        return {**out, "obj": o, "track": tr, "kind": kind, "why": why, "asked": asked}
    if want:
        got = next(((o, tr) for o, tr in placed if o["name"] == want), None)
        if got:
            return take(*got, kind_of(got[0]["cls"], True), asked=True)
    truth = next(((o, tr) for o, tr in placed if o["cls"] == "truth"), None)
    if truth:
        return take(*truth, "truth")
    rcv = [(o, tr) for o, tr in placed if o["cls"] == "receiver"]
    if not rcv:
        return out
    if len(rcv) > 1:
        long = max(tr[0][-1] - tr[0][0] for _o, tr in rcv)
        whole = [(o, tr) for o, tr in rcv if tr[0][-1] - tr[0][0] >= 0.5 * long]    # one that worked for a moment compares nothing
        acc = [_accuracy(o, read, ids) for o, _t in whole]
        if all(a is not None for a in acc) and len(whole) > 1:
            by = sorted(zip(acc, range(len(whole))))
            if by[0][0] * 1.5 < by[1][0]:                # type: ignore[operator]
                return take(*whole[by[0][1]], "precise", "accuracy")
        named = [x for x in whole if _word(x[0]["name"])]
        if named and len(named) < len(whole):
            return take(*named[0], "precise", "word")
        noise = [(own_noise(tr), k) for k, (_o, tr) in enumerate(whole)]
        known = sorted((n, k) for n, k in noise if n is not None)
        if len(known) > 1 and known[0][0] * FINER < known[1][0]:
            return take(*whole[known[0][1]], "precise", "noise")
        return take(*whole[0], "gnss")
    return take(*rcv[0], "precise" if _word(rcv[0][0]["name"]) else "gnss", "word" if _word(rcv[0][0]["name"]) else None)


def _speed(a: Track, t: float) -> Optional[float]:
    """The ground speed of a track around t, over a second each way (a noisy position is not differentiated)."""
    from svcore.chain import _local
    n, e = _local(float(np.median(a[1])), float(np.median(a[2])), a[1], a[2])
    t0, t1 = max(a[0][0], t - 1.0), min(a[0][-1], t + 1.0)
    if t1 - t0 < 0.5:
        return None
    return float(np.hypot(np.interp(t1, a[0], n) - np.interp(t0, a[0], n), np.interp(t1, a[0], e) - np.interp(t0, a[0], e)) / (t1 - t0))


def _quiet(t: np.ndarray, d: np.ndarray, parts: int = 20) -> float:
    """What is usual between two that agree (95 % within it): of the recording's parts, one of the quieter - a solution
    that drifts for most of the flight does not make its drift the usual thing."""
    edges = np.linspace(t[0], t[-1], parts + 1)
    p = [float(np.percentile(d[w], 95)) for a, b in zip(edges[:-1], edges[1:]) for w in [(t >= a) & (t <= b)] if w.sum() >= 5]
    return float(np.percentile(p, 25)) if len(p) >= 4 else float(np.percentile(d, 95))


def lost_fixes(ids: Sequence[str], read: Reader, receivers: Sequence[Dict] = (), labels: Optional[Callable[[str], Optional[Dict[int, str]]]] = None,
               t0: float = -np.inf, t1: float = np.inf, others: Sequence[Dict] = ()) -> List[Tuple[float, float]]:
    """When the vehicle had no GNSS fix: from what each receiver's group says of itself (chain_names.json gnss_health:
    satellites, a fix type, a word) and from its own positions missing. With several receivers: when none had one.
    `others`: receivers of another vehicle in the recording - nothing of theirs says anything of this one."""
    from svcore.chain import WORDS, split
    from svcore.nav_judge import joined
    from svcore.objects import classify
    H = WORDS["gnss_health"]
    word = re.compile(H["lost"], re.I)
    group = lambda o: ".".join(split(((o.get("picks") or {}).get("lat") or {}).get("id", "/").split("/", 1)[-1])[0])                   # noqa: E731
    own, away = {group(o): o for o in receivers}, {group(o) for o in others}
    theirs = {platform(o) for o in others} - {platform(o) for o in receivers} - {""}
    if others and not receivers:
        return []
    by: Dict[str, List[Tuple[float, float]]] = {}
    for i in ids:
        nm = i.split("/", 1)[-1]
        g, leaf = split(nm)
        key = ".".join(g)
        if not g or key in away or (theirs and key not in own and platform({"name": key}) in theirs) or not (key in own or classify(re.split(r"[./\[]", nm.lower())[0])["cls"] == "receiver"):
            continue
        lab = (labels(i) if labels else None) or None
        if leaf not in H["sats"] and leaf not in H["fix"]:
            continue
        t, y = (np.asarray(v, dtype=np.float64) for v in read(i))
        ok = np.isfinite(y)
        t, y = t[ok], y[ok]
        if len(t) < 5:
            continue
        if lab:
            dead = [k for k, x in lab.items() if word.search(str(x))]
            if not dead or len(dead) == len(lab):
                continue
            bad = np.isin(y, dead)
        elif leaf in H["sats"]:
            bad = y < 4
        elif leaf in ("status", "state") and not 3 <= y.max() <= 8:       # a number that is no fix type
            continue
        else:
            bad = y < 3 if y.max() >= 3 else y <= 0
        by.setdefault(key, []).extend(_spans_of(t, bad))
    for key, o in own.items():                           # positions that are not there
        lat = o["picks"].get("lat") if o.get("picks") else None
        if not lat:
            continue
        t, y = (np.asarray(v, dtype=np.float64) for v in read(lat["id"]))
        there = t[np.isfinite(y) & (y != 0)]
        if len(there) < 20:
            continue
        step = np.diff(there)
        long = step > max(1.0, PAUSE * float(np.median(step)))
        if long.any():                                   # (a receiver that goes on at one fix each two seconds lost nothing: against the steps beside it too)
            long &= step > PAUSE * beside(step)
        for k in np.flatnonzero(long):
            by.setdefault(key, []).append((float(there[k]), float(there[k + 1])))
        by.setdefault(key, [])
    if not by:
        return []
    each = [joined([(max(a, t0), min(b, t1)) for a, b in v if b > t0 and a < t1]) for v in by.values()]
    both = each[0]
    for other in each[1:]:                               # lost only where every receiver was
        both = [(max(a, c), min(b, d)) for a, b in both for c, d in other if min(b, d) > max(a, c)]
    return joined(both)


def _spans_of(t: np.ndarray, bad: np.ndarray) -> List[Tuple[float, float]]:
    edge = np.flatnonzero(np.diff(np.r_[0, bad.astype(np.int8), 0]))
    return [(float(t[a]), float(t[min(b, len(t) - 1)])) for a, b in zip(edge[::2], edge[1::2])]


def usual_error(ref: Track, gnss: Track, both: bool = False, lost: Sequence[Tuple[float, float]] = ()) -> Optional[Dict[str, float]]:
    """How far a receiver usually is from `ref`, with its delay taken out (a receiver a quarter of a second late stands metres
    behind along the track, which is no noise) and while it had a fix: {"m": the median, "lag"}. `both`: `ref` is no truth - it
    may be the late one (a lag below 0), and "m" is 95 % of the quieter parts (a solution that drifts)."""
    from svcore.nav_judge import _within
    best = None
    k = max(1, len(gnss[0]) // 4000)                     # (the delay is found on this many; the error is then read on all)
    some = [x[::k] for x in gnss]
    for lag in np.arange(-3.0 if both else 0.0, 3.01, 0.05):
        t, d = apart(ref, some, float(lag))
        if len(d) < 20:
            return None
        m = _quiet(t, d) if both else float(np.percentile(d, 95))
        if best is None or m < best["m"] - 1e-9:
            best = {"m": m, "lag": float(round(lag, 2))}
    if best is None or both:
        return best
    t, d = apart(ref, gnss, best["lag"])
    d = d[~_within(t, lost)]
    return {"m": float(np.median(d)), "lag": best["lag"]} if len(d) >= 20 else None


def _own_delay(ref: Track, tr: Track) -> float:
    """How late a solution is against the truth (s, 0 to 1): what the error's median is smallest at."""
    k = max(1, len(tr[0]) // 4000)
    some = [x[::k] for x in tr]
    best, lag_ = np.inf, 0.0
    for lag in np.arange(0.0, 1.01, 0.05):
        _t, d = apart(ref, some, float(lag))
        m = float(np.median(d)) if len(d) >= 20 else np.inf
        if m < 0.8 * best:                               # clearly better, or it is not said to be late
            best, lag_ = m, float(round(lag, 2))
    return lag_


def compare(ref: Dict[str, Any], navs: Sequence[Tuple[Dict, Track]], receivers: Sequence[Tuple[Dict, Track]] = (), lost: Losses = (),
            sigma: Optional[Callable[[Dict, np.ndarray], Optional[np.ndarray]]] = None, own: Optional[float] = None,
            found: Optional[Dict[str, Tuple[Track, List[Dict[str, Any]]]]] = None) -> Dict[str, Any]:
    """Each solution against the reference `choose` found: {nav: [{name, max, t, usual, end, seconds, times, stands}] the
    farthest first, gnss: {name, m, lag} - the usual (median) error of the vehicle's own receiver against a truth, noise: what is
    usual between a receiver taken as the reference and the solutions}. `stands`: worth saying as a gap. Against a truth also
    `lag` (its delay, taken out), `judge` (svcore/nav_judge.py) and `beyond`: in doubt. `lost`: when the vehicle had no fix; by solution (`losses`) where they are of several;
    `sigma(solution, t)`: the uncertainty it logged of itself; `own`: a person's own limit (m) - it decides alone.
    Everything that is judged is judged on the recording as it is. Only the number that is said, `max` and its `t` (with `seconds` and `times`), leaves out a place off its
    track in a sample or two (svcore/wild.py): those are in the row, `far`: [{of: whose, d: m off its own track, t, n: samples}], where they are farther than that number; `often`:
    whose come again and again (wild.repeats), None; `then`: {d, t, side: first | last} - the number stands in the first or the last sample or two alone, and this is the largest without
    them; None. Where the doubt rests on such samples alone they are in the number. `found`: wild.cleaned of each track by name; what is
    missing in it is put there."""
    from svcore import nav_judge as nj
    from svcore.navcheck import stretches
    out: Dict[str, Any] = {"nav": [], "gnss": None, "noise": None}
    each = lost if isinstance(lost, dict) else {o["name"]: lost for o, _tr in navs}
    lost = next((each[o["name"]] for o, _tr in navs if o is not ref["obj"]), lost if not isinstance(lost, dict) else ())
    out["lost"] = [tuple(x) for x in lost]
    a, truth = ref["track"], ref["kind"] == "truth"
    if a is None:
        return out
    known = {} if found is None else found
    tracks = {o["name"]: tr for o, tr in navs}
    others = [(o, tr) for o, tr in receivers if o is not ref["obj"]]
    if others and ref["kind"] in ("truth", "precise"):
        u = usual_error(a, fixes(others[0][1]), lost=lost)          # at its own fixes: a position held until the next one is no error of it
        if u:
            out["gnss"] = {"name": others[0][0]["name"], **u}
    rows = []
    lags: Dict[str, float] = {}
    told: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}  # against a receiver: the distance as it stands, its delay in it

    def apart_by(o: Dict, tr: Track, by: Track) -> Tuple[np.ndarray, np.ndarray]:
        """The distance that is judged, its delay out; against a receiver without what one fix of it does alone."""
        if truth:
            return apart(by, tr, lags[o["name"]])
        t, d = apart(tr, by, lags[o["name"]])
        return t, np.median(np.lib.stride_tricks.sliding_window_view(np.r_[d[0], d, d[-1]], 3), axis=1) if len(d) >= 20 else d
    for o, tr in navs:
        if o is ref["obj"]:
            continue
        quiet: Optional[float] = None
        if truth:
            lags[o["name"]] = _own_delay(a, tr)
            t, d = apart_by(o, tr, a)
        else:                                            # at the receiver's own fixes: between two of them it says nothing
            at = fixes(a)
            got = usual_error(tr, at, both=True)
            if got is None:
                continue
            quiet, lags[o["name"]] = got["m"], got["lag"]
            t, d = apart_by(o, tr, at)
            told[o["name"]] = apart(tr, at)
        if len(d) >= 20:
            rows.append((o, t, d, quiet))
    if rows and not truth:                               # one of them agrees with it best: that is the most its own noise can be
        out["noise"] = min(q for _o, _t, _d, q in rows if q is not None)
    unit = out["gnss"]["m"] if out["gnss"] else out["noise"]
    for o, t, d, _q in rows:
        stands = True
        more: Dict[str, Any] = {}
        lone = _lone({x: (tr, known) for x, tr in ((o["name"], tracks[o["name"]]), (ref["obj"]["name"], a))})
        gone = each[o["name"]]
        if truth:                                        # (the distance is at the solution's moments: a sample of the truth is in it its delay later)
            lone = [{**q, "late": lags[o["name"]]} if q["of"] == ref["obj"]["name"] else q for q in lone]
        said, far = (t, d), lone                         # what the number is read from, and the samples beside it
        if lone:
            said = apart_by(o, known[o["name"]][0], known[ref["obj"]["name"]][0] if truth else fixes(known[ref["obj"]["name"]][0]))
            if len(said[1]) < 20:
                said, far = (t, d), []
        if truth:                                        # the one rule ([[chain]] says the same)
            base = out["gnss"]["m"] if out["gnss"] else None
            rest = [float(x[2].max()) for x in rows if x[0] is not o]
            step = step_of(tracks[o["name"]][1])

            def judged(t: np.ndarray, d: np.ndarray) -> Dict[str, Any]:
                if own is not None:
                    spans = stretches(t, d, own, 1.0)
                    return {**nj.judge(t, d, None, gone), "verdict": "doubt" if spans else "ok", "by": "own", "spans": spans, "limit": own, "maxIn": max((q["peak"] for q in spans), default=None)}          # noqa: B023
                j = nj.judge(t, d, base, gone, sigma(o, t) if sigma else None, step)                     # noqa: B023
                if j["verdict"] is None and len(rest) >= 2:                                             # noqa: B023 - no GNSS, no uncertainty - but two other solutions of the same flight
                    k = nj.judge(t, d, max(rest), (), None, step)                                       # noqa: B023
                    if k["verdict"] == "doubt":          # lastingly 3 x farther than either of them ever was: it left them
                        return {**k, "by": "others", "lost": j["lost"], "n": max(rest)}                 # noqa: B023
                return j
            j = judged(t, d)
            if far and j["verdict"] == "doubt" and judged(*said)["verdict"] != "doubt":                  # (without them there is no doubt: they are what is said)
                in_ = nj._within(t, [(x["t0"], x["t1"]) for x in j["spans"]])
                far = [q for q in far if not any(x["t0"] <= q["span"][1] + q.get("late", 0.0) and x["t1"] >= q["span"][0] + q.get("late", 0.0) for x in j["spans"])]
                said = (np.r_[t[in_], said[0]], np.r_[d[in_], said[1]])
            more = {"judge": {**j, "base": base if base is not None else j.pop("n", None)}, "beyond": j["verdict"] == "doubt", "lag": lags[o["name"]]}
        else:                                            # what lasts is a gap: three fixes and more
            over = d > STANDS * max(out["noise"], 0.05)
            stands = bool(np.any(np.lib.stride_tricks.sliding_window_view(over, 3).all(axis=1)))
        mine, its = (known[x][0] if lone else tr for x, tr in ((o["name"], tracks[o["name"]]), (ref["obj"]["name"], a)))
        its = its if truth else fixes(its)
        if o["name"] in told:
            ts, ds = told[o["name"]]
            more["scatter"] = _quiet(ts, ds) if len(ds) >= 20 else None        # what that distance usually reads: the receiver's own noise and delay

        def largest(said: Tuple[np.ndarray, np.ndarray], mine: Track, its: Track) -> Tuple[float, float, float, float]:
            """(the largest that was judged, when; what is said of it, when)"""
            i = int(np.argmax(said[1]))
            top, at = float(said[1][i]), float(said[0][i])
            if truth:
                return top, at, top, at
            # what is said is what the distance reads there: judged without the delay and a lone fix, said with them in
            ts, ds = told[o["name"]] if said[0] is t else apart(mine, its)                                # noqa: B023
            p_, q_ = around(said[1], i, 0.5 * top)
            in_ = np.flatnonzero((ts >= said[0][p_]) & (ts <= said[0][q_]) & (ds <= 1.5 * np.interp(ts, *said)))
            k = int(in_[np.argmax(ds[in_])]) if len(in_) else -1
            return (top, at, float(ds[k]), float(ts[k])) if len(in_) else (top, at, top, at)
        top, when, *most = largest(said, mine, its)
        v = _speed(its, when)
        then = None
        for side, end in (("first", when <= max(mine[0][FEW], its[0][FEW])), ("last", when >= min(mine[0][-1 - FEW], its[0][-1 - FEW]))):
            for k in range(1, FEW + 1) if end and then is None else ():                                   # (the fewest places that take it away)
                keep = [[x[_from(x_tr, k, side)] for x in x_tr] for x_tr in (mine, its)]
                q = apart_by(o, *keep) if min(len(x[0]) for x in keep) > 20 else None
                if q is not None and len(q[1]) >= 20 and q[1].max() * ENDS <= top:
                    _top, _at, d_, t_ = largest(q, *keep)
                    # (true as a sentence: nothing that is read after it, or before it, is larger - one that comes in from far off over some seconds is no bad end)
                    read = said if truth else told[o["name"]]
                    left_ = read[1][read[0] > most[1]] if side == "first" else read[1][read[0] < most[1]]
                    if len(left_) and float(left_.max()) <= 1.05 * d_:
                        then = {"d": d_, "t": t_, "side": side}
                        break
        long = float(t[-1] - t[0])
        out["nav"].append({"name": o["name"], "max": most[0], "t": most[1], "usual": float(np.median(d)), "end": float(d[-1]),
                           "seconds": top / v if v and v > 1.0 else None, "times": top / unit if unit else None, "stands": stands,
                           **_beside(most[0], far, *(told.get(o["name"]) or (t, d)), long), "then": then, **({"lost": [tuple(x) for x in gone]} if gone != lost else {}), **more})
    return {**out, "nav": in_order(out["nav"])}


ENDS = 2.0                                               # the first or the last sample or two hold the number alone when it is so many times what is left without them


def _from(tr: Track, k: int, side: str) -> slice:
    """A track without its first or last `k` places (one held until the next is one place)."""
    at = np.flatnonzero(np.r_[True, (np.diff(tr[1]) != 0) | (np.diff(tr[2]) != 0)])
    return slice(0 if side == "last" or len(at) <= k else int(at[k]), int(at[-k]) if side == "last" else None)


def in_order(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The rows of `compare` as they are told everywhere, the first one leading: what is in doubt (or stands out of what is usual), then by the number that is said. By the number
    alone a solution with one bad first sample took the line from one in doubt."""
    return sorted(rows, key=lambda r: (not (r.get("beyond") or ("beyond" not in r and r["stands"])), -r["max"]))


Lone = List[Dict[str, Any]]                              # wild samples: {d, t, n, span} and whose: `of`; `late`: s later in the distance it is in


def _lone(of: Dict[str, Tuple[Track, Dict[str, Tuple[Track, Lone]]]]) -> Lone:
    """The wild samples of these tracks, each with whose it is; what was not looked at yet is put where it is known."""
    out = []
    for who, (tr, known) in of.items():
        if who not in known:
            known[who] = cleaned(tr)
        out += [{"of": who, **q} for q in known[who][1]]
    return out


def _beside(most: float, far: Lone, t: np.ndarray, d: np.ndarray, long: float) -> Dict[str, Any]:
    """{far: the wild samples that are not in the number `most`, the farthest first: the distance (t, d) reads more than it there, or is not read there and they are farther than it
    off their own track (two tracks that both went there and back did not part: nothing is said of it); often: whose come again and again in the `long` seconds, None}."""
    def reads(q: Dict[str, Any]) -> float:
        at = q["t"] + q.get("late", 0.0)
        i, j = np.searchsorted(t, at), np.searchsorted(t, at, "right")
        # (a moment the distance has no sample at - a fast reference, a slow solution - reads it in part or not at all: by how far off its own track it is)
        return float(d[i:j].max()) if j > i else float(q["d"])
    out: Lone = []
    for q in sorted((q for q in far if reads(q) > most), key=lambda q: -q["d"]):
        twin = lambda x: x["of"] != q["of"] and x["span"][0] < q["t"] < x["span"][1]                      # noqa: B023,E731
        if not any(twin(x) for x in out):                # (both went off at one moment: once, and by no more than they were apart)
            out.append({**q, "d": min(q["d"], reads(q))} if any(twin(x) for x in far) else q)
    out.sort(key=lambda q: -q["d"])
    often = next((w for w in dict.fromkeys(q["of"] for q in out) if repeats(sum(1 for q in out if q["of"] == w), long)), None)
    return {"far": [{k: v for k, v in q.items() if k not in ("span", "late")} for q in out], "often": often}


def platform(o: Dict) -> str:
    """An object's name without its class words: the vehicle it belongs to ("uav1.truth" -> "uav1", "6dof" -> ""); as the app's found.ts platformOf."""
    return ".".join(s for s in re.split(r"[./_]", str(o.get("called") or o["name"]).rsplit(":", 1)[-1]) if s and class_of_segment(s) is None).lower()


APART = 100.0                                            # m, most of the time: two references so far from each other are of two vehicles (the map's rule)


def own_reference(ref: Dict, placed: Sequence[Tuple[Dict, Track]]) -> Dict[str, Dict]:
    """Two vehicles in one recording: {name: the reference it is compared with}, of every solution and receiver of `placed` (each with its track). The one
    of its own name (wing.nav: wing.truth), else the nearest of those that are of different vehicles. With one reference: that one."""
    same = [(o, tr) for o, tr in placed if o.get("cls") == ref.get("cls") and o.get("cls") in ("truth", "receiver")]
    main = next((tr for o, tr in same if o is ref), None)
    others = [(o, tr) for o, tr in same if o is not ref] if main is not None else []

    def far(a: Track, b: Track) -> float:
        d = apart(a, b)[1]
        return float(np.median(d)) if len(d) else np.inf
    out: Dict[str, Dict] = {}
    away = [(o, tr) for o, tr in others if main is not None and APART <= far(main, tr) < np.inf]
    for o, tr in placed:
        if o is ref or o.get("cls") not in ("navigation", "receiver") or any(o is h for h, _t in others):
            continue
        mine = [h for h, _t in same if platform(o) and platform(h) == platform(o)] if others else []
        if len(mine) == 1 or ref in mine:
            out[o["name"]] = ref if ref in mine else mine[0]
        else:
            out[o["name"]] = min([(ref, main), *away], key=lambda h: far(h[1], tr))[0] if away and main is not None else ref
    return out


def own_receivers(navs: Sequence[Tuple[Dict, Track]], receivers: Sequence[Tuple[Dict, Track]], truths: Sequence[Tuple[Dict, Track]] = ()) -> Dict[str, List[Dict]]:
    """Of each solution, the receivers that rode on its vehicle - by the one pairing rule (`own_reference`): those that go with the same truth; with no two truths, the
    one it goes with and those that stay near that one; and never one that bears the name of another solution's vehicle and is far from this one."""
    of: Dict[str, Dict] = {}
    if receivers and len(truths) > 1:
        of = own_reference(truths[0][0], [*truths, *navs, *receivers])
    elif len(receivers) > 1:
        of = own_reference(receivers[0][0], [*receivers, *navs])
    named, by = {platform(o) for o, _t in navs} - {""}, {o["name"]: tr for o, tr in receivers}

    def near(a: Track, b: Track) -> bool:
        d = apart(a, b)[1]
        return not len(d) or float(np.median(d)) < APART

    def with_(o: Dict, tr: Track, h: Dict, at: Track) -> bool:
        other = platform(h) in named and platform(h) != platform(o)
        if len(truths) > 1:
            return of.get(h["name"]) is of.get(o["name"])
        mine = of.get(o["name"])
        return h is mine or (not other and near(by[mine["name"]], at) if mine else not other or near(tr, at))
    return {o["name"]: [h for h, at in receivers if with_(o, tr, h, at)] for o, tr in navs}


def losses(navs: Sequence[Tuple[Dict, Track]], receivers: Sequence[Dict], truths: Sequence[Tuple[Dict, Track]], read: Reader, ids: Sequence[str],
           labels: Optional[Callable[[str], Optional[Dict[int, str]]]] = None) -> Dict[str, List[Tuple[float, float]]]:
    """When the vehicle of each solution had no fix (`lost_fixes` of the receivers it goes with)."""
    placed = [(o, tr) for o, tr in ((o, track(o, read)) for o in receivers) if tr]
    span = [tr[0] for _o, tr in [*navs, *placed]]
    t0, t1 = min((float(t[0]) for t in span), default=-np.inf), max((float(t[-1]) for t in span), default=np.inf)
    mine = own_receivers(navs, placed, truths)
    bare = [o for o in receivers if not any(o is h for h, _t in placed)]                      # (no place of its own to tell by: of all)
    out: Dict[str, List[Tuple[float, float]]] = {}
    asked: Dict[Tuple[int, ...], List[Tuple[float, float]]] = {}
    for o, _tr in navs:
        own = mine[o["name"]]
        key = tuple(id(h) for h in own)
        if key not in asked:
            asked[key] = lost_fixes(ids, read, [*own, *bare] if own or not placed else [], labels, t0, t1, [h for h, _t in placed if not any(h is x for x in own)])
        out[o["name"]] = asked[key]
    return out


def jump(tr: Track, thr: Optional[float] = None) -> Optional[Dict[str, float]]:
    """The largest step of a position its own motion does not explain (chain_nav.resets): {m, t, n}"""
    from svcore.chain import _local
    from svcore.chain_nav import resets
    f = fixes(tr)
    n, e = _local(float(np.median(f[1])), float(np.median(f[2])), f[1], f[2])
    got = resets(f[0], n, e, thr, step_of(f[1]))
    if not got:
        return None
    top = max(got, key=lambda q: q["jump"])
    return {"m": top["jump"], "t": top["t"], "n": len(got)}


def published(name: str) -> bool:
    """A flight log's own published position (POS, GLOBAL_POSITION_INT): a copy of the solution flown on, not one more."""
    k = KNOWN_GROUPS.get(base_of(name))
    return k is not None and k.get("cls") == "navigation" and k.get("order") == 0


def around(e: np.ndarray, k: int, level: float) -> Tuple[int, int]:
    """The stretch an error was over `level` around its farthest sample k: (first, last) index. A sample or two back inside does
    not end it (svcore/gaps.episodes)."""
    over = e > level
    slack = max(2, int(0.004 * len(e)))
    ends = []
    for way in (range(k, -1, -1), range(k, len(e))):
        last = k
        for i in way:
            if over[i]:
                last = i
            elif abs(last - i) > slack:
                break
        ends.append(last)
    return ends[0], ends[1]


def together(navs: Sequence[Tuple[Dict, Track]]) -> Optional[Dict[str, Any]]:
    """Two solutions of one vehicle or more against each other, over the ground: {n, names, max, t, usual, level, span, stands, odd,
    rest, all, pair}. `odd`: with three or more, the one that left while the others stayed together - None when it cannot be
    told. One distance everywhere: with an odd one, `max` is ITS distance from the middle of the others (what the screen draws);
    else the distance of the two that were farthest apart (`pair`). `span`: while it was over `level`. `rest`: how far the
    others went from each other - in the whole recording (`all`), or in `span` where they parted at another time. The published
    copy of a solution is not counted as one more. `stands` is judged on the recording as it is; the numbers are without the samples that stand alone (`far`, `often`:
    as `compare` has them), and `alone`: it stands for those only."""
    own = [(o, tr) for o, tr in navs if not published(o["name"])]
    if len(own) < 2:
        own = list(navs)
    if len(own) < 2:
        return None
    got = _together(own)
    known: Dict[str, Tuple[Track, Lone]] = {}
    lone = _lone({o["name"]: (tr, known) for o, tr in own})
    if got is None or not lone:
        return got and {**{k: v for k, v in got.items() if k != "read"}, "far": [], "often": None, "alone": False}
    clean = _together([(o, known[o["name"]][0]) for o, _tr in own])
    clean = clean if clean is not None else got
    t, d = got["read"]
    side = _beside(clean["max"], lone, t, d, max(float(tr[0][-1] - tr[0][0]) for _o, tr in own))
    return {**{k: v for k, v in clean.items() if k != "read"}, "stands": got["stands"], "alone": bool(got["stands"] and not clean["stands"] and side["far"]), **side}


def _together(own: Sequence[Tuple[Dict, Track]]) -> Optional[Dict[str, Any]]:
    t0, t1 = max(tr[0][0] for _o, tr in own), min(tr[0][-1] for _o, tr in own)
    if not t1 > t0:
        return None
    t = max((tr[0] for _o, tr in own), key=len)          # the samples themselves: the largest distance is the one the screen draws
    t = t[(t >= t0) & (t <= t1)]
    if not 500 <= len(t) <= 50000:
        t = np.linspace(t0, t1, 2000 if len(t) < 500 else 50000)
    on: List[Track] = [[t, np.interp(t, tr[0], tr[1]), np.interp(t, tr[0], tr[2])] for _o, tr in own]
    n = len(own)
    D = np.zeros((n, n, len(t)))
    for i in range(n):
        for j in range(i + 1, n):
            D[i, j] = D[j, i] = apart(on[i], on[j])[1]
    far = D.max(axis=(0, 1))
    k = int(np.argmax(far))
    names = [o["name"] for o, _t in own]
    parted = bool(far[k] > STANDS * max(_quiet(t, far), 1 / STANDS))
    e, odd = far, None
    if n >= 3 and far[k] > 0:
        left = [float(max(D[i, j, k] for i in range(n) for j in range(n) if i != q and j != q)) for q in range(n)]
        q = int(np.argmin(left))
        if left[q] * 3 <= far[k]:
            odd = q
            e = apart([t, np.mean([x[1] for i, x in enumerate(on) if i != q], axis=0), np.mean([x[2] for i, x in enumerate(on) if i != q], axis=0)], on[q])[1]
            k = int(np.argmax(e))
    usual = _quiet(t, e)
    level = STANDS * max(usual, 1 / STANDS)
    a, b = around(e, k, min(level, 0.5 * float(e[k])))
    out: Dict[str, Any] = {"span": (float(t[a]), float(t[b])), "n": n, "names": names, "max": float(e[k]), "t": float(t[k]), "usual": usual,
                           "level": min(level, 0.5 * float(e[k])), "stands": parted and bool(e[k] > level), "read": (t, far), "odd": None, "rest": None, "all": True,
                           "pair": [names[i] for i in np.unravel_index(int(np.argmax(D[:, :, k])), (n, n))]}
    if odd is not None:
        others = D[np.ix_([i for i in range(n) if i != odd], [i for i in range(n) if i != odd])].max(axis=(0, 1))
        whole = float(others.max())
        out.update(odd=names[odd], all=bool(whole * 3 <= e[k]), rest=whole if whole * 3 <= e[k] else float(others[a:b + 1].max()))
    return out
