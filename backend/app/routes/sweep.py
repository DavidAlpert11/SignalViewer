"""Sweeps (the run-envelope area): open a results table, describe its columns, and the shape of
the study for a set of roles (svcore/sweep.py). Tables stay here; the page gets descriptions,
counts and - later - what it draws."""
import json
import os
import threading
import time
import uuid
import weakref
from collections import OrderedDict
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from fastapi import APIRouter
from pydantic import BaseModel

from app import prefs
from app.common import atomic_write, b64, fail
from app.filecheck import SUPPORTED_EXTS
from app.routes.fs import EXAMPLES
from svcore import next_sets, sweep
from svcore import study as studies
from svcore.sweep.encode import category_labels
from svcore.sweep.recordings import RecordingsError, find_recordings

router = APIRouter()

# open tables, the newest last; a few at most (a big table is hundreds of MB in memory). Since the
# Data step keeps each table of a study apart (2026-11-02) a study holds several; the page drops the
# ones it closes (/api/sweep/drop), and the least recently used go first when there are too many.
_TABLES: "OrderedDict[str, Dict]" = OrderedDict()
MAX_TABLES = 12                      # ... with their rows in memory; more are open all the same (_AWAY)
_AWAY: Dict[str, Dict] = {}          # an open table whose rows were let go: everything of it but them, to read it again when it is asked for
_BACK = threading.RLock()


class OpenReq(BaseModel):
    path: str


class SummaryReq(BaseModel):
    id: str
    roles: Dict[str, str]
    holdValues: Optional[Dict[str, List[Any]]] = None   # only the runs of these condition values
    cells: Optional[List[Dict[str, Any]]] = None        # S2: values fixed by hand
    rowFilter: Optional[str] = None                     # S2: only the runs where it holds
    derived: Optional[List[Dict[str, Any]]] = None      # the new columns the filter may use
    judged: Optional[Dict[str, Any]] = None             # the goal and the limits: a cell written "<0.05" may be judged by a limit
    need: Optional[List[str]] = None                    # SF-1: the outputs the goal and the limits read - a run without one gave no result


class QuestionReq(BaseModel):
    id: str
    question: Dict[str, Any]
    runs: bool = False                  # also every run (a line per run), not only per set
    columns: Optional[List[str]] = None  # raw: which columns (default: all); runs: more than the used ones (a round, an id)
    # 1.29 - what is drawn: every run up to `cap` (Settings, Most lines to draw; 0 = no cap, None = the default);
    # above it a sample of the runs the brush keeps (`select`: svcore/sweep/select.py), with these always in
    cap: Optional[int] = None
    select: Optional[Dict[str, Any]] = None    # runs: {filters, sets}; raw: {filters}
    pinned: Optional[int] = None               # runs: the open set
    picked: Optional[int] = None               # raw: the picked run (its row in the table)
    # above the cap: "density" (the default, owner 2026-11-17) - every run counted per cell of the picture, the
    # runs of sparse cells drawn one by one (svcore/sweep/density.py) - or "sample" (Settings)
    over: str = "density"
    axes: Optional[List[Dict[str, Any]]] = None     # density: the plot's axes in order, [{column, scale}]
    colour: Optional[Dict[str, Any]] = None         # density: {column} a text / flag column, or {sets: [code per set]}; {n}


class SetReq(BaseModel):
    id: str
    question: Dict[str, Any]
    set: int
    recordings: Optional[Dict[str, str]] = None   # M3: {folder, pattern} - each run's recording found by its row


class ExportReq(BaseModel):
    id: str
    question: Dict[str, Any]
    sets: List[int]
    values: Optional[Dict[str, List[Any]]] = None      # each input's, one per set: a selection is by its values (by_values.placed)
    onlyMissing: bool = False
    path: str
    extra: List[Dict[str, Any]] = []     # [{params, holds}]: a set for some condition values only (Split by)


def _get(tid: str) -> Dict:
    """An open table. How many are open is nobody's concern: one whose rows were let go is read again here, as it was made (its recipe) - a person's
    fourteenth table must not cost them the decision in the first."""
    with _BACK:
        t = _TABLES.get(tid)
        if t is None and tid in _AWAY:
            away = _AWAY[tid]
            try:
                df = sweep.build(_recipe(away))
            except Exception as e:                         # (its file is gone, or is another one now)
                fail(400, f"Could not read the table again: {e}")
            t = _TABLES[tid] = {**away, "df": df}
            del _AWAY[tid]
            _let_go()
        if t is None:
            fail(404, "This table is no longer open - open it again.")
        _TABLES.move_to_end(tid)
        return t


def _about(tid: str) -> Dict:
    """What an open table is, its rows in memory or not; {}: none."""
    return _TABLES.get(tid) or _AWAY.get(tid) or {}


def _let_go() -> None:
    """The rows of the tables asked for longest ago, out of memory - only of those that can be read again from their files."""
    def again(t: Dict) -> bool:
        files = sweep.recipe_files(_recipe(t))
        return bool(files) and all(os.path.exists(f) for f in files)
    for tid in [t for t in list(_TABLES)[:-1] if len(_TABLES) > MAX_TABLES and again(_TABLES[t])][:max(0, len(_TABLES) - MAX_TABLES)]:
        t = _TABLES.pop(tid, None)
        if t is None:                                  # (another request let it go, or closed it, meanwhile)
            continue
        _AWAY[tid] = {k: t[k] for k in ("path", "stat", "stats", "recipe", "merged") if k in t}


def _drop(tid: str) -> None:
    _TABLES.pop(tid, None)
    _AWAY.pop(tid, None)


@router.post("/api/sweep/open")
def sweep_open(req: OpenReq):
    try:
        return open_table(req.path)
    except sweep.SweepError as e:
        fail(400, str(e))


