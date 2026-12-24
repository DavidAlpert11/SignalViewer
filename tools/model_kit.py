"""
The workshop of tools/make_models.py: shapes made with Blender's own mesh tools (subdivision, bevels, booleans, smooth
shading, contact shadows) and written as plain binary glTF. Needs `bpy` - a tool of the maker only, never of the app.

Everything is in the model's axes (glTF): +X the nose, +Y up, +Z to the right side, metres.
"""
import json
import math
import struct

import numpy as np

import bpy  # noqa: I001 - first: it brings the two below
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

# name: (base colour, linear; metallic; roughness). "accent" is the one the app and the report paint in the object's colour: it is
# known by its name (the report) and by the ratio of its colour (the app's shader, bodyTint) - no other material may come near it.
MATERIALS = {
    "accent": ((0.95, 0.42, 0.06), 0.0, 0.38),
    "white": ((0.80, 0.81, 0.82), 0.0, 0.35),
    "grey": ((0.42, 0.44, 0.46), 0.0, 0.45),
    "dark": ((0.055, 0.06, 0.068), 0.0, 0.55),
    "rubber": ((0.018, 0.018, 0.02), 0.0, 0.85),
    "glass": ((0.012, 0.022, 0.035), 0.0, 0.08),
    "metal": ((0.62, 0.63, 0.65), 0.75, 0.32),
    "lamp": ((0.92, 0.94, 0.97), 0.0, 0.15),
    "red": ((0.45, 0.012, 0.015), 0.0, 0.25),
}
X, Y, Z = np.eye(3)


class Geo:
    """Points, faces (any number of corners) and a material's name for each face."""
    def __init__(self, v, f, m):
        self.v = np.asarray(v, dtype=np.float64).reshape(-1, 3)
        self.f = [list(q) for q in f]
        self.m = [m] * len(self.f) if isinstance(m, str) else list(m)

    def __add__(self, o):
        k = len(self.v)
        return Geo(np.vstack([self.v, o.v]), self.f + [[i + k for i in q] for q in o.f], self.m + o.m)

    def moved(self, by=(0, 0, 0), turn=None, scale=1.0):
        v = self.v * np.asarray(scale)
        return Geo((v @ np.asarray(turn).T if turn is not None else v) + np.asarray(by), self.f, self.m)

    def mirrored(self):
        """The same on the other side (z -> -z), its faces still outwards."""
        return Geo(self.v * [1, 1, -1], [q[::-1] for q in self.f], self.m)

    def both(self):
        return self + self.mirrored()


def rot(axis, deg):
    return np.array(Matrix.Rotation(math.radians(deg), 3, Vector(axis)))


def curve(points):
    """A smooth line through (x, y) that never swings past them (monotone cubic)."""
    p = np.array(sorted(points), dtype=float)
    x, y = p[:, 0], p[:, 1]
    h, d = np.diff(x), np.diff(y) / np.diff(x)
    m = np.zeros(len(x))
    m[0], m[-1] = d[0], d[-1]
    for k in range(1, len(x) - 1):
        if d[k - 1] * d[k] > 0:
            w1, w2 = 2 * h[k] + h[k - 1], h[k] + 2 * h[k - 1]
            m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k])

    def at(q):
        q = np.clip(np.asarray(q, dtype=float), x[0], x[-1])
        k = np.clip(np.searchsorted(x, q, side="right") - 1, 0, len(h) - 1)
        t = (q - x[k]) / h[k]
        return ((1 + 2 * t) * (1 - t) ** 2 * y[k] + t * (1 - t) ** 2 * h[k] * m[k] + t * t * (3 - 2 * t) * y[k + 1] + t * t * (t - 1) * h[k] * m[k + 1])
    return at


# ---- shapes

