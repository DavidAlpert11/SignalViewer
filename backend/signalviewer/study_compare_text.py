"""`study-compare` as text: the answer of svcore/study_compare.py in lines (the page says the same: frontend sweeps/compareStudies.ts)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

GROUPS = {"program": "the program", "params": "the parameters", "fixed": "the fixed values", "conditions": "the conditions on the inputs", "scenarios": "the scenarios", "limits": "the limits",
          "goal": "the goal", "chosen_by": "how runs are chosen", "rounds": "the rounds and runs"}
WORDS = {"yes": "yes", "table": "a ready table", "demo": "the demo's own program", "between": "and between them", "no_goal": "no goal"}
PICTURE = {"systems": "several systems", "goal": "the goals are not the same", "scaled": "each score is on a scale of its own", "params": "no parameter is in all of them", "one": ""}


def num(v: Any) -> str:
    return f"{v:.5g}" if isinstance(v, float) else str(v)


def cell(c: Optional[Dict[str, Any]]) -> str:
    if c is None:
        return "-"
    if c.get("words"):
        return " ".join(f"[{w}]" if i in (c.get("marks") or []) else w for i, w in enumerate(c["words"]))
    code = c.get("code") or ""
    said = WORDS.get(code) or code.split("_", 1)[-1].replace("_", " ")
    return ", ".join(x for x in (c["text"], said) if x)


def reason(w: Dict[str, Any], a: str, b: str) -> str:
    code = w["code"]
    if code == "limits":
        said = []
        for x in w["limits"]:
            has = [f"{who} has {x['name']} {v or ''}".rstrip() if there else f"{who} has no limit on {x['name']}" for who, v, there in ((a, x["first"], x["in_first"]), (b, x["this"], x["in_this"]))]
            said.append(", ".join(has))
        return "the limits differ: " + "; ".join(said)
    if code == "scenarios":
        return f"they ran other scenarios: {w['name']} {w['first'] or '-'} in {a}, {w['this'] or '-'} in {b}"
    if code in ("goal", "direction", "judged"):
        what = {"goal": "the goals differ", "direction": "the goal goes the other way", "judged": "the goal is judged in another way"}[code]
        return f"{what}: {w['first']} in {a}, {w['this']} in {b}"
    return {"no_goal": "a goal is not set" + ("" if w.get("both") else f" in {a if w.get('first') else b}"), "systems": "they are not about the same systems", "front": "one looks for the whole front, the other for one best",
            "scaled": "several results are weighed together, each study on a scale of its own", "samples": "their random samples are judged in another way"}.get(code, code)


def _winner(v: Dict[str, Any], name: List[str], what: str) -> str:
    if v["equal"]:
        return f"{what}: the same goal"
    if v["better"] is None:
        return f"{what}: no combination of any of them meets the limits"
    return f"{what}: {name[v['better']]} is better" + (f" by {num(v['by'])}" if v["by"] is not None else ": only it has a combination that meets the limits")


def lines(d: Dict[str, Any]) -> List[str]:
    name = [f"{'ABC'[i]} ({x['name']})" for i, x in enumerate(d["studies"])]
    out: List[str] = []
    for n, x in zip(name, d["studies"]):
        said = x["error"] or x["why"] or f"{x['tried']} combinations, {x['meet']} meet the limits; {x['runs']} runs in {x['rounds']} rounds"
        out.append(f"{n}  {x['path']}: {said}" + ("; it is running now" if x["running"] else ""))
        out += [f"  its {r['was']} is {r['name']} here (one column of the program's file)" for r in x["renamed"]]
    out.append("What differs:")
    out += [f"  {(r['key'].replace('_', ' ') + ' ' + r['name']).strip()}: " + " | ".join(cell(c) for c in r["cells"]) for r in d["differs"]] or ["  nothing"]
    if d["same"]:
        out.append("Nothing differs in: " + ", ".join(GROUPS[g] for g in d["same"]))
    for n, x in zip(name, d["studies"]):
        b = x["best"]
        if not b:
            continue
        out.append(f"{'Best' if b['meets'] else 'No combination meets the limits; the closest'} of {n}: " + ", ".join(f"{k}={num(v)}" for k, v in b["values"].items())
                   + (f" ({b['goal_name'] or 'score of them all, less is better'}: {num(b['goal'])})" if b["goal"] is not None else ""))
        out += [f"  {k}: {num(v['lo'])}" + (f" to {num(v['hi'])}" if v["hi"] != v["lo"] else "") for k, v in b["results"].items()]
        out += [f"  {q['limit']}: " + ("not known" if q["met"] is None else "met" if q["met"] else "BROKEN") + (f", by {num(q['by'])}" if q["by"] is not None else "") for q in b["limits"]]
    v = d["verdict"]
    if v["first"] is not None:
        first = name[v["first"]]
        for i, why in v["why"].items():
            out.append(f"{name[int(i)]} cannot be held against {first}: " + "; ".join(reason(w, first, name[int(i)]) for w in why))
        if len(v["compared"]) > 1:
            out.append(_winner(v, name, "Which is better"))
    f = d["by_first"]
    if f:
        first = name[v["first"]]
        for n, x in zip(name, f["sides"]):
            if x is None:
                continue
            if x["missing"] or x.get("why"):
                out.append(f"By the limits of {first}: {n} has no {', '.join(x['missing'])}" if x["missing"] else f"By the limits of {first}: {n}: {x['why']}")
                continue
            best = "no combination meets them" if not x["best"] else "its best meets them" if x["same"] else "its best is " + ", ".join(f"{k}={num(w)}" for k, w in x["best"]["values"].items()) \
                + (f" ({num(x['best']['goal'])})" if x["best"]["goal"] is not None else "")
            broken = [q["limit"] for q in x["limits"] if q["met"] is False]
            out.append(f"By the limits of {first}: {n}: {best}" + (f" (what is best above breaks {', '.join(broken)})" if broken else ""))
        if len(f["compared"]) > 1:
            out.append(_winner(f, name, f"By the limits of {first}"))
    return out
