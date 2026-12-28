"""The search for the next runs measured on problems with a known answer (SWP-1, item 1): the cases, and a loop that plays a
study's rounds with a function in place of the program. `tools/steer_bench.py` prints the table (this engine, an older one,
random choice); `test_steer_cases.py` keeps the promises. No tuning to a case: a case that does not work is said."""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

from svcore import study as S
from svcore.run_pool import halton, parse_values

Row = Dict[str, Any]


@dataclass
class Case:
    name: str
    params: Dict[str, str]                               # name -> its values as typed in Columns
    run: Callable[[Row], Optional[Dict[str, float]]]     # one run: its results, None when the program fails
    limits: List[str]
    scales: List[float]                                  # what one unit of each limit's violation is worth (to report, never told)
    best: Optional[float]                                # the known best goal (None: nothing meets the limits)
    goal: str = "cost"
    scenarios: Dict[str, List[Any]] = field(default_factory=dict)
    first: int = 20
    batch: int = 10
    rounds: int = 15
    span: float = 1.0                                    # the goal's own scale, for the distance from the best
    note: str = ""


def _hyp(r: Row, at: Dict[str, float]) -> float:
    return math.sqrt(sum((r[k] - v) ** 2 for k, v in at.items()))


def _island(radius: float, first: int, name: str, note: str) -> Case:
    def run(r: Row) -> Dict[str, float]:
        return {"cost": r["x"] + r["y"], "off": _hyp(r, {"x": 83, "y": 71})}
    return Case(name, {"x": "0:1:100", "y": "0:1:100"}, run, [f"off < {radius}"], [30.0], 154 - radius * math.sqrt(2), first=first, span=200, note=note)


def _against() -> Case:
    """A drive to size: fast, cool and light pull against each other; a small pocket meets all three."""
    def run(r: Row) -> Dict[str, float]:
        p, g, m, c, d = r["power"], r["gear"], r["mass"], r["cool"], r["duct"]
        rise = 60 * m / (p * g) * (1 + 0.15 * (g - 3) ** 2)
        temp = 30 + 900 * p ** 1.6 / (4 + 6 * c + 1.5 * m) + 6 * (d - 0.4) ** 2 * 30
        weight = 1000 * (m + 2.2 * p + 1.4 * c + 0.5 * d)
        return {"rise": rise, "temp": temp, "weight": weight, "cost": 3 * p + c + 0.5 * m + 0.8 * d}
    return Case("against", {"power": "0.2:0.05:3", "gear": "1:0.1:6", "mass": "0.5:0.1:8", "cool": "0:0.1:6", "duct": "0:0.05:1"}, run,
                ["rise < 40", "temp < 150", "weight < 5200"], [40.0, 100.0, 2000.0], None, first=25, span=3,
                note="three limits against each other, 5 parameters, units from 1 to 1000")


def _edge() -> Case:
    def run(r: Row) -> Dict[str, float]:
        x, y = r["x"], r["y"]
        return {"cost": (x - 9) ** 2 + (y - 8) ** 2, "load": x + 1.5 * y, "bend": x * y / 4}
    # inside x + 1.5 y <= 12 the nearest point to (9, 8) is on the line, (81 / 3.25) away; the second limit is met there
    return Case("edge", {"x": "0:0.1:10", "y": "0:0.1:10"}, run, ["load <= 12", "bend < 6"], [5.0, 5.0], 81 / 3.25, span=100,
                note="the best lies on a limit's edge")


def _scenarios() -> Case:
    wind = {"calm": (0.0, 0.0), "side": (6.0, -3.0), "gust": (-4.0, 7.0), "tail": (3.0, 5.0)}

    def run(r: Row) -> Dict[str, float]:
        dx, dy = wind[r["wind"]]
        miss = 0.6 * math.hypot(r["x"] - 70 - dx, r["y"] - 25 - dy)
        return {"cost": (100 - r["x"]) + 0.5 * r["y"], "miss": miss, "heat": 20 + 0.02 * (r["x"] - 40 + dx) ** 2}
    return Case("scenarios", {"x": "0:0.5:100", "y": "0:0.5:100"}, run, ["miss < 5.5", "heat < 45"], [20.0, 20.0], None,
                scenarios={"wind": list(wind)}, span=100, note="must hold in four winds, each with a place of its own")