def loft(rings, mat="white", caps=True, closed=True):
    """A skin over rings of points; `mat`: a name, or f(station, point) -> name."""
    R = np.asarray(rings, dtype=float)
    a, b, _ = R.shape
    f, m = [], []
    for i in range(a - 1):
        for j in range(b if closed else b - 1):
            k = (j + 1) % b
            f.append([i * b + j, i * b + k, (i + 1) * b + k, (i + 1) * b + j])
            m.append(mat if isinstance(mat, str) else mat(i, j))
    if caps:
        for i in (0, a - 1):
            f.append([i * b + j for j in range(b)])
            m.append(mat if isinstance(mat, str) else mat(min(i, a - 2), 0))
    return Geo(R.reshape(-1, 3), f, m)


def revolve(profile, at=(0, 0, 0), axis=X, seg=24, mat="metal", caps=False):
    """A turned part: profile [(along, radius)] about `axis` through `at`."""
    axis = np.asarray(axis, float) / np.linalg.norm(axis)
    u = np.cross(axis, Y if abs(axis[1]) < 0.9 else X)
    u /= np.linalg.norm(u)
    w = np.cross(axis, u)
    ang = np.arange(seg) * 2 * math.pi / seg
    return loft([[np.asarray(at) + axis * s + r * (u * math.cos(a) + w * math.sin(a)) for a in ang] for s, r in profile], mat, caps)


def tube(points, r, seg=8, mat="dark", flat=1.0, caps=True):
    """A round bar along points; r one radius or one per point; `flat` squeezes it upright."""
    P = np.asarray(points, float)
    rr = np.broadcast_to(r, (len(P),))
    ang = np.arange(seg) * 2 * math.pi / seg + math.pi / seg
    rings = []
    for k, p in enumerate(P):
        d = P[min(k + 1, len(P) - 1)] - P[max(k - 1, 0)]
        d /= np.linalg.norm(d)
        u = np.cross(d, Y if abs(d[1]) < 0.9 else X)
        u /= np.linalg.norm(u)
        w = np.cross(u, d)
        rings.append([p + rr[k] * (u * math.cos(a) + flat * w * math.sin(a)) for a in ang])
    return loft(rings, mat, caps)


