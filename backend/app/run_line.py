"""WA-8: the one line over ANY recording - what stands out in it most, where, and how many other findings there are - from the
checks every file gets by itself: its health findings or the automatic ones (reportparts_health.findings) and the
recording's own flags (svcore/overview.py). Nothing here is about one scenario: the kinds, their order and their words.
The report's opening and the screen read the same line. A finding, never a verdict; and what was looked at is said."""
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from svcore import reportparts as rp

log = logging.getLogger(__name__)

# the stronger first: what a log's own check calls an error, a level lost and regained, no samples, a frozen sensor...
WEIGHT = {"dip": 55.0, "gap": 50.0, "stuck": 45.0, "spike": 40.0, "saturated": 25.0}
FOUND = {"error": 100.0, "warning": 60.0}
SOFT = {"noRelation": 10.0, "oscillation": 30.0, "oscillationMore": 5.0, "nonFinite": 42.0, "tracking": 48.0, "stepNoSettle": 35.0, "stepResponse": 35.0,
        "notJudged": 1.0}
W: Dict[str, Dict[str, str]] = {
    "en": {"dip": "{sig} went from {l} to {v}{u} for {d} and came back, at {t}", "gap": "No samples for {d}, from {t}", "stuck": "{sig} held {v}{u} for {d}, from {t}",
           "spike": "{sig} jumped to {v}{u} and back, at {t}", "saturated": "{sig} stood at its limit {v}{u} for {d}, from {t}",
           "in": ", in {p}", "none": "Nothing stands out", "else": "Nothing else stands out", "more": "{n} more findings.", "more1": "One more finding.",
           "looked": "Looked at {k} of {n} signals for gaps, spikes, short drops, frozen values, oscillation and commands not followed.",
           "not": " Not looked for: a slow drift, a wrong unit or scale.", "at": "at {t}", "s": "{t} s", "clock": "{t}", "d": "{d} s", "d1": "1 s"},
    "he": {"dip": "{sig} עבר מ־{l} ל־{v}{u} למשך {d} וחזר, ב{t}", "gap": "אין דגימות במשך {d}, מ{t}", "stuck": "{sig} נשאר על {v}{u} במשך {d}, מ{t}",
           "spike": "{sig} קפץ ל־{v}{u} וחזר, ב{t}", "saturated": "{sig} עמד בגבול שלו, {v}{u}, במשך {d}, מ{t}",
           "in": ", בזמן {p}", "none": "שום דבר לא בולט", "else": "שום דבר אחר לא בולט", "more": "עוד {n} ממצאים.", "more1": "עוד ממצא אחד.",
           "looked": "נבדקו {k} מתוך {n} סיגנלים: פערים, קפיצות, צניחות קצרות, ערכים קפואים, תנודה ופקודות שלא בוצעו.",
           "not": " לא נבדקו: סחיפה איטית, יחידה או קנה מידה שגויים.", "at": "ב{t}", "s": "שנייה {t}", "clock": "־{t}", "d": "{d} שניות", "d1": "שנייה אחת"}}
CLOCK = (946684800.0, 4102444800.0)


def _num(v: float) -> str:
    return ("%.3g" % v) if 0.001 <= abs(v) < 100 else ("%.0f" % v) if abs(v) < 1e5 else "%.0f" % v


def _time(t: float, w: Dict[str, str]) -> str:
    if CLOCK[0] <= t < CLOCK[1]:
        return w["clock"].format(t=datetime.fromtimestamp(t, timezone.utc).strftime("%H:%M:%S"))
    return w["s"].format(t=("%.1f" % t).rstrip("0").rstrip("."))


def _lasted(d: float, w: Dict[str, str]) -> str:
    v = _num(round(d, 1 if d >= 1 else 2))
    return w["d1"] if v == "1" else w["d"].format(d=v)


def _iso(s: str) -> str:
    return "\u2068%s\u2069" % s


def line(store, rid: str, lang: str = "en") -> Dict[str, Any]:
    """The line of `_found` with the navigation in it, where the recording has one: what it was compared with is always said,
    and a gap that stands out - or nothing to compare it with, where nothing else stands out - is the first word. `nav`:
    {ref, kind, choices, against, said} for the page's *Compared with*. `short`: the largest finding alone, "" when nothing
    was found - what a person who wants one short line reads."""
    from app import run_nav
    out = _found(store, rid, lang)
    try:
        a = run_nav.navigation(store, rid, lang)
    except Exception:                                    # the line stands without it
        log.warning("the navigation of the recording could not be read", exc_info=True)
        a = None
    if not a:
        return out
    q = a["said"]
    w = W.get(lang, W["en"])
    out["nav"] = {k: a[k] for k in ("ref", "kind", "choices")} | {"said": q}
    if q["head"] and (q["leads"] or not out["n"] and not out.get("tied")):
        rest = "" if not out["n"] and not out.get("tied") else out["head"] + " "
        more = out["lead"][:-len(out["looked"])].strip() if out["lead"].endswith(out["looked"]) else ""
        brief = " ".join(x for x in (q["lead"], q["against"], rest.strip(), more) if x)
        top = (a.get("nav") or [a.get("together")])[0] if a["nav"] or a.get("together") else a.get("jump")
        at = top["t"] if top else None
        return {**out, "head": q["head"], "brief": brief, "lead": brief + " " + (w["else"] + ". " if not rest else "") + out["looked"], "n": out["n"] + int(q["leads"]), "short": q["short"] or out["short"],
                "t0": at, "t1": at, "signal": None}
    said = " ".join(x for x in (q["head"], q["lead"], q["against"]) if x)
    return {**out, "brief": (out["brief"] + " " + said).strip(), "lead": (out["lead"][:-len(out["looked"])] + said + " " + out["looked"]).strip()}


