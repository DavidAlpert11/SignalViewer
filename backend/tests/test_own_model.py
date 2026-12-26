"""A person's own 3D file as the model of a vehicle that moves (svcore/vehicle_model.py): its size, its front, its parts, its
colours; found again beside the recording and the session; the report's scene and the automatic report draw it too."""
import json
import os
import shutil
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402

import own_model_files as mine  # noqa: E402
from app import scene3d, sites  # noqa: E402
from app.main import app  # noqa: E402
from app.store import store  # noqa: E402
from svcore import mesh, vehicle_model as vm  # noqa: E402

client = TestClient(app)
OBJ = {"heading": 270, "scale": 0.001, "up": "z"}         # x forward, millimetres
GLB = {"heading": 180, "scale": 1, "up": "y"}             # glTF's own: z forward, metres


@pytest.fixture()
def quad(tmp_path):
    return {"obj": {"file": str(mine.obj(tmp_path / "quad.obj")), **OBJ}, "glb": {"file": str(mine.glb(tmp_path / "quad.glb")), **GLB}}


@pytest.fixture()
def flown(tmp_path):
    rid = store.open_file(str(mine.flight(tmp_path / "square.csv"))).id
    yield rid
    store.drawn = []
    store.remove(rid)


def shape(m, **kw):
    """(points of the whole model: nose, up, right; its parts by node)"""
    q = scene3d._unpacked(vm.made(m, **kw)["glb"])
    t, cols = scene3d._triangles(q)
    return t, cols, q["parts"]


@pytest.mark.parametrize("kind", ["obj", "glb"])
def test_its_size_and_its_front_are_as_said(quad, kind):
    got = vm.made(quad[kind])
    assert got["size"] == pytest.approx([1.2, 1.0, 0.29], abs=2e-3) and got["triangles"] == 96 and got["accent"] and not got["centred"]
    t, cols, _ = shape(quad[kind])
    red = t[[c is not None and int(c[1:3], 16) > 150 for c in cols]]
    assert red[..., 0].min() == pytest.approx(0.2, abs=1e-3) and red[..., 0].max() == pytest.approx(0.7, abs=1e-3)      # the nose is in front
    assert t[..., 1].max() == pytest.approx(0.11, abs=1e-3) and t[..., 1].min() == pytest.approx(-0.18, abs=1e-3)       # up is up
    assert cols.count(None) == 12                                                    # the body alone takes the object's colour


def test_a_rotor_named_in_the_file_is_a_node_at_its_hinge(quad):
    assert vm.made(quad["obj"])["parts"] == [] and vm.made(quad["glb"])["parts"] == ["rotor_1", "rotor_2", "rotor_3", "rotor_4"]
    r1 = next(p for p in shape(quad["glb"])[2] if p["node"] == "rotor_1")
    assert r1["at"] == pytest.approx([0.3, 0.105, 0.45], abs=1e-6)                      # front right
    assert np.abs(r1["q"][:3]).max() < 1e-9                                             # its axes are the vehicle's, whichever way the file faces


def test_a_file_with_no_colours_takes_the_objects_and_one_far_from_zero_is_centred(tmp_path):
    v, f = mine.box((5000, 0, 0), (2, 1, 1))
    p = tmp_path / "far.stl"
    p.write_text("solid a\n" + "".join("facet normal 0 0 0\nouter loop\n" + "".join("vertex %g %g %g\n" % tuple(v[i]) for i in t) + "endloop\nendfacet\n" for t in f) + "endsolid a\n")
    m = {"file": str(p), "heading": 270, "scale": 1, "up": "z"}
    t, cols, _ = shape(m)
    assert vm.made(m)["centred"] and set(cols) == {None} and np.abs(t).max() == pytest.approx(1, abs=1e-3)


