"""How a value is written, the same on every screen, in every sentence and in the report (the page's own: frontend/src/sweeps/scales.ts fmtValue; the
decision page's: app/report_assets/decision_view.js fmt0): 4 significant digits - and never fewer than its whole part: 28583, not 28580 or 2.858e+04."""
import math
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

import numpy as np

DIGITS, LONG, SMALL = 4, 1e9, 1e-3


def in_order(v: Any) -> Any:
    """The key a column's values are sorted by: numbers, then words, then none at all (a blank case is a case)."""
    return (2, 0) if v is None or v != v else (1, str(v)) if isinstance(v, str) else (0, v)


def number(v: Any, digits: int = DIGITS) -> str:
    """No trailing zeros; a whole count whole. digits: more of them, where two values would read alike."""
    if v is None or isinstance(v, bool) or not isinstance(v, (int, float, np.integer, np.floating)):
        return "–" if v is None else str(v)
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    x = float(v)
    if not math.isfinite(x):
        return "–"
    if x == 0:
        return "0"
    if abs(x) >= LONG or abs(x) < SMALL:
        m, e = f"{x:.{max(2, digits - 1) if digits > DIGITS else 2}e}".split("e")
        return f"{m}e{int(e):+d}"
    d = _short(x)
    return plain(float(d.quantize(Decimal(1).scaleb(min(0, d.adjusted() - digits + 1)), rounding=ROUND_HALF_UP)))


ALIKE = 7                     # digits a column of the page has (Float32): what differs after them only is one value, whichever way it came


def _short(x: float) -> Decimal:
    """18.715 as a person writes it, not 18.71499999...: half is rounded up, on the page, in a sentence and in the report alike."""
    r = Decimal(repr(x))
    return Decimal(f"{x:.{ALIKE}g}") if abs(x) < 10 ** ALIKE and abs(Decimal(f"{x:.{ALIKE}g}") - r) <= abs(r) * Decimal("1e-7") else r


def fixed(x: float, decimals: int) -> str:
    """With so many decimals, rounded as `number` rounds."""
    return f"{_short(float(x)).quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP):f}"


def plain(x: float) -> str:
    """12.5, 0.001, 100000 - a number with every digit it has."""
    if float(x).is_integer() and abs(x) < 1e15:
        return str(int(x))
    return f"{x:.10g}"
