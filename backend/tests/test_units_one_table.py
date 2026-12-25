"""NC2-E: the units the app converts in the page and on the server are one table's worth: the same families, the same numbers.
And a name's ending says its unit whatever the file (.mat, .parquet), for the units a rig writes."""
import os
import re

import numpy as np
import pytest

from svcore import units as un

TS = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "src", "units.ts")
BASE = {"accel": "m/s²", "coord": None}


def _page():
    text = open(TS, encoding="utf-8").read()
    body = text[text.index("const FAMILY"):text.index("const GROUPS")]
    for fam, rows in re.findall(r"^  (\w+): (\[\[.*?\]\]),$", body, re.S | re.M):
        yield fam, [(u, float(k), float(z or 0)) for u, k, z in re.findall(r'\["([^"]+)", ([\d.e-]+)(?:, ([\d.]+))?\]', rows)]


def test_the_page_and_the_server_convert_alike():
    n = 0
    for fam, rows in _page():
        if fam == "coord":
            continue
        first = rows[0]
        for u, k, z in rows[1:]:
            if u in ("g", "cdeg", "cm/s"):                            # (known to the page only: "g" is grams or gravity in a file)
                continue
            c = un.conversion(u, first[0])
            assert c, (fam, u, first[0])
            assert c[0] == pytest.approx(k / first[1], rel=1e-6) and c[1] == pytest.approx((z - first[2]) / first[1], abs=1e-6), u
            n += 1
    assert n > 40


@pytest.mark.parametrize("name,unit,stem", [
    ("fuel_flow_lb_per_h", "lb/h", "fuel_flow"), ("Torque_Nm", "N·m", "Torque"), ("ShaftSpeed_radps", "rad/s", "ShaftSpeed"),
    ("exhaust_temp_F", "°F", "exhaust_temp"), ("Accel_g", "g", "Accel"), ("v_m_s", "m/s", "v"),
    ("track_nm", None, None), ("pos_F", None, None), ("miles_per_gallon", None, None), ("mode_C", None, None), ("x_g", None, None),
])
def test_a_name_ending(name, unit, stem):
    assert un.suffix_unit(name) == unit and un.suffix_stem(name) == stem


def test_a_mat_and_a_parquet_say_their_units_too(tmp_path):
    import pandas as pd
    from scipy.io import savemat
    from app.store import Store
    t = np.arange(0, 5, 0.01)
    savemat(tmp_path / "d.mat", {"time": t, "Torque_Nm": t * 2, "ShaftSpeed_radps": t})
    pd.DataFrame({"time": t, "fuel_flow_lb_per_h": t + 1}).to_parquet(tmp_path / "f.parquet")
    s = Store()
    for f in ("d.mat", "f.parquet"):
        s.open_file(str(tmp_path / f))
    got = {x["name"]: (x.get("unit"), x.get("stem")) for r in s.list() for x in r["signals"]}
    assert got["Torque_Nm"] == ("N·m", "Torque") and got["ShaftSpeed_radps"] == ("rad/s", "ShaftSpeed")
    assert got["fuel_flow_lb_per_h"] == ("lb/h", "fuel_flow")


def test_the_integral_of_a_rate_per_hour_is_in_its_own_unit(tmp_path):
    from app.store import Store
    p = tmp_path / "f.csv"
    t = np.arange(0, 7201, 10.0)
    np.savetxt(p, np.c_[t, np.full(t.size, 5.0), np.full(t.size, 3.0)], delimiter=",", header="time,flow_lb_per_h,v_mps", comments="")
    s = Store()
    rid = s.open_file(str(p)).id
    d = s.add_derived("integral", [f"{rid}/flow_lb_per_h"], {}, "fuel", unit="auto")
    assert d.name == "fuel [lb]" and s.signal(f"derived/{d.name}")[1][-1] == pytest.approx(10.0)       # 5 lb/h for 2 h
    f = s.add_derived("expr", [f"{rid}/flow_lb_per_h"], {"expr": "integ(v0)/3600"}, "fuel2", unit="auto")
    assert f.name == "fuel2 [lb]"
    assert s.add_derived("integral", [f"{rid}/v_mps"], {}, "way", unit="auto").name == "way [m]"
    old = s.add_derived("integral", [f"{rid}/flow_lb_per_h"], {}, "saved before", legacy=True)
    assert s.signal(f"derived/{old.name}")[1][-1] == pytest.approx(36000.0)                            # as it was saved


def test_degrees_and_radians_are_this_table_too(tmp_path):
    """The operation *Radians -> degrees* (page: units.ts angleConversion), deg() / rad() of a formula and what is a full turn: a
    rate turns into a rate, whatever way the unit is spelled."""
    from svcore.derived_units import infer_unit
    page = dict(_page())
    for fam, a, b in (("angle", "rad", "deg"), ("rate", "rad/s", "deg/s")):
        k = {u: s for u, s, _ in page[fam]}
        assert un.conversion(a, b)[0] == pytest.approx(k[a] / k[b], rel=1e-12) == pytest.approx(180 / np.pi, rel=1e-12)
    assert [infer_unit("expr", {"expr": "deg(v0)"}, [u]) for u in ("rad", "rad/s", "radians", None)] == ["deg", "deg/s", "deg", "deg"]
    assert infer_unit("expr", {"expr": "rad(v0)"}, ["dps"]) == "rad/s"
    assert [un.turn(u) for u in ("deg", "°", "degrees", "rad", "deg/s", "m", None)] == [360.0, 360.0, 360.0, 2 * np.pi, None, None, None]
