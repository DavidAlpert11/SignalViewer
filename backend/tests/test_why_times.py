"""When did it begin: no order where the data has none (docs/dev/reviews/2_0/why_times_adi.md). One test for each cause that was found, on the smallest signals that show
it, and the ten worlds themselves on a few seeds of tuning (the judge, with its limits, is tools/accuracy_why.py)."""
import os
import sys

import numpy as np
import pytest

from svcore import jump_here as H
from svcore import jumps as J

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))
import accuracy_why_times as W  # noqa: E402

DT = .1
T = np.arange(1200) * DT
K = 600                                                                   # the sample at which it happens: 60 s


def ask(sig, a, b, at=None, states=()):
    found = {n: J.find(T, y, n in states, max(1.0, (b - a) / 2)) for n, y in sig.items()}
    s = found.pop("S")
    return H.answer(H.Asked("S", a, b, at), "S", s, found, {n: n for n in found}, {n: 0 for n in sig}, [])


def stands(r):
    return {x["name"]: (g, x) for g in H.GROUPS for x in r[g]}


def fit_at(y, k=K):
    """The jump seen nearest to sample k."""
    f = J.find(T, y)
    return f.fit(min((q for q in range(len(f)) if f.fit(q)), key=lambda q: abs(f.fit(q).t - T[k])))


def after(k=K):
    return np.maximum(np.arange(len(T)) - k, 0)


def test_one_sample_apart_is_with_and_that_it_was_seen_earlier_is_said():
    n = np.arange(len(T))
    for early, want, said in ((1, "with", True), (0, "with", False), (2, "before", False)):
        g, x = stands(ask({"S": 7.0 * (n >= K), "P": 10.0 * (n >= K - early)}, 59, 61))["P"]
        assert (g, x["earlier"]) == (want, said), early
    g, x = stands(ask({"S": 7.0 * (n >= K), "P": 10.0 * (n >= K + 1)}, 59, 61))["P"]
    assert g == "with" and not x["earlier"]


@pytest.mark.parametrize("between, want", ((0, "cannotTell"), (.5, "cannotTell"), (1, "cannotTell"), (2, "cannotTell"), (2.1, "before"), (3, "before")))
def test_two_samples_between_two_bands_are_no_order(between, want):
    """(every false order of the second trial lay there; an entry of an event log has its own time, and the other has not: it is asked for the same)"""
    lo = 60 + between * DT
    a, b = (J.Jump(t, lo_, hi, "ramp", 1, 0, 1, .3, "noise") for t, lo_, hi in ((59.9, 59.6, 60.0), (lo + .1, lo, lo + .4)))
    assert H.order(a, b, DT, DT)[0] == want and H.order(b, a, DT, DT)[0] == {"before": "after"}.get(want, want)
    for away, told in ((1, "cannotTell"), (2.1, "before")):
        at = lo - away * DT
        assert H.order(J.Jump(at, at, at, "state", 1, 0, 1, 0, "sample"), b, 0, DT)[0] == told


@pytest.mark.parametrize("at, want", ((59.95, "cannotTell"), (59.85, "cannotTell"), (59.65, "before")))
def test_two_that_stood_exactly_still_and_stepped_need_one_sample_of_the_slower(at, want):
    """(recorded at different moments: each band is the time between two samples)"""
    other = np.arange(0, 120, .25)                                         # (its samples are at 59.75, 60.00, 60.25)
    f = {n: J.find(t, 5.0 * (t >= x)) for n, t, x in (("P", T, at), ("S", other, 60.1))}
    r = H.answer(H.Asked("S", 59, 61, 60), "S", f["S"], {"P": f["P"]}, {"P": "P"}, {"S": 0, "P": 0}, [])
    assert r["jump"]["lo"] == pytest.approx(60) and stands(r)["P"][0] == want and stands(r)["P"][1]["why"] == ("near" if want == "cannotTell" else "")


