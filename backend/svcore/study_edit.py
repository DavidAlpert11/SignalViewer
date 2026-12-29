"""SF-2: a study's columns and goal edited - one function per act, on the study file's own dict. The page, the command
line (`study-set --column / --goal / --condition`, `study-new`) and a set-up taken in parts call these, so a column is
the same thing whoever wrote it. (The blocks behind a column: `shared` and `search.params` of a parameter, `start.scenarios`
/ `start.ranges` of a scenario, the first table's `roles`, `assume`, `constraints` and `objective`, `options`, `launcher.sources`,
`column_order` - as frontend/src/sweeps/setup.ts wrote them.)

Every function takes a study and returns a new one; the one given is never touched. What cannot be done raises EditError
(code, args, text). An input whose kind nobody said ("does wind get chosen, or must it hold in all its values?" - D5) is
kept as a parameter and named in the study's `unanswered` list until it is answered: the app never picks.
"""
from __future__ import annotations

import copy
import json
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from svcore import formula, montecarlo, objective, placeholders, run_pool, values_reader
from svcore import study as studies
from svcore.sweep.options import tree_columns

Study = Dict[str, Any]
# the roles of Columns (frontend sweeps/columnRoles.ts) and the words a person, a file or a script says them by
ROLES = ("param", "option", "output", "hold", "assume", "mc_seed", "ignore")
ROLE_WORDS = {
    "param": "param", "parameter": "param", "input": "param", "choose": "param", "chosen": "param", "option": "option", "output": "output", "result": "output",
    "hold": "hold", "scenario": "hold", "assume": "assume", "assumption": "assume", "mc_seed": "mc_seed", "seed": "mc_seed", "ignore": "ignore", "unused": "ignore",
    # the names the page says (the older ones above are read too)
    "parameter to tune": "param", "design option": "option", "design option (each at its own best)": "option", "scenario (must hold in all)": "hold",
    "not used": "ignore",
}
UNANSWERED = "unanswered"
RESULTS = {"dir": "{{round_dir}}/results", "pattern": "*.csv", "clean": "ask", "format": "csv_row"}
PARAMS_NAME = "params/{{table}}/{{run_id}}.json"
START_COUNT = 4


def _limit(c: Any) -> Optional[Tuple[str, str, float]]:
    """(column, >= | <=, number) of at least / at most on one column, whatever its name; None: another condition."""
    m = formula.limit_of(str(c))
    return m if m and m[1] in (">=", "<=") else None

TEXTS = {
    "no_column": "There is no column '{name}' (there are: {known}).",
    "column_exists": "There is a column '{name}' already.",
    "bad_name": "'{name}' cannot be a column's name: use letters, digits and _ (no {{ }} , ; or quotes).",
    "bad_role": "'{role}' is not a kind of column: parameter, design option, result, scenario, assumption, seed or not used.",
    "no_values_here": "'{name}' is a result: it has no values to run.",
    "values": "{name}: {why}",
    "bad_number": "'{value}' is not a number.",
    "bad_sense": "'{sense}' is not min or max.",
    "bad_expression": "'{expr}' cannot be read: {why}",
    "bad_judge": "'{judge}' is not one of: {known}.",
    "bad_edit": "There is no edit '{do}' (there are: {known}).",
    "bad_args": "The edit '{do}' was not understood: {why}",
    "no_table": "The study has no table to write to.",
}
JUDGES = ("worst", "mean", "median", "p90", "best")


class EditError(ValueError):
    """An edit that cannot be done: a code for the page, its arguments, and the words for the command line."""

    def __init__(self, code: str, **args: Any):
        super().__init__(TEXTS[code].format(**args))
        self.code, self.args_ = code, args

    def as_dict(self) -> Dict[str, Any]:
        return {"code": self.code, "args": self.args_, "text": str(self)}


# ------------------------------------------------------------------ reading a study

def new_study(name: str = "") -> Study:
    """A study of one system, nothing in it yet (setup.ts newSetupStudy)."""
    return {
        "version": 1, "name": name,
        "tables": [{"id": "T1", "name": "", "paths": ["next/round_*/collected_T1.csv"], "roles": {}, "constraints": [],
                    "objective": {"expr": "", "sense": "min"}, "aggregate": "worst"}],
        "shared": [], "combine": {"mode": "auto"}, "search": {"params": {}, "constraints": []}, "next": {"batch": 20},
        "start": {"grid": {}, "scenarios": {"T1": {}}},
        "launcher": {"params_name": PARAMS_NAME, "submit": [], "submit_mode": "run", "results": dict(RESULTS)},
    }


def from_table(df: Any, path: str, name: str = "", roles: Optional[Dict[str, str]] = None) -> Tuple[Study, List[Dict[str, Any]]]:
    """A study of a table of results that is there: its columns by the one role guess (svcore/sweep/columns.guess - page,
    command line and study alike), and per column {name, role, why: {code, args}}. roles: those said by the user."""
    from svcore.sweep.columns import describe
    from svcore.sweeps_common import setup_from_table
    said = {n: ("recording" if r == "recording" else "id" if r == "id" else role_of(r)) for n, r in (roles or {}).items()}
    g = setup_from_table(df, said)
    d = new_study(name)
    d.pop("start")
    d["tables"][0].update(paths=[path], roles=g["roles"], name=name)
    d["shared"] = g["shared"]
    d["search"] = {"params": g["search"]["params"], "constraints": []}
    return _template(d), [{"name": c["name"], "role": said.get(c["name"], c["role"]),
                           "why": {"code": "said", "args": {}} if c["name"] in said else c.get("why")} for c in describe(df)]


