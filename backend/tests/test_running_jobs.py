"""SWP-1: the list of what runs in the background and the rule that shares the cores (svcore/launch/jobs.py)."""
import json
import os

import pytest

from svcore import study_lock
from svcore.launch import jobs


def studies(*of):
    """(most, left[, priority[, paused[, cores per run]]]) -> what `allot` takes, named a, b, ... in the order they began."""
    return [{"id": "abcd"[i], "most": x[0], "left": x[1], "priority": x[2] if len(x) > 2 else "normal", "paused": len(x) > 3 and x[3], "per": x[4] if len(x) > 4 else None}
            for i, x in enumerate(of)]


@pytest.mark.parametrize("cores, of, got", [
    (1, [(None, 100)], (1,)),
    (7, [(None, 100)], (7,)),
    (16, [(4, 100)], (4,)),                                                  # its own number is its most
    (7, [(None, 3)], (3,)),                                                  # fewer runs left than its part
    (7, [(None, 100), (None, 100)], (4, 3)),
    (8, [(None, 100), (None, 100), (None, 100), (None, 100)], (2, 2, 2, 2)),
    (7, [(None, 100), (None, 1), (None, 100)], (3, 1, 3)),                   # what one does not need the others take
    (7, [(2, 100), (None, 100), (None, 100)], (2, 3, 2)),
    (1, [(None, 9), (None, 9)], (1, 0)),                                     # no core left: it waits
    (3, [(None, 9), (None, 9), (None, 9), (None, 9)], (1, 1, 1, 0)),
    (8, [(None, 100, "normal"), (6, 100, "first")], (2, 6)),
    (8, [(None, 100, "normal"), (None, 100, "first")], (0, 8)),
    (8, [(None, 2, "first"), (None, 100), (None, 100)], (2, 3, 3)),
    (5, [(3, 100, "first"), (4, 100, "first")], (3, 2)),
    (8, [(None, 100, "free"), (None, 100)], (0, 8)),                         # free: only what nobody uses
    (8, [(None, 100, "free"), (3, 100)], (5, 3)),
    (8, [(None, 100, "free"), (None, 4, "free"), (2, 100), (1, 100, "first")], (3, 2, 2, 1)),
    (8, [(None, 100, "normal", True), (None, 100)], (0, 8)),                 # paused: no new run
    (8, [(None, 100, "first", True), (None, 100, "free")], (0, 8)),
    (16, [(None, 0), (None, 100)], (0, 16)),                                 # between its rounds
    (4, [], ()),
    (8, [(None, 100, "normal", False, 4)], (2,)),                             # a run that takes 4 cores counts as 4
    (8, [(1, 100, "normal", False, 4), (None, 100)], (1, 4)),
    (7, [(None, 100, "normal", False, 4), (None, 100)], (1, 3)),              # any part: one run at least
    (8, [(3, 100, "normal", False, 2)], (3,)),
    (8, [(None, 100, "normal", False, 2)] * 3, (2, 1, 1)),                    # whole runs: no core is left over
    (8, [(None, 100, "normal", False, 3), (None, 100)], (1, 5)),                # a run of 3 no longer fits: the other takes the rest
    (8, [(None, 100), (None, 100, "free", False, 4)], (8, 0)),
    (5, [(4, 100), (None, 100, "free", False, 4)], (4, 0)),                   # free never takes more than what is unused
    (1, [(None, 100, "free", False, 4)], (0,)),
    (3, [(None, 100, "normal", False, 4)], (1,)),                            # a small computer: one run all the same
    (3, [(None, 100), (None, 100, "normal", False, 4)], (1, 1)),
    (2, [(None, 100, "first", False, 4), (None, 100)], (1, 0)),
    (8, [(None, 100, "normal", False, 4)] * 3, (1, 1, 0)),
])
def test_who_gets_how_many(cores, of, got):
    assert tuple(jobs.allot(studies(*of), cores).values()) == got


def test_never_more_than_the_cores(tmp_path):
    import itertools
    kinds = [(m, n, p) for m in (None, 2) for n in (0, 1, 30) for p in jobs.PRIORITIES]
    for cores in (1, 2, 5, 16):
        for of in itertools.combinations(kinds, 3):
            got = list(jobs.allot(studies(*of), cores).values())
            assert sum(got) <= cores and all(g <= x[1] and (x[0] is None or g <= x[0]) for g, x in zip(got, of))
            if sum(got) < cores:                                             # a core stays idle only when nobody can use it
                assert all(g == min(x[1], x[0] or x[1]) for g, x in zip(got, of))


def test_cores_stay_idle_only_when_no_run_fits():
    import itertools
    kinds = [(n, p, per) for n in (0, 1, 30) for p in jobs.PRIORITIES for per in (1, 3)]
    for cores in (1, 2, 5, 8):
        for of in itertools.combinations(kinds, 3):
            x = [{"id": i, "most": None, "left": n, "priority": p, "per": per} for i, (n, p, per) in enumerate(of)]
            got = jobs.allot(x, cores)
            used = sum(got[e["id"]] * e["per"] for e in x)
            assert all(e["per"] > cores - used or got[e["id"]] >= e["left"] for e in x)
            assert used <= cores or any(got[e["id"]] == 1 and e["per"] > 1 and e["priority"] != "free" for e in x)


def _entry(job, **more):
    jobs.write({"id": job, "study": job, "pid": os.getpid(), "host": study_lock.host(), "began": len(jobs.entries()), "left": 100, "priority": "normal", **more})


def test_one_study_keeps_its_number_two_share_the_computers_cores(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "folder", lambda: str(tmp_path / "running"))
    monkeypatch.setattr("svcore.launch.basics.cores_default", lambda: 7)
    _entry("a", at_once=12)
    assert jobs.may_run("a", 12) == 12 and jobs.may_run("not listed", 3) == 3
    _entry("b")
    assert (jobs.may_run("a", 12), jobs.may_run("b", 7)) == (4, 3)
    _entry("b", stuck={"why": "same_failure"})
    assert jobs.may_run("a", 12) == 7                                        # a round waiting for an answer needs no core
    (tmp_path / "running_settings.json").write_text(json.dumps({"cores": 2}))
    _entry("b")
    assert (jobs.may_run("a", 12), jobs.may_run("b", 7)) == (1, 1)
    _entry("b", ended_at=1.0)
    assert jobs.may_run("a", 12) == 2                                        # what the user said of the computer is kept
    _entry("a", at_once=1)
    assert jobs.may_run("a", 12) == 1                                        # changed while it runs: taken at once
    _entry("b", ended_at=1.0)
    (tmp_path / "running_settings.json").unlink()
    _entry("a", at_once=20)
    assert jobs.may_run("a", 12) == 20
