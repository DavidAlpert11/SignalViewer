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

from svcore.objects import KNOWN_GROUPS, NAMES, base_of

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


def apart(a: Track, b: Track, lag: float = 0.0) -> Tuple[np.ndarray, np.ndarray]:
    """How far b is from a (m, horizontal), at b's samples inside a's time; lag: b is this much behind (below 0: a is)."""
    from svcore.chain import _local
    t = b[0]
    w = (t - lag >= a[0][0]) & (t - lag <= a[0][-1])
    n, e = _local(float(np.median(a[1])), float(np.median(a[2])), np.r_[a[1], b[1][w]], np.r_[a[2], b[2][w]])
    k = len(a[0])
    at = t[w] - lag
    d = np.hypot(n[k:] - np.interp(at, a[0], n[:k]), e[k:] - np.interp(at, a[0], e[:k]))
    # a hole in the reference is not a straight line flown: nothing is said inside it
    step = np.diff(a[0])
    if len(step):
        i = np.clip(np.searchsorted(a[0], at, "right") - 1, 0, len(step) - 1)
        ok = step[i] <= max(1.0, 5 * float(np.median(step)))
        return t[w][ok], d[ok]
    return t[w], d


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
    """{obj, kind: truth | precise | gnss | chosen | none, why: accuracy | word | noise (of a precise one), track, choices}.
    `choices`: every object it could be, [{name, cls}], the ones of the usual order first."""
    have = [(o, track(o, read)) for o in objs if not o.get("aim") and o.get("cls") in ("truth", "receiver", "navigation")]
    placed = [(o, tr) for o, tr in have if tr]
    rank = {"truth": 0, "receiver": 1, "navigation": 2}
    out: Dict[str, Any] = {"obj": None, "kind": "none", "why": None, "track": None,
                           "choices": [{"name": o["name"], "cls": o["cls"]} for o, _t in sorted(placed, key=lambda x: rank[x[0]["cls"]])]}

    def take(o: Dict, tr: Track, kind: str, why: Optional[str] = None) -> Dict[str, Any]:
        return {**out, "obj": o, "track": tr, "kind": kind, "why": why}
    if want:
        got = next(((o, tr) for o, tr in placed if o["name"] == want), None)
        if got:
            return take(*got, "truth" if got[0]["cls"] == "truth" else "chosen")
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


LEFT = 5.0                                               # a solution left its own usual when it is this many times further than in its quietest part
OVER_GNSS = 1.5                                          # ... or this much worse than the vehicle's own receiver usually is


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


def quietest(t: np.ndarray, d: np.ndarray, parts: int = 20) -> float:
    """What a distance usually is at its best: 95 % of it in the quietest of the recording's parts - an error that grows
    through the whole run has no other usual."""
    ok = np.isfinite(d) & np.isfinite(t)
    t, d = t[ok], np.abs(d[ok])
    if not len(d):
        return 0.0
    edges = np.linspace(t[0], t[-1], parts + 1)
    p = [float(np.percentile(d[w], 95)) for a, b in zip(edges[:-1], edges[1:]) for w in [(t >= a) & (t <= b)] if w.sum() >= 5]
    return min(p) if len(p) >= 4 else float(np.percentile(d, 95))


def far_from_truth(t: np.ndarray, d: np.ndarray, gnss: Optional[float], step: float = 0.0) -> Dict[str, Any]:
    """From which distance a solution is far from the truth in THIS recording - no metres are given from outside: worse than
    the vehicle's own receiver usually is (`gnss`, m), or with no receiver, than itself in its quietest part.
    {limit (m), unit (what it is counted in, m), of: "gnss" | "own"}"""
    unit = gnss if gnss else quietest(t, d)
    return {"limit": max((OVER_GNSS if gnss else LEFT) * unit, 3.0 * step), "unit": max(unit, step), "of": "gnss" if gnss else "own"}


