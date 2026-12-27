"""The integral in time: from the first sample, trapezoids (svcore/ops.cumulative_trapezoid)."""
from typing import Any, Dict, List

from svcore.operations import updates
from svcore.operations.card import Card, Given, Place, Series, num
from svcore.ops import cumulative_trapezoid
from svcore.units import rate_time, times_second

PER = {"h": 3600.0, "min": 60.0}       # NC2-F: an integral of a rate per hour / minute (its param "per"): lb/h -> lb


def _compute(signals: List[Series], g: Given) -> Series:
    t, y = signals[0]
    k = PER.get(str(g.params.get("per")), 1.0)
    of = updates.of_updates("integral", signals, g, t, y)
    if of is not None:
        return t, of / k
    r = cumulative_trapezoid(t, y, g.policy, g.report) / k
    if g.report.get("missing") or g.report.get("bridged"):
        g.report["nan"] = g.policy
    return t, r


def _name(n: List[str], p: Dict[str, Any]) -> str:
    return f"∫ {n[0]}{updates.said(n, p)} dt" + ({"h": " (h)", "min": " (min)"}.get(str(p.get("per")), ""))


def _unit(u, p):
    if u[0] and p.get("per") and p["per"] == rate_time(u[0]):
        return u[0].rpartition("/")[0]
    return times_second(u[0]) if u[0] else None


CARD = Card(
    id="integral", label={"en": "Integral (∫ dt)", "he": "אינטגרל (∫ dt)"}, takes="one", order=20,
    compute=_compute, name=_name, unit=_unit,
    options=(updates.UPDATE,),
    step=lambda p: {"expr": f"integ(x, {num(p['hz'])})" if p.get("hz") else "integ(x)"},
    offered={"quick": Place(20, find={"en": "integral integrate integration cumulative", "he": "אינטגרל אינטגרציה מצטבר"}), "change": Place(40)},
    rules=frozenset({"nan", "running", "per", "timed"}),
)
