"""Analysis: derived signals and transforms, FFT, X-Y / XYZ, object tracks, states."""

import asyncio
import os
from typing import Dict, List, Optional, Tuple

import numpy as np
from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.common import b64, fail, heavy, y_reference
from app.store import LoadError
from app.store import WIDE as WIDE_PARAMS, store
from svcore.analysis import OPS, OpError, fft_display, fft_for, transitions, xy_pair
from svcore.decimate import decimate_for_view, path_thin
from svcore.holes import holes, inside, rows_marked

router = APIRouter()




# =============================================================================
# ANALYSIS (phase 3)
# =============================================================================

class DerivedRequest(BaseModel):
    op: str
    sources: List[str]
    params: Optional[dict] = None
    name: Optional[str] = None
    unit: Optional[str] = None      # M3: the result's unit; "auto": followed from the sources; "": none



@router.post("/api/derived")
async def create_derived(req: DerivedRequest):
    if req.op not in OPS:
        fail(400, f"Unknown operation: {req.op}")
    try:
        d = await heavy(store.add_derived, req.op, req.sources, req.params or {}, req.name, False, req.unit)
    except KeyError:
        fail(404, "One of the chosen signals is no longer open.")
    except OpError as e:
        fail(400, str(e))
    return {"id": f"derived/{d.name}", "name": d.name, "runs": store.list()}



class PreviewRequest2(BaseModel):
    op: str
    sources: List[str]
    params: Optional[dict] = None
    x0: Optional[float] = None
    x1: Optional[float] = None
    points: int = 3000



@router.post("/api/derived/preview")
def preview_derived(req: PreviewRequest2):
    """Compute an operation WITHOUT keeping it, for a dashed preview in the plot (O-04)."""
    from svcore.analysis import compute
    try:
        t, y = compute(req.op, [store.signal(s) for s in req.sources], req.params or {}, [store.is_state(s) for s in req.sources])
    except KeyError:
        fail(404, "One of the chosen signals is no longer open.")
    except OpError as e:
        fail(400, str(e))
    rng = [req.x0, req.x1] if req.x0 is not None and req.x1 is not None else None
    xd, yd, _ = decimate_for_view(t, y, rng, int(max(200, min(req.points, 20000))))
    return {"n": int(len(xd)), "x": b64(xd, np.float64), "y": b64(yd, np.float32)}



class TransformRequest(BaseModel):
    signals: List[str] = []
    transform: Optional[dict] = None            # None clears
    specs: Optional[Dict[str, Optional[dict]]] = None   # or one spec per signal (undo / restore)



@router.post("/api/transforms")
def set_transforms(req: TransformRequest):
    """Change signals THEMSELVES (no new signals): function, scale, offset, time shift."""
    specs = req.specs if req.specs is not None else {sid: req.transform for sid in req.signals}
    if not specs:
        fail(400, "No signals chosen.")
    try:
        previous = store.set_transforms(specs)
    except KeyError as e:
        fail(404, f"Not an open signal: {e}")
    except OpError as e:
        fail(400, str(e))
    return {"previous": previous, "runs": store.list()}



class DerivedBatch(BaseModel):
    items: List[DerivedRequest]
    order: Optional[List[str]] = None         # NC2-B: the whole list as it was (a delete taken back): each in its place



@router.post("/api/derived/restore")
async def restore_derived(req: DerivedBatch):
    """Recreate derived signals from saved formulas (autosave / sessions). Idempotent: a formula
    whose name already exists REPLACES it (no "name (2)" duplicates, and "derived/<name>"
    references in the layout stay valid) - e.g. when the same work is re-opened with new files."""
    ok: List[str] = []
    failed: List[dict] = []
    # NC2-B: an input may stand after what is made from it (its recipe was edited since): those that found none try again
    waiting, left = list(req.items), len(req.items) + 1
    while waiting and len(waiting) < left:
        left, failed = len(waiting), []
        waiting = await _restore_some(waiting, ok, failed)
    if req.order:
        store.order_derived(req.order)
    return {"restored": ok, "failed": failed, "runs": store.list()}


async def _restore_some(items, ok: List[str], failed: List[dict]) -> list:
    """One pass: made -> `ok`; not made -> `failed`, and given back to be tried once more."""
    again = []
    for it in items:
        try:      # IV1: a recipe that would read itself is refused BEFORE the one there is goes
            if it.name:
                store.check_recipe(it.name, it.sources)
        except OpError as e:
            failed.append({"name": it.name, "message": str(e)})
            again.append(it)
            continue
        order = list(store.derived)
        if it.name and it.name in store.derived:
            store.remove_derived(it.name)
        try:
            d = await asyncio.to_thread(store.add_derived, it.op, it.sources, it.params or {}, it.name, True)
            ok.append(d.name)
            store.order_derived(order)            # an edited signal keeps its place in the list
        except Exception as e:
            failed.append({"name": it.name, "message": str(e)})
            again.append(it)
    return again



class DerivedRename(BaseModel):
    old: str
    new: str


@router.post("/api/derived/rename")
def rename_derived(req: DerivedRename):
    """A derived signal renamed in place; the signals made from it follow (owner, 2026-11-03)."""
    try:
        name = store.rename_derived(req.old, req.new)
    except KeyError:
        fail(404, f"No signal named \"{req.old}\" was made here (it may have been deleted).")
    except ValueError as e:
        fail(400, str(e))
    return {"id": f"derived/{name}", "name": name, "runs": store.list()}


@router.delete("/api/derived/{name:path}")
def delete_derived(name: str):
    store.remove_derived(name, edit=True)
    return {"runs": store.list()}



class FiltersRequest(BaseModel):
    signal: str                         # the spectrum's signal: its file has the filters' parameters
    t0: Optional[float] = None
    t1: Optional[float] = None
    fs: Optional[float] = None          # the spectrum's sample rate (Hz): the filters run at it
    points: int = 2000



@router.post("/api/filters")
def filters(req: FiltersRequest):
    """ArduPilot's gyro filters over [t0, t1] (svcore.filters): the harmonic notches' lines and the
    response of all the filters, for the FFT plot's "Filters" view. {"setup": None} when the file
    has no such parameters."""
    from svcore.filters import filter_setup, response
    from svcore.naming import without_unit
    run_id = req.signal.partition("/")[0]
    try:
        lr = store.get(run_id)
    except KeyError:
        return {"setup": None}
    fl = getattr(lr.run, "_flightlog", None)
    params = dict(fl.params) if fl is not None else {}
    if not any(k.startswith(("INS_HNTCH_", "INS_HNTC2_", "INS_GYRO_FILTER")) for k in params):
        return {"setup": None}
    bare = {without_unit(n): n for n in lr.run.signals}

    def signals_of(name: str):
        n = bare.get(name)
        if n is None:
            return None
        try:
            return store.signal(f"{run_id}/{n}")
        except KeyError:
            return None
    setup = filter_setup(params, signals_of, req.t0, req.t1)
    if not setup["notches"] and not setup["lpf"]:
        return {"setup": None}
    out: dict = {"setup": setup}
    if req.fs and req.fs > 0:
        f = np.linspace(0.0, req.fs / 2.0, int(max(100, min(req.points, 20000))))
        out.update({"f": b64(f, np.float64), "gain": b64(response(setup, f, req.fs), np.float32), "fs": req.fs})
    return out



