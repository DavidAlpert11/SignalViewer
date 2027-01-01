"""MAP M7: a world by rules, wholly offline (docs/dev/briefs/MAP_2_0.md). THE KNOWN ANSWERS AND THE LIMITS, written and committed before the
first run (2027-01-01); not loosened after a result. What is checked here is checked against the data itself (the roads' lines, the towns'
outlines, the heights), with geometry of this file's own.

    python -m pytest backend/tests/test_scenery.py -q"""
import json
import math
import os
import re
import subprocess
import sys

import numpy as np
import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
from app import basemap, scenery, tiles  # noqa: E402

pytestmark = pytest.mark.skipif(not basemap.available(), reason="no basemap data")

# eight unlike places, on every continent: none of them is known to the code
PLACES = {"dense city": (35.68, 139.75), "small town": (38.84, -97.61), "desert": (26.5, 8.0), "wet forest": (-3.2, -60.2),
          "high mountains": (27.9, 86.8), "farm land": (48.1, 1.7), "coast": (-33.75, 151.29), "snow": (-75.0, 20.0), "sea": (-75.0, -60.0)}
ASIDE, AROUND, SHARE = 30.0, 150.0, 0.5          # the contract: metres sideways of a track; within so many, no higher than this share of its height
BUILT = ("house", "block", "tower")
MAX_THINGS, MAX_MB = 20_000, 20                    # what stands within 2 km of one place, all of it: how many, and the bytes sent for them
TILE_S, CACHE_MB = 2.0, 40                         # one tile, the first time (a loaded machine); what the server keeps of them
M = 111_320.0


@pytest.fixture(scope="module", autouse=True)
def every_tile_once():
    """A tile is worked out once for all of these tests (the app keeps the last KEPT of them; what that takes is checked with that many)."""
    kept, deep = scenery._kept, scenery._deep
    assert kept.most == scenery.KEPT
    scenery._kept, scenery._deep = type(kept)(5000), type(deep)(5000)
    yield
    scenery._kept, scenery._deep = kept, deep


@pytest.fixture
def nothing_kept(monkeypatch):
    """A memory of its own: the tiles are worked out here, and the others' are not lost."""
    monkeypatch.setattr(scenery, "_kept", type(scenery._kept)(scenery.KEPT))
    monkeypatch.setattr(scenery, "_deep", type(scenery._deep)(4 * scenery.KEPT))


def _xy(lat, lon):
    n = 2 ** scenery.LEVEL
    return int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)


def _round(lat, lon, r=1):
    x, y = _xy(lat, lon)
    return [(x + i, y + j) for j in range(-r, r + 1) for i in range(-r, r + 1)]


def _all(name_or_place, r=1):
    return [scenery.stand(*t) for t in _round(*(PLACES[name_or_place] if isinstance(name_or_place, str) else name_or_place), r)]


def _of(things, *kinds):
    return np.isin(things.names(), kinds)


def _local(ll, o):
    return (np.asarray(ll, dtype=float) - (o[1], o[0])) * (math.cos(math.radians(o[0])) * M, M)


def _to_segments(p, a, b, far=5000):
    """Metres from each point to the nearest of the segments a - b (those further off than `far` from all of them are not looked at)."""
    out = np.full(len(p), np.inf)
    near = ((np.maximum(a, b) >= p.min(0) - far) & (np.minimum(a, b) <= p.max(0) + far)).all(1)
    a, b = a[near], b[near]
    if not len(a):
        return out
    e = b - a
    for i in range(0, len(p), 2000):
        q = p[i:i + 2000, None] - a[None]
        w = np.clip((q * e).sum(2) / np.maximum((e * e).sum(1), 1e-12), 0, 1)
        out[i:i + 2000] = np.sqrt(((q - w[..., None] * e) ** 2).sum(2)).min(1)
    return out


def _round_it(c, n=6):
    """Points round each footprint (n to a side), from its corners (k, 4, 2)."""
    w = np.arange(n) / n
    return (c[:, :, None] * (1 - w)[:, None] + np.roll(c, -1, axis=1)[:, :, None] * w[:, None]).reshape(len(c), -1, 2)


def _inside(p, ring):
    odd = np.zeros(len(p), bool)
    for (ax, ay), (bx, by) in zip(ring, np.roll(ring, -1, axis=0)):
        if ay != by:
            odd ^= ((ay > p[:, 1]) != (by > p[:, 1])) & (p[:, 0] < (bx - ax) * (p[:, 1] - ay) / (by - ay) + ax)
    return odd


def _lines(name, lat, lon, d=0.1):
    basemap._load()                                  # (the first test of a process: with nothing read there are no roads to stand on)
    return basemap._visible(name, (lat - d, lon - d, lat + d, lon + d), 0)


# ------------------------------------------------------------------ the same place, the same things
ASK = "import sys, json; sys.path.insert(0, {root!r}); from app import scenery; print(json.dumps([scenery.stand(*t).mark() for t in {tiles}]))"


