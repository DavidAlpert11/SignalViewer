"""
Analysis engine (phase 3): derived signals, FFT, X-Y alignment, state transitions.

Derived signals store their FORMULA (operation + source ids + parameters), not
just numbers. They are recomputed automatically when a source file is reloaded
or grows (live mode), and sessions save only the formula, never the arrays.
"""

import itertools
import re
import warnings
from dataclasses import dataclass, field
from contextvars import ContextVar
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.flightdata import FlightDataError, one as flight_number
from svcore.decimate import minmax_decimate, path_thin
from svcore.holes import holes, inside, rows_marked
from svcore.memcache import CACHE as MEMCACHE
from svcore.ops import (FilterError, apply_filter, compute_fft, compute_welch, cumulative_trapezoid, missing_stretches, moving_average,
                        nearest_indices, on_updates, uniform_samples)

# C3: the operations a missing-data policy (`params.nan`) applies to, and the policies. A recipe saved
# before 1.23 has no `nan` and is restored as "legacy" (its numbers unchanged); new ones get "propagate".
NAN_OPS = {"sum", "mean", "min", "max", "norm", "rmsof", "integral", "expr"}
NAN_POLICIES = ("propagate", "skip", "legacy", "bridge")

PER = {"h": 3600.0, "min": 60.0}       # NC2-F: an integral of a rate per hour / minute (its param "per"): lb/h -> lb
UNARY = {"derivative", "integral", "abs", "negate", "normalize", "smooth", "rms", "lowpass", "highpass", "affine"}
FORMULA = {"expr"}
BINARY = {"add", "sub", "mul", "div", "absdiff"}
MULTI = {"mean", "sum", "min", "max", "norm", "rmsof"}     # rmsof (TR19): RMS across the signals
FRAME = {"frame"}
VECSMOOTH = {"vecsmooth"}
RELATE = {"relate"}         # N7: two map objects compared (svcore/relate.py)
INS = {"ins"}               # IMU navigation: position / velocity from accelerometers + attitude (+ GPS) (svcore/ins.py)
NAVCHECK = {"navcheck"}     # N7: a navigation solution against itself and its IMU (svcore/navcheck.py)
MISSION = {"mission"}       # IN6: a path against the site file - its coverage (%) or clearance (m) over time (svcore/chain.py)
BALLISTIC = {"ballistic"}   # N16b: a recording that ends in the air continued to the ground (svcore/ballistic.py)
FLIGHT = {"flightdata"}     # FD-1: angle of attack, Mach, load factor... from a track and its attitude (svcore/flightdata.py)
VECTOR = {"vector"}         # ANC: two vectors (dot, cross, angle...), one vector (unit, d/dt), attitudes (svcore/vectors.py)
MESSAGES = {"messages"}     # MSG1: the messages of a byte stream, one quantity at their times (svcore/bytestream.py)
# C2 / C2b: the operations that align several sources (a state source held unless `params.hold: false`).
# A recipe saved before 1.23 has no `hold` and is restored with false (its numbers unchanged); new: true.    # Q102: a vector (2-3 components) smoothed over a window in seconds
PY = {"py"}                 # T31: the user's own Python operations (params: {"op": "file.py:fn", "args": {...}})
OPS = UNARY | BINARY | MULTI | FORMULA | FRAME | VECSMOOTH | PY | RELATE | MESSAGES | INS | NAVCHECK | BALLISTIC | FLIGHT | MISSION | VECTOR
HOLD_OPS = BINARY | MULTI | FORMULA
# 26.A3: the operations whose result depends on how samples are spaced in time - `params.sampling`
# "time" (filters across gaps / rate changes as in time; smooth / RMS windows in `seconds`) or "samples"
# (before 1.23; a recipe restored without `sampling` gets it, so its numbers stay what they were)
SAMPLING_OPS = {"lowpass", "highpass", "smooth", "rms"}
# set by app/pyops.py: runs an operation in the worker process (svcore does not import app)
PY_RUNNER: Optional[Callable[[str, List[Tuple[np.ndarray, np.ndarray]], Dict], Tuple[np.ndarray, np.ndarray]]] = None


class OpError(ValueError):
    pass


_DERIVED_SERIAL = itertools.count(1)



def _window_name(p: Dict) -> str:
    """A smooth / RMS window as it reads: "0.5 s" (26.A3), or a count of samples (saved before 1.23)."""
    if p.get("seconds") is not None and p.get("sampling") != "samples":
        return f"{float(p['seconds']):g} s"
    return str(p.get("window", 10))

@dataclass
class DerivedDef:
    name: str
    op: str
    sources: List[str]
    params: Dict = field(default_factory=dict)
    # (its values live in the shared memory cache, P2, keyed by name, serial and source versions)
    # F34: a new number for every definition and every forced recompute (a Python operation's
    # file saved again): part of the signal's version, so caches keyed by it (FFT, "discrete")
    # never hand a replaced signal of the same name and sources the numbers of the old one
    serial: int = field(default_factory=lambda: next(_DERIVED_SERIAL))
    # C3: what the last computation did about missing / infinite values (compute's report) - shown
    # with the signal so a result that skipped, bridged or lost values is marked, never silent
    report: Dict = field(default_factory=dict)

    def invalidate(self) -> None:
        self.serial = next(_DERIVED_SERIAL)          # a new key: the cached values are never handed out again

    def formula(self, short) -> str:
        n = [short(s) for s in self.sources]
        p = self.params
        return {
            "derivative": lambda: f"derivative({n[0]}{_upd_name(n, p)})",
            "integral": lambda: f"∫ {n[0]}{_upd_name(n, p)} dt" + ({"h": " (h)", "min": " (min)"}.get(str(p.get("per")), "")),
            "abs": lambda: f"|{n[0]}|",
            "negate": lambda: f"−{n[0]}",
            "normalize": lambda: f"norm01({n[0]})",
            "smooth": lambda: f"smooth({n[0]}, {_window_name(p)})",
            "rms": lambda: f"rms({n[0]}, {_window_name(p)})",
            "lowpass": lambda: f"lowpass({n[0]}, {p.get('cutoff')} Hz)",
            "highpass": lambda: f"highpass({n[0]}, {p.get('cutoff')} Hz)",
            "expr": lambda: str(p.get("text") or p.get("expr")),
            "affine": lambda: _affine_name(n[0], float(p.get("gain", 1) or 0), float(p.get("bias", 0) or 0)),
            "add": lambda: f"{n[0]} + {n[1]}",
            "sub": lambda: f"{n[0]} − {n[1]}",
            "mul": lambda: f"{n[0]} × {n[1]}",
            "div": lambda: f"{n[0]} ÷ {n[1]}",
            "absdiff": lambda: f"|{n[0]} − {n[1]}|",
            "mean": lambda: f"mean({', '.join(n)})",
            "sum": lambda: f"sum({', '.join(n)})",
            "min": lambda: f"min({', '.join(n)})",
            "max": lambda: f"max({', '.join(n)})",
            "norm": lambda: f"‖{', '.join(n)}‖",
            "rmsof": lambda: f"rms({', '.join(n)})",
            "frame": lambda: frame_name(n[:3], p),
            "vecsmooth": lambda: vecsmooth_name(n, p),
            "vector": lambda: _vector_name(n, p),
            "relate": lambda: _relate_name(n, p),
            "messages": lambda: _messages_name(n, p),
            "ins": lambda: _ins_name(n, p),
            "navcheck": lambda: f"{p.get('check', 'navcheck')}.{p.get('part', 'mag')}",
            "ballistic": lambda: _ballistic_name(n, p),
            "flightdata": lambda: f"{p.get('out', 'alpha')} ({n[0].rsplit('.', 1)[0]})",
            "mission": lambda: f"mission.{p.get('out', 'coverage')}",
            "py": lambda: _py_name(n, p),
        }[self.op]()


