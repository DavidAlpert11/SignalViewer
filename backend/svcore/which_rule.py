"""The rule of *Which input did it?* (svcore/which_input.py has the study's side): the runs of two sets of values, and the answer they give.

For k inputs that differ, run A and B again, then for each input A with that input from B, and B with that input from A - 2k+2
runs, in one parallel batch. Share of an input: the mean of its two effects over the gap. Not explained: 1 - the sum of the
shares. Every mixture holds A's seed; what seeds that differ did is told beside the inputs (*chance*), never named with them.
Linked inputs move together. A and B must first come back as recorded. With a random program an effect is the mean over seeds,
each seed's mixture against the end it was made from on the same seed; runs are added until every effect is known well enough to
be named or left out, and when they are not enough no name is given.

design() is the runs of two sets of values; investigate() runs them through any `execute` (a process, or a plain function: the tests,
tools/accuracy.py row 13)."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import launcher as L
from svcore.which_words import ADDS, HALF, SEEDS

MOST = 24                      # inputs that differ
CHANCE = "chance"
MOST_SEEDS = 25                # "it would take N runs" is said up to this many repeats of each
TOLERANCE = 0.01               # A again: this part of the gap (or the scatter, or the last digits) from what was recorded
DIGITS, DIGITS_MOST = 1e-12, 0.02   # the last digits of a value may differ by this part of it - never more than this part of the gap
NAMED_EXACT, NAMED_RANDOM = 0.1, 0.15  # the least effect that counts: a program that repeats itself / a random one
TOGETHER, APART = 0.3, 1.8     # its two effects further apart than this (and than so many floors): it depends on the others
# A random program (measured: ACCURACY row 13):
SPARE, FRESH = 3, 12           # seeds tried when one of the first three fails; the most beyond those
LOOKS, LOOKS_MANY = (5, 8, 11), (5, 8, 12)      # it is judged after so many seeds; from MANY inputs on, on fresh ones only (after 3
                               # a scatter that jumps between levels was not seen yet: ACCURACY row 13)
MANY, SUSPECTS = 6, 5          # from so many the scatter is read from all the mixtures; more suspects than this: cannot tell
STANDS = 3                     # the difference must be this many scatters between seeds
SUSPECT, SUSPECT_MANY, SUSPECT_SPREADS = 0.11, 0.15, 2.5      # run on more seeds: an effect of this part of the difference (and so many scatters)
OWN, SURE_MANY = 0.5, 4        # an input whose own runs scatter more than the rest; how many errors by the scatter of all the mixtures
ONCE = 3.3                     # an effect may be so many scatters more than one run showed (1 in 2000: of few answers, the lucky ones are more)
ENOUGH, ENOUGH_KNOWN = 0.9, 0.8          # "either one is enough": each made so much by itself; and surely so much, beside a scatter
TORN = 0.35                    # two ends of a named input that are further apart, and not known to be
OF_THE_REST = 3                # what the shares leave unexplained may be off by so many of its scatters
KNOWN = (0.15, 0.22, 0.4)      # an effect not known to this part of the difference: no name. It must be known better at the first looks:
                               # else those answered there are the ones whose scatter looked small by luck
FIRM = 0.28                    # for the same reason an effect that would be named and is smaller than this waits for the last look


def sure(n: int) -> float:
    """How many standard errors an effect may be off, measured on n seeds: a scatter read from few seeds may be far too small
    (every effect of one end is measured against that end's runs, so more inputs do not make it surer)."""
    return 2.75 + 12.5 / (n - 1)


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
    "moved": "The study's folder was moved, renamed or deleted while the search ran ({path} is not there). Open the study from where it is now, and ask again.",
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
    def real(self) -> List[Input]:
        """The inputs, without the seed."""
        return [x for x in self.inputs if not x.chance]

    @property
    def many(self) -> bool:
        """Most of many inputs do nothing: the scatter is read from all the mixtures, and only who stands out is run again."""
        return len(self.real) >= MANY

    def more(self) -> int:
        """The most runs a search may take beyond `count`: said before it starts."""
        if not self.searches:
            return 0
        k = len(self.real)
        if not self.seeds:                  # the named inputs' mixtures once more
            return 2 * k
        if self.many:
            return 2 * SPARE + LOOKS_MANY[-1] * (2 + 2 * min(k, SUSPECTS))
        return 2 * SPARE + (LOOKS[-1] - SEEDS) * 2 + (LOOKS[-1] - 1) * 2 * k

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

def _agrees(a: Optional[float], b: Optional[float], apart: float, floor: float) -> bool:
    """Both ends say the same (one that gave nothing says nothing against). A sign counts only of what counts: -0.01 and 0.2 are not apart."""
    return a is None or b is None or min(a, b) >= HALF or abs(a - b) <= apart and not (a * b < 0 and min(abs(a), abs(b)) >= floor)


def answer(ids: Sequence[str], gap: float, effects: Dict[str, Tuple[Optional[float], Optional[float]]], floor: float = NAMED_EXACT,
           judged: Optional[Sequence[str]] = None, noise: float = 0.0, off: float = 0.0) -> Dict[str, Any]:
    """effects: {input: (what it did from A's side, from B's)}, None: that mixture gave nothing; judged: those that may be named (the
    others were run once, in a random program: `loose`); noise: how far the sum of the shares may be off, off: how far one effect. {verdict, shares,
    unexplained, named, sides, alone, floor}; shares and effects are parts of the gap; sides: those that depend on others; alone: what
    those named made when only they changed in A (nothing: "only together"). verdict: one | part (both ends agree) | oneside (the
    other end gave nothing) | several | together (only with others) | either (each is enough alone) | cancel | none."""
    apart = max(TOGETHER, APART * floor)
    shares: List[Dict[str, Any]] = []
    for i in ids:
        a, b = (None if x is None else x / gap for x in effects[i])
        e = [x for x in (a, b) if x is not None]
        shares.append({"input": i, "share": sum(e) / len(e) if e else None, "from_a": a, "from_b": b,
                       **({"loose": True} if judged is not None and i not in judged else {})})
    shares.sort(key=lambda x: -2.0 if x["share"] is None else abs(x["share"]), reverse=True)
    known = [x["share"] for x in shares if x["share"] is not None]
    unexplained = 1 - sum(known) if known else 1.0
    touched = [x for x in shares if not x.get("loose") and any(v is not None and abs(v) >= floor for v in (x["from_a"], x["from_b"]))]
    sides = [x for x in touched if not _agrees(x["from_a"], x["from_b"], apart, floor)]
    # (one whose ends agree made what they made together: one end alone over the floor is no name)
    touched = [x for x in touched if x in sides or x["from_a"] is None or x["from_b"] is None or abs(x["share"]) >= floor - 1e-9]
    alone = [x for x in sides if x["from_a"] >= ENOUGH - 1e-9 and x["from_a"] - off >= ENOUGH_KNOWN and x["from_b"] < (HALF if len(sides) > 1 else floor)]
    named = touched
    if not touched:          # no one of two or three did anything alone, and yet they differ: it takes them together
        whole = len(shares) <= 3 and all(x["from_a"] is not None and x["from_b"] is not None for x in shares) and unexplained - floor > HALF
        verdict, named = ("together", shares) if whole else ("none", [])
    elif sides:
        verdict, named = ("either", alone) if alone and len(alone) == len(sides) else ("together", touched)
    else:
        up = [x for x in touched if x["share"] > 0]
        if up and -sum(x["share"] for x in touched if x["share"] < 0) >= 1:
            verdict = "cancel"
        else:
            named = up
            if not up:
                verdict = "none"
            elif len(up) > 1:
                verdict = "together" if sum(x["share"] for x in touched) > 1 + (max(HALF, floor) if off else floor) else "several"          # (beside a scatter a sum is far less known)
            elif up[0]["from_a"] is None or up[0]["from_b"] is None:
                verdict = "oneside"
            else:
                verdict = "one" if min(up[0]["from_a"], up[0]["from_b"]) >= HALF else "part"
    return {"verdict": verdict, "shares": shares, "unexplained": unexplained, "named": [x["input"] for x in named], "floor": floor,
            "sides": [x["input"] for x in sides], "alone": {x["input"]: x["from_a"] for x in (touched or named)}, "unexplained_noise": noise}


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
        mean = float(np.mean([y - x for x, y in seeds.values()]))          # (over the seeds: steadier than one pair)
        if not (d.searches and d.many) and abs(mean) < STANDS * sigma:
            return {**out, "state": "cannot_tell", "gap": mean, "gate": STANDS, "needs": _needs(d, abs(mean), sigma)}
    if not d.searches:
        return {**out, "state": "only"}
    batch(list(d.mixtures.values()))
    if d.seeds:
        out.update(_random(d, got, batch, list(seeds), sigma or 0.0), failed=_failed(d, got))
        if out["state"] != "done":
            return out
        for x in d.inputs:                  # what the other seed did to this pair: told, and never named - it is one draw of the scatter
            if x.chance:
                a, b = (None if v is None else v / out["gap"] for v in _effects(d, got, x, ya, yb))
                known = [v for v in (a, b) if v is not None]
                out["answer"]["shares"].append({"input": x.id, "share": sum(known) / len(known) if known else None, "from_a": a, "from_b": b})
    else:
        out["answer"] = answer([x.id for x in d.inputs], gap, {x.id: _effects(d, got, x, ya, yb) for x in d.inputs})
        if (untried := _untried(out["answer"], 0.0)):
            return {**out, "state": "cannot_tell", "untried": untried, "failed": _failed(d, got), "needs": None}
        if not _repeats(d, got, execute, out["answer"]["named"], tol, out):
            return {**out, "state": "no_repeat", "answer": None}
    out["failed"] = _failed(d, got)
    return out


def _failed(d: Design, got: Dict[str, Got]) -> List[Dict[str, Any]]:
    """The mixtures that gave nothing, on A's seed."""
    return [{"input": i, "side": side, "why": got[key(v)].why} for (i, side), v in d.mixtures.items() if key(v) in got and got[key(v)].value is None]


Batch = Callable[[Sequence[Dict[str, Any]]], None]


def _mad(values: Sequence[float]) -> float:
    """The scatter by the middle distance from the middle: what a few far off do not move."""
    return float(1.4826 * np.median(np.abs(np.asarray(values) - np.median(values))))


def _random(d: Design, got: Dict[str, Got], batch: Batch, seeds: List[int], sigma: float) -> Dict[str, Any]:
    """The answer of a program with a scatter: {state, answer, gap, sigma, ..}; the mixtures ran once, on A's seed. Those that moved
    something run on more seeds. An effect is the mean of (mixture - the end it was made from), seed by seed; how far it may be off
    comes from those differences themselves, by the end that scatters more. Known well enough (KNOWN): judged; else more seeds,
    up to the last of LOOKS. seeds: where A and B both gave something."""
    def ends(ks: Sequence[int]) -> List[Tuple[float, float]]:
        return [(a, b) for k in ks if (a := _of_a(d, got, k)) is not None and (b := _of_b(d, got, k)) is not None]
    first = {x.id: _effects(d, got, x, got[key(d.a)].value or 0.0, None) for x in d.real}
    gap, least = float(np.mean([b - a for a, b in ends(seeds)] or [0.0])), 0.0
    if d.many:                              # most of the mixtures repeat A or B
        each = {side: [v[i] for v in ends(seeds)] + [v for x in d.real if (v := got[key(d.mixtures[(x.id, side)])].value) is not None] for i, side in enumerate("ab")}
        sigma = max(_mad(each["a"]), _mad(each["b"]))
        pa, pb = (float(np.median(each[side])) for side in "ab")
        gap, least = pb - pa, SUSPECT_SPREADS * sigma
        if not gap or abs(gap) < STANDS * sigma:
            return {"state": "cannot_tell", "sigma": sigma, "gap": gap, "gate": STANDS, "needs": _needs(d, abs(gap), sigma)}
        first = {x.id: (None if a is None else a - pa, None if b is None else pb - b)
                 for x in d.real for a, b in [[got[key(d.mixtures[(x.id, side)])].value for side in "ab"]]}
    least = min(max((SUSPECT_MANY if d.many else SUSPECT) * abs(gap), least), HALF * abs(gap))      # (what may have made half of it is always looked at)
    suspects = [x for x in d.real if any(v is not None and abs(v) >= least for v in first[x.id])]
    if len(suspects) > SUSPECTS:
        return {"state": "cannot_tell", "sigma": sigma, "gap": gap, "crowd": len(suspects), "needs": None}
    # a mixture that gave nothing on A's seed may give something on another: first those with neither, then those with one
    unknown = sorted((x for x in d.real if x not in suspects and None in first[x.id]), key=lambda x: first[x.id] != (None, None))
    suspects += unknown[:SUSPECTS - len(suspects)]
    fresh = [SEEDS + SPARE + i for i in range(FRESH)]
    order, off, n = fresh if d.many else [*seeds, *fresh], math.inf, 0
    looks = list(LOOKS_MANY if d.many else LOOKS)
    while looks:
        n = looks[0]
        ks = order[:n]
        batch([_at(d, v, k) for k in ks for v in [d.a, d.base_b, *(d.mixtures[(x.id, side)] for x in suspects for side in "ab")]])
        both = ends(sorted({*seeds, *ks}))
        gap = float(np.mean([b - a for a, b in both]))
        apart = {side: [_against(d, got, x, side, ks) for x in suspects] for side in "ab"}          # each suspect's difference on every seed
        if any(e and len(e) < SEEDS for side in "ab" for e in apart[side]):          # (too few of its runs gave something)
            looks.pop(0)
            if not looks:
                return {"state": "cannot_tell", "sigma": sigma, "gap": gap, "lost": True, "needs": None}
            continue
        measured = [e for side in "ab" for e in apart[side] if e]
        if not d.many:
            sigma = scatter([a for a, _b in both], [b for _a, b in both]) or 0.0
        spread = 0.0 if measured else 2 ** .5 * sigma
        for side in "ab":
            known = [e for e in apart[side] if e]
            if known:
                spread = max(spread, math.sqrt(sum(float(np.var(e, ddof=1)) * (len(e) - 1) for e in known) / sum(len(e) - 1 for e in known)))
        off = max([sure(len(e)) * max(spread, OWN * float(np.std(e, ddof=1))) / len(e) ** .5 for e in measured] or [sure(n) * spread / n ** .5])
        if d.many:
            off = max(off, SURE_MANY * sigma * (2 / n) ** .5)
        if not gap or off > KNOWN[-len(looks)] * abs(gap):
            looks.pop(0)
            continue
        if len(looks) > 1 and any(max(NAMED_RANDOM * abs(gap), off) <= abs(v) < FIRM * abs(gap) for e in measured if (v := _mean(e)) is not None):
            looks.pop(0)
            continue
        one = max(sigma, spread / 2 ** .5)                  # one run's scatter
        once = ONCE * one / (2 ** .5 if d.many else 1)          # (of both sides of an input that ran once; with few inputs each against one run)
        mean = {x.id: (_mean(apart["a"][i]), _mean(apart["b"][i])) for i, x in enumerate(suspects)}
        m, r = len(suspects), len(d.real) - len(suspects)
        noise = one / abs(gap) * math.sqrt(m * (m + 1) / 2 / n + r * (r + 1) / 2)          # (every share of one end is against the same runs)
        r_ = answer([x.id for x in d.real], gap, {**first, **mean}, max(NAMED_RANDOM, off / abs(gap)), [x.id for x in suspects], noise, off / abs(gap))
        loose, seen = _could_undo(r_, once / abs(gap), off / abs(gap) / 2 ** .5)
        if loose:                                           # what was run once could make the sentence false: looked at again, before it is said
            suspects += [x for x in d.real if x.id in loose]
            if len(suspects) > SUSPECTS:
                return {"state": "cannot_tell", "sigma": sigma, "gap": gap, "crowd": len(suspects), "needs": None}
            continue
        if seen or _torn(r_, off / abs(gap)):
            looks.pop(0)
            continue
        if len(r_["sides"]) == 1 and len(suspects) < SUSPECTS:          # it needs another, or another is enough too: looked for among those run once
            rest = [x for x in d.real if x not in suspects]
            if rest:
                suspects += sorted(rest, key=lambda x: -max(abs(v or 0.0) for v in first[x.id]))[:SUSPECTS - len(suspects)]
                continue
        r_["known"] = off / abs(gap)
        if (untried := _untried(r_, max(off / abs(gap), OF_THE_REST * noise))):
            return {"state": "cannot_tell", "sigma": sigma, "gap": gap, "untried": untried, "seeds_run": n, "answer": r_, "needs": None}
        if _partly(r_, off / abs(gap)):
            r_["partly"] = True
        side_once = ONCE * one * (1 if d.many else 2 ** .5) / abs(gap)          # (from one side: it may have made something only with others)
        hidden = [max(abs(x["from_a"]), abs(x["from_b"])) + side_once for x in r_["shares"] if x.get("loose") and x["from_a"] is not None and x["from_b"] is not None]
        if hidden:
            r_["hidden"] = max(hidden)
        return {"state": "done", "sigma": sigma, "gap": gap, "seeds_run": n, "answer": r_}
    return {"state": "cannot_tell", "sigma": sigma, "gap": gap, "gate": STANDS, "off": off / abs(gap) if gap else None, "seeds_run": n, "needs": None}


def _torn(r: Dict[str, Any], off: float) -> bool:
    """One input is named, its two ends are far apart, and not surely so: it may have made it by itself or only with others."""
    x = next((x for x in r["shares"] if x["input"] in r["named"]), None) if r["verdict"] in ("one", "part") else None
    return x is not None and min(x["from_a"], x["from_b"]) < HALF and abs(x["from_a"] - x["from_b"]) > max(TORN, off)


def _untried(r: Dict[str, Any], off: float) -> List[str]:
    """The inputs of which no mixture gave anything, or one of the two did not, when what the others leave unexplained (known to `off`)
    could be theirs and would make the sentence false - or when one that is named was itself tried from one side: the side that is missing
    may say that it needs the other. The sentence is then taken back: what is known of the others stays."""
    rest, bar = max(0.0, r["unexplained"] + off), _bar(r)
    part = [x for x in r["shares"] if None in (x["from_a"], x["from_b"])]
    out = [x["input"] for x in part] if len(part) > 1 and any(x["input"] in r["named"] for x in part) else [
        x["input"] for x in part if x["input"] not in r["named"] and (rest >= bar if x["share"] is None else x["share"] + rest / 2 >= bar - 1e-9)]
    if out:
        sure = [x for x in r["shares"] if x not in part and not x.get("loose") and min(x["from_a"], x["from_b"]) >= HALF and abs(x["from_a"] - x["from_b"]) < HALF]
        if len(sure) == 1 and sure[0]["share"] >= max(abs(x["share"] or 0.0) for x in r["shares"]):          # half or more, from both ends: that much is so whatever the others did
            r.update(verdict="one", named=[sure[0]["input"]], sides=[], alone={sure[0]["input"]: sure[0]["from_a"]}, untried=out)
            return []
        r.update(verdict="none", named=[], sides=[], alone={})
    return out


def _partly(r: Dict[str, Any], off: float) -> bool:
    """Several are named, and their two ends are not known to be alike: that they matter is known, and how much they depend on each other
    is not - "did it" would say of each that it did its part by itself."""
    share = {x["input"]: x for x in r["shares"]}
    both = [share[i] for i in r["named"] if None not in (share[i]["from_a"], share[i]["from_b"])] if r["verdict"] == "several" else []
    return max((abs(x["from_a"] - x["from_b"]) + off for x in both), default=0.0) > ADDS


def _bar(r: Dict[str, Any]) -> float:
    """What an input that is not named has to make for the sentence to be false."""
    share = {x["input"]: x["share"] for x in r["shares"]}
    named = [abs(share[i]) for i in r["named"] if share[i] is not None]
    return named[0] if r["verdict"] in ("one", "part", "oneside") else min([HALF, *named])


def _could_undo(r: Dict[str, Any], once: float, seen: float) -> Tuple[List[str], List[str]]:
    """The inputs that are not named and whose effect, within what is not known of it, would make the sentence false: half of the
    difference or more where no input is named; more than one that is named made, elsewhere. (those run once, those measured); once,
    seen: how far an effect of each kind may be off."""
    most = _bar(r)
    out: Tuple[List[str], List[str]] = ([], [])
    for x in r["shares"]:
        if x["input"] not in r["named"] and x["share"] is not None and x["share"] + (once if x.get("loose") else seen) >= most:
            out[0 if x.get("loose") else 1].append(x["input"])
    return out


def _mean(values: Sequence[float]) -> Optional[float]:
    return float(np.mean(values)) if len(values) else None


def _of_a(d: Design, got: Dict[str, Got], k: int) -> Optional[float]:
    """A on the k-th seed."""
    g = got.get(key(_at(d, d.a, k)))
    return None if g is None else g.value


def _of_b(d: Design, got: Dict[str, Got], k: int) -> Optional[float]:
    """B on the k-th seed, 0: A's own."""
    g = got.get(key(_at(d, d.base_b, k)))
    return None if g is None else g.value


def _against(d: Design, got: Dict[str, Got], x: Input, side: str, ks: Sequence[int]) -> List[float]:
    """What the input did from one side, on each of these seeds that gave it."""
    out = []
    for k in ks:
        g, end = got.get(key(_at(d, d.mixtures[(x.id, side)], k))), (_of_a if side == "a" else _of_b)(d, got, k)
        if g is not None and g.value is not None and end is not None:
            out.append(g.value - end if side == "a" else end - g.value)
    return out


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


def _needs(d: Design, gap: float, sigma: float) -> Optional[int]:
    """How many runs it would take to tell (every run that many times); None: more than is worth saying."""
    n = math.ceil((sure(MOST_SEEDS) * 2 ** .5 * sigma / gap / KNOWN[-1]) ** 2) if gap else 0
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


def _effects(d: Design, got: Dict[str, Got], x: Input, ya: float, yb: Optional[float]) -> Tuple[Optional[float], Optional[float]]:
    """What the input did on A's seed: from A's side, from B's. ya, yb: what A gave, and B on its own seed (what *chance* is measured from)."""
    a, b = (None if v is None else got[key(v)].value for v in (d.mixtures.get((x.id, side)) for side in "ab"))
    end = yb if x.chance else _of_b(d, got, 0)
    return None if a is None else a - ya, None if b is None or end is None else end - b