def open_table(path: str, progress=None) -> Dict:
    """A table (or a folder of statistics files) opened: read, its columns described and guessed. The app opens it as
    a background job (`sweepOpen`: a big file takes a while - the page goes on, the bar shows the phase, Stop cancels);
    `progress(fraction, phase)` may raise to cancel between the phases."""
    path = os.path.abspath(os.path.expanduser(path))
    t0 = time.perf_counter()
    if progress:
        progress(0.02, "read")
    try:
        df = sweep.read_any(path)       # a table, or a folder of statistics files
    except sweep.SweepError:
        raise
    except Exception as e:              # a parser's own message says what is wrong in the file
        raise sweep.SweepError(f"Could not read the table: {e}") from None
    if progress:
        progress(0.6, "columns")
    skipped = df.attrs.get("skipped") or {}
    not_numbers = [{k: v for k, v in x.items() if k not in ("bounds", "rest")} for x in df.attrs.get("not_numbers") or []]
    out = _register(df, path, os.path.basename(path.rstrip("/\\")), t0)
    if not_numbers:
        out["notNumbers"] = not_numbers  # RB-1: text cells in a column of numbers, read as empty - the page says which
    if skipped.get("rows"):
        out["skipped"] = skipped        # B4: empty lines / rows of empty cells skipped - the page says how many, where
    return out


def _register(df, path: str, name: str, t0: float, recipe: Optional[Dict] = None, tid: str = ""):
    cols = sweep.describe(df)
    tid = tid or uuid.uuid4().hex[:12]
    recipe = recipe if recipe is not None else ({"path": path} if path else {})
    _TABLES[tid] = {"df": df, "path": path, "stat": _stat(path) if path else None, "recipe": recipe,
                    "stats": {f: _stat(f) for f in sweep.recipe_files(recipe)}}
    _AWAY.pop(tid, None)
    _let_go()
    roles = {c["name"]: c["role"] for c in cols}
    return {"id": tid, "path": path, "name": name, "rows": int(len(df)), "columns": cols, "recipe": recipe, **how_read(df), **({"was": df.attrs["was"]} if df.attrs.get("was") else {}),
            "head": sweep.head(df), "summary": sweep.summary(df, roles), "seconds": round(time.perf_counter() - t0, 3)}


def how_read(df) -> Dict[str, Any]:
    """What the page says of how the file was read (a title, units, a total, blanks as above): the sentences, nothing when there is none."""
    from svcore.sweep.noticed import layout_said
    said = layout_said(df.attrs)
    return {"read": said} if said else {}


def _recipe(t: Dict) -> Dict:
    """How a table was made: a merged table's recipe, or its file with what was merged into it in place."""
    r = t.get("recipe") or {}
    if "merge" in r:
        return r
    return {"path": t.get("path") or "", **({"read": r["read"]} if r.get("read") else {}), "merged": [{"path": m["path"], "keys": m["keys"], "prefer": m["prefer"]} for m in t.get("merged", [])]}


@router.post("/api/sweep/summary")
def sweep_summary(req: SummaryReq):
    bad = [r for r in req.roles.values() if r not in sweep.ROLES]
    if bad:
        fail(400, f"Unknown role: {bad[0]}")
    from svcore.sweep.bounds import bounded, words_left
    df = _get(req.id)["df"]
    total = int(len(df))
    unread = words_left(df.attrs, req.judged or {})[0]
    df = bounded(df, req.judged or {})
    # cells that were read as empty: said for as long as the column is used and nobody answered it, not once at the opening
    bad_cells = [{k: v for k, v in x.items() if k not in ("bounds", "rest")} for x in unread if req.roles.get(x["column"]) not in (None, "ignore", "id")]
    if req.cells or req.rowFilter:                       # S2: the table as the study edits it ("812 of 840")
        try:
            df = sweep.kept_runs(df, {"cells": req.cells, "rowFilter": req.rowFilter, "derived": req.derived})
        except (sweep.QuestionError, sweep.DerivedError):
            pass                                         # said by /evaluate, where the question is answered
    holds = {c: v for c, v in (req.holdValues or {}).items() if v and req.roles.get(c) == "hold" and c in df.columns}
    if holds:                                            # the runs the conditions' values keep ("640 of 1,922")
        from svcore.sweep.derived import hold_mask
        keep = hold_mask(df, holds)
        if keep is not None:
            df = df[keep]
    return {**sweep.summary(df, req.roles, req.need), "rowsAll": total, **({"notNumbers": bad_cells} if bad_cells else {})}


@router.get("/api/sweep/folder-kind")
def sweep_folder_kind(path: str):
    """EV0a: *I have results* > a folder - a file per run (opened as one table) or recordings (summed up, a row each)."""
    folder = os.path.abspath(os.path.expanduser(path))
    if os.path.isfile(folder):
        return {"folder": folder, "kind": "file", "tables": 1, "recordings": 0}
    if not os.path.isdir(folder):
        fail(404, f"Not found: {folder}. Pick a table file or a folder that exists.")
    return {"folder": folder, **sweep.folder_kind(folder)}


@router.get("/api/sweep/example")
def sweep_example():
    """The example (a drone's roll controller tuned over wind, payload and gusts) and its second,
    finer sweep - to try merging."""
    p = os.path.abspath(os.path.join(EXAMPLES, "sweeps", "drone_tuning.csv"))
    if not os.path.isfile(p):
        fail(404, "The example table is not installed.")
    return {"path": p, "refine": p.replace("drone_tuning.csv", "drone_tuning_refine.csv")}


def _prepared(tid: str, q: Dict):
    """The prepared table for a question; kept while roles, kept values and new columns stay the
    same (a new goal or condition does not read the table again)."""
    from svcore.sweep.bounds import used
    t = _get(tid)
    q = counting_of(t, q)
    key = json.dumps([q.get("roles"), q.get("holdValues"), q.get("derived"), q.get("exclude"), q.get("excludeRuns"), q.get("excludeOld"), q.get("cells"), q.get("rowFilter"),
                      q.get("counting"), q.get("options"), q.get("monteCarlo"), q.get("sources_not_counted"), q.get("assumed"),
                      used(t["df"].attrs, q)], sort_keys=True, default=str)       # (a bound, "<0.05", is a value by the limits asked)
    # one value, whole: the rows it was made of, the question, what was made. The table may be read again, and another question asked, while this one is
    # worked out - a round's last rows were read, and the answer of the rows before them was kept and shown as the new one's (45 of 48 runs)
    df, kept = t["df"], t.get("prepared")
    if not kept or kept[0] is not df or kept[1] != key:
        try:
            kept = (df, key, sweep.prepare(df, q))
        except (sweep.QuestionError, sweep.DerivedError) as e:
            fail(400, str(e))
        if t["df"] is df:
            t["prepared"] = kept
    return kept[2]