def role_of(word: Any) -> str:
    r = ROLE_WORDS.get(str(word or "").strip().lower())
    if r is None:
        raise EditError("bad_role", role=word)
    return r


def _table(d: Study) -> Dict[str, Any]:
    ts = d.get("tables")
    if not isinstance(ts, list) or not ts or not isinstance(ts[0], dict):
        raise EditError("no_table")
    return ts[0]


def _tid(d: Study) -> str:
    return str(_table(d).get("id") or "T1")


def unanswered(d: Study) -> List[str]:
    v = d.get(UNANSWERED)
    return [str(x) for x in v] if isinstance(v, list) else []


def has_runs(d: Study) -> bool:
    """Rounds, or a table of results it was made from (not the plan's own round files)."""
    return bool(d.get("history")) or any("round_" not in str(p) for t in d.get("tables") or [] for p in t.get("paths") or [])


def _param_text(p: Dict[str, Any]) -> str:
    """A parameter's values as typed, else as its list or its range reads."""
    n = values_reader.number_text
    if str(p.get("text") or "").strip():
        return str(p["text"]).strip()
    if p.get("values"):
        return ", ".join(n(v) if isinstance(v, (int, float)) else str(v) for v in p["values"])
    if p.get("min") is None or p.get("max") is None:
        return ""
    if p.get("log"):
        return f"log {n(p['min'])}:{n(p['max'])}"
    return f"{n(p['min'])}:{n(p['step'])}:{n(p['max'])}" if p.get("step") else f"{n(p['min'])}:{n(p['max'])}"


def _said(v: Any) -> str:
    return values_reader.number_text(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v)


def _count(text: str) -> Optional[int]:
    """How many values will run; None: a range with no step (or text the app cannot read: study_advice says it)."""
    if not text or re.match(r"(?i)(log|range)\s", text) or re.fullmatch(r"[^,;:]+:[^,;:]+", text):
        return None
    try:
        return len(run_pool.parse_values(text))
    except run_pool.PoolError:
        return None


def _starts(d: Study, key: str) -> Dict[str, Any]:
    st = d.get("start") or {}
    own = (st.get(key) or {}).get(_tid(d))
    if own is None and key == "scenarios":
        own = ((d.get("demo") or {}).get("scenarios") or {}).get(_tid(d))
    return own or {}


def columns(d: Study) -> List[Dict[str, Any]]:
    """The study's columns in the user's order: {name, role, text, count, file, link, asked, at_least, at_most, optimize,
    weight}. asked: its kind is not known yet (`unanswered`)."""
    t = _table(d)
    params = (d.get("search") or {}).get("params") or {}
    names = [str(x.get("name")) for x in d.get("shared") or [] if isinstance(x, dict)] or list(params)
    opts = tree_columns(d["options"])[0] if isinstance(d.get("options"), dict) else set()
    assumed = set(t.get("assume") or [])
    rows: List[Dict[str, Any]] = []

    def add(name: str, role: str, text: str, count: Optional[int]) -> None:
        if name not in {r["name"] for r in rows}:
            rows.append({"name": name, "role": role, "text": text, "count": count})
    for n in names:
        text = _param_text(params.get(n) or {})
        add(n, "option" if n in opts else "param", text, _count(text))

    def held(n: str) -> str:
        return "assume" if n in assumed else "hold"
    for n, vs in _starts(d, "scenarios").items():
        add(n, held(n), ", ".join(_said(v) for v in vs or []), len(vs or []))
    for n, r in _starts(d, "ranges").items():
        add(n, held(n), f"range {_said(r[0])}:{_said(r[1])}", None)
    for n, r in (t.get("roles") or {}).items():
        if r in ("output", "ignore", "scenario"):
            add(n, held(n) if r == "scenario" else r, "", None)
    mc = montecarlo.from_block(d.get("monte_carlo"))
    if mc is not None:
        add(mc.column, "mc_seed", _said_seeds(d), mc.count)
    src = (d.get("launcher") or {}).get("sources") or {}
    limits, _ = limits_of(d)
    terms = {x["column"]: x for x in goal_terms(d)}
    asked = set(unanswered(d))
    for r in rows:
        n = r["name"]
        r.update(file=src.get(n, ""), link=(params.get(n) or {}).get("link") or "", asked=n in asked,
                 between=bool((params.get(n) or {}).get("between")), at_least=limits.get(n, {}).get(">="),
                 at_most=limits.get(n, {}).get("<="), optimize=(terms.get(n) or {}).get("direction") or "",
                 weight=terms[n].get("weight", 1) if n in terms and len(terms) > 1 else None)
    order = d.get("column_order")
    if isinstance(order, list):
        at = {n: i for i, n in enumerate(order)}
        rows.sort(key=lambda r: at.get(r["name"], len(at)))
    return rows


def _said_seeds(d: Study) -> str:
    s = (d.get("monte_carlo") or {}).get("seeds")
    return s if isinstance(s, str) else ", ".join(str(x) for x in s) if isinstance(s, list) else ""


