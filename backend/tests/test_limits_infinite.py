"""AUTO-2: an infinite value (an overflow, a division by zero in the logger) breaks a limit - it was skipped."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore.limits import check_limits  # noqa: E402


def test_infinite_values_are_outside():
    t = np.arange(5.0)
    r = check_limits(t, np.array([1, 2, np.inf, 2, 1.0]), 0, 10)
    assert not r["pass"] and r["violations"] == 1 and r["first"] == 2.0 and r["worst"] == np.inf
    r = check_limits(t, np.array([1, 2, -np.inf, 2, 1.0]), 0, 10)
    assert not r["pass"] and r["worst"] == -np.inf
    assert check_limits(t, np.array([1, 2, np.inf, 2, 1.0]), 0, None)["pass"]      # no upper limit: +inf is fine


def test_missing_values_are_still_not_checked():
    t = np.arange(5.0)
    r = check_limits(t, np.array([1, 2, np.nan, 2, 1.0]), 0, 10)
    assert r["pass"] and r["samples"] == 4


def test_cli_check_fails_on_an_infinite_value(tmp_path):
    from app.checks import run_checks
    f = tmp_path / "run.csv"
    f.write_bytes(b"time,x\n0,1\n1,2\n2,inf\n3,2\n")
    out = run_checks(str(f), [{"signal": "x", "lo": 0, "hi": 10}])
    assert out["results"][0]["status"] == "fail"
