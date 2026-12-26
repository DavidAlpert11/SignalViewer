"""
The 3D models of the map objects (aircraft, UAV, drone, missile, ship, vehicle), built shape by shape in Blender and written
as plain binary glTF (.glb) to frontend/public/models/. Ours: every shape is made here, nothing is downloaded or copied.

    python -m venv /tmp/blender && /tmp/blender/bin/pip install bpy && /tmp/blender/bin/python tools/make_models.py [kind ...]

`bpy` (Blender as a Python package, made with 5.3) is a tool of the maker ONLY: the app never needs it, it is not in
requirements.txt, and the .glb files are in git. The same script and the same Blender give the same files. The tools: model_kit.py.

What the app and the report count on (backend/tests/test_moving.py checks it):
- axes +X forward (the nose), +Y up, +Z to the right side; metres, the real size; a car stands on y = 0, a ship floats on it;
- a part that moves is a node of its own at its hinge: aileron_l / _r, elevator_l / _r (turned about their own z: the hinge's line),
  rudder (y), prop (x), rotor_1..4 (y), wheel_fl / fr / rl / rr (y to steer, z to roll) - backend/svcore/moving.py says how far;
- the material "accent" is what takes the object's colour, the others keep theirs; COLOR_0 is a soft contact shadow.
"""
import math
import os
import sys

if {"-h", "--help"} & set(sys.argv[1:]):     # say what it writes - never write it when asked for help
    print(__doc__)
    sys.exit(0)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import numpy as np
    from model_kit import (Geo, Model, X, Y, Z, box, curve, loft, on_surface, revolve, rot, slab, span_at, thrown, tube, wing, with_modifiers, write_glb)
except ImportError as e:
    sys.exit(f"{e}: the models are made with Blender as a Python package - pip install bpy (in an environment of its own; the app does not need it)")

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend", "public", "models")
PI = math.pi


def body(top, low, wide):
    """A fuselage from its three outlines, each a curve over x: S(x, angle) -> point (angle 0 to the right, 90 deg up)."""
    def S(x, a):
        t, b = float(top(x)), float(low(x))
        return np.array([x, (t + b) / 2 + (t - b) / 2 * math.sin(a), float(wide(x)) * math.cos(a)])
    return S


def skin(S, xs, seg, mat):
    """The fuselage's skin; its rings start at the side, so a line of colour runs along it."""
    return loft([[S(x, 2 * PI * j / seg) for j in range(seg)] for x in xs], mat)


def fan(n, r0, r1, chord, at, mat, pitch=38, thick=0.0, tip=None):
    """Blades about the x axis: thin, twisted."""
    g = Geo([], [], [])
    for k in range(n):
        rows = []
        for s in (0, .5, 1):
            r, tw, c = r0 + (r1 - r0) * s, math.radians(pitch + 25 * s), chord * (1 - .15 * s)
            rows.append([[u * c * math.cos(tw), r, u * c * math.sin(tw)] for u in (-.5, .5)])
        P = np.array(rows).reshape(-1, 3) @ rot(X, 360 * k / n).T + at
        g = g + Geo(P, [[0, 1, 3, 2], [2, 3, 5, 4]], mat)
    return g


def blade(r, chords, pitch, axis, mats, thick=.12, root=.1, sweep=0.0):
    """One propeller blade from the hub outwards, a real section: chords [(share of the radius, chord)], pitch at the root and the tip."""
    st = []
    for s, c in chords:
        tw = math.radians(pitch[0] + (pitch[1] - pitch[0]) * (s - root) / (1 - root))
        st.append((s, c, tw))
    rings = []
    for s, c, tw in st:
        ring = []
        for u, v in ((.35, 0), (.27, .5), (0, .62), (-.35, .35), (-.65, 0), (-.35, -.18), (0, -.3), (.27, -.3)):
            a, h = u * c, v * c * thick
            along, up = a * math.cos(tw) - h * math.sin(tw), a * math.sin(tw) + h * math.cos(tw)
            ring.append([r * s, up, -(along - sweep * c)] if axis == "y" else [up, r * s, along])
        rings.append(ring)
    return loft(rings, lambda i, j: mats[i])


# ---- an airliner: 37.6 m long, 35.8 m of span

