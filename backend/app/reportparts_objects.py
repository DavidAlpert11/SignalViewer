"""The objects of a recording and their way over the Earth, as the report's parts, the findings' marks and the gaps read them (reportparts.py)."""
from typing import List, Optional, Sequence

import numpy as np

from app.objecttrack import in_metres
from app.reportparts_base import _sig
from svcore import reportparts as rp
from svcore.objects import addable, apply_names, as_lla, find_objects, held_point

FLOWN = {"truth": 0, "navigation": 1, "receiver": 2, "other": 3}


def detect_objects(store, rids: Sequence[str], nowhere: bool = False) -> List[dict]:
    """The addable map objects of these files, best first ("file:name" where two files share a name). `nowhere`: also positions in local
    metres that nothing places on the Earth - for the distances between them (svcore/objects.for_distances), never for a map."""
    cands = []
    read = lambda sid: _sig(store, sid)                                    # noqa: E731
    for rid in rids:
        lr = store.get(rid)
        # N1: the frame by the values; INS-L3: local metres placed by the site file beside the recording
        d = find_objects([(f"{rid}/{n}", n) for n in lr.run.signals], rid, lr.name, read, lr.run.beside or lr.run.file_path)
        d = apply_names(d, rp.NAMES_OF(rid) if rp.NAMES_OF else None, rid, list(lr.run.signals))   # REV-S3
        # N10: a waypoint / target that holds its position is not a track
        cands += [dict(c) for c in d["candidates"] if (addable(c) or nowhere and c.get("pos") in ("ned", "enu") and not c.get("badUnit")) and not held_point(c, read)]
    names = [c["name"] for c in cands]
    for c in cands:
        if len(rids) > 1 and names.count(c["name"]) > 1:
            c["name"] = "%s:%s" % (store.get(c["runId"]).name, c["name"])
    return cands


def flown_object(objs: Sequence[dict]) -> Optional[dict]:
    """The object a report is drawn about where only one is asked - its way, its speed: the truth (simulation / model), else
    the navigation (a receiver's noise made a 25 m/s aircraft fly at 98), else a receiver. What a navigation is COMPARED with is `reference_among`'s."""
    return min(objs, key=lambda c: FLOWN.get(c.get("cls", "other"), 3)) if objs else None


def _track_of(store, rid: str) -> Optional[dict]:
    """the recording's own way over the Earth - one in local metres placed as the map places it (INS-L3)"""
    c = flown_object(detect_objects(store, [rid]))
    got = as_lla(c, lambda sid: _sig(store, sid)) if c else None
    if c is None or got is None:
        return None
    pk, read = got[0]["picks"], got[1]
    t, lat = read(pk["lat"]["id"])
    tl, lon = read(pk["lon"]["id"])
    if len(lon) != len(lat):
        lon = np.interp(t, tl, lon)
    alt = None
    if "alt" in pk:
        ta, a = read(pk["alt"]["id"])
        a = in_metres(store, pk["alt"]["id"], a)[0]
        alt = np.interp(t, ta, a) if len(ta) > 1 else None
    ok = np.flatnonzero(np.isfinite(lat) & np.isfinite(lon) & ~((np.abs(lat) < 1e-9) & (np.abs(lon) < 1e-9)))
    if not len(ok):
        return None
    return {"name": c["name"], "t": t, "lat": lat, "lon": lon, "alt": alt, "lat0": float(lat[ok[0]]), "lon0": float(lon[ok[0]])}


def _track_of_obj(store, c: dict) -> Optional[dict]:
    pk = c["picks"]
    t, lat = _sig(store, pk["lat"]["id"])
    tl, lon = _sig(store, pk["lon"]["id"])
    if len(tl) != len(t):
        lon = np.interp(t, tl, lon)
    alt = None
    if "alt" in pk:
        ta, a = _sig(store, pk["alt"]["id"])
        a = in_metres(store, pk["alt"]["id"], a)[0]
        alt = np.interp(t, ta, a) if len(ta) > 1 else None
    return {"t": t, "lat": lat, "lon": lon, "alt": alt, "latId": pk["lat"]["id"], "lonId": pk["lon"]["id"]}
