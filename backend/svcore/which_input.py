"""*Which input did it?* - two runs of one study gave different results: run mixtures of the two and see which input carries the gap.

The rule (the architect's measurement): for k inputs that differ, run A and B again, then for each input A with that input
from B, and B with that input from A - 2k+2 runs, in one parallel batch. Share of an input: the mean of its two effects over
the gap. Not explained: 1 - the sum of the shares. Every mixture holds A's seed; seeds that differ are one more input,
*chance*. Linked inputs move together. A and B must first come back as recorded. With a random program A and B run on three
seeds, and a gap under ten scatters between seeds gets no name.

design() is the runs of two sets of values; investigate() runs them through any `execute` (a process here, a plain function
in the tests); plan() / run() / start() / status() / stop() are the study's: the running is svcore/recorded.py's, the answers
are kept on the study (`why_different`). said() is an answer in words, English and Hebrew."""
from __future__ import annotations

import datetime
import hashlib
import json
import math
import os
import re
import shutil
import threading
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from svcore import launcher as L
from svcore import loop, recorded, study_lock, sweeps_common
from svcore import study as studies
from svcore.launch import jobs, pace
from svcore.which_words import GATE, HALF, SEEDS, UPPER, WORDS, number, said

KEY = "why_different"
KEPT = 10                      # answers kept on a study
MOST = 24                      # inputs that differ
CHANCE = "chance"
MOST_SEEDS = 25                # "it would take N runs" is said up to this many repeats of each
TOLERANCE = 0.01               # A again: this part of the gap (or the scatter, or the last digits) from what was recorded
DIGITS, DIGITS_MOST = 1e-12, 0.02   # the last digits of a value may differ by this part of it - never more than this part of the gap
# Measured (GATE, SPREADS, STEADY), 2000 searches of each of 14 and 24 inputs at 5, 10, 15 and 20 % noise, also with 5 % of
# the runs ten times as far off - one culprit, two together, either of two, 0.7 + 0.3: no input named that did not do it. It
# costs answers: 82 % of them are given at 5 % noise, one in four at 10 %, hardly one at 20 %.
NAMED_EXACT, NAMED_RANDOM = 0.1, 0.22  # the least effect that counts: a program that repeats itself / a random one
TOGETHER = 0.3                 # its two effects further apart than this: it depends on the others
SPREADS = 2                    # an effect under this many (upper) scatters is noise
SUSPECT = 0.6                  # an effect this part of the floor is looked at again, on the other seeds
SPARE, FRESH = 3, 4            # seeds tried when one fails; fresh ones for the suspects of a search of many inputs
POOLED, SUSPECTS = 6, 5        # from so many inputs the scatter is read from all mixtures; more suspects than this: cannot tell
POOLED_GATE, POOLED_SUSPECT, POOLED_SPREADS = 3, 0.15, 2.5     # the gap in scatters; a suspect: this part of the gap and so many scatters
POOLED_FLOOR, POOLED_ERRORS, POOLED_OWN, POOLED_APART = 0.22, 5, 3, 4          # named: this part and so many standard errors (of its own too)
STEADY = 0.8                   # a suspect's effect on any seed this far (in floors) from its middle: cannot tell


class WhyError(L.LauncherError):
    """What cannot be asked. `code`, `info`: for the page and an agent."""

    def __init__(self, code: str, **args: Any) -> None:
        super().__init__(ERRORS[code].format(**args))
        self.code, self.info = code, args


ERRORS = {
    "same_run": "The two runs were sent the same values and gave the same {output}: there is no difference to explain.",
    "same_result": "The two runs gave the same {output}: there is no difference to explain. Choose another output.",
    "no_result": "Run {run} has no {output} (empty, or not a number): choose two runs that gave a result, or another output.",
    "unknown_output": "The study has no output '{output}'. It has: {list}.",
    "no_output": "The study's runs give no result to compare: say which column is an output.",
    "too_many": "{count} inputs differ; at most {most} are tried. Link the ones that move together (the same `link` name), so they are one.",
    "no_run": "The study has no run {run}.",
    "two": "Choose two runs.",
    "running": "A search is going on in this study: wait for it, or stop it.",
}


# ------------------------------------------------------------------ the runs of two sets of values

@dataclass
class Input:
    id: str                                  # the program's names, joined
    names: List[str]                         # by the program's names
    label: str                               # by the study's
    a: Dict[str, Any]
    b: Dict[str, Any]
    chance: bool = False

    def said(self) -> Dict[str, Any]:
        return {"id": self.id, "label": self.label, "a": [self.a.get(n) for n in self.names], "b": [self.b.get(n) for n in self.names], "chance": self.chance}


@dataclass
class Design:
    """The values of every run, before any of them. `checks`: A and B again (and on more seeds); `mixtures`: {(input, side): values},
    side a = A with that input from B, b = B with that input from A."""
    a: Dict[str, Any]
    b: Dict[str, Any]
    inputs: List[Input]
    seeds: List[str] = field(default_factory=list)          # the seed columns (program names); none: the program is not random
    checks: List[Tuple[str, int, Dict[str, Any]]] = field(default_factory=list)      # (side, which seed, values); 0: as recorded
    mixtures: Dict[Tuple[str, str], Dict[str, Any]] = field(default_factory=dict)
    others: List[Any] = field(default_factory=list)        # seed values beside A's: the k-th is others[k - 1]

    @property
    def base_b(self) -> Dict[str, Any]:
        """B as the mixtures hold it: at A's seed."""
        return self.mixtures.get((CHANCE, "b"), self.b)

    @property
    def searches(self) -> bool:
        return len(self.inputs) > 1

    @property
    def pooled(self) -> bool:
        """With many inputs the scatter is taken from all the mixtures, and the suspects are judged on fresh seeds."""
        return bool(self.seeds) and len(self.inputs) >= POOLED and not any(x.chance for x in self.inputs)

    def more(self) -> int:
        """The most runs a search may take beyond `count`: said before it starts."""
        if not self.searches:
            return 0
        k = len([x for x in self.inputs if not x.chance])
        if not self.seeds:                  # the named inputs' mixtures once more
            return 2 * k
        return 2 * SPARE + (FRESH * (2 + 2 * min(k, SUSPECTS)) if self.pooled else (SEEDS - 1) * 2 * k)

    def count(self) -> int:
        return len({key(v) for v in [*(c[2] for c in self.checks), *self.mixtures.values()]})


