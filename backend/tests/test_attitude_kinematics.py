"""What a GNC engineer had to write by hand (2026-12-25): body rates <-> Euler-angle rates, the body rates of an attitude, ground
speed / course / flight-path angle, gravity taken out of a specific force - each against scipy on random attitudes, near
gimbal lock and through the +-180 wrap; and what a derivative does with an angle that wraps; and how a quaternion no name
describes is read (svcore/quats.py)."""
import numpy as np
import pytest
from scipy.spatial.transform import Rotation as Rot

from app.store import Store
from svcore import quats
from svcore import vectors as V
from svcore.analysis import compute
from svcore.derived_units import infer_unit

RNG = np.random.default_rng(11)
N = 4000
YPR = np.vstack([RNG.uniform(-180, 180, N), RNG.uniform(-89.9, 89.9, N), RNG.uniform(-180, 180, N)])      # yaw, pitch, roll
ROT = Rot.from_euler("ZYX", YPR.T, degrees=True)
RPY = YPR[::-1]
QWXYZ = ROT.as_quat()[:, [3, 0, 1, 2]].T
T = np.arange(N) * 0.01


def op(rows, t=T, **p):
    out = [compute("vector", [(t, np.asarray(r, dtype=float)) for r in rows], {**p, "axis": k}) for k in range(V.out_count(p))]
    return np.vstack([y for _, y in out])


def small_turn(pqr, h):
    """d(roll, pitch, yaw)/dt of the attitudes ROT turning at pqr (deg/s, body axes), by scipy: a small turn each way"""
    def rpy(s):
        return (ROT * Rot.from_rotvec(np.radians(pqr.T) * s * h)).as_euler("ZYX", degrees=True).T[::-1]
    d = rpy(1.0) - rpy(-1.0)
    return ((d + 180) % 360 - 180) / (2 * h)


@pytest.mark.parametrize("att", ["euler", "quat"])
def test_body_rates_to_euler_rates_and_back_as_scipy(att):
    pqr = RNG.uniform(-50, 50, (3, N))
    rows = RPY if att == "euler" else QWXYZ
    got = op([*pqr, *rows], fn="eulerrates", att=att)
    flat = np.abs(RPY[1]) < 85                                   # scipy's small turn is itself exact to 1e-5 there
    want = small_turn(pqr, 1e-5)
    assert np.max(np.abs(got[:, flat] - want[:, flat])) < 1e-3
    back = op([*got, *rows], fn="bodyrates", att=att)
    assert np.max(np.abs(back - pqr)) < 1e-6                     # to 89.9 degrees of pitch
    assert V.out_labels({"fn": "eulerrates"}) == ["roll_rate", "pitch_rate", "yaw_rate"] and V.out_labels({"fn": "bodyrates"}) == ["p", "q", "r"]


def test_at_gimbal_lock_the_rates_are_missing_and_said():
    t = np.linspace(0, 1, 101)
    pitch = np.full(101, 90.0)
    rep = {}
    _, y = compute("vector", [(t, v) for v in (np.ones(101), np.ones(101), np.ones(101), np.zeros(101), pitch, np.zeros(101))],
                   {"fn": "eulerrates", "att": "euler", "axis": 2}, None, rep)
    assert np.isnan(y).all() and rep["attitude"]["gimbal"]


