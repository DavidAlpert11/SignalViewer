"""The sixth signer (2026-12-26): one run's reason stood after the count of all; two tables counted in one sentence; an old error beside a good round."""
import json
import re
import sys

import pytest
from fastapi.testclient import TestClient
from test_buttons_send import _quiet

from app.main import app
from svcore import launcher as L
from svcore import loop, whole
from svcore import study as S
from study_clock import time
from whole_line import ADD

web = TestClient(app)
PROGRAM = ADD + r'''
import json, os, sys, time
a = sys.argv[1:]; out, n, p = a[0], a[1], dict(zip(a[2::2], a[3::2]))
x, y, name = float(p["a"]), float(p["b"]), p.get("table", "")
do = json.load(open("do.json")); k = do.get("%s%g,%g" % (name, x, y), do.get("*", "ok"))
def log(end): add("journal.txt", json.dumps({"n": n, "a": x, "b": y, "table": name, "end": end, "at": time.time_ns()}) + "\n")
log(None)
time.sleep(do.get("sleep", 0))
if k != "ok": log(k)
if k == "fail": sys.exit("solver diverged at step %d" % (1000 + x * 37 + y * 11))
if k == "nothing": sys.exit(0)
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "r_%s.csv" % n), "w") as f:
    f.write("cost\n<<bad\x00,,\"un" if k == "bad" else "cost\n%r\n" % ((x - 3) ** 2 + 2 * (y - 5) ** 2 - (name == "B")))
if k == "ok": log(k)
'''


def study(tmp, do, a="1, 2, 3, 4", b="4, 6", tables=1, limits=(), strategy="pool", n=99):
    (tmp / "p.py").write_text(PROGRAM)
    (tmp / "do.json").write_text(json.dumps(do))
    names = ["A", "B"][:tables]
    d = {"version": 1, "name": "two", "tables": [{"id": f"T{i + 1}", "name": f"design {x}", "paths": [f"next/round_*/collected_T{i + 1}.csv"], "roles": {"cost": "output"},
                                                 "constraints": list(limits), "objective": {"expr": "cost", "sense": "min"}} for i, x in enumerate(names)],
         "shared": [{"name": "a"}, {"name": "b"}], "search": {"params": {"a": {"text": a}, "b": {"text": b}}},
         "start": {"scenarios": {f"T{i + 1}": {} for i in range(tables)}, "pick": {"how": "all"}}, "next": {"strategy": strategy, "pick": {"how": "first", "n": n}},
         "launcher": {"submit": [sys.executable, "p.py", "{{results_dir}}", "{{run_index}}", *(["table", "{{table}}"] if tables > 1 else []), "{{param_pairs}}"], "submit_mode": "run", "local_workers": 3,
                      "workdir": {"folder": "{{study_dir}}"}, "results": {"dir": "{{study_dir}}/stat/round_{{round}}", "pattern": "*.csv", "clean": "never"}}}
    if tables > 1:
        (tmp / "p.py").write_text(PROGRAM.replace('p.get("table", "")', '{"T1": "A", "T2": "B"}[p["table"]]'))
    path = tmp / "two.svstudy.json"
    path.write_text(json.dumps(d))
    return str(path)


def run(path, **m):
    try:
        loop.run_round(S.load(path), clean=False, **m)
    except L.LauncherError:
        pass
    _quiet(path)


def journal(tmp):
    """Each start that ended by itself, in order."""
    return [x for x in map(json.loads, (tmp / "journal.txt").read_text().splitlines()) if x["end"]]


def results(path, table="T1"):
    """Results and the page for the boss of one table, as the page asks for them."""
    s = S.load(path)
    t = web.post("/api/sweep/open", json={"path": L.whole_path(s, table)}).json()
    q = {"roles": {**{x["name"]: x["role"] for x in t["columns"]}, "a": "param", "b": "param", "cost": "output"}, "goal": {"column": "cost", "direction": "min"}, "conditions": [], "study": {"path": path, "table": table}}
    c = web.post("/api/sweep/conclusion", json={"id": t["id"], "question": q}).json()
    return c, re.sub(r"<[^>]+>|[\u2066-\u2069]", "", re.sub(r"<style.*?</style>", " ", web.post("/api/sweep/boss", json={"id": t["id"], "question": q}).json()["html"], flags=re.S))


