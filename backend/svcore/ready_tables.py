"""L6: a table the user already had, added to a study that runs. The study keeps it beside its rounds:

    "ready_tables": [{"id": "design_A", "name": "design_A", "path": "design_A.csv", "table": "T1", "rename": {"KP": "Kp"}}]
    "tables_not_counted": ["design_A"]

`table`: the study table it adds rows to (missing: the first); `rename`: its column -> the study's name (the same name in
other letters is matched by itself). It counts once it has every input of the study and what the goal and the limits read,
as older than round 1: a round's result of the same set wins over it (A1). Until then it is *not counted: match columns*.
Its rows are in the final table (`next/collected_<table>.csv`) with no round and its id in `_source`; only the columns the
study has - the rest are its own, said in Details."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

import pandas as pd

from svcore import study as studies

KEY, OFF, SOURCE = "ready_tables", "tables_not_counted", "_source"
_READ: Dict[str, Tuple[Tuple[int, int], pd.DataFrame]] = {}


@dataclass
class Ready:
    id: str
    name: str
    path: str
    rename: Dict[str, str] = field(default_factory=dict)       # as used: what the user mapped, then equal but for case
    rows: int = 0
    missing: List[str] = field(default_factory=list)            # the study's columns it lacks: not counted until matched
    only: List[str] = field(default_factory=list)               # the columns only it has
    problem: str = ""                                           # it cannot be read

    @property
    def matched(self) -> bool:
        return not self.missing and not self.problem


def off(s: Any) -> Set[str]:
    """The tables the user unticked, read safely (a Study or its dict)."""
    d = s if isinstance(s, dict) else getattr(s, "extra", None) or {}
    v = d.get(OFF)
    return {x for x in v if isinstance(x, str) and x} if isinstance(v, list) else set()


def said(s: studies.Study, tid: str) -> List[Dict[str, Any]]:
    """The study's entries for one of its tables; one half written is left out."""
    v = s.extra.get(KEY)
    first = s.tables[0].id if s.tables else ""
    return [x for x in v if isinstance(x, dict) and x.get("id") and x.get("path") and str(x.get("table") or first) == tid] \
        if isinstance(v, list) else []


def _read(path: str) -> pd.DataFrame:
    from svcore.sweep.io import read_any
    st = os.stat(path)
    stamp = (st.st_mtime_ns, st.st_size)
    hit = _READ.get(path)
    if hit is None or hit[0] != stamp:
        while len(_READ) >= 6:
            _READ.pop(next(iter(_READ)))
        hit = _READ[path] = (stamp, read_any(path))
    return hit[1]


def needed(s: studies.Study, t: studies.TableSpec) -> Tuple[List[str], List[str]]:
    """(what a table must have to count: the inputs, and the columns the goal and the limits read; what else the study
    knows), by the study's names."""
    from svcore import formula, montecarlo
    from svcore.sweeps_common import said_inputs
    mc = montecarlo.settings(s)
    inputs = said_inputs(s, t) - ({mc.column} if mc is not None else set())
    reads: Dict[str, None] = {}
    known = {*t.roles, *t.rename.values()}
    for e in [t.objective.expr, *t.constraints]:
        try:
            reads.update(dict.fromkeys(formula.row_names(e) if e else []))
        except formula.FormulaError:
            continue
    must = [*sorted(inputs), *(c for c in reads if c not in inputs)]
    return must, sorted(known - set(must))


