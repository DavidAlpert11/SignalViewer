"""The card of an operation on signals (ARCH-3): everything the app knows about it, in one place.

The menus, *Create*, Ctrl+K, *Make also for*, the CLI, the computing, the name and the unit of the result read the card;
none of them names an operation by itself. A new operation = one file in this folder with a `CARD` (or `CARDS`), and its
test. docs/dev/ARCHITECTURE.md, *The card of an operation*, says what each field does; `derivative.py` is the pattern.

A card never changes a saved recipe: `id` is what sessions and templates hold (`op`), a param's name what they hold in
`params` - neither is ever renamed. A default that decides the numbers is written into every new recipe (app/store.py).
"""
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Sequence, Tuple

import numpy as np

Series = Tuple[np.ndarray, np.ndarray]
Words = Dict[str, str]                      # {"en": ..., "he": ...}: both, always (a test holds it)


def num(v: Any) -> str:
    """A number as it is written in a formula, whole and exact: 50, 0.25, 1234567 (":g" would cut the last)."""
    f = float(v)
    return str(int(f)) if f.is_integer() and abs(f) < 1e15 else repr(f)


class OpError(ValueError):
    """An operation that cannot be done, said in words for the user."""


@dataclass(frozen=True)
class Option:
    """One thing a person may set. `key`: its name in `params`. `kind`: "number", "choice", or the name of a control the
    panel has of its own ("update": of which samples - every one, a rate, a flag signal)."""
    key: str
    label: Words
    kind: str = "number"
    default: Any = None                     # None: the panel's own ("auto") - what `auto` names
    auto: Optional[str] = None              # "window" (10 samples of the signal), "cutoff" (from its rate)
    unit: str = ""
    min: Optional[float] = None
    choices: Tuple[Tuple[str, Words], ...] = ()
    hint: Optional[Words] = None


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
    compute: Callable[[List[Series], Given], Series]
    name: Callable[[List[str], Dict[str, Any]], str]                       # the name of the result from its sources' names
    unit: Callable[[Sequence[Optional[str]], Dict[str, Any]], Optional[str]]  # the unit of the result; None: not known for sure
    options: Tuple[Option, ...] = ()
    hint: Optional[Words] = None
    # as a change made ON the signal (the ƒ steps, frontend transforms.ts): {expr | scale | offset | dt | unit}, `expr` in x.
    # None: the operation makes only a new signal
    step: Optional[Callable[[Dict[str, Any]], Optional[Dict[str, Any]]]] = None
    # where it is offered besides Create: "quick" (Create signal ▸ of the menus and, through it, Ctrl+K)
    offered: FrozenSet[str] = frozenset()
    # the rules of the engine it is under: "nan" (missing-data policy), "hold" (states held), "sampling" (time | samples),
    # "angle" (an angle that wraps is made continuous first), "wrapback" (and the result wrapped again), "timed" (a wrong
    # time of the file changes it)
    rules: FrozenSet[str] = field(default_factory=frozenset)
    editable: bool = True                   # *Edit how it is made* can fill Create with it again
