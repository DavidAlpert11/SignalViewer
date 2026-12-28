"""A recording in local metres that nothing places is on no map: not at sea, not over "coarse heights", in no country's credits."""
import os
import sys
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import scene3d  # noqa: E402


class _Store:
    def __init__(self, ref=0.0, run="derived"):
        self.t = np.arange(0.0, 100.0)
        self.d = {"lat": ref + self.t * 5e-4, "lon": ref + self.t * 1e-4, "alt": 40 + self.t * 10}
        self.run = run
        self.derived = {k: SimpleNamespace(params={"ref_lat": ref, "ref_lon": ref, "ref_alt": 0.0}) for k in self.d}

    def signal(self, sid):
        return self.t, self.d[sid.split("/")[-1]]

    def labels(self, sid):
        return None

    def get(self, rid):
        raise KeyError(rid)


def _sd(st, **geo):
    o = {"name": "Shot", "kind": "missile", "color": "#1F6FC5", **{k: f"{st.run}/{k}" for k in ("lat", "lon", "alt")}}
    return scene3d.scene_data(st, {"title": "", "geo": {"objects": [o], "base": "offline", **geo}, "scene": {"objects": [o]}})


def test_no_place_no_sea_no_terrain_no_credits():
    for sd in (_sd(_Store()), _sd(_Store(), ground="grid"), _sd(_Store(run="r"), ground="grid")):
        assert sd["base"] == "grid:500" and sd["step"] is None and not np.any(sd["heights"]) and not np.any(sd["far"]["heights"])
        for lang, said in (("en", "Its place is not known: a plain ground, a square is 500 m"), ("he", "המקום לא ידוע")):
            page = scene3d.build_html(sd, lang=lang, fallback_png=b"x")
            data = page[page.index("const D ="):page.index("const D =") + 4_000_000]
            assert '"coarse":false' in data and "Terrain Tiles" not in page and "Natural Earth" not in page
            assert said in page or said.encode("unicode_escape").decode() in page
    img, used = scene3d._ground_image(sd["bounds"], sd["base"], False)
    assert used == {"grid"} and img.min() > 80 and np.ptp(img.astype(int).mean(axis=2)) > 30       # paper and lines, no blue
    assert np.abs(img[..., 2].astype(int) - img[..., 0]).max() < 40
    assert len(scene3d.render(sd)) > 10_000


def test_a_placed_one_is_on_its_map():
    assert _sd(_Store(ref=32.0))["base"] == "offline" and _sd(_Store(run="r"))["base"] == "offline"


def test_a_target_is_no_missile():
    from app.sites import is_target
    assert all(is_target(n) for n in ("Target", "tgt", "Target.ned", "simTarget", "מטרה"))
    assert not any(is_target(n) for n in ("Physics", "Targeted pod", "SIM", ""))
    # a car or a boat by its name - the same names as frontend/src/movingParts.test.ts
    from app.sites import named_kind
    assert {named_kind(n) for n in ("car1", "Car.ned", "simTruck", "lead_car", "הרכב", "UGV 2")} == {"vehicle"} and {named_kind(n) for n in ("Boat", "usv1", "ספינה 3")} == {"ship"}
    assert {named_kind(n) for n in ("cargo", "carrier", "rover", "GPS[0]", "Oscar", "מרכבה", "")} == {None}


def test_the_miss_is_marked_where_the_vehicle_was():
    from app.departure_marks import MISSED, place
    tr = {"t": np.array([0.0, 10.0]), "lat": np.array([0.0, 1.0]), "lon": np.array([0.0, 2.0]), "alt": np.array([0.0, 100.0])}
    m = place({"id": "target:Target", "n": 1, "kind": "aim", "at": 5.0, "what": "Target missed", "head": "Target was missed by 86.8 m"}, tr)
    assert m["target"] and not m["aim"] and m["color"] == MISSED and (m["lat"], m["lon"], m["alt"]) == (0.5, 1.0, 50.0)
    w = place({"id": "wp:3", "n": 1, "kind": "aim", "at": 5.0, "what": "", "head": "", "lat": 7.0, "lon": 8.0, "alt": None}, tr)
    assert w["aim"] and not w["target"] and (w["lat"], w["lon"]) == (7.0, 8.0)


