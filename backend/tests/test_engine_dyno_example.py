"""The *engine on a dyno* example (Help > Examples): a steady-state sweep and a run-up's vibration at 2 kHz with known
answers (the orders, the mount's resonance, a bearing defect), its layout and its written report."""
import json
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from svcore.example_data import make_engine_dyno as me  # noqa: E402

EX = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "engine_dyno"))


def _open_all():
    from app.store import Store
    st = Store()
    return st, [st.open_file(os.path.join(EX, f)).id for f in me.FILES]


def _sig(st, rid, name):
    t, y = st.signal(f"{rid}/{name}")
    return np.asarray(t, dtype=float), np.asarray(y, dtype=float)


def test_the_answers_are_in_the_data():
    """The run-up shakes hardest (below 300 Hz) where the 2nd order crosses the mount's 142 Hz - near 4260 RPM, inside
    the sweep's vibration hump; the envelope's spectrum in the hold has its line at 3.57 x the shaft (the bearing),
    and the app's own spectrum (svcore.analysis.fft_for) finds it."""
    from svcore.analysis import fft_for
    st, (sweep, run) = _open_all()
    t, a = _sig(st, run, "block.accel [g]")
    _, rpm = _sig(st, run, "engine.rpm")
    assert len(t) == 40000 and abs(t[1] - t[0] - 0.0005) < 1e-9
    f = np.fft.rfftfreq(len(a), 0.0005)
    spec = np.fft.rfft(a)
    spec[f > 300] = 0
    low = np.fft.irfft(spec, len(a))
    w = 200                                                             # 0.1 s windows
    rms = np.sqrt(np.mean(low[: len(a) // w * w].reshape(-1, w) ** 2, axis=1))
    k = int(np.argmax(rms))
    assert 4000 < rpm[k * w:(k + 1) * w].mean() < 4550
    _, vib = _sig(st, sweep, "Vibration_g")
    _, srpm = _sig(st, sweep, "RPM")
    assert 4000 <= srpm[int(np.argmax(vib))] <= 4500
    shaft = rpm[t > 15].mean() / 60
    te, env = _sig(st, run, "block.accel_env [g]")
    fx, mag = fft_for("e", 0, te, env, "hanning", 15.0, 20.0, "welch", {})
    band = (fx > 20) & (fx < 600)
    peak = float(fx[band][np.argmax(mag[band])])
    assert abs(peak - me.BPFO * shaft) < 1.5 and abs(peak / shaft - round(peak / shaft)) > 0.3   # not an engine order


@pytest.mark.parametrize("lang,suffix", [("en", ""), ("he", ".he")])
def test_the_layout_and_report_fit_the_recordings(lang, suffix):
    """Every plot of the layout finds its signals in its own file (contours, spectrogram, spectra, histograms), and every
    value and part of the report (the .md the command line reads: the same text without the tabs' figures) is filled."""
    from app.autoreport import prepare
    from app.reportdoc import field_context
    from svcore import templates as tplm
    from svcore.docfields import evaluate_fields
    with open(os.path.join(EX, f"engine_dyno.template{suffix}.json"), encoding="utf-8") as f:
        tpl = json.load(f)
    with open(os.path.join(EX, f"engine_dyno_report{suffix}.md"), encoding="utf-8") as f:
        md = f.read()
    assert tpl["id"].endswith("-" + lang)
    assert tpl["report"]["text"] == me.report(lang, app=True) and md == me.report(lang, app=False)
    tabs = me.WORDS[lang]["tabs"]
    assert all(f"[[{n}" in tpl["report"]["text"] and f"[[{n}" not in md for n in tabs[:3])
    st, rids = _open_all()
    runs = st.list()
    e = tplm.expand(tpl, [tpl])
    bind = tplm.auto_bind(e, runs)
    assert [bind[s["id"]] for s in tpl["slots"]] == rids
    res = tplm.resolve(tpl, [tpl], bind, runs)
    assert res["missing"] == [] and res["dropped"] == [] and [t["name"] for t in res["tabs"]] == tabs
    assert [[p["mode"] for p in t["plots"]] for t in res["tabs"]] == [
        ["contour"] * 4, ["spec", "time", "time"], ["fft", "fft", "time", "spec"], ["hist", "hist"]]
    assert all(len(p["signals"]) == 3 for p in res["tabs"][0]["plots"]) and res["tabs"][1]["sharedStates"]
    _, items, problems = prepare(st, md, rids, lang)
    assert problems == [] and not [it for it in items if it.get("error")]
    assert {it["part"] for it in items if it["kind"] == "part"} == {"toc", "states", "tracking"}
    values = [it for it in items if it["kind"] == "value"]
    out = evaluate_fields(values, field_context(st))
    assert not [r for r in out if r.get("error")], [r for r in out if r.get("error")][:3]
    text = {v["src"].strip(): r["text"] for v, r in zip(values, out) if not v.get("assign")}
    assert 3000 <= float(text["mean({RPM}, tb - 0.2, tb + 0.2) :.0f"]) <= 3500
    assert 70 <= float(text["mean({Throttle_pct}, tb - 0.2, tb + 0.2) :.0f"]) <= 90
    assert 4000 <= float(text["mean({RPM}, tv - 0.2, tv + 0.2) :.0f"]) <= 4500
    assert 4000 <= float(text["mean({engine.rpm}, tr - 0.05, tr + 0.05) :.0f"]) <= 4550
    assert abs(float(text["3.57 * mean({engine.rpm}, 15, 20) / 60 :.1f"]) - 178.5) < 0.5


def test_a_report_page_with_contours_draws_its_other_plots():
    """The example's report has contours, spectrograms and spectra in one tab: the HTML page draws a picture for each
    picture mode (report.plot_section_html - no canvas) and viewer.js must leave every one of them out, or the page's
    script stops at the first and the live plots after it stay empty (it did for a histogram or contours)."""
    import re
    from app import report
    p = {"title": "x", "caption": "", "signals": []}
    pictures = [m for m in ("time", "xy", "fft", "spec", "xyz", "hist", "contour", "step", "env")
                if 'class="canvas"' not in report.plot_section_html({**p, "mode": m}, 0, {"plot": "Plot"}, "light", "")]
    assert set(pictures) >= {"spec", "xyz", "hist", "contour"}
    with open(os.path.join(os.path.dirname(report.__file__), "report_assets", "viewer.js"), encoding="utf-8") as f:
        js = f.read()
    skipped = set(re.findall(r'"(\w+)"', re.search(r"\[([^\]]*)\]\.indexOf\(spec\.mode\) >= 0\) return;", js).group(1)))
    assert set(pictures) <= skipped, set(pictures) - skipped
