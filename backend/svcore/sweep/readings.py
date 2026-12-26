"""Where a table can be read in two ways: the one taken, and the other - asked, never chosen in silence. A question is
{code, args, options: [{...a recipe's `read`}, ...], now: which of them is taken until somebody answers}; an answer is kept with the table (its recipe's
`read`), and then nothing is asked. What is certain is no question: it is said with the rest of how the file was read (svcore/sweep/noticed.py)."""
import re
import unicodedata
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from svcore.number_text import all_names, bare, decimal_commas, decimal_points, ungrouped
from svcore.sweep.layout import text_columns

SAMPLE = 3
LABELS_MAX = 400             # more different words than this are names, not labels
ROWS_MAX = 200_000           # the questions about a whole table are for tables a person made
_CODE = re.compile(r"-?9{3,}")
_NINES = (999., 9999., 99999., 999999.)


# ------------------------------------------------------------------ 1.357 and 1,357

_ONE_POINT = re.compile(r"[-+\u2212]?[1-9]\d{0,2}\.\d{3}")
_ONE_COMMA = re.compile(r"[-+\u2212]?[1-9]\d{0,2},\d{3}")
_GROUPS = {".": re.compile(r"[-+\u2212]?[1-9]\d{0,2}(?:(?:\.\d{3})+,\d+|(?:\.\d{3}){2,})"), ",": re.compile(r"[-+\u2212]?[1-9]\d{0,2}(?:(?:,\d{3})+\.\d+|(?:,\d{3}){2,})")}


def _texts(col: pd.Series) -> pd.Series:
    return pd.Series(col.cat.categories, dtype=object) if isinstance(col.dtype, pd.CategoricalDtype) else pd.Series(col.dropna().unique(), dtype=object)


def _two_ways(cells: Sequence[str], mark: str, ask: str) -> Dict[str, Any]:
    """A column's own cells read with `mark` as the decimal mark, and with it between thousands."""
    hit = [c for c in cells if mark in c][:SAMPLE - 1]
    show = [*[c for c in cells if mark not in c][:1], *hit]
    return {"cells": show, "thousands": [c.replace(mark, "") for c in show], "decimals": [c.replace(mark, ".") for c in show], "mark": ask}


