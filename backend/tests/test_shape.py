"""Where else does it look like this (svcore/shape.py): planted shapes on a wandering signal are found again - at another
level, on a slope, at another size, speed and sample rate - and nothing is claimed where there is no shape."""
import os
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
    hit = [(p[0], p[1]) for p in places]
    found = sum(any(min(b, d) - max(a, c) > 0.5 * (d - c) for a, b in hit) for c, d in truth)
    false = sum(not any(min(b, d) - max(a, c) > 0.5 * (d - c) for c, d in truth) for a, b in hit)
    return found, false


def test_planted_shapes_are_found_and_the_marked_one_is_first():
    t, y, truth = _planted(200_000, 8, 1000, 1)
    s = sh.make(t, y, *truth[0])
    places = sh.find(t, y, s).places
    assert _score(places, truth) == (8, 0)
    assert abs(places[0][0] - truth[0][0]) < 0.01 and places[0][2] > 0.99                 # the stretch itself
    assert [p[2] for p in places] == sorted((p[2] for p in places), reverse=True)
    spans = sorted((p[0], p[1]) for p in places)
    assert all(b0 <= a1 for (_, b0), (a1, _) in zip(spans, spans[1:]))                     # none over another


def test_fifty_in_twenty_million(request):
    """ACCURACY.md row 14 on its full size: 50 planted in 20 M samples - found 85 %, false at most 5 (layer "all"). The
    5 s of the row are held by tools/accuracy.py; here a limit of processor time, which a busy machine does not stretch."""
    if request.config.getoption("--layer") != "all":
        pytest.skip('20 million samples: layer "all"')
    t, y, truth = _planted(20_000_000, 50, 1000, 2)
    s = sh.make(t, y, *truth[0])
    t0 = time.process_time()
    places = sh.find(t, y, s).places
    took = time.process_time() - t0
    found, false = _score(places, truth)
    assert found >= 43 and false <= 5, (found, false)
    assert took < 8 * float(os.environ.get("SV_SLOW", "1")), took


def test_a_loose_search_filtered_is_the_strict_one():
    t, y, truth = _planted(100_000, 5, 800, 3)
    s = sh.make(t, y, *truth[0])
    assert [p for p in sh.find(t, y, s, sh.LOOSEST_R).places if p[2] >= 0.85] == sh.find(t, y, s, 0.85).places


def test_another_level_slope_size_and_sample_rate():
    t = np.arange(0, 100, 0.01)
    y = np.zeros(len(t))
    y[1000:1400] = _ring(400)
    y[5000:5400] = 1.8 * _ring(400)                    # bigger
    y += np.where(t > 40, (t - 40) * 3, 0) + np.where(t > 40, 500, 0)     # on a climb, far away
    y[8000:8400] += 10 * _ring(400)                    # ten times: the same thing, and said
    y[9000:9400] += 0.3 * _ring(400)                   # under a third: not it
    s = sh.make(t, y, 10.0, 13.99)
    def found(tt, yy):                                 # (the tails of the big rings ring like a whole small one: each is one)
        return [(round(p[0]), round(p[3])) for p in sorted(sh.find(tt, yy, s, 0.9).places) if not (80.5 < p[0] < 84 or 50.5 < p[0] < 54)]
    assert found(t, y) == [(10, 1), (50, 2), (80, 10)]
    other = np.arange(0, 100, 0.004)                   # another recording, another rate, an uneven clock
    other = other + np.random.default_rng(0).uniform(-0.001, 0.001, len(other))
    assert found(other, np.interp(other, t, y)) == [(10, 1), (50, 2), (80, 10)]


def test_gaps_and_holes_are_not_looked_in():
    t, y, truth = _planted(100_000, 5, 800, 4)
    s = sh.make(t, y, *truth[0])
    y = y.copy()
    a = int(truth[1][0] * 1000)
    y[a + 100:a + 120] = np.nan                        # a hole in the second place
    keep = np.ones(len(t), bool)
    b = int(truth[2][0] * 1000)
    keep[b + 100:b + 400] = False                      # a gap in time in the third
    got = sh.find(t[keep], y[keep], s)
    assert _score(got.places, truth)[1] == 0 and len(got.places) >= 3
    for hole in ((truth[1][0] + 0.1, truth[1][0] + 0.12), (truth[2][0] + 0.1, truth[2][0] + 0.4)):
        assert not [p for p in got.places if p[0] < hole[1] and p[1] > hole[0]]          # nothing lies over it
    assert got.missed == pytest.approx(0.32, abs=0.005)                                  # and it is said: 20 ms of holes, 300 of gap
    assert sh.find(t, _planted(100_000, 5, 800, 4)[1], s).missed == 0