def column(d: Study, name: str) -> Dict[str, Any]:
    rows = columns(d)
    for r in rows:
        if r["name"] == name:
            return r
    raise EditError("no_column", name=name, known=", ".join(r["name"] for r in rows) or "none yet")


def limits_of(d: Study) -> Tuple[Dict[str, Dict[str, float]], List[str]]:
    """At least / at most by column, and the other conditions as typed."""
    limits: Dict[str, Dict[str, float]] = {}
    other: List[str] = []
    for c in _table(d).get("constraints") or []:
        m = _limit(c)
        if m and m[1] not in limits.get(m[0], {}):
            limits.setdefault(m[0], {})[m[1]] = values_reader.plain(float(m[2]))
        else:
            other.append(str(c))
    return limits, other


def _objective(d: Study) -> studies.Objective:
    return studies.from_dict(studies.Objective, _table(d).get("objective") or {})


def goal_terms(d: Study) -> List[Dict[str, Any]]:
    """What to optimise, output by output; [] for nothing or an expression written by hand."""
    o = _objective(d)
    many = objective.terms(o)
    if many:
        return [dict(t) for t in many]
    name = formula.column_of(o.expr) if o.expr else None
    return [{"column": name, "direction": o.sense, "weight": 1}] if name is not None else []


# ------------------------------------------------------------------ the small writes

def _template(d: Study) -> Study:
    """The parameters file the app writes by itself follows the columns; one the user wrote is left alone."""
    lch = d.get("launcher")
    if not isinstance(lch, dict) or not (lch.get("template_auto") is True or not (lch.get("params_template") or lch.get("params_template_file"))):
        return d
    scen, rng = _starts(d, "scenarios"), _starts(d, "ranges")
    own = {c: o for o, c in (_table(d).get("rename") or {}).items()}          # a renamed column: the program knows its first name
    fields = ['"run_id": "{{run_id}}"', '"table": "{{table}}"']
    for r in columns(d):
        n = r["name"]
        if r["role"] in ("param", "option") or n in rng or n in scen:            # (a word gets its quotes when the file is written: placeholders._render_json)
            p = own.get(n, n)
            fields.append(f'{json.dumps(p, ensure_ascii=False)}: {placeholders.ref(p)}')
    fields += ['"out": "{{results_file}}"', '"out_dir": "{{results_dir}}"']
    lch.update(params_template="{" + ", ".join(fields) + "}\n", template_auto=True)
    return d


def _drop_everywhere(d: Study, name: str) -> None:
    """A column's own places emptied; its limits, its part of the goal and its order are left to the caller."""
    t = _table(d)
    d["shared"] = [x for x in d.get("shared") or [] if x.get("name") != name]
    ((d.get("search") or {}).get("params") or {}).pop(name, None)
    st = d.get("start") or {}
    if isinstance(st.get("grid"), dict):
        st["grid"].pop(name, None)
    for key in ("scenarios", "ranges"):
        ((st.get(key) or {}).get(_tid(d)) or {}).pop(name, None)
    if "ranges" in st and not any(st["ranges"].values()):
        st.pop("ranges")
    (t.get("roles") or {}).pop(name, None)
    for k in ("prefer", "assumed"):
        if isinstance(d.get(k), dict):
            d[k].pop(name, None)
            if not d[k]:
                d.pop(k)
    if t.get("assume"):
        t["assume"] = [x for x in t["assume"] if x != name]
        if not t["assume"]:
            t.pop("assume")
    if isinstance(d.get("options"), dict):
        tree = _tree(d["options"], lambda c: None if c == name else c)
        if tree:
            d["options"] = tree
        else:
            d.pop("options")
    mc = montecarlo.from_block(d.get("monte_carlo"))
    if mc is not None and mc.column == name:
        d["monte_carlo"] = {**d["monte_carlo"], "enabled": False}


def _tree(node: Dict[str, Any], name: Callable[[str], Optional[str]]) -> Optional[Dict[str, Any]]:
    """The design choices with every column named by `name` (None: out, with what is under it)."""
    col = name(node["column"])
    if col is None:
        return None
    vals = {}
    for v, sub in (node.get("values") or {}).items():
        new = {**sub, "params": [x for x in (name(p) for p in sub.get("params") or []) if x]}
        new.pop("options", None)
        inner = _tree(sub["options"], name) if isinstance(sub.get("options"), dict) else None
        if inner:
            new["options"] = inner
        vals[v] = new
    return {**node, "column": col, "values": vals}


def _answered(d: Study, name: str, on: bool = True) -> None:
    left = [x for x in unanswered(d) if x != name] + ([] if on else [name])
    if left:
        d[UNANSWERED] = left
    else:
        d.pop(UNANSWERED, None)


def _name_ok(name: Any) -> str:
    n = str(name or "").strip()
    if not n or re.search(r"[{},;\"'\n\t]", n) or re.fullmatch(r"[-+.\d][-+.\d:eE]*", n):
        raise EditError("bad_name", name=n)
    return n