def key(sent: Dict[str, Any]) -> str:
    return json.dumps(sent, sort_keys=True, default=str)


def _same(x: Any, y: Any) -> bool:
    if x is None or y is None:
        return x is None and y is None
    if isinstance(x, (int, float)) and isinstance(y, (int, float)):
        return math.isclose(x, y, rel_tol=1e-9, abs_tol=0.0)
    return str(x) == str(y)


def _swap(base: Dict[str, Any], other: Dict[str, Any], names: Sequence[str]) -> Dict[str, Any]:
    out = dict(base)
    for n in names:
        if other.get(n) is None:
            out.pop(n, None)
        else:
            out[n] = other[n]
    return out


def design(a: Dict[str, Any], b: Dict[str, Any], order: Sequence[str] = (), links: Optional[Dict[str, str]] = None,
           seeds: Sequence[str] = (), pool: Sequence[Any] = (), labels: Optional[Dict[str, str]] = None) -> Design:
    """a, b: what each run was sent; links: {name: group} - the names of a group move together; seeds: the columns that are
    the program's seed; pool: seed values to take the two more from."""
    links, labels = links or {}, labels or {}
    names = list(dict.fromkeys([*(n for n in order if n in a or n in b), *a, *b]))
    differ = [n for n in names if not _same(a.get(n), b.get(n))]
    groups: Dict[str, List[str]] = {}
    for n in differ:
        g = CHANCE if n in seeds else f"link:{links[n]}" if links.get(n) else n
        groups.setdefault(g, []).append(n)
    inputs = [Input(CHANCE if g == CHANCE else "+".join(ns), ns, CHANCE if g == CHANCE else " + ".join(labels.get(n, n) for n in ns),
                    {n: a.get(n) for n in ns}, {n: b.get(n) for n in ns}, g == CHANCE) for g, ns in groups.items()]
    if len(inputs) > MOST:
        raise WhyError("too_many", count=len(inputs), most=MOST)
    d = Design(dict(a), dict(b), inputs, list(seeds))
    if not inputs or len(inputs) == 1 and inputs[0].chance:          # nothing differs, or only the seed: there is nothing to run
        return d
    d.checks = [("a", 0, dict(a)), ("b", 0, dict(b))]
    if seeds:
        wanted = SEEDS - 1 + SPARE + FRESH
        more = [v for v in pool if not any(_same(v, x.get(seeds[0])) for x in (a, b))][:wanted]
        top = max((v for v in [*pool, a.get(seeds[0]), b.get(seeds[0])] if isinstance(v, (int, float))), default=0)
        d.others = more + [int(top) + 1 + i for i in range(wanted - len(more))]
        d.checks += [(side, i + 1, {**x, seeds[0]: v}) for side, x in (("a", a), ("b", b)) for i, v in enumerate(d.others[:SEEDS - 1])]
    if not d.searches:                  # one input differs: A and B again check it, no mixture
        return d
    chance = next((i for i in inputs if i.chance), None)
    if chance:
        d.mixtures[(CHANCE, "a")] = _swap(a, b, chance.names)
        d.mixtures[(CHANCE, "b")] = _swap(b, a, chance.names)
    base = d.base_b
    for i in inputs:
        if not i.chance:
            d.mixtures[(i.id, "a")] = _swap(a, b, i.names)
            d.mixtures[(i.id, "b")] = _swap(base, a, i.names)
    return d


# ------------------------------------------------------------------ the answer

def _agrees(a: Optional[float], b: Optional[float], apart: float) -> bool:
    """Both ends say the same (one that gave nothing says nothing against)."""
    return a is None or b is None or min(a, b) >= HALF or (a * b >= 0 and abs(a - b) <= apart)


def floor_of(noise: float, random: bool) -> float:
    """The least effect that counts, as a part of the gap; noise: the scatter between seeds, as a part of the gap."""
    return max(NAMED_RANDOM, SPREADS * UPPER * noise) if random else NAMED_EXACT


def answer(ids: Sequence[str], gap: float, effects: Dict[str, Tuple[Optional[float], Optional[float]]], sigma: float = 0.0,
           random: bool = False, floor: Optional[float] = None) -> Dict[str, Any]:
    """effects: {input: (what it did from A's side, from B's)}, None: that mixture gave nothing. {verdict, shares, unexplained,
    named, sides, floor}; shares and effects are parts of the gap. verdict: one | part (both ends agree) | oneside (the other
    end gave nothing) | several | together (only with others) | either (each is enough alone) | cancel | none."""
    noise = sigma / abs(gap) if random else 0.0
    if floor is None:
        floor, apart = floor_of(noise, random), max(TOGETHER, 2 * SPREADS * noise)
    else:
        apart = max(TOGETHER, POOLED_APART * noise)
    shares: List[Dict[str, Any]] = []
    for i in ids:
        a, b = (None if x is None else x / gap for x in effects[i])
        e = [x for x in (a, b) if x is not None]
        shares.append({"input": i, "share": sum(e) / len(e) if e else None, "from_a": a, "from_b": b})
    shares.sort(key=lambda x: -2.0 if x["share"] is None else abs(x["share"]), reverse=True)
    known = [x["share"] for x in shares if x["share"] is not None]
    unexplained = 1 - sum(known) if known else 1.0
    touched = [x for x in shares if any(v is not None and abs(v) >= floor for v in (x["from_a"], x["from_b"]))]
    sides = [x for x in touched if not _agrees(x["from_a"], x["from_b"], apart)]
    alone = [x for x in sides if x["from_a"] >= HALF and x["from_b"] < HALF]
    named = touched
    if not touched:          # no one of two or three did anything alone, and yet they differ: it takes them together
        whole = len(shares) <= 3 and all(x["from_a"] is not None and x["from_b"] is not None for x in shares)
        verdict, named = ("together", shares) if whole else ("none", [])
    elif sides:
        verdict, named = ("either", alone) if len(alone) > 1 and len(alone) == len(sides) else ("together", touched)
    else:
        up = [x for x in touched if x["share"] > 0]
        if up and -sum(x["share"] for x in touched if x["share"] < 0) >= 1:
            verdict = "cancel"
        else:
            named = up
            if not up:
                verdict = "none"
            elif len(up) > 1:
                verdict = "together" if sum(x["share"] for x in up) > 1 + floor else "several"
            elif up[0]["from_a"] is None or up[0]["from_b"] is None:
                verdict = "oneside"
            else:
                verdict = "one" if min(up[0]["from_a"], up[0]["from_b"]) >= HALF else "part"
    # the sum of k noisy shares is far noisier than one of them: the answer says how far
    return {"verdict": verdict, "shares": shares, "unexplained": unexplained, "named": [x["input"] for x in named], "floor": floor,
            "sides": [x["input"] for x in sides], "unexplained_noise": noise * math.sqrt(len(ids) * (len(ids) + 1) / 2)}


