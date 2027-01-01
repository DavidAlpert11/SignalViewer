"""The answer drawn on the signal (LEAP C): what a failed requirement marks on its line - places and words. The places are the check's
own (svcore/requirements.py `seen`), decided once (app/on_the_line.py) and drawn by the page and the report. The answers here were
written before the code: hand-made steps whose limit, peak and settling moment are known, and the cases that would break them."""
import json
import os
import re

import numpy as np
import pytest

from app import on_the_line as otl
from app.checks import load_checks, run_checks
from svcore import requirements as req

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples")


def _hand():
    """0 for 10 s, then a step to 1 that goes to 1.3 and comes back: samples every second."""
    t = np.arange(0.0, 31.0)
    y = np.where(t < 10, 0.0, 1.0)
    y[10:16] = [0.2, 0.7, 1.05, 1.3, 1.15, 1.08]
    return t, y


# --- the places a check worked out ------------------------------------------------------------------------------------------------

def test_overshoot_says_its_limit_its_peak_and_the_part_beyond():
    t, y = _hand()
    v = req.overshoot(t, y, 1.0, 10)
    s = v["seen"]
    assert (s["from"], s["to"], s["start"], s["target"]) == (0.0, 30.0, 0.0, 1.0)
    assert s["limit"] == pytest.approx(1.1) and s["peak"] == [13.0, 1.3]
    assert s["beyond"] == [12.0, 15.0]                      # the samples inside on each side of the two outside (13, 14)
    assert v["value"] == pytest.approx(30.0) and v["at"] == 13.0


def test_overshoot_of_a_step_down_is_beyond_below():
    t, y = _hand()
    s = req.overshoot(t, 5 - 2 * y, 3.0, 10)["seen"]        # 5 -> 3, down to 2.4
    assert s["limit"] == pytest.approx(2.8) and s["peak"] == [13.0, pytest.approx(2.4)] and s["beyond"] == [12.0, 15.0]


def test_overshoot_that_met_its_limit_has_nothing_beyond_and_none_at_all_has_no_peak():
    t, y = _hand()
    met = req.overshoot(t, y, 1.0, 40)["seen"]
    assert met["beyond"] is None and met["peak"] == [13.0, 1.3] and met["limit"] == pytest.approx(1.4)
    never = req.overshoot(t, np.minimum(y, 0.9), 1.0, 10)["seen"]
    assert never["peak"] is None and never["beyond"] is None


def test_overshoot_at_the_edge_of_the_window_and_with_gaps():
    t, y = _hand()
    s = req.overshoot(t[:14], y[:14], 1.0, 10)["seen"]      # the window ends at the peak
    assert s["beyond"] == [12.0, 13.0] and s["to"] == 13.0
    y[12] = np.nan
    assert req.overshoot(t, y, 1.0, 10)["seen"]["beyond"] == [11.0, 15.0]


def test_settle_says_its_band_when_it_settled_and_when_it_had_to():
    t, y = _hand()
    s = req.settle(t[10:], y[10:], 1.0, 0.1, by=3.0)["seen"]
    assert s == {"from": 10.0, "to": 30.0, "target": 1.0, "band": 0.1, "settled": 15.0, "due": 13.0}


def test_settle_in_the_band_from_the_start_never_settled_and_a_late_spike():
    t, y = _hand()
    assert req.settle(t[16:], y[16:], 1.0, 0.1, by=3.0)["seen"]["settled"] == 16.0
    y2 = y.copy(); y2[-1] = 2.0
    assert req.settle(t[10:], y2[10:], 1.0, 0.1, by=3.0)["seen"]["settled"] is None
    y3 = y.copy(); y3[25] = 2.0
    assert req.settle(t[10:], y3[10:], 1.0, 0.1, by=3.0)["seen"]["settled"] == 26.0


