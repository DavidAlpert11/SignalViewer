"""The next parameter sets to run - ONE engine (EV0g) for both entry points: a table's *Suggested runs*
(`/api/sweep/suggest`, `suggest`) and a study's next round (`/api/sweeps/next-runs`, `study next`, the loop:
`next_runs`). Deterministic and explainable (numpy / pandas only); every set carries its kind and why:

    edge     - between a set that holds and a neighbour that does not: where the limit really is
    best     - around the best holding sets: between them and their neighbours (a better one in between?)
    disagree - around sets that hold in some combinations (a study: some tables) but not all
    gaps     - far from every set run so far (the emptiest corners of the space)
    missing  - sets that miss a combination or a result (a study: run in some tables, not in others)
    robust   - the ends of the tolerance of the best sets on each robust parameter

A study adds what it knows and a table does not: its search space (`Space`: bounds, the smallest step, a list
of values, integer, log, the conditions on the inputs) - every proposed set is snapped onto it, and `best` also
steps past the last value tried (up to the bounds), puts the parabola's minimum of the best set on each axis,
and takes the midpoints of the best sets. The study's sets are its ranking's rows (svcore/sweeps_common.rank,
W14), one value of the shared parameters each; a candidate expands to its runs in every table (the table's
scenarios x its local values), each with a stable `run_id`. A study's history keeps the reasons of W15
(refine = best, boundary = edge, gap = missing; start = the first coarse grid): saved files keep their words.
Pending proposals are never proposed again; nothing left at the smallest step -> ``exhausted`` (exit 3).
"""
from __future__ import annotations

import datetime
import hashlib
import itertools
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
import pandas as pd

from svcore import counted, front, ran_before, steer
from svcore import study as studies
from svcore.around import agreed
from svcore.sweep.derived import DerivedError, row_formula
from svcore.sweep.analysis import best_set
from svcore.sweep.evaluate import Prepared
from svcore.sweep.grid import Grid
from svcore.sweeps_common import StudyError, TableData, input_limits, load_tables, rank, together_scale

Point = Tuple[float, ...]
AROUND_SAID = 5                  # the combinations a round near the best goes around that are named; the rest counted
KINDS = ("edge", "best", "disagree", "gaps", "missing", "robust")
# a study's saved reasons (W15) <-> the kinds
REASON = {"best": "refine", "edge": "boundary", "missing": "gap"}


# ------------------------------------------------------------------ a study's search space

def _typed(name: str, p: studies.SearchParam) -> studies.SearchParam:
    """A parameter whose envelope was typed in Columns (`text`: "1:0.01:5", "1, 2", "log 1:100") read as its values or
    its range - the start grid and *near the best* once ignored it and went over 0..1 (the owner, 2026-12-14)."""
    if p.values or p.min is not None or p.max is not None or not str(p.extra.get("text") or "").strip():
        return p
    from svcore import run_pool
    try:
        a = run_pool.axis_of(name, p)
    except run_pool.PoolError:
        return p
    if a.values is None:
        return studies.SearchParam(min=a.lo, max=a.hi, log=a.log, extra=p.extra)
    if a.values.dtype == object:                    # words (a mode, a name): `words_of`
        return p
    vals = [float(v) for v in a.values]
    return studies.SearchParam(min=min(vals), max=max(vals), values=vals, extra=p.extra) if vals else p


def words_of(name: str, p: studies.SearchParam) -> List[Any]:
    """The values of a parameter that holds words (`soft, hard`; `1, 2, auto`) in the order typed; [] for one of numbers.
    A word is known to the search by its place here, and one is as far from the next as from the last."""
    if not str(p.extra.get("text") or "").strip():
        return []
    from svcore import run_pool
    try:
        a = run_pool.axis_of(name, p)
    except run_pool.PoolError:
        return []
    return list(dict.fromkeys(a.values.tolist())) if a.values is not None and a.values.dtype == object else []


REFINE = (8, 10, 5, 4, 2)   # near the best goes down to about an eighth of a typed range's step - the first part that keeps
#                             the typed values themselves on the grid and reads as a person would write it (500 -> 50, not 62)


def _refined(p: studies.SearchParam) -> studies.SearchParam:
    """D2: a typed RANGE with a step (`10:20:90`) as near the best walks it - between its values too, from its first to
    its last. Whole numbers stay whole, unless the user allows fractions (`fractions` on the parameter). A typed list
    (`10, 20, 40`) is searched at those values only, unless the user said *search between them too* (`between` on the
    parameter): then as a range from its least to its largest. A linked parameter and values the study file lists with no
    text are taken as they are: never refined."""
    text = str(p.extra.get("text") or "").strip()
    between = bool(p.extra.get("between"))
    if p.extra.get("link") or not between and ("," in text or ";" in text or text.count(":") != 2):
        return p
    given = p.values
    if given is None and p.step and p.min is not None and p.max is not None and not p.log:     # as the screen writes a range: its bounds and step
        given = [p.min + i * p.step for i in range(int((p.max - p.min) / p.step + 1e-9) + 1)]
    if given is None or len(given) < 2:
        return p
    v = np.sort(np.asarray(given, float))
    step = float(np.min(np.diff(v)))
    whole = bool((v == np.round(v)).all()) and not p.extra.get("fractions")
    fine = next((step / d for d in REFINE if float(step / d).is_integer()), 1.0) if whole else step / 10
    return studies.SearchParam(min=float(v[0]), max=float(v[-1]), step=fine, integer=whole, extra=p.extra)