def test_the_same_place_gives_the_same_things_in_two_processes_and_in_any_order():
    some = [_xy(*PLACES[k]) for k in ("dense city", "wet forest", "farm land")]
    here = [scenery.stand(*t).mark() for t in some]
    asked = [(order, subprocess.Popen([sys.executable, "-c", ASK.format(root=ROOT, tiles=order)], stdout=subprocess.PIPE, text=True, env={**os.environ, "PYTHONHASHSEED": seed}))
             for seed, order in (("1", some), ("2", some[::-1]))]
    said = [(order, p.communicate()[0], p.returncode) for order, p in asked]
    for order, got, code in said:
        assert code == 0 and dict(zip(order, json.loads(got))) == dict(zip(some, here))
    assert len(set(here)) == 3                       # (and not the same everywhere)


@pytest.mark.parametrize("name, kinds", [("dense city", BUILT), ("wet forest", ("tree", "palm", "conifer"))])
def test_tiles_meet_with_no_double_and_no_hole(name, kinds):
    x, y = _xy(*PLACES[name])
    n = 2 ** scenery.LEVEL
    got = {(i, j): scenery.stand(x + i, y + j) for i in range(3) for j in range(3)}
    at = []
    for (i, j), t in got.items():
        q = t.at[_of(t, *kinds)]
        fx = (q[:, 0] + 180) / 360 * n - (x + i)
        fy = (1 - np.arcsinh(np.tan(np.radians(q[:, 1]))) / np.pi) / 2 * n - (y + j)
        assert ((fx >= 0) & (fx < 1) & (fy >= 0) & (fy < 1)).all()       # each thing has one tile, the one it stands in
        at.append(np.column_stack([fx + i, fy + j]))
    p = np.vstack(at)
    assert len(p) > 500
    # no hole and no crowd along the edges: as many within 5 % of a tile of them as of the lines through the middles
    near = lambda v, lines: sum((np.abs(v - q) < 0.05).sum() for q in lines)        # noqa: E731
    edge = near(p[:, 0], (1, 2)) + near(p[:, 1], (1, 2))
    mid = (near(p[:, 0], (0.5, 1.5, 2.5)) + near(p[:, 1], (0.5, 1.5, 2.5))) * 2 / 3
    assert 0.6 < edge / mid < 1.6, (edge, mid)
    if kinds == BUILT:                               # no two in one place, in a tile or across its edge
        from scipy.spatial import cKDTree
        c = _local(np.vstack([scenery.corners(t)[_of(t, *kinds)].reshape(-1, 2) for t in got.values()]), PLACES[name]).reshape(-1, 4, 2)
        mid_ = c.mean(1)
        for a, b in cKDTree(mid_).query_pairs(60):
            assert not _inside(mid_[[a]], c[b])[0]
            assert not (_inside(_round_it(c[[a]])[0], c[b]).sum() > 1 and _inside(_round_it(c[[b]])[0], c[a]).sum() > 1), (a, b)


# ------------------------------------------------------------------ where nothing may stand
@pytest.mark.parametrize("at", [PLACES["dense city"], PLACES["small town"], PLACES["coast"], (48.86, 2.35), (-23.55, -46.63), (59.92, 10.75), (36.1, -115.2), (6.45, 3.39), (38.632, -90.1985)])
def test_no_house_on_a_road_in_water_outside_a_town_or_on_a_slope(at):
    roads = [(p, k) for name in ("osm_roads", "ne_roads") for p, k, _r in _lines(name, *at)]
    towns = [_local(p, at) for p, _k, _r in _lines("ne_towns", *at)]
    some = 0
    for (x, y), t in zip(_round(*at), _all(at)):
        b = _of(t, *BUILT)
        if not b.any():
            continue
        some += b.sum()
        c = _local(scenery.corners(t)[b].reshape(-1, 2), at).reshape(-1, 4, 2)
        rim = _round_it(c)
        flat = rim.reshape(-1, 2)
        for cls in {k for _p, k in roads}:
            a = np.vstack([_local(p, at)[:-1] for p, k in roads if k == cls])
            e = np.vstack([_local(p, at)[1:] for p, k in roads if k == cls])
            assert _to_segments(flat, a, e, 100).min() >= basemap._WIDE[cls] / 2, cls
        if towns:                                    # (where only the known small streets say a town is, there is no outline)
            odd = np.zeros(len(flat), bool)
            for ring in towns:
                odd |= _inside(flat, ring)
            assert odd.all(), (~odd).sum()
        for r, _k, rank in _lines("ne_rivers", *at):
            r = _local(basemap._winding(r), at)
            assert _to_segments(flat, r[:-1], r[1:]).min() >= basemap.river_wide(rank) / 2
        wet = basemap.land_facts(scenery.LEVEL + 1, 2 * x, 2 * y, 256, 24)            # the water as the closer tile draws it
        p = basemap._to_px(np.column_stack([flat[:, 0] / (math.cos(math.radians(at[0])) * M) + at[1], flat[:, 1] / M + at[0]]), scenery.LEVEL + 1, 2 * x, 2 * y, 256)
        q = np.floor(p).astype(int) + 24
        ok = ((q >= 0) & (q < wet.whole.shape[0])).all(1)
        assert wet.whole[q[ok, 1], q[ok, 0]].mean() > 0.999 if ok.any() else True
        h = scenery.drawn_ground(t.at[b][:, 1], t.at[b][:, 0])
        d = 15.0
        sx = scenery.drawn_ground(t.at[b][:, 1], t.at[b][:, 0] + d / (M * math.cos(math.radians(at[0])))) - h
        sy = scenery.drawn_ground(t.at[b][:, 1] + d / M, t.at[b][:, 0]) - h
        assert (np.hypot(sx, sy) / d).max() < 0.30
    assert some > 100


