"""Rule R: {{results_dir}} is the round's whole folder; what the command adds after it (`{{results_dir}}\\round{{round}}`, the
owner's own line; a folder per run) is where the results are read, looked for, emptied and marked."""
import json
import os
import sys

import pytest
from study_clock import no_waiting  # noqa: F401

from svcore import command_reader, loop, study_advice
from svcore import launcher as L
from svcore import study as S
from test_returned_rows import PROGRAM, _again, _study, _table

PAIRS = ["-perdata", "{{param_count}}", "{{param_pairs}}"]


def _s(tmp, out, results="{{study_dir}}/stat", folder="", **more):
    cmd = [sys.executable, str(tmp / "program.py"), "-o", out, "-per", "{{run_index}}", *PAIRS]
    return _study(tmp, results=results, command=cmd, folder=folder, **more)


def _run(s, *az):
    return loop.run_round(_again(s), clean=True, manual={"sets": [{"azimuth": a, "distance": 1800} for a in az]})["status"]


def _there(tmp):
    return sorted(os.path.relpath(f, tmp).replace(os.sep, "/") for f in tmp.glob("stat/**/result_*.csv"))


@pytest.mark.parametrize("out", [r"{{results_dir}}\round{{round}}", "{{results_dir}}/round{{round}}"])
@pytest.mark.parametrize("results, at", [("{{study_dir}}/stat", "stat/round{k}"), ("{{study_dir}}/stat/round_{{round}}", "stat/round_{k}/round{k}")])
def test_his_line_two_rounds(tmp_path, out, results, at):
    s = _s(tmp_path, out, results)
    assert L.folders_of(s, 1)["results_dir"] == os.path.join(str(tmp_path), *at.format(k=1).split("/"))
    assert _run(s, 40, 60)["counts"]["done"] == 2 and _run(s, 70)["counts"]["done"] == 1
    assert _there(tmp_path) == [at.format(k=1) + "/result_1.csv", at.format(k=1) + "/result_2.csv", at.format(k=2) + "/result_3.csv"]
    df = _table(s)
    assert list(df["round"]) == [1, 1, 2] and list(df["azimuth"]) == [40, 60, 70] and set(df["state"]) == {"done"}
    pv = L.clean_preview(_again(s), 2)
    assert pv["files"] == 1 and pv["dirs"][0]["allowed"] and loop.clean_preview(_again(s))["files"] == 0
    checks = [x for x in study_advice.check(json.load(open(s.path)), s.path) if x["code"] == "round_twice"]
    if results.endswith("}}"):
        assert checks[0]["level"] == "info" and checks[0]["fix"]["args"]["fixes"][0]["arg"] == "{{results_dir}}"
    else:
        assert not checks


def test_a_folder_for_each_run(tmp_path):
    s = _s(tmp_path, "{{results_dir}}/run_{{run_index}}", "{{study_dir}}/stat/round_{{round}}")
    # its files all have one name: the run is known by its folder alone
    text = PROGRAM.replace('"result_%s.csv" % (int(per) + how.get("shift", 0))', '"result_x.csv"').replace("os.makedirs(out, exist_ok=True)", "")
    (tmp_path / "program.py").write_text(text)
    (tmp_path / "case.json").write_text(json.dumps({"no_inputs": True}))
    st = _run(s, 40, 60)
    assert st["counts"]["done"] == 2 and _there(tmp_path) == ["stat/round_1/run_1/result_x.csv", "stat/round_1/run_2/result_x.csv"]
    assert list(_table(s)["miss"]) == [20, 0] and L.clean_preview(_again(s), 1)["files"] == 2


def test_a_file_after_it_is_a_file(tmp_path):
    for out in ("{{results_dir}}/out_{{run_index}}.csv", "{{results_dir}}/result_{{run_index}}", "{{results_dir}}", "{{results_dir}}_x"):
        assert L.added(_s(tmp_path, out)) is None
    x = L.added(_s(tmp_path, r"{{results_dir}}\round{{round}}\out_{{run_index}}.csv"))
    assert (x.fixed, x.run) == (["round{{round}}"], [])
    s = _s(tmp_path, "{{results_dir}}")
    s.launcher.submit += ["--log", "{{results_dir}}/logs", "--work", "{{results_dir}}/tmp"]
    assert L.added(s) is None                          # the output option says where the results are


def test_what_it_adds_may_be_how_the_files_names_begin(tmp_path):
    s = _s(tmp_path, "{{results_dir}}/round{{round}}")
    d = tmp_path / "stat"
    d.mkdir()
    for n in ("round1_7.csv", "round12_7.csv", "other.csv"):
        (d / n).write_text("miss\n1\n")
    s.launcher.results.extra["pattern"] = "*.csv"
    assert [os.path.basename(f) for f in L._result_files(s, L.read_dir(s, "T1", 1))] == ["round1_7.csv"]
    assert L._in_results(str(d / "round1_7.csv"), str(d / "round1")) == "_7.csv"


def test_two_studies_and_start_over(tmp_path):
    shared = "{{study_dir}}/../stat"
    a = _s(tmp_path, r"{{results_dir}}\round{{round}}", shared, folder="a")
    _run(a, 40, 60)
    b = _s(tmp_path, r"{{results_dir}}\round{{round}}", shared, folder="b")
    _run(b, 40)
    assert _there(tmp_path) == ["stat/round1/result_1.csv", "stat/round1/result_2.csv", "stat/study/round1/result_1.csv"]
    loop.start_over(S.load(a.path))
    assert not (tmp_path / "stat" / "round1").exists() and (tmp_path / "stat" / "study" / "round1" / "result_1.csv").exists()


def test_the_line_pasted_is_understood():
    r = command_reader.read(r"Program.exe -o {{results_dir}}\round{{round}} -per {{run_index}} -perdata {{param_count}} {{param_pairs}}")
    row = next(u for u in r["understood"] if u["typed"].startswith("-o"))
    assert row["meaning"] == "results_folder" and "the round is in it already" in row["text"] and not r["unsure"]
    assert r["command"][2] == r"{{results_dir}}\round{{round}}"
    r = command_reader.read(r"Program.exe -o stat\round{{round}} -per 7 azimuth 40 wind 0")
    assert r["command"][2] == "{{results_dir}}" and r["results"]["folder"] == "{{program_dir}}/stat/round{{round}}"
