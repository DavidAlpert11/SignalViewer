"""Describing the columns and guessing their roles and scales (see svcore/sweep/__init__.py)."""
import os
import re
from typing import Dict, List

import numpy as np
import pandas as pd

ROLES = ("param", "hold", "output", "id", "recording", "ignore", "mc_seed")    # mc_seed: the Monte Carlo seed (MC)
SCALES = ("linear", "log", "category", "ordinal")
PARALLEL_CELLS = 5_000_000            # from here the columns are described on several cores

_HOLD_NAME = re.compile(r"scen|case|seed|weather|disturb|noise|wind|env(iron)?|condition|תרחיש|מקרה", re.I)
_PATH_NAME = re.compile(r"path|file|record|log|הקלטה|קובץ", re.I)
_PATH_VALUE = re.compile(r"[\\/]|\.(?:csv|txt|tsv|bin|log|mat|ulg|parquet|pq|h5|hdf5|mcap|db3|tlog)$", re.I)
# MC (owner, 2026-12-21): a column named exactly so is the Monte Carlo seed - its samples are judged together, not as
# scenarios (svcore/montecarlo.py)
_SEED_NAME = re.compile(r"^(seed|mc|mc_index|iteration)$", re.I)
_ID_NAME = re.compile(r"(^|_)(run|id|index|idx|row)(_|$)|run_?id|^#$", re.I)


def _is_number(s: pd.Series) -> bool:
    return pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s)


def _looks_like_paths(s: pd.Series) -> bool:
    """A text column whose values are file names or paths: where each run's recording is."""
    vals = s.dropna().astype(str).head(200)
    return len(vals) > 0 and float(vals.str.contains(_PATH_VALUE).mean()) >= 0.8


def describe_column(s: pd.Series, rows: int) -> Dict:
    """What the guess (and the UI) needs: kind, how many distinct values, range, missing, constant."""
    miss = s.isna().to_numpy()
    n_missing = int(miss.sum())
    vals = s[~miss] if n_missing else s
    uniq = pd.unique(vals.to_numpy())                    # one hash pass for the count and the values (2026-11-13: speed)
    nunique = len(uniq)
    info: Dict = {"name": str(s.name), "kind": "number" if _is_number(s) else "text",
                  "distinct": nunique, "missing": n_missing,
                  "constant": nunique <= 1, "empty": n_missing > 0.9 * rows}
    if info["kind"] == "text" and nunique > 1:
        info["paths"] = _looks_like_paths(s)
    if info["kind"] == "number" and nunique:
        uf = np.asarray(uniq, dtype=float)                 # min, max, whole numbers: from the distinct values only
        info["min"] = float(uf.min())
        info["max"] = float(uf.max())
        info["integer"] = bool(np.all(np.mod(uf, 1) == 0))
    if nunique <= 50:
        u = uniq
        try:
            u = sorted(u)
        except TypeError:
            u = sorted(map(str, u))
        info["values"] = [v.item() if hasattr(v, "item") else v for v in u]
    return info


def _grid_like(c: Dict, rows: int) -> bool:
    """An input sits on a few values that repeat across many runs."""
    return c["distinct"] <= max(12, min(200, rows // 20))


def guess_scale(c: Dict) -> str:
    if c["kind"] == "text":
        return "category"
    if c["distinct"] <= 12 and c.get("integer"):
        return "ordinal"
    lo, hi = c.get("min"), c.get("max")
    if lo is not None and lo > 0 and hi / lo >= 1000:
        return "log"
    return "linear"


def guess_roles(cols: List[Dict], rows: int) -> List[str]:
    """See the module docstring: outputs are the trailing block from the first measurement-like column."""
    first_out = len(cols)
    for i, c in enumerate(cols):
        if c["constant"] or c["empty"] or c.get("paths") or _SEED_NAME.match(c["name"]):
            continue
        # a measurement: many distinct numbers - or, in a small table, fractional values that never repeat
        unique_frac = not c.get("integer", True) and c["distinct"] >= rows - c["missing"] and rows >= 4
        if c["kind"] == "number" and (not _grid_like(c, rows) or unique_frac) and not _ID_NAME.search(c["name"]):
            first_out = i
            break
    roles = []
    for i, c in enumerate(cols):
        if c["constant"] or c["empty"]:
            roles.append("ignore")
        elif _SEED_NAME.match(c["name"]):
            roles.append("mc_seed")
        elif c["name"] == "round" and c["kind"] == "number":     # EV0f: the launcher's round - never a parameter or output
            roles.append("id")
        elif c.get("paths") and (c["distinct"] > rows // 2 or _PATH_NAME.search(c["name"])):
            roles.append("recording")
        elif c["distinct"] == rows and rows > 50 and (_ID_NAME.search(c["name"]) or c.get("integer") or c["kind"] == "text"):
            roles.append("id")
        elif i >= first_out and c["kind"] != "text":          # text (labels, notes) cannot be limited or optimized: a scenario
            roles.append("output")
        elif _HOLD_NAME.search(c["name"]) or i >= first_out:
            roles.append("hold")
        else:
            roles.append("param")
    return roles


# a name that reads as a result of a run (SX: the student's review - "k,c,overshoot,settling_time,run_id")
_OUT_NAME = re.compile(r"(overshoot|settl|rise|error|err_|rmse|mse|cost|energy|margin|peak|loss|score|fuel|power|"
                       r"temp|sat|time_to|duration|max_|min_|mean_|_max|_min|_mean|_rms|result|output|out_)", re.I)


def guess_from_names(names: List[str]) -> Dict[str, str]:
    """EV0c: the roles of a table that does not exist yet, from its header line alone (*Paste a header line*): an id
    or a file -> ignore; a scenario-like name (wind, seed, case ...) -> hold; the inputs come first, so the columns
    up to the last scenario-like name are parameters and the ones after it outputs. With no scenario-like name
    the columns before the first result-like name (overshoot, settling_time, energy, ...) are the inputs; with neither,
    nothing tells inputs from outputs: all are outputs, and the user marks the parameters."""
    last_in = max((i for i, n in enumerate(names) if _HOLD_NAME.search(n)), default=-1)
    if last_in < 0:          # no scenario: the columns before the first result-like name are the inputs (the review's
        last_in = next((i for i, n in enumerate(names) if _OUT_NAME.search(n)), -1)   # k,c,overshoot,... - k, c in)
    out: Dict[str, str] = {}
    for i, n in enumerate(names):
        if _SEED_NAME.match(n):
            out[n] = "mc_seed"
        elif _ID_NAME.search(n) or _PATH_NAME.search(n):
            out[n] = "ignore"
        elif _HOLD_NAME.search(n):
            out[n] = "hold"
        else:
            out[n] = "param" if i < last_in else "output"
    return out


def describe(df: pd.DataFrame) -> List[Dict]:
    rows = len(df)
    if rows * df.shape[1] >= PARALLEL_CELLS and (os.cpu_count() or 1) > 1:
        # a big table (owner, 2026-12-06: an 800 MB file took long): the columns' hash passes on several cores -
        # pandas' unique releases the GIL (3.4x on 4 cores for 3M rows x 15); the same answer, column by column
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as ex:
            cols = list(ex.map(lambda c: describe_column(df[c], rows), df.columns))
    else:
        cols = [describe_column(df[c], rows) for c in df.columns]
    for c, role in zip(cols, guess_roles(cols, rows)):
        c["role"] = role
        c["scale"] = guess_scale(c)
    return cols


