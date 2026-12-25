"""Where the table is in a file a person or a supplier made: the line of the names (a title and blank lines may stand above it), the line of the
units under it, the total or the mean at the bottom, and cells left blank because they are the same as above. Each only on evidence, and each is
said with its row (df.attrs["layout"], svcore/sweep/noticed.py); the line of the names may also be chosen by hand (`header`)."""
import re
from collections import Counter
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

LOOK = 60                    # lines looked at for the names
NARROW = .6                  # a line above the names has fewer filled cells than this share of theirs, or fewer cells

# a cell that says nothing was measured: in a column of numbers it is told, and is no reason to take the column for words
NO_VALUE = {"n/a", "na", "null", "none", "-", "--", "\u2013", "\u2014", "?", "#n/a", "nil", "missing", "no data"}
_NUMBER = re.compile(r"[-+\u2212]?(?:\d[\d.,\u00a0\u202f' ]*|\.\d+)(?:[eE][-+]?\d+)?\s*(?:%|\u2030|\u00b0[CF]?)?")
_UNITS = set("""mm cm dm m km µm μm um nm in ft yd mil kg g mg µg t lb lbs oz n kn mn nm knm pa hpa kpa mpa gpa bar mbar psi v mv kv a ma µa ua ah mah w mw kw wh kwh
 s sec ms µs us min h hr hrs day days hz khz mhz ghz rpm °c c k °f f ° deg rad mrad % ‰ rh rel l ml µl gal db ohm kohm mohm ω kω mω j kj mj cal t gauss
 m/s km/h cycles cycle pcs pc ppm ppb lux cd n/a usd eur ils nis $ € ₪ מ"מ ס"מ מטר מ' ק"ג גרם שניות שנ' דקות מעלות אחוז אחוזים וולט אמפר ואט""".split())
_PLACE = {"no", "no.", "nr", "nr.", "#", "unit", "units", "unit:", "units:", "-", "\u2013", "text", "name", "id", "יחידות", "יח'", "מס'"}
_TOTAL = re.compile(r"\s*(?:(?:grand|sub)[ -]?)?(?:totals?|sum|mean|averages?|avg|median|mittelwert|durchschnitt|summe|gesamt|moyenne|somme|media|promedio|\u0438\u0442\u043e\u0433\u043e|\u0441\u0440\u0435\u0434\u043d\u0435\u0435|min(?:imum)?|max(?:imum)?|st\.? ?d(?:ev)?\.?|std\.? ?dev(?:iation)?|std|count|summary|"
                    r"\u05e1\u05d4[\"\u05f4\u2033]\u05db|\u05e1\u05da \u05d4\u05db\u05dc|\u05e1\u05da \u05d4\u05db\u05d5\u05dc|\u05de\u05de\u05d5\u05e6\u05e2|\u05e1\u05d9\u05db\u05d5\u05dd|\u05d7\u05e6\u05d9\u05d5\u05df|\u05de\u05d9\u05e0\u05d9\u05de\u05d5\u05dd|\u05de\u05e7\u05e1\u05d9\u05de\u05d5\u05dd)"
                    r"(?![\w\"]).{0,40}", re.I)


def is_number(c: str) -> bool:
    return bool(_NUMBER.fullmatch(c.strip()))


def is_unit(c: str) -> bool:
    """mm, [mm], (N/mm), % RH, m/s², l/min."""
    t = c.strip().strip("[](){}").strip().lower()
    if not t or len(t) > 16:
        return False
    parts = [re.sub(r"[\d²³^⁻¹-]+$", "", x) for x in re.split(r"[/·*\s]+", t) if x]
    return t in _UNITS or bool(parts) and all(x in _UNITS or not x for x in parts) and any(parts)


