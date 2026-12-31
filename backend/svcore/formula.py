"""
Formula signals (N-09): "2*v0 - v1/95 + sin(v2)", evaluated SAFELY.

The UI replaces every signal reference with v0, v1, ... and sends the list of
signal ids. Here the text is parsed with Python's `ast` and only a closed set of
node types, operators and functions is accepted - there is no eval/exec, no
attribute access, no subscripts, no imports. Anything else is a clear error.

Variables:  v0..vN (signals, aligned in time onto v0's samples), t (time),
            pi, e.
Operators:  + - * / ** %, unary -, comparisons (> < >= <= == !=) give 1 / 0.
Functions:  abs sqrt exp log log10 sin cos tan asin acos atan atan2 sign floor
            ceil round min max clip where deriv integ smooth.
            deriv(x, 10) / integ(x, 10): of x's updates at 10 Hz (a slower signal logged fast);
            deriv(x, v1) / integ(x, v1): of the samples where v1 is 1 (a flag "x updated now").
            ANC: shift unwrap demean detrend bandpass movmin movmax movstd deadband ratelimit hyst zcr envelope
            hypot norm3 dot angle3 cross_x cross_y cross_z quat_norm quat_angle (svcore/sigfuncs.py, svcore/vectors.py).
            like(x, "name"): 1 on the places that look like a kept shape (svcore/shape.py).
"""

import ast
import json
import re
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from svcore import shape as sh
from svcore.ops import FilterError, apply_filter, cumulative_trapezoid, moving_average, on_updates


class FormulaError(ValueError):
    pass


_BIN = {ast.Add: np.add, ast.Sub: np.subtract, ast.Mult: np.multiply, ast.Div: np.divide,
        ast.Pow: np.power, ast.Mod: np.mod}
_CMP = {ast.Gt: np.greater, ast.Lt: np.less, ast.GtE: np.greater_equal, ast.LtE: np.less_equal,
        ast.Eq: np.equal, ast.NotEq: np.not_equal}


