"""AR 4 (owner, 2026-12-10: "automatic reports for recordings and Sweeps - something good, it is important"): a results
table read with no question asked - what Sweeps can say before the user sets a goal or a limit.

* the table: runs, parameters (what is chosen), scenarios (what must be held across), results; runs with no result;
  whether every combination of the inputs was run, and how many times
* what moves each result: the share of its spread each input explains alone (eta squared: the spread of the means per
  value over the whole spread; a column with many values in eight bins of equal counts) - the rest is what the inputs
  do together, or noise
* failures: a 0 / 1 result named as one (crash, fail, abort...; ok / success / pass the other way round) - how often,
  and where most
* the sets that hold up: per parameter set its worst case over the scenarios (the largest error, the longest time...;
  directions guessed from the names, and said so), failures first; how many sets no other beats on every result
* what the table says (`said`: svcore/sweep/conclude.py), and what to try next: combinations never run

Every number is computed on all the rows. Pure: no drawing, no app (app/reportparts_sweep_auto.py writes it).
"""
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from svcore.sweep.conclude import MOST_SETS, read
from svcore.sweep.evaluate import source_of

# a result whose smaller value is better / larger is better, by its name (a guess - the report says it is one)
_HIGHER = re.compile(r"margin|score|success|accura|efficien|endurance|reward|yield|throughput|(^|_)range|lift|quality|(^|_)ok($|_)|pass", re.I)
_LOWER = re.compile(r"err|time|settl|overshoot|energy|cost|loss|drag|crash|fail|abort|miss|rms|noise|delay|latency|power|fuel|"
                    r"consum|violat|deviat|drift|temp|vibr|jerk|collision|diverg|unstable|residual|std|peak|max_", re.I)
_FAIL = re.compile(r"crash|fail|abort|diverg|unstable|collision|violat|error_flag|lost", re.I)
_SUCCESS = re.compile(r"success|(^|_)ok($|_)|pass|valid|converg|stable", re.I)
MAX_SETS_PARETO = 5000


def direction(name: str) -> Optional[str]:
    """'min' (smaller is better), 'max' or None, from the column's name."""
    if _HIGHER.search(name):
        return "max"
    if _LOWER.search(name):
        return "min"
    return None


def _binary(y: np.ndarray) -> bool:
    v = y[np.isfinite(y)]
    return v.size > 0 and bool(np.all((v == 0) | (v == 1)))


def failure_of(name: str, y: np.ndarray) -> Optional[np.ndarray]:
    """A 0 / 1 result that says a run failed -> a boolean per row (NaN rows False), else None."""
    if not _binary(y):
        return None
    if _FAIL.search(name):
        return np.nan_to_num(y) == 1
    if _SUCCESS.search(name):
        return np.isfinite(y) & (y == 0)
    return None


def _numeric(s: pd.Series) -> Optional[np.ndarray]:
    if s.dtype == bool:
        return s.to_numpy(dtype=np.float64)
    if not pd.api.types.is_numeric_dtype(s):
        return None
    return s.to_numpy(dtype=np.float64)


def _groups(s: pd.Series, bins: int = 8) -> Tuple[np.ndarray, List[Any]]:
    """A column as group codes: its values (12 or fewer), else `bins` bins of about equal counts; and each group's label."""
    vals = s.dropna().unique()
    if len(vals) <= 12 or not pd.api.types.is_numeric_dtype(s):
        order = sorted(vals, key=lambda v: (str(type(v)), v)) if pd.api.types.is_numeric_dtype(s) else list(pd.unique(s.dropna()))
        index = {v: i for i, v in enumerate(order)}
        codes = np.array([index.get(v, -1) for v in s], dtype=np.int64)
        return codes, list(order)
    q = pd.qcut(s, bins, duplicates="drop")
    cats = list(q.cat.categories)
    return q.cat.codes.to_numpy(dtype=np.int64), ["%.4g – %.4g" % (c.left, c.right) for c in cats]


def eta2(y: np.ndarray, codes: np.ndarray) -> Optional[float]:
    """The share of y's spread (sum of squares) its group means explain; None with no spread."""
    ok = np.isfinite(y) & (codes >= 0)
    y, c = y[ok], codes[ok]
    if y.size < 3:
        return None
    total = float(np.sum((y - y.mean()) ** 2))
    if total <= 0:
        return None
    n = np.bincount(c)
    s = np.bincount(c, weights=y)
    has = n > 0
    means = s[has] / n[has]
    return float(np.clip(np.sum(n[has] * (means - y.mean()) ** 2) / total, 0.0, 1.0))


def effect(y: np.ndarray, codes: np.ndarray, labels: Sequence[Any]) -> List[Dict]:
    """Per value of an input: the result's mean, least, most and how many runs."""
    out = []
    for i, lab in enumerate(labels):
        v = y[(codes == i) & np.isfinite(y)]
        if v.size:
            out.append({"value": lab, "mean": float(v.mean()), "min": float(v.min()), "max": float(v.max()), "n": int(v.size)})
    return out


