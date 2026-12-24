"""3D mesh models: svcore/mesh.py (OBJ / STL, placing, footprint, distance, line of sight), GET /api/mesh, a site file's
models, a place's `model`, the map picture."""
import json
import math
import os
import struct
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from svcore import mesh, places, site  # noqa: E402

CUBE_V = [(x, y, z) for z in (0, 2) for y in (0, 2) for x in (0, 2)]
CUBE_F = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]


def cube_obj(path, scale=1.0, dx=0.0):
    lines = [f"v {x * scale + dx} {y * scale} {z * scale}" for x, y, z in CUBE_V] + [f"f {a + 1} {b + 1} {c + 1}" for a, b, c in CUBE_F]
    path.write_bytes(("\n".join(lines) + "\n").encode())
    return str(path)


def cube_arrays():
    return np.asarray(CUBE_V, dtype=float), np.asarray(CUBE_F)


# ---------------------------------------------------------------------------------------------- reading

def test_obj_polygons_negative_indices_and_slash_forms(tmp_path):
    p = tmp_path / "q.obj"
    p.write_bytes(b"# a comment\nmtllib x.mtl\nv 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nvt 0 0\nvn 0 0 1\n"
                  b"f 1/1/1 2/1/1 3/1/1 4/1/1\nf -4//1 -3//1 -2//1\ng nothing\n")
    v, f = mesh.load(str(p))
    assert v.shape == (4, 3) and f.tolist() == [[0, 1, 2], [0, 2, 3], [0, 1, 2]]


def test_stl_binary_and_ascii_merge_vertices(tmp_path):
    tris = [((0, 0, 0), (1, 0, 0), (0, 1, 0)), ((1, 0, 0), (1, 1, 0), (0, 1, 0))]
    b = bytearray(b"x" * 80 + struct.pack("<I", 2))
    for t in tris:
        b += struct.pack("<3f", 0, 0, 1) + b"".join(struct.pack("<3f", *c) for c in t) + b"\0\0"
    (tmp_path / "b.stl").write_bytes(bytes(b))
    a = "solid s\n" + "".join("facet normal 0 0 1\nouter loop\n" + "".join(f"vertex {c[0]} {c[1]} {c[2]}\n" for c in t) + "endloop\nendfacet\n"
                              for t in tris) + "endsolid s\n"
    (tmp_path / "a.stl").write_bytes(a.encode())
    for name in ("b.stl", "a.stl"):
        v, f = mesh.load(str(tmp_path / name))
        assert len(v) == 4 and len(f) == 2
        assert sorted(map(tuple, v[f[0]].tolist())) == sorted(tris[0])


def test_errors_say_what_to_do(tmp_path):
    with pytest.raises(mesh.MeshError, match="not found"):
        mesh.load(str(tmp_path / "none.obj"))
    (tmp_path / "m.step").write_bytes(b"x")
    with pytest.raises(mesh.MeshError, match="export the CAD model as OBJ, STL or glTF"):
        mesh.load(str(tmp_path / "m.step"))
    (tmp_path / "e.obj").write_bytes(b"v 0 0 0\nv 1 0 0\n")
    with pytest.raises(mesh.MeshError, match="no faces"):
        mesh.load(str(tmp_path / "e.obj"))
    (tmp_path / "big.obj").write_bytes(b"v 0 0 0\nv 1 0 0\nv 0 1 0\n" + b"f 1 2 3\n" * (mesh.MAX_TRIANGLES + 1))
    with pytest.raises(mesh.MeshError, match="simplify.*MeshLab"):
        mesh.load(str(tmp_path / "big.obj"))


# ---------------------------------------------------------------------------------------------- placing

def test_place_heading_scale_and_up():
    v = np.array([[0.0, 1.0, 0.0]])                          # one metre north
    assert np.allclose(mesh.place(v, heading=90), [[1, 0, 0]], atol=1e-9)    # clockwise from above: north turns to east
    assert np.allclose(mesh.place(v, heading=180), [[0, -1, 0]], atol=1e-9)
    assert np.allclose(mesh.place(v, scale=0.001), [[0, 0.001, 0]])
    yup = np.array([[1.0, 2.0, 3.0]])                        # x east, y up, z towards the south
    assert np.allclose(mesh.place(yup, up="y"), [[1, -3, 2]])


