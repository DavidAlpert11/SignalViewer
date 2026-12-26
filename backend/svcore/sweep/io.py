"""Reading a results table fast (see svcore/sweep/__init__.py)."""
import hashlib
import os
import re
import threading
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from svcore.number_text import decimal_commas, decimal_points, numbers_of, point_thousands, sign_of, undressed
from svcore.memcache import CACHE as MEMCACHE
from svcore.sweep import layout, readings
from svcore.sweep.bounds import bounds_of

try:
    import pyarrow as pa
    import pyarrow.csv as pa_csv
    import pyarrow.parquet as pq
    HAVE_ARROW = True
except ImportError:                     # pragma: no cover - pyarrow is in requirements
    HAVE_ARROW = False

CACHE_DIR = os.path.join(os.environ.get("SV_CACHE_DIR") or os.path.join(os.path.expanduser("~"), ".signalviewer", "cache"), "sweeps")
CACHE_MIN_BYTES = int(float(os.environ.get("SV_SWEEP_CACHE_MIN_MB", "20")) * 1024 * 1024)


class SweepError(ValueError):
    pass


READ = 5                      # how a table is read: a copy kept by an older way is not used


def _cache_path(path: str, chosen: Any = None) -> str:
    st = os.stat(path)
    key = hashlib.sha1(f"{os.path.abspath(path)}|{st.st_size}|{st.st_mtime_ns}|{READ}|{chosen if chosen and any(x is not None for x in chosen) else ''}".encode()).hexdigest()[:20]
    return os.path.join(CACHE_DIR, key + ".parquet")


def read_csv_rows(src: Any, **kw: Any) -> pd.DataFrame:
    """MS-1: `pd.read_csv` for a table of runs. A program that ends every row with the separator (the header does not)
    gives rows one field longer than the header: pandas then takes the first column as the row's label and every value
    lands one column to the left - silently. Here the names stay where they are (`index_col=False`): empty fields past
    the last name are dropped, and fields there that hold values are refused with the line and what to do."""
    import warnings
    try:
        with warnings.catch_warnings(record=True) as said:
            warnings.simplefilter("always", pd.errors.ParserWarning)
            df = pd.read_csv(src, index_col=False, **kw)
    except pd.errors.ParserError:
        _refuse_extra_fields(src, kw.get("sep"), kw.get("skiprows"), kw.get("encoding"))
        raise
    if any(issubclass(w.category, pd.errors.ParserWarning) and "Length of header" in str(w.message) for w in said):
        _refuse_extra_fields(src, kw.get("sep"), kw.get("skiprows"), kw.get("encoding"))
    return df


def _refuse_extra_fields(src: Any, sep: Optional[str], skip: Optional[List[int]] = None, encoding: Optional[str] = None) -> None:
    """Raises SweepError when a row has values past the last column name (the first such line is named)."""
    import csv
    if isinstance(src, (str, os.PathLike)):
        from svcore.csv_loader import detect_delimiter
        sep = sep or detect_delimiter(str(src))
        fh: Any = open(src, encoding=encoding or "utf-8-sig", errors="replace", newline="")
        where = f"{os.path.basename(str(src))}: "
    else:
        src.seek(0)
        fh, where = src, ""
    try:
        names = 0
        rd = csv.reader(fh, delimiter=sep or ",")
        for row in rd:
            if not any(c.strip() for c in row) or rd.line_num - 1 in (skip or ()):
                continue
            if not names:
                names = len(row)
            elif len(row) > names and any(c.strip() for c in row[names:]):
                raise SweepError(f"{where}line {rd.line_num} has {len(row)} values for "
                                 f"{names} column names, so the values cannot be matched to the names. Give every "
                                 "column a name in the header line, or remove the extra values, then open it again.")
    finally:
        if fh is not src:
            fh.close()


# an empty cell, and what programs write for one; any other word ("n/a", "None", "FAIL") is told (tidy)
_EMPTY = ["", "NaN", "nan", "-NaN", "-nan", "1.#QNAN", "-1.#IND"]


class _Form:
    """How a text file of a table is written: its separator, decimal mark and encoding, the lines of the names and of the units (0-based)."""

    def __init__(self, path: str, header: Optional[int] = None, decimal: Optional[str] = None):
        import csv
        from svcore.csv_loader import CSVImportSettings, _legacy_encoding, _split_line, _with_fallback_encoding, detect_delimiter
        with open(path, "rb") as f:
            start = f.read(4)
        self.encoding = "utf-16" if start[:2] in (b"\xff\xfe", b"\xfe\xff") else _with_fallback_encoding(path, CSVImportSettings()).encoding
        if self.encoding != "utf-16" and os.path.getsize(path) <= LINES_SCAN_MAX:      # (by all of it: its only Hebrew word may stand at the bottom)
            with open(path, "rb") as f:
                data = f.read()
            try:
                data.decode("utf-8")
                self.encoding = "utf-8-sig"
            except UnicodeDecodeError:
                self.encoding = _legacy_encoding(b"\n".join(x for x in data.split(b"\n") if not x.isascii())[:1 << 16])
        with open(path, encoding=self.encoding if self.encoding == "utf-16" else self.encoding.replace("utf-8", "utf-8-sig") if "sig" not in self.encoding else self.encoding, errors="replace", newline="") as f:
            head = [x.rstrip("\r\n") for _, x in zip(range((header or 0) + layout.LOOK), f)]
        self.delim = detect_delimiter(path) if self.encoding != "utf-16" else ","
        full = [x for x in head if x.strip()]
        if full and not all(self.delim in x for x in full[:10]) and self.delim != r"\s+" or self.encoding == "utf-16" or len({x.count(self.delim) for x in full}) > 1:
            self.delim = _separator(full, self.delim)
        cells = [next(csv.reader([x], delimiter=self.delim), []) if len(self.delim) == 1 else _split_line(x, self.delim) for x in head]
        self.cells = cells
        self.header, self.units = layout.names_at(cells, None if header is None else header - 1)
        self.names = layout.names_of(cells, self.header, header is None)
        if header is not None and self.header >= len(cells):
            raise SweepError(f"Row {header} is past the end of the file.")
        self.nameless = header is None and self.units is None and layout.no_names(cells, self.header)
        self.first = next((i for i, c in enumerate(cells) if any(x.strip() for x in c)), 0)
        self.unit_cells = [x.strip() for x in cells[self.units]] if self.units is not None else []
        if self.nameless:                                 # (its first run stands where the names should)
            self.header -= 1
        self.quoted = any(re.search(r'"[-+]?\d{1,3}(?:,\d{3})+"', x) for x in head)
        flat = [c.strip() for r in cells[self.header + 1:] for c in r]
        cells_ = pd.Series([c for c in flat if c[:1].isdigit() or c[:1] in "-+.("], dtype=object)       # (1.357 says nothing: a decimal point, or a thousand)
        self.decimal = decimal or ("," if self.delim != "," and decimal_commas(cells_) and not decimal_points(cells_) else ".")

    @property
    def skip(self) -> List[int]:
        return [*range(self.header + self.nameless), *([*range(self.header + 1, self.units + 1)] if self.units is not None else [])]


def first_rows(path: str, chosen: Optional[Dict[str, Any]] = None, n: int = 14) -> Dict[str, Any]:
    """The first rows of a file as cells, by the rows a spreadsheet counts, and which of them has the names and which the units: what a person chooses
    the names' row from. chosen: as `read_table` is told by hand."""
    header = (chosen or {}).get("header")
    if os.path.splitext(path)[1].lower() in (".xlsx", ".xls"):
        top = pd.read_excel(path, sheet_name=_sheet(path, (chosen or {}).get("sheet")), header=None, nrows=max(layout.LOOK, header or 0), keep_default_na=False, na_values=_EMPTY)
        cells = [["" if x is None or x != x else str(x) for x in r] for r in top.itertuples(index=False, name=None)]
        at, units = layout.names_at(cells, None if header is None else header - 1)
    else:
        f = _Form(path, header, (chosen or {}).get("decimal"))
        cells, at, units = f.cells, f.header, f.units
    wide = max((len(r) for r in cells[:n]), default=0)
    return {"rows": [[*r, *[""] * (wide - len(r))] for r in cells[:max(n, min(at + 4, len(cells)))]], "header": at + 1, "units": None if units is None else units + 1}


def _separator(lines: List[str], guess: str) -> str:
    """The separator most of the lines agree about: a title above the names has none, or its own."""
    from collections import Counter

    from svcore.csv_loader import _COMMA_NOT_DECIMAL
    best, top = guess, (0.0, 0)
    for d in (guess, ",", ";", "\t", "|"):
        if len(d) != 1:
            continue
        n, k = Counter(x.count(d) for x in lines).most_common(1)[0] if lines else (0, 0)
        if n and d == "," and any(x.count(o) for o in ";\t" for x in lines[-5:]) and not any(_COMMA_NOT_DECIMAL.search(x) for x in lines[-5:]):
            continue                                      # (decimal commas beside another separator)
        if n and (k / len(lines), n) > top:
            best, top = d, (k / len(lines), n)
    return best