def usual_error(ref: Track, gnss: Track, both: bool = False) -> Optional[Dict[str, float]]:
    """How far a receiver usually is from `ref` (95 % of its samples within it) with its delay taken out: a receiver a
    quarter of a second late stands metres behind along the track, which is no noise. {"m", "lag"}. `both`: `ref` is no
    truth - it may be the late one (a lag below 0), and the usual is the quieter parts' (a solution that drifts)."""
    best = None
    k = max(1, len(gnss[0]) // 4000)                     # (the delay is found on this many; nothing is drawn or counted from it)
    some = [x[::k] for x in gnss]
    for lag in np.arange(-3.0 if both else 0.0, 3.01, 0.05):
        t, d = apart(ref, some, float(lag))
        if len(d) < 20:
            return None
        m = _quiet(t, d) if both else float(np.percentile(d, 95))
        if best is None or m < best["m"] - 1e-9:
            best = {"m": m, "lag": float(round(lag, 2))}
    return best


def compare(ref: Dict[str, Any], navs: Sequence[Tuple[Dict, Track]], receivers: Sequence[Tuple[Dict, Track]] = ()) -> Dict[str, Any]:
    """Each solution against the reference `choose` found: {nav: [{name, max, t, usual, end, seconds, times, stands}] the
    farthest first, gnss: {name, m, lag} - the usual error of the vehicle's own receiver against a truth, noise: what is
    usual between a receiver taken as the reference and the solutions}. `stands`: worth saying as a gap."""
    out: Dict[str, Any] = {"nav": [], "gnss": None, "noise": None}
    a, truth = ref["track"], ref["kind"] == "truth"
    if a is None:
        return out
    others = [(o, tr) for o, tr in receivers if o is not ref["obj"]]
    if others and ref["kind"] in ("truth", "precise"):
        u = usual_error(a, fixes(others[0][1]))          # at its own fixes: a position held until the next one is no error of it
        if u:
            out["gnss"] = {"name": others[0][0]["name"], **u}
    rows = []
    for o, tr in navs:
        if o is ref["obj"]:
            continue
        quiet: Optional[float] = None
        if truth:
            t, d = apart(a, tr)
        else:                                            # at the receiver's own fixes: between two of them it says nothing
            at = fixes(a)
            got = usual_error(tr, at, both=True)
            if got is None:
                continue
            quiet = got["m"]
            t, d = apart(tr, at, got["lag"])
            if len(d) >= 20:                             # one fix off its place is the receiver's
                d = np.median(np.lib.stride_tricks.sliding_window_view(np.r_[d[0], d, d[-1]], 3), axis=1)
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
        beyond: Optional[bool] = None
        if truth:                                        # far for this recording, by the one rule ([[chain]] judges by it too)
            beyond = bool(d[i] > far_from_truth(t, d, out["gnss"]["m"] if out["gnss"] else None, step_of(tr_step[o["name"]]))["limit"])
        if not truth:                                    # what lasts is a gap: three fixes and more
            over = d > STANDS * max(out["noise"], 0.05)
            stands = bool(np.any(np.lib.stride_tricks.sliding_window_view(over, 3).all(axis=1)))
        out["nav"].append({"name": o["name"], "max": float(d[i]), "t": float(t[i]), "usual": float(np.median(d)), "end": float(d[-1]),
                           "seconds": float(d[i] / v) if v and v > 1.0 else None, "times": float(d[i] / unit) if unit else None, "stands": stands,
                           **({"beyond": beyond} if beyond is not None else {})})
    out["nav"].sort(key=lambda r: (-int(r["stands"]), -r["max"]))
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


def together(navs: Sequence[Tuple[Dict, Track]]) -> Optional[Dict[str, Any]]:
    """Two solutions of one vehicle or more against each other: {n, names, max, t, odd, rest} - the farthest any two were
    apart; `odd`: with three or more, the one that left while the others stayed together (`rest` m) - None when it cannot be
    told. The published copy of a solution is not counted as one more."""
    own = [(o, tr) for o, tr in navs if not published(o["name"])]
    if len(own) < 2:
        own = list(navs)
    if len(own) < 2:
        return None
    t0, t1 = max(tr[0][0] for _o, tr in own), min(tr[0][-1] for _o, tr in own)
    if not t1 > t0:
        return None
    t = np.linspace(t0, t1, 2000)
    on = [[t, np.interp(t, tr[0], tr[1]), np.interp(t, tr[0], tr[2])] for _o, tr in own]
    n = len(own)
    D = np.zeros((n, n, len(t)))
    for i in range(n):
        for j in range(i + 1, n):
            D[i, j] = D[j, i] = apart(on[i], on[j])[1]
    far = D.max(axis=(0, 1))
    k = int(np.argmax(far))
    names = [o["name"] for o, _t in own]
    usual = _quiet(t, far)
    over = np.flatnonzero(far <= max(STANDS * max(usual, 1 / STANDS), 0.2 * float(far[k])))          # how long they were apart around it
    i0, i1 = np.searchsorted(over, k) - 1, np.searchsorted(over, k)
    span = (float(t[over[i0] + 1] if i0 >= 0 else t[0]), float(t[over[i1] - 1] if i1 < len(over) else t[-1]))
    out: Dict[str, Any] = {"span": span, "n": n, "names": names, "max": float(far[k]), "t": float(t[k]), "usual": usual, "stands": bool(far[k] > STANDS * max(usual, 1 / STANDS)),
                           "odd": None, "rest": None}
    if n >= 3 and far[k] > 0:
        left = [float(max(D[i, j, k] for i in range(n) for j in range(n) if i != q and j != q)) for q in range(n)]
        q = int(np.argmin(left))
        if left[q] * 3 <= far[k]:
            out.update(odd=names[q], rest=left[q])
    return out
