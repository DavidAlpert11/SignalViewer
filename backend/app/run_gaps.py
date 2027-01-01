"""WA-10: the gaps of ANY recording on one clock and which of them belong together - from what the app recognises by itself:
every command and its answer, every navigation solution against the reference, the recording's own flags, samples missing.
The engine is svcore/gaps.py; here the channels are found and the sentences are written. Never "caused": what followed
what, how many times, how long after, and what speaks against it."""
import re
import threading
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from app.departures import as_it_is, once
from svcore import gaps, reportparts as rp
from svcore.holes import silent
from svcore.loop_usual import judge
from svcore.objects import classify
from svcore.plain_names import one_source

# where a signal stands in the chain (its first word): what comes later is never asked to lead what comes before
_ORDER = [(0, r"gps|gnss|imu|gyro|acc(el)?|baro|mag|airspeed|sensor|ubx|gga|rmc"), (1, r"xkf\d?"), (2, r"gdn|guid|guidance|tecs|wp|l1|path"),
          (3, r"ctrl|ctl|control|att|rate|pid\w*|psc\w?"), (4, r"act|servo|mot(or)?|rcou|esc|mix|surf|valve")]
_CLASS = {"receiver": 0, "navigation": 1, "truth": 5}     # the words of svcore/object_names.json: one list for every truth, solution, receiver
MOST = 60                   # channels asked

W: Dict[str, Dict[str, str]] = {
    "en": {"missing": "{s} without samples", "during": "It began {after} after {a} ({t0}), and closed {closed} after that ended.",
           "during1": "It began together with {a} ({t0}), and closed {closed} after that ended.",
           "during0": "It came and went together with {a} ({t0}).", "once": "It happened once: a match in time, not proof.", "loop": "{m} away from its command", "nav": "{o} away from {r}", "dip": "{s} out of its usual level", "gap": "samples missing", "spike": "{s} jumping", "stuck": "{s} frozen",
           "saturated": "{s} at its limit", "head": "{a}, and {lag} after it {b} - {n} of {m} times", "same": "{a}, and at the same moment {b} - {n} of {m} times",
           "also": "Then {b}, {n} times.", "alone": "{a} also happened {k} times without it.", "alone1": "{a} also happened once without it.",
           "other": "{b} also happened {k} times without it.", "other1": "{b} also happened once without it.",
           "note": "What followed what - not proof of a cause.", "lag": "{d} s",
           "why": "The rest of the recording foretells {p} % of it from {s}{lag}.", "why_lag": ", {d} s before it", "why_with": "; which of the two leads cannot be told",
           "own": "{s} moves with it in the rest of the recording, but not here: only {p} % of it.", "s_nav": "the error of {o}", "s_loop": "the error of {m}"},
    "he": {"missing": "{s} בלי דגימות", "during": "הוא התחיל {after} אחרי {a} ({t0}), ונסגר {closed} אחרי שזה נגמר.",
           "during1": "הוא התחיל יחד עם {a} ({t0}), ונסגר {closed} אחרי שזה נגמר.",
           "during0": "הוא בא והלך יחד עם {a} ({t0}).", "once": "זה קרה פעם אחת: התאמה בזמן, לא הוכחה.", "loop": "{m} רחוק מהפקודה שלו", "nav": "{o} רחוק מ־{r}", "dip": "{s} מחוץ לרמה הרגילה שלו", "gap": "דגימות חסרות", "spike": "{s} קופץ", "stuck": "{s} קפוא",
           "saturated": "{s} בגבול שלו", "head": "{a}, ואחרי {lag} גם {b} - {n} מתוך {m} פעמים", "same": "{a}, ובאותו רגע גם {b} - {n} מתוך {m} פעמים",
           "also": "אחר כך {b}, {n} פעמים.", "alone": "{a} קרה עוד {k} פעמים בלי זה.", "alone1": "{a} קרה עוד פעם אחת בלי זה.",
           "other": "{b} קרה עוד {k} פעמים בלי זה.", "other1": "{b} קרה עוד פעם אחת בלי זה.",
           "note": "מה בא אחרי מה - לא הוכחה לסיבה.", "lag": "{d} שניות",
           "why": "לפי שאר ההקלטה, {s} מנבא {p}% ממנו{lag}.", "why_lag": ", {d} שניות לפניו", "why_with": "; אי אפשר לדעת מי מהשניים מוביל",
           "own": "בשאר ההקלטה {s} זז איתו, אבל לא כאן: רק {p}% ממנו.", "s_nav": "השגיאה של {o}", "s_loop": "השגיאה של {m}"}}


