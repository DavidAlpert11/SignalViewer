"""N16 (owner, 2026-12-08): the guidance-navigation-control chain of one recording, end to end - what each stage is
recorded as and whether it is sound, each stage on its own:

    sixdof      the simulation's truth (a 6-DOF model) on its own: no NaN, time gaps or jumps; angles, rates, load
                factor, alpha / beta and speed inside sane bounds; not below where it started; no energy gained with the
                throttle at idle; the mass never growing; its position and velocity agreeing
    model       the model's data (aerodynamic coefficients, inertia, mass, centre of gravity, thrust table) - physically
                sensible: signs, ranges, the inertia triangle, the static margin, thrust rising with throttle
    sensors     each sensor against the truth: bias, noise, lag, rate, gaps
    navigation  each solution against the truth, against the other solutions, against itself and its IMU (navcheck) and
                against the IMU integrated to a track (svcore/ins.py, aided by the GPS)
    guidance    its loops by kind (acceleration per axis, altitude, climb, speed, course, path) and the path itself
                against its waypoints and target; the speed weight (TECS) per mode
    control     attitude and rate loops
    actuators   servos: command against feedback - delay, rate limit, saturation
    mixer       the mixing matrix fitted from the data, its type, the residual per output, outputs saturated
    mission     IN1: what the flight was for, judged against the site file beside the recording (svcore/site.py) - the
                points to inspect really seen by the sensor, the clearance kept from each body, and what the vehicle
                believes it covered (its navigation) against what it did (the truth)

`plan(names)` finds the chain from the signals' names alone (chain_names.json - the app reads the same words);
`check(plan, read, ...)` computes on every sample and gives each element a status: ok, limit (works, with a limitation:
saturation, a rate limit, a large overshoot), doubt (physically doubtful), error, inactive (a loop not in control in a
mode is not an error - N6), none (not checked: what to record). Reasons are codes with values; their words (en / he)
are app/reportparts_chain.py's. Pure numpy, no app imports."""
from __future__ import annotations

import csv
import json
import math
import os
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import navcheck as nc
from svcore import reportparts as rp
from svcore import reference
from svcore import site as st_
from svcore.autoevents import nav_error
from svcore.compare import _wrap
from svcore.firstchange import lag as find_lag
from svcore.overview import turning
from svcore.plain_names import FLAT_GROUPS, one_source, plain, tokens

Series = Tuple[np.ndarray, np.ndarray]
Reader = Callable[[str], Series]
WORDS: Dict[str, Any] = json.load(open(os.path.join(os.path.dirname(__file__), "chain_names.json"), encoding="utf-8"))
STAGES = ("sixdof", "model", "sensors", "navigation", "guidance", "control", "actuators", "mixer", "mission")
RANK = {"error": 4, "doubt": 3, "limit": 2, "ok": 1, "inactive": 1, "partial": 1, "none": 0}

# the defaults of every bound (the request's opts override; the app's Settings ▸ Events found by themselves)
DEFAULTS: Dict[str, float] = {
    "rollMax": 75.0, "pitchMax": 60.0, "alphaMin": -10.0, "alphaMax": 20.0, "betaMax": 15.0, "nzMin": -2.0, "nzMax": 6.0,
    "rateMax": 300.0, "speedMax": 350.0, "belowStart": 5.0, "boundMin": 0.2,
    "trkFrac": 10.0, "trkMin": 0.5, "trkDelay": 1.0, "trkErr": 2.0, "overshoot": 30.0, "satShare": 2.0,
    "navErr": 10.0, "wpRadius": 50.0, "xtrack": 100.0, "miss": 30.0,
    # GN1: the altitude at a waypoint against the planned one (m); how far a circle flown keeps from its own circle (m)
    "wpAltErr": 10.0, "orbitErr": 20.0,
    # GN2: a solution's velocity (m/s, RMS per axis) and attitude (deg, RMS per axis) against the truth; a jump in position
    # its motion does not explain (m); a filter's test ratio over 1 more than this share of the time (%)
    "navVelErr": 1.0, "navAttErr": 5.0, "navJump": 5.0, "innovShare": 2.0,
    # GN2: an IMU axis against the truth - a gyro's bias (deg/s, in the truth's own unit), an accelerometer's (m/s²), a
    # scale factor off 1 (%, every sensor)
    "biasGyro": 1.0, "biasAcc": 0.5, "scaleErr": 5.0,
    # GN3: an acceleration command against the acceleration achieved - the RMS error over this share of the command's span (%)
    "accErr": 20.0,
    "mixLeak": 20.0,
    # GN7: a frequency sweep - judged where the coherence is at least cohMin; margins (dB, °); a resonance's rise and two
    # sweeps of one path apart (dB)
    "cohMin": 0.6, "gmMin": 6.0, "pmMin": 45.0, "resDb": 6.0, "repDb": 3.0,                                    # GN5: the mixer's round trip - one axis leaking into another, % of its own
    "r2": 0.95, "endHeight": 10.0,
    # IN6: [[chain fidelity]] - a measure of the simulation and the test differs beyond this share (%)
    "fidelityTol": 30.0,
    # a sensor against the truth: the bias that is an error, per quantity (m, deg, m/s, m, m), the delay and the gap
    # that are a limitation (s)
    "biasAlt": 5.0, "biasHeading": 5.0, "biasSpeed": 2.0, "biasRange": 2.0, "biasPos": 10.0, "sensorLag": 0.5, "sensorGap": 1.0,
    # the magnetic declination where the recording was made (deg, east positive): a magnetometer's heading is magnetic,
    # the truth's yaw is from true north
    "magDecl": 0.0,
    # 1: the model's coefficients are judged by the signs and sizes usual for a stable aeroplane; 0: only what physics
    # requires (mass, inertia, the CG's limits) - an airframe unstable by design
    "modelSigns": 1.0,
}
# the navigation's bounds: left as they are, no number decides - what is a gap is read from the recording (metres and seconds
# of flight against the usual error of the vehicle's GNSS, or the uncertainty the filter logs of itself: svcore/nav_judge.py);
# another number is a person's own limit: it beats that rule, and is named
BY_ITSELF = ("navErr", "navVelErr", "navAttErr", "navJump")


def own_limit(o: Dict[str, float], key: str) -> Optional[float]:
    """The person's own limit for a navigation bound; None: none was set, the recording's own measure decides."""
    return None if o[key] == DEFAULTS[key] else o[key]


# a sensor quantity's bias bound among the options
BIAS_UNIT = {"alt": "m", "heading": "deg", "speed": "m/s", "range": "m", "position": "m"}
BIAS_OF = {"alt": "biasAlt", "heading": "biasHeading", "speed": "biasSpeed", "range": "biasRange", "position": "biasPos"}


def options(opts: Optional[Dict] = None) -> Dict[str, float]:
    """the bounds in force: the defaults with the caller's own (a name that is not a bound, or a value that is not a
    number, is left out; an on / off bound may come as true / false)"""
    return {**DEFAULTS, **{k: float(v) for k, v in (opts or {}).items() if k in DEFAULTS and isinstance(v, (int, float))}}


def _f(x) -> np.ndarray:
    return np.asarray(x, dtype=np.float64)


def _num(v) -> Optional[float]:
    return None if v is None or not math.isfinite(float(v)) else float(v)


def worst(statuses: Sequence[str]) -> str:
    return max(statuses, key=lambda s: RANK.get(s, 0)) if statuses else "none"


# ------------------------------------------------------------------------------------------------ names

def _norm(seg: str) -> str:
    """a segment as a word: lower case, an index [0] or a trailing number taken off"""
    return re.sub(r"\d+$", "", re.sub(r"\[[^\]]*\]$", "", seg.lower())).strip("_") or seg.lower()


def split(name: str) -> Tuple[List[str], str]:
    """'gdn.acc_y_cmd [m/s²]' -> (['gdn'], 'acc_y_cmd'): the group's words and the leaf"""
    segs = [s for s in re.split(r"[./]", rp.bare(name)) if s]
    return [_norm(s) for s in segs[:-1]], (segs[-1].lower() if segs else "")


def _tail(name: str) -> str:
    """The last segment of a name, "." or "/" between them."""
    return re.split(r"[./]", name)[-1]


def split_plain(name: str) -> Tuple[List[str], str]:
    """`split` of the name in plain words (svcore/plain_names.py) - asked where the name as written says nothing: attctl_roll,
    guidanceHeadingDeg, a German or a Hebrew name; a first word that is a stage or a sensor stands for a group."""
    g, leaf = split(plain(rp.bare(name)))
    tk = leaf.split("_")
    if not g and len(tk) > 1 and tk[0] in FLAT_GROUPS:
        return [_norm(tk[0])], "_".join(tk[1:])
    return g, leaf


def _word_in(words: Sequence[str], group: Sequence[str]) -> bool:
    return any(g in words for g in group)


def kind_of(leaf: str, group: Sequence[str] = ()) -> Optional[str]:
    """the loop's kind from the measured value's leaf (whole, then its _ parts in order); a rate group -> rate"""
    if _word_in(WORDS["rate_groups"], group):
        return "rate"
    leaf = leaf.lower()
    for k, ws in WORDS["kinds"].items():
        if leaf in ws:
            return k
    for tok in [x for x in leaf.split("_") if len(x) > 1]:      # a single letter is a kind only as the whole leaf
        for k, ws in WORDS["kinds"].items():
            if tok in ws:
                return k
    return None


def layer_of(group: Sequence[str], kind: Optional[str]) -> str:
    """the innermost group word of a layer wins; else the kind decides (guidance / control / actuators)"""
    for g in reversed(list(group)):
        for layer, ws in WORDS["layers"].items():
            if g in ws:
                return "actuators" if layer == "mixer" else layer
    if kind in WORDS["guidance_kinds"]:
        return "guidance"
    if kind == "actuator":
        return "actuators"
    return "control"


def _axis(leaf: str) -> Optional[str]:
    for ax, ws in WORDS["mixer_axes"].items():
        if leaf in ws:
            return ax
    return None


def sensor_of(group: Sequence[str]) -> Optional[str]:
    for g in group:
        for s, ws in WORDS["sensors"].items():
            if g in ws:
                return s
    return None


def quantity_of(leaf: str) -> Optional[str]:
    for q, ws in WORDS["sensor_quantities"].items():
        if leaf in ws:
            return q
    for tok in [x for x in leaf.split("_") if x]:
        for q, ws in WORDS["sensor_quantities"].items():
            if tok in ws and q not in ("acc", "gyro"):
                return q
    return None


MODEL_GROUPS = ("aero", "inertia", "cg", "thrust", "mass", "model")


def plan(ids: Sequence[str], objects: Optional[Sequence[Dict]] = None, states: Sequence[str] = ()) -> Dict:
    """The chain of one file from its signal ids ("<runId>/<name>"): loops (each command / response pair with its kind
    and layer), unpaired actuator outputs, the mixer's inputs, the speed weight, the sensors, the model's signals, and the
    objects (svcore/objects.detect candidates: truth, navigation, receivers, waypoints / targets). `states`: the ids
    of state signals (a mode is not a loop)."""
    st = set(states)
    # REV-S3: the recording's names file - a signal left out of everything found, a signal that is a state
    if rp.NAMES_OF is not None:
        for rid in dict.fromkeys(i[:i.find("/")] for i in ids):
            n = rp.NAMES_OF(rid) or {}
            gone = {f"{rid}/{x}" for x in n.get("ignore") or []}
            ids = [i for i in ids if i not in gone]
            st |= {f"{rid}/{x}" for x in n.get("states") or []}
    names = {i: i.split("/", 1)[1] for i in ids}
    whole = one_source(list(names.values()))
    names = {i: whole.get(n, n) for i, n in names.items()}      # one source in several frames (CAN): one group
    pairs = [q for q in rp.setpoint_pairs([i for i in ids if i not in st]) if q["measured"] not in st]
    in_pairs = {x for q in pairs for x in (q["setpoint"], q["measured"])}
    loops = []
    for q in pairs:
        g, leaf = split(names[q["measured"]])
        k0, (g2, leaf2) = kind_of(leaf, g), split_plain(names[q["measured"]])
        k = k0 or kind_of(leaf2, g2) or "other"
        known = any(x in ws for x in g for ws in WORDS["layers"].values())
        layer = layer_of(g if known else g2, k)
        if layer == "actuators" and k != "throttle":
            k = "actuator"                              # under act. / servo.: a surface, whatever its leaf says
        loops.append({"setpoint": q["setpoint"], "measured": q["measured"], "kind": k, "layer": layer,
                      "name": rp.bare(names[q["measured"]])})
    mixer: Dict[str, Any] = {"inputs": {}, "outputs": []}
    weight = None
    sensors: List[Dict] = []
    model: List[str] = []
    truth_ = next((o for o in objects or [] if o.get("cls") == "truth" and not o.get("aim")), None)
    pre = (truth_ or {}).get("prefix") or ""                 # a truth called `model`: its flight, not the model's data
    own = (pre + ".", pre + "/", pre + "_") if pre else ()
    outputs: List[str] = []
    for i in ids:
        if i in st:
            continue
        g, leaf = split(names[i])
        if leaf in WORDS["speed_weight"] or rp.bare(names[i]).lower().replace(".", "_") in WORDS["speed_weight"]:
            weight = weight or i
            continue
        if g and g[0] in MODEL_GROUPS and not (own and names[i].startswith(own)):
            model.append(i)
            continue
        if g and _word_in(WORDS["layers"]["mixer"], g) and i not in in_pairs:
            ax = _axis(leaf)
            if ax and ax not in mixer["inputs"]:
                mixer["inputs"][ax] = i
                continue
        if g and _word_in(WORDS["layers"]["actuators"], g) and i not in in_pairs:
            outputs.append(i)
            continue
        if i in in_pairs:
            continue
        s = sensor_of(g)
        if not s:
            g, leaf = split_plain(names[i])
            s = sensor_of(g)
        if s and s != "gps":
            # GN2: a three-axis magnetometer (its x / y / z) is one heading, levelled by the attitude
            q_ = "magvec" if s == "mag" and leaf.lower() in WORDS["mag_axes"] else quantity_of(leaf)
            if q_:
                sensors.append({"sensor": s, "quantity": q_, "id": i, "name": rp.bare(names[i])})
    # the mixer's outputs: each servo's command (what the mixer wrote), then actuator outputs with no feedback
    servo_cmds = [lp["setpoint"] for lp in loops if lp["layer"] == "actuators"]
    if len(mixer["inputs"]) >= 2:
        mixer["outputs"] = servo_cmds + outputs
    objs = list(objects or [])
    receivers = [o for o in objs if o.get("cls") == "receiver" and not o.get("aim")]
    for o in receivers:
        sensors.append({"sensor": "gps", "quantity": "position", "object": o["name"], "name": o["name"]})
    out = {"loops": loops, "outputs": outputs, "mixer": mixer if mixer["outputs"] else None, "speedWeight": weight,
           "sensors": sensors, "model": model,
           "truth": next((o for o in objs if o.get("cls") == "truth" and not o.get("aim")), None),
           "truths": [o for o in objs if o.get("cls") == "truth" and not o.get("aim")],         # (two vehicles in one recording: each its own)
           "navigation": [_with_std(o, ids, names) for o in objs if o.get("cls") == "navigation" and not o.get("aim")],
           "receivers": receivers,
           "waypoints": [o for o in objs if o.get("aim") == "waypoint"],
           "missions": mission_lists(objs, ids),
           "targets": [o for o in objs if o.get("aim") in ("target", "impact")]}
    out["stages"] = found_stages(out)
    return out


def stated(obj: Optional[Dict], ids: Sequence[str], kind: str, names: Optional[Dict[str, str]] = None) -> Optional[str]:
    """IN6: the id of the uncertainty (one sigma) an object logs of itself - of its `kind` (chain_names.json
    stated_accuracy: pos, ground, height, vel, att, heading) - beside its own signals; None: it logs none."""
    pick = next((x for r in ("lat", "vn", "yaw", "roll", "px") for x in [((obj or {}).get("picks") or {}).get(r)] if x), None)
    if not pick:
        return None
    names = names or {}
    rid = pick["id"][:pick["id"].find("/")]
    group = split(names.get(pick["id"], pick["id"].split("/", 1)[-1]))[0]
    rx = re.compile(r"^(?:%s)$" % WORDS["stated_accuracy"][kind])
    for i in ids:
        if i.startswith(rid + "/"):
            g, leaf = split(names.get(i, i.split("/", 1)[-1]))
            if g == group[:len(g)] and g and rx.match(leaf.replace("-", "_")):
                return i
    return None


def sigma_at(t: np.ndarray, i: Optional[str], read: Reader) -> Optional[np.ndarray]:
    """What `stated` found, at times t (NaN where it says nothing)."""
    if i is None:
        return None
    ts, y = (_f(x) for x in read(i))
    ok = np.isfinite(y) & (y > 0)
    if ok.sum() < 2:
        return None
    y = np.interp(t, ts[ok], y[ok], left=np.nan, right=np.nan)
    return np.sqrt(y) if re.search(r"var|cov", split(i.split("/", 1)[-1])[1]) else y


def _with_std(nav: Dict, ids: Sequence[str], names: Dict[str, str]) -> Dict:
    """the navigation object with `std`: the id of its own uncertainty of the place, when it logs one"""
    i = stated(nav, ids, "pos", names) or stated(nav, ids, "ground", names)
    return {**nav, "std": i} if i else nav


def nav_consistency(truth: Sequence[Series], nav: Sequence[Series], std: Series) -> Optional[Dict]:
    """IN6: is the filter's own uncertainty right? The 3-D error against the truth, in its sigmas, on the truth's samples:
    the share within 1 and within 3 sigma, the median ratio. A consistent filter keeps the error mostly within 3 sigma
    (a 3-D error of 3 independent sigmas is within 3 about 97 % of the time); `over` - overconfident: the error is
    beyond 3 sigma more than a tenth of the time (it trusts itself too much: a fusion would weigh it too high);
    `under` - pessimistic: the error never reaches a third of its sigma (it gives up accuracy it has)."""
    g = _f(truth[0][0])
    on = lambda s: np.interp(g, _f(s[0]), _f(s[1]), left=np.nan, right=np.nan)       # noqa: E731
    lat_t, lon_t = _f(truth[0][1]), _f(truth[1][1])
    lat0 = float(np.nanmedian(lat_t))
    dn, de = nc.metres(on(nav[0]) - lat_t, on(nav[1]) - lon_t, lat0)
    dd = (on(nav[2]) - _f(truth[2][1])) if len(truth) > 2 and len(nav) > 2 else np.zeros(len(g))
    d = np.sqrt(dn ** 2 + de ** 2 + np.nan_to_num(dd) ** 2)
    sg = on(std)
    ok = np.isfinite(d) & np.isfinite(sg) & (sg > 0)
    if ok.sum() < 10:
        return None
    r = d[ok] / sg[ok]
    out: Dict[str, Any] = {"in1": round(float(np.mean(r <= 1)) * 100, 1), "in3": round(float(np.mean(r <= 3)) * 100, 1),
           "ratio": round(float(np.median(r)), 2), "n": int(ok.sum())}
    out["out"] = round(100 - out["in3"], 1)
    out["verdict"] = "over" if out["in3"] < 90 else ("under" if float(np.max(r)) < 1 / 3 else "ok")
    return out


def mission_lists(objs: Sequence[Dict], ids: Sequence[str]) -> List[Dict]:
    """GN1: an aimed position recorded with a sequence number or a command id beside it (`chain_names.json`
    mission_item: CMD.Lat with CMD.CNum and CMD.CId, a planner's wp_seq...) - a mission's items, read as a list when the
    data says so (chain_path.is_list). A waypoint object gets its siblings too (a radius, a sequence)."""
    out = []
    for o in objs:
        if o.get("aim") not in ("waypoint", "command"):
            continue
        pre = o.get("prefix") or o.get("name") or ""
        sib: Dict[str, str] = {}
        for i in ids:
            nm = i.split("/", 1)[1] if "/" in i else i
            if not nm.startswith(pre + ".") and not nm.startswith(pre + "/") and not nm.startswith(pre + "_"):
                continue
            leaf = re.sub(r"\s*\[[^\]]*\]$", "", nm[len(pre) + 1:]).lower()
            for role, words in WORDS["mission_item"].items():
                if isinstance(words, list) and leaf in words and role not in sib:
                    sib[role] = i
        o["siblings"] = sib
        if o.get("aim") == "command" and (sib.get("seq") or sib.get("cmd")):
            out.append(o)
    return out


def found_stages(p: Dict) -> List[str]:
    """the stages a plan has something of (the model also when a parameters file is beside the recording: the caller)"""
    have = {
        "sixdof": p.get("truth") is not None,
        "model": bool(p.get("model")) or bool(p.get("modelFile")),
        "sensors": bool(p.get("sensors")),
        "navigation": bool(p.get("navigation")),
        "guidance": any(lp["layer"] == "guidance" for lp in p["loops"]) or bool(p.get("waypoints") or p.get("targets") or p.get("missions")) or bool(p.get("speedWeight")),
        "control": any(lp["layer"] == "control" for lp in p["loops"]),
        "actuators": any(lp["layer"] == "actuators" for lp in p["loops"]) or bool(p.get("outputs")),
        "mixer": p.get("mixer") is not None,
        "mission": bool(p.get("siteFile") or p.get("site")),
    }
    return [s for s in STAGES if have[s]]


def is_chain(p: Dict) -> bool:
    """FI 6: a recording is checked as a run (End to end, the chain's report, its stages' tabs) when it has evidence of a
    vehicle - every stage it has is judged by itself, a stage it has not is said (owner, 2026-12-25: 'recordings with parts
    missing too'): a guidance stage; a truth with a motion of its own; a navigation solution with something beside it; loops
    that hold an attitude or a body rate. Two command / response pairs and an output (a pump's speed and current, a
    bench's valves) are loops, not a guidance-navigation-control chain."""
    t = p.get("truth")
    # a speed that is held is a pump's and a motor's as well: alone it says nothing of a vehicle
    guided = bool(p.get("waypoints") or p.get("targets") or p.get("missions") or p.get("speedWeight")) \
        or any(lp["layer"] == "guidance" and (lp["kind"] != "speed" or _word_in(WORDS["layers"]["guidance"], split_plain(lp["name"])[0])) for lp in p["loops"])
    return (guided or t is not None and (bool(p.get("navigation")) or any((t.get("picks") or {}).get(k) for k in ("vn", "ve", "roll")))
            or len(p.get("navigation") or []) > 1 or bool(p.get("navigation")) and bool(p.get("receivers"))
            or any(lp["kind"] in ("attitude", "rate") and lp["layer"] == "control" for lp in p["loops"]))


# ------------------------------------------------------------------------------------------------ small measures

def gaps(t: np.ndarray, y: Optional[np.ndarray] = None) -> Dict:
    """the sampling: rate (Hz, from the median step), the gaps longer than 3 steps (and 0.2 s), the longest - on the
    samples with a value (an empty cell is no sample). A count of lost samples - how well a sensor delivers, a single one lost for
    longer than three steps too - not where nothing is drawn: that is svcore/holes.py."""
    t = _f(t)
    if y is not None:
        t = t[np.isfinite(_f(y))]
    if len(t) < 3:
        return {"rate": None, "gaps": 0, "longest": 0.0, "at": None}
    dt = np.diff(t)
    med = float(np.median(dt[dt > 0])) if np.any(dt > 0) else 0.0
    big = np.flatnonzero(dt > max(3 * med, 0.2))
    k = int(big[np.argmax(dt[big])]) if len(big) else None
    return {"rate": (1.0 / med) if med > 0 else None, "gaps": int(len(big)), "longest": float(dt[k]) if k is not None else 0.0,
            "at": float(t[k]) if k is not None else None, "step": med}


def saturation(t, y, min_s: float = 0.5) -> Dict:
    """how long a signal is pinned at its largest or smallest value (within 0.2 % of its span), in runs of `min_s` s or
    longer: the share of the time, the edge and its value - an actuator at its stop. A stop held from the recording's
    first sample or to its last is the actuator at rest (disarmed, before its first movement, after landing - OR-S4b:
    "RCOU.C1 at its minimum 9.9 % of the time" was the motors before take-off): neither counted nor in the time the
    share is of; `idle` says how long it was."""
    t, y = _f(t), _f(y)
    ok = np.isfinite(y)
    t, y = t[ok], y[ok]
    if len(t) < 5:
        return {"share": 0.0}
    full = float(np.max(y) - np.min(y))
    if full <= 0:
        return {"share": 0.0}
    tol = 0.002 * full
    best: Dict = {"share": 0.0, "longest": 0.0, "edges": {}}
    ext = {e: np.abs(y - v) <= tol for e, v in (("max", float(np.max(y))), ("min", float(np.min(y))))}
    # at rest: the stop the recording starts at, from the first sample, and the same stop back from the last one
    rest = next((m for m in ext.values() if m[0] and not m.all()), None)
    first = int(np.argmin(rest)) if rest is not None else 0
    last = len(y) - 1 - int(np.argmin(rest[::-1])) if rest is not None and rest[-1] else len(y) - 1
    total = float(t[last] - t[first]) or 1.0
    idle = float(t[first] - t[0]) + float(t[-1] - t[last])
    if idle > 0:
        best["idle"] = idle
    for edge, v in (("max", float(np.max(y))), ("min", float(np.min(y)))):
        m = ext[edge].copy()
        m[:first] = False
        m[last + 1:] = False
        d = np.diff(np.r_[False, m, False].astype(np.int8))
        runs = [(a, b) for a, b in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)) if t[b - 1] - t[a] >= min_s and not turning(y, int(a), int(b), v, tol)]
        held = sum(float(t[b - 1] - t[a]) for a, b in runs)
        if runs:
            best["edges"][edge] = {"value": v, "share": held / total}
        if held / total > best["share"]:
            best.update(longest=max((float(t[b - 1] - t[a]) for a, b in runs), default=0.0) / total, share=held / total, edge=edge, value=v, t0=float(t[runs[0][0]]) if runs else None, runs=len(runs))
    return best


