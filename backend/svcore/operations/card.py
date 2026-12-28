"""The card of an operation on signals (ARCH-3): everything the app knows about it, in one place.

The menus, *Create*, the Change dialog, Ctrl+K, *Make also for*, the CLI, the computing, the name and the unit of the
result read the card; none of them names an operation by itself. A new operation = one file in this folder with a `CARD`
(or `CARDS`), and its test. docs/dev/ARCHITECTURE.md, *The card of an operation*, says what each field does;
`derivative.py` is the pattern.

A card never changes a saved recipe: `id` is what sessions and templates hold (`op`), a param's name what they hold in
`params` - neither is ever renamed. A default that decides the numbers is written into every new recipe (app/store.py).
"""
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Callable, Dict, FrozenSet, List, Mapping, Optional, Sequence, Tuple, Union

import numpy as np

Series = Tuple[np.ndarray, np.ndarray]
Words = Dict[str, str]                      # {"en": ..., "he": ...}: both, always (a test holds it)
Units = Sequence[Optional[str]]


def num(v: Any) -> str:
    """A number as it is written in a formula, whole and exact: 50, 0.25, 1234567, 0.00001, 1.5e-7 - as the UI always wrote
    it (JavaScript's own way), so a change made before and after reads the same."""
    f = float(v)
    if f == 0:
        return "0"
    a = abs(f)
    if a >= 1e21 or a < 1e-6:
        m, e = repr(f).split("e") if "e" in repr(f) else f"{f:e}".split("e")
        return f"{m[:-2] if m.endswith('.0') else m}e{'+' if int(e) > 0 else '-'}{abs(int(e))}"
    s = format(Decimal(repr(f)), "f")
    return s[:-2] if s.endswith(".0") else s


def same_unit(units: Units, params: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """The unit of an operation that keeps it: the sources' own, when they have one and the same."""
    return units[0] if units and units[0] and len(set(units)) == 1 else None


class OpError(ValueError):
    """An operation that cannot be done, said in words for the user."""


def overlap(signals: Sequence[Series]) -> np.ndarray:
    """The first signal's samples inside the time all sources share - the output time base."""
    t_base = np.asarray(signals[0][0], dtype=np.float64)
    t0, t1 = max(s[0][0] for s in signals), min(s[0][-1] for s in signals)
    if t1 <= t0:
        raise OpError("The signals do not overlap in time.")
    return t_base[np.searchsorted(t_base, t0, "left"):np.searchsorted(t_base, t1, "right")]


@dataclass(frozen=True)
class Option:
    """One thing a person may set. `key`: its name in `params`. `kind`: "number", "choice", "toggle" (on: its one choice,
    off: the default), or the name of a control the panel has of its own ("update": of which samples - every one, a rate, a
    flag signal; "expression": a text in x)."""
    key: str
    label: Words
    kind: str = "number"
    default: Any = None
    auto: Optional[str] = None              # the panel starts from the signal's own: "window" (10 of its samples), "cutoff" (from its rate)
    unit: str = ""
    min: Optional[float] = None
    choices: Tuple[Tuple[str, Words], ...] = ()
    hint: Optional[Words] = None


@dataclass(frozen=True)
class Place:
    """Where an operation is offered besides Create, and how it reads there."""
    order: int
    label: Optional[Words] = None           # {n}: how many are selected. None: "together" as "selection"; else the card's label, or over two what it makes of the names
    title: Optional[Words] = None           # Ctrl+K, while nothing it can act on is selected. None: the card's label
    find: Optional[Words] = None            # the other words Ctrl+K finds it by
    help: Optional[Words] = None            # Ctrl+K's one line. None: the card's hint
    fits: Tuple[str, ...] = ()              # only for signals known to be in one of these units (radians for "to degrees")
    ask: Optional[Tuple[str, Words]] = None    # an option asked for by a press there: its key, and the words of the question
    main: bool = False                      # stays in the menu itself when the menu has no room for all its rows
    command: str = ""                       # its id in Ctrl+K where that is not sel-<id> (kept: the last ones used are saved by it)


@dataclass
class Given:
    """What the engine (svcore/analysis.py) hands a card's `compute` beside the signals."""
    params: Dict[str, Any]
    report: Dict[str, Any]                  # what was done about missing values, said with the result (C3)
    policy: str                             # the missing-data policy (params.nan), for a card with "nan"
    align: Callable[..., np.ndarray]        # align(t, ts, ys, method): a series read at other times


@dataclass(frozen=True)
class Card:
    id: str                                 # `op` in a recipe: never renamed
    label: Words
    takes: str                              # "one" | "two" | "many": the kind of Create it is in
    order: int                              # its place in the lists of that kind
    # float64 series in, a series out. Two and many with the rule "hold" come lined up, on the same times
    compute: Optional[Callable[[List[Series], Given], Series]] = None
    name: Callable[[List[str], Dict[str, Any]], str] = lambda n, p: ""     # the name of the result from its sources' names
    unit: Callable[[Units, Dict[str, Any]], Optional[str]] = lambda u, p: None  # the unit of the result; None: not known for sure
    # instead of the three: a new signal of it is this formula in x, kept in the recipe as that (`expr`): its name, its unit
    # and its numbers are the formula's. A text with {option} in it, or a function; None from it: nothing to do ("x")
    formula: Union[str, Callable[[Dict[str, Any]], Optional[str]], None] = None
    options: Tuple[Option, ...] = ()
    hint: Optional[Words] = None
    # as a change made ON the signal (the ƒ steps, frontend transforms.ts): {expr | scale | offset | dt | unit}, `expr` in x;
    # a text: the expr, with {option} in it. None: the operation makes only a new signal
    step: Union[str, Callable[[Dict[str, Any]], Optional[Dict[str, Any]]], None] = None
    # where it is offered besides Create: "quick" (Create signal ▸ of the menus and, through it, Ctrl+K), "selection" (the
    # first rows of a selection's menu, and Ctrl+K), "swapped" (the same with B before A), "together" (Create signal ▸ of
    # several), "change" (the Change dialog)
    offered: Mapping[str, Place] = field(default_factory=dict)
    # the rules of the engine it is under: "nan" (missing-data policy), "running" (a missing value reaches all after it),
    # "hold" (its sources lined up, a state held), "sampling" (time | samples), "angle" (an angle that wraps is made
    # continuous first), "wrapback" (and the result wrapped again), "turns" (an angle that wraps is only told of), "wrap" (a
    # difference of two angles the short way round), "per" (a rate per hour counts in hours), "timed" (a wrong time of the
    # file changes it), "error" (what it gives is an error of A against B)
    rules: FrozenSet[str] = field(default_factory=frozenset)
    editable: bool = True                   # *Edit how it is made* can fill Create with it again
    components: Optional[Tuple[int, int]] = None    # one result for each source (params.axis), made as a group: how many it takes
    needs: Optional[Words] = None           # said when the count is another
