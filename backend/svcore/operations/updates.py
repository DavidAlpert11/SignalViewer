"""The samples a derivative or an integral is of (owner, 2026-11-03): params.update {"hz": rate} or {"flag": true} with the
flag the second source; absent: every sample. Shared by the two cards (no card here)."""
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from svcore.operations.card import Given, OpError, Option, Series
from svcore.ops import on_updates

UPDATE = Option("update", {"en": "Updates of the signal", "he": "עדכוני הסיגנל"}, kind="update")


def said(n: List[str], p: Dict[str, Any]) -> str:
    """In the result's name: ", 10 Hz" or ", when FLAG"."""
    u = p.get("update") or {}
    if u.get("flag") and len(n) > 1:
        return f", when {n[1]}"
    if u.get("hz"):
        return f", {float(u['hz']):g} Hz"
    return ""


def _of(signals: List[Series], g: Given, t: np.ndarray) -> Optional[Tuple[Optional[float], Optional[np.ndarray]]]:
    u = g.params.get("update") or {}
    if u.get("flag"):
        if len(signals) != 2:
            raise OpError("Choose the signal that is 1 when this one updates.")
        tf, yf = signals[1]
        return None, g.align(t, np.asarray(tf, dtype=np.float64), np.asarray(yf, dtype=np.float64), "nearest")
    if u.get("hz") is not None:
        hz = float(u["hz"] or 0)
        if not hz > 0:
            raise OpError("Enter the signal's rate, above 0 Hz.")
        return hz, None
    return None


def of_updates(op: str, signals: List[Series], g: Given, t: np.ndarray, y: np.ndarray) -> Optional[np.ndarray]:
    """The derivative / integral of the updates alone; None: of every sample."""
    upd = _of(signals, g, t)
    if upd is None:
        return None
    try:
        return on_updates(t, y, op, *upd)
    except ValueError as e:
        raise OpError(str(e)) from None