def test_no_tree_in_a_desert_or_on_ice():
    for name in ("desert", "snow", "sea"):
        assert sum(len(t) for t in _all(name)) == 0, name


def test_no_tree_above_its_line():
    # the Alps and the Himalaya: 850 m under the lasting snow (natural.SNOW) no tree, give or take the line's own raggedness (360 m)
    from app.natural import SNOW
    seen = 0
    for at, r in (((45.97, 7.65), 1), ((46.05, 7.75), 2), ((27.9, 86.8), 1), ((27.7, 86.72), 2), ((-43.6, 170.14), 1)):           # (bare rock and ice: 9 tiles; with trees: 25)
        for t in _all(at, r):
            k = _of(t, "tree", "palm", "conifer")
            seen += k.sum()
            assert (t.floor[k] < np.interp(abs(at[0]), *SNOW) - 850 + 360).all(), at
    assert seen > 200                                # (and under it they grow)


@pytest.mark.parametrize("at", [PLACES["farm land"], (48.9, 8.2), (-25.5, -49.2)])
def test_no_tree_on_a_road(at):
    roads = [(_local(p, at), k) for name in ("osm_roads", "ne_roads") for p, k, _r in _lines(name, *at)]
    for t in _all(at, 2):
        k = _of(t, "tree", "palm", "conifer")
        p = _local(t.at[k], at)
        for cls in {c for _r, c in roads}:
            a, b = (np.vstack([r[i] for r, c in roads if c == cls]) for i in (slice(None, -1), slice(1, None)))
            assert not len(p) or _to_segments(p, a, b, 100).min() >= basemap._WIDE[cls] / 2


def test_what_grows_follows_the_place():
    share = lambda at, kind, r=1: (lambda n: n.count(kind) / max(1, sum(n.count(q) for q in ("tree", "palm", "conifer"))))([q for t in _all(at, r) for q in t.names()])      # noqa: E731
    assert sum(_of(t, "tree", "palm").sum() for t in _all("wet forest")) > 1000
    assert share((63.0, 26.0), "conifer", 2) > 0.8 and share("wet forest", "conifer") == 0
    assert share((48.9, 8.2), "palm", 2) == 0
    farm = [t for t in _all("farm land", 2)]
    assert 20 < sum(_of(t, "tree").sum() for t in farm) < 0.3 * sum(_of(t, "tree", "palm").sum() for t in _all("wet forest", 2))         # rows, not a wood


# ------------------------------------------------------------------ towns
def test_taller_to_the_middle_and_by_the_towns_size():
    def heights(at, r):
        hs = [t.h[_of(t, *BUILT)] for t in _all(at, r)]
        return np.concatenate(hs)
    tokyo, salina = heights("dense city", 1), heights("small town", 1)
    assert np.percentile(tokyo, 90) > 25 and np.percentile(salina, 99) < 20
    edge = np.concatenate([t.h[_of(t, *BUILT)] for at in ((35.85, 139.97), (35.52, 139.47)) for t in _all(at, 1)])           # the same city, 20 - 30 km out
    assert np.median(tokyo) > 1.3 * np.median(edge)
    assert tokyo.max() <= 90 and min(tokyo.min(), salina.min()) >= 2.4


def test_roofs_are_flat_where_it_is_dry_and_pitched_where_it_rains():
    def pitched(at):
        k = [(t.roof[_of(t, "house")] > 0) for t in _all(at)]
        return np.concatenate(k).mean()
    assert pitched((36.1, -115.2)) < 0.1 and pitched((59.92, 10.75)) > 0.7


def test_the_houses_stand_on_the_lots_the_ground_draws():
    """The same function gives both: the middle of a house is inside one drawn lot, and so is all of it."""
    from app import natural
    x, y = _xy(*PLACES["dense city"])
    t, tile = scenery.stand(x, y), scenery._Tile(x, y)
    k = np.flatnonzero(_of(t, *BUILT))[:400]
    rim = _round_it(scenery.corners(t)[k])
    c = t.at[k][:, None]
    for i in range(len(k)):
        p = np.vstack([c[i], rim[i]])
        X, Y = (p[:, 0] + 180) / 360 * natural.EARTH, (1 - np.arcsinh(np.tan(np.radians(p[:, 1]))) / np.pi) / 2 * natural.EARTH
        who, edge = scenery.lot_at(X, Y, tile)
        assert len(set(np.round(who, 6))) == 1 and edge.min() > 0


