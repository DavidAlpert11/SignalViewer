"""
L12: map objects over REST (local, 127.0.0.1 only, like every route) - the same rules and numbers as the app's
dialogs, the Python API (signalviewer) and the command line: svcore/objects.py (detection, from the shared
table), svcore/objcompare.py (the comparison), svcore/similar.py (similar signals). /api/docs is the reference;
docs/api.md walks the whole process with curl.
"""
from typing import Dict, List, Optional

import numpy as np
from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.common import fail, heavy
from app.store import store
from svcore.decimate import path_thin

router = APIRouter()


class DetectRequest(BaseModel):
    runs: Optional[List[str]] = Field(None, description="Open files (run ids) to look in; absent: every open file except the derived one.")
    all: bool = Field(False, description="Also the objects *Add all* would not add (a local position with no origin, one in cm...).")


def _runs(ids: Optional[List[str]]) -> List[str]:
    if ids:
        for r in ids:
            if r not in store.runs:
                fail(404, f"No open file with id {r!r}.")
        return list(ids)
    return [r for r in store.runs if r != "derived"]


def _read(sid):
    t, y = store.signal(sid)
    return np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64)


def _detect(rid: str) -> Dict:
    from app.names import names_of
    from svcore.objects import apply_names, find_objects
    lr = store.get(rid)
    d = find_objects([(f"{rid}/{n}", n) for n in lr.run.signals], rid, lr.name, _read, lr.run.beside or lr.run.file_path)
    return apply_names(d, names_of(store, rid), rid, list(lr.run.signals))   # REV-S3: the names file's roles and objects


@router.post("/api/objects/detect")
def objects_detect(req: DetectRequest):
    """The map objects found in each file, best first - name, class, frame, origin, the signals of each role and
    why (rule, word, sub-group / paired group), as the app's suggestion bar and *Why?*."""
    from svcore.objects import addable
    out = []
    for rid in _runs(req.runs):
        d = _detect(rid)
        out.append({"run": rid, "name": store.get(rid).name,
                    "objects": [{**c, "addable": addable(c)} for c in d["candidates"] if req.all or addable(c)],
                    "incomplete": d["incomplete"], "nearMisses": d["nearMisses"]})
    return {"files": out}


class CompareRequest(BaseModel):
    runs: Optional[List[str]] = Field(None, description="The files the objects are in (several: an object named \"file:name\" where two files share a name); absent: every open file.")
    reference: str = Field(..., description="The reference object's name (as /api/objects/detect gives it), e.g. \"POS\".")
    objects: Optional[List[str]] = Field(None, description="The objects compared with it; absent: every other object.")
    what: List[str] = Field(["position", "velocity", "attitude"], description="Any of position, velocity, attitude.")
    frame: str = Field("ned", description="ned, enu, ecef, lla (north / east / up) or track (along / cross / up).")
    points: int = Field(2000, ge=0, le=200000, description="Values and errors decimated to about this many points each for display (0: none returned); the statistics are always on the full data.")
    csv: Optional[str] = Field(None, description="Also write the errors (full resolution, one time base) to this .csv file.")


def _objects(rids: List[str]):
    """One signal reader and the objects of several files - the Python API's naming (signalviewer._objects_of)."""
    cands = [(rid, c) for rid in rids for c in _detect(rid)["candidates"]]
    names = [c["name"] for _, c in cands]
    out = []
    for rid, c in cands:
        c = dict(c)
        if len(rids) > 1 and names.count(c["name"]) > 1:
            c["name"] = f"{store.get(rid).name}:{c['name']}"
        out.append(c)

    return _read, out


def _thin(t, y, n):
    if n <= 0:
        return None
    if len(t) > n:                     # every excursion kept (CLAUDE.md: no point left out of a picture)
        idx = path_thin([y], n)
        t, y = t[idx], y[idx]
    f = lambda a: [None if not np.isfinite(v) else float(v) for v in a]
    return {"t": f(t), "y": f(y)}


class FramesRequest(BaseModel):
    objects: List[List[str]] = Field(..., description="Each: the x, y, z signal ids of a position whose names give no frame.")
    site: Optional[List[bool]] = Field(None, description="Per object: its origin is the site file's beside its recording.")


@router.post("/api/objects/frames")
def objects_frames(req: FramesRequest):
    """N1: the frame of each x / y / z position by its values - ecef (about the Earth's radius from its centre),
    enu (z mostly above 0) or ned; null when its values cannot be read. One placed by the site file beside its recording
    (`site`): the frame that file writes, or its own (east / north / up). `by`: values or site - what said it."""
    from svcore.objects import local_frame
    from svcore.site import origin_beside
    frames: List[Optional[str]] = []
    by: List[str] = []
    for k, xyz in enumerate(req.objects):
        f, why = None, "values"
        try:
            run = store.get(xyz[0].split("/", 1)[0]).run
            site = origin_beside(run.beside or run.file_path) if req.site and k < len(req.site) and req.site[k] else None
            f, why = local_frame([_read(s)[1] for s in xyz], site) if len(xyz) == 3 else (None, "values")
        except Exception:
            pass
        frames.append(f)
        by.append(why)
    return {"frames": frames, "by": by}


