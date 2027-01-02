"""The largest gap as the map says it (svcore/track_gap.py): reference.compare's number, and the facts beside it. The measure: tools/measure_track_gap.py."""
import numpy as np
import pytest

from svcore import reference as rf, track_gap

M = 111_194.93
T = np.arange(0, 200, 0.1)


def _tr(n, e, t=T):
    return [np.array(t), 32 + np.asarray(n) / M, 35 + np.asarray(e) / M / np.cos(np.radians(32))]


def _way(t):
    return 300 * np.sin(t / 15), 300 * np.cos(t / 15)


def _gaps(a, b, kind="truth", heights=None):
    return track_gap.gaps({"obj": {"name": "ref"}, "track": a, "kind": kind, "why": None}, [({"name": "nav"}, b)], heights)[0]


def _pair(more=0.0):
    n, e = _way(T)
    return _tr(n, e), _tr(n + 0.3 * np.sin(T / 7) + more, e)


BUMP = 20 * np.exp(-((T - 110) / 5) ** 2)


def test_the_number_is_the_one_the_run_line_says():
    a, b = _pair(BUMP)
    o = {"name": "ref"}
    want = rf.compare({"obj": o, "track": a, "kind": "truth"}, [({"name": "nav"}, b)])["nav"][0]
    q = _gaps(a, b)
    assert (q["d"], q["t"]) == (want["max"], want["t"]) and q["d"] == pytest.approx(20, abs=0.5) and q["t"] == pytest.approx(110, abs=1)
    assert not q["far"] and q["shift"] is None and q["shared"] is None and q["height"] is None and not q["upright"]


@pytest.mark.parametrize("who", [0, 1])
@pytest.mark.parametrize("at", [2, 700, 1997])
def test_a_wild_sample_is_said_beside_the_gap(who, at):
    two = _pair(BUMP)
    two[who][1][at] += 800 / M
    q = _gaps(*two)
    assert q["d"] == pytest.approx(20, abs=0.5)
    assert [(f["of"], f["n"], f["t"]) for f in q["far"]] == [(("ref", "nav")[who], 1, pytest.approx(T[at]))] and q["far"][0]["d"] == pytest.approx(800, rel=0.02)


@pytest.mark.parametrize("who", [0, 1])
@pytest.mark.parametrize("at", [0, 1999])
def test_at_an_end_nothing_shows_that_it_came_back(who, at):
    two = _pair(BUMP)
    two[who][1][at] += 800 / M
    q = _gaps(*two)
    assert q["d"] == pytest.approx(800, rel=0.02) and q["t"] == pytest.approx(T[at]) and not q["far"]


@pytest.mark.parametrize("late", [-6.0, 4.0])
def test_a_clock_that_is_off_is_said_and_the_number_stays(late):
    a, b = _pair()
    q = _gaps(a, [b[0] + late, *b[1:]])
    assert q["d"] > 30 and q["shift"]["s"] == pytest.approx(late, abs=0.1) and q["shift"]["left"] < 1.5
    straight = [_tr(20 * T, 0 * T), _tr(20 * T + 50, 0 * T)]              # 50 m ahead, or 2.5 s: nobody can tell
    assert _gaps(*straight)["shift"] is None


def test_only_the_time_they_share_and_nothing_from_a_hole():
    a, b = _pair(np.where((T > 90) & (T < 130), 500.0, 0.0))
    keep = (T < 88) | (T > 132)
    q = _gaps([x[keep] for x in a], b)
    assert q["d"] < 1 and q["shared"] == pytest.approx(0.78, abs=0.01)


def test_a_height_is_named_only_where_it_is_the_larger_gap():
    a, b = _pair(BUMP)
    h = lambda more: {"ref": (T, 100 + 0 * T), "nav": (T, 100 + 0.2 * np.sin(T) + more)}          # noqa: E731
    assert _gaps(a, b, heights=h(5))["height"] is None and _gaps(a, b, heights=h(5))["upright"]
    q = _gaps(a, b, heights=h(-3 * BUMP[::-1]))["height"]
    assert q["max"] == pytest.approx(-60, abs=0.5) and q["t"] == pytest.approx(90, abs=1) and q["all"] is None
    assert _gaps(a, b, heights=h(40))["height"]["all"] == pytest.approx(40, abs=0.2)


def test_a_place_held_until_the_next_is_one_sample():
    a, b = _pair(BUMP)
    k = np.arange(len(T)) // 10 * 10
    b[1][500] += 800 / M
    q = _gaps(a, [b[0], b[1][k], b[2][k]])
    assert [(f["n"], f["t"]) for f in q["far"]] == [(1, pytest.approx(50))] and q["d"] < 45


def _seen(tmp_path, tracks, **more):
    """`tracks`: {name: (class, m north of the start)} in one file, or (file, class, m north)."""
    from app.gap_seen import seen
    from app.store import Store
    st, files, ask = Store(), {}, []
    for name, q in tracks.items():
        files.setdefault(q[0] if len(q) == 3 else "one", []).append((name, *q[-2:]))
    for f, of in files.items():
        tr = {n: _tr(_way(T)[0] + up, _way(T)[1]) for n, _c, up in of}
        p = tmp_path / f"{f}.csv"
        np.savetxt(p, np.c_[tuple([T] + [v for n in tr for v in tr[n][1:]])], delimiter=",", comments="", fmt="%.9f", header="Time," + ",".join(f"{n}.lat,{n}.lon" for n in tr))
        st.open_file(str(p))
        rid = list(st.runs)[-1]
        ask += [{"id": n, "name": n, "run": rid, "cls": c, "lat": f"{rid}/{n}.lat", "lon": f"{rid}/{n}.lon"} for n, c, _up in of]
    return [(g["id"], g["of"], round(g["d"])) for g in seen(st, ask, **more)]


def test_only_tracks_of_one_vehicle(tmp_path):
    assert _seen(tmp_path, {"a": ("x", "other", 0), "b": ("y", "other", 150)}, reference="a", compared="b") == []
    assert _seen(tmp_path, {"truth": ("x2", "truth", 0), "nav": ("y2", "navigation", 150)}, reference="truth") == []
    assert _seen(tmp_path, {"truth": ("truth", 0)}) == []
    # two vehicles in one recording: each with the truth it goes with
    assert sorted(_seen(tmp_path, {"lead.t": ("truth", 0), "wing.t": ("truth", 2000), "lead.n": ("navigation", 3), "wing.n": ("navigation", 2005)})) == [("lead.n", "lead.t", 3), ("wing.n", "wing.t", 5)]
    # the truth in one file, the navigation in another
    assert _seen(tmp_path, {"sim": ("s", "truth", 0), "ins": ("n", "navigation", 7)}, reference="sim") == [("ins", "sim", 7)]
