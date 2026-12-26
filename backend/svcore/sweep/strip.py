"""Rule L, the strip on top of Data and Results: a chip per round of a study that runs, or per ready table - each with its
runs, how many of its sets hold and its best by itself, whether it is counted and whether the star is in it - beside the
sentence (`computed_on`, svcore/counted.py). And what is only looked at (`shown`): the rows of what is not counted too."""
from __future__ import annotations

from dataclasses import replace
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from svcore import counted, ready_tables
from svcore import study as studies
from svcore.sweep.bounds import bounded
from svcore.sweep.derived import DerivedError
from svcore.sweep.evaluate import Prepared, QuestionError, _judged_columns, _py, answer, filtered_rounds, goals_of, prepare, said_of_tables, source_of

CHIP = "#chip"
SCENARIOS = 30                               # ... of a compared table told one by one
SHOW = 8                                     # more chips than this: the last ones, with the unticked ones and the star's


def first_whole(d: Dict[str, Any]) -> Optional[int]:
    from svcore.sweep.conclude import first_whole as f
    return f(d)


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
        q2["counting"] = replace(cnt, not_counted=set(), tables_not_counted=set(), asked=[])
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
        best, part = None, False
        if np.isfinite(r).any():
            i = int(at[np.nanargmin(r)])
            part = cnt is None and d["#complete"][i] != 1              # (as the headline: the first ran in some scenarios only - no best over all)
            best = {"values": {x: _py(d[x][i]) for x in p.params if x != CHIP}, "goal": _py(d["#goal"][i]) if "#goal" in d else None, "goals": goals_of(a, i),
                    **({"score": _py(d["#score"][i])} if "#score" in d else {})}
        out[str(c)] = {"sets": int(len(at)), "holding": int(holds[at].sum()), "best": best,
                       # its sets ran only some of the scenarios (a round of the missing ones): no best by itself
                       "part": bool((d["#complete"][at] != 1).all()) or part}
    return out


