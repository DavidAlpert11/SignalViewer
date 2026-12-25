"""N7: the navigation's consistency checks - a consistent flight passes all three, a broken one fails where it breaks."""
import numpy as np

from svcore import navcheck as nc

G = nc.G


def _flight(n=6000, dt=0.02, bad_vel=False, bad_gyro=False):
    t = np.arange(n) * dt
    yaw = np.radians(20 * np.sin(t / 15))             # a gentle weave, level, 20 m/s
    roll = np.radians(10 * np.sin(t / 7))
    pitch = np.zeros(n)
    v = 20.0
    vn, ve, vd = v * np.cos(yaw), v * np.sin(yaw), np.zeros(n)
    north, east = np.cumsum(vn) * dt, np.cumsum(ve) * dt
    lat = 32 + np.degrees(north / nc.R_EARTH)
    lon = 35 + np.degrees(east / (nc.R_EARTH * np.cos(np.radians(32))))
    alt = np.full(n, 100.0)
    an, ae, ad = np.gradient(vn, t), np.gradient(ve, t), np.gradient(vd, t)
    R = nc._rot(roll, pitch, yaw)
    # the specific force in the body: R^T (a - g)
    fn, fe, fd = an, ae, ad - G
    f = [R[0][i] * fn + R[1][i] * fe + R[2][i] * fd for i in range(3)]
    dr, dy = np.gradient(roll, t), np.gradient(yaw, t)
    gx = dr - dy * np.sin(pitch)
    gy = dy * np.cos(pitch) * np.sin(roll)
    gz = dy * np.cos(pitch) * np.cos(roll)
    if bad_vel:
        vn = vn.copy(); vn[(t > 60) & (t < 70)] += 8.0          # the solution's velocity jumps for 10 s
    if bad_gyro:
        gz = gz.copy(); gz[(t > 30) & (t < 40)] += np.radians(30)
    s = lambda y: (t, y)                                       # noqa: E731
    return {"pos": [s(lat), s(lon), s(alt)], "vel": [s(vn), s(ve), s(vd)], "att": [s(np.degrees(roll)), s(np.degrees(pitch)), s(np.degrees(yaw))],
            "acc": [s(x) for x in f], "gyro": [s(gx), s(gy), s(gz)]}


def test_a_consistent_flight_passes():
    f = _flight()
    assert nc.check("posvel", f["pos"] + f["vel"])["spans"] == []
    assert nc.check("velimu", f["vel"] + f["att"] + f["acc"])["spans"] == []
    r = nc.check("gyroatt", f["att"] + f["gyro"], {"gyroUnit": "rad"})
    assert r["spans"] == [] and r["rms"] < 1.0


def test_a_velocity_jump_and_a_gyro_fault_are_found_where_they_are():
    f = _flight(bad_vel=True, bad_gyro=True)
    pv = nc.check("posvel", f["pos"] + f["vel"])["spans"]
    assert len(pv) == 1 and 59 < pv[0]["t0"] < 61 and 69 < pv[0]["t1"] < 71
    vi = nc.check("velimu", f["vel"] + f["att"] + f["acc"])["spans"]
    assert vi and all(55 < s["t0"] < 75 for s in vi)              # the jump's two edges: what the IMU never felt
    ga = nc.check("gyroatt", f["att"] + f["gyro"], {"gyroUnit": "rad"})["spans"]
    assert len(ga) == 1 and 29 < ga[0]["t0"] < 31


def test_units_and_errors():
    f = _flight()
    acc_g = [(t, y / G) for t, y in f["acc"]]
    assert nc.check("velimu", f["vel"] + f["att"] + acc_g, {"accUnit": "g"})["spans"] == []
    import pytest
    with pytest.raises(nc.NavCheckError):
        nc.check("posvel", f["pos"])


def test_auto_events_collect():
    """N8: states, command steps, a navigation error, the IMU check - from one request"""
    from svcore.autoevents import collect, command_steps, state_changes
    t = np.arange(0, 100, 0.1)
    data = {
        "r/mode": (t, np.where(t < 30, 0.0, np.where(t < 60, 1.0, 2.0))),
        "r/alt_cmd": (t, np.where(t < 40, 50.0, 120.0)),
        "r/alt": (t, np.where(t < 41, 50.0, 120.0)),
        "r/truth.lat": (t, 32 + t * 1e-5), "r/truth.lon": (t, 35 + t * 0), "r/truth.alt": (t, t * 0 + 100),
        "r/nav.lat": (t, 32 + t * 1e-5 + np.where((t > 70) & (t < 75), 3e-4, 0)), "r/nav.lon": (t, 35 + t * 0), "r/nav.alt": (t, t * 0 + 100),
    }
    assert [c["to"] for c in state_changes(*data["r/mode"])[0]] == [1.0, 2.0]
    assert [round(s["t"]) for s in command_steps(*data["r/alt_cmd"])[0]] == [40]
    r = collect(lambda s: data[s], {"states": ["r/mode"], "commands": ["r/alt_cmd"], "pairs": [["r/alt_cmd", "r/alt"]],
                                    "truthnav": [{"name": "nav", "truth": ["r/truth.lat", "r/truth.lon", "r/truth.alt"],
                                                  "nav": ["r/nav.lat", "r/nav.lon", "r/nav.alt"]}], "opts": {"navErr": 10}})
    assert len(r["states"][0]["changes"]) == 2 and len(r["commands"][0]["steps"]) == 1
    ne = r["naverr"][0]["spans"]
    assert len(ne) == 1 and 69.5 < ne[0]["t0"] < 70.5 and ne[0]["peak"] > 30


def test_a_check_is_judged_by_what_is_usual_in_the_recording():
    """No number from outside: a disagreement far under the 2 m/s of before is found where the two sides usually agree;
    two sides that never agree (swapped axes) are found though nothing is unusual; a limit of one's own decides alone."""
    t = np.arange(0, 100, 0.05)
    r = np.random.default_rng(2)
    n, e = 10 * np.sin(t / 9) * 9, 10 * -np.cos(t / 9) * 9
    lla = [(t, 32 + np.degrees(n / nc.R_EARTH)), (t, 35 + np.degrees(e / nc.R_EARTH / np.cos(np.radians(32)))), (t, 0 * t + 50.0)]
    vn, ve, vd = 10 * np.cos(t / 9) + r.normal(0, 0.05, len(t)), 10 * np.sin(t / 9) + r.normal(0, 0.05, len(t)), r.normal(0, 0.05, len(t))
    vel = lambda a, b: [(t, a), (t, b), (t, vd)]                                                     # noqa: E731
    assert nc.check("posvel", lla + vel(vn, ve))["spans"] == []
    off = vn + 0.8 * ((t > 40) & (t < 50))
    got = nc.check("posvel", lla + vel(off, ve))
    assert len(got["spans"]) == 1 and abs(got["spans"][0]["t0"] - 40) < 1 and not got["contradicts"] and not got["own"]
    assert nc.check("posvel", lla + vel(ve, vn))["contradicts"]
    mine = nc.check("posvel", lla + vel(off, ve), thr=1.5)
    assert mine["own"] and mine["spans"] == []
