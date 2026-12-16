"""MR9: a change on a signal keeps the steps it was made of (the legend's ƒ shows them, "Remove the last step" goes
back one) - optional, cleaned like the change itself, and never what the values are read from."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.store import normalize_transform, store  # noqa: E402


def test_steps_are_kept_and_cleaned():
    got = normalize_transform({"scale": 2.0, "offset": -1.0,
                               "steps": [{"scale": 2.0, "steps": [{"scale": 9}]}, {"offset": -1.0, "junk": 1}, {"scale": 1}, "x"]})
    assert got == {"scale": 2.0, "offset": -1.0, "steps": [{"scale": 2.0}, {"offset": -1.0}]}
    # one step left is the change itself: no list
    assert normalize_transform({"scale": 2.0, "steps": [{"scale": 2.0}]}) == {"scale": 2.0}
    # no change: no steps either
    assert normalize_transform({"steps": [{"scale": 2.0}, {"offset": 1.0}]}) is None
    # an old change (no steps) stays as it was
    assert normalize_transform({"expr": "abs(x)"}) == {"expr": "abs(x)"}


def test_values_follow_the_change_not_the_steps(tmp_path):
    p = tmp_path / "s.csv"
    p.write_bytes(("Time,V\n" + "".join(f"{i * 0.1:.1f},{i:.1f}\n" for i in range(20))).encode())
    lr = store.open_file(str(p))
    sid = f"{lr.id}/V"
    try:
        raw = store.signal(sid)[1].copy()
        store.set_transforms({sid: {"scale": 3.0, "offset": 1.0, "steps": [{"scale": 3.0}, {"offset": 1.0}]}})
        assert np.allclose(store.signal(sid)[1], raw * 3 + 1)
        info = next(s for s in store.describe(lr)["signals"] if s["name"] == "V")
        assert info["transform"]["steps"] == [{"scale": 3.0}, {"offset": 1.0}]
    finally:
        store.remove(lr.id)
