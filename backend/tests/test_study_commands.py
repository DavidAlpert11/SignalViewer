"""The whole of Sweeps from the command line alone (docs/dev/reviews/sf/acceptance.md, 'ai' 3 - 5): a study from a pasted
line, three rounds, its set-up saved, a second study from it, the report; ready tables; a stop from another program."""
import json
import os
import subprocess
import sys
import textwrap

import pytest
from study_clock import no_waiting, real, time  # noqa: F401
from fastapi.testclient import TestClient

from app import prefs
from app.main import app
from signalviewer.cli import main
from signalviewer.mcp import call
from svcore import study as studies

client = TestClient(app)
BACKEND = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SIM = textwrap.dedent("""
    import os, sys, time
    a = sys.argv[1:]
    out, per = a[a.index("-o") + 1], a[a.index("-per") + 1]
    i = a.index("-perdata")
    n = int(a[i + 1])
    v = {a[i + 2 + 2 * k].split(":")[-1]: float(a[i + 3 + 2 * k]) for k in range(n)}
    time.sleep(float(os.environ.get("SIM_SLEEP", "0")))
    os.makedirs(out, exist_ok=True)
    miss = abs(v["azimuth"] - 40) + v["wind"] + v["distance"] / 1000
    with open(os.path.join(out, f"run_{per}.csv"), "w") as f:
        f.write("per,azimuth,distance,wind,miss,time\\n")
        f.write(f"{per},{v['azimuth']},{v['distance']},{v['wind']},{miss},{v['distance'] / 100}\\n")
""")


@pytest.fixture
def place(tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path / "home"))
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "sim.py").write_text(SIM)
    return tmp_path


def said(capsys, *args, code=0):
    got = main([*args, "--json"])
    o = capsys.readouterr()
    assert got == code, o.err
    return json.loads(o.out)                                  # clean JSON only


def line(place):
    return f'"{sys.executable}" sim.py -o stat/round_1 -per 7 -perdata 3 azimuth 40 ../model/config.xml:distance 1500 wind 0'


def make(place, capsys):
    p = str(place / "study" / "one.svstudy.json")
    r = said(capsys, "study-new", p, "--from-command", line(place), "--in", str(place / "bin"), "--input", "azimuth=param:20:10:60",
             "--input", "wind=hold:0,5")
    assert r["ask"] == ["distance"] and {c["name"]: c["role"] for c in r["columns"]}["wind"] == "hold"
    return p