class Space:
    """The allowed values per shared parameter: bounds, the smallest step (or a list), integer, log scale. refine: near
    the best's (between the values of a typed range, D2); else what was typed (round 1's grid)."""

    def __init__(self, s: studies.Study, names: Sequence[str], tried: np.ndarray, refine: bool = False, linked: Optional[bool] = None):
        self.names = list(names)
        self.params: List[Dict[str, Any]] = []
        self.constraints = [*s.search.constraints, *input_limits(s, self.names)]
        self.links: List[List[int]] = []        # refine (or `linked`): the parameters that move together, value k of each
        if refine if linked is None else linked:
            group: Dict[str, List[int]] = {}
            for k, n in enumerate(self.names):
                link = str((s.search.params.get(n) or studies.SearchParam()).extra.get("link") or "")
                if link:
                    group.setdefault(link, []).append(k)
            self.links = [g for g in group.values() if len(g) > 1]
        for k, n in enumerate(self.names):
            p = _typed(n, s.search.params.get(n) or studies.SearchParam())
            if any(k in g for g in self.links) and not p.values and p.step and p.min is not None and p.max is not None:      # value k of each: a range as its values
                count = int((p.max - p.min) / p.step + 1e-9) + 1
                p = studies.SearchParam(min=p.min, max=p.max, values=[float(v) for v in np.round(p.min + p.step * np.arange(count), 12)], extra=p.extra)
            words = words_of(n, p)
            if words:
                self.params.append({"lo": 0.0, "hi": float(len(words) - 1), "step": 1.0, "values": np.arange(len(words), dtype=float),
                                    "more": np.zeros(0), "int": True, "log": False, "words": words})
                continue
            if refine:
                p = _refined(p)
            col = tried[:, k] if len(tried) else np.array([])
            # W4: what the user agreed to in *Look closer* is inside, whatever was typed (never in round 1's grid)
            more = agreed(s, n) if refine or len(tried) else []
            vals = np.array(sorted({*p.values, *more}), float) if p.values else None
            if vals is not None and any(k in g for g in self.links):       # value k of each: in the order typed, up beside down
                vals = np.array(list(dict.fromkeys([*(p.values or []), *more])), float)
            # a list of values with no bounds is its own range: at 0..1 round 1 of "10, 20" had no set to run (CO-1)
            seen = vals if vals is not None else col
            lo = p.min if p.min is not None else (float(np.nanmin(seen)) if len(seen) else 0.0)
            hi = p.max if p.max is not None else (float(np.nanmax(seen)) if len(seen) else 1.0)
            step = p.step
            if vals is None and not step and p.log and lo > 0:         # a log range with no step: 256 parts of it, each the same ratio
                step = float(lo) * ((float(hi) / float(lo)) ** (1 / 256) - 1)
            elif vals is None and not step:
                u = np.unique(col)
                step = float(np.min(np.diff(u))) / 8 if len(u) > 1 else (hi - lo) / 64 or 1.0
            if p.integer and step:
                step = max(1.0, round(step))
            self.params.append({"lo": float(lo), "hi": float(hi), "step": float(step or 0), "values": vals,
                                "more": np.array(more, float), "int": bool(p.integer), "log": bool(p.log) and lo > 0})

    @property
    def words(self) -> List[bool]:
        return ["words" in p for p in self.params]

    def code(self, k: int, v: Any) -> float:
        """A value of parameter k as the search holds it: the number, or a word's place (nan: not a value of it)."""
        words = self.params[k].get("words")
        if words is None:
            return float(v) if _is_number(v) else np.nan
        return next((float(i) for i, w in enumerate(words) if w == v or str(w) == str(v)), np.nan)

    def value(self, k: int, c: float) -> Any:
        """The other way: the number, or the word."""
        words = self.params[k].get("words")
        return float(c) if words is None else words[int(c)]

    def frame(self, pts: np.ndarray) -> pd.DataFrame:
        """The combinations with their words, as the conditions read them."""
        df = pd.DataFrame(pts, columns=self.names)
        for k, p in enumerate(self.params):
            if "words" in p:
                df[self.names[k]] = np.array([self.value(k, c) if np.isfinite(c) else None for c in pts[:, k]], dtype=object)
        return df

    def snap(self, x: np.ndarray) -> np.ndarray:
        """Each coordinate onto its allowed values (rounded to 12 digits so equal values compare equal)."""
        out = np.array(x, float, copy=True)
        for k, p in enumerate(self.params):
            v = out[..., k]
            if p["values"] is not None:
                idx = np.abs(v[..., None] - p["values"]).argmin(axis=-1)
                v = p["values"][idx]
            else:
                v = np.clip(v, p["lo"], p["hi"])
                if p["step"] > 0:
                    if p["log"]:
                        r = 1 + p["step"] / max(p["lo"], 1e-12)          # the step at the low end, as a ratio
                        v = p["lo"] * r ** np.round(np.log(v / p["lo"]) / np.log(r))
                    else:
                        v = p["lo"] + np.round((v - p["lo"]) / p["step"]) * p["step"]
                    v = np.clip(v, p["lo"], p["hi"])
                if p["int"]:
                    v = np.round(v)
                v = np.where(self._agreed(p, out[..., k]), out[..., k], v)
            out[..., k] = np.round(v, 12)
        return out

    @staticmethod
    def _agreed(p: Dict[str, Any], v: np.ndarray) -> np.ndarray:
        """The values agreed to beside the typed ones: each alone, the range between them is not wider."""
        return np.isclose(v[..., None], p["more"], rtol=1e-9, atol=1e-9).any(axis=-1)

    def norm(self, x: np.ndarray) -> np.ndarray:
        """0..1 per axis (log axes in log), for distances."""
        out = np.array(x, float, copy=True)
        for k, p in enumerate(self.params):
            lo, hi = p["lo"], p["hi"]
            if p["log"]:
                out[..., k] = (np.log(np.maximum(out[..., k], 1e-300)) - np.log(lo)) / max(np.log(hi) - np.log(lo), 1e-12)
            else:
                out[..., k] = (out[..., k] - lo) / max(hi - lo, 1e-12)
        return out

    def mid(self, k: int, a: float, b: float) -> float:
        """Half way between two values of parameter k (in log on a log axis)."""
        if self.params[k]["log"] and a > 0 and b > 0:
            return float(np.sqrt(a * b))
        return (a + b) / 2

    def min_step(self, k: int) -> float:
        p = self.params[k]
        if p["values"] is not None:
            return float(np.min(np.abs(np.diff(p["values"])))) if len(p["values"]) > 1 else 1.0
        return p["step"] or 1e-9

    def allowed(self, pts: np.ndarray) -> np.ndarray:
        """Inside the bounds and meeting the constraints on S itself."""
        ok = np.ones(len(pts), bool)
        for k, p in enumerate(self.params):
            ok &= (pts[:, k] >= p["lo"] - 1e-9) & (pts[:, k] <= p["hi"] + 1e-9) | self._agreed(p, pts[:, k])
        for g in self.links:
            at = [np.abs(pts[:, [k]] - v).argmin(axis=1) for k in g if (v := self.params[k]["values"]) is not None]
            for a in at[1:]:
                ok &= a == at[0]
        if self.constraints and len(pts):
            df = self.frame(pts)
            for c in self.constraints:
                try:
                    ok &= row_formula(df, c) != 0
                except DerivedError as e:
                    raise StudyError(f"Search constraint '{c}': {e}") from None
        return ok

    def inside(self, pts: np.ndarray) -> np.ndarray:
        """D1: the sets that are in the space as they were run - in every range, on every list. One outside says nothing
        of its edge: it is not moved there with its score."""
        ok = np.ones(len(pts), bool)
        for k, p in enumerate(self.params):
            v = pts[:, k]
            with np.errstate(invalid="ignore"):
                ok &= (v >= p["lo"] - 1e-9) & (v <= p["hi"] + 1e-9) | self._agreed(p, v)
            if p["values"] is not None and len(p["values"]):
                ok &= np.abs(np.nan_to_num(v, nan=np.inf)[:, None] - p["values"]).min(axis=1) <= 1e-9 * max(1.0, float(np.abs(p["values"]).max()))
        return ok

    def grid(self, per_axis: Union[int, Sequence[int]]) -> np.ndarray:
        """A grid of `per_axis` values per parameter (one count for all, or one per parameter in `names` order)."""
        counts = [int(per_axis)] * len(self.params) if isinstance(per_axis, (int, np.integer)) else [int(n) for n in per_axis]
        axes = []
        for p, n in zip(self.params, counts):
            if p["values"] is not None:
                idx = np.unique(np.round(np.linspace(0, len(p["values"]) - 1, min(n, len(p["values"])))).astype(int))
                axes.append(p["values"][idx])
            elif p["log"]:
                axes.append(np.geomspace(p["lo"], p["hi"], n))
            else:
                axes.append(np.linspace(p["lo"], p["hi"], n))
        g = self.snap(np.array(list(itertools.product(*axes)), float))
        # more points asked than the range has values (5 over 150:10:180): two of them are one value (it ran twice)
        return g[np.sort(np.unique(g, axis=0, return_index=True)[1])] if len(g) else g