def aircraft():
    m = Model(1.6)
    top = curve([(17.0, -.62), (16.9, -.32), (16.5, .1), (15.9, .46), (15.35, .72), (14.5, 1.42), (13.6, 1.82), (12.4, 2.02), (11, 2.07), (-12, 2.07), (-16, 1.93), (-19.4, 1.62), (-20.6, 1.42)])
    low = curve([(17.0, -.62), (16.9, -.92), (16.5, -1.22), (15.7, -1.55), (14.5, -1.83), (13, -2.0), (11, -2.07), (-7.5, -2.07), (-9.5, -1.85), (-12, -1.25), (-15, -.32), (-18, .45), (-20.6, .95)])
    wide = curve([(17.0, 0), (16.9, .3), (16.5, .66), (15.7, 1.12), (14.5, 1.56), (13, 1.85), (11, 1.975), (-8, 1.975), (-11, 1.86), (-14, 1.48), (-17, .92), (-19.4, .4), (-20.6, .2)])
    S = body(top, low, wide)
    xs = [17.0, 16.97, 16.88, 16.7, 16.4, 16, 15.65, 15.4, 15.15, 14.9, 14.65, 14.4, 14.1, 13.75, 13.3, 12.7, 12, 11, 7, 3, -1, -5, -7.5, -8.8, -10.2, -11.2]
    tail = [-12.2, -13.2, -14.4, -15.8, -17.2, -18.4, -19.6, -20.6]
    seg = 36
    lean = lambda x, a: x + (0 if x > -9 else min(1, (-9 - x) / 2.2) * min(1, (20.6 + x) / 2.5)) * 1.5 * -math.sin(a)       # noqa: E731  the livery's edge leans with the fin
    rings = [[S(lean(x, 2 * PI * j / seg), 2 * PI * j / seg) for j in range(seg)] for x in xs + tail]
    k = xs.index(-11.2)

    def paint(i, j):
        if i >= k:
            return "accent"
        return "grey" if 21 <= j <= 32 and 3 < i else "white"
    m.add(loft(rings, paint), angle=50)
    m.lay(revolve([(-.03, 0), (0, .15), (.02, .155)], S(-20.58, 0) * [1, 1, 0], -X, 14, "dark"))
    band = lambda y0, y1, x0, x1, mat, n=1, lift=.012: on_surface(S, [(x0, ang(x0, y0)), (x1, ang(x1, y0)), (x1, ang(x1, y1)), (x0, ang(x0, y1))], n, max(2, int((y1 - y0) * 6)), lift, mat)       # noqa: E731

    def ang(x, y):
        t, b = float(top(x)), float(low(x))
        return math.asin(max(-1, min(1, (y - (t + b) / 2) / ((t - b) / 2))))
    # the line of the livery under the windows, the cabin's windows, the doors, the cockpit
    for x0, x1 in ((13.2, 11), (11, 3), (3, -5), (-5, -8.8), (-8.8, -11.0)):
        m.lay(band(-.28, -.02, x0, x1, "accent", 2, .008).both())
    m.lay(on_surface(S, [(14.9, ang(14.9, -.3)), (13.2, ang(13.2, -.28)), (13.2, ang(13.2, -.02)), (14.9, ang(14.9, -.27))], 6, 2, .012, "accent").both())
    for q in range(33):
        x = 11.6 - .68 * q
        if abs(x - 1.4) < .4 or x < -10.7:
            continue
        w = .13
        pts = [(x + w * cx, ang(x, .62 + .19 * cy)) for cx, cy in ((1, -.6), (.6, -1), (-.6, -1), (-1, -.6), (-1, .6), (-.6, 1), (.6, 1), (1, .6))]
        P = [S(a, b) + np.array([0, .014 * math.sin(b), .014 * math.cos(b)]) for a, b in pts]
        m.lay(Geo(P, [list(range(8))], "glass").both() if np.dot(np.cross(P[1] - P[0], P[2] - P[0]), Z) > 0 else Geo(P, [list(range(8))[::-1]], "glass").both())
    for x, w in ((12.75, .42), (-10.4, .4), (1.4, .28)):
        lo, hi = (-.75, 1.15) if w > .3 else (-.05, 1.0)
        for a0, a1, b0, b1 in ((-w, w, hi - .035, hi), (-w, w, lo, lo + .035), (-w, -w + .035, lo, hi), (w - .035, w, lo, hi)):
            m.lay(band(b0, b1, x + a1, x + a0, "dark", 1, .018).both())
    for c in ([(15.36, 1.5), (14.72, 1.5), (14.98, .93), (15.5, .98)], [(14.92, .86), (14.45, 1.08), (14.02, .84), (14.6, .56)], [(14.5, .5), (13.95, .77), (13.5, .62), (13.75, .42)]):
        m.lay(on_surface(S, c, 4, 4, .03, "glass").both())
    # the wing: a swept leading edge, a straight inner trailing edge, a blended winglet
    up = lambda deg: np.array([0, math.cos(math.radians(deg)), -math.sin(math.radians(deg))])       # noqa: E731
    W = [(0, (6.0, -1.25, 0), 8.0, .14, up(5)), (2.0, (4.95, -1.12, 2.0), 6.9, .14, up(5)), (6.4, (2.6, -.66, 6.4), 4.35, .12, up(5)), (16.6, (-2.75, .42, 16.6), 1.72, .10, up(6)),
         (17.0, (-2.99, .5, 17.0), 1.6, .10, up(20)), (17.35, (-3.25, .72, 17.32), 1.45, .09, up(48)), (17.65, (-3.55, 1.15, 17.55), 1.28, .09, up(72)), (19.0, (-4.75, 2.75, 17.92), .55, .08, up(80))]
    coat = lambda c, s, t: "metal" if c < .03 and 2.2 < s < 16.6 else "accent" if s > 11.7 else "white" if c > .62 and t else "grey"       # noqa: E731
    fixed, surf = wing(W, [(12.7, 16.4, .74, "accent")], coat, extra=(2.6, 3.4, 4.6, 9.5, 11.7))
    m.add(fixed.both(), angle=45)
    m.surfaces(surf, ["aileron_r"])
    m.surfaces([(surf[0][0].mirrored(), [e * [1, 1, -1] for e in surf[0][1]])], ["aileron_l"])
    for s in (4.0, 8.2, 11.6):                                              # the flaps' fairings
        P, c, _t, _u = span_at(W, s)
        a = P + np.array([-c * .52, -.09 * c ** .5, 0])
        L = c * .72
        m.add(revolve([(0, 0), (.1 * L, .09), (.35 * L, .17), (.7 * L, .13), (L, .01)], a, -X + Y * .02, 10, "white").both())
    # the belly's fairing
    m.add(loft([[(x, -1.5 + h * math.sin(q), w * math.cos(q)) for q in np.arange(24) * PI / 12] for x, h, w in
                ((6.9, .02, .02), (6.2, .5, 1.1), (5, .72, 1.75), (3, .84, 2.1), (0, .86, 2.15), (-2.5, .8, 2.0), (-4.3, .62, 1.5), (-5.6, .3, .8), (-6.2, .02, .02))], "grey"), angle=60)
    # the engines: the cowl in the object's colour with a bare lip, the fan, the core and its cone, the pylon
    e = np.array([0, -2.0, 5.75])
    cowl = [(3.6, .86), (4.6, .93), (5.02, .985), (5.13, 1.045), (5.1, 1.10), (4.85, 1.175), (4.2, 1.25), (3.2, 1.26), (2.2, 1.15), (1.55, 1.0), (1.56, .95), (2.4, .98)]
    eng = revolve(cowl, e, X, 32, lambda i, j: "dark" if i < 1 or i > 9 else "metal" if i < 5 else "accent")
    eng = eng + revolve([(2.3, .74), (1.6, .72), (1.0, .56), (.55, .44), (.56, .38), (.9, .36)], e, X, 20, "metal") + revolve([(.95, .34), (.55, .29), (-.15, .02)], e, X, 14, "dark")
    eng = eng + revolve([(3.85, .92), (3.85, .1)], e, X, 24, "rubber") + revolve([(4.0, .3), (4.25, .2), (4.42, .02)], e, X, 14, "white") + revolve([(2.25, .98), (2.25, .5)], e, X, 20, "rubber")
    m.add(eng.both(), angle=42)
    m.add(fan(20, .26, .91, .33, e + [4.02, 0, 0], "metal", 28).both(), angle=30, outward=False)
    pylon = [(0, (3.9, -1.0, 5.75), 3.9, .07, Z), (1, (2.9, -.62, 5.75), 3.6, .07, Z)]
    m.add(wing(pylon, mat="white", camber=0, grid=(0, .05, .2, .5, .8, 1))[0].both())
    # the tail
    H = [(0, (-15.0, .72, 0), 4.6, .1, Y), (.8, (-15.5, .78, .8), 4.05, .1, Y), (6.1, (-18.75, 1.32, 6.1), 1.45, .09, Y), (6.25, (-18.95, 1.33, 6.25), 1.15, .06, Y)]
    fixed, surf = wing(H, [(1.15, 5.9, .68, "accent")], lambda c, s, t: "metal" if c < .03 else "accent", camber=0, extra=(1.6,))
    m.add(fixed.both())
    m.surfaces(surf, ["elevator_r"])
    m.surfaces([(surf[0][0].mirrored(), [e2 * [1, 1, -1] for e2 in surf[0][1]])], ["elevator_l"])
    V = [(0, (-10.6, 1.55, 0), 8.2, .05, Z), (.75, (-12.6, 2.3, 0), 6.55, .09, Z), (6.4, (-17.0, 7.95, 0), 2.15, .09, Z), (6.6, (-17.35, 8.1, 0), 1.6, .05, Z)]
    fixed, surf = wing(V, [(.95, 6.2, .68, "accent")], lambda c, s, t: "metal" if c < .025 and s > .7 else "accent", camber=0, extra=(1.4,))
    m.add(fixed)
    m.surfaces(surf, ["rudder"], "y")
    for x, y in ((8.2, 1), (-3, 1), (4.5, -1)):                               # antennas
        m.add(wing([(0, (x, y * 2.02, 0), .5, .1, Z), (1, (x - .22, y * 2.38, 0), .24, .1, Z)], mat="white", camber=0, grid=(0, .1, .5, 1))[0])
    m.add(revolve([(-.09, .02), (0, .11), (.09, .02)], (2, 2.08, 0), Y, 10, "red"))
    return m