def test_one_sample_before_each_of_three_is_counted_and_is_more_than_chance():
    n = np.arange(len(T))
    def up(ks):
        return sum(5.0 * ((n >= k) & (n < k + 30)) for k in ks)
    r = ask({"S": up((200, 600, 1000)), "P": up((199, 599, 999))}, 59.5, 60.5)
    x = stands(r)["P"][1]
    assert x["group"] == "with" and x["count"]["k"] == x["count"]["n"] == 3 and x["count"]["more"]


def test_what_follows_a_leap_is_not_its_way_back():
    """(imu.acc_z: -9.78, then -55.95 for one sample, -9.21, -9.23: the 0.02 that came after was told as 46.7)"""
    y = np.where(after() > 0, -9.2 - .02 * np.minimum(after(), 20), -9.78)
    y[K] = -55.95
    f = J.find(T, y)
    told = [x for x in map(f.fit, range(len(f))) if x]
    assert [x.kind for x in told if abs(x.size) > 1] == ["spike"]
    r = ask({"S": y, "P": 15.0 * (np.arange(len(T)) >= K)}, 59.6, 60.7, at=60.1)
    assert r["jump"]["kind"] == "spike" and r["jump"]["t"] == pytest.approx(60) and stands(r)["P"][0] == "with"


def test_a_leap_that_comes_at_every_command_is_no_noise():
    y = .589 + np.zeros(len(T))
    for k in range(100, 1200, 100):
        y[k] += .084
    f = J.find(T, y)
    assert sum(bool(f.fit(q)) for q in range(len(f))) == 11


def test_the_way_back_of_a_kick_that_was_held_a_moment_is_told_with_the_kick():
    """(an actuator at its end for a few samples, and then back and over: everything that moved with it seemed to come before)"""
    a = after() - 5
    y = np.where(np.arange(len(T)) < K, 0, np.where(a < 0, -60, -60 + 95 * (1 - np.exp(-np.maximum(a, 0) / 4))))
    r = ask({"S": y, "P": 10.0 * (np.arange(len(T)) >= K)}, 59.5, 61, at=60.6)
    assert r["jump"]["t"] == pytest.approx(60) and stands(r)["P"][0] == "with"


def test_a_signal_that_still_settles_leaves_in_the_sample_it_leaves():
    """(nav.q: the best start was 6.00 and its own band 5.86 .. 5.88)"""
    u = np.where((np.arange(len(T)) >= K - 80) & (np.arange(len(T)) < K), 5.0, 0)
    y = np.round(W.lag(u, .07), 6)
    x = fit_at(y)
    assert x.lo <= T[K] <= x.hi and x.hi - x.lo <= 3.1 * DT
    assert not W.outside_its_own(T, y, 59, 61)


def test_a_slow_error_is_not_the_beginning():
    """(ins.vel.d is 6dof.vel.d with an error that wanders: 8.1 .. 11.0, and truly 12.9)"""
    x = 10 * W.soft(T, 60, 0, 1.5)
    e = .4 * np.sin(2 * np.pi * T / 11 + 1) + np.random.default_rng(3).normal(0, .03, len(T))
    for y in (x, x + e):
        f = fit_at(np.round(y, 3))
        assert f.lo <= 60 <= f.hi, (f.lo, f.t, f.hi)
    assert stands(ask({"S": np.round(x, 3), "P": np.round(x + e, 3)}, 59.5, 60.6))["P"][0] in ("with", "cannotTell")


@pytest.mark.parametrize("power", (1, 2, 3, 0))
def test_a_soft_start_in_noise_stays_in_its_band(power):
    """(the line through it begins later than it did: 2 of 5 bands left it out)"""
    out = 0
    for seed in range(30):
        y = 10 * W.soft(T, 60, power, 1.6) + np.random.default_rng(seed).normal(0, .3, len(T))
        x = fit_at(y)
        out += not x.lo - 1e-9 <= 60 <= x.hi + 1e-9
    assert out <= 1


