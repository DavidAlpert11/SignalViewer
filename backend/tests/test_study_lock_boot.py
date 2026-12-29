"""FIN-1 A7: Windows does not name a start of the computer. A lock whose process number is now a process that may not be
read (a service, after a restart) is dead only when the lock is older than this start - never a live runner's."""
import json
import time

from svcore import study_lock


def _lock(tmp_path, monkeypatch, at, born, readable):
    monkeypatch.setattr(study_lock, "_pid_alive", lambda pid: True)
    monkeypatch.setattr(study_lock, "boot", lambda: None)
    monkeypatch.setattr(study_lock, "_born", lambda pid: readable)
    monkeypatch.setattr(study_lock, "_booted", lambda: 1_000_000.0)
    study = str(tmp_path / "x.svstudy.json")
    with open(study_lock.lock_file(study), "w", encoding="utf-8") as f:
        json.dump({"by": study_lock.MANAGER, "pid": 999_999_999, "host": study_lock.host(), "born": born, "at": at, "token": "t"}, f)
    return study_lock.runner(study)


def test_a_number_given_to_a_process_that_may_not_be_read_after_a_restart_is_not_a_runner(tmp_path, monkeypatch):
    assert _lock(tmp_path, monkeypatch, at=999_000.0, born="123", readable=None) is None


def test_a_runner_that_may_be_alive_stays(tmp_path, monkeypatch):
    assert _lock(tmp_path, monkeypatch, at=1_000_500.0, born="123", readable=None) is not None      # written since the start
    assert _lock(tmp_path, monkeypatch, at=999_000.0, born="123", readable="123") is not None       # it is read: the same one
    assert _lock(tmp_path, monkeypatch, at=999_000.0, born=None, readable=None) is not None         # nothing to tell by
    assert _lock(tmp_path, monkeypatch, at=None, born="123", readable=None) is not None             # a lock written before


def test_a_new_lock_says_when_it_was_taken(tmp_path):
    study = str(tmp_path / "x.svstudy.json")
    with study_lock.running(study):
        with open(study_lock.lock_file(study), encoding="utf-8") as f:
            assert abs(json.load(f)["at"] - time.time()) < 60
