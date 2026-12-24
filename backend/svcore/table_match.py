"""Rule N (docs/dev/RUN_SWEEPS_FLOW.md): a table from outside, brought into a study that has rounds - its columns matched to
the study's, what must be asked asked, and what both ran compared, before anything is counted. The file is only read.

    check(study, path, file, answers) -> {columns, only_in_file, questions, join, compare, line, marked, ...}
    apply(...)                        -> the study with the table in `ready_tables` (join | compare), its answers kept
    rows(entry, folder)               -> the table's rows as the study means them (names, units, values)
    changed(entry, folder)            -> the file is another one now, or gone
    joined(study, path)               -> all the joined tables' rows as one, the double ones counted once or as chosen (rule O)

`answers`: {"match": {file column: study column, or "" - none of them}, "unit": {study column: "same" | "convert" | "other" |
a number to multiply by}, "values": {study column: value, or null - not known}}. What the user has not answered is a question
({code, args, choices, text}), never a guess. Merging tables of their own is svcore/sweep/io.py (combine, merge, build)."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from svcore import study as studies
from svcore import units

KEY = "ready_tables"
JOIN, COMPARE = "join", "compare"
DOUBLES = "table_doubles"        # rule O, the study's choice for its joined tables: {keep: "both" | [ids, the first wins], equal_once}
OWN = ("run_id", "round", "run_index", "state", "matched", "program_run_id", "program_run_index", "program_state", "_source")
MANY = 10.0                     # one column's largest value is more than this many times the other's: other units?
NEAR = 1.6                      # ... and a known conversion within this factor of it is offered
SAME = 1e-3                     # two results of the same run are the same within this (of the value, or of the column's span)
OFFERED = (1000.0, 100.0, 180.0 / math.pi, 60.0, 3600.0, 1e6)

TEXTS = {
    "unit": "{file_column} in the file and {column} in the study: the same unit?",
    "range": "{column} goes up to {file_max} in the file and up to {study_max} in the study: other units?",
    "missing_input": "The file has no column {column}: what was it in these runs?",
    "questions": "Answer the questions first.",
    "unknown_input": "{column} is not known for these runs, so they cannot be counted with the rounds.",
    "missing_result": "The file has no {column}, which the goal or a limit reads.",
    "not_numbers": "{column} is text in the file ({value}) and a number in the study.",
    "no_rounds": "The study has no results yet to count it with.",
    "no_goal": "No best: the goal's column {column} is missing.",
    "limit_not_checked": "Limit on {column} not checked.",
    "rows_join": "{rows} rows join: {new} new combinations, {common} were run in the rounds too.",
    "rows_compare": "{rows} rows to compare.",
    "differs": "{column} differs in {count} of {of}, by up to {pct} %: another version, or other fixed settings?",
    "same": "The {of} combinations run in both gave the same results.",
    "cannot_check": "None in common: cannot check that it is the same program.",
    "unplaced": "{columns} is not known for these runs, so their combinations cannot be compared.",
    "samples": "The runs are random samples: the two cannot be compared run by run.",
    "file_gone": "{name}: the file is not there any more ({path}).",
    "file_changed": "{name}: the file changed since it was added ({path}).",
    "own_table": "{file} is one of this study's own files.",
    "bad_answer": "{answer} is no answer here: {why}",
    "no_table": "The study has no added table '{id}'.",
    "bad_keep": "Keep which rows? both, or the joined tables ({known}) - not {keep}.",
    "bad_as": "Say join (count it with the rounds) or compare.",
    "file": "{file} could not be read: {why}",
}


class MatchError(ValueError):
    """What cannot be done: a code for the page, its arguments, the words for the command line."""

    def __init__(self, code: str, checked: Optional[Dict[str, Any]] = None, **args: Any) -> None:
        super().__init__(TEXTS[code].format(**args))
        self.code, self.args_, self.checked = code, args, checked

    def as_dict(self) -> Dict[str, Any]:
        return {"code": self.code, "args": self.args_, "text": str(self)}


def _say(code: str, **args: Any) -> Dict[str, Any]:
    return {"code": code, "args": args, "text": TEXTS[code].format(**args)}


# ------------------------------------------------------------------ the file

def full_path(path: str, folder: str) -> str:
    return os.path.abspath(path if os.path.isabs(path) else os.path.join(folder, path))


def _hash(path: str) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def identity(path: str) -> Dict[str, Any]:
    """What the file was when it was added."""
    st = os.stat(path)
    return {"size": int(st.st_size), "mtime": float(st.st_mtime), "sha1": _hash(path)}


def changed(entry: Dict[str, Any], folder: str) -> Optional[Dict[str, Any]]:
    """file_gone | file_changed ({code, args, text}), None: the file that was added. Only copied or touched: the same."""
    path = full_path(str(entry.get("path") or ""), folder)
    args = {"id": entry.get("id"), "name": entry.get("name") or entry.get("id"), "path": path}
    was = entry.get("file")
    try:
        st = os.stat(path)
        if not isinstance(was, dict) or not was.get("sha1"):
            return None                                       # added before this was kept: nothing to tell by
        if st.st_size == was.get("size") and (abs(st.st_mtime - float(was.get("mtime") or 0)) < 1e-6 or _hash(path) == was["sha1"]):
            return None
    except OSError:
        return _say("file_gone", **args)
    return _say("file_changed", **args)


def _read(path: str) -> pd.DataFrame:
    """The file's rows; of a table a study kept, only the runs that gave a result."""
    from svcore import counted
    from svcore.sweep.io import SweepError, read_any
    try:
        df = read_any(path)
    except (OSError, ValueError, SweepError) as e:
        raise MatchError("file", file=os.path.basename(path), why=str(e)) from None
    return df.loc[counted.states(df) == "done"].reset_index(drop=True) if counted.is_kept(df) else df


