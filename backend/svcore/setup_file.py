"""SF-2 (F, Appendix A of docs/dev/reviews/sf/architect_controls.md): the one saved set-up - columns, goal and run in one
file, and taking it into a study part by part. The file is the study template there is (svcore/study_templates.py: a
study without its rounds and its screen); what was saved before opens too: a columns CSV (columns, goal), a saved
command (run), any study.

    columns   the roles, the values to run, scenarios, files, links, design choices, conditions on the inputs, Monte Carlo
    goal      the limits and requirements, what to optimise, how a set is judged
    run       the command and all of `launcher`, how the next round is chosen, what round 1 takes

Never taken (study_templates.strip, the one rule): the rounds, the choices made about rounds (a hand-made envelope, the
branches stopped, the changes to one round's runs, the values typed since), an absolute results folder, and `clean:
always` (deleting without asking: it arrives as `ask`).
"""
from __future__ import annotations

import copy
import csv
import glob
import io
import json
import os
import re
from typing import Any, Dict, List, Optional, Sequence

from svcore import study as studies
from svcore import study_check
from svcore import study_edit as se
from svcore import study_templates, values_reader
from svcore.sweep.options import tree_columns

PARTS = ("columns", "goal", "run")
Study = Dict[str, Any]
_TABLE_COLUMNS = ("roles", "rename", "drop", "fill", "only", "assume")
_TABLE_GOAL = ("constraints", "objective", "aggregate")
_ROUND_ONLY = ("manual", "branches", "edited_runs", "around", "not_typed", "folder")     # of `next`: the study's own, kept
_FULL = study_templates._FULL
CSV_MAX = 2_000_000


class SetupError(ValueError):
    """A set-up that cannot be read: a code for the page, its arguments, the words."""

    def __init__(self, code: str, text: str, **args: Any):
        super().__init__(text)
        self.code, self.args_ = code, args


# ------------------------------------------------------------------ reading one

def load(path: str) -> Dict[str, Any]:
    """A set-up's file, whatever kind it is -> {study, has: [parts], kind: setup | study | columns | command, name, home}.
    home: the folder {{study_dir}} meant in it ("" for a saved set-up: its files come with it, and the rest is full paths)."""
    name = os.path.basename(path)
    try:
        if os.path.getsize(path) > 50 * CSV_MAX:
            raise SetupError("not_a_setup", f"{name} is too big to be a set-up.", name=name)
        with open(path, "rb") as f:
            raw = f.read()
    except OSError as e:
        raise SetupError("unreadable", f"{path} could not be read: {e.strerror or e}.", path=path) from None
    try:
        text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1255", errors="replace")                          # Excel's plain CSV in Hebrew Windows
    if name.lower().endswith((".csv", ".tsv", ".txt")):
        d, goal = read_columns(text)
        return {"study": d, "has": ["columns", "goal"] if goal else ["columns"], "kind": "columns", "name": os.path.splitext(name)[0], "home": ""}
    try:
        d = json.loads(text)
    except ValueError as e:
        raise SetupError("not_a_setup", f"{name} is not a set-up: it is damaged, or another kind of file ({e}).", name=name) from None
    if isinstance(d, dict) and isinstance(d.get("launcher"), dict) and "tables" not in d:         # My commands
        return {"study": {**se.new_study(), "launcher": copy.deepcopy(d["launcher"])}, "has": ["run"], "kind": "command",
                "name": os.path.splitext(name)[0], "home": ""}
    if not isinstance(d, dict) or not isinstance(d.get("tables"), list) or not d["tables"]:
        raise SetupError("not_a_setup", f"{name} is not a set-up: a study, a template, a columns file or a saved command is.", name=name)
    try:
        study_check.refuse(d, name)
        d = studies.to_dict(studies.loads(json.dumps(d)))
    except ValueError as e:
        raise SetupError("not_a_setup", str(e), name=name) from None
    tpl: Dict[str, Any] = d["template"] if isinstance(d.get("template"), dict) else {}
    base = name[:-len(studies.STUDY_SUFFIX)] if name.endswith(studies.STUDY_SUFFIX) else os.path.splitext(name)[0]
    return {"study": d, "has": has(d), "kind": "setup" if tpl else "study", "name": str(tpl.get("name") or d.get("name") or base),
            "home": "" if tpl else os.path.dirname(os.path.abspath(path))}


