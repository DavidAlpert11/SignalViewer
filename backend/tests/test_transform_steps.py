"""MR9: a change on a signal keeps the steps it was made of (the legend's ƒ shows them, "Remove the last step" goes
back one) - optional, cleaned like the change itself, and never what the values are read from."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.store import DERIVED_ID as DERIVED, normalize_transform, store  # noqa: E402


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


def _made_setup(tmp_path):
    p = tmp_path / "c.csv"
    p.write_bytes(("Time,V\n" + "".join(f"{i * 0.1:.1f},{i:.1f}\n" for i in range(20))).encode())
    lr = store.open_file(str(p))
    src = f"{lr.id}/V"
    store.add_derived("affine", [src], {"gain": 2.0, "bias": 0.0}, name="twice")
    store.add_derived("negate", ["derived/twice"], {}, name="neg")
    store.add_derived("affine", [src], {"gain": 1.0, "bias": 5.0}, name="other")
    return lr, src


def _made_cleanup(lr):
    for n in list(store.derived):
        store.remove_derived(n, edit=True)
    store.remove(lr.id)


def test_a_step_that_would_read_itself_is_refused(tmp_path):
    """IV1 review: a step on a made signal naming one made FROM it (or itself) - one clear message, a 400, never a
    recursion."""
    from fastapi.testclient import TestClient
    from app.main import app
    from svcore.analysis import OpError
    lr, _src = _made_setup(tmp_path)
    try:
        with pytest.raises(OpError, match="twice would depend on itself: its step uses neg, which is made from twice"):
            store.set_transforms({"derived/twice": {"expr": "x + {neg}"}})
        with pytest.raises(OpError, match="twice would depend on itself: its step uses twice"):
            store.set_transforms({"derived/twice": {"expr": "x + {twice}"}})
        assert "derived/twice" not in store.transforms
        r = TestClient(app).post("/api/transforms", json={"specs": {"derived/twice": {"expr": "x + {neg}"}}})
        assert r.status_code == 400 and "Use a signal that is not made from twice" in r.json()["detail"]
        # two steps set at once that read each other
        with pytest.raises(OpError, match="would depend on itself"):
            store.set_transforms({"derived/twice": {"expr": "x + {other}"}, "derived/other": {"expr": "x + {twice}"}})
        # a step on an independent one is fine
        store.set_transforms({"derived/twice": {"expr": "x + {other}"}})
        assert np.allclose(store.signal("derived/twice")[1], np.arange(20) * 2 + np.arange(20) + 5)
    finally:
        _made_cleanup(lr)


def test_a_recipe_made_again_that_would_close_a_cycle_through_a_step_is_refused(tmp_path):
    """The other direction: twice's step names other; other made again (Edit how it is made, a session) from twice -
    refused, and the recipe there was stays."""
    from fastapi.testclient import TestClient
    from app.main import app
    from svcore.analysis import OpError
    lr, src = _made_setup(tmp_path)
    try:
        store.set_transforms({"derived/twice": {"expr": "x + {other}"}})
        with pytest.raises(OpError, match="other would depend on itself: it is made from twice, whose step uses other"):
            store.check_recipe("other", ["derived/twice"])
        r = TestClient(app).post("/api/derived/restore", json={"items": [{"name": "other", "op": "negate", "sources": ["derived/twice"]}]})
        assert r.status_code == 200 and r.json()["restored"] == []
        assert "would depend on itself" in r.json()["failed"][0]["message"]
        assert store.derived["other"].sources == [src]                    # the old recipe kept
        assert np.all(np.isfinite(store.signal("derived/twice")[1]))
        # a deleted signal's name left in a step: twice cannot be read, so nothing is made from it under that name
        store.remove_derived("other", edit=True)
        with pytest.raises(OpError):
            store.add_derived("negate", ["derived/twice"], {}, name="other")
        assert "other" not in store.derived
        # ... and so is a rename onto it (rolled back)
        with pytest.raises(OpError, match="would depend on itself"):
            store.rename_derived("neg", "other")
        assert "neg" in store.derived and "other" not in store.derived
    finally:
        _made_cleanup(lr)


def test_a_step_naming_a_made_signal_follows_it(tmp_path):
    """IV1 review: the version (and the values) of a signal whose step names a made signal change with that signal's
    data, recipe and own steps; a rename of it is followed in the step."""
    lr, src = _made_setup(tmp_path)
    try:
        store.set_transforms({"derived/twice": {"expr": "x + {other}"}})
        base = np.arange(20) * 2.0
        v0 = store.version("derived/twice")
        store.set_transforms({"derived/other": {"scale": 10.0}})                   # its own step
        assert store.version("derived/twice") != v0
        assert np.allclose(store.signal("derived/twice")[1], base + 10 * (np.arange(20) + 5))
        v1 = store.version("derived/twice")
        store.remove_derived("other")                                               # its recipe made again
        store.add_derived("affine", [src], {"gain": 1.0, "bias": 7.0}, name="other")
        assert store.version("derived/twice") != v1
        assert np.allclose(store.signal("derived/twice")[1], base + 10 * (np.arange(20) + 7))
        v2 = store.version("derived/twice")
        store.set_transforms({src: {"offset": 1.0}})                               # the data under both
        assert store.version("derived/twice") != v2
        store.set_transforms({src: None})
        new = store.rename_derived("other", "base")
        assert store.transforms["derived/twice"]["expr"] == "x + {base}" and new == "base"
        assert np.allclose(store.signal("derived/twice")[1], base + 10 * (np.arange(20) + 7))
    finally:
        _made_cleanup(lr)


def test_a_step_naming_a_made_signal_that_is_gone_says_what_to_do(tmp_path):
    """IV1 review: the made signal a step names was deleted - the step's signal is not read (it is listed as not
    valid), and the message says which step, which signal and what to do."""
    from svcore.analysis import OpError
    lr, _src = _made_setup(tmp_path)
    try:
        store.set_transforms({"derived/twice": {"expr": "x + {other}"}})
        store.remove_derived("other", edit=True)
        with pytest.raises(OpError, match="The step on twice uses other, which is not a made signal \\(deleted, or never made\\): remove the step or make other."):
            store.signal("derived/twice")
        info = next(s for s in store.describe_derived()["signals"] if s["id"] == "derived/twice")
        assert info["valid"] is False
    finally:
        _made_cleanup(lr)


def test_closing_a_file_a_step_names_is_like_closing_a_recipes_source(tmp_path):
    """A step on a made signal naming another file's signal, and a recipe made from that file: closing the file leaves
    both not read alike (KeyError: not shown, never made up)."""
    lr, src = _made_setup(tmp_path)
    q = tmp_path / "d.csv"
    q.write_bytes(("Time,W\n" + "".join(f"{i * 0.1:.1f},{i:.1f}\n" for i in range(20))).encode())
    lr2 = store.open_file(str(q))
    try:
        store.set_transforms({"derived/twice": {"expr": f"x + {{@{lr2.id}:W}}"}})
        store.add_derived("negate", [f"{lr2.id}/W"], {}, name="fromW")
        assert np.allclose(store.signal("derived/twice")[1], np.arange(20) * 3.0)
        store.remove(lr2.id)
        for sid in ("derived/twice", "derived/fromW"):
            with pytest.raises(KeyError):
                store.signal(sid)
        assert {s["name"]: s["valid"] for s in store.describe_derived()["signals"]}["twice"] is False
    finally:
        _made_cleanup(lr)


def test_the_cycle_check_follows_only_what_can_lead_back(tmp_path):
    """IV1 review: a step reads a FILE's signal as recorded (itself or another - never a cycle, as before IV1); a made
    signal it reads with its recipe and steps. So the one real cycle through a file's signal is its step naming a made
    signal made from it - which does recurse when let in."""
    from svcore.analysis import OpError
    lr, src = _made_setup(tmp_path)
    try:
        store.set_transforms({src: {"expr": "sin(x) + {V}"}})                   # itself, as recorded: allowed
        assert np.allclose(store.signal(src)[1], np.sin(np.arange(20.0)) + np.arange(20.0))
        store.set_transforms({src: None})
        with pytest.raises(OpError, match="V would depend on itself: its step uses twice, which is made from V"):
            store.set_transforms({src: {"expr": f"x + {{@{DERIVED}:twice}}"}})
        store.transforms[src] = {"expr": f"x + {{@{DERIVED}:twice}}"}            # let in by hand: it is a real cycle
        try:
            with pytest.raises(RecursionError):
                store.signal(src)
        finally:
            store.transforms.pop(src, None)
        # a made signal reading a file's signal whose step names ANOTHER file signal: fine
        store.set_transforms({src: {"expr": "x * 2"}, "derived/twice": {"expr": f"x + {{@{lr.id}:V}}"}})
        assert np.all(np.isfinite(store.signal("derived/twice")[1]))
    finally:
        store.transforms.pop(src, None)
        _made_cleanup(lr)


def test_a_session_saved_before_iv1_with_one_expression_on_several_signals_opens(tmp_path):
    """What files.ts applyState sends for an old session's `transforms`: one spec per signal, each naming the others
    and itself ({B} on B reads B as recorded) - accepted as before IV1."""
    from fastapi.testclient import TestClient
    from app.main import app
    p = tmp_path / "o.csv"
    p.write_bytes(("Time,A,B,Two words\n" + "".join(f"{i * 0.1:.1f},{i:.1f},{2 * i:.1f},3\n" for i in range(20))).encode())
    lr = store.open_file(str(p))
    try:
        spec = {"expr": "sin(x) + {B} * {Two words}"}
        r = TestClient(app).post("/api/transforms", json={"specs": {f"{lr.id}/A": spec, f"{lr.id}/B": spec}})
        assert r.status_code == 200, r.text
        assert np.allclose(store.signal(f"{lr.id}/B")[1], np.sin(2.0 * np.arange(20)) + 2.0 * np.arange(20) * 3)
    finally:
        store.set_transforms({f"{lr.id}/A": None, f"{lr.id}/B": None})
        store.remove(lr.id)