# ------------------------------------------------------------------ run ids, expansion

def run_id(study_name: str, round_no: int, table: str, values: Dict[str, Any]) -> str:
    key = "|".join([study_name, str(round_no), table] + [f"{k}={_fmt(values[k])}" for k in sorted(values)])
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:10]


def _fmt(v: Any) -> str:
    if isinstance(v, (float, np.floating)):
        return repr(round(float(v), 12))
    return str(v)


def _py(v: Any) -> Any:
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.floating):
        return float(v)
    return v


def _own_name(td: TableData, common: str) -> str:
    """The table's own column name for a common name (the reverse of the mapping)."""
    for own, c in td.spec.rename.items():
        if c == common:
            return own
    return common


# ------------------------------------------------------------------ the engine

def propose(g: Grid, holds: np.ndarray, kinds: Sequence[str], budget: int, *, order: Optional[Sequence[int]] = None,
            value: Optional[np.ndarray] = None, partial: Optional[np.ndarray] = None,
            missing: Optional[List[Dict[str, Any]]] = None, focus: Optional[set] = None, rank: Optional[np.ndarray] = None,
            robust: Optional[Dict[str, Dict]] = None, seed: int = 0, split: str = "equal",
            shares: Optional[Dict[str, int]] = None, space: Optional[Space] = None, taken: Sequence[Tuple] = (),
            top: int = 5, anchor: Optional[int] = None, skip: Optional[np.ndarray] = None) -> Dict:
    """The sets of each kind asked for, shared out by `allocate`. g: the sets run so far (one row of parameter
    values each); holds: 0/1 per set; order: the holding sets best first (the goal, the score or the ranking);
    value: per set, smaller is better (the parabola, with a space); partial: 1 where a set holds in some
    combinations only; missing: [{set, tables?}] to run again; focus: the parameter indices that may move;
    space: a study's search space (snapping, bounds, steps past the last value tried); taken: sets already
    proposed (pending) - never again; top: how many of the best sets `best` works around; anchor: the set
    whose values the parameters out of `focus` keep in `gaps` (None: a set at random). skip: the sets nothing is
    proposed around (a study's, outside the range typed now) - run all the same, so never proposed again."""
    params = g.params
    n_sets = len(g.values)
    tried = {tuple(g.values.iloc[s].tolist()) for s in range(n_sets)} | {tuple(t) for t in taken}
    mine: Dict[str, set] = {k: set() for k in list(kinds) + ["*"]}

    def fresh(kind: str, key: Tuple) -> bool:
        """Not run, not pending, not found before. A table: by any kind (what each kind found adds up to what
        is suggested, S16). A study: by this kind - two kinds may find the same set, and its mix gives it to
        the kind first in order, so a long list of one kind never takes a set from another's share."""
        own = mine[kind if space is not None else "*"]
        if key in tried or key in own:
            return False
        own.add(key)
        return True
    pools: Dict[str, List[Dict]] = {k: [] for k in kinds}
    out_of = skip if skip is not None else np.zeros(n_sets, bool)
    order = [s for s in order or [] if not out_of[s]]
    holding = order + [s for s in range(n_sets) if holds[s] and not out_of[s] and s not in set(order)]

    def add(kind: str, base: int, j: int, v, why: Dict) -> None:
        ps = g.params_of(base)
        ps[params[j]] = v
        if space is not None:                       # onto the search space; nowhere new -> nothing
            q = space.snap(np.array([[float(ps[c]) for c in params]]))[0]
            if not space.allowed(q[None, :])[0]:
                return
            ps = {c: float(x) for c, x in zip(params, q)}
            if np.allclose(q, [float(x) for x in g.values.iloc[base].tolist()]):
                return
        key = tuple(ps[c] for c in params)
        if not fresh(kind, key):
            return
        pools[kind].append({"params": ps, "kind": kind, "from": int(base), **why})

    def mid(j: int, a, b) -> Optional[float]:
        va, vb = float(a), float(b)
        if va == vb:
            return None
        if space is not None:
            return space.mid(j, va, vb)
        if va > 0 and vb > 0 and max(va, vb) / min(va, vb) >= 4:          # a log-spaced parameter
            return float(np.sqrt(va * vb))
        return float(np.round((va + vb) / 2, 10))

    def at(s: int, j: int) -> float:
        return float(g.levels[j][g.idx[s, j]])


    def _edge() -> None:
        if space is not None:
            # a study's sets are scattered after a few rounds, not a grid: the midpoints to the nearest sets
            # that fail, in any direction (the three nearest of each holding set, the best first)
            bad = np.flatnonzero((np.asarray(holds) == 0) & ~out_of)
            if not len(bad):
                return
            pts = g.values.to_numpy(dtype=float)
            nrm = space.norm(pts)
            for s in holding:
                dist = np.linalg.norm(nrm[bad] - nrm[s], axis=1)
                for t in bad[np.argsort(dist, kind="stable")[:3]]:
                    q = space.snap(((pts[s] + pts[t]) / 2)[None, :])[0]
                    key = tuple(float(x) for x in q)
                    if np.allclose(q, pts[s]) or np.allclose(q, pts[t]) or not space.allowed(q[None, :])[0] \
                            or not fresh("edge", key):
                        continue
                    pools["edge"].append({"params": dict(zip(params, key)), "kind": "edge", "from": int(s), "to": int(t)})
            return
        for s in holding:
            for t, j, _ in g.line_neighbours(s, focus):
                if not holds[t]:
                    m = mid(j, at(s, j), at(t, j))
                    if m is not None:
                        add("edge", s, j, m, {"param": params[j], "to": int(t)})

    def _best() -> None:
        best = order[:top]
        for s in best:
            nbs = g.line_neighbours(s, focus)
            for j in sorted({j for _, j, _ in nbs} | (set(range(len(params))) if space is not None else set())):
                if not g.numeric[j] or (focus is not None and j not in focus):
                    continue
                if space is not None and value is not None and s == best[0]:
                    v = _vertex_on(g, s, j, value, holds)
                    if v is not None:
                        add("best", s, j, v, {"param": params[j], "vertex": True})
                for side in (-1, 1):
                    t = next((t for t, jj, sd in nbs if jj == j and sd == side), None)
                    if t is not None:
                        m = mid(j, at(s, j), at(t, j))
                        if space is not None and m is not None and abs(m - at(s, j)) < space.min_step(j) * 0.999:
                            m = at(s, j) + side * space.min_step(j)
                    elif space is not None:             # the end of what was tried: as far as the other side
                        other = next((t for t, jj, sd in nbs if jj == j and sd == -side), None)
                        h = abs(at(other, j) - at(s, j)) / 2 if other is not None else space.min_step(j) * 4
                        m = at(s, j) + side * max(h, space.min_step(j))
                    else:
                        m = None
                    if m is not None:
                        add("best", s, j, m, {"param": params[j], "side": side})
        if space is not None:                           # between two of the best
            for a, b in itertools.combinations(best[:4], 2):
                va = np.array([float(x) for x in g.values.iloc[a].tolist()])
                vb = np.array([float(x) for x in g.values.iloc[b].tolist()])
                q = space.snap(((va + vb) / 2)[None, :])[0]
                key = tuple(float(x) for x in q)
                if space.allowed(q[None, :])[0] and fresh("best", key):
                    pools["best"].append({"params": dict(zip(params, key)), "kind": "best", "from": int(a), "pair": int(b)})

    def _disagree() -> None:
        if partial is None:
            return
        for s in np.flatnonzero((np.asarray(partial) == 1) & ~out_of):
            for t, j, _ in g.line_neighbours(int(s), focus):
                m = mid(j, at(int(s), j), at(t, j))
                if m is not None:
                    add("disagree", int(s), j, m, {"param": params[j]})

    def _gaps() -> None:
        if not n_sets:
            return
        rng = np.random.default_rng(seed)
        num = [j for j, nm in enumerate(g.numeric) if nm and len(g.levels[j]) > 1 and (focus is None or j in focus)]
        if num:
            lo = np.array([float(g.levels[j][0]) for j in num]); hi = np.array([float(g.levels[j][-1]) for j in num])
            have = np.vstack([(g.values[params[j]].to_numpy(dtype=float) - lo[k]) / (hi[k] - lo[k]) for k, j in enumerate(num)]).T
            cand = rng.random((max(400, budget * 20), len(num)))
            picked: List[np.ndarray] = []
            for _ in range(budget):
                d = np.min(np.linalg.norm(cand[:, None, :] - (np.vstack([have] + picked) if picked else have)[None, :, :], axis=2), axis=1)
                i = int(np.argmax(d))
                picked.append(cand[i:i + 1])
                vals = lo + cand[i] * (hi - lo)
                base = anchor if anchor is not None else int(rng.integers(n_sets))
                ps = g.params_of(base)
                for k, j in enumerate(num):
                    ps[params[j]] = float(np.round(vals[k], 6))
                if space is not None:
                    q = space.snap(np.array([[float(ps[c]) for c in params]]))[0]
                    if not space.allowed(q[None, :])[0]:
                        continue
                    ps = {c: float(x) for c, x in zip(params, q)}
                key = tuple(ps[c] for c in params)
                if fresh("gaps", key):
                    pools["gaps"].append({"params": ps, "kind": "gaps", "from": base, "distance": float(d[i])})

    def _missing() -> None:
        for m in missing or []:
            s = int(m["set"])
            pools["missing"].append({"params": g.params_of(s), "kind": "missing", "from": s, "set": s,
                                     **({"tables": m["tables"]} if m.get("tables") else {})})

    def _robust() -> None:
        if not robust:
            return
        from svcore.sweep.grid import tolerance_band
        ranked = [int(s) for s in np.argsort(rank) if np.isfinite(rank[s])] if rank is not None else []
        for s in [s for s in ranked or [int(s) for s in np.where(holds == 1)[0]] if not out_of[s]][:5]:
            for name, tol in robust.items():
                if name not in params:
                    continue
                j = params.index(name)
                if not g.numeric[j] or (focus is not None and j not in focus):
                    continue
                cur = at(s, j)
                for v in tolerance_band(g, j, s, tol):
                    if abs(v - cur) > 1e-12:
                        add("robust", s, j, float(np.round(v, 10)), {"param": name})

    for kind in kinds:                              # in the order asked: an earlier kind keeps a set two would find
        {"edge": _edge, "best": _best, "disagree": _disagree, "gaps": _gaps, "missing": _missing, "robust": _robust}[kind]()
    # the budget shared in turns: one set of each kind, then a second of each... - a kind that has
    # no more leaves its turn to the others; with a small budget the first kinds asked get the one.
    # A study's mix (a space) takes each kind's share in the order asked, then fills from the others in order.
    cap = allocate({k: len(pools[k]) for k in kinds}, list(kinds), budget, split, shares)
    out: List[Dict] = []
    used: set = set()
    pos = {k: 0 for k in kinds}

    def take(kind: str) -> bool:
        while pos[kind] < len(pools[kind]):
            x = pools[kind][pos[kind]]
            pos[kind] += 1
            key = tuple(x["params"][c] for c in params)
            if key in used:
                continue
            used.add(key)
            out.append(x)
            return True
        return False

    if space is not None:
        for kind in kinds:
            n = 0
            while n < cap[kind] and len(out) < budget and take(kind):
                n += 1
        for kind in kinds:
            while len(out) < budget and take(kind):
                pass
    else:
        n_of = {k: 0 for k in kinds}
        while any(n_of[k] < cap[k] and pos[k] < len(pools[k]) for k in kinds):
            for kind in kinds:
                if n_of[kind] < cap[kind] and take(kind):
                    n_of[kind] += 1
    got = {k: sum(1 for x in out if x["kind"] == k) for k in pools}
    return {"suggestions": out, "available": {k: len(v) for k, v in pools.items()}, "taken": got, "budget": budget, "split": split}


