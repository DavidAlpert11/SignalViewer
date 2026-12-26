"""The order of departures (app/tiers.py, three advisers alike 2026-12-25): by tier, inside a tier by the peak against the
signal's own usual outside the event; the app's line, the line over the map and the report open with the same one."""
import glob
import os
import re
import shutil
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import tiers  # noqa: E402
from app.departures import W, departures, front, text_of  # noqa: E402
from app.run_line import line  # noqa: E402
from app.store import Store  # noqa: E402

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples")
plain = lambda s: re.sub("[\u2066-\u2069]|\\*\\*", "", s or "")                                              # noqa: E731


def _store(path):
    s = Store()
    return s, s.open_file(str(path)).id


def _csv(path, cols):
    path.write_text(",".join(cols) + "\n" + "\n".join(",".join(f"{v:.5f}" for v in row) for row in zip(*cols.values())) + "\n", encoding="utf-8")
    return _store(path)


def _loops(minutes, quiet=0, seed=3):
    """Two loops, one off by 60 times its usual for 3 s, one by 30 for 12 s; samples of a third signal missing; `quiet`
    minutes in which everything goes on as before."""
    r = np.random.default_rng(seed)
    t = np.arange(0, 60 * (minutes + quiet), 0.05)
    n = 60 * minutes * 20
    slow = lambda k: 5 * np.sin(t / 9 + k)                                                                # noqa: E731
    noise = r.normal(0, 0.05, (3, len(t)))
    roll, pitch = slow(0) + noise[0], slow(1) + noise[1]
    roll[2000:2060] += 3.0
    pitch[3000:3240] += 1.5
    temp = 20 + noise[2]
    temp[3500:3900] = np.nan
    assert n > 3900
    return {"time": t, "roll_cmd": slow(0), "roll": roll, "pitch_cmd": slow(1), "pitch": pitch, "temp": temp}


def test_quiet_minutes_do_not_change_the_order(tmp_path):
    short = departures(*_csv(tmp_path / "a.csv", _loops(4)))["items"]
    long = departures(*_csv(tmp_path / "b.csv", _loops(4, quiet=10)))["items"]
    assert [q["id"] for q in short][:2] == ["roll", "pitch"] and short[0]["t1"] - short[0]["t0"] < short[1]["t1"] - short[1]["t0"]       # the peak, not how long
    assert [q["id"] for q in long] == [q["id"] for q in short]
    assert long[0]["weight"] == pytest.approx(short[0]["weight"], rel=0.1)


def _limit(tmp_path, name, off, declared=False, over=(100.0, 130.0)):
    """An aileron at 20 for half a minute; `off`: how far the roll it serves is from its command meanwhile."""
    r = np.random.default_rng(5)
    t = np.arange(0, 300, 0.05)
    on = (t >= over[0]) & (t < over[1])
    cmd = 10 * np.sin(t / 6)
    roll = cmd + r.normal(0, 0.1, len(t)) + np.where(on, off, 0)
    speed = 20 + r.normal(0, 0.05, len(t))
    speed[(t >= 110) & (t < 112)] += 8
    ail = 12 * np.sin(t / 3) + r.normal(0, 0.2, len(t))
    ail[on] = 20.0
    cols = {"time": t, "roll_cmd": cmd, "roll": roll, "speed_cmd": np.full(len(t), 20.0) + 0.5 * np.sin(t / 20), "speed": speed, "servo.aileron": ail}
    if declared:
        cols["servo.aileron_max"] = np.full(len(t), 20.0)
    return _csv(tmp_path / name, cols)


def _made(s, rid, spans):
    from app.departures import _Maker, _moment
    m = _Maker(s, rid, "en")
    m.add("speed", "loop", "speed off", [], "speed off", 5, 110, 112, 111, "", ["speed_cmd", "speed"], stage="control")
    m.add("stand:servo.aileron", "stand", "aileron", [], "aileron at 20", 5, *spans[0], spans[0][0], "20", ["servo.aileron"], stage="actuators", spans=spans)
    return tiers.order(m, m.items, _moment)


def test_a_limit_over_a_higher_departure_is_said_with_it_and_is_its_own_where_its_loop_felt_it(tmp_path):
    quiet = _made(*_limit(tmp_path, "a.csv", 0.0), [(100.0, 130.0)])
    assert [q["id"] for q in quiet] == ["speed"] and [x["id"] for x in quiet[0]["with"]] == ["stand:servo.aileron"]
    said = text_of(quiet[0])
    assert "At the same time: aileron at 20" in said and not re.search("because|caused", said)
    felt = _made(*_limit(tmp_path, "b.csv", 4.0), [(100.0, 130.0)])
    assert sorted(q["id"] for q in felt) == ["speed", "stand:servo.aileron"] and all(q["tier"] == tiers.TRACKING for q in felt)
    away = _made(*_limit(tmp_path, "c.csv", 0.0, over=(200.0, 230.0)), [(200.0, 230.0)])
    assert [(q["id"], q["tier"]) for q in away] == [("speed", 3), ("stand:servo.aileron", 4)]


