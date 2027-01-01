"""LEAP C in the report: the picture app/on_the_line.py decided, in the page (the app's own drawing) and in the pictures of PDF and Word
(app/answer_plot.py: the same places as the page's, held to the same cases)."""
import json
import os

import numpy as np
import pytest

from app import answer_plot as ap
from app import report
from app.store import Store
from test_report_parts import parts

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples")
CASES = json.load(open(os.path.join(os.path.dirname(__file__), "data", "answer_places.json"), encoding="utf-8"))


@pytest.mark.parametrize("c", CASES, ids=[c["name"] for c in CASES])
def test_the_places_are_the_pages(c):
    b, (t0, t1), (v0, v1) = c["box"], c["view"], c["values"]
    x = lambda t: b["left"] + (t - t0) / (t1 - t0) * b["width"]                                         # noqa: E731
    y = lambda v: b["top"] + (v1 - v) / (v1 - v0) * b["height"]                                         # noqa: E731
    lines = [ap.columns([None if p is None else (x(p[0]), y(p[1])) for p in ln], b["left"], b["width"], c["step"]) for ln in c["lines"]]
    got = ap.place(c["marks"], ap.Geom(b, x, y, c["d"], lambda s, big: len(s) * c["letter"][0 if big else 1] * c["d"], lines, c["step"]))
    for kind in ("shapes", "labels"):
        assert [set(q) for q in got[kind]] == [set(q) for q in c["placed"][kind]]
        for mine, page in zip(got[kind], c["placed"][kind]):
            for k, v in page.items():
                assert mine[k] == (pytest.approx(v, abs=0.002) if isinstance(v, float) or (isinstance(v, int) and not isinstance(v, bool)) else v), (kind, k)


def _part(f, lang="en", **kw):
    s = Store()
    rid = s.open_file(os.path.join(EX, f)).id
    md, items, hl = parts(s, [rid], "requirements", lang=lang, **kw)
    return s, md, [i["plots"][0] for i in items if i.get("kind") == "plots"]


def test_two_failures_of_one_signal_are_one_picture_with_the_apps_headline():
    s, md, plots = _part(os.path.join("homework", "step_measured.csv"))
    assert len(plots) == 1
    p = plots[0]
    assert p["title"] == "It overshoots by 20.2 %, and settles 0.23 s too late"
    assert [m["kind"] for m in p["answer"]["marks"]] == ["overshoot", "settle"] and p["signals"][p["answer"]["signal"]]["id"].endswith("/y")
    assert p["signals"][p["answer"]["ref"]]["id"].endswith("/u") and "Overshoot at most 10 %" in p["caption"] and "Settles within 2 %" in p["caption"]


def _red(fig):
    fig.canvas.draw()
    a = np.asarray(fig.canvas.buffer_rgba()).astype(int)
    return a, (a[..., 0] > 160) & (a[..., 1] < 100) & (a[..., 2] < 110)


@pytest.mark.parametrize("f, lang", [(os.path.join("homework", "step_measured.csv"), "en"), (os.path.join("bench", "pump_run_07.parquet"), "he"),
                                     (os.path.join("simulation", "process_plant.h5"), "en")], ids=["steps", "a limit", "following"])
def test_the_picture_has_the_mark_where_the_check_said(f, lang):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    s, _md, plots = _part(f, lang)
    d = report.plot_data(s, plots[0], False)
    fig, ax = plt.subplots(figsize=(7, 3.2), dpi=200)
    try:
        report.draw_axes(ax, d, "light")
        fig.tight_layout()
        a, red = _red(fig)
        peak = next(p for m in d["answer"]["marks"] for p in m["parts"] if p["type"] == "peak")
        px, py = ax.transData.transform((peak["t"], peak["y"]))
        row, col = int(a.shape[0] - py), int(px)
        assert red[row - 2:row + 3, col - 2:col + 3].mean() > 0.6                    # the dot on the farthest sample
        x0, y0, x1, y1 = ax.bbox.extents
        inside = red[int(a.shape[0] - y1):int(a.shape[0] - y0), int(x0):int(x1)]
        assert inside.sum() == red.sum() > 200                                       # its words are in the plot, none outside it
    finally:
        plt.close(fig)


def test_a_report_without_an_answer_carries_none_of_its_script_and_one_with_it_does(tmp_path):
    s, _md, plots = _part(os.path.join("homework", "step_measured.csv"))
    page = report.build_plot_html(s, plots[0])
    assert "svAnswer" in page and '"settle"' in page
    plain = report.build_plot_html(s, {k: v for k, v in plots[0].items() if k != "answer"})
    assert "window.svAnswer = " not in plain
