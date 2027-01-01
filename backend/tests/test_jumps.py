"""Every jump of one signal and how well its time is known (svcore/jumps.py). The cases of a question about one: tests/test_jump_here.py; the limits: ACCURACY.md row 16."""
import time

import numpy as np
import pytest

from svcore import jumps as J

T = np.arange(0, 60, 0.01)


def noise(k, sd=0.1):
    return np.random.default_rng(k).normal(0, sd, len(T))


def test_the_jump_says_how_much_when_and_within_what():
    j = J.find(T, 4.0 * np.clip((T - 30) / .5, 0, 1) + noise(4))
    assert len(j) == 1
    x = j.fit(0)
    assert x.kind == "ramp" and x.size == pytest.approx(4, abs=.05) and x.rise == pytest.approx(.5, abs=.05) and x.lo <= 30 <= x.hi and x.hi - x.lo < .12


def test_of_two_steps_close_together_neither_is_taken_for_one_rise():
    j = J.find(T, 4.0 * (T >= 30) + 4.0 * (T >= 30.3) + noise(5))
    assert [round(j.fit(k).t, 2) for k in range(len(j))] == [30, 30.3]


def test_a_last_digit_that_flips_is_no_jump_and_a_step_of_a_quiet_command_is():
    rng = np.random.default_rng(6)
    flips = np.round(rng.normal(0, .3, len(T)))                     # an ADC: 0, and now and then +-1
    assert not len(J.find(T, 20 + flips))
    j = J.find(T, 20 + flips + 9 * (T >= 30))
    assert [round(j.fit(k).t, 2) for k in range(len(j))] == [30]
    assert len(J.find(T, 5.0 * (T >= 20) + 2.0 * (T >= 40))) == 2


def test_a_command_from_0_to_360_is_a_jump_and_an_angle_over_north_is_none():
    assert len(J.find(T, 360.0 * (T >= 30))) == 1
    angle = J.find(T, (350 + T) % 360)
    assert not len(angle) and len(angle.turned) == 1
    assert not len(J.find(T, 360.0 * (T >= 30), turn=360.0))         # its unit says degrees
    # noise as wide as 2 pi is no angle
    assert not len(J.find(T, np.random.default_rng(1).normal(0, 1, len(T))))


def test_it_is_fast():
    """Of a machine's own time (a busy machine does not stretch it): six signals of a million samples; row 16 holds the 2 s for sixty."""
    n = 1_000_000
    t = np.arange(n) / 400
    rng = np.random.default_rng(3)
    ys = [rng.normal(0, 1, n) + 10 * (t >= 900) for _ in range(6)]
    began = time.process_time()
    for y in ys:
        J.find(t, y)
    assert time.process_time() - began < 6 * .15


@pytest.mark.parametrize("quiet", ["noise", "wave", "drift", "walk"])
def test_what_always_moves_so_does_not_jump(quiet):
    t = np.arange(0, 300, .01)
    for k in range(10):
        rng = np.random.default_rng(k)
        n = rng.normal(0, 1, len(t))
        y = {"noise": n, "wave": 5 * np.sin(2 * np.pi * t / rng.uniform(3, 30)) + .3 * n, "drift": .1 * t + .3 * n, "walk": np.cumsum(.05 * n)}[quiet]
        assert not len(J.find(t, y))


def test_missing_values_a_hole_and_no_data_at_all():
    y = 5.0 * (T >= 30) + noise(8)
    y[::7] = np.nan
    x = J.find(T, y).fit(0)
    assert x.t == pytest.approx(30, abs=.021) and x.lo <= 30 <= x.hi
    keep = (T < 29.5) | (T > 31)
    x = J.find(T[keep], (5.0 * (T >= 30) + noise(8))[keep]).fit(0)
    assert x.why == "gap" and x.lo == pytest.approx(29.5, abs=.02) and x.hi == pytest.approx(31, abs=.02)
    assert not len(J.find([], [])) and not len(J.find([1.0], [2.0])) and J.find(T, np.full(len(T), np.nan)).dt == 0


def test_a_short_spike_is_one_thing_whichever_side_of_it_noise_lets_be_seen():
    for n in (1, 2, 4):
        for k in range(10):
            y = noise(k, 1.0)
            y[3000:3000 + n] += 12
            f = J.find(T, y)
            xs = [f.fit(q) for q in range(len(f))]
            assert [(x.kind, x.samples, x.i) for x in xs] == [("spike", n, 3000)], (n, k)


def test_a_last_digit_that_turns_is_no_movement():
    alt = np.round(120 + .002 * (T - 30) + .004 * np.sin(T / 3), 2)           # a height written to 0.01 m that hardly changes
    assert len(np.unique(alt)) > 3 and not [x for x in (f.fit(k) for f in [J.find(T, alt)] for k in range(len(f))) if x]


def test_the_dust_of_a_computation_is_no_movement():
    t = np.arange(0, 60, .1)
    y = 10 * (1 - np.exp(-np.maximum(t - t[300] + .1, 0) / 2))                # 0, 0, 1e-16, 0.49 ...
    x = J.find(t, y).fit(0)
    assert (x.lo, x.hi) == pytest.approx((t[299], t[300])) and x.why == "sample"