def _pareto(m: np.ndarray) -> int:
    """How many rows of m (smaller is better in every column) no other row beats in all and in one strictly."""
    ok = np.all(np.isfinite(m), axis=1)
    m = m[ok]
    keep = 0
    for i in range(len(m)):
        better = np.all(m <= m[i], axis=1) & np.any(m < m[i], axis=1)
        keep += 0 if better.any() else 1
    return keep


def analyse(df: pd.DataFrame, roles: Dict[str, str], top_sets: int = 5) -> Dict[str, Any]:
    """The whole reading of a results table with these roles (param / hold / output / id / ignore...)."""
    params = [c for c in df.columns if roles.get(c) == "param"]
    holds = [c for c in df.columns if roles.get(c) == "hold"]
    outputs = [c for c in df.columns if roles.get(c) == "output"]
    rows = int(len(df))
    out: Dict[str, Any] = {"rows": rows, "params": [], "holds": [], "outputs": [], "drivers": {}, "failures": [], "sets": None,
                           "next": [], "grid": None, "missing": 0, "constant": [], "cannot": [], "said": [], "at_end": []}

    def describe(c: str) -> Dict[str, Any]:
        s = df[c]
        vals = s.dropna().unique()
        d: Dict[str, Any] = {"name": c, "distinct": int(len(vals))}
        if pd.api.types.is_numeric_dtype(s) and len(vals):
            d.update(lo=float(np.nanmin(s.to_numpy(dtype=np.float64))), hi=float(np.nanmax(s.to_numpy(dtype=np.float64))))
            if len(vals) <= 8:
                d["values"] = sorted(float(v) for v in vals)
        elif len(vals) <= 8:
            d["values"] = [str(v) for v in pd.unique(s.dropna())]
        return d

    out["params"] = [describe(c) for c in params]
    out["holds"] = [describe(c) for c in holds]
    inputs = params + holds
    # SF-1: what cannot be judged is said - a table with no parameter was reported as "all is well"
    if not params:
        out["cannot"].append("params")
    # inputs sampled over their ranges (hundreds of values, not a few that repeat) are no grid: nothing is "never run"
    sampled = any(d["distinct"] > max(12, min(200, rows // 20)) for d in out["params"])
    out["sampled"] = sampled
    if inputs and rows and not sampled:
        combos = int(df[inputs].drop_duplicates().shape[0])
        full = int(np.prod([max(1, df[c].nunique(dropna=True)) for c in inputs], dtype=np.float64))
        out["grid"] = {"combos": combos, "full": full, "repeats": rows / combos if combos else 0.0}
    nums: Dict[str, np.ndarray] = {}
    fails: Dict[str, np.ndarray] = {}
    for c in outputs:
        y = _numeric(df[c])
        if y is None:
            continue
        fin = np.isfinite(y)
        d = describe(c)
        d["direction"] = direction(c)
        f = failure_of(c, y)
        if f is not None:
            d["failure"] = True
            d["failOn"] = 1 if _FAIL.search(c) else 0     # ok / success / pass: 0 is the failure
            fails[c] = f
        elif fin.any() and float(np.nanmax(y)) == float(np.nanmin(y)):
            out["constant"].append(c if fin.all() else f"{c} ({int(fin.sum())} / {len(y)})")
            continue
        else:
            d["mean"] = float(np.nanmean(y)) if fin.any() else None
        out["outputs"].append(d)
        nums[c] = y
    if not nums:
        out["cannot"].append("outputs")
    if nums:
        no_result = ~np.any(np.column_stack([np.isfinite(y) for y in nums.values()]), axis=1)
        out["missing"] = int(no_result.sum())
    codes = {c: _groups(df[c]) for c in inputs}
    # what moves each result
    for c, y in nums.items():
        if c in fails:
            continue
        shares = [(i, eta2(y, codes[i][0])) for i in inputs]
        ranked = sorted([(i, s) for i, s in shares if s is not None], key=lambda x: -x[1])
        if not ranked:
            continue
        first = ranked[0][0]
        out["drivers"][c] = {"shares": [{"input": i, "share": s, "kind": "param" if i in params else "hold"} for i, s in ranked],
                             "together": max(0.0, 1.0 - sum(s for _, s in ranked)),
                             "effect": {"input": first, "values": effect(y, *codes[first])}}
    # failures: how often and where most
    for c, f in fails.items():
        rate = float(f.mean()) if f.size else 0.0
        where = []
        for i in inputs:
            cd, labels = codes[i]
            per = [{"value": lab, "rate": float(f[cd == k].mean()), "n": int((cd == k).sum())} for k, lab in enumerate(labels) if (cd == k).any()]
            spread = max(p["rate"] for p in per) - min(p["rate"] for p in per) if per else 0.0
            where.append({"input": i, "spread": spread, "per": per})
        where.sort(key=lambda w: -w["spread"])
        out["failures"].append({"name": c, "rate": rate, "count": int(f.sum()), "where": where[:3]})
    # the sets that hold up: each parameter set's worst case over the scenarios
    directed = [c for c in nums if c not in fails and direction(c)]
    if nums and not directed and not fails:
        out["cannot"].append("direction")
    if params and (directed or fails):
        keys = df[params].astype(object).where(df[params].notna(), None)
        set_id = pd.factorize(pd.MultiIndex.from_frame(keys.astype(str)))[0]
        n_sets = int(set_id.max()) + 1 if set_id.size else 0
        cols: Dict[str, np.ndarray] = {}
        for c in directed:
            y = nums[c]
            s = pd.Series(y).groupby(set_id)
            cols[c] = (s.max() if direction(c) == "min" else s.min()).to_numpy(dtype=np.float64)
        fail_rate = np.zeros(n_sets)
        if fails:
            anyf = np.any(np.column_stack(list(fails.values())), axis=1)
            fail_rate = pd.Series(anyf.astype(float)).groupby(set_id).mean().to_numpy(dtype=np.float64)
        runs_per = np.bincount(set_id, minlength=n_sets)
        scen_per = (df[holds].assign(_s=set_id).drop_duplicates().groupby("_s").size().reindex(range(n_sets), fill_value=0).to_numpy()
                    if holds else runs_per)
        primary = directed[0] if directed else None
        key = np.zeros(n_sets) if primary is None else (cols[primary] if direction(primary) == "min" else -cols[primary])
        order = np.lexsort((np.nan_to_num(key, nan=np.inf), fail_rate))
        # C4: a worst case is told only of the sets that ran every scenario; none did: the best of each scenario instead
        n_scen = int(df[holds].drop_duplicates().shape[0]) if holds else 0
        whole = scen_per >= n_scen if holds else np.ones(n_sets, bool)
        order = order[whole[order]]
        first_row = pd.Series(np.arange(rows)).groupby(set_id).first().to_numpy()
        best: List[Dict[str, Any]] = []
        for s in order[:top_sets]:
            r = int(first_row[s])
            best.append({"values": {p: _plain(df[p].iloc[r]) for p in params}, "worst": {c: float(cols[c][s]) for c in directed},
                         "failRate": float(fail_rate[s]), "runs": int(runs_per[s]), "scenarios": int(scen_per[s])})
        pareto = None
        if 1 < len(directed) + (1 if fails else 0) and n_sets <= MAX_SETS_PARETO:
            m = np.column_stack([cols[c] if direction(c) == "min" else -cols[c] for c in directed] + ([fail_rate] if fails else []))
            pareto = _pareto(m)
        never = int(np.sum(fail_rate == 0)) if fails else None
        out["sets"] = {"count": n_sets, "primary": primary, "directed": directed, "best": best, "pareto": pareto, "neverFail": never,
                       "scenarios": n_scen, "whole": int(whole.sum()),
                       "each": _each(df, params, holds, primary, nums, fails) if not whole.all() else []}
        # what the table says, by the one set of rules (svcore/sweep/conclude.py): a best at the end of the range by chance,
        # or noise "explained by no input alone", is not a finding
        if best and primary is not None and whole.all() and n_sets <= MOST_SETS and not df[params].isna().any(axis=None):
            fine = np.asarray(fail_rate == fail_rate.min())
            src = source_of(df)
            out["said"] = read(df[params].iloc[first_row], key, fine, primary, unnamed=[src] if src else [])
        ends = {d["name"]: (d["lo"], d["hi"]) for d in out["params"] if "lo" in d and d["distinct"] >= 3}
        out["at_end"] = [p for p in params if best and p in ends and best[0]["values"][p] in ends[p]]
    g = out["grid"]
    if g and g["combos"] < g["full"]:
        out["next"].append({"kind": "gaps", "missing": g["full"] - g["combos"], "full": g["full"]})
    return out


def _each(df: pd.DataFrame, params: List[str], holds: List[str], primary: Optional[str], nums: Dict[str, np.ndarray],
          fails: Dict[str, np.ndarray]) -> List[Dict[str, Any]]:
    """The best run of each scenario (at most 12): its parameters and the result it is ranked by - for a table where the
    sets were not each run in every scenario. A run that failed is not the best of anything."""
    if primary is None:
        return []
    y = nums[primary] * (1.0 if direction(primary) == "min" else -1.0)
    ok = np.isfinite(y)
    for f in fails.values():
        ok &= ~f
    out = []
    for values, idx in df.groupby(holds, sort=True, dropna=False, observed=True).indices.items():
        idx = np.asarray(idx)
        good = idx[ok[idx]]
        r = int(good[np.argmin(y[good])]) if len(good) else None
        vs = values if isinstance(values, tuple) else (values,)
        out.append({"at": {h: _plain(v) for h, v in zip(holds, vs)}, "runs": int(len(idx)),
                    "values": {p: _plain(df[p].iloc[r]) for p in params} if r is not None else None,
                    "best": float(nums[primary][r]) if r is not None else None})
        if len(out) == 12:
            break
    return out


def _plain(v: Any) -> Any:
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return float(v)
    return v


def roles_of(df: pd.DataFrame, question: Optional[Dict] = None) -> Dict[str, str]:
    """The roles the study set (its question's), else the guess Sweeps makes on opening the table."""
    q = question or {}
    if q.get("roles"):
        return dict(q["roles"])
    from svcore.sweep.columns import describe as describe_columns
    return {c["name"]: c["role"] for c in describe_columns(df)}
