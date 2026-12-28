"""The owner, 2026-12-23: round 1 failed, he set other columns, and the app sent round 1 again with the OLD columns -
"it does not know some of the columns". A round nothing came back from is made again from the study of now."""
import json
import os

import pytest
from study_clock import no_waiting  # noqa: F401

from svcore import launcher as L
from svcore import loop
from svcore import study as S
from test_launcher_by_number import _case


def _edit(s, change):
    d = json.loads(open(s.path, encoding="utf-8").read())
    change(d)
    with open(s.path, "w", encoding="utf-8") as f:
        json.dump(d, f)
    return S.load(s.path)


def _failing(s) -> str:
    """a program that is there and ends with an error: a round whose program is missing is not sent at all (rule K)"""
    with open(os.path.join(s.folder, "bin", "fails.py"), "w", encoding="utf-8") as f:
        f.write("raise SystemExit('no licence')\n")
    return "fails.py"


def _failed_round_of_other_columns(tmp_path):
    s = _case(tmp_path, "bin_xml")
    right = {k: json.loads(open(s.path, encoding="utf-8").read())[k] for k in ("shared", "search")}

    bad = _failing(s)

    def old(d):
        d["shared"] = [{"name": "Kp"}]
        d["search"] = {"params": {"Kp": {"text": "1, 2, 3"}}, "constraints": []}
        d["launcher"]["submit"][1] = bad
    s = _edit(s, old)
    with pytest.raises(L.LauncherError, match="No run of round 1 gave a result"):
        loop.run_round(s)

    def new(d):
        d.update(right)
        d["launcher"]["submit"][1] = "program.py"
    return _edit(s, new)


def test_round_1_is_made_again_from_the_columns_of_now(tmp_path):
    s = _failed_round_of_other_columns(tmp_path)
    p = loop.progress(s)
    assert p["again"] and p["outdated"] and not p["changes"]["added"] and not p["changes"]["removed"]
    seen = loop.command_preview(s)["runs"][0]["command"]
    assert "azimuth" in seen and "Kp" not in seen             # what the page shows is what will be sent
    assert S.load(s.path).history[0].proposals[0].values.keys() == {"Kp", "wind"}      # looking changes nothing
    out = loop.run_round(S.load(s.path))
    s = S.load(s.path)
    assert out["round"] == 1 and len(s.history) == 1 and out["status"]["counts"]["done"] == out["runs"] == 8
    assert set(s.history[0].proposals[0].values) == {"azimuth", "distance", "wind"}
    old = [d for d in os.listdir(os.path.join(s.folder, "next")) if d.startswith("old_")]
    assert len(old) == 1 and not loop.progress(s)["outdated"]  # kept aside, as Start over does


def test_the_apps_button_makes_it_again_too(tmp_path):
    """In the loop's own thread, as the page's button runs it (where "is a round running?" is always yes)."""
    s = _failed_round_of_other_columns(tmp_path)
    loop.start_background(s, "next")
    loop._RUN[loop._key(s)].join(60)
    s = S.load(s.path)
    assert len(s.history) == 1 and set(s.history[0].proposals[0].values) == {"azimuth", "distance", "wind"}


def test_a_failed_round_of_the_same_columns_is_sent_again_as_it_was(tmp_path):
    s = _case(tmp_path, "bin_xml")
    good = list(s.launcher.submit)
    bad = _failing(s)
    s = _edit(s, lambda d: d["launcher"]["submit"].__setitem__(1, bad))
    with pytest.raises(L.LauncherError):
        loop.run_round(s)
    s = _edit(s, lambda d: d["launcher"].update(submit=good))
    ids = [q.run_id for q in s.history[0].proposals]
    assert loop.nothing_back(s) and not loop.outdated(s)
    loop.run_round(s)
    s = S.load(s.path)
    assert [q.run_id for q in s.history[0].proposals] == ids and all(q.state == "done" for q in s.history[0].proposals)


def test_a_round_with_results_is_never_made_again(tmp_path):
    s = _case(tmp_path, "bin_xml")
    loop.run_round(s)
    s = _edit(S.load(s.path), lambda d: d["shared"].append({"name": "Kf"}))
    assert not loop.outdated(s)


def _azimuth(tmp_path, p):
    def change(d):
        d["start"].pop("pick")
        d["search"]["params"]["azimuth"] = p
    return _edit(_case(tmp_path, "bin_xml"), change)


def test_a_parameter_of_words_is_sent_as_its_words_never_as_0(tmp_path):
    s = _azimuth(tmp_path, {"text": "low, high"})                  # (SWP-1: a word is a value like any other)
    loop.start_round(s)
    assert {p.values["azimuth"] for p in s.history[-1].proposals} == {"low", "high"}


@pytest.mark.parametrize("p, said", [({}, "has no values to run yet"), ({"text": "10, 20x"}, "not numbers|without the unit")])
def test_a_parameter_with_no_values_or_a_mistake_in_them_is_never_sent_as_0(tmp_path, p, said):
    s = _azimuth(tmp_path, p)
    with pytest.raises(L.LauncherError, match=said):
        loop.command_preview(s)
    with pytest.raises(L.LauncherError, match=said):
        loop.run_round(s)