def _mission(signals: List[Tuple[np.ndarray, np.ndarray]], params: Dict) -> Tuple[np.ndarray, np.ndarray]:
    """IN6: the mission's coverage (% of the site's points seen so far) or clearance (m to the nearest body) on the
    track's samples - the same numbers the end-to-end check judges, as a signal to plot, cursor and compare"""
    from svcore import chain, site as st_
    roles = [str(r) for r in params.get("roles") or []]
    if len(roles) != len(signals) or "lat" not in roles or "lon" not in roles:
        raise OpError("A mission signal needs the track's latitude and longitude (and its roles) - make it again from End to end.")
    path = str(params.get("site") or "")
    try:
        site = st_.load(path) if path else None
        if params.get("models"):                         # placed by hand on the map (app/sites.py)
            site = st_.with_models(site, st_.clean({"models": params["models"]})["models"])
        if site is None:
            raise st_.SiteError("no site file and no models")
    except (OSError, st_.SiteError) as e:
        raise OpError(f"The site file {path!r} could not be read ({e}) - is it still beside the recording?") from None
    r = chain.mission_from(dict(zip(roles, signals)), site)
    out = str(params.get("out") or "coverage")
    t, y = (r.get("tCoverage"), r.get("yCoverage")) if out == "coverage" else (r.get("tClear"), r.get("yClear"))
    if t is None or y is None or not len(t):
        raise OpError("The site file has no " + ("points to inspect." if out == "coverage" else "bodies to keep away from."))
    return _f64(t), _f64(y)


def _relate_name(n: List[str], p: Dict) -> str:
    from svcore.relate import relate_name
    return relate_name(n, p)


def _vector_name(n: List[str], p: Dict) -> str:
    from svcore.vectors import vector_name
    return vector_name(n, p)


def _ballistic_name(n: List[str], p: Dict) -> str:
    from svcore.ballistic import ballistic_name
    return ballistic_name(n, p)


def _ins_name(n: List[str], p: Dict) -> str:
    from svcore.ins import ins_name
    return ins_name(n, p)


def _messages_name(n: List[str], p: Dict) -> str:
    from svcore.bytestream import messages_name
    return messages_name(n, p)


def _upd_name(n: List[str], p: Dict) -> str:
    """How a derivative / integral takes the updates: ", 10 Hz" or ", when FLAG"."""
    u = p.get("update") or {}
    if u.get("flag") and len(n) > 1:
        return f", when {n[1]}"
    if u.get("hz"):
        return f", {float(u['hz']):g} Hz"
    return ""


def _update_of(params: Dict, signals: List[Tuple[np.ndarray, np.ndarray]], t: np.ndarray):
    """A derivative / integral's updates (owner, 2026-11-03): {"hz": rate} or {"flag": true} with the
    flag the second source (on this signal's samples, nearest). None: every sample."""
    u = params.get("update") or {}
    if u.get("flag"):
        if len(signals) != 2:
            raise OpError("Choose the signal that is 1 when this one updates.")
        tf, yf = signals[1]
        return None, align_to(t, _f64(tf), _f64(yf), "nearest")
    if u.get("hz") is not None:
        hz = float(u["hz"] or 0)
        if not hz > 0:
            raise OpError("Enter the signal's rate, above 0 Hz.")
        return hz, None
    return None


def _py_name(n: List[str], p: Dict) -> str:
    """'despike(Speed, limit=3)': the function's name (not its file), the sources, the arguments."""
    fn = str(p.get("op", "py")).rsplit(":", 1)[-1]
    args = [f"{k}={v}" for k, v in (p.get("args") or {}).items()]
    return f"{fn}({', '.join(list(n) + args)})"


def _affine_name(name: str, k: float, c: float) -> str:
    g = "" if k == 1 else ("−" if k == -1 else f"{k:g}×")
    b = "" if c == 0 else (f" + {c:g}" if c > 0 else f" − {-c:g}")
    return f"{g}{name}{b}"


def _f64(a) -> np.ndarray:
    return np.asarray(a, dtype=np.float64)


def hold_to(t_base: np.ndarray, t_src: np.ndarray, y_src: np.ndarray) -> np.ndarray:
    """C2: a state signal (mode, gear, a text column) at the times t_base - the value IN FORCE (its last
    real sample at or before each time), never an interpolation or the nearest later sample: between
    STABILIZE=0 and ACRO=1 there is no 0.2, and a mode is not in force before it was entered. As
    `state_mask` and `decimate.hold_at`. Before the first sample: NaN."""
    ts = _f64(t_src)
    out = np.full(len(t_base), np.nan)
    if not len(ts):
        return out
    y = ffill_state(y_src)
    i = np.searchsorted(ts, _f64(t_base), side="right") - 1
    ok = i >= 0
    out[ok] = y[i[ok]]
    return out


# a recipe saved before holes were known (params.holes: false) keeps its numbers: read across them, as it was
_HOLES: ContextVar[bool] = ContextVar("holes", default=True)


def align_to(t_base: np.ndarray, t_src: np.ndarray, y_src: np.ndarray, method: str) -> np.ndarray:
    if method == "hold":
        return hold_to(t_base, t_src, y_src)
    y = _f64(y_src)[nearest_indices(t_src, t_base)] if method == "nearest" else np.interp(t_base, _f64(t_src), _f64(y_src), left=np.nan, right=np.nan)
    if not _HOLES.get():
        return y
    gone = inside(holes(t_src, y_src), t_base)                 # where the source was not measured there is nothing to put beside the others
    return np.where(gone, np.nan, y) if gone.any() else y


def _note_interpolated(rep: Optional[Dict], t: np.ndarray, ts: np.ndarray, k: int, method: str) -> None:
    """26.U6: a source read between its own samples (other sample times than the result's) - what a
    trust badge says: "values of N signals interpolated (linear / nearest)"."""
    if rep is None:
        return
    ts = np.asarray(ts)
    if len(ts) >= len(t) and np.array_equal(ts[np.searchsorted(ts, t[0]) if len(t) else 0:][:len(t)], t):
        return                                     # the result is on this source's own samples
    got = rep.setdefault("interpolated", {"method": method, "sources": []})
    if k < 0 or k not in got["sources"]:          # a formula's sources are not numbered here: each counts
        got["sources"].append(k if k >= 0 else len(got["sources"]))


def _aligner(params: Dict, states: Optional[Sequence[bool]], rep: Optional[Dict] = None):
    """align(t, ts, ys, k): source k onto t - held when it is a state signal (C2; `params.hold: false`
    keeps the alignment chosen for every source, as before 1.23), else the chosen alignment.
    rep (26.U6): notes the sources whose values were interpolated."""
    method = params.get("alignment", "linear")
    hold = params.get("hold", True) is not False

    def align(t: np.ndarray, ts: np.ndarray, ys: np.ndarray, k: int) -> np.ndarray:
        if hold and states is not None and k < len(states) and states[k]:
            return hold_to(t, ts, ys)
        _note_interpolated(rep, t, ts, k, method)
        return align_to(t, ts, ys, method)
    return align


def _held_base(signals: List[Tuple[np.ndarray, np.ndarray]], states: Optional[Sequence[bool]], params: Dict,
               no_overlap: str) -> Tuple[np.ndarray, int, int, int]:
    """AUTO-1, as svcore/formula.evaluate: the output time base of an operation on several sources - the samples of
    the first source that is not a held state (all states: the times any of them changes, few samples), inside the
    time they share, where a state lasts to the end of the sampled sources. Returns (t, base source or -1, i0, i1 into the base)."""
    hold = params.get("hold", True) is not False
    held = [hold and states is not None and k < len(states) and bool(states[k]) for k in range(len(signals))]
    sampled = [k for k in range(len(signals)) if not held[k]]
    if sampled:
        base = sampled[0]
        t_base = _f64(signals[base][0])
        t1 = min(float(signals[k][0][-1]) for k in sampled)
    else:
        base = -1
        t_base = np.unique(np.concatenate([_f64(s[0]) for s in signals]))
        t_base = t_base[np.isfinite(t_base)]
        # states only: no end of the run here - the time they share, as before (two files apart do not overlap)
        t1 = min(float(s[0][-1]) for s in signals)
    t0 = max(float(s[0][0]) for s in signals)
    if t1 <= t0:
        raise OpError(no_overlap)
    i0, i1 = int(np.searchsorted(t_base, t0, "left")), int(np.searchsorted(t_base, t1, "right"))
    return t_base[i0:i1], base, i0, i1


def nan_policy(params: Optional[Dict]) -> str:
    """C3: the missing-data policy of an operation; an unknown value is an error, not a guess."""
    v = (params or {}).get("nan", "propagate")
    if v not in NAN_POLICIES:
        raise OpError(f"Unknown missing-data choice \"{v}\": use propagate (a missing value stays missing), skip or bridge.")
    return str(v)