def box(centre, size, mat="grey", bevel=0.0, seg=2, taper=(1, 1)):
    """A box, its top `taper`ed in x and z, its edges rounded."""
    s = np.asarray(size, float) / 2
    v = [[sx * s[0] * (taper[0] if sy > 0 else 1), sy * s[1], sz * s[2] * (taper[1] if sy > 0 else 1)] for sy in (-1, 1) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    g = Geo(np.asarray(v) + centre, [[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]], mat)
    return with_modifiers(g, ("BEVEL", {"width": bevel, "segments": seg, "limit_method": "NONE"})) if bevel else g


def slab(outline, y0, y1, mat="grey", bevel=0.0, seg=1):
    """An outline in x-z, standing from y0 to y1."""
    n = len(outline)
    v = [[x, y, z] for y in (y0, y1) for x, z in outline]
    g = Geo(v, [list(range(n)), list(range(2 * n - 1, n - 1, -1))] + [[i, i + n, (i + 1) % n + n, (i + 1) % n] for i in range(n)], mat)
    return with_modifiers(g, ("BEVEL", {"width": bevel, "segments": seg, "limit_method": "ANGLE", "angle_limit": math.radians(40)})) if bevel else g


CHORD = (0, .006, .025, .07, .15, .28, .45, .62, .8, 1)


def section(st, a=0.0, b=1.0, grid=CHORD, camber=0.02):
    """A wing's section round once. st = (leading edge, chord, thickness / chord, up); between a and b of the chord."""
    P, chord, thick, up = st
    c = np.array(sorted({a, b} | {q for q in grid if a + 1e-3 < q < b - 1e-3}))
    t = 5 * thick * (0.2969 * np.sqrt(c) - 0.1260 * c - 0.3516 * c ** 2 + 0.2843 * c ** 3 - 0.1036 * c ** 4)
    t = np.maximum(t, 0.0012)
    line = camber * 4 * c * (1 - c)
    top = [P - X * q * chord + up * (l + w) * chord for q, l, w in zip(c, line, t)]
    low = [P - X * q * chord + up * (l - w) * chord for q, l, w in zip(c, line, t)]
    return top + low[::-1], c


def span_at(stations, s):
    """The station at `s` of a wing's stations [(s, leading edge, chord, thickness, up)]."""
    S = np.array([q[0] for q in stations], float)
    at = lambda get: np.array([np.interp(s, S, c) for c in np.array([np.atleast_1d(get(q)) for q in stations], float).T])       # noqa: E731
    up = at(lambda q: q[4])
    return at(lambda q: q[1]), float(at(lambda q: q[2])[0]), float(at(lambda q: q[3])[0]), up / np.linalg.norm(up)


def wing(stations, cuts=(), mat="white", grid=CHORD, camber=0.02, extra=()):
    """A wing or a fin and the surfaces that turn on it. cuts: [(from, to, hinge, material)] along the span.
    -> (the fixed wing, [(the surface, its hinge's two ends)]); `mat`: a name or f(chord, span, upper side) -> name."""
    S = sorted({q[0] for q in stations} | set(extra) | {c[k] for c in cuts for k in (0, 1)})
    fixed, moving = Geo([], [], []), []

    def skin(ss, a, b, m, cam=camber):
        rings, c = [], None
        for s in ss:
            r, c = section(span_at(stations, s), a, b, grid, cam)
            rings.append(r)
        n = len(c)

        def pick(i, j):
            if isinstance(m, str):
                return m
            j2 = j if j < n - 1 else (2 * n - 2 - j if j > n - 1 else n - 1)
            return m((c[min(j2, n - 1)] + c[min(j2 + 1, n - 1)]) / 2, (ss[i] + ss[i + 1]) / 2, j < n - 1)
        return loft(rings, pick)
    edges = [S[0]] + [e for c in sorted(cuts) for e in c[:2]] + [S[-1]]
    for lo, hi in zip(edges[::2], edges[1::2]):
        if hi - lo > 1e-6:
            fixed = fixed + skin([s for s in S if lo <= s <= hi], 0, 1, mat)
    for lo, hi, hinge, m in cuts:
        inner = [s for s in S if lo <= s <= hi]
        fixed = fixed + skin(inner, 0, hinge, mat)
        gap = 0.006 * (hi - lo)
        ss = [lo + gap] + [s for s in inner if lo < s < hi] + [hi - gap]
        ends = []
        for s in (lo, hi):
            P, chord, _t, up = span_at(stations, s)
            ends.append(P - X * hinge * chord + up * camber * 4 * hinge * (1 - hinge) * chord)
        moving.append((skin(ss, hinge + 0.012, 1, m), ends))
    return fixed, moving


def on_surface(S, corners, n=2, m=2, lift=0.01, mat="glass"):
    """A patch lying on the surface S(u, v) -> point, inside four corners (u, v), `lift` above it: a window, a stripe."""
    c = np.asarray(corners, float)
    v = []
    for i in range(n + 1):
        for j in range(m + 1):
            p, q = i / n, j / m
            uv = (1 - p) * ((1 - q) * c[0] + q * c[3]) + p * ((1 - q) * c[1] + q * c[2])
            e = 1e-3
            du = np.asarray(S(uv[0] + e, uv[1])) - S(uv[0] - e, uv[1])
            dv = np.asarray(S(uv[0], uv[1] + e)) - S(uv[0], uv[1] - e)
            nn = np.cross(du, dv)
            v.append((np.asarray(S(*uv)), nn / (np.linalg.norm(nn) or 1)))
    mid = np.mean([S(u, k * math.pi / 2) for u in [c[:, 0].mean()] for k in range(4)], axis=0)
    sign = 1 if np.dot(v[0][1], v[0][0] - mid) > 0 else -1
    pts = [p + sign * lift * q for p, q in v]
    f = [[i * (m + 1) + j, i * (m + 1) + j + 1, (i + 1) * (m + 1) + j + 1, (i + 1) * (m + 1) + j] for i in range(n) for j in range(m)]
    return facing(Geo(pts, f, mat), sign * v[0][1])


def facing(g, way):
    """An open patch with its faces turned to `way`."""
    q = g.v[g.f[0]]
    nn = np.cross(q[1] - q[0], q[2] - q[0])
    return g if np.dot(nn, way) > 0 else Geo(g.v, [r[::-1] for r in g.f], g.m)


def thrown(target, points, way, lift, mat, faces=None):
    """A flat patch thrown along `way` onto another shape: lights, lines, a grille. points: rows of points, or with `faces`."""
    P = np.asarray(points, float)
    if faces is None:
        a, b, _ = P.shape
        faces = [[i * b + j, i * b + j + 1, (i + 1) * b + j + 1, (i + 1) * b + j] for i in range(a - 1) for j in range(b - 1)]
    P = P.reshape(-1, 3)
    tree = BVHTree.FromPolygons([Vector(p) for p in target.v], target.f)
    way = np.asarray(way, float) / np.linalg.norm(way)
    out = []
    for p in P:
        hit, _n, _i, _d = tree.ray_cast(Vector(p), Vector(way))
        out.append((np.array(hit) if hit is not None else p) - way * lift)
    return facing(Geo(out, faces, mat), -way) if faces else Geo(out, [], mat)


def landed(target, p, way, lift=0.0):
    """Where a point thrown along `way` lands on a shape."""
    return thrown(target, [[p, p]], way, lift, "dark", []).v[0]


# ---- Blender

def to_mesh(g):
    me = bpy.data.meshes.new("g")
    me.from_pydata([tuple(p) for p in g.v], [], g.f)
    names = sorted(set(g.m))
    for n in names:
        me.materials.append(bpy.data.materials.get(n) or bpy.data.materials.new(n))
    me.polygons.foreach_set("material_index", [names.index(m) for m in g.m])
    return me


def from_mesh(me):
    names = [m.name for m in me.materials]
    return Geo([v.co[:] for v in me.vertices], [list(p.vertices) for p in me.polygons], [names[p.material_index] for p in me.polygons])


def with_modifiers(g, *mods, weld=1e-5, crease=None):
    """The shape after Blender's modifiers: ("SUBSURF", {...}), ("BEVEL", {...}), ("BOOLEAN", {"object": another shape})."""
    me = to_mesh(g)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if crease:
        lay = bm.edges.layers.float.get("crease_edge") or bm.edges.layers.float.new("crease_edge")
        for e in bm.edges:
            e[lay] = crease(np.array(e.verts[0].co), np.array(e.verts[1].co), {bm_mat(me, f) for f in e.link_faces})
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("g", me)
    bpy.context.scene.collection.objects.link(ob)
    made = [ob]
    for kind, opts in mods:
        md = ob.modifiers.new(kind, kind)
        for k, v in opts.items():
            if isinstance(v, Geo):
                v2 = bpy.data.objects.new("cut", to_mesh(v))
                bpy.context.scene.collection.objects.link(v2)
                made.append(v2)
                v = v2
            setattr(md, k, v)
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    ev = ob.evaluated_get(dg)
    out = from_mesh(ev.to_mesh())
    ev.to_mesh_clear()
    for q in made:
        me2 = q.data
        bpy.data.objects.remove(q)
        bpy.data.meshes.remove(me2)
    return out


def bm_mat(me, f):
    return me.materials[f.material_index].name


def corners(g, angle, outward):
    """Triangles with soft light over them, sharp where the surface turns by more than `angle`: (points, normals, materials)."""
    me = to_mesh(g)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    if outward:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(angle))
    me.calc_loop_triangles()
    names = [m.name for m in me.materials]
    nn = np.array([c.vector[:] for c in me.corner_normals]).reshape(-1, 3)
    co = np.array([v.co[:] for v in me.vertices]).reshape(-1, 3)
    P, N, M = [], [], []
    for t in me.loop_triangles:
        P.append(co[list(t.vertices)])
        N.append(nn[list(t.loops)])
        M.append(names[me.polygons[t.polygon_index].material_index])
    bpy.data.meshes.remove(me)
    return np.array(P), np.array(N), np.array(M)


