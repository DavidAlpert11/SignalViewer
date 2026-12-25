"""A person's own 3D file (OBJ, STL, glTF - read by svcore/mesh.py, as a model placed on the map) as the model of a vehicle that
moves: turned, scaled and written as one .glb with the conventions of the app's own models (tools/make_models.py) - metres, the
nose along +x, y up, a part that moves a node of its own at its hinge, the material "accent" in the object's colour. The app's map
and the report's scene then draw it with the code they draw their own models with.

    the axes     `up` and `heading` as mesh.place takes them: the turn that brings the file's front to the north
    the origin   the file's (0, 0, 0) is the vehicle's position; far outside the model (a part exported from the middle of an
                 assembly) its middle is taken instead (`centred`)
    the parts    a glTF node named as svcore/moving.py names them (rotor_1, aileron_l, wheel_fl...) turns about its own origin
    the colours  the file's own; an "accent" material, or a file with no colours at all, takes the object's
    the size     more than `most` triangles are made fewer by joining the points of small cells: the shape stays whole

Pure numpy, no app imports."""
from __future__ import annotations

import functools
import json
import math
import os
import struct
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from svcore import gltf, mesh

ACCENT = (0.95, 0.42, 0.06)            # tools/model_kit.py, globe3dParts.ts: the map's shader knows the accent by the ratio of its colour
PARTS = ("aileron_l", "aileron_r", "elevator_l", "elevator_r", "rudder", "prop", "rotor_1", "rotor_2", "rotor_3", "rotor_4",
         "wheel_fl", "wheel_fr", "wheel_rl", "wheel_rr")               # the nodes svcore/moving.py turns
MOST_MAP, MOST_PAGE = 120_000, 20_000  # triangles: on the app's map; in a report's page (each one is bytes in the file)
_SMOOTH = math.cos(math.radians(40))   # an edge sharper than this stays an edge


def _pieces(path: str) -> List[Dict[str, Any]]:
    """[{part, hinge (4 x 4, the file's axes; None: none), v, f, colour, accent}] of a model file; MeshError says what is wrong"""
    _v, _f, cols, names = mesh.load_named(path)                        # (its checks: missing, unreadable, empty, too large)
    if path.lower().endswith((".gltf", ".glb")):
        got: List[Dict[str, Any]] = []
        for q in gltf.pieces(path):
            part = next(((n, m) for n, m in q["nodes"] if n in PARTS), None)
            got.append({"part": part[0] if part else "", "hinge": part[1] if part else None, "v": q["v"], "f": q["f"],
                        "colour": q["colour"], "accent": q["material"] == "accent" or cols is None})
        return got
    out: List[Dict[str, Any]] = []
    plain = cols is None and "accent" not in (names or [])
    key = np.asarray([f"{c}|{n}" for c, n in zip(cols or [gltf.GREY] * len(_f), names or [""] * len(_f))])
    for k in np.unique(key):
        colour, name = str(k).split("|", 1)
        f = _f[key == k]
        used, inv = np.unique(f, return_inverse=True)
        out.append({"part": "", "hinge": None, "v": _v[used], "f": inv.reshape(-1, 3), "colour": colour, "accent": name == "accent" or plain})
    return out


def _fewer(pieces: List[Dict[str, Any]], most: int, size: float) -> None:
    """At most `most` triangles: the points of one small cell become one (their mean), the triangles left with no area go. Every
    part of the shape stays - never every k-th triangle, which leaves holes."""
    if sum(len(q["f"]) for q in pieces) <= most:
        return
    def joined(cell: float) -> List[Tuple[np.ndarray, np.ndarray]]:
        out = []
        for q in pieces:
            _, inv = np.unique(np.floor(q["v"] / cell).astype(np.int64), axis=0, return_inverse=True)
            inv = inv.ravel()
            n = np.bincount(inv)
            v = np.column_stack([np.bincount(inv, q["v"][:, k]) / n for k in range(3)])
            f = inv[q["f"]]
            f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
            _, once = np.unique(np.sort(f, axis=1), axis=0, return_index=True)
            out.append((v, f[np.sort(once)]))
        return out
    cell = size / 2000
    got = joined(cell)
    while sum(len(f) for _, f in got) > most:
        cell *= 1.35
        got = joined(cell)
    for q, (v, f) in zip(pieces, got):
        q["v"], q["f"] = v, f


