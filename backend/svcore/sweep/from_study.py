"""SF-1: a table a study keeps (`next/collected_T1.csv`) opened on its own takes its roles from the study - the study says
what is searched and what is a scenario, so nothing is guessed. The page does it from the open study; the command line and
the automatic report find the study beside the table's folder."""
import glob
import os
import re
from dataclasses import replace
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

_AREA = {"shared": "param", "local": "param", "scenario": "hold", "output": "output", "mc_seed": "mc_seed"}
LEVELS = 3                                   # next/round_01/collected_T1.csv: the study is three folders up at most


def study_of(path: str) -> Optional[Tuple[str, str]]:
    """(study file, table id) of the study that names this file as one of its tables; None when none does."""
    from svcore import study as studies
    from svcore.launcher import whole_path
    full = os.path.abspath(path)
    folder = os.path.dirname(full)
    for _ in range(LEVELS):
        for f in sorted(glob.glob(os.path.join(glob.escape(folder), "*" + studies.STUDY_SUFFIX))):
            try:
                s = studies.load(f)
                # (the final table is beside the rounds' folders, not one of `paths`)
                hit = next((t.id for t in s.tables if full in s.table_files(t) or s.history and full == whole_path(s, t.id)), None)
            except Exception:                # a study that cannot be read says nothing about this table
                continue
            if hit is not None:
                return f, hit
        up = os.path.dirname(folder)
        if up == folder:
            break
        folder = up
    return None


def roles_from_study(path: str, df: pd.DataFrame, cols: List[Dict]) -> Optional[Dict]:
    """{study, table, roles} for a table a study keeps: each column's role as the study has it, over the guess `cols`
    (svcore/sweep describe). None when no study beside it names the table, or its columns are not the study's."""
    found = study_of(path) if os.path.isfile(path) else None
    if found is None:
        return None
    from svcore import study as studies
    from svcore.sweeps_common import load_tables
    f, tid = found
    s = studies.load(f)
    spec = s.table(tid)
    # rule K: the final table has the study's names already; a round's own file has the program's
    spec = replace(spec, rename={o: c for o, c in spec.rename.items() if o in df.columns or c not in df.columns})
    try:
        td = load_tables(replace(s, tables=[spec]), {tid: df.copy()})[0]
    except Exception:                        # its columns are not what the study says: the guess stands
        return None
    back = {v: k for k, v in td.spec.rename.items()}
    roles = {c["name"]: c["role"] for c in cols}
    for c, r in td.roles.items():
        name = back.get(c, c)
        if name in roles:
            was = roles[name]
            # what the study has no word for (an id, a recording, an empty column) stays as guessed
            roles[name] = _AREA.get(r) or (was if was in ("id", "recording") else "ignore")
            if was == "ignore" and name not in td.spec.roles and c not in td.shared:
                roles[name] = "ignore"
    return {"study": f, "table": tid, "roles": roles}


_LIMIT = re.compile(r"^\s*(\w+)\s*(>=|<=|==|!=|>|<)\s*(-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)\s*$")
_LIMIT_BACK = re.compile(r"^\s*(-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)\s*(>=|<=|==|!=|>|<)\s*(\w+)\s*$")
_TURN = {">=": "<=", "<=": ">=", ">": "<", "<": ">", "==": "==", "!=": "!="}


def _number(text: str) -> float:
    v = float(text)
    return int(v) if v.is_integer() and abs(v) < 1e15 else v              # (30, as the page has it - never "30.0")


