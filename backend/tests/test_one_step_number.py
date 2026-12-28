"""A person with a servo bench read 3 steps in Checks and 30 in the report, an overshoot of 2.6 % on one screen and 9.11 % on another, a green "follows" over
the seconds its headline accused, an "oscillation" that was its command, and every step half a second early in Events. One loop, one set of numbers
(svcore/reportparts.steps, app/loops.py): random recordings, every place that says a step's numbers compared."""
import os
import re
import sys

import numpy as np
import pandas as pd
import pytest
from study_clock import no_waiting  # noqa: F401

from app.departures import kept
from app.reportparts import _chain_files, expand_all
from app.reportparts_chain import run_chain
from app.reportparts_health import checked
from app.stage_cards import cards
from app.store import Store
from svcore import reportparts as rp
from svcore.autoevents import command_steps

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "recordings"))


def _bench(seed, stuck=None, noise=None):
    """A servo told to step at known times, by random amounts; `stuck` (a, b): it stood still. {t, cmd, pos}, the steps' times"""
    r = np.random.default_rng(seed)
    dt = float(r.choice([0.004, 0.01, 0.02]))
    t = np.arange(0, 120, dt)
    at = np.cumsum(r.uniform(2.0, 6.0, 40))
    at = np.round(at[at < 116] / dt) * dt
    level = np.r_[0.0, r.uniform(5, 40, len(at)) * r.choice([-1, 1], len(at))]
    for k in range(1, len(level)):                                             # each a real step away from the last
        if abs(level[k] - level[k - 1]) < 12:
            level[k] = level[k - 1] + 15
    k_at = np.searchsorted(t, at - dt / 2)
    cmd = level[np.searchsorted(k_at, np.arange(len(t)), "right")]
    w, z = r.uniform(8, 25), r.uniform(0.35, 1.0)
    x, v, out = 0.0, 0.0, np.zeros(len(t))
    for i in range(len(t)):
        if stuck is None or not stuck[0] <= t[i] < stuck[1]:
            for _ in range(5):
                v += dt / 5 * (w * w * (cmd[i] - x) - 2 * z * w * v)
                x += dt / 5 * v
        else:
            v = 0.0
        out[i] = x
    return t, cmd, out + r.normal(0, r.uniform(0.0, 0.15) if noise is None else noise, len(t)), t[k_at]


def _open(tmp_path, frame, name="bench.csv"):
    frame.to_csv(tmp_path / name, index=False, float_format="%.6f")
    s = Store()
    return s, s.open_file(str(tmp_path / name)).id


def _plain(x):
    return re.sub("[\\u2066-\\u2069*]", "", x)


def _said(s, rid):
    """{response: {place: (steps, overshoot)}} of every place that says a loop's steps"""
    out = {}
    put = lambda m, where, over, n=None: out.setdefault(re.sub(r" \[[^\]]*\]$", "", m), {}).update({where: (over, n)})      # noqa: E731
    for f in checked(s, rid)["findings"]:
        if f["code"].startswith("step"):
            put(f["vals"]["meas"], "Checks", "%.3g %%" % f["vals"]["os"], f["vals"]["n"])
    md = _plain(expand_all(s, "⟦0⟧", [{"kind": "part", "part": "tracking", "arg": "", "opts": [], "runs": [rid]}], "en")[0])
    for ln in md.splitlines():
        c = [x.strip() for x in ln.strip("| ").split(" | ")]
        if ln.startswith("|") and len(c) >= 10 and c[7].isdigit():
            put(c[1], "report", c[8].replace(" (its noise)", ""), int(c[7]))
    if _chain_files(s, [rid]):
        ch = run_chain(s, rid, None, "en")
        names = {e["ids"][-1].split("/", 1)[1]: e for st in ch["stages"].values() for e in st["elements"] if len(e.get("ids") or []) == 2}
        for stage, card in cards(s, rid, ch, kept(s, rid), "en").items():
            if "Overshoot" in card["cols"]:
                for row in card["rows"]:
                    m = row["ids"][-1].split("/", 1)[1]
                    put(m, "the stage's page", row["cells"][card["cols"].index("Overshoot")].replace(" (its noise)", ""), names[m]["numbers"]["steps"])
    return out


def _agree(said):
    n = 0
    for m, places in said.items():
        places = {k: v for k, v in places.items() if v[0] != "—"}
        assert len({v[0] for v in places.values()}) <= 1 and len({v[1] for v in places.values()}) <= 1, (m, places)
        n += len(places) > 1
    return n


@pytest.mark.parametrize("seed", range(8))
def test_a_bench_every_place_says_the_same_steps(tmp_path, seed):
    t, cmd, pos, at = _bench(seed)
    s, rid = _open(tmp_path, pd.DataFrame({"Time": t, "Arm_Command_deg": cmd, "Arm_Response_deg": pos}))
    said = _said(s, rid)
    assert _agree(said) == 1
    assert {v[1] for v in said["Arm_Response_deg"].values()} == {len(at)}                        # every one that was planted
    ev, _ = command_steps(t, cmd)
    big = np.abs(np.diff(cmd)) > 0.25 * np.ptp(cmd)
    assert [e["t"] for e in ev] == pytest.approx((t[1:][big]).tolist(), abs=1e-6)                 # Events: where the plot shows it


