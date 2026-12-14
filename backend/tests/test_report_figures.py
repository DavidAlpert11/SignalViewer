"""M5 (student review): a report's time plot names its value axis (the signals' unit) and its figures are numbered."""
import pytest

from app.report import plot_data, render_figure, y_label
from app.store import Store


def test_y_label_rules():
    s = lambda n, **k: {"name": n, **k}
    assert y_label([s("pitch [deg]")]) == "pitch [deg]"
    assert y_label([s("roll [deg]"), s("pitch [deg]")]) == "roll, pitch [deg]"
    assert y_label([s(f"m{i} [V]") for i in range(5)]) == "[V]"
    assert y_label([s("y"), s("u")]) == "y, u"
    assert y_label([s("a [m]"), s("b [s]")]) == ""
    assert y_label([s("Mode", state=True)]) == ""


def test_pdf_and_word_number_their_figures(tmp_path):
    p = tmp_path / "r.csv"
    p.write_text("t [s],pitch [deg]\n0,1\n1,2\n2,3\n")
    st = Store()
    rid = st.open_file(str(p)).id
    plot = {"title": "", "caption": "The step", "mode": "time", "range": None,
            "signals": [{"id": f"{rid}/pitch [deg]", "label": "pitch", "color": "#000", "width": 1, "scale": 1, "offset": 0}]}
    fig = render_figure(plot_data(st, plot, False), "light")
    assert fig.axes[0].get_ylabel() == "pitch [deg]"
    docx = pytest.importorskip("docx")
    from app.report_office import build_docx
    build_docx(st, {"title": "T", "lang": "en", "notes": [], "tabs": [{"name": "Tab", "plots": [plot]}]}, str(tmp_path / "r.docx"))
    assert "Figure 1. The step" in [x.text for x in docx.Document(str(tmp_path / "r.docx")).paragraphs]


def test_the_html_page_has_the_same_value_axis_label(tmp_path):
    """RL-G (student review M5's rest): the HTML report's time plot carries the PDF's value-axis label, and its viewer
    draws it on the left axis."""
    import os
    p = tmp_path / "r.csv"
    p.write_text("t [s],pitch [deg]\n0,1\n1,2\n2,3\n")
    st = Store()
    rid = st.open_file(str(p)).id
    plot = {"title": "", "mode": "time", "range": None,
            "signals": [{"id": f"{rid}/pitch [deg]", "label": "pitch", "color": "#000", "width": 1, "scale": 1, "offset": 0}]}
    assert plot_data(st, plot, True)["yLabel"] == "pitch [deg]"
    assert plot_data(st, {**plot, "yLabel": "Pitch angle"}, True)["yLabel"] == "Pitch angle"     # the user's own wins
    js = open(os.path.join(os.path.dirname(__file__), "..", "app", "report_assets", "viewer.js"), encoding="utf-8").read()
    assert "spec.yLabel ? { label: spec.yLabel" in js
