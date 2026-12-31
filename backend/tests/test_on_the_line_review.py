"""LEAP C, what the reviewer found (2026-12-31): the picture's words and places against numbers worked out here from the samples, on hand-made
recordings where a rounded number, a direction, a unit or a second window said the wrong thing, and on 120 made step responses."""
import os
import re

import numpy as np
import pytest

from app import on_the_line as otl
from app.checks import run_checks

T = np.arange(0, 100.0, 0.1)
NUM = r"-?\d+(?:\.\d+)?"


def strip(s):
    return re.sub("[\u2066-\u2069]", "", s)


@pytest.fixture
def judge(tmp_path):
    """The results and the pictures of signals written as a CSV."""
    def run(checks, t=T, lang="en", **cols):
        p = str(tmp_path / "f.csv")
        np.savetxt(p, np.column_stack([t, *cols.values()]), delimiter=",", header=",".join(["Time", *cols]), comments="", fmt="%.17g")
        res = run_checks(p, checks)["results"]
        return res, otl.answers(res, checks, lang)
    return run


def parts(page, k=0):
    return {p["type"]: p for p in page["marks"][k]["parts"]}


# --- 1, 8: a number stands on its own side of the limit -----------------------------------------------------------------------------------

@pytest.mark.parametrize("v, limit, want", [(101.4, 101.325, "101.4"), (1.2349, 1.2345, "1.235"), (552.4353941, 552.3, "552.4"), (230.4, 230.45, "230.4"), (11.27898, 11.2848, "11.28")])
def test_a_number_never_crosses_its_limit_by_rounding(v, limit, want):
    got = otl.num(v, limit)
    assert (float(got) - limit) * (v - limit) > 0 and got == want


def test_no_rounding_puts_a_number_on_the_other_side():
    rng = np.random.default_rng(3)
    for _ in range(40000):
        d = int(rng.integers(0, 5))
        limit = round(float(rng.uniform(0, 1) * 10 ** rng.integers(0, 4)), d)
        v = limit * (1 + rng.normal(0, 0.01))
        if v != limit:
            assert (float(otl.num(v, limit)) - limit) * (v - limit) > 0, (v, limit, otl.num(v, limit))


def test_room_that_is_there_is_not_said_as_none(judge):
    _, pages = judge([{"signal": "P", "hi": 101.325, "unit": "kPa"}], P=np.where((T > 50) & (T < 51), 101.3249, 100.0))
    assert pages[0]["head"] == "It goes up to 101.3249 kPa: met, with 0.0001 kPa to spare"


def test_the_dust_of_a_sum_is_no_number(judge):
    u = 5 + np.where(T < 10, 0, 0.7)
    for over in (5.77, 5.7700000000000005):                  # 10 % of 0.7 over 5.7, and the next number a computer has
        y = u.copy(); y[120] = over
        res, pages = judge([{"kind": "overshoot", "signal": "y", "ref": "u", "max_pct": 10}], u=u, y=y)
        assert strip(pages[0]["head"]) == ("It overshoots by 10 %: met, exactly at the limit" if res[0]["status"] == "pass" else "It overshoots by just over 10 %")
    res, pages = judge([{"signal": "y", "hi": 0.3}], y=0 * T + (0.1 + 0.2))
    assert res[0]["status"] == "fail" and pages[0]["head"].startswith("It goes up to just over 0.3, above the limit of 0.3")


# --- 3: a step down ---------------------------------------------------------------------------------------------------------------------------

def test_a_step_down_with_no_overshoot_allowed_is_filled_below(judge):
    y = np.where(T < 10, 5.0, 5 * np.exp(-(T - 10) / 3) * np.cos(T - 10))
    _, pages = judge([{"kind": "overshoot", "signal": "y", "ref": "u", "max_pct": 0}], u=np.where(T < 10, 5.0, 0.0), y=y)
    assert parts(pages[0])["over"]["side"] == -1 and parts(pages[0])["peak"]["y"] < 0


# --- 4, 10, 11: each limit its own time, and when -------------------------------------------------------------------------------------------

