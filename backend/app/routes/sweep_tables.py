"""Sweeps (the run-envelope area), its tables after they are open (split out of app/routes/sweep.py, UX5.5): following
the file, merging and exporting runs, goals side by side, the raw rows, the autosave and the Data step's tables
(combine, build, drop, values, a formula's preview, export). The open tables themselves are app/routes/sweep.py's."""
import csv
import json
import os
import re
import time
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.common import SWEEP_AUTOSAVE, atomic_path, atomic_write, fail, read_autosave, write_autosave
from app.routes.sweep import (_answer, _cap, _density, _domain_of, _drawn, _encode_part, _get, how_read, OpenReq, _prepared,
                              placed_or_fail, QuestionReq, _recipe, _register, _stat, _about, _drop)
from svcore import counted, recorded, sweep

router = APIRouter()


# ----------------------------------------------------------------------------- following the file
@router.post("/api/sweep/reload")
def sweep_reload(req: OpenReq):
    """Read the table of an open study again (the file changed): the same id, so the study's question
    and view stay; the page asks its question again."""
    t = _get(req.path)                                     # here `path` carries the table id
    recipe = _recipe(t)
    if not sweep.recipe_files(recipe):
        fail(400, "This table did not come from a file.")
    t0 = time.perf_counter()
    try:
        df = sweep.build(recipe)                           # the tables merged into it, again, the same way
    except Exception as e:
        fail(400, f"Could not read the table again: {e}")
    t["df"] = df
    t["stats"] = {f: _stat(f) for f in sweep.recipe_files(recipe)}
    if t.get("path"):
        t["stat"] = _stat(t["path"])
    for m in t.get("merged", []):
        m["stat"] = _stat(m["path"])
    cols = sweep.describe(df)
    return {"id": req.path, "path": t.get("path", ""), "name": os.path.basename((t.get("path") or "").rstrip("/\\\\")), "rows": int(len(df)),
            "columns": cols, "head": sweep.head(df), "summary": sweep.summary(df, {c["name"]: c["role"] for c in cols}), "recipe": recipe, **how_read(df),
            "seconds": round(time.perf_counter() - t0, 3)}


class ReopenReq(BaseModel):
    id: str
    recipe: Dict[str, Any]
    name: str = ""


@router.post("/api/sweep/reopen")
def sweep_reopen(req: ReopenReq):
    """The app was started again under an open page: its table made again under the same id, so the page goes on as it was - an empty page said "open it again"."""
    if not _about(req.id):
        t0 = time.perf_counter()
        try:
            df = sweep.build(req.recipe)
        except Exception as e:
            fail(400, f"Could not read the table again: {e}")
        _register(df, str(req.recipe.get("path") or ""), req.name, t0, req.recipe, re.sub(r"[^0-9a-zA-Z_-]", "", req.id)[:32])
    return {"id": req.id, "rows": int(len(_get(req.id)["df"]))}


class ReadAsReq(BaseModel):
    id: str
    path: str = ""                       # which of a merged table's files (missing: the first)
    table: str = ""                      # ... or by the name its table has there
    read: Dict[str, Any] = {}            # how it is read, by hand: `sweep.read_table`'s own words (header, decimal, fill, keep, drop, join ...); {}: as the app finds it
    add: bool = False                    # one answer beside what was chosen before, not in its place
    look: bool = False                   # nothing is read again: the file's first rows, and how it is read now


def _files_of(recipe: Dict[str, Any], name: str = "") -> List[Dict[str, Any]]:
    if "merge" not in recipe:
        return [recipe] if recipe.get("path") else []
    m = recipe["merge"]
    parts = list(zip(m.get("names") or [], m["parts"]))
    if name and name in dict(parts):
        return _files_of(dict(parts)[name])
    return [x for r in m["parts"] for x in _files_of(r)]


_READ_KINDS: Dict[str, Any] = {"header": int, "decimal": str, "marks": dict, "each": bool, "fill": bool, "keep": list, "drop": list, "join": bool, "similar": bool, "missing": list, "blocks": bool, "units": dict, "cells": dict, "sheet": str}


