"""Rule L, the one strip on top of Data and Results (what is computed: rounds and tables), the rows that are only looked at,
and rule H6, the best to take elsewhere. For a study that runs and for ready tables alike; the open tables and their
answers are app/routes/sweep.py's."""
import csv
import json
import os
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from fastapi import APIRouter
from pydantic import BaseModel

from app.common import atomic_path, fail
from app.routes.sweep import QuestionReq, _answer, _get, _jsonable, counting_of, drawn_runs
from svcore import counted, ready_tables, sweep, table_match
from svcore.sweep import best_sets
from svcore.sweep import strip as strips

router = APIRouter()
_ERRORS = (sweep.QuestionError, sweep.DerivedError, ValueError)


class StripReq(BaseModel):
    id: str
    question: Dict[str, Any]
    name: str = ""                       # one ready table alone: its name on the page


@router.post("/api/sweep/strip")
def sweep_strip(req: StripReq):
    """The strip: a chip per round or ready table (its runs, how many of its sets hold, its best by itself, counted or not,
    the star), the sentence's numbers (`computed_on`) and `warnings`. A tick changes only which are counted: what each
    chip gives by itself is kept."""
    p, a = _answer(req.id, req.question)
    t = _get(req.id)
    each, compared, reserved, found = chips_of(req.id, req.question, p)
    q = counting_of(t, req.question)
    details = None
    if found is not None and q.get("counting") is not None:
        from svcore import loop
        details = strips.rounds_said(*(found[0], found[1].id), loop.counted_points(found[0]))
    return _jsonable(strips.strip(t["df"], p, a, q, each, req.name or os.path.basename(t.get("path") or ""), details, compared, reserved))


def chips_of(tid: str, question: Dict[str, Any], p: Any) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], Any]:
    """What each chip gives by itself, each compared table beside the study, what stays to be known of each joined one, whose
    rounds these are (the study and its table, or None). Kept: the strip and the conclusion both ask."""
    t = _get(tid)
    q = counting_of(t, question)
    c = q.get("counting")
    key = json.dumps([{k: v for k, v in q.items() if k not in ("counting", "study", "sources_not_counted", "assume", "prefer", "chosen")},
                      None if c is None else [c.version, c.fill, c.only, sorted(c.left_out), [[r.id, r.entry, r.rows, r.why] for r in c.ready]]],
                     sort_keys=True, default=str)
    kept = t.get("chips")
    if not kept or kept[0] is not t["df"] or kept[1] != key:
        try:
            kept = t["chips"] = (t["df"], key, strips._each(t["df"], q, p.counting))
        except _ERRORS as e:
            fail(400, str(e))
    found = counted.study_and_table(t.get("path") or "", q.get("study")) if p.counting is not None else None
    if found is None or c is None or not c.ready:
        return kept[2], {}, {}, found
    near = t.get("beside")
    if not near or near[0] is not p or near[1] != key:
        try:
            near = t["beside"] = (p, key, {r.id: strips.beside(*found, r, p, q) for r in c.ready if r.compare and not r.changed})
        except (*_ERRORS, OSError) as e:
            fail(400, str(e))
    of = [c.version, [[r.id, r.entry] for r in c.ready if r.joins]]
    known = t.get("reserved")
    if not known or known[0] is not t["df"] or known[1] != of:             # (no limit changes it: a file is not read again for one)
        try:
            known = t["reserved"] = (t["df"], of, {r.id: table_match.reservations(*found, r.entry) for r in c.ready if r.joins})
        except (*_ERRORS, OSError) as e:
            fail(400, str(e))
    return kept[2], near[2], known[2], found


class CountReq(BaseModel):
    study: Dict[str, Any]                # the panel's study as it is now
    do: str                              # only | all | on | off
    round: Optional[int] = None
    table: Optional[str] = None


@router.post("/api/sweeps/study/count")
def study_count(req: CountReq):
    """L2: what a tick, *Only this* or *Count all* makes of the study's two choices, whole - one change of the study for the
    page (one Undo step). Nothing is written."""
    try:
        return ready_tables.choose(req.study, req.do, req.round, req.table)
    except ValueError as e:
        fail(400, str(e))


class ShownReq(QuestionReq):
    show: Any = "all"                    # all | counted (the rows of the answer, no other) | {"round": 2} | {"table": "design_A"}


def looked_at(tid: str, question: Dict[str, Any], show: Any) -> Any:
    """(the answer, strip.shown: the rows looked at, per row its set in the answer, whether it is counted)."""
    if show == "counted":
        p, a = _answer(tid, question)
        return a, (p, p.set_id, np.ones(len(p.df), bool))
    if show != "all" and not (isinstance(show, dict) and (isinstance(show.get("round"), int) or show.get("table"))):
        fail(400, 'show: "all", "counted", {"round": 2} or {"table": "design_A"}.')
    p, a = _answer(tid, question)
    t = _get(tid)
    kept = t.get("shown")
    key = json.dumps(show, sort_keys=True)
    if not kept or kept[0] is not p or kept[1] != key:         # (a brush asks again and again)
        try:
            kept = t["shown"] = (p, key, strips.shown(t["df"], counting_of(t, question), p, a, show))
        except _ERRORS as e:
            fail(400, str(e))
    return a, kept[2]