def scatter(a: Sequence[float], b: Sequence[float]) -> Optional[float]:
    """The pooled standard deviation between seeds."""
    n = len(a) + len(b) - 2
    if len(a) < 2 or len(b) < 2:
        return None
    return math.sqrt(sum(float(np.sum((np.asarray(x) - np.mean(x)) ** 2)) for x in (a, b)) / n)


@dataclass
class Got:
    """What one run gave."""
    value: Optional[float] = None
    why: str = ""                               # why it gave none


Execute = Callable[[List[Dict[str, Any]]], List[Got]]


class Stopped(Exception):
    pass


def investigate(d: Design, execute: Execute, recorded_a: Optional[float], recorded_b: Optional[float]) -> Dict[str, Any]:
    """{state: done | changed | cannot_tell | failed | same | only | alike, answer, gap, sigma, tolerance, ran, failed, needs}.
    recorded_*: what each gave when it was first run."""
    out: Dict[str, Any] = {"state": "done", "answer": None, "gap": None, "sigma": None, "ran": 0, "failed": []}
    if recorded_a is not None and recorded_b is not None:
        out["gap"] = recorded_b - recorded_a
    if not d.checks:
        return {**out, "state": "only" if d.inputs else "alike"}
    got: Dict[str, Got] = {}

    def batch(wanted: Sequence[Dict[str, Any]]) -> None:
        new = list({key(v): v for v in wanted if key(v) not in got}.values())
        if new:
            for v, g in zip(new, execute(new)):
                got[key(v)] = g
        out["ran"] = len(got)

    batch([c[2] for c in d.checks])
    again: Dict[str, float] = {}
    for side, k, v in d.checks:
        g = got[key(v)]
        if k == 0:
            if g.value is None:
                return {**out, "state": "failed", "run": side, "why": g.why}
            again[side] = g.value
    seeds = _seeds(d, got)
    k = SEEDS
    while d.seeds and len(seeds) < SEEDS and k < SEEDS + SPARE:          # a seed that fails: another, until three gave both
        batch([_at(d, d.a, k), _at(d, d.b, k)])
        seeds = _seeds(d, got, range(1, k + 1))
        k += 1
    ya, yb = again["a"], again["b"]
    was = {"a": recorded_a, "b": recorded_b}
    gap = (recorded_b if recorded_b is not None else yb) - (recorded_a if recorded_a is not None else ya)
    sigma = (scatter([x for x, _y in seeds.values()], [y for _x, y in seeds.values()]) if len(seeds) >= SEEDS else None) if d.seeds else 0.0
    tol = max(TOLERANCE * abs(gap), min(DIGITS * max(abs(ya), abs(yb)), DIGITS_MOST * abs(gap)), 3 * (sigma or 0.0))
    out.update(gap=yb - ya, sigma=sigma, tolerance=tol, again={"a": ya, "b": yb})
    for side in "ab":
        w = was[side]
        if w is not None and abs(again[side] - w) > tol:
            return {**out, "state": "changed", "run": side, "was": w, "now": again[side]}
    gap = yb - ya
    if _same(ya, yb):
        return {**out, "state": "same"}
    out["exact"] = all(was[x] is None or was[x] == again[x] for x in "ab")
    if d.seeds:
        if sigma is None:
            return {**out, "state": "cannot_tell", "few": True, "needs": None}
        if not any(x.chance for x in d.inputs):          # (over the seeds: steadier than one pair; with chance, A and B as they were)
            gap = float(np.median([y - x for x, y in seeds.values()]))
        if not d.pooled and abs(gap) < GATE * UPPER * sigma:
            return {**out, "state": "cannot_tell", "needs": _needs(d, abs(gap), sigma)}
    if not d.searches:
        return {**out, "state": "only"}
    sigma = sigma or 0.0
    batch(list(d.mixtures.values()))
    ids = [x.id for x in d.inputs]
    if d.pooled:
        judged = _pooled(d, got, batch, seeds)
        if judged.cannot:
            return {**out, "state": "cannot_tell", **judged.cannot}
        out.update(sigma=judged.sigma)
        out["answer"] = answer(ids, judged.gap, judged.effects, judged.sigma, True, judged.floor)
    else:
        effects = {x.id: _effects(d, got, x, 0, ya, yb) for x in d.inputs}
        if d.seeds:
            wild = _again(d, got, batch, seeds, effects, sigma, abs(gap))
            if wild is not None:
                return {**out, "state": "cannot_tell", "wild": wild, "needs": _needs(d, abs(gap), max(sigma, wild / SPREADS))}
        out["answer"] = answer(ids, gap, effects, sigma, bool(d.seeds))
        if not d.seeds and not _repeats(d, got, execute, out["answer"]["named"], tol, out):
            return {**out, "state": "no_repeat", "answer": None}
    out["failed"] = [{"input": i, "side": side, "why": got[key(v)].why} for (i, side), v in d.mixtures.items() if got[key(v)].value is None]
    return out


Batch = Callable[[Sequence[Dict[str, Any]]], None]


