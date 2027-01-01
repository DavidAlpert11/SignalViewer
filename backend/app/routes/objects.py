"""
L12: map objects over REST (local, 127.0.0.1 only, like every route) - the same rules and numbers as the app's
dialogs, the Python API (signalviewer) and the command line: svcore/objects.py (detection, from the shared
table), svcore/objcompare.py (the comparison), svcore/similar.py (similar signals). /api/docs is the reference;
docs/api.md walks the whole process with curl.

Each answer is a declared type (ARCH-2): the page's types are made from them (python tools/make_api_types.py). A field with a
default is absent from an answer that does not have it (response_model_exclude_unset): the default itself is never sent.
"""
from typing import Dict, List, Literal, Optional, Tuple

import numpy as np
from fastapi import APIRouter
from pydantic import BaseModel, Field

from app import fall_ground  # noqa: F401 (a fall ends on the terrain from here on)
from app.common import ABSENT, fail, heavy
from app.store import store
from svcore.decimate import path_thin

router = APIRouter()


class DetectRequest(BaseModel):
    runs: Optional[List[str]] = Field(None, description="Open files (run ids) to look in; absent: every open file except the derived one.")
    all: bool = Field(False, description="Also the objects *Add all* would not add (a local position with no origin, one in cm...).")


class NamedUnit(BaseModel):
    unit: str
    from_: str = Field(alias="from", description="suffix or brackets: where the name says it")


class RoleSignal(BaseModel):
    """The signal chosen for a role of an object, and why."""
    role: str
    id: str
    name: str
    rule: str = Field(description="prefix, subgroup, known (a flight-log group paired with this one) or names (the recording's names file)")
    word: str
    exact: bool = Field(description="the role's own word, not another one for it")
    via: str = Field("", description="the sub-group or the paired group")
    unit: NamedUnit = Field(ABSENT)


class AlmostRole(BaseModel):
    """A name that almost gave a role, and why it did not."""
    id: str
    name: str
    role: str
    why: str = Field(description="spelling, suffix, glued or noframe")
    detail: str


class ClassReason(BaseModel):
    word: str = ""
    known: str = ""
    names: bool = False


class ObjectOrigin(BaseModel):
    """Where local metres start on the Earth: three signals (`ids`), or the place the site file says (`at`)."""
    ids: List[str] = []
    at: List[float] = []
    via: str
    rule: str = Field(description="own, known, sibling or site")
    above: bool = Field(False, description="the site stands above its origin")
    frame: str = ""
    moves: bool = Field(False, description="the log may reset it")


class FilterLane(BaseModel):
    ekf: str
    n: int


class FoundObject(BaseModel):
    key: str
    runId: str
    prefix: str
    name: str
    cls: str = Field(description="truth, navigation, receiver or other")
    clsWhy: ClassReason
    pos: Literal["lla", "ned", "enu", "ecef"]
    picks: Dict[str, RoleSignal] = Field(description="the signal of each role")
    attitude: Literal["angles", "quaternion", "none"]
    full: bool = Field(description="a position with its altitude, and an attitude")
    missing: List[str]
    nearMisses: List[AlmostRole]
    frameGuess: bool = Field(False, description="the names do not say the frame")
    aim: str = Field("", description="a point aimed at: target, impact, waypoint or command")
    badUnit: str = Field("", description="a position in metres written in another unit")
    lane: FilterLane = Field(ABSENT)
    origin: ObjectOrigin = Field(ABSENT)
    frameBy: str = Field("", description="what then said the frame: values or site")
    by: str = Field("", description="names: the recording's names file says this object")
    addable: bool = Field(description="*Add all* would add it")


class PartOfObject(BaseModel):
    """A prefix with some position, not enough for an object."""
    runId: str
    prefix: str
    has: List[str]
    missing: List[str]


class FileObjects(BaseModel):
    run: str
    name: str
    objects: List[FoundObject]
    incomplete: List[PartOfObject]
    nearMisses: List[AlmostRole]


class DetectAnswer(BaseModel):
    files: List[FileObjects]


def _runs(ids: Optional[List[str]]) -> List[str]:
    if ids:
        for r in ids:
            if r not in store.runs:
                fail(404, f"No open file with id {r!r}.")
        return list(ids)
    return [r for r in store.runs if r != "derived"]


def _floats(t, y) -> Tuple[np.ndarray, np.ndarray]:
    return np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64)


