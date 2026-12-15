"""GN1: the flown path against the waypoints that exist (svcore/chain_path.py, chain.path_check) - signals whose
answer is known, a needle, and a path with nothing to find."""
import math

import numpy as np
import pytest

from svcore import chain as ch
from svcore import chain_path as cp

R = 6378137.0
LAT0, LON0 = 32.0, 35.0


def ll(n, e):
    """local metres to latitude / longitude around LAT0, LON0"""
    return LAT0 + np.degrees(np.asarray(n) / R), LON0 + np.degrees(np.asarray(e) / (R * math.cos(math.radians(LAT0))))


def track_through(points, v=20.0, dt=0.1, alt=None):
    """a track flown straight from point to point at v m/s: t, lat, lon, alt"""
    ns, es = [], []
    for (n0, e0), (n1, e1) in zip(points[:-1], points[1:]):
        L = math.hypot(n1 - n0, e1 - e0)
        k = max(int(L / (v * dt)), 1)
        f = np.arange(k) / k
        ns.append(n0 + f * (n1 - n0))
        es.append(e0 + f * (e1 - e0))
    n, e = np.concatenate(ns + [[points[-1][0]]]), np.concatenate(es + [[points[-1][1]]])
    t = np.arange(len(n)) * dt
    la, lo = ll(n, e)
    return t, la, lo, (np.full(len(t), 100.0) if alt is None else alt(t))


def burst(values, t0):
    return np.full(len(values), float(t0)) + np.arange(len(values)) * 0.01, np.asarray(values, dtype=float)


def test_a_mission_list_is_told_from_a_held_waypoint():
    t = np.arange(0, 300, 0.1)
    assert cp.is_list(np.r_[0.0, 0.01, 0.02, 150.0, 150.01], (0, 300))          # two bursts
    assert not cp.is_list(t, (0, 300))                                           # recorded all along: held


def test_the_items_in_order_reached_skipped_and_the_altitude_frame():
    # the plan: home (0,0), 1000 m north, 1000 m north + 1000 m east, a point never flown to, back to 0, 1000 east
    plan = [(0, 0), (1000, 0), (1000, 1000), (3000, 3000), (0, 1000)]
    la, lo = ll([p[0] for p in plan], [p[1] for p in plan])
    flown = [(0, 0), (1000, 0), (1000, 1000), (0, 1000)]
    t, tla, tlo, tal = track_through(flown, alt=lambda t: 500.0 + np.minimum(t, 10) * 5)     # starts at 500 m, climbs to 550
    seq = burst([0, 1, 2, 3, 4], 0.0)
    mission = cp.mission_list(burst(la, 0.0), burst(lo, 0.0), burst([0, 50, 50, 50, 50], 0.0), seq)
    assert len(mission["items"]) == 5 and not mission["other"]
    r = ch.path_check([(t, tla), (t, tlo), (t, tal)], [], [], ch.DEFAULTS, mission)
    got = [lg["reached"] for lg in r["legs"]]
    assert got == [True, True, True, False, True]
    assert r["frame"] == "start"                                  # planned 50 m = 550 - 500: above the start
    assert all(abs(lg["altErr"]) < 1 for lg in r["legs"] if lg["reached"] and lg["k"] > 1)
    assert r["legs"][2]["xtrack"] == pytest.approx(0, abs=1)
    el = ch.path_element(r, ch.DEFAULTS, ["r/CMD.Lat"], "truth")
    assert el["status"] == "error" and any(w[0] == "wpSkipped" and w[1]["k"] == 4 for w in el["why"])


def test_non_navigation_commands_and_edits_in_flight():
    la, lo = ll([0, 1000, 0], [0, 0, 0])
    lat = (np.r_[0.0, 0.01, 0.02, 120.0], np.r_[la[0], la[1], 0.0, la[1] + np.degrees(200 / R)])
    lon = (lat[0], np.r_[lo[0], lo[1], 0.0, lo[1]])
    seq = (lat[0], np.r_[0, 1, 2, 1])
    cmd = (lat[0], np.r_[16, 16, 178, 16])
    m = cp.mission_list(lat, lon, None, seq, cmd)
    assert [x["seq"] for x in m["items"]] == [0, 1] and m["items"][1]["lat"] == pytest.approx(la[1] + np.degrees(200 / R))
    assert m["other"][0]["cmd"] == 178                               # a command with no position: listed
    assert m["edits"][0]["seq"] == 1 and m["edits"][0]["t"] == pytest.approx(120.0)


