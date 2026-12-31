"""A gap in a signal is a gap in every drawing, and nothing is read inside it (nothing drawn that was not measured): the
display points of the screen and the report, the cursor, two signals put on one time, a track on the map."""
import base64
import re

import numpy as np
import pytest

from app.store import Store
from svcore.decimate import decimate_for_view, interp_at
from svcore.holes import holes, silent


def _line(rng, hz, a, b, end, said):
    """A noisy signal of `hz` with no samples between a and b; `said`: the file wrote empty cells there."""
    t = np.arange(0, end, 1 / hz) + rng.uniform(0, 0.2 / hz, int(end * hz + 0.5))[: len(np.arange(0, end, 1 / hz))]
    y = 100 + np.cumsum(rng.normal(0, 0.05, len(t)))
    out = (t > a) & (t < b)
    if said:
        y[out] = np.nan
        return t, y
    return t[~out], y[~out]


@pytest.mark.parametrize("seed", range(12))
def test_no_line_and_no_value_across_a_hole(seed):
    rng = np.random.default_rng(seed)
    hz, end = float(rng.choice([1, 5, 50, 400])), 400.0
    a = float(rng.uniform(50, 200)); b = a + float(rng.uniform(15 / hz + 1, 120))
    t, y = _line(rng, hz, a, b, end, bool(seed % 2))
    ok = np.isfinite(y)
    x0, x1 = t[ok & (t <= a)][-1], t[ok & (t >= b)][0]
    for n in (300, 4000, 0):
        for view in (None, [a - 5, b + 5], [(a + b) / 2 - 1, (a + b) / 2 + 1]):
            x, v, _ = decimate_for_view(t, y, view, n)
            i, j = np.flatnonzero(np.isfinite(v) & (x <= x0))[-1], np.flatnonzero(np.isfinite(v) & (x >= x1))[0]
            assert np.isnan(v[i + 1: j]).any() and j > i + 1, "a line is drawn where nothing was measured"
            assert (np.diff(x) >= 0).all()
            if not seed % 2:
                assert x[i] == x0 and x[j] == x1, "the last sample before the hole and the first after it are drawn"
    for q in np.linspace(x0, x1, 9)[1:-1]:
        v = interp_at(t, y, float(q))
        assert v is None or not np.isfinite(v)
    assert interp_at(t, y, float(x0)) == pytest.approx(float(y[ok & (t <= a)][-1]))


def _on_change(t, v, dead):
    """What a node sends that sends a value only when it moved by `dead`."""
    keep, last = [], None
    for i, x in enumerate(v):
        if last is None or abs(x - last) >= dead:
            keep.append(i)
            last = x
    return t[keep], v[keep]


@pytest.mark.parametrize("seed", range(8))
def test_what_is_no_hole(seed):
    """Slow, irregular, in bursts or on change by design: none of it is a hole."""
    rng = np.random.default_rng(seed)
    t = np.arange(0, 1200, 0.02)
    walk = np.cumsum(rng.normal(0, 0.02, len(t)))
    # it moves for some seconds, then stands for up to a few minutes, again and again
    go = np.interp(t, np.arange(0, 1201, 40.0), np.cumsum(np.where(np.arange(31) % 3 == 0, rng.uniform(5, 40, 31), 0.0)))
    minute = np.arange(0, 7200, 60.0)
    kept = {
        "every ten seconds": (np.arange(0, 600, 10.0), None), "once a minute": (minute, rng.normal(0, 1, len(minute))),
        "as things happen": (np.cumsum(rng.exponential(1.0, 3000)), None), "a message now and then": (np.sort(rng.uniform(0, 3600, 60)), None),
        "a lost sample or two": (np.delete(np.arange(0, 60, 0.1), [100, 101, 300]), None),
        "1 kHz with jitter": (np.cumsum(rng.uniform(0.0005, 0.0015, 60_000)), None),
        "sent on change, in steps": _on_change(t, np.round(go), 1.0), "sent on change, with a deadband": _on_change(t, go + 0.001 * walk, 0.25),
        "a packet every second": ((np.arange(0, 300)[:, None] + np.arange(60) * 8.7e-5).ravel(), rng.integers(0, 256, 18_000).astype(float)),
        "a table of runs": (np.repeat(np.arange(0, 6, 0.5), 60), None)}
    for what, (x, y) in kept.items():
        assert not len(holes(x, y)), what
        assert not len(holes(x, rng.normal(0, 1, len(x)) if y is None else y)), what
    held = np.r_[np.arange(0, 5, 0.1), np.arange(50, 55, 0.1)]                   # a state: in force until the next one
    x, v, _ = decimate_for_view(held, np.r_[np.zeros(50), np.ones(50)], None, 4000, held=True)
    assert np.isfinite(v).all() and len(x) == 100


