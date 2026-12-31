"""2.0 / flagship 1: a file that opens asks for its chain from several places at the same moment; it is worked out once."""
import io
import os
import shutil
import threading

import numpy as np
import pytest

from app import basemap, departures, tiles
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


@pytest.fixture()
def own(tmp_path):
    """the run in a folder of its own, where files can be put beside it"""
    path = shutil.copy(RUN, tmp_path / "mission_run.csv")
    s = Store()
    return s, s.open_file(str(path)).id, tmp_path


@pytest.mark.parametrize("text", ["not json", '{"thresholds": {}, "note": "bench 2"}'])
def test_a_thresholds_file_that_changes_no_value_is_still_another_question(counted, own, text):
    s, rid, folder = own
    rc.chain_kept(s, rid, None, "en")
    before = departures.as_it_is(s, rid)
    (folder / "mission_run.thresholds.json").write_text(text, encoding="utf-8")
    assert departures.as_it_is(s, rid) != before
    rc.chain_kept(s, rid, None, "en")
    assert len(counted) == 2


def test_new_heights_are_another_question_and_reading_them_is_not(counted, own, monkeypatch):
    s, rid, folder = own
    hgt = folder / "terrain"
    hgt.mkdir()
    monkeypatch.setattr(basemap, "elevation_folder", lambda: str(hgt))
    rc.chain_kept(s, rid, None, "en")
    first = departures.as_it_is(s, rid)
    basemap.ground_at(np.array([32.0]), np.array([35.0]), fetch=False)
    assert departures.as_it_is(s, rid) == first                     # (read: the same ground)
    with open(hgt / "N32E035.hgt", "wb") as f:
        f.truncate(1201 * 1201 * 2)                                 # the person's own file, put there by hand
    second = departures.as_it_is(s, rid)
    assert second != first
    rc.chain_kept(s, rid, None, "en")
    assert len(counted) == 2

    png = io.BytesIO()                                              # a Terrain Tile stored, whoever asked the tile cache for it
    from PIL import Image
    Image.new("RGB", (256, 256), (128, 0, 0)).save(png, "PNG")
    monkeypatch.setattr(tiles, "CACHE", str(folder / "tiles"))
    monkeypatch.setattr(tiles, "network_allowed", lambda: True)
    monkeypatch.setattr(tiles, "_offline_until", 0.0)
    monkeypatch.setattr(tiles.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(png.getvalue()))
    assert tiles.tile("terrarium", 5, 19, 13)
    third = departures.as_it_is(s, rid)
    assert third != second
    assert tiles.tile("terrarium", 5, 19, 13) and departures.as_it_is(s, rid) == third        # (from the cache: nothing new)


def test_the_grounds_version_is_read_without_reading_the_ground(monkeypatch):
    monkeypatch.setattr(basemap, "_load", lambda: pytest.fail("the grids were loaded"))
    assert basemap.ground_version() == basemap.ground_version()


def test_an_answer_about_what_changed_while_it_was_worked_out_is_not_kept(monkeypatch, own):
    s, rid, folder = own
    made = []
    side = folder / "mission_run.thresholds.json"
    real = rc.run_chain

    def writes(*a, **k):
        got = real(*a, **k)
        made.append(1)
        if len(made) == 1:
            side.write_text("not json", encoding="utf-8")           # written while the check ran
        return got
    monkeypatch.setattr(rc, "run_chain", writes)
    rc.chain_kept(s, rid, None, "en")
    side.unlink()                                                   # as before the check: what it gave is not the answer to this
    rc.chain_kept(s, rid, None, "en")
    assert len(made) == 2
    rc.chain_kept(s, rid, None, "en")
    assert len(made) == 2                                           # nothing changed during that one: kept


def test_the_list_that_changed_while_it_was_made_is_not_kept(monkeypatch, own):
    s, rid, _folder = own
    made = []

    def moves(store, r, lang):
        made.append(1)
        if len(made) == 1:
            store.get(r).run.time_offset = 3.0
        return {"items": []}
    monkeypatch.setattr(departures, "departures", moves)
    kept(s, rid, "en")
    s.get(rid).run.time_offset = 0.0
    kept(s, rid, "en")
    assert len(made) == 2


@pytest.mark.parametrize("what", ["chain", "list"])
def test_a_check_that_fails_leaves_no_lock_behind(monkeypatch, own, what):
    s, rid, _folder = own
    locks = rc._CHAIN_WAIT if what == "chain" else departures._WAIT

    def fails(*a, **k):
        raise RuntimeError("no")
    monkeypatch.setattr(rc if what == "chain" else departures, "run_chain" if what == "chain" else "departures", fails)
    before = len(locks)
    with pytest.raises(RuntimeError):
        rc.chain_kept(s, rid, None, "en") if what == "chain" else kept(s, rid, "en")
    assert len(locks) == before