def rows(entry: Dict[str, Any], folder: str) -> pd.DataFrame:
    """An added table as the study means it: its columns by the study's names, in the study's units, the values the user
    gave for the ones it lacks - without the columns a study's own table has (run_id, round, state ...)."""
    return _as_meant(_read(full_path(str(entry["path"]), folder)), entry)


def _as_meant(df: pd.DataFrame, entry: Dict[str, Any]) -> pd.DataFrame:
    names = {str(a): str(b) for a, b in (entry.get("rename") or {}).items()}
    taken = {*names.values(), *(entry.get("values") or {})}
    # a column that only looks like one of the study's (*not the same column*) keeps its place, under a name of its own
    lone = {c: f"{c} (file)" for c in [*(entry.get("unlike") or []), *map(str, df.columns)] if c not in names and (c in taken or c in (entry.get("unlike") or []))}
    out = df[[c for c in df.columns if str(c) not in OWN]].rename(columns={**lone, **names})
    for c, k in (entry.get("convert") or {}).items():
        if c in out.columns:
            out[c] = pd.to_numeric(out[c], errors="coerce") * float(k.get("scale", 1)) + float(k.get("offset", 0))
    for c, v in (entry.get("values") or {}).items():
        if v is not None:
            out[c] = v
    return out


# ------------------------------------------------------------------ the columns

def _split_unit(name: str) -> Tuple[str, str]:
    """`distance_km`, `distance [km]`, `distance (km)` -> (distance, km); no unit the app knows: (name, "")."""
    m = re.fullmatch(r"(.+?)\s*(?:\[([^\]]+)\]|\(([^)]+)\)|_([^\W_]+))", name.strip())
    u = next((g for g in m.groups()[1:] if g), "") if m else ""
    return (m[1].strip().lower(), u) if m and units.kind(u) else (name.strip().lower(), "")


