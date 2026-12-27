"""FD-1: the recording's side of svcore/flightdata.py - an object's signals read, what its recording has itself put first."""
import base64
from typing import Any, Dict, Optional, Tuple

import numpy as np

from app.objecttrack import ObjectTrackRequest, track_of
from svcore import flightdata as fd

MOST = 20000                                      # values sent: a readout at the cursor, not a picture (every value: the signals themselves)

# a recorded value and the one the track gives part by more than this, in the middle of the recording
APART = {"fpa": 2.0, "alpha": 2.0, "beta": 2.0, "mach": 0.03, "nz": 0.2}


def of_object(store: Any, req: Any, kind: str, wind: Tuple[float, float] = (0.0, 0.0)) -> Dict[str, Any]:
    """{"t", "rows": [{"key", "unit", "group", "v", "from"}], "why"} for the object of an ObjectTrackRequest; "from": the recorded signal
    a value was read from, None where it was worked out"""
    full = ObjectTrackRequest.model_validate({**req.model_dump(), "points": 5_000_000, "color": None})
    tr = track_of(store, full)

    def arr(k: str, ty: type = np.float32) -> Optional[np.ndarray]:
        return np.frombuffer(base64.b64decode(tr[k]), dtype=ty).astype(np.float64) if tr.get(k) else None
    t, lat, lon, alt = arr("t", np.float64), arr("lat", np.float64), arr("lon", np.float64), arr("alt")
    assert t is not None and lat is not None and lon is not None
    ang = [arr(k) for k in ("roll", "pitch", "yaw")]
    att = None
    if not tr.get("derived") and all(a is not None for a in ang):         # (an attitude made from the motion says nothing of the air)
        att = tuple(np.radians(a) if tr["units"].get(k) != "rad" else a for k, a in zip(("roll", "pitch", "yaw"), ang) if a is not None)
    r = fd.work_out(t, lat, lon, alt, att, kind, wind)                     # type: ignore[arg-type]
    rid, name = req.lat.split("/", 1)
    # (a position made here has nothing recorded beside it)
    own = fd.recorded([s["name"] for s in store.describe(store.get(rid))["signals"]], name) if rid in store.runs else {}
    ok = np.flatnonzero(np.isfinite(t))
    at = ok if len(ok) <= MOST else ok[np.unique(np.linspace(0, len(ok) - 1, MOST).astype(int))]
    rows = []
    for q in fd.QUANTITIES:
        y, src, how = r["values"].get(q.key), None, None
        if q.key in own:
            ts, ys = (np.asarray(x, dtype=np.float64) for x in store.signal(f"{rid}/{own[q.key]}"))
            good = np.isfinite(ts) & np.isfinite(ys)
            if good.sum() > 1:
                src = own[q.key]
                y, how = fd.in_unit(q, src, np.interp(t, ts[good], ys[good], left=np.nan, right=np.nan), y, tr["units"].get("pitch") == "rad")
        # FD-2: the recorded one stays the value; that the track says something else is said beside it
        gap = np.abs(y - r["values"][q.key]) if src is not None and y is not None and q.key in APART and q.key in r["values"] else np.array([])
        gap = gap[np.isfinite(gap)]
        far = float(np.median(gap)) if len(gap) >= 20 else 0.0
        if y is None or not np.isfinite(y[at]).any():
            continue
        rows.append({"key": q.key, "unit": q.unit, "group": q.group, "from": src, "unitBy": how, "apart": far if far > APART.get(q.key, np.inf) else None,
                     "v": base64.b64encode(y[at].astype(np.float32).tobytes()).decode()})
    return {"t": base64.b64encode(t[at].astype(np.float64).tobytes()).decode(), "rows": rows, "rad": tr["units"].get("pitch") == "rad", "window": r["window"],
            "why": {k: v for k, v in r["why"].items() if k not in {x["key"] for x in rows}}}
