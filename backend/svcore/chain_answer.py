"""WA-6 (owner, 2026-12-24: "this immediately shows me the bottom line, zoomed out"): what a run came to, in numbers - how it
ended, how far each navigation solution went from the reference and when, and a waypoint guidance took for reached that it was
not. Pure: the plan (chain.plan), a reader and the checked stages in, a dict out; the words are the app's.

No threshold decides that a gap is "close" (owner: "it depends on the situation, the speed"): the gap is given in metres, in
seconds of flight at the speed of that moment, and against the usual error of the vehicle's GNSS. The reference: the
model's truth, else the GNSS (`truth` says which: a GNSS is a reference, not the truth)."""
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.chain import _local, _position, held_points

Series = Tuple[np.ndarray, np.ndarray]
Reader = Callable[[str], Series]
_DIST = re.compile(r"^(?:dist(?:ance)?|range|rng)_?(?:to_?|2_?)?(?:wp|waypoint)$|^(?:wp|waypoint)_?(?:dist(?:ance)?|range|rng)$", re.I)


def _track(obj: Optional[Dict], read: Reader) -> Optional[List[np.ndarray]]:
    """An object's track (t, lat, lon) where it has a position."""
    pos = _position(obj, read) if obj else None
    if not pos or len(pos) < 2:
        return None
    t, la = (np.asarray(v, dtype=np.float64) for v in pos[0])
    lo = np.interp(t, np.asarray(pos[1][0], dtype=np.float64), np.asarray(pos[1][1], dtype=np.float64))
    ok = np.isfinite(t) & np.isfinite(la) & np.isfinite(lo) & ((la != 0) | (lo != 0))
    return [t[ok], la[ok], lo[ok]] if ok.sum() >= 20 else None


def _apart(a: List[np.ndarray], b: List[np.ndarray], lag: float = 0.0) -> Tuple[np.ndarray, np.ndarray]:
    """How far b is from a (m, horizontal), at b's samples inside a's time; lag: b is this much behind."""
    t = b[0]
    w = (t - lag >= a[0][0]) & (t - lag <= a[0][-1])
    n, e = _local(float(np.median(a[1])), float(np.median(a[2])), np.r_[a[1], b[1][w]], np.r_[a[2], b[2][w]])
    k = len(a[0])
    at = t[w] - lag
    return t[w], np.hypot(n[k:] - np.interp(at, a[0], n[:k]), e[k:] - np.interp(at, a[0], e[:k]))


def _speed(a: List[np.ndarray], t: float) -> Optional[float]:
    """The ground speed of a track around t, over a second each way (a noisy position is not differentiated)."""
    n, e = _local(float(np.median(a[1])), float(np.median(a[2])), a[1], a[2])
    t0, t1 = max(a[0][0], t - 1.0), min(a[0][-1], t + 1.0)
    if t1 - t0 < 0.5:
        return None
    v = np.hypot(np.interp(t1, a[0], n) - np.interp(t0, a[0], n), np.interp(t1, a[0], e) - np.interp(t0, a[0], e)) / (t1 - t0)
    return float(v)


def usual_error(ref: List[np.ndarray], gnss: List[np.ndarray]) -> Optional[Dict[str, float]]:
    """The GNSS's usual error (95 % of its samples within it) with its delay taken out: a receiver a quarter of a second
    late stands metres behind along the track, which is no noise. {"m", "lag"}"""
    best = None
    for lag in np.arange(0.0, 1.01, 0.05):
        _t, d = _apart(ref, gnss, float(lag))
        if len(d) < 20:
            return None
        m = float(np.percentile(d, 95))
        if best is None or m < best["m"] - 1e-9:
            best = {"m": m, "lag": float(lag)}
    return best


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


def answer(p: Dict, read: Reader, ids: Sequence[str], stages: Dict[str, Dict], wp_radius: float = 50.0,
           modes: Optional[Tuple[np.ndarray, Sequence[str]]] = None) -> Dict[str, Any]:
    truth = _track(p.get("truth"), read)
    receivers = [(o, _track(o, read)) for o in p.get("receivers") or []]
    gnss = next(((o, tr) for o, tr in receivers if tr), None)
    navs = [(o, tr) for o, tr in ((o, _track(o, read)) for o in p.get("navigation") or []) if tr]
    ref = truth or (gnss[1] if gnss else None)
    flown = ref or (navs[0][1] if navs else None)
    out: Dict[str, Any] = {"ref": (p["truth"]["name"] if truth else gnss[0]["name"] if gnss else None), "truth": truth is not None,
                           "end": None, "nav": [], "gnss": None, "waypoint": None, "modes": switches(modes)}
    if flown is None:
        return out
    targets = [tr for tr in (_track(o, read) for o in p.get("targets") or []) if tr]
    out["end"] = _end(flown, targets[0] if targets else None)
    if truth and gnss:
        u = usual_error(truth, gnss[1])
        if u:
            out["gnss"] = {"name": gnss[0]["name"], **u}
    if ref is not None:
        for o, tr in navs:
            t, d = _apart(ref, tr)
            if len(d) < 20:
                continue
            i = int(np.argmax(d))
            v = _speed(ref, float(t[i]))
            out["nav"].append({"name": o["name"], "max": float(d[i]), "t": float(t[i]), "usual": float(np.median(d)), "end": float(d[-1]),
                               "seconds": float(d[i] / v) if v and v > 1.0 else None,
                               "times": float(d[i] / out["gnss"]["m"]) if out["gnss"] and out["gnss"]["m"] > 0 else None})
        out["nav"].sort(key=lambda r: -r["max"])
    for el in (stages.get("guidance") or {}).get("elements") or []:
        for code, vals in el.get("why") or []:
            if code == "wpMissed":
                out["waypoint"] = {"k": vals["k"], "d": float(vals["d"]), "t": float(vals["t"]),
                                   "believed": _believed(p, read, ids, flown, vals, wp_radius)}
    return out