class Model:
    """The shapes of one vehicle: "base" and the parts that move, each a node at its hinge."""
    def __init__(self, reach, angle=38):
        self.parts, self.frames, self.own, self.reach = {"base": []}, {}, set(), reach
        self.angle = angle                      # reach: how far a contact shadow falls, m; angle: a turn sharper than it is an edge

    def add(self, g, part="base", angle=None, outward=True):
        self.parts.setdefault(part, []).append((g, angle or self.angle, outward))

    def lay(self, g, part="base"):
        """An open patch (a window, a stripe): already facing outwards."""
        self.add(g, part, 60, False)

    def hinge(self, part, ends=None, axis="z", at=None, own=False):
        """The node's place, and its own `axis` ("z" of a wing's surface, "y" of a rudder) along its hinge's line. `own`: the part
        was made about its own hub (a rotor, a wheel), not in its place."""
        if own:
            self.own.add(part)
        if ends is None:
            self.frames[part] = (np.asarray(at, float), np.eye(3))
            return
        a, b = (np.asarray(e, float) for e in ends)
        d = (b - a) / np.linalg.norm(b - a)
        k = 2 if axis == "z" else 1
        d = d if d[k] > 0 else -d
        x = X - d * d[0]
        x /= np.linalg.norm(x)
        self.frames[part] = ((a + b) / 2, np.column_stack([x, np.cross(d, x), d] if axis == "z" else [x, d, np.cross(x, d)]))

    def surfaces(self, moving, names, axis="z"):
        for (g, ends), name in zip(moving, names):
            self.add(g, name)
            self.hinge(name, ends, axis)

    def built(self):
        """{node: (points, normals, shade 0..1, triangles by material, place, turn)}"""
        out = {}
        for part, shapes in self.parts.items():
            got = [corners(*s) for s in shapes]
            P, N, M = (np.concatenate([q[k] for q in got]) for k in range(3))
            area = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1)
            ok = area > 1e-10
            P, N, M = P[ok], N[ok], M[ok]
            shade = contact(P, N, self.reach)
            at, turn = self.frames.get(part, (np.zeros(3), np.eye(3)))
            out[part] = ((P if part in self.own else P - at) @ turn, N @ turn, shade, M, at, turn)
        return out