def order_of(name: str) -> Optional[int]:
    first = re.split(r"[./\[]", name.lower())[0]
    cls = _CLASS.get(classify(first)["cls"])
    return cls if cls is not None else next((k for k, rx in _ORDER if re.fullmatch(rx, first)), None)


def _iso(s: str) -> str:
    return "\u2068%s\u2069" % s


def _answering(g: np.ndarray, cmd: np.ndarray, err: np.ndarray, level: float, eps: List[Dict[str, float]]) -> List[Dict[str, float]]:
    """Without the errors a command makes by itself: it jumped, and what is measured is on its way there."""
    step = g[1] - g[0]
    k = max(2, int(round(0.5 / step)))
    jump = np.abs(np.r_[np.zeros(k), cmd[k:] - cmd[:-k]])
    out = []
    for e in eps:
        i = int(round((e["t0"] - g[0]) / step))
        if float(jump[max(0, i - 2 * k):i + k + 1].max(initial=0.0)) < 0.5 * e["peak"]:
            # the command may step inside it (a turn that ends): what it is off by then is the step's, not the gap's
            j = int(round((e["t1"] - g[0]) / step))
            own = np.array(err[i:j + 1])
            for q in np.flatnonzero(jump[i:j + 1] >= 0.5 * float(own.max(initial=0.0))):
                own[max(0, q - k):q + 2 * k] = 0.0
            if own.max(initial=0.0) > level:
                n = int(np.argmax(own))
                out.append({**e, "peak": float(own[n]), "at": float(g[i + n])})
    return out


def _period(m: str, c: str, yc: np.ndarray, ym: np.ndarray, turn: float) -> Optional[float]:
    """An angle's turn, by one rule for a command and its answer (rp.loop_angle_period); degrees where the names say a heading."""
    per = rp.loop_angle_period(rp.bare(m), [yc, ym])
    return per or (360.0 if 300 < turn <= 361 and re.search(r"course|heading|yaw|bearing|psi|azim|track", m.lower()) else None)


_KEPT: "OrderedDict[Any, Dict[str, Any]]" = OrderedDict()
_WAIT: Dict[Any, threading.Lock] = {}
KEEP = 8                    # recordings' channels and largest gaps


def channels(store, rid: str) -> Tuple[np.ndarray, List[Dict[str, Any]]]:
    """Every channel of the recording that can be out of its level, on one clock. One line asks five times: read once for a
    recording as it is now."""
    got = once(_KEPT, _WAIT, 2 * KEEP, lambda: (*as_it_is(store, rid), "channels"), lambda: dict(zip(("g", "ch"), _channels(store, rid))))
    return got["g"], [dict(c) for c in got["ch"]]