def _ball(d: int) -> Case:
    at = [0.72, 0.31, 0.64, 0.23, 0.55, 0.81, 0.37, 0.68, 0.45, 0.28][:d]
    r0 = {2: 0.08, 5: 0.18, 10: 0.32}[d]
    names = [f"p{i}" for i in range(d)]

    def run(r: Row) -> Dict[str, float]:
        v = np.array([r[n] for n in names])
        q = v - np.array(at)
        return {"cost": float(v.sum()), "err": float((q ** 2).sum()) * 1e4, "skew": float(q[0] - q[-1]) * 10}
    # on the ball the smallest sum is along the diagonal; there q0 = q_last, so the second limit is met
    return Case(f"{d} params", {n: "0:0.01:1" for n in names}, run, [f"err < {1e4 * r0 ** 2}", "skew < 1"], [3000.0, 5.0],
                sum(at) - r0 * math.sqrt(d), first=20, batch=10, rounds=20, span=d, note=f"a ball of radius {r0} in {d} parameters, the best on it")


def _words() -> Case:
    at = {"soft": (20, 80, 9.0), "medium": (75, 30, 1.0), "hard": (50, 50, 14.0)}

    def run(r: Row) -> Dict[str, float]:
        cx, cy, add = at[r["mode"]]
        return {"cost": r["x"] + (0 if r["mode"] == "medium" else -40), "err": _hyp(r, {"x": cx, "y": cy}) + add, "noise": 40 - 0.2 * r["y"]}
    return Case("words", {"mode": "soft, medium, hard", "x": "0:1:100", "y": "0:1:100"}, run, ["err < 7", "noise < 36"], [30.0, 10.0], 69.0, span=100,
                note="only one of three words can meet the limits; the goal alone prefers the others")


def _failed() -> Case:
    def run(r: Row) -> Optional[Dict[str, float]]:
        if r["x"] + 0.4 * r["y"] > 88 or (30 < r["x"] < 45 and r["y"] > 55):
            return None                                   # the program stops with an error there
        return {"cost": 100 - r["x"], "err": _hyp(r, {"x": 66, "y": 48})}
    # the disc's rightmost point by the edge of the region that fails: x + 0.4 y <= 88 and (x-66)^2+(y-48)^2 < 64
    return Case("failed runs", {"x": "0:1:100", "y": "0:1:100"}, run, ["err < 8"], [30.0], None, span=100,
                note="a third of the space gives no result, beside the best")


def _two_valleys() -> Case:
    def run(r: Row) -> Dict[str, float]:
        x, y = r["x"], r["y"]
        near = 2.0 + 0.08 * math.hypot(x - 25, y - 30)               # wide, easy to find, never under 2
        far = 0.30 * math.hypot(x - 85, y - 80)                      # narrow, reaches 0
        return {"cost": x - y, "err": min(near, far)}
    return Case("two valleys", {"x": "0:1:100", "y": "0:1:100"}, run, ["err < 1.2"], [3.0], 5 - 4 * math.sqrt(2), first=16, rounds=20, span=100,
                note="a wide valley that never meets the limit hides a narrow one that does")


def _none() -> Case:
    def run(r: Row) -> Dict[str, float]:
        return {"cost": r["x"] + r["y"], "a": _hyp(r, {"x": 30, "y": 40}), "b": _hyp(r, {"x": 70, "y": 40})}
    return Case("no solution", {"x": "0:1:100", "y": "0:1:100"}, run, ["a < 10", "b < 10"], [30.0, 30.0], None, span=100,
                note="the closest is half way, (50, 40): 10 from each")