def marks(df: pd.DataFrame, comma: bool, quoted: bool, asked: bool, names: Sequence[str] = (), sheet: bool = False, given: Optional[Dict[str, str]] = None,
          each: bool = False) -> Tuple[Optional[str], Dict[int, str], List[Dict[str, Any]]]:
    """(the file's decimal mark, when the cells say another than was thought; {a column's place: its own mark}; the questions). comma: the file is read with
    decimal commas so far. Thousands and a fraction cannot be told apart in "1.357" alone; another cell of the file (1.234,5) settles it, the other mark
    elsewhere, or a plain 978 beside it, only points one way. sheet: of an Excel sheet, whose numbers are numbers already - only its words have marks. A
    column with thousands on one side and with a unit's fractions on the other jumps by 1000.
    A question names every column it is about, and its answer is theirs alone: `given`, {column: its mark}. each: they are not all alike - asked one by one.
    What is given changes nothing of how the other columns are read."""
    def called(i: int) -> str:
        return names[i] if i < len(names) and names[i] else str(df.columns[i])
    given = given or {}
    own = {i: m for i in range(df.shape[1]) if (m := given.get(called(i))) in (",", ".")}
    if asked:
        return None, own, []
    point: Dict[int, List[str]] = {}                      # by their places: two columns may have one name
    commas: Dict[int, List[str]] = {}
    sure_comma, sure_point = comma, False
    whole: Dict[int, bool] = {}
    at = set(text_columns(df))
    for i in range(df.shape[1]):
        col = df.iloc[:, i]
        if i not in at:
            if pd.api.types.is_float_dtype(col) and not sheet:
                v = col.to_numpy(dtype=float, na_value=np.nan)
                v = v[np.isfinite(v)]
                if len(v) and bool((np.mod(v, 1) != 0).any()):
                    if comma or not (x := _jumps(v)):
                        sure_point = True
                    else:
                        point[i] = x
                        whole[i] = True
            continue
        kinds = _texts(col)
        if sheet:
            kinds = pd.Series([x for x in kinds if isinstance(x, str)], dtype=object)
        if all_names(kinds):
            continue
        t = bare(kinds).astype(object)
        if t.empty:
            continue
        if any(t.str.fullmatch(p).any() for p in _GROUPS.values()):
            return None, own, []                          # (1.234,5 or 1,234.5: which is which is written)
        a, b = t[t.str.fullmatch(_ONE_POINT)], t[t.str.fullmatch(_ONE_COMMA)]
        sure_comma |= (own_comma := decimal_commas(kinds))
        sure_point |= (own_point := decimal_points(kinds))
        near = bool(t.str.fullmatch(r"[1-9]\d\d").any())
        if len(a) and not own_point and not ungrouped(t, len(a)):
            point[i], whole[i] = _sample(t), near
        if len(b) and not own_comma and not ungrouped(t, len(b)):
            commas[i], whole[i] = _sample(t), near

    def ask(cols: Dict[int, List[str]], mark: str, now: int) -> List[Dict[str, Any]]:
        """options: with the mark between thousands, as the decimal mark, and - of several columns - one by one. now: the first or the second."""
        left = [c for c in cols if c not in own]
        ways = [m for m in (",", ".") if m != mark] + [mark]
        out = []
        for group in ([[c] for c in left] if each else [left] if left else []):
            show = [_two_ways(cols[c], mark, mark) for c in group] if len(group) == 1 else [_two_ways([x for x in cols[c] if mark in x][:1], mark, mark) for c in group]
            args = {k: [y for x in show for y in x[k]] for k in ("cells", "thousands", "decimals")}
            out.append({"code": "q_mark", "args": {"column": ", ".join(called(c) for c in group), "columns": [called(c) for c in group], **args, "mark": mark},
                        "options": [*({"marks": {called(c): m for c in group}} for m in ways), *([{"each": True}] if len(group) > 1 else [])], "now": now})
        return out

    both = commas                                         # (also where 0,5 says that the comma is the file's decimal mark: "1,000" rpm beside it may still be a thousand)
    if point and (sure_comma or any(whole[c] for c in point)):
        # (a comma that is surely the decimal mark is the whole file's; else only what jumps is read otherwise, and no other column)
        group = {c: x for c, x in point.items() if sure_comma or whole[c]}
        return "," if sure_comma and not comma else None, {**({} if sure_comma else {c: "," for c in [*group, *both]}), **own}, [*ask(group, ".", 0), *ask(both, ",", 1)]
    group = both
    if group:
        tho = not sure_comma and (quoted or sure_point or any(whole[c] for c in group))
        return ("." if tho else ",") if comma is tho else None, own, ask(group, ",", 0 if tho else 1)
    return "," if sheet and sure_comma and not sure_point else None, own, []


_NUM = re.compile(r"(?<![\w.,])\d[\d.,]*\d|(?<![\w.,])\d")


def with_mark(col: pd.Series, mark: str) -> pd.Series:
    """The cells of a column as they are written, their numbers with this decimal mark: 1,000 is 1000 or 1.0000 - written so that nothing takes it for the other
    (four decimals are never thousands)."""
    def one(m: "re.Match[str]") -> str:
        x, other = m[0], "." if mark == "," else ","
        if other in x and mark not in x and not re.fullmatch(rf"\d{{1,3}}(?:{re.escape(other)}\d{{3}})+", x):
            return x.replace(other, ".") if x.count(other) == 1 else x          # ("<0.5" among 1,357: no thousands stand so)
        x = x.replace(other, "").replace(",", ".")
        return x + "0" * max(0, 4 - len(x.split(".")[1])) if x.count(".") == 1 else x
    return col.map(lambda x: _NUM.sub(one, x) if isinstance(x, str) else x).astype(object)


def _sample(t: pd.Series) -> List[str]:
    return [str(x) for x in [*t[t.str.fullmatch(r"\d+")].head(1), *t[t.str.contains(r"[.,]", regex=True)].head(SAMPLE - 1)]]


