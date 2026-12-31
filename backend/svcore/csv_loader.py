"""
Signal Viewer - Flexible CSV Loader (large-file aware)
==========================================================
Handles various CSV formats: headers, delimiters, time columns.

Large-file support
------------------
* Fast path: multi-threaded Apache Arrow parser (if ``pyarrow`` is installed).
* Fallback: pandas C parser in chunks, converting each chunk to numeric arrays
  immediately, so the whole file never lives in memory as Python objects.
* Optional float32 storage for signals (``SV_FLOAT32=1``) - halves RAM.
  The time vector is always float64 to keep timestamp precision.
* Binary cache: big files are converted once to ``.npy`` files and later opened
  with memory-mapping (near-instant re-open, RAM is used only for what is read).
  Cache is keyed on path + size + mtime + import settings, so it never goes stale.
* Incremental append (``append_new_rows``): reads only the bytes added to the file
  since the last load - used by Smart Refresh and Streaming.

Environment variables
---------------------
SV_FLOAT32=1           store signals as float32
SV_CACHE=0             disable the binary cache
SV_CACHE_DIR=<path>    cache location (default: ~/.signalviewer_cache)
SV_CACHE_MIN_MB=<n>    only cache files larger than n MB (default 50)
SV_CACHE_MAX_GB=<n>    keep the cache under n GB: least recently used entries go first (default 5)
SV_CACHE_DAYS=<n>      entries not used for n days are removed (default 30)

The cache keeps itself small: when a file changes, its older copy is removed as the new one is
written (a CSV that is re-saved or grows used to leave a full copy behind on every change), and
size / age limits are applied then and at start. An entry an open file reads from is never removed.
"""

import logging
import hashlib
import codecs
import csv
import io
import re
import json
import os
import shutil
import time
from dataclasses import dataclass, asdict, replace
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from svcore import clock_parts
from svcore.units import suffix_unit
from svcore.models import Run, Signal
from svcore.naming import get_csv_display_name
from svcore.time_axis import scale_of as time_scale_of
from svcore.time_pairs import clean_pair, find_time_pairs, sparse_columns

try:  # optional fast parser
    import pyarrow as pa
    import pyarrow.csv as pa_csv
    HAS_PYARROW = True
except Exception:  # pragma: no cover - depends on environment
    HAS_PYARROW = False


# =============================================================================
# PROGRESS / CANCEL, TEXT CODES, FINGERPRINT - shared by every loader: svcore/load_common.py (CC21; the names stay
# importable from here, as callers and old scripts use them)
# =============================================================================

from svcore.load_common import LoadCancelled, _ctx, _progress, content_fingerprint, encode_text, set_progress_context  # noqa: E402,F401

log = logging.getLogger("signalviewer").getChild(__name__)


# =============================================================================
# CONFIG
# =============================================================================

SIGNAL_DTYPE = np.float32 if os.environ.get("SV_FLOAT32", "0") == "1" else np.float64
CACHE_ENABLED = os.environ.get("SV_CACHE", "1") != "0"
CACHE_DIR = os.environ.get("SV_CACHE_DIR", os.path.join(os.path.expanduser("~"), ".signalviewer", "cache"))
CACHE_MIN_BYTES = int(float(os.environ.get("SV_CACHE_MIN_MB", "50")) * 1024 * 1024)
CACHE_MAX_BYTES = int(float(os.environ.get("SV_CACHE_MAX_GB", "5")) * (1 << 30))
CACHE_MAX_AGE = float(os.environ.get("SV_CACHE_DAYS", "30")) * 86400
CACHE_IN_USE: Optional[Callable[[], set]] = None   # () -> entry folders open files read from (set by the app)
CACHE_FORMAT_VERSION = 5   # v3: one column-major matrix file instead of one file per signal; v4: text columns; v5: decimal comma
MAX_TEXT_STATES = int(os.environ.get("SV_MAX_TEXT_STATES", "1000"))   # more distinct texts: not a state column
CHUNK_ROWS = 500_000
DEFAULT_ENCODING = "utf-8-sig"  # strips the BOM Excel writes (otherwise "Time" -> "\ufeffTime")
TIME_NAMES = ("time", "t", "timestamp", "datetime", "time_s", "time[s]", "time (s)")


@dataclass
class CSVImportSettings:
    """Settings for CSV import"""
    has_header: bool = True
    header_row: int = 0  # 0-based row index for header (relative to after skip_rows)
    skip_rows: int = 0  # Rows to skip at start (before header)
    delimiter: Optional[str] = None  # None = auto-detect
    time_column: str = "Time"  # Name or index
    encoding: str = DEFAULT_ENCODING
    time_pairs: bool = True    # columns with a time column of their own (Speed + Speed_time ...) use it
    sparse_columns: bool = True  # a slower signal written in empty cells keeps only the rows that hold its values
    segment: Optional[int] = None  # OR-S7c: only this part of a file whose time starts again (0 = the first)
    # a clock that starts again (svcore/clock_parts.py): the parts' rows, all of them in a row, a wrapped counter
    part_rows: Optional[list] = None
    part_join: bool = False
    part_signal: Optional[str] = None
    time_unwrap: Optional[float] = None
    time_part: Optional[object] = None
    clock_spans: Optional[list] = None      # measure the clock's parts as cut here (the Time axis dialog asking)

    def to_dict(self) -> Dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Optional[Dict]) -> "CSVImportSettings":
        d = d or {}
        known = {k: d[k] for k in cls.__dataclass_fields__ if k in d}
        s = cls(**known)
        if str(s.encoding).lower().replace("-", "") == "utf8":
            s.encoding = DEFAULT_ENCODING
        return s


# =============================================================================
# HELPERS
# =============================================================================

FALLBACK_ENCODING = "cp1252"   # what a file that is not UTF-8 most likely is (Excel / Windows "ANSI")
HEBREW_ENCODING = "cp1255"     # ... and a Hebrew Windows file: the same bytes 0xE0-0xFA are the letters א-ת
_HEBREW_WORD = re.compile(rb"[\xe0-\xfa]{2,}")


def _legacy_encoding(head: bytes) -> str:
    """Windows-1255 when every non-ASCII byte of the head is a Hebrew letter (0xE0-0xFA), or a sign the two have alike (µ ° ² ±), with at least
    two letters in a row (a word) and it decodes cleanly; else Windows-1252. One accented Latin letter ("tempé", 0xE9) stays Latin."""
    high = re.sub(rb"[\xe0-\xfa]+|[\x00-\x7f]+|[\xa0-\xbf]+", b"", head)         # what is left is not a Hebrew letter or ASCII
    if not high and _HEBREW_WORD.search(head):
        try:
            head.decode(HEBREW_ENCODING)
            return HEBREW_ENCODING
        except UnicodeDecodeError:
            pass
    return FALLBACK_ENCODING


def _with_fallback_encoding(filepath: str, settings: CSVImportSettings) -> CSVImportSettings:
    """A file read with the default encoding whose first lines are not valid UTF-8 (a Latin-1 / Windows header "tempé") is read
    as Windows-1252 (Windows-1255 for Hebrew letters) instead of showing U+FFFD. A chosen encoding is never replaced."""
    if settings.encoding != DEFAULT_ENCODING:
        return settings
    try:
        with open(filepath, "rb") as f:
            head = b"".join(f.readline(1 << 16) for _ in range(5))      # the header and the first rows: a stray byte
        codecs.getincrementaldecoder("utf-8")().decode(head, final=False)   # deeper in the file stays "damaged text"
    except UnicodeDecodeError:
        enc = _legacy_encoding(head)
        log.info(f"{os.path.basename(filepath)} is not UTF-8: read as {enc}")
        return replace(settings, encoding=enc)
    except OSError:
        pass
    return settings


def _read_head_lines(filepath: str, n: int, encoding: str = DEFAULT_ENCODING, skip: int = 0) -> List[str]:
    lines = []
    with open(filepath, "r", encoding=encoding, errors="replace", newline="") as f:
        for i, line in enumerate(f):
            if i < skip:
                continue
            lines.append(line.rstrip("\r\n"))
            if len(lines) >= n:
                break
    return lines


_COMMENT = ("#", "%", "//", "'", '"#')
LEAD_MOST = 60                                           # lines above a header that are looked through


def _cells(line: str, d: Optional[str]) -> List[str]:
    return _split_line(line, d) if d and '"' in line else line.split(d)


def _begins_with_names(lines: List[str]) -> bool:
    """The first line is the table's own: names, over rows that all have as many cells and begin with a number or a time - also where the
    first rows are nearly empty, or a cell in quotes holds the delimiter (a row was taken for the names, and the names lost)."""
    rows = [x for x in lines if x.strip()]
    if len(rows) < 2 or rows[0] != lines[0] or rows[0].lstrip("\ufeff").lstrip().startswith(_COMMENT):
        return False
    for d in (",", ";", "\t", "|"):
        head = [c.strip() for c in _cells(rows[0], d)]
        if len(head) < 2 or not all(head) or any(_is_number(c) for c in head):
            continue
        # (the last line may be cut where the head was, a quoted cell may go on over it)
        if all(len(_cells(x, d)) == len(head) for x in rows[1:]) and any(_FIRST_CELL.match(_cells(x, d)[0].strip().strip('"')) for x in rows[1:3]):
            return True
    return False