def _needs(s: studies.Study, t: studies.TableSpec) -> Dict[str, Dict[str, Any]]:
    """The study's columns the table is matched to: {name: {kind: input | scenario | output, read_by: [goal, limit]}}."""
    from dataclasses import replace

    from svcore import formula, study_edit
    out: Dict[str, Dict[str, Any]] = {}
    for c in study_edit.columns(studies.to_dict(replace(s, tables=[t], history=[]))):
        if c["role"] not in ("ignore", "mc_seed"):
            kind = "output" if c["role"] == "output" else "scenario" if c["role"] in ("hold", "assume") else "input"
            out[c["name"]] = {"kind": kind, "read_by": []}
    for by, exprs in (("goal", [t.objective.expr]), ("limit", t.constraints)):
        for e in exprs:
            try:
                names = formula.row_names(e) if e else []
            except formula.FormulaError:
                names = []
            for n in names:
                x = out.setdefault(n, {"kind": "output", "read_by": []})
                if by not in x["read_by"]:
                    x["read_by"].append(by)
    return out


def reservations(s: studies.Study, t: studies.TableSpec, entry: Dict[str, Any]) -> List[Dict[str, Any]]:
    """What stays to be known of a joined table for as long as it is in the study: the values assumed for the inputs it lacks,
    and how far its runs are from the rounds' where both ran."""
    from svcore.sweep.conclude import said
    out = [said("res_assumed", column=c, value=v) for c, v in (entry.get("values") or {}).items() if v is not None]
    needs, ran = _needs(s, t), _ran(s, t)
    if not ran.empty:
        got = _both(s, rows(entry, s.folder), ran, [c for c, n in needs.items() if n["kind"] != "output"], [c for c, n in needs.items() if n["kind"] == "output"])
        out += [said("res_differs", **{k: x[k] for k in ("column", "pct", "count", "of")}) for x in got["results"] if x["count"]]
    return out


def _table(s: studies.Study, tid: str) -> studies.TableSpec:
    if not s.tables:
        raise MatchError("no_rounds")
    return next((x for x in s.tables if x.id == tid), s.tables[0])


def _ran(s: studies.Study, t: studies.TableSpec) -> pd.DataFrame:
    """The rows of the rounds (and of the tables the study began from) that count, by the study's names."""
    from dataclasses import replace

    from svcore.sweeps_common import StudyError, load_tables
    try:
        # (the added tables are not what this one is compared with)
        df = load_tables(replace(s, tables=[t], extra={k: v for k, v in s.extra.items() if k != KEY}))[0].df
    except (StudyError, OSError, ValueError):
        return pd.DataFrame()
    return df


def _top(v: Any) -> Optional[float]:
    x = pd.to_numeric(pd.Series(v, dtype=object), errors="coerce").abs().max()
    return float(x) if x == x and x > 0 and math.isfinite(x) else None


def _number(x: float) -> float:
    return float(f"{x:.6g}")


def _typed(s: studies.Study, name: str) -> List[Any]:
    """An input's values as typed in Columns - what it can be, beside what was run."""
    from svcore import run_pool
    p = s.search.params.get(name)
    if p is not None:
        ax = run_pool.axis_of(name, p)
        return list(ax.values) if ax.values is not None else [x for x in (ax.lo, ax.hi) if x is not None]
    plan = s.start_plan()
    return [v for cols in (plan.scenarios if plan else {}).values() for v in cols.get(name) or []]


def _answers(a: Any) -> Dict[str, Dict[str, Any]]:
    a = a if isinstance(a, dict) else {}
    out = {k: dict(a.get(k) or {}) for k in ("match", "unit", "values")}
    for c, u in out["unit"].items():
        if u not in ("same", "convert", "other") and (isinstance(u, bool) or not isinstance(u, (int, float)) or not math.isfinite(u) or u == 0):
            raise MatchError("bad_answer", answer=f"{c} = {u}", why="same, convert, other, or a number to multiply by.")
    return out


