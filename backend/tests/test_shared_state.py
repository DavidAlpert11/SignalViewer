"""What the program keeps between requests, asked by several at once (2027-01-01: stands_out.py gave 500 and wrong answers to two screens).
Each memory here is hammered by threads that switch very often: what failed did so within a second."""
import glob
import os
import re
import sys
import threading
import time
from types import SimpleNamespace

import pytest

BACK = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def hammered(*calls, secs=.7, each=3):
    """every call(k) over and over, `each` threads of each, k counting up: the errors any of them met"""
    errors, end = [], time.monotonic() + secs

    def work(call, start):
        k = start
        while time.monotonic() < end and not errors:
            try:
                call(k)
            except Exception as e:                      # noqa: BLE001 - which one is what the test says
                errors.append(repr(e))
            k += 1
    was = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    try:
        threads = [threading.Thread(target=work, args=(c, n * 7)) for c in calls for n in range(each)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
    finally:
        sys.setswitchinterval(was)
    return errors


def test_the_last_answers_are_kept_for_many_at_once():
    from svcore.recent import Recent
    kept = Recent(3)
    assert kept.put("a", 1) == [] and kept.put("b", 2) == [] and kept.put("c", 3) == [] and kept.get("a") == 1
    assert kept.put("d", 4) == [2] and kept.get("b") is None and sorted(kept.values()) == [1, 3, 4]
    assert not hammered(lambda k: (kept.get(k % 5), kept.put((k + 1) % 5, k), kept.values())) and len(kept) == 3


def test_no_memory_of_the_last_answers_is_kept_by_hand():
    """`move_to_end` / `popitem` / `pop(next(iter(` outside a lock is the fault above written again: svcore/recent.py does it under one"""
    locked = {"svcore/recent.py", "svcore/memcache.py", "svcore/models.py", "svcore/loop_usual.py", "app/live_figure.py", "app/routes/sweep.py", "app/open_tables.py",
              "app/basemap.py", "svcore/rounds/loop_run.py", "svcore/rounds/loop_shown.py", "app/loops.py", "app/departures.py", "app/validity.py",
              "svcore/sweep/shape.py"}
    found = []
    for f in glob.glob(os.path.join(BACK, "app", "**", "*.py"), recursive=True) + glob.glob(os.path.join(BACK, "svcore", "**", "*.py"), recursive=True):
        name = os.path.relpath(f, BACK).replace(os.sep, "/")
        with open(f, encoding="utf-8") as h:
            if name not in locked and re.search(r"\.move_to_end\(|\.popitem\(|\.pop\(next\(iter\(", h.read()):
                found.append(name)
    assert not found, f"use svcore.recent.Recent: {found}"


def test_formulas_drawn_by_many(monkeypatch):
    from svcore import latex
    monkeypatch.setattr(latex, "_snippet", lambda tex, kind, fmt: tex)
    assert not hammered(lambda k: latex.snippet(f"x_{k % 402}"))


def test_a_recordings_key_while_its_signals_are_edited():
    from app.store import store
    run = SimpleNamespace(signals={f"s{k}": SimpleNamespace(data=[], unit="") for k in range(200)})
    fake = SimpleNamespace(get=lambda rid: SimpleNamespace(run=run), _raw_version=lambda own: 0, read_as={}, transforms={})

    def edit(k):
        fake.transforms[f"r/{k % 300}"] = {"scale": k}
        fake.transforms.pop(f"r/{(k + 150) % 300}", None)
        run.signals[f"x{k % 300}"] = SimpleNamespace(data=[], unit="")
        run.signals.pop(f"x{(k + 150) % 300}", None)
    assert not hammered(lambda k: type(store).data_key(fake, "r"), edit)


def test_files_drags_remembered_for_many():
    from app.routes import export
    assert not hammered(lambda k: export.export_drag(export.DragRegister(token=f"token-{k % 500:012d}-0000")), secs=.5)


def test_two_that_ask_of_a_table_first_watch_its_end_once(monkeypatch):
    import pandas as pd

    from app.routes import sweep
    df, watched = pd.DataFrame({"a": [1]}), []
    monkeypatch.setattr(sweep.weakref, "finalize", lambda *a: watched.append(a) or time.sleep(0))
    gate = threading.Barrier(8)

    def ask():
        gate.wait()
        sweep._kept(df, "domain", "a", object)
    slow = {name: lambda self, k, of=of: (of(self, k), time.sleep(.01))[0] for name, of in (("get", dict.get), ("__contains__", dict.__contains__))}
    monkeypatch.setattr(sweep, "_PER_TABLE", type("Slow", (dict,), slow)())
    threads = [threading.Thread(target=ask) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(watched) == 1


def test_late_results_are_looked_at_while_a_round_writes_them(monkeypatch):
    from svcore.launch import results
    from svcore.rounds import loop_goal
    path = os.path.abspath("study.svstudy.json")
    monkeypatch.setitem(results.LATE, path, {k: 0.0 for k in range(2000)})
    study = SimpleNamespace(path=path)

    def write(k):
        results.LATE[path][2000 + k % 500] = 0.0
        results.LATE[path].pop(2000 + (k + 250) % 500, None)
    assert not hammered(lambda k: (results.looking(study), loop_goal._late(path)), write)


def test_a_reports_pictures_are_made_for_two_at_once(monkeypatch):
    from app import sweep_transfer
    from svcore.sweep import transfer
    answers = [{"n": k} for k in range(12)]
    monkeypatch.setattr(sweep_transfer, "_piece", lambda r, *a: str(r["n"]))
    monkeypatch.setattr(sweep_transfer, "_PIECES", {})
    memo = type(transfer._MEMO)(4)
    monkeypatch.setattr(transfer, "_MEMO", memo)

    def ask(k):
        r = answers[k % 12]
        memo.put(str(k % 12), (None, r))
        assert sweep_transfer.piece(r, f"summary{k % 40}", {}) == str(r["n"])
    assert not hammered(ask)


def test_whether_a_recording_is_judged_whole_for_many(monkeypatch):
    from app import validity
    run = SimpleNamespace(time_offset=0.0)
    fake = SimpleNamespace(get=lambda rid: SimpleNamespace(run=run), data_key=lambda rid: rid)
    monkeypatch.setattr(validity, "_airborne", lambda store, rid: {"of": rid})
    monkeypatch.setattr(validity, "_CACHE", type(validity._CACHE)())
    import app.sites
    monkeypatch.setattr(app.sites, "vehicle_drawn", lambda store, rid: "")

    def ask(k):
        assert validity.active_window(fake, f"r{k % 70}") == {"of": f"r{k % 70}"}          # never another's, never nothing
    assert not hammered(ask, each=6)


def test_what_takes_seconds_is_worked_out_once_for_all_who_ask_at_once():
    from svcore.recent import Recent
    kept, made = Recent(2), []

    def work():
        time.sleep(.2)
        made.append(1)
        return "answer"
    got = []
    threads = [threading.Thread(target=lambda: got.append(kept.once("k", work))) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(10)
    assert got == ["answer"] * 6 and len(made) == 1 and not kept._making
    assert kept.once("k", work, good=lambda v: False) == "answer" and len(made) == 2                # what no longer stands is made anew
    with pytest.raises(ZeroDivisionError):
        kept.once("bad", lambda: 1 / 0)
    assert kept.once("bad", lambda: 5) == 5 and not kept._making


def test_the_navigation_of_one_recording_is_solved_once_for_two(monkeypatch):
    from svcore import ins
    solved = []
    monkeypatch.setattr(ins, "_key", lambda signals, params: "same")
    monkeypatch.setattr(ins, "_solve", lambda signals, params: time.sleep(.2) or solved.append(1) or {"n": 1})
    monkeypatch.setattr(ins, "_CACHE", type(ins._CACHE)(3))
    threads = [threading.Thread(target=ins.solve, args=([], {})) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(10)
    assert len(solved) == 1


def test_a_formula_that_tex_could_not_read_raises_a_new_error_each_time(monkeypatch):
    """one error kept and raised again and again held the frames of every asker before"""
    from svcore import latex
    monkeypatch.setattr(latex, "_cache", type(latex._cache)(400))

    def bad(*a):
        raise latex.LatexError("no", line=3, log="tail")
    monkeypatch.setattr(latex, "_snippet", bad)
    frames, errors = [], []
    for _ in range(30):
        try:
            latex.snippet("x")
        except latex.LatexError as e:
            errors.append(e)
            tb, n = e.__traceback__, 0
            while tb:
                tb, n = tb.tb_next, n + 1
            frames.append(n)
    assert max(frames) <= frames[0] and len({id(e) for e in errors}) == 30 and (errors[-1].line, errors[-1].log, str(errors[-1])) == (3, "tail", "no")


def test_a_models_new_colours_are_read(tmp_path):
    from svcore import mesh, site
    (tmp_path / "a.mtl").write_text("newmtl m\nKd 1 0 0\n")
    (tmp_path / "a.obj").write_text("mtllib a.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nusemtl m\nf 1 2 3\n")
    first = mesh.load_full_cached(str(tmp_path / "a.obj"))[2]
    (tmp_path / "a.mtl").write_text("newmtl m\nKd 0 0 1\n")
    os.utime(tmp_path / "a.mtl", (1, 1))
    again = mesh.load_full_cached(str(tmp_path / "a.obj"))[2]
    assert first != again == mesh.load_full(str(tmp_path / "a.obj"))[2] and site._SITES is not None


def test_a_site_is_read_anew_when_a_model_beside_it_is_written_again(tmp_path, monkeypatch):
    from svcore import site
    (tmp_path / "m.obj").write_text("v 0 0 0\nv 1 0 0\nv 0 0 5\nf 1 2 3\n")
    (tmp_path / "f.site.json").write_text("{}")
    model = {"file": str(tmp_path / "m.obj"), "heading": 0.0, "scale": 1.0, "up": "z", "alt": 0.0}
    monkeypatch.setattr(site, "find_site_file", lambda recording: str(tmp_path / "f.site.json"))
    monkeypatch.setattr(site, "load", lambda path: {"structures": [], "points": [], "models": [model], "origin": [32.0, 35.0, 10.0]})
    monkeypatch.setattr(site, "_SITES", {})
    assert site._beside("f.csv")[1]["above"] is False                                # the model's top is under the origin
    (tmp_path / "m.obj").write_text("v 0 0 0\nv 1 0 0\nv 0 0 50\nf 1 2 3\n")
    os.utime(tmp_path / "m.obj", (1, 1))
    assert site._beside("f.csv")[1]["above"] is True


def test_a_queue_check_and_late_results_while_written(monkeypatch):
    from svcore.launch import results
    path = os.path.abspath("s.svstudy.json")
    monkeypatch.setattr(results, "LATE", {})

    def look(k):
        x = results._Look.__new__(results._Look)
        x.s, x.r, x.ended, x.runs = SimpleNamespace(path=path), SimpleNamespace(round=k % 3), None if k % 2 else {"at": 1.0}, [{"why": {"code": "no_file"}}]
        x._one_file = lambda n: False
        x.note_late(True)

    def all_in(k):
        x = results._Look.__new__(results._Look)
        x.s, x.r = SimpleNamespace(path=path), SimpleNamespace(round=k % 3)
        x.all_in()
    assert not hammered(look, look, all_in)


def test_a_comparison_kept_is_not_said_of_data_that_changed(tmp_path):
    """a verdict: a signal scaled after the first look still passed"""
    import json

    import numpy as np
    import pandas as pd
    from fastapi.testclient import TestClient

    from app import loops
    from app import reportparts_fidelity as fid
    from app.main import app
    from app.store import store
    t = np.arange(2000) / 100.
    for name in ("model", "bench"):
        pd.DataFrame({"time": t, "speed": np.sin(t)}).to_csv(tmp_path / f"{name}.csv", index=False)
    (tmp_path / "tolerances.json").write_text(json.dumps({"default": {"abs": .1}}))
    client = TestClient(app)
    ids = [client.post("/api/files/open", json={"paths": [str(tmp_path / f"{n}.csv")]}).json()["opened"][0]["id"] for n in ("model", "bench")]
    try:
        verdict = lambda: [r["status"] for r in fid.compared(store, ids)["out"]["results"] if r["name"] == "speed"]
        was, key = verdict(), loops._key(store, f"{ids[0]}/speed", f"{ids[1]}/speed", None)
        store.transforms[f"{ids[1]}/speed"] = {"scale": 3.0}
        assert was == ["pass"] and verdict() == ["fail"]
        store.transforms.clear()
        store.transforms[f"{ids[0]}/speed"] = {"scale": 3.0}                          # the command's recording, not the response's
        assert loops._key(store, f"{ids[0]}/speed", f"{ids[1]}/speed", None) != key
    finally:
        store.transforms.clear()
        for rid in ids:
            store.remove(rid)


def test_a_file_closed_while_its_answer_is_worked_out_is_no_fault(tmp_path, monkeypatch, caplog):
    import numpy as np
    import pandas as pd
    from fastapi.testclient import TestClient

    from app import history
    from app.main import app
    from app.store import store
    from svcore import autocheck
    from svcore.closed import FileClosed
    t = np.arange(200) / 10.
    pd.DataFrame({"time": t, "speed": np.sin(t)}).to_csv(tmp_path / "a.csv", index=False)
    client = TestClient(app, raise_server_exceptions=False)
    rid = client.post("/api/files/open", json={"paths": [str(tmp_path / "a.csv")]}).json()["opened"][0]["id"]
    try:
        def closed_meanwhile(s, run_id):
            store.remove(run_id)
            store.get(run_id)
        monkeypatch.setattr(history, "since_last", closed_meanwhile)
        got = client.get(f"/api/runs/{rid}/history")
        assert got.status_code == 404 and got.json()["detail"] == f"This file was closed (run {rid})."
        assert "unexpected error" not in caplog.text
        # a part that may fail alone does not keep a closed file's work going
        with pytest.raises(FileClosed):
            autocheck._judge([], ["x"], lambda: store.signal(f"{rid}/speed"))
        assert autocheck._judge([], ["x"], lambda: {}["x"]) is None                    # another KeyError: that check's alone, as before
        monkeypatch.setattr(history, "since_last", lambda s, r: {}["x"])
        rid = client.post("/api/files/open", json={"paths": [str(tmp_path / "a.csv")]}).json()["opened"][0]["id"]
        assert client.get(f"/api/runs/{rid}/history").status_code == 500
    finally:
        store.remove(rid)


def test_a_file_closed_while_it_is_asked_about_is_no_error_of_the_server(monkeypatch):
    """A request was let in, its file was closed, and the work began: 500 (seen on GitHub, 2027-01-02, /quaternions). Forced: it is closed just before the work."""
    import asyncio

    import numpy as np

    from app.main import _closed
    from app.routes import objects
    from app.store import store
    from svcore.closed import FileClosed
    from svcore.models import Run, Signal
    t = np.arange(200.0)
    run = Run(file_path="c", csv_display_name="c", time=t)
    run.signals["q"] = Signal(name="q", data=t, time=t)
    run.compute_metadata()
    rid = store.add_pushed("c", run)[0].id

    async def late(work, *a):
        store.remove(rid)
        return work(*a)
    monkeypatch.setattr(objects, "heavy", late)
    with pytest.raises(FileClosed) as e:
        asyncio.run(objects.run_quaternions(rid))
    assert asyncio.run(_closed(None, e.value)).status_code == 404
