"""What came back (4): a round's table (`collected_<table>.csv`) and the study's whole table made of the rounds'."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import threading
from typing import Any, Dict, List, Optional, Sequence

import pandas as pd

from svcore import montecarlo
from svcore import study as studies
from svcore.atomic import atomic_path, atomic_write
from svcore.launch import basics


def _collect(s: studies.Study, r: studies.Round, rdir: str, rows: Dict[str, pd.DataFrame], tables: Dict[str, studies.TableSpec],
             lost: Optional[Dict[str, pd.DataFrame]] = None, far: Optional[pd.DataFrame] = None,
             none: Optional[Dict[str, str]] = None) -> None:
    """The round's results, one CSV per table - the kept table: the runs' inputs as sent, their outputs, `run_id`,
    `round`, `state`; `<name>_returned` where an input came back a little different. EV3 / B3: a run may answer with
    several rows (each one a row here, in its file's order; the runs in the round's order). `rows`: table -> the rows that
    count (`done`), with their run in `__run`; `far`: rows whose inputs are not their run's (`__state` far / unmatched);
    `none`: run_id -> failed / not_run, a run with no result: a row with its outputs empty; `lost`: rows that match no run
    (`foreign`, `matched` = 0, their inputs as the file gives them) - then every row says `matched`. Column by column
    (no Python step per row); one atomic write per table."""
    import numpy as np
    lost, none = lost or {}, none or {}
    for tid in dict.fromkeys(p.table for p in r.proposals):
        props = [p for p in r.proposals if p.table == tid]
        order = {p.run_id: i for i, p in enumerate(props)}
        parts = [rows.get(tid, pd.DataFrame(columns=["__run"])).assign(__state="done")]
        if far is not None and len(far):
            parts.append(far[far["__run"].isin(list(order))])
        # here every row has its run (`__run`) and a run's rows are in their file's order: Monte Carlo `inside` - a
        # run's rows are its samples, numbered 1..n in the seed column when the program wrote none (every way a row
        # was matched comes through here; a study without the block: unchanged)
        parts = [montecarlo.label_samples(p.reset_index(drop=True), montecarlo.settings(s), by="__run") for p in parts if len(p)]
        gone = [(rid, st) for rid, st in none.items() if rid in order]
        if gone:
            parts.append(pd.DataFrame(gone, columns=["__run", "__state"]))
        if not parts and not len(lost.get(tid, ())):
            continue
        fr = pd.concat(parts, ignore_index=True, sort=False) if parts else pd.DataFrame(columns=["__run", "__state"])
        if len(fr):
            fr = fr.iloc[np.argsort(fr["__run"].map(order).to_numpy(dtype=float), kind="stable")].reset_index(drop=True)
        # the inputs are the run's own (as proposed); a result that echoes them under other names (Kp for P_gain)
        # must not add a second copy of the column
        # MS-1: only an input's two names - an output renamed in the study (energy -> E) is the result's own column
        sent = {c for p in props for c in p.values}
        echo_names = {n for own, name in tables[tid].rename.items() if own in sent or name in sent for n in (own, name)} \
            if tid in tables else set()
        echo = sent | echo_names
        pos = fr["__run"].map(order).to_numpy(dtype=np.int64) if len(fr) else np.zeros(0, dtype=np.int64)
        inputs = pd.DataFrame.from_records([p.values for p in props]).iloc[pos].reset_index(drop=True) if props else pd.DataFrame()
        out = pd.concat([_own_columns(fr, echo, fr["__run"]), inputs], axis=1)
        out = out.loc[:, ~out.columns.duplicated()]
        if tid in tables:                            # no run gave a result: the outputs are there, empty
            back = {c: o for o, c in tables[tid].rename.items()}
            if not (set(out.columns) - set(inputs.columns)):      # (what the goal and the limits read too: "no column named energy" of a round stopped at once)
                for c in dict.fromkeys([*(c for c, role in (tables[tid].roles or {}).items() if role == "output"), *(back.get(c, c) for c in _asked_names(tables[tid]))]):
                    if c not in out.columns:
                        out[c] = np.nan
        out["run_id"] = fr["__run"].to_numpy()
        out["round"] = r.round
        # (a program's own `state` stays in the rows of its results; the app's words are never its values)
        out["state"] = out["state"].where(out["state"].notna() & (fr["__state"] == "done"), fr["__state"]) if "state" in out.columns else fr["__state"]
        if len(lost.get(tid, ())):
            out["matched"] = 1
            more = _own_columns(lost[tid].reset_index(drop=True), set(), None)
            more["run_id"] = ""
            more["round"] = r.round
            more["state"] = "foreign"
            more["matched"] = 0
            out = pd.concat([out, more], ignore_index=True, sort=False)
        path = os.path.join(rdir, f"collected_{tid}.csv")
        with atomic_path(path) as tmp:
            out.to_csv(tmp, index=False, lineterminator="\n")
        try:
            whole_table(s, tid)
        except Exception:   # noqa: BLE001 - the round's own file is what counts; the whole table is made again on open
            pass


def _asked_names(t: studies.TableSpec) -> List[str]:
    """The columns the goal and the limits read, by the study's names."""
    from svcore import formula
    out: List[str] = []
    for e in [t.objective.expr, *t.constraints]:
        try:
            out += formula.row_names(str(e or ""))
        except formula.FormulaError:
            continue
    return [c for c in dict.fromkeys(out) if c]


