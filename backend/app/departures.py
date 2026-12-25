"""What went wrong in a recording, in one order - ANY recording, in plain sentences (owner, 2026-12-24: "the wow is
focusing on the main thing and not on the trivial"). One list, made once: the report's first screen says its first three, its
table all of them in time order, its scene opens on the first, and the line over the app's map reads the same sentences.

The order (app/tiers.py) is by tier: an aim missed, the navigation, what did not follow its command or left its level, a limit
reached and samples missing; inside a tier by the peak against the signal's own usual outside it. A departure is measured, its cause
is not known: nothing here says why."""
import logging
import math
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.time_axis import unit_off

log = logging.getLogger(__name__)

W: Dict[str, Dict[str, str]] = {
    "en": {
        "wp": "Waypoint {k} was passed {d} m away", "wp_others": "the others within {m} m", "wp_skip": "Waypoint {k} was skipped: {d} m at the nearest",
        "wp_believed": "guidance itself recorded {b} m to it at that moment", "wp_what": "waypoint {k} missed", "runs": "in {k} of {n} runs, the worst {run}", "runs1": "in 1 of {n} runs: {run}",
        "loop": "{m} was up to {d} away from its command", "loop_usual": "usually within {u}", "loop_step": "more ({m}) only while it was answering a step of its command", "loop_what": "{m} away from its command",
        "nav_usual": "usual for {g} here: {n} m, its delay taken out", "nav_own": "usual between them: {n} m", "nav_what": "{o} away from {r}",
        "stand1": "{list} held its {edge} recorded value, {v}", "stand": "{list} held their largest recorded values", "max": "largest", "min": "smallest",
        "end1": "{list} stood at the end of its range, {v}", "end": "{list} stood at the end of their range",
        "stand_what": "{list} at its {edge} recorded value for {d} s", "stand_whats": "{list} at their largest recorded values for {d} s",
        "end_what": "{list} at the end of its range for {d} s", "end_whats": "{list} at the end of their range for {d} s", "share": "{p} % of the recording", "longest": "the longest {s}",
        "missing": "{s} has no samples", "missing_what": "{s} without samples", "frozen": "{s} held {v} and never moved again", "frozen_what": "{s} frozen",
        "bias": "{s} was off by {v} all along", "bias_lim": "more than {lim}", "bias_what": "{s} off all along",
        "bound": "{s} reached {v}", "bound_lim": "outside {lim}", "bound_what": "{s} out of its bounds",
        "at": "at {t} s", "for": "for {d} s", "span": "{a} – {b} s", "to_end": "to the end", "with": "At the same time: {list}.", "in": ", in {p}",
        "end_closing": "**The recording ends {d} m from the target**, still closing.", "end_passed": "**The nearest to the target was {d} m**, at {t} s.",
        "none": "Nothing stands out.", "unchecked": "Its navigation was not checked: nothing to compare it with", "not": "slow drift; wrong scale; a smooth line that stops",
        "dip_what": "{s} out of its level", "gap_what": "samples missing", "stuck_what": "{s} frozen", "spike_what": "{s} jumping", "saturated_what": "{s} flat at its {edge} recorded value",
        },
    "he": {
        "wp": "נקודת ציון {k} נחלפה במרחק {d} מ׳", "wp_others": "האחרות בתוך {m} מ׳", "wp_skip": "נקודת ציון {k} דולגה: {d} מ׳ בקרוב ביותר",
        "wp_believed": "ההנחיה עצמה הקליטה באותו רגע {b} מ׳ אליה", "wp_what": "נקודת ציון {k} הוחמצה", "runs": "ב־{k} מתוך {n} ריצות, הגרועה {run}", "runs1": "ב־1 מתוך {n} ריצות: {run}",
        "loop": "{m} התרחק עד {d} מהפקודה שלו", "loop_usual": "בדרך כלל בתוך {u}", "loop_step": "יותר ({m}) רק כשענה למדרגה בפקודה שלו", "loop_what": "{m} רחוק מהפקודה שלו",
        "nav_usual": "הרגיל כאן ל־{g}: {n} מ׳, בלי ההשהיה שלו", "nav_own": "הרגיל ביניהם: {n} מ׳", "nav_what": "{o} רחוק מ־{r}",
        "stand1": "{list} נשאר על הערך {edge} שהוקלט לו, {v}", "stand": "{list} נשארו על הערכים הקיצוניים שהוקלטו להם", "max": "הגדול ביותר", "min": "הקטן ביותר",
        "end1": "{list} עמד בקצה התחום שלו, {v}", "end": "{list} עמדו בקצה התחום שלהם",
        "stand_what": "{list} על הערך {edge} שהוקלט לו במשך {d} שניות", "stand_whats": "{list} על הערכים הקיצוניים שהוקלטו להם במשך {d} שניות",
        "end_what": "{list} בקצה התחום שלו במשך {d} שניות", "end_whats": "{list} בקצה התחום שלהם במשך {d} שניות", "share": "{p} % מההקלטה", "longest": "הארוך ביותר {s}",
        "missing": "ל־{s} אין דגימות", "missing_what": "{s} בלי דגימות", "frozen": "{s} נעצר על {v} ולא זז יותר", "frozen_what": "{s} קפוא",
        "bias": "{s} הוסט ב־{v} לאורך כל ההקלטה", "bias_lim": "יותר מ־{lim}", "bias_what": "{s} מוסט לאורך ההקלטה",
        "bound": "{s} הגיע ל־{v}", "bound_lim": "מחוץ ל־{lim}", "bound_what": "{s} מחוץ לתחום שלו",
        "at": "בשנייה {t}", "for": "במשך {d} שניות", "span": "{a} – {b}", "to_end": "עד הסוף", "with": "באותו זמן: {list}.", "in": ", בזמן {p}",
        "end_closing": "**ההקלטה נגמרת {d} מ׳ מהמטרה**, עדיין מתקרב.", "end_passed": "**הקרוב ביותר למטרה היה {d} מ׳**, בשנייה {t}.",
        "none": "שום דבר לא בולט.", "unchecked": "הניווט לא נבדק: אין למה להשוות אותו", "not": "סחיפה איטית; קנה מידה שגוי; קו חלק שנעצר",
        "dip_what": "{s} מחוץ לרמה שלו", "gap_what": "דגימות חסרות", "stuck_what": "{s} קפוא", "spike_what": "{s} קופץ", "saturated_what": "{s} שטוח על הערך {edge} שהוקלט לו",
        }}
