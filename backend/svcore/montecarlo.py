"""MC (owner, 2026-12-21): Monte Carlo in a study - each set judged over random samples (seeds), the ONE home of it.

The study's `monte_carlo` block (kept in `Study.extra`; no block: Monte Carlo off, every proposal as before):

    count      samples per set (default 20)
    seeds      the seeds as typed ("1:20", "3, 7, 11"; read as Columns reads values) - default 1..count; a list shorter
               than count goes on after its last seed
    mode       "per_run"  one run per sample: every set x scenario combination runs once per seed, the SAME seeds for
                          every set (common random numbers - two sets are compared on the same draws)
               "inside"   one run per set x scenario; the program draws the samples itself (from {{seed}}, {{mc_count}}
                          of them) and writes one row per sample
    statistic  how a set's samples in one scenario are judged: mean | median | p90 (90 % of the samples at least this
               good) | worst; then the table's `aggregate` judges across the scenarios, as always
    chance     a condition holds in a scenario when at least this share of the samples meet it (default by the
               statistic: worst 1.0, p90 0.9, mean / median 0.5)
    column     the seed column's name in the runs (default "seed")
    adaptive   {top: 5, up_to: 100, step: count} - optional: while the best and the runner-up cannot be told apart,
               the next round adds `step` more seeds to the `top` sets only, up to `up_to` samples per set
    enabled    false: the block kept, Monte Carlo off

Where it acts: `scenarios.runs_of` (the one place every way of proposing goes through) expands each run by the seeds;
`sweeps_common.answer_table` and `sweep/evaluate.py` reduce a set's samples in one scenario to one value before the
scenarios are judged (the same helpers here, so the study's ranking and the Results screen agree); `rank` adds a
confidence interval per leading set and the paired comparison of the best with the runner-up; `loop` adds the
adaptive rounds (reason "samples").
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

STATISTICS = ("mean", "median", "p90", "worst")
MODES = ("per_run", "inside")
CHANCE = {"mean": 0.5, "median": 0.5, "p90": 0.9, "worst": 1.0}
# below this many samples an interval says little (a tail statistic needs more): the comparison says "too few"
MIN_SAMPLES = {"mean": 10, "median": 10, "p90": 20, "worst": 20}
DEFAULT_COUNT = 20
DEFAULT_COLUMN = "seed"
BOOT = 2000                 # bootstrap resamples
CI_TOP = 10                 # the leading sets that get an interval (each costs BOOT resamples)
VERDICTS = ("better", "cannot_tell", "too_few")


@dataclass
class Adaptive:
    top: int = 5
    up_to: int = 100
    step: int = 0           # seeds added per round to each leading set (0: count)


@dataclass
class Settings:
    count: int = DEFAULT_COUNT
    seeds: List[int] = field(default_factory=lambda: list(range(1, DEFAULT_COUNT + 1)))
    mode: str = "per_run"
    statistic: str = "mean"
    chance: float = CHANCE["mean"]
    column: str = DEFAULT_COLUMN
    adaptive: Optional[Adaptive] = None

    @property
    def per_run(self) -> bool:
        return self.mode == "per_run"


def _int(v: Any, default: int, lo: int = 1) -> int:
    try:
        return max(lo, int(v)) if v is not None and not isinstance(v, bool) else default
    except (TypeError, ValueError):
        return default


def read_seeds(raw: Any) -> List[int]:
    """The seeds as typed ("1:20", "3, 7", [1, 2]) - whole numbers, each once, in order; unreadable: []."""
    from svcore import run_pool
    vals: List[Any]
    if isinstance(raw, (list, tuple)):
        vals = list(raw)
    elif isinstance(raw, (int, float)) and not isinstance(raw, bool):
        vals = [raw]
    elif isinstance(raw, str):
        try:
            vals = run_pool.parse_values(raw)          # returns floats: cast below
        except run_pool.PoolError:
            return []
    else:
        return []
    out: List[int] = []
    for v in vals:
        try:
            f = float(v)
        except (TypeError, ValueError):
            continue
        if math.isfinite(f) and int(round(f)) not in out:
            out.append(int(round(f)))
    return out


def extend(seeds: Sequence[int], n: int) -> List[int]:
    """The first n seeds: the list, then on after its largest seed."""
    out = list(seeds[:n])
    nxt = (max(seeds) if seeds else 0) + 1
    while len(out) < n:
        if nxt not in out:
            out.append(nxt)
        nxt += 1
    return out


def from_block(raw: Any) -> Optional[Settings]:
    """The `monte_carlo` block read leniently: anything unreadable takes its default; None: Monte Carlo off."""
    if not isinstance(raw, dict) or raw.get("enabled") is False:
        return None
    typed = read_seeds(raw.get("seeds"))
    count = _int(raw.get("count"), len(typed) or DEFAULT_COUNT, lo=0)
    if count < 1:
        return None
    stat = str(raw.get("statistic")) if raw.get("statistic") in STATISTICS else "mean"
    ch = raw.get("chance")
    chance = float(ch) if isinstance(ch, (int, float)) and not isinstance(ch, bool) and 0 < ch <= 1 else CHANCE[stat]
    col = raw.get("column")
    ad = raw.get("adaptive")
    adaptive = None
    if ad is True or (isinstance(ad, dict) and ad.get("enabled") is not False):
        d = ad if isinstance(ad, dict) else {}
        up_to = _int(d.get("up_to"), max(100, count))
        adaptive = Adaptive(top=_int(d.get("top"), 5, lo=2), up_to=max(up_to, count), step=_int(d.get("step"), count))
    return Settings(count=count, seeds=extend(typed, count) if typed else list(range(1, count + 1)),
                    mode=str(raw.get("mode")) if raw.get("mode") in MODES else "per_run", statistic=stat, chance=chance,
                    column=col.strip() if isinstance(col, str) and col.strip() else DEFAULT_COLUMN, adaptive=adaptive)


def settings(s: Any) -> Optional[Settings]:
    """The study's Monte Carlo (its `monte_carlo` block); None when it has none."""
    return from_block(getattr(s, "extra", {}).get("monte_carlo"))