def _read_csv(path: str, form: Optional["_Form"] = None) -> pd.DataFrame:
    if not HAVE_ARROW:
        return read_csv_rows(path, sep=None, engine="python")
    f = form or _Form(path)
    if f.decimal == ",":                         # 1,5 (a European Excel): pandas reads the decimal comma
        return _read_csv_loose(path, f)
    table = pa_csv.read_csv(
        path,
        read_options=pa_csv.ReadOptions(use_threads=True, block_size=8 << 20, skip_rows=f.header + f.nameless, skip_rows_after_names=0 if f.units is None else 1, autogenerate_column_names=f.nameless,
                                        encoding="utf8" if f.encoding.startswith("utf-8") else f.encoding),
        parse_options=pa_csv.ParseOptions(delimiter=f.delim),
        convert_options=pa_csv.ConvertOptions(strings_can_be_null=True, null_values=_EMPTY, auto_dict_encode=True, auto_dict_max_cardinality=4096),
    )
    df = table.to_pandas(self_destruct=True)
    return df.set_axis([f"column {i + 1}" for i in range(df.shape[1])], axis=1) if f.nameless else df


def unique_names(df: pd.DataFrame) -> pd.DataFrame:
    """A name that appears twice would make df[name] a table: the second becomes "name.1", the third "name.2"."""
    cols = [str(c) for c in df.columns]
    if len(set(cols)) == len(cols):
        return df
    seen: dict = {}
    names = []
    taken = set(cols)
    for c in cols:
        k = seen.get(c, 0)
        seen[c] = k + 1
        n = c
        while k and (n := f"{c}.{k}") in taken:
            k += 1
        taken.add(n)
        names.append(n)
    df = df.copy()
    df.columns = names
    return df


_NO_NAME = re.compile(r"^\s*$|^Unnamed: (\d+)(?:\.\d+)?$")


def name_columns(df: pd.DataFrame) -> pd.DataFrame:
    """MS-1: a column with no header gets one name in every format - "column 5", its place in the file (a CSV gave
    "", ".1"; Excel "Unnamed: 4"). A name the file has already is never taken (unique_names follows)."""
    cols = list(df.columns)
    out = []
    for i, c in enumerate(cols):
        m = _NO_NAME.match(c) if isinstance(c, str) else None
        blank = c is None or (isinstance(c, float) and np.isnan(c)) or (m is not None and (m.group(1) is None or int(m.group(1)) == i))
        out.append(f"column {i + 1}" if blank else c)
    if out == cols:
        return df
    df = df.copy()
    df.columns = out
    return df


def read_table(path: str, use_cache: bool = True, empty_ok: bool = False, **chosen: Any) -> pd.DataFrame:
    """The whole table. Big CSVs go through (and later come from) a Parquet copy in the cache.
    B4: tolerant - empty lines, lines of spaces and rows whose every cell is empty are skipped, a cell of spaces is
    empty (a missing value); what was skipped is in df.attrs["skipped"] ({rows, where}). empty_ok: a file with a
    header and no rows gives a table of no rows (a folder's file), not an error.
    A table a person made (svcore/sweep/layout.py): a title above the names, a line of units, a total at the bottom are no runs, and blanks that mean
    "as above" are read so - df.attrs["layout"] says each, with its row, and `asks` where it can be read in two ways (svcore/sweep/readings.py).
    chosen, by hand (CHOSEN): header - the row of the names (the first row is 1); decimal - "," or "."; marks - {column: its own};
    each - the columns whose mark is not known are asked one by one; fill - whether blanks are read as the value above
    them; keep / drop - rows of the file that are runs, or are none, whatever they look like; join - labels that differ by spaces and case are one (similar:
    and by - or _); missing - the numbers that stand for "not measured"; blocks - the lines above the blocks as a column; units - {column: its unit};
    cells - {column: "numbers" ("12 mm" is 12) "yesno" (yes is 1, no is 0) or "words" (left as they are)};
    sheet - which of an Excel file's sheets."""
    if not os.path.isfile(path):
        raise SweepError(f"File not found: {path}")
    if unknown := [k for k in chosen if k not in CHOSEN]:
        raise SweepError(f"How a file is read: no {unknown[0]!r} is known - {', '.join(CHOSEN)}.")
    chosen = {k: v for k, v in chosen.items() if v is not None}
    header, decimal = chosen.get("header"), chosen.get("decimal")
    not_a_table(path)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".parquet", ".pq"):
        df = pd.read_parquet(path)
        return _as_meant(df, path, np.arange(2, len(df) + 2), {}, empty_ok, chosen)
    if ext in (".xlsx", ".xls"):
        # MS-1: as a CSV - the rows whose every cell is empty skipped (and said), a cell of spaces empty, a column
        # with no header named by its place
        sheet = _sheet(path, chosen.get("sheet"))
        top = pd.read_excel(path, sheet_name=sheet, header=None, nrows=(header or 0) + layout.LOOK, keep_default_na=False, na_values=_EMPTY)
        cells = [["" if x is None or x != x else str(x) for x in r] for r in top.itertuples(index=False, name=None)]
        at, units = layout.names_at(cells, None if header is None else header - 1)
        if header is not None and at >= len(cells):
            raise SweepError(f"Row {header} is past the end of the table.")
        names = layout.names_of(cells, at, header is None)
        skip = [*range(at), *([units] if units is not None else [])]
        nameless = header is None and units is None and layout.no_names(cells, at)
        df = pd.read_excel(path, sheet_name=sheet, skiprows=skip, keep_default_na=False, na_values=_EMPTY, **({"header": None} if nameless else {}))
        if nameless:
            df = df.set_axis([f"column {i + 1}" for i in range(df.shape[1])], axis=1)
        sheets = pd.ExcelFile(path).sheet_names
        first = next((i for i, c in enumerate(cells) if any(x.strip() for x in c)), 0)
        shown = _percents(path, sheet, at + 1 - nameless + (units is not None), df)
        lines = np.array([i for i in range(at + 1 - nameless, at + 1 - nameless + len(df) + (units is not None)) if i != units]) + 1
        now, own, ask = readings.marks(df, decimal == ",", False, bool(decimal), names, sheet=True, given=chosen.get("marks"), each=bool(chosen.get("each")))
        said = _own_marks(df, df, own, names, chosen.get("marks"))
        return _as_meant(df, path, lines, {**({"asks": ask} if ask else {}), **({"marks": said} if said else {}), **_laid(df, at, units, cells[units] if units is not None else [], first, header), **({"nameless": True} if nameless else {}), **({"percent": shown} if shown else {}), **({"sheets": {"n": len(sheets), "name": sheet, "names": [str(x) for x in sheets][:50]}} if len(sheets) > 1 else {})}, empty_ok, chosen, commas=(now or decimal) == ",", names=names, own=[c.strip() for c in cells[at]] if at < len(cells) else [])
    big = use_cache and HAVE_ARROW and os.path.getsize(path) >= CACHE_MIN_BYTES
    if big:
        cp = _cache_path(path, sorted(chosen.items(), key=str))
        if os.path.isfile(cp):
            try:
                return unique_names(name_columns(pd.read_parquet(cp)))       # (what was noticed is kept in it: pandas writes attrs)
            except Exception:           # a half-written copy: read the CSV again
                os.remove(cp)
    form = _Form(path, header, decimal)
    try:
        df = _read_csv(path, form)
    except Exception as e:
        if "empty" in str(e).lower() or "no columns" in str(e).lower():
            raise SweepError("The file is empty: it has no header line and no rows. Put the column names on the first line and one row per run, then open it again.") from None
        if not _is_parse_error(e):
            raise
        df = _read_csv_loose(path, form)      # a line of spaces between the rows: the fast reader refuses it
    if df.shape[1] == 0:
        raise SweepError("The file is empty: it has no header line and no rows. Put the column names on the first line and one row per run, then open it again.")
    lines, blank = np.arange(form.header + 2, form.header + len(df) + 2), []
    if os.path.getsize(path) <= LINES_SCAN_MAX:
        with open(path, "rb") as f:
            data = f.read()
        its, empty = line_kinds(data if form.encoding != "utf-16" else data.decode("utf-16", "replace").encode(), form.delim == "\t")
        its = its[(its > form.header + 1) & (its != (form.units or -1) + 1)]
        lines, blank = its if len(its) == len(df) else lines, [int(x) for x in empty if x > form.header + 1]
    # (with a decimal comma the reader made 1.0 of "1,000" already: asked of the cells as they are written)
    cells = _read_csv_loose(path, form, as_text=True) if form.decimal == "," and form.delim != "," and os.path.getsize(path) <= LINES_SCAN_MAX else df
    now, own, ask = readings.marks(cells, form.decimal == ",", form.quoted, bool(decimal), form.names, given=chosen.get("marks"), each=bool(chosen.get("each")))
    if now:                                               # (the cells say another mark than the first lines did: read so)
        form = _Form(path, header, now)
        df = _read_csv_loose(path, form)
    said = _own_marks(df, _read_csv_loose(path, form, as_text=True), own, form.names, chosen.get("marks")) if own else []
    df = _as_meant(df, path, lines, {**({"marks": said} if said else {}), **_laid(df, form.header + form.nameless, form.units, form.unit_cells, form.first, header), **({"nameless": True} if form.nameless else {}),
                                     **({"comma": True} if form.decimal == "," and not (said and "." in own.values()) else {}), **({"asks": ask} if ask else {})}, empty_ok, chosen, blank, form.decimal == ",", form.names, [c.strip() for c in form.cells[form.header]] if 0 <= form.header < len(form.cells) and not form.nameless else [])
    if big:
        # the Parquet copy is for the next time: written beside the work, not before the table opens (owner,
        # 2026-12-06: an 800 MB file took long - the copy was a third of it); the table is read only, never changed
        th = threading.Thread(target=_write_cache, args=(df, _cache_path(path, sorted(chosen.items(), key=str))), daemon=True, name="sweep-cache")
        th.start()
        _WRITING[:] = [x for x in _WRITING if x.is_alive()] + [th]
    return df