def _pair(needs: Dict[str, Any], have: List[str], said: Dict[str, Any]) -> Dict[str, Tuple[str, str]]:
    """{study column: (file column, how: said | name | case | unit)}: what the user said, then the same name, then equal but
    for case, then equal but for the unit's ending. A file column is one column of the study at most."""
    out: Dict[str, Tuple[str, str]] = {}
    for f, c in said.items():
        if f not in have:
            raise MatchError("bad_answer", answer=f"{f} = {c}", why=f"the file has no column {f} (it has: {', '.join(have)}).")
        if c and c not in needs:
            raise MatchError("bad_answer", answer=f"{f} = {c}", why=f"the study has no column {c} (it has: {', '.join(needs)}).")
        if c in out:
            raise MatchError("bad_answer", answer=f"{f} = {c}", why=f"{out[c][0]} is {c} already.")
        if c:
            out[c] = (f, "said")
    for how, key in (("name", lambda x: x), ("case", lambda x: x.strip().lower()), ("unit", lambda x: _split_unit(x)[0])):
        for c in needs:
            left = [f for f in have if f not in said and f not in {x[0] for x in out.values()} and key(f) == key(c)]
            if c not in out and left:
                out[c] = (left[0], how)
    return out


def _suggested(c: str, left: List[str]) -> Optional[str]:
    from svcore.sweeps_common import propose_mapping
    hit = [m for m in propose_mapping({"study": [c], "file": left}) if m["table"] == "file"]
    return max(hit, key=lambda m: m["score"])["column"] if hit else None


# ------------------------------------------------------------------ the check

