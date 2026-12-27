"""What came back (2): which run each row is of - by the file's name, the run's id or number, its inputs - and whether the inputs in
it are the run's."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pandas as pd

from svcore import montecarlo
from svcore import study as studies
from svcore.launch import basics, places, calls


def _name_owner(s: studies.Study, r: studies.Round, props: List[studies.Proposal], files: Sequence[str]) -> Dict[str, str]:
    """EV3: the run each file belongs to by its name - the run's {{results_file}}, else the run's id inside the file's
    name. A step per file (not per row). file -> run_id, files of no run left out."""
    ids = {p.run_id for p in props}
    R = basics.results_settings(s)
    if R["dir"]:                         # the folder once per table, not once per run
        dirs = {tb: places.results_dir(s, tb, r.round) for tb in {p.table for p in props}}
        by_path = {basics._fkey(places._file_in(dirs[p.table], R["pattern"], p.run_id)): p.run_id for p in props}
        reads = [places.read_dir(s, tb, r.round) for tb in dirs] if places.added(s) else []
    else:
        by_path = {basics._fkey(places.results_file(s, p.table, p.run_id, r.round)): p.run_id for p in props}
        reads = []
    lens = sorted({len(i) for i in ids})
    out: Dict[str, str] = {}
    for f in files:
        rid = by_path.get(basics._fkey(f))
        if rid is None:
            name = min((places._in_results(f, d) for d in reads), key=len, default="") or os.path.basename(f)       # (a run's folder too)
            rid = next((name[i:i + n] for n in lens for i in range(len(name) - n + 1) if name[i:i + n] in ids), None)
        if rid is not None:
            out[f] = rid
    return out


_DIGITS = re.compile(r"\d+")


def _index_owner(props: List[studies.Proposal], files: Sequence[str], d: str) -> Dict[str, str]:
    """B1: the run each file belongs to by the run's number ({{run_index}}: a program's `-per` names its file
    `statistics_<per>.csv`) - a whole number in the file's path under the results folder (7 is not 17 or 70; 007 is
    7). A file with numbers of two runs of the round says nothing. Tells that a run's result is there (a merge program
    makes the table), and - with the app's merge - places the rows of the file that nothing else placed (the last
    rule of match: run_id, the inputs, then this)."""
    by_index = {i: p.run_id for p in props if (i := studies.run_index(p)) is not None}
    if not by_index:
        return {}
    out: Dict[str, str] = {}
    for f in files:
        hit = {by_index[n] for n in map(int, _DIGITS.findall(places._in_results(f, d))) if n in by_index}
        if len(hit) == 1:
            out[f] = hit.pop()
    return out


def _by_index_column(s: studies.Study, df: pd.DataFrame, props: List[studies.Proposal], left: pd.Series) -> pd.Series:
    """SM-E6 (owner, 2026-12-22): the run of each row `left` by its column of the run's number (index_columns); NaN: none.
    A column that disagrees with a row whose run is known (by its inputs, its run_id) is the program's own counter, not
    the number it was given: not used."""
    by_index = {float(i): p.run_id for p in props if (i := studies.run_index(p)) is not None}
    inputs = {c for p in props for c in p.values}
    names = calls.index_columns(s)
    for c in df.columns:
        if str(c).strip().lower() not in names or c in inputs:
            continue
        got = pd.to_numeric(df[c], errors="coerce").map(by_index)
        known = df["__run"].notna() & df[c].notna()
        if not (got[known] != df.loc[known, "__run"]).any():
            return got[left]
    return pd.Series(dtype=object)


def match_rows(df: pd.DataFrame, props: List[studies.Proposal], owner: Dict[str, str], tol: float) -> pd.Series:
    """B3: each row's run, vectorised - its file's run (by name: `owner`), else a `run_id` column naming a run, else
    its input values: the same values (a pandas merge on them), else within `tol` (relative) of the closest run (only
    the rows the merge left - numpy over every run). A run keeps EVERY row that matches it (a Monte Carlo run: a row
    per sample), in file order. Returns the run_id of each row (NaN: no run)."""
    run = _by_ids(df, props, owner)
    left = run.isna()
    if left.any():
        run.loc[left] = _by_inputs(df.loc[left], props, tol)
    return run


def _by_ids(df: pd.DataFrame, props: List[studies.Proposal], owner: Dict[str, str]) -> pd.Series:
    """Each row's run by the study's own run ids: its file's (`owner`), else a `run_id` column naming a run."""
    import numpy as np
    run = (df["__file"].map(owner) if "__file" in df.columns else pd.Series(np.nan, index=df.index)).astype(object)
    ids = {p.run_id for p in props}
    left = run.isna()
    if left.any() and "run_id" in df.columns:
        col = df.loc[left, "run_id"]
        txt = col.astype(str)
        hit = txt.where(txt.isin(ids))
        if pd.api.types.is_integer_dtype(col.dtype) and ids:        # the program wrote 7 for r007
            z = txt.str.zfill(max(len(i) for i in ids))
            hit = hit.fillna(z.where(z.isin(ids)))
        run.loc[left] = hit
    return run


