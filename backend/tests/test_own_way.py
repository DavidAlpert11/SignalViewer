"""The owner's own way of working (rule T; a third signer, 2026-12-25: "my way of working failed at the set-up"): tests/own_way.py."""
import json
import os

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from own_way import results, study

from app.main import app
from svcore import launcher as L
from svcore import loop, recorded
from svcore import study as S

web = TestClient(app)


def _table(path):
    return pd.read_csv(L.whole_table(S.load(path), "T1"))


def test_run_again_with_a_recording_leaves_the_result_of_before(tmp_path):
    """L2: the program calls the result by its inputs, so the run sent again wrote over the first one's file - unasked, with no copy -, and the recording's
    own result was "–"."""
    path = study(tmp_path)
    loop.run_round(S.load(path))
    had, rows = results(tmp_path), _table(path)
    assert len(had) == 6 and (rows.state == "done").all()
    runs = recorded.plan(S.load(path), sets=[{"gain": 2}, {"gain": 3}], scenarios="all")
    got = recorded.run(S.load(path), runs)
    assert len(got) == 4 and all(x["state"] == "done" and x["files"] for x in got), got
    now = results(tmp_path)
    assert not list(tmp_path.rglob("old_*"))                                                      # (the copies made meanwhile are gone: nothing was lost)
    assert {k: v for k, v in now.items() if not k.endswith("_rec.csv")} == had                    # each file of before, byte for byte, in its place
    for x in got:                                                                                 # ... and each run's own result beside its recording
        assert x["result"] == {"miss": x["before"]["miss"]} and x["same_as_before"] is True, x
        mine = [f for f in os.listdir(os.path.join(tmp_path, x["folder"])) if f.startswith("G") and not f.endswith("_rec.csv")]
        assert mine == ["G%g_C%g_M10.csv" % (x["values"]["gain"], x["scenario"]["cross"])], mine
        assert len(x["files"]) == 1 and x["files"][0]["path"].endswith("_rec.csv")
    web.post("/api/sweeps/launcher/merge", json={"study_path": path, "round": 1})
    assert _table(path).equals(rows)                                                              # read again: the study's result is still the first one's


def test_a_round_of_the_same_combination_leaves_the_file_of_before(tmp_path):
    """The same, of a round: gain 2 again in round 2 has the file name it had in round 1."""
    path = study(tmp_path, clean="never")
    loop.run_round(S.load(path))
    had = set(results(tmp_path).values())
    loop.run_round(S.load(path), manual={"sets": [{"gain": 2}]})
    everywhere = {f.read_bytes() for f in tmp_path.rglob("G*.csv")}
    assert had <= everywhere and len(everywhere) == 8, sorted(str(f.relative_to(tmp_path)) for f in tmp_path.rglob("G*.csv"))
    for k in (1, 2):
        web.post("/api/sweeps/launcher/merge", json={"study_path": path, "round": k})
    t = _table(path)
    assert t.groupby("round").size().to_dict() == {1: 6, 2: 2} and (t.state == "done").all() and t.written_at.nunique() == 8


def test_an_earlier_round_read_again_takes_no_row_of_a_later_one(tmp_path):
    """17: *Empty it* in one folder for every round, then *Read the results now* on round 1: round 2's files came in as rows of no run - 47 against 44."""
    path = study(tmp_path, clean="always")
    loop.run_round(S.load(path))
    loop.run_round(S.load(path), manual={"sets": [{"gain": 4}, {"gain": 5}]})
    rows = _table(path)
    r = web.post("/api/sweeps/launcher/merge", json={"study_path": path, "round": 1}).json()
    assert (r["back"], r["unmatched"], r["kept"]["n"]) == (6, 0, 6), r
    assert _table(path).equals(rows) and len(rows) == 10