def check(study: Dict[str, Any], path: str, file: str, answers: Any = None, table: str = "") -> Dict[str, Any]:
    """What the card says before anything is pressed (N1 - N3). study: as it is now; path: its file; table: which of its
    tables (default: the first). `ask` false: the study has no rounds - the table is just one more beside the others."""
    s = studies.loads(json.dumps(study), os.path.abspath(path) if path else "")
    t = _table(s, table)
    a = _answers(answers)
    full = full_path(file, s.folder)
    _not_own(s, full)
    raw = _read(full)
    have = [str(c) for c in raw.columns if str(c) not in OWN]
    needs = _needs(s, t)
    ran = _ran(s, t) if s.history else pd.DataFrame()
    pairs = _pair(needs, have, a["match"])
    for c in [*a["unit"], *a["values"]]:
        if c not in needs:
            raise MatchError("bad_answer", answer=c, why=f"the study has no column {c} (it has: {', '.join(needs)}).")
    questions: List[Dict[str, Any]] = []
    answered: List[Dict[str, Any]] = []                       # ... and those that have an answer, with it (`given`): to be changed
    why: List[Dict[str, Any]] = []
    notes: List[Dict[str, Any]] = []
    columns: List[Dict[str, Any]] = []
    entry: Dict[str, Any] = {"rename": {}, "convert": {}, "values": {}, "unlike": [f for f, c in a["match"].items() if not c]}
    for c, u in a["unit"].items():
        if c in pairs:
            known = [*(ran[c].tolist() if c in ran.columns else []), *(_typed(s, c) if needs[c]["kind"] != "output" else [])]
            q = _unit_question(c, pairs[c][0], raw[pairs[c][0]], known, None)
            if isinstance(q, dict) and "code" in q:
                answered.append({**q, "given": {"unit": {c: u}}})
    for c in list(needs):                                     # *not the same column*: as if the file had none of it
        if a["unit"].get(c) == "other" and c in pairs:
            entry["unlike"].append(pairs.pop(c)[0])
    free = [f for f in have if f not in {x[0] for x in pairs.values()} and f not in entry["unlike"]]

    def missing(c: str, left: List[str]) -> Dict[str, Any]:
        guess = _suggested(c, left)
        return {**_say("missing_input", column=c, kind=needs[c]["kind"], suggested=guess, file_columns=left), "choices": [
            *({"code": "match", "args": {"file_column": f}, "answer": {"match": {f: c}}} for f in ([guess] if guess else [])),
            {"code": "value", "args": {}, "answer": {"values": {c: ""}}}, {"code": "not_known", "args": {}, "answer": {"values": {c: None}}}]}
    for c, need in needs.items():
        if need["kind"] == "output":
            continue
        if c in pairs and pairs[c][1] == "said":
            answered.append({**missing(c, [pairs[c][0], *free]), "given": {"match": {pairs[c][0]: c}}})
        elif c not in pairs and c in a["values"]:
            answered.append({**missing(c, free), "given": {"values": {c: a["values"][c]}}})
    for c, need in needs.items():
        row: Dict[str, Any] = {"name": c, **need, "file_column": None, "how": "missing"}
        columns.append(row)
        if c in pairs:
            f, how = pairs[c]
            row.update(file_column=f, how=how)
            entry["rename"][f] = c
            known = [*(ran[c].tolist() if c in ran.columns else []), *(_typed(s, c) if need["kind"] != "output" else [])]
            q = _unit_question(c, f, raw[f], known, a["unit"].get(c))
            if isinstance(q, dict) and "code" in q:
                questions.append(q)
            elif q:
                entry["convert"][c] = row["convert"] = q
            text = _text_in(raw[f], known)
            if text is not None:
                why.append(_say("not_numbers", column=c, value=text))
        elif need["kind"] != "output":
            if c not in a["values"]:
                questions.append(missing(c, free))
            elif a["values"][c] is None:
                row["how"] = "not_known"
                why.append(_say("unknown_input", column=c))
            else:
                entry["values"][c] = row["value"] = _value(a["values"][c])
                row["how"] = "value"
        elif need["read_by"]:
            row["suggested"] = _suggested(c, free)
            why.append(_say("missing_result", column=c))
            notes += [_say("no_goal", column=c)] * ("goal" in need["read_by"]) + [_say("limit_not_checked", column=c)] * ("limit" in need["read_by"])
    if s.history and ran.empty:
        why.append(_say("no_rounds"))
    if questions:
        why.insert(0, _say("questions"))
    entry = {k: v for k, v in entry.items() if v}
    keys = [c for c, n in needs.items() if n["kind"] != "output"]
    compare = _both(s, _as_meant(raw, entry), ran, keys, [c for c, n in needs.items() if n["kind"] == "output"]) if not ran.empty and not questions else None
    out = {"file": full, "name": os.path.splitext(os.path.basename(full))[0], "rows": len(raw), "ask": bool(s.history), "columns": columns,
           "only_in_file": free, "questions": questions, "answered": answered, "join": {"allowed": not why, "why": why}, "compare": compare, "notes": notes,
           "line": None, "marked": None, "doubles": None, "entry": entry}
    if not questions and not why:                             # O6: among the joined tables only - a round's result wins over them all
        others = [x for x in entries(study) if _joins(x, t, s) and full_path(str(x["path"]), s.folder) != full]
        frames = [(str(x["id"]), rows(x, s.folder)) for x in others if changed(x, s.folder) is None]
        if frames:
            out["doubles"] = _resolved(study, [*frames, (NEW, _as_meant(raw, entry))], keys)[1]
    if not questions:
        out["line"] = _say("rows_join", rows=len(raw), new=compare["new"], common=compare["common"]) if compare and not why else _say("rows_compare", rows=len(raw))
    if why and not questions or compare and compare["said"]["code"] == "differs":
        out["marked"] = COMPARE
    return out


NEW = "new"                      # the table being looked at, beside the ids of those that are in


def _joins(x: Dict[str, Any], t: studies.TableSpec, s: studies.Study) -> bool:
    return x.get("as", JOIN) == JOIN and str(x.get("table") or s.tables[0].id) == t.id


def _resolved(study: Dict[str, Any], frames: List[Tuple[str, pd.DataFrame]], keys: List[str]) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    from svcore.sweep.doubles import BOTH, resolve
    b: Dict[str, Any] = {**study[DOUBLES]} if isinstance(study.get(DOUBLES), dict) else {}
    keep = b.get("keep") or BOTH
    df = pd.concat([d.assign(_source=i) for i, d in frames], ignore_index=True, sort=False)
    df, facts = resolve(df, "_source", keys, keep if keep == BOTH or isinstance(keep, list) else BOTH, bool(b.get("equal_once")))
    return df.reset_index(drop=True), facts