def test_the_whole_path(place, capsys):
    p = make(place, capsys)
    r = said(capsys, "study-preview", p)
    assert r["ready"] and r["round_counts"]["runs"] == 10 and "-per 1" in r["commands"][0]["command_text"]
    assert "config.xml:distance 1500" in r["commands"][0]["command_text"] and not studies.load(p).history
    r = said(capsys, "study-try", p, "--yes", "--take-outputs", "miss,time")
    assert r["ok"] and r["outputs_found"] == ["miss", "time"] and not studies.load(p).history
    r = said(capsys, "study-set", p, "--goal", "miss:min", "--condition", "time <= 25", "--workers", "4",
             "--start-pick", "first", "--start-n", "2", "--strategy", "pool", "--pick", "first", "--n", "2")
    assert r["ready"] and r["show"]["goal"]["T1"]["expr"] == "miss"

    r = said(capsys, "study-loop", p, "--yes", "--max-rounds", "1")
    assert r["best"]["values"]["azimuth"] == 30 and r["computed_on"]["back"] == 4 and r["warnings"] == []
    said(capsys, "study-loop", p, "--yes", "--max-rounds", "1")
    r = said(capsys, "study-loop", p, "--yes", "--max-rounds", "1")
    assert r["computed_on"]["back"] == 10 and r["best"]["values"]["azimuth"] == 40
    page = client.post("/api/sweeps/common", json={"study_path": p}).json()              # what the page shows
    assert r["computed_on"] == page["computed_on"] and r["warnings"] == page["warnings"]
    assert r["best"]["values"] == next(x for x in page["rows"] if x["feasible"])["values"]
    show = said(capsys, "study-show", p)["best"]
    assert show["computed_on"] == page["computed_on"] == said(capsys, "study-rank", p)["computed_on"] == said(capsys, "study-status", p)["computed_on"]

    out = str(place / "all.csv")
    r = said(capsys, "study-rounds", p, "--not-counted", "1", "--out", out)
    assert [x["counted"] for x in r["rounds"]] == [False, True, True] and r["computed_on"]["not_counted"] == [1]
    assert "round" in open(out, encoding="utf-8-sig").readline().split(",") and studies.load(p).extra["not_counted"] == [1]
    r = said(capsys, "study-rounds", p, "--count-only", "1")
    assert [x["counted"] for x in r["rounds"]] == [True, False, False]
    r = said(capsys, "study-rounds", p, "--count", "2-3")                  # M6: exactly these
    assert [x["counted"] for x in r["rounds"]] == [False, True, True]
    r = said(capsys, "study-rounds", p, "--count", "all")
    assert r["computed_on"] == page["computed_on"]
    assert main(["study-rounds", p, "--not-counted", "9"]) == 1 and "no round 9" in capsys.readouterr().err

    html = str(place / "r.html")
    assert said(capsys, "study-report", p, "--out", html, "--full")["computed_on"] == page["computed_on"]
    assert "Computed on rounds 1-3" in open(html, encoding="utf-8").read()

    # the set-up, and a second study from it
    assert said(capsys, "study-setup", "save", p, "tuning")["has"] == ["columns", "goal", "run"]
    assert "tuning" in [x["name"] for x in said(capsys, "study-setup", "list")["setups"]]
    q = str(place / "study2" / "two.svstudy.json")
    r = said(capsys, "study-new", q, "--setup", "tuning")
    assert r["ready"] and not studies.load(q).history, r["checks"]
    r = said(capsys, "study-loop", q, "--yes", "--max-rounds", "1")
    assert r["computed_on"]["back"] == 4 and r["best"]["values"]["azimuth"] == 30
    assert len(studies.load(p).history) == 3                   # the first one is as it was
    # the page's *From a template*: the same program, from any place
    path = next(x["path"] for x in said(capsys, "study-setup", "list")["setups"] if x["name"] == "tuning")
    d = client.post("/api/sweeps/study/templates/start", json={"path": path}).json()["study"]
    assert client.post("/api/sweeps/check", json={"study": d, "study_path": str(place / "far" / "away" / "x.svstudy.json")}).json()["ready"]


def test_columns_and_goal(place, capsys):
    p = make(place, capsys)
    said(capsys, "study-set", p, "--column", "miss=output", "--column", "time=output", "--goal", "miss:min:3", "--goal", "time:min",
         "--condition", "time <= 25", "--condition", "miss + time < 90", "--rename", "azimuth=az", "--column", "az=20 to 80 step 20",
         "--only-where", "az > 10")
    d = json.load(open(p, encoding="utf-8"))
    assert d["search"]["params"]["az"]["text"] == "20:20:80" and d["search"]["constraints"] == ["az > 10"]
    assert len(d["tables"][0]["objective"]["terms"]) == 2 and len(d["tables"][0]["constraints"]) == 2
    said(capsys, "study-set", p, "--no-condition", "--condition", "time <= 20", "--remove", "miss", "--goal", "time:min")
    t = json.load(open(p, encoding="utf-8"))["tables"][0]
    assert len(t["constraints"]) == 1 and "20" in t["constraints"][0] and t["objective"]["expr"] == "time"
    was = open(p, "rb").read()
    for args, word in ((["--goal", "nosuch:min"], "nosuch"), (["--column", "az=20-80"], "step"), (["--column", "x=clever"], "clever"),
                       (["--set", "tables.0.id=X"], "--column"), (["--remove", "nosuch"], "nosuch")):
        assert main(["study-set", p, *args]) == 1
        assert word in capsys.readouterr().err and open(p, "rb").read() == was, args