def test_each_limit_has_its_own_time(judge):
    y = np.zeros(1000); y[300] = -5; y[700:705] = 3
    _, pages = judge([{"signal": "V", "lo": -2, "hi": 2}], V=y)
    assert pages[0]["head"] == "It goes down to -5, below the limit of -2, for 0.1 s from 30 s, and goes up to 3, above the limit of 2, for 0.5 s from 70 s"
    over = [p for p in pages[0]["marks"][0]["parts"] if p["type"] == "over"]
    assert [(p["side"], [round(x, 1) for x in p["spans"][0]]) for p in over] == [(-1, [29.9, 30.1]), (1, [69.9, 70.5])]


def test_noise_across_the_line_is_not_counted_as_events(judge):
    y = np.full(1000, 84.0); y[300:420:4] = 86.3
    res, pages = judge([{"signal": "T", "hi": 85}], T=y)
    assert res[0]["violations"] == 30
    assert pages[0]["head"] == "It goes up to 86.3, above the limit of 85, for 3 s in all, from 30 s to 41.7 s"
    assert otl.card(res[0], {"signal": "T", "hi": 85}) == "goes up to 86.3 (at most 85), first at 30 s"


def test_when_is_a_moment_of_a_clock_where_the_time_is_one(judge):
    y = np.zeros(1000); y[500:510] = 9
    _, pages = judge([{"signal": "V", "hi": 2}], t=1.7e9 + T, V=y)
    assert re.search(r"for 1 s from \d\d:\d\d:\d\d$", strip(pages[0]["head"])), pages[0]["head"]


# --- 5: following in per cent -------------------------------------------------------------------------------------------------------------------

def test_the_room_of_a_tolerance_in_per_cent_is_the_least_room(judge):
    u = 1 + 0.99 * T
    y = u.copy(); y[990] += 1.5; y[1] += 0.0199              # 1.98 allowed at the end; 0.02198 at the start
    res, pages = judge([{"kind": "track", "signal": "y", "ref": "u", "pct": 2}], u=u, y=y)
    assert strip(pages[0]["head"]) == "It stays within 2 % of u: met, with 0.00208 to spare where it is tightest"
    assert parts(pages[0])["peak"]["t"] == pytest.approx(0.1)


def test_not_followed_in_per_cent_is_not_said_as_the_farthest_it_was(judge):
    u = 1 + 0.99 * T
    y = u.copy(); y[990] += 1.9; y[1] += 0.5                 # 1.9 is allowed at the end
    res, pages = judge([{"kind": "track", "signal": "y", "ref": "u", "pct": 2}], u=u, y=y)
    assert strip(pages[0]["head"]).startswith("It strays from u by 0.5 where 0.022 is allowed") and "up to" not in otl.card(res[0], {"pct": 2})


# --- 6: a unit --------------------------------------------------------------------------------------------------------------------------------

def test_a_signal_judged_in_another_unit_is_named_in_it(judge):
    _, pages = judge([{"signal": "P", "hi": 104, "unit": "kPa"}], **{"P [bar]": 1 + 0.05 * np.sin(T)})
    assert pages[0]["unit"] == "kPa" and pages[0]["scale"] == pytest.approx(100)
    from app.reportparts import _on_the_line
    from app.reportparts_base import Part
    seen = {}

    class P(Part):
        def __init__(self):
            self.store, self.lang, self.items = None, "en", [{"plots": [{}]}]

        def plot(self, title, signals, **kw):
            seen.update(signals=signals, **kw)
    import app.reportparts as rp_
    old = rp_._label
    try:
        rp_._label = lambda *_: "P [bar]"
        _on_the_line(P(), "r", pages[0], [], False)
    finally:
        rp_._label = old
    assert seen["signals"][-1]["label"] == "P [kPa]" and seen["ylabel"] == "P [kPa]"


# --- 7: several stretches -----------------------------------------------------------------------------------------------------------------------

