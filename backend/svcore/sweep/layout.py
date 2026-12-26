"""Where the table is in a file a person or a supplier made: the line of the names (a title and blank lines may stand above it), the line of the
units under it, the total or the mean at the bottom, and cells left blank because they are the same as above. Each only on evidence, and each is
said with its row (df.attrs["layout"], svcore/sweep/noticed.py); the line of the names may also be chosen by hand (`header`)."""
import re
from collections import Counter
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from svcore.number_text import bare, has_a_number

LOOK = 60                    # lines looked at for the names
NARROW = .6                  # a line above the names has fewer filled cells than this share of theirs, or fewer cells

# a cell that says nothing was measured: in a column of numbers it is told, and is no reason to take the column for words
NO_VALUE = {"n/a", "na", "null", "none", "-", "--", "\u2013", "\u2014", "?", "#n/a", "nil", "missing", "no data"}
_NUMBER = re.compile(r"[-+\u2212]?(?:\d[\d.,\u00a0\u202f' ]*|\.\d+)(?:[eE][-+]?\d+)?\s*(?:%|\u2030|\u00b0[CF]?)?")
_UNITS = set("""mm cm dm m km µm μm um nm in ft yd mil kg g mg µg t lb lbs oz n kn mn nm knm pa hpa kpa mpa gpa bar mbar psi v mv kv a ma µa ua ah mah w mw kw wh kwh
 s sec ms µs us min h hr hrs day days hz khz mhz ghz rpm °c c k °f f ° deg rad mrad % ‰ rh rel l ml µl gal db ohm kohm mohm ω kω mω j kj mj cal t gauss
 m/s km/h cycles cycle pcs pc ppm ppb lux cd n/a usd eur ils nis $ € ₪ מ"מ ס"מ מטר מ' ק"ג גרם שניות שנ' דקות מעלות אחוז אחוזים וולט אמפר ואט""".split())
_PLACE = {"no", "no.", "nr", "nr.", "#", "unit", "units", "unit:", "units:", "-", "\u2013", "text", "name", "id", "יחידות", "יח'", "מס'"}
_TOTAL = re.compile(r"\s*(?:(?:grand|sub)[ -]?)?(?:totals?|sum|mean|averages?|avg|median|mittelwert|durchschnitt|summe|gesamt|moyenne|somme|media|promedio|\u0438\u0442\u043e\u0433\u043e|\u0441\u0440\u0435\u0434\u043d\u0435\u0435|min(?:imum)?|max(?:imum)?|st\.? ?d(?:ev)?\.?|std\.? ?dev(?:iation)?|std|count|summary|"
                    r"\u05e1\u05d4[\"\u05f4\u2033]\u05db|\u05e1\u05da \u05d4\u05db\u05dc|\u05e1\u05da \u05d4\u05db\u05d5\u05dc|\u05de\u05de\u05d5\u05e6\u05e2|\u05e1\u05d9\u05db\u05d5\u05dd|\u05d7\u05e6\u05d9\u05d5\u05df|\u05de\u05d9\u05e0\u05d9\u05de\u05d5\u05dd|\u05de\u05e7\u05e1\u05d9\u05de\u05d5\u05dd)"
                    r"(?![\w\"]).{0,40}", re.I)


def is_number(c: str) -> bool:
    return bool(_NUMBER.fullmatch(c.strip()))


def is_unit(c: str) -> bool:
    """mm, [mm], (N/mm), % RH, m/s², l/min."""
    t = c.strip().strip("[](){}").strip().lower()
    if not t or len(t) > 16:
        return False
    parts = [re.sub(r"[\d²³^⁻¹-]+$", "", x) for x in re.split(r"[/·*\s]+", t) if x]
    return t in _UNITS or bool(parts) and all(x in _UNITS or not x for x in parts) and any(parts)


def is_value(c: str) -> bool:
    """A number, or one with its tolerance, its unit or its parentheses."""
    return is_number(c) or has_a_number(c.strip(), is_unit)


