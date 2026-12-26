"""GN1 (owner, 2026-12-15): the flown path against the waypoints that exist - pure numbers on every sample, no app imports.

A mission reaches a recording in one of two shapes, told apart from the data, never from an autopilot's name:
- **held** - the waypoint in force, recorded all along (`wp.lat` holds a value while it is the one flown to): each value
  held is one waypoint, with the time it was in force;
- **a list** - the items uploaded, recorded in bursts (an autopilot writes its mission when it is sent: ArduPilot's
  `CMD`, a planner's table): a sequence number per item when the recording has one, an item sent again later is an edit
  made in flight; an item with no position (both 0, or not a number) is a non-navigation command - listed, not judged.

Then, per navigation item, in order: reached or skipped (the closest approach after the previous one was reached),
when, how near, the altitude at arrival against the planned one (the planned altitude's frame - above the start or
above sea level - decided by which fits the reached items); each leg's cross-track; a circle flown on a leg judged
against its own centre and radius (a least-squares circle); and the mission's own sanity (two items at one place, a
turn sharper than the vehicle can fly at the speed it flew, an item planned below where it started).

Positions come in local metres (north, east) - the caller converts; times in seconds."""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

G = 9.80665
Series = Tuple[np.ndarray, np.ndarray]


def _f(x) -> np.ndarray:
    return np.asarray(x, dtype=np.float64)


def _on(t: np.ndarray, s: Optional[Series]) -> Optional[np.ndarray]:
    """a sibling signal's value at each of the item's samples (the value recorded with it: the nearest sample, never a
    blend of two items' numbers)"""
    if s is None or not len(s[0]):
        return None
    ts, ys = _f(s[0]), _f(s[1])
    k = np.clip(np.searchsorted(ts, t), 0, len(ts) - 1)
    k0 = np.clip(k - 1, 0, len(ts) - 1)
    k = np.where(np.abs(ts[k0] - t) < np.abs(ts[k] - t), k0, k)
    return ys[k]


def bursts(t: np.ndarray, gap: float = 2.0) -> List[Tuple[int, int]]:
    """the samples in runs with no pause longer than `gap` s: [(first, last + 1), ...]"""
    if not len(t):
        return []
    cut = np.flatnonzero(np.diff(t) > gap) + 1
    a = np.r_[0, cut]
    b = np.r_[cut, len(t)]
    return list(zip(a.tolist(), b.tolist()))


def is_list(t: np.ndarray, span: Tuple[float, float], share: float = 0.1) -> bool:
    """recorded in bursts that together last at most `share` of the recording: a list sent, not a value held"""
    if len(t) < 1 or span[1] <= span[0]:
        return False
    return sum(float(t[b - 1] - t[a]) for a, b in bursts(t)) <= share * (span[1] - span[0])


def mission_list(lat: Series, lon: Series, alt: Optional[Series] = None, seq: Optional[Series] = None,
                 cmd: Optional[Series] = None, radius: Optional[Series] = None) -> Dict[str, Any]:
    """the items of a mission recorded as a list: {"items": navigation items in their order, "other": non-navigation
    commands, "edits": items sent again in flight, "uploads": the times each burst was sent}. Without a sequence number a
    later burst is a new mission: it replaces the earlier one (its items listed as edits)."""
    t, la = _f(lat[0]), _f(lat[1])
    lo = _on(t, lon)
    al = _on(t, alt)
    sq = _on(t, seq)
    cm = _on(t, cmd)
    rd = _on(t, radius)
    bs = bursts(t)
    burst_of = np.zeros(len(t), dtype=int)
    for k, (a, b) in enumerate(bs):
        burst_of[a:b] = k
    items: Dict[Any, Dict[str, Any]] = {}
    edits: List[Dict[str, Any]] = []
    for i in range(len(t)):
        key: Any = int(sq[i]) if sq is not None and np.isfinite(sq[i]) else (int(burst_of[i]), i - bs[burst_of[i]][0])
        nav = lo is not None and np.isfinite(la[i]) and np.isfinite(lo[i]) and not (la[i] == 0 and lo[i] == 0)
        it = {"seq": key if isinstance(key, int) else key[1], "t": float(t[i]), "nav": bool(nav),
              "lat": float(la[i]) if nav else None, "lon": float(lo[i]) if nav and lo is not None else None,
              "alt": float(al[i]) if al is not None and np.isfinite(al[i]) else None,
              "cmd": float(cm[i]) if cm is not None and np.isfinite(cm[i]) else None,
              "radius": float(rd[i]) if rd is not None and np.isfinite(rd[i]) and rd[i] > 0 else None,
              "burst": int(burst_of[i])}
        old = items.get(key)
        if old is not None and (old["lat"], old["lon"], old["alt"], old["cmd"]) != (it["lat"], it["lon"], it["alt"], it["cmd"]):
            edits.append({"seq": it["seq"], "t": it["t"], "was": {k: old[k] for k in ("lat", "lon", "alt", "cmd")}})
        items[key] = it
    if sq is None and len(bs) > 1:                       # no sequence: the last burst is the mission
        last = len(bs) - 1
        edits = [{"seq": it["seq"], "t": it["t"], "replaced": True} for k, it in items.items() if it["burst"] < last]
        items = {k: it for k, it in items.items() if it["burst"] == last}
    order = sorted(items.values(), key=lambda x: (x["seq"], x["t"]))
    return {"items": [x for x in order if x["nav"]], "other": [x for x in order if not x["nav"]], "edits": edits,
            "uploads": [float(t[a]) for a, _ in bs]}