def _funcs(t: np.ndarray, nan: str = "propagate"):
    def _updates(x, upd, op):
        """the second argument: a rate in Hz (a number) or a flag signal (1 where x updated)"""
        x = np.broadcast_to(np.asarray(x, dtype=np.float64), t.shape)
        try:
            if np.ndim(upd) == 0:
                return on_updates(t, x, op, hz=float(upd))
            return on_updates(t, x, op, flag=np.broadcast_to(np.asarray(upd, dtype=np.float64), t.shape))
        except ValueError as e:
            raise FormulaError(f"{'deriv' if op == 'derivative' else 'integ'}(): {e}") from None

    def deriv(x, upd=None):
        if upd is not None:
            return _updates(x, upd, "derivative")
        x = np.broadcast_to(np.asarray(x, dtype=np.float64), t.shape)
        with np.errstate(divide="ignore", invalid="ignore"):
            r = np.gradient(x, t)
        r[~np.isfinite(r)] = np.nan
        return r

    def integ(x, upd=None):
        if upd is not None:
            return _updates(x, upd, "integral")
        return cumulative_trapezoid(t, np.broadcast_to(np.asarray(x, dtype=np.float64), t.shape), nan)

    def where(c, a, b):
        r = np.where(np.asarray(c) != 0, a, b)
        if nan == "legacy":                              # before 1.23: a missing condition chose a
            return r
        return np.where(_missing(c), np.nan, r)

    def norm01(x):
        x = np.broadcast_to(np.asarray(x, dtype=np.float64), t.shape)
        lo, hi = np.nanmin(x), np.nanmax(x)
        return (x - lo) / (hi - lo) if hi > lo else np.zeros_like(x)

    def _filter(x, fc, kind):
        try:
            # 26.A3: in time (gaps, rate changes); a formula or a change saved before 1.23 ("legacy"):
            # on the samples, as it was
            return apply_filter(t, np.broadcast_to(np.asarray(x, dtype=np.float64), t.shape), kind, float(fc),
                                sampling="samples" if nan == "legacy" else "time")
        except FilterError as e:
            raise FormulaError(f"{kind}(): {e}") from None

    def lowpass(x, fc):
        return _filter(x, fc, "lowpass")

    def highpass(x, fc):
        return _filter(x, fc, "highpass")

    def smooth(x, n=10):
        return moving_average(np.broadcast_to(np.asarray(x, dtype=np.float64), t.shape), int(n))

    def smooth_s(x, seconds):
        """26.A3: a centred average over `seconds` (any sample rate; never across a gap)."""
        if not float(seconds) > 0:
            raise FormulaError("smooth_s(): the window must be above 0 s.")
        from svcore.analysis import time_moving_average     # (analysis imports this module)
        return time_moving_average(t, np.broadcast_to(np.asarray(x, dtype=np.float64), t.shape), float(seconds))

    # Angles and attitude (flight logs). Quaternions: Hamilton, w first (PX4, ArduPilot);
    # Euler angles: aerospace order (yaw, then pitch, then roll), in DEGREES.
    def _f(*xs):
        return [np.asarray(x, dtype=np.float64) for x in xs]

    def q2roll(w, x, y, z):
        w, x, y, z = _f(w, x, y, z)
        return np.degrees(np.arctan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y)))

    def q2pitch(w, x, y, z):
        w, x, y, z = _f(w, x, y, z)
        return np.degrees(np.arcsin(np.clip(2 * (w * y - z * x), -1.0, 1.0)))

    def q2yaw(w, x, y, z):
        w, x, y, z = _f(w, x, y, z)
        return np.degrees(np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)))

    def wrap180(a):
        return (np.asarray(a, dtype=np.float64) + 180.0) % 360.0 - 180.0

    def wrap360(a):
        return np.asarray(a, dtype=np.float64) % 360.0

    def like(x, name):                                   # evaluate() itself calls _like: it needs the signal, not values
        raise FormulaError("like() cannot be used here.")

    # ANA F7 (Find on a line): moments a condition marks - where it rises / falls (swings larger than a noise band),
    # where its value changes, where it has no value (NaN, or a gap in its samples)
    def rises(x, h=None):
        return _swings(np.broadcast_to(np.asarray(x, dtype=np.float64), t.shape), h, up=True)

    def falls(x, h=None):
        return _swings(np.broadcast_to(np.asarray(x, dtype=np.float64), t.shape), h, up=False)

    def changes(x):
        x = np.broadcast_to(np.asarray(x, dtype=np.float64), t.shape)
        out = np.zeros(t.shape)
        if len(x) > 1:
            a, b = x[:-1], x[1:]
            out[1:] = ((a != b) & ~(np.isnan(a) & np.isnan(b))).astype(np.float64)
        return out

    def missing(x):
        x = np.broadcast_to(np.asarray(x, dtype=np.float64), t.shape)
        out = (~np.isfinite(x)).astype(np.float64)
        if len(t) > 2:                                   # a sample followed by a gap: more than 5 typical steps
            dt = np.diff(t)
            typical = float(np.median(dt[dt > 0])) if (dt > 0).any() else 0.0
            if typical > 0:
                out[:-1][dt > 5 * typical] = 1.0
        return out
    # ANC C2: windows in seconds, states, rates, trends (svcore/sigfuncs.py) and vectors given as their components
    # (svcore/vectors.py) - a formula is one signal, so a cross product is three: cross_x / cross_y / cross_z
    def _sf(name, fn):
        def run(*a):
            try:
                return fn(*a)
            except ValueError as e:
                raise FormulaError(str(e) if str(e).startswith(name) else f"{name}(): {e}") from None
        return run

    def bandpass(x, f1, f2):
        lo, hi = float(np.ravel(f1)[0]), float(np.ravel(f2)[0])
        if not 0 < lo < hi:
            raise FormulaError("bandpass(): the low cut-off must be above 0 and below the high one (Hz).")
        return highpass(lowpass(x, hi), lo)

    def _vec(*xs):
        return np.vstack([np.broadcast_to(np.asarray(x, dtype=np.float64), t.shape) for x in xs])

    def _cross(k):
        return lambda ax, ay, az, bx, by, bz: vec.cross(_vec(ax, ay, az), _vec(bx, by, bz))[k]

    from svcore import sigfuncs as sf, vectors as vec
    more = {
        "shift": (_sf("shift", lambda x, s: sf.shift(t, x, s)), 2),
        "unwrap": (_sf("unwrap", sf.unwrap), (1, 2)),
        "demean": (sf.demean, 1),
        "detrend": (lambda x: sf.detrend(t, x), 1),
        "bandpass": (bandpass, 3),
        "movmin": (_sf("movmin", lambda x, s: sf.moving(t, x, s, "min")), 2),
        "movmax": (_sf("movmax", lambda x, s: sf.moving(t, x, s, "max")), 2),
        "movstd": (_sf("movstd", lambda x, s: sf.moving(t, x, s, "std")), 2),
        "deadband": (_sf("deadband", sf.dead_band), 2),
        "ratelimit": (_sf("ratelimit", lambda x, r: sf.rate_limit(t, x, r)), 2),
        "hyst": (_sf("hyst", sf.hysteresis), 3),
        "zcr": (_sf("zcr", lambda x, s: sf.zero_crossings(t, x, s)), 2),
        "envelope": (lambda x: sf.envelope(t, x), 1),
        "hypot": (np.hypot, 2),
        "norm3": (lambda x, y, z: vec.norm(_vec(x, y, z)), 3),
        "dot": (lambda ax, ay, az, bx, by, bz: vec.dot(_vec(ax, ay, az), _vec(bx, by, bz)), 6),
        "angle3": (lambda ax, ay, az, bx, by, bz: vec.angle_between(_vec(ax, ay, az), _vec(bx, by, bz)), 6),
        "cross_x": (_cross(0), 6), "cross_y": (_cross(1), 6), "cross_z": (_cross(2), 6),
        # C3d: a quaternion's length (1 for a valid one) and the angle between two (through q_a (x) q_b^-1: right at
        # any attitude, 0 for q and -q), scalar first
        "quat_norm": (lambda w, x, y, z: vec.norm(_vec(w, x, y, z)), 4),
        "quat_angle": (lambda aw, ax, ay, az, bw, bx, by, bz: vec.quat_angle(_vec(aw, ax, ay, az), _vec(bw, bx, by, bz)), 8),
    }

    return {
        "like": (like, 2),
        "rises": (rises, (1, 2)), "falls": (falls, (1, 2)), "changes": (changes, 1), "missing": (missing, 1),
        "deg": (np.degrees, 1), "rad": (np.radians, 1), "wrap180": (wrap180, 1), "wrap360": (wrap360, 1),
        "q2roll": (q2roll, 4), "q2pitch": (q2pitch, 4), "q2yaw": (q2yaw, 4),
        "abs": (np.abs, 1), "sqrt": (np.sqrt, 1), "exp": (np.exp, 1), "log": (np.log, 1), "log10": (np.log10, 1),
        "sin": (np.sin, 1), "cos": (np.cos, 1), "tan": (np.tan, 1), "asin": (np.arcsin, 1), "acos": (np.arccos, 1),
        "atan": (np.arctan, 1), "atan2": (np.arctan2, 2), "sign": (np.sign, 1), "floor": (np.floor, 1),
        "ceil": (np.ceil, 1), "round": (np.round, 1), "min": (np.minimum, 2), "max": (np.maximum, 2),
        "clip": (np.clip, 3), "where": (where, 3),
        "deriv": (deriv, (1, 2)), "integ": (integ, (1, 2)), "smooth": (smooth, (1, 2)), "smooth_s": (smooth_s, 2),
        "lowpass": (lowpass, 2), "highpass": (highpass, 2), "norm01": (norm01, 1),
        **more,
    }