def _read_values(name: str, text: str, words: bool, choice: bool = False) -> str:
    """The values as the app keeps them. A question (which step?) is refused here with the question's own words: a
    script answers it by typing the step, the page asked it already. choice: words alone (`soft, hard`) are values here -
    a parameter is searched over them as over numbers (next_sets.words_of)."""
    r = values_reader.read(text, words=words)
    if r["text"] is None and choice and r.get("choice"):
        return r["choice"]
    if r["text"] is None:
        said = r["error"] or r["ask"]
        more = "" if r["error"] else " " + " | ".join(c["text"] for c in said["choices"])
        raise EditError("values", name=name, why=said["text"] + more, reading=r)
    return r["text"]


def _write_values(d: Study, name: str, role: str, text: str) -> None:
    if role in ("param", "option"):
        ps = d.setdefault("search", {}).setdefault("params", {})
        old = ps.get(name) or {}
        p = {k: v for k, v in old.items() if k not in ("min", "max", "step", "values", "text", "log", "typed")}
        if text:
            p["text"] = text
            ax = run_pool.axis_of(name, studies.SearchParam(extra={"text": text}))        # read as the pool reads it
            m = re.fullmatch(r"([^:,;]+):([^:,;]+):([^:,;]+)", text)
            if ax.values is None:
                p.update(min=values_reader.plain(ax.lo), max=values_reader.plain(ax.hi), log=ax.log)
            elif m:                                                          # a range: near the best may refine it (D2)
                a, st, b = (float(x) for x in m.groups())
                p.update(min=values_reader.plain(min(a, b)), max=values_reader.plain(max(a, b)), step=values_reader.plain(abs(st)))
            elif not any(isinstance(v, str) for v in ax.values):
                p["values"] = [values_reader.plain(v) for v in ax.values]
        ps[name] = p
        if name not in [x.get("name") for x in d.get("shared") or []]:
            d.setdefault("shared", []).append({"name": name})
        g = d.setdefault("start", {}).setdefault("grid", {})
        if isinstance(g, dict):
            g.setdefault(name, START_COUNT)
        if role == "option":
            if not isinstance(d.get("options"), dict):
                d["options"] = {"column": name, "values": {}}
            option_values(d["options"], name, text)
        return
    t = _table(d)
    t.setdefault("roles", {})[name] = "scenario"
    st = d.setdefault("start", {})
    scen = st.setdefault("scenarios", {}).setdefault(_tid(d), {})
    m = re.fullmatch(r"(?i)range\s+([^:]+):([^:]+)", text)
    if m:
        scen.pop(name, None)
        lo, hi = sorted((float(m[1]), float(m[2])))
        st.setdefault("ranges", {}).setdefault(_tid(d), {})[name] = [values_reader.plain(lo), values_reader.plain(hi)]
    else:
        ((st.get("ranges") or {}).get(_tid(d)) or {}).pop(name, None)
        if "ranges" in st and not any(st["ranges"].values()):
            st.pop("ranges")
        scen[name] = [values_reader.plain(v) for v in run_pool.parse_values(text)] if text else []


def option_values(tree: Dict[str, Any], name: str, text: str) -> None:
    """The tree's branches for an option column follow the values typed."""
    _option_values(tree, name, [_said(values_reader.plain(v)) for v in (run_pool.parse_values(text) if text else [])])


def _option_values(node: Dict[str, Any], name: str, vals: List[str]) -> bool:
    """An option column's branches follow its values; one not in the tree goes under the root's first value."""
    def walk(n: Dict[str, Any]) -> bool:
        if n["column"] == name:
            n["values"] = {v: (n.get("values") or {}).get(v) or {"params": []} for v in vals}
            return True
        return any(walk(sub["options"]) for sub in (n.get("values") or {}).values() if isinstance(sub.get("options"), dict))
    if walk(node):
        return True
    first = next(iter((node.get("values") or {}).values()), None)
    if first is not None and "options" not in first:
        first["options"] = {"column": name, "values": {v: {"params": []} for v in vals}}
    return False


# ------------------------------------------------------------------ the acts

def add_column(d: Study, name: str, role: Optional[str] = None, values: str = "", file: str = "") -> Study:
    """A new column at the end. No role said: an input whose kind is asked for (D5: chosen, or must hold in all?) the
    moment it has two values; its values may be words until then."""
    d = copy.deepcopy(d)
    name = _name_ok(name)
    rows = columns(d)
    if any(r["name"] == name for r in rows):
        raise EditError("column_exists", name=name)
    order = [r["name"] for r in rows]
    r = role_of(role) if role else "param"
    text = str(values or "").strip()
    if r in ("output", "ignore"):
        if text:
            raise EditError("no_values_here", name=name)
        _table(d).setdefault("roles", {})[name] = r
    elif r == "mc_seed":
        _seed(d, name, text)
    else:
        if text:
            text = _read_values(name, text, words=r != "param" or role is None, choice=r == "param")
        _write_values(d, name, r, text)
        if r == "assume":
            _table(d).setdefault("assume", []).append(name)
        if role is None:
            _answered(d, name, on=False)
    d["column_order"] = [*order, name]
    return _template(set_file(d, name, file) if file else d)