def needs(chance: float) -> int:
    """The fewest samples that can say *chance of them meet a limit*: one in so many may fail, so at least so many (1: all of them)."""
    return 1 if chance >= 1 else math.ceil(1 / (1 - chance) - 1e-9)


def warnings(st: Optional[Settings]) -> List[str]:
    """What in the block cannot work as meant - said, never corrected silently (the panel and `study show` say it)."""
    out: List[str] = []
    if st is None:
        return out
    need = MIN_SAMPLES.get(st.statistic, 10)
    if st.adaptive is not None and st.adaptive.up_to < need:
        out.append(f"adaptive.up_to is {st.adaptive.up_to}, but telling the best from the runner-up by the {st.statistic} "
                   f"needs at least {need} samples in common: they can never be told apart - raise up_to to {need} or more.")
    most = st.adaptive.up_to if st.adaptive is not None and st.per_run else st.count          # (the leading combinations get so many)
    if most < needs(st.chance):
        out.append(f"{most} samples: too few to say that {st.chance * 100:g} % of them meet a limit - at least {needs(st.chance)}.")
    if st.adaptive is not None and not st.per_run:
        out.append("adaptive needs mode per_run (more seeds of a combination); with mode inside raise count instead.")
    return out


def describe(st: Optional[Settings]) -> Optional[Dict[str, Any]]:
    """The block as the panel shows it (every value resolved, `warnings` - what cannot work as meant), None when off."""
    if st is None:
        return None
    return {"count": st.count, "seeds": st.seeds, "mode": st.mode, "statistic": st.statistic, "chance": st.chance,
            "column": st.column, "warnings": warnings(st), "runs_per_combo": st.count if st.per_run else 1,
            "adaptive": None if st.adaptive is None else {"top": st.adaptive.top, "up_to": st.adaptive.up_to,
                                                           "step": st.adaptive.step}}