def _swings(x: np.ndarray, h, up: bool) -> np.ndarray:
    """1 on the samples of each rise (up) or fall: from a turning point to the next one, a turning point being where
    the signal turned back by more than h (default: 5 % of its range), so noise smaller than h is not a swing."""
    out = np.zeros(len(x))
    fin = np.flatnonzero(np.isfinite(x))
    if len(fin) < 2:
        return out
    xv = x[fin]
    band = 0.05 * float(xv.max() - xv.min()) if h is None else abs(float(np.asarray(h, dtype=np.float64).ravel()[0]))
    if not band > 0:
        return out
    # only the local extrema can be turning points: the walk below is over them, not over every sample
    d = np.diff(xv)
    nz = np.flatnonzero(d != 0)
    if not len(nz):
        return out
    sg = np.sign(d[nz])
    turns = nz[1:][sg[1:] != sg[:-1]]
    cand = np.r_[0, turns, len(xv) - 1].tolist()
    vals = xv[cand].tolist()
    piv: List[int] = []
    trend, lo, hi, ext = 0, 0, 0, 0                      # positions in cand
    for k in range(1, len(cand)):
        v = vals[k]
        if trend == 0:
            if v > vals[hi]:
                hi = k
            if v < vals[lo]:
                lo = k
            if vals[hi] - vals[lo] >= band:
                piv.append(min(lo, hi))
                trend, ext = (1, hi) if hi > lo else (-1, lo)
        elif trend == 1:
            if v > vals[ext]:
                ext = k
            elif vals[ext] - v >= band:
                piv.append(ext)
                trend, ext = -1, k
        else:
            if v < vals[ext]:
                ext = k
            elif v - vals[ext] >= band:
                piv.append(ext)
                trend, ext = 1, k
    if trend:
        piv.append(ext)
    for a, b in zip(piv[:-1], piv[1:]):
        if (vals[b] > vals[a]) == up:
            out[fin[cand[a]]:fin[cand[b]]] = 1.0             # the turning point at its end is not in it: the stretch ends there
    return out


FUNCTION_NAMES = sorted(_funcs(np.zeros(1)).keys())


def _syntax_message(expr: str, e: SyntaxError) -> str:
    """RV11 (review B8): where the formula is wrong, as the user wrote it - the end ("x1 +": something missing) or the
    character (1-based) with the text up to it. Python's offset is 0 / past the end when the input ends too early."""
    text = expr.rstrip()
    off = e.offset or 0
    if off <= 0 or off > len(text) or "EOF" in (e.msg or "") or "never closed" in (e.msg or ""):
        tail = text[-20:]
        return f"The formula ends too early: something is missing after '{tail}' (a value, or a closing bracket)."
    before = expr[max(0, off - 20):off]
    return f"Syntax error at character {off}: '{before}' <- check what is just before here."