# ---- a long-endurance UAV: 8.6 m long, 17 m of span, a V tail, a pusher propeller

def uav():
    m = Model(.7)
    top = curve([(4.35, .06), (4.3, .22), (4.1, .37), (3.7, .52), (3.1, .6), (2.3, .58), (1.4, .47), (.4, .41), (-1.5, .37), (-2.8, .31), (-3.5, .24), (-3.75, .2)])
    low = curve([(4.35, .06), (4.3, -.08), (4.1, -.19), (3.6, -.3), (2.8, -.36), (1.0, -.38), (-1, -.36), (-2.5, -.25), (-3.5, -.1), (-3.75, -.05)])
    wide = curve([(4.35, 0), (4.3, .16), (4.1, .29), (3.6, .42), (2.9, .46), (2, .43), (.8, .38), (-1, .35), (-2.6, .27), (-3.5, .17), (-3.75, .13)])
    S = body(top, low, wide)
    xs = [4.35, 4.335, 4.29, 4.2, 4.05, 3.8, 3.5, 3.1, 2.6, 2.1, 1.5, 1.0, 0, -1.0, -1.7, -2.0, -2.6, -3.1, -3.5, -3.75]
    m.add(skin(S, xs, 32, lambda i, j: "accent" if 9 < i < 11 or 14 <= i < 15 else "grey" if 18 <= j < 30 else "white"), angle=50)
    m.lay(on_surface(S, [(3.05, 1.15), (3.05, 1.99), (2.2, 1.95), (2.2, 1.19)], 3, 4, .006, "grey"))          # the satellite antenna's cover
    for x in (2.0, -.9, -1.55):                                              # panels
        m.lay(on_surface(S, [(x, -.2), (x, .95), (x - .02, .95), (x - .02, -.2)], 6, 1, .004, "dark").both())
    up = lambda deg: np.array([0, math.cos(math.radians(deg)), -math.sin(math.radians(deg))])       # noqa: E731
    W = [(0, (.72, .2, 0), 1.3, .15, up(2)), (.36, (.72, .21, .36), 1.28, .15, up(2)), (3.4, (.5, .3, 3.4), .98, .15, up(2)), (8.15, (.2, .5, 8.15), .56, .13, up(3)), (8.35, (.15, .53, 8.35), .5, .12, up(25)),
         (8.5, (.05, .64, 8.47), .42, .11, up(65)), (8.75, (-.16, .95, 8.56), .22, .1, up(78))]
    coat = lambda c, s, t: "accent" if s > 6.2 else "dark" if c < .02 else "grey" if .72 < c and s < 4.2 else "white"       # noqa: E731
    fixed, surf = wing(W, [(4.5, 7.9, .72, "accent")], coat, extra=(.6, 1.0, 2.2, 4.2, 6.2), camber=.035)
    m.add(fixed.both(), angle=45)
    m.surfaces(surf, ["aileron_r"])
    m.surfaces([(surf[0][0].mirrored(), [e * [1, 1, -1] for e in surf[0][1]])], ["aileron_l"])
    # the V tail, 38 degrees up: its rear halves are the two "elevators"
    c, s = math.cos(math.radians(38)), math.sin(math.radians(38))
    out, n = np.array([0, s, c]), np.array([0, c, -s])
    base = np.array([-2.35, .14, .05])
    V = [(q, tuple(base + out * q - X * back), ch, .1, n) for q, back, ch in ((0, 0, .95), (.25, .1, .9), (1.75, .62, .55), (1.85, .72, .42))]
    fixed, surf = wing(V, [(.32, 1.68, .64, "accent")], lambda a, q, t: "dark" if a < .02 else "accent", camber=0)
    m.add(fixed.both())
    m.surfaces(surf, ["elevator_r"])
    m.surfaces([(surf[0][0].mirrored(), [e * [1, 1, -1] for e in surf[0][1]])], ["elevator_l"])
    m.add(wing([(0, (-2.4, -.15, 0), .95, .09, Z), (.55, (-2.85, -.72, 0), .5, .08, Z)], mat="accent", camber=0)[0])
    # the engine: an intake on its back, louvres, two exhausts, the spinner and the propeller
    ring = lambda x, h, w, y: [(x, y + h * math.sin(a), w * math.cos(a)) for a in np.arange(16) * PI / 8]       # noqa: E731
    m.add(loft([ring(-1.72, .085, .13, .47), ring(-1.66, .115, .165, .47), ring(-1.8, .13, .18, .46), ring(-2.3, .13, .17, .37), ring(-3.0, .06, .1, .25)], lambda i, j: "metal" if i < 1 else "white"), angle=50)
    m.lay(Geo(ring(-1.735, .1, .145, .47), [list(range(16))[::-1]], "rubber"))
    for q in range(4):
        x = -2.75 - .13 * q
        m.lay(on_surface(S, [(x, -.1), (x, .5), (x - .05, .5), (x - .05, -.1)], 3, 1, .006, "rubber").both())
    m.add(tube([(-3.05, -.08, .17), (-3.25, -.12, .26), (-3.5, -.13, .29)], .045, 10, "metal").both())
    m.add(revolve([(0, .19), (.05, .19), (.05, .1)], (-3.74, .075, 0), -X, 20, "dark"))
    g = revolve([(.0, .165), (.1, .165), (.22, .13), (.34, .07), (.4, .005)], (0, 0, 0), -X, 20, "accent", True)
    one = blade(.98, [(.1, .1), (.2, .15), (.45, .19), (.7, .16), (.88, .11), (.98, .07), (1, .03)], (58, 18), "x", ["rubber"] * 5 + ["accent"])
    for q in range(3):
        g = g + one.moved((-.09, 0, 0), rot(X, 120 * q))
    m.add(g, "prop")
    m.hinge("prop", at=(-3.8, .075, 0), own=True)
    # the camera ball under the nose, its windows; a pitot, blades, lights
    m.add(revolve([(.0, .2), (.09, .205), (.12, .19)], (3.05, -.3, 0), -Y, 20, "grey"))
    ball = np.array([3.05, -.52, 0])
    m.add(revolve([(-.21, .005), (-.19, .09), (-.14, .155), (-.07, .197), (0, .21), (.07, .197), (.14, .155), (.19, .09), (.21, .005)], ball, Z, 20, "dark"))
    look = np.array([math.cos(.35), -math.sin(.35), 0])
    for y, z, r in ((.045, .065, .062), (-.05, .06, .042), (0, -.07, .075)):
        c0 = ball + look * math.sqrt(.21 ** 2 - y * y - z * z) + np.cross(Z, look) * y + Z * z
        m.add(revolve([(-.03, r + .012), (.012, r + .012), (.012, r)], c0, look, 14, "metal"))
        m.lay(revolve([(.006, r), (.012, .001)], c0, look, 14, "glass"))
    m.add(tube([(4.28, .1, 0), (4.85, .1, 0)], (.014, .009), 8, "metal"))
    for x, y in ((.9, 1), (-1.1, 1), (.2, -1), (-1.2, -1)):
        y0 = float((top if y > 0 else low)(x))
        m.add(wing([(0, (x, y0 - .02 * y, 0), .2, .1, Z), (1, (x - .1, y0 + .2 * y, 0), .1, .1, Z)], mat="dark", camber=0, grid=(0, .1, .5, 1))[0])
    m.add(revolve([(-.03, .01), (0, .04), (.04, .01)], (-.4, .41, 0), Y, 10, "red"))
    return m