def _own_marks(df: pd.DataFrame, text: pd.DataFrame, own: Dict[int, str], names: Sequence[str], given: Optional[Dict[str, str]]) -> List[Dict[str, Any]]:
    """The columns that have a decimal mark of their own read with it (in place), from their cells as they are written (`text`): [{columns, cell, read}] of those a person said."""
    said: Dict[Tuple[str, bool], Dict[str, Any]] = {}
    for i, mark in own.items():
        was = text.iloc[:, i].astype(object)
        now = readings.with_mark(was, mark)
        num = pd.to_numeric(now, errors="coerce")
        df.isetitem(i, num if num.notna().sum() == now.notna().sum() else now)
        name = names[i] if i < len(names) and names[i] else str(df.columns[i])
        cell = next((x.strip() for x in was if isinstance(x, str) and re.fullmatch(r"\s*[-+]?[1-9]\d{0,2}[.,]\d{3}\s*", x)), None)
        if name in (given or {}) and cell:
            here = said.setdefault((mark, mark in cell), {"columns": [], "cell": cell, "read": cell.replace(",", ".") if mark in cell else re.sub(r"[.,]", "", cell)})
            here["columns"].append(name)
    return list(said.values())


def _sheet(path: str, name: Optional[str]) -> str:
    """The sheet that is read: the one chosen, else the first."""
    names = [str(x) for x in pd.ExcelFile(path).sheet_names]
    if name is not None and name not in names:
        raise SweepError(f"The file has no sheet called {name!r}: it has {', '.join(names[:12])}.")
    return name if name is not None else names[0]


def _percents(path: str, sheet: str, first: int, df: pd.DataFrame) -> List[Dict[str, Any]]:
    """The columns an Excel sheet shows in percent: 54.6% there is the number 0.546, and it stays that number (a limit set before still means what it
    meant) - and is said, with a cell. first: the row of the first run (0-based)."""
    if not path.lower().endswith(".xlsx") or os.path.getsize(path) > 5 << 20 or not len(df):
        return []
    from openpyxl import load_workbook
    try:
        book = load_workbook(path, read_only=True)
        rows = list(book[sheet].iter_rows(min_row=first + 1, max_row=first + 20))
        book.close()
    except Exception:                                      # noqa: BLE001 - only a remark is lost
        return []
    out = []
    for j, name in enumerate(df.columns):
        cell = next((r[j] for r in rows if j < len(r) and isinstance(r[j].value, (int, float)) and "%" in str(getattr(r[j], "number_format", ""))), None)
        if cell is not None:
            out.append({"column": str(name), "shown": f"{cell.value * 100:.4g}%", "read": float(cell.value)})
    return out


def _laid(df: pd.DataFrame, at: int, units: Optional[int], cells: List[str], first: int, chosen: Optional[int]) -> Dict[str, Any]:
    """What of the file's first lines is no run, by its rows."""
    out: Dict[str, Any] = {}
    if at != first or chosen is not None:
        out["header"] = {"row": at + 1, **({"chosen": True} if chosen is not None else {})}
    if units is not None:
        out["units"] = {"row": units + 1, "of": {str(c): u.strip() for c, u in zip(df.columns, cells) if u.strip()}}
    return out


def _plain_again(df: pd.DataFrame, commas: bool) -> pd.DataFrame:
    """After a row that is no run was taken out: a column its word had made words is numbers again, when all the rest are."""
    for i in layout.text_columns(df):
        col = df.iloc[:, i].astype(object)
        num = pd.to_numeric(col, errors="coerce")
        if commas and point_thousands(_texts(col)):       # (1.357 is a thousand and more)
            continue
        df.isetitem(i, num if num.notna().sum() == col.notna().sum() else col)
    return df