def question_of_table(s: Any, tid: str = "") -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """A table of a study and the question Results asks of it (frontend sweeps/studyRoles.ts studyToGoal), by the study's
    names: so the command line concludes on the same answer as the page. A limit or a goal that is a formula is a new
    column of the runs. StudyError: the study has no answer yet."""
    from svcore import montecarlo
    from svcore import objective as goals
    from svcore.formula import split_and
    from svcore.counted import Counting
    from svcore.sweeps_common import load_tables
    from svcore.whole import plans_runs
    spec = s.table(tid) if tid else s.tables[0]
    td = load_tables(replace(s, tables=[spec]))[0]
    table = td.raw if td.raw is not None else td.df
    roles = {str(c): _AREA.get(td.roles.get(c, ""), "ignore") for c in table.columns}
    derived: List[Dict[str, Any]] = []
    conditions: List[Dict[str, Any]] = []
    for part in [p for c in spec.constraints for p in split_and(c)]:
        m, back = _LIMIT.match(part), _LIMIT_BACK.match(part)
        if m and m[1] in table.columns:
            conditions.append({"column": m[1], "op": m[2], "value": _number(m[3])})
        elif back and back[3] in table.columns:
            conditions.append({"column": back[3], "op": _TURN[back[2]], "value": _number(back[1])})
        else:                                    # met (1) or not (0), run by run
            derived.append({"name": part, "kind": "row", "expr": part})
            conditions.append({"column": part, "op": ">=", "value": 1.0})
    cnt = td.counting if td.counting is not None or not plans_runs(s) else Counting(found=True)      # (its runs are made outside the app)
    q: Dict[str, Any] = {"roles": roles, "conditions": conditions, "derived": derived, "counting": cnt,
                         "holdValues": {c: [v for v in pd.unique(table[c].dropna()).tolist() if v not in out] for c, out in spec.drop.items() if c in table.columns}}
    ts = goals.terms(spec.objective)
    for x in ts:
        if x.get("expr") and x["column"] not in table.columns:
            derived.append({"name": x["column"], "kind": "row", "expr": str(x["expr"])})
    expr = spec.objective.expr.strip()
    if ts:
        q["objectives"], q["scoreRuns"] = [dict(x) for x in ts], True
        q["goal"] = {"column": ts[0]["column"], "direction": ts[0].get("direction") or "min"}
    elif expr:
        if expr not in table.columns:
            derived.append({"name": expr, "kind": "row", "expr": expr})
        q["goal"] = {"column": expr, "direction": spec.objective.sense}
    if q.get("goal") and spec.aggregate != "worst":
        q["goal"]["judge"] = spec.aggregate
    mc = montecarlo.settings(s)
    if mc is not None and td.mc:
        q["monteCarlo"] = {"statistic": mc.statistic, "chance": mc.chance}
    if s.extra.get("options"):
        q["options"] = s.extra["options"]
    return table, q


def conclusion_of_study(s: Any, ranking: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The conclusion of a study's rounds (svcore/sweep/conclusion.py). Several systems together have no one table to read:
    only what their ranking says."""
    from svcore.sweep.conclude import of_rank, with_limits
    from svcore.sweep.conclusion import conclusion
    from svcore.sweep.evaluate import answer, prepare
    from svcore.sweep.headline import of_ranking
    if len(s.tables) > 1:
        from svcore.sweeps_common import rank
        r = ranking if ranking is not None else rank(s)
        c = with_limits(of_rank(s, r), sum(len(t.constraints) for t in s.tables))
        b = next((x for x in r["rows"] if x["rank"] == 1), None)
        c = {**c, "state": "missing" if c["silent"] == "runs_missing" else "none_holds" if b is None else "luck" if any(x["code"] == "chance" for x in c["said"]) else "ok",
                "best": b and {"values": b["values"], "goal": b["score"], "judged": None}, "places": [], "assumptions": [], "preferred": [], "picture": None,
                "judged_on": None, "tried": {"n": len(r["rows"]), "of": None}, "chosen": None, "closest": None}
        return {**c, "head": of_ranking(s, c, sum(len(t.constraints) for t in s.tables))}
    table, q = question_of_table(s)
    p = prepare(table, q)
    return conclusion(p, answer(p, q), q, s, s.tables[0])


def breaking(s: Any) -> Optional[Dict[str, Any]]:
    """{n: how many break a limit, limits: [[the limit, how many break it]]} of a study with one table: one that breaks two is counted at
    both; only what has every result - the rest is not known. None: several tables, or nothing to read."""
    from svcore.sweep.evaluate import QuestionError, answer, prepare
    if len(s.tables) != 1:
        return None
    try:
        table, q = question_of_table(s)
        a = answer(prepare(table, q), q)
    except (QuestionError, OSError, ValueError, KeyError):
        return None
    return {"n": a["counts"]["judged"] - a["counts"]["holding"], "limits": [[c["label"], c["broken"]] for c in a["conditions"] if c["broken"]]}
