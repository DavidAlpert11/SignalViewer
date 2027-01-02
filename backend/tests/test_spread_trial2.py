"""The recordings of the second trial (tools/spread_trial2): the same on every run, and the truth of a twin run says what
can be worked out by hand - a command changes in the sample of its step, what follows it through a lag one sample later."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "spread_trial2"))

import gen_battery  # noqa: E402
import gen_press  # noqa: E402
import trial_core  # noqa: E402
import trial_new  # noqa: E402


def _made(tmp_path, name, rec):
    groups, truth, _twins = trial_core.make(rec)
    path = tmp_path / f"{name}.csv"
    trial_core.write_csv(str(path), groups)
    return path.read_bytes(), truth


@pytest.mark.parametrize("name", ["press_1", "battery_1"])
def test_the_same_twice(tmp_path, name):
    def rec():
        return next(r for r in trial_new.recipes() if r.name == name)
    assert _made(tmp_path, "a", rec()) == _made(tmp_path, "b", rec())


@pytest.mark.parametrize("module, at, amp, command, follower, later", [
    # the press: the command's recorder ticks every 10 ms; the spool, recorded every 2 ms, has moved 2 ms after it
    (gen_press, 2.0, 0.04, "ctrl.pos_cmd [mm]", "valve.spool", 0.002),
    # the battery: the current is held to the demand through a lag, so it leaves in its next sample (20 ms)
    (gen_battery, 3.0, 60.0, "load.demand [A]", "pack.current [A]", 0.02),
])
def test_truth_by_hand(module, at, amp, command, follower, later):
    step = {"id": "step", "kind": "step", "at": at, "what": "a step", "amp": amp}
    rec = trial_new._recipe(module, "by_hand", 5, 1, 1, [step], at + 2.0)
    _groups, truth, _twins = trial_core.make(rec)
    first = truth["signals"][command]
    assert first["first_t"] == pytest.approx(at)
    assert first["size"] == pytest.approx(amp * (1000 if module is gen_press else 1))
    assert first["noise_std"] == 0.0
    assert truth["signals"][follower]["first_t"] == pytest.approx(at + later)
    assert truth["signals"][follower]["by_event"]["step"]["first_t"] == pytest.approx(at + later)
    assert truth["signals"][follower]["noise_std"] > 0.0
