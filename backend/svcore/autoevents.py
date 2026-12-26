"""N8 (owner, 2026-12-08: "can the app add by itself the mode changes, a dramatic change in a command, an exceedance or a
large navigation error"): the events a recording's names and values give without anyone marking them -

    tracking    a response not following its command (reportparts.poor_tracking; "inactive" where the loop is likely not
                in control - another mode, a frozen command)
    states      each change of a state signal (a text column, a flight mode written as numbers with names)
    commands    a command that jumps by more than `cmd_step` of its span (within 0.5 s) - a new target
    naverr      a navigation solution more than `nav_err` metres from the truth of its platform, for 1 s or more
    navcheck    a navigation solution not agreeing with itself or its IMU (svcore/navcheck.py)

Each is computed on all the data; only the events go back. Pure numpy, no app imports (the route reads the signals)."""
from __future__ import annotations

from typing import Callable, Dict, List, Sequence, Tuple

import numpy as np

from svcore import navcheck as nc
from svcore.loop_usual import own_spans
from svcore.reportparts import poor_tracking, span

Series = Tuple[np.ndarray, np.ndarray]
Reader = Callable[[str], Series]
MAX_PER_SIGNAL = 200          # a chattering state / command: the first 200 changes (said in the result)


def _f(x) -> np.ndarray:
    return np.asarray(x, dtype=np.float64)


def state_changes(t, y) -> Tuple[List[Dict], bool]:
    """every change of value of a state signal: t, from, to (codes) - and whether the list was cut"""
    t, y = _f(t), _f(y)
    ok = np.isfinite(y)
    t, y = t[ok], y[ok]
    ch = np.flatnonzero(np.diff(y) != 0) + 1
    out = [{"t": float(t[i]), "from": float(y[i - 1]), "to": float(y[i])} for i in ch[:MAX_PER_SIGNAL]]
    return out, len(ch) > MAX_PER_SIGNAL


def command_steps(t, y, frac: float = 0.25, within: float = 0.5) -> Tuple[List[Dict], bool]:
    """where a command moves by more than `frac` of its span within `within` seconds: t (its first sample away from where it stood -
    the moment the plot shows; a step was said up to `within` before it), from, to - one per move (a ramp counts once)"""
    t, y = _f(t), _f(y)
    ok = np.isfinite(y)
    t, y = t[ok], y[ok]
    if len(t) < 3:
        return [], False
    thr = frac * span(y)
    j = np.searchsorted(t, t + within, "right") - 1
    jump = np.abs(y[j] - y) > thr
    out: List[Dict] = []
    i, n = 0, len(t)
    while i < n:
        if not jump[i]:
            i += 1
            continue
        a = i
        while i < n and jump[i]:
            i += 1
        b = min(n - 1, j[i - 1])
        at = a + int(np.argmax(np.abs(y[a:b + 1] - y[a]) > 0.05 * abs(y[b] - y[a]))) if y[b] != y[a] else a
        out.append({"t": float(t[at]), "from": float(y[a]), "to": float(y[b])})
        if len(out) > MAX_PER_SIGNAL:
            return out[:MAX_PER_SIGNAL], True
    return out, False


def nav_error(truth: Sequence[Series], nav: Sequence[Series], thr_m: float = 10.0, min_s: float = 1.0) -> Dict:
    """the distance (3-D, metres) between a navigation solution and its truth on the truth's samples: rms, max and the
    stretches over `thr_m`"""
    lat_t, lon_t = _f(truth[0][1]), _f(truth[1][1])
    g = _f(truth[0][0])
    on = lambda s: np.interp(g, _f(s[0]), _f(s[1]), left=np.nan, right=np.nan)       # noqa: E731
    lat_n, lon_n = on(nav[0]), on(nav[1])
    lat0 = float(np.nanmedian(lat_t))
    dn, de = nc.metres(lat_n - lat_t, lon_n - lon_t, lat0)
    dd = (on(nav[2]) - _f(truth[2][1])) if len(truth) > 2 and len(nav) > 2 else np.zeros(len(g))
    d = np.sqrt(dn ** 2 + de ** 2 + np.nan_to_num(dd) ** 2)
    ok = d[np.isfinite(d)]
    return {"rms": float(np.sqrt(np.mean(ok ** 2))) if len(ok) else None, "max": float(ok.max()) if len(ok) else None,
            "threshold": thr_m, "spans": nc.stretches(g, d, thr_m, min_s)}