# ------------------------------------------------------------------ proposing: the runs of a set

def expand(combos: List[Dict[str, Any]], st: Optional[Settings]) -> List[Dict[str, Any]]:
    """per_run: each scenario combination once per seed (the same seeds for every set); otherwise as given."""
    if st is None or not st.per_run:
        return combos
    return [{**c, st.column: seed} for c in combos for seed in st.seeds]


def factor(st: Optional[Settings]) -> int:
    """Runs per scenario combination."""
    return st.count if st is not None and st.per_run else 1


def placeholders(st: Optional[Settings], proposal: Any) -> Dict[str, Any]:
    """One run's Monte Carlo placeholders for the launcher (proposal: a Proposal, its values, or None for what every
    run of the round shares): per_run {{seed}} {{mc_index}} (1-based, the seed's place in
    the study's seeds) {{mc_count}}; inside {{seed}} (the base seed - the same for every set) {{mc_count}}; off: {}."""
    if st is None:
        return {}
    if not st.per_run:
        return {"seed": st.seeds[0], "mc_count": st.count}
    vals = proposal if isinstance(proposal, dict) else (getattr(proposal, "values", None) or {})
    seed = vals.get(st.column)
    if seed is None:
        return {"mc_count": st.count}
    seed = int(round(float(seed)))
    idx = st.seeds.index(seed) + 1 if seed in st.seeds else st.count + max(1, seed - max(st.seeds))
    return {"seed": seed, "mc_index": idx, "mc_count": st.count}


def label_samples(rows: pd.DataFrame, st: Optional[Settings], by: str = "run_id") -> pd.DataFrame:
    """inside: the rows the runs returned, each labelled with its sample number (1..n within its run - the `by`
    column, else all the rows are one run's) in the seed column when the program wrote none - so the samples of two
    sets pair by their order."""
    if st is None or st.per_run or st.column in rows.columns or len(rows) < 1:
        return rows
    n = rows.groupby(by, sort=False, dropna=False).cumcount().to_numpy() + 1 if by in rows.columns \
        else np.arange(1, len(rows) + 1)
    return rows.assign(**{st.column: n})


# ------------------------------------------------------------------ judging: one value per set x scenario

def stat_axis(x: np.ndarray, statistic: str) -> np.ndarray:
    """The statistic of minimised values over the last axis - the bootstrap's form of `reduce_groups` (the same
    definitions: p90 = the linear quantile, as pandas'). Every value is there: the bootstrap pairs only seeds with a
    value in every scenario (numpy's nan-quantile is 20x slower)."""
    if statistic == "median":
        return np.median(x, axis=-1)
    if statistic == "p90":
        return np.quantile(x, 0.9, axis=-1)
    if statistic == "worst":
        return np.max(x, axis=-1)
    return np.mean(x, axis=-1)


def reduce_groups(group: np.ndarray, j: np.ndarray, ok: np.ndarray, statistic: str, chance: float,
                  n_groups: Optional[int] = None) -> Dict[str, np.ndarray]:
    """Per group (a set in one scenario): the statistic of the samples' minimised objective `j` (samples without a
    value left out - a minimised p90 is the pessimistic side for both min and max goals), the share of samples that
    meet the conditions, whether that share reaches `chance` (the chance constraint), and the samples counted."""
    group = np.asarray(group, dtype=np.int64)
    n_g = int(n_groups if n_groups is not None else (group.max() + 1 if len(group) else 0))
    n = np.bincount(group, minlength=n_g).astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        share = np.bincount(group, weights=np.asarray(ok, float), minlength=n_g) / n
    g = pd.Series(np.asarray(j, float)).groupby(group)
    r = g.median() if statistic == "median" else g.quantile(0.9) if statistic == "p90" else g.max() \
        if statistic == "worst" else g.mean()
    val = np.full(n_g, np.nan)
    val[r.index.to_numpy(dtype=int)] = r.to_numpy(dtype=float)
    return {"value": val, "share": share, "ok": share >= chance - 1e-12, "n": n}