def _again(d: Design, got: Dict[str, Got], batch: Batch, seeds: Dict[int, Tuple[float, float]],
           effects: Dict[str, Tuple[Optional[float], Optional[float]]], sigma: float, gap: float) -> Optional[float]:
    """Few inputs: a run can be far off, so what looks like an effect is measured on the other seeds too (`effects` is
    changed to the middle of them). -> how far one seed lands from that middle, when too far to say anything; else None."""
    floor = floor_of(sigma / gap, True) * gap
    suspects = [x for x in d.inputs if not x.chance and any(v is not None and abs(v) >= SUSPECT * floor for v in effects[x.id])]
    batch([_at(d, sent, k) for x in suspects for k in seeds if k for side in "ab" if (sent := d.mixtures.get((x.id, side))) is not None])
    wild = 0.0
    for x in suspects:
        each = [_effects(d, got, x, k, *seeds[k]) for k in seeds]
        effects[x.id] = (_middle([e[0] for e in each]), _middle([e[1] for e in each]))
        wild = max([wild, *(abs(v - m) for e in each for v, m in zip(e, effects[x.id]) if v is not None and m is not None)])
    return wild if wild > STEADY * floor else None


@dataclass
class _Judged:
    gap: float = 0.0
    sigma: float = 0.0
    floor: float = 0.0                          # a part of the gap
    effects: Dict[str, Tuple[Optional[float], Optional[float]]] = field(default_factory=dict)
    cannot: Dict[str, Any] = field(default_factory=dict)          # why nothing is said


def _mad(values: Sequence[float]) -> float:
    """The scatter by the middle distance from the middle: what a few far off do not move."""
    return float(1.4826 * np.median(np.abs(np.asarray(values) - np.median(values))))


def _pooled(d: Design, got: Dict[str, Got], batch: Batch, seeds: Dict[int, Tuple[float, float]]) -> _Judged:
    """Many inputs, most of which do nothing: their mixtures repeat A or B, so the scatter and both ends are read from all
    of them. Who stands out is run on FRESH more seeds and judged on those alone - what was chosen for being far off is not
    counted again."""
    at = {side: {x.id: got[key(d.mixtures[(x.id, side)])].value for x in d.inputs} for side in "ab"}
    ends = {side: [v[0 if side == "a" else 1] for v in seeds.values()] for side in "ab"}
    each = {side: ends[side] + [v for v in at[side].values() if v is not None] for side in "ab"}
    sigma = max(_mad(each["a"]), _mad(each["b"]))
    pa, pb = (float(np.median(each[side])) for side in "ab")
    gap = pb - pa

    def moved(i: str, a: Optional[float], b: Optional[float]) -> Tuple[Optional[float], Optional[float]]:
        return None if a is None else a - pa, None if b is None else pb - b
    effects = {x.id: moved(x.id, at["a"][x.id], at["b"][x.id]) for x in d.inputs}
    if not gap or abs(gap) < POOLED_GATE * sigma:
        return _Judged(cannot={"sigma": sigma, "gap": gap, "gate": POOLED_GATE, "needs": _needs(d, abs(gap), sigma, POOLED_GATE)})
    least = max(POOLED_SUSPECT * abs(gap), POOLED_SPREADS * sigma)
    suspects = [x for x in d.inputs if any(v is not None and abs(v) >= least for v in effects[x.id])]
    if len(suspects) > SUSPECTS:
        return _Judged(cannot={"sigma": sigma, "crowd": len(suspects), "needs": None})
    fresh = range(SEEDS + SPARE, SEEDS + SPARE + FRESH)
    batch([_at(d, v, k) for k in fresh for v in [d.a, d.b, *(d.mixtures[(x.id, side)] for x in suspects for side in "ab")]])

    def new(v: Dict[str, Any]) -> List[float]:
        return [y for k in fresh if (y := got[key(_at(d, v, k))].value) is not None]
    ends = {side: ends[side] + new(v) for side, v in (("a", d.a), ("b", d.b))}
    pa, pb = (float(np.median(ends[side] + [v for v in at[side].values() if v is not None])) for side in "ab")
    gap = pb - pa
    if not gap:
        return _Judged(cannot={"sigma": sigma, "gap": gap, "gate": POOLED_GATE, "needs": None})
    floor = max(POOLED_FLOOR * abs(gap), POOLED_ERRORS * 1.25 * sigma / FRESH ** .5)
    effects = {x.id: moved(x.id, at["a"][x.id], at["b"][x.id]) for x in d.inputs}
    for x in suspects:
        a, b = (new(d.mixtures[(x.id, side)]) for side in "ab")
        if min(len(a), len(b)) < FRESH - 1:
            return _Judged(cannot={"sigma": sigma, "few": True, "needs": None})
        effects[x.id] = moved(x.id, float(np.median(a)), float(np.median(b)))
        # an input whose own runs scatter more than the rest is not judged by the rest's scatter
        own = 1.25 * max(float(np.std(a, ddof=1)), float(np.std(b, ddof=1))) / FRESH ** .5
        if any(e is not None and floor <= abs(e) < POOLED_OWN * own for e in effects[x.id]):
            return _Judged(cannot={"sigma": sigma, "wild": own, "needs": None})
    return _Judged(gap, sigma, floor / abs(gap), effects)


def _repeats(d: Design, got: Dict[str, Got], execute: Execute, named: Sequence[str], tol: float, out: Dict[str, Any]) -> bool:
    """A program with no seed may still be off now and then: before an input is named its mixtures run once more."""
    again = [v for i in named for side in "ab" if (v := d.mixtures.get((i, side))) is not None]
    again = list({key(v): v for v in again}.values())
    if not again:
        return True
    now = execute(again)
    out["ran"] += len(now)
    for v, g in zip(again, now):
        was = got[key(v)].value
        if (g.value is None) != (was is None) or g.value is not None and was is not None and abs(g.value - was) > tol:
            return False
    return True


def _needs(d: Design, gap: float, sigma: float, scatters: float = 0.0) -> Optional[int]:
    """How many runs it would take to tell (every run that many times); None: more than is worth saying."""
    n = math.ceil(((scatters or GATE * UPPER) * sigma / gap) ** 2) if gap else 0
    return n * d.count() if 0 < n <= MOST_SEEDS else None


def _at(d: Design, values: Dict[str, Any], k: int) -> Dict[str, Any]:
    """These values at the k-th seed (0: A's own)."""
    return {**values, d.seeds[0]: d.others[k - 1]} if k else values


