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
  - a quaternion may be given scalar last (x, y, z, w: params.qlast) and any source the other way round (params.rev:
    reference -> body - a passive quaternion, a DCM column by column or of the transpose); it is turned into the
    convention above first. A quaternion off unit length is normalised and a DCM that is not orthonormal is made so
    (the nearest rotation) before use, and how far off they were is said on the result;
  - composing A then B (R_A . R_B) is "B relative to A": B's body in A's reference when B is given relative to A's
    body; the ERROR between two attitudes A and B is computed THROUGH the quaternion, q_err = q_A (x) q_B^-1
    (R_A . R_B^T, in the reference axes): one rotation, right at any attitude (Euler angles are singular at a
    pitch of +-90 deg, where roll and yaw are not separately defined) and zero for q and -q - given as one angle
    (0 .. 180 deg), as a rotation vector (three small angles, deg) or in any output form; the plain differences of
    the two sets of Euler angles (wrapped to +-180) are there too, for who wants to see them.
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
        # atan2 of the sine and the cosine (from the same row), not asin: well conditioned near +-90
        b = np.arctan2(e * R[i, k], np.hypot(R[i, i], R[i, j]))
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
        b = np.arctan2(np.hypot(R[i, j], R[i, m]), R[i, i])     # not acos: well conditioned near 0 and 180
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


