"""The next round of a study with design choices (SX3, owner 2026-12-13): every engine runs per branch.

A study's `options` (svcore/sweep/options.py) splits its space into branches (controller=PID / filter_type=A, ...).
Each live branch is shown to the engine as a study of its own (`view`): its parameters only (the shared ones and those
under the values of its path - never an option column, which is fixed along the path), the runs of that branch only
(the tables read through `_branch`, svcore/sweeps_common.load_tables; the history's proposals of that branch). Every
engine - the envelope's next part, near the best, genetic, my optimizer, a new envelope by hand, and round 1 - then
proposes for that branch as it always does; the round is the union, each set carrying its path's option values and
leaving the other branches' parameters empty ("not applicable").

A branch can be stopped (`next.branches[label].stopped`): by hand ("drop LQR"), or by the rule `next.branch_rule`
{pct, rounds} - its best worse than the best branch's by more than pct % for `rounds` rounds in a row (after each
round, from the progress points' per-branch bests). A stopped branch proposes nothing; its runs stay in the tables.
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional, Tuple

from svcore import study as studies
from svcore.sweep.options import branch_params, leaves, path_label, tree_columns  # noqa: F401  (tree_columns: run_pool)

Path = List[Tuple[str, str]]


def tree(s: studies.Study) -> Optional[Dict[str, Any]]:
    t = s.extra.get("options")
    return t if isinstance(t, dict) and t.get("column") and isinstance(t.get("values"), dict) else None


def settings(s: studies.Study) -> Dict[str, Any]:
    b = s.next.extra.get("branches")
    return b if isinstance(b, dict) else {}


def stopped(s: studies.Study, label: str) -> bool:
    x = settings(s).get(label)
    return isinstance(x, dict) and bool(x.get("stopped"))


def all_branches(s: studies.Study) -> List[Path]:
    t = tree(s)
    return leaves(t) if t else []


def live(s: studies.Study) -> List[Path]:
    return [p for p in all_branches(s) if not stopped(s, path_label(p))]


def keeps(s: studies.Study, path: Path):
    """Whether a parameter name belongs to the branch: shared (under no value) or under a value of its path."""
    t = tree(s)
    opts, owned = tree_columns(t)
    mine = set(branch_params(t, path))
    return lambda n: n not in opts and (n not in owned or n in mine)


def named(s: studies.Study, values: Dict[str, Any]) -> Dict[str, Any]:
    """A combination by the study's own names of its columns, also when it says a table's (`rename`: the table's -> the study's)."""
    own = {o: c for t in s.tables for o, c in t.rename.items()}
    return {**{own.get(c, c): v for c, v in values.items()}, **{c: v for c, v in values.items() if v is not None and c not in own}}


def matches(values: Dict[str, Any], path: Path) -> bool:
    """A proposal's values are on the branch: each option column of the path has the path's value."""
    def same(a: Any, b: str) -> bool:
        if a is None:
            return False
        if isinstance(a, float) and a.is_integer():
            a = int(a)
        return str(a) == str(b)
    return all(same(values.get(c), v) for c, v in path)


def view(s: studies.Study, path: Path) -> studies.Study:
    """The study as one branch sees it (module docstring). In memory only: never saved."""
    keep = keeps(s, path)
    b = copy.deepcopy(s)
    b.extra.pop("options", None)
    b.shared = [p for p in b.shared if keep(p.name)]
    b.search.params = {n: p for n, p in b.search.params.items() if keep(n)}
    for r in b.history:
        r.proposals = [p for p in r.proposals if matches(p.values, path)]
    b._branch = list(path)                     # type: ignore[attr-defined]   # read by sweeps_common.load_tables
    b._branch_tag = "_".join(f"{c}-{v}" for c, v in path)     # type: ignore[attr-defined]   # its own optimizer files
    return b


def union(per: List[Tuple[Path, List[str], List[List[Any]]]], all_names: List[str]) -> Tuple[List[str], List[List[Any]]]:
    """The branches' sets as one round: the names of every branch (their option columns first), each set with its path's
    values and None ("not applicable") for the parameters of the other branches."""
    opt_cols: List[str] = []
    for path, _, _ in per:
        for c, _v in path:
            if c not in opt_cols:
                opt_cols.append(c)
    names = opt_cols + [n for n in all_names if n not in opt_cols]
    for _, ns, _ in per:
        names += [n for n in ns if n not in names]
    rows: List[List[Any]] = []
    for path, ns, sets in per:
        at = dict(path)
        for row in sets:
            v = dict(zip(ns, row))
            rows.append([at[n] if n in at else v.get(n) for n in names])
    return names, rows


def apply_rule(s: studies.Study, pts: List[Dict[str, Any]], sense: str) -> List[str]:
    """`next.branch_rule` {pct, rounds}: the branches whose best was worse than the best branch's by more than pct % in
    each of the last `rounds` points are stopped (written into the study). Returns their labels."""
    rule = s.next.extra.get("branch_rule")
    if not isinstance(rule, dict):
        return []
    try:
        pct, n = float(rule.get("pct") or 0), int(rule.get("rounds") or 0)
    except (TypeError, ValueError):
        return []
    if pct <= 0 or n <= 0 or len(pts) < n:
        return []
    last = pts[-n:]
    out: List[str] = []
    for p in live(s):
        lab = path_label(p)

        def worse(pt: Dict[str, Any]) -> bool:
            bb = pt.get("branches") or {}
            mine = bb.get(lab)
            vals = [v for v in bb.values() if v is not None]
            if mine is None or not vals:
                return False
            best = min(vals) if sense != "max" else max(vals)
            gap = (mine - best) if sense != "max" else (best - mine)
            return gap > abs(best) * pct / 100.0
        if all(worse(pt) for pt in last) and len(live(s)) - len(out) > 1:
            out.append(lab)
    if out:
        b = dict(settings(s))
        for lab in out:
            b[lab] = {"stopped": True, "why": f"worse than the best branch by more than {pct:g} % for {n} rounds"}
        s.next.extra["branches"] = b
        studies.save(s)
    return out