def _corners(v: np.ndarray, f: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """points, normals and triangles for drawing: smooth over a round shape, sharp at an edge"""
    _, first, inv = np.unique(np.round(v, 6), axis=0, return_index=True, return_inverse=True)          # (exporters repeat a point for each face)
    v, f = v[first], inv.ravel()[f]
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])                                      # (its length: the area - a large face weighs more)
    unit = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)
    at, face = f.ravel(), np.repeat(np.arange(len(f)), 3)
    order = np.argsort(at, kind="stable")
    count = np.bincount(at, minlength=len(v))
    start = np.r_[0, np.cumsum(count)]
    normal = n[face].copy()                                            # flat, and then the neighbours that are nearly level with it
    few = count[at] <= 64                                              # (a point of hundreds of triangles is a cap's middle: flat)
    for k in range(int(count[count <= 64].max(initial=0))):
        c = np.flatnonzero(few & (k < count[at]))
        other = face[order[start[at[c]] + k]]
        near = (other != face[c]) & ((unit[face[c]] * unit[other]).sum(1) > _SMOOTH)
        normal[c[near]] += n[other[near]]
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-30)
    normal[~normal.any(axis=1)] = (0.0, 1.0, 0.0)
    key = np.column_stack([at, np.round(normal * 127).astype(np.int64)])
    _, one, tri = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return v[at[one]], normal[one], tri.ravel().reshape(-1, 3)


def _quat(r: np.ndarray) -> List[float]:
    """a rotation matrix as x, y, z, w"""
    w = math.sqrt(max(0.0, 1 + r[0, 0] + r[1, 1] + r[2, 2])) / 2
    x = math.copysign(math.sqrt(max(0.0, 1 + r[0, 0] - r[1, 1] - r[2, 2])) / 2, r[2, 1] - r[1, 2])
    y = math.copysign(math.sqrt(max(0.0, 1 - r[0, 0] + r[1, 1] - r[2, 2])) / 2, r[0, 2] - r[2, 0])
    z = math.copysign(math.sqrt(max(0.0, 1 - r[0, 0] - r[1, 1] + r[2, 2])) / 2, r[1, 0] - r[0, 1])
    k = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    return [x / k, y / k, z / k, w / k]


def _linear(colour: str) -> List[float]:
    c = np.array([int(colour[k:k + 2], 16) / 255 for k in (1, 3, 5)])
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    r = max(float(c[0]), 1e-4)
    if abs(c[1] / r - ACCENT[1] / ACCENT[0]) < 0.05 and abs(c[2] / r - ACCENT[2] / ACCENT[0]) < 0.05:
        c[2] = min(1.0, float(c[2]) + 0.08 * r)                        # the file's own orange is not the accent: a little beside it
    return [round(float(x), 5) for x in c]


