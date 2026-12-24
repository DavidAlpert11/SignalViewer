"""
The 3D models of the map objects (aircraft, UAV, drone, missile, ship, vehicle), built from simple
shapes and written as binary glTF (.glb) to frontend/public/models/. Ours: no licence questions,
a few KB each, offline.

    python tools/make_models.py

Axes (glTF): +X forward (the nose), +Y up, +Z to the right side. Sizes in metres. Four materials:
"body" white (the app tints it with the object's colour), "detail" grey, "glass", "accent". A part that
moves is a node of its own, named, at its hinge (aileron_l, elevator_r, rudder, prop, rotor_1, wheel_fl...):
backend/svcore/moving.py says how far each is turned, by the recording.
"""
import json
import math
import os
import sys
import struct

import numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend", "public", "models")


PARTS = ("body", "detail", "glass", "accent")       # white (tinted by the app), grey, dark glass, orange (what moves, the front)


class Mesh:
    def __init__(self):
        self.parts = {p: ([], [], []) for p in PARTS}

    def quad(self, part, a, b, c, d):
        """A flat quad a-b-c-d (counter-clockwise seen from outside)."""
        P, N, I = self.parts[part]
        a, b, c, d = (np.asarray(v, dtype=np.float64) for v in (a, b, c, d))
        n = np.cross(b - a, d - a)
        L = np.linalg.norm(n)
        if L < 1e-12:
            n = np.cross(c - b, a - b)
            L = np.linalg.norm(n) or 1
        n = n / L
        k = len(P)
        P += [a, b, c, d]
        N += [n] * 4
        I += [k, k + 1, k + 2, k, k + 2, k + 3]

    def hexa(self, part, c):
        """Eight corners: bottom 0-3 then top 4-7, both counter-clockwise seen from above."""
        b0, b1, b2, b3, t0, t1, t2, t3 = c
        self.quad(part, b0, b3, b2, b1)                 # bottom (facing down)
        self.quad(part, t0, t1, t2, t3)                 # top
        self.quad(part, b0, b1, t1, t0)
        self.quad(part, b1, b2, t2, t1)
        self.quad(part, b2, b3, t3, t2)
        self.quad(part, b3, b0, t0, t3)

    def box(self, part, x0, x1, y0, y1, z0, z1):
        self.hexa(part, [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1),
                         (x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)])

    def panel(self, part, outline, y0, y1):
        """A flat shape in the X-Z plane (outline counter-clockwise from above), from y0 to y1."""
        n = len(outline)
        for i in range(n):
            (xa, za), (xb, zb) = outline[i], outline[(i + 1) % n]
            self.quad(part, (xa, y0, za), (xb, y0, zb), (xb, y1, zb), (xa, y1, za))
        # caps as a fan (outlines here are convex)
        for i in range(1, n - 1):
            self.tri(part, (outline[0][0], y1, outline[0][1]), (outline[i][0], y1, outline[i][1]), (outline[i + 1][0], y1, outline[i + 1][1]))
            self.tri(part, (outline[0][0], y0, outline[0][1]), (outline[i + 1][0], y0, outline[i + 1][1]), (outline[i][0], y0, outline[i][1]))

    def tri(self, part, a, b, c):
        P, N, I = self.parts[part]
        a, b, c = (np.asarray(v, dtype=np.float64) for v in (a, b, c))
        n = np.cross(b - a, c - a)
        n = n / (np.linalg.norm(n) or 1)
        k = len(P)
        P += [a, b, c]
        N += [n] * 3
        I += [k, k + 1, k + 2]

    def body(self, part, stations, seg=12, axis_y=0.0, axis_z=0.0):
        """A round body along X: stations [(x, radius)], closed at both ends; its axis at (y, z)."""
        ang = [2 * math.pi * i / seg for i in range(seg)]
        ring = lambda x, r: [(x, axis_y + r * math.sin(a), axis_z + r * math.cos(a)) for a in ang]
        for (xa, ra), (xb, rb) in zip(stations, stations[1:]):
            A, B = ring(xa, ra), ring(xb, rb)
            for i in range(seg):
                j = (i + 1) % seg
                self.quad(part, A[i], A[j], B[j], B[i])
        for (x, r), sign in ((stations[0], -1), (stations[-1], 1)):
            if r > 0:
                R = ring(x, r)
                for i in range(seg):
                    j = (i + 1) % seg
                    (self.tri(part, (x, axis_y, axis_z), R[j], R[i]) if sign < 0 else self.tri(part, (x, axis_y, axis_z), R[i], R[j]))

    def disc(self, part, cx, cz, r, y0, y1, seg=16):
        self.panel(part, [(cx + r * math.cos(2 * math.pi * i / seg), cz + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)][::-1], y0, y1)


