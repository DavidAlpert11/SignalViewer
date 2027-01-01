"""WA-8: the one line over ANY recording - what stands out in it most, where, and how many other findings there are - from the
departures of the recording (app/departures.py: one list, one order of weight, the same sentences the report opens with).
Nothing here is about one scenario. A finding, never a verdict; and what was looked at is said."""
import logging
from typing import Any, Dict, List

from svcore.time_axis import CLOCK, say_moment
from svcore.closed import FileClosed

log = logging.getLogger(__name__)

W: Dict[str, Dict[str, str]] = {
    "en": {"dip": "{sig} went from {l} to {v}{u} for {d} and came back, at {t}", "gap": "No samples for {d}, from {t}", "stuck": "{sig} held {v}{u} for {d}, from {t}",
           "spike": "{sig} jumped to {v}{u} and back, at {t}", "dips": "{sig} left its level and came back {n} times, the farthest to {m}{u}, for {d} the first time, at {t}",
           "dips_least": "{sig} left its level and came back at least {n} times, the farthest to {m}{u}, once at {t}",
           "spikes": "{sig} jumped and came back {n} times, the farthest to {m}{u}, first at {t}",
           "spikes_least": "{sig} jumped and came back at least {n} times, the farthest to {m}{u}, once at {t}", "saturated": "{sig} stood flat at {v}{u}, its {edge} recorded value, for {d}, from {t}",
           "repeats": "{sig} repeats the same few values again and again for {d}, from {t}", "also": "Also: {list}.", "and_more": "; {n} more",
           "holds": "It also holds: {list}.", "level": "{sig} went from {l} to {v}{u} at {t} and stayed there", "slow": "{sig} went from {l} to {v}{u} between {t} and {t1} and stayed there", "slow_about": "{sig} went from {l} to {v}{u} between about {t} and {t1} and stayed there",
           "between": "{sig} goes between {l} and {v}{u}: {n} changes", "units": "{sig} ({ua}) and {b} ({ub}) are one quantity in two units",
           "with1": ", and {b} with it", "with2": ", and {b} and {c} with it", "withN": ", and {b} and {n} more signals with it",
           "in": ", in {p}", "none": "Nothing stands out", "else": "Nothing else stands out", "more": "{n} more findings.", "more1": "One more finding.",
           "looked": "Looked at {k} of {n} signals for gaps, spikes, a level that left and came back, frozen values, a level that changed and stayed, a swing that begins, ends or changes, one quantity in two units and commands not followed.",
           "not": " Not looked for: a slow drift of a signal with nothing to compare it with, a wrong scale, a slowly changing signal that froze, a jump in the first or last 5 % of the recording, in a signal of a few whole numbers or in one that often repeats its value, a level away for over a fifth of the recording, a fault in a signal that rises and falls in strokes, what comes at one beat or more than 16 times (a short jump: in more than 1 % of the samples).", "at": "at {t}", "s": "{t} s", "clock": "{t}", "d": "{d} s", "d1": "1 s"},
    "he": {"dip": "{sig} עבר מ־{l} ל־{v}{u} למשך {d} וחזר, ב{t}", "gap": "אין דגימות במשך {d}, מ{t}", "stuck": "{sig} נשאר על {v}{u} במשך {d}, מ{t}",
           "spike": "{sig} קפץ ל־{v}{u} וחזר, ב{t}", "dips": "{sig} עזב את הרמה שלו וחזר {n} פעמים, הרחוקה ביותר ל־{m}{u}, בפעם הראשונה למשך {d}, ב{t}",
           "dips_least": "{sig} עזב את הרמה שלו וחזר לפחות {n} פעמים, הרחוקה ביותר ל־{m}{u}, אחת מהן ב{t}",
           "spikes": "{sig} קפץ וחזר {n} פעמים, הרחוקה ביותר ל־{m}{u}, לראשונה ב{t}",
           "spikes_least": "{sig} קפץ וחזר לפחות {n} פעמים, הרחוקה ביותר ל־{m}{u}, אחת מהן ב{t}", "saturated": "{sig} עמד שטוח על {v}{u}, הערך {edge} שהוקלט לו, במשך {d}, מ{t}",
           "repeats": "{sig} חוזר שוב ושוב על אותם ערכים במשך {d}, מ{t}", "also": "ועוד: {list}.", "and_more": "; ועוד {n}",
           "holds": "יש בו גם: {list}.", "level": "{sig} עבר מ־{l} ל־{v}{u} ב{t} ונשאר שם", "slow": "{sig} עבר מ־{l} ל־{v}{u} מ{t} עד {t1} ונשאר שם", "slow_about": "{sig} עבר מ־{l} ל־{v}{u} בערך מ{t} עד {t1} ונשאר שם",
           "between": "{sig} עובר בין {l} ל־{v}{u}: {n} שינויים", "units": "{sig} ({ua}) ו־{b} ({ub}) הם אותו גודל בשתי יחידות",
           "with1": ", ויחד איתו {b}", "with2": ", ויחד איתו {b} ו־{c}", "withN": ", ויחד איתו {b} ועוד {n} סיגנלים",
           "in": ", בזמן {p}", "none": "שום דבר לא בולט", "else": "שום דבר אחר לא בולט", "more": "עוד {n} ממצאים.", "more1": "עוד ממצא אחד.",
           "looked": "נבדקו {k} מתוך {n} סיגנלים: פערים, קפיצות, רמה שעזבה וחזרה, ערכים קפואים, רמה שהשתנתה ונשארה, תנודה שמתחילה, נגמרת או משתנה, גודל אחד בשתי יחידות ופקודות שלא בוצעו.",
           "not": " לא נבדקו: סחיפה איטית של סיגנל שאין למה להשוות אותו, קנה מידה שגוי, סיגנל שמשתנה לאט וקפא, קפיצה ב־5% הראשונים או האחרונים של ההקלטה, בסיגנל של מעט מספרים שלמים או בכזה שחוזר לעתים קרובות על אותו ערך, רמה שעזבה ליותר מחמישית מההקלטה, תקלה בסיגנל שעולה ויורד בפעימות, מה שבא בקצב קבוע או יותר מ־16 פעמים (קפיצה קצרה: ביותר מ־1% מהדגימות).", "at": "ב{t}", "s": "שנייה {t}", "clock": "־{t}", "d": "{d} שניות", "d1": "שנייה אחת"}}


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
    """The first item of the recording's list (app/departures.py: the report's first sentence, the line over the map), what else
    is in it, and what the navigation was compared with - or that it was not checked, in the short line too. `nav`: {ref,
    kind, choices, against, said} for the page's *Compared with*. `short`: the first item alone, "" when nothing was found
    and the navigation was checked - what a person who wants one short line reads."""
    from app import run_nav
    from app.departures import unchecked
    out = _found(store, rid, lang)
    said_ = out.pop("navSaid")
    try:
        a = run_nav.navigation(store, rid, lang)
    except FileClosed:
        raise
    except Exception:                                    # the line stands without it
        log.warning("the navigation of the recording could not be read", exc_info=True)
        a = None
    if not a:
        return out
    q = a["said"]
    w = W.get(lang, W["en"])
    out["nav"] = {k: a[k] for k in ("ref", "kind", "choices")} | {"said": q}
    if q["head"] and not out["n"] and not out.get("changed"):                       # nothing stands out: how near the navigation stayed to what it was compared with
        more = out["lead"][:-len(out["looked"])].strip() if out["lead"].endswith(out["looked"]) else ""
        brief = " ".join(x for x in (q["lead"], q["against"], more) if x)
        top = (a.get("nav") or [a.get("together")])[0] if a["nav"] or a.get("together") else a.get("jump")
        at = top["t"] if top else None
        return {**out, "head": q["head"], "brief": brief, "lead": brief + " " + w["else"] + ". " + out["looked"], "short": unchecked(q["short"], q, lang),
                "t0": at, "t1": at, "signal": None}
    said = " ".join(x for x in ((q["against"],) if said_ else (q["head"], q["lead"], q["against"])) if x)
    return {**out, "short": unchecked(out["short"], q, lang), "brief": (out["brief"] + " " + said).strip(), "lead": (out["lead"][:-len(out["looked"])] + said + " " + out["looked"]).strip()}