# how a loop answers (slower than its command's steps, closing at its own rate) and a command that is held: not departures
RESPONSE = ("closing", "brief", "ratelimit", "follows", "inactive", "cmdLimit", "orbitOk", "sensor_ok")


def iso(s: str) -> str:
    return "\u2068%s\u2069" % s


def num(v: float) -> str:
    """A size as it is worth reading: 150, 25.9, 8.01"""
    a = abs(v)
    out = "%.0f" % v if a >= 100 else "%.1f" % v if a >= 10 else "%.2f" % v if a >= 1 else "%.2g" % v
    return out.rstrip("0").rstrip(".") if "." in out and "e" not in out else out


def _secs(v: float) -> str:
    from app.reportparts_base import secs
    return secs(v)


def _dur(d: float) -> str:
    return "%.0f" % d if d >= 10 else ("%.1f" % d).rstrip("0").rstrip(".")


def unit_in(store, rid: str, name: str) -> str:
    """The unit a signal has: in its name, else beside it in the file; "" when nothing says."""
    from svcore.derived_units import unit_of
    sg = store.get(rid).run.signals.get(name)
    # (a conversion's unit first: the values are in it - F shown in °C)
    return (store.transforms.get(f"{rid}/{name}") or {}).get("unit") or unit_of(name) or str(getattr(sg, "unit", "") or "")


def _with(v: str, u: str) -> str:
    return v + (u if u in ("°", "%") else " " + u if u else "")


class _Maker:
    def __init__(self, store, rid: str, lang: str):
        self.store, self.rid, self.w = store, rid, W.get(lang, W["en"])
        self.lang = lang if lang in W else "en"
        run = store.get(rid).run
        off = float(run.time_offset or 0.0)
        self.t0, self.t1 = float(run.start_time) + off, float(run.end_time) + off
        self.long = max(1e-9, self.t1 - self.t0)
        self.nav: Dict[str, Any] = {}                    # the navigation's answer (_gaps), for what stood beside a lost receiver
        self.items: List[Dict[str, Any]] = []
        self.phases = store.overview(rid)["phases"]

    def mode(self, at: Optional[float]) -> str:
        """The mode in force at a moment, where the recording has more than one."""
        if at is None or len(self.phases) < 2:
            return ""
        return next((str(p.get("label") or p.get("name") or "") for p in self.phases if p["a"] <= at < p["b"]), "")

    def when(self, a: Optional[float], b: Optional[float] = None, at: Optional[float] = None) -> str:
        """"at 199.9 s, for 13 s (186.7 – 200.0 s)": how long it lasted is said as a time it lasted, never as a distance flown."""
        w = self.w
        out = [w["at"].format(t=_secs(at))] if at is not None else []
        if a is not None and b is not None and b - a >= 0.05:
            out.append(w["for"].format(d=_dur(b - a)) + " (%s)" % w["span"].format(a=_secs(a), b=_secs(b)))
        elif a is not None and at is None:
            out.append(w["at"].format(t=_secs(a)))
        return ", ".join(out)

    def add(self, id: str, kind: str, head: str, more: Sequence[str], what: str, times: float, t0=None, t1=None, at=None, size: str = "",
            signals: Sequence[str] = (), aim: bool = False, stage: str = "", came: str = "", share: Optional[float] = None, **kw) -> None:
        self.items.append({"id": id, "kind": kind, "head": head, "more": [x for x in more if x], "what": what, "times": float(times), "aim": aim,
                           "t0": t0, "t1": t1 if t1 is not None else t0, "mode": self.mode(at if at is not None else t0) if share != 1.0 else "", "at": at if at is not None else t0, "size": size, "signals": list(signals), "stage": stage, "came": came, "usual": "; ".join(x for x in list(more)[1:] if x), **kw})


