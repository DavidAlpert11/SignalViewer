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
