"""CC12: the automatic research for ANY file - the "Any data" profile. The flight-log health check (svcore/health.py)
is one profile among others, chosen for ArduPilot / MAVLink / PX4 logs; this one runs on every file, with no rules
written, and says what is worth a look. Conservative on purpose (a list full of findings is ignored):

  nonFinite     a numeric signal with NaN / Inf samples among its numbers (a division by zero, a lost sensor)
  noSamples     it went silent for a while (svcore/holes.py): the empty cells of that time are not wrong values
  oscillation   one frequency holds most of a signal's movement for many cycles (a limit cycle, a loop tuned too
                hot) - not noise (spread over all frequencies) and not a slow manoeuvre (a few cycles)
  tracking      a commanded / measured pair (svcore/reportparts.setpoint_pairs - Cmd / Pos, ATT.DesRoll / ATT.Roll):
                how far the measured value stays from its command (RMS, worst, the lasting offset)
  noRelation    a pair by its names whose measured value never answers its command, at any delay: an open loop, or two
                signals that are no pair - asked, instead of an RMS error between two things that are not related
  noCommand     (ok) a command left empty in whole modes (MANUAL: nobody commands the roll) - not lost samples
  offInState    (ok) any other signal but a sensor's, empty exactly while a state lasts (svcore/off_state.py)
  stepResponse  the command's steps: overshoot and settling (svcore/requirements), the worst of the first few
                (stepNoSettle: one of them never settles within 5 % of the step, or the measured value's own noise)
  rule          a user profile's rule (a JSON file in the profiles folder - the checks file's entries, applied to
                every file whose signals match)

Each finding as health.py's: {code, level: ok | warning | error, vals, t, spans: [[t0, t1]...], signals}."""
import glob
import json
import os
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

from svcore import off_state, requirements as req
from svcore.compare import loop_angle_period
from svcore.holes import inside, silent
from svcore.reportparts import not_given, setpoint_pairs, span, tracking
from svcore.closed import FileClosed

MAX_OSC = 5
MAX_PAIRS = 8
# what makes a finding a warning (the app's Settings ▸ Events found by themselves, a recording's thresholds file):
# the share of a signal's movement at one frequency (%), a pair's RMS error and lasting offset (% of its range),
# a step's overshoot (%)
DEFAULTS: Dict[str, float] = {"anyOsc": 60.0, "anyTrkRms": 20.0, "anyTrkBias": 5.0, "anyOvershoot": 25.0}


def _r(v: float, nd: int = 3) -> float:
    return float(f"{v:.{nd}g}")


def _unit_words(name: str) -> str:
    """TM sign-off note: a number with its unit - " deg" from "Roll [deg]"; a signal named as its unit (RPM, RPM_cmd)
    is in it; "" when nothing says"""
    from svcore import units
    u = units.unit_of(name)
    if not u and re.match(r"(?i)^rpm(_\w+)?$", name.rsplit(".", 1)[-1].strip()):
        u = "rpm"
    return " " + u if u else ""


def _result(code, level, vals=None, t=None, spans=None, signals=None) -> Dict[str, Any]:
    return {"code": code, "level": level, "vals": vals or {}, "t": t, "spans": spans or [], "signals": signals or []}


def _numeric(run) -> List[Tuple[str, np.ndarray, np.ndarray]]:
    """The signals to judge: (name, time as shown, values AS THE FILE HAS THEM). PF-1: nothing is copied here - a
    float64 copy of every signal and a shifted copy of the time for each, all held at once, was twice the file in
    memory for one check (5 M rows x 20: 1.7 GB). The time is shared by the signals that share it (shifted once, or
    not at all with no offset); a signal that is not float64 is made so one at a time, where it is judged (`_f64`)."""
    out = []
    shifted: Dict[Tuple[int, float], np.ndarray] = {}
    for name, s in run.signals.items():
        if getattr(s, "labels", None):                         # a state with texts: not a number to judge
            continue
        if getattr(s, "role", None) == "mux":                  # FI 7: a multiplexer's switch says which page, not a value
            continue
        t = s.time if s.time is not None else run.time
        if t is None:
            continue
        y = np.asarray(s.data)
        if y.dtype.kind not in "fiu" or len(y) != len(t) or len(y) < 20:
            continue
        off = float(getattr(s, "time_offset", 0.0) or 0.0) + float(getattr(run, "time_offset", 0.0) or 0.0)
        key = (id(t), off)
        if key not in shifted:
            tt = np.asarray(t, dtype=np.float64)
            shifted[key] = tt + off if off else tt
        out.append((name, shifted[key], y))
    return out


