"""What rests on ground heights that are kilometres apart says so, and nothing is worked out from them (the advisers, 2026-12-25)."""
import json
import os
import re
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import basemap, heightprofile, scene3d  # noqa: E402
from svcore import story  # noqa: E402

pytestmark = pytest.mark.skipif(not basemap.available(), reason="no basemap data")
ALPS, HILLS = (46.6, 8.0), (31.78, 35.2)


@pytest.fixture(autouse=True)
def nothing_finer(monkeypatch):
    monkeypatch.setattr(basemap, "_extra_and_step", lambda la, lo, *a, **k: (np.full(len(la), np.nan, np.float32), np.full(len(la), np.nan, np.float32)))


class _Store:
    def __init__(self, at):
        t = np.arange(0.0, 200.0)
        self.d = {"r/lat": at[0] + t * 5e-5, "r/lon": at[1] + t * 5e-5, "r/alt": 5000 + t}
        self.t = t

    def signal(self, sid):
        return self.t, self.d[sid]

    def labels(self, sid):
        return None

    def get(self, rid):
        raise KeyError(rid)


def _sd(at, **kw):
    o = {"name": "A", "kind": "uav", "color": "#1F6FC5", "lat": "r/lat", "lon": "r/lon", "alt": "r/alt"}
    return scene3d.scene_data(_Store(at), {"title": "", "geo": {"objects": [o], **kw}, "scene": {"objects": [o]}})


def test_each_point_says_how_far_apart_its_own_heights_are():
    g, step = basemap.ground_and_step(np.array([HILLS[0], ALPS[0], np.nan]), np.array([HILLS[1], ALPS[1], 8.0]), step_m=20, fetch=False)
    assert step[0] == 139 and step[1] == 3711 and np.isnan(step[2]) and np.isnan(g[2])       # the source's, whatever grid is asked for
    assert basemap.step_words(139) == "139 m" and basemap.step_words(3711) == "3.7 km" and basemap.step_words(11132) == "11 km"
    spread = basemap.ground_spread(np.array([HILLS[0], ALPS[0]]), np.array([HILLS[1], ALPS[1]]))
    assert spread[0] == 0 and spread[1] > 200


def test_a_report_says_the_spacing_of_the_source_and_never_a_bare_above_ground():
    far, near = (scene3d.build_html(_sd(p), fallback_png=b"x") for p in (ALPS, HILLS))
    assert '"stepWords":"3.7 km"' in far and '"coarse":"3.7 km"' in far and "read from a height every 3.7 km" in far
    assert '"stepWords":"139 m"' in near and '"coarse":null' in near
    assert not re.search(r"m grid\)", far + near)


def test_a_track_that_leaves_the_fine_heights_is_as_coarse_as_its_worst_part():
    assert _sd((33.495, 35.99))["step"] > 139


def test_the_drawn_ground_says_so_on_the_picture_itself():
    for lang in ("en", "he"):
        page = scene3d.build_html(_sd(HILLS, base="land"), lang=lang, fallback_png=b"x")
        assert '"drawn":true' in page and {"en": "Illustrated ground: houses, bridges, streets, fields, trees are not real", "he": json.dumps("קרקע מאוירת")[1:-1]}[lang] in page
    svg = scene3d.render(_sd(HILLS, base="land"), "svg").decode()
    assert '"drawn":false' in scene3d.build_html(_sd(HILLS), fallback_png=b"x")
    assert svg.count("<path") > 0 and len(svg) != len(scene3d.render(_sd(HILLS), "svg").decode())


def test_no_landing_is_made_from_coarse_ground():
    t = np.arange(0.0, 300.0)
    up = np.clip(np.minimum(t - 30, 260 - t) * 4, 0, 300)
    move = np.clip(t - 30, 0, 230) * 1e-4
    o = {"name": "A", "t": t, "lat": 46.6 + move, "lon": np.full(len(t), 8.0), "alt": 1000 + up, "ground": 1100 + 80 * np.sin(t / 20), "step": 3711.0, "roll": None}
    got = {m["kind"]: m for m in story.moments([o])}
    assert got["takeoff"]["t"] == pytest.approx(32, abs=2) and got["landing"]["t"] == pytest.approx(259, abs=2)     # from where it stood
    assert "above coarse terrain, a height every 3.7" in got["highest"]["text"] and "above the ground" not in got["highest"]["text"]
    flying = {**o, "lat": 46.6 + t * 2e-4, "alt": 1150 + 40 * np.sin(t / 15)}                 # never stood: it crosses that ground, and lands nowhere
    assert not {"takeoff", "landing"} & {m["kind"] for m in story.moments([flying])}
    assert {"takeoff", "landing"} & {m["kind"] for m in story.moments([{**flying, "step": 139.0}])}


def test_the_profile_says_the_source_and_the_place_says_its_step():
    t = np.arange(50.0)
    p = heightprofile.profile(t, ALPS[0] + t * 1e-4, np.full(50, ALPS[1]), np.full(50, 4000.0))
    assert p["step_m"] == 3711 and "every 3.7 km" in p["why"]
    from fastapi.testclient import TestClient

    from app.main import app
    c = TestClient(app)
    assert c.get("/api/ground", params={"lat": ALPS[0], "lon": ALPS[1]}).json()["step"] == 3711
    assert c.get("/api/ground", params={"lat": HILLS[0], "lon": HILLS[1]}).json()["step"] == 139


def test_an_export_says_what_its_heights_were_added_to():
    from app.routes.export import acmi_objects
    from svcore.acmi import write_acmi
    from svcore.kml import write_kml
    base = {"name": "A", "kind": "uav", "color": "#1F6FC5", "lat": "r/lat", "lon": "r/lon", "alt": "r/alt"}
    for ref, at, said in (("agl", ALPS, "terrain known every 3.7 km, approximate"), ("home", ALPS, "its height above where it began"), ("agl", HILLS, "terrain known every 139 m)"), ("msl", ALPS, "")):
        objs = acmi_objects([{**base, "altRef": ref}], _Store(at))
        assert said in objs[0]["note"] and bool(objs[0]["note"]) == (ref != "msl")
        assert ("<description>" in write_kml(objs)) == (ref != "msl") and said in write_kml(objs)
        assert ("Comments=" in write_acmi(objs, comments=objs[0]["note"])) == (ref != "msl")