def names_at(rows: Sequence[Sequence[str]], forced: Optional[int] = None) -> Tuple[int, Optional[int]]:
    """(which line has the names, which has the units: None) of a table's first lines, each as its cells. The first line that is not empty has the
    names, as ever - unless it and all down to a later line are narrower than that line, and that one is all words with numbers beginning under it."""
    lines = [[str(c).strip() for c in r] for r in rows]
    filled = [sum(bool(c) for c in r) for r in lines]
    first = next((i for i, n in enumerate(filled) if n), 0)
    at = first if forced is None else forced

    def words(i: int) -> bool:
        return filled[i] >= 2 and not any(is_value(c) for c in lines[i] if c)

    def below(i: int, j: int, skip: int = 0) -> Optional[str]:
        """the first filled cell under line i in column j"""
        return next((r[j] for r in lines[i + 1 + skip:] if j < len(r) and r[j]), None)

    def numbers_under(i: int, skip: int = 0) -> List[int]:
        return [j for j, c in enumerate(lines[i]) if c and (x := below(i, j, skip)) is not None and is_value(x)]

    def begins(i: int) -> bool:
        """The runs begin under line i: at once, under one more line (the units), or under two (a second line of names and the units)."""
        if numbers_under(i) or numbers_under(i, 1):
            return True
        after = [k for k in range(i + 1, len(lines)) if filled[k] > 1][:3]              # (a heading above the first block is no line of names)
        return len(after) == 3 and all(words(k) for k in after[:2]) and filled[i] >= NARROW * filled[after[0]] and _more_names(lines, i, after[0]) and any(is_value(c) for c in lines[after[2]] if c)
    if forced is None:
        for i in range(first, len(lines)):
            if not words(i):
                continue
            if i == first:
                if begins(i):
                    break
                continue
            above = [k for k in range(first, i) if filled[k]]
            width = len([c for c in lines[i] if c])
            if all(filled[k] < NARROW * width or _long(lines[k]) < _long(lines[i]) for k in above) and begins(i):
                at = i
                break
    if at >= len(lines):
        return at, None
    under = next((i for i in range(at + 1, len(lines)) if filled[i]), None)
    if under is None or any(is_value(c) for c in lines[under] if c):
        return at, None
    if forced is None and _more_names(lines, at, under):
        return names_at(rows, under)
    num = [j for j in range(len(lines[at])) if any(j < len(r) and r[j] and is_value(r[j]) for r in lines[under + 1:])]       # (its first result may be "n/a")
    cells = [lines[under][j] if j < len(lines[under]) else "" for j in num]
    others = [c for j, c in enumerate(lines[under]) if c and j not in num]
    if any(is_unit(c) for c in cells) and all(not c or is_unit(c) or c.lower() in _PLACE for c in cells) and sum(is_unit(c) or c.lower() in _PLACE for c in others) * 2 >= len(others):
        return at, under
    return at, None


def _more_names(lines: Sequence[Sequence[str]], at: int, under: int) -> bool:
    """The names take two lines (Pressure over bar_in, bar_out): under every one of them that has numbers stands a word that is no unit, before the numbers begin."""
    cols = [j for j in range(len(lines[at])) if any(j < len(r) and is_value(r[j]) for r in lines[under + 1:] if r) and
            sum(1 for r in lines[under + 1:] if j < len(r) and r[j]) <= 2 * sum(1 for r in lines[under + 1:] if j < len(r) and is_value(r[j]))]
    cells = [lines[under][j] if j < len(lines[under]) else "" for j in cols]
    words = [c for c in cells if c]
    return len(cols) >= 2 and len(words) >= max(2, .5 * len(cols)) and not any(_NO_RESULT.fullmatch(c) for c in words) and not all(is_unit(c) or c.lower() in _PLACE for c in words) \
        and len(set(words)) > 1 or len(cols) >= 2 and len(words) == len(cols) and not any(_NO_RESULT.fullmatch(c) or is_unit(c) for c in words)