def joined(study: Dict[str, Any], path: str, table: str = "", without: Sequence[str] = ()) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """The rows of the study's joined tables, by its names, each with its table's id in `_source`: what is in two of them
    with the same results once, with others as the study says (`table_doubles`) - and what there is to say of it
    (doubles.resolve). without: the unticked ones - left out BEFORE, so that what they shared with another stays the
    other's. A table whose file changed or is gone is not among them (`changed` says it)."""
    s = studies.loads(json.dumps(study), os.path.abspath(path) if path else "")
    t = _table(s, table)
    use = [x for x in entries(study) if _joins(x, t, s) and x["id"] not in without and changed(x, s.folder) is None]
    if not use:
        return pd.DataFrame(), {}
    keys = [c for c, n in _needs(s, t).items() if n["kind"] != "output"]
    return _resolved(study, [(str(x["id"]), rows(x, s.folder)) for x in use], keys)


def keep(study: Dict[str, Any], which: Any = None, equal_once: Optional[bool] = None) -> Dict[str, Any]:
    """The study with the choice for rows that are in two joined tables. which: "both", or ids in the order they win."""
    d = copy.deepcopy(study)
    b = dict(d[DOUBLES]) if isinstance(d.get(DOUBLES), dict) else {}
    if which is not None:
        ids = [str(x["id"]) for x in entries(d) if x.get("as", JOIN) == JOIN]
        bad = [which] if isinstance(which, str) and which != "both" else [x for x in ([] if isinstance(which, str) else which) if x not in ids]
        if bad:
            raise MatchError("bad_keep", keep=str(bad[0]), known=", ".join(ids) or "none")
        b["keep"] = which if isinstance(which, str) else list(dict.fromkeys(which))
    if equal_once is not None:
        b["equal_once"] = bool(equal_once)
    b = {k: v for k, v in b.items() if v not in ("both", [], False)}         # as usual: nothing written
    if b:
        d[DOUBLES] = b
    else:
        d.pop(DOUBLES, None)
    return d


def _not_own(s: studies.Study, full: str) -> None:
    """The study's own final table or a round's file is in it already."""
    from svcore import launcher
    mine = {os.path.normcase(os.path.abspath(f)) for t in s.tables for f in [launcher.whole_path(s, t.id), *s.table_files(t)]}
    if os.path.normcase(full) in mine:
        raise MatchError("own_table", file=os.path.basename(full))


def _value(v: Any) -> Any:
    """A value as typed: a number where it reads as one."""
    try:
        x = float(v)
    except (TypeError, ValueError):
        return str(v).strip()
    if not math.isfinite(x):
        raise MatchError("bad_answer", answer=v, why="write a number or a word.")
    return int(x) if x.is_integer() and abs(x) < 1e15 else x


def _text_in(col: pd.Series, known: Sequence[Any]) -> Optional[str]:
    """A word in a column of numbers of the study; None: they are of one kind."""
    if not known or pd.to_numeric(pd.Series(known, dtype=object), errors="coerce").isna().all():
        return None
    bad = col[col.notna() & pd.to_numeric(col, errors="coerce").isna()]
    return str(bad.iloc[0]) if len(bad) else None


def _unit_question(c: str, f: str, col: pd.Series, known: Sequence[Any], said: Any) -> Optional[Dict[str, Any]]:
    """None: the values are used as they are; {scale, offset}: converted so; else the question ({code, ...})."""
    if isinstance(said, (int, float)):
        return {"scale": float(said), "offset": 0.0} if said != 1 else None
    if said == "same":
        return None
    a, b = _split_unit(f)[1], _split_unit(c)[1]
    k = units.conversion(a, b) if a and b else None
    here, there = _top(col), _top(known)
    ratio = there / here if here and there else None
    if a != b and not (a and b and units.same_unit(a, b)):
        code = "unit"
        if k is None and not (a and b):                       # one of them names no unit: only the values can say
            k = _by_ranges(ratio)
    elif ratio and (ratio > MANY or ratio < 1 / MANY):
        code, k = "range", _by_ranges(ratio)
    else:
        return None
    if said == "convert":
        if k is None:
            raise MatchError("bad_answer", answer=f"{c} = convert", why=f"the app cannot tell the units of {f} and {c}: give the number to multiply by.")
        return {"scale": k[0], "offset": k[1]}
    args = {"column": c, "file_column": f, "unit": b, "file_unit": a, "study_max": _number(there) if there else None, "file_max": _number(here) if here else None}
    choices = [{"code": "convert", "args": {"scale": _number(k[0]), "offset": _number(k[1])}, "answer": {"unit": {c: "convert"}}}] if k else []
    return {**_say(code, **args), "choices": choices + [{"code": x, "args": {}, "answer": {"unit": {c: x}}} for x in ("same", "other")]}


