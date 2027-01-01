"""1.26: the map seen in 3D outside the app (app/scene3d.py) - its scene (local metres, attitude, terrain), its
picture (PDF / Word / PNG reports, the CLI) and its live offline page (three.js); in reports and in the replay;
an HTML report is live (one time) without the replay's layout; Python and the CLI make it too."""
import base64
import io
import json
import os
import re
import subprocess
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402

from app import report, scene3d  # noqa: E402
from app.main import app  # noqa: E402
from app.store import store  # noqa: E402
from svcore.csv_loader import load_csv  # noqa: E402

client = TestClient(app)
ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
EX = os.path.join(ROOT, "examples", "ardupilot_lanes.csv")


@pytest.fixture(scope="module")
def rid():
    os.environ["SV_OFFLINE"] = "1"
    r = load_csv(EX, [EX])
    run = store.add_pushed("ardupilot_lanes_scene", r)[0]
    yield run.id
    store.remove(run.id)


def obj(rid, name="POS", color="#e5677a", **extra):
    return {"id": name, "name": name, "kind": "aircraft", "color": color, "lat": f"{rid}/{name}.Lat [deg]", "lon": f"{rid}/{name}.Lng [deg]",
            "alt": f"{rid}/{name}.Alt [m]", **extra}


def spec3d(rid, **extra):
    pos = obj(rid, roll=f"{rid}/ATT.Roll [deg]", pitch=f"{rid}/ATT.Pitch [deg]", yaw=f"{rid}/ATT.Yaw [deg]")
    gps = obj(rid, "GPS[0]", "#3d8bfd", kind="ship")
    return {"mode": "3d", "title": "Flight in 3D", "signals": [], "geo": {"objects": [pos, gps], "base": "offline", "cursor": 100.0},
            "scene": {"objects": [pos, gps], "follow": "POS"}, **extra}


def test_scene_is_local_metres_with_attitude_and_terrain(rid):
    sd = scene3d.scene_data(store, spec3d(rid))
    pos = sd["objects"][0]
    assert pos["name"] == "POS" and len(pos["t"]) <= scene3d.POINTS
    # east / north around the middle of the tracks: the ~2 km path fits in a few km either way
    assert np.nanmax(np.abs(pos["e"])) < 5000 and np.nanmax(np.abs(pos["n"])) < 5000
    # the altitude as recorded (above sea level), the ground under it from the bundled terrain
    t, a = store.signal(f"{rid}/POS.Alt [m]")
    assert abs(pos["u"][pos["at"]] - np.interp(pos["t"][pos["at"]], t, a)) < 0.5
    assert np.isfinite(pos["g"]).all() and sd["heights"].shape == (scene3d.GRID, scene3d.GRID)
    # its own angles (ATT); the GPS has none: it points along its course
    t, y = store.signal(f"{rid}/ATT.Yaw [deg]")
    k = pos["at"]
    d = (pos["yaw"][k] - np.interp(pos["t"][k], t, y) + 180) % 360 - 180
    assert abs(d) < 2.0
    assert np.isfinite(sd["objects"][1]["yaw"]).all() and sd["objects"][1]["kind"] == "ship"
    E0, E1, N0, N1 = sd["extent"]
    assert E0 < pos["e"].min() and pos["e"].max() < E1 and N0 < pos["n"].min() and pos["n"].max() < N1


def test_picture_is_drawn_without_a_browser(rid):
    png = scene3d.render(scene3d.scene_data(store, spec3d(rid)), "png", "light", 1.0)
    from PIL import Image
    im = np.asarray(Image.open(io.BytesIO(png)).convert("RGB"))
    assert im.shape[0] > 400 and im.shape[1] > 600
    assert im.std() > 20                                            # not blank
    # the POS track's colour is in the picture
    target = np.array([0xe5, 0x67, 0x7a])
    assert (np.abs(im.astype(int) - target).sum(axis=2) < 40).sum() > 50


