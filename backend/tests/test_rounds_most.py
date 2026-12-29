"""FIN-1 A2: a round's state says whether its number of rounds is the number there will be, or the most."""
from svcore import loop, study_edit as se
from svcore import study as studies


def _study(**nx):
    d = se.add_column(se.add_column(se.new_study("s"), "kp", "param", "1, 2, 3"), "miss", "output")
    d["next"] = {**(d.get("next") or {}), **nx}
    import json
    return studies.loads(json.dumps(d))


def test_until_it_converges_the_rounds_are_a_most():
    assert loop._limit_said(_study(run="converge"), None) == {"rounds": loop.MAX_ROUNDS_UNSAID, "most": True}
    assert loop._limit_said(_study(run="rounds", rounds=5), None) == {"rounds": 5}
    assert loop._limit_said(_study(), 4) == {"rounds": 4, "most": True}
