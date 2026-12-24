"""W4, *Look closer around ★*: the next round around ONE combination - the best, a chosen one, or any given. *Near the best*
(next_sets.next_runs) shares its runs out over the best few; here every run is this combination with one input moved:

* half way to the nearest value that was run beside it, on each side (beside it: the other inputs the same; nothing was: the
  nearest value run at all) - a value typed in Columns and not run between them comes first;
* at the end of what was run: as far again the other way;
* a neighbour whose run failed is not gone toward again; whole numbers stay whole; the values as a person writes them.

A value that is not among the typed ones is offered, not refused: that is the difference from near the best (D2). An input the
user unticked (`gain` can only be 1, 1.4, 1.8) stays unticked: `next.around` = {"of": "best" | {input: value}, "not": [input]}.
`of` is one round's, gone when that round is sent; `not` stays, and wins. Until the user ticks: an input typed as a list starts
unticked (its values are what it can be), one typed as a range ticked; nothing but lists: all ticked. Nothing possible is said with a code, never something else."""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pandas as pd

from svcore import study as studies

KEY = "around"
TEXTS = {
    "no_best": "There is no best to look around: no combination meets the limits yet.",
    "bad_set": "Say each input's value once: {names}.",
    "nothing": "Nothing is left between {values} and what was run beside it.",
    "all_unticked": "Every input is unticked: tick one to look around {values}.",
}
WHY = {                                      # why an input gives no value
    "one_value": "only one value of it was run", "words": "its values are words", "linked": "it moves together with another input",
    "no_room": "what was run beside it is already next to it", "failed": "the run beside it failed", "limits": "a limit on the inputs refuses it",
    "run": "it was run already", "no_value": "it has no value here",
}


def block(s: Any) -> Dict[str, Any]:
    v = (s.get("next") or {}).get(KEY) if isinstance(s, dict) else s.next.extra.get(KEY)
    return v if isinstance(v, dict) else {}


def asked(s: studies.Study) -> Any:
    """What the next round goes around: "best", a combination, or None (the round is chosen as always)."""
    of = block(s).get("of")
    return of if s.next.extra.get("strategy", "near") == "near" and (of == "best" or isinstance(of, dict) and of) else None


def done(s: studies.Study) -> bool:
    """The round was sent: the next one is not around it. What was unticked stays."""
    b = block(s)
    if "of" not in b:
        return False
    keep(s, b.get("not"))
    return True


def agreed(s: studies.Study, name: str) -> List[float]:
    """The values of an input the user agreed to in *Look closer*: those of the rounds sent around one combination. They count
    as typed for near the best (the text in Columns is not changed)."""
    out: Dict[float, None] = {}
    for r in s.history:
        b = r.extra.get(KEY)
        if isinstance(b, dict) and b.get("mode") == "one":
            own = {t.id: next((o for o, c in t.rename.items() if c == name), name) for t in s.tables}
            for q in r.proposals:
                v = _num(q.values.get(own.get(q.table, name), q.values.get(name)))
                if v is not None:
                    out[round(v, 12)] = None
    return sorted(out)


def keep(s: studies.Study, without: Any) -> None:
    if isinstance(without, list):                           # (an empty one too: the user ticked them all)
        s.next.extra[KEY] = {"not": [str(c) for c in without]}
    else:
        s.next.extra.pop(KEY, None)


def _is_list(p: studies.SearchParam) -> bool:
    """Its values were typed one by one (1, 1.4, 1.8): they are what it can be. A range or a count (20:10:140) is only how
    finely it was looked at."""
    text = str(p.extra.get("text") or "").strip()
    return ":" not in text if text else bool(p.values)


def _num(v: Any) -> Optional[float]:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) and not isinstance(v, bool) else None


def _k(v: Any) -> Any:
    x = _num(v)
    return round(x, 9) if x is not None else None if v is None or v != v else str(v)


def _digits(x: float) -> int:
    return len(f"{abs(x):.12g}".replace(".", "").split("e")[0].strip("0")) or 1


