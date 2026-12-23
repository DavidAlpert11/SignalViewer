"""Rule L, the strip on top of Data and Results: a chip per round of a study that runs, or per ready table - each with its
runs, how many of its sets hold and its best by itself, whether it is counted and whether the star is in it - beside the
sentence (`computed_on`, svcore/counted.py). And what is only looked at (`shown`): the rows of what is not counted too."""
from __future__ import annotations

from dataclasses import replace
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from svcore import counted, ready_tables
from svcore import study as studies
from svcore.sweep.evaluate import Prepared, QuestionError, _goal_said, _judged_columns, _py, answer, prepare, source_of

CHIP = "#chip"
SHOW = 8                                     # more chips than this: the last ones, with the unticked ones and the star's


def of_row(df: pd.DataFrame, source: Optional[str], rounds: bool) -> np.ndarray:
    """Each row's chip: `r2` - its round; `t:design_A` - its ready table; "" - neither (the table a study began from)."""
    out = np.full(len(df), "", dtype=object)
    if source is not None and source in df.columns:
        s = df[source]
        has = s.notna().to_numpy()
        out[has] = ("t:" + s[has].astype(str)).to_numpy()
    if rounds:
        k = counted.round_numbers(df)
        at = k >= 0
        out[at] = np.char.add("r", k[at].astype(str)) if at.any() else out[at]
    return out


def _source(df: pd.DataFrame, cnt: Optional[counted.Counting]) -> Optional[str]:
    return source_of(df) if cnt is None else ready_tables.SOURCE if cnt.ready else None


def _each(table: pd.DataFrame, q: Dict, cnt: Optional[counted.Counting]) -> Dict[str, Dict[str, Any]]:
    """What each chip gives by itself - its own runs only, whatever is ticked: one question with the chip as a parameter
    more, so it costs one answer however many chips there are."""
    roles = {c: r for c, r in (q.get("roles") or {}).items()}
    used = set(_judged_columns(q)) | {c for x in q.get("conditions") or [] for c in (x.get("where") or {})}
    if not q.get("derived"):                 # only the outputs the goal and the limits read
        roles = {c: r for c, r in roles.items() if r != "output" or c in used}
    src = _source(table, cnt)
    if cnt is None and src is not None and roles.get(src) == "param":
        roles.pop(src)                       # (the chip says it)
    t = table.assign(**{CHIP: of_row(table, src, cnt is not None)})
    q2 = {**{k: v for k, v in q.items() if k not in ("robust", "study", "sources_not_counted")}, "roles": {**roles, CHIP: "param"}, "_also": True}
    if cnt is not None:
        q2["counting"] = replace(cnt, not_counted=set(), tables_not_counted=set())
    p = prepare(t, q2)
    if not p.n_sets:
        return {}
    a = answer(p, q2)
    d = a["data"]
    chip = p.df[CHIP].to_numpy()[p.first_row]
    holds, rank = d["#holds"] == 1, d["#rank"]
    out: Dict[str, Dict[str, Any]] = {}
    for c in pd.unique(chip):
        at = np.flatnonzero(chip == c)
        r = np.where(holds[at], rank[at], np.nan)
        best = None
        if np.isfinite(r).any():
            i = int(at[np.nanargmin(r)])
            best = {"values": {x: _py(d[x][i]) for x in p.params if x != CHIP}, "goal": _py(d["#goal"][i]) if "#goal" in d else None,
                    **({"score": _py(d["#score"][i])} if "#score" in d else {})}
        out[str(c)] = {"sets": int(len(at)), "holding": int(holds[at].sum()), "best": best,
                       # its sets ran only some of the scenarios (a round of the missing ones): no best by itself
                       "part": bool((d["#complete"][at] != 1).all())}
    return out


def star_of(p: Prepared, a: Dict, cnt: Optional[counted.Counting]) -> Optional[str]:
    """The chip the best is in: the newest of its runs."""
    rank = a["data"]["#rank"]
    if not np.isfinite(rank).any():
        return None
    df = p.df.loc[p.set_id == int(np.nanargmin(rank))]
    if cnt is None:
        return str(of_row(df, _source(df, cnt), False)[0])
    return str(of_row(df, _source(df, cnt), True)[int(np.argmax(counted.round_numbers(df)))])


def rounds_said(s: studies.Study, tid: str, points: List[Dict[str, Any]]) -> Dict[int, Dict[str, Any]]:
    """Details: when each round was sent, how it was chosen, what changed since the round before it (its inputs, by the
    study's names; the goal it was judged by)."""
    t = s.table(tid)
    goal = {p["round"]: _goal_text(p.get("goal")) for p in points if "round" in p}
    out: Dict[int, Dict[str, Any]] = {}
    before: Optional[List[str]] = None
    last = ""
    for r in s.history:
        now = list(dict.fromkeys(t.rename.get(c, c) for p in r.proposals if p.table == tid for c in p.values))
        g = goal.get(r.round, "")
        changed: Dict[str, Any] = {}
        if before is not None:
            changed = {"added": [c for c in now if c not in before], "removed": [c for c in before if c not in now]}
            changed = {k: v for k, v in changed.items() if v}
            if g and last and g != last:
                changed["goal"] = {"was": last, "now": g}
        out[r.round] = {"when": r.date, "how": str(r.extra.get("strategy") or ("start" if r.round == 1 else "")), "changed": changed or None,
                        "edited": r.extra.get("edited")}
        before, last = now or before, g or last
    return out


