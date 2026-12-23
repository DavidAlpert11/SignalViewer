"""Rule M: which rounds, as a person types it; shown one way."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from svcore.rounds_reader import read, said

HAVE = {k: 22 for k in range(1, 13)}


@pytest.mark.parametrize("text,want", [
    ("1-5, 9, 10", "1-5, 9, 10"), ("1:5,9,10", "1-5, 9, 10"), ("1:1:5", "1-5"), ("1:2:9", "1, 3, 5, 7, 9"), ("1 to 5", "1-5"), ("1 עד 5", "1-5"),
    ("5 - 1", "1-5"), ("1–3", "1-3"), ("9 1 2", "1, 2, 9"), ("round 3", "3"), ("סבבים 1-3", "1-3"), ("1,2,3,", "1-3"), ("1, 2 and 7", "1, 2, 7"),
    ("all", "1-12"), ("הכול", "1-12"), ("not 3", "1, 2, 4-12"), ("all but 3", "1, 2, 4-12"), ("all except 3, 4", "1, 2, 5-12"), ("בלי 3", "1, 2, 4-12"),
    ("הכול חוץ מ-3", "1, 2, 4-12"), ("חוץ מ 3", "1, 2, 4-12"), ("1-9 not 3", "1, 2, 4-9"), ("1-9, not 3-5", "1, 2, 6-9"),
    ("last", "12"), ("last 5", "8-12"), ("3 האחרונים", "10-12")])
def test_what_is_typed(text, want):
    r = read(text, HAVE)
    assert r["error"] is None and r["ask"] is None and r["text"] == want
    assert r["count"] == len(r["rounds"]) and r["runs"] == 22 * r["count"] and r["of"] == 12
    assert read(want, HAVE)["rounds"] == r["rounds"] and said(r["rounds"]) == want


def test_a_bare_minus_is_asked():
    r = read("-3", HAVE)
    assert r["rounds"] is None and r["ask"]["code"] == "minus"
    assert [(c["code"], c["text"], c["count"], c["runs"]) for c in r["ask"]["choices"]] == [("all_but", "1, 2, 4-12", 11, 242), ("last", "10-12", 3, 66)]


@pytest.mark.parametrize("text,code,fix", [
    ("", "empty", None), ("1-14", "no_round", "1-12"), ("13", "no_round", None), ("not 40", "no_round", "1-12"), ("1:1000000000", "no_round", "1-12"),
    ("not 1-12", "none_left", None), ("abc", "not_understood", None), ("1.5", "not_understood", None), ("1:0:5", "not_understood", None), ("not", "not_understood", None)])
def test_what_changes_nothing(text, code, fix):
    r = read(text, HAVE)
    assert r["rounds"] is None and (r["error"]["code"], r["error"]["fix"]) == (code, fix)
    assert r["error"]["text"]


def test_the_route():
    c = TestClient(app)
    r = c.post("/api/sweeps/read-rounds", json={"text": "1:2", "rounds": [{"round": 1, "runs": 20}, {"round": 2, "runs": 12}, {"round": 3, "runs": 8}]}).json()
    assert (r["text"], r["count"], r["runs"], r["of"]) == ("1, 2", 2, 32, 3)
    assert c.post("/api/sweeps/read-rounds", json={"text": "7", "rounds": [1, 2]}).json()["error"]["args"] == {"missing": "7", "have": "1, 2"}