def smooth(mesh, part, rings, closed_ends=True):
    """A skin over rings of points (each the same number, round the same way), with soft light over it."""
    R = np.asarray(rings, dtype=np.float64)                 # (stations, points, 3)
    du = np.roll(R, -1, axis=1) - np.roll(R, 1, axis=1)
    dv = np.gradient(R, axis=0)
    nn = np.cross(du, dv)
    ln = np.linalg.norm(nn, axis=2, keepdims=True)
    nn = np.where(ln > 1e-12, nn / np.maximum(ln, 1e-12), 0.0)
    mid = R.mean(axis=1, keepdims=True)
    if float(((R - mid) * nn).sum()) < 0:                   # outwards, whichever way the rings go
        nn, flip = -nn, True
    else:
        flip = False
    P, N, I = mesh.parts[part]
    base, (a, b, _c) = len(P), R.shape
    P += list(R.reshape(-1, 3))
    N += list(nn.reshape(-1, 3))
    for q in range(a - 1):
        for r in range(b):
            r2 = (r + 1) % b
            v = [base + q * b + r, base + q * b + r2, base + (q + 1) * b + r2, base + (q + 1) * b + r]
            v = v[::-1] if flip else v
            I += [v[0], v[1], v[2], v[0], v[2], v[3]]
    if closed_ends:
        for q, first in ((0, True), (a - 1, False)):
            c = R[q].mean(axis=0)
            for r in range(b):
                x, y = R[q][r], R[q][(r + 1) % b]
                mesh.tri(part, c, *((y, x) if first != flip else (x, y)))


def hull(mesh, part, stations, seg=20):
    """A body along X: [(x, half height, half width, y of its axis)]."""
    ang = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    smooth(mesh, part, [[(x, y0 + h * math.sin(a), w * math.cos(a)) for a in ang] for x, h, w, y0 in stations])


def section(lead, chord, thick, a=0.0, b=1.0, n=7):
    """A wing's section between `a` and `b` of its chord, round it once: (along the chord, up). Nose first."""
    c = a + (b - a) * (1 - np.cos(np.linspace(0, math.pi, n))) / 2
    t = 5 * thick * (0.2969 * np.sqrt(c) - 0.1260 * c - 0.3516 * c ** 2 + 0.2843 * c ** 3 - 0.1036 * c ** 4) * chord
    t = np.maximum(t, 0.004 * chord)
    return [(lead - x * chord, y) for x, y in zip(c, t)] + [(lead - x * chord, -y) for x, y in zip(c[::-1], t[::-1])]


