"""Two signals, A and B, on A's samples (the engine lines them up)."""
from typing import Callable

import numpy as np

from svcore.operations.card import Card, Place, Series, Words, same_unit


def _of(f: Callable[[np.ndarray, np.ndarray], np.ndarray]):
    def compute(signals, g) -> Series:
        (t, a), (_, b) = signals
        with np.errstate(divide="ignore", invalid="ignore"):
            return t, f(a, b)
    return compute


def _reads(sign: str) -> Words:
    return {"en": f"A {sign} B", "he": f"A {sign} B"}


HELD = frozenset({"hold"})

CARDS = (
    Card(id="sub", label=_reads("−"), takes="two", order=10,
         compute=_of(lambda a, b: a - b), name=lambda n, p: f"{n[0]} − {n[1]}", unit=same_unit,
         offered={"selection": Place(10, title={"en": "A − B (difference)", "he": "A − B (הפרש)"}, find={"en": "difference subtract minus delta a-b error", "he": "הפרש חיסור פחות מינוס שגיאה"}, help={"en": "A new signal: the first selected minus the second.", "he": "סיגנל חדש: הראשון שנבחר פחות השני."}),
                  "swapped": Place(20, title={"en": "B − A (difference)", "he": "B − A (הפרש)"}, find={"en": "difference subtract minus delta b-a reverse", "he": "הפרש חיסור הפוך"}, help={"en": "A new signal: the second minus the first.", "he": "סיגנל חדש: השני פחות הראשון."}),
                  "together": Place(10)},
         rules=HELD | {"wrap", "error"}),
    Card(id="add", label=_reads("+"), takes="two", order=20,
         compute=_of(lambda a, b: a + b), name=lambda n, p: f"{n[0]} + {n[1]}", unit=same_unit,
         offered={"selection": Place(30, title={"en": "A + B (sum)", "he": "A + B (סכום)"}, find={"en": "add sum plus", "he": "חיבור סכום פלוס"}, help={"en": "A new signal: their sum.", "he": "סיגנל חדש: הסכום שלהם."})}, rules=HELD),
    Card(id="mul", label=_reads("×"), takes="two", order=30,
         compute=_of(lambda a, b: a * b), name=lambda n, p: f"{n[0]} × {n[1]}", unit=lambda u, p: None,
         offered={"selection": Place(40, title={"en": "A × B (product)", "he": "A × B (מכפלה)"}, find={"en": "multiply product times", "he": "כפל מכפלה"}, help={"en": "A new signal: their product.", "he": "סיגנל חדש: המכפלה שלהם."})}, rules=HELD),
    Card(id="div", label=_reads("÷"), takes="two", order=40,
         compute=_of(lambda a, b: np.where(b != 0, a / np.where(b == 0, 1, b), np.nan)), name=lambda n, p: f"{n[0]} ÷ {n[1]}", unit=lambda u, p: None,
         offered={"selection": Place(50, title={"en": "A ÷ B (ratio)", "he": "A ÷ B (יחס)"}, find={"en": "divide ratio quotient", "he": "חילוק יחס מנה"}, help={"en": "A new signal: their ratio.", "he": "סיגנל חדש: היחס ביניהם."})}, rules=HELD),
    Card(id="absdiff", label={"en": "|A − B|", "he": "|A − B|"}, takes="two", order=50,
         compute=_of(lambda a, b: np.abs(a - b)), name=lambda n, p: f"|{n[0]} − {n[1]}|", unit=same_unit,
         offered={"selection": Place(60, title={"en": "|A − B| (absolute difference)", "he": "|A − B| (הפרש מוחלט)"}, find={"en": "absolute difference abs", "he": "הפרש מוחלט ערך מוחלט"}, help={"en": "A new signal: the absolute difference.", "he": "סיגנל חדש: ההפרש המוחלט."})}, rules=HELD | {"error"}),
)
