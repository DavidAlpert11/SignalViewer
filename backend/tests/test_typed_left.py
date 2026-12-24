"""T2, T3 (people test, round 3): after a spread, what was typed and never sent is offered first - all of it in one press."""
import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from signalviewer import study as cli
from svcore import loop, typed_left
from svcore import study as S
from svcore.sweep import conclusion
from test_counted import study

client = TestClient(app)


@pytest.fixture()
def part(tmp_path):
    """0:10:100 typed (11 values, 2 of wind); round 1 was a spread of 3."""
    s = study(tmp_path, [(1, a, w, a / 10 + w, "done") for a in (20, 50, 80) for w in (0, 5)], text="0:10:100",
              launcher={"submit": ["Program", "{{az}}"], "submit_mode": "run", "local_workers": 1})
    with open(s.path) as f:
        d = json.load(f)
    d["history"][0].update(strategy="pool", pick={"how": "spread", "n": 3})
    with open(s.path, "w") as f:
        json.dump(d, f)
    return S.load(s.path)


def test_all_that_are_left_in_one_round(part):
    now = typed_left.left(part)
    assert (now["sets"], now["runs"], now["all"], now["seconds"]) == (8, 16, True, None) and now["rest"]["sets"] == 8
    part.next.extra["strategy"] = "left"
    t = loop.round_table(part)
    assert (t["way"], t["counts"]["sets"], t["counts"]["runs"]) == ("left", 8, 16) and t["left"] == now
    loop.write_next(part)
    s = S.load(part.path)
    assert {p.values["az"] for p in s.history[-1].proposals} == set(range(0, 101, 10)) - {20, 50, 80} and s.history[-1].extra["strategy"] == "left"
    assert typed_left.left(s)["sets"] == 0 and loop.upcoming(s).kind == "exhausted"


def test_very_many_go_on_as_a_spread(part, monkeypatch):
    monkeypatch.setattr(typed_left, "MOST", 10)
    now = typed_left.left(part)
    assert (now["sets"], now["runs"], now["all"], now["rest"]["sets"]) == (3, 6, False, 8)              # the last spread's size
    r = loop.propose(part, "left")
    assert r["runs"] == 6 and S.load(part.path).history[-1].extra["pick"] == {"how": "spread", "n": 3}
    monkeypatch.setattr(typed_left, "MOST", 20_000)
    monkeypatch.setattr(typed_left, "_seconds", lambda s, n: n * 3600.0)
    part.next.extra["stop"] = {"hours": 5}
    assert typed_left.left(part)["all"] is False                                                       # longer than the user said


def ways(s):
    c = {"best": None, "chosen": None, "state": "none_holds"}
    conclusion.look_closer(s, c)
    d = {"best": {"values": {}}, "chosen": None, "state": "ok"}
    conclusion.look_closer(s, d)
    return [x["how"] for x in c["next"]], d["next"]


def test_the_conclusion_offers_it_before_looking_closer(part):
    none, ok = ways(part)
    assert none == ["left"] and [x["how"] for x in ok] == ["left", "around"] and (ok[0]["sets"], ok[0]["runs"]) == (8, 16)
    part.history[0].extra.pop("pick")                             # not a spread: looking closer alone
    assert [x["how"] for x in ways(part)[1]] == ["around"]


def test_no_count_no_offer(part):
    part.search.params["az"].extra["text"] = "0:100"              # a range with no step
    assert typed_left.left(part) is None


def test_the_command(part, capsys):
    assert cli.main(["next", part.path, "--left", "--dry-run"]) == 0
    assert "All 8 that are left -> 16 runs" in capsys.readouterr().out and len(S.load(part.path).history) == 1
    assert cli.main(["next", part.path, "--left"]) == 0 and "round 2" in capsys.readouterr().out
    assert cli.main(["next", part.path, "--left"]) == 3 and "sent already" in capsys.readouterr().out
