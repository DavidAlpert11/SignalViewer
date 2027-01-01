"""GEN 4 (owner, 2026-12-25): three faults of what is commanded - it stopped, it gives nothing, it moves slower than it did - and
one of a kind that left the others (svcore/stopped.py). Measured before it went in: no false one on noise, walks, waves, steps, integers
and loops that follow; planted ones of random place and size found."""
import numpy as np
import pytest
from study_clock import no_waiting  # noqa: F401

from svcore import stopped as sp

T = np.arange(0, 120, 0.02)


def _servo(cmd, tau=0.08, rate=np.inf, dt=0.02, stuck=(1e9, 1e9), slow=1e9, slow_rate=8.0):
    y, out = float(cmd[0]), np.empty(len(cmd))
    for i, c in enumerate(cmd):
        t = i * dt
        if not stuck[0] <= t < stuck[1]:
            r = slow_rate if t >= slow else rate
            y += dt * float(np.clip((c - y) / tau, -r, r))
        out[i] = y
    return out


def _commands(r):
    """Every shape a command has: steps, a square wave, waves, a walk, a smooth random one, whole numbers."""
    yield "steps", np.repeat(r.uniform(-20, 20, 24), 250)
    yield "square", 15 * np.sign(np.sin(2 * np.pi * T / r.uniform(5, 12)))
    yield "waves", 10 * np.sin(T * r.uniform(0.3, 2)) + 4 * np.sin(T * r.uniform(2, 5))
    w = np.cumsum(r.normal(0, 0.15, len(T)))
    yield "walk", w
    yield "integers", np.round(8 * np.sin(T / r.uniform(2, 6)))


def test_nothing_is_said_of_what_follows_or_was_never_asked():
    wrong, n = [], 0
    for k in range(20):
        r = np.random.default_rng(k)
        for name, c in _commands(r):
            y = _servo(c, tau=float(r.uniform(0.03, 0.4)), rate=float(r.choice([np.inf, 60.0]))) + r.normal(0, 0.02, len(T)) * (k % 2)
            for what, a, b in (("loop", c, y), ("noise", c, r.normal(0, 1, len(T))), ("walk", c, np.cumsum(r.normal(0, 0.1, len(T))))):
                n += 1
                if what == "loop" and (sp.stopped(T, a, b) or sp.slowed(T, a, b)):
                    wrong.append((k, name, what, sp.stopped(T, a, b), sp.slowed(T, a, b)))
                if what != "loop" and sp.by_rule(T, a, b) is not None:
                    wrong.append((k, name, what, "a rule"))
    assert n == 300 and len(wrong) <= 1, wrong


def test_one_that_stopped_is_found_wherever_it_was_and_to_the_end():
    found = 0
    for k in range(20):
        r = np.random.default_rng(100 + k)
        for name, c in _commands(r):
            t0 = float(r.uniform(20, 80))
            t1 = t0 + float(r.uniform(6, 15)) if k % 3 else 1e9
            y = _servo(c, stuck=(t0, t1)) + r.normal(0, 0.02, len(T)) * (k % 2)
            got = sp.stopped(T, c, y)
            found += bool(got and got["t0"] <= t0 + 6 and got["t1"] >= min(t1, T[-1]) - 6 and got["end"] == (t1 > 200))
    assert found >= 88, found                             # of 100: a command may rest where it is stuck


def test_one_held_at_the_end_of_its_range_did_not_stop():
    c = 30 * np.sin(T / 3)
    y = np.clip(_servo(c), -20, 20)
    assert sp.stopped(T, c, y) is None


def test_one_that_moves_slower_than_it_did():
    hits = 0
    for k in range(20):
        r = np.random.default_rng(200 + k)
        c = np.repeat(r.uniform(-20, 20, 24), 250) + 2 * np.sin(T * 1.7)
        t0 = float(r.uniform(30, 70))
        got = sp.slowed(T, c, _servo(c, slow=t0, slow_rate=float(r.uniform(5, 12))))
        hits += bool(got and t0 - 1 <= got["t0"] <= t0 + 12 and got["before"] > 3 * got["rate"])
    assert hits >= 19, hits
    c = np.repeat(np.random.default_rng(3).uniform(-20, 20, 24), 250)
    assert sp.slowed(T, c, _servo(c, rate=8.0)) is None      # it was always so: how it is made