def _aims(m: _Maker, chain: Dict) -> None:
    """The points the run was sent to: each one missed, against how near the others were passed."""
    w = m.w
    for el in (chain["stages"].get("guidance") or {}).get("elements") or []:
        if el.get("element") != "waypoints":
            continue
        legs = (el.get("numbers") or {}).get("legs") or []
        near = [lg["pass"] for lg in legs if lg.get("reached") and lg.get("pass") is not None]
        for lg in legs:
            if lg.get("reached") or lg.get("pass") is None:
                continue
            code = "wp_skip" if (el["numbers"].get("shape") == "list") else "wp"
            a = (chain.get("answer") or {}).get("waypoint") or {}
            believed = a.get("believed") if a.get("k") == lg["k"] else None
            lim = float(chain["options"].get("wpRadius") or 50.0)
            m.add("wp:%s" % lg["k"], "aim", w[code].format(k=lg["k"], d=num(lg["pass"])),
                  [m.when(lg.get("tPass")) if lg.get("tPass") is not None else "", w["wp_others"].format(m="%.0f" % max(1.0, math.ceil(max(near)))) if near else "",
                   w["wp_believed"].format(b=num(believed)) if believed is not None else ""],
                  w["wp_what"].format(k=lg["k"]), lg["pass"] / max(1.0, max(near, default=lim)), lg.get("tPass"), lg.get("tPass"), size="%s m" % num(lg["pass"]) if m.lang == "en" else "%s מ׳" % num(lg["pass"]),
                  aim=True, stage="guidance", lat=lg.get("lat"), lon=lg.get("lon"), alt=lg.get("altPlan"), k=lg["k"])


def _gaps(m: _Maker) -> None:
    """Every loop away from its command and every navigation solution away from its reference (app/run_gaps.py)."""
    from app.run_gaps import largest
    from app.run_nav import navigation
    w = m.w
    try:
        nav: Dict[str, Any] = navigation(m.store, m.rid, m.lang) or {}
    except Exception:
        log.warning("the navigation of the recording could not be read", exc_info=True)
        nav = {}
    m.nav = nav
    for q in largest(m.store, m.rid, m.lang, whole=True):
        c = q["channel"]
        came = (q["why"] or {}).get("text") or (q["during"] or {}).get("text") or ""
        e = c["e"]
        rest = e[(e <= c["level"])]
        usual = float(np.percentile(rest, 95)) if len(rest) else 0.0
        if c["kind"] == "loop":
            sig = c["signals"][-1]
            u = unit_in(m.store, m.rid, sig)
            m.add(q["id"], "loop", w["loop"].format(m=iso(_bare(sig)), d=_with(num(q["peak"]), u)),
                  [m.when(q["t0"], q["t1"], q["at"]), w["loop_usual"].format(u=_with(num(usual), u)) if usual > 0 else "",
                   # the largest error of all may be the one a step of the command makes by itself: said, or the table under it contradicts
                   w["loop_step"].format(m=_with(num(c["most"]), u)) if c.get("most") and c["most"] > 1.01 * q["peak"] else ""], w["loop_what"].format(m=iso(_bare(sig))),
                  q["peak"] / (usual or c["level"] or 1.0), q["t0"], q["t1"], q["at"], _with(num(q["peak"]), u), c["signals"], stage="control", came=came, channel=c)
        else:
            name = c["words"]["o"].strip("\u2068\u2069")
            n = next((x for x in nav.get("nav") or [] if x["name"] == name), None)
            if n is None:                                # a receiver's own error, or a solution nothing is said of
                continue
            if not (n["beyond"] if nav["kind"] == "truth" else n["stands"]):
                continue
            from app.run_nav import W as NW
            head = NW[m.lang]["off" if nav["kind"] == "truth" else "from"].format(name=iso(name), d=num(n["max"]), t="{t}", ref=iso(nav["ref"])).split(", ")[0]
            use = (w["nav_usual"].format(g=iso(nav["gnss"]["name"]), n=num(nav["gnss"]["m"])) if nav.get("gnss") else w["nav_own"].format(n=num(nav["noise"])) if nav.get("noise") else "")
            j = n.get("judge") or {}
            if j.get("by") in ("sigma", "own"):          # what it was judged by, where that is not the GNSS
                use = NW[m.lang][j["by"]].format(k=num(j["k"]) if j["k"] else "", m=num(j["limit"]) if j["limit"] else "")
            mm = "m" if m.lang == "en" else "מ׳"
            ep = _around(m, c, n["t"])
            others = [x for x in nav["nav"] if x["name"] != name]
            rest_ = (NW[m.lang]["other" if len(others) == 1 else "others"].format(list=", ".join(NW[m.lang]["upto"].format(name=iso(x["name"]), d=num(x["max"])) for x in others[:4])
                                                                                  + (" …" if len(others) > 4 else "")).rstrip(".")) if others else ""
            m.add(q["id"], "nav", head, [m.when(ep["t0"], ep["t1"], n["t"]), use, rest_[:1].lower() + rest_[1:]], w["nav_what"].format(o=iso(name), r=iso(nav["ref"])), n["times"] or q["peak"] / (c["level"] or 1.0),
                  ep["t0"], ep["t1"], n["t"], "%s %s" % (num(n["max"]), mm), c["signals"], stage="navigation", came=came, channel=c, against=nav["said"]["against"], object=name)


