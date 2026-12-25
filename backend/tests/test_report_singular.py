"""A report counts one in the singular, and does not point at a pair that was followed exactly (an outside review,
2026-12-11: "1 moments worth a look", "1 commanded / measured pairs", "1 steps", Hebrew "1 פעמים")."""
import numpy as np
import pandas as pd
import pytest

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
    after = np.where(T > 5, 10 * (1 - np.exp(-(T - 5) / 0.3)), 0)
    good = store.open_file(_csv(tmp_path, "good.csv", pos_cmd=STEP, pos=after)).id
    out = tmp_path / "good.html"
    autoreport.make(store, [good], str(out))
    html = out.read_text(encoding="utf-8")
    assert "1 commanded / measured pair</" in html and "1 commanded / measured pairs" not in html
    assert " 1 step, overshoot" in html and "1 steps" not in html
    # RP-1: the automatic report lists only what the recording flags as a moment (the largest error is the tracking
    # table's); the part written by hand has every moment
    assert "worth a look" not in html and "Largest pos error" not in html
    autoreport.make(store, [good], str(out), doc="# T\n\n[[moments]]\n")
    assert "Largest pos error" not in out.read_text(encoding="utf-8")            # the largest is its command's own step: no moment
    off = store.open_file(_csv(tmp_path, "off.csv", pos_cmd=STEP, pos=after + np.clip(T - 10, 0, 8) * 1.5)).id
    autoreport.make(store, [off], str(out), doc="# T\n\n[[moments]]\n")
    html = out.read_text(encoding="utf-8")
    assert "one moment worth a look" in html and "1 moments" not in html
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
    assert "(once," in why_text("brief", v, "en") and "×" not in why_text("brief", {"n": 11, "longest": 0.56}, "en")      # "1×" was read as a factor


def test_the_mean_of_an_angle_that_wraps_is_its_mean_direction(tmp_path):
    """OR-S6: a heading around north (350..10 through 0 / 360) averaged to ~180; its mean direction is ~0."""
    from svcore import reportparts as rp
    yaw = (np.sin(T) * 10) % 360                                   # 350 .. 10 through the wrap
    assert rp.wraps("ATT.Yaw [deg]", yaw) == 360.0
    assert rp.wraps("ATT.Yaw [deg]", np.linspace(10, 350, 500)) is None      # sweeps, never through the wrap: a plain mean
    assert rp.wraps("ATT.Roll [deg]", np.sin(T) * 10) is None
    cs = rp.circular_stats(T, yaw, 360.0)
    assert min(cs["mean"], 360 - cs["mean"]) < 1.0 and cs["std"] == pytest.approx(np.std(np.sin(T) * 10), rel=0.05)
    assert rp.circular_stats(T, np.sin(T) * 10, 360.0)["mean"] == pytest.approx(np.mean(np.sin(T) * 10), abs=0.5)   # ±180 stays ±
    tl = [{"a": 0.0, "b": 10.0, "label": "north"}, {"a": 10.0, "b": 20.0, "label": "south"}]
    head = np.where(T < 10, yaw, 180 + np.sin(T) * 5)
    m = rp.state_means(tl, T, head, 360.0)
    assert min(m["north"], 360 - m["north"]) < 2.0 and m["south"] == pytest.approx(180, abs=2)
    assert rp.state_means(tl, T, head)["north"] == pytest.approx(float(np.mean(head[T < 10])), abs=3)     # as before
    store = Store()
    rid = store.open_file(_csv(tmp_path, "north.csv", **{"ATT.Yaw [deg]": yaw, "load": np.sin(T)})).id
    out = tmp_path / "north.html"
    autoreport.make(store, [rid], str(out))
    assert "the mean direction and the spread around it" in out.read_text(encoding="utf-8")


def test_the_same_finding_of_numbered_siblings_is_said_once():
    """OR-S4: copter_flight.bin said "RCOU.C1 … C4: at its minimum (1000) 9.9 % of the time" four times."""
    from app.reportparts import ranked_highlights
    hl = [{"level": "warn", "score": 1.0 + k / 10, "text": f"Actuators · RCOU.C{k}: at its minimum (1000) 9.9 % of the time", "key": ""} for k in (1, 2, 3, 4)]
    hl += [{"level": "warn", "score": 3.0, "text": "RATE.R followed RATE.RDes with RMS error 7.05 (max 107.2 at 152.2 s)", "key": ""},
           {"level": "warn", "score": 2.0, "text": "MOT[0]: hot", "key": ""}, {"level": "warn", "score": 2.0, "text": "MOT[2]: hot", "key": ""},
           {"level": "fail", "score": 2.0, "text": "servo3: stuck at 5.0 s", "key": ""}, {"level": "warn", "score": 2.0, "text": "servo4: stuck at 5.0 s", "key": ""},
           {"level": "warn", "score": 1.0, "text": "RCOU.C5: at its minimum (1000) 12 % of the time", "key": ""}]
    texts = [h["text"] for h in ranked_highlights(hl)]
    assert "Actuators · RCOU.C1–4: at its minimum (1000) 9.9 % of the time" in texts
    assert "MOT[0, 2]: hot" in texts
    assert "servo3: stuck at 5.0 s" in texts and "servo4: stuck at 5.0 s" in texts          # another level: not one finding
    assert "RCOU.C5: at its minimum (1000) 12 % of the time" in texts                         # another number: its own line
    assert len(texts) == 6 and not any("RCOU.C2:" in x for x in texts)
    merged = next(h for h in ranked_highlights(hl) if "C1–4" in h["text"])
    assert merged["score"] == 1.4


def test_a_pairs_tracking_is_found_once_in_a_document_and_never_kept_after_it(tmp_path, monkeypatch):
    """Special moments and Commanded vs actual read the same pair: one pass over the samples (a second each on a
    million), the same numbers, and nothing left when the document is done."""
    from app import reportparts as parts
    from svcore import reportparts as rp
    calls = []
    real = rp.tracking
    monkeypatch.setattr(rp, "tracking", lambda *a, **k: calls.append(1) or real(*a, **k))
    store = Store()
    rid = store.open_file(_csv(tmp_path, "good.csv", pos_cmd=STEP, pos=np.where(T > 5, 10 * (1 - np.exp(-(T - 5) / 0.3)), 0))).id
    out = tmp_path / "good.html"
    autoreport.make(store, [rid], str(out), doc="# T\n\n[[tracking]]\n\n## Moments\n\n[[moments]]\n")
    html = out.read_text(encoding="utf-8")
    assert len(calls) == 1 and "1 commanded / measured pair</" in html
    calls.clear()                    # the automatic report: its moments are the recording's departures - the pair is read once
    autoreport.make(store, [rid], str(out))
    assert len(calls) <= 1 and "Largest pos error" not in out.read_text(encoding="utf-8")
    assert parts._SHARED == {}