def _vertex_on(g: Grid, s: int, j: int, value: np.ndarray, holds: np.ndarray) -> Optional[float]:
    """The parabola's minimum through set s and its holding neighbours on parameter j's line."""
    r = g.idx[s].tolist()
    line = [t for t in range(len(g.values)) if g.idx[t].tolist()[:j] + g.idx[t].tolist()[j + 1:] == r[:j] + r[j + 1:]]
    xs = np.array([float(g.levels[j][g.idx[t, j]]) for t in line])
    return _vertex(float(g.levels[j][g.idx[s, j]]), xs[:, None], value[line], holds[line].astype(bool), 0)


def suggest(p: Prepared, holds: np.ndarray, goal: Optional[np.ndarray], maximize: bool, partial: np.ndarray,
            kinds: List[str], budget: int = 40, seed: int = 0, focus: Optional[List[str]] = None,
            score: Optional[np.ndarray] = None, rank: Optional[np.ndarray] = None,
            robust: Optional[Dict[str, Dict]] = None, split: str = "equal",
            shares: Optional[Dict[str, int]] = None, study: Optional[studies.Study] = None,
            rename: Optional[Dict[str, str]] = None) -> Dict:
    """A table's Suggested runs (`/api/sweep/suggest`). How the budget is shared (`split`, owner 2026-11-02):
    equal - in turns; proportional - by how many each kind has; manual - `shares` sets each kind's number.
    focus: the parameters to explore (S06) - only they move, the others stay at the set's values (gaps: at the
    best set's); None: all. score (two objectives or more) picks the best sets instead of the goal.
    study (SR9, the owner 2026-12-15): the table is a study's - its envelope (`Space`, through `rename`: the table's
    column -> the study's name) keeps every suggestion on the allowed values, and a table of sets spread over the
    envelope (no two on one line) still gets the edge and near the best: without it every kind found 0 there."""
    g = Grid(p)
    space, skip = None, None
    if study is not None and p.params and all(g.numeric):
        names = [(rename or {}).get(c, c) for c in p.params]
        pts = g.values.to_numpy(dtype=float)
        space = Space(study, names, pts)                 # (SR9: on the values typed - only a round near the best goes between)
        skip = ~space.inside(pts)
    only = None if focus is None else {p.params.index(c) for c in focus if c in p.params}
    order: List[int] = []
    if score is not None:                                   # several objectives: the weighted score
        val = np.nan_to_num(score, nan=-np.inf)
        order = [int(s) for s in np.argsort(-val, kind="stable") if holds[s] and np.isfinite(val[s])]
    elif goal is not None:
        order = [int(s) for s in np.argsort(-goal if maximize else goal, kind="stable") if holds[s] and np.isfinite(goal[s])]
    anchor = None if only is None or rank is None else best_set(rank, holds)
    missing = []
    if "missing" in kinds:
        incomplete = np.where(p.covered < p.n_combos)[0]
        failed = np.zeros(p.n_sets, bool)
        if p.outputs:
            bad = p.df[p.outputs].isna().any(axis=1).to_numpy()
            failed[np.unique(p.set_id[bad])] = True
        missing = [{"set": int(s)} for s in sorted(set(incomplete.tolist()) | set(np.where(failed)[0].tolist()))
                   if skip is None or not skip[s]]
    value = None
    if space is not None and score is None and goal is not None:            # smaller is better, for the parabola
        value = np.where(np.isfinite(goal), -goal if maximize else goal, np.inf)
    return propose(g, holds, kinds, budget, order=order, value=value, partial=partial, missing=missing, focus=only,
                   rank=rank, robust=robust, seed=seed, split=split, shares=shares, anchor=anchor, space=space, skip=skip)