def _around(m: _Maker, c: Dict[str, Any], at: float) -> Dict[str, float]:
    """How long a solution was away around its farthest moment: over its usual level, or over half of that distance where the
    level itself is higher (an error that grew all the way has no quiet level: "for 0.1 s" of a drift of a minute)."""
    from svcore import gaps
    g, e = gaps.clock(m.t0, m.t1), c["e"]
    k = int(np.clip(np.searchsorted(g, at), 0, len(g) - 1))
    k = max(0, k - 3) + int(np.argmax(e[max(0, k - 3):k + 4]))
    over = e > min(c["level"], 0.5 * float(e[k]))
    slack = max(2, int(0.004 * len(g)))                   # a noisy sample back inside does not end it (svcore/gaps.episodes)
    a = b = last = k
    for i in range(k, -1, -1):
        if over[i]:
            a = last = i
        elif last - i > slack:
            break
    last = k
    for i in range(k, len(g)):
        if over[i]:
            b = last = i
        elif i - last > slack:
            break
    return {"t0": float(g[a]), "t1": float(g[b])}


def _bare(sig: str) -> str:
    from svcore.reportparts import bare
    return bare(sig)


def _standing(m: _Maker, chain: Dict) -> None:
    """An output that stood at the end of its range: how long and what share. Two that stood there together are one
    sentence (the two ailerons). One that eased up to it and rests is at its working point, not at a stop; at zero it is off."""
    w = m.w
    lim = float(chain["options"].get("satShare") or 2.0) / 100
    found: List[Dict[str, Any]] = []
    for stage in ("mixer", "actuators"):
        for el in (chain["stages"].get(stage) or {}).get("elements") or []:
            sat = next((v for c, v in el.get("why") or [] if c == "saturated"), None)
            ids = [i for i in el.get("ids") or [] if i.split("/", 1)[-1].endswith(str(el["element"]))] or (el.get("ids") or [])[-1:]
            if sat is None or not ids or not sat.get("v") or any(f["sid"] == ids[0] for f in found):
                continue
            raw = m.store.signal(ids[0])
            t, y = np.asarray(raw[0], dtype=np.float64), np.asarray(raw[1], dtype=np.float64)
            ok = np.isfinite(y)
            t, y = t[ok], y[ok]
            on = np.abs(y - float(sat["v"])) <= 0.002 * float(np.ptp(y))
            d = np.diff(np.r_[False, on, False].astype(np.int8))
            runs = [(a, b) for a, b in zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()) if t[min(b, len(t) - 1)] - t[a] >= 0.5 and a > 0 and b < len(t)]
            if not runs or not _arrives(y, [a for a, _b in runs]):
                continue
            found.append({"sid": ids[0], "name": ids[0].split("/", 1)[1], "v": float(sat["v"]), "edge": sat["edge"], "stage": stage,
                          "spans": [(float(t[a]), float(t[min(b, len(t) - 1)])) for a, b in runs]})
    used: set = set()
    for i, f in enumerate(found):
        if i in used:
            continue
        mates = [j for j in range(i, len(found)) if j not in used and _same(f["spans"], found[j]["spans"])]
        used.update(mates)
        both = [found[j] for j in mates]
        total = sum(b - a for a, b in f["spans"])
        a, b = max(f["spans"], key=lambda s: s[1] - s[0])
        u = unit_in(m.store, m.rid, f["name"])
        names = " · ".join(iso(_bare(x["name"])) for x in both)
        val = [_with(num(x["v"]), unit_in(m.store, m.rid, x["name"])) for x in both]
        end = all(_declared(m, x["name"], x["v"]) for x in both)
        head = (w["end1" if end else "stand1"].format(list=names, edge=w[f["edge"]], v=_with(num(f["v"]), u)) if len(both) == 1
                else w["end" if end else "stand"].format(list=", ".join("%s (\u2066%s\u2069)" % (iso(_bare(x["name"])), v) for x, v in zip(both, val))))
        share = total / m.long
        times = len(f["spans"])
        m.add("stand:" + f["name"], "stand", head,
              [w["for"].format(d=_dur(total)) + ", " + w["share"].format(p="%.0f" % (100 * share)) + " (%s)" % (w["span"] if times == 1 else w["longest"].format(s=w["span"])).format(a=_secs(a), b=_secs(b))],
              w[("end_what" if end else "stand_what") + ("s" if len(both) > 1 else "")].format(list=names, d=_dur(total), edge=w[f["edge"]]), share / lim, a, b, a, ", ".join(val), [x["name"] for x in both], stage=f["stage"], share=share, spans=f["spans"], usual=w["share"].format(p="%.0f" % (100 * share)))