def test_a_target_the_vehicle_follows_is_its_setpoint():
    t = np.arange(0.0, 10.0)
    fly = {"kind": "drone", "reach": 0.4, "t": t, "lat": 32 + t * 1e-5, "lon": 35 + t * 0, "alt": 50 + t}
    near = {**fly, "kind": "target", "reach": None, "alt": fly["alt"] + 2}
    away = {**near, "lat": fly["lat"] + 0.01}
    scene3d._setpoints([fly, near, away])
    assert near["kind"] == "drone" and near["reach"] == 0.4 and away["kind"] == "target"


def test_the_size_rule_is_the_maps():
    from svcore.scenesize import drawn_px, is_larger
    assert [drawn_px(109, 3, g) for g in (float("inf"), 400, 5, 1)] == [109, 109, 14, 109] and round(drawn_px(109, 3, 100), 6) == 70 and drawn_px(109, 150, 20) == 150
    assert is_larger(109, 3) and not is_larger(150, 150)


def test_half_of_each_model_is_the_models():
    import base64
    for kind, half in scene3d.HALF.items():
        far = 0.0
        for p in scene3d.model(kind)["parts"]:
            v = np.frombuffer(base64.b64decode(p["p"]), dtype=np.int16).reshape(-1, 3) * p["k"] + np.array(p.get("at") or [0, 0, 0])
            far = max(far, float(np.linalg.norm(v, axis=1).max()))
        assert abs(far - half) < 0.02 * half, (kind, far)


def test_the_still_picture_says_that_its_vehicles_are_not_to_scale(monkeypatch):
    from matplotlib.figure import Figure
    said = []
    was = Figure.text
    monkeypatch.setattr(Figure, "text", lambda self, x, y, s, *a, **k: (said.append(s), was(self, x, y, s, *a, **k))[1])
    sd = _sd(_Store())
    scene3d.render(sd, "png", "light", 0.7)
    assert "Vehicles not to scale" in said
    said.clear()
    monkeypatch.setitem(scene3d.HALF, "missile", 1e6)          # as large as its dot: nothing to say
    monkeypatch.setattr(scene3d, "reach_of", lambda own, size, stated=None: own)
    scene3d.render(sd, "png", "light", 0.7)
    assert not any("scale" in s for s in said)


def test_an_export_says_that_the_place_is_not_the_flights(tmp_path, monkeypatch):
    """A file for Tacview or Google Earth put a shot in the sea off Africa, and said nothing."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store
    from svcore.csv_loader import load_csv
    f = tmp_path / "shot.csv"
    f.write_text("t,x,y,z\n" + "".join(f"{k / 10},{k * 30},{k * 5},{-k * 10}\n" for k in range(200)), encoding="utf-8")
    run = store.add_pushed("shot", load_csv(str(f), [str(f)]))[0]
    c = TestClient(app)

    def lla(lat0, lon0):
        got = {}
        for axis, k in enumerate(("lat", "lon", "alt")):
            r = c.post("/api/derived", json={"op": "frame", "sources": [f"{run.id}/{v}" for v in "xyz"], "name": f"shot_{lat0}_{k}",
                                             "params": {"qty": "position", "src": "ned", "dst": "lla", "ref": "manual", "ref_lat": lat0, "ref_lon": lon0, "ref_alt": 0, "axis": axis}})
            assert r.status_code == 200, r.text
            got[k] = r.json()["id"]
        return {"name": "Shot", "kind": "missile", "color": "#1F6FC5", **got}
    for obj, told in ((lla(0, 0), True), (lla(47.4, 9.6), False)):
        for route, name in (("acmi", "a.acmi"), ("kml", "a.kml")):
            path = tmp_path / name
            r = c.post(f"/api/export/{route}", json={"path": str(path), "title": "Shot", "objects": [obj], "rate": 10})
            assert r.status_code == 200 and r.json()["placeless"] is told, r.text
            text = path.read_text(encoding="utf-8-sig")
            assert ("The place of this recording is not known" in text.replace("\\", "")) is told and ("place not known, drawn from 0" in text.replace("\\", "")) is told
        folder = tmp_path / f"csv{told}"
        folder.mkdir()
        r = c.post("/api/export/tacview_csv", json={"path": str(folder), "title": "Shot", "objects": [obj], "rate": 10})
        assert r.status_code == 200 and all(("place not known" in os.path.basename(p)) is told for p in r.json()["files"]), r.text
    store.remove(run.id)
