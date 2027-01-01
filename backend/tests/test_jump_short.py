"""What to look at first (svcore/jump_short.py): the order, what stands as one line, and the first sentence. On candidates as the engine writes them."""
from svcore.jump_short import brief


def cand(name, group="with", kind="ramp", scatter=5.0, rel=0.0, more=False, written=False, t=30.0, lo=29.9, hi=30.0, run="r"):
    return {"id": f"{run}/{name}", "name": name, "group": group, "rel": rel, "scatter": scatter, "written": written,
            "change": {"kind": kind, "t": t, "lo": lo, "hi": hi}, "count": {"more": more}}


def answer(*cands, asked="r/roll", lo=29.9, hi=30.0):
    return {"about": {"id": asked, "name": asked.partition("/")[2]}, "jump": {"lo": lo, "hi": hi},
            **{g: [c for c in cands if c["group"] == g] for g in ("before", "with", "cannotTell", "after")}}


def names(a):
    got = [x for g in ("before", "with") for x in a[g] if x["lead"]]
    return [x["name"] for x in sorted(got, key=lambda x: x["line"])]


def test_before_more_than_chance_then_an_event_then_the_largest_against_its_scatter():
    a = answer(cand("huge", scatter=900), cand("state", kind="state", scatter=None, written=True), cand("early", "before", more=True, scatter=2, rel=-1),
               cand("set", kind="step", scatter=None), cand("small", scatter=3))
    said = brief(a)
    assert names(a) == ["early", "state", "set"] and said == {"said": "more", "name": "early", "s": 1}
    assert [x["tier"] for x in a["with"] if x["lead"]] == [2, 2] and all(x["line"] == 0 for x in a["with"] if x["name"] in ("huge", "small"))


def test_after_and_cannot_tell_are_never_among_them_and_chance_says_so():
    a = answer(cand("later", "after", kind="state", scatter=None), cand("unsure", "cannotTell", scatter=1e9), cand("b", scatter=4, group="before", rel=-.2), cand("c", scatter=9))
    assert brief(a) == {"said": "chance", "name": None, "s": None}
    assert names(a) == ["c", "b"]
    assert brief(answer(cand("later", "after"))) == {"said": "chance", "name": None, "s": None}
    assert brief(answer()) == {"said": "nothing", "name": None, "s": None}


def test_an_event_before_it_says_how_long_before():
    assert brief(answer(cand("MODE", "before", kind="state", scatter=None, rel=-.5))) == {"said": "before", "name": "MODE", "s": .5}


def test_one_record_said_twice_is_one_line_by_times_and_unit_not_by_a_list():
    mode = [cand(f"MODE.{n}", kind="state", scatter=None, written=True, lo=30, hi=30) for n in ("Mode", "ModeNum", "Rsn")]
    # the same record and moment; another unit, another moment, another file or no record: not the same thing
    a = answer(*mode, cand("ATT.a [deg]", scatter=50), cand("ATT.b [deg]", scatter=40), cand("ATT.v [V]", scatter=30), cand("ATT.c [deg]", scatter=20, lo=29.8),
               cand("ATT.d [deg]", scatter=19, run="other"), cand("plain", scatter=18), cand("plain2", scatter=17))
    brief(a)
    line = {x["name"]: x["line"] for x in a["with"]}
    assert line["MODE.Mode"] == line["MODE.ModeNum"] == line["MODE.Rsn"] == 1 and sum(x["lead"] for x in a["with"] if x["name"].startswith("MODE")) == 1
    assert line["ATT.a [deg]"] == line["ATT.b [deg]"] == 2 and line["ATT.v [V]"] == 3
    assert line["ATT.c [deg]"] == line["ATT.d [deg]"] == line["plain"] == line["plain2"] == 0


def test_entries_of_the_asked_signals_own_record_are_not_what_to_look_at():
    own = cand("MODE.Rsn", kind="state", scatter=None, written=True, lo=30, hi=30)
    a = answer(own, cand("ATT.x", scatter=7), asked="r/MODE.Mode", lo=30, hi=30)
    assert brief(a) == {"said": "chance", "name": None, "s": None} and own["line"] == 0 and names(a) == ["ATT.x"]
