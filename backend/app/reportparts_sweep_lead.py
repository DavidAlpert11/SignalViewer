"""How the report's [[sweep]] opens (owner, 2026-12-24: the main thing first): the decision and its reason - or that nothing was
chosen yet, and the best so far -, what it was judged on, whether it is solid, what would change it, and the one picture. The
rest is under one heading, *How it was done*. The facts are the page's own (svcore/sweep/conclusion.py), as on the page for
the boss (frontend/src/sweeps/bossParts.ts) and in its words (report_words.py)."""
from typing import Any, Dict, List, Optional

from app.reportparts_base import Part


def conclusion_of(req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The conclusion of the table's answer; None: there is none to open with (no goal, the table gone)."""
    from app.routes.sweep_conclusion import ConclusionReq, _of
    from svcore.sweep import conclusion as concluding
    q = {**(req.get("question") or {}), **(req.get("decision") or {})}
    if not (q.get("goal") or {}).get("column"):
        return None
    try:
        p, a, q, s, t = _of(ConclusionReq(id=str(req.get("id") or ""), question=q))
        return concluding.conclusion(p, a, q, s, t)
    except Exception:          # noqa: BLE001 - the part says itself what is wrong with the table or the question
        return None


def lead(p: Part, c: Dict[str, Any], picture: Any = None) -> bool:
    """Written: True. A state with no best (none holds, no scenario in common) is the part's own first line."""
    from app.report_words import WORDS
    from svcore.sweep.conclude import exact, show, worded
    if not c.get("best") or c["state"] in ("none_holds", "by_scenario", "no_goal"):
        return False
    W = WORDS.get(p.lang) or WORDS["en"]

    def said(x: Optional[Dict[str, Any]]) -> str:
        text = worded(x["code"], x["args"], W, "cc_") if x else ""
        out = text.replace("✓", W["cc_the_chosen"])        # (its mark is the screen's)
        return out[:1].upper() + out[1:] if text.startswith("✓") else out

    def sets(v: Dict[str, Any]) -> str:
        return ", ".join("%s %s" % (k, exact(x)) for k, x in v.items())
    d, best, goal = c.get("chosen"), c["best"], next(iter(c["best"]["goals"]), "")
    own = d["set"] if d else best["values"]
    k = next((i for i, x in enumerate(c["places"]) if all(x["values"].get(n) == v for n, v in own.items())), -1)
    p.say("**%s**%s" % (W["bpChose"].format(set=sets(d["set"])) if d else W["bpNotYet"], (" - " + d["why"]) if d and d["why"] else ""))
    if not d:
        p.say(W["bpNotYetWhy"].format(set=sets(best["values"])))
    now = d.get("now") if d else None
    text = [said(best["judged"]) if not d else said((now or {}).get("judged")),
            said((now or {}).get("said") if d else c["places"][0]["said"]), *map(said, c["said"])]
    if d and d["said"]["code"] != "chosen_stands":
        text.append(said(d["said"]))
    own = now if d else c["places"][0]                    # where it was measured, when not everywhere; every limit with what is left to it
    if own:
        text += [said(own["measured"]["said"]), *(said(x["said"]) for x in own["limits"] if x["column"] != goal or x["near"])]
    if d and d.get("why_not"):
        text.append(said(d["why_not"]["said"]))
    p.say(" ".join(x for x in text if x))
    change: List[str] = []
    if d and now:                                         # W2: about the chosen one, by its own runs - or it is not said
        change = [said(x) for x in d["changes"]["said"] if x["code"] != d["said"]["code"]]
    for x in c["assumptions"] if not d and k >= 0 else []:
        for v in x["values"]:
            here = v["places"][k]
            if not here["run"] or here["holds"] is not False:
                continue
            other = next((i for i, y in enumerate(v["places"]) if i != k and y["run"] and y["holds"]), None)
            line = W["bpIf"].format(c=x["column"], v=exact(v["value"]), goal=goal, then=show(here["goal"]))
            if other is not None:
                line += " " + W["bpThen"].format(set=sets(c["places"][other]["values"]), v=show(v["places"][other]["goal"])) + (W["rvNothingBeside"] if c["places"][other]["stands"] == "single" else "") + "."
            change.append(line)
    if change:
        p.say(" ".join(change))
    if isinstance(picture, dict) and str(picture.get("png") or "").startswith("data:image/png;base64,"):
        p.say("![%s](%s)" % (str(picture.get("caption") or "").replace("[", "(").replace("]", ")"), picture["png"]))
    return True