def names_of(rows: Sequence[Sequence[str]], at: int, over: bool = True) -> List[str]:
    """The names of the columns, each once: a second line of names above them is joined to those that need it - all, where it is a full line of names,
    else those that are there twice or blank ("Pressure / inlet"); then two columns of one name are told apart by their place ("force (column 4)")."""
    names = [str(c).strip() for c in rows[at]] if at < len(rows) else []
    above = next((i for i in range(at - 1, -1, -1) if any(str(c).strip() for c in rows[i])), None) if over else None
    if above is not None:
        top = [str(c).strip() for c in rows[above]]
        top += [""] * (len(names) - len(top))
        if sum(map(bool, top)) >= 2 and not any(is_number(c) for c in top if c):
            twice = Counter(n for n in names if n)
            whole = sum(map(bool, top[:len(names)])) >= sum(map(bool, names)) and all(top[j] for j, n in enumerate(names) if n)
            over_ = [next((top[i] for i in range(j, -1, -1) if top[i]), "") for j in range(len(names))]
            pairs = Counter(zip(over_, names))
            for j, (now, n) in enumerate(zip(over_, list(names))):
                if now and now != n and (whole or not n or twice[n] > 1 and pairs[now, n] == 1):
                    names[j] = f"{now} / {n}" if n else top[j]
    twice = Counter(names)
    return [f"{n} (column {j + 1})" if n and twice[n] > 1 else n for j, n in enumerate(names)]


def no_names(rows: Sequence[Sequence[str]], at: int) -> bool:
    """The line that should have the names is a run already: every cell of it a number, and numbers under each."""
    cells = [(j, str(c).strip()) for j, c in enumerate(rows[at])] if at < len(rows) else []
    full = [(j, c) for j, c in cells if c]
    under = next((r for r in rows[at + 1:] if any(str(c).strip() for c in r)), [])
    return len(full) >= 2 and all(is_number(c) for _, c in full) and all(j < len(under) and is_number(str(under[j])) for j, _ in full) and not _a_scale([c for _, c in full])


def _a_scale(cells: Sequence[str]) -> bool:
    """2019, 2020, 2021: whole numbers one step apart are names; 1, 10, 11.5 are a run."""
    if not all(re.fullmatch(r"-?\d+", c) for c in cells):
        return False
    steps = {int(b) - int(a) for a, b in zip(cells, cells[1:])}
    return len(steps) == 1 and 0 not in steps


def _long(r: Sequence[str]) -> int:
    return max((i + 1 for i, c in enumerate(r) if c), default=0)


_NO_RESULT = re.compile(r"\s*(?:[<>\u2264\u2265].*|n/?a|none|null|nan|-+|fail(?:ed)?|err(?:or)?|time[- ]?out|crash(?:ed)?|inf|x+|\?+)\s*", re.I)


