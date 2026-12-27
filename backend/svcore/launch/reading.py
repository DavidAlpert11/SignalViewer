"""What came back (1): result files as rows - many small CSVs at once, JSON, a time series reduced, a converter's output."""
from __future__ import annotations

import concurrent.futures as cf
import io
import json
import re
import subprocess
from typing import Any, Callable, Dict, List, Optional, Sequence

import pandas as pd

from svcore import placeholders as ph
from svcore import study as studies
from svcore.launch import basics, calls


def _plain_names(s: studies.Study, df: pd.DataFrame) -> pd.DataFrame:
    """SM-E8: a result column named as it was sent (`cfg/scen.xml:distance`) is the study's `distance`."""
    src = calls.sources(s)

    def base(f: str) -> str:
        return re.split(r"[\\/]", f)[-1].lower()
    cols = [str(c) for c in df.columns]
    for i, c in enumerate(cols):
        f, _, name = c.rpartition(":")
        if f and name in src and name not in cols and base(f) == base(src[name]):
            cols[i] = name
    df.columns = pd.Index(cols)
    return _one_name(s, df)


def _one_name(s: studies.Study, df: pd.DataFrame) -> pd.DataFrame:
    """Names equal but for case are one column (`Azimuth` for the study's `azimuth`), and an input echoed under the
    study's common name is the table's own. Two inputs of the study that differ in case alone stay two."""
    know: Dict[str, set] = {}
    for t in s.tables:
        back = {c: o for o, c in t.rename.items()}
        own = [back.get(x.name, x.name) for x in s.shared] + list(t.rename) + list(t.roles)
        own += [c for r in s.history for p in r.proposals if p.table == t.id for c in p.values]
        for c in own:
            know.setdefault(c.strip().lower(), set()).add(c)
        inputs = {c for r in s.history for p in r.proposals if p.table == t.id for c in p.values}
        for o, c in t.rename.items():
            if o in inputs and c.strip().lower() not in know:
                know[c.strip().lower()] = {o}
    out = df
    for c in list(df.columns):
        mine = know.get(str(c).strip().lower(), set())
        if len(mine) != 1 or c in mine:
            continue
        to = next(iter(mine))
        if to in out.columns:                        # both are there: one column, the study's name first
            out[to] = out[to].where(out[to].notna(), out[c])
            out = out.drop(columns=c)
        else:
            out = out.rename(columns={c: to})
    if out is not df:
        out.attrs.update(df.attrs)
    return out


READ_THREADS = 16                    # B3: result files read at once (a thread waiting on the disk or the network frees the GIL)
READ_CHUNK = 32                      # files per task


def read_bytes(files: Sequence[str]) -> List[Optional[bytes]]:
    """B3 (the owner's design): every file's bytes, read in parallel - a slot per file, allocated first; each thread
    fills only its own slot, none writes the shared output. None: the file could not be read."""
    slots: List[Optional[bytes]] = [None] * len(files)

    def some(lo: int, hi: int) -> None:
        for i in range(lo, hi):
            try:
                with open(files[i], "rb") as fh:
                    slots[i] = fh.read()
            except OSError:
                pass
    step = READ_CHUNK
    if len(files) <= step:
        some(0, len(files))
    else:                               # a task per chunk of files: a future per file costs more than a local read
        with cf.ThreadPoolExecutor(max_workers=READ_THREADS) as ex:
            for f in [ex.submit(some, lo, min(lo + step, len(files))) for lo in range(0, len(files), step)]:
                f.result()
    return slots


def _one_line(e: BaseException) -> str:
    """An error's text on one line, without pandas' "C error:" prefix and a final full stop."""
    t = " ".join(str(e).split())
    return t.replace("Error tokenizing data. C error: ", "").rstrip(".")


