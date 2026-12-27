"""The largest value so far: at each sample the maximum of all up to it (a missing sample stays missing)."""
import numpy as np

from svcore.operations.card import Card, Place, same_unit


def _so_far(signals, g):
    t, y = signals[0]
    r = np.fmax.accumulate(y)
    r[~np.isfinite(y)] = np.nan
    return t, r


CARD = Card(
    id="cummax", label={"en": "Largest so far (cumulative maximum)", "he": "הגדול עד כה (מקסימום מצטבר)"}, takes="one", order=85,
    compute=_so_far, name=lambda n, p: f"cummax({n[0]})", unit=same_unit,
    offered={"quick": Place(30)},
)
