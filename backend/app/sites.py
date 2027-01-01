"""The site a recording is judged against: the site file beside it (svcore/site.py) and the 3D models a person placed on the
map and marked *A structure to keep away from* (frontend siteModels.ts tells them) - one site, judged by one code."""
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from svcore import site as st_
from svcore.objects import NAMES


def set_models(store, models: List[Dict[str, Any]]) -> int:
    """The placed models that count from now on, instead of those before; SiteError says what is wrong with one."""
    store.site_models = st_.clean({"models": models})["models"] if models else []
    return len(store.site_models)


def site_of(store, rid: str) -> Tuple[Optional[Dict[str, Any]], Optional[str], Optional[str]]:
    """(the site, its file, what is wrong with the file) - the site's `placed`: how many of its models were placed by hand."""
    run = store.get(rid).run
    path = st_.find_site_file(run.beside or run.file_path)
    site, error = None, None
    if path:
        try:
            site = st_.load(path)
        except (OSError, st_.SiteError) as e:
            error = f"{os.path.basename(path)}: {e}"
    placed = list(getattr(store, "site_models", None) or [])
    if placed:
        site = st_.with_models(site, placed)
    return site, path, error


def has_site(store, rid: str) -> bool:
    run = store.get(rid).run
    return bool(getattr(store, "site_models", None)) or bool(st_.find_site_file(run.beside or run.file_path))


_TARGET = re.compile(r"(^|[^a-z])(target|tgt)([^a-z]|$)|מטרה", re.I)


def is_target(name: str) -> bool:
    """An object named a target (target, tgt, Target.ned, מטרה): what the vehicle flies at, not one of its kind (frontend movingParts.isTarget)."""
    return bool(_TARGET.search(re.sub(r"([a-z])([A-Z])", r"\1 \2", name or "")))


def named_kind(name: str) -> Optional[str]:
    """What an object's own name says it is (car1, Boat.ned): "target", "vehicle", "ship" or None (frontend movingParts.namedKind, one table)."""
    if is_target(name):
        return "target"
    words = re.findall(r"[a-z]+|[א-ת]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", name or "").lower())
    words += [w[1:] for w in words if w.startswith("ה")]
    return next((k for k in ("vehicle", "ship") if set(words) & set(NAMES["kind_words"][k])), None)


def vehicle_drawn(store, rid: str, lat: str = "", name: str = "") -> Dict[str, Any]:
    """The recording's own vehicle as every scene draws it, the app's map and a report's: the kind or the 3D file a person chose
    for it on a map (store.drawn; the object at `lat`, else the recording's first), else the site file's word and size (INS-L), else
    what the names suggest."""
    from svcore.moving import vehicle_of
    run = store.get(rid).run
    v = st_.vehicle_beside(run.beside or run.file_path)
    mine = [o for o in getattr(store, "drawn", None) or [] if o["run"] == rid]
    own: Dict[str, Any] = next((o for o in mine if o.get("lat") == lat), {})
    said = None if own else named_kind(name)
    if said:
        return {"kind": said, "reach": None, "run": rid}
    own = own or (mine[0] if mine else {})
    return {"kind": own.get("kind") or v.get("kind") or vehicle_of(list(run.signals)), "reach": v.get("reach"), "run": rid,
            **({"model": own["model"]} if own.get("model") else {})}


