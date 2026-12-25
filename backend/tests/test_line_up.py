"""NC2-D: loggers of one run that did not start together are found by one quantity they both measured, whatever its name and
unit; two runs that only look alike are not; and two different quantities are never called reliable."""
import numpy as np
import pytest

from app.store import Store
from svcore import sync


def _csv(p, head, *cols):
    np.savetxt(p, np.column_stack(cols), delimiter=",", header=head, comments="", fmt="%.6f")
    return str(p)


def _speed(t, seed=1):
    r = np.random.default_rng(seed)
    at = np.sort(r.uniform(5, 100, 9))
    return 1500 + sum(r.uniform(-400, 700) * np.clip((t - a) / 3, 0, 1) for a in at)


@pytest.fixture
def rig(tmp_path):
    s = Store()
    t, d, f = np.arange(0, 120, 0.01), np.arange(0, 112, 0.005), np.arange(0, 119, 0.5)
    ids = [s.open_file(x).id for x in (
        _csv(tmp_path / "ctrl.csv", "time,Engine speed [rpm]", t, _speed(t)),
        _csv(tmp_path / "daq.csv", "time,ShaftSpeed_radps", d, _speed(d + 2.4) * np.pi / 30),
        _csv(tmp_path / "fuel.csv", "time,fuel_flow_lb_per_h", f, 3 + _speed(f) / 900))]
    return s, ids


def test_a_logger_that_started_later_is_found_by_its_own_name_and_unit(rig):
    s, (c, d, f) = rig
    r = sync.line_up([(i, s.runs[i].run) for i in (c, d, f)], [c, d, f])
    assert [(m["id"], m["onto"]) for m in r["moves"]] == [(d, c)] and r["moves"][0]["offset"] == pytest.approx(2.4, abs=0.02)
    assert r["unmatched"] == [f]
    s.runs[d].run.time_offset = 2.4
    assert sync.line_up([(i, s.runs[i].run) for i in (c, d)], [d]) == {"moves": [], "unmatched": []}          # lined up: nothing to say


def test_two_different_quantities_are_alike_in_shape_not_reliable(rig):
    s, (c, _d, f) = rig
    a, b = s.runs[c].run, s.runs[f].run
    got = sync.suggest(a, b, "Engine speed [rpm]", "fuel_flow_lb_per_h")[0]
    assert got["corr"] > 0.9 and got["shape"] and got["quality"] == "medium"
    d = s.runs[_d].run
    got = sync.suggest(a, d, "Engine speed [rpm]", "ShaftSpeed_radps")[0]
    assert got["quality"] == "high" and "shape" not in got


def test_two_runs_of_one_test_are_not_said_to_start_apart(tmp_path):
    s = Store()
    t = np.arange(0, 120, 0.02)
    ids = [s.open_file(_csv(tmp_path / f"r{k}.csv", "time,Speed [rpm],Load [kW]", t, _speed(t, k), _speed(t, k + 7) / 100)).id for k in (1, 2)]
    assert sync.line_up([(i, s.runs[i].run) for i in ids], ids)["moves"] == []
