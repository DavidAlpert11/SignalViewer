"""WA-10: the gaps of ANY recording on one clock and which of them belong together - from what the app recognises by itself:
every command and its answer, every navigation solution against the reference, the recording's own flags, samples missing.
The engine is svcore/gaps.py; here the channels are found and the sentences are written. Never "caused": what followed
what, how many times, how long after, and what speaks against it."""
import re
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from svcore import gaps, reportparts as rp

# where a signal stands in the chain (its first word): what comes later is never asked to lead what comes before
_ORDER = [(0, r"gps|gnss|imu|gyro|acc(el)?|baro|mag|airspeed|sensor|ubx|gga|rmc"), (1, r"ins|ekf|nav|xkf\d?|ahrs|est"), (2, r"gdn|guid|guidance|tecs|wp|l1|path"),
          (3, r"ctrl|ctl|control|att|rate|pid\w*|psc\w?"), (4, r"act|servo|mot(or)?|rcou|esc|mix|surf|valve"), (5, r"6dof|six_?dof|sim|truth|true")]
MOST = 60                   # channels asked

W: Dict[str, Dict[str, str]] = {
    "en": {"loop": "{m} away from its command", "nav": "{o} away from {r}", "dip": "{s} gone and back", "gap": "samples missing", "spike": "{s} jumping", "stuck": "{s} frozen",
           "saturated": "{s} at its limit", "head": "{a}, and {lag} after it {b} - {n} of {m} times", "same": "{a}, and at the same moment {b} - {n} of {m} times",
           "also": "Then {b}, {n} times.", "alone": "{a} also happened {k} times without it.", "alone1": "{a} also happened once without it.",
           "other": "{b} also happened {k} times without it.", "other1": "{b} also happened once without it.",
           "note": "What followed what - not proof of a cause.", "lag": "{d} s"},
    "he": {"loop": "{m} רחוק מהפקודה שלו", "nav": "{o} רחוק מ־{r}", "dip": "{s} נעלם וחזר", "gap": "דגימות חסרות", "spike": "{s} קופץ", "stuck": "{s} קפוא",
           "saturated": "{s} בגבול שלו", "head": "{a}, ואחרי {lag} גם {b} - {n} מתוך {m} פעמים", "same": "{a}, ובאותו רגע גם {b} - {n} מתוך {m} פעמים",
           "also": "אחר כך {b}, {n} פעמים.", "alone": "{a} קרה עוד {k} פעמים בלי זה.", "alone1": "{a} קרה עוד פעם אחת בלי זה.",
           "other": "{b} קרה עוד {k} פעמים בלי זה.", "other1": "{b} קרה עוד פעם אחת בלי זה.",
           "note": "מה בא אחרי מה - לא הוכחה לסיבה.", "lag": "{d} שניות"}}


def order_of(name: str) -> Optional[int]:
    first = re.split(r"[./\[]", name.lower())[0]
    return next((k for k, rx in _ORDER if re.fullmatch(rx, first)), None)


def _iso(s: str) -> str:
    return "\u2068%s\u2069" % s


def _answering(g: np.ndarray, cmd: np.ndarray, eps: List[Dict[str, float]]) -> List[Dict[str, float]]:
    """Without the errors a command makes by itself: it jumped, and what is measured is on its way there."""
    step = g[1] - g[0]
    k = max(2, int(round(0.5 / step)))
    jump = np.abs(np.r_[np.zeros(k), cmd[k:] - cmd[:-k]])
    out = []
    for e in eps:
        i = int(round((e["t0"] - g[0]) / step))
        if float(jump[max(0, i - 2 * k):i + k + 1].max(initial=0.0)) < 0.5 * e["peak"]:
            out.append(e)
    return out