# --- numbers --------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("v, against, want", [
    (20.2194, 10, "20.2"), (1.73, 1.5, "1.73"), (0.23000000000000043, None, "0.23"), (10.04, 10, "10.04"), (10.0004, 10, "10.0004"),
    (9.996, 10, "9.996"), (0.005475, 0.02, "0.005"), (0.0204, 0.02, "0.0204"), (0.0000986, 0.05, "0.0001"), (97.34, 90, "97.3"), (0.0123, 0, "0.01"), (1.776, 1.5, "1.78"), (1500.0, 1000, "1500"), (12345.6, 10000, "12346"), (0.00001234, None, "0.0000123"), (-3.14159, None, "-3.14"), (0.0, 0.0, "0"), (100.0, 99.99, "100")])
def test_a_number_is_short_and_never_reads_as_its_limit(v, against, want):
    assert otl.num(v, against) == want


# --- the pictures -------------------------------------------------------------------------------------------------------------------------

def _csv(path, **cols):
    head = ",".join(["Time", *cols])
    np.savetxt(path, np.column_stack([np.arange(len(next(iter(cols.values())))), *cols.values()]), delimiter=",", header=head, comments="", fmt="%.10g")
    return str(path)


def _judge(path, checks, lang="en"):
    res = run_checks(path, checks)["results"]
    pages = otl.answers(res, checks, lang)
    if lang == "en":                                        # (a name is held by isolates in both languages)
        pages = json.loads(re.sub(r"\\u206[89]", "", json.dumps(pages)))
    return res, pages


OVER = {"kind": "overshoot", "signal": "y", "ref": "u", "max_pct": 10, "t0": 5}
SETTLE = {"kind": "settle", "signal": "y", "ref": "u", "band_pct": 10, "by": 7, "t0": 5}


def _parts(page, kind):
    return {p["type"]: p for m in page["marks"] if m["kind"] == kind for p in m["parts"]}


def test_the_homework_example_is_the_picture_of_the_sketch():
    checks = load_checks(os.path.join(EX, "homework", "checks.json"))
    res, pages = _judge(os.path.join(EX, "homework", "step_measured.csv"), checks)
    assert len(pages) == 1
    p = pages[0]
    assert p["head"] == "It overshoots by 20.2 %, and settles 0.23 s too late"
    assert p["sub"] == "The other 2 are met: rises in 0.31 s (at most 0.4), steady error 0.005 (at most 0.02)."
    assert (p["signal"], p["ref"]) == ("y", "u")
    over, sett = _parts(p, "overshoot"), _parts(p, "settle")
    by = {r["kind"]: r for r in res}
    assert over["peak"]["t"] == by["overshoot"]["first"] and over["level"]["y"] == by["overshoot"]["seen"]["limit"]
    assert over["peak"]["text"] == "Overshoots by 20.2 %" and over["level"]["text"] == "limit 10 %"
    assert (sett["span"]["a"], sett["span"]["b"], sett["span"]["tick"]) == (1.0, by["settle"]["first"], 2.5)
    assert sett["span"]["text"] == "Settles after 1.73 s" and sett["span"]["tickText"] == "limit 1.5 s"
    assert (sett["band"]["lo"], sett["band"]["hi"]) == pytest.approx((1 - by["settle"]["seen"]["band"], 1 + by["settle"]["seen"]["band"]))
    assert p["view"][0] < 1.0 and 2.73 < p["view"][1] <= 5.0


def test_the_same_in_hebrew_with_no_english_in_it():
    checks = load_checks(os.path.join(EX, "homework", "checks.json"))
    _, pages = _judge(os.path.join(EX, "homework", "step_measured.csv"), checks, "he")
    said = json.dumps({**pages[0], "signal": "", "ref": ""}, ensure_ascii=False)
    texts = [pages[0]["head"], pages[0]["sub"], *(p[k] for m in pages[0]["marks"] for p in m["parts"] for k in ("text", "tickText") if p.get(k))]
    assert all(any("\u0590" <= c <= "\u05ff" for c in x) for x in texts), said
    assert "חריגת יתר" in pages[0]["head"] and "\u206620.2%\u2069" in pages[0]["head"] and all("%" not in re.sub("\u2066[^\u2069]*\u2069", "", x) for x in texts)
    assert not any(w in " ".join(texts) for w in ("limit", "settle", "over", "met", "None"))


