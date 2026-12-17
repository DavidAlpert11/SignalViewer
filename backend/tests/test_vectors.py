"""ANC C1 / C3: operations between triples and on attitudes (svcore/vectors.py, the "vector" op of analysis.compute)."""
import numpy as np
import pytest

from svcore import vectors as V
from svcore.analysis import OpError, _rotation, compute

RNG = np.random.default_rng(7)
T = np.arange(0, 2, 0.01)
A = RNG.normal(size=(3, len(T)))
B = RNG.normal(size=(3, len(T)))


def sigs(*rows, t=T):
    return [(t, np.asarray(r, dtype=np.float64)) for r in rows]


def op(srcs, **p):
    """every component of the result, as the app makes them (one derived signal per axis)"""
    m = V.out_count(p)
    out = [compute("vector", srcs, {**p, "axis": k}) for k in range(m)]
    return out[0][0], np.vstack([y for _, y in out])


# ------------------------------------------------------------------ C1: two vectors, one vector
def test_two_vectors_against_numpy():
    s = sigs(*A, *B)
    assert np.allclose(op(s, fn="dot")[1][0], np.sum(A * B, axis=0))
    assert np.allclose(op(s, fn="cross")[1], np.cross(A.T, B.T).T)
    cosang = np.sum(A * B, axis=0) / np.linalg.norm(A, axis=0) / np.linalg.norm(B, axis=0)
    # checked through its cosine (well conditioned everywhere), not against acos (not near 0 / 180)
    assert np.allclose(np.cos(np.radians(op(s, fn="angle")[1][0])), cosang, atol=1e-12)
    assert np.allclose(op(s, fn="diff")[1], A - B)
    assert np.allclose(op(s, fn="diffmag")[1][0], np.linalg.norm(A - B, axis=0))
    nb = np.linalg.norm(B, axis=0)
    along = np.sum(A * B, axis=0) / nb
    assert np.allclose(op(s, fn="along")[1][0], along)
    proj = along * B / nb
    assert np.allclose(op(s, fn="proj")[1], proj)
    assert np.allclose(op(s, fn="perp")[1], A - proj)
    assert np.allclose(op(s, fn="across")[1][0], np.linalg.norm(A - proj, axis=0))
    # the parts add up: along² + across² = |A|²
    assert np.allclose(along ** 2 + op(s, fn="across")[1][0] ** 2, np.sum(A * A, axis=0))


def test_one_vector():
    s = sigs(*A)
    u = op(s, fn="unit")[1]
    assert np.allclose(np.linalg.norm(u, axis=0), 1.0)
    d = op(s, fn="deriv")[1]
    for k in range(3):                                         # the same numbers as each component's own derivative
        assert np.allclose(d[k], compute("derivative", sigs(A[k]), {})[1], equal_nan=True)
    i = op(s, fn="integ")[1]
    assert np.allclose(i[2], compute("integral", sigs(A[2]), {})[1], equal_nan=True)


def test_other_sample_times_use_the_first_grid():
    tb = np.arange(0, 2, 0.003)
    smooth = np.vstack([np.sin(T), np.cos(2 * T), T])
    s = sigs(*A) + [(tb, np.interp(tb, T, b)) for b in smooth]
    rep: dict = {}
    t, y = compute("vector", s, {"fn": "dot", "axis": 0}, report=rep)
    assert np.array_equal(t, T[T <= tb[-1]])
    assert rep["interpolated"]["sources"]
    assert np.allclose(y, np.sum(A * smooth, axis=0)[:len(t)], atol=0.01)


def test_wrong_inputs_are_said():
    with pytest.raises(OpError, match="needs 6 signals"):
        compute("vector", sigs(*A), {"fn": "cross", "axis": 0})
    with pytest.raises(OpError, match="component"):
        compute("vector", sigs(*A, *B), {"fn": "cross", "axis": 3})
    with pytest.raises(OpError, match="Unknown vector operation"):
        compute("vector", sigs(*A), {"fn": "nope", "axis": 0})


