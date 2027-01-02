"""The navigation of ANY recording in one sentence (owner, 2026-12-24): how far it went, from WHAT - the truth, a precise
receiver, the vehicle's own GNSS - and, with nothing to compare it with, that its error was not checked. The numbers are
svcore/reference.py's; the words are here, once: the line over the map, the line over any recording and the report say the same."""
from typing import Any, Callable, Dict, List, Optional, Tuple

W: Dict[str, Dict[str, Any]] = {
    "en": {"off": "{name} was off by up to {d} m horizontally{less}, at {t}.", "from": "{name} was up to {d} m from {ref} horizontally{less}, at {t}.",
           "kept": "{name} stayed within {d} m of {ref} horizontally{less}, the farthest at {t}.", "less": " (its delay of {s} s taken out)", "scatter": " (about ±{n} m of it is {ref} itself)",
           "between": "between them {x}", "first": "After it up to {d} m, at {t}.", "last": "Before it up to {d} m, at {t}.", "at_first": "Its very first samples were {d} m apart, at {t}.", "at_last": "Its very last samples were {d} m apart, at {t}.", "alone": "one sample of {of} stands alone, {d} off, at {t}", "alone_n": "{n} samples of {of} stand alone, up to {d} off, at {t}",
           "truths": "Compared each with the true path of its own vehicle ({ref}).", "ones": "Compared each with the GNSS of its own vehicle ({ref}) - not the truth: it has an error of its own.",
           "stayed": "The navigation stayed with {ref}: no gap beyond what is usual between them ({n} m).",
           "small": "An error smaller than that cannot be seen against {ref}.",
           "is": "The gap of {name}: {as_}.", "s": "as far as it flies in {s} s", "gnss": "{k} times what {ref} itself is usually off by", "gnss_in": "no more than {ref} itself is usually off by", "usual": "{k} × what is usual between them ({n} m)",
           "others": "The other solutions: {list}.", "other": "The other solution: {list}.", "upto": "{name} up to {d} m",
           "truth": "Compared with the true path in the recording ({ref}).", "one": "Compared with {ref}, the GNSS in the recording - not the truth: it has an error of its own.",
           "precise": "Compared with {ref}, the more precise receiver ({why}); the recording has no truth.",
           "precise1": "Compared with {ref}, a precise receiver; the recording has no truth.",
           "why_word": "by its name", "why_accuracy": "by the accuracy it recorded", "why_noise": "its own noise is the smallest",
           "chosen": "Compared with {ref}, as chosen.",
           "none": "Nothing to compare the navigation with: its error was not checked.", "none_why": "The recording has no truth and no GNSS receiver.",
           "single": "Nothing to compare the position of {name} with: its error was not checked.",
           "odd": "{name} left the other solutions, up to {d} m from the middle of them horizontally, at {t}.", "odd_rest": "The others stayed within {r} m of each other throughout.", "odd_rest_then": "The others stayed within {r} m of each other meanwhile.",
           "each": "There is no true path: the solutions were compared only with each other.", "each_why": "The recording has no truth and no GNSS receiver; the distances are over the ground.",
           "apart": "{list} were up to {d} m apart horizontally, at {t}.", "which": "Which of them is right cannot be told from this recording.",
           "within": "Its {n} solutions stayed within {d} m of each other.", "jump": "The position of {name} jumps by {d} m at {t}, more than its motion explains.",
           "lost1": "The GNSS was lost for {d} s; the horizontal error reached {g} m{back}.", "lost": "The GNSS was lost {n} times, {d} s in all; the horizontal error reached {g} m{back}.",
           "lost0": "The GNSS was lost for {d} s; the horizontal error stayed within {g} m.", "back": " and came back", "back_n": " and came back each time", "not_back": " and did not come back when the GNSS did",
           "sigma": "{k} × the uncertainty it logged of itself", "own": "over your own limit of {m} m",
           "meanwhile": "meanwhile the horizontal error of {o} reached {g} m{back}", "grp_lost": "The GNSS was lost in {n} of {m} runs; the horizontal error reached {a} – {b} m{back}.", "grp_back": " and came back in every one", "grp_not": ", and did not come back in {k}: {list}",
           "grp_doubt": "The navigation is in doubt in {n} of {m} runs - what they share, not what sets one apart.", "grp_few": "In doubt, unlike the others: {list}.", "grp_far": "Farther out than the others: {list}.",
           "grp_same": "None is unlike the others.", "grp_num": "The horizontal error reached {a} – {b} m over {m} runs.", "at": "{t} s", "and": " and "},
    "he": {"off": "{name} סטה אופקית עד {d} מ׳{less}, ב{t}.", "from": "{name} התרחק אופקית עד {d} מ׳ מ־{ref}{less}, ב{t}.",
           "kept": "{name} נשאר במרחק אופקי של עד {d} מ׳ מ־{ref}{less}, הכי רחוק ב{t}.", "less": " (אחרי הורדת האיחור שלו, {s} שניות)", "scatter": " (בערך ±{n} מ׳ מזה הם של {ref} עצמו)",
           "between": "ביניהן {x}", "first": "אחריו עד {d} מ׳, ב{t}.", "last": "לפניו עד {d} מ׳, ב{t}.", "at_first": "ממש בהתחלה המרחק ביניהם היה {d} מ׳, ב{t}.", "at_last": "ממש בסוף המרחק ביניהם היה {d} מ׳, ב{t}.", "alone": "דגימה אחת של {of} עומדת לבדה, {d} משם, ב{t}", "alone_n": "{n} דגימות של {of} עומדות לבדן, עד {d} משם, ב{t}",
           "truths": "כל אחד בהשוואה למסלול האמיתי של הכלי שלו ({ref}).", "ones": "כל אחד בהשוואה ל־GNSS של הכלי שלו ({ref}) - לא האמת: יש לו שגיאה משלו.",
           "stayed": "הניווט נשאר עם {ref}: אין פער מעבר למה שרגיל ביניהם ({n} מ׳).",
           "small": "שגיאה קטנה מזה אי אפשר לראות מול {ref}.",
           "is": "הפער של {name}: {as_}.", "s": "המרחק שהוא טס ב־{s} שניות", "gnss": "פי {k} ממה ש־{ref} עצמו סוטה בדרך כלל", "gnss_in": "לא יותר ממה ש־{ref} עצמו סוטה בדרך כלל", "usual": "פי {k} ממה שרגיל ביניהם ({n} מ׳)",
           "others": "שאר הפתרונות: {list}.", "other": "הפתרון השני: {list}.", "upto": "{name} עד {d} מ׳",
           "truth": "בהשוואה למסלול האמיתי שבהקלטה ({ref}).", "one": "בהשוואה ל־{ref}, ה־GNSS שבהקלטה - לא האמת: יש לו שגיאה משלו.",
           "precise": "בהשוואה ל־{ref}, המקלט המדויק יותר ({why}); אין אמת בהקלטה.",
           "precise1": "בהשוואה ל־{ref}, מקלט מדויק; אין אמת בהקלטה.",
           "why_word": "לפי השם", "why_accuracy": "לפי הדיוק שהוא עצמו הקליט", "why_noise": "הרעש שלו הוא הקטן ביותר",
           "chosen": "בהשוואה ל־{ref}, לפי הבחירה.",
           "none": "אין למה להשוות את הניווט: השגיאה שלו לא נבדקה.", "none_why": "אין בהקלטה אמת ואין מקלט GNSS.",
           "single": "אין למה להשוות את המיקום של {name}: השגיאה שלו לא נבדקה.",
           "odd": "{name} התרחק משאר הפתרונות, עד {d} מ׳ אופקית מהאמצע שלהם, ב{t}.", "odd_rest": "האחרים נשארו בטווח של {r} מ׳ זה מזה לאורך כל ההקלטה.", "odd_rest_then": "באותו זמן האחרים נשארו בטווח של {r} מ׳ זה מזה.",
           "each": "אין מסלול אמת; הושוו רק הפתרונות זה לזה.", "each_why": "אין בהקלטה אמת ואין מקלט GNSS; המרחקים אופקיים.",
           "apart": "{list} התרחקו אופקית עד {d} מ׳ זה מזה, ב{t}.", "which": "אי אפשר לדעת מההקלטה הזאת מי מהם צודק.",
           "within": "{n} הפתרונות שלו נשארו בטווח של {d} מ׳ זה מזה.", "jump": "המיקום של {name} קופץ ב־{d} מ׳ ב{t}, יותר ממה שהתנועה שלו מסבירה.",
           "lost1": "ה־GNSS אבד ל־{d} שניות; השגיאה האופקית הגיעה ל־{g} מ׳{back}.", "lost": "ה־GNSS אבד {n} פעמים, {d} שניות בסך הכול; השגיאה האופקית הגיעה ל־{g} מ׳{back}.",
           "lost0": "ה־GNSS אבד ל־{d} שניות; השגיאה האופקית נשארה בתוך {g} מ׳.", "back": " וחזרה", "back_n": " וחזרה בכל פעם", "not_back": " ולא חזרה כשה־GNSS חזר",
           "sigma": "פי {k} מאי הוודאות שהוא עצמו רשם", "own": "מעבר לגבול שלך, {m} מ׳",
           "meanwhile": "בינתיים השגיאה האופקית של {o} הגיעה ל־{g} מ׳{back}", "grp_lost": "ה־GNSS אבד ב־{n} מתוך {m} ריצות; השגיאה האופקית הגיעה ל־{a} עד {b} מ׳{back}.", "grp_back": " וחזרה בכולן", "grp_not": ", ולא חזרה ב־{k}: {list}",
           "grp_doubt": "הניווט בספק ב־{n} מתוך {m} ריצות - זה מה שמשותף להן, לא מה שמבדיל אחת.", "grp_few": "בספק, שלא כמו האחרות: {list}.", "grp_far": "רחוקות יותר מהאחרות: {list}.",
           "grp_same": "אף אחת לא שונה מהאחרות.", "grp_num": "השגיאה האופקית הגיעה ל־{a} עד {b} מ׳ ב־{m} ריצות.", "at": "שנייה {t}", "and": " ו־"}}


