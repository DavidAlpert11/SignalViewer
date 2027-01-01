"""MAP M6, the trial: what really stands there (app/stands.py, tools/make_stands.py). THE KNOWN ANSWERS AND THE LIMITS, written before the
code (2027-01-01) from docs/dev/briefs/MAP_2_0.md and the trial's brief; not loosened after a result."""
import glob
import math
import os

import numpy as np
import pytest

from app import stands

# ---- the limits
MAX_THINGS = 20_000           # drawn at once
NEAR_M = 2_000.0              # from the track; further is not drawn
STEP_M = 0.3                  # a corner of a footprint may move this much in the file, not more
TRIAL_BYTES = 1_000_000       # the trial's data in the repository, all of it
BYTES_A_BUILDING = 16.0       # 15 MB would then hold a million

LAT, LON = 32.78, 35.64
MY, MX = 111_320.0, 111_320.0 * math.cos(math.radians(LAT))


def at(x, y):
    return (LON + x / MX, LAT + y / MY)


def box(x, y, w=10.0, d=10.0, h=8.0, how="height", kind=""):
    return {"rings": [[at(x, y), at(x + w, y), at(x + w, y + d), at(x, y + d)]], "h": h, "how": how if h is not None else None, "kind": kind}


def area_of(buildings=(), masts=(), woods=(), bridges=()):
    return stands.decode(stands.encode(list(buildings), list(masts), list(woods), list(bridges)))


def metres(ring):
    r = np.asarray(ring, float)
    return np.column_stack([(r[:, 0] - LON) * MX, (r[:, 1] - LAT) * MY])


# ---- the file
def test_a_footprint_comes_back_within_the_step_whatever_its_shape():
    rng = np.random.default_rng(6)
    put = []
    for i in range(600):                                  # few corners and many, tiny and huge, over the cells' edges and both their sides
        n = int(rng.choice([3, 4, 5, 8, 40, 300]))
        a = np.sort(rng.uniform(0, 2 * np.pi, n))
        r = rng.choice([1.5, 8, 60, 900]) * rng.uniform(0.6, 1, n)
        cx, cy = rng.uniform(-4000, 4000, 2)
        put.append({"rings": [[at(cx + q * math.cos(b), cy + q * math.sin(b)) for q, b in zip(r, a)]], "h": float(rng.choice([2.5, 9, 31.4, 238.4])), "how": "height", "kind": ""})
    got = area_of(put)
    assert len(got.buildings) == len(put)                 # none is lost
    mids = {tuple(np.round(metres(b["rings"][0]).mean(0), 0)): b for b in got.buildings}
    for b in put:
        m = metres(b["rings"][0])
        near = min(got.buildings, key=lambda g: abs(len(g["rings"][0]) - len(m)) * 1e6 + np.abs(metres(g["rings"][0]).mean(0) - m.mean(0)).sum())
        assert np.abs(metres(near["rings"][0]) - m).max() <= STEP_M
        assert near["h"] == pytest.approx(b["h"], abs=0.051)
    assert mids


def test_a_height_that_is_not_known_stays_not_known_and_floors_say_so():
    got = area_of([box(0, 0, h=None), box(50, 0, h=9.3, how="floors"), box(100, 0, h=20)])
    assert sorted((b["how"] or "none", b["h"]) for b in got.buildings) == [("floors", pytest.approx(9.3, abs=0.05)), ("height", pytest.approx(20)), ("none", None)]


def test_a_courtyard_and_an_empty_area_and_masts_come_back():
    yard = box(0, 0, 40, 40)
    yard["rings"].append([at(10, 10), at(30, 10), at(30, 30), at(10, 30)])
    got = area_of([yard], [{"lon": at(5, 5)[0], "lat": at(5, 5)[1], "h": None, "kind": "power_tower"}, {"lon": at(90, 5)[0], "lat": at(90, 5)[1], "h": 45.0, "kind": "communication_tower"}])
    assert [len(b["rings"]) for b in got.buildings] == [2]
    assert [(m["kind"], m["h"]) for m in got.masts] == [("power_tower", None), ("communication_tower", pytest.approx(45))]
    assert area_of().buildings == [] and area_of().masts == []