def _declared(m: _Maker, name: str, v: float) -> bool:
    """Is a value the end of a range somebody DECLARED - the checks file beside the recording, or a limit the recording itself
    holds (`fin1_max`, `fin1_limit`)? The largest value a signal took is only that."""
    near = lambda lim: abs(abs(v) - abs(lim)) <= 0.01 * abs(lim) + 1e-9                               # noqa: E731
    run = m.store.get(m.rid).run
    base = re.sub(r"\s*\[.*", "", name).lower()
    base = re.sub(r"[_.](cmd|command|sp|setpoint|out|pos)$", "", base)
    for n in run.signals:
        if re.fullmatch(re.escape(base) + r"[_.]?(max|min|lim|limit|upper|lower)([_.]?(max|min))?", re.sub(r"\s*\[.*", "", n).lower()):
            y = np.asarray(m.store.signal(f"{m.rid}/{n}")[1], dtype=np.float64)
            y = y[np.isfinite(y)]
            if len(y) and near(float(np.median(y))):
                return True
    from app.checks import ChecksError, checks_file_for, load_checks
    path = checks_file_for(str(getattr(run, "file_path", "") or ""))
    try:
        items = load_checks(path) if path else []
    except ChecksError:                                  # (the requirements' own part says what is wrong with it)
        return False
    return any(isinstance(c, dict) and c.get("signal") == name and any(isinstance(c.get(k), (int, float)) and near(float(c[k])) for k in ("lo", "hi")) for c in items)


def _arrives(y: np.ndarray, starts: Sequence[int]) -> bool:
    """It came to the end of its range at the speed it was moving (a stop), not easing up to it (where it settled by itself)."""
    d = np.abs(np.diff(y))
    move = d[d > 1e-9 * max(1.0, float(np.max(np.abs(y))))]
    if not len(move):
        return False
    return float(np.median([np.max(d[max(0, a - 3):a], initial=0.0) for a in starts])) >= float(np.median(move))


def _same(a: Sequence[Tuple[float, float]], b: Sequence[Tuple[float, float]]) -> bool:
    if len(a) != len(b):
        return False
    return all(min(x[1], y[1]) - max(x[0], y[0]) >= 0.9 * max(x[1] - x[0], y[1] - y[0]) for x, y in zip(a, b))


def _elements(m: _Maker, chain: Dict) -> None:
    """What the chain found off that no departure over it says: a sensor's bias, a value outside its physical bounds, and any
    other element in its own words."""
    from app.reportparts_chain import why_text
    w = m.w
    said = {s for it in m.items for s in it["signals"]} | {it.get("object") for it in m.items}
    for stage, st in chain["stages"].items():
        if stage == "model":                             # coefficients of a file, not something the recording did: the chain's table
            continue
        for el in st.get("elements") or []:
            ids = [i.split("/", 1)[1] for i in el.get("ids") or [] if "/" in i]
            if el["status"] not in ("error", "limit") or el["element"] in said or set(ids[-1:]) & said or el["element"] == "waypoints":
                continue
            why = [(c, v) for c, v in el.get("why") or [] if c not in RESPONSE and c != "saturated"
                   and not (c.startswith("navOff") and any(it["kind"] == "nav" for it in m.items))]        # said beside the solution that went farthest
            if not why:
                continue
            c, v = why[0]
            label = iso(str(el.get("label") or el["element"]))
            if c == "bias":
                u = v.get("u") or ""
                m.add("bias:" + el["element"], "bias", w["bias"].format(s=label, v=_with(num(abs(v["v"])), u)), [w["bias_lim"].format(lim=_with(num(v["lim"]), u))], w["bias_what"].format(s=label),
                      abs(v["v"]) / (v["lim"] or 1.0), m.t0, m.t1, None, _with(num(abs(v["v"])), u), ids, stage=stage, share=1.0, usual=w["bias_lim"].format(lim=_with(num(v["lim"]), u)))
                continue
            if c == "gap":                               # samples missing: the recording's own holes say it (_holes)
                continue
            if c == "events":
                for kind in v["kinds"]:
                    _bound(m, el, kind, chain["options"])
                continue
            size = next((float(v[k]) for k in ("max", "peak", "d", "v", "rms") if isinstance(v.get(k), (int, float))), None)
            ref = next((float(v[k]) for k in ("n", "lim", "usual") if isinstance(v.get(k), (int, float)) and v[k]), None)
            t = next((float(v[k]) for k in ("t", "tPeak", "t0") if isinstance(v.get(k), (int, float))), None)
            times = v["k"] if isinstance(v.get("k"), (int, float)) and c.startswith("nav") else abs(size / ref) if size is not None and ref else 1.0
            t1 = float(v["t1"]) if isinstance(v.get("t1"), (int, float)) else None
            said_ = "%s: %s" % (label, why_text(c, v, m.lang))
            m.add("el:%s:%s" % (stage, el["element"]), "element", said_, [], said_.split(" - ")[0].split("; ")[0], times, float(v["t0"]) if t1 is not None and "t0" in v else t, t1, t,
                  "" if size is None else num(size), ids, stage=stage, aim=stage == "mission")      # the site's own points and distances: what it was sent to do


BOUNDS = {"alpha": ("alphaMin", "alphaMax"), "beta": (None, "betaMax"), "nz": ("nzMin", "nzMax"), "roll": (None, "rollMax"), "pitch": (None, "pitchMax")}