def test_the_body_rates_of_an_attitude_as_it_was_turned_through_the_wrap_and_a_sign_flip():
    t = np.r_[np.arange(0, 10, 0.01), np.arange(10, 20, 0.02)]
    w = np.vstack([30 * np.sin(t), 20 * np.cos(0.7 * t), 25 + 5 * np.sin(0.3 * t)])        # deg/s, body axes
    mid = np.vstack([30 * np.sin(t[:-1] + np.diff(t) / 2), 20 * np.cos(0.7 * (t[:-1] + np.diff(t) / 2)), 25 + 5 * np.sin(0.3 * (t[:-1] + np.diff(t) / 2))])
    r = [Rot.from_euler("ZYX", [170, 10, 5], degrees=True)]
    for k, h in enumerate(np.diff(t)):
        r.append(r[-1] * Rot.from_rotvec(np.radians(mid[:, k]) * h))
    q = np.vstack([x.as_quat()[[3, 0, 1, 2]] for x in r]).T
    q[:, 400:700] *= -1
    e = np.vstack([x.as_euler("ZYX", degrees=True)[::-1] for x in r]).T
    assert np.max(np.abs(np.diff(e[2]))) > 300                    # it does go through +-180
    for rows, att in ((q, "quat"), (e, "euler")):
        got = op(rows, t, fn="attrates", att=att)
        assert np.max(np.abs(got[:, 2:-2] - w[:, 2:-2])) < 0.02, att


def test_speed_course_and_flight_path():
    v = RNG.uniform(-40, 40, (3, N))
    s, c, g = op(v, fn="course", frame="ned")
    assert np.allclose(s, np.hypot(v[0], v[1])) and c.min() >= 0 and c.max() < 360
    assert np.allclose(np.cos(np.radians(c)) * s, v[0]) and np.allclose(np.sin(np.radians(c)) * s, v[1])
    assert np.allclose(np.tan(np.radians(g)), -v[2] / s)
    enu = op([v[1], v[0], -v[2]], fn="course", frame="enu")
    assert np.allclose(enu, [s, c, g])
    still = op([[0.0, 0], [0, 0], [0, -1]], np.array([0.0, 1]), fn="course", frame="ned")
    assert np.isnan(still[1]).all() and np.allclose(still[2, 1], 90)     # standing: no course; climbing straight up


def test_gravity_out_of_a_specific_force_in_each_frame():
    a = RNG.uniform(-20, 20, (3, N))                              # NED acceleration; an accelerometer measures a - g
    f = a - np.array([[0], [0], [9.80665]])
    assert np.allclose(op(f, fn="nogravity", frame="ned"), a)
    assert np.allclose(op([f[1], f[0], -f[2]], fn="nogravity", frame="enu"), [a[1], a[0], -a[2]])
    fb, ab = ROT.inv().apply(f.T).T, ROT.inv().apply(a.T).T
    assert np.allclose(op([*fb, *QWXYZ], fn="nogravity", frame="body", att="quat"), ab, atol=1e-9)
    assert np.allclose(op([*(fb / 9.80665), *RPY], fn="nogravity", frame="body", att="euler", g=1.0) * 9.80665, ab, atol=1e-9)


def test_units_follow():
    assert infer_unit("vector", {"fn": "eulerrates"}, ["rad/s"] * 3 + ["deg"] * 3) == "rad/s"
    assert infer_unit("vector", {"fn": "attrates"}, [None] * 4) == "deg/s" and infer_unit("vector", {"fn": "attrates", "unit": "rad"}, [None] * 4) == "rad/s"
    assert [infer_unit("vector", {"fn": "course", "axis": k}, ["m/s"] * 3) for k in range(3)] == ["m/s", "deg", "deg"]
    assert infer_unit("frame", {"qty": "position", "src": "ecef", "dst": "lla", "axis": 0}, ["m"] * 3) == "deg"
    assert infer_unit("frame", {"qty": "position", "src": "ecef", "dst": "lla", "axis": 2}, [None] * 3) == "m"
    assert infer_unit("frame", {"qty": "vector", "src": "ned", "dst": "body"}, ["m/s"] * 3 + ["deg"] * 3) == "m/s"
    assert infer_unit("frame", {"qty": "vector", "src": "ned", "dst": "body"}, [None] * 6) is None


def _csv(p, **cols):
    k = list(cols)
    p.write_text("t," + ",".join(k) + "\n" + "\n".join(",".join(f"{v:.9g}" for v in r) for r in zip(np.arange(len(cols[k[0]])) * 0.02, *cols.values())) + "\n")
    return str(p)


