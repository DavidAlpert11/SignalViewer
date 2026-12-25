"""How the report's [[sweep]] opens (owner, 2026-12-24: the main thing first): the decision and its reason - or that nothing was
chosen yet, and the best so far -, what it was judged on, whether it is solid, what would change it, and the one picture. The
rest is under one heading, *How it was done*. The facts are the page's own (svcore/sweep/conclusion.py), as on the page for
the boss (svcore/sweep/boss_page.py) and in its words (report_words.py)."""
import re
from typing import Any, Dict, List, Optional

from app.reportparts_base import Part


def conclusion_of(req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The conclusion of the table's answer; None: there is none to open with (nothing asked, the table gone)."""
    from app.routes.sweep_conclusion import ConclusionReq, _of
    from svcore.sweep import conclusion as concluding
    from svcore.sweep.evaluate import said_of_tables
    q = {**(req.get("question") or {}), **(req.get("decision") or {})}
    if not (q.get("goal") or {}).get("column") and not q.get("conditions"):
        return None
    try:
        p, a, q, s, t = _of(ConclusionReq(id=str(req.get("id") or ""), question=q))
        c = concluding.conclusion(p, a, q, s, t)
        c["computed_on"] = a.get("computed_on") or said_of_tables(p, q, [x["label"] for x in a["conditions"]], str(req.get("title") or ""))["computed_on"]
        return c
    except Exception:          # noqa: BLE001 - the part says itself what is wrong with the table or the question
        return None


def _in_words(text: str, W: Dict[str, str]) -> str:
    """The marks are the screen's: here each in words (Hebrew: joined to the word it follows - "מ-✓" is "מהצירוף שנבחר")."""
    text = re.sub(r"(?<=\w)\.(csv|tsv|txt|xlsx?|parquet|mat|h5)\b(?=[\s,.;)]|$)", "", text)            # (a table by its own name)
    for mark, word in (("★", W["cc_the_best"]), ("○", W["cc_the_first"]), ("✓", W["cc_the_chosen"])):
        if word.startswith("ה"):
            text = text.replace("מ-" + mark, "מ" + word).replace("ל-" + mark, "ל" + word[1:]).replace("ב-" + mark, "ב" + word[1:])
        text = text.replace(mark, word)
    return text


def picture_of(req: Dict[str, Any], c: Dict[str, Any], lang: str) -> Optional[Dict[str, str]]:
    """The one picture, as on the page for the boss - drawn by the same maker: {png, caption}; None: there is none."""
    import base64

    from app import boss_file
    from app.routes.sweep_conclusion import ConclusionReq, _of
    from svcore.sweep import boss_page
    try:
        p, a, q, s, t = _of(ConclusionReq(id=str(req.get("id") or ""), question={**(req.get("question") or {}), **(req.get("decision") or {})}))
        page = boss_page.page(p, a, q, c, boss_file.words(lang), lang, s, t)
        svg = page.svg()
        return {"png": "data:image/png;base64," + base64.b64encode(boss_file.raster(svg)).decode(), "caption": page.caption} if svg else None
    except Exception:          # noqa: BLE001 - the part without it
        return None


def _worded(code: str, args: Dict[str, Any], W: Dict[str, str]) -> str:
    """A sentence of the conclusion in these words; with names in Hebrew each beside its own number, whatever stands next to it."""
    from svcore.sweep.boss_page import Words
    from svcore.sweep.conclude import worded
    from svcore.sweep.naming import HE
    return Words(W, "he" if HE.search(W["cc_it"]) else "en").said({"code": code, "args": args}) if HE.search(str(args)) else worded(code, args, W, "cc_")


def _line(x: Dict[str, Any], W: Dict[str, str]) -> str:
    """A line of the head as a sentence, its marks in words."""
    text = _in_words(" · ".join(_worded(y["code"], y["args"], W).rstrip(". ") for y in x["parts"]), W)
    code = x["parts"][0]["code"]
    if code == "h_set" and x.get("mark") in ("star", "luck", "none"):
        text = "%s: %s" % (W["cc_the_first" if x["mark"] == "none" else "cc_the_best"], text)
        code = ""
    return (text[:1].upper() + text[1:] if code not in ("h_set", "h_val") else text) + "."


def head_line(h: Dict[str, Any], lang: str) -> str:
    """The head in one line, for [[summary]]: the title - of a combination alone, with what it gives."""
    from app.report_words import WORDS
    W = WORDS.get(lang) or WORDS["en"]
    title = _line({"parts": [h["title"]]}, W).rstrip(".")
    return title + (": " + _line(h["lines"][0], W).rstrip(".") if h["title"]["code"] == "h_set" and h["lines"] else "")


def lead(p: Part, c: Dict[str, Any], picture: Any = None, short: bool = False, mine: str = "", on: Optional[Dict[str, Any]] = None) -> None:
    """The head (_head); mine: *My conclusion*, as the user wrote it beside the page for the boss (K6); what it was computed on, in
    the page's own sentence - the rounds and the tables counted, those not (on: counted.computed_on); the picture."""
    from app.report_words import WORDS
    from svcore import counted
    from svcore.sweep import boss_page
    words = WORDS.get(p.lang) or WORDS["en"]
    own = bool(mine.strip()) and not c.get("chosen")      # nothing was chosen: his words are the conclusion, first
    said = "**%s:** %s" % (words["tpBossMine"], mine.strip())
    if own:
        p.say(said)
    whole = _head(p, c, short, own)
    if mine.strip() and not own:
        p.say(said)
    if on:
        text = boss_page.computed_said(boss_page.Words(words, p.lang), on, len(on["rounds"]) + len(on["not_counted"]) > counted.MANY)
        p.say(re.sub("[\u2066-\u2069]", "", text))
    if whole and isinstance(picture, dict) and str(picture.get("png") or "").startswith("data:image/png;base64,"):
        p.say("![%s](%s)" % (str(picture.get("caption") or "").replace("[", "(").replace("]", ")"), picture["png"]))


def _head(p: Part, c: Dict[str, Any], short: bool, mine: bool = False) -> bool:
    """The head of the conclusion (svcore/sweep/headline.py), whatever its state - the one verdict of the part: the decision and
    its reason, or that nothing was chosen and the best so far, or why there is no best yet. Then what it stands on. short: the
    head alone. mine: the person's own conclusion stands above (never beside it that there is none). Whether there is one the picture is of."""
    from app.report_words import WORDS
    from svcore.sweep.naming import HE, called, set_in_order
    from svcore.sweep.conclude import exact, show
    W = WORDS.get(p.lang) or WORDS["en"]
    h, d, best = c["head"], c.get("chosen"), c.get("best")

    def said(x: Optional[Dict[str, Any]]) -> str:
        text = _worded(x["code"], x["args"], W) if x else ""
        out = _in_words(text, W)
        return out[:1].upper() + out[1:] if text[:1] in "✓★○" else out

    def sets(v: Dict[str, Any], of: Any = None) -> str:
        """of: the table it is from (the conclusion says it beside the values): "Kp 2.85, Ki 0.68 (design_A)", as every screen."""
        text = called(v, of)
        return set_in_order(text) if HE.search(text) else text
    notes = [said(x) + "." for x in h["notes"]]
    now = d.get("now") if d else None
    if d:
        p.say("**%s**%s" % (W["bpChose"].format(set=sets(d["set"], d.get("table") or (now or {}).get("table"))), " - " + d["why"] if d["why"] else ""))
    elif best and h["mark"] in ("star", "luck"):
        if not mine:
            p.say("**%s**" % W["bpNotYet"])
        p.say(W["bpMineBest" if mine else "bpNotYetWhy"].format(set=sets(best["values"], best.get("table"))))
        if h["title"]["code"] != "h_set":                 # (the lowest is not solid: both, with their numbers)
            p.say(" ".join([_worded(h["title"]["code"], h["title"]["args"], W) + ".", *(_line(x, W) for x in h["lines"])]))
    else:
        p.say("**%s**" % _worded(h["title"]["code"], h["title"]["args"], W))
        text = " ".join([*(_line(x, W) for x in h["lines"]), *notes])
        if text:
            p.say(text)
        return False
    if short or d and not now:
        p.say(" ".join([*(_line(x, W) for x in h["lines"] if h["title"]["code"] == "h_set"), *notes]))
        return False
    goal = next(iter((now or best or {}).get("goals") or {}), "")
    own_set = d["set"] if d else (best or {})["values"]
    k = next((i for i, x in enumerate(c["places"]) if all(x["values"].get(n) == v for n, v in own_set.items())), -1)
    own: Dict[str, Any] = (now or {}) if d else c["places"][0]                    # where it was measured, when not everywhere; every limit with what is left to it
    text_ = [said(own["judged"] if d else (best or {})["judged"])] if d or h["title"]["code"] == "h_set" else []
    if d or h["title"]["code"] == "h_set":              # several goals: each one's number, it was ranked by them all
        limited = {x["column"] for x in own["limits"]}
        others = [(n, v) for n, v in list((own.get("goals") or {}).items())[1:] if v is not None and n not in limited]
        text_ += [said(c["judged_on"]["repeats"]["said"])] if (c.get("judged_on") or {}).get("repeats") else []
        text_ += [" · ".join(_worded("h_val", {"goal": n, "then": v}, W) for n, v in others) + "."] if others else []
    text_ += [said(own["said"])] if d or h["title"]["code"] == "h_set" else []
    text_ += [said(x) for x in c["said"]] if not d or now and now["is"] == 1 else []
    if d and d["said"]["code"] != "chosen_stands":
        text_.append(said(d["said"]))
    # (each limit, but those the head's lines, printed above, told already)
    told = {y["args"].get("column") for x in h["lines"] for y in x["parts"] if not d and h["title"]["code"] != "h_set" and x["set"] == own["set"]}
    text_ += [said(own["measured"]["said"]), *(said(x["said"]) for x in own["limits"] if x["column"] not in told and (x["column"] != goal or x["near"]))]
    if d and len(h["lines"]) > 1 and not (d.get("why_not") and h["lines"][1]["mark"]) and h["lines"][1]["set"] != own["set"] and h["lines"][1]["parts"][0]["code"] != (own["said"] or {}).get("code"):
        text_.append(_line(h["lines"][1], W))             # what the best is beside it, or why there is none yet
    text_ += notes
    if d and d.get("why_not"):
        text_.append(said(d["why_not"]["said"]))
    p.say(" ".join(x for x in text_ if x))
    change: List[str] = []
    if d and now:                                         # W2: about the chosen one, by its own runs - or it is not said
        change = [said(x) for x in d["changes"]["said"] if x["code"] != d["said"]["code"]]
    for x in c["assumptions"] if not d and k >= 0 else []:
        for v in x["values"]:
            here = v["places"][k]
            if not here["run"] or here["holds"] is not False:
                continue
            other = next((i for i, y in enumerate(v["places"]) if i != k and y["run"] and y["holds"]), None)
            line = W["bpIfBy"].format(c=x["column"], v=exact(v["value"]), items=", ".join(map(said, here["by"]))) if here.get("by") else W["bpIf"].format(c=x["column"], v=exact(v["value"]), goal=goal, then=show(here["goal"]))
            if other is not None:
                line += " " + W["bpThen"].format(set=sets(c["places"][other]["values"], c["places"][other].get("table")), v=show(v["places"][other]["goal"])) + (W["rvNothingBeside"] if c["places"][other]["stands"] == "single" else "") + "."
            change.append(line)
    if change:
        p.say(" ".join(change))
    return True