def _counts_as(p: Prepared, a: Dict, cnt: Optional[counted.Counting], chips: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """A counted chip's best is the best of what counts of it - a person reads 13.1 on a chip beside a star of 13.18 as a
    mistake. Its best by itself (`own_best`) is kept with why it is not: {code: run_again, args: {round, goal, own}} - a newer
    round ran that combination too, and its result counts (A1, A3)."""
    if cnt is None or not len(p.df):
        return chips
    d, rank = a["data"], a["data"]["#rank"]
    of, rounds = of_row(p.df, _source(p.df, cnt), True), counted.round_numbers(p.df)
    out = {}
    for key, e in chips.items():
        own = e.get("best")
        sets = np.unique(p.set_id[of == key])
        out[key] = e
        if own is None or not len(sets):
            continue
        at = np.flatnonzero(np.logical_and.reduce([[_py(v) == own["values"].get(c) for v in d[c]] for c in p.params])) if p.params else np.zeros(0, int)
        if len(at) and at[0] in sets:
            continue                                 # it counts (or a tie of it does)
        r = np.where(np.isfinite(rank[sets]), rank[sets], np.nan)
        i = int(sets[np.nanargmin(r)]) if np.isfinite(r).any() else None
        best = None if i is None else {"values": {c: _py(d[c][i]) for c in p.params}, "goal": _py(d["#goal"][i]) if "#goal" in d else None, "goals": goals_of(a, i),
                                       **({"score": _py(d["#score"][i])} if "#score" in d else {})}
        from svcore.sweep.conclude import exact, said
        where = ", ".join(f"{c} {exact(v)}" for c, v in own["values"].items())
        why: Dict[str, Any] = {"code": "not_counted", "args": {"own": own["goal"]}, "said": said("chip_out", then=own["goal"], set=where)}
        if len(at):
            j = int(at[0])
            why = {"code": "run_again", "args": {"round": int(rounds[p.set_id == j].max()), "goal": _py(d["#goal"][j]) if "#goal" in d else None, "own": own["goal"]}}
            why["said"] = said("chip_again", then=own["goal"], set=where, round=why["args"]["round"], now=why["args"]["goal"])
        out[key] = {**e, "best": best, "own_best": own, "why_not": why}
    return out


def star_best(p: Prepared, a: Dict) -> Dict[str, Any]:
    d, i = a["data"], int(first_whole(a["data"]) or 0)
    return {"values": {c: _py(d[c][i]) for c in p.params}, "goal": _py(d["#goal"][i]) if "#goal" in d else None, "goals": goals_of(a, i),
            **({"score": _py(d["#score"][i])} if "#score" in d else {})}


def star_of(p: Prepared, a: Dict, cnt: Optional[counted.Counting]) -> Optional[str]:
    """The chip the best is in: the newest of its runs."""
    i = first_whole(a["data"])
    if i is None:                                          # (C4: each measured in some scenarios only - no star over them)
        return None
    df = p.df.loc[p.set_id == i]
    if cnt is None:
        return str(of_row(df, _source(df, cnt), False)[0])
    return str(of_row(df, _source(df, cnt), True)[int(np.argmax(counted.round_numbers(df)))])


def how_chosen(r: studies.Round) -> str:
    """How a round's sets were chosen, as a code of the page's words: the start's own pick (`start_all`, `start_first`,
    `start_spread`, `start_where`) is not *the next of the values typed*; `sets`: exactly the ones the user chose."""
    how, pick = str(r.extra.get("strategy") or ""), r.extra.get("pick")
    if how == "pool" and isinstance(pick, dict) and r.proposals and r.proposals[0].reason == "start":
        return f"start_{pick.get('how') or 'first'}"
    if how == "manual" and isinstance(r.extra.get("sets"), int):
        return "sets"
    return how or ("start" if r.round == 1 else "")


def rounds_said(s: studies.Study, tid: str, points: List[Dict[str, Any]]) -> Dict[int, Dict[str, Any]]:
    """Details: when each round was sent, how it was chosen, what changed since the round before it (its inputs, by the
    study's names; the goal it was judged by)."""
    t = s.table(tid)
    from svcore import loop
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
            was_, now_ = loop.goal_parts(last, tid), loop.goal_parts(g, tid)
            if was_ and now_ and not loop.no_goal(last) and not loop.goal_same(last, g, s):
                changed["goal"] = {"was": was_, "now": now_}
        out[r.round] = {"when": r.date, "how": how_chosen(r), "changed": changed or None,
                        "edited": r.extra.get("edited")}
        before, last = now or before, g or last
    return out


def _own_inputs(df: pd.DataFrame, known: Sequence[str]) -> List[str]:
    """The inputs of an added table that the study does not have (a Kd): by them its rows are combinations of their own, not repeats of one another."""
    from svcore.sweep.columns import describe
    d = df.drop(columns=[c for c in ("round", "state", "run_id", ready_tables.SOURCE) if c in df.columns])
    return [c["name"] for c in describe(d) if c["role"] == "param" and c["name"] not in known]


def beside(s: studies.Study, t: studies.TableSpec, r: ready_tables.Ready, p: Prepared, q: Dict) -> Dict[str, Any]:
    """N1, a table only compared: its best beside the study's, on the scenarios both have - with other scenarios on one side,
    a row per scenario too. {sets, holding, best, beside: {scenarios, of, best (the study's there), each: [{at, best, study}]},
    not_checked: the limits' columns it lacks}. No number of the study depends on it.
    Each side's best is a combination of its own inputs, all of them: one that only the other has makes no two of its combinations one - the worst of an
    unmatched mode was "the study's best", beside its chip with another. The study's obeys its every limit, the table's those it has a column of."""
    from svcore import table_match
    df = bounded(ready_tables.rows_of(r, s.folder, list(table_match._needs(s, t))), q)
    df.attrs = {}                                         # (what was noticed is by the rows of the whole table)
    lack = [c for c in _judged_columns(q) if c not in df.columns]
    goal = (q.get("goal") or {}).get("column")
    roles = {c: x for c, x in (q.get("roles") or {}).items() if c in p.df.columns}
    same = {k: v for k, v in q.items() if k in ("goal", "combine", "objectives", "outputAgg")}
    ours_q = {**same, "_also": True, "roles": roles, "conditions": q.get("conditions") or [], "strict": True, **({"options": q["options"]} if q.get("options") else {})}
    its_q = {**same, "_also": True, "strict": False, "conditions": [c for c in q.get("conditions") or [] if c.get("column") not in lack],
             "roles": {**{c: x for c, x in roles.items() if c in df.columns}, **{c: "param" for c in _own_inputs(df, list(q.get("roles") or {}))}}}
    out: Dict[str, Any] = {"sets": 0, "holding": 0, "best": None, "beside": None, "not_checked": [c for c in lack if c != goal]}
    if goal in lack or any(o.get("column") in lack for o in q.get("objectives") or []) or "param" not in its_q["roles"].values():
        return out
    ours = p.df if p.back is None else p.df.loc[p.back]
    holds = [c for c in p.holds if c in df.columns]

    def best(d: pd.DataFrame, by: Dict[str, Any]) -> Tuple[int, int, Optional[Dict[str, Any]]]:
        if not len(d):
            return 0, 0, None
        try:
            p2 = prepare(d.reset_index(drop=True).drop(columns=["round", "run_id"], errors="ignore"), dict(by))
            a = answer(p2, dict(by))["data"]
        except (QuestionError, DerivedError):
            return 0, 0, None
        i = first_whole(a)
        return p2.n_sets, int((a["#holds"] == 1).sum()), None if i is None else {"values": {c: _py(a[c][i]) for c in p2.params}, "goal": _py(a["#goal"][i])}

    def at(d: pd.DataFrame) -> pd.Series:
        return pd.Series(list(zip(*(d[c].map(lambda v: _py(v)) for c in holds))) if holds and len(d) else [()] * len(d), index=d.index, dtype=object)
    a, b = at(df), at(ours)
    mine, theirs = list(dict.fromkeys(a)), list(dict.fromkeys(b))
    both = [x for x in theirs if x in set(mine)]
    out["sets"], out["holding"], out["best"] = best(df.loc[a.isin(both)], its_q)
    out["beside"] = {"scenarios": len(both), "of": len(set(mine) | set(theirs)), "best": best(ours.loc[b.isin(both)], ours_q)[2]}
    if len(both) < len(set(mine) | set(theirs)):
        out["beside"]["each"] = [{"at": dict(zip(holds, x)), "best": best(df.loc[a == x], its_q)[2], "study": best(ours.loc[b == x], ours_q)[2]}
                                 for x in [*theirs, *(y for y in mine if y not in set(theirs))][:SCENARIOS]]
    return out


def same_place(ready: List[ready_tables.Ready], bests: Dict[str, Any], c: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Each table beside the study's rounds: its own best, and which shown combination of the conclusion `c` it is, if any
    (`same_as`: "*", the place's number, "chosen"). An input it does not have is said: the same as far as is known."""
    from svcore.sweep.conclude import said
    from svcore.sweep.evaluate import same_value
    from svcore.sweep.headline import NOT_FINAL
    shown = [("*" if x["star"] else x["n"], x["values"]) for x in c["places"]]
    now = (c.get("chosen") or {}).get("now")
    if now and now["is"] is None:
        shown.append(("chosen", now["values"]))
    out = []
    for r in ready:
        best = bests.get(r.id)
        row: Dict[str, Any] = {"table": r.id, "name": r.name, "as": "compare" if r.compare else "join", "best": best, "same_as": None, "said": None}
        out.append(row)
        if best is None:
            continue
        for n, values in shown:
            have = [k for k in values if k in best["values"]]
            name = "open" if n == "*" and c["head"] and c["head"]["state"] in NOT_FINAL else n
            if have and all(same_value(pd.Series([values[k]]), best["values"][k])[0] for k in have):
                lack, more = [k for k in values if k not in have], [k for k in best["values"] if k not in values]          # (an input either does not have)
                code = "same_place" + ("_both" if lack and more else "_known" if lack else "_own" if more else "")
                row.update(same_as=n, said=said(code, table=r.name, n=name, **({"columns": lack or more} if lack or more else {}), **({"more": more} if lack and more else {})))
                break
    return out


def checked(p: Prepared, q: Dict) -> Optional[Dict[str, Any]]:
    """R10, was the data looked at: rows that are there twice, empty cells in what is judged, combinations in more than one
    table - each said, none silently. None: a study's rounds (they have their own sentence)."""
    from svcore.sweep.conclude import said
    if p.counting is not None or not len(p.df):
        return None
    src = source_of(p.asked[0] if p.asked else p.df)
    keys = [c for c in [*p.params, *p.holds] if c != src]
    twice = int(p.df[[*keys, *p.outputs, *([src] if src else [])]].duplicated().sum())
    used = [c for c in dict.fromkeys([*keys, *_judged_columns(q)]) if c in p.df.columns]
    empty = int(p.df[used].isna().to_numpy().sum())
    parts = [said("check_double" if twice else "check_double0", **({"k": twice} if twice else {})),
             said("check_empty" if empty else "check_empty0", **({"k": empty} if empty else {}))]
    shared = 0
    if src and p.df[src].nunique() > 1:
        one = [c for c in p.params if c != src]
        shared = int((p.df[[*one, src]].drop_duplicates().groupby(one, dropna=False).size() > 1).sum()) if one else 0
        parts.append(said("check_shared" if shared > 1 else f"check_shared{shared}", **({"k": shared} if shared > 1 else {})))
    return {"double": twice, "empty": empty, "shared": shared, "said": parts}


def _goal_text(g: Any) -> str:
    return g if isinstance(g, str) else "; ".join(str(x) for x in g.values()) if isinstance(g, dict) else "; ".join(map(str, g)) if isinstance(g, list) else ""


def strip(table: pd.DataFrame, p: Prepared, a: Dict, q: Dict, each: Dict[str, Dict[str, Any]], name: str = "",
          details: Optional[Dict[int, Dict[str, Any]]] = None, compared: Optional[Dict[str, Dict[str, Any]]] = None,
          reserved: Optional[Dict[str, List[Dict[str, Any]]]] = None) -> Dict[str, Any]:
    """The strip's answer. p, a: the question's own answer (what is ticked); each: `_each`, which no tick changes; reserved:
    what stays to be known of each joined table (table_match.reservations)."""
    cnt = p.counting
    star = star_of(p, a, cnt)
    each = _counts_as(p, a, cnt, each)
    chips: List[Dict[str, Any]] = []
    by_filter = False

    def chip(key: str, head: Dict[str, Any]) -> None:
        e = each.get(key) or {}
        chips.append({**head, "sets": e.get("sets", 0), "holding": e.get("holding", 0), "best": e.get("best"), "part": bool(e.get("part")), "star": key == star,
                      **{k: e[k] for k in ("own_best", "why_not") if k in e}})
        if key == star:                                    # (the star's number is the star's: a round that only completed it had another best of its own)
            chips[-1]["best"], chips[-1]["part"] = star_best(p, a), False
            chips[-1].pop("why_not", None)
            chips[-1].pop("own_best", None)
    if cnt is not None:
        on = {"computed_on": a["computed_on"], "warnings": a["warnings"]}
        mine = of_row(p.df, _source(p.df, cnt), True)
        for r in cnt.ready:
            off = next((x for x in on["computed_on"].get("tables_not_counted", []) if x["id"] == r.id), None)
            why = r.why or (off["why"] if off else "")
            chip(f"t:{r.id}", {"table": r.id, "name": r.name, "as": "compare" if r.compare else "join", "runs": r.rows, "counted": not why,
                               "can_count": r.joins, **({"why": why} if why else {}), "missing": r.missing, "only": r.only,
                               "reservations": (reserved or {}).get(r.id) or []})
            if r.compare:
                chips[-1].update((compared or {}).get(r.id) or {})
            elif not why:                     # the rounds ran some of its combinations again: its best is of the others
                chips[-1]["new"] = int((mine == f"t:{r.id}").sum())
                if not chips[-1]["new"] and p.trail is not None:              # every one of them, or some went elsewhere
                    chips[-1]["all_ran"] = bool((p.trail.why[(p.trail.raw[ready_tables.SOURCE].astype(str) == r.id) & (counted.round_numbers(p.trail.raw) < 0)] == "older").all())
        away, by_filter = filtered_rounds(p, q)
        for x in on["computed_on"]["per_round"]:
            k = x["round"]
            why = "left_out" if k in cnt.left_out else "where" if k in away and k not in cnt.not_counted else ""
            chip(f"r{k}", {"round": k, "runs": x["sent"], **{w: x[w] for w in ("back", "failed", "not_run", "unmatched", "waiting")}, **({"written": x["written"]} if x.get("written") else {}),
                           "counted": x["counted"] and not why, "can_count": not why or why == "where" and by_filter, **({"why": why} if why else {}),
                           **((details or {}).get(k) or {})})
        kind = "study"
    else:
        src, left = source_of(table), [str(x) for x in q.get("sources_not_counted") or []]
        on = said_of_tables(p, q, [c["label"] for c in a["conditions"]], name)
        on["warnings"] = a.get("warnings", [])
        kind = "tables"
        if src is not None:
            of = table[src].astype(object).where(table[src].notna(), "").astype(str)
            some = {n: {str(c) for c in table.columns if c != src and g[c].notna().any()} for n, g in table.groupby(of, sort=False)}
            for x in [*on["computed_on"]["tables"], *on["computed_on"]["tables_not_counted"]]:
                rest = set().union(*(v for n, v in some.items() if n != x["id"])) if len(some) > 1 else some[x["id"]]
                chip(f"t:{x['id']}", {"table": x["id"], "name": x["name"], "runs": x["rows"], "no_result": x["no_result"], "counted": x["id"] not in left,
                                      "can_count": True, "missing": [], "only": sorted(some[x["id"]] - rest)})
            order = list(some)
            chips.sort(key=lambda c: order.index(c["table"]))
    many = len(chips)
    for i, c in enumerate(chips):                          # 8 at most in sight; an unticked one and the star's always
        c["hidden"] = many > SHOW and i < many - SHOW and c["counted"] and not c["star"]
    return {"kind": kind, "chips": chips if many > 1 else [], "one": chips[0] if many == 1 else None,
            "many": len(chips) > counted.MANY, "checked": checked(p, q), "round_filter": by_filter, "all_counted": all(c["counted"] or not c["can_count"] for c in chips), **on, "said": counted.said(on)}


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
