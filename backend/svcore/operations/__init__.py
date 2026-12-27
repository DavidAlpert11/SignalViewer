"""The operations on signals, a card each (card.py). Every module of this folder with a `CARD` or `CARDS` is read - a new
operation is a new file here and is known everywhere at once (the packages take every module: SignalViewer.spec)."""
import importlib
import pkgutil
from typing import Any, Dict, FrozenSet, List, Optional

from svcore.operations.card import Card, Given, OpError, Option, Series

__all__ = ["Card", "Given", "OpError", "Option", "Series", "CARDS", "card", "ids", "with_rule", "public"]


def _read() -> Dict[str, Card]:
    out: Dict[str, Card] = {}
    for m in pkgutil.iter_modules(__path__):
        mod = importlib.import_module(f"{__name__}.{m.name}")
        for c in (*getattr(mod, "CARDS", ()), *([mod.CARD] if hasattr(mod, "CARD") else [])):
            if c.id in out:
                raise ValueError(f"two cards of the operation {c.id!r} (svcore/operations)")
            out[c.id] = c
    return dict(sorted(out.items(), key=lambda kv: (("one", "two", "many").index(kv[1].takes), kv[1].order, kv[0])))


CARDS: Dict[str, Card] = _read()


def card(op: str) -> Optional[Card]:
    return CARDS.get(op)


def ids(takes: str) -> FrozenSet[str]:
    return frozenset(c.id for c in CARDS.values() if c.takes == takes)


def with_rule(rule: str) -> FrozenSet[str]:
    return frozenset(c.id for c in CARDS.values() if rule in c.rules)


def public() -> List[Dict[str, Any]]:
    """The cards as the UI and the CLI read them (GET /api/operations): all but the computing."""
    return [{"id": c.id, "label": c.label, "hint": c.hint, "takes": c.takes, "order": c.order, "offered": sorted(c.offered),
             "rules": sorted(c.rules), "editable": c.editable, "in_place": c.step is not None,
             "options": [{"key": o.key, "label": o.label, "kind": o.kind, "default": o.default, "auto": o.auto, "unit": o.unit, "min": o.min,
                          "choices": [{"value": v, "label": w} for v, w in o.choices], "hint": o.hint} for o in c.options]}
            for c in CARDS.values()]