def chance_value(group: np.ndarray, v: np.ndarray, n_groups: int, chance: float, lower_is_worse: bool) -> np.ndarray:
    """Per group, the value that `chance` of its samples reach: the m-th best of n, m = ceil(chance x n) (a missing
    value is the worst) - so the limit holds on it exactly when at least that share of the samples meet the limit."""
    group = np.asarray(group, dtype=np.int64)
    v = np.asarray(v, float)
    out = np.full(n_groups, np.nan)
    if not len(v):
        return out
    bad = np.where(np.isfinite(v), -v if lower_is_worse else v, np.inf)     # ascending = best first
    order = np.lexsort((bad, group))
    n = np.bincount(group, minlength=n_groups)
    starts = np.concatenate([[0], np.cumsum(n)[:-1]])
    m = np.maximum(1, np.ceil(chance * n - 1e-9).astype(int))
    has = n > 0
    out[np.flatnonzero(has)] = v[order[(starts + m - 1)[has]]]
    return out


# ------------------------------------------------------------------ confidence: bootstrap over the common seeds

AGG = {"worst": lambda a: np.max(a, axis=0), "mean": lambda a: np.mean(a, axis=0),
       "median": lambda a: np.median(a, axis=0), "p90": lambda a: np.quantile(a, 0.9, axis=0),
       "best": lambda a: np.min(a, axis=0)}


@dataclass
class Samples:
    """One set's samples in one table: per scenario cell (rows) and seed (columns) the minimised objective."""
    seeds: np.ndarray            # the seed labels (columns)
    j: np.ndarray                # cells x seeds, NaN where a sample is missing
    aggregate: str = "worst"     # the table's judge across the scenarios


def samples_of(cid: np.ndarray, seed: np.ndarray, j: np.ndarray, aggregate: str) -> Samples:
    """From one set's sample rows (scenario cell id, seed label, minimised objective)."""
    cells, ci = np.unique(np.asarray(cid), return_inverse=True)
    seeds, si = np.unique(np.array([_label(x) for x in seed], dtype=object).astype(str), return_inverse=True)
    m = np.full((len(cells), len(seeds)), np.nan)
    m[ci, si] = np.asarray(j, float)
    return Samples(seeds, m, aggregate)


def _label(x: Any) -> str:
    """A seed as one text whatever its type in the table (1, 1.0 and "1" are the same seed)."""
    try:
        f = float(x)
        return str(int(f)) if f.is_integer() else repr(f)
    except (TypeError, ValueError):
        return str(x)


def common_seeds(sets: Sequence[Sequence[Samples]]) -> np.ndarray:
    """The seeds every cell of every table of every given set has a value for (the pairs are made on these)."""
    common: Optional[set] = None
    for tables in sets:
        for sm in tables:
            full = set(sm.seeds[np.all(np.isfinite(sm.j), axis=0)].tolist()) if sm.j.size else set()
            common = full if common is None else common & full
    return np.array(sorted(common or set(), key=_seed_key), dtype=object)


def _seed_key(x: str) -> Any:
    try:
        return (0, float(x))
    except ValueError:
        return (1, x)


def _boot(tables: Sequence[Samples], seeds: np.ndarray, idx: np.ndarray, statistic: str) -> np.ndarray:
    """The set's score (minimised, every table's worst) for each resample of the seeds: per table the statistic over the
    resampled seeds in each scenario, then the table's judge across the scenarios, then the worst table."""
    out = None
    for sm in tables:
        pos = {s: i for i, s in enumerate(sm.seeds.tolist())}
        m = sm.j[:, [pos[s] for s in seeds]]                       # cells x n
        st = stat_axis(m[:, idx], statistic)                       # cells x B
        sc = AGG.get(sm.aggregate, AGG["worst"])(st)               # B
        out = sc if out is None else np.maximum(out, sc)
    return out if out is not None else np.zeros(len(idx))