def _read_of(x: Dict[str, Any]) -> Dict[str, Any]:
    """What was chosen by hand, as far as it can be meant."""
    out = {k: v for k, v in x.items() if v is not None}
    for k, v in out.items():
        if k not in _READ_KINDS or not isinstance(v, _READ_KINDS[k]):
            fail(400, f"How a file is read: {k} is not understood.")
    if out.get("decimal") not in (None, ",", "."):
        fail(400, "decimal: a comma or a point.")
    return out


@router.post("/api/sweep/read-as")
def sweep_read_as(req: ReadAsReq):
    """How a table's file is read, chosen by hand - kept in the table's recipe, so it is read so again. Nothing changes when it cannot be read so: the
    reason is the answer."""
    import copy
    t = _get(req.id)
    recipe = copy.deepcopy(_recipe(t))
    files = _files_of(recipe, req.table)
    of = next((x for x in files if not req.path or x["path"] == req.path), None)
    if of is None or os.path.isdir(of["path"]):
        fail(400, "This table did not come from a file whose rows can be chosen.")
    if req.look:
        try:
            df = sweep.read_table(of["path"], use_cache=False, **(of.get("read") or {}))
            laid = df.attrs.get("layout") or {}
            return {**sweep.first_rows(of["path"], of.get("read")), "path": of["path"], "files": [x["path"] for x in _files_of(recipe)], "read": of.get("read") or {},
                    "columns": [str(c) for c in df.columns], "units_of": df.attrs.get("units") or {}, "decimal": "," if laid.get("comma") else ".",
                    "found": {k: v for k, v in laid.items() if k in ("filled", "blanks", "left", "joined", "missing", "undressed", "blocks", "words", "as_words", "yesno", "sheets")},
                    "verdicts": [c["name"] for c in sweep.describe(df) if c["why"]["code"] == "verdict"]}
        except (sweep.SweepError, OSError) as e:
            fail(400, str(e))
    old = of.get("read") or {}
    read = _read_of({**old, **{k: {**old[k], **v} if isinstance(v, dict) and isinstance(old.get(k), dict) else v for k, v in req.read.items()}} if req.add else req.read)
    of.pop("read", None)
    if read:
        of["read"] = read
    try:
        sweep.build(recipe)
    except Exception as e:                                 # (whatever the reader says of a row that has no names)
        fail(400, f"Could not read the table so: {e}")
    t["recipe"] = recipe
    return sweep_reload(OpenReq(path=req.id))


@router.get("/api/sweep/changed")
def sweep_changed(id: str):
    t = _get(id)
    files = sweep.recipe_files(_recipe(t))
    if not files:
        return {"changed": False}
    stats = t.setdefault("stats", {})
    changed, missing = False, False
    for f in files:
        now = _stat(f)
        if f not in stats:
            stats[f] = now
        missing = missing or now is None
        changed = changed or (now is not None and now != stats[f])
    return {"changed": changed, "missing": missing}


# ----------------------------------------------------------------------------- merging, exporting runs
class MergeReq(BaseModel):
    id: str
    path: str
    keys: List[str] = []
    prefer: str = "new"


@router.post("/api/sweep/merge")
def sweep_merge(req: MergeReq):
    """Another results table into this study (a second sweep, finer somewhere): the rows of both."""
    t = _get(req.id)
    path = os.path.abspath(os.path.expanduser(req.path))
    t0 = time.perf_counter()
    try:
        more = sweep.read_any(path)
        df, added, replaced = sweep.merge(t["df"], more, req.keys, req.prefer,
                                          os.path.basename(t.get("path") or "1"), os.path.basename(path))
    except Exception as e:
        fail(400, f"Could not merge {os.path.basename(path)}: {e}")
    t["df"] = df
    t.setdefault("merged", []).append({"path": path, "keys": req.keys, "prefer": req.prefer, "stat": _stat(path)})
    cols = sweep.describe(df)
    return {"id": req.id, "path": t.get("path", ""), "name": "", "rows": int(len(df)), "columns": cols, "head": sweep.head(df),
            "summary": sweep.summary(df, {c["name"]: c["role"] for c in cols}), "seconds": round(time.perf_counter() - t0, 3),
            "added": added, "replaced": replaced, "sources": [os.path.basename(t.get("path") or "")] + [os.path.basename(m["path"]) for m in t["merged"]]}