def counting_of(t: Dict, q: Dict) -> Dict:
    """SF-1: the question with how its table's rows count (svcore/counted.py), when the table is a study's - the study
    file is looked at again each time: a round may have ended or been taken out since."""
    from svcore import counted
    c = counted.of_table(t.get("path") or "", q.get("study"))
    return q if c is None else {**q, "counting": c}


def _enc(meta, data):
    return [{**m, **sweep.encode(data[m["name"]])} for m in meta]


@router.post("/api/sweep/evaluate")
def sweep_evaluate(req: QuestionReq):
    t0 = time.perf_counter()
    p, a = _answer(req.id, req.question)
    out = {"counts": a["counts"], "conditions": a["conditions"], "sets": _enc(a["columns"], a["data"]),
           "dist": _dists(p)}
    if p.new_holds:                     # new columns used as scenarios: their values, for the kept-values pickers
        out["newHolds"] = p.new_holds
    out.update({k: _jsonable(a[k]) for k in ("computed_on", "warnings") if k in a})      # SF-1: what the answer stands on
    if "monteCarlo" in a:               # MC: the samples found, the leading sets' intervals, the paired verdict
        out["monteCarlo"] = a["monteCarlo"]
    if req.runs:
        out["runs"] = drawn_runs(p, a["data"]["#holds"], req)
    out.update(coverage(req.id, req.question))
    out["seconds"] = round(time.perf_counter() - t0, 3)
    return out


def drawn_runs(p, holds, req: QuestionReq, names_of: Optional[np.ndarray] = None, counted: Optional[np.ndarray] = None) -> Dict[str, Any]:
    """The runs to draw (a line per run), by the one rule for every picture: whole up to the cap, above it every run counted
    per cell and those of sparse cells drawn one by one. holds: per set of p. names_of (L4, rows that are not counted too):
    per set of p, the set of the answer on screen it is, or -1 - what `#set`, `pinned`, the brush and the colours speak of;
    counted: per row, whether it is in the calculation (`#counted`)."""
    from svcore.load_common import check_cancelled
    from svcore.sweep.select import run_mask
    check_cancelled()                                # the runs to draw: stopped as the answer is
    cap = _cap(req.cap)
    sel = req.select or {}
    above = bool(cap and len(p.df) > cap)
    ours = (lambda sets: sets) if names_of is None else (lambda sets: None if sets is None else np.flatnonzero(np.isin(names_of, sets)).tolist())
    named = np.arange(p.n_sets) if names_of is None else names_of
    # the brush matters only above the cap (below it every run is sent and the page filters them itself)
    keep = run_mask(p, sel.get("filters"), ours(sel.get("sets"))) if above and (req.select is not None or req.over == "density") else None
    must = ours([req.pinned]) if req.pinned is not None else None
    per_set = {"#set": named.astype(float), "#holds": np.asarray(holds, dtype=float)}
    col = (lambda c: pd.Series(per_set[c][p.set_id]) if c in per_set else p.df[c])
    dens = None
    if above and req.over == "density" and keep is not None:
        codes = None
        per_set_codes = (req.colour or {}).get("sets")
        if per_set_codes is not None:                                     # a per-set colour (holds, a group)
            n = int((req.colour or {}).get("n") or 1)
            codes = np.asarray(per_set_codes, dtype=np.int64)[p.set_id] if names_of is None else \
                np.append(np.asarray(per_set_codes, dtype=np.int64), n)[named][p.set_id]        # (-1, a set of no answer: a series of its own)
            if names_of is not None:
                req = req.model_copy(update={"colour": {**(req.colour or {}), "n": n + 1}})
        dens, idx = _density(p.df, col, keep, req, codes)
        if must:
            idx = np.union1d(idx, np.flatnonzero(np.isin(p.set_id, must))[:5000])
        r = {"index": idx, "sampled": False, "total": int(len(p.df))}
    else:
        r = sweep.run_rows(p, holds, cap, keep=keep, must_sets=must)
        idx = r["index"]
    used = p.params + p.holds + p.outputs
    names = used + [c for c in (req.columns or []) if c not in used]
    cols = [{"name": c, **_encode_part(p.df, c, idx), **_domain_of(p.df, c)} for c in names if c in p.df.columns]
    cols.append({"name": "#set", **sweep.encode(named[p.set_id[idx]].astype(float))})
    cols.append({"name": "#row", **sweep.encode(p.row_id[idx].astype(float))})
    cols.append({"name": "#holds", **sweep.encode(np.asarray(holds)[p.set_id[idx]])})
    if counted is not None:
        cols.append({"name": "#counted", **sweep.encode(counted[idx].astype(float))})
    return {"columns": cols, "sampled": r["sampled"], "total": r["total"], "n": int(len(idx)), "cap": cap,
            **({"kept": int(keep.sum())} if keep is not None else {}), **({"density": dens} if dens else {})}


def coverage(tid: str, q: Dict[str, Any]) -> Dict[str, Any]:
    """SF-1 (C4): what the answer does not cover, for the page and the report - `missed` (some sets did not run in every
    scenario: svcore/sweep/missed.py) and `leftOut` (inputs that vary and are not used, and where the best was)."""
    from svcore.sweep.missed import missed
    from svcore.sweep.shape import left_of
    p, a = _answer(tid, q)
    t = _get(tid)
    out: Dict[str, Any] = {}
    m = missed(p, q, a["data"]["#holds"] == 1, t["df"].attrs.get("source") or sweep.SOURCE)
    if m:
        out["missed"] = m
    left = left_of(p, a["data"])
    if left:
        out["leftOut"] = left
    return out


DIST_BINS = 24