def _jumps(v: np.ndarray) -> List[str]:
    """978, 1.157, 1.357: whole numbers of three digits beside small ones with three decimals, and nothing between - as they were written; [] of others."""
    v = v[~np.isin(np.abs(v), _NINES)]                    # (-999 is no measure of the others)
    huge = np.abs(v) > 999
    if 0 < huge.sum() <= max(1, .1 * len(v)) and np.all(np.mod(v[huge], 1) == 0):          # (a limit above the runs, a sum under them: written as it came)
        v = v[~huge]
    big = v[(np.mod(v, 1) == 0) & (np.abs(v) >= 100)]
    small = v[~((np.mod(v, 1) == 0) & (np.abs(v) >= 100))]
    if not len(big) or not len(small) or np.abs(big).max() > 999 or np.abs(small).min() < 1 or np.abs(small).max() >= 1000:
        return []
    k = np.round(small * 1000)
    if not np.allclose(k, small * 1000, atol=1e-6) or (np.mod(k, 10) != 0).mean() < .5 or np.median(np.abs(small)) * 30 > np.median(np.abs(big)):
        return []
    return [f"{big[0]:.0f}", *[f"{x:.3f}" for x in small[:SAMPLE - 1]]]


# ------------------------------------------------------------------ PID, "PID ", pid