def _iso(s: str) -> str:
    return "\u2068%s\u2069" % s


def _m(v: float) -> str:
    """A length as it is worth reading: 150, 26, 2.5"""
    from app.departures import num                       # (one number, one rounding, everywhere)
    return num(v)


def _k(v: float) -> str:
    return "%.0f" % v if v >= 3 else ("%.1f" % v).rstrip("0").rstrip(".")


def _at(t: float, lang: str) -> str:
    from app.departures import _secs                     # one moment, one rounding: the screen said 8 where the report said 7.6
    from app.run_line import CLOCK, W as LW, _time
    return _time(t, LW[lang]) if CLOCK[0] <= t < CLOCK[1] else W[lang]["at"].format(t=_secs(t))


def less(n: Dict[str, Any], lang: str, a: Dict[str, Any]) -> str:
    """What the distance has in it that is not the solution's: its own delay, taken out - said, or the plot shows another number; the
    scatter (and delay) of the receiver it is measured from, where that is a real share of it (a tenth and more)."""
    from app.departures import num
    if n.get("scatter") and n["scatter"] >= 0.1 * n["max"]:
        return W[lang]["scatter"].format(ref=_iso(own_of(n, a)["ref"]), n=num(n["scatter"]))
    return W[lang]["less"].format(s=num(n["lag"])) if n.get("lag") else ""