def test_a_fine_model_is_made_lighter_with_no_holes(tmp_path):
    k = 160
    a, b = np.meshgrid(np.linspace(0, 2 * np.pi, k, endpoint=False), np.linspace(-1, 1, k), indexing="ij")
    v = np.column_stack([(np.cos(a) * np.sqrt(1 - b ** 2)).ravel(), (np.sin(a) * np.sqrt(1 - b ** 2)).ravel(), b.ravel()])
    q = [(i * k + j, (i + 1) % k * k + j, (i + 1) % k * k + j + 1, i * k + j + 1) for i in range(k) for j in range(k - 1)]
    p = tmp_path / "ball.obj"
    p.write_text("\n".join(["v %.6f %.6f %.6f" % tuple(x) for x in v] + ["f %d %d %d %d" % tuple(x + 1 for x in r) for r in q]))
    m = {"file": str(p), "heading": 0, "scale": 1, "up": "z"}
    got = vm.made(m, most=5000)
    assert got["triangles"] == 2 * len(q) and 1500 < got["drawn"] <= 5000
    t = shape(m, most=5000)[0]
    area = 0.5 * np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum()
    assert area == pytest.approx(4 * np.pi, rel=0.05)                                  # the whole ball, not every k-th triangle


def test_the_app_gets_it_as_a_glb_and_a_reason_when_it_cannot(quad, flown, tmp_path):
    r = client.get("/api/mesh/vehicle.glb", params={**{("path" if k == "file" else k): v for k, v in quad["glb"].items()}})
    assert r.status_code == 200 and r.content[:4] == b"glTF"
    info = client.get("/api/mesh/vehicle", params={"path": quad["glb"]["file"], "heading": 180, "scale": 1, "up": "y"}).json()
    assert info["size"] == pytest.approx([1.2, 1.0, 0.29], abs=2e-3) and info["parts"][0] == "rotor_1" and "glb" not in info
    # the folder was copied: the path is another computer's, the file is beside the recording
    r = client.get("/api/mesh/vehicle", params={"path": "D:\\models\\quad.obj", "heading": 270, "scale": 0.001, "up": "z", "run": flown})
    assert r.status_code == 200
    r = client.get("/api/mesh/vehicle", params={"path": "/gone/other.obj", "run": flown})
    assert r.status_code == 400 and "other.obj" in r.json()["detail"] and "not found" in r.json()["detail"]
    assert client.get("/api/mesh/vehicle", params={"path": quad["obj"]["file"], "scale": 0}).status_code in (200, 400)


def objects(rid, **more):
    return [{"name": "Quad", "color": "#2266cc", "kind": "drone", "kindSet": True, "run": rid, "lat": f"{rid}/gps.lat", "lon": f"{rid}/gps.lon", "alt": f"{rid}/gps.alt",
             **{k: f"{rid}/att.{k}" for k in ("roll", "pitch", "yaw")}, **more}]


def test_a_small_angle_in_degrees_is_not_turned_as_radians(flown):
    """A roll of +-8 degrees beside a pitch of -6 all the way: in degrees both (-6 radians would be drawn as 0.28)"""
    o = scene3d.scene_data(store, {"mode": "3d", "scene": {"objects": objects(flown)}})["objects"][0]
    assert np.allclose(o["pitch"], -6, atol=1e-4) and 7.9 < np.max(o["roll"]) < 8.1


def test_the_reports_scene_draws_it_with_its_rotors_turning(quad, flown):
    def page(m):
        sd = scene3d.scene_data(store, {"mode": "3d", "title": "", "scene": {"objects": objects(flown, model=m)}, "geo": {"cursor": 30.0}})
        html = scene3d.build_html(sd, "light", "en", b"")
        d = json.JSONDecoder().raw_decode(html[html.index("const D = ") + 10:])[0] if "const D = " in html else None
        return sd, html, d
    sd, html, d = page(quad["glb"])
    o = d["objects"][0]
    assert o["model"] in d["models"] and "reach" not in o and [q["node"] for q in o["moving"]] == ["rotor_1", "rotor_2", "rotor_3", "rotor_4"]
    assert "drone" not in d["models"] and "from a file" in html                          # nothing of the built-in one in the page
    assert not page(quad["obj"])[2]["objects"][0].get("moving")                          # no named nodes: it flies whole
    still, plain = (scene3d.render(page(m)[0], "png", size=(4.0, 3.0)) for m in (quad["glb"], None))
    assert still[:4] == b"\x89PNG" and still != plain
    gone = page({"file": "/gone/another.obj"})[2]                                            # the built-in kind instead
    assert "model" not in gone["objects"][0] and list(gone["models"]) == ["drone"]