def _read(sid):
    return _floats(*store.signal(sid))


def _detect(rid: str) -> Dict:
    from app.names import names_of
    from svcore.objects import apply_names, find_objects
    lr = store.get(rid)
    d = find_objects([(f"{rid}/{n}", n) for n in lr.run.signals], rid, lr.name, _read, lr.run.beside or lr.run.file_path)
    return apply_names(d, names_of(store, rid), rid, list(lr.run.signals))   # REV-S3: the names file's roles and objects


@router.post("/api/objects/detect", response_model=DetectAnswer, response_model_exclude_unset=True)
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


class FramesAnswer(BaseModel):
    frames: List[Optional[Literal["ecef", "enu", "ned"]]] = Field(description="null: its values cannot be read")
    by: List[Literal["values", "site"]] = Field(description="what said it")


@router.post("/api/objects/frames", response_model=FramesAnswer)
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


class HeldCount(BaseModel):
    n: int
    changes: int


class HeldAnswer(BaseModel):
    objects: List[Optional[HeldCount]]


@router.post("/api/objects/held", response_model=HeldAnswer)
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


class DragAnswer(BaseModel):
    found: bool
    bc: float = Field(description="kg / m2")
    r2: float
    n: int = Field(description="the samples it was fitted on")


@router.post("/api/objects/drag", response_model=DragAnswer)
def objects_drag(req: DragRequest):
    """The drag a track itself shows (svcore/ballistic.estimate_bc): the ballistic coefficient its loss of energy fits,
    or found = false for a vehicle that keeps its energy (under thrust). For scripts: the app's own screens estimate it by themselves (/api/objects/estimate)."""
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


class EstimateRequest(BaseModel):
    """An object as the map holds it."""
    lat: str
    lon: str
    alt: str
    velocity: Optional[List[str]] = Field(None, description="The recorded velocity north, east, down, for *nothing carries it from now*.")
    yaw: Optional[str] = Field(None, description="The heading (or the quaternion): only the wind needs it.")
    qw: Optional[str] = None
    qx: Optional[str] = None
    qy: Optional[str] = None
    qz: Optional[str] = None
    angleUnit: Optional[Literal["deg", "rad"]] = None
    kind: str = Field("", description="As set on the map. drone: no glide is offered; vehicle, ship: no answer. Any other changes nothing.")
    points: int = Field(800, ge=10, le=20000, description="About so many moments, evenly in time; beside them the last two minutes each second and each change of state.")


class EstimateGround(BaseModel):
    """What the ground is taken to be."""
    by: Literal["terrain", "first"] = Field(description="first: the altitude the track started from - no heights here, or its altitudes cannot be put against them")
    step: Optional[float] = Field(description="how far apart (m) the terrain's heights are")
    coarse: bool = Field(description="too far apart to show a hill")


class EstimateGlide(BaseModel):
    """Metres flown for each metre of height lost, and its band."""
    low: List[Optional[float]]
    mid: List[Optional[float]]
    high: List[Optional[float]]


class EstimateWind(BaseModel):
    """Where the air goes, m/s; null until the vehicle has turned enough to show it."""
    north: List[Optional[float]]
    east: List[Optional[float]]
    sd: List[Optional[float]] = Field(description="one standard deviation, in its worse direction")


class EstimatePlace(BaseModel):
    lat: List[Optional[float]]
    lon: List[Optional[float]]
    alt: List[Optional[float]] = Field(description="the ground there, in the track's own altitudes")


class EstimateBand(BaseModel):
    """The point's band, seen from the vehicle: between two distances, to both sides of a bearing."""
    near: List[Optional[int]] = Field(description="m")
    far: List[Optional[int]] = Field(description="m")
    bearing: List[Optional[int]] = Field(description="degrees from north")
    half: List[Optional[int]] = Field(description="degrees to each side; 180: all round")


class EstimateLanding(BaseModel):
    """Where the recording really came to the ground, and how the estimate did against it."""
    kind: Literal["landed", "impact"]
    t: float
    lat: float
    lon: float
    off: List[Optional[int]] = Field(description="m: from each moment's point to it")
    inBand: Optional[float] = Field(description="the share of the moments with a point whose band held it")
    inArea: Optional[float] = Field(description="the share of the moments with an area that held it")