def own_of(n: Dict[str, Any], a: Dict[str, Any]) -> Dict[str, Any]:
    """What a solution was compared with and judged by: the answer's {ref, gnss, noise}, or its own where it is of another vehicle."""
    return {"ref": n["of"], "gnss": n["gnss"], "noise": n["noise"]} if n.get("of") else {k: a.get(k) for k in ("ref", "gnss", "noise")}


def alone(far: Any, lang: str, size: Any = None, at: Any = None) -> List[str]:
    """The samples that stand off their track by themselves (svcore/wild.py), a clause for each track that has them: the line over the map, the report and its
    map say them so (the page's own words: gap.ts). `size`, `at`: how a length and a moment are written there."""
    w = W.get(lang, W["en"])
    size = size or (lambda v: _m(v) + (" מ׳" if lang == "he" else " m"))
    at = at or (lambda t: _at(t, lang))
    out = []
    for who in dict.fromkeys(q["of"] for q in far or []):
        mine = [q for q in far if q["of"] == who]
        n = sum(q["n"] for q in mine)
        out.append(w["alone" if n == 1 else "alone_n"].format(n=n, of=_iso(who), d=size(mine[0]["d"]), t=at(mine[0]["t"])))
    return out


def then(n: Dict[str, Any], lang: str) -> List[str]:
    """What is left of the gap without the first or the last sample, where that one holds the number alone; [] where it does not."""
    e = n.get("then")
    return [W[lang][e["side"]].format(d=_m(e["d"]), t=_at(e["t"], lang)).rstrip(".")] if e else []


