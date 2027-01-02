"""The recordings of the third trial (tools/spread_trial3): the same on every run, the press's load on the ram, and in the
two new generators the delays of the code come out of the twin runs."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "spread_trial3"))

import gen_lift  # noqa: E402
import gen_water  # noqa: E402
import trial3  # noqa: E402  (puts spread_trial2 on the path)
import trial_core  # noqa: E402
import trial_new  # noqa: E402


def _made(tmp_path, name, rec):
    groups, truth, _twins = trial_core.make(rec)
    path = tmp_path / f"{name}.csv"
    trial_core.write_csv(str(path), groups)
    return path.read_bytes(), truth


def test_the_same_twice(tmp_path):
    def rec():
        return next(r for r in trial3.brand_new() if r.name == "t3_water_3")
    assert _made(tmp_path, "a", rec()) == _made(tmp_path, "b", rec())


def test_the_press_load_is_on_the_ram(tmp_path):
    rec = next(r for r in trial3.old_new() if r.name == "t3_press_1")
    load = next(e for e in rec.events if e["kind"] == "load")
    _data, truth = _made(tmp_path, "p", rec)
    moved = {n: s["by_event"][load["id"]] for n, s in truth["signals"].items() if load["id"] in s["by_event"]}
    assert "ctrl.pos_cmd [mm]" not in moved                                   # the second set's slip: 6,000 m on the command
    assert moved["ram.force [kN]"]["size"] == pytest.approx(6.0, rel=0.05)


@pytest.mark.parametrize("module, event, follower, later", [
    # the lift: a call at 1 s closes the door at once; the coil is fed 0.3 s after the door (2 s to travel) is closed
    (gen_lift, {"kind": "call", "what_of": "call", "floor": 2}, "brake.coil_current [A]", 2.25),
    # the water loop: a pH set point at 2 s is seen by the 0.5 Hz controller in that tick; the probe is behind 8 s of pipe
    (gen_water, {"kind": "step", "what_of": "ph_set", "amp": -0.4}, "quality.ph", 8.0),
])
def test_truth_by_hand(module, event, follower, later):
    at = 1.0 if module is gen_lift else 2.0
    rec = trial_new._recipe(module, "by_hand", 5, 1, 1, [{"id": "e", "at": at, "what": "x", **event}], at + 12.0)
    _groups, truth, _twins = trial_core.make(rec)
    first = truth["signals"]["panel.floor_asked" if module is gen_lift else "ops.ph_set"]
    assert first["first_t"] == pytest.approx(at)
    assert truth["signals"][follower]["first_t"] == pytest.approx(at + later, abs=0.05 if module is gen_lift else 1.0)
