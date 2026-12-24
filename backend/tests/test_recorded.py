"""Rule T1: a chosen few combinations run again with a recording - in folders of their own, never a round; what makes the
program record, where the recording is, what the result was before; found again from a set's rows and in the exports."""
import json
import os
import shutil
import sys
import time

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from svcore import launcher as L
from svcore import loop, recorded
from svcore import study as S
from svcore import sweeps_common as C
from signalviewer.cli import main

# like the owner's: -o <folder> -per <n> -perdata <count> [file:]name value ...; `record 1` is a field of ../model/config.xml it
# rewrites and reads back; then it writes a time history beside its result (or where how.json says)
PROGRAM = r'''
import csv, json, math, os, re, sys, time
here = os.path.dirname(os.path.abspath(__file__))
how = json.load(open(os.path.join(here, "how.json")))
a = sys.argv[1:]
out, per, pairs, i, flag = ".", "0", {}, 0, False
while i < len(a):
    if a[i] == "-perdata":
        n = int(a[i + 1]); i += 2
        for _ in range(n):
            f, _s, name = a[i].rpartition(":")
            pairs[name] = float(a[i + 1]); i += 2
            if f:
                text = re.sub(r"<%s>[^<]*<" % name, "<%s>%g<" % (name, pairs[name]), open(f).read())
                assert "<%s>" % name in text, name
    elif a[i] == "-record": flag = True; i += 1
    else:
        if a[i] == "-o": out = a[i + 1]
        if a[i] == "-per": per = a[i + 1]
        i += 2
az, wind = pairs["azimuth"], pairs.get("wind", 0)
if az in how.get("fails", []): sys.exit("azimuth out of range")
time.sleep(how.get("sleep", 0))
miss = abs(az - 60) + wind + how.get("plus", 0)
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "result_%s.csv" % per), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["per", "azimuth", "wind", "miss"]); w.writerow([per, az, wind, miss])
if (pairs.get("record") or flag) and not how.get("silent"):
    to = how.get("to", "%s/flight_%s.csv").replace("OUT", out)
    to = to % ((out, per) if to.count("%s") == 2 else (per,) if to.count("%s") else ())
    os.makedirs(os.path.dirname(to), exist_ok=True)
    with open(to, "w") as f:
        f.write("time,az_err,miss\n" + "".join("%g,%g,%g\n" % (t / 10, az * math.exp(-t / 10), miss) for t in range(50)))
'''


@pytest.fixture
def s(tmp_path):
    (tmp_path / "bin").mkdir()
    (tmp_path / "model").mkdir()
    (tmp_path / "bin" / "program.py").write_text(PROGRAM)
    (tmp_path / "model" / "config.xml").write_text("<config><record>0</record><distance>1500</distance></config>")
    _how(tmp_path)
    st = {"version": 1, "name": "wing", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"miss": "output", "wind": "scenario"},
                                                    "constraints": ["miss <= 30"], "objective": {"expr": "miss", "sense": "min"}}],
          "shared": [{"name": "azimuth"}], "search": {"params": {"azimuth": {"text": "40, 60, 90"}}},
          "start": {"grid": 3, "scenarios": {"T1": {"wind": [0, 5]}}, "pick": {"how": "all"}},
          "launcher": {"submit": [sys.executable, "program.py", "-o", "{{results_dir}}", "-per", "{{run_index}}", "-perdata", "{{param_count}}", "{{param_pairs}}"],
                       "submit_mode": "run", "local_workers": 2, "workdir": {"folder": "{{study_dir}}/bin"},
                       "results": {"dir": "{{study_dir}}/stat/{{study}}/round_{{round}}", "pattern": "*.csv", "clean": "ask"},
                       "record": {"name": "record", "value": 1, "file": "../model/config.xml"}}}
    p = tmp_path / "wing.svstudy.json"
    p.write_text(json.dumps(st))
    loop.run_round(S.load(str(p)))
    return S.load(str(p))


def _how(tmp, **how):
    (tmp / "bin" / "how.json").write_text(json.dumps(how))


def _set(s, **rec):
    s.launcher.extra["record"] = {**s.launcher.extra["record"], **rec}
    S.save(s)
    return S.load(s.path)


