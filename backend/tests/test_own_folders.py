"""E1: a study's folders are its own - another study's rounds, or files nobody marked, are left to them; a study of
before keeps its folder. D4: a round whose runs would all write to one place is refused, with what to write instead."""
import json
import os
import sys

import pytest
from fastapi.testclient import TestClient

from svcore import launcher as L
from svcore import loop
from svcore import study as S
from svcore import sweeps_common as C
from test_returned_rows import _again, _best, _how, _study, _table


def _files(d):
    return {f: os.stat(os.path.join(d, f)).st_mtime_ns for f in sorted(os.listdir(d))}


SHARED = "{{study_dir}}/../bin/stat/round_{{round}}"


# ------------------------------------------------------------------ E1

def test_two_studies_of_one_name_one_program(tmp_path):
    """exe 1: a round in each; the first, opened again, has its files, its best and its counts."""
    a = _study(tmp_path, folder="a", results=SHARED)
    loop.run_round(a)
    d1 = L.results_dir(_again(a), "T1", 1)
    before, best = _files(d1), _best(a)
    _how(tmp_path, plus=100)
    b = _study(tmp_path, folder="b", results=SHARED, how={"plus": 100})
    seen = loop.command_preview(_again(b))
    moved = seen["folders"]["moved"]
    assert moved[0]["code"] == "folder_taken" and moved[0]["by"] == "study"
    out = loop.run_round(_again(b), clean=True)
    d2 = L.results_dir(_again(b), "T1", 1)
    assert d2 != d1 and os.path.basename(os.path.dirname(d2)) == "study" and len(_table(b)) == 4
    moved = out["status"]["report"]["folder"]
    assert moved["code"] == "folder_taken" and os.path.normpath(moved["to"]) == os.path.dirname(d2)
    assert _files(d1) == before
    st = L.status(_again(a))
    assert st["counts"]["done"] == 4 and _best(a) == best and _table(a)["miss"].max() < 100
    # a third one: the next free name; the second round of each stays in its own
    c = _study(tmp_path, folder="c", results=SHARED, how={"plus": 100})
    loop.run_round(c)
    assert os.path.basename(os.path.dirname(L.results_dir(_again(c), "T1", 1))) == "study-2"
    assert L.claimed(_again(a))[1] == [] and L.claimed(_again(b))[1] == []


def test_two_studies_in_one_folder_keep_their_rounds_apart(tmp_path):
    a = _study(tmp_path)
    loop.run_round(a)
    b = tmp_path / "second.svstudy.json"
    d = json.loads(open(a.path).read())
    b.write_text(json.dumps({**d, "name": "second", "history": []}))
    out = loop.run_round(S.load(str(b)))
    s = S.load(str(b))
    assert s.next.folder == "next/second/round_{{round}}" and s.tables[0].paths[-1] == "next/second/round_*/collected_T1.csv"
    assert out["status"]["counts"]["done"] == 4 and len(_table(s)) == 4 and len(_table(a)) == 4
    assert len([r for r in C.rank(_again(a))["rows"]]) == 4


def test_a_study_of_before_keeps_its_folder(tmp_path):
    s = _study(tmp_path, results=SHARED.replace("/..", ""))
    loop.run_round(s)
    for base in L._bases(_again(s)).values():
        os.remove(os.path.join(base, L.MARK))
    old = L.results_dir(_again(s), "T1", 1)
    assert L.claimed(_again(s))[1] == []
    loop.run_round(_again(s), manual={"sets": [{"azimuth": 55, "distance": 1800}]})
    assert L.results_dir(_again(s), "T1", 1) == old and len(_table(s)) == 5


def test_a_new_studys_default_folder_is_its_own(tmp_path):
    s = _study(tmp_path, results=L.DEFAULT_RESULTS)
    loop.run_round(s)
    s = _again(s)
    assert s.launcher.results.extra["dir"] == "{{study_dir}}/stat/study/round_{{round}}"
    s.name = "another name"                          # renamed later: its folder stays
    S.save(s)
    assert L.results_dir(_again(s), "T1", 1) == os.path.join(str(tmp_path), "stat", "study", "round_1")


def test_another_studys_folder_is_never_emptied(tmp_path):
    a = _study(tmp_path, folder="a", results=SHARED)
    loop.run_round(a)
    b = _study(tmp_path, folder="b", results=SHARED)
    why = L._clean_refused(b, L.results_dir(b, "T1", 1), str(tmp_path / "b" / "next" / "round_1"))
    assert "another study" in why


