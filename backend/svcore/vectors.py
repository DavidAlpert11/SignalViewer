"""
ANC (owner, 2026-12-16): operations on vectors and attitudes, for the analyst who sees something in three signals.

There is no vector type: a vector is three signals (X / Y / Z, [0..2], N / E / D...) and every result is one or
three made signals (the "vector" op of svcore/analysis.py, one derived signal per output component, params.axis -
as the "frame" op, so sessions, autosave and live recompute need nothing new). Pure numpy.

Conventions (the ones the "frame" op and the formula functions q2roll / q2pitch / q2yaw already use):
  - an ATTITUDE is the rotation from the body axes to the reference axes (NED for a vehicle): v_ref = R . v_body;
  - quaternions are Hamilton, scalar first (w, x, y, z), the same rotation as R (as PX4 and ArduPilot log them);
    q and -q are the same attitude;
  - Euler angles: `order` names the axes turned about, the first turn first, each about the axis as already turned
    (intrinsic), going from the reference axes to the body: "321" is yaw about z, then pitch about the new y, then
    roll about the newest x - R = Rz(yaw) . Ry(pitch) . Rx(roll), the aerospace order and the default. For the six
    orders with three different axes (321, 123, 312, 231, 132, 213) the three angles are always given as the turn
    about x (roll), about y (pitch) and about z (yaw); for 313 (and the other orders with a repeated axis) in the
    order of the turns. Degrees unless params.unit is "rad";
  - a DCM is the nine elements of R, row by row (R11 R12 R13 R21 ... R33);
  - composing A then B (A . B) is "B relative to A": the attitude of B's body in A's reference when B is given
    relative to A's body; the ERROR of an estimate B against a reference A is R_A^T . R_B (B's body seen from A's
    body), as three angles (any order) or one angle (the rotation between them, 0 .. 180 deg).
"""
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

TAIT_BRYAN = ("321", "123", "312", "231", "132", "213")
PROPER = ("313", "121", "131", "212", "232", "323")
ORDERS = TAIT_BRYAN + PROPER


class VectorError(ValueError):
    pass