# ---------------------------------------------------------------------------------------------- shapes

def _area(ring):
    a = np.asarray(ring)
    return 0.5 * abs(float(np.dot(a[:, 0], np.roll(a[:, 1], -1)) - np.dot(a[:, 1], np.roll(a[:, 0], -1))))


def test_footprint_of_a_cube_and_an_l():
    v, f = cube_arrays()
    rings = mesh.footprint(v, f)
    assert len(rings) == 1 and len(rings[0]) <= 400
    assert _area(rings[0]) == pytest.approx(4.0, rel=0.05)
    # an L of three unit cubes: area 3
    vs, fs = [], []
    for k, (ox, oy) in enumerate([(0, 0), (1, 0), (0, 1)]):
        vs += [(x / 2 + ox, y / 2 + oy, z / 2) for x, y, z in CUBE_V]
        fs += [(a + 8 * k, b + 8 * k, c + 8 * k) for a, b, c in CUBE_F]
    r = mesh.footprint(np.asarray(vs, float), np.asarray(fs))
    assert len(r) == 1 and _area(r[0]) == pytest.approx(3.0, rel=0.06)


def test_footprint_long_thin_ring_is_capped():
    # a 400-sided prism: the outline keeps at most 400 points
    n = 1000
    ang = np.linspace(0, 2 * math.pi, n, endpoint=False)
    v = np.vstack([np.column_stack([50 * np.cos(ang), 50 * np.sin(ang), np.zeros(n)]), [[0, 0, 0]]])
    f = np.array([(i, (i + 1) % n, n) for i in range(n)])
    r = mesh.footprint(v, f)
    assert len(r[0]) <= 400 and _area(r[0]) == pytest.approx(math.pi * 2500, rel=0.03)


def test_distance_to_a_cube_is_to_the_surface():
    v, f = cube_arrays()
    pts = np.array([[1, 1, 5], [5, 1, 1], [1, 1, 1], [4, 4, 4], [1, 1, 2], [-1, 1, 1], [3, 3, 1]], dtype=float)
    d = mesh.distance(v, f, pts)
    assert np.allclose(d, [3, 3, 1, math.sqrt(12), 0, 1, math.sqrt(2)], atol=1e-9)


def test_distance_is_exact_and_fast_on_a_big_mesh():
    import time
    n = 150                                                  # 44,402 triangles, a wavy sheet with two huge triangles' worth of area
    g = np.linspace(0, 50, n)
    X, Y = np.meshgrid(g, g)
    V = np.column_stack([X.ravel(), Y.ravel(), (np.sin(X / 5) * np.cos(Y / 5) * 3).ravel()])
    idx = np.arange(n * n).reshape(n, n)
    a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel()
    F = np.vstack([np.column_stack([a, b, c]), np.column_stack([b, d, c])])
    P = np.random.default_rng(1).random((5000, 3)) * [50, 50, 10] - [0, 0, 3]
    t0 = time.time()
    got = mesh.distance(V, F, P)
    assert time.time() - t0 < 10
    # against a brute force on a few points
    for i in range(0, 5000, 1000):
        dd = np.sqrt(mesh._closest_on_triangles(np.broadcast_to(P[i], (len(F), 3)), V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]))
        assert got[i] == pytest.approx(dd.min(), abs=1e-9)


def test_blocked_line_of_sight():
    v, f = cube_arrays()
    b = np.array([5.0, 1.0, 1.0])
    got = mesh.blocked(v, f, np.array([[-3, 1, 1], [-3, 5, 1], [1, 1, 1], [5, 3, 1]], dtype=float), b)
    assert got.tolist() == [True, False, True, False]
    # a point ON the east face seen from the east is not hidden by its own triangle
    assert mesh.blocked(v, f, np.array([[2.0, 1.0, 1.0]]), np.array([6.0, 1.0, 1.0])).tolist() == [False]
    assert mesh.blocked(v, f, np.array([[6.0, 1.0, 1.0]]), np.array([2.0, 1.0, 1.0])).tolist() == [False]


