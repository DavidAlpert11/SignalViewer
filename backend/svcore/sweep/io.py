"""Reading a results table fast (see svcore/sweep/__init__.py)."""
import hashlib
import os
import threading

import numpy as np
import pandas as pd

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


def _read_csv(path: str) -> pd.DataFrame:
    if not HAVE_ARROW:
        return pd.read_csv(path, sep=None, engine="python")
    from svcore.csv_loader import detect_decimal_comma, detect_delimiter
    delim = detect_delimiter(path)
    if detect_decimal_comma(path, delim):        # 1,5 (a European Excel): pandas reads the decimal comma
        return pd.read_csv(path, sep=delim, decimal=",")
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


def read_table(path: str, use_cache: bool = True) -> pd.DataFrame:
    """The whole table. Big CSVs go through (and later come from) a Parquet copy in the cache."""
    if not os.path.isfile(path):
        raise SweepError(f"File not found: {path}")
    ext = os.path.splitext(path)[1].lower()
    if ext in (".parquet", ".pq"):
        return pd.read_parquet(path)
    if ext in (".xlsx", ".xls"):
        return pd.read_excel(path)
    big = use_cache and HAVE_ARROW and os.path.getsize(path) >= CACHE_MIN_BYTES
    if big:
        cp = _cache_path(path)
        if os.path.isfile(cp):
            try:
                return pd.read_parquet(cp)
            except Exception:           # a half-written copy: read the CSV again
                os.remove(cp)
    try:
        df = _read_csv(path)
    except Exception as e:
        if "empty" in str(e).lower() or "no columns" in str(e).lower():
            raise SweepError("The file is empty: it has no header line and no rows. Put the column names on the first line and one row per run, then open it again.") from None
        raise
    if df.shape[1] == 0:
        raise SweepError("The file is empty: it has no header line and no rows. Put the column names on the first line and one row per run, then open it again.")
    if df.shape[0] == 0:
        raise SweepError("The table has a header line but no rows. Add one row per run and open it again.")
    df = unique_names(df)
    if big:
        # the Parquet copy is for the next time: written beside the work, not before the table opens (owner,
        # 2026-12-06: an 800 MB file took long - the copy was a third of it); the table is read only, never changed
        th = threading.Thread(target=_write_cache, args=(df, _cache_path(path)), daemon=True, name="sweep-cache")
        th.start()
        _WRITING[:] = [x for x in _WRITING if x.is_alive()] + [th]
    return df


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
            d = read_table(os.path.join(folder, n), use_cache=False)
        except Exception as e:          # one bad file: say which
            raise SweepError(f"{n}: {e}") from None
        d["_file"] = n
        parts.append(d)
    return pd.concat(parts, ignore_index=True, sort=False)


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
    return {"kind": kind, "tables": len(tables), "recordings": len(other) + (len(tables) if kind == "recordings" else 0)}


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


def combine(parts, names, how: str = "concat", keys=None, source: str = "", dedupe: bool = False) -> pd.DataFrame:
    """Several result tables as ONE new table (the owner's Data step, 2026-11-02): the parts stay as
    they are. `how`:
      concat - the rows of every part; a column missing in a part is empty (NaN) there.
      join   - one row per value of `keys` (an outer join): the parts' other columns side by side; a
               column in two parts gets the part's name after it (`roll [b.csv]`).
    `source`: a column with the part's name on each row (concat only; "" = none). `dedupe`: rows that
    are the same in every column are kept once."""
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
    if dedupe:
        out = out.drop_duplicates(ignore_index=True)
    if out.empty:
        raise SweepError("The merged table is empty.")
    return out


def combine_preview(parts, names, how: str = "concat", keys=None, source: str = "", dedupe: bool = False):
    """What a merge would give, before it is made: its rows and the columns some parts lack."""
    cols = [list(p.columns) for p in parts]
    every = set(cols[0]).intersection(*cols[1:]) if cols else set()
    seen = []
    for cs in cols:
        seen += [c for c in cs if c not in seen]
    partial = [c for c in seen if c not in every]
    try:
        rows = int(len(combine(parts, names, how, keys, source, dedupe)))
        err = ""
    except SweepError as e:
        rows, err = 0, str(e)
    return {"rows": rows, "partial": partial, "common": [c for c in seen if c in every], "error": err}


def build(recipe) -> pd.DataFrame:
    """A table from its recipe - how it was made - to read it again: {"path"} (with the old in-place
    merges, {"merged": [...]}) or {"merge": {"parts": [recipe...], "names", "how", "keys", "source",
    "dedupe"}}."""
    if "merge" in recipe:
        m = recipe["merge"]
        parts = [build(p) for p in m["parts"]]
        return combine(parts, m.get("names") or [str(i + 1) for i in range(len(parts))], m.get("how", "concat"),
                       m.get("keys"), m.get("source", ""), bool(m.get("dedupe")))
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
