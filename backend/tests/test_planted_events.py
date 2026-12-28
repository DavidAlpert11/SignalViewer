"""WCH-1: events planted in made-up recordings, and what *What changed* and *Where they parted* say of them (the cases of
docs/dev/sketches/v165/planted_events.py: today's code named a swing that never changed first, and missed four of the events)."""
import json
import re

import numpy as np
import pandas as pd
import pytest

from signalviewer.cli import main
from svcore import firstchange as fc

T = np.arange(0, 60, .01)
A, B = 29.5, 33.0


def planted():
    r = np.random.default_rng(3)
    n = lambda s: s * r.normal(size=len(T))                                                       # noqa: E731
    on = lambda s: T >= s                                                                         # noqa: E731
    slow = np.arange(len(T)) % 100 == 0
    return pd.DataFrame({
        "Time": T, "vibration": n(.1) + on(30.0) * .6 * np.sin(16 * np.pi * T), "small_shake": n(.1) + on(30.0) * .25 * np.sin(16 * np.pi * T),
        "climb": 2 * T + n(.1), "climb_faster": 2 * T + np.maximum(T - 30.2, 0) * 3 + n(.1), "swing": 5 * np.sin(.35 * T) + n(.1),
        "step": n(.1) + on(30.5) * 2.0, "frozen": np.where(on(30.3), 5.0, 5 + n(.1) + .5 * np.sin(3 * T)),
        "slow_step": np.where(slow, n(.1) + on(30.1) * 2.0, np.nan)})


def ask(t, y, a=A, b=B):
    return fc.first_change(t, y, a, b, fc.reach_back(t, fc.fit_baseline(fc.default_baseline(a, b), a, t[0])))


WANT = {"vibration": ("scatter", 30.0, True), "small_shake": ("scatter", 30.0, True), "climb_faster": ("slope", 30.2, True), "step": ("level", 30.5, True),
        "frozen": ("frozen", 30.3, False), "slow_step": ("level", 31.0, True)}


def test_what_changed_finds_the_planted_events_and_only_them():
    d = planted()
    got = {}
    for c in d.columns[1:]:
        ok = d[c].notna()
        got[c] = ask(T[ok], d[c][ok].to_numpy())
    assert {c for c, x in got.items() if x["status"] == "changed"} == set(WANT), {c: x["status"] for c, x in got.items()}
    for c, (kind, t, up) in WANT.items():
        assert (got[c]["kind"], got[c]["up"]) == (kind, up) and got[c]["t"] == pytest.approx(t, abs=.06), (c, got[c])
    assert got["small_shake"]["times"] == pytest.approx(2.1, abs=.2) and got["climb_faster"]["slopes"] == pytest.approx([2, 5], abs=.1)
    assert got["frozen"]["seconds"] == pytest.approx(2.7, abs=.02)


def test_too_few_samples_to_know_what_is_usual_cannot_be_told():
    """A 1 Hz signal was judged on four samples: "30 s, down, 359 x its noise" for a step up at 30.1. Its baseline reaches back
    now; where the recording has none to reach to, it cannot be told."""
    t = np.arange(24.0, 60.0)
    y = np.random.default_rng(3).normal(0, .1, len(t)) + 2 * (t >= 31)
    x = ask(t, y)
    assert x["status"] == "unsure" and x["why"] == "few" and "strength" not in x


@pytest.mark.parametrize("kind", ("noise", "sine", "sines", "square", "climb", "breathing"))
def test_a_motion_that_only_goes_on_is_no_change(kind):
    """At any moment of a recording in which nothing changes: (almost) never "changed" - a square wave always was."""
    wrong = 0
    for s in range(30):
        r = np.random.default_rng([s, len(kind)])
        t = np.arange(0, 120, .02)
        n = r.normal(size=len(t))
        w, f = r.uniform(.3, 2), r.uniform(0, 6)
        y = {"noise": n, "sine": 5 * np.sin(w * t + f) + .1 * n, "sines": 3 * np.sin(.7 * t + f) + np.sin(3.1 * w * t) + .1 * n, "square": 5 * (np.sin(w * t + f) > 0) + .1 * n,
             "climb": w * t + .2 * n, "breathing": (1 + .5 * np.sin(.7 * t)) * n}[kind]
        a = r.uniform(45, 90)
        wrong += ask(t, y, a, a + r.uniform(1, 8))["status"] == "changed"
    assert wrong <= 2, wrong


