"""FIN-1 B1: two or three studies side by side - what differs in what they are, the best of each with every result and
limit, which of them gave the better answer (only where one number may be held against the other), and their
combinations for one picture.

The studies are only read. Every number is the ranking's own (sweeps_common.rank, as Results and the command line have it): this file
only lays the answers beside each other. A column one study calls by another name than the first is told by the
name the program wrote, and is said (`renamed`)."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, replace
from difflib import SequenceMatcher
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

import numpy as np
import pandas as pd

from svcore import demo, formula, loop, montecarlo, run_pool, scenarios, study_edit, study_lock, sweeps_common, values_reader
from svcore import objective as goals
from svcore import study as studies
from svcore.sweeps_common import StudyError, TableData

MOST = 3
WHOLE = 4000                       # up to so many combinations of a study go to the page as they are
CELLS = (700, 350)                 # above it: one point per cell of the picture (finer than its pixels), so that each still counts
GROUPS = ("program", "params", "fixed", "conditions", "scenarios", "limits", "goal", "chosen_by", "rounds")
STOPS = ("max_rounds", "max_runs", "converge_rounds", "converge_pct", "hours", "target")
Cell = Optional[Dict[str, Any]]


@dataclass
class Side:
    path: str
    name: str
    dirty: bool = False                                    # as it is in hand, not as in its file
    running: bool = False
    error: str = ""
    s: Optional[studies.Study] = None                      # under the first study's names
    own: Optional[studies.Study] = None                    # as it is written
    tds: List[TableData] = field(default_factory=list)
    frames: Optional[Dict[str, pd.DataFrame]] = None
    ranked: Optional[Dict[str, Any]] = None
    why: str = ""                                          # why there is no answer yet
    renamed: List[Dict[str, str]] = field(default_factory=list)

    @property
    def best(self) -> Optional[Dict[str, Any]]:
        return next((r for r in self.ranked["rows"] if r["feasible"]), None) if self.ranked else None


def compare(asked: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """asked: {path, study?} each - `study`: as it is open now, with what was not saved."""
    if not 2 <= len(asked) <= MOST:
        raise StudyError("Choose two or three studies to compare.")
    sides = [_read(x) for x in asked]
    good = [x for x in sides if x.s is not None]
    for x in good[1:]:
        _same_names(good[0], x)
    for x in good:
        _rank(x)
    rows = _differs(good) if len(good) > 1 else []
    differ = {r["group"] for r in rows if r["differs"]}
    at = [i for i, x in enumerate(sides) if x.s is not None]
    for r in rows:                                         # a study that could not be read has an empty place in every row
        got = dict(zip(at, r["cells"]))
        r["cells"] = [got.get(i) for i in range(len(sides))]
    verdict = _verdict(sides)
    return {"studies": [_side(x) for x in sides], "differs": [r for r in rows if r["differs"]],
            "same": [g for g in GROUPS if g not in differ and any(r["group"] == g for r in rows)],
            **_names(sides), "verdict": verdict, "by_first": _by_first(sides, verdict), "picture": _picture(sides)}


# ------------------------------------------------------------------ reading

def name_of(path: str) -> str:
    base = os.path.basename(path)
    return base[:-len(studies.STUDY_SUFFIX)] if base.lower().endswith(studies.STUDY_SUFFIX) else base


def _read(x: Mapping[str, Any]) -> Side:
    path = os.path.abspath(str(x["path"])) if x.get("path") else ""
    out = Side(path, name_of(path) if path else "")
    out.running = bool(path) and (study_lock.runner(path) is not None or study_lock.held(path))
    try:
        if x.get("study") is not None:
            s = studies.loads(json.dumps(x["study"]), path)
            out.name = out.name or s.name
            out.dirty = not path or not os.path.isfile(path) or _asked(studies.load(path)) != _asked(s)
        elif not os.path.isfile(path):
            raise StudyError(f"The study is not there: {path}")
        else:
            s = studies.load(path)                         # (not loop.settle: that writes)
        if s.demo is not None and path:                    # the demo's rounds are in a folder of its own
            work = os.path.join(demo.workdir(path), os.path.basename(path))
            s = studies.load(work) if os.path.isfile(work) else s
        out.s = out.own = s
    except (OSError, ValueError) as e:
        out.error = str(e)
    return out


def _asked(s: studies.Study) -> Dict[str, Any]:
    """The study without how the page shows it."""
    return {k: v for k, v in studies.to_dict(s).items() if k != "workspace"}


def _said_names(s: studies.Study) -> Set[str]:
    """The columns a study speaks of."""
    out = {str(r["name"]) for r in study_edit.columns(studies.to_dict(s))}
    for t in s.tables:
        out |= set(t.roles) | set(t.rename.values()) | {c for x in t.constraints for c in _reads(x)} | set(_reads(t.objective.expr))
    return out


def _reads(expr: str) -> List[str]:
    try:
        return list(dict.fromkeys(formula.row_names(expr))) if expr.strip() else []
    except formula.FormulaError:
        return []


def _same_names(first: Side, x: Side) -> None:
    """The columns of `x` under the first study's names: two names of one column of the program's file are one column."""
    if first.s is None or x.s is None:
        return
    a = {raw: n for t in first.s.tables for raw, n in t.rename.items()}
    b = {raw: n for t in x.s.tables for raw, n in t.rename.items()}
    mine, its = _said_names(first.s), _said_names(x.s)
    for old in sorted(its):
        raw = next((r for r, n in b.items() if n == old), old)
        new = a.get(raw, raw)
        if new == old or old in mine or new not in mine or new in its:
            continue
        try:
            d = study_edit.rename_column(studies.to_dict(x.s), old, new)
            for t in d.get("tables") or []:                # (a study with no rounds of its own does not say what the file calls it)
                t["rename"] = {**(t.get("rename") or {}), raw: new}
            x.s = studies.loads(json.dumps(d), x.path)
            x.renamed.append({"was": old, "name": new})
        except (study_edit.EditError, ValueError):
            continue


def _rank(x: Side) -> None:
    assert x.s is not None
    try:
        frames = {t.id: sweeps_common.read_table_files(x.s.table_files(t), sweeps_common._with_round) for t in x.s.tables}
        x.frames = None if any(f.empty for f in frames.values()) else frames     # (the reading says what is missing)
        x.tds = sweeps_common.load_tables(x.s, x.frames)
        x.ranked = sweeps_common.rank(x.s, x.frames, detail=True)
    except (OSError, ValueError, KeyError) as e:
        x.why = str(e.args[0]) if isinstance(e, KeyError) and e.args else str(e)


# ------------------------------------------------------------------ what differs

def _seen(col: pd.Series) -> str:
    """The values a table has in one column, short."""
    vs = pd.unique(col.dropna())
    if pd.api.types.is_numeric_dtype(col):
        vs = np.sort(vs)
        if len(vs) > 8:
            return f"{values_reader.number_text(vs[0])} ... {values_reader.number_text(vs[-1])} ({len(vs)})"
        return ", ".join(values_reader.number_text(v) for v in vs)
    return ", ".join(str(v) for v in vs[:8]) + (f" ... ({len(vs)})" if len(vs) > 8 else "")


def _values_key(text: str) -> Any:
    """Two ways to type the same values are the same."""
    try:
        return tuple(run_pool.parse_values(text)) if study_edit._count(text) is not None else text
    except run_pool.PoolError:
        return text


def _cell(text: Any, code: str = "", key: Any = None) -> Cell:
    """What stands in the table: `text` as it is, or `code` - a word the page has in its own language."""
    text = "" if text is None else str(text)
    return {"text": text, **({"code": code} if code else {}), "_key": key if key is not None else (text, code)} if text or code else None


def _inputs(x: Side, role: str) -> Dict[str, Cell]:
    """The inputs of a study (`param`, `hold`) with their values: as typed, else those its table has."""
    assert x.s is not None
    out: Dict[str, Cell] = {}
    for r in study_edit.columns(studies.to_dict(x.s)):
        if r["role"] in (("param", "option") if role == "param" else ("hold", "assume")):
            out[str(r["name"])] = _cell(r["text"], "between" if r["between"] else "", (_values_key(r["text"]), r["between"]))
    for td in x.tds:
        for c in [*td.shared, *td.local] if role == "param" else td.scenarios:
            if out.get(c) is None and c in td.df.columns:
                out[c] = _cell(_seen(td.df[c]))
    return out


def _limits(x: Side) -> Dict[Tuple[str, str], Cell]:
    """Each limit by its column and its side (at most, at least); any other condition by its words."""
    assert x.s is not None
    out: Dict[Tuple[str, str], Cell] = {}
    for t in x.s.tables:
        for p in _parts(t):
            m = formula.limit_of(p)
            who = f"{t.name or t.id}: " if len(x.s.tables) > 1 else ""
            if m:
                at, text = (who + m[0], m[1][0]), f"{m[1]} {values_reader.number_text(m[2])}"
                was = out.get(at)
                out[at] = _cell(f"{was['text']}, {text}" if was else text)
            else:
                out[(who + formula.readable(p), "")] = _cell("", "yes")
    return out


def _parts(t: studies.TableSpec) -> List[str]:
    try:
        return [p for c in t.constraints for p in sweeps_common._parts(c)]
    except ValueError:
        return list(t.constraints)


def _program(x: Side) -> Cell:
    assert x.own is not None
    s = x.own
    if s.launcher.submit:
        return {"text": "", "words": [str(w) for w in s.launcher.submit], "_key": tuple(s.launcher.submit)}
    if s.demo is not None:
        return _cell("", "demo")
    return _cell(", ".join(os.path.basename(p) for t in s.tables for p in t.paths), "table")


def _mark_words(cells: List[Cell]) -> None:
    """Of two long commands, the words that are not in the other (`marks`): the eye finds them, the user does not."""
    first = next((c["words"] for c in cells if c and c.get("words")), None)
    seen: Set[int] = set()
    if first is None:
        return
    for c in cells:
        if c is None or not c.get("words") or c["words"] is first:
            continue
        marks: List[int] = []
        for tag, i, j, m, n in SequenceMatcher(None, first, c["words"], autojunk=False).get_opcodes():
            if tag != "equal":
                seen |= set(range(i, j))
                marks += range(m, n)
        c["marks"] = marks
    for c in cells:
        if c is not None and c.get("words") is first:
            c["marks"] = sorted(seen)


def _single(x: Side) -> Dict[str, Cell]:
    """What stays at one value: an input no longer varied, a working assumption."""
    assert x.s is not None
    vs = {str(k): v for t in x.s.tables for k, v in (t.extra.get("only") or {}).items()}
    return {**{k: _cell(v) for k, v in vs.items()}, **{str(k): _cell(v) for k, v in (x.s.extra.get("assumed") or {}).items()}}


def _goal_text(x: Side) -> Cell:
    assert x.s is not None
    said = [(f"{t.name or t.id}: " if len(x.s.tables) > 1 else "") + goals.label(t.objective, goals.front_of(x.s)) for t in x.s.tables if goals.label(t.objective)]
    return _cell("; ".join(said)) if said else _cell("", "no_goal")


def _differs(xs: List[Side]) -> List[Dict[str, Any]]:
    """Every line that could differ: {group, key, name?, cells, differs}."""
    rows: List[Dict[str, Any]] = []

    def add(group: str, key: str, cells: List[Cell], name: str = "") -> None:
        if not any(cells):
            return
        keys = [json.dumps(c.pop("_key"), default=str) if c else "" for c in cells]
        rows.append({"group": group, "key": key, "name": name, "cells": cells, "differs": len(set(keys)) > 1})

    def each(group: str, key: str, found: List[Dict[Any, Cell]]) -> None:
        for k in dict.fromkeys(k for f in found for k in f):
            name, how = k if isinstance(k, tuple) else (k, "")
            add(group, {"<": "at_most", ">": "at_least"}.get(how, key), [f.get(k) for f in found], name)
    ss = [x.s for x in xs if x.s is not None]
    words = [_program(x) for x in xs]
    _mark_words(words)
    add("program", "program", words)
    add("program", "folder", [_cell((s.launcher.extra.get("workdir") or {}).get("folder")) for s in ss])
    each("params", "param", [_inputs(x, "param") for x in xs])
    each("fixed", "fixed", [_single(x) for x in xs])
    each("conditions", "condition", [{formula.readable(c): _cell("", "yes") for c in s.search.constraints} for s in ss])
    each("scenarios", "scenario", [_inputs(x, "hold") for x in xs])
    each("scenarios", "left_out", [{c: _cell(", ".join(map(str, v))) for t in s.tables for c, v in t.drop.items() if v} for s in ss])
    ways = [scenarios.settings(s).mode for s in ss]
    add("scenarios", "scenario_mode", [_cell("", "scen_" + w) for w in ways])
    mc = [montecarlo.settings(s) for s in ss]
    add("scenarios", "samples", [_cell(f"{m.count}", m.statistic, (m.count, m.statistic, m.chance)) if m else None for m in mc])
    each("limits", "limit", [_limits(x) for x in xs])
    add("goal", "goal", [_goal_text(x) for x in xs])
    add("goal", "judged", [_cell("", "judge_" + s.tables[0].aggregate) if s.tables else None for s in ss])
    planned = [bool(s.launcher.submit) for s in ss]                      # (a ready table chooses no runs)
    way = [loop.next_settings(s) for s in ss]
    add("chosen_by", "strategy", [_cell("", "way_" + w["strategy"]) if p else None for w, p in zip(way, planned)])
    add("chosen_by", "batch", [_cell(s.next.batch) if p else None for s, p in zip(ss, planned)])
    for k in STOPS:
        add("chosen_by", "stop_" + k, [_cell(values_reader.number_text(v)) if p and (v := (w["stop"] or {}).get(k)) is not None and isinstance(v, (int, float)) else None
                                       for w, p in zip(way, planned)])
    add("rounds", "rounds", [_cell(len(s.history)) for s in ss])
    add("rounds", "runs", [_cell(_ran(x)) for x in xs])
    add("rounds", "not_counted", [_cell(", ".join(map(str, sorted(studies.round_choice(s, "not_counted"))))) for s in ss])
    return rows


def _ran(x: Side) -> int:
    """The runs with a result that count."""
    return sum(len(td.df) for td in x.tds)


# ------------------------------------------------------------------ the best of each

def _sign(s: studies.Study) -> float:
    return 1.0 if s.tables[0].objective.sense == "min" else -1.0


def _has_goal(s: studies.Study) -> bool:
    return all(goals.label(t.objective) for t in s.tables)


def _shown(x: Side) -> Tuple[Optional[Dict[str, Any]], bool]:
    """(the row shown, it is the best): the best, else the one that came closest to the limits."""
    if x.best is not None or not x.ranked:
        return x.best, x.best is not None
    near = [r for r in x.ranked["rows"] if np.isfinite(r["away"]["total"])]
    return min(near, key=lambda r: r["away"]["total"]) if near else None, False


def _goal_name(s: studies.Study) -> str:
    """"": several systems with a goal each - what they are ranked by is a score of them all, no result of any."""
    return goals.label(s.tables[0].objective) if len(s.tables) == 1 or sweeps_common.combine_mode(s) == "minworst" else ""


def _goal_of(x: Side, row: Dict[str, Any]) -> Optional[float]:
    """The goal of a combination, also of one that breaks a limit."""
    if x.s is None or not _has_goal(x.s):
        return None
    if row["score"] is not None:
        return float(row["score"])
    v = row["away"]["scores"][0] if len(x.s.tables) == 1 else np.nan
    return float(v * _sign(x.s)) if np.isfinite(v) else None


def _judged(ranked: Dict[str, Any], s: studies.Study, row: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Each limit at this combination: {limit, met (None: not known), by (inside or over it), value, at}."""
    out = []
    parts = [(t, p) for t in s.tables for p in _parts(t)]
    for (t, p), said, m, at in zip(parts, ranked["limits"], row["away"]["margins"], row["away"]["where"]):
        known, one = bool(np.isfinite(m)), formula.limit_of(p)
        value = None if one is None or not known or said.get("flag") else one[2] + (m if one[1].startswith("<") else -m)
        out.append({"limit": (f"{t.name or t.id}: " if len(s.tables) > 1 else "") + said["limit"], "column": one[0] if one else None, "met": bool(m <= 0) if known else None,
                    "by": abs(float(m)) if known and not said.get("flag") else None, "value": value, "at": studies.no_nan(at)})
    return out


