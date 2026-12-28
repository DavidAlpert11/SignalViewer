"""One signal, sample by sample: its absolute value, its negative, 0 to 1, k·x + c - and its own expression in x."""
import numpy as np

from svcore.operations.card import Card, Option, Place, same_unit


def _normalized(signals, g):
    t, y = signals[0]
    lo, hi = np.nanmin(y), np.nanmax(y)
    return t, (y - lo) / (hi - lo) if hi > lo else np.zeros_like(y)


def _affine_name(n, p):
    k, c = float(p.get("gain", 1) or 0), float(p.get("bias", 0) or 0)
    g = "" if k == 1 else ("−" if k == -1 else f"{k:g}×")
    b = "" if c == 0 else (f" + {c:g}" if c > 0 else f" − {-c:g}")
    return f"{g}{n[0]}{b}"


def _typed(p):
    return str(p.get("expr") or "").strip() or None


CARDS = (
    Card(id="abs", label={"en": "Absolute value", "he": "ערך מוחלט"}, takes="one", order=30,
         compute=lambda s, g: (s[0][0], np.abs(s[0][1])), name=lambda n, p: f"|{n[0]}|", unit=same_unit, step="abs(x)",
         offered={"change": Place(10, {"en": "Absolute value — abs(x)", "he": "ערך מוחלט — abs(x)"})}),
    Card(id="negate", label={"en": "Negate", "he": "היפוך סימן"}, takes="one", order=40,
         compute=lambda s, g: (s[0][0], -s[0][1]), name=lambda n, p: f"−{n[0]}", unit=same_unit, step="-x",
         offered={"change": Place(20, {"en": "Negate — −x", "he": "היפוך סימן — −x"})}),
    Card(id="normalize", label={"en": "Normalize to 0–1", "he": "נרמול ל-0–1"}, takes="one", order=50,
         compute=_normalized, name=lambda n, p: f"norm01({n[0]})", unit=lambda u, p: None, step="norm01(x)"),
    Card(id="affine", label={"en": "Gain and offset (k·x + c)", "he": "הגבר והיסט (k·x + c)"}, takes="one", order=60,
         compute=lambda s, g: (s[0][0], s[0][1] * float(g.params.get("gain", 1)) + float(g.params.get("bias", 0))), name=_affine_name,
         # a gain / offset: the unit kept only for a plain offset
         unit=lambda u, p: u[0] if float(p.get("scale", p.get("gain", 1)) or 1) == 1 else None,
         options=(Option("gain", {"en": "k", "he": "k"}, default=1), Option("bias", {"en": "c", "he": "c"}, default=0)),
         offered={"quick": Place(40, {"en": "× a number…", "he": "× מספר…"}, find={"en": "multiply by a number scale gain times", "he": "כפל במספר הגבר"}, ask=("gain", {"en": "Multiply by", "he": "לכפול ב"}))},
         step=lambda p: {"scale": 1 if p.get("gain") is None else p["gain"], "offset": 0 if p.get("bias") is None else p["bias"]}),
    Card(id="exprx", label={"en": "Expression in x…", "he": "ביטוי ב-x…"}, takes="one", order=110,
         options=(Option("expr", {"en": "Expression in x (and t)", "he": "ביטוי ב-x (וב-t)"}, kind="expression", default="x * 8"),),
         step=lambda p: {"expr": _typed(p)} if _typed(p) else None, formula=_typed),
)