@router.post("/api/sweep/shown")
def sweep_shown(req: ShownReq):
    """L4, the plot's *Show*: the runs of everything, or of one round or table, counted or not - drawn by the same rule as
    the counted ones. No number changes: `#set` and `#holds` are the counted answer's (-1 / empty: not in it), `#counted`."""
    a, (p2, per_row, on) = looked_at(req.id, req.question, req.show)
    names = np.full(p2.n_sets, -1, dtype=np.int64)
    names[p2.set_id] = per_row
    holds = np.append(np.asarray(a["data"]["#holds"], dtype=float), np.nan)[names]
    return {"runs": drawn_runs(p2, holds, req, names, on), "show": req.show, "rows": int(len(p2.df)), "counted": int(on.sum())}


class BestReq(BaseModel):
    id: str
    question: Dict[str, Any]
    which: str = "best"                  # best | top (the best n) | holding (all that hold)
    n: int = 10
    set: Optional[Dict[str, Any]] = None  # this combination (T9: the chosen one), not the best
    each: bool = False                   # with top: the best n of every scenario (a ready table measured in one each)
    per_run: bool = False                # a row per run of each set (every scenario and seed), each with its command
    study_path: Optional[str] = None     # the study its commands come from (missing: the one the table belongs to)
    study: Optional[Dict[str, Any]] = None    # ... as the page has it now


class BestExportReq(BestReq):
    path: str                            # .csv or .xlsx


def _best(req: BestReq) -> Dict[str, Any]:
    if req.which not in best_sets.WHICH:
        fail(400, f"which: one of {', '.join(best_sets.WHICH)}.")
    p, a = _answer(req.id, req.question)
    t = _get(req.id)
    found = counted.study_and_table(t.get("path") or "", req.question.get("study"))
    if req.study is not None or (req.study_path and found is None):
        from app.routes.sweeps_common import StudyReq, study_of
        s = study_of(StudyReq(study_path=req.study_path or (found[0].path if found else None), study=req.study))
        tid = found[1].id if found else str((req.question.get("study") or {}).get("table") or (s.tables[0].id if s.tables else ""))
        spec = next((x for x in s.tables if x.id == tid), None)
        found = (s, spec) if spec is not None else None
    one = None
    if req.set is not None:
        from svcore.sweep.conclusion import find_set
        one = find_set(p, a, req.set)
        if one is None:
            fail(400, "That combination is not among those counted now.")
    got = best_sets.table(p, a, req.question, req.which, req.n, req.per_run, found, req.each, one)
    got["about"] = about_of(p, a, req.question, os.path.basename(t.get("path") or ""), found[0].name or os.path.basename(found[0].path) if found else "", found[0] if found else None)
    if got["one_said"]:
        got["about"].insert(-1, ("Note", got["one_said"]["text"]))
    if not got["rows"]:
        fail(400, "No combination meets the limits, so there is no best to take: loosen a limit, or look at what fails.")
    return got


def table_kind(path: str) -> str:
    """The kind of file its name says (R3: what was typed decides): .csv or .xlsx."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".csv", ".xlsx"):
        fail(400, "The combinations are written as .csv or .xlsx.")
    if ext == ".xlsx":
        try:
            import openpyxl  # noqa: F401
        except ImportError:
            fail(400, "Excel export needs the openpyxl package (pip install openpyxl) - or export it as CSV.")
    return ext


def write_table(path: str, names: List[str], rows: List[List[Any]], about: List[Any]) -> None:
    import pandas as pd
    try:
        with atomic_path(path) as tmp:
            if table_kind(path) == ".xlsx":
                with pd.ExcelWriter(tmp, engine="openpyxl") as x:
                    pd.DataFrame(rows, columns=names).to_excel(x, index=False, sheet_name="Best")
                    pd.DataFrame(about, columns=["What", "Value"]).to_excel(x, index=False, sheet_name="About")
                    x.sheets["About"].column_dimensions["A"].width, x.sheets["About"].column_dimensions["B"].width = 16, 100
            else:
                with open(tmp, "w", newline="", encoding="utf-8-sig") as f:
                    w = csv.writer(f)
                    w.writerow(names)
                    w.writerows([["" if v is None else v for v in r] for r in rows])
    except (OSError, ValueError) as e:
        fail(400, f"Could not write {path}: {e}")


def about_of(p: Any, a: Dict[str, Any], q: Dict[str, Any], table: str, study: str = "", s: Any = None) -> List[Any]:
    """What the rows of a file are (best_sets.about); ready tables: in the strip's own sentence (it said "-")."""
    if "computed_on" not in a:
        a = {**a, **strips.said_of_tables(p, q, [c["label"] for c in a["conditions"]], table)}
    return best_sets.about(a, q, study, table, q["chosen"] if "chosen" in q else s.extra.get("chosen") if s is not None else None)


@router.post("/api/sweep/best")
def sweep_best(req: BestReq):
    """The best set, the best n or all that hold, as rows: for *Copy the command of the best* and to look before the export."""
    return _jsonable(_best(req))


@router.post("/api/sweep/best/export")
def sweep_best_export(req: BestExportReq):
    """H6 *Export*: the same rows as a CSV or an Excel file."""
    path = os.path.abspath(os.path.expanduser(req.path))
    table_kind(path)
    got = _best(req)
    names = best_sets.file_columns([c["name"] for c in got["columns"]])
    write_table(path, names, got["rows"], got["about"])
    return {"path": path, "rows": len(got["rows"]), **{k: got[k] for k in ("sets", "commands", "problem")}}
