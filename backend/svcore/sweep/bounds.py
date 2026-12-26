"""A result written as a bound: "<0.05", ">900". How much it is nobody knows, but whether it meets a limit may be sure: "<0.05" is at most 0.3 whatever it
is, and is not at least 0.3. Where every limit on its column is decided so, the bound itself stands for it; else the cell stays empty. In the column of the
goal it counts for the limits just the same, and gives no rank: a combination whose goal hangs on it (`hangs`) meets the limits and is told as "below 0.05"."""
import re
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

from svcore.sweep.numbers import number

_BOUND = re.compile(r"\s*([<>\u2264\u2265]\s*=?)\s*(\S.*?)\s*")
_UP, _DOWN = ("<=", "<"), (">=", ">")


def bounds_of(col: pd.Series, at: np.ndarray, numbers: Any) -> List[List[Any]]:
    """[[row, "<" | "<=" | ">" | ">=", the bound]] of the cells at these rows that are bounds. numbers: a column's cells as numbers, as the rest of it is read."""
    got = [(int(i), m[1], m[2]) for i in at if (m := _BOUND.fullmatch(str(col.iloc[int(i)])))]
    if not got or len(got) > 100_000:
        return []
    x = numbers(pd.Series([b for *_, b in got], dtype=object)).to_numpy(dtype=float, na_value=np.nan)
    way = lambda s: ("<" if s[0] in "<\u2264" else ">") + ("=" if s[0] in "\u2264\u2265" or s.endswith("=") else "")          # noqa: E731
    return [[i, way(s), float(v)] for (i, s, _), v in zip(got, x) if np.isfinite(v)]


def stands(sign: str, x: float) -> float:
    """The number nearest to all that a bound may be: ">100" is more than 100 - over "at most 100" -, ">=100" may be 100."""
    return x if sign.endswith("=") else float(np.nextafter(x, -np.inf if sign[0] == "<" else np.inf))


def shown(sign: int, v: float) -> str:
    """As it is written: "<0.05", "\u2265100". sign: as `open_rows` has it."""
    return {-1: "<", -2: "\u2264", 1: ">", 2: "\u2265"}[sign] + number(v)


def _decided(sign: str, x: float, conds: List[Dict[str, Any]]) -> bool:
    """Every limit on it is met, or broken, by whatever the bound leaves open."""
    for c in conds:
        op, lim = c.get("op"), c.get("value")
        if op not in (*_UP, *_DOWN) or isinstance(lim, bool) or not isinstance(lim, (int, float)):
            return False
        v = stands(sign, x)
        meets = {"<=": v <= lim, "<": v < lim, ">=": v >= lim, ">": v > lim}[op]
        if meets != ((op in _UP) == (sign[0] == "<")):       # (the largest it may be meets "at most": all do; it breaks "at least": all do)
            return False
    return bool(conds)


def _counts(col: str, sign: str, x: float, q: Dict[str, Any]) -> bool:
    """This bound stands for a value in this question."""
    conds = [c for c in q.get("conditions") or [] if c.get("column") == col]
    if any(col in str(d.get("expr") or d.get("column") or "") for d in q.get("derived") or []):
        return False
    goals = {str((q.get("goal") or {}).get("column")), *(str(o.get("column")) for o in q.get("objectives") or [])}
    return _decided(sign, x, conds) if conds else col in goals


def used(attrs: Dict[str, Any], q: Dict[str, Any]) -> Dict[str, List[List[Any]]]:
    """{column: the bounds that stand for a value in this question}."""
    return {col: ok for col, xs in (attrs.get("bounds") or {}).items() if (ok := [x for x in xs if _counts(col, x[1], x[2], q)])}


