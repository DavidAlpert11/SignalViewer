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


_ALONE = re.compile(rf"\(?\s*({_SIGN}\d(?:[\d.,{_GAP}]*\d)?(?:[eE][-+]?\d+)?)\s*(?:\)|(?:\u00b1|\+\s*/\s*[-\u2212]).*|[^\d\s.,+\-\u2212][^\d]*)?")


def bare(cells: pd.Series) -> pd.Series:
    """The filled cells as text, each number without what stands about it: a unit, a tolerance, parentheses."""
    return cells.dropna().astype(str).astype(object).str.strip().map(lambda x: m[1] if (m := _ALONE.fullmatch(x)) else x)


MANY = 20_000                # more cells than this are looked at closely only when one of a sample is written as a number


def all_names(cells: pd.Series) -> bool:
    """Many cells, and none of 2,000 taken all along them begins as a number does: names (run_000123), and nothing here needs to read each."""
    if len(cells) <= MANY:
        return False
    some = cells.iloc[:: len(cells) // 2000].dropna().astype(str)
    return not any(re.match(rf"\s*[(<>]?{_SIGN}\.?\d", x) for x in some)


def ungrouped(t: pd.Series, groups: int) -> bool:
    """5448 stands in the column as it is, at least as often as cells like 4.629: whoever wrote it puts no mark between thousands."""
    return int(t.str.fullmatch(r"[-+\u2212]?[1-9]\d{3,}").sum()) >= groups


def _sure_of(cells: pd.Series, pattern: "re.Pattern[str]") -> bool:
    if all_names(cells):
        return False
    text = cells.dropna().astype(str)
    more = [m[1] for x in text[text.str.contains("\u00b1|/", regex=True)].head(50) if (m := re.search(r"(?:\u00b1|\+\s*/\s*[-\u2212])\s*([\d.,]+)", x))]          # (the tolerance says it too: 8,966 \u00b1 0,2)
    return bool(bare(cells).astype(object).str.fullmatch(pattern).any()) or any(pattern.fullmatch(x) for x in more)


def point_thousands(cells: pd.Series) -> bool:
    """In a file with decimal commas: a point here can only separate thousands (978 beside 1.157) - no cell of the column has a decimal point."""
    if cells.dtype == object:                             # (a number of an Excel sheet is a number already, whatever marks its words have)
        cells = cells[cells.map(lambda x: isinstance(x, str)).astype(bool)]
    t = bare(cells).astype(object)
    n = int(t.str.fullmatch(_THOUSANDS).sum())
    return n > 0 and not ungrouped(t, n) and not _sure_of(cells, _POINT)


def decimal_points(cells: pd.Series) -> bool:
    return _sure_of(cells, _POINT)


def decimal_commas(cells: pd.Series) -> bool:
    """Some cell can only be a number with a decimal comma (6,40; 0,125)."""
    return _sure_of(cells, _SURE)


_SIGNED = re.compile(f"({_SIGN}\\d[\\d.,{_GAP}]*(?:[eE][-+]?\\d+)?)\\s*(%|\u2030|\u00b0[CF]?|\u2103)")


def sign_of(cells: pd.Series) -> str:
    """The unit sign every number of a column is written with: "54.6%", "20 \u00b0C" -> "%", "\u00b0C"; "" where some are plain or the signs differ
    (55 beside 0.55% cannot be told apart)."""
    text = cells.dropna().astype(str).astype(object).str.strip()
    if text.empty or not text.str.contains("[%\u2030\u00b0\u2103]", regex=True).any():
        return ""
    signs = text.str.extract(f"^{_SIGNED.pattern}$", expand=True)[1]
    seen = set(signs.dropna())
    plain = text[signs.isna() & ~text.str.fullmatch(r"-?9{3,}")]          # (-999: nothing was measured there)
    return next(iter(seen)) if len(seen) == 1 and not pd.to_numeric(plain, errors="coerce").notna().any() else ""


def numbers_of(cells: pd.Series, comma_decimals: bool = False) -> pd.Series:
    """The cells as numbers, NaN where one is none. comma_decimals: another column of the table has decimal commas, so "5,461" is 5.461 here."""
    if all_names(cells):
        return pd.to_numeric(cells, errors="coerce")
    if sign := sign_of(cells):
        text = cells.dropna().astype(str).astype(object).str.strip()
        bare = text[text.str.endswith(sign)].str.removesuffix(sign).str.rstrip()
        cells = cells.astype(object).copy()
        cells.loc[bare.index] = bare
    if (long := cells.dropna().astype(str).astype(object).str.strip().str.startswith("\u2212")).any():        # (the typographic minus)
        cells = cells.astype(object).copy()
        at = long[long].index
        cells.loc[at] = cells.loc[at].astype(str).str.strip().str.replace("\u2212", "-", regex=False)
    num = pd.to_numeric(cells, errors="coerce")
    if comma_decimals and point_thousands(cells):         # (1.357 is no number with three decimals where the comma is the decimal mark)
        num = num.mask(cells.map(lambda x: isinstance(x, str) and bool(_THOUSANDS.fullmatch(x.strip()))).astype(bool))
    left = cells[cells.notna() & num.isna()].astype(str).astype(object).str.strip()
    if left.empty:
        return num
    ways: List[Tuple] = [_POINTS, _GAPS, _DECIMAL] if comma_decimals or decimal_commas(left) else [_COMMAS, _GAPS, _POINTS]
    hit = {w: left.str.fullmatch(w[0]).astype(bool) for w in ways}
    way = max(ways, key=lambda w: int(hit[w].sum()))
    if not hit[way].any():
        return num
    out, done = num.astype(float), pd.Series(False, index=left.index)
    for w in [way, *(w for w in ways if w is not way and w[2] == way[2])]:          # (1.347,5 and 476,8 beside it: the same decimal mark)
        _, group, mark = w
        s = left[hit[w] & ~done]
        done |= hit[w]
        if group:
            s = s.str.replace(f"[{re.escape(group)}]", "", regex=True)
        got = pd.to_numeric(s.str.replace(mark, ".", regex=False), errors="coerce")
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
    kind, unit, simple, words = "", "", 0, 0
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
            words += 1
            if re.search(r"\d", t):                      # ("304L": a name, not a number)
                return {}, {}
            continue
        own = (m[2] or "").strip() if k != "paren" else ""
        if kind not in ("", k) or own and unit not in ("", own) or k == "unit" and not is_unit(own):
            return {}, {}
        kind, unit = k, own or unit
        out[c] = ("-" if k == "paren" else "") + m[1].strip()
    if len(out) + simple < words or not out or kind == "paren" and not simple and not any(re.search(r"\d[.,]\d|\d{3}", x) for x in out.values()):         # ((1), (2) alone: names, perhaps)
        return {}, {}
    cell = next(iter(out))
    return out, {"kind": kind, "n": len(out), "cell": str(cell).strip()[:24], "read": out[cell], **({"unit": unit} if unit and is_unit(unit) else {})}


def has_a_number(cell: str, is_unit: Callable[[str], bool]) -> bool:
    """One cell that is a number with something about it: 7.18 \u00b1 0.2, (0.4), 3.2 bar."""
    m = _WITH_UNIT.fullmatch(cell)
    return bool(_PLUS_MINUS.fullmatch(cell) or _IN_PARENTHESES.fullmatch(cell) or m and is_unit(m[2].strip()))
