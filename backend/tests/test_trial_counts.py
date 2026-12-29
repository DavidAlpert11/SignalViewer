"""FIN-1 B2: *Count it in round 1* - the run of *Try one* is in the round's table once, with its own values, and the program was started one time less. Real programs."""
import json
import os
import sys

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from own_way import study as own_way

from app.main import app
from svcore import launcher as L
from svcore import loop
from svcore import study as S

web = TestClient(app)
# each start leaves a file of its own in starts/ (one file for all: Windows loses a line of two programs that append at once), and its number is in the result: a run done twice shows
PROGRAM = '''
import csv, os, sys, time
a = sys.argv[1:]; out = a[a.index("-o") + 1]; n = a[a.index("-per") + 1]
p = a[a.index("-perdata") + 1:]; d = dict(zip(p[::2], p[1::2]))
here = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(here, "starts"), exist_ok=True)
open(os.path.join(here, "starts", "%020d_%d_%s" % (time.time_ns(), os.getpid(), n)), "x").close()
at = len(os.listdir(os.path.join(here, "starts")))
print("ran", n)
with open(os.path.join(out, "stat_%s.csv" % n), "w", newline="") as h:
    w = csv.writer(h); w.writerow(["gain", "miss", "start", "note"]); w.writerow([d["gain"], (float(d["gain"]) - 2) ** 2, at, "x"])
'''


def study(tmp, folder="{{round_dir}}/results", **launcher):
    (tmp / "prog.py").write_text(PROGRAM)
    d = {"version": 1, "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"miss": "output"}, "objective": {"expr": "miss", "sense": "min"}}],
         "shared": [{"name": "gain"}], "search": {"params": {"gain": {"text": "1, 2, 3, 4"}}}, "start": {"grid": 4, "scenarios": {}, "pick": {"how": "all"}},
         "next": {"strategy": "pool", "pick": {"how": "first", "n": 2}},
         "launcher": {"submit": [sys.executable, str(tmp / "prog.py"), "-o", "{{results_dir}}", "-per", "{{run_index}}", "-perdata", "{{param_pairs}}"],
                      "submit_mode": "run", "local_workers": 2, "results": {"dir": folder, "pattern": "stat_*.csv"}, **launcher}}
    path = tmp / "a.svstudy.json"
    path.write_text(json.dumps(d))
    return str(path)


def change(path, **launcher):
    d = json.loads(open(path).read())
    d["launcher"].update(launcher)
    with open(path, "w") as f:
        json.dump(d, f)


def starts(tmp):
    """The runs' numbers, in the order they were started."""
    return [x.rsplit("_", 1)[1] for x in sorted(os.listdir(tmp / "starts"))]


def table(path):
    return pd.read_csv(L.whole_table(S.load(path), "T1"))


def try_and_count(path, n=None):
    t = web.post("/api/sweeps/launcher/try", json={"study_path": path, "view": "next", **({"run": n} if n else {})}).json()
    assert t["exit_code"] == 0 and t["count"]["round"] == 1, t
    got = web.post("/api/sweeps/launcher/try/count", json={"study_path": path, "id": t["count"]["id"]})
    assert got.status_code == 200 and got.json() == {"id": t["count"]["id"], "round": 1, "count": True}
    return t


@pytest.mark.parametrize("folder", ["{{round_dir}}/results", "{{study_dir}}/stat"])               # a folder a round, one folder for all of them
def test_the_tried_run_is_in_the_round_and_is_not_run_again(tmp_path, folder):
    path = study(tmp_path, folder)
    try_and_count(path, 3)
    loop.run_round(S.load(path))
    df = table(path).sort_values("gain")
    assert starts(tmp_path)[0] == "3" and sorted(starts(tmp_path)) == ["1", "2", "3", "4"]
    assert df.gain.tolist() == [1, 2, 3, 4] and df.miss.tolist() == [1, 0, 1, 4] and (df.state == "done").all()
    assert df[df.gain == 3]["start"].tolist() == [1]                                       # its own result: the first start of all
    r = S.load(path).history[0]
    assert r.extra["trial"] == [{"run": 3, "counted": True}] and all(p.state == "done" for p in r.proposals)
    assert "ran 3" in open(L.run_log(L.round_dir(S.load(path), r), r.proposals[2].run_id)).read()
    assert not os.listdir(tmp_path / "next" / "counted")
    loop.run_round(S.load(path), manual={"sets": [{"gain": 7}]})                                   # and only once: the next round knows nothing of it
    assert "trial" not in S.load(path).history[1].extra and len(starts(tmp_path)) == 5


