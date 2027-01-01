"""3D mesh models (an OBJ, STL or glTF file) placed on a map by an origin - a bridge, a mast, a hangar from a CAD tool.

    load        a file -> vertices (N, 3) and triangles (M, 3); Wavefront OBJ (`v`, `f` in every form, polygons
                fan-triangulated), STL (binary and ASCII, vertices merged) and glTF 2.0 (.gltf / .glb: svcore/gltf.py)
    colours     a colour per triangle where the file has them: OBJ materials (.mtl `Kd`), glTF base colours (IN6);
                a texture adds its mean colour
    place       the file's axes -> local east / north / up metres about the origin. The file is z up (up="z": x east,
                y north) or y up (up="y": x east, y up, -z north - the usual export of a game / glTF-style tool, the
                right-handed turn of y to z); then `scale` (the file's unit -> metres) and `heading` (degrees,
                clockwise seen from above, 90 turns north to east)
    distance    exact metres from points to the surface (point to triangle, not to a vertex)
    blocked     whether the straight line from a point to another crosses the surface

Pure numpy / scipy, no app imports."""
from __future__ import annotations

import glob
import math
import os
import re
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.recent import Recent

MAX_TRIANGLES = 400_000


class MeshError(ValueError):
    """The model file cannot be used - the message says what happened and what to do."""


# ------------------------------------------------------------------------------------------------ reading

