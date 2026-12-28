"""The derivative in time - the pattern of a card (ARCH-3)."""
from typing import List

import numpy as np

from svcore.operations import updates
from svcore.operations.card import Card, Given, Place, Series, num
from svcore.units import per_second


def _compute(signals: List[Series], g: Given) -> Series:
    t, y = signals[0]
    of = updates.of_updates("derivative", signals, g, t, y)
    if of is not None:
        return t, of
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.gradient(y, t)
    r[~np.isfinite(r)] = np.nan
    return t, r


CARD = Card(
    id="derivative", label={"en": "Derivative (d/dt)", "he": "נגזרת (d/dt)"}, takes="one", order=10,
    compute=_compute,
    name=lambda n, p: f"derivative({n[0]}{updates.said(n, p)})",
    unit=lambda u, p: per_second(u[0]) if u[0] else None,
    options=(updates.UPDATE,),
    step=lambda p: {"expr": f"deriv(x, {num(p['hz'])})" if p.get("hz") else "deriv(x)"},
    offered={"quick": Place(10, find={"en": "derivative", "he": "נגזרת"}), "change": Place(30)},
    rules=frozenset({"angle", "timed"}),
)