def first(n: Dict[str, Any], lang: str, said: str) -> List[str]:
    """The sentence of a solution's gap with the samples beside it: where they come again and again (`often`) they are said first, and the gap as what is between them.
    Where the first or the last sample holds the number alone (`then`): what lasts after it, or before it."""
    said = " ".join([said, *(x + "." for x in then(n, lang))])
    if not n.get("far"):
        return [said]
    apart = alone_said(sorted(n["far"], key=lambda q: q["of"] != n.get("often")), lang)
    if not n.get("often"):
        return [said, apart]
    x = W[lang]["between"].format(x=said)
    return [apart, x[0].upper() + x[1:]]


def alone_said(far: Any, lang: str) -> str:
    """The same as sentences."""
    return " ".join(x[0].upper() + x[1:] + "." for x in alone(far, lang))


def leads(a: Dict[str, Any]) -> bool:
    """Is the navigation's gap worth the first word? Against a truth: in doubt by the one rule (svcore/nav_judge.py: more than
    the vehicle's GNSS, or the uncertainty the solution logged, allows for); against a receiver: when it stands out of what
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
        if g and g["stands"] and g["alone"]:             # (nothing but samples that stand alone took them apart)
            lead.append(w["within"].format(n=g["n"], d=_m(g["max"])))
            head.append(alone_said(g["far"], lang))
        elif g and g["stands"]:
            if g["odd"]:
                head.append(w["odd"].format(name=_iso(g["odd"]), d=_m(g["max"]), t=_at(g["t"], lang)))
                lead.append(w["odd_rest" if g["all"] else "odd_rest_then"].format(r=_m(g["rest"])))
            else:
                head.append(w["apart"].format(list=names([_iso(x) for x in g["names"]]), d=_m(g["max"]), t=_at(g["t"], lang)))
                lead.append(w["which"])
        elif g:
            lead.append(w["within"].format(n=g["n"], d=_m(g["max"])))
        j = a.get("jump")
        if j:
            lead.append(w["jump"].format(name=_iso(j["name"]), d=_m(j["m"]), t=_at(j["t"], lang)))
        short = head[0].rstrip(".") if head and leads(a) else ""
        if g and g["far"] and not (g["stands"] and g["alone"]):
            head.append(alone_said(g["far"], lang))
        head.append(w["each" if g else "none"])
        return {"short": short, "head": " ".join(head), "lead": " ".join(lead), "against": w["each_why" if g else "none_why"], "leads": leads(a), "checked": False, "each": bool(g)}
    n = a["nav"][0]
    its = own_of(n, a)
    if a["kind"] == "truth" or n["stands"]:
        head.append(w["from" if a["kind"] != "truth" else "off" if n["beyond"] else "kept"].format(less=less(n, lang, a), name=_iso(n["name"]), d=_m(n["max"]), t=_at(n["t"], lang), ref=_iso(its["ref"])))
        as_ = [w["s"].format(s="%.2g" % n["seconds"])] if n["seconds"] is not None and n["seconds"] >= 0.05 else []
        by = (n.get("judge") or {}).get("by")
        if by == "own":
            as_.append(w["own"].format(m=_m(n["judge"]["limit"])))
        elif by == "sigma":
            as_.append(w["sigma"].format(k=_k(n["judge"]["k"])))
        elif n["times"] is not None:
            as_.append(w["gnss" if n["times"] >= 1.5 else "gnss_in"].format(k=_k(n["times"]), ref=_iso(its["gnss"]["name"])) if its["gnss"] else w["usual"].format(k=_k(n["times"]), n=_m(its["noise"])))
        if as_:
            lead.append(w["is"].format(name=_iso(n["name"]), as_=", ".join(as_)))
        if (n.get("judge") or {}).get("lost"):
            lead.append(lost_said(n["judge"]["lost"], lang))
        rest = a["nav"][1:]
        if rest:
            lead.append(w["other" if len(rest) == 1 else "others"].format(list=", ".join(w["upto"].format(name=_iso(x["name"]), d=_m(x["max"])) for x in rest[:4]) + (" …" if len(rest) > 4 else "")))
            lead += [alone_said(x["far"], lang) for x in rest if x.get("far")]
    else:
        head.append(w["stayed"].format(ref=ref, n=_m(a["noise"])))
        lead.append(w["small"].format(ref=ref))
    short = head[0].rstrip(".") if leads(a) else ""
    if a["kind"] != "truth" and not n["stands"] and n.get("then"):       # (the sentence has no number of it)
        head[0] += " " + w["at_" + n["then"]["side"]].format(d=_m(n["max"]), t=_at(n["t"], lang))
        n = {**n, "then": None}
    head = first(n, lang, head[0])
    short = head[0].rstrip(".") if short and n.get("often") else short
    refs = list(dict.fromkeys([a["ref"], *[x["of"] for x in a["nav"] if x.get("of")]]))
    kind = a["kind"]
    if len(refs) > 1:                                    # (two vehicles in one recording)
        against = w["truths" if kind == "truth" else "ones"].format(ref=names([_iso(x) for x in refs]))
    elif kind == "precise":
        against = w["precise"].format(ref=ref, why=w["why_" + a["refWhy"]]) if a["refWhy"] and sum(c["cls"] == "receiver" for c in a["choices"]) > 1 else w["precise1"].format(ref=ref)
    else:
        against = w[{"truth": "truth", "gnss": "one"}.get(kind, "chosen")].format(ref=ref)
    return {"head": " ".join(head), "lead": " ".join(lead), "against": against, "leads": leads(a), "short": short, "checked": True}


def lost_said(lost: List[Dict[str, Any]], lang: str = "en") -> str:
    """What the solution did while the vehicle had no GNSS - a fact, whatever is judged of it: how long, how far, and whether
    it came back."""
    w = W.get(lang, W["en"])
    g, d = max(x["grew"] for x in lost), sum(x["dur"] for x in lost)
    known = [x["back"] for x in lost if x["back"] is not None]
    back = "" if not known else w["not_back"] if not all(known) else w["back" if len(lost) == 1 else "back_n"] if len(known) == len(lost) else w["back"]
    if len(lost) == 1 and g <= 2 * lost[0]["from"] and all(known):
        return w["lost0"].format(d="%.0f" % d, g=_m(g))
    return w["lost1" if len(lost) == 1 else "lost"].format(n=len(lost), d="%.0f" % d, g=_m(g), back=back)


def meanwhile(a: Optional[Dict[str, Any]], t0: float, t1: float, lang: str = "en") -> List[str]:
    """What each solution did in the loss of the GNSS that [t0, t1] is - the fact beside "gps without samples"."""
    w = W.get(lang, W["en"])
    out = []
    for n in (a or {}).get("nav") or []:
        x = next((x for x in (n.get("judge") or {}).get("lost") or [] if x["t0"] < t1 and x["t1"] > t0), None)
        if x:
            back = "" if x["back"] is None else w["back" if x["back"] else "not_back"]
            out.append(w["meanwhile"].format(o=_iso(n["name"]), g=_m(x["grew"]), back=back))
    return out


def group(store, rids: List[str], lang: str = "en", found: Optional[Dict[str, Optional[Dict[str, Any]]]] = None) -> Optional[Dict[str, Any]]:
    """Several runs of one mission (a Monte Carlo, a folder): {line, marked: [rid] - the runs unlike the others, the ones to
    open -, n}. What most of them share is said once, in the line, and marks none of them; it is never left unsaid. None: under
    three runs whose navigation was compared with a truth. `found`: their `navigation` answers, when known."""
    from svcore.nav_judge import unlike
    w = W.get(lang, W["en"])
    rows = []
    for rid in rids:
        a = found.get(rid) if found is not None else navigation(store, rid, lang)
        n = next((x for x in (a or {}).get("nav") or [] if x.get("judge")), None)
        if n:
            rows.append((rid, n))
    if len(rows) < 3:
        return None
    m = len(rows)
    size = [n["max"] for _r, n in rows]
    doubt = [None if n["judge"]["verdict"] is None else bool(n["beyond"]) for _r, n in rows]
    mark = unlike(size, doubt)
    label = lambda i: "%s (%s m)" % (_iso(_short(store, rows[i][0])), _m(size[i])) if lang != "he" else "%s (%s מ׳)" % (_iso(_short(store, rows[i][0])), _m(size[i]))      # noqa: E731
    names = lambda ks: ", ".join(label(i) for i in ks[:6]) + (" +%d" % (len(ks) - 6) if len(ks) > 6 else "")              # noqa: E731
    out: List[str] = []
    lost = [i for i, (_r, n) in enumerate(rows) if n["judge"]["lost"]]
    if lost:
        grew = [max(x["grew"] for x in rows[i][1]["judge"]["lost"]) for i in lost]
        stuck = [i for i in lost if any(x["back"] is False for x in rows[i][1]["judge"]["lost"])]
        known = all(any(x["back"] is not None for x in rows[i][1]["judge"]["lost"]) for i in lost)
        back = w["grp_not"].format(k=len(stuck), list=names(stuck)) if stuck else w["grp_back"] if known else ""
        out.append(w["grp_lost"].format(n=len(lost), m=m, a=_m(min(grew)), b=_m(max(grew)), back=back))
    else:
        out.append(w["grp_num"].format(a=_m(min(size)), b=_m(max(size)), m=m))
    nd = sum(1 for d in doubt if d)
    if 2 * nd > m:
        out.append(w["grp_doubt"].format(n=nd, m=m))
    few = [i for i in range(m) if mark[i] and doubt[i]]
    far = [i for i in range(m) if mark[i] and not doubt[i]]
    if few:
        out.append(w["grp_few"].format(list=names(few)))
    if far:
        out.append(w["grp_far"].format(list=names(far)))
    if not few and not far:
        out.append(w["grp_same"])
    return {"line": " ".join(out), "marked": [rows[i][0] for i in range(m) if mark[i]], "n": m}


def _short(store, rid: str) -> str:
    import os
    return os.path.splitext(store.get(rid).name)[0]


def reference_of(store, rid: str) -> Optional[str]:
    """What the person chose to compare the navigation of this recording with (its names file's "reference")."""
    from app.names import names_of
    return names_of(store, rid).get("reference") or None


def own_limit(store, rid: str, opts: Optional[Dict[str, float]] = None) -> Optional[float]:
    """The distance from the reference (m) a person set for this recording (Settings - `opts`: as the page has them now -, its thresholds file); None: none was."""
    from app import thresholds
    from svcore.chain import own_limit as own, options
    return own(options(thresholds.for_run(store, rid, opts)["values"]), "navErr")


def placed(store, rid: str) -> Tuple[List[Dict[str, Any]], Callable[[str], Any]]:
    """What a recording has with a position, each in latitude and longitude, and the reader that knows those places (the map asks the same: app/gap_seen.py)."""
    from app.reportparts import detect_objects
    from svcore.objects import as_lla, for_distances
    made: Dict[str, Any] = {}
    objs = []
    for c in detect_objects(store, [rid], nowhere=True):
        got = as_lla(for_distances(c), store.signal)
        if got and not got[0].get("aim"):
            objs.append(got[0])
            if got[0].get("local"):
                made.update({got[0]["picks"][k]["id"]: got[1] for k in ("lat", "lon", "alt")})
    return objs, lambda i: made[i](i) if i in made else store.signal(i)


def navigation(store, rid: str, lang: str = "en") -> Optional[Dict[str, Any]]:
    """The navigation of a recording, worked out from its names and its positions - without the rest of the chain: the
    numbers with `said`. One position alone: `single` (there is nothing to compare it with). None: nothing with a position."""
    from svcore import chain_answer
    objs, read = placed(store, rid)
    if not objs:
        return None
    by = lambda c: [o for o in objs if o.get("cls") == c]                                           # noqa: E731
    ids = [f"{rid}/{n}" for n in store.get(rid).run.signals]
    a = chain_answer.navigation({"truth": next(iter(by("truth")), None), "truths": by("truth"), "receivers": by("receiver"), "navigation": by("navigation"), "wantRef": reference_of(store, rid),
                                 "labels": store.labels, "own": own_limit(store, rid)}, read, ids)
    said = words(a, lang)
    if said:
        return {**a, "said": said}
    if len(objs) == 1 and objs[0].get("cls") != "truth":
        w = W.get(lang, W["en"])
        return {**a, "said": {"head": "", "lead": "", "against": w["single"].format(name=_iso(objs[0]["name"])), "leads": False, "short": "", "checked": False}}
    return None
