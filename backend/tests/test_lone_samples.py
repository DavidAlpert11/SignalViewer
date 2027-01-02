"""Samples that stand alone (svcore/wild.py): judged with the rest, said beside the gap; what comes again and again is said first. And the loss of the GNSS, by vehicle.
The rule and its limits: docs/dev/reviews/2_0/map_gap_far.md, stage 3."""
import time

import numpy as np
import pytest

from app import gap_seen, run_nav
from app.departures import departures
from app.reportparts import detect_objects
from app.store import Store
from svcore import reference as rf
from svcore.wild import repeats, wild_places

M = 111_194.93
COS = np.cos(np.radians(32))


def _flight(hz, long=300.0, size=3.0):
    t = np.arange(0, long, 1 / hz)
    return t, 300 * np.sin(t / 20), 300 * np.cos(t / 20), size * np.exp(-((t - 200) / 15) ** 2)


def _open(tmp_path, t, **tracks):
    """`tracks`: {name, __ for a dot: (m north, m east)}"""
    c = {"Time": t}
    for k, (n, e) in tracks.items():
        k = k.replace("__", ".")
        c[k + ".lat [deg]"], c[k + ".lon [deg]"] = 32 + np.asarray(n) / M, 35 + np.asarray(e) / M / COS
    p = tmp_path / "s.csv"
    np.savetxt(p, np.c_[tuple(c.values())], delimiter=",", header=",".join(c), comments="", fmt="%.9f")
    st = Store()
    st.open_file(str(p))
    return st, list(st.runs)[0]


def _ask(st, rid):
    return [{"id": "o%d" % i, "name": o["name"], "run": rid, "cls": o["cls"], **{k: o["picks"][k]["id"] for k in ("lat", "lon")}} for i, o in enumerate(detect_objects(st, [rid]))]


def _map(st, rid):
    ask = _ask(st, rid)
    name = {o["id"]: o["name"] for o in ask}
    return {name[g["id"]]: g for g in gap_seen.seen(st, ask, ask[0]["id"])}, gap_seen.line(gap_seen.seen(st, ask, ask[0]["id"]), name.get)


def _lost(st, rid):
    ask = _ask(st, rid)
    name = {o["id"]: o["name"] for o in ask}
    return {name[k]: [[round(x) for x in s] for s in v] for k, v in gap_seen.lost(st, ask).items()}


def _with_gps(t, x, y):
    rng = np.random.default_rng(1)
    return x + rng.normal(0, 1, len(t)), y + rng.normal(0, 1, len(t))


def test_a_simulations_turns_cost_no_loop():
    """30 m/s, straight legs and turns, no noise: the usual sample is on the line between its neighbours, and every one of a turn is off it (3.6 s before, for 200,000)."""
    t = np.linspace(0, 3600, 200_000)
    way = np.cumsum(np.where(t % 100 < 60, 0, np.radians(180) / 40)) * t[1]
    tr = [t, 32 + np.cumsum(30 * np.cos(way)) * t[1] / M, 35 + np.cumsum(30 * np.sin(way)) * t[1] / M / COS]
    t0 = time.perf_counter()
    assert not wild_places(tr).any()
    assert time.perf_counter() - t0 < 0.8
    tr[1][150_000] += 5 / M
    assert np.flatnonzero(wild_places(tr)).tolist() == [150_000]


def test_what_a_person_chose_is_no_truth_to_the_map_either(tmp_path, monkeypatch):
    t, x, y, g = _flight(10, size=6)
    rng = np.random.default_rng(3)
    gps = 300 * np.sin((t - 0.4) / 20) + rng.normal(0, 1.5, len(t)), 300 * np.cos((t - 0.4) / 20) + rng.normal(0, 1.5, len(t))
    st, rid = _open(tmp_path, t, truth=(x, y), nav=(x + g, y), gps=gps)
    monkeypatch.setattr(run_nav, "reference_of", lambda *_a: "gps")
    n = run_nav.navigation(st, rid)["nav"][0]
    m = _map(st, rid)[0]["nav"]
    assert (m["d"], m["t"], m["scatter"]) == (n["max"], n["t"], n["scatter"]) and n["scatter"]
    assert [rf.kind_of(*q) for q in (("truth", True), ("receiver", True), ("receiver",), ("navigation", True), ("other", True))] == ["truth", "chosen", "gnss", "chosen", "chosen"]