def collect(read: Reader, req: Dict) -> Dict:
    """The events of one request (the route's body): pairs [[command, response]], modes {t, labels} or modeId,
    states [ids], commands [ids], truthnav [{truth: [3 ids], nav: [3 ids], name}], navcheck [{check, ids, params, name}],
    opts {trkFrac (%), trkMin (s), trkDelay (s), inactive (bool), cmdStep (%), navErr (m), posvel, velimu, gyroatt}."""
    o = req.get("opts") or {}
    out: Dict = {"tracking": [], "states": [], "commands": [], "naverr": [], "navcheck": [], "cut": []}
    modes = None
    if req.get("modes"):
        modes = (_f(req["modes"]["t"]), [str(x) for x in req["modes"]["labels"]])
    elif req.get("modeId"):
        mt, my = read(req["modeId"])
        ok = np.isfinite(_f(my))
        modes = (_f(mt)[ok], [str(int(v)) if float(v).is_integer() else str(v) for v in _f(my)[ok]])
    for sp, ms in (req.get("pairs") or [])[:200]:
        try:
            r = poor_tracking(read(sp), read(ms), ms.split("/", 1)[-1], bool(req.get("stateIds") and sp in req["stateIds"]),
                              float(o.get("trkFrac", 10)) / 100, float(o.get("trkMin", 0.5)), max_delay=float(o.get("trkDelay", 1.0)),
                              modes=modes if o.get("inactive", True) else None, frozen=bool(o.get("inactive", True)))
            # with no limit of the person's own: only where the loop did what it does not usually do in this recording
            if not r.get("error") and all(float(o.get(k, v)) == v for k, v in (("trkFrac", 10), ("trkMin", 0.5), ("trkDelay", 1.0))):
                r["spans"] = own_spans(read(sp), read(ms), ms.split("/", 1)[-1], bool(req.get("stateIds") and sp in req["stateIds"]), r["spans"], modes)[0]
        except Exception as e:                                    # one pair that cannot be read does not stop the rest
            r = {"error": str(e), "spans": []}
        out["tracking"].append({"setpoint": sp, "measured": ms, **{k: v for k, v in r.items() if k != "period"}})
    for sid in (req.get("states") or [])[:50]:
        ch, cut = state_changes(*read(sid))
        out["states"].append({"sig": sid, "changes": ch})
        if cut:
            out["cut"].append(sid)
    for sid in (req.get("commands") or [])[:100]:
        st, cut = command_steps(*read(sid), frac=float(o.get("cmdStep", 25)) / 100)
        out["commands"].append({"sig": sid, "steps": st})
        if cut:
            out["cut"].append(sid)
    for p in (req.get("truthnav") or [])[:20]:
        try:
            r = nav_error([read(s) for s in p["truth"]], [read(s) for s in p["nav"]], float(o.get("navErr", 10)))
        except Exception as e:
            r = {"error": str(e), "spans": []}
        out["naverr"].append({"name": p.get("name", ""), **r})
    for c in (req.get("navcheck") or [])[:20]:
        try:
            r = nc.check(c["check"], [read(s) for s in c["ids"]], c.get("params") or {}, o.get(c["check"]))
        except Exception as e:
            r = {"check": c.get("check"), "error": str(e), "spans": []}
        out["navcheck"].append({"name": c.get("name", ""), **r})
    return out
