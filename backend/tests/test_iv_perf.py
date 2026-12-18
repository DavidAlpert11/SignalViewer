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


def test_a_given_up_analysis_stops(monkeypatch):
    """IV perf: heavy(..., abandon=True) - when the asker leaves while the job runs (the screen asked again with a
    newer setting), the job stops at its next check_cancelled instead of keeping a core busy."""
    import asyncio
    import time

    import pytest
    from fastapi import HTTPException

    from app import common
    from svcore.load_common import check_cancelled
    left = [0.0]

    async def gone():
        return left[0] > 0 and time.monotonic() > left[0]
    monkeypatch.setattr(common, "asker_gone", gone)
    monkeypatch.setattr(common, "ABANDON_POLL", 0.02)
    steps = [0]

    def work():
        for _ in range(500):                   # 5 s if never stopped
            check_cancelled()
            steps[0] += 1
            time.sleep(0.01)
        return "done"

    async def ask(abandon):
        left[0] = time.monotonic() + 0.2       # the asker leaves after 0.2 s
        return await common.heavy(work, abandon=abandon)
    with pytest.raises(HTTPException) as e:
        asyncio.run(ask(True))
    assert e.value.status_code == 499 and steps[0] < 100
    check_cancelled()                          # the worker thread's flag does not stay behind


def _pair(st: Store, nsig: int, n: int = 2000):
    """Two runs of one simulation: most signals the same in both, every fifth parted from the middle on."""
    t = np.arange(n) / 100.0
    ids = []
    for which in ("A", "B"):
        r = Run(file_path=which, csv_display_name=which, time=t)
        for i in range(nsig):
            y = np.sin(t * (1 + i / 7.0)) * (1 + i % 3)
            if which == "B" and i % 5 == 0:
                y = y + np.where(t > t[-1] / 2, 0.01 * (t - t[-1] / 2), 0.0)
            r.signals[f"s{i}"] = Signal(name=f"s{i}", data=y, time=t)
        r.compute_metadata()
        ids.append(st.add_pushed(which, r)[0].id)
    return ids


def test_where_parted_asked_again_reads_nothing_again(monkeypatch):
    """IV perf: a question asked again with another heat-map width, sensitivity or range judges the kept pairs: no
    pair is read again (`prepare`), and the same question is the same answer; a bystander whose samples are the same
    in both runs has its noise read once, not twice."""
    from svcore import divergence as dv
    from svcore.investigate_runs import PartedRequest, where_parted
    st = Store()
    a, b = _pair(st, 20)
    calls = {"prepare": 0, "noise": 0}
    real_prepare, real_noise = dv.prepare, dv._noise

    def prepare(*x, **kw):
        calls["prepare"] += 1
        return real_prepare(*x, **kw)

    def noise(y):
        calls["noise"] += 1
        return real_noise(y)
    monkeypatch.setattr(dv, "prepare", prepare)
    monkeypatch.setattr(dv, "_noise", noise)
    first = where_parted(st._source(), PartedRequest(runsA=[a], runsB=[b], cols=100))
    assert calls == {"prepare": 20, "noise": 20 + 4}          # 16 bystanders once, 4 parted pairs twice
    assert len(first["ranked"]) == 4
    for again in ({"cols": 101}, {"floor": 0.001}, {"range": "span", "t0": 3.0, "t1": 15.0}, {"reference": "B"}):
        where_parted(st._source(), PartedRequest(runsA=[a], runsB=[b], **{"cols": 100, **again}))
    assert calls["prepare"] == 20
    resize = where_parted(st._source(), PartedRequest(runsA=[a], runsB=[b], cols=101))
    plain = dv.divergence([(f"s{i}", st.signal(f"{a}/s{i}"), st.signal(f"{b}/s{i}")) for i in range(20)], 0.0,
                          float(st.signal(f"{a}/s0")[0][-1]), cols=101)
    heat = {x["name"]: x["heat"] for x in plain["ranked"] + plain["same"]}
    assert all(x["heat"] == heat[x["name"]] for x in resize["ranked"] + resize["same"] if "heat" in x)
    # a change of one signal reads that pair again, and only it
    before = calls["prepare"]
    st.set_transforms({f"{a}/s3": {"offset": 0.5}})
    where_parted(st._source(), PartedRequest(runsA=[a], runsB=[b], cols=100))
    assert calls["prepare"] == before + 1


def test_where_parted_scales_with_the_signals(monkeypatch):
    """IV perf: twice the signals, twice the pairs read - linear (the story's pairs are capped)."""
    from svcore import divergence as dv
    from svcore.investigate_runs import PartedRequest, where_parted
    counts = []
    for nsig in (10, 20):
        st = Store()
        a, b = _pair(st, nsig)
        calls = [0]
        real = dv.threshold_base

        def counted(*x, **kw):
            calls[0] += 1
            return real(*x, **kw)
        monkeypatch.setattr(dv, "threshold_base", counted)
        where_parted(st._source(), PartedRequest(runsA=[a], runsB=[b]))
        monkeypatch.setattr(dv, "threshold_base", real)
        counts.append(calls[0])
    assert counts[1] <= 2.2 * counts[0], counts


