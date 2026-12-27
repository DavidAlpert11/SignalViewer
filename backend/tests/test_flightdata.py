"""FD-1: what is worked out from a track and its attitude, against a flight whose every value is known - and no number where it is noise."""
import numpy as np
import pytest

from svcore import flightdata as fd

R = 6371008.8


def flight(alpha=6.0, beta=2.0, bank=40.0, V=60.0, climb=5.0, dt=0.05, T=60.0, noise=0.0, wind=(0.0, 0.0)):
    """a climbing turn at a constant airspeed: the bank turns the lift (across the airflow), the body stands alpha / beta off the air"""
    t = np.arange(0, T, dt)
    g = fd.G0
    gam = np.radians(climb)
    phi = np.radians(bank)
    L = g * np.cos(gam) / np.cos(phi)                                       # holds the climb angle
    w = L * np.sin(phi) / (V * np.cos(gam))                                 # course rate
    chi = w * t
    air = V * np.stack([np.cos(gam) * np.cos(chi), np.cos(gam) * np.sin(chi), np.full(len(t), -np.sin(gam))], axis=1)
    v = air + np.array([*wind, 0.0])
    p = np.cumsum(np.r_[np.zeros((1, 3)), 0.5 * (v[1:] + v[:-1]) * dt], axis=0)
    # wind axes: forward along the air, down against the lift
    x = air / V
    e_r = np.stack([-np.sin(chi), np.cos(chi), 0 * chi], axis=1)            # level, to the right of the path
    up = np.cross(e_r, x)
    lift = np.cos(phi) * -up + np.sin(phi) * e_r if np.mean(np.cross(e_r, x)[:, 2]) > 0 else np.cos(phi) * up + np.sin(phi) * e_r
    z = -lift
    y = np.cross(z, x)
    a, b = np.radians(alpha), np.radians(beta)
    # the air in body axes is V (cos a cos b, sin b, sin a cos b): the body's axes from the wind's
    W = np.stack([x, y, z], axis=1)                                         # rows: the wind axes in NED
    M = np.array([[np.cos(a) * np.cos(b), -np.cos(a) * np.sin(b), -np.sin(a)], [np.sin(b), np.cos(b), 0], [np.sin(a) * np.cos(b), -np.sin(a) * np.sin(b), np.cos(a)]])
    B = np.einsum("ij,njk->nik", M, W)                                      # rows: the body's axes in NED
    roll, pitch, yaw = np.arctan2(B[:, 1, 2], B[:, 2, 2]), -np.arcsin(B[:, 0, 2]), np.arctan2(B[:, 0, 1], B[:, 0, 0])
    rng = np.random.default_rng(1)
    p = p + rng.normal(0, noise, p.shape) if noise else p
    lat = 32 + np.degrees(p[:, 0] / R)
    lon = 35 + np.degrees(p[:, 1] / (R * np.cos(np.radians(float(np.median(lat))))))
    return dict(t=t, lat=lat, lon=lon, alt=1000 - p[:, 2], attitude=(roll, pitch, yaw)), dict(nz=L / g * np.cos(a), turn=np.degrees(w), V=V)


def near(y, want, tol):
    y = y[np.isfinite(y)]
    assert len(y) > 100 and np.percentile(np.abs(y - want), 99) < tol, (np.median(y), want)


@pytest.mark.parametrize("alpha, beta, bank", [(6.0, 2.0, 40.0), (-3.0, 0.0, 0.0), (12.0, -5.0, -60.0)])
def test_every_value_of_a_known_flight(alpha, beta, bank):
    f, true = flight(alpha, beta, bank)
    r = fd.work_out(**f)
    v = r["values"]
    assert r["why"] == {} or set(r["why"]) == {"radius"}                     # (straight on: no radius)
    near(v["alpha"], alpha, 0.1); near(v["beta"], beta, 0.1); near(v["fpa"], 5.0, 0.1)
    near(v["nz"], true["nz"], 0.015 * true["nz"] + 0.005); near(v["turn"], true["turn"], 0.1)
    sound, rho = fd.atmosphere(f["alt"])
    near(v["mach"] * sound, 60.0, 0.2); near(np.sqrt(2 * v["qbar"] / rho), 60.0, 0.2)
    if bank:
        near(v["radius"], 60.0 * np.cos(np.radians(5)) / abs(np.radians(true["turn"])), 3.0)


