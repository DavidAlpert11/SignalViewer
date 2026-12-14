"""T11b: one report per file from a template, from the command line (no server):
    python -m pytest backend/tests/test_batch_reports.py"""
import json
import os

import pytest

import app.prefs as prefs
from signalviewer.cli import main

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples")
TPL = {"version": 2, "id": "speed-rpm", "name": "Speed and RPM", "slots": [{"id": "main", "name": "File"}],
       "tabs": [{"name": "Drive", "rows": 2, "cols": 1, "plots": [
           {"title": "Speed", "signals": [{"name": "Speed", "color": "#3D8BFD"}]},          # loose: finds "Speed [km/h]"
           {"title": "RPM", "signals": [{"name": "RPM"}], "caption": "engine"}]}]}


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path))
    monkeypatch.setattr(prefs, "TEMPLATE_DIR", str(tmp_path / "templates"))
    os.makedirs(tmp_path / "templates")
    with open(tmp_path / "templates" / "speed-rpm.json", "w", encoding="utf-8") as f:
        json.dump(TPL, f)
    return tmp_path


def run(capsys, *args):
    rc = main(list(args))
    out = capsys.readouterr()
    return rc, out.out, out.err


def test_one_report_per_file(tmp_path, capsys):
    bad = tmp_path / "bad.csv"
    bad.write_text("not,a\nrecording\n")
    out = tmp_path / "reports"
    rc, so, se = run(capsys, "report", "--template", "speed and rpm", "--out", str(out), "--json",
                     os.path.join(EX, "run_01[23].csv"), os.path.join(EX, "uav_flight.csv"), str(bad))
    assert rc == 1                                   # AUTO-4: bad.csv could not be read - a CI step must fail
    res = {os.path.basename(r["file"]): r for r in json.loads(so)}
    assert set(res) == {"run_012.csv", "run_013.csv", "uav_flight.csv", "bad.csv"}           # the wildcard was expanded
    for n in ("run_012.csv", "run_013.csv"):
        assert res[n]["plots"] == 2 and res[n]["missing"] == [] and os.path.isfile(res[n]["report"])
        html = open(res[n]["report"], encoding="utf-8").read()
        assert "Speed and RPM" in html and "engine" in html and "Speed [km/h]" in html
    assert "error" in res["uav_flight.csv"] and "report" not in res["uav_flight.csv"]       # nothing it asks for
    assert "error" in res["bad.csv"]
    assert "skip" in se


def test_builtin_template_by_name_and_pdf(tmp_path, capsys):
    pytest.importorskip("pypdf")
    from pypdf import PdfReader
    out = tmp_path / "r"
    rc, so, _ = run(capsys, "report", "--template", "ArduPilot · Attitude", "--format", "pdf", "--out", str(out),
                    os.path.join(EX, "uav_flight.csv"))
    assert rc == 0 and "1 of 1" in so
    pdf = PdfReader(str(out / "uav_flight.pdf"))
    assert len(pdf.pages) >= 3 and "ATT.Roll" in "".join(p.extract_text() for p in pdf.pages)


def test_template_from_a_json_file(tmp_path, capsys):
    p = tmp_path / "mine.json"
    p.write_text(json.dumps({"templates": [{**TPL, "id": "x", "name": "From file"}]}))      # an export file
    rc, so, _ = run(capsys, "report", "--template", str(p), "--out", str(tmp_path / "o"), os.path.join(EX, "run_014.csv"))
    assert rc == 0 and os.path.isfile(tmp_path / "o" / "run_014.html")


def test_errors_say_what_to_do(tmp_path, capsys):
    rc, _, se = run(capsys, "report", "--template", "Quick look", "--out", str(tmp_path), os.path.join(EX, "run_012.csv"))
    assert rc == 1 and "own tabs" in se
    rc, _, se = run(capsys, "report", "--template", "ArduPilot", "--out", str(tmp_path), os.path.join(EX, "run_012.csv"))
    assert rc == 1 and "Did you mean" in se and "ArduPilot · Attitude" in se
    rc, so, _ = run(capsys, "templates", "--json")
    names = [t["name"] for t in json.loads(so)]
    assert "Speed and RPM" in names and "ArduPilot · Full review" in names


def test_exit_code_only_skipped_or_missing_files(tmp_path, capsys):
    """AUTO-4: a file without the template's signals is skipped (0); a file that is not there fails (1)."""
    rc, so, _ = run(capsys, "report", "--template", "speed and rpm", "--out", str(tmp_path / "a"),
                    os.path.join(EX, "run_012.csv"), os.path.join(EX, "uav_flight.csv"))
    assert rc == 0 and "1 of 2" in so
    rc, so, se = run(capsys, "report", "--template", "speed and rpm", "--out", str(tmp_path / "b"),
                     os.path.join(EX, "run_012.csv"), str(tmp_path / "nope.csv"))
    assert rc == 1 and "1 of 2" in so and "1 failed" in so and "nope.csv" in se


def test_a_template_with_its_written_report_makes_that_report(tmp_path, capsys):
    """REV B1: the written report a template carries (1.32) - of all its slots' files together, as in the app."""
    b = os.path.join(EX, "ballistics")
    files = [os.path.join(b, f) for f in ("vacuum.csv", "model_nominal.csv", "radar_track.csv", "model_with_met.csv")]
    out = tmp_path / "o"
    rc, so, se = run(capsys, "report", "--template", os.path.join(b, "lecture.template.json"), "--out", str(out), "--json", *files)
    assert rc == 0, se
    res = json.loads(so)
    assert len(res) == 1 and res[0]["files"] == files and res[0]["problems"] == []
    html = open(res[0]["report"], encoding="utf-8").read()
    assert "Exterior ballistics: a model checked against a firing" in html and "What is checked, and how" in html
    # one slot: one written report per file
    one = {**TPL, "id": "w", "name": "Written", "report": {"v": "1", "text": "# Drive\n\nThe speed:\n\n[[plot Speed]]\n"}}
    p = tmp_path / "w.json"
    p.write_text(json.dumps(one))
    rc, so, se = run(capsys, "report", "--template", str(p), "--out", str(tmp_path / "w"), "--json",
                     os.path.join(EX, "run_012.csv"), os.path.join(EX, "run_013.csv"))
    assert rc == 0, se
    assert sorted(os.listdir(tmp_path / "w")) == ["run_012.html", "run_012.results.json", "run_013.html", "run_013.results.json"]
    assert "The speed:" in (tmp_path / "w" / "run_012.html").read_text(encoding="utf-8")