def _channels(store, rid: str) -> Tuple[np.ndarray, List[Dict[str, Any]]]:
    lr = store.get(rid)
    off = float(lr.run.time_offset or 0.0)
    g = gaps.clock(float(lr.run.start_time) + off, float(lr.run.end_time) + off)
    out: List[Dict[str, Any]] = []
    names = list(lr.run.signals)
    pairs = rp.setpoint_pairs([f"{rid}/{n}" for n in names], {})
    orders = {p["setpoint"].split("/", 1)[1] for p in pairs}
    from app.validity import active_window
    win = active_window(store, rid)
    for p in pairs[:MOST]:
        c, m = (p[k].split("/", 1)[1] for k in ("setpoint", "measured"))
        (tc, yc), (tm, ym) = store.signal(p["setpoint"]), store.signal(p["measured"])
        tc, yc, tm, ym = (np.asarray(v, dtype=np.float64) for v in (tc, yc, tm, ym))
        ok = np.isfinite(yc)
        if ok.sum() < 20 or len(tm) < 20:
            continue
        # as the report's own pairs take it (rp.tracking): one error, one number; empty where nobody gave a command (MANUAL)
        err = ym - rp.command_at(tc, yc, tm, store.is_state(p["setpoint"]))
        err[~np.isfinite(err) & np.isfinite(ym)] = 0.0
        turn = max(float(np.nanmax(ym, initial=0) - np.nanmin(ym, initial=0)), float(np.ptp(yc[ok])))
        if rp.wraps(m, ym) or rp.wraps(c, yc[ok]) or (300 < turn <= 361 and re.search(r"course|heading|yaw|bearing|psi|azim|track", m.lower())):
            err = (err + 180.0) % 360.0 - 180.0
        e = gaps.on_clock(g, tm, err)
        level, eps = gaps.episodes(g, e, floor=0.05 * float(np.ptp(yc[ok])))
        # against what this loop usually does (svcore/loop_usual.py): a late answer to a step is none; away all along is the old measure's
        given = rp.command_at(tc, yc, tm, store.is_state(p["setpoint"]))
        often = False
        rests = None                                     # its usual error where its command rests
        on = (tm >= win["t0"]) & (tm <= win["t1"]) if win else slice(None)          # while it worked, as the chain judges it: one event, one size
        own = judge(tm[on], given[on], ym[on], _period(m, c, given, ym, turn))
        if own["a"] is not None and not own["off"]:
            rests, often = own["a"], own["often"]
            eps = [{"t0": q["t0"], "t1": q["t1"], "peak": q["err"], "at": q["at"], "times": q["times"]} for q in own["episodes"]]
            after = np.abs(err[tm > win["t1"]]) if win else err[:0]
            if win and eps and len(after) >= 5 and eps[-1]["t1"] >= win["t1"] - 0.5 and float(np.nanmedian(after)) >= 0.5 * eps[-1]["peak"]:
                eps[-1]["t1"] = float(tm[-1])            # it was judged while the vehicle worked, and went on after it landed: it did not end there
        else:
            eps = [q for q in _answering(g, gaps.on_clock(g, tc[ok], yc[ok] - yc[ok].min()), e, level, eps) if not own["off"] or q["t1"] - q["t0"] >= 0.5]
        # what is said of each is the two lines' own difference, over every sample of it
        for q in eps:
            said = rp.gap_said(tm, np.where(np.isfinite(given), err, np.nan), q["t0"], q["t1"])
            if said:
                q.update(peak=said["peak"], at=said["tPeak"], stood=said["stood"])
        w = win or {"t0": -np.inf, "t1": np.inf}
        seen = np.abs(err[(tm >= w["t0"]) & (tm <= w["t1"]) & np.isfinite(err)])
        out.append({"id": m, "kind": "loop", "words": {"m": _iso(m)}, "rests": rests, "often": often, "from": max(float(g[0]), win["t0"]) if win else float(g[0]), "most": float(seen.max()) if len(seen) else None, "e": e, "level": level, "episodes": eps, "order": order_of(m), "signals": [c, m],
                    "signed": _hold(g, tm, err), "sampled": gaps.sampled(g, tm, err)})
    out += _navigation(store, rid, g)
    out += _missing(store, rid, g)
    judged = {c["signals"][1] for c in out if c["kind"] == "loop"}      # a signal with a command is said against it, once
    flags: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    every = store.overview(rid)["flags"]
    for f in every:
        # (a limit reached or a value held says more than that the level was left: not both of one signal at one time)
        twice = f["kind"] in ("dip", "spike") and any(g["signal"] == f["signal"] and g["kind"] in ("saturated", "stuck") and g["a"] <= f["b"] and g["b"] >= f["a"] for g in every)
        if f["signal"] not in orders and f["signal"] not in judged and not twice:
            flags.setdefault((f["kind"], f["signal"]), []).append(f)
    # (of two that begin together the first asked leads: a limit reached or a value frozen says more than a level left)
    # (of what came more often than its flags are, "each time" cannot be said: the list says how often)
    flags = {k: fs for k, fs in flags.items() if max(int(f.get("times") or 0) for f in fs) <= len(fs)}
    for (kind, sig), fs in sorted(flags.items(), key=lambda x: x[0][0] in ("dip", "spike")):
        e = np.zeros(len(g))
        for f in fs:
            e[(g >= f["a"] - (g[1] - g[0])) & (g <= f["b"] + (g[1] - g[0]))] = 1.0
        eps = [{"t0": float(f["a"]), "t1": float(f["b"]), "peak": 1.0, "at": float(f["a"])} for f in sorted(fs, key=lambda f: f["a"])]
        out.append({"id": f"{kind}:{sig}", "kind": kind, "words": {"s": _iso(sig)}, "e": e, "level": 0.5, "episodes": eps, "order": order_of(sig) if sig else 0, "signals": [sig] if sig else []})
    return g, out[:MOST]