def fastest(t: np.ndarray, y: np.ndarray) -> Optional[float]:
    """The largest rate of a signal from one of its samples to the next (per s) - what its line shows when zoomed in. Two samples at
    (almost) one time are no rate."""
    t, y = _f(t), _f(y)
    ok = np.isfinite(t) & np.isfinite(y)
    dt, dy = np.diff(t[ok]), np.abs(np.diff(y[ok]))
    use = dt > 0.1 * float(np.median(dt)) if len(dt) else dt > 0
    return float(np.max(dy[use] / dt[use])) if use.any() else None


def rate_limit(cmd: Series, fb: Series) -> Dict:
    """a servo moving at most at some rate: its feedback's rate near its largest while the command is well ahead of it -
    the largest rate (per s) and the share of the time it held the servo back"""
    tf, yf = _f(fb[0]), _f(fb[1])
    ok = np.isfinite(yf)
    tf, yf = tf[ok], yf[ok]
    if len(tf) < 10:
        return {"rate": None, "share": 0.0}
    c = rp.on_grid(_f(cmd[0]), _f(cmd[1]), tf, False)
    r = np.gradient(yf, tf)
    top = float(np.percentile(np.abs(r[np.isfinite(r)]), 99.5))
    if top <= 0:
        return {"rate": None, "share": 0.0}
    behind = np.abs(c - yf) > 0.05 * rp.span(c)
    on = (np.abs(r) >= 0.9 * top) & behind
    dt = np.diff(tf, append=tf[-1])
    share = float(dt[on].sum()) / (float(tf[-1] - tf[0]) or 1.0)
    # a real limit: the top rate is held (several samples in a run at it), not one noisy spike
    return {"rate": top, "share": share if on.sum() >= 5 else 0.0}


def _stretches(t: np.ndarray, bad: np.ndarray, min_s: float) -> List[Dict]:
    d = np.diff(np.r_[False, bad, False].astype(np.int8))
    out = []
    for a, b in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)):
        if t[b - 1] - t[a] >= min_s or (b - a >= 2 and min_s <= 0):
            out.append({"t0": float(t[a]), "t1": float(t[b - 1])})
    return out


# ------------------------------------------------------------------------------------------------ loops

WRAPS = ("course", "heading", "hdg", "yaw", "psi", "chi", "track", "bearing")


def _loop_name(lp: Dict, sp: Series, ms: Series) -> str:
    """the name the tracking measures go by - a course or a heading with no unit gets one, so it wraps at 360° (2π)"""
    name = lp["name"]
    if name.rstrip().endswith("]"):
        return name
    leaf = _tail(name).lower()
    if lp["kind"] == "course" or any(w in leaf.split("_") for w in WRAPS):
        big = max((float(np.nanmax(np.abs(_f(v)))) for v in (sp[1], ms[1]) if np.isfinite(_f(v)).any()), default=0.0)
        return f"{name} [{'deg' if big > 6.4 else 'rad'}]"
    return name


