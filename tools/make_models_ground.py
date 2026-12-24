"""The ship and the car of tools/make_models.py (see there: the axes, the parts that move, the accent). Run that one."""
import math

import numpy as np

from model_kit import Geo, Model, X, Y, Z, box, curve, landed, loft, revolve, rot, slab, thrown, tube, with_modifiers

PI = math.pi


def strip(target, line, width, way, lift, mat, across=None):
    """A thin line of a door or a lid, thrown on the body: `line` points, `width` across it."""
    L = np.asarray(line, float)
    far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))]
    L = np.column_stack([np.interp(np.linspace(0, far[-1], max(len(L), int(far[-1] / .09) + 2)), far, c) for c in L.T])
    d = np.gradient(L, axis=0)
    way = np.asarray(way, float)
    side = np.cross(d, way) if across is None else np.broadcast_to(across, d.shape)
    side = side / np.linalg.norm(side, axis=1, keepdims=True) * width / 2
    return thrown(target, np.stack([L - side, L + side], axis=1), way, lift, mat)


# ---- a car: a crossover of 4.55 m

def vehicle():
    m = Model(.42)
    # half of each section, floor to roof: (x, y, z) of ten points; the glass is the panels between the pillars
    def row(x, *p, top=None):
        P = [(x, y, z) for y, z in p]
        if top:
            P[7:] = [np.array(q, float) for q in top]
        return [np.array(q, float) for q in P]
    R = [
        row(2.27, (.25, 0), (.25, .56), (.33, .68), (.48, .73), (.61, .735), (.725, .70), (.785, .63), (.82, .46), (.84, .28), (.85, 0)),
        row(2.13, (.23, 0), (.23, .72), (.29, .83), (.48, .875), (.66, .875), (.80, .845), (.875, .775), (.925, .58), (.95, .36), (.965, 0)),
        row(1.72, (.22, 0), (.22, .74), (.27, .875), (.49, .915), (.70, .925), (.865, .90), (.945, .83), (.995, .63), (1.02, .4), (1.035, 0)),
        row(1.06, (.22, 0), (.22, .74), (.27, .88), (.49, .91), (.71, .93), (.905, .905), (1.0, .84), (0, 0), (0, 0), (0, 0), top=[(1.0, 1.055, .75), (1.07, 1.085, .45), (1.11, 1.095, 0)]),
        row(.42, (.22, 0), (.22, .74), (.27, .88), (.49, .905), (.715, .93), (.925, .91), (1.025, .85), (0, 0), (0, 0), (0, 0), top=[(.16, 1.50, .625), (.21, 1.565, .43), (.25, 1.59, 0)]),
        row(-.30, (.22, 0), (.22, .74), (.27, .88), (.49, .905), (.72, .93), (.935, .91), (1.04, .85), (1.565, .635), (1.63, .44), (1.655, 0)),
        row(-.40, (.22, 0), (.22, .74), (.27, .88), (.49, .905), (.72, .93), (.937, .91), (1.042, .85), (1.567, .635), (1.632, .44), (1.657, 0)),
        row(-1.22, (.22, 0), (.22, .74), (.28, .88), (.50, .915), (.735, .935), (.955, .91), (1.07, .845), (1.55, .62), (1.615, .43), (1.64, 0)),
        row(-1.74, (.23, 0), (.23, .74), (.29, .87), (.51, .915), (.75, .93), (.97, .90), (1.10, .825), (0, 0), (0, 0), (0, 0), top=[(-1.76, 1.50, .595), (-1.78, 1.568, .42), (-1.79, 1.592, 0)]),
        row(-2.05, (.25, 0), (.25, .74), (.31, .85), (.52, .895), (.765, .905), (.98, .87), (1.105, .795), (0, 0), (0, 0), (0, 0), top=[(-1.98, 1.455, .575), (-2.04, 1.51, .41), (-2.07, 1.53, 0)]),
        row(-2.21, (.28, 0), (.28, .70), (.34, .81), (.53, .855), (.76, .86), (.97, .82), (1.07, .755), (0, 0), (0, 0), (0, 0), top=[(-2.225, 1.085, .60), (-2.25, 1.095, .42), (-2.26, 1.10, 0)]),
        row(-2.29, (.33, 0), (.33, .60), (.39, .72), (.54, .775), (.74, .78), (.90, .74), (.965, .67), (.99, .52), (1.0, .36), (1.005, 0))]
    for p in R:                                                              # the glass is lower than it was drawn: a crossover, not a van
        for q in p:
            q[1] = q[1] if q[1] < 1.03 else 1.03 + (q[1] - 1.03) * .80
    rings = [[*p, *[q * [1, 1, -1] for q in p[8:0:-1]]] for p in R]

    def paint(i, j):
        j = j if j < 9 else 17 - j
        return "rubber" if j < 2 else "accent"
    g = loft(rings, paint)
    g.m[-2:] = ["accent", "accent"]

    def crease(a, b, mats):
        if len(mats) > 1:
            return .5
        lo = min(a[1], b[1])
        return .35 if abs(a[2]) > .8 and abs(b[2]) > .8 and abs(a[0] - b[0]) > .05 and .68 < lo < .78 else .3 if abs(a[2]) > .7 and .98 < lo < 1.12 and abs(a[0] - b[0]) > .05 else 0
    whole = with_modifiers(g, ("SUBSURF", {"levels": 2}), ("DECIMATE", {"ratio": .32}), crease=crease)
    wells = Geo([], [], [])
    for x in (1.40, -1.38):
        wells = wells + revolve([(.52, .405), (1.3, .405)], (x, .345, 0), Z, 32, "rubber", True).both()
    shell = with_modifiers(whole, ("BOOLEAN", {"object": wells, "operation": "DIFFERENCE", "solver": "EXACT", "material_mode": "TRANSFER"}))
    m.add(shell, angle=32)
    side = lambda pts, w, lift=.003, mat="rubber": m.lay(strip(whole, pts, w, -Z, lift, mat).both())       # noqa: E731
    P = lambda x, y: (x, y, 1.6)       # noqa: E731
    # the wheel arches' and the sills' cladding
    for x in (1.40, -1.38):
        rows = []
        for a in np.radians(np.linspace(-5, 185, 21)):
            c, s = math.cos(a), math.sin(a)
            at = lambda r: landed(whole, (x + r * c, .345 + r * s, 1.6), -Z)       # noqa: E731,B023
            p, q = at(.402), at(.452)
            rows.append([p - Z * .10, p + Z * .016, (p + q) / 2 + Z * .02, q + Z * .012, q - Z * .01])
        m.add(loft(rows, "dark", caps=False, closed=False).both(), angle=50, outward=False)
    sill = [[(x, y, 1.6) for x in np.linspace(.94, -.92, 9)] for y in (.265, .33, .43)]
    m.lay(thrown(whole, sill, -Z, .014, "dark").both())
    # the windows: one dark band with its panes, the screens in their black edges
    low = curve([(1.0, 1.035), (.0, 1.062), (-1.2, 1.092), (-1.95, 1.125)])
    high = curve([(.90, 1.052), (.80, 1.112), (.62, 1.205), (.40, 1.305), (.20, 1.376), (.0, 1.408), (-.40, 1.426), (-1.0, 1.420), (-1.5, 1.392), (-1.72, 1.345), (-1.84, 1.25), (-1.92, 1.135)])

    def pane(x0, x1, inn, lift, mat, n):
        rows = [[(x, y, 1.6) for y in np.linspace(low(x) + inn, max(low(x) + inn + .004, high(x) - inn), 7)] for x in np.linspace(x0, x1, n)]
        m.lay(thrown(whole, rows, -Z, lift, mat).both())
    pane(.90, -1.92, 0, .009, "rubber", 33)
    for x0, x1, n in ((.80, -.30, 15), (-.40, -1.14, 9), (-1.20, -1.83, 10)):
        pane(x0, x1, .017, .014, "glass", n)
    for edge, lift, mat in ((0, .007, "rubber"), (.03, .012, "glass")):
        w = 1 - edge * 1.4
        rows = [[(x0 + (x1 - x0) * q - bow * (z / .7) ** 2, 3, z * w * (.735 + (.565 - .735) * q) / .7) for z in np.linspace(-.7, .7, 13)] for q in np.linspace(edge * .7, 1 - edge * .7, 9) for x0, x1, bow in ((1.085, .285, .075),)]
        m.lay(thrown(whole, rows, -Y, lift, mat))
        rows = [[(-3, y, z * w * (.63 - .10 * (y - 1.09) / .29)) for z in np.linspace(-1, 1, 11)] for y in np.linspace(1.09 + edge * .5, 1.38 - edge * .5, 6)]
        m.lay(thrown(whole, rows, X, lift, mat))
    # doors: their lines, handles, a chrome-dark line under the glass
    w = .009
    side([P(.93, .45), P(.95, .62), P(.93, .82), P(.90, .985)], w)
    side([P(-.35, .45), P(-.35, .62), P(-.35, .82), P(-.35, 1.02)], w)
    side([P(-.98, .62), P(-1.10, .78), P(-1.24, .92), P(-1.27, 1.045)], w)
    side([P(x, .452 + 0 * x) for x in np.linspace(.93, -.9, 9)], w)
    for x in (-.17, -1.05):
        m.add(box((x, .905, .925), (.17, .022, .03), "metal", .008, 1).both())
    f = [[(x, y, 1.6) for x in (1.99, 1.90)] for y in (.60, .645)]
    m.lay(thrown(whole, f, -Z, .004, "lamp").both())                               # a side repeater
    # the bonnet's and the tailgate's lines
    down = lambda pts, w=.009: m.lay(strip(whole, pts, w, -Y, .003, "rubber"))       # noqa: E731
    for s in (1, -1):
        down([(x, 2.2, z * s) for x, z in ((2.0, .60), (1.7, .70), (1.35, .755), (1.05, .77))])
    m.lay(strip(whole, [(-3, y, .67) for y in np.linspace(.62, 1.02, 5)], .009, X, .003, "rubber").both())
    m.lay(strip(whole, [(-3, .62, z) for z in np.linspace(-.67, .67, 9)], .009, X, .003, "rubber", across=Y))
    # the face: slim lamps with a bright line, the grille, the lower intake, the plate
    def front(y0, y1, z0, z1, mat, lift, n=5, slope=0.0, way=(-1, 0, 0), x=3.0, narrow=0.0):
        rows = [[(x, y + slope * (z - z0), z) for z in np.linspace(z0 + narrow * k, z1 - narrow * k, n)] for k, y in enumerate((y0, (y0 + y1) / 2, y1))]
        return thrown(whole, rows, np.array(way, float), lift, mat)
    wrap = (-1, 0, -.45)
    m.lay(front(.665, .755, .74, 1.13, "glass", .006, 7, .07, wrap).both())
    m.lay(front(.725, .742, .75, 1.12, "lamp", .010, 7, .07, wrap).both())
    for q in (.80, .91, 1.02):
        m.lay(front(.682, .712, q, q + .06, "lamp", .010, 2, .07, wrap).both())
    m.lay(front(.475, .655, -.43, .43, "rubber", .005, 9, narrow=.0))
    for y in (.50, .535, .57, .605, .64):
        m.lay(front(y - .006, y + .006, -.42, .42, "metal", .012, 9))
    m.lay(front(.30, .425, -.56, .56, "rubber", .008, 13, narrow=.02))
    m.lay(front(.275, .30, -.42, .42, "metal", .014, 7))
    m.add(box((2.292, .455, 0), (.012, .085, .40), "lamp", .003, 1))
    m.add(revolve([(0, .045), (.008, .042), (.009, .03)], (2.268, .72, 0), X, 20, "metal", True))
    # the back: one line of light, the bumper, the plate, the diffuser
    back = lambda y0, y1, z0, z1, mat, lift, n=7, way=(1, 0, 0): thrown(whole, [[(-3, y, z) for z in np.linspace(z0, z1, n)] for y in (y0, (y0 + y1) / 2, y1)], np.array(way, float), lift, mat)       # noqa: E731
    m.lay(back(.865, .945, .70, 1.17, "red", .008, 8, (1, 0, -.45)).both())
    m.lay(back(.895, .915, -.45, .45, "red", .008))
    m.lay(back(.36, .53, -.70, .70, "dark", .010, 11))
    m.lay(back(.345, .40, -.42, .42, "metal", .018, 7))
    m.add(box((-2.292, .70, 0), (.012, .105, .48), "lamp", .003, 1))
    # mirrors, roof rails, the fin of the antenna, a wiper, the spoiler
    glass = with_modifiers(box((.78, 1.07, 1.005), (.15, .155, .24), "accent"), ("SUBSURF", {"levels": 2}), ("DECIMATE", {"ratio": .5}), crease=lambda a, b, c: .2)
    m.add((glass + box((.78, 1.015, .885), (.06, .035, .12), "rubber", .01, 1) + box((.722, 1.07, 1.005), (.012, .08, .13), "glass", .004, 1)).both())
    roof = lambda x, z, lift: landed(whole, (x, 3, z), -Y, lift)       # noqa: E731
    m.add(tube([roof(x, .50, h) for x, h in ((.02, -.01), (-.06, .032), (-.5, .038), (-1.0, .038), (-1.5, .032), (-1.6, -.01))], .013, 6, "metal").both())
    m.add(loft([[roof(x, 0, 0) + Y * y + Z * z for y, z in ((-.01, .02), (h, .004), (h, -.004), (-.01, -.02))] for x, h in ((-1.50, .004), (-1.60, .03), (-1.68, .06), (-1.71, .055))], "rubber"))
    edge = [roof(-1.80, z, .004) for z in (-.5, -.4, -.2, 0, .2, .4, .5)]
    m.add(loft([[p, p + [-.26, -.042, 0], p + [-.255, -.064, 0], p + [0, -.03, 0]] for p in edge], "accent"), angle=30)
    for z0, z1 in ((.10, -.50), (.62, .06)):
        m.lay(strip(whole, [(1.0 - .12 * k / 4, 2.2, z0 + (z1 - z0) * k / 4) for k in range(5)], .018, -Y, .012, "rubber"))
    # the wheels: a tyre, a machined rim of five double spokes, the brake's disc behind them
    tyre = revolve([(-.10, .222), (-.118, .28), (-.108, .322), (-.085, .337), (-.034, .34), (-.03, .332), (.03, .332), (.034, .34), (.085, .337), (.108, .322), (.118, .28), (.10, .222)], (0, 0, 0), Z, 26, "rubber")
    rim = revolve([(.10, .222), (.106, .226), (.108, .218), (.098, .209), (.03, .196), (-.08, .2)], (0, 0, 0), Z, 28, lambda i, j: "metal" if i < 4 else "dark")
    wheel = tyre + rim + revolve([(-.02, .165), (.0, .165), (.0, .05)], (0, 0, 0), Z, 24, "metal") + revolve([(-.085, .2), (-.08, .02)], (0, 0, 0), Z, 20, "rubber")
    wheel = wheel + revolve([(.0, .055), (.074, .05), (.086, .036), (.088, .001)], (0, 0, 0), Z, 16, "metal")
    for k in range(5):
        for a in (-.17, .17):
            d0, d1 = 2 * PI * k / 5 + a * 1.1, 2 * PI * k / 5 + a
            sp = []
            for r, an, wd, z1, dp in ((.035, d0, .017, .082, .03), (.12, (d0 + d1) / 2, .013, .086, .025), (.212, d1, .016, .101, .03)):
                u, v = np.array([math.cos(an), math.sin(an), 0]), np.array([-math.sin(an), math.cos(an), 0])
                sp.append([u * r - v * wd * 1.15 + Z * (z1 - dp), u * r - v * wd * .8 + Z * z1, u * r + v * wd * .8 + Z * z1, u * r + v * wd * 1.15 + Z * (z1 - dp)])
            wheel = wheel + loft(sp, "metal")
    for n, x, s in (("fl", 1.40, -1), ("fr", 1.40, 1), ("rl", -1.38, -1), ("rr", -1.38, 1)):
        m.add(wheel if s > 0 else wheel.mirrored(), "wheel_" + n, 35)
        m.hinge("wheel_" + n, at=(x, .34, .79 * s), own=True)
    return m