# ----------------------------------------------------------------------------- vectors (3, n)
def dot(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.einsum("in,in->n", a, b)


def cross(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.cross(a, b, axis=0)


def norm(a: np.ndarray) -> np.ndarray:
    return np.sqrt(dot(a, a))


def angle_between(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """The angle between two vectors, 0 .. 180 deg (atan2 of |a x b| and a . b: accurate near 0 and 180, unlike
    acos); missing where either is the zero vector."""
    ang = np.degrees(np.arctan2(norm(cross(a, b)), dot(a, b)))
    return np.where((norm(a) > 0) & (norm(b) > 0), ang, np.nan)


def unit(a: np.ndarray) -> np.ndarray:
    n = norm(a)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(n > 0, a / np.where(n > 0, n, 1.0), np.nan)


def along(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """The component of a along b (scalar projection a . b / |b|), signed."""
    nb = norm(b)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(nb > 0, dot(a, b) / np.where(nb > 0, nb, 1.0), np.nan)


def projected(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """The part of a along b, as a vector ((a . u) u, u = b / |b|)."""
    u = unit(b)
    return dot(a, u) * u


def perpendicular(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """The part of a across b, as a vector (a minus its part along b)."""
    return a - projected(a, b)


# ----------------------------------------------------------------------------- rotations (3, 3, n)
def _axis_rot(k: int, ang: np.ndarray) -> np.ndarray:
    """(3, 3, n) the active rotation about axis k (0 x, 1 y, 2 z) by `ang` radians."""
    c, s = np.cos(ang), np.sin(ang)
    o, z = np.ones_like(ang), np.zeros_like(ang)
    if k == 0:
        return np.array([[o, z, z], [z, c, -s], [z, s, c]])
    if k == 1:
        return np.array([[c, z, s], [z, o, z], [-s, z, c]])
    return np.array([[c, -s, z], [s, c, z], [z, z, o]])


def _order(order: str) -> Tuple[int, int, int]:
    o = str(order or "321")
    if o not in ORDERS:
        raise VectorError(f"Unknown Euler order {o!r}: use one of {', '.join(ORDERS)}.")
    return int(o[0]) - 1, int(o[1]) - 1, int(o[2]) - 1


def _parity(i: int, j: int, k: int) -> float:
    return 1.0 if (i, j, k) in ((0, 1, 2), (1, 2, 0), (2, 0, 1)) else -1.0


def _mul(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.einsum("ijn,jkn->ikn", a, b)


def _tr(a: np.ndarray) -> np.ndarray:
    return np.transpose(a, (1, 0, 2))


def euler_to_dcm(angles: np.ndarray, order: str = "321", rad: bool = False) -> np.ndarray:
    """(3, n) angles -> (3, 3, n) R (body -> reference). Angles as the module says: Tait-Bryan by axis (x, y, z);
    proper Euler in the order of the turns."""
    i, j, k = _order(order)
    a = np.asarray(angles, dtype=np.float64)
    a = a if rad else np.radians(a)
    turns = (a[i], a[j], a[k]) if len({i, j, k}) == 3 else (a[0], a[1], a[2])
    return _mul(_mul(_axis_rot(i, turns[0]), _axis_rot(j, turns[1])), _axis_rot(k, turns[2]))


def dcm_to_euler(R: np.ndarray, order: str = "321", rad: bool = False) -> np.ndarray:
    """(3, 3, n) R -> (3, n) angles in the given order's convention (the inverse of euler_to_dcm; at gimbal lock the
    first turn takes the whole of the combined angle)."""
    i, j, k = _order(order)
    if i != k:                                               # Tait-Bryan: R = Ri(a) Rj(b) Rk(c)
        e = _parity(i, j, k)
        b = np.arcsin(np.clip(e * R[i, k], -1.0, 1.0))
        a = np.arctan2(-e * R[j, k], R[k, k])
        c = np.arctan2(-e * R[i, j], R[i, i])
        lock = np.abs(np.cos(b)) < 1e-9
        if lock.any():                                       # c := 0, a takes the rest
            a = np.where(lock, np.arctan2(e * R[k, j], R[j, j]), a)
            c = np.where(lock, 0.0, c)
        out = np.empty((3,) + np.shape(a))
        out[i], out[j], out[k] = a, b, c
    else:                                                    # proper Euler: R = Ri(a) Rj(b) Ri(c)
        m = 3 - i - j
        e = _parity(i, j, m)
        b = np.arccos(np.clip(R[i, i], -1.0, 1.0))
        a = np.arctan2(R[j, i], -e * R[m, i])
        c = np.arctan2(R[i, j], e * R[i, m])
        lock = np.abs(np.sin(b)) < 1e-9
        if lock.any():
            cb = np.sign(R[i, i])
            a = np.where(lock, np.arctan2(-e * R[j, m] * cb, R[m, m] * cb), a)
            c = np.where(lock, 0.0, c)
        out = np.array([a, b, c])
    return out if rad else np.degrees(out)


def quat_to_dcm(q: np.ndarray) -> np.ndarray:
    """(4, n) Hamilton w-first -> (3, 3, n), normalised first (logs drift a little off unit length). The same matrix
    as svcore/analysis._rotation."""
    with np.errstate(invalid="ignore", divide="ignore"):
        w, x, y, z = q / np.linalg.norm(q, axis=0)
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
        [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
        [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def dcm_to_quat(R: np.ndarray) -> np.ndarray:
    """(3, 3, n) -> (4, n) w-first, w >= 0, then made continuous along the record (no sign flips between neighbours).
    Shepperd's method: the largest of the four candidates, so it is accurate at any attitude."""
    tr = R[0, 0] + R[1, 1] + R[2, 2]
    cand = np.array([tr, R[0, 0], R[1, 1], R[2, 2]])
    pick = np.argmax(np.nan_to_num(cand, nan=-np.inf), axis=0)
    n = R.shape[2]
    q = np.full((4, n), np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        s = np.sqrt(np.maximum(1 + tr, 0)) * 2
        w0 = np.array([s / 4, (R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s])
        s = np.sqrt(np.maximum(1 + R[0, 0] - R[1, 1] - R[2, 2], 0)) * 2
        w1 = np.array([(R[2, 1] - R[1, 2]) / s, s / 4, (R[0, 1] + R[1, 0]) / s, (R[0, 2] + R[2, 0]) / s])
        s = np.sqrt(np.maximum(1 - R[0, 0] + R[1, 1] - R[2, 2], 0)) * 2
        w2 = np.array([(R[0, 2] - R[2, 0]) / s, (R[0, 1] + R[1, 0]) / s, s / 4, (R[1, 2] + R[2, 1]) / s])
        s = np.sqrt(np.maximum(1 - R[0, 0] - R[1, 1] + R[2, 2], 0)) * 2
        w3 = np.array([(R[1, 0] - R[0, 1]) / s, (R[0, 2] + R[2, 0]) / s, (R[1, 2] + R[2, 1]) / s, s / 4])
    for k, cnd in enumerate((w0, w1, w2, w3)):
        sel = pick == k
        q[:, sel] = cnd[:, sel]
    q = np.where(q[0] < 0, -q, q)
    if n > 1:                                                # neighbours on the same side (q ~ -q)
        d = np.einsum("in,in->n", q[:, 1:], q[:, :-1])
        flip = np.r_[False, np.cumsum(np.nan_to_num(d) < 0) % 2 == 1]
        q = np.where(flip, -q, q)
    return q


def quat_mul(p: np.ndarray, q: np.ndarray) -> np.ndarray:
    """Hamilton product p (x) q, w-first: the rotation q, then p (as R_p . R_q)."""
    pw, px, py, pz = p
    qw, qx, qy, qz = q
    return np.array([pw * qw - px * qx - py * qy - pz * qz,
                     pw * qx + px * qw + py * qz - pz * qy,
                     pw * qy - px * qz + py * qw + pz * qx,
                     pw * qz + px * qy - py * qx + pz * qw])


def rotation_angle(R: np.ndarray) -> np.ndarray:
    """The angle (deg, 0 .. 180) of the rotation R, from its quaternion (accurate near 0, unlike acos of the trace)."""
    q = dcm_to_quat(R)
    return np.degrees(2 * np.arctan2(np.linalg.norm(q[1:], axis=0), np.abs(q[0])))


# ----------------------------------------------------------------------------- the "vector" operation
#: fn -> (inputs, outputs): "v" a vector (3 signals), "a" an attitude (its form's signal count)
TWO = ("dot", "cross", "angle", "diff", "diffmag", "along", "across", "proj", "perp")
ONE = ("unit", "deriv", "integ")
ATT = ("rotate", "attconv", "attcompose", "atterror", "attangle")
FNS = TWO + ONE + ATT
SCALAR = {"dot", "angle", "diffmag", "along", "across", "attangle"}
FN_SYM = {"dot": "·", "cross": "×", "angle": "∠", "diff": "−", "diffmag": "|−|", "along": "∥", "across": "⊥",
          "proj": "∥", "perp": "⊥"}


def att_count(form: str) -> int:
    return {"euler": 3, "quat": 4, "dcm": 9}.get(str(form or "euler"), 0)


def _form(form: Optional[str]) -> str:
    f = str(form or "euler")
    if f not in ("euler", "quat", "dcm"):
        raise VectorError("An attitude is roll / pitch / yaw (euler), a quaternion (quat) or a DCM (dcm).")
    return f


def sources_needed(p: Dict) -> int:
    fn = str(p.get("fn", ""))
    if fn in TWO:
        return 6
    if fn in ONE:
        return 3
    if fn == "rotate":
        return 3 + att_count(_form(p.get("att")))
    if fn == "attconv":
        return att_count(_form(p.get("att")))
    if fn in ("attcompose", "atterror", "attangle"):
        return att_count(_form(p.get("att"))) + att_count(_form(p.get("att_b", p.get("att"))))
    raise VectorError(f"Unknown vector operation {fn!r}: use one of {', '.join(FNS)}.")


def out_count(p: Dict) -> int:
    fn = str(p.get("fn", ""))
    if fn in SCALAR:
        return 1
    if fn in ("attconv", "attcompose", "atterror"):
        return {"euler": 3, "quat": 4, "dcm": 9}[_form(p.get("out", "euler"))]
    return 3


def out_labels(p: Dict) -> List[str]:
    """The components' names of a result (the group's members)."""
    fn = str(p.get("fn", ""))
    if fn in SCALAR:
        return [fn]
    if fn in ("attconv", "attcompose", "atterror"):
        f = _form(p.get("out", "euler"))
        if f == "quat":
            return ["qw", "qx", "qy", "qz"]
        if f == "dcm":
            return [f"R{r}{c}" for r in (1, 2, 3) for c in (1, 2, 3)]
        o = str(p.get("out_order") or "321")
        return ["roll", "pitch", "yaw"] if o in TAIT_BRYAN else ["a1", "a2", "a3"]
    return ["x", "y", "z"]


def vector_name(n: Sequence[str], p: Dict) -> str:
    """A short formula for the list's tooltip: "Acc × Gyro.y", "∠(Acc, Gyro)", "rotate(VelX…, att).x"."""
    fn = str(p.get("fn", ""))
    labels = out_labels(p)
    ax = int(p.get("axis", 0) or 0)
    part = "" if fn in SCALAR else f".{labels[ax] if 0 <= ax < len(labels) else '?'}"
    a = f"({', '.join(n[:3])})"
    if fn in TWO:
        b = f"({', '.join(n[3:6])})"
        if fn in ("angle", "diffmag", "across", "along"):
            return {"angle": f"∠{a}{b}", "diffmag": f"|{a} − {b}|", "along": f"{a} ∥ {b}", "across": f"|{a} ⊥ {b}|"}[fn]
        return f"{a} {FN_SYM[fn]} {b}{part}"
    if fn in ONE:
        return {"unit": f"unit{a}", "deriv": f"d/dt{a}", "integ": f"∫{a} dt"}[fn] + part
    return f"{fn}({', '.join(n)}){part}"


def _attitude(rows: np.ndarray, form: str, order: str, rad: bool) -> np.ndarray:
    if form == "quat":
        return quat_to_dcm(rows)
    if form == "dcm":
        return rows.reshape(3, 3, -1)
    return euler_to_dcm(rows, order, rad)


def _att_out(R: np.ndarray, p: Dict, rad: bool) -> np.ndarray:
    f = _form(p.get("out", "euler"))
    if f == "quat":
        return dcm_to_quat(R)
    if f == "dcm":
        return R.reshape(9, -1)
    return dcm_to_euler(R, str(p.get("out_order") or "321"), rad)


def compute_vector(t: np.ndarray, rows: np.ndarray, p: Dict, scalar_op=None) -> np.ndarray:
    """rows: every source on the time base t, stacked (k, n). Returns the result's components (m, n).
    scalar_op(op, t, y): the derivative / integral of one signal (svcore/analysis.compute), so a vector's are the
    same numbers as its components' own."""
    fn = str(p.get("fn", ""))
    rad = p.get("unit") == "rad"
    if fn in TWO:
        a, b = rows[0:3], rows[3:6]
        if fn == "dot":
            return dot(a, b)[None]
        if fn == "cross":
            return cross(a, b)
        if fn == "angle":
            return angle_between(a, b)[None]
        if fn == "diff":
            return a - b
        if fn == "diffmag":
            return norm(a - b)[None]
        if fn == "along":
            return along(a, b)[None]
        if fn == "across":
            return norm(perpendicular(a, b))[None]
        if fn == "proj":
            return projected(a, b)
        return perpendicular(a, b)
    if fn in ONE:
        a = rows[0:3]
        if fn == "unit":
            return unit(a)
        if scalar_op is None:
            raise VectorError("A vector's derivative / integral needs the signal operations.")
        return np.vstack([scalar_op("derivative" if fn == "deriv" else "integral", t, a[k]) for k in range(3)])
    form = _form(p.get("att"))
    order = str(p.get("order") or "321")
    if fn == "rotate":
        v = rows[0:3]
        R = _attitude(rows[3:], form, order, rad)
        if p.get("dir", "b2r") == "r2b":
            return np.einsum("jin,jn->in", R, v)
        return np.einsum("ijn,jn->in", R, v)
    na = att_count(form)
    Ra = _attitude(rows[:na], form, order, rad)
    if fn == "attconv":
        return _att_out(_tr(Ra) if p.get("invert") else Ra, p, rad)
    form_b = _form(p.get("att_b", form))
    Rb = _attitude(rows[na:], form_b, str(p.get("order_b") or order), rad)
    if fn == "attcompose":
        return _att_out(_mul(Ra, Rb), p, rad)
    Re = _mul(_tr(Ra), Rb)
    if fn == "attangle":
        return rotation_angle(Re)[None]
    return _att_out(Re, p, rad)
