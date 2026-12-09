"""The command line's report (app/autoreport.py): the automatic report's text is the page's (one fixture, written
by the page's test and read by both), a written report's references, the files it makes; the words copied from the
page's strings are current."""
import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from app import autoreport
from app.store import Store

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def test_the_automatic_text_is_the_one_the_page_writes():
    with open(os.path.join(HERE, "data", "auto_text.json"), encoding="utf-8") as f:
        cases = json.load(f)
    assert len(cases) >= 16
    for c in cases:
        assert autoreport.auto_text(c["scan"], c["lang"], c["kind"]) == c["text"], (c["name"], c["kind"], c["lang"])


def test_for_a_file_nobody_writes_in_there_are_no_prompts_and_no_empty_conclusion():
    scan = {"files": [{"id": "a", "name": "a.csv"}], "pairs": [], "objects": [], "states": [], "tracks": 0}
    text = autoreport.auto_text(scan, "en", for_file=True)
    assert "Write " not in text and "Conclusion" not in text and "[[health | quiet]]" in text


def test_the_servers_words_are_the_pages():
    """app/report_words.py is written from the page's strings: `python tools/report_words.py` after changing one."""
    assert subprocess.run([sys.executable, os.path.join(ROOT, "tools", "report_words.py"), "--check"]).returncode == 0


@pytest.fixture()
def runs(tmp_path):
    """Six bench runs: in two of them the supply is low - and only there the temperature climbs."""
    paths = []
    t = np.arange(0, 20, 0.02)
    rng = np.random.default_rng(5)
    for k in range(6):
        low = k in (1, 4)
        supply = (22.0 if low else 28.0) + 0.1 * k + rng.normal(0, 0.02, len(t))
        temp = 40 + (30 if low else 6) * (1 - np.exp(-t / 6)) + rng.normal(0, 0.05, len(t))
        flow = 5 + 0.3 * np.sin(t + k) + rng.normal(0, 0.02, len(t))
        p = tmp_path / ("bench_%d.csv" % (k + 1))
        pd.DataFrame({"time": t, "Supply [V]": supply, "Temp [C]": temp, "Flow": flow}).to_csv(p, index=False)
        paths.append(str(p))
    return paths


def _open(paths):
    st = Store()
    return st, [st.open_file(p).id for p in paths]


def test_a_written_report_parts_plots_and_values_and_what_only_the_app_can_fill(runs):
    st, rids = _open(runs[:2])
    text = "# Bench\n\n[[overview | table]]\n\n[[plot Temp, Flow | 2..8]]\n\nPeak {{ max(Temp) :.1f }} C, `[[not this]]`\n\n[[notes]]\n\n[[plot Nope]]\n"
    body, items, problems = autoreport.prepare(st, text, rids, "en")
    assert [it["kind"] for it in items] == ["part", "plots", "value", "error", "error"]
    assert "`[[not this]]`" in body                                   # code is left as written
    assert items[1]["plots"][0]["range"] == [2.0, 8.0] and len(items[1]["plots"][0]["signals"]) == 4     # both files' lines
    assert items[2]["expr"] == "max(v0)" and items[2]["sources"] == [rids[0] + "/Temp [C]"] and items[2]["fmt"] == ".1f"
    assert "session in the app" in items[3]["error"] and "Nope" in items[4]["error"] and len(problems) == 2


def test_a_signal_name_with_brackets_is_a_reference(runs):
    st, rids = _open(runs[:1])
    _body, items, _ = autoreport.prepare(st, "[[runs max VIBE[0].Clip > 3]] and [[tracking]] [[states]]", rids)
    assert [(it["part"], it["arg"]) for it in items] == [("runs", "max VIBE[0].Clip > 3"), ("tracking", ""), ("states", "")]


def test_the_automatic_report_of_several_runs_says_what_sets_the_different_ones_apart(runs, tmp_path):
    st, rids = _open(runs)
    out = str(tmp_path / "out" / "bench.html")
    res = autoreport.make(st, rids, out, lang="en")
    page = open(out, encoding="utf-8").read()
    assert res["report"] == out and res["parts"] >= 8 and not res["problems"]
    assert "The runs side by side" in page and "What sets the different runs apart" in page
    assert "Supply [V]" in page and "all below" in page               # the low supply is what the hot runs share
    assert "bench_2.csv, bench_5.csv" in page