@functools.lru_cache(maxsize=16)
def _made(path: str, _mtime: float, heading: float, scale: float, up: str, most: int) -> Dict[str, Any]:
    pieces = _pieces(path)
    turn = mesh.place(np.eye(3), heading, 1.0, up).T                   # the file's axes -> east, north, up
    turn = np.array([turn[1], turn[2], turn[0]])                       # -> the nose (north), up, right (east)
    lo = np.min([q["v"].min(axis=0) for q in pieces], axis=0)
    hi = np.max([q["v"].max(axis=0) for q in pieces], axis=0)
    centred = bool(((lo - 0.1 * (hi - lo) > 0) | (hi + 0.1 * (hi - lo) < 0)).any())
    shift = (lo + hi) / 2 if centred else np.zeros(3)
    for q in pieces:
        q["v"] = (q["v"] - shift) @ turn.T * scale
    a = np.concatenate([q["v"] for q in pieces])
    size = a.max(axis=0) - a.min(axis=0)
    n = sum(len(q["f"]) for q in pieces)
    _fewer(pieces, most, float(size.max()) or 1.0)
    # a node for each part that moves, at its hinge; a primitive for each colour of it
    nodes: Dict[str, Dict[str, Any]] = {}
    for q in pieces:
        if not len(q["f"]):
            continue
        nd = nodes.setdefault(q["part"] or "base", {"at": np.zeros(3), "r": np.eye(3), "by": {}})
        if q["hinge"] is not None and not nd["by"]:
            r = q["hinge"][:3, :3] / np.maximum(np.linalg.norm(q["hinge"][:3, :3], axis=0), 1e-12)
            if np.linalg.det(r) < 0:                                   # a mirrored copy of the other side's: its own axis back
                r = max((r * np.where(np.arange(3) == k, -1.0, 1.0) for k in range(3)), key=np.trace)
            nd["at"], nd["r"] = turn @ (q["hinge"][:3, 3] - shift) * scale, turn @ r @ turn.T           # not turned in the file: along the vehicle's own axes
        nd["by"].setdefault((q["colour"], q["accent"]), []).append(q)
    views: List[Dict[str, Any]] = []
    accessors: List[Dict[str, Any]] = []
    materials: List[Dict[str, Any]] = []
    blob = bytearray()

    def put(x: np.ndarray, kind: str, comp: int, target: int, box: bool = False) -> int:
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": x.nbytes, "target": target})
        blob.extend(x.tobytes())
        blob.extend(b"\0" * (-len(blob) % 4))
        accessors.append({"bufferView": len(views) - 1, "componentType": comp, "count": len(x), "type": kind,
                          **({"min": [float(v) for v in x.min(axis=0)], "max": [float(v) for v in x.max(axis=0)]} if box else {})})
        return len(accessors) - 1
    meshes: List[Dict[str, Any]] = []
    out_nodes: List[Dict[str, Any]] = []
    seen: Dict[str, int] = {}
    for name, nd in nodes.items():
        prims = []
        for (colour, accent), qs in nd["by"].items():
            base = np.cumsum([0] + [len(q["v"]) for q in qs])
            v, nn, f = _corners(np.concatenate([(q["v"] - nd["at"]) @ nd["r"] for q in qs]), np.concatenate([q["f"] + b for q, b in zip(qs, base)]))
            key = "accent" if accent else colour
            if key not in seen:
                seen[key] = len(materials)
                materials.append({"name": "accent" if accent else colour, "doubleSided": True, "pbrMetallicRoughness": {
                    "baseColorFactor": [*(ACCENT if accent else _linear(colour)), 1.0], "metallicFactor": 0.1, "roughnessFactor": 0.6}})
            small = len(v) < 65535
            prims.append({"material": seen[key], "attributes": {"POSITION": put(v.astype("<f4"), "VEC3", 5126, 34962, True), "NORMAL": put(nn.astype("<f4"), "VEC3", 5126, 34962)},
                          "indices": put(f.ravel().astype("<u2" if small else "<u4"), "SCALAR", 5123 if small else 5125, 34963)})
        meshes.append({"primitives": prims})
        out_nodes.append({"name": name, "mesh": len(meshes) - 1, "translation": [float(x) for x in nd["at"]], "rotation": _quat(nd["r"])})
    doc = {"asset": {"version": "2.0", "generator": "Signal Viewer"}, "scene": 0, "scenes": [{"nodes": list(range(len(out_nodes)))}], "nodes": out_nodes,
           "meshes": meshes, "materials": materials, "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    j = json.dumps(doc, separators=(",", ":")).encode()
    j += b" " * (-len(j) % 4)
    glb = struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(blob)) + struct.pack("<II", len(j), 0x4E4F534A) + j + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob)
    return {"glb": glb, "size": [round(float(size[k]), 4) for k in (0, 2, 1)], "triangles": n, "drawn": sum(len(q["f"]) for q in pieces),
            "parts": [p for p in PARTS if p in nodes], "accent": "accent" in seen, "centred": centred}


def made(model: Dict[str, Any], folders: Tuple[Optional[str], ...] = (), most: int = MOST_MAP) -> Dict[str, Any]:
    """{glb (bytes), size [length, width, height] in metres, triangles (the file's), drawn, parts (the ones that can turn),
    accent (something takes the object's colour), centred} of {file, heading, scale, up}; MeshError says what is wrong."""
    path = mesh.find_file(str(model.get("file") or ""), folders)
    heading, scale, up = float(model.get("heading") or 0.0), float(model.get("scale") or 1.0), str(model.get("up") or mesh.default_up(path))
    if not (math.isfinite(scale) and scale > 0 and math.isfinite(heading) and up in ("z", "y")):
        raise mesh.MeshError("the model's scale must be above 0, its heading a number and its up axis \"z\" or \"y\"")
    if not os.path.isfile(path):
        raise mesh.MeshError(f"the vehicle's 3D file {path or '(none)'} was not found, nor beside the recording - put it back, or choose it again in the object's window")
    return _made(path, os.path.getmtime(path), heading, scale, up, most)