def _f64(y: np.ndarray) -> np.ndarray:
    return np.asarray(y, dtype=np.float64)


def _runs(mask: np.ndarray) -> List[Tuple[int, int]]:
    d = np.diff(np.r_[False, mask, False].astype(np.int8))
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def nonfinite(name: str, t: np.ndarray, y: np.ndarray) -> Optional[Dict[str, Any]]:
    """NaN / Inf among the numbers. A column empty at the start or the end (a sensor not yet / no longer there, an
    object of a table that appears later) is how the file is made, not a fault: only the holes inside count."""
    bad = ~np.isfinite(y)
    good = np.flatnonzero(~bad)
    if not len(good):
        return None
    bad[:good[0]] = False
    bad[good[-1] + 1:] = False
    n = int(bad.sum())
    if not n or n > 0.3 * len(y):                              # none inside, or mostly empty (a sparse column)
        return None
    gone = silent(t, y, float(t[0]), float(t[-1]))
    if gone:                                                   # said as the time without samples, once - and not as bad values beside it
        bad &= ~inside(np.asarray(gone), t)
        if not bad.any():
            k = max(gone, key=lambda g: g[1] - g[0])
            return _result("noSamples", "warning", {"sig": name, "n": len(gone), "s": _r(k[1] - k[0])}, k[0], [list(g) for g in gone], [name])
        n = int(bad.sum())
    spans = [[float(t[a]), float(t[min(b, len(t)) - 1])] for a, b in _runs(bad)][:20]
    first = float(t[np.flatnonzero(bad)[0]])
    return _result("nonFinite", "warning", {"n": n, "pct": _r(100 * n / len(y), 2), "sig": name}, first, spans, [name])


def oscillation(name: str, t: np.ndarray, y: np.ndarray, o: Dict[str, float] = DEFAULTS) -> Optional[Dict[str, Any]]:
    ok = np.isfinite(y) & np.isfinite(t)
    if not ok.all():                                           # (a long recording is not held twice)
        t, y = t[ok], y[ok]
    if len(t) < 64:
        return None
    dur = float(t[-1] - t[0])
    if dur <= 0 or np.mean(y[1:] != y[:-1]) < 0.5:            # held values (a setpoint, a counter): not a sensor
        return None
    if len(np.unique(y[:4096])) <= 2 and len(np.unique(y)) <= 2:   # two values (a flag, a heartbeat bit, a relay):
        return None                                            # a state that toggles, not a signal that oscillates
    n = int(min(1 << 16, max(256, len(t))))
    g = np.linspace(t[0], t[-1], n)
    v = np.interp(g, t, y)
    v = v - np.polyval(np.polyfit(g - g[0], v, 1), g - g[0])  # a trend is not an oscillation
    size = float(np.max(np.abs(v)))
    if not np.isfinite(size) or size <= 0:
        return None
    v = v / size                                               # the share needs no scale; 1e300 squared is not a number
    p = np.abs(np.fft.rfft(v * np.hanning(n))) ** 2
    f = np.fft.rfftfreq(n, d=dur / (n - 1))
    p[0] = 0
    total = float(p.sum())
    if total <= 0:
        return None
    fmin = 8.0 / dur                                           # at least 8 cycles in the run
    p[f < fmin] = 0
    k = int(np.argmax(p))
    if k == 0 or f[k] <= 0:
        return None
    share = float(p[max(0, k - 2):k + 3].sum() / total)       # the peak's band (the window spreads it over ~5 bins)
    amp = float(np.std(v)) * size * 2 * np.sqrt(2) * np.sqrt(share)  # peak-to-peak of the sine that carries that share
    if share < o["anyOsc"] / 100 or amp < 0.05 * span(y):
        return None
    where = changed(g - g[0], v, float(f[k]))
    a, b, swing = (0.0, dur, None) if where is None else where
    if swing is not None:                                      # its size where it swings - not spread over where it does not
        amp = 2 * swing * size
    return _result("oscillation", "warning", {"sig": name, "hz": _r(float(f[k])), "pp": _r(amp), "pct": round(100 * share), "u": _unit_words(name),
                                              **({"steady": 1} if where is None else {})},
                   float(t[0]) + a, [[float(t[0]) + a, float(t[0]) + b]], [name])


