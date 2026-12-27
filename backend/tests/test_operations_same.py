"""ARCH-3: an operation described by a card answers exactly as before it was (operations_recorder.py wrote it down from 1.64)."""
import json
import os

import numpy as np
import pytest

from operations_recorder import record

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
