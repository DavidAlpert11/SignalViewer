"""The navigation of ANY recording in one sentence (owner, 2026-12-24): how far it went, from WHAT - the truth, a precise
receiver, the vehicle's own GNSS - and, with nothing to compare it with, that its error was not checked. The numbers are
svcore/reference.py's; the words are here, once: the line over the map, the line over any recording and the report say the same."""
from typing import Any, Dict, List, Optional

W: Dict[str, Dict[str, Any]] = {
    "en": {"off": "{name} was off by up to {d} m, at {t}.", "from": "{name} was up to {d} m from {ref}, at {t}.",
           "stayed": "The navigation stayed with {ref}: no gap beyond what is usual between them ({n} m).",
           "small": "An error smaller than that cannot be seen against {ref}.",
           "is": "The gap of {name}: {as_}.", "s": "as far as it flies in {s} s", "gnss": "{k} × the usual error of {ref}, its delay taken out", "usual": "{k} × what is usual between them ({n} m)",
           "others": "The other solutions: {list}.", "other": "The other solution: {list}.", "upto": "{name} up to {d} m",
           "truth": "Compared with {ref}, the truth.", "one": "Compared with {ref}, the GNSS in the recording - not the truth: it has an error of its own.",
           "precise": "Compared with {ref}, the more precise receiver ({why}); the recording has no truth.",
           "precise1": "Compared with {ref}, a precise receiver; the recording has no truth.",
           "why_word": "by its name", "why_accuracy": "by the accuracy it recorded", "why_noise": "its own noise is the smallest",
           "chosen": "Compared with {ref}, as chosen.",
           "none": "Nothing to compare the navigation with: its error was not checked.", "none_why": "The recording has no truth and no GNSS receiver.",
           "single": "Nothing to compare the position of {name} with: its error was not checked.",
           "odd": "{name} left the other solutions, by up to {d} m, at {t}.", "odd_rest": "The others stayed within {r} m of each other.",
           "apart": "{list} were up to {d} m apart, at {t}.", "which": "Which of them is right cannot be told from this recording.",
           "within": "Its {n} solutions stayed within {d} m of each other.", "jump": "The position of {name} jumps by {d} m at {t}, more than its motion explains.",
           "at": "{t} s", "and": " and "},
    "he": {"off": "{name} סטה עד {d} מ׳, ב{t}.", "from": "{name} התרחק עד {d} מ׳ מ־{ref}, ב{t}.",
           "stayed": "הניווט נשאר עם {ref}: אין פער מעבר למה שרגיל ביניהם ({n} מ׳).",
           "small": "שגיאה קטנה מזה אי אפשר לראות מול {ref}.",
           "is": "הפער של {name}: {as_}.", "s": "המרחק שהוא טס ב־{s} שניות", "gnss": "פי {k} מהשגיאה הרגילה של {ref}, בלי ההשהיה שלו", "usual": "פי {k} ממה שרגיל ביניהם ({n} מ׳)",
           "others": "שאר הפתרונות: {list}.", "other": "הפתרון השני: {list}.", "upto": "{name} עד {d} מ׳",
           "truth": "בהשוואה ל־{ref}, האמת.", "one": "בהשוואה ל־{ref}, ה־GNSS שבהקלטה - לא האמת: יש לו שגיאה משלו.",
           "precise": "בהשוואה ל־{ref}, המקלט המדויק יותר ({why}); אין אמת בהקלטה.",
           "precise1": "בהשוואה ל־{ref}, מקלט מדויק; אין אמת בהקלטה.",
           "why_word": "לפי השם", "why_accuracy": "לפי הדיוק שהוא עצמו הקליט", "why_noise": "הרעש שלו הוא הקטן ביותר",
           "chosen": "בהשוואה ל־{ref}, לפי הבחירה.",
           "none": "אין למה להשוות את הניווט: השגיאה שלו לא נבדקה.", "none_why": "אין בהקלטה אמת ואין מקלט GNSS.",
           "single": "אין למה להשוות את המיקום של {name}: השגיאה שלו לא נבדקה.",
           "odd": "{name} התרחק משאר הפתרונות, עד {d} מ׳, ב{t}.", "odd_rest": "האחרים נשארו בטווח של {r} מ׳ זה מזה.",
           "apart": "{list} התרחקו עד {d} מ׳ זה מזה, ב{t}.", "which": "אי אפשר לדעת מההקלטה הזאת מי מהם צודק.",
           "within": "{n} הפתרונות שלו נשארו בטווח של {d} מ׳ זה מזה.", "jump": "המיקום של {name} קופץ ב־{d} מ׳ ב{t}, יותר ממה שהתנועה שלו מסבירה.",
           "at": "שנייה {t}", "and": " ו־"}}


def _iso(s: str) -> str:
    return "\u2068%s\u2069" % s


def _m(v: float) -> str:
    """A length as it is worth reading: 150, 26, 2.5"""
    return "%.0f" % v if v >= 10 else ("%.1f" % v).rstrip("0").rstrip(".") if v >= 0.1 else "%.1g" % v


def _k(v: float) -> str:
    return "%.0f" % v if v >= 3 else ("%.1f" % v).rstrip("0").rstrip(".")


def _at(t: float, lang: str) -> str:
    from app.run_line import CLOCK, W as LW, _time
    return _time(t, LW[lang]) if CLOCK[0] <= t < CLOCK[1] else W[lang]["at"].format(t="%.0f" % t)