class HeldRequest(BaseModel):
    objects: List[List[str]] = Field(..., description="Each: the latitude and longitude signal ids of a position.")


@router.post("/api/objects/held")
def objects_held(req: HeldRequest):
    """N10: how often each position changes - a point aimed at (a waypoint, a target) holds between steps, a track moves
    at nearly every sample: n (samples), changes (samples where it moved); null where it cannot be read."""
    out: List[Optional[Dict[str, int]]] = []
    for ids in req.objects:
        try:
            _, la = _read(ids[0])
            _, lo = _read(ids[1])
            n = min(len(la), len(lo))
            la, lo = la[:n], lo[:n]
            ok = np.isfinite(la) & np.isfinite(lo)
            la, lo = la[ok], lo[ok]
            ch = (np.diff(la) != 0) | (np.diff(lo) != 0)
            out.append({"n": int(len(la)), "changes": int(ch.sum())})
        except Exception:
            out.append(None)
    return {"objects": out}


class DragRequest(BaseModel):
    sources: List[str] = Field(..., description="Latitude, longitude, altitude signal ids (and the velocity north, east, down).")


@router.post("/api/objects/drag")
def objects_drag(req: DragRequest):
    """The drag a track itself shows (svcore/ballistic.estimate_bc): the ballistic coefficient its loss of energy fits,
    or found = false for a vehicle that keeps its energy (under thrust) - for *Where it would land if it fell now*."""
    from svcore import ballistic as bl
    if len(req.sources) not in (3, 6):
        fail(400, "Give latitude, longitude and altitude (and the velocity north, east, down).")
    try:
        sig = [_read(i) for i in req.sources]
    except Exception as e:
        fail(404, f"A signal of the track cannot be read ({e}). Open its file again.")
    S = bl.states(sig)
    alt = S["alt"][np.isfinite(S["alt"])]
    r = bl.estimate_bc(S, float(alt[0]) if len(alt) else 0.0)
    return {"found": bool(r["found"]), "bc": float(r["bc"]), "r2": float(r["r2"]), "n": int(r["n"])}


@router.post("/api/objects/compare")
def objects_compare(req: CompareRequest):
    """*Compare objects…* (L8): each object against the reference - values and errors (decimated for display), the
    errors' statistics on the full data (rms, mean, max_abs, p95_abs, t_max_abs, samples), what was left out and why."""
    from svcore.objcompare import compare
    sig, objs = _objects(_runs(req.runs))
    try:
        res = compare(sig, objs, req.reference, req.objects, req.what, req.frame)
    except KeyError as e:
        fail(404, str(e.args[0] if e.args else e))
    except ValueError as e:
        fail(400, str(e))
    if req.csv:
        from app.routes.export import _check_target
        from signalviewer import Comparison
        path = _check_target(req.csv, ".csv")
        Comparison(res).to_csv(path)
    pack = lambda d: {q: {o: {c: _thin(t, y, req.points) for c, (t, y) in comps.items()} for o, comps in objs_.items()} for q, objs_ in d.items()}
    return {"reference": res["reference"], "frame": res["frame"], "stats": res["stats"], "reasons": res["reasons"],
            "left_out": res["left_out"], **({"values": pack(res["values"]), "errors": pack(res["errors"])} if req.points else {}),
            **({"csv": req.csv} if req.csv else {})}


class SimilarRequest(BaseModel):
    run: str = Field(..., description="The open file (run id).")
    loose: bool = Field(False, description="Also a segment 1-2 letters apart, or the same last name under different parents.")


@router.post("/api/objects/similar")
def objects_similar(req: SimilarRequest):
    """*Compare with similar…* (L9): the families of signals of one file whose names differ in one segment."""
    from svcore.similar import families
    if req.run not in store.runs:
        fail(404, f"No open file with id {req.run!r}.")
    run = store.get(req.run).run
    return {"families": families([(f"{req.run}/{n}", n) for n in run.signals], req.loose)}


@router.get("/api/runs/{run_id}/quaternions")
async def run_quaternions(run_id: str):
    """The recording's sets of four signals that are a quaternion, how they are written and which way they turn, with what in the
    recording shows it (svcore/quats.py) - the page asks about them once"""
    from svcore import quats
    if run_id not in store.runs:
        fail(404, "This file is not open any more.")
    return {"quaternions": await heavy(quats.of_run, store, run_id)}