# ------------------------------------------------------------------ bridges
def _crossings(lat, lon, d):
    """Where a known road crosses a known river as it is drawn (bent), from the lines themselves."""
    out = []
    rivers = [(basemap._winding(p), r) for p, _k, r in _lines("ne_rivers", lat, lon, d)]
    for name in ("osm_roads", "ne_roads"):
        for p, k, _r in _lines(name, lat, lon, d):
            if k > 2:
                continue
            a, u = p[:-1], np.diff(p, axis=0)
            for q, _rank in rivers:
                b, v = q[:-1], np.diff(q, axis=0)
                det = u[:, None, 0] * v[None, :, 1] - u[:, None, 1] * v[None, :, 0]
                w = b[None] - a[:, None]
                with np.errstate(divide="ignore", invalid="ignore"):
                    s = (w[..., 0] * v[None, :, 1] - w[..., 1] * v[None, :, 0]) / det
                    r = (w[..., 0] * u[:, None, 1] - w[..., 1] * u[:, None, 0]) / det
                i, _j = np.nonzero((s >= 0) & (s <= 1) & (r >= 0) & (r <= 1))
                out += [tuple(a[n] + u[n] * s[n, m]) for n, m in zip(i, _j)]
    return [(la, lo) for lo, la in out if abs(la - lat) < d and abs(lo - lon) < d]


def test_a_bridge_wherever_a_known_road_crosses_a_known_river_and_nowhere_else():
    found = 0
    for at in ((48.86, 2.35), (38.84, -97.61), (30.05, 31.23), (13.75, 100.5), (-23.55, -46.63), (47.5, 19.05), (51.5, -0.1), (38.63, -90.2), (45.5, -73.55), (52.23, 21.01), (22.57, 88.35), (-34.6, -58.4)):
        for la, lo in _crossings(*at, 0.06)[:12]:
            t = [scenery.stand(*q) for q in scenery.tiles_round(la, lo, 25)]        # (every tile such a piece may be in)
            p = np.vstack([q.at[_of(q, "bridge")] for q in t])
            assert len(p) and np.hypot(*_local(p, (la, lo)).T).min() < 25, (la, lo)
            found += 1
    assert found >= 10
    assert not any(_of(t, "bridge").any() for name in ("desert", "wet forest", "snow") for t in _all(name, 2))
    at = (48.86, 2.35)                               # every piece lies along a road
    roads = [_local(p, at) for p, _k, _r in _lines("ne_roads", *at)]
    for t in _all(at, 2):
        p = _local(t.at[_of(t, "bridge")], at)
        if len(p):
            assert _to_segments(p, np.vstack([r[:-1] for r in roads]), np.vstack([r[1:] for r in roads])).max() < 3


# bridges that stand on two tiles or three (found by walking 150 crossings round the world, 2027-01-01): one to a river, one to an oblique road, and
# those longer than what a tile sees of the next one - each of its tiles had a bridge of its own there, with other ends
OVER_AN_EDGE = ((38.640684, -90.200215), (47.45516, 19.05876), (40.12934, -80.71766), (40.0871, -80.73581), (39.10345, -84.51045), (48.14384, 17.10132))


def _pieces(tiles_, at):
    """{a bridge's two ends (m): its pieces (the tile, x, y, its length, the height of its deck at either end)}"""
    out = {}
    for xy, t in tiles_.items():
        for i in np.flatnonzero(_of(t, "bridge")):
            ends = tuple(_local(t.span[i].reshape(2, 2), at).ravel().round(1))
            out.setdefault(ends, []).append((xy, *_local(t.at[i], at), float(t.size[i, 0]), *(float(v) for v in t.ends[i, :2])))
    return out


@pytest.mark.parametrize("at", OVER_AN_EDGE)
def test_a_bridge_is_one_bridge_in_every_tile(at):
    """Known answer: from its one end to its other the pieces follow each other with no hole, whatever tile each is in, and the deck has no step."""
    found = _pieces({xy: scenery.stand(*xy) for xy in _round(*at)}, at)
    over = 0
    for (x0, y0, x1, y1), ps in found.items():
        if max(abs(v) for v in (x0, y0, x1, y1)) > 800:                                # (it may go on out of the tiles looked at)
            continue
        over += len({p[0] for p in ps}) > 1
        left, here, deck = list(ps), (x0, y0), None
        while left:                                  # walked from its first end, a piece at a time
            p = min(left, key=lambda q: math.hypot(q[1] - here[0], q[2] - here[1]))
            assert math.hypot(p[1] - here[0], p[2] - here[1]) < 0.5 * p[3] + 0.5, (here, p)
            assert deck is None or abs(p[4] - deck) < 0.02
            left.remove(p)
            here, deck = (2 * p[1] - here[0], 2 * p[2] - here[1]), p[5]
        assert math.hypot(here[0] - x1, here[1] - y1) < 1.0, (here, (x1, y1))
    assert over


@pytest.mark.parametrize("light", [False, True])
@pytest.mark.parametrize("at", OVER_AN_EDGE)
def test_all_of_a_bridge_stands_beside_a_track_or_none_of_it(at, light):
    """A low flight beside one piece of a bridge, at the edges of each rule, with and without a graphics card."""
    near = scenery.LIGHT_NEAR_M if light else scenery.NEAR_M
    k = M * math.cos(math.radians(at[0]))
    whole = {e: p for e, p in _pieces({xy: scenery.stand(*xy) for xy in _round(*at)}, at).items() if max(map(abs, e)) < 800 and len({q[0] for q in p}) > 1}
    seen = {"all": 0, "none": 0}
    for (x0, y0, x1, y1), ps in whole.items():
        L = math.hypot(x1 - x0, y1 - y0)
        e, n = ((x1 - x0) / L, (y1 - y0) / L), (-(y1 - y0) / L, (x1 - x0) / L)
        for end, out in (((x0, y0), -1), ((x1, y1), 1)):
            for aside, agl in ((29, 500), (40, 500), (100, 8), (149, 9), (149, 14), (170, 8), (near - 40, 8)):
                x, y = end[0] + n[0] * aside + out * 20 * e[0], end[1] + n[1] * aside + out * 20 * e[1]
                la, lo = np.full(2, y / M + at[0]), np.array([x, x + 1]) / k + at[1]
                alt = basemap.ground_at(la, lo, fetch=False) + float(agl)
                got = _pieces({xy: scenery.around(*xy, la, lo, alt, light) for xy in {p[0] for p in ps}}, at).get((x0, y0, x1, y1), [])
                assert len(got) in (0, len(ps)), (aside, agl, len(got), len(ps))
                seen["all" if got else "none"] += 1
    assert seen["all"] and seen["none"], seen