def _missing(store, rid: str, g: np.ndarray) -> List[Dict[str, Any]]:
    """A source that went silent: its signals not numbers together, from .. to (a multi-rate file's empty cells, coming and
    going all the time, are not this)."""
    by: Dict[Tuple[Tuple[float, float], ...], List[str]] = {}
    from svcore.off_state import off_in
    off = off_in(store.get(rid).run)                     # its source is off in that mode: how the machine works, not lost samples
    orders = {p["setpoint"].split("/", 1)[1] for p in rp.setpoint_pairs([f"{rid}/{n}" for n in store.get(rid).run.signals], {})}      # a command nobody gave is not lost
    asked = 0
    for n, sg in store.get(rid).run.signals.items():
        if sg.labels or n in off or not getattr(sg, "loaded", True):
            continue
        if n in orders:
            continue
        asked += 1
        t, y = store.signal(f"{rid}/{n}")
        runs = silent(np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64), float(g[0]), float(g[-1]))
        if runs:
            by.setdefault(runs, []).append(n)
    out = []
    whole = one_source(list(store.get(rid).run.signals))
    for spans, names in by.items():
        if len(names) == asked > 1:                      # nothing at all was recorded then: the recording's own hole (its flags say it)
            continue
        heads = {re.split(r"[./\[]", whole.get(n, n))[0] for n in names}
        who = heads.pop() if len(heads) == 1 and len(names) > 1 else names[0]
        e = np.zeros(len(g))
        for a, b in spans:
            e[(g >= a) & (g <= b)] = 1.0
        out.append({"id": "missing:" + who, "kind": "missing", "words": {"s": _iso(who)}, "e": e, "level": 0.5, "order": order_of(names[0]), "signals": names,
                    "episodes": [{"t0": a, "t1": b, "peak": 1.0, "at": a} for a, b in spans]})
    return out


CHANCE = 0.05               # a gap put anywhere else in the recording must find such a match less often than this


def during(g: np.ndarray, ch: List[Dict[str, Any]], c: Dict[str, Any], ep: Dict[str, float]) -> Optional[Dict[str, Any]]:
    """A gap that happened once: what else was out over the same stretch - it began before (or with) the gap AND the gap
    closed after it ended. Both edges: one alone is met by almost anything. The one that covers it most - and nothing when
    the same gap put elsewhere in the recording would find one too (a recording where something is always out)."""
    tol = max(3 * float(g[1] - g[0]), 0.003 * float(g[-1] - g[0]))
    long = ep["t1"] - ep["t0"]
    asked = [(q, a) for q in ch for a in q["episodes"]
             if q is not c and q["kind"] != "spike" and not (q["order"] is not None and c["order"] is not None and q["order"] >= c["order"])
             and not (q["order"] is None and q["kind"] == "loop")              # which of two loops stands first is not known
             and not set(q["signals"]) & set(c["signals"])]
    if not asked:
        return None
    A0, A1 = (np.array([a[k] for _q, a in asked]) for k in ("t0", "t1"))

    def cover(t0: float) -> np.ndarray:
        t1 = t0 + long
        after, closed = t0 - A0, t1 - A1
        got = (np.minimum(t1, A1) - np.maximum(t0, A0)) / np.maximum(1e-9, np.maximum(t1, A1) - np.minimum(t0, A0))
        fits = (after >= -tol) & (after <= max(0.5 * long, tol)) & (closed >= -tol) & (closed <= max(0.5 * long, tol)) & (got >= 0.5)
        return np.where(fits, got, 0.0)
    here = cover(ep["t0"])
    k = int(np.argmax(here))
    if not here[k] > 0:
        return None
    q, a = asked[k]
    elsewhere = [t for t in np.linspace(g[0], max(g[0], g[-1] - long), 400) if abs(t - ep["t0"]) > long + tol]
    chance = float(np.mean([bool(np.any(cover(t))) for t in elsewhere])) if elsewhere else 1.0
    if chance > CHANCE and len(c["episodes"]) < 3:
        return None
    return {"id": q["id"], "kind": q["kind"], "words": q["words"], "signal": (q["signals"] or [None])[0], "t0": a["t0"], "t1": a["t1"], "after": max(0.0, ep["t0"] - a["t0"]),
            "closed": max(0.0, ep["t1"] - a["t1"]), "cover": float(here[k]), "chance": chance}