def test_zero_vector_angle_is_missing():
    z = np.zeros(len(T))
    assert np.isnan(op(sigs(z, z, z, *B), fn="angle")[1][0]).all()


# ------------------------------------------------------------------ C3: attitudes
def _angles(order, n=300):
    i, j, k = V._order(order)
    a = np.vstack([RNG.uniform(-170, 170, n), RNG.uniform(-170, 170, n), RNG.uniform(-170, 170, n)])
    if i != k:
        a[j] = RNG.uniform(-85, 85, n)                         # the middle turn inside its range
    else:
        a[1] = RNG.uniform(5, 175, n)
    return a


@pytest.mark.parametrize("order", V.ORDERS)
def test_every_order_round_trips_through_the_dcm(order):
    a = _angles(order)
    R = V.euler_to_dcm(a, order)
    assert np.allclose(V.dcm_to_euler(R, order), a, atol=1e-8)
    assert np.allclose(V.euler_to_dcm(V.dcm_to_euler(R, order), order), R, atol=1e-12)
    q = V.dcm_to_quat(R)
    assert np.allclose(V.quat_to_dcm(q), R, atol=1e-12)


def test_321_is_the_frame_ops_matrix_and_the_formula_angles():
    a = _angles("321")
    assert np.allclose(V.euler_to_dcm(a, "321"), _rotation("euler", a, "deg"), atol=1e-12)
    q = V.dcm_to_quat(V.euler_to_dcm(a, "321"))
    from svcore.formula import evaluate
    roll = evaluate("q2roll(v0, v1, v2, v3)", sigs(*q, t=np.arange(q.shape[1]) * 0.01), lambda tt, ts, ys: np.interp(tt, ts, ys))[1]
    assert np.allclose(roll, a[0], atol=1e-8)


def test_known_90_degree_case():
    # yaw 90: the body's x axis points east
    R = V.euler_to_dcm(np.array([[0.0], [0.0], [90.0]]), "321")
    assert np.allclose(R[:, :, 0] @ [1, 0, 0], [0, 1, 0], atol=1e-12)
    s = sigs([1.0] * len(T), [0.0] * len(T), [0.0] * len(T), [0.0] * len(T), [0.0] * len(T), [90.0] * len(T))
    _, v = op(s, fn="rotate", att="euler")
    assert np.allclose(v[:, 0], [0, 1, 0], atol=1e-12)
    _, back = op(sigs(*v, [0.0] * len(T), [0.0] * len(T), [90.0] * len(T)), fn="rotate", att="euler", dir="r2b")
    assert np.allclose(back[:, 0], [1, 0, 0], atol=1e-12)


def test_conversions_through_the_op():
    a = _angles("321", len(T))
    q = V.dcm_to_quat(V.euler_to_dcm(a, "321"))
    _, e = op(sigs(*q), fn="attconv", att="quat", out="euler")
    assert np.allclose(e, a, atol=1e-8)
    _, e313 = op(sigs(*a), fn="attconv", att="euler", out="euler", out_order="313")
    assert np.allclose(V.euler_to_dcm(e313, "313"), V.euler_to_dcm(a, "321"), atol=1e-10)
    _, d = op(sigs(*q), fn="attconv", att="quat", out="dcm")
    _, q2 = op(sigs(*d), fn="attconv", att="dcm", out="quat")
    assert np.allclose(np.abs(np.sum(q2 * q, axis=0)), 1.0, atol=1e-10)
    # the inverse (conjugate): composed with the original it is no rotation
    _, qi = op(sigs(*q), fn="attconv", att="quat", out="quat", invert=True)
    _, ident = op(sigs(*q, *qi), fn="attcompose", att="quat", att_b="quat", out="quat")
    assert np.allclose(np.abs(ident[0]), 1.0, atol=1e-10)
    # the scalar part positive (the double cover's other half)
    _, qp = op(sigs(*q), fn="attconv", att="quat", out="quat", qsign="pos")
    assert (qp[0] >= 0).all()
    # rotation vector and axis / angle
    _, rv = op(sigs(*q), fn="attconv", att="quat", out="rotvec")
    _, aa = op(sigs(*q), fn="attconv", att="quat", out="axisangle")
    assert np.allclose(np.linalg.norm(rv, axis=0), aa[3]) and np.allclose(V.rotation_angle(V.quat_to_dcm(q)), aa[3])