def _dists(p) -> Dict[str, Dict[str, Any]]:
    """R48-A3: each number column the goal can limit, as a histogram on the whole table - an output over every run, a
    parameter or a per-set new column over every set - so a limit is not chosen blind. Kept per table version."""
    from svcore.sweep import density

    def hist(v: np.ndarray, of: str) -> Dict[str, Any]:
        f = v[np.isfinite(v)]
        lo, hi = (float(f.min()), float(f.max())) if len(f) else (0.0, 1.0)
        if lo == hi:
            lo, hi = lo - 0.5, hi + 0.5
        counts = density.histogram(v, lo, hi, DIST_BINS, np.zeros(len(v), dtype=np.int64), 1)[0]
        return {"lo": lo, "hi": hi, "counts": counts, "of": of, "n": int(len(f))}

    out: Dict[str, Dict[str, Any]] = {}
    for c in p.params + p.outputs:
        s = p.df[c]
        if not pd.api.types.is_numeric_dtype(s) or pd.api.types.is_bool_dtype(s):
            continue
        if c in p.params:
            out[c] = _kept(p.df, "distSets", c, lambda: hist(s.to_numpy(dtype=float)[p.first_row], "sets"))
        else:
            out[c] = _kept(p.df, "distRuns", c, lambda: hist(pd.to_numeric(s, errors="coerce").to_numpy(dtype=float), "runs"))
    for c, v in p.set_cols.items():
        out[c] = hist(np.asarray(v, dtype=float), "sets")
    return out


# The most lines sent to draw (All runs, the Data step, a table's HTML page) when the page does not say
# (Settings: Most lines to draw); above it a sample. What the brush selects never comes from what was
# drawn: /api/sweep/select resolves it on every run (1.29).
RUNS_MAX = 200_000


def _cap(cap: Optional[int]) -> int:
    """The page's cap (0 = no cap), or the default."""
    return RUNS_MAX if cap is None else max(0, int(cap))


def _drawn(df: pd.DataFrame, cap: Optional[int]) -> pd.DataFrame:
    """The rows an HTML page of a table carries to draw: every one up to the cap, else a sample (in table order)."""
    from svcore.sweep.select import sample_rows
    return df.iloc[sample_rows(len(df), _cap(cap))]


# what is worked out once per version of a table - a text column's labels, a number column's domain - kept with
# the table object itself (a reload, a merge or a new question's prepared table is another object)
_PER_TABLE: Dict[int, Dict[Any, Any]] = {}


def _kept(df: pd.DataFrame, what: str, col: str, make) -> Any:
    k = id(df)
    c = _PER_TABLE.get(k)
    if c is None:                                # dropped when the table is (so an id used again starts empty)
        new: Dict[Any, Any] = {}
        c = _PER_TABLE.setdefault(k, new)        # (of two that ask first, one's is kept by both)
        if c is new:
            weakref.finalize(df, _PER_TABLE.pop, k, None)
    if (what, col) not in c:
        c[(what, col)] = make()
    return c[(what, col)]


def _domain_of(df: pd.DataFrame, col: str) -> Dict:
    """A number column's domain over the whole table (svcore/sweep/density.domain): the page builds its axis from
    it, so an axis is the same whatever runs were sent to draw (1.29)."""
    from svcore.sweep import density
    s = df[col]
    if not pd.api.types.is_numeric_dtype(s) or pd.api.types.is_bool_dtype(s):
        return {}
    return {"domain": _kept(df, "domain", col, lambda: density.domain(s))}


def _density(base: pd.DataFrame, col, keep: np.ndarray, req: "QuestionReq", codes: Optional[np.ndarray]):
    """Every run counted per cell of the picture (svcore/sweep/density.parallel) for the page's axes and colour;
    the rows to draw one by one. A column: `col(name)` -> Series."""
    from svcore.sweep import density
    axes, specs = [], []
    for a in req.axes or []:
        name = str(a.get("column") or "")
        try:
            s = col(name)
        except KeyError:
            continue
        if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
            ax = density.axis_cells(_kept(base, "domain", name, lambda: density.domain(s)), a.get("scale") or "linear")
        else:
            ax = density.axis_cells({}, "category", _kept(base, "labels", name, lambda: category_labels(s)))
        axes.append({"column": name, **ax})
        specs.append({"column": name, "centers": ax["centers"]})
    series, n_series = codes, int((req.colour or {}).get("n") or 1)
    cname = (req.colour or {}).get("column")
    if series is None and cname:
        try:
            cs = col(cname)
            labs = _kept(base, "labels", cname, lambda: category_labels(cs))
            series = density.cells(cs, {"labels": labs})                  # its last code: no value
            n_series = len(labs) + 1
        except KeyError:
            series = None
    if series is None:
        n_series = 1
    keepn = np.asarray(keep, dtype=bool)
    r = density.parallel({a["column"]: col(a["column"]) for a in axes}, axes, keepn, series, n_series)
    return ({"axes": specs, "pairs": r["pairs"], "series": n_series, "sparseAt": r["sparseAt"], "sparse": int(len(r["sparse"]))},
            np.asarray(r["sparse"], dtype=np.int64))


def _encode_part(df: pd.DataFrame, col: str, idx: np.ndarray) -> Dict:
    """Some rows of a column, encoded; a text column's labels from the whole column, worked out once per table
    version (a brush above the cap asks for new rows at every change)."""
    s = df[col]
    if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
        return sweep.encode(s.iloc[idx].reset_index(drop=True))
    return sweep.encode(s.iloc[idx].reset_index(drop=True), labels=_kept(df, "labels", col, lambda: category_labels(s)))


class SelectReq(BaseModel):
    id: str
    question: Dict[str, Any]
    filters: Dict[str, Dict[str, Any]] = {}   # the axes' filters on run columns (svcore/sweep/select.py)
    sets: Optional[List[int]] = None          # the sets the page shows (None: all)


@router.post("/api/sweep/select")
def sweep_select(req: SelectReq):
    """What the brush of All runs selects, on the whole table: its parameter sets (for Keep / Exclude, a
    group) and how many runs."""
    from svcore.sweep.select import selection
    p = _prepared(req.id, req.question)
    r = selection(p, req.filters, req.sets)
    return {"sets": r["sets"], "runs": r["runs"], "total": int(len(p.df))}