def test_live_page_is_offline_and_complete(rid):
    page = scene3d.build_html(scene3d.scene_data(store, spec3d(rid)), "dark", "he")
    assert 'dir="rtl"' in page and "THREE" in page and '"REVISION"' not in page[:100]
    m = re.search(r"const D = (\{.*?\});\n", page, re.S)
    d = json.loads(m.group(1))
    assert d["follow"] == "POS" and set(d["models"]) == {"aircraft", "ship"} and d["models"]["aircraft"]["parts"]
    assert d["fallback"].startswith("data:image/") and d["textures"]
    assert len(d["heights"]) == scene3d.GRID ** 2 and d["S"]["noGl"].startswith("הדפדפן")
    # nothing from the network: no script / style / image URL (the attribution and three.js's own comments aside)
    assert not re.search(r'(src|href)="https?://', page) and "@import" not in page


def test_reports_have_the_3d_view(rid, tmp_path):
    base = {"title": "Flight", "lang": "en", "theme": "light", "tabs": [{"name": "Flight", "plots": [spec3d(rid)]}]}
    html = report.build_html(store, {**base, "format": "html"})
    assert html.count('class="mapframe"') == 1 and "THREE" in html
    for fmt in ("pdf", "docx"):
        path = str(tmp_path / f"r.{fmt}")
        r = client.post("/api/report", json={**base, "format": fmt, "path": path})
        assert r.status_code == 200, r.text
        assert os.path.getsize(path) > 50_000                        # the 3D picture is in it
    # the plot's own picture and page (its ⋯ menu)
    for fmt, ext in (("png", ".png"), ("html", ".html")):
        path = str(tmp_path / f"v{ext}")
        r = client.post("/api/export/image", json={"path": path, "format": fmt, "plot": spec3d(rid)})
        assert r.status_code == 200, r.text
        assert os.path.getsize(path) > 10_000


def test_live_report_and_replay(rid):
    time_plot = {"mode": "time", "title": "Alt", "signals": [{"id": f"{rid}/POS.Alt [m]", "label": "Alt", "color": "#e5677a", "scale": 1, "offset": 0}]}
    req = {"title": "F", "lang": "en", "theme": "light", "tabs": [{"name": "F", "plots": [time_plot, spec3d(rid)]}],
           "replay": {"t": 50, "extent": [0, 300], "events": [], "compact": False, "link": False}}
    html = report.build_html(store, req)
    assert '<body class="live">' in html and 'id="rp-track"' in html           # one time for the page...
    assert "<table" in html and "Made with Signal Viewer" in html              # ...with the report's tables and layout; RV8: the brand line too
    m = re.search(r'<script type="application/json" id="sv-data">(.*?)</script>', html, re.S)
    assert json.loads(m.group(1))["replay"]["link"] is False
    # a 1.25 replay request (no compact / link) is the replay as before
    req["replay"] = {"t": 50, "extent": [0, 300], "events": []}
    html = report.build_html(store, req)
    assert '<body class="replay">' in html and "Made with Signal Viewer" in html


def test_python_and_cli(tmp_path):
    import signalviewer as sv
    rec = sv.load(EX)
    png = sv.scene_image(rec, ["POS", "XKF1[0]"], str(tmp_path / "v.png"))
    page = sv.scene_html(rec, ["POS"], str(tmp_path / "v.html"))
    assert os.path.getsize(png) > 20_000 and "THREE" in open(page, encoding="utf-8").read()
    out = tmp_path / "c.png"
    env = {**os.environ, "PYTHONPATH": os.path.join(ROOT, "backend")}
    r = subprocess.run([sys.executable, "-m", "signalviewer.cli", "map", EX, "--3d", "--objects", "POS", "--out", str(out)],
                       capture_output=True, text=True, encoding="utf-8", env=env, cwd=os.path.join(ROOT, "backend"))
    assert r.returncode == 0, r.stderr
    assert base64.b64encode(out.read_bytes()[:4]) == base64.b64encode(b"\x89PNG")


