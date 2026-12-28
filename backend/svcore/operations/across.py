"""Several signals into one, at each moment (the engine lines them up on the first one's samples)."""
import warnings
from typing import Callable

import numpy as np

from svcore.operations.card import Card, Given, Place, Series, same_unit


def _of(plain: Callable, skipping: Callable, empty_is_missing: bool = False):
    """`plain`: C3, a missing input makes the sample missing; `skipping`: the missing inputs are left out ("skip", and
    "legacy": the rule before 1.23). `empty_is_missing`: a sum of nothing is 0 - kept missing (legacy: as it was)."""
    def compute(signals, g: Given) -> Series:
        y = np.vstack([s[1] for s in signals])
        with np.errstate(invalid="ignore"), warnings.catch_warnings():
            if g.policy == "propagate":
                return signals[0][0], plain(y)
            warnings.simplefilter("ignore", RuntimeWarning)          # all-NaN columns: NaN, said by the engine
            r = skipping(y)
        if empty_is_missing and g.policy == "skip":
            r = np.where(np.isfinite(y).any(axis=0), r, np.nan)
        return signals[0][0], r
    return compute


def _named(word: str):
    return lambda n, p: f"{word}({', '.join(n)})"


RULES = frozenset({"nan", "hold", "turns"})

CARDS = (
    Card(id="mean", label={"en": "Mean", "he": "ממוצע"}, takes="many", order=10,
         compute=_of(lambda y: np.mean(y, axis=0), lambda y: np.nanmean(y, axis=0)), name=_named("mean"), unit=same_unit,
         offered={"selection": Place(20, {"en": "Mean of the {n}", "he": "ממוצע {n}"}, title={"en": "Mean of the selected", "he": "ממוצע הנבחרים"}, find={"en": "mean average", "he": "ממוצע"}, help={"en": "A new signal: their mean at each moment.", "he": "סיגנל חדש: הממוצע שלהם בכל רגע."})}, rules=RULES),
    Card(id="sum", label={"en": "Sum", "he": "סכום"}, takes="many", order=20,
         compute=_of(lambda y: np.sum(y, axis=0), lambda y: np.nansum(y, axis=0), True), name=_named("sum"), unit=same_unit,
         offered={"selection": Place(10, {"en": "Sum of the {n}", "he": "סכום {n}"}, title={"en": "Sum of the selected", "he": "סכום הנבחרים"}, find={"en": "sum total add", "he": "סכום סך הכול חיבור"}, help={"en": "A new signal: the sum of the selected.", "he": "סיגנל חדש: סכום הנבחרים."})}, rules=RULES),
    Card(id="min", label={"en": "Minimum", "he": "מינימום"}, takes="many", order=30,
         compute=_of(lambda y: np.min(y, axis=0), lambda y: np.nanmin(y, axis=0)), name=_named("min"), unit=same_unit, rules=RULES),
    Card(id="max", label={"en": "Maximum", "he": "מקסימום"}, takes="many", order=40,
         compute=_of(lambda y: np.max(y, axis=0), lambda y: np.nanmax(y, axis=0)), name=_named("max"), unit=same_unit, rules=RULES),
    Card(id="norm", label={"en": "Vector magnitude (‖·‖)", "he": "גודל וקטור (‖·‖)"}, takes="many", order=50,
         compute=_of(lambda y: np.sqrt(np.sum(y * y, axis=0)), lambda y: np.sqrt(np.nansum(y * y, axis=0)), True), name=lambda n, p: f"‖{', '.join(n)}‖", unit=same_unit,
         offered={"selection": Place(30, {"en": "Magnitude ‖·‖ of the {n}", "he": "גודל ‖·‖ של {n} הסיגנלים"}, title={"en": "Magnitude ‖·‖ of the selected", "he": "גודל ‖·‖ של הנבחרים"}, find={"en": "magnitude norm length vector", "he": "גודל נורמה אורך וקטור"}, help={"en": "A new signal: the vector's length.", "he": "סיגנל חדש: אורך הווקטור."}, main=True), "together": Place(20)}, rules=RULES),
    # TR19: RMS across the signals
    Card(id="rmsof", label={"en": "RMS across (√ mean of squares)", "he": "RMS על פני הסיגנלים (√ ממוצע הריבועים)"}, takes="many", order=60,
         compute=_of(lambda y: np.sqrt(np.mean(y * y, axis=0)), lambda y: np.sqrt(np.nanmean(y * y, axis=0))), name=_named("rms"), unit=same_unit,
         offered={"selection": Place(40, {"en": "RMS across the {n}", "he": "RMS על פני {n} הסיגנלים"}, title={"en": "RMS across the selected", "he": "RMS על פני הנבחרים"}, find={"en": "rms root mean square", "he": "שורש ממוצע ריבועים"}, help={"en": "A new signal: their RMS at each moment.", "he": "סיגנל חדש: ה-RMS שלהם בכל רגע."}, command="sel-rms"), "together": Place(30)}, rules=RULES),
)