def _seed(d: Study, name: str, text: str) -> None:
    mc = {**(d.get("monte_carlo") or {})}
    mc.pop("enabled", None)
    if name != montecarlo.DEFAULT_COLUMN:
        mc["column"] = name
    else:
        mc.pop("column", None)
    if text:
        seeds = montecarlo.read_seeds(_read_values(name, text, words=False))
        mc.update(seeds=text, count=len(seeds))
    mc.setdefault("count", montecarlo.DEFAULT_COUNT)
    mc.setdefault("mode", "per_run")
    d["monte_carlo"] = mc


def remove_column(d: Study, name: str) -> Study:
    """A column out, with its own limits, its part of the goal and its file."""
    column(d, name)
    d = set_limits(d, name, at_least=None, at_most=None)
    if any(t["column"] == name for t in goal_terms(d)):
        d = set_goal(d, [t for t in goal_terms(d) if t["column"] != name])
    order = [r["name"] for r in columns(d) if r["name"] != name]
    d = set_file(d, name, "")
    _drop_everywhere(d, name)
    _aside(d, name, {})
    _answered(d, name)
    d["column_order"] = order
    return _template(d)


_EXTENT = ("min", "max", "step", "values", "text", "log")
_INPUT = ("param", "option", "hold", "assume")


def _same_values(a: Optional[str], b: str) -> bool:
    """However written: `0:5` and `0, 1, 2, 3, 4, 5`."""
    def v(x: str) -> Any:
        try:
            return run_pool.parse_values(re.sub(r"(?i)^(log|range)\s+", "", x))
        except run_pool.PoolError:
            return x
    return a is not None and v(a) == v(b)


def _seeds(text: str) -> bool:
    try:
        return bool(text and montecarlo.read_seeds(text))
    except (ValueError, TypeError):
        return False


def _carried(d: Study, c: Dict[str, Any]) -> Dict[str, Any]:
    """W5: what a column carries besides its kind - its values as typed, its file, link, tolerance, the value assumed or
    preferred, its place among the design choices. What the new kind has no place for waits in the study's `set_aside`, so
    any change of kind and back leaves the column as it was (setup.ts does the same)."""
    n, r = c["name"], c["role"]
    own: Dict[str, Any] = copy.deepcopy((d.get("set_aside") or {}).get(n) or {})
    if r not in _INPUT:
        return own

    def put(k: str, v: Any) -> None:
        if v is None or v == "" or v == {}:
            own.pop(k, None)
        else:
            own[k] = v
    if not _same_values(own.get("values"), c["text"]):
        put("values", c["text"])
    put("file", c["file"])
    if r == "assume":
        put("assumed", (d.get("assumed") or {}).get(n))
    if r in ("param", "option"):
        put("prefer", (d.get("prefer") or {}).get(n))
        put("param", {k: v for k, v in (((d.get("search") or {}).get("params") or {}).get(n) or {}).items() if k not in _EXTENT})
        put("tolerance", next((x.get("tolerance") for x in d.get("shared") or [] if x.get("name") == n), None))
        grid = (d.get("start") or {}).get("grid")
        put("grid", grid.get(n) if isinstance(grid, dict) and grid.get(n) != START_COUNT else None)
        tree = d.get("options")
        named = set().union(*tree_columns(tree)) if isinstance(tree, dict) else set()
        put("options", copy.deepcopy(tree) if n in named and len(named) > 1 else None)          # alone in the tree: its values make it again
    return own


def _give_back(d: Study, n: str, r: str, own: Dict[str, Any]) -> None:
    if r in _INPUT:
        if own.get("file"):
            d.setdefault("launcher", {}).setdefault("sources", {})[n] = own.pop("file")
        if column(d, n)["text"] == own.get("values"):
            own.pop("values", None)
    else:                                                # (a file named for a column nobody sends would be looked for)
        src = (d.get("launcher") or {}).get("sources")
        if isinstance(src, dict) and src.pop(n, None) is not None and not src:
            d["launcher"].pop("sources")
    if r == "assume" and "assumed" in own:
        d.setdefault("assumed", {})[n] = own.pop("assumed")
    if r in ("param", "option"):
        if "prefer" in own:
            d.setdefault("prefer", {})[n] = own.pop("prefer")
        ps = d["search"]["params"]
        ps[n] = {**own.pop("param", {}), **ps[n]}
        if "tolerance" in own:
            next(x for x in d["shared"] if x.get("name") == n)["tolerance"] = own.pop("tolerance")
        if "grid" in own:
            d["start"]["grid"][n] = own.pop("grid")
    _aside(d, n, own)


def _aside(d: Study, n: str, own: Dict[str, Any]) -> None:
    rest = {k: v for k, v in {**(d.get("set_aside") or {}), n: own}.items() if v}
    if rest:
        d["set_aside"] = rest
    else:
        d.pop("set_aside", None)