def syntax_message_for(text: str) -> Optional[str]:
    """The syntax message for the formula as the user typed it ({Signal name} and ^ kept in place, same length), or
    None when that text parses - so a position and a quote point into what is on the screen, not the rewritten form."""
    import re
    probe = re.sub(r"\{[^}]*\}", lambda m: "x" * len(m.group(0)), text).replace("^", "*")
    try:
        ast.parse(probe, mode="eval")
    except SyntaxError as e:
        return _syntax_message(text, e)
    return None


def _unknown_function(fn: ast.expr, funcs: dict) -> str:
    """RV11 (review B8): an unknown function by its name, with the closest known one."""
    import difflib
    if not isinstance(fn, ast.Name):
        return "Only a function's name can be called, e.g. sqrt(x)."
    near = difflib.get_close_matches(fn.id, list(funcs), n=1, cutoff=0.6)
    return f"Unknown function: {fn.id}()" + (f" - did you mean {near[0]}()?" if near else ". Use one of the listed functions.")


# ------------------------------------------------------------------ the one whitelist (FR7)
# Every formula of the app - a signal's (here), a Sweeps column's and a study's constraints (svcore/sweep/derived.py,
# svcore/sweeps_common.py) - is parsed and checked here; the others import it and only give values to what passed.

#: the functions of a Sweeps row formula (implemented in svcore/sweep/derived.py): numbers, and the conditions and
#: text of S1 - if (written `if(`, a keyword: read as `_if(`), where (if's older name), between, contains, text,
#: bins, rank, pct; col("a name with spaces") names a column.
ROW_FUNCTIONS = ("abs", "sqrt", "exp", "log", "log10", "sin", "cos", "tan", "atan2", "sign", "floor", "ceil", "round",
                 "min", "max", "clip", "isnan", "if", "where", "between", "contains", "text", "bins", "rank", "pct",
                 # SX4: units and angles, several columns at once
                 "deg2rad", "rad2deg", "hypot", "wrap180", "wrappi", "mean", "sum", "pow")
_ROW_CALLS = frozenset(ROW_FUNCTIONS) - {"if"} | {"_if", "col"}
_STRINGS = re.compile(r"(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')")


def _dunder(name: str) -> bool:
    return name.startswith("__") or name.endswith("__")


_MAX_INT = int(np.finfo(np.float64).max)
_TOO_DEEP = "The formula is nested too deeply for this computer - split it into simpler parts (a derived signal of a derived signal)."


def check(tree: ast.AST, *, rows: bool, names: Optional[set] = None, funcs: Optional[dict] = None) -> None:
    """The whitelist. Raises FormulaError for anything else - attributes, subscripts, lambdas, keyword arguments,
    any name with __ - whichever formula it is.
    rows=False (a signal formula): the names v0..vN, t, pi, e (`names`) and `funcs` with their arity.
    rows=True (a Sweeps row formula): any other name is a column; text in quotes; x in (a, b); lists for in / bins."""
    # like(x, "a kept shape's name"): the one text a signal formula takes
    texts = {id(n.args[1]) for n in ast.walk(tree) if not rows and isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
             and n.func.id == "like" and len(n.args) == 2 and isinstance(n.args[1], ast.Constant) and isinstance(n.args[1].value, str)}
    for node in ast.walk(tree):
        if id(node) in texts:
            continue
        if isinstance(node, ast.Name) and _dunder(node.id):
            raise FormulaError(f"Names with __ are not allowed: {node.id}")
        if isinstance(node, (ast.Expression, ast.Load, ast.operator, ast.unaryop, ast.cmpop)):
            if isinstance(node, ast.operator) and type(node) not in _BIN:
                raise FormulaError("Only + - * / ** % are allowed.")
            if isinstance(node, ast.unaryop) and not isinstance(node, (ast.USub, ast.UAdd, ast.Not)):
                raise FormulaError("Only unary minus is allowed.")
            if isinstance(node, ast.cmpop) and type(node) not in _CMP and not (rows and isinstance(node, (ast.In, ast.NotIn))):
                raise FormulaError("Unsupported comparison.")
            continue
        if isinstance(node, (ast.BinOp, ast.UnaryOp, ast.Compare)):
            continue
        # conditions (svcore/conditions.py): a and b, a or b, not a - element by element
        if isinstance(node, (ast.BoolOp, ast.And, ast.Or, ast.Not)):
            continue
        if isinstance(node, ast.Constant):
            if rows and isinstance(node.value, str):
                continue
            if not isinstance(node.value, (int, float)) or isinstance(node.value, bool):
                raise FormulaError("Only numbers are allowed as constants." if not rows else "Only numbers and \"text\" are allowed as values.")
            if isinstance(node.value, int) and abs(node.value) > _MAX_INT:     # float() of it would overflow
                raise FormulaError(f"The number {str(node.value)[:12]}… is too large (at most about 1.8e308).")
            continue
        if isinstance(node, ast.Name):
            if rows:
                continue                                           # a column (or a constant): its value is the table's
            if node.id not in (names or set()) and node.id not in (funcs or {}):
                raise FormulaError(f"Unknown name: {node.id}")
            continue
        if rows and isinstance(node, (ast.Tuple, ast.List, ast.Set)):
            continue                                               # x in (1, 2), bins(x, [0, 5, 10])
        if isinstance(node, ast.Call):
            known = _ROW_CALLS if rows else (funcs or {})
            if not isinstance(node.func, ast.Name) or node.func.id not in known:
                if rows and isinstance(node.func, ast.Name):
                    raise FormulaError(f"Unknown function: {'if' if node.func.id == '_if' else node.func.id}")
                raise FormulaError(_unknown_function(node.func, dict.fromkeys(known)))
            if node.keywords:
                raise FormulaError("Functions take positional arguments only.")
            if not rows and funcs is not None:
                arity = funcs[node.func.id][1]
                ok = len(node.args) in arity if isinstance(arity, tuple) else len(node.args) == arity
                if not ok:
                    raise FormulaError(f"{node.func.id}() takes {arity if not isinstance(arity, tuple) else ' or '.join(map(str, arity))} argument(s).")
            continue
        raise FormulaError("This kind of expression is not allowed.")