def contact(P, N, reach, rays=40):
    """The soft shadow where shapes meet: for each corner, how much of the sky above it is free within `reach`."""
    tree = BVHTree.FromPolygons([Vector(p) for p in P.reshape(-1, 3)], [(3 * k, 3 * k + 1, 3 * k + 2) for k in range(len(P))])
    k = np.arange(rays) + 0.5
    r, a = np.sqrt(k / rays), k * math.pi * (3 - math.sqrt(5))
    local = np.column_stack([r * np.cos(a), r * np.sin(a), np.sqrt(1 - r * r)])                # evenly over a cosine lobe, always the same
    fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    seen, inside = {}, set()
    keys = [tuple(np.r_[np.round(p, 4), np.round(n, 1)]) for p, n in zip(P.reshape(-1, 3), N.reshape(-1, 3))]
    for key, p, n in zip(keys, P.reshape(-1, 3), N.reshape(-1, 3)):
        if key in seen:
            continue
        u = np.cross(n, X if abs(n[0]) < 0.8 else Y)
        u /= np.linalg.norm(u) or 1
        D = local[:, :1] * u + local[:, 1:2] * np.cross(n, u) + local[:, 2:] * n
        free, back = 0.0, 0
        for d in D:
            hit, _hn, i, dist = tree.ray_cast(Vector(p + n * reach * 0.004), Vector(d), reach)
            if hit is None:
                free += 1
            else:
                back += float(np.dot(fn[i], d)) > 0
                free += (dist / reach) ** 1.5
        if back > rays * 0.45:                                        # a corner inside another shape: its neighbours say its light
            inside.add(key)
        seen[key] = 0.42 + 0.58 * free / rays
    full = np.array([seen[k] for k in keys]).reshape(-1, 3)
    deep = np.array([k in inside for k in keys]).reshape(-1, 3)
    for row, bad in zip(full, deep):
        if bad.any():
            row[bad] = row[~bad].mean() * 0.8 if (~bad).any() else 0.6
    return np.clip(full, 0, 1)