def leads(a: Dict[str, Any]) -> bool:
    """Is the navigation's gap worth the first word? Against a truth: far for this recording (svcore/reference.far_from_truth:
    worse than the vehicle's GNSS usually is, or than itself at its quietest); against a receiver: when it stands out of what
    is usual between them."""
    n = (a.get("nav") or [None])[0]
    if not n:
        g = a.get("together") if a["kind"] == "none" else None
        return bool(g and g["stands"])
    return bool(n["beyond"] if a["kind"] == "truth" else n["stands"])


def words(a: Dict[str, Any], lang: str = "en") -> Optional[Dict[str, Any]]:
    """{head, lead, against, leads, short, checked (was there anything to compare it with)} of chain_answer.navigation's numbers; `short`: the gap alone, "" when none stands
    out (the one line over the map); None for a recording with no navigation solution."""
    lang = lang if lang in W else "en"
    w = W[lang]
    if not a.get("solutions") or not (a["nav"] or a["kind"] == "none"):
        return None
    ref = _iso(a["ref"]) if a["ref"] else ""
    names = lambda xs: xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + w["and"] + xs[-1]            # noqa: E731
    head: List[str] = []
    lead: List[str] = []
    if a["kind"] == "none":
        g = a["together"]
        if g and g["stands"]:
            if g["odd"]:
                head.append(w["odd"].format(name=_iso(g["odd"]), d=_m(g["max"]), t=_at(g["t"], lang)))
                lead.append(w["odd_rest"].format(r=_m(g["rest"])))
            else:
                head.append(w["apart"].format(list=names([_iso(x) for x in g["names"]]), d=_m(g["max"]), t=_at(g["t"], lang)))
                lead.append(w["which"])
        elif g:
            lead.append(w["within"].format(n=g["n"], d=_m(g["max"])))
        j = a.get("jump")
        if j:
            lead.append(w["jump"].format(name=_iso(j["name"]), d=_m(j["m"]), t=_at(j["t"], lang)))
        short = head[0].rstrip(".") if head and leads(a) else ""
        head.append(w["none"])
        return {"short": short, "head": " ".join(head), "lead": " ".join(lead), "against": w["none_why"], "leads": leads(a), "checked": False}
    n = a["nav"][0]
    if a["kind"] == "truth" or n["stands"]:
        head.append(w["off" if a["kind"] == "truth" else "from"].format(name=_iso(n["name"]), d=_m(n["max"]), t=_at(n["t"], lang), ref=ref))
        as_ = [w["s"].format(s="%.2g" % n["seconds"])] if n["seconds"] is not None and n["seconds"] >= 0.05 else []
        if n["times"] is not None:
            as_.append(w["gnss"].format(k=_k(n["times"]), ref=_iso(a["gnss"]["name"])) if a["gnss"] else w["usual"].format(k=_k(n["times"]), n=_m(a["noise"])))
        if as_:
            lead.append(w["is"].format(name=_iso(n["name"]), as_=", ".join(as_)))
        rest = a["nav"][1:]
        if rest:
            lead.append(w["other" if len(rest) == 1 else "others"].format(list=", ".join(w["upto"].format(name=_iso(x["name"]), d=_m(x["max"])) for x in rest[:4]) + (" …" if len(rest) > 4 else "")))
    else:
        head.append(w["stayed"].format(ref=ref, n=_m(a["noise"])))
        lead.append(w["small"].format(ref=ref))
    kind = a["kind"]
    if kind == "precise":
        against = w["precise"].format(ref=ref, why=w["why_" + a["refWhy"]]) if a["refWhy"] and sum(c["cls"] == "receiver" for c in a["choices"]) > 1 else w["precise1"].format(ref=ref)
    else:
        against = w[{"truth": "truth", "gnss": "one"}.get(kind, "chosen")].format(ref=ref)
    return {"head": " ".join(head), "lead": " ".join(lead), "against": against, "leads": leads(a), "short": head[0].rstrip(".") if leads(a) else "", "checked": True}


def reference_of(store, rid: str) -> Optional[str]:
    """What the person chose to compare the navigation of this recording with (its names file's "reference")."""
    from app.names import names_of
    return names_of(store, rid).get("reference") or None


def navigation(store, rid: str, lang: str = "en") -> Optional[Dict[str, Any]]:
    """The navigation of a recording, worked out from its names and its positions - without the rest of the chain: the
    numbers with `said`. One position alone: `single` (there is nothing to compare it with). None: nothing with a position."""
    from app.reportparts import detect_objects
    from svcore import chain_answer
    from svcore.objects import as_lla
    made: Dict[str, Any] = {}
    objs = []
    for c in detect_objects(store, [rid]):
        got = as_lla(c, store.signal)
        if got and not got[0].get("aim"):
            objs.append(got[0])
            if got[0].get("local"):
                made.update({got[0]["picks"][k]["id"]: got[1] for k in ("lat", "lon", "alt")})
    if not objs:
        return None
    read = lambda i: made[i](i) if i in made else store.signal(i)                                   # noqa: E731
    by = lambda c: [o for o in objs if o.get("cls") == c]                                           # noqa: E731
    ids = [f"{rid}/{n}" for n in store.get(rid).run.signals]
    a = chain_answer.navigation({"truth": (by("truth") or [None])[0], "receivers": by("receiver"), "navigation": by("navigation"), "wantRef": reference_of(store, rid)}, read, ids)
    said = words(a, lang)
    if said:
        return {**a, "said": said}
    if len(objs) == 1 and objs[0].get("cls") != "truth":
        w = W.get(lang, W["en"])
        return {**a, "said": {"head": "", "lead": "", "against": w["single"].format(name=_iso(objs[0]["name"])), "leads": False, "short": "", "checked": False}}
    return None