def set_role(d: Study, name: str, role: str) -> Study:
    """What a column is; its values go with it between an input's kinds, its place stays. Saying it answers D5."""
    was, r = column(d, name), role_of(role)
    d = copy.deepcopy(d)
    _answered(d, name)
    if was["role"] == r:
        return d
    order, own = [x["name"] for x in columns(d)], _carried(d, was)
    text = own.get("values", "") or (was["text"] if was["role"] == "mc_seed" else "")
    if r == "param" and text:
        text = _read_values(name, re.sub(r"(?i)^range\s+", "", text), words=False, choice=True)
    _drop_everywhere(d, name)
    if r in ("output", "ignore"):
        _table(d).setdefault("roles", {})[name] = r
    elif r == "mc_seed":
        _seed(d, name, text if _seeds(text) else "")
    else:
        if r in ("hold", "assume"):
            text = re.sub(r"(?i)^log\s", "range ", text)
        else:
            text = re.sub(r"(?i)^range\s+", "", text)
            tree = own.get("options")                 # its place among the design choices, when they are as it left them
            if tree and (name in tree_columns(tree)[0]) == (r == "option") and _tree(tree, lambda c: None if c == name else c) == d.get("options"):
                d["options"] = own.pop("options")
        _write_values(d, name, r, text)
        if r == "assume":
            _table(d).setdefault("assume", []).append(name)
    _give_back(d, name, r, own)
    d["column_order"] = order
    return _template(d)


def set_values(d: Study, name: str, values: str, words: bool = False) -> Study:
    """An input's values to run, in people's words (values_reader); "" takes them away. words: a word alone is one of its values too."""
    c = column(d, name)
    d = copy.deepcopy(d)
    if c["role"] in ("output", "ignore"):
        raise EditError("no_values_here", name=name)
    if c["role"] == "mc_seed":
        _seed(d, name, str(values or "").strip())
        return d
    text = _read_values(name, values, words=words or c["role"] != "param" or c["asked"], choice=c["role"] == "param") if str(values or "").strip() else ""
    _write_values(d, name, c["role"], text)
    return _template(d)


def set_file(d: Study, name: str, file: str) -> Study:
    """SM-E8: the file a column's value is a field of ({{param_pairs}} sends <file>:<name>); "" takes it away."""
    column(d, name)
    d = copy.deepcopy(d)
    lch = d.setdefault("launcher", {})
    src = {k: v for k, v in (lch.get("sources") or {}).items() if k != name}
    if str(file or "").strip():
        src[name] = str(file).strip()
    if src:
        lch["sources"] = src
    else:
        lch.pop("sources", None)
    return d


def set_link(d: Study, names: Sequence[str], group: Optional[str] = None, on: bool = True) -> Study:
    """Parameters that move together (value k of each); on=False: each on its own again."""
    for n in names:
        if column(d, n)["role"] not in ("param", "option"):
            raise EditError("bad_args", do="link", why=f"{n} is not a parameter")
    d = copy.deepcopy(d)
    for n in names:
        p = d["search"]["params"].setdefault(n, {})
        if on:
            p["link"] = group or "+".join(names)
        else:
            p.pop("link", None)
    return d


def set_between(d: Study, names: Sequence[str], on: bool = True) -> Study:
    """A list of numbers: search between them too (on), or only the listed values."""
    for n in names:
        if column(d, n)["role"] not in ("param", "option"):
            raise EditError("bad_args", do="between", why=f"{n} is not a parameter")
    d = copy.deepcopy(d)
    for n in names:
        p = d["search"]["params"].setdefault(n, {})
        if on:
            p["between"] = True
        else:
            p.pop("between", None)
    return d


def set_order(d: Study, names: Sequence[str]) -> Study:
    d = copy.deepcopy(d)
    have = [r["name"] for r in columns(d)]
    d["column_order"] = [n for n in names if n in have] + [n for n in have if n not in names]
    return d


def _number(v: Any) -> Optional[float]:
    if v is None or v == "":
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise EditError("bad_number", value=v) from None
    if x != x or x in (float("inf"), float("-inf")):
        raise EditError("bad_number", value=v)
    return x


_KEEP = object()


def set_limits(d: Study, name: str, at_least: Any = _KEEP, at_most: Any = _KEEP) -> Study:
    """At least / at most; None takes one away, one not given stays. The other conditions keep their place."""
    column(d, name)
    d = copy.deepcopy(d)
    t = _table(d)
    for op, v in ((">=", at_least), ("<=", at_most)):
        if v is _KEEP:
            continue
        x = _number(v)
        kept = []
        for c in t.get("constraints") or []:
            m = _limit(c)
            if not (m and m[0] == name and m[1] == op):
                kept.append(c)
        t["constraints"] = kept if x is None else [*kept, f"{formula.ref(name)} {op} {values_reader.number_text(x)}"]
    return d


def names_in(expr: str) -> List[str]:
    """The columns an expression uses; EditError when it cannot be read."""
    try:
        return list(dict.fromkeys(formula.row_names(expr)))
    except formula.FormulaError as e:
        raise EditError("bad_expression", expr=expr, why=str(e)) from None


def set_conditions(d: Study, lines: Sequence[str], on: str = "results") -> Study:
    """The conditions that are not one column's limit, one per line, in place of those there were. on: results (a
    requirement of the goal) | inputs (which sets may run)."""
    d = copy.deepcopy(d)
    clean = [str(x).strip() for x in lines if str(x).strip()]
    for x in clean:
        names_in(x)
    if on == "inputs":
        d.setdefault("search", {"params": {}})["constraints"] = clean
        return d
    t = _table(d)
    t["constraints"] = [c for c in t.get("constraints") or [] if _limit(c)] + clean
    return d