def read_small_csvs(files: Sequence[str], source: bool = False, bad: Optional[Dict[str, str]] = None, cut: bool = False) -> pd.DataFrame:
    """Many small CSV files (one row each, or several) as one table, fast: the bytes read in parallel (read_bytes), the
    texts joined under their header and parsed once. Files with another header are parsed as their own group.
    source: a `__file` column says which file each row came from (EV3: a row is matched to its run by its file).
    B4: empty lines, lines of spaces and rows of empty cells skipped, a cell of spaces empty, a header with no rows =
    no rows; df.attrs["skipped"] = {rows, where: [{file, lines}]} says what was skipped.
    RB-1: `bad` (file -> why) takes the files that are not a readable table - binary data, a line that cannot be parsed,
    every row cut off (fewer values than the header) - and the other files are read; without it such a file raises a
    LauncherError that names it. cut (the runs' own files, not a table merged by the user's program): a row with fewer
    values than the header is cut off - skipped and counted like an empty line; a file of nothing else is a bad file."""
    import numpy as np
    from svcore.sweep.io import SKIPPED_LINES_SHOWN, SweepError, read_csv_rows, tidy
    raw = read_bytes(files)
    unreadable = (SweepError, pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeError)

    def refuse(i: int, why: str) -> None:
        if bad is None:
            raise basics.LauncherError(f"The result file {files[i]} {why}") from None
        bad[files[i]] = why

    def parse(i: int) -> pd.DataFrame:
        # MS-1: a row that ends with a comma keeps its values under their names (read_csv_rows); values past the last
        # name are refused, with the file
        try:
            return read_csv_rows(io.StringIO(heads[i] + "\n" + bodies[i]), skip_blank_lines=False)
        except unreadable as e:
            if bad is None:
                raise basics.LauncherError(f"The result file {files[i]}: {_one_line(e)}") from None
            bad[files[i]] = f"is not a readable table: {_one_line(e)}. Check what the run wrote there, then run it again."
            return pd.DataFrame()
    heads: Dict[int, str] = {}
    groups: Dict[str, List[int]] = {}
    bodies: List[str] = [""] * len(files)
    lead = np.zeros(len(files), dtype=np.int64)      # lines before the header (empty lines at the top)
    for i, b in enumerate(raw):                      # a step per file, not per row
        if b is None:
            continue
        if b"\x00" in b:
            refuse(i, "is not a text table (it holds binary data). Check what the run wrote there, then run it again.")
            continue
        text = b.decode("utf-8-sig", errors="replace")
        rest = text.lstrip()
        lead[i] = text[:len(text) - len(rest)].count("\n")
        head, _, body = rest.partition("\n")
        body = body.rstrip()                         # a file's trailing newlines (and spaces) are not rows
        if not body:
            continue                                 # a header only: no rows
        nsep = head.count(",")
        if cut and nsep and '"' not in rest and body.count(",") != nsep * (body.count("\n") + 1):
            # RB-1: a row with fewer values than the header is cut off (the program stopped while writing): it is not
            # a result. Its line is emptied (skipped and counted below); a file with nothing else is a bad file
            lines = body.split("\n")
            short = [(n, ln.count(",") + 1) for n, ln in enumerate(lines) if ln.strip() and ln.count(",") < nsep]
            if short:
                for n, _k in short:
                    lines[n] = ""
                if not any(ln.strip() for ln in lines):
                    refuse_cut = (f"is cut off: line {short[0][0] + 2 + int(lead[i])} has {short[0][1]} of {nsep + 1} values - the program "
                                  "stopped while writing? Run it again.")
                    if bad is not None:
                        bad[files[i]] = refuse_cut
                        continue
                body = "\n".join(lines)
        bodies[i] = body + "\n"
        heads[i] = head.strip()
        groups.setdefault(head.strip(), []).append(i)
    parts = []
    where: Dict[int, List[int]] = {}
    for h, idx in groups.items():
        ix = np.array(idx, dtype=np.int64)
        counts = np.array([bodies[i].count("\n") for i in idx], dtype=np.int64)
        # every line a row (empty ones too): a row's file and line follow from the counts, no step per row
        try:
            df = read_csv_rows(io.StringIO(h + "\n" + "".join(bodies[i] for i in idx)), skip_blank_lines=False)
        except unreadable:
            df = pd.DataFrame()                      # file by file below: the message names the file
        if len(df) == int(counts.sum()):
            first = np.repeat(np.cumsum(counts) - counts, counts)
            fi = np.repeat(ix, counts)
            line = np.arange(len(df)) - first + 2 + lead[fi]
        else:                                        # a quoted line break somewhere: file by file
            one = [parse(i) for i in idx]
            fi = np.concatenate([np.full(len(d), i, dtype=np.int64) for d, i in zip(one, idx)])
            line = np.concatenate([np.arange(len(d)) + 2 + lead[i] for d, i in zip(one, idx)])
            df = pd.concat(one, ignore_index=True, sort=False)
        df, dropped = tidy(df)
        for k in dropped:
            where.setdefault(int(fi[k]), []).append(int(line[k]))
        if source:
            keep = np.ones(len(fi), dtype=bool)
            keep[dropped] = False
            df["__file"] = np.asarray(files, dtype=object)[fi[keep]]
        parts.append(df)
    out = pd.concat(parts, ignore_index=True, sort=False) if parts else pd.DataFrame()
    out.attrs["skipped"] = {"rows": sum(len(v) for v in where.values()),
                            "where": [{"file": files[i], "lines": sorted(v)[:SKIPPED_LINES_SHOWN]} for i, v in sorted(where.items())]}
    return out