# ---- a professional quadrotor: 0.9 m between its motors

def drone():
    m = Model(.07)
    # the shell: a smooth body, its lid in the object's colour
    n = 28
    pow_ = lambda v, e: math.copysign(abs(v) ** e, v)       # noqa: E731
    prof = [(.235, .004, .004, .0), (.232, .018, .03, .0), (.215, .034, .055, .001), (.18, .048, .078, .004), (.12, .060, .094, .007), (.04, .066, .1, .008), (-.06, .066, .1, .008), (-.14, .06, .094, .006), (-.19, .05, .083, .003),
            (-.215, .036, .066, .0), (-.222, .004, .02, .0)]
    ring = lambda x, h, w, y: [(x, y + h * pow_(math.sin(2 * PI * j / n), .72), w * pow_(math.cos(2 * PI * j / n), .72)) for j in range(n)]       # noqa: E731
    m.add(loft([ring(*q) for q in prof], lambda i, j: "accent" if 2 <= j <= 11 and 1 <= i <= 8 else "dark"), angle=55)
    m.add(box((-.16, .064, 0), (.1, .028, .105), "dark", .009))                                # the battery's back and its light
    m.add(box((-.2105, .064, 0), (.004, .006, .06), "lamp"))
    m.add(revolve([(0, .034), (.012, .034), (.02, .029), (.022, .002)], (-.02, .073, 0), Y, 24, "white"))   # the satellite antenna
    for z in (.03, -.03):                                                                       # two eyes in front
        m.add(revolve([(-.02, .013), (.004, .013), (.004, .009), (-.002, .009)], (.226, .012, z), X, 14, "dark"))
        m.lay(revolve([(.0, .0095), (.001, .0005)], (.226, .012, z), X, 14, "glass"))
    u0 = .1
    for k, (sx, sz) in enumerate(((1, 1), (-1, -1), (1, -1), (-1, 1)), 1):                      # the usual X: 1 front right, 2 rear left, 3 front left, 4 rear right
        d = np.array([sx, 0, sz]) / math.sqrt(2)
        P = lambda r, y: d * r + Y * y       # noqa: E731,B023
        m.add(tube([P(.07, .012), P(.135, .014), P(.15, .014)], (.026, .024, .024), 12, "dark"))    # the root's joint, the arm's painted sleeve, the bare carbon
        m.add(tube([P(.147, .014), P(.152, .014), P(.35, .02), P(.355, .02)], (.019, .021, .0185, .0165), 12, "accent"))
        m.add(tube([P(.35, .02), P(.45, .022)], .0155, 12, "rubber"))
        at = P(.452, 0)
        m.add(revolve([(-.012, .004), (-.012, .024), (-.004, .031), (.04, .031), (.046, .029), (.046, .004)], at, Y, 20, "dark"))       # the mount, the motor's can with its slots
        m.add(revolve([(.046, .024), (.047, .0275), (.064, .0275), (.069, .023), (.071, .009)], at, Y, 20, lambda i, j: "rubber" if i == 1 and j % 2 else "metal"))
        m.lay(revolve([(-.0125, .012), (-.013, .0005)], at, Y, 12, "red" if sx < 0 else "lamp"))   # its light: white in front, red behind
        g = revolve([(-.006, .012), (.004, .013), (.010, .010), (.012, .001)], (0, 0, 0), Y, 16, "metal", True)
        one = blade(.262, [(.04, .016), (.12, .020), (.24, .033), (.45, .032), (.7, .026), (.86, .020), (.96, .013), (1, .005)], (20, 7), "y", ["rubber"] * 5 + ["accent"] * 2, .13, .04)
        if k > 2:                                                                               # neighbours turn opposite ways: their blades are mirrored
            one = one.mirrored()
        g = (g + one + one.moved(turn=rot(Y, 180))).moved(turn=rot(Y, 28 * sx * sz + (90 if sx < 0 else 0)))
        m.add(g, f"rotor_{k}", 50)
        m.hinge(f"rotor_{k}", at=at + Y * .078, own=True)
    for z in (1, -1):                                                                           # the landing gear: two carbon T's with rubber feet
        m.add(tube([(-.005, -.03, .062 * z), (-.005, -.21, .135 * z)], (.0095, .0085), 10, "rubber"))
        m.add(revolve([(-.0, .014), (.03, .0135), (.036, .01)], (-.005, -.035, .0645 * z), np.array([0, -.18, .073 * z]), 12, "dark"))
        m.add(tube([(-.15, -.205, .135 * z), (-.13, -.213, .135 * z), (.12, -.213, .135 * z), (.14, -.205, .135 * z)], .0085, 10, "rubber"))
        for x in (-.12, .11):
            m.add(tube([(x - .02, -.213, .135 * z), (x + .02, -.213, .135 * z)], .0125, 10, "dark"))
        m.add(box((-.005, -.205, .135 * z), (.03, .022, .02), "dark", .004))
    # the camera on its gimbal: a damped plate, a yoke that holds it from the side, the lens
    m.add(box((.135, -.062, 0), (.075, .008, .075), "dark", .003))
    for sx in (1, -1):
        for sz in (1, -1):
            m.add(revolve([(0, .005), (.006, .0075), (.012, .005)], (.135 + .027 * sx, -.076, .027 * sz), Y, 10, "rubber"))
    m.add(revolve([(0, .021), (.02, .021), (.024, .017)], (.135, -.079, 0), -Y, 18, "metal", True))
    m.add(tube([(.135, -.103, 0), (.118, -.108, .035), (.118, -.112, .052), (.122, -.13, .056), (.135, -.147, .056)], .0085, 10, "metal"))
    m.add(revolve([(-.012, .017), (.004, .017), (.006, .014)], (.137, -.147, .054), Z, 16, "metal", True))
    m.add(box((.14, -.147, 0), (.062, .058, .078), "dark", .011, 3))
    m.add(revolve([(0, .025), (.022, .0245), (.026, .022), (.024, .018), (.016, .016)], (.17, -.147, -.008), X, 22, "rubber"))
    m.add(revolve([(.0175, .0165), (.021, .010), (.0225, .0005)], (.17, -.147, -.008), X, 18, "glass"))
    m.lay(revolve([(0, .0075), (.001, .0003)], (.1716, -.137, .029), X, 12, "glass"))
    return m