def _seeds(d: Design, got: Dict[str, Got], extra: Sequence[int] = ()) -> Dict[int, Tuple[float, float]]:
    """{k: what A and B gave on the k-th seed}, those where both did (of the checks, and of `extra` seeds)."""
    at: Dict[int, Dict[str, float]] = {}
    more = [(side, k, _at(d, x, k)) for k in extra if k >= SEEDS for side, x in (("a", d.a), ("b", d.b))]
    for side, k, v in [*d.checks, *more]:
        value = got[key(v)].value if key(v) in got else None
        if value is not None:
            at.setdefault(k, {})[side] = value
    return {k: (x["a"], x["b"]) for k, x in at.items() if len(x) == 2}


def _effects(d: Design, got: Dict[str, Got], x: Input, k: int, ya: float, yb: float) -> Tuple[Optional[float], Optional[float]]:
    """What the input did at the k-th seed: from A's side, from B's."""
    def of(side: str) -> Optional[float]:
        v = d.mixtures.get((x.id, side))
        g = None if v is None else got.get(key(_at(d, v, k)))
        return None if g is None else g.value

    a_, b_ = of("a"), of("b")
    base = got.get(key(_at(d, d.base_b, k)))
    from_b = yb if x.chance else None if base is None else base.value
    return None if a_ is None else a_ - ya, None if b_ is None or from_b is None else from_b - b_


def _middle(values: Sequence[Optional[float]]) -> Optional[float]:
    known = [v for v in values if v is not None]
    return float(np.median(known)) if known else None


# ------------------------------------------------------------------ the study's two runs

@dataclass
class Plan:
    table: str
    output: str
    outputs: List[str]
    a: recorded.Run
    b: recorded.Run
    names: Dict[str, Optional[int]]             # run numbers, to say them
    values: Dict[str, Optional[float]]          # the output as recorded
    design: Design
    recordings: Dict[str, Optional[str]] = field(default_factory=dict)      # each run's own recording, when it has one
    scenarios: List[Dict[str, Any]] = field(default_factory=list)          # those both combinations ran in: a choice when several
    seeds: List[str] = field(default_factory=list)                         # the seed columns, by the study's names
    made_with: str = ""                                                    # of the program, the command and the values


def _outputs(t: studies.TableSpec, td: sweeps_common.TableData) -> List[str]:
    out = [*sweeps_common.judged_columns(t, td.df), *(c for c, r in td.roles.items() if r == "output")]
    goal = t.objective.expr.strip()
    return [*([goal] if goal and goal not in td.df.columns and sweeps_common.columns_in(goal, td.df) else []),
            *(c for c in dict.fromkeys(out) if c in td.df.columns)]


def _table(s: studies.Study, table: str) -> Tuple[studies.TableSpec, sweeps_common.TableData]:
    if not s.tables:
        raise recorded.RecordError("nothing")
    t = next((x for x in s.tables if x.id == table), s.tables[0])
    try:
        return t, next(x for x in sweeps_common.load_tables(s) if x.spec.id == t.id)
    except (sweeps_common.StudyError, OSError, ValueError) as e:
        raise L.LauncherError(str(e)) from None


def _numbers(s: studies.Study, t: studies.TableSpec) -> Dict[int, str]:
    return {k: p.run_id for r in s.history for p in r.proposals if p.table == t.id and (k := studies.run_index(p)) is not None}


def _columns(output: str, df: pd.DataFrame) -> List[str]:
    """What the output is read from: the column itself, or those of the goal's expression."""
    return [output] if output in df.columns else sweeps_common.columns_in(output, df)


def _of(output: str, means: Dict[str, Any]) -> Optional[float]:
    """The output of one run from its columns (each the mean of its rows): a column, or the goal's expression of them."""
    if output in means:
        v = means[output]
    else:
        try:
            v = sweeps_common._eval(pd.DataFrame([{k: x for k, x in means.items() if x is not None}]), output, "Objective")[0]
        except (sweeps_common.StudyError, ValueError, TypeError):
            return None
    return float(v) if isinstance(v, (int, float, np.floating, np.integer)) and math.isfinite(v) else None


def _value(td: sweeps_common.TableData, run_id: str, output: str) -> Optional[float]:
    rows = td.df[td.df["run_id"].astype(str) == run_id] if "run_id" in td.df.columns else td.df.iloc[0:0]
    return _of(output, recorded._results(rows, _columns(output, td.df))) if len(rows) else None


def _choose_output(t: studies.TableSpec, outputs: Sequence[str], asked: str) -> str:
    """The one asked for (an unknown name is refused); else the table's own goal."""
    if asked:
        if asked not in outputs:
            raise WhyError("unknown_output", output=asked, list=", ".join(outputs) or "-")
        return asked
    goal = t.objective.expr.strip()
    if goal in outputs:
        return goal
    if not outputs:
        raise WhyError("no_output")
    return outputs[0]


