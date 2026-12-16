"""What sets some runs apart (1.50): a result is different in a few of the runs - which other numbers go with it?

One row per run (a recording's numbers: each signal's mean / max / min / spread / final value, its name's parameters;
or a Sweeps table's row), one result, and a rule that says which runs are "the different ones" - given (`> 30`) or
found (the largest gap in the sorted results). Every other column is then asked one question: do the different runs
sit apart from the rest in it?

  - *apart*: the two groups' ranges do not overlap - every different run is above (or below) every other run - by
    a gap of at least half the other runs' own range. Ranked by the gap against the spread inside the groups.
  - *leaning*: the ranges overlap but the groups' middles differ - ranked by the difference of the means against the
    pooled spread (an effect size); weaker, and said so.
  - a text column: the different runs take values the rest never take.
  - *shared*: every different run has one and the same value (a parameter's setting) that only some of the others
    have - between the two above; `together` then counts how many of the others have all those values at once.

With no two groups (the result changes smoothly) `follows` ranks the columns by rank correlation with the result
instead. Nothing here proves a cause: with few runs a column can separate them by chance - `chance` gives the odds of
that for a column that means nothing, and the caller says it.
"""
from math import comb
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

RULES = (">=", "<=", "==", "!=", ">", "<")


def _num(v: Any) -> Optional[float]:
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float, np.integer, np.floating)):
        f = float(v)
        return f if np.isfinite(f) else None
    return None


def by_rule(values: Sequence[Optional[float]], op: str, x: float) -> List[Optional[bool]]:
    """Which runs the rule names (`> 30`); None where the run has no result."""
    def one(v: float) -> bool:
        return {">": v > x, "<": v < x, ">=": v >= x, "<=": v <= x, "==": v == x, "!=": v != x}[op]
    return [None if v is None else one(v) for v in values]


def by_gap(values: Sequence[Optional[float]], clear: float = 2.0) -> Optional[Dict]:
    """The runs that stand apart by themselves: the largest gap in the sorted results splits them in two, and the
    smaller side is "the different ones" - when the gap is clear: at least `clear` times the largest gap inside
    either side (and the results are not all one value). {odd: [bool | None], gap, threshold, side} or None."""
    have = [(v, i) for i, v in enumerate(values) if v is not None]
    if len(have) < 3:
        return None
    have.sort()
    vs = np.array([v for v, _ in have])
    gaps = np.diff(vs)
    k = int(np.argmax(gaps))
    if gaps[k] <= 0:
        return None
    inside = float(np.delete(gaps, k).max()) if len(gaps) > 1 else 0.0
    if gaps[k] < clear * inside or gaps[k] < 1e-9 * max(1.0, float(np.abs(vs).max())):
        return None
    low, high = k + 1, len(vs) - (k + 1)
    side = "high" if high <= low else "low"
    thr = float((vs[k] + vs[k + 1]) / 2)
    odd: List[Optional[bool]] = [None if v is None else ((v > thr) if side == "high" else (v < thr)) for v in values]
    return {"odd": odd, "gap": float(gaps[k]), "inside": inside, "threshold": thr, "side": side}


def chance(n_odd: int, n_rest: int) -> float:
    """The odds that a column of unrelated numbers puts `n_odd` runs entirely above or below the other `n_rest`
    by luck: 2 / C(n, n_odd). 3 runs against 3: 10 %; 1 against 5: 33 %; 4 against 8: 0.4 %."""
    n = n_odd + n_rest
    if n_odd < 1 or n_rest < 1:
        return 1.0
    return min(1.0, 2.0 / comb(n, n_odd))


def _spread(a: np.ndarray) -> float:
    return float(a.max() - a.min()) if len(a) else 0.0


def _shared(o: Sequence[Any], r: Sequence[Any], n_odd: int, most: float = 0.6) -> Optional[Dict]:
    """Every different run has ONE value here (two runs at least, none missing) that at most `most` of the others
    have: a corner of the parameters. The rarer the value among the others, the higher."""
    if n_odd < 2 or len(o) < n_odd or len(set(o)) != 1 or len(set(r)) < 2:
        return None
    share = sum(1 for v in r if v == o[0]) / len(r)
    if share > most:
        return None
    return {"kind": "shared", "side": "one", "value": o[0], "share": float(share), "score": 1.0 + (1.0 - share)}


