"""TR14 (prototype): the decision report - a Sweeps study across working assumptions, as one interactive page that walks
from the problem to the choice: design the problem, can each world be solved, what limits it, what if the assumption
is wrong, choose, check the choice.

Input: the result of svcore/sweep/transfer.transfer() (or transfer_spec) - the same `r` the Across report reads. The
page needs every set's runs at every value, `r["every"]` (TR6); past MAX_EVERY runs it is None and the page cannot be
made (raise the cap, or a later version sends per set x world aggregates instead of runs).

Numbers: the page works the answer out again in the browser from the runs, by the same rules as svcore/sweep/evaluate.py
(a set holds in a world when it ran every kept scenario combination and every condition's worst case is inside its
limit; ranked by the goal's worst case). `check` carries the app's own answer per world (perValue: sets holding, the
best goal) and the page says whether it agrees - with the settings as sent. Anything the user changes on the page is a
what-if on the same runs; nothing is written back.

Not carried yet (the page shows the study as fixed for these): conditions with mode "atLeast" / "only", "in"
conditions, "or" combining, objectives / Pareto ranking, the robust tolerance (S06).

    page = sweep_decision.page(r, lang="en", title=None, source="study.svstudy")
    open("decision.html", "w", encoding="utf-8").write(page)
"""
import json
import math
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

TEMPLATE = os.path.join(os.path.dirname(__file__), "templates", "decision.html")
SLOT = "__SV_DECISION_SPEC__"
EDITABLE_OPS = ("<=", "<", ">=", ">")


class DecisionError(ValueError):
    pass


def _py(v: Any) -> Any:
    if isinstance(v, float):
        if not math.isfinite(v):
            return None
        return int(v) if v.is_integer() and abs(v) < 2 ** 53 else v
    return v


def spec(r: Dict[str, Any], lang: str = "en", title: Optional[str] = None, source: Optional[str] = None,
         words: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """The page's one JSON block from an Across result."""
    every = r.get("every")
    if not every or not every.get("runs"):
        raise DecisionError("The decision report needs every set's runs at every value; this study has too many runs "
                            "for one page (MAX_EVERY)")
    params: List[str] = list(r["params"])
    scen: List[str] = [c for c in r.get("scenarios") or [] if c not in (r.get("columns") or [])]
    assume: List[str] = list(r.get("columns") or [r["column"]])
    outputs: List[str] = list(r.get("outputs") or [])
    goal = r["goal"]
    if goal["column"] not in outputs:
        outputs.insert(0, goal["column"])
    conds = []
    for c in r.get("conditions") or []:
        if c.get("op") in EDITABLE_OPS and c.get("limit") is not None:
            conds.append({"column": c["column"], "op": c["op"], "limit": _py(float(c["limit"])), "label": c.get("label")})
    columns = list(dict.fromkeys([*params, *scen, *assume, *outputs]))
    runs = every["runs"]
    rows = [[_py(run.get(c)) for c in columns] for run in runs]
    combos = r.get("combos") or [[v] for v in r.get("values") or []]
    check = []
    for pv, combo in zip(r.get("perValue") or [], combos):
        check.append({"world": [_py(x) for x in combo], "holding": int(pv.get("holding") or 0),
                      "best": _py(pv.get("best")) if pv.get("best") is not None else None})
    return {
        "version": 1, "lang": lang,
        "title": title or f"Choosing {', '.join(params)} under uncertain {', '.join(assume)}",
        "source": source, "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "params": params, "scenarios": scen, "assume": assume, "outputs": outputs,
        "order": {c: [_py(x) for x in v] for c, v in (r.get("order") or {}).items()} or None,
        "goal": {"column": goal["column"], "direction": goal.get("direction", "min")},
        "conditions": conds, "columns": columns, "rows": rows, "check": check, "words": words or {},
    }


def page(r: Dict[str, Any], **kw: Any) -> str:
    """The page: the template with the study's JSON in its one slot (</ escaped so it cannot close the script)."""
    with open(TEMPLATE, encoding="utf-8") as f:
        html = f.read()
    data = json.dumps(spec(r, **kw), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    if SLOT not in html:
        raise DecisionError("decision.html has no data slot")
    return html.replace(SLOT, data, 1)
