"""The operations on signals, a card each (card.py). Every module of this folder with a `CARD` or `CARDS` is read - a new
operation is a new file here and is known everywhere at once (the packages take every module: SignalViewer.spec)."""
import importlib
import pkgutil
import re
from typing import Any, Dict, FrozenSet, List, Optional, Tuple

from svcore.operations.card import Card, Given, OpError, Option, Place, Series, num

__all__ = ["Card", "Given", "OpError", "Option", "Place", "Series", "CARDS", "card", "ids", "with_rule", "step", "recipe", "public"]


def _read() -> Dict[str, Card]:
    out: Dict[str, Card] = {}
    for m in pkgutil.iter_modules(__path__):
        mod = importlib.import_module(f"{__name__}.{m.name}")
        for c in (*getattr(mod, "CARDS", ()), *([mod.CARD] if hasattr(mod, "CARD") else [])):
            if c.id in out:
                raise ValueError(f"two cards of the operation {c.id!r} (svcore/operations)")
            if (c.compute is None) == (c.formula is None):
                raise ValueError(f"the operation {c.id!r} is computed or is a formula: one of the two (svcore/operations)")
            out[c.id] = c
    return dict(sorted(out.items(), key=lambda kv: (("one", "two", "many").index(kv[1].takes), kv[1].order, kv[0])))


CARDS: Dict[str, Card] = _read()


def card(op: str) -> Optional[Card]:
    return CARDS.get(op)


def ids() -> FrozenSet[str]:
    """The operations a recipe can hold (one that is a formula is kept as `expr`)."""
    return frozenset(c.id for c in CARDS.values() if c.compute)


def with_rule(rule: str) -> FrozenSet[str]:
    return frozenset(c.id for c in CARDS.values() if rule in c.rules)


def _filled(text: str, c: Card, params: Dict[str, Any]) -> str:
    """A step's or a formula's text with its options in it: those given, else their defaults (a window of 0 is none)."""
    for o in c.options:
        v = params.get(o.key)
        if v is None or (o.auto == "window" and not float(v) > 0):
            v = o.default
        text = text.replace("{" + o.key + "}", num(v) if o.kind == "number" else str(v))
    return text


def step(c: Card, params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The operation as a change made on the signal itself; None: there is none (or nothing to do)."""
    if isinstance(c.step, str):
        return {"expr": _filled(c.step, c, params)}
    return c.step(params) if c.step else None


def recipe(c: Card, params: Dict[str, Any], name: str = "") -> Tuple[str, Dict[str, Any]]:
    """What a new signal of it is kept as: the operation itself, or - one that is a formula in x - that formula, x the signal `name`."""
    if c.formula is None:
        return c.id, params
    f = (_filled(c.formula, c, params) if isinstance(c.formula, str) else c.formula(params)) or "x"
    return "expr", {"expr": _x(f, "v0"), "text": _x(f, "{" + name + "}")}


def _x(formula: str, by: str) -> str:
    return re.sub(r"\bx\b", lambda _m: by, formula, flags=re.ASCII)


def _change(c: Card) -> Optional[str]:
    """The Change dialog's formula in x, {option} where a person types a number."""
    if "change" not in c.offered:
        return None
    return c.step if isinstance(c.step, str) else (step(c, {}) or {}).get("expr")


def public() -> List[Dict[str, Any]]:
    """The cards as the UI and the CLI read them (GET /api/operations): all but the computing."""
    return [{"id": c.id, "label": c.label, "hint": c.hint, "needs": c.needs, "takes": c.takes, "order": c.order,
             # what it makes of its sources' names: "{A} − {B}", "mean({A})" with the names, a comma between them, for {A}
             "reads": c.name(["{A}", "{B}"] if c.takes == "two" else ["{A}"], {}) or None,
             "offered": {k: {"order": p.order, "label": p.label, "title": p.title, "find": p.find, "help": p.help, "command": p.command,
                             "fits": list(p.fits), "ask": p.ask and {"key": p.ask[0], "label": p.ask[1]}, "main": p.main} for k, p in c.offered.items()},
             "rules": sorted(c.rules), "editable": c.editable and c.compute is not None, "formula": c.formula is not None, "in_place": c.step is not None, "change": _change(c),
             "components": c.components and list(c.components),
             "options": [{"key": o.key, "label": o.label, "kind": o.kind, "default": o.default, "auto": o.auto, "unit": o.unit, "min": o.min,
                          "choices": [{"value": v, "label": w} for v, w in o.choices], "hint": o.hint} for o in c.options]}
            for c in CARDS.values()]