def test_a_file_of_a_later_version_or_a_torn_one_is_refused_in_words():
    good = stands.encode([box(0, 0)], [], [], [])
    for bad in (b"", good[:30], b"x" + good[1:], good[:-3]):
        with pytest.raises(ValueError, match="stands"):
            stands.decode(bad)


def test_the_trials_data_is_light():
    files = glob.glob(os.path.join(stands.DATA, "*" + stands.EXT))
    assert files
    assert sum(os.path.getsize(f) for f in files) < TRIAL_BYTES
    n = sum(len(stands.read(f).buildings) for f in files)
    assert sum(os.path.getsize(f) for f in files) / n <= BYTES_A_BUILDING


# ---- the roof: its triangles cover the footprint, no more and no less
@pytest.mark.parametrize("name, rings, area", [
    ("triangle", [[(0, 0), (10, 0), (0, 10)]], 50),
    ("square, clockwise", [[(0, 0), (0, 10), (10, 10), (10, 0)]], 100),
    ("an L", [[(0, 0), (20, 0), (20, 10), (10, 10), (10, 20), (0, 20)]], 300),
    ("corners on a straight wall", [[(0, 0), (5, 0), (10, 0), (10, 5), (10, 10), (0, 10)]], 100),
    ("a corner twice", [[(0, 0), (10, 0), (10, 0), (10, 10), (0, 10)]], 100),
    ("a comb", [[(0, 0), (50, 0), (50, 20), (40, 20), (40, 5), (30, 5), (30, 20), (20, 20), (20, 5), (10, 5), (10, 20), (0, 20)]], 50 * 20 - 2 * 150),
    ("a courtyard", [[(0, 0), (40, 0), (40, 40), (0, 40)], [(10, 10), (10, 30), (30, 30), (30, 10)]], 1200),
    ("two courtyards", [[(0, 0), (70, 0), (70, 30), (0, 30)], [(10, 10), (20, 10), (20, 20), (10, 20)], [(50, 10), (60, 10), (60, 20), (50, 20)]], 1900),
])
def test_the_roof_covers_the_footprint(name, rings, area):
    xy, tri = stands.triangles([np.asarray(r, float) for r in rings])
    p = xy[tri]
    cross = (p[:, 1, 0] - p[:, 0, 0]) * (p[:, 2, 1] - p[:, 0, 1]) - (p[:, 1, 1] - p[:, 0, 1]) * (p[:, 2, 0] - p[:, 0, 0])
    assert (cross >= -1e-9).all()                          # all face up
    assert cross.sum() / 2 == pytest.approx(area, rel=1e-6)


# ---- what is drawn
def test_only_what_is_near_the_track_is_chosen_the_nearest_first_and_the_rest_is_counted():
    got = area_of([box(x, 0) for x in range(0, 4000, 100)])
    pick = stands.choose(got, [LAT], [LON])
    assert len(pick.buildings) == 21 and pick.left == 0    # 0, 100 ... 2000 m from the track; the further ones are not "left out", they are far
    few = stands.choose(got, [LAT], [LON], most=5)
    assert len(few.buildings) == 5 and few.left == 16
    assert max(metres(b["rings"][0])[:, 0].min() for b in few.buildings) < 500
    assert stands.choose(got, [], []).things == 0           # a file without a track draws none of it
    assert stands.choose(got, [10.0], [10.0]).things == 0    # nor one flown elsewhere
    assert stands.choose(got, [float("nan"), LAT], [float("nan"), LON]).things == 21


