"""L1 (a signer, 2026-12-25): *Run the written files* after another round emptied that round's results - 12 files became 0. The class:
whatever is pressed on the Run screen, in any order, every result file that was there is still there with the same bytes - in its place,
or in an `old_<date-time>` folder beside it."""
import json
import os
import random
import sys
import threading

import pytest
from study_clock import no_waiting, real, time  # noqa: F401
from fastapi.testclient import TestClient

from app.main import app
from svcore import launcher as L
from svcore import loop
from svcore import study as S

web = TestClient(app)
PROGRAM = r'''
import json, os, sys, time
p = json.load(open(sys.argv[1]))
time.sleep(.05)
os.makedirs(os.path.dirname(p["out"]), exist_ok=True)
bad = p["a"] % 4 == 0 and not os.path.exists(os.path.join(p["study_dir"], "mended"))
open(p["out"], "w").write(("no result %s" % time.time_ns()) if bad else "a,y,note,run_id\n%s,%s,%s,%s\n" % (p["a"], p["a"] * 2, time.time_ns(), p["run_id"]))
sys.exit(1 if bad else 0)
'''


def _study(tmp, folder, clean, name="{{run_id}}"):
    (tmp / "program.py").write_text(PROGRAM)
    d = {"version": 1, "name": "kept", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"y": "output"}, "objective": {"expr": "y", "sense": "min"}}],
         "shared": [{"name": "a"}], "search": {"params": {"a": {"text": "1:1:60"}}}, "start": {"grid": 4, "scenarios": {"T1": {}}, "pick": {"how": "first", "n": 3}},
         "next": {"strategy": "pool", "pick": {"how": "first", "n": 3}},
         "launcher": {"submit": [sys.executable, str(tmp / "program.py"), "{{params_file}}"], "submit_mode": "run", "local_workers": 2, "params_name": "{{table}}/{{run_id}}.json",
                      "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "study_dir": "{{study_dir}}", "out": "{{results_dir}}/stat_%s.csv"}' % name,
                      "results": {"dir": folder, "pattern": "stat_*.csv", "clean": clean}}}
    path = tmp / "kept.svstudy.json"
    path.write_text(json.dumps(d))
    return str(path)


def _there(tmp):
    return {open(os.path.join(d, f), "rb").read() for d, _s, fs in os.walk(tmp) for f in fs if f.startswith("stat_")}


def _quiet(path):
    end = time.time() + 60
    while time.time() < end and loop.progress(S.load(path))["running"]:
        time.sleep(.05)


def _written(path):
    """The round *Run the written files* starts (RunPanel): written, and never sent."""
    r = L.written(S.load(path))
    return r and r.round


def test_the_written_round_is_the_one_that_is_sent(tmp_path):
    path = _study(tmp_path, "{{round_dir}}/results", "always")
    loop.run_round(S.load(path))
    loop.write_next(S.load(path))                                                   # round 2: only written
    loop.run_round(S.load(path))                                                    # round 3 runs
    three = tmp_path / "next" / "round_3" / "results"
    before = {f.name: f.read_bytes() for f in three.iterdir()}
    assert len([f for f in before if f.startswith("stat_")]) == 3
    assert _written(path) == 2
    for confirmed in (False, True):                                                 # as the button sends it, with no round named too
        r = web.post("/api/sweeps/launcher/submit", json={"study_path": path, "confirmed": confirmed}).json()
        assert r["round"] == 2, r
    _quiet(path)
    s = S.load(path)
    assert {f.name: f.read_bytes() for f in three.iterdir()} == before
    assert len(list((tmp_path / "next" / "round_2" / "results").glob("stat_*"))) == 3
    assert all(p.state != "pending" for p in s.history[1].proposals) and [p["round"] for p in loop.points(s)] == [1, 2, 3]
    # nothing waits any more: refused, and nothing is touched
    (tmp_path / "mended").write_text("")
    for k in (3, 2, 1):
        if any(p.state == "failed" for p in S.load(path).history[k - 1].proposals):
            loop.send(S.load(path), lambda: L.rerun_failed(S.load(path), k))
            _quiet(path)
    before = {f.name: f.read_bytes() for f in three.iterdir()}
    r = web.post("/api/sweeps/launcher/submit", json={"study_path": path, "confirmed": True, "clean": True})
    assert r.status_code == 409 and "already ran" in r.text, r.text
    assert {f.name: f.read_bytes() for f in three.iterdir()} == before