def between(a: float, b: float, whole: bool, log: bool = False) -> Optional[float]:
    """Half way from a to b as a person would write it: 100, 1375, 1.6 as they are; 33.5 between whole numbers -> 35. None:
    there is nothing between them."""
    lo, hi = min(a, b), max(a, b)
    mid = math.sqrt(lo * hi) if log and lo > 0 else (lo + hi) / 2
    if (not whole or float(mid).is_integer()) and _digits(mid) <= min(5, max(_digits(a), _digits(b)) + 1):
        return float(f"{mid:.12g}")
    top = math.floor(math.log10(hi - lo)) if hi > lo else 0
    for e in range(top, top - 4, -1):
        for m in (5, 2, 1):
            st = m * 10.0 ** e
            v = float(f"{round(mid / st) * st:.12g}")
            if whole and (st < 1 or not v.is_integer()):
                continue
            if lo < v < hi and (abs(v - mid) <= 0.1 * (hi - lo) or whole and st == 1):
                return v
    return None


def _typed(s: studies.Study, name: str) -> Tuple[List[Any], Optional[Tuple[float, float]], bool]:
    """(the values typed in Columns, or none; the ends of a range with no step; log)."""
    from svcore import run_pool
    p = s.search.params.get(name) or studies.SearchParam()
    try:
        a = run_pool.axis_of(name, p)
    except run_pool.PoolError:
        return [], None, False
    return (list(a.values), None, bool(p.log)) if a.values is not None else ([], (a.lo, a.hi), bool(a.log))