def _bound(m: _Maker, el: Dict, kind: str, o: Dict) -> None:
    """A state of the model outside its physical bound: which signal, how far, when."""
    w = m.w
    lo, hi = BOUNDS.get(kind, (None, None))
    top = o.get(hi) if hi else None
    low = (o.get(lo) if lo else -top if top is not None else None)
    head = str(el["element"])
    name = next((n for n in m.store.get(m.rid).run.signals if re.split(r"[./]", re.sub(r"\s*\[.*", "", n))[-1].lower() == kind and n.startswith(head)), None)
    if name is None or top is None or low is None:
        ev: Dict[str, Any] = next((e for e in el.get("events") or [] if e.get("kind") == kind), {})
        from app.reportparts_chain import EVENT
        words = EVENT.get(m.lang, EVENT["en"]).get(kind, kind)
        m.add("event:" + kind, "element", "%s: %s" % (iso(head), words), [m.when(ev.get("t0"), ev.get("t1"))], "%s: %s" % (iso(head), words), 1.0, ev.get("t0"), ev.get("t1"), stage="sixdof")
        return
    t, y = (np.asarray(v, dtype=np.float64) for v in m.store.signal(f"{m.rid}/{name}"))
    out = np.isfinite(y) & ((y > top) | (y < low))
    if not out.any():
        return
    i = int(np.argmax(np.where(out, np.maximum(y - top, low - y), -np.inf)))
    a = b = i
    while a > 0 and out[a - 1]:
        a -= 1
    while b < len(y) - 1 and out[b + 1]:
        b += 1
    u = unit_in(m.store, m.rid, name) or ("" if kind == "nz" else "deg")
    m.add("bound:" + name, "bound", w["bound"].format(s=iso(_bare(name)), v=_with(num(y[i]), u)),
          [m.when(float(t[a]), float(t[b]), float(t[i])), w["bound_lim"].format(lim="%s … %s" % (num(low), _with(num(top), u)))], w["bound_what"].format(s=iso(_bare(name))),
          abs(y[i] / (top if y[i] > 0 else low or 1.0)), float(t[a]), float(t[b]), float(t[i]), _with(num(y[i]), u), [name], stage="sixdof")


def _holes(m: _Maker) -> None:
    from app.run_gaps import _missing
    from svcore import gaps
    from app.run_nav import meanwhile
    w = m.w
    for c in _missing(m.store, m.rid, gaps.clock(m.t0, m.t1)):
        ep = max(c["episodes"], key=lambda q: q["t1"] - q["t0"])
        d = ep["t1"] - ep["t0"]
        m.add(c["id"], "missing", w["missing"].format(s=c["words"]["s"]), [m.when(ep["t0"], ep["t1"]), *meanwhile(m.nav, ep["t0"], ep["t1"], m.lang)], w["missing_what"].format(s=c["words"]["s"]),
              min(2.0, d / max(2.0, 0.01 * m.long)), ep["t0"], ep["t1"], ep["t0"], "%s %s" % (_dur(d), "s" if m.lang == "en" else "ש׳"), c["signals"], stage="sensors")


def _flags(m: _Maker) -> None:
    """The recording's own flags: a level lost and back, samples missing, a frozen sensor, a spike (svcore/overview.py)."""
    from app.run_line import W as LW, _lasted, _num, _time
    from app.validity import active_window
    from svcore import reportparts as rp
    w, lw = m.w, LW[m.lang]
    names = list(m.store.get(m.rid).run.signals)
    orders = {p["setpoint"][2:] for p in rp.setpoint_pairs([f"r/{n}" for n in names], {})}
    said = {s for it in m.items for s in it["signals"]}
    win = active_window(m.store, m.rid)
    per: Dict[Tuple[str, str], List[Dict]] = {}
    for f in m.store.overview(m.rid)["flags"]:
        if f["signal"] in orders or (f["signal"] and f["signal"] in said) or (win and not (f["b"] >= win["t0"] and f["a"] <= win["t1"])):
            continue                                     # a command's own pulse is what was asked for; a glitch before it worked is none
        per.setdefault((f["kind"], f["signal"]), []).append(f)
    for (kind, sig), fs in per.items():
        if kind == "spike":                              # one that stays inside what the signal does all the time around it is its own noise
            fs = [f for f in fs if _stands_out(m.store.signal(f"{m.rid}/{sig}"), f, 0.05 * m.long)]
            if not fs:
                continue
        f = max(fs, key=lambda q: q.get("score") or 0.0)
        u = unit_in(m.store, m.rid, sig) if sig else ""
        d = f["b"] - f["a"]
        times = d / (0.05 * m.long) if kind in ("stuck", "saturated") else d / max(2.0, 0.01 * m.long) if kind == "gap" else float(f.get("score") or 1.0) / 8.0
        if kind == "stuck" and f.get("end") and not f.get("period"):
            head, more = w["frozen"].format(s=iso(_bare(sig)), v=_with(_num(f["value"]), u)), [m.when(f["a"], f["b"])]
        else:
            text = lw["repeats" if f.get("period") else kind].format(sig=iso(_bare(sig)), l=_num(f.get("level") or 0.0), v=_num(f.get("value") or 0.0), u=" " + u if u else "", d=_lasted(d, lw), t=_time(f["a"], lw), edge=w[f.get("edge") or "max"])
            head, _sep, tail = text.rpartition(", ")
            more = [tail]
            if not head:
                head, more = text, []
        size = _with(_num(f.get("value") or 0.0), u) if kind != "gap" else "%s %s" % (_dur(d), "s" if m.lang == "en" else "ש׳")
        m.add("%s:%s" % (kind, sig), kind, head, more, w[kind + "_what"].format(s=iso(_bare(sig)), edge=w[f.get("edge") or "max"]), times, f["a"], f["b"], f["a"], size, [sig] if sig else [], stage="recording")