# ------------------------------------------------------------------ a study's next round

def _is_number(v: Any) -> bool:
    try:
        return bool(np.isfinite(float(v)))
    except (TypeError, ValueError):
        return False


EXPLORE = 0.15                 # the part of a round that goes far from everything tried; more of it while the rounds bring nothing better
MOST_EXPLORE = 0.5


@dataclass
class Known:
    """What a study's runs so far say, as the choice of the next ones reads it (`known_of`)."""
    space: Space
    rows: List[Dict[str, Any]]               # the ranking's rows that are in the space, in its order
    runs: steer.Runs
    limits: List[Dict[str, Any]]
    ranking: Dict[str, Any]
    idle: int = 0                            # the last rounds that brought nothing better (nothing nearer to the limits)

    def front(self) -> Optional[Dict[str, Any]]:
        """Of several goals that are not one score: the front, and when it last grew (front.growth)."""
        return None if self.runs.goals is None else front.growth(self.runs.goals, self.runs.holds, _rounds(self.rows))


def _rounds(rows: Sequence[Dict[str, Any]]) -> np.ndarray:
    return np.array([r["away"]["round"] for r in rows], int)


def _idle(runs: steer.Runs, rounds: np.ndarray) -> int:
    """How many of the last rounds in a row brought nothing better."""
    if not len(rounds):
        return 0
    along = None if runs.goals is None else front.growth(runs.goals, runs.holds, rounds)
    if along is not None:                                    # several goals: nothing better is a front that did not grow
        return int((np.unique(rounds) > along["grew"]).sum())
    best = steer.order_of(runs)[0]
    near = steer.closeness(runs)
    as_good = runs.holds & (runs.goal <= runs.goal[best]) if runs.holds[best] else near <= near[best] * 1.01
    first = rounds[as_good].min() if as_good.any() else rounds.min()
    return int((np.unique(rounds) > first).sum())


