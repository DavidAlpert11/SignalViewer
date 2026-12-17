"""IV perf (owner, 2026-12-18: "changes of computations like these must be done efficiently and must not slow the
application"): guards that count work, never wall time - a made signal's version is worked out once per moment, not
once per path to it."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.store import DERIVED_ID, Store  # noqa: E402
from svcore.models import Run, Signal  # noqa: E402


def _lattice(st: Store, depth: int, width: int = 3) -> str:
    """Made signals `depth` levels deep, each of two of the level below (every one read by two): 2^depth paths to the
    file from the deepest; a step naming another made signal on some."""
    t = np.arange(200) / 100.0
    r = Run(file_path="f", csv_display_name="f", time=t)
    for i in range(width):
        r.signals[f"s{i}"] = Signal(name=f"s{i}", data=np.sin(t * (i + 1)), time=t)
    r.compute_metadata()
    lr = st.add_pushed("f", r)[0]
    names = [st.add_derived("affine", [f"{lr.id}/s{k}"], {"gain": 2.0, "bias": 0.0}, name=f"m{k}_0").name for k in range(width)]
    for level in range(1, depth):
        names = [st.add_derived("add", [f"{DERIVED_ID}/{names[k]}", f"{DERIVED_ID}/{names[(k + 1) % width]}"], {},
                                name=f"m{k}_{level}").name for k in range(width)]
        if level % 2:
            st.set_transforms({f"{DERIVED_ID}/{names[0]}": {"expr": "x + {" + names[1] + "}"}})
    return f"{DERIVED_ID}/{names[0]}"


def _count(st: Store, fn) -> int:
    calls = [0]
    real = st._base_version

    def counted(sig_id):
        calls[0] += 1
        return real(sig_id)
    st._base_version = counted                                  # type: ignore[method-assign]
    try:
        fn()
    finally:
        del st._base_version
    return calls[0]


def test_a_made_signals_version_is_linear_in_the_graph():
    for depth in (6, 12):
        st = Store()
        deep = _lattice(st, depth)
        v = st.version(deep)
        n = _count(st, lambda: st.version(deep))
        assert n <= 3 * depth + 1, (depth, n)                   # each made signal once (3 a level), not 2^depth
        assert st.version(deep) == v                            # the same key as before
        # a plot of it, and the list of made signals: each version once in all (and a step's cache key once more)
        assert _count(st, lambda: st.signal(deep)) <= 2 * 3 * depth + 1
        assert _count(st, st.describe_derived) <= 2 * 3 * depth + 1


def test_the_version_still_follows_a_change_below():
    st = Store()
    deep = _lattice(st, 5)
    v = st.version(deep)
    y = st.signal(deep)[1].copy()
    src = next(s for s in st.derived.values() if s.name == "m1_0").sources[0]
    st.set_transforms({src: {"offset": 1.0}})
    assert st.version(deep) != v and not np.allclose(st.signal(deep)[1], y)