class RunChartsReq(BaseModel):
    id: str
    question: Dict[str, Any]
    filters: Dict[str, Dict[str, Any]] = {}   # the brush on the runs' columns (svcore/sweep/select.py)
    sets: Optional[List[int]] = None          # the sets the chart shows (the keep / exclude steps, its group)
    colour: Optional[Dict[str, Any]] = None   # the series: {column} a text column, or {sets: [code per set], n}
    hist: Optional[Dict[str, Any]] = None     # {column, bins}
    box: Optional[Dict[str, Any]] = None      # {column}
    corr: Optional[Dict[str, Any]] = None     # {columns, method}: the matrix - coefficients, histograms, the cells' points
    scatter: Optional[Dict[str, Any]] = None  # {x, y, xScale, yScale, size?, colourValue?}
    history: Optional[Dict[str, Any]] = None  # {column, direction?}: the runs in table order, and the best so far
    contour: Optional[Dict[str, Any]] = None  # TB4 {x, y, z, n?}: filled contours of z over x and y (svcore/plotgrid.py)


@router.post("/api/sweep/run-charts")
def sweep_run_charts(req: RunChartsReq):
    """The Charts of All runs on every run (1.29, FT6): when the page has only some of the runs (above the cap) its
    histogram counts, box statistics and correlations come from here, and a scatter of every run - counted per cell,
    the sparse cells' runs one by one (CLAUDE.md: no point is ever left out of a picture)."""
    from svcore.sweep import density
    from svcore.sweep.select import run_mask
    p, a = _answer(req.id, req.question)
    holds = np.asarray(a["data"]["#holds"], dtype=float)
    per_set = {"#set": np.arange(p.n_sets, dtype=float), "#holds": holds}

    def col(c: str) -> pd.Series:
        if c in per_set:
            return pd.Series(per_set[c][p.set_id])
        if c not in p.df.columns:
            fail(400, f"No column named {c!r}")
        return p.df[c]

    def num(c: str, m: np.ndarray) -> np.ndarray:
        return pd.to_numeric(col(c)[m], errors="coerce").to_numpy(dtype=np.float32, na_value=np.nan).astype(np.float64)

    scope = run_mask(p, None, req.sets)                 # the runs the chart is about (its extent)
    keep = run_mask(p, req.filters, req.sets)           # ... and of those, the ones the brush keeps
    series, n_ser = np.zeros(len(p.df), dtype=np.int64), 1
    cs = req.colour or {}
    if cs.get("sets") is not None:
        series, n_ser = np.asarray(cs["sets"], dtype=np.int64)[p.set_id], int(cs.get("n") or 1)
    elif cs.get("column"):
        labs = _kept(p.df, "labels", cs["column"], lambda: category_labels(col(cs["column"])))
        series, n_ser = density.cells(col(cs["column"]), {"labels": labs}), len(labs) + 1
    out: Dict[str, Any] = {"kept": int(keep.sum()), "total": int(len(p.df)), "series": n_ser}

    def text(c: str) -> bool:
        s = col(c)
        return not pd.api.types.is_numeric_dtype(s) or pd.api.types.is_bool_dtype(s)

    if req.hist:
        c, bins = req.hist["column"], int(req.hist.get("bins") or 30)
        if text(c):
            labs = _kept(p.df, "labels", c, lambda: category_labels(col(c)))
            v = density.cells(col(c), {"labels": labs})[keep].astype(float)
            v[v >= len(labs)] = np.nan
            lo, hi, bins = -0.5, len(labs) - 0.5, max(1, len(labs))
        else:
            ext = num(c, scope)
            ext = ext[np.isfinite(ext)]
            lo, hi = (float(ext.min()), float(ext.max())) if len(ext) else (0.0, 1.0)
            if lo == hi:
                lo, hi = lo - 0.5, hi + 0.5
            v = num(c, keep)
        out["hist"] = {"lo": lo, "hi": hi, "bins": bins, "counts": density.histogram(v, lo, hi, bins, series[keep], n_ser)}
    if req.contour:
        from svcore.plotgrid import xyz_grid
        ck = req.contour
        ckeep = keep.copy()
        # WP-D2: the parameters not on the axes held (a slice through the best set, or values chosen on the page):
        # a number compared as the page's float32 column holds it, a text by its text
        for c, v in (ck.get("hold") or {}).items():
            if isinstance(v, str):
                ckeep &= (col(c).astype(str) == v).to_numpy()
            else:
                ckeep &= pd.to_numeric(col(c), errors="coerce").to_numpy(dtype=np.float32, na_value=np.nan) == np.float32(v)
        try:
            cg = xyz_grid(num(ck["x"], ckeep), num(ck["y"], ckeep), num(ck["z"], ckeep), int(ck.get("n") or 120))
            out["contour"] = {**{a: b for a, b in cg.items() if a != "z"}, "z": b64(cg["z"], np.float32)}
            hv = num("#holds", ckeep)
            if ck.get("edge") and len(np.unique(hv[np.isfinite(hv)])) > 1:     # the conditions' boundary: holds 1 / 0 gridded
                eg = xyz_grid(num(ck["x"], ckeep), num(ck["y"], ckeep), hv, int(ck.get("n") or 120))
                out["contour"]["edge"] = {**{a: b for a, b in eg.items() if a != "z"}, "z": b64(eg["z"], np.float32)}
        except ValueError as why:
            out["contour"] = {"error": str(why)}
    if req.box:
        v, sk = num(req.box["column"], keep), series[keep]
        out["box"] = [density.box(v[sk == k]) for k in range(n_ser)]
        ext = v[np.isfinite(v)]
        out["boxRange"] = [float(ext.min()), float(ext.max())] if len(ext) else [0.0, 1.0]
    if req.corr:
        names = [c for c in req.corr.get("columns") or [] if not text(c)][:8]
        vals = [num(c, keep) for c in names]
        out["corr"] = {"columns": names, "coef": density.correlation(vals, req.corr.get("method") or "pearson")}
        hists, ranges = [], []
        for v in vals:
            f = v[np.isfinite(v)]
            lo, hi = (float(f.min()), float(f.max())) if len(f) else (0.0, 1.0)
            if lo == hi:
                lo, hi = lo - 0.5, hi + 0.5
            ranges.append([lo, hi])
            hists.append(density.histogram(v, lo, hi, 12, np.zeros(len(v), dtype=np.int64), 1)[0])
        out["corr"].update(hists=hists, ranges=ranges, cells=[[None] * len(names) for _ in names])
        for i in range(len(names)):                     # the points of each cell below the diagonal... drawn above it
            for j in range(len(names)):
                if i >= j:
                    continue
                ax = {"edges": np.linspace(ranges[j][0], ranges[j][1], 41).tolist()}
                ay = {"edges": np.linspace(ranges[i][0], ranges[i][1], 41).tolist()}
                g = density.grid2d(col(names[j])[keep].reset_index(drop=True), col(names[i])[keep].reset_index(drop=True),
                                   ax, ay, np.ones(int(keep.sum()), bool), series[keep], n_ser, max_sparse=1500)
                sp = g["sparse"]
                out["corr"]["cells"][i][j] = {"x": g["x"], "y": g["y"], "s": g["s"], "n": g["n"], "k": 40,
                                              "px": vals[j][sp].tolist(), "py": vals[i][sp].tolist(), "ps": series[keep][sp].tolist()}
    if req.history:
        from svcore.decimate import minmax_decimate
        v = num(req.history["column"], keep)
        v = v[np.isfinite(v)]
        k = np.arange(len(v), dtype=np.float64)
        hx, hy = minmax_decimate(k, v, 2000) if len(v) > 4000 else (k, v)   # every peak kept, as a time plot
        h: Dict[str, Any] = {"n": int(len(v)), "x": hx.tolist(), "y": hy.tolist()}
        d = req.history.get("direction")
        if d in ("max", "min") and len(v):
            best = np.maximum.accumulate(v) if d == "max" else np.minimum.accumulate(v)
            bx, by = minmax_decimate(k, best, 2000) if len(v) > 4000 else (k, best)
            h.update(bx=bx.tolist(), by=by.tolist())
        out["history"] = h
    if req.scatter:
        sc = req.scatter
        xs, ys = col(sc["x"]), col(sc["y"])
        axes = []
        for name, s, scale in ((sc["x"], xs, sc.get("xScale") or "linear"), (sc["y"], ys, sc.get("yScale") or "linear")):
            if text(name):
                axes.append(density.axis_cells({}, "category", _kept(p.df, "labels", name, lambda s=s: category_labels(s))))
            else:
                dom = _kept(p.df, "domain", name, lambda s=s: density.domain(s))
                cut = dict(density.axis_cells(dom, scale))
                if scale not in ("category", "ordinal"):     # a scatter's cells: finer than an axis's
                    lo, hi = dom.get("loPos" if scale == "log" else "lo", 0.0), dom.get("hi", 1.0)
                    if hi == lo:
                        lo, hi = lo - 0.5, hi + 0.5
                    e = np.geomspace(lo, hi, 121) if scale == "log" and lo > 0 else np.linspace(lo, hi, 121)
                    cut = {"edges": e.tolist(), "centers": ((e[:-1] + e[1:]) / 2).tolist()}
                axes.append(cut)
        g = density.grid2d(xs, ys, axes[0], axes[1], keep, series, n_ser)
        sp = g["sparse"]

        def at(c: Optional[str]):
            if not c:
                return None
            if text(c):
                labs = _kept(p.df, "labels", c, lambda: category_labels(col(c)))
                return density.cells(col(c), {"labels": labs})[sp].astype(float).tolist()
            return pd.to_numeric(col(c).iloc[sp], errors="coerce").to_numpy(dtype=float, na_value=np.nan).tolist()
        out["scatter"] = {"x": g["x"], "y": g["y"], "s": g["s"], "n": g["n"], "cells": g["cells"],
                          "cx": axes[0]["centers"], "cy": axes[1]["centers"],
                          "points": {"x": at(sc["x"]), "y": at(sc["y"]), "s": series[sp].tolist(), "size": at(sc.get("size")),
                                     "c": at(sc.get("colourValue"))}}
    return _jsonable(out)