def test_what_passed_is_a_picture_of_its_own_and_what_could_not_be_judged_is_none(tmp_path):
    t, y = _hand()
    f = _csv(tmp_path / "a.csv", u=np.where(t < 10, 0.0, 1.0), y=y)
    _, pages = _judge(f, [{**OVER, "max_pct": 40}])
    assert [(p["met"], p["head"], p["sub"]) for p in pages] == [(True, "It overshoots by 30 %: met, with 10 % to spare", "")]
    assert set(_parts(pages[0], "overshoot")) == {"level", "peak"}
    _, pages = _judge(f, [OVER, {**OVER, "signal": "nope", "name": "x"}, {**OVER, "waived": "known"}])
    assert len(pages) == 1 and pages[0]["sub"] == "1 could not be checked."
    assert [len(p["marks"]) for p in pages] == [1]


def test_at_most_two_marks_and_far_ones_apart(tmp_path):
    t = np.arange(0.0, 400.0)
    u, y = np.zeros(400), np.zeros(400)
    for a in (10, 210):                                      # the same step twice, 200 s apart
        u[a:a + 100], y[a:a + 100] = 1.0, 1.0
        y[a:a + 6] = [0.2, 0.7, 1.05, 1.3, 1.15, 1.08]
    f = _csv(tmp_path / "a.csv", u=u, y=y)
    near, far = {"t0": 5, "t1": 100}, {"t0": 205, "t1": 300}
    checks = [{**OVER, **near}, {**SETTLE, **near}, {**OVER, **near, "name": "stricter", "max_pct": 5}, {**OVER, **far}]
    _, pages = _judge(f, checks)
    assert [p["checks"] for p in pages] == [[0, 1], [2], [3]]
    assert all(len(p["marks"]) <= 2 for p in pages)
    assert pages[0]["view"][1] < 200 < pages[2]["view"][0]
    assert len({k for p in pages for k in p["keys"]}) == 4


def test_two_signals_are_named_and_one_is_it(tmp_path):
    t, y = _hand()
    f = _csv(tmp_path / "a.csv", u=np.where(t < 10, 0.0, 1.0), y=y, z=y * 0.9 + 0.1 * (t >= 10))
    _, pages = _judge(f, [OVER, {**OVER, "signal": "z", "max_pct": 5}])
    assert [p["signal"] for p in pages] == ["y", "z"]
    heads = [p["head"] for p in pages]
    assert heads[0] == "y overshoots by 30 %" and heads[1] == "z overshoots by 27 %"


def test_never_settled_is_said_and_measured_to_the_end(tmp_path):
    t, y = _hand()
    y[-1] = 2.0
    f = _csv(tmp_path / "a.csv", u=np.where(t < 10, 0.0, 1.0), y=y)
    _, pages = _judge(f, [SETTLE])
    assert pages[0]["head"] == "It does not settle by the end (30 s)"
    sp = _parts(pages[0], "settle")["span"]
    assert (sp["a"], sp["b"], sp["text"]) == (5.0, 30.0, "Not settled by the end")


def test_just_over_the_limit_never_reads_as_the_limit(tmp_path):
    t, y = _hand()
    y[13:15] = 1.1004, 1.05
    f = _csv(tmp_path / "a.csv", u=np.where(t < 10, 0.0, 1.0), y=y)
    _, pages = _judge(f, [OVER])
    assert pages[0]["head"] == "It overshoots by 10.04 %"


def test_a_scale_of_the_check_is_told_so_that_the_page_can_take_it_off(tmp_path):
    t, y = _hand()
    f = _csv(tmp_path / "a.csv", y=y)
    res, pages = _judge(f, [{"kind": "overshoot", "signal": "y", "target": 105, "max_pct": 10, "t0": 5, "scale": 100, "offset": 5}])
    assert (pages[0]["scale"], pages[0]["offset"]) == (100, 5)
    assert _parts(pages[0], "overshoot")["peak"]["y"] == pytest.approx(135) and pages[0]["ref"] is None


