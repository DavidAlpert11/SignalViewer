"""Where on the map a departure (app/departures.py) is: the one source of the marks on the app's map and in the report's scene -
a missed aim at its own place, in red (a target that moves: where the vehicle was when it passed it); anything else where the vehicle was at its moment. A mark carries the number the
departure has in the list."""
from typing import Any, Dict, List, Optional

import numpy as np

from app.objecttrack import in_metres

MISSED, OFF = "#d64545", "#c77700"


def place(q: Dict[str, Any], tr: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """{n, t, lat, lon, alt (None: on the ground), color, what} or None: it has no place. `tr`: the vehicle's track (t, lat, lon, alt)."""
    alt: Any = None
    aim = q["kind"] == "aim" and q.get("lat") is not None
    if aim:
        lat, lon, alt, color = q.get("lat"), q.get("lon"), q.get("alt"), MISSED
    elif q["at"] is None or tr is None or not tr["t"][0] <= q["at"] <= tr["t"][-1]:
        return None
    else:
        lat, lon = (np.interp(q["at"], tr["t"], tr[k]) for k in ("lat", "lon"))
        alt, color = np.interp(q["at"], tr["t"], tr["alt"]) if tr.get("alt") is not None else None, MISSED if q["kind"] == "aim" else OFF
    if lat is None or lon is None or not (np.isfinite(lat) and np.isfinite(lon)):
        return None
    return {"n": q["n"], "aim": aim, "target": str(q.get("id") or "").startswith("target:"), "t": None if q["at"] is None else float(q["at"]), "lat": float(lat), "lon": float(lon), "alt": float(alt) if alt is not None and np.isfinite(alt) else None,
            "color": color, "what": q["what"], "head": str(q.get("head") or "").rstrip(".")}


def first(store, rid: str, items: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The mark of the list's first item - what the short line over the map says; None: it has no place on a map."""
    from app.reportparts import _track_of_obj, detect_objects, flown_object
    if not items:
        return None
    if items[0]["kind"] == "aim" and items[0].get("lat") is not None:
        return place(items[0], None)
    objs = [o for o in detect_objects(store, [rid]) if not o.get("aim")]
    c = flown_object([o for o in objs if o.get("pos") == "lla"])
    if c:
        return place(items[0], _track_of_obj(store, c))
    from svcore.objects import as_lla                    # local metres with a place of their own: where they were put on the map
    made = [q for q in (as_lla(o, store.signal) for o in objs) if q]
    if not made:                                         # nothing places them: on the plain ground, where the app and the report draw them
        made = [q for q in (as_lla({**o, "origin": {"at": [0.0, 0.0, 0.0]}}, store.signal) for o in detect_objects(store, [rid], nowhere=True) if not o.get("aim")) if q]
    c = flown_object([q[0] for q in made])
    read = next((q[1] for q in made if q[0] is c), None)
    if c is None or read is None:
        return None
    (t, la), (_a, lo), (_b, al) = (read(c["picks"][k]["id"]) for k in ("lat", "lon", "alt"))
    return place(items[0], {"t": t, "lat": la, "lon": lo, "alt": in_metres(store, c["picks"]["alt"]["id"], al)[0]})