def wing(model, spans, side, cut=None, name=None, hinge=0.74, thick=0.11, up=False, n=7):
    """A wing or a fin: spans [(how far out, leading edge x, chord, y)] on `side` (+1 right, -1 left). `cut` = (from, to) of
    the span: its rear part is a surface of its own - the node `name`, turning about its hinge."""
    out = np.array([q[0] for q in spans], dtype=float)
    at = lambda z: [float(np.interp(z, out, [q[k] for q in spans])) for k in (1, 2, 3)]       # noqa: E731

    def ring(z, a, b):
        lead, chord, y = at(z)
        return [((x, y + side * z, t) if up else (x, y + t, side * z)) for x, t in section(lead, chord, thick, a, b, n)]
    base = model["base"]
    if not cut:
        smooth(base, "body", [ring(z, 0, 1) for z in out])
        return
    z0, z1 = cut
    inner, outer = [z for z in out if z < z0] + [z0], [z1] + [z for z in out if z > z1]
    if len(inner) > 1:
        smooth(base, "body", [ring(z, 0, 1) for z in inner])
    smooth(base, "body", [ring(z, 0, hinge) for z in (z0, z1)])
    if len(outer) > 1:
        smooth(base, "body", [ring(z, 0, 1) for z in outer])
    gap = 0.012 * (z1 - z0)
    m = Mesh()
    rings = [ring(z, hinge + 0.012, 1) for z in (z0 + gap, z1 - gap)]
    lead, chord, y = at((z0 + z1) / 2)
    zc = (z0 + z1) / 2
    pivot = np.array([lead - hinge * chord, y + side * zc, 0.0] if up else [lead - hinge * chord, y, side * zc])
    smooth(m, "accent", [[np.asarray(p) - pivot for p in q] for q in rings])
    model[name] = (m, pivot)


def blades(r, n, width, thick=0.008, axis="y"):
    """A propeller about its axis: `n` twisted blades and a hub."""
    m = Mesh()
    for k in range(n):
        a = 2 * math.pi * k / n
        rings = []
        for s in (0.08, 0.35, 0.7, 1.0):
            w = width * (1.0 if s < 0.9 else 0.45)
            tw = math.radians(32 * (1 - s) + 8)
            pts = []
            for u, v in ((-0.5, 0), (0, thick / 2), (0.5, 0), (0, -thick / 2)):
                along, up = u * w * math.cos(tw), v * r + u * w * math.sin(tw)
                p = (r * s * math.cos(a) - along * math.sin(a), up, r * s * math.sin(a) + along * math.cos(a))
                pts.append(p if axis == "y" else (p[1], p[0], p[2]))
            rings.append(pts)
        smooth(m, "detail", rings)
    return m


def aircraft():
    o = {"base": Mesh()}
    b = o["base"]
    hull(b, "body", [(7.6, .02, .02, -.1), (7.2, .32, .32, -.06), (6.3, .62, .6, 0), (5, .85, .82, .05), (3, .92, .9, .08), (-2.5, .9, .88, .1), (-5, .62, .58, .28), (-7, .28, .2, .5), (-7.6, .08, .06, .56)])
    hull(b, "glass", [(6.0, .02, .02, .55), (5.6, .24, .4, .62), (4.7, .36, .5, .74), (3.7, .3, .44, .82), (3.0, .02, .02, .9)], seg=14)
    for side, n in ((1, "r"), (-1, "l")):
        wing(o, [(.4, 1.9, 3.2, -.25), (3.2, .9, 2.1, -.05), (7.6, -.9, 1.1, .3), (7.9, -1.4, .55, .36)], side, (4.4, 7.2), "aileron_" + n)
        wing(o, [(.1, -5.5, 1.5, .6), (2.9, -6.5, .85, .68)], side, (.35, 2.7), "elevator_" + n, hinge=.66, thick=.09)
        hull(b, "detail", [(1.9, .3, .3, -.62), (1.7, .4, .4, -.62), (.4, .4, .4, -.62), (-.9, .22, .22, -.6)], seg=14)
    P = b.parts["detail"][0]                                # the two engines, one under each wing
    half = len(P) // 2
    for q in range(len(P)):
        P[q] = P[q] + np.array([0, 0, 2.5 if q < half else -2.5])
    wing(o, [(0, -4.9, 2.5, .7), (2.9, -6.7, 1.1, .7)], 1, (.25, 2.6), "rudder", hinge=.68, thick=.09, up=True)
    return o