def test_an_own_limit_reads_every_sample(tmp_path, monkeypatch):
    t, x, y, g = _flight(1)
    g[100:102] += 80
    st, rid = _open(tmp_path, t, truth=(x, y), nav=(x + g, y), gps=_with_gps(t, x, y))
    n = run_nav.navigation(st, rid)["nav"][0]
    assert not n["beyond"] and n["max"] == pytest.approx(3, abs=0.1) and [(f["n"], round(f["d"])) for f in n["far"]] == [(2, 79)]
    monkeypatch.setattr(run_nav, "own_limit", lambda *_a, **_k: 20.0)
    a = run_nav.navigation(st, rid)
    n = a["nav"][0]
    assert n["beyond"] and n["max"] == pytest.approx(79.8, abs=0.1) and n["far"] == [] and "off by up to 79.8 m" in a["said"]["head"] and "20 m" in a["said"]["lead"]
    assert any("79.8" in q["head"] for q in departures(st, rid)["items"])
    m = _map(st, rid)[0]["nav"]
    assert (m["d"], m["t"], m["far"]) == (n["max"], n["t"], [])


def test_a_doubt_that_lasts_is_not_said_with_the_lone_sample_in_it(tmp_path):
    t, x, y, g = _flight(10, size=40)
    g[2000] += 900
    st, rid = _open(tmp_path, t, truth=(x, y), nav=(x + g, y), gps=_with_gps(t, x, y))
    n = run_nav.navigation(st, rid)["nav"][0]
    assert n["beyond"] and n["max"] == pytest.approx(40, abs=0.2) and [round(f["d"]) for f in n["far"]] == [898] and n["judge"]["maxIn"] > 900


def test_a_solution_that_runs_away_at_the_end_has_run_away(tmp_path):
    t, x, y, _g = _flight(1)
    st, rid = _open(tmp_path, t, truth=(x, y), nav=(x + 2 * np.sin(t / 30) + 300 * np.exp((t - t[-1]) / 0.6), y))
    n = run_nav.navigation(st, rid)["nav"][0]
    assert n["max"] == pytest.approx(298, abs=1) and n["t"] == t[-1] and not n["far"]


def test_both_went_there_and_back():
    """A hop that is in both tracks did not part them: nothing is said of it."""
    t, x, y, _g = _flight(1)
    x = 0.01 * np.sin(t)
    x[150:152] = 40
    tr = [t, 32 + x / M, 35 + 0 * t]
    n = rf.compare({"obj": {"name": "a"}, "track": tr, "kind": "truth"}, [({"name": "b"}, [v.copy() for v in tr])])["nav"][0]
    assert n["max"] == 0 and n["far"] == []


def test_a_wild_sample_of_a_fast_reference_is_said_to_a_slow_solution():
    """The solution has no sample at that moment: the distance hardly reads it, and it is left out of the reference - so it is said."""
    (t, x, y, g), (s, u, v, h) = _flight(27, size=40), _flight(7, size=40)
    a = [t, 32 + x / M, 35 + y / M]
    a[1][2703] += 2000 / M
    n = rf.compare({"obj": {"name": "a"}, "track": a, "kind": "truth"}, [({"name": "b"}, [s, 32 + (u + h) / M, 35 + v / M])])["nav"][0]
    assert n["max"] == pytest.approx(40, abs=0.3) and [(f["of"], f["t"]) for f in n["far"]] == [("a", t[2703])]


def test_what_is_in_doubt_leads_whatever_is_larger(tmp_path, monkeypatch):
    """By the cleaned number alone the one in doubt lost the line to one with a bad first sample."""
    t, x, y, g = _flight(5, size=30)
    nav, ekf = g.copy(), 0 * g + 0.5
    nav[500] += 900
    ekf[0] += 200
    monkeypatch.setattr(run_nav, "own_limit", lambda *_a, **_k: 10.0)
    st, rid = _open(tmp_path, t, truth=(x, y), nav=(x + nav, y), ekf=(x + ekf, y))
    a = run_nav.navigation(st, rid)
    assert [n["name"] for n in a["nav"]] == ["nav", "ekf"] and a["said"]["leads"] and "nav\u2069 was off by up to 29.9 m" in a["said"]["short"]
    two = {"wing__truth": (x + 2000, y), "wing__nav": (x + 2000 + nav, y), "lead__truth": (x, y), "lead__nav": (x + ekf, y)}         # (each against its own)
    a = run_nav.navigation(*_open(tmp_path, t, **{k: two[k] for k in sorted(two)}))
    assert [n["name"] for n in a["nav"]] == ["wing.nav", "lead.nav"] and a["said"]["leads"]