def test_a_derivative_of_a_heading_does_not_jump_where_it_wraps(tmp_path):
    turn = np.arange(3000) * 0.02 * 12                            # 12 deg/s, five times through north
    s = Store()
    rid = s.open_file(_csv(tmp_path / "h.csv", heading_deg=turn % 360, x=np.sin(turn / 50))).id
    d = s.add_derived("derivative", [f"{rid}/heading_deg"], {})
    y = s.signal(f"derived/{d.name}")[1]
    assert np.allclose(y, 12, atol=1e-3) and d.params["angle"] == [360.0] and d.report["angle"] == "unwrapped"
    low = s.add_derived("lowpass", [f"{rid}/heading_deg"], {"cutoff": 2.0})
    z = s.signal(f"derived/{low.name}")[1]
    mid = slice(200, -200)
    assert np.max(np.abs((z - turn + 180)[mid] % 360 - 180)) < 1 and np.nanmin(z) >= 0 and np.nanmax(z) <= 360       # filtered as an angle, in its own range
    f = s.add_derived("expr", [f"{rid}/heading_deg"], {"expr": "deriv(v0)", "text": "deriv({heading_deg})"})
    assert np.allclose(s.signal(f"derived/{f.name}")[1], 12, atol=1e-3)
    e = s.add_derived("sub", [f"{rid}/heading_deg"] * 2, {})
    assert e.params["wrap"] == 360
    m = s.add_derived("mean", [f"{rid}/heading_deg", f"{rid}/heading_deg"], {})
    assert m.report["angle"] == "wrapped"                                                 # not handled: said
    old = s.add_derived("derivative", [f"{rid}/heading_deg"], {}, None, True)              # a recipe of an old session: its numbers stay
    assert np.min(s.signal(f"derived/{old.name}")[1]) < -5000 and "angle" not in old.params
    assert "angle" not in s.add_derived("derivative", [f"{rid}/x"], {}).params
    listed = {x["name"]: x.get("unit") for x in s.list()[-1]["signals"]}
    assert listed[d.name] in ("deg/s", None) and "deg/s" in (listed[d.name] or d.name)


def _flight(n=3000, last=False, rev=False, flip=True, gyro=True, vel=True, wag=False):
    t = np.arange(n) * 0.02
    yaw, pitch, roll = 150 + 12 * t, 8 * np.sin(0.2 * t), 25 * np.sin(0.3 * t)
    r = Rot.from_euler("ZYX", np.vstack([yaw, pitch, roll]).T, degrees=True)
    q = (r.inv() if rev else r).as_quat().T                      # x, y, z, w
    if flip:
        q[:, 1000:1500] *= -1
    q = q if last else q[[3, 0, 1, 2]]
    cols = {f"att_q{k + 1}": q[k] for k in range(4)}
    if vel:
        v = r.apply(np.tile([38.0, 0, 0], (n, 1)) if not wag else np.column_stack([10 * np.sin(t), 12 * np.cos(1.3 * t), 8 * np.sin(2 * t)])).T
        cols |= dict(zip(("vel_n", "vel_e", "vel_d"), v))
    if gyro:
        w = (r[:-1].inv() * r[1:]).as_rotvec().T / 0.02
        cols |= {k: np.r_[v, v[-1]] for k, v in zip(("gyro_p_rad_s", "gyro_q_rad_s", "gyro_r_rad_s"), w)}
    return cols


@pytest.mark.parametrize("last", [False, True])
@pytest.mark.parametrize("rev", [False, True])
@pytest.mark.parametrize("by", ["gyro", "velocity"])
def test_four_signals_are_known_as_a_quaternion_with_the_scalar_and_the_sense_the_data_shows(tmp_path, last, rev, by):
    s = Store()
    rid = s.open_file(_csv(tmp_path / "s.csv", **_flight(last=last, rev=rev, gyro=by == "gyro", vel=by == "velocity"), other=np.sin(np.arange(3000) / 9))).id
    got = quats.of_run(s, rid)
    assert len(got) == 1
    q = got[0]
    assert q["names"] == [f"att_q{k}" for k in (1, 2, 3, 4)] and q["scalarBy"] == "data"
    assert (q["qlast"], q["rev"], q["by"]) == (last, rev, by), q
    assert q["flips"] == 2
    if by == "velocity":
        assert np.allclose(q["forward"], [38, 0, 0], atol=0.01) and abs(q["other"][0]) < 37