def set_goal(d: Study, terms: Any = None, front: Optional[bool] = None) -> Study:
    """What to optimise: [{column, direction: min | max, weight?}], or {expr, sense} for a formula; [] or None: nothing.
    An output kept in the goal keeps the scale it was measured on. front: the whole front of several outputs is looked for, not the one
    best by the weights (None: as it was; without `terms`: only this changes)."""""
    d = copy.deepcopy(d)
    t = _table(d)
    whole = objective.whole_front(_objective(d)) if front is None else bool(front)
    if front and len(d.get("tables") or []) > 1:
        raise EditError("bad_args", do="goal", why="a front is of a study with one table - with several, their goals are combined as the study says (combine)")
    if terms is None and front is not None:
        terms = goal_terms(d)
        if whole and len(terms) < 2:
            raise EditError("bad_args", do="goal", why="a front needs two results or more to optimise")
    if isinstance(terms, dict):
        expr, sense = str(terms.get("expr") or "").strip(), terms.get("sense") or "min"
        if sense not in ("min", "max"):
            raise EditError("bad_sense", sense=sense)
        if expr:
            names_in(expr)
        t["objective"] = {"expr": expr, "sense": sense}
        return d
    was = {x["column"]: x for x in goal_terms(d)}
    out: List[Dict[str, Any]] = []
    for x in terms or []:
        n, sense = str(x.get("column") or ""), x.get("direction") or x.get("sense") or "min"
        column(d, n)
        if sense not in ("min", "max"):
            raise EditError("bad_sense", sense=sense)
        w = _number(x.get("weight"))
        keep = {k: v for k, v in was.get(n, {}).items() if k in ("lo", "hi", "expr")}
        out.append({"column": n, "direction": sense, "weight": 1 if w is None else values_reader.plain(max(0.0, w)), **keep})
    if len(out) < 2:
        t["objective"] = {"expr": re.sub(r"^\((.*)\)$", r"\1", out[0].get("expr") or "") or formula.ref(out[0]["column"]), "sense": out[0]["direction"]} if out \
            else {"expr": "", "sense": "min"}
    else:
        made = objective.expression(out)
        t["objective"] = {"expr": made, "sense": "min", "terms": out, "made": made, **({"front": True} if whole else {})}
    return d


def set_judge(d: Study, judge: str) -> Study:
    if judge not in JUDGES:
        raise EditError("bad_judge", judge=judge, known=", ".join(JUDGES))
    d = copy.deepcopy(d)
    _table(d)["aggregate"] = judge
    return d


def rename_words(expr: str, old: str, new: str) -> str:
    return formula.rename_names(expr, {old: new})