def test_the_memory_goes_by_the_samples_not_by_the_clock():
    """A first sample at 0 and the rest at a date; bursts an hour apart: each stretch between gaps by itself."""
    y = np.zeros(3000)
    y[1100:1500] = _ring(400)
    t = np.r_[0.0, 1.7e9 + np.arange(2999) * 0.01]
    s = sh.make(t, y, t[1100], t[1499])
    assert [round(p[0] - 1.7e9) for p in sh.find(t, y, s).places] == [11]
    bursts = np.arange(3000) * 0.01 + 3600.0 * (np.arange(3000) // 1000)
    assert len(sh.find(bursts, y, s).places) == 1


def test_what_cannot_be_looked_at_is_an_error_never_no_places():
    t, y, truth = _planted(100_000, 5, 800, 4)
    s = sh.make(t, y, *truth[0])                       # 0.8 s
    for tt, yy, code in ((t[:400], y[:400], "long"), (t, np.full(len(t), np.nan), "gaps"),
                         (t[::200], y[::200], "coarse")):           # 4 samples across it
        with pytest.raises(sh.ShapeError) as e:
            sh.find(tt, yy, s)
        assert e.value.code == code


def test_another_unit_is_converted_and_one_that_does_not_convert_is_said():
    t, y, truth = _planted(50_000, 3, 800, 6)
    s = {**sh.make(t, y, *truth[0]), "unit": "m"}
    feet = sh.find(t, y / 0.3048, s, unit="ft").places
    assert [p[:2] for p in feet] == [p[:2] for p in sh.find(t, y, s, unit="m").places] and round(feet[0][3], 2) == 1
    assert [p[:2] for p in sh.find(t, y, s).places] == [p[:2] for p in feet]              # a signal that names none: as it is
    with pytest.raises(sh.ShapeError) as e:
        sh.find(t, y, s, unit="V")
    assert e.value.code == "unit"


def test_every_place_is_counted():
    t = np.arange(0, 300, 0.01)
    y = np.sin(2 * np.pi * t)
    s = sh.make(t, y, 0, 0.99)
    assert len(sh.find(t, y, s).places) == 300 > 250


def test_a_speed_of_its_own_is_found():
    t, y = np.arange(10_000) * 0.01, np.zeros(10_000)
    for at, k in ((1000, 400), (3000, 340), (6000, 470)):
        y[at:at + k] = _ring(k)
    s = sh.make(t, y, 10.0, 13.99)
    assert sorted(round(p[0]) for p in sh.find(t, y, s, 0.95).places) == [10, 30, 60]
    assert sorted(round(p[0]) for p in sh.find(t, y, s, 0.95, speeds=(1.0,)).places) == [10]


@pytest.mark.parametrize("noise, ramp", [(0.02, 10.0), (0.5, 0.0), (0.02, 0.0)])
def test_a_noisy_ramp_or_flat_stretch_has_no_shape(noise, ramp):
    t = np.arange(1000) * 0.01
    y = np.where((t > 3) & (t <= 6), (t - 3) / 3 * ramp, np.where(t > 6, ramp, 0.0)) + np.random.default_rng(0).normal(0, noise, len(t))
    with pytest.raises(sh.ShapeError) as e:
        sh.make(t, y, 3.05, 5.95)
    assert e.value.code == "flat" and "a little before and after" in str(e.value)
    if ramp:
        assert sh.make(t, y, 2.0, 7.0)["v"]            # with its corners it is a shape


def test_upside_down_counts_only_where_no_better_place_lies():
    real = [(0.0, 1.0, 0.9), (5.0, 6.0, 0.6)]
    other = [(0.5, 1.5, 0.8), (5.5, 6.5, 0.8), (3.0, 4.0, 0.7), (6.0, 7.0, 0.55)]
    assert sh.unbeaten(real, other) == [(5.5, 6.5, 0.8), (3.0, 4.0, 0.7), (6.0, 7.0, 0.55)]


def test_a_long_stretch_is_kept_as_a_thousand_points_and_still_found():
    t, y, truth = _planted(400_000, 4, 20_000, 5, step=0.01)
    s = sh.make(t, y, *truth[0])
    assert len(s["v"]) <= sh.MAX_POINTS + 1
    assert _score(sh.find(t, y, s).places, truth) == (4, 0)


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