def _stands_out(series: Sequence[Any], f: Dict[str, Any], near: float) -> bool:
    """Is a spike's value beyond what the signal takes around it, itself left out? (On a vibration every sample is a jump.)"""
    t, y = np.asarray(series[0], dtype=np.float64), np.asarray(series[1], dtype=np.float64)
    beside = np.isfinite(y) & (np.abs(t - f["a"]) <= near) & ~((t >= f["a"] - 1e-9) & (t <= f["b"] + 1e-9))
    if beside.sum() < 20 or f.get("value") is None:
        return True
    lo, hi = np.percentile(y[beside], [0.5, 99.5])
    return bool(f["value"] > hi + 0.25 * (hi - lo) or f["value"] < lo - 0.25 * (hi - lo))


# said by another item, or not a departure at all
SKIP = ("nonFinite", "tracking", "stepNoSettle", "stepResponse", "noRelation", "oscillationMore", "notJudged", "logWarnings")


def _checks(m: _Maker) -> None:
    from app.reportparts_health import findings, sentence
    from svcore import reportparts as rp
    said = {s for it in m.items for s in it["signals"]}
    loops = {p[k][2:] for p in rp.setpoint_pairs([f"r/{n}" for n in m.store.get(m.rid).run.signals], {}) for k in ("setpoint", "measured")}
    for f in findings(m.store, m.rid)["findings"]:
        if f["level"] not in ("error", "warning") or f["code"] in SKIP:
            continue
        sigs = [s for s in f.get("signals") or [] if s]
        if f["code"] == "oscillation" and set(sigs) <= loops:      # a swing that was commanded, and its answer: judged against each other
            continue
        if sigs and set(sigs) & said and f["level"] != "error":
            continue
        v = f.get("vals") or {}
        size = next((float(v[k]) for k in ("max", "worst", "pct") if isinstance(v.get(k), (int, float))), None)
        lim = next((float(v[k]) for k in ("warn", "lim", "limit") if isinstance(v.get(k), (int, float)) and v[k]), None)
        times = (size / lim if size is not None and lim else 1.0) * (3.0 if f["level"] == "error" else 1.0)
        sp = [s for s in f.get("spans") or [] if len(s) == 2]
        t = f.get("t") if f.get("t") is not None else sp[0][0] if sp else None
        a, b = (sp[0][0], sp[0][1]) if sp else (t, t)
        text = sentence(f, m.lang)
        m.add("check:%s:%s" % (f["code"], ",".join(sigs)), "check", text, [m.when(None, None, t) if t is not None else ""], text, times, a, b, t, "" if size is None else num(size), sigs, stage="recording",
              # a swing that goes on all along is how the signal is, not a departure from it: said last
              share=0.0, level="info" if f["code"] == "oscillation" else f["level"])