def _own_columns(df: pd.DataFrame, echo: set, mine: Optional[pd.Series]) -> pd.DataFrame:
    """_own for a whole table: a result's own columns - not the inputs it echoes, not `round`, not the reading's own
    (`__file`, `__run`); a `run_id` of the program's own kept as `program_run_id` (not where it is the study's)."""
    keep = [c for c in df.columns if c not in echo and c not in ("round", "run_id", "__file", "__run", "__state", "__col")]
    out = df[keep].reset_index(drop=True).copy()
    if "run_id" in df.columns:
        rid = df["run_id"].reset_index(drop=True)
        txt = rid.astype(str)
        own = rid.notna() & (txt != "")
        if mine is not None:
            own &= txt != mine.reset_index(drop=True).astype(str)
        if own.any():
            out["program_run_id"] = rid.where(own)
    # the kept table's `state` says how the run went: a program's own column of that name must not be read as it
    return out.rename(columns={"state": "program_state"})


_ROUND_DIR = re.compile(r"(?:^|[\\/])round_(\d+)(?:[\\/]|$)")


def round_of_path(path: str) -> Optional[int]:
    """The round a file belongs to, from its folder (`.../round_3/collected_A.csv` -> 3): older rounds' files have no
    `round` column."""
    m = _ROUND_DIR.search(os.path.dirname(os.path.abspath(path)) + os.sep)
    return int(m.group(1)) if m else None


def whole_path(s: studies.Study, tid: str) -> str:
    """EV0f: the one table of a system, every round in it - beside the round folders (`next/collected_<table>.csv`)."""
    base = os.path.dirname(s.next.folder.replace("\\", "/"))       # "next/round_{{round}}" -> "next"
    return os.path.abspath(os.path.join(s.folder, base or ".", f"collected_{tid}.csv"))


_WHOLE_LOCK = threading.RLock()


class _Changed(Exception):
    """The study's table is not what its list of parts says any more."""


def whole_table(s: studies.Study, tid: str) -> str:
    """`_whole_table`, one reader at a time: the page's poll and the loop's own thread both added a round's rows to it, and its runs counted twice."""
    with _WHOLE_LOCK:
        return _whole_table(s, tid)


