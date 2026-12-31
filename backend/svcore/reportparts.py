"""RE2: the numbers behind the report's automatic parts - pure functions over arrays (no Store), so they are tested
alone and the app, the command line and a script give the same answers. app/reportparts.py turns them into the
document's text, tables and plots.

    pairs        the commanded / measured pairs of a file's names (the twin of frontend/src/desired.ts - a shared
                 table of cases, backend/tests/setpoint_cases.json, is checked by both)
    tracking     one pair: the tracking error on every sample, its delay, the steps of the command and how each
                 was followed (overshoot, rise, settling), time outside a tolerance
    difference   one signal in two files: how different overall, where the difference is concentrated (its
                 central region), when it first diverged
    region       the central region of several signals' differences together
    timeline     the stretches of a state signal (the lanes' rule, svcore/overview.phases)

Every number is computed on all the samples; nothing here thins a signal.
"""
import math
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.compare import angle_period, loop_angle_period, _wrap
from svcore.firstchange import lag
from svcore import units as un
from svcore.ops import compute_signal_stats

Series = Tuple[np.ndarray, np.ndarray]

# ------------------------------------------------------------------------------------------------ pairs
# The words that make a name a setpoint - a prefix or a suffix, after a separator or in camel case (desired.ts,
# the owner's list 2026-11-16). Longest first, so "Commanded" is not read as "Command" + "ed".
WORDS = ["commanded", "reference", "setpoint", "command", "desired", "demand", "target", "des", "dem", "cmd", "tgt", "ref", "set", "sp"]
_ALT = "|".join(WORDS)
_CAMEL = "|".join(sorted([w[0].upper() + w[1:] for w in WORDS] + ["SetPoint", "SP"], key=len, reverse=True))
SEP_SUFFIX = re.compile(r"^(.+?)[_\-. ](?:%s)$" % _ALT, re.I)
SEP_PREFIX = re.compile(r"^(?:%s)[_\-. ](.+)$" % _ALT, re.I)
CAMEL_PREFIX = re.compile(r"^(?:%s|%s)([A-Z].*)$" % (_CAMEL, _ALT))
CAMEL_SUFFIX = re.compile(r"^(.+)(?:%s)$" % _CAMEL)
LOWER_SUFFIX = re.compile(r"^([a-z][a-z0-9]*?)dem$")
TOPIC = re.compile(r"^(.+)_(?:%s)(\[\d+\])?\.$" % _ALT, re.I)
# FI 10: ArduPilot's desired values with a bare D in front, beside the value in the same message (CTUN.DAlt / CTUN.Alt,
# CTUN.DCRt / CTUN.CRt) - only in its own group, and a stem of three letters or more (DT is a time step, not "T")
D_PREFIX = re.compile(r"^D([A-Z][A-Za-z0-9]{2,})$")
# a group that is itself a command (cmd.pos, cmd.pos_cmd): its response may live in another group (plant.pos)
CMD_GROUP = re.compile(r"(^|\.)(?:commanded|reference|setpoint|command|desired|demand|cmd|ref|des|dem)$", re.I)

# "reference" is a command's word and a truth's: where it has a latitude and a longitude it is a place something WAS (a
# reference system, svcore/object_names.json) - reference.p is then no command to ctrl.p
TRUTH_POS = re.compile(r"^((?:.*[._])?reference[._])(?:(?:pos|position|lla|geo)[._])?(lat|latitude|lon|lng|long|longitude)$", re.I)


def truth_heads(names: Sequence[str]) -> Tuple[str, ...]:
    """The beginnings of the names of a reference system ("reference.", "uav1.reference_"), of names without units."""
    got: Dict[str, set] = {}
    for n in names:
        m = TRUTH_POS.match(n)
        if m:
            got.setdefault(m.group(1), set()).add(m.group(2)[:2].lower())
    return tuple(h for h, axes in got.items() if len(axes) == 2)


def bare(name: str) -> str:
    """A name without its unit: "ATT.DesRoll [deg]" -> "ATT.DesRoll"."""
    return re.sub(r" \[[^\]]*\]$", "", name)


def actual_names(name: str) -> List[str]:
    """The measured value's names a setpoint name pairs with (several candidates), or [] if it is none."""
    dot = name.rfind(".")
    msg, leaf = (name[:dot + 1], name[dot + 1:]) if dot >= 0 else ("", name)
    out: List[str] = []
    for rx in (SEP_SUFFIX, SEP_PREFIX, CAMEL_PREFIX, CAMEL_SUFFIX, LOWER_SUFFIX):
        m = rx.match(leaf)
        if not m or not m.group(1):
            continue
        out.append(msg + m.group(1))
        if rx is CAMEL_PREFIX:
            out.append(msg + m.group(1)[0].lower() + m.group(1)[1:])       # desiredRoll -> roll
    m = TOPIC.match(msg)
    if m:
        out.append("%s%s.%s" % (m.group(1), m.group(2) or "", leaf))
    m = D_PREFIX.match(leaf)
    if m:
        out.append(msg + m.group(1))
    return [n for n in out if n != name]


def _leaf(name: str) -> str:
    return name[name.rfind(".") + 1:]


# REV-S3: the names file of a run, by its id (the app sets it: svcore/names.resolve of the run's recording) - its
# pairs added, its "not a pair" left out, wherever pairs are found
NAMES_OF: Optional[Callable[[str], Optional[Dict[str, Any]]]] = None


def units_of(rid: str) -> Dict[str, str]:
    """OR-N6: the units a run's names file gives its signals (by name as in the file)"""
    n = NAMES_OF(rid) if NAMES_OF is not None else None
    return dict((n or {}).get("units") or {})