def _moment(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Departures over the same stretch are one moment: the heaviest leads, the others are named with it (a copter's roll,
    pitch and rates in one shake). An aim of the run is always its own."""
    out: List[Dict[str, Any]] = []
    for it in items:
        mate = None
        # (samples missing are not a departure's size: what they came with says so itself - run_gaps.during)
        if not it["aim"] and it["t0"] is not None and it["kind"] != "missing":
            for q in out:
                if q["aim"] or q["t0"] is None or q["kind"] == "missing":
                    continue
                both = min(it["t1"], q["t1"]) - max(it["t0"], q["t0"])
                least = min(it["t1"] - it["t0"], q["t1"] - q["t0"])
                most = max(it["t1"] - it["t0"], q["t1"] - q["t0"])
                if both >= 0 and (both >= 0.5 * most or (least <= 2.0 and both >= 0.5 * least and most <= 20.0)):
                    mate = q
                    break
        if mate is not None:
            if not set(it["signals"]) & {n for q in [mate] + mate["with"] for n in q["signals"]}:      # a second reading of the same signal says nothing new
                mate["with"].append(it)
        else:
            out.append({**it, "with": []})
    return out


def _big(q: Dict[str, Any]) -> float:
    """Of one departure in several runs, how large each was: by its own size - what it says - else by its weight."""
    got = re.match(r"-?\d+(\.\d+)?", q["size"] or "")
    return abs(float(got[0])) if got else q["weight"]


def across(lists: Sequence[Tuple[str, List[Dict[str, Any]]]]) -> List[Dict[str, Any]]:
    """The departures of several runs as ONE list: the same thing in many of them is one item - its worst run's, with `runs`
    (how many it was in, also where another led that moment) and `run` (the worst). The same tiers as for one run; inside a tier an
    aim missed in the most runs, then the weights added over the runs - what is heavy in one can lead what is slight in all."""
    seen: Dict[str, set] = {}
    total: Dict[str, float] = {}
    best: Dict[str, Tuple[str, Dict[str, Any]]] = {}
    for run, items in lists:
        for q in items:
            for x in [q] + q["with"]:
                seen.setdefault(x["id"], set()).add(run)
                total[x["id"]] = total.get(x["id"], 0.0) + x["weight"]
            if q["id"] not in best or _big(q) > _big(best[q["id"]][1]):
                best[q["id"]] = (run, q)
    out = [{**q, "run": run, "runs": len(seen[k]), "of": len(lists), "weight": total[k]} for k, (run, q) in best.items()]
    return sorted(out, key=lambda q: (q["tier"], -q["runs"] if q["aim"] else 0, -q["weight"]))


def text_of(it: Dict[str, Any], lang: str = "en", bold: bool = True, more: bool = True) -> str:
    """One departure as a sentence: what, how far, when and for how long, against what."""
    w = W.get(lang, W["en"])
    head = it["head"]
    out = "**%s**" % head if bold else head
    if it.get("of", 1) > 1:
        out += ", " + w["runs" if it["runs"] > 1 else "runs1"].format(k=it["runs"], n=it["of"], run=iso(it["run"]))
    rest = [x for x in it["more"] if x]
    if rest and more:
        out += ", " + rest[0] + (w["in"].format(p=iso(it["mode"])) if it.get("mode") else "") + ("; " + "; ".join(rest[1:]) if len(rest) > 1 else "")
    out += "."
    if more and it.get("with"):
        names = [q["what"] for q in it["with"]]
        out += " " + w["with"].format(list=", ".join(names[:4]) + (" …" if len(names) > 4 else ""))
    return unit_off(out.replace("….", "…"))


def short_of(it: Dict[str, Any], lang: str = "en") -> str:
    """One departure as one short line: what, how far, when, in which mode; no full stop."""
    from app.run_line import W as LW, with_them
    w = W.get(lang, W["en"])
    them = list(dict.fromkeys(_bare(q["signals"][-1]) for q in it.get("with") or [] if q["signals"]))
    return unit_off(it["head"] + (", " + it["more"][0].split(", ")[0] if it["more"] else "") + with_them(them, LW.get(lang, LW["en"]))
                    + (w["in"].format(p=iso(it["mode"])) if it.get("mode") and it["more"] else ""))


def unchecked(short: str, said: Optional[Dict[str, Any]], lang: str = "en") -> str:
    """The short line of a recording whose position had nothing to be compared with says so: it reads as checked otherwise."""
    if not said or said["checked"]:
        return short
    return (short + ". " if short else "") + W.get(lang, W["en"])["unchecked"]


def departures(store, rid: str, lang: str = "en", chain: Optional[Dict] = None) -> Dict[str, Any]:
    """{items: every departure of the recording, in order (each with what was off `with` it), end: how near the target
    the run came, a sentence or "", against: what the navigation was compared with, or that its error was not checked}."""
    m = _Maker(store, rid, lang)
    if chain is None:
        from app.reportparts import _chain_files
        from app.reportparts_chain import run_chain
        from app.sites import has_site
        try:
            # (a site beside it, or a structure placed on the map, is judged with one position and no other stage)
            chain = run_chain(store, rid, None, m.lang) if _chain_files(store, [rid]) or has_site(store, rid) else None      # a bench of two signals has none: not read twice
        except Exception:
            log.warning("the chain of the recording could not be read", exc_info=True)
    steps: List[Tuple[Any, Any]] = ([(_aims, chain)] if chain else []) + [(_gaps, None)] + ([(_standing, chain)] if chain else []) + [(_holes, None)] + ([(_elements, chain)] if chain else []) + [(_flags, None), (_checks, None)]
    for step, arg in steps:
        try:
            step(m, arg) if arg is not None else step(m)    
        except Exception:                                # one source that cannot read this recording does not silence the others
            log.warning("departures: %s", step.__name__, exc_info=True)
    from app.tiers import order
    items = order(m, m.items, _moment)
    for i, q in enumerate(items):
        q["n"] = i + 1
    end = ""
    e = ((chain or {}).get("answer") or {}).get("end")
    if e:
        end = m.w["end_closing" if e["closing"] else "end_passed"].format(d="%.0f" % e["d"] if e["d"] >= 10 else num(e["d"]), t=_secs(e["t"]))
    from app.run_nav import navigation
    try:
        nav = navigation(store, rid, m.lang)
    except Exception:
        nav = None
    return {"items": items, "end": end, "against": nav["said"]["against"] if nav else "", "navSaid": nav["said"] if nav else None}


def front(store, rid: str, lang: str = "en", chain: Optional[Dict] = None) -> Dict[str, Any]:
    """The first screen's sentences as plain text, for the line over the app's map: {end, lines (three at most, the heaviest
    first), short (the first alone, "" when nothing stands out), against} - the same list the report opens with."""
    d = departures(store, rid, lang, chain)
    plain = lambda s: unit_off(s.replace("**", ""))                                                   # noqa: E731
    lines = [plain(text_of(q, lang)) for q in d["items"][:3]]
    first = d["items"][0] if d["items"] else None
    short = unchecked(short_of(first, lang) if first else "", d["navSaid"], lang)
    from app.departure_marks import first as mark
    return {"mark": mark(store, rid, d["items"]), "end": plain(d["end"]), "lines": lines, "more": max(0, len(d["items"]) - 3), "short": short, "against": d["against"]}
