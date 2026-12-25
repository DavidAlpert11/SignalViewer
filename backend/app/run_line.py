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
           "froze": "{sig} stopped changing at {t} and held {v}{u} to the end, {d}", "repeats": "{sig} repeats the same few values again and again from {t}, for {d}",
           "with1": ", and {b} with it", "with2": ", and {b} and {c} with it", "withN": ", and {b} and {n} more signals with it", "also": "Also: {list}.", "and_more": "; {n} more",
           "holds": "It also holds: {list}.", "level": "{sig} went from {l} to {v}{u} at {t} and stayed there", "units": "{sig} ({ua}) and {b} ({ub}) are one quantity in two units",
           "spike": "{sig} jumped to {v}{u} and back, at {t}", "saturated": "{sig} stood at its limit {v}{u} for {d}, from {t}",
           "in": ", in {p}", "none": "Nothing stands out", "else": "Nothing else stands out", "more": "{n} more findings.", "more1": "One more finding.",
           "looked": "Looked at {k} of {n} signals for gaps, spikes, short drops, frozen values, a level that changed and stayed, oscillation, one quantity in two units and commands not followed.",
           "not": " Not looked for: a slow drift, a wrong scale, a smooth line that stops.", "at": "at {t}", "s": "{t} s", "clock": "{t}", "d": "{d} s", "d1": "1 s", "ms": "{m} min {s} s", "m0": "{m} min"},
    "he": {"dip": "{sig} עבר מ־{l} ל־{v}{u} למשך {d} וחזר, ב{t}", "gap": "אין דגימות במשך {d}, מ{t}", "stuck": "{sig} נשאר על {v}{u} במשך {d}, מ{t}",
           "froze": "{sig} הפסיק להשתנות ב{t} ונשאר על {v}{u} עד הסוף, {d}", "repeats": "{sig} חוזר שוב ושוב על אותם ערכים מ{t}, במשך {d}",
           "with1": ", ויחד איתו {b}", "with2": ", ויחד איתו {b} ו־{c}", "withN": ", ויחד איתו {b} ועוד {n} סיגנלים", "also": "ועוד: {list}.", "and_more": "; ועוד {n}",
           "holds": "יש בו גם: {list}.", "level": "{sig} עבר מ־{l} ל־{v}{u} ב{t} ונשאר שם", "units": "{sig} ({ua}) ו־{b} ({ub}) הם אותו גודל בשתי יחידות",
           "spike": "{sig} קפץ ל־{v}{u} וחזר, ב{t}", "saturated": "{sig} עמד בגבול שלו, {v}{u}, במשך {d}, מ{t}",
           "in": ", בזמן {p}", "none": "שום דבר לא בולט", "else": "שום דבר אחר לא בולט", "more": "עוד {n} ממצאים.", "more1": "עוד ממצא אחד.",
           "looked": "נבדקו {k} מתוך {n} סיגנלים: פערים, קפיצות, צניחות קצרות, ערכים קפואים, רמה שהשתנתה ונשארה, תנודה, גודל אחד בשתי יחידות ופקודות שלא בוצעו.",
           "not": " לא נבדקו: סחיפה איטית, קנה מידה שגוי, קו חלק שנעצר.", "at": "ב{t}", "s": "שנייה {t}", "clock": "־{t}", "d": "{d} שניות", "d1": "שנייה אחת", "ms": "{m} דק׳ {s} שנ׳", "m0": "{m} דק׳"}}
CLOCK = (946684800.0, 4102444800.0)


def _num(v: float) -> str:
    return ("%.3g" % v) if 0.001 <= abs(v) < 100 else ("%.0f" % v) if abs(v) < 1e5 else "%.0f" % v


def _time(t: float, w: Dict[str, str]) -> str:
    if CLOCK[0] <= t < CLOCK[1]:
        return w["clock"].format(t=datetime.fromtimestamp(t, timezone.utc).strftime("%H:%M:%S"))
    return w["s"].format(t=("%.1f" % t).rstrip("0").rstrip("."))


def _lasted(d: float, w: Dict[str, str]) -> str:
    if d >= 120:                                         # "8 min 20 s", not "500 s"
        m, s = divmod(int(round(d)), 60)
        return w["ms" if s and m < 60 else "m0"].format(m=m, s=s)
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


SAID = 3                     # findings after the first that are said in words


def _of_flag(store, rid: str, f: Dict[str, Any], w: Dict[str, str]) -> str:
    shown = store.unit_shown("%s/%s" % (rid, f["signal"]))
    unit = " %s" % shown if shown else ""
    kind = "repeats" if f.get("period") else "froze" if f["kind"] == "stuck" and f.get("end") else f["kind"]
    out = w[kind].format(sig=_iso(f["signal"]), l=_num(f.get("level") or 0.0), v=_num(f.get("value") or 0.0), u=unit, d=_lasted(f["b"] - f["a"], w), t=_time(f["a"], w))
    return out + _with(f.get("with") or [], w)


def _with(more: List[str], w: Dict[str, str]) -> str:
    """The other signals of one event: ", and Flow with it"."""
    if not more:
        return ""
    return w["with1" if len(more) == 1 else "with2" if len(more) == 2 else "withN"].format(b=_iso(more[0]), c=_iso(more[1]) if len(more) > 1 else "", n=len(more) - 1)


