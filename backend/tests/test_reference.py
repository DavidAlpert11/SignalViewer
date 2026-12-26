"""What a run's navigation is compared with (svcore/reference.py): the truth - else a precise GNSS that rode along - else the
vehicle's own GNSS - else nothing, and then it is said. A receiver's own noise is never said to be the navigation's error."""
import re
import json
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import run_nav  # noqa: E402
from app.departures import num  # noqa: E402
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
            ({**truth, **own, **fine, **ins}, "6dof", "truth", "ins was off by up to 30.2 m horizontally, at 1"),
            ({**own, **fine, **ins}, "rtk", "precise", "ins was up to 30.2 m from rtk horizontally, at 1"),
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
        assert q["against"] in plain(out["lead"]) and (q["head"] in plain(out["head"] + out["lead"]) or re.split(r" (?:by )?up to", q["head"])[0] in plain(out["head"]))
        assert "Nothing stands out" not in out["head"]
    assert "האמיתי" in said(*store_of(tmp_path, {**truth, **ins}, "he.csv"), "he")["against"]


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
    far = a["nav"][0]["max"]                             # as the distance reads: with the scatter of the receiver it is from, which is said beside it
    assert a["nav"][0]["stands"] and abs(far - most) <= 1.1 * a["nav"][0]["scatter"]
    assert ("m of it is " in a["said"]["head"]) == (a["nav"][0]["scatter"] >= 0.1 * far), a["said"]["head"]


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
    d = num(got["together"]["max"])                       # one number, against one thing, in every place
    assert f"{b} left the others, up to {d} m from the middle of them" in els["solutions"]["text"] and "flown on" not in els["solutions"]["text"]     # nobody published which


def test_two_that_part_with_no_reference_nobody_is_blamed(tmp_path):
    s, rid = store_of(tmp_path, {**nav("nav_a"), **nav("nav_b", drift(40))})
    q = said(s, rid)
    assert q["head"].startswith("nav_a and nav_b were up to 39.9 m apart") and "Which of them is right cannot be told" in q["lead"]


@pytest.mark.parametrize("seed", range(4))
def test_how_far_and_how_long_is_from_the_middle_of_the_others(tmp_path, seed):
    """The interval says over what it was cut and holds: outside it the solution is back; the number is the one the screen draws."""
    r = np.random.default_rng(seed)
    a, up, down, most = r.uniform(20, 90), r.uniform(8, 30), r.uniform(4, 12), r.uniform(12, 60)
    away = np.interp(T, [a, a + up, a + up + down], [0.0, most, 0.0])
    s, rid = store_of(tmp_path, {**nav("ins1"), **nav("ins2", away), **nav("ins3", 0.8)})
    g = run_nav.navigation(s, rid)["together"]
    assert g["odd"] == "ins2" and g["max"] == pytest.approx(most, abs=1.0) and g["all"] and g["rest"] == pytest.approx(0.8, abs=0.1)
    out = np.abs(away)
    a0, a1 = g["span"]
    assert g["level"] <= 0.5 * g["max"] and abs(a + up - g["t"]) < 1.0
    assert out[(T < a0 - 0.5) | (T > a1 + 0.5)].max() < g["level"] + 0.6 and out[(T > a0 + 0.5) & (T < a1 - 0.5)].min() > g["level"] - 0.6
    from app.departures import departures, text_of
    it = next(i for i in departures(s, rid, "en")["items"] if i["id"] == "nav:ins2")
    said_ = plain(text_of(it, "en"))
    assert f"up to {num(g['max'])} m from the middle of them" in said_ and f"over {num(g['level'])} m for" in said_ and "of each other throughout" in said_
    assert num(g["max"]) in said(s, rid)["head"]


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


def test_a_doubt_is_a_lasting_error_beyond_the_vehicles_own_gnss(tmp_path):
    """The same 12 m from the truth: in doubt beside a receiver good to 1 m, nothing beside one good to 8 m. A number of a
    person's own beats the rule, and is named in the line over the map too."""
    r = np.random.default_rng(4)
    away = np.where((T > 80) & (T < 120), 12 * np.sin(np.pi * (T - 80) / 40), 0.0)
    n, e = way(T)
    truth = pos("truth", n, e)
    good = {**truth, **gps(r, sigma=1.0), **nav("nav", away)}
    poor = {**truth, **gps(r, sigma=8.0), **nav("nav", away)}
    el, codes = _nav_element(tmp_path, good, "good.csv")
    assert "navOffGnss" in codes and el["status"] == "doubt"
    why = dict(el["why"])["navOffGnss"]
    assert why["max"] == pytest.approx(12, abs=0.6) and why["k"] > 3 and why["s"] == pytest.approx(12 / 15, rel=0.3)      # seconds of flight at that speed
    assert why["n"] == pytest.approx(1.18, rel=0.15)                  # the median of a 1 m receiver, its delay out
    assert "navOffGnss" not in _nav_element(tmp_path, poor, "poor.csv")[1]
    assert "navErr" in _nav_element(tmp_path, poor, "poor5.csv", {"navErr": 5})[1]
    assert not {"navErr", "navOffGnss"} & set(_nav_element(tmp_path, good, "good50.csv", {"navErr": 50})[1])
    s, rid = store_of(tmp_path, poor, "mine.csv")
    (tmp_path / "mine.thresholds.json").write_text(json.dumps({"thresholds": {"navErr": 5}}), encoding="utf-8")
    assert "over your own limit of 5 m" in said(s, rid)["lead"] and said(s, rid)["leads"]


