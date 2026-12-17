"""RP (1.58): the gaps found by making real reports of the round's new things - the cursor's numbers as report values
(at(), the window statistics: the Inspector's numbers), the recordings' tags in the parts, a computed series' axis,
a frequency response without its line's time statistics, the conditions shaded on paper and on the page, and the
written report made by /api/report as the job makes it."""
import numpy as np
import pandas as pd
import pytest

from app.report import plot_data, y_label
from app.reportdoc import build_doc_html, resolve
from app.reportparts import expand_all
from app.reportparts_base import tagged_names
from app.store import Store


def val(expr, sources):
    return {"kind": "value", "expr": expr, "sources": sources}


@pytest.fixture()
def two(tmp_path):
    t = np.arange(0, 30, 0.01)
    f = 20 + 10 * np.tanh(t - 5) - 8 * np.tanh(t - 20)
    st, rids = Store(), []
    for name, g in (("run_a", 1.0), ("run_b", 1.01)):
        pd.DataFrame({"Time": t, "Speed": g * f, "Gear": np.floor(t / 6)}).to_csv(tmp_path / f"{name}.csv", index=False)
        rids.append(st.open_file(str(tmp_path / f"{name}.csv")).id)
    return st, rids, t, f


def test_the_cursor_numbers_are_the_inspectors_on_every_sample(two):
    """at() reads as the cursor reads (interpolated; a state the value in force); the window's statistics on every
    sample between the cursors - three numbers worked out here with numpy."""
    st, rids, t, f = two
    a = f"{rids[0]}/Speed"
    items = [val("at(v0, 5.005)", [a]), val("mean(v0, 5, 20)", [a]), val("rms(v0, 5, 20)", [a]),
             val("at(v0, 20) - at(v0, 5)", [a]), val("at(v0, 13.5)", [f"{rids[0]}/Gear"]), val("at(v0)", [a]), val("at(v0, 99)", [a])]
    _, out = resolve(st, {"text": " ".join("⟦%d⟧" % k for k in range(len(items))), "items": items})
    v = np.array([float("%.6g" % x) for x in f])            # as the CSV holds it
    m = (t >= 5 - 1e-9) & (t <= 20 + 1e-9)
    assert out[0]["value"] == pytest.approx(np.interp(5.005, t, v), rel=1e-6)
    assert out[1]["value"] == pytest.approx(np.mean(v[m]), rel=1e-6)
    assert out[2]["value"] == pytest.approx(np.sqrt(np.mean(v[m] ** 2)), rel=1e-6)
    assert out[3]["value"] == pytest.approx(np.interp(20, t, v) - np.interp(5, t, v), rel=1e-6)
    assert out[4]["value"] == 2.0                            # Gear 2 from 12 s: in force, not interpolated
    assert "at() takes a signal and a time" in out[5]["error"]
    assert out[6]["value"] == pytest.approx(v[-1], rel=1e-6)    # past the end: the last value (as the cursor)


def test_the_parts_name_each_recording_by_its_tag(two):
    st, rids, *_ = two
    assert tagged_names(st, rids) == ["A run_a", "B run_b"]        # "a" beside A would say nothing: the whole name
    out = expand_all(st, "⟦0⟧", [{"kind": "part", "part": "overview", "arg": "", "opts": [], "runs": rids}], "en", True)[0]
    assert "**A run_a.csv** -" in out and "**B run_b.csv** -" in out
    assert "Max · A" in out and "**A** run_a.csv · **B** run_b.csv" in out


def test_a_computed_series_names_its_axis_by_its_label_not_its_counter(two):
    st, rids, t, f = two
    from app.reportparts import WithExtra
    ws = WithExtra(st, {"auto/0/Speed": (t, f), "auto/1/RPM": (t, 2 * f)})
    spec = {"title": "d", "mode": "time", "range": None, "signals": [
        {"id": "auto/0/Speed", "label": "Speed", "color": "#111111", "width": 1, "scale": 1, "offset": 0, "state": False, "tOffset": 0},
        {"id": "auto/1/RPM", "label": "RPM", "color": "#222222", "width": 1, "scale": 1, "offset": 0, "state": False, "tOffset": 0}]}
    pd_ = plot_data(ws, spec, for_html=True)
    assert pd_["yLabel"] == "Speed, RPM" and y_label(pd_["signals"]) == "Speed, RPM"    # was "0/Speed, 1/RPM"


