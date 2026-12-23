"""Rule O (docs/dev/RUN_SWEEPS_FLOW.md): rows that are in two tables. On ONE table that has each row's source, so that whoever
puts tables together (sweep/io.combine, a study's joined tables) asks the same thing.

A *combination* is the same chosen values and the same scenarios. In two sources:
* the same results (on the columns both have, not the source nor run numbers): counted once - the fuller row stays, and
  what only the other had is put in it;
* other results: `keep` - "both" (judged as the goal says), or the sources in the order they win;
* repeated inside one source: samples - nothing of it is dropped.
`keep` "apart": the sources are compared with each other, nothing is dropped, there is no choice.
`equal_once`: rows equal inside one source are counted once (they are repeats unless the user says so)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
import pandas as pd

from svcore.sweep.columns import _ID_NAME

Keep = Union[str, Sequence[str]]
BOTH, APART = "both", "apart"
OWN = {"round", "state", "matched", "per", "_file", "_source", "program_state"}
CLOSE = 1e-6                     # two numbers a file wrote and another rounded are one value; more is another result
TEXTS = {
    "double_both": "{n} combinations are in both files: {same} with the same results, {other} with others.",
    "double_many": "{n} combinations are in more than one file: {same} with the same results, {other} with others.",
    "double_repeats": "{n} combinations are in more than one file and repeat inside one: all their rows are kept.",
    "double_inside": "{rows} rows appear twice in {name}: counted as repeats.",
    "double_inside_once": "{rows} rows appear twice in {name}: counted once.",
}


def said(code: str, **args: Any) -> Dict[str, Any]:
    return {"code": code, "args": args, "text": TEXTS[code].format(**args)}


def _ids(df: pd.DataFrame, cols: Sequence[str]) -> np.ndarray:
    """One number per different combination of the columns (1.8 * 1000 is 1800; an empty cell is a value of its own)."""
    out = np.zeros(len(df), dtype=np.int64)
    for c in cols:
        code, uniq = pd.factorize(df[c], use_na_sentinel=True)
        num = pd.to_numeric(pd.Series(uniq, dtype=object), errors="coerce")
        names = [f"{x + 0.0:.9g}" if x == x else str(u).strip() for x, u in zip(num, uniq)]
        same = pd.factorize(np.asarray(names, dtype=object))[0] if names else np.zeros(0, dtype=np.int64)
        at = np.where(code < 0, -1, same[code] if len(same) else -1) + 1
        out = pd.factorize(out * (int(at.max()) + 1 if len(at) else 1) + at)[0].astype(np.int64)
    return out


def _numbers(cols: Sequence[Any], source: str) -> List[str]:
    """The columns that say which run or which file, not what came out of it."""
    return [c for c in cols if c == source or str(c).lower() in OWN or str(c).startswith("program_run") or _ID_NAME.search(str(c))]


def resolve(df: pd.DataFrame, source: str, keys: Sequence[str], keep: Keep = BOTH, equal_once: bool = False
            ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """The table with its double rows counted as said, and what there is to say: {both, same, other, repeats, inside:
    [{name, rows}], keep, choices, said: [{code, args, text}]}. `both` counts combinations; `choices` (the sources that
    can be kept) only while some have other results. The rows left keep their order and their index."""
    keys = [k for k in dict.fromkeys(keys) if k in df.columns and k != source]
    facts: Dict[str, Any] = {"both": 0, "same": 0, "other": 0, "repeats": 0, "inside": [], "keep": keep if isinstance(keep, str) else list(keep), "choices": [], "said": []}
    if not keys or not len(df):
        return df, facts
    src, names = pd.factorize(df[source].astype(object).where(df[source].notna(), "").astype(str))
    ids = set(_numbers(list(df.columns), source)) - set(keys)
    values = [c for c in df.columns if c not in ids and c not in keys]
    combo = _ids(df, keys)
    # inside one source: rows equal in everything but their run's number
    twice = pd.DataFrame({"s": src, "c": combo, "v": _ids(df, values)}).duplicated().to_numpy()
    for i, n in enumerate(names):
        rows = int((twice & (src == i)).sum())
        if rows:
            facts["inside"].append({"name": str(n), "rows": rows})
            facts["said"].append(said("double_inside_once" if equal_once else "double_inside", rows=rows, name=str(n)))
    if equal_once and twice.any():
        df, src, combo = df.loc[~twice], src[~twice], combo[~twice]
    if len(names) < 2:
        return df, facts
    n = int(combo.max()) + 1
    count = np.zeros((n, len(names)), dtype=np.int64)
    np.add.at(count, (combo, src), 1)
    many = (count > 0).sum(axis=1) > 1
    alone = many & (count.max(axis=1) == 1)
    repeats = int((many & ~alone).sum())
    at = np.full((n, len(names)), -1, dtype=np.int64)             # each combination's row in each source
    one = np.flatnonzero(alone[combo])
    at[combo[one], src[one]] = one
    at = at[alone]
    rank = np.tile(np.arange(len(names)), (len(at), 1))
    order = [] if isinstance(keep, str) else [str(x) for x in keep]
    if order:                                                     # the sources not named come after, as they are
        place = {x: i for i, x in enumerate(order)}
        rank = np.tile([place.get(str(x), len(order) + i) for i, x in enumerate(names)], (len(at), 1))
    cols = {c: _array(df[c]) for c in values}
    full = np.zeros(len(df), dtype=np.int64)
    for a in cols.values():
        full += ~pd.isna(a)
    gone: List[np.ndarray] = []
    filled: Dict[str, bool] = {}
    for j in range(1, len(names)):
        for i in range(j):
            w = np.flatnonzero((at[:, i] >= 0) & (at[:, j] >= 0))
            if not len(w):
                continue
            ri, rj = at[w, i], at[w, j]
            same = np.ones(len(w), dtype=bool)
            for a in cols.values():
                same &= _equal(a[ri], a[rj])
            w, ri, rj = w[same], ri[same], rj[same]
            if not len(w):
                continue
            swap = full[rj] > full[ri]
            stay, go = np.where(swap, rj, ri), np.where(swap, ri, rj)
            if keep != APART:
                for c, a in cols.items():
                    put = pd.isna(a[stay]) & ~pd.isna(a[go])
                    if put.any():
                        a[stay[put]] = a[go[put]]
                        filled[c] = True
                        full[stay[put]] += 1
            at[w, i], at[w, j] = stay, -1
            rank[w, i] = np.minimum(rank[w, i], rank[w, j])       # it stands for both sources
            gone.append(go)
    left = (at >= 0).sum(axis=1)
    facts.update(both=int(many.sum()), same=int((left == 1).sum()), other=int((left > 1).sum()), repeats=repeats)
    if len(at):
        facts["said"].insert(0, said("double_both" if len(names) == 2 else "double_many", n=len(at), same=facts["same"], other=facts["other"]))
    if repeats:
        facts["said"].insert(1 if len(at) else 0, said("double_repeats", n=repeats))
    if keep == APART:
        return df, facts
    if facts["other"]:
        facts["choices"] = [str(x) for x in names]
        if order:
            r = np.where(at >= 0, rank, len(names) + len(order) + 1)
            lose = (at >= 0) & (np.arange(len(names)) != r.argmin(axis=1)[:, None]) & (left > 1)[:, None]
            gone.append(at[lose])
    if not gone:
        return df, facts
    out = df.assign(**{c: pd.Series(cols[c], index=df.index) for c in filled}) if filled else df
    off = np.zeros(len(df), dtype=bool)
    off[np.concatenate(gone)] = True
    return out.loc[~off], facts


def _array(s: pd.Series) -> np.ndarray:
    if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
        return s.to_numpy(dtype=float, na_value=np.nan).copy()
    return s.to_numpy(dtype=object).copy()


def _equal(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Cell by cell; one that only one of them has is no difference."""
    lack = pd.isna(a) | pd.isna(b)
    if a.dtype == object:
        x, y = pd.to_numeric(pd.Series(a), errors="coerce").to_numpy(float), pd.to_numeric(pd.Series(b), errors="coerce").to_numpy(float)
        text = np.fromiter((str(p).strip() == str(q).strip() for p, q in zip(a, b)), dtype=bool, count=len(a))
        return lack | text | _near(x, y)
    return lack | _near(a, b)


def _near(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    with np.errstate(invalid="ignore"):
        return (a == b) | (np.abs(a - b) <= CLOSE * np.maximum(np.abs(a), np.abs(b)))


def keys_of(df: pd.DataFrame, source: Optional[str] = None) -> List[str]:
    """The chosen values and the scenarios of a table nobody described: by the one role guess (sweep/columns.py)."""
    from svcore.sweep.columns import describe
    return [c["name"] for c in describe(df) if c["role"] in ("param", "hold") and c["name"] != source]
