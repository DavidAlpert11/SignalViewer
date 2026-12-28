"""SM-E10 / E11 (owner, 2026-12-22): a program in a bin folder with some values in an XML, started with its whole
command line or by its number (`-sweep 7`, the commands in permutations/permutations.json) - every way the next round
is chosen, more samples, a stopped / failed run sent again, one run tried."""
import json
import math
import os
import shutil
import subprocess
import sys

import pandas as pd
import pytest
from study_clock import no_waiting  # noqa: F401

from svcore import launcher as L
from svcore import loop, study_cases
from svcore import study as studies

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC = os.path.join(ROOT, "examples", "run_envelope")


def _case(tmp, case, **launcher):
    r = study_cases.make(case, SRC, str(tmp / "ex"))
    d = json.load(open(r["path"], encoding="utf-8"))
    d["launcher"]["submit"][:3] = [sys.executable, "program.py"]          # a process of its own, as an exe
    d["launcher"].update(launcher)
    json.dump(d, open(r["path"], "w", encoding="utf-8"))
    return studies.load(r["path"])


def _right(df):
    """Every row at its own run: the miss and the time are those of its inputs."""
    for x in df.to_dict("records"):
        want = 3 + 4 * ((x["distance"] - 1800) / 400) ** 2 + 0.3 * x["wind"] + 6 * (1 - math.cos(math.radians(x["azimuth"] - 40 - 2 * x["wind"])))
        assert x["miss_m"] == pytest.approx(want, abs=2e-6) and x["flight_s"] == pytest.approx(x["distance"] / 250, abs=2e-6)


def _table(s):
    return pd.read_csv(L.whole_table(studies.load(s.path), "T1"))


@pytest.mark.parametrize("case", ["bin_xml", "by_number"])
@pytest.mark.parametrize("how", ["pool", "near", "genetic", "manual", "external", "sets"])
def test_the_next_round_however_it_is_chosen(tmp_path, case, how):
    s = _case(tmp_path, case)
    loop.run_round(s)
    s = studies.load(s.path)
    manual = {"manual": {"envelope": {"azimuth": "30, 50", "distance": "1750, 2000"}, "pick": {"how": "all"}},
              "sets": {"sets": [{"azimuth": 40, "distance": 1750}]}}.get(how)
    out = loop.run_round(s, strategy=None if manual else how, manual=manual)
    assert out["round"] == 2 and out["status"]["counts"]["done"] == out["runs"] > 0
    df = _table(s)
    assert len(df) == 8 + out["runs"] and sorted(df["per"]) == list(range(1, len(df) + 1))
    _right(df)


def test_by_number_starts_the_program_with_its_number_only(tmp_path):
    s = _case(tmp_path, "by_number")
    pv = loop.command_preview(s)["runs"][0]
    assert pv["command"] == [sys.executable, "program.py", "-sweep", "1"]
    f = tmp_path / "ex" / "bin" / "permutations" / "permutations.json"
    assert pv["numbers"]["file"] == str(f) and pv["numbers"]["key"] == "1" and "../model/config.xml:distance" in pv["numbers"]["value"]
    assert not f.exists()                                                  # a preview writes nothing
    loop.run_round(s)
    s = studies.load(s.path)
    one = json.loads(f.read_text(encoding="utf-8"))
    assert list(one) == [str(i) for i in range(1, 9)] and one["3"].startswith("-o ") and " -per 3 " in one["3"]
    kept = json.loads((tmp_path / "ex" / "stat" / "round_1" / "round_1_runs.json").read_text(encoding="utf-8"))
    assert "-perdata 3" in kept["runs"][0]["command"]                      # the whole command, to debug
    before = f.read_bytes()
    t = loop.try_run(s)
    assert t["exit_code"] == 0 and t["rows"] == 1 and f.read_bytes() == before
    loop.run_round(s)
    assert list(json.loads(f.read_text(encoding="utf-8")))[0] == "9"       # round 2's own
    _right(_table(s))


