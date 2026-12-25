"""The unit of a made (derived) signal, from its operation and its sources' units (student review M3).

Only what follows for sure is given; anything else is None (no unit rather than a wrong one):
  - an operation that keeps the unit (abs, negate, filters, smooth, min / max / mean / sum of one unit, a - b);
  - derivative: unit/s, integral: unit·s (m/s -> m);
  - a formula: rad() / deg(), x·pi/180 of degrees (rad) and x·180/pi of radians (deg), a sum / difference of one
    unit, a product or quotient with plain numbers, unit-keeping functions (abs, lowpass, smooth, deriv, integ...).
"""
import ast
import re
from typing import Dict, List, Optional, Sequence

from svcore import units as un

_UNIT = re.compile(r"\s*[\[(]([^\[\]()]*[A-Za-z%°µΩ‰/][^\[\]()]*)[\])]\s*$")   # as frontend/src/units.ts unitOf

KEEP_OPS = {"abs", "negate", "smooth", "lowpass", "highpass", "rms", "mean", "min", "max", "sum", "add", "sub",
            "absdiff", "rmsof", "norm"}
KEEP_FUNCS = {"abs", "lowpass", "highpass", "smooth", "smooth_s", "min", "max", "clip", "round", "floor", "ceil",
              "wrap180", "wrap360"}


def unit_of(name: str) -> Optional[str]:
    m = _UNIT.search(name)
    return m.group(1).strip() if m else None


def per_second(u: str) -> str:
    return f"{u}²" if u.endswith("/s") else f"{u}/s" if "/" not in u else f"({u})/s"


def times_second(u: str) -> str:
    return u[:-2] if u.endswith("/s") and len(u) > 2 else f"{u}·s"


def rate_time(u: Optional[str]) -> Optional[str]:
    """ "h" for lb/h, "min" for L/min: the time a rate counts in, when it is not the second"""
    m = re.match(r"^[^/]+/(h|hr|min)$", (u or "").strip())
    return m and {"hr": "h"}.get(m.group(1), m.group(1)) or None


def _same(units: Sequence[Optional[str]]) -> Optional[str]:
    us = set(units)
    return units[0] if len(us) == 1 and units and units[0] else None


def _is_num(n: ast.AST) -> bool:
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
        return True
    if isinstance(n, ast.Name) and n.id in ("pi", "e"):
        return True
    if isinstance(n, ast.UnaryOp):
        return _is_num(n.operand)
    if isinstance(n, ast.BinOp):
        return _is_num(n.left) and _is_num(n.right)
    return False


def _num(n: ast.AST) -> Optional[float]:
    """The value of a plain-number subtree (walked by hand: never eval)."""
    import math
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
        return float(n.value)
    if isinstance(n, ast.Name):
        return {"pi": math.pi, "e": math.e}.get(n.id)
    if isinstance(n, ast.UnaryOp):
        v = _num(n.operand)
        return None if v is None else -v if isinstance(n.op, ast.USub) else v
    if isinstance(n, ast.BinOp):
        a, b = _num(n.left), _num(n.right)
        if a is None or b is None:
            return None
        if isinstance(n.op, ast.Add):
            return a + b
        if isinstance(n.op, ast.Sub):
            return a - b
        if isinstance(n.op, ast.Mult):
            return a * b
        if isinstance(n.op, ast.Div):
            return a / b if b else None
    return None


def _flatten_mul(n: ast.AST, out: List[tuple], inv: bool = False) -> None:
    """a * b / c ... as factors (node, divided?)"""
    if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Mult, ast.Div)):
        _flatten_mul(n.left, out, inv)
        _flatten_mul(n.right, out, inv if isinstance(n.op, ast.Mult) else not inv)
    else:
        out.append((n, inv))