def test_what_begins_under_its_last_digit_began_earlier_than_it_is_seen():
    """(the cosine of a pitch, written to 1e-6: it was ordered after the limiter that moved later)"""
    y = np.round(.97 - .001 * np.minimum(after() * DT / 2, 1) ** 4, 6)
    x = fit_at(y)
    assert x.lo <= 60 < x.hi


def test_the_axes_of_a_burst_have_no_order():
    r = np.random.default_rng(5)
    more = 1 + 11 * ((np.arange(len(T)) >= K) & (np.arange(len(T)) < K + 50))
    y = {n: r.normal(0, 1, len(T)) * more for n in "SPQ"}
    top = float(T[K + int(np.argmax(np.abs(y["S"][K:K + 50])))])
    got = ask(y, top - .4, top + .4, at=top)
    assert not got["before"] and not got["after"]


@pytest.mark.parametrize("q", (.5, .25, .1))
def test_the_tick_of_a_coarse_last_digit_is_no_value_that_is_set(q):
    creeps = np.round(np.arange(len(T)) / 130 + .4) * q + 20
    tick = int(np.flatnonzero(np.diff(creeps))[4]) + 1
    r = ask({"S": 2.0 * (np.arange(len(T)) >= tick + 3), "P": creeps}, T[tick] - .5, T[tick] + 1, states=("S",))
    assert r["jump"] and "P" not in stands(r)
    # ... and a value that is set in steps of ten is one
    r = ask({"S": 2.0 * (np.arange(len(T)) >= tick + 3), "P": np.round(np.arange(len(T)) / 130 + .4) * 10}, T[tick] - .5, T[tick] + 1, states=("S",))
    assert "P" in stands(r)


def test_what_begins_with_the_recording_has_no_beginning_to_order_by():
    p, s = 10 * W.soft(T, .1, 1, 4), 10 * W.soft(T, .1, 3, 4)
    for a, b in ((s, p), (p, s)):
        r = ask({"S": a, "P": b}, 1.5, 3.5, at=2.5)
        assert not r["before"] and not r["after"]


def test_a_rise_is_pointed_at_anywhere_along_it():
    y = 100 * np.clip((T - 40) / 30, 0, 1)
    p = 5.0 * (T >= 39)
    r = ask({"S": y, "P": p, "Late": 5.0 * (T >= 54.5)}, 54, 56, at=55)
    assert r["jump"]["t"] == pytest.approx(40, abs=.2) and r["looked"]["ago"] == pytest.approx(14, abs=.2)
    # the list ends where the jump surely had begun, and looks back from there: what moved under the pointer is no answer to why it began
    assert r["looked"]["to"] == r["jump"]["hi"] and stands(r)["P"][0] == "before" and "Late" not in stands(r)
    # a step on the long way up is still the one that is pointed at, and between two cursors only what began there is asked about
    assert ask({"S": y + 20 * (T >= 55), "P": p}, 54, 56, at=55)["jump"]["t"] == pytest.approx(55, abs=.1)
    assert ask({"S": y, "P": p}, 54, 56)["none"] == "none"
    assert ask({"S": y, "P": p}, 79, 81, at=80)["none"] == "none"


@pytest.mark.parametrize("name", list(W.FALSE))
def test_the_worlds_on_a_few_seeds(name):
    wrong = []
    for i in range(8):
        w = W.FALSE[name](np.random.default_rng([11, i]))
        f = {n: J.find(t, y, n in w.states, max(1.0, (w.b - w.a) / 2)) for n, (t, y) in w.sig.items()}
        s = f.pop("S")
        ans = H.answer(H.Asked("S", w.a, w.b, w.pointed), "S", s, f, {n: n for n in f}, {n: 0 for n in w.sig}, [])
        wrong += W.judge(w, ans)[0]
    assert len(wrong) <= 1, wrong


# ------------------------------------------------------------------ the second mend: what the first one broke
def shaking(seed, names="SPQ", more=11, last=50):
    r = np.random.default_rng(seed)
    loud = 1 + more * ((np.arange(len(T)) >= K) & (np.arange(len(T)) < K + last))
    return {n: r.normal(0, 1, len(T)) * loud for n in names}