def test_a_program_that_says_itself_where_it_writes(tmp_path):
    """Rule T: its folder and its files' names are its own (by the inputs). The recording it writes is not asked for here."""
    path = own_way(tmp_path)
    t = try_and_count(path)
    loop.run_round(S.load(path))
    s = S.load(path)
    assert s.history[0].extra["trial"] == [{"run": 1, "counted": True}], t
    df = table(path)
    assert len(df) == 6 and (df.state == "done").all() and df.written_at.min() == int(t["sample"][0][t["columns"].index("written_at")])


def test_all_of_the_round_was_tried(tmp_path):
    path = study(tmp_path)
    for n in (1, 2, 3, 4):
        try_and_count(path, n)
    loop.run_round(S.load(path))
    assert len(starts(tmp_path)) == 4 and len(table(path)) == 4 and [x["counted"] for x in S.load(path).history[0].extra["trial"]] == [True] * 4


def test_not_counted_unless_asked_and_taken_back(tmp_path):
    path = study(tmp_path)
    t = web.post("/api/sweeps/launcher/try", json={"study_path": path, "view": "next"}).json()
    assert t["count"]
    web.post("/api/sweeps/launcher/try/count", json={"study_path": path, "id": t["count"]["id"]})
    assert web.post("/api/sweeps/launcher/try/count", json={"study_path": path, "id": t["count"]["id"], "on": False}).json()["count"] is False
    loop.run_round(S.load(path))
    assert len(starts(tmp_path)) == 5 and "trial" not in S.load(path).history[0].extra


@pytest.mark.parametrize("what", ["program", "command", "read", "values", "seed"])
def test_when_something_changed_it_is_run_again_and_said(tmp_path, what):
    path = study(tmp_path)
    try_and_count(path, 1)
    d = json.loads(open(path).read())
    if what == "program":
        (tmp_path / "prog.py").write_text(PROGRAM + "# another build\n")
    elif what == "command":
        change(path, submit=[*d["launcher"]["submit"][:2], "--fast", *d["launcher"]["submit"][2:]])
    elif what == "read":
        change(path, results={**d["launcher"]["results"], "pattern": "*.csv"})
    elif what == "values":
        d["search"]["params"]["gain"]["text"] = "2, 3, 4"
    else:
        d["monte_carlo"] = {"mode": "per_run", "n": 1, "seed": 5}
    if what in ("values", "seed"):
        with open(path, "w") as f:
            json.dump(d, f)
    loop.run_round(S.load(path))
    r = S.load(path).history[0]
    assert starts(tmp_path)[0] == "1" and len(starts(tmp_path)) == 1 + len(r.proposals)
    assert r.extra["trial"] == [{"run": 1, "counted": False, "why": "not_in_round" if what in ("values", "seed") else [what]}]
    assert (table(path).state == "done").all()


def test_a_file_in_its_place_is_left_and_the_run_is_run(tmp_path):
    path = own_way(tmp_path)
    try_and_count(path)
    at = tmp_path / "out" / "glider_a"
    at.mkdir(parents=True, exist_ok=True)
    (at / "G1_C0_M10.csv").write_text("gain,cross,mass,miss,written_at\n1,0,10,99,1\n")
    loop.run_round(S.load(path))
    assert S.load(path).history[0].extra["trial"] == [{"run": 1, "counted": False, "why": "place"}]
    df = table(path)
    assert len(df) == 6 and (df.state == "done").all() and 99 not in df.miss.tolist()


def test_not_offered_where_it_cannot_be_sure(tmp_path):
    path = study(tmp_path)

    def offered():
        return web.post("/api/sweeps/launcher/try", json={"study_path": path, "view": "next"}).json()["count"]
    assert offered()
    was = json.loads(open(path).read())["launcher"]
    change(path, submit=[*was["submit"][:2], "-x", "{{envelope}}", *was["submit"][2:]])            # told of the whole round
    assert offered() is None
    change(path, submit=was["submit"], merge={"by": "command", "command": [sys.executable, "-c", "0"]})      # its own program makes the table
    assert offered() is None
    (tmp_path / "prog.py").write_text(PROGRAM.replace('["gain", "miss"', '["other", "missing"'))        # an output the study asks for is not there
    change(path, merge={"by": "app"})
    assert offered() is None
    (tmp_path / "prog.py").write_text(PROGRAM.replace('d["gain"], (', '9, ('))                            # the row says another run's inputs
    assert offered() is None