def _easy() -> Case:
    def run(r: Row) -> Dict[str, float]:
        x, y, z = r["x"], r["y"], r["z"]
        return {"cost": (x - 6.4) ** 2 + 2 * (y - 3.3) ** 2 + (z - 5.2) ** 2 + 0.3 * x * y / 5, "load": x + y + z}
    return Case("easy", {"x": "0:0.5:10", "y": "0:0.5:10", "z": "0:0.5:10"}, run, ["load < 22"], [5.0], None, span=20, rounds=8,
                note="most of the space meets the limit: what today's engine already does well")


def _rough() -> Case:
    """What a real program gives: noise from its integration step, a jump where a controller saturates."""
    def run(r: Row) -> Dict[str, float]:
        a, b, c = r["a"], r["b"], r["c"]
        shake = math.sin(37.0 * a) * math.cos(29.0 * b + 11.0 * c)
        err = _hyp(r, {"a": 7.5, "b": 2.5, "c": 6.0}) * 10 + 2.0 * shake + (15.0 if a < 4 else 0.0)
        return {"cost": a + b + c + 0.1 * shake, "err": err, "peak": 5 + b * c + 1.5 * shake}
    return Case("rough", {"a": "0:0.1:10", "b": "0:0.1:10", "c": "0:0.1:10"}, run, ["err < 12", "peak < 22"], [40.0, 25.0], None, first=16, span=30,
                note="noise and a jump in the results")


def _yes_no() -> Case:
    def run(r: Row) -> Dict[str, float]:
        return {"cost": r["x"] + r["y"], "stable": 1.0 if _hyp(r, {"x": 70, "y": 65}) < 11 else 0.0}
    return Case("yes / no", {"x": "0:1:100", "y": "0:1:100"}, run, ["stable == 1"], [1.0], 135 - 11 * math.sqrt(2), first=16, span=200,
                note="a limit that says only yes or no: no distance to go by, 4 % of the space")


def _flat() -> Case:
    def run(r: Row) -> Dict[str, float]:
        d = _hyp(r, {"x": 80, "y": 22})
        return {"cost": 100 - r["y"], "miss": min(d, 35.0)}
    return Case("flat far away", {"x": "0:1:100", "y": "0:1:100"}, run, ["miss < 5"], [35.0], 74.0, first=12, span=100,
                note="the result is capped: far away it says nothing of the way")


def _aim() -> Case:
    """The real program it was tried with (a C one, 2026-12-28): a throw that must land near a point in three winds. Two families of
    angles come near; only the low one can meet the limits, and an angle is right only with its mass."""
    def run(r: Row) -> Optional[Dict[str, float]]:
        k, m, w, drag = r["gain"], r["mass"], r["wind"], {"smooth": 0.011, "finned": 0.004}.get(r["mode"], 0.02)
        if k > 8.5:
            return None
        a, x, y, t, dt = math.radians(r["angle"]), 0.0, 0.0, 0.0, 0.01
        vx, vy = 95 * math.cos(a), 95 * math.sin(a)
        while y >= 0 and t < 60:
            rx = vx - w
            v = math.hypot(rx, vy)
            vx += (-drag / m * v * rx - k * 0.05 * w) * dt
            vy += (-9.81 - drag / m * v * vy) * dt
            x, y, t = x + vx * dt, y + vy * dt, t + dt
        return {"miss": abs(x - 560), "energy": abs(k * 0.05 * w) * t * m, "load": m * (3 + k), "cost": m + 0.3 * k + 0.02 * t}
    return Case("aim", {"mode": "blunt, smooth, finned", "angle": "10:1:80", "gain": "0:0.25:10", "mass": "0.5:0.1:9"}, run,
                ["miss < 20", "load < 22", "energy < 14"], [100.0, 15.0, 15.0], None, scenarios={"wind": [-8, 0, 8]}, first=12, rounds=14, span=10,
                note="a word, failed runs, three winds, three limits; a second family of angles that comes near and never meets them")


