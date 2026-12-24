"""CC12: the automatic research for ANY file - the "Any data" profile. The flight-log health check (svcore/health.py)
is one profile among others, chosen for ArduPilot / MAVLink / PX4 logs; this one runs on every file, with no rules
written, and says what is worth a look. Conservative on purpose (a list full of findings is ignored):

  nonFinite     a numeric signal with NaN / Inf samples among its numbers (a division by zero, a lost sensor)
  oscillation   one frequency holds most of a signal's movement for many cycles (a limit cycle, a loop tuned too
                hot) - not noise (spread over all frequencies) and not a slow manoeuvre (a few cycles)
  tracking      a commanded / measured pair (svcore/reportparts.setpoint_pairs - Cmd / Pos, ATT.DesRoll / ATT.Roll):
                how far the measured value stays from its command (RMS, worst, the lasting offset)
  noRelation    a pair by its names whose measured value never answers its command, at any delay: an open loop, or two
                signals that are no pair - asked, instead of an RMS error between two things that are not related
  noCommand     (ok) a command left empty in whole modes (MANUAL: nobody commands the roll) - not lost samples
  stepResponse  the command's steps: overshoot and settling (svcore/requirements), the worst of the first few
                (stepNoSettle: one of them never settles within 5 % of the step, or the measured value's own noise)
  rule          a user profile's rule (a JSON file in the profiles folder - the checks file's entries, applied to
                every file whose signals match)

Each finding as health.py's: {code, level: ok | warning | error, vals, t, spans: [[t0, t1]...], signals}."""
import glob
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from svcore import requirements as req
from svcore.compare import loop_angle_period
from svcore.reportparts import setpoint_pairs, span

MAX_OSC = 5
MAX_PAIRS = 8
STEPS_PER_PAIR = 3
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
    spans = [[float(t[a]), float(t[min(b, len(t)) - 1])] for a, b in _runs(bad)][:20]
    first = float(t[np.flatnonzero(bad)[0]])
    return _result("nonFinite", "warning", {"n": n, "pct": _r(100 * n / len(y), 2), "sig": name}, first, spans, [name])


def oscillation(name: str, t: np.ndarray, y: np.ndarray, o: Dict[str, float] = DEFAULTS) -> Optional[Dict[str, Any]]:
    ok = np.isfinite(y) & np.isfinite(t)
    t, y = t[ok], y[ok]
    if len(t) < 64:
        return None
    dur = float(t[-1] - t[0])
    if dur <= 0 or np.mean(np.diff(y) != 0) < 0.5:             # held values (a setpoint, a counter): not a sensor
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
    return _result("oscillation", "warning", {"sig": name, "hz": _r(float(f[k])), "pp": _r(amp), "pct": round(100 * share), "u": _unit_words(name)},
                   float(t[0]), [[float(t[0]), float(t[-1])]], [name])