def parse(expr: str, n_vars: int) -> ast.Expression:
    """Parse and validate a signal formula; raises FormulaError with a readable message."""
    if not expr or not expr.strip():
        raise FormulaError("The formula is empty.")
    if len(expr) > 2000:
        raise FormulaError("The formula is too long.")
    try:
        powers = "".join(p if i % 2 else p.replace("^", "**") for i, p in enumerate(_STRINGS.split(expr)))
        tree = ast.parse(powers, mode="eval")
    except SyntaxError as e:
        raise FormulaError(_syntax_message(expr, e)) from None
    except (RecursionError, MemoryError):
        raise FormulaError(_TOO_DEEP) from None
    check(tree, rows=False, names={f"v{i}" for i in range(n_vars)} | {"t", "pi", "e"}, funcs=_funcs(np.zeros(1)))
    if any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "like"
           and not (isinstance(n.args[0], ast.Name) and re.fullmatch(r"v\d+", n.args[0].id)
                    and isinstance(n.args[1], ast.Constant) and isinstance(n.args[1].value, str)) for n in ast.walk(tree)):
        raise FormulaError('like() takes a signal and a kept shape\'s name in quotes: like({Speed}, "name").')
    return tree


def _if_calls(expr: str) -> str:
    """`if(` is a Python keyword: written as the function `_if(` (outside quoted text)."""
    parts = _STRINGS.split(expr)
    return "".join(p if i % 2 else re.sub(r"\bif\s*\(", "_if(", p) for i, p in enumerate(parts))


# ---- a column by its name. A plain name stands as it is; any other - a space, a unit in brackets, a dot, a `#`, a word of the
# formulas - as col("miss distance [m]"), which the row formulas always read. `ref` writes one, `column_of` / `limit_of` read one back;
# frontend/src/sweeps/colRef.ts is the same for the page. Nothing else puts a column's name into an expression, or takes it out.
_WORDS = {"pi", "e", "nan", "inf", "True", "False", "None"}
_NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
_RAW_LIMIT = re.compile(rf"\s*(.+?)\s*(>=|<=|==|!=|>|<)\s*({_NUMBER})\s*")
_TURNED = {">=": "<=", "<=": ">=", ">": "<", "<": ">", "==": "==", "!=": "!="}
_OPS = {ast.GtE: ">=", ast.LtE: "<=", ast.Eq: "==", ast.NotEq: "!=", ast.Gt: ">", ast.Lt: "<"}


def ref(name: str) -> str:
    """A column as an expression names it."""
    import keyword
    import unicodedata
    plain = name.isidentifier() and not keyword.iskeyword(name) and name not in _WORDS and not _dunder(name) and unicodedata.normalize("NFKC", name) == name
    return name if plain else "col(%s)" % json.dumps(name, ensure_ascii=False)


def _named(node: ast.AST) -> Optional[str]:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "col" and len(node.args) == 1 \
            and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
        return node.args[0].value
    return None


def _tree(expr: str) -> ast.Expression:
    text = _if_calls(expr.strip())
    if "#" in "".join(_STRINGS.split(text)[::2]):               # Python would drop the rest of the line: "miss #2 < 5" is no question about `miss`
        raise SyntaxError("a # is not part of a formula: a column whose name has one is written col(\"name\")")
    return ast.parse(text, mode="eval")


def _as_typed(expr: str) -> Optional[str]:
    """`miss distance [m] < 5`, as a person writes it and as a file of before has it: a limit on the column of that name. None: no such."""
    m = _RAW_LIMIT.fullmatch(expr)
    if m is None or re.search(r"[<>=!\"']|\bcol\(|[-+*/%^(,]\s*$|^\s*[)*/%^,]|\b(?:and|or|not|in|if|else)\b|\w\(|__", m[1]) or m[1].count("(") != m[1].count(")"):
        return None
    return f"{ref(m[1])} {m[2]} {m[3]}"


