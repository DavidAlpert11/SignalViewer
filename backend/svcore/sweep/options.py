"""Design choices nested to any depth (SX3, owner 2026-12-13: "a hyper-parameter - not sure whether A or B, and for
EACH the best set of the others").

A third kind of input, beside a *parameter* (I choose; the best combination is searched) and a *scenario* (the world
chooses; every value must hold): an **option** - I choose, but only after seeing each value at its own best tuning.
Options nest: under each value of an option column, the parameters that exist only there, and further options::

    controller: PID {kp, kd, filter_type: A {fa}, B {fb1, fb2}}, LQR {q, r}

The tree (the question's `options`, the study file's top-level `options`)::

    {"column": "controller", "values": {
        "PID": {"params": ["kp", "kd"], "options": {"column": "filter_type", "values": {
            "A": {"params": ["fa"]}, "B": {"params": ["fb1", "fb2"]}}}},
        "LQR": {"params": ["q", "r"]}}}

Parameters not under any value are shared. A run's *branch* is its path in the tree (controller=PID / filter_type=B).
A parameter outside its branch is "not applicable" (empty on those runs) - never a missing result, never a failure.

* `recognise` finds the tree in a table brought from outside: a column empty exactly on the rows where an option
  column has certain values belongs under the others; nested levels the same way, within each value's rows.
* `answer_tree` answers the question within each leaf branch (every scenario still has to hold - the one answer of
  svcore/sweep/evaluate.py through transfer._Value), then each option level picks its best child; each node carries
  its best set, goal, margins, the price against its siblings, and "no set holds" with the closest set.

No tree = one branch = the question as it always was.
"""
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np
import pandas as pd

from svcore.sweep.evaluate import QuestionError, _py, source_of
from svcore.sweep.missed import Together, several_goals
from svcore.sweep.shape import left_at, unused_of
from svcore.sweep.nearest import nearest
from svcore.sweep.transfer import SEP, _f, _fmt_v, _key, _match, _Value, closest_index, short_of

MAX_VALUES = 12          # an option column has 2..MAX_VALUES values (more: a parameter, not a choice)
MAX_LEAVES = 64          # the branches answered at once
MAX_DEPTH = 8
EMPTY_TEXT = {"", "-", "nan", "none", "n/a", "na", "null"}


# --- the tree --------------------------------------------------------------------------------------------------------

