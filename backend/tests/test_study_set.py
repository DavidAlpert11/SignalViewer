"""E3: `study-set --set` checks the whole changed study against the schema; a refusal leaves the file byte for byte.
`study-loop` runs the user's programs only with their yes."""
import glob
import json
import os
import sys

import pytest
from study_clock import no_waiting  # noqa: F401

from signalviewer.cli import main
from svcore import study as studies
from svcore import study_check

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")


@pytest.fixture
def path(tmp_path):
    p = tmp_path / "s.svstudy.json"
    p.write_bytes(json.dumps({"version": 1, "name": "s", "tables": [{"id": "T1", "paths": []}], "shared": [{"name": "Kp"}],
                              "search": {"params": {"Kp": {"values": [1, 2]}}}, "my_note": "kept",
                              "launcher": {"submit": [sys.executable, "-c", "open('ran', 'w')"]}}).encode())
    return str(p)


def test_the_packaged_schema_is_the_documented_one():
    with open(os.path.join(ROOT, "docs", "dev", "study.schema.json"), encoding="utf-8") as a, open(study_check.SCHEMA, encoding="utf-8") as b:
        assert a.read() == b.read()


@pytest.mark.parametrize("change, says", [
    ("next.stratgy=pool", ["next.stratgy", "next.strategy", "--strategy"]),
    ("next.strategy=clever", ["next.strategy", "--strategy"]),
    ("next.batch=many", ["next.batch", "whole number", "--batch"]),
    ("tables.0.id=T2", ["tables is a list"]),
    ("history=[]", ["never by hand"]),
    ("nxt.batch=4", ["nxt", "next"]),
    ("next.batch.size=4", ["next.batch", "whole number"]),
    ("not_counted=[0]", ["not_counted.0", "at least 1"]),
])
def test_a_wrong_change_is_refused(path, capsys, change, says):
    was = open(path, "rb").read()
    assert main(["study-set", path, "--set", change]) == 1
    err = capsys.readouterr().err
    assert all(w in err for w in says), err
    assert open(path, "rb").read() == was


def test_a_right_change_is_made_and_unknown_fields_stay(path):
    assert main(["study-set", path, "--set", "next.genetic.population=40", "--set", "next.batch=4"]) == 0
    d = json.load(open(path, encoding="utf-8"))
    assert d["next"]["genetic"]["population"] == 40 and d["next"]["batch"] == 4 and d["my_note"] == "kept"


def test_a_flag_that_changes_one_number_is_written(path, capsys):
    assert main(["study-set", path, "--batch", "9"]) == 0
    assert json.load(open(path, encoding="utf-8"))["next"]["batch"] == 9 and "9 sets" in capsys.readouterr().out


def test_every_flag_writes_a_study_that_fits(path):
    for args in (["--strategy", "genetic"], ["--stop-rounds", "3"], ["--run-on", "pc", "--workers", "2"], ["--run-on", "wrapper", "--command", "a.exe {{params_files}}"],
                 ["--run-on", "farm"], ["--mc", "5", "--mc-adaptive", "3,40"], ["--space", "Kp=1:1:4"], ["--start-pick", "spread", "--start-n", "4"],
                 ["--clean", "always"], ["--merge-by", "app"], ["--judge", "mean"]):
        assert main(["study-set", path, *args]) == 0, args
    d = json.load(open(path, encoding="utf-8"))
    assert [p for p in study_check.problems(d) if p[0] != "my_note"] == []


def test_the_examples_fit():
    files = glob.glob(os.path.join(ROOT, "examples", "**", "*.svstudy.json"), recursive=True)
    assert files
    for f in files:
        assert study_check.problems(json.load(open(f, encoding="utf-8"))) == [], f
        assert study_check.problems(studies.to_dict(studies.load(f))) == [], f


def test_the_loop_needs_a_yes(path, capsys, monkeypatch):
    monkeypatch.setattr("sys.stdin", open(os.devnull))
    was = open(path, "rb").read()
    assert main(["study-loop", path, "--local", "--max-rounds", "1"]) == 1
    got = capsys.readouterr()
    assert "--yes" in got.err and "open('ran', 'w')" in got.out
    assert open(path, "rb").read() == was and not os.path.exists(os.path.join(os.path.dirname(path), "ran"))