_FIRST_CELL = re.compile(r"[-+]?[\d.]+([eE][-+]?\d+)?$|\d[\d,]*$|\d{1,4}[-/.:]\d{1,2}[-/.:]\d")


def lead_lines(filepath: str, encoding: str = DEFAULT_ENCODING) -> Tuple[int, List[str]]:
    """How many lines stand above the header, and what they say: comments (# % //), a title, a few words of the one who
    recorded, blank lines (GEN 7: one `#` line above the header, and the file did not open). None when the first line is
    the table's own: a commented header with numbers right under it (`# time, x, y`) is a header, and a line is above the
    table only where a table begins after it - a line of as many cells as the ones after it, numbers among them."""
    lines = _read_head_lines(filepath, LEAD_MOST, encoding)
    if _begins_with_names(lines):
        return 0, []
    best: Optional[Tuple[int, List[str]]] = None
    for k, ln in enumerate(lines[:-2]):
        if not ln.strip() or ln.lstrip().startswith(_COMMENT):
            continue
        after = [x for x in lines[k + 1:k + 6] if x.strip()]
        for d in (",", ";", "\t", "|", None):
            n = len(_cells(ln, d))
            if n < 2 or not after or d is None and re.search(r"[,;\t|]", after[0]) or any(len(_cells(x, d)) != n for x in after[:3]):
                continue
            # the names first, or numbers from the first line on; a row of units may stand between
            if any(sum(_is_number(c.strip().strip('"').replace(",", ".") if d != "," else c.strip().strip('"')) for c in _cells(x, d)) >= max(1, n // 3) for x in after[:2]):
                best = (k, lines[:k])
                break
        if best:
            break
    if best is None or not best[0]:
        return 0, []
    k, above = best
    last = next((x for x in reversed(above) if x.strip()), "")
    if _numeric_line(_split_line(lines[k], ",")) or all(_is_number(c.strip()) for c in re.split(r"[,;\t|]", lines[k]) if c.strip()):
        # numbers with no names over them: the last line above, where it has as many cells, is the names
        d = next((q for q in (",", ";", "\t", "|") if q in lines[k]), None)
        if last and len(_cells(last, d)) == len(_cells(lines[k], d)):
            k = max(i for i in range(k) if lines[i] == last)
            above = lines[:k]
        elif last and not last.lstrip().startswith(_COMMENT) and (len(_cells(last, d)) > 2 or lines[k].rstrip().endswith(d or ",")):
            return 0, []                                 # names that do not fit the rows: said as it always was, never a row taken for the names
    return k, [x.strip() for x in above if x.strip()]


def _past_lead(filepath: str, settings: CSVImportSettings) -> Tuple[CSVImportSettings, List[str]]:
    """The settings with the lines above the header skipped, where nobody said where the header is."""
    if settings.skip_rows or settings.header_row or not settings.has_header:
        return settings, []
    try:
        k, said = lead_lines(filepath, settings.encoding)
    except OSError:
        return settings, []
    return (replace(settings, skip_rows=k), said) if k else (settings, [])


_COMMA_NOT_DECIMAL = re.compile(r",(?!\d)|(?<!\d),")


def detect_delimiter(filepath: str, num_lines: int = 10, skip_rows: int = 0) -> str:
    """
    Auto-detect CSV delimiter. Whitespace is only chosen if no other delimiter appears,
    because header names frequently contain spaces ("Motor Speed").
    """
    try:
        lines = [l for l in _read_head_lines(filepath, num_lines, skip=skip_rows) if l.strip()]
        if not lines:
            return ","
        scores = {}
        for delim in [",", ";", "\t", "|"]:
            counts = [line.count(delim) for line in lines]
            if min(counts) > 0:
                # consistent counts across lines are a strong signal
                scores[delim] = min(counts) + (1000 if len(set(counts)) == 1 else 0)
        if len(scores) > 1 and "," in scores and not any(_COMMA_NOT_DECIMAL.search(l) for l in lines):
            del scores[","]                      # every comma sits between digits (1,5) beside another delimiter: a decimal comma
        if scores:
            return max(scores, key=lambda d: scores[d])
        if all(" " in l.strip() for l in lines):
            return r"\s+"
        return ","
    except (OSError, UnicodeError, ValueError):     # unreadable head: the usual delimiter
        return ","


_DEC_COMMA = re.compile(r"^\s*[-+]?\d+,\d+(?:[eE][-+]?\d+)?\s*$")
_DEC_POINT = re.compile(r"^\s*[-+]?\d*\.\d+(?:[eE][-+]?\d+)?\s*$")


def detect_decimal_comma(filepath: str, delimiter: str, skip_rows: int = 0, num_lines: int = 50) -> bool:
    """A file written with a decimal comma (1,5) - Excel / a logger in a European locale. Only when
    the delimiter is not a comma, the first rows have such numbers and none with a decimal point.
    Without it each 1,5 was text: the column became a state signal, its numbers kept as labels."""
    if delimiter == ",":
        return False
    try:
        lines = _read_head_lines(filepath, num_lines, skip=skip_rows)
    except (OSError, UnicodeError):
        return False
    comma = point = 0
    for line in lines:
        for f in _split_line(line, delimiter):
            f = f.strip().strip('"')
            if _DEC_COMMA.match(f):
                comma += 1
            elif _DEC_POINT.match(f):
                point += 1
    return comma > 0 and point == 0


def _unique_names(names: List[str]) -> List[str]:
    """Make column names unique and non-empty."""
    seen: Dict[str, int] = {}
    out: list = []
    for i, n in enumerate(names):
        n = "" if n is None or (isinstance(n, float) and np.isnan(n)) else str(n).strip()
        n = n or f"Col{i}"
        if n in seen:
            seen[n] += 1
            n = f"{n}_{seen[n]}"
        else:
            seen[n] = 0
        out.append(n)
    return out


def _resolve_time_column_how(columns: List[str], wanted: Optional[str]) -> Tuple[int, bool]:
    """(index, found_by_name): False when it fell back to the first column."""
    if wanted is not None and str(wanted) in columns:
        return columns.index(str(wanted)), True
    if wanted is not None and str(wanted).strip().isdigit():
        idx = int(str(wanted).strip())
        if 0 <= idx < len(columns):
            return idx, True
    lower = [c.lower().strip() for c in columns]
    for name in TIME_NAMES:
        if name in lower:
            return lower.index(name), True
    return 0, False


def _not_a_time(t: np.ndarray) -> bool:
    """A first column that cannot be the time: a non-number in it, or a value lower than the one before."""
    if not np.isfinite(t).all():
        return True
    return bool(np.any(np.diff(t) < 0))


def _to_numeric_array(values, dtype) -> np.ndarray:
    """Convert a column (pandas Series / array-like) to a numeric numpy array (NaN for junk)."""
    if not isinstance(values, pd.Series):
        values = pd.Series(np.asarray(values))
    kind = values.dtype.kind
    if kind == "M":                     # date-times (ISO 8601 parsed by Arrow / pandas): seconds since 1970
        v = values.dt.tz_convert("UTC").dt.tz_localize(None) if getattr(values.dt, "tz", None) is not None else values
        out = v.to_numpy(dtype="datetime64[ns]").astype("int64").astype(dtype) / 1e9
        out[v.isna().to_numpy()] = np.nan
        return out
    if kind == "m":                     # durations (00:01:02.5): seconds
        out = values.to_numpy(dtype="timedelta64[ns]").astype("int64").astype(dtype) / 1e9
        out[values.isna().to_numpy()] = np.nan
        return out
    if kind in "fiu":
        return values.to_numpy(dtype=dtype, na_value=np.nan)
    if kind == "b":
        return values.to_numpy().astype(dtype)
    out = pd.to_numeric(values, errors="coerce").to_numpy(dtype=dtype, na_value=np.nan)
    # OR-S7: a clock time written as text (10:00:00.250 - a logger's `Time` column beside a `Date`): seconds of the
    # day. Looked at only where no value is a number (a text column), and only when its first values read as one.
    if len(out) and np.isnan(out).all():
        head = values.dropna().astype(str).str.strip().head(20)
        if len(head) and head.str.fullmatch(_CLOCK).all():
            td = pd.to_timedelta(values.astype(str).str.strip(), errors="coerce")
            out = (td.dt.total_seconds() if hasattr(td, "dt") else pd.Series(td).dt.total_seconds()).to_numpy(dtype=dtype, na_value=np.nan)
    return out


_CLOCK = r"\d{1,2}:[0-5]\d:[0-5]\d(?:\.\d+)?"


def _through_midnight(t: np.ndarray, filepath: str, encoding: str, skip_lines: int, delimiter: str, time_idx: int) -> Tuple[np.ndarray, int]:
    """OR-S7b: a time written as a clock's (23:59:59.5, then 00:00:00.0) falls back to 0 at midnight - the rows were
    then sorted, the night's end before its start. Each fall of more than half a day is a new day: the time goes on
    (+ 86400 s). Only for a column whose cells are clock times; (the time, how many midnights)."""
    fin = np.isfinite(t)
    if fin.sum() < 2 or float(np.nanmin(t)) < 0 or float(np.nanmax(t)) >= 86400:
        return t, 0
    back = np.diff(t[fin]) < -43200.0
    if not back.any():
        return t, 0
    try:
        first = _read_head_lines(filepath, 1, encoding, skip=skip_lines)[0].rstrip("\r\n")
        cell = (re.split(delimiter, first) if delimiter == r"\s+" else first.split(delimiter))[time_idx]
        if not re.fullmatch(_CLOCK, cell.strip().strip('"')):
            return t, 0
    except (IndexError, OSError, re.error):
        return t, 0
    out = t.copy()
    out[fin] = t[fin] + 86400.0 * np.r_[0, np.cumsum(back)]
    return out, int(back.sum())


_DATE_NAME = re.compile(r"(?i)\s*(date|day|datum|תאריך)\s*(\[[^\]]*\])?\s*")
_DMY = r"(\d{1,2})[./-](\d{1,2})[./-](\d{2}|\d{4})"


def _clock_no_zone(filepath: str, encoding: str, skip_lines: int, delimiter: str, time_idx: int) -> bool:
    """Is the time written as a clock's (03/11/2026 09:15, 09:15:00) with no zone beside it (Z, UTC, +02:00)? A number of
    seconds since 1970 is UTC by its meaning; a date that names no zone is shown as it is written and no zone is claimed."""
    try:
        for ln in _read_head_lines(filepath, 3, encoding, skip=skip_lines):
            cut = re.split(delimiter, ln.strip()) if delimiter == r"\s+" else ln.rstrip("\r\n").split(delimiter)
            cell = cut[time_idx].strip().strip('"').strip() if time_idx < len(cut) else ""
            if ":" in cell:
                return not re.search(r"(?i)(?:z|utc|gmt|[+-]\d{2}:?\d{2})$", cell)
    except (OSError, IndexError, re.error):
        pass
    return False


def _date_seconds(cells: pd.Series) -> Tuple[Optional[np.ndarray], str]:
    """A date column's days as seconds since 1970 (UTC midnight) and how its order was read: "iso" (2026-03-01),
    "dmy" / "mdy" (decided by a day above 12 somewhere in the column), "dmy?" (every day and month <= 12: day first
    assumed, and said). (None, "") when the cells are not dates."""
    c = cells.astype(str).str.strip().str.strip('"')
    if not len(c):
        return None, ""
    if c.str.fullmatch(r"\d{4}-\d{1,2}-\d{1,2}").all():
        d, how = pd.to_datetime(c, format="%Y-%m-%d", errors="coerce"), "iso"
    else:
        parts = c.str.extract("^" + _DMY + "$")
        if parts.isna().any().any():
            return None, ""
        a, b = parts[0].astype(int), parts[1].astype(int)
        if (a > 12).any() and (b > 12).any():
            return None, ""
        how = "mdy" if (b > 12).any() else ("dmy" if (a > 12).any() else "dmy?")
        y = parts[2].astype(int)
        y = y.where(y >= 100, y + 2000)
        day, mon = (b, a) if how == "mdy" else (a, b)
        d = pd.to_datetime(pd.DataFrame({"year": y, "month": mon, "day": day}), errors="coerce")
    if d.isna().any():
        return None, ""
    return d.to_numpy(dtype="datetime64[ns]").astype("int64").astype(np.float64) / 1e9, how


# WA-1: a date and a clock in ONE cell, as Excel and many loggers write it outside ISO 8601: 21/12/2026 09:14:03.250,
# 12/21/2026 9:14:03 AM, 21.12.2026 09:14, 2026/12/21 09:14:03, 21-Dec-2026 09:14:03
_MOMENT = re.compile(
    r"^(?:(?P<y>\d{4})[./-](?P<ym>\d{1,2})[./-](?P<yd>\d{1,2})|(?P<a>\d{1,2})[./-](?P<b>\d{1,2})[./-](?P<c>\d{4}|\d{2})"
    r"|(?P<nd>\d{1,2})[ -](?P<nm>[A-Za-z]{3})[a-z]*[ -](?P<ny>\d{4}|\d{2}))"
    r"[T ,]+(?P<h>\d{1,2}):(?P<mi>[0-5]\d)(?::(?P<s>[0-5]\d(?:[.,]\d+)?))?\s*(?P<ap>[AaPp][Mm])?$")
_MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


def _moments(cells: pd.Series, order: Optional[str] = None) -> Tuple[Optional[np.ndarray], str]:
    """The cells as moments (seconds since 1970, the clock taken as it is written) and how the date's order was read:
    "iso", "name" (21-Dec-2026), "dmy" / "mdy" (told by a day above 12 anywhere in the column, else by the order that
    makes the recording shorter), "dmy?" (nothing tells: day first, and said). Cells that are no moment are NaN;
    (None, "") when fewer than nine in ten of the written cells are. order: keep to this one (a live file's new rows)."""
    c = cells.fillna("").astype(str).str.strip().str.strip('"').str.strip()
    g = c.str.extract(_MOMENT)
    ok = g["h"].notna().to_numpy()
    written = int((c != "").sum())
    if not ok.any() or ok.sum() < 0.9 * max(1, written - 1):       # - 1: a row of units under the header
        return None, ""
    g = g[ok]
    num = lambda k: pd.to_numeric(g[k], errors="coerce").to_numpy(np.float64)          # noqa: E731
    year4 = lambda v: np.where(v < 100, v + 2000, v)                                    # noqa: E731

    def days(y, m, d) -> np.ndarray:
        frame = pd.DataFrame({"year": y, "month": m, "day": d})
        out = pd.to_datetime(frame, errors="coerce")
        v = out.to_numpy(dtype="datetime64[ns]").astype("int64").astype(np.float64) / 1e9
        v[out.isna().to_numpy()] = np.nan
        return v

    if g["y"].notna().all():
        day, how = days(num("y"), num("ym"), num("yd")), "iso"
    elif g["nm"].notna().all():
        day, how = days(year4(num("ny")), g["nm"].str.lower().map(_MONTHS).to_numpy(np.float64), num("nd")), "name"
    elif g["a"].notna().all():
        a, b, y = num("a"), num("b"), year4(num("c"))
        if (a > 12).any() and (b > 12).any():
            return None, ""
        how = order or ("mdy" if (b > 12).any() else "dmy" if (a > 12).any() else "")
        if not how:
            d1, d2 = days(y, b, a), days(y, a, b)
            s1, s2 = float(np.ptp(d1)), float(np.ptp(d2))       # over midnight of 5/6: a day, or a month
            how = "dmy?" if s1 == s2 or not np.isfinite(s1 + s2) else "dmy" if s1 < s2 else "mdy"
        day = days(y, a, b) if how == "mdy" else days(y, b, a)
    else:
        return None, ""
    hour = num("h")
    ap = g["ap"].str.lower()
    hour = np.where((ap == "pm").to_numpy() & (hour < 12), hour + 12, np.where((ap == "am").to_numpy() & (hour == 12), 0, hour))
    sec = pd.to_numeric(g["s"].str.replace(",", ".", regex=False), errors="coerce").fillna(0.0).to_numpy(np.float64)
    out = np.full(len(c), np.nan)
    out[ok] = day + hour * 3600.0 + num("mi") * 60.0 + sec
    return out, how


# a cell that can be a unit: short, with a letter, a % or a degree sign - or "-" for "no unit"
_UNIT_CELL = re.compile(r"^(?:-|\[-\]|\[?[^\W\d_%°µΩ]{0,3}[A-Za-z%°µΩ][\w%°µΩ/^*·.²³-]{0,11}\]?)$")


def _units_row(filepath: str, encoding: str, skip_lines: int, delimiter: str, n: int, time_idx: int, decimal: str) -> Optional[List[str]]:
    """WA-1: the units written in a row of their own under the names (Speed;P out / rpm;bar): that row's cells, or
    None. Only when no cell of it is a number, its time cell is empty or a unit, every written cell can be a unit, and
    at least one column (not the time) that holds a number in the next row holds a unit here."""
    try:
        rows = [ln.rstrip("\r\n") for ln in _read_head_lines(filepath, 2, encoding, skip=skip_lines)]
    except OSError:
        return None
    if len(rows) < 2:
        return None
    cut = [[c.strip().strip('"').strip() for c in (re.split(delimiter, r.strip()) if delimiter == r"\s+" else r.split(delimiter))] for r in rows]
    u, v = cut
    if len(u) != n or len(v) != n or not any(u) or not all(c == "" or _UNIT_CELL.match(c) for c in u):
        return None

    def number(c: str) -> bool:
        try:
            float(c.replace(",", ".") if decimal == "," else c)
            return True
        except ValueError:
            return False
    if any(number(c) for c in u) or _MOMENT.match(u[time_idx]):
        return None
    if not any(number(v[i]) and u[i] not in ("", "-") for i in range(n) if i != time_idx):
        return None
    return u


def _join_date(t: np.ndarray, columns: List[str], time_idx: int, filepath: str, encoding: str, skip_lines: int,
               delimiter: str) -> Tuple[np.ndarray, Optional[Dict]]:
    """OR-S7c: a clock time of the day (10:00:00.250) beside a `Date` column is a moment: the day's seconds added, so
    a recording over several days keeps its order (and reads as a date, OR-S2). Only where the time's cells are a
    clock's and the column is named as a date whose every cell reads as one; (the time, what was joined or None)."""
    fin = np.isfinite(t)
    if not fin.any() or float(np.nanmin(t)) < 0 or float(np.nanmax(t)) >= 86400:
        return t, None
    idx = next((i for i, n in enumerate(columns) if i != time_idx and _DATE_NAME.fullmatch(str(n))), None)
    if idx is None:
        return t, None
    try:
        first = _read_head_lines(filepath, 1, encoding, skip=skip_lines)[0].rstrip("\r\n")
        cell = (re.split(delimiter, first) if delimiter == r"\s+" else first.split(delimiter))[time_idx]
        if not re.fullmatch(_CLOCK, cell.strip().strip('"')):
            return t, None
        cells = pd.read_csv(filepath, sep=delimiter, header=None, skiprows=skip_lines, usecols=[idx], dtype=str,
                            encoding=encoding, engine="python" if delimiter == r"\s+" else "c",
                            keep_default_na=False).iloc[:, 0]
    except (IndexError, OSError, re.error, ValueError, pd.errors.ParserError):
        return t, None
    if len(cells) != len(t):
        return t, None
    days, how = _date_seconds(cells)
    if days is None:
        return t, None
    return t + days, {"column": str(columns[idx]), "order": how}


def _restarts(t: np.ndarray) -> List[int]:
    """OR-S7c: where a file's time starts again - several recordings written one after another into one file (a
    logger that appends). A row is a new start where the time falls back by more than half of what the part before
    it covered and by more than ten steps: rows a little out of order (sorted, said) are not. The rows each part
    begins at, after the first."""
    fin = np.flatnonzero(np.isfinite(t))
    if len(fin) < 6:
        return []
    v = t[fin]
    d = np.diff(v)
    pos = d[d > 0]
    step = float(np.median(pos)) if len(pos) else 0.0
    out: List[int] = []
    start = v[0]
    for i in np.flatnonzero(d < 0):
        fall = float(v[i] - v[i + 1])
        if fall > 0.5 * float(v[i] - start) and fall > 10 * step and i + 1 - (out[-1] if out else 0) >= 3:
            out.append(int(fin[i + 1]))
            start = v[i + 1]
    return out


class _Bounded(io.RawIOBase):
    """A file read only up to `limit` bytes: a file that keeps growing while it is read (a logger
    writing to it) is read as it was when the read began. Unbounded, the parser followed the writer
    to its end - the progress stood at 100 % until the writing stopped - and the passes over the
    file (numbers, text columns) saw different row counts. Live mode reads the rest from there."""

    def __init__(self, path: str, limit: int):
        self._f = open(path, "rb")
        self._left = max(0, int(limit))

    def readable(self) -> bool:
        return True

    def readinto(self, b) -> int:
        if self._left <= 0:
            return 0
        n = self._f.readinto(memoryview(b)[: min(len(b), self._left)])
        self._left -= n or 0
        return n or 0

    def tell(self) -> int:
        return self._f.tell()

    def close(self) -> None:
        self._f.close()
        super().close()


def _complete_part(path: str, size: int) -> int:
    """The bytes to read of a file seen at `size`: all of it - unless the file is still growing and
    its last line is not finished, then up to that line's start (the writer may be in the middle of a
    number). A file that stopped without a final line break keeps its last row."""
    if size <= 0:
        return size
    try:
        with open(path, "rb") as f:
            f.seek(max(0, size - 65536))
            tail = f.read(size - max(0, size - 65536))
        if tail.endswith(b"\n") or os.path.getsize(path) <= size:
            return size
        nl = tail.rfind(b"\n")
        return size - len(tail) + nl + 1 if nl >= 0 else size
    except OSError:
        return size


def _open_bounded(path: str, limit: Optional[int]):
    return open(path, "rb") if limit is None else io.BufferedReader(_Bounded(path, limit), 1 << 20)


def _read_text_columns(filepath, columns, names, skip_lines, delimiter, encoding, arrow: bool, limit: Optional[int] = None,
                       decimal: str = "."):
    """Second, narrow pass over the file for the columns that turned out to hold text: returns
    (row count, {name: object array}). Uses the same parser as the numeric pass, so the rows match."""
    if arrow and HAS_PYARROW and len(delimiter) == 1:
        enc = "utf8" if str(encoding).lower().replace("-", "").startswith("utf8") else encoding
        with _open_bounded(filepath, limit) as fh:
            data = fh.read()
        if data.startswith(b"\xef\xbb\xbf"):
            data = data[3:]
        table = pa_csv.read_csv(
            pa.BufferReader(data),
            read_options=pa_csv.ReadOptions(column_names=columns, skip_rows=skip_lines, encoding=enc, use_threads=True),
            parse_options=pa_csv.ParseOptions(delimiter=delimiter, invalid_row_handler=lambda row: "skip"),
            convert_options=pa_csv.ConvertOptions(include_columns=list(names),
                                                  column_types={n: pa.string() for n in names},
                                                  strings_can_be_null=True))
        return table.num_rows, {n: table.column(n).to_numpy(zero_copy_only=False) for n in names}
    engine = "python" if delimiter == r"\s+" else "c"
    with _open_bounded(filepath, limit) as fh:
        df = pd.read_csv(fh, sep=delimiter, header=None, names=columns, skiprows=skip_lines, usecols=list(names),
                         encoding=encoding, on_bad_lines="skip", engine=engine, index_col=False, dtype=str,
                         keep_default_na=False, decimal=decimal)
    return len(df), {n: df[n].to_numpy(dtype=object) for n in names}


def _split_line(line: str, delimiter: str) -> List[str]:
    """One header line -> its fields. The csv module is what pandas' Python engine uses for a
    one-character delimiter (same quoting rules), without building a DataFrame: 0.3 ms instead of
    ~190 ms for 5000 columns."""
    line = line.rstrip("\r\n")
    if delimiter == r"\s+":
        return line.split()
    if len(delimiter) == 1:
        return next(csv.reader([line.replace("\0", "")], delimiter=delimiter), [])       # (the csv of Python 3.9 and 3.10 stops on a NUL)
    return pd.read_csv(io.StringIO(line), sep=delimiter, header=None, engine="python",
                       dtype=str, keep_default_na=False).iloc[0].tolist()


def _is_number(x: str) -> bool:
    try:
        float(x.strip().replace(",", ".") if x.count(",") == 1 else x.strip())
        return True
    except ValueError:
        return False


def _numeric_line(fields: List[str]) -> bool:
    """Every cell of the line is a number: it is a data row, not column names (a file saved without a header)."""
    return len(fields) > 0 and all(f.strip() != "" and _is_number(f) for f in fields)


def _header_info(filepath: str, settings: CSVImportSettings, delimiter: str) -> Tuple[List[str], int]:
    """Returns (column names, number of physical lines to skip before the data). A first line of only numbers is
    kept as data (names Col0, Col1 ...) even when "has header" is on - it is the default, so a headerless file lost
    its first row without a word; untick it in Import options if the names really are numbers."""
    skip = int(settings.skip_rows or 0)
    if settings.has_header:
        hdr_line_idx = skip + int(settings.header_row or 0)
        lines = _read_head_lines(filepath, 1, settings.encoding, skip=hdr_line_idx)
        if not lines:
            return [], hdr_line_idx + 1
        first = _split_line(lines[0], delimiter)
        if _numeric_line(first):
            return [f"Col{i}" for i in range(len(first))], hdr_line_idx
        return _unique_names(_split_line(lines[0], delimiter)), hdr_line_idx + 1
    lines = _read_head_lines(filepath, 1, settings.encoding, skip=skip)
    if not lines:
        return [], skip
    return [f"Col{i}" for i in range(len(_split_line(lines[0], delimiter)))], skip


# =============================================================================
# PARSERS
# =============================================================================

PART_BYTES = 64 * 1024 * 1024


def _join_parts(parts: Dict[str, List[np.ndarray]]) -> Dict[str, np.ndarray]:
    """Each column's parts as one array. PF-1: a column's parts are let go as soon as it is joined - with all of them
    held until the last column was done, a big file was twice in memory at the end of its read."""
    out: Dict[str, np.ndarray] = {}
    for c in list(parts):
        v = parts.pop(c)
        out[c] = np.concatenate(v) if v else np.array([], dtype=np.float64)
        del v
    return out


def _parse_pyarrow(filepath, columns, skip_lines, delimiter, encoding, stats: Optional[Dict] = None,
                   limit: Optional[int] = None) -> Dict[str, np.ndarray]:
    """
    Arrow's multi-threaded parser, run on ~64 MB parts of the file cut at line breaks.
    Between parts we report progress and honour cancel, without losing Arrow's speed
    (its streaming reader is single-threaded and ~15x slower). Raises on anything
    unusual; load_csv then falls back to the pandas parser.
    """
    if len(delimiter) != 1:
        raise ValueError("needs a single-character delimiter")
    enc = "utf8" if str(encoding).lower().replace("-", "").startswith("utf8") else encoding
    def bad_row(row) -> str:
        # RB-1: a row with more or fewer values than the header is left out - counted, so the file's note says it
        if stats is not None:
            stats["badRows"] = stats.get("badRows", 0) + 1
        return "skip"
    parse_opts = pa_csv.ParseOptions(delimiter=delimiter, invalid_row_handler=bad_row)
    total = max(1, os.path.getsize(filepath) if limit is None else limit)
    parts: Dict[str, List[np.ndarray]] = {c: [] for c in columns}
    float_types = {c: pa.float64() for c in columns}
    first = True
    carry = b""
    with _open_bounded(filepath, limit) as fh:
        while True:
            block = fh.read(PART_BYTES)
            if not block and not carry:
                break
            data = carry + block
            if block:
                cut = data.rfind(b"\n")
                if cut < 0:               # one enormous line: keep reading
                    carry = data
                    continue
                data, carry = data[: cut + 1], data[cut + 1:]
            else:
                carry = b""
            if first and data.startswith(b"\xef\xbb\xbf"):
                data = data[3:]
            read_opts = pa_csv.ReadOptions(column_names=columns, skip_rows=skip_lines if first else 0,
                                           encoding=enc, use_threads=True, block_size=1 << 24)
            first = False
            if not data or data.isspace():      # (not data.strip(): that copies the whole 64 MB part)
                continue
            try:
                table = _arrow_part(data, read_opts, parse_opts, float_types)
            except pa.ArrowInvalid:
                # a damaged part (power loss, bad copy): bytes that are not valid text make Arrow fail
                # even in its bad-row handler. Repair ONLY this part and read it again; healthy parts
                # never pay for the repair (T33).
                fixed = _repair_text_bytes(data, enc)
                if fixed == data:
                    raise
                table = _arrow_part(fixed, read_opts, parse_opts, float_types)
                if stats is not None:
                    stats["damagedText"] = True
            for ci, name in enumerate(columns):
                col = table.column(ci)          # by index: lookup by name is O(columns) each
                t = col.type
                if pa.types.is_integer(t) or pa.types.is_floating(t) or pa.types.is_boolean(t):
                    parts[name].append(col.cast(pa.float64()).to_numpy(zero_copy_only=False))
                elif pa.types.is_null(t):
                    parts[name].append(np.full(len(col), np.nan))
                else:   # text in this part (header remnants, junk values) -> coerce
                    parts[name].append(_to_numeric_array(col.to_pandas(), np.float64))
            del table
            _progress(fh.tell() / total, "read")
    return _join_parts(parts)


def _arrow_part(data: bytes, read_opts, parse_opts, float_types):
    """One part with Arrow. Fast path: every column float64 (no type inference, no casts);
    a part with text in it (header remnants, junk) is re-read with inference."""
    try:
        return pa_csv.read_csv(pa.BufferReader(data), read_options=read_opts, parse_options=parse_opts,
                               convert_options=pa_csv.ConvertOptions(column_types=float_types,
                                                                     strings_can_be_null=True))
    except pa.ArrowInvalid:
        return pa_csv.read_csv(pa.BufferReader(data), read_options=read_opts, parse_options=parse_opts)


def _repair_text_bytes(data: bytes, encoding: str) -> bytes:
    """Damaged text -> readable text: NUL bytes (what a file cut by a power loss is padded with)
    are dropped and bytes that are not valid in the encoding become U+FFFD. The damaged row is
    then skipped or its value becomes NaN, like any other bad row, instead of failing the file."""
    data = data.replace(b"\x00", b"")
    if str(encoding).lower().replace("-", "").replace("_", "") in ("utf8", "utf8sig"):
        return data.decode("utf-8", errors="replace").encode("utf-8")
    return data


def _parse_pandas_chunked(filepath, columns, skip_lines, delimiter, encoding, limit: Optional[int] = None,
                          decimal: str = ".", stats: Optional[Dict] = None) -> Dict[str, np.ndarray]:
    """Chunked pandas parse: memory stays bounded by one chunk of Python objects.
    RB-1: the rows it leaves out (more values than the header) are counted in stats["badRows"] - pandas says each one
    in a warning ("Skipping line N: ..."), read here instead of printed."""
    import warnings
    parts: Dict[str, List[np.ndarray]] = {c: [] for c in columns}
    engine = "python" if delimiter == r"\s+" else "c"
    kwargs = dict(sep=delimiter, header=None, names=columns, skiprows=skip_lines,
                  encoding=encoding, encoding_errors="replace", on_bad_lines="warn", chunksize=CHUNK_ROWS,
                  engine=engine, index_col=False, decimal=decimal)
    total = max(1, os.path.getsize(filepath) if limit is None else limit)
    with _open_bounded(filepath, limit) as fh, warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always", pd.errors.ParserWarning)
        for chunk in pd.read_csv(fh, **kwargs):
            for c in columns:
                parts[c].append(_to_numeric_array(chunk[c], np.float64))
            _progress(fh.tell() / total, "read")
    bad = sum(str(w.message).count("Skipping line") for w in said if issubclass(w.category, pd.errors.ParserWarning))
    if bad and stats is not None:
        stats["badRows"] = bad
    return _join_parts(parts)


# =============================================================================
# CACHE
# =============================================================================

def _cache_key(filepath: str, size: int, mtime: float, settings: CSVImportSettings, mtime_ns: int = 0,
               fingerprint: str = "") -> str:
    raw = json.dumps([CACHE_FORMAT_VERSION, os.path.abspath(filepath), size, mtime, mtime_ns, fingerprint,
                      settings.to_dict(), np.dtype(SIGNAL_DTYPE).str], sort_keys=True)
    return hashlib.sha1(raw.encode()).hexdigest()


def _cache_load(key: str) -> Optional[Dict]:
    d = os.path.join(CACHE_DIR, key)
    meta_path = os.path.join(d, "meta.json")
    if not os.path.isfile(meta_path):
        return None
    try:
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        try:
            os.utime(meta_path)            # last used: the size limit removes the least recently used
        except OSError:
            pass
        meta["time"] = np.load(os.path.join(d, "time.npy"), mmap_mode="r")
        names = meta["signals"]
        if names:
            # column-major: every signal is one contiguous column (fast, no copies)
            mat = np.load(os.path.join(d, "signals.npy"), mmap_mode="r")
            meta["signal_arrays"] = {name: mat[:, i] for i, name in enumerate(names)}
        else:
            meta["signal_arrays"] = {}
        return meta
    except Exception as e:
        log.info(f"Corrupt cache entry {key}, ignoring: {e}")
        shutil.rmtree(d, ignore_errors=True)
        return None


def _cache_store(key: str, meta: Dict, time: np.ndarray, sigs: Dict[str, np.ndarray]) -> bool:
    """Time vector + ONE matrix (samples x signals, Fortran order) per file. Thousands of
    columns used to mean thousands of files, slow to reopen and hard on file limits."""
    d = os.path.join(CACHE_DIR, key)
    tmp = d + ".tmp"
    try:
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp, exist_ok=True)
        np.save(os.path.join(tmp, "time.npy"), time)
        names = list(sigs.keys())
        if names:
            dtype = np.dtype(np.result_type(*[sigs[n].dtype for n in names]))
            # Fortran order = the columns one after another: write them sequentially
            # (several times faster than filling a fresh memory map).
            with open(os.path.join(tmp, "signals.npy"), "wb") as fh:
                np.lib.format.write_array_header_2_0(
                    fh, {"descr": np.lib.format.dtype_to_descr(dtype), "fortran_order": True,
                         "shape": (len(time), len(names))})
                for n in names:
                    # .data: the array's own buffer (no copy); memoryview(ndarray) fails mypy on Python < 3.12
                    fh.write(np.ascontiguousarray(sigs[n], dtype=dtype).data)
        with open(os.path.join(tmp, "meta.json"), "w", encoding="utf-8") as f:
            json.dump(dict(meta, signals=names), f)
        shutil.rmtree(d, ignore_errors=True)
        os.replace(tmp, d)
        prune_cache(keep=d, source=meta.get("source"))
        return True
    except Exception as e:
        log.info(f"Could not write cache: {e}")
        shutil.rmtree(tmp, ignore_errors=True)
        return False


def prune_cache(keep: Optional[str] = None, source: Optional[str] = None) -> int:
    """Remove older copies of `source` (the file a new entry was just made for), entries unused for
    CACHE_MAX_AGE, then the least recently used ones beyond CACHE_MAX_BYTES - never `keep` nor an
    entry an open file reads from. Returns the bytes freed."""
    try:
        names = os.listdir(CACHE_DIR)
    except OSError:
        return 0
    in_use = set()
    if CACHE_IN_USE is not None:
        try:
            in_use = {os.path.abspath(p) for p in CACHE_IN_USE()}
        except Exception:
            in_use = set()
    if keep:
        in_use.add(os.path.abspath(keep))
    entries = []                                   # (last used, size, path, source)
    for name in names:
        d = os.path.abspath(os.path.join(CACHE_DIR, name))
        if not os.path.isdir(d):
            continue
        meta = os.path.join(d, "meta.json")
        try:
            used = os.path.getmtime(meta)
            with open(meta, "r", encoding="utf-8") as f:
                src = json.load(f).get("source")
        except (OSError, ValueError):
            used, src = 0.0, None                  # half-written (.tmp) or damaged: oldest
            if name.endswith(".tmp") and time.time() - os.path.getmtime(d) < 3600:
                continue                           # being written right now
        size = 0
        for fn in os.listdir(d):
            try:
                size += os.path.getsize(os.path.join(d, fn))
            except OSError:
                pass
        entries.append((used, size, d, src))
    freed = 0
    now = time.time()

    def drop(e) -> None:
        nonlocal freed
        shutil.rmtree(e[2], ignore_errors=True)
        if not os.path.exists(e[2]):
            freed += e[1]

    rest = []
    for e in entries:
        if e[2] in in_use:
            rest.append(e)
        elif (source and e[3] == source) or now - e[0] > CACHE_MAX_AGE:
            drop(e)
        else:
            rest.append(e)
    total = sum(e[1] for e in rest)
    for e in sorted(rest):                         # least recently used first
        if total <= CACHE_MAX_BYTES:
            break
        if e[2] in in_use:
            continue
        drop(e)
        total -= e[1]
    if freed:
        log.info(f"Freed {_fmt_bytes(freed)}")
    return freed


# =============================================================================
# PUBLIC API
# =============================================================================

def preview_csv(
    filepath: str,
    settings: Optional[CSVImportSettings] = None,
    max_rows: int = 20,
) -> Tuple[List[List[str]], List[str]]:
    """Preview CSV file without full loading (reads only the first lines)."""
    settings, _lead = _past_lead(filepath, _with_fallback_encoding(filepath, settings or CSVImportSettings()))
    delimiter = settings.delimiter or detect_delimiter(filepath, skip_rows=settings.skip_rows or 0)
    try:
        lines = [l for l in _read_head_lines(filepath, max_rows, settings.encoding,
                                             skip=settings.skip_rows or 0) if l.strip()]
        if not lines:
            return [], []
        rows = [_split_line(l, delimiter) for l in lines]
        if settings.has_header:
            h = int(settings.header_row or 0)
            if 0 <= h < len(rows) and _numeric_line(rows[h]):          # a data row: no names in the file
                return rows[h:], [f"Col{i}" for i in range(len(rows[h]))]
            if 0 <= h < len(rows):
                return rows[h + 1:], _unique_names(rows[h])
        return rows, [f"Col{i}" for i in range(len(rows[0]))]
    except Exception as e:
        log.warning(f"Preview failed: {e}")
        return [], []


def load_csv(
    filepath: str,
    all_paths: List[str],
    settings: Optional[CSVImportSettings] = None,
) -> Optional[Run]:
    """
    Load CSV file into a Run object.

    Returns:
        Run object or None if failed
    """
    if not os.path.isfile(filepath):
        log.warning(f"File not found: {filepath}")
        return None

    if isinstance(settings, dict):
        settings = CSVImportSettings.from_dict(settings)
    settings = _with_fallback_encoding(filepath, settings or CSVImportSettings())
    asked = settings
    settings, lead = _past_lead(filepath, settings)

    try:
        st = os.stat(filepath)
        file_size, file_mtime = st.st_size, st.st_mtime  # read BEFORE parsing (append safety)
        file_size = _complete_part(filepath, file_size)   # a row being written now: live mode reads it
        delimiter = settings.delimiter or detect_delimiter(filepath, skip_rows=settings.skip_rows or 0)
        columns, skip_lines = _header_info(filepath, settings, delimiter)
        if not columns:
            log.warning(f"Empty CSV: {filepath}")
            return None
        # a decimal comma: pandas reads it (Arrow has no such option in every version we support)
        decimal = "," if detect_decimal_comma(filepath, delimiter, skip_lines) else "."

        time_idx, time_by_name = _resolve_time_column_how(columns, settings.time_column)

        # Rename time column to "Time" (rename a colliding non-time "Time" column first)
        source_columns = list(columns)
        if source_columns[time_idx] != "Time" and "Time" in source_columns:
            source_columns[source_columns.index("Time")] = "Time_2"
        source_columns[time_idx] = "Time"
        source_columns = _unique_names(source_columns)

        use_cache = CACHE_ENABLED and file_size >= CACHE_MIN_BYTES
        key = (_cache_key(filepath, file_size, file_mtime, settings, st.st_mtime_ns,
                          content_fingerprint(filepath, file_size)) if use_cache else None)
        cached = _cache_load(key) if key is not None else None

        own: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}       # columns with their own time
        time_is_index = False
        if cached is not None:
            time_array = cached["time"]
            signal_arrays = cached["signal_arrays"]
            text_labels = {n: {int(k): v for k, v in l.items()} for n, l in (cached.get("labels") or {}).items()}
            log.info(f"Opened memory-mapped cache for {os.path.basename(filepath)}")
            if cached.get("timeIsIndex"):
                time_is_index = True
                first = columns[time_idx]
                source_columns[time_idx] = first if first not in source_columns else f"{first}_1"
        else:
            arrays = None
            used_arrow = False
            parse_stats: Dict = {}
            if HAS_PYARROW and decimal == ".":
                try:
                    arrays = _parse_pyarrow(filepath, source_columns, skip_lines, delimiter, settings.encoding,
                                            parse_stats, limit=file_size)
                    used_arrow = True
                except LoadCancelled:
                    raise
                except Exception as e:
                    log.info(f"Arrow parser not usable for this file ({e}); using pandas")
            if arrays is None:
                parse_stats.pop("badRows", None)
                arrays = _parse_pandas_chunked(filepath, source_columns, skip_lines, delimiter, settings.encoding,
                                               limit=file_size, decimal=decimal, stats=parse_stats)

            time_array = np.asarray(arrays.pop("Time"), dtype=np.float64)
            if time_array.size and not np.isfinite(time_array).any():      # WA-1: a date and a clock in one cell
                try:
                    nrows, cells = _read_text_columns(filepath, source_columns, ["Time"], skip_lines, delimiter,
                                                      settings.encoding, used_arrow, limit=file_size, decimal=decimal)
                    if nrows == len(time_array):
                        moments, how = _moments(pd.Series(cells["Time"]))
                        if moments is not None:
                            time_array, parse_stats["dateRead"] = moments, how
                except LoadCancelled:
                    raise
                except Exception as e:
                    log.info(f"The time column's text not read ({e})")
            time_array, parse_stats["dateJoined"] = _join_date(time_array, columns, time_idx, filepath, settings.encoding, skip_lines, delimiter)
            if not parse_stats["dateJoined"]:           # no date beside it: a fall back at midnight is the next day
                time_array, parse_stats["midnights"] = _through_midnight(time_array, filepath, settings.encoding, skip_lines, delimiter, time_idx)
            starts = _restarts(time_array)
            parse_stats["restarts"] = len(starts)
            # one part, as sessions up to 1.65.1 name it (`segment` alone: its own finding of the starts)
            if settings.segment is not None and starts and not clock_parts.asked(asdict(settings)):
                k = max(0, min(int(settings.segment), len(starts)))
                bounds = [0, *starts, len(time_array)]
                part = slice(bounds[k], bounds[k + 1])
                time_array = time_array[part]
                arrays = {n: a[part] for n, a in arrays.items()}
                parse_stats["segment"] = [k, len(starts) + 1]
            # No column is named as a time and the first one does not go up (a name, a value that
            # falls back): it is a signal, and the time is the row number - it used to become the time
            # anyway and every row was SORTED by it, scrambling the file. The Time axis dialog can
            # still make any column the time.
            if not time_by_name and len(time_array) > 1 and _not_a_time(time_array) \
                    and any(a.size and np.isfinite(a).any() for a in (time_array, *arrays.values())):
                first = columns[time_idx]
                source_columns[time_idx] = first if first not in source_columns else f"{first}_1"
                arrays[source_columns[time_idx]] = time_array
                time_array = np.arange(len(time_array), dtype=np.float64)
                time_is_index = True
            # columns where no value is a number: text (states such as "IDLE" / "ARMED")
            text_cols = [n for n, a in arrays.items() if a.size and np.isnan(a).all()]
            text_labels = {}
            text_skipped: List[str] = []
            if text_cols:
                try:
                    nrows, texts = _read_text_columns(filepath, source_columns, text_cols, skip_lines, delimiter,
                                                      settings.encoding, used_arrow, limit=file_size, decimal=decimal)
                    if nrows != len(time_array):
                        raise ValueError("row count differs between passes")
                    for n in text_cols:
                        codes, labels = encode_text(texts[n])
                        if 0 < len(labels) <= MAX_TEXT_STATES:
                            arrays[n], text_labels[n] = codes, labels
                        elif labels:
                            text_skipped.append(n)
                except LoadCancelled:
                    raise
                except Exception as e:
                    log.info(f"Text columns not read ({e})")
            # a clock that starts again: read as asked, else found and said (after the texts: they are read row by row)
            read = clock_parts.arrange(time_array, asdict(settings))
            if read is not None:
                parse_stats.update(read["report"])
                parse_stats["kept"] = read["settings"]
                time_array = read["time"]
                arrays = {n: a[read["rows"]] for n, a in arrays.items()}
                if read["part"] is not None:
                    added = clock_parts.free_name(read["settings"]["part_signal"], source_columns)
                    arrays[added] = read["part"]
                    source_columns = [*source_columns, added]
                key = None if read["part"] is not None else key      # (the cache keeps the file's own columns)
            elif settings.segment is None and not time_is_index:
                parse_stats["clock"] = clock_parts.find(time_array, settings.clock_spans)
            # columns with a time column of their own (by name) are taken out BEFORE the rows
            # without a main time are dropped: in such files the pairs have different lengths
            if settings.time_pairs:
                orig = [columns[time_idx] if n == "Time" else n for n in source_columns]
                back = dict(zip(orig, source_columns))
                pairs = {back[v]: back[t] for v, t in find_time_pairs(orig, columns[time_idx]).items()}
                for v, tn in pairs.items():
                    tarr = time_array if tn == "Time" else arrays.get(tn)
                    if tarr is None or v not in arrays:
                        continue
                    if read is not None and tn != "Time":    # its own clock starts again with the file's: moved as that is
                        tarr = clock_parts.own_time(tarr, read)
                    t, y = clean_pair(tarr, arrays[v])
                    if len(t) and np.isfinite(y).any():
                        own[v] = (t, y)
                for v in own:
                    arrays.pop(v, None)
                for tn in {pairs[v] for v in own} - {"Time"}:
                    arrays.pop(tn, None)
                if own:
                    key = None                  # not cached: the cache keeps one time vector
                    log.info(f"{len(own)} columns use a time column of their own")
            sparse: dict = {}
            if settings.sparse_columns and arrays:
                sparse = sparse_columns(time_array, {n: a for n, a in arrays.items() if n not in own})
                for v, ty in sparse.items():
                    own[v] = ty
                    arrays.pop(v, None)
                if sparse:
                    key = None
                    log.info(f"{len(sparse)} columns hold a slower signal in empty cells")
            valid = np.isfinite(time_array)
            need_filter = not valid.all()
            load_report: dict = {"droppedRows": int((~valid).sum()), "sorted": False, "skippedColumns": [],
                           "textColumns": sorted(text_labels)}
            if not need_filter and not parse_stats.get("badRows"):
                load_report["everyRow"] = True      # (until sorted) the recording's rows are the file's: a column's clock is read from them
            if len(own) > len(sparse):
                load_report["droppedRows"] = 0  # rows past a shorter time column are not lost: they belong to other pairs
                load_report["timePairs"] = len(own) - len(sparse)
            if sparse:
                load_report["sparseColumns"] = len(sparse)
            if text_skipped:
                load_report["tooManyTexts"] = text_skipped
            if parse_stats.get("midnights"):
                load_report["midnights"] = parse_stats["midnights"]
            if parse_stats.get("dateJoined"):
                load_report["dateJoined"] = parse_stats["dateJoined"]
            if parse_stats.get("dateRead"):
                load_report["dateRead"] = parse_stats["dateRead"]
            if parse_stats.get("restarts"):
                load_report["restarts"] = parse_stats["restarts"]
            if parse_stats.get("segment"):
                load_report["segment"] = parse_stats["segment"]
            load_report.update({k: parse_stats[k] for k in ("clock", "joinedParts", "unwrapped", "notRising", "largestFall", "kept") if parse_stats.get(k)})
            if parse_stats.get("timeFalls"):
                load_report["timeFalls"], load_report["sorted"] = parse_stats["timeFalls"], True
            if parse_stats.get("damagedText"):
                load_report["damagedText"] = True
            if parse_stats.get("badRows"):      # RB-1: rows of the wrong length, left out by the parser - not silently
                load_report["badRows"] = int(parse_stats["badRows"])
                load_report["droppedRows"] = int(load_report["droppedRows"]) + int(parse_stats["badRows"])
            if need_filter:
                time_array = time_array[valid]

            # Time must be sorted for interpolation / searchsorted / cursor
            order = None
            if len(time_array) > 1 and np.any(np.diff(time_array) < 0):
                log.info("Time column is not monotonic - sorting rows")
                falls = -np.diff(time_array)
                # said on the progress line: sorted silently, a clock reset reads as two runs interleaved
                load_report["timeFalls"] = int((falls > 0).sum())
                load_report["largestFall"] = float(np.nanmax(falls))
                order = np.argsort(time_array, kind="stable")
                load_report["sorted"] = True
                time_array = time_array[order]

            signal_arrays = {}
            for name in list(arrays.keys()):
                a = arrays.pop(name)
                if need_filter:
                    a = a[valid]
                if order is not None:
                    a = a[order]
                if a.size == 0 or np.isnan(a).all():
                    load_report["skippedColumns"].append(name)
                    continue  # text column - skip instead of creating an all-NaN signal
                signal_arrays[name] = a.astype(SIGNAL_DTYPE, copy=False)

            if key is not None and len(time_array):
                _progress(1.0, "cache")
                if _cache_store(key, {"delimiter": delimiter, "source": os.path.abspath(filepath), "timeIsIndex": time_is_index,
                                      "skipped": list(load_report["skippedColumns"]),
                                      "restarts": load_report.get("restarts", 0), "segment": load_report.get("segment"),
                                      "timeFalls": load_report.get("timeFalls", 0), "largestFall": load_report.get("largestFall", 0.0),
                                      "dateRead": load_report.get("dateRead"),
                                      **{k: load_report.get(k) for k in ("clock", "joinedParts", "unwrapped", "notRising", "largestFall", "kept", "everyRow")},
                                      "labels": {n: {str(k): v for k, v in l.items()}
                                                                          for n, l in text_labels.items()}},
                                time_array, signal_arrays):
                    reopened = _cache_load(key)  # switch to mmap -> frees the RAM copy
                    if reopened is not None:
                        time_array, signal_arrays = reopened["time"], reopened["signal_arrays"]

        if len(time_array) == 0 and not own:
            log.warning(f"No valid time data: {filepath}")
            return None
        if own and (len(time_array) == 0 or not signal_arrays):
            # every column has its own time: the run's time is the longest one (metadata only)
            time_array = max((t for t, _y in own.values()), key=len)

        run = Run(
            file_path=filepath,
            csv_display_name=get_csv_display_name(filepath, all_paths),
            time=time_array,
        )
        for name in source_columns:                   # in the file's order
            if name in signal_arrays:
                run.signals[name] = Signal(name=name, data=signal_arrays[name], labels=text_labels.get(name))
            elif name in own:
                t, y = own[name]
                run.signals[name] = Signal(name=name, data=np.asarray(y).astype(SIGNAL_DTYPE, copy=False), time=t,
                                           labels=text_labels.get(name))
        for name, data in signal_arrays.items():      # (a cache keeps its own names)
            if name not in run.signals:
                run.signals[name] = Signal(name=name, data=data, labels=text_labels.get(name))

        units = _units_row(filepath, settings.encoding, skip_lines, delimiter, len(columns), time_idx, decimal)
        of = dict(zip(source_columns, units or []))
        for sg in run.signals.values():
            written = of.get(sg.name, "").strip("[]")
            sg.unit = written if written not in ("", "-") else suffix_unit(sg.name)
        run.import_settings = asked.to_dict()
        run.time_source = None if time_is_index else columns[time_idx]
        run.time_is_index = time_is_index
        run.original_names = {n: o for n, o in zip(source_columns, columns) if n != o and n != "Time"}
        # a column of no values is left out of the signals; the report keeps its name (a cache from before has none)
        run.load_report = load_report if cached is None else {"fromCache": True, "skippedColumns": list(cached.get("skipped") or []),
                                                              **{k: cached[k] for k in ("restarts", "segment", "timeFalls", "largestFall", "dateRead",
                                                                                      "clock", "joinedParts", "unwrapped", "notRising", "largestFall", "kept", "everyRow")
                                                                 if cached.get(k)},
                                                              **({"sorted": True} if cached.get("timeFalls") else {})}
        run.load_report["timeByName"] = bool(time_by_name)
        kept = run.load_report.pop("kept", None)
        if kept:                                    # a part asked by number: kept as its rows
            run.import_settings.update(kept, time_part=None)
        if lead:
            run.load_report["lead"] = lead[:20]          # what stood above the header: skipped, and said
        if not time_is_index and len(time_array) and float(time_array[0]) > 9e8 and _clock_no_zone(
                filepath, settings.encoding, skip_lines, delimiter, time_idx):
            run.load_report["noZone"] = True
        if units:                                   # the row of units is read, not a row lost
            run.load_report["unitsRow"] = True
            if cached is None and run.load_report.get("droppedRows") and not time_is_index:
                run.load_report["droppedRows"] -= 1
        run.delimiter = delimiter
        run.decimal = decimal                       # live mode reads the appended rows the same way
        run.encoding = settings.encoding
        run.source_columns = source_columns
        run.byte_offset = file_size
        remember_tail(run)
        run.compute_metadata()

        # the one progress line a script / the command line shows (on stderr there - signalviewer.load, F37); the
        # loaders' diagnostics go to the log (CC20)
        print(f"[OK] Loaded {run.csv_display_name}: {run.sample_count:,} samples, "
              f"{len(run.signals)} signals ({_fmt_bytes(_run_nbytes(run))})")
        lrep = getattr(run, "load_report", None) or {}
        if lrep.get("sorted") and lrep.get("timeFalls"):
            print(f"[!] {run.csv_display_name}: the time goes back {lrep['timeFalls']:,} time(s), by up to "
                  f"{lrep['largestFall']:.6g} s - the rows were sorted by time. A clock reset or two recordings in one "
                  "file are then mixed together: read one part of it (--time-part 1, or Time axis... in the app).")
        return run

    except (LoadCancelled, clock_parts.ClockError):
        raise
    except Exception as e:
        log.warning(f"Failed to load {filepath}: {e}")
        import traceback
        traceback.print_exc()
        return None