SAID = 3                     # departures after the first that are said in words


def with_them(more: List[str], w: Dict[str, str]) -> str:
    """The other signals of one event: ", and Flow with it"."""
    if not more:
        return ""
    return w["with1" if len(more) == 1 else "with2" if len(more) == 2 else "withN"].format(b=_iso(more[0]), c=_iso(more[1]) if len(more) > 1 else "", n=len(more) - 1)


def _notes(store, rid: str, ov: Dict[str, Any], w: Dict[str, str]) -> List[Dict[str, Any]]:
    """NC-3: what the recording holds that is no fault: [{text, t0, signal}] - changes of level at one moment together."""
    out: List[Dict[str, Any]] = []
    for x in ov.get("notes") or []:
        shown = store.unit_shown("%s/%s" % (rid, x["signal"]))
        unit = " %s" % shown if shown else ""
        if x["kind"] == "units":
            out.append({"text": w["units"].format(sig=_iso(x["signal"]), b=_iso(x["other"]), ua=x["unitA"], ub=x["unitB"]), "t0": None, "signal": x["signal"], "kind": "units"})
            continue
        if x["kind"] == "between":
            out.append({"text": w["between"].format(sig=_iso(x["signal"]), l=_num(x["before"]), v=_num(x["after"]), u=unit, n=x["times"]), "t0": x["a"], "signal": x["signal"], "kind": "between"})
            continue
        slow = x.get("until")
        near = next((o for o in out if o["kind"] == "level" and abs(o["t0"] - x["a"]) <= max(0.01 * (ov["end"] - ov["start"]), o["apart"] + x.get("apart", 0.0))), None)      # (nobody knows which of them was first: with it)
        if near:
            near["with"].append(x["signal"])
            continue
        out.append({"text": w["slow_about" if x.get("about") else "slow" if slow else "level"].format(sig=_iso(x["signal"]), l=_num(x["before"]), v=_num(x["after"]), u=unit, t=_time(x["a"], w), t1=_time(slow, w).lstrip("\u05be") if slow else ""), "t0": x["a"], "signal": x["signal"], "kind": "level", "apart": x.get("apart", 0.0), "with": []})
    for o in out:
        o["text"] += with_them(o.pop("with", []), w)
        o.pop("apart", None)
    return out