def known_of(s: studies.Study, names: Sequence[str], frames: Optional[Dict[str, pd.DataFrame]] = None, refine: bool = True,
             ranking: Optional[Dict[str, Any]] = None) -> Known:
    """The study's runs against its limits and its goal (svcore/steer.py): near the best, the genetic algorithm and an outside
    optimizer all learn from this one. ranking: the detailed ranking, when it was worked out already."""
    ranking = ranking or rank(s, frames, asked=False, detail=True)      # (rule V: a scenario added since is completed beside this round)
    rows = ranking["rows"]
    code = Space(s, names, np.zeros((0, len(names))), refine=refine, linked=True)
    pts = np.array([[code.code(k, r["values"].get(c)) for k, c in enumerate(names)] for r in rows], float).reshape(-1, len(names))
    # D1: a set outside the range typed now (or off the list) stays where it was run, and out of this: moved to the edge
    # with its score, the round went around a value nobody measured
    ins = Space(s, names, pts, refine=refine, linked=True).inside(pts)
    rows, pts = [r for r, x in zip(rows, ins) if x], np.round(pts[ins], 12)
    scale = np.array([x["scale"] for x in ranking["limits"]], float)
    away = [r["away"] for r in rows]
    margins = np.array([a["margins"] for a in away], float).reshape(len(rows), len(scale)) / scale
    goals = np.array([a["goals"] for a in away], float).reshape(len(rows), -1 if rows else len(ranking["tables"]))
    several = None                                            # (several systems: by the weighted sum, whatever the front of their goals)
    if goals.shape[1] > len(ranking["tables"]):               # the whole front of one table's goals: the weights only choose the star
        several, goal = goals, np.array([a["scores"][0] for a in away], float)
    elif ranking["mode"] == "pareto" and len(rows):             # several goals: each on its own spread, weighted as the ranking weighs them
        w = np.array([float(s.combine.weights.get(t["id"], 1.0)) for t in ranking["tables"]])
        held = np.array([r["feasible"] for r in ranking["rows"]], bool)            # (as the ranking weighs them: over all that hold)
        every = np.array([r["away"]["goals"] for r in ranking["rows"]], float).reshape(len(held), goals.shape[1])
        goals = goals / together_scale(every[held] if held.sum() > 1 else every)
        goal = (goals * w).sum(axis=1) / max(float(w.sum()), 1e-12)
    else:
        goal = goals.max(axis=1) if len(rows) else np.zeros(0)
    runs = steer.Runs(pts, margins, goal, np.array([r["feasible"] for r in rows], bool), np.array([a["failed"] for a in away], bool), several)
    return Known(Space(s, names, pts, refine=refine, linked=True), rows, runs, ranking["limits"], ranking,
                 _idle(runs, _rounds(rows)))


def explore_of(s: studies.Study, kn: Known) -> float:
    """The part of the round that looks elsewhere: the study's own (`next.explore`), else EXPLORE - and more with every round
    that brought nothing better, so that one area does not hold the search."""
    share = s.next.extra.get("explore")
    if isinstance(share, (int, float)):
        return min(1.0, max(0.0, float(share)))
    return min(MOST_EXPLORE, EXPLORE * (1 + max(0, kn.idle - 1) / 2))


