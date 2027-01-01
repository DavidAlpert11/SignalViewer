"""Round 1, and a round of given sets: the start grid, each set in each scenario, and how many rounds or runs were asked for."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import replace
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

import numpy as np

from svcore import launcher as L
from svcore.launch import outside
from svcore import study as studies
from svcore import next_sets


# ------------------------------------------------------------------ one round

def start_names(s: studies.Study) -> List[str]:
    """The parameters a study varies: its shared ones, else (one system, nothing shared yet) its search space's."""
    return [p.name for p in s.shared] or list(s.search.params)


def start_round(s: studies.Study, save: bool = True, cap: Optional[int] = None) -> Dict[str, Any]:
    """Round 1 of a study whose tables are still empty: a coarse grid (start.grid values per parameter) x each
    table's scenarios and local values as the study declares them (start.scenarios; older studies: demo.*)."""
    if not s.tables:
        raise L.LauncherError("The study has no table yet: add a system (a table) for the runs to belong to.")
    names, grid, extra = start_sets(s)
    return round_from_sets(s, 1, names, grid, "start", extra, save=save, cap=cap)


def _numbers_to_run(s: studies.Study, names: Sequence[str]) -> None:
    """A parameter with no values was sent as 0 without a word. Words alone are its values (SWP-1); numbers and words mixed
    (`20, 40x`) are a mistake."""
    from svcore import run_pool
    for n in names:
        p = s.search.params.get(n)
        if p is None:
            continue
        try:
            a = run_pool.axis_of(n, p)
        except run_pool.PoolError as e:
            raise L.LauncherError(str(e)) from None
        if a.values is not None and a.values.dtype == object and run_pool.mistyped(a.values.tolist()):
            raise L.LauncherError(f"{n} has values that are not numbers beside numbers ({', '.join(map(str, a.values[:4]))}): correct them in Columns "
                                  "and goal, or use words alone.")


def start_sets(s: studies.Study) -> Any:
    """Round 1's sets: (names, sets, the record's extra) - the start grid, or its pick of the envelope (EV1)."""
    plan = s.start_plan() or studies.Start()
    names = start_names(s)
    if not names:
        raise L.LauncherError("The study varies no parameter yet: add one (with its values) in Columns and goal.")
    pick = plan.extra.get("pick") if isinstance(plan.extra.get("pick"), dict) else None
    if pick:                                        # EV1: part of the envelope (first / spread / where / all)
        from svcore import run_pool
        try:
            took = run_pool.of_study(s).pick(pick.get("how", "first"), pick.get("n"), pick.get("where", ""))
        except run_pool.PoolError as e:
            raise L.LauncherError(str(e)) from None
        grid = took["sets"][names].to_numpy()
    else:
        _numbers_to_run(s, names)
        space = next_sets.Space(s, names, np.zeros((0, len(names))))
        grid = space.grid([len(space.params[j]["words"]) if words else plan.count(n) for j, (n, words) in enumerate(zip(names, space.words))])     # (every word)
        grid = grid[space.allowed(grid)]
        if any(space.words):
            grid = space.frame(grid).to_numpy(dtype=object)
    if not len(grid):
        raise L.LauncherError("The envelope gives no set to run: every set was run already, or the conditions on the "
                              "inputs (or the 'where') leave none - widen the envelope or change the condition.")
    return names, grid, ({"strategy": "pool", "pick": dict(pick)} if pick else {})