def test_the_end_of_a_range_only_where_somebody_declared_it(tmp_path):
    from app.departures import _Maker, _declared
    assert not _declared(_Maker(*_limit(tmp_path, "a.csv", 0.0), "en"), "servo.aileron", 20.0)
    s, rid = _limit(tmp_path, "b.csv", 0.0, declared=True)
    assert _declared(_Maker(s, rid, "en"), "servo.aileron", 20.0) and not _declared(_Maker(s, rid, "en"), "servo.aileron", 15.0)
    (tmp_path / "a.checks.json").write_text('{"checks": [{"name": "stop", "signal": "servo.aileron", "lo": -20, "hi": 20}]}', encoding="utf-8")
    assert _declared(_Maker(*_store(tmp_path / "a.csv"), "en"), "servo.aileron", 20.0)
    assert "recorded value" in W["en"]["stand1"] and "end of its range" not in W["en"]["stand1"]


# recordings of different kinds: a mission with a truth, a copter's log, a vehicle's bus, a bench
@pytest.mark.parametrize("path", ["gnc_end_to_end/mission_run.csv", "copter_flight.bin", "can_bus/vehicle.log", "bench/pump_run_08.parquet"])
def test_the_line_the_map_and_the_report_open_with_the_same_departure(path, tmp_path):
    from app.reportparts import _chain_files, expand_all
    from app.reportparts_chain import run_chain
    for x in glob.glob(os.path.join(EX, os.path.dirname(path), "*.dbc")):
        shutil.copy(x, tmp_path)
    s, rid = _store(shutil.copy(os.path.join(EX, path), tmp_path))      # (alone: a checks file beside it has the first word of the report)
    items = departures(s, rid)["items"]
    first = items[0]
    assert [q["tier"] for q in items] == sorted(q["tier"] for q in items)
    a = line(s, rid)
    head = plain(first["head"])
    assert plain(a["short"]).startswith(head) and plain(a["head"]).startswith(head), a["head"]
    chain = run_chain(s, rid, None, "en") if _chain_files(s, [rid]) else None
    f = front(s, rid, "en", chain)
    assert plain(f["short"]).startswith(head) and plain(f["lines"][0]).startswith(head)
    text = plain(expand_all(s, "\u27e60\u27e7", [{"kind": "part", "part": "bottomline", "arg": "", "opts": [], "runs": [rid]}], "en")[0])
    assert re.search(r"^1\. (.*)", text, re.M)[1].startswith(head), text[:800]
    if a.get("nav") and not a["nav"]["said"]["checked"]:         # nothing to compare it with: also the short line says so
        assert "not checked" in a["short"] and "not checked" in f["short"]
    else:
        assert "not checked" not in a["short"]


def test_the_fall_and_the_means_per_mode_are_for_who_asks():
    """Out of the automatic report; the parts - and so every report saved with them - still say them."""
    from app.reportparts import expand_all
    s, rid = _store(os.path.join(EX, "gnc_end_to_end", "mission_run.csv"))
    part = lambda name, arg="", opts=(): plain(expand_all(s, "\u27e60\u27e7", [{"kind": "part", "part": name, "arg": arg, "opts": list(opts), "runs": [rid]}], "en")[0])         # noqa: E731
    asked, auto = part("states"), part("states", "", ["times"])
    assert "mean of each signal" in asked.lower() or len(asked) > len(auto) + 300
    assert auto and auto.splitlines()[0] == asked.splitlines()[0]
    assert "ballistic" in part("chain", "table") and "ballistic" not in part("chain", "table", ["recorded"])


def test_the_reports_scene_opens_on_the_whole_run_with_the_first_departure_marked():
    from app.reportparts import expand_all
    s, rid = _store(os.path.join(EX, "gnc_end_to_end", "mission_run.csv"))
    items = [{"kind": "part", "part": "trajectory", "arg": "", "opts": ["3d"], "runs": [rid]}]
    expand_all(s, "\u27e60\u27e7", items, "en")
    sp = next(q for it in items if it["kind"] == "plots" for q in it["plots"] if q.get("mode") == "3d")
    assert sp["scene"]["brief"]["t"] == pytest.approx(139.9, abs=0.1) and "waypoint 3" in sp["scene"]["brief"]["what"] and "follow" not in sp["scene"]
    assert [p["num"] for p in sp["geo"]["places"] if p.get("num")].count(1) == 1
    from app.scene3d import build_html, scene_data
    page = build_html(scene_data(s, sp), "light", "en", b"x")
    assert '"brief":{"t":139.' in page and '"num":1' in page and "Zoom to: {what}" in page


@pytest.mark.parametrize("path,colour", [("gnc_end_to_end/mission_run.csv", "#d64545"), ("copter_flight.bin", "#c77700")])
def test_the_apps_map_and_the_reports_scene_mark_one_place(path, colour):
    from app.reportparts import expand_all
    s, rid = _store(os.path.join(EX, path))
    m = line(s, rid)["mark"]
    assert m["n"] == 1 and m["color"] == colour and front(s, rid)["mark"] == m
    items = [{"kind": "part", "part": "trajectory", "arg": "", "opts": ["3d"], "runs": [rid]}]
    expand_all(s, "\u27e60\u27e7", items, "en")
    q = next(q for it in items if it["kind"] == "plots" for sp in it["plots"] for q in sp["geo"]["places"] if q.get("num") == 1)
    assert (q["lat"], q["lon"], q["color"]) == (pytest.approx(m["lat"], abs=1e-7), pytest.approx(m["lon"], abs=1e-7), m["color"])