def _own_inputs(p: studies.Proposal) -> Tuple[str, ...]:
    """The inputs a run has: one its design choice does not have is not among them - the program was not given it, and its result says nothing of it."""
    return tuple(sorted(c for c, v in p.values.items() if studies.same_cell(v)))


def _by_inputs(df: pd.DataFrame, props: List[studies.Proposal], tol: float) -> pd.Series:
    """Each row's run by its input values alone: the same values, else within `tol` (relative) of the closest run."""
    import numpy as np
    run = pd.Series(np.nan, index=df.index, dtype=object)
    if len(df):
        rest = df
        by_cols: Dict[Tuple[str, ...], List[studies.Proposal]] = {}
        for p in props:
            by_cols.setdefault(_own_inputs(p), []).append(p)
        for cols, ps in by_cols.items():
            if not cols or not set(cols) <= set(rest.columns) or rest.empty:
                continue
            num = [c for c in cols if all(isinstance(p.values[c], (int, float)) and not isinstance(p.values[c], bool) for p in ps)]
            keys = pd.DataFrame({c: (pd.to_numeric(rest[c], errors="coerce").round(12) if c in num else rest[c].astype(str))
                                 for c in cols}, index=rest.index)
            mine = pd.DataFrame([{**{c: _kv(p.values[c]) for c in cols}, "__run": p.run_id} for p in ps])
            for c in num:
                mine[c] = mine[c].astype(float)
            mine = mine.drop_duplicates(subset=list(cols), keep="last")
            got = keys.reset_index().merge(mine, on=list(cols), how="left").set_index("index")["__run"]
            run.loc[got.index] = run.loc[got.index].where(run.loc[got.index].notna(), got)
            rest = df.loc[run.isna()]
        if not rest.empty:                       # within the tolerance: only the rows no exact value matched
            near = _Inputs(props, tol)
            for i, row in zip(rest.index, rest.to_dict("records")):
                q = near.find(row)
                if q is not None:
                    run.loc[i] = q.run_id
    return run


CLOSE_REL, CLOSE_SPAN = 0.01, 0.02      # B3: an input is *close*: within 1 % of the value sent, or 2 % of its span over the study


