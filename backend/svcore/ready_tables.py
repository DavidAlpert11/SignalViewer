"""L6, N, O: a table the user already had, added to a study that runs - what the counting has to know of it. How it is matched
and taken in is svcore/table_match.py (`ready_tables` in the study: `as` join or compare, names, units, values); here:

* a joined table counts once it has every input of the study and what the goal and the limits read, as older than round 1:
  a round's result of the same set wins over it (A1). Unticked (`tables_not_counted`, by id), its columns not matched, or
  its file another one now or gone: it is not counted, and the sentence says why;
* one to compare is never counted, nor seen by the next rounds;
* its rows are in the final table (`next/collected_<table>.csv`) with no round and its id in `_source`; only the columns
  the study has - the rest are its own, said in Details."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set

import pandas as pd

from svcore import study as studies
from svcore import table_match

KEY, OFF, SOURCE = "ready_tables", "tables_not_counted", "_source"
_READ: Dict[str, pd.DataFrame] = {}


@dataclass
class Ready:
    id: str
    name: str
    path: str
    entry: Dict[str, Any] = field(repr=False)
    compare: bool = False                                       # only beside the study: never counted
    rows: int = 0
    missing: List[str] = field(default_factory=list)            # the study's columns it lacks: not counted until matched
    only: List[str] = field(default_factory=list)               # the columns only it has
    changed: Optional[Dict[str, Any]] = None                    # {code, args, text}: its file is another one now, gone, or cannot be read

    @property
    def joins(self) -> bool:
        """It may count (ticked or not)."""
        return not (self.compare or self.missing or self.changed)

    @property
    def why(self) -> str:
        """Why it does not count, whatever is ticked: compare | match_columns | file_changed | file_gone | file; "": it may."""
        return "compare" if self.compare else self.changed["code"] if self.changed else "match_columns" if self.missing else ""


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


def of_table(s: studies.Study, t: studies.TableSpec) -> List[Ready]:
    """The tables added to one of the study's tables: whether each one counts, and why not."""
    entries = said(s, t.id)
    if not entries:
        return []
    needs = table_match._needs(s, t)
    must = [c for c, n in needs.items() if n["kind"] != "output" or n["read_by"]]
    out = []
    for e in entries:
        r = Ready(str(e["id"]), str(e.get("name") or e["id"]), table_match.full_path(str(e["path"]), s.folder), e, compare=e.get("as") == table_match.COMPARE)
        r.changed = table_match.changed(e, s.folder)
        try:
            df = rows_of(r, s.folder, list(needs))
        except (ValueError, OSError) as x:                       # (table_match.MatchError is one)
            r.changed = r.changed or {"code": "file", "args": {"id": r.id, "name": r.name, "path": r.path}, "text": str(x)}
        else:
            r.rows = len(df)
            r.missing = [c for c in must if c not in df.columns]
            r.only = [str(c) for c in df.columns if c not in needs and c not in (SOURCE, "round", "state")]
        out.append(r)
    return out


def rows_of(r: Ready, folder: str, names: Sequence[str], columns: Optional[Sequence[str]] = None) -> pd.DataFrame:
    """Its rows as the study means them (table_match.rows: names, units, values; a name that differs by case alone is the
    study's), with no run and no round, its id in `_source`. columns: only these (what the study has). Read once per
    version of the file: an answer asks at every change of a limit."""
    st = os.stat(r.path)
    key = f"{r.path}|{st.st_mtime_ns}|{st.st_size}|{json.dumps(r.entry, sort_keys=True, default=str)}|{list(names)}"
    df = _READ.get(key)
    if df is None:
        df = table_match.rows(r.entry, folder)
        low = {c.lower(): c for c in names if c not in df.columns}
        df = df.rename(columns={c: low.pop(str(c).lower()) for c in df.columns if c not in names and str(c).lower() in low and c not in (r.entry.get("unlike") or [])})
        while len(_READ) >= 6:
            _READ.pop(next(iter(_READ)))
        _READ[key] = df
    out = df if columns is None else df[[c for c in df.columns if c in columns]]
    return out.assign(**{"round": pd.NA, "state": "done", SOURCE: r.id})


def with_rows(s: studies.Study, t: studies.TableSpec, df: pd.DataFrame) -> pd.DataFrame:
    """A study table's rows (by the study's names) with those of the tables joined to it after them, each row of each table:
    which of them count is counted.of_runs / counted.settle - when they are not in it already."""
    if SOURCE in df.columns and df[SOURCE].notna().any():
        return df
    ready = [r for r in of_table(s, t) if r.joins]
    names = list(table_match._needs(s, t)) if ready else []
    extra = [rows_of(r, s.folder, names, [str(c) for c in df.columns] + names) for r in ready]
    return pd.concat([df, *extra], ignore_index=True, sort=False) if extra else df


def choose(s: Any, do: str, round_: Optional[int] = None, table: Optional[str] = None) -> Dict[str, List[Any]]:
    """L2, one change of what is computed: `only` this chip, `all`, or one chip `on` / `off`. s: the study's dict (or a
    Study). Returns both choices whole, {not_counted, tables_not_counted}: the page writes them as one Undo step. The last
    counted chip is never taken off; *Leave out* (a round whose rows did not match) is another choice, not changed here."""
    d = s if isinstance(s, dict) else studies.to_dict(s)
    left = studies.round_choice(d, "left_out")
    rounds = [r["round"] for r in d.get("history") or [] if isinstance(r, dict) and r.get("round") is not None and r["round"] not in left]
    tables = [x["id"] for x in table_match.entries(d) if x.get("as", table_match.JOIN) == table_match.JOIN]        # (one to compare has no tick)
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
