"""WA-10: what followed what - found when it is there, silent when it is not. Every recording here is made with random places
and sizes; nothing is fitted to an example."""
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.run_gaps import run_gaps  # noqa: E402
from app.run_line import line  # noqa: E402
from app.store import Store  # noqa: E402
from svcore import gaps  # noqa: E402

G = gaps.clock(0, 240)


def _run(r, planted):
    def noise():
        k = int(r.integers(1, 20))
        return np.abs(np.convolve(r.normal(0, 1, G.size + 40), np.ones(k) / k ** .5, "same")[:G.size])

    def bump(e, t, w):
        e += r.uniform(9, 25) * ((G > t) & (G < t + w))
    E = [noise() for _ in range(8)]
    lag = r.uniform(.2, 1.8)
    if planted:
        for t in np.linspace(15, 210, int(r.integers(3, 7))) + r.uniform(-8, 8):
            w = r.uniform(.5, 5)
            bump(E[0], t, w)
            bump(E[1], t + lag, w)
    for e in E[2 if planted else 0:]:
        for t in r.uniform(10, 225, int(r.integers(1, 5))):
            bump(e, t, r.uniform(.5, 5))
    ch = []
    for k, e in enumerate(E):
        level, eps = gaps.episodes(G, e)
        ch.append({"id": str(k), "e": e, "level": level, "episodes": eps, "order": None})
    return [q for q in gaps.links(G, ch) if q["sure"]], lag


def test_a_planted_relation_is_found_the_right_way_round_and_its_delay_measured():
    r, hits = np.random.default_rng(0), 0
    for _ in range(80):
        sure, lag = _run(r, True)
        mine = [q for q in sure if {q["a"], q["b"]} == {"0", "1"}]
        assert all(q["a"] == "0" for q in mine)
        hits += bool(mine) and abs(mine[0]["lag"] - lag) < 0.2
    assert hits >= 68, hits


def test_things_that_happen_by_themselves_are_not_tied():
    r = np.random.default_rng(1)
    assert sum(len(_run(r, False)[0]) for _ in range(150)) <= 1


def _write(tmp_path, times):
    r, t = np.random.default_rng(2), np.arange(0, 200, 0.05)
    cmd = 4 * np.sin(t / 9)
    m3, roll = 1500 + r.normal(0, 8, t.size), cmd + r.normal(0, 0.05, t.size)
    for a in times:
        m3[(t > a) & (t < a + 1.2)] = 2000.0
        roll[(t > a + 0.3) & (t < a + 1.6)] -= 6
    p = tmp_path / "rig.csv"
    np.savetxt(p, np.c_[t, cmd, roll, m3, r.normal(0, 1, t.size)], delimiter=",", header="time,roll_cmd,roll,out3,x", comments="", fmt="%.4f")
    s = Store()
    s.open_file(str(p))
    return s, next(k for k in s.runs if k != "derived")


def test_the_line_over_a_recording_says_what_followed_what_and_never_a_cause(tmp_path):
    s, rid = _write(tmp_path, (40, 90, 150))
    a = line(s, rid)
    head = a["head"].replace("\u2068", "").replace("\u2069", "")
    m = re.match(r"out3 at its limit, and ([\d.]+) s after it roll away from its command - 3 of 3 times", head)
    assert m and abs(float(m.group(1)) - 0.3) <= 0.1, head       # planted 0.3 s later; the samples and the clock are 0.05 s apart
    assert "not proof of a cause" in a["lead"] and "caused" not in a["head"] + a["lead"] and abs(a["t0"] - 40) < 0.2
    assert "3 מתוך 3 פעמים" in line(s, rid, "he")["head"]


def test_once_is_not_a_relation(tmp_path):
    s, rid = _write(tmp_path, (90,))
    g = run_gaps(s, rid)
    assert g["head"] is None and len(g["gaps"]) >= 2          # both gaps are listed - tied they are not


def test_a_commands_own_jump_is_not_a_gap(tmp_path):
    t = np.arange(0, 200, 0.05)
    cmd = np.where((t // 25) % 2 == 0, 0.0, 10.0)
    y = np.zeros(t.size)
    for i in range(1, t.size):
        y[i] = y[i - 1] + 0.1 * (cmd[i] - y[i - 1])
    p = tmp_path / "step.csv"
    np.savetxt(p, np.c_[t, cmd, y + np.random.default_rng(3).normal(0, 0.02, t.size)], delimiter=",", header="time,pitch_cmd,pitch", comments="", fmt="%.4f")
    s = Store()
    s.open_file(str(p))
    assert [c for c in run_gaps(s, next(k for k in s.runs if k != "derived"))["gaps"] if c["kind"] == "loop"] == []


def test_a_glitch_after_a_glitch_does_not_lead_the_line(tmp_path):
    r, t = np.random.default_rng(5), np.arange(0, 200, 0.05)
    a, b = r.normal(0, 0.02, t.size), r.normal(0, 0.02, t.size)
    for x in (30, 70, 120, 170):
        a[(t > x) & (t < x + 0.12)] += 5
        b[(t > x + 0.5) & (t < x + 0.62)] += 5
    p = tmp_path / "two.csv"
    np.savetxt(p, np.c_[t, a, b], delimiter=",", header="time,ax,gx", comments="", fmt="%.4f")
    s = Store()
    s.open_file(str(p))
    g = run_gaps(s, next(k for k in s.runs if k != "derived"))
    assert len(g["links"]) == 1 and g["head"] is None         # kept in the list, not said over the recording