def in_command_unit(sp_id: str, ms_id: str, ms: Series) -> Tuple[Series, Dict[str, Optional[str]]]:
    """OR-N6: a response brought to its command's unit when both name one of the same kind ("rad/s" against "deg/s");
    the match says what was done ("converted"), or why nothing was ("one": only one names a unit, "different")"""
    rid = ms_id[:ms_id.find("/")]
    m = un.match(sp_id[sp_id.find("/") + 1:], ms_id[ms_id.find("/") + 1:], units_of(rid))
    if m["how"] == "converted":
        ms = (ms[0], un.convert(np.asarray(ms[1], dtype=np.float64), m["b"], m["a"]))
    return ms, m


def setpoint_pairs(ids: Sequence[str], names: Optional[Dict[str, Dict[str, Any]]] = None) -> List[Dict[str, str]]:
    """The setpoint / measured pairs among signal ids ("<runId>/<name>"), each within one file, in the order of the
    setpoints - as desired.ts setpointPairs. `names`: each file's names file (by run id); none given: NAMES_OF."""
    out = _guessed_pairs(ids)
    if names is None and NAMES_OF is not None:
        names = {}
        for rid in dict.fromkeys(i[:i.find("/")] for i in ids):
            n = NAMES_OF(rid)
            if n and (n.get("pairs") or n.get("notPairs") or n.get("ignore") or n.get("states")):
                names[rid] = n
    from svcore.names import apply
    return apply(out, ids, names or {})


def _guessed_pairs(ids: Sequence[str]) -> List[Dict[str, str]]:
    def file(i: str) -> str:
        return i[:i.find("/")]
    by_key: Dict[str, str] = {}
    by_leaf: Dict[str, List[str]] = {}
    for i in ids:
        b = bare(i[i.find("/") + 1:])
        by_key.setdefault(file(i) + "/" + b, i)
        by_leaf.setdefault(file(i) + "/" + _leaf(b), []).append(i)
    out = []
    was = {f: truth_heads([k[len(f) + 1:] for k in by_key if k.startswith(f + "/")]) for f in dict.fromkeys(file(i) for i in ids)} \
        if any("reference" in i.lower() for i in ids) else {}
    for i in ids:
        name = bare(i[i.find("/") + 1:])
        if was.get(file(i)) and name.startswith(was[file(i)]):
            continue
        cands = actual_names(name)
        m = next((x for x in (by_key.get(file(i) + "/" + n) for n in cands) if x and x != i), None)
        dot = name.rfind(".")
        if m is None and dot > 0 and CMD_GROUP.search(name[:dot]):
            # FI 10: a command group's signal pairs with the one signal of the file, in another group, named as its
            # stem (Simulink's cmd.pos_cmd / plant.pos) - never two candidates, never a look-alike in a plain group
            for stem in [_leaf(n) for n in cands if not D_PREFIX.match(_leaf(name))] + [_leaf(name)]:
                hits = [x for x in by_leaf.get(file(i) + "/" + stem, []) if x != i
                        and not CMD_GROUP.search(bare(x[x.find("/") + 1:]).rpartition(".")[0])]
                if len(hits) == 1:
                    m = hits[0]
                    break
        if m:
            out.append({"setpoint": i, "measured": m})
    # GEN: a pair written another way (steerAngleCmdDeg, Rollwinkel_Soll_deg, motor1_cmd / motor1_out): svcore/plain_names.py
    from svcore.plain_names import more_pairs
    order = {i: k for k, i in enumerate(ids)}
    used = {x for q in out for x in q.values()}
    for f in dict.fromkeys(file(i) for i in ids):
        names = [i[len(f) + 1:] for i in ids if file(i) == f]
        heads = was.get(f) or ()
        free = [n for n in names if not (heads and bare(n).startswith(heads))]
        for c, a in more_pairs(free, [x[len(f) + 1:] for x in used if file(x) == f]):
            out.append({"setpoint": f + "/" + c, "measured": f + "/" + a})
    return sorted(out, key=lambda q: order[q["setpoint"]])


# ------------------------------------------------------------------------------------------------ helpers

def _f(a) -> np.ndarray:
    return np.asarray(a, dtype=np.float64)


def span(y: np.ndarray) -> float:
    """How much a signal moves: the 1st-to-99th percentile span (one spike does not set it); a flat signal: its
    size, else 1."""
    ok = np.isfinite(y)
    if not ok.all():
        y = y[ok]
    if not len(y):
        return 1.0
    lo, hi = np.percentile(y, [1, 99])                   # one partition for both (the same two numbers)
    s = float(hi - lo)
    if s <= 0:
        s = float(np.max(y) - np.min(y))
    if s <= 0:
        s = float(np.max(np.abs(y)))
    return s if s > 0 else 1.0


def held(t: np.ndarray, y: np.ndarray, at: np.ndarray) -> np.ndarray:
    """A state at the times `at`: the value in force (the last sample at or before)."""
    i = np.searchsorted(t, at, "right") - 1
    out = y[np.clip(i, 0, len(y) - 1)].astype(np.float64)
    out[i < 0] = np.nan
    return out


def on_grid(t: np.ndarray, y: np.ndarray, at: np.ndarray, state: bool) -> np.ndarray:
    if state:
        return held(t, y, at)
    ok = np.isfinite(y)
    return np.interp(at, t[ok], y[ok]) if ok.sum() >= 2 else np.full(len(at), np.nan)