def _plain(x: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", x)).strip()


def _key(x: str) -> str:
    return _plain(x).rstrip(". ").casefold()


def _shown(x: str) -> str:
    """With its spaces seen."""
    return x.replace(" ", "\u2423") if x != x.strip() else x


def join_labels(df: pd.DataFrame, join: Optional[bool], but: Sequence[str] = ()) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Words that differ only by spaces at the ends, by case or by a dot after them are one label, written as most of its cells are (in place): ([{column,
    n: spellings, to, was}], the questions). Spaces are nobody's meaning; "a" and "A", each run with everything the other was, may be two things: asked."""
    from svcore.sweep.columns import _looks_like_paths
    done: List[Dict[str, Any]] = []
    asks: List[Dict[str, Any]] = []
    if join is False or not len(df):
        return done, asks
    for i in text_columns(df):
        col = df.iloc[:, i]
        kinds = [x for x in _texts(col) if isinstance(x, str) and x.strip()]
        if str(df.columns[i]) in but or not 1 < len(kinds) <= LABELS_MAX or len({_key(x) for x in kinds}) == len(kinds) or _looks_like_paths(pd.Series(kinds)):
            continue
        n = col.value_counts()
        groups: Dict[str, List[str]] = {}
        for x in kinds:
            groups.setdefault(_key(x), []).append(x)
        to: Dict[str, str] = {}
        said: List[Tuple[str, str]] = []
        for xs in groups.values():
            if len(xs) < 2:
                continue
            best = _plain(max(xs, key=lambda x: (int(n[x]), x == _plain(x), x)))
            two = [x for x in xs if _plain(x) != best]
            if two and join is None and _each_with_all(df, i, xs):
                asks.append({"code": "q_labels", "args": {"column": str(df.columns[i]), "a": best, "b": _plain(two[0])}, "options": [{"join": True}, {"join": False}], "now": 1})
                xs = [x for x in xs if _plain(x) == best]
            to.update({x: best for x in xs if x != best})
            said += [(best, x) for x in xs if x != best]
        if to:
            df.isetitem(i, col.astype(object).map(lambda x, t=to: t.get(x, x) if isinstance(x, str) else x))
            done.append({"column": str(df.columns[i]), "n": len(said) + 1, "to": said[0][0], "was": _shown(said[0][1])})
    return done, asks


def _each_with_all(df: pd.DataFrame, i: int, xs: List[str]) -> bool:
    """Every spelling was run with the same values of the other inputs: as two choices are."""
    others = _inputs(df, {i})
    if not others:
        return False
    by: Dict[str, List[Any]] = {}
    plain = df.iloc[:, i].map(lambda x: _plain(x) if isinstance(x, str) else x)
    for x in {_plain(x) for x in xs}:
        by[x] = sorted(_rows(df.iloc[(plain == x).to_numpy(), others]))
    first = next(iter(by.values()))
    return len(by) > 1 and len(set(first)) > 1 and all(v == first for v in by.values())


def _rows(d: pd.DataFrame) -> List[str]:
    return ["\u241f".join(map(str, r)) for r in d.itertuples(index=False, name=None)]


def _inputs(df: pd.DataFrame, but: Any = ()) -> List[int]:
    """The columns that sit on a few values which repeat, by the data alone; not one that says passed or failed."""
    from svcore.sweep.columns import _VERDICTS, _are_dates, _looks_like_paths
    n, out = len(df), []
    texts = set(text_columns(df))
    for i in range(df.shape[1]):
        s = df.iloc[:, i]
        if i in but or s.isna().mean() > .1:
            continue
        k = s.nunique()
        if k <= 4 and all(str(x).strip().lower() in _VERDICTS for x in s.dropna().unique()):
            continue
        if i in texts and (_are_dates(s) or _looks_like_paths(s)):
            continue
        if 1 < k <= max(2, n // 2) and not (pd.api.types.is_float_dtype(s) and k > .34 * n and not np.all(np.mod(s.dropna() * 10, 1) == 0)):
            out.append(i)
    return out


# ------------------------------------------------------------------ -999

def codes(df: pd.DataFrame, missing: Optional[Sequence[float]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, np.ndarray]]:
    """A number that stands for "not measured": the same one more than once, far from all the others of a column of results (-999, 9999; 1e6). Those of nines
    are read as empty (in place), any other as the number it is, and both are asked: ([{column, value, n, row}], the questions, {column: the rows})."""
    done: List[Dict[str, Any]] = []
    asks: List[Dict[str, Any]] = []
    rows: Dict[str, np.ndarray] = {}
    if missing is None and len(df) > ROWS_MAX:
        return done, asks, rows
    told = None if missing is None else {float(x) for x in missing}
    found: List[Tuple[int, float, bool]] = []
    for i in range(df.shape[1]):
        s = df.iloc[:, i]
        if not pd.api.types.is_numeric_dtype(s) or pd.api.types.is_bool_dtype(s):
            continue
        v = s.to_numpy(dtype=float, na_value=np.nan)
        if told is not None:
            found += [(i, x, True) for x in told if (v == x).any()]
            continue
        ok = v[np.isfinite(v)]
        kinds, n = np.unique(ok, return_counts=True)
        if len(kinds) < 2:
            continue
        for x in dict.fromkeys([kinds[0], kinds[-1], *(x for x in kinds if abs(x) in _NINES)]):
            k, rest = int(n[kinds == x][0]), kinds[kinds != x]
            nines = bool(_CODE.fullmatch(f"{x:.12g}"))
            if len(rest) < (1 if nines and x < 0 else 4):
                continue
            away = rest.min() - x if x < rest.min() else x - rest.max()              # (below zero: it stands among them)
            far = away > 10 * (rest.max() - rest.min()) and away > 5 * np.abs(rest).max()
            alone = nines and (x < 0 or k >= 3 and k > 2 * int(n[kinds != x].max()))                 # (-999, whatever the others are; 9999 again and again)
            if (k >= 2 and far or nines and (far or alone)) and (nines and x < 0 or k <= .4 * len(ok)) and (nines and x < 0 or len(rest) >= .5 * (len(ok) - k)):
                found.append((i, float(x), nines))
    values = sorted({x for _, x, _ in found})
    for i, x, nines in found:
        c = str(df.columns[i])
        hit = df.iloc[:, i].to_numpy(dtype=float, na_value=np.nan) == x
        if told is None:
            others = [y for y in values if y != x and any(z == y and w for _, z, w in found)]
            asks.append({"code": "q_code", "args": {"column": c, "value": x, "k": int(hit.sum())}, "options": [{"missing": sorted({x, *others})}, {"missing": others}], "now": 0 if nines else 1})
        if nines:
            df.isetitem(i, df.iloc[:, i].astype(float).mask(hit))
            rows[c] = np.flatnonzero(hit)
            done.append({"column": c, "value": x, "n": int(hit.sum()), "at": int(rows[c][0])})
    return done, list({a["args"]["value"]: a for a in reversed(asks)}.values())[::-1], rows


# ------------------------------------------------------------------ Config 1 above its rows

BLOCK = "Block"


def blocks(df: pd.DataFrame, labels: Sequence[Optional[str]], chosen: Optional[bool]) -> Tuple[pd.DataFrame, List[Dict[str, Any]], bool]:
    """A line alone above each block of rows says what they are of: when every block has the same combinations, without it they would be repeats of one another -
    a column of its own then, and asked. labels: of each row (None: above the first)."""
    kinds = [x for x in dict.fromkeys(labels) if x]
    if chosen is False or len(kinds) < 2:
        return df, [], False
    s = pd.Series(labels, dtype=object)
    if chosen is None:
        ins = _inputs(df)
        same = {k: tuple(sorted(_rows(df.iloc[(s == k).to_numpy(), ins]))) for k in kinds} if ins else {}
        if not same or len(set(same.values())) > 1:
            return df, [], False
    name = BLOCK
    while name in df.columns:
        name += "_"
    out = df.copy()
    out.insert(0, name, s.to_numpy())
    out.attrs = df.attrs
    return out, [] if chosen else [{"code": "q_blocks", "args": {"column": name, "first": kinds[0], "k": len(kinds)}, "options": [{"blocks": True}, {"blocks": False}], "now": 0}], True


# ------------------------------------------------------------------ the grid

def _similar(x: str) -> str:
    return re.sub(r"[\W_]+", "", _key(x)) or x


def _all_similar(df: pd.DataFrame) -> pd.DataFrame:
    from svcore.sweep.columns import _are_dates
    out = df.copy()
    for i in text_columns(df):
        if df.iloc[:, i].nunique() <= LABELS_MAX and not _are_dates(df.iloc[:, i]):
            out.isetitem(i, df.iloc[:, i].astype(object).map(lambda x: _similar(x) if isinstance(x, str) else x))
    return out


def grid(df: pd.DataFrame, join: Optional[bool]) -> List[Dict[str, Any]]:
    """The tables people test are mostly full: every value of an input with every value of the others. One that is not, and would be if two spellings were one
    label (P-10, P10), is asked about."""
    if join is not None or not 4 <= len(df) <= ROWS_MAX:
        return []
    ins = _inputs(_all_similar(df))
    texts = [i for i in ins if i in text_columns(df)]
    if len(ins) < 2 or not texts or _is_full(d := df.iloc[:, ins].astype(str)):
        return []
    for i in texts:
        c, j = df.columns[i], ins.index(i)
        kinds = [x for x in _texts(df.iloc[:, i]) if isinstance(x, str)]
        by: Dict[str, List[str]] = {}
        for x in kinds:
            by.setdefault(_similar(x), []).append(x)
        two = next((v for v in by.values() if len(v) > 1), None)
        if not two:
            continue
        e = d.copy()
        e.isetitem(j, d.iloc[:, j].map(_similar))
        if _is_full(e):
            n = df.iloc[:, i].value_counts()
            two.sort(key=lambda x: (-int(n[x]), -len(x)))
            return [{"code": "q_similar", "args": {"column": str(c), "a": two[0], "b": two[1]}, "options": [{"join": True, "similar": True}, {"join": True, "similar": False}], "now": 1}]
    return []


def join_similar(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """... told that they are one."""
    done = []
    for i in [i for i in _inputs(_all_similar(df)) if i in text_columns(df)]:
        n = df.iloc[:, i].value_counts()
        by: Dict[str, List[str]] = {}
        for _, _, x in sorted((-int(k), -len(str(x)), str(x)) for x, k in n.items()):
            by.setdefault(_similar(str(x)), []).append(x)
        to = {x: v[0] for v in by.values() for x in v[1:]}
        if to:
            df.isetitem(i, df.iloc[:, i].astype(object).map(lambda x, t=to: t.get(x, x)))
            a = next(iter(to))
            done.append({"column": str(df.columns[i]), "n": len(to) + 1, "to": to[a], "was": a})
    return done


def _is_full(d: pd.DataFrame) -> bool:
    k = 1
    for j in range(d.shape[1]):
        k *= d.iloc[:, j].nunique()
    return k > 1 and len(d.drop_duplicates()) == k
