"""A report counts one in the singular, and does not point at a pair that was followed exactly (an outside review,
2026-12-11: "1 moments worth a look", "1 commanded / measured pairs", "1 steps", Hebrew "1 פעמים")."""
import numpy as np
import pandas as pd

from app import autoreport
from app.store import Store

T = np.arange(2000) * 0.01
STEP = np.where(T > 5, 10.0, 0.0)


def _csv(tmp_path, name, **cols):
    path = tmp_path / name
    pd.DataFrame({"time": T, **cols}).to_csv(path, index=False)
    return str(path)


def test_one_pair_one_step_one_moment_are_said_in_the_singular_and_a_perfect_pair_is_no_moment(tmp_path):
    store = Store()
    good = store.open_file(_csv(tmp_path, "good.csv", pos_cmd=STEP, pos=np.where(T > 5, 10 * (1 - np.exp(-(T - 5) / 0.3)), 0))).id
    out = tmp_path / "good.html"
    autoreport.make(store, [good], str(out))
    html = out.read_text(encoding="utf-8")
    assert "1 commanded / measured pair</" in html and "1 commanded / measured pairs" not in html
    assert "one moment worth a look" in html and "1 moments" not in html
    assert " 1 step, overshoot" in html and "1 steps" not in html
    store = Store()
    same = store.open_file(_csv(tmp_path, "same.csv", pos_cmd=STEP, pos=STEP, load=np.sin(T))).id
    out = tmp_path / "same.html"
    autoreport.make(store, [same], str(out))
    html = out.read_text(encoding="utf-8")
    assert "Largest pos error" not in html and "with RMS error 0 " not in html


def test_hebrew_counts_once_in_words():
    from app.reportparts_chain import why_text
    v = {"n": 1, "longest": 0.56}
    assert "פעם אחת" in why_text("brief", v, "he") and "1 פעמים" not in why_text("brief", v, "he")
    assert "11 פעמים" in why_text("brief", {"n": 11, "longest": 0.56}, "he")
    assert "(1×" in why_text("brief", v, "en")
