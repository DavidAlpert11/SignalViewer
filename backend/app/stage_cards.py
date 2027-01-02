"""GEN 8 (owner, 2026-12-25: "the physics model, the navigation, the control, the guidance: short, to the point, touching the right
points - in the report too"): what each stage of a run came to. One answer, and the small table that proves it: guidance a row per
aim, control a row per loop (the worst first), actuators a row each, sensors only the ones that failed. From the chain's own numbers
(svcore/chain.py) and the one list of departures; the page (over the stage's plots) and the report's part of the stage say the same.

A number is beside what is usual for it in this recording: a delay or an overshoot is never good or bad by itself."""
from typing import Any, Dict, List, Optional, Sequence

from app.reportparts_base import over_text
from app.departures import _bare, _secs, _with, iso, num, short_of, text_of, unit_in, unit_off
from svcore.chain import fastest
from svcore.reportparts import wraps

W = {
    "en": {"wp": "Waypoint {k}", "aim": "To", "near": "Nearest", "at": "At (s)", "how": "Reached", "yes": "yes", "no": "missed", "skip": "skipped", "ahead": "not before the recording ended", "within": "Reached: within {r} m.",
           "loop": "Loop", "delay": "Delay", "over": "Overshoot", "steady": "Steady error", "limit": "At its limit", "usual": "{v}, most of the time {u}",
           "act": "Actuator", "rate": "Fastest, sample to sample", "found": "What stands out", "sensor": "Sensor", "sol": "Solution", "most": "Farthest from {r}", "judged": "Judged", "doubt": "in doubt: more than {d} m", "doubt_": "in doubt", "doubt_sigma": "in doubt: {k} × its own uncertainty", "fine": "nothing off", "unjudged": "not judged: nothing to measure it by",
           "ok_guidance": "Every waypoint was reached ({n}), the farthest pass at {d} m.", "ok_guidance1": "The waypoint was reached, passed at {d} m.", "ok_ahead": "Every waypoint it got to was reached ({n}), the farthest pass at {d} m.", "ok_target": "{s} was reached: {d} m, at {t} s.",
           "ok_loops": "Every loop followed its command ({n}).", "ok_loops1": "{s} followed its command.",
           "ok_sensors": "Nothing is off in the sensors ({n}).", "ok_sensors1": "Nothing is off in {s}.", "ok_actuators": "Every actuator moved as it was told ({n}).", "ok_actuators1": "{s} moved as it was told.", "ok_sixdof": "The physics model holds together: no jumps, nothing out of bounds, its speed fits its position.", "north": " The step of {s} is the heading passing north.",
           "well": "Nothing off in: {list}.", "share": "% of the time"},
    "he": {"wp": "נקודת ציון {k}", "aim": "אל", "near": "הכי קרוב", "at": "בשנייה", "how": "הושג", "yes": "כן", "no": "הוחטא", "skip": "דולג", "ahead": "לא לפני שההקלטה נגמרה", "within": "הושג: עד {r} מ׳.",
           "loop": "חוג", "delay": "השהיה", "over": "חריגת יתר", "steady": "שגיאה מתמדת", "limit": "בגבול שלו", "usual": "{v}, רוב הזמן {u}",
           "act": "מפעיל", "rate": "הכי מהר, מדגימה לדגימה", "found": "מה בולט", "sensor": "חיישן", "sol": "פתרון", "most": "הכי רחוק מ־{r}", "judged": "נשפט", "doubt": "בספק: יותר מ־{d} מ׳", "doubt_": "בספק", "doubt_sigma": "בספק: פי {k} מאי הוודאות שלו", "fine": "שום דבר לא חריג", "unjudged": "לא נשפט: אין לפי מה למדוד",
           "ok_guidance": "כל נקודות הציון הושגו ({n}), המעבר הרחוק ביותר ב־{d} מ׳.", "ok_guidance1": "נקודת הציון הושגה, מעבר ב־{d} מ׳.", "ok_ahead": "כל נקודת ציון שהגיע אליה הושגה ({n}), המעבר הרחוק ביותר ב־{d} מ׳.", "ok_target": "{s} הושגה: {d} מ׳, בשנייה {t}.",
           "ok_loops": "כל חוג עקב אחרי הפקודה שלו ({n}).", "ok_loops1": "{s} עקב אחרי הפקודה שלו.",
           "ok_sensors": "שום דבר לא חריג בחיישנים ({n}).", "ok_sensors1": "שום דבר לא חריג ב־{s}.", "ok_actuators": "כל המפעילים ביצעו את הפקודות שלהם ({n}).", "ok_actuators1": "{s}: התנועה עקבה אחרי הפקודה.", "ok_sixdof": "המודל הפיזיקלי עקבי: בלי קפיצות, שום דבר מחוץ לתחום, והמהירות שלו מתאימה למיקום.", "north": " הקפיצה של {s} היא הכיוון שעובר דרך הצפון.",
           "well": "שום דבר לא חריג ב: {list}.", "share": "% מהזמן"},
}
RANK = {"error": 3, "limit": 2, "doubt": 1}