# ---------------------------------------------------------------------------------------------- the endpoint

def test_endpoint_cube_and_errors(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app, base_url="http://127.0.0.1")
    path = cube_obj(tmp_path / "cube.obj")
    r = c.get("/api/mesh", params={"path": path, "lat": 32.0, "lon": 34.0, "alt": 100, "heading": 90})
    assert r.status_code == 200
    d = r.json()
    assert d["name"] == "cube.obj" and d["triangles"] == 12 and len(d["vertices"]) == 24 and len(d["indices"]) == 36
    assert d["bounds"] == {"min": [0.0, -2.0, 0.0], "max": [2.0, 0.0, 2.0]}     # heading 90: the cube's north side turns east
    assert d["base"] == 100.0 and d["top"] == 102.0
    ring = np.asarray(d["footprint"][0])
    assert ring[:, 0].min() < 32.0 and ring[:, 1].min() >= 34.0 - 1e-6
    assert c.get("/api/mesh", params={"path": str(tmp_path / "x.obj")}).status_code == 400
    (tmp_path / "x.step").write_bytes(b"ISO-10303")
    bad = c.get("/api/mesh", params={"path": str(tmp_path / "x.step")})
    assert bad.status_code == 400 and "OBJ" in bad.json()["detail"]
    assert c.get("/api/mesh", params={"path": path, "scale": 0}).status_code == 400


# ---------------------------------------------------------------------------------------------- site, places, picture

LAT0, LON0 = 32.0, 34.0


def _site_with_model(tmp_path, look=False, **extra):
    cube_obj(tmp_path / "cube.obj")
    doc = {"models": [{"name": "Block", "file": "cube.obj", "lat": LAT0, "lon": LON0, "alt": 10, "look": look, **extra}],
           "points": [{"name": "P", "lat": LAT0 + 4e-5, "lon": LON0, "alt": 11}], "sensor": {"range": 50, "fov": 360}}
    (tmp_path / "site.json").write_text(json.dumps(doc))
    return site.load(str(tmp_path / "site.json"))


def test_site_model_clearance_and_hidden_point(tmp_path):
    s = _site_with_model(tmp_path)
    assert s["models"][0]["file"] == str(tmp_path / "cube.obj") and s["structures"] == []
    # the vehicle hovers 5 m east of the block's east face... the block spans 0..2 m east of the origin
    e = 7.0
    lon = LON0 + math.degrees(e / (site._radii(LAT0)[1] * math.cos(math.radians(LAT0))))
    t = np.arange(3.0)
    r = site.inspect(s, t, [LAT0 + 2e-6] * 3, [lon] * 3, [11.0] * 3)
    assert r["clearance"]["body"] == "Block" and r["clearance"]["d"] == pytest.approx(5.0, abs=0.1)
    assert r["bodies"][0]["name"] == "Block"
    # the point stands 4.4 m north of the origin: from the south side the block hides it (the vehicle is south of the cube)
    lat_s = LAT0 - math.degrees(3.0 / site._radii(LAT0)[0])
    hidden = site.inspect(s, t, [lat_s - 1e-5] * 3, [LON0 + 1e-6] * 3, [11.0] * 3)
    assert hidden["points"][0]["seen"] is False and hidden["points"][0]["why"] == "hidden"
    seen = site.inspect(s, t, [LAT0 + 8e-5] * 3, [LON0 + 1e-6] * 3, [11.0] * 3)
    assert seen["points"][0]["seen"] is True


def test_look_model_is_only_drawn(tmp_path):
    s = _site_with_model(tmp_path, look=True)
    r = site.inspect(s, np.arange(3.0), [LAT0 + 2e-6] * 3, [LON0 + 6e-5] * 3, [11.0] * 3)
    assert r["clearance"] is None and r["bodies"] == []
    assert [p["id"] for p in site.places(s, "k")][0] == "k-m0"