@pytest.mark.parametrize("size", (5.5, 8))
def test_a_level_that_stays_moved_is_no_shaking(size):
    """(a step of 5.5 times the noise round it, in a stretch 5 times louder, was answered *no jump here* in 77 of 100)"""
    n, found = np.arange(len(T)), 0
    for seed in range(20):
        y = np.random.default_rng(seed).normal(0, 1, len(T)) * np.where(abs(n - K) < 200, 5, 1) + size * 5 * (n >= K)
        r = ask({"S": y}, 59, 61, at=60)
        found += bool(r["jump"] and r["jump"]["lo"] - .2 <= 60 <= r["jump"]["hi"] + .2)
    assert found >= 19


def test_a_burst_is_told_as_one_and_from_when_to_when():
    got = ask(shaking(5), 61.6, 62.4, at=62)
    assert got["jump"] is None and got["none"] == "shakes"
    assert got["at"] == pytest.approx(60, abs=1.5) and got["until"] == pytest.approx(65, abs=1.5) and 6 < got["shakes"] < 30
    # where it does not shake, and in a course that bends with no noise of its own, there is none
    assert ask(shaking(5), 20, 21, at=20.5)["none"] == "none"
    assert J.burst(J.find(T, np.random.default_rng(1).normal(0, .01, len(T)) + 3 * np.sin(np.maximum(T - 60, 0))), 61, 63) is None


def told_by_the_command_line(tmp_path, capsys, sig, a, b):
    from signalviewer.cli import main
    path = str(tmp_path / "made.csv")
    np.savetxt(path, np.column_stack([T, *sig.values()]), fmt="%.6f", delimiter=",", header=",".join(["time", *sig]), comments="")
    code = main(["changed", path, "--from", str(a), "--to", str(b), "--about", "S"])
    return code, capsys.readouterr().out


def test_the_command_line_tells_a_burst(tmp_path, capsys):
    code, out = told_by_the_command_line(tmp_path, capsys, shaking(5), 61.6, 62.4)
    assert code == 3 and "There is no jump in S here: from about 6" in out and "times more than elsewhere" in out


def asked(make, seed):
    w = make(np.random.default_rng([12, seed]))
    f = {n: J.find(t, y, n in w.states, max(1.0, (w.b - w.a) / 2)) for n, (t, y) in w.sig.items()}
    s = f.pop("S")
    return w, H.answer(H.Asked("S", w.a, w.b, w.pointed), "S", s, f, {n: n for n in f}, {n: 0 for n in w.sig}, [])


@pytest.mark.parametrize("jumps", (1, 3))
def test_a_change_that_may_be_in_the_jumps_moment_does_not_hide_the_one_that_was_surely_before(jumps):
    """(P stepped by 10, and then moved by 8 about the jump: it was told as *cannot be told*, on no line, under *Whether anything moved before it cannot be told*)"""
    both = 0
    for seed in range(12):
        _w, got = asked(W.moved_twice(jumps), seed)
        g, x = stands(got)["P"]
        assert g == "before" and x["line"] == 1 and got["short"]["said"] != "untold", seed
        assert min([x["rel"], *(a["rel"] for a in x["also"])]) < -.1        # (its slow move may truly begin before the jump as well, and then the nearer one leads)
        both += "cannotTell" in [a["group"] for a in x["also"]]
    assert both >= 6                                                       # both are told (0.27 s before, the two are often seen as one rise)


@pytest.mark.parametrize("name", [n for n in W.MORE if "growth" in n])
def test_a_growth_with_no_clear_start_could_have_begun_before_it_is_seen(name):
    """(a third of a logistic was behind the early edge of its band, and what stepped at a tenth of it was told as before it)"""
    wrong = [(seed, bad) for seed in range(40) if (bad := W.judge(*asked(W.MORE[name][0], seed))[0])]
    assert len(wrong) <= 1, wrong