def _match(s: studies.Study, df: pd.DataFrame, props: List[studies.Proposal], owner: Dict[str, str], d: str, tol: float
           ) -> Tuple[pd.Series, pd.Series, Dict[str, int]]:
    """The agreed rules B2, B3, B6: each row's run - by its number (the run's id or number in the file's name or in a
    column), and by its inputs. When every row that has inputs exactly equals one run's while its number points
    elsewhere, the inputs decide (the number is a counter of the program's own); else the number does, and a row with
    no number belongs only to the run whose inputs it has exactly. Returns the runs, which rows have a number, and how
    many rows went by_inputs / by_number (the number of the file's name, nothing else said it)."""
    ids = _by_ids(df, props, owner)
    ins = sorted({c for p in props for c in p.values if p.values[c] is not None})
    have = [c for c in ins if c in df.columns]
    whole = df[have].notna().all(axis=1) if ins and len(have) == len(ins) else pd.Series(False, index=df.index)
    exact = _by_inputs(df, props, tol)
    whole |= exact.notna()                           # (a branch's run has only its own inputs)
    app = basics.merge_settings(s)["by"] == "app"
    num = ids.copy()
    if whole.any() and calls.number_sent(s):
        col = _number_column(s, df, props)
        num = num.where(num.notna(), col)
        if app and num[whole].isna().any():          # a file of rows with different inputs is not one run's
            mixed = df.groupby("__file")[have].nunique(dropna=False).gt(1).any(axis=1)
            files = [f for f in df.loc[num.isna(), "__file"].unique() if not mixed.get(f, False)]
            num = num.where(num.notna(), df["__file"].map(_index_owner(props, files, d)))
    num = num.where(whole, ids)
    same = pd.Series(False, index=df.index)
    if (at := whole & num.notna()).any():
        same.loc[at] = _compare(s, df[at], num[at], props, tol).exact
    off = whole & num.notna() & ~same
    n = {"by_inputs": 0, "by_number": 0}
    if off.any() and exact[whole].notna().all():
        n["by_inputs"] = int(off.sum())
        run = num.where(~whole, exact.where(~same, num))
        num = num.where(~whole)
    else:
        run = num.where(num.notna(), exact)
    left = run.isna() & ~whole
    if left.any():
        # rows that do not carry the inputs (a program that does not echo them). SM-E6: by the column of the run's number
        df = df.assign(__run=run)
        run = run.where(run.notna(), _by_index_column(s, df, props, left))
        left = run.isna() & ~whole
        if app and left.any():
            # the last owner: the run's number ({{run_index}}, a program's `-per`) as the one whole number of the file's name
            f = df.loc[left, "__file"]
            by = f.map(_index_owner(props, list(dict.fromkeys(f)), d))
            run.loc[left] = by
            n["by_number"] = int(by.notna().sum())
        num = num.where(num.notna() | whole, run)
    return run.astype(object), num.notna(), n


def _number_column(s: studies.Study, df: pd.DataFrame, props: List[studies.Proposal]) -> pd.Series:
    """The run each row names by its column of the run's number (index_columns); NaN: none."""
    by = {float(i): p.run_id for p in props if (i := studies.run_index(p)) is not None}
    inputs = {c for p in props for c in p.values}
    names = calls.index_columns(s)
    for c in df.columns:
        if str(c).strip().lower() in names and c not in inputs:
            return pd.to_numeric(df[c], errors="coerce").map(by).astype(object)
    return pd.Series(index=df.index, dtype=object)


@dataclass
class _Compared:
    """Rows against the inputs of the runs they are given to."""
    checked: pd.Series                               # the row holds an input of its run
    exact: pd.Series                                 # every one it holds is the value sent
    far: pd.Series                                   # one of them is not even close
    back: pd.DataFrame                               # <name>_returned: what came back where it is not the value sent
    worst: Optional[Dict[str, Any]] = None           # the largest difference among the close rows
    example: Optional[Dict[str, Any]] = None         # ... and among the far ones
    which: Optional[pd.Series] = None                # per far row: the input that differs most


