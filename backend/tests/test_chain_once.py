"""2.0 / flagship 1: a file that opens asks for its chain from several places at the same moment; it is worked out once."""
import os
import threading

import pytest

from app import reportparts_chain as rc
from app.departures import kept
from app.store import Store

HERE = os.path.dirname(__file__)
RUN = os.path.join(HERE, "..", "..", "examples", "gnc_end_to_end", "mission_run.csv")


@pytest.fixture()
def counted(monkeypatch):
    made = []
    real = rc.run_chain
    monkeypatch.setattr(rc, "run_chain", lambda *a, **k: (made.append(a[1:]), real(*a, **k))[1])
    return made


def test_everybody_who_asks_at_once_gets_one_answer(counted):
    s = Store()
    rid = s.open_file(RUN).id
    got = []
    who = [threading.Thread(target=lambda: got.append(rc.chain_kept(s, rid, None, "en")["table"])) for _ in range(3)] + [threading.Thread(target=lambda: kept(s, rid, "en"))]
    for w in who:
        w.start()
    for w in who:
        w.join()
    assert len(counted) == 1
    assert got[0] == got[1] == got[2]


def test_another_bound_another_language_and_a_moved_clock_are_other_questions(counted):
    s = Store()
    rid = s.open_file(RUN).id
    first = rc.chain_kept(s, rid, None, "en")
    first["answer"]["front"] = {"mine": 1}                       # what an asker adds to his answer is not everybody's
    assert "front" not in rc.chain_kept(s, rid, None, "en")["answer"]
    assert len(counted) == 1
    rc.chain_kept(s, rid, None, "he")
    rc.chain_kept(s, rid, {"rateMax": 123.0}, "en")
    s.get(rid).run.time_offset = 5.0
    rc.chain_kept(s, rid, None, "en")
    assert len(counted) == 4