def heights_of_local(store, rid: str, obj: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The same for a position in local metres that has a place: `corner` - the origin's altitude, in every altitude made from it. Where
    those do not fit the ground its heights are drawn as they are written, above the ground at its corner ("home")."""
    from app.heightprofile import heights_read
    from svcore.objects import as_lla
    try:
        got = as_lla(obj, store.signal)
        if not got or not got[0].get("local") or not (obj.get("origin") or {}).get("at"):
            return None
        (t, la), (_t, lo), (_u, al) = (got[1](got[0]["picks"][k]["id"]) for k in ("lat", "lon", "alt"))
        at = obj["origin"]["at"]
        return {**heights_read(t, la, lo, al, vehicle_drawn(store, rid, got[0]["local"][0])["kind"]), "corner": float(at[2]) if len(at) > 2 else 0.0}
    except Exception:                                    # no ground here: as they are written
        return None


def heights_drawn(store, rid: str, picks: Dict[str, Any]) -> Dict[str, Any]:
    """What this object's heights are read as above (app/heightprofile.heights_read), as every scene of the recording draws them:
    a person's choice on the map first."""
    from app.heightprofile import heights_read
    from app.objecttrack import altitude
    if not all(picks.get(k) for k in ("lat", "lon", "alt")):
        return {"ref": "msl", "under": 0.0, "base": 0.0}
    read = lambda k: store.signal(picks[k]["id"])                                           # noqa: E731
    try:
        (t, la), lo, al = read("lat"), read("lon"), altitude(store, picks["alt"]["id"])[:2]
        import numpy as np
        ok = np.isfinite(np.asarray(la, dtype=np.float64))
        on = lambda q: np.interp(np.asarray(t)[ok], np.asarray(q[0])[np.isfinite(q[1])], np.asarray(q[1])[np.isfinite(q[1])])      # noqa: E731
        got = heights_read(np.asarray(t)[ok], np.asarray(la)[ok], on(lo), on(al), vehicle_drawn(store, rid, picks["lat"]["id"])["kind"])
    except Exception:                                    # no ground here, a signal that cannot be read: as they are written
        return {"ref": "msl", "under": 0.0, "base": 0.0}
    own = next((o.get("altRef") for o in getattr(store, "drawn", None) or [] if o.get("run") == rid and o.get("lat") == picks["lat"]["id"]), None)
    return {**got, "ref": own, "chosen": True} if own in ("home", "agl") and own != got["ref"] else got


def heights_each(store, rid: str, objs: List[Dict[str, Any]], run_ref: str) -> Dict[str, str]:
    """What each object of a recording (by its latitude) has its heights above, where the recording's are read as `run_ref`: a receiver writes them above
    the sea beside a truth counted from its start. One whose heights say nothing either way - a waypoint - goes with the recording."""
    import numpy as np
    from app.basemap import ground_at
    from app.heightprofile import under_as_home
    from app.objecttrack import altitude
    out: Dict[str, str] = {}
    for o in objs:
        pk = o.get("picks") or {}
        if o.get("pos") != "lla" or o.get("local") or not all(pk.get(k) for k in ("lat", "lon", "alt")):
            continue
        ref, lat = run_ref, pk["lat"]["id"]
        if run_ref in ("home", "msl"):
            own = heights_drawn(store, rid, pk)["ref"]
            if own == "home":
                ref = own
            elif run_ref == "home":
                try:
                    (t, la), (tl, lo), (ta, al, _k) = store.signal(lat), store.signal(pk["lon"]["id"]), altitude(store, pk["alt"]["id"])
                    k = np.unique(np.linspace(0, len(t) - 1, 200).astype(int)) if len(t) else np.zeros(0, int)
                    lo_, al_ = np.interp(t[k], tl, lo), np.interp(t[k], np.asarray(ta)[np.isfinite(al)], np.asarray(al)[np.isfinite(al)])
                    if under_as_home(al_, np.asarray(ground_at(np.asarray(la)[k], lo_, fetch=False), dtype=np.float64)):
                        ref = "msl"
                except (KeyError, ValueError, IndexError):
                    pass
        out[lat] = ref
    return out


def solids_of(store, rid: str) -> List[Dict[str, Any]]:
    """What stands where a recording was made, as places to draw: the site file's structure and the placed ones."""
    run = store.get(rid).run
    placed = list(getattr(store, "site_models", None) or [])
    return st_.solids_beside(run.beside or run.file_path) + (st_.places(st_.with_models(None, placed), "placed") if placed else [])