def test_rows_a_file_of_its_own_and_runs_sent_again(tmp_path):
    s = _case(tmp_path, "by_number", by_number={"flag": "-sweep", "format": "rows"})
    loop.start_round(s)
    xml = tmp_path / "ex" / "model" / "config.xml"
    good = xml.read_text()
    xml.write_text("<config/>")                                            # every run fails: no field
    L.submit(s, wait=True)
    s = studies.load(s.path)
    assert L.status(s)["counts"]["failed"] == 8
    xml.write_text(good)
    L.rerun_failed(studies.load(s.path), wait=True)
    s = studies.load(s.path)
    assert L.status(s)["counts"]["done"] == 8
    rows = json.loads((tmp_path / "ex" / "bin" / "permutations" / "permutations.json").read_text(encoding="utf-8"))
    assert [r[0] for r in rows] == [str(i) for i in range(1, 9)]
    _right(_table(s))
    s.launcher.extra["workdir"] = {"per_run": True}
    assert "work folder per run" in loop.command_preview(s)["problems"][0]


def test_monte_carlo_and_more_samples_by_number(tmp_path):
    s = _case(tmp_path, "by_number")
    d = json.load(open(s.path, encoding="utf-8"))
    d["monte_carlo"] = {"count": 3, "seeds": "1:3", "mode": "per_run", "statistic": "mean", "adaptive": {"top": 2, "up_to": 6}}
    d["tables"][0]["roles"]["seed"] = "mc_seed"
    i = d["launcher"]["submit"].index("-per")
    d["launcher"]["submit"][i:i] = ["-mc", "1", "-seed", "{{seed}}"]
    json.dump(d, open(s.path, "w", encoding="utf-8"))
    s = studies.load(s.path)
    assert loop.run_round(s)["status"]["counts"]["done"] == 24
    s = studies.load(s.path)
    out = loop.run_round(s, manual={"samples": True})
    assert out["status"]["counts"]["done"] == out["runs"] > 0
    df = _table(s)
    assert len(df) == 24 + out["runs"] and df["seed"].max() > 3
    assert not df.duplicated(["azimuth", "distance", "wind", "seed"]).any()
    assert (df.flight_s - df.distance / 250).abs().max() < 1e-5


@pytest.mark.skipif(not shutil.which("gcc"), reason="no C compiler")
def test_the_c_program_is_the_same_one(tmp_path):
    """tools/own_exe/program.c (the owner's Program.exe to try with) answers as the example's program.py."""
    exe = tmp_path / "program"
    subprocess.run(["gcc", "-O1", "-Wall", "-Werror", "-o", str(exe), os.path.join(ROOT, "tools", "own_exe", "program.c"), "-lm"], check=True)
    for f in ("bin", "model"):
        shutil.copytree(os.path.join(SRC, f), tmp_path / "t" / f)
    b = tmp_path / "t" / "bin"
    line = "-o {} -per 7 -perdata 3 azimuth 90 ../model/config.xml:distance 1250.5 wind 5"
    (b / "permutations").mkdir()
    got = []
    for name, prog in (("py", [sys.executable, "program.py"]), ("c", [str(exe)])):
        for fmt in ("map", "rows", ""):
            out = f"../out {name}{fmt}"
            L.write_numbers({str(b / "permutations" / "permutations.json"): {"7": line.format(f'"{out}"')}}, fmt)
            args = ["-sweep", "7"] if fmt else [a.format(out) for a in line.split()]
            subprocess.run([*prog, *args], cwd=b, check=True, capture_output=True)
            got.append((b / out / "stat_1.csv").read_text())
        bad = subprocess.run([*prog, "-o", "x", "-per", "1", "-perdata", "1", "../model/config.xml:nope", "1"], cwd=b, capture_output=True, text=True)
        assert bad.returncode == 2 and "nope" in bad.stderr
    assert len(set(got)) == 1 and got[0].startswith("per,miss_m,flight_s\n7,")