def test_the_bridge_of_st_louis_that_was_half_a_bridge():
    """A flight at 8 m beside it: in tile 8173, 12565 it was taken away, in 8174, 12565 it stayed. Nothing higher than 4 m may stand so near: none of it."""
    la, lo = np.array([38.640684]), np.array([-90.200215])
    alt = basemap.ground_at(la, lo, fetch=False) + 8.0
    assert [_of(scenery.stand(x, 12565), "bridge").sum() > 5 for x in (8173, 8174)] == [True, True]
    assert [_of(scenery.around(x, 12565, la, lo, alt), "bridge").sum() for x in (8173, 8174)] == [0, 0]


# ... and one over three tiles (New Orleans, 2027-01-01)
OVER_THREE = (29.93580, -90.06730)


@pytest.mark.parametrize("light", [False, True])
@pytest.mark.parametrize("at", [*OVER_AN_EDGE, OVER_THREE])
def test_a_bridge_is_whole_whatever_each_tile_was_told(at, light):
    """KNOWN ANSWER, before the code: beside a live flight each tile on the picture may hold an answer of another moment. Each tile a bridge lies over is told
    of the flight before it came there, of the flight beside the bridge, or not answered at all, in every combination: what is drawn of the bridge,
    all of them together, is every piece of it once, or none."""
    import itertools
    k = M * math.cos(math.radians(at[0]))
    whole = {e: p for e, p in _pieces({xy: scenery.stand(*xy) for xy in _round(*at)}, at).items() if max(map(abs, e)) < 800 and len({q[0] for q in p}) > 1}
    assert whole
    if at == OVER_THREE:
        assert max(len({q[0] for q in p}) for p in whole.values()) == 3
    for e, ps in whole.items():
        L = math.hypot(e[2] - e[0], e[3] - e[1])
        aside = (-60 * (e[3] - e[1]) / L, 60 * (e[2] - e[0]) / L)
        xys, seen = sorted({p[0] for p in ps}), set()
        for px, py in {(ps[0][1], ps[0][2]), (ps[-1][1], ps[-1][2])}:                  # (beside its first piece; beside its last)
            told = []
            for agl in (500.0, 8.0):                     # high over it: it stands; at 8 m, 60 m beside it: it may not
                la, lo = np.full(2, (py + aside[1]) / M + at[0]), np.array([px + aside[0], px + aside[0] + 1]) / k + at[1]
                alt = basemap.ground_at(la, lo, fetch=False) + agl
                told.append({xy: _pieces({xy: scenery.around(*xy, la, lo, alt, light)}, at).get(e, []) for xy in xys})
            told.append({xy: [] for xy in xys})          # (no answer, or a failed one)
            for pick in itertools.product(range(3), repeat=len(xys)):
                drawn = sorted((round(p[1], 1), round(p[2], 1)) for i, xy in zip(pick, xys) for p in told[i][xy])
                assert drawn in ([], sorted((round(p[1], 1), round(p[2], 1)) for p in ps)), (pick, len(drawn), len(ps))
                seen.add(bool(drawn))
        assert seen == {True, False}


def test_an_answer_says_that_a_bridge_of_its_own_is_away():
    """In the header, so that a tile with nothing else on it says it too, and its bytes are as they were: only the tile that gives the bridge, only while
    it does not stand."""
    from fastapi.testclient import TestClient
    from app.main import app
    la, lo = 38.640684, -90.200215
    ground, far, seen = float(basemap.ground_at([la], [lo], fetch=False)[0]), _xy(*PLACES["desert"]), []
    with TestClient(app) as c:
        for agl in (500.0, 8.0):
            ask = lambda x, y, at, h: c.post("/api/scenery", json={"x": x, "y": y, "lat": [at[0]], "lon": [at[1]], "alt": [h]})      # noqa: E731
            got = [ask(x, 12565, (la, lo + 0.0007), ground + agl) for x in (8173, 8174)]
            seen.append([r.headers.get("X-Bridge-Away") for r in got])
            assert ask(*far, PLACES["desert"], agl).headers.get("X-Bridge-Away") is None
    assert seen == [[None, None], ["1", None]]


