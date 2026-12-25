"""Reading a results table fast (see svcore/sweep/__init__.py)."""
import hashlib
import os
import re
import threading
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from svcore.number_text import decimal_commas, numbers_of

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


def _cache_path(path: str) -> str:
    st = os.stat(path)
    key = hashlib.sha1(f"{os.path.abspath(path)}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:20]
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
        _refuse_extra_fields(src, kw.get("sep"))
        raise
    if any(issubclass(w.category, pd.errors.ParserWarning) and "Length of header" in str(w.message) for w in said):
        _refuse_extra_fields(src, kw.get("sep"))
    return df


def _refuse_extra_fields(src: Any, sep: Optional[str]) -> None:
    """Raises SweepError when a row has values past the last column name (the first such line is named)."""
    import csv
    if isinstance(src, (str, os.PathLike)):
        from svcore.csv_loader import detect_delimiter
        sep = sep or detect_delimiter(str(src))
        fh: Any = open(src, encoding="utf-8-sig", errors="replace", newline="")
        where = f"{os.path.basename(str(src))}: "
    else:
        src.seek(0)
        fh, where = src, ""
    try:
        names = 0
        rd = csv.reader(fh, delimiter=sep or ",")
        for row in rd:
            if not any(c.strip() for c in row):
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


def _read_csv(path: str) -> pd.DataFrame:
    if not HAVE_ARROW:
        return read_csv_rows(path, sep=None, engine="python")
    from svcore.csv_loader import detect_decimal_comma, detect_delimiter
    delim = detect_delimiter(path)
    if detect_decimal_comma(path, delim):        # 1,5 (a European Excel): pandas reads the decimal comma
        return read_csv_rows(path, sep=delim, decimal=",")
    table = pa_csv.read_csv(
        path,
        read_options=pa_csv.ReadOptions(use_threads=True, block_size=8 << 20),
        parse_options=pa_csv.ParseOptions(delimiter=delim),
        convert_options=pa_csv.ConvertOptions(strings_can_be_null=True, auto_dict_encode=True, auto_dict_max_cardinality=4096),
    )
    return table.to_pandas(self_destruct=True)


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


def read_table(path: str, use_cache: bool = True, empty_ok: bool = False) -> pd.DataFrame:
    """The whole table. Big CSVs go through (and later come from) a Parquet copy in the cache.
    B4: tolerant - empty lines, lines of spaces and rows whose every cell is empty are skipped, a cell of spaces is
    empty (a missing value); what was skipped is in df.attrs["skipped"] ({rows, where}). empty_ok: a file with a
    header and no rows gives a table of no rows (a folder's file), not an error."""
    if not os.path.isfile(path):
        raise SweepError(f"File not found: {path}")
    ext = os.path.splitext(path)[1].lower()
    if ext in (".parquet", ".pq", ".xlsx", ".xls"):
        # MS-1: as a CSV - the rows whose every cell is empty skipped (and said), a cell of spaces empty, a column
        # with no header named by its place
        read = pd.read_parquet(path) if ext in (".parquet", ".pq") else pd.read_excel(path)
        raw = len(read)
        df, dropped = tidy(read)
        notes = df.attrs.get("not_numbers")
        df = unique_names(name_columns(df))
        df.attrs["skipped"] = _skipped_lines(path, dropped)
        _told(df, path, dropped, notes, raw)
        if df.shape[0] == 0 and not empty_ok and len(dropped):
            raise SweepError("The table has column names but every row is empty. Add one row per run and open it again.")
        return df
    big = use_cache and HAVE_ARROW and os.path.getsize(path) >= CACHE_MIN_BYTES
    if big:
        cp = _cache_path(path)
        if os.path.isfile(cp):
            try:
                return unique_names(name_columns(pd.read_parquet(cp)))
            except Exception:           # a half-written copy: read the CSV again
                os.remove(cp)
    try:
        df = _read_csv(path)
    except Exception as e:
        if "empty" in str(e).lower() or "no columns" in str(e).lower():
            raise SweepError("The file is empty: it has no header line and no rows. Put the column names on the first line and one row per run, then open it again.") from None
        if not _is_parse_error(e):
            raise
        df = _read_csv_loose(path)      # a line of spaces between the rows: the fast reader refuses it
    if df.shape[1] == 0:
        raise SweepError("The file is empty: it has no header line and no rows. Put the column names on the first line and one row per run, then open it again.")
    raw = len(df)
    df, dropped = tidy(df)
    notes = df.attrs.get("not_numbers")
    df.attrs["skipped"] = _skipped_lines(path, dropped)
    if df.shape[0] == 0 and not empty_ok:
        raise SweepError("The table has a header line but no rows. Add one row per run and open it again.")
    df = unique_names(name_columns(df))
    df.attrs["skipped"] = df.attrs.get("skipped") or _skipped_lines(path, dropped)
    _told(df, path, dropped, notes, raw)
    if big:
        # the Parquet copy is for the next time: written beside the work, not before the table opens (owner,
        # 2026-12-06: an 800 MB file took long - the copy was a third of it); the table is read only, never changed
        th = threading.Thread(target=_write_cache, args=(df, _cache_path(path)), daemon=True, name="sweep-cache")
        th.start()
        _WRITING[:] = [x for x in _WRITING if x.is_alive()] + [th]
    return df


# ------------------------------------------------------------------ B4: tolerant reading

LINES_SCAN_MAX = 64 << 20      # a file up to this size is scanned for the line numbers of what was skipped
_WS = np.array([32, 9, 13], dtype=np.uint8)      # space, tab, CR: a line of only these is skipped by the readers


def _is_parse_error(e: Exception) -> bool:
    return (HAVE_ARROW and isinstance(e, pa.ArrowInvalid)) or isinstance(e, pd.errors.ParserError)


def _read_csv_loose(path: str) -> pd.DataFrame:
    """The slower reader that skips a line of spaces (pyarrow wants every line to have every column)."""
    from svcore.csv_loader import detect_decimal_comma, detect_delimiter
    delim = detect_delimiter(path)
    return read_csv_rows(path, sep=delim, decimal="," if detect_decimal_comma(path, delim) else ".", skip_blank_lines=True)


NOT_NUMBER_MIN = 0.9          # RB-1: a text column whose filled cells are numbers at least this much is a number column


def _is_text(col: pd.Series) -> bool:
    return isinstance(col.dtype, pd.CategoricalDtype) or col.dtype == object or pd.api.types.is_string_dtype(col.dtype)


def _texts(col: pd.Series) -> pd.Series:
    """The different cells of a text column (a category's own): enough to say how its numbers are written."""
    return pd.Series(col.cat.categories, dtype=object) if isinstance(col.dtype, pd.CategoricalDtype) else pd.Series(col.dropna().unique(), dtype=object)


TWICE_MAX = 5_000_000          # cells looked through for a row that is there twice


def _told(df: pd.DataFrame, path: str, dropped: Any, notes: Any, raw: int) -> None:
    """What was noticed, by the rows of the file as a spreadsheet counts them (the header is row 1, an empty line counts): the cells that are
    no numbers, the rows that repeat an earlier one in every column (attrs["twice"] = {n, row, of})."""
    lines = np.arange(2, raw + 2)
    if os.path.splitext(path)[1].lower() in (".csv", ".tsv", ".txt") and os.path.getsize(path) <= LINES_SCAN_MAX:
        with open(path, "rb") as f:
            its = line_kinds(f.read())[0][1:]
        lines = its if len(its) == raw else lines
    if notes:
        df.attrs["not_numbers"] = [{**x, "row": int(lines[x["row"] - 2])} for x in notes]
    if not len(df) or df.size > TWICE_MAX or not (again := df.duplicated().to_numpy()).any():
        return
    at = int(np.flatnonzero(again)[0])
    of = int(np.flatnonzero((df.iloc[:at].fillna("\0") == df.iloc[at].fillna("\0")).all(axis=1))[0]) if not df.iloc[at].isna().all() else 0
    kept = np.delete(lines, dropped) if len(dropped) else lines
    df.attrs["twice"] = {"n": int(again.sum()), "row": int(kept[at]), "of": int(kept[of])}


def tidy(df: pd.DataFrame):
    """B4: a cell of only spaces is empty (NaN); a text column whose every filled cell is then a number becomes
    numbers; the rows whose every cell is empty are dropped. Column by column, no Python step per row.
    RB-1: a column that is numbers except for a few cells ("ERR", "-", "n/a" in an output) stays a number column -
    those cells are empty, and df.attrs["not_numbers"] = [{column, n, first, row}] says so (row: the first such
    row as the spreadsheet counts, the header being row 1). One text cell used to make the whole column text, and so a Scenario.
    Returns (table, the positions of the dropped rows in the table as read)."""
    notes = list(df.attrs.get("not_numbers") or [])
    commas = any(decimal_commas(_texts(df.iloc[:, i])) for i in range(df.shape[1]) if _is_text(df.iloc[:, i]))
    for i in range(df.shape[1]):                     # by position: a name may appear twice
        col = df.iloc[:, i]
        if isinstance(col.dtype, pd.CategoricalDtype):
            cats = col.cat.categories
            if not any(isinstance(x, str) and not x.strip() for x in cats) and not numbers_of(pd.Series(cats, dtype=object), commas).notna().any():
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
        num = numbers_of(col, commas)                  # ("71,959" of a spreadsheet is a number too)
        filled, good = int(col.notna().sum()), int(num.notna().sum())
        bad = filled - good
        if bad == 0:
            # nothing in it at all (every run of the round failed): empty numbers, not text - beside another round's
            # numbers it made the whole column text, and nothing could be ranked any more
            if blank.any() or not filled or not pd.to_numeric(col, errors="coerce").notna().sum() == filled:
                df.isetitem(i, num)
        elif good >= NOT_NUMBER_MIN * filled or (bad == 1 and good >= 4):
            at = int(np.flatnonzero((col.notna() & num.isna()).to_numpy())[0])
            notes.append({"column": str(df.columns[i]), "n": bad, "first": str(col.iloc[at])[:40], "row": at + 2})
            df.isetitem(i, num)
        elif blank.any():
            df.isetitem(i, col)
    empty = df.isna().all(axis=1).to_numpy() if df.shape[1] else np.zeros(len(df), dtype=bool)
    dropped = np.flatnonzero(empty)
    if len(dropped):
        df = df[~empty].reset_index(drop=True)
    if notes:
        df.attrs["not_numbers"] = notes
    return df, dropped


def line_kinds(data: bytes):
    """The lines of a text, 1-based, vectorised: (the lines a CSV reader makes a row of - any byte other than space,
    tab and CR -, the lines of nothing but those before the last such line). A file's trailing newlines are not
    counted."""
    a = np.frombuffer(data, dtype=np.uint8)
    nl = np.flatnonzero(a == 10)
    ends = np.append(nl, len(a))
    starts = np.insert(nl + 1, 0, 0)
    cs = np.concatenate(([0], np.cumsum(~(np.isin(a, _WS) | (a == 10)))))
    has = cs[ends] - cs[starts] > 0
    numbers = np.arange(1, len(starts) + 1)
    rows = numbers[has]
    last = rows[-1] if len(rows) else 0
    return rows, numbers[(~has) & (numbers < last)]


def _skipped_lines(path: str, dropped) -> dict:
    """What a table file's reading skipped: {rows, where: [{file, lines}]} - the empty lines and the rows of empty
    cells between the header and the last row. Line numbers when the file is small enough to scan (else the count of
    the rows of empty cells only)."""
    n = int(len(dropped))
    if os.path.getsize(path) > LINES_SCAN_MAX or os.path.splitext(path)[1].lower() not in (".csv", ".tsv", ".txt"):
        return {"rows": n, "where": [{"file": os.path.basename(path), "lines": []}] if n else []}
    with open(path, "rb") as f:
        data = f.read()
    rows, blank = line_kinds(data)
    data_lines = rows[1:]                                 # the first such line is the header
    lines = [int(x) for x in blank if len(rows) and x > rows[0]]
    if len(data_lines) and len(dropped) and int(dropped.max()) < len(data_lines):
        lines += [int(data_lines[i]) for i in dropped]
    lines = sorted(set(lines))
    n = max(n, len(lines))
    return {"rows": n, "where": [{"file": os.path.basename(path), "lines": lines[:SKIPPED_LINES_SHOWN]}] if n else []}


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
    out, _ = tidy(out)                  # RB-1: one file's "ERR" in a column of numbers - the column stays numbers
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


def read_any(path: str) -> pd.DataFrame:
    return read_folder(path) if os.path.isdir(path) else read_table(path)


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
        if doubles is not None:
            out = _double_rows(parts, names, out, source, dedupe, doubles)[0].reset_index(drop=True)
            dedupe = False
    if dedupe:
        cols = [c for c in out.columns if how == "join" or c != source]
        out = out.drop_duplicates(subset=cols, ignore_index=True)
    if out.empty:
        raise SweepError("The merged table is empty.")
    if source and how != "join":
        said = [{**x, "table": n} for n, f in zip(names, frames) for x in f.attrs.get("not_numbers") or []] if len(names) == len(frames) else []
        if said:
            out.attrs["not_numbers"] = said
        twice = [{**f.attrs["twice"], "table": n} for n, f in zip(names, frames) if f.attrs.get("twice")] if len(names) == len(frames) else []
        if twice:
            out.attrs["twice_in"] = twice
        out.attrs["source"] = source          # SF-1: which column says the table - whatever its name (describe, only_in)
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
    merges, {"merged": [...]}) or {"merge": {"parts": [recipe...], "names", "how", "keys", "source",
    "dedupe", "doubles"?}}."""
    if "merge" in recipe:
        m = recipe["merge"]
        parts = [build(p) for p in m["parts"]]
        return combine(parts, m.get("names") or [str(i + 1) for i in range(len(parts))], m.get("how", "concat"),
                       m.get("keys"), m.get("source", ""), bool(m.get("dedupe")), m.get("doubles"))
    if not recipe.get("path"):
        raise SweepError("This table did not come from a file.")
    df = read_any(recipe["path"])
    for x in recipe.get("merged") or []:
        df, _, _ = merge(df, read_any(x["path"]), x.get("keys") or [], x.get("prefer", "new"),
                         os.path.basename(recipe["path"]), os.path.basename(x["path"]))
    return df


def recipe_files(recipe):
    """Every file a table is read from, in order."""
    if "merge" in recipe:
        return [f for p in recipe["merge"]["parts"] for f in recipe_files(p)]
    return [f for f in [recipe.get("path")] + [x.get("path") for x in recipe.get("merged") or []] if f]
