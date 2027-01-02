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


def test_the_stamp_knows_other_samples_another_time_and_not_that_a_recording_went_on():
    t, y = np.arange(100_000) / 100.0, np.random.default_rng(6).normal(0, 1, 100_000)
    span = [400.0, 420.0]
    one = P.stamp(t, y, span)
    z = y.copy()
    z[41_000] += 1e-9
    later = np.r_[t, 1000 + np.arange(500) / 100.0], np.r_[y, np.ones(500)]
    assert P.stamp(*later, span) == one and P.stamp(t, y, [400.0, 420.0]) == one
    assert len({one, P.stamp(t, z, span), P.stamp(t + .5, y, span), P.stamp(t, 2 * y, span), P.stamp(t[:41_500], y[:41_500], span)}) == 5
    assert P.stamp(t, y, [5000.0, 6000.0]) == P.stamp(t[:0], y[:0], span)


def test_what_is_laid_behind_lies_on_the_start_of_the_row():
    t = np.arange(6000) / 100.0
    y = 100.0 * (t >= 20) + 3.0 * ((t >= 30) & (t < 31)) + 5.0 * ((t >= 10) & (t < 11))
    c = P.curves(src_of(t, y), ["r/S"], 30.0, [10.0], -1.0, 1.0, 300, quiet=-.02)["rows"]["r/S"]
    assert c["own"]["start"] == 100.0 and c["behind"][0]["start"] == 0.0
    # of a state, and where nothing is known of when it was quiet, none
    assert P.curves(src_of(t, y, held=True), ["r/S"], 30.0, [], -1.0, 1.0, 300, quiet=-.02)["rows"]["r/S"]["own"]["start"] is None
    assert P.curves(src_of(t, y), ["r/S"], 30.0, [], -1.0, 1.0, 300)["rows"]["r/S"]["own"]["start"] is None


def test_the_answer_and_the_curves_say_the_same_of_their_samples_until_the_file_is_another(tmp_path):
    from fastapi.testclient import TestClient

    from app.main import app
    path = tmp_path / "pair.csv"

    def write(at, n=4000):
        noise = np.random.default_rng(7).normal(0, .01, n)
        path.write_bytes(("Time,Cmd,Out\n" + "".join(f"{x:.2f},{float(x >= at - .5) + e:.5f},{3.0 * (x >= at) + e:.5f}\n" for x, e in zip(np.arange(n) / 100.0, noise))).encode())
    write(20.0)
    with TestClient(app) as web:
        run = web.post("/api/files/open", json={"paths": [str(path)]}).json()["opened"][0]["id"]
        ask = {"signal": f"{run}/Out", "a": 19.0, "b": 21.0, "runs": [run]}

        def pair():
            r = web.post("/api/jumphere", json=ask).json()
            return r, lambda: {i: v["read"] for i, v in web.post("/api/jumphere/curves", json={
                "ids": list(r["read"]["of"]), "at": 20.0, "a": -1.0, "b": 1.0, "span": r["read"]["span"]}).json()["rows"].items()}
        r, drawn = pair()
        assert r["jump"] and set(r["read"]["of"]) == {f"{run}/Out", f"{run}/Cmd"} and drawn() == r["read"]["of"]
        # the time of the file moved between the two: the curves say that they are of something else
        web.patch(f"/api/runs/{run}", json={"timeOffset": .25})
        assert drawn() != r["read"]["of"]
        web.patch(f"/api/runs/{run}", json={"timeOffset": 0})
        assert drawn() == r["read"]["of"]
        write(20.0, 5000)                                                 # it went on
        web.post(f"/api/runs/{run}/reload", json={})
        assert drawn() == r["read"]["of"]
        write(20.3)                                                       # another one in its place
        web.post(f"/api/runs/{run}/reload", json={})
        assert drawn() != r["read"]["of"]
        web.delete(f"/api/runs/{run}")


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


def test_the_command_says_one_sample_and_not_none(tmp_path, capsys):
    from signalviewer.cli import main
    path = tmp_path / "one.csv"
    path.write_bytes(b"Time,S\n5,3\n")
    assert main(["changed", str(path), "--from", "4", "--to", "6", "--about", "S"]) == 3
    assert "S has one sample here: too little to tell a jump." in capsys.readouterr().out
    # (a stretch the recording does not reach is a wrong request, as of any signal)
    assert main(["changed", str(path), "--from", "7", "--to", "8", "--about", "S"]) == 1
    assert "one sample" not in "".join(capsys.readouterr())