def next_runs(s: studies.Study, frames: Optional[Dict[str, pd.DataFrame]] = None, write: bool = False,
              round_no: Optional[int] = None, held: bool = False, elsewhere: bool = False) -> Dict[str, Any]:
    """The /api/sweeps/next-runs shape (tests/fixtures/sweeps/next_runs.json): *near the best*, by the limits and the goal
    together (svcore/steer.py, SWP-1). write=True: the round's files
    in `next.folder`, the proposals appended to the study's history, the study saved (as `study next`).
    K7: a set that came back in a round not counted is taken - its place is not chosen again, its result not used - so the round
    goes on to the next places. elsewhere (SWP-2): the round that checks that no other place is better (steer.choose). held: those it would have chosen are at the end all the same, for the caller to say (loop.py)."""
    tds = load_tables(s, frames)
    S = tds[0].shared
    kn = known_of(s, S, frames)
    rows, space, pts = kn.rows, kn.space, kn.runs.x
    k = round_no if round_no is not None else (max((r.round for r in s.history), default=0) + 1)

    def key_of(values: Dict[str, Any], td: TableData) -> Point:
        got = [(space.code(j, values.get(_own_name(td, c), values.get(c)))) for j, c in enumerate(S)]
        return tuple(round(x, 12) for x in got)
    pend = s.pending()
    pend_pts = {key_of(p.values, td) for p in pend for td in tds if td.spec.id == p.table}
    ran = {} if ran_before.again_on() else ran_before.sent(s)
    ran_pts = {q for (table, v) in ran for td in tds if td.spec.id == table for q in [key_of(dict(v), td)] if np.isfinite(q).all()}
    want = max(1, int(s.next.batch))
    chosen: List[Dict[str, Any]] = []                    # {key, reason, note, tables, why}
    bases: Dict[int, None] = {}                          # W4: the combinations it goes around, to be said

    if not len(pts):
        per = max(2, int(np.ceil(want ** (1 / max(len(S), 1)))))
        g0 = space.grid(per)
        for x in g0[space.allowed(g0)]:
            key = tuple(round(float(v), 12) for v in x)
            if key not in pend_pts | ran_pts and len(chosen) < want:
                chosen.append({"key": key, "reason": "start", "note": "a coarse grid to start from", "tables": []})
    else:
        # a combination run in some tables only: completed first, up to its share of the round (`next.mix.gap`)
        mix = s.next.mix or {"refine": 0.5, "boundary": 0.3, "gap": 0.2}
        tot = sum(max(0.0, float(v)) for v in mix.values()) or 1.0
        short = [i for i, r in enumerate(rows) if 0 < sum(p["status"] == "not_run" for p in r["tables"]) < len(tds) and tuple(pts[i]) not in pend_pts]
        gaps = [{"key": tuple(float(x) for x in pts[i]), "reason": "gap", "tables": [p["table"] for p in rows[i]["tables"] if p["status"] == "not_run"],
                 "note": "run in " + ", ".join(p["table"] for p in rows[i]["tables"] if p["status"] != "not_run")
                 + " but not in " + ", ".join(p["table"] for p in rows[i]["tables"] if p["status"] == "not_run")} for i in short]
        first = gaps[:max(0, int(round(want * max(0.0, float(mix.get("gap", 0))) / tot)))]
        engine = steer.Steer(space, space.words, kn.runs, seed=k)
        explore = explore_of(s, kn)
        # more than asked when some of them came back in a round not counted: those are said, and others take their place
        got = engine.choose(want - len(first), pend_pts | ran_pts, explore=explore, elsewhere=elsewhere)
        chosen = [*first, *(_said(p, kn, S) for p in got)]
        chosen += gaps[len(first):len(first) + want - len(chosen)]
        if held and ran_pts:
            again = steer.Steer(space, space.words, kn.runs, seed=k).choose(want, pend_pts, explore=explore)
            have = {c["key"] for c in chosen}
            chosen += [_said(p, kn, S) for p in again if p.x in ran_pts and p.x not in have]
        bases.update(dict.fromkeys(p.base for p in got if p.kind != "explore" and p.base >= 0))
        # (while some meet the limits only those are the best; none does: the nearest ones)
        good = [i for i in engine.order if kn.runs.holds[i]] if engine.any else engine.order
        bases.update(dict.fromkeys(good[:min(AROUND_SAID, len(got))] if bases else []))

    # the runs: each candidate in each table (a gap only in the tables that miss it), in the table's scenarios as the
    # study's `next.scenarios` says (svcore/scenarios.py: every scenario unless chosen or sampled)
    from svcore import scenarios
    st = scenarios.settings(s)
    plans = scenarios.plan(s, frames, tds=tds)
    per_table = {td.spec.id: scenarios.runs_of(plans[td.spec.id], st, len(chosen), k) for td in tds}
    runs: List[Dict[str, Any]] = []
    for i, x in enumerate(chosen):
        x["values"] = {c: space.value(j, v) for j, (c, v) in enumerate(zip(S, x["key"]))}
        for td in tds:
            if x["reason"] == "gap" and td.spec.id not in x["tables"]:
                continue
            base = {_own_name(td, c): v for c, v in x["values"].items()}
            for combo in per_table[td.spec.id][i]:
                vals = dict(base)
                for c, v in combo.items():
                    vals[_own_name(td, str(c))] = _py(v)
                runs.append({"run_id": run_id(s.name, k, td.spec.id, vals), "table": td.spec.id, "round": k,
                             "reason": x["reason"], "values": vals, **({"why": x["why"]} if x.get("why") else {})})
    runs = list({r["run_id"]: r for r in reversed(runs)}.values())[::-1]         # (its files and its counts too)
    folder = s.next.folder.replace("{{round}}", str(k))
    out = {
        "study": s.name, "round": k, "written": False, "folder": folder, "files": [],
        "candidates": [{w: x[w] for w in ("values", "reason", "note", "why") if w in x} for x in chosen],
        "runs": runs,
        "counts": {"candidates": len(chosen), "runs": len(runs),
                   **{r: sum(1 for c in chosen if c["reason"] == r) for r in ("refine", "boundary", "gap", "limits", "explore")}},
        "pending": len(pend), "exhausted": not chosen,
        "around": {"mode": "several", "of": [{"values": rows[i]["values"], "rank": rows[i]["rank"]}
                                             for i in sorted(bases, key=lambda i: rows[i]["rank"] or 1 << 30)[:AROUND_SAID]], "more": max(0, len(bases) - AROUND_SAID)},
    }
    if write and chosen:
        out["files"] = write_round(s, tds, out)
        out["written"] = True
    return out


EDGE = 0.35                    # a limit expected within so much of its scale is an edge


def _said(p: steer.Pick, kn: Known, names: Sequence[str]) -> Dict[str, Any]:
    """Why this combination, in words (the study's history and the panel show it) and as numbers (`why`, the page's own
    words in both languages). kind: limits / best / edge / explore; limit: the one it is about; now, expected: that limit's
    distance (its own units, + broken) of the combination it is compared with, and what is expected here."""
    full, scale = np.array(p.margins, float), [x["scale"] for x in kn.limits]
    base = kn.rows[p.base] if p.base >= 0 else None
    why: Dict[str, Any] = {"kind": p.kind, "chance": round(p.chance, 3)}
    if base is not None:
        why["from"] = base["values"]
        now = np.array(base["away"]["margins"], float) / np.array(scale) if scale else np.zeros(0)
        moved = [(abs(p.x[j] - kn.runs.x[p.base][j]) / max(1e-12, kn.space.params[j]["hi"] - kn.space.params[j]["lo"]), j) for j in range(len(names))]
        why["moves"] = [names[j] for d, j in sorted(moved, reverse=True) if d > 1e-9][:3]
    else:
        now = np.full(len(scale), np.nan)
    if p.goal is not None and kn.ranking["mode"] != "pareto":
        why["goal"] = float(p.goal if kn.ranking["tables"][0]["sense"] == "min" else -p.goal)
    if p.kind == "best" and np.isfinite(full).any() and np.nanmax(full) > -EDGE:
        why["kind"] = "edge"
    j = -1
    if why["kind"] == "limits" and np.isfinite(now).any():
        j = int(np.nanargmax(now))
    elif why["kind"] == "edge":
        j = int(np.nanargmax(full))
    if j >= 0:
        why["limit"] = kn.limits[j]["limit"]
        if len(kn.ranking["tables"]) > 1:
            why["table"] = kn.limits[j]["table"]
        if np.isfinite(now[j]):
            why["now"] = float(now[j] * scale[j])
        if np.isfinite(full[j]):
            why["expected"] = float(full[j] * scale[j])
    reason = {"limits": "limits", "best": "refine", "edge": "boundary", "explore": "explore"}[why["kind"]]
    return {"key": p.x, "reason": reason, "note": note_of(why), "tables": [], "why": why}


