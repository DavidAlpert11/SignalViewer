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


def test_a_step_on_a_made_signal(tmp_path):
    """IV1: an edit in place on a derived signal is applied on top of its recipe: the recipe still follows its
    source, the steps are listed with it, a rename keeps the edit, a recipe made again under its name keeps it, a
    delete drops it."""
    p = tmp_path / "m.csv"
    p.write_bytes(("Time,V\n" + "".join(f"{i * 0.1:.1f},{i:.1f}\n" for i in range(20))).encode())
    lr = store.open_file(str(p))
    src = f"{lr.id}/V"
    d = store.add_derived("affine", [src], {"gain": 2.0, "bias": 0.0}, name="twice")
    did = f"derived/{d.name}"
    try:
        made = store.signal(did)[1].copy()
        assert np.allclose(made, np.arange(20) * 2.0)
        v0 = store.version(did)
        store.set_transforms({did: {"scale": 3.0, "offset": 1.0, "steps": [{"scale": 3.0}, {"offset": 1.0}]}})
        assert store.version(did) != v0                       # what is drawn from it is drawn again
        assert np.allclose(store.signal(did)[1], made * 3 + 1)
        info = next(s for s in store.describe_derived()["signals"] if s["id"] == did)
        assert info["transform"]["steps"] == [{"scale": 3.0}, {"offset": 1.0}]
        # a signal made from it reads the edited values
        e = store.add_derived("negate", [did], {}, name="neg")
        assert np.allclose(store.signal(f"derived/{e.name}")[1], -(made * 3 + 1))
        # the source changes: the recipe is computed again, the step on top of it
        store.set_transforms({src: {"offset": 10.0}})
        assert np.allclose(store.signal(did)[1], (np.arange(20) + 10.0) * 2 * 3 + 1)
        store.set_transforms({src: None})
        # a filter step (a function of x) on top of the recipe
        store.set_transforms({did: {"expr": "smooth_s(x, 0.3)"}})
        y = store.signal(did)[1]
        assert len(y) == 20 and np.all(np.isfinite(y)) and not np.allclose(y, made)
        store.set_transforms({did: {"scale": 3.0}})
        # renamed: the edit follows
        new = store.rename_derived(d.name, "thrice")
        assert store.transforms.get(f"derived/{new}") == {"scale": 3.0} and did not in store.transforms
        did = f"derived/{new}"
        # made again under its name (a session restored, Edit how it is made): the edit stays
        store.remove_derived(new)
        store.add_derived("affine", [src], {"gain": 2.0, "bias": 0.0}, name=new)
        assert np.allclose(store.signal(did)[1], made * 3)
        # a delete takes the edit with it
        store.remove_derived(new, edit=True)
        assert did not in store.transforms
    finally:
        for n in list(store.derived):
            store.remove_derived(n, edit=True)
        store.remove(lr.id)