def _node(tree: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(tree, dict) or not tree.get("column") or not isinstance(tree.get("values"), dict):
        return None
    return tree


def tree_columns(tree: Any) -> Tuple[Set[str], Set[str]]:
    """Every option column and every parameter that belongs under some value of the tree."""
    opts: Set[str] = set()
    owned: Set[str] = set()

    def walk(n: Any, depth: int) -> None:
        n = _node(n)
        if n is None or depth > MAX_DEPTH:
            return
        opts.add(str(n["column"]))
        for sub in n["values"].values():
            sub = sub or {}
            owned.update(str(p) for p in sub.get("params") or [])
            walk(sub.get("options"), depth + 1)
    walk(tree, 0)
    return opts, owned


def leaves(tree: Any) -> List[List[Tuple[str, str]]]:
    """Every branch of the tree: its path [(column, value), ...] down to a value with no option under it."""
    out: List[List[Tuple[str, str]]] = []

    def walk(n: Any, path: List[Tuple[str, str]], depth: int) -> None:
        n = _node(n)
        if n is None or depth > MAX_DEPTH:
            if path:
                out.append(path)
            return
        for v, sub in n["values"].items():
            walk((sub or {}).get("options"), path + [(str(n["column"]), str(v))], depth + 1)
    walk(tree, [], 0)
    return out


def branch_params(tree: Any, path: Sequence[Tuple[str, str]]) -> List[str]:
    """The parameters a branch owns: those listed under each value along its path."""
    own: List[str] = []
    n = _node(tree)
    for col, v in path:
        if n is None or str(n["column"]) != col:
            break
        sub = n["values"].get(v) or {}
        own += [str(p) for p in sub.get("params") or []]
        n = _node(sub.get("options"))
    return own


def path_label(path: Sequence[Tuple[str, str]]) -> str:
    return SEP.join(f"{c}={v}" for c, v in path)


def validate(table: pd.DataFrame, tree: Any) -> None:
    """Say what is wrong with a tree in words an engineer can act on (a column that is not in the table...)."""
    n = _node(tree)
    if n is None:
        raise QuestionError("The design choices: give an option column and its values")
    opts, owned = tree_columns(tree)
    missing = sorted(c for c in opts | owned if c not in table.columns)
    if missing:
        raise QuestionError("The design choices name columns the table has not: " + ", ".join(missing)
                            + " - correct them in the Columns step")
    if len(leaves(tree)) > MAX_LEAVES:
        raise QuestionError(f"{len(leaves(tree))} branches - at most {MAX_LEAVES}: fewer values under the options")


# --- recognised in a table from outside ------------------------------------------------------------------------------

def _empty(s: pd.Series) -> np.ndarray:
    """Empty cells: NaN / None, or a text that says nothing ("", "-", "nan", "n/a")."""
    m = s.isna().to_numpy()
    if not pd.api.types.is_numeric_dtype(s):
        m = m | s.astype(str).str.strip().str.lower().isin(EMPTY_TEXT).to_numpy()
    return m


def _values(s: pd.Series) -> List[Any]:
    u = pd.unique(s.dropna())
    try:
        u = sorted(u)
    except TypeError:
        u = sorted(u, key=str)
    return [_py(v) for v in u]


def _belongs(empty: np.ndarray, masks: List[np.ndarray]) -> Optional[List[bool]]:
    """Under which values a column exists: absent (False) where it is empty on every row of the value, present (True)
    elsewhere - partly empty is present (a deeper option explains it). None when it is everywhere or nowhere."""
    out = []
    for m in masks:
        e = empty[m]
        if not len(e):
            return None
        out.append(not e.all())
    return out if any(out) and not all(out) else None


def recognise(table: pd.DataFrame, roles: Optional[Dict[str, str]] = None,
              columns: Optional[Sequence[str]] = None, _depth: int = 0) -> Optional[Dict[str, Any]]:
    """The option tree a table holds, or None. `columns`: those that may take part (default: the parameters by `roles`,
    or every column that is not an output / id). An option column is fully filled with 2..MAX_VALUES values; a column
    belongs under its values when it is empty on exactly the rows of the others. The option that explains the most
    columns is taken (ties: the fewer values, then the table's order); then the same within each value's rows."""
    if _depth > MAX_DEPTH or not len(table):
        return None
    roles = roles or {}
    if columns is None:
        columns = [c for c in table.columns
                   if (roles.get(c) == "param" if roles else roles.get(c) not in ("output", "id", "recording"))]
    cols = [c for c in columns if c in table.columns]
    empties = {c: _empty(table[c]) for c in cols}
    best: Optional[Tuple[int, int, int, str, List[Any], Dict[str, List[bool]]]] = None
    for at, x in enumerate(cols):
        if empties[x].any():
            continue
        vals = [_py(v) for v in pd.unique(table[x].dropna())]      # as the table has them, the first seen first
        if not 2 <= len(vals) <= MAX_VALUES:
            continue
        masks = [_match(table[x], v) for v in vals]
        under = {}
        for c in cols:
            if c == x:
                continue
            b = _belongs(empties[c], masks)
            if b is not None:
                under[c] = b
        if not under:
            continue
        score = (-len(under), len(vals), at)
        if best is None or score < best[:3]:
            best = (*score, x, vals, under)
    if best is None:
        return None
    _, _, _, x, vals, under = best
    node: Dict[str, Any] = {"column": x, "values": {}}
    for k, v in enumerate(vals):
        own = [c for c in cols if c in under and under[c][k]]
        rows = table[_match(table[x], v)]
        sub = recognise(rows, roles, own, _depth + 1) if len(own) > 1 else None
        nested: Set[str] = set()
        if sub:
            o, w = tree_columns(sub)
            nested = o | w
        entry: Dict[str, Any] = {"params": [c for c in own if c not in nested]}
        if sub:
            entry["options"] = sub
        node["values"][_fmt_v(v)] = entry
    return node


# --- answered branch by branch ---------------------------------------------------------------------------------------

def _question_for_branch(q: Dict, tree: Dict, path: Sequence[Tuple[str, str]]) -> Dict:
    """The question for one branch: the parameters and options of the other branches not applicable (role "ignore")."""
    opts, owned = tree_columns(tree)
    mine = set(branch_params(tree, path))
    roles = dict(q.get("roles") or {})
    for c in (opts | owned) - mine:
        roles[c] = "ignore"
    for c in opts:                                       # an option column of the path: one value here
        roles[c] = "ignore"
    qb = {**q, "roles": roles}
    qb.pop("options", None)
    qb["_branch"] = True                                 # (judged as in the whole answer: an output it has not is not held against it)
    qb["conditions"] = [c for c in q.get("conditions") or [] if roles.get(c.get("column")) != "ignore"
                        or c.get("column") not in opts | owned]
    return qb


def _set_of(V: _Value, i: int, unused: Sequence[str] = ()) -> Dict[str, Any]:
    """unused: the columns the question does not take into account - where this set was measured by them is told beside it (`left`)."""
    conds = []
    for c, lim in zip(V.conds, V.limits):
        m = _f(c["margin"][i])
        scale = abs(lim) if lim not in (None, 0.0) else 1.0
        conds.append({"ok": bool(c["ok"][i]), "worst": _f(c["worst"][i]), "margin": m,
                      "norm": None if m is None else m / scale})
    with_m = [(c["norm"], j) for j, c in enumerate(conds) if c["norm"] is not None]
    return {"params": {c: _py(V.a["data"][c][i]) for c in V.params},
            "goal": _f(V.goal[i]) if V.goal is not None else None, **({"goals": g} if (g := V.goals(i)) else {}),
            "holds": bool(V.holds[i]), "conditions": conds, "binding": min(with_m)[1] if with_m else None,
            "left": left_at(V.p, unused, i)}


def _leaf(table: pd.DataFrame, q: Dict, tree: Dict, path: List[Tuple[str, str]], top: int, unused: Sequence[str] = (), tog: Any = None) -> Dict[str, Any]:
    cols = [c for c, _ in path]
    combo: List[Any] = []
    for c, v in path:                                    # the value as the column holds it (2.0 for "2")
        hit = next((x for x in _values(table[c]) if _key([x]) == _key([v]) or _fmt_v(x) == v), v)
        combo.append(hit)
    base = {"path": [{"column": c, "value": v} for c, v in path], "label": path_label(path),
            "column": path[-1][0], "value": path[-1][1], "own": branch_params(tree, path)}
    m = np.ones(len(table), bool)
    for c, v in zip(cols, combo):
        m &= _match(table[c], v)
    if not m.any():
        return {**base, "runs": 0, "sets": 0, "holding": 0, "best": None, "top": [], "closest": None,
                "why": "no runs in this branch yet"}
    qb = _question_for_branch(q, tree, path)
    lab = path_label(path)
    rows = table[m]

    only_table = {c for c, _ in path} == {source_of(table)}          # (a joined table is no choice of a design: what it lacks is not known)

    def applies(c: Dict) -> bool:
        """A condition holds in a branch unless it names another branch (`branch`: a path's label or its start), or its
        column is empty on every run of this branch (an output only another branch has: not applicable)."""
        want = str(c.get("branch") or "")
        if want and not (lab == want or lab.startswith(want + SEP)):
            return False
        col = c.get("column")
        if col not in rows.columns or only_table:
            return True
        words = (table.attrs.get("words") or {}).get(col, [])                   # ("n/a", FAIL: it was asked for, and is not known)
        return words is None or bool(rows.index.isin(words).any()) or not _empty(rows[col]).all()
    skipped = [c.get("column") for c in qb.get("conditions") or [] if not applies(c)]
    qb["conditions"] = [c for c in qb.get("conditions") or [] if applies(c)]
    base["notApplicable"] = skipped
    try:
        V = _Value(table, qb, cols, SEP.join(v for _, v in path), combo)
    except QuestionError as e:
        return {**base, "runs": int(m.sum()), "sets": 0, "holding": 0, "best": None, "top": [], "closest": None,
                "why": str(e)}
    if tog:
        V.rank_together(tog)
    tops = [_set_of(V, i, unused) for i in V.ranked[:top]]
    ci = closest_index(V) if not tops else None
    return {**base, "runs": int(len(V.p.df)), "sets": int(V.p.n_sets), "holding": int(V.holds.sum()), "open": int(V.open.sum()),
            "best": tops[0] if tops else None, "top": tops, "each": _each(V, tog), "whole": is_whole(V),
            "score": V.score.get(V.ranked[0]) if V.ranked else None,
            "closest": None if ci is None else {**_set_of(V, ci, unused), "short": float(short_of(V)[ci])}, "params": list(V.params)}


def _each(V: _Value, tog: Any = None) -> Optional[List[Dict[str, Any]]]:
    """The best in each scenario by itself, of a ready table (None: a study's own, judged in every scenario - or no scenarios)."""
    from svcore.sweep.missed import missed
    m = missed(V.p, V.p.asked[1] if V.p.asked else {}, V.holds, always=True)
    if m is None:
        return None
    if tog:                                              # several goals: the first of its own in that scenario's ranking of all the choices
        for x in m["each"]:
            x["best"] = next(iter(tog.ranked(V.picks, x["at"])), None)
            if x["best"]:
                x["best"]["params"] = {c: v for c, v in x["best"]["params"].items() if c in V.params}
    return [{"at": x["at"], "sets": x["sets"], "holding": x["holding"], "goal": (x["best"] or {}).get("goal"), "params": (x["best"] or {}).get("params"),
             **({"score": x["best"]["score"], "goals": x["best"]["goals"]} if tog and x["best"] else {})} for x in m["each"]]


def is_whole(V: _Value) -> bool:
    """Its best was measured in every scenario its own rows have (nothing holds: nothing to say)."""
    return not V.ranked or bool(V.p.covered[V.ranked[0]] == V.p.n_combos)


def apart(parts: Sequence[Dict[str, Any]]) -> bool:
    """Whether choices may NOT be set beside each other by their bests: one was measured in some scenarios only, or not in the same ones -
    over all of them, one choice's calm wind would stand against another's strong one. parts: {each, whole} of each choice."""
    ran = [x for x in parts if x.get("each")]
    return any(not x["whole"] for x in ran) or len({frozenset(_key(list(e["at"].values())) for e in x["each"]) for x in ran}) > 1


def set_beside(Vs: Sequence[_Value], sign: Any, tog: Any = None) -> Optional[List[List[Dict[str, Any]]]]:
    """The choices `Vs` (a value of one column each) where their bests may not be compared: the best of each in each scenario, ★ the best
    there. None: they may be. The one rule for the design choices and for Decide by a column."""
    parts: List[Dict[str, Any]] = [{"each": _each(V, tog), "whole": is_whole(V)} for V in Vs]
    if not apart(parts):
        return None
    _stars(parts, sign)
    return [x["each"] or [] for x in parts]


def _worth(x: Dict[str, Any], sign: Any) -> float:
    """What a choice is compared by: the goal; several goals - its place in the ranking of all the choices together."""
    return x["score"] if x.get("score") is not None else sign(x["goal"] if "goal" in x else x["best"]["goal"])


def _stars(kids: List[Dict], sign: Any) -> None:
    """In each scenario by itself, which of the choices is the best."""
    best: Dict[Any, float] = {}
    for x in (y for k in kids for y in k.get("each") or [] if y["goal"] is not None):
        g = _key(list(x["at"].values()))
        best[g] = max(best.get(g, -np.inf), _worth(x, sign))
    for x in (y for k in kids for y in k.get("each") or []):
        x["star"] = x["goal"] is not None and _worth(x, sign) == best[_key(list(x["at"].values()))]


def _under(kids: List[Dict], sign: Any) -> List[Dict[str, Any]]:
    """What a choice with choices under it gives in each scenario: the best of those under it."""
    out: Dict[Any, Dict[str, Any]] = {}
    for k in kids:
        for x in k.get("each") or []:
            g = _key(list(x["at"].values()))
            was = out.setdefault(g, {"at": x["at"], "sets": 0, "holding": 0, "goal": None, "params": None})
            was["sets"], was["holding"] = was["sets"] + x["sets"], was["holding"] + x["holding"]
            if x["goal"] is not None and (was["goal"] is None or _worth(x, sign) > _worth(was, sign)):
                was.update({k: x[k] for k in ("score", "goals") if k in x})
                was["goal"], was["params"] = x["goal"], {**{k["column"]: k["value"]}, **(x["params"] or {})}
    return list(out.values())


def answer_tree(table: pd.DataFrame, q: Dict, tree: Optional[Dict] = None, top: int = 3) -> Dict[str, Any]:
    """The question answered branch by branch (module docstring). Returns the tree with each node's best (its best
    child's best), the price of each child against its best sibling and the best leaf overall."""
    tree = tree if tree is not None else q.get("options")
    validate(table, tree)
    assert tree is not None                              # validate refuses a missing tree
    goal = q.get("goal") or {}
    if not goal.get("column"):
        raise QuestionError("Choose what to optimize (the goal) first - each design choice is compared by its best set")
    maximize = goal.get("direction", "max") != "min"
    top = max(1, min(int(top or 1), 10))

    def sign(x: float) -> float:
        return x if maximize else -x

    def walk(n: Dict, path: List[Tuple[str, str]], depth: int) -> List[Dict[str, Any]]:
        kids = []
        for v, sub in n["values"].items():
            p = path + [(str(n["column"]), str(v))]
            inner = _node((sub or {}).get("options"))
            if inner is None or depth >= MAX_DEPTH:
                kids.append(_leaf(table, q, tree, p, top, unused, tog))
                continue
            children = walk(inner, p, depth + 1)
            node = {"path": [{"column": c, "value": x} for c, x in p], "label": path_label(p),
                    "column": str(n["column"]), "value": str(v), "own": branch_params(tree, p),
                    "option": str(inner["column"]), "children": children,
                    "runs": sum(c["runs"] for c in children), "sets": sum(c["sets"] for c in children),
                    "holding": sum(c["holding"] for c in children), "open": sum(c.get("open") or 0 for c in children)}
            win = _winner(children, sign)
            node["best"] = children[win]["best"] if win is not None else None
            node["score"] = children[win].get("score") if win is not None else None
            node["bestChild"] = children[win]["value"] if win is not None else None
            node["closest"] = None if win is not None else _closest_child(children, sign)
            if any(c.get("each") for c in children):
                node["each"] = _under(children, sign)
            kids.append(node)
        _prices(kids, sign)
        _stars(kids, sign)
        return kids

    opts, owned = tree_columns(tree)                     # (a parameter of another branch is not an assumption left out)
    unused = [c for c in unused_of(table, q) if c not in opts | owned]
    tog = Together(table, q) if several_goals(q) else None
    root = _node(tree)
    assert root is not None
    children = walk(root, [], 0)
    win = _winner(children, sign)
    every = []

    def flat(ns: List[Dict]) -> None:
        for x in ns:
            if "children" in x:
                flat(x["children"])
            else:
                every.append(x)
    flat(children)
    # measured in some scenarios only: the best of each scenario, and none over all of them
    where = apart([x for x in every if "whole" in x])
    if where:
        _no_overall(children)
    else:
        _no_each(children)
    holding = [] if where else [x for x in every if x.get("best") and x["best"].get("goal") is not None]
    overall = max(holding, key=lambda x: _worth({"best": x["best"], "score": x.get("score")}, sign)) if holding else None
    return {"kind": "tree", "where": where, "option": str(root["column"]), "children": children,
            "goal": {"column": goal["column"], "direction": "max" if maximize else "min"}, "unused": unused, "goals": [str(o.get("column")) for o in q.get("objectives") or []] if tog else [],
            "conditions": [c.get("label") or f"{c.get('column')} {c.get('op')} {c.get('value')}"
                           for c in q.get("conditions") or []],
            "best": children[win]["best"] if win is not None and not where else None,
            "bestChild": children[win]["value"] if win is not None and not where else None,
            "bestLeaf": None if overall is None else overall["label"],
            "leaves": len(every), "runs": sum(x["runs"] for x in every)}


def _no_each(kids: List[Dict]) -> None:
    for k in kids:
        k["each"] = None
        _no_each(k.get("children") or [])


def _no_overall(kids: List[Dict]) -> None:
    for k in kids:
        k.update(price=None, pricePct=None, isBest=False, apart=False)
        if "children" in k:
            k["bestChild"] = None
            _no_overall(k["children"])


def _winner(kids: List[Dict], sign: Any) -> Optional[int]:
    best = None
    for n, k in enumerate(kids):
        g = (k.get("best") or {}).get("goal")
        if g is None:
            continue
        if best is None or _worth({"best": k["best"], "score": k.get("score")}, sign) > _worth({"best": kids[best]["best"], "score": kids[best].get("score")}, sign):
            best = n
    return best


def elsewhere(a: Optional[Dict[str, Any]], b: Optional[Dict[str, Any]]) -> bool:
    """Two bests measured at different values of what is not taken into account (*What if…?* says the same: conclusion._preferred): what
    one costs against the other cannot be told - the calm wind may be all of it."""
    return a is not None and b is not None and [x["at"] for x in a.get("left") or []] != [x["at"] for x in b.get("left") or []]


def _prices(kids: List[Dict], sign: Any) -> None:
    """Each child's price against its best sibling (0 for the best; below 0 only with several goals, where the first is not all it is ranked by)."""
    w = _winner(kids, sign)
    first = kids[w] if w is not None else None
    bg = first["best"]["goal"] if first is not None else None
    for k in kids:
        g = (k.get("best") or {}).get("goal")
        k["apart"] = first is not None and k is not first and elsewhere(k.get("best"), first["best"])
        pr = None if g is None or bg is None or k["apart"] or k.get("score") is not None and k is not first else sign(bg) - sign(g)      # (several goals: one of them is no price)
        k["price"] = pr
        k["pricePct"] = None if pr is None or not bg else 100.0 * pr / abs(bg)
        k["isBest"] = w is not None and k is kids[w]


def _closest_child(kids: List[Dict], sign: Any) -> Optional[Dict[str, Any]]:
    """None holds under any child: the closest set of all (the least missed limit)."""
    of = [(k, c) for k in kids if (c := k.get("closest"))]
    if not of:
        return None
    first = nearest(np.array([c["short"] for _, c in of]), [np.nan if c.get("goal") is None else -sign(c["goal"]) for _, c in of])[0]
    k, c = of[first]
    return {**c, "branch": k["label"]}