def of_table(s: studies.Study, t: studies.TableSpec) -> List[Ready]:
    """The ready tables of one of the study's tables, and whether each one's columns match."""
    entries = said(s, t.id)
    if not entries:
        return []
    must, more = needed(s, t)
    low: Dict[str, str] = {}
    for c in [*must, *more]:
        low.setdefault(c.lower(), c)
    out = []
    for e in entries:
        path = str(e["path"])
        r = Ready(str(e["id"]), str(e.get("name") or e["id"]), os.path.abspath(path if os.path.isabs(path) else os.path.join(s.folder, path)))
        try:
            df = _read(r.path)
        except (OSError, ValueError) as x:
            r.problem = str(x)
            out.append(r)
            continue
        have = [str(c) for c in df.columns]
        mapped = {a: b for a, b in (e.get("rename") or {}).items() if a in have and isinstance(b, str)} if isinstance(e.get("rename"), dict) else {}
        taken = set(mapped.values()) | set(have)
        mapped.update({c: low[c.lower()] for c in have if c not in mapped and c.lower() in low and low[c.lower()] not in taken})
        now = {mapped.get(c, c) for c in have}
        r.rename, r.rows = mapped, len(df)
        r.missing = [c for c in must if c not in now]
        r.only = [c for c in have if mapped.get(c, c) not in low.values()]
        out.append(r)
    return out


def rows_of(r: Ready, columns: Optional[List[str]] = None) -> pd.DataFrame:
    """Its rows by the study's names: no run, no round, its id in `_source`. columns: only these (what the study has)."""
    df = _read(r.path).rename(columns=r.rename)
    df = df[[c for c in df.columns if c not in ("run_id", "round", "state", "matched", SOURCE) and (columns is None or c in columns)]].copy()
    df["round"], df["state"], df[SOURCE] = pd.NA, "done", r.id
    return df


def with_rows(s: studies.Study, t: studies.TableSpec, df: pd.DataFrame) -> pd.DataFrame:
    """A study table's rows (by the study's names) with its ready tables' after them - when they are not in it already."""
    if SOURCE in df.columns and df[SOURCE].notna().any():
        return df
    extra = [rows_of(r, [str(c) for c in df.columns] + needed(s, t)[0]) for r in of_table(s, t) if r.matched]
    return pd.concat([df, *extra], ignore_index=True, sort=False) if extra else df


def choose(s: Any, do: str, round_: Optional[int] = None, table: Optional[str] = None) -> Dict[str, List[Any]]:
    """L2, one change of what is computed: `only` this chip, `all`, or one chip `on` / `off`. s: the study's dict (or a
    Study). Returns both choices whole, {not_counted, tables_not_counted}: the page writes them as one Undo step. The last
    counted chip is never taken off; *Leave out* (a round whose rows did not match) is another choice, not changed here."""
    d = s if isinstance(s, dict) else studies.to_dict(s)
    left = studies.round_choice(d, "left_out")
    rounds = [r["round"] for r in d.get("history") or [] if isinstance(r, dict) and r.get("round") is not None and r["round"] not in left]
    tables = [x["id"] for x in d.get(KEY) or [] if isinstance(x, dict) and x.get("id")]
    no, off_ = studies.round_choice(d, "not_counted") & set(rounds), off(d) & set(tables)
    if do != "all" and (round_ is None) == (table is None):
        raise ValueError("Say which round or which table.")
    if round_ is not None and round_ not in rounds:
        raise ValueError(f"There is no round {round_} to count (rounds: {', '.join(map(str, rounds)) or 'none'}).")
    if table is not None and table not in tables:
        raise ValueError(f"There is no table '{table}' to count (tables: {', '.join(tables) or 'none'}).")
    if do == "all":
        no, off_ = set(), set()
    elif do == "only":
        no, off_ = set(rounds) - {round_}, set(tables) - {table}
    elif do == "on":
        no, off_ = no - {round_}, off_ - {table}
    elif do == "off":
        no, off_ = no | ({round_} if round_ is not None else set()), off_ | ({table} if table is not None else set())
        if not set(rounds) - no and not set(tables) - off_:
            raise ValueError("At least one round or table stays counted. Count another one first.")
    else:
        raise ValueError(f"'{do}' is no choice (only, all, on, off).")
    return {"not_counted": sorted(no), OFF: sorted(off_)}
