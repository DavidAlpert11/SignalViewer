"""1.40 (owner, 2026-11-29: "many runs - read the files, compute what is needed, keep it"): a folder summary's
measure can be the user's own Python operation - its number, or a statistic of the signal it returns - run file by
file in the operations worker, never loading the runs into the app."""
import json
import os

import numpy as np
import pytest

from app import pyops, prefs
from app.store import Store
from svcore import summary

OPS = '''
import numpy as np

@operation(name="Peak to peak")
def p2p(t, y):
    return float(np.nanmax(y) - np.nanmin(y))

@operation(name="Doubled", params={"k": 2.0})
def doubled(t, y, k=2.0):
    return y * k

@operation(name="Flight")
def flight(t, y):
    return {"duration": float(t[-1] - t[0]), "phase": "high" if np.nanmax(y) > 1.5 else "low"}

@operation(name="Gap", inputs=2)
def gap(t, a, b):
    return float(np.nanmax(np.abs(a - b)))
'''


@pytest.fixture()
def folder(tmp_path, monkeypatch):
    ops = tmp_path / "ops"
    ops.mkdir()
    (ops / "mine.py").write_text(OPS)
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path))
    monkeypatch.setattr(pyops, "folder", lambda: str(ops))
    pyops.stop()
    runs = tmp_path / "runs"
    runs.mkdir()
    t = np.arange(0, 10, 0.1)
    for i in range(3):
        (runs / f"run_{i}.csv").write_text("t,a,b\n" + "".join(f"{x},{(i + 1) * np.sin(x)},{np.cos(x)}\n" for x in t))
    yield str(runs)
    pyops.stop()


def test_python_measures_in_a_folder_summary(folder):
    measures = [{"name": "p2p", "signal": "a", "python": "mine.py:p2p"},
                {"name": "max doubled", "signal": "a", "python": "mine.py:doubled", "op": "max", "params": {"k": 3}},
                {"name": "gap", "signals": ["a", "b"], "python": "mine.py:gap"},
                {"name": "max a", "signal": "a", "op": "max"},
                {"signal": "a", "python": "mine.py:flight"}]
    summary.check(measures)

    def open_one(path):
        st = Store()
        return st, st.open_file(path).id
    cols, rows, skipped = summary.summarize_files(summary.folder_files([folder]), measures, "run_{n}", open_one, pyop=pyops.measure)
    assert not skipped and cols[:2] == ["recording", "n"]
    by = {r[1]: dict(zip(cols, r)) for r in rows}
    for i in range(3):
        r = by[i]
        assert r["p2p"] == pytest.approx(2 * (i + 1), rel=0.01)
        assert r["max doubled"] == pytest.approx(3 * r["max a"], rel=1e-6)
        assert r["gap"] > 0
        assert r["duration"] == pytest.approx(9.9) and r["phase"] == ("high" if i else "low")


def test_a_signal_from_python_needs_an_op(folder):
    st = Store()
    rid = st.open_file(os.path.join(folder, "run_0.csv")).id
    with pytest.raises(Exception, match="returns a signal"):
        summary.summarize_run(st, rid, [{"name": "x", "signal": "a", "python": "mine.py:doubled"}], "", pyops.measure)
    with pytest.raises(summary.SummaryError):
        summary.check([{"signal": "a", "python": "mine.py:p2p", "op": "nope"}])