class EstimateAnswer(BaseModel):
    """One value for each moment `t`, null where there is none."""
    t: List[float]
    state: List[Literal["ground", "falls", "sinks", "holds", "hovered", "unknown"]] = Field(
        description="falls: nothing carries it; sinks: carried, coming down steadily; holds: carried, not coming down; hovered: it stood in the air before - no wing")
    how: List[Literal["none", "now", "own", "typical", "drag", "noDrag", "pushed"]] = Field(
        description="what the point rests on: its sinking now, its own earlier one, a typical glide; for a fall the drag it shows, none seen yet, or a motor still on")
    agl: List[Optional[float]] = Field(description="m over the ground")
    load: List[Optional[float]] = Field(description="what carries it across its path, over its weight")
    glide: EstimateGlide
    wind: EstimateWind
    point: EstimatePlace = Field(description="it goes on as now, without a motor's help where it is not coming down")
    band: EstimateBand
    area: List[Optional[List[int]]] = Field(description="how far (m) it can glide, every 15 degrees from north; no thrust, and no height lost in the turn")
    cross: EstimatePlace = Field(description="nothing carries it from now")
    ground: EstimateGround
    landing: Optional[EstimateLanding]


def _estimate(req: EstimateRequest) -> Dict:
    from app.objecttrack import ObjectTrackRequest, altitude, track_of
    from app.outcomes import _array, of_track
    from svcore import ballistic as bl, motion_estimate as me
    tr = track_of(store, ObjectTrackRequest(lat=req.lat, lon=req.lon, yaw=req.yaw, qw=req.qw, qx=req.qx, qy=req.qy, qz=req.qz, points=10_000_000))
    t, la, lo = (_array(tr[k], np.float64) for k in ("t", "lat", "lon"))
    assert t is not None and la is not None and lo is not None
    try:
        sig = [(t, la), (t, lo), _floats(*altitude(store, req.alt)[:2]), *[_read(v) for v in req.velocity or []]]
    except KeyError:
        fail(404, "A signal of this object is no longer open.")
    if len(sig) not in (3, 6):
        fail(400, "Give the velocity as three signals: north, east, down.")
    yaw = _array(tr.get("yaw"), np.float32)
    turn = None if yaw is None else (t, np.radians(yaw) if (req.angleUnit or tr["units"]["yaw"]) == "deg" else yaw)
    floor = bl.floor_of(sig)
    end = None
    try:
        end = of_track(store, req.lat, req.lon, req.alt, [])["end"]
    except KeyError:
        pass                                     # (its recording was closed: no landing is looked for)
    land = (end["t"], end["lat"], end["lon"]) if end and end["kind"] in ("landed", "impact") else None
    try:
        r = me.estimate(sig, turn, floor, req.points, land, wingless=req.kind == "drone")
    except bl.BallisticError as e:
        fail(400, str(e))
    n = 0 if req.kind in ("vehicle", "ship") else len(r["t"])

    def nums(a: np.ndarray, k: int) -> List[Optional[float]]:
        return [None if not np.isfinite(v) else round(float(v), k) for v in a[:n]]

    def whole(a: np.ndarray) -> List[Optional[int]]:
        return [None if not np.isfinite(v) else int(round(float(v))) for v in a[:n]]
    if not n:
        r = {k: np.zeros((0, 4)) for k in ("ratio", "wind", "point", "band", "cross", "reach")} | {k: np.zeros(0) for k in ("t", "state", "how", "agl", "load", "windSd", "off")}
    place = lambda a: {"lat": nums(a[:, 0], 6), "lon": nums(a[:, 1], 6), "alt": nums(a[:, 2], 1)}      # noqa: E731
    share = lambda a: float(np.nanmean(a)) if np.isfinite(a).any() else None                         # noqa: E731
    p, b = r["point"], r["band"]
    return {"t": [round(float(v), 3) for v in r["t"]], "state": [me.STATES[int(v)] for v in r["state"]], "how": [me.HOW[int(v)] for v in r["how"]],
            "agl": nums(r["agl"], 1), "load": nums(r["load"], 2), "glide": {k: nums(r["ratio"][:, i], 1) for i, k in enumerate(("low", "mid", "high"))},
            "wind": {"north": nums(r["wind"][:, 0], 1), "east": nums(r["wind"][:, 1], 1), "sd": nums(r["windSd"], 1)},
            "point": place(p), "band": {k: whole(b[:, i]) for i, k in enumerate(("near", "far", "bearing", "half"))},
            "area": [[int(v) for v in np.round(q)] if np.isfinite(q).all() else None for q in r["reach"][:n]], "cross": place(r["cross"]),
            "ground": {"by": floor.by, "step": floor.step, "coarse": floor.coarse},
            "landing": {"kind": end["kind"], "t": land[0], "lat": land[1], "lon": land[2], "off": whole(r["off"]), "inBand": share(r["inBand"]),
                        "inArea": share(r["inReach"])} if n and end and land and "off" in r else None}