def names_at(rows: Sequence[Sequence[str]], forced: Optional[int] = None) -> Tuple[int, Optional[int]]:
    """(which line has the names, which has the units: None) of a table's first lines, each as its cells. The first line that is not empty has the
    names, as ever - unless it and all down to a later line are narrower than that line, and that one is all words with numbers beginning under it."""
    lines = [[str(c).strip() for c in r] for r in rows]
    filled = [sum(bool(c) for c in r) for r in lines]
    first = next((i for i, n in enumerate(filled) if n), 0)
    at = first if forced is None else forced

    def words(i: int) -> bool:
        return filled[i] >= 2 and not any(is_number(c) for c in lines[i] if c)

    def below(i: int, j: int, skip: int = 0) -> Optional[str]:
        """the first filled cell under line i in column j"""
        return next((r[j] for r in lines[i + 1 + skip:] if j < len(r) and r[j]), None)

    def numbers_under(i: int, skip: int = 0) -> List[int]:
        return [j for j, c in enumerate(lines[i]) if c and (x := below(i, j, skip)) is not None and is_number(x)]
    if forced is None:
        for i in range(first, len(lines)):
            if not words(i):
                continue
            if i == first:
                if numbers_under(i) or numbers_under(i, 1):
                    break
                continue
            above = [k for k in range(first, i) if filled[k]]
            width = len([c for c in lines[i] if c])
            if all(filled[k] < NARROW * width or _long(lines[k]) < _long(lines[i]) for k in above) and (numbers_under(i) or numbers_under(i, 1)):
                at = i
                break
    if at >= len(lines):
        return at, None
    under = next((i for i in range(at + 1, len(lines)) if filled[i]), None)
    if under is None or any(is_number(c) for c in lines[under] if c):
        return at, None
    num = [j for j in range(len(lines[at])) if any(j < len(r) and r[j] and is_number(r[j]) for r in lines[under + 1:])]       # (its first result may be "n/a")
    cells = [lines[under][j] if j < len(lines[under]) else "" for j in num]
    others = [c for j, c in enumerate(lines[under]) if c and j not in num]
    if any(is_unit(c) for c in cells) and all(not c or is_unit(c) or c.lower() in _PLACE for c in cells) and sum(is_unit(c) or c.lower() in _PLACE for c in others) * 2 >= len(others):
        return at, under
    return at, None


def no_names(rows: Sequence[Sequence[str]], at: int) -> bool:
    """The line that should have the names is a run already: every cell of it a number, and numbers under each."""
    cells = [(j, str(c).strip()) for j, c in enumerate(rows[at])] if at < len(rows) else []
    full = [(j, c) for j, c in cells if c]
    under = next((r for r in rows[at + 1:] if any(str(c).strip() for c in r)), [])
    return len(full) >= 2 and all(is_number(c) for _, c in full) and all(j < len(under) and is_number(str(under[j])) for j, _ in full) and not _a_scale([c for _, c in full])


def _a_scale(cells: Sequence[str]) -> bool:
    """2019, 2020, 2021: whole numbers one step apart are names; 1, 10, 11.5 are a run."""
    if not all(re.fullmatch(r"-?\d+", c) for c in cells):
        return False
    steps = {int(b) - int(a) for a, b in zip(cells, cells[1:])}
    return len(steps) == 1 and 0 not in steps


def _long(r: Sequence[str]) -> int:
    return max((i + 1 for i, c in enumerate(r) if c), default=0)


_NO_RESULT = re.compile(r"\s*(?:[<>\u2264\u2265].*|n/?a|none|null|nan|-+|fail(?:ed)?|err(?:or)?|time[- ]?out|crash(?:ed)?|inf|x+|\?+)\s*", re.I)