def test_run_again_on_a_round_that_was_only_written_sends_it(tmp_path):
    """B6: Results' *Run the 24 again* answered "Round 2 has no failed run to send again"."""
    path = _study(tmp_path, "{{round_dir}}/results", "always")
    (tmp_path / "mended").write_text("")
    loop.run_round(S.load(path))
    loop.write_next(S.load(path))
    loop.run_round(S.load(path))
    s = S.load(path)
    assert loop.send(s, lambda: L.rerun_failed(s, 2))["again"] == 3
    _quiet(path)
    assert all(p.state == "done" for r in S.load(path).history for p in r.proposals)


@pytest.mark.parametrize("folder, clean, name", [("{{round_dir}}/results", "always", "{{run_id}}"), ("{{study_dir}}/results", "always", "{{run_index}}"),
                                                 ("{{study_dir}}/results", "never", "{{run_index}}"), ("{{study_dir}}/stat/round_{{round}}", "ask", "{{run_index}}")])
@pytest.mark.parametrize("seed", [1, 2])
def test_no_order_of_the_buttons_loses_a_result(tmp_path, folder, clean, name, seed):
    path, rnd, pressed = _study(tmp_path, folder, clean, name), random.Random(seed), []

    def press(what):
        s = S.load(path)
        if what == "write":
            loop.write_next(s)
        elif what in ("run", "go_on"):
            loop.run_round(s, clean=rnd.choice([True, False]) if clean == "ask" else None)
        elif what == "stop":
            th = threading.Thread(target=lambda: _try(lambda: loop.run_round(S.load(path))))
            th.start()
            time.sleep(rnd.random() * .3)
            loop.stop(S.load(path), now=True)
            th.join(60)
        elif what == "written":
            r = web.post("/api/sweeps/launcher/submit", json={"study_path": path, "confirmed": True, **({"round": k} if (k := _written(path)) else {})})
            assert r.status_code in (200, 409), r.text
        elif what == "again" and s.history:
            loop.send(s, lambda: L.rerun_failed(s, rnd.choice(s.history).round))
        elif what == "mend":
            (tmp_path / "mended").write_text("")
        elif what == "start_over":
            loop.start_over(s)
        elif what == "read" and s.history:                                          # Data > Details: *Read the results now*, of any round
            r = web.post("/api/sweeps/launcher/merge", json={"study_path": path, "round": rnd.choice(s.history).round})
            assert r.status_code == 200, r.text

    def _try(f):
        try:
            f()
        except (L.LauncherError, ValueError):                                     # refused: said, and nothing done
            pass
    had, read = set(), {}
    for _ in range(18):
        what = rnd.choice(["write", "run", "run", "stop", "go_on", "written", "again", "again", "mend", "start_over", "read", "read"])
        pressed.append(what)
        _try(lambda: press(what))
        _quiet(path)
        now = _there(tmp_path)
        assert not had - now, (pressed, len(had - now))
        had |= now
        rows = {} if what == "start_over" else read                                 # (it asks: nothing of before is counted any more)
        assert not set(rows) - set(_rows(path)), (pressed, sorted(set(rows) - set(_rows(path))))
        read = _rows(path)
    assert len(had) > 6


# ------------------------------------------------------------------ the rows: what was read stays read (2026-12-25, a second signer)

def _rows(path):
    """(round, run) -> its result, of every row of the study's own table that has one."""
    import pandas as pd
    s = S.load(path)
    f = L.whole_path(s, "T1")
    if not s.history or not os.path.isfile(f):
        return {}
    t = pd.read_csv(f)
    t = t[t["state"].isin(["done"]) & t["y"].notna()] if "y" in t.columns else t[:0]
    return {(int(r), i): y for r, i, y in zip(t["round"], t["run_id"], t["y"])}


@pytest.mark.parametrize("name", ["{{run_id}}", "{{run_index}}"])
def test_reading_an_earlier_round_again_keeps_what_was_read(tmp_path, name):
    """*Empty it* before round 2 moved round 1's files aside; *Read the results now* on round 1: "0 of 24 runs are in", and its 24 rows left the table."""
    path = _study(tmp_path, "{{study_dir}}/results", "always", name)
    (tmp_path / "mended").write_text("")
    loop.run_round(S.load(path))
    loop.run_round(S.load(path))
    had = _rows(path)
    assert len(had) == 6
    r = web.post("/api/sweeps/launcher/merge", json={"study_path": path, "round": 1}).json()
    assert _rows(path) == had and (r["back"], r["missing"], len(r["failed"])) == (3, 0, 0), r
    assert r["kept"]["n"] == 3 and "old_" in r["kept"]["where"] and os.path.isdir(tmp_path / r["kept"]["where"]), r
    st = web.get("/api/sweeps/launcher/status", params={"study_path": path, "round": 1}).json()
    assert st["counts"] == {"submitted": 0, "done": 3, "failed": 0, "missing": 0}
    assert all(p.state == "done" for p in S.load(path).history[0].proposals)


