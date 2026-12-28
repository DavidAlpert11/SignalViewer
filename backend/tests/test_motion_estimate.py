"""IMP-2: where it would come down, from its motion so far - tried on flights whose end is known (motion_sims.py), then on the examples.

Median of 20 noises: the error of the point (m) before the landing, and the share of moments the landing was inside the band / the area:
                                 60 s    30 s    10 s    band: all, coming down, last minute    area
  glides, motor stopped            21      13       7          0.83   0.78   1.00               1.00
  approach with its motor          27      16       9          0.73   0.54   1.00               1.00
  missile (motor on at 60 s)     1447       6       4          0.94    -     1.00                 -
  flies fast, never stands       1063     232      24          0.29   0.99   0.66               1.00
  hovers                         only the cross: no point is given
What the band does not hold is a turn or a descent still to come: nobody can read that from the track."""
import math
import os

import numpy as np
import pytest

import motion_sims as ms
from svcore import ballistic as bl
from svcore import motion_estimate as me

FLAT = bl.Floor(0, 0, 0.0, 0.0)
EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples")
PATHS = {}


def path(name):
    if name not in PATHS:
        PATHS[name] = getattr(ms, name)()
    return PATHS[name]


def run(name, seed=0, points=600, **noise):
    P = path(name)
    sig, yaw = ms.recorded(P, seed, **noise)
    la, lo = ms.place(P[-1, 1], P[-1, 2])
    return me.estimate(sig, yaw, FLAT, points, (float(P[-1, 0]), float(la), float(lo)))


def score(name, seeds=6, **noise):
    """the median error at 60, 30 and 10 s before the landing; the share in the band: all, coming down, the last minute; in the area"""
    err, held = [], []
    for s in range(seeds):
        r = run(name, s, **noise)
        left = path(name)[-1, 0] - r["t"]
        err.append([r["off"][np.argmin(np.abs(left - q))] for q in (60, 30, 10)])
        ok = np.isfinite(r["off"]) & (left > 1)
        mean = lambda a: float(np.nanmean(a)) if np.isfinite(a).any() else np.nan        # noqa: E731
        held.append([mean(r["inBand"][ok]), mean(r["inBand"][ok & (r["state"] == 2)]), mean(r["inBand"][ok & (left < 60)]), mean(r["inReach"][ok])])
    return np.median(err, axis=0), np.mean(held, axis=0)


# at most this far off (m) at 60 / 30 / 10 s; at least this share in the band (all, coming down, last minute) and in the area
TABLE = [
    ("glider", {}, (60, 40, 25), (0.70, 0.65, 0.98), 1.0),
    ("motor_on", {}, (70, 45, 30), (0.55, 0.30, 0.98), 1.0),
    ("missile", {}, (2000, 40, 20), (0.85, 0, 0.98), 0),
    ("fast", {}, (1300, 330, 50), (0.20, 0.90, 0.45), 1.0),
    ("glider", {"slow": 2, "yaw_deg": 3}, (250, 150, 90), (0.65, 0.60, 0.85), 1.0),       # a poor receiver and a poor compass
    ("motor_on", {"slow": 2, "yaw_deg": 3}, (300, 180, 90), (0.50, 0.30, 0.85), 1.0),
    ("glider", {"rate": 1}, (80, 40, 30), (0.65, 0.60, 0.98), 1.0),                       # a fix a second
    ("missile", {"rate": 1}, (2000, 40, 20), (0.85, 0, 0.98), 0),
]


@pytest.mark.parametrize("name, noise, off, band, area", TABLE, ids=[n + ("" if not k else " " + "".join(k)) for n, k, *_ in TABLE])
def test_against_the_real_landing(name, noise, off, band, area):
    err, held = score(name, **noise)
    assert (err <= off).all(), err
    assert (np.nan_to_num(held[:3], nan=1) >= band).all(), held
    assert np.nan_to_num(held[3], nan=1) >= area


def test_one_that_hovered_gets_only_the_cross():
    r = run("hovers")
    air = r["agl"] > 5
    k = np.flatnonzero(r["state"] == me.STATES.index("hovered"))[0]
    assert np.isnan(r["point"][k:]).all() and np.isnan(r["reach"][k:]).all() and np.isnan(r["windSd"][k:]).all()
    assert np.isfinite(r["cross"][k:][air[k:]]).all()
    assert not np.isfinite(r["point"][:k]).any()                                 # nor before: it rose straight up
    # one known to be a drone is never given a glide, even when it never stands
    P = path("fast")
    sig, yaw = ms.recorded(P)
    assert not np.isfinite(me.estimate(sig, yaw, FLAT, wingless=True)["point"][:, 0]).any()


