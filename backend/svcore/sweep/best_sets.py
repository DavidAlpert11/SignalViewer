"""H6: the best set, the best N or all that hold, as a table to take elsewhere: each with its inputs, the goal and the
outputs as they are judged, the rounds it ran in, how many of the scenarios, and the command that runs it."""
from __future__ import annotations

from dataclasses import replace
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from svcore import counted, ready_tables
from svcore import study as studies
from svcore.sweep.conclude import exact, known, said
from svcore.sweep.evaluate import Prepared, _py

JUDGE_WORDS = {"worst": "at worst", "mean": "average", "median": "median", "p90": "at the 90 % mark", "best": "at best"}
WHICH = ("best", "top", "holding")
COMMANDS = 2000                              # the runs whose command is written out


def chosen(a: Dict, which: str = "best", n: int = 10, p: Optional[Prepared] = None, each: bool = False) -> List[int]:
    """The sets, best first (with no goal: those that hold, as they come). each (C4): the best n of every scenario it was
    measured in, scenario by scenario."""
    d = a["data"]
    rank, holds = d["#rank"], d["#holds"] == 1
    idx = [int(i) for i in np.argsort(rank, kind="stable") if np.isfinite(rank[i])]
    if which == "holding":
        have = set(idx)
        idx += [int(i) for i in np.flatnonzero(holds) if int(i) not in have]
    if each and p is not None and p.holds and which == "top":
        place = {i: k for k, i in enumerate(idx)}
        out: List[int] = []
        for _, sets in sorted(pd.Series(p.set_id).groupby([p.df[h] for h in p.holds]).unique().items(), key=lambda x: str(x[0]) if isinstance(x[0], str) else x[0]):
            out += [i for i in sorted((int(i) for i in sets if int(i) in place), key=place.__getitem__)[:max(1, int(n))] if i not in out]
        return out
    return idx[:1] if which == "best" else idx[:max(1, int(n))] if which == "top" else idx


def _judged(p: Prepared, a: Dict, q: Dict) -> Dict[str, np.ndarray]:
    """Each output as it is judged: the goal's value, a limit's worst, else the set's value in the answer."""
    d = a["data"]
    out = {c: np.asarray(d[c]) for c in [*p.outputs, *p.set_cols] if c in d}
    for i, c in enumerate(q.get("conditions") or []):
        if c.get("column") in out and f"#c{i}.worst" in d:
            out[c["column"]] = d[f"#c{i}.worst"]
    for i, o in enumerate((q.get("objectives") or [])[1:], 1):
        if o.get("column") in out and f"#obj{i}" in d:
            out[o["column"]] = d[f"#obj{i}"]
    goal = (q.get("goal") or {}).get("column")
    if goal in out and "#goal" in d:
        out[goal] = d["#goal"]
    return out


def _judged_by(p: Prepared, q: Dict) -> Dict[str, str]:
    """How each output of `_judged` is one number for the several runs of a combination: worst | mean | median | p90 | best | min | max ..."""
    out = {c: str((q.get("outputAgg") or {}).get(c) or "mean") for c in p.outputs}
    out.update({str(c["column"]): "worst" for c in q.get("conditions") or [] if c.get("column") in out})
    for o in [*(q.get("objectives") or [])[1:], q.get("goal") or {}]:
        if o.get("column") in out:
            out[str(o["column"])] = str(o.get("judge") or "worst")
    return out


def _short(v: Any) -> Any:
    """An average as it is, without the tail of its sum: 60.9455, not 60.945499999999996."""
    x = _py(v)
    return float(f"{x:.14g}") if isinstance(x, float) and np.isfinite(x) else x


def file_names(columns: Sequence[Dict[str, str]]) -> List[str]:
    """The headings of a file that goes alone: one limit's worst scenario stood beside another result's average with not a word of it."""
    return [n if not c.get("of") else f"{n} ({JUDGE_WORDS.get(c['of'], c['of'])})" for n, c in zip(file_columns([c["name"] for c in columns]), columns)]


def _deciding(p: Prepared, q: Dict, rows: np.ndarray) -> int:
    """The run a set is known by: the one with the worst goal, among those with a result."""
    goal = q.get("goal") or {}
    if goal.get("column") in p.df.columns:
        v = pd.to_numeric(p.df[goal["column"]].iloc[rows], errors="coerce").to_numpy(dtype=float)
        if np.isfinite(v).any():
            return int(rows[np.nanargmin(v) if goal.get("direction", "max") != "min" else np.nanargmax(v)])
    return int(rows[0])


