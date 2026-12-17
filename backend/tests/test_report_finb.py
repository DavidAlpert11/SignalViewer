"""FINB (1.58): the report shows the screen's cursors (a dual pair's second one and the span between them) on the page
and on paper, and says why a frequency response is missing from its plot."""
import os

import numpy as np
import pandas as pd
import pytest

from app.report import FRF_WORDS, plot_data
from app.store import Store


@pytest.fixture()
def one(tmp_path):
    t = np.arange(0, 30, 0.01)
    pd.DataFrame({"Time": t, "Speed": np.sin(t), "Thr": np.cos(t)}).to_csv(tmp_path / "a.csv", index=False)
    pd.DataFrame({"Time": t + 100, "Late": np.sin(t)}).to_csv(tmp_path / "b.csv", index=False)
    st = Store()
    return st, st.open_file(str(tmp_path / "a.csv")).id, st.open_file(str(tmp_path / "b.csv")).id


def sig(sid):
    return {"id": sid, "label": sid, "color": "#111111", "width": 1, "scale": 1, "offset": 0, "state": False, "tOffset": 0}


def test_both_cursors_and_their_span_on_the_page_and_on_paper(one):
    st, a, _ = one
    spec = {"title": "S", "mode": "time", "range": None, "cursors": [20, 5], "signals": [sig(f"{a}/Speed")]}
    assert plot_data(st, spec, for_html=True)["cursors"] == [20.0, 5.0]
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from app.report import draw_axes
    fig, ax = plt.subplots()
    draw_axes(ax, plot_data(st, spec, for_html=False))
    assert len([ln for ln in ax.lines if ln.get_color() == "#F0A020"]) == 2
    assert [p for p in ax.patches if abs((p.get_alpha() or 0) - 0.12) < 1e-6]
    plt.close(fig)
    viewer = open(os.path.join(os.path.dirname(__file__), "..", "app", "report_assets", "viewer.js"), encoding="utf-8").read()
    assert "spec.cursors" in viewer and "cursor2" in viewer


@pytest.mark.parametrize("lang", ["en", "he"])
def test_a_frequency_response_that_cannot_be_computed_says_why(one, lang):
    st, a, b = one
    spec = {"title": "G", "mode": "fft", "range": None, "lang": lang, "frf": {"a": f"{a}/Thr", "part": "gain"},
            "signals": [sig(f"{b}/Late")]}
    out = plot_data(st, spec, for_html=True)
    assert not out["signals"] and FRF_WORDS[lang]["nooverlap"] in out["caption"]