def test_the_page_has_the_apps_toolbar_and_relation_box(rid):
    """1.26: the page's toolbar (camera Free / On the object, the object, + - fit, From above, Relation, theme) and the
    relation box, started on the app's pair; tracks keep their look. English and Hebrew words."""
    sp = spec3d(rid)
    sp["geo"]["objects"][1]["track"] = "points"
    sp["scene"]["objects"][1]["track"] = "points"
    sp["geo"].update(primary="GPS[0]", secondary="POS")
    sp["scene"].update(primary="GPS[0]", secondary="POS")
    sd = scene3d.scene_data(store, sp)
    pages = {lang: scene3d.build_html(sd, "light", lang, fallback_png=b"x") for lang in ("en", "he")}
    for page in pages.values():
        for ident in ('id="cam"', 'data-cam="centre"', 'id="obj"', 'id="zin"', 'id="zout"', 'id="fit"', 'id="above"', 'id="rel"', 'id="theme"'):
            assert ident in page, ident
        assert "function svRelation" in page and ".svrel" in page and "/*__" not in page
        assert page.count("data-cam=") == 2                                          # the app's two cameras
        d = json.loads(re.search(r"const D = (\{.*?\});\n", page, re.S).group(1))
        assert d["pair"] == {"primary": "GPS[0]", "secondary": "POS"}
        assert [o["track"] for o in d["objects"]] == [None, "points"]
    assert '"camCentre":"On the object"' in pages["en"] and json.dumps("מלמעלה") in pages["he"]


def test_a_map_saved_flat_by_an_older_version_is_the_scene_from_above(rid):
    """A report / session of 1.62 names the map "geo", some with no scene of their own: the same 3D scene, opened from above;
    a map of today opens at an angle, and either picture can be asked for."""
    old = {**spec3d(rid), "mode": "geo"}
    old.pop("scene")
    assert scene3d.scene_data(store, old)["above"] is True
    assert scene3d.scene_data(store, spec3d(rid))["above"] is False
    out = report.plot_data(store, old, for_html=True)
    assert out["mode"] == "3d" and out["geo_png"] and '"above":true' in out["geo_html"]
    assert report.build_image(store, old, "png", "light")[:4] == b"\x89PNG"


def test_the_attitude_along_the_track_and_the_curtain_are_choices_of_any_map(rid):
    """The map's Tools: each asked for alone; a run the app opened itself (`relief`) is framed
    from its side and has, as the app's map, the curtain, and no outlines until asked - a person's own map keeps its camera. M1: a vehicle off the
    ground has its curtain by itself in the free view (`auto`); taken off, or a car, it has none."""
    def rel(**kw):
        sp = spec3d(rid)
        sp["scene"].update(kw)
        return scene3d.scene_data(store, sp)["relief"]
    up = rel()
    assert up["auto"] and up["drops"] and up["curtain"] is False and not up["craft"] and up["side"] is None and [len(g) for g in up["ground"]] == [len(h) for h in up["top"]]
    assert rel(curtain=False) is None
    car = spec3d(rid)
    car["scene"]["objects"] = [{**o, "kind": "vehicle", "kindSet": True} for o in car["scene"]["objects"]]
    assert scene3d.scene_data(store, car)["relief"] is None
    a, c = rel(attitudeTrack=True, curtain=False), rel(curtain=True)
    assert a["craft"] and not a["drops"] and not a["ground"] and a["side"] is None
    assert c["drops"] and c["ground"] and not c["craft"] and c["side"] is None
    own, off, asked = rel(relief=True), rel(relief=True, curtain=False), rel(relief=True, curtain=True, attitudeTrack=True)
    assert own["drops"] and own["curtain"] is False and not own["craft"] and own["side"] and not off["drops"] and off["side"]
    assert asked["craft"] and asked["drops"] and asked["curtain"] is True
    assert scene3d.render(scene3d.scene_data(store, {**spec3d(rid), "scene": {**spec3d(rid)["scene"], "attitudeTrack": True}}), "png", size=(4.0, 3.0))[:4] == b"\x89PNG"