def test_an_answer_says_where_its_bridges_are():
    """The page hides a bridge when a flight comes beside it, also out of its tile: each one's box (its middle, half its height and width, m) holds all of
    it, and no more than a metre past it. With no bridge nothing is said of one (the same bytes as before there were boxes)."""
    at, found = OVER_AN_EDGE[1], 0
    for xy in _round(*at):
        t = scenery.around(*xy, [at[0]], [at[1]], [5000.0])
        _data, about = scenery.glb(t, False) if len(t) else (b"", {})
        b = t[_of(t, "bridge")]
        assert len(about.get("spans", [])) == len(np.unique(b.span, axis=0)) and ("spans" in about) == (len(b) > 0)
        for e in np.unique(b.span, axis=0):
            c = scenery.corners(b[(b.span == e).all(1)]).reshape(-1, 2)
            fits = [max(np.abs(np.abs(_local(c, (la, lo))).max(0) - (wide, high)).tolist()) for la, lo, high, wide in about["spans"]]
            assert min(fits) < 1, fits
            found += 1
    assert found


def test_a_number_that_is_none_is_refused_in_words():
    from fastapi.testclient import TestClient

    from app.main import app
    c = TestClient(app, raise_server_exceptions=False)
    x, y = _xy(*PLACES["dense city"])
    for name in ("apart", "thin"):
        for bad in ("NaN", "Infinity", "-1"):
            r = c.post("/api/scenery", content=f'{{"x": {x}, "y": {y}, "lat": [35.68], "lon": [139.75], "alt": [1000], "{name}": {bad}}}', headers={"Content-Type": "application/json"})
            assert r.status_code == 422 and name in r.text, (name, bad, r.status_code, r.text[:200])
    assert c.post("/api/scenery", content=f'{{"x": {x}, "y": {y}, "lat": [35.68], "lon": [139.75], "alt": [NaN], "apart": 2}}', headers={"Content-Type": "application/json"}).status_code in (200, 204)


# ------------------------------------------------------------------ the track
def _brute(t, lat, lon, alt, at):
    """For each thing: metres to the track (to its straight lines, walked at 1 m; holes are holes), and the lowest height above the ground of the
    track within AROUND of it."""
    lat, lon, alt = (np.asarray(v, dtype=float) for v in (lat, lon, alt))
    pts, hs = [], []
    for i in range(len(lat)):
        j = min(i + 1, len(lat) - 1)
        if not np.isfinite(lat[i]):
            continue
        if not np.isfinite(lat[j]):
            j = i
        L = np.hypot(*_local([[lon[j], lat[j]]], (lat[i], lon[i]))[0])
        w = np.linspace(0, 1, int(L) + 2)
        pts.append(np.column_stack([lon[i] + (lon[j] - lon[i]) * w, lat[i] + (lat[j] - lat[i]) * w]))
        hs.append(alt[i] + (alt[j] - alt[i]) * w)
    p, h = np.vstack(pts), np.concatenate(hs)
    agl = h - basemap.ground_at(p[:, 1], p[:, 0], fetch=False)
    from scipy.spatial import cKDTree
    tree = cKDTree(_local(p, at))
    rim = _round_it(_local(scenery.corners(t).reshape(-1, 2), at).reshape(-1, 4, 2), 8)
    d = tree.query(rim.reshape(-1, 2))[0].reshape(len(t), -1).min(1)
    low = np.full(len(t), np.inf)                    # (of one that is farther, no place of the track is within AROUND)
    for i in np.flatnonzero(d <= AROUND):
        k = np.concatenate([np.asarray(q, dtype=int) for q in tree.query_ball_point(rim[i, ::4], AROUND)])
        low[i] = agl[k].min() if len(k) else np.inf
    return d, low


def _tracks(at):
    """Few and many, uneven, a hole, a hover, a drive, at the edge of a tile; heights above the ground there."""
    k = 1 / (M * math.cos(math.radians(at[0])))
    rng = np.random.default_rng(7)
    g = lambda la, lo: basemap.ground_at(np.asarray(la, float), np.asarray(lo, float), fetch=False)       # noqa: E731
    a = np.sort(rng.random(60)) ** 3 * 2 * np.pi
    circle = (at[0] + 400 / M * np.sin(a), at[1] + 400 * k * np.cos(a))
    line = (at[0] + np.linspace(-700, 700, 5) / M, at[1] + np.linspace(-300, 900, 5) * k)
    climb = (at[0] + np.linspace(0, 900, 300) / M, np.full(300, at[1]))
    yield "circle at 40 m", *circle, g(*circle) + 40
    yield "a drive", *line, g(*line) + 0
    yield "takes off and climbs to 120 m", *climb, g(*climb) + np.linspace(0, 120, 300)
    yield "a hover of one sample", np.array([at[0]]), np.array([at[1]]), g([at[0]], [at[1]]) + 60
    h = [np.insert(v.astype(float), 2, np.nan) for v in (*line, g(*line) + 80)]
    yield "a hole", *h
    yield "below our ground", *line, g(*line) - 30


@pytest.mark.parametrize("name", ["dense city", "wet forest", "coast"])
def test_nothing_near_a_track_and_nothing_tall_round_it(name):
    at = PLACES[name]
    for what, la, lo, alt in _tracks(at):
        left = 0
        for xy in _round(*at):
            t = scenery.around(*xy, la, lo, alt)
            if not len(t):
                continue
            left += len(t)
            d, low = _brute(t, la, lo, alt, at)
            assert d.min() >= ASIDE, (what, d.min())
            near = d <= AROUND
            assert (t.h[near] <= SHARE * np.maximum(low[near], 0) + 1e-6).all(), what
        assert left > 100, what                      # (it clears a strip, not the place)