def _as_meant(df: pd.DataFrame, path: str, lines: np.ndarray, laid: Dict[str, Any], empty_ok: bool, chosen: Dict[str, Any], blank: Any = (), commas: bool = False, names: Sequence[str] = (), own: Sequence[str] = ()) -> pd.DataFrame:
    """The rows as read, as the person who made them means them; what was noticed, by the rows of the file as a spreadsheet counts them.
    lines: the file's row of each; blank: the empty lines under the names; commas: a comma is the decimal mark; names: the columns', as `layout.names_of` has them, own: as they stand in their line."""
    df.attrs = {}
    asks: List[Dict[str, Any]] = laid.pop("asks", [])
    was = {}
    if names and not laid.get("nameless"):
        old = [str(c) for c in unique_names(name_columns(df)).columns]
        new = [n or f"column {i + 1}" for i, n in enumerate([*names, *[""] * (len(old) - len(names))][:len(old)])]
        if len(set(new)) == len(new) and new != [str(c) for c in df.columns]:
            df.columns = new
            was = {a: b for a, b in zip(old, new) if a != b}
        if (laid.get("units") or {}).get("of"):
            laid["units"]["of"] = {was.get(str(k), str(k)): v for k, v in laid["units"]["of"].items()}
    again, other = layout.named_again(df, own) if len(df) > 2 else (np.zeros(0, np.int64), None)
    if other is not None or len(again):
        laid = {**laid, **({"second": {"row": int(lines[other])}} if other is not None else {}), **({"names_again": {"n": int(len(again)), "row": int(lines[again[0]])}} if len(again) else {})}
        keep = np.setdiff1d(np.arange(len(df) if other is None else other), again)
        df, lines = _plain_again(df.iloc[keep].reset_index(drop=True), commas), lines[keep]
    out = {r: k for r, k in layout.left_out(df, lambda c: numbers_of(_undress(c)[0], commas)).items() if int(lines[r]) not in (chosen.get("keep") or [])}
    out.update({r: "chosen" for r in np.flatnonzero(np.isin(lines, chosen.get("drop") or [])).tolist()})
    over: List[Optional[str]] = []
    if out:
        rows = sorted(out)
        first = {r: next((str(x).strip()[:40] for x in df.iloc[r] if pd.notna(x) and str(x).strip()), "") for r in rows}
        laid = {**laid, "left": [{"row": int(lines[r]), "kind": out[r], "first": first[r]} for r in rows[:LEFT_SHOWN]], **({"left_n": len(rows)} if len(rows) > LEFT_SHOWN else {})}
        heads = {r: first[r] for r in rows if out[r] == "heading"}
        above: List[Optional[str]] = []
        for r in range(len(df)):
            above.append(heads.get(r, above[-1] if above else None))
        kept = np.setdiff1d(np.arange(len(df)), rows)
        df, lines = _plain_again(df.iloc[kept].reset_index(drop=True), commas), lines[kept]
        over = [above[r] for r in kept]
    raw = len(df)
    df, dropped = tidy(df, commas, chosen.get("cells"))
    bounds = df.attrs.get("bounds")
    notes, signs, words = df.attrs.get("not_numbers"), df.attrs.pop("signs", None), dict(df.attrs.get("words") or {})
    if df.attrs.get("kept_words"):
        laid = {**laid, "words": df.attrs["kept_words"]}
    if df.attrs.get("undressed"):
        laid = {**laid, "undressed": df.attrs["undressed"]}
    kept = np.delete(lines, dropped) if len(dropped) else lines
    if df.shape[0] == 0 and not empty_ok:
        raise SweepError("The table has column names but every row is empty. Add one row per run and open it again." if raw or out else
                         "The table has a header line but no rows. Add one row per run and open it again.")
    named = name_columns(df)
    to = {str(a): str(b) for a, b in zip(df.columns, named.columns)}
    df = unique_names(named)
    none, more, at = readings.codes(df, chosen.get("missing"))
    asks = [*asks, *more]
    if none:
        laid = {**laid, "missing": [{**x, "row": int(kept[x.pop("at")])} for x in none]}
        words.update({c: sorted({*(words.get(c) or []), *map(int, v)}) if c not in words or words[c] is not None else None for c, v in at.items()})
    fill = chosen.get("fill")
    same, maybe = layout.same_as_above(df, bool(fill), [to.get(c, c) for c in words]) if fill is not False else ([], [])
    if maybe:
        laid = {**laid, "blanks": {"columns": maybe, "cells": int(df[maybe].isna().sum().sum())}}
        asks = [*asks, {"code": "q_blanks", "args": {"columns": maybe, "k": laid["blanks"]["cells"]}, "options": [{"fill": True}, {"fill": False}], "now": 1}]
    if same:
        laid = {**laid, "filled": layout.fill(df, same)}
    if over and (not maybe or chosen.get("blocks") is not None):      # (first what the blanks mean: the combinations hang on it)
        df, more, made = readings.blocks(df, [x for i, x in enumerate(over) if i not in set(dropped.tolist())], chosen.get("blocks"))
        asks = [*asks, *more]
        if made:
            laid = {**laid, "blocks": {"column": str(df.columns[0])}}
    joined, more = readings.join_labels(df, chosen.get("join"))
    joined += readings.join_similar(df) if chosen.get("similar") else []
    asks = [*asks, *more, *(readings.grid(df, chosen.get("similar")) if not more else [])]
    if joined:
        laid = {**laid, "joined": joined}
    if asks:
        laid = {**laid, "asks": asks}
    where = sorted({int(x) for x in blank if not len(kept) or x < kept[-1]} | {int(lines[i]) for i in dropped if not len(kept) or lines[i] < kept[-1]}) if blank or len(dropped) else []
    text = os.path.splitext(path)[1].lower() in (".csv", ".tsv", ".txt") and os.path.getsize(path) <= LINES_SCAN_MAX
    n = len(where) if text else len(dropped)
    df.attrs = {"skipped": {"rows": n, "where": [{"file": os.path.basename(path), "lines": where[:SKIPPED_LINES_SHOWN] if text else []}] if n else []}}
    if notes:
        df.attrs["not_numbers"] = [{**x, "column": to.get(x["column"], x["column"]), "row": int(lines[x["row"] - 2]), **({"rest": {**x["rest"], "row": int(lines[x["rest"]["row"] - 2])}} if x.get("rest") else {}), **({"bounds": [{**y, "row": int(lines[y["row"] - 2])} for y in x["bounds"]]} if x.get("bounds") else {})} for x in notes]
    if bounds:
        df.attrs["bounds"] = {to.get(c, c): xs for c, xs in bounds.items()}
    if words:
        df.attrs["words"] = {to.get(c, c): at for c, at in words.items()}
    units = {**{to.get(c, c): u for c, u in (laid.get("units") or {}).get("of", {}).items()}, **(signs or {}), **{x["column"]: x["unit"] for x in laid.get("undressed") or [] if x.get("unit")},
             **{str(k): str(v) for k, v in (chosen.get("units") or {}).items()}}
    if units:
        df.attrs["units"] = units
    if was:
        df.attrs["was"] = was
    if as_words := [c for c, x in (chosen.get("cells") or {}).items() if x == "words" and c in df.columns]:
        laid = {**laid, "as_words": as_words}
    if yesno := [c for c, x in (chosen.get("cells") or {}).items() if x == "yesno" and c in df.columns]:
        laid = {**laid, "yesno": yesno}
    if laid:
        df.attrs["layout"] = laid
    if chosen.get("join") is False:
        df.attrs["apart"] = True
    _twice(df, kept)
    return df


LEFT_SHOWN = 20


def _no_result(t: str) -> bool:
    return bool(_FAILED.fullmatch(t)) or t.lower() in _NONE


def _dressed(cells: Any) -> bool:
    """Is it worth a look: a cell with a digit and a sign, a bracket or a letter."""
    return any(isinstance(x, str) and re.search(r"\d.*[^\d\s.,eE%+-]|\(", x) for x in cells[:50])


def _undress(col: pd.Series) -> Tuple[pd.Series, Dict[str, Any]]:
    """A column of text whose cells are numbers with something about them ("11.62 \u00b1 0.2", "(0.4)", "3.2 bar"), as the numbers alone."""
    to, how = undressed(_texts(col).tolist(), layout.is_unit, _no_result, layout.is_number)
    return (col.astype(object).map(lambda x: to.get(x, x)), how) if to else (col, {})


# what a file begins with that is no table, whatever it is called
_OTHER_FILES = ((b"%PDF", "a PDF document"), (b"\x89PNG", "a picture"), (b"\xff\xd8\xff", "a picture"), (b"GIF8", "a picture"), (b"{\\rtf", "a text document"), (b"MZ", "a program"), (b"\x7fELF", "a program"))