def test_the_story_looks_at_each_signals_levels_once(monkeypatch):
    """IV perf: whether a signal is a level signal (`few_levels`) is asked once per signal in one story (the relations
    asked again), and only a signal that may be one has all its samples sorted - a continuous one is told by a strided
    look (half the story's time at 1000 signals)."""
    from svcore import divergence_story as ds
    from svcore.investigate_runs import PartedRequest, where_parted
    st = Store()
    a, b = _pair(st, 20, n=8000)
    asked, sorted_all = [0], [0]
    real_few, real_unique = ds.few_levels, np.unique

    def few(*x):
        asked[0] += 1
        return real_few(*x)

    def unique(v, *x, **kw):
        if sys._getframe(1).f_code.co_name == "few_levels" and len(v) > 2 * ds.LEVELS_PEEK + 2:
            sorted_all[0] += 1
        return real_unique(v, *x, **kw)
    monkeypatch.setattr(ds, "few_levels", few)
    monkeypatch.setattr(ds.np, "unique", unique)
    out = where_parted(st._source(), PartedRequest(runsA=[a], runsB=[b], cols=100))
    monkeypatch.setattr(ds.np, "unique", real_unique)
    assert out["story"] and 0 < asked[0] <= 20
    assert sorted_all[0] == 0                                  # every signal of _pair is continuous


def test_where_parted_given_up_stops_within_a_few_pairs(monkeypatch):
    """IV perf: Where they parted asked through the route's way (heavy, abandon=True) stops reading pairs within a few
    once its asker left - not at the end of all of them."""
    import asyncio
    import time

    import pytest
    from fastapi import HTTPException

    from app import common
    from svcore import divergence as dv
    from svcore import investigate_runs as ir
    st = Store()
    a, b = _pair(st, 60, n=400)
    left = [0.0]

    async def gone():
        return left[0] > 0 and time.monotonic() > left[0]
    monkeypatch.setattr(common, "asker_gone", gone)
    monkeypatch.setattr(common, "ABANDON_POLL", 0.02)
    read = [0]
    real = dv.prepare

    def slow(*x, **kw):
        read[0] += 1
        time.sleep(0.05)                     # 60 pairs: 3 s if never stopped
        return real(*x, **kw)
    monkeypatch.setattr(dv, "prepare", slow)

    async def ask():
        left[0] = time.monotonic() + 0.3
        return await common.heavy(ir.where_parted, st._source(), ir.PartedRequest(runsA=[a], runsB=[b]), abandon=True)
    with pytest.raises(HTTPException) as e:
        asyncio.run(ask())
    assert e.value.status_code == 499 and read[0] < 30


def test_switching_the_reference_judges_nothing_again(monkeypatch):
    """IV perf: which run is the reference changes only the story - the judged pairs are kept apart from it, so a
    switch judges no pair again (and reads none), tells the story once, and answers as a fresh question would."""
    from svcore import divergence as dv
    from svcore import divergence_story as ds
    from svcore.investigate_runs import PartedRequest, where_parted
    from svcore.memcache import CACHE
    st = Store()
    a, b = _pair(st, 20)
    CACHE.clear()
    where_parted(st._source(), PartedRequest(runsA=[a], runsB=[b], cols=100))
    calls = {"judge": 0, "prepare": 0, "story": 0}
    for name, mod in (("judge", dv), ("prepare", dv), ("story", ds)):
        real = getattr(mod, name)

        def counted(*x, _n=name, _real=real, **kw):
            calls[_n] += 1
            return _real(*x, **kw)
        monkeypatch.setattr(mod, name, counted)
    switched = where_parted(st._source(), PartedRequest(runsA=[a], runsB=[b], cols=100, reference="B"))
    assert calls == {"judge": 0, "prepare": 0, "story": 1}, calls
    monkeypatch.undo()
    CACHE.clear()
    assert switched == where_parted(st._source(), PartedRequest(runsA=[a], runsB=[b], cols=100, reference="B"))


def test_the_scheduler_reads_each_candidate_once_per_run(monkeypatch):
    """IV perf: what a level signal switches by - each parted signal is read at every level signal's switches in one
    call per run (it was once per level signal and candidate: state signals x parted signals), and the answer is the
    same: the ramp that crosses one level at each switch, in both runs (the switches 0.5 s later in B)."""
    import pytest

    from svcore import divergence_story as ds
    t = np.arange(4000) / 100.0
    levels = {f"L{j}": ((t, (t > 10 + j).astype(float)), (t, (t > 10.5 + j).astype(float))) for j in range(5)}
    cands = {f"c{i}": ((t, np.sin(t * (1 + i / 9))), (t, np.sin(t * (1 + i / 9)))) for i in range(30)}
    cands["ramp"] = ((t, t - 10.0001), (t, t - 10.5001))
    calls = [0]
    real = np.interp

    def interp(*x, **kw):
        calls[0] += 1
        return real(*x, **kw)
    monkeypatch.setattr(ds.np, "interp", interp)
    found = ds._schedulers(levels, cands)
    monkeypatch.setattr(ds.np, "interp", real)
    assert calls[0] == 2 * len(cands)                          # not 2 x 5 x 31
    assert [(found[f"L{j}"]["name"], found[f"L{j}"]["levels"][0]["at"]) for j in range(5)] == \
        [("ramp", pytest.approx(j, abs=0.01)) for j in range(5)]  # each level signal: the ramp at its own level