def _drone() -> Case:
    from svcore.drone_model import simulate

    def run(r: Row) -> Dict[str, float]:
        o = simulate("A", r["Kp"], r["Ki"], r["Kd"], wind=r["wind"])
        return {k: float(v) for k, v in o.items()}
    return Case("drone", {"Kp": "0.5:0.225:5", "Ki": "0:0.1:2", "Kd": "0.05:0.1:2.05"}, run, ["overshoot < 4", "motor_sat < 0.55"], [10.0, 0.3], None,
                goal="settling_time", scenarios={"wind": [0, 3, 6, 10]}, span=2, rounds=10, note="the repository's own drone model, four winds")


# where there is no formula: the best of `known_best`, a long look at everything (test_steer_cases.py looks again)
FOUND: Dict[str, float] = {"against": 1.0, "scenarios": 42.75, "failed runs": 29.0, "easy": 1.4, "drone": 0.676917, "aim": np.float64(5.597), "rough": 13.802662, "words": 70.0}


def cases() -> List[Case]:
    got = [_island(6, 9, "far, 9 runs", "a small area far from the first round"), _island(6, 25, "far, 25 runs", "the same, a bigger first round"),
           _island(3, 16, "far, tiny", "0.3 % of the space meets the limit"),
           _against(), _edge(), _scenarios(), _ball(2), _ball(5), _ball(10), _words(), _failed(), _two_valleys(), _rough(), _yes_no(), _flat(), _aim(), _none(), _easy(), _drone()]
    for c in got:
        c.best = FOUND.get(c.name, c.best)
    return got


# ------------------------------------------------------------------ the answer, by looking everywhere

def violation(c: Case, rows: Sequence[Optional[Row]]) -> float:
    """How far a combination is, over its scenarios: each limit's worst, on the case's own scale, all together (inf: no result)."""
    if any(r is None for r in rows):
        return math.inf
    total = 0.0
    for lim, sc in zip(c.limits, c.scales):
        name, op, x = lim.split()
        sign = 1 if op.startswith("<") else -1             # (yes / no, "== 1": 1 - the value)
        total += (max(0.0, max(sign * (r[name] - float(x)) for r in rows if r is not None)) / sc) ** 2
    return math.sqrt(total)


def meets(c: Case, rows: Sequence[Optional[Row]]) -> bool:
    if any(r is None for r in rows):
        return False
    ok = True
    for lim in c.limits:
        name, op, x = lim.split()
        for r in rows:
            assert r is not None
            v = r[name]
            ok = ok and {"<": v < float(x), "<=": v <= float(x), ">": v > float(x), ">=": v >= float(x), "==": v == float(x)}[op]
    return ok


def scen_of(c: Case) -> List[Row]:
    return [dict(zip(c.scenarios, v)) for v in itertools.product(*c.scenarios.values())] if c.scenarios else [{}]


def known_best(c: Case) -> float:
    """The best over a fine random look and then a walk from the ten best (the cases with no formula for it)."""
    rng = np.random.default_rng(1)
    vals = {k: parse_values(v) for k, v in c.params.items()}
    sc = scen_of(c)

    def score(at: List[int]) -> float:
        rows = [c.run({**{k: vals[k][i] for k, i in zip(vals, at)}, **x}) for x in sc]
        return max(r[c.goal] for r in rows if r is not None) if meets(c, rows) else math.inf
    size = [len(v) for v in vals.values()]
    tried = {tuple(int(rng.integers(n)) for n in size) for _ in range(20000)}
    top = sorted((score(list(t)), t) for t in tried)[:10]
    best = math.inf
    for s0, t in top:
        at, now = list(t), s0
        moved = True
        while moved:
            moved = False
            for steps in itertools.product((-1, 0, 1), repeat=len(at)):
                nxt = [min(n - 1, max(0, a + d)) for a, d, n in zip(at, steps, size)]
                v = score(nxt)
                if v < now - 1e-12:
                    at, now, moved = nxt, v, True
        best = min(best, now)
    return best


# ------------------------------------------------------------------ a study played