def uav():
    o = {"base": Mesh()}
    b = o["base"]
    hull(b, "body", [(4.3, .03, .03, .02), (4.0, .28, .26, .04), (3.3, .44, .38, .07), (2.2, .46, .4, .05), (0, .42, .38, 0), (-1.2, .32, .3, 0), (-1.75, .16, .16, 0)])
    hull(b, "glass", [(3.2, .02, .02, -.3), (3.05, .2, .2, -.42), (2.8, .24, .24, -.46), (2.5, .16, .16, -.4), (2.4, .02, .02, -.32)], seg=14)
    for side, n in ((1, "r"), (-1, "l")):
        wing(o, [(.2, .9, 1.25, .32), (3, .72, 1.05, .36), (8.4, .32, .62, .52), (8.7, .1, .3, .6)], side, (4.6, 8.0), "aileron_" + n)
        wing(o, [(.0, -4.05, .8, .12), (1.7, -4.05, .8, .12)], side, (.08, 1.6), "elevator_" + n, hinge=.6, thick=.08)
        b.body("body", [(.35, 0), (.2, .1), (-4.7, .07), (-4.85, 0)], seg=10, axis_y=.12, axis_z=side * 1.72)
    for side in (1, -1):
        f = {"base": Mesh()}
        wing(f, [(0, -3.95, .95, .12), (1.15, -4.35, .55, .12)], 1, thick=.08, up=True)
        for q in ("body",):
            P, N, I = f["base"].parts[q]
            k = len(b.parts[q][0])
            b.parts[q][0].extend([v + np.array([0, 0, side * 1.72]) for v in P])
            b.parts[q][1].extend(N)
            b.parts[q][2].extend([v + k for v in I])
    b.body("detail", [(-1.7, .16), (-1.95, .12), (-2.05, 0)], seg=12)
    o["prop"] = (blades(.95, 3, .16, axis="x"), np.array([-1.92, 0, 0]))
    return o


def drone():
    o = {"base": Mesh()}
    b = o["base"]
    hull(b, "body", [(.26, .01, .01, .03), (.22, .05, .09, .03), (.1, .075, .13, .035), (-.12, .07, .12, .035), (-.21, .04, .08, .03), (-.24, .01, .01, .03)], seg=18)
    hull(b, "glass", [(.25, .005, .005, -.02), (.24, .03, .035, -.03), (.19, .035, .04, -.035), (.15, .01, .01, -.03)], seg=12)
    # the usual X of a quadrotor: 1 front right, 2 rear left, 3 front left, 4 rear right
    for k, (sx, sz) in enumerate(((1, 1), (-1, -1), (1, -1), (-1, 1)), 1):
        x, z = .43 * sx, .43 * sz
        u = np.array([sx, 0, sz]) / math.sqrt(2)
        v = np.array([-sz, 0, sx]) / math.sqrt(2)
        rings = [[c + v * (r * math.cos(a)) + np.array([0, .8 * r * math.sin(a), 0]) for a in np.linspace(0, 2 * math.pi, 8, endpoint=False)]
                 for c, r in ((u * .1 + np.array([0, .03, 0]), .032), (u * .608 + np.array([0, .03, 0]), .018))]
        smooth(b, "body", rings)
        b.disc("detail", x, z, .042, .0, .075, seg=12)
        b.box("detail" if sx < 0 else "accent", x - .02, x + .02, -.13, .0, z - .008, z + .008)          # legs, the front ones marked
        o["rotor_%d" % k] = (blades(.235, 2, .034), np.array([x, .088, z]))
    return o


