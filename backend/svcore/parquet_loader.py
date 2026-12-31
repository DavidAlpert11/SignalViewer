"""Parquet files (.parquet / .pq) - T40, read with pyarrow (already a dependency).

The time: the column the user chose (import settings), else the pandas index when the file was
written by pandas with a time / numeric index, else a column named like a time (time, t,
timestamp...) or the first date-time column; date-times become seconds from the first sample.
No time at all: the sample number. Numeric and true / false columns become signals; text and
categorical columns become states with their texts (up to MAX_STATES different values); other
types (lists, structs, binary) are listed as left out."""
import json
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from svcore import clock_parts
from svcore.mat_loader import TIME_NAMES
from svcore.models import Run, Signal
from svcore.extras import missing

MAX_STATES = 1000


class ParquetError(Exception):
    pass


def _index_column(schema) -> Optional[str]:
    """The column pandas stored its index in (None: no pandas index / a plain range)."""
    md = schema.metadata or {}
    try:
        cols = json.loads(md[b"pandas"])["index_columns"]
    except (KeyError, ValueError, TypeError):
        return None
    return cols[0] if cols and isinstance(cols[0], str) else None


def _to_seconds(col) -> Optional[np.ndarray]:
    """A time column -> float seconds (date-times: from their first value). None: not a time."""
    import pyarrow as pa
    import pyarrow.compute as pc
    t = col.type
    if pa.types.is_timestamp(t) or pa.types.is_date(t) or pa.types.is_duration(t):
        ns = pc.cast(pc.cast(col, pa.timestamp("ns")) if not pa.types.is_duration(t) else pc.cast(col, pa.duration("ns")),
                     pa.int64()).to_numpy(zero_copy_only=False).astype(np.float64)
        return (ns - np.nanmin(ns)) * 1e-9 if not pa.types.is_duration(t) else ns * 1e-9
    if pa.types.is_integer(t) or pa.types.is_floating(t):
        return col.to_numpy(zero_copy_only=False).astype(np.float64)
    return None


def _texts_of(fld) -> Optional[Dict[int, str]]:
    """W9: a state's texts written beside its codes (svcore/subset.py: the field's metadata "signalviewer_labels")."""
    raw = (fld.metadata or {}).get(b"signalviewer_labels")
    try:
        got = json.loads(raw) if raw else None
        return {int(k): str(v) for k, v in got.items()} if isinstance(got, dict) and got else None
    except (ValueError, TypeError, AttributeError):
        return None


GROUP_BYTES = 16 << 20       # PF-1: a big file is read a few columns at a time - about this much as float64 per read (Arrow holds ~2.3 times it meanwhile)
WHOLE_BYTES = 64 << 20       # ... a smaller one whole, as before (a wide file: one read, not thousands)


def _is_time_type(typ) -> bool:
    """What `_to_seconds` can read (by the column's type alone: nothing is read for the question)."""
    import pyarrow as pa
    return bool(pa.types.is_timestamp(typ) or pa.types.is_date(typ) or pa.types.is_duration(typ)
                or pa.types.is_integer(typ) or pa.types.is_floating(typ))


def _own(y: np.ndarray) -> np.ndarray:
    """The signal's own float64 array: Arrow hands a view of its buffer when it can (read-only, keeping the buffer
    alive) - copied then; an array numpy already owns is kept as it is (PF-1: no second copy)."""
    y = np.asarray(y, dtype=np.float64)
    return y if (y.flags.owndata and y.flags.writeable) else np.array(y, dtype=np.float64)