@pytest.mark.parametrize("noise", (0, .01))
def test_a_growth_of_another_form_too(noise):
    """(what is fitted is a logistic; what is seen, that it goes faster and faster, is asked of any)"""
    r, z = np.random.default_rng(2), (T - 60) / 1.5
    for y in (np.exp(-np.exp(-np.clip(z, -6, 99))), np.tanh(z) / 2 + .5, 1 / np.sqrt(1 + np.exp(-2 * np.clip(z, -99, 99)))):
        x = fit_at(np.round(100 * y + 100 * noise * r.normal(size=len(T)), 3))
        assert np.interp(x.lo, T, y) < .01


def test_a_rise_that_follows_upon_a_fall_began_where_the_fall_ended():
    """(a roll that swings back: the bottom at 206.93, in the sample in which its command turns, and the band of its way up from 207.09)"""
    n, out = np.arange(len(T)), 0
    for long, deep in ((20, 8), (6, 4), (12, 4)):
        for seed in range(60):
            y = -deep * np.clip(1 - (K - n) / long, 0, 1) + 8 * np.clip((n - K) / 30, 0, 1) ** 2 + np.random.default_rng(seed).normal(0, .25, len(T))
            out += not fit_at(y, K + 10).lo <= 60 <= fit_at(y, K + 10).hi
    assert out <= 3                                                        # (of 180; 11 before)
    # ... and one that stood in between began when it left
    y = -4.0 * (n >= K - 40) + 8 * np.clip((n - K) / 30, 0, 1) + np.random.default_rng(1).normal(0, .15, len(T))
    assert fit_at(y, K + 2).lo > 59


@pytest.mark.parametrize("power", (1, 2))
def test_an_entry_beside_a_ramp_that_sets_off_in_its_sample_is_with_it_and_beside_a_step_two_samples_are_an_order(power):
    """(a phase is written at 60.00 and the ramp that it starts has a height of 0 there: it was told as before the ramp)"""
    log = (np.array([10.0, 40, 60, 90]), np.array([1.0, 2, 3, 4]))
    def told(y, asked_of="S"):
        f = {"S": J.find(T, y), "Phase": J.find(*log, True)}
        s = f.pop(asked_of)
        r = H.answer(H.Asked(asked_of, 59.5, 61, 60), asked_of, s, f, {n: n for n in f}, {"S": 0, "Phase": 0}, [])
        return stands(r)["Phase" if asked_of == "S" else "S"]
    ramp = np.round(100 * np.clip((T - 60) / 2, 0, 1) ** power, 3)
    g, x = told(ramp)
    assert g == "with" and x["earlier"] and x["count"]["k"] == 1
    assert told(ramp, "Phase")[0] == "with" and not told(ramp, "Phase")[1]["earlier"]
    # a ramp may have set off unseen: two samples before it is no order, and five are; of a step one sample is *with*, two are an order
    for late, want in ((.2, "cannotTell"), (.5, "before")):
        assert told(np.round(100 * np.clip((T - 60 - late) / 2, 0, 1) ** power, 3))[0] == want
    for late, want in ((1, "with"), (2, "before")):
        g, x = told(7.0 * (np.arange(len(T)) >= K + late))
        assert g == want and x["earlier"] == (want == "with") and x["count"]["k"] == 1


def test_the_command_line_says_one_sample_earlier(tmp_path, capsys):
    """(and its first sentence does not say *in the same moment* and *before 3 of its 3* of one signal)"""
    n = np.arange(len(T))
    def up(ks):
        return sum(5.0 * ((n >= k) & (n < k + 30)) for k in ks)
    code, out = told_by_the_command_line(tmp_path, capsys, {"S": up((200, 600, 1000)), "P": up((199, 599, 999))}, 59.5, 60.5)
    assert code == 0 and "P moved with it, and was seen first at 3 of 3 jumps like this, more often than chance." in out
    assert "first seen one sample earlier" in next(x for x in out.splitlines() if x.strip().startswith("P "))