def _compare(s: studies.Study, df: pd.DataFrame, run: pd.Series, props: List[studies.Proposal], tol: float) -> _Compared:
    """B3 / B4: each row's inputs against what its run was sent - column by column, no Python step per row."""
    import numpy as np
    by = {p.run_id: p for p in props}
    mc = montecarlo.settings(s)
    no = pd.Series(False, index=df.index)
    out = _Compared(no.copy(), ~no, no.copy(), pd.DataFrame(index=df.index))
    share = pd.DataFrame(index=df.index)
    for c in dict.fromkeys(c for p in props for c in p.values):
        if c not in df.columns:
            continue
        sent = run.map({rid: p.values.get(c) for rid, p in by.items()}).astype(object)
        got = df[c]
        have = got.notna() & (got.astype(str).str.strip() != "") & sent.notna()
        if not have.any():
            continue
        vals = [p.values[c] for p in props if p.values.get(c) is not None]
        if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vals):
            a, b = pd.to_numeric(sent, errors="coerce").astype(float), pd.to_numeric(got, errors="coerce").astype(float)
            diff = (a - b).abs().where(b.notna(), np.inf)            # a word where a number was sent: far
            span = _span(s, props[0].table, c)
            exact = diff <= tol * np.maximum(a.abs(), b.abs().fillna(0.0)) + 1e-12
            # a seed is a name, not a measure: the next one is another sample
            close = exact if mc is not None and c == mc.column else diff <= np.maximum(CLOSE_REL * a.abs(), CLOSE_SPAN * span) + 1e-12
            share[c] = (diff / np.maximum(np.maximum(a.abs(), span), 1e-300)).where(have & ~exact)
        else:
            a, b = sent.map(_text_key), got.map(_text_key)
            exact, close = a == b, a.str.lower() == b.str.lower()
            share[c] = pd.Series(np.where(close, 0.0, 1.0), index=df.index).where(have & ~exact)
        out.checked |= have
        out.exact &= exact | ~have
        out.far |= have & ~close
        if (have & ~exact).any():
            out.back[f"{c}_returned"] = got.where(have & ~exact)
    if not share.empty:
        for mask, name in ((~out.far, "worst"), (out.far, "example")):
            part = share[mask]
            if part.notna().any().any():
                top = part.max(axis=1)
                i = top.idxmax() if name == "worst" else top.first_valid_index()
                c = part.loc[i].idxmax()
                p = by[run[i]]
                if name == "example":
                    out.which = part.dropna(how="all").idxmax(axis=1)
                setattr(out, name, {"run": studies.run_index(p), "run_id": p.run_id, "column": c, "sent": p.values[c], "back": _plain(df.loc[i, c])})
    return out


def _plain(v: Any) -> Any:
    v = v.item() if hasattr(v, "item") else v
    return None if isinstance(v, float) and v != v else v


def _text_key(v: Any) -> str:
    """A text value as it is compared: `3`, `3.0` and "3" are one."""
    try:
        return repr(float(v)) if not isinstance(v, bool) else str(v)
    except (TypeError, ValueError):
        return str(v).strip()


def _span(s: studies.Study, table: str, c: str) -> float:
    """How far apart a column's values are over all the runs of the study."""
    v = [float(x) for r in s.history for p in r.proposals if p.table == table and isinstance(x := p.values.get(c), (int, float))
         and not isinstance(x, bool)]
    return max(v) - min(v) if v else 0.0


@dataclass
class Judged:
    """The rows given to runs, told apart by what their inputs say (the agreed rules B3 - B7)."""
    rows: pd.DataFrame                               # counted; `<name>_returned` where a value came back a little different
    far: pd.DataFrame                                # kept, not counted (`__state`: far, or unmatched - the whole round)
    said: Dict[str, Any]                             # the report's `match`


def _judge(s: studies.Study, r: studies.Round, df: pd.DataFrame, numbered_: pd.Series, notes: Dict[str, int]) -> Judged:
    """Whether each row's inputs are those its run was sent. Far for more than half of the rows with a number and inputs:
    none of the round counts (`unmatched`), unless the user said the number decides (`by_number`, kept on the study)."""
    by_number_ = r.round in basics.round_choice(s, "by_number")
    far = pd.Series(False, index=df.index)
    checked = far.copy()
    back: List[pd.DataFrame] = []
    which = pd.Series(index=df.index, dtype=object)
    worst: Optional[Dict[str, Any]] = None
    example: Optional[Dict[str, Any]] = None
    tab = {p.run_id: p.table for p in r.proposals}
    for tid, at in df.groupby(df["__run"].map(tab), sort=False).groups.items() if len(df) else ():
        c = _compare(s, df.loc[at], df.loc[at, "__run"], [p for p in r.proposals if p.table == tid], basics.results_settings(s)["tol"])
        far.loc[at], checked.loc[at] = c.far, c.checked
        back.append(c.back)
        if c.which is not None:
            which.loc[c.which.index] = c.which
        worst, example = worst or c.worst, example or c.example
    n = int((checked & numbered_).sum())
    n_far = int((far & numbered_).sum())
    lost = n_far * 2 > n and not by_number_
    said: Dict[str, Any] = {"state": "unmatched" if lost else "by_number" if by_number_ and n_far else "ok", "rows": n, "far": n_far,
                            "by_inputs": notes.get("by_inputs", 0), "unchecked": int((~checked).sum()), "example": example if n_far else None,
                            "returned": None}
    if any(len(b.columns) for b in back):
        extra = pd.concat(back)
        df = pd.concat([df.drop(columns=[c for c in extra.columns if c in df.columns]), extra], axis=1)
        if not lost and worst is not None:
            close = extra.notna().any(axis=1) & ~far
            said["returned"] = {"rows": int(close.sum()), **worst}
    out = pd.Series(True, index=df.index) if lost else far & (not by_number_)
    rest = df[out].copy()
    rest["__state"] = "unmatched" if lost else "far"
    rest["__col"] = which[out]
    return Judged(df[~out], rest, said) if len(df) else Judged(df, rest, {**said, "state": "ok"})