def test_the_command_line_one_report_of_all_or_one_per_file_and_a_written_one(runs, tmp_path, capsys):
    from signalviewer.cli import main
    one = str(tmp_path / "all.html")
    assert main(["report", "--auto", *runs, "--out", one]) == 0 and os.path.getsize(one) > 10_000
    each = str(tmp_path / "each")
    assert main(["report", "--auto", *runs[:2], "--out", each, "--lang", "he"]) == 0
    assert sorted(os.listdir(each)) == ["bench_1.html", "bench_2.html"]
    doc = tmp_path / "mine.md"
    doc.write_text("# Mine\n\n[[runs max Temp > 60]]\n\nPeak {{ max(Temp) :.0f }}\n", encoding="utf-8")
    pdf = str(tmp_path / "mine.pdf")
    assert main(["report", "--doc", str(doc), *runs, "--out", pdf]) == 0
    with open(pdf, "rb") as f:
        assert f.read(5) == b"%PDF-"
    assert main(["report", *runs, "--out", each]) == 1                 # neither --template nor --auto / --doc: said
    assert main(["report", "--auto", str(tmp_path / "missing.csv"), "--out", str(tmp_path / "x.html")]) == 1
    # a notes file among the recordings (a wildcard over a folder): skipped by name, the report is of the rest
    notes = tmp_path / "README.md"
    notes.write_text("notes", encoding="utf-8")
    capsys.readouterr()
    rest = str(tmp_path / "rest.html")
    assert main(["report", "--runs", str(notes), *runs, "--out", rest]) == 0 and os.path.getsize(rest) > 10_000
    err = capsys.readouterr().err
    assert "skip %s" % notes in err and "%d files" % len(runs) in err
    assert main(["report", "--auto", str(notes), "--out", str(tmp_path / "y.html")]) == 1


def test_why_on_a_table_from_the_command_line(tmp_path, capsys):
    from signalviewer.cli import main
    rng = np.random.default_rng(1)
    n = 40
    wind = rng.uniform(0, 10, n)
    df = pd.DataFrame({"kp": rng.uniform(1, 2, n), "wind": wind, "site": np.where(wind > 7, "ridge", "field"),
                       "overshoot": np.where(wind > 7, 12.0, 2.0) + rng.normal(0, 0.3, n)})
    p = tmp_path / "table.csv"
    df.to_csv(p, index=False)
    assert main(["why", str(p), "--result", "overshoot"]) == 0
    out = capsys.readouterr().out
    assert "overshoot falls into two groups" in out and "| wind |" in out and "| site | ridge | field |" in out
    assert out.index("| wind |") < out.index("| kp |") if "| kp |" in out else True
    assert main(["why", str(p), "--result", "overshoot", "--rule", "> 5", "--json"]) == 0
    got = json.loads(capsys.readouterr().out)
    assert sum(1 for d in got["odd"] if d) == int((wind > 7).sum()) and got["found"][0]["name"] in ("wind", "site")
    assert main(["why", os.path.join(ROOT, "examples", "sweeps", "drone_tuning.csv"), "--result", "crashed", "--rule", "== 1"]) == 0
    out = capsys.readouterr().out                                      # a corner of the parameters: one value each, counted together
    assert "| kp_roll | 0.1 |" in out and "one value (20 % of the others have it)" in out
    assert "Together: every one of the different rows has kp_roll = 0.1, filter_hz = 40" in out and "only 5 of the other 806" in out
    assert main(["why", str(p), "--result", "nothing"]) == 2
    html = str(tmp_path / "why.html")
    assert main(["why", str(p), "--result", "overshoot", "--out", html]) == 0 and "wind" in open(html, encoding="utf-8").read()


def test_a_checks_file_made_for_other_recordings_is_no_requirements_section(tmp_path):
    """A checks.json beside other recordings: one it names no signal of gets no Requirements heading (it said
    "No checks file" under it); one it judges still does."""
    from app.reportparts import scan
    t = np.arange(0, 10, 0.1)
    pd.DataFrame({"time": t, "Altitude": t}).to_csv(tmp_path / "flight.csv", index=False)
    pd.DataFrame({"time": t, "Temp": t}).to_csv(tmp_path / "bench.csv", index=False)
    (tmp_path / "checks.json").write_text(json.dumps({"checks": [{"name": "Temp below 5", "signal": "Temp", "hi": 5}]}))
    st = Store()
    a, b = st.open_file(str(tmp_path / "flight.csv")).id, st.open_file(str(tmp_path / "bench.csv")).id
    assert scan(st, [a])["checks"] == 0 and "[[requirements]]" not in autoreport.auto_text(scan(st, [a]))
    assert scan(st, [b])["checks"] == 1 and "[[requirements]]" in autoreport.auto_text(scan(st, [b]))


def test_a_small_file_has_no_empty_sections_in_the_automatic_report(tmp_path):
    """Nothing to check, no scenario, no moments: the headings were there over "Nothing to check" / "Nothing special"."""
    t = np.arange(0, 2, 0.1)
    p = tmp_path / "tiny.csv"
    pd.DataFrame({"t": t, "a": np.sin(t), "b": np.cos(t) * 3}).to_csv(p, index=False)
    out = tmp_path / "r.html"
    st, ids = _open([str(p)])
    autoreport.make(st, ids, str(out))
    html = out.read_text(encoding="utf-8")
    assert "The recording" in html
    for gone in ("The automatic check", "The scenario", "Special moments", "Nothing special found", "Nothing to check"):
        assert gone not in html, gone
    # a part written by hand still says it has nothing
    autoreport.make(st, ids, str(tmp_path / "w.html"), doc="# T\n\n## M\n\n[[moments]]\n")
    assert "Nothing special found" in (tmp_path / "w.html").read_text(encoding="utf-8")
