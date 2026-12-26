"""Describing the columns and guessing their roles and scales (see svcore/sweep/__init__.py)."""
import os
import re
from typing import Any, Callable, Dict, List, Optional

import numpy as np
import pandas as pd

from svcore.sweep.layout import is_unit

_VERDICTS = {"yes", "no", "y", "n", "true", "false", "ok", "nok", "not ok", "pass", "fail", "passed", "failed", "good", "bad", "ja", "nein", "oui", "non", "\u05db\u05df", "\u05dc\u05d0", "\u05e2\u05d1\u05e8", "\u05e0\u05db\u05e9\u05dc", "\u05ea\u05e7\u05d9\u05df", "\u05dc\u05d0 \u05ea\u05e7\u05d9\u05df"}
_YES = {"yes", "y", "true", "ok", "pass", "passed", "good", "ja", "oui", "\u05db\u05df", "\u05e2\u05d1\u05e8", "\u05ea\u05e7\u05d9\u05df"}
_MEASURED = re.compile(r"[-+\u2212~<>(]?\s*\d+[.,]\d+")
ROLES = ("param", "hold", "output", "id", "recording", "ignore", "mc_seed")    # mc_seed: the Monte Carlo seed (MC)
SCALES = ("linear", "log", "category", "ordinal")
PARALLEL_CELLS = 5_000_000            # from here the columns are described on several cores

_HOLD_NAME = re.compile(r"scen|case|seed|weather|disturb|noise|wind(?!ow)|env(iron)?|condition|תרחיש|מקרה|רוח|תנאי|הפרע", re.I)
# ... and in words (light, heavy; dry, wet) what one flies with or over, and does not choose: a number of the same name may be swept
_HOLD_TEXT = re.compile(r"(^|[\W_])(pay)?load|mission|terrain|surface|(^|[\W_])road|מטען|עומס|משימה|שטח|כביש", re.I)
# what a person jotted down beside some of the runs
_NOTES_NAME = re.compile(r"remark|(^|[\W_])notes?([\W_]|$)|comment|observ|bemerkung|kommentar|anmerkung|\u05d4\u05e2\u05e8\u05d4|\u05d4\u05e2\u05e8\u05d5\u05ea", re.I)
# ... what a thing is tested at, when the data says that each combination was (never by the name alone: a payload may be swept)
_TESTED_NAME = re.compile(r"(^|[\W_])(pay)?load|temp(erature?)?([\W_]|$)|ambient|humidity|altitude|slope|friction|(^|[\W_])mu([\W_]|$)|עומס|טמפ|מטען|לחות|גובה|שיפוע|חיכוך", re.I)
_PATH_NAME = re.compile(r"path|file|record|log|הקלטה|קובץ", re.I)
_PATH_VALUE = re.compile(r"[\\/]|\.(?:csv|txt|tsv|bin|log|mat|ulg|parquet|pq|h5|hdf5|mcap|db3|tlog)$", re.I)
# MC (owner, 2026-12-21): a column named exactly so is the Monte Carlo seed - its samples are judged together, not as
# scenarios (svcore/montecarlo.py)
_SEED_NAME = re.compile(r"^(seed|mc|mc_index|iteration)$", re.I)
SEED_PRIORITY = ("seed", "mc_index", "mc", "iteration")       # one seed per table: the first of these it has


def seed_column(names: List[str], usable=lambda n: True) -> "str | None":
    """MC: the one column guessed as the Monte Carlo seed - seed before mc_index before mc before iteration (the
    owner's program writes both seed and mc: the other is the sample's number, not used)."""
    by = {n.lower(): n for n in names if _SEED_NAME.match(n) and usable(n)}
    return next((by[k] for k in SEED_PRIORITY if k in by), None)
_ID_NAME = re.compile(r"(^|_)(run|id|index|idx|row)(_|$)|run_?id|^#$", re.I)