class ExportRowsReq(BaseModel):
    id: str
    question: Dict[str, Any]
    sets: Optional[List[int]] = None     # every run of these parameter sets
    values: Optional[Dict[str, List[Any]]] = None      # ... or of the selection's, as ExportReq's
    rows: Optional[List[int]] = None     # or these runs (rows of the table)
    select: Optional[Dict[str, Any]] = None   # or the runs a selection selects ({filters, sets}: /api/sweep/select)
    path: str


@router.post("/api/sweep/export-rows")
def sweep_export_rows(req: ExportRowsReq):
    """The runs on screen after the filters - every column of the table, as it was read."""
    t = _get(req.id)
    if req.select is not None:
        from svcore.sweep.select import selection
        p = _prepared(req.id, req.question)
        own = req.select.get("sets")
        rows = sorted(selection(p, req.select.get("filters") or {}, own if own is None else placed_or_fail(p, own, req.values))["rows"])
    elif req.rows is not None:
        rows = sorted(set(req.rows))
    else:
        p = _prepared(req.id, req.question)
        keep = set(placed_or_fail(p, req.sets or [], req.values))
        rows = sorted(int(r) for r in p.row_id[np.isin(p.set_id, list(keep))])
    path = os.path.abspath(os.path.expanduser(req.path))
    found = counted.study_and_table(t.get("path") or "", req.question.get("study"))
    try:
        out = t["df"].loc[rows]
        if found:                                        # T1: where each run's recording is
            out = recorded.add_column(*found, out)
        if path.lower().endswith(".xlsx"):              # TB5: the Export dialog's tables as Excel too
            out.to_excel(path, index=False)
        elif path.lower().endswith(".parquet"):
            out.to_parquet(path, index=False)
        else:
            out.to_csv(path, index=False)
    except (OSError, KeyError, ValueError) as e:
        fail(400, f"Could not write {path}: {e}")
    return {"path": path, "rows": len(rows)}


class ExportSetsReq(BaseModel):
    id: str
    question: Dict[str, Any]
    sets: List[int]                      # in the order of the table on screen
    columns: List[str]                   # the answer's columns, in order
    values: Optional[Dict[str, List[Any]]] = None      # as ExportReq's
    labels: Dict[str, str] = {}          # a column's name on screen
    path: str


@router.post("/api/sweep/export-sets")
def sweep_export_sets(req: ExportSetsReq):
    """The table of sets as shown - a row per parameter set, the columns chosen, in its order - to
    use elsewhere (the sets that hold, as the next step's input). Holds is written as 1 / 0."""
    from app import sweep_report
    p, a = _answer(req.id, req.question)
    n = len(a["data"]["#holds"])
    found = counted.study_and_table(_get(req.id).get("path") or "", req.question.get("study"))
    near = None
    if "#beside" in req.columns:                          # G11: "4 of 5", as on screen
        from svcore.sweep.conclusion import neighbours
        near = neighbours(p, a, req.question, *(found or (None, None)))
    cols = [c for c in req.columns if c in a["data"] or c == "#beside" and near]
    sets = placed_or_fail(p, req.sets, req.values)
    bad = [s for s in sets if not 0 <= s < n]
    if bad:
        fail(400, f"No combination {bad[0]} in this answer (it has {n}); the table changed - export again.")
    path = os.path.abspath(os.path.expanduser(req.path))

    def cell(c: str, i: int):
        if c == "#beside" and near:
            return f"{near['hold'][i]} of {near['run'][i]}" if near["run"][i] else ""
        v = sweep_report._value(a, c, i)
        if c == "#holds":
            return int(v == 1)
        return "" if isinstance(v, float) and not np.isfinite(v) else v
    from app.routes.sweep_strip import about_of, write_table
    from svcore.sweep.best_sets import file_columns
    # C4: a set measured in some scenarios only is no use without them, whichever columns are on screen
    first = [c for c in a["data"] if c.startswith("#at:") and c not in cols]
    names = [*(c[4:] for c in first), *(req.labels.get(c, c[4:] if c.startswith("#at:") else c) for c in cols)]
    write_table(path, file_columns(names), [[cell(c, i) for c in [*first, *cols]] for i in sets], about_of(p, a, req.question, os.path.basename(_get(req.id).get("path") or ""), s=found[0] if found else None))
    return {"path": path, "rows": len(req.sets)}