def _steps(tc: np.ndarray, yc: np.ndarray, hold: float = 0.5) -> List[int]:
    """The command's steps: a jump of 20 % of its span in one sample, then held (within 2 % of the span) for `hold` s
    at least - a set point changed, not a pilot's stick or a noisy command."""
    sp = span(yc)
    d = np.abs(np.diff(yc))
    out = []
    for i in np.flatnonzero(d > 0.2 * sp):
        k = int(i) + 1
        j = np.searchsorted(tc, tc[k] + hold)
        if j >= len(tc) or j - k < 5:
            continue
        if np.max(np.abs(yc[k:j] - yc[k])) <= 0.02 * sp:
            out.append(k)
    return out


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
         o: Dict[str, float] = DEFAULTS) -> List[Dict[str, Any]]:
    (nc, tc, yc), (nm, tm, ym) = cmd, meas
    okc, okm = np.isfinite(yc) & np.isfinite(tc), np.isfinite(ym) & np.isfinite(tm)
    tc, yc, tm, ym = tc[okc], yc[okc], tm[okm], ym[okm]
    inside = (tm >= tc[0]) & (tm <= tc[-1])
    if inside.sum() < 20 or len(tc) < 2:
        return []
    tm, ym = tm[inside], ym[inside]
    # the command as held (a command is in force until the next one - not a line drawn between two)
    i = np.clip(np.searchsorted(tc, tm, "right") - 1, 0, len(yc) - 1)
    ref = yc[i]
    sp = span(np.r_[yc, ym])
    e = _wrap(nm, ym - ref, [yc, ym])
    worst = int(np.argmax(np.abs(e)))
    top = float(abs(e[worst])) or 1.0                      # scaled before squaring: 1e200 squared is not a number
    rms = top * float(np.sqrt(np.mean((e / top) ** 2)))
    tail = tm >= tm[-1] - 0.1 * (tm[-1] - tm[0])
    bias = float(np.mean(e[tail]))
    level = "warning" if rms > o["anyTrkRms"] / 100 * sp or abs(bias) > o["anyTrkBias"] / 100 * sp else "ok"
    st = _steps(tc, yc)
    # lecturer review 3.2: a command made of held steps is judged by its steps (overshoot, settling - below); its RMS
    # error is mostly the transient after each jump, so plain tracking says it but does not warn
    if st and _held(yc):
        level = "ok"
    if level == "warning":
        # WA-2: a pair is made of names; before its error is called a loop's, the two must have something in common.
        rel = related(tm, ref, ym)
        if rel is not None and rel < SURE:
            return [_result("noRelation", "warning", {"meas": nm, "cmd": nc}, None, [], [nm, nc])]
    out = [_result("tracking", level, {"meas": nm, "cmd": nc, "rms": _r(rms), "max": _r(abs(e[worst])), "bias": _r(bias),
                                         "pct": round(100 * rms / sp), "u": _unit_words(nm)}, float(tm[worst]), [], [nm, nc])]
    # the first steps: overshoot and settling (5 % of the step) until the next step
    res = []
    sp = span(yc)
    for k in st[:STEPS_PER_PAIR]:
        a = tc[k]
        # until the command moves again (the next step, a ramp): what follows answers another command
        moved = np.flatnonzero(np.abs(yc[k:] - yc[k]) > 0.02 * sp)
        b = tc[k + moved[0]] if len(moved) else tc[-1]
        w = (tm >= a) & (tm < b)
        if w.sum() < 10:
            continue
        target = float(yc[k])
        y0 = float(yc[k - 1])                                   # the step is the command's: from its last value
        if abs(target - y0) < 0.2 * sp:
            continue
        tw, yw = tm[w], ym[w]
        if abs(float(yw[0]) - y0) > 0.1 * abs(target - y0):   # still on its way from the step before: not a step
            continue                                             # response that can be read
        # the measured value's own noise sets the smallest band that can be settled in (a noisy sensor is not a loop
        # that never settles): 5 % of the step, or three times the noise in the window's last quarter
        q = yw[tw >= tw[0] + 0.75 * (tw[-1] - tw[0])]
        noise = float(np.std(np.diff(q))) / np.sqrt(2) if len(q) > 3 else 0.0
        try:
            os_ = req.overshoot(np.r_[tw[0], tw], np.r_[y0, yw], target, 1e9, y0)
            band = max(abs(target - y0) * 0.05, 3 * noise)
            se = req.settle(tw, yw, target, band, 1e9)
        except req.RequirementError:
            continue
        res.append((float(a), os_["value"] or 0.0, se["value"], os_["at"], 100 * band / abs(target - y0)))
    if res:
        a, osv, sev, at, _b = max(res, key=lambda r: (r[1], r[2] if r[2] is not None else np.inf))
        never = any(r[2] is None for r in res)
        level = "warning" if osv > o["anyOvershoot"] or never else "ok"
        # lecturer review 3.1: the band (5 % of the step, wider on a noisy signal) and the start (the step) are said
        vals = {"meas": nm, "n": len(res), "os": _r(osv), "band": _r(max(r[4] for r in res)), "at": _r(a)}
        if not never:
            vals["settle"] = _r(max(r[2] for r in res))
        # a step it never settles after (within 5 % or its own noise) is said as such - its own sentence
        out.append(_result("stepNoSettle" if never else "stepResponse", level, vals, at if at is not None else a, [[a, a]], [nm, nc]))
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