def quat_angle(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """The angle (deg, 0 .. 180) of the rotation between two quaternions (w first): the error quaternion
    e = a (x) conj(b) and 2 atan2(|e_xyz|, |e_w|) - exactly 0 for q against q or -q (the vector part cancels term by
    term), accurate for tiny angles and near 180 (no acos / sqrt(1 - d^2) of a value rounded near 1). Independent of
    the two lengths, so nothing is normalised; missing where either is the zero quaternion."""
    aw, av, bw, bv = a[0], np.asarray(a[1:]), b[0], np.asarray(b[1:])
    ew = aw * bw + dot(av, bv)
    ev = bw * av - aw * bv - cross(av, bv)                   # grouped so q against -q cancels exactly
    ang = np.degrees(2 * np.arctan2(norm(ev), np.abs(ew)))
    return np.where((np.linalg.norm(a, axis=0) > 0) & (np.linalg.norm(b, axis=0) > 0), ang, np.nan)


def rotation_angle(R: np.ndarray) -> np.ndarray:
    """The angle (deg, 0 .. 180) of the rotation R, from its quaternion (accurate near 0, unlike acos of the trace)."""
    q = dcm_to_quat(R)
    return np.degrees(2 * np.arctan2(np.linalg.norm(q[1:], axis=0), np.abs(q[0])))


# ----------------------------------------------------------------------------- health of an attitude
NORM_TOL = 1e-3          # |q| or R's orthonormality off by more: said on the result (and corrected before use)
LOCK_DEG = 3.0           # the middle Euler angle within this of its singular value: "near gimbal lock"


def orthonormalise(R: np.ndarray) -> np.ndarray:
    """The nearest rotation to each (3, 3) matrix (polar decomposition by SVD, det +1)."""
    M = np.transpose(R, (2, 0, 1))
    out = np.full(M.shape, np.nan)
    ok = np.isfinite(M).all(axis=(1, 2))
    if ok.any():
        U, _, Vt = np.linalg.svd(M[ok])
        d = np.sign(np.linalg.det(U @ Vt))
        U[:, :, 2] *= d[:, None]
        out[ok] = U @ Vt
    return np.transpose(out, (1, 2, 0))


def _worst(t: Optional[np.ndarray], dev: np.ndarray) -> Optional[Dict[str, float]]:
    if not np.isfinite(dev).any():
        return None
    k = int(np.nanargmax(dev))
    if not dev[k] > NORM_TOL:
        return None
    return {"max": float(dev[k]), "at": float(t[k]) if t is not None and k < len(t) else float(k)}


def quat_health(q: np.ndarray, t: Optional[np.ndarray] = None) -> Optional[Dict[str, float]]:
    """The largest | |q| - 1 | and where (None when within NORM_TOL)."""
    return _worst(t, np.abs(np.linalg.norm(q, axis=0) - 1.0))


def dcm_health(R: np.ndarray, t: Optional[np.ndarray] = None) -> Optional[Dict[str, float]]:
    """The largest element of |R^T R - I| (or of |det R - 1| when larger) and where."""
    RtR = np.einsum("jin,jkn->ikn", R, R) - np.eye(3)[:, :, None]
    dev = np.maximum(np.abs(RtR).max(axis=(0, 1)), np.abs(np.linalg.det(np.transpose(R, (2, 0, 1))) - 1.0))
    return _worst(t, dev)


def near_lock(angles: np.ndarray, order: str, rad: bool = False) -> np.ndarray:
    """Where the middle angle of `order` is within LOCK_DEG of its singular value (±90 for 3-2-1 and the other
    Tait-Bryan orders, 0 / 180 for 3-1-3 and the other proper ones): roll and yaw (the first and last turns) are not
    separately meaningful there - only their sum or difference is."""
    i, j, k = _order(order)
    mid = np.asarray(angles[j] if i != k else angles[1], dtype=np.float64)
    m = np.degrees(mid) if rad else mid
    with np.errstate(invalid="ignore"):
        return (np.abs(np.abs(m) - 90.0) < LOCK_DEG) if i != k else ((np.abs(m) < LOCK_DEG) | (np.abs(np.abs(m) - 180.0) < LOCK_DEG))


def stretches_of(t: np.ndarray, mask: np.ndarray, cap: int = 200) -> List[List[float]]:
    """[start, end] times of the runs of True in mask."""
    m = np.asarray(mask, dtype=bool)
    if not m.any():
        return []
    d = np.diff(np.r_[0, m.astype(np.int8), 0])
    a, b = np.flatnonzero(d == 1), np.flatnonzero(d == -1) - 1
    return [[float(t[x]), float(t[y])] for x, y in zip(a[:cap], b[:cap])]


def rotvec(R: np.ndarray) -> np.ndarray:
    """(3, n) the rotation vector (axis x angle, degrees) of R - small angles for a small rotation, the three
    components of an error without any Euler singularity."""
    q = dcm_to_quat(R)
    q = np.where(q[0] < 0, -q, q)
    v = q[1:]
    s = np.linalg.norm(v, axis=0)
    ang = 2 * np.arctan2(s, q[0])
    with np.errstate(invalid="ignore", divide="ignore"):
        k = np.where(s > 1e-12, ang / np.where(s > 1e-12, s, 1.0), 2.0)
    return np.degrees(v * k)


# ----------------------------------------------------------------------------- turning, and a velocity over the ground
def euler_rates(pqr: np.ndarray, rpy: np.ndarray) -> np.ndarray:
    """Body rates (3, n) with roll / pitch / yaw (rad, 3-2-1) -> d(roll, pitch, yaw)/dt, in the rates' own unit. At a pitch of +-90
    roll and yaw turn about one axis: missing there."""
    (p, q, r), (sf, cf) = pqr, (np.sin(rpy[0]), np.cos(rpy[0]))
    ct, st = np.cos(rpy[1]), np.sin(rpy[1])
    ct = np.where(np.abs(ct) < 1e-9, np.nan, ct)
    a = q * sf + r * cf
    return np.array([p + a * st / ct, np.where(np.isnan(ct), np.nan, q * cf - r * sf), a / ct])


def body_rates(rates: np.ndarray, rpy: np.ndarray) -> np.ndarray:
    """The reverse: d(roll, pitch, yaw)/dt -> p, q, r (right at any pitch)."""
    (f, h, s), (sf, cf), (st, ct) = rates, (np.sin(rpy[0]), np.cos(rpy[0])), (np.sin(rpy[1]), np.cos(rpy[1]))
    return np.array([f - s * st, h * cf + s * sf * ct, -h * sf + s * cf * ct])


def attitude_rates(t: np.ndarray, R: np.ndarray) -> np.ndarray:
    """The body rates (deg/s) of an attitude over time: the turn from each sample to the next, in body axes, the two sides of a
    sample weighted as np.gradient does. Through the rotation, so no wrap, no gimbal lock and no q / -q in it."""
    turn = rotvec(np.einsum("jin,jkn->ikn", R[:, :, :-1], R[:, :, 1:]))
    h = np.diff(t)
    with np.errstate(invalid="ignore", divide="ignore"):
        w = np.where(h > 0, turn / np.where(h > 0, h, 1.0), np.nan)
    out = np.empty((3, len(t)))
    out[:, 0], out[:, -1] = w[:, 0], w[:, -1]
    if len(t) > 2:
        a, b = h[:-1], h[1:]
        out[:, 1:-1] = (b * w[:, :-1] + a * w[:, 1:]) / (a + b)
    return out


def over_ground(v: np.ndarray) -> np.ndarray:
    """A velocity N / E / D -> speed over the ground, course (deg, 0 .. 360 from north, clockwise; missing while it stands), flight-path
    angle (deg, up +)."""
    s = np.hypot(v[0], v[1])
    c = np.degrees(np.arctan2(v[1], v[0])) % 360.0
    return np.array([s, np.where(s > 0, np.where(c >= 360.0, 0.0, c), np.nan), np.degrees(np.arctan2(-v[2], s))])


# ----------------------------------------------------------------------------- the "vector" operation
TWO = ("dot", "cross", "angle", "diff", "diffmag", "along", "across", "proj", "perp")
ONE = ("unit", "deriv", "integ")
ATT = ("rotate", "attconv", "attcompose", "atterror", "attangle", "eulerdiff", "eulerrates", "bodyrates", "attrates", "nogravity")
NAV = ("course",)                                            # of a velocity over the ground
G0 = 9.80665
FNS = TWO + ONE + ATT + NAV
SCALAR = {"dot", "angle", "diffmag", "along", "across", "attangle"}
FN_SYM = {"dot": "·", "cross": "×", "angle": "∠", "diff": "−", "diffmag": "|−|", "along": "∥", "across": "⊥",
          "proj": "∥", "perp": "⊥"}
OUT_FORMS = {"euler": 3, "quat": 4, "dcm": 9, "rotvec": 3, "axisangle": 4}


def att_count(form: str) -> int:
    return {"euler": 3, "quat": 4, "dcm": 9}.get(str(form or "euler"), 0)


def _form(form: Optional[str]) -> str:
    f = str(form or "euler")
    if f not in ("euler", "quat", "dcm"):
        raise VectorError("An attitude is roll / pitch / yaw (euler), a quaternion (quat) or a DCM (dcm).")
    return f


def _out_form(p: Dict) -> str:
    f = str(p.get("out") or "euler")
    if f not in OUT_FORMS:
        raise VectorError(f"Unknown attitude output {f!r}: use euler, quat, dcm, rotvec or axisangle.")
    return f


def sources_needed(p: Dict) -> int:
    fn = str(p.get("fn", ""))
    if fn in TWO:
        return 6
    if fn in ONE or fn in NAV or (fn == "nogravity" and p.get("frame", "body") != "body"):
        return 3
    if fn == "attrates":
        return att_count(_form(p.get("att")))
    if fn in ("rotate", "eulerrates", "bodyrates", "nogravity"):
        return 3 + att_count(_form(p.get("att")))
    if fn == "attconv":
        return att_count(_form(p.get("att")))
    if fn in ("attcompose", "atterror", "attangle", "eulerdiff"):
        return att_count(_form(p.get("att"))) + att_count(_form(p.get("att_b", p.get("att"))))
    raise VectorError(f"Unknown vector operation {fn!r}: use one of {', '.join(FNS)}.")


def _att_out_fn(fn: str) -> bool:
    return fn in ("attconv", "attcompose", "atterror")


def out_count(p: Dict) -> int:
    fn = str(p.get("fn", ""))
    if fn in SCALAR:
        return 1
    if _att_out_fn(fn):
        return OUT_FORMS[_out_form(p)]
    return 3


def out_labels(p: Dict) -> List[str]:
    """The components' names of a result (the group's members)."""
    fn = str(p.get("fn", ""))
    if fn in SCALAR:
        return [fn]
    if fn == "eulerrates":
        return ["roll_rate", "pitch_rate", "yaw_rate"]
    if fn in ("bodyrates", "attrates"):
        return ["p", "q", "r"]
    if fn == "course":
        return ["ground_speed", "course", "flight_path"]
    if fn == "eulerdiff":
        o = str(p.get("out_order") or p.get("order") or "321")
        return ["droll", "dpitch", "dyaw"] if o in TAIT_BRYAN else ["da1", "da2", "da3"]
    if _att_out_fn(fn):
        f = _out_form(p)
        if f == "quat":
            return ["qw", "qx", "qy", "qz"]
        if f == "dcm":
            return [f"R{r}{c}" for r in (1, 2, 3) for c in (1, 2, 3)]
        if f == "rotvec":
            return ["rx", "ry", "rz"]
        if f == "axisangle":
            return ["ax", "ay", "az", "angle"]
        o = str(p.get("out_order") or "321")
        return ["roll", "pitch", "yaw"] if o in TAIT_BRYAN else ["a1", "a2", "a3"]
    return ["x", "y", "z"]


def vector_name(n: Sequence[str], p: Dict) -> str:
    """A short formula for the list's tooltip: "(AccX, AccY, AccZ) × (GyrX, GyrY, GyrZ).y", "∠(...)(...)"."""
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


def _attitude(rows: np.ndarray, p: Dict, suffix: str, t: Optional[np.ndarray], rep: Optional[Dict]) -> np.ndarray:
    """R (body -> reference) of one attitude source. Its spec: att / order / qlast / rev (suffix "" or "_b"):
    qlast - the quaternion is (x, y, z, w); rev - the source is given the other way round (reference -> body: a
    passive quaternion, a DCM column by column or of the transpose), so it is transposed. A quaternion is normalised
    and a DCM re-orthonormalised before use; how far off they were is said (rep["attitude"])."""
    form = _form(p.get("att" + suffix, p.get("att")))
    rad = p.get("unit") == "rad"
    said = None
    if form == "quat":
        q = rows[[3, 0, 1, 2]] if p.get("qlast" + suffix) else rows
        said = quat_health(q, t)
        R = quat_to_dcm(q)
    elif form == "dcm":
        R = rows.reshape(3, 3, -1)
        said = dcm_health(R, t)
        if said is not None:
            R = orthonormalise(R)
    else:
        R = euler_to_dcm(rows, str(p.get("order" + suffix) or p.get("order") or "321"), rad)
    if said is not None and rep is not None:
        rep.setdefault("attitude", {})["quat" if form == "quat" else "dcm"] = said
    return _tr(R) if p.get("rev" + suffix) else R


def _att_out(R: np.ndarray, p: Dict, t: Optional[np.ndarray], rep: Optional[Dict]) -> np.ndarray:
    f = _out_form(p)
    rad = p.get("unit") == "rad"
    if f == "quat":
        q = dcm_to_quat(R)
        return np.where(q[0] < 0, -q, q) if p.get("qsign") == "pos" else q
    if f == "dcm":
        return R.reshape(9, -1)
    if f == "rotvec":
        return rotvec(R)
    if f == "axisangle":
        rv = rotvec(R)
        ang = np.linalg.norm(rv, axis=0)
        with np.errstate(invalid="ignore", divide="ignore"):
            ax = np.where(ang > 0, rv / np.where(ang > 0, ang, 1.0), np.nan)
        return np.vstack([ax, ang])
    order = str(p.get("out_order") or "321")
    e = dcm_to_euler(R, order, rad)
    _lock_note(e, order, rad, t, rep)
    if p.get("unwrap"):
        full = 2 * np.pi if rad else 360.0
        for k in range(3):
            ok = np.isfinite(e[k])
            if ok.sum() > 1:
                e[k][ok] = np.unwrap(e[k][ok], period=full)
    return e


def _lock_note(e: np.ndarray, order: str, rad: bool, t: Optional[np.ndarray], rep: Optional[Dict]) -> None:
    if t is None or rep is None:
        return
    s = stretches_of(t, near_lock(e, order, rad))
    if s:
        rep.setdefault("attitude", {})["gimbal"] = s


def compute_vector(t: np.ndarray, rows: np.ndarray, p: Dict, scalar_op=None, rep: Optional[Dict] = None) -> np.ndarray:
    """rows: every source on the time base t, stacked (k, n). Returns the result's components (m, n).
    scalar_op(op, t, y): the derivative / integral of one signal (svcore/analysis.compute), so a vector's are the
    same numbers as its components' own. rep: what is said on the result (an attitude's health, gimbal lock)."""
    fn = str(p.get("fn", ""))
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
    if fn == "course":
        enu = p.get("frame") == "enu"
        out = over_ground(np.array([rows[1], rows[0], -rows[2]]) if enu else rows[0:3])
        return np.vstack([out[0], np.radians(out[1:])]) if p.get("unit") == "rad" else out
    if fn == "nogravity":                        # an accelerometer measures a - g: standing still it reads 1 g upwards
        g, frame = float(p.get("g") or G0), str(p.get("frame") or "body")
        if frame == "ned":
            return rows[0:3] + np.array([[0.0], [0.0], [g]])
        if frame == "enu":
            return rows[0:3] - np.array([[0.0], [0.0], [g]])
        return rows[0:3] + g * _attitude(rows[3:], p, "", t, rep)[2]
    if fn == "attrates":
        w = attitude_rates(t, _attitude(rows, p, "", t, rep))
        return np.radians(w) if p.get("unit") == "rad" else w
    if fn in ("eulerrates", "bodyrates"):
        rpy = dcm_to_euler(_attitude(rows[3:], p, "", t, rep), "321", True)
        _lock_note(rpy, "321", True, t, rep)
        return (euler_rates if fn == "eulerrates" else body_rates)(rows[0:3], rpy)
    if fn == "rotate":
        v = rows[0:3]
        R = _attitude(rows[3:], p, "", t, rep)
        if p.get("dir", "b2r") == "r2b":
            return np.einsum("jin,jn->in", R, v)
        return np.einsum("ijn,jn->in", R, v)
    na = att_count(_form(p.get("att")))
    Ra = _attitude(rows[:na], p, "", t, rep)
    if fn == "attconv":
        return _att_out(_tr(Ra) if p.get("invert") else Ra, p, t, rep)
    Rb = _attitude(rows[na:], p, "_b", t, rep)
    if fn == "attcompose":
        return _att_out(_mul(Ra, Rb), p, t, rep)
    if fn == "eulerdiff":                        # the plain differences of the two sets of Euler angles, +-180
        rad = p.get("unit") == "rad"
        order = str(p.get("out_order") or p.get("order") or "321")
        nb = att_count(_form(p.get("att_b", p.get("att"))))

        def own(sl, R, suffix):                  # Euler angles given in this order: as given (also at gimbal lock)
            if _form(p.get("att" + suffix, p.get("att"))) == "euler" and not p.get("rev" + suffix) \
                    and str(p.get("order" + suffix) or p.get("order") or "321") == order:
                return sl
            return dcm_to_euler(R, order, rad)
        ea, eb = own(rows[:na], Ra, ""), own(rows[na:na + nb], Rb, "_b")
        _lock_note(ea, order, rad, t, rep)
        full = 2 * np.pi if rad else 360.0
        return (ea - eb + full / 2) % full - full / 2
    # the error THROUGH the quaternion: q_err = q_a (x) q_b^-1, i.e. R_a . R_b^T (in the reference axes) - one
    # rotation, well defined at any attitude (no Euler singularity), zero for q and -q
    Re = _mul(Ra, _tr(Rb))
    if fn == "attangle":
        return rotation_angle(Re)[None]
    return _att_out(Re, p, t, rep)