# ----------------------------------------------------------------------------- goals side by side
class VariantsReq(BaseModel):
    id: str
    question: Dict[str, Any]
    variants: List[Dict[str, Any]]       # each: {goal, conditions, combine, objectives}


@router.post("/api/sweep/variants")
def sweep_variants(req: VariantsReq):
    """Several goals asked of the same sets, side by side: how many hold under each, the best goal
    value, and how the best stands (what is one step from it)."""
    from svcore import counted
    from svcore.sweep.conclusion import around_set
    from svcore.sweep.missed import missed
    from svcore.sweep.analysis import star_set
    found = counted.study_and_table(_get(req.id).get("path") or "", req.question.get("study"))
    out: List[Dict[str, Any]] = []
    for v in req.variants:
        q = {**req.question, "goal": v.get("goal"), "conditions": v.get("conditions") or [],
             "combine": v.get("combine") or "and", "objectives": v.get("objectives") or []}
        _prepared(req.id, q)                # a table that cannot be prepared: one error for the whole request
        try:
            p, a = _answer(req.id, q)       # kept: the active goal's answer is the one the page already asked for
        except HTTPException as e:
            out.append({"error": str(e.detail)}); continue
        d = a["data"]
        h = d["#holds"] == 1
        best = None
        # W: measured in one scenario only, no combination is the best for all - the best of each, as the headline and the side card
        part = None if found else missed(p, q, h, _get(req.id)["df"].attrs.get("source") or sweep.SOURCE)
        if part and not part["whole"]:
            out.append({"holding": int(h.sum()), "sets": a["counts"]["sets"], "best": None, "stands_said": None, "conditions": a["conditions"],
                        "each": [{"at": x["at"], "best": x["best"]} for x in part["each"]]})
            continue
        i = star_set(a) if "#goal" in d and np.isfinite(d["#rank"]).any() else None
        if i is not None:
            best = {"value": float(d["#goal"][i]), "params": {c: sweep.evaluate._py(d[c][i]) for c in p.params},
                    "score": float(d["#score"][i]) if "#score" in d and np.isfinite(d["#score"][i]) else None}
        out.append({"holding": int(h.sum()), "sets": a["counts"]["sets"], "best": best,
                    "stands_said": around_set(p, a, q, i, *(found or (None, None)))["stands_said"] if best and i is not None else None,
                    "conditions": a["conditions"]})
    return {"variants": out}


# ----------------------------------------------------------------------------- the raw results
@router.get("/api/sweep/rows")
def sweep_rows(id: str, offset: int = 0, limit: int = 100, sort: Optional[str] = None, desc: bool = False):
    """A page of the table as it was read (the first step: the raw results)."""
    return _page(_get(id)["df"], offset, limit, sort, desc)


class RowsOfReq(BaseModel):
    id: str
    question: Optional[Dict[str, Any]] = None   # None: the table as read (no parameter yet) - `select` has filters only
    select: Dict[str, Any] = {}                 # the lines the plot keeps: {filters, sets} (svcore/sweep/select.py)
    show: Optional[Any] = None                  # L4: what the plot looks at, counted or not (as /api/sweep/shown)
    offset: int = 0
    limit: int = 100
    sort: Optional[str] = None
    desc: bool = False