def test_a_track_with_no_height_and_no_track_at_all():
    at = PLACES["dense city"]
    _n, la, lo, _a = next(_tracks(at))
    for xy in _round(*at):
        t = scenery.around(*xy, la, lo, None)
        if len(t):
            assert _brute(t, la, lo, np.zeros(len(la)), at)[0].min() > AROUND       # a height that is not known is no height
    for none in (([], [], []), ([np.nan] * 3, [np.nan] * 3, [1.0] * 3)):
        assert len(scenery.around(*_xy(*at), *none)) == 0                            # a file with no position has none of it


def test_the_rule_alone_at_its_edges():
    """Known answers: one thing due east of a track that stands still at (0, 0), its near side so far from it."""
    def left(side, h, agl, w=10.0):
        t = scenery.Things.of("tower", lon=[(side + w / 2) / M], lat=[0.0], size=[(w, w)], h=[h], floor=[0.0])
        got = scenery.clear(t, np.array([0.0]), np.array([0.0]), np.array([agl]), np.array([0.0]))
        return float(got.h[0]) if len(got) else 0.0
    assert left(29.5, 3, 1e4) == 0 and left(31, 3, 1e4) == 3
    assert left(31, 3, 5.9) == 0 and left(31, 3, 6.1) == 3
    assert left(149, 40, 60) <= 30 and left(149, 40, 81) == 40 and left(149, 40, 0) == 0
    assert left(149, 40, -20) == 0 and left(149, 40, float("nan")) == 0
    assert left(3000, 40, 0) == 40
    assert 0 < left(160, 40, 20) <= 40


def test_the_height_over_what_stands_there_is_of_its_own_ground_too():
    """A house on a ledge 50 m above the ground under the track, which flies at 60 m: 10 m over the house's own ground - none there."""
    t = scenery.Things.of("house", lon=[100 / M], lat=[0.0], size=[(8, 8)], h=[6.0], floor=[50.0])
    assert len(scenery.clear(t, np.array([0.0]), np.array([0.0]), np.array([60.0]), np.array([0.0]))) == 0


# ------------------------------------------------------------------ anywhere
def test_the_180th_meridian_and_the_poles():
    n = 2 ** scenery.LEVEL
    y = _xy(-16.8, 0)[1]
    for x in (0, n - 1):
        scenery.stand(x, y)
    # a track across it clears both sides
    la, lo = np.full(2, -16.8), np.array([179.9995, -179.9995])
    t = scenery.Things.of("tree", lon=[179.9999, -179.9999, 179.9], lat=[-16.8] * 3, size=[(4, 4)] * 3, h=[6.0] * 3, floor=[0.0] * 3)
    p, q, h = scenery._places(la, lo, np.full(2, 500.0))               # (the line between the two places goes the short way)
    got = scenery.clear(t, p, q, h, np.zeros(len(p)))
    assert len(got) == 1 and got.at[0, 0] == pytest.approx(179.9)
    for y in (0, n - 1):                             # the last rows there are (85 degrees), and a place past them
        assert len(scenery.stand(5, y)) == 0
    assert len(scenery.around(5, 0, [89.9], [0.0], [100.0])) == 0
    for bad in ((-1, 5), (5, -1), (n, 5), (5, n)):
        assert len(scenery.stand(*bad)) == 0


def test_a_place_with_no_cover_data(monkeypatch, nothing_kept):
    zero = lambda lat, lon, px, X, Y: {}              # noqa: E731
    monkeypatch.setattr(basemap, "cover_at", zero)
    for name in PLACES:
        scenery.stand(*_xy(*PLACES[name]))


def test_it_asks_nothing_of_the_network(monkeypatch, nothing_kept):
    import socket
    def no(*_a, **_k):
        raise AssertionError("asked the network")
    monkeypatch.setattr(tiles, "network_allowed", no)
    monkeypatch.setattr(socket.socket, "connect", no)
    basemap.set_ground_online(True)                   # (even with an online layer chosen before)
    try:
        for name in ("dense city", "coast"):
            at = PLACES[name]
            scenery.glb(scenery.around(*_xy(*at), [at[0]], [at[1]], [1000.0]), False)
    finally:
        basemap.set_ground_online(False)


def test_nothing_that_gives_an_answer_reads_it():
    """Only the map's own route knows the module: no number, finding, height or report can read an invented thing."""
    who = []
    for top in ("app", "svcore", "signalviewer"):
        for d, _s, fs in os.walk(os.path.join(ROOT, top)):
            for f in fs:
                if f.endswith(".py") and f != "scenery.py":
                    with open(os.path.join(d, f), encoding="utf-8") as q:
                        if re.search(r"import[^\n]*\bscenery\b", q.read()):
                            who.append(f)
    assert who == ["maps.py"]


# ------------------------------------------------------------------ the budget
@pytest.mark.parametrize("name", ["dense city", "wet forest"])
def test_what_stands_round_a_place_is_within_the_budget(name):
    at, n, size = PLACES[name], 0, 0
    for xy in scenery.tiles_round(*at, scenery.NEAR_M):
        t = scenery.around(*xy, [at[0]], [at[1]], [5000.0])
        n += len(t)
        if len(t):
            data, about = scenery.glb(t, False)
            assert data[:4] == b"glTF" and about["things"] == len(t)
            size += len(data)
    assert 2000 < n <= MAX_THINGS, n
    assert size < MAX_MB * 1e6, size


