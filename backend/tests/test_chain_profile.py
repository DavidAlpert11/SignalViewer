"""GN8b: the end-to-end chain judged by the platform's profile (the map's icons)"""
import os

from app.reportparts_chain import run_chain
from app.store import Store

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "gnc_end_to_end", "mission_run.csv")


def _run(profile):
    st = Store()
    rid = st.open_file(EX).id
    return run_chain(st, rid, profile=profile)


def test_a_chosen_profile_sets_the_bounds_and_a_guess_only_suggests():
    guess, drone, ship = _run(None), _run("drone"), _run("ship")
    assert guess["profile"] == {"kind": "uav", "chosen": False} and guess["options"]["rollMax"] == 75     # the defaults stay
    assert "suggest" in guess["thresholdsWords"][0]
    assert drone["options"]["rollMax"] == 45 and drone["options"]["alphaMax"] == 90
    mix = next(e for e in drone["stages"]["mixer"]["elements"] if e["element"] == "type")
    assert mix["status"] == "doubt" and any(c == "mixKind" for c, _ in mix["why"])        # a V-tail is no drone's
    assert "end of the recording" not in [e["element"] for e in ship["stages"]["sixdof"]["elements"]]   # a ship does not fall
    assert "not asked of it" in ship["thresholdsWords"][0]
