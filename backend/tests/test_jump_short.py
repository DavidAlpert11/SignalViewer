"""What to look at first (svcore/jump_short.py): the order, what stands as one line, and the first sentence - on candidates as the engine writes them,
and on recordings in which the sentence was once not true."""
import numpy as np

from svcore import jump_here as H
from svcore.investigate import Source
from svcore.jump_short import brief


def cand(name, group="with", kind="ramp", scatter=5.0, rel=0.0, more=False, written=False, t=30.0, lo=29.9, hi=30.0, run="r", k=0, n=1, steady=False, same=0, either=None, why=""):
    return {"id": f"{run}/{name}", "name": name, "group": group, "rel": rel, "scatter": scatter, "written": written, "why": why, "also": [],
            "change": {"kind": kind, "t": t, "lo": lo, "hi": hi}, "count": {"more": more, "k": k, "n": n, "steady": steady, "same": same, "either": max(k, same) if either is None else either}}


def entry(name, **kw):
    """One written only when it changes: a mode."""
    return cand(name, **{"kind": "state", "scatter": None, "written": True, "lo": 30, "hi": 30, **kw})


def answer(*cands, asked="r/roll", lo=29.9, hi=30.0, **more):
    return {"about": {"id": asked, "name": asked.partition("/")[2]}, "jump": {"lo": lo, "hi": hi}, "busy": [], "madeFrom": [],
            **{g: [c for c in cands if c["group"] == g] for g in ("before", "with", "cannotTell", "after")}, **more}


def names(a):
    got = [x for g in ("before", "with", "cannotTell", "after") for x in a[g] if x["lead"]]
    return [x["name"] for x in sorted(got, key=lambda x: x["line"])]


def test_before_more_than_chance_then_an_event_then_the_largest_against_its_scatter():
    a = answer(cand("huge", scatter=900), cand("state", kind="state", scatter=None, written=True), cand("early", "before", more=True, scatter=2, rel=-1, k=4, n=4),
               cand("set", kind="step", scatter=None), cand("small", scatter=3))
    said = brief(a)
    assert names(a) == ["early", "state", "set"] and said == {"said": "more", "name": "early", "s": 1, "k": 4, "n": 4, "same": 0, "extra": 4, "none": 0}
    assert [x["tier"] for x in a["with"] if x["lead"]] == [2, 2] and all(x["line"] == 0 for x in a["with"] if x["name"] in ("huge", "small"))


def test_what_is_more_than_chance_leads_wherever_it_stands_and_chance_is_not_said_beside_it():
    for group, said in (("with", "moreWith"), ("cannotTell", "moreUntold"), ("after", "moreAfter")):
        a = answer(cand("big", scatter=900), cand("MODE", kind="state", scatter=None), cand("P", group, more=True, k=8, n=9))
        assert brief(a)["said"] == said and names(a)[0] == "P", group
    # ... one before it goes first of them
    a = answer(cand("P", "cannotTell", more=True, k=9, n=9), cand("Q", "before", more=True, k=5, n=9, rel=-.3))
    assert brief(a)["name"] == "Q" and names(a) == ["Q", "P"]


def test_an_event_without_more_than_chance_is_told_with_its_counts_and_is_not_worth_a_look():
    # (k before, same with, either: in how many of the n it changed before or with it) -> the sentence with it, the sentence before it
    for k, same, either, n, with_, before in ((0, 1, 1, 10, "withFew", "beforeFew"), (1, 1, 2, 10, "withFew", "beforeFew"), (0, 10, 10, 10, "withMany", "beforeSame"),
                                              (2, 3, 5, 10, "withFew", "beforeFew"), (3, 3, 6, 10, "withManyMore", "beforeSameMore"), (5, 0, 5, 6, None, "beforeMany")):
        if with_:
            got = brief(answer(cand("MODE", kind="state", k=k, same=same, either=either, n=n)))
            assert got["said"] == with_ and (got["same"], got["extra"], got["none"]) == (same, either - same, n - either), (k, same, either)
        got = brief(answer(cand("MODE", "before", kind="state", rel=-.5, k=k, same=same, either=either, n=n)))
        assert got["said"] == before and (got["name"], got["s"], got["k"], got["n"]) == ("MODE", .5, k, n), (k, same, either)
    for k in (0, 6):
        assert brief(answer(cand("M", kind="state", k=k, same=6 - k, n=6, steady=True)))["said"] == "withSteady"
    # one jump to judge by: as it was, and said that it may be chance (the words')
    assert brief(answer(cand("MODE", kind="state", same=1)))["said"] == "with"
    assert brief(answer(cand("MODE", "before", kind="state", rel=-.5)))["said"] == "before"