def _results(x: Side, row: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
    """Every result of a combination over its runs: {name: {lo, hi}}."""
    out: Dict[str, Dict[str, float]] = {}
    assert x.s is not None
    for td, p in zip(x.tds, row["tables"]):
        at = [i for i in p["runs"] if i >= 0]
        if td.at is not None:                              # their places in the files -> in the rows that count
            at = np.flatnonzero(np.isin(td.at, at)).tolist()
        runs = td.df.iloc[at]
        for c, v in (p["local"] or {}).items():
            runs = runs[runs[c] == v]
        inputs = {*td.shared, *td.local, *td.scenarios, *td.mc, *td.gone}
        named = [c for c, r in td.roles.items() if r == "output"] + [c for q in [*_parts(td.spec), td.spec.objective.expr] for c in _reads(q)]
        for c in dict.fromkeys(named):
            if c not in runs.columns or c in inputs:
                continue
            v = pd.to_numeric(runs[c], errors="coerce").dropna()
            if len(v):
                out[(f"{td.spec.name or td.spec.id}: " if len(x.tds) > 1 else "") + c] = {"lo": float(v.min()), "hi": float(v.max())}
    return out


def _inputs_of(row: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(row["values"])
    for p in row["tables"]:
        for c, v in (p["local"] or {}).items():
            out[c if len(row["tables"]) == 1 else f"{p['table']}: {c}"] = v
    return studies.no_nan(out)


def _side(x: Side) -> Dict[str, Any]:
    out: Dict[str, Any] = {"path": x.path, "name": x.name, "dirty": x.dirty, "running": x.running, "error": x.error, "renamed": x.renamed, "why": x.why,
                           "rounds": len(x.s.history) if x.s else 0, "runs": _ran(x), "tried": 0, "meet": 0, "best": None, "computed_on": None}
    if x.ranked is None or x.s is None:
        return out
    row, best = _shown(x)
    out.update(tried=x.ranked["counts"]["values"], meet=x.ranked["counts"]["feasible"], warnings=[w.get("code") for w in x.ranked.get("warnings") or []])
    if row is not None:
        out["best"] = {"meets": best, "values": _inputs_of(row), "goal": _goal_of(x, row), "goal_name": _goal_name(x.s), "results": _results(x, row),
                       "limits": _judged(x.ranked, x.s, row), "runs": sum(len(p["runs"]) for p in row["tables"]), "incomplete": bool(row["incomplete"])}
    return out


def _names(sides: List[Side]) -> Dict[str, List[str]]:
    """The lines of the table of the bests, in the first study's order."""
    rows = [(x, r) for x in sides for r in [_shown(x)[0]] if r is not None and x.s is not None]
    return {"inputs": list(dict.fromkeys(k for _, r in rows for k in _inputs_of(r))),
            "results": list(dict.fromkeys(k for x, r in rows for k in _results(x, r))),
            "limits": list(dict.fromkeys(q["limit"] for x, r in rows if x.ranked and x.s for q in _judged(x.ranked, x.s, r)))}


# ------------------------------------------------------------------ which is better

def _tables_alike(a: studies.Study, b: studies.Study) -> bool:
    return len(a.tables) == len(b.tables) and (len(a.tables) == 1 or sweeps_common.combine_mode(a) == sweeps_common.combine_mode(b))


def _one_scale(o: studies.Objective, u: studies.Objective) -> bool:
    """Two scores may be held against each other: every output's scale is kept, the same in both - one that is not is measured on each study's own runs."""
    return not goals.terms(o) or o.expr == u.expr and all(goals.scale_of(t) for x in (o, u) for t in goals.terms(x))


def _why_not(a: Side, b: Side) -> List[Dict[str, Any]]:
    """What keeps the goal of `b` from being held against the goal of `a`, a code each; []: nothing."""
    out: List[Dict[str, Any]] = []
    x, y = a.s, b.s
    assert x is not None and y is not None
    if not _has_goal(x) or not _has_goal(y):
        return [{"code": "no_goal", "both": not _has_goal(x) and not _has_goal(y), "first": not _has_goal(x)}]
    if not _tables_alike(x, y):
        return [{"code": "systems"}]
    if goals.front_of(x) != goals.front_of(y):
        out.append({"code": "front"})
    for t, u in zip(x.tables, y.tables):
        if goals.same(t.objective) != goals.same(u.objective):
            turned = goals.same(replace(t.objective, sense="min")) == goals.same(replace(u.objective, sense="min"))
            out.append({"code": "direction" if turned else "goal", "first": goals.label(t.objective), "this": goals.label(u.objective)})
        elif not _one_scale(t.objective, u.objective) or len(x.tables) > 1 and sweeps_common.combine_mode(x) == "pareto":
            out.append({"code": "scaled"})                 # each study's score is on a scale of its own results
        if t.aggregate != u.aggregate:
            out.append({"code": "judged", "first": t.aggregate, "this": u.aggregate})
    m, n = montecarlo.settings(x), montecarlo.settings(y)
    if (m and (m.statistic, m.chance)) != (n and (n.statistic, n.chance)):
        out.append({"code": "samples"})
    la, lb = _limits(a), _limits(b)
    odd = [{"name": k[0], "side": {"<": "at_most", ">": "at_least"}.get(k[1], ""), "first": (la.get(k) or {}).get("text"), "this": (lb.get(k) or {}).get("text"),
            "in_first": k in la, "in_this": k in lb} for k in dict.fromkeys([*la, *lb]) if (la.get(k) or {}).get("text") != (lb.get(k) or {}).get("text") or (k in la) != (k in lb)]
    if odd:
        out.append({"code": "limits", "limits": odd})
    held = [{c: _seen(td.df.loc[~td.df[c].isin(td.spec.drop.get(c, [])), c]) for td in z.tds for c in td.scenarios} for z in (a, b)]
    for c in dict.fromkeys([*held[0], *held[1]]):
        if held[0].get(c) != held[1].get(c):
            out.append({"code": "scenarios", "name": c, "first": held[0].get(c), "this": held[1].get(c)})
    return out


def _winner(goal: Dict[int, Optional[float]], sign: float) -> Dict[str, Any]:
    """{better, equal, by}: of the studies held against each other; a study with no combination that meets the limits (None) is behind one with."""
    have = sorted(((v * sign, i) for i, v in goal.items() if v is not None))
    if len(goal) < 2 or not have:
        return {"better": None, "equal": False, "by": None}
    if len(have) == 1:
        return {"better": have[0][1], "equal": False, "by": None}
    (v, i), (w, _) = have[0], have[1]
    if abs(w - v) <= 1e-9 * max(abs(v), abs(w)):
        return {"better": None, "equal": True, "by": 0.0}
    return {"better": i, "equal": False, "by": w - v}


def _verdict(sides: List[Side]) -> Dict[str, Any]:
    """{first, compared: [i], why: {i: [...]}, better, equal, by}: all are held against the first that has results."""
    has = [i for i, x in enumerate(sides) if x.ranked is not None]
    out: Dict[str, Any] = {"first": has[0] if has else None, "compared": [], "why": {}, "better": None, "equal": False, "by": None}
    if len(has) < 2:
        return out
    a = sides[has[0]]
    out["why"] = {str(i): w for i in has[1:] if (w := _why_not(a, sides[i]))}
    out["compared"] = [i for i in has if str(i) not in out["why"]]
    if len(out["compared"]) > 1 and a.s is not None:
        out.update(_winner({i: r["score"] if (r := sides[i].best) else None for i in out["compared"]}, _sign(a.s)))
    return out


def _by_first(sides: List[Side], verdict: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Where the limits differ: every study ranked again by the first one's limits - does its best meet them, and which is
    its best by them. None: the limits are the same (or the first has none)."""
    a = sides[verdict["first"]] if verdict["first"] is not None else None
    odd = {int(i): w for i, w in verdict["why"].items() if any(x["code"] == "limits" for x in w)}
    if a is None or a.s is None or not odd or not any(_parts(t) for t in a.s.tables):
        return None
    out: List[Optional[Dict[str, Any]]] = [None] * len(sides)
    goal: Dict[int, Optional[float]] = {}
    for i, x in enumerate(sides):
        if x.ranked is None or x.s is None or len(x.s.tables) != len(a.s.tables):
            continue
        need = {c for t, td in zip(a.s.tables, x.tds) for p in _parts(t) for c in _reads(p) if c not in td.df.columns}
        if need:
            out[i] = {"missing": sorted(need)}
            continue
        s = replace(x.s, tables=[replace(t, constraints=list(f.constraints)) for t, f in zip(x.s.tables, a.s.tables)])
        try:
            r = sweeps_common.rank(s, x.frames, detail=True)
        except (OSError, ValueError, KeyError) as e:
            out[i] = {"missing": [], "why": str(e)}
            continue
        top = next((row for row in r["rows"] if row["feasible"]), None)
        was, is_best = _shown(x)
        now = next((row for row in r["rows"] if was is not None and row["values"] == was["values"]), None)
        out[i] = {"missing": [], "limits": _judged(r, s, now) if now else [], "meets": bool(now and now["feasible"]), "same": is_best and now is not None and now is top,
                  "best": top and {"values": _inputs_of(top), "goal": top["score"] if _has_goal(s) else None}, "meet": r["counts"]["feasible"]}
        if i == verdict["first"] or all(w["code"] == "limits" for w in verdict["why"].get(str(i), [])):
            goal[i] = top["score"] if top else None
    return {"sides": out, "compared": sorted(goal), **_winner(goal, _sign(a.s))}


# ------------------------------------------------------------------ all of them in one picture

def _picture(sides: List[Side]) -> Dict[str, Any]:
    """Each study's combinations - the goal along a parameter all of them have: {params: {name: [per study [[x, goal, met]]]}, why}.
    Many: one point per cell finer than a pixel, the best always - nothing that would be seen is left out."""
    xs = [x for x in sides if x.ranked is not None and x.s is not None]
    out: Dict[str, Any] = {"params": {}, "why": "", "goal": "", "not_drawn": [0] * len(sides)}
    if len(xs) < 2:
        return {**out, "why": "one"}
    first = xs[0].s
    assert first is not None
    if any(len(x.tds) != 1 for x in xs):
        return {**out, "why": "systems"}
    if not all(_has_goal(x.s) and goals.same(x.s.tables[0].objective) == goals.same(first.tables[0].objective) for x in xs if x.s):
        return {**out, "why": "goal"}
    if any(x.s and not _one_scale(first.tables[0].objective, x.s.tables[0].objective) for x in xs):
        return {**out, "why": "scaled"}
    names = [c for c in xs[0].tds[0].shared if all(c in x.tds[0].shared and pd.api.types.is_numeric_dtype(x.tds[0].df[c]) for x in xs)]
    if not names:
        return {**out, "why": "params"}
    out["goal"] = goals.label(first.tables[0].objective)
    rows: List[List[Dict[str, Any]]] = [x.ranked["rows"] if x.ranked is not None else [] for x in sides]
    pts = [[(r, g) for r in got if (g := _goal_of(x, r)) is not None] for x, got in zip(sides, rows)]
    out["not_drawn"] = [len(r) - len(p) for r, p in zip(rows, pts)]
    for c in names:
        drawn = [[[float(r["values"][c]), g, bool(r["feasible"])] for r, g in p if isinstance(r["values"].get(c), (int, float))] for p in pts]
        every = [q for d in drawn for q in d]
        if every:
            box = [min(q[0] for q in every), max(q[0] for q in every), min(q[1] for q in every), max(q[1] for q in every)]
            out["params"][c] = [_thin(d, box) for d in drawn]
    return out


def _thin(pts: List[List[Any]], box: List[float]) -> List[List[Any]]:
    if len(pts) <= WHOLE:
        return pts
    a = np.array(pts, float)
    ix = np.floor((a[:, 0] - box[0]) / ((box[1] - box[0]) or 1.0) * CELLS[0])
    iy = np.floor((a[:, 1] - box[2]) / ((box[3] - box[2]) or 1.0) * CELLS[1])
    _, keep = np.unique(np.column_stack([ix, iy, a[:, 2]]), axis=0, return_index=True)
    ends = [int(np.argmin(a[:, 0])), int(np.argmax(a[:, 0])), int(np.argmin(a[:, 1])), int(np.argmax(a[:, 1])), 0]     # (0: the ranking's first)
    return [pts[i] for i in sorted({*keep.tolist(), *ends})]