def load_parquet(path: str, display_name: str, time_column: Optional[str] = None,
                 settings: Optional[dict] = None) -> Tuple[Optional[Run], Dict[str, Any]]:
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError:
        raise ParquetError(missing("Reading Parquet", "parquet")) from None
    try:
        pf = pq.ParquetFile(path)
        schema = pf.schema_arrow
        names: List[str] = list(schema.names)
        rows = pf.metadata.num_rows
        # PF-1: a big file a few columns at a time, so the table and the signals made of it are never both whole in
        # memory (5 M rows x 20: 2.4 times the data at the peak, now about 1.1). Names that could be read as a path
        # into a nested column (a dot), or twice in the file: the whole table, as before.
        plain = len(set(names)) == len(names) and not any("." in n for n in names) \
            and all(not pa.types.is_nested(f.type) for f in schema)
        whole = None if (plain and rows * len(names) * 8 > WHOLE_BYTES) else pq.read_table(path)
    except (OSError, pa.ArrowException, ValueError) as e:
        raise ParquetError(f"This is not a Parquet file, or it is damaged ({type(e).__name__}).") from None
    report: Dict[str, Any] = {}
    if not names or rows == 0:
        return None, report

    def read(cols: List[str]):
        if whole is not None:
            return whole
        try:
            return pf.read(columns=cols)
        except (OSError, pa.ArrowException, ValueError) as e:
            raise ParquetError(f"This is not a Parquet file, or it is damaged ({type(e).__name__}).") from None

    # the time column
    tname: Optional[str] = None
    if time_column and time_column in names:
        tname = time_column
    else:
        idx = _index_column(schema)
        if idx in names and _is_time_type(schema.field(idx).type):
            tname = idx
        else:
            by_name = [n for n in names if n.lower() in TIME_NAMES and _is_time_type(schema.field(n).type)]
            dates = [n for n in names if pa.types.is_timestamp(schema.field(n).type)]
            pick = by_name or dates
            tname = pick[0] if pick else None
    t = _to_seconds(read([tname]).column(tname)) if tname else None
    if t is None:
        t = np.arange(rows, dtype=np.float64)
        report["noTime"] = True
    read_as = clock_parts.arrange(t, settings) if tname else None      # a clock that starts again, read as asked
    if tname and read_as is None:
        clock = clock_parts.find(t, (settings or {}).get("clock_spans"))
        if clock:
            report["clock"] = clock
    keep = np.isfinite(t)
    every = bool(keep.all())                # the usual file: no row is left out, so no column is copied for it
    if read_as is not None:
        report.update(read_as["report"])
        every, keep, order = True, keep, read_as["rows"]
    elif every:
        order = np.argsort(t, kind="stable") if np.any(np.diff(t) < 0) else None
    else:
        order = np.argsort(t[keep], kind="stable") if np.any(np.diff(t[keep]) < 0) else None

    def finish(y: np.ndarray) -> np.ndarray:
        if not every:
            y = y[keep]
        return y[order] if order is not None else y

    if read_as is None and tname and order is not None:
        report["sorted"] = True
    if read_as is None and not every:
        report["droppedRows"] = int((~keep).sum())
    tt = read_as["time"] if read_as is not None else _own(finish(t)) if tname else t
    sigs: Dict[str, Signal] = {}
    left_out: List[str] = []
    wanted = [n for n in names if n != tname and not n.startswith("__index_level_")]
    per = max(1, int(GROUP_BYTES // max(1, rows * 8)))
    for g in range(0, len(wanted), per if whole is None else max(1, len(wanted))):
        group = wanted[g:g + per] if whole is None else wanted
        table = read(group)
        for n in group:
            col = table.column(n)
            typ = col.type
            labels = None
            if pa.types.is_dictionary(typ):
                col = col.cast(typ.value_type)
                typ = col.type
            if pa.types.is_boolean(typ) or pa.types.is_integer(typ) or pa.types.is_floating(typ) or pa.types.is_decimal(typ):
                y = col.cast(pa.float64()).to_numpy(zero_copy_only=False)
                labels = _texts_of(schema.field(n))
            elif pa.types.is_string(typ) or pa.types.is_large_string(typ):
                vals = col.to_pylist()
                uniq = sorted({v for v in vals if v is not None})
                if len(uniq) > MAX_STATES:
                    left_out.append(f"{n} (text with {len(uniq)} different values)")
                    continue
                code = {v: i for i, v in enumerate(uniq)}
                y = np.array([code[v] if v is not None else np.nan for v in vals], dtype=np.float64)
                labels = {i: v for v, i in code.items()}
            elif pa.types.is_timestamp(typ):
                y = _to_seconds(col)          # another date-time column: seconds from its first value
                if y is None:
                    continue
            else:
                left_out.append(f"{n} ({typ})")
                continue
            del col
            sigs[n] = Signal(name=n, data=_own(finish(np.asarray(y, dtype=np.float64))), labels=labels)
        del table
    whole = None
    # Arrow's allocator keeps what it freed for the next read: handed back (a 840 MB file left 1 GB of it held)
    pa.default_memory_pool().release_unused()
    if left_out:
        report["skipped"] = left_out
    if not sigs:
        return None, report
    if read_as is not None and read_as["part"] is not None:
        part = clock_parts.free_name(read_as["settings"]["part_signal"], sigs)
        sigs[part] = Signal(name=part, data=read_as["part"])
    run = Run(file_path=path, csv_display_name=display_name, time=tt)
    run.signals = sigs
    run.compute_metadata()
    run.import_settings = {"format": "parquet", **({"time_column": tname} if tname else {}),
                           **(read_as["settings"] if read_as is not None else {})}
    run.time_source = tname
    return run, report