class StepRequest(BaseModel):
    pairs: List[List[str]]              # [[setpoint id, measured id], ...]
    t0: Optional[float] = None
    t1: Optional[float] = None
    length: float = 0.5



@router.post("/api/stepresp")
def stepresp(req: StepRequest):
    """1.21: a control loop's step response from flight data (svcore.stepresp), per pair."""
    from svcore.stepresp import step_response
    out: list = []
    for pair in req.pairs:
        if len(pair) != 2:
            continue
        try:
            ti, x = store.signal(pair[0])
            to, y = store.signal(pair[1])
        except KeyError:
            out.append({"pair": pair, "error": "missing"})
            continue
        r = step_response(ti, x, to, y, req.t0, req.t1, float(min(max(req.length, 0.05), 2.0)))
        if "step" in r:
            r["t"], r["step"] = b64(r["t"], np.float64), b64(r["step"], np.float32)
        out.append({"pair": pair, **r})
    return {"series": out}



class FFTRequest(BaseModel):
    signals: List[str]
    window: str = "hanning"
    method: str = "fft"                 # fft | welch (power spectral density)
    t0: Optional[float] = None
    t1: Optional[float] = None
    points: int = 4000



@router.post("/api/fft")
async def fft(req: FFTRequest):
    return await heavy(_fft, req)              # a few at a time (app/common.py heavy)


def _fft(req: FFTRequest):
    out: list = []
    for sid in req.signals:
        try:
            t, y = store.signal(sid)
        except KeyError:
            out.append({"id": sid, "missing": True})
            continue
        how: dict = {}
        f, m = fft_for(sid, store.version(sid), t, y, req.window, req.t0, req.t1, req.method, how)
        fx, fy, peak = fft_display(f, m, int(max(200, min(req.points, 20000))))
        # grid: how the samples were put on an even time grid (A1) - resampled, fs, gaps, gapTime, error
        out.append({"id": sid, "n": int(len(fx)), "peak": peak, "x": b64(fx, np.float64), "y": b64(fy, np.float32),
                    "grid": how})
    return {"series": out}



class XYRequest(BaseModel):
    x: str
    ys: List[str]
    alignment: str = "linear"
    t0: Optional[float] = None
    t1: Optional[float] = None
    points: int = 16000
    relative: bool = False          # P3: y as float32 around a float64 reference "yRef" (the app asks so)



@router.post("/api/xy")
def xy(req: XYRequest):
    try:
        tx, x = store.signal(req.x)
    except KeyError:
        fail(404, "The X signal is no longer open.")
    out: list = []
    for sid in req.ys:
        try:
            ty, y = store.signal(sid)
        except KeyError:
            out.append({"id": sid, "missing": True})
            continue
        xs, ys, ts = xy_pair(tx, x, ty, y, req.alignment, req.t0, req.t1, req.points, with_t=True)
        # P3: asked relative (the app does), y goes as float32 around a float64 reference - a latitude in
        # float32 is rounded by up to ~0.2 m (an RTK track); absolute float32 for any other client
        ref = y_reference(np.asarray(ys, dtype=np.float64)) if req.relative else 0.0
        out.append({"id": sid, "n": int(len(xs)), "x": b64(xs, np.float64), "y": b64(np.asarray(ys, dtype=np.float64) - ref, np.float32),
                    "t": b64(ts, np.float64), **({"yRef": ref} if req.relative else {})})
    return {"series": out}



class XYZTrack(BaseModel):
    x: str
    y: str
    z: str



class XYZRequest(BaseModel):
    tracks: List[XYZTrack]
    alignment: str = "linear"
    points: int = 20000



@router.post("/api/xyz")
def xyz(req: XYZRequest):
    """T17c: plain 3D plot - each track's Y and Z on its X signal's samples (svcore.xyz)."""
    from svcore.xyz import xyz_track
    out: list = []
    for tr in req.tracks:
        try:
            sx, sy, sz = store.signal(tr.x), store.signal(tr.y), store.signal(tr.z)
        except KeyError:
            out.append({"id": tr.x, "missing": True})
            continue
        r = xyz_track(sx, sy, sz, req.alignment, max(100, min(req.points, 200000)))
        if r is None:
            out.append({"id": tr.x, "empty": True})
            continue
        out.append({"id": tr.x, "n": int(len(r["t"])), **{k: b64(r[k], np.float64 if k == "t" else np.float32) for k in ("t", "x", "y", "z")}})
    return {"tracks": out}



class HistRequest(BaseModel):
    signals: List[str]
    t0: Optional[float] = None          # the stretch between the two cursors when they are on, else the whole signal
    t1: Optional[float] = None
    bins: Optional[int] = None          # None: chosen from the data (Freedman-Diaconis)
    lo: Optional[float] = None
    hi: Optional[float] = None


@router.post("/api/hist")
async def hist(req: HistRequest):
    """TB3: a histogram plot - every sample of each signal in the stretch counted, on shared bins (svcore.plotgrid)."""
    return await heavy(_hist, req)


def _hist(req: HistRequest):
    from svcore.plotgrid import histograms
    ids, vals = [], []
    missing = []
    for sid in req.signals:
        try:
            t, y = store.signal(sid)
        except KeyError:
            missing.append(sid)
            continue
        t, y = np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64)
        i0 = np.searchsorted(t, req.t0, "left") if req.t0 is not None else 0
        i1 = np.searchsorted(t, req.t1, "right") if req.t1 is not None else len(t)
        ids.append(sid)
        vals.append(y[i0:i1])
    if not ids:
        return {"edges": "", "nb": 0, "series": [], "missing": missing}
    try:
        h = histograms(vals, req.bins, req.lo, req.hi)
    except ValueError as e:
        fail(400, str(e))
    return {"edges": b64(h["edges"], np.float64), "nb": int(len(h["edges"]) - 1), "missing": missing,
            "series": [{"id": sid, **{k: v for k, v in s.items() if k != "counts"}, "counts": b64(s["counts"], np.float64)}
                       for sid, s in zip(ids, h["series"])]}