def _navigation(store, rid: str, g: np.ndarray) -> List[Dict[str, Any]]:
    from app.reportparts import _track_of_obj, detect_objects, reference_among
    from svcore.objects import as_lla, for_distances
    made: Dict[str, Any] = {}
    objs = []
    for c in detect_objects(store, [rid], nowhere=True):
        got = as_lla(for_distances(c), store.signal)
        if got:
            objs.append(got[0])
            if got[0].get("local"):
                made.update({got[0]["picks"][k]["id"]: got[1] for k in ("lat", "lon", "alt")})

    class Placed:                                        # the recording, and the places made from local metres (INS-L3)
        signal = staticmethod(lambda sid: made[sid](sid) if sid in made else store.signal(sid))
    ref = reference_among(store, rid, objs, Placed.signal)["obj"] if len(objs) >= 2 else None
    if ref is None:
        return []
    tracks = {ref["name"]: _track_of_obj(Placed, ref)}
    from app.run_nav import reference_of
    from svcore.reference import own_reference, track
    placed = [(o, tr) for o, tr in ((o, track(o, Placed.signal)) for o in objs if not o.get("aim")) if tr] if not reference_of(store, rid) else []
    of = own_reference(ref, placed)                      # (two vehicles in one recording: each against its own)
    main = ref
    out = []
    for c in objs:
        if c is main or c.get("cls") not in ("navigation", "receiver"):
            continue
        ref = of.get(c["name"], main)
        if ref["name"] not in tracks:
            tracks[ref["name"]] = _track_of_obj(Placed, ref)
        a = tracks[ref["name"]]
        b = _track_of_obj(Placed, c)
        if a is None or b is None or len(a["t"]) < 20 or len(b["t"]) < 20:
            continue
        from svcore.chain import _local
        lat0, lon0 = float(np.nanmedian(a["lat"])), float(np.nanmedian(a["lon"]))
        (bn, be), (an_, ae) = _local(lat0, lon0, b["lat"], b["lon"]), _local(lat0, lon0, a["lat"], a["lon"])
        north, east = bn - np.interp(b["t"], a["t"], an_), be - np.interp(b["t"], a["t"], ae)
        e = gaps.on_clock(g, b["t"], np.hypot(north, east))
        level, eps = gaps.episodes(g, e, floor=1.0)
        out.append({"id": "nav:" + c["name"], "kind": "nav", "words": {"o": _iso(c["name"]), "r": _iso(ref["name"])}, "e": e, "level": level, "episodes": eps,
                    "order": 0 if c.get("cls") == "receiver" else 1, "signals": [i.split("/", 1)[1] for i in (c.get("local") or [b["latId"], b["lonId"]])],
                    "sampled": gaps.sampled(g, b["t"], np.hypot(north, east)), "north": _hold(g, b["t"], north), "east": _hold(g, b["t"], east),
                    "up": _hold(g, b["t"], b["alt"] - np.interp(b["t"], a["t"][np.isfinite(a["alt"])], a["alt"][np.isfinite(a["alt"])])) if _heights(a, b) else None, "altSignal": (c.get("local") or [None] * 3)[2] or (c["picks"].get("alt") or {}).get("id")})
    return out


