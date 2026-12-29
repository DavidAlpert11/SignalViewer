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
# each start is a line of starts.txt, and its number is in the result: a run done twice shows
PROGRAM = '''
import csv, os, sys
a = sys.argv[1:]; out = a[a.index("-o") + 1]; n = a[a.index("-per") + 1]
p = a[a.index("-perdata") + 1:]; d = dict(zip(p[::2], p[1::2]))
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "starts.txt"), "a") as h: h.write(n + "\\n")
at = len(open(os.path.join(here, "starts.txt")).read().split())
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
    return (tmp / "starts.txt").read_text().split()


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
    assert (tmp_path / "starts.txt").read_text().split()[0] == "1" and len(starts(tmp_path)) == 1 + len(r.proposals)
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