class ContourRequest(BaseModel):
    x: str
    y: str
    z: str
    t0: Optional[float] = None
    t1: Optional[float] = None
    alignment: str = "linear"
    n: int = 120


def _grid_out(g: dict) -> dict:
    return {**{k: v for k, v in g.items() if k != "z"}, "z": b64(g["z"], np.float32)}


@router.post("/api/contour")
async def contour(req: ContourRequest):
    """TB4: filled contours of Z over X and Y - three signals, Y and Z on X's samples, every sample in the stretch."""
    return await heavy(_contour, req)


def _contour(req: ContourRequest):
    from svcore.plotgrid import xyz_grid
    from svcore.xyz import xyz_track
    try:
        sx, sy, sz = store.signal(req.x), store.signal(req.y), store.signal(req.z)
    except KeyError:
        fail(404, "One of the three signals is no longer open.")
    r = xyz_track(sx, sy, sz, req.alignment, 0)
    if r is None:
        fail(400, "X, Y and Z share no time: choose signals recorded together.")
    t = r["t"]
    keep = np.ones(len(t), dtype=bool)
    if req.t0 is not None:
        keep &= t >= req.t0
    if req.t1 is not None:
        keep &= t <= req.t1
    try:
        return _grid_out(xyz_grid(r["x"][keep], r["y"][keep], r["z"][keep], req.n))
    except ValueError as e:
        fail(400, str(e))


class GridRequest(BaseModel):
    x: str                              # base64 float64 columns (a Sweeps table's kept rows)
    y: str
    z: str
    n: int = 120


@router.post("/api/grid")
async def grid(req: GridRequest):
    """TB4: filled contours of three columns (Sweeps: the rows on screen, as its other charts)."""
    import base64
    from svcore.plotgrid import xyz_grid
    cols = [np.frombuffer(base64.b64decode(c), dtype=np.float64) for c in (req.x, req.y, req.z)]
    if not (len(cols[0]) == len(cols[1]) == len(cols[2])):
        fail(400, "X, Y and Z have different lengths.")
    try:
        return _grid_out(await asyncio.to_thread(xyz_grid, cols[0], cols[1], cols[2], req.n))
    except ValueError as e:
        fail(400, str(e))



class ObjectTrackRequest(BaseModel):
    lat: str
    lon: str
    alt: Optional[str] = None
    yaw: Optional[str] = None
    pitch: Optional[str] = None
    roll: Optional[str] = None
    # or the attitude as a quaternion (w, x, y, z - e.g. PX4's vehicle_attitude.q[0..3]): turned into
    # heading / pitch / roll here
    qw: Optional[str] = None
    qx: Optional[str] = None
    qy: Optional[str] = None
    qz: Optional[str] = None
    points: int = 20000
    # the track coloured by another signal (owner, 2026-11-03): a state (the flight mode - held until
    # its next sample, colorStep) or a value (altitude, speed - interpolated), on the track's times
    color: Optional[str] = None
    colorStep: bool = False
    # N5 (owner's decision 3): an object with no angles of its own, drawn by its motion - heading =
    # course over ground, pitch = flight-path angle (climb over ground speed), roll unknown; below
    # minSpeed (m/s) the last valid heading / pitch is held, so a hovering object does not spin on noise
    attitude: Optional[str] = None
    minSpeed: float = 1.0
    angleUnit: Optional[str] = None      # "deg" / "rad" as the person set it; else found (angle_units)



from svcore.objcompare import angle_units  # noqa: E402  L12: one place for the Automatic angle-unit rule


class AngleUnitsRequest(BaseModel):
    yaw: Optional[str] = None
    pitch: Optional[str] = None
    roll: Optional[str] = None


@router.post("/api/angle_units")
def angle_units_ep(req: AngleUnitsRequest):
    """26.A5: what "Automatic" takes an object's angles to be, and why (the object dialog shows it)."""
    raw = {}
    for role in ("yaw", "pitch", "roll"):
        sid = getattr(req, role)
        if sid:
            try:
                raw[role] = (sid, *store.signal(sid))
            except KeyError:
                continue
    return {"units": {r: {"unit": u, "why": w} for r, (u, w) in angle_units(raw).items()}}



def motion_attitude(t, lat, lon, alt, i0, i1, min_speed: float = 1.0):
    """N5: an attitude from the motion alone, for an object with no angles of its own (a GPS
    receiver): heading = course over ground, pitch = flight-path angle atan(climb / ground speed),
    both in degrees, over the same ~1 s baseline as `course` (i0 / i1: the sample pairs). Where the
    ground speed is below `min_speed` (m/s) the last valid value is held (the first valid one before
    it), so a hovering or parked object does not spin on noise. Pitch is None without an altitude.
    Roll is not returned: it cannot be known from the track."""
    la, lo = np.radians(lat), np.radians(lon)
    dt = t[i1] - t[i0]
    y = np.sin(lo[i1] - lo[i0]) * np.cos(la[i1])
    x = np.cos(la[i0]) * np.sin(la[i1]) - np.sin(la[i0]) * np.cos(la[i1]) * np.cos(lo[i1] - lo[i0])
    hav = np.sin((la[i1] - la[i0]) / 2) ** 2 + np.cos(la[i0]) * np.cos(la[i1]) * np.sin((lo[i1] - lo[i0]) / 2) ** 2
    dist = 2 * 6371008.8 * np.arcsin(np.sqrt(np.clip(hav, 0, 1)))
    with np.errstate(invalid="ignore", divide="ignore"):
        gs = np.where(dt > 0, dist / dt, np.nan)
    ok = np.isfinite(gs) & (gs >= min_speed)

    def held(v):
        v = np.where(ok & np.isfinite(v), v, np.nan)
        good = np.isfinite(v)
        if not good.any():
            return np.full(len(v), np.nan)
        idx = np.where(good, np.arange(len(v)), 0)
        np.maximum.accumulate(idx, out=idx)
        first = int(np.argmax(good))
        idx[:first] = first
        return v[idx]

    yaw = held(np.mod(np.degrees(np.arctan2(y, x)), 360.0))
    pitch = None
    if alt is not None and np.isfinite(alt).any():
        with np.errstate(invalid="ignore", divide="ignore"):
            climb = np.where(dt > 0, (alt[i1] - alt[i0]) / dt, np.nan)
            pitch = held(np.degrees(np.arctan2(climb, gs)))
    return yaw, pitch


@router.post("/api/object_track")
def object_track(req: ObjectTrackRequest):
    return track_of(store, req)


class FlightDataRequest(ObjectTrackRequest):
    kind: str = "aircraft"
    wind: Optional[List[float]] = None           # where the air goes: north, east, m/s