def _jsonable(o: Any) -> Any:
    """NaN / inf as null (JSON has neither); numpy numbers as Python's."""
    if isinstance(o, dict):
        return {k: _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, np.integer):
        return int(o)
    return o


def _around(tid: str, q: Dict, i: int) -> Dict[str, Any]:
    """What is beside a set, as the conclusion counts it (one count on every screen)."""
    from svcore import counted
    from svcore.sweep.conclusion import around_set
    p, a = _answer(tid, {k: v for k, v in q.items() if k not in ("assume", "prefer", "chosen")})
    return _jsonable(around_set(p, a, q, i, *(counted.study_and_table(_get(tid).get("path") or "", q.get("study")) or (None, None))))


@router.post("/api/sweep/set")
def sweep_set(req: SetReq):
    p = _prepared(req.id, req.question)
    try:
        out = sweep.set_rows(p, req.question, req.set)
    except (sweep.QuestionError, ValueError) as e:
        fail(400, str(e))
    out.update(_around(req.id, req.question, req.set))
    if not out["recordings"]:                        # T1: the runs of the study that were run again with a recording
        from svcore import counted, recorded
        t = _get(req.id)
        found = counted.study_and_table(t.get("path") or "", req.question.get("study"))
        if found:
            per = recorded.per_row(*found, p.df[p.set_id == req.set], full=True)
            if any(per):
                out.update(recordingPerRun=per, recordings=list(dict.fromkeys(x for x in per if x)))
    folder = (req.recordings or {}).get("folder", "").strip()
    if folder and not out["recordings"]:
        # no recording column: found from the run's row in the folder, only now (nothing read ahead)
        roles = req.question.get("roles") or {}
        id_col = next((c for c, r in roles.items() if r == "id" and c in p.df.columns), None)
        try:
            per_run, wanted = find_recordings(p.df[p.set_id == req.set], id_col, folder,
                                              (req.recordings or {}).get("pattern", ""), SUPPORTED_EXTS)
        except RecordingsError as e:
            fail(400, str(e))
        out.update(recordingPerRun=per_run, recordings=[x for x in per_run if x], notFound=wanted[:20])
    return out


