"""PT-1 (owner, 2026-12-26): what became of each point aimed at, and of the vehicle - one answer for the map and the report.

A waypoint: reached, passed too far, or still on the way when the recording ended (chain.path_check: the Checks' own rule and radius).
A target: how near, and when. The end: landed, cut off in the air, or an impact - and an impact ONLY with evidence, a message of the
log or the ground reached at a sink rate no landing has. A log cut short in the air is not a crash, and is never called one.
"""
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import chain as ch
from svcore import chain_path as cp
from svcore.ballistic import Floor
from svcore.behaviour import fast_noise

HARD = 6.0                                       # m/s down at the ground: a hard landing is 3, a parachute 5
LOW = 10.0                                       # m: nearer the ground than this the vehicle was at it
_CRASH = re.compile(r"\bcrash(ed)?\b", re.I)
_NOT_CRASH = re.compile(r"crash[ _-]?(dump|check (dis|en)abled)|no crash", re.I)
_HIT = re.compile(r"hit ground at ([\d.]+)\s*m/s", re.I)


def crash_message(events: Sequence[Dict]) -> Optional[Tuple[float, str]]:
    """the first message of the log that says the vehicle crashed: (its time, its text)"""
    for e in events:
        text = str(e.get("text") or "")
        hit = _HIT.search(text)                  # (a simulator says it of every landing, with the speed)
        if (hit and float(hit[1]) >= HARD) or (_CRASH.search(text) and not _NOT_CRASH.search(text)):
            return float(e["t"]), text
    return None


def floor_under(alt: np.ndarray, ground: Optional[np.ndarray]) -> np.ndarray:
    """the ground under each sample, in the altitude's own frame - by the one rule for it (ballistic.Floor); where nothing says how the two
    stand: level with the start"""
    a0 = float(alt[0])
    if ground is None or not np.isfinite(ground).any():
        return np.full(len(alt), a0)
    g = np.interp(np.arange(len(ground)), np.flatnonzero(np.isfinite(ground)), ground[np.isfinite(ground)])
    shift = Floor.shift_of(a0, float(g[0]))
    return np.full(len(alt), a0) if shift is None else g + shift


def the_end(t: np.ndarray, lat: np.ndarray, lon: np.ndarray, alt: Optional[np.ndarray], ground: Optional[np.ndarray] = None,
            events: Sequence[Dict] = ()) -> Optional[Dict[str, Any]]:
    """how the recording ended: {"kind": "impact" | "air" | "landed", "t", "lat", "lon", "up", "speed", "sink", "by"} or None (it never
    left the ground, no altitude, or it cannot be told)"""
    ok = np.isfinite(t) & np.isfinite(lat) & np.isfinite(lon) & (np.isfinite(alt) if alt is not None else True)
    ok[ok] = np.diff(t[ok], prepend=-np.inf) > 0
    if ok.sum() < 5:
        return None
    t, lat, lon = t[ok], lat[ok], lon[ok]
    said = crash_message(events)

    def row(kind: str, tq: float, by: str, **more: Any) -> Dict[str, Any]:
        return {"kind": kind, "t": float(tq), "lat": float(np.interp(tq, t, lat)), "lon": float(np.interp(tq, t, lon)), "by": by, **more}
    if alt is None:
        return row("impact", min(max(said[0], t[0]), t[-1]), "message", text=said[1]) if said else None
    alt = alt[ok]
    up = alt - floor_under(alt, ground[ok] if ground is not None else None)
    top = int(np.argmax(up))
    shaky = fast_noise(up)

    def rates(tq: float) -> Tuple[float, float]:
        """over the second before `tq` (at least two samples): the sink rate and the speed over the ground, m/s"""
        a = min(tq - 1.0, float(t[max(0, int(np.searchsorted(t, tq)) - 2)]))
        dt = tq - max(a, float(t[0]))
        if dt <= 0:
            return 0.0, 0.0
        y, x, h = (np.interp([tq - dt, tq], t, v) for v in (lat, lon, alt))
        if shaky > 0.3:                          # (two noisy heights a second apart are no sink rate: a line through some seconds)
            q = (t >= tq - 1.0 - 2 * min(shaky, 2.0)) & (t <= tq)
            if q.sum() >= 4:
                h = np.r_[0.0, np.polyfit(t[q] - tq, alt[q], 1)[0] * dt]
        return float(h[0] - h[1]) / dt, float(np.hypot((y[1] - y[0]) * 110540.0, (x[1] - x[0]) * 111320.0 * np.cos(np.radians(y[0])))) / dt
    if said:
        tq = min(max(said[0], float(t[0])), float(t[-1]))
        s, v = rates(tq)
        return row("impact", tq, "message", text=said[1], up=float(np.interp(tq, t, up)), sink=s, speed=v)
    if up[top] < LOW:
        return None
    # the ground: where it came to its lowest after the highest point, and what it did in the second before
    low = float(up[top:].min())
    k = top + int(np.argmax(up[top:] <= low + 1.0))
    if shaky > 0.1:
        # a height with noise lies under the ground now and then: its lowest is not the ground, and it came within a metre of that only long after it was
        # down - the ground is the middle of what lies about the lowest
        near = up[top:][up[top:] <= low + 1.0 + 4 * shaky]
        ground_ = float(np.median(near)) if len(near) >= 10 else low
        first = top + int(np.argmax(up[top:] <= low + 1.0 + 4 * shaky))
        k = first + int(np.argmax(up[first:] <= max(ground_, low) + 1.0))
    sink, speed = rates(float(t[k]))
    # stopped dead and still for a second: that is the ground, whatever the terrain says there (a simulation has a height of its own)
    after = t >= t[k]
    still = float(t[-1] - t[k]) >= 1.0 and np.ptp(alt[after]) < 2.0 and np.ptp(lat[after]) * 110540.0 < 2.0 and np.ptp(lon[after]) * 111320.0 < 2.0
    if still and sink >= HARD:
        return row("impact", float(t[k]), "sink", up=float(alt[k] - alt[0]), sink=sink, speed=speed)
    if low > max(LOW, sink):
        s, v = rates(float(t[-1]))
        return row("air", float(t[-1]), "end", up=float(alt[-1] - alt[0]), sink=s, speed=v) if np.hypot(s, v) >= 3.0 else None
    if low < -3 * LOW:
        return None                              # far under what is taken for the ground: that is not known here
    return row("impact" if sink >= HARD else "landed", float(t[k]), "sink", up=float(up[k]), sink=sink, speed=speed)


