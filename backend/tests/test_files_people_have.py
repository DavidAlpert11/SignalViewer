"""Before 1.63: files a person has that stopped the app, or were read wrongly without a word - an empty position cell, a foreign
site.json, names in quotes, a file set beside a recording after it was opened, recipes of 1.62 over a time without samples."""
import json
import os
import threading

import numpy as np
import pytest

from svcore import chain, chain_path, gaps, site
from svcore.analysis import compute
from svcore.csv_loader import lead_lines, load_csv
from svcore.site import origin_beside


def _nav(n=1200):
    t = np.arange(n) * 0.05
    return {"time": t, "nav.lat": 32 + t * 20 / 111320, "nav.lon": 35 + 0.0003 * np.sin(t / 10), "nav.alt": 500 + 0 * t,
            "wp.lat": 0 * t + 32.005, "wp.lon": 0 * t + 35.0, "wp.alt": 0 * t + 500}


def _write(p, cols):
    rows = zip(*cols.values())
    p.write_text(",".join(cols) + "\n" + "".join(",".join("" if not np.isfinite(v) else "%.9f" % v for v in r) + "\n" for r in rows))
    return str(p)


def _in_time(f, s=40):
    """f() in a thread: a walk that never ends fails the test instead of eating the machine's memory."""
    out = []
    th = threading.Thread(target=lambda: out.append(f()), daemon=True)
    th.start()
    th.join(s)
    assert out, "no answer"
    return out[0]


def test_a_course_with_holes_ends():
    t = np.arange(200) * 0.1
    c = np.linspace(0, 7, 200)
    c[90] = np.nan
    a = chain_path.turning_run(t, c)                       # (a NaN is equal to nothing: it walked on one sample for ever)
    assert a is not None and a[1] > a[0]


@pytest.mark.parametrize("bad", ["one cell", "ends early", "repeated stamps", "one sample"])
def test_the_path_is_judged_where_it_is_known(bad):
    c = _nav(1 if bad == "one sample" else 1200)
    t, la, lo = c["time"].copy(), c["nav.lat"].copy(), c["nav.lon"].copy()
    if bad == "one cell":
        la[700] = lo[700] = np.nan
    elif bad == "ends early":
        la[600:] = lo[600:] = np.nan
    elif bad == "repeated stamps":
        t[300:310] = t[300]
    wps = [{"t0": 0.0, "t1": 30.0, "lat": 32.002, "lon": 35.0}, {"t0": 30.0, "t1": 60.0, "lat": 32.005, "lon": 35.0}]
    r = chain.path_check([(t, la), (t, lo), (t, c["nav.alt"])], wps, [], dict(chain.DEFAULTS))
    json.dumps(r["legs"], allow_nan=False)
    assert bool(r["legs"]) == (bad != "one sample")
    if bad == "one cell":
        whole = chain.path_check([(c["time"], c["nav.lat"]), (c["time"], c["nav.lon"]), (c["time"], c["nav.alt"])], wps, [], dict(chain.DEFAULTS))
        assert [q["pass"] for q in r["legs"]] == pytest.approx([q["pass"] for q in whole["legs"]], rel=1e-3, abs=0.6)


