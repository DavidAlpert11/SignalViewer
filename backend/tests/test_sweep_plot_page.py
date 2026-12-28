"""HIP-1: the parallel plot as a page - what it holds: every digit, the view it was exported from (also what is on no axis),
words for every button, a sample said to be one. What it does in a browser: tests/e2e/test_sweep_plot_page.py."""
import json
import re

import numpy as np
import pandas as pd

from app import sweep_report


def data_of(page: str) -> dict:
    return json.loads(re.search(r"const D=(\{.*\});\n", page).group(1))


DF = pd.DataFrame({"gain": [1e-9, 0.1234567891234, 3.0, np.nan], "small": np.array([0.1, 0.2, 0.3, 0.4], dtype=np.float32),
                   "tag": ["a", None, "</script><b>", "{{title}}"], "miss": [1, 2, 3, 2**53 - 1]}, index=[7, 9, 11, 30])


def test_every_digit_and_every_missing_value():
    """The page rounded to six decimals: a gain of 1e-9 was 0 in it; a missing text was the text "None"."""
    d = data_of(sweep_report.table_page(DF, 4, {"axes": ["gain", "small", "tag", "miss"]}))
    assert d["cols"]["gain"]["v"] == [1e-9, 0.1234567891234, 3.0, None]
    assert d["cols"]["small"]["v"] == [0.1, 0.2, 0.3, 0.4]
    assert d["cols"]["miss"]["v"][-1] == 2**53 - 1
    tag = d["cols"]["tag"]
    assert [None if v is None else tag["labels"][v] for v in tag["v"]] == ["a", None, "</script><b>", "{{title}}"]
    assert d["ids"] == [7, 9, 11, 30] and d["table"] == d["axes"]


def test_a_text_of_the_table_never_ends_the_page():
    page = sweep_report.table_page(DF, 4, {"axes": ["tag", "miss"], "title": "<i>{{data}}"})
    assert page.count("</script>") == 1 and "<title>&lt;i&gt;{{data}}</title>" in page


def test_the_view_it_was_exported_from():
    view = {"colorBy": "miss", "filters": {"tag": {"kind": "labels", "labels": ["a", "gone"]}, "small": {"kind": "ranges", "ranges": [[0.1, 0.2]]}},
            "scales": {"gain": "log", "miss": "ordinal", "small": "linear"}, "reversed": {"gain": True, "miss": False}, "zoom": {"k": 2, "x": -5, "y": 0}}
    d = data_of(sweep_report.table_page(DF, 4, {"axes": ["gain", "miss"], "view": view}))
    assert d["axes"] == ["gain", "miss"] and set(d["cols"]) >= {"tag", "small"}          # a filter on a hidden axis still counts
    assert d["init"] == {"colorBy": "miss", "filters": {"tag": [[d["cols"]["tag"]["labels"].index("a")] * 2], "small": [[0.1, 0.2]]},
                         "scales": {"gain": "log", "miss": "category"}, "reversed": ["gain"], "zoom": {"k": 2.0, "x": -5.0, "y": 0.0}}


def test_every_button_has_its_word():
    """`#resetZoom` was once written on the button: what a caller does not give has the English word."""
    with open(sweep_report.os.path.join(sweep_report.ASSETS, "sweep_plot.html"), encoding="utf-8") as f:
        used = set(re.findall(r"'(#[a-zA-Z]+)'", f.read())) - {"#holds", "#rank", "#pareto", "#fff", "#ccd"}
    assert used <= set(sweep_report.WORDS), used - set(sweep_report.WORDS)
    d = data_of(sweep_report.table_page(DF, 4, {"axes": ["gain", "miss"], "labels": {"#keep": "להשאיר"}}))
    assert d["ui"]["#keep"] == "להשאיר" and d["ui"]["#csv"] == "Save as CSV"


def test_a_sample_is_said_to_be_one():
    assert "holds a sample: 4 of the table's 12,000 runs" in sweep_report.table_page(DF, 12_000, {"axes": ["gain", "miss"]})
    assert "holds a sample" not in sweep_report.table_page(DF, 4, {"axes": ["gain", "miss"]}).split("<script>")[0]