@pytest.mark.parametrize("k", [3, 11, 21, 36])
def test_a_flight_every_place_says_the_same_steps(tmp_path, k):
    import variants
    df = (variants.healthy(k)[1] if k % 2 else variants.faulty(k)[3]).iloc[::2]
    s, rid = _open(tmp_path, df)
    said = _said(s, rid)
    _agree(said)
    assert said


def test_a_loop_that_stood_still_is_not_called_fine_there(tmp_path):
    t, cmd, pos, at = _bench(5, noise=0.05)
    a = float(at[14])
    t, cmd, pos, at = _bench(5, (a - 0.02, a + 3.3), 0.05)
    s, rid = _open(tmp_path, pd.DataFrame({"Time": t, "Arm_Command_deg": cmd, "Arm_Response_deg": pos}))
    items = kept(s, rid)["items"]
    assert items and items[0]["signals"][-1] == "Arm_Response_deg"
    fs = [f for f in checked(s, rid)["findings"] if f["signals"][:1] == ["Arm_Response_deg"]]
    assert fs and all(f["level"] != "ok" for f in fs)
    x = next(f for f in fs if f["code"] == "tracking" and "from" in f["vals"])
    assert float(x["vals"]["from"]) == pytest.approx(items[0]["t0"], abs=0.1) and float(x["vals"]["to"]) == pytest.approx(items[0]["t1"], abs=0.1)
    md = _plain(expand_all(s, "⟦0⟧", [{"kind": "part", "part": "health", "arg": "", "opts": [], "runs": [rid]}], "en")[0])
    assert "0 problems" not in md and "1 finding" in md and "except from" in md


def test_a_loop_told_to_swing_does_not_oscillate(tmp_path):
    from svcore import autocheck
    r = np.random.default_rng(2)
    t = np.arange(0, 120, 0.01)
    for cmd in (20 * np.sign(np.sin(2 * np.pi * 0.125 * t)), 20 * np.sin(2 * np.pi * 0.3 * t)):
        pos = np.zeros(len(t))
        for i in range(1, len(t)):
            pos[i] = pos[i - 1] + 0.01 * 6 * (cmd[i - 1] - pos[i - 1])
        pos += r.normal(0, 0.05, len(t))
        s, rid = _open(tmp_path, pd.DataFrame({"Time": t, "Arm_Command_deg": cmd, "Arm_Response_deg": pos, "Free": 3 * np.sin(2 * np.pi * 0.7 * t) + r.normal(0, 0.1, len(t))}))
        got = [f["signals"] for f in checked(s, rid)["findings"] if f["code"] == "oscillation"]
        assert ["Arm_Response_deg"] not in got and ["Free"] in got
    # a swing of its own on top of a command that does not swing so is one
    own = autocheck.scan(s.get(rid).run)
    assert own


def test_the_largest_error_is_the_commands_own_step():
    t = np.arange(0, 20, 0.01)
    cmd = np.where(t >= 10, 40.0, 0.0)
    pos = 40 * (1 - np.exp(-np.clip(t - 10, 0, None) / 0.2))
    r = rp.tracking((t, cmd), (t, pos), "Arm")
    assert r["maxIsStep"] and r["steps"] == 1 and r["overshoot"] == pytest.approx(0, abs=1e-6)
    pos[(t > 14) & (t < 15)] -= 60
    assert not rp.tracking((t, cmd), (t, pos), "Arm")["maxIsStep"]


def test_a_log_message_belongs_to_what_it_came_with():
    s = Store()
    rid = s.open_file(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "copter_flight.bin")).id
    f = next(f for f in checked(s, rid)["findings"] if f["code"] == "logWarnings")
    assert not f.get("calm") and kept(s, rid)["items"][0]["t0"] <= f["spans"][0][0] <= kept(s, rid)["items"][0]["t1"] + 5


def test_a_height_loop_in_a_mode_that_holds_the_speed(tmp_path):
    """TECS: with a speed weight of 2 the height is left - what it did then is no step of its loop, on the stage's page and in Checks alike."""
    t = np.arange(0, 200, 0.05)
    held = t >= 100                                                              # SPD: pitch holds the speed
    cmd = 100.0 + 20 * (t >= 20) - 20 * (t >= 60) + 20 * (t >= 120) - 20 * (t >= 160)
    alt = np.zeros(len(t))
    x, v = 100.0, 0.0
    for i in range(len(t)):
        z = 0.12 if held[i] else 0.8
        v += 0.05 * (0.8 ** 2 * (cmd[i] - x) - 2 * z * 0.8 * v)
        x += 0.05 * v
        alt[i] = x
    roll = 10 * np.sign(np.sin(t / 6))
    df = pd.DataFrame({"Time": t, "mode": np.where(held, "SPD", "ALT"), "gdn.alt_cmd": cmd, "gdn.alt": alt, "gdn.spd_weight": np.where(held, 2.0, 0.0),
                       "ctrl.roll_cmd": roll, "ctrl.roll": np.convolve(roll, np.ones(9) / 9, "same"), "act.aileron_cmd": roll / 2, "act.aileron": np.convolve(roll / 2, np.ones(3) / 3, "same")})
    s, rid = _open(tmp_path, df)
    said = {k: v for k, v in _said(s, rid).items() if k.endswith("alt")}
    assert len(said["gdn.alt"]) == 3, said                                       # Checks, the report, the stage's page
    # (the step at 60 s went on into the other mode: of the four, one is the loop's own to its end)
    assert _agree(said) == 1 and {v[1] for v in said["gdn.alt"].values()} == {1} and float(said["gdn.alt"]["Checks"][0].split()[0]) < 5
