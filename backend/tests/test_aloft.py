"""Is the vehicle off the ground, how high was it at its highest, and where do two tracks cross (svcore/aloft.py).

The answers here are known by construction and were written before the rule was first run (M1, 2026-12-31). What the rule cannot know is written
as a case too: it is said, not hidden."""
import numpy as np
import pytest

from svcore import aloft as al

RNG = np.random.default_rng(7)


def hop(n=600, dt=0.2, top=40.0, up=0.15, down=0.85):
    """on the ground, up, level, down, on the ground"""
    x = np.arange(n) / n
    return np.arange(n) * dt, top * np.clip(np.minimum((x - up) / 0.1, (down - x) / 0.1), 0, 1)


def hills(n, high=120.0, turns=3.0):
    return 300 + high * np.sin(np.linspace(0, 2 * np.pi * turns, n))


# ---- off the ground: yes
@pytest.mark.parametrize("kind", ["drone", "uav", "missile", ""])
@pytest.mark.parametrize("ref", ["msl", "home", "agl"])
def test_a_flight_of_40_m_is_off_the_ground_whoever_flies_it_and_whatever_its_heights_are_above(kind, ref):
    t, up = hop()
    assert al.aloft(t, 210 + up, np.full(len(t), 210.0), kind, ref)


@pytest.mark.parametrize("name,t,up", [
    ("twelve samples", np.arange(12) * 10.0, np.array([0, 0, 8, 30, 40, 40, 41, 40, 30, 10, 0, 0.0])),
    ("dense on the ground, four samples in the air", np.r_[np.linspace(0, 100, 50_000), [105, 110, 115, 120]], np.r_[np.zeros(50_000), [30, 40, 40, 30]]),
    ("ten seconds in an hour", np.arange(36_000) * 0.1, np.where((np.arange(36_000) > 20_000) & (np.arange(36_000) < 20_100), 30.0, 0.0)),
    ("cut while it climbs", np.arange(500) * 0.2, np.clip(np.arange(500) - 450, 0, None) * 1.0),
    ("already up, lands", np.arange(500) * 0.2, np.clip(100 - np.arange(500) * 0.3, 0, None)),
    ("in the air for all but a hundredth of it", np.arange(1000) * 0.2, np.where(np.arange(1000) < 990, 60.0, 0.0)),
    ("a shot of two seconds", np.arange(200) * 0.01, 50 * np.sin(np.linspace(0, np.pi, 200))),
])
def test_few_many_uneven_and_at_the_edges(name, t, up):
    for kind in ("drone", ""):
        assert al.aloft(t, 210 + up, np.full(len(t), 210.0), kind), (name, kind)


def test_level_flight_is_known_by_its_height_alone():
    t = np.arange(600) * 0.5
    flat = np.zeros(600)
    assert al.aloft(t, flat + 3000, flat, "missile") and al.aloft(t, flat + 100, flat, "uav")
    assert al.aloft(t, flat + 3000, flat, "")
    assert al.aloft(t, flat + 12, flat, "drone", "agl")                     # (its heights are above the ground: twelve metres are twelve metres)


def test_a_flight_over_hills_whose_ground_is_known_every_few_kilometres():
    t = np.arange(800) * 0.5
    g = hills(800)
    spread = np.full(800, 90.0)
    assert al.aloft(t, g + hop(800)[1] * 10, g, "", "msl", spread)            # 400 m up: past what the ground may be wrong by


def test_heights_recorded_over_the_ground_need_no_known_ground():
    t, up = hop(top=100)
    g = hills(len(t))
    assert al.aloft(t, g + up, g, "drone", "agl", np.full(len(t), 900.0)) and not al.aloft(t, g + up, g, "drone", "msl", np.full(len(t), 900.0))


# ---- off the ground: no
@pytest.mark.parametrize("kind", ["vehicle", "ship"])
def test_a_ground_vehicle_and_a_boat_never(kind):
    t, up = hop(top=400)
    assert not al.aloft(t, 210 + up, np.full(len(t), 210.0), kind)