def test_the_ground_of_a_picture_follows_the_track(rid):
    """The track fills the picture whatever its size; from above the ground is as wide as the page."""
    sd = scene3d.scene_data(store, spec3d(rid))
    e = np.concatenate([o["e"] for o in sd["objects"]])
    e0, e1, n0, n1 = scene3d._frame(sd)
    assert e0 < e.min() and e1 > e.max() and (e1 - e0) < 2 * max(np.ptp(e), 100)
    a = scene3d._frame(sd, 1.5)
    assert (a[1] - a[0]) / (a[3] - a[2]) == pytest.approx(1.5)

def test_sun_where_it_was():
    """P9: NOAA's low-precision sun - two known values (within 0.5°) and the fixed early-afternoon sun."""
    import datetime as dt
    f = lambda *a: dt.datetime(*a, tzinfo=dt.timezone.utc).timestamp()     # noqa: E731
    az, el = scene3d.sun_position(f(2026, 6, 21, 12, 0), 51.48, 0.0)          # Greenwich at the solstice, noon
    assert el == pytest.approx(90 - 51.48 + 23.44, abs=0.5) and az == pytest.approx(180, abs=2)
    az, el = scene3d.sun_position(f(2026, 3, 20, 12, 7), 0.0, 0.0)           # the equator at the equinox, solar noon
    assert el == pytest.approx(90, abs=1.0)
    s = scene3d.scene_sun(150.0, 32.69, 35.39)                                # no date: 14:00 local solar at the equinox - from the west, as the ground is shaded
    assert not s["dated"] and 210 < s["az"] < 270 and 35 < s["el"] < 55
    s = scene3d.scene_sun(f(2026, 6, 21, 6, 0), 32.0, 35.0)                   # a dated recording: its own sun
    assert s["dated"] and s["az"] == pytest.approx(85, abs=3) and s["el"] == pytest.approx(41, abs=2)


def test_scene_page_has_its_sun_and_wow(rid):
    sd = scene3d.scene_data(store, spec3d(rid))
    assert set(sd["sun"]) == {"az", "el", "dated"}
    html = scene3d.build_html(sd, "light", "en", fallback_png=b"x")
    for k in ('data-cam="centre"', 'id="disp"', 'id="errs"', 'id="mini"', "glideTo", '"sun":'):
        assert k in html, k


# ---- RP 6: what the app's map draws over the tracks, in the page ----------------------------------------

@pytest.fixture(scope="module")
def layered(tmp_path_factory):
    """A short flight with a text mode, its velocity and a target that moves twice (three points held)."""
    os.environ["SV_OFFLINE"] = "1"
    p = tmp_path_factory.mktemp("rp6") / "layered.csv"
    t = np.arange(0, 120, 0.5)
    lat, lon = 32.0 + t * 1e-5, 35.0 + np.sin(t / 20) * 5e-4
    mode = np.where(t < 40, "TAKEOFF", np.where(t < 90, "AUTO", "LAND"))
    tl = np.where(t < 50, 32.0005, np.where(t < 100, 32.0010, 32.0012))
    rows = ["time,lat,lon,alt,mode,vn,ve,tlat,tlon"] + [f"{a:.2f},{b:.7f},{c:.7f},{100 + a:.1f},{m},{3.0},{np.cos(a / 20) * 2:.3f},{d:.6f},35.0003"
                                                       for a, b, c, m, d in zip(t, lat, lon, mode, tl)]
    p.write_text("\n".join(rows) + "\n", encoding="utf-8")
    r = load_csv(str(p), [str(p)])
    run = store.add_pushed("rp6_layers", r)[0]
    yield run.id
    store.remove(run.id)


def layered_spec(rid, **scene):
    veh = {"id": "v", "name": "Vehicle", "kind": "drone", "color": "#3d8bfd", "lat": f"{rid}/lat", "lon": f"{rid}/lon", "alt": f"{rid}/alt",
           "trackColor": "state", "colorSig": f"{rid}/mode", "vecN": f"{rid}/vn", "vecE": f"{rid}/ve"}
    tgt = {"id": "g", "name": "Target", "kind": "aircraft", "color": "#e5534b", "lat": f"{rid}/tlat", "lon": f"{rid}/tlon", "aim": "target", "track": "points"}
    return {"mode": "3d", "title": "Layers", "signals": [], "geo": {"objects": [veh, tgt], "base": "offline", "primary": "Vehicle", "cursor": 110.0},
            "scene": {"objects": [veh, tgt], "primary": "Vehicle", **scene}}