def test_site_errors_name_the_model_and_file(tmp_path):
    (tmp_path / "bad.obj").write_bytes(b"v 0 0 0\n")
    (tmp_path / "site.json").write_text(json.dumps({"models": [{"name": "Hall", "file": "bad.obj", "lat": 1, "lon": 2}]}))
    with pytest.raises(site.SiteError, match=r"Hall.*bad\.obj.*no faces"):
        site.load(str(tmp_path / "site.json"))
    (tmp_path / "site.json").write_text(json.dumps({"models": [{"name": "Hall", "file": "bad.obj", "lat": 1, "lon": 2, "scale": -1}]}))
    with pytest.raises(site.SiteError, match="scale"):
        site.load(str(tmp_path / "site.json"))


def test_places_emits_the_model_and_clean_keeps_or_drops_it(tmp_path):
    s = _site_with_model(tmp_path, heading=30, scale=2, up="y")
    pl = site.places(s, "k")[0]
    assert pl["kind"] == "point" and pl["id"] == "k-m0" and pl["alt"] == 10.0
    assert pl["model"] == {"file": str(tmp_path / "cube.obj"), "heading": 30.0, "scale": 2.0, "up": "y", "site": True}     # judged by its site file
    assert places.clean(pl)["model"] == pl["model"]
    old = places.clean({"name": "x", "kind": "point", "lat": 1, "lon": 2})
    assert "model" not in old
    for bad in ({"file": ""}, {"file": "a.obj", "scale": 0}, {"file": "a.obj", "up": "x"}, {"file": "a.obj", "heading": float("nan")}, "a.obj"):
        assert "model" not in places.clean({"kind": "point", "lat": 1, "lon": 2, "model": bad})
    assert places.clean({"kind": "point", "lat": 1, "lon": 2, "model": {"file": "a.obj"}})["model"] == {"file": "a.obj", "heading": 0.0, "scale": 1.0, "up": "z"}
    from svcore import kml
    assert "<Point>" in kml.place_kml(pl)


def test_map_image_draws_the_model_footprint_and_survives_a_broken_file(tmp_path):
    from app import mapimage
    path = cube_obj(tmp_path / "cube.obj", scale=10.0)
    p = places.clean({"id": "m", "name": "Block", "kind": "point", "lat": LAT0, "lon": LON0, "color": "#8b949e",
                      "model": {"file": path}})
    assert mapimage._model_rings(p)
    p2 = places.clean({"id": "n", "name": "Gone", "kind": "point", "lat": LAT0, "lon": LON0, "model": {"file": str(tmp_path / "no.obj")}})
    assert mapimage._model_rings(p2) == []
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    mapimage._draw_places(ax, [p, p2], 1.0, "#000", "#fff")
    plt.close(fig)


def test_the_bridge_example_model_stays_inside_the_prisms():
    from svcore.example_data import make_bridge_inspection as mb
    doc = mb.site_doc()
    assert doc["models"][0]["look"] is True
    v, f = mb.bridge_mesh()
    assert 1500 < len(f) < 10000
    s = site.clean(doc | {"models": []})
    o, bodies = site._prepare(s)
    lat0, lon0 = mb.latlon(0, 0)
    e0, n0 = site.to_local(lat0, lon0, o)
    a = np.asarray(v)
    d = np.min([site.body_distance(b, a[:, 0] + e0, a[:, 1] + n0, a[:, 2] + mb.GROUND) for b in bodies], axis=0)
    assert d.max() < 0.1                                  # (the example's corners are written on a sphere: 0.2 % of 44 m)


# ---------------------------------------------------------------------------------------------- glTF (IN6)