def has(d: Study) -> List[str]:
    """Which parts a study has to give (a template may say it: `template.has`)."""
    said = (d.get("template") or {}).get("has") if isinstance(d.get("template"), dict) else None
    if isinstance(said, list):
        return [p for p in PARTS if p in said]
    t = d["tables"][0]
    out = ["columns"] if se.columns(d) else []
    if t.get("constraints") or (t.get("objective") or {}).get("expr"):
        out.append("goal")
    if (d.get("launcher") or {}).get("submit"):
        out.append("run")
    return out


def save(folder: str, name: str, study: Study, which: Sequence[str] = PARTS, study_folder: str = "") -> str:
    """The study's set-up as a template of the user's own, only the parts asked for (study_templates.save); returns its path."""
    d = take(se.new_study(str(study.get("name") or "")), study, which)["study"] if set(which) != set(PARTS) else study
    path = study_templates.save(folder, name, d, study_folder or None)
    if set(which) != set(PARTS):
        from svcore.atomic import atomic_write
        with open(path, encoding="utf-8") as f:
            made = json.load(f)
        made["template"]["has"] = [p for p in PARTS if p in which]
        atomic_write(path, json.dumps(made, indent=2, ensure_ascii=False) + "\n")
    return path


def listing(app_dir: str, examples: Sequence[str] = (), lab: str = "") -> List[Dict[str, Any]]:
    """Every set-up there is, in one list: {name, path, has, kind, whose: mine | lab | example}, the user's first."""
    out: List[Dict[str, Any]] = []
    places = [("mine", sorted(glob.glob(os.path.join(app_dir, k, "*" + ext)), key=str.lower))
              for k, ext in (("study_templates", studies.STUDY_SUFFIX), ("column_templates", ".csv"), ("command_templates", ".json"))]
    if lab:
        places.append(("lab", sorted(glob.glob(os.path.join(lab, "*" + studies.STUDY_SUFFIX)), key=str.lower)))
    places.append(("example", list(examples)))
    for whose, paths in places:
        for p in paths:
            if os.path.basename(p).startswith("."):
                continue
            try:
                s = load(p)
            except ValueError:
                # not a set-up: not listed - but a columns file of the user's own with a line wrong is, to be told which
                if p.lower().endswith(".csv"):
                    out.append({"name": os.path.splitext(os.path.basename(p))[0], "path": os.path.abspath(p), "has": [], "kind": "columns", "whose": whose})
                continue
            if s["study"].get("demo") or not s["has"]:
                continue
            out.append({"name": s["name"], "path": os.path.abspath(p), "has": s["has"], "kind": s["kind"], "whose": whose})
    return out


# ------------------------------------------------------------------ a columns file (frontend sweeps/columnsFile.ts)

_HEAD = ("name", "role", "values", "file", "link")
_GOAL = ("at_least", "at_most", "optimize", "weight")
_EXTRA = ("condition", "choices", "monte_carlo", "requirement", "objective", "judge")
_SENSE = {"": "", "-": "", "min": "min", "minimize": "min", "minimise": "min", "max": "max", "maximize": "max", "maximise": "max"}


