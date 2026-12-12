"""AG2: the command line for scripts and AI agents - info (+unit, rate, kind), stats, when, overview, plot,
describe, --version and the JSON error contract."""
import json
import os

import pytest

from signalviewer.cli import build_parser, describe_parser, main

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples")
RUN = os.path.join(EX, "run_012.csv")


def _json(capsys):
    return json.loads(capsys.readouterr().out)


def test_info_json_keeps_the_old_fields_and_adds_new_ones(capsys):
    assert main(["info", RUN, "--json"]) == 0
    d = _json(capsys)
    r = {x["name"]: x for x in d["signals"]}
    assert set(r["RPM"]) >= {"name", "samples", "start", "end", "unit", "rate", "kind", "min", "max"}
    assert r["DriveMode"]["kind"] == "text" and r["DriveMode"]["values"][0] == "IDLE"
    assert main(["info", RUN, "--match", "*speed*", "--json"]) == 0
    assert [x["name"] for x in _json(capsys)["signals"]] == ["Speed [km/h]"]


def test_stats_json(capsys):
    assert main(["stats", RUN, "--signals", "RPM, speed", "--t0", "10", "--t1", "20", "--json"]) == 0
    d = _json(capsys)
    assert [s["name"] for s in d["signals"]] == ["RPM", "Speed [km/h]"]
    assert d["signals"][0]["t_max"] <= 20 and d["signals"][0]["samples"] == 1001


def test_when_exit_codes(capsys):
    assert main(["when", RUN, '{DriveMode} == "CRUISE"', "--json"]) == 0
    assert _json(capsys)["count"] == 3
    assert main(["when", RUN, "RPM > 99999"]) == 3


def test_overview_and_plot(capsys, tmp_path):
    assert main(["overview", RUN, "--json"]) == 0
    assert _json(capsys)["phaseSignal"] == "DriveMode"
    out = tmp_path / "p.png"
    assert main(["plot", RUN, "--signals", "RPM,Gear", "--panels", "--out", str(out), "--json"]) == 0
    assert _json(capsys)["out"] == str(out) and out.stat().st_size > 1000


def test_an_error_is_json_on_stdout_with_json(capsys):
    assert main(["stats", RUN, "--signals", "Nope", "--json"]) == 1
    out, err = capsys.readouterr()
    assert json.loads(out)["exit"] == 1 and "Nope" in json.loads(out)["error"] and "error:" in err
    assert main(["stats", RUN, "--signals", "Nope"]) == 1
    assert capsys.readouterr().out == ""                     # without --json stdout stays empty


def test_an_error_said_by_a_command_is_json_too(capsys):
    assert main(["report", RUN, "--out", "x.html", "--json"]) == 1      # no --template / --auto / --doc
    assert "report needs" in json.loads(capsys.readouterr().out)["error"]


def test_version(capsys):
    with pytest.raises(SystemExit) as e:
        main(["--version"])
    assert e.value.code == 0
    from app.version import __version__
    assert __version__ in capsys.readouterr().out


def test_describe_lists_every_command_and_flag(capsys):
    assert main(["describe", "--json"]) == 0
    d = _json(capsys)
    names = [c["name"] for c in d["commands"]]
    assert {"info", "stats", "when", "overview", "plot", "check", "compare", "report", "describe"} <= set(names)
    plot = next(c for c in d["commands"] if c["name"] == "plot")
    flags = {a["flag"]: a for a in plot["arguments"] if a["flag"]}
    assert flags["--signals"]["required"] and flags["--mode"]["choices"] == ["time", "fft", "xy"]
    assert flags["--panels"]["kind"] == "flag" and flags["--t0"]["kind"] == "number"
    assert "3" in d["exit_codes"] and d["schema"] == 1
    assert describe_parser(build_parser(), "when")["commands"][0]["arguments"][1]["name"] == "condition"
    assert main(["describe", "nope", "--json"]) == 1


def test_open_hands_the_files_to_the_running_app(capsys, monkeypatch):
    """AG3: `open` - the running app takes the files (as a second start hands them over)."""
    from app import instance
    got = {}
    monkeypatch.setattr(instance, "hand_over", lambda paths, timeout=3.0: got.setdefault("p", paths) is not None)
    assert main(["open", RUN, "--json"]) == 0
    d = _json(capsys)
    assert d["how"] == "running app" and got["p"] == [os.path.abspath(RUN)]


def test_open_starts_the_app_or_says_none_runs(capsys, monkeypatch):
    import subprocess

    from app import instance
    monkeypatch.setattr(instance, "hand_over", lambda paths, timeout=3.0: False)
    started = {}

    class Fake:
        def __init__(self, cmd, **kw):
            started["cmd"] = cmd
    monkeypatch.setattr(subprocess, "Popen", Fake)
    assert main(["open", RUN, "--no-start"]) == 1
    assert main(["open", RUN, "--json"]) == 0
    assert _json(capsys)["how"] == "started" and started["cmd"][-1] == os.path.abspath(RUN)
    assert started["cmd"][1].endswith("run.py")                # from the source folder: python run.py <files>
    assert main(["open", "no_such_file.csv"]) == 1
