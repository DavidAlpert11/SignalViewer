"""WA-6 (owner, 2026-12-24: "this immediately shows me the bottom line, zoomed out"): what a run came to, in numbers - how it
ended, how far each navigation solution went from the reference and when, and a waypoint guidance took for reached that it was
not. Pure: the plan (chain.plan), a reader and the checked stages in, a dict out; the words are the app's.

No threshold decides that a gap is "close" (owner: "it depends on the situation, the speed"): the gap is given in metres, in
seconds of flight at the speed of that moment, and against the usual error of the vehicle's GNSS. What it is compared with,
and how: svcore/reference.py (`kind`; a GNSS is a reference, not the truth; "none" is said, never a gap)."""
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import reference as rf
from svcore.chain import _local, _position, held_points, sigma_at, stated

Series = Tuple[np.ndarray, np.ndarray]
Reader = Callable[[str], Series]
_DIST = re.compile(r"^(?:dist(?:ance)?|range|rng)_?(?:to_?|2_?)?(?:wp|waypoint)$|^(?:wp|waypoint)_?(?:dist(?:ance)?|range|rng)$", re.I)


def _end(track: List[np.ndarray], target: Optional[List[np.ndarray]]) -> Optional[Dict[str, Any]]:
    """The closest the vehicle came to the target; `closing`: it was still coming closer when the recording ended.
    None for a vehicle that began at it - the point it is sent to moves with it, or is its home: nothing was reached (INS-L)."""
    if target is None:
        return None
    t = track[0]
    w = (t >= target[0][0]) & (t <= target[0][-1])
    if w.sum() < 5:
        return None
    n, e = _local(float(np.median(track[1])), float(np.median(track[2])), np.r_[track[1][w], np.interp(t[w], target[0], target[1])],
                  np.r_[track[2][w], np.interp(t[w], target[0], target[2])])
    k = int(w.sum())
    d = np.hypot(n[:k] - n[k:], e[:k] - e[k:])
    i, tw = int(np.argmin(d)), t[w]
    way = float(np.sum(np.hypot(np.diff(n[:k]), np.diff(e[:k]))))
    if float(np.median(d[tw <= tw[0] + 1.0])) <= max(1.0, 0.01 * way):
        return None
    back = tw >= tw[-1] - 1.0
    rate = float((d[-1] - d[back][0]) / (tw[-1] - tw[back][0])) if tw[-1] > tw[back][0] else 0.0
    return {"d": float(d[i]), "t": float(tw[i]), "closing": bool(i >= k - 2 and rate < -0.5), "rate": rate}


def _believed(p: Dict, read: Reader, ids: Sequence[str], track: List[np.ndarray], missed: Dict[str, float], lim: float) -> Optional[float]:
    """The distance guidance itself recorded to the waypoint at the moment it was passed - only when it says "arrived"
    where the vehicle was far, and only when that signal is this distance at all: it agrees with the positions around
    another waypoint of the same run."""
    sid = next((i for i in ids if _DIST.match(re.sub(r"\s*\[[^\]]*\]$", "", re.split(r"[./]", i)[-1]))), None)
    wps = p.get("waypoints") or []
    pos = _position(wps[0], read) if wps else None
    if sid is None or not pos:
        return None
    t, y = (np.asarray(v, dtype=np.float64) for v in read(sid))
    n0, e0 = _local(float(np.median(track[1])), float(np.median(track[2])), track[1], track[2])
    good = False
    for h in held_points(pos[0], pos[1]):
        if h["t0"] <= missed["t"] <= h["t1"] + 1.0 or h["t1"] - h["t0"] < 2:
            continue
        w = (t >= h["t0"]) & (t < h["t1"]) & np.isfinite(y)
        if w.sum() < 10:
            continue
        hn, he = _local(float(np.median(track[1])), float(np.median(track[2])), np.array([h["lat"]]), np.array([h["lon"]]))
        true = np.hypot(np.interp(t[w], track[0], n0) - hn[0], np.interp(t[w], track[0], e0) - he[0])
        good = good or float(np.median(np.abs(y[w] - true))) < lim
    at = float(np.interp(missed["t"], t[np.isfinite(y)], y[np.isfinite(y)])) if np.isfinite(y).any() else np.nan
    return at if good and 0 <= at < lim and missed["d"] - at > lim else None


def switches(modes: Optional[Tuple[np.ndarray, Sequence[str]]], most: int = 200) -> List[Dict[str, Any]]:
    """When the vehicle changed its mode, and to which (the first is where it began)."""
    if not modes or not len(modes[0]):
        return []
    names = list(modes[1])
    return [{"t": float(modes[0][i]), "name": str(names[i])} for i in range(len(names)) if i == 0 or names[i] != names[i - 1]][:most]


