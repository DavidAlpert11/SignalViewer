"""IN6: a navigation solution's own uncertainty (ins.pos_std) judged against its real error."""
import os

import numpy as np

from app.reportparts_chain import run_chain
from app.store import Store
from svcore import chain

BRIDGE = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "bridge_inspection")


def _lla(t, north_m):
    lat = 32.0 + np.degrees(north_m / chain.nc.R_EARTH)
    return [(t, lat), (t, np.full(len(t), 35.0)), (t, np.full(len(t), 100.0))]


def test_overconfident_pessimistic_and_right():
    t = np.linspace(0, 100, 1001)
    truth = _lla(t, np.zeros(len(t)))
    err = np.random.default_rng(1).normal(0, 2.0, len(t))           # the real error: 2 m sigma
    nav = _lla(t, err)
    assert chain.nav_consistency(truth, nav, (t, np.full(len(t), 2.0)))["verdict"] == "ok"
    assert chain.nav_consistency(truth, nav, (t, np.full(len(t), 0.3)))["verdict"] == "over"
    assert chain.nav_consistency(truth, nav, (t, np.full(len(t), 100.0)))["verdict"] == "under"


def _nav(r):
    found = []

    def walk(o):
        if isinstance(o, dict):
            if o.get("element") == "ins" and "numbers" in o:
                found.append(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(r)
    return found[0]


def test_the_bridge_example_field_filter_trusts_itself_too_much():
    s = Store()
    sim, field = (s.open_file(os.path.join(BRIDGE, f)).id for f in ("sim_run.csv", "field_test.csv"))
    ok = _nav(run_chain(s, sim, None, "en", series=True))
    assert ok["numbers"]["std"]["verdict"] == "ok"
    bad = _nav(run_chain(s, field, None, "en", series=True))
    assert bad["numbers"]["std"]["verdict"] == "over" and bad["status"] in ("doubt", "error")
    assert any(w[0] == "navStdOver" for w in bad["why"])