def head(c):
    return " | ".join([c["head"]["title"]["text"], *(x["text"] for x in c["head"]["lines"])])


def words(xs):
    return ", ".join(x["text"] for x in xs)


def test_each_reason_stands_with_how_many_it_is_true_of(tmp_path):
    path = study(tmp_path, {"1,4": "fail", "2,4": "fail", "4,6": "fail", "1,6": "bad", "2,6": "nothing"})
    run(path)
    f = loop.progress(S.load(path))["failed_round"]
    said = words(f["said"])
    assert f["n"] == 5 and not f["one"] and re.fullmatch(r'3 exited with an error \(e\.g\. "solver diverged at step \d+"; the numbers differ\), 1 .*, 1 .*', said), said
    c, boss = results(path)
    assert said in head(c) and "5 of 8 runs did not come back" in head(c) and "3 exited with an error" in boss


def test_all_failed_each_in_its_own_words(tmp_path):
    path = study(tmp_path, {"*": "fail"})
    run(path)
    p = loop.progress(S.load(path))
    assert not p["failed_round"]["one"] and p["failed_round"]["said"][0]["args"]["n"] == 8 and "the numbers differ" in words(p["failed_round"]["said"])


def test_two_tables_are_never_counted_together(tmp_path):
    path = study(tmp_path, {"A2,4": "nothing", "B4,6": "fail"}, a="2, 3, 4", tables=2)
    run(path)
    for table, name, other, code in (("T1", "design A", "design B", "no_file"), ("T2", "design B", "design A", "exit")):
        c, boss = results(path, table)
        assert head(c).startswith(f"1 of 6 runs of {name} did not come back") and c["counted"]["table"] == name and c["counted"]["missing"]["again"] == 1
        assert sum(x["args"]["n"] for x in next(p for x in c["head"]["lines"] for p in x["parts"] if p["code"] == "h_why")["args"]["items"]) == 1
        assert f"{name} is one of the 2 tables" in boss and f"{other}: best" in boss
        why = web.post("/api/sweeps/no-result", json={"study_path": path, "rounds": c["counted"]["missing"]["rounds"], "table": table}).json()["runs"]
        assert [(x["table"], x["why"]["code"]) for x in why] == [(table, code)]
    was = len(journal(tmp_path))
    (tmp_path / "do.json").write_text("{}")
    r = web.post("/api/sweeps/loop/again", json={"study_path": path, "rounds": [1], "table": "T1"}).json()
    _quiet(path)
    ran = journal(tmp_path)[was:]
    assert r["again"] == 1 and [(x["table"], x["a"], x["b"]) for x in ran] == [("A", 2, 4)]                     # one, and of the table on the screen


@pytest.mark.parametrize("tables", [1, 2])
def test_why_lists_what_is_counted(tmp_path, tables):
    path = study(tmp_path, {"*": "fail"} if tables == 1 else {"A2,4": "nothing", "A3,4": "fail", "B4,6": "fail"}, a="2, 3, 4", tables=tables)
    run(path)
    assert len(whole.no_result(S.load(path))) == (6 if tables == 1 else 3)


def test_a_file_that_cannot_be_read_stays_its_runs_when_others_are_sent_again(tmp_path):
    """The walk: the other table's run sent again, and this one's "could not be read" became "wrote no result file"."""
    path = study(tmp_path, {"A2,4": "bad", "B4,6": "fail"}, a="2, 3, 4", tables=2)
    run(path)
    (tmp_path / "do.json").write_text(json.dumps({"A2,4": "bad"}))
    web.post("/api/sweeps/loop/again", json={"study_path": path, "rounds": [1], "table": "T2"})
    _quiet(path)
    s = S.load(path)
    assert [x["why"]["code"] for x in whole.no_result(s)] == ["bad_file"] and [p.state for p in s.history[0].proposals].count("done") == 11


