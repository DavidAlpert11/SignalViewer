"""GEN 8 (owner, 2026-12-25): each stage's one answer and the small table that proves it (app/stage_cards.py), the same on the page
and in the report's part of the stage; and three rules the variants asked for: a course command that stood still while its aim
turned, a loop that stands off its command for most of the recording, one motor that left the others at the very end."""
import os
import re
import sys

import numpy as np
import pytest

from app.departures import front
from app.reportparts import expand_all
from app.reportparts_chain import run_chain
from app.store import Store
from svcore.loop_usual import judge, stood_off
from svcore.stopped import held, odd_one

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "recordings"))
import variants  # noqa: E402

plain = lambda s: re.sub("[\u2066-\u2069]|\\*\\*", "", str(s))                            # noqa: E731


def _of(tmp_path_factory, name, df):
    p = tmp_path_factory.mktemp("cards") / name
    df.iloc[::2].to_csv(p, index=False, float_format="%.6f")
    s = Store()
    return s, s.open_file(str(p)).id


@pytest.fixture(scope="module")
def healthy(tmp_path_factory):
    s, rid = _of(tmp_path_factory, "ok.csv", variants.healthy(0)[1])
    return s, rid, run_chain(s, rid, None, "en")


@pytest.fixture(scope="module")
def stuck(tmp_path_factory):
    _f, t0, t1, df, _w = variants.faulty(15)                                               # the course command stops being worked out
    s, rid = _of(tmp_path_factory, "course.csv", df)
    return s, rid, run_chain(s, rid, None, "en"), t0, t1


def test_guidance_has_a_row_per_aim_and_control_a_row_per_loop(healthy):
    s, rid, c = healthy
    f = front(s, rid, "en", c)["cards"]
    legs = next(e for e in c["stages"]["guidance"]["elements"] if e["kind"] == "path")["numbers"]["legs"]
    g = f["guidance"]
    assert g["cols"] == ["To", "Nearest", "At (s)", "Reached"] and len(g["rows"]) == len(legs)
    assert [r["cells"][3] for r in g["rows"]] == ["yes" if x["reached"] else "not before the recording ended" for x in legs]
    assert "reached" in g["ok"] and not any(r["off"] for r in g["rows"])
    k = f["control"]
    assert k["cols"] == ["Loop", "Delay", "Overshoot", "Steady error", "At its limit"] and {plain(r["cells"][0]) for r in k["rows"]} == {"control.roll", "control.pitch", "control.p", "control.q"}
    assert k["ok"] == "Every loop followed its command (4)." and not any("usual" in r["cells"][3] for r in k["rows"])
    assert f["sixdof"]["ok"] == "The physics model holds together: no jumps, nothing out of bounds, its speed fits its position." and f["sensors"]["ok"] and not f["sensors"]["rows"]
    assert all(len(r["cells"]) == len(x["cols"]) for x in f.values() for r in x["rows"])


def test_the_report_opens_each_stage_with_the_same_words(healthy):
    s, rid, c = healthy
    f = front(s, rid, "en", c)["cards"]
    for stage in ("guidance", "control", "actuators", "sixdof"):
        md = plain(expand_all(s, "⟦0⟧", [{"kind": "part", "part": "chain", "arg": stage, "opts": [], "runs": [rid]}], "en")[0])
        top, rest = md.split("### Every check of this stage")
        assert plain(f[stage]["ok"]) in top and len(rest) > 50, (stage, top)
        for r in f[stage]["rows"]:
            assert all(plain(x) in top for x in r["cells"]), (stage, r["cells"])
    he = front(s, rid, "he", run_chain(s, rid, None, "he"))["cards"]
    assert he["control"]["cols"][0] == "חוג" and he["control"]["ok"].startswith("כל חוג")


def test_a_course_command_that_stood_still_is_named_with_what_went_on(stuck):
    s, rid, c, t0, t1 = stuck
    f = front(s, rid, "en", c)
    q = f["list"]["items"][0]
    assert q["kind"] == "held" and "course_cmd stood still" in plain(q["text"]) and "the way to the waypoint turned by" in q["text"], q
    assert abs(q["t0"] - t0) < 0.5 and abs(q["t1"] - t1) < 0.5 and q["stage"] == "guidance"