# ------------------------------------------------------------------ the third mend: the last before the trial
def test_what_could_not_be_ordered_is_shown_by_the_command_line_with_its_bands_and_no_order(tmp_path, capsys):
    """(a slow soft start in noise, the command that started it, and a second answer to it: the sentence, and nothing under it)"""
    soft, r = W.soft(T, 60, 2, 3), np.random.default_rng(4)
    sig = {"S": 10 * soft + r.normal(0, .2, len(T)), "Cmd": 5.0 * (np.arange(len(T)) >= K), "Other": -4 * soft + r.normal(0, .1, len(T))}
    _code, out = told_by_the_command_line(tmp_path, capsys, sig, 59, 62)
    lines = out.splitlines()
    i = lines.index("Moved about the same time; which came first cannot be told:")
    assert "Whether anything moved before it cannot be told." in lines[:i]
    assert lines[i + 1].startswith("  Cmd: ") and lines[i + 1].endswith("; a mode or a state changed") and lines[i + 2].startswith("  Other: ") and "times its usual scatter" in lines[i + 2]
    assert all(" s of it;" in x or " s before and " in x for x in lines[i + 1:i + 3])


def test_the_command_is_among_the_three_of_the_first_trials_questions():
    from test_why_here_real import opened
    for f, name, at, half, want in (("nav_fault/ref.csv", "ctrl.elevator [deg]", 6.25, .133, "ctrl.pitch_cmd [deg]"), ("nav_fault/ref.csv", "true.qw", 2.63, .133, "ctrl.pitch_cmd [deg]"),
                                    ("gnc_split/nominal_guidance.csv", "gdn.acc_y", 140.7, .8, "mode")):
        st, rid = opened(f)
        r = H.why_here(st._source(), H.Asked(f"{rid}/{name}", at - half, at + half, at, runs=[rid]))
        assert r["short"]["said"] == "untold" and want in [x["name"] for x in r["cannotTell"] if x["lead"]], name


def moves(*steps, rise=0.0):
    """Steps (the sample, how much) and then, from K on, a soft rise of 10."""
    n = np.arange(len(T))
    return sum((size * (n >= k) for k, size in steps), np.zeros(len(T))) + (10 * W.soft(T, 60, 0, rise) if rise else 10.0 * (n >= K))


@pytest.mark.parametrize("small, leads", ((6, "cannotTell"), (-6, "cannotTell"), (-8, "before"), (-9, "before")))
def test_a_clearly_larger_move_in_the_jumps_moment_leads_and_the_small_one_before_is_said_beside_it(small, leads):
    """(it was told by the small one, *3.4 s before*, and the far larger one stood behind *it also moved*. 1.5 times is clearly; 1.1 and 1.25 are not: then what was surely before leads)"""
    r = np.random.default_rng(6)
    ans = ask({"S": moves(rise=1.5) + r.normal(0, .3, len(T)), "P": moves((K - 20, small), rise=1.5) + r.normal(0, .3, len(T))}, 57, 62, at=60.5)
    g, x = stands(ans)["P"]
    assert g == leads and x["line"] == 1
    beside = [(a["group"], round(a["rel"])) for a in x["also"]]
    assert beside == ([("before", -2)] if leads == "cannotTell" else [("cannotTell", 0)])
    # something was surely before it: the first sentence does not say that this cannot be told
    assert ans["short"]["said"] == "chance"


def test_a_step_back_that_goes_clearly_farther_is_no_way_back_of_the_step_before_it():
    """(down by 6, and up by 10 in the very sample of the jump: it was told by its step down, 0.5 s before)"""
    for small, want in ((-6, "with"), (-4, "with"), (-9, "before")):
        y = moves((K - 5, small))
        ans = ask({"S": moves() * .7, "P": y}, 59, 61, at=60)
        g, x = stands(ans)["P"]
        assert g == want, small
        if want == "with":
            assert [a["group"] for a in x["also"]] == ["before"]


