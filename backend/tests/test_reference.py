"""What a run's navigation is compared with (svcore/reference.py): the truth - else a precise GNSS that rode along - else the
vehicle's own GNSS - else nothing, and then it is said. A receiver's own noise is never said to be the navigation's error."""
import json
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import run_nav  # noqa: E402
from app.reportparts_chain import run_chain  # noqa: E402
from app.run_line import line  # noqa: E402
from app.store import Store  # noqa: E402
from svcore import objects, reference as rf  # noqa: E402

T = np.arange(0, 200, 0.1)
M = 1 / 111194.9
COS = np.cos(np.radians(32.0))
plain = lambda s: s.replace("\u2068", "").replace("\u2069", "")          # noqa: E731


def way(t):
    return 15 * t, 400 * np.sin(t / 40)


def pos(name, north, east, sep="."):
    return {f"{name}{sep}lat": 32 + north * M, f"{name}{sep}lon": 35 + east * M / COS, f"{name}{sep}alt": np.full(len(T), 100.0)}


def gps(r, name="gps", sigma=1.5, late=0.2, every=5):
    """a receiver: fixes twice a second held between them, late, noisy"""
    n, e = way(T - late)
    k = (np.arange(len(T)) // every) * every
    return pos(name, (n + r.normal(0, sigma, len(T)))[k], (e + r.normal(0, sigma, len(T)))[k])


def nav(name, away=0.0, sep="."):
    n, e = way(T)
    return pos(name, n + away + 0.3 * np.sin(T / 7), e, sep)


def drift(most, since=80.0):
    return np.where(T > since, (T - since) / (T[-1] - since) * most, 0.0)


def store_of(tmp_path, cols, name="run.csv"):
    p = tmp_path / name
    cols = {"time": T, **cols}
    p.write_text(",".join(cols) + "\n" + "\n".join(",".join("%.8f" % v for v in row) for row in zip(*cols.values())) + "\n", encoding="utf-8")
    s = Store()
    s.open_file(str(p))
    return s, next(k for k in s.runs if k != "derived")


def said(s, rid, lang="en"):
    return {k: plain(v) if isinstance(v, str) else v for k, v in run_nav.navigation(s, rid, lang)["said"].items()}


def test_the_order_truth_then_the_precise_receiver_then_the_gnss_then_nothing(tmp_path):
    r = np.random.default_rng(0)
    away = np.where((T > 100) & (T < 115), 30.0, 0.0)
    truth, own, fine, ins = pos("6dof", *way(T)), gps(r), gps(r, "rtk", 0.02, 0.0, 1), nav("ins", away)
    for cols, ref, kind, head in (
            ({**truth, **own, **fine, **ins}, "6dof", "truth", "ins was off by up to 30 m, at 1"),
            ({**own, **fine, **ins}, "rtk", "precise", "ins was up to 30 m from rtk, at 1"),
            ({**own, **ins}, "gps", "gnss", "ins was up to 3"),
            (ins, None, "none", "Nothing to compare the navigation with: its error was not checked.")):
        s, rid = store_of(tmp_path, cols, f"{kind}.csv")
        a = run_nav.navigation(s, rid)
        q = said(s, rid)
        assert (a["ref"], a["kind"]) == (ref, kind) and q["head"].startswith(head), (kind, q)
        assert (ref in q["against"]) if ref else ("no truth and no GNSS" in q["against"])
        ch = run_chain(s, rid)["answer"]                  # the map says the same as the line over any recording
        assert {k: plain(v) if isinstance(v, str) else v for k, v in ch["said"].items()} == q and ch["ref"] == ref
        out = line(s, rid)                                # and the report's opening reads this one
        assert q["against"] in plain(out["lead"]) and q["head"] in plain(out["head"] + out["lead"])
        assert "Nothing stands out" not in out["head"]
    assert "האמת" in said(*store_of(tmp_path, {**truth, **ins}, "he.csv"), "he")["against"]


def test_a_receivers_noise_and_a_glitch_are_not_the_navigations_error(tmp_path):
    """measured on 150 made recordings: none of the sound ones said to have a gap (reviews: 150 of 150 episodes, 148 of 150 drifts found)"""
    for k in range(6):
        r = np.random.default_rng(k)
        cols = {**gps(r, sigma=0.5 + 0.5 * k), **nav("ins")}
        j = r.integers(200, len(T) - 200) // 5 * 5
        cols["gps.lat"][j:j + 5] += 60 * M                # one fix 60 m off its place
        s, rid = store_of(tmp_path, cols, f"n{k}.csv")
        a = run_nav.navigation(s, rid)
        assert not a["nav"][0]["stands"] and not a["said"]["leads"], (k, a["nav"])
        assert plain(a["said"]["head"]).startswith("The navigation stayed with gps") and "cannot be seen against" in a["said"]["lead"]
        el = run_chain(s, rid)["stages"]["navigation"]["elements"][0]
        assert el["status"] in ("ok", "none") and "stayed with gps" in el["text"] and "off the truth" not in el["text"]


@pytest.mark.parametrize("most", [15.0, 40.0])
def test_a_drift_most_of_the_flight_is_still_a_gap(tmp_path, most):
    s, rid = store_of(tmp_path, {**gps(np.random.default_rng(3)), **nav("ins", drift(most, 40))})
    a = run_nav.navigation(s, rid)
    assert a["nav"][0]["stands"] and a["nav"][0]["max"] == pytest.approx(most, rel=0.2)


def test_which_receiver_is_the_more_precise_one(tmp_path):
    r = np.random.default_rng(1)
    by = lambda cols: (lambda a: (a["ref"], a["refWhy"]))(run_nav.navigation(*store_of(tmp_path, cols)))     # noqa: E731
    assert by({**gps(r), **gps(r, "gnss_ppk", 1.0), **nav("ins")}) == ("gnss_ppk", "word")
    assert by({**gps(r), **gps(r, "rx2", 0.05, 0.0, 1), **nav("ins")}) == ("rx2", "noise")
    acc = {"gps.hacc": np.full(len(T), 2.5), "gps2.hacc": np.full(len(T), 0.03)}
    assert by({**gps(r), **gps(r, "gps2"), **acc, **nav("ins")}) == ("gps2", "accuracy")
    assert by({**gps(r), **gps(r, "gps2"), **nav("ins")}) == ("gps", None)                # as good as each other: the first


def test_a_persons_choice_is_kept_with_the_recording_and_holds_everywhere(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app import main, store as st
    r = np.random.default_rng(2)
    s, rid = store_of(tmp_path, {**pos("6dof", *way(T)), **gps(r), **nav("ins", drift(20)), **nav("ekf")})
    from app.routes import files
    monkeypatch.setattr(files, "store", s)
    with TestClient(main.app, base_url="http://127.0.0.1") as c:
        got = c.post(f"/api/runs/{rid}/names/reference", json={"reference": "gps"})
        assert got.status_code == 200 and got.json()["reference"] == "gps", got.text
        assert json.load(open(tmp_path / "run.names.json"))["reference"] == "gps"
        assert s._names_info(rid)["names"]["reference"] == "gps"
        assert "Compared with gps, as chosen." == said(s, rid)["against"]
        ch = run_chain(s, rid)
        assert ch["plan"]["reference"] == "gps" and "sixdof" in ch["stages"]              # the model is still judged on its own
        assert any("m from gps" in e["text"] for e in ch["stages"]["navigation"]["elements"])
        assert c.post(f"/api/runs/{rid}/names/reference", json={"reference": None}).json()["reference"] is None
    assert not (tmp_path / "run.names.json").exists() and run_nav.navigation(s, rid)["ref"] == "6dof"
    assert st is not None


def test_one_position_alone_says_so(tmp_path):
    s, rid = store_of(tmp_path, gps(np.random.default_rng(1)))
    out = line(s, rid)
    assert "Nothing to compare the position of gps with: its error was not checked." in plain(out["lead"])


# ---- several solutions of one vehicle ----------------------------------------------------------------------------------

NAMINGS = [("ekf1", "ekf2", "ins"), ("nav_a", "nav_b", "nav_c"), ("ekf[0]", "ekf[1]", "ekf[2]"), ("navigation", "fusion", "ahrs"), ("nav.ekf", "nav.kf", "nav.ins"),
           ("uav.ekf_1", "uav.ekf_2", "uav.ekf_3")]


@pytest.mark.parametrize("names", NAMINGS, ids=lambda n: "+".join(n))
@pytest.mark.parametrize("ref", ["truth", "gps", "nothing"])
def test_the_solution_that_drifts_is_named(tmp_path, names, ref):
    a, b, c = names
    cols = {**nav(a), **nav(b, drift(40)), **nav(c, 0.4)}
    if ref != "nothing":
        cols.update(pos("6dof", *way(T)) if ref == "truth" else gps(np.random.default_rng(4)))
    s, rid = store_of(tmp_path, cols)
    got = run_nav.navigation(s, rid)
    assert got["solutions"] == list(names), got["solutions"]      # one vehicle's three, by their own names
    assert got["together"]["odd"] == b
    q = said(s, rid)
    assert q["leads"] and q["head"].startswith(b + " "), q
    r = run_chain(s, rid)["stages"]
    assert "guidance" not in r and "control" not in r                                    # (`ekf[0].alt` was taken for a guidance signal)
    els = {e["element"]: e for e in r["navigation"]["elements"]}
    assert els[b]["status"] in ("doubt", "error") and all(els[x]["status"] in ("ok", "none") for x in (a, c)), {k: (v["status"], v["text"]) for k, v in els.items()}
    assert f"{b} is the one that left" in els["solutions"]["text"] and "flown on" not in els["solutions"]["text"]     # nobody published which


def test_two_that_part_with_no_reference_nobody_is_blamed(tmp_path):
    s, rid = store_of(tmp_path, {**nav("nav_a"), **nav("nav_b", drift(40))})
    q = said(s, rid)
    assert q["head"].startswith("nav_a and nav_b were up to 40 m apart") and "Which of them is right cannot be told" in q["lead"]


def test_the_published_copy_of_a_solution_is_not_a_vote():
    read, sig = (lambda i: sig[i]), {}
    objs = []
    for n, away in (("POS", drift(30)), ("XKF1[0]", drift(30)), ("XKF1[1]", 0 * T)):
        for k, v in nav(n, away).items():
            sig["r/" + k] = (T, v)
        objs.append({"name": n, "cls": "navigation", "pos": "lla", "picks": {k: {"id": f"r/{n}.{k}"} for k in ("lat", "lon")}})
    g = rf.together([(o, rf.track(o, read)) for o in objs])
    assert g["n"] == 2 and g["odd"] is None


# ---- every word of a truth ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("sep", [".", "_"])
@pytest.mark.parametrize("word", objects.CLASS_WORDS["truth"])
def test_every_word_of_a_truth_is_one(tmp_path, word, sep):
    s, rid = store_of(tmp_path, {**pos(word, *way(T), sep), **nav("ins", drift(20))})
    r = run_chain(s, rid)
    assert r["plan"]["truth"] == word and "sixdof" in r["stages"], r["plan"]
    assert (r["answer"]["ref"], r["answer"]["kind"]) == (word, "truth") and r["answer"]["nav"][0]["max"] == pytest.approx(20, abs=0.5)


@pytest.mark.parametrize("word", ["model", "reference", "dyn"])
def test_a_truth_is_judged_the_same_whatever_its_word(tmp_path, word):
    """`model.*` was read as the model's data, `reference.p` as a command to ctrl.p"""
    src = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "gnc_end_to_end", "mission_run.csv")
    head, rest = open(src, encoding="utf-8").read().split("\n", 1)
    rows = []
    for w in ("6dof", word):
        p = tmp_path / f"{w}.csv"
        p.write_text(head.replace("6dof.", w + ".") + "\n" + rest, encoding="utf-8")
        s = Store()
        s.open_file(str(p))
        r = run_chain(s, next(k for k in s.runs if k != "derived"))
        assert "model" not in r["stages"]
        rows.append([(t["stage"], t["element"].replace(w + ".", "X.") if t["element"] != w else "X", t["status"]) for t in r["table"]])
    assert rows[0] == rows[1]


def _nav_element(tmp_path, cols, name, opts=None):
    s, rid = store_of(tmp_path, cols, name)
    r = run_chain(s, rid, opts=opts)
    el = next(x for x in r["stages"]["navigation"]["elements"] if x["element"] == "nav")
    return el, [c for c, _v in el["why"]]


def test_no_fixed_distance_decides_a_navigation_gap(tmp_path):
    """The same 12 m from the truth: far beside a receiver good to 1 m, nothing beside one good to 8 m. A number of a
    person's own is still the limit it was."""
    r = np.random.default_rng(4)
    away = np.where((T > 80) & (T < 120), 12 * np.sin(np.pi * (T - 80) / 40), 0.0)
    n, e = way(T)
    truth = pos("truth", n, e)
    good = {**truth, **gps(r, sigma=1.0), **nav("nav", away)}
    poor = {**truth, **gps(r, sigma=8.0), **nav("nav", away)}
    el, codes = _nav_element(tmp_path, good, "good.csv")
    assert "navOffGnss" in codes and el["status"] == "error"
    why = dict(el["why"])["navOffGnss"]
    assert why["max"] == pytest.approx(12, abs=0.6) and why["k"] > 3 and why["s"] == pytest.approx(12 / 15, rel=0.3)      # seconds of flight at that speed
    assert "navOffGnss" not in _nav_element(tmp_path, poor, "poor.csv")[1]
    assert "navErr" in _nav_element(tmp_path, poor, "poor5.csv", {"navErr": 5})[1]
    assert not {"navErr", "navOffGnss"} & set(_nav_element(tmp_path, good, "good50.csv", {"navErr": 50})[1])


def test_with_no_receiver_a_solution_is_judged_by_its_own_quietest_part(tmp_path):
    n, e = way(T)
    el, codes = _nav_element(tmp_path, {**pos("truth", n, e), **nav("nav", drift(40))}, "drift.csv")
    assert "navOffOwn" in codes and el["status"] == "doubt"              # no receiver to say how bad that is
    assert "navOffOwn" not in _nav_element(tmp_path, {**pos("truth", n, e), **nav("nav")}, "quiet.csv")[1]


def test_a_jump_is_more_than_the_way_flown_and_its_usual_scatter():
    from svcore import chain_nav as cn
    r = np.random.default_rng(1)
    for speed, noise in ((0.0, 0.5), (5.0, 0.2), (80.0, 2.0)):
        n, e = speed * T + r.normal(0, noise, len(T)), r.normal(0, noise, len(T))
        assert not cn.resets(T, n, e), (speed, noise)
        size = 3 * speed * 0.1 + 15 * noise
        got = cn.resets(T, n + size * (T >= 100), e)
        assert len(got) == 1 and got[0]["t"] == pytest.approx(100, abs=0.11), (speed, noise, size)