def test_never_more_things_than_the_budget_and_masts_go_first():
    many = [box(20 * (i % 170) - 1700, 20 * (i // 170) - 1400, 8, 8) for i in range(23_000)]
    masts = [{"lon": at(1500, i)[0], "lat": at(1500, i)[1], "h": None, "kind": "power_tower"} for i in range(50)]
    pick = stands.choose(area_of(many, masts), [LAT], [LON])
    assert pick.things <= MAX_THINGS and len(pick.masts) == 50      # what a flight can hit is never what is left out
    assert pick.left > 0


def test_the_light_mode_draws_what_can_be_hit_and_the_nearest_buildings_only():
    got = area_of([box(x, 0) for x in range(0, 2000, 50)], [{"lon": at(1500, 0)[0], "lat": at(1500, 0)[1], "h": None, "kind": "mast"}],
                  [{"rings": [[at(0, 50), at(300, 50), at(300, 300), at(0, 300)]]}])
    pick = stands.choose(got, [LAT], [LON], light=True)
    assert len(pick.masts) == 1 and pick.trees == 0 and 0 < len(pick.buildings) <= 10


# ---- how near it came. The ground is flat at 0 here; the vehicle's height is over the same zero
def nearest(points, things, t=None, **k):
    p = np.asarray(points, float)
    lonlat = np.array([at(x, y) for x, y in p[:, :2]])
    return stands.nearest(things, np.arange(len(p), dtype=float) if t is None else t, lonlat[:, 1], lonlat[:, 0], p[:, 2], ground=lambda la, lo: np.zeros(len(np.atleast_1d(la))), **k)


TOL = 0.35                     # the step of the file, and of the walk along the track


@pytest.mark.parametrize("name, points, want", [
    ("over the roof", [(5, 5, 20)], 12.0),
    ("beside the wall, lower than the roof", [(25, 5, 4)], 15.0),
    ("beside and above: the edge of the roof", [(13, 5, 12)], 5.0),
    ("off a corner", [(13, 14, 2)], 5.0),
    ("inside", [(5, 5, 3)], 0.0),
    ("between two samples", [(-100, 15, 5), (100, 15, 5)], 5.0),
    ("through it between two samples", [(-100, 5, 5), (100, 5, 5)], 0.0),
])
def test_the_nearest_building(name, points, want):
    got = nearest(points, area_of([box(0, 0)]))
    assert got["d"] == pytest.approx(want, abs=TOL), name
    assert got["known"] == "height"


def test_the_time_is_of_the_nearest_moment_and_a_hole_in_the_recording_is_not_bridged():
    b = area_of([box(0, 0)])
    got = nearest([(-100, 15, 5), (100, 15, 5)], b, t=np.array([10.0, 30.0]))
    assert 19 <= got["t"] <= 22                            # anywhere beside the wall (x 0 - 10): t 20 - 21
    nan = float("nan")
    hole = nearest([(-100, 15, 5), (nan, nan, nan), (100, 15, 5)], b)
    assert hole["d"] == pytest.approx(math.hypot(90, 5), abs=TOL)      # only the samples on either side


def test_of_several_times_over_one_building_the_first_is_told():
    got = nearest([(-100, 5, 3), (5, 5, 3), (300, 5, 3), (5, 5, 3), (-100, 5, 3)], area_of([box(0, 0)]))
    assert got["d"] == got["beside"] == 0 and got["t"] == pytest.approx(100 / 105, abs=0.01) and got["beside_t"] == got["t"]


def test_a_mast_of_unknown_height_gives_the_distance_beside_it_and_says_what_is_not_known():
    m = [{"lon": at(0, 0)[0], "lat": at(0, 0)[1], "h": None, "kind": "power_tower"}]
    got = nearest([(30, 40, 90)], area_of([], m))
    assert got["beside"] == pytest.approx(50, abs=TOL) and got["known"] == "none"
    assert got["d"] is None                                # never a number made of a guessed height
    tall = nearest([(30, 40, 90)], area_of([], [{**m[0], "h": 90.0}]))
    assert tall["d"] == pytest.approx(50, abs=TOL) and tall["known"] == "height"


def test_an_unknown_building_nearer_than_a_known_one_is_not_hidden_behind_it():
    got = nearest([(5, 5, 30)], area_of([box(0, 0, h=None), box(100, 0, h=8)]))
    assert got["d"] == pytest.approx(math.hypot(95, 22), abs=TOL)       # the nearest whose height is known
    assert got["unknown"]["beside"] == pytest.approx(0, abs=TOL)      # ... and one of no known height right under it


def test_nothing_near_or_no_height_or_no_data_is_said_not_made_up():
    assert nearest([(5000, 0, 10)], area_of([box(0, 0)])) is None
    nan = float("nan")
    flat = nearest([(25, 5, nan)], area_of([box(0, 0)]))
    assert flat["d"] is None and flat["beside"] == pytest.approx(15, abs=TOL)
    assert nearest([(nan, nan, nan)], area_of([box(0, 0)])) is None


# ---- what goes to the page: read back as any glTF reader would
def world(glb):
    """Every corner of every thing of a glb on the earth: [[lat, lon, height] ...] for each node (each instance)."""
    import json
    import struct
    n = struct.unpack_from("<I", glb, 12)[0]
    doc, body = json.loads(glb[20:20 + n]), glb[28 + n:]

    def get(i):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        kind, wide = {5123: "<u2", 5126: "<f4", 5121: "u1", 5125: "<u4"}[a["componentType"]], {"VEC3": 3, "SCALAR": 1}[a["type"]]
        k = np.dtype(kind).itemsize
        step = v.get("byteStride", k * wide)
        raw = np.frombuffer(body, dtype="u1", count=step * a["count"], offset=v["byteOffset"]).reshape(a["count"], step)[:, :k * wide]
        return raw.copy().view(kind).astype(float)
    frame, out = stands._frame(doc["extras"]["lat"], doc["extras"]["lon"]), []
    for node in doc["nodes"]:
        p = get(doc["meshes"][node["mesh"]]["primitives"][0]["attributes"]["POSITION"])
        many = node.get("extensions", {}).get("EXT_mesh_gpu_instancing")
        if many:
            sets = [p * s + t for s, t in zip(get(many["attributes"]["SCALE"]), get(many["attributes"]["TRANSLATION"]))]
        else:
            m = np.array(node["matrix"]).reshape(4, 4).T
            sets = [(m[:3, :3] @ p.T).T + m[:3, 3]]
        for q in sets:
            e = (frame[:3, :3] @ q.T).T + frame[:3, 3]
            lat = np.arctan2(e[:, 2], np.hypot(e[:, 0], e[:, 1]) * (1 - 6.69437999014e-3))
            for _ in range(5):
                nn = 6378137 / np.sqrt(1 - 6.69437999014e-3 * np.sin(lat) ** 2)
                h = np.hypot(e[:, 0], e[:, 1]) / np.cos(lat) - nn
                lat = np.arctan2(e[:, 2], np.hypot(e[:, 0], e[:, 1]) * (1 - 6.69437999014e-3 * nn / (nn + h)))
            out.append(np.column_stack([np.degrees(lat), np.degrees(np.arctan2(e[:, 1], e[:, 0])), h]))
    return out


def test_a_building_and_a_mast_are_drawn_where_they_stand_and_as_high_as_they_are():
    b = [box(0, 0, 20, 30, h=17.0), box(1900, 1900, 20, 30, h=33.0)]                          # (one of them far from the frame's middle)
    m = [{"lon": at(-1500, 700)[0], "lat": at(-1500, 700)[1], "h": 45.0, "kind": "communication_tower"}]
    a = area_of(b, m)
    body, about = stands.glb(stands.Pick(a.buildings, a.masts, off=np.zeros(2)), False, lambda la, lo: np.full(len(la), -200.0))
    assert about["buildings"] == 2 and about["known"] == 2
    pts = np.vstack(world(body))
    for x, y, h in ((0, 0, 17), (20, 30, 17), (1900, 1900, 33), (1920, 1930, 33)):
        lo, la = at(x, y)
        d = np.hypot((pts[:, 1] - lo) * MX, (pts[:, 0] - la) * MY)
        corner = pts[d < 0.4]
        assert len(corner) and corner[:, 2].max() == pytest.approx(-200 + h, abs=0.15), (x, y)
        assert corner[:, 2].min() < -200                                                       # its walls go into the ground
    lo, la = at(-1500, 700)
    mast = pts[np.hypot((pts[:, 1] - lo) * MX, (pts[:, 0] - la) * MY) < 3]
    assert mast[:, 2].max() == pytest.approx(-155, abs=0.2) and mast[:, 2].min() == pytest.approx(-200, abs=0.2)


def test_the_map_asks_and_is_answered_or_told_that_nothing_is_known_there():
    from fastapi.testclient import TestClient

    from app.main import app
    c = TestClient(app)
    got = c.post("/api/stands", json={"lat": [32.784, None, 32.785], "lon": [35.642, None, 35.643]})
    assert got.status_code == 200 and got.content[:4] == b"glTF"
    assert c.post("/api/stands", json={"lat": [51.0], "lon": [0.0]}).status_code == 204
    assert c.post("/api/stands", json={"lat": [], "lon": []}).status_code == 204
    assert c.post("/api/stands", json={"lat": [1.0], "lon": []}).status_code == 400