def named_again(df: pd.DataFrame, own: Sequence[str] = ()) -> Tuple[np.ndarray, Optional[int]]:
    """(the rows that are the line of the names once more - files put one after another -, the row where another table begins below this one: None): words
    in every column that has numbers, no two alike, none a word for a result that is missing. own: the line of the names as it is in the file."""
    none = np.zeros(0, np.int64)
    names = [*own, *[""] * df.shape[1]][:df.shape[1]] if own else [str(c).strip() for c in df.columns]
    cols, words = [], []
    for i in text_columns(df):
        col = df.iloc[:, i]
        kinds = pd.Series(col.cat.categories if isinstance(col.dtype, pd.CategoricalDtype) else pd.unique(col.dropna()), dtype=object).astype(str)
        is_word = [x for x, alone in zip(kinds, bare(kinds)) if x.strip() and not is_number(alone) and not _NO_RESULT.fullmatch(x)] if len(kinds) <= 200_000 else []
        w = col.isin(set(is_word)).to_numpy()
        if len(is_word) and w.any() and w.sum() <= .5 * col.notna().sum():
            cols.append(i)
            words.append(w)
    if len(cols) < 2:
        return none, None
    hit = np.flatnonzero(np.logical_and.reduce(words))
    # (every column of numbers is among them: one that kept its numbers there says the row is a run)
    rows = [int(r) for r in hit if r > 0 and not any(pd.api.types.is_numeric_dtype(df.dtypes.iloc[j]) and pd.notna(df.iat[r, j]) for j in range(df.shape[1]))
            and (all(str(df.iat[r, j]).strip() == names[j] for j in cols) or len({str(df.iat[r, j]).strip() for j in cols}) == len(cols))]
    same = [r for r in rows if all(str(df.iat[r, j]).strip() == names[j] for j in cols)]
    other = next((r for r in rows if r not in same and r + 1 < len(df)), None)
    return np.asarray([r for r in same if other is None or r < other], np.int64), other


def text_columns(df: pd.DataFrame) -> List[int]:
    return [i for i in range(df.shape[1]) if isinstance(df.dtypes.iloc[i], pd.CategoricalDtype) or df.dtypes.iloc[i] == object or pd.api.types.is_string_dtype(df.dtypes.iloc[i])]


_LIMIT = re.compile(r"\s*(?:(?:upper|lower|spec(?:ification)?|design|customer|req(?:uired)?)[ .-]*)?(?:limits?|spec(?:s|ification)?|targets?|tolerances?|requirements?|required|nominal|lsl|usl|threshold|acceptance|max(?:imum|\.)? allowed|min(?:imum|\.)? allowed|"
                    r"grenzwerte?|soll(?:wert)?|vorgabe|toleranz|\u05d2\u05d1\u05d5\u05dc|\u05d2\u05d1\u05d5\u05dc\u05d5\u05ea|\u05d3\u05e8\u05d9\u05e9\u05d4|\u05de\u05e4\u05e8\u05d8|\u05d9\u05e2\u05d3|\u05e1\u05e3|\u05e1\u05d8\u05d9\u05d9\u05d4 \u05de\u05d5\u05ea\u05e8\u05ea)(?![\w\"]).{0,40}", re.I)
MOST_WHOLE = 200_000
FULL = .6                    # a column this much filled is one every run has (every third row may be a mean of its block)
STATS = (("sum", np.sum), ("mean", np.mean), ("min", np.min), ("max", np.max), ("median", np.median), ("std", lambda v: np.std(v, ddof=1)), ("std", np.std))


def _same(v: float, x: float) -> bool:
    """v, as it was written, is x rounded."""
    t = f"{v:.12g}"
    digits = len(t.partition("e")[0].partition(".")[2]) - int(t.partition("e")[2] or 0)
    return abs(v - x) <= .6 * 10. ** -digits + 1e-9 * abs(x)


def _summed(num: np.ndarray, r: int, cols: Sequence[int], blocks: Sequence[np.ndarray], need: float = .5) -> str:
    """"sum" when the numbers of row r are the sums of the rows above it (of all, or of those since the row before that is no run), "mean" ...; "" of none."""
    for rows in blocks:
        if len(rows) < 2:
            continue
        for name, f in STATS:
            ok = said = 0
            for j in cols:
                v = num[rows, j]
                v = v[np.isfinite(v)]
                if len(v) < 2:
                    continue
                said += 1
                ok += _same(num[r, j], float(f(v)))
            if ok and ok >= need * said:
                return name
    return ""