# ---- a missile: 5 m, controlled by its tail

def missile():
    m = Model(.22)
    r = .17
    og = [(2.5, .012), (2.485, .022), (2.44, .038), (2.35, .062), (2.2, .092), (2.0, .122), (1.8, .145), (1.6, .16), (1.42, .1685), (1.3, r)]
    prof = og + [(1.27, r), (1.262, r - .004), (1.25, r), (.95, r), (.8, r), (.35, r), (-.35, r), (-.95, r), (-1.0, r), (-1.008, r - .004), (-1.016, r), (-1.62, r), (-1.628, r - .004), (-1.636, r), (-2.38, r), (-2.44, .160), (-2.44, .128)]
    seam = {10, 11, 18, 19, 22, 23}

    def paint(i, j):
        if i < 9:
            return "grey"
        return "dark" if i in seam else "accent" if i == 13 or 20 <= i < 22 else "metal" if i >= 25 else "white"
    m.add(revolve(prof, (0, 0, 0), X, 36, paint), angle=40)
    m.add(revolve([(-2.44, .128), (-2.42, .118), (-2.2, .06), (-2.12, .045)], (0, 0, 0), X, 24, "rubber"), angle=60)
    m.lay(revolve([(-2.13, .046), (-2.131, .001)], (0, 0, 0), X, 16, "rubber"))
    for a in (45, 225):                                                     # the cable duct along its side, its ends faired
        g = loft([[(x, r - .012 + h * math.sin(q), w * math.cos(q)) for q in np.linspace(-.3, PI + .3, 8)] for x, h, w in
                  ((.86, .002, .01), (.7, .026, .032), (-1.5, .026, .032), (-1.66, .002, .01))], "grey")
        m.add(g.moved(turn=rot(X, a)))
    for x in (.55, -.75):                                                   # hangers
        m.add(box((x, r + .012, 0), (.09, .034, .045), "metal", .006, 1))
    for a in range(4):                                                      # four long wings, swept in front
        w = wing([(0, (.36, r - .02, 0), 1.15, .035, Z), (.24, (-.12, r + .22, 0), .67, .035, Z), (.26, (-.17, r + .24, 0), .6, .02, Z)], mat="white", camber=0, grid=(0, .03, .12, .5, .88, 1))[0]
        m.add(w.moved(turn=rot(X, 90 * a)), angle=20)
    F = [(0, (-1.78, r + .012, 0), .50, .07, Z), (.33, (-1.99, r + .35, 0), .27, .06, Z), (.345, (-2.02, r + .365, 0), .22, .03, Z)]
    fin = wing(F, mat="accent", camber=0, grid=(0, .03, .15, .45, .8, 1))[0]
    pin = revolve([(0, .03), (.02, .03)], (-2.02, r - .008, 0), Y, 14, "metal", True)
    hinge = np.array([-2.02, 0, 0])
    m.add((fin + pin) + (fin + pin).moved(turn=rot(X, 180)), "rudder", 25)       # the upper and the lower fin turn together
    m.hinge("rudder", at=hinge)
    for name, a, s in (("elevator_r", 90, 1), ("elevator_l", -90, -1)):
        m.add((fin + pin).moved(turn=rot(X, a)), name, 25)
        m.hinge(name, at=hinge + Z * s * (r + .01))
    for a in range(4):                                                      # the fins' actuators under small covers
        m.add(loft([[(x, r - .01 + h * math.sin(q), w * math.cos(q)) for q in np.linspace(0, PI, 7)] for x, h, w in ((-1.66, .003, .02), (-1.76, .02, .05), (-2.28, .02, .05), (-2.37, .003, .03))], "dark").moved(turn=rot(X, 90 * a)))
    return m


