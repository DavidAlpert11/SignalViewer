"""SWP-2, *Is it steady?* (the owner, 2026-12-28): the best often lies at the edge of a limit, where a small change of a parameter
is enough to leave it. A round around one combination: each parameter a little to each side by itself - which one it cannot
bear -, then some together. The same tolerance as a table's *Is it robust?* (sweep/grid.tolerance_band): {mode: pct | abs, value}.

    settings   `next.steady` of the study: {"pct": 5, "tol": {"angle": {"mode": "abs", "value": 0.5}}} - all optional
    moves      a word does not move; a parameter typed as a list keeps to its values unless it is given a tolerance of its own;
               whole numbers move by one at least; nothing goes past the range or a condition on the inputs
    answer     after the round: in how many it holds, which parameter breaks which limit and at about what change; and when it
               does not hold: the combination already run that should bear the same changes, by the estimates (svcore/steer.py) -
               expected, not checked: checking it is the same round around it"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import next_sets, run_pool, steer
from svcore import study as studies
from svcore import sweeps_common
from svcore.around import _is_list, _k
from svcore.sweep.derived import DerivedError, row_formula

KEY = "steady"
RUNS = 16
PCT = 5.0
SURE = 0.8                       # an estimate says a combination bears the changes: every limit holds with this chance, at each of them


def settings(s: studies.Study) -> Dict[str, Any]:
    v = s.next.extra.get(KEY)
    v = v if isinstance(v, dict) else {}
    pct, tol = v.get("pct"), v.get("tol")
    return {"pct": float(pct) if isinstance(pct, (int, float)) and pct > 0 else PCT, "tol": tol if isinstance(tol, dict) else {}}


def change_of(s: studies.Study, space: next_sets.Space, j: int, at: float) -> float:
    """By how much parameter j moves from `at` (0: it does not)."""
    name, p, st = space.names[j], space.params[j], settings(s)
    own = st["tol"].get(name)
    if "words" in p or any(j in g for g in space.links):
        return 0.0
    if isinstance(own, dict) and isinstance(own.get("value"), (int, float)):
        d = abs(float(own["value"]))
        d = d if own.get("mode") == "abs" else d / 100 * (abs(at) or p["hi"] - p["lo"])
    elif _is_list(s.search.params.get(name) or studies.SearchParam()):
        return 0.0
    else:
        # (5 % of a value near 0 is no change at all: a part of its range at least)
        d = max(st["pct"] / 100 * abs(at), st["pct"] / 500 * (p["hi"] - p["lo"])) if at else st["pct"] / 100 * (p["hi"] - p["lo"])
    return max(1.0, round(d)) if p["int"] and d > 0 else d


def _around(space: next_sets.Space, at: np.ndarray, by: np.ndarray, runs: int) -> List[Tuple[float, ...]]:
    """Each alone to both sides, then together in turns of sides that repeat for the same study."""
    d = [j for j in range(len(by)) if by[j] > 0]
    signs = [np.eye(len(by))[j] * side for j in d for side in (-1, 1)]
    rng = np.random.default_rng(16)
    if len(d) > 1:
        signs += [np.where(by > 0, rng.choice([-1.0, 1.0], len(by)), 0.0) for _ in range(8 * runs)]
    out: Dict[Tuple[float, ...], None] = {}
    lo, hi = np.array([p["lo"] for p in space.params]), np.array([p["hi"] for p in space.params])
    for g in signs:
        x = np.round(np.where(g != 0, np.clip(at + g * by, np.minimum(lo, at), np.maximum(hi, at)), at), 12)
        if np.allclose(x, at) or not (_conditions(space, x[None, :])[0]):
            continue
        out.setdefault(tuple(float(v) for v in x))
    return list(out)[:max(runs, 2 * len(d))]


def _conditions(space: next_sets.Space, x: np.ndarray) -> np.ndarray:
    ok = np.ones(len(x), bool)
    for c in space.constraints:
        try:
            ok &= np.asarray(row_formula(space.frame(x), c)) != 0
        except DerivedError as e:
            raise sweeps_common.StudyError(f"A limit on the inputs: {e}") from None
    return ok


def look(s: studies.Study, kn: next_sets.Known, of: Any = None) -> Dict[str, Any]:
    """What the round would run: {values, change: {name: by}, sets: [{name: value}], still: [names that do not move],
    per: runs of one combination, error}."""
    names = kn.space.names
    out: Dict[str, Any] = {"values": None, "change": {}, "sets": [], "still": [], "per": run_pool.scenario_combos(s), "error": None}
    row = next((r for r in kn.rows if (r["feasible"] if of in (None, "best") else all(_k(r["values"].get(n)) == _k(of.get(n)) for n in names))), None)
    if row is None:
        return {**out, "error": "no_best"}
    at = np.array([kn.space.code(j, row["values"][n]) for j, n in enumerate(names)], float)
    by = np.array([change_of(s, kn.space, j, float(at[j])) for j in range(len(names))])
    ran = {tuple(_k(v) for v in t) for t in run_pool.taken_sets(s, names)}
    sets = [{n: kn.space.value(j, v) for j, (n, v) in enumerate(zip(names, x))} for x in _around(kn.space, at, by, RUNS)]
    new = [x for x in sets if tuple(_k(x[n]) for n in names) not in ran]
    return {**out, "values": row["values"], "change": {n: float(b) for n, b in zip(names, by) if b > 0}, "sets": new, "all": sets,
            "still": [n for n, b in zip(names, by) if b == 0], "error": None if sets else "nothing_moves"}


def answer(s: studies.Study, ranked: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """What the last such round says: {round, values, best: still the best, of, holds, unknown, breaks: [{column, by, at, limit}] - the most
    sensitive first, steady, change}. by: the change that breaks it, worked out on the line between the two runs; None: no such round, or
    it has not come back."""
    r = next((r for r in reversed(s.history) if isinstance(r.extra.get(KEY), dict)), None)
    if r is None or not ranked.get("rows") or "away" not in ranked["rows"][0]:
        return None
    said, limits = r.extra[KEY], ranked["limits"]
    names = list(said["values"])
    rows = {tuple(_k(x["values"].get(n)) for n in names): x for x in ranked["rows"]}
    me = rows.get(tuple(_k(said["values"][n]) for n in names))
    got = [(x, rows.get(tuple(_k(x[n]) for n in names))) for x in said["sets"]]
    back = [(x, y) for x, y in got if y is not None]
    if me is None or not back:
        return None
    holds = sum(1 for _, y in back if y["feasible"])
    unknown = sum(1 for _, y in back if not y["feasible"] and (y["away"]["failed"] or math.isnan(y["away"]["total"])))
    breaks: List[Dict[str, Any]] = []
    for x, y in back:
        moved = [n for n in names if _k(x[n]) != _k(said["values"][n])]
        if len(moved) != 1 or y["feasible"]:
            continue
        n, by = moved[0], float(x[moved[0]]) - float(said["values"][moved[0]])
        one: Dict[str, Any] = {"column": n, "by": by, "at": float(x[n]), "limit": None}
        for k, (a, b) in enumerate(zip(me["away"]["margins"], y["away"]["margins"])):
            if b > 0 and a <= 0:
                part = by * (-a / (b - a))
                if one["limit"] is None or abs(part) < abs(one["by"]):
                    one.update(limit=limits[k]["limit"], by=part, at=float(said["values"][n]) + part)
        breaks.append(one)
    size = {n: abs(float(said["values"][n])) or 1.0 for n in said["change"]}
    breaks.sort(key=lambda b: abs(b["by"]) / size.get(b["column"], 1.0))
    top = next((x for x in ranked["rows"] if x["feasible"]), None)
    return {"round": r.round, "values": said["values"], "best": top is not None and all(_k(top["values"].get(n)) == _k(said["values"][n]) for n in names),
            "score": me["score"], "of": len(back), "sent": len(got), "holds": holds, "unknown": unknown, "breaks": breaks, "steady": holds == len(got),
            "goal": _goal_there(s, me, [y for _, y in back]), "change": said["change"]}


def _goal_there(s: studies.Study, me: Dict[str, Any], back: Sequence[Dict[str, Any]]) -> Optional[Dict[str, float]]:
    """What the small changes do to the goal: {here, worst} - it may hold every limit and still be no place to stay. None: no goal,
    or none of them has one."""
    if me["score"] is None or not s.tables or not s.tables[0].objective.expr:
        return None
    v = [float(y["score"]) for y in back if y["score"] is not None]
    return {"here": float(me["score"]), "worst": (min if s.tables[0].objective.sense == "max" else max)(v)} if v else None


def instead(s: studies.Study, kn: next_sets.Known) -> Optional[Dict[str, Any]]:
    """The best combination already run that is expected to bear the changes: {values, score, chance}; None: no such one. By the
    estimates of the limits, at each of the places a round around it would run."""
    names = kn.space.names
    engine = steer.Steer(kn.space, kn.space.words, kn.runs)
    for i in [i for i in engine.order if kn.runs.holds[i]][:200]:
        at = kn.runs.x[i]
        by = np.array([change_of(s, kn.space, j, float(at[j])) for j in range(len(names))])
        x = np.array(_around(kn.space, at, by, RUNS))
        if not len(x):
            return None
        chance = float(np.exp(engine.chance(x)).min())
        if chance >= SURE:
            return {"values": kn.rows[i]["values"], "score": kn.rows[i]["score"], "chance": round(chance, 2)}
    return None


def record(got: Dict[str, Any], names: Sequence[str]) -> Dict[str, Any]:
    """What the round keeps in the study file."""
    return {"values": {n: got["values"][n] for n in names}, "change": got["change"], "sets": got["all"]}


def lines(a: Dict[str, Any]) -> List[str]:
    """The answer in words, for the command line."""
    out = [f"It holds in {a['holds']} of {a['of']} small changes around it" + (f" ({a['unknown']} gave no result)" if a["unknown"] else "") + "."]
    if a["of"] < a["sent"]:
        out.append(f"  {a['sent'] - a['of']} of them have not come back: not known yet.")
    if a.get("goal"):
        out.append(f"  The goal there: {a['goal']['here']:.5g} here, {a['goal']['worst']:.5g} at the worst of them.")
    for b in a["breaks"][:3]:
        v = float(a["values"][b["column"]])
        share = f" ({abs(b['by'] / v) * 100:.2g} %)" if v else ""
        out.append(f"  {b['column']} {'+' if b['by'] > 0 else '-'}{abs(b['by']):.3g}{share} breaks {b['limit'] or 'it: no result there'}.")
    return out
