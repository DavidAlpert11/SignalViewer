"""TM2 (spec docs/dev/SPEC_TEST_METHOD.md ★ A6 - binding validity masks): checks that need the vehicle working (how a
loop follows its command, its steps' overshoot) are judged only while it is: airborne (its height above the start
crosses a few metres and stays - svcore/story.py's takeoff / landing), else armed (an armed state, or ARMED /
DISARMED / LAND_COMPLETE events). Data outside is never judged. A recording with neither is judged whole - a bench
run, a simulation, a CSV - and the report says which window it used."""
from collections import OrderedDict
from typing import Dict, Optional

import numpy as np

from app.objecttrack import altitude

_CACHE: "OrderedDict[tuple, Optional[Dict]]" = OrderedDict()


def active_window(store, rid: str) -> Optional[Dict]:
    """{t0, t1, how: "airborne" | "armed" | "working"} of one open run, or None (judged whole)."""
    from app.sites import vehicle_drawn
    run = store.get(rid).run                   # as it is now: its data (a live one grows), its place in time, the kind of vehicle chosen since
    key = (id(store), rid, id(run), store.data_key(rid), float(run.time_offset or 0.0), repr(vehicle_drawn(store, rid)))
    if key in _CACHE:
        return _CACHE.get(key)
    try:
        got = _airborne(store, rid) or _armed(store, rid)
    except Exception:                          # a recording these readers were not written for: judged whole, as before
        got = None
    _CACHE[key] = got
    while len(_CACHE) > 64:
        _CACHE.popitem(last=False)
    return got                                 # (the answer in hand: others may have put this one out meanwhile)


GROUND = ("vehicle", "ship", "car", "rover")


def _flies(store, rid: str) -> Optional[bool]:
    """Is this a vehicle that flies? By the kind a person chose, the site file's, or what the names say (a rotor, a fin); None: nothing
    says - it may be a car on a hill, and no word of a flight is said of it."""
    from app.sites import vehicle_drawn
    from svcore.profiles import guess
    run = store.get(rid).run
    kind = vehicle_drawn(store, rid)["kind"]
    if kind in GROUND:
        return False
    if kind != "aircraft" or guess(list(run.signals)) or any(o.get("run") == rid and o.get("kind") for o in getattr(store, "drawn", None) or []):
        return True
    return True if _above_ground(store, rid) > ABOVE else None


ABOVE = 60.0                # m over the ground under it, more than where it began: past what the offline elevation can be wrong by on a road


def _above_ground(store, rid: str) -> float:
    """How far a track rose over the ground below it (the elevation that comes with the app), against where it began."""
    from app import basemap
    from app.reportparts import detect_objects
    for c in detect_objects(store, [rid]):
        p = c.get("picks") or {}
        if c.get("pos") != "lla" or not all(p.get(k) for k in ("lat", "lon", "alt")):
            continue
        t, la = (np.asarray(v, float) for v in store.signal(p["lat"]["id"]))
        on = []
        for k_ in ("lon", "alt"):
            x, y = (np.asarray(v, float) for v in (altitude(store, p[k_]["id"])[:2] if k_ == "alt" else store.signal(p[k_]["id"])))
            on.append(np.interp(t, x[np.isfinite(y)], y[np.isfinite(y)]) if np.isfinite(y).any() else np.full(len(t), np.nan))
        lo, al = on
        ok = np.isfinite(la) & np.isfinite(lo) & np.isfinite(al)
        if ok.sum() < 20:
            continue
        k = np.flatnonzero(ok)[:: max(1, int(ok.sum() // 2000))]
        # where the known heights are kilometres apart a road is over or under them by as much as they differ from one to the next
        over = al[k] - np.asarray(basemap.ground_at(la[k], lo[k], fetch=False), float) - basemap.ground_spread(la[k], lo[k])
        return float(np.nanmax(over) - np.nanmedian(over[:5])) if np.isfinite(over).any() else 0.0
    return 0.0


def _airborne(store, rid: str) -> Optional[Dict]:
    """While its height is well above where it began: airborne, for one that flies; `working` where nothing says what it is.
    A car's height is the road's: it is no rule for it."""
    flies = _flies(store, rid)
    if flies is False:
        return None
    from app.reportparts import detect_objects
    from svcore.story import _crossings
    for c in detect_objects(store, [rid]):
        alt_id = (c.get("picks") or {}).get("alt", {}).get("id")
        if not alt_id or c.get("pos") != "lla":
            continue
        t, alt, _known = altitude(store, alt_id)
        t, alt = np.asarray(t, float), np.asarray(alt, float)
        ok = np.isfinite(alt)
        if ok.sum() < 20:
            continue
        ground = float(np.nanmedian(alt[ok][:max(5, int(ok.sum() * 0.02))]))
        agl = alt - ground
        top = float(np.nanmax(agl))
        if top < 2.0:                          # never left the ground (a ground vehicle, a bench): not this rule
            return None
        cr = _crossings(t, agl, level=min(5.0, 0.3 * top))
        ups = [x for x, k in cr if k == "takeoff"]
        downs = [x for x, k in cr if k == "landing"]
        if not ups:
            return None
        t0 = ups[0]
        t1 = max([d for d in downs if d > t0], default=float(t[-1]))
        return {"t0": float(t0), "t1": float(t1), "how": "airborne" if flies else "working"}
    return None


def _armed(store, rid: str) -> Optional[Dict]:
    lr = store.get(rid)
    for n in lr.run.signals:
        sid = "%s/%s" % (rid, n)
        if not store.is_state(sid):
            continue
        labels = {int(k): str(v).upper() for k, v in (store.labels(sid) or {}).items() if str(k).lstrip("-").isdigit()}
        t, y = store.signal(sid)
        t, y = np.asarray(t, float), np.asarray(y, float)
        if not len(t):
            continue
        arm = [k for k, v in labels.items() if v in ("ARMED", "ARM")]
        off = [k for k, v in labels.items() if v in ("DISARMED", "DISARM", "LAND_COMPLETE")]
        if arm and np.isin(y, arm).any():
            t0 = float(t[np.isin(y, arm)][0])
            after = t[(t > t0) & np.isin(y, off)] if off else np.array([])
            return {"t0": t0, "t1": float(after[0]) if len(after) else float(lr.run.end_time), "how": "armed"}
    return None


def clip(series, w: Optional[Dict]):
    """A (t, y) series cut to the window (unchanged without one)."""
    if not w:
        return series
    t, y = np.asarray(series[0], float), np.asarray(series[1])
    k = (t >= w["t0"]) & (t <= w["t1"])
    return (t[k], y[k]) if k.sum() >= 3 else series