def target():
    """What is flown at, whatever it is: a ball two metres across, ringed as a target is - it says "the target", and claims no aircraft's
    shape. A stub at the back keeps its direction."""
    m = Model(.6)
    a = np.linspace(0, PI, 41)
    prof = [(math.cos(q), max(.001, math.sin(q))) for q in a]
    m.add(revolve(prof, (0, 0, 0), X, 48, lambda i, j: "accent" if (i // 5) % 2 == 0 else "white"), angle=60)
    m.add(revolve([(-.96, .1), (-1.35, .1), (-1.38, .07), (-1.38, .001)], (0, 0, 0), X, 20, "dark"), angle=30)
    return m


from make_models_ground import ship, vehicle  # noqa: E402

KINDS = {"aircraft": aircraft, "uav": uav, "drone": drone, "missile": missile, "ship": ship, "vehicle": vehicle, "target": target}


def main():
    os.makedirs(OUT, exist_ok=True)
    for name in [a for a in sys.argv[1:] if a in KINDS] or KINDS:
        path = os.path.join(OUT, f"{name}.glb")
        n = write_glb(KINDS[name]().built(), path)
        print(f"{name}: {n} triangles, {os.path.getsize(path) / 1024:.0f} KB", flush=True)


if __name__ == "__main__":
    main()