def look(s: studies.Study, of: Any = None, without: Optional[Sequence[str]] = None, ranked: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """What a round around `of` ("best", the default, or {input: value}) would run:
        {mode: "one", values, best: is it the best, inputs: [{column, at, values, new, typed, on, beyond, failed, why}], sets, runs, error}
    new: the values not among the typed ones (typed: none is); on: not unticked; beyond: past the end of what was run; failed:
    neighbours that failed; why: a code where there is no value (WHY). sets / runs: of the ticked inputs, every scenario of
    each. error {code, args, text}: nothing would be sent. without: instead of what the study remembers. Nothing is written."""
    from svcore import run_pool, sweeps_common
    from svcore.loop import start_names
    from svcore.sweep.derived import DerivedError, row_formula
    b = block(s)
    of = of if of is not None else b.get("of") or "best"
    said_off = without if without is not None else b.get("not") if isinstance(b.get("not"), list) else None        # None: the user ticked nothing yet
    off = {str(c) for c in said_off or []}
    names = start_names(s)
    out: Dict[str, Any] = {"mode": "one", "values": None, "best": False, "inputs": [], "sets": 0, "runs": 0, "error": None}

    def no(code: str, **args: Any) -> Dict[str, Any]:
        return {**out, "error": {"code": code, "args": args, "text": TEXTS[code].format(**args)}}
    try:
        rows = (ranked or sweeps_common.rank(s, asked=False))["rows"]
    except sweeps_common.StudyError:
        rows = []
    star = next((r["values"] for r in rows if r["feasible"]), None)
    if of == "best":
        if star is None:
            return no("no_best")
        me = {n: star.get(n) for n in names}
    else:
        given = of if isinstance(of, dict) else {}
        if set(given) != set(names) or any(_k(v) is None for v in given.values()):
            return no("bad_set", names=", ".join(names))
        me = {n: _num(v) if _num(v) is not None else v for n, v in given.items()}
    out["values"], out["best"] = me, star is not None and all(_k(star.get(n)) == _k(me[n]) for n in names)
    # every combination run or sent, and whether its run failed (a crash is no answer about the values beside it)
    tried: Dict[Tuple, bool] = {tuple(_k(x) for x in t): False for t in run_pool.taken_sets(s, names)}
    for r in rows:
        tried[tuple(_k(r["values"].get(n)) for n in names)] = any((t.get("failed") or {}).get("code") == "failed" for t in r["tables"])
    here = tuple(_k(me[n]) for n in names)
    checks = [*s.search.constraints, *sweeps_common.input_limits(s, names)]

    def allowed(v: Dict[str, Any]) -> bool:
        df = pd.DataFrame([v])
        try:
            return all(bool(row_formula(df, c)[0]) for c in checks)
        except DerivedError as e:
            raise sweeps_common.StudyError(f"A limit on the inputs: {e}") from None
    for j, n in enumerate(names):
        x: Dict[str, Any] = {"column": n, "at": me[n], "values": [], "new": [], "typed": False, "on": n not in off, "beyond": [], "failed": [], "why": None}
        out["inputs"].append(x)
        p = s.search.params.get(n) or studies.SearchParam()
        typed, span, log = _typed(s, n)
        at = _num(me[n])
        if p.extra.get("link"):
            x["why"] = "linked"
            continue
        if at is None:
            x["why"] = "no_value" if me[n] is None or me[n] != me[n] else "words"
            continue
        line = {t[j]: bad for t, bad in tried.items() if isinstance(t[j], float) and t[:j] + t[j + 1:] == here[:j] + here[j + 1:] and t[j] != here[j]}
        if not line:                                        # nothing was run beside it: what was run at all
            line = {t[j]: False for t in tried if isinstance(t[j], float) and t[j] != here[j]}
        nums = [v for v in map(_num, typed) if v is not None]
        whole = (p.integer or all(float(v).is_integer() for v in [at, *line, *nums, *(span or ())])) and not p.extra.get("fractions")
        side = {-1: max((v for v in line if v < at), default=None), 1: min((v for v in line if v > at), default=None)}
        why = "one_value"
        for d, near in side.items():
            beyond = near is None
            rest = [v for v in nums if (v - at) * d > 1e-9 and round(v, 9) not in line and (near is None or (near - v) * d > 1e-9)]
            if near is not None and line[near]:
                x["failed"].append(near)
                why = "failed"
                continue
            if rest:                                        # typed, and never run beside it
                goal = (at + near) / 2 if near is not None else at
                v: Optional[float] = min(rest, key=lambda q: abs(q - goal))
                beyond = False
            elif near is not None:
                v = between(at, near, whole, log)
            else:
                other = side[-d]
                if other is None:
                    continue
                far = at * at / other if log and other > 0 and at > 0 else 2 * at - other
                v = between(at, far, whole, log)
                if v is not None and v <= 0 < min([at, *line]):          # a distance does not turn negative
                    v = None
            if v is None:
                why = "no_room"
            elif tuple(_k(v) if i == j else q for i, q in enumerate(here)) in tried:
                why = "run"
            elif not allowed({**me, n: v}):
                why = "limits"
            else:
                x["values"].append(int(v) if whole else v)
                if beyond:
                    x["beyond"].append(x["values"][-1])
        x["new"] = [v for v in x["values"] if not any(abs(v - q) <= 1e-9 * max(1.0, abs(q)) for q in nums) and not (span and span[0] <= v <= span[1])]
        x["typed"] = bool(x["values"]) and not x["new"]
        x["why"] = None if x["values"] else why
    if said_off is None:                                    # T5: a list's values are what it can be - unless nothing else moves
        lists = [x for x in out["inputs"] if x["values"] and _is_list(s.search.params.get(x["column"]) or studies.SearchParam())]
        if len(lists) < sum(bool(x["values"]) for x in out["inputs"]):
            for x in lists:
                x["on"] = False
    said = ", ".join(f"{n} {_num(v):g}" if _num(v) is not None else f"{n} {v}" for n, v in me.items())
    out["sets"] = sum(len(x["values"]) for x in out["inputs"] if x["on"])
    out["runs"] = out["sets"] * run_pool.scenario_combos(s)
    if not out["sets"]:
        return no("all_unticked" if any(x["values"] for x in out["inputs"]) else "nothing", values=said)
    return out


def sets_of(got: Dict[str, Any], names: Sequence[str]) -> List[List[Any]]:
    """The combinations of a look, input by input."""
    return [[v if n == x["column"] else got["values"][n] for n in names] for x in got["inputs"] if x["on"] for v in x["values"]]


def lines(got: Dict[str, Any]) -> List[str]:
    """A look in words, for the command line."""
    if got["values"] is None:
        return [got["error"]["text"]]
    out = [("Around the best: " if got["best"] else "Around: ") + ", ".join(f"{k} {v:g}" if isinstance(v, float) else f"{k} {v}" for k, v in got["values"].items())]
    for x in got["inputs"]:
        what = ", ".join(f"{v:g}" for v in x["values"]) if x["values"] else WHY[x["why"]]
        out.append(f"  {x['column']}: {what}" + (f" (not among the values typed: {', '.join(f'{v:g}' for v in x['new'])})" if x["new"] else "")
                   + ("" if x["on"] else " - unticked"))
    return [*out, got["error"]["text"]] if got["error"] else out
