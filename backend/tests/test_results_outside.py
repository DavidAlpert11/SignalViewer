"""SM-E16 (owner, 2026-12-22: "if I give a path relative to bin, will the app know to clean that folder when a new run
starts?"): results in the program's own folder, outside the study's - emptied only where this study made the folder,
started over with it, and never read as a later round's."""
import json
import os
import shutil

import pandas as pd
import pytest
from study_clock import no_waiting  # noqa: F401

from svcore import launcher as L
from svcore import loop
from svcore import study as S
from test_launcher_by_number import SRC, _case


@pytest.fixture
def s(tmp_path):
    """The study in ex/, its program in Tools/bin, which writes to Tools/bin/stat/round_<k>."""
    s = _case(tmp_path, "bin_xml")
    for d in ("bin", "model"):
        shutil.copytree(os.path.join(SRC, d), tmp_path / "Tools" / d)
    s.launcher.extra["workdir"] = {"folder": str(tmp_path / "Tools" / "bin")}
    s.launcher.results.extra.update(dir="{{program_dir}}/stat/round_{{round}}", clean="ask")
    S.save(s)
    return S.load(s.path)


def _dir(tmp_path, k=1):
    return tmp_path / "Tools" / "bin" / "stat" / f"round_{k}"


def test_in_the_program_folder_relative_to_it(s, tmp_path):
    assert L.results_dir(s, "T1", 1) == str(_dir(tmp_path))
    assert " -o " + os.path.join("stat", "round_1") + " " in loop.command_preview(s)["runs"][0]["command_text"]
    pv = loop.clean_preview(s)
    assert pv["files"] == 0 and pv["dirs"][0]["allowed"]                       # nothing there: nothing refused
    s.launcher.results.extra["clean"] = "always"
    S.save(s)
    assert loop.run_round(S.load(s.path))["status"]["counts"]["done"] == 8
    pv = L.clean_preview(S.load(s.path), 1)
    assert pv["files"] == 8 and pv["dirs"][0]["allowed"]                       # made by this study
    s.launcher.extra["workdir"] = {}
    with pytest.raises(L.LauncherError, match="Program folder"):
        L.results_dir(s, "T1", 1)


def test_files_of_someone_else_are_never_deleted(s, tmp_path):
    """E1: files nobody marked, or another study's, are left where they are: this study takes the next free folder."""
    _dir(tmp_path).mkdir(parents=True)
    (_dir(tmp_path) / "stat_9.csv").write_text("mine\n1\n")
    pv = loop.clean_preview(s)
    own = _dir(tmp_path).parent / L.study_slug(s) / "round_1"
    assert pv["files"] == 0 and pv["dirs"][0]["path"] == str(own)
    (_dir(tmp_path) / "round_1_runs.json").write_text(json.dumps({"round_dir": str(tmp_path / "other" / "round_1")}))
    assert L.claimed(s)[1][0]["code"] == "folder_taken"                        # another study's
    # asked for that very folder: never emptied
    assert "not made by this study" in L._clean_refused(s, str(_dir(tmp_path)), str(tmp_path / "ex" / "next" / "round_1"))
    loop.run_round(s, clean=True)
    assert (_dir(tmp_path) / "stat_9.csv").exists() and len(list(own.glob("stat_*.csv"))) == 8


def test_start_over_takes_the_results_with_it(s, tmp_path):
    loop.run_round(s)
    r = loop.start_over(S.load(s.path))
    name = os.path.basename(r["moved_to"])
    assert not _dir(tmp_path).exists() and len(list((_dir(tmp_path).parent / name / "round_1").glob("stat_*.csv"))) == 8
    assert loop.clean_preview(S.load(s.path))["files"] == 0
    loop.run_round(S.load(s.path))
    assert len(pd.read_csv(L.whole_table(S.load(s.path), "T1"))) == 8


def test_start_over_changes_nothing_when_a_folder_cannot_be_moved(s, tmp_path, monkeypatch):
    loop.run_round(s)
    real, n = os.replace, []

    def replace(a, b):
        if "old_" in str(b) and n:
            raise PermissionError(13, "in use")
        n.append(b)
        real(a, b)
    monkeypatch.setattr(loop.os, "replace", lambda a, b: replace(a, b) if "old_" in str(b) else real(a, b))
    with pytest.raises(L.LauncherError, match="Nothing was changed"):
        loop.start_over(S.load(s.path))
    assert len(list(_dir(tmp_path).glob("stat_*.csv"))) == 8 and len(S.load(s.path).history) == 1


def test_until_a_stop_never_reads_a_later_rounds_old_files(s, tmp_path):
    loop.run_round(s)                                # (the folder is this study's; something else wrote round_3 in it)
    s = S.load(s.path)
    _dir(tmp_path, 3).mkdir(parents=True)
    (_dir(tmp_path, 3) / "stat_1.csv").write_text("per,miss_m,flight_s\n9,0,0\n")
    with pytest.raises(L.LauncherError, match="Round 3 was not started"):
        loop.run_until(s)
    assert len(S.load(s.path).history) == 2


def test_one_folder_for_every_round_is_emptied_before_each(s, tmp_path):
    """SM-E19: "empty it" holds for every round of Run until a stop condition (as `study loop --clean`). Left there, a
    program whose files do not say which run they are had round 2's rows come back as round 3's (the clean_ask case)."""
    s.launcher.results.extra["dir"] = "{{study_dir}}/all"
    S.save(s)
    (tmp_path / "ex" / "all").mkdir()
    (tmp_path / "ex" / "all" / "stat_1.csv").write_text("old\n1\n")
    loop.run_until(S.load(s.path), clean=True)
    own = tmp_path / "ex" / "all" / L.study_slug(s)                             # E1: the file there is not this study's
    assert len(list(own.glob("stat_*.csv"))) == 8 and (tmp_path / "ex" / "all" / "stat_1.csv").exists()   # the last round's only


def test_the_round_sent_again_is_the_one_asked_about(s, tmp_path):
    xml = tmp_path / "Tools" / "model" / "config.xml"
    good = xml.read_text()
    xml.write_text("<config/>")
    with pytest.raises(L.LauncherError):
        loop.run_round(s)
    xml.write_text(good)
    assert loop.clean_preview(S.load(s.path))["round"] == 1


def test_a_file_that_cannot_be_deleted_is_said(s, tmp_path, monkeypatch):
    loop.run_round(s)
    monkeypatch.setattr(os, "replace", lambda f, to: (_ for _ in ()).throw(PermissionError(13, "in use")))
    with pytest.raises(L.LauncherError, match="could not be moved aside"):
        L.empty_results(S.load(s.path), 1)