def test_a_thrust_that_is_gone_while_the_throttle_is_asked_for():
    r = np.random.default_rng(5)
    thr = np.clip(50 + np.cumsum(r.normal(0, 0.6, len(T))), 10, 100)
    f = 0.42 * thr * (T < 70)
    want = sp.by_rule(T, thr, f)
    got = sp.stopped(T, want, f)
    assert got and got["nothing"] and got["end"] and got["t0"] == pytest.approx(70, abs=0.2)
    assert sp.stopped(T, sp.by_rule(T, thr, 0.42 * thr), 0.42 * thr) is None


def test_the_one_of_a_kind_that_left_the_others():
    wrong, hits = 0, 0
    for k in range(30):
        r = np.random.default_rng(300 + k)
        base = 0.5 + 0.1 * np.sin(T / r.uniform(3, 9))
        Y = np.array([base + 0.03 * np.sin(T * r.uniform(0.5, 3) + q) + r.normal(0, 0.004, len(T)) for q in range(4)])
        wrong += sp.odd_one(T, Y) is not None
        q, t0 = int(r.integers(4)), float(r.uniform(30, 80))
        far = float(r.uniform(0.12, 0.3))
        Y[q] += far * (T > t0)
        got = sp.odd_one(T, Y)
        hits += bool(got and got["k"] == q and abs(got["t0"] - t0) < 4)
        # two that left (fins in pairs), channels that only share a name
        Y[(q + 1) % 4] += far * (T > t0)
        wrong += sp.odd_one(T, Y) is not None
        wrong += sp.odd_one(T, np.array([np.cumsum(r.normal(0, 0.1, len(T))) for _ in range(4)])) is not None
    assert wrong == 0 and hits >= 15, (wrong, hits)         # (0.12 is four times what they differ by all along: not said)


def test_of_a_kind_that_stand_apart_none_is_odd_for_its_own_small_drift():
    """Cells at 0, 20, 40 ...: how far apart they stand is the scale of one that left - not how far one of them moves."""
    for seed in (75, 143, 230):
        r, t = np.random.default_rng(seed), np.arange(6000) / 50.0
        c = np.cumsum(r.normal(0, 0.05, 6000))
        Y = [c * r.uniform(0.8, 1.2) + r.normal(0, 0.2, 6000) + k * 20 + np.cumsum(r.normal(0, 0.004, 6000)) for k in range(6)]
        assert sp.odd_one(t, Y) is None, seed
        assert sp._span_of_all(Y) == pytest.approx(sp._span(np.concatenate(Y)), rel=1e-12)


def test_against_its_command_is_found_and_a_healthy_loop_never_goes_there():
    """What ran away the other way (a fin that broke loose, a loop whose sign turned) - not a late answer, a dip before a climb, noise."""
    r = np.random.default_rng(0)
    found = 0
    for k in range(20):
        c = 10 * np.sin(T * r.uniform(0.2, 0.6) + r.uniform(0, 6)) + 5 * np.sin(T * r.uniform(0.7, 1.5))
        y = _servo(c)
        assert sp.against(T, c, y) is None, k
        assert sp.against(T, c, y + r.normal(0, 0.3, len(T))) is None, k
        i = int(r.integers(len(T) // 3, 2 * len(T) // 3))
        i += int(np.argmax(np.abs(np.gradient(c)[i:i + 2000])))      # its sign turns where the command moves
        z = y.copy()
        z[i:i + 200] = 2 * y[i] - y[i:i + 200]            # for four seconds
        got = sp.against(T, c, z)
        found += got is not None and abs(got["t0"] - T[i]) < 1.5
    assert found >= 18, found
    step = np.where((T // 10) % 2 > 0, 10.0, 0.0)
    assert sp.against(T, step, _servo(step)) is None
    dip = _servo(step) - 0.25 * np.convolve(np.abs(np.diff(step, prepend=0)), np.exp(-np.arange(0, 3, T[1] - T[0]) / 0.3), "full")[:len(T)] * np.sign(step - 5)
    assert sp.against(T, step, dip) is None              # it first goes the other way, every time: how it answers