def test_start_over_says_where_each_thing_went(tmp_path):
    """L3: "the earlier rounds are in next/old_…" - the result files were in work/results/old_…, not said."""
    path = _study(tmp_path, "{{study_dir}}/work/results/round_{{round}}", "never")
    (tmp_path / "mended").write_text("")
    loop.run_round(S.load(path))
    loop.run_round(S.load(path))
    r = web.post("/api/sweeps/loop", json={"study_path": path, "action": "start_over"}).json()["started_over"]
    assert os.path.isdir(os.path.join(r["moved_to"], "round_1")) and len(r["results"]) == 1, r
    assert r["results"][0] != r["moved_to"] and r["files"] == 6 == sum(f.startswith("stat_") for _d, _s, fs in os.walk(r["results"][0]) for f in fs)
    # in the round's own folder: one place, said once
    (tmp_path / "b").mkdir()
    path = _study(tmp_path / "b", "{{round_dir}}/results", "never")
    loop.run_round(S.load(path))
    assert web.post("/api/sweeps/loop", json={"study_path": path, "action": "start_over"}).json()["started_over"]["results"] == []


def test_the_demos_reset_says_where_its_rounds_went(tmp_path, monkeypatch):
    """L2: 1,559 files were moved aside, and nothing said so."""
    from svcore import demo
    monkeypatch.setattr(demo, "workdir", lambda src: str(tmp_path / "work"))
    src = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "smart_sweep_demo", "demo.svstudy.json"))
    monkeypatch.setattr(demo, "progress", lambda s: {"points": []})
    step = lambda a: web.post("/api/sweeps/demo/step", json={"study_path": src, "action": a}).json()                          # noqa: E731
    demo.prepare(src)
    (tmp_path / "work" / "next" / "round_1").mkdir(parents=True)
    (tmp_path / "work" / "next" / "round_1" / "a.csv").write_text("1")
    to = step("reset")["started_over"]["moved_to"]
    assert os.path.isfile(os.path.join(to, "next", "round_1", "a.csv")) and "old_" in os.path.basename(to)


@pytest.mark.parametrize("clean", ["always", "never"])
def test_a_written_round_that_the_users_own_program_ran_is_read_and_not_run_again(tmp_path, clean):
    """*Only write the files* is for a launcher of one's own: with its results there, *Run* goes on to round 2 - it does not send round 1 over them."""
    path = _study(tmp_path, "{{round_dir}}/results", clean)
    (tmp_path / "mended").write_text("")
    loop.write_next(S.load(path))
    res = tmp_path / "next" / "round_1" / "results"
    res.mkdir(parents=True, exist_ok=True)
    for p in S.load(path).history[0].proposals:
        (res / f"stat_{p.run_id}.csv").write_text(f"a,y,note,run_id\n{p.values['a']},{p.values['a'] * 2},mine,{p.run_id}\n")
    had = {f.name: f.read_bytes() for f in res.iterdir()}
    assert not loop.progress(S.load(path))["again"] and L.written(S.load(path)).round == 1          # (looking changes nothing)
    loop.run_round(S.load(path))
    s = S.load(path)
    assert {f.name: f.read_bytes() for f in res.iterdir()} == had
    assert [r.round for r in s.history] == [1, 2] and all(p.state == "done" for r in s.history for p in r.proposals)
    assert len(_rows(path)) == 6 and [p["round"] for p in loop.points(s)] == [1, 2]


def _by_own_launcher(path, some=None):
    """The user's own launcher runs the written round's files (all, or the first `some`): one result per run, by its id."""
    s = S.load(path)
    r = L.written(s)
    if r is None:
        return 0
    d = L.read_dir(s, "T1", r.round)
    os.makedirs(d, exist_ok=True)
    for p in r.proposals[:some]:
        with open(os.path.join(d, f"stat_{p.run_id}.csv"), "w") as f:
            f.write(f"a,y,note,run_id\n{p.values['a']},{p.values['a'] * 2},mine {time.time_ns()},{p.run_id}\n")
    return len(r.proposals[:some])


