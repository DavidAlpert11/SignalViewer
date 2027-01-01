"""What a run's navigation is compared with, and how far it went from it (owner, 2026-12-24: "There is not always a precise
GNSS. Sometimes one simply compares with the GNSS that exists. And sometimes the recording has not even that, only a position").

`choose`: the truth (a simulation's 6-DOF, a reference system) - else the most precise GNSS receiver that rode along - else
the vehicle's own GNSS - else NOTHING, and that is said. A person's own choice (the names file's "reference") wins.
`compare`: each navigation solution against it. Against a truth the gap is the navigation's error. Against a receiver it is a
gap between the two: the receiver's delay is taken out, and a gap within what is usual between them is not said to be an error.
`together`: several solutions of one vehicle against each other - all that is left where there is no reference.
Pure: objects (svcore/objects.py) and a reader in, dicts out; the words are app/run_nav.py's."""
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.objects import KNOWN_GROUPS, NAMES, base_of, class_of_segment

Series = Tuple[np.ndarray, np.ndarray]
Reader = Callable[[str], Series]
Track = List[np.ndarray]                                 # [t, lat, lon]
PRECISE_WORDS = set(NAMES["precise_words"])
FINER = 3.0                                              # a receiver is the more precise one when its own noise is this much smaller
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
            return take(*got, "truth" if got[0]["cls"] == "truth" else "chosen", asked=True)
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


def step_of(y: np.ndarray, metres: float = np.radians(1.0) * 6378137.0) -> float:
    """The step a position is written with, in metres (a latitude in degrees; `metres`: of one unit of it - 1 for a height):
    nothing smaller than three of them is a gap."""
    from svcore.divergence import resolution
    y = np.asarray(y, dtype=np.float64)
    y = y[np.isfinite(y)]
    if not len(y):
        return 0.0
    _dec, steps, eps = resolution(y)
    return float(max(float(steps.max()) if len(steps) else 0.0, eps * float(np.abs(y).max())) * metres)


def lost_fixes(ids: Sequence[str], read: Reader, receivers: Sequence[Dict] = (), labels: Optional[Callable[[str], Optional[Dict[int, str]]]] = None,
               t0: float = -np.inf, t1: float = np.inf) -> List[Tuple[float, float]]:
    """When the vehicle had no GNSS fix: from what each receiver's group says of itself (chain_names.json gnss_health:
    satellites, a fix type, a word) and from its own positions missing. With several receivers: when none had one."""
    from svcore.chain import WORDS, split
    from svcore.nav_judge import joined
    from svcore.objects import classify
    H = WORDS["gnss_health"]
    word = re.compile(H["lost"], re.I)
    own = {".".join(split(((o.get("picks") or {}).get("lat") or {}).get("id", "/").split("/", 1)[-1])[0]): o for o in receivers}
    by: Dict[str, List[Tuple[float, float]]] = {}
    for i in ids:
        nm = i.split("/", 1)[-1]
        g, leaf = split(nm)
        key = ".".join(g)
        if not g or not (key in own or classify(re.split(r"[./\[]", nm.lower())[0])["cls"] == "receiver"):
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
        for k in np.flatnonzero(step > max(1.0, 5 * float(np.median(step)))):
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


