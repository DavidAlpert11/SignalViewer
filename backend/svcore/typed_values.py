"""D1 (the agreed rules): what was typed wins. The values typed in Columns are kept with each round that is sent
(`history[].typed`: {parameter: its values as typed}); when they were changed since the last round, the next one runs
*the values I typed* - the sets that have a new value and were not run - whatever chooses the rounds otherwise. The user
may choose another way for that round (`next.not_typed`: {round: the last one's number, values: what was typed then} -
values typed after the choice win again). A round of before has no `typed`:
nothing is known to have changed. Only additive: a study without these keys goes on as it did."""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import run_pool
from svcore import study as studies

KEY, DECLINED = "typed", "not_typed"
WAYS = ("near", "pool", "genetic")   # (a round by hand and my optimizer are given the values themselves)
ALL, SOME = 200, 50                 # runs: up to this many are all run, else a spread of this many sets


def texts(s: studies.Study) -> Dict[str, str]:
    """Each parameter's values as typed (as a list or a range, where the file has them otherwise)."""
    from svcore.loop import start_names
    out = {}
    for n in start_names(s):
        p = s.search.params.get(n)
        if p is not None:
            out[n] = str(p.extra.get("text") or "").strip() or _said(p)
    return {n: t for n, t in out.items() if t}


def _said(p: studies.SearchParam) -> str:
    if p.values:
        return ", ".join(f"{v:g}" for v in p.values)
    if p.min is None or p.max is None:
        return ""
    return f"{p.min:g}:{p.step:g}:{p.max:g}" if p.step else f"{p.min:g}:{p.max:g}"


def keep(s: studies.Study) -> bool:
    """The values typed now, kept with the last round (one sent again keeps its own). Whether the study changed."""
    if not s.history or KEY in s.history[-1].extra:
        return False
    s.history[-1].extra[KEY] = texts(s)
    return True


def _axis(name: str, text: str) -> Optional[run_pool.Axis]:
    try:
        return run_pool.axis_of(name, studies.SearchParam(extra={"text": text}))
    except (run_pool.PoolError, ValueError):
        return None


def _new(now: run_pool.Axis, was: run_pool.Axis) -> np.ndarray:
    """The values of a list that the one of before did not have."""
    assert now.values is not None
    if was.values is None:
        v = np.asarray([float(x) if isinstance(x, (int, float)) else np.nan for x in now.values], float)
        return np.asarray(now.values)[~((v >= min(was.lo, was.hi) - 1e-12) & (v <= max(was.lo, was.hi) + 1e-12))]
    had = {run_pool._k(x.item() if hasattr(x, "item") else x) for x in was.values}
    return np.asarray([x for x in now.values if run_pool._k(x.item() if hasattr(x, "item") else x) not in had], dtype=now.values.dtype)


@dataclass
class Changed:
    column: str
    was: str
    now: str
    new: Optional[List[Any]]        # the values not typed before; None: a range with no step, wider than it was

    def as_json(self) -> Dict[str, Any]:
        return {"column": self.column, "was": self.was, "now": self.now}


def changed(s: studies.Study) -> List[Changed]:
    """The parameters whose values are not those of the last round's (one written otherwise is the same)."""
    kept = next((r.extra[KEY] for r in reversed(s.history) if isinstance(r.extra.get(KEY), dict)), None)
    out: List[Changed] = []
    for n, now in (texts(s) if kept else {}).items():
        was = str((kept or {}).get(n) or "")
        if not was or was == now:
            continue
        a, b = _axis(n, now), _axis(n, was)
        if a is None or b is None:
            continue
        if a.values is None:
            if b.values is None and (a.lo, a.hi) == (b.lo, b.hi):
                continue
            lo, hi = (min(b.lo, b.hi), max(b.lo, b.hi)) if b.values is None else _ends(b.values)
            out.append(Changed(n, was, now, None if min(a.lo, a.hi) < lo or max(a.lo, a.hi) > hi else []))
            continue
        new = [run_pool._k(x.item() if hasattr(x, "item") else x) for x in _new(a, b)]
        if new or b.values is None or len(a.values) != len(b.values):
            out.append(Changed(n, was, now, new))
    return out


def _ends(v: np.ndarray) -> Tuple[float, float]:
    f = [float(x) for x in v if isinstance(x, (int, float, np.number))]
    return (min(f), max(f)) if f else (np.inf, -np.inf)