def placed_or_fail(p, sets: List[int], values: Optional[Dict[str, List[Any]]]) -> List[int]:
    from svcore.sweep.by_values import placed
    try:
        return placed(p, sets, values)
    except sweep.QuestionError as e:
        fail(400, str(e))


class RunsAtReq(BaseModel):
    id: str
    rows: List[int]


@router.post("/api/sweep/runs-at")
def sweep_runs_at(req: RunsAtReq):
    """The runs in these rows, by their values: what an edit of a single run is kept with."""
    from svcore.sweep.by_values import runs_at
    return {"runs": _jsonable(runs_at(_get(req.id)["df"], req.rows))}


@router.post("/api/sweep/export")
def sweep_export(req: ExportReq):
    p = _prepared(req.id, req.question)
    rows = sweep.rerun_rows(p, placed_or_fail(p, req.sets, req.values), req.onlyMissing) if req.sets else []
    # Split by: sets chosen for one value of a condition - their parameters x the combinations with it
    for x in req.extra:
        rows += sweep.rerun_rows_for(p, x.get("params") or {}, x.get("holds") or {})
    path = os.path.abspath(os.path.expanduser(req.path))
    try:
        sweep.write_csv(path, rows, p.params + p.holds)
    except OSError as e:
        fail(400, f"Could not write {path}: {e}")
    return {"path": path, "rows": len(rows)}


class RowsReq(BaseModel):
    name: str
    columns: List[str]
    rows: List[List[Any]]


@router.post("/api/sweep/open-rows")
def sweep_open_rows(req: RowsReq):
    """A table from another part of the app (Runs x conditions): no file."""
    t0 = time.perf_counter()
    try:
        df = sweep.from_rows(req.columns, req.rows)
    except sweep.SweepError as e:
        fail(400, str(e))
    return _register(df, "", req.name, t0)


# the last answers of a table, kept with its prepared table: the same question again (Parameter sets <-> All runs,
# owner 2026-11-13: "it sometimes gets stuck" on big tables) and the same question asked by another view (the map,
# the charts, the goals side by side, an export) are not worked out again (owner, 2026-12-15)
ANSWERS_KEPT = 8
_ANSWERS_LOCK = threading.Lock()


def _answer(req_id: str, q: Dict):
    p = _prepared(req_id, q)
    t = _get(req_id)
    q = counting_of(t, q)
    key = json.dumps(q, sort_keys=True, default=str)
    with _ANSWERS_LOCK:
        kept = t.get("answers")
        if not kept or kept[0] is not p:
            kept = t["answers"] = (p, OrderedDict[str, Dict[str, Any]]())
        a: Optional[Dict[str, Any]] = kept[1].get(key)
        if a is not None:
            kept[1].move_to_end(key)
    if a is None:
        try:
            a = sweep.answer(p, q)
        except (sweep.QuestionError, sweep.DerivedError, ValueError) as e:
            fail(400, str(e))
        with _ANSWERS_LOCK:
            kept[1][key] = a
            while len(kept[1]) > ANSWERS_KEPT:
                kept[1].popitem(last=False)
    return p, a


def _value(a: Dict, q: Dict):
    """The number a map or an effect is about: the goal's worst case, else the share holding."""
    return a["data"]["#goal"] if "#goal" in a["data"] else a["data"]["#holds"]


class MapReq(BaseModel):
    id: str
    question: Dict[str, Any]
    x: Optional[str] = None
    y: Optional[str] = None
    rest: str = "all"                    # the other parameters: "all" their values, or "best" - at the best set's


class ClustersReq(BaseModel):
    id: str
    question: Dict[str, Any]
    columns: List[str]                    # parameters and / or per-set result columns
    sets: Optional[List[int]] = None      # a group's sets; missing: all
    method: str = "kmeans"                # kmeans | hierarchical | som | mds
    k: int = 3
    seed: int = 0
    som: List[int] = [6, 6]


@router.post("/api/sweep/clusters")
def sweep_clusters(req: ClustersReq):
    """MF09: clusters / PCA / MDS / SOM of a group's sets on the chosen columns (numeric only)."""
    from svcore.sweep import clusters
    p, a = _answer(req.id, req.question)
    idx = np.arange(p.n_sets) if req.sets is None else np.asarray([i for i in req.sets if 0 <= i < p.n_sets], dtype=np.int64)
    cols: Dict[str, Any] = {}
    for c in req.columns:
        if c in p.params:
            v = pd.to_numeric(pd.Series(p.df[c].to_numpy()[p.first_row]), errors="coerce").to_numpy(dtype=float)
        elif c in a["data"]:
            v = np.asarray(a["data"][c], dtype=float)
        else:
            fail(400, f"No column named {c!r}")
        cols[c] = v[idx]
    try:
        r = clusters.analyse(cols, req.method, req.k, req.seed, req.som)
    except clusters.ClusterError as e:
        fail(400, str(e))
    return {**r, "sets": idx.tolist()}


@router.post("/api/sweep/map")
def sweep_map(req: MapReq):
    p, a = _answer(req.id, req.question)
    if req.x is None or req.y is None or req.x not in p.params or req.y not in p.params or req.x == req.y:
        fail(400, "Choose two different parameters.")
    return sweep.map_for(p, a, req.question, req.x, req.y, req.rest)


class SuggestReq(BaseModel):
    id: str
    question: Dict[str, Any]
    kinds: List[str]
    budget: int = 40
    focus: Optional[List[str]] = None    # S06: the parameters to explore (None: all)
    split: str = "equal"                 # equal | proportional | manual: how the budget is shared
    shares: Optional[Dict[str, int]] = None   # manual: each kind's number
    study_path: Optional[str] = None     # SR9: the study open beside it - its envelope, when the table is one of its


