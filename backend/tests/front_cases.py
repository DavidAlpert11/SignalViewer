"""Several goals that are not one score, measured on problems whose front is known (FIN-1 B4): the cases, a study played round by
round, and how much of the known front's volume was reached. `python tests/front_cases.py [seeds]` prints the table: today's
choice, one best by the weights and random choice, the same first round and as many runs for each."""
from __future__ import annotations

import math
import os
import sys
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence

if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import steer_cases as C  # noqa: E402
from svcore import front, objective  # noqa: E402
from svcore import study as S  # noqa: E402

Row = Dict[str, Any]


@dataclass
class Case:
    name: str
    params: Dict[str, str]
    run: Callable[[Row], Dict[str, float]]          # f1, f2 (smaller is better) and what the limits read
    known: Callable[[], List[Row]]                  # combinations all along the known front
    limits: List[str] = field(default_factory=list)
    first: int = 15
    batch: int = 8
    rounds: int = 8


def _x(r: Row) -> List[float]:
    return [float(v) for v in r.values()]


def _on(n: int, *rows: Callable[[float], Sequence[float]]) -> Callable[[], List[Row]]:
    return lambda: [dict(zip("abcdef", r(t))) for r in rows for t in np.linspace(0, 1, n)]


def _two_aims() -> Case:
    """The nearer to one place, the farther from the other: a bulging front, a line between the two in the space."""
    a, b = (0.2, 0.3, 0.7, 0.4), (0.7, 0.8, 0.3, 0.6)

    def run(r: Row) -> Dict[str, float]:
        return {k: sum((x - c) ** 2 for x, c in zip(_x(r), at)) for k, at in (("f1", a), ("f2", b))}
    return Case("two aims, 4 params", dict.fromkeys("abcd", "0:0.02:1"), run, _on(400, lambda t: [p + t * (q - p) for p, q in zip(a, b)]))


def _hollow() -> Case:
    """Fonseca and Fleming: the front is hollow - no weighted sum of the goals has its best in the middle of it."""
    k = 1 / math.sqrt(3)

    def run(r: Row) -> Dict[str, float]:
        return {"f1": 1 - math.exp(-sum((x - k) ** 2 for x in _x(r))), "f2": 1 - math.exp(-sum((x + k) ** 2 for x in _x(r)))}
    return Case("hollow, 3 params", dict.fromkeys("abc", "-2:0.05:2"), run, _on(400, lambda t: [k * (2 * t - 1)] * 3))


def _limited() -> Case:
    """Deb's constrained example: a part of the front lies along a limit."""
    def run(r: Row) -> Dict[str, float]:
        x, y = _x(r)
        return {"f1": x, "f2": (1 + y) / x, "low": y + 9 * x, "high": 9 * x - y}
    return Case("along a limit, 2 params", {"a": "0.1:0.01:1", "b": "0:0.05:5"}, run,
                _on(400, lambda t: [7 / 18 + t * (2 / 3 - 7 / 18), 6 - 9 * (7 / 18 + t * (2 / 3 - 7 / 18))], lambda t: [2 / 3 + t / 3, 0]),
                ["low >= 6", "high >= 1"], first=12, batch=6, rounds=6)


def _pieces() -> Case:
    """ZDT3: a front in pieces, at the corner of the space of four parameters."""
    def run(r: Row) -> Dict[str, float]:
        x = _x(r)
        g = 1 + 9 * sum(x[1:]) / 3
        return {"f1": x[0], "f2": g * (1 - math.sqrt(x[0] / g) - x[0] / g * math.sin(10 * math.pi * x[0]))}
    return Case("in pieces, 4 params", dict.fromkeys("abcd", "0:0.01:1"), run, _on(1000, lambda t: [t, 0, 0, 0]))


def cases() -> List[Case]:
    return [_two_aims(), _hollow(), _limited(), _pieces()]


def meets(c: Case, r: Row) -> bool:
    return all(r[k] >= float(v) for k, v in (x.split(" >= ") for x in c.limits))


def study_of(c: Case, whole: bool = True) -> S.Study:
    terms = [{"column": f, "direction": "min", "weight": 1} for f in ("f1", "f2")]
    made = objective.expression(terms)
    return S.from_dict(S.Study, {
        "version": 1, "name": "front", "shared": [{"name": n} for n in c.params],
        "tables": [{"id": "T1", "paths": ["r/*.csv"], "roles": dict.fromkeys(["f1", "f2", *(x.split()[0] for x in c.limits)], "output"),
                    "constraints": c.limits, "objective": {"expr": made, "sense": "min", "terms": terms, "made": made, **({"front": True} if whole else {})}}],
        "search": {"params": {n: {"text": t} for n, t in c.params.items()}},
        "next": {"batch": c.batch, "strategy": "near"}, "launcher": {"submit": ["x"], "submit_mode": "run"}})


HOWS: Dict[str, C.Choose] = {"front": C.by_near, "weights": C.by_near, "chance": C.by_chance}


@dataclass
class Played:
    share: List[float]                               # after each round: the part of the known front's volume that was reached
    rows: List[Row]
    study: S.Study
    frames: Dict[str, pd.DataFrame]


def play(c: Case, how: str, seed: int, rounds: Optional[int] = None) -> Played:
    s, rng, rows, share = study_of(c, how != "weights"), np.random.default_rng([11, seed]), [], []
    known = np.array([[r["f1"], r["f2"]] for r in map(c.run, c.known())])
    known = known[front.pareto_mask(known)]
    low, wide = known.min(axis=0), np.ptp(known, axis=0)
    corner = np.full(2, 1.1)
    whole = front.volume((known - low) / wide, corner)
    frames: Dict[str, pd.DataFrame] = {}
    for k in range(1, (rounds or c.rounds) + 2):
        sets = C.first_round(c, seed) if k == 1 else HOWS[how](s, frames, k, rng)          # type: ignore[arg-type]
        for i, v in enumerate(sets):
            v = {n: v[n] for n in c.params}
            rows.append({**v, **c.run(v), "run_id": f"{k}_{i}", "round": k, "state": "done"})
        S.add_round(s, S.Round(round=k, proposals=[S.Proposal(run_id=r["run_id"], table="T1", values={n: r[n] for n in c.params}, reason="start", state="done")
                                                   for r in rows if r["round"] == k]))
        frames = {"T1": pd.DataFrame(rows)}
        ok = np.array([[r["f1"], r["f2"]] for r in rows if meets(c, r)]).reshape(-1, 2)
        share.append(front.volume((ok - low) / wide, corner) / whole)
    return Played(share, rows, s, frames)


def _one(job: Any) -> Any:
    i, how, seed = job
    return i, how, play(cases()[i], how, seed).share


def main(seeds: int = 8) -> None:
    from concurrent.futures import ProcessPoolExecutor
    every = cases()
    with ProcessPoolExecutor(3) as pool:
        got = list(pool.map(_one, [(i, h, s) for i in range(len(every)) for h in HOWS for s in range(seeds)]))
    print(f"The part of the known front's volume that was reached, medians over {seeds} seeds: half way / at the end (the worst seed)")
    for i, c in enumerate(every):
        print(f"{c.name:26s}", end="")
        for h in HOWS:
            v = np.array([x for j, k, x in got if j == i and k == h])
            print(f"   {h} {100 * np.median(v[:, c.rounds // 2]):5.1f} / {100 * np.median(v[:, -1]):5.1f} ({100 * v[:, -1].min():5.1f})", end="")
        print(f"   {len(range(c.rounds)) * c.batch + c.first} runs")


if __name__ == "__main__":
    main(*map(int, sys.argv[1:]))