def _judged(e: Dict) -> bool:
    return e.get("status") in ("ok", "limit", "doubt", "error")


def _loops(els: Sequence[Dict]) -> List[Dict]:
    return [e for e in els if len(e.get("ids") or []) == 2 and isinstance((e.get("numbers") or {}).get("rms"), (int, float)) and _judged(e) and e.get("kind") != "sweep"]


GONE = ("stopped", "lost", "against")                    # it did not answer: it has no delay and no overshoot of its own
OFF = (*GONE, "slowed", "loop", "left")                  # off its command by the one list: never "limited", never "sound"


def agree(r: Dict[str, Any], d: Dict[str, Any], lang: str = "en") -> Dict[str, Any]:
    """The chain's answer with what the one list accuses said in the list's own words: an element of it reads its sentence and its mark
    everywhere - the stage's table, the table of all of them, the plots' captions, the tabs - and never the check's own "behind its command's steps for a
    moment, delay 0.33 s" under a first page that says it ran away. `r` is not changed."""
    from svcore.chain import worst
    plain = lambda s: unit_off(s.replace("**", ""))                                          # noqa: E731
    every = [x for q in d["items"] for x in [q, *q["with"]]]
    of: Dict[str, Dict] = {}
    for q in every:
        for k in ([q["signals"][-1]] if q["signals"] and q["kind"] in OFF else []) + ([q["id"]] if q["id"].startswith("target:") else []):
            of.setdefault(k, q)
    if not of:
        return r

    def said(e: Dict) -> Optional[Dict]:
        if e.get("kind") == "target":
            return of.get("target:%s" % e["element"])
        ids = e.get("ids") or []
        return of.get(ids[1].split("/", 1)[-1]) if len(ids) == 2 and e.get("kind") not in ("units", "sweep", "pid") and "(achieved)" not in str(e["element"]) else None
    out, rows = {**r, "stages": {}}, {}
    for stage, st in r["stages"].items():
        els = []
        for e in st.get("elements") or []:
            q = said(e)
            if q:
                text = plain(text_of({**q, "with": []}, lang)).rstrip(".")
                name = plain(iso(_bare(q["signals"][-1]))) + " " if q["signals"] else ""
                n = {**(e.get("numbers") or {}), **({k: None for k in ("delay", "overshoot", "overshootUsual", "rise", "settling")} if q["kind"] in GONE else {})}
                e = {**e, "status": "error", "text": text[len(name):] if name and text.startswith(name) else text, "numbers": n, "listed": True}
                rows[(stage, e["element"])] = e
            els.append(e)
        out["stages"][stage] = {**st, "elements": els, **({"status": worst([x["status"] for x in els])} if any(x.get("listed") for x in els) else {})} if els else st
    out["table"] = [{**x, **{k: rows[(x["stage"], x["element"])][k] for k in ("status", "text", "listed")}} if (x["stage"], x["element"]) in rows else x for x in r["table"]]
    return out