def test_the_worst_of_several_stretches_decides(judge):
    S = ((T > 5) & (T < 30) | (T > 50) & (T < 80)).astype(int)
    u = np.where((T > 10) & (T < 40) | (T > 55), 1.0, 0)
    during = {"during": {"state": "S", "value": 1}}
    y = u.copy(); y[(T > 12) & (T < 12.5)] = 1.15; y[(T > 58) & (T < 59)] = 1.8
    res, pages = judge([{"kind": "overshoot", "signal": "y", "ref": "u", "max_pct": 10, **during}], u=u, y=y, S=S)
    assert res[0]["value"] == pytest.approx(80) and pages[0]["head"] == "It overshoots by 80 %" and 50 < parts(pages[0])["peak"]["t"] < 80
    y = u.copy(); y[(T > 58) & (T < 59)] = 1.09                # both met: the one that was nearer to the limit
    res, pages = judge([{"kind": "overshoot", "signal": "y", "ref": "u", "max_pct": 10, **during}], u=u, y=y, S=S)
    assert res[0]["status"] == "pass" and res[0]["value"] == pytest.approx(9)
    y = np.zeros(1000); y[(T > 12) & (T < 13)] = 1; y[(T > 52) & (T < 53)] = 9
    res, pages = judge([{"kind": "track", "signal": "y", "ref": "u", "abs": 0.5, **during}], u=0 * T, y=y, S=S)
    assert res[0]["value"] == pytest.approx(9)


# --- 9: once in a report --------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("lang, above", [("en", "drawn above"), ("he", "מצויר למעלה")])
def test_a_report_draws_a_picture_once(tmp_path, lang, above):
    from app import autoreport
    from app.store import Store
    st = Store()
    rid = st.open_file(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "homework", "step_measured.csv")).id
    autoreport.make(st, [rid], str(tmp_path / "r.html"), lang=lang)
    page = (tmp_path / "r.html").read_text(encoding="utf-8")
    assert page.count('"answer":{"marks"') == 1 and page.count(above) == 1


# --- the 120 -----------------------------------------------------------------------------------------------------------------------------------

def test_a_hundred_and_twenty_step_responses(judge):
    """Random second-order steps - up and down, noisy, with a hole and missing values at the peak, from 1970, before 0, in three sizes of
    step - each under four requirements: every place and word against the samples themselves."""
    rng = np.random.default_rng(7)
    marks = 0

    def nums(s):
        return [float(x) for x in re.findall(NUM, strip(s))]
    for i in range(120):
        T0, dt, N = [0, 0, 1.7e9, -20][i % 4], [0.01, 0.05, 0.013][i % 3], 2000
        t = T0 + np.arange(N) * dt
        A = 10 ** rng.uniform(-2, 3) * rng.choice([-1, 1]); b = rng.uniform(-3, 3) * abs(A); ts = T0 + rng.uniform(0.5, 6); z = rng.uniform(0.1, 0.9); w = rng.uniform(2, 15)
        tau, wd = np.maximum(0, t - ts), w * np.sqrt(1 - z * z)
        r = 1 - np.exp(-z * w * tau) * (np.cos(wd * tau) + z / np.sqrt(1 - z * z) * np.sin(wd * tau))
        y = b + A * (1 if i % 5 else rng.uniform(0.9, 1.1)) * r + (i % 2) * rng.normal(0, abs(A) * 0.004, N); u = np.where(t < ts, b, b + A)
        if i % 6 == 0:
            k = np.argmax((y - b) * np.sign(A)); y[k - 2:k + 3] = np.nan
            keep = np.ones(N, bool); keep[700:760] = False
            t, y, u = t[keep], y[keep], u[keep]
        if i % 7 == 0:
            u = np.where(t > T0 + 15, b, u)
        up = i % 2
        mp, bp, by = float(rng.choice([0, 5, 10, 12.5, 33])), float(rng.choice([1, 2, 5])), round(rng.uniform(0.3, 8), 2)
        lim, ab = float("%.*g" % (int(rng.integers(2, 6)), b + A * rng.uniform(0.8, 1.2))), float("%.2g" % (abs(A) * rng.uniform(0.05, 1.2)))
        C = [{"kind": "overshoot", "signal": "y", "ref": "u", "max_pct": mp}, {"kind": "settle", "signal": "y", "ref": "u", "band_pct": bp, "by": by},
             {"signal": "y", ("hi" if up else "lo"): lim}, {"kind": "track", "signal": "y", "ref": "u", "abs": ab}]
        res, pages = judge(C, t=t, u=u, y=y)
        ok = np.isfinite(y)
        X, Y, target = t[ok], y[ok], u[-1]
        for page in pages:
            for m, j in zip(page["marks"], page["checks"]):
                marks += 1
                v, P, at = res[j], {q["type"]: q for q in m["parts"]}, (i, m["kind"], strip(page["head"]))
                fail = v["status"] == "fail"
                assert page["view"][0] < page["view"][1], at
                if "peak" in P:
                    assert Y[np.argmin(abs(X - P["peak"]["t"]))] == pytest.approx(P["peak"]["y"], rel=1e-9), at
                    assert page["view"][0] <= P["peak"]["t"] <= page["view"][1], at
                    said = nums(P["peak"]["text"])[0]
                if m["kind"] == "overshoot":
                    step = target - v["seen"]["start"]
                    assert P["level"]["y"] == pytest.approx(target + step * mp / 100, rel=1e-9), at
                    if "over" in P:
                        assert P["over"]["side"] == np.sign(step), at
                    if "peak" in P:
                        assert P["peak"]["t"] == X[np.argmax((Y - target) * np.sign(step))] and (said > mp) == fail, at
                elif m["kind"] == "settle":
                    out = np.flatnonzero(abs(Y - target) > v["seen"]["band"])
                    end = X[-1] if len(out) and out[-1] == len(X) - 1 else X[out[-1] + 1] if len(out) else X[0]
                    assert P["span"]["b"] == pytest.approx(end, rel=1e-12) and P["span"]["a"] == X[0] and P["span"]["tick"] == pytest.approx(X[0] + by), at
                    if v["value"] is not None:
                        assert (nums(P["span"]["text"])[0] > by) == fail, at
                elif m["kind"] == "range":
                    beyond = Y - lim if up else lim - Y
                    assert P["peak"]["t"] == X[np.argmax(beyond)] and ((said > lim) if up else (said < lim)) == fail, at
                else:
                    err = abs(Y - np.interp(X, t, u))
                    assert err.max() == pytest.approx(abs(P["peak"]["y"] - P["peak"]["from"])) and (said > ab) == fail, at
    assert marks > 440