def rename_column(d: Study, old: str, new: str) -> Study:
    """A column under another name everywhere the study says it. A study that has runs keeps the files' and the
    program's name: each table's `rename` says which of its columns the new name is (MS-1)."""
    column(d, old)
    new = _name_ok(new)
    if new == old:
        return copy.deepcopy(d)
    if any(r["name"] == new for r in columns(d)):
        raise EditError("column_exists", name=new)
    d = copy.deepcopy(d)
    d["column_order"] = [new if r["name"] == old else r["name"] for r in columns(d)]
    kept = has_runs(d)
    hole = re.compile(r"\{\{\s*" + re.escape(old) + r"\s*\}\}")

    def key(o: Any) -> Any:
        return {(new if k == old else k): v for k, v in o.items()} if isinstance(o, dict) else o

    def say(x: Any) -> Any:
        return rename_words(x, old, new) if isinstance(x, str) else x

    def say_name(x: Any) -> Any:
        return new if x == old else x

    def tell(x: Any) -> Any:
        return hole.sub(lambda _: "{{" + new + "}}", x) if isinstance(x, str) and not kept else x
    for p in d.get("shared") or []:
        if p.get("name") == old:
            p["name"] = new
    se = d.get("search") or {}
    if "params" in se:
        se["params"] = key(se["params"])
    if se.get("constraints"):
        se["constraints"] = [say(c) for c in se["constraints"]]
    st = d.get("start") or {}
    if "grid" in st:
        st["grid"] = key(st["grid"])
    for k in ("scenarios", "ranges"):
        if isinstance(st.get(k), dict):
            st[k] = {t: key(v) for t, v in st[k].items()}
    for k in ("prefer", "assumed", "set_aside"):
        if isinstance(d.get(k), dict):
            d[k] = key(d[k])
    for own in (d.get("set_aside") or {}).values():
        if isinstance(own.get("options"), dict):
            own["options"] = _tree(own["options"], say_name)
    def deep(x: Any) -> Any:
        """Combinations, however they are held: the names are the keys, and what `around` leaves as it is a list of them."""
        return {(new if k == old else k): deep(v) for k, v in x.items()} if isinstance(x, dict) else [new if y == old else deep(y) for y in x] if isinstance(x, list) else x
    # what is kept by its values keeps them under the new name: the choice and its reason, the recordings, the next round as it was changed (L3)
    chosen = d.get("chosen") if isinstance(d.get("chosen"), dict) else {}
    for at in [chosen, (chosen or {}).get("best"), *(d.get("recordings") or [])]:
        if not isinstance(at, dict):
            continue
        for k in ("set", "measured_at", "values", "scenario", "before", "result"):
            if isinstance(at.get(k), (dict, list)):
                at[k] = deep(at[k])
    nx = d.get("next") or {}
    for k in ("around", "edited_runs"):
        if isinstance(nx.get(k), dict):
            nx[k] = deep(nx[k])
    for k, what in (("scenarios", "chosen"), ("manual", "envelope"), ("not_typed", "values")):
        if isinstance(nx.get(k), dict) and isinstance(nx[k].get(what), dict):
            nx[k] = {**nx[k], what: deep(nx[k][what])}
    for t in d.get("tables") or []:
        for k in ("roles", "drop") + (("fill", "only") if kept else ()):
            if k in t:
                t[k] = key(t[k])
        if t.get("constraints"):
            t["constraints"] = [say(c) for c in t["constraints"]]
        if t.get("assume"):
            t["assume"] = [new if a == old else a for a in t["assume"]]
        if t.get("params_template"):
            t["params_template"] = tell(t["params_template"])
        o = studies.from_dict(studies.Objective, t.get("objective") or {})
        many = objective.terms(o)
        if many:
            ts = [{**x, "column": new if x["column"] == old else x["column"], **({"expr": say(x["expr"])} if x.get("expr") else {})} for x in many]
            made = objective.expression(ts)
            t["objective"] = {**t["objective"], "expr": made, "terms": ts, "made": made}
        elif o.expr:
            t["objective"] = {**t["objective"], "expr": say(o.expr)}
        names = dict(t.get("rename") or {})
        own = next((k for k, v in names.items() if v == old), None)
        if own is not None:
            names.pop(own)
            if own != new:
                names[own] = new
        elif kept:
            names[old] = new
        if names:
            t["rename"] = names
        else:
            t.pop("rename", None)
    for x in d.get("ready_tables") or []:            # rule N: an added table keeps its own names, matched to the new one
        if isinstance(x, dict):
            x["rename"] = {f: say_name(c) for f, c in (x.get("rename") or {}).items()}
            for k in ("convert", "values"):
                if k in x:
                    x[k] = key(x[k])
            said = x.get("answers")
            if isinstance(said, dict):
                x["answers"] = {k: {f: say_name(c) for f, c in v.items()} if k == "match" else key(v) for k, v in said.items()}
    if isinstance(d.get("options"), dict):
        d["options"] = _tree(d["options"], lambda c: new if c == old else c)
    lch = d.get("launcher") or {}
    if "sources" in lch:
        lch["sources"] = key(lch["sources"])
    if lch.get("submit"):
        lch["submit"] = [tell(a) for a in lch["submit"]]
    if lch.get("params_template"):
        lch["params_template"] = tell(lch["params_template"])
    mc = montecarlo.from_block(d.get("monte_carlo"))
    if mc is not None and mc.column == old:
        d["monte_carlo"]["column"] = new
    if old in unanswered(d):
        d[UNANSWERED] = [new if x == old else x for x in unanswered(d)]
    return _template(d)


# ------------------------------------------------------------------ several at once

ACTS: Dict[str, Tuple[Callable[..., Study], Tuple[str, ...]]] = {
    "add": (add_column, ("name", "role", "values", "file")),
    "remove": (remove_column, ("name",)),
    "rename": (lambda d, name, to: rename_column(d, name, to), ("name", "to")),
    "role": (set_role, ("name", "role")),
    "values": (set_values, ("name", "values")),
    "file": (set_file, ("name", "file")),
    "link": (set_link, ("names", "group", "on")),
    "between": (set_between, ("names", "on")),
    "order": (set_order, ("names",)),
    "limits": (set_limits, ("name", "at_least", "at_most")),
    "goal": (set_goal, ("terms", "front")),
    "judge": (set_judge, ("judge",)),
    "conditions": (set_conditions, ("lines", "on")),
}


def apply(d: Study, edits: Sequence[Dict[str, Any]]) -> Study:
    """Edits one after another - [{do: add, name, role?, values?, file?}, {do: limits, name, at_most}, ...] (ACTS) -
    all of them or none: the first that cannot be done raises EditError with its place (`index`)."""
    out = copy.deepcopy(d)
    for i, e in enumerate(edits):
        do = e.get("do") if isinstance(e, dict) else None
        try:
            if do not in ACTS:
                raise EditError("bad_edit", do=do, known=", ".join(ACTS))
            f, takes = ACTS[str(do)]
            extra = set(e) - set(takes) - {"do"}
            if extra:
                raise EditError("bad_args", do=do, why=f"{', '.join(sorted(extra))} is not one of: {', '.join(takes)}")
            try:
                out = f(out, **{k: v for k, v in e.items() if k != "do"})
            except (TypeError, AttributeError) as x:
                raise EditError("bad_args", do=do, why=str(x)) from None
        except EditError as x:
            x.args_ = {**x.args_, "index": i}
            raise
    _still_a_study(d, out)
    return out


_OURS = ("launcher.template_auto", UNANSWERED)            # written by the app, not in the schema (yet)


def _still_a_study(before: Study, after: Study) -> None:
    """The whole changed study against the schema, as study-set does (E3): an edit never writes a file that breaks."""
    from svcore import study_check
    bad = [p for p in study_check.problems_of_change(before, after) if not p[0].startswith(_OURS)]
    if bad:
        raise EditError("bad_args", do="edit", why="; ".join(f"{at} {what}" for at, what in bad[:3]))
