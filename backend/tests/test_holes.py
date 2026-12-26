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


def test_what_is_no_hole():
    """A slow signal, one of long steps by its nature (values logged when they change), jitter, a lost sample or two."""
    rng = np.random.default_rng(3)
    assert not len(holes(np.arange(0, 600, 10.0)))
    assert not len(holes(np.cumsum(rng.exponential(1.0, 3000))))
    assert not len(holes(np.delete(np.arange(0, 60, 0.1), [100, 101, 300])))
    held = np.r_[np.arange(0, 5, 0.1), np.arange(50, 55, 0.1)]                   # a state: in force until the next one
    x, v, _ = decimate_for_view(held, np.r_[np.zeros(50), np.ones(50)], None, 4000, held=True)
    assert np.isfinite(v).all() and len(x) == 100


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
    from app.routes.analysis import ObjectTrackRequest, track_of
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