def test_two_run_again_the_worst_scenario_of_each(s, tmp_path):
    whole = open(L.whole_table(s, "T1")).read()
    todo = recorded.plan(s, [{"azimuth": 60}, {"azimuth": 40}])
    assert [(r.values, r.scenario) for r in todo] == [({"azimuth": 60}, {"wind": 5}), ({"azimuth": 40}, {"wind": 5})]
    got = recorded.run(s, todo)
    a = got[0]
    assert a["id"] == "1/1" and a["state"] == "done" and a["result"] == {"miss": 5} == a["before"] and a["same_as_before"] is True and a["of"]["round"] == 1
    assert a["files"] == [{"path": "stat/wing/recorded_1/run_1/flight_1.csv", "size": a["files"][0]["size"], "kind": "csv", "opens": True}]
    assert "../model/config.xml:record 1" in open(tmp_path / "stat/wing/recorded_1/run_1/submit.log").read()
    assert "-perdata 3 " in open(tmp_path / "stat/wing/recorded_1/run_1/submit.log").read()
    now = S.load(s.path)
    # no round of it: the history, the final table, the counts and the next run's number are what they were
    assert len(now.history) == 1 and open(L.whole_table(now, "T1")).read() == whole and C.rank(now)["computed_on"]["sent"] == 6
    assert "_recording" not in open(s.path).read() and L.claimed(now)[1] == []
    loop.run_round(now, manual={"sets": [{"azimuth": 61}]})
    assert [S.run_index(p) for p in S.load(s.path).history[1].proposals] == [7, 8]
    # pressed again: its own folder, its numbers go on
    _how(tmp_path, plus=1.5)
    b = recorded.run(S.load(s.path), recorded.plan(S.load(s.path), runs=[{"run_index": 1}]))[0]
    assert b["id"] == "2/3" and b["same_as_before"] is False and b["result"]["miss"] == b["before"]["miss"] + 1.5 and len(recorded.look(S.load(s.path))) == 3


def test_which_scenarios(s):
    assert len(recorded.plan(s, [{"azimuth": 60}], "all")) == 2 and [r.scenario for r in recorded.plan(s, [{"azimuth": 60}], [{"wind": 0}])] == [{"wind": 0}]
    new = recorded.plan(s, [{"azimuth": 75}])
    assert len(new) == 2 and new[0].of is None and new[0].before == {}                       # never run: no worst is known
    with pytest.raises(recorded.RecordError) as e:
        recorded.run(s, recorded.plan(s, [{"azimuth": k} for k in range(100, 121)], [{"wind": 0}]))
    assert e.value.code == "many"


def test_an_assumption_stays_as_it_is(s):
    """The worst of a combination is looked for where it is judged: with the assumed value, not at another one."""
    s.extra["assumed"] = {"wind": 0}
    assert [r.scenario for r in recorded.plan(s, [{"azimuth": 40}])] == [{"wind": 0}]
    assert [r.scenario for r in recorded.plan(s, [{"azimuth": 40}], "all")] == [{"wind": 0}]
    s.extra["assumed"] = {"wind": 9}                 # no run has it
    assert [r.scenario for r in recorded.plan(s, [{"azimuth": 40}])] == [{"wind": 5}]


def test_written_elsewhere_with_the_number_in_its_name(s, tmp_path):
    _how(tmp_path, to="../logs/flight_%s.bin")
    got = recorded.run(s, recorded.plan(s, [{"azimuth": 60}]))[0]
    assert got["files"] == [] and got["reason"]["code"] == "none_written" and got["state"] == "done"
    d = recorded.choose_file(json.load(open(s.path)), s.path, "1/1", str(tmp_path / "logs" / "flight_1.bin"))
    assert d["record"] == {"folder": "../logs", "pattern": "flight_{{run_index}}.bin"} and d["found"] == ["1/1"] and not d["one_name"]
    open(s.path, "w").write(json.dumps(d["study"]))
    got = recorded.run(S.load(s.path), recorded.plan(S.load(s.path), [{"azimuth": 40}, {"azimuth": 90}]))
    assert [x["files"][0]["path"] for x in got] == ["logs/flight_2.bin", "logs/flight_3.bin"]
    os.remove(tmp_path / "logs" / "flight_2.bin")
    assert [bool(x["files"][0].get("gone")) for x in recorded.look(S.load(s.path))] == [False, True, False]


def test_one_name_for_every_run_is_taken_one_at_a_time(s, tmp_path):
    _how(tmp_path, to="../logs/last.csv")
    got = recorded.run(_set(s, folder="../logs", pattern="last.csv"), recorded.plan(s, [{"azimuth": 60}, {"azimuth": 40}]))
    assert [x["files"][0]["path"] for x in got] == ["stat/wing/recorded_1/run_1/last.csv", "stat/wing/recorded_1/run_2/last.csv"]
    assert [pd.read_csv(tmp_path / x["files"][0]["path"])["az_err"][0] for x in got] == [60, 40]


def test_words_and_what_is_refused(s):
    s.launcher.extra["record"] = {"words": ["-record"]}
    S.save(s)
    assert recorded.run(S.load(s.path), recorded.plan(s, [{"azimuth": 60}]))[0]["files"]
    for rec, code in ((None, "no_record"), ({"name": "wind", "value": 1}, "is_input")):
        s.launcher.extra["record"] = rec
        with pytest.raises(recorded.RecordError) as e:
            recorded.refuse(s)
        assert e.value.code == code
    s.launcher.extra["record"] = {"name": "record", "value": 1}
    s.launcher.submit = ["program.py", "--az", "{{azimuth}}"]
    with pytest.raises(recorded.RecordError, match="give the words"):
        recorded.refuse(s)