def missile():
    o = {"base": Mesh()}
    b = o["base"]
    hull(b, "body", [(2.35, .06, .06, 0), (2.1, .115, .115, 0), (1.7, .155, .155, 0), (1.3, .17, .17, 0), (-2.35, .17, .17, 0), (-2.5, .13, .13, 0)], seg=20)
    hull(b, "glass", [(2.5, .005, .005, 0), (2.45, .04, .04, 0), (2.34, .062, .062, 0)], seg=16)
    for side, n in ((1, "r"), (-1, "l")):
        wing(o, [(.1, .5, .8, 0), (.5, .1, .35, 0)], side, thick=.05)
        wing(o, [(.12, -1.85, .5, 0), (.6, -2.1, .3, 0)], side, (.18, .6), "elevator_" + n, hinge=.12, thick=.06)
    for side in (1, -1):
        wing(o, [(.1, .5, .8, 0), (.5, .1, .35, 0)], side, thick=.05, up=True)
    wing(o, [(.12, -1.85, .5, 0), (.6, -2.1, .3, 0)], 1, (.18, .6), "rudder", hinge=.12, thick=.06, up=True)
    wing(o, [(.12, -1.85, .5, 0), (.6, -2.1, .3, 0)], -1, thick=.06, up=True)
    return o


def ship():
    m = Mesh()
    deck = [(30, 0), (22, 4.5), (-26, 5), (-30, 4), (-30, -4), (-26, -5), (22, -4.5)]
    m.panel("body", deck[::-1], -3.0, 2.0)
    m.box("detail", -18, -4, 2.0, 7.0, -3.5, 3.5)                                                  # superstructure
    m.box("detail", -12, -9, 7.0, 13.0, -0.8, 0.8)                                                 # mast
    m.box("body", 8, 16, 2.0, 3.2, -1.6, 1.6)
    return m


def vehicle():
    o = {"base": Mesh()}
    b = o["base"]
    ring = lambda x, lo, hi, w, top: [(x, lo, w), (x, (lo + hi) / 2, w * 1.02), (x, hi, w * top), (x, hi + .03, w * top * .6), (x, hi + .03, -w * top * .6),       # noqa: E731
                                      (x, hi, -w * top), (x, (lo + hi) / 2, -w * 1.02), (x, lo, -w)]
    smooth(b, "body", [ring(*q) for q in ((2.3, .42, .62, .7, .9), (2.2, .3, .74, .84, .92), (1.5, .26, .86, .9, .93), (.9, .26, .92, .91, .94), (-1.4, .26, .98, .91, .93), (-2.05, .3, .96, .86, .9), (-2.25, .45, .8, .74, .9))])
    cab = lambda x, y0, y1, w0, w1: [(x, y0, w0), (x, y1, w1), (x, y1 + .02, w1 * .5), (x, y1 + .02, -w1 * .5), (x, y1, -w1), (x, y0, -w0)]       # noqa: E731
    smooth(b, "glass", [cab(*q) for q in ((1.05, .9, .93, .74, .72), (.35, .92, 1.38, .8, .62), (-.75, .95, 1.42, .8, .62), (-1.65, .96, 1.0, .74, .7))])
    b.box("body", -.72, .3, 1.40, 1.475, -.6, .6)                                                       # the roof
    for z in (.62, -.62):
        b.box("accent", 2.2, 2.29, .56, .68, z - .16, z + .16)
        b.box("detail", -2.26, -2.18, .66, .8, z - .16, z + .16)
    for n, x, z in (("fl", 1.42, -.8), ("fr", 1.42, .8), ("rl", -1.38, -.8), ("rr", -1.38, .8)):
        m = Mesh()
        ang = np.linspace(0, 2 * math.pi, 20, endpoint=False)
        smooth(m, "detail", [[(r * math.cos(a), r * math.sin(a), w) for a in ang] for w, r in ((-.11, .29), (-.09, .335), (.09, .335), (.11, .29))])
        for q in range(5):                                                                                # spokes: a wheel that turns is seen to
            a = 2 * math.pi * q / 5
            c, s_ = math.cos(a), math.sin(a)
            for w in (-.118, .112):
                m.hexa("body", [(.05 * c - .03 * s_, .05 * s_ + .03 * c, w), (.25 * c - .02 * s_, .25 * s_ + .02 * c, w), (.25 * c + .02 * s_, .25 * s_ - .02 * c, w), (.05 * c + .03 * s_, .05 * s_ - .03 * c, w),
                                (.05 * c - .03 * s_, .05 * s_ + .03 * c, w + .006), (.25 * c - .02 * s_, .25 * s_ + .02 * c, w + .006), (.25 * c + .02 * s_, .25 * s_ - .02 * c, w + .006),
                                (.05 * c + .03 * s_, .05 * s_ - .03 * c, w + .006)])
        o["wheel_" + n] = (m, np.array([x, .335, z]))
    return o