TAIL = 256      # bytes before the read position used to tell "appended" from "re-saved"


def _read_tail(path: str, offset: int) -> bytes:
    with open(path, "rb") as f:
        f.seek(max(0, offset - TAIL))
        return f.read(min(TAIL, offset))


def remember_tail(run: Run) -> None:
    """Fingerprint of the bytes already read + the file's state, after a load or an append."""
    try:
        run.tail_sig = _read_tail(run.file_path, run.byte_offset)
        st = os.stat(run.file_path)
        run.seen_size, run.seen_mtime = st.st_size, st.st_mtime
        run.content_fp = content_fingerprint(run.file_path, st.st_size) if st.st_size == run.byte_offset else None
    except OSError:
        pass


def append_new_rows(run: Run, max_bytes: int = 256 * 1024 * 1024) -> int:
    """
    Read only rows appended to the file since the last load / append.

    Returns:
        number of rows appended (0 = nothing new),
        -1 if the file shrank / was rewritten / has out-of-order time (caller should full-reload).
    """
    path = run.file_path
    if not os.path.isfile(path):
        return 0
    st = os.stat(path)
    size, mtime = st.st_size, st.st_mtime
    if size < run.byte_offset or not run.source_columns:
        return -1
    if any(s.time is not None for s in run.signals.values()):
        return -1                                     # columns with their own time: read the file again
    st_ = run.import_settings or {}
    if st_.get("segment") is not None or clock_parts.asked(st_):
        return -1                                     # one part of the file (or its parts in a row): read it again
    prev_size, prev_mtime = getattr(run, "seen_size", None), getattr(run, "seen_mtime", None)
    if size == prev_size and mtime == prev_mtime and size == run.byte_offset:
        return 0                                      # untouched
    # Re-saved (e.g. by Excel)? The bytes we already read must still be there. A size-only
    # check missed saves that keep the size, and read a larger re-save as "appended rows".
    tail = getattr(run, "tail_sig", None)
    if tail is not None and _read_tail(path, run.byte_offset) != tail:
        return -1
    if size == run.byte_offset:
        # same size, new time stamp: touched, or re-saved with the same size (a value fixed in the
        # middle) - the tail check above sees only the end, the fingerprint the whole file (F34)
        fp = content_fingerprint(path, size)
        if getattr(run, "content_fp", None) not in (None, fp):
            return -1
        run.content_fp = fp
        run.seen_size, run.seen_mtime = size, mtime   # touched but not changed
        return 0

    with open(path, "rb") as f:
        f.seek(run.byte_offset)
        raw = f.read(min(size - run.byte_offset, max_bytes))
    last_nl = raw.rfind(b"\n")
    stable = size == prev_size and mtime == prev_mtime
    if last_nl < 0 or (last_nl < len(raw) - 1 and stable and raw[last_nl + 1:].strip()):
        if not stable:
            run.seen_size, run.seen_mtime = size, mtime   # a writer may be mid-line: look again next time
            return 0
        raw = raw + b"\n"            # unchanged for a whole poll: the last row has no newline (typed by hand)
        complete_to = size
    else:
        raw = raw[: last_nl + 1]
        complete_to = None

    enc = "utf-8" if str(run.encoding).lower().startswith("utf") else run.encoding
    text = raw.decode(enc, errors="replace")
    if not text.strip():
        run.byte_offset += len(raw)
        return 0

    cols_new = _parse_appended(raw, text, run)
    how = (run.load_report or {}).get("dateRead")
    if how and "Time" in cols_new:                    # WA-1: dates in the time column - read the way the file was
        k = run.source_columns.index("Time")
        cells = pd.read_csv(io.StringIO(text), sep=run.delimiter, header=None, usecols=[k], dtype=str, keep_default_na=False,
                            on_bad_lines="skip", index_col=False, engine="python" if run.delimiter == r"\s+" else "c").iloc[:, 0]
        moments, _how = _moments(cells, how if how in ("dmy", "mdy", "dmy?") else None)
        if moments is None or len(moments) != len(cols_new["Time"]):
            return -1
        cols_new["Time"] = moments
    if getattr(run, "time_is_index", False):         # the row number is the time: it goes on counting
        rows = len(next(iter(cols_new.values()))) if cols_new else 0
        t_new = len(run.time) + np.arange(rows, dtype=np.float64)
    else:
        t_new = cols_new.get("Time", np.array([]))
    valid = np.isfinite(t_new)
    if not valid.all():
        (run.load_report or {}).pop("everyRow", None)      # a row left out: this recording's rows are not the file's any more
    t_new = t_new[valid]
    scale = time_scale_of(run.import_settings, "time_scale")
    if scale != 1.0:                    # the Time axis dialog put this file's time in another unit
        t_new = t_new * scale
    if len(t_new) == 0:
        run.byte_offset += len(raw)
        return 0
    if (len(run.time) and t_new[0] < run.time[-1]) or np.any(np.diff(t_new) < 0):
        return -1  # out-of-order data: safest is a full reload

    run.time = np.concatenate([np.asarray(run.time), t_new])
    for name, sig in run.signals.items():
        if name in cols_new:
            new_vals = np.asarray(cols_new[name], dtype=sig.data.dtype)[valid]
        else:
            new_vals = np.full(len(t_new), np.nan, dtype=sig.data.dtype)
        # concatenate also detaches from a read-only memory map
        sig.data = np.concatenate([np.asarray(sig.data), new_vals])
    run.byte_offset = complete_to if complete_to is not None else run.byte_offset + len(raw)
    remember_tail(run)
    run.compute_metadata()
    return int(len(t_new))