@router.post("/api/flightdata")
async def flightdata_ep(req: FlightDataRequest):
    """FD-1: angle of attack, Mach, load factor... of an object on the map: the recording's own, else worked out (svcore/flightdata.py)."""
    from app.flightdata import of_object
    w = (float(req.wind[0]), float(req.wind[1])) if req.wind and len(req.wind) == 2 else (0.0, 0.0)
    return await heavy(of_object, store, req, req.kind, w)


class OutcomesRequest(BaseModel):
    lat: str
    lon: str
    alt: Optional[str] = None
    aims: List[Dict[str, Optional[str]]] = []
    opts: Optional[Dict[str, float]] = None


@router.post("/api/outcomes")
def outcomes_ep(req: OutcomesRequest):
    """PT-1: what became of the points this object was sent to, and how its recording ended (svcore/outcomes.py)."""
    from app.outcomes import of_track
    try:
        return of_track(store, req.lat, req.lon, req.alt, req.aims, req.opts)
    except KeyError:
        fail(404, "A position signal of this object is no longer open.")


def no_position_as_gap(lat: np.ndarray, lon: np.ndarray):
    """P2: latitude / longitude with every sample that is not a position (0, 0 together, out of range,
    not finite) set to NaN in both (see track_of)."""
    lat = np.asarray(lat, dtype=np.float64).copy()
    lon = np.asarray(lon, dtype=np.float64).copy()
    with np.errstate(invalid="ignore"):
        bad = ~(np.isfinite(lat) & np.isfinite(lon)) | ((lat == 0) & (lon == 0)) | (np.abs(lat) > 90) | (np.abs(lon) > 180)
    lat[bad] = np.nan
    lon[bad] = np.nan
    return lat, lon