def test_what_is_said_when_there_is_nothing_to_name():
    a = answer(cand("later", "after", kind="state", scatter=None), cand("b", "before", scatter=4, rel=-.2), cand("c", scatter=9))
    assert brief(a)["said"] == "chance" and names(a) == ["c", "b"]
    assert brief(answer(cand("later", "after")))["said"] == "chance"
    # all there is cannot be ordered: nothing is said of what did not move before
    assert brief(answer(cand("P", "cannotTell")))["said"] == "untold"
    assert brief(answer(cand("P", "cannotTell"), cand("later", "after")))["said"] == "untold"
    assert brief(answer())["said"] == "nothing"
    assert brief(answer(busy=[{"name": "B"}]))["said"] == "alone"
    assert brief(answer(madeFrom=[{"name": "S2"}]))["said"] == "alone"


def test_where_nothing_can_be_ordered_the_nearest_are_shown_an_event_or_a_command_first():
    u = lambda name, **kw: cand(name, "cannotTell", **{"why": "noise", **kw})                       # noqa: E731
    a = answer(u("huge", scatter=900, rel=-3), u("itself", scatter=9000, why="smoothed"), u("big", scatter=40, rel=.5), u("nearer", scatter=40, rel=-.1), u("other file", kind="state", scatter=None, why="clock"),
               u("set", kind="step", scatter=None, rel=2), u("MODE", kind="state", scatter=None, rel=-4), cand("later", "after", kind="state", scatter=None))
    # (a state, then what is set, then by size)
    assert brief(a) == {"said": "untold", **dict.fromkeys(("name", "s", "k", "n", "same", "extra", "none"))} and names(a) == ["MODE", "set", "huge"]
    assert [x["tier"] for x in sorted(a["cannotTell"], key=lambda x: x["line"]) if x["lead"]] == [2, 2, 3] and sum(not x["line"] for x in a["cannotTell"]) == 4
    # of equal size the nearer; what may be the signal itself is last; of one in another file nobody knows how far off it was
    a = answer(u("big", scatter=40, rel=.5), u("itself", scatter=9000, why="smoothed"), u("nearer", scatter=40, rel=-.1), u("other file", kind="state", scatter=None, why="clock"))
    assert brief(a)["said"] == "untold" and names(a) == ["nearer", "big", "itself"]
    a = answer(u("other file", kind="state", scatter=None, why="clock"))
    assert brief(a)["said"] == "untold" and names(a) == []
    # entries of one record and moment are one line here too, and where anything was surely before or with it nothing of this is shown
    a = answer(*(entry(f"MODE.{n}", group="cannotTell", why="noise") for n in ("Mode", "Num")), u("P"))
    brief(a)
    assert [x["line"] for x in a["cannotTell"]] == [1, 1, 2]
    a = answer(u("MODE", kind="state", scatter=None), cand("P", "before", rel=-1))
    assert brief(a)["said"] == "chance" and names(a) == ["P"]


def test_what_a_smaller_move_before_it_says_is_not_denied():
    """(its larger move may be in the jump's moment, and a small one was surely before: then that something moved before it can be told)"""
    small = [{"t": 27, "rel": -3, "size": 2, "group": "before"}]
    a = answer({**cand("P", "cannotTell", why="noise"), "also": small})
    assert brief(a)["said"] == "chance" and names(a) == ["P"]
    # by another file's clock nothing is known to be before
    assert brief(answer({**cand("P", "cannotTell", why="clock"), "also": small}))["said"] == "untold"