def parse_rows(expr: str) -> ast.Expression:
    """Parse and validate a Sweeps row formula (a column, a constraint, an objective) through the whitelist."""
    if not expr or not expr.strip():
        raise FormulaError("it is empty")
    if len(expr) > 2000:
        raise FormulaError("The formula is too long.")
    try:
        return _checked(expr)
    except FormulaError:
        typed = _as_typed(expr)
        if typed is None:
            raise
        return _checked(typed)


def _checked(expr: str) -> ast.Expression:
    try:
        tree = _tree(expr)
    except SyntaxError as e:
        raise FormulaError(e.msg) from None
    except (RecursionError, MemoryError):
        raise FormulaError(_TOO_DEEP) from None
    check(tree, rows=True)
    return tree


def row_names(expr: str) -> List[str]:
    """The names a row expression uses, in order (MS-1: "no value for noise") - here, so that one module reads the tree."""
    tree = parse_rows(expr)
    called = {id(x.func) for x in ast.walk(tree) if isinstance(x, ast.Call)}
    return [n for x in ast.walk(tree) if id(x) not in called and (n := _named(x)) is not None]


def column_of(expr: str) -> Optional[str]:
    """The column an expression is, when it is one column and nothing else."""
    try:
        return _named(parse_rows(expr).body)
    except FormulaError:
        return None


def limit_of(expr: str) -> Optional[Tuple[str, str, float]]:
    """(column, op, number) of a limit on one column, also with its sides swapped; None: any other condition."""
    try:
        body = parse_rows(expr).body
    except FormulaError:
        return None
    if not isinstance(body, ast.Compare) or len(body.ops) != 1 or type(body.ops[0]) not in _OPS:
        return None

    def number(n: ast.AST) -> Optional[float]:
        k = -1 if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub) else 1
        n = n.operand if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)) else n
        return k * n.value if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool) else None
    op, a, b = _OPS[type(body.ops[0])], body.left, body.comparators[0]
    c, v = _named(a), number(b)
    if c is not None and v is not None:
        return c, op, v
    c, v = _named(b), number(a)
    return (c, _TURNED[op], v) if c is not None and v is not None else None


_TOKEN = re.compile(r"""\bcol\(\s*("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')\s*\)|("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')|((?<![\w.])[^\W\d]\w*(?!\s*\())""")


def _each_name(expr: str, put: Callable[[str, str], str]) -> str:
    """The expression with each column's name written again by `put(name, as it stands)`; quoted text and functions stay."""
    def one(m: "re.Match[str]") -> str:
        if m[1]:
            return put(str(ast.literal_eval(m[1])), m[0])
        return m[0] if m[2] else put(m[3], m[0])
    return _TOKEN.sub(one, expr)


def rename_names(expr: str, names: Mapping[str, str]) -> str:
    """Columns under other names, all at once (a -> b, b -> a swaps)."""
    try:
        _checked(expr)
    except FormulaError:
        expr = _as_typed(expr) or expr
    return _each_name(expr, lambda n, was: ref(names[n]) if n in names else was)


def readable(expr: str) -> str:
    """An expression for a reader: `miss distance [m] < 5`, never col("...")."""
    return _each_name(expr, lambda n, was: n)


def split_and(expr: str) -> List[str]:
    """A row condition split at its top-level `and` (each part reported on its own), checked by the whitelist."""
    body = parse_rows(expr).body
    if isinstance(body, ast.BoolOp) and isinstance(body.op, ast.And):
        return [ast.unparse(v) for v in body.values]
    return [expr.strip()]


def margin_of(part: str) -> Optional[str]:
    """For `a < b` / `a > b` (and <=, >=): an expression whose positive value is by how much it is broken."""
    body = parse_rows(part).body
    if isinstance(body, ast.Compare) and len(body.ops) == 1:
        lhs, rhs = ast.unparse(body.left), ast.unparse(body.comparators[0])
        if isinstance(body.ops[0], (ast.Lt, ast.LtE)):
            return f"({lhs}) - ({rhs})"
        if isinstance(body.ops[0], (ast.Gt, ast.GtE)):
            return f"({rhs}) - ({lhs})"
    return None


def margins(part: str, value: Callable[[str], np.ndarray]) -> Optional[np.ndarray]:
    """By how much a condition is broken (+) or met (-), per row; None: it only says yes or no. A range (`0 < y < 10`) and `and`: the
    worst of its parts, `or`: the best of them, `==`: how far apart the two are. value: the rows' values of an expression."""
    def of(node: ast.AST) -> Optional[np.ndarray]:
        if isinstance(node, ast.BoolOp):
            parts = [of(x) for x in node.values]
            if any(p is None for p in parts):
                return None
            return (np.maximum if isinstance(node.op, ast.And) else np.fmin).reduce(np.array(parts))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            m = of(node.operand)
            return None if m is None else -m
        if not isinstance(node, ast.Compare):
            return None
        sides = [value(ast.unparse(x)) for x in (node.left, *node.comparators)]
        out = []
        for op, a, b in zip(node.ops, sides, sides[1:]):
            if isinstance(op, (ast.Lt, ast.LtE)):
                out.append(a - b)
            elif isinstance(op, (ast.Gt, ast.GtE)):
                out.append(b - a)
            elif isinstance(op, ast.Eq):
                d = np.abs(a - b)
                off = d[np.isfinite(d) & (d > 0)]
                out.append(np.where(d == 0, -float(np.median(off)) if len(off) else -1.0, d))
            else:
                return None
        return np.maximum.reduce(np.array(out))
    return of(parse_rows(part).body)