@pytest.mark.parametrize("truth, hold", [(True, 1), (False, 1), (False, 5)])
def test_an_end_alone_does_not_hide_what_lasts(tmp_path, truth, hold):
    t, x, y, g = _flight(5, size=12)
    gx, gy = _with_gps(t, x, y)
    k = np.arange(len(t)) // hold * hold
    gx, gy = gx[k], gy[k]
    nav = x + g
    (nav if truth else gx)[:hold] += 2000
    st, rid = _open(tmp_path, t, nav=(nav, y), **({"truth": (x, y)} if truth else {"gps": (gx, gy)}))
    a = run_nav.navigation(st, rid)
    n = a["nav"][0]
    assert n["max"] == pytest.approx(1994, abs=5) and n["t"] < 1 and n["then"]["side"] == "first" and n["then"]["d"] == pytest.approx(12, abs=3) and n["then"]["t"] == pytest.approx(200, abs=12)
    assert "at 0 s. After it up to 1" in a["said"]["head"] and "אחריו" in run_nav.navigation(st, rid, "he")["said"]["head"]
    assert "km" in _map(st, rid)[1] and "at 0 s; after it 1" in _map(st, rid)[1]


def test_a_drift_to_the_end_is_no_end_alone():
    t, x, y, _g = _flight(1)
    n = rf.compare({"obj": {"name": "a"}, "track": [t, 32 + x / M, 35 + y / M], "kind": "truth"}, [({"name": "b"}, [t, 32 + (x + 0.001 * t ** 2) / M, 35 + y / M])])["nav"][0]
    assert n["t"] == t[-1] and n["then"] is None


def test_both_hopped_by_unlike_sizes():
    """Said once, and by no more than they were apart then."""
    t, x, y, g = _flight(5, size=12)
    a, b = x.copy(), x + g
    a[700] += 500
    b[700] += 100
    n = rf.compare({"obj": {"name": "a"}, "track": [t, 32 + a / M, 35 + y / M], "kind": "truth"}, [({"name": "b"}, [t, 32 + b / M, 35 + y / M])])["nav"][0]
    assert [(f["of"], round(f["d"])) for f in n["far"]] == [("a", pytest.approx(399, abs=2))]


def test_what_comes_again_and_again_is_said_first(tmp_path):
    t, x, y, _g = _flight(1)
    g = np.sin(t / 40)
    g[20:290:10] += 60
    st, rid = _open(tmp_path, t, truth=(x, y), nav=(x + g, y))
    a = run_nav.navigation(st, rid)
    n = a["nav"][0]
    assert n["often"] == "nav" and len(n["far"]) == 27 and n["max"] == pytest.approx(1, abs=0.05)
    plain = lambda s: s.replace("\u2068", "").replace("\u2069", "")                                      # noqa: E731
    assert plain(a["said"]["head"]).startswith("27 samples of nav stand alone, up to 60.2 m off, at ") and ". Between them nav stayed within 1 m of truth" in plain(a["said"]["head"])
    assert "ביניהן" in run_nav.navigation(st, rid, "he")["said"]["head"]
    m, said = _map(st, rid)
    assert plain(said).startswith("27 samples of nav stand alone, up to 60.2 m off, at ") and "; between them nav 1 m sideways from truth, at " in plain(said)
    assert m["nav"]["go"] == n["far"][0]["t"]
    g[:] = np.sin(t / 40)
    g[[50, 200]] += 60                                   # (two are what chance gives)
    n = run_nav.navigation(*_open(tmp_path, t, truth=(x, y), nav=(x + g, y)))["nav"][0]
    assert n["often"] is None and len(n["far"]) == 2