def _newest_file(df: pd.DataFrame) -> Tuple[pd.DataFrame, int]:
    """A run answered by two files (the same run written twice, a run sent again): the rows of its newest file kept
    (its modification time, then its name), the other files' rows counted as duplicates. Rows of ONE file are all
    kept - several rows per run are samples, not duplicates."""
    if df.empty or "__file" not in df.columns:
        return df, 0
    pairs = df[["__run", "__file"]].drop_duplicates()
    many = pairs[pairs.duplicated("__run", keep=False)]
    if many.empty:
        return df, 0

    def age(f: str) -> Tuple[float, str]:
        try:
            return os.path.getmtime(f), f
        except OSError:
            return 0.0, f
    best = {rid: max(g["__file"], key=age) for rid, g in many.groupby("__run", sort=False)}
    drop = df["__run"].isin(list(best)) & (df["__file"] != df["__run"].map(best))
    return df[~drop], int(drop.sum())


def _kv(v: Any) -> Any:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return round(float(v), 12)
    return str(v)


class _Inputs:
    """The runs of a results folder by their inputs: the same values first (one look-up), else the closest run whose
    every input is within tol (relative) - numpy over all the runs at once, a row at a time."""

    def __init__(self, props: List[studies.Proposal], tol: float) -> None:
        import numpy as np
        self.np, self.tol = np, tol
        self.groups = []
        by_cols: Dict[Tuple[str, ...], List[studies.Proposal]] = {}
        for p in props:
            by_cols.setdefault(_own_inputs(p), []).append(p)
        for cols, ps in by_cols.items():
            exact = {tuple(_kv(p.values[c]) for c in cols): p for p in ps}
            num = [c for c in cols if all(isinstance(p.values[c], (int, float)) and not isinstance(p.values[c], bool) for p in ps)]
            txt = [c for c in cols if c not in num]
            M = np.array([[float(p.values[c]) for c in num] for p in ps], dtype=float).reshape(len(ps), len(num))
            T = [[str(p.values[c]) for c in txt] for p in ps]
            self.groups.append((cols, exact, num, txt, M, T, ps))

    def find(self, row: Dict[str, Any]) -> Optional[studies.Proposal]:
        np = self.np
        for cols, exact, num, txt, M, T, ps in self.groups:
            if not set(cols) <= set(row):
                continue
            hit = exact.get(tuple(_kv(row[c]) for c in cols))
            if hit is not None:
                return hit
            try:
                v = np.array([float(row[c]) for c in num], dtype=float)
            except (TypeError, ValueError):
                continue
            scale = np.maximum(np.abs(M), np.abs(v))
            rel = np.abs(M - v)
            ok = (rel <= self.tol * scale + 1e-12).all(axis=1) if num else np.ones(len(ps), dtype=bool)
            if txt:
                want = [str(row[c]) for c in txt]
                ok &= np.array([t == want for t in T])
            if ok.any():
                err = (rel / np.where(scale > 0, scale, 1.0)).max(axis=1) if num else np.zeros(len(ps))
                return ps[int(np.argmin(np.where(ok, err, np.inf)))]
        return None