def test_a_file_with_one_empty_cell_and_a_file_of_one_row_answer(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store
    c = _nav()
    c["nav.lat"][700] = c["nav.lon"][700] = np.nan
    cl = TestClient(app)
    for f in (_write(tmp_path / "hole.csv", c), _write(tmp_path / "one.csv", _nav(1))):
        lr = store.open_file(f)
        try:
            assert _in_time(lambda: cl.get(f"/api/runs/{lr.id}/line")).status_code == 200, f
        finally:
            store.remove(lr.id)


def test_links_of_one_sample():
    assert gaps.links(np.array([0.0]), []) == [] == gaps.links(np.zeros(5), [])


HEAD = {
    "a quoted name holds the comma": ('time,"pos, x",b', lambda k: f"{k / 10},{k},{k * 2}", ["pos, x", "b"]),
    "a quoted text holds the comma": ("time,a,msg", lambda k: f'{k / 10},{k},"x, y{k % 3}"', ["a", "msg"]),
    "the first rows are nearly empty": ("time,a,b,c,d,e,f,g", lambda k: f"{k / 10}" + (",,,,,,," if k < 4 else f",{k}" * 7), list("abcdefg")),
    "a clock, and sparse rows": ("timestamp,mode,a,b,c,d", lambda k: f"2026-01-05T10:00:{k:02d},AUTO" + (",,,," if k < 3 else f",{k}" * 4), ["mode", *"abcd"]),
}


@pytest.mark.parametrize("case", HEAD)
def test_the_first_line_stays_the_names(tmp_path, case):
    head, row, names = HEAD[case]
    p = tmp_path / "a.csv"
    p.write_text(head + "\n" + "\n".join(row(k) for k in range(50)) + "\n")
    assert lead_lines(str(p)) == (0, [])
    run = load_csv(str(p), [str(p)])
    assert list(run.signals) == names and len(run.time) == 50


def test_a_row_is_never_taken_for_names_that_do_not_fit(tmp_path):
    p = tmp_path / "a.csv"
    p.write_text("time,a\n" + "".join(f"{k / 10},{k},\n" for k in range(50)))
    assert lead_lines(str(p))[0] == 0


@pytest.mark.parametrize("doc", [{"points": 5}, {"structures": {"a": 1}}, {"structures": [{"points": 5, "top": 3}]}, {"models": "x"}, [1], 7])
def test_another_tools_site_file_stops_nothing(tmp_path, doc):
    from app.store import store
    (tmp_path / "site.json").write_text(json.dumps(doc))
    f = _write(tmp_path / "r.csv", {"time": np.arange(30) * 0.1, "x": np.arange(30.0)})
    with pytest.raises(site.SiteError):
        site.clean(doc)
    lr = store.open_file(f)
    try:
        assert store.describe(lr)["id"] == lr.id
    finally:
        store.remove(lr.id)


@pytest.mark.parametrize("said,alt", [("47.3921 N 9.6512 E 412 m", 412), ("47.3921 N 9.6512 E 412", 412), (": 47.3921, 9.6512, 412.5", 412.5), ("47.3921 N 9.6512 E", 0),
                                      ("47.3921 N 9.6512 E, 2026-01-05", 0), ("47.3921 N 9.6512 E, 10:20:30", 0), ("47.3921 N 9.6512 E 1000 ft", 304.8)])
def test_the_origins_height_is_read_with_no_unit_too(tmp_path, said, alt):
    p = tmp_path / "a.csv"
    p.write_text(f"# origin {said}\ntime,x,y\n" + "".join(f"{k / 10},{k},{k}\n" for k in range(50)))
    assert origin_beside(str(p))["at"] == pytest.approx([47.3921, 9.6512, alt])


def test_what_stands_out_follows_a_file_set_beside_it(tmp_path):
    from app import departures
    from app.store import store
    f = _write(tmp_path / "r.csv", _nav())
    lr = store.open_file(f)
    try:
        said = lambda: [q["id"] for q in departures.kept(store, lr.id)["items"]]      # noqa: E731
        before = said()
        d = 0.0002
        (tmp_path / "r.site.json").write_text(json.dumps({"structures": [{"name": "Tower", "top": 600, "base": 400,
            "points": [[32.005 - d, 35 - d], [32.005 - d, 35 + 2 * d], [32.005 + d, 35 + 2 * d], [32.005 + d, 35 - d]]}]}))
        assert said() != before
    finally:
        store.remove(lr.id)


def test_the_judged_time_follows_the_kind_chosen(tmp_path):
    from app.store import store
    from app.validity import active_window
    c = _nav()
    c["nav.alt"] = 500 + 100 * np.clip((c["time"] - 10) / 10, 0, 1)
    lr = store.open_file(_write(tmp_path / "r.csv", c))
    try:
        assert active_window(store, lr.id)["t0"] > 5
        store.drawn = [{"run": lr.id, "lat": f"{lr.id}/nav.lat", "kind": "vehicle"}]
        assert active_window(store, lr.id) is None
    finally:
        store.drawn = []
        store.remove(lr.id)


def test_a_recipe_of_1_62_keeps_its_numbers_over_a_hole(tmp_path):
    ta = np.arange(0, 60, 0.05)
    tb = np.r_[np.arange(0, 20, 0.05), np.arange(24, 60, 0.05)]
    a, b = (ta, np.full(len(ta), 2.0)), (tb, np.full(len(tb), 3.0))
    at = np.searchsorted(ta, 22.0)
    assert np.isnan(compute("add", [a, b], {})[1][at]) and np.isnan(compute("add", [a, b], {"holes": True})[1][at])
    for op, p in (("add", {}), ("sum", {"nan": "skip"}), ("expr", {"expr": "a + b", "vars": []})):
        if op != "expr":
            assert compute(op, [a, b], {**p, "holes": False})[1][at] == 5.0
    assert np.isnan(compute("add", [a, b], {})[1][at])      # and the next one is by its own rule again

    from app.store import store
    lr = store.open_file(_write(tmp_path / "r.csv", _nav()))
    try:
        src = [f"{lr.id}/nav.lat", f"{lr.id}/nav.lon"]
        old, new = store.add_derived("add", src, {}, "old", legacy=True), store.add_derived("add", src, {}, "new")
        assert (old.params["holes"], new.params["holes"]) == (False, True)
        again = store.add_derived("add", src, dict(new.params), "again", legacy=True)
        assert again.params["holes"] is True
        assert "holes" not in store.add_derived("abs", src[:1], {}).params
    finally:
        for n in list(store.derived):
            store.derived.pop(n)
        store.remove(lr.id)


def test_a_table_is_read_once_and_never_an_old_one(tmp_path, monkeypatch):
    """The tables of a study's rounds are asked for at every step: kept by what is written in them."""
    from svcore.sweep import io
    n = []
    real = io.read_table
    monkeypatch.setattr(io, "read_table", lambda *a, **k: n.append(1) or real(*a, **k))
    p = tmp_path / "round_1.csv"
    p.write_text("kp,wind,miss\n1,5,0.1\n2,5,n/a\n" + "".join(f"{k},5,0.{k}\n" for k in range(3, 10)))
    was = os.stat(p)
    a = io.read_any(str(p))
    a.loc[0, "miss"] = 99.0
    a.attrs["not_numbers"] = "spoilt"
    b = io.read_any(str(p))
    assert len(n) == 1 and b["miss"].iloc[0] == 0.1 and b.attrs["not_numbers"] != "spoilt"
    b.attrs["skipped"]["rows"] = 7
    assert io.read_any(str(p)).attrs["skipped"]["rows"] == 0
    p.write_text(p.read_text().replace("1,5,0.1", "1,5,0.3"))                  # the same length, the same time
    os.utime(p, ns=(was.st_atime_ns, was.st_mtime_ns))
    assert io.read_any(str(p))["miss"].iloc[0] == 0.3 and len(n) == 2
    io.read_any(str(p), {"cells": {"miss": "words"}})                  # read in another way: another table
    assert len(n) == 3