def test_what_is_not_ready_is_said(place, capsys):
    p = str(place / "bad.svstudy.json")
    r = said(capsys, "study-new", p)
    assert not r["ready"] and r["checks"]
    r = said(capsys, "study-preview", p, code=1)
    assert not r["ready"]
    assert main(["study-new", p]) == 1 and "there already" in capsys.readouterr().err
    assert main(["study-new", str(place / "x"), "--from-command", line(place), "--input", "gust=hold"]) == 1
    assert "no input gust" in capsys.readouterr().err and not (place / "x.svstudy.json").exists()
    q = make(place, capsys)
    was = open(q, "rb").read()
    assert main(["study-try", q, "--json"]) == 1                # it runs a program: not without a yes
    assert "--yes" in json.loads(capsys.readouterr().out)["error"] and open(q, "rb").read() == was


def test_from_a_program_and_from_a_table(place, capsys):
    r = said(capsys, "study-new", str(place / "p"), "--program", "sim.exe", "--names", "Kp,Ki", "--input", "wind=hold:0,5", "--style", "flags")
    assert "--Kp {{Kp}}" in r["command_text"] and [c["name"] for c in r["columns"]] == ["Kp", "Ki", "wind"]
    f = place / "t.csv"
    f.write_text("Kp,wind,miss\n1,0,3\n1,5,4\n2,0,1\n2,5,2\n")
    r = said(capsys, "study-new", str(place / "t"), "--from-table", str(f), "--role", "wind=hold", "--role", "miss=output")
    assert {c["name"]: c["role"] for c in r["columns"]} == {"Kp": "param", "wind": "hold", "miss": "output"}
    said(capsys, "study-set", r["study"], "--goal", "miss:min")
    assert said(capsys, "study-rank", r["study"])["rows"][0]["values"] == {"Kp": 2}


def test_help_is_made_of_the_study(place, capsys):
    p = make(place, capsys)
    assert "values" in said(capsys, "study-help")["fields"]
    assert said(capsys, "study-help", "values", "--study", p, "--column", "azimuth")["example"]
    assert main(["study-help", "nosuch"]) == 1


@real
@pytest.mark.parametrize("now", [False, True])
def test_stop_a_loop_of_another_program(place, capsys, now):
    """ai.md: a loop could only be stopped by the program that ran it."""
    p = make(place, capsys)
    said(capsys, "study-set", p, "--column", "miss=output", "--goal", "miss:min", "--workers", "2", "--start-pick", "first", "--start-n", "2",
         "--strategy", "pool", "--pick", "first", "--n", "2")
    assert said(capsys, "study-stop", p) == {"study": p, "asked": False, "runner": None, "now": False}
    loop = subprocess.Popen([sys.executable, "-m", "signalviewer.study", "loop", p, "--yes", "--json"], cwd=BACKEND, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, env={**os.environ, "SIM_SLEEP": "30" if now else "1.5"})
    try:
        end = time.time() + 40
        while not (studies.load(p).history and os.path.isdir(place / "bin" / "stat")) and time.time() < end:
            time.sleep(0.2)
        time.sleep(1)
        t = time.time()
        r = call("study_stop", {"study": p, "now": now})
        assert json.loads(r["content"][0]["text"])["runner"]["by"] == "cli"
        o, e = loop.communicate(timeout=40)
    finally:
        loop.kill()
    if now:
        assert time.time() - t < 20                            # not the 30 s of its runs
    else:
        assert json.loads(o)["stopped"] == "stopped"
    assert len(studies.load(p).history) == 1
    assert not [f for f in os.listdir(os.path.dirname(p)) if f.startswith(".")]


# ------------------------------------------------------------------ the agent's stumbles (reviews/sf/sign_built_2.md)

def _no_outputs_yet(place, capsys):
    """Round 1 ran before anyone said what the results are."""
    p = make(place, capsys)
    said(capsys, "study-set", p, "--workers", "4")
    got = main(["study-loop", p, "--yes", "--max-rounds", "1", "--json"])
    capsys.readouterr()
    assert got in (0, 1) and len(studies.load(p).history) == 1
    return p


def _roles(p):
    return json.load(open(p, encoding="utf-8"))["tables"][0]["roles"]