def _one_scenario(p: Prepared, sets: List[int]) -> Optional[Dict[str, Any]]:
    """The scenarios these sets share while others were measured elsewhere: the best ten are often all of the easiest wind."""
    if len(sets) < 2:
        return None
    here = np.isin(p.set_id, sets) & (p.back if p.back is not None else True)
    out = {}
    for h in p.holds:
        v = pd.unique(p.df[h][here].dropna())
        if len(v) == 1 and p.df[h].nunique() > 1:
            out[h] = _py(v[0])
    return out or None


def table(p: Prepared, a: Dict, q: Dict, which: str = "best", n: int = 10, per_run: bool = False,
          study: Optional[Tuple[studies.Study, studies.TableSpec]] = None, each: bool = False, one: Optional[int] = None) -> Dict[str, Any]:
    """{columns: [{name, group}], rows, sets, runs, commands: written | none | capped, problem}. A set is one row, its
    command that of the run it is judged by; per_run: a row per run of it (each scenario, each seed) with its own."""
    from svcore.sweep.strip import _source, of_row
    sets = [one] if one is not None else chosen(a, which, n, p, each)
    at_ = [h for h in p.holds if f"#at:{h}" in a["data"] and not per_run]          # C4: where each was measured, beside its inputs
    judged = _judged(p, a, q)
    score = a["data"].get("#score")
    src = _source(p.df, p.counting)
    where = of_row(p.df, src, p.counting is not None)
    order = np.argsort(p.set_id, kind="stable")
    ends = np.searchsorted(p.set_id[order], np.arange(p.n_sets + 1))
    scen = max(1, p.n_combos)
    own = [c for c in p.params if c != src]
    head = [("rank", "result")] + [(c, "input") for c in own] + ([(c, "scenario") for c in (p.holds if per_run else at_)]) + [(c, "output") for c in judged] \
        + ([("score", "result")] if score is not None else [])
    if p.counting is not None:
        head += [("round" if per_run else "rounds", "result")] + ([("_source", "source")] if src else [])
    elif src:
        head += [("_source", "source")]
    head += [] if per_run else [("scenarios", "result")]
    lines: List[List[Any]] = []
    at: List[int] = []
    for s in sets:
        rows = order[ends[s]:ends[s + 1]]
        if p.back is not None:
            rows = rows[p.back[rows]] if p.back[rows].any() else rows
        rank = a["data"]["#rank"][s]
        for r in (rows if per_run else [_deciding(p, q, rows)]):
            r = int(r)
            of = [where[r]] if per_run else list(dict.fromkeys(where[i] for i in rows))
            ks = sorted(int(x[1:]) for x in of if x.startswith("r"))
            v: List[Any] = [int(rank) if np.isfinite(rank) else None, *(_py(p.df[c].iloc[r]) for c in own)]
            if per_run:
                v += [_py(p.df[c].iloc[r]) for c in p.holds] + [_py(p.df[c].iloc[r]) if c in p.df.columns else _py(judged[c][s]) for c in judged]
            else:
                v += [_py(a["data"][f"#at:{h}"][s]) for h in at_] + [_short(judged[c][s]) for c in judged]
            if score is not None:
                v.append(_py(score[s]))
            if p.counting is not None:
                v.append((ks[0] if ks else None) if per_run else ", ".join(map(str, ks)))
            if src:
                v.append(", ".join(x[2:] for x in of if x.startswith("t:")))
            if not per_run:
                v.append(f"{int(p.covered[s])} of {scen}")
            lines.append(v)
            at.append(r)
    alone = _one_scenario(p, sets) if which == "top" and one is None else None
    several = not per_run and any(ends[x + 1] - ends[x] > 1 for x in sets)
    of_ = _judged_by(p, q) if several else {}
    out: Dict[str, Any] = {"columns": [{"name": c, "group": g, **({"of": of_[c]} if g == "output" and c in of_ else {})} for c, g in head], "rows": lines, "sets": len(sets), "runs": len(at),
                           "one_scenario": alone, "one_said": said("top_one", k=len(sets), at=", ".join(f"{h} = {exact(v)}" for h, v in alone.items())) if alone else None,
                           "commands": "none", "problem": ""}
    if study is not None and at:
        from svcore import recorded
        got = recorded.per_row(*study, p.df.iloc[at]) if recorded.kept(study[0]) else []
        if any(got):
            out["columns"].append({"name": "recording", "group": "result"})
            for v, f in zip(lines, got):
                v.append(f)
    if study is not None and study[0].launcher.submit and at:
        text, out["problem"] = commands(study[0], study[1], p.df.iloc[at[:COMMANDS]])
        if any(text):
            out["commands"] = "capped" if len(at) > COMMANDS else "written"
            out["columns"].append({"name": "command", "group": "command"})
            for v, c in zip(lines, text + [""] * (len(lines) - len(text))):
                v.append(c)
    return out