@router.post("/api/sweep/rows")
def sweep_rows_of(req: RowsOfReq):
    """The same page, of the lines the plot above it keeps: the runs the question counts that pass its filters."""
    from svcore.sweep.select import frame_mask, run_mask
    df = _get(req.id)["df"]
    filters = req.select.get("filters")
    if req.question is None:
        keep = frame_mask(df, filters)
        return _page(df if keep.all() else df[keep], req.offset, req.limit, req.sort, req.desc)
    if req.show is not None:
        from app.routes.sweep_strip import looked_at
        p = looked_at(req.id, req.question, req.show)[1][0]
        return _page(df.loc[p.row_id[run_mask(p, filters, None)]], req.offset, req.limit, req.sort, req.desc)
    p = _prepared(req.id, req.question)
    m = run_mask(p, filters, req.select.get("sets"))
    if len(p.df) == len(df) and m.all():
        return _page(df, req.offset, req.limit, req.sort, req.desc)
    return _page(df.loc[p.row_id[m]], req.offset, req.limit, req.sort, req.desc)


def _page(df: pd.DataFrame, offset: int, limit: int, sort: Optional[str], desc: bool) -> Dict[str, Any]:
    if sort and sort in df.columns:
        df = df.sort_values(sort, ascending=not desc, kind="stable")
    page = df.iloc[max(0, offset): max(0, offset) + max(1, min(1000, limit))]
    return {"total": int(len(df)), "offset": offset, "columns": [str(c) for c in df.columns],
            "rows": sweep.head(page, len(page)), "index": [int(i) for i in page.index]}


@router.post("/api/sweep/raw")
def sweep_raw(req: QuestionReq):
    """Every column of every run up to the cap, for a parallel plot of the raw results - before any role or
    goal. Above the cap a sample of the runs the filters keep (`select.filters`) with a little background,
    the picked run always in; `kept` is how many runs of the whole table the filters keep."""
    from svcore.sweep.select import frame_mask, sample_rows
    t = _get(req.id)
    df = t["df"]
    cap = _cap(req.cap)
    filters = (req.select or {}).get("filters")
    keep = frame_mask(df, filters) if filters else None
    must = np.flatnonzero(df.index.to_numpy() == req.picked)[:1] if req.picked is not None else None
    dens = None
    if cap and len(df) > cap and req.over == "density":      # every run counted, the sparse ones drawn (FT5)
        dens, idx = _density(df, lambda c: df[c], keep if keep is not None else np.ones(len(df), bool), req, None)
        if must is not None:
            idx = np.union1d(idx, must)
    else:
        idx = sample_rows(len(df), cap, keep if cap and len(df) > cap else None, None, must)
    names = [c for c in (req.columns or list(df.columns)) if c in df.columns]
    cols = [{"name": c, **_encode_part(df, c, idx), **_domain_of(df, c)} for c in names]
    cols.append({"name": "#row", **sweep.encode(df.index.to_numpy()[idx].astype(float))})
    return {"columns": cols, "n": int(len(idx)), "total": int(len(df)), "sampled": dens is None and len(idx) < len(df), "cap": cap,
            "kept": int(keep.sum()) if keep is not None else int(len(df)), **({"density": dens} if dens else {})}


class UnmergeReq(BaseModel):
    id: str
    path: str


@router.post("/api/sweep/unmerge")
def sweep_unmerge(req: UnmergeReq):
    """Take a merged table out of the study again: the study is read again from its first table and
    the tables still merged into it."""
    t = _get(req.id)
    merged = [m for m in t.get("merged", []) if m["path"] != os.path.abspath(req.path)]
    if len(merged) == len(t.get("merged", [])):
        fail(404, "That table is not merged into this study.")
    t0 = time.perf_counter()
    try:
        df = sweep.read_any(t["path"])
        for m in merged:
            df, _, _ = sweep.merge(df, sweep.read_any(m["path"]), m["keys"], m["prefer"],
                                   os.path.basename(t["path"]), os.path.basename(m["path"]))
    except Exception as e:
        fail(400, f"Could not read the tables again: {e}")
    t["df"], t["merged"] = df, merged
    cols = sweep.describe(df)
    return {"id": req.id, "path": t["path"], "name": "", "rows": int(len(df)), "columns": cols, "head": sweep.head(df),
            "summary": sweep.summary(df, {c["name"]: c["role"] for c in cols}), "seconds": round(time.perf_counter() - t0, 3),
            "added": 0, "replaced": 0, "sources": [os.path.basename(t["path"])] + [os.path.basename(m["path"]) for m in merged]}