def not_given(t: np.ndarray, y: np.ndarray, at: np.ndarray) -> np.ndarray:
    """Where a command was not given: the times `at` inside a stretch of it that is not numbers (a mode with no command) -
    longer than five of its own usual steps, so the empty cells of a slower signal in a shared table are not this. An error
    against a command nobody gave is no error, and what the vehicle did then is no overshoot of the step before it."""
    ok = np.isfinite(y) & np.isfinite(t)
    out = np.zeros(len(at), dtype=bool)
    if ok.all() or ok.sum() < 3:
        return out
    g = t[ok]
    d = np.diff(g)
    k = np.flatnonzero((d > 5.0 * float(np.median(d))) & (np.diff(np.flatnonzero(ok)) > 1))
    for i in k.tolist():
        out |= (at > g[i]) & (at < g[i + 1])
    return out


def command_at(t: np.ndarray, y: np.ndarray, at: np.ndarray, state: bool) -> np.ndarray:
    """A command at the times `at` (`on_grid`), empty where none was given (`not_given`)."""
    c = on_grid(t, y, at, state)
    off = not_given(t, y, at)
    if off.any():
        c = np.array(c, dtype=np.float64)
        c[off] = np.nan
    return c


def gap_said(t: np.ndarray, e: np.ndarray, t0: float, t1: float) -> Optional[Dict[str, Any]]:
    """The size of a stretch as it is said: {peak: the largest |response - command| of its samples, tPeak: when - what the difference of the two
    lines reads there, with nothing taken out or smoothed; stood: the signed distance it kept, where it kept one (seven samples in eight within half of
    it) - a loop that sits 6 degrees off for two minutes has no moment of its own}. How unusual it is was found otherwise (loop_usual.py)."""
    k = np.flatnonzero((t >= t0 - 1e-9) & (t <= t1 + 1e-9) & np.isfinite(e))
    if not len(k):
        return None
    x = e[k]
    i = int(np.argmax(np.abs(x)))
    m = float(np.median(x))
    kept = t1 - t0 >= 3.0 and m != 0 and float(np.mean(np.abs(x - m) <= 0.5 * abs(m))) >= 0.875
    return {"peak": float(abs(x[i])), "tPeak": float(t[k[i]]), "stood": m if kept else None}


def _stretches(mask: np.ndarray) -> List[Tuple[int, int]]:
    d = np.diff(np.r_[False, mask, False].astype(np.int8))
    return list(zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()))


def _num(v) -> Optional[float]:
    return None if v is None or not math.isfinite(float(v)) else float(v)


# ------------------------------------------------------------------------------------------------ tracking

STEP_JUMP = 0.1             # of the command's span, between two samples
STEP_HOLD = 0.5             # s it is held at its new value
STEP_BAND = 5.0             # % of the step it settles into


def steps(t: np.ndarray, sp: np.ndarray, y: np.ndarray, size: float, min_hold: float = STEP_HOLD) -> List[Dict]:
    """THE steps of a command and how the measured value answered each: Checks, the stages' tables, the report and its parts all
    say these numbers (a step's overshoot stood as 2.6 % on one screen and 9.11 % on another). A step: a jump of more than
    STEP_JUMP of the command's span between two samples, then held `min_hold` s at least (a ramp, a stick, a controller's output is none).
    Each: t (the first sample at the new value), from, to, `read` (False: the answer was still on its way from the step before, or the
    step is no larger than the noise - it has no numbers), overshoot (% of the step: the peak past the new value - as the checks file's "overshoot"), noisy (what stands above
    it is the samples' own noise: no overshoot is meant), tPeak, rise (10 -> 90 %, s), settling (s from the step, until it stays within
    `band` % of it: STEP_BAND, or its noise where that is wider; None: it had not when the next step came)."""
    from svcore import requirements as req
    out: List[Dict] = []
    if len(t) < 4:
        return out
    jump = np.flatnonzero(np.abs(np.diff(sp)) > STEP_JUMP * size) + 1
    if len(jump) > 200:                                  # a noisy command, not steps
        return out
    ends = list(jump[1:]) + [len(t)]
    for i, j in zip(jump, ends):
        before, after = float(sp[i - 1]), float(sp[i])
        d = after - before
        if not math.isfinite(d) or abs(d) <= 0:
            continue
        # held: the step lasts while the command stays at its new value (a ramp or a controller's output is no step)
        moved = np.flatnonzero(~(np.abs(sp[i:j] - after) <= 0.05 * abs(d)))      # it moved on, or no command was given any more
        if len(moved):
            j = i + int(moved[0])
        if j - i < 5 or t[j - 1] - t[i] < min_hold:
            continue
        one: Dict[str, Any] = {"t": float(t[i]), "end": float(t[j - 1]), "from": before, "to": after, "read": False, "overshoot": None, "noisy": False, "tPeak": None, "rise": None, "settling": None, "band": STEP_BAND}
        out.append(one)
        ok = np.isfinite(y[i:j])
        tw, yw = t[i:j][ok], y[i:j][ok]
        if len(tw) < 5:
            continue
        # OR-S5: the measured value's own noise, in the step's last quarter: a step smaller than three times it cannot be read
        q = yw[tw >= tw[0] + 0.75 * (tw[-1] - tw[0])]
        noise = float(np.std(np.diff(q))) / math.sqrt(2) if len(q) > 3 else 0.0
        if abs(d) < 3.0 * noise or not abs(float(y[i - 1]) - before) <= max(0.1 * abs(d), 4.0 * noise):
            continue
        floor = noise * (math.sqrt(2.0 * math.log(len(yw))) + 1.0)
        over = req.overshoot(tw, yw, after, math.inf, before)
        band = max(STEP_BAND / 100.0 * abs(d), floor)
        one.update(read=True, overshoot=over["value"], tPeak=over["at"], noisy=over["value"] / 100.0 * abs(d) <= floor,
                   rise=req.rise(tw, yw, after, math.inf, before)["value"], settling=req.settle(tw, yw, after, band, math.inf)["value"], band=100.0 * band / abs(d))
    return out