def _by_ranges(ratio: Optional[float]) -> Optional[Tuple[float, float]]:
    """The known conversion that brings the file's largest value nearest to the study's."""
    if not ratio:
        return None
    best = min([*OFFERED, *(1 / x for x in OFFERED)], key=lambda x: abs(math.log(ratio / x)))
    return (best, 0.0) if abs(math.log(ratio / best)) <= math.log(NEAR) else None


# ------------------------------------------------------------------ what both ran

def _key(v: Any) -> str:
    try:
        return f"{float(v) + 0.0:.9g}"
    except (TypeError, ValueError):
        return str(v).strip().lower()


def _both(s: studies.Study, df: pd.DataFrame, ran: pd.DataFrame, keys: List[str], outputs: List[str]) -> Dict[str, Any]:
    """N3: the combinations (inputs and scenarios) new to the study, those the rounds ran too, and whether the two gave the
    same results there. A combination with an input that is not known cannot be placed: `unplaced`."""
    from svcore import montecarlo
    lack = [c for c in keys if c not in df.columns]
    if lack:
        return {"new": 0, "common": 0, "combinations": 0, "unplaced": lack, "results": [], "said": _say("unplaced", columns=", ".join(lack))}
    on = [c for c in keys if c in ran.columns]

    def keyed(d: pd.DataFrame) -> pd.Series:
        cols = [d[c].map(_key) for c in on]
        return pd.concat(cols, axis=1).agg("\x1f".join, axis=1) if cols else pd.Series("", index=d.index)
    a, b = keyed(df), keyed(ran)
    mine, theirs = set(a), set(b)
    common = mine & theirs
    out: Dict[str, Any] = {"new": len(mine - theirs), "common": len(common), "combinations": len(mine), "results": []}
    if not common:
        return {**out, "said": _say("cannot_check")}
    if montecarlo.settings(s) is not None:
        return {**out, "said": _say("samples")}
    for c in outputs:
        if c not in df.columns or c not in ran.columns:
            continue
        x = pd.to_numeric(df[c], errors="coerce").groupby(a).mean()
        y = pd.to_numeric(ran[c], errors="coerce").groupby(b).mean()
        both = pd.concat([x, y], axis=1, keys=["x", "y"]).loc[sorted(common)].dropna()
        if both.empty:
            continue
        off = (both["x"] - both["y"]).abs()
        size = both.abs().max(axis=1)
        span = float(y.max() - y.min())
        other = off > np.maximum(SAME * size, SAME * span) + 1e-12
        pct = (off / size.where(size > 0)).where(other).max() * 100
        out["results"].append({"column": c, "of": len(both), "count": int(other.sum()), "pct": float(f"{pct:.2g}") if other.any() else 0.0})
    worst = max(out["results"], key=lambda r: (r["count"], r["pct"]), default=None)
    said = _say("cannot_check") if worst is None else _say("same", of=len(common)) if not worst["count"] else \
        _say("differs", **{**worst, "pct": f"{worst['pct']:g}"})
    return {**out, "said": said}


# ------------------------------------------------------------------ into the study

def entries(d: Dict[str, Any]) -> List[Dict[str, Any]]:
    v = d.get(KEY)
    return [x for x in v if isinstance(x, dict) and x.get("id") and x.get("path")] if isinstance(v, list) else []