def study_of(c: Case, how: str = "near") -> S.Study:
    outs = [x for x in {c.goal, *(lim.split()[0] for lim in c.limits)}]
    return S.from_dict(S.Study, {
        "version": 1, "name": "case", "shared": [{"name": n} for n in c.params],
        "tables": [{"id": "T1", "paths": ["r/*.csv"], "roles": {**{o: "output" for o in outs}, **{x: "scenario" for x in c.scenarios}},
                    "constraints": list(c.limits), "objective": {"expr": c.goal, "sense": "min"}}],
        "search": {"params": {n: {"text": t} for n, t in c.params.items()}},
        "start": {"scenarios": {"T1": dict(c.scenarios)}},
        "next": {"batch": c.batch, "strategy": how}, "launcher": {"submit": ["x"], "submit_mode": "run"}})


def first_round(c: Case, seed: int) -> List[Row]:
    vals = [parse_values(v) for v in c.params.values()]
    out: Dict[tuple, Row] = {}
    for u in halton(6 * c.first, len(vals), 1 + 97 * seed):
        r = tuple(v[min(len(v) - 1, int(x * len(v)))] for v, x in zip(vals, u))
        if len(out) < c.first:
            out.setdefault(r, dict(zip(c.params, r)))
    return list(out.values())


Choose = Callable[[S.Study, Dict[str, pd.DataFrame], int, np.random.Generator], List[Row]]


def by_near(s: S.Study, frames: Dict[str, pd.DataFrame], k: int, rng: np.random.Generator) -> List[Row]:
    from svcore import next_sets
    return [x["values"] for x in next_sets.next_runs(s, frames, round_no=k)["candidates"]]


def by_near_checked(s: S.Study, frames: Dict[str, pd.DataFrame], k: int, rng: np.random.Generator) -> List[Row]:
    from svcore import next_sets
    return [x["values"] for x in next_sets.next_runs(s, frames, round_no=k, elsewhere=True)["candidates"]]


def until_converged(c: Case, seed: int, check: Any, most: int = 40) -> Dict[str, Any]:
    """The loop as the app runs it, to its end (the best the same for two rounds): {rounds, runs, gap, checks}. check: with the
    round that looks elsewhere before *converged* is said (SWP-2)."""
    state: Dict[str, Any] = {"checks": 0, "last": False, "seen": []}

    def choose(s: S.Study, frames: Dict[str, pd.DataFrame], k: int, rng: np.random.Generator) -> List[Row]:
        best = _best_so_far(c, frames["T1"])
        state["seen"].append(best)
        v = state["seen"]
        need = 4 if check == "three" else 3
        same = len(v) >= need and v[-1] is not None and len(set(v[-need:])) == 1
        if same and (check in (False, "three") or check is True and state["last"]):
            return []
        if check in ("promise", "wide"):
            more = next((i for i in range(1, len(v)) if v[-1 - i] != v[-1]), len(v)) - 3        # rounds more than two with the same best
            if same and (more >= 5 or promise_of(s, frames) < 0.002):
                return []
            return (by_near_checked if same and check == "wide" else by_near)(s, frames, k, rng)
        state["last"] = same
        state["checks"] += same
        return (by_near_checked if same else by_near)(s, frames, k, rng)
    p = play(c, choose, seed, rounds=most)
    return {"rounds": len(p.best), "runs": p.runs, "gap": p.gap(c), "checks": state["checks"], "closest": p.closest[-1]}


def promise_of(s: S.Study, frames: Dict[str, pd.DataFrame]) -> float:
    from svcore import next_sets, steer
    kn = next_sets.known_of(s, [p.name for p in s.shared], frames)
    return steer.Steer(kn.space, kn.space.words, kn.runs).promise()


def _best_so_far(c: Case, df: pd.DataFrame) -> Optional[float]:
    best = None
    for _, g in df.groupby(list(c.params), sort=False):
        rows = [None if r["state"] == "failed" else r for r in g.to_dict("records")]
        if meets(c, rows):
            v = max(r[c.goal] for r in rows if r is not None)
            best = v if best is None or v < best else best
    return best


