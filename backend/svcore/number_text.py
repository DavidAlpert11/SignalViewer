"""Numbers as a person's spreadsheet writes them, in a text column: "71,959", "1 234 567", "1.234,5", "6,40" -> 71959, 1234567, 1234.5, 6.4.
The one reader of such cells (a whole file with a decimal comma: csv_loader.detect_decimal_comma). A column is read one way, and
only when that way reads every cell that is no plain number - bar the few words tidy() allows ("ERR", "n/a"); else nothing is guessed."""
import re
from typing import Any, Callable, Dict, List, Sequence, Tuple

import pandas as pd

_GAP = "\u00a0\u202f\u2009 '\u2019"                                # between thousands: a space of any width, an apostrophe
_SIGN = "[-+\u2212]?"
# (how it is written, the pattern of a cell, what separates the thousands, the decimal mark)
_COMMAS = (re.compile(rf"{_SIGN}[1-9]\d{{0,2}}(?:,\d{{3}})+(?:\.\d+)?"), ",", ".")
_POINTS = (re.compile(rf"{_SIGN}[1-9]\d{{0,2}}(?:\.\d{{3}})+(?:,\d+)?"), ".", ",")
_GAPS = (re.compile(rf"{_SIGN}[1-9]\d{{0,2}}(?:[{_GAP}]\d{{3}})+(?:[.,]\d+)?"), _GAP, ",")
_DECIMAL = (re.compile(rf"{_SIGN}\d+,\d+(?:[eE][-+]?\d+)?"), "", ",")
_SURE = re.compile(rf"{_SIGN}(?:0,\d+|\d+,(?:\d{{1,2}}|\d{{4,}})|\d+,\d+[eE][-+]?\d+|[1-9]\d{{0,2}}(?:\.\d{{3}})+,\d+)")      # a decimal comma, whatever stands beside it


_THOUSANDS = re.compile(rf"{_SIGN}[1-9]\d{{0,2}}(?:\.\d{{3}})+")            # 1.357, and 1.357.000
_POINT = re.compile(rf"{_SIGN}(?:\d*\.(?:\d{{1,2}}|\d{{4,}})|0*\.\d+|\d*\.\d+[eE][-+]?\d+)")                       # a decimal point, whatever stands beside it


def bare(cells: pd.Series) -> pd.Series:
    """The filled cells as text, without a sign of the unit at the end."""
    return cells.dropna().astype(str).astype(object).str.strip().str.rstrip("%\u2030").str.rstrip()


def point_thousands(cells: pd.Series) -> bool:
    """In a file with decimal commas: a point here can only separate thousands (978 beside 1.157) - no cell of the column has a decimal point."""
    t = bare(cells)
    return bool(t.str.fullmatch(_THOUSANDS).any()) and not bool(t.str.fullmatch(_POINT).any())


def decimal_points(cells: pd.Series) -> bool:
    return bool(bare(cells).str.fullmatch(_POINT).any())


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
    if comma_decimals and point_thousands(cells):         # (1.357 is no number with three decimals where the comma is the decimal mark)
        num = num.mask(cells.astype(str).astype(object).str.strip().str.fullmatch(_THOUSANDS).astype(bool))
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


_N = r"[-+\u2212]?(?:\d[\d.,\u00a0\u202f']*|\.\d+)(?:[eE][-+]?\d+)?"
_PLUS_MINUS = re.compile(rf"({_N})\s*(?:\u00b1|\+\s*/\s*[-\u2212])\s*[\d.,]+(?:[eE][-+]?\d+)?\s*([^\d\s][^\d]*)?")
_IN_PARENTHESES = re.compile(r"\(\s*((?:\d[\d.,\u00a0\u202f']*|\.\d+)(?:[eE][-+]?\d+)?)\s*\)")
_WITH_UNIT = re.compile(rf"({_N})\s*([^\d\s.,+\-\u2212][^\d]*)")


def undressed(cells: Sequence[Any], is_unit: Callable[[str], bool], word: Callable[[str], bool], plain: Callable[[str], bool]) -> Tuple[Dict[Any, str], Dict[str, Any]]:
    """The different cells of a column that are a number with something about it -> the number alone, and how that was read: {kind, cell, read, unit}.
    "11.62 \u00b1 0.2" is 11.62; "(0.4)" beside plain numbers is -0.4, as accountants write; "3.2 bar" is 3.2, where every cell has that unit or none.
    Nothing where one cell is anything else (word: a cell that says a result is missing)."""
    out: Dict[Any, str] = {}
    kind, unit, simple = "", "", 0
    for c in cells:
        t = str(c).strip()
        if not t or word(t):
            continue
        if plain(t):
            simple += 1
            continue
        for k, pattern in (("pm", _PLUS_MINUS), ("paren", _IN_PARENTHESES), ("unit", _WITH_UNIT)):
            if m := pattern.fullmatch(t):
                break
        else:
            return {}, {}
        own = (m[2] or "").strip() if k != "paren" else ""
        if kind not in ("", k) or own and unit not in ("", own) or k == "unit" and not is_unit(own):
            return {}, {}
        kind, unit = k, own or unit
        out[c] = ("-" if k == "paren" else "") + m[1].strip()
    if not out or kind == "paren" and not simple:         # ((1), (2) alone: names, perhaps)
        return {}, {}
    cell = next(iter(out))
    return out, {"kind": kind, "n": len(out), "cell": str(cell).strip()[:24], "read": out[cell], **({"unit": unit} if unit and is_unit(unit) else {})}