def yes_or_no(expr: str) -> bool:
    """A condition with no "how much": a flag, `!=`."""
    nodes = list(ast.walk(parse_rows(expr).body))
    return any(isinstance(x, (ast.NotEq, ast.In, ast.NotIn)) for x in nodes) or not any(isinstance(x, ast.Compare) for x in nodes)


def _truth(v) -> np.ndarray:
    """A value as true / false: not zero and a number (a missing value is false)."""
    a = np.asarray(v, dtype=np.float64)
    return np.isfinite(a) & (a != 0)


def _missing(*vs) -> np.ndarray:
    """Where any of the values is missing (NaN)."""
    out = np.zeros((), dtype=bool)
    for v in vs:
        out = out | np.isnan(np.asarray(v, dtype=np.float64))
    return out


def bool_op(parts: Sequence[np.ndarray], missing: Optional[Sequence[np.ndarray]], is_and: bool) -> np.ndarray:
    """and / or of truth arrays (1.0 / 0.0). With `missing` (one mask per part) it is Kleene's: unknown (NaN) unless
    a known side decides - a known false for and, a true for or. Shared by the signal formulas and the Sweeps columns."""
    out = parts[0]
    for p in parts[1:]:
        out = (out & p) if is_and else (out | p)
    res = np.asarray(out, dtype=np.float64)
    if missing is None:
        return res
    unknown = np.zeros((), dtype=bool)
    decided = np.zeros((), dtype=bool)
    for p, m in zip(parts, missing):
        unknown = unknown | m
        decided = decided | ((~m & ~p) if is_and else p)
    return np.where(unknown & ~decided, np.nan, res)


def _like(t: np.ndarray, signal: tuple, kept: Optional[dict], name: str) -> np.ndarray:
    """like(): 1 on the samples of the places, 0 elsewhere, missing where the signal is. A signal that cannot be looked
    in (too short, too coarse, another unit) is said - never no places."""
    if kept is None:
        raise FormulaError(f'like(): there is no kept shape named "{name}" here.')
    ts, ys, unit = signal
    ts, ys = np.asarray(ts, dtype=np.float64), np.asarray(ys, dtype=np.float64)
    try:
        found = sh.find(ts, ys, kept, float(kept.get("r") or sh.DEFAULT_R), unit=unit)
    except sh.ShapeError as e:
        raise FormulaError(f"like(): not looked for. {e}") from None
    on = np.where(np.isfinite(ys), sh.on_samples(ts, found.places), np.nan)
    return on[np.clip(np.searchsorted(ts, t, "right") - 1, 0, len(ts) - 1)]