@pytest.mark.parametrize("some, clean", [(None, False), (None, True), (2, False)])
def test_run_the_written_round_reads_what_his_own_launcher_ran(tmp_path, some, clean):
    """L1: "Empty before round 1?" - Keep them -, and every result was moved to `old_…` and every run done again. One way of sending a round, whichever button."""
    path = _study(tmp_path, "{{round_dir}}/results", "ask")
    (tmp_path / "mended").write_text("")
    loop.write_next(S.load(path))
    n = _by_own_launcher(path, some)
    res = tmp_path / "next" / "round_1" / "results"
    had = {f.name: f.read_bytes() for f in res.iterdir()}
    ask = web.post("/api/sweeps/launcher/submit", json={"study_path": path, "round": 1}).json()             # what the button asks first
    assert ask["there"] == n and ask["submitted"] == 3 - n, ask
    r = web.post("/api/sweeps/launcher/submit", json={"study_path": path, "round": 1, "confirmed": True, "clean": clean}).json()
    _quiet(path)
    now = {f.name: f.read_bytes() for f in res.iterdir() if f.name.startswith("stat_")}
    assert {k: now.get(k) for k in had} == had and len(now) == 3 and not list(tmp_path.rglob("old_*")), (r, sorted(now))
    assert (r["there"], r["submitted"]) == (n, 3 - n) and len(_rows(path)) == 3
    s = S.load(path)
    assert all(p.state == "done" for p in s.history[0].proposals) and [p["round"] for p in loop.points(s)] == [1]


def test_two_readers_at_once_never_write_a_round_twice(tmp_path, monkeypatch):
    """The walk: the page's poll and the loop's own thread both added round 2 to the study's table - every run of it was counted twice."""
    import shutil
    path = _study(tmp_path, "{{round_dir}}/results", "never")
    (tmp_path / "mended").write_text("")
    loop.run_round(S.load(path))
    was = L.whole_table
    monkeypatch.setattr(L, "whole_table", lambda *a: "")
    loop.run_round(S.load(path))
    monkeypatch.setattr(L, "whole_table", was)
    copy, seen = shutil.copyfile, []

    def slow(a, b):
        if not seen and str(a).endswith("collected_T1.csv"):
            seen.append(a)
            th = threading.Thread(target=lambda: was(S.load(path), "T1"))                      # the other reader, while this one is on it
            th.start()
            th.join(1.5)
        return copy(a, b)
    monkeypatch.setattr(shutil, "copyfile", slow)
    was(S.load(path), "T1")
    time.sleep(.5)
    import pandas as pd
    t = pd.read_csv(L.whole_path(S.load(path), "T1"))
    assert seen and len(t) == 6 and t["run_id"].is_unique, len(t)


@real
def test_a_run_that_ended_after_the_app_was_killed_is_read(tmp_path, monkeypatch):
    """The walk: the app was killed and opened again while a program it had started still ran - its result, there a moment later, was in no table."""
    import subprocess
    path = _study(tmp_path, "{{round_dir}}/results", "never")
    (tmp_path / "mended").write_text("")
    p = tmp_path / "program.py"
    p.write_text(p.read_text().replace("time.sleep(.05)", "open('started.txt', 'a').write('x'); end = time.time() + 600\nwhile not os.path.exists('go') and time.time() < end: time.sleep(.02)"))
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    app_ = subprocess.Popen([sys.executable, "-c", f"import sys; sys.path.insert(0, {here!r}); from svcore import loop, study as S; loop.run_round(S.load({path!r}))"],
                            cwd=tmp_path, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    end = time.time() + 240
    while time.time() < end and sum(len(f.read_text()) for f in tmp_path.rglob("started.txt")) < 2:       # (two run at a time, and wait for the test)
        time.sleep(.05)
    app_.kill()
    app_.wait()

    def back():
        return web.get("/api/sweeps/loop/progress", params={"study_path": path}).json()["interrupted"]["back"]
    assert back() == 0                                                              # opened again at once: nothing is there yet
    monkeypatch.setattr(loop, "LOOK_AGAIN_S", 0, raising=False)
    for d in {f.parent for f in tmp_path.rglob("started.txt")}:
        (d / "go").write_text("")
    end = time.time() + 240
    while time.time() < end and back() < 2:
        time.sleep(.1)
    assert back() == 2 and len(_rows(path)) == 2                                    # (two ran at a time; the third never started)


def test_a_round_that_ended_as_the_app_was_killed_is_read(tmp_path, monkeypatch):
    """The walk (one of 60): killed after the round's end was written and before its results were in the table - they were in no table, and nothing said so."""
    path = _study(tmp_path, "{{round_dir}}/results", "never")
    (tmp_path / "mended").write_text("")
    with monkeypatch.context() as m:
        m.setattr(L, "_collect", lambda *a, **k: (_ for _ in ()).throw(KeyboardInterrupt()))                 # (the process is gone here)
        with pytest.raises(KeyboardInterrupt):
            loop.run_round(S.load(path))
    assert not _rows(path) and L._read_record(L.round_dir(S.load(path), S.load(path).history[0])).get("ended")
    loop._LOOKED.clear()
    p = web.get("/api/sweeps/loop/progress", params={"study_path": path}).json()
    assert len(_rows(path)) == 3 and [x["round"] for x in p["points"]] == [1]