# ----------------------------------------------------------------------------- autosave
@router.get("/api/sweep/autosave")
def sweep_autosave_get():
    """The studies open when the app last ran (their .svsweep documents), to open them again."""
    return read_autosave(SWEEP_AUTOSAVE)


@router.post("/api/sweep/autosave")
def sweep_autosave_put(state: Dict[str, Any]):
    return write_autosave(SWEEP_AUTOSAVE, state)


# ----------------------------------------------------------------------------- the Data step's tables
class CombineReq(BaseModel):
    ids: List[str]
    names: List[str]
    how: str = "concat"                  # concat (rows added) | join (on key columns)
    keys: List[str] = []
    source: str = ""                     # a column with each row's table name ("" = none)
    dedupe: bool = False                 # equal rows counted once (the source column apart)
    doubles: Optional[Dict[str, Any]] = None   # rule O: {keys, keep: "both" | [names] | "apart"} - a combination in two of the tables
    name: str = ""
    preview: bool = False                # only what it would give: rows, columns some tables lack


@router.post("/api/sweep/combine")
def sweep_combine(req: CombineReq):
    """Tables of a study merged into a NEW table (the owner's Data step, 2026-11-02); the tables
    merged stay as they were."""
    if req.how not in ("concat", "join"):
        fail(400, "Unknown kind of merge.")
    ts = [_get(i) for i in req.ids]
    parts = [t["df"] for t in ts]
    if req.preview:
        return sweep.combine_preview(parts, req.names, req.how, req.keys, req.source, req.dedupe, req.doubles)
    t0 = time.perf_counter()
    try:
        df = sweep.combine(parts, req.names, req.how, req.keys, req.source, req.dedupe, req.doubles)
    except sweep.SweepError as e:
        fail(400, str(e))
    recipe = {"merge": {"parts": [_recipe(t) for t in ts], "names": req.names, "how": req.how, "keys": req.keys,
                        "source": req.source, "dedupe": req.dedupe, **({"doubles": req.doubles} if req.doubles is not None else {})}}
    return _register(df, "", req.name or f"merged ({len(ts)} tables)", t0, recipe)


class BuildReq(BaseModel):
    recipe: Dict[str, Any]
    name: str = ""


@router.post("/api/sweep/build")
def sweep_build(req: BuildReq):
    """A table made again from its recipe (a saved study's merged table)."""
    t0 = time.perf_counter()
    try:
        df = sweep.build(req.recipe)
    except Exception as e:
        fail(400, f"Could not make the merged table again: {e}")
    path = req.recipe.get("path", "") if "merge" not in req.recipe else ""
    return _register(df, path, req.name or os.path.basename(path.rstrip("/\\\\")), t0, req.recipe)


@router.post("/api/sweep/drop")
def sweep_drop(req: OpenReq):
    """A table closed on the page: its memory back (`path` carries the table id)."""
    _drop(req.path)
    return {"ok": True}


class ValuesReq(BaseModel):
    id: str
    column: str
    limit: int = 5000


@router.post("/api/sweep/values")
def sweep_values(req: ValuesReq):
    """A column's values and how many runs have each (a condition's full list, with a search)."""
    df = _get(req.id)["df"]
    if req.column not in df.columns:
        fail(404, f"No column named {req.column!r}.")
    vc = df[req.column].value_counts(dropna=True, sort=False)
    try:
        vc = vc.sort_index()
    except TypeError:
        pass
    vals = [[k.item() if hasattr(k, "item") else k, int(n)] for k, n in vc.items()]
    return {"values": vals[: max(1, req.limit)], "total": len(vals), "numeric": bool(pd.api.types.is_numeric_dtype(df[req.column]))}


class FormulaReq(BaseModel):
    id: str
    expr: str
    derived: List[Dict[str, Any]] = []   # the new columns before it (a formula may use them)


