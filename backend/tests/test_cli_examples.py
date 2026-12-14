"""FD (owner, 2026-12-14): `signalviewer-cli examples` - the examples' ids, and an example's files ready to try, from a
plain install (people and AI agents: one command to a recording, then any command on it)."""
import json
import os

from signalviewer.cli import main


def test_examples_lists_them_and_one_is_ready_to_try(capsys):
    assert main(["examples", "--json"]) == 0
    ids = [e["id"] for e in json.loads(capsys.readouterr().out)["examples"]]
    assert "ardupilot" in ids and "homework" in ids and len(ids) == len(set(ids))
    assert main(["examples", "homework", "--json"]) == 0
    got = json.loads(capsys.readouterr().out)
    assert got["id"] == "homework" and all(os.path.isfile(p) for p in got["paths"])
    assert any(p.endswith("step_measured.csv") for p in got["paths"])


def test_an_unknown_example_names_the_known_ones(capsys):
    assert main(["examples", "nope"]) != 0
    assert "ardupilot" in capsys.readouterr().err