def _parse_result(s: studies.Study, path: str, rdir: str) -> Dict[str, Any]:
    """One run's outputs from its result file, in the results block's format."""
    R = s.launcher.results
    if R.converter:
        args = ph.render_args(R.converter, {"path": path}, {"study_cli": basics.study_cli()}, "results.converter")
        cp = subprocess.run(args, cwd=rdir, capture_output=True, text=True, shell=False)
        if cp.returncode != 0:
            raise basics.LauncherError(f"The converter failed on {path}: {cp.stderr.strip()[:200]}")
        df = pd.read_csv(io.StringIO(cp.stdout), index_col=False)
        return df.iloc[-1].to_dict() if len(df) else {}
    if R.format == "json":
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        out = {}
        for name, keys in (R.json_keys or {}).items():
            v: Any = d
            for k in keys.split("."):
                v = v[int(k)] if isinstance(v, list) else v[k]
            out[name] = v
        return out if R.json_keys else {k: v for k, v in d.items() if not isinstance(v, (dict, list))}
    if R.format in ("csv_series", "loader"):
        if R.format == "loader":                    # any file the app reads (.bin, .mat, .csv…), one time base
            from signalviewer import load
            df = load(path).to_dataframe()
        else:
            df = pd.read_csv(path)
        return {name: _reduce(df, expr) for name, expr in (R.reduce or {}).items()}
    df = pd.read_csv(path, index_col=False)
    return df.iloc[-1].to_dict() if len(df) else {}


_REDUCERS: Dict[str, Callable[[pd.Series], float]] = {
    "max": lambda x: float(x.max()), "min": lambda x: float(x.min()), "mean": lambda x: float(x.mean()),
    "last": lambda x: float(x.iloc[-1]), "first": lambda x: float(x.iloc[0]), "std": lambda x: float(x.std()),
    "absmax": lambda x: float(x.abs().max()), "rms": lambda x: float((x ** 2).mean() ** 0.5)}


def _reduce(df: pd.DataFrame, expr: str) -> float:
    """`max(x)`, `absmax(roll)`, `last(t)`… - one reducer of one column of a time series."""
    m = re.fullmatch(r"\s*(\w+)\(\s*([^()]+?)\s*\)\s*", expr)
    if not m or m.group(1) not in _REDUCERS or m.group(2) not in df.columns:
        raise basics.LauncherError(f"results.reduce '{expr}': write reducer(column), reducer one of {', '.join(_REDUCERS)}, "
                            f"column one of {', '.join(map(str, df.columns[:10]))}.")
    return _REDUCERS[m.group(1)](pd.to_numeric(df[m.group(2)], errors="coerce"))


def _rows_of(s: studies.Study, rdir: str, files: Sequence[str]) -> pd.DataFrame:
    """Every row of these result files as one table with a `__file` column: CSV rows read in parallel and parsed once
    (read_small_csvs); another format (JSON, a series reduced, a converter) a row per file."""
    if not files:
        return pd.DataFrame()
    if s.launcher.results.format == "csv_row" and not s.launcher.results.converter:
        bad: Dict[str, str] = {}
        own = basics.merge_settings(s)["by"] == "app"       # each file is a run's own (a merged table is the user's program's)
        df = _plain_names(s, read_small_csvs(files, source=True, bad=bad, cut=own))
        # RB-1: a file whose rows have none of the outputs Columns expects (all there, all empty) is no result either
        outs = [c for t in s.tables for c, role in (t.roles or {}).items() if role == "output" and c in df.columns]
        if own and outs and len(df):
            empty = df[outs].isna().all(axis=1)
            for f in df.loc[empty, "__file"].unique():
                if bool(empty[df["__file"] == f].all()):
                    bad[str(f)] = (f"has no output value ({', '.join(outs[:4])}{'...' if len(outs) > 4 else ''} are empty) - the program "
                                   "stopped before writing them? See the run's log, then run it again.")
            if any(f in bad for f in df["__file"].unique()):
                keep, at = df[~df["__file"].isin(list(bad))].reset_index(drop=True), df.attrs
                df = keep
                df.attrs.update(at)
        df.attrs["bad"] = bad
        return df
    recs = []
    for f in files:
        try:
            recs.append({**_parse_result(s, f, rdir), "__file": f})
        except basics.LauncherError:                    # the converter failed, a reducer is wrong: said, as before
            raise
        except (OSError, ValueError, KeyError, IndexError):     # half written, or not this format: no row (yet)
            continue
    return _plain_names(s, pd.DataFrame.from_records(recs)) if recs else pd.DataFrame()


def _skipped_sum(a: Dict[str, Any], b: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    from svcore.sweep.io import skipped_merge
    return skipped_merge([a, b])