def left_out(df: pd.DataFrame, numbers: Callable[[pd.Series], pd.Series]) -> Dict[int, str]:
    """The rows that are no runs, and what each is instead: "total" (its word says so), "sum", "mean", "min" ... of the rows above (its numbers do), "limit"
    (Limit, Spec, Target under the names), "heading" (Config 1, alone above its block), "note" (a line of text under the table), "noinputs" (results that
    are of nothing: every column of inputs is blank). A run is a row with its inputs, whatever is missing among its results.
    numbers: a column's cells as numbers."""
    n, wide = df.shape
    if n < 3 or wide < 2 or df.size >= 50_000_000:
        return {}
    blank = df.isna().to_numpy().copy()
    texts = text_columns(df)
    said: Dict[int, str] = {}
    for i in texts:
        col = df.iloc[:, i]
        cells = col.cat.categories if isinstance(col.dtype, pd.CategoricalDtype) else pd.unique(col.dropna())
        spaces = [c for c in cells if isinstance(c, str) and not c.strip()]
        if spaces:
            blank[:, i] |= col.isin(spaces).to_numpy()
        for kind, words in (("limit", _LIMIT), ("total", _TOTAL)):
            hit = [c for c in (cells if len(cells) <= 200_000 else pd.unique(col.iloc[-5:].dropna())) if isinstance(c, str) and c[:1].strip() and words.fullmatch(c)]
            if hit:
                for r in np.flatnonzero(col.isin(hit).to_numpy())[:int(.34 * n) + 1]:
                    if blank[r, :i].all():
                        said.setdefault(int(r), kind)
    alone = np.flatnonzero((~blank).sum(axis=1) == 1)[:int(.5 * n)]      # one cell in the whole row, a word: no run, whatever it is
    sure = {*said, *(int(r) for r in alone if isinstance(x := df.iat[r, int(np.argmin(blank[r]))], str) and not is_number(x))} if wide > 2 else set(said)
    others = np.setdiff1d(np.arange(n), sorted(sure))
    if len(others) < 2:
        return {}
    thin = (~blank).sum(axis=1) <= .5 * (~blank).sum(axis=1).max()            # (the means of short blocks are many: what every run has is seen without them)
    usual = np.asarray([r for r in others if not thin[r]], np.int64) if thin[others].sum() < .5 * len(others) else others
    full = (~blank[usual]).mean(axis=0) >= FULL
    gaps = np.flatnonzero((blank & full).any(axis=1) & ~blank.all(axis=1))
    ends = [r for r in range(max(4, n - 3), n) if not blank[r].all()]
    if len(np.setdiff1d(gaps, sorted(sure))) > .34 * len(others):
        few = (~blank).sum(axis=1) <= .7 * np.median((~blank[others]).sum(axis=1))          # (results are missing all over: the rows that have the least)
        gaps = np.asarray([r for r in gaps if r in sure or r >= n - 3 or few[r] or full[0] and blank[r, 0]], np.int64)
    look = sorted({*map(int, gaps), *said, *ends})
    if not look or n > MOST_WHOLE and not said and not len(gaps):       # (a program wrote it)
        return {}
    num = np.full((n, wide), np.nan)
    for i in range(wide):
        s = df.iloc[:, i]
        if i in texts:
            num[:, i] = numbers(s.astype(object)).to_numpy(dtype=float, na_value=np.nan)
        elif pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
            num[:, i] = s.to_numpy(dtype=float, na_value=np.nan)
    rest = np.ones(n, bool)
    rest[[r for r in look if r not in ends or r in said or (blank[r] & full).any()]] = False
    if rest.sum() < 2:
        return {}
    filled = (~blank[rest]).sum(axis=0)
    said_none = np.zeros(wide)                            # (n/a, FAIL: a result that is not there)
    for i in texts:
        none = [c for c in pd.unique(df.iloc[:, i].dropna().astype(object)) if isinstance(c, str) and _NO_RESULT.fullmatch(c)] if n <= 200_000 else []
        said_none[i] = df.iloc[:, i].isin(none).to_numpy()[rest].sum() if none else 0
    is_num = np.isfinite(num[rest]).sum(axis=0) >= np.maximum(1, .5 * (filled - said_none))      # (a column of numbers, some of whose cells may be words)
    kinds = [len(set(num[rest, j][np.isfinite(num[rest, j])])) if is_num[j] else 0 for j in range(wide)]
    results = np.array([is_num[j] and (said_none[j] > 0 or kinds[j] >= max(3, .5 * np.isfinite(num[rest, j]).sum()) or not np.all(np.mod(num[rest, j][np.isfinite(num[rest, j])] * 10, 1) == 0) and kinds[j] > 1) and not _counts(num[rest, j], not j) for j in range(wide)])
    inputs = full & ~results
    if not inputs.any():
        inputs[np.flatnonzero(full)[:1]] = True

    def legit(r: int, but: int = -1) -> int:
        """How many inputs have a value of their kind here."""
        return sum(j != but and not blank[r, j] and (not is_num[j] or np.isfinite(num[r, j])) for j in np.flatnonzero(inputs))
    out: Dict[int, str] = {}
    before = -1
    for r in look:
        has = np.flatnonzero(~blank[r])
        first = df.iat[r, has[0]] if len(has) else ""
        nums = [int(j) for j in has if np.isfinite(num[r, j])]
        above = np.asarray([k for k in range(r) if k not in out], np.int64)
        blocks = (above[above > before], above)
        lacks = (blank[r] & full).any()
        is_word = isinstance(first, str) and not np.isfinite(num[r, has[0]])
        among = bool(is_num[has[0]]) and is_word
        kind = ""
        if r in said and is_word and (lacks or among):
            kind = said[r]
        elif is_word and lacks and not _NO_RESULT.fullmatch(first) and (not legit(r, has[0]) or len(has) == 2 < wide - 2 and not nums and re.search(r"[:*]", first)) and (among or len(has) <= max(2, wide // 3) and len(has) < wide - 1):
            if nums and _summed(num, r, nums, blocks):
                kind = "total"
            elif not nums and len(has) == 1 and r + 1 < n and legit(r + 1) >= .5 * inputs.sum():
                kind = "heading"
            elif among and nums or not nums and len(has) <= 2 and (among or re.search(r"\s|[:*]", first)):
                kind = "note"
        elif nums and not is_word and blank[r][inputs].all():
            kind = _summed(num, r, nums, blocks) or "noinputs"
        elif r in ends and len(nums) >= 3 and len(nums) == len(has) and any(results[j] for j in nums) and len(above) >= 4:
            kind = _summed(num, r, nums, (above,), 1.)
            if kind in ("min", "max") or kind == "median":        # (a run may be the best of all in every column, and repeat an input)
                kind = ""
        if kind:
            out[r] = kind
            before = r
    if sum(k == "noinputs" for k in out.values()) > max(3, .1 * n):      # (so many: it is how the table is)
        out = {r: k for r, k in out.items() if k != "noinputs"}
    unsure = [r for r, k in out.items() if k in ("noinputs", *dict(STATS))]
    if len(unsure) > .5 * (n - len(out) + len(unsure)) or len(out) >= n:
        out = {r: k for r, k in out.items() if r not in unsure} if len(out) - len(unsure) < n else {}
    return out


def _counts(v: np.ndarray, first: bool) -> bool:
    """1, 2, 3 ...: the runs' numbers, or a recording's time."""
    v = v[np.isfinite(v)]
    step = np.diff(v)
    if len(v) < 3 or step.min() <= 0:
        return False
    return bool(np.isclose(step, np.median(step), rtol=1e-3).mean() > .95) if first else bool(np.all(step == 1))


_RESULT = re.compile(r"remark|note|comment|force|efficien|\u05d4\u05e2\u05e8", re.I)


def same_as_above(df: pd.DataFrame, asked: bool = False, words: Sequence[str] = ()) -> Tuple[List[str], List[str]]:
    """The columns whose blank cells mean "as above" (cells merged in a spreadsheet, written out): an input's value stands once, at the first row of its
    block. A result that is missing must never be filled, so all of this is asked for: no name of a result; blocks of one length (but for a few); values
    that are no measurement; no column of words that says which rows are blank (a design choice's own input); and a measurement to its right that
    stands in the blank rows too - where a run crashed there is none. The second list: those whose name alone speaks against it (a "Cure time" may be
    chosen, a "settling time" is not) - they are asked about, and filled when the person said so (`asked`). words: columns some of whose cells were words ("-", FAIL) and no blanks: results."""
    from svcore.sweep.columns import _OUT_MAYBE, _OUT_SURE, _TESTED_NAME, _VERDICTS, _launched
    n = len(df)
    names = [str(c) for c in df.columns]
    if n < 4 or df.shape[1] < 2 or n > 2_000_000 or _launched(set(names)):
        return [], []
    has = [df.iloc[:, i].notna().to_numpy() for i in range(df.shape[1])]

    def measured(i: int) -> bool:
        s = df.iloc[:, i]
        return pd.api.types.is_numeric_dtype(s) and has[i].mean() >= .5 and s.nunique() >= max(4, .5 * has[i].sum())
    out: List[int] = []
    doubt = set()
    said = [i for i in text_columns(df) if has[i].all() and 1 < df.iloc[:, i].nunique() <= min(12, n // 2)]
    results = [i for i in range(df.shape[1]) if measured(i)]
    said = [i for i in said if not (results and i > results[0] and all(str(x).strip().lower() in _VERDICTS for x in df.iloc[:, i].unique()))]          # (passed / failed is no choice: it follows no blank but by chance)
    for i in range(df.shape[1]):
        h, s = has[i], df.iloc[:, i]
        if h.all():
            continue
        starts = np.flatnonzero(h)
        blank = ~h
        if not h[0] or len(starts) > n / 2 or names[i] in words or _RESULT.search(names[i]) or _OUT_SURE.search(names[i]):
            continue
        gaps = np.diff(np.append(starts, n))
        if (gaps == Counter(gaps.tolist()).most_common(1)[0][0]).mean() < (.8 if len(gaps) > 2 else .5):
            continue
        if pd.api.types.is_float_dtype(s) and len(starts) >= 4 and s.nunique() == len(starts) and not np.all(np.mod(s.dropna(), 1) == 0):
            continue                                      # (each once, with decimals: weighed once a block, not chosen)
        if not any(j > i and has[j][blank].mean() >= .5 for j in results) or any(_says(df.iloc[:, w], h) for w in said):
            continue
        out.append(i)
        once = pd.api.types.is_float_dtype(s) and s.nunique() == len(starts) and not np.all(np.mod(s.dropna(), 1) == 0)          # (decimals, each once: it may as well be a result)
        if (once or _OUT_MAYBE.search(names[i])) and not _TESTED_NAME.search(names[i]) and not asked:
            doubt.add(i)
    # the outer blocks begin where inner ones do: "A" once, "80" under it, "30" under that
    ok = [i for k, i in enumerate(out) if all(has[j][has[i]].all() for j in out[k + 1:])]
    return [names[i] for i in ok if i not in doubt], [names[i] for i in ok if i in doubt]


def _says(words: pd.Series, h: np.ndarray) -> bool:
    """The value of a column of words tells by itself which rows are blank: a design choice's own column."""
    g = pd.Series(h).groupby(words.astype(object).to_numpy())
    return bool((g.nunique() == 1).all())


def fill(df: pd.DataFrame, columns: Sequence[str]) -> Dict[str, Any]:
    """The blanks of these columns read as the cell above (in place); {columns, cells}."""
    n = 0
    for c in columns:
        i = list(df.columns).index(c)
        n += int(df.iloc[:, i].isna().sum())
        df.isetitem(i, df.iloc[:, i].ffill())
    return {"columns": list(columns), "cells": n}