def bridge_gaps(signals: List[Tuple[np.ndarray, np.ndarray]], states: Optional[Sequence[bool]], rep: Dict) -> List[Tuple[np.ndarray, np.ndarray]]:
    """REV B1: "bridge" - each input's missing values inside its own record drawn as a straight line between the
    values on either side (a state's: the value before held); missing at a record's start or end stays missing.
    rep["bridged"]: the stretches bridged (said on the result, never silent)."""
    out, said = [], []
    for k, (ts, ys) in enumerate(signals):
        t, y = _f64(ts), _f64(ys)
        bad = ~np.isfinite(y)
        ok = np.flatnonzero(~bad)
        if not bad.any() or len(ok) < 2:
            out.append((ts, ys))
            continue
        inner = bad.copy()
        inner[:ok[0]] = False
        inner[ok[-1] + 1:] = False
        if not inner.any():
            out.append((ts, ys))
            continue
        y = y.copy()
        held = states is not None and k < len(states) and bool(states[k])
        if held:
            y[inner] = y[ok[np.searchsorted(ok, np.flatnonzero(inner)) - 1]]
        else:
            y[inner] = np.interp(t[inner], t[ok], y[ok])
        said += missing_stretches(t, np.where(inner, np.nan, 0.0))
        out.append((t, y))
    if said:
        rep["bridged"] = sorted(said)[:200]
        rep["nan"] = "bridge"
    return out


def wrap_period(wrap) -> Optional[float]:
    """L9: the period of an angle difference - "sub" with params.wrap 360 (degrees) or "2pi" (radians) gives
    A - B wrapped to ±half a period (359° - 1° = -2°, not 358°); absent: a plain difference (old sessions)."""
    if wrap in (360, "360", 360.0):
        return 360.0
    if wrap == "2pi":
        return float(2 * np.pi)
    if wrap not in (None, "", 0, False):
        raise OpError("wrap is 360 (degrees) or \"2pi\" (radians).")
    return None


def wrap_diff(d: np.ndarray, period: float) -> np.ndarray:
    """A difference of angles wrapped to -period/2 .. +period/2."""
    h = period / 2
    return (np.asarray(d, dtype=np.float64) + h) % period - h


ANGLE_OPS = {"derivative", "lowpass", "highpass", "smooth"}       # an angle that wraps is made continuous first (params.angle)


def _turns(angle) -> List[Optional[float]]:
    """params.angle: per source, the period of an angle that goes through its wrap in the recording (360, 2 pi), else None"""
    return [float(x) if x else None for x in angle] if isinstance(angle, (list, tuple)) else []


def wrap_like(y: np.ndarray, src: np.ndarray, period: float) -> np.ndarray:
    """A continuous angle back in the range its source is written in: 0 .. period, or +- period / 2"""
    lo = float(np.nanmin(src)) if np.isfinite(src).any() else 0.0
    return (y + period / 2) % period - period / 2 if lo < -0.02 * period else y % period


def compute(op: str, signals: List[Tuple[np.ndarray, np.ndarray]], params: Dict,
            states: Optional[Sequence[bool]] = None, report: Optional[Dict] = None) -> Tuple[np.ndarray, np.ndarray]:
    """`_compute`, with the recipe's own rule about a source's holes (params.holes) for everything that lines sources up."""
    was = _HOLES.set(_HOLES.get() and (params or {}).get("holes", True) is not False)
    try:
        return _compute(op, signals, params, states, report)
    finally:
        _HOLES.reset(was)