def changed(store, rid: str, lang: str = "en") -> str:
    """The change of level the line opens with where nothing else stands out, as a sentence; "" for none."""
    got = next((x for x in _notes(store, rid, store.overview(rid), W.get(lang, W["en"])) if x["kind"] == "level"), None)
    return got["text"] + "." if got else ""


def _found(store, rid: str, lang: str = "en") -> Dict[str, Any]:
    """{head, lead, t0, t1, signal, n (all the findings), looked, signals}: head None never - "nothing stands out" is said
    with what was looked at."""
    from app.departure_marks import first as mark
    from app.departures import kept as departures_kept, leads_with, listed, short_of, text_of
    w = W.get(lang, W["en"])
    lr = store.get(rid)
    ov = store.overview(rid)
    d = departures_kept(store, rid, lang)
    kept = d["items"]
    n_num = sum(1 for s in lr.run.signals.values() if not s.labels)
    looked = w["looked"].format(k=min(ov["scanned"], n_num), n=n_num) + w["not"]
    about = {n for q in kept for x in [q, *q["with"]] for n in x["signals"]}      # what the list speaks of is no "no fault"
    notes = _notes(store, rid, {**ov, "notes": [x for x in ov.get("notes") or [] if x["signal"] not in about]}, w)
    holds = w["holds"].format(list="; ".join(x["text"] for x in notes)) + " " if notes else ""
    from app.run_gaps import run_gaps
    tied = run_gaps(store, rid, lang)
    out: Dict[str, Any] = {"n": len(d["items"]), "list": listed(store, rid, d, lang, tied), "notes": notes, "signals": n_num, "looked": looked, "t0": None, "t1": None, "signal": None,
                           "meanwhile": d["meanwhile"], "navSaid": any(q["kind"] == "nav" for q in kept), "mark": mark(store, rid, kept)}
    # WA-10: the first item keeps following another, or another it: said with it - never in place of what the list opens with
    if kept and leads_with(tied, kept[0]):
        first = tied["links"][0] if not tied["chain"] else next(q for q in tied["links"] if q["a"] == tied["chain"][0] and q["b"] == tied["chain"][1])
        src = next(c for c in tied["gaps"] if c["id"] == first["a"])
        e = next((x for x in reversed(src["episodes"]) if x["t0"] <= first["t"][0] + 1e-6), src["episodes"][0])
        said_ = {first["a"], first["b"], *tied["chain"]}
        others = sum(1 for q in kept if q["id"] not in said_)         # (those it speaks of are said already)
        more = (w["more1"] if others == 1 else w["more"].format(n=others)) + " " if others else ""
        return {**out, "head": tied["head"], "lead": tied["lead"] + " " + more + looked, "brief": tied["lead"] + (" " + more).rstrip(), "t0": e["t0"], "t1": max(e["t1"], first["t"][0]),
                "signal": (src["signals"] or [None])[-1], "tied": True, "short": tied["head"].rstrip(".")}
    from app.run_gaps import reason                      # WA-12: the largest gap, and what came and went with it
    why = reason(store, rid, lang)
    said = ""
    if why:
        said = "%s: %s " % (why["text"][0].upper() + why["text"][1:], why["said"])
        out["why"] = why
    if not kept:
        moved = [x for x in notes if x["kind"] == "level"]
        if moved:                                        # a level that changed and stayed is what a person asks of first: the line opens with it, and calls it no fault and no "nothing"
            rest_ = [x["text"] for x in notes if x is not moved[0]]
            more = said + (w["holds"].format(list="; ".join(rest_)) + " " if rest_ else "") + w["else"] + "."
            return {**out, "head": moved[0]["text"] + ".", "lead": more + " " + looked, "brief": more, "short": moved[0]["text"], "t0": moved[0]["t0"], "t1": moved[0]["t0"], "signal": moved[0]["signal"], "changed": True}
        return {**out, "head": w["none"] + ".", "lead": said + holds + looked, "brief": (said + holds).strip(), "short": ""}
    top = kept[0]
    head = text_of(top, lang, bold=False).rstrip(".")
    rest = len(kept) - 1
    short = short_of(top, lang)
    # NC-3: the others are said, not counted: "One more finding." told nobody that a sensor had frozen
    lead = w["also"].format(list="; ".join(short_of(q, lang) for q in kept[1:1 + SAID]) + (w["and_more"].format(n=rest - SAID) if rest > SAID else "")) + " " if rest else ""
    lead += holds
    return {**out, "head": head + ".", "lead": lead + said + looked, "brief": (lead + said).strip(), "t0": top["t0"], "t1": top["t1"], "signal": (top["signals"] or [None])[-1], "short": short}