def pair(s: studies.Study, sets: Sequence[Dict[str, Any]], output: str = "", table: str = "",
         scenario: Optional[Dict[str, Any]] = None) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Two ticked combinations as two runs: in the scenario asked for, else the one (and seed) both ran where the output
    differs the most; none in common: each its worst. Also the scenarios both ran."""
    if len(sets) != 2:
        raise WhyError("two")
    t, td = _table(s, table)
    out_col = _choose_output(t, _outputs(t, td), output)
    inputs = td.shared + td.local
    held = [*td.scenarios, *td.mc]
    n = len(td.scenarios)
    rows = []
    for given in sets:
        want = {c: v for c, v in given.items() if c in inputs}
        at = np.flatnonzero(recorded._where(td.df, want)) if "run_id" in td.df.columns else np.zeros(0, dtype=int)
        by: Dict[Tuple[Any, ...], str] = {}
        for i in at:
            by.setdefault(tuple(recorded._plain(td.df[c].iloc[i]) for c in held), str(td.df["run_id"].iloc[i]))
        if not by:
            _none(s, t, want, given, out_col)
        rows.append(by)
    a, b = rows
    offered = list(dict.fromkeys(k[:n] for k in a if any(k[:n] == x[:n] for x in b))) if n else []
    if scenario:
        a, b = ({k: v for k, v in x.items() if all(str(k[i]) == str(scenario.get(c, k[i])) for i, c in enumerate(td.scenarios))} or x for x in (a, b))
    both = [k for k in a if k in b] or [k for k in a if any(k[:n] == x[:n] for x in b)]

    def gap(x: Tuple[Any, ...], y: Tuple[Any, ...]) -> float:
        va, vb = _value(td, a[x], out_col), _value(td, b[y], out_col)
        return -1.0 if va is None or vb is None else abs(vb - va)

    pairs = [(k, k) for k in both if k in b] or [(k, x) for k in both for x in b if k[:n] == x[:n]] or [(x, y) for x in a for y in b]
    x, y = max(pairs, key=lambda p: gap(*p))
    return [{"run_id": a[x]}, {"run_id": b[y]}], [dict(zip(td.scenarios, k)) for k in offered]


def _none(s: studies.Study, t: studies.TableSpec, want: Dict[str, Any], given: Dict[str, Any], output: str) -> None:
    """A combination with no row: its run gave nothing (say which run), or it never ran."""
    own = {c: o for o, c in t.rename.items()}
    for r in s.history:
        for p in r.proposals:
            if p.table == t.id and want and all(_same(recorded._plain(p.values.get(own.get(c, c))), recorded._plain(v)) for c, v in want.items()):
                raise WhyError("no_result", run=studies.run_index(p) or p.run_id, output=output)
    raise WhyError("no_run", run=", ".join(f"{k} {v}" for k, v in given.items()))


def plan(s: studies.Study, runs: Sequence[Dict[str, Any]] = (), sets: Sequence[Dict[str, Any]] = (), output: str = "", table: str = "",
         scenario: Optional[Dict[str, Any]] = None) -> Plan:
    """The search of two runs - `runs`: {run_index} or {round, run_id} of each; or `sets`: two combinations. Nothing runs."""
    offered: List[Dict[str, Any]] = []
    if sets:
        runs, offered = pair(s, sets, output, table, scenario)
    if len(runs) != 2:
        raise WhyError("two")
    found = None
    for tb in ([x for x in s.tables if x.id == table] or s.tables):
        numbers = _numbers(s, tb)
        ids: List[Any] = [x.get("run_id") or numbers.get(int(x.get("run_index") or -1)) for x in runs]
        if all(ids):
            found = tb, numbers, [str(i) for i in ids]
            break
    if found is None:
        missing = next((x for x in runs if not x.get("run_id") and int(x.get("run_index") or -1) not in _numbers(s, s.tables[0])), runs[0])
        raise WhyError("no_run", run=missing.get("run_index") or missing.get("run_id"))
    t, numbers, ids = found
    _t, td = _table(s, t.id)
    outputs = _outputs(t, td)
    out_col = _choose_output(t, outputs, output)
    at = {v: k for k, v in numbers.items()}
    names = {"a": at.get(ids[0]), "b": at.get(ids[1])}
    values = {"a": _value(td, ids[0], out_col), "b": _value(td, ids[1], out_col)}
    for side, rid in zip("ab", ids):                     # before anything else: a run that gave nothing has no row to read
        if values[side] is None:
            raise WhyError("no_result", run=names[side] or rid, output=out_col)
    a, b = (recorded.plan(s, runs=[{"run_id": i}], table=t.id)[0] for i in ids)
    own = {c: o for o, c in t.rename.items()}
    mc = [own.get(c, c) for c in td.mc]
    pool = sorted({recorded._plain(v) for c in td.mc for v in td.df[c].dropna()}, key=str)
    labels = {own.get(c, c): c for c in [*td.shared, *td.local, *td.scenarios, *td.mc]}
    links = {own.get(c, c): str(p.extra.get("link") or "") for c, p in s.search.params.items()}
    d = design(a.sent, b.sent, [own.get(c, c) for c in [*td.shared, *td.local, *td.scenarios]], links, mc, pool, labels)
    va, vb = values["a"], values["b"]
    assert va is not None and vb is not None
    if _same(va, vb):
        raise WhyError("same_result" if d.inputs else "same_run", output=out_col)
    rec: Dict[str, Optional[str]] = {}
    for side, rid in zip("ab", ids):
        rows = td.df[td.df["run_id"].astype(str) == rid]
        rec[side] = next((f for f in recorded.per_row(s, t, rows.head(1), full=True)), None) if recorded.kept(s) else None
    return Plan(t.id, out_col, outputs, a, b, names, values, d, rec, offered, list(td.mc), _made_with(s, a.sent, b.sent, va, vb))


def _made_with(s: studies.Study, a: Dict[str, Any], b: Dict[str, Any], va: float, vb: float) -> str:
    """A mark of what an answer stands on: the program's file, the command, what the two runs were sent and gave."""
    there = _program(s)
    program = b""
    if there:
        try:
            with open(there, "rb") as f:
                program = f.read()
        except OSError:
            pass
    return hashlib.sha1(program + key({"command": s.launcher.submit, "a": a, "b": b, "va": va, "vb": vb}).encode()).hexdigest()


def _program(s: studies.Study) -> str:
    """The file the study's command starts ("": none found)."""
    there = L.program_file(s)
    if not there or not there.get("found"):
        return ""
    return there["path"] if os.path.isabs(there["path"]) else os.path.join(L.program_dir(s) or s.folder, there["path"])


_STALE: Dict[Tuple[str, str], Tuple[Tuple[Any, ...], bool]] = {}     # (study, answer) -> (the files as they were, the verdict)


def _files_mark(s: studies.Study) -> Tuple[Any, ...]:
    """The study's file, its program and its tables as the disk has them: a change of any asks again."""
    def of(path: str) -> Tuple[str, int, int]:
        try:
            st = os.stat(path)
        except OSError:
            return path, 0, 0
        return path, st.st_mtime_ns, st.st_size
    return tuple(of(f) for f in [s.path or "", _program(s), *(f for t in s.tables for f in s.table_files(t))])