def _resamples(n: int) -> np.ndarray:
    return np.random.default_rng(0).integers(0, n, size=(BOOT, n))     # deterministic: the same answer every time


def set_ci(tables: Sequence[Samples], statistic: str) -> Dict[str, Any]:
    """A set's 95 % interval of its score (minimised) - bootstrap over its seeds (those with every scenario)."""
    seeds = common_seeds([tables])
    n = len(seeds)
    if n < 2:
        return {"n": n, "ci_low": None, "ci_high": None}
    b = _boot(tables, seeds, _resamples(n), statistic)
    lo, hi = np.percentile(b, [2.5, 97.5])
    return {"n": n, "ci_low": float(lo), "ci_high": float(hi)}


def paired_ci(a: Sequence[Samples], b: Sequence[Samples], statistic: str) -> Dict[str, Any]:
    """Set A against set B on the seeds both ran (common random numbers): a paired bootstrap - the SAME resampled seeds
    for both - of score(A) - score(B), minimised (negative: A better). verdict: better (the 95 % interval below 0),
    cannot_tell (it holds 0 - more samples needed), too_few (fewer common samples than MIN_SAMPLES)."""
    seeds = common_seeds([a, b])
    n = len(seeds)
    if n < MIN_SAMPLES.get(statistic, 10):
        return {"n": n, "ci_low": None, "ci_high": None, "verdict": "too_few"}
    idx = _resamples(n)
    d = _boot(a, seeds, idx, statistic) - _boot(b, seeds, idx, statistic)
    lo, hi = np.percentile(d, [2.5, 97.5])
    return {"n": n, "ci_low": float(lo), "ci_high": float(hi), "verdict": "better" if hi < 0 else "cannot_tell"}


def judge_rows(rows: List[Dict[str, Any]], samples: List[Dict[str, List[Samples]]], st: Settings, sign: float,
               mode: str) -> Dict[str, Any]:
    """rank()'s Monte Carlo part: each leading set's interval (`mc` on its row) and the best against the runner-up,
    in the goal's units (sign: +1 min goal, -1 max goal). samples[i]: row i's tables' samples."""
    out: Dict[str, Any] = {**(describe(st) or {}), "compare": None}
    if mode != "minworst":
        out["note"] = "pareto"                  # several goals: no single score to compare
        return out
    lead = [i for i, r in enumerate(rows) if r["rank"] is not None][:CI_TOP]
    for i in lead:
        tables = [x for t in samples[i].values() for x in t]
        c = set_ci(tables, st.statistic)
        lo, hi = c["ci_low"], c["ci_high"]
        if lo is not None and hi is not None:
            lo, hi = sorted((sign * lo, sign * hi))
        rows[i]["mc"] = {"n": c["n"], "ci_low": lo, "ci_high": hi}
    out["most"] = max([rows[i]["mc"]["n"] for i in lead] + [st.count])     # adaptive: the leaders may have more
    if len(lead) >= 2:
        a = [x for t in samples[lead[0]].values() for x in t]
        b = [x for t in samples[lead[1]].values() for x in t]
        c = paired_ci(a, b, st.statistic)
        lo, hi = c["ci_low"], c["ci_high"]
        if lo is not None and hi is not None:
            lo, hi = sorted((sign * lo, sign * hi))
        out["compare"] = {"best": rows[lead[0]]["values"], "runner_up": rows[lead[1]]["values"], "n": c["n"],
                          "ci_low": lo, "ci_high": hi, "verdict": c["verdict"]}
    return out


