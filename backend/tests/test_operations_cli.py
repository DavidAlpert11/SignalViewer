"""`signalviewer-cli operations`: made from the cards, so it lists and makes what Create does (signalviewer/operate.py)."""
import csv
import json
import os

import numpy as np
import pytest

from signalviewer.cli import main
from svcore.operations import CARDS

RUN = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "run_012.csv")


def _read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    return rows[0], np.array([[float(x) if x else np.nan for x in r] for r in rows[1:]])


def test_the_list_and_ones_options(capsys):
    assert main(["operations"]) == 0
    said = capsys.readouterr().out
    assert all(f"  {op} " in said for op in CARDS)
    assert main(["operations", "lowpass"]) == 0 and "--set cutoff=NUMBER  Cut-off (Hz); default: 10" in capsys.readouterr().out
    assert main(["operations", "--op", "mean"]) == 0 and "alignment=linear|nearest" in capsys.readouterr().out
    assert main(["operations", "--json"]) == 0
    assert [c["id"] for c in json.loads(capsys.readouterr().out)["operations"]] == list(CARDS)


@pytest.mark.parametrize("op", list(CARDS))
def test_every_operation_makes_a_file(op, tmp_path, capsys):
    out = str(tmp_path / "made.csv")
    assert main(["operations", RUN, "--op", op, "--signals", "RPM" if CARDS[op].takes == "one" else "RPM,Speed", "--out", out, "--json"]) == 0
    made = json.loads(capsys.readouterr().out)
    head, rows = _read(out)
    assert made["rows"] == len(rows) > 5000 and len(made["made"]) == len(head) - 1 == (2 if CARDS[op].components else 1)
    assert np.isfinite(rows[:, 1:]).any()


def test_its_options_and_the_same_numbers_as_the_app(tmp_path, capsys):
    from signalviewer import load
    from svcore.analysis import compute
    out = str(tmp_path / "made.csv")
    assert main(["operations", RUN, "--op", "lowpass", "--signals", "RPM, Speed", "--set", "cutoff=2", "--out", out]) == 0
    assert "lowpass(RPM, 2 Hz)" in capsys.readouterr().out
    want = compute("lowpass", [load(RUN).signal("RPM")], {"cutoff": 2})[1]
    assert _read(out)[1][:, 1] == pytest.approx(want, rel=1e-6)
    assert main(["operations", RUN, "--op", "derivative", "--signals", "RPM", "--set", "update=Gear", "--out", out, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["made"][0]["params"]["update"] == {"flag": True}


@pytest.mark.parametrize("args, said", [
    (["nope"], "No operation 'nope'"), ([RUN, "--op", "smooth", "--signals", "RPM", "--set", "cutoff=1", "--out", "x.csv"], "smooth takes seconds="),
    ([RUN, "--op", "smooth", "--signals", "RPM", "--set", "seconds=a", "--out", "x.csv"], "a number is needed"),
    ([RUN, "--op", "unwrap", "--signals", "RPM", "--set", "angle_unit=turn", "--out", "x.csv"], "use deg or rad"),
    ([RUN, "--op", "smooth"], "needs --signals"), ([RUN, "--op", "smooth", "--signals", "RPM", "--out", "x.txt"], "--out must end with"),
    ([RUN, "--op", "sub", "--signals", "RPM", "--out", "x.csv"], "takes exactly two signals"), ([RUN, "--signals", "RPM"], "Which operation")])
def test_what_is_wrong_is_said(args, said, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["operations", *args]) == 1
    assert said in capsys.readouterr().err
