"""What a colleague found on another PC, six weeks later (docs/dev/reviews/sf/colleague.md): a round that fails whole, a
program that is not there or changed, one star everywhere, a study that travels with its program, what is sent to others."""
import json
import os
import shutil
import sys

import pytest
from fastapi.testclient import TestClient

from svcore import counted, loop, study_advice
from svcore import launcher as L
from svcore import study as S
from svcore import sweeps_common as C
from test_final_table import _best as _both_best
from test_returned_rows import PROGRAM, _again, _how, _study, _table


def _run(s, *az):
    return loop.run_round(_again(s), clean=True, manual={"sets": [{"azimuth": a, "distance": 1800} for a in az]})


def _d(s):
    return json.load(open(s.path))


# ------------------------------------------------------------------ 1: every run of a round fails

def test_a_round_that_fails_whole_leaves_the_study_alive(tmp_path):
    s = _study(tmp_path)
    s.tables[0].constraints = ["miss <= 30"]
    S.save(s)
    _run(s, 40, 58)
    _how(tmp_path, fails=[50.0, 70.0])
    with pytest.raises(L.LauncherError, match="No run of round 2"):
        _run(s, 50, 70)
    r = C.rank(_again(s))
    assert r["computed_on"]["failed"] == 2 and _both_best(s)["azimuth"] == 58
    assert loop.progress(_again(s))["round"] == 2
    _how(tmp_path)
    assert _run(s, 60)["status"]["counts"]["done"] == 1 and _both_best(s)["azimuth"] == 60


def test_a_first_round_that_fails_whole_says_so(tmp_path):
    s = _study(tmp_path, how={"fails": [40.0, 60.0]})
    with pytest.raises(L.LauncherError):
        _run(s, 40, 60)
    r = C.rank(_again(s))
    assert not any(x["feasible"] for x in r["rows"]) and r["computed_on"]["failed"] == 2 and L.whole_table(_again(s), "T1")


# ------------------------------------------------------------------ 2: the program is not there

@pytest.mark.parametrize("command, folder", [
    (["{{study_dir}}/bin/Program", "-o", "{{results_dir}}"], None), (["Program", "-o", "{{results_dir}}"], "{{study_dir}}/bin"),
    (["Program", "-o", "{{results_dir}}"], "/no/such/folder"), ([sys.executable, "gone.py", "-o", "{{results_dir}}"], "{{study_dir}}"),
    (["NoSuchProgram_x", "-o", "{{results_dir}}"], None)])
def test_a_missing_program_stops_the_round(tmp_path, command, folder):
    s = _study(tmp_path, command=[*command, "-per", "{{run_index}}", "-perdata", "{{param_count}}", "{{param_pairs}}"],
               **({"workdir": {"folder": folder}} if folder else {}))
    assert loop.command_preview(s)["problems"]
    with pytest.raises(L.LauncherError) as e:
        loop.run_round(_again(s))
    assert e.value.code == "not_ready" and e.value.info["checks"][0]["code"] in ("program_not_found", "program_folder_gone")
    assert not _again(s).history and not (tmp_path / "next").exists()
    from signalviewer.cli import main
    assert main(["study-loop", s.path, "--yes", "--max-rounds", "1"]) == 1
    loop.write_next(_again(s))                           # a round only written, then *Run them*
    with pytest.raises(L.LauncherError, match="on this PC"):
        L.submit(_again(s))
    assert not (tmp_path / "next" / "round_1" / "submit.json").exists()


# ------------------------------------------------------------------ 3: one star

def test_a_round_not_counted_has_no_star_anywhere(tmp_path):
    s = _study(tmp_path)
    _run(s, 40, 59)
    _run(s, 45, 50)
    assert loop.progress(_again(s))["best"]["values"]["azimuth"] == 59
    s = _again(s)
    S.set_round_choice(s, "not_counted", 1, True)
    S.save(s)
    p = loop.progress(_again(s))
    assert p["best"]["values"]["azimuth"] == 50 == _both_best(s)["azimuth"] and p["best"]["score"] == 10
    assert [(x["round"], x["best"], x.get("counted", True)) for x in p["points"]] == [(1, None, False), (2, 10, True)]
    assert loop.points(_again(s))[0]["best"] == 1            # what the round wrote stays: counted again, it is back
    S.set_round_choice(s, "not_counted", 1, False)
    S.save(s)
    assert [x["best"] for x in loop.progress(_again(s))["points"]] == [1, 1]


# ------------------------------------------------------------------ 4: the program changed

