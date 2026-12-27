"""ARCH-3: an operation described by a card answers exactly as before it was (operations_recorder.py wrote it down from 1.64)."""
import json
import os

import numpy as np
import pytest

from operations_recorder import record
from svcore.operations import card, recipe, step

WAS = os.path.join(os.path.dirname(__file__), "data", "operations_1_64.json")


def test_every_operation_answers_as_in_1_64():
    with open(WAS, encoding="utf-8") as f:
        was = json.load(f)
    now = record()
    assert set(was) <= set(now)
    for key, w in was.items():
        n = now[key]
        assert {k: v for k, v in n.items() if k not in ("y", "t")} == {k: v for k, v in w.items() if k not in ("y", "t")}, key
        for k in ("y", "t"):
            if k in w:
                a, b = (np.array([np.nan if v is None else v for v in x[k]], float) for x in (w, n))
                assert b == pytest.approx(a, rel=1e-8, abs=1e-9, nan_ok=True), (key, k)


def test_every_change_on_a_signal_and_every_formula_is_as_the_ui_of_1_64_wrote_it():
    """Written from the UI's own tables before they went: what a session keeps of an operation made ON a signal, and of a
    new signal that is a formula."""
    with open(os.path.join(os.path.dirname(__file__), "data", "operation_steps_1_64.json"), encoding="utf-8") as f:
        was = json.load(f)
    assert len(was) > 200
    for w in was:
        p = {("angle_unit" if k == "rad" else k): (("rad" if v else "deg") if k == "rad" else v) for k, v in w["params"].items()}
        c = card(w["op"])
        if c is None or w["op"] == "sub":
            assert w["step"] is None and (c is None or c.step is None), w
            continue
        assert step(c, p) == w["step"], w
        if "formula" in w:
            f = w["formula"] or "x"
            op, params = recipe(c, p, "Roll [deg]")
            assert op == "expr" and params["text"].replace("{Roll [deg]}", "x") == f and params["expr"].replace("v0", "x") == f, w
        elif w["op"] != "exprx":
            assert recipe(c, p) == (w["op"], p), w