def round_from_sets(s: studies.Study, k: int, names: List[str], sets: Any, reason: str, extra: Dict[str, Any],
                    st: Any = None, seeds_of: Optional[List[List[int]]] = None, save: bool = True, cap: Optional[int] = None) -> Dict[str, Any]:
    """A round of the given sets of the parameters: each set in each table, in the table's scenarios as the study's
    `next.scenarios` says (svcore/scenarios.py - every scenario unless chosen or sampled; with Monte Carlo per run,
    each once per seed), written into the study's history (the record says how the round was chosen and how the
    scenarios were met). st: the scenario settings to use, else the study's; seeds_of: each set's own Monte Carlo
    seeds (an adaptive round: what each leader lacks). save False: in `s` only (a preview's copy).
    cap: only the first so many runs are made (a preview of a huge round; `runs` is still how many there are)."""
    from svcore import montecarlo
    from svcore import scenarios
    rows = [list(x) for x in (sets.to_numpy() if hasattr(sets, "to_numpy") else sets)]
    if seeds_of is None:                                    # a set asked for twice is one (add_round holds for every way)
        rows = list({studies.same_run(studies.Proposal(values=dict(zip(names, x)))): x for x in reversed(rows)}.values())[::-1]
    if (most := _MOST.get()) is not None:                   # SWP-5: the last round of "so many runs in all" is smaller
        rows, seeds_of = rows[:most], seeds_of[:most] if seeds_of is not None else None
    st = st if st is not None else scenarios.settings(s)
    seed_col = st.mc.column if st.mc is not None else None        # a seed stays a whole number
    plans = scenarios.plan(s)
    groups: List[Any] = [(list(range(len(rows))), st)]
    if seeds_of is not None and st.mc is not None:          # the sets with the same seeds expanded together
        by: Dict[tuple, List[int]] = {}
        for i, sd in enumerate(seeds_of):
            by.setdefault(tuple(sd), []).append(i)
        groups = [(idx, replace(st, mc=montecarlo.with_seeds(st.mc, list(sd)))) for sd, idx in by.items()]
    runs: List[studies.Proposal] = []
    total = 0
    for t in s.tables:
        own = {c: o for o, c in t.rename.items()}
        per: List[Any] = [[{}] for _ in rows]
        if t.id in plans:
            for idx, stg in groups:
                for i, combos in zip(idx, scenarios.runs_of(plans[t.id], stg, len(idx), k)):
                    per[i] = combos
        total += sum(map(len, per))
        for g, combos in zip(rows, per):
            if cap is not None and len(runs) >= cap:
                break
            for c in combos:
                vals = {own.get(n, n): (float(v) if isinstance(v, (int, float, np.number)) else v) for n, v in zip(names, g)}
                vals.update({own.get(kk, kk): (float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and kk != seed_col
                                               else v) for kk, v in c.items()})
                vals = studies.no_nan(vals)
                runs.append(studies.Proposal(run_id=next_sets.run_id(s.name, k, t.id, vals), table=t.id, values=vals,
                                             reason=reason, state="pending"))
    extra = dict(extra)
    if st.mode != "all" or any(p.continuous for p in plans.values()):
        extra["scenarios"] = {"mode": st.mode, "per_point": scenarios.per_point(s, plans)}
    if st.mc is not None:
        extra.setdefault("monte_carlo", {"mode": st.mc.mode, "seeds": len(st.mc.seeds)})
    total -= studies.add_round(s, studies.Round(round=k, date=outside.date(),
                                                folder=s.next.folder.replace("{{round}}", str(k)), proposals=runs, extra=extra))
    if save:
        studies.save(s)
    return {"round": k, "candidates": len(rows), "runs": total, "exhausted": False}


_MOST: ContextVar[Optional[int]] = ContextVar("most_combinations", default=None)


@contextmanager
def at_most(n: Optional[int]) -> Iterator[None]:
    """What is proposed inside takes at most n combinations (None: as the study says)."""
    token = _MOST.set(n)
    try:
        yield
    finally:
        _MOST.reset(token)


def round_plan(s: studies.Study, rounds: Optional[int] = None, runs: Optional[int] = None) -> Optional[Tuple[str, int]]:
    """SWP-5: ("rounds", N) exactly N rounds, ("runs", N) N runs in all - asked for, else the study's `next.run` with its
    `next.rounds` / `next.runs`. None: one round, or until it converges."""
    if rounds:
        return "rounds", rounds
    if runs:
        return "runs", runs
    kind = s.next.extra.get("run")
    n = s.next.extra.get(kind) if kind in ("rounds", "runs") else None
    return (str(kind), n) if isinstance(n, int) and n > 0 else None


def combos_left(s: studies.Study, plan: Optional[Tuple[str, int]], start: int) -> Optional[int]:
    """Under "N runs in all": how many whole combinations the next round may still take (the runs of the rounds after
    `start` are counted). None: no such number."""
    if not plan or plan[0] != "runs":
        return None
    from svcore import run_pool
    try:
        per = max(1, run_pool.of_study(s).combos)
    except run_pool.PoolError:
        per = 1
    return max(0, plan[1] - sum(len(r.proposals) for r in s.history if r.round > start)) // per


PREVIEW_RUNS = 3
PREVIEW_SETS = 2000                         # a bigger round 1: only its first set is expanded for the preview
