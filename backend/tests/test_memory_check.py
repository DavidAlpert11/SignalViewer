"""LF2 (e): a file that clearly does not fit in the free memory is refused in words; (a) SV_PROFILE's phase times."""
import time

import pytest

from app import jobs as jobs_mod
from app.store import LoadError, Store
from svcore import memory


def test_a_big_file_that_does_not_fit_is_refused_in_words(tmp_path, monkeypatch):
    p = tmp_path / "big.csv"
    p.write_bytes(b"Time,a\n0,1\n")
    monkeypatch.setattr(memory, "SMALL", 0)
    monkeypatch.setattr(memory, "available", lambda: 1)
    with pytest.raises(LoadError) as e:
        Store().open_file(str(p))
    assert e.value.code == "noMemory" and "GB of memory" in str(e.value)
    monkeypatch.setenv("SV_NO_MEMCHECK", "1")                     # the way out on a machine that tells it wrong
    assert memory.short_of(str(p)) is None


def test_the_check_lets_a_file_that_fits_through(tmp_path, monkeypatch):
    p = tmp_path / "ok.csv"
    p.write_bytes(b"Time,a\n0,1\n1,2\n")
    monkeypatch.setattr(memory, "SMALL", 0)
    monkeypatch.setattr(memory, "available", lambda: 10 ** 12)
    assert memory.short_of(str(p)) is None
    assert memory.need("x.parquet", 100) == 400                   # compressed formats need more than their size
    assert memory.available() is None or memory.available() > 0   # the real machine's answer, when it can tell


def test_sv_profile_times_each_phase(monkeypatch):
    monkeypatch.setenv("SV_PROFILE", "1")

    def work(job):
        job.report(0.1, "read")
        time.sleep(0.05)
        job.report(0.6, "cache")
        return 1
    job = jobs_mod.jobs.start("t", "t", work)
    for _ in range(100):
        if job.state != "running":
            break
        time.sleep(0.02)
    d = job.to_dict()
    assert d["state"] == "done" and d["phases"]["read"] >= 0.04 and "cache" in d["phases"]