def test_a_car_nothing_says_is_one_climbs_a_hill_with_the_ground():
    n = 3000
    t, g = np.arange(n) * 0.2, hills(n)
    wrong = 12 * np.sin(np.linspace(0, 40, n))                                # the ground known every 139 m: a dozen metres off, both ways
    assert not al.aloft(t, g + wrong, g, "") and not al.aloft(t, g + wrong + 40, g, "")      # (and a receiver 40 m off all the way: the geoid)


def test_a_car_over_ground_known_every_few_kilometres():
    n = 3000
    t, g = np.arange(n) * 0.2, hills(n)
    assert not al.aloft(t, g + 80 * np.sin(np.linspace(0, 40, n)), g, "", "msl", np.full(n, 85.0))


def test_what_stands_or_is_measured_badly_does_not_fly():
    t = np.arange(3000) * 0.2
    g = np.full(3000, 210.0)
    assert not al.aloft(t, g + RNG.normal(0, 1.0, 3000), g, "drone")
    h = g.copy(); h[1000] += 500                                               # one wild sample
    assert not al.aloft(t, h, g, "drone") and not al.aloft(t, h, g, "")
    k = np.arange(20) * 10.0                                                   # (also where samples are far apart)
    h = np.full(20, 210.0); h[7] += 500
    assert not al.aloft(k, h, np.full(20, 210.0), "drone")
    assert not al.aloft(t, g + 25 + RNG.normal(0, 1.0, 3000), g, "")            # a boat with no name: the geoid, and the waves


def test_nothing_known_is_no():
    t, up = hop()
    none = np.full(len(t), np.nan)
    assert not al.aloft(t, none, np.zeros(len(t)), "drone") and not al.aloft(t, 210 + up, none, "drone")
    assert not al.aloft(t[:1], up[:1] + 99, up[:1], "drone") and not al.aloft(t[:0], up[:0], up[:0], "drone")


def test_half_of_it_unknown_is_read_by_the_rest():
    t, up = hop()
    h, g = 210 + up, np.full(len(t), 210.0)
    h[::2] = np.nan
    assert al.aloft(t, h, g, "drone")


def test_what_the_rule_does_not_know():
    """Said in the docs: a hover at three metres; something nobody named that rises less than thirty; or keeps under 150 m all the way over flat ground."""
    t, up = hop(top=3.0)
    g = np.full(len(t), 210.0)
    assert not al.aloft(t, g + up, g, "drone")
    assert not al.aloft(t, g + hop(top=25.0)[1], g, "")
    assert not al.aloft(t, g + 120, g, "")


def test_what_never_rose_over_the_ground_itself_is_not_off_it():
    """A tunnel under a mountain and back out, a vehicle under the water that comes up: they rose, and not over the ground."""
    t = np.arange(0, 600, 1.0)
    g = np.full(600, 30.0)
    for kind in ("", "uav", "drone"):
        assert not al.aloft(t, g - np.where((t > 200) & (t < 300), 200, 0), g, kind), kind
        assert not al.aloft(t, -50 + 45 * np.sin(t / 200), np.zeros(600), kind), kind


# ---- the highest point
def test_a_highest_point_on_the_ground_or_under_it_is_no_height():
    assert al.peak(np.array([1.0, 5.0, 3.0]), np.full(3, 5.0)) is None and al.peak(np.array([-9.0, -5.0, -7.0]), np.zeros(3)) is None


def test_one_wild_sample_is_not_the_highest_point():
    t, up = hop(top=60.0)
    h = 210 + up
    h[300] += 5000
    i, over = al.peak(h, np.full(len(h), 210.0))
    assert i != 300 and over == pytest.approx(60, abs=0.5)
    for k in (0, len(h) - 1):                                  # at either end too
        h = 210 + up
        h[k] += 5000
        assert al.peak(h, np.full(len(h), 210.0))[1] == pytest.approx(60, abs=0.5)
    assert al.peak(np.array([0, 30, 60, 30, 0.0]), np.full(5, -1.0)) == (2, 61.0)      # the top of five samples is a top