def note_of(why: Dict[str, Any]) -> str:
    kind, limit = why["kind"], why.get("limit", "")

    def by(v: float) -> str:
        return f"{abs(v):.3g} " + ("over" if v > 0 else "inside")
    if kind == "explore":
        return "far from every combination tried: is there something better here?"
    if kind == "limits":
        at = f"{limit}: {by(why['now'])} in the closest so far" + (f", {by(why['expected'])} expected here" if "expected" in why else "") if "now" in why else "the limits"
        return f"towards the limits ({at})"
    if kind == "edge":
        return f"at the edge of a limit, where the best often is ({limit}" + (f": {by(why['expected'])} expected)" if "expected" in why else ")")
    moves = ", ".join(why.get("moves", []))
    return "a better value is expected here" + (f" ({moves} moved from the best)" if moves else "")


# ------------------------------------------------------------------ the kinds' budget

def allocate(available: Dict[str, int], kinds: List[str], budget: int, split: str = "equal",
             shares: Optional[Dict[str, int]] = None) -> Dict[str, int]:
    """How many sets of each kind: equal - in turns (a kind with no more leaves its turn to the
    others; with a small budget the first kinds asked get one); proportional - by what each kind
    has (largest remainders), what one cannot fill going to the others in turns; manual - the
    numbers given, each at most what that kind has, together at most the budget."""
    n = {k: 0 for k in kinds}
    if split == "manual":
        left = budget
        for k in kinds:
            n[k] = max(0, min(int((shares or {}).get(k, 0)), available[k], left))
            left -= n[k]
        return n
    if split == "proportional":
        total = sum(available[k] for k in kinds)
        if total:
            want = {k: budget * available[k] / total for k in kinds}
            # at least one of every kind that found any (while the budget lasts)
            n = {k: min(available[k], max(int(want[k]), 1 if available[k] and budget >= len(kinds) else 0)) for k in kinds}
            while sum(n.values()) > budget:
                k = max(kinds, key=lambda x: n[x])
                n[k] -= 1
            for k in sorted(kinds, key=lambda k: -(want[k] - int(want[k]))):
                if sum(n.values()) < budget and n[k] < available[k]:
                    n[k] += 1
    while sum(n.values()) < budget and any(n[k] < available[k] for k in kinds):
        for k in kinds:
            if n[k] < available[k] and sum(n.values()) < budget:
                n[k] += 1
    return n


def _vertex(x0: float, line_pts: np.ndarray, line_score: np.ndarray, line_ok: np.ndarray, k: int) -> Optional[float]:
    """Where the parabola through the best value and its feasible neighbours on one axis has its minimum."""
    xs = line_pts[:, k]
    left = np.flatnonzero((xs < x0) & line_ok)
    right = np.flatnonzero((xs > x0) & line_ok)
    if not len(left) or not len(right):
        return None
    a = left[np.argmax(xs[left])]
    b = right[np.argmin(xs[right])]
    c = np.flatnonzero(xs == x0)[0]
    x = np.array([xs[a], x0, xs[b]])
    y = np.array([line_score[a], line_score[c], line_score[b]])
    den = (x[0] - x[1]) * (x[0] - x[2]) * (x[1] - x[2])
    A = (x[2] * (y[1] - y[0]) + x[1] * (y[0] - y[2]) + x[0] * (y[2] - y[1])) / den
    B = (x[2] ** 2 * (y[0] - y[1]) + x[1] ** 2 * (y[2] - y[0]) + x[0] ** 2 * (y[1] - y[2])) / den
    if not np.isfinite(A) or A <= 0:
        return None
    return float(np.clip(-B / (2 * A), x[0], x[2]))




# ------------------------------------------------------------------ writing a round

def write_tables(s: studies.Study, k: int, folder: str, runs: List[Dict[str, Any]]) -> List[str]:
    """A round's runs as one file per table in its folder; the files, relative to the study."""
    at = os.path.join(s.folder, folder)
    os.makedirs(at, exist_ok=True)
    files = []
    ext = ".xlsx" if s.next.format == "xlsx" else ".csv"
    for t in s.tables:
        mine = [r for r in runs if r["table"] == t.id]
        if not mine:
            continue
        df = pd.DataFrame([{**r["values"], "run_id": r["run_id"], "reason": r["reason"], "round": k} for r in mine])
        if s.next.columns:
            df = df[[c for c in s.next.columns if c in df.columns]]
        path = os.path.join(at, f"{t.id}{ext}")
        if ext == ".xlsx":
            df.to_excel(path, index=False)
        else:
            df.to_csv(path, index=False, lineterminator="\n")
        files.append(os.path.relpath(path, s.folder).replace(os.sep, "/"))
    return files


def write_round(s: studies.Study, tds: List[TableData], prop: Dict[str, Any]) -> List[str]:
    """One file per table in the round's folder (the table's own input columns + run_id, reason, round), the
    proposals in the study's history (pending), the study saved."""
    k = prop["round"]
    files = write_tables(s, k, prop["folder"], prop["runs"])
    studies.add_round(s, studies.Round(round=k, date=datetime.datetime.now().isoformat(timespec="seconds"), folder=prop["folder"],
                                   proposals=[studies.Proposal(run_id=r["run_id"], table=r["table"], values=r["values"],
                                                               reason=r["reason"], state="pending") for r in prop["runs"]]))
    if s.path:
        studies.save(s)
    return files


def mark_done(s: studies.Study, frames: Optional[Dict[str, pd.DataFrame]] = None) -> Dict[str, int]:
    """Proposals whose run is now in its table (by run_id if the table has that column, else by its values)
    become done. Returns the counts per state."""
    tds = {td.spec.id: td for td in load_tables(s, frames)}
    for r in s.history:
        for p in r.proposals:
            if p.state not in ("pending", "submitted"):
                continue
            td = tds.get(p.table)
            if td is None:
                continue
            df = td.raw.loc[counted.states(td.raw) == "done"]          # a round not counted ran all the same
            if "run_id" in df.columns and (df["run_id"].astype(str) == p.run_id).any():
                p.state = "done"
                continue
            m = np.ones(len(df), bool)
            for c, v in p.values.items():
                col = td.spec.rename.get(c, c)
                if col not in df.columns:
                    m[:] = False
                    break
                m &= np.isclose(pd.to_numeric(df[col], errors="coerce").to_numpy(float), float(v), rtol=0, atol=1e-9) \
                    if isinstance(v, (int, float)) else (df[col].astype(str) == str(v)).to_numpy()
            if m.any():
                p.state = "done"
    counts: Dict[str, int] = {}
    for r in s.history:
        for p in r.proposals:
            counts[p.state] = counts.get(p.state, 0) + 1
    return counts