def offered(s: studies.Study) -> List[Changed]:
    """What was changed, when it brings values to run - *the values I typed* is then a way to choose the next round."""
    from svcore import branches
    if not s.history or branches.tree(s) is not None:
        return []
    c = changed(s)
    return c if any(x.new is None or x.new for x in c) else []


def raw(s: studies.Study) -> Dict[str, str]:
    """The texts as the study file has them (what the page writes beside a choice)."""
    return {n: str(p.extra.get("text") or "") for n, p in s.search.params.items()}


def declined(s: studies.Study) -> bool:
    """The user chose another way since the values were typed. A round by hand and my optimizer are given the values
    themselves: chosen, they are that round."""
    from svcore.loop import next_settings
    if next_settings(s)["strategy"] not in WAYS:
        return True
    d = s.next.extra.get(DECLINED)
    return isinstance(d, dict) and bool(s.history) and d.get("round") == s.history[-1].round and d.get("values") == raw(s)


def sets(s: studies.Study, names: Sequence[str]) -> Any:
    """The sets of *the values I typed*: those of the envelope that were not run and have a new value - all of them when
    they are few, else some spread over them. None: there is no such set."""
    c = offered(s)
    if not c or declined(s):
        return None
    pool = run_pool.of_study(s)
    if pool.continuous or (pool.raw or 0) > run_pool.CHECK_CAP:
        got = pool.pick("spread", SOME)["sets"]
    else:
        got = pool.pick("all")["sets"]
        hit = np.zeros(len(got), bool)
        for x in c:
            hit |= got[x.column].map(run_pool._k).isin(x.new or []).to_numpy()
        got = got[hit]
    if len(got) * max(1, pool.combos) > ALL and len(got) > SOME:
        got = got.iloc[np.unique(np.linspace(0, len(got) - 1, SOME).round().astype(int))]
    return got[list(names)] if len(got) else None


def _listed(name: str, text: str) -> set:
    a = _axis(name, text) if text else None
    return {run_pool._k(x.item() if hasattr(x, "item") else x) for x in a.values} if a is not None and a.values is not None else set()


def what_is_new(s: studies.Study, before: Sequence[studies.Round], rows: Sequence[Dict[str, Any]], names: Sequence[str]) -> List[Dict[str, str]]:
    """Of each row of the round about to be sent ({name: value}): its values no round before ran, and where they lie among
    those that did - {column: between | below | above | new}. {}: every value ran before, only not together."""
    own = {t.id: {c: o for o, c in t.rename.items()} for t in s.tables}
    had: Dict[str, set] = {n: {run_pool._k(p.values.get(own.get(p.table, {}).get(n, n))) for r in before for p in r.proposals} - {None} for n in names}
    ends = {n: (min(v), max(v)) for n, vs in had.items() if (v := [x for x in vs if isinstance(x, float)])}

    def lies(n: str, v: Any) -> str:
        if not isinstance(v, float) or n not in ends:
            return "new"
        return "below" if v < ends[n][0] else "above" if v > ends[n][1] else "between"
    return [{n: lies(n, k) for n in names if (k := run_pool._k(r.get(n))) is not None and k not in had[n]} for r in rows]


def new_values(s: studies.Study, runs: Sequence[studies.Proposal], names: Sequence[str], most: int = 6) -> Dict[str, Any]:
    """Of the round about to be sent: each parameter's values that no round sent and that are not in its list as it was
    typed all along (the steps *near the best* makes, the values typed since) - {column: {values: the first ones, count}}."""
    own = {t.id: {c: o for o, c in t.rename.items()} for t in s.tables}
    k = runs[0].run_id if runs else ""
    before = [r for r in s.history if not any(p.run_id == k for p in r.proposals)]
    out: Dict[str, Any] = {}
    mine, now_typed = {x.column for x in changed(replace(s, history=before))}, texts(s)
    for n in names if before else ():
        had = {run_pool._k(p.values.get(own.get(p.table, {}).get(n, n))) for r in before for p in r.proposals}
        now = sorted({run_pool._k(p.values.get(own.get(p.table, {}).get(n, n))) for p in runs} - had - _listed(n, "" if n in mine else now_typed.get(n, "")) - {None}, key=lambda v: (isinstance(v, str), v))
        if now:
            out[n] = {"values": now[:most], "count": len(now)}
    return out