def test_what_the_data_cannot_say_is_not_said(tmp_path):
    s = Store()
    rid = s.open_file(_csv(tmp_path / "a.csv", **_flight(gyro=False, vel=False))).id
    q = quats.of_run(s, rid)[0]
    assert q["by"] is None and q["rev"] is None                    # the sense: asked with nothing to lean on
    side = s.open_file(_csv(tmp_path / "b.csv", **_flight(gyro=False, wag=True))).id
    assert quats.of_run(s, side)[0]["by"] is None                  # a multirotor flies any way it likes: velocity shows nothing
    c = _flight()
    c["att_q2"] = c["att_q2"] * 3
    none = s.open_file(_csv(tmp_path / "c.csv", **c)).id
    assert quats.of_run(s, none) == []                             # not of unit length: no quaternion
    noise = {f"m_q{k}": RNG.normal(size=3000) for k in range(4)}
    assert quats.of_run(s, s.open_file(_csv(tmp_path / "d.csv", **noise)).id) == []


def test_names_that_say_the_scalar_are_believed(tmp_path):
    s = Store()
    c = _flight(last=False)
    named = {f"nav.q{a}": c[f"att_q{k + 1}"] for k, a in enumerate("wxyz")}
    q = quats.of_run(s, s.open_file(_csv(tmp_path / "w.csv", **named)).id)[0]
    assert q["scalarBy"] == "names" and q["qlast"] is False and q["names"] == ["nav.qw", "nav.qx", "nav.qy", "nav.qz"]


def test_the_cursor_goes_the_short_way_over_a_wrap_and_only_of_an_angle_that_wraps(tmp_path):
    """179 -> -179 was read as 0 halfway; a servo that jumps 200 degrees is still read straight. at() of the report as the cursor."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store
    from app.reportdoc import field_context
    from svcore.docfields import evaluate_fields
    t = np.arange(0, 40, 1.0)
    p = tmp_path / "w.csv"
    h = (175 + 4 * t + 180) % 360 - 180
    cols = {"heading_deg": h, "course_deg": h % 360, "yaw_rad": np.radians(h), "servo_deg": np.where(t % 2, 100.0, -100.0) + 0.5 * t, "x_m": h}
    np.savetxt(p, np.c_[t, np.vstack(list(cols.values())).T], delimiter=",", header="time," + ",".join(cols), comments="")
    c = TestClient(app)
    rid = store.open_file(str(p)).id
    try:
        got = c.post("/api/cursor", json={"signals": [f"{rid}/{n}" for n in cols], "t": 1.5}).json()["values"]
        v = [got[f"{rid}/{n}"] for n in cols]
        assert v[0] == pytest.approx(-179) and v[1] == pytest.approx(181) and v[2] == pytest.approx(np.radians(-179)) and v[3] == pytest.approx(0.75) and v[4] == pytest.approx(1.0)
        d = store.add_derived("affine", [f"{rid}/heading_deg"], {"gain": 1, "bias": 0}, "copy [deg]")
        assert c.post("/api/cursor", json={"signals": [f"derived/{d.name}"], "t": 1.5}).json()["values"][f"derived/{d.name}"] == pytest.approx(-179)
        assert store.turn_of(f"{rid}/heading_deg") == 360.0 and store.turn_of(f"{rid}/servo_deg") is None
        said = evaluate_fields([{"expr": "at(v0, 1.5)", "sources": [f"{rid}/heading_deg"]}], field_context(store))
        assert said[0]["value"] == pytest.approx(-179)
    finally:
        store.remove(rid)
