"""Numbers as a person's spreadsheet writes them, in a text column: "71,959", "1 234 567", "1.234,5", "6,40" -> 71959, 1234567, 1234.5, 6.4.
The one reader of such cells (a whole file with a decimal comma: csv_loader.detect_decimal_comma). A column is read one way, and
only when that way reads every cell that is no plain number - bar the few words tidy() allows ("ERR", "n/a"); else nothing is guessed."""
import re
from typing import List, Tuple

import pandas as pd

_GAP = "\u00a0\u202f\u2009 '\u2019"                                # between thousands: a space of any width, an apostrophe
_SIGN = "[-+\u2212]?"
# (how it is written, the pattern of a cell, what separates the thousands, the decimal mark)
_COMMAS = (re.compile(rf"{_SIGN}[1-9]\d{{0,2}}(?:,\d{{3}})+(?:\.\d+)?"), ",", ".")
_POINTS = (re.compile(rf"{_SIGN}[1-9]\d{{0,2}}(?:\.\d{{3}})+(?:,\d+)?|{_SIGN}[1-9]\d{{0,2}}(?:\.\d{{3}}){{2,}}"), ".", ",")
_GAPS = (re.compile(rf"{_SIGN}[1-9]\d{{0,2}}(?:[{_GAP}]\d{{3}})+(?:[.,]\d+)?"), _GAP, ",")
_DECIMAL = (re.compile(rf"{_SIGN}\d+,\d+(?:[eE][-+]?\d+)?"), "", ",")
_SURE = re.compile(rf"{_SIGN}(?:0,\d+|\d+,(?:\d{{1,2}}|\d{{4,}})|\d+,\d+[eE][-+]?\d+|[1-9]\d{{0,2}}(?:\.\d{{3}})+,\d+)")      # a decimal comma, whatever stands beside it


def decimal_commas(cells: pd.Series) -> bool:
    """Some cell can only be a number with a decimal comma (6,40; 0,125)."""
    return bool(cells.dropna().astype(str).astype(object).str.strip().str.rstrip("%\u2030").str.rstrip().str.fullmatch(_SURE).any())


_SIGNED = re.compile(f"({_SIGN}\\d[\\d.,{_GAP}]*(?:[eE][-+]?\\d+)?)\\s*(%|\u2030|\u00b0[CF]?|\u2103)")


def sign_of(cells: pd.Series) -> str:
    """The unit sign every number of a column is written with: "54.6%", "20 \u00b0C" -> "%", "\u00b0C"; "" where some are plain or the signs differ
    (55 beside 0.55% cannot be told apart)."""
    text = cells.dropna().astype(str).astype(object).str.strip()
    if text.empty or not text.str.contains("[%\u2030\u00b0\u2103]", regex=True).any():
        return ""
    signs = text.str.extract(f"^{_SIGNED.pattern}$", expand=True)[1]
    seen = set(signs.dropna())
    return next(iter(seen)) if len(seen) == 1 and not pd.to_numeric(text[signs.isna()], errors="coerce").notna().any() else ""


def numbers_of(cells: pd.Series, comma_decimals: bool = False) -> pd.Series:
    """The cells as numbers, NaN where one is none. comma_decimals: another column of the table has decimal commas, so "5,461" is 5.461 here."""
    if sign := sign_of(cells):
        text = cells.dropna().astype(str).astype(object).str.strip()
        bare = text[text.str.endswith(sign)].str.removesuffix(sign).str.rstrip()
        cells = cells.astype(object).copy()
        cells.loc[bare.index] = bare
    num = pd.to_numeric(cells, errors="coerce")
    left = cells[cells.notna() & num.isna()].astype(str).astype(object).str.strip()
    if left.empty:
        return num
    ways: List[Tuple] = [_POINTS, _GAPS, _DECIMAL] if comma_decimals or decimal_commas(left) else [_COMMAS, _GAPS, _POINTS]
    hit = {w: left.str.fullmatch(w[0]).astype(bool) for w in ways}
    way = max(ways, key=lambda w: int(hit[w].sum()))
    if not hit[way].any():
        return num
    _, group, mark = way
    s = left[hit[way]].str.replace("\u2212", "-", regex=False)
    if group:
        s = s.str.replace(f"[{re.escape(group)}]", "", regex=True)
    got = pd.to_numeric(s.str.replace(mark, ".", regex=False), errors="coerce")
    out = num.astype(float)
    out.loc[got.index] = got
    return out
