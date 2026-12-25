"""A person's own 3D files, made here (never the app's own models): a quadrotor of boxes as an OBJ and as a glTF with its rotors."""
import json
import struct

import numpy as np


def box(at, size):
    """8 points, 12 triangles facing out"""
    v = np.array([[x, y, z] for z in (-.5, .5) for y in (-.5, .5) for x in (-.5, .5)]) * size + at
    f = np.array([[0, 2, 3], [0, 3, 1], [4, 5, 7], [4, 7, 6], [0, 1, 5], [0, 5, 4], [2, 6, 7], [2, 7, 3], [0, 4, 6], [0, 6, 2], [1, 3, 7], [1, 7, 5]])
    return v, f


# (part, colour, middle, size) in millimetres: x forward, y left, z up; 1.2 m long with its nose, 1 m wide, 0.29 m high
BOXES = [("body", "accent", (0, 0, 0), (400, 240, 120)), ("nose", "nose", (450, 0, 0), (500, 60, 60)), ("arm", "dark", (0, 0, 20), (120, 900, 30))] + \
        [(f"rotor_{k}", "dark", (x, y, 105), (200, 100, 10)) for k, (x, y) in zip((1, 2, 3, 4), ((300, -450), (-400, 450), (300, 450), (-400, -450)))] + \
        [("gear", "dark", (0, 0, -120), (200, 200, 120))]


def obj(path):
    lines, n = [f"mtllib {path.stem}.mtl"], 0
    for name, colour, at, size in BOXES:
        v, f = box(at, size)
        lines += [f"o {name}", f"usemtl {colour}"] + ["v %g %g %g" % tuple(p) for p in v] + ["f %d %d %d" % tuple(t + n + 1) for t in f]
        n += 8
    path.write_text("\n".join(lines) + "\n")
    path.with_suffix(".mtl").write_text("newmtl accent\nKd 0.5 0.5 0.5\nnewmtl nose\nKd 0.9 0.1 0.1\nnewmtl dark\nKd 0.15 0.15 0.18\n")
    return path


def glb(path):
    """The same in metres as a glTF by its standard - y up, the front along +z - each rotor a node at its own hinge."""
    turn = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]]) / 1000.0         # x forward, y left, z up -> x left, y up, z forward
    blob, views, acc, nodes, meshes = b"", [], [], [], []
    mats = ["accent", "nose", "dark"]
    for name, colour, at, size in BOXES:
        v, f = box((0, 0, 0) if name.startswith("rotor") else at, size)
        for a, kind, comp in (((v @ turn.T).astype("<f4"), "VEC3", 5126), (f.ravel().astype("<u2"), "SCALAR", 5123)):
            views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": a.nbytes})
            acc.append({"bufferView": len(views) - 1, "componentType": comp, "count": len(a), "type": kind,
                        **({"min": a.min(axis=0).tolist(), "max": a.max(axis=0).tolist()} if kind == "VEC3" else {})})
            blob += a.tobytes() + b"\0" * (-a.nbytes % 4)
        meshes.append({"primitives": [{"attributes": {"POSITION": len(acc) - 2}, "indices": len(acc) - 1, "material": mats.index(colour)}]})
        nodes.append({"name": name, "mesh": len(meshes) - 1, **({"translation": (turn @ np.array(at, dtype=float)).tolist()} if name.startswith("rotor") else {})})
    doc = {"asset": {"version": "2.0"}, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes, "accessors": acc, "bufferViews": views,
           "buffers": [{"byteLength": len(blob)}], "materials": [{"name": m, "pbrMetallicRoughness": {"baseColorFactor": c}}
                                                               for m, c in zip(mats, ([.5, .5, .5, 1], [.8, .01, .01, 1], [.02, .02, .03, 1]))]}
    j = json.dumps(doc).encode()
    j += b" " * (-len(j) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(blob)) + struct.pack("<II", len(j), 0x4E4F534A) + j + struct.pack("<II", len(blob), 0x4E4942) + blob)
    return path


def flight(path, seconds=60):
    """A flight of a square with its attitude and its four motors"""
    t = np.arange(0, seconds, 0.1)
    yaw = np.floor(t / seconds * 4) * 90.0
    e, n = np.cumsum(np.sin(np.radians(yaw)) * 0.8), np.cumsum(np.cos(np.radians(yaw)) * 0.8)
    cols = {"time": t, "gps.lat": 32.7 + n / 111194.9, "gps.lon": 35.1 + e / 111194.9 / np.cos(np.radians(32.7)), "gps.alt": 90 + 15 * np.sin(t / 10),
            "att.roll": 8 * np.sin(t), "att.pitch": -6 + 0 * t, "att.yaw": yaw, **{f"motor_{k}": 0.5 + 0.1 * np.sin(t + k) for k in (1, 2, 3, 4)}}
    path.write_text(",".join(cols) + "\n" + "\n".join(",".join("%.8f" % c[i] for c in cols.values()) for i in range(len(t))) + "\n")
    return path
