"""IMP-1 (owner, 2026-12-27: "must be on the ground"): a fall ends on the terrain below it, not at the height the track started from."""
import math

import numpy as np
import pytest

from svcore import ballistic as bl

K = math.cos(math.radians(32.7))


def flat_then_valley(lat, lon):
    """480 m up to 35.10 E, 10 m from there: a hill, then a valley"""
    lon = np.asarray(lon)
    return np.where(lon < 35.10, 480.0, 10.0), np.full(len(lon), 139.0)


def east(alt, speed=75.0, lon0=35.05, seconds=200.0):
    t = np.arange(0, seconds, 0.1)
    return [(t, np.full(len(t), 32.7)), (t, lon0 + np.degrees(speed * t / (bl.R_EARTH * K))), (t, np.full(len(t), float(alt)))]


def test_level_over_falling_ground_lands_in_the_valley(monkeypatch):
    monkeypatch.setattr(bl, "GROUND", flat_then_valley)
    sig = east(700)
    rep = {}
    _, dist = bl.ballistic(sig, {"out": "impact_dist"}, rep)
    assert rep["ballistic"] == {"groundBy": "terrain", "groundStep": 139.0, "coarse": False}
    assert dist[10] == pytest.approx(502, abs=4)                         # over the hill: to the hill
    assert dist[1500] == pytest.approx(890, abs=6)                       # over the valley: to the valley, not 502
    one = bl.fly(bl.state(sig, 150.0), bl.floor_of(sig))["impact"]       # one fall says the same
    assert one["distance"] == pytest.approx(dist[1500], abs=3) and one["alt"] == pytest.approx(10) and one["landed"]
    monkeypatch.setattr(bl, "GROUND", None)                              # no heights: the first altitude, and it says so
    rep = {}
    _, dist = bl.ballistic(sig, {"out": "impact_dist"}, rep)
    assert rep["ballistic"]["groundBy"] == "first" and dist[1500] == 0
    _, dist = bl.ballistic(sig, {"out": "impact_dist", "ground": 480}, rep)
    assert rep["ballistic"]["groundBy"] == "given" and dist[1500] == pytest.approx(502, abs=4)


@pytest.mark.parametrize("alt0, ground, by, there", [
    (485.0, 480.0, "terrain", 15.0),      # it starts on the ground: the terrain's shape from there
    (700.0, 480.0, "terrain", 10.0),      # it starts well over it: heights above the sea
    (0.0, 480.0, "terrain", -470.0),      # heights counted from the start
    (200.0, 480.0, "first", 200.0),       # under the ground: nothing says what they are heights above
])
def test_the_ground_is_put_in_the_tracks_own_heights(monkeypatch, alt0, ground, by, there):
    monkeypatch.setattr(bl, "GROUND", flat_then_valley)
    f = bl.Floor(32.7, 35.05, alt0)
    assert f.by == by and float(f.under(np.array([32.7]), np.array([35.2]))[0]) == pytest.approx(there)


def test_a_hill_in_the_way_stops_the_fall_and_a_hole_in_the_heights_does_not_break_it(monkeypatch):
    def wall(lat, lon):
        lon = np.asarray(lon)
        return np.where(lon > 35.06, 690.0, np.where(lon < 35.055, 0.0, np.nan)), np.full(len(lon), 5000.0)
    monkeypatch.setattr(bl, "GROUND", wall)
    f = bl.Floor(32.7, 35.05, 700.0)
    r = bl.fly({"t": 0.0, "lat": 32.7, "lon": 35.055, "alt": 700.0, "vn": 0.0, "ve": 100.0, "vd": 0.0}, f)["impact"]
    assert f.coarse and r["distance"] == pytest.approx(468, abs=20) and 580 < r["alt"] < 600      # on its face


def test_the_app_gives_its_own_terrain():
    import app.fall_ground  # noqa: F401
    from app import basemap
    if not basemap.available():
        pytest.skip("no map data here")
    f = bl.Floor(32.7288, 35.0475, 700.0)                                # over the Carmel
    lat, lon = np.array([32.7288]), np.array([35.1002])                  # the valley east of it
    assert f.by == "terrain" and f.under(lat, lon)[0] == pytest.approx(float(basemap.ground_at(lat, lon, fetch=False)[0]))
    assert f.under(np.array([32.7288]), np.array([35.0475]))[0] - f.under(lat, lon)[0] > 400


def test_one_rule_for_the_ground(monkeypatch):
    """how a recording ended (svcore/outcomes.py) and End to end's fall (svcore/chain.py) stand on the same ground"""
    from svcore import chain, outcomes
    monkeypatch.setattr(bl, "GROUND", flat_then_valley)
    for alt0 in (485.0, 700.0, 0.0, 200.0):
        t, lo, al = np.arange(3.0), np.array([35.05, 35.09, 35.2]), np.full(3, alt0)
        ground = flat_then_valley(np.full(3, 32.7), lo)[0]
        assert np.allclose(outcomes.floor_under(al, ground), bl.Floor(32.7, 35.05, alt0).under(np.full(3, 32.7), lo)), alt0
        assert len(t) == 3
    sig = east(700)                                                       # from over the hill to over the valley, 20 m higher at its end
    sig[2] = (sig[2][0], 700 + 0.1 * sig[2][0])
    read = dict(zip(("r/lat", "r/lon", "r/alt"), sig)).__getitem__
    track = {"picks": {k: {"id": f"r/{k}"} for k in ("lat", "lon", "alt")}}
    end = chain.end_of_recording(track, read, chain.options({}), {})
    assert end["numbers"]["ground"] == pytest.approx(10) and end["numbers"]["groundBy"] == "terrain" and end["numbers"]["distance"] == pytest.approx(900, abs=15)
    monkeypatch.setattr(bl, "GROUND", None)
    end = chain.end_of_recording(track, read, chain.options({}), {})
    assert end["numbers"]["ground"] == pytest.approx(700) and end["numbers"]["groundBy"] == "first" and end["numbers"]["distance"] < 200
