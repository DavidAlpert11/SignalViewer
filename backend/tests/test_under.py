"""A track under the ground that is known: the rule on known answers (svcore/under.py), what is not known, the map's answer and the report's
(docs/dev/reviews/2_0/map_under_ground.md has how often it is right)."""
import numpy as np
import pytest

from app import basemap, heights_seen, scene3d
from app.ground_doubt import SOURCE_M, ground_doubt, on_lake
from svcore import under as U

STEP = 139.0


def _said(over, t=None, way=None, doubt=15.0, step=STEP):
    over = np.asarray(over, dtype=float)
    t = np.arange(len(over), dtype=float) if t is None else np.asarray(t, dtype=float)
    way = np.linspace(0, 40 * STEP, len(over)) if way is None else np.asarray(way, dtype=float)
    u = U.under(t, way, over, np.full(len(over), step), lambda k: np.full(len(k), doubt))
    return u and {**u, "share": U.share(t, u["under"], np.ones(len(t), dtype=bool))}


def _dive(n, depth, a=0.4, b=0.6, rest=5.0):
    x = np.linspace(0, 1, n)
    return np.where((x >= a) & (x <= b), -depth, rest)


def test_a_real_dive_is_found_with_how_much_and_how_deep():
    u = _said(_dive(2000, 60.0))
    assert u["share"] == pytest.approx(0.2, abs=0.01)
    assert 0.4 * 2000 <= u["i"] <= 0.6 * 2000 and u["doubt"] == 15.0
    assert np.flatnonzero(u["under"])[[0, -1]] == pytest.approx([800, 1199], abs=2)


def test_as_deep_as_is_not_known_is_nothing():
    assert _said(_dive(2000, 15.0)) is None                                   # one doubt
    assert _said(np.full(2000, -17.5), doubt=14.5) is None                    # level, all the way: lasting long does not make it surer
    assert _said(np.full(2000, 3.0)) is None


def test_the_longer_the_way_the_more_is_asked():
    assert U.least(1) == U.ONE_PLACE < U.least(40) < U.least(1e6) == U.MANY
    deep = 15 * 1.6
    assert _said(_dive(2000, deep), way=np.linspace(0, 8 * STEP, 2000)) is not None
    assert _said(_dive(2000, deep), way=np.linspace(0, 200 * STEP, 2000)) is None


def test_it_has_to_last_for_half_a_spacing_of_the_ground():
    short = _dive(4000, 200.0, 0.5, 0.5 + 0.2 / 40)
    assert _said(short) is None
    assert _said(_dive(4000, 200.0, 0.5, 0.5 + 1.3 / 40)) is not None


