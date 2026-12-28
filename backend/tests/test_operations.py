"""ARCH-3: the cards of the operations on signals (svcore/operations)."""
import json
import math
import os
import re

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app
from svcore import operations
from svcore.analysis import compute

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with open(os.path.join(ROOT, "frontend", "src", "formulaHelp.ts"), encoding="utf-8") as _f:
    HELP = _f.read()
SEEN_BY_VITEST = os.path.join(ROOT, "frontend", "src", "test", "operations.json")
client = TestClient(app)


def _words():
    for c in operations.public():
        yield c["id"], c["label"]
        if c["hint"]:
            yield c["id"], c["hint"]
        for place, p in c["offered"].items():
            for k in ("label", "title", "find", "help"):
                if p[k]:
                    yield f"{c['id']}.{place}.{k}", p[k]
        if c["needs"]:
            yield c["id"], c["needs"]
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
    assert d["takes"] == "one" and list(d["offered"]) == ["quick", "change"] and d["in_place"] and [o["key"] for o in d["options"]] == ["update"]


@pytest.mark.parametrize("params, expr", [({}, "deriv(x)"), ({"hz": 50}, "deriv(x, 50)"), ({"hz": 0.25}, "deriv(x, 0.25)"), ({"hz": 1234567}, "deriv(x, 1234567)")])
def test_a_derivative_made_on_the_signal_itself(params, expr):
    assert client.post("/api/operations/step", json={"op": "derivative", "params": params}).json() == {"step": {"expr": expr}, "op": "derivative", "params": params}


def _asked(op, name="", **params):
    return client.post("/api/operations/step", json={"op": op, "params": params, "name": name}).json()


def test_a_formula_function_as_a_change_is_a_step_and_a_time_shift_its_dt():
    """(were the UI's own tests, ancSteps.test.ts and conventions.test.ts: the rules are the cards' now)"""
    assert _asked("shift", shift=0.25)["step"] == {"dt": 0.25}
    assert _asked("unwrap", angle_unit="rad")["step"] == {"expr": "unwrap(x, 2*pi)"}
    assert _asked("bandpass", f1=2, f2=20)["step"] == {"expr": "bandpass(x, 2, 20)"}
    assert _asked("movstd", seconds=0.5)["step"] == {"expr": "movstd(x, 0.5)"}
    assert _asked("torad", unit="dps")["step"] == {"scale": pytest.approx(math.pi / 180), "unit": "rad/s"}
    assert _asked("todeg", unit="rad/s")["step"]["unit"] == "deg/s"
    assert _asked("todeg")["step"] == {"scale": pytest.approx(180 / math.pi, abs=1e-10), "unit": "deg"}


def test_a_new_signal_of_a_formula_function_is_the_formula_and_the_functions_are_the_engines():
    got = _asked("shift", "Roll [deg]", shift=-0.1)
    assert (got["op"], got["params"]) == ("expr", {"expr": "shift(v0, -0.1)", "text": "shift({Roll [deg]}, -0.1)"})
    assert _asked("detrend", "x")["params"] == {"expr": "detrend(v0)", "text": "detrend({x})"}
    assert _asked("derivative", hz=5)["op"] == "derivative"
    t = np.arange(2000) * 0.01
    formulas = [c for c in operations.CARDS.values() if c.formula]
    assert len(formulas) >= 12
    for c in formulas:                                 # each is computed by the engine as it is, on its defaults
        p = {o.key: o.default for o in c.options}
        op, params = operations.recipe(c, p, "a")
        helped = re.search(r"^\s*%s: \{" % re.match(r"\w+(?=\()|", params["expr"])[0], HELP, re.M)
        assert helped or c.id in ("exprx", "wrap360", "wrap180"), f"{c.id}: its function is not in the formula help"
        assert len(compute(op, [(t, np.sin(t))], params)[1]) == len(t), c.id


def test_an_unknown_operation_is_said():
    assert client.post("/api/operations/step", json={"op": "nothing"}).status_code == 400


def test_the_ui_tests_read_the_same_cards():
    """Made by: python -c "import json, sys; sys.path.insert(0, 'backend'); from svcore.operations import public;
    json.dump(public(), open('frontend/src/test/operations.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)" """
    with open(SEEN_BY_VITEST, encoding="utf-8") as f:
        kept = {c["id"]: c for c in json.load(f)}
    now = {c["id"]: c for c in json.loads(json.dumps(operations.public()))}
    assert kept == {k: now[k] for k in kept if k in now}, "a card was changed: make the file again (this test's first lines)"


def test_two_signals_are_asked_for_when_one_is_given():
    """The name was made before the count was looked at: an IndexError, a 500 on the screen."""
    from app.store import store
    from svcore.analysis import OpError
    rid = store.open_file(os.path.join(ROOT, "examples", "run_012.csv")).id
    try:
        one = f"{rid}/{next(iter(store.get(rid).run.signals))}"
        for op in ("add", "sub", "div"):
            r = client.post("/api/derived", json={"op": op, "sources": [one], "params": {}})
            assert r.status_code == 400 and "exactly two signals" in r.text, (op, r.status_code, r.text)
            with pytest.raises(OpError):
                store.add_derived(op, [one], {})
    finally:
        store.remove(rid)


def test_a_name_that_ends_with_its_signal_in_brackets_still_gets_its_unit(tmp_path):
    """DRV-1 (6): "rad(Roll)" was read as if "Roll" were its unit, so the radians were not said."""
    from app.store import Store
    (tmp_path / "a.csv").write_text("Time,Roll [deg]\n0,1\n1,2\n2,3\n")
    s = Store()
    sid = f"{s.open_file(str(tmp_path / 'a.csv')).id}/Roll [deg]"
    params = {"expr": "rad(v0)", "text": "rad({Roll [deg]})"}
    assert s.add_derived("expr", [sid], params, "rad(Roll)", unit="auto").name == "rad(Roll) [rad]"
    assert s.add_derived("expr", [sid], params, "mine (mrad)", unit="auto").name == "mine (mrad)"      # a unit someone wrote stays
