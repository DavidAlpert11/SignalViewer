"""Where else does it look like this (svcore/shape.py): planted shapes on a wandering signal are found again - at another
level, on a slope, at another size, speed and sample rate - and nothing is claimed where there is no shape."""
import time

import numpy as np
import pytest

from svcore import shape as sh


def _ring(k):
    u = np.linspace(0, 1, k)
    return 8 * np.sin(2 * np.pi * 2.5 * u) * np.exp(-2.5 * u)


def _planted(n, count, m, seed, dt=0.001, step=0.05):
    """A random walk with `count` rings added to it, each of its own size and speed (the first as it is: the one marked)."""
    r = np.random.default_rng(seed)
    t = np.arange(n) * dt
    y = np.cumsum(r.normal(0, step, n))
    starts = ((np.arange(count) + r.uniform(0.2, 0.7, count)) * (n // count)).astype(int)
    truth = []
    for i, s in enumerate(starts):
        k = m if i == 0 else int(m * r.uniform(0.9, 1.1))
        y[s:s + k] += (1.0 if i == 0 else r.uniform(0.7, 1.4)) * _ring(k) + r.normal(0, 0.02, k)
        truth.append((s * dt, (s + k - 1) * dt))
    return t, y, truth


def _score(places, truth):
    hit = [(a, b) for a, b, _ in places]
    found = sum(any(min(b, d) - max(a, c) > 0.5 * (d - c) for a, b in hit) for c, d in truth)
    false = sum(not any(min(b, d) - max(a, c) > 0.5 * (d - c) for c, d in truth) for a, b in hit)
    return found, false


def test_planted_shapes_are_found_and_the_marked_one_is_first():
    t, y, truth = _planted(200_000, 8, 1000, 1)
    s = sh.make(t, y, *truth[0])
    places = sh.find(t, y, s)
    assert _score(places, truth) == (8, 0)
    assert abs(places[0][0] - truth[0][0]) < 0.01 and places[0][2] > 0.99                 # the stretch itself
    assert [p[2] for p in places] == sorted((p[2] for p in places), reverse=True)
    spans = sorted((a, b) for a, b, _ in places)
    assert all(b0 <= a1 for (_, b0), (a1, _) in zip(spans, spans[1:]))                     # none over another


def test_fifty_in_twenty_million():
    """ACCURACY.md row 14: 50 planted in 20 M samples - found 85 %, false at most 5, under 5 s (not in the core layer)."""
    t, y, truth = _planted(20_000_000, 50, 1000, 2)
    s = sh.make(t, y, *truth[0])
    t0 = time.perf_counter()
    places = sh.find(t, y, s)
    took = time.perf_counter() - t0
    found, false = _score(places, truth)
    assert found >= 43 and false <= 5, (found, false)
    assert took < 5 * float(__import__("os").environ.get("SV_SLOW", "1")), took


def test_a_loose_search_filtered_is_the_strict_one():
    t, y, truth = _planted(100_000, 5, 800, 3)
    s = sh.make(t, y, *truth[0])
    assert [p for p in sh.find(t, y, s, sh.LOOSEST_R) if p[2] >= 0.85] == sh.find(t, y, s, 0.85)


def test_another_level_slope_size_and_sample_rate():
    t = np.arange(0, 100, 0.01)
    y = np.zeros(len(t))
    y[1000:1400] = _ring(400)
    y[5000:5400] = 1.8 * _ring(400)                    # bigger
    y += np.where(t > 40, (t - 40) * 3, 0) + np.where(t > 40, 500, 0)     # on a climb, far away
    y[8000:8400] += 6 * _ring(400)                     # much bigger: not the same thing
    s = sh.make(t, y, 10.0, 13.99)
    def starts(tt, yy):                                # (the tail of the big ring rings like a whole small one: it is one)
        return [round(a) for a, _, _ in sorted(sh.find(tt, yy, s, 0.9)) if not 80.5 < a < 84]
    assert starts(t, y) == [10, 50]
    other = np.arange(0, 100, 0.004)                   # another recording, another rate, an uneven clock
    other = other + np.random.default_rng(0).uniform(-0.001, 0.001, len(other))
    z = np.interp(other, t, y)
    assert starts(other, z) == [10, 50]


def test_gaps_and_holes_are_not_looked_in():
    t, y, truth = _planted(100_000, 5, 800, 4)
    s = sh.make(t, y, *truth[0])
    y = y.copy()
    a = int(truth[1][0] * 1000)
    y[a + 100:a + 120] = np.nan                        # a hole in the second place
    keep = np.ones(len(t), bool)
    b = int(truth[2][0] * 1000)
    keep[b + 100:b + 400] = False                      # a gap in time in the third
    found = sh.find(t[keep], y[keep], s)
    assert _score(found, truth)[1] == 0 and len(found) >= 3
    for hole in ((truth[1][0] + 0.1, truth[1][0] + 0.12), (truth[2][0] + 0.1, truth[2][0] + 0.4)):
        assert not [p for p in found if p[0] < hole[1] and p[1] > hole[0]]               # nothing lies over it


def test_a_long_stretch_is_kept_as_a_thousand_points_and_still_found():
    t, y, truth = _planted(400_000, 4, 20_000, 5, step=0.01)
    s = sh.make(t, y, *truth[0])
    assert len(s["v"]) <= sh.MAX_POINTS + 1
    assert _score(sh.find(t, y, s), truth) == (4, 0)


@pytest.mark.parametrize("values, code", [
    (np.full(500, 3.0), "flat"), (np.linspace(0, 5, 500), "flat"), (np.where(np.arange(500) < 250, np.nan, 1.0), "gaps"),
])
def test_a_stretch_with_no_shape_says_why(values, code):
    with pytest.raises(sh.ShapeError) as e:
        sh.make(np.arange(500.0), values, 0, 499)
    assert e.value.code == code


def test_too_short_and_longer_than_the_recording():
    t = np.arange(1000) * 0.01
    with pytest.raises(sh.ShapeError) as e:
        sh.make(t, np.sin(t), 1.0, 1.03)
    assert e.value.code == "short"
    s = sh.make(t, np.sin(t * 3), 0, 9)
    with pytest.raises(sh.ShapeError) as e:
        sh.find(t[:200], np.sin(t[:200]), s)
    assert e.value.code == "long"


def test_on_samples_keeps_two_places_that_touch_apart():
    t = np.arange(10.0)
    on = sh.on_samples(t, [(1.0, 3.0, 1.0), (4.0, 6.0, 0.9)])
    assert on.tolist() == [0, 1, 1, 0, 1, 1, 0, 0, 0, 0]