def _gltf_doc(binary_uri=None):
    """the cube as glTF: its first six triangles one material (red), the rest another (a texture-less green); the node
    moved 10 up (y) and turned 90 degrees about y"""
    v = np.asarray(CUBE_V, dtype=np.float32).tobytes()
    i = np.asarray(CUBE_F, dtype=np.uint16).ravel().tobytes()
    buf = v + i
    half = 6 * 3
    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
           "nodes": [{"children": [1], "translation": [0, 10, 0]}, {"mesh": 0, "rotation": [0, math.sin(math.pi / 4), 0, math.cos(math.pi / 4)]}],
           "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 0},
                                      {"attributes": {"POSITION": 0}, "indices": 2, "material": 1}]}],
           "materials": [{"pbrMetallicRoughness": {"baseColorFactor": [1, 0, 0, 1]}}, {"pbrMetallicRoughness": {"baseColorFactor": [0, 1, 0, 1]}}],
           "buffers": [{"byteLength": len(buf), **({"uri": binary_uri(buf)} if binary_uri else {})}],
           "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(v)}, {"buffer": 0, "byteOffset": len(v), "byteLength": len(i)}],
           "accessors": [{"bufferView": 0, "componentType": 5126, "count": 8, "type": "VEC3"},
                         {"bufferView": 1, "componentType": 5123, "count": half, "type": "SCALAR"},
                         {"bufferView": 1, "byteOffset": half * 2, "componentType": 5123, "count": 36 - half, "type": "SCALAR"}]}
    return doc, buf


def _glb(path):
    doc, buf = _gltf_doc()
    js = json.dumps(doc).encode()
    js += b" " * (-len(js) % 4)
    buf += b"\0" * (-len(buf) % 4)
    body = struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(buf), 0x004E4942) + buf
    path.write_bytes(b"glTF" + struct.pack("<II", 2, 12 + len(body)) + body)
    return str(path)


def test_gltf_binary_and_text_with_their_node_tree_and_colours(tmp_path):
    import base64
    for path in (_glb(tmp_path / "cube.glb"), str(tmp_path / "cube.gltf")):
        if path.endswith(".gltf"):
            doc, _ = _gltf_doc(lambda b: "data:application/octet-stream;base64," + base64.b64encode(b).decode())
            (tmp_path / "cube.gltf").write_text(json.dumps(doc))
        v, f, cols = mesh.load_full(path)
        assert len(f) == 12 and len(v) == 16                 # each primitive its own copy of the vertices
        assert v[:, 1].min() == pytest.approx(10.0) and v[:, 1].max() == pytest.approx(12.0)   # the parent's translation
        assert v[:, 0].min() == pytest.approx(0.0, abs=1e-6) and v[:, 2].max() == pytest.approx(0.0, abs=1e-6)  # turned about y
        assert cols[:6] == ["#ff0000"] * 6 and cols[6:] == ["#00ff00"] * 6


def test_obj_materials_and_the_endpoint_parts(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    (tmp_path / "m.mtl").write_text("newmtl steel\nKd 0.5 0.5 0.5\nnewmtl paint\nKd 1 0.5 0\n")
    lines = [f"v {x} {y} {z}" for x, y, z in CUBE_V] + ["mtllib m.mtl", "usemtl steel"]
    lines += [f"f {a + 1} {b + 1} {c + 1}" for a, b, c in CUBE_F[:4]] + ["usemtl paint"] + [f"f {a + 1} {b + 1} {c + 1}" for a, b, c in CUBE_F[4:]]
    (tmp_path / "c.obj").write_text("\n".join(lines) + "\n")
    _, f, cols = mesh.load_full(str(tmp_path / "c.obj"))
    assert cols.count("#808080") == 4 and cols.count("#ff8000") == 8
    c = TestClient(app, base_url="http://127.0.0.1")
    d = c.get("/api/mesh", params={"path": str(tmp_path / "c.obj")}).json()
    assert [(p["color"], p["count"]) for p in d["parts"]] == [("#808080", 12), ("#ff8000", 24)]
    assert sum(p["count"] for p in d["parts"]) == len(d["indices"])
    g = c.get("/api/mesh", params={"path": _glb(tmp_path / "g.glb"), "up": "y"}).json()
    assert len(g["parts"]) == 2 and g["triangles"] == 12
    assert "parts" not in c.get("/api/mesh", params={"path": cube_obj(tmp_path / "plain.obj")}).json()   # no colours: the place's
