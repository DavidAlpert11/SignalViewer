"""What a map says of the largest gap between its tracks (MAP M4): which of them are one vehicle, what each is compared with, and svcore/track_gap.py's
facts of it. The same reference and the same number as app/run_nav.py, where the recording's own are on the map."""
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from app.run_nav import reference_of
from app.scene_geometry import one_vehicle
from svcore import reference as rf, track_gap

MEASURED = ("truth", "receiver", "navigation")


def _read(store, o: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """An object of the map as svcore reads one, with its track; None where it has no place."""
    c = {"name": o["id"], "cls": o.get("cls") if o.get("cls") in MEASURED else "other", "pos": "lla", "picks": {k: {"id": o[k]} for k in ("lat", "lon")}}
    try:
        tr = rf.track(c, store.signal)
    except KeyError:                                     # (its file was closed)
        return None
    if tr is None:
        return None
    if np.abs(tr[1]).max() > 90 or np.abs(tr[2]).max() > 180:        # MAVLink's whole numbers
        tr = [tr[0], tr[1] / 1e7, tr[2] / 1e7]
    return {**o, "c": c, "tr": tr}


def _pair(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    """One vehicle: two sources of one recording, or two that go together (the map's own rule)."""
    both = [{"t": o["tr"][0], "lat": o["tr"][1], "lon": o["tr"][2], "alt": np.zeros(len(o["tr"][0])), "one_of": o["c"]["cls"] in MEASURED, "paper": o.get("paper")} for o in (a, b)]
    return (a["run"] == b["run"] and both[0]["one_of"] and both[1]["one_of"]) or one_vehicle(*both)


def _zero(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    """Are the two heights above one zero that is known: the sea, or the start of one recording?"""
    ra, rb = a.get("altRef") or "msl", b.get("altRef") or "msl"
    return bool(a.get("alt") and b.get("alt")) and ra == rb and (ra == "msl" or (ra == "home" and a["run"] == b["run"]))


def _nearest(refs: List[Dict[str, Any]], o: Dict[str, Any]) -> Dict[str, Any]:
    far = {r["id"]: rf.apart(r["tr"], o["tr"])[1] for r in refs}
    return min(refs, key=lambda r: float(np.median(far[r["id"]])) if len(far[r["id"]]) else np.inf)


def seen(store, objects: List[Dict[str, Any]], reference: Optional[str] = None, compared: Optional[str] = None) -> List[Dict[str, Any]]:
    """`objects`: {id, run, lat, lon, alt, altRef, cls, aim}; `reference`, `compared`: the map's pair. The farthest first:
    [{id, of, d, t, lat, lon, h, lag, scatter, far, shift, shared, upright, height}]; `of`: what it is compared with, None: the other solutions."""
    from app.objecttrack import altitude
    have = [q for q in (_read(store, o) for o in objects if not o.get("aim")) if q]
    by: Dict[str, List[Dict[str, Any]]] = {}
    for q in have:
        by.setdefault(q["run"], []).append(q)
    asked: List[Tuple[Dict[str, Any], str, Dict[str, Any]]] = []         # (what it is compared with, as what, the solution)
    rows: List[Dict[str, Any]] = []
    main = next((q for q in have if q["id"] == reference), None)
    for run, mine in by.items():
        ids = [f"{run}/{n}" for n in store.get(run).run.signals] if run in store.runs else []
        want = reference_of(store, run) if run in store.runs else None
        got = rf.choose([q["c"] for q in mine], store.signal, ids, next((q["id"] for q in mine if q.get("name") == want), None) if want else None)
        ref = next((q for q in mine if q["c"] is got["obj"]), None)
        navs = [q for q in mine if q["c"]["cls"] == "navigation" and q is not ref]
        if ref:
            truths = [q for q in mine if q["c"]["cls"] == "truth"]
            for q in navs or [x for x in mine if x["c"]["cls"] == "receiver" and x is not ref and ref["c"]["cls"] == "truth"]:
                asked.append((_nearest(truths, q) if len(truths) > 1 and not want else ref, got["kind"], q))
            continue
        other = main if main and main["run"] != run and main["c"]["cls"] in MEASURED else next((q for q in have if q["c"]["cls"] == "truth" and q["run"] != run), None)
        for q in list(navs):
            if other and _pair(other, q):
                asked.append((other, "truth" if other["c"]["cls"] == "truth" else "gnss" if other["c"]["cls"] == "receiver" else "chosen", q))
                navs.remove(q)
        g = rf.together([(q["c"], q["tr"]) for q in navs]) if len(navs) > 1 else None
        if g:
            at = next(q for q in navs if q["id"] == (g["odd"] or g["pair"][1]))
            rows.append({"id": at["id"], "of": None if g["odd"] else g["pair"][0], "d": g["max"], "t": g["t"], "lag": 0.0, "scatter": None, "far": [], "shift": None, "shared": None, "upright": False, "height": None})
    two = next((q for q in have if q["id"] == compared), None)
    if main and two and not any({r["id"], q["id"]} == {main["id"], two["id"]} for r, _k, q in asked) and "other" in (main["c"]["cls"], two["c"]["cls"]) and _pair(main, two):
        asked.append((main, "chosen", two))                                # (a person's own two, of no known kind, that go together)
    for ref_id in dict.fromkeys(r["id"] for r, _k, _q in asked):
        of = [(r, k, q) for r, k, q in asked if r["id"] == ref_id]
        r, kind = of[0][0], of[0][1]
        heights = {}
        for q in [r] + [q for _r, _k, q in of if _zero(r, q)]:
            if q.get("alt"):
                t, v, known = altitude(store, q["alt"])
                if known:
                    heights[q["id"]] = (np.asarray(t, dtype=np.float64), np.asarray(v, dtype=np.float64))
        kind = "gnss" if kind == "precise" else kind
        rows += [{**n, "id": n.pop("name"), "of": ref_id} for n in track_gap.gaps({"obj": r["c"], "track": r["tr"], "kind": "truth" if kind == "chosen" else kind, "why": None}, [(q["c"], q["tr"]) for _r, _k, q in of], heights)]
    places = {q["id"]: q for q in have}
    for n in rows:
        q, h = places[n["id"]], n["height"]
        at = h["t"] if h and h["all"] is None else n["t"]            # where the press leads: the gap that is named first
        n.update(lat=float(np.interp(at, q["tr"][0], q["tr"][1])), lon=float(np.interp(at, q["tr"][0], q["tr"][2])))
    return sorted(rows, key=lambda n: -n["d"])