def stale(s: studies.Study, x: Dict[str, Any]) -> bool:
    """Has the program, the command or a value changed since this answer was made? (The page asks every few moments, and
    the answer takes reading the tables: once for each change of the files.)"""
    had = x.get("made_with")
    if not had:
        return False
    at, mark = (s.path or "", str(x.get("id"))), _files_mark(s)
    if at in _STALE and _STALE[at][0] == mark:
        return _STALE[at][1]
    try:
        now = plan(s, runs=[(x[side].get("of") or {}) for side in "ab"], output=x.get("output", ""), table=x.get("table", ""))
        old = now.made_with != had
    except (L.LauncherError, sweeps_common.StudyError, OSError, ValueError):
        old = True
    _STALE[at] = mark, old
    return old


def shown(s: studies.Study, p: Plan) -> Dict[str, Any]:
    """The plan as the page and an agent read it: the two runs, the inputs that differ, how many runs and how long."""
    refused = None
    try:
        recorded.refuse(s, record=False)
    except L.LauncherError as e:
        refused = {"code": getattr(e, "code", ""), "args": getattr(e, "info", {}), "text": str(e)}
    n = p.design.count()
    count = n + (2 if p.design.searches and recorded.settings(s) else 0)      # (the two that prove it, again with a recording)
    try:
        time = (pace.estimate(s, count) or {}).get("left_s") if count else None
    except (OSError, ValueError):
        time = None
    words = None
    if not p.design.searches:                    # one input differs, or none: said without a run
        x = {**_head(p), "state": "only" if p.design.inputs else "alike"}
        words = {lang: said(x, lang) for lang in ("en", "he")}
    return {"said": words, "table": p.table, "output": p.output, "outputs": p.outputs, "scenarios": p.scenarios, "count": count, "more": p.design.more() if count else 0,
            "seconds": time, "refused": refused, "random": bool(p.design.seeds),
            "a": _side(p, "a"), "b": _side(p, "b"), "inputs": [i.said() for i in p.design.inputs]}


def _side(p: Plan, side: str) -> Dict[str, Any]:
    r = p.a if side == "a" else p.b
    return {"run_index": p.names[side], "of": r.of, "set": r.values, "scenario": r.scenario, "value": p.values[side], "recording": p.recordings.get(side)}


# ------------------------------------------------------------------ running

@dataclass
class Going:
    stop: threading.Event = field(default_factory=threading.Event)
    count: int = 0
    pair: Dict[str, Any] = field(default_factory=dict)      # {a, b}: the two runs asked about
    before: int = 0                              # runs of the batches that ended
    record: Optional[Dict[str, Any]] = None
    error: str = ""
    ended: bool = False
    thread: Optional[threading.Thread] = None
    begun: threading.Event = field(default_factory=threading.Event)


_GOING: Dict[str, Going] = {}


def running(s: studies.Study) -> bool:
    g = _GOING.get(recorded._key(s)) if s.path else None
    return g is not None and not g.ended


def status(s: studies.Study) -> Optional[Dict[str, Any]]:
    """The search going now, or the last one of this session: {running, count, done, record, error}."""
    g = _GOING.get(recorded._key(s)) if s.path else None
    if g is None:
        return None
    now = recorded.status(s) if not g.ended else None
    done = g.before + (now["done"] + now["failed"] if now and now["running"] else 0)
    return {**g.pair, "running": not g.ended, "count": g.count, "done": min(done, g.count), "record": g.record, "error": g.error}


def stop(s: studies.Study) -> bool:
    g = _GOING.get(recorded._key(s)) if s.path else None
    if g is None or g.ended:
        return False
    g.stop.set()
    recorded.stop(s)
    return True


def start(s: studies.Study, p: Plan) -> Dict[str, Any]:
    """run() in the background. What refuses it is said here, not in the thread."""
    g = _begin(s, p)
    g.thread = threading.Thread(target=_go, args=(s, p, g), daemon=True, name="sweep-why")
    g.thread.start()
    g.begun.wait(20)
    if g.ended and g.error and g.record is None:
        raise L.LauncherError(g.error)
    return status(s) or {}


def run(s: studies.Study, p: Plan) -> Dict[str, Any]:
    """The search, and its record as kept on the study."""
    g = _begin(s, p)
    _go(s, p, g)
    if g.record is None:
        raise L.LauncherError(g.error)
    return g.record


def _begin(s: studies.Study, p: Plan) -> Going:
    if not s.path:
        raise L.LauncherError("Save the study first: the runs need its folder.")
    recorded.refuse(s, record=False)
    if running(s):
        raise WhyError("running")
    if recorded.running(s) or loop.busy(s) or L.running(s):
        raise recorded.RecordError("running")
    loop.refuse_other(s)
    g = Going(count=shown(s, p)["count"], pair={"a": _side(p, "a"), "b": _side(p, "b")})
    _GOING[recorded._key(s)] = g
    return g


def _go(s: studies.Study, p: Plan, g: Going) -> None:
    try:
        rec = _searched(s, p, g)
        if rec is not None:
            _keep(s, rec)
            g.record = rec
    except Stopped:
        g.record = {**_head(p), "state": "stopped"}
    except Exception as e:       # noqa: BLE001 - shown in the panel, not lost in a thread
        g.error = str(e)
    finally:
        g.ended = True
        g.begun.set()


def _searched(s: studies.Study, p: Plan, g: Going) -> Optional[Dict[str, Any]]:
    """The search, in the computer's list of what runs while it goes."""
    per = s.launcher.extra.get("cores_per_run")
    line = jobs.Aside(s.path, L.workers(s) or 1, per if isinstance(per, int) and per > 1 else 1, s.name or os.path.basename(s.path), "why")
    made: List[str] = []                        # the folder of every run
    proofs: List[Dict[str, Any]] = []
    try:
        rec = _search(s, p, g, line, made)
        proofs = (rec or {}).get("proofs") or []
        return rec
    finally:
        line.close()
        _prune(s, made, proofs)


