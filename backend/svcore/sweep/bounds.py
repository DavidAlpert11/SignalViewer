"""A result written as a bound: "<0.05", ">900". How much it is nobody knows - no goal is judged by it - but whether it meets a limit may be sure: "<0.05" is
at most 0.3 whatever it is, and is not at least 0.3. Where every limit on its column is decided so, the bound itself stands for it; else the cell stays empty."""
import re
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

_BOUND = re.compile(r"\s*([<>\u2264\u2265])\s*=?\s*(\S.*?)\s*")
_UP, _DOWN = ("<=", "<"), (">=", ">")


def bounds_of(col: pd.Series, at: np.ndarray, numbers: Any) -> List[List[Any]]:
    """[[row, "<" | ">", the bound]] of the cells at these rows that are bounds. numbers: a column's cells as numbers, as the rest of it is read."""
    got = [(int(i), m[1], m[2]) for i in at if (m := _BOUND.fullmatch(str(col.iloc[int(i)])))]
    if not got or len(got) > 100_000:
        return []
    x = numbers(pd.Series([b for *_, b in got], dtype=object)).to_numpy(dtype=float, na_value=np.nan)
    return [[i, "<" if s in "<\u2264" else ">", float(v)] for (i, s, _), v in zip(got, x) if np.isfinite(v)]


def _decided(sign: str, x: float, conds: List[Dict[str, Any]]) -> bool:
    """Every limit on it is met, or broken, by whatever the bound leaves open."""
    for c in conds:
        op, lim = c.get("op"), c.get("value")
        if op not in (*_UP, *_DOWN) or isinstance(lim, bool) or not isinstance(lim, (int, float)):
            return False
        if sign == "<" and not (x <= lim if op != ">=" else x < lim) or sign == ">" and not (x >= lim if op != "<=" else x > lim):
            return False
    return bool(conds)


def used(attrs: Dict[str, Any], q: Dict[str, Any]) -> Dict[str, List[List[Any]]]:
    """{column: the bounds that stand for a value in this question}."""
    if not attrs.get("bounds"):
        return {}
    out = {}
    goals = {str((q.get("goal") or {}).get("column")), *(str(o.get("column")) for o in q.get("objectives") or [])}
    for col, xs in attrs["bounds"].items():
        conds = [c for c in q.get("conditions") or [] if c.get("column") == col]
        if col in goals or any(col in str(d.get("expr") or d.get("column") or "") for d in q.get("derived") or []):
            continue
        if ok := [x for x in xs if _decided(x[1], x[2], conds)]:
            out[col] = ok
    return out


def bounded(df: pd.DataFrame, q: Dict[str, Any]) -> pd.DataFrame:
    """The table with those in their places."""
    got = used(df.attrs, q)
    if not got:
        return df
    out = df.copy()
    for col, xs in got.items():
        if col not in out.columns:
            continue
        here = pd.Series({i: x for i, _, x in xs})
        here = here[here.index.isin(out.index)]
        here = here[out.loc[here.index, col].isna()]
        out[col] = pd.to_numeric(out[col], errors="coerce").astype(float)
        out.loc[here.index, col] = here
    out.attrs = {k: v for k, v in df.attrs.items() if k != "bounds"}          # (they are by the rows of this table: one made of it has others)
    return out


def words_left(attrs: Dict[str, Any], q: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """(the cells that are no numbers and say nothing here, as df.attrs["not_numbers"] has them; [{column, n, cell}] of the bounds that count)."""
    got = used(attrs, q)
    if not got:
        return list(attrs.get("not_numbers") or []), []
    left, told, left_of = [], [], {c: len(v) for c, v in got.items()}
    for x in attrs.get("not_numbers") or []:
        n = min(x["n"], left_of.get(x["column"], 0)) if x.get("bound") else 0          # (of several tables: each its own first)
        left_of[x["column"]] = left_of.get(x["column"], 0) - n
        if n:
            told.append({"column": x["column"], "n": n, "cell": x["bound"]["cell"], "row": x["bound"]["row"]})
        if x["n"] > n:
            left.append({**x, **(x.get("rest") or {}), "n": x["n"] - n} if n else x)
    return left, told