def test_the_wind_is_in_the_angles_unless_it_is_given():
    f, _ = flight(4.0, 0.0, 0.0, wind=(0.0, 10.0))
    assert abs(np.nanmedian(fd.work_out(**f)["values"]["beta"])) > 5         # over the ground, as it says
    near(fd.work_out(**f, wind=(0.0, 10.0))["values"]["beta"], 0.0, 0.1)


def test_noise_gives_no_number():
    f, true = flight(noise=0.02, dt=0.1)
    near(fd.work_out(**f)["values"]["alpha"], 6.0, 1.5)
    f, _ = flight(noise=3.0, dt=0.2)                                         # a receiver alone
    r = fd.work_out(**f)
    assert {"nz", "turn", "radius"} <= set(r["why"]) and r["why"]["nz"] == "noise"


def test_what_is_missing_is_said():
    f, _ = flight()
    r = fd.work_out(f["t"], f["lat"], f["lon"], f["alt"])
    assert r["why"] == {"alpha": "attitude", "beta": "attitude"} and "nz" in r["values"]
    r = fd.work_out(f["t"], f["lat"], f["lon"])
    assert set(r["values"]) == {"turn", "radius"}
    assert {"alpha", "beta", "mach", "qbar"} <= set(fd.work_out(**f, kind="drone")["why"])
    assert fd.work_out(f["t"][:4], f["lat"][:4], f["lon"][:4])["values"] == {}


def test_a_fix_held_between_samples_is_one_fix():
    """a receiver at 5 Hz in a table at 100 Hz: steps are not speed"""
    f, true = flight(dt=0.01)
    k = np.arange(len(f["t"])) // 20 * 20
    r = fd.work_out(f["t"], f["lat"][k], f["lon"][k], f["alt"][k])
    near(r["values"]["turn"], true["turn"], 0.3)


def test_the_recordings_own_is_found():
    names = ["6dof.lat", "6dof.alpha", "6dof.nz", "ins.lat", "ins.beta [deg]", "alpha"]
    assert fd.recorded(names, "6dof.lat") == {"alpha": "6dof.alpha", "nz": "6dof.nz"}
    assert fd.recorded(names, "ins.lat") == {"beta": "ins.beta [deg]"}
    assert fd.recorded(["Lat", "Mach"], "Lat") == {"mach": "Mach"}


def test_the_standard_atmosphere():
    sound, rho = fd.atmosphere(np.array([0.0, 11000.0, 20000.0, 30000.0]))
    assert np.allclose(sound, [340.29, 295.07, 295.07, 301.71], atol=0.2) and np.allclose(rho, [1.225, 0.3639, 0.0880, 0.0184], atol=5e-4)


def test_a_recorded_one_is_shown_before_a_worked_out_one(tmp_path):
    from fastapi.testclient import TestClient

    from app.main import app
    f, _ = flight()
    roll, pitch, yaw = (np.degrees(a) for a in f["attitude"])
    p = tmp_path / "x.csv"
    np.savetxt(p, np.c_[f["t"], f["lat"], f["lon"], f["alt"], roll, pitch, yaw, np.full(len(roll), 7.5)], delimiter=",", fmt="%.9f", comments="",
               header="time,a.lat,a.lon,a.alt,a.roll [deg],a.pitch [deg],a.yaw [deg],a.alpha [deg]")
    c = TestClient(app)
    run = c.post("/api/files/open", json={"paths": [str(p)]}).json()["opened"][0]["id"]
    s = lambda n: f"{run}/a.{n}"                                            # noqa: E731
    r = c.post("/api/flightdata", json={"lat": s("lat"), "lon": s("lon"), "alt": s("alt"), "roll": s("roll [deg]"), "pitch": s("pitch [deg]"), "yaw": s("yaw [deg]")}).json()
    import base64
    by = {x["key"]: (x["from"], float(np.nanmedian(np.frombuffer(base64.b64decode(x["v"]), np.float32)))) for x in r["rows"]}
    assert by["alpha"] == ("a.alpha [deg]", 7.5) and by["beta"][0] is None and by["beta"][1] == pytest.approx(2.0, abs=0.1)
    c.delete(f"/api/runs/{run}")