def channels(store, rid: str) -> Tuple[np.ndarray, List[Dict[str, Any]]]:
    lr = store.get(rid)
    off = float(lr.run.time_offset or 0.0)
    g = gaps.clock(float(lr.run.start_time) + off, float(lr.run.end_time) + off)
    out: List[Dict[str, Any]] = []
    names = list(lr.run.signals)
    pairs = rp.setpoint_pairs([f"{rid}/{n}" for n in names], {})
    orders = {p["setpoint"].split("/", 1)[1] for p in pairs}
    for p in pairs[:MOST]:
        c, m = (p[k].split("/", 1)[1] for k in ("setpoint", "measured"))
        (tc, yc), (tm, ym) = store.signal(p["setpoint"]), store.signal(p["measured"])
        tc, yc, tm, ym = (np.asarray(v, dtype=np.float64) for v in (tc, yc, tm, ym))
        ok = np.isfinite(yc)
        if ok.sum() < 20 or len(tm) < 20:
            continue
        ref = yc[ok][np.clip(np.searchsorted(tc[ok], tm, "right") - 1, 0, int(ok.sum()) - 1)]
        err = ym - ref
        if rp.wraps(m, ym):
            err = (err + 180.0) % 360.0 - 180.0
        e = gaps.on_clock(g, tm, err)
        level, eps = gaps.episodes(g, e, floor=0.05 * float(np.ptp(yc[ok])))
        eps = _answering(g, gaps.on_clock(g, tc[ok], yc[ok] - yc[ok].min()), eps)
        out.append({"id": m, "kind": "loop", "words": {"m": _iso(m)}, "e": e, "level": level, "episodes": eps, "order": order_of(m), "signals": [c, m]})
    out += _navigation(store, rid, g)
    judged = {c["signals"][1] for c in out if c["kind"] == "loop"}      # a signal with a command is said against it, once
    flags: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for f in store.overview(rid)["flags"]:
        if f["signal"] not in orders and f["signal"] not in judged:
            flags.setdefault((f["kind"], f["signal"]), []).append(f)
    for (kind, sig), fs in flags.items():
        e = np.zeros(len(g))
        for f in fs:
            e[(g >= f["a"] - (g[1] - g[0])) & (g <= f["b"] + (g[1] - g[0]))] = 1.0
        eps = [{"t0": float(f["a"]), "t1": float(f["b"]), "peak": 1.0, "at": float(f["a"])} for f in sorted(fs, key=lambda f: f["a"])]
        out.append({"id": f"{kind}:{sig}", "kind": kind, "words": {"s": _iso(sig)}, "e": e, "level": 0.5, "episodes": eps, "order": order_of(sig) if sig else 0, "signals": [sig] if sig else []})
    return g, out[:MOST]


def _navigation(store, rid: str, g: np.ndarray) -> List[Dict[str, Any]]:
    from app.reportparts import _track_of_obj, detect_objects, guess_reference
    objs = [c for c in detect_objects(store, [rid]) if c.get("pos") == "lla"]
    ref = guess_reference(objs) if len(objs) >= 2 else None
    if ref is None:
        return []
    a = _track_of_obj(store, ref)
    out = []
    for c in objs:
        if c is ref or c.get("cls") not in ("navigation", "receiver"):
            continue
        b = _track_of_obj(store, c)
        if a is None or b is None or len(a["t"]) < 20 or len(b["t"]) < 20:
            continue
        north = (b["lat"] - np.interp(b["t"], a["t"], a["lat"])) * 111320.0
        east = (b["lon"] - np.interp(b["t"], a["t"], a["lon"])) * 111320.0 * np.cos(np.radians(b["lat"]))
        e = gaps.on_clock(g, b["t"], np.hypot(north, east))
        level, eps = gaps.episodes(g, e, floor=1.0)
        out.append({"id": "nav:" + c["name"], "kind": "nav", "words": {"o": _iso(c["name"]), "r": _iso(ref["name"])}, "e": e, "level": level, "episodes": eps,
                    "order": 0 if c.get("cls") == "receiver" else 1, "signals": [b["latId"].split("/", 1)[1]]})
    return out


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
        chain = best["then"]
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