def _expr_unit(n: ast.AST, units: Dict[str, Optional[str]]) -> Optional[str]:
    import math
    if isinstance(n, ast.Name):
        return units.get(n.id)
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
        return _expr_unit(n.operand, units)
    if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub)):
        a, b = n.left, n.right
        if _is_num(b):
            return _expr_unit(a, units)
        if _is_num(a):
            return _expr_unit(b, units)
        return _same([_expr_unit(a, units), _expr_unit(b, units)])
    if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Mult, ast.Div)):
        factors: List[tuple] = []
        _flatten_mul(n, factors)
        sig = [(f, inv) for f, inv in factors if not _is_num(f)]
        if len(sig) != 1 or sig[0][1]:
            return None                              # a product / ratio of two signals: not guessed
        u = _expr_unit(sig[0][0], units)
        if not u:
            return None
        k = 1.0
        for f, inv in factors:
            if _is_num(f):
                v = _num(f)
                if v is None or v == 0:
                    return None
                k = k / v if inv else k * v
        if u.endswith("·s") and rate_time(u[:-2]) and math.isclose(k, 1 / {"h": 3600, "min": 60}[str(rate_time(u[:-2]))], rel_tol=1e-9):
            return u[:-2].rpartition("/")[0]             # integ(Flow [lb/h]) / 3600: lb
        if un.angle_unit(u) == "deg" and math.isclose(k, math.pi / 180, rel_tol=1e-4):
            return "rad"
        if un.angle_unit(u) == "rad" and math.isclose(k, 180 / math.pi, rel_tol=1e-4):
            return "deg"
        return u
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.args:
        f = n.func.id
        inner = _expr_unit(n.args[0], units)
        if f in ("rad", "deg"):                          # a rate turns into a rate: rad/s -> deg/s
            return f"{f}/s" if un.kind(inner) == "rate" else f
        if f in KEEP_FUNCS:
            return inner if f not in ("min", "max") else _same([_expr_unit(a, units) for a in n.args])
        if f == "deriv" and inner:
            return per_second(inner)
        if f == "integ" and inner:
            return times_second(inner)
    return None


def infer_unit(op: str, params: dict, source_units: Sequence[Optional[str]]) -> Optional[str]:
    units = list(source_units)
    if not units:
        return None
    if op in KEEP_OPS:
        return _same(units)
    if op == "derivative":
        return per_second(units[0]) if units[0] else None
    if op == "integral":
        if units[0] and params.get("per") and params["per"] == rate_time(units[0]):
            return units[0].rpartition("/")[0]
        return times_second(units[0]) if units[0] else None
    if op == "frame":                                   # a position is computed in metres and degrees; a vector only turns
        if params.get("qty") == "position":
            return "deg" if params.get("dst") == "lla" and int(params.get("axis", 0) or 0) < 2 else "m"
        return _same(units[:3])
    if op == "vecsmooth":
        k = int(params.get("axis", 0) or 0)
        return units[k] if k < len(units) else None
    if op == "vector":                                  # ANC: svcore/vectors.py
        fn = str(params.get("fn", ""))
        if fn in ("angle", "attangle") or (fn in ("attconv", "attcompose", "atterror") and params.get("out", "euler") == "euler"):
            return "rad" if params.get("unit") == "rad" else "deg"
        if fn in ("diff", "diffmag", "proj", "perp", "across", "along"):
            return _same(units[:6])
        if fn in ("rotate", "eulerrates", "bodyrates", "nogravity"):
            return _same(units[:3])
        if fn == "attrates":
            return "rad/s" if params.get("unit") == "rad" else "deg/s"
        if fn == "course":                              # the speed as the velocity; the course and the path's angle are angles
            return _same(units[:3]) if not int(params.get("axis", 0) or 0) else "rad" if params.get("unit") == "rad" else "deg"
        if fn in ("dot", "cross", "unit"):
            return None
        same = _same(units[:3])
        if fn == "deriv":
            return per_second(same) if same else None
        if fn == "integ":
            return times_second(same) if same else None
        return None
    if op == "affine":                                # a gain / offset: the unit kept only for a plain offset
        return units[0] if float(params.get("scale", params.get("gain", 1)) or 1) == 1 else None
    if op == "expr":
        try:
            tree = ast.parse(str(params.get("expr", "")).replace("^", "**"), mode="eval")
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            return None
        try:
            return _expr_unit(tree.body, {f"v{i}": u for i, u in enumerate(units)})
        except RecursionError:                          # a formula nested too deep: its own check says so
            return None
    return None