def cards(store, rid: str, r: Dict[str, Any], d: Dict[str, Any], lang: str = "en") -> Dict[str, Dict[str, Any]]:
    """{stage: {ok: the answer where nothing departs ("" - not judged), cols, rows: [{cells, off, ids, t}], foot}} for the stages
    this recording has. `r`: run_chain's answer; `d`: departures of the same recording."""
    lg = lang if lang in W else "en"
    w = W[lg]
    sec, mm = (" s", " m") if lg == "en" else (" ש׳", " מ׳")
    every = [x for q in d["items"] for x in [q, *q["with"]]]
    place = {n: i for i, q in reversed(list(enumerate(every))) for n in q["signals"]}      # a signal's first departure in the order of weight
    name = lambda e: iso(str(e.get("label") or e["element"]))                              # noqa: E731
    sig = lambda i: i.split("/", 1)[1]                                                     # noqa: E731

    def found(e: Dict) -> Optional[Dict]:
        k = min((place[sig(i)] for i in e.get("ids") or [] if sig(i) in place), default=None)
        return every[k] if k is not None else None

    def worst(es: Sequence[Dict]) -> List[Dict]:
        far = lambda e: min((place[sig(i)] for i in e["ids"] if sig(i) in place), default=10 ** 6)       # noqa: E731
        return sorted(es, key=lambda e: (far(e), -RANK.get(e["status"], 0), str(e["element"])))

    def usual(v: Any, u: Any, how) -> str:
        if not isinstance(v, (int, float)):
            return "—"
        return w["usual"].format(v=how(v), u=how(u)) if isinstance(u, (int, float)) and abs(v) > 1.5 * abs(u) and how(u) != how(v) else how(v)

    def judged(j: Dict[str, Any]) -> str:
        """What svcore/nav_judge.py decided of a solution, in a word; nothing here judges it again."""
        if j.get("verdict") == "doubt":
            return w["doubt_sigma"].format(k=num(j["k"])) if j.get("by") == "sigma" else w["doubt"].format(d=num(j["limit"])) if j.get("limit") else w["doubt_"]
        return w["fine"] if j.get("verdict") == "ok" else w["unjudged"]

    def share(v: Any) -> str:
        return "—" if not isinstance(v, (int, float)) else "0" if v < 0.0005 else "%s %%" % num(100 * v)

    def loop_rows(es: Sequence[Dict]) -> List[Dict]:
        rows = []
        for e in worst(es):
            n, u = e["numbers"], unit_in(store, rid, sig(e["ids"][1]))
            q = found(e) or {}                           # one that stands off its command: the distance the headline says, not one more measure of it
            st = {"v": abs(q["stood"])} if q.get("stood") else n.get("steady") or {}
            rows.append({"cells": [name(e), "—" if n.get("delay") is None or (found(e) or {}).get("kind") in GONE else num(n["delay"]) + sec,
                                   over_text(n, lg),
                                   usual(st.get("v"), st.get("usual"), lambda x: _with(num(x), u)), share(n.get("atEnd"))],
                         "off": found(e) is not None, "ids": list(e["ids"]), "t": (found(e) or {}).get("t0")})
        return rows
    loop_cols = [w["loop"], w["delay"], w["over"], w["steady"], w["limit"]]
    out: Dict[str, Dict[str, Any]] = {}
    for stage, s in r["stages"].items():
        els = s["elements"]
        card: Dict[str, Any] = {"ok": "", "cols": [], "rows": [], "foot": ""}
        if stage == "guidance":
            legs = next(((e.get("numbers") or {}).get("legs") or [] for e in els if e.get("kind") == "path"), [])
            shape = next(((e.get("numbers") or {}).get("shape") for e in els if e.get("kind") == "path"), "")
            aims = [e for e in els if e.get("kind") == "target" and (e.get("numbers") or {}).get("miss") is not None]
            for lg_ in legs:
                at = lg_.get("tPass")
                how = "yes" if lg_["reached"] else "ahead" if lg_.get("unfinished") else "skip" if shape == "list" else "no"
                card["rows"].append({"cells": [w["wp"].format(k=lg_["k"]), "—" if lg_.get("pass") is None or how == "ahead" else num(lg_["pass"]) + mm, "—" if at is None else _secs(at), w[how]],
                                     "off": how in ("no", "skip"), "ids": [], "t": at})
            for e in aims:
                n = e["numbers"]
                card["rows"].append({"cells": [name(e), num(n["miss"]) + mm, _secs(n["t"]), w["yes" if e["status"] == "ok" else "no"]], "off": e["status"] != "ok", "ids": [], "t": n["t"]})
            got = [x["pass"] for x in legs if x["reached"] and x.get("pass") is not None]
            if card["rows"]:
                card["cols"] = [w["aim"], w["near"], w["at"], w["how"]]
                card["foot"] = w["within"].format(r=num(r["options"].get("wpRadius") or 0)) if legs and r.get("options") else ""
                if aims and aims[-1]["status"] == "ok":
                    card["ok"] = w["ok_target"].format(s=name(aims[-1]), d=num(aims[-1]["numbers"]["miss"]), t=_secs(aims[-1]["numbers"]["t"]))
                elif got and not any(x["off"] for x in card["rows"]):
                    card["ok"] = w["ok_ahead" if any(x.get("unfinished") for x in legs) else "ok_guidance1" if len(got) == 1 else "ok_guidance"].format(n=len(got), d=num(max(got)))
            else:
                es = _loops(els)
                card.update(cols=loop_cols if es else [], rows=loop_rows(es))
                card["ok"] = w["ok_loops1"].format(s=name(es[0])) if len(es) == 1 else w["ok_loops"].format(n=len(es)) if es else ""
        elif stage == "control":
            es = _loops(els)
            card.update(cols=loop_cols if es else [], rows=loop_rows(es))
            card["ok"] = w["ok_loops1"].format(s=name(es[0])) if len(es) == 1 else w["ok_loops"].format(n=len(es)) if es else ""
        elif stage == "actuators":
            es = [e for e in els if e.get("ids") and _judged(e) and e.get("kind") not in ("units", "sweep")]
            for e in worst(es):
                n, q, u = e.get("numbers") or {}, found(e), unit_in(store, rid, sig(e["ids"][-1]))
                what = "—"
                if q:                                    # its own sentence, without its name: the row has it
                    what = short_of({**q, "with": []}, lang)
                    for x in e["ids"]:
                        what = what.replace(iso(_bare(sig(x))) + " ", "", 1)
                held = n.get("atEnd") if n.get("atEnd") is not None else n.get("saturated")
                quick = fastest(*store.signal(e["ids"][-1])) if n.get("rateMax") else None          # of every sample it has, as its line shows it
                card["rows"].append({"cells": [name(e), share(held), "—" if not quick else _with(num(quick), u) + ("/s" if lg == "en" else "/ש׳"), what],
                                     "off": q is not None, "ids": list(e["ids"]), "t": (q or {}).get("t0")})
            card["cols"] = [w["act"], w["limit"], w["rate"], w["found"]] if card["rows"] else []
            card["ok"] = w["ok_actuators1"].format(s=name(es[0])) if len(es) == 1 else w["ok_actuators"].format(n=len(es)) if es else ""
        elif stage == "sensors":
            es = [e for e in els if _judged(e) and e.get("kind") != "units"]
            bad = [q for q in every if q["stage"] == "sensors"]
            off = [e for e in es if any(q for q in bad if name(e) in q["head"] or set(q["signals"]) & {sig(i) for i in e.get("ids") or []})]
            if len(bad) > 1:                             # (one is the answer itself)
                card["cols"] = [w["sensor"], w["found"]]
                card["rows"] = [{"cells": [iso(_bare(q["signals"][-1])) if q["signals"] else "—", short_of({**q, "with": []}, lang)], "off": True, "ids": ["%s/%s" % (rid, n) for n in q["signals"]], "t": q["t0"]} for q in bad]
            well = [name(e) for e in es if e not in off]
            if bad and well:
                card["foot"] = w["well"].format(list=", ".join(well))
            card["ok"] = w["ok_sensors1"].format(s=name(es[0])) if len(es) == 1 else w["ok_sensors"].format(n=len(es)) if es else ""
        elif stage == "navigation":
            a = r.get("answer") or {}
            if len(a.get("nav") or []) > 1 and a.get("ref"):
                card["cols"] = [w["sol"], w["most"].format(r=" / ".join(iso(x) for x in dict.fromkeys([a["ref"], *[x["of"] for x in a["nav"] if x.get("of")]]))), w["at"], w["judged"]]
                card["rows"] = [{"cells": [iso(x["name"]), num(x["max"]) + mm, _secs(x["t"]), judged(x.get("judge") or {})], "off": (x.get("judge") or {}).get("verdict") == "doubt", "ids": [], "t": x["t"]} for x in a["nav"]]
            said = a.get("said") or {}
            card["ok"] = said.get("head") or ""
            card["foot"] = " ".join(x for x in (said.get("lead"), said.get("against")) if x)
        elif stage == "sixdof":
            card["ok"] = w["ok_sixdof"] if els and els[0]["status"] == "ok" else ""
            turns = [i for i in (els[0].get("ids") or [] if card["ok"] else []) if "|" not in i and wraps(sig(i), store.signal(i)[1])]
            if turns:                                    # "no jumps" over a trace that goes from 0 to 360
                card["ok"] += w["north"].format(s=iso(_bare(sig(turns[0]))))
        if card["rows"] and card["cols"][-1] == w["found"] and all(x["cells"][-1] == "—" for x in card["rows"]):      # a column of dashes says nothing
            card["cols"] = card["cols"][:-1]
            for x in card["rows"]:
                x["cells"] = x["cells"][:-1]
        for x in card["rows"]:
            x["cells"] = [unit_off(c) for c in x["cells"]]
        card["ok"] = unit_off(card["ok"])
        out[stage] = card
    return out
