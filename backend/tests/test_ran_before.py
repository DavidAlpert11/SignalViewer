"""K7 (Dana, the third signatures): a round taken out of the calculation, and then its own combinations offered as new - with long
runs a night is wasted. They stay possible to run, said and unticked; nobody sends them in silence."""
import json

import pytest
from study_clock import no_waiting  # noqa: F401

from signalviewer.cli import main
from svcore import loop, ran_before, typed_left
from svcore import study as S
from test_typed_values import _case, _edit


def _out(tmp_path, **nx):
    """Round 1, round 2 near the best, and round 2 taken out: near the best goes to the same places again."""
    s = _edit(_case(tmp_path, "bin_xml"), lambda d: d["next"].update({"strategy": "near", "batch": 4, **nx}))
    loop.run_round(s)
    loop.run_round(S.load(s.path))
    return _edit(S.load(s.path), lambda d: d.update(not_counted=[2]))


def _sent(s, k):
    return {S.same_run(p) for p in s.history[k - 1].proposals}


def test_a_round_not_counted_is_not_offered_as_new(tmp_path):
    s = _out(tmp_path)
    t = loop.round_table(s)
    ran = [r for r in t["rows"] if r.get("ran") == 2]
    assert ran and all(r["off"] for r in ran) and t["held"]["runs"] == len(ran) and t["held"]["rounds"] == [2]
    assert t["counts"]["off"] == 0 and t["counts"]["runs"] == t["total"] - len(ran)
    # ticked, a run is sent; the others are not
    n = ran[0]["n"]
    s = _edit(s, lambda d: d["next"].update(edited_runs={"round": 3, "proposal": t["proposal"], "on": [n]}))
    t2 = loop.round_table(s)
    assert t2["counts"]["runs"] == t["counts"]["runs"] + 1 and t2["held"]["runs"] == len(ran) - 1 and not next(r for r in t2["rows"] if r["n"] == n).get("off")
    # counted again: nothing is said, and they are not offered
    s = _edit(s, lambda d: (d.pop("not_counted"), d["next"].pop("edited_runs")))
    t3 = loop.round_table(s)
    assert t3["held"] is None and not any(r.get("ran") for r in t3["rows"])


@pytest.mark.parametrize("way", ["page", "loop"])
def test_what_is_sent_never_holds_them_in_silence(tmp_path, way):
    s = _out(tmp_path)
    t = loop.round_table(s)
    if not t["counts"]["runs"]:                                  # everything near the best is round 2's
        with pytest.raises(Exception, match="not counted"):
            loop.run_round(s, shown=t["proposal"])
    else:
        loop.run_round(s, shown=t["proposal"]) if way == "page" else loop.propose_next(s)
        s = S.load(s.path)
        assert len(s.history) == 3 and not _sent(s, 3) & _sent(s, 2) and len(s.history[2].proposals) == t["counts"]["runs"]


def test_an_agent_sends_them_only_with_the_flag(tmp_path, capsys):
    s = _out(tmp_path)
    main(["study-next", s.path, "--json"])
    d = json.loads(capsys.readouterr().out)
    now = S.load(s.path)
    assert d["held"]["runs"] > 0 and d["held"]["rounds"] == [2] and (len(now.history) == 2 or not _sent(now, 3) & _sent(now, 2))
    s = _out(tmp_path / "b")
    main(["study-next", s.path, "--again", "--json"])
    capsys.readouterr()
    now = S.load(s.path)
    assert len(now.history) == 3 and _sent(now, 3) & _sent(now, 2)


def test_all_that_are_left_counts_them_apart(tmp_path):
    s = _out(tmp_path, strategy="pool", pick={"how": "first", "n": 3})
    left = typed_left.left(s)
    s = _edit(s, lambda d: d["next"].update(strategy="left"))
    t = loop.round_table(s)
    assert left["runs"] == t["counts"]["runs"] and t["held"]["runs"] == len(_sent(s, 2)) and t["held"]["sets"] == 3
    loop.run_round(s)
    s = S.load(s.path)
    assert not _sent(s, 3) & _sent(s, 2) and len(s.history[2].proposals) == left["runs"]


def test_a_run_that_failed_there_or_was_run_since_is_not_one_of_them(tmp_path):
    s = _out(tmp_path)
    every = ran_before.sent(s)
    assert every and set(every.values()) == {2}
    gone = next(iter(every))
    for p in s.history[1].proposals:
        if S.same_run(p) == gone:
            p.state = "failed"
    assert gone not in ran_before.sent(s)


def test_no_better_one_is_said_of_the_counted_rounds_only(tmp_path):
    """K8: a better one in the round taken out - it does not count, and is no round without a better one either."""
    s = _case(tmp_path, "bin_xml")
    pts = [{"round": k, "values": {"azimuth": 60.0}, "best": 5.0, "goal": None} for k in (1, 2)] + [{"round": 3, "values": {"azimuth": 60.0}, "best": 5.0, "goal": None, "counted": False}]
    assert not loop.converged(pts, s)
    assert loop.converged([*pts, {"round": 4, "values": {"azimuth": 60.0}, "best": 5.0, "goal": None}], s)


@pytest.mark.parametrize("out", [1, 2])
def test_near_the_best_goes_on_to_new_places(tmp_path, out):
    """What ran in a round not counted is taken, its result not used: a night's loop sends new runs, round after round."""
    s = _edit(_case(tmp_path, "bin_xml"), lambda d: d["next"].update({"strategy": "near", "batch": 4}))
    loop.run_round(s)
    loop.run_round(S.load(s.path))
    s = _edit(S.load(s.path), lambda d: d.update(not_counted=[out]))
    t = loop.round_table(s)
    assert t["counts"]["runs"] > 0
    if out == 2:                                                 # those it would have chosen are still said, apart
        assert t["held"]["rounds"] == [2] and {r["ran"] for r in t["rows"] if r.get("off")} == {2}
    for k in (3, 4, 5):
        now = S.load(s.path)
        loop.run_round(now)
        now = S.load(s.path)
        assert len(now.history) == k and now.history[-1].proposals
        assert not _sent(now, k) & set().union(*(_sent(now, j) for j in range(1, k)))
