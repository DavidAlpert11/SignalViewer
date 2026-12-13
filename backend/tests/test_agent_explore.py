"""AG1: a recording explored from Python - info, find, stats, when, overview, plot (signalviewer/explore.py)."""
import os

import numpy as np
import pytest

import signalviewer as sv

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples")


@pytest.fixture(scope="module")
def run():
    return sv.load(os.path.join(EX, "run_012.csv"))


def test_info_unit_rate_kind_and_text_values(run):
    d = run.info()
    rows = {r["name"]: r for r in d["signals"]}
    assert d["total"] == len(run.signals) == len(rows)
    sp = rows["Speed [km/h]"]
    assert sp["unit"] == "km/h" and sp["rate"] == pytest.approx(100.0) and sp["kind"] == "number"
    assert sp["min"] < sp["max"]
    assert rows["Gear"]["kind"] == "state"
    mode = rows["DriveMode"]
    assert mode["kind"] == "text" and "CRUISE" in mode["values"]


def test_info_match_and_limit(run):
    assert [r["name"] for r in run.info(match="speed")["signals"]] == ["Speed [km/h]"]
    hot = run.find("*temp*")
    assert hot and all("temp" in n.lower() for n in hot)
    d = run.info(limit=2)
    assert len(d["signals"]) == 2 and d["total"] == len(run.signals)


def test_stats_on_every_sample_where_a_condition_holds(run):
    d = run.stats(["RPM", "speed"], t0=10, t1=60, where="Gear >= 3")
    rpm, spd = d["signals"]
    assert spd["name"] == "Speed [km/h]" and d["stretches"] == 1
    t, y = run.signal("RPM")
    g = run.signal("Gear")[1]
    sel = (t >= 10) & (t <= 60) & (g >= 3)
    assert rpm["max"] == pytest.approx(float(y[sel].max()))
    # a stretch ends where the state changes (the app's convention): its last sample may be the one that changed
    assert abs(rpm["samples"] - int(sel.sum())) <= 1
    assert y[t == rpm["t_max"]][0] == pytest.approx(rpm["max"])


def test_when_counts_stretches(run):
    d = run.when('{DriveMode} == "CRUISE"')
    assert d["count"] >= 2 and d["total"] == pytest.approx(sum(s["duration"] for s in d["stretches"]))
    assert 0 < d["share"] < 1
    with pytest.raises(KeyError, match="does not have"):
        run.when("Nope > 1")


def test_overview_phases(run):
    d = run.overview()
    assert d["phaseSignal"] == "DriveMode" and d["phases"][0]["value"] == "IDLE"


def test_a_needle_is_in_the_numbers_and_the_picture(tmp_path):
    """No point is ever left out: one sample in 400,000 is the maximum, and the picture draws it."""
    from app.report import plot_data
    n = 400_000
    t = np.arange(n) / 1000.0
    y = np.sin(t)
    y[271_828] = 50.0
    p = tmp_path / "needle.csv"
    np.savetxt(p, np.c_[t, y], delimiter=",", header="Time,Value", comments="", fmt="%.6f")
    rec = sv.load(str(p))
    st = rec.stats(["Value"])["signals"][0]
    assert st["max"] == pytest.approx(50.0) and st["t_max"] == pytest.approx(271.828)
    assert rec.when("Value > 10")["count"] == 1
    out = rec.plot(["Value"], str(tmp_path / "needle.png"))
    assert os.path.getsize(out) > 1000
    pd = plot_data(rec._store, {"mode": "time", "signals": [{"id": f"{rec._id}/Value"}]}, for_html=False, points=4000)
    assert float(np.max(pd["signals"][0]["y"])) == pytest.approx(50.0)


def test_plot_modes(run, tmp_path):
    assert run.plot(["RPM", "Gear"], str(tmp_path / "a.png"), panels=True, t0=5, t1=30).endswith("a.png")
    assert run.plot(["RPM"], str(tmp_path / "b.svg"), mode="fft")
    assert run.plot(["RPM"], str(tmp_path / "c.png"), mode="xy", x="Speed")
    with pytest.raises(ValueError, match="No samples"):
        run.plot(["RPM"], str(tmp_path / "d.png"), t0=500, t1=600)


def test_a_name_with_its_unit_in_brackets_is_a_name_not_a_pattern():
    """AG12: "ctrl.alt [m]" read as a glob found nothing ([m] is a class of one letter)."""
    from signalviewer import explore
    import signalviewer as sv
    rec = sv.load(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "report_demo", "mission_ref.csv"))
    assert explore.resolve(rec, ["ctrl.alt [m]", "CTRL.ALT_CMD [M]", "ctrl.roll*"]) == ["ctrl.alt [m]", "ctrl.alt_cmd [m]", "ctrl.roll_cmd [deg]", "ctrl.roll [deg]"]