def no_command(name: str, t: np.ndarray, y: np.ndarray, m: Tuple[np.ndarray, np.ndarray],
               states: List[Tuple[np.ndarray, np.ndarray, Dict[int, str]]]) -> Optional[List[str]]:
    """A command empty in whole stretches of a state (MANUAL, ATT_HOLD) while its measured value goes on is a command
    nobody gave, not lost samples: the names of those states, or None (then the holes are holes)."""
    good = np.flatnonzero(np.isfinite(y))
    if len(good) < 2:
        return None
    holes = [(a, b) for a, b in _runs(~np.isfinite(y)) if a > good[0] and b <= good[-1]]
    if not holes or len(t) < 3:
        return None
    tol = 2.5 * float(np.median(np.diff(t)))
    tm, ym = m
    for ts, code, labels in states:
        edges = ts[1:][np.diff(code) != 0]
        if not len(edges):
            continue
        inside: List[str] = []
        for a, b in holes:
            t0, t1 = float(t[a]), float(t[b])                       # the first empty sample, the first full one after
            w = (tm >= t0) & (tm < t1)
            if min(abs(edges - t0)) > tol or min(abs(edges - t1)) > tol or not w.any() or np.isfinite(ym[w]).mean() < 0.9:
                break
            for c in dict.fromkeys(code[(ts >= t0 + tol / 2) & (ts < t1 - tol / 2)].tolist()):
                word = labels.get(int(c), str(int(c)))
                if word not in inside:
                    inside.append(word)
        else:
            return inside or None
    return None


def scan(run, pairs: bool = True, limits: Optional[Dict[str, float]] = None,
         names: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """The "Any data" profile on one run. pairs=False: no commanded / measured analysis - a flight log's own profile
    judges its loops by the vehicle's rules (a pilot's stick is not a step to settle after)."""
    o = {**DEFAULTS, **{k: float(v) for k, v in (limits or {}).items() if k in DEFAULTS}}
    sigs = _numeric(run)
    found: List[Dict[str, Any]] = []
    failed: List[Dict[str, Any]] = []
    by = {n: (n, t, y) for n, t, y in sigs}
    # REV-S3 `names`: the recording's names file (its pairs, its "not a pair")
    made = setpoint_pairs([f"r/{n}" for n in by], {"r": names} if names else {}) if pairs else []
    answer = {p["setpoint"][2:]: p["measured"][2:] for p in made}
    shift = float(getattr(run, "time_offset", 0.0) or 0.0)
    states = [(np.asarray(s.time if s.time is not None else run.time) + float(getattr(s, "time_offset", 0.0) or 0.0) + shift,
               np.asarray(s.data), s.labels) for s in run.signals.values() if s.labels] if answer else []
    left: Dict[Tuple[str, ...], List[str]] = {}             # the modes with no command -> the commands empty in them
    for name, t, y in sigs:
        r = _judge(failed, [name], nonfinite, name, t, _f64(y))
        if not r:
            continue
        got = by.get(answer.get(name, ""))
        modes = _judge(failed, [name], no_command, name, t, _f64(y), (got[1], _f64(got[2])), states) if got and states else None
        if modes:
            left.setdefault(tuple(modes), []).append(name)
        else:
            found.append(r)
    for modes_, cmds in left.items():
        found.append(_result("noCommand", "ok", {"modes": ", ".join(modes_), "list": ", ".join(cmds[:5]) + (" …" if len(cmds) > 5 else "")}, signals=cmds))
    osc = [r for r in (_judge(failed, [n], oscillation, n, t, _f64(y), o) for n, t, y in sigs) if r]
    osc.sort(key=lambda r: -r["vals"]["pct"])
    found += osc[:MAX_OSC]
    if len(osc) > MAX_OSC:                                  # the rest in one finding: how many, and which first
        rest = [r["vals"]["sig"] for r in osc[MAX_OSC:]]
        found.append(_result("oscillationMore", "warning", {"n": len(rest), "list": ", ".join(rest[:5]) + (" …" if len(rest) > 5 else "")}))
    for p in made[:MAX_PAIRS]:
        c, m = p["setpoint"][2:], p["measured"][2:]
        cmd, meas = ((by[k][0], by[k][1], _f64(by[k][2])) for k in (c, m))
        found += _judge(failed, [m, c], pair, cmd, meas, o) or []
    return found + failed
