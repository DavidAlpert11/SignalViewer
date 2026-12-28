"""Every reason the server gives for a run with no result has its words on the page, in both languages (a fifth signer read "rxWhy_bad_file")."""
import json
import os
import re

from svcore import launcher as L
from svcore import night, study_edit, whole

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _text(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


def test_every_reason_has_its_words():
    launch = os.path.join("backend", "svcore", "launch")
    code = "".join(_text(launch, f) for f in sorted(os.listdir(os.path.join(ROOT, launch))) if f.endswith(".py"))
    given = set(re.findall(r'(?:why=|\["why"\] = |\["why"\], x\["reason"\](?:, x\["live"\])? = )\{"code": "(\w+)"', code))
    assert {"bad_file", "exit", "no_file", "stopped", "not_started", "marker", "not_back", "time_limit"} <= given <= set(L.RUN_WHY) and {"far", "unmatched"} <= set(L.RUN_WHY)
    known = set(re.findall(r'"(\w+)"', re.search(r"KNOWN = new Set\(\[(.*?)\]\)", _text("frontend", "src", "sweeps", "runWhy.ts"))[1]))
    for words in (_text("frontend", "src", "i18n", "sweepsRun.ts"), _text("frontend", "src", "i18n", "he", "sweepsRun.ts")):
        assert {m for m in re.findall(r"\n  rxWhy_(\w+):", words)} == known == set(L.RUN_WHY)


def test_failures_that_differ_in_their_numbers_are_one(tmp_path, monkeypatch):
    """All 16 runs of a solver that diverged at Kp=1 Ki=0.5, Kp=1 Ki=1... were sent: 0.5 was not taken for a number."""
    import threading
    said = ["solver diverged at Kp=%s Ki=%s" % x for x in (("1", "0.5"), ("1", "1"), ("2", "-3e-05"), ("2.25", "1"), ("8", "nan"))]
    assert len({night.alike(x) for x in said}) == 1 and night.alike("no licence") != night.alike("no memory")
    monkeypatch.setattr(night, "SAME_FAILURES", 5)
    w = night.Watch(str(tmp_path), threading.Event())
    for i, x in enumerate(said):
        assert w.paused is None
        w.ended(str(i), 1, x)
    assert w.paused["runs"] == 5 and w.paused["differ"]
    assert whole._alike({"why": {"code": "exit", "said": said[0]}}) == whole._alike({"why": {"code": "exit", "said": said[1]}})


def test_words_are_a_parameter_whichever_is_said_first():
    """SWP-1: words typed for a parameter stay one, searched like numbers; a design option is the user's own choice."""
    d = study_edit.apply(study_edit.new_study(), [{"do": "add", "name": "mode", "values": "soft, mid, hard"}, {"do": "add", "name": "Kp", "role": "parameter", "values": "1, 2"}])
    assert next(c for c in study_edit.columns(d) if c["name"] == "mode")["asked"]
    for one in (study_edit.set_role(d, "mode", "parameter"), study_edit.apply(study_edit.new_study(), [{"do": "add", "name": "mode", "role": "parameter", "values": "soft, mid, hard"}])):
        c = next(c for c in study_edit.columns(one) if c["name"] == "mode")
        assert (c["role"], c["text"], c["count"]) == ("param", "soft, mid, hard", 3) and "options" not in one
        picked = study_edit.set_role(one, "mode", "design option (each at its own best)")
        assert set(picked["options"]["values"]) == {"soft", "mid", "hard"}
        back = study_edit.set_role(picked, "mode", "parameter to tune")
        assert "options" not in back and study_edit.column(back, "mode")["text"] == "soft, mid, hard"


def test_a_study_of_several_tables_counts_what_failed_as_tried(tmp_path):
    """The ranking over the tables (conclude.of_rank) by the same rule: 17 of 20 "tried" when all 20 were."""
    from test_buttons_send import _study

    from svcore import loop, sweeps_common
    from svcore import study as S
    from svcore.sweep.conclude import of_rank
    path = _study(tmp_path, "1, 3, 5, 6")                                                # 5 and 6 fail
    loop.run_round(S.load(path))
    s = S.load(path)
    r = sweeps_common.rank(s)
    assert of_rank(s, r)["facts"][0]["args"]["n"] == 4 and r["computed_on"]["sent"] == 8 and r["computed_on"]["back"] == 4


def test_what_was_cut_off_is_not_run_yet_only_of_the_values_typed_now(tmp_path):
    """The walk (seed 702): a round cut off, its value taken away since: "85 not run yet" of 84."""
    from test_buttons_send import _edit, _study

    from svcore import launcher, loop, run_pool
    from svcore import study as S
    path = _study(tmp_path, "1, 2, 3")
    loop.write_next(S.load(path))
    s = S.load(path)
    launcher._write_record(launcher.round_dir(s, s.history[0]), {"started": 1.0, "ended": {"reason": "stopped", "at": 2.0}, "exit_codes": {}})
    d = json.loads(open(path).read())
    d["history"][0]["sent"] = True
    for p in d["history"][0]["proposals"]:
        p["state"] = "submitted"
    _edit(path, history=d["history"])
    assert run_pool.summary(S.load(path))["not_run_runs"] == 6
    _edit(path, search={"params": {"feed": {"text": "2, 3, 4"}}})
    assert run_pool.summary(S.load(path))["not_run_runs"] == 6                             # 2, 3 and 4 - not 1
