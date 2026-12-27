"""Q102 (owner, 2026-10-26): a noisy position or velocity smoothed as a whole - its 2-3 components on one time base, each
a moving average over a window in SECONDS (the same smoothing whatever the sample rate), centred (no lag). As with
"frame", one derived signal per component (params.axis). params["kind"] "lla": the sources are latitude, longitude
(degrees) [, altitude]; the longitude is unwrapped first so a track across +-180 is not averaged through 0. A window
never reaches across a gap in the data (a step over 10x the usual one): the two sides are smoothed apart.
Angles (attitude) are not smoothed here - an average of angles or quaternions needs other maths."""
from typing import Any, Dict, List

import numpy as np

from svcore.operations.card import Card, Given, OpError, Option, Series, overlap
from svcore.ops import time_moving_average, unwrapped


def _name(n: List[str], p: Dict[str, Any]) -> str:
    axis = int(p.get("axis", 0) or 0)
    me = n[axis] if 0 <= axis < len(n) else "?"
    return f"smooth({me}, {float(p.get('window', 0) or 0):g} s)"


def _unit(u, p):
    k = int(p.get("axis", 0) or 0)
    return u[k] if k < len(u) else None


def _compute(signals: List[Series], g: Given) -> Series:
    p = g.params
    kind = p.get("kind", "vector")
    if kind not in ("vector", "lla"):
        raise OpError("Choose what is smoothed: a vector (position or velocity components) or latitude / longitude.")
    if not 1 <= len(signals) <= 3 or (kind == "lla" and len(signals) < 2):
        raise OpError("Vector smoothing takes the 2 or 3 components of one vector"
                      + (" (latitude, longitude, and the altitude if there is one)." if kind == "lla" else "."))
    try:
        window = float(p.get("window") or 0)
    except (TypeError, ValueError):
        window = 0.0
    if not np.isfinite(window) or window <= 0:
        raise OpError("Enter a smoothing window above 0 seconds.")
    axis = p.get("axis", 0)
    if axis not in range(len(signals)):
        raise OpError(f"The output component must be 0 to {len(signals) - 1}.")
    rows = list(signals)
    if kind == "lla":
        rows[1] = (rows[1][0], unwrapped(rows[1][1], 360.0))
    t = overlap(rows)
    out = time_moving_average(t, g.align(t, rows[axis][0], rows[axis][1], p.get("alignment", "linear")), window)
    if kind == "lla" and axis == 1:                          # back to -180..180
        out = (out + 180.0) % 360.0 - 180.0
    return t, out


CARD = Card(
    id="vecsmooth", label={"en": "Smooth a vector (window in s)", "he": "החלקת וקטור (חלון בשניות)"}, takes="many", order=70, components=(2, 3),
    compute=_compute, name=_name, unit=_unit,
    options=(Option("window", {"en": "Window (s)", "he": "חלון (ש׳)"}, default=1, unit="s", min=0),
             Option("kind", {"en": "Latitude / longitude [/ altitude]", "he": "רוחב / אורך [/ גובה]"}, kind="toggle", default="vector", choices=(("lla", {"en": "Latitude / longitude [/ altitude]", "he": "רוחב / אורך [/ גובה]"}),))),
    hint={"en": "Each component: a centred average over the window, in seconds (the same at any sample rate); never across a gap in the data. One new signal per component.", "he": "כל רכיב: ממוצע ממורכז על פני החלון, בשניות (אותה החלקה בכל קצב דגימה); אף פעם לא על פני פער בנתונים. סיגנל חדש לכל רכיב."}, needs={"en": "Choose the 2 or 3 components of one vector (a position or a velocity).", "he": "בחרו 2 או 3 רכיבים של וקטור אחד (מיקום או מהירות)."},
    rules=frozenset({"timed"}), editable=False,
)
