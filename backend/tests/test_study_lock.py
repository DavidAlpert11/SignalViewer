"""E2: one runner per study across programs (svcore/study_lock.py)."""
import threading
import json
import os
import subprocess
import sys
import textwrap
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from signalviewer.study import main as cli
from svcore import loop, study_lock, study_save
from svcore import study as studies

client = TestClient(app)
BACKEND = os.path.join(os.path.dirname(__file__), "..")


@pytest.fixture
def study(tmp_path):
    p = str(tmp_path / "s.svstudy.json")
    d = {"version": 1, "name": "s", "tables": [{"id": "T1", "paths": []}], "shared": [{"name": "Kp"}],
         "search": {"params": {"Kp": {"values": [1, 2]}}}, "start": {"grid": 2}, "launcher": {"submit": [sys.executable, "-c", "pass"]}}
    studies.save(studies.loads(json.dumps(d), p))
    return p


def other(path):
    """Another process that holds the study (round 5) until its input is closed."""
    code = textwrap.dedent("""
        import sys
        from svcore import study_lock
        with study_lock.running(sys.argv[1]):
            study_lock.say_round(sys.argv[1], 5)
            print("ready", flush=True)
            sys.stdin.read()
    """)
    p = subprocess.Popen([sys.executable, "-c", code, path], cwd=BACKEND, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "ready"
    return p


def test_a_second_runner_is_refused_and_told_who(study, capsys):
    was = open(study, "rb").read()
    p = other(study)
    try:
        with pytest.raises(loop.Busy) as e:
            loop.run_round(studies.load(study))
        assert "command line" in str(e.value) and "round 5" in str(e.value) and str(p.pid) in str(e.value)
        for action in ("next", "run", "start_over", "reset"):
            r = client.post("/api/sweeps/loop", json={"study_path": study, "action": action})
            assert r.status_code == 409 and r.headers["X-Sweeps-Code"] == "study_busy" and "round 5" in r.text, action
        pr = client.get("/api/sweeps/loop/progress", params={"study_path": study}).json()
        assert pr["running"] and pr["runner"]["round"] == 5 and pr["runner"]["by"] == "cli"
        for args in (["loop", study, "--yes"], ["next", study]):
            assert cli(args) == 1
            assert "round 5" in capsys.readouterr().err
        r = client.post("/api/sweeps/next-runs", json={"study_path": study, "write": True, "as_shown": True})
        assert r.status_code == 400 and "round 5" in r.text
        assert open(study, "rb").read() == was             # none of them wrote anything
    finally:
        p.stdin.close()
        p.wait(20)
    assert study_lock.runner(study) is None and study_lock.leftovers(os.path.dirname(study)) == []


def test_a_dead_runner_does_not_block(study):
    p = other(study)
    p.kill()
    p.wait(20)
    assert os.path.exists(study_lock.lock_file(study))
    assert study_lock.runner(study) is None
    with study_lock.running(study):
        assert study_lock.held(study)
        with study_lock.running(study):                    # the same program inside itself
            pass
        assert study_lock.held(study)
    assert study_lock.leftovers(os.path.dirname(study)) == []


def test_another_computers_lock_names_the_file(study):
    f = study_lock.lock_file(study)
    json.dump({"by": "app", "pid": 4, "host": "bench-7", "since": "2026-12-23T10:00:00", "round": 2, "token": "x"}, open(f, "w"))
    with pytest.raises(study_lock.StudyBusy) as e:
        study_lock.acquire(study)
    assert "bench-7" in str(e.value) and f in str(e.value)


def test_a_save_left_in_the_middle_does_not_block(study):
    f = os.path.join(os.path.dirname(study), "." + os.path.basename(study) + ".saving")
    open(f, "w").close()
    os.utime(f, (time.time() - 60,) * 2)
    t = time.time()
    studies.save(studies.load(study))
    assert time.time() - t < 2 and not os.path.exists(f)


def test_writers_do_not_lose_each_other(study):
    """Several processes each add their own parameter at once: all of them are in the file."""
    code = textwrap.dedent("""
        import json, sys
        from svcore import study as studies
        s = studies.load(sys.argv[1])
        s.search.params[sys.argv[2]] = {"values": [1]} if isinstance(next(iter(s.search.params.values())), dict) else type(next(iter(s.search.params.values())))(values=[1])
        studies.save(s)
    """)
    ps = [subprocess.Popen([sys.executable, "-c", code, study, f"x{i}"], cwd=BACKEND) for i in range(5)]
    assert all(p.wait(60) == 0 for p in ps)
    assert {f"x{i}" for i in range(5)} <= set(studies.load(study).search.params)


def test_a_mark_that_somebody_reads_this_moment_is_still_taken_away(study, monkeypatch):
    """Windows: a file somebody has open cannot be deleted. The mark of a save that is over stayed, and the next ones wrote with no lock after 5 s."""
    real, no = os.unlink, []

    def held(f, *a, **k):
        if str(f).endswith(".saving") and len(no) < 5:
            no.append(f)
            raise PermissionError(13, "held by another program", f)
        return real(f, *a, **k)
    monkeypatch.setattr(os, "unlink", held)
    with study_lock.writing(study):
        pass
    assert len(no) == 5 and not [f for f in os.listdir(os.path.dirname(study)) if f.endswith(".saving")]


def test_what_was_shown_is_what_is_written(study):
    """Write next: the study was changed by another program after the table was shown - said, not written."""
    up = loop.upcoming(studies.load(study))
    s = studies.load(study)
    s.search.params["Kp"].values = [1, 2, 3]
    studies.save(s)
    was = open(study, "rb").read()
    r = client.post("/api/sweeps/next-runs", json={"study_path": study, "write": True, "as_shown": True, "shown": up.proposal})
    assert r.status_code == 400 and "not the ones the table showed" in r.text and open(study, "rb").read() == was
    up = loop.upcoming(studies.load(study))
    r = client.post("/api/sweeps/next-runs", json={"study_path": study, "write": True, "as_shown": True, "shown": up.proposal})
    assert r.status_code == 200 and len(studies.load(study).history) == 1


def test_progress_of_two_studies_in_one_folder(study, tmp_path):
    two = str(tmp_path / "two.svstudy.json")
    s = studies.load(study)
    studies.save(studies.loads(json.dumps(studies.to_dict(s)), two))
    a, b = loop.progress_path(s), None
    json.dump([{"round": 1, "runs": 3, "best": 1.0, "values": {"Kp": 1}, "gap_pct": None, "study": "s.svstudy.json"}], open(a, "w"))
    b = loop.progress_path(studies.load(two))
    assert a != b and loop.progress(studies.load(two))["points"] == []
    assert len(loop.progress(s)["points"]) == 1


def test_two_threads_of_this_program_hold_it_together(tmp_path):
    """A recording and a round asked at the same moment: the second is not told that another program runs the study, and the
    study stays held until the last of them has ended."""
    path = str(tmp_path / "a.svstudy.json")
    for _ in range(60):
        gate, said, first_out = threading.Barrier(2), [], threading.Event()

        def go(last):
            try:
                gate.wait()
                with study_lock.running(path):
                    if last:
                        first_out.wait(5)
                        said.append(os.path.exists(study_lock.lock_file(path)) and study_lock.held(path))
            except Exception as e:       # noqa: BLE001
                said.append(e)
            finally:
                if not last:
                    first_out.set()
        ts = [threading.Thread(target=go, args=(k,)) for k in (False, True)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        assert said == [True]
        assert not os.path.exists(study_lock.lock_file(path)) and not study_lock.held(path)


def test_another_study_saved_over_one_with_rounds_keeps_the_old_beside_it(tmp_path):
    """People test: a new study from a template was offered last week's name and wrote over its four rounds."""
    from svcore import study as S
    p = str(tmp_path / "wing.svstudy.json")
    old = {"version": 1, "name": "wing", "tables": [], "history": [{"round": 1, "date": "2026-12-20T10:00:00", "proposals": []}]}
    assert "kept" not in study_save.save_edits(p, old, None)                              # a new file
    new = {"version": 1, "name": "new", "tables": []}
    r = study_save.save_edits(p, new, None)
    assert r["saved"] and os.path.basename(r["kept"]) == "wing (before).svstudy.json"
    assert S.load(r["kept"]).history[0].round == 1 and S.load(p).name == "new"
    assert "kept" not in study_save.save_edits(p, {**new, "name": "again"}, None)         # nothing to lose there now
    study_save.save_edits(p, old, None)
    assert "kept" not in study_save.save_edits(p, {**old, "name": "renamed"}, None)       # the same rounds: the same study
    assert study_save.save_edits(p, new, None)["kept"].endswith("wing (before 2).svstudy.json")


def test_the_replaced_studys_results_stay_its_own(tmp_path):
    """Noam: Replace, then Run: result_1 .. 4 of the replaced study were written over, and its runs were shown as the new one's."""
    import json as _json
    import sys as _sys
    from svcore import launcher, loop
    from svcore import study as S
    from svcore import sweeps_common
    (tmp_path / "prog.py").write_text("import csv, os, sys\no, n, az = sys.argv[1], sys.argv[2], float(sys.argv[3])\nos.makedirs(o, exist_ok=True)\n"
                                      "w = csv.writer(open(os.path.join(o, 'result_%s.csv' % n), 'w', newline='')); w.writerow(['az', 'miss']); w.writerow([az, abs(az - 60)])\n")
    p = str(tmp_path / "wing.svstudy.json")
    d = {"version": 1, "name": "wing", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"miss": "output"},
                                                   "objective": {"expr": "miss", "sense": "min"}}],
         "shared": [{"name": "az"}], "search": {"params": {"az": {"text": "20, 40, 80", "values": [20, 40, 80]}}}, "start": {"grid": 3},
         "launcher": {"submit": [_sys.executable, str(tmp_path / "prog.py"), "{{results_dir}}", "{{run_index}}", "{{az}}"], "local_workers": 2,
                      "results": {"dir": "{{study_dir}}/stat/round_{{round}}", "pattern": "result_*.csv"}}}
    with open(p, "w") as f:
        _json.dump(d, f)
    loop.run_round(S.load(p))
    old = S.load(p)
    where = launcher.read_dir(old, old.tables[0].id, 1)
    before = {f: open(os.path.join(where, f)).read() for f in os.listdir(where) if f.endswith(".csv")}
    assert len(before) == 3
    new = _json.loads(open(p).read())
    new["history"] = []
    new["name"] = "again"
    r = study_save.save_edits(p, new, None)
    kept, now = S.load(r["kept"]), S.load(p)
    assert launcher.read_dir(kept, kept.tables[0].id, 1) == where
    assert not loop.points(now) and [x["round"] for x in loop.points(kept)] == [1]
    loop.run_round(S.load(p))
    now = S.load(p)
    assert launcher.read_dir(now, now.tables[0].id, 1) != where and len(now.history) == 1
    assert {f: open(os.path.join(where, f)).read() for f in before} == before
    assert len(sweeps_common.rank(S.load(r["kept"]))["rows"]) == 3