def test_a_circle_judged_against_its_own_centre_and_radius():
    # two laps of a 150 m circle around (500, 0), the second lap with a 40 m bulge (the needle) on a short stretch
    t = np.arange(0, 120, 0.1)
    th = 2 * np.pi * t / 60
    rad = 150 + np.where((t > 80) & (t < 84), 20 * (1 - np.cos(2 * np.pi * (t - 80) / 4)), 0.0)
    n, e = 500 + rad * np.cos(th), rad * np.sin(th)
    course = np.unwrap(np.arctan2(np.gradient(e, t), np.gradient(n, t)))
    o = cp.orbit(t, n, e, course, centre=(500.0, 0.0), radius=150.0)
    assert o is not None and o["laps"] == pytest.approx(2, abs=0.1)
    assert o["radius"] == pytest.approx(150, abs=3) and o["off"] < 3
    assert o["max"] > 30                                             # the bulge is seen, not averaged away
    # the same circle with the point on it: a turn through the point, its centre not judged against it
    o2 = cp.orbit(t, n, e, course, centre=(650.0, 0.0))
    assert o2 is not None and "off" not in o2 and o2["through"] < 3
    c = cp.fit_circle(n[:300], e[:300])
    assert c is not None and c["rms"] < 0.5


def test_a_turn_sharper_than_the_vehicle_can_fly():
    # a 170° turn at 30 m/s with 30° of roll: radius 159 m needs ~1800 m of leg; the legs are 300 m
    pts = [{"n": 0.0, "e": 0.0}, {"n": 300.0, "e": 0.0}, {"n": 300 * math.cos(math.radians(10)) * 0 + 5.0, "e": 52.0}]
    f = cp.sanity(pts, [30.0, 30.0, 30.0], 30.0, None, 0.0)
    assert any(x["code"] == "wpTurn" and x["k"] == 2 for x in f)
    # the same corner flown at 3 m/s: no finding
    assert not cp.sanity(pts, [3.0, 3.0, 3.0], 30.0, None, 0.0)
    assert any(x["code"] == "wpSame" for x in cp.sanity([{"n": 0.0, "e": 0.0}, {"n": 0.2, "e": 0.0}], [5.0, 5.0], 30.0, None, 0.0))


def test_a_path_with_nothing_to_find():
    plan = [(0, 0), (1000, 0), (1000, 1000)]
    t, tla, tlo, tal = track_through(plan)
    la, lo = ll([p[0] for p in plan], [p[1] for p in plan])
    wps = [{"lat": float(la[k]), "lon": float(lo[k]), "t0": [0, 0, 50][k], "t1": [0, 50, 100][k], "alt": None} for k in (1, 2)]
    r = ch.path_check([(t, tla), (t, tlo), (t, tal)], wps, [], ch.DEFAULTS)
    el = ch.path_element(r, ch.DEFAULTS, [], "navigation")
    assert el["status"] == "ok" and el["why"][0][0] == "wpOk"
    assert not r["sanity"] and not any(lg.get("orbit") for lg in r["legs"])


def test_the_plan_reads_a_mission_list_from_its_siblings():
    ids = [f"r/CMD.{x}" for x in ("Lat", "Lng", "Alt", "CNum", "CId")]
    objs = [{"name": "CMD", "prefix": "CMD", "aim": "command", "cls": "other", "picks": {}}]
    ml = ch.mission_lists(objs, ids)
    assert ml and ml[0]["siblings"] == {"seq": "r/CMD.CNum", "cmd": "r/CMD.CId"}
    # a position setpoint with no sequence or command id beside it is not a mission
    assert not ch.mission_lists([{"name": "pos_cmd", "prefix": "pos_cmd", "aim": "command", "picks": {}}], ["r/pos_cmd.lat"])