def test_a_command_that_steps_before_and_again_larger_in_the_jumps_moment_keeps_its_headline():
    """(its larger step cannot be ordered, and it was nowhere: that it moved 1 s before is known, and is what is said)"""
    twice = {**cand("cmd", "cannotTell", kind="step", scatter=None, why="noise", rel=.02), "also": [{"t": 29, "rel": -1, "size": 2, "group": "before"}]}
    a = answer(cand("other", "before", scatter=50, rel=-.5), twice)
    said = brief(a)
    assert (said["said"], said["name"], said["s"]) == ("before", "cmd", 1) and names(a) == ["cmd", "other"]
    # one that only may be in its moment, and never was before: as it was
    a = answer(cand("other", "before", scatter=50, rel=-.5), {**twice, "also": []})
    assert brief(a)["said"] == "chance" and names(a) == ["other"]


def test_the_signal_itself_written_twice_hides_nothing_that_could_not_be_ordered():
    twin = {**cand("turned over", "with", scatter=5), "itself": True}
    a = answer(twin, cand("big", "cannotTell", scatter=900, why="noise"), cand("MODE", "cannotTell", kind="state", scatter=None, why="noise"), cand("small", "cannotTell", scatter=4, why="noise"))
    assert brief(a)["said"] == "untold" and names(a) == ["MODE", "big", "small"]
    # and three of them fill no line that another could stand on
    a = answer(*({**cand(f"copy {i}", "with", scatter=900), "itself": True} for i in range(3)), cand("P", "with", scatter=4), cand("Q", "before", scatter=3))
    assert brief(a)["said"] == "chance" and names(a) == ["P", "Q", "copy 0"]
    # alone it is what moved with it, and another that did is told as ever
    a = answer(dict(twin))
    assert brief(a)["said"] == "chance" and names(a) == ["turned over"]
    a = answer(dict(twin), cand("P", "with", scatter=9), cand("big", "cannotTell", scatter=900, why="noise"))
    assert brief(a)["said"] == "chance" and names(a) == ["P", "turned over"]


def test_only_entries_written_in_the_very_same_moment_are_one_line():
    mode = [entry(f"MODE.{n}") for n in ("Mode", "ModeNum", "Rsn")]
    # sampled signals stand alone, one record and one moment or not: roll and pitch, demand and actual, +200 and -200 are different things
    a = answer(*mode, cand("ATT.Roll [deg]", scatter=50), cand("ATT.Pitch [deg]", scatter=40), entry("MODE.Later", t=30.5, lo=30.5, hi=30.5))
    brief(a)
    line = {x["name"]: x["line"] for x in a["with"]}
    assert line["MODE.Mode"] == line["MODE.ModeNum"] == line["MODE.Rsn"] == 1 and sum(x["lead"] for x in a["with"][:3]) == 1
    assert line["MODE.Later"] == 2 and line["ATT.Roll [deg]"] == 3 and line["ATT.Pitch [deg]"] == 0
    for kind in ("ramp", "step", "state"):                       # (a sampled state too: it was not written)
        a = answer(cand("RC.C1", kind=kind), cand("RC.C2", kind=kind))
        brief(a)
        assert [x["line"] for x in a["with"]] == [1, 2], kind


def test_entries_of_the_asked_signals_own_record_are_not_what_to_look_at():
    own = entry("MODE.Rsn")
    a = answer(own, cand("ATT.x", scatter=7), asked="r/MODE.Mode", lo=30, hi=30)
    assert brief(a)["said"] == "chance" and own["line"] == 0 and names(a) == ["ATT.x"]


# ------------------------------------------------------------------ on recordings, the engine and all
T = np.arange(0, 60, .01)
JUMPS = [5, 11, 18, 24, 30, 36, 43, 47, 52, 57]


def nz(seed, sd=.02):
    return np.random.default_rng(seed).normal(0, sd, len(T))


def pulses(times, w=1.5, h=10.0):
    return sum((np.where((T >= t) & (T < t + w), h, 0.0) for t in times), np.zeros_like(T))


def modes(times):
    return sum((np.where(T >= t, 1.0, 0.0) for t in times), np.zeros_like(T))


def ask(sig, a, b, states=()):
    src = Source(signal=lambda i: sig[i.partition("/")[2]], signals=lambda _r: {n: None for n in sig}, discrete=lambda i: i.partition("/")[2] in states)
    return H.why_here(src, H.Asked("r/S", a, b, runs=["r"]))