def step_summary(ss: Sequence[Dict]) -> Dict[str, Any]:
    """The numbers of a loop's steps, as every place says them: steps (all of them), read (those with numbers), overshoot (the largest, one that is no
    more than noise only where there is no other), tOvershoot, noisy, rise (their middle), settling (the longest; None: one never
    did), tSettling, settlingUsual (their middle), unsettled (how many never did), band (the widest)."""
    got = [s for s in ss if s["read"]]
    out: Dict[str, Any] = {"steps": len(ss), "read": len(got)}
    if not got:
        return out
    top = max(got, key=lambda s: (not s["noisy"], s["overshoot"]))
    rises = [s["rise"] for s in got if s["rise"] is not None]
    sett = [s["settling"] for s in got if s["settling"] is not None]
    late = [s for s in got if s["settling"] is None]
    last = late[0] if late else max(got, key=lambda s: s["settling"])
    out.update(overshoot=top["overshoot"], tOvershoot=top["t"], noisy=top["noisy"], rise=float(np.median(rises)) if rises else None,
               settling=None if late else last["settling"], tSettling=last["t"], settlingUsual=float(np.median(sett)) if sett else None, unsettled=len(late), band=max(s["band"] for s in got))
    return out


def out_of_control(modes, labels: Sequence[str]) -> List[Tuple[float, float]]:
    """The stretches of time in these modes (times, labels): those where a loop is not in control."""
    if modes is None or not len(modes[0]) or not labels:
        return []
    mt, ml = _f(modes[0]), list(modes[1])
    return [(float(mt[k]), float(mt[k + 1]) if k + 1 < len(mt) else math.inf) for k, lab in enumerate(ml) if lab in labels]


def in_control(ss: Sequence[Dict], off: Sequence[Tuple[float, float]]) -> List[Dict]:
    """The steps the loop was in control for, to their end: what the vehicle did in another mode is no answer of it."""
    return [s for s in ss if not any(a < s["end"] and b > s["t"] for a, b in off)]


def tracking(sp: Series, ms: Series, name: str = "", tol: Optional[float] = None, sp_state: bool = False, off: Sequence[Tuple[float, float]] = ()) -> Dict:
    """`off`: the stretches the loop was not in control for (out_of_control): their steps do not count. How a measured value followed its command, on the measured value's own samples (the command taken in force
    at each - a held state - or between its samples). error = measured - command (angles wrapped)."""
    ts, ys = _f(sp[0]), _f(sp[1])
    tm, ym = _f(ms[0]), _f(ms[1])
    if len(ts) < 2 or len(tm) < 2:
        return {"error": "too few samples"}
    lo, hi = max(ts[0], tm[0]), min(ts[-1], tm[-1])
    if hi <= lo:
        return {"error": "the two do not overlap in time"}
    k = (tm >= lo) & (tm <= hi)
    t, y = tm[k], ym[k]
    c = command_at(ts, ys, t, sp_state)
    period = loop_angle_period(name, [ys, ym])
    e = _wrap(y - c, period) if period else y - c
    st = compute_signal_stats(t, e) or {}
    size = span(c)
    if size == 1.0 and span(y) != 1.0 and float(np.nanmax(c) - np.nanmin(c)) <= 0:
        size = span(y)
    res: Dict = {"t0": float(lo), "t1": float(hi), "samples": int(len(t)), "rms": _num(st.get("rms")), "bias": _num(st.get("mean")),
                 "max": _num(st.get("abs_max")), "tmax": _num(st.get("t_abs_max")), "p95": _num(st.get("p95_abs")),
                 "span": size, "period": period}
    res["score"] = (res["rms"] or 0.0) / size
    # the delay: how much later the measured value follows its command (cross-correlation), when it is clear
    L = lag(ts, ys, tm, ym, float(lo), float(hi), max_lag=min(5.0, (hi - lo) / 10))
    lg = L.get("lag")
    res["delay"] = float(lg) if isinstance(lg, (int, float)) and L.get("status") == "ok" and not L.get("weak") and not L.get("ambiguous") else None
    ss = in_control(steps(t, c, y, size), off)
    res.update(step_summary(ss))
    # is the largest error the command's own jump? (every step of a loop starts with it: no departure)
    res["maxIsStep"] = res["tmax"] is not None and any(x["t"] - 1e-9 <= res["tmax"] <= x["t"] + max(x["rise"] or 0.0, 1e-3) and x["read"] for x in ss)
    res["at"] = ss
    if tol is not None and tol > 0:
        out = np.abs(e) > tol
        dt = np.diff(t, append=t[-1])
        total = float(t[-1] - t[0]) or 1.0
        res["tol"] = tol
        res["outside"] = float(dt[out].sum()) / total * 100.0
        runs = _stretches(out)
        res["longest"] = max((float(t[min(b, len(t) - 1)] - t[a]) for a, b in runs), default=0.0)
    res["e"] = (t, e)
    return res


def _mode_at(modes, at: np.ndarray) -> List[Optional[str]]:
    """the mode in force at each time (modes: (times, labels) - a step that holds until the next)"""
    mt, ml = modes
    i = np.searchsorted(np.asarray(mt, dtype=np.float64), at, "right") - 1
    return [ml[k] if k >= 0 else None for k in i.tolist()]


