"""The curves of *Why did this signal jump here?* (svcore/spread.py): no point is left out, nothing is drawn that was not measured, and an angle that passed the end of
its turn is no leap. The answers were written before the first run."""
import numpy as np
import pytest

from svcore import spread as P
from svcore.investigate import Source


def src_of(t, y, unit=None, held=False):
    return Source(signal=lambda i: (t, y), signals=lambda r: {"S": None}, unit=lambda i: unit, discrete=lambda i: held)


def own(c):
    return np.array(c["t"]), np.array([np.nan if v is None else v for v in c["y"]])


@pytest.mark.parametrize("n", [500, 20_000, 1_000_000])
@pytest.mark.parametrize("where", [.1, .5, .5003, .9])
def test_one_wild_sample_is_drawn_in_the_row_and_in_what_is_laid_behind(n, where):
    t, y = np.arange(n) / 1000.0, np.random.default_rng(3).normal(0, 1, n)
    at, k = t[n // 2], int(where * n)
    y[k] = 1e4
    y[k - 3] = -1e4
    half = float(t[-1]) / 2
    c = P.curves(src_of(t, y), ["r/S"], at, [float(t[n // 2 + 7])], -half, half, 300)["rows"]["r/S"]
    for p, zero in ((c["own"], at), (c["behind"][0], t[n // 2 + 7])):
        x, v = own(p)
        assert np.nanmax(v) == 1e4 and np.nanmin(v) == -1e4
        assert abs(x[np.nanargmax(v)] + zero - t[k]) < 1e-4
        assert len(x) < 1400


def test_very_many_others_say_how_many_and_still_lose_no_sample():
    t, y = np.arange(200_000) / 1000.0, np.zeros(200_000)
    others = [float(x) for x in range(5, 195)]
    y[100_040] = 7.0                                                       # 40 ms after the jump at 100
    c = P.curves(src_of(t, y), ["r/S"], 100.0, [x for x in others if x != 100.0], -1.0, 1.0, 1000)
    assert len(c["drawn"]) == P.MOST and c["drawn"] == sorted(c["drawn"]) and max(abs(x - 100.0) for x in c["drawn"]) == 20
    b = dict(zip(c["drawn"], c["rows"]["r/S"]["behind"]))
    assert max(own(b[99.0])[1]) == 0 and max(own(b[101.0])[1]) == 7.0 and max(own(c["rows"]["r/S"]["own"])[1]) == 7.0      # (101 - .96: inside its window)


def test_the_line_reaches_both_edges_and_breaks_in_a_hole():
    t = np.r_[np.arange(0, 10, .1), np.arange(20, 40, .1)]
    y = np.random.default_rng(4).normal(0, 1, len(t))                       # (a steady ramp would be one written only when it changes: svcore/holes.py)
    x, v = own(P.curves(src_of(t, y), ["r/S"], 21.0, [], -5.0, 2.05, 500)["rows"]["r/S"]["own"])
    assert x[0] <= -5.0 and x[-1] >= 2.05
    i = int(np.flatnonzero(np.isnan(v))[0])
    assert x[i - 1] == pytest.approx(9.9 - 21) and x[i + 1] == pytest.approx(-1.0)
    # a window wholly in the hole: the two ends and nothing between them; a state is held over it
    x, v = own(P.curves(src_of(t, y), ["r/S"], 15.0, [], -2.0, 2.0, 500)["rows"]["r/S"]["own"])
    assert np.isnan(v).sum() == 1 and len(v) == 3
    assert not np.isnan(own(P.curves(src_of(t, np.round(y / 100), held=True), ["r/S"], 15.0, [], -2.0, 2.0, 500)["rows"]["r/S"]["own"])[1]).any()


@pytest.mark.parametrize("unit,full", [("deg", 360.0), ("rad", 2 * np.pi), (None, 360.0)])
def test_an_angle_that_goes_round_is_no_leap_and_lies_where_it_was_recorded(unit, full):
    t = np.arange(6000) / 100.0
    y = ((t * .05 + .45) % 1 - .5) * full                                  # three turns; it passes its end at 11, 31 and 51 s
    c = P.curves(src_of(t, y, unit), ["r/S"], 30.9, [11.0, 50.0], -3.0, 3.0, 400)["rows"]["r/S"]
    x, v = own(c["own"])
    assert c["turn"] == pytest.approx(full) and np.abs(np.diff(v)).max() < .02 * full
    assert c["own"]["level"] == pytest.approx(y[3090], abs=1e-4 * full)
    for p in c["behind"]:
        assert np.abs(np.diff(own(p)[1])).max() < .02 * full and abs(p["level"] - c["own"]["level"]) <= .5 * full + 1e-6
    # as wide as a turn and in another unit: it is what it is
    assert P.curves(src_of(t, y, "m"), ["r/S"], 30.9, [], -3.0, 3.0, 400)["rows"]["r/S"]["turn"] is None


def test_empty_samples_and_a_signal_outside_the_window():
    t, y = np.arange(100.0), np.full(100, np.nan)
    c = P.curves(src_of(t, y), ["r/S"], 50.0, [], -5.0, 5.0, 100)["rows"]["r/S"]["own"]
    assert c["level"] is None and all(v is None for v in c["y"])
    c = P.curves(src_of(t, np.arange(100.0)), ["r/S"], 500.0, [], -5.0, 5.0, 100)["rows"]["r/S"]["own"]
    assert c["level"] == 99.0 and len(c["t"]) <= 1


def test_the_route_says_what_is_wrong():
    from fastapi.testclient import TestClient

    from app.main import app
    with TestClient(app) as web:
        ask = {"ids": ["none/S"], "at": 1.0, "others": [], "a": -1.0, "b": 1.0}
        assert web.post("/api/jumphere/curves", json=ask).status_code == 404
        assert web.post("/api/jumphere/curves", json={**ask, "b": -2.0}).status_code == 400