def by_genetic(s: S.Study, frames: Dict[str, pd.DataFrame], k: int, rng: np.random.Generator) -> List[Row]:
    from svcore import genetic, next_sets, sweeps_common
    was = sweeps_common.rank
    sweeps_common.rank = lambda st, fr=None, *a, **kw: was(st, frames, *a, **kw)      # type: ignore[assignment]  # (it reads the files)
    next_sets.rank, near_was = sweeps_common.rank, next_sets.rank
    try:
        return genetic.next_sets(s, k, [p.name for p in s.shared])[0].to_dict("records")
    finally:
        next_sets.rank = near_was
        sweeps_common.rank = was                                                       # type: ignore[assignment]


def by_chance(s: S.Study, frames: Dict[str, pd.DataFrame], k: int, rng: np.random.Generator) -> List[Row]:
    vals = {n: parse_values(str(p.extra["text"])) for n, p in s.search.params.items()}
    done = {tuple(r) for r in frames["T1"][list(vals)].itertuples(index=False, name=None)}
    out: Dict[tuple, Row] = {}
    for _ in range(50 * s.next.batch):
        t = tuple(v[int(rng.integers(len(v)))] for v in vals.values())
        if t not in done and len(out) < s.next.batch:
            out.setdefault(t, dict(zip(vals, t)))
    return list(out.values())


@dataclass
class Played:
    first_valid: Optional[int]            # the round that brought the first combination that meets every limit (1: the first)
    closest: List[float]                  # after each round: how far the closest is (the case's scales)
    best: List[Optional[float]]           # after each round: the best goal of those that meet the limits
    runs: int
    stopped: str = ""                     # why it proposed no more ("" - it went on to the end)
    values: Optional[Row] = None
    reasons: List[str] = field(default_factory=list)

    def gap(self, c: Case, k: int = -1) -> float:
        """How far the best found is from the known best, as a share of the goal's scale (inf: nothing valid)."""
        b = self.best[k] if self.best else None
        return math.inf if b is None or c.best is None else (b - c.best) / c.span


def play(c: Case, choose: Choose, seed: int = 0, how: str = "near", rounds: Optional[int] = None,
         until: Optional[float] = None) -> Played:
    """until: it ends when the best found is so near to the known best."""
    s, rng = study_of(c, how), np.random.default_rng([7, seed])
    names, sc = list(c.params), scen_of(c)
    rows: List[Row] = []
    near, best, first_valid, at = math.inf, None, None, None
    out = Played(None, [], [], 0)
    for k in range(1, (rounds or c.rounds) + 1):
        if k == 1:
            sets = first_round(c, seed)
        else:
            try:
                sets = choose(s, {"T1": pd.DataFrame(rows)}, k, rng)
            except ValueError as e:
                out.stopped = f"error: {e}"[:70]
                break
            if not sets:
                out.stopped = "nothing proposed"
                break
        props = []
        for i, v in enumerate(sets):
            v = {n: v[n] for n in names}
            got = [c.run({**v, **x}) for x in sc]
            for j, (x, r) in enumerate(zip(sc, got)):
                rid = f"{k}_{i}_{j}"
                props.append(S.Proposal(run_id=rid, table="T1", values={**v, **x}, reason="start", state="done"))
                res = r if r is not None else {o: math.nan for o in (c.goal, *(lim.split()[0] for lim in c.limits))}
                rows.append({**v, **x, **res, "run_id": rid, "round": k, "state": "done" if r is not None else "failed"})
            d = violation(c, got)
            if meets(c, got):
                j_ = max(r[c.goal] for r in got if r is not None)
                first_valid = first_valid or k
                if best is None or j_ < best:
                    best, at = j_, v
            if d < near:
                near = d
                at = v if best is None else at
        S.add_round(s, S.Round(round=k, proposals=props))
        out.closest.append(near)
        out.best.append(best)
        if until is not None and best is not None and out.gap(c) <= until:
            out.first_valid = first_valid
            break
    out.first_valid, out.runs, out.values = first_valid, len(rows), at
    return out