# --- 12: an angle -------------------------------------------------------------------------------------------------------------------------------

def _north(judge, lag=5, **kw):
    """A turn through north, the whole circle and past it; the response `lag` samples late."""
    turn = lambda k: np.mod(300 + 1.2 * k, 360.0)                                                      # noqa: E731
    k = np.arange(1000)
    return judge([{"kind": "track", "signal": "yaw", "ref": "yaw_cmd", **kw}], **{"yaw_cmd [deg]": turn(k), "yaw [deg]": turn(k - lag)})


def test_a_heading_over_north_is_as_far_as_the_short_way_round(judge):
    res, pages = _north(judge, abs=10)                        # 5 samples of 1.2 deg late: 6 deg away, also where one says 359 and the other 1
    assert res[0]["status"] == "pass" and res[0]["value"] == pytest.approx(6)
    res, pages = _north(judge, abs=5)
    assert res[0]["value"] == pytest.approx(6) and "up to 6 deg" in pages[0]["head"]
    P = parts(pages[0])
    assert abs(P["peak"]["y"] - P["peak"]["from"]) == pytest.approx(6) and P["apart"]["period"] == 360


def test_what_is_no_angle_is_not_turned(judge):
    u = np.linspace(0, 350, 1000)
    res, _ = judge([{"kind": "track", "signal": "alt", "ref": "alt_cmd", "abs": 5}], alt_cmd=u, alt=np.where(T > 50, 0, u))
    assert res[0]["value"] == pytest.approx(350)


def test_the_report_fills_only_the_short_way_round(judge):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from app import answer_plot
    k = np.arange(1000)
    turn = lambda q: np.mod(300 + 1.2 * q, 360.0)                                                      # noqa: E731
    _, pages = _north(judge, abs=5)
    fig, ax = plt.subplots()
    try:
        ax.plot(T, turn(k - 5))
        answer_plot.draw(ax, {"answer": {"marks": pages[0]["marks"], "signal": 1, "ref": 0},
                              "signals": [{"x": T, "y": turn(k)}, {"x": T, "y": turn(k - 5)}]}, "light", lambda s: s, "#fff")
        tall = [float(np.ptp(q.vertices[:, 1])) if len(q.vertices) else 0.0 for c in ax.collections for q in c.get_paths() if c.get_zorder() == 1.5]
        assert tall and sum(tall) > 0
        for c in ax.collections:                              # no filled piece spans the circle between two samples
            for q in c.get_paths() if c.get_zorder() == 1.5 else []:
                x = q.vertices[:, 0]
                for x0 in np.unique(x):
                    assert np.ptp(q.vertices[x == x0, 1]) < 10
    finally:
        plt.close(fig)