def _warned(s):
    return [w for w in C.rank(_again(s))["warnings"] if w["code"] == "program_changed"]


def test_a_program_changed_between_rounds_is_said(tmp_path):
    s = _study(tmp_path)
    prog = tmp_path / "program.py"
    _run(s, 40, 58)
    ran = _d(s)["history"][0]["program"]
    assert ran["name"] == "program.py" and ran["size"] == prog.stat().st_size and len(ran["sha256"]) == 64 and str(tmp_path) not in json.dumps(ran)
    os.utime(prog, (1e9, 1e9))
    _run(s, 50)
    assert _warned(s) == []                                  # touched, the same bytes
    prog.write_text(PROGRAM + "\n# another formula\n")
    t = loop.try_run(_again(s))
    assert t["warnings"] == [{"code": "program_changed", "round": None, "was_round": 2}] and t["program"]["sha256"] != ran["sha256"]
    _run(s, 70)
    w = _warned(s)[0]
    assert (w["round"], w["was_round"]) == (3, 2) and w["fix"] == {"code": "not_count", "args": {"rounds": [1, 2]}}
    assert any("The program changed between round 2 and round 3" in x for x in counted.said(C.rank(_again(s))))
    s = _again(s)
    for k in w["fix"]["args"]["rounds"]:
        S.set_round_choice(s, "not_counted", k, True)
    S.save(s)
    assert _warned(s) == []


# ------------------------------------------------------------------ 5: the study and its program copied together

@pytest.mark.parametrize("bin_, kept", [("proj/study/bin", "{{study_dir}}/bin"), ("proj/bin", "{{study_dir}}/../bin"), ("far/away/bin", None)])
def test_the_programs_folder_goes_with_the_study(tmp_path, bin_, kept):
    from app.main import app
    b = tmp_path / bin_
    b.mkdir(parents=True)
    (tmp_path / "proj" / "study").mkdir(parents=True, exist_ok=True)
    d = {"version": 1, "name": "x", "tables": [{"id": "T1", "paths": []}], "launcher": {"submit": ["Program"], "workdir": {"folder": str(b)}}}
    p = str(tmp_path / "proj" / "study" / "x.svstudy.json")
    r = TestClient(app).post("/api/sweeps/study/save", json={"path": p, "study": d}).json()
    assert r["study"]["launcher"]["workdir"]["folder"] == (kept or str(b))
    s = S.load(p)
    assert L.program_dir(s) == str(b)
    if kept:
        shutil.copytree(tmp_path / "proj", tmp_path / "copy")
        assert L.program_dir(S.load(p.replace("proj", "copy"))) == str(b).replace("proj", "copy")
    # a file of before keeps what it says
    open(p, "w").write(json.dumps(d))
    r = TestClient(app).post("/api/sweeps/study/save", json={"path": p, "study": {**d, "name": "y"}, "base": d}).json()
    assert r["study"]["launcher"]["workdir"]["folder"] == str(b) and r["study"]["name"] == "y"


# ------------------------------------------------------------------ 6: what is sent to others

def test_the_best_alone_says_what_it_is_and_the_report_names_no_folder(tmp_path):
    import openpyxl
    from app.main import app
    from app.routes.sweeps_report import provenance
    s = _study(tmp_path)
    s.tables[0].constraints = ["miss <= 30"]
    S.save(s)
    _run(s, 40, 58)
    c = TestClient(app)
    path = L.whole_table(_again(s), "T1")
    o = c.post("/api/sweep/open", json={"path": path}).json()
    q = {"roles": {"azimuth": "param", "distance": "param", "miss": "output"}, "goal": {"column": "miss", "direction": "min"},
         "conditions": [{"column": "miss", "op": "<=", "value": 30}]}
    out = str(tmp_path / "best.xlsx")
    r = c.post("/api/sweep/best/export", json={"id": o["id"], "question": q, "path": out})
    assert r.status_code == 200, r.text
    wb = openpyxl.load_workbook(out)
    about = {k.value: v.value for k, v in wb.worksheets[1].iter_rows(min_row=2)}
    assert wb.sheetnames[1] == "About" and about["Study"] == "study" and "miss" in about["Goal"] and "smallest" in about["Direction"]
    assert "30" in about["Limits"] and about["Computed on"].startswith("Computed on round 1: 2 of 2 runs")
    lines = provenance(o["id"])
    assert "SHA-256" in lines[0] and lines[0].startswith("collected_T1.csv - ") and str(tmp_path) not in " ".join(lines)