def test_the_automatic_report_draws_what_was_chosen_on_the_map(quad, flown):
    from app.reportparts import Part, trajectory
    def kinds():
        p = Part(store, [], {}, "en")
        trajectory(p, [flown], "", {})
        return {(o["kind"], (o.get("model") or {}).get("file")) for i in p.items for q in i["plots"] if q["mode"] == "3d" for o in q["geo"]["objects"]}
    assert kinds() == {("aircraft", None)}                                                   # by its names
    assert client.put("/api/objects/drawn", json={"objects": [{"run": flown, "lat": f"{flown}/gps.lat", "kind": "ship"}]}).json() == {"objects": 1}
    assert kinds() == {("ship", None)}
    client.put("/api/objects/drawn", json={"objects": [{"run": flown, "lat": f"{flown}/gps.lat", "kind": "drone", "model": quad["obj"]}]})
    assert kinds() == {("drone", quad["obj"]["file"])}
    # an object of a template or of the Python API, whose kind nobody chose: the same rule
    ob = scene3d.scene_data(store, {"mode": "3d", "scene": {"objects": [{**objects(flown)[0], "kind": "aircraft", "kindSet": None}]}})["objects"][0]
    assert ob["kind"] == "drone" and ob["own_model"]
    client.put("/api/objects/drawn", json={"objects": []})
    assert kinds() == {("aircraft", None)} and "model" not in sites.vehicle_drawn(store, flown)


def test_a_session_finds_its_models_again_beside_it(quad, tmp_path):
    a = tmp_path / "work"
    (a / "cad").mkdir(parents=True)
    f = shutil.copy(quad["obj"]["file"], a / "cad" / "quad.obj")
    state = {"runs": [], "ws": {"tabs": [{"plots": [{"objects": [{"id": "o", "model": {**OBJ, "file": str(f)}}, {"id": "p"}]}, {}]}],
                                "places": [{"id": "x", "model": {"file": str(f)}}, {"id": "y"}]}}
    p = client.post("/api/session/save", json={"path": str(a / "s.svsession"), "state": state}).json()["path"]
    b = tmp_path / "copied"
    shutil.move(a, b)
    ws = client.post("/api/session/load", json={"path": str(b / os.path.basename(p))}).json()["state"]["ws"]
    want = os.path.abspath(b / "cad" / "quad.obj")
    assert ws["tabs"][0]["plots"][0]["objects"][0]["model"]["file"] == want and ws["places"][0]["model"]["file"] == want
    assert mesh.find_file("/x/quad.obj", (None, str(b / "cad"))) == str(b / "cad" / "quad.obj")


def test_a_building_on_a_point_that_does_not_move_is_at_its_true_size_in_the_report(tmp_path, monkeypatch, flown):
    """The app's rule (sceneSize.ts standsStill): his 20 m hangar was as large as a hill in the report too"""
    f = tmp_path / "hangar.obj"
    f.write_text("".join("v %g %g %g\n" % (x, y, z) for z in (0, 8) for y in (-6, 6) for x in (-10, 10))
                 + "f 1 2 4 3\nf 5 6 8 7\nf 1 2 6 5\nf 3 4 8 7\nf 1 3 7 5\nf 2 4 8 6\n")
    csv = tmp_path / "site.csv"
    csv.write_text("time,hangar.lat,hangar.lon,hangar.alt\n" + "".join(f"{t},32.7,35.1,50\n" for t in range(60)))
    rid = store.open_file(str(csv)).id
    own = {"file": str(f), "scale": 1, "heading": 270, "up": "z"}
    hangar = {"name": "hangar", "color": "#aa7722", "kind": "uav", "kindSet": True, "run": rid, **{k: f"{rid}/hangar.{k}" for k in ("lat", "lon", "alt")}, "model": own}
    sd = scene3d.scene_data(store, {"mode": "3d", "scene": {"objects": [*objects(flown, model=own), hangar]}})
    assert [o["still"] for o in sd["objects"]] == [False, True]                              # the same file on what flies: seen from far
    least = []
    monkeypatch.setattr(scene3d, "_draw_own", lambda ax, o, a, z, m: least.append((o["name"], m > 0)))
    scene3d.render(sd, "png", size=(4.0, 3.0))
    assert least == [("Quad", True), ("hangar", False)]
    html = scene3d.build_html(sd, "light", "en", b"")
    if "const D = " in html:
        d = json.JSONDecoder().raw_decode(html[html.index("const D = ") + 10:])[0]
        assert [o.get("still", False) for o in d["objects"]] == [False, True]