def _found(store, rid: str, lang: str = "en") -> Dict[str, Any]:
    """{head, lead, t0, t1, signal, n (all the findings), looked, signals}: head None never - "nothing stands out" is said
    with what was looked at."""
    from app.reportparts_health import findings, sentence
    w = W.get(lang, W["en"])
    lr = store.get(rid)
    ov = store.overview(rid)
    orders = {p["setpoint"][2:] for p in rp.setpoint_pairs([f"r/{n}" for n in lr.run.signals], {})}
    items: List[Tuple[float, float, Dict[str, Any]]] = []
    for f in ov["flags"]:
        if f["signal"] in orders:                         # a command's own pulse is what was asked for
            continue
        items.append((WEIGHT.get(f["kind"], 1.0), float(f.get("score") or 0.0), {"flag": f, "t0": f["a"], "t1": f["b"], "signal": f["signal"]}))
    for h in findings(store, rid)["findings"]:
        if h["level"] not in FOUND:
            continue
        spans = h.get("spans") or []
        t0 = h["t"] if h.get("t") is not None else spans[0][0] if spans else None
        size = SOFT[h["code"]] if h["code"] in SOFT else FOUND[h["level"]]
        items.append((size, 0.0, {"found": h, "t0": spans[0][0] if spans else t0, "t1": spans[0][1] if spans else t0, "signal": (h.get("signals") or [None])[0], "t": t0}))
    from app.sites import has_site
    if has_site(store, rid):                             # INS-L: judged against the site beside it, or placed on the map
        from app.reportparts_chain import run_chain
        for e in (run_chain(store, rid, None, lang)["stages"].get("mission") or {}).get("elements") or []:
            if e["status"] in ("error", "limit"):
                at = (e.get("numbers") or {}).get("t")
                items.append((95.0 if e["status"] == "error" else 70.0, 0.0, {"said": e["text"], "t0": at, "t1": at, "signal": None, "t": at}))
    items.sort(key=lambda x: (-x[0], -x[1]))
    kept: List[Dict[str, Any]] = []
    for _w, _s, it in items:                              # a signal's findings at one moment are one finding
        if not any(k["signal"] == it["signal"] and it["signal"] and k["t0"] is not None and it["t0"] is not None
                   and it["t0"] <= (k["t1"] or k["t0"]) + 1 and (it["t1"] or it["t0"]) >= k["t0"] - 1 for k in kept):
            kept.append(it)
    n_num = sum(1 for s in lr.run.signals.values() if not s.labels)
    looked = w["looked"].format(k=min(ov["scanned"], n_num), n=n_num) + w["not"]
    out: Dict[str, Any] = {"n": len(kept), "signals": n_num, "looked": looked, "t0": None, "t1": None, "signal": None}
    # WA-10: one gap that keeps following another says more than the largest one alone - it leads the line
    from app.run_gaps import run_gaps
    tied = run_gaps(store, rid, lang)
    if tied["head"]:
        first = tied["links"][0] if not tied["chain"] else next(q for q in tied["links"] if q["a"] == tied["chain"][0] and q["b"] == tied["chain"][1])
        src = next(c for c in tied["gaps"] if c["id"] == first["a"])
        e = next((x for x in reversed(src["episodes"]) if x["t0"] <= first["t"][0] + 1e-6), src["episodes"][0])
        more = (w["more1"] if len(kept) == 1 else w["more"].format(n=len(kept))) + " " if kept else ""
        return {**out, "head": tied["head"], "lead": tied["lead"] + " " + more + looked, "brief": tied["lead"] + (" " + more).rstrip(), "t0": e["t0"], "t1": max(e["t1"], first["t"][0]),
                "signal": (src["signals"] or [None])[-1], "tied": True, "short": tied["head"].rstrip(".")}
    from app.run_gaps import reason                      # WA-12: the largest gap, and what came and went with it
    why = reason(store, rid, lang)
    said = ""
    if why:
        said = "%s: %s " % (why["text"][0].upper() + why["text"][1:], why["said"])
        out["why"] = why
    if not kept:
        return {**out, "head": w["none"] + ".", "lead": said + looked, "brief": said.strip(), "short": ""}
    top = kept[0]
    at = top.get("t") if top.get("t") is not None else top["t0"]
    phase: Optional[str] = next((p.get("label") or p.get("name") for p in ov["phases"] if at is not None and p["a"] <= at < p["b"]), None)
    if "said" in top:
        head = top["said"]
    elif "flag" in top:
        f = top["flag"]
        sg = lr.run.signals.get(f["signal"])
        unit = " %s" % sg.unit if sg is not None and sg.unit else ""
        head = w[f["kind"]].format(sig=_iso(f["signal"]), l=_num(f.get("level") or 0.0), v=_num(f.get("value") or 0.0), u=unit,
                                   d=_lasted(f["b"] - f["a"], w), t=_time(f["a"], w))
    else:
        head = sentence(top["found"], lang)
        if at is not None:
            head += ", " + w["at"].format(t=_time(at, w))
    if phase:
        head += w["in"].format(p=_iso(str(phase)))
    rest = len(kept) - 1
    short = head.split("; ")[0].rstrip(".")
    lead = (w["more1"] if rest == 1 else w["more"].format(n=rest)) + " " if rest else ""
    return {**out, "head": head + ".", "lead": lead + said + looked, "brief": (lead + said).strip(), "t0": top["t0"], "t1": top["t1"], "signal": top["signal"], "short": short}