def test_a_lock_being_taken_is_not_another_threads_dead_one(tmp_path, monkeypatch):
    """A lock on its way to a manager (`hand`): the app's look at the study (settle) at that moment took it for one left behind - the file is made a
    moment before this process remembers it - or shared it and let go of it as it left. The manager found none and ended without a word."""
    study = str(tmp_path / "x.svstudy.json")
    real, seen = study_lock._create, []

    def look():
        study_lock.clear_dead(study)
        try:
            with study_lock.running(study):
                seen.append("in")
        except study_lock.StudyBusy:
            seen.append("busy")

    def slow(file, info):
        made = real(file, info)
        if made and threading.current_thread() is threading.main_thread():
            th = threading.Thread(target=look, daemon=True)
            th.start()
            th.join(1.0)
        return made
    monkeypatch.setattr(study_lock, "_create", slow)
    file = study_lock.acquire(study, hand=True)
    token = study_lock._HELD[file]
    monkeypatch.undo()
    end = time.monotonic() + 5
    while not seen and time.monotonic() < end:
        time.sleep(0.02)
    assert seen == ["busy"] and (study_lock._read(file) or {}).get("token") == token
    assert study_lock.handed(study, True, token) and not os.path.exists(file)


@pytest.mark.skipif(sys.platform == "win32", reason="ends its own process tree by another command there")
def test_one_that_ends_itself_leaves_no_saving_behind(tmp_path):
    """A manager whose study was taken back ends itself (remote._lost). Its own thread may be about to save at that very moment:
    the lock of that save, made after it was looked for, stayed behind."""
    code = """import sys, threading, time
from svcore import study_lock
from svcore.launch import jobs, remote
go, made = threading.Event(), threading.Event()
jobs.write = lambda entry: (go.set(), made.wait(3))     # between what _lost does first and its end: the other thread saves
def save():
    go.wait()
    with study_lock.writing(sys.argv[1]):
        made.set()
        time.sleep(30)
threading.Thread(target=save, daemon=True).start()
remote._lost(sys.argv[1], {"id": "x"})
"""
    backend = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    r = subprocess.run([sys.executable, "-c", code, str(tmp_path / "night.svstudy.json")], cwd=backend, capture_output=True, text=True, timeout=60)
    assert r.returncode == 1 and "taken back" in r.stdout, r.stdout + r.stderr
    assert not study_lock.leftovers(str(tmp_path))