def test_quaternion_product_is_the_matrix_product():
    p, q = V.dcm_to_quat(V.euler_to_dcm(_angles("321"), "321")), V.dcm_to_quat(V.euler_to_dcm(_angles("321"), "321"))
    assert np.allclose(V.quat_to_dcm(V.quat_mul(p, q)), V._mul(V.quat_to_dcm(p), V.quat_to_dcm(q)), atol=1e-12)


def test_attitude_error_identical_and_known():
    a = _angles("321", len(T))
    q = V.dcm_to_quat(V.euler_to_dcm(a, "321"))
    _, ang = op(sigs(*a, *q), fn="attangle", att="euler", att_b="quat")
    assert np.allclose(ang, 0.0, atol=1e-9)
    _, ang2 = op(sigs(*q, *(-q)), fn="attangle", att="quat", att_b="quat")     # q and -q: the same attitude
    assert np.allclose(ang2, 0.0, atol=1e-9)
    b = a.copy()
    b[2] = b[2] + 10.0                                         # 10 degrees more yaw
    _, ang3 = op(sigs(*a, *b), fn="attangle", att="euler", att_b="euler")
    assert np.allclose(ang3, 10.0, atol=1e-8)
    _, rv = op(sigs(*a, *b), fn="atterror", att="euler", att_b="euler", out="rotvec")
    assert np.allclose(np.linalg.norm(rv, axis=0), 10.0, atol=1e-8)
    assert np.allclose(rv[2], -10.0, atol=1e-8)                # about the reference's down axis: q_a (x) q_b^-1
    _, d = op(sigs(*a, *b), fn="eulerdiff", att="euler", att_b="euler")
    assert np.allclose(d[2], -10.0, atol=1e-8) and np.allclose(d[:2], 0.0, atol=1e-8)


def test_gimbal_lock_the_quaternion_error_stays_right():
    n = len(T)
    a = np.vstack([np.full(n, 30.0), np.full(n, 90.0), np.full(n, 20.0)])      # pitch exactly 90
    b = np.vstack([np.full(n, 50.0), np.full(n, 90.0), np.full(n, 40.0)])      # the same attitude (roll - yaw kept)
    _, ang = op(sigs(*a, *b), fn="attangle", att="euler", att_b="euler")
    assert np.allclose(ang, 0.0, atol=1e-9)                    # one attitude: zero error
    rep: dict = {}
    _, d = compute("vector", sigs(*a, *b), {"fn": "eulerdiff", "att": "euler", "att_b": "euler", "axis": 0}, report=rep)
    assert np.allclose(d, -20.0, atol=1e-6)                    # while the Euler differences say 20 degrees
    assert rep["attitude"]["gimbal"] == [[float(T[0]), float(T[-1])]]
    near = a.copy()
    near[1] = 89.0                                             # near it: marked too
    rep2: dict = {}
    compute("vector", sigs(*near), {"fn": "attconv", "att": "euler", "out": "euler", "axis": 0}, report=rep2)
    assert rep2["attitude"]["gimbal"]
    rep3: dict = {}
    compute("vector", sigs(*_angles("321", n)), {"fn": "attconv", "att": "euler", "out": "euler", "axis": 0}, report=rep3)
    assert "gimbal" not in rep3.get("attitude", {}) or all(b - a_ < 1 for a_, b in rep3["attitude"]["gimbal"])


