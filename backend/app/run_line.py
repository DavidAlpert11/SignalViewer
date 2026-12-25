"""WA-8: the one line over ANY recording - what stands out in it most, where, and how many other findings there are - from the
departures of the recording (app/departures.py: one list, one order of weight, the same sentences the report opens with).
Nothing here is about one scenario. A finding, never a verdict; and what was looked at is said."""
import logging
from typing import Any, Dict

from svcore.time_axis import CLOCK, say_moment

log = logging.getLogger(__name__)

W: Dict[str, Dict[str, str]] = {
    "en": {"dip": "{sig} went from {l} to {v}{u} for {d} and came back, at {t}", "gap": "No samples for {d}, from {t}", "stuck": "{sig} held {v}{u} for {d}, from {t}",
           "spike": "{sig} jumped to {v}{u} and back, at {t}", "saturated": "{sig} stood flat at {v}{u}, the end of its own range, for {d}, from {t}",
           "in": ", in {p}", "none": "Nothing stands out", "else": "Nothing else stands out", "more": "{n} more findings.", "more1": "One more finding.",
           "looked": "Looked at {k} of {n} signals for gaps, spikes, short drops, frozen values, oscillation and commands not followed.",
           "not": " Not looked for: a slow drift, a wrong unit or scale.", "at": "at {t}", "s": "{t} s", "clock": "{t}", "d": "{d} s", "d1": "1 s"},
    "he": {"dip": "{sig} עבר מ־{l} ל־{v}{u} למשך {d} וחזר, ב{t}", "gap": "אין דגימות במשך {d}, מ{t}", "stuck": "{sig} נשאר על {v}{u} במשך {d}, מ{t}",
           "spike": "{sig} קפץ ל־{v}{u} וחזר, ב{t}", "saturated": "{sig} עמד שטוח על {v}{u}, קצה התחום של עצמו, במשך {d}, מ{t}",
           "in": ", בזמן {p}", "none": "שום דבר לא בולט", "else": "שום דבר אחר לא בולט", "more": "עוד {n} ממצאים.", "more1": "עוד ממצא אחד.",
           "looked": "נבדקו {k} מתוך {n} סיגנלים: פערים, קפיצות, צניחות קצרות, ערכים קפואים, תנודה ופקודות שלא בוצעו.",
           "not": " לא נבדקו: סחיפה איטית, יחידה או קנה מידה שגויים.", "at": "ב{t}", "s": "שנייה {t}", "clock": "־{t}", "d": "{d} שניות", "d1": "שנייה אחת"}}


def _num(v: float) -> str:
    return ("%.3g" % v) if 0.001 <= abs(v) < 100 else ("%.0f" % v) if abs(v) < 1e5 else "%.0f" % v


def _time(t: float, w: Dict[str, str]) -> str:
    if CLOCK[0] <= t < CLOCK[1]:
        return w["clock"].format(t=say_moment(t))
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
    from app.departures import departures, short_of, text_of
    w = W.get(lang, W["en"])
    lr = store.get(rid)
    ov = store.overview(rid)
    kept = [q for q in departures(store, rid, lang)["items"] if q["kind"] != "nav"]        # (the navigation's own sentence: `line`)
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
    head = text_of(top, lang, bold=False).rstrip(".")
    rest = len(kept) - 1
    short = short_of(top, lang)
    lead = (w["more1"] if rest == 1 else w["more"].format(n=rest)) + " " if rest else ""
    return {**out, "head": head + ".", "lead": lead + said + looked, "brief": (lead + said).strip(), "t0": top["t0"], "t1": top["t1"], "signal": (top["signals"] or [None])[-1], "short": short}
