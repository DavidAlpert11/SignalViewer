"""SWP-1, the promise in numbers: the next runs reach combinations that meet every limit, and the best of them, on problems with a
known answer (steer_cases.py; the whole table, with random choice and an older engine beside it: `python tools/steer_bench.py`).
A case that fails here is a fault of the engine: the numbers below are not to be loosened to pass."""
import math

import pytest

from steer_cases import by_genetic, by_near, cases, known_best, play

ALL = {c.name: c for c in cases()}
# the round by which a combination meets every limit, and the distance from the best (a share of the goal's scale) by the end
NEAR = {"far, 9 runs": (5, 0.005), "far, 25 runs": (4, 0.005), "far, tiny": (6, 0.005), "against": (5, 0.02), "edge": (3, 0.002), "scenarios": (6, 0.01),
        "2 params": (4, 0.005), "5 params": (6, 0.005), "10 params": (10, 0.01), "words": (7, 0.01), "failed runs": (8, 0.02), "two valleys": (12, 0.01),
        "rough": (6, 0.01), "yes / no": (10, 0.03), "flat far away": (7, 0.01), "easy": (1, 0.005), "drone": (1, 0.01)}


@pytest.mark.parametrize("name", NEAR)
def test_near_the_best_meets_the_limits_and_finds_the_best(name):
    c, (by, gap) = ALL[name], NEAR[name]
    p = play(c, by_near, seed=1, until=gap)
    assert not p.stopped and p.first_valid is not None and p.first_valid <= by, (p.first_valid, p.closest)
    assert p.gap(c) <= gap, (p.best, c.best)
    assert all(b <= a + 1e-12 for a, b in zip(p.closest, p.closest[1:]))


@pytest.mark.parametrize("name", ["against", "scenarios", "words", "10 params", "two valleys"])
def test_the_genetic_algorithm_goes_by_the_limits_too(name):
    c = ALL[name]
    p = play(c, by_genetic, seed=1, how="genetic", until=0.03)
    far = 0.05 if name == "10 params" else 0.03               # (slower than near the best there; it was 0.11 before)
    assert p.first_valid is not None and p.gap(c) <= far, (p.first_valid, p.best, p.stopped)


def test_no_solution_ends_at_the_nearest_one_between_the_two_limits():
    p = play(ALL["no solution"], by_near, seed=1, rounds=6)
    assert p.first_valid is None and not p.stopped
    assert p.values is not None and math.hypot(p.values["x"] - 50, p.values["y"] - 40) <= 2       # 10 from each: neither met at the other's cost


def test_the_known_best_is_the_best():
    for name in ("edge", "failed runs", "words"):
        assert known_best(ALL[name]) == pytest.approx(ALL[name].best, rel=0.02)
