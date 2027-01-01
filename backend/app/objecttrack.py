"""An object on the map as one track: its signals on one time axis. The one place every drawing, export and check reads a track from
(the map, the report, Tacview, outcomes.py, flightdata.py)."""
import re
from typing import Optional

import numpy as np
from pydantic import BaseModel

from app import basemap
from app.common import b64, fail
from svcore import units
from svcore.decimate import path_thin
from svcore.holes import holes, inside, rows_marked
from svcore.objcompare import angle_units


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

# what a height is above, written beside its unit: [m MSL], [ft (AMSL)], [m AGL]
DATUM = re.compile(r"[\s(]+(?:(?:a?msl|agl|asl|hae|amgl|wgs[- ]?84|ellipsoid|geoid|rel|above\b.*)[\s).]*)+$", re.I)
NO_UNIT = ("-", "--", "1", "none", "n/a", "")

def in_metres(store, sid: str, v):
    """(an altitude's values in metres, is its unit known). In the unit its name or its file gives (units.py); with none, metres as always. One that
    is no length is given as it is written, and nothing is said of its height."""
    shown = getattr(store, "unit_shown", None)
    unit = DATUM.sub("", ((shown(sid) if shown else None) or units.unit_of(sid) or "").strip())
    round_ = None if unit else re.search(r"\(([^()]*)\)\s*$", sid)     # "alt (ft)" - and not "alt (filtered)"
    if round_ and units.kind(DATUM.sub("", round_[1].strip())):
        unit = DATUM.sub("", round_[1].strip())
    k = (1.0, 0.0) if unit.lower() in NO_UNIT else units.conversion(unit, "m")
    return (np.asarray(v, dtype=np.float64) * k[0] + k[1], True) if k and k != (1.0, 0.0) else (v, k is not None)

def altitude(store, sid: str):
    """(t, the altitude in metres, is its unit known): the one way to read a height that is set beside the ground or another height."""
    t, v = store.signal(sid)
    return (t, *in_metres(store, sid, v))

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
                alt_full = onto(*altitude(store, req.alt)[:2])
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
            if role == "alt":
                ts, vs, known = altitude(store, sid)
                raw[role] = (sid, ts, vs)
                out["altKnown"] = known
            else:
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
    ground, steps = basemap.ground_and_step(lat, lon_a)
    out["ground"] = b64(ground, np.float32)
    out["groundStep"] = float(np.nanmax(steps)) if np.isfinite(steps).any() else None      # how far apart (m) the heights behind it are
    return out