def test_differences_says_what_its_axis_is(tmp_path):
    t = np.arange(0, 30, 0.01)
    st, rids = Store(), []
    for name, sh in (("ref", 0.0), ("late", 0.8)):
        pd.DataFrame({"Time": t, "Speed": 20 + 10 * np.tanh(t - 5 - sh), "RPM": 900 * np.tanh(t - 8 - sh)}).to_csv(tmp_path / f"{name}.csv", index=False)
        rids.append(st.open_file(str(tmp_path / f"{name}.csv")).id)
    page = build_doc_html(st, {"text": "# D\n\n⟦0⟧", "items": [{"kind": "part", "part": "differences", "arg": "", "opts": [], "runs": rids}], "lang": "en"})
    assert "difference [% of its span]" in page and "0/Speed" not in page


def test_a_frequency_response_has_no_table_of_time_statistics(two):
    st, rids, *_ = two
    a, b = f"{rids[0]}/Speed", f"{rids[1]}/Speed"
    spec = {"title": "Gain", "mode": "fft", "range": None, "frf": {"a": a, "part": "gain"},
            "signals": [{"id": b, "label": "Speed", "color": "#111111", "width": 1, "scale": 1, "offset": 0, "state": False, "tOffset": 0}]}
    req = {"text": "# G\n\n⟦0⟧", "items": [{"kind": "plots", "plots": [spec], "tab": ""}], "lang": "en"}
    page = build_doc_html(st, req)
    assert '"noStats": true' in page or '"noStats":true' in page
    assert "<th>RMS</th>" not in page.split("<script")[0]


def test_the_conditions_are_shaded_on_the_page_and_on_paper(two, tmp_path):
    st, rids, *_ = two
    spec = {"title": "S", "mode": "time", "range": None, "conds": [{"name": "Fast", "color": "#E5534B", "iv": [[6, 19], [25, 25]]}],
            "signals": [{"id": f"{rids[0]}/Speed", "label": "Speed", "color": "#111111", "width": 1, "scale": 1, "offset": 0, "state": False, "tOffset": 0}]}
    out = plot_data(st, spec, for_html=True)
    assert out["conds"] == [{"name": "Fast", "color": "#E5534B", "iv": [[6.0, 19.0], [25.0, 25.0]]}]
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from app.report import draw_axes
    fig, ax = plt.subplots()
    draw_axes(ax, plot_data(st, spec, for_html=False))
    spans = [p for p in ax.patches if abs(p.get_alpha() - 0.14) < 1e-6] if ax.patches else []
    lines = [ln for ln in ax.lines if ln.get_color() == "#E5534B"]
    assert spans and lines                                    # the stretch shaded, the moment a line (never lost)
    plt.close(fig)


def test_api_report_makes_the_written_report(two, tmp_path, monkeypatch):
    st, rids, *_ = two
    from fastapi.testclient import TestClient
    from app import main
    from app.routes import export
    monkeypatch.setattr(export, "store", st)
    path = str(tmp_path / "r.html")
    r = TestClient(main.app).post("/api/report", json={"path": path, "format": "html", "title": "T", "text": "# Written\n\nmean ⟦0⟧",
                                                     "items": [val("mean(v0)", [f"{rids[0]}/Speed"])]})
    assert r.status_code == 200, r.text
    page = open(path, encoding="utf-8").read()
    assert "<h1>T</h1>" in page or "Written" in page, page[page.find("<body"):][:1500]
    assert 'class="val"' in page, page[page.find("<body"):][:1500]            # was an empty page: the text was ignored


def test_states_says_which_levels_it_could_show(two):
    """[[states]] said "no state signals" beside an overview that listed Gear (5 levels) - now it names them."""
    st, rids, *_ = two
    out = expand_all(st, "⟦0⟧", [{"kind": "part", "part": "states", "arg": "", "opts": [], "runs": rids}], "en", True)[0]
    assert "Gear" in out and "[[states Gear]]" in out
    out = expand_all(st, "⟦0⟧", [{"kind": "part", "part": "states", "arg": "Gear", "opts": [], "runs": rids}], "en", True)[0]
    assert "No state signals" not in out and "Gear" in out