def track_of(store, req: ObjectTrackRequest):
    """An object on the map: its signals - possibly from different files - on one time axis (the
    latitude's samples), each one interpolated in time and NaN outside its own time span; angles
    interpolated the short way round. Latitude / longitude in 1e7 degrees (MAVLink integers) are
    turned into degrees. `course`: the direction of travel in degrees from north (for objects
    without a heading signal).

    P2 - what is a position (the one rule; every drawing and export reads tracks from here): a sample
    whose latitude AND longitude are both exactly 0, or outside +-90 / +-180, or not finite, is NOT a
    position - it becomes a gap (NaN). Receivers and autopilots write 0, 0 for "no fix" (ArduPilot's
    EAHR without an external AHRS: 0, 0 for the whole flight). `valid`: how many samples are positions;
    an object with none is drawn as nothing and left out of exports. Where it was not measured (svcore/holes.py) one empty row
    stands between its two samples: the drawings break there, and it has no place inside."""
    try:
        t, lat = store.signal(req.lat)
        tlo, lon = store.signal(req.lon)
    except KeyError:
        fail(404, "A position signal of this object is no longer open.")
    t = np.asarray(t, dtype=np.float64)
    lat = np.asarray(lat, dtype=np.float64)
    hs = holes(t, lat)
    keep = np.isfinite(t) & np.isfinite(lat)
    t, lat = t[keep], lat[keep]
    if len(t) < 2:
        fail(400, "The latitude signal has no samples.")
    def onto(tt, vv, per=0.0):
        tt = np.asarray(tt, dtype=np.float64)
        vv = np.asarray(vv, dtype=np.float64)
        asked = (tt, vv)
        ok = np.isfinite(tt) & np.isfinite(vv)
        tt, vv = tt[ok], vv[ok]
        if len(tt) < 2:
            return np.full(len(t), np.nan)
        if per:                                     # an angle, the short way round: unwrap, interpolate, wrap
            vv = np.unwrap(vv, period=per)
        out = np.interp(t, tt, vv)
        out[(t < tt[0]) | (t > tt[-1]) | inside(holes(*asked), t)] = np.nan
        if per:
            out = np.mod(out + per / 2, per) - per / 2
        return out

    lon_a = onto(tlo, lon)
    # thinned for drawing so that every jump of the position (and of the height) is kept - CLAUDE.md: no point
    # left out of a picture; the other signals are then put on the samples kept
    if len(t) > max(100, req.points):
        alt_full = None
        if req.alt:
            try:
                alt_full = onto(*store.signal(req.alt))
            except KeyError:
                pass
        idx = path_thin([lat, lon_a] + ([alt_full] if alt_full is not None else []), max(100, req.points))
        idx = np.union1d(idx, np.flatnonzero(np.isin(t, hs)))      # (the two samples beside each hole)
        t, lat, lon_a = t[idx], lat[idx], lon_a[idx]
    if np.nanmax(np.abs(lat)) > 90 or np.nanmax(np.abs(lon_a)) > 180:     # 1e7 degrees (MAVLink ints)
        lat, lon_a = lat / 1e7, lon_a / 1e7
    lat, lon_a = no_position_as_gap(lat, lon_a)
    t, (lat, lon_a), empty = rows_marked(t, (lat, lon_a), hs)
    out: dict = {"n": int(len(t)), "t": b64(t, np.float64), "lat": b64(lat, np.float64), "lon": b64(lon_a, np.float64), "units": {},
                 "valid": int(np.count_nonzero(np.isfinite(lat)))}
    if req.color:
        try:
            tc, vc = (np.asarray(a, dtype=np.float64) for a in store.signal(req.color))
            ok = np.isfinite(tc) & np.isfinite(vc)
            tc, vc = tc[ok], vc[ok]
            if len(tc):
                if req.colorStep:             # the value in force at each moment (no blend of two modes)
                    k = np.searchsorted(tc, t, side="right") - 1
                    cv = np.where(k >= 0, vc[np.clip(k, 0, len(vc) - 1)], np.nan)
                else:
                    cv = np.interp(t, tc, vc)
                    cv[(t < tc[0]) | (t > tc[-1])] = np.nan
                out["color"] = b64(cv, np.float32)
        except KeyError:
            pass                              # the colour's signal is no longer open: one colour
    raw = {}
    for role in ("alt", "yaw", "pitch", "roll"):
        sid = getattr(req, role)
        if not sid:
            continue
        try:
            raw[role] = (sid, *store.signal(sid))
        except KeyError:
            continue
    # angle units: the name, else the object's angles together (angle_units, 26.A5: with why)
    guess = angle_units({r: v for r, v in raw.items() if r != "alt"})
    out["unitWhy"] = {}
    for role, (sid, ts, vs) in raw.items():
        # (a turn in the unit it is read in: a pitch of -6 degrees all the way is not -6 radians)
        v = onto(ts, vs, 0.0 if role == "alt" else 2 * np.pi if (req.angleUnit if req.angleUnit in ("deg", "rad") else guess[role][0]) == "rad" else 360.0)
        if role != "alt":
            out["units"][role], out["unitWhy"][role] = guess[role]
        else:
            out["_alt"] = v                       # for a "motion" pitch (dropped before the reply)
        out[role] = b64(v, np.float32)
    # a quaternion (Hamilton, w first; body to NED as PX4 logs it) -> roll / pitch / yaw in radians,
    # for the angles not given as signals
    if req.qw and req.qx and req.qy and req.qz:
        try:
            q = [onto(*store.signal(s)) for s in (req.qw, req.qx, req.qy, req.qz)]
        except KeyError:
            q = None
        if q is not None:
            w, x, y, z = q
            norm = np.sqrt(w * w + x * x + y * y + z * z)
            norm[norm == 0] = np.nan
            w, x, y, z = w / norm, x / norm, y / norm, z / norm
            euler = {"roll": np.arctan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y)),
                     "pitch": np.arcsin(np.clip(2 * (w * y - z * x), -1, 1)),
                     "yaw": np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))}
            for role, v in euler.items():
                if role not in out:
                    out[role] = b64(v, np.float32)
                    out["units"][role] = "rad"
    # direction of travel: bearing between points ~1 s apart (or 3 samples), in degrees from north
    there = np.flatnonzero(~empty)                              # (the empty rows of its holes have no direction)
    tr, la, lo = t[there], np.radians(lat[there]), np.radians(lon_a[there])
    # its own name: `k` above is an index array, and with numpy 2.5 mypy typed this one by it (ci failed)
    step = max(1, int(np.searchsorted(tr, tr[0] + 1.0)) if len(tr) > 3 else 1)
    step = max(1, min(step, len(tr) // 4 or 1))
    i0, i1 = np.arange(len(tr)) - step // 2, np.arange(len(tr)) + (step - step // 2)
    first = np.unique(np.r_[0, np.searchsorted(tr, hs[:, 1], side="left")])     # each stretch between two holes on its own
    part = np.searchsorted(first, np.arange(len(tr)), side="right") - 1
    i0, i1 = np.clip(i0, first[part], None), np.minimum(i1, np.r_[first[1:], len(tr)][part] - 1)
    y = np.sin(lo[i1] - lo[i0]) * np.cos(la[i1])
    x = np.cos(la[i0]) * np.sin(la[i1]) - np.sin(la[i0]) * np.cos(la[i1]) * np.cos(lo[i1] - lo[i0])
    course = np.degrees(np.arctan2(y, x))
    still = (np.abs(y) + np.abs(x)) < 1e-9                       # not moving: keep the last direction
    if still.any():
        idx = np.where(~still, np.arange(len(tr)), 0)
        np.maximum.accumulate(idx, out=idx)
        course = course[idx]

    def whole(v):
        full = np.full(len(t), np.nan)
        full[there] = v
        return full

    if req.attitude == "motion" and "yaw" not in out:
        yaw_m, pitch_m = motion_attitude(tr, lat[there], lon_a[there], out["_alt"][there] if "_alt" in out else None, i0, i1, req.minSpeed)
        out["yaw"] = b64(whole(yaw_m), np.float32)
        out["units"]["yaw"] = "deg"
        if pitch_m is not None and "pitch" not in out:
            out["pitch"] = b64(whole(pitch_m), np.float32)
            out["units"]["pitch"] = "deg"
        out["derived"] = "motion"
    out.pop("_alt", None)
    out["course"] = b64(whole(course), np.float32)
    # the ground under the object (bundled elevation): height above ground, and altitudes given
    # relative to the take-off point
    from app import basemap
    ground, steps = basemap.ground_and_step(lat, lon_a)
    out["ground"] = b64(ground, np.float32)
    out["groundStep"] = float(np.nanmax(steps)) if np.isfinite(steps).any() else None      # how far apart (m) the heights behind it are
    return out



class PositionCountRequest(BaseModel):
    objects: List[dict]                  # [{lat, lon}] signal ids


@router.post("/api/object_positions")
def object_positions(req: PositionCountRequest):
    """P2: for each object (a found candidate before it is added), how many of its samples are positions
    by track_of's rule - {valid, total}; a missing signal counts as none. Cheap: no track is built."""
    out = []
    for o in req.objects:
        try:
            t, lat = store.signal(o["lat"])
            tlo, lon = store.signal(o["lon"])
        except (KeyError, TypeError):
            out.append({"valid": 0, "total": 0})
            continue
        lat = np.asarray(lat, dtype=np.float64)
        lon_a = np.asarray(lon, dtype=np.float64)
        if len(lon_a) != len(lat):
            lon_a = np.interp(np.asarray(t, dtype=np.float64), np.asarray(tlo, dtype=np.float64), lon_a)
        fin = np.isfinite(lat) & np.isfinite(lon_a)
        if fin.any() and (np.abs(lat[fin]).max() > 90 or np.abs(lon_a[fin]).max() > 180):
            lat, lon_a = lat / 1e7, lon_a / 1e7
        la, _lo = no_position_as_gap(lat, lon_a)
        out.append({"valid": int(np.count_nonzero(np.isfinite(la))), "total": int(len(la))})
    return {"objects": out}



@router.get("/api/discrete")
def discrete(sig: str):
    """On-demand discrete-signal check (wide files skip it at load) - and why (26.A5): what was
    detected (a few whole-number levels: how many), and the user's correction for its name."""
    try:
        _t, y = store.signal(sig)
    except KeyError:
        fail(404, "Signal not found.")
    detected = store.detected_discrete(sig)
    levels = None
    if detected:
        v = np.asarray(y[:: max(1, len(y) // 200_000)], dtype=np.float64)
        levels = int(len(np.unique(v[np.isfinite(v)])))
    return {"discrete": store.is_discrete(sig), "detected": detected, "levels": levels,
            "readAs": store.read_as.get(sig.partition("/")[2])}


class ReadAsRequest(BaseModel):
    names: Dict[str, str] = {}          # signal name -> "state" | "value"


@router.post("/api/read_as")
def read_as(req: ReadAsRequest):
    """26.A5: how numeric signals are read between samples, as the user corrected it (by name)."""
    store.set_read_as(req.names)
    return {"runs": store.list()}



class StatesRequest(BaseModel):
    signals: List[str]
    x0: Optional[float] = None
    x1: Optional[float] = None
    bins: int = 1500                  # about the plot width in pixels



@router.post("/api/states")
def states(req: StatesRequest):
    out: dict = {}
    for sid in req.signals:
        try:
            t, y = store.signal(sid)
        except KeyError:
            continue
        pts, collapsed, end = transitions(t, y, req.x0, req.x1, bins=int(max(100, min(req.bins, 4000))))
        # a state holds until the next change: the last one lasts to the end of its file
        lr = store.runs.get(sid.partition("/")[0])
        if end is not None and lr is not None:
            end = max(end, float(lr.run.end_time) + float(lr.run.time_offset or 0))
        out[sid] = {"points": pts, "tooMany": collapsed, "end": end}
    return {"states": out}


class ConditionRequest(BaseModel):
    text: str
    exit: str = ""
    minDur: float = 0.0
    mergeGap: float = 0.0
    runs: Optional[List[str]] = None


# REV-S2: My conditions - a library kept in the app's folder (as My places), by signal name: a condition holds on any
# file with the names it reads. A condition made of others (and / or) is not kept: it names them by the session's ids.
MY_CONDITIONS = "my_conditions.json"
CONDITIONS_KIND = "signalviewer.conditions"


def _clean_conditions(items) -> List[dict]:
    out: List[dict] = []
    for c in items or []:
        if not isinstance(c, dict) or not str(c.get("name") or "").strip() or not str(c.get("text") or "").strip():
            continue
        x: Dict[str, object] = {"name": str(c["name"]).strip(), "text": str(c["text"]).strip()}
        if str(c.get("exit") or "").strip():
            x["exit"] = str(c["exit"]).strip()
        for k in ("minDur", "mergeGap"):
            try:
                if c.get(k) and float(c[k]) > 0:
                    x[k] = float(c[k])
            except (TypeError, ValueError):
                pass
        out = [o for o in out if o["name"] != x["name"]] + [x]       # one per name: the later wins
    return out


class ConditionsBody(BaseModel):
    conditions: List[dict] = []


class ConditionsFile(BaseModel):
    path: str
    conditions: List[dict] = []


@router.get("/api/conditions/mine")
def my_conditions():
    from app import prefs
    doc = prefs._read(MY_CONDITIONS, {})
    return {"conditions": _clean_conditions(doc.get("conditions")), "path": prefs._path(MY_CONDITIONS)}


@router.put("/api/conditions/mine")
def put_my_conditions(req: ConditionsBody):
    from app import prefs
    out = _clean_conditions(req.conditions)
    with prefs._lock:
        prefs._write(MY_CONDITIONS, {"kind": CONDITIONS_KIND, "version": 1, "conditions": out})
    return {"conditions": out}


# IV6: My investigations - cases' settings without their data (the app's investigationKinds.ts makes them), kept in the
# app's folder as My conditions are, to run the same question on new runs. One per name and kind; the settings are the
# kind's own (kept as they are: a newer version's fields too).
MY_INVESTIGATIONS = "my_investigations.json"
INVESTIGATIONS_KIND = "signalviewer.investigations"


def _clean_templates(items) -> List[dict]:
    out: List[dict] = []
    for t in items or []:
        if not isinstance(t, dict) or not isinstance(t.get("settings"), dict):
            continue
        name, kind = str(t.get("name") or "").strip(), str(t.get("kind") or "").strip()
        if not name or not kind:
            continue
        out = [o for o in out if (o["name"], o["kind"]) != (name, kind)] + [{"name": name, "kind": kind, "settings": t["settings"]}]
    return out


class TemplatesBody(BaseModel):
    templates: List[dict] = []


@router.get("/api/investigations/mine")
def my_investigations():
    from app import prefs
    doc = prefs._read(MY_INVESTIGATIONS, {})
    return {"templates": _clean_templates(doc.get("templates")), "path": prefs._path(MY_INVESTIGATIONS)}


@router.put("/api/investigations/mine")
def put_my_investigations(req: TemplatesBody):
    from app import prefs
    out = _clean_templates(req.templates)
    with prefs._lock:
        prefs._write(MY_INVESTIGATIONS, {"kind": INVESTIGATIONS_KIND, "version": 1, "templates": out})
    return {"templates": out}


def _library_export(path: str, kind: str, key: str, items: List[dict], what: str) -> Dict[str, object]:
    """A library (My conditions, My investigations) as one file a colleague can be given (its Import reads it)."""
    import json
    from svcore.atomic import atomic_open
    path = os.path.abspath(os.path.expanduser(path or ""))
    if not path.lower().endswith(".json"):
        path += ".json"
    if not os.path.isdir(os.path.dirname(path)):
        fail(400, f"Folder not found: {os.path.dirname(path)}")
    if not items:
        fail(400, what)
    with atomic_open(path, "w", "utf-8", "\n") as f:
        json.dump({"kind": kind, "version": 1, key: items}, f, ensure_ascii=False, indent=1)
    return {"path": path, key: len(items)}


def _library_import(path: str, kind: str, key: str, what: str) -> list:
    """A library file's items (raw: the caller cleans them); 404 / 400 with the reason."""
    import json
    path = os.path.expanduser(path or "")
    if not os.path.isfile(path):
        fail(404, f"File not found: {path}")
    try:
        with open(path, encoding="utf-8-sig") as f:
            d = json.load(f)
    except (OSError, ValueError) as e:
        fail(400, f"Could not read {os.path.basename(path)}: {e}.")
    if not isinstance(d, dict) or d.get("kind") != kind:
        fail(400, f"{os.path.basename(path)} is not {what}.")
    return d.get(key) or []


@router.post("/api/conditions/export")
def export_conditions(req: ConditionsFile):
    """conditions as one file a colleague can be given (Add from a file… reads it)"""
    return _library_export(req.path, CONDITIONS_KIND, "conditions", _clean_conditions(req.conditions),
                           "Nothing to export: no condition with a name and a text (a condition made of others is not kept - it names them).")


@router.post("/api/conditions/import")
def import_conditions(req: ConditionsFile):
    return {"conditions": _clean_conditions(_library_import(req.path, CONDITIONS_KIND, "conditions",
                                                            "a conditions file (made by Conditions ▸ Export my conditions…)"))}


class TemplatesFile(BaseModel):
    path: str
    templates: List[dict] = []


@router.post("/api/investigations/export")
def export_investigations(req: TemplatesFile):
    """IV7b: My investigations as one file a colleague can be given (My investigations ▸ Add from a file… reads it)"""
    return _library_export(req.path, INVESTIGATIONS_KIND, "templates", _clean_templates(req.templates),
                           "Nothing to export: My investigations is empty.")


@router.post("/api/investigations/import")
def import_investigations(req: TemplatesFile):
    return {"templates": _clean_templates(_library_import(req.path, INVESTIGATIONS_KIND, "templates",
                                                          "an investigations file (made by My investigations ▸ Export…)"))}


@router.post("/api/conditions/eval")
def condition_eval(req: ConditionRequest):
    """Investigation step 2: where a named condition holds, in each open file (or the ones given)."""
    try:
        return {"results": store.evaluate_condition(req.text, req.exit, req.minDur, req.mergeGap, req.runs)}
    except LoadError as e:
        fail(400, str(e))


class OccRows(BaseModel):
    runs: Dict[str, List[List[float]]]
    names: List[str] = []


@router.post("/api/occurrences/table")
def occurrences_table(req: OccRows):
    """Investigation step 3: one row per stretch of a condition, with max / min / mean of signals."""
    return {"rows": store.occurrence_rows(req.runs, req.names)}


class OccWindows(BaseModel):
    items: List[dict]
    align: str = "start"
    pad: float = 0.5


@router.post("/api/occurrences/windows")
def occurrences_windows(req: OccWindows):
    """Investigation step 3: the stretches of signals on one axis (from start / end / peak)."""
    try:
        return {"items": store.occurrence_windows(req.items, req.align, max(0.0, min(req.pad, 5.0)))}
    except KeyError:
        fail(404, "One of the signals is no longer open.")


class OccDiffer(BaseModel):
    runs: Dict[str, List[List[float]]]
    top: int = 25


@router.post("/api/occurrences/differ")
def occurrences_differ(req: OccDiffer):
    """Investigation step 3: which signals differ most inside the stretches from outside them."""
    return {"items": store.occurrence_differ(req.runs, max(1, min(req.top, 200)))}


class FirstChangeRequest(BaseModel):
    a: float
    b: float
    sigs: List[str] = []
    runs: List[str] = []
    baseA: Optional[float] = None
    baseB: Optional[float] = None
    k: float = 4.0            # times the usual noise
    persist: int = 3          # samples in a row
    refs: List[str] = []      # Q130: the reference runs (a change there too is marked, sorted last)
    event: Optional[str] = None   # Q131: the event's signal (missing: the most unusual in the span)
    # MR7: the recording looked at (its run ids: a file, or a joined one with its files) and, optionally, another
    # recording run the same way against its own usual level - its own column, never in the ranking
    recording: List[str] = []
    compare: List[str] = []
    align: str = "start"          # how the compared one is lined up: "start" / "aligned" / "state"
    state: Optional[str] = None   # align "state": the state signal (by name) whose start both are counted from


@router.post("/api/firstchange")
def first_change_route(req: FirstChangeRequest):
    """Investigation step 4: which signals changed first around [a, b] (candidates, not causes) - svcore/investigate_runs.py,
    as the command line's `changed`."""
    from svcore.investigate_runs import ChangedRequest, RequestError, what_changed
    try:
        return what_changed(store._source(), ChangedRequest(**req.model_dump()))
    except RequestError as e:
        fail(e.status, str(e))


class SuggestConditionRequest(BaseModel):
    a: float
    b: float
    sigs: List[str] = []


@router.post("/api/condition/suggest")
def suggest_condition_route(req: SuggestConditionRequest):
    """"Find similar": the signal most unusual inside the selection, and a condition like it."""
    if req.b <= req.a:
        fail(400, "Put both cursors around the moment (the second after the first).")
    return store.suggest_condition(req.sigs, req.a, req.b)


class LagRequest(BaseModel):
    a: str
    b: str
    t0: float
    t1: float


@router.post("/api/lag")
def lag_route(req: LagRequest):
    """Investigation step 4: how much B follows (or leads) A in a window."""
    try:
        return store.lag_between(req.a, req.b, req.t0, req.t1)
    except KeyError:
        fail(404, "One of the signals is no longer open.")


class FrfRequest(BaseModel):
    a: str                           # the input
    b: str                           # the output
    t0: Optional[float] = None
    t1: Optional[float] = None
    n: int = 200


@router.post("/api/frf")
def frf_route(req: FrfRequest):
    """ANC C5: the frequency response A -> B (gain dB, phase deg, coherence) over a span (svcore/chain_freq.py)."""
    from svcore.chain_freq import frequency_response
    try:
        ta, xa = store.signal(req.a)
        tb, yb = store.signal(req.b)
    except KeyError:
        fail(404, "One of the signals is no longer open.")
    return frequency_response(ta, xa, tb, yb, req.t0, req.t1, req.n)


class ParamsRequest(BaseModel):
    runs: Optional[List[str]] = None


@router.post("/api/runs/params")
def runs_params(req: ParamsRequest):
    """Investigation step 5: per file, the values that tell runs apart (constant signals, name numbers)."""
    return {"params": store.run_params(req.runs)}


class SummaryRequest(BaseModel):
    measures: List[dict] = []        # [{name, signal, op, where?, t?}] - svcore/summary.py
    pattern: str = ""                # parameters from the file's name: kp_{kp}_wind_{wind}
    runs: Optional[List[str]] = None


@router.post("/api/runs/summary")
def runs_summary(req: SummaryRequest):
    """M1: per open run, each measure's value and the name pattern's parameters (the Runs matrix)."""
    from svcore import summary
    try:
        summary.check(req.measures)
    except summary.SummaryError as e:
        fail(400, str(e))
    from app import pyops
    return {"rows": {rid: summary.summarize_run(store, rid, req.measures, req.pattern, pyops.measure)
                     for rid in (req.runs or list(store.order)) if rid in store.runs and rid != "derived"}}


@router.get("/api/summary/folder")
def summary_folder(path: str):
    """FL1: what a folder of recordings holds before it is summarized - its recordings (how many, the first, to define
    measures on) and the measures kept with it (measures.json), if any."""
    import os

    from svcore import summary
    folder = os.path.abspath(os.path.expanduser(path))
    if not os.path.isdir(folder):
        fail(404, f"Folder not found: {folder}")
    files = summary.folder_files([folder])
    try:
        kept = summary.folder_measures(folder)
    except summary.SummaryError as e:
        fail(400, str(e))
    return {"folder": folder, "files": len(files), "first": files[0] if files else None,
            "measures": kept[0] if kept else None, "pattern": kept[1] if kept else None}


# F3: the parameters of a run (any format) and two runs compared - svcore/runinfo.py
@router.get("/api/runs/{run_id}/parameters")
def run_parameters(run_id: str):
    """Every parameter of a run with where it comes from (log / file / constant / name)."""
    from svcore import runinfo
    try:
        run = store.get(run_id).run
    except KeyError:
        fail(404, "File is not open.")
    return {"params": runinfo.parameters(run, WIDE_PARAMS)}


class ParamsCompareRequest(BaseModel):
    a: str
    b: str


@router.post("/api/runs/parameters/compare")
def compare_parameters(req: ParamsCompareRequest):
    """Two runs' parameters - only what differs (and what only one of them has)."""
    from svcore import runinfo
    try:
        ra, rb = store.get(req.a).run, store.get(req.b).run
    except KeyError:
        fail(404, "One of the two files is no longer open - open it again and compare.")
    return runinfo.compare(runinfo.parameters(ra, WIDE_PARAMS), runinfo.parameters(rb, WIDE_PARAMS))


class WindowStatsRequest(BaseModel):
    signals: List[str]
    t0: Optional[float] = None
    t1: Optional[float] = None


@router.post("/api/stats/window")
def window_stats_route(req: WindowStatsRequest):
    """F2: min / mean / max of each signal over the visible window (shown time; each run's offset applied),
    fast enough for every pan and zoom. States and closed signals are left out."""
    from svcore.windowstats import window_stats
    out: Dict[str, dict] = {}
    for sid in req.signals:
        try:
            t, y, off = store.signal_parts(sid)
        except (KeyError, ValueError):
            continue
        if store.is_state(sid):
            continue
        s = window_stats(t, y, None if req.t0 is None else req.t0 - off, None if req.t1 is None else req.t1 - off)
        if s:
            out[sid] = {**s, "t0": s["t0"] + off, "t1": s["t1"] + off}
    return {"stats": out}


@router.get("/api/runs/{run_id}/structure")
def run_structure(run_id: str):
    """F1 *The file*: groups (message types, topics, structs, column prefixes), each column's samples,
    rate, unit and gaps, and the time base - for any format, a followed (live) file too."""
    from app.livewatch import run_format
    from svcore import filestruct
    try:
        run = store.get(run_id).run
    except KeyError:
        fail(404, "File is not open.")
    return filestruct.structure(run, run_format(run))


@router.get("/api/runs/{run_id}/overview")
def run_overview(run_id: str, rows: List[str] = Query(default=[])):
    """Investigation step 7: phases and automatic flags of a run, for the overview strip (and the
    stretches of the state signals the user put in it as rows)."""
    try:
        return store.overview(run_id, rows)
    except KeyError:
        fail(404, "File is not open.")


class GlanceItem(BaseModel):
    name: str                      # a signal NAME ("a|b": a, else b; matched without unit / instance)
    stat: str = "max"


class GlanceRequest(BaseModel):
    items: List[GlanceItem]


@router.post("/api/runs/{run_id}/glance")
def run_glance(run_id: str, req: GlanceRequest):
    """D14: the *run at a glance* numbers of one run - a profile's (template's) or the user's pinned ones,
    each a signal by name and a statistic over the whole run. A name the file does not have comes back
    with sig None (the strip leaves it out and says so); the value is as stored, in the signal's unit."""
    from svcore import templates as tplm
    from svcore.naming import without_unit
    from svcore.windowstats import GLANCE_STATS, glance_value
    try:
        lr = store.get(run_id)
    except KeyError:
        fail(404, "File is not open.")
    ix = tplm.index_of({"id": run_id, "signals": [{"name": n} for n in lr.run.signals]})
    out = []
    for it in req.items:
        if it.stat not in GLANCE_STATS:
            fail(400, f"Unknown statistic {it.stat!r} - use one of {', '.join(GLANCE_STATS)}.")
        name = ix.match(it.name)
        row: Dict[str, object] = {"name": it.name, "stat": it.stat, "sig": None, "value": None, "t": None, "unit": None}
        if name is not None:
            sid = f"{run_id}/{name}"
            row["sig"] = sid
            unit = name[len(without_unit(name)):].strip().strip("[]")
            row["unit"] = unit or None
            if not store.is_state(sid):
                t, y, off = store.signal_parts(sid)
                v = glance_value(t, y, it.stat)
                if v:
                    row.update(value=v["value"], t=None if v["t"] is None else v["t"] + off)
        out.append(row)
    return {"items": out}


class PoorTrackingRequest(BaseModel):
    pairs: List[Tuple[str, str]]          # (command, measured) signal ids
    frac: float = 0.1                     # off by more than this share of the command's span
    min_s: float = 0.5                    # for at least this long


@router.post("/api/tracking/poor")
def tracking_poor(req: PoorTrackingRequest):
    """N4: where each measured value does not follow its command (svcore/reportparts.poor_tracking) - the app lists the
    stretches with the recording's events (] / [ step to them)."""
    from svcore.reportparts import poor_tracking
    out = []
    for sp, ms in req.pairs[:200]:
        try:
            ts, ys = store.signal(sp)
            tm, ym = store.signal(ms)
        except (KeyError, LoadError) as e:
            out.append({"setpoint": sp, "measured": ms, "error": str(e), "spans": []})
            continue
        r = poor_tracking((ts, ys), (tm, ym), ms.split("/", 1)[1], store.is_state(sp), req.frac, req.min_s)
        out.append({"setpoint": sp, "measured": ms, **r})
    return {"results": out}


@router.post("/api/events/auto")
def events_auto(req: Dict):
    """N8: the events a recording gives by itself - responses not following their commands (or a loop not in control),
    state changes, command steps, a large navigation error, a navigation solution not agreeing with its IMU
    (svcore/autoevents.collect: the request's fields there)."""
    from svcore.autoevents import collect

    def read(sid):
        try:
            t, y = store.signal(sid)
        except (KeyError, LoadError):
            fail(404, f"No open signal {sid!r} - was its file closed?")
        return np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64)
    return collect(read, req)


class ChainRequest(BaseModel):
    runId: str
    lang: str = "en"
    opts: Optional[dict] = None
    model: Optional[str] = None
    profile: Optional[str] = None                 # GN8b: the platform (a map icon's kind, or a user's profile name)


@router.post("/api/chain")
async def chain_check(req: ChainRequest):
    """N16: one file's guidance-navigation-control chain end to end - what each stage is recorded as (from the names) and
    whether it is sound (app/reportparts_chain.run_chain; svcore/chain.py: the checks)."""
    from app.reportparts_chain import run_chain
    if req.runId not in store.runs:
        fail(404, f"No open file {req.runId!r} - was it closed?")
    if req.model and not os.path.isfile(req.model):
        fail(404, f"No parameters file {req.model!r} - choose the model's .json, .csv or .m file again.")
    try:
        def work():
            from app.departures import front, kept
            from app.stage_cards import agree
            r = run_chain(store, req.runId, req.opts, req.lang, req.model, False, req.profile)
            if r.get("answer"):                          # the line over the map and the report's first screen: one answer (app/departures.py)
                r["answer"]["front"] = front(store, req.runId, req.lang, r)
                r = agree(r, kept(store, req.runId, req.lang), req.lang)
            return r
        return await heavy(work)
    except (KeyError, LoadError) as e:
        fail(404, f"A signal of the file could not be read ({e}) - was the file closed?")