def _heights(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    return all(q.get("alt") is not None and np.isfinite(np.asarray(q["alt"], dtype=np.float64)).sum() > 20 for q in (a, b))


def _hold(g: np.ndarray, t: np.ndarray, y: np.ndarray) -> np.ndarray:
    """A signal with its sign on the clock: the mean of each step, between samples the last one."""
    ok = np.isfinite(t) & np.isfinite(y)
    t, y = np.asarray(t[ok], dtype=np.float64), np.asarray(y[ok], dtype=np.float64)
    if len(t) < 2:
        return np.full(len(g), np.nan)
    out = y[np.clip(np.searchsorted(t, g, "right") - 1, 0, len(y) - 1)].copy()
    k = np.clip(np.round((t - g[0]) / (g[1] - g[0])).astype(int), 0, len(g) - 1)
    n = np.bincount(k, minlength=len(g))
    s = np.bincount(k, weights=y, minlength=len(g))
    out[n > 0] = s[n > 0] / n[n > 0]
    return out


def why(store, rid: str, g: np.ndarray, ch: List[Dict[str, Any]], c: Dict[str, Any], ep: Dict[str, float]) -> Optional[Dict[str, Any]]:
    """WA-12: a gap that may have happened once - does something else in the recording foretell its size, by how the two
    move together in the REST of it (gaps.foretold)? Asked of every other gap channel and every numeric signal that does not
    stand after it in the chain, is not part of it and is not a twin of what it measures. The best answer, or the nearest
    refusal: what usually moves with it and did not this time ("own")."""
    from svcore import gaps as gp
    step = float(g[1] - g[0])
    i, j = int(np.clip(round((ep["t0"] - g[0]) / step), 0, len(g) - 2)), int(np.clip(round((ep["t1"] - g[0]) / step) + 1, 1, len(g)))
    if c["kind"] == "nav":                               # along the way it went off
        k = int(np.clip(round((ep["at"] - g[0]) / step), 0, len(g) - 1))
        d = np.array([c["north"][k], c["east"][k]])
        d = d / (np.hypot(*d) or 1.0)
        b = c["north"] * d[0] + c["east"] * d[1]
    elif c["kind"] == "loop":
        d, b = np.zeros(2), c["signed"]
    else:
        return None
    if j - i < 3 or not np.isfinite(b).all():
        return None
    out = c["e"] > c["level"]
    reach = max(3, int(round(max(1.0, 0.01 * (g[-1] - g[0])) / step)))
    asked: List[Tuple[Dict[str, Any], np.ndarray]] = []
    for q in ch:
        if q is c or (q["order"] is not None and c["order"] is not None and q["order"] > c["order"]) or set(q["signals"]) & set(c["signals"]):
            continue
        if q["kind"] == "nav" and c["kind"] == "nav":
            asked.append(({"name": q["words"]["o"], "key": "s_nav", "words": q["words"], "signal": q["signals"][0], "order": q["order"]}, q["north"] * d[0] + q["east"] * d[1]))
        elif q["kind"] == "loop":
            asked.append(({"name": q["words"]["m"], "key": "s_loop", "words": q["words"], "signal": q["signals"][1], "order": q["order"]}, q["signed"]))
    mine = _hold(g, *(np.asarray(v, dtype=np.float64) for v in store.signal(f"{rid}/{c['signals'][-1]}")))
    lr = store.get(rid)
    n_raw = 0
    for n, sg in lr.run.signals.items():
        if n_raw >= MOST:
            break
        o = order_of(n)
        if n in c["signals"] or sg.labels or not getattr(sg, "loaded", True) or (o is not None and c["order"] is not None and o > c["order"]) or o == 5:
            continue
        t, y = store.signal(f"{rid}/{n}")
        s = _hold(g, np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64))
        if not np.isfinite(s).all() or not np.std(s) > 0:
            continue
        n_raw += 1
        if np.std(mine) > 0 and abs(np.corrcoef(s, mine)[0, 1]) > 0.95:
            continue                                     # the same quantity again (its twin, its filtered copy)
        asked.append(({"name": _iso(n), "key": None, "words": {}, "signal": n, "order": o}, s))
    yes: List[Tuple[float, Dict[str, Any], Dict[str, Any]]] = []
    no: List[Tuple[float, Dict[str, Any], Dict[str, Any]]] = []
    for who, a in asked:
        if not np.isfinite(a).all():
            continue
        r = gp.foretold(a, b, out, (i, j), reach)
        if r["state"] != "unlearnt":
            before = who["order"] is not None and c["order"] is not None and who["order"] < c["order"]
            # with it or after it, and not before it in the chain: computed FROM the gap (a controller's next command is a gain
            # times this very error), or its effect - it explains nothing
            if (r["lag"] <= 0 and not before) or (r["state"] == "no" and r["learnt"] < 0.6):
                continue
        if r["state"] == "yes":
            yes.append((r["share"], who, r))
        elif r["state"] == "no":
            no.append((r["learnt"], who, r))
    if not yes and not no:
        return None
    share, who, r = max(yes or no, key=lambda q: q[0])
    known = who["order"] is not None and c["order"] is not None and who["order"] < c["order"]
    return {"by": who, "state": r["state"], "share": r["share"], "lag": r["lag"] * step, "learnt": r["learnt"], "leads": r["lag"] > 0 or known, "asked": len(asked)}