@router.post("/api/sweep/formula-preview")
def sweep_formula_preview(req: FormulaReq):
    """A new column's value in the first run, or what is wrong with the formula - as it is typed."""
    from svcore.sweep.derived import DerivedError, row_formula
    full = _get(req.id)["df"]
    # rank() / pct() are of the whole table; any other formula needs only the first run
    uses = " ".join([req.expr] + [str(d.get("expr") or "") for d in req.derived])
    df = (full if re.search(r"\b(rank|pct)\s*\(", uses) else full.head(1)).copy()
    try:
        for d in req.derived:
            if d.get("kind") == "row" and d.get("name") and d.get("expr"):
                df[d["name"]] = row_formula(df, d["expr"])
        r = row_formula(df, req.expr)
    except DerivedError as e:
        return {"ok": False, "error": str(e)}
    except Exception as e:              # numpy's own complaint (a wrong number of arguments...)
        return {"ok": False, "error": f"Formula: {e}"}
    if r.dtype == object:               # a text column (S1): its first value, and that it is text
        return {"ok": True, "value": None if r[0] is None else str(r[0]), "text": True}
    v = float(r[0])
    return {"ok": True, "value": None if not np.isfinite(v) else v}


class ExportTableReq(BaseModel):
    id: str
    path: str
    format: str = "csv"                  # csv | parquet | xlsx | html (the parallel plot, interactive, the data inside)
    title: str = ""
    axes: List[str] = []
    labels: Dict[str, str] = {}
    view: Dict[str, Any] = {}            # html: {colorBy, filters, zoom} - the plot as it was on screen
    question: Optional[Dict[str, Any]] = None   # S2c: the table as the study's recipe edits it (+ the recipe beside it)
    recipe: Optional[Dict[str, Any]] = None     # what to write in <file>.recipe.json (how the table was made)
    cap: Optional[int] = None                   # html: the most runs in the page (Settings; 0 = all), a sample above it


@router.post("/api/sweep/export-table")
def sweep_export_table(req: ExportTableReq):
    """A table of the Data step as a file: CSV, Parquet, Excel - as the study edits it when a question is
    given, with the recipe in a JSON file beside it - or an HTML page with its parallel plot."""
    from app import sweep_report
    if req.format not in ("csv", "parquet", "xlsx", "html"):
        fail(400, "Unknown export format.")
    ext = "." + req.format
    path = os.path.abspath(os.path.expanduser(req.path))
    if not path.lower().endswith(ext):
        path += ext
    df = _get(req.id)["df"]
    if req.question is not None and req.format != "html":
        try:
            df = sweep.table_as_edited(df, req.question)
        except (sweep.QuestionError, sweep.DerivedError) as e:
            fail(400, str(e))
    if req.format == "xlsx" and len(df) > 1_048_575:
        fail(400, f"Excel holds at most 1,048,575 rows; this table has {len(df):,} - export it as CSV or Parquet.")
    if req.format == "xlsx":
        try:
            import openpyxl  # noqa: F401
        except ImportError:
            fail(400, "Excel export needs the openpyxl package (pip install openpyxl) - or export the table as CSV or Parquet.")
    try:
        if req.format != "html":
            with atomic_path(path) as tmp:
                if req.format == "csv":
                    df.to_csv(tmp, index=False)
                elif req.format == "parquet":
                    df.to_parquet(tmp, index=False)
                else:
                    df.to_excel(tmp, index=False, engine="openpyxl")
            if req.recipe is not None:
                atomic_write(path + ".recipe.json", json.dumps(req.recipe, indent=1, default=str))
            return {"path": path, "rows": int(len(df))}
        df = _drawn(df, req.cap)
        names = [c for c in (req.axes or list(df.columns)) if c in df.columns]
        a = sweep_report.plot_data(df, names)
        with open(path, "w", encoding="utf-8") as f:
            f.write(sweep_report._html(a, {"axes": names, "plotOnly": True, "title": req.title, "labels": req.labels,
                                            "init": sweep_report.init_view(a, req.view)}, []))
    except OSError as e:
        fail(400, f"Could not write {path}: {e}")
    return {"path": path, "rows": int(len(df))}
