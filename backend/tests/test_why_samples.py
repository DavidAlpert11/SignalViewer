"""An order needs more than two samples of the slower signal between the two bands (why_times_result.md, *The fourth mend*): the known answers, written there before the change,
and what else the second trial of the picture found."""
import numpy as np
import pytest

from svcore import jump_here as H
from svcore import jumps as J
from test_why_times import T, ask, stands, told_by_the_command_line

N = np.arange(len(T))


def band(lo, hi, kind="ramp"):
    return J.Jump(hi, lo, hi, kind, 1, 0, 1, .3 if kind == "ramp" else 0, "sample")


def asked(sig, a, b, at=None, states=()):
    """Signals each with its own times."""
    f = {n: J.find(t, y, n in states, max(1.0, (b - a) / 2)) for n, (t, y) in sig.items()}
    return H.answer(H.Asked("S", a, b, at), "S", f.pop("S"), f, {n: n for n in f}, {n: 0 for n in sig}, [])


@pytest.mark.parametrize("apart, soft, steps", ((.5, "cannotTell", "cannotTell"), (1, "cannotTell", "before"), (1.5, "cannotTell", "before"), (2, "cannotTell", "before"), (2.1, "before", "before")))
def test_it_is_asked_in_samples_of_the_slower(apart, soft, steps):
    """(2 and 250 Hz: 0.5 s are 125 samples of the one and one of the other)"""
    for kind, want in (("ramp", soft), ("step", steps)):
        fast, slow = band(60, 60.004, "step"), band(60.004 + apart * .5, 60.504 + apart * .5, kind)
        assert H.order(fast, slow, .004, .5)[0] == want and H.order(slow, fast, .5, .004)[0] == {"before": "after"}.get(want, want)
        assert H.seen(fast, slow, .004, .5) == "before"                    # (first seen, all the same: that is counted over the jumps)
        assert H.order(fast, slow, .004, .5)[1] == ("" if want == "before" else "near")


def test_one_moment_at_two_rates_is_no_order():
    fast, slow = np.arange(0, 120, .004), np.arange(0, 120, .5)
    for late in (0, .004, .3):                                             # (the load, and the heat it makes, seen at its next sample or the one after it)
        for rise in (0, 3):
            heat = 50 * (slow >= 60.1 + late) if not rise else 50 * np.clip((slow - 60.1 - late) / rise, 0, 1) ** 2
            g, x = stands(asked({"S": (slow, heat), "P": (fast, 10.0 * (fast >= 60.1))}, 59, 62))["P"]
            assert g in ("with", "cannotTell"), (late, rise, x["change"])
    g, _x = stands(asked({"S": (slow, 50.0 * (slow >= 60.1)), "P": (fast, 10.0 * (fast >= 59.2))}, 59, 62))["P"]
    assert g == "before"


@pytest.mark.parametrize("early", (0, 1, 2))
def test_a_soft_start_beside_a_step_is_no_order_within_two_samples(early):
    soft = np.round(40 * np.clip((T - 60) / 2, 0, 1) ** 2, 1)               # (to a last digit: its first sample or two are not seen)
    r = ask({"S": soft, "P": 5.0 * (N >= 600 - early)}, 59, 62)
    assert stands(r)["P"][0] in ("with", "cannotTell")
    assert stands(ask({"S": soft, "P": 5.0 * (N >= 590)}, 59, 62))["P"][0] == "before"


def three(ks, size=5.0):
    return sum(size * ((N >= k) & (N < k + 30)) for k in ks)


def test_first_seen_before_each_of_three_is_counted_where_it_is_no_order():
    """Strength is no order: one sample and a little before the band of a soft start, three times of three."""
    soft = sum(40 * np.clip((T - .1 * k) / 1, 0, 1) ** 2 * (N < k + 60) for k in (200, 600, 1000))
    r = ask({"S": np.round(soft, 2), "P": three((197, 597, 997))}, 59.5, 61)
    g, x = stands(r)["P"]
    c = x["count"]
    assert g == "cannotTell" and x["why"] == "near" and c["k"] == c["n"] == 3 and c["more"] and c["close"] == 3
    assert r["short"]["said"] == "moreUntold"
    # with room between them: an order, and none of the three is close
    x = stands(ask({"S": np.round(soft, 2), "P": three((192, 592, 992))}, 59.5, 61))["P"]
    assert x[0] == "before" and x[1]["count"]["close"] == 0 and x[1]["count"]["k"] == 3


def test_the_words_never_say_before_of_what_was_only_seen_first(tmp_path, capsys):
    soft = sum(40 * np.clip((T - .1 * k) / 1, 0, 1) ** 2 * (N < k + 60) for k in (200, 600, 1000))
    code, out = told_by_the_command_line(tmp_path, capsys, {"S": np.round(soft, 2), "P": three((197, 597, 997))}, 59.5, 61)
    assert code == 0 and "P was seen first at 3 of 3 jumps like this, more often than chance; here which came first cannot be told." in out
    assert "too near to order" in out and "moved before" not in out.lower()


def test_two_lines_beside_each_other_are_in_order_by_the_same_rule():
    """(two that came before the jump, their own bands a sample apart)"""
    r = ask({"S": 9.0 * (N >= 600), "A": 5 * np.clip((T - 58) / .5, 0, 1), "B": 5 * np.clip((T - 58.3) / .5, 0, 1), "C": 5.0 * (N >= 590)}, 59, 62, 60)
    x = {n: c for n, (g, c) in stands(r).items() if g == "before"}
    assert set(x) == {"A", "B", "C"} and x["A"]["together"] == ["B"] and x["B"]["together"] == ["A"] and x["C"]["together"] == []


