"""PT-1: the recording's side of svcore/outcomes.py - the signals read, the ground under the track, the log's messages and the limits
the recording is judged by (the ones Checks uses). The map asks for it (/api/outcomes) and the report calls it."""
import base64
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from app import thresholds
from app.objecttrack import ObjectTrackRequest, altitude, track_of
from svcore import chain, outcomes


def _array(s: Optional[str], kind: type) -> Optional[np.ndarray]:
    return np.frombuffer(base64.b64decode(s), dtype=kind).astype(np.float64) if s else None


def _place(store: Any, sid: str) -> Tuple[np.ndarray, np.ndarray]:
    t, v = (np.asarray(x, dtype=np.float64) for x in store.signal(sid))
    big = np.isfinite(v).any() and float(np.nanmax(np.abs(v))) > 180          # 1e7 degrees (MAVLink integers)
    return t, v / 1e7 if big else v


def recording_of(store: Any, sid: str) -> Optional[str]:
    """the open recording a signal comes from: a made one (a position turned from metres, say) from that of its first source"""
    for _ in range(50):
        rid, name = sid.split("/", 1)
        if rid != "derived":
            return rid if rid in store.runs else None
        made = store.derived.get(name)
        if made is None or not made.sources:
            return None
        sid = made.sources[0]
    return None


def of_track(store: Any, lat: str, lon: str, alt: Optional[str], aims: Sequence[Mapping[str, Any]],
             opts: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """{"points": [...], "end": {...} | None} of the object at `lat` / `lon` / `alt`; aims: its {"id", "role", "lat", "lon", "alt"}"""
    rid = recording_of(store, lat)
    if rid is None:
        raise KeyError(lat)
    tr = track_of(store, ObjectTrackRequest(lat=lat, lon=lon, alt=alt))
    t, la, lo = (_array(tr[k], np.float64) for k in ("t", "lat", "lon"))
    al, ground = _array(tr.get("alt"), np.float32), _array(tr.get("ground"), np.float32)
    assert t is not None and la is not None and lo is not None
    lr = store.get(rid)
    log, off = getattr(lr.run, "_flightlog", None), float(lr.run.time_offset or 0.0)
    events: List[Dict[str, Any]] = [{"t": float(e["t"]) + off, "text": e.get("text")} for e in (log.events if log is not None else [])]
    values = chain.options(thresholds.for_run(store, rid, opts)["values"])
    given = []
    for a in aims:
        try:
            given.append({"id": a["id"], "role": a["role"], "lat": _place(store, a["lat"]), "lon": _place(store, a["lon"]),
                          "alt": altitude(store, a["alt"])[:2] if a.get("alt") else None})
        except KeyError:
            continue                                                         # its signal is no longer open: the others stay
    ok = np.isfinite(la) & np.isfinite(lo)
    line = [(t[ok], la[ok]), (t[ok], lo[ok])] + ([(t[ok], al[ok])] if al is not None and np.isfinite(al[ok]).all() else [])
    # a fall that was worked out ("to the ground") ends on the ground by its making: nothing hit anything
    made = store.derived.get(lat.split("/", 1)[1]) if lat.startswith("derived/") else None
    end = None if made is not None and made.op == "ballistic" else outcomes.the_end(t, la, lo, al, ground, events)
    return {"points": outcomes.points(line, given, values), "end": end}