def _prune(s: studies.Study, made: Sequence[str], proofs: Sequence[Dict[str, Any]]) -> None:
    """Of what a search's runs wrote, the two that prove its answer stay; the rest goes."""
    keep = [os.path.abspath(recorded._full(s, x)) for p in proofs for x in [p.get("folder"), *(f["path"] for f in p.get("files") or [])] if x]

    def under(a: str, b: str) -> bool:
        return a == b or a.startswith(b + os.sep)

    def drop(path: str) -> None:
        if any(under(path, k) for k in keep):
            return
        if os.path.isdir(path) and not os.path.islink(path):
            if any(under(k, path) for k in keep):
                for name in os.listdir(path):
                    drop(os.path.join(path, name))
                return
            shutil.rmtree(path, ignore_errors=True)
        else:
            recorded._gone(path)

    for folder in {os.path.dirname(os.path.abspath(recorded._full(s, x))) for x in made}:
        if re.fullmatch(r"why_\d+", os.path.basename(folder)) and os.path.isdir(folder):      # (a search's own, never another's)
            drop(folder)


def _head(p: Plan) -> Dict[str, Any]:
    return {"id": datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f"), "when": datetime.datetime.now().isoformat(timespec="seconds"), "table": p.table,
            "output": p.output, "a": _side(p, "a"), "b": _side(p, "b"), "inputs": [i.said() for i in p.design.inputs], "random": bool(p.design.seeds),
            "seeds": p.seeds, "made_with": p.made_with}


def _search(s: studies.Study, p: Plan, g: Going, line: jobs.Aside, made: List[str]) -> Optional[Dict[str, Any]]:
    kept: Dict[str, Dict[str, Any]] = {}        # values -> what recorded.run said of it
    ended = [0, 0]                              # runs that gave a result, and that did not

    def told(x: Dict[str, Any]) -> None:
        made.append(x["folder"])
        ended[x["state"] != "done"] += 1
        line.counted(g.count, *ended)

    _t, td = _table(s, p.table)
    columns = _columns(p.output, td.df)
    names = next(t for t in s.tables if t.id == p.table).rename

    def value(v: Dict[str, Any], x: Dict[str, Any]) -> Optional[float]:
        """What a run gave: its result columns, and for a goal that reads an input, what it was sent."""
        return _of(p.output, {**{names.get(c, c): y for c, y in v.items()}, **(x.get("result") or {})}) if x.get("result") else None

    def runs_of(wanted: List[Dict[str, Any]], record: bool) -> List[Dict[str, Any]]:
        if g.stop.is_set():
            raise Stopped
        todo = [recorded.Run(p.table, v, {names.get(c, c): x for c, x in v.items()}, {}, None, {c: None for c in columns}) for v in wanted]
        g.begun.set()
        g.count = max(g.count, g.before + len(todo))          # (a random program's suspects are run again on the other seeds)
        line.counted(g.count, *ended)
        out = recorded.run(s, todo, many=True, on_done=told, record=record, fresh=True, turns=line, keep=False)
        g.before += len(out)
        if g.stop.is_set() or any(x["state"] == "stopped" for x in out):
            raise Stopped
        return out

    def execute(wanted: List[Dict[str, Any]]) -> List[Got]:
        out = runs_of(wanted, False)
        for v, x in zip(wanted, out):
            kept[key(v)] = x
        return [Got(got, "" if got is not None else (x.get("reason") or {}).get("text") or f"it gave no {p.output}.")
                for v, x in zip(wanted, out) for got in [value(v, x) if x["state"] == "done" else None]]

    d = p.design
    result = investigate(d, execute, p.values["a"], p.values["b"])
    rec = {**_head(p), **result, "proofs": []}
    rec.pop("values", None)
    top = (result.get("answer") or {}).get("named") or []
    if not top:
        return rec
    x = next(i for i in d.inputs if i.id == top[0])
    proofs = [(role, d.mixtures[(x.id, side)]) for role, side in (("a_with_b", "a"), ("b_with_a", "b")) if (x.id, side) in d.mixtures]
    record = bool(recorded.settings(s))
    again: List[Dict[str, Any]] = []
    if record and proofs:                        # the two that prove it, once more with a recording: not thirty of them
        try:
            again = runs_of([v for _r, v in proofs], True)
            rec["ran"] += len(again)
        except L.LauncherError as e:
            rec["record_problem"] = str(e)
    for i, (role, v) in enumerate(proofs):
        r = again[i] if i < len(again) else kept.get(key(v))
        if r is None:
            continue
        rec["proofs"].append({"role": role, "input": x.id, "value": value(v, r), "folder": r.get("folder"),
                              "files": [f for f in r.get("files") or [] if f.get("opens")]})
    return rec


def _keep(s: studies.Study, rec: Dict[str, Any]) -> None:
    """Into the study file as it is now, the newest last; the same two runs and output asked again: the new answer only."""
    def what(x: Dict[str, Any]) -> Tuple[Any, ...]:
        return x.get("table"), x.get("output"), key((x.get("a") or {}).get("set") or {}), key((x.get("b") or {}).get("set") or {}), key((x.get("a") or {}).get("of") or {}), \
            key((x.get("b") or {}).get("of") or {})
    with study_lock.writing(s.path):
        now = studies.load(s.path)
        had = answers(now)
        now.extra[KEY] = [*(x for x in had if what(x) != what(rec)), rec][-KEPT:]
        studies.save(now)
    stay = {p.get("folder") for x in now.extra[KEY] for p in x.get("proofs") or []}
    gone = [p["folder"] for x in had for p in x.get("proofs") or [] if p.get("folder") and p["folder"] not in stay]
    _prune(s, gone, [p for x in now.extra[KEY] for p in x.get("proofs") or []])


def answers(s: studies.Study) -> List[Dict[str, Any]]:
    v = s.extra.get(KEY)
    return [x for x in v if isinstance(x, dict) and x.get("id") and x.get("a") and x.get("b")] if isinstance(v, list) else []


def looked(s: studies.Study, x: Dict[str, Any]) -> Dict[str, Any]:
    """A kept answer with its words, whether it still stands, and its recordings as the disk has them now."""
    x = {**x, "stale": stale(s, x)}
    proofs = [{**pr, "files": [{**f, **({} if os.path.isfile(recorded._full(s, f["path"])) else {"gone": True})} for f in pr.get("files") or []]}
              for pr in x.get("proofs") or []]
    return {**x, "proofs": proofs, "said": {lang: said(x, lang) for lang in ("en", "he")}}
