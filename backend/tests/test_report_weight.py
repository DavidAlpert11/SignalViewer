"""REV B6: a report page writes a repeated thing once - the time column several signals share, a map tile that is the
same picture under many keys, a Sweeps table's column names - and every value is still there."""
import base64
import json
import re

import numpy as np

from app import mapimage, report


def _col(a):
    return base64.b64encode(np.asarray(a, dtype=np.float64).tobytes()).decode()


def test_a_time_column_shared_by_signals_is_written_once():
    t, u = _col(np.arange(100.0)), _col(np.arange(50.0))
    sig = lambda x: {"label": "s", "y": "AAAA", "x": x, "levels": [{"x": x, "y": "AAAA", "n": 100}]}
    payload = {"tabs": [{"name": "", "plots": [{"signals": [sig(t), sig(t)]}, {"signals": [sig(u)]}]}]}
    before = json.dumps(payload)
    out = report.shared_times(payload)
    assert json.dumps(payload) == before                          # the payload given is not changed
    assert out["xs"] == [t, u]
    s0, s1 = out["tabs"][0]["plots"][0]["signals"]
    assert "x" not in s0 and s0["xr"] == 0 and s0["levels"][0]["xr"] == 0 and s1["levels"][0]["xr"] == 0
    assert out["tabs"][0]["plots"][1]["signals"][0]["xr"] == 1 and out["tabs"][0]["plots"][1]["signals"][0]["levels"][0]["xr"] == 1
    one = {"tabs": [{"name": "", "plots": [{"signals": [sig(t)]}]}]}
    assert report.shared_times({"tabs": [{"plots": [{"signals": [{"x": t, "y": "A"}]}]}]})["tabs"][0]["plots"][0]["signals"][0]["x"] == t
    assert report.shared_times(one)["xs"] == [t]                  # a signal's own level and itself share it too


def test_a_map_tile_seen_twice_is_one_picture():
    sea, land = "data:image/jpeg;base64,AAAA", "data:image/jpeg;base64,BBBB"
    out = mapimage._shared_pictures({"light": {"1/0/0": sea, "1/0/1": sea, "1/1/0": land}, "dark": {"1/0/0": sea}})
    assert out["pics"] == [sea, land]
    assert out["tiles"] == {"light": {"1/0/0": 0, "1/0/1": 0, "1/1/0": 1}, "dark": {"1/0/0": 0}}


def test_the_page_reads_both_kinds():
    js = open(report.os.path.join(report.ASSETS, "viewer.js"), encoding="utf-8").read()
    assert "R.xs[o.xr]" in js
    page = open(report.os.path.join(report.ASSETS, "map.html"), encoding="utf-8").read()
    assert re.search(r"D\.pics\[src\]", page) and 'typeof src !== "number"' in page
