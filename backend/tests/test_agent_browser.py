"""AG9: an exported page looked at as its reader will - a headless Chrome / Edge / Chromium draws it (snapshot,
--check on map / plot / report): drawn or blank, its script errors. Skipped where no browser is installed."""
import json
import os

import numpy as np
import pytest

from signalviewer import browser, mcp
from signalviewer.cli import main

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples")
pytestmark = pytest.mark.skipif(browser.find() is None, reason="no Chrome / Edge / Chromium on this computer")


def test_a_blank_page_and_a_broken_script_are_told(tmp_path, capsys):
    blank = tmp_path / "blank.html"
    blank.write_text("<html><body></body></html>", encoding="utf-8")
    assert main(["snapshot", str(blank), "--json"]) == 1
    d = json.loads(capsys.readouterr().out)
    assert d["blank"] and not d["ok"] and os.path.isfile(d["out"])
    broken = tmp_path / "broken.html"
    broken.write_text("<html><body><h1>A title</h1><script>nothing.here()</script></body></html>", encoding="utf-8")
    assert main(["snapshot", str(broken), "--json"]) == 1
    assert any("nothing" in e for e in json.loads(capsys.readouterr().out)["errors"])


def test_the_map_page_is_drawn(tmp_path, capsys):
    out = tmp_path / "lanes.html"
    assert main(["map", os.path.join(EX, "ardupilot_lanes.csv"), "--out", str(out), "--check", "--json"]) == 0
    c = json.loads(capsys.readouterr().out)["check"]
    assert c["ok"] and c["colours"] > 200 and c["out"].endswith("lanes.check.png")     # tiles, tracks: many colours


def test_a_plot_page_and_a_report_are_drawn(tmp_path, capsys):
    p = tmp_path / "rpm.html"
    assert main(["plot", os.path.join(EX, "run_012.csv"), "--signals", "RPM", "--out", str(p), "--check", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["check"]["ok"]
    r = tmp_path / "pump.html"
    assert main(["report", "--auto", os.path.join(EX, "bench", "pump_run_08.parquet"), "--out", str(r), "--check", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["check"]["ok"]


def test_a_picture_is_looked_at_as_it_is(tmp_path):
    from PIL import Image
    p = tmp_path / "grey.png"
    Image.fromarray(np.full((50, 80, 3), 200, dtype=np.uint8)).save(p)
    assert browser.look(str(p))["blank"]


def test_the_mcp_tool_answers_the_page_as_a_picture(tmp_path):
    out = tmp_path / "lanes.html"
    r = mcp.call("map", {"file": os.path.join(EX, "ardupilot_lanes.csv"), "out": str(out), "check": True})
    assert not r["isError"] and [c["type"] for c in r["content"]] == ["text", "image"]