def answers_of(entry: Dict[str, Any]) -> Dict[str, Any]:
    """The answers an added table was taken with, to check it again (*Join* pressed on one to compare; its file changed)."""
    v = entry.get("answers")
    out = copy.deepcopy(v) if isinstance(v, dict) else {}
    # what was matched by itself too: a column of the study renamed since is still the file's
    out["match"] = {**(entry.get("rename") or {}), **(out.get("match") or {})}
    return out


def apply(study: Dict[str, Any], path: str, file: str = "", answers: Any = None, as_: str = "", name: str = "", table: str = "",
          id: str = "") -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """The study with the table in it, and what the check said. as_: join | compare. id: one that is there already - taken
    again with other answers, or the other way (file and answers left out: its own). An open question, or a join that is
    not allowed, raises MatchError with the check in `checked`; the study given is never touched."""
    if as_ not in (JOIN, COMPARE):
        raise MatchError("bad_as")
    d = copy.deepcopy(study)
    was = next((x for x in entries(d) if x["id"] == id), None)
    if id and was is None:
        raise MatchError("no_table", id=id)
    file = file or (str(was["path"]) if was else "")
    answers = answers if answers is not None or was is None else answers_of(was)
    table = table or (str(was.get("table") or "") if was else "")
    c = check(d, path, file, answers, table)
    if c["questions"]:
        raise MatchError("questions", c)
    if as_ == JOIN and c["ask"] and not c["join"]["allowed"]:
        no = c["join"]["why"][0]
        raise MatchError(no["code"], c, **no["args"])
    folder = os.path.dirname(os.path.abspath(path)) if path else ""
    entry = {**({k: v for k, v in was.items() if k not in ("rename", "convert", "values", "unlike")} if was else {}),
             "id": id or _free_id(d, c["name"]), "name": name or (was or {}).get("name") or c["name"], "path": _from(folder, c["file"]),
             "table": table or str(d["tables"][0].get("id") or "T1"), "as": as_, **c["entry"], "file": identity(c["file"])}
    said = {k: v for k, v in _answers(answers).items() if v}
    entry.pop("answers", None)
    if said:
        entry["answers"] = said
    others = [x for x in d.get(KEY) or [] if isinstance(x, dict)]
    d[KEY] = [entry if x is was else x for x in others] if was else [*others, entry]
    return d, {**c, "id": entry["id"], "as": as_}


def remove(study: Dict[str, Any], id: str) -> Dict[str, Any]:
    """The table out of the study; its file stays."""
    d = copy.deepcopy(study)
    left = [x for x in d.get(KEY) or [] if not (isinstance(x, dict) and x.get("id") == id)]
    if len(left) == len(d.get(KEY) or []):
        raise MatchError("no_table", id=id)
    for key, now in ((KEY, left), ("tables_not_counted", [x for x in d.get("tables_not_counted") or [] if x != id])):
        if now:
            d[key] = now
        else:
            d.pop(key, None)
    b = d.get(DOUBLES)
    if isinstance(b, dict) and isinstance(b.get("keep"), list):
        d = keep({**d, DOUBLES: {**b, "keep": []}}, [x for x in b["keep"] if x != id])
    return d


def _free_id(d: Dict[str, Any], name: str) -> str:
    base = re.sub(r"[^\w\-]+", "_", name).strip("_")[:40] or "table"
    ids = {x["id"] for x in entries(d)} | {str(t.get("id")) for t in d.get("tables") or [] if isinstance(t, dict)}
    return next(x for x in (base, *(f"{base}_{i}" for i in range(2, 10_000))) if x not in ids)


def _from(folder: str, full: str) -> str:
    """Beside the study: relative to it (they move together); elsewhere, or a study with no file yet: the whole path."""
    if folder:
        try:
            r = os.path.relpath(full, folder)
            if not r.startswith(".."):
                return r.replace(os.sep, "/")
        except ValueError:                                    # another drive
            pass
    return full.replace("\\", "/") if os.name == "nt" else full