def fit_circle(n: np.ndarray, e: np.ndarray) -> Optional[Dict[str, float]]:
    """the least-squares circle through points (Kåsa): centre, radius, and how far the points lie from it (RMS, max)"""
    ok = np.isfinite(n) & np.isfinite(e)
    n, e = n[ok], e[ok]
    if len(n) < 5:
        return None
    A = np.column_stack([n, e, np.ones(len(n))])
    b = n ** 2 + e ** 2
    sol, *_ = np.linalg.lstsq(A, b, rcond=None)
    cn, ce = sol[0] / 2, sol[1] / 2
    r2 = sol[2] + cn ** 2 + ce ** 2
    if not np.isfinite(r2) or r2 <= 0:
        return None
    R = math.sqrt(r2)
    d = np.hypot(n - cn, e - ce) - R
    return {"n": float(cn), "e": float(ce), "radius": R, "rms": float(np.sqrt(np.mean(d ** 2))), "max": float(np.max(np.abs(d)))}


def turning_run(t: np.ndarray, course: np.ndarray, bridge: float = 2.0) -> Optional[Tuple[int, int, float]]:
    """the longest turn one way: (first, last + 1, how far it turned in degrees) - the stretch where the course keeps
    turning to one side (a pause under a tenth of the run's typical rate, or a turn the other way shorter than `bridge`
    s - a gust, a correction - does not end it)"""
    if len(t) < 5:
        return None
    rate = np.nan_to_num(np.gradient(course, t), posinf=0.0, neginf=0.0)      # (NaN is equal to nothing: the walk below never ended on one)
    big = float(np.nanmedian(np.abs(rate))) if np.isfinite(rate).any() else 0.0
    sgn = np.sign(np.where(np.abs(rate) < 0.1 * big, 0.0, rate))
    runs: List[List[float]] = []                         # [sign, first, last + 1]
    i = 0
    while i < len(t):
        s = sgn[i]
        j = i
        while j < len(t) and sgn[j] == s:
            j += 1
        runs.append([s, i, j])
        i = j
    merged: List[List[float]] = []
    for r in runs:                                       # a short stretch the other way (or a pause) joins its neighbours
        short = float(t[int(r[2]) - 1] - t[int(r[1])]) < bridge
        if merged and (r[0] in (0, merged[-1][0]) or short):
            merged[-1][2] = r[2]
            if merged[-1][0] == 0:                       # a run that began with a pause takes the turn's side
                merged[-1][0] = r[0]
            if merged[-1][0] == 0:
                merged[-1][0] = r[0]
        else:
            merged.append(list(r))
    best: Optional[Tuple[int, int, float]] = None
    for s_, a, b in merged:
        a, b = int(a), int(b)
        if s_ == 0 or b - a < 3:
            continue
        turned = abs(float(course[b - 1] - course[a]))
        if best is None or turned > best[2]:
            best = (a, b, turned)
    return (best[0], best[1], math.degrees(best[2])) if best else None


def orbit(t: np.ndarray, n: np.ndarray, e: np.ndarray, course: np.ndarray, centre: Optional[Tuple[float, float]] = None,
          radius: Optional[float] = None, least: float = 300.0) -> Optional[Dict[str, Any]]:
    """a circle flown in this stretch (the course turns `least`° or more one way): the fitted circle, how far the track
    keeps from it, its centre against the point it should circle and its radius against the planned one"""
    run = turning_run(t, course)
    if run is None or run[2] < least:
        return None
    a, b, turned = run
    c = fit_circle(n[a:b], e[a:b])
    if c is None:
        return None
    out: Dict[str, Any] = {**c, "turned": turned, "t0": float(t[a]), "t1": float(t[b - 1]), "laps": turned / 360.0}
    if centre is not None:
        # a loiter circles its point (the point inside, near the centre); a turn that ends at the point passes through
        # it (the point on the circle) - only a loiter's centre is judged against the point
        d = float(math.hypot(c["n"] - centre[0], c["e"] - centre[1]))
        if d < c["radius"] / 2:
            out["off"] = d
        else:
            out["through"] = abs(d - c["radius"])
    if radius:
        out["planned"] = float(radius)
        out["radiusErr"] = c["radius"] - float(radius)
    return out


