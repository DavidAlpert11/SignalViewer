"""How a response of an open recording followed its command - worked out in one place for Checks, the report's parts and whoever asks:
over the time the vehicle worked, in the command's unit, and the steps of the modes the loop was not in control in left out
(svcore/reportparts.tracking; the stages' tables of svcore/chain.py read the same functions over the same stretch)."""
from collections import OrderedDict
from typing import Any, Dict, Optional, Tuple

import numpy as np


def run_modes(store, rid: str) -> Optional[Tuple[np.ndarray, list]]:
    """The recording's mode over time: (times, names); None: it records none."""
    from app.reportparts import state_signals
    sid = next(iter(state_signals(store, [rid])), None)
    if not sid:
        return None
    t, y = (np.asarray(v, dtype=np.float64) for v in store.signal(sid))
    lab, ok = store.labels(sid) or {}, np.isfinite(y)
    return t[ok], [lab.get(int(v), str(int(v)) if float(v).is_integer() else str(v)) for v in y[ok]]


_KEPT: "OrderedDict[Any, Dict[str, Any]]" = OrderedDict()     # Checks, the line over the plots, the report's parts ask for the same pair
SMALL = 400_000             # samples of a pair whose error over time is kept with its numbers


def _key(store, setpoint: str, measured: str, tol: Optional[float]) -> Tuple:
    rid = measured.split("/", 1)[0]
    return id(store), store.data_key(rid), float(store.get(rid).run.time_offset or 0.0), setpoint, measured, tol


def numbers(store, setpoint: str, measured: str) -> Dict[str, Any]:
    """`tracked` without its series: a long pair's numbers are not worked out again for them."""
    got = _KEPT.get(_key(store, setpoint, measured, None))
    return {k: v for k, v in (got or tracked(store, setpoint, measured)).items() if k not in ("e", "ms")}


def tracked(store, setpoint: str, measured: str, tol: Optional[float] = None) -> Dict[str, Any]:
    """`_track`, worked out once for a recording as it is read now (its edits, its units, its place in time)."""
    key = _key(store, setpoint, measured, tol)
    got = _KEPT.get(key)
    if got is None or "error" not in got and "e" not in got:
        got = _track(store, setpoint, measured, tol)
        _KEPT[key] = got if int(got.get("samples") or 0) <= SMALL else {k: v for k, v in got.items() if k not in ("e", "ms")}
        while len(_KEPT) > 64:
            _KEPT.popitem(last=False)
    return dict(got)


def _track(store, setpoint: str, measured: str, tol: Optional[float] = None) -> Dict[str, Any]:
    """reportparts.tracking with `window` (app/validity.py), `units` (what was done with them) and `ms` (the response in its command's unit, where it was converted)."""
    from app.validity import active_window, clip
    from svcore import reportparts as rp
    rid, name = measured.split("/", 1)
    w = active_window(store, rid)                        # TM2 (spec A6): judged only while the vehicle worked
    ms, um = rp.in_command_unit(setpoint, measured, clip(store.signal(measured), w))
    sp, state = clip(store.signal(setpoint), w), store.is_state(setpoint)
    r = rp.tracking(sp, ms, name, tol, state)
    modes = run_modes(store, rid) if r.get("steps") else None
    if modes:
        pt = rp.poor_tracking(sp, ms, name, state, modes=modes, frozen=True)
        off = rp.out_of_control(modes, [m["mode"] for m in pt.get("modes", []) if m.get("inactive")])
        if off:
            r = rp.tracking(sp, ms, name, tol, state, off)
    r["window"], r["units"] = w, um
    if um["how"] == "converted":
        r["ms"] = ms
    return r