def test_with_nothing_to_judge_by_the_number_is_said_and_no_verdict(tmp_path):
    n, e = way(T)
    el, codes = _nav_element(tmp_path, {**pos("truth", n, e), **nav("nav", drift(40))}, "drift.csv")
    assert codes[0] == "navNumber" and el["status"] == "none" and dict(el["why"])["navNumber"]["max"] == pytest.approx(40, abs=1)


def lost_gps(r, a, b, **kw):
    g = gps(r, **kw)
    for k in g:
        g[k] = np.where((T >= a) & (T < b), np.nan, g[k])
    return g


def test_what_it_does_without_a_gnss_is_a_fact_and_not_coming_back_a_doubt(tmp_path):
    r = np.random.default_rng(6)
    n, e = way(T)
    grow = np.where((T >= 60) & (T < 100), 8 * (T - 60) / 40, 0.0)
    back = grow + np.where(T >= 100, 8 * np.exp(-(T - 100) / 3), 0.0)
    stuck = grow + np.where(T >= 100, 8.0, 0.0)
    base = {**pos("truth", n, e), **lost_gps(r, 60, 100, sigma=0.8)}
    el, codes = _nav_element(tmp_path, {**base, **nav("nav", back)}, "back.csv")
    assert el["status"] == "ok" and "navLost" in codes and "navOffGnss" not in codes
    s, rid = store_of(tmp_path, {**base, **nav("nav", back)}, "back2.csv")
    assert "The GNSS was lost for 40 s; the horizontal error reached 8" in said(s, rid)["lead"] and "came back" in said(s, rid)["lead"] and not said(s, rid)["leads"]
    el, codes = _nav_element(tmp_path, {**base, **nav("nav", stuck)}, "stuck.csv")
    assert el["status"] == "doubt" and codes[:2] == ["navOffGnss", "navNotBack"]


def test_satellites_alone_say_the_gnss_was_lost_and_a_logged_uncertainty_judges(tmp_path):
    """No receiver's positions, only its satellites and the filter's own sigma: 3 sigma is the measure, in the loss too."""
    n, e = way(T)
    grow = np.where((T >= 60) & (T < 100), 8 * (T - 60) / 40, 0.0)
    base = {**pos("truth", n, e), **nav("nav", grow), "gps.sats": np.where((T >= 60) & (T < 100), 2.0, 12.0)}
    honest = {**base, "nav.pos_std": 0.3 + grow / 2}
    el, codes = _nav_element(tmp_path, honest, "honest.csv")
    assert el["status"] == "ok" and "navLost" in codes
    el, codes = _nav_element(tmp_path, {**base, "nav.pos_var": np.full(len(T), 0.25)}, "sure.csv")          # a variance: 0.5 m
    assert el["status"] == "doubt" and codes[0] == "navOffSigma"


def test_a_steady_offset_is_a_note(tmp_path):
    n, e = way(T)
    att = lambda name, off: {f"{name}.att.roll": 3 * np.sin(T / 3), f"{name}.att.pitch": 2 * np.sin(T / 5), f"{name}.att.yaw": 40 * np.sin(T / 30) + off}      # noqa: E731
    r = np.random.default_rng(2)
    el, codes = _nav_element(tmp_path, {**pos("truth", n, e), **att("truth", 0.0), **gps(r), **nav("nav"), **att("nav", 0.5)}, "offset.csv")
    assert el["status"] == "ok" and "navAttSteady" in codes and dict(el["why"])["navAttSteady"]["v"] == pytest.approx(0.5, abs=0.01)


def test_several_runs_say_what_they_share_once_and_mark_only_the_unlike(tmp_path):
    n, e = way(T)
    s = Store()

    def run(k, peak, stays=0.0):
        r = np.random.default_rng(k)
        away = np.where((T >= 60) & (T < 100), peak * (T - 60) / 40, np.where(T >= 100, stays, 0.0))
        cols = {"time": T, **pos("truth", n, e), **lost_gps(r, 60, 100, sigma=0.8), **nav("nav", away)}
        p = tmp_path / f"run_{k}.csv"
        p.write_text(",".join(cols) + "\n" + "\n".join(",".join("%.8f" % v for v in row) for row in zip(*cols.values())) + "\n", encoding="utf-8")
        return s.open_file(str(p)).id
    alike = [run(k, 4 + k) for k in range(4)]
    g = run_nav.group(s, alike)
    assert g["marked"] == [] and plain(g["line"]).startswith("The GNSS was lost in 4 of 4 runs; the horizontal error reached 4") and "None is unlike the others" in g["line"]
    odd = run(9, 7, stays=7.0)
    g = run_nav.group(s, alike + [odd])
    assert g["marked"] == [odd] and "In doubt, unlike the others: run_9" in plain(g["line"])
    stuck = [run(20 + k, 7, stays=7.0 + 0.1 * k) for k in range(4)]                       # a fault all share marks none, and is said
    g = run_nav.group(s, stuck)
    assert g["marked"] == [] and "in doubt in 4 of 4 runs" in g["line"] and "did not come back in 4" in g["line"]
    assert "בספק ב־4 מתוך 4" in run_nav.group(s, stuck, "he")["line"] and run_nav.group(s, alike[:2]) is None


def test_a_jump_is_more_than_the_way_flown_and_its_usual_scatter():
    from svcore import chain_nav as cn
    r = np.random.default_rng(1)
    for speed, noise in ((0.0, 0.5), (5.0, 0.2), (80.0, 2.0)):
        n, e = speed * T + r.normal(0, noise, len(T)), r.normal(0, noise, len(T))
        assert not cn.resets(T, n, e), (speed, noise)
        size = 3 * speed * 0.1 + 15 * noise
        got = cn.resets(T, n + size * (T >= 100), e)
        assert len(got) == 1 and got[0]["t"] == pytest.approx(100, abs=0.11), (speed, noise, size)