def check_loop(lp: Dict, read: Reader, is_state: Callable[[str], bool], modes, o: Dict, excused: Sequence[str] = ()) -> Dict:
    """One command / response pair: how it followed (rp.tracking), where it did not (rp.poor_tracking, per mode - a loop
    not in control there is inactive), and for an actuator its saturation and rate limit. A stretch off the command is
      - an error when it lasts `trkErr` s or more and the response does not close on its command at a steady rate;
      - a limitation when it closes steadily (the response at its own rate limit: a climb at its largest climb rate)
        or is brief (a loop slower than its command's steps);
    steps taken in a mode where the loop is not in control do not count for the overshoot."""
    sp, ms = read(lp["setpoint"]), read(lp["measured"])
    ms, um = rp.in_command_unit(lp["setpoint"], lp["measured"], ms)      # OR-N6: rad/s against deg/s compared in one unit
    st = is_state(lp["setpoint"])
    name = _loop_name(lp, sp, ms)
    tr = rp.tracking(sp, ms, name, None, st)
    if tr.get("error"):
        return {**_el(lp, "none"), "why": [("unreadable", {"e": tr["error"]})]}
    tr.pop("e", None)
    if tr.get("max") == 0 and tr.get("rms") == 0:   # TM2 (spec ★ A4): a response identical to its command is the same
        return {**_el(lp, "none"), "why": [("copy", {})]}    # channel recorded twice - not a loop that followed, not judged
    pt = rp.poor_tracking(sp, ms, name, st, o["trkFrac"] / 100, o["trkMin"], max_delay=o["trkDelay"], modes=modes, frozen=True)
    spans = pt.get("spans", [])
    for s in spans:                                   # the speed weight: pitch holds the speed there, not the height
        if s["status"] == "error" and s.get("mode") in excused:
            s.update(status="inactive", why="spdweight")
    # the error over time (as poor_tracking: the steady delay taken out, angles wrapped) - to see how a stretch behaves
    ts, ys, tm, ym = _f(sp[0]), _f(sp[1]), _f(ms[0]), _f(ms[1])
    c = rp.command_at(ts, ys, tm - float(pt.get("delay") or 0.0), st)
    per = rp.loop_angle_period(name, [ys, ym])
    e = _wrap(ym - c, per) if per else ym - c
    # a loop answers late, every time: with no limit of the person's, a stretch is a departure only where the loop did
    # something it does not usually do in this recording (svcore/loop_usual.py)
    usual = None
    if all(own_limit(o, k) is None for k in ("trkFrac", "trkMin", "trkErr", "trkDelay")):
        from svcore.loop_usual import own_spans
        spans, usual = own_spans(sp, ms, name, st, spans, modes)
    # an actuator moving at its top rate through a stretch is held back by its rate limit, not failing
    top_rate = None
    if lp["layer"] == "actuators":
        okm = np.isfinite(ym)
        if okm.sum() > 10:
            rr = np.abs(np.gradient(ym[okm], tm[okm]))
            top_rate = (tm[okm], rr, float(np.percentile(rr, 99.5)))
    for s in spans:
        if s["status"] != "error" or "times" in s:
            continue
        if top_rate is not None and top_rate[2] > 0:
            tr_, rr, top = top_rate
            w = (tr_ >= s["t0"]) & (tr_ <= s["t1"])
            if w.sum() >= 3 and float(np.mean(rr[w] >= 0.9 * top)) >= 0.4:
                s.update(status="limit", why="rate")
                continue
        m = (tm >= s["t0"]) & (tm <= s["t1"]) & np.isfinite(e)
        ae = np.abs(e[m])
        if len(ae) >= 5:
            # closing: the error mostly falling (smoothed over a tenth of the stretch: noise is not a rise) and its last
            # fifth well under its first
            k = max(3, len(ae) // 10)
            sm = np.convolve(ae, np.ones(k) / k, "valid") if len(ae) > k else ae
            closing = float(np.mean(np.diff(sm) < 0)) if len(sm) > 2 else 0.0
            q = max(1, len(ae) // 5)
            a0, a1 = float(np.mean(ae[:q])), float(np.mean(ae[-q:]))
            if closing >= 0.7 and a1 < 0.6 * a0:
                rate = float((a0 - a1) / max(s["t1"] - s["t0"], 1e-9))
                s.update(status="limit", why="closing", rate=rate)
                continue
        if s["t1"] - s["t0"] < o["trkErr"]:
            s.update(status="limit", why="brief")
    bad = [s for s in spans if s["status"] == "error"]
    lim = [s for s in spans if s["status"] == "limit"]
    inactive_modes = [m["mode"] for m in pt.get("modes", []) if m.get("inactive")] + list(excused)
    inactive = sorted({s.get("mode") or s.get("why") or "" for s in spans if s["status"] == "inactive"})
    why: List[Tuple[str, Dict]] = []
    status = "ok"
    if bad:
        status = "error"
        worst_ = max(bad, key=lambda s: s["peak"])
        why.append(("poor", {"n": len(bad), "t0": bad[0]["t0"], "t1": bad[0]["t1"], "peak": worst_["peak"], "tPeak": worst_["tPeak"],
                             "u": um.get("a") or um.get("b") or "",     # A9: the largest error with its unit
                             "time": sum(s["t1"] - s["t0"] for s in bad)}))
    closes = [s for s in lim if s.get("why") == "closing"]
    brief = [s for s in lim if s.get("why") == "brief"]
    rated = [s for s in lim if s.get("why") == "rate"]
    if closes:
        status = worst([status, "limit"])
        why.append(("closing", {"n": len(closes), "t0": closes[0]["t0"], "t1": closes[0]["t1"], "rate": max(s["rate"] for s in closes),
                                "time": sum(s["t1"] - s["t0"] for s in closes)}))
    if brief:
        status = worst([status, "limit"])
        why.append(("brief", {"n": len(brief), "longest": max(s["t1"] - s["t0"] for s in brief)}))
    # the overshoot of the steps the loop was in control for
    kept = rp.in_control(tr.get("at") or [], rp.out_of_control(modes, inactive_modes))
    st_ = rp.step_summary(kept)
    over = st_.get("overshoot")
    if over is not None and not st_["noisy"] and over > o["overshoot"]:
        status = worst([status, "limit"])
        why.append(("overshoot", {"v": over, "t": st_["tOvershoot"]}))
    nums = {k: tr.get(k) for k in ("rms", "max", "tmax", "bias", "delay", "score", "span")}
    nums.update({k: st_.get(k) for k in ("rise", "settling", "noisy")}, steps=len(kept), overshoot=over, steady=steady_error(tm, c, e), atEnd=saturation(*sp)["share"])      # (atEnd: the command at its own end value)
    if st_["read"] >= 3:
        nums["overshootUsual"] = float(np.median([s_["overshoot"] for s_ in kept if s_["read"]]))
    if per and any(bool(np.any(np.abs(np.diff(v[np.isfinite(v)])) > per / 2)) for v in (ys, ym)):
        nums["turn"] = per                               # it passes north: drawn as it turns, not from 0 to 360 and back
    if usual is not None and usual["a"] is not None:
        nums["usual"] = {"a": usual["a"], "b": usual["b"], "follows": usual["follows"], "off": usual["off"]}
    out: Dict[str, Any] = {**_el(lp, status), "numbers": nums, "spans": spans, "modes": pt.get("modes", []), "threshold": pt.get("threshold")}
    if lp["layer"] == "actuators":
        sat = saturation(*ms)
        rl = rate_limit(sp, ms)
        if rated and not rl["share"]:
            rl["share"] = sum(s["t1"] - s["t0"] for s in rated) / (float(tm[-1] - tm[0]) or 1.0)
        out["numbers"].update(saturated=sat["share"], rateMax=rl.get("rate"), rateLimited=rl["share"])
        if sat["share"] * 100 >= o["satShare"] and (own_limit(o, "satShare") is not None or sat["longest"] >= STAYS or bad):          # (as command_limit)
            out["status"] = worst([out["status"], "limit"])
            why.append(("saturated", {"share": sat["share"], "edge": sat["edge"], "v": sat["value"], "t": sat.get("t0")}))
        else:                                             # its position is measured with noise and never stands still: its command does
            # - also one that rests at zero between its deflections, which at_limit takes for a held setpoint; a command of a few
            # levels (a valve open or shut, a step test) is at its largest because that is what was asked
            held, stop = command_limit(out, lambda _sid: sp, o), saturation(*sp)
            if not held and stop["share"] * 100 >= o["satShare"] and len(np.unique(ys[np.isfinite(ys)])) > 20:
                held = ("cmdLimit", {"share": stop["share"], "edge": stop["edge"], "v": stop["value"], "t": stop.get("t0")})
            if held:
                out["status"] = worst([out["status"], "limit"])
                why.append(held)
        if (rl["share"] * 100 >= o["satShare"] / 2 or rated) and rl.get("rate"):
            out["status"] = worst([out["status"], "limit"])
            why.append(("ratelimit", {"rate": rl["rate"], "share": rl["share"]}))
    if inactive:
        why.append(("inactive", {"modes": [m for m in inactive if m]}))
    if not [w for w in why if w[0] not in ("inactive", "cmdLimit")]:
        why.insert(int(bool(why) and why[0][0] == "cmdLimit"), ("follows", {"rms": tr.get("rms"), "delay": tr.get("delay"), "u": um.get("a") or um.get("b") or ""}))
    out["why"] = why
    return out


def steady_error(t: np.ndarray, c: np.ndarray, e: np.ndarray) -> Optional[Dict[str, float]]:
    """How far a response stands from its command while the command rests: the middle of each fortieth of the recording it rests in
    - the farthest of them, when, and what is usual (their median)."""
    ok = np.isfinite(t) & np.isfinite(c) & np.isfinite(e)
    t, c, e = t[ok], c[ok], np.asarray(e)[ok]
    if len(t) < 200 or not t[-1] > t[0]:
        return None
    k = max(1, int(round(1.0 / float(np.median(np.diff(t)) or 1.0))))
    span = float(np.ptp(np.percentile(c, [0.5, 99.5])))
    past = np.abs(c - c[np.maximum(np.arange(len(c)) - k, 0)])
    rest = past <= 0.03 * span
    got = [(abs(float(np.median(e[p][rest[p]]))), float(t[p[0]])) for p in np.array_split(np.arange(len(t)), 40) if rest[p].sum() >= max(5, 0.3 * len(p))]
    if len(got) < 3:
        return None
    v, at = max(got)
    return {"v": v, "t": at, "usual": float(np.median([x for x, _t in got]))}


def _el(lp: Dict, status: str) -> Dict:
    return {"element": lp["name"], "kind": lp["kind"], "layer": lp["layer"], "status": status,
            "ids": [lp["setpoint"], lp["measured"]]}


def speed_weight(read: Reader, sid: str, modes) -> Dict:
    """the TECS speed weight per mode: its median there and who holds what - 0: pitch holds the height, the throttle the
    speed; 2: pitch holds the speed (the height is left); between: both shared"""
    t, y = read(sid)
    t, y = _f(t), _f(y)
    ok = np.isfinite(y)
    t, y = t[ok], y[ok]
    rows: List[Dict[str, Any]] = []
    if modes is not None and len(modes[0]):
        labs = rp._mode_at(modes, t)
        for m in dict.fromkeys(x for x in labs if x is not None):
            sel = np.array([x == m for x in labs])
            if sel.sum():
                rows.append({"mode": m, "weight": float(np.median(y[sel]))})
    else:
        rows.append({"mode": "", "weight": float(np.median(y)) if len(y) else float("nan")})
    for r in rows:
        w = r["weight"]
        r["holds"] = "height" if float(w) < 0.5 else "speed" if float(w) > 1.5 else "both"
    return {"modes": rows, "speedModes": [r["mode"] for r in rows if r["holds"] == "speed"]}


# ------------------------------------------------------------------------------------------------ the path

def _local(lat0: float, lon0: float, lat, lon) -> Tuple[np.ndarray, np.ndarray]:
    return nc.metres(_f(lat) - lat0, _f(lon) - lon0, lat0)


def _sphere(lat0: float, lon0: float, lat, lon) -> Tuple[np.ndarray, np.ndarray]:
    """As `_local`, on a sphere - for what a position is checked AGAINST ITSELF with (its own velocity, its IMU integrated): most
    simulations move on one, and 0.3 % of a long way flown would read as a drift. A distance that is said is `_local`'s."""
    n = np.radians(_f(lat) - lat0) * nc.R_EARTH
    return n, np.radians(_f(lon) - lon0) * nc.R_EARTH * math.cos(math.radians(lat0))


def held_points(lat: Series, lon: Series, alt: Optional[Series] = None) -> List[Dict]:
    """a waypoint signal as its points: each value held, from when to when"""
    t, la = _f(lat[0]), _f(lat[1])
    lo = np.interp(t, _f(lon[0]), _f(lon[1]))
    al = np.interp(t, _f(alt[0]), _f(alt[1])) if alt is not None else None
    ok = np.isfinite(la) & np.isfinite(lo)
    t, la, lo = t[ok], la[ok], lo[ok]
    if al is not None:
        al = al[ok]
    if not len(t):
        return []
    ch = np.flatnonzero((np.diff(la) != 0) | (np.diff(lo) != 0)) + 1
    starts = np.r_[0, ch]
    ends = np.r_[ch, len(t)]
    return [{"lat": float(la[a]), "lon": float(lo[a]), "alt": float(al[a]) if al is not None else None,
             "t0": float(t[a]), "t1": float(t[b - 1])} for a, b in zip(starts, ends)][:500]


def path_check(track: Sequence[Series], wps: Sequence[Dict], targets: Sequence[Dict], o: Dict,
               mission: Optional[Dict] = None) -> Dict:
    """the path flown against its waypoints and its target (GN1: svcore/chain_path.py). Waypoints held (each in force
    from when to when): the closest approach while it is the one flown to. A mission list (`mission`, chain_path.mission_list):
    each navigation item in its order, reached or skipped, out of order. Both: the altitude at arrival against the
    planned one, the cross-track error on each leg, a circle flown on a leg judged against its own centre and radius
    (not against a line), the mission's own sanity; the miss distance to each target (3-D when it has an altitude)."""
    from svcore import chain_path as cp
    tt, la = _f(track[0][0]), _f(track[0][1])
    lo = np.interp(tt, _f(track[1][0]), _f(track[1][1])) if len(track[1][0]) else np.full(len(tt), np.nan)
    # only where the track is known, and a time once: an empty cell or a repeated stamp has no course, and spoils its neighbours'
    ok = np.isfinite(tt) & np.isfinite(la) & np.isfinite(lo)
    ok[ok] = np.diff(tt[ok], prepend=-np.inf) > 0
    tt, la, lo = tt[ok], la[ok], lo[ok]
    if len(tt) < 2:
        return {"legs": [], "targets": [], "shape": "list" if mission else "held", "frame": None, "sanity": [],
                **{k: (mission or {}).get(k, []) for k in ("other", "edits", "uploads")}}
    has_alt = len(track) > 2
    end = float(tt[-1]) if len(tt) else 0.0
    al = np.interp(tt, _f(track[2][0]), _f(track[2][1])) if has_alt else np.zeros(len(tt))
    alt0 = float(al[np.isfinite(al)][0]) if has_alt and np.isfinite(al).any() else 0.0
    lat0, lon0 = float(np.nanmedian(la)), float(np.nanmedian(lo))
    n, e = _local(lat0, lon0, la, lo)
    course = np.unwrap(np.arctan2(np.gradient(e, tt), np.gradient(n, tt)))
    speed = np.hypot(np.gradient(n, tt), np.gradient(e, tt))
    moving = speed[speed > 0.5]
    v_typ = float(np.median(moving)) if len(moving) else None

    def at(tq: Optional[float], y: np.ndarray) -> Optional[float]:
        return float(np.interp(tq, tt, y)) if tq is not None and len(tt) else None

    def xtrack(leg: Dict, a: np.ndarray, b: np.ndarray, mm: np.ndarray, centre: Tuple[float, float], radius: Optional[float]):
        ab = b - a
        L = float(np.hypot(*ab))
        if mm.sum() > 4:
            orb = cp.orbit(tt[mm], n[mm], e[mm], course[mm], centre, radius)
            if orb is not None:
                leg["orbit"] = orb
                if orb["rms"] > o["orbitErr"] or abs(orb.get("radiusErr") or 0.0) > o["orbitErr"]:
                    leg["status"] = worst([leg["status"], "limit"])
                if (orb.get("off") or 0.0) > o["wpRadius"]:
                    leg["status"] = worst([leg["status"], "doubt"])
        if L > 1.0 and mm.any():
            x = np.abs((n[mm] - a[0]) * ab[1] - (e[mm] - a[1]) * ab[0]) / L
            k = int(np.argmax(x))
            leg.update(xtrack=float(x[k]), tXtrack=float(tt[mm][k]), xtrackRms=float(np.sqrt(np.mean(x ** 2))))
            if not leg.get("orbit") and x[k] > o["xtrack"]:
                leg["status"] = "error"
    legs: List[Dict[str, Any]] = []
    pts: List[Dict[str, Any]] = []
    shape = "list" if mission else "held"
    if mission:
        for it in mission["items"]:
            wn, we = _local(lat0, lon0, it["lat"], it["lon"])
            pts.append({**it, "n": float(wn), "e": float(we), "altPlan": it.get("alt")})
        rows = cp.fly_order(tt, n, e, al if has_alt else None, pts, o["wpRadius"])
        prev: Optional[Tuple[Dict, Dict]] = None
        for p_, r_ in zip(pts, rows):
            leg = {"k": r_["k"] + 1, "seq": p_["seq"], "lat": p_["lat"], "lon": p_["lon"], "pass": r_["pass"], "tPass": r_["tPass"],
                   "reached": r_["reached"], "status": "ok" if r_["reached"] else "error", "alt": r_.get("alt") if has_alt else None,
                   "altPlan": p_.get("altPlan"), "cmd": p_.get("cmd")}
            if r_.get("early") is not None:
                leg["early"] = r_["early"]
            if prev is not None and r_["reached"] and prev[1]["reached"]:
                mm = (tt >= prev[1]["tPass"]) & (tt <= r_["tPass"])
                xtrack(leg, np.array([prev[0]["n"], prev[0]["e"]]), np.array([p_["n"], p_["e"]]), mm, (p_["n"], p_["e"]), p_.get("radius"))
            legs.append(leg)
            if r_["reached"]:
                prev = (p_, r_)
    else:
        prev_w = None
        for w in wps:
            wn, we = _local(lat0, lon0, w["lat"], w["lon"])
            m = (tt >= w["t0"]) & (tt <= w["t1"] + 5.0)
            if not m.any():
                continue
            d = np.hypot(n[m] - wn, e[m] - we)
            i = int(np.argmin(d))
            pts.append({**w, "n": float(wn), "e": float(we), "altPlan": w.get("alt")})
            leg = {"k": len(legs) + 1, "t0": w["t0"], "t1": w["t1"], "lat": w["lat"], "lon": w["lon"], "pass": float(d[i]),
                   "tPass": float(tt[m][i]), "reached": bool(d[i] <= o["wpRadius"]), "status": "ok" if d[i] <= o["wpRadius"] else "error",
                   "alt": float(al[m][i]) if has_alt else None, "altPlan": w.get("alt")}
            if not leg["reached"] and w["t1"] >= end - 1.0 and leg["tPass"] >= end - max(2.0, 0.02 * (end - float(tt[0]))):
                leg.update(unfinished=True, status="ok")          # the recording ended on the way there: not a waypoint missed
            mm = (tt >= w["t0"]) & (tt <= w["t1"])
            a_ = np.array(_local(lat0, lon0, prev_w["lat"], prev_w["lon"])) if prev_w is not None else np.array([wn, we])
            if prev_w is not None or mm.sum() > 4:
                xtrack(leg, a_, np.array([wn, we]), mm, (float(wn), float(we)), w.get("radius"))
            legs.append(leg)
            prev_w = w
    frame = cp.altitude_frame(legs, alt0) if has_alt else None
    for lg in legs:
        if frame and lg.get("alt") is not None and lg.get("altPlan") is not None and lg["reached"]:
            lg["altErr"] = lg["alt"] - (alt0 if frame == "start" else 0.0) - lg["altPlan"]
            if abs(lg["altErr"]) > o["wpAltErr"]:
                lg["status"] = worst([lg["status"], "limit"])
    speed_at = [at(lg.get("tPass"), speed) if lg.get("reached") else v_typ for lg in legs]
    found = cp.sanity(pts, speed_at, o["rollMax"], frame, alt0) if pts else []
    tg = []
    for t_ in targets:
        tn, te = _local(lat0, lon0, t_["lat"], t_["lon"])
        d = np.hypot(n - tn, e - te)
        if t_.get("alt") is not None:
            d = np.sqrt(d ** 2 + (al - t_["alt"]) ** 2)
        i = int(np.nanargmin(d))
        tg.append({"name": t_.get("name", ""), "miss": float(d[i]), "t": float(tt[i]), "up": float(al[i] - t_["alt"]) if t_.get("alt") is not None and np.isfinite(al[i]) else None,
                   "status": "ok" if d[i] <= o["miss"] else "error"})
    return {"legs": legs, "targets": tg, "shape": shape, "frame": frame, "sanity": found,
            "other": (mission or {}).get("other", []), "edits": (mission or {}).get("edits", []),
            "uploads": (mission or {}).get("uploads", [])}


# ------------------------------------------------------------------------------------------------ 6DOF

def _unit(name: str) -> str:
    u = re.search(r"\[([^\]]*)\]$", name)
    return (u.group(1) if u else "").lower()


def _deg(name: str, y: np.ndarray, rad_max: float, rad: Optional[bool] = None) -> np.ndarray:
    """an angle (or angular rate) in degrees: radians when its unit says so, else when `rad` (decided by the caller from
    a related signal) says so, else when its values stay small"""
    unit = _unit(name)
    if "rad" in unit:
        return np.degrees(y)
    if unit.startswith("deg"):
        return y
    if rad is None:
        rad = bool(np.isfinite(y).any() and float(np.nanmax(np.abs(y))) <= rad_max)
    return np.degrees(y) if rad else y


def sixdof(truth: Dict, extra: Dict[str, str], read: Reader, thrust: Optional[str], o: Dict, model: Optional[Dict[str, Any]] = None) -> Dict:
    """The 6-DOF on its own (owner, 2026-12-08: "the flight is sound with no abnormal events"). truth: an object
    candidate (picks lat / lon / alt, roll / pitch / yaw, vn / ve / vd); extra: alpha, beta, nz, p, q, r, mass ids."""
    pk = truth["picks"]
    sig = {r: pk[r]["id"] for r in ("lat", "lon", "alt", "roll", "pitch", "yaw", "vn", "ve", "vd") if pk.get(r)}
    sig.update(extra)
    events: List[Dict] = []
    checked: List[str] = []
    why: List[Tuple[str, Dict]] = []
    names = {r: s.split("/", 1)[1] for r, s in sig.items()}
    data: Dict[str, Series] = {}
    for r, sid in sig.items():
        t_, y_ = read(sid)
        data[r] = (_f(t_), _f(y_))
    # NaN, time gaps
    for r, (t, y) in data.items():
        nan = ~np.isfinite(y)
        if nan.any():
            first = int(np.argmax(nan))
            events.append({"what": "nan", "sig": names[r], "t0": float(t[first]), "t1": float(t[first]), "n": int(nan.sum())})
        g = gaps(t)
        if g["gaps"]:
            events.append({"what": "gap", "sig": names[r], "t0": g["at"], "t1": g["at"] + g["longest"], "v": g["longest"], "n": g["gaps"]})
    checked += ["nan", "gaps"]
    # jumps: a position moving faster than the vehicle can, an angle turning faster than 1000 °/s, a velocity faster than 20 g
    if all(k in data for k in ("lat", "lon")):
        t, la = data["lat"]
        lo = np.interp(t, *data["lon"])
        n, e = _sphere(float(np.nanmedian(la)), float(np.nanmedian(lo)), la, lo)
        dt = np.diff(t)
        v = np.hypot(np.diff(n), np.diff(e)) / np.where(dt > 0, dt, np.nan)
        vmax = o["speedMax"]
        if all(k in data for k in ("vn", "ve")):
            sp = np.hypot(data["vn"][1], np.interp(data["vn"][0], *data["ve"]))
            vmax = 2.0 * float(np.nanmax(sp)) + 20.0 if np.isfinite(sp).any() else vmax
        k = np.flatnonzero(v > vmax)
        if len(k):
            events.append({"what": "jump", "sig": names["lat"], "t0": float(t[k[0] + 1]), "t1": float(t[k[-1] + 1]), "v": float(np.nanmax(v[k])), "n": int(len(k))})
    # the attitude's unit once for its three angles: radians when none of them goes past 2π (a yaw in degrees does)
    att = [data[r][1] for r in ("roll", "pitch", "yaw") if r in data and np.isfinite(data[r][1]).any()]
    att_rad = _att_rad(data)
    for r in ("roll", "pitch", "yaw"):
        if r in data:
            t, y = data[r]
            y = _deg(names[r], y, 3.3, att_rad)
            dy = np.abs(_wrap(np.diff(y), 360.0)) / np.where(np.diff(t) > 0, np.diff(t), np.nan)
            k = np.flatnonzero(dy > 1000.0)
            if len(k):
                events.append({"what": "jump", "sig": names[r], "t0": float(t[k[0] + 1]), "t1": float(t[k[-1] + 1]), "v": float(np.nanmax(dy[k])), "n": int(len(k))})
    for r in ("vn", "ve", "vd"):
        if r in data:
            t, y = data[r]
            a = np.abs(np.diff(y)) / np.where(np.diff(t) > 0, np.diff(t), np.nan)
            k = np.flatnonzero(_alone(a, 20 * nc.G))
            if len(k):
                events.append({"what": "jump", "sig": names[r], "t0": float(t[k[0] + 1]), "t1": float(t[k[-1] + 1]), "v": float(np.nanmax(a[k])), "n": int(len(k))})
    checked.append("jumps")

    # bounds
    def bound(r: str, y: np.ndarray, t: np.ndarray, lo_: Optional[float], hi_: Optional[float], what: str):
        bad = np.isfinite(y) & (((y < lo_) if lo_ is not None else False) | ((y > hi_) if hi_ is not None else False))
        for s in _stretches(t, bad, o["boundMin"]):
            seg = (t >= s["t0"]) & (t <= s["t1"])
            pk_ = y[seg][np.argmax(np.abs(y[seg]))]
            events.append({"what": what, "sig": names.get(r, r), **s, "v": float(pk_), "lo": lo_, "hi": hi_})
        checked.append(what)
    if "roll" in data:
        t, y = data["roll"]
        bound("roll", np.abs(_wrap(_deg(names["roll"], y, 3.3, att_rad), 360.0)), t, None, o["rollMax"], "roll")
    if "pitch" in data:
        t, y = data["pitch"]
        bound("pitch", np.abs(_deg(names["pitch"], y, 1.6, att_rad)), t, None, o["pitchMax"], "pitch")
    if "alpha" in data:
        t, y = data["alpha"]
        bound("alpha", _deg(names["alpha"], y, 0.6, att_rad if att else None), t, o["alphaMin"], o["alphaMax"], "alpha")
    if "beta" in data:
        t, y = data["beta"]
        bound("beta", np.abs(_deg(names["beta"], y, 0.5, att_rad if att else None)), t, None, o["betaMax"], "beta")
    if "nz" in data:
        t, y = data["nz"]
        med = float(np.nanmedian(np.abs(y))) if np.isfinite(y).any() else 1.0
        bound("nz", y / nc.G if med > 4.0 else y, t, o["nzMin"], o["nzMax"], "nz")
    for r, ang in (("p", "roll"), ("q", "pitch"), ("r", "yaw")):
        if r in data:
            t, y = data[r]
            rad = None
            if ang in data:      # a body rate against its angle's rate (deg/s): about 57 times smaller in rad/s
                ta, ya = data[ang]
                ya = np.unwrap(np.radians(_deg(names[ang], ya, 3.3, att_rad)))
                ok = np.isfinite(ya)
                if ok.sum() > 10 and np.isfinite(y).sum() > 10:
                    ref = float(np.nanstd(np.degrees(np.gradient(ya[ok], ta[ok]))))
                    mine = float(np.nanstd(y))
                    if ref > 0.5 and mine > 0:
                        rad = mine / ref < 0.1
            bound(r, np.abs(_deg(names[r], y, 10.0, rad)), t, None, o["rateMax"], "rate")
    if all(k in data for k in ("vn", "ve")) and own_limit(o, "speedMax") is not None:      # how fast it may fly is its own: a person's, or its kind's
        t, vn = data["vn"]
        sp = np.sqrt(vn ** 2 + np.interp(t, *data["ve"]) ** 2 + (np.interp(t, *data["vd"]) ** 2 if "vd" in data else 0))
        bound("vn", sp, t, None, o["speedMax"], "speed")
    # not below where it started
    if "alt" in data:
        t, h = data["alt"]
        ok = np.isfinite(h)
        if ok.any():
            h0 = float(h[ok][0])
            low = h < h0 - o["belowStart"]
            for s in _stretches(t, low, 0.0):
                seg = (t >= s["t0"]) & (t <= s["t1"])
                events.append({"what": "below", "sig": names["alt"], **s, "v": float(np.nanmin(h[seg]) - h0)})
            checked.append("below")
    # the mass never grows
    if "mass" in data:
        t, m = data["mass"]
        ok = np.isfinite(m)
        if ok.sum() > 1:
            grow = np.diff(m[ok]) > 1e-6 * max(1.0, float(np.nanmax(np.abs(m))))
            if grow.any():
                kg = int(np.argmax(grow))
                events.append({"what": "mass", "sig": names["mass"], "t0": float(t[ok][kg + 1]), "t1": float(t[ok][kg + 1]),
                               "v": float(m[ok][-1] - m[ok][0])})
            checked.append("mass")
    # N16b: the mass properties over time - thrust not negative, each moment of inertia > 0 and at most the sum of the
    # other two, the CG between the model's limits
    if "thrust" in data:
        t, y = data["thrust"]
        for sp_ in _stretches(t, np.isfinite(y) & (y < -1e-6 * max(1.0, float(np.nanmax(np.abs(y))))), o["boundMin"]):
            events.append({"what": "thrust", "sig": names["thrust"], **sp_, "v": float(np.nanmin(y[(t >= sp_["t0"]) & (t <= sp_["t1"])]))})
        checked.append("thrust")
    if all(k in data for k in ("Ixx", "Iyy", "Izz")):
        t, ixx = data["Ixx"]
        iyy, izz = np.interp(t, *data["Iyy"]), np.interp(t, *data["Izz"])
        bad = np.isfinite(ixx) & ((ixx <= 0) | (iyy <= 0) | (izz <= 0) | (ixx + iyy < izz * (1 - 1e-9)) | (ixx + izz < iyy * (1 - 1e-9))
                                  | (iyy + izz < ixx * (1 - 1e-9)))
        for sp_ in _stretches(t, bad, 0.0):
            events.append({"what": "inertia", "sig": names["Ixx"], **sp_, "v": None})
        checked.append("inertia")
    lo_cg, hi_cg = _get(model or {}, "cg.x_min", "cg.xmin"), _get(model or {}, "cg.x_max", "cg.xmax")
    if "cg_x" in data and isinstance(lo_cg, (int, float)) and isinstance(hi_cg, (int, float)):
        t, y = data["cg_x"]
        for sp_ in _stretches(t, np.isfinite(y) & ((y < lo_cg) | (y > hi_cg)), o["boundMin"]):
            seg = (t >= sp_["t0"]) & (t <= sp_["t1"])
            events.append({"what": "cg", "sig": names["cg_x"], **sp_, "v": float(y[seg][np.argmax(np.abs(y[seg] - (lo_cg + hi_cg) / 2))]),
                           "lo": lo_cg, "hi": hi_cg})
        checked.append("cg")
    if "thrust" in sig and not thrust:
        thrust = sig["thrust"]                          # the model's own thrust: what the energy check reads
    # energy: no climb (energy height rising) with the throttle at idle
    if "alt" in data and "vn" in data and "ve" in data:
        if thrust:
            tt, th = (_f(x) for x in read(thrust))
            t, h = data["alt"]
            vn = np.interp(t, *data["vn"])
            ve = np.interp(t, *data["ve"])
            vd = np.interp(t, *data["vd"]) if "vd" in data else 0.0
            E = h + (vn ** 2 + ve ** 2 + vd ** 2) / (2 * nc.G)
            thr = np.interp(t, tt, th)
            lo_, hi_ = float(np.nanmin(th)), float(np.nanmax(th))
            idle = thr <= lo_ + 0.05 * (hi_ - lo_) if hi_ > lo_ else np.zeros(len(t), bool)
            for s in _stretches(t, idle, 2.0):
                seg = (t >= s["t0"]) & (t <= s["t1"])
                gain = float(E[seg][-1] - E[seg][0])
                if gain > 3.0:
                    events.append({"what": "energy", "sig": thrust.split("/", 1)[1], **s, "v": gain})
            checked.append("energy")
        else:
            why.append(("noThrust", {}))
    # the model's own position and velocity agree (its kinematics)
    if all(k in sig for k in ("lat", "lon", "alt", "vn", "ve", "vd")):
        try:
            pv = nc.check("posvel", [data[k] for k in ("lat", "lon", "alt", "vn", "ve", "vd")], {}, nc.THRESHOLDS["posvel"])
            for sp_ in pv["spans"]:
                events.append({"what": "posvel", "sig": truth["name"], "t0": sp_["t0"], "t1": sp_["t1"], "v": sp_["peak"]})
            checked.append("posvel")
        except Exception:
            pass
    missing = [r for r in ("alpha", "beta", "nz", "p", "mass", "thrust", "Ixx", "cg_x") if r not in sig]
    status = "error" if events else "ok"
    if events:
        kinds = sorted({e["what"] for e in events})
        why.insert(0, ("events", {"n": len(events), "kinds": kinds, "t": min(e["t0"] for e in events if e["t0"] is not None)}))
    else:
        why.insert(0, ("sound", {"n": len(checked)}))
    return {"element": truth["name"], "status": status, "why": why, "events": sorted(events, key=lambda e: e["t0"] or 0),
            "checked": checked, "missing": missing, "ids": list(sig.values())}


def _alone(a: np.ndarray, least: float, times: float = 5.0, beside: int = 10) -> np.ndarray:
    """Where a rate is over `least` and over `times` what it is beside it: a jump - not an acceleration that lasts (a rocket's)."""
    out = np.zeros(len(a), bool)
    for i in np.flatnonzero(a > least).tolist():
        near = np.r_[a[max(0, i - beside):max(0, i - 1)], a[i + 2:i + beside + 1]]
        near = near[np.isfinite(near)]
        out[i] = not len(near) or a[i] > times * float(np.percentile(near, 75))
    return out


def _att_rad(data: Dict[str, Series]) -> bool:
    """whether a recording's roll / pitch / yaw are in radians: the yaw against the course its velocity flies (whichever
    unit agrees), else by their sizes (a roll past π, a pitch past π/2 or a yaw past 2π is in degrees)"""
    big = {r: float(np.nanmax(np.abs(data[r][1]))) for r in ("roll", "pitch", "yaw") if r in data and np.isfinite(data[r][1]).any()}
    by_size = bool(big) and big.get("roll", 0) <= 3.25 and big.get("pitch", 0) <= 1.65 and big.get("yaw", 0) <= 6.4
    if big and not by_size:                              # a size only degrees reach settles it: a multirotor's heading is
        return False                                     # not its course (it flies sideways along what it looks at)
    if all(k in data for k in ("yaw", "vn", "ve")):
        t, yaw = data["yaw"]
        vn, ve = np.interp(t, *data["vn"]), np.interp(t, *data["ve"])
        moving = np.isfinite(yaw) & (np.hypot(vn, ve) > 3.0)
        if moving.sum() >= 10:
            course = np.degrees(np.arctan2(ve[moving], vn[moving]))
            e_deg = float(np.median(np.abs(_wrap(yaw[moving] - course, 360.0))))
            e_rad = float(np.median(np.abs(_wrap(np.degrees(yaw[moving]) - course, 360.0))))
            if abs(e_deg - e_rad) > 5.0:
                return e_rad < e_deg
    return by_size


SIXDOF_EXTRA = {"alpha": ["alpha", "aoa", "alfa"], "beta": ["beta", "aos", "sideslip"], "nz": ["nz", "n_z", "load_factor", "gload", "an"],
                "p": ["p", "rollrate", "roll_rate", "wx"], "q": ["q", "pitchrate", "pitch_rate", "wy"], "r": ["r", "yawrate", "yaw_rate", "wz"],
                "mass": ["mass", "m", "weight"], "airspeed": ["airspeed", "tas", "va", "v_air", "vair"],
                # N16b (owner, 2026-12-09): the mass properties over time - thrust, inertia, the centre of gravity
                "thrust": ["thrust", "thrust_n", "fx_thrust", "t_thrust"], "Ixx": ["ixx", "jxx"], "Iyy": ["iyy", "jyy"],
                "Izz": ["izz", "jzz"], "Ixz": ["ixz", "jxz"], "cg_x": ["cg_x", "xcg", "x_cg", "cgx"]}


def sixdof_extra(truth: Dict, ids: Sequence[str]) -> Dict[str, str]:
    """the truth's optional signals beside its position and attitude: alpha, beta, nz, p / q / r, mass - any name under
    the truth's group whose leaf says so"""
    pre = plain(truth.get("prefix", "")).lower()
    whole = one_source([i.split("/", 1)[1] for i in ids])
    out: Dict[str, str] = {}
    for i in ids:
        n = i.split("/", 1)[1]
        n = plain(rp.bare(whole.get(n, n))).lower()
        if pre and not n.startswith((pre + ".", pre + "_")):
            continue
        leaf = n[len(pre) + 1:].rsplit(".", 1)[-1] if pre else n.rsplit(".", 1)[-1]
        for r, ws in SIXDOF_EXTRA.items():
            if leaf in ws and r not in out:
                out[r] = i
    return out


# ------------------------------------------------------------------------------------------------ the model

def model_from_file(path: str) -> Dict[str, Any]:
    """a parameters file as one flat dict of dotted names: JSON (nested or flat), CSV (name,value rows), MATLAB .m
    (`aero.CLa = 5.2;`, arrays `[0 10 20]`, matrices `[1 2; 3 4]`)"""
    ext = os.path.splitext(path)[1].lower()
    flat: Dict[str, Any] = {}

    def put(prefix: str, v):
        if isinstance(v, dict):
            for k, x in v.items():
                if not str(k).startswith("_"):
                    put(f"{prefix}.{k}" if prefix else str(k), x)
        else:
            flat[prefix] = v
    if ext == ".json":
        with open(path, encoding="utf-8") as fh:
            put("", json.load(fh))
    elif ext == ".csv":
        with open(path, encoding="utf-8", newline="") as fh:
            for row in csv.reader(fh):
                if len(row) >= 2 and row[0].strip() and not row[0].startswith("#"):
                    try:
                        flat[row[0].strip()] = float(row[1])
                    except ValueError:
                        continue
    elif ext == ".m":
        text = open(path, encoding="utf-8").read()
        text = re.sub(r"%[^\n]*", "", text)
        for m in re.finditer(r"([A-Za-z_][\w.]*)\s*=\s*(\[[^\]]*\]|[-+\d.eE]+)\s*;?", text):
            v = m.group(2).strip()
            if v.startswith("["):
                rows = [[float(x) for x in re.split(r"[\s,]+", r.strip()) if x] for r in v[1:-1].split(";") if r.strip()]
                flat[m.group(1)] = rows[0] if len(rows) == 1 else rows
            else:
                flat[m.group(1)] = float(v)
    else:
        raise ValueError(f"A parameters file is .json, .csv or .m - not {ext or 'a file without an extension'}.")
    return flat


def find_model_file(recording: Optional[str]) -> Optional[str]:
    """the parameters file beside a recording: <stem>.model.json / .csv / .m, <stem>_model.*, model.* (the first found)"""
    if not recording:
        return None
    folder, base = os.path.split(recording)
    stem = os.path.splitext(base)[0]
    for name in (f"{stem}.model", f"{stem}_model", "model"):
        for ext in (".json", ".csv", ".m"):
            p = os.path.join(folder, name + ext)
            if os.path.isfile(p):
                return p
    return None


def _get(flat: Dict[str, Any], *names: str) -> Optional[Any]:
    low = {k.lower(): v for k, v in flat.items()}
    for n in names:
        for k in (n.lower(), n.lower().split(".")[-1]):
            if k in low:
                return low[k]
    return None


# each coefficient: its group's name, the sign / range it must have (wrong outside), a range it usually has (doubtful
# outside) and why (the code of the words)
COEFFS = [
    ("CLa", "aero.CLa", (0.0, None), (2.0, 7.0), "cla"),
    ("CD0", "aero.CD0", (0.0, None), (0.005, 0.1), "cd0"),
    ("k", "aero.k", (0.0, None), (0.01, 0.2), "k"),
    ("Cma", "aero.Cma", (None, 0.0), (-3.0, -0.05), "cma"),
    ("Cmq", "aero.Cmq", (None, 0.0), (-40.0, -2.0), "cmq"),
    ("Clp", "aero.Clp", (None, 0.0), (-1.0, -0.1), "clp"),
    ("Cnr", "aero.Cnr", (None, 0.0), (-0.5, -0.01), "cnr"),
    ("Cnb", "aero.Cnb", (0.0, None), (0.01, 0.3), "cnb"),
    ("Clb", "aero.Clb", (None, 0.0), (-0.3, -0.005), "clb"),
    ("CYb", "aero.CYb", (None, 0.0), (-2.0, -0.05), "cyb"),
]


def model_check(flat: Dict[str, Any], signs: bool = True) -> List[Dict]:
    """each model datum judged on its own: ok, doubt (unusual but possible), error (physically wrong) - with why. An
    empty list: nothing of the model found."""
    rows: List[Dict] = []

    def row(name, value, status, code, **kw):
        rows.append({"element": name, "value": value, "status": status, "why": [(code, kw)]})
    m = _get(flat, "mass", "mass.m", "m")
    if isinstance(m, (int, float)):
        row("mass", m, "ok" if m > 0 else "error", "mass")
    I = {k: _get(flat, f"inertia.{k}", k) for k in ("Ixx", "Iyy", "Izz", "Ixz")}
    if all(isinstance(I[k], (int, float)) for k in ("Ixx", "Iyy", "Izz")):
        ixx, iyy, izz = float(I["Ixx"]), float(I["Iyy"]), float(I["Izz"])  # type: ignore[arg-type]
        for k, v in (("Ixx", ixx), ("Iyy", iyy), ("Izz", izz)):
            row(f"inertia.{k}", v, "ok" if v > 0 else "error", "positive")
        tri = ixx + iyy >= izz * (1 - 1e-9) and ixx + izz >= iyy * (1 - 1e-9) and iyy + izz >= ixx * (1 - 1e-9)
        row("inertia (Ixx + Iyy ≥ Izz …)", None, "ok" if tri else "error", "triangle", ixx=ixx, iyy=iyy, izz=izz)
        ixz = I.get("Ixz")
        if isinstance(ixz, (int, float)):
            pd = ixz ** 2 < ixx * izz
            small = abs(ixz) <= 0.2 * min(ixx, izz)
            row("inertia.Ixz", ixz, "error" if not pd else "ok" if small else "doubt", "ixz", r=abs(ixz) / max(min(ixx, izz), 1e-12))
    for short, name, must, usual, code in COEFFS if signs else ():
        got = _get(flat, name, short)
        if not isinstance(got, (int, float)):
            continue
        v = float(got)
        lo, hi = must
        wrong = (lo is not None and v <= lo) or (hi is not None and v >= hi)
        st = "error" if wrong else "ok" if usual[0] <= v <= usual[1] else "doubt"
        if short == "CLa" and not wrong and 0.03 <= v <= 0.13:
            st, code = "doubt", "perdeg"
        row(name, v, st, code, lo=usual[0], hi=usual[1])
    # the static margin: from the coefficients (-Cma / CLa, a share of the chord) or from the CG and the neutral point
    cma, cla = _get(flat, "aero.Cma", "Cma"), _get(flat, "aero.CLa", "CLa")
    x, xnp, c = _get(flat, "cg.x"), _get(flat, "cg.x_np", "cg.xnp", "aero.x_np"), _get(flat, "aero.c", "aero.cbar", "aero.mac", "c")
    sm = None
    if isinstance(x, (int, float)) and isinstance(xnp, (int, float)) and isinstance(c, (int, float)) and c > 0:
        sm = (float(xnp) - float(x)) / float(c)
    elif isinstance(cma, (int, float)) and isinstance(cla, (int, float)) and cla > 0:
        sm = -float(cma) / float(cla)
    if sm is not None and signs:
        row("static margin", sm, "error" if sm <= 0 else "ok" if 0.02 <= sm <= 0.35 else "doubt", "margin")
    lo_, hi_ = _get(flat, "cg.x_min", "cg.xmin"), _get(flat, "cg.x_max", "cg.xmax")
    if isinstance(x, (int, float)) and isinstance(lo_, (int, float)) and isinstance(hi_, (int, float)):
        row("cg.x", x, "ok" if lo_ <= x <= hi_ else "error", "cg", lo=lo_, hi=hi_)
    if isinstance(x, (int, float)) and isinstance(xnp, (int, float)):
        row("cg.x ahead of the neutral point", x, "ok" if x < xnp else "error", "np", np=xnp)
    # the thrust table: rising with throttle; falling with speed for a propeller (a jet's may not: doubtful)
    sp, th, tab = _get(flat, "thrust.speed"), _get(flat, "thrust.throttle"), _get(flat, "thrust.table", "thrust.T")
    if isinstance(tab, list) and tab and isinstance(tab[0], list):
        T = np.array(tab, dtype=np.float64)
        sp_n = len(sp) if isinstance(sp, list) else T.shape[0]
        if T.shape[0] != sp_n and T.shape[1] == sp_n:
            T = T.T                                     # rows: speed, columns: throttle
        up = bool(np.all(np.diff(T, axis=1) >= -1e-9))
        row("thrust vs throttle", None, "ok" if up else "error", "thrust_thr")
        down = bool(np.all(np.diff(T, axis=0) <= 1e-9))
        row("thrust vs speed", None, "ok" if down else "doubt", "thrust_speed")
        if np.nanmin(T) < -1e-9:
            row("thrust ≥ 0", float(np.nanmin(T)), "doubt", "thrust_neg")
    return rows


def model_from_signals(ids: Sequence[str], read: Reader) -> Dict[str, Any]:
    """the model recorded as signals (aero.CLa, inertia.Ixx, cg.x ... constant columns): each its median"""
    flat: Dict[str, Any] = {}
    for i in ids:
        y = _f(read(i)[1])
        y = y[np.isfinite(y)]
        if len(y):
            flat[rp.bare(i.split("/", 1)[1])] = float(np.median(y))
    return flat


# ------------------------------------------------------------------------------------------------ sensors

def _err_on(ref: Series, s: Series, period: Optional[float]) -> Tuple[np.ndarray, np.ndarray]:
    t = _f(s[0])
    y = _f(s[1])
    r = rp.on_grid(_f(ref[0]), _f(ref[1]), t, False)
    e = y - r
    if period:
        e = _wrap(e, period)
    ok = np.isfinite(e)
    return t[ok], e[ok]


def sensor_numbers(s: Series, ref: Series, period: Optional[float] = None) -> Dict:
    """a sensor against a reference: its bias (mean error), noise (the error's spread once the delay is taken out),
    its delay, rate and gaps"""
    t, e = _err_on(ref, s, period)
    g = gaps(*s)
    if len(e) < 5:
        return {"bias": None, "noise": None, "lag": None, **g}
    L = find_lag(_f(ref[0]), _f(ref[1]), _f(s[0]), _f(s[1]), float(max(ref[0][0], s[0][0])), float(min(ref[0][-1], s[0][-1])), max_lag=2.0) if not period else {}
    lg = L.get("lag") if isinstance(L, dict) else None
    delay = float(lg) if isinstance(lg, (int, float)) and L.get("status") == "ok" and not L.get("weak") and not L.get("ambiguous") and lg > 0 else 0.0
    if delay:
        t2, e2 = _err_on((_f(ref[0]) + delay, _f(ref[1])), s, period)
        if len(e2) >= 5:
            e = e2
    bias = float(np.mean(e))
    return {"bias": bias, "noise": float(np.std(e - bias)), "lag": delay or None, "rms": float(np.sqrt(np.mean(e ** 2))), **g}


def sensor_status(q: str, n: Dict, o: Optional[Dict] = None) -> Tuple[str, List[Tuple[str, Dict]]]:
    o = o or DEFAULTS
    why: List[Tuple[str, Dict]] = []
    st = "ok"
    lim = o[BIAS_OF[q]] if q in BIAS_OF else None
    if n.get("bias") is not None and lim is not None and abs(n["bias"]) > lim:
        st = "error"
        why.append(("bias", {"v": n["bias"], "lim": lim, "u": BIAS_UNIT.get(q, "")}))
    if n.get("longest") and n["longest"] > o["sensorGap"]:
        st = worst([st, "limit"])
        why.append(("gap", {"v": n["longest"], "t": n.get("at"), "n": n.get("gaps")}))
    if n.get("lag") and n["lag"] > o["sensorLag"]:
        st = worst([st, "limit"])
        why.append(("lag", {"v": n["lag"]}))
    if not why:
        why.append(("sensor_ok", {"bias": n.get("bias"), "noise": n.get("noise"), "rate": n.get("rate")}))
    return st, why


WIND = 15.0                                              # m/s: an airspeed this far from the ground speed is no wind any more
TRUTH_OF = {"alt": "alt", "heading": "yaw", "speed": "speed", "range": "alt"}


def _truth_series(truth: Dict, q: str, read: Reader) -> Optional[Series]:
    pk = truth["picks"]
    if q == "speed" and pk.get("vn") and pk.get("ve"):
        t, vn = (_f(x) for x in read(pk["vn"]["id"]))
        tv, yv = read(pk["ve"]["id"])
        ve = np.interp(t, _f(tv), _f(yv))
        return t, np.hypot(vn, ve)
    r = TRUTH_OF.get(q)
    if r and pk.get(r):
        t, y = (_f(x) for x in read(pk[r]["id"]))
        if q == "range":
            ok = np.isfinite(y)
            y = y - (float(y[ok][0]) if ok.any() else 0.0)        # above where it started (the ground there)
        return t, y
    return None


UNIT_FACTORS = ((180 / math.pi, "rad", "deg"), (math.pi / 180, "deg", "rad"), (9.80665, "g", "m/s²"), (1 / 9.80665, "m/s²", "g"))


def unit_factor(scale: Optional[float]) -> Optional[Tuple[float, str, str]]:
    """GN2 / GN6: a fitted scale that is a unit's factor (57.3, 1/57.3, 9.81, 1/9.81 within 10 %): the two signals are
    in different units - (factor, the reference's unit, the sensor's unit)"""
    if not scale or not math.isfinite(scale):
        return None
    for f, a, b in UNIT_FACTORS:
        if abs(scale / f - 1) < 0.1:
            return f, a, b
    return None


def _fit_axis(name: str, sid: str, s: Series, ref: Series, ref_id: str, o: Dict, bias_lim: float, unit: str) -> Dict[str, Any]:
    """one sensor axis against its truth: the delay (cross-correlation), bias, scale (a unit's factor taken out and
    said), noise; a bias over its bound is an error, a scale more than `scaleErr` % off 1 a limitation"""
    from svcore import chain_nav as cn
    L = find_lag(_f(ref[0]), _f(ref[1]), _f(s[0]), _f(s[1]), float(max(ref[0][0], s[0][0])), float(min(ref[0][-1], s[0][-1])), max_lag=2.0)
    lg = L.get("lag") if isinstance(L, dict) else None
    lag = float(lg) if isinstance(lg, (int, float)) and L.get("status") == "ok" and not L.get("weak") and not L.get("ambiguous") else 0.0
    f = cn.sensor_fit(s, ref, lag)
    row: Dict[str, Any] = {"axis": name, "id": sid, "ref": ref_id, "lag": lag or None, **f, "status": "ok", "why": []}
    uf = unit_factor(f.get("scale"))
    if uf:
        k = uf[0]
        f = cn.sensor_fit((s[0], _f(s[1]) / k), ref, lag)
        row.update(f, unitFactor=k)
        row["status"] = "doubt"
        row["why"].append(("unitMix", {"a": name, "f": k, "ua": uf[2], "ub": uf[1]}))
    bias, scale = f.get("bias"), f.get("scale")
    if bias is not None and abs(bias) > bias_lim:
        row["status"] = worst([row["status"], "error"])
        row["why"].append(("axisBias", {"a": name, "v": bias, "lim": bias_lim, "u": unit}))
    if scale is not None and abs(scale - 1) * 100 > o["scaleErr"]:
        row["status"] = worst([row["status"], "limit"])
        row["why"].append(("axisScale", {"a": name, "v": scale, "lim": o["scaleErr"]}))
    if lag and lag > o["sensorLag"]:
        row["status"] = worst([row["status"], "limit"])
        row["why"].append(("axisLag", {"a": name, "v": lag}))
    return row


def imu_against_truth(ss: Sequence[Dict], truth: Dict, read: Reader, ids: Sequence[str], o: Dict) -> List[Dict]:
    """GN2: the gyros against the truth's body rates (p, q, r) and the accelerometers against the specific force its
    motion makes (its velocity - recorded, else from its positions - turned into the body by its attitude, gravity
    taken out); axes in the order of their names (x, y, z)"""
    from svcore import chain_nav as cn
    out: List[Dict] = []
    ex = sixdof_extra(truth, ids)
    gyr = sorted([x for x in ss if x["quantity"] == "gyro"], key=lambda x: x["name"])[:3]
    for (ax, rr), x in zip((("x", "p"), ("y", "q"), ("z", "r")), gyr):
        if ex.get(rr):
            out.append(_fit_axis("gyro " + ax, x["id"], read(x["id"]), read(ex[rr]), ex[rr], o, o["biasGyro"], ""))
    acc = sorted([x for x in ss if x["quantity"] == "acc"], key=lambda x: x["name"])[:3]
    if len(acc) == 3:
        pos = _position(truth, read)
        vel, _ = _velocity(truth, read, pos)
        att = _attitude_deg(truth, read)
        if vel is not None and att is not None:
            t = _f(vel[0][0])
            v = [np.interp(t, _f(a), _f(b)) for a, b in vel]
            an = [np.radians(np.interp(t, _f(a), _f(b))) for a, b in att]
            sf = cn.specific_force(t, *v, *an)
            for k, x in enumerate(acc):
                out.append(_fit_axis("acc " + "xyz"[k], x["id"], read(x["id"]), (t, sf[:, k]), "", o, o["biasAcc"], "m/s²"))
    return out


def mag_against_truth(axes: Sequence[Dict], truth: Optional[Dict], read: Reader, o: Dict) -> Optional[Dict]:
    """GN2: a three-axis magnetometer as the heading it gives (levelled by the truth's roll and pitch, the declination
    added) against the truth's heading: bias, noise, delay; without a truth its rate and gaps only"""
    from svcore import chain_nav as cn
    ax = {WORDS["mag_axes"][_tail(a["name"]).lower()]: a for a in axes if _tail(a["name"]).lower() in WORDS["mag_axes"]}
    if set(ax) != {"x", "y", "z"}:
        return None
    grp = re.sub(r"[./][^./]*$", "", ax["x"]["name"])
    ids = [ax[k]["id"] for k in "xyz"]
    el: Dict[str, Any] = {"element": grp + " (heading)", "sensor": "mag", "quantity": "heading", "ids": ids}
    att = _attitude_deg(truth, read) if truth else None
    if att is None:
        g = gaps(*read(ids[0]))
        el.update(status="none", why=[("noTruth", {})], numbers=g)
        return el
    t = _f(read(ids[0])[0])
    m = [np.interp(t, _f(read(i)[0]), _f(read(i)[1])) for i in ids]
    rl, pt = (np.radians(np.interp(t, _f(a), _f(b))) for a, b in att[:2])
    hd = cn.mag_heading(m[0], m[1], m[2], rl, pt) + o["magDecl"]
    n = sensor_numbers((t, hd), att[2], 360.0)
    st, why = sensor_status("heading", n, o)
    el.update(status=st, why=why, numbers=n, ref=[(truth or {}).get("picks", {}).get("yaw", {}).get("id")])
    return el


def _late(ref: Sequence[Series], mine: Sequence[Series], least: float) -> Optional[Dict[str, float]]:
    """A receiver behind the truth by a steady time: {lag (s), d (how far off it reads for it, m RMS), rest (what is left once
    the lag is taken out, m RMS)}. Only when the lag explains it: moved by it, less than half of the distance is left - in
    each half of the recording by itself, so an error that grew and went is not read as a clock."""
    from svcore import reference as rf
    a, b = ([_f(s[0][0]), _f(s[0][1]), np.interp(_f(s[0][0]), _f(s[1][0]), _f(s[1][1]))] for s in (ref, mine))
    ok = np.isfinite(b[1]) & np.isfinite(b[2])
    b = rf.fixes([x[ok] for x in b])
    if len(b[0]) < 40:
        return None

    def at(tr: List[np.ndarray]) -> Tuple[float, float, float]:
        k = max(1, len(tr[0]) // 1500)
        some = [x[::k] for x in tr]
        rms = lambda lag: float(np.sqrt(np.median(rf.apart(a, some, float(lag))[1] ** 2)))      # noqa: E731
        lags = np.arange(0.0, 5.01, 0.1)
        got = [rms(x) for x in lags]
        i = int(np.argmin(got))
        fine = np.arange(max(0.0, lags[i] - 0.1), lags[i] + 0.101, 0.02)
        g2 = [rms(x) for x in fine]
        j = int(np.argmin(g2))
        return float(fine[j]), got[0], g2[j]
    half = len(b[0]) // 2
    parts = [at([x[w] for x in b]) for w in (slice(0, half), slice(half, None), slice(None))]
    lag, d, rest = parts[2]
    if lag < least or any(q[2] > 0.5 * q[1] or abs(q[0] - lag) > max(0.1, 0.2 * lag) for q in parts):
        return None
    return {"lag": round(lag, 2), "d": d, "rest": rest}


def own_truths(p: Dict, read: Reader) -> Dict[str, Dict]:
    """Two vehicles in one recording: the truth each receiver and solution goes with (reference.own_reference). {}: there is one truth."""
    if not p.get("truth") or len(p.get("truths") or []) < 2:
        return {}
    placed = [(o, tr) for o, tr in ((o, reference.track(o, read)) for o in [*p["truths"], *p["navigation"], *p["receivers"]]) if tr]
    return reference.own_reference(p["truth"], placed) if any(o is p["truth"] for o, _t in placed) else {}


def check_sensors(p: Dict, read: Reader, o: Optional[Dict] = None, ids: Sequence[str] = ()) -> List[Dict]:
    o = o or DEFAULTS
    out: List[Dict] = []
    truth = p.get("truth")
    its_truth = own_truths(p, read)
    # an IMU is one element: its accelerometers and gyros together (their rate and gaps; what they measure is checked by
    # the navigation's consistency checks)
    imus: Dict[str, List[Dict]] = {}
    for s in p["sensors"]:
        if s["quantity"] in ("acc", "gyro"):
            grp = re.sub(r"[./][^./]*$", "", s["name"])
            tk = tokens(s["name"])
            if grp == s["name"] and len(tk) > 1:         # imuAccX, imu_acc_x: the first word is the group
                grp = s["name"][:tk[0][1]]
            imus.setdefault(grp, []).append(s)
    for grp, ss in imus.items():
        gs = [gaps(*read(x["id"])) for x in ss]
        g = max(gs, key=lambda x: x["longest"])
        g["rate"] = min((x["rate"] for x in gs if x["rate"]), default=None)
        st, why = sensor_status("acc", g, o)
        el_: Dict[str, Any] = {"element": grp, "sensor": "imu", "quantity": "imu", "ids": [x["id"] for x in ss], "status": st,
                               "why": why if st != "ok" else [("imu_ok", {"rate": g["rate"], "n": len(ss)})], "numbers": g}
        if truth:                                        # GN2: what they measure, against the truth's motion
            axes = imu_against_truth(ss, truth, read, ids, o)
            if axes:
                g["axes"] = axes
                el_["ref"] = [a["ref"] for a in axes if a.get("ref")]
                found = [a for a in axes if a.get("why")]
                if found:
                    el_["status"] = worst([el_["status"]] + [a["status"] for a in found])
                    el_["why"] = [w for w in el_["why"] if w[0] != "imu_ok"] + [w for a in found for w in a["why"]]
                else:
                    el_["why"] = [w for w in el_["why"] if w[0] != "imu_ok"] + [("imuTruthOk", {"n": len(axes), "rate": g["rate"]})]
        out.append(el_)
    for s in p["sensors"]:
        if s["quantity"] in ("acc", "gyro"):
            continue
        q = s["quantity"]
        el: Dict[str, Any] = {"element": s["name"], "sensor": s["sensor"], "quantity": q}
        if s["sensor"] == "gps":
            rcv = next((o for o in p["receivers"] if o["name"] == s.get("object")), None)
            if rcv is None:
                continue
            ids = [rcv["picks"][r]["id"] for r in ("lat", "lon", "alt") if rcv["picks"].get(r)]
            el["ids"] = ids
            mine = its_truth.get(rcv["name"]) or truth
            tpk = mine["picks"] if mine else {}
            el["ref"] = [tpk[r]["id"] for r in ("lat", "lon", "alt") if tpk.get(r)]
            g = gaps(*read(ids[0]))
            if mine and len(ids) >= 2:
                tp = mine["picks"]
                tr = [read(tp[r]["id"]) for r in ("lat", "lon", "alt") if tp.get(r)]
                d = nav_error(tr, [read(i) for i in ids])
                n = {"bias": d["rms"], "noise": None, "lag": None, "rms": d["rms"], "max": d["max"], **g}
                st, why = sensor_status("position", {**n, "bias": None}, o)
                late = _late(tr, [read(i) for i in ids], o["sensorLag"])
                if late:                                 # behind along its own way: a clock, not an error of the place
                    n.update(lag=late["lag"], rest=late["rest"])
                    st = "error"
                    why = [w for w in why if w[0] not in ("sensor_ok", "lag")]
                    why.insert(0, ("posLate", {"v": late["lag"], "d": late["d"], "rest": late["rest"]}))
                elif d["rms"] is not None and d["rms"] > o["biasPos"]:
                    st = "error"
                    why.insert(0, ("posErr", {"v": d["rms"], "max": d["max"], "lim": o["biasPos"]}))
                    why = [w for w in why if w[0] != "sensor_ok"]
                elif why and why[0][0] == "sensor_ok":
                    why = [("pos_ok", {"rms": d["rms"], "rate": g["rate"]})]
                el.update(status=st, why=why, numbers=n)
            else:
                st, why = sensor_status("position", g, o)
                el.update(status=st if st != "ok" else "none", why=why if st != "ok" else [("noTruth", {})], numbers=g)
            out.append(el)
            continue
        if q == "magvec":
            if s["id"] != min(x["id"] for x in p["sensors"] if x["quantity"] == "magvec" and x["sensor"] == s["sensor"]):
                continue                                 # its three axes are one element
            el_m = mag_against_truth([x for x in p["sensors"] if x["quantity"] == "magvec"], truth, read, o)
            if el_m is not None:
                out.append(el_m)
            continue
        el["ids"] = [s["id"]]
        series = read(s["id"])
        ref = _truth_series(truth, q, read) if truth else None
        air = sixdof_extra(truth, ids).get("airspeed") if truth and q == "speed" and s["sensor"] == "airspeed" else None
        if air:
            ref = read(air)
        if ref is None:
            g = gaps(*series)
            el.update(status="none", why=[("noTruth", {})], numbers=g)
            out.append(el)
            continue
        if q == "heading" and o["magDecl"]:
            # magnetic to true: the declination added to the sensor's heading before it is compared
            series = (series[0], _f(series[1]) + o["magDecl"])
        n = sensor_numbers(series, ref, 360.0 if q == "heading" else None)
        if q == "speed" and s["sensor"] == "airspeed" and not air:
            n = {**n, "bias": None if abs(n.get("bias") or 0.0) < WIND else n["bias"], "lag": None}
        if q != "heading":                               # GN2: its scale factor, the delay taken out first
            from svcore import chain_nav as cn
            sc = cn.sensor_fit(series, ref, n.get("lag") or 0.0).get("scale")
            if sc is not None and (air or not (q == "speed" and s["sensor"] == "airspeed")):
                n["scale"] = sc                          # (against the ground speed the wind sets it, not the sensor)
        st, why = sensor_status(q, n, o)
        if n.get("scale") is not None:
            uf = unit_factor(n["scale"])
            if uf:
                st = worst([st, "doubt"])
                why = [w for w in why if w[0] != "sensor_ok"] + [("unitMix", {"a": s["name"], "f": uf[0], "ua": uf[2], "ub": uf[1]})]
            elif abs(n["scale"] - 1) * 100 > o["scaleErr"]:
                st = worst([st, "limit"])
                why = [w for w in why if w[0] != "sensor_ok"] + [("axisScale", {"a": s["name"], "v": n["scale"], "lim": o["scaleErr"]})]
        if q == "heading" and o["magDecl"]:
            n["decl"] = o["magDecl"]
        r_ = TRUTH_OF.get(q)
        tpk = truth["picks"] if truth else {}
        el.update(status=st, why=why, numbers=n, ref=[tpk[r_]["id"]] if r_ and tpk.get(r_) and q != "range" else [])
        out.append(el)
    return out


# ------------------------------------------------------------------------------------------------ navigation

def _imu(p: Dict) -> Optional[Dict]:
    """the IMU's accelerometers and gyros (three axes each, in order x y z) from the plan's sensors"""
    acc = sorted([s for s in p["sensors"] if s["quantity"] == "acc"], key=lambda s: s["name"])
    gyr = sorted([s for s in p["sensors"] if s["quantity"] == "gyro"], key=lambda s: s["name"])
    if len(acc) < 3:
        return None
    return {"acc": [s["id"] for s in acc[:3]], "gyro": [s["id"] for s in gyr[:3]] if len(gyr) >= 3 else None,
            "accUnit": "g" if re.search(r"\[g\]", acc[0]["name"]) else "mps2"}


def gyro_in_degrees(gyro: Sequence[Series], att: Sequence[Series], att_deg: bool) -> bool:
    """Whether the gyros are written in deg/s, by the rates of the attitude they turn with - their names seldom say, and
    57 times is not a fault of the navigation. False (rad/s, the usual) where the vehicle hardly turned."""
    size = []
    for t, y in att:
        t, y = _f(t), _f(y)
        ok = np.isfinite(t) & np.isfinite(y)
        t, y = t[ok], np.unwrap(np.radians(y[ok]) if att_deg else y[ok])
        if len(t) < 20:
            return False
        k = max(1, int(round(0.5 / max(1e-9, float(np.median(np.diff(t)))))))
        size.append(np.percentile(np.abs((y[k:] - y[:-k]) / np.maximum(t[k:] - t[:-k], 1e-9)), 95) if len(y) > 2 * k else 0.0)
    want = float(max(size))
    have = float(max(np.nanpercentile(np.abs(_f(y)), 95) for _t, y in gyro))
    return want > 0.01 and have > 8.0 * want


def _position(obj: Dict, read: Reader) -> Optional[List[Series]]:
    """GN2: an object's latitude, longitude (and altitude) - recorded, or its position in metres placed on Earth from its
    origin (NED / ENU) or by itself (ECEF), as the app's map places it (objcompare.position); None when it cannot be"""
    from svcore import objcompare
    pk = obj.get("picks") or {}
    if obj.get("pos") == "lla" and pk.get("lat") and pk.get("lon"):
        return [read(pk[r]["id"]) for r in ("lat", "lon", "alt") if pk.get(r)]
    if obj.get("pos") in ("ned", "enu", "ecef") and (obj.get("origin") or obj.get("pos") == "ecef"):
        try:
            return [(_f(t), _f(y)) for t, y in objcompare.position(read, obj)]
        except (KeyError, ValueError):
            return None
    return None


def _velocity(obj: Dict, read: Reader, pos: Optional[List[Series]]) -> Tuple[Optional[List[Series]], bool]:
    """north / east / down velocity: recorded, else from the positions (second flag True: derived)"""
    pk = obj.get("picks") or {}
    if all(pk.get(r) for r in ("vn", "ve", "vd")):
        return [read(pk[r]["id"]) for r in ("vn", "ve", "vd")], False
    if pos is None or len(pos) < 3:
        return None, False
    t = _f(pos[0][0])
    if len(t) < 5:
        return None, False
    lat0 = float(np.nanmedian(_f(pos[0][1])))
    n, e = _sphere(lat0, float(np.nanmedian(_f(pos[1][1]))), pos[0][1], np.interp(t, _f(pos[1][0]), _f(pos[1][1])))
    d = -np.interp(t, _f(pos[2][0]), _f(pos[2][1]))
    return [(t, np.gradient(n, t)), (t, np.gradient(e, t)), (t, np.gradient(d, t))], True


def _attitude_deg(obj: Dict, read: Reader) -> Optional[List[Series]]:
    """roll, pitch, yaw in degrees (radians found from the names, else from the values: all three within ±3.3)"""
    pk = obj.get("picks") or {}
    if not all(pk.get(r) for r in ("roll", "pitch", "yaw")):
        return None
    ss = [read(pk[r]["id"]) for r in ("roll", "pitch", "yaw")]
    rad = _att_rad({r: (_f(x[0]), _f(x[1])) for r, x in zip(("roll", "pitch", "yaw"), ss)})
    return [(_f(t), _deg(pk[r]["id"], _f(y), 7.0, rad)) for r, (t, y) in zip(("roll", "pitch", "yaw"), ss)]


def check_navigation(p: Dict, read: Reader, o: Dict, ids: Sequence[str] = ()) -> List[Dict]:
    """GN2: every navigation solution - against the truth (position: horizontal and height apart; velocity; attitude,
    the heading wrapped: RMS, the largest, the drift) - with no truth, against the receiver it is compared with
    (p["navAnswer"]: svcore/chain_answer.navigation), or said not to be compared with anything; against the others, its own consistency (position, velocity,
    IMU, gyros), the IMU + GPS track, its resets; then the solutions together - which one the vehicle flew on and when
    it switched, their spread - and the innovations / test ratios a filter recorded (chain_names.json nav_health)."""
    from svcore import chain_nav as cn
    out: List[Dict] = []
    if "navAnswer" not in p:                             # asked for the chain alone: the same numbers the line over the map has
        from svcore import chain_answer
        p = {**p, "navAnswer": chain_answer.navigation(p, read, ids)}
    ans = p.get("navAnswer") or {}
    truth = p.get("truth") if ans.get("kind", "truth") == "truth" else None
    imu = _imu(p)
    if imu and imu.get("gyro"):
        with_att = next((q for q in [truth, *p["navigation"]] if q and all((q.get("picks") or {}).get(r) for r in ("roll", "pitch", "yaw"))), None)
        if with_att:
            pk_ = with_att["picks"]
            att_ = [read(pk_[r]["id"]) for r in ("roll", "pitch", "yaw")]
            if gyro_in_degrees([read(i) for i in imu["gyro"]], att_, not _att_rad({r: (_f(x[0]), _f(x[1])) for r, x in zip(("roll", "pitch", "yaw"), att_)})):
                as_written, gyros = read, set(imu["gyro"])
                read = lambda i: (lambda q: (q[0], np.radians(_f(q[1]))))(as_written(i)) if i in gyros else as_written(i)      # noqa: E731
    rcv = p["receivers"][0] if p["receivers"] else None
    tpos = _position(truth, read) if truth else None
    tvel, tvel_derived = _velocity(truth, read, tpos) if truth else (None, False)
    tatt = _attitude_deg(truth, read) if truth else None
    positions: Dict[str, Optional[List[Series]]] = {nav["name"]: _position(nav, read) for nav in p["navigation"]}
    one = (truth, tpos, tvel, tvel_derived, tatt, rcv, ans)          # what a solution is judged against; of another vehicle: its own
    rows = {r["name"]: r for r in ans.get("nav") or []}
    for nav in p["navigation"]:
        truth, tpos, tvel, tvel_derived, tatt, rcv, ans = one
        row_ = rows.get(nav["name"]) or {}
        its = next((o for o in p.get("truths") or [] if o["name"] == row_.get("of")), None) if truth else None
        if its is not None:
            truth, tpos, tatt = its, _position(its, read), _attitude_deg(its, read)
            tvel, tvel_derived = _velocity(its, read, tpos)
            rcv = next((o for o in p["receivers"] if o["name"] == (row_.get("gnss") or {}).get("name")), None)
        if row_.get("of"):
            ans = {**ans, "ref": row_["of"], "gnss": row_["gnss"], "noise": row_["noise"]}
        if row_.get("lost") is not None:
            ans = {**ans, "lost": row_["lost"]}
        pk = nav["picks"]
        pos = positions[nav["name"]]
        el: Dict[str, Any] = {"element": nav["name"], "status": "ok", "why": [], "numbers": {"frame": nav.get("pos")}, "spans": [],
                              "ids": [pk[r]["id"] for r in ("lat", "lon", "alt", "px", "py", "pz") if pk.get(r)]}
        if pos is None:
            el.update(status="none", why=[("navNoLla" if nav.get("pos") in (None, "lla") else "navNoOrigin", {"frame": nav.get("pos") or ""})])
            out.append(el)
            continue
        if tpos is not None:
            mine = own_limit(o, "navErr")
            d = nav_error(tpos, pos, mine if mine is not None else np.inf)
            el["numbers"].update(posRms=d["rms"], posMax=d["max"])
            le = cn.lla_errors(tpos, pos)
            el["numbers"]["horiz"] = cn.stats(le["t"], le["horiz"])
            if le["height"] is not None:
                el["numbers"]["height"] = cn.stats(le["t"], le["height"])
            row = next((r for r in ans.get("nav") or [] if r["name"] == nav["name"]), None)
            if mine is None and row and row.get("judge"):      # no limit of a person's: the one rule (svcore/nav_judge.py)
                _judged(el, row, ans, _judged_height(nav, le, tpos, _position(rcv, read) if rcv else None, ans, ids, read), nav, tpos, pos, read)
            if mine is not None and d["spans"]:
                el["status"] = "error"
                el["spans"] += [{**s, "what": "truth"} for s in d["spans"]]
                el["why"].append(("navErr", {"n": len(d["spans"]), "max": d["max"], "t0": d["spans"][0]["t0"], "lim": o["navErr"]}))
            vel, _ = _velocity(nav, read, None)
            if vel is not None and tvel is not None:
                ve = cn.axis_errors(tvel, vel)
                el["numbers"]["vel"] = ve
                el["numbers"]["velRms"] = [x["rms"] for x in ve]
                el["numbers"]["truthVelDerived"] = tvel_derived
                worst_v = max((x["rms"] or 0.0) for x in ve)
                if own_limit(o, "navVelErr") is None:
                    _against_truth(el, "vel", nav, truth, tvel, vel, ("N", "E", "D"), _velocity(rcv, read, None)[0] if rcv else None, ans, ids, read)
                elif worst_v > o["navVelErr"]:
                    el["status"] = "error"
                    el["why"].append(("navVelErr", {"v": worst_v, "lim": o["navVelErr"], "axis": "NED"[[x["rms"] or 0.0 for x in ve].index(worst_v)]}))
            att = _attitude_deg(nav, read)
            if att is not None and tatt is not None:
                ae = cn.axis_errors(tatt, att, 360.0)
                el["numbers"]["att"] = ae
                el["numbers"]["attRms"] = [x["rms"] for x in ae]
                worst_a = max((x["rms"] or 0.0) for x in ae)
                if own_limit(o, "navAttErr") is None:
                    _against_truth(el, "att", nav, truth, tatt, att, ("roll", "pitch", "heading"), None, ans, ids, read)
                elif worst_a > o["navAttErr"]:
                    el["status"] = "error"
                    names = ("roll", "pitch", "heading")
                    el["why"].append(("navAttErr", {"v": worst_a, "lim": o["navAttErr"], "axis": names[[x["rms"] or 0.0 for x in ae].index(worst_a)]}))
        against = next((r for r in ans.get("nav") or [] if r["name"] == nav["name"]), None) if tpos is None else None
        if against:                                      # a gap from a receiver: beyond what is usual between them, or not
            el["numbers"]["against"] = {"ref": ans["ref"], "kind": ans["kind"], **against}
            if against["stands"]:
                el["status"] = "doubt"
                el["why"].append(("navFrom", {"ref": ans["ref"], "max": against["max"], "t": against["t"], "n": ans["noise"]}))
            else:
                el["why"].append(("navNear", {"ref": ans["ref"], "n": ans["noise"]}))
        odd = (ans.get("together") or {}) if tpos is None and not against else {}
        if odd.get("odd") == nav["name"]:                # nothing to compare it with but the other solutions: it left them
            el["status"] = "doubt"
            el["why"].append(("navLeft" if odd["all"] else "navLeftThen", {"max": odd["max"], "t": odd["t"], "r": odd["rest"]}))
        for other in p["navigation"]:
            op = positions.get(other["name"])
            if other is nav or op is None or (rows.get(other["name"]) or {}).get("of") != row_.get("of"):
                continue
            d = nav_error(op, pos, np.inf)
            el["numbers"].setdefault("vs", []).append({"other": other["name"], "rms": d["rms"], "max": d["max"]})
        # resets: a jump in position its motion around does not explain
        t0_, la_ = _f(pos[0][0]), _f(pos[0][1])
        if len(t0_) > 5:
            from svcore import reference as rf
            t0_, la_, lo_ = rf.fixes([t0_, la_, np.interp(t0_, _f(pos[1][0]), _f(pos[1][1]))])
            n_, e_ = _local(float(np.nanmedian(la_)), float(np.nanmedian(lo_)), la_, lo_)
            rs = cn.resets(t0_, n_, e_, own_limit(o, "navJump"), rf.step_of(la_))
            if rs:
                el["numbers"]["resets"] = rs
                # against a reference the jump itself is a fact (a filter that comes back jumps): how far off it was is judged above
                if own_limit(o, "navJump") is not None or tpos is None:
                    el["status"] = worst([el["status"], "doubt"])
                el["why"].append(("navReset", {"n": len(rs), "t": rs[0]["t"], "v": max(x["jump"] for x in rs),
                                                 **({"lim": o["navJump"]} if own_limit(o, "navJump") is not None else {})}))
                if own_limit(o, "navJump") is None:
                    el["why"][-1] = ("navJumps", el["why"][-1][1])
        # consistency: its position against its velocity, its velocity against its IMU, its attitude against the gyros
        vel_ids = [pk[r]["id"] for r in ("vn", "ve", "vd") if pk.get(r)]
        att_ids = [pk[r]["id"] for r in ("roll", "pitch", "yaw") if pk.get(r)]
        checks: List[Tuple[str, List[Series], Dict]] = []
        if len(vel_ids) == 3 and len(pos) == 3:
            checks.append(("posvel", [*pos, *[read(i) for i in vel_ids]], {}))
        if len(vel_ids) == 3 and len(att_ids) == 3 and imu:
            unit = "rad" if _att_rad({r: (lambda q: (_f(q[0]), _f(q[1])))(read(pk[r]["id"])) for r in ("roll", "pitch", "yaw")}) else "deg"
            checks.append(("velimu", [read(i) for i in [*vel_ids, *att_ids, *imu["acc"]]], {"att": "euler", "angleUnit": unit, "accUnit": imu["accUnit"]}))
            if imu.get("gyro"):
                checks.append(("gyroatt", [read(i) for i in [*att_ids, *imu["gyro"]]], {"att": "euler", "angleUnit": unit, "gyroUnit": "rad"}))
        cons: List[Dict[str, Any]] = []
        for cid, sigs, params in checks:
            try:
                rc = nc.check(cid, sigs, params)
            except Exception as ex:                     # one check that cannot run does not stop the others
                cons.append({"check": cid, "error": str(ex)})
                continue
            cons.append({"check": cid, "rms": rc["rms"], "max": rc["max"], "threshold": rc["threshold"], "unit": rc["unit"], "n": len(rc["spans"])})
            if rc["spans"]:                              # it contradicts itself, or only more than is usual for it
                el["status"] = worst([el["status"], "error" if rc["own"] or rc["contradicts"] else "doubt"])
                el["spans"] += [{**sp_, "what": cid} for sp_ in rc["spans"]]
                el["why"].append(("navcheck", {"check": cid, "n": len(rc["spans"]), "t0": rc["spans"][0]["t0"], "max": rc["max"], "unit": rc["unit"]}))
        el["numbers"]["checks"] = cons
        # the IMU integrated to a track, aided by the GPS, against the solution
        if imu and len(att_ids) == 3 and rcv is not None and nav.get("pos") == "lla":
            try:
                el["numbers"]["ins"] = imu_track(read, imu, att_ids, rcv, nav)
                ins_ = el["numbers"]["ins"]
                mine_ = own_limit(o, "navErr")
                far = ins_["max"] is not None and ins_["max"] > 2 * mine_ if mine_ is not None else _track_far(ins_.pop("_d"), ans)
                ins_.pop("_d", None)
                # (judged against the truth and sound: then it is this track, made here of the IMU and a noisy GPS, that is the farther one)
                sound = next((r["judge"]["verdict"] == "ok" for r in ans.get("nav") or [] if r["name"] == nav["name"] and r.get("judge")), False) and mine_ is None
                if far and not sound:
                    el["status"] = worst([el["status"], "doubt"])
                    el["why"].append(("insFar", {"max": ins_["max"], "t": ins_.get("t")}))
            except Exception as e:
                el["numbers"]["ins"] = {"error": str(e)}
        elif not imu:
            el["why"].append(("noImu", {}))
        el["why"].sort(key=lambda w: w[0] in _NOTES)      # what is judged first, then the facts and the notes
        if tpos is not None and el["status"] == "ok" and all(c in _NOTES for c, _v in el["why"]) and el["why"]:
            el["why"].insert(0, ("navTruth", {"rms": el["numbers"].get("posRms"), "max": el["numbers"].get("posMax")}))
        if el.pop("_unjudged", False) and el["status"] == "ok":        # its error is a number with nothing to judge it by
            el["status"] = "partial" if any("rms" in c for c in cons) else "none"
        if not el["why"]:
            el["why"].append(("nav_ok", {"rms": el["numbers"].get("posRms")}))
        if tpos is None and not against and ans.get("ref") != nav["name"]:   # said last: what was found stands before what was not looked at
            if el["status"] == "ok" and not any("rms" in c for c in cons):
                el["status"] = "none"
            el["why"].append(("navEach" if ans.get("together") else "navNoTruth", {}))
        out.append(el)
        # INS1: the IMU alone (no GPS) from this solution's start - how fast pure dead reckoning leaves it; an
        # observation (it always drifts: no criterion says how much is too much)
        if imu and len(att_ids) == 3 and len(pos) >= 2:
            try:
                al = imu_alone(read, imu, att_ids, pos, _velocity(nav, read, pos)[0], o["navErr"])
                if al.get("n"):
                    series_ = al.pop("series")
                    why_ = [_ins_alone_why(al)]
                    far = al["bias"] is not None and al["bias"] > o["biasAcc"]   # no accelerometer is that bad: its attitude is
                    if far:
                        why_.append(("insAloneFar", {"bias": al["bias"], "lim": o["biasAcc"]}))
                    out.append({"element": nav["name"] + " · IMU alone", "kind": "insalone", "status": "doubt" if far else "ok",
                                "ids": [], "why": why_, "numbers": al, "_series": series_})
            except Exception as ex:                    # an IMU that cannot be integrated: said, the rest goes on
                out.append({"element": nav["name"] + " · IMU alone", "kind": "insalone", "status": "none", "ids": [],
                            "why": [("unreadable", {"e": str(ex)})], "numbers": {}})
    from svcore.reference import published
    truth, tpos, tvel, tvel_derived, tatt, rcv, ans = one
    placed: Dict[str, Sequence[Series]] = {k: v for k, v in positions.items() if v is not None and not (rows.get(k) or {}).get("of")}      # (of one vehicle)
    if len(placed) >= 2:                                 # the solutions together: their spread, the one flown on
        sp = cn.spread(placed)
        main = p["navigation"][0]["name"]
        # which one it flew on is asked only of a published copy (POS) - never of one solution among several
        act = cn.active(placed[main], {k: v for k, v in placed.items() if k != main}) if main in placed and len(placed) >= 3 and published(main) else None
        if sp is not None:
            why: List[Tuple[str, Dict]] = []
            st = "ok"
            tg = ans.get("together") or {}
            mine = own_limit(o, "navErr")
            if mine is None and tg.get("stands"):         # by their own usual distance from each other, as the line over the map
                st = "doubt"
            if mine is None and tg.get("stands") and not tg.get("odd"):
                why.append(("navApart", {"n": len(sp["names"]), "max": tg["max"], "t": tg["t"], "usual": tg["usual"]}))
            elif mine is not None and (sp["max"] or 0.0) > mine:
                st = "doubt"
                why.append(("navSpread", {"n": len(sp["names"]), "max": sp["max"], "t": sp["tMax"], "rms": sp["rms"], "lim": o["navErr"]}))
            elif st == "ok":
                why.append(("navSpreadOk", {"n": len(sp["names"]), "max": tg.get("max", sp["max"])}))
            if st == "doubt" and tg.get("odd"):
                why.append(("navOdd" if tg["all"] else "navOddThen", {"name": tg["odd"], "max": tg["max"], "t": tg["t"], "r": tg["rest"]}))
            if act is not None:
                why.append(("navActive", {"main": main, "segs": act["segments"]}))
            out.append({"element": "solutions", "kind": "spread", "status": st, "why": why, "ids": [],
                        "numbers": {"spread": {k: v for k, v in sp.items() if k not in ("t", "d")}, "active": act}})
    out += innovations_check(ids, read, o)
    return out


_NOTES = ("navLost", "navLate", "navVelSteady", "navAttSteady", "navMost", "navJumps", "navStdOver", "navStdUnder", "noImu")


def _judged(el: Dict[str, Any], row: Dict[str, Any], ans: Dict[str, Any], height: Optional[Dict[str, Any]], nav: Dict, tpos: List[Series],
            pos: List[Series], read: Reader) -> None:
    """What `reference.compare` judged of a solution's place (and here of its height) into its element: a doubt with what it
    is measured by, the facts of each loss of the GNSS, a note of its delay; its own uncertainty against its error."""
    gnss = ans.get("gnss") or {}
    for what, j in (("", row["judge"]), ("Height", height)):
        if not j:
            continue
        if j["verdict"] == "doubt":
            el["status"] = worst([el["status"], "doubt"])
            el["spans"] += [{**s, "what": "height" if what else "truth"} for s in j["spans"]]
            v = {"max": j["maxIn"], "t0": j["spans"][0]["t0"], "k": j["k"]}
            if j["by"] == "gnss":
                el["numbers"].setdefault("limits", {})[what] = j["limit"]
                el["why"].append(("nav%sOffGnss" % what, {**v, "n": j["base"], "name": gnss.get("name", ""), "s": row["seconds"] if not what else None}))
            elif j["by"] == "others":
                el["why"].append(("navOffOthers", {**v, "n": j["base"]}))
            else:
                el["why"].append(("nav%sOffSigma" % what, v))
            if not what and any(x["back"] is False for x in j["lost"]):
                el["why"].append(("navNotBack", {"t": next(x["t1"] for x in j["lost"] if x["back"] is False)}))
        elif j["verdict"] is None and not what and j["max"] is not None:
            el["_unjudged"] = True
            el["why"].append(("navNumber", {"max": j["max"], "t": j["tMax"]}))
    if row["judge"]["lost"]:
        el["numbers"]["lost"] = row["judge"]["lost"]
        el["why"].append(("navLost", {"lost": row["judge"]["lost"]}))
    if row.get("lag", 0.0) >= 0.1:
        el["why"].append(("navLate", {"v": row["lag"]}))
    if nav.get("std"):                                   # IN6: its own uncertainty against its real error, over the whole recording
        ts = _f(read(nav["std"])[0])
        sig = sigma_at(ts, nav["std"], read)
        c = nav_consistency(tpos, pos, (ts, sig)) if sig is not None else None
        if c:
            el["numbers"]["std"] = c
            if c["verdict"] != "ok":
                el["why"].append(("navStdOver" if c["verdict"] == "over" else "navStdUnder", c))


def _judged_height(nav: Dict, le: Dict[str, Any], tpos: List[Series], rpos: Optional[List[Series]], ans: Dict[str, Any], ids: Sequence[str],
                   read: Reader) -> Optional[Dict[str, Any]]:
    """The height's own judgement: against the median error of the GNSS's height, or the uncertainty logged for it."""
    from svcore import chain_nav as cn, nav_judge as nj, reference as rf
    if le["height"] is None:
        return None
    gnss, base = ans.get("gnss"), None
    if gnss and rpos is not None and len(rpos) > 2:
        late = [(t[np.isfinite(y)] - gnss["lag"], y[np.isfinite(y)]) for t, y in ((_f(t), _f(y)) for t, y in rpos)]        # (the empty cells of a slower receiver are no samples of it)
        if not all(len(q[0]) for q in late):
            late = []
        rh = cn.lla_errors(tpos, late)["height"] if late else None
        if rh is not None:
            fix = np.isfinite(rh) & ~nj._within(le["t"], ans.get("lost") or [])
            base = float(np.median(np.abs(rh[fix]))) if fix.sum() >= 20 else None
    sig = sigma_at(le["t"], stated(nav, ids, "height") or stated(nav, ids, "pos"), read)
    if base is None and sig is None:
        return None
    return {**nj.judge(le["t"], le["height"], base, ans.get("lost") or [], sig, rf.step_of(tpos[2][1], 1.0)), "base": base}


def _against_truth(el: Dict[str, Any], what: str, nav: Dict, truth: Optional[Dict], ref: Sequence[Series], mine: Sequence[Series], axes: Sequence[str],
                   rcv: Optional[Sequence[Series]], ans: Dict[str, Any], ids: Sequence[str], read: Reader) -> None:
    """A solution's velocity or attitude against the truth's: judged as its place is (svcore/nav_judge.py) - against the
    receiver's own velocity, or the uncertainty logged for it - and with neither, its size alone. An offset that stands all
    along is a note, unless the reference states an accuracy and it is larger."""
    from svcore import chain_nav as cn, nav_judge as nj
    code, period = ("navVel", None) if what == "vel" else ("navAtt", 360.0)
    lost = ans.get("lost") or []
    err, most, notes = {}, None, []
    for k, (name, r, m) in enumerate(zip(axes, ref, mine)):
        t = _f(r[0])
        e = cn.on(t, m) - _f(r[1])
        err[name] = (t, cn.wrap(e, period) if period else e)
        off = nj.steady(*err[name])
        if off is not None:
            notes.append({"axis": name, "v": off, "far": False})
            own = sigma_at(t, stated(truth, ids, "vel" if what == "vel" else "heading" if name == "heading" else "att") or
                           (stated(truth, ids, "att") if what == "att" else None), read)
            notes[-1]["far"] = own is not None and off > float(np.nanmedian(own))
        base = None
        if rcv is not None and k < len(rcv):
            re_ = cn.on(t, rcv[k]) - _f(r[1])
            fix = np.isfinite(re_) & ~nj._within(t, lost)
            base = float(np.median(np.abs(re_[fix]))) if fix.sum() >= 20 else None
        sig = sigma_at(t, stated(nav, ids, what if what == "vel" or name != "heading" else "heading") or (stated(nav, ids, "att") if what == "att" else None), read)
        j = nj.judge(t, err[name][1] - (np.sign(np.nanmedian(err[name][1])) * off if off is not None else 0.0), base, lost, sig)
        if j["max"] is None:
            continue
        x = {"axis": name, "max": j["maxIn"] if j["verdict"] == "doubt" else j["max"], "t0": j["spans"][0]["t0"] if j["spans"] else j["tMax"], "j": j, "k": j["k"]}
        if most is None or (j["verdict"] == "doubt", x["max"]) > (most["j"]["verdict"] == "doubt", most["max"]):
            most = x
    if most is not None and most["j"]["verdict"] == "doubt":
        el["status"] = worst([el["status"], "doubt"])
        el["spans"] += [{**s, "what": code} for s in most["j"]["spans"]]
        el["why"].append((code + ("OffGnss" if most["j"]["by"] == "gnss" else "OffSigma"), {"axis": most["axis"], "max": most["max"], "t0": most["t0"], "k": most["k"]}))
    elif most is not None:
        el["numbers"][what + "Most"] = {"axis": most["axis"], "max": most["max"], "t": most["t0"]}
    if notes:
        n = max(notes, key=lambda x: (x["far"], x["v"]))
        if n["far"]:
            el["status"] = worst([el["status"], "doubt"])
        el["why"].append((code + ("SteadyFar" if n["far"] else "Steady"), {"axis": n["axis"], "v": n["v"]}))


def _track_far(d: Tuple[np.ndarray, np.ndarray], ans: Dict[str, Any]) -> bool:
    """Whether the IMU + GPS track left the solution: by the same rule, against the GNSS that aids it."""
    from svcore import nav_judge as nj
    base = (ans.get("gnss") or {}).get("m")
    return base is not None and nj.judge(*d, base, ans.get("lost") or [])["verdict"] == "doubt"


def innovations_check(ids: Sequence[str], read: Reader, o: Dict) -> List[Dict]:
    """GN2: a filter's innovations and test ratios, found by their leaves in a group that names a filter
    (chain_names.json nav_health): one element per group - each innovation's RMS and largest; a test ratio over 1 (the
    measurement refused) more than `innovShare` % of the time is a doubt"""
    from svcore import chain_nav as cn
    H = WORDS["nav_health"]
    groups: Dict[str, Dict[str, Dict[str, Series]]] = {}
    for i in ids:
        nm = rp.bare(i.split("/", 1)[1]) if "/" in i else i
        if "." not in nm:
            continue
        g, leaf = nm.rsplit(".", 1)
        fam = re.sub(r"\[\d+\]$|\d+$", "", g.split(".")[-1].lower())
        if not any(fam.startswith(w) or fam == w for w in H["groups"]):
            continue
        lf = leaf.lower()
        kind = "ratio" if lf in H["ratio"] else "innovation" if (lf in H["innovation"] or lf.startswith("innov")) else None
        if kind:
            groups.setdefault(g, {"ratio": {}, "innovation": {}})[kind][leaf] = read(i)
    out = []
    for g, kinds in groups.items():
        inn = cn.innovations(kinds["innovation"], False)
        rat = cn.innovations(kinds["ratio"], True)
        if not inn and not rat:
            continue
        why: List[Tuple[str, Dict]] = []
        st = "ok"
        over = {k: v for k, v in rat.items() if v.get("over", 0.0) * 100 > o["innovShare"]}
        if over:
            st = "doubt"
            k, v = max(over.items(), key=lambda kv: kv[1]["over"])
            why.append(("innovOver", {"n": len(over), "name": k, "share": v["over"], "max": v["max"], "t": v["tMax"], "lim": o["innovShare"]}))
        else:
            why.append(("innovOk", {"n": len(inn) + len(rat), "max": max([v["max"] for v in rat.values()], default=None)}))
        out.append({"element": g, "kind": "innovations", "status": st, "why": why, "ids": [], "numbers": {"innovations": inn, "ratios": rat}})
    return out


def imu_track(read: Reader, imu: Dict, att: Sequence[str], rcv: Dict, nav: Dict) -> Dict:
    """svcore/ins.py: the accelerometers turned by the solution's attitude, integrated and aided by the GPS (a Kalman
    filter, smoothed) - its horizontal distance from the solution: rms, max and when"""
    from svcore import ins as ins_mod
    unit = "rad" if np.nanmax(np.abs(_f(read(att[0])[1]))) <= 3.3 else "deg"
    sigs = [read(i) for i in imu["acc"]] + [read(i) for i in att] + [read(rcv["picks"][r]["id"]) for r in ("lat", "lon", "alt")]
    params = {"att": "euler", "unit": unit, "aid": "gps", "acc_unit": imu["accUnit"]}
    sol = ins_mod.solve(sigs, params)
    t, pn = _f(sol["t"]), sol["p"]
    ref = sol["ref"]
    pk = nav["picks"]
    ta, ya = read(pk["lat"]["id"])
    to, yo = read(pk["lon"]["id"])
    la = np.interp(t, _f(ta), _f(ya))
    lo = np.interp(t, _f(to), _f(yo))
    n, e = _sphere(ref[0], ref[1], la, lo)
    d = np.hypot(n - pn[0], e - pn[1])
    ok = np.isfinite(d)
    k = int(np.argmax(np.where(ok, d, -1)))
    return {"rms": float(np.sqrt(np.mean(d[ok] ** 2))), "max": float(d[k]), "t": float(t[k]), "_d": (t, d)}


def _ins_alone_why(al: Dict) -> Tuple[str, Dict]:
    """INS1's reason: held within the limit all along, or how far after the latest of 10 / 30 / 60 s and when it left"""
    at = next((x for x in reversed(al["at"]) if x["t"] <= 60.0), None)
    common = {"lim": al["lim"], "bias": al["bias"]}
    if al["held"]:
        return ("insAloneHeld", {**common, "span": al["span"], "final": al["final"]})
    return ("insAlone", {**common, "h": at["h"] if at else al["final"], "ht": at["t"] if at else al["span"], "within": al["within"]})


def imu_alone(read: Reader, imu: Dict, att: Sequence[str], pos: List[Series], vel: Optional[List[Series]], lim: float) -> Dict:
    """INS1 (owner, 2026-12-14): the IMU integrated ALONE - no GPS - turned by the solution's attitude, from the
    solution's own position and velocity at the IMU's first sample (svcore/ins.py, aid none), against the solution:
    how far pure dead reckoning drifts per axis over time (chain_nav.drift). The series for its plot under "series"."""
    from svcore import chain_nav as cn
    from svcore import ins as ins_mod
    unit = "rad" if np.nanmax(np.abs(_f(read(att[0])[1]))) <= 3.3 else "deg"
    acc = [read(i) for i in imu["acc"]]
    tl, yl = _f(pos[0][0]), _f(pos[0][1])
    to, yo = _f(pos[1][0]), _f(pos[1][1])
    ta = _f(acc[0][0])
    t0 = max(float(ta[np.isfinite(ta)][0]), float(tl[np.isfinite(yl)][0]))
    lat0, lon0 = float(np.interp(t0, tl, yl)), float(np.interp(t0, to, yo))
    alt0 = float(np.interp(t0, _f(pos[2][0]), _f(pos[2][1]))) if len(pos) > 2 else 0.0
    params: Dict[str, Any] = {"att": "euler", "unit": unit, "aid": "none", "acc_unit": imu["accUnit"], "t_start": t0,
                              "ref": "manual", "ref_lat": lat0, "ref_lon": lon0, "ref_alt": alt0}
    if vel is not None:
        v0 = [float(np.interp(t0, _f(v[0]), _f(v[1]))) for v in vel]
        if all(np.isfinite(v0)):
            params["v0"] = v0
    sol = ins_mod.solve(acc + [read(i) for i in att], params)
    t, pn = _f(sol["t"]), sol["p"]
    n, e = _sphere(lat0, lon0, np.interp(t, tl, yl), np.interp(t, to, yo))
    d = -(np.interp(t, _f(pos[2][0]), _f(pos[2][1])) - alt0) if len(pos) > 2 else np.full_like(t, np.nan)
    dn, de, dd = pn[0] - n, pn[1] - e, pn[2] - d
    dv = [sol["v"][k] - np.interp(t, _f(vel[k][0]), _f(vel[k][1])) for k in range(3)] if vel is not None else None
    out = cn.drift(t - t0, dn, de, np.nan_to_num(dd, nan=0.0), lim, dv)
    out["series"] = {"t": t, "n": dn, "e": de, "d": dd}
    return out


# ------------------------------------------------------------------------------------------------ units across the chain

STAGE_ORDER = ("sixdof", "navigation", "sensors", "guidance", "control")
CMD_LEAVES = ("_cmd", "_ref", "_sp", "_des", "_target", "_tgt", "_demand", "_dem", "_err", "_error")
_UNIT = re.compile(r"\[([^\]]+)\]\s*$")


def same_quantity(leaf: str, parent: str) -> Optional[str]:
    """GN6: the quantity a measured leaf carries (roll, alt, p...); n / e / d count only under a velocity group"""
    leaf = leaf.lower()
    if any(leaf.endswith(c) for c in CMD_LEAVES):
        return None
    for q, ws in WORDS["same_quantity"].items():
        if q.startswith("_") or leaf not in ws:
            continue
        if q in ("vn", "ve", "vd") and len(leaf) == 1 and parent not in ("vel", "velocity", "v"):
            return None
        return q
    return None


def units_across(p: Dict, read: Reader, ids: Sequence[str], o: Dict) -> Dict[str, List[Dict]]:
    """GN6: every quantity carried at two stages compared - each signal against the first stage that has it (the truth,
    else the navigation...), and each loop's command against its measured value: the unit (57.3, 100, 3.6... unless both
    names say their units), the sense (up against down), the origin of a height, the wrapping of an angle, the clock, the
    delay. One element per mismatch, naming both signals, in the later signal's stage; one sound element per stage that
    had pairs and no mismatch."""
    from svcore import chain_units as cu
    truth = (p.get("truth") or {}).get("prefix", "").lower()
    under = tuple(n["prefix"].lower() + "." for n in p.get("navigation") or [] if n.get("prefix"))
    sens = {x.get("id") for x in p.get("sensors") or []} | {v for x in p.get("sensors") or [] for v in (x.get("ids") or {}).values()
                                                            if isinstance(x.get("ids"), dict)}
    by_q: Dict[str, List[Tuple[int, str, str]]] = {}
    for i in ids:
        bare = rp.bare(i.split("/", 1)[1])
        parts = bare.split(".")
        if len(parts) < 2:
            continue
        q = same_quantity(parts[-1], parts[-2].lower())
        if not q:
            continue
        grp = [re.sub(r"\[\d+\]$", "", x.lower()) for x in parts[:-1]]     # GPS[0] is a GPS
        own = ".".join(parts[:-1]).lower() + "."               # ekf[0]. / uav.ekf_1. / nav.att. : under its own object
        stage = "sixdof" if truth and own.startswith(truth + ".") else "navigation" if own.startswith(under) else "sensors" if i in sens or sensor_of(grp) else layer_of(grp, kind_of(parts[-1]))
        if stage not in STAGE_ORDER:
            continue
        by_q.setdefault(q, []).append((STAGE_ORDER.index(stage), i, stage))
    pairs: List[Tuple[str, str, str, str]] = []           # (quantity, reference, signal, stage)
    for q, xs in by_q.items():
        xs.sort()
        for _, i, stg in xs[1:]:
            if xs[0][1] != i:
                pairs.append((q, xs[0][1], i, stg))
    for lp in p.get("loops") or []:
        if lp.get("layer") in ("guidance", "control") and lp.get("kind") not in ("actuator", "path"):
            q = same_quantity(_tail(rp.bare(lp["measured"].split("/", 1)[1])), "") or lp.get("kind") or ""
            pairs.append((q, lp["setpoint"], lp["measured"], lp["layer"]))
    out: Dict[str, List[Dict]] = {}
    seen: Dict[str, int] = {}
    for q, a, b, stg in pairs:
        try:
            ta, ya = read(a)
            tb, yb = read(b)
            c = cu.compare(_f(ta), _f(ya), _f(tb), _f(yb), wraps=q in ("yaw", "course") or q == "course",
                           height=q in ("alt", "altitude"), offset_lim=o["wpAltErr"])
        except Exception:
            continue
        seen[stg] = seen.get(stg, 0) + 1
        loop = any(lp.get("setpoint") == a and lp.get("measured") == b for lp in p.get("loops") or [])
        why = [w for w in cu.findings(c, o["sensorLag"]) if not ((loop or stg == "sensors") and w[0] == "stageLag")]    # a loop's delay: its tracking
        ua, ub = (_UNIT.search(x.split("/", 1)[1]) for x in (a, b))
        if ua and ub and ua.group(1).strip() != ub.group(1).strip():    # both say their units: a factor is only a conversion
            why = [w for w in why if w[0] != "unitPair"]
        if not why:
            continue
        na, nb = rp.bare(a.split("/", 1)[1]), rp.bare(b.split("/", 1)[1])
        # two heights from different origins are an observation - unless a command and its measured value differ so
        bad = [w for w in why if w[0] != "heightRef" and w[0] != "stageLag"] or (loop and any(w[0] == "heightRef" for w in why))
        st = "doubt" if bad else "ok"
        out.setdefault(stg, []).append({"element": f"{na} ↔ {nb}", "kind": "units", "status": st, "ids": [a, b],
                                        "why": [(k, {**v, "a": na, "b": nb}) for k, v in why],
                                        "numbers": {k: c[k] for k in ("scale", "bias", "lag", "r2")}})
    for stg, n in seen.items():
        if not any(e["status"] != "ok" for e in out.get(stg, [])) and not out.get(stg):
            out.setdefault(stg, []).append({"element": "units", "kind": "units", "status": "ok", "ids": [],
                                            "why": [("unitsOk", {"n": n})], "numbers": {"pairs": n}})
    return out


# ------------------------------------------------------------------------------------------------ frequency sweeps

def _leaf_in(i: str, groups: Sequence[str], words: Sequence[str]) -> bool:
    parts = rp.bare(i.split("/", 1)[1]).lower().split(".")
    return len(parts) >= 2 and re.sub(r"\[\d+\]$", "", parts[-2]) in groups and parts[-1] in words


def sweeps(p: Dict, read: Reader, ids: Sequence[str], o: Dict) -> Dict[str, List[Dict]]:
    """GN7: every frequency sweep the recording holds - ArduPilot's System ID (its plan beside it), a chirp in a loop's
    command (the closed loop's response: bandwidth, delay, peaking, the margins of L = T / (1 - T)), a chirp in a mixer
    input (the body rate's response; whether the loop above was closed around it, from its command's coherence with the
    sweep). {stage: elements}"""
    from svcore import chain_freq as cf
    W = WORDS["sweep"]
    found: List[Dict[str, Any]] = []                  # {stage, x, y, path, t0, t1, f0, f1, plan, c}
    # ArduPilot System ID
    tg = next((i for i in ids if _leaf_in(i, W["groups"], W["input"])), None)
    if tg:
        fq = next((i for i in ids if _leaf_in(i, W["groups"], W["freq"])), None)
        plan_ids = {k: next((i for i in ids if _leaf_in(i, W["plan_groups"], W[k])), None) for k in ("axis", "start", "stop", "rec")}
        tx, yx = read(tg)
        tx, yx = _f(tx), _f(yx)
        if fq:
            tf, yf = read(fq)
            on = np.interp(tx, _f(tf), _f(yf)) > 0
        else:
            on = np.abs(yx) > 0
        for a, b in _runs(on, tx, 5.0):
            plan: Dict[str, Any] = {}
            for k, sid in plan_ids.items():
                if sid:
                    tp, yp = read(sid)
                    tp, yp = _f(tp), _f(yp)
                    j = np.flatnonzero(tp <= b)
                    if len(j):
                        plan[k] = float(yp[j[-1]])
            ax, path = W["axes"].get(str(int(plan.get("axis", 0) or 0)), [None, "command"])
            yid = next((i for i in ids if ax and _leaf_in(i, W["groups"], W["responses"].get(ax, []))), None)
            if not yid:
                continue
            done = cf.find_chirps(tx[(tx >= a) & (tx <= b)], yx[(tx >= a) & (tx <= b)], 4, 2.0)
            f0 = plan.get("start") or (done[0]["f0"] if done else None)
            f1 = plan.get("stop") or (done[0]["f1"] if done else None)
            if not f0 or not f1:
                continue
            found.append({"stage": "control", "x": tg, "y": yid, "path": path, "t0": a, "t1": b, "f0": f0, "f1": f1,
                          "plan": {"f0": plan.get("start"), "f1": plan.get("stop"), "dur": plan.get("rec")},
                          "done": {"f0": done[0]["f0"] if done else None, "f1": done[0]["f1"] if done else None,
                                   "dur": (done[0]["t1"] - done[0]["t0"]) if done else b - a}})
    # a chirp in a loop's command; then in a mixer input
    for lp in p.get("loops") or []:
        if lp.get("layer") not in ("guidance", "control"):
            continue
        t, y = read(lp["setpoint"])
        for c in cf.find_chirps(_f(t), _f(y), o.get("sweepCycles", 8), 3.0):
            found.append({"stage": lp["layer"], "x": lp["setpoint"], "y": lp["measured"], "path": "command", **c,
                          "done": {"f0": c["f0"], "f1": c["f1"], "dur": c["t1"] - c["t0"]}})
    rates = body_rates(p, ids)
    for ax, sid in ((p.get("mixer") or {}).get("inputs") or {}).items():
        if ax not in rates:
            continue
        t, y = read(sid)
        for c in cf.find_chirps(_f(t), _f(y), 8, 3.0):
            found.append({"stage": "control", "x": sid, "y": rates[ax], "path": "mixer", **c,
                          "done": {"f0": c["f0"], "f1": c["f1"], "dur": c["t1"] - c["t0"]}})
    out: Dict[str, List[Dict]] = {}
    done_frf: List[Tuple[str, str, Dict]] = []
    for sw in found:
        tx, yx = read(sw["x"])
        ty, yy = read(sw["y"])
        tx, yx = _f(tx), _f(yx)
        k = (tx >= sw["t0"]) & (tx <= sw["t1"])
        if k.sum() < 64:
            continue
        yi = np.interp(tx[k], _f(ty), _f(yy))
        r = cf.frf(tx[k], yx[k], yi, sw["f0"], sw["f1"])
        nx, ny = rp.bare(sw["x"].split("/", 1)[1]), rp.bare(sw["y"].split("/", 1)[1])
        el: Dict[str, Any] = {"element": f"sweep {nx} → {ny}", "kind": "sweep", "ids": [sw["x"], sw["y"]]}
        n: Dict[str, Any] = {"t0": sw["t0"], "t1": sw["t1"], "f0": sw["f0"], "f1": sw["f1"], "path": sw["path"],
                             "plan": sw.get("plan"), "done": sw.get("done")}
        why: List[Tuple[str, Dict]] = []
        if r is None or cf.judged(r, o["cohMin"]).sum() < 4:
            el.update(status="none", why=[("sweepCoh", {"x": nx, "y": ny, "c": o["cohMin"], "t0": sw["t0"], "t1": sw["t1"]})], numbers=n)
            out.setdefault(sw["stage"], []).append(el)
            continue
        closed = sw["path"] == "command"
        if sw["path"] == "mixer":                          # whose loop is above the sweep, and does it answer it?
            above = [lp for lp in p.get("loops") or [] if lp.get("kind") in ("rate", "attitude") and lp.get("layer") == "control"]
            best = None
            for lp in above:
                ry = cf.frf(tx[k], yi, np.interp(tx[k], _f(read(lp["measured"])[0]), _f(read(lp["measured"])[1])), sw["f0"], sw["f1"], 8)
                if ry and (best is None or np.median(ry["coh"]) > best[0]):
                    best = (float(np.median(ry["coh"])), lp)
            if best and best[0] >= o["cohMin"]:
                lp = best[1]
                c = np.interp(tx[k], _f(read(lp["setpoint"])[0]), _f(read(lp["setpoint"])[1]))
                n["loop"] = rp.bare(lp["name"])
                n["closedAround"] = cf.closed_by_coherence(tx[k], yx[k], c, sw["f0"], sw["f1"], o["cohMin"])
        n.update(frf=r, rows=cf.grid_rows(r, o["cohMin"]), bw=cf.bandwidth(r, o["cohMin"]), delay=cf.delay(r, o["cohMin"]),
                 res=cf.resonances(r, o["cohMin"], o["resDb"]))
        n["judged"] = [float(np.asarray(r["f"])[cf.judged(r, o["cohMin"])].min()), float(np.asarray(r["f"])[cf.judged(r, o["cohMin"])].max())]
        st = "ok"
        if closed:
            m = cf.margins(r, o["cohMin"])
            n["margins"] = m
            if m and ((m["gm"] is not None and m["gm"] < o["gmMin"]) or (m["pm"] is not None and m["pm"] < o["pmMin"])):
                st = "limit"
                why.append(("sweepMargin", {"gm": m["gm"], "pm": m["pm"], "gmin": o["gmMin"], "pmin": o["pmMin"]}))
        for rs in n["res"]:
            st = worst([st, "doubt"])
            why.append(("sweepRes", {"f": rs["f"], "rise": rs["rise"]}))
        if sw.get("plan") and any(sw["plan"].values()):
            bad = cf.plan_vs_done(sw["plan"], sw["done"])
            if bad:
                st = worst([st, "doubt"])
                why.append(("sweepPlan", {"items": bad, "pf0": sw["plan"].get("f0"), "pf1": sw["plan"].get("f1"), "pd": sw["plan"].get("dur"),
                                          "df0": sw["done"].get("f0"), "df1": sw["done"].get("f1"), "dd": sw["done"].get("dur")}))
        for xa, ya, ra in done_frf:
            if xa == sw["x"] and ya == sw["y"]:
                rep = cf.repeat(ra, r, o["cohMin"])
                if rep:
                    n["repeat"] = rep
                    if rep["gain"] > o["repDb"]:
                        st = worst([st, "doubt"])
                        why.append(("sweepRepeat", {"g": rep["gain"], "ph": rep["phase"], "lim": o["repDb"]}))
                break
        done_frf.append((sw["x"], sw["y"], r))
        bw = (n["bw"] or {}).get("f")
        why.insert(0, ("sweepOk", {"x": nx, "y": ny, "f0": n["judged"][0], "f1": n["judged"][1], "bw": bw, "d": n["delay"],
                                   "path": sw["path"] if not n.get("loop") else ("closedAround" if n.get("closedAround") else "open")}))
        el.update(status=st, why=why, numbers=n)
        out.setdefault(sw["stage"], []).append(el)
    return out


def _runs(on: np.ndarray, t: np.ndarray, least: float) -> List[Tuple[float, float]]:
    """the stretches where `on` holds, at least `least` seconds"""
    d = np.diff(np.concatenate([[0], on.astype(int), [0]]))
    return [(float(t[a]), float(t[b - 1])) for a, b in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)) if t[b - 1] - t[a] >= least]


# ------------------------------------------------------------------------------------------------ the mixer

MIX_AXES = ("roll", "pitch", "yaw", "thrust")


def mixer_fit(inputs: Dict[str, Series], outputs: Dict[str, Series]) -> Dict:
    """The mixing matrix from the data: each output a least-squares sum of the inputs and a constant, on its own samples
    (the inputs taken between theirs), its samples at a stop left out (a saturated output is not the mix). Per output: the
    coefficients, R², the share of time saturated; the mixer's type guessed from the pattern of the coefficients."""
    axes = [a for a in MIX_AXES if a in inputs]
    rows: List[Dict[str, Any]] = []
    for name, (to, yo) in outputs.items():
        to, yo = _f(to), _f(yo)
        X = np.column_stack([np.interp(to, _f(inputs[a][0]), _f(inputs[a][1])) for a in axes] + [np.ones(len(to))])
        sat = saturation(to, yo)
        keep = np.isfinite(yo) & np.all(np.isfinite(X), axis=1)
        for ed in sat.get("edges", {}).values():         # at either stop the output is not the mix
            keep &= np.abs(yo - ed["value"]) > 0.002 * (float(np.nanmax(yo) - np.nanmin(yo)) or 1.0)
        if keep.sum() < len(axes) + 3:
            rows.append({"output": name, "error": "too few samples"})
            continue
        coef, *_ = np.linalg.lstsq(X[keep], yo[keep], rcond=None)
        fit = X[keep] @ coef
        ss = float(np.sum((yo[keep] - np.mean(yo[keep])) ** 2))
        r2 = 1.0 - float(np.sum((yo[keep] - fit) ** 2)) / ss if ss > 0 else 1.0
        rows.append({"output": name, "coef": {a: float(c) for a, c in zip(axes, coef[:-1])}, "offset": float(coef[-1]),
                     "r2": r2, "saturated": sat["share"], "edge": sat.get("edge"), "satValue": sat.get("value")})
    return {"axes": axes, "outputs": rows, "type": mixer_type(rows, axes)}


def mixer_type(rows: Sequence[Dict], axes: Sequence[str]) -> str:
    """quad X, quad +, hexa, octo (motors: every output with thrust), elevon, V-tail, conventional (surfaces: none with
    thrust), or custom - from which axes each output takes (a coefficient under 20 % of the output's largest is none)"""
    pats = []
    for r in rows:
        c = r.get("coef")
        if not c:
            continue
        big = max(abs(v) for v in c.values()) or 1.0
        pats.append({a for a, v in c.items() if abs(v) >= 0.2 * big})
    motors = [s for s in pats if "thrust" in s]
    surfaces = [s for s in pats if "thrust" not in s]
    if len(motors) >= 4 and len(motors) == len(pats):
        if len(motors) == 4:
            both = all({"roll", "pitch"} <= s for s in motors)
            one = all(len(s & {"roll", "pitch"}) == 1 for s in motors)
            return "quad X" if both else "quad +" if one else "custom"
        return {6: "hexa", 8: "octo"}.get(len(motors), "custom")
    if not surfaces:
        return "custom"
    kinds = set()
    for s in surfaces:
        a = s & {"roll", "pitch", "yaw"}
        kinds.add("aileron" if a == {"roll"} else "elevator" if a == {"pitch"} else "rudder" if a == {"yaw"}
                  else "elevon" if a == {"roll", "pitch"} else "ruddervator" if a == {"pitch", "yaw"} else "other")
    if "other" in kinds:
        return "custom"
    if "ruddervator" in kinds:
        return "V-tail"
    if kinds == {"elevon"} or kinds == {"elevon", "rudder"}:
        return "elevon"
    if {"aileron", "elevator"} <= kinds:
        return "conventional"
    return "custom"


def check_mixer(m: Dict, read: Reader, o: Dict, model: Optional[Dict[str, Any]] = None, rates: Optional[Dict[str, str]] = None) -> List[Dict]:
    fit = mixer_fit({a: read(i) for a, i in m["inputs"].items()}, {i: read(i) for i in m["outputs"]})
    out: List[Dict] = []
    for r in fit["outputs"]:
        name = rp.bare(r["output"].split("/", 1)[1])
        if r.get("error"):
            out.append({"element": name, "status": "none", "why": [("unreadable", {"e": r["error"]})], "ids": [r["output"]]})
            continue
        st = "ok"
        why: List[Tuple[str, Dict]] = []
        if r["r2"] < 0.8:
            st = "error"
            why.append(("mixFit", {"r2": r["r2"]}))
        elif r["r2"] < o["r2"]:
            st = "doubt"
            why.append(("mixFit", {"r2": r["r2"]}))
        if r["saturated"] * 100 >= o["satShare"]:
            st = worst([st, "limit"])
            why.append(("saturated", {"share": r["saturated"], "edge": r["edge"], "v": r["satValue"], "t": None}))
        if not why:
            why.append(("mix_ok", {"r2": r["r2"]}))
        out.append({"element": name, "status": st, "why": why, "numbers": r, "ids": [r["output"]]})
    head = {"element": "type", "status": "ok" if fit["type"] != "custom" else "doubt", "why": [("mixType", {"type": fit["type"], "axes": fit["axes"]})],
            "numbers": {"type": fit["type"], "axes": fit["axes"]}, "ids": list(m["inputs"].values())}
    return [head] + out + mixer_round_trip(m, fit, read, o, model, rates or {})


def body_rates(p: Dict, ids: Sequence[str]) -> Dict[str, str]:
    """GN5: the vehicle's body rates for the mixer's signs - the truth's p / q / r, else the rate loops' measured side"""
    ex = sixdof_extra(p["truth"], ids) if p.get("truth") else {}
    out = {a: ex[k] for a, k in (("roll", "p"), ("pitch", "q"), ("yaw", "r")) if k in ex}
    for lp in p.get("loops") or []:
        if lp.get("kind") == "rate":
            leaf = _tail(rp.bare(lp["measured"].split("/", 1)[1])).lower()
            a = {"p": "roll", "q": "pitch", "r": "yaw"}.get(leaf)
            if a and a not in out:
                out[a] = lp["measured"]
    return out


def mixer_round_trip(m: Dict, fit: Dict, read: Reader, o: Dict, model: Optional[Dict[str, Any]], rates: Dict[str, str]) -> List[Dict]:
    """GN5: the fitted matrix taken back through its own pseudo-inverse (can every axis be commanded alone?), through the
    model's mixer when the model file has one (matrix or geometry: which output is which, each axis' sign, the leakage),
    each axis' sign against what the vehicle did (its body rates), and the axis given up while outputs sit at a stop."""
    from svcore import chain_mix as cm
    rows = [r for r in fit["outputs"] if r.get("coef")]
    axes = fit["axes"]
    if len(rows) < len(axes) or not axes:
        return []
    ids_in = list(m["inputs"].values())
    names = [r["output"] for r in rows]
    M = np.array([[r["coef"][a] for a in axes] for r in rows])
    out: List[Dict] = []
    rt = cm.round_trip(M, axes)
    if rt["lost"] or rt["rank"] < len(axes):
        st, why = "error", [("mixLost", {"axes": rt["lost"] or axes, "rank": rt["rank"], "n": len(axes)})]
    elif max(x["leak"] for x in rt["axes"]) * 100 > o["mixLeak"]:
        w = max(rt["axes"], key=lambda x: x["leak"])
        st, why = "doubt", [("mixLeak", {"axis": w["axis"], "into": w["into"], "share": w["leak"], "cond": rt["cond"]})]
    else:
        st, why = "ok", [("mixRoundOk", {"n": len(axes), "cond": rt["cond"]})]
    out.append({"element": "round trip", "kind": "roundtrip", "status": st, "why": why, "numbers": rt, "ids": ids_in + names})
    # against the model's mixer
    ref = cm.model_mixer(model, axes)
    if ref is None or not ref["form"]:
        out.append({"element": "against the model", "kind": "mixmodel", "status": "none", "ids": ids_in,
                    "why": [("mixNoGeometry" if ref is not None or model else "mixNoModel", {})]})
    else:
        fitted = {n: dict(zip(axes, M[i])) for i, n in enumerate(names)}
        mt = cm.match(fitted, ref["rows"], axes)
        refM = np.array([[ref["rows"][mt["pairs"][n]][a] for a in axes] for n in names if n in mt["pairs"]])
        Mm = np.array([M[i] for i, n in enumerate(names) if n in mt["pairs"]])
        back = cm.round_trip(Mm, axes, np.linalg.pinv(cm._cols(refM)))
        why = []
        rev = [x["axis"] for x in mt["signs"] if x["sign"] < 0]
        if rev:
            why.append(("mixSign", {"axes": rev}))
        for sw in mt["swaps"]:
            why.append(("mixSwap", {"out": rp.bare(sw["output"].split("/", 1)[1]), "behaves": sw["behaves"], "named": sw["named"]}))
        leak = max(back["axes"], key=lambda x: x["leak"])
        if leak["leak"] * 100 > o["mixLeak"]:
            why.append(("mixLeak", {"axis": leak["axis"], "into": leak["into"], "share": leak["leak"], "cond": back["cond"]}))
        st = "error" if (rev or mt["swaps"]) else "doubt" if why else "ok"
        if not why:
            why.append(("mixModelOk", {"form": ref["form"], "n": len(mt["pairs"])}))
        out.append({"element": "against the model", "kind": "mixmodel", "status": st, "why": why, "ids": ids_in + names,
                    "numbers": {"form": ref["form"], "pairs": mt["pairs"], "signs": mt["signs"], "swaps": mt["swaps"], "back": back}})
    # each axis' sign against the vehicle's body rates
    if rates:
        t0 = _f(read(ids_in[0])[0])
        u = {a: np.interp(t0, _f(read(i)[0]), _f(read(i)[1])) for a, i in m["inputs"].items() if a in ("roll", "pitch", "yaw")}
        w = {a: np.interp(t0, _f(read(i)[0]), _f(read(i)[1])) for a, i in rates.items() if a in u}
        es = cm.effect_sign(t0, u, w)
        if es:
            seen = [x for x in es if x["r2"] >= 0.2]      # a rate that does not follow its commands cannot judge a sign
            rev = [x["axis"] for x in seen if x["sign"] < 0]
            why = [("mixEffectRev", {"axes": rev})] if rev else [("mixEffectOk", {"axes": [x["axis"] for x in seen]})] if seen else []
            weak = [x["axis"] for x in es if x["r2"] < 0.2]
            if weak:
                why.append(("mixEffectWeak", {"axes": weak, "r2": max(x["r2"] for x in es if x["r2"] < 0.2)}))
            out.append({"element": "signs", "kind": "mixsigns", "status": "doubt" if rev else "ok" if seen else "none",
                        "ids": ids_in + list(rates.values()), "why": why, "numbers": {"axes": es}})
    # the axis given up while outputs sit at a stop
    tt = _f(read(names[0])[0])
    X = np.column_stack([np.interp(tt, _f(read(m["inputs"][a])[0]), _f(read(m["inputs"][a])[1])) for a in axes])
    Y = np.column_stack([np.interp(tt, _f(read(n)[0]), _f(read(n)[1])) for n in names])
    sat = np.zeros(len(tt), bool)
    for j, r in enumerate(rows):
        if r.get("satValue") is not None and r["saturated"] > 0:
            span = float(np.nanmax(Y[:, j]) - np.nanmin(Y[:, j])) or 1.0
            sat |= np.abs(Y[:, j] - r["satValue"]) <= 0.002 * span
    gu = cm.given_up(X, Y, M, np.array([r["offset"] for r in rows]), sat & np.all(np.isfinite(X), axis=1) & np.all(np.isfinite(Y), axis=1), axes)
    if gu:
        dt = float(np.median(np.diff(tt))) if len(tt) > 1 else 0.0
        out.append({"element": "under saturation", "kind": "giveup", "status": "doubt" if gu["axis"] in ("roll", "pitch") and gu["achieved"] < 0.5 else "ok",
                    "ids": ids_in + names, "why": [("mixGiveUp", {"axis": gu["axis"], "share": gu["achieved"], "s": gu["samples"] * dt})], "numbers": gu})
    return out


# ------------------------------------------------------------------------------------------------ all of it

def end_of_recording(track: Dict, read: Reader, o: Dict, model: Dict[str, Any], p: Optional[Dict] = None) -> Optional[Dict]:
    """N16b: the track ends in the air - the fall that follows, ballistically from its last state; None when it ends on
    the ground. Drag: from the model's mass / (CD0 · S) when the parameters file has them; else (IN8, owner: "does it
    try to estimate the drag?") the drag this recording itself shows, when its forces fit one (svcore/identify.py: the
    deceleration per m/s along the body, forward and sideways); else none - and the words say which."""
    from svcore import ballistic as bl
    pk = track["picks"]
    if not all(pk.get(r) for r in ("lat", "lon", "alt")):
        return None
    ids = [pk[r]["id"] for r in ("lat", "lon", "alt")]
    vel = [pk[r]["id"] for r in ("vn", "ve", "vd") if pk.get(r)]
    sig = [read(i) for i in ids + (vel if len(vel) == 3 else [])]
    st0 = bl.state(sig)
    t, alt = sig[2]
    sp = None
    if len(vel) == 3:
        tv = _f(sig[3][0])
        sp = np.sqrt(_f(sig[3][1]) ** 2 + np.interp(tv, _f(sig[4][0]), _f(sig[4][1])) ** 2)
    air = bl.ends_in_air(t, alt, sp, o["endHeight"])
    if air is None:
        return None
    m, cd0, S = _get(model, "mass"), _get(model, "aero.CD0", "CD0"), _get(model, "aero.S", "S")
    bc = float(m) / (float(cd0) * float(S)) if all(isinstance(x, (int, float)) and x > 0 for x in (m, cd0, S)) else 0.0  # type: ignore[arg-type]
    lin = 0.0
    if not bc and p is not None:
        try:
            from svcore import identify as idn
            found = [x["value"] for x in idn.fit(p, read)["rows"] if x["key"].startswith("drag.") and x["found"] and x["value"] > 0]
            lin = float(np.mean(found)) if found else 0.0
        except Exception:
            lin = 0.0                                    # the fit is a help: the fall is still predicted without it
    floor = bl.floor_of(sig)                             # the terrain where there is any, else the height it started from (IMP-1)
    r = bl.fly(st0, floor, bc, lin=lin)
    imp = r["impact"]
    # how it ended, not a fault of the model or the navigation (GEN 8: a run that was stopped in the air is sound all the same)
    return {"element": "end of the recording", "kind": "end", "status": "none", "ids": ids + (vel if len(vel) == 3 else []),
            "numbers": {**imp, "from": st0["t"], "height": air["height"], "ground": imp["alt"], "groundBy": floor.by, "bc": bc, "lin": lin, "speed0": float(math.hypot(st0["vn"], st0["ve"]))},
            "why": [("cut", {"t": st0["t"], "h": air["height"], "fall": imp["fall"], "d": imp["distance"], "v": imp["speed"],
                             "drag": "bc" if bc else "lin" if lin else "none", "bc": bc, "lin": lin})]}


RECORD = {   # what to record for a stage that is not there (the guide's names)
    "sixdof": "6dof.lat / lon / alt, 6dof.att.roll / pitch / yaw, 6dof.vel.n / e / d (+ alpha, beta, nz, p / q / r, mass) - the truth: a flight log has none; record a simulation (e.g. ArduPilot SITL logs it as SIM / SIM2)",
    "model": "a parameters file beside the recording: <name>.model.json (aero.*, inertia.*, mass, cg.*, thrust.*)",
    "sensors": "gps.lat / lon / alt, baro.alt, mag.heading, airspeed.ias, imu.acc_x..z, imu.gyro_x..z",
    "navigation": "ins.lat / lon / alt, ins.att.*, ins.vel.* (and the truth: 6dof.*)",
    "guidance": "gdn.acc_y_cmd / gdn.acc_y, gdn.alt_cmd / gdn.alt, gdn.speed_cmd / gdn.speed, gdn.spd_weight; wp.lat / lon, target.lat / lon",
    "control": "ctrl.roll_cmd / ctrl.roll, ctrl.p_cmd / ctrl.p …",
    "actuators": "act.<surface>_cmd / act.<surface>",
    "mixer": "mix.roll / pitch / yaw / thrust and the outputs act.*",
    "mission": "a site file beside the recording: <name>.site.json or site.json (structures, points to inspect, sensor, limits); "
               "the camera: gimbal.pitch / gimbal.yaw, cam.shutter",
}


# ------------------------------------------------------------------------------------------------ the mission (IN1)

CAMERA_GROUPS = ("gimbal", "cam", "camera", "mount", "payload", "sensor_head")
SHUTTER_LEAVES = ("shutter", "trigger", "photo", "capture", "exposure")


def camera_signals(ids: Sequence[str]) -> Dict[str, str]:
    """the camera's recorded signals by their names: the gimbal's pitch and yaw (not their commands), the shutter"""
    out: Dict[str, str] = {}
    for i in ids:
        g, leaf = split(i.split("/", 1)[1])
        if not _word_in(CAMERA_GROUPS, g) or leaf.endswith(("_cmd", "_sp", "_ref", "_des")):
            continue
        if leaf in ("pitch", "tilt", "elevation") and "pitch" not in out:
            out["pitch"] = i
        elif leaf in ("yaw", "pan", "azimuth") and "yaw" not in out:
            out["yaw"] = i
        elif leaf in SHUTTER_LEAVES and "shutter" not in out:
            out["shutter"] = i
    return out


def _on(t: np.ndarray, s: Series, angle: bool = False) -> np.ndarray:
    ts, ys = _f(s[0]), _f(s[1])
    ok = np.isfinite(ys)
    if ok.sum() < 2:
        return np.full(len(t), np.nan)
    ts, ys = ts[ok], ys[ok]
    if angle:                                            # across 359° -> 0°: unwrapped, then back
        return np.degrees(np.interp(t, ts, np.unwrap(np.radians(ys)))) % 360.0
    return np.interp(t, ts, ys)


def _fired(t: np.ndarray, s: Series) -> np.ndarray:
    """a photograph at each of the track's samples: the shutter's pulses moved to the first sample at or after each"""
    ts, ys = _f(s[0]), np.nan_to_num(_f(s[1]))
    out = np.zeros(len(t))
    k = np.searchsorted(t, ts[ys > 0], side="left")
    out[k[k < len(t)]] = 1.0
    return out


def mission_of(obj: Dict, read: Reader, site: Dict, cam: Dict[str, str]) -> Dict:
    """one object's path against the site (svcore/site.inspect): its position, its heading, the camera's own signals"""
    return mission_from({r: read(i) for r, i in mission_sources(obj, cam)}, site)


def mission_sources(obj: Dict, cam: Dict[str, str]) -> List[Tuple[str, str]]:
    """(role, id) of what a path against the site is worked out from - the track, its heading, the camera's signals"""
    pk = obj["picks"]
    out = [(r, pk[r]["id"]) for r in ("lat", "lon", "alt", "yaw") if pk.get(r)]
    return out + [("cam." + k, v) for k, v in cam.items() if k in ("yaw", "pitch", "shutter")]


def mission_from(sig: Dict[str, Series], site: Dict) -> Dict:
    """the same, from the signals by role (op "mission" reads them as a derived signal's sources)"""
    t, lat = sig["lat"]
    t = _f(t)
    lon = _on(t, sig["lon"])
    alt = _on(t, sig["alt"]) if "alt" in sig else np.zeros(len(t))
    yaw = _on(t, sig["yaw"], angle=True) if "yaw" in sig else None
    if yaw is not None and not np.isfinite(yaw).any():
        yaw = None
    elif yaw is not None and float(np.nanmax(np.abs(_f(sig["yaw"][1])))) <= 6.4:      # radians
        yaw = np.degrees(yaw)
    return st_.inspect(site, t, _f(lat), lon, alt, yaw=yaw,
                       cam_yaw=_on(t, sig["cam.yaw"]) if "cam.yaw" in sig else None,
                       cam_pitch=_on(t, sig["cam.pitch"]) if "cam.pitch" in sig else None,
                       shutter=_fired(t, sig["cam.shutter"]) if "cam.shutter" in sig else None)


def check_mission(p: Dict, read: Reader, site: Dict, ids: Sequence[str]) -> Tuple[List[Dict], Dict[str, Any]]:
    """The mission's elements - coverage, clearance, belief - and the series a report draws (coverage and clearance
    over time). Judged on the truth when the recording has one; else on the navigation (said so)."""
    # INS-L2: a track in local metres is put on the Earth by its own origin, else by the site's - one conversion, the app's
    from svcore.objects import as_lla
    truth = p.get("truth")
    all_ = [o for o in [truth] + list(p["navigation"]) + list(p["receivers"]) if o]
    found = [(o, got) for o, got in ((o, as_lla(o, read, site.get("origin"))) for o in all_) if got]
    if not found:
        local = next((o["name"] for o in all_ if o.get("pos") in ("ned", "enu")), None) or next(iter(p.get("unplaced") or []), None)
        return [{"element": "coverage", "kind": "coverage", "status": "none", "why": [("noOrigin", {"track": local}) if local else ("noTrack", {})], "ids": []}], {}
    of = {id(o): got for o, got in found}
    ref0 = found[0][0]
    ref, read_ref = of[id(ref0)]
    cam = camera_signals(ids)
    L = {k: (int(v) if float(v).is_integer() else v) for k, v in site["limits"].items()}     # 90, not 90.0, in the words
    r = mission_of(ref, read_ref, site, cam)
    by_truth = bool(truth) and ref0 is truth
    nav0 = next((o for o in p["navigation"] if id(o) in of and o is not ref0), None)
    nav, read_nav = of[id(nav0)] if nav0 is not None else (None, read)
    b = mission_of(nav, read_nav, site, cam) if nav is not None else None
    real_ids = lambda o: list(o.get("local") or [o["picks"][k]["id"] for k in ("lat", "lon", "alt") if o["picks"].get(k)])   # noqa: E731 - signals of the recording
    els: List[Dict] = []
    track_ids = real_ids(ref)
    if r["of"]:
        missed = [q["name"] for q in r["points"] if not q["seen"]]
        ok = r["coverage"] >= L["coverage"]
        why: List[Tuple[str, Dict]] = [("covOk" if ok else "covLow", {"n": r["seen"], "of": r["of"], "pct": r["coverage"], "lim": L["coverage"]})]
        if missed:
            why.append(("covMissed", {"names": missed[:8], "more": max(0, len(missed) - 8)}))
        # INS-L: with no heading, where the camera looked is not known. Taken to look at each point in turn, it is the MOST
        # it can have seen: a point missed even so was missed, "enough" is not proved
        assumed = bool(r["omni"]) and site["sensor"]["fov"] < 360
        if assumed:
            why = [("covAssumed" if ok else "covAssumedLow", {"n": r["seen"], "of": r["of"], "pct": r["coverage"], "lim": L["coverage"]})] + why[1:]
        elif r["omni"]:
            why.append(("covOmni", {}))
        if not by_truth:
            why.append(("byNav", {"track": ref["name"]}))
        believed = {q["name"]: q["seen"] for q in b["points"]} if b else {}
        els.append({"element": "coverage", "kind": "coverage", "status": ("doubt" if assumed else "ok") if ok else "error", "why": why, "ids": track_ids,
                    "numbers": {"assumed": assumed, "seen": r["seen"], "of": r["of"], "coverage": r["coverage"], "limit": L["coverage"], "photos": r["photos"],
                                "track": ref["name"], "byTruth": by_truth,
                                "points": [{**q, "believed": believed.get(q["name"])} for q in r["points"]]}})
    if r["clearance"]:
        c = r["clearance"]
        near = st_.below(r["tClear"], r["mClear"], 0.0)
        keep = int(c["lim"]) if float(c["lim"]).is_integer() else c["lim"]
        st = "error" if c["d"] < L["collision"] else "limit" if near["n"] else "ok"
        code = {"error": "clrHit", "limit": "clrNear", "ok": "clrOk"}[st]
        why = [(code, {"d": c["d"], "t": c["t"], "body": c["body"], "lim": L["collision"] if st == "error" else keep,
                       "dur": near["dur"], "n": near["n"]})]
        if b and b["clearance"] and abs(b["clearance"]["d"] - c["d"]) > 0.5:
            why.append(("clrBelief", {"d": b["clearance"]["d"], "nav": nav["name"] if nav else ""}))
        els.append({"element": "clearance", "kind": "clearance", "status": st, "why": why, "ids": track_ids,
                    "numbers": {"d": c["d"], "t": c["t"], "body": c["body"], "limit": keep, "collision": L["collision"],
                                "near": near, "bodies": r["bodies"], "believed": b["clearance"]["d"] if b and b["clearance"] else None}})
    # (with the camera only assumed there is nothing seen to compare what it believes with)
    if b and by_truth and r["of"] and not (r["omni"] and site["sensor"]["fov"] < 360):
        real = {q["name"]: q["seen"] for q in r["points"]}
        wrong = [q["name"] for q in b["points"] if q["seen"] and not real.get(q["name"])]
        extra = [q["name"] for q in r["points"] if q["seen"] and not believed.get(q["name"])]
        why = [("belWrong", {"n": len(wrong), "names": wrong[:8], "more": max(0, len(wrong) - 8), "pct": b["coverage"], "real": r["coverage"]})] if wrong \
            else [("belOk", {"pct": b["coverage"], "real": r["coverage"]})]
        if extra:
            why.append(("belExtra", {"n": len(extra)}))
        els.append({"element": nav["name"] if nav else "navigation", "kind": "belief", "status": "error" if wrong else "ok", "why": why,
                    "ids": real_ids(nav) if nav else [],
                    "numbers": {"believed": b["coverage"], "real": r["coverage"], "wrong": wrong, "extra": extra}})
    # IN6: what the mission's signals are made from (op "mission": coverage and clearance over time in the app)
    src = mission_sources(ref, cam)
    for e in els:
        if e["kind"] in ("coverage", "clearance") and not ref.get("local"):
            e["sources"] = {"ids": [i for _, i in src], "roles": [r for r, _ in src]}
    series = {k: r[k] for k in ("tCoverage", "yCoverage", "tClear", "yClear") if k in r}
    if b:
        series.update({k + "Nav": b[k] for k in ("tCoverage", "yCoverage", "tClear", "yClear") if k in b})
    for o, rd, key in ((ref, read_ref, "track"), (nav, read_nav, "trackNav")):      # a local track's place, for the report's map
        if o and o.get("local"):
            series[key] = [rd(o["picks"][k]["id"]) for k in ("lat", "lon", "alt")]
    return els, series



def held_course(loops: Sequence[Dict], nav_obj: Dict, wps: Sequence[Dict], read: Reader) -> Optional[Dict[str, Any]]:
    """The course that was commanded, held at one value while the way to the waypoint went on turning (stopped.held)."""
    from svcore.stopped import held
    tp = nav_obj.get("picks") or {}
    if nav_obj.get("pos") != "lla" or not wps:
        return None
    (tt, la), (to, lo) = (tuple(_f(v) for v in read(tp[k]["id"])) for k in ("lat", "lon"))
    lo = np.interp(tt, to, lo) if len(to) != len(tt) else lo
    aim = np.full(len(tt), np.nan)
    for w in wps:
        k = (tt >= w["t0"]) & (tt <= w["t1"])
        n, e = (-np.asarray(v, dtype=np.float64) for v in _local(w["lat"], w["lon"], la[k], lo[k]))
        aim[k] = np.where(np.hypot(n, e) > 5.0, np.degrees(np.arctan2(e, n)), np.nan)      # (over the point itself it has no bearing)
    ok = np.isfinite(aim)
    if ok.sum() < 200:
        return None
    aim[ok] = np.degrees(np.unwrap(np.radians(aim[ok])))
    for lp in loops:
        if lp.get("kind") not in ("course", "heading") or lp.get("layer") != "guidance":
            continue
        t, c = (_f(v) for v in read(lp["setpoint"]))
        got = held(t, c, np.interp(t, tt[ok], aim[ok])) if len(t) else None
        if got:
            return {**got, "id": lp["setpoint"]}
    return None


def path_element(path: Dict, o: Dict, ids: Sequence[str], source: str) -> Dict:
    """GN1: the path's element of the guidance stage - its status the worst of its waypoints and the mission's sanity,
    a reason per finding (each waypoint missed or skipped, out of order, off its altitude, off its line, a circle off its
    own circle or its point), the numbers per waypoint for the report's table"""
    legs = path["legs"]
    why: List[Tuple[str, Dict]] = []
    for lg in legs:
        k = lg["k"]
        if lg.get("unfinished"):
            why.append(("wpAhead", {"k": k, "d": lg["pass"]}))
        elif not lg["reached"]:
            code = "wpSkipped" if path["shape"] == "list" else "wpMissed"
            why.append((code, {"k": k, "d": lg["pass"], "t": lg["tPass"], "lim": o["wpRadius"]}))
        if lg.get("early") is not None:
            why.append(("wpOrder", {"k": k, "t": lg["early"]}))
        if (lg.get("xtrack") or 0) > o["xtrack"] and not lg.get("orbit"):
            why.append(("xtrack", {"k": k, "d": lg["xtrack"], "t": lg["tXtrack"], "lim": o["xtrack"]}))
        if lg.get("altErr") is not None and abs(lg["altErr"]) > o["wpAltErr"]:
            why.append(("wpAlt", {"k": k, "d": lg["altErr"], "t": lg["tPass"], "lim": o["wpAltErr"]}))
        orb = lg.get("orbit")
        if orb:
            if orb["rms"] > o["orbitErr"] or abs(orb.get("radiusErr") or 0.0) > o["orbitErr"]:
                why.append(("orbitOff", {"k": k, "rms": orb["rms"], "r": orb["radius"], "dr": orb.get("radiusErr"), "lim": o["orbitErr"]}))
            if (orb.get("off") or 0.0) > o["wpRadius"]:
                why.append(("orbitCentre", {"k": k, "d": orb["off"], "lim": o["wpRadius"]}))
    status = worst([lg["status"] for lg in legs]) if legs else "none"
    for f in path.get("sanity") or []:
        why.append((f["code"], {k_: v for k_, v in f.items() if k_ != "code"}))
        status = worst([status, "doubt"])
    if not why:
        why.append(("wpOk", {"n": len(legs), "max": max((lg["pass"] for lg in legs if lg["pass"] is not None), default=0.0)}))
    orbits = [lg for lg in legs if lg.get("orbit")]
    if orbits and not any(w[0] in ("orbitOff", "orbitCentre") for w in why):
        why.append(("orbitOk", {"n": len(orbits), "rms": max(lg["orbit"]["rms"] for lg in orbits)}))
    if path.get("other"):
        why.append(("wpOther", {"n": len(path["other"])}))
    if path.get("edits"):
        why.append(("wpEdits", {"n": len(path["edits"]), "t": path["edits"][0]["t"]}))
    return {"element": "waypoints", "kind": "path", "status": status, "why": why, "ids": list(ids),
            "numbers": {"legs": legs, "shape": path["shape"], "frame": path.get("frame"), "sanity": path.get("sanity") or [],
                        "other": path.get("other") or [], "edits": path.get("edits") or [], "source": source, "track": path.get("track")}}


STAYS = 0.1                                              # of the recording


def command_limit(e: Dict, read: Reader, o: Dict) -> Optional[Tuple[str, Dict]]:
    """GN3: a command that sits at its own largest or smallest value `satShare` % of the time or more"""
    from svcore import chain_guid as cg
    t, y = read(e["ids"][0])
    lim = cg.at_limit(_f(t), _f(y))
    # with no limit of the person's own: a while at its end while it turns is what the end is for (a bank held in a turn);
    # one that stays there is a command that cannot ask for what it needs
    if lim["share"] * 100 >= o["satShare"] and (own_limit(o, "satShare") is not None or lim["longest"] >= STAYS):
        e.setdefault("numbers", {})["cmdLimit"] = lim
        return ("cmdLimit", {"share": lim["share"], "edge": lim["edge"], "v": lim["value"], "t": lim["t0"]})
    return None


ACC_AXES = {"x": ("x", "lon", "long", "fwd", "ax", "nx"), "y": ("y", "lat", "side", "ay", "ny"), "z": ("z", "n", "vert", "normal", "az", "nz", "up")}
CMD_WORDS = ("cmd", "sp", "des", "dem", "ref", "setpoint", "target", "tgt", "command")


def _acc_axis(name: str) -> Optional[str]:
    """the body axis an acceleration command acts on, from its leaf's words (acc_y_cmd, lat_acc, nz_dem...)"""
    toks = [x for x in re.split(r"[_.\s]+", _tail(rp.bare(name)).lower()) if x]
    for ax, ws in ACC_AXES.items():
        if any(tk in ws for tk in toks):
            return ax
    return None


def moving_target(p: Dict, name: str, track: Sequence[Series], read: Reader) -> Optional[Dict[str, Any]]:
    """GN3: a target recorded as it moves (20 positions or more): range, closing speed, line-of-sight rate and the miss
    against the vehicle's track, on the track's clock"""
    from svcore import chain_guid as cg
    t_ = next((x for x in p["targets"] if x["name"] == name), None)
    if t_ is None or not (t_["picks"].get("lat") and t_["picks"].get("lon")):
        return None
    la, lo = read(t_["picks"]["lat"]["id"]), read(t_["picks"]["lon"]["id"])
    if len(held_points(la, lo)) < 20:
        return None
    tt = _f(track[0][0])
    lat0, lon0 = float(np.nanmedian(_f(track[0][1]))), float(np.nanmedian(_f(track[1][1])))
    n, e = _local(lat0, lon0, track[0][1], np.interp(tt, _f(track[1][0]), _f(track[1][1])))
    d = -np.interp(tt, _f(track[2][0]), _f(track[2][1])) if len(track) > 2 else np.zeros(len(tt))
    tn, te = _local(lat0, lon0, np.interp(tt, _f(la[0]), _f(la[1])), np.interp(tt, _f(lo[0]), _f(lo[1])))
    al = t_["picks"].get("alt")
    td = -np.interp(tt, *(lambda s_: (_f(s_[0]), _f(s_[1])))(read(al["id"]))) if al else d
    m = (tt >= max(float(_f(la[0])[0]), float(tt[0]))) & (tt <= min(float(_f(la[0])[-1]), float(tt[-1])))
    if m.sum() < 5:
        return None
    return cg.target_geometry(tt[m], n[m], e[m], d[m], tn[m], te[m], td[m])


def guidance_modes(p: Dict, els: List[Dict], read: Reader, modes, o: Dict, ids: Sequence[str],
                   window: Optional[Tuple[float, float]]) -> List[Dict]:
    """GN3: the command chain in every mode segment (which command kinds are in control: recorded, and not found off
    their response for the mode - rp.poor_tracking's per-mode judgement), what changed at each mode change (entered,
    left, each command's jump, how long its loop took to settle, whether it started inside its band), chattering; then
    each acceleration command against the acceleration achieved (the truth's specific force on its axis, else the
    IMU's), per segment"""
    from svcore import chain_guid as cg
    from svcore import chain_nav as cn
    loops = [e for e in els if len(e.get("ids") or []) == 2 and e.get("layer") in ("guidance", "control", "actuators") and e["status"] != "none"]
    out: List[Dict] = []
    if not loops:
        return out
    spans_ = [read(e["ids"][0]) for e in loops]
    t0 = window[0] if window else min(float(_f(x[0])[0]) for x in spans_ if len(x[0]))
    t1 = window[1] if window else max(float(_f(x[0])[-1]) for x in spans_ if len(x[0]))
    segs = cg.segments(modes, t0, t1)
    rows: List[Dict[str, Any]] = []
    for sg in segs:
        st: Dict[str, str] = {}
        kinds: List[str] = []
        for e, sp in zip(loops, spans_):
            if not cg.recorded(sp, sg["t0"], sg["t1"]):
                st[e["element"]] = "absent"
                continue
            off = any(m.get("mode") == sg["mode"] and m.get("inactive") for m in e.get("modes") or [])
            st[e["element"]] = "inactive" if off else "active"
            if not off:
                kinds.append(e.get("kind") or "other")
        rows.append({**sg, "loops": st, "chain": cg.chain_text(kinds)})
    changes: List[Dict[str, Any]] = []
    unsettled: List[Dict[str, Any]] = []
    for k in range(1, len(rows)):
        a_, b_ = rows[k - 1], rows[k]
        tq = b_["t0"]
        ch_: Dict[str, Any] = {"t": tq, "from": a_["mode"], "to": b_["mode"],
                               "entered": [x for x in b_["chain"] if x not in a_["chain"]], "left": [x for x in a_["chain"] if x not in b_["chain"]],
                               "loops": []}
        for e, sp in zip(loops, spans_):
            if b_["loops"].get(e["element"]) != "active":
                continue
            ms = read(e["ids"][1])
            before, after = cg.at(sp, tq, -1), cg.at(sp, tq, 1)
            band = float(e.get("threshold") or 0.0)
            rsp = cg.at(ms, tq, 1)
            jump = (after - before) if before is not None and after is not None else None
            if jump is not None and any(w in e["element"].lower() for w in WRAPS):
                jump = float(_wrap(np.array([jump]), 360.0)[0])     # a heading's jump the short way round
            row = {"loop": e["element"], "jump": jump,
                   "inside": bool(rsp is not None and after is not None and band and abs(rsp - after) <= band)}
            if band:
                row["settle"] = cg.settle(sp, ms, tq, band, b_["t1"])
                if row["settle"] is None and b_["t1"] - tq >= 2.0 and e.get("layer") != "actuators":
                    unsettled.append({"loop": e["element"], "t": tq, "mode": b_["mode"]})
            ch_["loops"].append(row)
        changes.append(ch_)
    chat = cg.chatter([c_["t"] for c_ in changes])
    if modes is not None and len(rows) > 1:
        why: List[Tuple[str, Dict]] = []
        status = "ok"
        if chat:
            status = "doubt"
            why.append(("modeChatter", {"n": len(chat), "t0": chat[0]["t0"], "t1": chat[0]["t1"], "k": chat[0]["n"]}))
        if unsettled:
            status = worst([status, "limit"])
            why.append(("modeNoSettle", {"n": len(unsettled), "loop": unsettled[0]["loop"], "t": unsettled[0]["t"], "mode": unsettled[0]["mode"]}))
        why.append(("modeChains", {"n": len(rows), "k": len(changes), "c": len({tuple(r["chain"]) for r in rows})}))
        out.append({"element": "modes", "kind": "modes", "status": status, "why": why, "ids": [],
                    "numbers": {"segments": rows, "changes": changes, "chatter": chat}})
    # the acceleration loop in every segment, against the acceleration achieved
    truth = p.get("truth")
    imu = _imu(p)
    ach: Dict[str, Series] = {}
    src = None
    if truth:
        pos = _position(truth, read)
        vel, _ = _velocity(truth, read, pos)
        att = _attitude_deg(truth, read)
        if vel is not None and att is not None:
            t = _f(vel[0][0])
            v = [np.interp(t, _f(x), _f(y)) for x, y in vel]
            an = [np.radians(np.interp(t, _f(x), _f(y))) for x, y in att]
            sf = cn.specific_force(t, *v, *an)
            ach = {ax: (t, sf[:, k]) for k, ax in enumerate("xyz")}
            # the same acceleration along the path: along it, to its right (horizontal), up - a command may be either
            an_, ae_, ad_ = (np.gradient(x, t) for x in v)
            vh = np.maximum(np.hypot(v[0], v[1]), 0.5)
            ach.update({"path x": (t, (v[0] * an_ + v[1] * ae_) / vh), "path y": (t, (v[0] * ae_ - v[1] * an_) / vh), "path z": (t, -ad_)})
            src = "truth"
    if not ach and imu:
        k_ = 1.0 if imu["accUnit"] != "g" else cn.G
        ach = {ax: (lambda s: (_f(s[0]), _f(s[1]) * k_))(read(i)) for ax, i in zip("xyz", imu["acc"])}
        src = "imu"
    cmds: List[Tuple[str, str]] = [(e["element"], e["ids"][0]) for e in loops if e.get("kind") == "accel"]
    have = {x[1] for x in cmds}
    for i in ids:                                        # an acceleration command with no response recorded
        nm = i.split("/", 1)[1] if "/" in i else i
        g_, leaf = split(nm)
        lf = leaf.lower()
        if i not in have and kind_of(lf, g_) == "accel" and layer_of(g_, "accel") == "guidance" and any(w in lf.split("_") for w in CMD_WORDS):
            cmds.append((rp.bare(nm), i))
    for name, cid in cmds:
        ax = _acc_axis(cid.split("/", 1)[1] if "/" in cid else cid)
        if not ax or ax not in ach:
            out.append({"element": name + " (achieved)", "kind": "accel", "status": "none", "ids": [cid],
                        "why": [("accNoAchieved", {"axis": ax or "?"})], "numbers": {}})
            continue
        cmd = read(cid)
        # which acceleration the command means - the body's axis or the path's, and its sign (an upward command
        # against a body z that points down): the one it fits best over the whole recording
        best_ = None
        for frame in (ax, "path " + ax):
            if frame not in ach:
                continue
            for sgn in (1.0, -1.0):
                cand = (ach[frame][0], sgn * _f(ach[frame][1]))
                w_ = cg.accel_achieved(cmd, cand, t0, t1)
                if w_ and (best_ is None or w_["rms"] < best_[0]):
                    best_ = (w_["rms"], cand, frame, sgn)
        if best_ is None:
            continue
        a_s, axis_used = best_[1], best_[2]
        per = []
        for sg in segs:
            r_ = cg.accel_achieved(cmd, a_s, sg["t0"], sg["t1"])
            if r_ and r_["span"] > 0:
                per.append({"mode": sg["mode"], "t0": sg["t0"], "t1": sg["t1"], **r_})
        # against how much the command moves in the whole recording: in a mode where it hardly moves its noise is no error
        whole = max((x["span"] for x in per), default=0.0) if own_limit(o, "accErr") is None else 0.0
        bad = [x for x in per if x["rms"] > o["accErr"] / 100 * max(x["span"], whole, 1e-9) and x["span"] > 0.1]
        why = [("accBad", {"n": len(bad), "mode": bad[0]["mode"] or "—", "rms": bad[0]["rms"], "lim": o["accErr"], "src": src})] if bad else \
              [("accOk", {"n": len(per), "rms": max((x["rms"] for x in per), default=None), "src": src})]
        # the achieved one is worked out here from the motion; beside the command goes the accelerometer that measured it
        beside = imu["acc"]["xyz".index(axis_used)] if imu and axis_used in "xyz" and best_[3] > 0 else None
        out.append({"element": name + " (achieved)", "kind": "accel", "status": "limit" if bad else "ok", "ids": [cid] + ([beside] if beside else []),
                    "why": why, "numbers": {"axis": axis_used, "source": src, "segments": per}})
    return out


def pid_groups(ids: Sequence[str]) -> Dict[str, Dict[str, str]]:
    """GN4: a controller's own terms - a group whose name says PID (PIDR, pid_roll, att_pid...) with P / I / D / FF leaves
    (chain_names.json pid_terms): {group: {p, i, d, ff: id}}"""
    W_ = WORDS["pid_terms"]
    out: Dict[str, Dict[str, str]] = {}
    for i in ids:
        nm = rp.bare(i.split("/", 1)[1]) if "/" in i else i
        if "." not in nm:
            continue
        g_, leaf = nm.rsplit(".", 1)
        if not any(w in g_.split(".")[-1].lower() for w in W_["groups"]):
            continue
        for term in ("p", "i", "d", "ff"):
            if leaf.lower() in W_[term]:
                out.setdefault(g_, {}).setdefault(term, i)
    return {k: v for k, v in out.items() if "p" in v and len(v) >= 2}


def control_modes(p: Dict, modes_el: Optional[Dict], ctrl: List[Dict], act: List[Dict], read: Reader, o: Dict,
                  ids: Sequence[str]) -> List[Dict]:
    """GN4: the control mode of every segment (GN3's segment × loop table: what is in control and what it drives - an
    attitude loop through rates to the surfaces, the throttle held by altitude / speed / both, direct), each PID's
    terms (their shares, the integrator winding up, reset or not at each mode change) and the throttle against the pitch"""
    from svcore import chain_ctrl as cc
    from svcore import chain_guid as cg
    out: List[Dict] = []
    changes = [ch_["t"] for ch_ in (modes_el or {}).get("numbers", {}).get("changes", [])]
    if modes_el and modes_el.get("numbers", {}).get("segments"):
        acts = [read(e["ids"][1]) for e in act if len(e.get("ids") or []) == 2] + [read(i) for i in p.get("outputs") or []]
        rows = []
        for sg in modes_el["numbers"]["segments"]:
            moving = any(cg.recorded(s_, sg["t0"], sg["t1"]) and float(np.nanstd(_f(s_[1])[(_f(s_[0]) >= sg["t0"]) & (_f(s_[0]) <= sg["t1"])])) > 0
                         for s_ in acts)
            rows.append({"mode": sg["mode"], "t0": sg["t0"], "t1": sg["t1"], "control": cc.control_mode(sg["chain"], moving)})
        kinds_ = len({r_["control"] for r_ in rows})
        out.append({"element": "control modes", "kind": "ctrlmodes", "status": "ok", "ids": [],
                    "why": [("ctrlModes", {"n": kinds_, "modes": list(dict.fromkeys(r_["control"] for r_ in rows))})],
                    "numbers": {"segments": rows}})
    for grp, terms in pid_groups(ids).items():
        ss = {k: read(i) for k, i in terms.items()}
        t = _f(ss["p"][0])
        arr = {k: np.interp(t, _f(v[0]), _f(v[1])) for k, v in ss.items()}
        r_ = cc.pid_terms(t, arr)
        why: List[Tuple[str, Dict]] = []
        st = "ok"
        if r_.get("windup"):
            st = "limit"
            w0 = r_["windup"][0]
            why.append(("pidWindup", {"n": len(r_["windup"]), "t0": w0["t0"], "t1": w0["t1"]}))
        if "i" in arr and changes:
            rs = cc.integrator_resets(t, arr["i"], changes)
            r_["resets"] = rs
            k_ = sum(1 for x in rs if x["reset"])
            if k_:
                why.append(("pidReset", {"n": k_, "of": len(rs)}))
        why.append(("pidShare", {"terms": r_.get("share", {})}))
        out.append({"element": grp, "kind": "pid", "status": st, "why": why, "ids": list(terms.values()), "numbers": r_})
    # the throttle against the pitch: two channels an energy controller keeps apart
    thr = next((e["ids"][0] for e in ctrl if e.get("kind") == "throttle" and len(e.get("ids") or []) == 2), None)
    if thr is None:
        thr = next((i for i in (p.get("outputs") or []) + list(((p.get("mixer") or {}).get("inputs") or {}).values())
                    if kind_of(split(i.split("/", 1)[1])[1]) == "throttle"), None)
    pit = next((e["ids"][0] for e in ctrl if e.get("kind") == "attitude" and any(w in e["element"].lower() for w in ("pitch", "theta"))), None)
    if thr and pit:
        cp_ = cc.coupling(read(pit), read(thr))
        if cp_:
            out.append({"element": "throttle ↔ pitch", "kind": "coupling", "status": "ok", "ids": [pit, thr],
                        "why": [("coupling", {"r": cp_["r"], "lag": cp_["lag"]})], "numbers": cp_})
    return out


def check(p: Dict, read: Reader, is_state: Callable[[str], bool], modes=None, opts: Optional[Dict] = None,
          model: Optional[Dict[str, Any]] = None, ids: Sequence[str] = (), site: Optional[Dict[str, Any]] = None,
          window: Optional[Tuple[float, float]] = None) -> Dict:
    """Every stage of the plan checked: {stage: {status, elements: [...]}} and the final table rows (stage, element,
    status, why codes). model: the parameters (a file's, else the signals'); ids: every signal id (6DOF extras);
    site: the site file's content (svcore/site.clean) - the mission is judged against it. window (TM2, spec ★ A6):
    (from, to) the vehicle was working (airborne / armed) - its loops are judged only there."""
    o = options(opts)

    def lread(sid: str):
        t, y = read(sid)
        if window is None:
            return t, y
        k = (t >= window[0]) & (t <= window[1])
        return (t[k], y[k]) if k.sum() >= 3 else (t, y)
    stages: Dict[str, Dict] = {}
    nav_series: Dict[str, Dict] = {}                     # INS1: the IMU-alone drift of each solution, for the plots

    def put(stage: str, els: List[Dict]):
        ends = [e for e in stages.get(stage, {}).get("elements", []) if e.get("kind") == "end"]          # the end of the recording stays last, once
        els = [e for e in els if e.get("kind") != "end"] + ends
        stages[stage] = {"status": worst([e["status"] for e in els]) if els else "none", "elements": els}
    # the speed weight first: in its "speed" modes the altitude loops are not holding the height
    sw = None
    if p.get("speedWeight"):
        try:
            sw = speed_weight(read, p["speedWeight"], modes)
        except Exception:
            sw = None
    excused = sw["speedModes"] if sw else []

    # GN7: the frequency sweeps first - a loop swept past its bandwidth is not "off its command": its tracking is judged
    # outside the sweep, the sweep by its response
    try:
        swept = sweeps(p, read, ids, o)
    except Exception as ex:
        swept = {"control": [{"element": "sweep", "kind": "sweep", "status": "none", "why": [("unreadable", {"e": str(ex)})], "ids": []}]}
    cut: Dict[str, List[Tuple[float, float]]] = {}
    for els_ in swept.values():
        for sw_ in els_:
            if sw_.get("ids") and (sw_.get("numbers") or {}).get("t0") is not None:
                cut.setdefault(sw_["ids"][0], []).append((sw_["numbers"]["t0"] - 1.0, sw_["numbers"]["t1"] + 2.0))

    def loops(layer: str) -> List[Dict]:
        out = []
        for lp in p["loops"]:
            if lp["layer"] != layer:
                continue
            rd = lread
            if lp["setpoint"] in cut:
                def rd(sid: str, w=cut[lp["setpoint"]]):
                    t, y = lread(sid)
                    keep = np.ones(len(t), bool)
                    for a, b in w:
                        keep &= ~((t >= a) & (t <= b))
                    return (t[keep], y[keep]) if keep.sum() >= 10 else (t, y)
            try:
                out.append(check_loop(lp, rd, is_state, modes, o, excused if lp["kind"] in ("altitude", "climb") else ()))
            except Exception as e:
                out.append({**_el(lp, "none"), "why": [("unreadable", {"e": str(e)})]})
        return out
    # 6DOF
    if p.get("truth"):
        thrust = (p["mixer"] or {}).get("inputs", {}).get("thrust") if p.get("mixer") else None
        if not thrust:
            thrust = next((i for i in p["outputs"] if kind_of(split(i.split("/", 1)[1])[1]) == "throttle"
                           or split(i.split("/", 1)[1])[1] in ("motor", "esc", "rpm")), None)
        if not thrust:
            thrust = next((lp["measured"] for lp in p["loops"] if lp["kind"] == "throttle"), None)
        try:
            put("sixdof", [sixdof(p["truth"], sixdof_extra(p["truth"], ids), read, thrust, o, model)])
        except Exception as e:
            put("sixdof", [{"element": p["truth"]["name"], "status": "none", "why": [("unreadable", {"e": str(e)})]}])
    # N16b: a recording that ends in the air (a crash, a power loss) - continued to the ground, ballistically
    track = p.get("truth") or (p["navigation"][0] if p["navigation"] else None) or (p["receivers"][0] if p["receivers"] else None)
    if track is not None and track.get("pos") == "lla":
        try:
            end = end_of_recording(track, read, o, dict(model or {}), p)
        except Exception:
            end = None
        if end is not None:
            stage = "sixdof" if p.get("truth") else "navigation"
            stages.setdefault(stage, {"status": "none", "elements": []})["elements"].append(end)
            stages[stage]["status"] = worst([e["status"] for e in stages[stage]["elements"]])
    # the model
    flat = dict(model or {})
    if not flat and p.get("model"):
        flat = model_from_signals(p["model"], read)
    if flat:
        rows = model_check(flat, bool(o["modelSigns"]))
        put("model", rows if rows else [{"element": "model", "status": "none", "why": [("modelEmpty", {})]}])
    if p["sensors"]:
        put("sensors", check_sensors(p, read, o, ids))
    if p["navigation"]:
        nav_els = check_navigation(p, read, o, ids)
        nav_series.update({el["element"]: el.pop("_series") for el in nav_els if "_series" in el})   # INS1: plotted, not sent
        put("navigation", nav_els)
    # guidance: its loops, the path against its waypoints / target, the speed weight
    g = loops("guidance")
    track_obj = p.get("truth") or (p["navigation"][0] if p["navigation"] else None) or (p["receivers"][0] if p["receivers"] else None)
    path = None
    if (p["waypoints"] or p["targets"] or p.get("missions")) and track_obj and track_obj.get("pos") == "lla":
        try:
            from svcore import chain_path as cp
            tp = track_obj["picks"]
            track = [read(tp[r]["id"]) for r in ("lat", "lon", "alt") if tp.get(r)]
            span = (float(_f(track[0][0])[0]), float(_f(track[0][0])[-1])) if len(track[0][0]) else (0.0, 0.0)
            wps: List[Dict] = []
            mission: Optional[Dict] = None
            wp_ids: List[str] = []
            for w in list(p["waypoints"]) + list(p.get("missions") or []):
                wp_ = w["picks"]
                if not (wp_.get("lat") and wp_.get("lon")):
                    continue
                la_ = read(wp_["lat"]["id"])
                alt_ = read(wp_["alt"]["id"]) if wp_.get("alt") else None
                sib = w.get("siblings") or {}
                if cp.is_list(_f(la_[0]), span):         # GN1: a list sent in bursts, not the waypoint in force
                    ml = cp.mission_list(la_, read(wp_["lon"]["id"]), alt_, *(read(sib[k]) if sib.get(k) else None for k in ("seq", "cmd", "radius")))
                    if ml["items"] and (mission is None or len(ml["items"]) > len(mission["items"])):
                        mission = ml
                        wp_ids = [wp_["lat"]["id"]]
                elif w.get("aim") == "waypoint":
                    wps += held_points(la_, read(wp_["lon"]["id"]), alt_)
                    wp_ids.append(wp_["lat"]["id"])
            tgs = []
            for t_ in p["targets"]:
                tp_ = t_["picks"]
                if tp_.get("lat") and tp_.get("lon"):
                    pts = held_points(read(tp_["lat"]["id"]), read(tp_["lon"]["id"]), read(tp_["alt"]["id"]) if tp_.get("alt") else None)
                    tgs += [{**x, "name": t_["name"]} for x in pts[-1:]]
            path = path_check(track, [] if mission else wps, tgs, o, mission)
            path["track"] = track_obj["name"]
            legs = path["legs"]
            if legs:
                g.append(path_element(path, o, wp_ids, "truth" if track_obj is p.get("truth") else
                                      "navigation" if track_obj in p["navigation"] else "receiver"))
                if not mission:
                    g[-1]["numbers"]["courseHeld"] = held_course(p["loops"], (p["navigation"] or [track_obj])[0], wps, read)
            for tg in path["targets"]:
                why_t: List[Tuple[str, Dict]] = [("miss", {"d": tg["miss"], "t": tg["t"], "lim": o["miss"]})]
                geo = moving_target(p, tg["name"], track, read)     # GN3: a target that moves - its geometry
                if geo:
                    tg["geometry"] = geo
                    # where it was at that moment - not its last recorded place
                    tg.update(miss=geo["miss"], t=geo["t"], up=geo["up"], status="ok" if geo["miss"] <= o["miss"] else "error")
                    why_t = [("miss", {"d": tg["miss"], "t": tg["t"], "lim": o["miss"]})]
                    why_t.append(("targetGeo", {"r0": geo["range0"], "v": geo["closing"], "los": geo["losMax"], "miss": geo["miss"], "t": geo["t"]}))
                g.append({"element": tg["name"] or "target", "kind": "target", "status": tg["status"], "numbers": tg,
                          "why": why_t, "ids": []})
        except Exception as e:
            g.append({"element": "waypoints", "kind": "path", "status": "none", "why": [("unreadable", {"e": str(e)})], "ids": []})
    if sw:
        g.append({"element": p["speedWeight"].split("/", 1)[1], "kind": "speedweight", "status": "ok", "numbers": sw,
                  "why": [("spdweight", {"modes": sw["modes"]})], "ids": [p["speedWeight"]]})
    c = loops("control")
    a = loops("actuators")
    # GN3: the command chain per mode, each command against its own limit, the acceleration loop in every segment
    for el_ in g + c:
        if len(el_.get("ids") or []) == 2 and el_.get("kind") not in ("path", "target", "speedweight") and el_["status"] != "none":
            lim_ = command_limit(el_, lread, o)
            if lim_:
                el_["status"] = worst([el_["status"], "limit"])
                el_["why"] = [w for w in el_["why"] if w[0] != "follows"] + [lim_]
    try:
        g += guidance_modes(p, g + c + a, lread, modes, o, ids, window)
    except Exception as ex:                              # the chain per mode cannot stop the other checks
        g.append({"element": "modes", "kind": "modes", "status": "none", "why": [("unreadable", {"e": str(ex)})], "ids": []})
    try:                                                 # GN4: control per mode, its terms, its switches, coupling
        mel = next((x for x in g if x.get("kind") == "modes"), None)
        c += control_modes(p, mel, c, a, lread, o, ids)
    except Exception as ex:
        c.append({"element": "control modes", "kind": "ctrlmodes", "status": "none", "why": [("unreadable", {"e": str(ex)})], "ids": []})
    if g:
        put("guidance", g)
    if c:
        put("control", c)
    for i in p["outputs"]:                               # an actuator output with no feedback: its saturation only
        if p.get("mixer") and i in p["mixer"]["outputs"]:
            continue
        sat = saturation(*read(i))
        # TM2 (spec ★ A4): only its saturation could be checked - partial, never "sound"
        st = "limit" if sat["share"] * 100 >= o["satShare"] and (own_limit(o, "satShare") is not None or sat["longest"] >= STAYS) else "none"
        why = [("saturated", {"share": sat["share"], "edge": sat.get("edge"), "v": sat.get("value"), "t": sat.get("t0")})] if st == "limit" else [("noFeedback", {})]
        a.append({"element": rp.bare(i.split("/", 1)[1]), "kind": "actuator", "layer": "actuators", "status": st, "why": why,
                  "numbers": {"saturated": sat["share"]}, "ids": [i]})
    if a:
        put("actuators", a)
    if p.get("mixer"):
        try:
            put("mixer", check_mixer(p["mixer"], read, o, model, body_rates(p, ids)))
        except Exception as e:
            put("mixer", [{"element": "mixer", "status": "none", "why": [("unreadable", {"e": str(e)})], "ids": []}])
    for stg, els_ in swept.items():                       # GN7: the frequency sweeps, judged above
        put(stg, stages.get(stg, {}).get("elements", []) + els_)
    try:                                                 # GN6: units, frames, wrapping, clocks across the stages
        for stg, els_ in units_across(p, read, ids, o).items():
            put(stg, stages.get(stg, {}).get("elements", []) + els_)
    except Exception:
        pass                                             # a help on top of the stages: they stand without it
    series: Dict[str, Any] = {}
    if site:
        try:
            els, series = check_mission(p, read, site, ids)
            if els:
                put("mission", els)
        except Exception as e:
            put("mission", [{"element": "coverage", "kind": "coverage", "status": "none", "why": [("unreadable", {"e": str(e)})], "ids": []}])
    table: List[Dict[str, Any]] = []
    for sname in STAGES:
        if sname == "mission" and not site:              # a mission is judged only where a site file says what it was
            continue
        if sname not in stages:
            table.append({"stage": sname, "element": "", "status": "none", "why": [("notRecorded", {})], "record": RECORD[sname]})
            continue
        for el in stages[sname]["elements"]:
            table.append({"stage": sname, "element": el["element"], "status": el["status"], "why": el["why"]})
    for st_ in stages.values():
        for el in st_["elements"]:
            el["why"] = [[c, v] for c, v in el["why"]]
    for r in table:
        r["why"] = [[c, v] for c, v in r["why"]]
    return {"stages": stages, "table": table, "options": o, "missionSeries": series, "navSeries": nav_series}