def test_sign_flip_in_the_middle_gives_a_continuous_result():
    n = len(T)
    a = np.vstack([np.linspace(-20, 20, n), np.linspace(5, 15, n), np.linspace(170, 190, n)])
    q = V.dcm_to_quat(V.euler_to_dcm(a, "321"))
    q[:, n // 2:] *= -1                                         # the logger flipped to -q half way
    _, out = op(sigs(*q), fn="attconv", att="quat", out="quat")
    assert np.all(np.sum(out[:, 1:] * out[:, :-1], axis=0) > 0)   # neighbours agree
    _, e = op(sigs(*q), fn="attconv", att="quat", out="euler", unwrap=True)
    assert np.max(np.abs(np.diff(e[2]))) < 1.0                   # unwrapped: no 360 jump at yaw 180


def test_unnormalised_quaternion_and_skewed_dcm_are_corrected_and_said():
    a = _angles("321", len(T))
    R = V.euler_to_dcm(a, "321")
    q = V.dcm_to_quat(R) * 1.05
    rep: dict = {}
    _, e = compute("vector", sigs(*q), {"fn": "attconv", "att": "quat", "out": "euler", "axis": 0}, report=rep)
    assert np.allclose(e, a[0], atol=1e-8)
    assert rep["attitude"]["quat"]["max"] == pytest.approx(0.05, abs=1e-6)
    skew = R.copy()
    skew[0, 1, :] += 0.01
    rep2: dict = {}
    _, e2 = compute("vector", sigs(*skew.reshape(9, -1)), {"fn": "attconv", "att": "dcm", "out": "euler", "axis": 2}, report=rep2)
    assert rep2["attitude"]["dcm"]["max"] > 1e-3
    assert np.allclose(e2, a[2], atol=1.0)                     # the nearest rotation: within the skew
    assert V.dcm_health(V.orthonormalise(skew)) is None


def test_scalar_last_and_column_major_and_passive():
    a = _angles("321", len(T))
    R = V.euler_to_dcm(a, "321")
    q = V.dcm_to_quat(R)
    _, e = op(sigs(*q[[1, 2, 3, 0]]), fn="attconv", att="quat", qlast=True, out="euler")
    assert np.allclose(e, a, atol=1e-8)
    col = np.transpose(R, (1, 0, 2)).reshape(9, -1)            # written column by column
    _, e2 = op(sigs(*col), fn="attconv", att="dcm", rev=True, out="euler")
    assert np.allclose(e2, a, atol=1e-8)
    conj = q * np.array([[1], [-1], [-1], [-1]])               # a passive quaternion (reference -> body)
    _, e3 = op(sigs(*conj), fn="attconv", att="quat", rev=True, out="euler")
    assert np.allclose(e3, a, atol=1e-8)


def test_missing_samples_stay_missing():
    a = _angles("321", len(T))
    q = V.dcm_to_quat(V.euler_to_dcm(a, "321"))
    q[:, 10] = np.nan
    _, e = op(sigs(*q), fn="attconv", att="quat", out="euler")
    assert np.isnan(e[:, 10]).all() and np.isfinite(e[:, 11]).all()


def test_formula_quaternion_functions():
    from svcore.formula import evaluate
    a = _angles("321", len(T))
    q = V.dcm_to_quat(V.euler_to_dcm(a, "321"))
    al = lambda tt, ts, ys: np.interp(tt, ts, ys)               # noqa: E731
    assert np.allclose(evaluate("quat_norm(v0, v1, v2, v3)", sigs(*(2 * q)), al)[1], 2.0)
    assert np.allclose(evaluate("quat_angle(v0, v1, v2, v3, -v0, -v1, -v2, -v3)", sigs(*q), al)[1], 0.0, atol=1e-9)
    b = a.copy()
    b[0] += 5
    qb = V.dcm_to_quat(V.euler_to_dcm(b, "321"))
    assert np.allclose(evaluate("quat_angle(v0, v1, v2, v3, v4, v5, v6, v7)", sigs(*q, *qb), al)[1], 5.0, atol=1e-9)


def test_names_and_units():
    from svcore.derived_units import infer_unit
    assert V.vector_name(["AccX", "AccY", "AccZ", "GyrX", "GyrY", "GyrZ"], {"fn": "cross", "axis": 1}) == "(AccX, AccY, AccZ) × (GyrX, GyrY, GyrZ).y"
    assert V.out_labels({"fn": "attconv", "out": "quat"}) == ["qw", "qx", "qy", "qz"]
    assert infer_unit("vector", {"fn": "diff"}, ["m"] * 6) == "m"
    assert infer_unit("vector", {"fn": "angle"}, ["m"] * 6) == "deg"
    assert infer_unit("vector", {"fn": "deriv"}, ["m/s"] * 3) == "m/s²"


# ------------------------------------------------------------------ angles: exact at 0, tiny, and near 180 (every platform)
def _axis_quat(axis, theta):
    axis = np.asarray(axis, dtype=np.float64) / np.linalg.norm(axis)
    return np.r_[np.cos(theta / 2), np.sin(theta / 2) * axis][:, None]


def test_quaternion_angle_tiny_opposite_sign_and_near_180():
    rng = np.random.default_rng(11)
    q = rng.normal(size=(4, 50))
    q /= np.linalg.norm(q, axis=0)
    assert np.allclose(V.quat_angle(q, -q), 0.0, rtol=0, atol=1e-12)   # the vector part cancels term by term
    assert np.allclose(V.quat_angle(q, 3 * q), 0.0, rtol=0, atol=1e-12)   # lengths do not matter
    for theta in (1e-9, 1e-6, np.pi - 1e-9, np.pi - 1e-6, np.pi):
        b = V.quat_mul(q, np.repeat(_axis_quat([0.3, -0.5, 0.8], theta), 50, axis=1))
        assert np.allclose(V.quat_angle(q, b), np.degrees(theta), rtol=0, atol=1e-9), theta
        assert np.allclose(V.quat_angle(q, -b), np.degrees(theta), rtol=0, atol=1e-9), theta
    assert np.isnan(V.quat_angle(np.zeros((4, 1)), q[:, :1])).all()


def test_vector_angle_tiny_and_near_180():
    a = np.array([[1.0], [0.0], [0.0]])
    for theta in (0.0, 1e-9, 1e-6, np.pi - 1e-9, np.pi):
        b = np.array([[np.cos(theta)], [np.sin(theta)], [0.0]]) * 7.0
        assert np.allclose(V.angle_between(a, b), np.degrees(theta), rtol=0, atol=1e-9), theta
        assert np.allclose(V.angle_between(b, a), np.degrees(theta), rtol=0, atol=1e-9), theta


def test_attitude_error_tiny_and_near_180():
    a = _angles("321", len(T))
    for d in (1e-9, np.pi - 1e-9):
        b = a.copy()
        b[2] = b[2] + np.degrees(d)                            # yaw turned by d
        _, ang = op(sigs(*a, *b), fn="attangle", att="euler", att_b="euler")
        assert np.allclose(ang, np.degrees(d), rtol=0, atol=1e-9), d
        qa, qb = V.dcm_to_quat(V.euler_to_dcm(a, "321")), V.dcm_to_quat(V.euler_to_dcm(b, "321"))
        _, ang2 = op(sigs(*qa, *qb), fn="attangle", att="quat", att_b="quat")
        assert np.allclose(ang2, np.degrees(d), rtol=0, atol=1e-9), d


def test_euler_pitch_near_90_is_exact():
    n = 5
    for p in (90 - 1e-7, -(90 - 1e-7), 89.9999):
        a = np.vstack([np.full(n, 10.0), np.full(n, p), np.full(n, 30.0)])
        e = V.dcm_to_euler(V.euler_to_dcm(a, "321"), "321")
        assert np.allclose(e[1], p, rtol=0, atol=1e-9), p     # asin lost ~1e-6 deg here; atan2 does not
    b = np.vstack([np.full(n, 10.0), np.full(n, 1e-7), np.full(n, 30.0)])
    e = V.dcm_to_euler(V.euler_to_dcm(b, "313"), "313")         # proper order: the middle angle near 0
    assert np.allclose(e[1], 1e-7, rtol=0, atol=1e-9)