@pytest.mark.parametrize("name", ["glider", "missile", "fast", "hovers"])
def test_no_look_ahead(name):
    """cut at any moment, every answer up to it is the same - with the terrain and the recorded velocity too"""
    P = path(name)
    sig, yaw = ms.recorded(P, 3, rate=7.0)
    v = np.gradient(P[:, 1:4], P[:, 0], axis=0)[:: round(1 / 7 / ms.DT)]
    sig = sig + [(sig[0][0], v[:, 0]), (sig[0][0], v[:, 1]), (sig[0][0], -v[:, 2])]
    whole = me.estimate(sig, yaw, bl.floor_of(sig), 20000)
    for part in (0.3, 0.55, 0.9):
        n = int(len(sig[0][0]) * part)
        cut = [(t[:n], y[:n]) for t, y in sig]
        r = me.estimate(cut, (yaw[0][:n], yaw[1][:n]), bl.floor_of(cut), 20000)
        assert len(r["t"]) > 20
        k = np.searchsorted(whole["t"], r["t"])
        for key in r:
            np.testing.assert_allclose(r[key], whole[key][k], rtol=1e-6, atol=1e-6, err_msg=key)


def test_the_wind_is_known_only_after_a_turn_and_then_right():
    for seed in range(5):
        r = run("glider", seed)
        k = np.isfinite(r["windSd"])
        assert not k[r["t"] < 40].any() and k[r["t"] > 90].all()                 # (straight on for 40 s, then the first turn)
        off = np.hypot(r["wind"][k, 0] - ms.WIND[0], r["wind"][k, 1] - ms.WIND[1])
        assert (off < 2 * r["windSd"][k]).mean() > 0.95 and off[-1] < 0.3
    sig, _ = ms.recorded(path("glider"))
    assert np.isnan(me.estimate(sig, None, FLAT)["windSd"]).all()                # no heading, no wind


def test_the_glide_ratio_and_no_jump_as_the_motor_stops():
    r = run("glider", points=2000)
    t, mid = r["t"], r["ratio"][:, 1]
    early = mid[(t < 240) & np.isfinite(mid)]
    assert early == pytest.approx(10, abs=2.5)                            # typical: level flight cannot show it
    assert np.median(mid[(t > 300) & (t < 480)]) == pytest.approx(12.5, abs=1.2)
    near = (t > 243) & (t < 290)
    assert mid[near].max() < 15.5 and np.abs(np.diff(np.log(mid[near]))).max() < 0.2
    assert set(r["how"][t < 240]) <= {0, 3} and set(r["how"][(t > 300) & (t < 480)]) == {1}


def test_the_point_is_on_the_ground_that_falls_away_and_the_area_stops_at_a_mountain(monkeypatch):
    lon_of = lambda e: ms.LON + math.degrees(e / (ms.R * math.cos(math.radians(ms.LAT))))      # noqa: E731

    def ground(lat, lon):
        north = np.radians(np.asarray(lat) - ms.LAT) * ms.R
        g = np.where(north > 6000, 0.0, 300.0)                                    # a plateau, then low land to the north
        return np.where(np.asarray(lon) > lon_of(3000), 2000.0, g), np.full(len(north), 139.0)     # a mountain to the east
    monkeypatch.setattr(bl, "GROUND", ground)
    P = ms.winged([(230, "level", 0), (60, 3.0, 0)], wind=(0.0, 0.0), h0=700.0)          # north at 25 m/s, 700 m, then down at 3 degrees
    sig, yaw = ms.recorded(P, slow=0, jitter=0)
    r = me.estimate(sig, yaw, bl.floor_of(sig))
    k = len(r["t"]) - 1
    assert r["state"][k] == 2
    ahead = math.radians(r["point"][k, 0] - ms.LAT) * ms.R - P[-1, 1]
    assert r["point"][k, 2] == pytest.approx(0, abs=0.1) and ahead == pytest.approx(P[-1, 3] / math.tan(math.radians(3)), rel=0.06)
    assert np.nanmax(r["reach"][k][6]) < 3100                                     # to the east: the mountain
    assert r["reach"][k][18] > 5000                                               # to the west: nothing in the way


def test_too_short_noisy_or_broken_tracks_say_nothing():
    sig, yaw = ms.recorded(path("glider"))
    assert len(me.estimate([(t[:3], y[:3]) for t, y in sig], None, FLAT)["t"]) == 0
    wild = me.estimate(ms.recorded(path("glider"), jitter=60.0)[0], None, FLAT)
    assert not np.isfinite(wild["point"][:, 0]).any()
    t = sig[0][0]
    keep = (t < 100) | (t > 160)                                                 # a minute not recorded
    r = me.estimate([(a[keep], y[keep]) for a, y in sig], None, FLAT, 5000)
    assert not np.isfinite(r["point"][(r["t"] > 160) & (r["t"] < 161), 0]).any() and np.isfinite(r["point"][r["t"] > 180, 0]).all()