def test_failed_stopped_and_the_lock(s, tmp_path):
    _how(tmp_path, fails=[40.0], sleep=0.1)
    a, b = recorded.run(s, recorded.plan(s, [{"azimuth": 40}, {"azimuth": 60}]))
    assert a["state"] == "failed" and a["reason"]["text"] == "azimuth out of range" and b["state"] == "done"
    _how(tmp_path, sleep=30)
    s = S.load(s.path)
    st = recorded.start(s, recorded.plan(s, [{"azimuth": 60}, {"azimuth": 40}, {"azimuth": 90}]))
    assert st["running"] and st["count"] == 3
    with pytest.raises(L.LauncherError, match="recording"):
        loop.run_round(S.load(s.path))
    t0 = time.time()
    while not recorded.status(s)["going"] and time.time() - t0 < 20:
        time.sleep(0.05)
    assert recorded.stop(s)
    while recorded.status(s)["running"] and time.time() - t0 < 30:
        time.sleep(0.05)
    st = recorded.status(s)
    assert st["stopped"] == 3 and time.time() - t0 < 25 and not recorded.running(s)


def test_seen_from_the_set_and_in_the_exports(s, tmp_path, capsys):
    from app.main import app
    recorded.run(s, recorded.plan(s, [{"azimuth": 60}]))
    c = TestClient(app)
    path = L.whole_table(S.load(s.path), "T1")
    o = c.post("/api/sweep/open", json={"path": path}).json()
    q = {"roles": {"azimuth": "param", "wind": "hold", "miss": "output"}, "goal": {"column": "miss", "direction": "min"}, "conditions": []}
    a = c.post("/api/sweep/best", json={"id": o["id"], "question": q}).json()
    assert a["rows"][0][[x["name"] for x in a["columns"]].index("recording")] == "stat/wing/recorded_1/run_1/flight_1.csv"
    d = c.post("/api/sweep/set", json={"id": o["id"], "question": q, "set": 1}).json()
    assert d["recordings"] == [str(tmp_path / "stat/wing/recorded_1/run_1/flight_1.csv")] and sorted(map(bool, d["recordingPerRun"])) == [False, True]
    out = str(tmp_path / "rows.csv")
    c.post("/api/sweep/export-rows", json={"id": o["id"], "question": q, "rows": list(range(6)), "path": out})
    assert pd.read_csv(out)["recording"].notna().sum() == 1
    assert main(["study-rounds", s.path, "--out", str(tmp_path / "all.csv")]) == 0
    assert pd.read_csv(tmp_path / "all.csv")["recording"].dropna().tolist() == ["stat/wing/recorded_1/run_1/flight_1.csv"]
    assert "recording" not in pd.read_csv(path).columns


def test_the_routes_and_the_command(s, tmp_path, capsys):
    from app.main import app
    c = TestClient(app)
    r = c.post("/api/sweeps/record/plan", json={"study_path": s.path, "sets": [{"azimuth": 60}], "scenarios": "all"}).json()
    assert r["count"] == 2 and r["refused"] is None and not r["many"]
    c.post("/api/sweeps/record/start", json={"study_path": s.path, "sets": [{"azimuth": 60}]})
    t0 = time.time()
    while (st := c.post("/api/sweeps/record/status", json={"study_path": s.path}).json())["now"]["running"] and time.time() - t0 < 20:
        time.sleep(0.05)
    assert st["now"]["done"] == 1 and st["recordings"][0]["files"] and st["now"]["error"] == ""
    s.launcher.extra.pop("record")
    s.extra.pop("recordings", None)
    S.save(s)
    capsys.readouterr()
    assert main(["study-record", s.path, "--top", "2", "--record-value", "../model/config.xml:record=1", "--yes", "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["record"]["name"] == "record" and len(d["recordings"]) == 2 and all(x["files"] and x["same_as_before"] for x in d["recordings"])
    assert main(["study-record", s.path, "--sets", "azimuth=60"]) == 1                          # not agreed: nothing runs
    assert main(["study-record", s.path]) == 0 and "as before" in capsys.readouterr().out
    shutil.rmtree(tmp_path / "stat" / "wing" / "recorded_2", ignore_errors=True)


def test_a_set_up_keeps_how_to_record_and_not_the_recordings(s):
    from svcore import setup_file, study_edit
    recorded.run(s, recorded.plan(s, [{"azimuth": 60}]))
    got = setup_file.take(study_edit.new_study("other"), json.load(open(s.path)), ["columns", "goal", "run"])["study"]
    assert got["launcher"]["record"]["file"] == "../model/config.xml" and "recordings" not in got


def test_a_name_with_its_file_and_value_in_it_is_read_as_the_line_has_it(s):
    """V2: `../model/config.xml:record 1` was kept as the name, and the program refused the argument."""
    s.launcher.extra["record"] = {"name": "../model/config.xml:record 1", "value": 0}
    how = recorded.settings(s)
    assert (how["name"], how["value"], how["file"]) == ("record", 1, "../model/config.xml")
