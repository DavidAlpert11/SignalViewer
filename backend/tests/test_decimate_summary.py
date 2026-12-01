"""PERF-2: the block summaries serve every display bin of at least one block (before: only from two blocks a bin,
so a signal under ~3-6 M samples was scanned whole on each full view). Checked against a brute-force min / max of
every bin: each bin's smallest and largest sample is among the points drawn, whatever the size, window or NaNs."""
import os
import sys
import time

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore.decimate import BLOCK, _minmax_range, _summary  # noqa: E402


def _bins(s0: int, s1: int, n_out: int):
    """The bins _minmax_range uses on the summary path: the partial head, nb_out runs of whole blocks, the tail."""
    b0, b1 = -(-s0 // BLOCK), s1 // BLOCK
    out = [(s0, b0 * BLOCK)] if b0 * BLOCK > s0 else []
    nbk = b1 - b0
    ng = min(max(1, n_out // 2), nbk)
    e = (np.arange(ng + 1) * nbk) // ng
    out += [(int(b0 + a) * BLOCK, int(b0 + b) * BLOCK) for a, b in zip(e[:-1], e[1:])]
    if b1 * BLOCK < s1:
        out.append((b1 * BLOCK, s1))
    return out


@pytest.mark.parametrize("n", [1_000_003, 2_000_000, 3_000_007, 4_500_001])
@pytest.mark.parametrize("n_out", [3200, 6400])
def test_every_bin_keeps_its_min_and_max(n, n_out):
    rng = np.random.default_rng(n % 97 + n_out)
    y = rng.standard_normal(n)
    y[rng.integers(0, n, 30)] = np.nan
    y[(n // BLOCK // 3) * BLOCK:(n // BLOCK // 3 + 2) * BLOCK] = np.nan      # two whole blocks of NaN
    y[n // 2 + 17] = 99.0
    for a, b in [(0, n), (12_345, n - 999), (n // 4, n // 4 + 2000 * BLOCK + 77)]:
        b = min(b, n)
        idx = _minmax_range(y, a, b, n_out)
        assert np.all(np.diff(idx) > 0) and idx[0] >= a and idx[-1] < b
        if (b - a) / (n_out // 2) < BLOCK:
            continue                                     # the direct scan (checked elsewhere)
        assert len(idx) <= n_out + 12                   # (+ the partial head and tail: up to 6 each)
        got = set(idx.tolist())
        for s0, s1 in _bins(a, b, n_out):
            seg = y[s0:s1]
            if np.isnan(seg).all():
                continue
            assert s0 + int(np.nanargmin(seg)) in got and s0 + int(np.nanargmax(seg)) in got
        assert np.nanmax(y[idx]) == np.nanmax(y[a:b]) and np.nanmin(y[idx]) == np.nanmin(y[a:b])


def test_a_3m_sample_full_view_uses_the_summaries():
    """The case that was slow: 3 M samples, 3200 points - answered from the cached summaries, not by a scan."""
    y = np.random.default_rng(1).standard_normal(3_000_000)
    _summary(y)
    t = time.perf_counter()
    for _ in range(10):
        _minmax_range(y, 0, len(y), 3200)
    assert (time.perf_counter() - t) / 10 < 0.003         # a scan takes ~4-10 ms; the summaries ~0.2 ms