def read_columns(text: str) -> "tuple[Study, bool]":
    """A columns CSV (name, role, values, file, link; and the goal's four when it has them) -> (a study with these
    columns, whether the file says the goal). SetupError names the line."""
    body = text.lstrip("\ufeff")
    first = body.split("\n", 1)[0]
    sep = max((",", ";", "\t"), key=first.count)
    lines = [[x.strip() for x in r] for r in csv.reader(io.StringIO(body), delimiter=sep, skipinitialspace=True)]
    head = [x.lower() for x in lines[0]] if lines else []

    def bad(code: str, line: int, word: str, why: str) -> SetupError:
        return SetupError(code, f"Line {line} of the columns file: {why}", line=line, word=word)
    if "name" not in head:
        raise bad("header", 1, ", ".join(head)[:80], "it has to begin with a header line: name,role,values,file,link")
    at = {k: head.index(k) for k in _HEAD + _GOAL if k in head}
    d = se.new_study()
    terms: List[Dict[str, Any]] = []
    limits: List[Any] = []
    links: Dict[str, List[str]] = {}
    other: Dict[str, List[Dict[str, str]]] = {k: [] for k in _EXTRA}
    found = 0
    for i, cells in enumerate(lines[1:], 2):
        if not any(cells):
            continue
        r = {k: cells[j] if j < len(cells) else "" for k, j in at.items()}
        r = {k: r.get(k, "") for k in _HEAD + _GOAL}
        role, sense = r["role"].lower(), r["optimize"].lower()
        if sense not in _SENSE:
            raise bad("sense", i, r["optimize"], f"'{r['optimize']}' is not min or max")
        r["optimize"] = _SENSE[sense]
        if role in _EXTRA:
            other[role].append({**r, "line": str(i), "word": r["role"]})
            continue
        if not r["name"]:
            raise bad("empty", i, role, "a column without a name")
        try:
            d = se.add_column(d, r["name"], se.role_of(role or "param"), r["values"], r["file"])
            for op, k in ((">=", "at_least"), ("<=", "at_most")):
                if r[k]:
                    limits.append(f"{r['name']} {op} {values_reader.number_text(se._number(r[k]))}")
            if r["optimize"]:
                terms.append({"column": r["name"], "direction": r["optimize"], "weight": r["weight"] or 1})
        except se.EditError as e:
            raise bad(e.code, i, str(e.args_.get("role") or e.args_.get("value") or r["name"]), str(e)) from None
        if r["link"]:
            links.setdefault(r["link"], []).append(r["name"])
        found += 1
    if not found:
        raise bad("empty", 1, "", "it has no columns")
    t, reading = d["tables"][0], {"line": "0", "word": ""}
    try:
        for g, names in links.items():
            d = se.set_link(d, names, g)
        reading = (other["condition"] or [reading])[0]
        d = se.set_conditions(d, [r["values"] for r in other["condition"]], on="inputs")
        t = d["tables"][0]
        t["constraints"] = limits + [r["values"] for r in other["requirement"] if r["values"]]
        reading = (other["objective"] or [reading])[0]
        d = se.set_goal(d, {"expr": other["objective"][0]["values"], "sense": other["objective"][0]["optimize"] or "min"} if other["objective"] and not terms else terms)
        if other["judge"]:
            reading = other["judge"][0]
            d = se.set_judge(d, other["judge"][0]["values"])
        for k, key in (("choices", "options"), ("monte_carlo", "monte_carlo")):
            if other[k]:
                reading = other[k][0]
                v = json.loads(other[k][0]["values"])
                if not isinstance(v, dict):
                    raise ValueError("not an object")
                d[key] = v
    except ValueError as e:
        raise SetupError("extra", f"Line {reading['line']} of the columns file: {e}", line=int(reading["line"]), word=reading["word"]) from None
    return d, any(k in head for k in _GOAL) or any(other[k] for k in ("requirement", "objective", "judge"))


# ------------------------------------------------------------------ what it has, taking it

def _goal_words(d: Study) -> Dict[str, Any]:
    limits, other = se.limits_of(d)
    ts = se.goal_terms(d)
    o = d["tables"][0].get("objective") or {}
    return {"optimize": [{"column": t["column"], "direction": t["direction"], "weight": t.get("weight", 1)} for t in ts], "formula": "" if ts else o.get("expr", ""),
            "limits": [f"{n} {op} {values_reader.number_text(v)}" for n, l in limits.items() for op, v in l.items()], "requirements": other,
            "judge": d["tables"][0].get("aggregate") or "worst"}


