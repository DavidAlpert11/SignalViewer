"""IN1: the site a vehicle works at (svcore/site.py) - the file, the geometry, coverage, clearance - on small cases
whose answers are known by hand."""
import json
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from svcore import site as st  # noqa: E402

O = [32.4, 34.87, 10.0]


def wall(**sensor):
    """a wall 20 m long (east-west), 2 m thick, 0-10 m high, its south face at north = 0; three points on that face"""
    return st.clean({"origin": O, "structures": [{"name": "Wall", "xy": [[-10, 0], [10, 0], [10, 2], [-10, 2]], "base": 0, "top": 10}],
                     "points": [{"name": "A", "east": -5, "north": 0, "up": 5, "facing": 180}, {"name": "B", "east": 5, "north": 0, "up": 5, "facing": 180},
                                {"name": "back", "east": 0, "north": 2, "up": 5, "facing": 0}],
                     "sensor": {"range": 8, "fov": 60, **sensor}, "limits": {"clearance": 3, "collision": 0.5, "coverage": 60}})


def path(east, north, up):
    ns, ew = st._radii(O[0])
    lat = O[0] + np.degrees(np.asarray(north, dtype=float) / ns)
    lon = O[1] + np.degrees(np.asarray(east, dtype=float) / (ew * math.cos(math.radians(O[0]))))
    return lat, lon, O[2] + np.asarray(up, dtype=float)


def test_a_pass_along_the_front_sees_the_front_and_not_the_back():
    n = 201
    t = np.linspace(0, 20, n)
    lat, lon, alt = path(np.linspace(-10, 10, n), np.full(n, -5.0), np.full(n, 5.0))
    r = st.inspect(wall(), t, lat, lon, alt, yaw=np.zeros(n))               # looking north, at the wall
    by = {q["name"]: q for q in r["points"]}
    assert by["A"]["seen"] and by["B"]["seen"] and not by["back"]["seen"]
    assert by["back"]["why"] == "side"                                       # in range and in view, but its surface looks away
    assert by["A"]["range"] == pytest.approx(5.0, abs=0.05) and by["A"]["t"] < by["B"]["t"]
    assert r["coverage"] == pytest.approx(200 / 3) and r["yCoverage"][-1] == pytest.approx(200 / 3) and r["yCoverage"][0] == 0
    assert r["clearance"]["d"] == pytest.approx(5.0, abs=0.01) and r["clearance"]["body"] == "Wall"


def test_looking_away_too_far_or_behind_the_wall_is_not_seeing():
    n = 101
    t = np.linspace(0, 10, n)
    lat, lon, alt = path(np.linspace(-10, 10, n), np.full(n, -5.0), np.full(n, 5.0))
    away = st.inspect(wall(), t, lat, lon, alt, yaw=np.full(n, 180.0))
    assert away["seen"] == 0 and {q["why"] for q in away["points"]} == {"aim"}
    lat, lon, alt = path(np.linspace(-10, 10, n), np.full(n, -12.0), np.full(n, 5.0))
    far = st.inspect(wall(), t, lat, lon, alt, yaw=np.zeros(n))
    assert far["seen"] == 0 and far["points"][0]["why"] == "far" and far["points"][0]["nearest"] == pytest.approx(12.0, abs=0.05)
    # no facing on the points: from behind the wall the front's points are in range and in view, but the wall hides them
    s = wall()
    for q in s["points"]:
        q.pop("facing", None)
    lat, lon, alt = path(np.linspace(-10, 10, n), np.full(n, 7.0), np.full(n, 5.0))
    behind = st.inspect(s, t, lat, lon, alt, yaw=np.full(n, 180.0))
    by = {q["name"]: q for q in behind["points"]}
    assert by["back"]["seen"] and not by["A"]["seen"] and by["A"]["why"] == "hidden"


def test_a_photograph_is_needed_when_the_shutter_is_recorded_and_no_heading_means_all_around():
    n = 201
    t = np.linspace(0, 20, n)
    lat, lon, alt = path(np.linspace(-10, 10, n), np.full(n, -5.0), np.full(n, 5.0))
    shots = np.zeros(n)
    shots[40] = 1                                                           # one photograph, at east = -6: A in view, B not
    r = st.inspect(wall(), t, lat, lon, alt, yaw=np.zeros(n), shutter=shots)
    by = {q["name"]: q for q in r["points"]}
    assert by["A"]["seen"] and not by["B"]["seen"] and by["B"]["why"] == "noPhoto" and r["photos"]
    omni = st.inspect(wall(), t, lat, lon, alt)
    assert omni["omni"] and omni["seen"] == 2


def test_clearance_inside_above_and_beside_a_body():
    s = wall()
    lat, lon, alt = path([0, 0, 13, 0], [1, 1, 1, -4], [5, 12, 5, 13])     # inside; 2 m above; 3 m east; 4 south and 3 above
    r = st.inspect(s, np.arange(4.0), lat, lon, alt)
    assert r["yClear"] == pytest.approx([0.0, 2.0, 3.0, 5.0], abs=0.01)
    assert st.below(r["tClear"], r["yClear"], 3.0) == {"dur": pytest.approx(2.0), "n": 1, "t0": 0.0}
    s["structures"][0].pop("base")                                          # from the ground up: under it is inside it
    assert st.inspect(s, np.arange(1.0), *path([0], [1], [-3]))["yClear"][0] == 0


def test_the_file_says_what_is_wrong_and_becomes_places(tmp_path):
    with pytest.raises(st.SiteError, match="top"):
        st.clean({"structures": [{"name": "Deck", "points": [[32, 35], [32, 35.001], [32.001, 35]]}]})
    with pytest.raises(st.SiteError, match="origin"):
        st.clean({"structures": [{"xy": [[0, 0], [1, 0], [1, 1]], "top": 3}]})
    with pytest.raises(st.SiteError, match="below"):
        st.clean({"structures": [{"points": [[32, 35], [32, 35.001], [32.001, 35]], "base": 9, "top": 3}]})
    f = tmp_path / "run_3.csv"
    f.write_text("time,x\n0,1\n")
    assert st.find_site_file(str(f)) is None
    (tmp_path / "site.json").write_text(json.dumps({"origin": O, "structures": [{"xy": [[0, 0], [1, 0], [1, 1]], "top": 3}]}))
    assert st.find_site_file(str(f)).endswith("site.json")
    (tmp_path / "mc").mkdir()
    assert st.find_site_file(str(tmp_path / "mc" / "run_9.csv")) == str(tmp_path / "site.json")       # the folder above: a campaign's runs
    (tmp_path / "run_3.site.json").write_text("{not json")
    own = st.find_site_file(str(f))
    assert own.endswith("run_3.site.json")                                  # the recording's own file wins over the folder's
    with pytest.raises(st.SiteError, match="JSON"):
        st.load(own)
    pl = st.places(wall())
    assert [p["kind"] for p in pl] == ["area", "point", "point", "point"] and pl[0]["top"] == 20 and pl[0]["alt"] == 10
    assert pl[1]["icon"] == "camera" and pl[1]["alt"] == 15 and len({p["id"] for p in pl}) == 4
    assert [p["id"] for p in st.places(wall())] == [p["id"] for p in pl]   # the same ids every time


def test_wilson_interval_of_a_share_seen_in_few_runs():
    lo, hi = st.wilson(9, 12)
    assert lo == pytest.approx(0.468, abs=0.005) and hi == pytest.approx(0.911, abs=0.005)
    assert st.wilson(0, 12)[0] == 0 and st.wilson(0, 12)[1] == pytest.approx(0.243, abs=0.005) and st.wilson(12, 12)[1] == 1