def _whole_table(s: studies.Study, tid: str) -> str:
    """EV0f (owner, 2026-12-12: "rounds are not tables of their own"): a system's files (its `paths`: every round's
    collected file, the seed table ...) as ONE table with a `round` column - a file without the column gets its round
    from its folder (`round_<k>`), else none. The study reads the same files; this is the table the Sweeps area opens
    and a user opens alone later. Returns its path: a table of one file and no rounds is that file (nothing written);
    with rounds, `next/collected_<table>.csv` beside the round folders; several files and no rounds, a copy in the
    app's folder (an example's folder is never written to)."""
    from svcore.sweep.io import read_any
    t = next((x for x in s.tables if x.id == tid), None)
    if t is None:
        raise basics.LauncherError(f"The study has no table '{tid}'. Its tables: {', '.join(x.id for x in s.tables)}.")
    out = whole_path(s, tid)
    files = [f for f in s.table_files(t) if os.path.abspath(f) != out]
    if not files:
        raise basics.LauncherError(f"Table '{t.name or tid}' has no files yet (paths: {', '.join(t.paths) or 'none'}). Run a round first.")
    rounds = [round_of_path(f) for f in files]
    from svcore import ready_tables
    ready = {r.path: r for r in ready_tables.of_table(s, t) if r.joins and r.path not in files} if any(k is not None for k in rounds) else {}
    files, rounds = [*ready, *files], [*[None] * len(ready), *rounds]             # L6: older than round 1
    if len(files) == 1 and rounds[0] is None:
        return os.path.abspath(files[0])
    if all(k is None for k in rounds):
        key = hashlib.sha1(os.path.abspath(s.path or s.folder).encode("utf-8")).hexdigest()[:10]
        out = os.path.join(os.path.expanduser("~"), ".signalviewer", "study_tables", key, f"collected_{tid}.csv")
    # B3: the rounds in their order (round_10 after round_9, not after round_1); the files of no round first
    order = sorted(range(len(files)), key=lambda i: (rounds[i] is not None, rounds[i] or 0))
    files, rounds = [files[i] for i in order], [rounds[i] for i in order]
    stats = [basics._stat(f) for f in files]
    os.makedirs(os.path.dirname(out), exist_ok=True)
    side = _parts_path(out)
    plan = table_plan(s, t)
    if ready:
        plan["ready"] = [r.entry for r in ready.values()]
    index = {p.run_id: i for r in s.history for p in r.proposals if p.table == tid and (i := studies.run_index(p)) is not None}
    held = _read_parts(side, out)
    held = held if held and held.get("plan") == plan else None       # K: a column added, renamed, moved, a value given since
    n = len(held["files"]) if held else 0
    if held and n <= len(files) and held["files"] == [[f, *st] for f, st in zip(files[:n], stats[:n])]:
        # B3: only new files since the last time (the files it holds unchanged: their size and modification time) -
        # their rows appended (the old rows copied as bytes, not read); a new file with a column the table lacks: rebuilt
        if n == len(files):
            return out
        new = [_round_part(read_any(f), k, plan, index) for f, k in zip(files[n:], rounds[n:])]
        if all(set(map(str, d.columns)) <= set(held["columns"]) for d in new):
            try:
                with atomic_path(out) as tmp:
                    shutil.copyfile(out, tmp)
                    if os.path.getsize(tmp) != held["table"][0]:
                        raise _Changed()
                    with open(tmp, "a", encoding="utf-8", newline="") as fh:
                        for d in new:
                            d.reindex(columns=held["columns"]).to_csv(fh, header=False, index=False, lineterminator="\n")
                _write_parts(side, out, files, stats, held["columns"], plan)
                return out
            except _Changed:                                       # another program wrote it since it was looked at: made again whole
                pass
    own = [_round_part(read_any(f), k, plan, index) for f, k in zip(files, rounds) if f not in ready]
    known = [*plan["inputs"], *plan["outputs"], *(str(c) for d in own for c in d.columns)]
    parts = [ready_tables.rows_of(ready[f], s.folder, known, known) for f in files if f in ready] + own
    df = _in_order(pd.concat(_same_names(parts), ignore_index=True, sort=False), plan)
    with atomic_path(out) as tmp:
        df.to_csv(tmp, index=False, lineterminator="\n")
    _write_parts(side, out, files, stats, [str(c) for c in df.columns], plan)
    return out


def table_plan(s: studies.Study, t: studies.TableSpec) -> Dict[str, Any]:
    """Rule K: what the final table's columns are now, by the study's names - `inputs` and `outputs` in the user's order,
    `gone` (inputs earlier rounds were given and the study no longer names), `rename` (the files' name -> the study's) and
    `fill` (the value an input added later had before)."""
    from dataclasses import replace

    from svcore import study_edit
    from svcore.sweeps_common import table_fill
    try:
        cols = study_edit.columns(studies.to_dict(replace(s, tables=[t], history=[])))
    except (ValueError, KeyError, TypeError, AttributeError):        # a study half written: the names it gives its columns
        cols = [{"name": n, "role": "output" if r == "output" else "hold", "text": ""} for n, r in t.roles.items()]
    inputs = [c["name"] for c in cols if c["role"] not in ("output", "ignore")] + [c for c, r in t.roles.items() if r in ("local", "mc_seed")]
    sent = dict.fromkeys(t.rename.get(c, c) for r in s.history for p in r.proposals if p.table == t.id for c in p.values)
    return {"inputs": list(dict.fromkeys(inputs)), "outputs": [c["name"] for c in cols if c["role"] == "output"],
            "gone": [c for c in sent if c not in inputs], "rename": dict(t.rename), "fill": table_fill(t),
            # an input with values that no round has yet: there, and empty until its value then is given
            "new": [c["name"] for c in cols if s.history and c["text"] and c["role"] not in ("output", "ignore") and c["name"] not in sent]}