def _said(store, rid: str, ov: Dict[str, Any], it: Dict[str, Any], lang: str, phase: bool = True) -> str:
    """One finding as a sentence, with when and - when asked - in which phase of the recording."""
    from app.reportparts_health import sentence
    w = W.get(lang, W["en"])
    at = it.get("t") if it.get("t") is not None else it["t0"]
    if "said" in it:
        head = it["said"]
    elif "flag" in it:
        head = _of_flag(store, rid, it["flag"], w)
    else:
        head = sentence(it["found"], lang)
        if at is not None:
            head += ", " + w["at"].format(t=_time(at, w))
        head += _with(it.get("with") or [], w)
    during = next((p.get("label") or p.get("name") for p in ov["phases"] if at is not None and p["a"] <= at < p["b"]), None) if phase else None
    return head + (w["in"].format(p=_iso(str(during))) if during else "")


def _notes(store, rid: str, ov: Dict[str, Any], w: Dict[str, str]) -> List[Dict[str, Any]]:
    """NC-3: what the recording holds that is no fault: [{text, t0, signal}] - changes of level at one moment together."""
    out: List[Dict[str, Any]] = []
    for x in ov.get("notes") or []:
        shown = store.unit_shown("%s/%s" % (rid, x["signal"]))
        unit = " %s" % shown if shown else ""
        if x["kind"] == "units":
            out.append({"text": w["units"].format(sig=_iso(x["signal"]), b=_iso(x["other"]), ua=x["unitA"], ub=x["unitB"]), "t0": None, "signal": x["signal"], "kind": "units"})
            continue
        near = next((o for o in out if o["kind"] == "level" and abs(o["t0"] - x["a"]) <= 0.01 * (ov["end"] - ov["start"])), None)
        if near:
            near["with"].append(x["signal"])
            continue
        out.append({"text": w["level"].format(sig=_iso(x["signal"]), l=_num(x["before"]), v=_num(x["after"]), u=unit, t=_time(x["a"], w)), "t0": x["a"], "signal": x["signal"], "kind": "level", "with": []})
    for o in out:
        o["text"] += _with(o.pop("with", []), w)
    return out


def _found(store, rid: str, lang: str = "en") -> Dict[str, Any]:
    """{head, lead, t0, t1, signal, n (all the findings), looked, signals}: head None never - "nothing stands out" is said
    with what was looked at."""
    from app.reportparts_health import findings
    w = W.get(lang, W["en"])
    lr = store.get(rid)
    ov = store.overview(rid)
    orders = {p["setpoint"][2:] for p in rp.setpoint_pairs([f"r/{n}" for n in lr.run.signals], {})}
    items: List[Tuple[float, float, Dict[str, Any]]] = []
    events: Dict[int, Dict[str, Any]] = {}
    for f in sorted(ov["flags"], key=lambda f: -float(f.get("score") or 0.0)):
        if f["signal"] in orders:                         # a command's own pulse is what was asked for
            continue
        if f.get("event") in events:                      # NC-7: several signals at one moment are one event, said once
            events[f["event"]]["with"].append(f["signal"])
            continue
        f = {**f, "with": []}
        events[f.get("event", -1 - len(events))] = f
        items.append((WEIGHT.get(f["kind"], 1.0), float(f.get("score") or 0.0), {"flag": f, "t0": f["a"], "t1": f["b"], "signal": f["signal"]}))
    for h in findings(store, rid)["findings"]:
        if h["level"] not in FOUND:
            continue
        spans = h.get("spans") or []
        t0 = h["t"] if h.get("t") is not None else spans[0][0] if spans else None
        sig = (h.get("signals") or [None])[0]
        if h["code"] == "nonFinite" and sig:              # the columns of one lost message: one event, as the flags'
            same = next((it for _z, _y, it in items if it.get("key") == (t0, h["vals"].get("n"))), None)
            if same:
                same["with"].append(sig)
                continue
        size = SOFT[h["code"]] if h["code"] in SOFT else FOUND[h["level"]]
        items.append((size, 0.0, {"found": h, "t0": spans[0][0] if spans else t0, "t1": spans[0][1] if spans else t0, "signal": sig, "t": t0, "with": [],
                                 "key": (t0, h["vals"].get("n")) if h["code"] == "nonFinite" else None}))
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
        if not any(it["signal"] and it["signal"] in [k["signal"], *k.get("flag", k).get("with", [])] and k["t0"] is not None and it["t0"] is not None
                   and it["t0"] <= (k["t1"] or k["t0"]) + 1 and (it["t1"] or it["t0"]) >= k["t0"] - 1 for k in kept):
            kept.append(it)
    n_num = sum(1 for s in lr.run.signals.values() if not s.labels)
    looked = w["looked"].format(k=min(ov["scanned"], n_num), n=n_num) + w["not"]
    notes = _notes(store, rid, ov, w)
    holds = w["holds"].format(list="; ".join(x["text"] for x in notes)) if notes else ""
    out: Dict[str, Any] = {"n": len(kept), "notes": notes, "signals": n_num, "looked": looked, "t0": None, "t1": None, "signal": None}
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
        return {**out, "head": w["none"] + ".", "lead": said + (holds + " " if notes else "") + looked, "brief": (said + holds).strip(), "short": ""}
    top = kept[0]
    head = _said(store, rid, ov, top, lang)
    # NC-3: the others are said, not counted: "One more finding." told nobody that a sensor had frozen
    others = [_said(store, rid, ov, it, lang, phase=False).split("; ")[0].rstrip(".") for it in kept[1:1 + SAID]]
    rest = len(kept) - 1
    lead = w["also"].format(list="; ".join(others) + (w["and_more"].format(n=rest - SAID) if rest > SAID else "")) + " " if rest else ""
    if notes:
        lead += holds + " "
    short = head.split("; ")[0].rstrip(".")
    return {**out, "head": head + ".", "lead": lead + said + looked, "brief": (lead + said).strip(), "t0": top["t0"], "t1": top["t1"], "signal": top["signal"], "short": short}