def bounded(df: pd.DataFrame, q: Dict[str, Any]) -> pd.DataFrame:
    """The table with those in their places."""
    got = used(df.attrs, q)
    if not got:
        return df
    out = df.copy()
    for col, xs in got.items():
        if col not in out.columns:
            continue
        here = pd.Series({i: stands(s, x) for i, s, x in xs})
        here = here[here.index.isin(out.index)]
        here = here[out.loc[here.index, col].isna()]
        out[col] = pd.to_numeric(out[col], errors="coerce").astype(float)
        out.loc[here.index, col] = here
    out.attrs = {k: v for k, v in df.attrs.items() if k != "bounds"}          # (they are by the rows of this table: one made of it has others)
    return out


def open_rows(attrs: Dict[str, Any], q: Dict[str, Any], rows: np.ndarray) -> Dict[str, np.ndarray]:
    """{column: per row -1 (it is below what stands there), 1 (above), -2, 2 (or just that), 0 (it is what stands there)}, of the rows with these labels in the table as read."""
    fixed = {(c.get("column"), c.get("row")) for c in q.get("cells") or []}
    out = {}
    for col, xs in used(attrs, q).items():
        by = {i: (-1 if s[0] == "<" else 1) * len(s) for i, s, _ in xs if (col, i) not in fixed}
        v = np.array([by.get(r, 0) for r in rows.tolist()], np.int8) if by else np.zeros(len(rows), np.int8)
        if v.any():
            out[col] = v
    return out


def hangs(v: np.ndarray, sign: np.ndarray, set_id: np.ndarray, n_sets: int, op: str) -> np.ndarray:
    """Per set: its value over its runs (op: min, max, ...) is not known, for the bounds among them. The largest of 0.2 and "<0.05" is 0.2; of "<0.05" alone nobody knows."""
    some = np.zeros(n_sets, bool)
    some[set_id[sign != 0]] = True
    if op not in ("min", "max"):
        return some
    s = 1.0 if op == "max" else -1.0
    known = np.full(n_sets, -np.inf)
    at = (sign == 0) & np.isfinite(v)
    np.maximum.at(known, set_id[at], s * v[at])
    # (the largest: "<x" is surely not more than x; of ">x" nobody knows)
    safe = (np.sign(sign) == -s) & (s * v <= known[set_id])
    out = np.zeros(n_sets, bool)
    out[set_id[(sign != 0) & ~safe]] = True
    return out


def written(v: np.ndarray, col: np.ndarray, sign: np.ndarray, set_id: np.ndarray, op: str) -> Dict[str, str]:
    """{set: "<0.05"}: the values `v` per set, made by `op` of the runs' `col`, that are only as sure as a bound among them; the others are numbers."""
    out = {}
    for i in np.flatnonzero(hangs(col, sign, set_id, len(v), op)).tolist():
        own = {int(s) for s in sign[set_id == i] if s}
        if np.isfinite(v[i]) and op != "spread":
            out[str(i)] = shown(max(own, key=abs), float(v[i])) if len({s > 0 for s in own}) == 1 else "\u2248" + number(float(v[i]))
    return out


def words_left(attrs: Dict[str, Any], q: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """(the cells that are no numbers and say nothing here, as df.attrs["not_numbers"] has them; [{column, n, cell, row}] of the bounds that count)."""
    left, told = [], []
    for x in attrs.get("not_numbers") or []:
        by: Dict[bool, List[Dict[str, Any]]] = {True: [], False: []}
        for y in x.get("bounds") or []:
            by[_counts(x["column"], y["is"][0], y["is"][1], q)].append(y)
        if not by[True]:
            left.append(x)
            continue
        told.append({"column": x["column"], "n": len(by[True]), "cell": by[True][0]["cell"], "row": by[True][0]["row"], **({"table": x["table"]} if x.get("table") else {})})
        if x["n"] > len(by[True]):
            first = min([*({"first": y["cell"], "row": y["row"]} for y in by[False][:1]), *([x["rest"]] if x.get("rest") else [])], key=lambda y: y["row"])
            left.append({**x, **first, "n": x["n"] - len(by[True])})
    return left, told