@pytest.mark.parametrize("event,kinds", (("step", {"cycle", "level"}), ("frozen", {"frozen"}), ("shake", {"scatter"})))
def test_an_event_in_a_regular_motion_is_found_at_its_moment(event, kinds):
    """A step of a third of a swing was lost in the swing."""
    for s in range(12):
        r = np.random.default_rng(s)
        t = np.arange(0, 120, .02)
        y = 5 * np.sin(r.uniform(.3, 1.5) * t + r.uniform(0, 6)) + .1 * r.normal(size=len(t))
        a, L = r.uniform(50, 90), r.uniform(3, 8)
        c = a + .3 * L
        i = np.searchsorted(t, c)
        y = {"step": y + 4 * (t >= c), "frozen": np.where(t >= c, y[i], y), "shake": y + (t >= c) * .5 * r.normal(size=len(t))}[event]
        x = ask(t, y, a, a + L)
        assert x["status"] == "changed" and x["kind"] in kinds and abs(x["t"] - c) < .3, (s, c, x)


@pytest.mark.parametrize("period", (6, 10, 20))
def test_a_slow_swing_under_more_noise_goes_on_too(period):
    """Two seconds of a 20 s swing with noise of a tenth of it say little: up to 24 of 40 such windows were "changed", and a step was dated a second early."""
    wrong = found = 0
    for s in range(20):
        r = np.random.default_rng([s, period])
        t = np.arange(0, 200, .02)
        y, a = np.sin(2 * np.pi * t / period + r.uniform(0, 6)) + r.choice([.05, .1]) * r.normal(size=len(t)), r.uniform(100, 150)
        wrong += ask(t, y, a, a + 2)["status"] == "changed"
        x = ask(t, y + .8 * (t >= a + 1), a, a + 2)
        found += x["status"] == "changed" and abs(x["t"] - a - 1) < .3
    assert wrong <= 1 and found >= 16, (wrong, found)


@pytest.mark.parametrize("size", (0, .05))
def test_a_step_inside_the_baseline_is_not_the_first_change(size):
    """A valve that opened at 10 s, cursors at 24 - 36: the usual level was read from 0 - 12 s, and the valve was "first, at 12 s"."""
    t = np.arange(0, 60, .05)
    n = size * np.random.default_rng(2).normal(size=len(t))
    valve = 5.0 * (t >= 10) + n
    x = fc.first_change(t, valve, 24, 36, (0, 12))
    assert x["status"] in ("same", "nodata"), x
    x = fc.first_change(t, valve - 5.0 * (t >= 30), 24, 36, (0, 12))
    assert x["status"] == "changed" and abs(x["t"] - 30) < .11, x


def test_no_noise_no_times_its_noise():
    x = fc.first_change(T, 1.0 * (T >= 30), A, B, (22.5, 26.0))
    assert x["status"] == "changed" and x["of"] == "steps"


# ------------------------------------------------------------------ the command, and the order
def runs(seed, on, noise):
    r = np.random.default_rng(seed)
    n = lambda s: s * noise * r.normal(size=len(T))                                               # noqa: E731
    slow = np.arange(len(T)) % 100 == 0
    return pd.DataFrame({
        "Time": T, "cause": np.sin(.5 * T) + n(.05) + on * (T >= 20) * .5, "effect": np.sin(.7 * T) + n(.05) + on * np.maximum(1 - np.exp(-(T - 20.4)), 0) * (T >= 20.4),
        "never": np.cos(.6 * T) + n(.05), "vib": n(.1) + on * (T >= 20.2) * .12 * np.sin(50 * T), "slow": np.where(slow, n(.05) + on * (T >= 19.5) * 1.0, np.nan)})


def cli(capsys, *args):
    capsys.readouterr()
    main([*args])
    return capsys.readouterr().out


def test_the_command_says_what_changed_in_words(tmp_path, capsys):
    f = str(tmp_path / "wc.csv")
    planted().to_csv(f, index=False)
    said = cli(capsys, "changed", f, "--from", str(A), "--to", str(B))
    for words in ("small_shake +30.* shakes more", "climb_faster .*climbs faster", "frozen +30.3 s .*froze .*still for 2.7 s", r"The same \(2\): climb, swing"):
        assert re.search(words, said), (words, said)
    items = json.loads(cli(capsys, "changed", f, "--from", str(A), "--to", str(B), "--json"))["investigation"]["items"]
    assert {x["name"]: x.get("kind") for x in items if x["status"] == "changed"} == {c: k for c, (k, _, _) in WANT.items()}


@pytest.mark.parametrize("noise", (1, 0))
def test_the_order_is_told_and_nothing_is_counted_in_a_noise_that_is_not_there(tmp_path, capsys, noise):
    a, b = (str(tmp_path / x) for x in ("A.csv", "B.csv"))
    runs(1, 0, noise).to_csv(a, index=False)
    runs(2, 1, noise).to_csv(b, index=False)
    said = cli(capsys, "parted", a, b)
    assert re.search(r"^cause came first: ", said, re.M) and re.search(r"slow is known only to between .* it may have been earlier", said), said
    assert re.search(r"Followed by effect", said) and "came first, together" not in said
    assert "e+" not in said and not re.search(r"\d{6,} (%|times)", said), said                    # 3e16 % of A's range, 1e15 times its noise