def test_a_run_that_came_back_since_the_last_look_is_not_asked_why(tmp_path):
    """A round's table is written at the first look after its end: until then *Why?* listed the run that had just come back, with no reason beside it."""
    path = study(tmp_path, {"A2,4": "nothing", "B4,6": "fail"}, a="2, 3, 4", tables=2)
    run(path)
    (tmp_path / "do.json").write_text(json.dumps({"A2,4": "nothing"}))
    web.post("/api/sweeps/loop/again", json={"study_path": path, "rounds": [1], "table": "T2"})
    while L.running(S.load(path)) or loop.busy(S.load(path)):             # (nobody looks at the round meanwhile)
        time.sleep(.1)
    assert [(x["table"], x["why"]["code"]) for x in whole.no_result(S.load(path))] == [("T1", "no_file")]


def test_nothing_is_left_only_when_columns_says_so(tmp_path):
    """Near the best had nothing new: "every combination of the values typed was run" - of 2 that were not."""
    from svcore import run_pool
    path = study(tmp_path, {}, limits=["cost <= 2.6"], n=2)
    d = json.loads(open(path).read())
    d["next"]["strategy"] = "near"
    d["start"]["pick"] = {"how": "first", "n": 3}
    d["shared"].append({"name": "shape"})
    d["search"]["params"]["shape"] = {"text": "x, y"}
    d["options"] = {"column": "shape", "values": {"x": {"params": []}, "y": {"params": []}}}
    with open(path, "w") as f:
        json.dump(d, f)
    run(path)
    for _ in range(12):
        t = loop.round_table(S.load(path))
        left = run_pool.summary(S.load(path))["not_run_runs"]
        if t["kind"] == "exhausted":
            break
        run(path)
    assert t["kind"] == "exhausted" and bool(t["rest"]) == bool(left) and (not left or t["rest"]["n"] == left and t["rest"]["how"] == "typed")
    if left:
        d = json.loads(open(path).read())
        d["next"]["strategy"] = "pool"
        with open(path, "w") as f:
            json.dump(d, f)
        assert 0 < loop.round_table(S.load(path))["counts"]["runs"] <= left                # ... and the button's round is of those


def test_an_error_is_said_while_it_is_so(tmp_path):
    """All failed, the program mended, *Run the 8 again* and Stop: "No run of round 1 gave a result" stood beside "6 of 16 came back"."""
    path = study(tmp_path, {"*": "fail"})
    web.post("/api/sweeps/loop", json={"study_path": path, "action": "next"})
    _quiet(path)
    said = loop.progress(S.load(path))
    assert "No run of round 1 gave a result" in said["error"] and said["state"] == "error"
    (tmp_path / "do.json").write_text(json.dumps({"1,4": "fail"}))
    web.post("/api/sweeps/launcher/rerun-failed", json={"study_path": path, "round": 1})
    _quiet(path)
    now = loop.progress(S.load(path))
    assert now["error"] == "" and now["state"] != "error" and now["last"]["back"] == 7


def test_the_missing_go_on_with_no_goal(tmp_path):
    """"Go on with the missing 10" was grey for want of a goal: it asks for none."""
    path = study(tmp_path, {})
    d = json.loads(open(path).read())
    d["tables"][0]["objective"] = {"expr": "", "sense": "min"}
    with open(path, "w") as f:
        json.dump(d, f)
    loop.write_next(S.load(path))
    s = S.load(path)
    L._write_record(L.round_dir(s, s.history[0]), {"started": 1.0, "ended": {"reason": "stopped", "at": 2.0}, "exit_codes": {p.run_id: 143 for p in s.history[0].proposals}})
    d = json.loads(open(path).read())
    d["history"][0]["sent"] = True
    for p in d["history"][0]["proposals"]:
        p["state"] = "submitted"
    with open(path, "w") as f:
        json.dump(d, f)
    web.post("/api/sweeps/loop", json={"study_path": path, "action": "next"})
    _quiet(path)
    assert {p.state for p in S.load(path).history[0].proposals} == {"done"}
