"""MR1 / MR2 (2026-12-16): THE palette of lines and recordings, for everything the backend draws or colours by itself
(the ready reports, [[...]] parts, the command line and the Python API, templates applied without the app, the
recordings' colours in app/store.py). The same list, in the same order, as the app's TRACE_COLORS
(frontend/src/store/model.ts) - tests/test_palette.py reads the TypeScript constant and compares.

The app's rule (frontend store/selectors.ts colorLines): lines of ONE recording are coloured by the signal's name;
lines of TWO OR MORE recordings take the recording's colour and a line style by name (AUTO_STYLES, never "dash" - a
setpoint's). A plot the backend makes follows the same rule through `color_by_recording`."""
import re
from typing import Callable, Dict, List, Optional, Tuple

# blue, vermilion, green, purple, sky blue, amber, then deeper magenta, green, red and violet (see model.ts)
TRACE_COLORS: Tuple[str, ...] = ("#1F6FC5", "#D55E00", "#00936B", "#8E5CD9", "#3C9BD4", "#C98600", "#A03582",
                                 "#1C7142", "#BA2604", "#791AF9")
# units.ts UNIT: a bracket with a letter or a unit symbol after the name ("imu[1]" is not a unit)
_UNIT = re.compile(r"\s*[\[(]([^\[\]()]*[A-Za-z%°µΩ‰/][^\[\]()]*)[\])]\s*$")
# the styles of the names in a plot of several recordings, in the order the names came (selectors.ts AUTO_STYLES)
AUTO_STYLES: Tuple[str, ...] = ("solid", "dot", "dashdot", "longdash")


def color(k: int) -> str:
    """The k-th colour of the palette (it repeats)."""
    return TRACE_COLORS[k % len(TRACE_COLORS)]


def _key(sid: str) -> str:
    """The name that makes two recordings' signals "the same signal" (the app's sameSignalKey: no file, no unit)."""
    return _UNIT.sub("", sid.split("/", 1)[-1])


def color_by_recording(lines: List[dict], recording: Callable[[str], Optional[Tuple[str, str]]], styles: bool = True) -> bool:
    """MR2 on a plot the backend makes: when its lines (not states) come from two or more recordings, each takes its
    recording's colour and a style by name; a colour given with `colorSet` and a style already given stay (the runs
    that differ in one colour, a setpoint dashed, a limit dotted).
    `recording(sid)` -> (recording id, its colour) or None (an inline series, a derived signal). `styles`: False for
    a plot that is not over time (the app draws the styles only there). True: recoloured."""
    recs: Dict[int, Tuple[str, str]] = {}
    for k, s in enumerate(lines):
        if s.get("state"):
            continue
        r = recording(str(s.get("id") or ""))
        if r:
            recs[k] = r
    if len({r[0] for r in recs.values()}) < 2:
        return False
    names: List[str] = []
    for k in recs:
        n = _key(str(lines[k]["id"]))
        if n not in names:
            names.append(n)
    for k, (_rid, col) in recs.items():
        s = lines[k]
        if col and not s.get("colorSet"):            # a colour with a meaning (the different runs, a limit) stays
            s["color"] = col
        if styles and not s.get("style"):
            st = AUTO_STYLES[names.index(_key(str(s["id"]))) % len(AUTO_STYLES)]
            if st != "solid":
                s["style"], s["styleAuto"] = st, True
    return True