def test_more_than_chance():
    assert [repeats(n, s) for n, s in ((2, 60), (3, 60), (3, 300), (4, 300), (3, 3600), (12, 3600), (13, 3600), (27, 1e9), (5, 0))] == [False, True, False, True, False, False, True, False, True]


def test_solutions_with_nothing_to_compare_them_with(tmp_path):
    """One lone sample took them apart: it stands out, as it is; the number is what lasts."""
    t, x, y, _g = _flight(5)
    g = 0.2 * np.sin(t / 9)
    g[700] += 900
    st, rid = _open(tmp_path, t, ins=(x, y), ekf=(x + g, y))
    a = run_nav.navigation(st, rid)
    assert a["together"]["stands"] and a["together"]["alone"] and a["together"]["max"] < 1 and "One sample of" in a["said"]["short"] and "within" in a["said"]["lead"]
    assert any("stands alone" in q["head"] for q in departures(st, rid)["items"])


def _gone(v, k):
    return np.where(k, np.nan, v)


def test_a_loss_is_of_its_own_vehicle(tmp_path):
    t, x, y, g = _flight(10)
    hole = (t > 100) & (t < 140)
    lead = {"lead__truth": (x, y), "lead__nav": (x + g, y), "lead__gps": (_gone(x, hole), _gone(y, hole))}
    wing = {"wing__truth": (x + 2000, y), "wing__nav": (x + 2000 + g, y)}
    assert _lost(*_open(tmp_path, t, **lead, **wing, wing__gps=(x + 2000, y))) == {"lead.nav": [[100, 140]]}
    st, rid = _open(tmp_path, t, **lead, **wing)
    assert _lost(st, rid) == {"lead.nav": [[100, 140]]}
    a = run_nav.navigation(st, rid)                      # (and what it is judged by)
    assert {n["name"]: len(n["judge"]["lost"]) for n in a["nav"]} == {"lead.nav": 1, "wing.nav": 0}
    del lead["lead__truth"], wing["wing__truth"]
    assert _lost(*_open(tmp_path, t, **lead, **wing)) == {"lead.nav": [[100, 140]]}
    assert _lost(*_open(tmp_path, t, **lead, **wing, wing__gps=(x + 2000, y))) == {"lead.nav": [[100, 140]]}
    # one vehicle, a second receiver went on; and a solution that drifted far is still of the one vehicle
    assert _lost(*_open(tmp_path, t, truth=(x, y), nav=(x, y), gps=lead["lead__gps"], gps2=(x, y))) == {}
    assert _lost(*_open(tmp_path, t, ins=(x + 10 * t, y), gps=lead["lead__gps"])) == {"ins": [[100, 140]]}


def test_a_receiver_that_goes_on_slower_lost_nothing(tmp_path):
    t, x, y, _g = _flight(10)
    slow = (t > 150) & (np.arange(len(t)) % 20 != 0)
    assert _lost(*_open(tmp_path, t, nav=(x, y), gps=(_gone(x, slow), _gone(y, slow)))) == {}
    slow |= (t > 210) & (t < 230)
    assert _lost(*_open(tmp_path, t, nav=(x, y), gps=(_gone(x, slow), _gone(y, slow)))) == {"nav": [[210, 230]]}


@pytest.mark.parametrize("slow, last", [(1.0, False), (0.02, False), (1.0, True)])
def test_one_that_comes_in_from_far_off_over_some_seconds_is_no_bad_end(slow, last):
    """*After it up to 6 m* was said of a navigation that was still 260 m off a moment later: two places of a slow truth are two seconds of it."""
    a, b = np.arange(0, 200, slow), np.arange(0, 200, 0.02)

    def track(t, e=0.0):
        x, y = 300 * np.sin(t / 20) + e, 300 * np.cos(t / 20)
        return [t, 32 + x / 111_320, 35 + y / 111_320 / np.cos(np.radians(32))]
    off = 400 * np.exp(-((b[-1] - b) if last else b) / 1.0) + 5 * np.sin(b / 30)
    n = rf.compare({"obj": {"name": "T"}, "track": track(a), "kind": "truth", "why": None}, [({"name": "N"}, track(b, off))])["nav"][0]
    assert n["max"] > 100 and n["then"] is None          # (a slow truth ends a second before it: 151 m is the most that is seen)
