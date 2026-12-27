"""1.62.0, the owner under the command: "Unexpected error: list index out of range" - with a program folder set, the
preview of a study that gives no run looked at the first one. It says why there is none instead."""
import json

import pytest
from study_clock import no_waiting  # noqa: F401
from fastapi.testclient import TestClient

from app.main import app
from svcore import launcher as L
from svcore import loop
from svcore import study as S
from test_launcher_by_number import _case

client = TestClient(app, raise_server_exceptions=False)


def _with(tmp_path, change):
    s = _case(tmp_path, "bin_xml")
    d = json.loads(open(s.path, encoding="utf-8").read())
    change(d)
    with open(s.path, "w", encoding="utf-8") as f:
        json.dump(d, f)
    return S.load(s.path)


def _no_set(d):
    d["start"].pop("pick")                                   # the plain start grid
    d["search"]["constraints"] = ["azimuth > 999"]


def _no_table(d):
    d["tables"] = []


def _no_scenario(d):
    d["start"]["scenarios"] = {}
    d["tables"][0]["drop"] = {"wind": [0, 5]}


@pytest.mark.parametrize("change, said", [(_no_set, "gives no set to run"), (_no_table, "has no table")])
def test_no_run_to_show_is_said_not_a_crash(tmp_path, change, said):
    s = _with(tmp_path, change)
    r = client.post("/api/sweeps/launcher/commands", json={"study_path": s.path})
    assert r.status_code == 409 and said in r.json()["detail"], r.text
    with pytest.raises(L.LauncherError, match=said):
        loop.try_run(S.load(s.path))


def test_a_command_that_comes_out_empty_is_said(tmp_path, monkeypatch):
    s = _with(tmp_path, lambda d: d["launcher"].update(submit=["{{param_pairs}}"]))
    monkeypatch.setattr(L, "pair_columns", lambda *a, **k: [])
    pv = loop.command_preview(s)
    assert any("command is empty" in p for p in pv["problems"]), pv["problems"]


def test_the_preview_never_answers_500_whatever_the_scenarios(tmp_path):
    s = _with(tmp_path, _no_scenario)
    assert client.post("/api/sweeps/launcher/commands", json={"study_path": s.path}).status_code in (200, 409)
