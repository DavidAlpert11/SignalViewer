"""SM-E8 / E9 (owner, 2026-12-22): a file for each variable (`cfg/scen.xml:distance 30`), the program folder in one
place, and the results folder sent as a full path or a relative one."""
import json
import os
import sys

import pandas as pd
import pytest
from study_clock import no_waiting  # noqa: F401

from svcore import launcher as L
from svcore import loop
from svcore import study as studies

# opens each value's file by the path it was given, and echoes the names as it was given them
PROG = """import os, sys
a = sys.argv[1:]
kv = a[a.index("-perdata") + 1:]
names, vals = kv[::2], kv[1::2]
for n in names:
    if ":" in n:
        assert "<" + n.rsplit(":", 1)[1] in open(n.rsplit(":", 1)[0]).read()
out = a[a.index("-o") + 1]
open(os.path.join(out, "o_%s.csv" % a[a.index("-per") + 1]), "w").write(
    ",".join(names + ["miss_m"]) + "\\n" + ",".join(vals + [str(sum(map(float, vals)))]) + "\\n")
"""
XML = "<cfg><!-- <distance>7</distance> --><distance unit='m'> 30 </distance><azimuth>1</azimuth><azimuth>2</azimuth></cfg>"


def _study(tmp, submit=None, results=None, **launcher):
    b = tmp / "Tools" / "bin"
    (b / "cfg").mkdir(parents=True)
    (b / "prog.py").write_text(PROG)
    (b / "cfg" / "scen.xml").write_text(XML)
    (tmp / "study").mkdir()
    d = {"version": 1, "name": "src", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"],
                                                  "roles": {"wind": "scenario", "miss_m": "output"},
                                                  "objective": {"expr": "miss_m", "sense": "min"}}],
         "shared": [{"name": "azimuth"}, {"name": "distance"}],
         "search": {"params": {"azimuth": {"text": "10, 30"}, "distance": {"text": "1000, 1500"}}},
         "start": {"grid": 2, "scenarios": {"T1": {"wind": [0]}}, "pick": {"how": "all"}},
         "launcher": {"submit": submit or [sys.executable, "prog.py", "-o", "{{results_dir}}", "-per", "{{run_index}}", "-perdata", "{{param_pairs}}"],
                      "submit_mode": "run", "local_workers": 2, "sources": {"distance": "cfg/scen.xml"},
                      "workdir": {"folder": "../Tools/bin"},
                      "results": {"dir": "stat/round_{{round}}", "pattern": "*.csv", **(results or {})}, **launcher}}
    p = tmp / "study" / "s.svstudy.json"
    p.write_text(json.dumps(d))
    return studies.load(str(p))


@pytest.mark.parametrize("relative", [False, True])
def test_the_file_goes_before_the_name_and_the_results_come_back_by_the_plain_name(tmp_path, relative):
    s = _study(tmp_path, results={"relative": relative})
    pv = loop.command_preview(s)
    run = pv["runs"][0]
    c = run["command"]
    assert "cfg/scen.xml:distance" in c and "azimuth" in c and not pv["unsent"] and not pv["problems"]
    full = str(tmp_path / "study" / "stat" / "round_1")
    assert c[c.index("-o") + 1] == (os.path.join("..", "..", "study", "stat", "round_1") if relative else full)
    assert run["cwd"] == str(tmp_path / "Tools" / "bin") and run["results_dir"] == full
    assert next(x["value"] for x in run["parts"] if x["name"] == "results_dir") == c[c.index("-o") + 1]
    tried = loop.try_run(s)
    assert tried["exit_code"] == 0 and "distance" in tried["columns"]
    loop.start_round(s)
    L.submit(s, wait=True)
    assert L.status(s)["counts"]["done"] == 4
    df = pd.read_csv(L.whole_table(s, "T1"))
    assert not [x for x in df.columns if ":" in x]
    assert (df.azimuth + df.distance + df.wind).tolist() == pytest.approx(df.miss_m.tolist())


def test_results_inside_the_program_folder_are_a_plain_relative_path(tmp_path):
    s = _study(tmp_path, results={"relative": True, "dir": str(tmp_path / "Tools" / "bin" / "stat" / "round_{{round}}")})
    c = loop.command_preview(s)["runs"][0]["command"]
    assert c[c.index("-o") + 1] == os.path.join("stat", "round_1")


def test_what_the_xml_has_is_said(tmp_path):
    s = _study(tmp_path, sources={"distance": "cfg/scen.xml", "azimuth": "cfg/scen.xml", "wind": "cfg/scen.xml", "x": "no.xml", "y": "prog.py"})
    got = {x["name"]: (x["exists"], x["count"], x["value"]) for x in loop.command_preview(s)["sources"]}
    assert got == {"distance": (True, 1, "30"), "azimuth": (True, 2, "1"), "wind": (True, 0, None), "x": (False, None, None), "y": (True, None, None)}


def test_the_program_by_its_name_alone_and_a_folder_that_is_not_there(tmp_path):
    s = _study(tmp_path, submit=["prog.py", "-o", "{{results_dir}}", "{{param_pairs}}"])
    assert loop.command_preview(s)["runs"][0]["command"][0] == str(tmp_path / "Tools" / "bin" / "prog.py")
    s.launcher.submit[0] = "Nope.exe"
    assert "Nope.exe" in loop.command_preview(s)["problems"][0]
    s.launcher.extra["workdir"] = {"folder": "../nowhere"}
    pv = loop.command_preview(s)
    assert "nowhere" in pv["problems"][0] and pv["sources"] == []
    loop.start_round(s)
    with pytest.raises(L.LauncherError, match="nowhere"):
        L.submit(s, wait=True)


def test_a_work_folder_per_run_has_its_own_relative_path(tmp_path):
    s = _study(tmp_path, results={"relative": True}, sources={}, workdir={"per_run": True},
               submit=[sys.executable, str(tmp_path / "Tools" / "bin" / "prog.py"), "-o", "{{results_dir}}", "-per", "{{run_index}}", "-perdata", "{{param_pairs}}"])
    loop.start_round(s)
    L.submit(s, wait=True)
    assert L.status(s)["counts"]["done"] == 4


def test_a_file_beside_the_program_folder_is_sent_as_typed_and_found_from_it(tmp_path):
    """The owner (2026-12-22): "relative to the bin folder - often ../model/config.xml"."""
    s = _study(tmp_path, sources={"distance": "../model/config.xml", "azimuth": "../model/config.xml"})
    (tmp_path / "Tools" / "model").mkdir()
    (tmp_path / "Tools" / "model" / "config.xml").write_text(XML)
    pv = loop.command_preview(s)
    assert {"../model/config.xml:distance", "../model/config.xml:azimuth"} <= set(pv["runs"][0]["command"])
    assert [(x["exists"], x["path"]) for x in pv["sources"]] == [(True, str(tmp_path / "Tools" / "model" / "config.xml"))] * 2
    loop.start_round(s)
    L.submit(s, wait=True)                             # the program opens the file by that path, from its folder
    assert L.status(s)["counts"]["done"] == 4
    df = pd.read_csv(L.whole_table(s, "T1"))
    assert not [c for c in df.columns if ":" in c] and (df.azimuth + df.distance + df.wind).tolist() == pytest.approx(df.miss_m.tolist())