def test_rp6_the_scene_carries_the_maps_layers(layered):
    sd = scene3d.scene_data(store, layered_spec(layered, profile=True))
    veh, tgt = sd["objects"]
    # colour by a state: its value at every point and the key in the order seen, with the texts
    assert veh["cmode"] == "state" and len(veh["cval"]) == len(veh["t"])
    assert [lab for _, lab in veh["ckey"]] == ["TAKEOFF", "AUTO", "LAND"]
    # the velocity as arrows along the track, at the track's height
    assert veh["vec"]["max"] > 3 and 10 <= len(veh["vec"]["e"]) <= 40
    assert tgt["aim"] == "target" and "cmode" not in tgt and sd["profile"] is True
    page = scene3d.build_html(sd, "light", "en")
    data = json.loads(re.search(r"const D = (\{.*?\});\n", page, re.S).group(1))
    assert data["profile"] is True and data["objects"][1]["aim"] == "target"
    assert data["objects"][0]["ckey"][0][1] == "TAKEOFF" and "vec" in data["objects"][0]
    assert data["S"]["notHere"].startswith("Not in this page")
    # a value instead of a state: a scale, no key of texts; no layer when its signal is gone
    spec = layered_spec(layered)
    spec["scene"]["objects"][0] = {**spec["scene"]["objects"][0], "trackColor": "value", "colorSig": f"{layered}/alt", "vecN": f"{layered}/nope"}
    veh2 = scene3d.scene_data(store, spec)["objects"][0]
    assert veh2["cmode"] == "value" and "ckey" not in veh2 and "vec" not in veh2


def test_rp6_the_page_in_hebrew_says_what_only_the_app_shows(layered):
    page = scene3d.build_html(scene3d.scene_data(store, layered_spec(layered)), "light", "he")
    data = json.loads(re.search(r"const D = (\{.*?\});\n", page, re.S).group(1))
    assert "הווידאו" in data["S"]["notHere"] and data["profile"] is False


def test_the_colour_from_far_is_one_rule_in_the_app_and_the_report(rid):
    """All of the body only where it is drawn very small (60 px across its sphere), its accents alone from 120, and no jump between."""
    from svcore.scenesize import TINT_PX, whole_tint
    ts = open(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "src", "components", "globe3dParts.ts"), encoding="utf-8").read()
    body = ts[ts.index("export function wholeTint"):][:260]
    assert [float(x) for x in re.search(r"\((\d+) - px\) / \(\1 - (\d+)\)", body).groups()] == [TINT_PX[1], TINT_PX[0]] and "k * k * (3 - 2 * k)" in body
    v = [whole_tint(x) for x in range(20, 400, 4)]
    assert v[0] == 1 and v[-1] == 0 and v == sorted(v, reverse=True) and max(a - b for a, b in zip(v, v[1:])) < 0.11
    html = scene3d.build_html(scene3d.scene_data(store, spec3d(rid)), "light", "en", fallback_png=b"x")
    assert '"tintPx":[60.0,120.0]' in html and "ob.tinted" in html


def test_where_something_comes_down_is_on_the_ground(rid):
    """IMP-1: an impact with no height of its own stands on the terrain; another object without one is drawn a little over it."""
    low, high = obj(rid, "GPS[0]", alt=None, aim="impact"), obj(rid, "POS", alt=None)
    sd = scene3d.scene_data(store, {"mode": "3d", "title": "", "signals": [], "geo": {"objects": [high, low], "base": "offline"}, "scene": {"objects": [high, low]}})
    a, b = sd["objects"]
    assert np.allclose(b["u"], b["g"]) and np.allclose(a["u"] - a["g"], 2.0, atol=0.01)