def evaluate(expr: str, signals: List[Tuple[np.ndarray, np.ndarray]], align,
             holds: Optional[Sequence[bool]] = None, nan: str = "propagate",
             report: Optional[Dict] = None, turns: Sequence[Optional[float]] = (),
             shapes: Optional[Mapping[str, dict]] = None,
             own: Optional[Callable[[int], tuple]] = None) -> Tuple[np.ndarray, np.ndarray]:
    """own(k): signal k's (time, data, unit) as in its file, for like() (none: `signals` as they are).
    turns: per signal, the period of an angle that goes through its wrap - deriv() and the filters of it alone take it
    continuous (a heading through north has no jump in its rate).
    signals: [(time, data)] for v0..vN. Returns (time, values) on the samples of the first signal that is not a
    state (all states: the times any of them changes), inside the common overlap - a state lasts to the end.
    holds: per signal, True for a state signal - aligned with the value in force (C2), not by `align`.

    nan (C3): "propagate" (default) - a comparison, `not`, `where` with a missing value is missing, and
    `and` / `or` are missing unless the other side decides (false and ? = false, true or ? = true);
    integ() is unknown from a gap on. "skip": the same, but integ() bridges gaps. "legacy": the rules
    before 1.23 (a comparison with a missing value false, so `!=` true; integ() counts a gap as 0).
    report (optional): "infinite" - how many values were infinite (1/0...) and are now missing."""
    strict = nan != "legacy"
    if not signals:
        raise FormulaError("Use at least one signal in the formula.")
    tree = parse(expr, len(signals))
    # AUTO-6: said, not an IndexError / "do not overlap"
    if any(not len(s[0]) for s in signals):
        raise FormulaError("A signal in the formula has no samples (in this file or this time range) - choose another.")
    held = [holds is not None and k < len(holds) and bool(holds[k]) for k in range(len(signals))]
    # AUTO-1: the time base is the first signal that is not a state (so {Mode} == 5 and {Roll} > 5 is the same as
    # {Roll} > 5 and {Mode} == 5), and a state does not end the overlap - its last value holds to the end. When
    # every signal is a state: the times any of them changes (few samples), so no change of any is missed.
    sampled = [k for k in range(len(signals)) if not held[k]]
    if sampled:
        base = sampled[0]
        t0 = np.asarray(signals[base][0], dtype=np.float64)
        ends = [signals[k][0] for k in sampled]
    else:
        base = -1
        t0 = np.unique(np.concatenate([np.asarray(s[0], dtype=np.float64) for s in signals]))
        t0 = t0[np.isfinite(t0)]
        ends = [t0]
    lo = max(float(s[0][0]) for s in signals)
    hi = min(float(e[-1]) for e in ends)
    if hi <= lo:
        if any(len(signals[k][0]) < 2 for k in sampled):
            raise FormulaError("A signal in the formula has a single sample - a formula needs a stretch of time "
                               "(a value logged once, such as a parameter, can be used as a number instead).")
        raise FormulaError("The signals in the formula do not overlap in time.")
    i0, i1 = np.searchsorted(t0, lo, "left"), np.searchsorted(t0, hi, "right")
    t = t0[i0:i1]
    env: Dict[str, object] = {"t": t, "pi": np.pi, "e": np.e}
    for k, (ts, ys) in enumerate(signals):
        if k == base:
            env[f"v{k}"] = np.asarray(ys[i0:i1], dtype=np.float64)
        elif held[k]:                                      # the value in force (a blank sample: the last value holds)
            from svcore.analysis import hold_to
            env[f"v{k}"] = hold_to(t, ts, ys)
        else:
            env[f"v{k}"] = align(t, ts, ys)
    funcs = _funcs(t, nan)

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant):
            return float(node.value)
        if isinstance(node, ast.Name):
            return env[node.id] if node.id in env else None
        if isinstance(node, ast.UnaryOp):
            v = ev(node.operand)
            if isinstance(node.op, ast.Not):
                r = np.asarray(~_truth(v), dtype=np.float64)
                return np.where(_missing(v), np.nan, r) if strict else r
            return -v if isinstance(node.op, ast.USub) else v
        if isinstance(node, ast.BoolOp):
            vals = [ev(x) for x in node.values]
            return bool_op([_truth(v) for v in vals], [_missing(v) for v in vals] if strict else None, isinstance(node.op, ast.And))
        if isinstance(node, ast.BinOp):
            return _BIN[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.Compare):
            left = ev(node.left)
            out = None
            for op, comp in zip(node.ops, node.comparators):
                right = ev(comp)
                r = np.asarray(_CMP[type(op)](left, right), dtype=np.float64)
                if strict:
                    r = np.where(_missing(left, right), np.nan, r)
                out = r if out is None else (np.where(_missing(out, r), np.nan, np.logical_and(out, r)).astype(np.float64)
                                             if strict else np.logical_and(out, r))
                left = right
            return np.asarray(out, dtype=np.float64)
        if isinstance(node, ast.Call) and node.func.id == "like":
            k, name = int(node.args[0].id[1:]), node.args[1].value
            try:
                signal = own(k) if own is not None else (*signals[k], None)
            except sh.ShapeError as e:
                raise FormulaError(f"like(): {e}") from None
            return _like(t, signal, (shapes or {}).get(name), name)
        if isinstance(node, ast.Call):
            args = [a.value if isinstance(a, ast.Constant) and isinstance(a.value, str) else ev(a) for a in node.args]
            a0 = node.args[0] if node.args else None
            k = int(a0.id[1:]) if isinstance(a0, ast.Name) and a0.id[:1] == "v" and a0.id[1:].isdigit() else -1
            turn = turns[k] if 0 <= k < len(turns) and node.func.id in ("deriv", "lowpass", "highpass", "smooth", "smooth_s") else None
            if turn:
                from svcore.analysis import _unwrap, wrap_like
                src = args[0]
                args[0] = _unwrap(src, turn)
                if report is not None:
                    report["angle"] = "unwrapped"
                r = funcs[node.func.id][0](*args)
                return wrap_like(r, src, turn) if node.func.id in ("lowpass", "smooth", "smooth_s") else r
            return funcs[node.func.id][0](*args)
        raise FormulaError("This kind of expression is not allowed.")

    with np.errstate(all="ignore"):
        try:
            r = ev(tree)
        except RecursionError:                        # ev recurses per node; ast.walk / check do not
            raise FormulaError(_TOO_DEEP) from None
    r = np.broadcast_to(np.asarray(r, dtype=np.float64), t.shape).copy()
    inf = np.isinf(r)
    if inf.any() and report is not None:              # C3: not silent - the result says how many
        report["infinite"] = int(inf.sum())
    r[inf] = np.nan
    return t, r