def fly_order(t: np.ndarray, n: np.ndarray, e: np.ndarray, alt: Optional[np.ndarray], pts: Sequence[Dict], radius: float) -> List[Dict]:
    """each item of a list in its order: the closest approach after the previous one was reached (a skipped item does
    not move the search on), reached when within `radius`; out of order when it was nearest before the one before it"""
    out: List[Dict] = []
    t_from = float(t[0]) if len(t) else 0.0
    for k, p in enumerate(pts):
        m = t >= t_from
        if not m.any():
            out.append({"k": k, "reached": False, "pass": None, "tPass": None})
            continue
        d = np.hypot(n[m] - p["n"], e[m] - p["e"])
        i = int(np.nanargmin(d))
        dd = float(d[i])
        tp = float(t[m][i])
        dall = np.hypot(n - p["n"], e - p["e"])
        j = int(np.nanargmin(dall))
        row: Dict[str, Any] = {"k": k, "pass": dd, "tPass": tp, "reached": dd <= radius,
                               "alt": float(alt[m][i]) if alt is not None else None}
        if not row["reached"] and float(dall[j]) <= radius:
            row["early"] = float(t[j])                   # reached, but before the item it follows
        if row["reached"]:
            t_from = tp
        out.append(row)
    return out


def altitude_frame(rows: Sequence[Dict], alt0: float) -> Optional[str]:
    """the planned altitudes' frame - "start" (above where the track started) or "msl" (as recorded) - whichever lies
    nearer the altitude at arrival over the items reached"""
    pairs = [(r["alt"], r["altPlan"]) for r in rows if r.get("reached") and r.get("alt") is not None and r.get("altPlan") is not None]
    if not pairs:
        return None
    a = np.array(pairs, dtype=float)
    rel = float(np.median(np.abs(a[:, 0] - alt0 - a[:, 1])))
    ab = float(np.median(np.abs(a[:, 0] - a[:, 1])))
    return "start" if rel <= ab else "msl"


def sanity(pts: Sequence[Dict], speed_at: Sequence[Optional[float]], roll_max: float, frame: Optional[str], alt0: float) -> List[Dict]:
    """the mission's own findings, from the plan alone and the speed it was flown at: two items at one place, a turn
    sharper than the vehicle can fly (the radius V² / (g·tan(roll max)) needs R·tan(θ/2) of each leg beside the corner),
    an item planned below where the vehicle started"""
    out: List[Dict] = []
    a_lat = G * math.tan(math.radians(min(max(roll_max, 1.0), 89.0)))
    for k in range(1, len(pts)):
        L = math.hypot(pts[k]["n"] - pts[k - 1]["n"], pts[k]["e"] - pts[k - 1]["e"])
        if L < 1.0:
            out.append({"code": "wpSame", "k": k + 1, "j": k, "d": L})
    for k in range(1, len(pts) - 1):
        a = np.array([pts[k]["n"] - pts[k - 1]["n"], pts[k]["e"] - pts[k - 1]["e"]])
        b = np.array([pts[k + 1]["n"] - pts[k]["n"], pts[k + 1]["e"] - pts[k]["e"]])
        La, Lb = float(np.hypot(*a)), float(np.hypot(*b))
        if La < 1.0 or Lb < 1.0:
            continue
        th = math.degrees(math.acos(max(-1.0, min(1.0, float(a @ b) / (La * Lb)))))
        v = speed_at[k] if k < len(speed_at) else None
        if v is None or v <= 0.5 or th < 5:
            continue
        R = v * v / a_lat
        need = R * math.tan(math.radians(min(th, 179.0)) / 2)
        if need > min(La, Lb):
            out.append({"code": "wpTurn", "k": k + 1, "turn": th, "v": v, "r": R, "need": need, "leg": min(La, Lb), "roll": roll_max})
    if frame == "start":
        for k, p in enumerate(pts):
            if p.get("altPlan") is not None and p["altPlan"] < 0:
                out.append({"code": "wpBelow", "k": k + 1, "alt": p["altPlan"]})
    elif frame == "msl":
        for k, p in enumerate(pts):
            if p.get("altPlan") is not None and p["altPlan"] < alt0:
                out.append({"code": "wpBelow", "k": k + 1, "alt": p["altPlan"] - alt0})
    return out