def write_glb(model, path: str):
    """`model`: a Mesh, or {"base": Mesh, a moving part's name: (Mesh about its hinge, where the hinge is)}."""
    model = model if isinstance(model, dict) else {"base": model}
    buf = bytearray()
    views, accessors, nodes, meshes = [], [], [], []
    materials = [{"name": "body", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.1, "roughnessFactor": 0.6}},
                 {"name": "detail", "pbrMetallicRoughness": {"baseColorFactor": [0.3, 0.32, 0.36, 1], "metallicFactor": 0.2, "roughnessFactor": 0.5}},
                 {"name": "glass", "pbrMetallicRoughness": {"baseColorFactor": [0.07, 0.12, 0.19, 1], "metallicFactor": 0.3, "roughnessFactor": 0.2}},
                 {"name": "accent", "pbrMetallicRoughness": {"baseColorFactor": [0.95, 0.55, 0.12, 1], "metallicFactor": 0.1, "roughnessFactor": 0.5}}]

    def add(arr, target, comp, typ, minmax=False):
        while len(buf) % 4:
            buf.append(0)
        off = len(buf)
        buf.extend(arr.tobytes())
        views.append({"buffer": 0, "byteOffset": off, "byteLength": arr.nbytes, "target": target})
        acc = {"bufferView": len(views) - 1, "componentType": comp, "count": len(arr) if arr.ndim == 1 else arr.shape[0], "type": typ}
        if minmax:
            acc["min"], acc["max"] = arr.min(axis=0).tolist(), arr.max(axis=0).tolist()
        accessors.append(acc)
        return len(accessors) - 1

    for name, q in model.items():
        mesh, pivot = q if isinstance(q, tuple) else (q, None)
        prims = []
        for mi, part in enumerate(PARTS):
            P, N, I = mesh.parts[part]
            if not I:
                continue
            p, n = np.asarray(P, dtype=np.float32), np.asarray(N, dtype=np.float32)
            i = np.asarray(I, dtype=np.uint16 if len(P) < 65536 else np.uint32)
            prims.append({"attributes": {"POSITION": add(p, 34962, 5126, "VEC3", True), "NORMAL": add(n, 34962, 5126, "VEC3")},
                          "indices": add(i, 34963, 5123 if i.dtype == np.uint16 else 5125, "SCALAR"), "material": mi})
        meshes.append({"primitives": prims})
        nodes.append({"name": name, "mesh": len(meshes) - 1, **({"translation": [round(float(v), 4) for v in pivot]} if pivot is not None else {})})
    for q in materials:                                     # a thin blade, a leg: seen from both sides
        q["doubleSided"] = True
    gltf = {"asset": {"version": "2.0", "generator": "Signal Viewer tools/make_models.py"}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}],
            "nodes": nodes, "meshes": meshes, "materials": materials, "accessors": accessors,
            "bufferViews": views, "buffers": [{"byteLength": len(buf)}]}
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    while len(buf) % 4:
        buf.append(0)
    total = 12 + 8 + len(js) + 8 + len(buf)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(buf), 0x004E4942) + bytes(buf))


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, fn in (("aircraft", aircraft), ("uav", uav), ("drone", drone), ("missile", missile), ("ship", ship), ("vehicle", vehicle)):
        path = os.path.join(OUT, f"{name}.glb")
        write_glb(fn(), path)
        print(f"{name}: {os.path.getsize(path) / 1024:.1f} KB")


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):     # say what it writes - never write it when asked for help
        print(__doc__)
        sys.exit(0)
    main()
