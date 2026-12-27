"""ARCH-3: the cards of the operations on signals (svcore/operations)."""
import json
import os

import pytest
from fastapi.testclient import TestClient

from app.main import app
from svcore import operations

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SEEN_BY_VITEST = os.path.join(ROOT, "frontend", "src", "test", "operations.json")
client = TestClient(app)


def _words():
    for c in operations.public():
        yield c["id"], c["label"]
        if c["hint"]:
            yield c["id"], c["hint"]
        for o in c["options"]:
            yield f"{c['id']}.{o['key']}", o["label"]
            if o["hint"]:
                yield f"{c['id']}.{o['key']}", o["hint"]
            for ch in o["choices"]:
                yield f"{c['id']}.{o['key']}", ch["label"]


def test_every_card_speaks_both_languages():
    for where, w in _words():
        assert set(w) == {"en", "he"} and all(w.values()), where


def test_the_ui_gets_the_cards_and_no_computing():
    got = client.get("/api/operations").json()
    assert got == json.loads(json.dumps(operations.public()))
    d = next(c for c in got if c["id"] == "derivative")
    assert d["takes"] == "one" and d["offered"] == ["quick"] and d["in_place"] and [o["key"] for o in d["options"]] == ["update"]


@pytest.mark.parametrize("params, expr", [({}, "deriv(x)"), ({"hz": 50}, "deriv(x, 50)"), ({"hz": 0.25}, "deriv(x, 0.25)"), ({"hz": 1234567}, "deriv(x, 1234567)")])
def test_a_derivative_made_on_the_signal_itself(params, expr):
    assert client.post("/api/operations/step", json={"op": "derivative", "params": params}).json() == {"step": {"expr": expr}}


def test_an_unknown_operation_is_said():
    assert client.post("/api/operations/step", json={"op": "nothing"}).status_code == 400


def test_the_ui_tests_read_the_same_cards():
    """Made by: python -c "import json, sys; sys.path.insert(0, 'backend'); from svcore.operations import public;
    json.dump(public(), open('frontend/src/test/operations.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)" """
    with open(SEEN_BY_VITEST, encoding="utf-8") as f:
        kept = {c["id"]: c for c in json.load(f)}
    now = {c["id"]: c for c in json.loads(json.dumps(operations.public()))}
    assert kept == {k: now[k] for k in kept if k in now}, "a card was changed: make the file again (this test's first lines)"