def test_a_tile_is_quick_and_little_is_kept(monkeypatch):
    import time
    scenery.stand(*_xy(10.0, 10.0))                   # (the data read)
    for name in PLACES:
        x, y = _xy(*PLACES[name])
        t0 = time.process_time()
        scenery.stand(x + 7, y + 7)
        assert time.process_time() - t0 < TILE_S, name
    # as many as are kept, each as heavy as the heaviest tile of the densest places, and the other two memories full
    worst = max((scenery.stand(*xy) for name in ("dense city", "wet forest") for xy in _round(*PLACES[name], 2)), key=lambda t: t.nbytes)
    monkeypatch.setattr(scenery, "_kept", type(scenery._kept)(scenery.KEPT))
    for i in range(2 * scenery.KEPT):
        scenery._kept.put(i, (worst, scenery.NONE))
    for i in range(200):
        scenery._ground_tile(i, 9000, ("test",))
    for i in range(12):
        scenery._towns(200 + i, 200)
    assert len(scenery._kept) == scenery.KEPT and scenery._ground_tile.cache_info().currsize == 96 and scenery._towns.cache_info().currsize == 6
    assert scenery.kept_bytes() < CACHE_MB * 1e6


def test_every_kind_is_drawn_where_it_stands():
    """The mesh of a tile (St. Louis: houses, trees and bridges) is over its things' footprints, in either mode: a bridge that could not be drawn took its
    whole tile with it."""
    at = (38.632, -90.1985)
    for xy in _round(*at):
        t = scenery.stand(*xy)
        for light in (False, True):
            data, about = scenery.glb(t, False, light=light)
            n = int.from_bytes(data[12:16], "little")
            doc = json.loads(data[20:20 + n])
            a = doc["accessors"][0]
            q = np.frombuffer(data[28 + n:], "<u2", a["count"] * 4).reshape(-1, 4)[:, :3]
            m = np.array(doc["nodes"][0]["matrix"]).reshape(4, 4).T
            p = (q @ m[:3, :3].T + m[:3, 3])[:, :2]
            box = _local(scenery.corners(t).reshape(-1, 2), (about["lat"], about["lon"]))
            assert np.abs(np.array([p.min(0) - box.min(0), p.max(0) - box.max(0)])).max() < 3, xy
            from scipy.spatial import cKDTree
            assert cKDTree(p).query(box)[0].max() < 8
    assert sum(_of(scenery.stand(*xy), "bridge").sum() for xy in _round(*at)) > 20


def test_its_colours_are_no_tracks_hue():
    """Pale and local: nothing as strong as a track, an error (blue to orange) or a finding."""
    import colorsys
    for dark in (False, True):
        for c in scenery.inks(dark):
            h, s, v = colorsys.rgb_to_hsv(*(np.array(c) / 255))
            assert s < (0.5 if 60 <= h * 360 <= 170 else 0.36), c               # (a tree may be green)


@pytest.mark.parametrize("light", [False, True])
def test_each_shape_is_whole_and_turned_outwards(light):
    """A face that looks inwards is not drawn: what is over the ground under the faces that look up, less what is under those that look down, is the
    thing's own volume (half of it was missing under a pitched roof)."""
    def volume(t):
        data, _ = scenery.glb(t, False, light=light)
        n = int.from_bytes(data[12:16], "little")
        doc = json.loads(data[20:20 + n])
        a, v = doc["accessors"], doc["bufferViews"]
        q = np.frombuffer(data[28 + n:], "<u2", a[0]["count"] * 4).reshape(-1, 4)[:, :3]
        m = np.array(doc["nodes"][0]["matrix"]).reshape(4, 4).T
        p = q @ m[:3, :3].T + m[:3, 3]
        f = np.frombuffer(data[28 + n:], "<u2" if a[2]["componentType"] == 5123 else "<u4", a[2]["count"], v[2]["byteOffset"]).reshape(-1, 3)
        A, B, C = (p[f[:, i]] for i in range(3))
        return float((((B - A)[:, 0] * (C - A)[:, 1] - (B - A)[:, 1] * (C - A)[:, 0]) / 2 * (A[:, 2] + B[:, 2] + C[:, 2]) / 3).sum())
    one = lambda kind, size, h, **k: volume(scenery.Things.of(kind, [10.0], [20.0], [size], [h], [0.0], turn=0.7, **k))       # noqa: E731
    assert one("block", (20, 10), 9.0) == pytest.approx(20 * 10 * 9, rel=0.02)
    for size in ((12, 8), (8, 12)):
        assert one("house", size, 8.0, roof=3.0) == pytest.approx(12 * 8 * (5 + 1.5), rel=0.25)
    for kind, share in (("tree", 0.15), ("conifer", 0.1)):
        assert one(kind, (6, 6), 10.0) > share * 360, kind
    assert one("bridge", (16, 16), 6.0, ends=[(6.0, 6.0, 0)]) == pytest.approx(16 * 16 * 6, rel=0.05)