def test_held_is_only_a_command_worked_out_anew_all_the_time():
    t = np.arange(0, 120, 0.05)
    r = np.random.default_rng(3)
    aim = 40 + 20 * np.sin(t / 15) + r.normal(0, 0.02, len(t))
    c = aim.copy()
    assert held(t, c, aim) is None
    c[1000:1300] = c[1000]
    got = held(t, c, aim)
    assert got and abs(got["t0"] - 50.0) < 0.1 and abs(got["t1"] - 65.0) < 0.2
    assert held(t, np.round(aim / 10) * 10, aim) is None                                   # a command of a few levels
    legs = np.repeat([10.0, 50.0, 90.0], len(t) // 3)
    assert held(t, np.r_[legs, legs[-1:].repeat(len(t) - len(legs))], aim) is None           # set by leg
    still = aim.copy()
    still[1000:1300], still_aim = still[1000], aim.copy()
    still_aim[1000:1300] = aim[1000]
    assert held(t, still, still_aim) is None                                                # its aim stood as well


def _loop(bias_from=None, bias=0.0, seed=0):
    r = np.random.default_rng(seed)
    t = np.arange(0, 200, 0.05)
    c = np.zeros(len(t))
    for a in np.arange(10, 200, 18):
        c[(t >= a) & (t < a + 7)] = r.uniform(10, 30) * r.choice([-1, 1])
    y = np.zeros(len(t))
    for i in range(1, len(t)):
        y[i] = y[i - 1] + 0.05 / 0.4 * (c[i - 1] - y[i - 1])
    y += r.normal(0, 0.1, len(t))
    if bias_from is not None:
        y[t >= bias_from] += bias
    return t, c, y


@pytest.mark.parametrize("at", [40, 75, 120])
def test_a_loop_that_stands_off_for_most_of_the_recording(at):
    t, c, y = _loop(at, 5.0)
    eps = judge(t, c, y, None)["episodes"]
    assert eps and abs(eps[0]["t0"] - at) < 6 and sum(q["t1"] - q["t0"] for q in eps) > 0.8 * (200 - at), eps


def test_a_healthy_loop_does_not_stand_off():
    for k in range(12):
        t, c, y = _loop(seed=k)
        assert stood_off(y - c) is None and not judge(t, c, y, None)["episodes"]


def test_one_motor_that_left_the_others_just_before_the_numbers_stop():
    t = np.arange(0, 130, 0.05)
    r = np.random.default_rng(1)
    base = 0.5 + 0.02 * np.sin(t / 3)
    Y = np.array([base + r.normal(0, 0.002, len(t)) for _ in range(4)])
    Y[2, t > 60] += 0.2
    Y[:, t > 67] = np.nan
    got = odd_one(t, Y)
    assert got and got["k"] == 2 and abs(got["t0"] - 60) < 2.5, got
    Y[2] = base + r.normal(0, 0.002, len(t))
    Y[:, t > 67] = np.nan
    assert odd_one(t, Y) is None


def test_the_navigations_answer_is_how_far_it_was_and_a_sound_one_has_no_doubt(healthy, tmp_path_factory):
    s, rid, c = healthy
    nav = next(e for e in c["stages"]["navigation"]["elements"] if not e.get("kind"))
    assert nav["status"] == "ok", nav["text"]                  # sound against the truth: the app's own IMU + GPS track, farther off, is no doubt of it
    _f, t0, t1, df, _w = variants.faulty(6)                    # the GNSS is lost for a while
    s, rid = _of(tmp_path_factory, "lost.csv", df)
    f = front(s, rid, "en", run_chain(s, rid, None, "en"))
    assert re.match(r"nav stayed within [\d.]+ m of phys horizontally", plain((f["stages"].get("navigation") or {}).get("short") or f["cards"]["navigation"]["ok"]))