def poor_tracking(sp: Series, ms: Series, name: str = "", sp_state: bool = False, frac: float = 0.1, min_s: float = 0.5,
                  gap_s: float = 0.5, max_delay: float = 1.0, modes=None, inactive_share: float = 0.7,
                  frozen: bool = True) -> Dict:
    """N4 (owner, 2026-12-08: "where command vs response does not work well - mark it in the events"): the stretches where
    the measured value is off its command by more than `frac` of the command's span for at least `min_s` seconds (gaps
    shorter than `gap_s` joined). A clear, steady delay (up to `max_delay` s) is taken out first, so a response that only
    lags is not flagged; angles are wrapped. Each stretch: t0, t1, the largest |error| and its time.

    N6 (owner: "in some phases the command is recorded but not followed - not an error: the vehicle is flown through
    other channels"): each stretch also gets a `status` - "inactive" (the loop is likely not in control) when
      - `modes` (times, labels - the flight mode) is given and in the mode of the stretch the response is off its command
        for `inactive_share` (70 %) of that mode's time or more (a mode of at least 2 s): "mode";
      - or the command is frozen - the stretch lies in one run of an unchanged command 3 s or longer while the response
        moves more than one threshold in it (`frozen`): "frozen" - a loop that is not running often leaves its command
        where it was;
    else "error". The threshold is never below 3 sigma of the pair's own sample-to-sample noise. `modes` per mode: its time, the share off and whether it was taken as inactive."""
    ts, ys = _f(sp[0]), _f(sp[1])
    tm, ym = _f(ms[0]), _f(ms[1])
    if len(ts) < 2 or len(tm) < 2:
        return {"error": "too few samples", "spans": []}
    lo, hi = max(ts[0], tm[0]), min(ts[-1], tm[-1])
    if hi <= lo:
        return {"error": "the two do not overlap in time", "spans": []}
    k = (tm >= lo) & (tm <= hi)
    t, y = tm[k], ym[k]
    L = lag(ts, ys, tm, ym, float(lo), float(hi), max_lag=min(5.0, (hi - lo) / 10))
    lg = L.get("lag")
    # a steady delay up to max_delay is how the loop responds; a longer one is itself poor tracking, so it is not taken out
    delay = float(lg) if isinstance(lg, (int, float)) and L.get("status") == "ok" and not L.get("weak") and not L.get("ambiguous") \
        and 0 < lg <= max_delay else 0.0
    c = command_at(ts, ys, t - delay, sp_state)
    period = loop_angle_period(name, [ys, ym])
    e = _wrap(y - c, period) if period else y - c
    size = span(c)
    if size == 1.0 and span(y) != 1.0 and float(np.nanmax(c) - np.nanmin(c)) <= 0:
        size = span(y)
    thr = frac * size
    # a threshold below the pair's own sample-to-sample noise only flags the noise (and the gap joining then bridges it
    # into one span over the whole run): floor it at 3 sigma of that noise (robust: a slow error does not raise it)
    de_ = np.diff(e[np.isfinite(e)])
    if len(de_) > 20:
        thr = max(thr, 3.0 * 1.4826 * float(np.median(np.abs(de_ - np.median(de_)))) / np.sqrt(2.0))
    bad = np.isfinite(e) & (np.abs(e) > thr)
    whole = y - command_at(ts, ys, t, sp_state)          # what is said of a stretch: the two lines' own difference, its delay in it
    whole = _wrap(whole, period) if period else whole
    # N6: per mode - how much of its time the response is off
    by_mode: Dict[str, Dict] = {}
    labels = _mode_at(modes, t) if modes is not None and len(modes[0]) else None
    if labels is not None:
        dt = np.diff(t, append=t[-1])
        for lab in set(x for x in labels if x is not None):
            m = np.array([x == lab for x in labels])
            tot = float(dt[m].sum())
            off = float(dt[m & bad].sum())
            by_mode[lab] = {"mode": lab, "time": tot, "share": off / tot if tot > 0 else 0.0,
                            "inactive": tot >= 2.0 and off / tot >= inactive_share}
    runs = _stretches(bad)
    run_id = np.r_[0, np.cumsum(np.diff(c) != 0)]          # N6: runs of an unchanged command
    joined: List[List[int]] = []
    for a, b in runs:                                   # b: one past the last bad sample
        if joined and t[a] - t[joined[-1][1] - 1] <= gap_s:
            joined[-1][1] = b
        else:
            joined.append([a, b])
    out = []
    for a, b in joined:
        t0, t1 = float(t[a]), float(t[b - 1])
        if t1 - t0 < min_s:
            continue
        said = gap_said(t, whole, t0, t1) or gap_said(t, e, t0, t1)
        assert said is not None
        sp_ = {"t0": t0, "t1": t1, **said, "status": "error"}
        if labels is not None:
            seg_l = [x for x in labels[a:b] if x is not None]
            mode = max(set(seg_l), key=seg_l.count) if seg_l else None
            if mode is not None:
                sp_["mode"] = mode
                if by_mode.get(mode, {}).get("inactive"):
                    sp_.update(status="inactive", why="mode")
        if sp_["status"] == "error" and frozen:
            # the stretch inside one run of an unchanged command, that run 3 s or longer, the response moving in it
            r0, r1 = run_id[a], run_id[b - 1]
            if r0 == r1:
                m = run_id == r0
                tt = t[m]
                ae = np.abs(e[m])
                de = np.diff(ae)
                de = de[np.isfinite(de) & (de != 0)]
                closing = float(np.mean(de < 0)) if len(de) else 1.0       # of the moments the error changes
                # a held command a loop works towards (a climb to a new height: the error closes) or swings around (an
                # oscillation: the error averages to 0) is the loop's own error - only a response that goes its own way is not
                if tt[-1] - tt[0] >= 3.0 and float(np.nanmax(y[m]) - np.nanmin(y[m])) > thr and closing < 0.65 \
                        and abs(float(np.nanmean(e[m]))) > thr:
                    sp_.update(status="inactive", why="frozen")
        out.append(sp_)
    return {"threshold": float(thr), "delay": delay or None, "spans": out, "period": period,
            "modes": sorted(by_mode.values(), key=lambda m: -m["share"])}