def about(a: Dict, q: Dict, name: str = "", table_name: str = "", chosen_: Any = None) -> List[Tuple[str, str]]:
    """What the rows are, for a file that goes alone: the study, the goal and its direction, the limits, what it was
    computed on and what is not as it should be. chosen_: the decision, when there is one."""
    import time
    on = a.get("computed_on") or {}
    goals = [g for g in (q.get("objectives") or [q.get("goal") or {}]) if g.get("column")]
    ways = {"min": "smallest is best", "max": "largest is best"}
    lims = [" ".join(str(c.get(k)) for k in ("column", "op", "value") if c.get(k) is not None) for c in q.get("conditions") or [] if c.get("column")]
    lines = [x for x in counted.said(a) if x and x != "-"]
    rows = [("Study", name or "-"), *([("Table", table_name)] if table_name else []),
            ("Goal", on.get("goal") or ", ".join(str(g["column"]) for g in goals) or "none"),
            ("Direction", "; ".join(f"{g['column']}: {ways.get(str(g.get('direction') or 'max'), '')}" for g in goals) or "-"),
            ("Limits", "; ".join(on.get("limits") or lims) or "none"),
            ("Chosen", _chosen_said(chosen_, goals)),
            *[("Note" if i else "Computed on", x) for i, x in enumerate(lines)], ("Written", time.strftime("%Y-%m-%d %H:%M"))]
    return [x for x in rows if x[1] and x[1] != "-"]          # (a line with nothing to say is left out)


def _chosen_said(c: Any, goals: List[Dict]) -> str:
    if not isinstance(c, dict) or not isinstance(c.get("set"), dict):
        return ""
    then = c.get("goal")
    return ", ".join(f"{k} {exact(v)}" for k, v in c["set"].items() if known(v)) + (f": {goals[0]['column']} {exact(then)}" if goals and isinstance(then, (int, float)) else "") \
        + (f" - {c['why']}" if c.get("why") else "")


def file_columns(names: Sequence[str]) -> List[str]:
    """A file's headings: the table each row came from is `table`, not the app's own `_source`."""
    return ["table" if c == ready_tables.SOURCE and "table" not in names else c for c in names]


def commands(s: studies.Study, t: studies.TableSpec, rows: pd.DataFrame) -> Tuple[List[str], str]:
    """The study's command for each of these rows: the run's own (its number, its folders) where the study sent it, else
    as a run of the next round (a ready table's set). (texts, what is wrong before anything runs). Nothing is written."""
    from svcore import launcher
    s = replace(s, history=list(s.history))
    studies.assign_run_indices(s)
    sent = {(r.round, q.run_id): (r, q) for r in s.history for q in r.proposals if q.table == t.id}
    own = {c: o for o, c in t.rename.items()}
    like = next((q for r in reversed(s.history) for q in r.proposals if q.table == t.id), None)
    k = max((r.round for r in s.history), default=0) + 1
    top = max((studies.run_index(q) or 0 for r in s.history for q in r.proposals), default=0)
    new = studies.Round(round=k, folder=s.next.folder.replace("{{round}}", str(k)))
    ids = rows["run_id"].astype(object).where(rows["run_id"].notna(), "").astype(str).tolist() if "run_id" in rows.columns else [""] * len(rows)
    by: Dict[int, List[Tuple[int, studies.Proposal]]] = {}
    of = {r.round: r for r in s.history}
    for i, (rid, kk) in enumerate(zip(ids, counted.round_numbers(rows))):
        hit = sent.get((int(kk), rid))
        if hit is not None:
            by.setdefault(hit[0].round, []).append((i, hit[1]))
        elif like is not None:
            top += 1
            vals = {c: _py(rows[n].iloc[i]) for c in like.values for n in (t.rename.get(c, c), c, own.get(c, c)) if n in rows.columns}
            by.setdefault(k, []).append((i, studies.Proposal(run_id=f"best_{i + 1}", table=t.id, values=vals, extra={"run_index": top})))
    out = [""] * len(rows)
    problem = ""
    for kk, runs in by.items():
        try:
            got = launcher.commands_of(s, of.get(kk, new), [q for _, q in runs])
        except (launcher.LauncherError, ValueError, OSError, KeyError) as e:
            return out, str(e)
        if not got.get("per_run"):
            return out, "The command runs a whole round at once: there is none for one combination."
        problem = problem or next(iter(got.get("problems") or []), "")
        for (i, _), x in zip(runs, got["runs"]):
            out[i] = x["command_text"]
    return out, problem