def _compute(op: str, signals: List[Tuple[np.ndarray, np.ndarray]], params: Dict,
             states: Optional[Sequence[bool]] = None, report: Optional[Dict] = None) -> Tuple[np.ndarray, np.ndarray]:
    """signals: [(time, data), ...] in source order. Returns (time, data). states: per source, whether
    it is a state signal (Store.is_state) - those are aligned with the value in force (C2).
    report (optional dict): filled with what was done about missing / infinite values (C3) - "nan"
    (the policy, when it mattered), "skipped" (samples where a missing input was left out),
    "missing" / "bridged" (an integral's stretches), "infinite" (formula values set to missing)."""
    params = params or {}
    policy = nan_policy(params) if op in NAN_OPS else "propagate"
    rep: Dict = {} if report is None else report
    if policy == "bridge":                            # the gaps drawn over first, then as "skip" (integ() bridges too)
        signals, policy = bridge_gaps(signals, states, rep), "skip"
    align = _aligner(params, states, rep)
    if op not in OPS:
        raise OpError(f"Unknown operation: {op}")
    if op == "py":
        if PY_RUNNER is None:
            raise OpError("Python operations are not available here.")
        if not signals:
            raise OpError("This operation needs at least one signal.")
        return PY_RUNNER(str(params.get("op", "")), signals, dict(params.get("args") or {}))
    if op == "expr":
        from svcore.formula import FormulaError, evaluate
        try:
            def falign(t, ts, ys):
                _note_interpolated(rep, t, ts, -1, params.get("alignment", "linear"))
                return align_to(t, ts, ys, params.get("alignment", "linear"))
            return evaluate(str(params.get("expr", "")), signals, falign,
                            holds=[bool(x) for x in states] if states is not None and params.get("hold", True) is not False else None,
                            nan=policy, report=rep, turns=_turns(params.get("angle")))
        except FormulaError as e:
            # RV11: a syntax error said on the text as typed (the expression sent has its names rewritten)
            from svcore.formula import syntax_message_for
            typed = str(params.get("text") or "")
            said = syntax_message_for(typed) if typed and ("Syntax error" in str(e) or "ends too early" in str(e)) else None
            raise OpError(said or str(e)) from None
    if op in UNARY:
        flagged = op in ("derivative", "integral") and (params.get("update") or {}).get("flag")
        if len(signals) != (2 if flagged else 1):
            raise OpError("Choose the signal that is 1 when this one updates." if flagged else "This operation needs exactly one signal.")
        t, y = _f64(signals[0][0]), _f64(signals[0][1])
        if len(t) < 2:
            raise OpError("The signal is too short.")
        turn = (_turns(params.get("angle")) or [None])[0] if op in ANGLE_OPS else None
        if turn:
            y = _unwrap(y, turn)
            rep["angle"] = "unwrapped"
        upd = _update_of(params, signals, t) if op in ("derivative", "integral") else None
        if upd is not None:
            hz, flag = upd
            try:
                return t, on_updates(t, y, op, hz, flag) / (PER.get(str(params.get("per")), 1.0) if op == "integral" else 1.0)
            except ValueError as e:
                raise OpError(str(e)) from None
        if op == "derivative":
            with np.errstate(divide="ignore", invalid="ignore"):
                r = np.gradient(y, t)
            r[~np.isfinite(r)] = np.nan
        elif op == "integral":
            r = cumulative_trapezoid(t, y, policy, rep) / PER.get(str(params.get("per")), 1.0)
            if rep.get("missing") or rep.get("bridged"):
                rep["nan"] = policy
        elif op == "abs":
            r = np.abs(y)
        elif op == "negate":
            r = -y
        elif op == "normalize":
            lo, hi = np.nanmin(y), np.nanmax(y)
            r = (y - lo) / (hi - lo) if hi > lo else np.zeros_like(y)
        elif op == "affine":
            r = y * float(params.get("gain", 1)) + float(params.get("bias", 0))
        elif op in ("smooth", "rms"):
            # 26.A3: a window in seconds (the same at any rate, never across a gap); in samples only as
            # saved before 1.23 (or given so)
            sec = params.get("seconds")
            if sec is not None and params.get("sampling") != "samples":
                if not float(sec) > 0:
                    raise OpError("Enter a window above 0 s.")
                r = (time_moving_average(t, y, float(sec)) if op == "smooth"
                     else np.sqrt(np.maximum(time_moving_average(t, y * y, float(sec)), 0)))
            elif op == "smooth":
                r = moving_average(y, int(params.get("window", 10)))
            else:
                r = np.sqrt(np.maximum(moving_average(y * y, int(params.get("window", 10))), 0))
        else:
            cutoff = float(params.get("cutoff") or 0)
            if cutoff <= 0:
                raise OpError("Enter a cut-off frequency above 0 Hz.")
            how: Dict[str, Any] = {}
            try:
                r = apply_filter(t, y, op, cutoff, sampling="samples" if params.get("sampling") == "samples" else "time", info=how)
            except FilterError as e:
                raise OpError(str(e)) from None
            if how.get("gaps") or how.get("resampled"):
                rep["filter"] = how                          # what a trust badge can say (26.U6)
        if turn and op in ("smooth", "lowpass"):
            r = wrap_like(r, _f64(signals[0][1]), turn)
        return t, _f64(r)

    if op in MULTI and any(_turns(params.get("angle"))):
        rep["angle"] = "wrapped"                                 # a mean of 359 and 1 is 180: said, not done behind the back
    if op == "frame":
        return _frame(signals, params, rep)

    if op == "vecsmooth":
        return _vecsmooth(signals, params)

    if op == "vector":
        return _vector(signals, params, rep)

    if op == "relate":
        from svcore.relate import relate
        return relate(signals, params, rep)

    if op == "ins":
        from svcore.ins import InsError, ins
        try:
            return ins(signals, params, rep)
        except InsError as e:
            raise OpError(str(e)) from None

    if op == "ballistic":
        from svcore.ballistic import BallisticError, ballistic
        try:
            return ballistic(signals, params, rep)
        except BallisticError as e:
            raise OpError(str(e)) from None

    if op == "flightdata":
        try:
            return flight_number(signals, params)
        except FlightDataError as e:
            raise OpError(str(e)) from None

    if op == "mission":
        return _mission(signals, params)

    if op == "navcheck":
        from svcore.navcheck import NavCheckError, residual
        try:
            g, parts = residual(str(params.get("check")), signals, params)
        except NavCheckError as e:
            raise OpError(str(e)) from None
        part = str(params.get("part", "mag"))
        if part not in parts:
            raise OpError(f"The {params.get('check')} check has no part {part!r}: use {', '.join(parts)}.")
        return g, parts[part]

    if op == "messages":
        from svcore.bytestream import StreamError, messages_signal
        try:
            return messages_signal(signals, params)
        except StreamError as e:
            raise OpError(str(e)) from None

    if op in BINARY:
        if len(signals) != 2:
            raise OpError("This operation needs exactly two signals.")
        (ta, ya), (tb, yb) = signals
        ta, ya = _f64(ta), _f64(ya)
        period = wrap_period(params.get("wrap")) if op == "sub" else None
        if period:                                    # L9: angles - B read between its samples the short way round
            yb = _unwrap(_f64(yb), period)
        t, base, i0, i1 = _held_base([(ta, ya), (tb, yb)], states, params, "The two signals do not overlap in time.")
        a = ya[i0:i1] if base == 0 else align(t, ta, ya, 0)
        b = _f64(yb)[i0:i1] if base == 1 else align(t, tb, yb, 1)
        with np.errstate(divide="ignore", invalid="ignore"):
            r = {"add": lambda: a + b, "sub": lambda: a - b, "mul": lambda: a * b,
                 "div": lambda: np.where(b != 0, a / np.where(b == 0, 1, b), np.nan),
                 "absdiff": lambda: np.abs(a - b)}[op]()
        if period:
            r = wrap_diff(r, period)
        return t, r

    if len(signals) < 2:
        raise OpError("Choose at least two signals.")
    t, base, i0, i1 = _held_base(signals, states, params, "The signals do not overlap in time.")
    stack = np.vstack([_f64(ys)[i0:i1] if k == base else align(t, ts, ys, k) for k, (ts, ys) in enumerate(signals)])
    if policy == "propagate":                         # C3: a missing input makes the sample missing
        with np.errstate(invalid="ignore"):
            r = {"mean": lambda: np.mean(stack, axis=0), "sum": lambda: np.sum(stack, axis=0),
                 "min": lambda: np.min(stack, axis=0), "max": lambda: np.max(stack, axis=0),
                 "norm": lambda: np.sqrt(np.sum(stack * stack, axis=0)),
                 "rmsof": lambda: np.sqrt(np.mean(stack * stack, axis=0))}[op]()
        return t, r
    # "skip" / "legacy": the missing inputs are left out (all missing: missing) - the rule before 1.23
    with np.errstate(invalid="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)          # all-NaN columns: NaN, said below
        r = {"mean": lambda: np.nanmean(stack, axis=0), "sum": lambda: np.nansum(stack, axis=0),
             "min": lambda: np.nanmin(stack, axis=0), "max": lambda: np.nanmax(stack, axis=0),
             "norm": lambda: np.sqrt(np.nansum(stack * stack, axis=0)),
             "rmsof": lambda: np.sqrt(np.nanmean(stack * stack, axis=0))}[op]()
    fin = np.isfinite(stack)
    if op in ("sum", "norm") and policy == "skip":    # nansum of nothing is 0: keep it missing (legacy: as it was)
        r = np.where(fin.any(axis=0), r, np.nan)
    skipped = int((~fin.all(axis=0) & fin.any(axis=0)).sum())
    if skipped:
        rep.update(nan=policy, skipped=skipped)
    return t, r


# -------------------------------------------------------------------------- frames
# Coordinate frames (flight logs). One derived signal = one output axis, so the three outputs of a
# conversion are three ordinary derived signals that share sources and differ only in
# params["axis"] - sessions, autosave and live recompute need nothing new.
#
# params["qty"] says WHAT is converted, because the maths differs:
#   "vector"   (default) velocity, acceleration, magnetic field... - a direction and a length, no
#              place. Converting is a rotation only: NED, ENU, body, ECEF.
#   "position" a place. LLA (lat, lon in degrees, height above the WGS84 ellipsoid in m), ECEF
#              (m from the Earth's centre) and NED / ENU (m from a reference point). Converting
#              moves the origin as well as rotating: ECEF -> NED subtracts the reference point
#              first; LLA <-> ECEF is the ellipsoid formula. Body is not a place.
# Sources: the three components in the "src" frame, then (vector only)
#   - when body is involved: the attitude (body -> NED, as PX4 / ArduPilot log it): roll, pitch,
#     yaw ("euler", aerospace order, params["unit"] "deg" (default) or "rad") or a Hamilton
#     w-first quaternion ("quat");
#   - when ECEF is involved: the vehicle's latitude and longitude (degrees), because "north" in
#     ECEF depends on where you are.
# Position to / from NED or ENU needs the reference point: params["ref"] "first" (the first sample
# with a valid position - only when the source is LLA or ECEF), "manual" with params ref_lat,
# ref_lon (degrees) and ref_alt (m above the ellipsoid), or "signals": three more sources (lat,
# lon, alt of something else - e.g. the GPS of the vehicle whose local track this is), whose first
# valid sample is the origin. "signals" is how a local XYZ track is put on the map (T17c).
VECTOR_FRAMES = ("ned", "enu", "body", "ecef")
POSITION_FRAMES = ("lla", "ecef", "ned", "enu")
AXES = {"ned": ("N", "E", "D"), "enu": ("E", "N", "U"), "body": ("X", "Y", "Z"),
        "ecef": ("X", "Y", "Z"), "lla": ("lat", "lon", "alt")}
WGS84_A = 6378137.0                    # m, semi-major axis
WGS84_F = 1 / 298.257223563
WGS84_E2 = WGS84_F * (2 - WGS84_F)     # first eccentricity squared


def frame_sources(params: Dict) -> int:
    """How many source signals a conversion needs: 3 components (+ attitude) (+ lat / lon)."""
    if params.get("qty") == "position":
        return 6 if params.get("ref") == "signals" else 3
    ends = (params.get("src"), params.get("dst"))
    return 3 + ((4 if params.get("att") == "quat" else 3) if "body" in ends else 0) + (2 if "ecef" in ends else 0)


def frame_name(n: List[str], p: Dict) -> str:
    src, dst = str(p.get("src", "")), str(p.get("dst", ""))
    lbl = AXES.get(dst, ("?", "?", "?"))[int(p.get("axis", 0)) % 3]
    pos = " pos" if p.get("qty") == "position" else ""
    return f"{lbl}{pos} {src.upper()}→{dst.upper()}({', '.join(n[:3])})"


def _unwrap(y: np.ndarray, period: float) -> np.ndarray:
    out = y.copy()
    ok = np.isfinite(y)
    out[ok] = np.unwrap(y[ok], period=period)
    return out


def _continuous_quat(q: np.ndarray) -> np.ndarray:
    """q and -q are the same attitude; flip signs so neighbours agree (else interpolating between
    two samples that straddle a flip passes through a non-rotation)."""
    flip = np.zeros(q.shape[1], dtype=bool)
    if q.shape[1] > 1:
        dots = np.einsum("ij,ij->j", q[:, 1:], q[:, :-1])
        flip[1:] = np.cumsum(np.nan_to_num(dots) < 0) % 2 == 1
    return np.where(flip, -q, q)


def _rotation(att: str, a: np.ndarray, unit: str) -> np.ndarray:
    """(3, 3, n) rotation matrices body -> NED from aligned attitude rows `a`."""
    if att == "quat":
        w, x, y, z = a / np.linalg.norm(a, axis=0)          # logs drift a little off unit length
        return np.array([
            [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])
    r, p, yw = np.radians(a) if unit != "rad" else a
    cr, sr, cp, sp, cy, sy = np.cos(r), np.sin(r), np.cos(p), np.sin(p), np.cos(yw), np.sin(yw)
    return np.array([                                       # Rz(yaw) . Ry(pitch) . Rx(roll)
        [cp * cy, sr * sp * cy - cr * sy, cr * sp * cy + sr * sy],
        [cp * sy, sr * sp * sy + cr * cy, cr * sp * sy - sr * cy],
        [-sp, sr * cp, cr * cp]])


def _ecef_to_ned(lat_deg, lon_deg) -> np.ndarray:
    """(3, 3[, n]) rotation ECEF -> NED at latitude / longitude (degrees)."""
    la, lo = np.radians(lat_deg), np.radians(lon_deg)
    sla, cla, slo, clo = np.sin(la), np.cos(la), np.sin(lo), np.cos(lo)
    z = np.zeros_like(la)
    return np.array([[-sla * clo, -sla * slo, cla],
                     [-slo, clo, z],
                     [-cla * clo, -cla * slo, -sla]])


def lla_to_ecef(lat_deg, lon_deg, alt):
    la, lo = np.radians(lat_deg), np.radians(lon_deg)
    n = WGS84_A / np.sqrt(1 - WGS84_E2 * np.sin(la) ** 2)    # prime-vertical radius
    return np.array([(n + alt) * np.cos(la) * np.cos(lo), (n + alt) * np.cos(la) * np.sin(lo),
                     (n * (1 - WGS84_E2) + alt) * np.sin(la)])


def ecef_to_lla(x, y, z):
    """Iterative inverse (sub-millimetre after a few rounds, stable at the poles)."""
    p = np.hypot(x, y)
    lat = np.arctan2(z, p * (1 - WGS84_E2))
    for _ in range(6):
        s = np.sin(lat)
        n = WGS84_A / np.sqrt(1 - WGS84_E2 * s * s)
        lat = np.arctan2(z + WGS84_E2 * n * s, p)
    s, c = np.sin(lat), np.cos(lat)
    alt = p * c + z * s - WGS84_A * np.sqrt(1 - WGS84_E2 * s * s)
    return np.degrees(lat), np.degrees(np.arctan2(y, x)), alt


def _swap(v: np.ndarray) -> np.ndarray:
    """NED <-> ENU (the same swap both ways)."""
    return np.vstack([v[1], v[0], -v[2]])


def _overlap(signals: List[Tuple[np.ndarray, np.ndarray]]) -> np.ndarray:
    """The first signal's samples inside the time all sources share - the output time base."""
    t_base = _f64(signals[0][0])
    t0, t1 = max(s[0][0] for s in signals), min(s[0][-1] for s in signals)
    if t1 <= t0:
        raise OpError("The signals do not overlap in time.")
    return t_base[np.searchsorted(t_base, t0, "left"):np.searchsorted(t_base, t1, "right")]


def _reference(params: Dict, ecef: np.ndarray, src: str, ref_sigs=None) -> Tuple[float, float, float]:
    """(lat, lon, alt) of the NED / ENU origin."""
    if params.get("ref") == "signals":
        (tla, la), (tlo, lo), (tal, al) = [(_f64(ts), _f64(ys)) for ts, ys in ref_sigs]
        m = np.vstack([la, align_to(tla, tlo, lo, "nearest"), align_to(tla, tal, al, "nearest")])
        ok = np.flatnonzero(np.isfinite(m).all(axis=0) & (tla >= max(tlo[0], tal[0])) & (tla <= min(tlo[-1], tal[-1])))
        if not len(ok):
            raise OpError("The reference latitude, longitude and altitude have no valid sample in common.")
        lat, lon, alt = (float(v) for v in m[:, ok[0]])
        if abs(lat) > 90:
            raise OpError("The reference latitude must be between -90 and 90 degrees.")
        return lat, lon, alt
    if params.get("ref", "first") == "manual":
        try:
            ref = (float(params["ref_lat"]), float(params["ref_lon"]), float(params["ref_alt"]))
        except (KeyError, TypeError, ValueError):
            raise OpError("Enter the reference point: latitude, longitude (degrees) and altitude (m).") from None
        if not all(np.isfinite(ref)) or abs(ref[0]) > 90:
            raise OpError("The reference latitude must be between -90 and 90 degrees.")
        return ref
    if src not in ("lla", "ecef"):
        raise OpError("A local position has no place on Earth by itself - enter the reference point (Manual).")
    ok = np.flatnonzero(np.isfinite(ecef).all(axis=0))
    if not len(ok):
        raise OpError("The position has no valid sample to use as the reference point.")
    lat, lon, alt = ecef_to_lla(*ecef[:, ok[0]])
    return float(lat), float(lon), float(alt)


def _frame_position(signals, params, t, how, rep: Optional[Dict] = None) -> np.ndarray:
    src, dst = params.get("src"), params.get("dst")
    if "body" in (src, dst):
        raise OpError("Body axes are not a place. To convert a body offset, choose Vector.")
    if src not in POSITION_FRAMES or dst not in POSITION_FRAMES:
        raise OpError("Choose the frames to convert from and to: LLA, ECEF, NED or ENU.")
    rows = [(_f64(ts), _f64(ys)) for ts, ys in signals[:3]]
    if src == "lla":                                        # longitude across +-180 must not sweep the globe
        rows[1] = (rows[1][0], _unwrap(rows[1][1], 360.0))
    v = np.vstack([align_to(t, ts, ys, how) for ts, ys in rows])
    local = ("ned", "enu")
    if src in local and dst in local:                       # same origin: a swap, no reference needed
        return _swap(v)
    if src == "enu":
        v = _swap(v)
    if src == "lla":
        ecef = lla_to_ecef(*v)
    elif src == "ecef":
        ecef = v
    else:
        ecef = None
    if src in local or dst in local:
        ref = _reference(params, ecef, src, signals[3:6])
        if rep is not None:                                 # the origin that was used, as numbers: a height counted twice is seen
            rep["origin"] = [round(ref[0], 7), round(ref[1], 7), round(ref[2], 3)]
        ref_ecef, R = lla_to_ecef(*ref), _ecef_to_ned(ref[0], ref[1])
        if ecef is None:                                    # NED (offset from ref) -> ECEF
            ecef = ref_ecef[:, None] + R.T @ v
    if dst == "ecef":
        return ecef
    if dst == "lla":
        lat, lon, alt = ecef_to_lla(*ecef)
        return np.vstack([lat, lon, alt])
    ned = R @ (ecef - ref_ecef[:, None])                    # position: move the origin, then rotate
    return _swap(ned) if dst == "enu" else ned


def _frame_vector(signals, params, t, how) -> np.ndarray:
    src, dst, att = params.get("src"), params.get("dst"), params.get("att", "euler")
    if "lla" in (src, dst):
        raise OpError("LLA is a position, not a direction. To convert a position, choose Position.")
    if src not in VECTOR_FRAMES or dst not in VECTOR_FRAMES:
        raise OpError("Choose the frames to convert from and to: NED, ENU, body or ECEF.")
    v = np.vstack([align_to(t, ts, ys, how) for ts, ys in signals[:3]])
    rest = list(signals[3:])
    R_nb: Optional[np.ndarray] = None       # set below when body / ECEF is involved, and only used then
    R_ne: Optional[np.ndarray] = None
    if "body" in (src, dst):
        n_att = 4 if att == "quat" else 3
        rows, rest = [(_f64(ts), _f64(ys)) for ts, ys in rest[:n_att]], rest[n_att:]
        unit = params.get("unit", "deg")
        if att == "quat":
            same_base = len({len(ts) for ts, _ in rows}) == 1        # one message: q[0..3] together
            q = _continuous_quat(np.vstack([ys for _, ys in rows])) if same_base else [ys for _, ys in rows]
            a = np.vstack([align_to(t, rows[k][0], q[k], how) for k in range(4)])
        else:                                               # unwrap so +179 -> -179 is not a 358 deg sweep
            full = 360.0 if unit != "rad" else 2 * np.pi
            a = np.vstack([align_to(t, ts, _unwrap(ys, full), how) for ts, ys in rows])
        R_nb = _rotation(att, a, unit)
        if params.get("rev"):                               # given reference -> body (as the "vector" op's)
            R_nb = np.transpose(R_nb, (1, 0, 2))
    if "ecef" in (src, dst):
        (tla, la), (tlo, lo) = [(_f64(ts), _f64(ys)) for ts, ys in rest[:2]]
        R_ne = _ecef_to_ned(align_to(t, tla, la, how), align_to(t, tlo, _unwrap(lo, 360.0), how))
    # everything goes through NED; a vector only rotates - no origin, no reference point
    if src == "enu":
        v = _swap(v)
    elif src == "body":
        assert R_nb is not None
        v = np.einsum("ijn,jn->in", R_nb, v)
    elif src == "ecef":
        assert R_ne is not None
        v = np.einsum("ijn,jn->in", R_ne, v)
    if dst == "enu":
        return _swap(v)
    if dst == "body":
        assert R_nb is not None
        return np.einsum("jin,jn->in", R_nb, v)
    if dst == "ecef":
        assert R_ne is not None
        return np.einsum("jin,jn->in", R_ne, v)
    return v


def _frame(signals: List[Tuple[np.ndarray, np.ndarray]], params: Dict, rep: Optional[Dict] = None) -> Tuple[np.ndarray, np.ndarray]:
    qty = params.get("qty", "vector")
    if qty not in ("vector", "position"):
        raise OpError("Choose what to convert: a vector (velocity, acceleration...) or a position.")
    src, dst = params.get("src"), params.get("dst")
    if src == dst:
        raise OpError("The two frames are the same - choose a different target frame.")
    axis = params.get("axis", 0)
    if axis not in (0, 1, 2):
        raise OpError("The output axis must be 0, 1 or 2.")
    if qty == "vector" and "body" in (src, dst) and params.get("att", "euler") not in ("euler", "quat"):
        raise OpError("Choose how the attitude is given: roll / pitch / yaw or a quaternion.")
    need = frame_sources(params)
    if qty == "vector" and not ({src, dst} <= set(VECTOR_FRAMES)):
        need = len(signals)                                 # let _frame_vector name the real problem
    if len(signals) != need:
        extra = [w for w, on in (("the attitude", "body" in (src, dst)),
                                 ("the latitude and longitude", "ecef" in (src, dst))) if on and qty == "vector"]
        raise OpError(f"This conversion needs {need} signals: the three components"
                      + (" and " + " and ".join(extra) if extra else "") + ".")
    t = _overlap(signals[:3] if qty == "position" else signals)   # a reference may be from another time
    how = params.get("alignment", "linear")
    v = _frame_position(signals, params, t, how, rep) if qty == "position" else _frame_vector(signals, params, t, how)
    return t, v[axis]


# ------------------------------------------------------------------- vectors and attitudes (ANC)
def _vector(signals: List[Tuple[np.ndarray, np.ndarray]], params: Dict, rep: Dict) -> Tuple[np.ndarray, np.ndarray]:
    """svcore/vectors.py on the samples of the first source inside the time all share (as Create signals' other
    operations on several signals: the others read between their samples, said on the result). One component per
    derived signal (params.axis). An attitude's angles are unwrapped and a quaternion made continuous before they are
    read between samples (as the "frame" op)."""
    from svcore import vectors as vec
    try:
        need = vec.sources_needed(params)
    except vec.VectorError as e:
        raise OpError(str(e)) from None
    if len(signals) != need:
        raise OpError(f"This vector operation needs {need} signals, in order (the first vector's X, Y, Z, then the "
                      f"second's or the attitude's); {len(signals)} were given.")
    axis = params.get("axis", 0)
    m = vec.out_count(params)
    if not isinstance(axis, int) or not 0 <= axis < m:
        raise OpError(f"The output component must be 0 to {m - 1}.")
    rows = [(_f64(ts), _f64(ys)) for ts, ys in signals]
    if any(len(ts) < 2 for ts, _ in rows):
        raise OpError("A signal of the vector has fewer than two samples.")
    fn = str(params.get("fn"))
    # which sources are an attitude, and in what form: unwrap / continuity before reading between samples
    spans: List[Tuple[int, str]] = []
    if fn in ("rotate", "eulerrates", "bodyrates") or (fn == "nogravity" and params.get("frame", "body") == "body"):
        spans = [(3, str(params.get("att") or "euler"))]
    elif fn in ("attconv", "attrates", "attcompose", "atterror", "attangle", "eulerdiff"):
        spans = [(0, str(params.get("att") or "euler"))]
        if fn not in ("attconv", "attrates"):
            spans.append((vec.att_count(spans[0][1]), str(params.get("att_b") or params.get("att") or "euler")))
    full = 2 * np.pi if params.get("unit") == "rad" else 360.0
    for start, form in spans:
        k = vec.att_count(form)
        if form == "euler":
            for i in range(start, start + k):
                rows[i] = (rows[i][0], _unwrap(rows[i][1], full))
        elif form == "quat" and len({len(rows[i][0]) for i in range(start, start + 4)}) == 1:
            q = _continuous_quat(np.vstack([rows[i][1] for i in range(start, start + 4)]))
            for i in range(4):
                rows[start + i] = (rows[start + i][0], q[i])
    t = _overlap(rows)
    how = str(params.get("alignment", "linear"))
    stack = []
    for k, (ts, ys) in enumerate(rows):
        if k:
            _note_interpolated(rep, t, ts, k, how)
        stack.append(ys[np.searchsorted(ts, t[0]):][:len(t)] if k == 0 else align_to(t, ts, ys, how))

    def scalar(op: str, tt: np.ndarray, y: np.ndarray) -> np.ndarray:
        return compute(op, [(tt, y)], {"nan": params.get("nan", "propagate")} if op == "integral" else {})[1]
    try:
        with np.errstate(invalid="ignore", divide="ignore"):
            out = vec.compute_vector(t, np.vstack(stack), params, scalar, rep)
    except vec.VectorError as e:
        raise OpError(str(e)) from None
    return t, np.asarray(out[axis], dtype=np.float64)


# ------------------------------------------------------------------- vector smoothing
# Q102 (owner, 2026-10-26): a noisy position or velocity smoothed as a whole - its 2-3 components
# on one time base, each a moving average over a window in SECONDS (the same smoothing whatever the
# sample rate), centred (no lag). As with "frame", one derived signal per component (params.axis).
# params["kind"] "lla": the sources are latitude, longitude (degrees) [, altitude]; the longitude
# is unwrapped first so a track across +-180 is not averaged through 0. A window never reaches
# across a gap in the data (a step over 10x the usual one): the two sides are smoothed apart.
# Angles (attitude) are not smoothed here - an average of angles or quaternions needs other maths.


def vecsmooth_name(n: List[str], p: Dict) -> str:
    axis = int(p.get("axis", 0) or 0)
    me = n[axis] if 0 <= axis < len(n) else "?"
    return f"smooth({me}, {float(p.get('window', 0) or 0):g} s)"


def time_moving_average(t: np.ndarray, y: np.ndarray, window: float) -> np.ndarray:
    """Centred moving average over `window` seconds: each sample is the mean of the valid samples
    within +-window/2 of it, inside its own stretch of data (gaps over 10x the usual step split the
    stretches). Missing samples stay missing."""
    t, y = _f64(t), _f64(y)
    out = np.full(len(y), np.nan)
    if len(y) == 0:
        return out
    d = np.diff(t)
    pos = d[d > 0]
    step = float(np.median(pos)) if len(pos) else 0.0
    cuts = np.flatnonzero(d > 10 * step) + 1 if step > 0 else np.array([], dtype=int)
    half = window / 2.0
    for a, b in zip(np.r_[0, cuts], np.r_[cuts, len(y)]):
        ts, ys = t[a:b], y[a:b]
        ok = np.isfinite(ys)
        if not ok.any():
            continue
        base = float(np.mean(ys[ok]))                       # centred values: no precision lost on
        vals = np.where(ok, ys - base, 0.0)                 # big numbers (ECEF ~6e6 m)
        cs = np.r_[0.0, np.cumsum(vals)]
        cc = np.r_[0, np.cumsum(ok)]
        eps = 1e-6 * step                                   # samples exactly at +-half count on both sides
        lo = np.searchsorted(ts, ts - half - eps, "left")
        hi = np.searchsorted(ts, ts + half + eps, "right")
        cnt = cc[hi] - cc[lo]
        with np.errstate(invalid="ignore", divide="ignore"):
            seg = (cs[hi] - cs[lo]) / cnt + base
        out[a:b] = np.where(ok & (cnt > 0), seg, np.nan)
    return out


def _vecsmooth(signals: List[Tuple[np.ndarray, np.ndarray]], params: Dict) -> Tuple[np.ndarray, np.ndarray]:
    kind = params.get("kind", "vector")
    if kind not in ("vector", "lla"):
        raise OpError("Choose what is smoothed: a vector (position or velocity components) or latitude / longitude.")
    if not 1 <= len(signals) <= 3 or (kind == "lla" and len(signals) < 2):
        raise OpError("Vector smoothing takes the 2 or 3 components of one vector"
                      + (" (latitude, longitude, and the altitude if there is one)." if kind == "lla" else "."))
    try:
        window = float(params.get("window") or 0)
    except (TypeError, ValueError):
        window = 0.0
    if not np.isfinite(window) or window <= 0:
        raise OpError("Enter a smoothing window above 0 seconds.")
    axis = params.get("axis", 0)
    if axis not in range(len(signals)):
        raise OpError(f"The output component must be 0 to {len(signals) - 1}.")
    rows = [(_f64(ts), _f64(ys)) for ts, ys in signals]
    if kind == "lla":
        rows[1] = (rows[1][0], _unwrap(rows[1][1], 360.0))
    t = _overlap(rows)
    y = align_to(t, rows[axis][0], rows[axis][1], params.get("alignment", "linear"))
    out = time_moving_average(t, y, window)
    if kind == "lla" and axis == 1:                          # back to -180..180
        out = (out + 180.0) % 360.0 - 180.0
    return t, out


# ----------------------------------------------------------------------------- FFT



def fft_for(sig_id: str, version, t: np.ndarray, y: np.ndarray, window: str,
            t0: Optional[float], t1: Optional[float], method: str = "fft",
            info: Optional[Dict[str, Any]] = None) -> Tuple[np.ndarray, np.ndarray]:
    """method: "fft" (magnitude of one FFT) or "welch" (averaged power spectral density).
    info, when given, is filled with how the samples were put on an even grid (ops.uniform_samples):
    resampled, fs, gaps, gapTime - so the plot can say that a gap was bridged."""
    key = ("fft", sig_id, version, window, t0, t1, method)
    hit = MEMCACHE.get(key)                      # P2: the shared memory cache (bounded in bytes)
    if hit is not None:
        if info is not None:
            info.update(hit[2])
        return hit[0], hit[1]
    if t0 is not None and t1 is not None:
        i0, i1 = np.searchsorted(t, min(t0, t1), "left"), np.searchsorted(t, max(t0, t1), "right")
        t, y = t[i0:i1], y[i0:i1]
    how: Dict[str, Any] = {}
    if len(t) < 16:
        f, m = np.array([]), np.array([])
    else:
        f, m = burst_spectrum(_f64(t), _f64(y), window, method, how)
    # an older version of the same signal (live mode: every update) is never needed again
    MEMCACHE.drop(lambda k: k[0] == "fft" and k[1] == sig_id and k[2] != version)
    MEMCACHE.put(key, (f, m, how), "fft")
    if info is not None:
        info.update(how)
    return f, m


def burst_spectrum(t: np.ndarray, y: np.ndarray, window: str, method: str, how: Dict[str, Any]) -> Tuple[np.ndarray, np.ndarray]:
    """A spectrum, also of a signal recorded in bursts with long pauses between them (ArduPilot's
    IMU batch sampler: 1024 samples at 2 kHz every second or so). Bridging such pauses (A1) puts more
    time on the grid than there are samples and smears the peaks: there, each burst's spectrum is
    taken alone and the spectra are averaged - what ArduPilot's Filter Review does."""
    fn = compute_welch if method == "welch" else compute_fft
    ok = np.isfinite(t) & np.isfinite(y)
    tt, yy = t[ok], y[ok]
    if len(tt) > 128:
        d = np.diff(tt)
        pos = d[d > 0]
        med = float(np.median(pos)) if len(pos) else 0.0
        if med > 0:
            br = np.flatnonzero(d > 5 * med) + 1
            segs = [s_ for s_ in np.split(np.arange(len(tt)), br) if len(s_) >= 64]
            data_time = sum(float(tt[s_[-1]] - tt[s_[0]]) for s_ in segs)
            gap_time = float(np.sum(d[d > 5 * med]))
            if len(segs) >= 2 and gap_time >= 0.5 * data_time:
                n = min(len(s_) for s_ in segs)
                f0: Optional[np.ndarray] = None
                acc: Optional[np.ndarray] = None
                k = 0
                for s_ in segs:
                    f, m = fn(tt[s_[:n]], yy[s_[:n]], window, None)
                    if not len(f):
                        continue
                    if f0 is None:
                        f0, acc = f, np.zeros_like(m, dtype=np.float64)
                    acc = acc + (m if len(f) == len(f0) else np.interp(f0, f, m))   # type: ignore[operator]
                    k += 1
                if f0 is not None and acc is not None and k >= 2:
                    how.update({"resampled": False, "fs": float(1.0 / med), "gaps": 0, "gapTime": 0.0, "bursts": k})
                    return f0, acc / k
    return fn(t, y, window, how)


def fft_display(freqs: np.ndarray, mags: np.ndarray, points: int) -> Tuple[np.ndarray, np.ndarray, Optional[float]]:
    """Decimated spectrum and its peak frequency (None when nothing is finite)."""
    ok = np.isfinite(mags) if len(mags) else np.zeros(0, bool)
    peak = float(freqs[int(np.nanargmax(np.where(ok, mags, -np.inf)))]) if ok.any() else None
    fx, fy = minmax_decimate(freqs, mags, points) if len(freqs) > points else (freqs, mags)
    return fx, fy, peak


# ------------------------------------------------------------------------------ X-Y

def xy_pair(tx, x, ty, y, method: str, t0=None, t1=None, points: int = 16000, with_t: bool = False):
    """Y aligned onto X's sample times over the overlap (optionally a time window).
    with_t: also the time of each point (the timeline draws an X-Y plot / map up to a time)."""
    tx = _f64(tx)
    lo, hi = max(tx[0], ty[0]), min(tx[-1], ty[-1])
    if t0 is not None and t1 is not None:
        lo, hi = max(lo, min(t0, t1)), min(hi, max(t0, t1))
    if hi <= lo:
        return (np.array([]), np.array([]), np.array([])) if with_t else (np.array([]), np.array([]))
    i0, i1 = np.searchsorted(tx, lo, "left"), np.searchsorted(tx, hi, "right")
    ts, xs = _f64(tx[i0:i1]), _f64(x[i0:i1])
    ys = align_to(ts, ty, y, method)
    if len(ts) > points > 0:           # every excursion of X or Y kept (CLAUDE.md: no point left out of a picture)
        idx = path_thin([xs, ys], points)
        ts, xs, ys = ts[idx], xs[idx], ys[idx]
    hs = holes(tx, x)                  # X itself was not measured there: the path stops
    ts, (xs, ys), _ = rows_marked(ts, (xs, ys), hs[(hs[:, 0] >= lo) & (hs[:, 1] <= hi)])
    return (_f64(xs), ys, _f64(ts)) if with_t else (_f64(xs), ys)


# --------------------------------------------------------------------------- states

# FI 11: a few whole-number levels read as a state (a gear, a mode number) - unless the name says it is a measurement:
# a physical unit beside it (a temperature in whole degrees [degC], an altitude in metres [m]) or a measured quantity's
# word (temp, alt, pressure...). A state's own word (mode, gear, status...) keeps it a state whatever else it says.
STATE_WORDS = {"mode", "modes", "state", "status", "stat", "gear", "flag", "flags", "fix", "phase", "stage", "step", "fault",
               "faults", "error", "err", "id", "type", "kind", "sel", "select", "switch", "page", "mux", "armed", "arm", "enum",
               "event", "ev", "bool", "on", "off", "valid", "health", "lock", "locked", "active", "enabled", "enable"}
MEASURE_WORDS = {"temp", "temperature", "egt", "cht", "alt", "altitude", "height", "hgt", "depth", "press", "pressure", "baro",
                 "volt", "voltage", "vcc", "current", "curr", "amps", "speed", "spd", "rpm", "vel", "velocity", "dist",
                 "distance", "range", "flow", "power", "torque", "force", "load", "angle", "heading", "hdg", "lat", "lon",
                 "humidity", "rh", "freq", "frequency", "weight", "mass", "thrust", "throttle", "level", "length", "width"}
STATE_UNITS = {"", "-", "1", "#", "n", "enum", "bool", "flag", "flags", "state", "mode", "id", "code", "count"}


def named_as_measurement(name: str) -> bool:
    """A name that says its values are a measurement, not a state's codes (see STATE_WORDS / MEASURE_WORDS)."""
    unit = re.search(r" \[([^\]]*)\]$", name)
    bare = name[:unit.start()] if unit else name
    leaf = bare[bare.rfind(".") + 1:]
    words = {w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", leaf)}
    if words & STATE_WORDS:
        return False
    return bool(unit and unit.group(1).strip().lower() not in STATE_UNITS) or bool(words & MEASURE_WORDS)


def is_discrete(y: np.ndarray, max_levels: int = 12, name: str = "") -> bool:
    if name and named_as_measurement(name):
        return False
    n = len(y)
    if n < 4:
        return False
    sample = _f64(y[:: max(1, n // 200_000)])
    sample = sample[np.isfinite(sample)]
    if not len(sample) or not np.all(np.mod(sample, 1) == 0):
        return False
    return len(np.unique(sample)) <= max_levels and len(np.unique(sample)) > 1


def transitions(t: np.ndarray, y: np.ndarray, x0=None, x1=None, cap: int = 4000, bins: int = 1500):
    """State changes in [x0, x1] -> (points, collapsed, end).
    points = [(time, new value)]; value None starts a stretch with too many changes to draw one
    by one (more than one change per 1/bins of the window: drawn hatched, zoom in for detail).
    `end` is the last sample time, where the last state stops."""
    i0 = 0 if x0 is None else max(0, int(np.searchsorted(t, x0, "left")) - 1)
    i1 = len(t) if x1 is None else min(len(t), int(np.searchsorted(t, x1, "right")) + 1)
    # a sparse state column (blank cells between values): the state in force at the window start
    # is the last REAL value before it
    if 0 < i0 < len(y) and not np.isfinite(y[i0]):
        look = max(0, i0 - 1_000_000)
        back = np.flatnonzero(np.isfinite(_f64(y[look:i0])))
        if len(back):
            i0 = look + int(back[-1])
    yy = _f64(y[i0:i1])
    tt = _f64(t[i0:i1])
    ok = np.isfinite(yy)
    tt, yy = tt[ok], yy[ok]
    if not len(yy):
        return [], False, None
    idx = np.flatnonzero(np.diff(yy) != 0) + 1
    end = float(tt[-1])
    if len(idx) <= cap:
        return [(float(tt[0]), float(yy[0]))] + [(float(tt[i]), float(yy[i])) for i in idx], False, end
    lo, hi = float(tt[0]), float(tt[-1])
    w = (hi - lo) / bins or 1.0
    b = np.clip(((tt[idx] - lo) / w).astype(np.int64), 0, bins - 1)
    cnt = np.bincount(b, minlength=bins)
    first = np.searchsorted(b, np.arange(bins), "left")
    pts: List[Tuple[float, Optional[float]]] = [(lo, float(yy[0]))]     # None: a hatched (busy) stretch starts
    in_busy = False
    for k in np.flatnonzero(cnt).tolist():
        busy = cnt[k] >= 2
        if busy and not in_busy:
            pts.append((lo + k * w, None))
            in_busy = True
        if busy:
            if not (k + 1 < bins and cnt[k + 1] >= 2):
                last = idx[first[k] + cnt[k] - 1]
                pts.append((lo + (k + 1) * w, float(yy[last])))
                in_busy = False
        else:
            i = idx[first[k]]
            pts.append((float(tt[i]), float(yy[i])))
    return pts, True, end


def ffill_state(y: np.ndarray) -> np.ndarray:
    """A state signal with blank (NaN) samples -> every sample holds the last real value."""
    y = _f64(y).copy()
    bad = ~np.isfinite(y)
    if bad.any():
        idx = np.where(~bad, np.arange(len(y)), 0)
        np.maximum.accumulate(idx, out=idx)
        y = y[idx]                    # before the first real value: stays NaN (y[0] is NaN then)
    return y


def state_mask(t: np.ndarray, st: np.ndarray, sy: np.ndarray, values) -> np.ndarray:
    """For each time in t: is the state in force (last sample of (st, sy) at or before it) one of values?"""
    if not len(st):
        return np.zeros(len(t), dtype=bool)
    sy = ffill_state(sy)
    i = np.searchsorted(st, t, side="right") - 1
    ok = i >= 0
    out = np.zeros(len(t), dtype=bool)
    out[ok] = np.isin(sy[i[ok]], np.asarray(values, dtype=np.float64))
    return out


def spectrogram(t: np.ndarray, y: np.ndarray, x0=None, x1=None, nfft: int = 1024, width: int = 800,
                height: int = 300, fmax: Optional[float] = None):
    """Spectrogram of a signal over [x0, x1]: power in dB on a (frequency x time) grid of about
    height x width cells, quantised to 0..255 between a low and a high percentile (the colour scale).
    Non-uniform sampling is resampled onto the median sample interval first."""
    from scipy.signal import spectrogram as sp_spec
    t = _f64(t)
    i0 = 0 if x0 is None else int(np.searchsorted(t, x0, "left"))
    i1 = len(t) if x1 is None else int(np.searchsorted(t, x1, "right"))
    tt, yy = t[i0:i1], _f64(y[i0:i1])
    if int(np.isfinite(yy).sum()) < 64:
        raise ValueError("Too few samples in view for a spectrogram - zoom out.")
    t_first = float(tt[np.isfinite(tt) & np.isfinite(yy)][0])
    dt, yy, _ = uniform_samples(tt, yy)              # same even grid as the FFT (A1)
    if not dt > 0:
        raise ValueError("The signal has no usable sample interval.")
    tt = t_first + np.arange(len(yy)) * dt
    fs = 1.0 / dt
    nfft = int(min(nfft, max(64, 2 ** int(np.log2(len(yy) // 4 or 64)))))
    hop = max(1, (len(yy) - nfft) // max(1, width))
    nover = max(0, nfft - hop) if hop < nfft else 0
    f, ts, sxx = sp_spec(yy - np.mean(yy), fs=fs, window="hann", nperseg=nfft, noverlap=nover, scaling="density", mode="psd")
    if fmax:
        keep = f <= fmax
        f, sxx = f[keep], sxx[keep]
    if len(ts) > width * 1.5:                                   # many columns: keep the maximum per pixel
        k = int(np.ceil(len(ts) / width))
        m = (len(ts) // k) * k
        sxx = sxx[:, :m].reshape(len(f), -1, k).max(axis=2)
        ts = ts[:m].reshape(-1, k).mean(axis=1)
    if len(f) > height:                                         # many rows: the maximum per pixel row
        k = int(np.ceil(len(f) / height))
        m = (len(f) // k) * k
        sxx = sxx[:m].reshape(-1, k, sxx.shape[1]).max(axis=1)
        f = f[:m].reshape(-1, k).mean(axis=1)
    db = 10 * np.log10(np.maximum(sxx, 1e-30))
    lo, hi = np.percentile(db, 5), np.percentile(db, 99.7)
    if hi - lo < 1:
        hi = lo + 1
    q = np.clip((db - lo) / (hi - lo) * 255, 0, 255).astype(np.uint8)
    return {"f": f, "t": ts + tt[0], "img": q, "dbLo": float(lo), "dbHi": float(hi), "fs": fs, "nfft": nfft,
            "df": float(fs / nfft), "dt": float(hop * dt)}