@pytest.mark.parametrize("seed", range(8))
def test_a_slow_receiver_beside_a_fast_sensor(seed):
    """1 kHz beside 5 Hz in one table: the empty cells of the slow one are its rate; its lost fix is a hole, also of a receiver
    that stands still, and of one whose values are rounded."""
    rng = np.random.default_rng(seed)
    t = np.arange(0, 120, 0.001)
    a, b = 40.0 + rng.uniform(0, 5), 60.0 + rng.uniform(0, 20)
    for fast, v in (("noisy", rng.normal(0, 1, len(t))), ("rounded", np.round(rng.normal(100, 2, len(t)), 1)), ("a drive", t * 3 + rng.normal(0, 0.5, len(t)))):
        y = np.where(np.arange(len(t)) % 200 == 0, v, np.nan)
        assert not len(holes(t, y)), fast
        h = holes(t, np.where((t > a) & (t < b), np.nan, y))
        assert len(h) == 1 and h[0][0] == pytest.approx(a, abs=0.21) and h[0][1] == pytest.approx(b, abs=0.21), fast
        assert not len(holes(t, v))


def _recording(tmp_path, a=40.0, b=60.0):
    """A table of 50 Hz with a 5 Hz receiver in it, without a fix between a and b."""
    t = np.arange(0, 100, 0.02)
    lat, lon, alt = 47.0 + t * 1e-4, 8.0 + t * 1e-4 * np.sin(t / 30), 500 + 3 * np.sin(t)
    rows = ["time,phys.lat,phys.lon,phys.alt,gnss.lat,gnss.lon,gnss.alt"]
    for i, x in enumerate(t):
        g = f"{lat[i]:.7f},{lon[i]:.7f},{alt[i]:.2f}" if i % 10 == 0 and not a < x < b else ",,"
        rows.append(f"{x:.2f},{lat[i]:.7f},{lon[i]:.7f},{alt[i]:.2f},{g}")
    p = tmp_path / "receiver.csv"
    p.write_text("\n".join(rows))
    st = Store()
    return st, st.open_file(str(p)).id


def test_the_page_and_the_track(tmp_path):
    from app import scene3d
    from app.report import plot_data
    from app.objecttrack import ObjectTrackRequest, track_of
    st, rid = _recording(tmp_path)
    d = plot_data(st, {"mode": "time", "signals": [{"id": f"{rid}/gnss.alt"}, {"id": f"{rid}/phys.alt"}]}, True)
    lv = d["signals"][0]["levels"][0]
    x, y = np.frombuffer(base64.b64decode(lv["x"])), np.frombuffer(base64.b64decode(lv["y"]), np.float32)
    assert np.isnan(y[(x > 40) & (x < 60)]).any()

    tr = track_of(st, ObjectTrackRequest(lat=f"{rid}/gnss.lat", lon=f"{rid}/gnss.lon", alt=f"{rid}/gnss.alt"))
    f = lambda k, ty=np.float64: np.frombuffer(base64.b64decode(tr[k]), ty)      # noqa: E731
    k = (f("t") > 40.01) & (f("t") < 59.99)
    assert k.any() and np.isnan(f("lat")[k]).all() and np.isnan(f("course", np.float32)[k]).all()
    assert np.isfinite(f("course", np.float32)[~k]).all()

    sd = scene3d.scene_data(st, {"mode": "3d", "scene": {"objects": [{"name": n, "lat": f"{rid}/{n}.lat", "lon": f"{rid}/{n}.lon", "alt": f"{rid}/{n}.alt"}
                                                                     for n in ("phys", "gnss")]}})
    by = {o["name"]: o for o in sd["objects"]}
    assert not len(by["phys"]["cuts"]) and len(by["gnss"]["cuts"]) == 1
    c = int(by["gnss"]["cuts"][0])
    assert by["gnss"]["t"][c] == pytest.approx(40.0, abs=0.21) and by["gnss"]["t"][c + 1] == pytest.approx(60.0, abs=0.21)
    assert np.isnan(scene3d._cut(by["gnss"], slice(None), by["gnss"]["e"])[0][c + 1])
    assert re.search(r'"cuts": ?\[%d\]' % c, scene3d.build_html(sd))


def test_the_time_without_samples_is_not_also_a_bad_value(tmp_path):
    from svcore import autocheck
    st, rid = _recording(tmp_path)
    got = {f["code"]: f for f in autocheck.scan(st.get(rid).run)}
    assert "nonFinite" not in got and got["noSamples"]["vals"]["s"] == pytest.approx(20.0, abs=0.3)
    t, y = (np.asarray(v) for v in st.signal(f"{rid}/gnss.alt"))
    assert silent(t, y, 0.0, 100.0) == ((40.0, 60.0),)


def test_two_signals_on_one_time_have_no_value_in_the_others_hole():
    from svcore.analysis import align_to
    from svcore.chain_nav import on
    t = np.arange(0, 100, 0.1)
    s = np.delete(t, np.flatnonzero((t > 30) & (t < 50)))
    for v in (align_to(t, s, s, "linear"), align_to(t, s, s, "nearest"), on(t, (s, s))):
        assert np.isnan(v[(t > 30.01) & (t < 49.99)]).all() and np.isfinite(v[(t <= 30) | (t > 50)]).all()