def _study_of(tid: str, path: Optional[str]):
    """The study and the table's renames when the open table is one of the study's tables (its whole table or one of
    its files); otherwise (None, None) - a table alone suggests from its own values."""
    if not path:
        return None, None
    from svcore import launcher as L
    from svcore import study as S
    mine = os.path.abspath(_about(tid).get("path") or "")
    try:
        s = S.load(os.path.abspath(os.path.expanduser(path)))
    except Exception:       # noqa: BLE001 - a study that no longer opens: the table's own values
        return None, None
    for t in s.tables:
        files = {os.path.abspath(L.whole_path(s, t.id))} | {os.path.abspath(f) for f in s.table_files(t)}
        if mine in files:
            return s, dict(t.rename)
    return None, None


@router.post("/api/sweep/suggest")
def sweep_suggest(req: SuggestReq):
    p, a = _answer(req.id, req.question)
    kinds = [k for k in req.kinds if k in next_sets.KINDS]
    goal = req.question.get("goal") or {}
    d = a["data"]
    several = len(req.question.get("objectives") or []) >= 2
    study, rename = _study_of(req.id, req.study_path)
    return next_sets.suggest(p, d["#holds"], d.get("#goal"), goal.get("direction", "max") != "min",
                         d["#partial"], kinds, max(1, min(2000, req.budget)), focus=req.focus,
                         score=d.get("#score") if several else None, rank=d["#rank"],
                         robust=req.question.get("robust") or None,
                         split=req.split if req.split in ("equal", "proportional", "manual") else "equal", shares=req.shares,
                         study=study, rename=rename)


class SuggestExportReq(BaseModel):
    id: str
    question: Dict[str, Any]
    params: List[Dict[str, Any]]
    path: str                            # .csv / .tsv / .json / .m / .py: the format (S17)
    combos: bool = True                  # every set x every combination; False: the sets alone


@router.post("/api/sweep/suggest/export")
def sweep_suggest_export(req: SuggestExportReq):
    """New parameter sets x every kept combination of the must-hold-across columns, as a run list."""
    p = _prepared(req.id, req.question)
    combos = p.df[p.holds].drop_duplicates().to_dict("records") if p.holds and req.combos else [{}]
    rows = [{**ps, **cb} for ps in req.params for cb in combos]
    path = os.path.abspath(os.path.expanduser(req.path))
    try:
        sweep.write_rows(path, rows, p.params + (p.holds if req.combos else []))
    except OSError as e:
        fail(400, f"Could not write {path}: {e}")
    return {"path": path, "rows": len(rows)}


class TextReq(BaseModel):
    path: str
    text: Optional[str] = None


def _near_tables(text: str, path: str) -> str:
    """A .svsweep as it is written: its tables inside its folder or beside it are named from there (as a study file's are:
    studies.near_path); the page reads them beside the file again. A text that is no study is written as it is."""
    try:
        d = json.loads(text)
        home = os.path.dirname(path)
        if not isinstance(d, dict) or d.get("kind") != "signalviewer-sweep":
            return text

        def near(v: Any) -> Any:
            if isinstance(v, dict):
                return {k: studies.near_path(x, home) if k == "path" else near(x) for k, x in v.items()}
            return [near(x) for x in v] if isinstance(v, list) else v

        if "path" in d:
            d["path"] = studies.near_path(d["path"], home)
        if isinstance(d.get("tables"), list):
            d["tables"] = [{**t, "recipe": near(t["recipe"])} if isinstance(t, dict) and "recipe" in t else t for t in d["tables"]]
        return json.dumps(d, indent=1, ensure_ascii=False)
    except ValueError:
        return text


@router.post("/api/sweep/save-text")
def sweep_save_text(req: TextReq):
    """A study (.svsweep) or a report (.html) the page made."""
    path = os.path.abspath(os.path.expanduser(req.path))
    text = req.text or ""
    if path.lower().endswith(".svsweep"):
        text = _near_tables(text, path)
    try:
        atomic_write(path, text)        # O3: a study saved again is replaced whole or not at all
    except OSError as e:
        fail(400, f"Could not write {path}: {e}")
    if path.lower().endswith(".svsweep"):
        prefs.add_recent_study(path)
    return {"path": path}


@router.post("/api/sweep/load-text")
def sweep_load_text(req: TextReq):
    path = os.path.abspath(os.path.expanduser(req.path))
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
        if path.lower().endswith(".svsweep"):
            prefs.add_recent_study(path)
        return {"path": path, "text": text}
    except OSError as e:
        fail(400, f"Could not read {path}: {e}")


def _stat(path: str):
    """What says a table changed: its size and time - for a folder, of every table file in it."""
    try:
        if os.path.isdir(path):
            return [(n, os.stat(os.path.join(path, n)).st_mtime_ns, os.stat(os.path.join(path, n)).st_size)
                    for n in sorted(os.listdir(path)) if n.lower().endswith(sweep.io.TABLE_EXTS)]
        st = os.stat(path)
        return [st.st_mtime_ns, st.st_size]
    except OSError:
        return None


class OptionsReq(BaseModel):
    id: str
    question: Dict[str, Any]
    tree: Optional[Dict[str, Any]] = None   # SX3: the design choices (missing: the question's `options`)
    top: int = 3


@router.post("/api/sweep/options")
def sweep_options(req: OptionsReq):
    """SX3: the question answered within each branch of the design choices, each level's best child."""
    from svcore.sweep.options import answer_tree
    try:
        t = _get(req.id)
        return answer_tree(t["df"], counting_of(t, req.question), req.tree, req.top)
    except (sweep.QuestionError, sweep.DerivedError, ValueError) as e:
        fail(400, str(e))


class RecogniseReq(BaseModel):
    id: str
    roles: Dict[str, str] = {}


@router.post("/api/sweep/options/recognise")
def sweep_options_recognise(req: RecogniseReq):
    """SX3: the design choices a table holds by itself (columns empty exactly where an option has other values)."""
    from svcore.sweep.options import recognise
    return {"tree": recognise(_get(req.id)["df"], req.roles or None)}