def navigation(p: Dict, read: Reader, ids: Sequence[str] = ()) -> Dict[str, Any]:
    """How far each navigation solution went, from what, and the solutions against each other - of any recording that has
    one, a whole chain or not. {ref, kind, refWhy, truth, choices, solutions (their names), jump, nav, gnss, noise, together}. `p["found"]`: a dict the
    tracks without their wild samples are left in, for who goes on with them (reference.compare)."""
    objs = [o for o in [p.get("truth")] + list(p.get("receivers") or []) + list(p.get("navigation") or []) if o]
    ref = p.get("reference") or rf.choose(objs, read, ids, p.get("wantRef"))
    navs = [(o, tr) for o, tr in ((o, rf.track(o, read)) for o in p.get("navigation") or []) if tr]
    rcv = [(o, tr) for o, tr in ((o, rf.track(o, read)) for o in p.get("receivers") or []) if tr]
    # when the vehicle had no fix, and what each solution logs of its own uncertainty: what its error is judged by (nav_judge)
    truths = [(o, tr) for o, tr in ((o, rf.track(o, read)) for o in p.get("truths") or []) if tr]
    lost = rf.losses(navs, p.get("receivers") or [], truths, read, ids, p.get("labels")) if ids else {o["name"]: [] for o, _t in navs}
    sigma = lambda o, t: sigma_at(t, stated(o, ids, "pos") or stated(o, ids, "ground"), read)          # noqa: E731
    alone = not ref["obj"]                               # only then: what its own track says is all there is
    jumps = sorted(({"name": o["name"], **j} for o, j in ((o, rf.jump(tr)) for o, tr in navs) if j), key=lambda q: -q["m"]) if alone else []
    got = _each_its_own(ref, navs, rcv, [x for x in truths if x[0] is not ref["obj"]], lost, sigma, p.get("own"), p.get("found"))
    first = [x for x in navs if x[0] is not ref["obj"] and (got["of"].get(x[0]["name"]) or ref["obj"]) is ref["obj"]]      # (the solutions of one vehicle)
    return {"ref": ref["obj"]["name"] if ref["obj"] else None, "kind": ref["kind"], "refWhy": ref["why"], "truth": ref["kind"] == "truth", "choices": ref["choices"],
            "solutions": [o["name"] for o, _t in navs], "jump": jumps[0] if jumps else None, **got["said"], "together": rf.together(first or navs)}


def _each_its_own(ref: Dict[str, Any], navs: List[Any], rcv: List[Any], truths: List[Any], lost: Any, sigma: Any, own: Optional[float], found: Any = None) -> Dict[str, Any]:
    """rf.compare, each solution with the reference of its own vehicle (rf.own_reference) where the recording has more than one: {said: as compare, of: {name: its
    reference}}. A row of another than `ref` says which, `of`, and by which receiver it was judged, `gnss`."""
    said = lambda r, n, q: rf.compare(r, n, q, lost, sigma, own, found)                                # noqa: E731
    if ref["obj"] is None or ref["kind"] == "chosen" or ref.get("asked"):
        return {"said": said(ref, navs, rcv), "of": {}}
    heads = truths if ref["kind"] == "truth" else rcv
    of = rf.own_reference(ref["obj"], [(ref["obj"], ref["track"]), *[x for x in heads if x[0] is not ref["obj"]], *navs, *(rcv if ref["kind"] == "truth" else [])])
    mine = lambda xs, h: [x for x in xs if of.get(x[0]["name"], x[0]) is h or x[0] is h]                # noqa: E731
    others = [x for x in heads if x[0] is not ref["obj"] and any(of.get(o["name"]) is x[0] for o, _t in navs)]
    if not others:
        return {"said": said(ref, navs, rcv), "of": of}
    out = said(ref, mine(navs, ref["obj"]), mine(rcv, ref["obj"]))
    for h, tr in others:
        got = said({**ref, "obj": h, "track": tr}, mine(navs, h), mine(rcv, h))
        out["nav"] += [{"lost": got["lost"], **n, "of": h["name"], "gnss": got["gnss"], "noise": got["noise"]} for n in got["nav"]]
    out["nav"].sort(key=lambda r: (-int(r["stands"]), -r["max"]))
    return {"said": out, "of": of}


def answer(p: Dict, read: Reader, ids: Sequence[str], stages: Dict[str, Dict], wp_radius: float = 50.0,
           modes: Optional[Tuple[np.ndarray, Sequence[str]]] = None) -> Dict[str, Any]:
    out: Dict[str, Any] = {**(p.get("navAnswer") or navigation(p, read, ids)), "end": None, "waypoint": None, "modes": switches(modes)}
    # the path itself is judged on the truth, else on what is steadiest: a precise receiver, the navigation, the GNSS
    ref = p.get("reference") or {}
    flown = rf.track(p.get("truth"), read) or (ref.get("track") if ref.get("kind") == "precise" else None) \
        or next((tr for tr in (rf.track(o, read) for o in list(p.get("navigation") or []) + list(p.get("receivers") or [])) if tr), None)
    if flown is None:
        return out
    targets = [tr for tr in (rf.track(o, read) for o in p.get("targets") or []) if tr]
    out["end"] = _end(flown, targets[0] if targets else None)
    for el in (stages.get("guidance") or {}).get("elements") or []:
        for code, vals in el.get("why") or []:
            if code == "wpMissed":
                out["waypoint"] = {"k": vals["k"], "d": float(vals["d"]), "t": float(vals["t"]),
                                   "believed": _believed(p, read, ids, flown, vals, wp_radius)}
    return out