def points(track: Sequence[Tuple[np.ndarray, np.ndarray]], aims: Sequence[Dict[str, Any]], opts: Dict[str, float]) -> List[Dict[str, Any]]:
    """each point aimed at with what became of it. track: (t, lat), (t, lon) and maybe (t, alt); aims: {"id", "role", "lat", "lon",
    "alt"} with series. -> [{"id", "k", "lat", "lon", "state": "reached" | "missed" | "open", "pass", "t"}], a target: "state" by its miss"""
    out: List[Dict[str, Any]] = []
    tt = np.asarray(track[0][0], dtype=np.float64)
    if len(tt) < 2:
        return out
    for a in aims:
        la, lo, al = a["lat"], a["lon"], a.get("alt")
        if not len(la[0]):
            continue
        if a["role"] == "target":
            held = ch.held_points(la, lo, al)
            if len(held) > 60:
                continue                         # it moves: the pair's own closest moment says it
            for k, h in enumerate(held):
                for r in ch.path_check(track, [], [{**h, "name": ""}], opts)["targets"]:
                    out.append({"id": a["id"], "k": k + 1, "lat": h["lat"], "lon": h["lon"], "state": "reached" if r["status"] == "ok" else "missed",
                                "pass": r["miss"], "t": r["t"], "target": True})
            continue
        listed = cp.is_list(np.asarray(la[0], dtype=np.float64), (float(tt[0]), float(tt[-1])))
        if a["role"] != "waypoint" and not listed:
            continue                             # a command that moves with the vehicle is no point to reach
        mission = cp.mission_list(la, lo, al, a.get("seq"), a.get("cmd"), None) if listed else None
        held = [] if mission else ch.held_points(la, lo, al)
        if len(held) > 60:
            continue
        for g in ch.path_check(track, held, [], opts, mission)["legs"]:
            far = g.get("pass") is None or not np.isfinite(g["pass"])
            out.append({"id": a["id"], "k": g["k"], "lat": g["lat"], "lon": g["lon"], "pass": None if far else g["pass"], "t": g.get("tPass"),
                        "state": "reached" if g["reached"] else "open" if g.get("unfinished") else "missed"})
        if out and out[-1]["id"] == a["id"] and "target" not in out[-1]:
            out[-1]["last"] = True
    return out
