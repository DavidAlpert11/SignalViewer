"""E2: a save keeps what another program wrote since the file was read (svcore/study_merge.py, study.save / save_edits).
The cases are shared with the page's own merge (frontend/src/sweeps/studyMerge.test.ts)."""
import copy
import json
import os

import pytest
from study_clock import no_waiting  # noqa: F401
from fastapi.testclient import TestClient

from app.main import app
from svcore import study as studies
from svcore.study_merge import merge, same

CASES = json.loads(open(os.path.join(os.path.dirname(__file__), "..", "..", "tests", "fixtures", "sweeps", "study_merge.json"), encoding="utf-8").read())
client = TestClient(app)


@pytest.mark.parametrize("c", CASES, ids=[c["name"] for c in CASES])
def test_cases(c):
    before = copy.deepcopy(c)
    got, conflicts = merge(c["base"], c["mine"], c["theirs"], c["prefer"], c["rounds"])
    assert c == before                                     # the inputs are not changed
    assert conflicts == c["conflicts"]
    assert same(got, c["merged"]), got


def _study(tmp_path, **kw):
    p = str(tmp_path / "s.svstudy.json")
    d = {"version": 1, "name": "s", "tables": [{"id": "T1", "paths": []}], "shared": [{"name": "Kp"}],
         "search": {"params": {"Kp": {"values": [1, 2]}}}, **kw}
    studies.save(studies.loads(json.dumps(d), p))
    return p


ROUND = {"round": 1, "proposals": [{"run_id": "r1", "table": "T1", "values": {"Kp": 1}, "state": "done"}]}


def test_a_page_save_after_a_round_of_the_command_line(tmp_path):
    """The page read the file, `study-loop` added a round, the page saves its limit: the round was lost."""
    p = _study(tmp_path)
    page = client.post("/api/sweeps/study/open", json={"study_path": p}).json()
    s = studies.load(p)
    s.history.append(studies.loads(json.dumps({"version": 1, "history": [ROUND]})).history[0])
    studies.save(s)
    assert client.get("/api/sweeps/study/changed", params={"study_path": p, "stamp": page["stamp"]}).json()["changed"]

    mine = copy.deepcopy(page["study"])
    mine["tables"][0]["constraints"] = ["os<5"]
    r = client.post("/api/sweeps/study/save", json={"path": p, "study": mine, "base": page["study"]}).json()
    assert r["saved"] and r["conflicts"] == []
    now = studies.load(p)
    assert [x.round for x in now.history] == [1] and len(now.tables[0].constraints) == 1
    assert not client.get("/api/sweeps/study/changed", params={"study_path": p, "stamp": r["stamp"]}).json()["changed"]


def test_changed_on_both_sides_is_asked(tmp_path):
    p = _study(tmp_path, next={"batch": 8})
    page = client.post("/api/sweeps/study/open", json={"study_path": p}).json()["study"]
    d = json.load(open(p, encoding="utf-8"))
    d["next"]["batch"] = 12
    json.dump(d, open(p, "w", encoding="utf-8"))
    mine = copy.deepcopy(page)
    mine["next"]["batch"] = 4
    was = open(p, "rb").read()
    r = client.post("/api/sweeps/study/save", json={"path": p, "study": mine, "base": page}).json()
    assert not r["saved"] and r["conflicts"] == ["next.batch"] and open(p, "rb").read() == was
    r = client.post("/api/sweeps/study/save", json={"path": p, "study": mine, "base": page, "prefer": "theirs"}).json()
    assert r["saved"] and r["study"]["next"]["batch"] == 12
    r = client.post("/api/sweeps/study/save", json={"path": p, "study": mine, "base": page, "prefer": "mine"}).json()
    assert r["saved"] and studies.load(p).next.batch == 4


def test_two_engine_copies(tmp_path):
    """A loop holds its copy while another program changes a setting: the loop's save keeps it."""
    p = _study(tmp_path)
    loop_copy = studies.load(p)
    other = studies.load(p)
    other.next.batch = 5
    studies.save(other)
    loop_copy.history.append(studies.loads(json.dumps({"version": 1, "history": [ROUND]})).history[0])
    studies.save(loop_copy)
    now = studies.load(p)
    assert now.next.batch == 5 and [x.round for x in now.history] == [1]
    assert loop_copy.next.batch == 5                       # and the loop goes on with it


def test_round_choices(tmp_path):
    p = _study(tmp_path, history=[ROUND, {**ROUND, "round": 2}], not_counted=[2])
    s = studies.load(p)
    assert studies.round_choice(s, "not_counted") == {2} and studies.round_choice(s, "by_number") == set()
    studies.set_round_choice(s, "by_number", 1, True)
    studies.save(s)
    s = studies.load(p)
    assert studies.round_choice(s, "by_number") == {1}
    studies.forget_choices(s, 2)                           # the round sent anew under its number
    assert studies.round_choice(s, "not_counted") == set() and studies.round_choice(s, "by_number") == {1}
    studies.forget_choices(s)                              # start over
    assert all(not studies.round_choice(s, k) for k in studies.ROUND_CHOICES)
    assert not set(studies.ROUND_CHOICES) & set(studies.to_dict(s))


def test_start_over_clears_the_choices(tmp_path):
    from svcore import loop
    p = _study(tmp_path, history=[ROUND], not_counted=[1], left_out=[1])
    loop.start_over(studies.load(p))
    s = studies.load(p)
    assert s.history == [] and not studies.round_choice(s, "not_counted") and not studies.round_choice(s, "left_out")