def _merge(tri_vertices: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """(M, 3, 3) corner coordinates -> shared vertices and faces (STL repeats every corner)"""
    flat = tri_vertices.reshape(-1, 3)
    uniq, inv = np.unique(flat, axis=0, return_inverse=True)
    return uniq.astype(np.float64), inv.reshape(-1, 3).astype(np.int64)


def _read_obj_full(text: str) -> Tuple[np.ndarray, np.ndarray, List[str], List[str]]:
    """vertices, faces, the material of each face ("" none) and the material libraries named (`mtllib`)"""
    verts: List[List[float]] = []
    faces: List[Tuple[int, int, int]] = []
    mats: List[str] = []
    libs: List[str] = []
    cur = ""
    for line in text.splitlines():
        if line.startswith("v "):
            f = line.split()
            if len(f) >= 4:
                try:
                    verts.append([float(f[1]), float(f[2]), float(f[3])])
                except ValueError:
                    raise MeshError(f"the OBJ file has a vertex line that is not numbers: \"{line[:60]}\" - fix or delete that line") from None
        elif line.startswith("f "):
            idx = []
            for tok in line.split()[1:]:
                try:
                    i = int(tok.split("/")[0])
                except ValueError:
                    raise MeshError(f"the OBJ file has a face line that is not indices: \"{line[:60]}\" - fix or delete that line") from None
                idx.append(i - 1 if i > 0 else len(verts) + i)         # negative: counted back from the last vertex so far
            for k in range(1, len(idx) - 1):
                faces.append((idx[0], idx[k], idx[k + 1]))
                mats.append(cur)
        elif line.startswith("usemtl"):
            cur = line[6:].strip()
        elif line.startswith("mtllib"):
            libs += line[6:].split()
    va = np.asarray(verts, dtype=np.float64).reshape(-1, 3)
    fa = np.asarray(faces, dtype=np.int64).reshape(-1, 3)
    if len(fa) and (fa.min() < 0 or fa.max() >= len(va)):
        raise MeshError("the OBJ file has a face that points at a vertex that does not exist - re-export the model from the CAD tool")
    return va, fa, mats, libs


def _hex(c) -> str:
    r, g, b = (int(round(min(1.0, max(0.0, float(x))) * 255)) for x in c[:3])
    return f"#{r:02x}{g:02x}{b:02x}"


def _mtl_colours(folder: str, libs: List[str]) -> Dict[str, str]:
    """material -> colour from the .mtl files beside an OBJ: `Kd` (sRGB, as the tools write it), times a `map_Kd`
    picture's mean colour when there is one"""
    out: Dict[str, str] = {}
    for lib in libs:
        try:
            with open(os.path.join(folder, lib), encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError:
            continue
        name, kd, tex = "", [0.8, 0.8, 0.8], ""

        def put():
            if name:
                c = np.asarray(kd, dtype=np.float64)
                if tex:
                    try:
                        from PIL import Image
                        with Image.open(os.path.join(folder, tex)) as im:
                            c = c * (np.asarray(im.convert("RGB").resize((32, 32)), dtype=np.float64) / 255.0).reshape(-1, 3).mean(axis=0)
                    except Exception:
                        pass
                out[name] = _hex(c)
        for line in text.splitlines():
            t = line.strip().split()
            if not t:
                continue
            if t[0] == "newmtl":
                put()
                name, kd, tex = " ".join(t[1:]), [0.8, 0.8, 0.8], ""
            elif t[0] == "Kd" and len(t) >= 4:
                try:
                    kd = [float(x) for x in t[1:4]]
                except ValueError:
                    pass
            elif t[0] == "map_Kd" and len(t) >= 2:
                tex = t[-1]
        put()
    return out


def _read_stl(raw: bytes) -> Tuple[np.ndarray, np.ndarray]:
    n = int.from_bytes(raw[80:84], "little") if len(raw) >= 84 else 0
    if len(raw) >= 84 and len(raw) == 84 + 50 * n:                      # binary: 80 header, count, 50 bytes a triangle
        rec = np.frombuffer(raw, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), count=n, offset=84)
        return _merge(np.asarray(rec["v"], dtype=np.float32).astype(np.float64)) if n else (np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64))
    nums = re.findall(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)", raw)
    if not nums:
        return np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64)
    try:
        a = np.asarray([[float(x) for x in t] for t in nums], dtype=np.float64)
    except ValueError:
        raise MeshError("the STL file has a vertex that is not numbers - re-export the model from the CAD tool") from None
    return _merge(a[: len(a) // 3 * 3].reshape(-1, 3, 3))


MODEL_EXTS = (".obj", ".stl", ".gltf", ".glb")


def default_up(path: str) -> str:
    """the up axis a model file is placed with when none is given: glTF is y up by its standard, OBJ / STL z up"""
    return "y" if path.lower().endswith((".gltf", ".glb")) else "z"


def find_file(path: str, folders: Sequence[Optional[str]]) -> str:
    """A model's file: at its path, else by its name in one of the folders (a session's, a recording's - a folder copied whole
    to another computer); not found, the path as it was."""
    if path and not os.path.isfile(path):
        name = path.replace("\\", "/").rsplit("/", 1)[-1]
        for d in folders:
            if d and name and os.path.isfile(os.path.join(d, name)):
                return os.path.join(d, name)
    return path


def load(path: str) -> Tuple[np.ndarray, np.ndarray]:
    """(vertices float64 (N, 3), faces int (M, 3)) of an .obj, .stl, .gltf or .glb file, in the file's own units and axes"""
    v, f, _ = load_full(path)
    return v, f


def load_full(path: str) -> Tuple[np.ndarray, np.ndarray, Optional[List[str]]]:
    """load() and a colour "#rrggbb" per face (None: the file has no colours - the place's colour is used)"""
    v, f, cols, _ = load_named(path)
    return v, f, cols


def load_named(path: str) -> Tuple[np.ndarray, np.ndarray, Optional[List[str]], Optional[List[str]]]:
    """load_full() and the name of each face's material (None: the file names none)"""
    names: Optional[List[str]] = None
    if not path or not os.path.isfile(path):
        raise MeshError(f"the model file {path or '(none)'} was not found - check the path (a site file's models are looked up beside it)")
    ext = os.path.splitext(path)[1].lower()
    if ext not in MODEL_EXTS:
        raise MeshError(f"\"{os.path.basename(path)}\": only OBJ, STL and glTF models are read (STEP / IGES are not) - "
                        "export the CAD model as OBJ, STL or glTF (.glb)")
    cols: Optional[List[str]] = None
    if ext in (".gltf", ".glb"):
        from svcore import gltf
        try:
            v, f, c = gltf.read(path)
        except OSError as e:
            raise MeshError(f"the model file {path} could not be read ({e.strerror or e}) - check that it is not open elsewhere") from e
        except gltf.GltfError as e:
            raise MeshError(f"\"{os.path.basename(path)}\": {e}") from None
        cols = c if len(set(c)) > 1 or (c and c[0] != gltf.GREY) else None
    else:
        try:
            with open(path, "rb") as fh:
                raw = fh.read()
        except OSError as e:
            raise MeshError(f"the model file {path} could not be read ({e.strerror or e}) - check that it is not open elsewhere") from e
        if ext == ".obj":
            v, f, mats, libs = _read_obj_full(raw.decode("utf-8", errors="replace"))
            pal = _mtl_colours(os.path.dirname(os.path.abspath(path)), libs) if libs else {}
            if pal and any(m in pal for m in mats):
                cols = [pal.get(m, "#a0a4a8") for m in mats]
            names = mats if any(mats) else None
        else:
            v, f = _read_stl(raw)
    if len(f) == 0:
        raise MeshError(f"\"{os.path.basename(path)}\" has no faces (triangles) - export the model as a surface mesh, not as wires or points")
    if len(f) > MAX_TRIANGLES:
        raise MeshError(f"\"{os.path.basename(path)}\" has {len(f):,} triangles - more than the {MAX_TRIANGLES:,} that are read; "
                        "simplify (decimate) the model in the CAD tool or in MeshLab and export it again")
    return v, f, cols, names


_CACHE = Recent(8)


def load_cached(path: str) -> Tuple[np.ndarray, np.ndarray]:
    """load(), kept by (path, modification time) - a map asks for the same file again and again"""
    v, f, _ = load_full_cached(path)
    return v, f


def stamp(path: str) -> Tuple[float, ...]:
    """When a model's file was written, and - for an OBJ - the colour files beside it: what a kept reading of it depends on."""
    beside = sorted(glob.glob(os.path.join(glob.escape(os.path.dirname(os.path.abspath(path))), "*.mtl"))) if path.lower().endswith(".obj") else []
    return tuple(os.path.getmtime(p) for p in [path, *beside])


def load_full_cached(path: str) -> Tuple[np.ndarray, np.ndarray, Optional[List[str]]]:
    try:
        key = (os.path.abspath(path), stamp(path))
    except OSError:
        return load_full(path)                             # raises the "not found"
    hit = _CACHE.get(key)
    if hit is None:
        hit = load_full(path)
        _CACHE.put(key, hit)
    return hit


# ------------------------------------------------------------------------------------------------ placing

def place(vertices: np.ndarray, heading: float = 0.0, scale: float = 1.0, up: str = "z") -> np.ndarray:
    """the file's vertices in local east, north, up metres about the origin (see the module's words)"""
    v = np.asarray(vertices, dtype=np.float64)
    if up == "y":
        v = np.column_stack([v[:, 0], -v[:, 2], v[:, 1]])
    v = v * float(scale)
    h = math.radians(heading)
    c, s = math.cos(h), math.sin(h)
    return np.column_stack([v[:, 0] * c + v[:, 1] * s, -v[:, 0] * s + v[:, 1] * c, v[:, 2]])


# ------------------------------------------------------------------------------------------------ distance

def _closest_on_triangles(p: np.ndarray, a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """squared distance from each point p[i] to the triangle (a[i], b[i], c[i]) - Ericson, Real-Time Collision Detection"""
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = (ab * ap).sum(1), (ac * ap).sum(1)
    bp = p - b
    d3, d4 = (ab * bp).sum(1), (ac * bp).sum(1)
    cp = p - c
    d5, d6 = (ab * cp).sum(1), (ac * cp).sum(1)
    vc, vb, va = d1 * d4 - d3 * d2, d5 * d2 - d1 * d6, d3 * d6 - d5 * d4
    with np.errstate(divide="ignore", invalid="ignore"):
        q = a.copy()
        done = np.zeros(len(p), dtype=bool)

        def put(m: np.ndarray, val: np.ndarray) -> None:
            nonlocal done
            m = m & ~done
            q[m] = val[m]
            done |= m
        put((d1 <= 0) & (d2 <= 0), a)
        put((d3 >= 0) & (d4 <= d3), b)
        put((vc <= 0) & (d1 >= 0) & (d3 <= 0), a + (d1 / (d1 - d3))[:, None] * ab)
        put((d6 >= 0) & (d5 <= d6), c)
        put((vb <= 0) & (d2 >= 0) & (d6 <= 0), a + (d2 / (d2 - d6))[:, None] * ac)
        put((va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0), b + (((d4 - d3) / ((d4 - d3) + (d5 - d6)))[:, None]) * (c - b))
        den = va + vb + vc
        put(np.ones(len(p), dtype=bool), a + (vb / den)[:, None] * ab + (vc / den)[:, None] * ac)
    d = p - q
    return (d * d).sum(1)


def distance(enu_vertices: np.ndarray, faces: np.ndarray, points: np.ndarray) -> np.ndarray:
    """exact metres from each point (K, 3) to the surface of the mesh (point to triangle). The nearest triangles by
    centroid give a first answer; it is exact once no triangle farther by centroid can still be nearer (a triangle's
    centroid is at most its own radius from any of its points), else the candidates are widened to that radius."""
    from scipy.spatial import cKDTree
    v = np.asarray(enu_vertices, dtype=np.float64)
    f = np.asarray(faces, dtype=np.int64)
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 3)
    out = np.full(len(pts), np.inf)
    if len(pts) == 0 or len(f) == 0:
        return out
    A, B, C = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    cen = (A + B + C) / 3.0
    rad = np.maximum.reduce([np.linalg.norm(A - cen, axis=1), np.linalg.norm(B - cen, axis=1), np.linalg.norm(C - cen, axis=1)])
    tree = cKDTree(cen)
    k = min(24, len(f))
    dc, ix = tree.query(pts, k=k)
    dc, ix = dc.reshape(len(pts), k), ix.reshape(len(pts), k)
    rows = np.repeat(np.arange(len(pts)), k)
    d2 = _closest_on_triangles(pts[rows], A[ix.ravel()], B[ix.ravel()], C[ix.ravel()]).reshape(len(pts), k)
    best = np.sqrt(d2.min(axis=1))
    out[:] = best
    # exact when every triangle not among the k nearest by centroid is provably no nearer: its centroid is at least
    # dc[:, -1] away, so its surface is at least dc[:, -1] - rmax away
    rmax = float(rad.max())
    todo = np.flatnonzero((dc[:, -1] - rmax < best) & (k < len(f)))
    for i in todo:
        cand = np.asarray(tree.query_ball_point(pts[i], best[i] + rmax), dtype=np.int64)
        if len(cand) == 0:
            continue
        for s in range(0, len(cand), 200_000):
            c_ = cand[s:s + 200_000]
            dd = _closest_on_triangles(np.broadcast_to(pts[i], (len(c_), 3)), A[c_], B[c_], C[c_])
            out[i] = min(out[i], math.sqrt(float(dd.min())))
    return out


# ------------------------------------------------------------------------------------------------ line of sight

def blocked(enu_vertices: np.ndarray, faces: np.ndarray, a: np.ndarray, b: np.ndarray, margin: float = 0.05) -> np.ndarray:
    """whether the segment a -> b crosses the surface, for each a (K, 3) and b (3,) or (K, 3) (Moller-Trumbore, both
    sides of a triangle count). The first and last `margin` metres of the segment are not tested - a point ON the
    surface is not hidden by its own triangle."""
    v = np.asarray(enu_vertices, dtype=np.float64)
    f = np.asarray(faces, dtype=np.int64)
    a = np.asarray(a, dtype=np.float64).reshape(-1, 3)
    b = np.broadcast_to(np.asarray(b, dtype=np.float64), a.shape)
    out = np.zeros(len(a), dtype=bool)
    if len(a) == 0 or len(f) == 0:
        return out
    V0, V1, V2 = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    lo, hi = np.minimum(np.minimum(V0, V1), V2), np.maximum(np.maximum(V0, V1), V2)
    E1, E2 = V1 - V0, V2 - V0
    step = 32                                                  # segments in a chunk: near each other, so few triangles share them
    for s in range(0, len(a), step):
        pa, pb = a[s:s + step], b[s:s + step]
        d = pb - pa
        L = np.linalg.norm(d, axis=1)
        near = (hi >= np.minimum(pa, pb).min(axis=0)).all(axis=1) & (lo <= np.maximum(pa, pb).max(axis=0)).all(axis=1)
        if not near.any():
            continue
        nlo, nhi, ne1, ne2, nv0 = lo[near], hi[near], E1[near], E2[near], V0[near]
        m_ = np.minimum(margin / np.where(L > 0, L, 1.0), 0.25)       # a short segment keeps its middle half
        for i in range(len(pa)):
            if L[i] == 0:
                continue
            mine = (nhi >= np.minimum(pa[i], pb[i])).all(axis=1) & (nlo <= np.maximum(pa[i], pb[i])).all(axis=1)
            if not mine.any():
                continue
            e1, e2, v0 = ne1[mine], ne2[mine], nv0[mine]
            with np.errstate(divide="ignore", invalid="ignore"):
                h = np.cross(d[i], e2)
                det = (e1 * h).sum(1)
                inv = 1.0 / det
                sv = pa[i] - v0
                u = (sv * h).sum(1) * inv
                q = np.cross(sv, e1)
                w = (q * d[i]).sum(1) * inv
                t = (e2 * q).sum(1) * inv
                hit = (np.abs(det) > 1e-12) & (u >= 0) & (w >= 0) & (u + w <= 1) & (t > m_[i]) & (t < 1 - m_[i])
            out[s + i] = bool(hit.any())
    return out