def test_a_round_that_ran_is_not_offered(tmp_path):
    path = study(tmp_path)
    loop.run_round(S.load(path))
    assert web.post("/api/sweeps/launcher/try", json={"study_path": path, "view": "sent"}).json()["count"] is None
    assert web.post("/api/sweeps/launcher/try/count", json={"study_path": path, "id": "gone"}).status_code == 409


# ---- a counted run's files and what made them (the review of 2026-12-29)

RECORDS = PROGRAM.replace('"note"]', '"recording"]').replace('"x"]', "PATH]") + '\nopen(os.path.join(out, "flight_%s.bin" % n), "w").write("data")\n'


def offered(path, n=1):
    t = web.post("/api/sweeps/launcher/try", json={"study_path": path, "view": "next", "run": n}).json()
    assert t["exit_code"] == 0, t
    return t["count"]


def said(path):
    return S.load(path).history[0].extra.get("trial")


@pytest.mark.parametrize("folder", ["{{round_dir}}/results", "{{study_dir}}/a, b"])                 # (a comma: the cell needs its quotes)
def test_a_row_that_names_its_recording_names_it_in_the_round(tmp_path, folder):
    path = study(tmp_path, folder)
    (tmp_path / "prog.py").write_text(RECORDS.replace("PATH", 'os.path.join(os.path.abspath(out), "flight_%s.bin" % n)'))
    try_and_count(path, 2)
    loop.run_round(S.load(path))
    df = table(path)
    assert said(path) == [{"run": 2, "counted": True}] and len(df) == 4 and len(starts(tmp_path)) == 4
    assert all(os.path.isfile(x) for x in df.recording) and len({os.path.dirname(x) for x in df.recording}) == 1


@pytest.mark.parametrize("cell", ['"see " + os.path.join(os.path.abspath(out), "flight_%s.bin" % n)',          # a part of a cell
                                  'os.path.join(os.path.abspath(out), "other.bin")',                          # not there
                                  'os.path.join("next", "try_run", "results", "flight_%s.bin" % n)',          # from another folder
                                  'os.path.abspath(out)'])
def test_a_row_that_names_the_try_s_folder_otherwise_is_not_offered(tmp_path, cell):
    path = study(tmp_path)
    (tmp_path / "prog.py").write_text(RECORDS.replace("PATH", cell))
    assert offered(path) is None


def test_both_separators_are_a_path():
    from svcore.launch import trial
    got = trial._paths_in('a,b\r\nC:\\s\\next\\try_run\\results\\f.bin,"C:/s/next/try_run/results/x, y.bin"\r\n', "C:/s\\next/try_run/results")
    assert [m["rel"] or m["rel1"] for m in got] == ["f.bin", "x, y.bin"]
    assert trial._paths_in("a\nfile C:/s/next/try_run/results/f.bin\n", "C:/s/next/try_run/results") is None


@pytest.mark.parametrize("what", ["module", "deep module", "data", "new module", "gone"])
def test_what_is_beside_the_program_is_the_program_too(tmp_path, what):
    path = study(tmp_path)
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "deep.py").write_text("D = 0\n")
    (tmp_path / "model.py").write_text("K = 2\n")
    (tmp_path / "data.txt").write_text("1")
    (tmp_path / "prog.py").write_text("import model\nfrom parts import deep\n" + PROGRAM.replace("- 2)", "- model.K - deep.D)"))
    try_and_count(path, 1)
    if what == "module":
        (tmp_path / "model.py").write_text("K = 5.5\n")
    elif what == "deep module":
        (tmp_path / "parts" / "deep.py").write_text("D = 3.5\n")
    elif what == "data":
        (tmp_path / "data.txt").write_text("22")
    elif what == "new module":
        (tmp_path / "settings.py").write_text("")
    else:
        (tmp_path / "data.txt").unlink()
    loop.run_round(S.load(path))
    assert said(path) == [{"run": 1, "counted": False, "why": ["program"]}] and len(starts(tmp_path)) == 5
    k = 5.5 if "module" in what and "new" not in what else 2
    assert table(path).sort_values("gain").miss.tolist() == [(g - k) ** 2 for g in (1, 2, 3, 4)]


