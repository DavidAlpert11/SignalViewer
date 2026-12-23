"""PF-1: a big file costs about its own size in memory - opening it, its small pictures, the report's scan and the
automatic check make no copies the size of the data (a 5 M x 20 Parquet took the server to four times its size, then
the automatic report and the pictures to ten times, and the system stopped the app).
    python -m pytest backend/tests/test_big_file_memory.py

Peaks are measured with tracemalloc (numpy's arrays) - and Arrow's own pool for the Parquet read, in a process of its
own so its high-water mark is this read's alone. The bounds are generous: they fail on a full-size copy per signal,
not on a few megabytes."""
import json
import os
import subprocess
import sys
import tracemalloc

import numpy as np
import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))

from app.store import spark, spark_of, store  # noqa: E402
from svcore import autocheck, bytestream as bs  # noqa: E402
from svcore.models import Run, Signal  # noqa: E402

N, K = 400_000, 12                 # 12 signals of 400,000 samples: 38 MB of float64 - mid-size, a second or two


def _old_spark(y, points=40):
    """`spark` as it was before PF-1 (three full-size temporaries): the reference the new one must equal."""
    y = np.asarray(y, dtype=np.float64)
    k = len(y)
    if k == 0:
        return None
    if k <= points:
        lo = hi = y
    else:
        edges = np.linspace(0, k, points + 1).astype(np.int64)[:-1]
        f = np.isfinite(y)
        lo = np.minimum.reduceat(np.where(f, y, np.inf), edges)
        hi = np.maximum.reduceat(np.where(f, y, -np.inf), edges)
        lo[~np.isfinite(lo)] = np.nan
        hi[~np.isfinite(hi)] = np.nan
    if not np.isfinite(lo).any():
        return None
    r = lambda a: [None if not np.isfinite(v) else float(f"{v:.6g}") for v in a]
    return {"lo": r(lo), "hi": r(hi)}