# ... and a name that says a run's number, a word in it with any separators (run #, Test-No., case id, מס' ריצה): an identifier when the
# values count the rows, 1 to n, each once - never by its name alone (a "case" of 3 values is a scenario, a gain of 1 to 6 an input)
_COUNT_WORD = {"run", "runs", "no", "nr", "num", "number", "id", "index", "idx", "ix", "row", "line", "case", "test", "trial", "exp", "experiment", "sample", "sim", "simulation",
               "מס", "מספר", "ריצה", "שורה", "ניסוי", "מקרה", "בדיקה", "מזהה"}


_REPEAT = re.compile(r"\s*(?:repeats?|repetitions?|replicates?|rep|reps|\u05d7\u05d6\u05e8\u05d4|\u05d7\u05d6\u05e8\u05d5\u05ea)[\s_.#-]*(?:no|nr|num|number|id|index|\d)?[.\s]*", re.I)


def _numbers_the_rows(c: Dict, rows: int) -> bool:
    # (a row written down twice is no reason to take the number of a run for an input: nine in ten are there once)
    if not (c.get("integer") and rows >= 3 and not c["missing"] and c.get("min") in (0, 1) and c["max"] - c["min"] == c["distinct"] - 1 and c["distinct"] >= 0.9 * rows):
        return False
    words = [w for w in re.split(r"[\W_\d]+|(?<=[a-z])(?=[A-Z])", str(c["name"])) if w]
    return "#" in c["name"] and all(w.lower() in _COUNT_WORD for w in words) or bool(words) and all(w.lower() in _COUNT_WORD for w in words)


def _is_number(s: pd.Series) -> bool:
    return pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s)


# a date, with or without a clock: 02/09/2026, 2026-09-02 14:05, 2.9.2026 - the year in full, or 2-3-4 would be one
_DATE = re.compile(r"\s*(?:\d{1,2}([./-])\d{1,2}\1(?:19|20)\d\d|(?:19|20)\d\d([./-])\d{1,2}\2\d{1,2})(?:[ T,]+\d{1,2}:\d{2}.*)?\s*")


def _are_dates(s: pd.Series) -> bool:
    """When each run was made: no input, no recording."""
    vals = s.dropna().head(200)
    return len(vals) > 0 and (pd.api.types.is_datetime64_any_dtype(s) or float(vals.astype(str).astype(object).str.fullmatch(_DATE).mean()) >= 0.9)


def _looks_like_paths(s: pd.Series) -> bool:
    """A text column whose values are file names or paths: where each run's recording is."""
    vals = s.dropna().astype(str).head(200)
    if _are_dates(vals):
        return False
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
        info["dates"] = _are_dates(s)
        words = [str(x).strip().lower() for x in uniq[:200]]
        info["verdict"] = nunique <= 4 and all(w in _VERDICTS for w in words)
        info["mixed"] = rows >= 6 and nunique > .5 * rows and sum(bool(_MEASURED.match(w)) for w in words) >= .6 * len(words)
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


# a name that reads as a result of a run (SX: the student's review - "k,c,overshoot,settling_time,run_id")
_OUT_NAME = re.compile(r"(overshoot|settl|rise|error|err_|rmse|mse|cost|energy|margin|peak|loss|score|fuel|power|"
                       r"temp|sat|time_to|duration|max_|min_|mean_|_max|_min|_mean|_rms|result|output|out_)", re.I)
# SF-1: names that say so by themselves (no one sweeps an overshoot), and names that say so only beside the data -
# a time, a temperature or a power may as well be an input
_OUT_SURE = re.compile(r"overshoot|settl|rise_?time|err(or)?(_|$)|error|rms|mse(_|$)|cost|energy|margin|score|fuel|"
                       r"miss(?!ion|ile|ing)|crash|fail|result|output|(^|_)loss", re.I)
_OUT_MAYBE = re.compile(_OUT_NAME.pattern + r"|time|drag|abort|noise|delay|latency|consum|violat|deviat|drift|vibr|jerk|collision|"
                        r"diverg|unstable|residual|std|success|accura|efficien|endurance|reward|yield|throughput|(^|_)range|lift|"
                        r"quality|(^|_)ok($|_)|pass", re.I)