def test_the_keys_do_not_change_with_the_language_and_are_one_each():
    checks = load_checks(os.path.join(EX, "homework", "checks.json"))
    f = os.path.join(EX, "homework", "step_measured.csv")
    from app.checks import in_language
    en, he = _judge(f, checks)[1], _judge(f, in_language(checks, "he"), "he")[1]
    assert en[0]["keys"] == he[0]["keys"] and len(set(en[0]["keys"])) == 2
    _, twice = _judge(f, [checks[0], checks[0]])
    assert len({k for p in twice for k in p["keys"]}) == 2


# --- a limit passed, and following a command ---------------------------------------------------------------------------------------------

def _pages(tmp_path, checks, lang="en", **cols):
    res, pages = _judge(_csv(tmp_path / "x.csv", **cols), checks, lang)
    return res, pages


def test_a_level_passed_says_how_far_how_often_and_how_long(tmp_path):
    y = np.full(200, 80.0)
    y[50:53] = [91, 97.34, 92]                              # 3 s above 90
    y[120] = 90.5                                            # and once more
    res, pages = _pages(tmp_path, [{"signal": "T", "hi": 90, "unit": "bar"}], **{"T": y})
    p, = pages
    assert p["head"] == "It goes up to 97.3 bar, above the limit of 90 bar, for 4 s in all, from 50 s to 121 s" and not p["met"] and p["ref"] is None
    k = _parts(p, "range")
    assert (k["level"]["y"], k["level"]["spans"], k["level"]["text"]) == (90, [[0, 199]], "limit 90 bar")
    assert (k["over"]["side"], k["over"]["spans"]) == (1, [[49, 121]])                # clipped at the level: what is inside is not filled
    assert (k["peak"]["t"], k["peak"]["y"], k["peak"]["from"]) == (51, pytest.approx(97.34), 90) == (res[0]["worstT"], pytest.approx(90 + res[0]["worst"]), 90)
    assert p["view"][0] < 49 and 53 < p["view"][1] < 120       # where the worst of them is


def test_below_the_lowest_on_a_window_and_both_sides(tmp_path):
    y = np.zeros(100); y[30] = -5; y[70] = 3
    checks = [{"signal": "V", "lo": -2, "t0": 20, "t1": 60}, {"signal": "V", "lo": -2, "hi": 2}]
    _, pages = _pages(tmp_path, checks, V=y)
    assert pages[0]["head"] == "It goes down to -5, below the limit of -2, for 1 s from 30 s"
    k = _parts(pages[0], "range")
    assert k["level"]["spans"] == [[20, 60]] and k["over"]["side"] == -1
    both = [p for m in pages[-1]["marks"] for p in m["parts"] if p["type"] == "level"]
    assert sorted(p["y"] for p in both) == [-2, 2]           # both limits were passed: both are drawn
    assert sum(len(p["marks"]) for p in pages) == 2


def test_only_where_it_was_judged(tmp_path):
    """A limit that holds in some stretches only: beyond it elsewhere is no part of the answer."""
    y = np.zeros(100); y[10:20] = 9; y[42:44] = 5
    state = np.zeros(100); state[40:50] = 1; state[80:90] = 1
    _, pages = _pages(tmp_path, [{"signal": "V", "hi": 3, "during": {"state": "S", "value": 1}}], V=y, S=state)
    k = _parts(pages[0], "range")
    assert k["over"]["spans"] == [[41, 44]] and len(k["level"]["spans"]) == 2 and k["peak"]["y"] == 5
    assert k["level"]["spans"][0][0] == 40 and k["level"]["spans"][1][0] == 80


def test_a_limit_kept_says_the_closest_and_the_room(tmp_path):
    y = np.full(100, 50.0); y[33] = 82.3
    _, pages = _pages(tmp_path, [{"signal": "T", "hi": 90}, {"signal": "T", "lo": 10, "hi": 1000}], T=y)
    assert [p["head"] for p in pages] == ["It goes up to 82.3: met, with 7.7 to spare", "It goes down to 50: met, with 40 to spare"]
    k = _parts(pages[0], "range")
    assert "over" not in k and k["peak"]["t"] == 33 and pages[0]["sub"] == "The other one is met too: goes down to 50 (at least 10)."