def named_again(df: pd.DataFrame) -> Tuple[np.ndarray, Optional[int]]:
    """(the rows that are the line of the names once more - files put one after another -, the row where another table begins below this one: None): words
    in every column that has numbers, no two alike, none a word for a result that is missing."""
    none = np.zeros(0, np.int64)
    names = [str(c).strip() for c in df.columns]
    cols, words = [], []
    for i in text_columns(df):
        col = df.iloc[:, i]
        kinds = pd.Series(col.cat.categories if isinstance(col.dtype, pd.CategoricalDtype) else pd.unique(col.dropna()), dtype=object).astype(str)
        is_word = [x for x in kinds if x.strip() and not is_number(x) and not _NO_RESULT.fullmatch(x)] if len(kinds) <= 200_000 else []
        w = col.isin(set(is_word)).to_numpy()
        if len(is_word) and w.any() and w.sum() <= .5 * col.notna().sum():
            cols.append(i)
            words.append(w)
    if len(cols) < 2:
        return none, None
    hit = np.flatnonzero(np.logical_and.reduce(words))
    # (every column of numbers is among them: one that kept its numbers there says the row is a run)
    rows = [int(r) for r in hit if r > 0 and not any(pd.api.types.is_numeric_dtype(df.dtypes.iloc[j]) and pd.notna(df.iat[r, j]) for j in range(df.shape[1]))
            and len({str(df.iat[r, j]).strip() for j in cols}) == len(cols)]
    same = [r for r in rows if all(str(df.iat[r, j]).strip() == names[j] for j in cols)]
    other = next((r for r in rows if r not in same and r + 1 < len(df)), None)
    return np.asarray([r for r in same if other is None or r < other], np.int64), other


def text_columns(df: pd.DataFrame) -> List[int]:
    return [i for i in range(df.shape[1]) if isinstance(df.dtypes.iloc[i], pd.CategoricalDtype) or df.dtypes.iloc[i] == object or pd.api.types.is_string_dtype(df.dtypes.iloc[i])]


def totals(df: pd.DataFrame) -> np.ndarray:
    """The rows that sum the others up: the first filled cell says so (Mean, Total / mean, סה"כ 4498 בדיקות), in a column where hardly another row
    does, and a cell is blank that nearly every other row fills, or the others have a number where it stands."""
    hit, other = np.zeros(len(df), bool), np.zeros(len(df), bool)
    for i in text_columns(df):
        col = df.iloc[:, i]
        cells = col.cat.categories if isinstance(col.dtype, pd.CategoricalDtype) else pd.unique(col.dropna())
        said = [c for c in cells if isinstance(c, str) and c[:1].strip() and _TOTAL.fullmatch(c)] if len(cells) <= 200_000 else \
            [c for c in pd.unique(col.iloc[-5:].dropna()) if isinstance(c, str) and _TOTAL.fullmatch(c)]
        if said:
            hit |= col.isin(said).to_numpy()
    for r in range(max(1, len(df) - 3), len(df)):         # ... or, in any language: a word where the others have a number, and blanks where the others have none
        row = df.iloc[r]
        j = next((k for k, x in enumerate(row) if pd.notna(x) and str(x).strip()), None)
        if j is not None and isinstance(row.iloc[j], str) and not re.search(r"\d", row.iloc[j]) and not _NO_RESULT.fullmatch(row.iloc[j]) and not hit[r]:
            others = df.iloc[:max(1, len(df) - 3)]
            col = others.iloc[:, j].dropna().astype(str)
            gaps = sum(1 for k in range(j + 1, df.shape[1]) if (pd.isna(row.iloc[k]) or not str(row.iloc[k]).strip()) and others.iloc[:, k].notna().mean() > .95)
            if len(col) > 2 and gaps >= max(1, min(2, df.shape[1] - 2)) and pd.to_numeric(col.iloc[-200:], errors="coerce").notna().all():
                hit[r] = other[r] = True
    rows = np.flatnonzero(hit)
    if not len(rows) or len(rows) > max(5, .2 * len(df)):
        return np.zeros(0, np.int64)
    blank = df.isna().to_numpy() if df.size < 50_000_000 else None
    full = df.drop(index=df.index[rows]).notna().mean().to_numpy() >= .5

    def among_numbers(j: int) -> bool:                    # (a word where the others are numbers)
        rest = df.iloc[:, j].drop(index=df.index[rows]).dropna().astype(str)
        return len(rest) > 1 and bool(pd.to_numeric(rest, errors="coerce").notna().mean() >= .8)
    out = []
    for r in rows.tolist():
        row = df.iloc[r]
        b = blank[r] if blank is not None else row.isna().to_numpy()
        b = b | np.array([isinstance(x, str) and not x.strip() for x in row])
        j = int(np.argmin(b))
        if other[r] or isinstance(row.iloc[j], str) and _TOTAL.fullmatch(row.iloc[j]) and ((b & full).any() or among_numbers(j)):
            out.append(r)
    return np.asarray(out, np.int64)