def ask(client, rid, names, **more):
    keys = ("lat", "lon", "alt", "yaw")
    r = client.post("/api/objects/estimate", json={**{k: f"{rid}/{n}" for k, n in zip(keys, names)}, **more})
    assert r.status_code == 200, r.text
    return r.json()


def test_the_answer_on_the_examples():
    """the repository's own recordings that come to the ground"""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store
    c = TestClient(app)
    rid = store.open_file(os.path.join(EX, "report_demo", "mission_ref.csv")).id
    j = ask(c, rid, ("sim.lat [deg]", "sim.lon [deg]", "sim.alt [m]"))
    n = len(j["t"])
    for k in ("state", "how", "agl", "load", "area"):
        assert len(j[k]) == n
    assert j["ground"] == {"by": "terrain", "step": 139.0, "coarse": False} and j["landing"]["kind"] == "landed"
    left = j["landing"]["t"] - np.array(j["t"])
    off = np.array([np.nan if v is None else v for v in j["landing"]["off"]], dtype=float)
    assert np.nanmax(off[(left > 5) & (left < 30)]) < 110                          # (its ground is flat, the terrain there 12 m lower)
    assert j["landing"]["inArea"] < 0.7                                            # with its motor it went on further than any glide: said
    # a shell: it falls, and where it falls is known early
    rid = store.open_file(os.path.join(EX, "ballistics", "radar_track.csv")).id
    j = ask(c, rid, ("radar.lat", "radar.lon", "radar.alt [m]"))
    left = j["landing"]["t"] - np.array(j["t"])
    assert set(j["state"]) <= {"falls", "unknown", "ground"} and j["landing"]["inBand"] > 0.85
    off = np.array([np.nan if v is None else v for v in j["landing"]["off"]], dtype=float)
    assert np.nanmax(off[left < 30]) < 400 and np.nanmax(off[(left > 2) & (left < 10)]) < 120
    # a drone: only the cross; a car: nothing
    rid = store.open_file(os.path.join(EX, "copter_flight.bin")).id
    names = ("GPS[0].Lat [deg]", "GPS[0].Lng [deg]", "GPS[0].Alt [m]", "ATT.Yaw [deg]")
    j = ask(c, rid, names)
    assert "hovered" in j["state"] and not any(v is not None for v in j["point"]["lat"]) and any(v is not None for v in j["cross"]["lat"])
    assert ask(c, rid, names, kind="vehicle")["t"] == []
    rid = store.open_file(os.path.join(EX, "gps_nmea", "city_drive.nmea")).id
    assert set(ask(c, rid, ("GGA.lat [deg]", "GGA.lon [deg]", "GGA.alt [m]"))["state"]) <= {"ground", "unknown"}
    assert c.post("/api/objects/estimate", json={"lat": "x/a", "lon": "x/b", "alt": "x/c"}).status_code == 404
    assert c.post("/api/objects/estimate", json={"lat": f"{rid}/GGA.lat [deg]", "lon": f"{rid}/GGA.lon [deg]", "alt": f"{rid}/GGA.alt [m]",
                                                 "velocity": [f"{rid}/GGA.alt [m]"]}).status_code == 400


@pytest.mark.parametrize("bc", (50, 100, 200))
def test_a_body_near_its_terminal_speed_still_falls(bc):
    """It gathers no speed any more, and was taken for a glider: a ring and an area up to 12 km off, seconds before it hit."""
    from svcore.ballistic import density
    v, p, t, rows, r = np.array([40.0, 30.0, 0.0]), np.array([0.0, 0.0, 1500.0]), 0.0, [], np.random.default_rng(bc)
    while p[2] > 0:
        v = v + (np.array([0, 0, -9.80665]) - float(density(p[2])) * np.linalg.norm(v) * v / (2 * bc)) * .02
        p, t = p + v * .02, t + .02
        rows.append((t, *p))
    a = np.array(rows)[::10]
    a = np.r_[np.c_[np.arange(-15, 0, .2), np.outer(np.arange(-15, 0, .2), (40, 30, 0)) + (0, 0, 1500)], a]      # (flown level, then let go)
    a[:, 1:] += .3 * r.normal(size=(len(a), 3))
    lat, lon = 32 + np.degrees(a[:, 1] / 6378137), 34 + np.degrees(a[:, 2] / 6378137 / np.cos(np.radians(32)))
    got = me.estimate([(a[:, 0], lat), (a[:, 0], lon), (a[:, 0], a[:, 3])], None, bl.Floor(32.0, 34.0, 0.0))
    last = (got["t"] > a[-1, 0] - 20) & (got["t"] < a[-1, 0] - 2)
    assert last.any() and (got["state"][last] == me.STATES.index("falls")).all(), got["state"][last]