def test_one_wild_sample_is_not_a_track():
    for n in (30, 300, 30_000):
        over = np.full(n, 5.0)
        over[n // 2] = -500
        assert _said(over) is None, n


def test_few_many_and_uneven_samples_say_the_same():
    few, many = _said(_dive(30, 60.0)), _said(_dive(50_000, 60.0))
    assert few["share"] == pytest.approx(many["share"], abs=0.05)
    way = np.sort(np.r_[np.linspace(0, 4 * STEP, 9000), np.linspace(0, 40 * STEP, 1000)])      # nine tenths of the samples in the first tenth
    over = np.where((way > 20 * STEP) & (way < 26 * STEP), -60.0, 5.0)
    u = _said(over, way=way, t=way / 10)
    assert u["share"] == pytest.approx(0.15, abs=0.01)
    assert _said([-60.0, -60.0]) is None and _said([-60.0] * 8) is not None


def test_one_that_stands_is_counted_by_its_time():
    over, way = np.full(3000, 2.0), np.zeros(3000)
    over[1000:2800] = -60
    assert _said(over, way=way)["share"] == pytest.approx(0.6, abs=0.05)          # (to a twentieth of it)
    over[1000:2800] = np.where(np.arange(1800) < 900, -60, 2)
    assert _said(over, way=way) is None                                          # (less than half of a stand: a known limit, the picture shows it)


# ------------------------------------------------------------------ over the ground that is known
LAT, LON = np.linspace(32.30, 32.36, 600), np.full(600, 35.10)                  # hills, heights every 139 m
T = np.arange(600, dtype=float)


def _ground():
    return np.asarray(basemap.ground_at(LAT, LON, fetch=False), dtype=float)


def test_over_hills_a_drive_is_not_said_and_a_dive_is():
    g, doubt = _ground(), ground_doubt(LAT, LON, fetch=False)
    assert doubt.min() >= SOURCE_M and doubt.max() > 1.5 * SOURCE_M      # known less well where it bends
    assert heights_seen.under(T, LAT, LON, g + 1.5) is None
    h = g + 60
    h[200:400] = g[200:400] - 150
    u = heights_seen.under(T, LAT, LON, h)
    assert u["by"] == pytest.approx(150, abs=1) and u["step"] == 139 and 200 <= u["i"] < 400 and u["share"] == pytest.approx(1 / 3, abs=0.02)


def test_what_is_not_known_is_not_said(monkeypatch):
    g = _ground()
    deep = g - 300
    assert heights_seen.under(T, LAT, LON, deep) is not None
    assert heights_seen.under(T, LAT, LON, deep, "agl") is None                    # measured from the ground itself
    assert heights_seen.under(T, np.full(600, 32.3), np.linspace(33.5, 33.8, 600), np.full(600, -100.0)) is None      # under the sea: its bed is not in the data
    assert heights_seen.under(T, np.linspace(46.40, 46.60, 600), np.full(600, 8.0), np.zeros(600)) is None      # the Alps, heights 3.7 km apart: silent
    monkeypatch.setattr(basemap, "ground_and_step", lambda la, lo, *a, **k: (np.full(len(la), np.nan), np.full(len(la), np.nan)))
    assert heights_seen.under(T, LAT, LON, deep) is None


def test_holes_and_heights_from_the_start():
    g = _ground()
    h = g - 150.0
    h[100:200] = np.nan
    u = heights_seen.under(T, LAT, LON, h)
    assert not u["rows"][100:200].any() and u["rows"][[50, 300]].all()
    i = int(np.argmin(g[:300]))                                                  # a level flight 20 m above its start, through the hills after it
    home = np.full(600 - i, g[i] + 20)
    assert (heights_seen.under(T[i:], LAT[i:], LON[i:], home, "home") is not None) == ((g[i:] - home).max() > 100)


def _sea(there_and_back):
    """Five minutes 100 m under the coast's ground, then over the sea at 500 m (and back the same way)."""
    lon = np.r_[np.linspace(34.95, 34.90, 300), np.linspace(34.80, 33.5, 2700)]
    lon = np.r_[lon, lon[::-1]] if there_and_back else np.r_[lon, np.linspace(33.5, 32.5, 3000)]
    lat = np.full(6000, 32.3)
    g = np.asarray(basemap.ground_at(lat, lon, fetch=False), dtype=float)
    return np.arange(6000.0), lat, lon, np.where(g != 0, g - 100, 500)


def test_the_share_is_of_the_whole_track_also_of_what_nothing_is_known_of():
    assert heights_seen.under(*_sea(False))["share"] == pytest.approx(0.05, abs=0.002)
    u = heights_seen.under(*_sea(True))                                          # (out and back: the two ends are not one stretch)
    assert u["share"] == pytest.approx(0.10, abs=0.004) and not u["rows"][300:5700].any()
    n = 2000                                                                     # the height is lost after a tenth of the time
    t, la, lo = np.arange(n, dtype=float), np.linspace(32.30, 32.50, n), np.full(n, 35.10)
    g = np.asarray(basemap.ground_at(la, lo, fetch=False), dtype=float)
    assert heights_seen.under(t, la, lo, np.where(t < 200, g - 80, np.nan))["share"] == pytest.approx(0.1, abs=0.002)
    la = np.linspace(33.0, 40.0, n)                                              # on to where heights are 3.7 km apart
    g = np.asarray(basemap.ground_at(la, np.full(n, 35.4), fetch=False), dtype=float)
    assert heights_seen.under(t, la, np.full(n, 35.4), np.where(t < 50, g - 150, g + 3000))["share"] == pytest.approx(0.025, abs=0.002)


def test_times_that_go_back_or_stand_still():
    h = _ground() + 60
    h[200:400] -= 210
    one = heights_seen.under(T, LAT, LON, h)["share"]
    for t in (np.zeros(600), T[::-1], np.full(600, 5.0)):                          # no time at all: by its rows
        u = heights_seen.under(t, LAT, LON, h)
        assert u["share"] == pytest.approx(one, abs=0.01), t[:3]
    back = np.r_[T[:300], T[300:] - 250]                                          # one step back in the dive
    assert heights_seen.under(back, LAT, LON, h)["share"] == pytest.approx(one, abs=0.01)


def test_over_a_lake_nothing_is_said():
    for la, lo in ((32.80, 35.59), (31.50, 35.48), (46.45, 6.55)):                  # the Kinneret, the Dead Sea, Lake Geneva
        assert on_lake(np.array([la]), np.array([lo]))[0]
    assert not on_lake(np.array([32.3, np.nan, 31.5, 32.8]), np.array([35.1, 35.1, 35.2, 35.9])).any()
    la, lo = np.linspace(31.40, 31.60, 600), np.full(600, 35.48)                    # a boat on the Dead Sea at today's level, the data's is higher
    assert np.asarray(basemap.ground_at(la, lo, fetch=False)).min() > -439
    assert heights_seen.under(T, la, lo, np.full(600, -439.5)) is None and heights_seen.under(T, la, lo, np.full(600, -700.0)) is None


def _store(tmp_path, t, la, lo, h):
    from app.store import Store
    f = tmp_path / "f.csv"
    f.write_text("t,f.lat,f.lon,f.alt\n" + "\n".join(f"{a:.3f},{b:.7f},{c:.7f},{d:.2f}" for a, b, c, d in zip(t, la, lo, h)))
    st = Store()
    rid = st.open_file(str(f)).id
    return st, {k: f"{rid}/f.{k}" for k in ("lat", "lon", "alt")}


def _both(st, sig, ref=None):
    """(what the app's map is told, what the report's scene is) of one track"""
    from app.routes.export import acmi_objects
    o = acmi_objects([{**sig, "altRef": ref}], st, points=heights_seen.WHOLE)[0]
    app = heights_seen.seen([{**{k: np.asarray(o[k], dtype=float) for k in ("t", "lat", "lon", "alt")}, "id": "F", "kind": "uav", "ref": ref}], "F")["under"]
    sd = scene3d.scene_data(st, {"scene": {"objects": [{"name": "F", "kind": "uav", "color": "#1F6FC5", **sig}]}, "geo": {}})
    return app.get("F"), sd


def test_a_hole_in_the_recording_is_not_under_the_ground(tmp_path):
    h = _ground() + 60
    h[200:400] -= 210
    t = np.r_[T[:300], T[300:] + 10_000]
    app, _sd = _both(*_store(tmp_path, t, LAT, LON, h))
    assert app["share"] == pytest.approx(1 / 3, abs=0.01)                           # (of the time there is a track)
    assert heights_seen.under(t, LAT, LON, h)["share"] == pytest.approx(1 / 3, abs=0.01)
    la = np.linspace(32.30, 32.42, 1200)[np.r_[:300, 900:1200]]                     # one that went on meanwhile: an empty row there, and two stretches
    g = np.asarray(basemap.ground_at(la, LON, fetch=False), dtype=float)
    (tmp_path / "on").mkdir()
    app, _sd = _both(*_store(tmp_path / "on", t, la, LON, np.where((T >= 200) & (T < 400), g - 150, g + 60)))
    assert app["share"] == pytest.approx(1 / 3, abs=0.01)
    assert len(app["spans"]) == 2 and app["spans"][0][1] < 301 and app["spans"][1][0] > 10_000


def test_the_report_has_the_apps_number(tmp_path):
    n = 9000                                                                       # (more than the report draws)
    la, lo, t = np.interp(np.linspace(0, 599, n), np.arange(600), LAT), np.full(n, 35.10), np.arange(n) / 10
    g = np.asarray(basemap.ground_at(la, lo, fetch=False), dtype=float)
    h = g + 60
    h[3000:4700] -= 210
    app, sd = _both(*_store(tmp_path, t, la, lo, h))
    assert app["share"] == pytest.approx(0.189, abs=0.005) and sd["under"].startswith(f"{round(100 * app['share'])} % of F ")


def test_the_reports_scene_says_it_and_marks_where(tmp_path):
    from app.store import Store
    g = _ground()
    h = g + 60
    h[200:400] = g[200:400] - 150
    f = tmp_path / "dive.csv"
    f.write_text("t,f.lat,f.lon,f.alt\n" + "\n".join(f"{a:g},{b:.7f},{c:.7f},{d:.2f}" for a, b, c, d in zip(T, LAT, LON, h)))
    st = Store()
    rid = st.open_file(str(f)).id
    spec = {"scene": {"objects": [{"name": "F", "kind": "uav", "color": "#1F6FC5", **{k: f"{rid}/f.{k}" for k in ("lat", "lon", "alt")}}]}, "geo": {}}
    sd = scene3d.scene_data(st, spec)
    assert sd["under"] == "33 % of F is under the ground we know (a grid of 139 m), by up to 150 m"
    o = sd["objects"][0]
    assert o["low"].any() and set(np.round(o["t"][o["low"]][[0, -1]])) <= set(range(200, 400))
    assert np.isclose(h[200:400], sd["deepest"][2], atol=0.02).any()                # (a press goes there)
    page = scene3d.build_html(sd, fallback_png=b"\x89PNG")
    assert '"low":[' in page and "under the ground we know" in page
    assert "מתחת לקרקע" in scene3d.scene_data(st, {**spec, "lang": "he"})["under"]
    fine = scene3d.scene_data(st, {**spec, "scene": {"objects": [{**spec["scene"]["objects"][0], "altRef": "agl"}]}})
    assert fine["under"] == "" and not fine["objects"][0]["low"].any() and '"low"' not in scene3d.build_html(fine, fallback_png=b"\x89PNG")


def test_a_recording_that_goes_on_slower_has_no_holes_there():
    t = np.r_[np.arange(0, 600, 0.1), np.arange(600, 1200, 30.0), 1200.0]
    rows, there = (t >= 900) & (t <= 1140), np.ones(len(t), dtype=bool)
    assert U.share(t, rows, there) == pytest.approx(0.2, abs=0.001)
    hole = np.r_[np.arange(0, 100, 0.1), 5000.0, np.arange(9000, 9100, 0.1)]          # two holes with one sample between them: no track
    assert U.share(hole, hole < 50, np.ones(len(hole), dtype=bool)) == pytest.approx(0.25, abs=0.002)