def why_words(a: Dict[str, Any], w: Dict[str, str]) -> str:
    s = w[a["by"]["key"]].format(**a["by"]["words"]) if a["by"]["key"] else a["by"]["name"]
    p = "%d" % round(100 * a["share"])
    if a["state"] == "no":
        t = w["own"].format(s=s, p=p)
        return t[0].upper() + t[1:]
    lag = w["why_with"] if not a["leads"] else w["why_lag"].format(d="%.2g" % a["lag"]) if a["lag"] > 0 else ""
    return w["why"].format(p=p, s=s, lag=lag)


def during_words(d: Dict[str, Any], w: Dict[str, str], times: int) -> str:
    dur = lambda v: w["lag"].format(d=("%.1f" if v >= 1 else "%.2g") % v)          # noqa: E731
    t0 = w["lag"].format(d="%.1f-%.1f" % (d["t0"], d["t1"])) if d["t1"] < 1e6 else ""
    key = "during" if d["after"] >= 0.3 else "during1" if d["closed"] >= 0.3 else "during0"
    text = w[key].format(a=w[d["kind"]].format(**d["words"]), t0=t0, after=dur(d["after"]), closed=dur(d["closed"])).replace(" ()", "")
    return text + " " + w["once"] if times < 3 else text


def reason(store, rid: str, lang: str = "en", kind: str = "") -> Optional[Dict[str, Any]]:
    """What can be said of the largest gap (of a `kind`): {id, text, t0, t1, said}; None when nothing can."""
    q = next((x for x in largest(store, rid, lang) if not kind or x["kind"] == kind), None)
    said = q and ((q["why"] or {}).get("text") or (q["during"] or {}).get("text"))
    return {**{k: q[k] for k in ("id", "text", "t0", "t1")}, "said": said} if q and said else None


def largest(store, rid: str, lang: str = "en", whole: bool = False) -> List[Dict[str, Any]]:
    """Every loop / navigation gap's largest episode with its answer, the largest against its own level first (worked out once,
    as `channels`: what foretells each is asked of every signal)."""
    got = once(_KEPT, _WAIT, 2 * KEEP, lambda: (*as_it_is(store, rid), "largest", lang), lambda: {"all": _largest(store, rid, lang)})["all"]
    return [{k: v for k, v in q.items() if whole or k != "channel"} for q in got]        # (`whole`: the channel too - the report draws it)