def test_one_of_them_as_a_signal():
    from svcore.analysis import OpError, compute
    f, true = flight()
    t = f["t"]
    src = [(t, f["lat"]), (t, f["lon"]), (t, f["alt"]), *((t, np.degrees(a)) for a in f["attitude"])]
    tt, y = compute("flightdata", src, {"out": "alpha"})
    assert len(tt) == len(t)
    near(y, 6.0, 0.1)
    near(compute("flightdata", [*src[:3], *((t, a) for a in f["attitude"])], {"out": "beta", "rad": True})[1], 2.0, 0.1)
    for s, p, says in ((src[:3], {"out": "alpha"}, "roll, pitch and yaw"), (src, {"out": "x"}, "Choose"), (src[:2], {"out": "nz"}, "take latitude"), (src, {"out": "mach", "kind": "ship"}, "wing")):
        with pytest.raises(OpError, match=says):
            compute("flightdata", s, p)


@pytest.mark.parametrize("leaf, name, unit", [("AoA", "aoa", ""), ("ALPHA_deg", "alpha", "deg"), ("Angle of Attack [rad]", "angleofattack", "rad"), ("angleOfAttack", "angleofattack", ""),
                                              ("alfa.rad", "alfa", "rad"), ("Mach_No", "machno", ""), ("n_z (m/s2)", "nz", "m/s2"), ("radar", "radar", ""), ("grad", "grad", "")])
def test_a_name_and_its_unit(leaf, name, unit):
    assert fd.name_and_unit(leaf) == (name, unit)


def test_the_recorded_ones_under_other_names():
    assert fd.recorded(["x.lat", "x.ALPHA_deg", "x.Mach_no"], "x.lat") == {"alpha": "x.ALPHA_deg", "mach": "x.Mach_no"}
    assert fd.recorded(["GPS.Lat", "AOA.AOA", "AOA.SSA"], "GPS.Lat") == {"alpha": "AOA.AOA", "beta": "AOA.SSA"}
    assert fd.recorded(["a.lat", "b.lat", "b.alpha"], "a.lat") == {}         # another vehicle's
    assert fd.recorded(["a.lat", "m1.alpha", "m2.alpha"], "a.lat") == {}     # two, and neither says it is this one's


def test_the_unit_of_a_recorded_one():
    q = {x.key: x for x in fd.QUANTITIES}
    y, w = np.linspace(2, 9, 50), np.linspace(2.2, 9.1, 50)
    same = lambda r, want, by: r[1] == by and np.allclose(r[0], want)        # noqa: E731
    assert same(fd.in_unit(q["alpha"], "radar.alpha [deg]", y, w), y, "written")      # "radar" is not radians (2026-12-27)
    assert same(fd.in_unit(q["alpha"], "x.alpha_rad", np.radians(y), None), y, "written")
    assert same(fd.in_unit(q["alpha"], "x.alpha", np.radians(y), w), y, "compared")
    assert same(fd.in_unit(q["alpha"], "x.alpha", y, w), y, "compared")
    assert same(fd.in_unit(q["alpha"], "x.alpha", y, None), y, "size")
    assert same(fd.in_unit(q["alpha"], "x.alpha", np.radians(y), None, True), y, "guess") and fd.in_unit(q["alpha"], "x.alpha", np.radians(y), None)[1] == "guess"
    assert same(fd.in_unit(q["nz"], "x.nz", 9.81 * np.ones(30), None), 9.81 / fd.G0 * np.ones(30), "size")
    assert same(fd.in_unit(q["qbar"], "x.qbar [kPa]", y, None), 1000 * y, "written") and same(fd.in_unit(q["mach"], "x.mach", y, None), y, "written")
