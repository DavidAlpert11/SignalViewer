"""Every size and moment a finding says, worked out again from the recording's own columns with nothing of the app: what a person reads with the
cursor. "Up to 7.18 at 222.6 s" read 7.28 there, 7.99 at 225 and 13 at 201: it was the largest of what was left after the loop's usual answer. Over the
matrix of recordings and random ones (SV_ALL=1: thirty)."""
import os
import re
import sys

import numpy as np
import pandas as pd
import pytest

from app.departures import departures, front, text_of
from app.reportparts_chain import run_chain
from app.store import Store

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "recordings"))
import make  # noqa: E402
import variants  # noqa: E402

N = r"(-?\d+(?:\.\d+)?(?:e[-+]?\d+)?)"
FEW = [0, 7, 14, 19, 22, 31] if not os.environ.get("SV_ALL") else list(range(30))


@pytest.fixture(scope="module")
def matrix(tmp_path_factory):
    d = tmp_path_factory.mktemp("matrix")
    was, make.H = make.H, str(d)
    try:
        make.main()
    finally:
        make.H = was
    return {p.name[:2]: str(p) for p in sorted(d.rglob("*.*")) if p.is_file() and p.name[:2].isdigit()}


def _near(said, true, what):
    """The said number is the true one, to the digits it was said with."""
    digits = len(said.split("e")[0].replace("-", "").replace(".", "").lstrip("0")) or 1
    v = float(said)
    assert abs(v - true) <= 0.6 * 10 ** (np.floor(np.log10(abs(true))) - digits + 1) + 1e-9 if true else abs(v) < 1e-6, (what, said, true)


def _check(path):
    s = Store()
    rid = s.open_file(path).id
    col = lambda n: tuple(np.asarray(v, float) for v in s.signal(rid + "/" + n))                 # noqa: E731
    done = 0
    for q in [x for it in departures(s, rid)["items"] for x in [it, *it["with"]]]:
        said = re.sub("[\u2066-\u2069*]", "", text_of({**q, "with": []}))
        if q["kind"] not in ("loop", "stopped", "slowed", "element", "nav") or len(q["signals"]) < 2 and q["kind"] != "slowed":
            continue
        if q["kind"] == "nav" or q["t0"] is None or q["t1"] is None:
            continue
        a, b = (col(n) for n in q["signals"][-2:]) if len(q["signals"]) > 1 else (None, col(q["signals"][0]))
        t, y = b
        c = np.interp(t, *a) if a else None
        w = (t >= q["t0"] - 1e-6) & (t <= q["t1"] + 1e-6)
        e = y - c
        turn = max(np.nanmax(y) - np.nanmin(y), np.nanmax(c) - np.nanmin(c))
        if 300 < turn <= 361 and re.search("heading|course|yaw", q["signals"][-1], re.I):
            e = (e + 180) % 360 - 180
        m = re.search(r"(?:was up to|off its command by up to) " + N + r".*?(?:at|, at) " + N + " s", said)
        if m and q["kind"] in ("loop", "element") and "command" in said:
            if q["kind"] == "element":
                w = np.ones(len(t), bool) if "times" in said else w
            _near(m.group(1), np.nanmax(np.abs(e[w])), (path, said))
            k = np.argmin(np.abs(t - float(m.group(2))))
            assert np.nanmax(np.abs(e[w & (np.abs(t - t[k]) <= 0.06)])) >= 0.995 * np.nanmax(np.abs(e[w])), (path, said)
            done += 1
        m = re.search(r"stood about " + N + r".*?(above|below) its command", said)
        if m:
            _near(m.group(1), abs(np.nanmedian(e[w])), (path, said))
            assert (np.nanmedian(e[w]) > 0) == (m.group(2) == "above")
            done += 1
        if q["kind"] == "slowed":
            v, m = np.abs(np.diff(y) / np.diff(t)), re.search("no faster than " + N + ".*?up to " + N, said)
            _near(m.group(1), v[t[1:] > q["t0"]].max(), (path, said))
            _near(m.group(2), v[t[1:] <= q["t0"]].max(), (path, said))
            done += 1
        if q["kind"] == "stopped":
            v, mid = float(re.search(r"(?:stood at|ran to) " + N, said).group(1)), float(np.nanmedian(y[w]))
            assert abs(v - mid) <= 0.02 * abs(mid) + float(np.nanstd(y[w])), (path, said, mid)
            m = re.search(r"up to " + N, said)
            if m:
                _near(m.group(1), np.nanmax(np.abs(c[w] - np.nanmedian(y[w]))), (path, said))
            done += 1
    return done


@pytest.mark.parametrize("k", ["03", "04", "05", "07", "08", "12", "15", "16"])
def test_the_matrix_says_what_its_columns_hold(matrix, k):
    assert _check(matrix[k]) >= 1


@pytest.mark.parametrize("k", FEW)
def test_a_random_recording_says_what_its_columns_hold(tmp_path, k):
    f = tmp_path / "r.csv"
    variants.faulty(500 + k)[3].iloc[::2].to_csv(f, index=False, float_format="%.6f")
    _check(str(f))


def test_an_offset_is_said_as_one(matrix):
    s = Store()
    q = departures(s, s.open_file(matrix["16"]).id)["items"][0]
    said = re.sub("[\u2066-\u2069*]", "", text_of(q))
    assert "stood about 5.7" in said and "above its command, from 110.0 s to the end" in said and "up to" not in said, said


@pytest.mark.parametrize("k", ["02", "05", "07", "08"])
def test_the_fastest_of_an_actuator_is_of_its_samples(matrix, k):
    """A fin that went from 0.504 to 1.940 deg in 10 ms was said to have moved at 8.2 deg/s at most."""
    s = Store()
    rid = s.open_file(matrix[k]).id
    chain = run_chain(s, rid, None, "en")
    rows = front(s, rid, "en", chain)["cards"]["actuators"]["rows"]
    assert rows
    for r in rows:
        t, y = (np.asarray(v, float) for v in s.signal(r["ids"][-1]))
        ok = np.isfinite(y)
        true = float(np.max(np.abs(np.diff(y[ok]) / np.diff(t[ok]))))
        said = re.sub("[\u2066-\u2069]", "", r["cells"][2])
        _near(re.search(N, said).group(1), true, (k, r["cells"]))