def _in_order(df: pd.DataFrame, plan: Dict[str, Any]) -> pd.DataFrame:
    """K1: round, the run's number, state, the inputs, the outputs, the inputs no longer varied, what else the program
    wrote, then the app's own - the same after every round. A table of no rounds keeps its own order."""
    if "state" not in df.columns or "round" not in df.columns:
        return df
    for c in plan["new"]:
        if c not in df.columns:
            df[c] = pd.Series(index=df.index, dtype=float)
    own = [c for c in df.columns if str(c).endswith("_returned") and str(c)[:-len("_returned")] in df.columns] \
        + ["program_run_id", "program_run_index", "program_state", "run_id", "matched", "_source"]
    first = ["round", "run_index", "state", *plan["inputs"], *plan["outputs"], *plan["gone"]]
    head = [c for c in dict.fromkeys(first) if c in df.columns]
    tail = [c for c in dict.fromkeys(own) if c in df.columns and c not in head]
    return df[head + [c for c in df.columns if c not in head and c not in tail] + tail]


def _study_names(df: pd.DataFrame, rename: Dict[str, str]) -> pd.DataFrame:
    """K2: a round's columns by the study's names (`<name>_returned` too); a column there under both names is one."""
    names = {**{f"{o}_returned": f"{c}_returned" for o, c in rename.items()}, **rename}
    to = [names.get(str(c), str(c)) for c in df.columns]
    if to == list(df.columns):
        return df
    cols: Dict[str, pd.Series] = {}
    for i, c in enumerate(to):
        v = df.iloc[:, i]
        cols[c] = cols[c].where(cols[c].notna(), v) if c in cols else v
    return pd.DataFrame(cols, index=df.index)


def _round_part(df: pd.DataFrame, k: Optional[int], plan: Dict[str, Any], index: Dict[str, int]) -> pd.DataFrame:
    """One file's rows as the whole table holds them: the study's names, its round, its runs' numbers (index), each row's
    state (a file of before has none), and the value an input added later had in these runs (`fill`; not in a row of no
    run: its inputs are its own)."""
    df = _study_names(df, plan["rename"])
    fill = plan["fill"]
    if index and k is not None and "run_id" in df.columns:
        if "run_index" in df.columns:                # the program's own count of its runs
            df = df.rename(columns={"run_index": "program_run_index"})
        df["run_index"] = df["run_id"].astype(str).map(index).astype("Int64")
    if "round" not in df.columns:
        df["round"] = k if k is not None else pd.NA
    foreign = pd.to_numeric(df["matched"], errors="coerce") == 0 if "matched" in df.columns else pd.Series(False, index=df.index)
    if k is not None and "state" not in df.columns:
        df["state"] = "done"
        df.loc[foreign, "state"] = "foreign"
    for c, v in (fill or {}).items():
        if c not in df.columns:
            df[c] = pd.Series(v, index=df.index).where(~foreign)
        else:
            df[c] = df[c].where(df[c].notna() | foreign, v)
    return df


def _same_names(parts: List[pd.DataFrame]) -> List[pd.DataFrame]:
    """Rounds whose files name a column the same but for case (`Miss`, then `miss`): one column, by the first name - not
    where one file has both."""
    first: Dict[str, str] = {}
    out = []
    for d in parts:
        low = [str(c).lower() for c in d.columns]
        names = {c: first.setdefault(x, str(c)) for c, x in zip(d.columns, low) if low.count(x) == 1}
        out.append(d.rename(columns={c: n for c, n in names.items() if c != n and n not in d.columns}))
    return out


def _parts_path(out: str) -> str:
    d, name = os.path.split(out)
    return os.path.join(d, f".{name}.parts.json")


def _read_parts(side: str, out: str) -> Optional[Dict[str, Any]]:
    """B3: what the whole table holds (its files with their size and modification time, its columns) - None when the
    table itself has changed since (written by someone else, or gone): then it is made again."""
    try:
        with open(side, encoding="utf-8") as fh:
            held = json.load(fh)
        return held if held.get("table") == basics._stat(out) else None
    except (OSError, ValueError, AttributeError):
        return None


def _write_parts(side: str, out: str, files: Sequence[str], stats: Sequence[List[int]], columns: Sequence[str],
                 plan: Dict[str, Any]) -> None:
    atomic_write(side, json.dumps({"files": [[f, *st] for f, st in zip(files, stats)], "columns": list(columns), "plan": plan,
                                   "table": basics._stat(out)}))