def _goal_text(g: Any) -> str:
    return g if isinstance(g, str) else "; ".join(str(x) for x in g.values()) if isinstance(g, dict) else "; ".join(map(str, g)) if isinstance(g, list) else ""


def strip(table: pd.DataFrame, p: Prepared, a: Dict, q: Dict, each: Dict[str, Dict[str, Any]], name: str = "",
          details: Optional[Dict[int, Dict[str, Any]]] = None) -> Dict[str, Any]:
    """The strip's answer. p, a: the question's own answer (what is ticked); each: `_each`, which no tick changes."""
    cnt = p.counting
    star = star_of(p, a, cnt)
    chips: List[Dict[str, Any]] = []

    def chip(key: str, head: Dict[str, Any]) -> None:
        e = each.get(key) or {}
        chips.append({**head, "sets": e.get("sets", 0), "holding": e.get("holding", 0), "best": e.get("best"), "part": bool(e.get("part")), "star": key == star})
    if cnt is not None:
        on = {"computed_on": a["computed_on"], "warnings": a["warnings"]}
        for r in cnt.ready:
            off = next((x for x in on["computed_on"].get("tables_not_counted", []) if x["id"] == r.id), None)
            chip(f"t:{r.id}", {"table": r.id, "name": r.name, "runs": r.rows, "counted": off is None, "can_count": r.matched,
                               **({"why": off["why"]} if off else {}), "missing": r.missing, "only": r.only, "joined": "rows"})
        for x in on["computed_on"]["per_round"]:
            k = x["round"]
            chip(f"r{k}", {"round": k, "runs": x["sent"], **{w: x[w] for w in ("back", "failed", "not_run", "unmatched", "waiting")},
                           "counted": x["counted"], "can_count": k not in cnt.left_out, **({"why": "left_out"} if k in cnt.left_out else {}),
                           **((details or {}).get(k) or {})})
        kind = "study"
    else:
        src, left = source_of(table), [str(x) for x in q.get("sources_not_counted") or []]
        on = counted.on_tables(table, src, left, [str(c) for c in _judged_columns(q)], _goal_said(q), [c["label"] for c in a["conditions"]], name)
        on["warnings"] = a.get("warnings", [])
        kind = "tables"
        if src is not None:
            of = table[src].astype(object).where(table[src].notna(), "").astype(str)
            some = {n: {str(c) for c in table.columns if c != src and g[c].notna().any()} for n, g in table.groupby(of, sort=False)}
            for x in [*on["computed_on"]["tables"], *on["computed_on"]["tables_not_counted"]]:
                rest = set().union(*(v for n, v in some.items() if n != x["id"])) if len(some) > 1 else some[x["id"]]
                chip(f"t:{x['id']}", {"table": x["id"], "name": x["name"], "runs": x["rows"], "no_result": x["no_result"], "counted": x["id"] not in left,
                                      "can_count": True, "missing": [], "only": sorted(some[x["id"]] - rest), "joined": "rows"})
            order = list(some)
            chips.sort(key=lambda c: order.index(c["table"]))
    many = len(chips)
    for i, c in enumerate(chips):                          # 8 at most in sight; an unticked one and the star's always
        c["hidden"] = many > SHOW and i < many - SHOW and c["counted"] and not c["star"]
    return {"kind": kind, "chips": chips if many > 1 else [], "one": chips[0] if many == 1 else None,
            "many": sum("round" in c for c in chips) > counted.MANY, "all_counted": all(c["counted"] or not c["can_count"] for c in chips), **on, "said": counted.said(on)}


def shown(table: pd.DataFrame, q: Dict, p: Prepared, a: Dict, show: Any) -> Tuple[Prepared, np.ndarray, np.ndarray]:
    """L4, looking: the runs of everything (show "all"), of one round ({"round": 2}) or one table ({"table": "design_A"}),
    counted or not. (the rows prepared as the question reads them, per row its set in the counted answer or -1, per row
    whether it is one of the counted rows). The numbers stay the counted answer's."""
    cnt = p.counting
    q2 = {**{k: v for k, v in q.items() if k not in ("study", "sources_not_counted")}, "show": show}
    if cnt is not None:
        q2["counting"] = replace(cnt, not_counted=set(), left_out=set(), tables_not_counted=set())
    one = None if show in (None, "all") else f"r{int(show['round'])}" if show.get("round") is not None else f"t:{show.get('table')}"
    if one is not None:
        table = table.loc[of_row(table, _source(table, cnt), cnt is not None) == one]
    if not len(table):
        raise QuestionError("There is no run to show: " + (f"round {show['round']}" if one and one[0] == "r" else "the table") + " has none here.")
    p2 = prepare(table, q2)
    key = _ids_as(p, p2)
    return p2, key, np.isin(p2.row_id, p.row_id)


def _ids_as(p: Prepared, p2: Prepared) -> np.ndarray:
    """Per row of p2: the set of p with the same parameters, -1 where there is none."""
    a, b = p.df[p.params].iloc[p.first_row], p2.df[p.params].iloc[p2.first_row]
    both = pd.concat([a, b], ignore_index=True)
    g = both.groupby(p.params, sort=False, dropna=False, observed=True).ngroup().to_numpy()
    at = np.full(int(g.max()) + 1 if len(g) else 1, -1, dtype=np.int64)
    at[g[:p.n_sets]] = np.arange(p.n_sets)
    return at[g[p.n_sets:]][p2.set_id]
