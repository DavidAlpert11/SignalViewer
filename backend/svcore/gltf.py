"""glTF 2.0 models (.gltf with its buffers, or one .glb) read into vertices, triangles and a colour per triangle - for
svcore/mesh.py (IN6). The scene's node tree is applied (matrix or translation / rotation / scale); triangle lists,
strips and fans are read, points and lines left out. A triangle's colour is its material's base colour; a base colour
texture adds its mean colour (with Pillow, which the app has) - the picture itself is not drawn.

The file's own axes are kept (glTF is y up: place it with up "y"). Pure numpy, no app imports."""
from __future__ import annotations

import base64
import io
import json
import os
import struct
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

_TYPES = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
_WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
_NORM = {5120: 127.0, 5121: 255.0, 5122: 32767.0, 5123: 65535.0}
GREY = "#a0a4a8"


class GltfError(ValueError):
    """The glTF file cannot be used - the message says what happened and what to do."""


def _split_glb(raw: bytes) -> Tuple[Dict[str, Any], bytes]:
    if len(raw) < 20 or raw[:4] != b"glTF":
        raise GltfError("the .glb file does not start as a glTF binary - export it again, or as .gltf")
    _, version, _ = struct.unpack_from("<4sII", raw, 0)
    if version != 2:
        raise GltfError(f"the .glb file is glTF {version}; only glTF 2.0 is read - export it again as glTF 2.0")
    off, doc, binary = 12, None, b""
    while off + 8 <= len(raw):
        n, kind = struct.unpack_from("<II", raw, off)
        chunk = raw[off + 8: off + 8 + n]
        if kind == 0x4E4F534A:
            doc = json.loads(chunk.decode("utf-8"))
        elif kind == 0x004E4942:
            binary = chunk
        off += 8 + n
    if doc is None:
        raise GltfError("the .glb file has no JSON part - export it again")
    return doc, binary


def _uri_bytes(uri: str, folder: str) -> bytes:
    if uri.startswith("data:"):
        return base64.b64decode(uri.split(",", 1)[1])
    path = os.path.join(folder, uri.replace("%20", " "))
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except OSError:
        raise GltfError(f"the glTF file's data \"{uri}\" was not found beside it - keep the .bin (and the pictures) with "
                        "the .gltf, or export one .glb") from None


class _Doc:
    def __init__(self, path: str):
        with open(path, "rb") as fh:
            raw = fh.read()
        self.folder = os.path.dirname(os.path.abspath(path))
        if raw[:4] == b"glTF":
            self.j, glb = _split_glb(raw)
        else:
            try:
                self.j, glb = json.loads(raw.decode("utf-8")), b""
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise GltfError("the .gltf file is not JSON - export it again (or as .glb)") from None
        if not str((self.j.get("asset") or {}).get("version", "2")).startswith("2"):
            raise GltfError("only glTF 2.0 is read - export the model again as glTF 2.0")
        self.buffers = [glb if "uri" not in b and k == 0 else _uri_bytes(b["uri"], self.folder)
                        for k, b in enumerate(self.j.get("buffers") or [])]

    def view(self, k: int) -> Tuple[bytes, int]:
        bv = self.j["bufferViews"][k]
        b = self.buffers[bv["buffer"]]
        o = bv.get("byteOffset", 0)
        return b[o: o + bv["byteLength"]], int(bv.get("byteStride") or 0)

    def accessor(self, k: int) -> np.ndarray:
        a = self.j["accessors"][k]
        if a.get("sparse"):
            raise GltfError("the glTF model uses sparse accessors, which are not read - export it again without them")
        dt, w, n = _TYPES[a["componentType"]], _WIDTH[a["type"]], int(a["count"])
        if "bufferView" not in a:
            return np.zeros((n, w))
        data, stride = self.view(a["bufferView"])
        size = np.dtype(dt).itemsize * w
        off = a.get("byteOffset", 0)
        if stride and stride != size:
            rows = np.frombuffer(data, dtype=np.uint8, count=(n - 1) * stride + size, offset=off)
            idx = (np.arange(n)[:, None] * stride + np.arange(size)[None, :]).ravel()
            out = rows[idx].view(dt).reshape(n, w)
        else:
            out = np.frombuffer(data, dtype=dt, count=n * w, offset=off).reshape(n, w)
        if a.get("normalized") and a["componentType"] in _NORM:
            return out.astype(np.float64) / _NORM[a["componentType"]]
        return out.astype(np.float64) if dt == np.float32 else out

    def image_mean(self, k: int) -> Optional[np.ndarray]:
        """the mean colour (0..1 RGB) of texture k's picture, or None"""
        try:
            img = self.j["images"][self.j["textures"][k]["source"]]
            raw = _uri_bytes(img["uri"], self.folder) if "uri" in img else self.view(img["bufferView"])[0]
            from PIL import Image
            with Image.open(io.BytesIO(raw)) as im:
                a = np.asarray(im.convert("RGB").resize((32, 32)), dtype=np.float64) / 255.0
            return a.reshape(-1, 3).mean(axis=0)
        except Exception:
            return None

    def colour(self, mat: Optional[int]) -> str:
        if mat is None:
            return GREY
        pbr = (self.j.get("materials") or [{}])[mat].get("pbrMetallicRoughness") or {}
        c = np.asarray((pbr.get("baseColorFactor") or [1, 1, 1, 1])[:3], dtype=np.float64)
        tex = pbr.get("baseColorTexture")
        if tex is not None:
            m = self.image_mean(int(tex.get("index", 0)))
            if m is not None:
                c = c * m
        # base colours are linear; the screen's are sRGB
        s = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.clip(c, 0, 1), 1 / 2.4) - 0.055)
        r, g, b = (int(round(float(x) * 255)) for x in np.clip(s, 0, 1))
        return f"#{r:02x}{g:02x}{b:02x}"