def test_a_result_the_round_brought_is_a_column_to_aim_at(place, capsys):
    """J4: `miss` came back with the round, and --goal said there is no such column."""
    p = _no_outputs_yet(place, capsys)
    r = said(capsys, "study-set", p, "--goal", "miss:min", "--condition", "time <= 25")
    assert _roles(p)["miss"] == _roles(p)["time"] == "output"
    assert r["show"]["goal"]["T1"]["expr"] == "miss" and any("miss" in x for x in r["changed"])
    was = open(p, "rb").read()
    assert main(["study-set", p, "--goal", "misss:min"]) == 1                 # a typo is still one, and the results are named
    assert "miss" in capsys.readouterr().err.replace("misss", "") and open(p, "rb").read() == was
    assert said(capsys, "study-show", p)["best"]["values"]["azimuth"] == 40


def test_a_run_tried_after_the_round_takes_its_results(place, capsys):
    """J17: with a round and no goal yet, the trial that would say the results refused."""
    p = _no_outputs_yet(place, capsys)
    r = said(capsys, "study-try", p, "--yes", "--take-outputs", "miss,time")
    assert r["ok"] and r["taken"] == ["miss", "time"] and _roles(p)["miss"] == "output" and len(studies.load(p).history) == 1


def test_the_first_goal_is_set_not_changed(place, capsys):
    """J20: nothing was aimed at before."""
    p = _no_outputs_yet(place, capsys)
    said(capsys, "study-set", p, "--goal", "miss:min")
    pr = client.get("/api/sweeps/loop/progress", params={"study_path": p}).json()
    assert pr["best"]["values"]["azimuth"] == 40                              # the round there is, by the first goal
    assert pr["goal_changed"] is False and pr["goal_since"] is None and pr["goal_was"] is None
    assert "goal_was" not in (said(capsys, "study-show", p).get("mid_study") or {})
    said(capsys, "study-loop", p, "--yes", "--max-rounds", "1")
    pr = client.get("/api/sweeps/loop/progress", params={"study_path": p}).json()
    assert pr["best"]["values"]["azimuth"] == 40 and not pr["goal_changed"] and not any(x["new_goal"] for x in pr["points"])
    said(capsys, "study-set", p, "--goal", "time:min")
    pr = client.get("/api/sweeps/loop/progress", params={"study_path": p}).json()
    assert pr["goal_changed"] is True and pr["goal_was"].startswith("min miss")     # another goal than one there was: as before


@pytest.mark.parametrize("typed", ["stat/round_1", "stat/run1", "stat"])
def test_the_folder_said_is_the_folder_written(place, capsys, typed):
    """J18: `-o stat/run1` was explained as stat/round_1, and the files went to stat/run1/round_1."""
    p = str(place / "study" / "one.svstudy.json")
    r = said(capsys, "study-new", p, "--from-command", line(place).replace("stat/round_1", typed), "--in", str(place / "bin"),
             "--input", "azimuth=param:20:10:60", "--input", "wind=hold:0,5")
    row = next(u for u in r["understood"] if u["meaning"] == "results_folder")
    said(capsys, "study-set", p, "--column", "miss=output", "--goal", "miss:min")
    said(capsys, "study-loop", p, "--yes", "--max-rounds", "1")
    wrote = {os.path.relpath(os.path.dirname(os.path.join(d, f)), place / "bin").replace(os.sep, "/")
             for d, _, fs in os.walk(place / "bin") for f in fs if f.startswith("run_")}
    assert len(wrote) == 1 and next(iter(wrote)) in json.dumps(row, ensure_ascii=False), (wrote, row)


def test_show_answers_what_the_skill_promises(place, capsys):
    """J19: `head`, `computed_on` and `warnings` at the top of the answer, with results too."""
    p = make(place, capsys)
    said(capsys, "study-set", p, "--column", "miss=output", "--goal", "miss:min", "--workers", "4")
    assert said(capsys, "study-show", p)["head"]
    said(capsys, "study-loop", p, "--yes", "--max-rounds", "1")
    s, rank = said(capsys, "study-show", p), said(capsys, "study-rank", p)
    assert s["computed_on"] == rank["computed_on"] and s["warnings"] == rank["warnings"]
    assert s["head"] and s["head"] == s["conclusion"]["head"]