def _numeric(col: Sequence[Any], odd: Sequence[Optional[bool]]) -> Optional[Dict]:
    o = np.array([f for v, d in zip(col, odd) if d is True and (f := _num(v)) is not None])
    r = np.array([f for v, d in zip(col, odd) if d is False and (f := _num(v)) is not None])
    n_o, n_r = sum(d is True for d in odd), sum(d is False for d in odd)
    if len(o) < max(1, (n_o + 1) // 2) or len(r) < max(1, (n_r + 1) // 2):     # mostly missing on one side
        return None
    both = np.concatenate([o, r])
    total = _spread(both)
    if total <= 1e-12 * max(1.0, float(np.abs(both).max())):
        return None                                        # the same number in every run: it sets nothing apart
    mo, mr = float(o.mean()), float(r.mean())
    out: Dict[str, Any] = {"odd": [float(o.min()), float(o.max())], "rest": [float(r.min()), float(r.max())],
                           "odd_mean": mo, "rest_mean": mr, "n_odd": len(o), "n_rest": len(r)}
    gap = max(float(o.min() - r.max()), float(r.min() - o.max()))
    inside = max(_spread(o), _spread(r))
    if gap > 0 and gap >= 0.5 * _spread(r):                # a sliver of a gap beside the others' wide range is not "apart"
        out.update(kind="apart", side="above" if o.min() > r.max() else "below", gap=gap,
                   score=2.0 + gap / (gap + inside) if gap + inside > 0 else 3.0)
        return out
    sh = _shared([float(x) for x in o], [float(x) for x in r], n_o)
    if sh:
        out.update(sh)
        return out
    so, sr = (float(o.std(ddof=1)) if len(o) > 1 else 0.0), (float(r.std(ddof=1)) if len(r) > 1 else 0.0)
    pooled = float(np.sqrt(((len(o) - 1) * so ** 2 + (len(r) - 1) * sr ** 2) / max(1, len(o) + len(r) - 2)))
    if pooled <= 0:
        return None
    d = abs(mo - mr) / pooled
    out.update(kind="leaning", side="above" if mo > mr else "below", effect=float(d), score=float(d / (1.0 + d)))
    return out


def _text(col: Sequence[Any], odd: Sequence[Optional[bool]]) -> Optional[Dict]:
    o = [str(v) for v, d in zip(col, odd) if d is True and v is not None and str(v) != ""]
    r = [str(v) for v, d in zip(col, odd) if d is False and v is not None and str(v) != ""]
    kinds = len(set(o) | set(r))
    if not o or not r or kinds < 2 or kinds > max(2, min(12, (len(o) + len(r)) // 2)):
        return None                                        # one value everywhere, or a name / date / id of its own in most rows
    if set(o) & set(r):
        sh = _shared(o, r, sum(d is True for d in odd))
        return {"n_odd": len(o), "n_rest": len(r), "rest_values": sorted(set(r)), **sh} if sh else None
    return {"kind": "apart", "side": "values", "odd_values": sorted(set(o)), "rest_values": sorted(set(r)),
            "n_odd": len(o), "n_rest": len(r), "score": 2.0 + 1.0 / len(set(o))}


def apart(columns: Mapping[str, Sequence[Any]], odd: Sequence[Optional[bool]], skip: Sequence[str] = (),
          family: Optional[Dict[str, str]] = None) -> List[Dict]:
    """Every column asked whether the different runs (`odd` True) sit apart from the rest (False; None = the run is
    left out), best first: the columns that separate the groups, then the ones that lean. `family`: column -> what
    it is a number of (a signal): only the best column of a family is kept, so one signal's mean, max and final
    value do not fill the list."""
    if not any(d is True for d in odd) or not any(d is False for d in odd):
        return []
    out: List[Dict] = []
    for name, col in columns.items():
        if name in skip:
            continue
        nums = sum(_num(v) is not None for v in col)
        texts = sum(isinstance(v, str) and v != "" for v in col)
        res = _numeric(col, odd) if nums >= texts else _text(col, odd)
        if res:
            out.append({"name": name, **res})
    out.sort(key=lambda r: (-r["score"], r["name"]))
    if family:
        seen, kept = set(), []
        for r in out:
            f = family.get(r["name"], r["name"])
            if f not in seen:
                seen.add(f)
                kept.append(r)
        out = kept
    return out


def together(columns: Mapping[str, Sequence[Any]], odd: Sequence[Optional[bool]], found: Sequence[Dict], most: int = 5) -> Optional[Dict]:
    """The shared values taken together: how many of the other runs have ALL of them (the different runs all do).
    {names, values, rest, n_rest} for two shared columns or more, else None."""
    sh = [f for f in found if f["kind"] == "shared"][:most]
    if len(sh) < 2:
        return None
    def same(a: Any, b: Any) -> bool:
        fa, fb = _num(a), _num(b)
        return (fa == fb) if fa is not None and fb is not None else str(a) == str(b)
    rest = [i for i, d in enumerate(odd) if d is False]
    hit = sum(1 for i in rest if all(same(columns[f["name"]][i], f["value"]) for f in sh))
    return {"names": [f["name"] for f in sh], "values": [f["value"] for f in sh], "rest": hit, "n_rest": len(rest)}


def _ranks(a: np.ndarray) -> np.ndarray:
    order = np.argsort(a, kind="stable")
    ranks = np.empty(len(a))
    ranks[order] = np.arange(len(a), dtype=np.float64)
    for v in np.unique(a):                                 # ties share their mean rank
        m = a == v
        if m.sum() > 1:
            ranks[m] = ranks[m].mean()
    return ranks


def follows(columns: Mapping[str, Sequence[Any]], result: Sequence[Optional[float]], skip: Sequence[str] = (),
            family: Optional[Dict[str, str]] = None, least: float = 0.5) -> List[Dict]:
    """No two groups: the columns the result rises or falls with (Spearman rank correlation, |r| >= least, on the
    runs that have both - four at least), strongest first."""
    out: List[Dict] = []
    for name, col in columns.items():
        if name in skip:
            continue
        pairs = [(f, float(r)) for v, r in zip(col, result) if r is not None and (f := _num(v)) is not None]
        if len(pairs) < 4:
            continue
        x, y = np.array([p[0] for p in pairs]), np.array([p[1] for p in pairs])
        if _spread(x) <= 0 or _spread(y) <= 0:
            continue
        rx, ry = _ranks(x), _ranks(y)
        if rx.std() <= 0 or ry.std() <= 0:
            continue
        r = float(np.corrcoef(rx, ry)[0, 1])
        if abs(r) >= least:
            out.append({"name": name, "r": r, "n": len(pairs), "lo": float(x.min()), "hi": float(x.max())})
    out.sort(key=lambda q: (-abs(q["r"]), q["name"]))
    if family:
        seen, kept = set(), []
        for q in out:
            fam = family.get(q["name"], q["name"])
            if fam not in seen:
                seen.add(fam)
                kept.append(q)
        out = kept
    return out


def parse_rule(text: str) -> Tuple[str, Optional[Tuple[str, float]]]:
    """`max Speed > 30` -> ("max Speed", (">", 30.0)); no rule -> (text, None). The rule is the last comparison."""
    import re
    m = re.search(r"\s*(>=|<=|==|!=|>|<)\s*(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*$", text)
    if not m:
        return text.strip(), None
    return text[:m.start()].strip(), (m.group(1), float(m.group(2)))


def outliers(values: Sequence[Optional[float]], far: float = 3.5) -> List[int]:
    """The runs whose number is far from the others' (five runs at least): beyond `far` robust deviations
    (1.4826 x the median distance from the median) - and the others not all one value."""
    have = [(i, v) for i, v in enumerate(values) if v is not None]
    if len(have) < 5:
        return []
    a = np.array([v for _, v in have])
    med = float(np.median(a))
    mad = 1.4826 * float(np.median(np.abs(a - med)))
    if mad <= 1e-12 * max(1.0, abs(med)):
        return []
    return [i for i, v in have if abs(v - med) > far * mad]