# ------------------------------------------------------------------------------------------------ difference

BINS = 100


def difference(base: Series, other: Series, name: str = "", state: bool = False, lo: Optional[float] = None,
               hi: Optional[float] = None) -> Optional[Dict]:
    """One signal in two files, on the base file's samples inside their common time: d = other - base.

    overall  RMS(d) / S, S = how much the base signal moves (`span`) - 0.01 is invisible on a plot, 0.2 clear;
    peak     the largest RMS(d) / S in 1 % slices of the time - a signal the same everywhere but in one place has a
             small overall and a large peak: the owner's "mostly similar, a central region differs";
    region   the slices around the peak above a quarter of it, [a, b] s;
    first    the first time |d| / S leaves its own usual level and stays out (k x its median, at least 2 %);
    shape    1 - correlation (a delay or a sign error that a small difference can hide)."""
    tb, yb = _f(base[0]), _f(base[1])
    to, yo = _f(other[0]), _f(other[1])
    if len(tb) < 3 or len(to) < 3:
        return None
    a, b = max(tb[0], to[0]), min(tb[-1], to[-1])
    if lo is not None:
        a = max(a, lo)
    if hi is not None:
        b = min(b, hi)
    if b <= a:
        return None
    k = (tb >= a) & (tb <= b)
    t, y0 = tb[k], yb[k]
    if len(t) < 3:
        return None
    y1 = on_grid(to, yo, t, state)
    period = angle_period(name, [yb, yo])
    d = _wrap(y1 - y0, period) if period else y1 - y0
    ok = np.isfinite(d)
    if ok.sum() < 3:
        return None
    t, y0, y1, d = t[ok], y0[ok], y1[ok], d[ok]
    S = span(y0)
    if float(np.nanmax(y0) - np.nanmin(y0)) <= 0 and float(np.max(np.abs(d))) > 0:
        S = max(abs(float(y0[0])), float(np.max(np.abs(d))))     # a constant that changed: its change is the size
    n = d / S
    overall = float(np.sqrt(np.mean(n ** 2)))
    edges = np.linspace(t[0], t[-1], BINS + 1)
    idx = np.clip(np.searchsorted(edges, t, "right") - 1, 0, BINS - 1)
    cnt = np.bincount(idx, minlength=BINS)
    sq = np.bincount(idx, weights=n ** 2, minlength=BINS)
    with np.errstate(invalid="ignore", divide="ignore"):
        prof = np.where(cnt > 0, np.sqrt(sq / np.maximum(cnt, 1)), np.nan)
    peak_i = int(np.nanargmax(prof)) if np.isfinite(prof).any() else 0
    peak = float(prof[peak_i]) if np.isfinite(prof[peak_i]) else 0.0
    lo_i = hi_i = peak_i
    while lo_i > 0 and np.isfinite(prof[lo_i - 1]) and prof[lo_i - 1] >= 0.25 * peak:
        lo_i -= 1
    while hi_i < BINS - 1 and np.isfinite(prof[hi_i + 1]) and prof[hi_i + 1] >= 0.25 * peak:
        hi_i += 1
    an = np.abs(n)
    usual = float(np.median(an))
    thr = max(0.02, 5 * usual)
    persist = max(3, len(an) // 500)
    first = None
    if peak >= 0.02:
        above = an > thr
        for s0, s1 in _stretches(above):
            if s1 - s0 >= persist:
                first = float(t[s0])
                break
    shape = None
    if not state and np.std(y0) > 0 and np.std(y1) > 0:
        shape = float(1.0 - np.corrcoef(y0, y1)[0, 1])
    res = {"overall": overall, "peak": peak, "region": [float(edges[lo_i]), float(edges[hi_i + 1])], "first": first,
           "shape": shape, "maxAbs": float(np.max(np.abs(d))), "tMaxAbs": float(t[int(np.argmax(np.abs(d)))]),
           "span": S, "t0": float(t[0]), "t1": float(t[-1]), "profile": [None if not np.isfinite(v) else float(v) for v in prof]}
    if state:
        res["sequences"] = [_sequence(y0), _sequence(y1)]
    return res


def _sequence(y: np.ndarray) -> List[float]:
    y = y[np.isfinite(y)]
    if not len(y):
        return []
    keep = np.r_[True, y[1:] != y[:-1]]
    return [float(v) for v in y[keep]]


def level(d: Dict, small: float = 0.02, large: float = 0.10) -> str:
    """same / small / large by the peak (a difference in one region counts as much as one everywhere)."""
    p = max(d.get("peak") or 0.0, d.get("overall") or 0.0)
    return "same" if p < small else "small" if p < large else "large"


def region(diffs: Sequence[Dict], width_share: float = 0.1) -> Optional[Dict]:
    """The central region of several signals' differences together: on a common time axis, each signal's |d| / S
    profile summed; the window (default 10 % of the time) with the largest sum, widened while neighbours stay above
    half of it. Also the first divergence among them."""
    ds = [d for d in diffs if d and d.get("profile")]
    if not ds:
        return None
    t0, t1 = min(d["t0"] for d in ds), max(d["t1"] for d in ds)
    if t1 <= t0:
        return None
    axis = np.linspace(t0, t1, BINS + 1)
    mid = (axis[:-1] + axis[1:]) / 2
    total = np.zeros(BINS)
    for d in ds:
        e = np.linspace(d["t0"], d["t1"], BINS + 1)
        m = (e[:-1] + e[1:]) / 2
        p = np.array([0.0 if v is None else v for v in d["profile"]])
        total += np.interp(mid, m, p, left=0.0, right=0.0) / max(d["peak"], 1e-12)   # each signal counts once
    w = max(1, int(round(BINS * width_share)))
    sums = np.convolve(total, np.ones(w), "valid")
    i = int(np.argmax(sums))
    a, b = i, i + w - 1
    lvl = sums[i] / w
    while a > 0 and total[a - 1] >= 0.5 * lvl:
        a -= 1
    while b < BINS - 1 and total[b + 1] >= 0.5 * lvl:
        b += 1
    firsts = [(d["first"], d) for d in ds if d.get("first") is not None]
    first = min(firsts, key=lambda x: x[0]) if firsts else None
    return {"a": float(axis[a]), "b": float(axis[b + 1]), "first": first[0] if first else None,
            "firstName": first[1].get("name") if first else None}


# ------------------------------------------------------------------------------------------------ timeline

def timeline(t, y, labels: Optional[Dict[int, str]], end: Optional[float] = None) -> List[Dict]:
    """The stretches of a state, as its lane draws them (svcore/overview.phases): value, label, a, b."""
    from svcore.overview import phases
    lab = {str(k): v for k, v in (labels or {}).items()}
    return phases(_f(t), _f(y), lab, end)


def wraps(name: str, y) -> Optional[float]:
    """The period of an angle that really goes through its wrap in these samples (359 -> 1), else None: only then
    is its plain mean meaningless (OR-S6: "ATT.Yaw mean 167.7" of a heading that spent the flight around north)."""
    y = _f(y)
    y = y[np.isfinite(y)]
    period = angle_period(name, [y]) if len(y) > 1 else None
    return period if period and bool(np.any(np.abs(np.diff(y)) > period / 2)) else None


def turns_over(name: str, unit: Optional[str], y) -> Optional[float]:
    """`wraps`, with the unit known apart from the name ("heading_deg", a made yaw in deg): the period (360, 2 pi) of an angle
    that goes through its wrap here, else None"""
    full = un.turn(unit)
    if full is None:
        return None
    y = _f(y)
    y = y[np.isfinite(y)]
    if len(y) < 3:
        return None
    d = np.abs(np.diff(y))
    # a jump of nearly a whole turn, inside one turn's range: an angle written so, whatever its name
    if not (np.ptp(y) <= full * 1.01 and bool(np.any(d > 0.8 * full))):
        return None
    return full


def _time_weights(t: np.ndarray) -> np.ndarray:
    w = np.abs(np.gradient(t)) if len(t) > 1 else np.ones(len(t))
    w = np.where(np.isfinite(w) & (w > 0), w, 0.0)
    return w if w.any() else np.ones(len(t))


def circular_stats(t, y, period: float) -> Dict[str, float]:
    """The mean direction and the spread of an angle that wraps, over all its samples and weighted by time: the mean
    in the range the samples are written in (0..period, or ±period / 2), the circular standard deviation in the
    angle's unit. {} when nothing is a number."""
    t, y = _f(t), _f(y)
    ok = np.isfinite(y) & np.isfinite(t)
    if not ok.any():
        return {}
    w, a = _time_weights(t)[ok], y[ok] * (2 * np.pi / period)
    if not w.any():
        w = np.ones(len(a))
    c, s = float(np.sum(w * np.cos(a)) / w.sum()), float(np.sum(w * np.sin(a)) / w.sum())
    mean = float(np.arctan2(s, c)) * period / (2 * np.pi)
    if float(np.min(y[ok])) >= 0 and mean < 0:
        mean += period
    r = min(1.0, float(np.hypot(c, s)))
    return {"mean": mean, "std": float(np.sqrt(-2 * np.log(r)) * period / (2 * np.pi)) if r > 0 else float("inf")}


def with_circular(name: str, t, y, stats: Dict[str, Any]) -> Dict[str, Any]:
    """`stats` (ops.compute_signal_stats over these samples) with the mean direction and the circular spread in
    place of the plain mean and std when the angle wraps in them (OR-S6b: the page's statistics - the legend, the
    Runs matrix - follow the report's one rule); `circular` carries the period so a screen can say so."""
    if not stats:
        return stats
    per = wraps(name, y)
    if not per:
        return stats
    cs = circular_stats(t, y, per)
    return {**stats, "mean": cs["mean"], "std": cs["std"], "circular": per} if cs else stats


def circular_spread(values: Sequence[float], period: Optional[float]) -> float:
    """The largest difference between directions (each pair the short way round), or the plain max - min."""
    v = [float(x) for x in values]
    if not v:
        return 0.0
    if not period:
        return max(v) - min(v)
    return max((abs((a - b + period / 2) % period - period / 2) for a in v for b in v), default=0.0)


def state_means(tl: Sequence[Dict], t, y, period: Optional[float] = None) -> Dict[str, float]:
    """A signal's mean in each state of a time line (`timeline`'s stretches), over all its samples and weighted by
    time (an uneven recording does not count its dense part more) - label -> mean; a state the signal has no
    number in is left out. `period`: an angle that wraps - the mean direction in each state."""
    t, y = _f(t), _f(y)
    if period and len(tl) and len(t) == len(y) and len(t):
        k = np.searchsorted(np.array([s["a"] for s in tl], dtype=np.float64), t, "right") - 1
        out: Dict[str, float] = {}
        for lab in sorted({s["label"] for s in tl}):
            inside = np.array([s["label"] == lab for s in tl])[np.clip(k, 0, len(tl) - 1)] & (k >= 0)
            m = circular_stats(t[inside], y[inside], period) if inside.any() else {}
            if m:
                out[lab] = m["mean"]
        return out
    if not len(tl) or len(t) != len(y) or not len(t):
        return {}
    w = np.abs(np.gradient(t)) if len(t) > 1 else np.ones(len(t))
    w = np.where(np.isfinite(w) & (w > 0), w, 0.0)
    if not w.any():
        w = np.ones(len(t))
    k = np.searchsorted(np.array([s["a"] for s in tl], dtype=np.float64), t, "right") - 1
    ok = np.isfinite(y) & (k >= 0)
    labels = sorted({s["label"] for s in tl})
    code = np.array([labels.index(s["label"]) for s in tl])[np.clip(k, 0, len(tl) - 1)]
    sw = np.bincount(code[ok], weights=w[ok], minlength=len(labels))
    sy = np.bincount(code[ok], weights=(w * np.where(ok, y, 0.0))[ok], minlength=len(labels))
    return {lab: float(sy[i] / sw[i]) for i, lab in enumerate(labels) if sw[i] > 0}


_UNIT_OF = re.compile(r"\[([^\]]+)\]\s*$")


def plot_groups(sigs: Sequence[Tuple[str, float, float]], most: int = 4) -> List[List[str]]:
    """Which signals share a plot when a recording is shown at a glance: (name, min, max) in the file's order ->
    groups of names. Signals share one only when they carry the same unit in brackets ("[deg]") and each still
    shows in the common range (its own span at least a tenth of it - a latitude beside a longitude would be two
    flat lines); at most `most` in a plot. A signal with no unit is alone."""
    groups: List[Dict] = []
    for name, lo, hi in sigs:
        m = _UNIT_OF.search(name)
        unit = m.group(1).strip().lower() if m else ""
        placed = False
        if unit and math.isfinite(lo) and math.isfinite(hi):
            for g in groups:
                if g["unit"] != unit or len(g["names"]) >= most:
                    continue
                a, b = min(g["lo"], lo), max(g["hi"], hi)
                if b > a and min(hi - lo, *g["spans"]) >= 0.1 * (b - a):
                    g["names"].append(name); g["spans"].append(hi - lo); g["lo"], g["hi"] = a, b
                    placed = True
                    break
        if not placed:
            ok = unit and math.isfinite(lo) and math.isfinite(hi)
            groups.append({"unit": unit if ok else "", "names": [name], "spans": [hi - lo] if ok else [0.0], "lo": lo, "hi": hi})
    return [g["names"] for g in groups]


def distance_m(lat0: float, lon0: float, lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """Great-circle distance (m) from one point."""
    R = 6371008.8
    p0, p = math.radians(lat0), np.radians(lat)
    dp, dl = p - p0, np.radians(lon - lon0)
    h = np.sin(dp / 2) ** 2 + math.cos(p0) * np.cos(p) * np.sin(dl / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(np.clip(h, 0, 1)))


def path_facts(t, lat, lon, alt=None) -> Dict:
    """A track's facts on every sample: duration, distance travelled, the farthest point from the start and the
    highest, the fastest ground speed (from the positions)."""
    t, lat, lon = _f(t), _f(lat), _f(lon)
    ok = np.isfinite(lat) & np.isfinite(lon) & ~((np.abs(lat) < 1e-9) & (np.abs(lon) < 1e-9))   # 0, 0: no fix yet
    t, lat, lon = t[ok], lat[ok], lon[ok]
    if len(t) < 2:
        return {}
    R = 6371008.8
    p = np.radians(lat)
    dp, dl = np.diff(p), np.radians(np.diff(lon))
    h = np.sin(dp / 2) ** 2 + np.cos(p[:-1]) * np.cos(p[1:]) * np.sin(dl / 2) ** 2
    seg = 2 * R * np.arcsin(np.sqrt(np.clip(h, 0, 1)))
    home = distance_m(float(lat[0]), float(lon[0]), lat, lon)
    out: Dict = {"t0": float(t[0]), "t1": float(t[-1]), "travelled": float(seg.sum()),
                 "farthest": float(home.max()), "tFarthest": float(t[int(np.argmax(home))])}
    dt = np.diff(t)
    good = dt > 0
    if good.any():
        v = seg[good] / dt[good]
        # one bad fix makes a huge speed: the 99.9th percentile is the honest "fastest"
        out["speed"] = float(np.percentile(v, 99.9)) if len(v) > 1000 else float(v.max())
    if alt is not None:
        a = _f(alt)[ok]
        if np.isfinite(a).any():
            i = int(np.nanargmax(a))
            out["highest"], out["tHighest"] = float(a[i]), float(t[i])
            out["lowest"] = float(np.nanmin(a))
    return out


def at(t, y, when: float) -> Optional[float]:
    t, y = _f(t), _f(y)
    if not len(t) or when < t[0] or when > t[-1]:
        return None
    v = float(np.interp(when, t, y))
    return v if math.isfinite(v) else None