def test_the_highest_point_and_its_height_over_the_ground_there():
    h = np.array([10, 50, 90, 120, 118, 30.0])
    g = np.array([10, 10, 60, 100, 10, 10.0])
    assert al.peak(h, g) == (3, 20.0)                                          # (the highest point of the track, not the deepest valley under it)
    assert al.peak(np.array([np.nan, 5, 7, 7]), np.zeros(4)) == (2, 7.0)       # the first of two
    assert al.peak(np.full(3, np.nan), np.zeros(3)) is None and al.peak(np.array([]), np.array([])) is None
    assert al.peak(np.array([5.0, 9.0]), np.array([0.0, np.nan])) is None      # the ground is not known there: no number is made up


# ---- crossings, seen from above
def line(*p):
    return tuple(np.array(v, dtype=float) for v in zip(*p))


def test_two_lines_cross_once_each_with_its_own_height():
    got = al.crossings(line((0, 0, 100), (10, 10, 200)), line((0, 10, 50), (10, 0, 50)))
    assert len(got) == 1
    x, y, ha, hb = got[0]
    assert (x, y, ha, hb) == pytest.approx((5, 5, 150, 50))


def test_a_crossing_at_a_sample_is_one_crossing():
    a = line((0, 0, 1), (5, 5, 1), (10, 10, 1))
    assert len(al.crossings(a, line((0, 10, 2), (5, 5, 2), (10, 0, 2)))) == 1
    assert len(al.crossings(a, line((0, 10, 2), (10, 0, 2)))) == 1


def test_no_crossing_apart_side_by_side_or_over_a_hole():
    a = line((0, 0, 1), (10, 0, 1))
    assert al.crossings(a, line((0, 5, 1), (10, 5, 1))) == [] and al.crossings(a, line((2, 0, 1), (8, 0, 1))) == []
    assert al.crossings(a, line((5, 3, 1), (5, 9, 1))) == []
    n = np.nan
    assert al.crossings(line((0, 0, 1), (4, 4, 1), (n, n, n), (6, 6, 1), (10, 10, 1)), line((0, 10, 2), (10, 0, 2))) == []
    assert al.crossings(line((0, 0, n), (10, 10, n)), line((0, 10, 2), (10, 0, 2))) == []      # a height nobody recorded is not said
    assert al.crossings(line((0, 0, 1)), a) == [] and al.crossings(a, (np.array([]),) * 3) == []


def test_every_crossing_is_found_with_many_samples_and_with_few():
    """a sine over a straight line crosses it 2 k - 1 times inside; the same with uneven samples"""
    for n in (200, 20_000):
        x = np.sort(np.r_[0, RNG.uniform(0, 1, n - 2) ** 2, 1])                # crowded at one end
        a = (x, np.sin(2 * np.pi * 10 * x + 0.3), np.full(n, 30.0))
        got = al.crossings(a, (np.array([-0.1, 1.1]), np.array([0.0, 0.0]), np.array([10.0, 10.0])))
        want = np.arange(1, 21) / 20 - 0.3 / (2 * np.pi * 10)
        assert len(got) == 20 and [g[0] for g in got] == pytest.approx(want, abs=2e-2 if n == 200 else 1e-3), n


def test_the_ones_shown_are_apart_and_the_rest_are_counted():
    many = [(float(i), 0.0, 10.0, float(i)) for i in range(50)]
    shown, left = al.apart(many, size=100.0, most=4)
    assert len(shown) <= 4 and len(shown) + left == 50
    assert all(np.hypot(a[0] - b[0], a[1] - b[1]) >= 8 for i, a in enumerate(shown) for b in shown[i + 1:])
    assert al.apart([], 10.0, 4) == ([], 0) and al.apart(many[:1], 100.0, 4) == (many[:1], 0)