def samples_text(mc: Dict[str, Any]) -> str:
    """'5 samples per set', and what the leaders got when adaptive gave them more."""
    most = int(mc.get("most") or mc["count"])
    return f"{mc['count']} samples per set" + (f" (the leaders up to {most})" if most > mc["count"] else "")


def verdict_text(cmp: Optional[Dict[str, Any]], statistic: str) -> str:
    """The comparison in English words (the CLI, the study report; the page words it in its own language)."""
    if not cmp:
        return "only one combination meets the limits - nothing to compare"
    if cmp["verdict"] == "too_few":
        return (f"too few samples to compare the best with the runner-up ({cmp['n']} in common; at least "
                f"{MIN_SAMPLES.get(statistic, 10)} for the {statistic}) - run more samples")
    rng = f"difference {cmp['ci_low']:.4g} .. {cmp['ci_high']:.4g}, {cmp['n']} paired samples"
    if cmp["verdict"] == "better":
        return f"the best is better than the runner-up with 95 % confidence ({rng})"
    return f"the best and the runner-up cannot be told apart - more samples needed ({rng})"


def with_seeds(st: Settings, seeds: List[int]) -> Settings:
    """The same Monte Carlo over other seeds (an adaptive round's new ones)."""
    return replace(st, seeds=list(seeds))


def frame_samples(frame: pd.DataFrame, keys: List[str], seed_col: str, statistic: str, chance: float,
                  every_row: bool = False) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """sweeps_common.answer_table's inner step: the per-sample frame (keys + "__cid", "__ok", "__jraw", seed_col,
    "__row", "__first", "__by") reduced to one row per keys + scenario: "__j" the statistic (NaN when the chance
    constraint fails), "__ok" the chance constraint, "__n" the samples with a result, the first failing sample's reason.
    A sample whose run gave no result ("__none") fails its scenario whatever the chance. every_row (a study's rounds: a
    run repeated in a later round is out already): each row is a sample, a seed written twice too. Returns
    (reduced, the samples kept for the intervals)."""
    gk = keys + ["__cid"]
    f = (frame if every_row else frame.drop_duplicates(subset=gk + [seed_col], keep="first")).reset_index(drop=True)   # a sample run twice: once
    none = f["__none"].to_numpy(dtype=bool) if "__none" in f.columns else np.zeros(len(f), bool)
    gid = f.groupby(gk, sort=False, dropna=False).ngroup().to_numpy()
    n_g = int(gid.max()) + 1 if len(gid) else 0
    red = reduce_groups(gid, f["__jraw"].to_numpy(dtype=float), f["__ok"].to_numpy(dtype=bool), statistic, chance, n_g)
    lost = np.bincount(gid, weights=none.astype(float), minlength=n_g)
    # one row per cell: the first sample's keys; a failing cell reports its first failing sample (one with no result first)
    first = pd.Series(np.arange(len(f))).groupby(gid).first().to_numpy()
    out = f.iloc[first].reset_index(drop=True).copy()
    ok = red["ok"] & (lost == 0)
    out["__ok"] = ok
    out["__j"] = np.where(ok, red["value"], np.nan)
    out["__n"] = (red["n"] - lost).astype(int)
    if "__none" in f.columns:
        out["__none"] = lost > 0
    first_bad = np.full(len(out), -1)
    for bad in (~f["__ok"].to_numpy(dtype=bool), none):
        idx = pd.Series(np.flatnonzero(bad)).groupby(gid[bad]).first()
        first_bad[idx.index.to_numpy(dtype=int)] = idx.to_numpy(dtype=int)
    has_bad = (~ok) & (first_bad >= 0)
    for c in [c for c in ("__first", "__by", "__empty", "__label") if c in out.columns]:
        v = out[c].to_numpy(copy=True)
        v[has_bad] = f[c].to_numpy()[first_bad[has_bad]]
        out[c] = v
    return out, f