def changed(t: np.ndarray, v: np.ndarray, hz: float) -> Optional[Tuple[float, float, float]]:
    """Is the swing at `hz` the same all along? None: it is - that is what the signal is, no news. Else where it swings (over half
    of its largest size), the longest stretch of it, and how far it goes there: (from, to, size). `t` from 0, evenly spaced."""
    parts = int(min(12, t[-1] * hz / 2))                    # two cycles at least say a swing's size
    if parts < 4:
        return None
    sizes = []
    for u, w in zip(np.array_split(t, parts), np.array_split(v, parts)):
        x = np.c_[np.sin(2 * np.pi * hz * u), np.cos(2 * np.pi * hz * u), np.ones(len(u)), u - u[0]]
        c = np.linalg.lstsq(x, w, rcond=None)[0]
        sizes.append(float(np.hypot(c[0], c[1])))
    usual = float(np.median(sizes))
    # two parts in a row: one alone is a knock in it, which is another finder's
    off = [s > 2.0 * usual or s < 0.5 * usual for s in sizes]
    if not any(a and b for a, b in zip(off, off[1:])):
        return None
    # its size at each moment, over the two cycles around it: half of the largest at the very place it begins or ends
    n = len(t)
    k = min(n // 4, max(4, int(round(2.0 / hz / (t[1] - t[0])))))
    turn = v * np.exp(-2j * np.pi * hz * t)
    c = np.concatenate([[0], np.cumsum(turn)])
    i = np.arange(n)
    lo, hi = np.maximum(i - k // 2, 0), np.minimum(i - k // 2 + k, n)
    now = 2 * np.abs(c[hi] - c[lo]) / (hi - lo)
    on = now >= 0.5 * float(np.quantile(now, 0.95))
    edge = np.flatnonzero(np.diff(np.r_[0, on.astype(np.int8), 0]))
    a, b = max(zip(edge[::2], edge[1::2]), key=lambda r: r[1] - r[0])
    return float(t[a]), float(t[b - 1]), float(np.median(now[a:b]))


def commanded(t: np.ndarray, y: np.ndarray, hz: float) -> bool:
    """Does this command itself repeat at `hz` (a square wave of steps, a sine)? What answers it swings so because it was told to: that is
    no oscillation. Read as `oscillation` reads a signal, held values and all."""
    ok = np.isfinite(y) & np.isfinite(t)
    t, y = t[ok], y[ok]
    if len(t) < 16 or not t[-1] > t[0]:
        return False
    n = int(min(1 << 16, max(256, len(t))))
    g = np.linspace(t[0], t[-1], n)
    v = y[np.clip(np.searchsorted(t, g, "right") - 1, 0, len(y) - 1)]
    p = np.abs(np.fft.rfft((v - np.mean(v)) * np.hanning(n))) ** 2
    p[0] = 0
    k, total = int(round(hz * (t[-1] - t[0]) * n / (n - 1))), float(p.sum())
    return total > 0 and k > 0 and float(p[max(0, k - 2):k + 3].sum()) > 0.25 * total


def _held(yc: np.ndarray) -> bool:
    """A command that holds its value between jumps (a set point), not one that moves all the time (a stick, a
    trajectory): at most 5 % of its samples change."""
    return len(yc) > 2 and float(np.mean(np.diff(yc) != 0)) <= 0.05


def _wrap(name: str, e: np.ndarray, values: List[np.ndarray]) -> np.ndarray:
    """An angle that wraps (yaw, heading 0..360 or 0..2 pi): 359 and 1 are 2 apart, not 358 - by the report's own
    rule (svcore/compare.loop_angle_period), so the check and the report's pairs say the same error."""
    period = loop_angle_period(name, values)
    return (e + period / 2) % period - period / 2 if period else e


def related(t: np.ndarray, ref: np.ndarray, y: np.ndarray, blocks: int = 240) -> Optional[float]:
    """Does y move with ref, now or a while later? How many standard errors their correlation stands from none, y up to a
    tenth of the record behind: over SURE they are related. Two readings, the stronger counts: of their movements
    (differences of block means), and of their levels with the error two slow signals have by chance (Bartlett: two drifts
    look alike although neither knows of the other). None when it cannot be told - too short, or a command that hardly
    moves (then nothing could answer it)."""
    n = min(blocks, len(t) // 4)
    if n < 40:
        return None
    at = np.linspace(0, len(t), n + 1).astype(int)
    la, lb = (np.add.reduceat(v, at[:-1]) / np.diff(at) for v in (ref, y))
    a, b = np.diff(la), np.diff(lb)
    if np.count_nonzero(np.abs(a) > 1e-6 * (span(ref) or 1.0)) < 12 or not np.std(b) > 0:
        return None

    def most(p: np.ndarray, q: np.ndarray) -> float:
        best = 0.0
        for lag in range(0, n // 10 + 1):
            u, v = p[:len(p) - lag], q[lag:]
            su, sv = float(np.std(u)), float(np.std(v))
            if su > 0 and sv > 0:
                best = max(best, abs(float(np.mean((u - u.mean()) * (v - v.mean())))) / (su * sv))
        return best

    def own(p: np.ndarray) -> np.ndarray:                      # a signal's correlation with itself, by lag
        z = p - p.mean()
        f = np.fft.rfft(z, 2 * len(z))
        c = np.fft.irfft(f * np.conj(f))[:len(z)]
        return c / c[0]
    # a command that swings at one rate (a sine, a doublet train): y has that very rate, standing out of its neighbours -
    # a loop that swings hard at a rate of its own on top still shows the command's
    A, B = (np.abs(np.fft.rfft((v - v.mean()) * np.hanning(len(v)))) ** 2 for v in (la, lb))
    k = int(np.argmax(A))
    near = np.r_[B[max(1, k - 9):max(1, k - 2)], B[k + 3:k + 10]]
    if k >= 4 and A[k - 1:k + 2].sum() > 0.2 * A[1:].sum() and len(near) >= 7 and B[k] > 14.0 * float(np.median(near)):
        return SURE + 1.0
    chance = 1.0 + 2.0 * float(np.sum(own(la)[1:n // 2] * own(lb)[1:n // 2]))
    return max(most(a, b) * float(np.sqrt(len(a))), most(la, lb) / float(np.sqrt(max(chance, 1.0) / n)))


SURE = 4.5              # standard errors: unrelated noise passes it about once in a thousand pairs


def pair(cmd: Tuple[str, np.ndarray, np.ndarray], meas: Tuple[str, np.ndarray, np.ndarray],
         o: Dict[str, float] = DEFAULTS, tracked: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """`tracked`: how the response followed, as the report says it (reportparts.tracking over the same stretch): its error and its
    steps are said here in the same numbers. None: worked out here, a command that holds its value read as held."""
    (nc, tc, yc), (nm, tm, ym) = cmd, meas
    okc, okm = np.isfinite(yc) & np.isfinite(tc), np.isfinite(ym) & np.isfinite(tm)
    tc, yc, tm, ym = tc[okc], yc[okc], tm[okm], ym[okm]
    # a mode with no command (MANUAL): what the vehicle did then is no error of the loop - as the report's own pairs (reportparts.not_given)
    inside = (tm >= tc[0]) & (tm <= tc[-1]) & ~not_given(cmd[1], cmd[2], tm)
    if inside.sum() < 20 or len(tc) < 2:
        return []
    tm, ym = tm[inside], ym[inside]
    # the command as held (a command is in force until the next one - not a line drawn between two)
    i = np.clip(np.searchsorted(tc, tm, "right") - 1, 0, len(yc) - 1)
    ref = yc[i]
    sp = span(np.r_[yc, ym])
    e = _wrap(nm, ym - ref, [yc, ym])
    tr = tracked if tracked is not None else tracking(cmd[1:], meas[1:], nm, None, _held(yc))
    if tr.get("error"):
        return []
    rms, most, at_worst = tr["rms"], tr["max"], tr["tmax"]
    if rms is None:                                      # 1e200 squared is not a number: scaled first
        k = int(np.argmax(np.abs(e)))
        most, at_worst = float(abs(e[k])), float(tm[k])
        rms = most * float(np.sqrt(np.mean((e / (most or 1.0)) ** 2)))
    tail = tm >= tm[-1] - 0.1 * (tm[-1] - tm[0])
    bias = float(np.mean(e[tail]))
    level = "warning" if rms > o["anyTrkRms"] / 100 * sp or abs(bias) > o["anyTrkBias"] / 100 * sp else "ok"
    st = tr.get("steps") or 0
    # lecturer review 3.2: a command made of held steps is judged by its steps (overshoot, settling - below); its RMS
    # error is mostly the transient after each jump, so plain tracking says it but does not warn
    if st and _held(yc):
        level = "ok"
    if level == "warning":
        # WA-2: a pair is made of names; before its error is called a loop's, the two must have something in common.
        rel = related(tm, ref, ym)
        if rel is not None and rel < SURE:
            return [_result("noRelation", "warning", {"meas": nm, "cmd": nc}, None, [], [nm, nc])]
    out = [_result("tracking", level, {"meas": nm, "cmd": nc, "rms": _r(rms), "max": _r(most), "bias": _r(bias),
                                         "pct": round(100 * rms / sp), "u": _unit_words(nm)}, at_worst, [], [nm, nc])]
    if tr.get("read"):                                   # its steps: overshoot and settling (5 % of the step, wider on a noisy signal), each to the next step
        never = bool(tr["unsettled"])
        level = "warning" if tr["overshoot"] > o["anyOvershoot"] and not tr["noisy"] or never else "ok"
        # lecturer review 3.1: the band and the start (the step) are said
        vals = {"meas": nm, "n": tr["steps"], "os": _r(tr["overshoot"]), "band": _r(tr["band"]), "at": _r(tr["tOvershoot"])}
        if not never:
            vals.update(settle=_r(tr["settling"]), usual=_r(tr["settlingUsual"]), when=_r(tr["tSettling"], 5))
        # a step it never settles after (within 5 % or its own noise) is said as such - its own sentence
        far = not never and tr["settling"] > 2.0 * tr["settlingUsual"] and tr["read"] > 2      # one took much longer than the others: which
        at = tr["tSettling"] if never or far else tr["tOvershoot"]
        out.append(_result("stepNoSettle" if never else "stepResponse", level, {**vals, "slow": 1} if far else vals, at, [[at, at]], [nm, nc]))
    return out


def not_judged(signals: List[str], e: BaseException) -> Dict[str, Any]:
    """A check that broke on this data (numbers it was not written for), said as a finding: the other checks still
    run, and the answer is never a green "nothing found" over a check that did not happen."""
    return _result("notJudged", "warning", {"sig": " / ".join(signals) or "-", "msg": "%s: %s" % (type(e).__name__, e)},
                   signals=signals)


def _judge(failed: List[Dict[str, Any]], signals: List[str], check, *args):
    try:
        with np.errstate(all="ignore"):
            return check(*args)
    except FileClosed:
        raise
    except Exception as e:                                    # any failure of one check is that check's alone
        failed.append(not_judged(signals, e))
        return None


def profiles_dir() -> str:
    return os.path.join(os.path.expanduser("~"), ".signalviewer", "profiles")


def user_profiles(folder: Optional[str] = None) -> List[Dict[str, Any]]:
    """The user's profiles: every *.json in the folder - {"name", "match": ["regex", ...], "checks": [...]} - those
    that cannot be read are listed with their error (said, not dropped)."""
    out = []
    for p in sorted(glob.glob(os.path.join(folder or profiles_dir(), "*.json"))):
        try:
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict) and d.get("base") and "checks" not in d:
                d["checks"] = []                         # TM4: a vehicle profile's limits changed - {"base": "drone", "limits": {...}}
            if not isinstance(d, dict) or not isinstance(d.get("checks"), list):
                raise ValueError('expected {"name": ..., "checks": [...]} or {"name": ..., "base": "drone", "limits": {...}}')
            for i, c in enumerate(d["checks"], 1):
                bad = req.validate(c)
                if bad:
                    raise ValueError(f"check {i}: {bad}")
            out.append({"name": d.get("name") or os.path.splitext(os.path.basename(p))[0], "path": p,
                        "match": [str(m) for m in d.get("match") or []], "checks": d["checks"],
                        **({"base": str(d["base"]), "limits": d.get("limits") or {}} if d.get("base") else {})})
        except (OSError, ValueError) as e:
            out.append({"name": os.path.basename(p), "path": p, "error": str(e), "checks": []})
    return out


def matches(profile: Dict[str, Any], names: List[str]) -> bool:
    """A profile applies when each of its `match` patterns finds a signal (none given: every file)."""
    pats = profile.get("match") or []
    return all(any(re.search(p, n, re.I) for n in names) for p in pats)


def scan(run, pairs: bool = True, limits: Optional[Dict[str, float]] = None,
         names: Optional[Dict[str, Any]] = None, tracked: Optional[Callable[[str, str], Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """`tracked` (command, response) -> how it followed, as the report says it (app/loops.py). The "Any data" profile on one run. pairs=False: no commanded / measured analysis - a flight log's own profile
    judges its loops by the vehicle's rules (a pilot's stick is not a step to settle after)."""
    o = {**DEFAULTS, **{k: float(v) for k, v in (limits or {}).items() if k in DEFAULTS}}
    sigs = _numeric(run)
    found: List[Dict[str, Any]] = []
    failed: List[Dict[str, Any]] = []
    by = {n: (n, t, y) for n, t, y in sigs}
    # REV-S3 `names`: the recording's names file (its pairs, its "not a pair")
    made = setpoint_pairs([f"r/{n}" for n in by], {"r": names} if names else {}) if pairs else []
    answer = {p["setpoint"][2:]: p["measured"][2:] for p in made}
    off = off_state.off_in(run)
    left: Dict[Tuple[str, ...], List[str]] = {}             # the modes with no command -> the commands empty in them
    silent: Dict[Tuple[str, ...], List[str]] = {}           # the states a signal is not recorded in -> those signals
    for name, t, y in sigs:
        r = _judge(failed, [name], nonfinite, name, t, _f64(y))
        if not r:
            continue
        if name in off:
            # a command, or the answer to one that is empty with it (a loop that is not running)
            mine = name in answer or any(answer[c] == name and off.get(c) == off[name] for c in answer)
            (left if mine else silent).setdefault(tuple(off[name]), []).append(name)
        else:
            found.append(r)
    for code, groups in (("noCommand", left), ("offInState", silent)):
        for modes_, sigs_ in groups.items():
            found.append(_result(code, "ok", {"modes": ", ".join(modes_), "list": ", ".join(sigs_[:5]) + (" …" if len(sigs_) > 5 else "")}, signals=sigs_))
    osc = [r for r in (_judge(failed, [n], oscillation, n, t, _f64(y), o) for n, t, y in sigs) if r]
    # a loop told to swing answers so: no oscillation of it (the command's own swing is still said, where the command is one that moves all the time)
    to = {m: c for c, m in answer.items()}
    osc = [r for r in osc if not (r["vals"]["sig"] in to and commanded(by[to[r["vals"]["sig"]]][1], _f64(by[to[r["vals"]["sig"]]][2]), r["vals"]["hz"]))]
    osc.sort(key=lambda r: -r["vals"]["pct"])
    found += osc[:MAX_OSC]
    if len(osc) > MAX_OSC:                                  # the rest in one finding: how many, and which first
        rest = [r["vals"]["sig"] for r in osc[MAX_OSC:]]
        found.append(_result("oscillationMore", "warning", {"n": len(rest), "list": ", ".join(rest[:5]) + (" …" if len(rest) > 5 else "")}))
    for p in made[:MAX_PAIRS]:
        c, m = p["setpoint"][2:], p["measured"][2:]
        cmd, meas = ((by[k][0], by[k][1], _f64(by[k][2])) for k in (c, m))
        found += _judge(failed, [m, c], pair, cmd, meas, o, tracked(c, m) if tracked else None) or []
    return found + failed