# ---- the file

def write_glb(parts, path, generator="Signal Viewer tools/make_models.py"):
    """Plain glTF 2.0: no compression, no textures, one node per part, COLOR_0 the contact shadow. -> triangles"""
    buf, views, accessors, nodes, meshes, known = bytearray(), [], [], [], [], {}
    used = [m for m in MATERIALS if any((q[3] == m).any() for q in parts.values())]

    def add(arr, target, comp, typ, extra=None):
        while len(buf) % 4:
            buf.append(0)
        views.append({"buffer": 0, "byteOffset": len(buf), "byteLength": arr.nbytes, "target": target})
        buf.extend(arr.tobytes())
        accessors.append({"bufferView": len(views) - 1, "componentType": comp, "count": len(arr), "type": typ, **(extra or {})})
        return len(accessors) - 1
    total = 0
    for name, (P, N, shade, M, at, turn) in parts.items():
        prims, print_ = [], []
        for m in used:
            sel = M == m
            if not sel.any():
                continue
            total += int(sel.sum())
            row = np.column_stack([np.round(P[sel].reshape(-1, 3), 4), np.round(N[sel].reshape(-1, 3), 2), np.round(shade[sel].reshape(-1), 2)]) + 0.0
            u, first, inv = np.unique(row, axis=0, return_index=True, return_inverse=True)
            order = np.argsort(first)                                  # as built, not as sorted: near in the file, near on the shape
            u, back = u[order], np.argsort(order)
            idx = back[inv.reshape(-1)]
            print_.append((m, u.tobytes(), idx.tobytes(), u, idx))
        key = tuple(q[:3] for q in print_)
        if key not in known:                                            # two wheels alike are one mesh
            for m, _a, _b, u, idx in print_:
                p = u[:, :3].astype(np.float32)
                n = u[:, 3:6]
                n = (n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)).astype(np.float32)
                g = np.round(u[:, 6:7] * 255).astype(np.uint8)
                prims.append({"attributes": {"POSITION": add(p, 34962, 5126, "VEC3", {"min": p.min(0).tolist(), "max": p.max(0).tolist()}), "NORMAL": add(n, 34962, 5126, "VEC3"),
                                             "COLOR_0": add(np.hstack([g, g, g, np.full_like(g, 255)]), 34962, 5121, "VEC4", {"normalized": True})},
                              "indices": add(idx.astype(np.uint16), 34963, 5123, "SCALAR"), "material": used.index(m)})
            known[key] = len(meshes)
            meshes.append({"primitives": prims})
        node = {"name": name, "mesh": known[key]}
        if name != "base":
            node["translation"] = [round(float(v), 4) for v in at]
            q = Matrix(turn.tolist()).to_quaternion()
            if abs(q.w) < 0.999999:
                node["rotation"] = [round(v, 6) for v in (q.x, q.y, q.z, q.w)]
        nodes.append(node)
    mats = [{"name": m, "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": [*MATERIALS[m][0], 1], "metallicFactor": MATERIALS[m][1], "roughnessFactor": MATERIALS[m][2]}} for m in used]
    while len(buf) % 4:
        buf.append(0)
    js = json.dumps({"asset": {"version": "2.0", "generator": generator}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes,
                     "materials": mats, "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(buf)}]}, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(buf)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(buf), 0x004E4942) + bytes(buf))
    return total