def test_a_sample_alone_inside_a_long_gap_is_drawn(tmp_path):
    """The other side of the same rule: no point is left out. One fix came in the middle of the time without any."""
    import matplotlib
    matplotlib.use("Agg")
    from app import report, scene3d
    from app.objecttrack import ObjectTrackRequest, track_of
    from svcore.analysis import xy_pair
    t = np.arange(0, 4000, 0.2)
    one = int(np.flatnonzero(t >= 2000)[0])
    keep = (t < 1000) | (t > 3000)
    keep[one] = True
    t = t[keep]
    y = np.sin(t / 50)
    at = float(t[np.flatnonzero(t >= 1999)[0]])
    y[t == at] = 9.0                                      # and it is the largest there is
    for n in (300, 4000, 0):
        for view in (None, [1500.0, 2500.0]):
            x, v, _ = decimate_for_view(t, y, view, n)
            i = int(np.flatnonzero(x == at)[0])
            assert v[i] == 9.0 and np.isnan(v[i - 1]) and np.isnan(v[i + 1])
    assert interp_at(t, y, at) == 9.0 and interp_at(t, y, at + 1) is None
    for a, b in (xy_pair(t, t, t, y, "linear", points=500), xy_pair(t, y, t, t, "linear", points=500)):
        i = int(np.flatnonzero((a == 9.0) | (b == 9.0))[0])
        assert np.isnan(a[i - 1]) and np.isnan(a[i + 1])

    p = tmp_path / "lone.csv"
    p.write_text("time,lat,lon,alt\n" + "".join(f"{a:.1f},{47 + a * 1e-6:.7f},{8 + a * 1e-6:.7f},{500 + b:.3f}\n" for a, b in zip(t, y)))
    st = Store()
    rid = st.open_file(str(p)).id
    ids = {k: f"{rid}/{k}" for k in ("lat", "lon", "alt")}
    tr = track_of(st, ObjectTrackRequest(**ids, points=300))
    tt, la = (np.frombuffer(base64.b64decode(tr[k])) for k in ("t", "lat"))
    i = int(np.flatnonzero(tt == at)[0])
    assert np.isfinite(la[i]) and np.isnan(la[i - 1]) and np.isnan(la[i + 1])
    sd = scene3d.scene_data(st, {"mode": "3d", "scene": {"objects": [{"name": "o", **ids}]}})
    o = sd["objects"][0]
    assert [float(o["t"][k]) for k in scene3d._alone(o)] == [at]
    assert '"cuts":' in scene3d.build_html(sd).replace('"cuts": ', '"cuts":')
    ax = matplotlib.pyplot.figure().gca()
    d = report.plot_data(st, {"mode": "time", "signals": [{"id": ids["alt"]}]}, False)["signals"][0]
    report._alone(ax, d["x"], d["y"], d)
    assert [list(q.get_xdata()) for q in ax.lines] == [[at]]


def test_the_height_profile_stops_there_too():
    from app.heightprofile import profile
    t = np.delete(np.arange(0, 100, 0.2), np.arange(200, 300))
    for n in (800, 60):
        p = profile(t, 47 + t * 1e-4, 8 + t * 1e-4, 1500 + np.sin(t), n=n)
        i = next(k for k, x in enumerate(p["t"]) if 40 < x < 59.9)
        assert p["alt"][i] is None and p["ground"][i] is None and None not in p["alt"][:i] + p["alt"][i + 1:]
        assert p["t"][i - 1] == pytest.approx(39.8) and p["t"][i + 1] == pytest.approx(60.0) and p["d"] == sorted(p["d"])


def test_a_memory_mapped_column_is_searched_once_and_forgotten_with_its_file(tmp_path, monkeypatch):
    """ACCURACY time T3: np.asarray makes a new view of a memory map each call, so the answer was worked out at every zoom."""
    import gc

    from svcore import holes as module
    t = np.r_[np.arange(0, 10, 0.01), np.arange(20, 30, 0.01)]
    np.save(tmp_path / "m.npy", np.c_[t, np.sin(t)])
    calls = []
    real = module._find
    monkeypatch.setattr(module, "_find", lambda *a, **k: calls.append(1) or real(*a, **k))
    mat = np.load(tmp_path / "m.npy", mmap_mode="r")
    for _ in range(3):
        got = module.holes(mat[:, 0], mat[:, 1])
    assert len(calls) == 1 and got.tolist() == [[t[999], t[1000]]]
    assert len(module.holes(mat[:500, 0], mat[:500, 1])) == 0 and len(calls) == 2      # other samples, its own answer
    del mat
    gc.collect()
    np.save(tmp_path / "m.npy", np.c_[np.arange(0, 20, 0.01), np.zeros(2000)])       # read again: nothing of the old
    again = np.load(tmp_path / "m.npy", mmap_mode="r")
    assert len(module.holes(again[:, 0], again[:, 1])) == 0 and len(calls) == 3