def test_a_later_part_of_a_climb_pointed_at_is_the_climb_from_where_it_began():
    """(question 74: a staircase that climbs by 800, 800, 1600 and 800, and *there is no jump here* at its middle)"""
    # (times written to 0.1 s, two or three samples with one time, as in that recording: an even climb looks like stairs)
    written = [47, 47, 47.1, 47.1, 47.2, 47.2, 47.2, 47.3, 47.4, 47.4, 47.4, 47.5, 47.6, 47.6, 47.7, 47.7, 47.8, 47.8, 47.8, 47.9, 48, 48]
    t = np.concatenate([np.round(np.arange(0, 47, .059), 1), written, np.round(np.arange(48.1, 90, .059), 1)])
    y = 1500 + 4000.0 * np.clip(t - 47, 0, 1)
    r = asked({"S": (t, y)}, 47.45, 47.85, 47.65)
    assert r["jump"]["lo"] == pytest.approx(47, abs=.05) and r["jump"]["size"] < 2000
    # (past the end of the part that is told; on the way of one long rise it is pointed partway along it)
    assert r["looked"]["goesOn"] and not asked({"S": (t, 40 * np.clip((t - 50) / 8, 0, 1))}, 54, 55, 54.5)["looked"]["goesOn"]
    assert asked({"S": (t, y)}, 50.5, 51, 50.7)["jump"] is None


def test_no_other_moved_is_said_only_where_none_did():
    """(questions 28 and 36: one half way up a long climb that began before; the command inside the jump's own wide band)"""
    step = 9.0 * (N >= 600)
    climbs = 40 * np.clip((T - 50) / 40, 0, 1)
    r = ask({"S": step, "up": climbs, "still": np.round(.01 * np.sin(T), 1) + 3, "noisy": np.random.default_rng(1).normal(0, 1, len(T))}, 58, 62, 60)
    assert r["short"]["said"] == "moving" and [x["name"] for x in r["moving"]] == ["up"] and r["still"] == 2
    r = ask({"S": step, "noisy": np.random.default_rng(1).normal(0, 1, len(T))}, 58, 62, 60)
    assert r["short"]["said"] == "nothing" and r["moving"] == [] and r["still"] == 1


@pytest.mark.parametrize("slower, want", ((1, "before"), (20, "cannotTell")))
def test_it_is_asked_in_the_samples_there_and_not_in_the_usual_ones(slower, want):
    """(a recorder that slows down 20 s before: a second between the two is one of its samples there, and ten of its usual ones)"""
    t = np.concatenate([np.arange(0, 40, .1), np.arange(40, 120, .1 * slower)])
    for one, other in (("S", "P"), ("P", "S")):
        late = np.round(40 * np.clip((t - 60) / 20, 0, 1), 3)
        f = {n: J.find(x, y) for n, x, y in ((one, t, late), (other, np.arange(0, 120, .01), 5.0 * (np.arange(0, 120, .01) >= 57)))}
        band_, step = (next(x for x in map(f[n].fit, range(len(f[n]))) if x) for n in (one, other))
        assert H.order_of(f[other], step, f[one], band_)[0] == want
        assert H.seen(step, band_, .01, f[one].step) == "before"           # (first seen: what is counted stays as it was)


def test_a_climb_written_in_bursts_may_have_begun_in_any_pause_before():
    """(each pause hides a part of it, and each part looks like a step of its own)"""
    t = (np.arange(0, 120, .25)[:, None] + .005 * np.arange(3)).ravel()
    y = 10 * np.clip((t - 60.1) / 1.5, 0, 1) ** 3 + np.random.default_rng(2).normal(0, .2, len(t))
    f = J.find(t, y, False, 3)
    told = [x for x in map(f.fit, range(len(f))) if x and x.why == "gap"]
    assert told and all(x.lo <= 61 for x in told) and any(x.hi - x.lo > .4 for x in told)
    # and one hole in an even recording leaves the band as it was
    t = np.concatenate([np.arange(0, 60, .1), np.arange(63, 120, .1)])
    g = J.find(t, 5.0 * (t > 61))
    x = next(x for x in map(g.fit, range(len(g))) if x)
    assert (x.lo, x.hi) == (pytest.approx(59.9), pytest.approx(63))


def test_strength_of_what_was_only_seen_first_says_so_and_nothing_is_said_of_one_that_could_not_be_read():
    soft = sum(40 * np.clip((T - .1 * k) / 1, 0, 1) ** 2 * (N < k + 60) for k in (200, 600, 1000))
    r = ask({"S": np.round(soft, 2), "P": three((197, 592, 997))}, 59.5, 61)
    assert r["short"]["said"] == "moreSeen" and stands(r)["P"][0] == "before" and stands(r)["P"][1]["count"]["close"] == 2
    assert ask({"S": np.round(soft, 2), "P": three((192, 592, 992))}, 59.5, 61)["short"]["said"] == "more"

    class Src:
        made = remade = None
        d = {"r/S": 9.0 * (N >= 600), "r/up": 40 * np.clip((T - 50) / 40, 0, 1)}
        signals = staticmethod(lambda r: ["S", "up", "bad"])
        signal = staticmethod(lambda i: (T, Src.d[i]))
        unit = staticmethod(lambda i: "")
        discrete = staticmethod(lambda i: False)
        clock_of = staticmethod(lambda i: 0)
    r = H.why_here(Src(), H.Asked("r/S", 58, 62, 60, runs=["r"]))
    assert r["noData"] == ["bad"] and [x["name"] for x in r["moving"]] == ["up"] and r["short"]["said"] == "alone"