def _parse_appended(raw: bytes, text: str, run: Run) -> Dict[str, np.ndarray]:
    """Parse appended rows -> {column: float64 array}. Arrow when possible (many times
    faster for wide files), pandas otherwise."""
    cols = run.source_columns
    texts = {c for c in cols if c in run.signals and run.signals[c].labels is not None}

    def encoded(out):                 # text columns -> codes, continuing each signal's own map
        for c in texts:
            if c in out:
                out[c], run.signals[c].labels = encode_text(out[c], run.signals[c].labels)
        return out

    decimal = getattr(run, "decimal", ".")
    if HAS_PYARROW and len(run.delimiter) == 1 and decimal == ".":
        try:
            table = pa_csv.read_csv(
                pa.BufferReader(raw),
                read_options=pa_csv.ReadOptions(column_names=cols, use_threads=True),
                parse_options=pa_csv.ParseOptions(delimiter=run.delimiter, invalid_row_handler=lambda r: "skip"),
                convert_options=pa_csv.ConvertOptions(column_types={c: (pa.string() if c in texts else pa.float64()) for c in cols},
                                                      strings_can_be_null=True))
            return encoded({c: table.column(i).to_numpy(zero_copy_only=False) for i, c in enumerate(cols)})
        except Exception:               # Arrow refused these rows: pandas below reads them
            log.debug("live: Arrow could not parse the appended rows; using pandas", exc_info=True)
    engine = "python" if run.delimiter == r"\s+" else "c"
    df = pd.read_csv(io.StringIO(text), sep=run.delimiter, header=None, names=cols, decimal=decimal,
                     on_bad_lines="skip", engine=engine, index_col=False, dtype={c: str for c in texts})
    if df.empty:
        return {}
    return encoded({c: (df[c].to_numpy(dtype=object) if c in texts else _to_numeric_array(df[c], np.float64)) for c in cols})


def _run_nbytes(run: Run) -> int:
    return int(np.asarray(run.time).nbytes + sum(np.asarray(s.data).nbytes for s in run.signals.values()))


def _fmt_bytes(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"