@router.post("/api/objects/estimate", response_model=EstimateAnswer)
async def objects_estimate(req: EstimateRequest):
    """Where an object would come down, at each moment, from its motion up to that moment alone (svcore/motion_estimate.py): it goes on as
    now (`point`, its `band`), what it can reach without a motor (`area`), nothing carries it (`cross`). The same for every object; no thrust
    is assumed. A recording that came to the ground also has the distance from each point to the real place."""
    return await heavy(_estimate, req)


class TimedValues(BaseModel):
    t: List[Optional[float]]
    y: List[Optional[float]]


class ErrorStats(BaseModel):
    """One error of one object against the reference, on the full data."""
    object: str
    qty: str
    comp: str
    rms: Optional[float]
    mean: Optional[float]
    max_abs: Optional[float]
    p95_abs: Optional[float]
    t_max_abs: Optional[float]
    samples: Optional[int]


class LeftOut(BaseModel):
    object: str
    why: str
    code: str


class CompareAnswer(BaseModel):
    reference: str
    frame: str
    stats: List[ErrorStats]
    reasons: Dict[str, str] = Field(description="by quantity: why the reference cannot be compared in it")
    left_out: Dict[str, List[LeftOut]] = Field(description="by quantity")
    values: Dict[str, Dict[str, Dict[str, TimedValues]]] = Field({}, description="by quantity, object and component; absent for points = 0")
    errors: Dict[str, Dict[str, Dict[str, TimedValues]]] = Field({}, description="by quantity, object and component; absent for points = 0")
    csv: str = Field("", description="the file written, when one was asked for")


@router.post("/api/objects/compare", response_model=CompareAnswer, response_model_exclude_unset=True)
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


class FamilyMember(BaseModel):
    id: str
    name: str
    seg: str = Field(description="the segment that differs")
    unit: str
    cls: Optional[str]


class SignalFamily(BaseModel):
    key: str
    leaf: str = Field(description="what is compared, with * for the segment that differs")
    how: Literal["instance", "number", "class", "edit", "leaf"]
    members: List[FamilyMember]
    unitsDiffer: bool


class SimilarAnswer(BaseModel):
    families: List[SignalFamily]


@router.post("/api/objects/similar", response_model=SimilarAnswer)
def objects_similar(req: SimilarRequest):
    """*Compare with similar…* (L9): the families of signals of one file whose names differ in one segment."""
    from svcore.similar import families
    if req.run not in store.runs:
        fail(404, f"No open file with id {req.run!r}.")
    run = store.get(req.run).run
    return {"families": families([(f"{req.run}/{n}", n) for n in run.signals], req.loose)}


class QuatFound(BaseModel):
    """Four signals of a recording that are a quaternion (svcore/quats.py)."""
    names: List[str] = Field(description="as written")
    stem: str
    scalarBy: Optional[Literal["names", "data"]]
    qlast: Optional[bool] = Field(description="the scalar is the last of the four")
    rev: Optional[bool] = Field(description="given reference -> body; null: nothing in the recording shows it")
    by: Optional[Literal["gyro", "velocity"]] = Field(description="what showed it")
    fit: float = 0
    forward: List[float] = Field([], description="the velocity in body axes in this sense")
    other: List[float] = Field([], description="... and in the other")
    flips: int = Field(description="how often all four turn their sign over (the same attitude)")


class QuaternionsAnswer(BaseModel):
    quaternions: List[QuatFound]


@router.get("/api/runs/{run_id}/quaternions", response_model=QuaternionsAnswer, response_model_exclude_unset=True)
async def run_quaternions(run_id: str):
    """The recording's sets of four signals that are a quaternion, how they are written and which way they turn, with what in the
    recording shows it (svcore/quats.py) - the page asks about them once"""
    from svcore import quats
    if run_id not in store.runs:
        fail(404, "This file is not open any more.")
    return {"quaternions": await heavy(quats.of_run, store, run_id)}