@pytest.mark.parametrize("factor", (-1, 180 / np.pi, -.1))
def test_one_signal_written_twice_is_with_itself_however_little_is_known_of_when_it_began(factor):
    """(a climb rate and the same turned over: both 64.4 .. 67.6, and *which came first cannot be told*)"""
    noise = np.random.default_rng(8).normal(0, .3, (2, len(T)))
    s = np.round(moves(rise=3) + noise[0], 4)
    ans = ask({"S": s, "P": np.round(factor * s, 6), "Like": moves(rise=3) + noise[1], "Cmd": 5.0 * (np.arange(len(T)) >= K)}, 59, 62, at=61)
    got = stands(ans)
    g, x = got["P"]
    assert ans["jump"]["hi"] - ans["jump"]["lo"] > 3 * DT                  # (it is not by the narrow band)
    assert g == "with" and x["itself"] and x["rel"] == x["relLo"] == x["relHi"] == 0 and x["line"]
    # one that is measured with a noise of its own is another signal, and what cannot be ordered is shown all the same
    assert got["Like"][0] == "cannotTell" and not got["Like"][1]["itself"]
    assert ans["short"]["said"] == "untold" and got["Cmd"][1]["line"] == 1


def test_the_same_band_of_another_course_is_chance_and_stays_untold():
    f = J.find(T, np.round(moves(rise=3), 4))
    line = J.find(T, np.round(10 * W.soft(T, 60, 1, 3), 4))
    a = b = J.Jump(60.2, 59.8, 60.6, "ramp", 10, 0, 10, 3, "noise")
    assert H.twins(f, a, f, b) and not H.twins(line, a, f, b)
    # a climb of 40 s three samples later is nowhere 1 % of it off, and is no copy; half a sample later nobody can tell
    a = b = J.Jump(60.2, 59.0, 62.0, "ramp", 10, 0, 10, 40, "noise")
    first, late, hardly = (J.find(T, 10 * W.soft(T, 60 + d * DT, 0, 40)) for d in (0, 3, .5))
    assert not H.twins(late, a, first, b) and not H.twins(first, a, late, b) and H.twins(hardly, a, first, b)
    assert H.place(f, a, f, b) == ("with", "") and H.place(line, a, f, b)[0] == "cannotTell"


def test_one_signal_written_twice_is_counted_with_each_of_its_jumps():
    """(the count beside it says what its place says: with it, and before none)"""
    at = (150, 600, 1000)
    s = np.round(sum(10 * W.soft(T, T[k], 0, 3) - 10 * (np.arange(len(T)) >= k + 90) for k in at), 4)
    g, f = J.find(T, s), J.find(T, -s)
    f.noise = 0.0                                                          # (only of a state or of what has no noise is it tallied with how many it changed)
    mine = [q for q in range(len(g)) if g.fit(q) and g.fit(q).size > 5]
    wide = [J.Jump(x.t, x.lo - .3, x.hi + .3, x.kind, x.size, x.before, x.after, x.rise, "noise", i=x.i, j=x.j) for x in map(g.fit, mine)]
    f.fit = dict(zip(mine, wide)).get
    got = H.count(f, mine[1], wide, 1.0, (0, 120), 1, False, True, asked_of=g)
    assert len(mine) == 3 and (got["k"], got["n"], got["same"]) == (0, 3, 3)
    assert H.count(f, mine[1], wide, 1.0, (0, 120), 1, False, True)["same"] == 0              # (by their bands alone: it could not be told at any)


def test_the_command_line_says_that_it_is_the_same_turned_over(tmp_path, capsys):
    s = np.round(moves(rise=3) + np.random.default_rng(8).normal(0, .3, len(T)), 4)
    _code, out = told_by_the_command_line(tmp_path, capsys, {"S": s, "P": -s, "Cmd": 5.0 * (np.arange(len(T)) >= K)}, 59, 62)
    assert "  P: at the same moment; the same course as S: as it is, turned over or in another scale" in out and "  Cmd: " in out