def _old_byte_like(y):
    y = np.asarray(y, dtype=np.float64)
    y = y[np.isfinite(y)]
    if len(y) < 32 or y.min() < 0 or y.max() > 255:
        return False
    s = y[:: max(1, len(y) // 20000)]
    return bool(np.all(np.abs(s - np.round(s)) < 1e-6) and len(np.unique(s)) >= 8)


def _peak(fn):
    """The most memory `fn` held above what was there before it, in bytes; skipped where it cannot be measured."""
    try:
        tracemalloc.start()
    except RuntimeError:
        pytest.skip("tracemalloc cannot run here")
    try:
        base = tracemalloc.get_traced_memory()[0]
        tracemalloc.reset_peak()
        out = fn()
        return tracemalloc.get_traced_memory()[1] - base, out
    finally:
        tracemalloc.stop()


def _cases():
    rng = np.random.default_rng(7)
    y = rng.standard_normal(100_003)
    gaps = y.copy()
    gaps[rng.integers(0, len(y), 5000)] = np.nan
    gaps[20_000:27_000] = np.nan                       # whole slices with no value
    spike = np.zeros(100_003)
    spike[61_234] = 1e9                                # the needle: one sample
    inf = gaps.copy()
    inf[10] = np.inf
    inf[50_000] = -np.inf
    inf[70_000:73_000] = np.inf                        # a slice with nothing finite in it
    return {"noise": y, "gaps": gaps, "spike": spike, "inf": inf, "all nan": np.full(5000, np.nan),
            "float32": gaps.astype(np.float32), "int": rng.integers(-500, 500, 90_001), "uint8": rng.integers(0, 255, 90_001).astype(np.uint8),
            "short": y[:30], "empty": y[:0], "bool": y > 0, "41": y[:41]}


@pytest.mark.parametrize("points", [8, 40, 120])
def test_spark_is_what_it_was(points):
    for name, y in _cases().items():
        assert spark(None, y, points) == _old_spark(y, points), name
    s = spark(None, _cases()["spike"], 40)
    assert s is not None and max(v for v in s["hi"] if v is not None) == pytest.approx(1e9)      # the needle is drawn


def test_spark_makes_no_copy_of_the_signal():
    y = np.random.default_rng(1).standard_normal(N)
    y[1000:1100] = np.nan
    peak, out = _peak(lambda: spark(None, y, 40))
    assert out == _old_spark(y, 40)
    assert peak < 0.1 * y.nbytes, f"spark held {peak / 1e6:.1f} MB for a signal of {y.nbytes / 1e6:.1f} MB"


def test_spark_is_kept_per_array(monkeypatch):
    import app.store as st
    y = np.random.default_rng(2).standard_normal(50_000)
    calls = []
    real = st.spark
    monkeypatch.setattr(st, "spark", lambda *a: calls.append(1) or real(*a))
    a, b = spark_of(None, y, 40), spark_of(None, y, 40)
    assert a == b == real(None, y, 40) and len(calls) == 1
    assert spark_of(None, y, 20) == real(None, y, 20) and len(calls) == 2          # another size: its own picture
    y2 = y.copy()                                                                   # the file read again: a new array
    y2[7] = 99.0
    assert spark_of(None, y2, 40) == real(None, y2, 40) and len(calls) == 3


def test_byte_like_is_what_it_was_and_copies_nothing():
    rng = np.random.default_rng(3)
    cases = dict(_cases(), bytes=rng.integers(0, 256, 60_000).astype(np.float64), unit=rng.uniform(0, 1, 60_000),
                 few=rng.integers(0, 4, 60_000).astype(np.float64))
    with_inf = cases["bytes"].copy()
    with_inf[5] = np.inf                                # an infinite value is no value: the rest are still bytes
    cases["bytes inf"] = with_inf
    for name, y in cases.items():
        assert bs.is_byte_like(y) == _old_byte_like(y), name
        assert bs._byte_like(y) == _old_byte_like(y), name
    assert bs.is_byte_like(cases["bytes"]) and bs.is_byte_like(with_inf)
    y = rng.standard_normal(N)
    peak, out = _peak(lambda: bs._byte_like(y))
    assert out is False and peak < 0.1 * y.nbytes


def _run(tmp_path=None, dtype=np.float64):
    rng = np.random.default_rng(5)
    t = np.arange(N) / 1000.0
    run = Run(file_path="big.parquet", csv_display_name="big", time=t)
    run.signals = {f"s{i:02d}": Signal(name=f"s{i:02d}", data=(np.sin(t * (i + 1) * 0.01) + 0.1 * rng.standard_normal(N)).astype(dtype))
                   for i in range(K)}
    run.compute_metadata()
    return run


def test_the_automatic_check_holds_no_copy_of_every_signal():
    run = _run()
    data = sum(s.data.nbytes for s in run.signals.values())
    sigs = autocheck._numeric(run)
    assert all(y is run.signals[n].data for n, _t, y in sigs)            # the file's own arrays
    assert all(t is run.time for _n, t, _y in sigs)                      # ... and its one time vector
    peak, found = _peak(lambda: autocheck.scan(run))
    assert isinstance(found, list)
    assert peak < 0.75 * data, f"the check held {peak / 1e6:.0f} MB over data of {data / 1e6:.0f} MB"


def test_the_automatic_check_says_the_same_for_other_number_types():
    """A float32 / integer file is judged as float64, one signal at a time: the same findings as before."""
    a = autocheck.scan(_run(dtype=np.float32))
    r = _run(dtype=np.float32)
    for s in r.signals.values():
        s.data = s.data.astype(np.float64)
    assert json.dumps(a, sort_keys=True, default=float) == json.dumps(autocheck.scan(r), sort_keys=True, default=float)
    off = _run()
    off.time_offset = 3.0                                                # a shifted file: one shifted time for all
    sigs = autocheck._numeric(off)
    assert len({id(t) for _n, t, _y in sigs}) == 1 and sigs[0][1][0] == pytest.approx(3.0)


def test_the_reports_scan_reads_a_big_file_once(monkeypatch):
    from app.reportparts import scan
    from app.store import LoadedRun
    run = _run()
    lr = LoadedRun(id="pf1big", run=run, name="big", load_report={})
    with store._lock:
        store.runs[lr.id] = lr
        store.order.append(lr.id)
    try:
        data = sum(s.data.nbytes for s in run.signals.values())
        looked = []
        real = bs._byte_like
        monkeypatch.setattr(bs, "_byte_like", lambda y: looked.append(1) or real(y))
        peak, first = _peak(lambda: scan(store, [lr.id]))
        assert peak < 0.25 * data, f"the scan held {peak / 1e6:.0f} MB over data of {data / 1e6:.0f} MB"
        n = len(looked)
        assert n == K
        assert scan(store, [lr.id]) == first and len(looked) == n       # asked again: no signal is read again
        run.signals["s00"].data = run.signals["s00"].data.copy()        # the file read again: that signal is new
        scan(store, [lr.id])
        assert len(looked) == n + 1
    finally:
        store.remove(lr.id)


_CHILD = r"""
import json, sys, tracemalloc
sys.path.insert(0, sys.argv[2])
import numpy as np
import pyarrow as pa
import pyarrow.parquet  # noqa: F401 - loaded before the measure starts: its modules are not the file's memory
try:
    import pandas  # noqa: F401 - Arrow loads it on the way to numpy: modules too
except ImportError:
    pass
from svcore.parquet_loader import load_parquet
pool = pa.default_memory_pool()
before = pool.max_memory() or 0
tracemalloc.start()
run, rep = load_parquet(sys.argv[1], "big")
peak = tracemalloc.get_traced_memory()[1]
raw = run.time.nbytes + sum(s.data.nbytes for s in run.signals.values())
print(json.dumps({"raw": raw, "numpy": peak, "arrow": (pool.max_memory() or 0) - before, "held": pool.bytes_allocated(),
                  "own": all(s.data.flags.owndata and s.data.flags.writeable for s in run.signals.values()),
                  "sum": float(sum(float(np.nansum(s.data)) for s in run.signals.values())), "n": len(run.signals)}))
"""


def test_a_big_parquet_opens_in_about_its_own_size(tmp_path):
    pa = pytest.importorskip("pyarrow")
    import pyarrow.parquet as pq
    n, k = 700_000, 15                                       # 90 MB as float64: over the loader's "whole table" size
    rng = np.random.default_rng(0)
    t = np.arange(n) / 1000.0
    cols = {"Time": t}
    total = 0.0
    for i in range(k):
        y = np.sin(t * (i + 1) * 0.01) + 0.1 * rng.standard_normal(n)
        if i == 3:
            y[1000:1200] = np.nan
        if i == 4:
            y = y.astype(np.float32)
        cols[f"s{i:02d}"] = y
        total += float(np.nansum(y.astype(np.float64)))
    path = tmp_path / "big.parquet"
    pq.write_table(pa.table(cols), path, row_group_size=100_000)
    del cols
    out = subprocess.run([sys.executable, "-c", _CHILD, str(path), os.path.join(HERE, "..")], capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr[-2000:]
    m = json.loads(out.stdout.strip().splitlines()[-1])
    assert m["n"] == k and m["own"] and m["sum"] == pytest.approx(total, rel=1e-9)
    if not m["arrow"]:
        pytest.skip("this Arrow build does not tell its pool's high-water mark")
    peak = (m["numpy"] + m["arrow"]) / m["raw"]
    assert peak < 1.9, f"opening took {peak:.2f} times the data (numpy {m['numpy'] / 1e6:.0f} MB + Arrow {m['arrow'] / 1e6:.0f} MB of {m['raw'] / 1e6:.0f} MB)"
    assert m["held"] < 0.05 * m["raw"]                      # nothing of the table stays after the read
    os.remove(path)
