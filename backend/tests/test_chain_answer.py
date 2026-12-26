"""WA-6: a run's bottom line (svcore/chain_answer.py), on synthetic tracks whose truth is known and on the shipped example."""
import csv
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore import chain, chain_answer as ca, objects  # noqa: E402

M = 1 / 111194.9
T = np.arange(0, 100, 0.1)


def _obj(name, cls, aim=None):
    return {"name": name, "cls": cls, "pos": "lla", "picks": {k: {"id": f"r/{name}.{k}"} for k in ("lat", "lon")}, **({"aim": aim} if aim else {})}


def _data(**tracks):
    """name -> (north, east) in metres on T"""
    return {f"r/{n}.{k}": (T, 32.0 + v * M if k == "lat" else 35.0 + v * M / np.cos(np.radians(32.0)))
            for n, ne in tracks.items() for k, v in zip(("lat", "lon"), ne)}


def _answer(d, nav=("ins",), truth="6dof", gps=None, target=None):
    p = {"truth": _obj(truth, "truth") if truth else None, "navigation": [_obj(n, "navigation") for n in nav],
         "receivers": [_obj(gps, "receiver")] if gps else [], "targets": [_obj(target, "other", "target")] if target else [], "waypoints": []}
    return ca.answer(p, lambda i: d[i], list(d), {})


def test_the_gap_in_metres_in_seconds_of_flight_and_against_the_gnss():
    r = np.random.default_rng(1)
    north = 20 * T                                                      # 20 m/s
    drift = np.where((T > 60) & (T < 70), 30 * (T - 60) / 10, 0)
    late = 20 * (T - 0.5)                                               # a receiver half a second late, 2 m of noise
    a = _answer(_data(**{"6dof": (north, 0 * T), "ins": (north, drift), "gps": (late + r.normal(0, 2, T.size), r.normal(0, 2, T.size))}), gps="gps")
    n = a["nav"][0]
    assert n["max"] == pytest.approx(29.7, abs=0.2) and n["t"] == pytest.approx(69.9, abs=0.05)
    assert n["seconds"] == pytest.approx(1.5, abs=0.05)
    assert a["gnss"]["lag"] == pytest.approx(0.5, abs=0.06)               # the delay is no noise: it stood 10 m behind
    assert a["gnss"]["m"] == pytest.approx(2 * 1.177, rel=0.1)            # the median of a 2-D Gaussian of 2 m
    assert n["times"] == pytest.approx(n["max"] / a["gnss"]["m"])


def test_still_closing_or_passed():
    d = _data(**{"6dof": (20 * T, 0 * T), "tgt": (np.full(T.size, 2030.0), 0 * T)})
    e = _answer(d, nav=(), target="tgt")["end"]
    assert e["closing"] and e["d"] == pytest.approx(32, abs=0.5)
    d = _data(**{"6dof": (20 * T, 0 * T), "tgt": (np.full(T.size, 1000.0), 0 * T + 7)})
    e = _answer(d, nav=(), target="tgt")["end"]
    assert not e["closing"] and e["d"] == pytest.approx(7, abs=0.1) and e["t"] == pytest.approx(50, abs=0.11)


def test_a_point_it_was_sent_along_from_the_start_is_not_reached():
    """INS-L: a commanded place moves with the vehicle - "the closest to the target: 0 m" would say nothing"""
    d = _data(**{"6dof": (2 * T, np.where(T > 60, 3.0, 0)), "tgt": (2 * T + 0.6, 0 * T)})
    assert _answer(d, nav=(), target="tgt")["end"] is None


def test_a_real_flight_is_measured_against_its_gnss():
    a = _answer(_data(gps=(20 * T, 0 * T), ins=(20 * T, 0 * T + 4)), truth=None, gps="gps")
    assert (a["ref"], a["truth"], a["gnss"]) == ("gps", False, None) and a["nav"][0]["max"] == pytest.approx(4, abs=0.05)


@pytest.mark.parametrize("model", ["6dof", "sixdof"])
def test_the_example_guidance_believed_it_had_arrived(model):
    path = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "gnc_end_to_end", "mission_run.csv")
    rows = list(csv.reader(open(path, encoding="utf-8")))
    t = np.array([float(r[0]) for r in rows[1:]])
    d = {}
    for k, n in enumerate(rows[0][1:], 1):
        try:
            d["r/" + n.replace("6dof.", model + ".")] = (t, np.array([float(r[k]) if r[k] else np.nan for r in rows[1:]]))
        except ValueError:
            pass
    ids = list(d)
    p = chain.plan(ids, objects.detect([(i, i[2:]) for i in ids], "r", "r")["candidates"])
    a = ca.answer(p, lambda i: d[i], ids, {"guidance": {"elements": [{"why": [("wpMissed", {"k": 3, "d": 150.0, "t": 139.9})]}]}})
    assert a["ref"] == model and [n["name"] for n in a["nav"]] == ["ins", "ekf"]
    assert a["nav"][0]["max"] == pytest.approx(25.9, abs=0.1) and a["waypoint"]["believed"] == pytest.approx(2.5, abs=0.1)
    assert a["end"]["closing"] and a["end"]["d"] == pytest.approx(12, abs=0.1)