# a name that is an input whatever its values are: a controller's gains
_IN_NAME = re.compile(r"(^|_)(k[pidcfs]|kff|gains?)(_|\d|$)|(^|_)[pid]_?gain|(^|_)(cutoff|setpoint)(_|$)", re.I)
_SERIES_NAME = re.compile(r"^(time|t|timestamp|time_?u?m?s)\b", re.I)
SOURCE = "_source"            # the column a merge adds: which table each row came from


def _sure_result(c: Dict) -> bool:
    return bool(_OUT_SURE.search(c["name"]))


def _counting(c: Dict, rows: int) -> bool:
    """1, 2, 3 ... one per row: a run's number."""
    return bool(c.get("integer")) and c["distinct"] == rows - c["missing"] and rows >= 3 and c.get("max", 0) - c.get("min", 0) == c["distinct"] - 1


def _launched(names: set) -> bool:
    """A table the app collected from its runs (svcore/launcher.py): it has the app's own columns."""
    return "run_id" in names and bool(names & {"round", "state", "matched"})


def guess(cols: List[Dict], rows: int, seeds: bool = True, source: str = SOURCE,
          moves_with: Optional[Callable[[str, str], float]] = None,
          crossed: Optional[Callable[[List[str], str], bool]] = None,
          tested: Optional[Callable[[List[str], str], bool]] = None) -> List[Dict]:
    """SF-1: the ONE guess of the columns' roles - the page, the command line and a study made from a table - from the
    names and the data together, each with its reason: {role, why: {code, args}} (the page says it by the code).

    The data first: inputs sit on a few values that repeat, and the outputs begin at the first measurement-like column.
    The names where the data cannot tell - sampled (random) inputs are as many-valued as results, and in a small table
    results repeat too: the outputs begin at the first name that reads as a result, with inputs before it. A name alone
    never makes a column a parameter against its data: `moves_with` (the rank correlation of two columns) finds a
    many-valued column that follows a parameter - a result with an unknown name.
    `crossed`: every value of a column was run with every combination of those before it, equally often - only an input
    is (a `delay` of 7 values over a full grid was taken for a result by its name).
    `tested`: every value of a column was run with (nearly) every combination of the other inputs: a load or a temperature by its name is
    then what each was tested at, not what one chooses.
    seeds=False: the guess before Monte Carlo (a seed column is a scenario) - a study saved before it keeps its ranking."""
    names = {c["name"] for c in cols}
    app = _launched(names)
    seed = seed_column([c["name"] for c in cols], lambda n: not any(c["constant"] or c["empty"] for c in cols if c["name"] == n)) \
        if seeds else None
    out: List[Dict] = [{} for _ in cols]

    def put(i: int, role: str, code: str, **args: Any) -> None:
        out[i] = {"role": role, "why": {"code": code, "args": args}}

    # ---- what a column is whatever stands beside it
    plain: List[int] = []                      # the rest: an input or a result
    for i, c in enumerate(cols):
        n = c["name"]
        if c["constant"] or c["empty"]:
            put(i, "ignore", *(("filled",) if c["distinct"] and c["missing"] else ("empty" if c["empty"] else "constant",)), **({"n": rows - c["missing"], "of": rows} if c["distinct"] and c["missing"] else {}))      # (blank is no value: filled in 1 of 20 is not "the same in every run")
        elif c["kind"] == "text" and c["missing"] and (_NOTES_NAME.search(n) or c["missing"] * 2 >= rows and c["distinct"] == rows - c["missing"]):
            put(i, "ignore", "filled", n=rows - c["missing"], of=rows)      # (words beside a few of the runs, each its own: a remark, no condition the answer must hold in)
        elif n == source or (n == "_file" and rows > 50 * c["distinct"]):   # (a folder of whole tables; a file per run: a recording's name)
            # which file each row came from: tables to compare, never a scenario -
            put(i, "param", "source")          # no set runs in every file, and none would hold
        elif seeds and _SEED_NAME.match(n):
            put(i, "mc_seed" if n == seed else "ignore", "seed" if n == seed else "seed2")   # a second seed-like column: the sample's number
        elif n == "round" and c["kind"] == "number":     # EV0f: the launcher's round - never a parameter or output
            put(i, "id", "round")
        elif app and (n in ("state", "matched") or (n.endswith("_returned") and n[:-len("_returned")] in names)):
            put(i, "ignore", "app")
        elif c.get("dates"):
            put(i, "ignore", "date")
        elif c.get("paths") and (c["distinct"] > rows // 2 or _PATH_NAME.search(n)):
            put(i, "recording", "paths")
        elif c.get("integer") and c.get("min") in (0, 1) and _REPEAT.fullmatch(str(n)):
            put(i, "id", "repeat")             # (the same thing measured again: nobody chooses "the second time")
        elif _numbers_the_rows(c, rows):
            put(i, "id", "counts")
        elif c["distinct"] == rows and rows > 50 and (_ID_NAME.search(n) or c["kind"] == "text" or c.get("integer") and c["max"] - c["min"] <= 2 * rows):
            # (whole numbers far apart, all different, are a measurement: cycles to failure)
            put(i, "id", "id")
        elif c["distinct"] == rows and rows >= 3 and (_ID_NAME.search(n) or n.lower() == "per"):
            put(i, "id", "id")
        else:
            plain.append(i)
    grid = {i: _grid_like(cols[i], rows) for i in plain}
    number = {i: cols[i]["kind"] == "number" for i in plain}

    def measured(i: int) -> bool:
        """many distinct numbers - or, in a small table, fractional values that never repeat"""
        c = cols[i]
        unique_frac = not c.get("integer", True) and c["distinct"] >= rows - c["missing"] and rows >= 4
        return number[i] and (not grid[i] or unique_frac) and not _ID_NAME.search(c["name"])

    # ---- by the data: the outputs are the block from the first measurement-like column
    by_data = next((i for i in plain if measured(i)), len(cols))
    # ---- by the names: ... from the first name that reads as a result, when inputs come before it
    by_name = len(cols)
    series = bool(plain) and plain[0] == by_data and bool(_SERIES_NAME.match(cols[plain[0]]["name"]))   # a recording, not a table of runs
    if not series:
        for k, i in enumerate(plain):
            c, later = cols[i], [cols[j] for j in plain[k + 1:]]
            if not k or not number[i]:
                continue
            if _sure_result(c):
                hit = not any(not _sure_result(x) and (_IN_NAME.search(x["name"]) or (_HOLD_NAME.search(x["name"]) and _grid_like(x, rows))) for x in later)
            elif _OUT_MAYBE.search(c["name"]):
                hit = measured(i) or not (crossed is not None and crossed([cols[j]["name"] for j in plain[:k]], c["name"])) and all(_sure_result(x) or _OUT_MAYBE.search(x["name"]) or _counting(x, rows) for x in later)
            else:
                hit = False
            if hit:
                by_name = i
                break
    first_name = cols[by_name]["name"] if by_name < len(cols) else ""
    known = any(i < min(by_data, by_name) and not _HOLD_NAME.search(cols[i]["name"]) for i in plain)     # the data found parameters
    results = False                            # a result was met: what follows is one, unless its name says an input
    chosen: List[str] = []
    for i in plain:
        c = cols[i]
        n = c["name"]
        hold = bool(_HOLD_NAME.search(n))
        # a scenario still ahead, before the results: what stands before it is an input
        ahead = any(i < j < by_name and grid[j] and _HOLD_NAME.search(cols[j]["name"]) and not _OUT_MAYBE.search(cols[j]["name"]) for j in plain)
        if not number[i]:                      # text (labels, notes) cannot be limited or optimized: a scenario
            if c.get("mixed") or c.get("verdict") and results:
                put(i, "ignore", "mixed" if c.get("mixed") else "verdict")          # (a result that could not be read is no input; passed / failed is what came out)
            elif hold or _HOLD_TEXT.search(n) or i >= min(by_data, by_name):
                put(i, "hold", "nameHold" if hold or _HOLD_TEXT.search(n) else "text")
            else:
                put(i, "param", "repeats", n=c["distinct"])
        elif i >= by_name:
            if _counting(c, rows) and not _sure_result(c) and i > by_name:
                put(i, "id", "counts")
            else:
                put(i, "output", *(("nameOut",) if _sure_result(c) or _OUT_MAYBE.search(n) else ("after",)), **({} if _sure_result(c) or _OUT_MAYBE.search(n) else {"name": first_name}))
            results = True
        elif i < by_data:
            put(i, "hold" if hold else "param", *(("nameHold",) if hold else ("repeats",)), **({} if hold else {"n": c["distinct"]}))
        elif series:
            put(i, "output", "measured", n=c["distinct"])
        elif hold and grid[i] and (by_name < len(cols) or not known) and not _OUT_MAYBE.search(n):
            put(i, "hold", "nameHold")
        elif _IN_NAME.search(n):
            put(i, "param", "nameIn")
        elif not results and not _OUT_MAYBE.search(n) and (ahead or (not known and by_name < len(cols))) and not (
                moves_with is not None and measured(i) and any(moves_with(x, n) > FOLLOWS for x in chosen)):
            put(i, "param", "before", name=first_name or next(cols[j]["name"] for j in plain if j > i and _HOLD_NAME.search(cols[j]["name"])))
        else:
            put(i, "output", "measured" if measured(i) else "after", **({"n": c["distinct"]} if measured(i) else {"name": cols[by_data]["name"]}))
            results = True
        if out[i]["role"] == "param" and number[i]:
            chosen.append(n)
    # (a table that names its conditions - wind, scenario_... - has said which they are: a payload beside them is what one chooses)
    if tested is not None and not any(x["why"]["code"] == "nameHold" for x in out if x):
        inputs = [cols[i]["name"] for i in plain if out[i]["role"] in ("param", "hold")]
        for i in plain:
            n = cols[i]["name"]
            if out[i]["role"] == "param" and number[i] and _TESTED_NAME.search(n) and any(out[j]["role"] == "param" and not _TESTED_NAME.search(cols[j]["name"]) for j in plain) \
                    and tested([x for x in inputs if x != n], n):
                put(i, "hold", "tested")
    return out


FOLLOWS = 0.6           # a rank correlation above this with a parameter: the column follows it (sampled inputs do not)


def guess_roles(cols: List[Dict], rows: int, seeds: bool = True) -> List[str]:
    """The roles alone (see `guess`)."""
    return [g["role"] for g in guess(cols, rows, seeds)]


def guess_from_names(names: List[str]) -> Dict[str, str]:
    """EV0c: the roles of a table that does not exist yet, from its header line alone (*Paste a header line*): an id
    or a file -> ignore; a scenario-like name (wind, seed, case ...) -> hold; the inputs come first, so the columns
    up to the last scenario-like name are parameters and the ones after it outputs - and a name that is surely a result
    (an overshoot, a miss) is an output wherever it stands. With no scenario-like name
    the columns before the first result-like name (overshoot, settling_time, energy, ...) are the inputs; with neither,
    nothing tells inputs from outputs: all are outputs, and the user marks the parameters. A table that exists is
    guessed with its data (`guess`)."""
    last_in = max((i for i, n in enumerate(names) if _HOLD_NAME.search(n) or _SEED_NAME.match(n)), default=-1)   # a seed is an input
    if last_in < 0:          # no scenario: the columns before the first result-like name are the inputs (the review's
        last_in = next((i for i, n in enumerate(names) if _OUT_NAME.search(n) or _OUT_SURE.search(n)), -1)   # k,c,overshoot,... - k, c in)
    out: Dict[str, str] = {}
    seed = seed_column(names)
    for i, n in enumerate(names):
        if _SEED_NAME.match(n):
            out[n] = "mc_seed" if n == seed else "ignore"
        elif _ID_NAME.search(n) or _PATH_NAME.search(n):
            out[n] = "ignore"
        elif _HOLD_NAME.search(n):
            out[n] = "hold"
        else:
            out[n] = "param" if i < last_in and not _OUT_SURE.search(n) else "output"
    return out


def _rank_corr(df: pd.DataFrame) -> Callable[[str, str], float]:
    """|the rank correlation| of two columns, on at most 5,000 rows spread over the table (a guess, not a number shown)."""
    d = df.iloc[:: max(1, len(df) // 5000)]
    ranks: Dict[str, pd.Series] = {}

    def rank(n: str) -> pd.Series:
        if n not in ranks:
            ranks[n] = d[n].rank()
        return ranks[n]

    def f(a: str, b: str) -> float:
        r = rank(a).corr(rank(b)) if len(d) >= 12 else 0.0       # too few rows: chance alone gives as much
        return abs(float(r)) if r == r else 0.0
    return f


def _crossed(df: pd.DataFrame) -> Callable[[List[str], str], bool]:
    def f(before: List[str], name: str) -> bool:
        n = df.groupby([*before, name], observed=True, dropna=False).size()
        return len(n) >= 6 and bool((n == n.iloc[0]).all()) and df[name].nunique(dropna=False) >= 2 \
            and len(n) == df[name].nunique(dropna=False) * len(df[before].drop_duplicates())
    return f


TESTED = 0.9             # this much of the combinations x values is there (a run or two may be missing)


def _tested(df: pd.DataFrame) -> Callable[[List[str], str], bool]:
    def f(others: List[str], name: str) -> bool:
        d = df[[*others, name]].drop_duplicates()
        k, sets = df[name].nunique(), len(d[others].drop_duplicates()) if others else 0
        return k >= 2 and sets >= 2 and len(d) >= TESTED * k * sets
    return f


def _beside_a_grid(df: pd.DataFrame, cols: List[Dict], said: List[Dict]) -> List[int]:
    """The columns taken for inputs though hardly two runs have the same value, while the other inputs are a full grid without them: whole-number results
    (cycles, grams) of a small table - as inputs every run would be a combination of its own."""
    rows = len(df)
    if not 6 <= rows <= 200_000:
        return []
    ins = [i for i, g in enumerate(said) if g["role"] in ("param", "hold")]
    alone = [i for i in ins if said[i]["role"] == "param" and cols[i]["kind"] == "number" and cols[i]["distinct"] > (2 if cols[i]["missing"] else 5) and cols[i]["distinct"] >= .8 * (rows - cols[i]["missing"])]
    rest = [i for i in ins if i not in alone and not cols[i].get("verdict")]
    if not alone or not rest or any(_IN_NAME.search(cols[i]["name"]) for i in alone):
        return []
    full = 1
    for i in rest:
        full *= cols[i]["distinct"]
    return alone if full >= 4 and len(df.iloc[:, rest].drop_duplicates()) == full else []


def describe(df: pd.DataFrame, seeds: bool = True, source: str = "") -> List[Dict]:
    """Every column described, with its guessed role, the reason (`why`) and scale. `source`: the name a merge gave its
    column of tables, when it is not `_source`."""
    rows = len(df)
    if rows * df.shape[1] >= PARALLEL_CELLS and (os.cpu_count() or 1) > 1:
        # a big table (owner, 2026-12-06: an 800 MB file took long): the columns' hash passes on several cores -
        # pandas' unique releases the GIL (3.4x on 4 cores for 3M rows x 15); the same answer, column by column
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as ex:
            cols = list(ex.map(lambda c: describe_column(df[c], rows), df.columns))
    else:
        cols = [describe_column(df[c], rows) for c in df.columns]
    said = guess(cols, rows, seeds, source or df.attrs.get("source") or SOURCE, _rank_corr(df), _crossed(df), _tested(df))
    for i in _beside_a_grid(df, cols, said):
        said[i] = {"role": "output", "why": {"code": "measured", "args": {"n": cols[i]["distinct"]}}}
        for j in range(i + 1, len(cols)):                 # (passed / failed after it is what came out)
            if cols[j].get("verdict") and said[j]["role"] in ("param", "hold"):
                said[j] = {"role": "ignore", "why": {"code": "verdict", "args": {}}}
    for c, g in zip(cols, said):
        c["role"], c["why"] = g["role"], g["why"]
        c["scale"] = guess_scale(c)
        unit = str((df.attrs.get("units") or {}).get(c["name"]) or "").strip("[](){} ")       # from the file: under the name, or a sign on each number
        if unit and is_unit(unit) and unit.lower() not in str(c["name"]).lower():
            c["unit"] = unit
    return cols