# ---- a ship: a patrol and support vessel of 62 m, floating on y = 0

def ship():
    m = Model(3.2, 50)
    edge = curve([(-30, 2.75), (-10, 2.75), (-6, 2.9), (-2, 4.6), (1, 5.25), (12, 5.5), (22, 6.1), (31.6, 7.0)])      # the top of the side
    deck = curve([(-30, 2.55), (-7, 2.55), (-6.9, 4.45), (12, 4.6), (22, 5.1), (31.6, 5.9)])
    bd = curve([(-30, 4.75), (-20, 5.15), (0, 5.35), (11, 5.15), (18, 4.35), (24, 3.0), (28.5, 1.45), (30.8, .5), (31.6, .06)])
    bw = curve([(-30, 4.45), (-20, 4.95), (0, 5.15), (9, 4.6), (16, 3.2), (22, 1.75), (27, .7), (30.5, .12), (31.6, .03)])
    keel = curve([(-30, -.9), (-24, -1.6), (-14, -2.6), (20, -2.7), (31.6, -2.5)])
    rake = curve([(-30, 0), (10, 0), (20, 1.3), (28, 4.2), (31.6, 5.8)])

    def side(q, y):
        """A point of the right side: q along the deck, y up."""
        t, k = float(edge(q)), float(keel(q))
        w0, w1 = float(bw(q)), float(bd(q))
        w = w0 + (w1 - w0) * max(0, y / t) ** 1.25 if y >= 0 else w0 * (1 - (y / k) ** 3.2) ** (1 / 2.2) if y > k else 0
        return np.array([q - float(rake(q)) * (t - y) / (t - k), y, w])
    qs = [-30, -28, -24, -19, -13, -9, -6, -4, -2, 0, 3, 7, 11, 14.5, 17.5, 20.5, 23, 25.5, 27.7, 29.4, 30.6, 31.3, 31.6]
    rings = []
    for q in qs:
        t, k = float(edge(q)), float(keel(q))
        ys = [t, t - .32, (t + .45) / 2 + .3, .45, 0.0, k * .35, k * .7, k * .92, k]
        r = [side(q, y) for y in ys]
        rings.append(r + [p * [1, 1, -1] for p in r[-2::-1]])
    n = len(rings[0])

    def paint(i, j):
        j = min(j, n - 2 - j)
        return "white" if j == 0 or j == 3 else "accent" if j < 3 else "dark"
    hull = loft(rings, paint, closed=False)
    m.add(hull, angle=40)
    flat = lambda q0, q1, y, inset, mat, k=9: Geo([p for q in np.linspace(q0, q1, k) for p in ((q, y(q), max(.02, w_at(q, y(q)) - inset)), (q, y(q), -max(.02, w_at(q, y(q)) - inset)))],       # noqa: E731
                                                 [[2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2] for i in range(k - 1)], mat)

    def w_at(x, y):                                                       # the half width at a place x (the bow leans)
        q = x
        for _ in range(6):
            q += x - side(min(q, 31.6), y)[0]
        return float(side(min(q, 31.6), y)[2])
    up = lambda g: Geo(g.v, [f if np.cross(g.v[f[1]] - g.v[f[0]], g.v[f[2]] - g.v[f[0]])[1] > 0 else f[::-1] for f in g.f], g.m)       # noqa: E731
    m.lay(up(flat(-29.98, -6.9, deck, .03, "grey")))
    m.lay(up(flat(-7, 31.0, deck, .03, "grey", 16)))
    for s in (1, -1):                                                      # the cap on the side, all along
        m.add(tube([side(q, float(edge(q))) * [1, 1, s] + Y * .02 for q in qs], .08, 4, "white", caps=False))
    m.add(tube([(-30, 2.77, -4.75), (-30, 2.77, 4.75)], .075, 6, "white"))
    for q0 in (21.6, 20.5):                                                # two slanted stripes at the bow, white on the hull's colour
        w = .8 if q0 > 21 else .32
        rows = [[(q0 + a - .55 * y, y, 9 * 1.0) for y in (.6, 1.8, 3.0, 4.2, 5.2)] for a in (0, w)]
        m.lay(thrown(hull, rows, -Z, .05, "white").both())
    for x in np.arange(-3, 17, 2.4):                                       # portholes and the anchors
        p = landed(hull, (x, 3.4, 9), -Z, .03)
        m.lay(revolve([(.02, .2), (.025, .001)], p, Z, 8, "glass").both())
        m.add(revolve([(-.03, .28), (.03, .2)], p, Z, 8, "metal").both())
    p = landed(hull, (25.2, 3.5, 9), -Z, .02)
    m.add((box(p, (.9, .16, .2), "dark", .05, 1) + box(p + [0, .5, .06], (.14, 1.0, .16), "dark", .03, 1) + box(p + [0, 1.0, 0], (.6, .5, .12), "rubber", .05, 1)).both())

    def house(x0, x1, w, y0, y1, front=.0, aft=.0, inn=.12, cut=.9, mat="white", bevel=.09):
        """A deck house: its corners cut in front, its sides leaning in."""
        ring = lambda y, a, b, z: [(a, y, -z), (b - cut, y, -z), (b, y, -z + cut * 1.1), (b, y, z - cut * 1.1), (b - cut, y, z), (a, y, z)]       # noqa: E731
        return with_modifiers(loft([ring(y0, x0, x1, w), ring(y1, x0 + aft, x1 - front, w - inn)], mat), ("BEVEL", {"width": bevel, "segments": 1, "limit_method": "ANGLE", "angle_limit": math.radians(30)}))
    m.add(house(-9.5, 14.2, 4.25, 2.5, 7.0, .9, .15), angle=30)
    m.add(house(-9.9, 13.6, 4.5, 7.0, 7.14, .0, .0, 0, .9, "grey", .03), angle=30)
    m.add(house(-5.6, 5.2, 2.75, 7.1, 9.6, .2, .2), angle=30)
    m.add(house(2.4, 11.8, 3.75, 7.1, 8.5, .15, .0, .05, 1.1), angle=30)
    # the bridge: windows all round leaning outwards, their posts, the roof
    ring = lambda y, a, b, z, c=1.1: [(a, y, -z), (b - c, y, -z), (b, y, -z + c * 1.1), (b, y, z - c * 1.1), (b - c, y, z), (a, y, z)]       # noqa: E731
    lo, hi = np.array(ring(8.48, 2.6, 11.62, 3.66)), np.array(ring(9.65, 2.6, 12.05, 3.95))
    m.add(loft([lo, hi], lambda i, j: "white" if j == 5 else "glass"), angle=20)
    for j, k in ((0, 7), (1, 2), (2, 5), (3, 2), (4, 7)):
        for q in np.linspace(0, 1, k + 1):
            a, b = lo[j] + (lo[j + 1] - lo[j]) * q, hi[j] + (hi[j + 1] - hi[j]) * q
            m.add(tube([a, b], .055, 4, "white", caps=False), angle=20)
    m.add(house(2.1, 12.6, 4.2, 9.62, 9.88, .1, 0, .1, 1.2), angle=30)
    # windows and doors of the houses
    for x in np.arange(-7.8, 11.5, 1.75):
        m.add(box((x, 5.75, 4.19), (.62, .55, .06), "glass").both(), angle=30)
    for z in (-2.2, -1.1, 0, 1.1, 2.2):
        m.add(box((13.47, 6.0, z), (.13, .6, .7), "glass"))
    for x in (-3.8, -2.2, .2):
        m.add(box((x, 8.55, 2.7), (.6, .5, .06), "glass").both())
    m.add(box((-9.42, 3.6, 0), (.12, 2.1, 3.6), "grey", .04, 1))                                 # the hangar's door and its slats
    for y in np.arange(2.85, 4.6, .3):
        m.add(box((-9.5, y, 0), (.05, .05, 3.5), "white"))
    for z in (2.6, -2.6):
        m.add(box((-9.42, 3.55, z), (.1, 1.9, .8), "dark", .04, 1))
    # the funnel in the object's colour, its dark top and pipes
    fun = lambda y, a, b, z: [(a, y, -z * .7), (a + .3, y, -z), (b - .8, y, -z), (b, y, -z * .45), (b, y, z * .45), (b - .8, y, z), (a + .3, y, z), (a, y, z * .7)]       # noqa: E731
    m.add(loft([fun(9.5, -4.6, -.2, 1.35), fun(11.0, -4.9, -.95, 1.25), fun(11.9, -5.1, -1.4, 1.2), fun(12.5, -5.2, -1.7, 1.15)], lambda i, j: "white" if i == 1 else "dark" if i == 2 else "accent"), angle=30)
    for x in (-4.4, -3.5, -2.7):
        m.add(tube([(x, 12.3, 0), (x - .15, 13.0, 0), (x - .5, 13.3, 0)], .2, 8, "rubber"))
    # the mast: legs, platforms, a turning radar's bar, domes, lights, whips
    for z in (.95, -.95):
        m.add(tube([(1.4, 9.8, z), (2.1, 14.0, z * .3)], (.13, .1), 8, "white"))
        m.add(tube([(4.2, 9.8, z), (2.7, 14.0, z * .3)], (.13, .1), 8, "white"))
    for y, w in ((11.2, .8), (12.6, .55)):
        c = [(1.4 + .7 * (y - 9.8) / 4.2, y, w), (4.2 - 1.5 * (y - 9.8) / 4.2, y, w), (4.2 - 1.5 * (y - 9.8) / 4.2, y, -w), (1.4 + .7 * (y - 9.8) / 4.2, y, -w)]
        m.add(tube(c + c[:1], .055, 5, "white"))
    m.add(box((2.5, 14.05, 0), (1.9, .14, 1.7), "white", .04, 1))
    m.add(tube([(2.4, 14, 0), (2.4, 18.6, 0)], (.13, .05), 8, "white"))
    m.add(tube([(2.4, 16.2, -2.1), (2.4, 16.2, 2.1)], .05, 6, "white"))
    m.add(box((3.6, 11.95, 0), (1.5, .1, 1.1), "white", .03, 1) + revolve([(0, .28), (.45, .24), (.5, .1)], (4.0, 12.0, 0), Y, 12, "grey", True))
    m.add(box((4.0, 12.62, 0), (.3, .2, 3.2), "white", .07, 1))
    m.add(revolve([(0, .2), (.3, .17), (.32, .1)], (3.0, 14.1, 0), Y, 12, "grey", True) + box((3.0, 14.5, 0), (.2, .14, 2.0), "white", .05, 1))
    dome = [(0, .28), (.15, .45), (.45, .56), (.75, .5), (.98, .3), (1.06, .01)]
    m.add(revolve(dome, (3.6, 9.85, 2.7), Y, 12, "white", True).both())
    m.add(revolve([(a * .7, b * .7) for a, b in dome], (2.4, 16.25, 1.7), Y, 8, "white", True).both())
    for x, z in ((5.4, 3.4), (7.2, 3.4)):
        m.add(tube([(x, 9.85, z), (x - .5, 14.2, z * 1.04)], (.035, .015), 5, "dark").both())
    for y in (17.2, 17.9):
        m.add(revolve([(-.09, .02), (-.08, .1), (.08, .1), (.09, .02)], (2.52, y, 0), Y, 8, "red" if y > 17.5 else "lamp"))
    m.add(box((9.6, 10.1, 0), (.5, .4, .7), "grey", .06, 1) + revolve([(0, .24), (.05, .2)], (9.86, 10.2, 0), X, 12, "lamp"))       # the searchlight
    # the boats on their davits
    q = np.linspace(0, 1, 9)
    line = [(-4.6 + .1, 7.95, .78)] + [(x, 7.95 + .35 * max(0, (x + 1.2) / 2.8) ** 2, .78 - .78 * max(0, (x + 1.6) / 3.2) ** 2.4) for x in np.linspace(-3.4, 1.55, 8)]
    boat = tube(line, .27, 6, "dark") + tube([p * np.array([1, 1, -1]) for p in np.array(line)], .27, 6, "dark")
    boat = boat + loft([[(x, 8.0 + dy, .74 * w), (x, 7.55 + dy, .5 * w), (x, 7.3 + dy * 1.4, 0), (x, 7.55 + dy, -.5 * w), (x, 8.0 + dy, -.74 * w)] for x, w, dy in ((-4.5, 1, 0), (-1.5, 1, 0), (.2, .75, .08), (1.2, .3, .25), (1.6, .03, .35))], "accent")
    boat = boat + box((-2.6, 8.35, 0), (.7, .9, .6), "white", .08, 1) + box((-3.5, 8.15, 0), (.6, .5, .7), "rubber", .08, 1) + box((-4.55, 8.0, 0), (.35, .9, .45), "dark", .08, 1)
    for s in (1, -1):
        m.add(boat.moved((0, .1, 3.75 * s)))
        for x in (-4.0, .1):
            m.add(tube([(x, 7.1, 2.95 * s), (x, 9.6, 3.0 * s), (x, 10.1, 3.45 * s), (x, 10.05, 3.95 * s)], .11, 6, "white"))
            m.add(tube([(x, 10.05, 3.85 * s), (x, 8.4, 3.8 * s)], .025, 4, "rubber"))
    # the flight deck: its circle and H, the edge's net, a crane
    y = 2.59
    ang = np.linspace(0, 2 * PI, 37)
    m.lay(up(Geo([(-19.5 + r * math.cos(a), y, r * math.sin(a)) for a in ang for r in (3.55, 3.85)], [[2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2] for k in range(36)], "white")))
    for x0, x1, z0, z1 in ((-20.9, -18.1, -1.05, -.65), (-20.9, -18.1, .65, 1.05), (-19.7, -19.3, -.65, .65), (-28.5, -10.6, -.07, .07)):
        if x1 - x0 > 5:
            for a, b in ((-28.5, -23.6), (-15.4, -10.6)):
                m.lay(up(Geo([(a, y, z0), (b, y, z0), (b, y, z1), (a, y, z1)], [[0, 1, 2, 3]], "white")))
            continue
        m.lay(up(Geo([(x0, y + .002, z0), (x1, y + .002, z0), (x1, y + .002, z1), (x0, y + .002, z1)], [[0, 1, 2, 3]], "white")))
    c = np.array([-11.6, 2.55, 3.7])
    m.add(revolve([(0, .5), (.15, .5), (.2, .33), (2.4, .3), (2.5, .42), (2.9, .42), (2.95, .1)], c, Y, 12, "white", True))
    m.add(tube([c + [0, 2.75, 0], c + [-3.4, 4.3, -.5], c + [-6.2, 4.0, -.9]], (.24, .2, .11), 6, "white") + tube([c + [-.2, 2.2, 0], c + [-2.6, 3.8, -.38]], .1, 6, "metal"))
    m.add(tube([c + [-6.2, 4.0, -.9], c + [-6.2, 2.4, -.9]], .03, 4, "rubber"))
    # rails
    def rail(pts, h=1.05, step=2):
        P = np.asarray(pts, float)
        for k in (1.0, .55):
            m.add(tube(P + Y * h * k, .036, 3, "white", caps=False), angle=130)
        for p in P[::step]:
            m.add(tube([p, p + Y * h], .038, 3, "white", caps=False), angle=130)
    for s in (1, -1):
        rail([(x, 2.75, s * (w_at(x, 2.7) - .02)) for x in np.linspace(-29.9, -7.5, 13)], step=1)
        rail([(x, 7.14, s * 4.4) for x in np.linspace(-9.7, 1.8, 7)], step=1)
        rail([(x, 7.14, s * z) for x, z in ((4.6, 4.4), (12.4, 4.4), (13.4, 3.4), (13.4, 1.8), (13.4, 0))], step=1)
    rail([(-9.7, 7.14, z) for z in np.linspace(-4.4, 4.4, 5)], step=1)
    # the foredeck: a breakwater, the windlass, a hatch, bollards, the jackstaff; ventilators
    m.add(slab([(18.6, 0), (17.0, 2.6), (16.85, 2.6), (18.35, 0), (16.85, -2.6), (17.0, -2.6)][::-1], 4.8, 5.75, "white"), angle=20)
    dk = lambda x: float(deck(x))       # noqa: E731
    m.add(box((22.6, dk(22.6) + .35, 0), (1.3, .7, 1.7), "grey", .08, 1) + tube([(22.6, dk(22.6) + .75, -1.35), (22.6, dk(22.6) + .75, 1.35)], .34, 10, "dark"))
    m.add(box((20, dk(20) + .18, 0), (1.3, .34, 1.3), "white", .06, 1))
    for x, z in ((25.6, .9), (15.6, 3.7), (-28.6, 3.6), (-12.6, -4.3)):
        g = Geo([], [], [])
        for d in (-.3, .3):
            g = g + revolve([(0, .16), (.5, .15), (.55, .21), (.62, .02)], (x + d, dk(x), z), Y, 6, "dark")
        m.add(g.both() if x != -12.6 else g)
    m.add(tube([(30.4, 6.4, 0), (30.6, 9.0, 0)], (.06, .03), 6, "white") + tube([(-29.6, 2.6, 0), (-30.5, 5.6, 0)], (.07, .035), 6, "white"))
    for x, z in ((-7.6, 2.0), (-7.6, -2.0), (13.2, 0)):
        if x < 0:
            m.add(revolve([(0, .28), (1.0, .28), (1.05, .5), (1.3, .46), (1.4, .1)], (x, 7.14, z), Y, 12, "white"))
    m.add(box((-7.4, 7.55, 0), (1.5, .8, 1.6), "grey", .08, 1) + box((14.9, dk(15) + .3, 0), (.9, .7, 2.6), "white", .08, 1))
    # under the water: two propellers' shafts and rudders
    for s in (1, -1):
        m.add(box((-28.6, -1.6, 2.2 * s), (1.2, 1.7, .16), "dark", .05, 1) + tube([(-20, -1.7, 2.2 * s), (-27.2, -1.75, 2.2 * s)], .13, 8, "metal") + revolve([(0, .1), (.12, .85), (.2, .82), (.3, .1)], (-27.4, -1.75, 2.2 * s), X, 10, "metal"))
    return m


__all__ = ["ship", "vehicle", "rot"]