def test_what_the_program_writes_beside_itself_is_no_change_of_it(tmp_path):
    path = study(tmp_path)
    (tmp_path / "prog.py").write_text(PROGRAM + 'open(os.path.join(here, "count.txt"), "a").write(n)\nopen(os.path.join(here, "own_%s.json" % n), "w").write("{}")\n')
    for n in (1, 2):                                    # the second changes the first's list
        try_and_count(path, n)
    loop.run_round(S.load(path))
    assert said(path) == [{"run": 1, "counted": True}, {"run": 2, "counted": True}] and len(starts(tmp_path)) == 4


def test_not_offered_when_the_program_changed_while_it_ran_or_has_too_much_beside_it(tmp_path, monkeypatch):
    from svcore.launch import trial
    path = study(tmp_path)
    (tmp_path / "model.py").write_text("K = 2\n")
    assert offered(path)
    monkeypatch.setattr(trial, "MOST_BESIDE", 1)
    assert offered(path) is None
    monkeypatch.undo()
    (tmp_path / "prog.py").write_text(PROGRAM + 'open(os.path.join(here, "model.py"), "a").write("# x\\n")\n')
    assert offered(path) is None


@pytest.mark.parametrize("other", ["copy", "another command"])
def test_another_study_of_the_folder_leaves_it_alone(tmp_path, other):
    a, b = study(tmp_path), str(tmp_path / "b.svstudy.json")
    try_and_count(a, 1)
    d = json.loads(open(a).read())
    if other != "copy":
        d["launcher"]["submit"].insert(2, "--fast")
    with open(b, "w") as f:
        json.dump(d, f)
    assert loop.round_table(S.load(b))["tried"] == []
    loop.run_round(S.load(b))
    assert said(b) is None and len(starts(tmp_path)) == 5
    loop.run_round(S.load(a))
    # (the folders are b's now, so a's results may go to others: its command is another then, and that is said)
    assert said(a) and said(a)[0]["run"] == 1


def test_a_renamed_study_keeps_its_tried_run(tmp_path):
    a, b = study(tmp_path), str(tmp_path / "b.svstudy.json")
    try_and_count(a, 1)
    os.rename(a, b)
    loop.run_round(S.load(b))
    assert said(b) == [{"run": 1, "counted": True}] and len(starts(tmp_path)) == 4


def test_what_waits_is_in_the_table_s_answer_and_is_taken_back(tmp_path):
    path = study(tmp_path)

    def waits():
        return web.post("/api/sweeps/round", json={"study_path": path, "view": "next"}).json()["tried"]
    t = try_and_count(path, 3)
    assert waits() == [{"id": t["count"]["id"], "run": 3, "round": 1, "stayed": False}]
    web.post("/api/sweeps/launcher/try/count", json={"study_path": path, "id": t["count"]["id"], "on": False})
    assert waits() == []
    web.post("/api/sweeps/launcher/try/count", json={"study_path": path, "id": t["count"]["id"]})
    loop.run_round(S.load(path))
    assert waits() == [] and said(path) == [{"run": 3, "counted": True}]


@pytest.mark.parametrize("folder", ["e", ""])
def test_saved_as_says_that_the_try_stayed(tmp_path, folder):
    a = study(tmp_path)
    t = try_and_count(a, 1)
    (tmp_path / "e").mkdir()
    c = str(tmp_path / folder / "c.svstudy.json")
    got = web.post("/api/sweeps/study/save", json={"study": json.loads(open(a).read()), "path": c, "was": a})
    assert got.status_code == 200, got.text
    assert [(x["run"], x["round"], x["stayed"]) for x in loop.round_table(S.load(c))["tried"]] == [(1, 1, True)]
    assert [x["id"] for x in loop.round_table(S.load(a))["tried"]] == [t["count"]["id"]]                       # the old study's is as it was
    loop.run_round(S.load(c))
    assert said(c) == [{"run": 1, "counted": False, "why": "gone"}] and (table(c).state == "done").all()
    assert loop.round_table(S.load(c))["tried"] == []
    if folder:
        loop.run_round(S.load(a))
        assert said(a) == [{"run": 1, "counted": True}]


def test_tried_saved_under_another_name_and_counted_there(tmp_path):
    a = study(tmp_path)
    t = offered(a)
    b = str(tmp_path / "b.svstudy.json")
    web.post("/api/sweeps/study/save", json={"study": json.loads(open(a).read()), "path": b, "was": a})
    assert web.post("/api/sweeps/launcher/try/count", json={"study_path": b, "id": t["id"]}).status_code == 200
    assert [x["id"] for x in loop.round_table(S.load(b))["tried"]] == [t["id"]] and loop.round_table(S.load(a))["tried"] == []