def not_a_table(path: str) -> None:
    """A file that is no table whatever its name says - a letter, a web page saved as .xls, a PDF - is refused in plain words."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".csv", ".tsv", ".txt", ".xlsx", ".xls"):
        return
    with open(path, "rb") as f:
        head = f.read(1 << 16)
    kind = next((k for b, k in _OTHER_FILES if head.startswith(b)), "")
    start = head[:3000].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if not kind and (start.startswith((b"<!doctype", b"<html", b"<table", b"<head", b"<body", b"<?xml", b"<meta")) or b"<html" in start and b"<" == start[:1]):
        kind = "a web page"
    if not kind and ext in (".csv", ".tsv", ".txt") and head.startswith((b"PK\x03\x04", b"\xd0\xcf\x11\xe0")):
        kind = "an Excel or a Word file with another name"
    if not kind and ext in (".xlsx", ".xls") and head and not head.startswith((b"PK\x03\x04", b"\xd0\xcf\x11\xe0")):
        kind = "text with an Excel name"
    if not kind and ext in (".csv", ".tsv", ".txt") and not head.startswith((b"\xff\xfe", b"\xfe\xff")):
        kind = "a program's own file" if b"\x00" in head else "a text" if _is_prose(head, os.path.getsize(path) > len(head)) else ""
    if kind:
        raise SweepError(f"This file is not a table: it is {kind}. Open a CSV or an Excel file with the names of the columns in one row and a run in each row under it.")


def _is_prose(head: bytes, more: bool) -> bool:
    """Sentences: no line of it has two numbers in it, and most have several words."""
    text = head.decode("utf-8", "replace").splitlines()
    text = [x.strip() for x in (text[:-1] if more else text) if x.strip()][:200]
    if len(text) < 2:
        return bool(text) and len(text[0].split()) > 6 and not re.search(r"[,;\t]", text[0])
    cells = [re.split(r"[,;\t]", x) for x in text]
    if any(sum(layout.is_number(c) for c in r if c.strip()) >= 2 for r in cells) or sum(bool(r[1:]) and any(layout.is_number(c) for c in r if c.strip()) for r in cells) > 1:
        return False
    numbers = sum(layout.is_number(x) for x in text)
    return numbers < .5 * (len(text) - 1) and sum(len(x.split()) >= 3 for x in text) >= max(1, .3 * len(text)) and len({len(r) for r in cells}) > 1


# ------------------------------------------------------------------ B4: tolerant reading

LINES_SCAN_MAX = 64 << 20      # a file up to this size is scanned for the line numbers of what was skipped
_WS = np.array([32, 9, 13], dtype=np.uint8)      # space, tab, CR: a line of only these is skipped by the readers


def _is_parse_error(e: Exception) -> bool:
    return (HAVE_ARROW and isinstance(e, pa.ArrowInvalid)) or isinstance(e, pd.errors.ParserError)


def _read_csv_loose(path: str, form: Optional["_Form"] = None, as_text: bool = False) -> pd.DataFrame:
    """The slower reader that skips a line of spaces (pyarrow wants every line to have every column). as_text: its cells as they are written."""
    f = form or _Form(path)
    if as_text:
        if f.nameless:
            return pd.read_csv(path, sep=f.delim, dtype=str, header=None, skiprows=f.skip or None, keep_default_na=False, na_values=_EMPTY, encoding=f.encoding.replace("utf-8-sig", "utf-8"))
        return read_csv_rows(path, sep=f.delim, dtype=str, skip_blank_lines=True, keep_default_na=False, na_values=_EMPTY, encoding=f.encoding.replace("utf-8-sig", "utf-8"), **({"skiprows": f.skip} if f.skip else {}))
    if f.nameless:
        df = pd.read_csv(path, sep=f.delim, decimal=f.decimal, header=None, skiprows=f.skip or None, keep_default_na=False, na_values=_EMPTY, encoding=f.encoding.replace("utf-8-sig", "utf-8"))
        return df.set_axis([f"column {i + 1}" for i in range(df.shape[1])], axis=1)
    if f.decimal == "," == f.delim:                       # (1.357 is a thousand and more, in a file of commas: its cells as they are written)
        df = read_csv_rows(path, sep=",", dtype=str, skip_blank_lines=True, keep_default_na=False, na_values=_EMPTY, encoding=f.encoding.replace("utf-8-sig", "utf-8"), **({"skiprows": f.skip} if f.skip else {}))
        return _plain_again(df, True)
    return read_csv_rows(path, sep=f.delim, decimal=f.decimal, skip_blank_lines=True, keep_default_na=False, na_values=_EMPTY, encoding=f.encoding.replace("utf-8-sig", "utf-8"), **({"skiprows": f.skip} if f.skip else {}))


NOT_NUMBER_MIN = 0.9          # RB-1: a text column whose filled cells are numbers at least this much is a number column


def _is_text(col: pd.Series) -> bool:
    return isinstance(col.dtype, pd.CategoricalDtype) or col.dtype == object or pd.api.types.is_string_dtype(col.dtype)


def _texts(col: pd.Series) -> pd.Series:
    """The different cells of a text column (a category's own): enough to say how its numbers are written."""
    return pd.Series(col.cat.categories, dtype=object) if isinstance(col.dtype, pd.CategoricalDtype) else pd.Series(col.dropna().unique(), dtype=object)


TWICE_MAX = 5_000_000          # cells looked through for a row that is there twice


def _twice(df: pd.DataFrame, rows: np.ndarray) -> None:
    """The rows that repeat an earlier one in every column: attrs["twice"] = {n, row, of}. rows: the file's row of each."""
    if not len(df) or df.size > TWICE_MAX or not (again := df.duplicated().to_numpy()).any():
        return
    at = int(np.flatnonzero(again)[0])
    of = int(np.flatnonzero((df.iloc[:at].fillna("\0") == df.iloc[at].fillna("\0")).all(axis=1))[0]) if not df.iloc[at].isna().all() else 0
    df.attrs["twice"] = {"n": int(again.sum()), "row": int(rows[at]), "of": int(rows[of])}


_OTHER_MARKS = re.compile(r"\d{1,3}(,\d{3})+\.\d+|\d{1,3}(\.\d{3})+,\d+")          # both marks in one number: which is which is written


def tidy(df: pd.DataFrame, commas: bool = False, by_hand: Optional[Dict[str, str]] = None):
    """B4: a cell of only spaces is empty (NaN); a text column whose every filled cell is then a number becomes
    numbers; the rows whose every cell is empty are dropped. Column by column, no Python step per row.
    A column whose every number has one unit sign ("54.6%") is numbers, and df.attrs["signs"] = {column: "%"} keeps the sign.
    RB-1: a column that is numbers except for a few cells ("ERR", "-", "n/a" in an output) stays a number column -
    those cells are empty, and df.attrs["not_numbers"] = [{column, n, first, row}] says so (row: the first such
    row as the spreadsheet counts, the header being row 1). One text cell used to make the whole column text, and so a Scenario.
    Returns (table, the positions of the dropped rows in the table as read)."""
    notes: List[Dict[str, Any]] = list(df.attrs.get("not_numbers") or [])
    signs: Dict[str, str] = dict(df.attrs.get("signs") or {})
    words: Dict[str, np.ndarray] = {}
    bounds: Dict[str, List[List[Any]]] = {}
    kept_words: List[Dict[str, Any]] = []
    undone: List[Dict[str, Any]] = []
    commas = commas or any(decimal_commas(_texts(df.iloc[:, i])) for i in range(df.shape[1]) if _is_text(df.iloc[:, i]))
    for i in range(df.shape[1]):                     # by position: a name may appear twice
        col = df.iloc[:, i]
        own = (by_hand or {}).get(str(df.columns[i]))
        if own == "words":
            df.isetitem(i, col.where(col.isna(), col.astype(str)).astype(object))
            continue
        if own == "yesno":
            from svcore.sweep.columns import _YES, _VERDICTS
            said = col.astype(object).map(lambda x: x.strip().lower() if isinstance(x, str) else x)
            df.isetitem(i, said.map(lambda x: np.nan if not isinstance(x, str) or x not in _VERDICTS else float(x in _YES)).astype(float))
            continue
        if isinstance(col.dtype, pd.CategoricalDtype):
            cats = col.cat.categories
            if _dressed(cats) and undressed(cats, layout.is_unit, _no_result, layout.is_number)[0]:
                cats = pd.Index(["0"])                    # (its cells are numbers under what stands about them)
            if not any(isinstance(x, str) and (not x.strip() or x.strip().lower() in _NONE) for x in cats) and not numbers_of(pd.Series(cats, dtype=object), commas).notna().any():
                if cell := _unit_in_cells(pd.Series(cats, dtype=object)):
                    kept_words.append({"column": str(df.columns[i]), "cell": cell})
                    continue
                if not any(isinstance(x, str) and (_CRASHED.fullmatch(x.strip()) or _OTHER_MARKS.fullmatch(x.strip())) for x in cats):
                    continue
            col = col.astype(object)
        elif not (col.dtype == object or pd.api.types.is_string_dtype(col.dtype)):
            continue
        try:
            blank = col.str.strip().eq("").fillna(False).astype(bool)
        except (AttributeError, TypeError):            # not text after all (mixed objects)
            continue
        if blank.any():
            col = col.mask(blank)
        bare_, how = _undress(col) if _dressed(_texts(col)) else (col, {})
        if how and (own or how["kind"] != "unit" or (n_ := _texts(col).size) >= max(4, .5 * int(col.notna().sum())) and n_ > 3 or int(col.astype(str).str.contains(re.escape(how["unit"]), regex=True).sum()) == how["n"] or bool(_texts(col).astype(str).astype(object).str.fullmatch(r"-?9{3,}").any())):         # (12 mm, 14 mm again and again: the labels of an input)
            col = bare_
            undone.append({"column": str(df.columns[i]), **how})
        elif how and not _unit_in_cells(_texts(col)):     # (kept as labels, and said - whatever else stands among them)
            kept_words.append({"column": str(df.columns[i]), "cell": how["cell"]})
        num = numbers_of(col, commas)                  # ("71,959" of a spreadsheet is a number too)
        if sign := sign_of(_texts(col)):
            signs[str(df.columns[i])] = sign
        filled, good = int(col.notna().sum()), int(num.notna().sum())
        bad = filled - good
        if bad == 0:
            # nothing in it at all (every run of the round failed): empty numbers, not text - beside another round's
            # numbers it made the whole column text, and nothing could be ranked any more
            if how or blank.any() or not filled or commas and point_thousands(_texts(col)) or not pd.to_numeric(col, errors="coerce").notna().sum() == filled:
                df.isetitem(i, num)
            continue
        if good >= NOT_NUMBER_MIN * filled or (bad == 1 and good >= 4) or _measured(col, num, good, bad):
            bad_at = np.flatnonzero((col.notna() & num.isna()).to_numpy())
            at, words[str(df.columns[i])] = int(bad_at[0]), bad_at
            notes.append({"column": str(df.columns[i]), "n": bad, "first": str(col.iloc[at])[:40], "row": at + 2})
            if got := bounds_of(col, bad_at, lambda c: numbers_of(c, commas)):          # ("<0.05": what a limit may be judged by)
                bounds[str(df.columns[i])] = got
                known = {x[0] for x in got}
                notes[-1]["bounds"] = [{"cell": str(col.iloc[j]).strip()[:20], "row": j + 2, "is": [s, x]} for j, s, x in got]
                if (rest := next((int(j) for j in bad_at if int(j) not in known), None)) is not None:
                    notes[-1]["rest"] = {"first": str(col.iloc[rest])[:40], "row": rest + 2}
            df.isetitem(i, num)
            continue
        if good and num.nunique() >= .6 * good and (bool(col[num.notna()].astype(str).astype(object).str.contains(r"[.,%]", regex=True).any())
                                                      or bool(col[col.notna() & num.isna()].astype(str).astype(object).str.strip().str.fullmatch(_FAILED).any())
                                                      or good >= bad and not col[col.notna() & num.isna()].astype(str).astype(object).str.contains(r"\d", regex=True).any()):          # numbers with decimals, hardly two alike, in a column kept as words: said
            kept_words.append({"column": str(df.columns[i]), "n": good, "of": filled})
        elif not good and (cell := _unit_in_cells(_texts(col))):
            kept_words.append({"column": str(df.columns[i]), "cell": cell})
        elif not good and (own := _texts(col).astype(str).astype(object).str.strip()).str.fullmatch(_CRASHED).any() and own.str.fullmatch(_FAILED).mean() > .5:      # (a result no run gave: not a condition of words)
            kept_words.append({"column": str(df.columns[i]), "n": 0, "of": filled})
        elif not good and (alike := _texts(col).astype(str).astype(object).str.strip()).str.fullmatch(_OTHER_MARKS).mean() > .5:      # (1,380.0 in a file whose other columns say that the comma is the decimal mark)
            kept_words.append({"column": str(df.columns[i]), "mark": str(alike.iloc[0])})
        elif not good and _texts(col).astype(str).astype(object).str.fullmatch(r"\s*\(\s*\d+\s*\)\s*").any():      # ((1), (2): names, or below zero? said)
            kept_words.append({"column": str(df.columns[i]), "n": 0, "of": filled})
        if (none := col.str.strip().str.lower().isin(_NONE).fillna(False).astype(bool)).any() or blank.any():
            df.isetitem(i, col.mask(none))                 # (words: "n/a" says nothing; "None" may be one of them - no additive)
    empty = df.isna().all(axis=1).to_numpy() if df.shape[1] else np.zeros(len(df), dtype=bool)
    dropped = np.flatnonzero(empty)
    if len(dropped):
        df = df[~empty].reset_index(drop=True)
    df.attrs.update({**({"not_numbers": notes} if notes else {}), **({"signs": signs} if signs else {}), **({"kept_words": kept_words} if kept_words else {}), **({"undressed": undone} if undone else {}), **({"bounds": _at_now(bounds, np.flatnonzero(~empty))} if bounds else {}), **({"words": _where(words, np.flatnonzero(~empty))} if words else {})})
    return df, dropped


WORDS_KEPT = 2000
SOURCE_ = "_source"


def _at_now(bounds: Dict[str, List[List[Any]]], kept: np.ndarray) -> Dict[str, List[List[Any]]]:
    """The bounds (svcore/sweep/bounds.py) by the rows of the table as it is now (kept: those left of it)."""
    now = {int(was): i for i, was in enumerate(np.asarray(kept).tolist())}
    return {c: [[now[i], s, x] for i, s, x in xs if i in now] for c, xs in bounds.items()}


def _where(words: Dict[str, Any], kept: np.ndarray) -> Dict[str, Optional[List[int]]]:
    """Per column the rows of the table as it is now (kept: those left of it) whose cell was a word, not blank - a result that was asked for and is not
    there is not known, where a blank one may be of a design choice that never has it (evaluate.off_branch); None: too many to list."""
    out: Dict[str, Optional[List[int]]] = {}
    for c, at in words.items():
        if at is not None:
            at = np.searchsorted(kept, np.intersect1d(np.asarray(at, dtype=np.int64), kept))
        out[c] = None if at is None or len(at) > WORDS_KEPT else [int(x) for x in at]
    return out


def _unit_in_cells(cells: pd.Series) -> str:
    """"12 mm", "14 mm": a cell of a column whose every value is a number with one unit in letters; "" of any other."""
    parts = [re.fullmatch(r"([-+]?\d[\d.,]*(?:[eE][-+]?\d+)?)\s*([^\d\s.,+-][^\d]*)", str(x).strip()) for x in cells.head(200)]
    units = {m[2].strip() for m in parts if m}
    return str(cells.iloc[0]).strip()[:20] if len(parts) > 1 and all(parts) and len(units) == 1 and layout.is_unit(next(iter(units))) else ""


_NONE = ("n/a", "na", "null", "#n/a", "#na")      # in a column of words: no word
_WORD = re.compile("[^\\d]*|\\s*[<>\u2264\u2265~=]+\\s*[-+]?[\\d.,]+\\s*%?")          # grip slipped, FAIL, n/a; <0.5, > 900


_FAILED = re.compile("[<>\u2264\u2265]\\s*[-+]?[\\d.,]+\\s*%?|n/?a|n\\.a\\.|null|none|nil|[-\u2013\u2014?*x]+|#n/a|err(?:or)?|fail(?:ed)?|time[- ]?out|crash(?:ed)?|inf|-inf|over(?:load|flow|range)|not measured|no data|missing", re.I)

_CRASHED = re.compile(r"err(?:or)?|fail(?:ed)?|time[- ]?out|crash(?:ed)?|over(?:load|flow|range)", re.I)


def _measured(col: pd.Series, num: pd.Series, good: int, bad: int) -> bool:
    """A measurement with many cells that failed: at least half are numbers, hardly two alike, and the rest are words or "less than" -
    not a list of names some of which are numbers ("none", 5, 10 of an additive; 304, 316L of an alloy)."""
    if good < 2 or num.nunique() < .6 * good:
        return False
    left = col[col.notna() & num.isna()].astype(str).astype(object).str.strip()
    if left.str.fullmatch(_FAILED).all():                 # (words that can only stand for a result that is not there)
        return True
    if good < max(4, bad):
        return False
    return bool(col[col.notna() & num.isna()].astype(str).astype(object).str.fullmatch(_WORD).all())


def line_kinds(data: bytes, tabs: bool = False):
    """The lines of a text, 1-based, vectorised: (the lines a CSV reader makes a row of - any byte other than space,
    tab and CR -, the lines of nothing but those before the last such line). A file's trailing newlines are not
    counted. tabs: the cells are separated by tabs - a line of them is a row of empty cells, as ",,," is."""
    a = np.frombuffer(data, dtype=np.uint8)
    nl = np.flatnonzero(a == 10)
    ends = np.append(nl, len(a))
    starts = np.insert(nl + 1, 0, 0)
    cs = np.concatenate(([0], np.cumsum(~(np.isin(a, _WS[_WS != 9] if tabs else _WS) | (a == 10)))))
    has = cs[ends] - cs[starts] > 0
    numbers = np.arange(1, len(starts) + 1)
    rows = numbers[has]
    last = rows[-1] if len(rows) else 0
    return rows, numbers[(~has) & (numbers < last)]


SKIPPED_LINES_SHOWN = 20       # line numbers listed per file (the count says how many in all)


def skipped_merge(parts) -> dict:
    """Several reads' skipped notes as one."""
    rows = sum(int(p.get("rows") or 0) for p in parts if p)
    return {"rows": rows, "where": [w for p in parts if p for w in p.get("where") or []]}


_WRITING: list = []


def wait_cache(timeout: float = 60.0) -> None:
    """The Parquet copies being written, finished (the tests; a copy is never needed to open a table)."""
    while _WRITING:
        _WRITING.pop().join(timeout)


def _write_cache(df: pd.DataFrame, target: str) -> None:
    tmp = f"{target}.{threading.get_ident()}.part"
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        pq.write_table(pa.Table.from_pandas(df, preserve_index=False), tmp, compression="zstd")
        os.replace(tmp, target)
    except Exception:                   # no room for the copy (or the app closing): the table is open all the same
        try:
            os.remove(tmp)
        except OSError:
            pass




TABLE_EXTS = (".csv", ".tsv", ".txt", ".parquet", ".pq", ".xlsx", ".xls")


def read_folder(folder: str) -> pd.DataFrame:
    """A folder of statistics files (one per run, or a few rows each): read and stacked. Columns
    missing in some files are left empty there; `_file` says where each row came from."""
    names = sorted(n for n in os.listdir(folder) if n.lower().endswith(TABLE_EXTS) and not n.startswith("."))
    if not names:
        raise SweepError("No table files in this folder (CSV, Parquet or Excel).")
    parts = []
    for n in names:
        try:
            d = read_table(os.path.join(folder, n), use_cache=False, empty_ok=True)   # B4: a header only = no rows
        except Exception as e:          # one bad file: say which
            raise SweepError(f"{n}: {e}") from None
        d["_file"] = n
        parts.append(d)
    out = pd.concat(parts, ignore_index=True, sort=False)
    if out.empty:
        raise SweepError("The folder's table files have a header line but no rows. Add one row per run and open it again.")
    out.attrs = {}
    out, _ = tidy(out)                  # RB-1: one file's "ERR" in a column of numbers - the column stays numbers
    file = out["_file"].tolist()                          # (a word in a file of one row: known for one only beside the others)
    own = [{**x, "table": (n := file[x["row"] - 2]), "row": x["row"] - file.index(n)} for x in out.attrs.pop("not_numbers", [])]
    _carry(out, parts, names)
    if own:
        out.attrs["not_numbers"] = [*(out.attrs.get("not_numbers") or []), *own]
    out.attrs["skipped"] = skipped_merge([p.attrs.get("skipped") for p in parts])
    return out


# EV0a: a folder of rows per run or a folder of recordings, told apart by itself. A recording format that is not a
# table (.bin, .ulg, .mat ...) is a recording; a table file with a few rows is a run's results, one with many rows a
# recording when it reads as a time series (WP-D3: a sweep's whole table - many rows, a row per run, no time - is
# runs: examples/sweeps and examples/drones were summed up as recordings and their Columns read *Measures*, with no
# Next runs). "ask" when the folder holds both kinds or the files disagree.
FEW_ROWS = 50          # at most this many rows in each table file: a file per run (one row, or a few)
_PEEK_FILES = 8        # the table files looked at (the first ones by name)
_PEEK_ROWS = 200       # the rows of a long table file read to tell a time series from a table of runs


def _rows_upto(path: str, cap: int) -> int:
    """The data rows of a table file, counted up to `cap` (+1 for "more"); text files by their lines."""
    if path.lower().endswith((".csv", ".tsv", ".txt")):
        n = 0
        with open(path, "rb") as f:
            for line in f:
                if line.strip():
                    n += 1
                if n > cap + 1:
                    break
        return max(0, n - 1)        # the header line
    try:
        return len(read_table(path, use_cache=False))
    except Exception:
        return 0


def _time_series(path: str) -> bool:
    """A long table file is a recording when it has a time: a column named as one (csv_loader.TIME_NAMES), else a first
    column of numbers that only goes up (not named as a run's number). A sweep's table - its first column a run id, a
    parameter or a scenario, its values repeated - is not."""
    from svcore.csv_loader import TIME_NAMES
    try:
        if path.lower().endswith((".csv", ".tsv", ".txt")):
            d = pd.read_csv(path, nrows=_PEEK_ROWS, sep=None, engine="python")
        else:
            d = read_table(path, use_cache=False).head(_PEEK_ROWS)
    except Exception:
        return True                     # unreadable here: as before (a long file is a recording)
    if any(str(c).strip().lower() in TIME_NAMES for c in d.columns):
        return True
    if not len(d.columns):
        return False
    name = str(d.columns[0]).strip().lower()
    if name in ("id", "run", "index", "idx", "#", "n", "no", "case", "sample", "row") or name.endswith(("_id", " id", "_no", "_index")):
        return False                    # a run's number counts up too: not a time
    from svcore.sweep.columns import guess_from_names
    if guess_from_names([str(c) for c in d.columns]).get(str(d.columns[0])) == "param":
        return False                    # an input by its name (Kp), in order: a sweep's table
    first = pd.to_numeric(d.iloc[:, 0], errors="coerce").to_numpy(dtype=float)
    return len(first) > 1 and bool(np.isfinite(first).all()) and bool(np.all(np.diff(first) > 0))


def folder_kind(folder: str) -> dict:
    """{kind: runs | recordings | ask | none, tables, recordings}: what *Open a file or a folder* does with it."""
    from svcore.summary import DATA_EXTS
    names = sorted(n for n in os.listdir(folder) if not n.startswith(".") and os.path.isfile(os.path.join(folder, n)))
    tables = [n for n in names if n.lower().endswith(TABLE_EXTS)]
    other = [n for n in names if n.lower().endswith(DATA_EXTS) and not n.lower().endswith(TABLE_EXTS)]
    few = many = 0
    for n in tables[:_PEEK_FILES]:
        path = os.path.join(folder, n)
        if _rows_upto(path, FEW_ROWS) <= FEW_ROWS or not _time_series(path):
            few += 1                    # a run's results, or a whole table of runs
        else:
            many += 1
    if not tables and not other:
        kind = "none"
    elif few and not many and not other:
        kind = "runs"
    elif not few and (many or other):
        kind = "recordings"
    else:
        kind = "ask"
    out = {"kind": kind, "tables": len(tables), "recordings": len(other) + (len(tables) if kind == "recordings" else 0)}
    if kind in ("runs", "ask") and tables:
        files = [os.path.join(folder, n) for n in tables]
        out.update(each="table" if _whole_tables(files) else "run", files=files if len(files) <= MOST_TABLES else [])
    return out


MOST_TABLES = 20       # more files than this are a file per run: nobody ticks so many tables


def _whole_tables(files: List[str]) -> bool:
    """Is each file a table of its own (a design's runs: its inputs vary inside it), or one run's rows - a few, or a row
    per scenario, with the run's own inputs the same all through the file and others in the next one?"""
    if not 1 < len(files) <= MOST_TABLES:
        return False
    from svcore.sweep.columns import describe
    seen: Dict[str, List[Any]] = {}                          # a number that does not change inside a file: its value in each
    for f in files[:_PEEK_FILES]:
        try:
            d = read_table(f, use_cache=False).head(_PEEK_ROWS)
        except Exception:                                    # said when it is opened
            continue
        varies = any(c["role"] in ("param", "hold") and c["distinct"] > 1 for c in describe(d))
        if len(d) < 5 or (len(d) < 20 and not varies):
            return False
        for c in d.columns:
            if pd.api.types.is_numeric_dtype(d[c]) and d[c].nunique() == 1:
                seen.setdefault(str(c), []).append(d[c].iloc[0])
        if (len(d) < 20 or not varies) and any(len(v) > 1 and len(set(v)) == len(v) for v in seen.values()):
            return False
    return True


CHOSEN = ("header", "decimal", "marks", "each", "fill", "keep", "drop", "join", "similar", "missing", "blocks", "units", "cells", "sheet")              # how a file is read, when a person says it (a recipe's `read`)


def read_any(path: str, read: Optional[Dict[str, Any]] = None) -> pd.DataFrame:
    if os.path.isdir(path):
        return read_folder(path)
    chosen = {k: v for k, v in (read or {}).items() if k in CHOSEN and v is not None}
    # A study asks for the tables of all its rounds at every step (453 readings of 8 files in the demo): what a file means is kept by what
    # is written in it - not by its time, which a program that writes the same file again twice in a moment does not change
    if not os.path.isfile(path) or os.path.getsize(path) >= CACHE_MIN_BYTES:       # (a big one has its copy on the disk)
        return read_table(path, **chosen)
    with open(path, "rb") as f:
        data = f.read()
    key = ("table", os.path.abspath(path), hashlib.blake2b(data, digest_size=16).digest(), repr(sorted(chosen.items())))
    df = MEMCACHE.get(key)
    if df is None:
        df = read_table(path, **chosen)
        MEMCACHE.put(key, df.copy(), "table", nbytes=8 * len(data) + 1024)
        return df
    return df.copy()                                      # (its attrs too: whoever asked may change both)


def from_rows(columns, rows) -> pd.DataFrame:
    """A table handed over as rows (another part of the app, e.g. Runs x conditions)."""
    seen: dict = {}
    names = []
    for c in columns:                   # one name per column: "mass" twice would make df[c] a table
        k = seen[c] = seen.get(c, 0) + 1
        names.append(c if k == 1 else f"{c} ({k})")
    df = pd.DataFrame(rows, columns=names)
    for c in df.columns:                # numbers as numbers
        conv = pd.to_numeric(df[c], errors="coerce")
        if conv.notna().sum() == df[c].notna().sum():
            df[c] = conv
    if df.empty:
        raise SweepError("The table is empty.")
    return df


def merge(base: pd.DataFrame, more: pd.DataFrame, keys, prefer: str = "new", base_name: str = "", more_name: str = ""):
    """Two result tables as one: the rows of both, the columns of either (missing ones empty), a
    `_source` column saying which table each row came from. Where both ran the same run (the same
    values in `keys` - the parameters and must-hold-across columns), prefer="new" keeps the second
    table's row, "old" the first's, "both" keeps both. Returns (table, rows added, rows replaced)."""
    a, b = base.copy(), more.copy()
    if "_source" not in a.columns:
        a["_source"] = base_name or "1"
    b["_source"] = more_name or "2"
    keys = [k for k in (keys or []) if k in a.columns and k in b.columns]
    replaced = 0
    if keys and prefer in ("new", "old"):
        ka = a[keys].astype(str).agg("\u241f".join, axis=1) if len(keys) > 1 else a[keys[0]].astype(str)
        kb = b[keys].astype(str).agg("\u241f".join, axis=1) if len(keys) > 1 else b[keys[0]].astype(str)
        if prefer == "new":
            dup = ka.isin(set(kb))
            replaced = int(dup.sum())
            a = a[~dup]
        else:
            dup = kb.isin(set(ka))
            replaced = int(dup.sum())
            b = b[~dup]
    out = pd.concat([a, b], ignore_index=True, sort=False)
    return out, int(len(out) - len(base)), replaced


def combine(parts, names, how: str = "concat", keys=None, source: str = "", dedupe: bool = False, doubles=None) -> pd.DataFrame:
    """Several result tables as ONE new table (the owner's Data step, 2026-11-02): the parts stay as
    they are. `how`:
      concat - the rows of every part; a column missing in a part is empty (NaN) there.
      join   - one row per value of `keys` (an outer join): the parts' other columns side by side; a
               column in two parts gets the part's name after it (`roll [b.csv]`).
    `source`: a column with the part's name on each row (concat only; "" = none). `dedupe`: rows that
    are the same in every column - the source apart - are kept once. `doubles` (rule O, concat only): {"keys": the chosen
    values and the scenarios, "keep": "both" | [names, the first wins] | "apart"} - a combination that is in two parts is
    counted once when its results are the same, else as `keep` says (svcore/sweep/doubles.py); `dedupe` is then about the
    equal rows inside one part. Without it (a recipe of before): every row of every part."""
    if len(parts) < 2:
        raise SweepError("Choose at least two tables to merge.")
    names = [str(n) for n in names]
    if how == "join":
        keys = [k for k in (keys or [])]
        if not keys:
            raise SweepError("Choose the key columns to join on.")
        for p, n in zip(parts, names):
            missing = [k for k in keys if k not in p.columns]
            if missing:
                raise SweepError(f"{n} has no column {missing[0]!r} - join on columns every table has.")
        others: dict = {}
        for p in parts:
            for c in p.columns:
                if c not in keys:
                    others[c] = others.get(c, 0) + 1
        out = None
        for p, n in zip(parts, names):
            q = p.drop_duplicates(subset=keys, keep="last") if p.duplicated(subset=keys).any() else p
            q = q.rename(columns={c: f"{c} [{n}]" for c in q.columns if c not in keys and others.get(c, 0) > 1})
            out = q if out is None else out.merge(q, on=keys, how="outer", sort=False)
        assert out is not None
        out = out.reset_index(drop=True)
    else:
        frames = []
        for p, n in zip(parts, names):
            q = p.copy()
            if source:
                q[source] = n
            frames.append(q)
        out = pd.concat(frames, ignore_index=True, sort=False)
        joined = [] if any(p.attrs.get("apart") for p in parts) else readings.join_labels(out, None, [source, SOURCE_])[0]       # ("PID" here, "pid" there)
        if doubles is not None:
            out = _double_rows(parts, names, out, source, dedupe, doubles)[0]
            dedupe = False
    if dedupe:
        cols = [c for c in out.columns if how == "join" or c != source]
        out = out.drop_duplicates(subset=cols)
    kept = out.index.to_numpy()
    out = out.reset_index(drop=True)
    if out.empty:
        raise SweepError("The merged table is empty.")
    if len(names) == len(parts):
        _carry(out, parts, names)
    if how != "join" and joined:
        out.attrs["layouts"] = [*(out.attrs.get("layouts") or []), {"joined": joined}]
    if how != "join" and (words := _words_of(parts)):
        out.attrs["words"] = _where(words, kept)
        start = 0
        of: Dict[str, List[List[Any]]] = {}
        for p in parts:
            for c, xs in (p.attrs.get("bounds") or {}).items():
                of.setdefault(c, []).extend([i + start, sign, x] for i, sign, x in xs)
            start += len(p)
        if of:
            out.attrs["bounds"] = _at_now(of, kept)
    if source and how != "join":
        out.attrs["source"] = source          # SF-1: which column says the table - whatever its name (describe, only_in)
    return out


def _carry(out: pd.DataFrame, parts, names) -> None:
    """What was noticed in each part, with the part's name."""
    for key, to in (("not_numbers", "not_numbers"), ("twice", "twice_in"), ("layout", "layouts")):
        said = [{**x, "table": n} for n, f in zip(names, parts) for x in (f.attrs.get(key) if key == "not_numbers" else [f.attrs[key]] if f.attrs.get(key) else []) or []]
        if said:
            out.attrs[to] = said
    units: Dict[str, str] = {}
    if was := {k: v for f in parts for k, v in (f.attrs.get("was") or {}).items() if k not in out.columns}:
        out.attrs["was"] = was
    for f in reversed(parts):
        units.update(f.attrs.get("units") or {})
    if units:
        out.attrs["units"] = units


def _words_of(parts) -> Dict[str, Any]:
    """The cells that were words, by the rows of the parts one after another."""
    out: Dict[str, Any] = {}
    start = 0
    for f in parts:
        for c, at in (f.attrs.get("words") or {}).items():
            out[c] = None if at is None or c in out and out[c] is None else [*(out.get(c) or []), *(int(x) + start for x in at)]
        start += len(f)
    return out


def _double_rows(parts, names, out: pd.DataFrame, source: str, dedupe: bool, doubles):
    """(the parts' rows with the double ones counted as said, what to say of them): `out` is the parts one after another."""
    from svcore.sweep.doubles import BOTH, keys_of, resolve
    if not isinstance(doubles, dict):
        raise SweepError("doubles: send {keys, keep}.")
    keep = doubles.get("keep") or BOTH
    unknown = [k for k in ([] if isinstance(keep, str) else keep) if k not in names]
    if unknown or isinstance(keep, str) and keep not in ("both", "apart"):
        raise SweepError(f"Keep which rows? both, or the tables by name ({', '.join(names)}) - not {unknown[0] if unknown else keep}.")
    col = "__part"
    d = out.assign(**{col: np.repeat(np.arange(len(parts)), [len(p) for p in parts])})      # two files of one name are two
    label = [n if names.count(n) == 1 else f"{n} ({i + 1})" for i, n in enumerate(names)]
    d[col] = d[col].map(dict(enumerate(label)))
    keys = [k for k in doubles.get("keys") or [] if k != source] or keys_of(out, source)
    order = keep if isinstance(keep, str) else [x for k in keep for n, x in zip(names, label) if n == k]
    if source:
        d = d.drop(columns=source)
    d, facts = resolve(d, col, keys, order, dedupe)
    if source:
        d[source] = out.loc[d.index, source]
    return d.drop(columns=col)[list(out.columns)], {**facts, "keys": keys}


def combine_preview(parts, names, how: str = "concat", keys=None, source: str = "", dedupe: bool = False, doubles=None):
    """What a merge would give, before it is made: its rows and the columns some parts lack; `doubles`: the combinations
    that are in more than one part, in words (None: no input of theirs is the same column). Asked for or not."""
    cols = [list(p.columns) for p in parts]
    every = set(cols[0]).intersection(*cols[1:]) if cols else set()
    seen = []
    for cs in cols:
        seen += [c for c in cs if c not in seen]
    partial = [c for c in seen if c not in every]
    twice: list = []
    if how == "join":                         # O5: a key that repeats in a part would give only its last row - said, before it is made
        for p, n in zip(parts, names):
            k = [c for c in keys or [] if c in p.columns]
            d = int(p.duplicated(subset=k).sum()) if k else 0
            twice += [{"name": str(n), "rows": d}] if d else []
    try:
        rows = int(len(combine(parts, names, how, keys, source, dedupe, doubles)))
        err, facts = "", None
        if how != "join":
            block = doubles or {}
            frames = [p.drop(columns=source) if source in p.columns else p for p in parts]
            facts = _double_rows(parts, [str(n) for n in names], pd.concat(frames, ignore_index=True, sort=False), "", dedupe, block)[1]
    except SweepError as e:
        rows, err, facts = 0, str(e), None
    return {"rows": rows, "doubles": facts, "repeated": twice, "partial": partial, "common": [c for c in seen if c in every], "error": err}


def build(recipe) -> pd.DataFrame:
    """A table from its recipe - how it was made - to read it again: {"path"} (with the old in-place
    merges, {"merged": [...]}, and how the file is read when a person said it, {"read": {header, decimal, fill}}) or {"merge": {"parts": [recipe...], "names", "how", "keys", "source",
    "dedupe", "doubles"?}}."""
    if "merge" in recipe:
        m = recipe["merge"]
        parts = [build(p) for p in m["parts"]]
        return combine(parts, m.get("names") or [str(i + 1) for i in range(len(parts))], m.get("how", "concat"),
                       m.get("keys"), m.get("source", ""), bool(m.get("dedupe")), m.get("doubles"))
    if not recipe.get("path"):
        raise SweepError("This table did not come from a file.")
    df = read_any(recipe["path"], recipe.get("read"))
    for x in recipe.get("merged") or []:
        df, _, _ = merge(df, read_any(x["path"]), x.get("keys") or [], x.get("prefer", "new"),
                         os.path.basename(recipe["path"]), os.path.basename(x["path"]))
    return df


def recipe_files(recipe):
    """Every file a table is read from, in order."""
    if "merge" in recipe:
        return [f for p in recipe["merge"]["parts"] for f in recipe_files(p)]
    return [f for f in [recipe.get("path")] + [x.get("path") for x in recipe.get("merged") or []] if f]