def test_an_infinite_value_passes_a_limit_and_is_said_in_words(tmp_path):
    from svcore.limits import check_limits, passed_sides
    y = np.zeros(50); y[20] = np.inf
    r = check_limits(np.arange(50.0), y, None, 10)
    seen = otl.seen_range(r, [(None, None)], [passed_sides(np.arange(50.0), y, None, 10)], (0.0, 49.0))
    json.dumps(seen, allow_nan=False)
    page, = otl.answers([{"name": "a", "signal": "y", "status": "fail", "violations": 1, "timeOutside": 1.0, "seen": seen}], [{"signal": "y", "hi": 10}])
    assert page["head"] == "It goes above the limit of 10, for 1 s from 20 s" and [p["type"] for p in page["marks"][0]["parts"]] == ["level", "over"]


def test_following_a_command_marks_the_corridor_the_part_outside_and_the_farthest(tmp_path):
    t = np.arange(200.0)
    u = np.sin(t / 30) * 10
    y = u + 0.1
    y[100:105] = u[100:105] - [1, 2, 3.4, 2, 1]
    res, pages = _pages(tmp_path, [{"kind": "track", "signal": "y", "ref": "u", "abs": 0.5}], u=u, y=y)
    p, = pages
    assert p["head"] == "It strays from u by up to 3.4, more than the 0.5 allowed, for 5 s from 100 s" and p["ref"] == "u"
    k = _parts(p, "track")
    assert (k["corridor"]["abs"], k["corridor"]["pct"], k["corridor"]["a"], k["corridor"]["b"]) == (0.5, 0, 0, 199)
    assert (k["peak"]["t"], k["peak"]["y"], k["peak"]["from"]) == (102, pytest.approx(u[102] - 3.4), pytest.approx(u[102]))
    assert res[0]["first"] == 102 and k["apart"]["spans"] == [[99, 105]]
    assert p["view"][0] < 99 and 105 < p["view"][1] < 199


def test_following_that_was_met_and_a_tolerance_in_percent(tmp_path):
    t = np.arange(200.0)
    u = 10 + t / 10
    y = u + 0.2; y[50] = u[50] - 0.3
    res, pages = _pages(tmp_path, [{"kind": "track", "signal": "y", "ref": "u", "abs": 0.5}, {"kind": "track", "signal": "y", "ref": "u", "pct": 1}], u=u, y=y)
    met = next(p for p in pages if p["met"])
    assert met["head"] == "It stays within 0.3 of u: met, with 0.2 to spare" and "apart" not in _parts(met, "track")
    assert _parts(met, "track")["peak"]["t"] == 50 and "first" not in res[0]
    bad = pages[0]                                          # 1 % of 15 is 0.15: 0.3 away at 50 s is the farthest beyond it
    assert not bad["met"] and bad["head"].startswith("It strays from u by 0.3 where 0.15 is allowed, for ")
    assert (_parts(bad, "track")["corridor"]["pct"], _parts(bad, "track")["peak"]["t"]) == (1, 50)


def test_what_was_not_met_comes_first_and_every_card_has_its_words():
    checks = load_checks(os.path.join(EX, "simulation", "servo_step.checks.json"))
    res, pages = _judge(os.path.join(EX, "simulation", "servo_step.mat"), checks)
    assert [p["met"] for p in pages] == [False, True, True]            # the overshoot; settling and the current's limits
    assert pages[0]["sub"].startswith("The other 5 are met: settles in 1.13 s (at most 1.5)")
    said = [otl.card(r, c, "he") for r, c in zip(res, checks)]
    assert said[0] and all(re.search("[א-ת]", x) for x in said if x)


def test_settling_and_no_overshoot_that_were_met(tmp_path):
    t, y = _hand()
    u = np.where(t < 10, 0.0, 1.0)
    _, pages = _pages(tmp_path, [{**SETTLE, "by": 12}, {**OVER, "signal": "z"}], u=u, y=y, z=np.minimum(y, 0.9))
    assert pages[0]["head"] == "y settles after 10 s: met, with 2 s to spare"
    assert _parts(pages[0], "settle")["span"]["tick"] == 17
    assert pages[1]["head"] == "z does not overshoot: met" and set(_parts(pages[1], "overshoot")) == {"level"}