def _matrix(node: Dict[str, Any]) -> np.ndarray:
    if "matrix" in node:
        return np.asarray(node["matrix"], dtype=np.float64).reshape(4, 4).T          # column-major
    t = np.asarray(node.get("translation") or [0, 0, 0], dtype=np.float64)
    x, y, z, w = (float(v) for v in (node.get("rotation") or [0, 0, 0, 1]))
    r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    s = np.asarray(node.get("scale") or [1, 1, 1], dtype=np.float64)
    m = np.eye(4)
    m[:3, :3] = r * s[None, :]
    m[:3, 3] = t
    return m


def _faces(mode: int, idx: np.ndarray) -> np.ndarray:
    if mode == 4:
        return idx[: len(idx) // 3 * 3].reshape(-1, 3)
    if mode == 5:                                               # a strip: every other triangle turned back
        f = np.stack([idx[:-2], idx[1:-1], idx[2:]], axis=1)
        f[1::2] = f[1::2][:, [1, 0, 2]]
        return f
    if mode == 6:                                               # a fan around the first vertex
        return np.stack([np.full(len(idx) - 2, idx[0]), idx[1:-1], idx[2:]], axis=1)
    return np.zeros((0, 3), dtype=np.int64)


def pieces(path: str) -> List[Dict[str, Any]]:
    """The meshes of a .gltf / .glb file, one entry a primitive: `v` (N, 3) in the file's own axes (the node tree applied), `f`
    (M, 3), `colour` "#rrggbb", `material` (its name) and `nodes`: [(name, matrix)] from its own node up to the root."""
    try:
        d = _Doc(path)
    except (KeyError, IndexError, ValueError, struct.error) as e:
        if isinstance(e, GltfError):
            raise
        raise GltfError(f"the glTF file could not be read ({e}) - export it again (glTF 2.0, .glb)") from None
    j = d.j
    out: List[Dict[str, Any]] = []

    def walk(k: int, parent: np.ndarray, above: List[Tuple[str, np.ndarray]]):
        if len(above) > 64:
            raise GltfError("the glTF model's node tree loops - export it again")
        node = j["nodes"][k]
        m = parent @ _matrix(node)
        chain = [(str(node.get("name") or ""), m), *above]
        if "mesh" in node:
            for prim in j["meshes"][node["mesh"]].get("primitives") or []:
                if "POSITION" not in prim.get("attributes", {}):
                    continue
                p = d.accessor(prim["attributes"]["POSITION"])[:, :3].astype(np.float64)
                idx = d.accessor(prim["indices"]).ravel().astype(np.int64) if "indices" in prim else np.arange(len(p))
                f = _faces(int(prim.get("mode", 4)), idx)
                if not len(f):
                    continue
                mat = prim.get("material")
                out.append({"v": p @ m[:3, :3].T + m[:3, 3], "f": f, "colour": d.colour(mat), "nodes": chain,
                            "material": str(j["materials"][mat].get("name") or "") if mat is not None else ""})
        for c in node.get("children") or []:
            walk(c, m, chain)

    try:
        scenes = j.get("scenes") or [{"nodes": list(range(len(j.get("nodes") or [])))}]
        for k in scenes[int(j.get("scene", 0))].get("nodes") or []:
            walk(k, np.eye(4), [])
    except (KeyError, IndexError, ValueError, struct.error) as e:
        if isinstance(e, GltfError):
            raise
        raise GltfError(f"the glTF file could not be read ({e}) - export it again (glTF 2.0, .glb)") from None
    return out


def read(path: str) -> Tuple[np.ndarray, np.ndarray, List[str]]:
    """(vertices (N, 3), faces (M, 3), a colour "#rrggbb" per face) of a .gltf / .glb file"""
    got = pieces(path)
    if not got:
        return np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64), []
    base = np.cumsum([0] + [len(q["v"]) for q in got])
    return (np.concatenate([q["v"] for q in got]), np.concatenate([q["f"] + b for q, b in zip(got, base)]),
            [q["colour"] for q in got for _ in range(len(q["f"]))])