def compare(ref: Dict[str, Any], navs: Sequence[Tuple[Dict, Track]], receivers: Sequence[Tuple[Dict, Track]] = (), lost: Sequence[Tuple[float, float]] = (),
            sigma: Optional[Callable[[Dict, np.ndarray], Optional[np.ndarray]]] = None, own: Optional[float] = None,
            found: Optional[Dict[str, Tuple[Track, List[Dict[str, Any]]]]] = None) -> Dict[str, Any]:
    """Each solution against the reference `choose` found: {nav: [{name, max, t, usual, end, seconds, times, stands}] the
    farthest first, gnss: {name, m, lag} - the usual (median) error of the vehicle's own receiver against a truth, noise: what is
    usual between a receiver taken as the reference and the solutions}. `stands`: worth saying as a gap. Against a truth also
    `lag` (its delay, taken out), `judge` (svcore/nav_judge.py) and `beyond`: in doubt. `lost`: when the vehicle had no fix;
    `sigma(solution, t)`: the uncertainty it logged of itself; `own`: a person's own limit (m) - it decides alone.
    A place off its track in a sample or two (svcore/wild.py) is not the gap: it is taken out of every track and said in the row, `far`: [{of: whose, d: m off
    its own track, t, n: samples}], where it is farther than the gap. `found`: wild.cleaned of each track by name, when known."""
    from svcore import nav_judge as nj
    from svcore.navcheck import stretches
    from svcore.wild import cleaned
    out: Dict[str, Any] = {"nav": [], "gnss": None, "noise": None, "lost": [tuple(x) for x in lost]}
    a, truth = ref["track"], ref["kind"] == "truth"
    if a is None:
        return out
    def clean(o: Dict, tr: Track) -> Track:
        if o["name"] not in known:
            known[o["name"]] = cleaned(tr)
        return known[o["name"]][0]
    known = dict(found or {})
    a = clean(ref["obj"], a)
    navs, receivers = ([(o, clean(o, tr)) for o, tr in x] for x in (navs, receivers))
    others = [(o, tr) for o, tr in receivers if o is not ref["obj"]]
    if others and ref["kind"] in ("truth", "precise"):
        u = usual_error(a, fixes(others[0][1]), lost=lost)          # at its own fixes: a position held until the next one is no error of it
        if u:
            out["gnss"] = {"name": others[0][0]["name"], **u}
    rows = []
    lags: Dict[str, float] = {}
    told: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}  # against a receiver: the distance as it stands, its delay in it
    for o, tr in navs:
        if o is ref["obj"]:
            continue
        quiet: Optional[float] = None
        if truth:
            lags[o["name"]] = _own_delay(a, tr)
            t, d = apart(a, tr, lags[o["name"]])
        else:                                            # at the receiver's own fixes: between two of them it says nothing
            at = fixes(a)
            got = usual_error(tr, at, both=True)
            if got is None:
                continue
            quiet = got["m"]
            t, d = apart(tr, at, got["lag"])
            if len(d) >= 20:                             # one fix off its place is the receiver's
                d = np.median(np.lib.stride_tricks.sliding_window_view(np.r_[d[0], d, d[-1]], 3), axis=1)
            told[o["name"]] = apart(tr, at)
        if len(d) >= 20:
            rows.append((o, t, d, quiet))
    if rows and not truth:                               # one of them agrees with it best: that is the most its own noise can be
        out["noise"] = min(q for _o, _t, _d, q in rows if q is not None)
    tr_step = {o["name"]: tr[1] for o, tr in navs}
    for o, t, d, _q in rows:
        i = int(np.argmax(d))
        v = _speed(a, float(t[i]))
        unit = out["gnss"]["m"] if out["gnss"] else out["noise"]
        stands = True
        more: Dict[str, Any] = {}
        far = float(d[i]), float(t[i])
        if o["name"] in told:                            # what is said is what the distance reads there: judged without the delay and a lone fix, said with them in
            ts, ds = told[o["name"]]
            more["scatter"] = _quiet(ts, ds) if len(ds) >= 20 else None        # what that distance usually reads: the receiver's own noise and delay
            p_, q_ = around(d, i, 0.5 * float(d[i]))
            in_ = np.flatnonzero((ts >= t[p_]) & (ts <= t[q_]) & (ds <= 1.5 * np.interp(ts, t, d)))
            if len(in_):
                top = int(in_[np.argmax(ds[in_])])
                far = float(ds[top]), float(ts[top])
        if truth:                                        # the one rule ([[chain]] says the same)
            base = out["gnss"]["m"] if out["gnss"] else None
            if own is not None:
                spans = stretches(t, d, own, 1.0)
                j = {**nj.judge(t, d, None, lost), "verdict": "doubt" if spans else "ok", "by": "own", "spans": spans, "limit": own, "maxIn": max((q["peak"] for q in spans), default=None)}
            else:
                j = nj.judge(t, d, base, lost, sigma(o, t) if sigma else None, step_of(tr_step[o["name"]]))
                rest = [float(x[2].max()) for x in rows if x[0] is not o]
                if j["verdict"] is None and len(rest) >= 2:     # no GNSS, no uncertainty - but two other solutions of the same flight
                    k = nj.judge(t, d, max(rest), (), None, step_of(tr_step[o["name"]]))
                    if k["verdict"] == "doubt":          # lastingly 3 x farther than either of them ever was: it left them
                        j = {**k, "by": "others", "lost": j["lost"], "n": max(rest)}
            more = {"judge": {**j, "base": base if base is not None else j.pop("n", None)}, "beyond": j["verdict"] == "doubt", "lag": lags[o["name"]]}
        if not truth:                                    # what lasts is a gap: three fixes and more
            over = d > STANDS * max(out["noise"], 0.05)
            stands = bool(np.any(np.lib.stride_tricks.sliding_window_view(over, 3).all(axis=1)))
        out["nav"].append({"name": o["name"], "max": far[0], "t": far[1], "usual": float(np.median(d)), "end": float(d[-1]),
                           "seconds": float(d[i] / v) if v and v > 1.0 else None, "times": float(d[i] / unit) if unit else None, "stands": stands,
                           "far": _beyond(far[0], {x: known[x][1] for x in (o["name"], ref["obj"]["name"])}), **more})
    out["nav"].sort(key=lambda r: (-int(r["stands"]), -r["max"]))
    return out


def _beyond(most: float, by: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """The wild samples farther off than `most`, the farthest first, each with whose it is."""
    return sorted(({"of": who, **q} for who, qs in by.items() for q in qs if q["d"] > most), key=lambda q: -q["d"])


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
    copy of a solution is not counted as one more."""
    own = [(o, tr) for o, tr in navs if not published(o["name"])]
    if len(own) < 2:
        own = list(navs)
    if len(own) < 2:
        return None
    from svcore.wild import cleaned
    found = {o["name"]: cleaned(tr) for o, tr in own}
    own = [(o, found[o["name"]][0]) for o, _tr in own]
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
                           "level": min(level, 0.5 * float(e[k])), "stands": parted and bool(e[k] > level), "far": _beyond(float(e[k]), {x: q[1] for x, q in found.items()}), "odd": None, "rest": None, "all": True,
                           "pair": [names[i] for i in np.unravel_index(int(np.argmax(D[:, :, k])), (n, n))]}
    if odd is not None:
        others = D[np.ix_([i for i in range(n) if i != odd], [i for i in range(n) if i != odd])].max(axis=(0, 1))
        whole = float(others.max())
        out.update(odd=names[odd], all=bool(whole * 3 <= e[k]), rest=whole if whole * 3 <= e[k] else float(others[a:b + 1].max()))
    return out