_RESULT = re.compile(r"remark|note|comment|force|efficien|\u05d4\u05e2\u05e8", re.I)


def same_as_above(df: pd.DataFrame, asked: bool = False, words: Sequence[str] = ()) -> Tuple[List[str], List[str]]:
    """The columns whose blank cells mean "as above" (cells merged in a spreadsheet, written out): an input's value stands once, at the first row of its
    block. A result that is missing must never be filled, so all of this is asked for: no name of a result; blocks of one length (but for a few); values
    that are no measurement; no column of words that says which rows are blank (a design choice's own input); and a measurement to its right that
    stands in the blank rows too - where a run crashed there is none. The second list: those whose name alone speaks against it (a "Cure time" may be
    chosen, a "settling time" is not) - they are asked about, and filled when the person said so (`asked`). words: columns some of whose cells were words ("-", FAIL) and no blanks: results."""
    from svcore.sweep.columns import _OUT_MAYBE, _OUT_SURE, _TESTED_NAME, _launched
    n = len(df)
    names = [str(c) for c in df.columns]
    if n < 4 or df.shape[1] < 2 or n > 2_000_000 or _launched(set(names)):
        return [], []
    has = [df.iloc[:, i].notna().to_numpy() for i in range(df.shape[1])]

    def measured(i: int) -> bool:
        s = df.iloc[:, i]
        return pd.api.types.is_numeric_dtype(s) and has[i].mean() >= .5 and s.nunique() >= max(4, .5 * has[i].sum())
    out: List[int] = []
    doubt = set()
    said = [i for i in text_columns(df) if has[i].all() and 1 < df.iloc[:, i].nunique() <= min(12, n // 2)]
    results = [i for i in range(df.shape[1]) if measured(i)]
    for i in range(df.shape[1]):
        h, s = has[i], df.iloc[:, i]
        if h.all():
            continue
        starts = np.flatnonzero(h)
        blank = ~h
        if not h[0] or len(starts) > n / 2 or names[i] in words or _RESULT.search(names[i]) or _OUT_SURE.search(names[i]):
            continue
        gaps = np.diff(np.append(starts, n))
        if (gaps == Counter(gaps.tolist()).most_common(1)[0][0]).mean() < (.8 if len(gaps) > 2 else .5):
            continue
        if pd.api.types.is_float_dtype(s) and len(starts) >= 4 and s.nunique() == len(starts) and not np.all(np.mod(s.dropna(), 1) == 0):
            continue                                      # (each once, with decimals: weighed once a block, not chosen)
        if not any(j > i and has[j][blank].mean() >= .5 for j in results) or any(_says(df.iloc[:, w], h) for w in said):
            continue
        out.append(i)
        once = pd.api.types.is_float_dtype(s) and s.nunique() == len(starts) and not np.all(np.mod(s.dropna(), 1) == 0)          # (decimals, each once: it may as well be a result)
        if (once or _OUT_MAYBE.search(names[i])) and not _TESTED_NAME.search(names[i]) and not asked:
            doubt.add(i)
    # the outer blocks begin where inner ones do: "A" once, "80" under it, "30" under that
    ok = [i for k, i in enumerate(out) if all(has[j][has[i]].all() for j in out[k + 1:])]
    return [names[i] for i in ok if i not in doubt], [names[i] for i in ok if i in doubt]


def _says(words: pd.Series, h: np.ndarray) -> bool:
    """The value of a column of words tells by itself which rows are blank: a design choice's own column."""
    g = pd.Series(h).groupby(words.astype(object).to_numpy())
    return bool((g.nunique() == 1).all())


def fill(df: pd.DataFrame, columns: Sequence[str]) -> Dict[str, Any]:
    """The blanks of these columns read as the cell above (in place); {columns, cells}."""
    n = 0
    for c in columns:
        i = list(df.columns).index(c)
        n += int(df.iloc[:, i].isna().sum())
        df.isetitem(i, df.iloc[:, i].ffill())
    return {"columns": list(columns), "cells": n}