# ------------------------------------------------------------------ D4

def _cmd(tmp, *rest):
    return [sys.executable, str(tmp / "program.py"), *rest]


PAIRS = ("-perdata", "{{param_count}}", "{{param_pairs}}")


def test_a_number_typed_as_it_is_is_refused(tmp_path):
    """h1 2: `-per 7`: nothing sent, the words named, and what to write in their place makes it right."""
    s = _study(tmp_path, command=_cmd(tmp_path, "-o", "{{results_dir}}", "-per", "7", *PAIRS))
    seen = loop.command_preview(s)
    bad = seen["one_place"]
    assert bad["code"] == "one_file" and bad["words"] == "-per 7" and bad["put"] == "-per {{run_index}}"
    for send in (lambda: loop.run_round(_again(s)), lambda: loop.write_next(_again(s))):
        with pytest.raises(L.LauncherError, match="-per 7") as e:
            send()
        assert e.value.code == "one_place" and e.value.info["fixes"] == bad["fixes"]
    assert not _again(s).history and not (tmp_path / "next").exists()
    s = _again(s)
    for f in bad["fixes"]:
        s.launcher.submit[f["at"]] = f["arg"]
    S.save(s)
    assert loop.command_preview(_again(s))["one_place"] is None
    assert loop.run_round(_again(s))["status"]["counts"]["done"] == 4


@pytest.mark.parametrize("rest, code, put", [
    (("-o", "stat/round_1", "-per", "{{run_index}}", *PAIRS), "fixed_folder", "-o {{results_dir}}"),
    (("--out=results/one.csv", "--az", "{{azimuth}}"), "one_file", "--out={{results_file}}"),
    (("model.xml",), "same_command", "{{param_pairs}}")])
def test_every_way_to_one_place_is_named(tmp_path, rest, code, put):
    info = L.one_place(_study(tmp_path, command=_cmd(tmp_path, *rest)))
    assert info and info["code"] == code and info["put"] == put


@pytest.mark.parametrize("rest", [
    ("-o", "{{results_dir}}", "-per", "{{run_index}}", *PAIRS),
    ("--config", "{{params_file}}"),
    ("-o", "{{results_dir}}", "-n", "7", "-per", "{{run_index}}", *PAIRS),
    ("--az", "{{azimuth}}", "--out", "{{results_file}}")])
def test_a_good_command_is_not_refused(tmp_path, rest):
    assert L.one_place(_study(tmp_path, command=_cmd(tmp_path, *rest))) is None


# ------------------------------------------------------------------ over the API

def test_the_api_says_the_code_and_takes_the_choice(tmp_path):
    from app.main import app
    c = TestClient(app)
    s = _study(tmp_path, how={"radians": True})
    with pytest.raises(L.LauncherError):
        loop.run_round(s)
    r = c.post("/api/sweeps/launcher/unmatched", json={"study_path": s.path, "round": 1, "choice": "by_number"})
    assert r.status_code == 200 and r.json()["counts"]["done"] == 4
    r = c.post("/api/sweeps/launcher/unmatched", json={"study_path": s.path, "round": 1, "choice": "sometimes"})
    assert r.status_code == 409 and "left_out" in r.json()["detail"]


def test_a_wrapper_whose_runs_have_the_folder_typed_in_them_is_not_moved(tmp_path):
    """The smart sweep demo with its results folder named: each run's parameters file says {{study_dir}}/results/A - the app
    cannot move it (it did, and all 768 runs came back missing). A file of others there: never emptied, and said."""
    import shutil
    here = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "examples", "smart_sweep_demo")
    shutil.copytree(here, tmp_path / "x")
    p = tmp_path / "x" / "demo.svstudy.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["launcher"]["results"].update(dir="results/{{table}}", pattern="*.csv", clean="ask")
    p.write_text(json.dumps(d), encoding="utf-8")
    (tmp_path / "x" / "results" / "A").mkdir(parents=True)
    (tmp_path / "x" / "results" / "A" / "theirs.csv").write_text("x")
    f = L.folders_of(S.load(str(p)), 1)
    assert f["moved"] == [] and f["results_dir"].endswith(os.path.join("results", "A")) and not f["clean"]["allowed"]