def _largest(store, rid: str, lang: str) -> List[Dict[str, Any]]:
    w = W.get(lang, W["en"])
    g, ch = channels(store, rid)
    out: List[Dict[str, Any]] = []
    for c in ch:
        if c["kind"] not in ("loop", "nav") or not c["episodes"]:
            continue
        eps = [q for q in c["episodes"] if q["t0"] > c.get("from", g[0]) + 0.01 * (g[-1] - g[0])]      # settling at the start is no gap
        if not eps:
            continue
        ep = max(eps, key=lambda q: q.get("times", 0.0) * np.sqrt(q["t1"] - q["t0"]) or q["peak"])
        a = why(store, rid, g, ch, c, ep)
        d = during(g, ch, c, ep) if not a or a["state"] != "yes" else None
        out.append({"id": c["id"], "kind": c["kind"], "text": w[c["kind"]].format(**c["words"]), "t0": ep["t0"], "t1": ep["t1"], "at": ep["at"], "peak": ep["peak"], "stood": ep.get("stood"), "level": c["level"], **({"times": ep["times"]} if "times" in ep else {}),
                    "why": a and {**{k: a[k] for k in ("state", "share", "lag", "learnt", "leads", "asked")}, "signal": a["by"]["signal"], "text": why_words(a, w)},
                    "during": d and {**{k: v for k, v in d.items() if k != "words"}, "text": during_words(d, w, len(c["episodes"]))}})
        out[-1]["channel"] = {**c, "with": d}
    return sorted(out, key=lambda q: -(q.get("times") or q["peak"] / (q["level"] or 1.0)))


def run_gaps(store, rid: str, lang: str = "en") -> Dict[str, Any]:
    """{gaps: every channel with its episodes, links: what surely followed what, head, lead (None: nothing did)}"""
    w = W.get(lang, W["en"])
    g, ch = channels(store, rid)
    found = [q for q in gaps.links(g, ch) if _apart(ch, q)]
    by = {c["id"]: c for c in ch}
    say = lambda i: w[by[i]["kind"]].format(**by[i]["words"])                    # noqa: E731
    sure = [q for q in found if q["sure"]]
    head = lead = None
    chain: List[Dict[str, Any]] = []
    # it leads the line only when it ends in a consequence - a command not followed, a navigation away: one glitch after
    # another (two axes of one IMU) is no news, and must not push the largest finding aside
    told = [s for s in gaps.story(ch, found) if any(by[q["b"]]["kind"] in ("loop", "nav") for q in s["then"])]
    if told:
        best = max(told, key=lambda s: (len(s["then"]), s["then"][0]["n"]))
        # of what followed the first, what left its command leads the sentence: a level that went with it is said after
        chain = sorted(best["then"], key=lambda x: (x["a"] != best["first"], by[x["b"]]["kind"] not in ("loop", "nav")))
        q = chain[0]
        m = q["n"] + q["alone"]
        lag = q["lag"]
        key = "same" if lag < 2 * (g[1] - g[0]) else "head"
        head = w[key].format(a=say(q["a"]), b=say(q["b"]), lag=w["lag"].format(d=("%.1f" if lag >= 1 else "%.2g") % lag), n=q["n"], m=m) + "."
        rest = [w["also"].format(b=say(x["b"]), n=x["n"]) for x in chain[1:3]]
        if q["other"]:
            rest.append(w["other1" if q["other"] == 1 else "other"].format(b=say(q["b"]), k=q["other"]))
        lead = " ".join(rest + [w["note"]])
    return {"gaps": [{k: c[k] for k in ("id", "kind", "level", "episodes", "signals")} | {"text": say(c["id"])} for c in ch if c["episodes"]],
            "links": [{**{k: q[k] for k in ("a", "b", "lag", "n", "alone", "other", "t")}, "p": round(q["p"], 5)} for q in sure], "head": head, "lead": lead,
            "chain": [q["a"] for q in chain[:1]] + [q["b"] for q in chain]}


def _apart(ch: List[Dict[str, Any]], q: Dict[str, Any]) -> bool:
    """Two readings of one thing are not one following the other: they share a signal, or their errors are the same curve."""
    a, b = (next(c for c in ch if c["id"] == q[k]) for k in ("a", "b"))
    if set(a["signals"]) & set(b["signals"]):
        return False
    return not (q["lag"] == 0 and np.std(a["e"]) > 0 and np.std(b["e"]) > 0 and abs(np.corrcoef(a["e"], b["e"])[0, 1]) > 0.98)