def test_recorded_a_mode_that_changed_without_the_jump_is_told_with_its_count():
    changes = [2, 7, 9, 14, 15.5, 21, 27, 29.5, 33, 39, 41, 50, 55]
    said = ask({"S": (T, pulses(JUMPS) + nz(1)), "MODE": (T, modes(changes))}, 29.8, 30.2, states=("MODE",))["short"]
    assert said == {"said": "beforeFew", "name": "MODE", "s": .5, "k": 1, "n": 10, "same": 0, "extra": 1, "none": 9}


def test_recorded_a_cycle_is_never_worth_a_look():
    at = [5, 15, 25, 35, 45, 55]
    for shift, said in ((0, "withSteady"), (-.5, "beforeSteady")):
        got = ask({"S": (T, pulses(at) + nz(1)), "M": (T, pulses([t + shift for t in at], 1.5, 1))}, 24.8, 25.2, states=("M",))
        assert got["short"]["said"] == said


def test_recorded_chance_is_not_said_of_what_is_more_than_chance():
    base = [5, 11, 18, 24, 30, 43, 47, 52, 57]
    p = pulses([t - .4 for t in base], 1.4, 7)
    gap = (T < 29.3) | (T > 30.3)
    got = ask({"S": (T, pulses(base) + nz(1)), "P": (T[gap], (p + nz(3))[gap])}, 29.8, 30.2)
    assert got["cannotTell"][0]["count"]["more"] and got["short"]["said"] == "moreUntold" and got["cannotTell"][0]["line"] == 1
    p = pulses([t - .4 for t in base if t != 30], 1.4, 7) + np.where(T >= 30, 7.0, 0.0)
    got = ask({"S": (T, pulses(base) + nz(1)), "P": (T, p + nz(3))}, 29.8, 30.2)
    assert got["with"][0]["count"]["more"] and got["short"]["said"] == "moreWith"


def test_recorded_what_cannot_be_ordered_is_not_said_not_to_have_moved():
    slow = np.arange(0, 60, 1.0)
    got = ask({"S": (T, np.where(T >= 30, 10.0, 0.0) + nz(1)), "P": (slow, np.where(slow >= 30, 5.0, 0.0) + np.random.default_rng(2).normal(0, .01, len(slow)))}, 29.5, 30.5)
    assert not got["before"] and not got["with"] and got["cannotTell"] and got["short"]["said"] == "untold"


def test_recorded_sampled_signals_are_each_their_own_line():
    step = np.where(T >= 30, 1.0, 0.0)
    got = ask({"S": (T, 10 * step + nz(1)), "RC.C1": (T, 200 * step + nz(3, 1)), "RC.C2": (T, -200 * step + nz(4, 1)), "RC.C3": (T, 5 * step + nz(5, .5))}, 29.8, 30.2)
    assert sorted(x["line"] for x in got["with"]) == [1, 2, 3]


def test_recorded_one_that_changes_all_the_time_is_not_said_not_to_have_moved():
    busy = np.zeros_like(T)
    for k, t in enumerate(np.arange(.5, 60, .6)):
        busy[T >= t] = k % 2 * 10
    got = ask({"S": (T, np.where(T >= 30, 10.0, 0.0) + nz(1)), "B": (T, busy + nz(9))}, 29.8, 30.2)
    assert got["busy"] and got["short"]["said"] == "alone"


def test_recorded_a_mode_that_changes_with_every_jump_is_not_said_to_be_ruled_out():
    at = [3, 5.5, 14, 16, 30, 32.5, 44, 46, 55, 58]
    got = ask({"S": (T, pulses(at) + nz(1)), "MODE": (T, modes(at))}, 29.8, 30.2, states=("MODE",))
    c = got["with"][0]["count"]
    assert (c["n"], c["k"], c["same"], c["either"], c["more"]) == (10, 0, 10, 10, False)
    assert got["short"]["said"] == "withMany" and got["short"]["same"] == 10
    # a value that is set is tallied by the same rule, and a sampled one with noise is not
    assert got["with"][0]["count"]["same"] == 10
    noisy = ask({"S": (T, pulses(at) + nz(1)), "P": (T, pulses(at) + nz(3))}, 29.8, 30.2)
    assert "same" not in noisy["with"][0]["count"]