def parts(setup: Study, study: Optional[Study] = None, given: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    """What a set-up holds, to be ticked - and what taking its columns does to the study in hand:
    {has, columns: [{name, role, text, count, file}], goal, run: {command, folder, results, workers, strategy}, not_taken: [codes],
     go: [columns of the study it does not have], come: [new ones], change: [{name, from, to}], rounds}."""
    lch, nx = setup.get("launcher") or {}, setup.get("next") or {}
    res = lch.get("results") or {}
    cols = [{k: c[k] for k in ("name", "role", "text", "count", "file")} for c in se.columns(setup)]
    out: Dict[str, Any] = {
        "has": list(given) if given is not None else has(setup), "columns": cols, "goal": _goal_words(setup),
        "run": {"command": list(lch.get("submit") or []), "folder": (lch.get("workdir") or {}).get("folder") or "", "results": res.get("dir") or res.get("glob") or "",
                "workers": lch.get("local_workers"), "strategy": nx.get("strategy") or "near"},
        "not_taken": _left(setup), "go": [], "come": [], "change": [], "rounds": 0}
    if study is not None:
        mine, theirs = {c["name"]: c for c in se.columns(study)}, {c["name"]: c for c in cols}
        out["go"] = [n for n in mine if n not in theirs]
        out["come"] = [n for n in theirs if n not in mine]
        out["change"] = [{"name": n, "from": mine[n]["text"], "to": c["text"], "role_from": mine[n]["role"], "role_to": c["role"]}
                         for n, c in theirs.items() if n in mine and (mine[n]["text"], mine[n]["role"]) != (c["text"], c["role"])]
        out["rounds"] = len(study.get("history") or [])
    return out


def _left(setup: Study) -> List[str]:
    """What of it is never taken, by code: rounds, clean, results_folder, round_by_hand, branches, edited_runs."""
    res, nx = (setup.get("launcher") or {}).get("results") or {}, setup.get("next") or {}
    out = ["rounds"] if setup.get("history") else []
    if res.get("clean") == "always":
        out.append("clean")
    if _FULL.match(str(res.get("dir") or "")):
        out.append("results_folder")
    return out + [code for keys, code in ((("manual", "around"), "round_by_hand"), (("branches",), "branches"), (("edited_runs", "not_typed"), "edited_runs"))
                  if any(nx.get(k) for k in keys)]


def add_missing(study: Study, setup: Study, which: Sequence[str]) -> Dict[str, Any]:
    """SWP-4 (*Add the missing ones*): the set-up's columns the study does not have, at its end - kind, values, file -
    and, with the goal ticked, what is asked of them. Its links, conditions on the inputs and design choices come too
    where the columns they name are here (_also). Nothing of the study's own changes: {study, added: [names],
    not_come: [{kind: link | condition | choices, text}]}."""
    d = copy.deepcopy(study)
    have = {c["name"] for c in se.columns(d)}
    new = [c for c in se.columns(setup) if c["name"] not in have]
    for c in new:
        role = "param" if c["role"] == "option" else c["role"]        # (a design option's tree is the other study's own)
        if role == "mc_seed":
            if "monte_carlo" not in d and setup.get("monte_carlo"):
                d["monte_carlo"] = copy.deepcopy(setup["monte_carlo"])
            continue
        values = "" if role in ("output", "ignore") else c["text"]
        try:
            d = se.add_column(d, c["name"], role, values, c["file"])
        except se.EditError:                                          # a range, or words: said as they are not typed
            d = se.add_column(d, c["name"], role, "", c["file"])
            for t, o in _tables(d, setup):
                span = ((setup.get("start") or {}).get("ranges") or {}).get(o.get("id"), {}).get(c["name"])
                if span:
                    d.setdefault("start", {}).setdefault("ranges", {}).setdefault(t.get("id"), {})[c["name"]] = span
    names = [c["name"] for c in new if c["name"] in {x["name"] for x in se.columns(d)}]
    if "goal" in which:
        limits = se.limits_of(setup)[0]
        more = [f"{n} {op} {values_reader.number_text(v)}" for n in names for op, v in limits.get(n, {}).items()]
        if more:
            d["tables"][0]["constraints"] = [*(d["tables"][0].get("constraints") or []), *more]
        terms = [t for t in se.goal_terms(setup) if t["column"] in names]
        mine = se.goal_terms(d)
        if terms and (mine or not (d["tables"][0].get("objective") or {}).get("expr")):       # a formula written by hand stays
            d = se.set_goal(d, [*mine, *terms])
    d, not_come = _also(d, setup)
    return {"study": se._template(d), "added": names, "not_come": not_come}


def _also(d: Study, setup: Study) -> "tuple[Study, List[Dict[str, str]]]":
    """What of the set-up stands between columns (FIN-1 A3): a link and the design choices need every column they name
    to be a parameter here, a condition every column; one that would change what the study has of its own stays out."""
    out: List[Dict[str, str]] = []
    have = {c["name"]: c for c in se.columns(d)}
    params = {n for n, c in have.items() if c["role"] in ("param", "option")}
    groups: Dict[str, List[str]] = {}
    for c in se.columns(setup):
        if c["link"]:
            groups.setdefault(c["link"], []).append(c["name"])
    for g, names in groups.items():
        if len({have[n]["link"] for n in names if n in have}) == 1 and all(n in have and have[n]["link"] for n in names):
            continue                                                             # they move together here already
        if all(n in params and not have[n]["link"] for n in names):
            d = se.set_link(d, names, g if all(x["link"] != g for x in have.values()) else None)
        else:
            out.append({"kind": "link", "text": " + ".join(names)})
    mine = list((d.get("search") or {}).get("constraints") or [])
    more = []
    for line in (setup.get("search") or {}).get("constraints") or []:
        if line in mine:
            continue
        if set(se.names_in(line)) <= set(have):
            more.append(line)
        else:
            out.append({"kind": "condition", "text": line})
    if more:
        d = se.set_conditions(d, [*mine, *more], on="inputs")
    tree = setup.get("options")
    if isinstance(tree, dict) and tree != d.get("options"):
        opts, owned = tree_columns(tree)
        if not isinstance(d.get("options"), dict) and opts | owned <= params:
            d["options"] = copy.deepcopy(tree)
            for n in opts:                                                       # its branches follow the values here
                text = have[n]["text"]
                if text:
                    se.option_values(d["options"], n, text)
        else:
            out.append({"kind": "choices", "text": ", ".join(c for c in [x["name"] for x in se.columns(setup)] if c in opts)})
    return d, out


def take(study: Study, setup: Study, which: Sequence[str], home: str = "", name: str = "") -> Dict[str, Any]:
    """The study with these parts of the set-up in place of its own: {study, taken, not_taken}. The rounds, the results
    and everything not named stay. home: the folder that was the set-up's own ({{study_dir}} in it), written out as a full
    path; "" when its files are beside this study too. name: the set-up's, for folders named after an unnamed study."""
    unknown = [p for p in which if p not in PARTS]
    if unknown:
        raise SetupError("bad_part", f"'{unknown[0]}' is not a part of a set-up: {', '.join(PARTS)}.", part=unknown[0])
    d, s = copy.deepcopy(study), study_templates.strip(setup, name)
    if "columns" in which:
        _columns(d, s)
    if "goal" in which:
        for t, o in _tables(d, s):
            _swap(t, o, _TABLE_GOAL)
        mc = s.get("monte_carlo")
        if isinstance(mc, dict) and isinstance(d.get("monte_carlo"), dict):       # the statistic is the goal's
            _swap(d["monte_carlo"], mc, ("statistic", "chance"))
    if "run" in which:
        _run(d, s, home, str(((setup.get("launcher") or {}).get("results") or {}).get("dir") or ""))
    d = se._template(d)
    left = [x for x in _left(setup) if x in ("rounds",) or "run" in which]
    return {"study": d, "taken": [p for p in PARTS if p in which], "not_taken": left}


def _tables(d: Study, s: Study) -> List[Any]:
    return list(zip(d.get("tables") or [], s.get("tables") or []))


def _swap(to: Dict[str, Any], src: Dict[str, Any], keys: Sequence[str]) -> None:
    for k in keys:
        if k in src:
            to[k] = src[k]
        else:
            to.pop(k, None)


def _columns(d: Study, s: Study) -> None:
    old = {t.get("id"): dict(t.get("rename") or {}) for t in d["tables"]}
    ids = {o.get("id"): t.get("id") for t, o in _tables(d, s)}
    for t, o in _tables(d, s):
        _swap(t, o, _TABLE_COLUMNS)
        if se.has_runs(d):
            # the files of the rounds there are keep their names: a column that stays is still found in them
            names = {n for x in se.columns(s) for n in [x["name"]]}
            t["rename"] = {**{k: v for k, v in old[t.get("id")].items() if v in names}, **(t.get("rename") or {})}
            if not t["rename"]:
                t.pop("rename")
    _swap(d, s, ("shared", "options", "column_order", "monte_carlo", "prefer", "assumed", se.UNANSWERED))
    d["search"] = s.get("search") or {"params": {}, "constraints": []}
    st, theirs = d.get("start") or {}, s.get("start") or {}
    for k in ("scenarios", "ranges"):
        if theirs.get(k):
            st[k] = {ids.get(t, t): v for t, v in theirs[k].items()}
        elif k in st:
            st.pop(k)
    names = {c["name"] for c in se.columns(d)}
    if isinstance(st.get("grid"), dict):
        st["grid"] = {k: v for k, v in st["grid"].items() if k in names}
    if st:
        d["start"] = st
    # a column's file is the column's (as in a columns CSV): {{param_pairs}} would send it bare without it
    lch, src = d.setdefault("launcher", {}), (s.get("launcher") or {}).get("sources") or {}
    kept = {**{k: v for k, v in (lch.get("sources") or {}).items() if k in names}, **{k: v for k, v in src.items() if k in names}}
    if kept:
        lch["sources"] = kept
    else:
        lch.pop("sources", None)


def _run(d: Study, s: Study, home: str, said_dir: str) -> None:
    mine, theirs = d.get("launcher") or {}, s.get("launcher") or {}
    if home:
        theirs = json.loads(json.dumps(theirs).replace("{{study_dir}}", json.dumps(home.replace("\\", "/"))[1:-1]))
        f = (theirs.get("workdir") or {}).get("folder")
        if f and not _FULL.match(f) and "{{" not in f:
            theirs["workdir"]["folder"] = home.replace("\\", "/") + "/" + f
        # ... but its results folder is a folder inside this study, never the other one's
        res0 = ((s.get("launcher") or {}).get("results") or {}).get("dir")
        if res0:
            theirs["results"]["dir"] = res0
    was, res = mine.get("results") or {}, dict(theirs.get("results") or {})
    clean = was.get("clean") or res.pop("clean", None)
    res.pop("clean", None)
    if clean:
        res["clean"] = clean
    if _FULL.match(said_dir):
        res.pop("dir")
        if was.get("dir"):
            res["dir"] = was["dir"]
    names = {c["name"] for c in se.columns(d)}
    src = {**{k: v for k, v in (theirs.get("sources") or {}).items() if k in names}, **(mine.get("sources") or {})}
    d["launcher"] = {**{k: v for k, v in theirs.items() if k != "sources"}, "results": res, **({"sources": src} if src else {})}
    d["next"] = {**{k: v for k, v in (d.get("next") or {}).items() if k in _ROUND_ONLY}, **{k: v for k, v in (s.get("next") or {}).items() if k not in _ROUND_ONLY}}
    st, their = d.setdefault("start", {}), s.get("start") or {}
    if "pick" in their:
        st["pick"] = their["pick"]
    if isinstance(their.get("grid"), dict):
        st["grid"] = {**(st["grid"] if isinstance(st.get("grid"), dict) else {}), **{k: v for k, v in their["grid"].items() if k in names}}
    elif "grid" in their:
        st["grid"] = their["grid"]
