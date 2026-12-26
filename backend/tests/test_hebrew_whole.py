"""A Hebrew report is in Hebrew (2026-12-25: a Hebrew-speaking engineer read "אמת has no velocity; זוויות: אמת has no attitude of
its own in angles" and a table of "horizontal error"): every sentence the server says of a generic recording - the line, the list
of what stands out, the chain, both ready reports - has no Latin word but the file's own names, units and acronyms."""
import os
import re
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
sys.path[:0] = [os.path.join(ROOT, "backend"), os.path.join(ROOT, "tools", "recordings")]
from app import autoreport  # noqa: E402
from app.departures import departures, short_of, text_of  # noqa: E402
from app.reportparts_base import hold_names  # noqa: E402
from app.reportparts_chain import record_words, run_chain  # noqa: E402
from app.run_line import line  # noqa: E402
from app.store import Store  # noqa: E402
from svcore.chain import RECORD  # noqa: E402

UNITS = set("m s ms hz khz db deg rad g kg nm km cm mm kt v a w n pa bar rpm us utc".split())
# names of the application, of file kinds, the angles' and the guide's symbols
KNOWN = UNITS | {"signal", "viewer", "signalviewer", "nan", "inf", "alpha", "beta", "nz"}
GUIDE = {w.lower() for t in RECORD.values() for w in re.findall(r"[A-Za-z][A-Za-z']*", record_words(t, "he").replace("_", " "))} | {"system", "chirp", "cmd", "act", "throttle"}       # what to record, by the guide's names
CODE = ("id", "ids", "signals", "also", "stage", "kind", "element", "file", "status", "sources", "channel", "ref", "object", "names", "name", "options", "plan", "code", "runId", "mode", "record", "numbers")


def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            if k not in CODE:
                yield from strings(v)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from strings(v)


def latin(text, own):
    for rx in (r"`[^`]*`", r"\]\([^)]*\)", r"<[^>]+>", r"\[\[[^\]]*\]\]", r"https?://\S+"):
        text = re.sub(rx, " ", text)
    return [w for w in re.findall(r"[A-Za-z][A-Za-z']+", text) if not w.isupper() and w.lower() not in own and w.lower() not in KNOWN | GUIDE]


def three_solutions():
    t = np.arange(0, 200, 0.1)
    m, r = 1 / 111194.9, np.random.default_rng(3)
    out = {"time": t}
    for k, away in (("ins1", 0 * t), ("ins2", np.interp(t, [90, 120, 126], [0, 35, 0])), ("ins3", 0 * t + 0.6)):
        w = np.cumsum(r.normal(0, 0.01, len(t)))
        out.update({f"{k}.lat": 32 + (15 * t + away + w) * m, f"{k}.lon": 35 + 400 * np.sin(t / 40) * m / np.cos(np.radians(32)), f"{k}.alt": 100 + w,
                    f"{k}.vn": 15 + 0 * t, f"{k}.ve": 10 * np.cos(t / 40), f"{k}.vd": 0 * t})
    return pd.DataFrame(out)


def a_bench():
    """a loop that answers steps, with an overshoot, and a temperature: nothing of a vehicle"""
    t = np.arange(0, 60, 0.02)
    sp = np.where(t < 10, 0.0, np.where(t < 30, 1.0, np.where(t < 45, 2.0, 0.5)))
    y, v = np.zeros(len(t)), 0.0
    for k in range(1, len(t)):
        v += 0.02 * (16 * (sp[k] - y[k - 1]) - 3.2 * v)
        y[k] = y[k - 1] + 0.02 * v
    return pd.DataFrame({"time": t, "valve.position_cmd": sp, "valve.position": y, "oil.temperature": 40 + 0.1 * t})


def frame(which):
    import variants
    return three_solutions() if which == "three" else a_bench() if which == "bench" else variants.faulty(which)[3].iloc[::4]


@pytest.mark.parametrize("which", ["three", "bench", 5, 10], ids=["three solutions", "a bench", "a plane", "a missile"])
def test_every_sentence_of_a_hebrew_report_is_hebrew(tmp_path, which):
    f = tmp_path / "ניסוי_3.csv"
    frame(which).to_csv(f, index=False)
    s = Store()
    rid = s.open_file(str(f)).id
    own = {w.lower() for n in s.get(rid).run.signals for w in re.findall(r"[A-Za-z][A-Za-z']*", n.replace("_", " "))} | {n.lower() for n in s.get(rid).run.signals} | {"csv"}
    said = [t for i in departures(s, rid, "he")["items"] for t in (text_of(i, "he"), short_of(i, "he"))]
    said += [t for t in (*strings(line(s, rid, "he")), *strings(run_chain(s, rid, lang="he"))) if " " in t.strip()]      # (one word alone is a code)
    for kind in ("auto", "chain"):
        out = str(tmp_path / (kind + ".md"))
        autoreport.make(s, [rid], out, "md", "he", kind=kind)
        text = re.sub(r"```.*?```", " ", open(out, encoding="utf-8").read(), flags=re.S)
        said += [x for x in text.split("\n") if " " in x.strip()]
        assert not re.search("[\u2066-\u2069]", text)                       # source text: a name in it is found and copied as it is
    # the page a reader sees: the file's name is held in its own direction wherever it stands in a sentence
    out = str(tmp_path / "page.html")
    autoreport.make(s, [rid], out, "html", "he")
    main = re.sub(r"<(script|style|code|pre|h[1-6]|title|details|iframe)\b.*?</\1>|<[^>]+>", " ", open(out, encoding="utf-8").read().split("<main>", 1)[1].split("</main>", 1)[0], flags=re.S)
    assert "\u2066ניסוי_3.csv\u2069" in main and not re.search(r"(?<!\u2066)ניסוי_3\.csv", main), re.findall(r".{0,40}(?<!\u2066)ניסוי_3\.csv.{0,30}", main)[:5]
    bad = {w: t for t in said for w in latin(t, own)}
    assert not bad, "not translated:\n" + "\n".join("%s | %s" % (w, t[:200]) for w, t in sorted(bad.items())[:30])


def test_what_to_record_is_names_only():
    assert not GUIDE & {"the", "and", "a", "of", "beside", "recording", "file", "none", "outputs", "record", "camera", "limits"}, sorted(GUIDE)


def test_a_files_name_is_held_once_and_code_is_not_touched():
    held = hold_names("ניסוי_3.csv, 230 ש׳ - `ניסוי_3.csv`, [ניסוי_3.csv](a/ניסוי_3.csv) \u2068ניסוי_3.csv\u2069; Signal Viewer 1.62.0", ["ניסוי_3.csv", "run"])
    assert held == "\u2066ניסוי_3.csv\u2069, 230 ש׳ - `ניסוי_3.csv`, [\u2066ניסוי_3.csv\u2069](a/ניסוי_3.csv) \u2068ניסוי_3.csv\u2069; \u2066Signal Viewer 1.62.0\u2069"
    assert hold_names("the run", ["run"]) == "the run"               # (a name with no extension is a word like any other)


@pytest.mark.parametrize("which", ["three", "bench", 5], ids=["three solutions", "a bench", "a plane"])
def test_the_page_knows_every_place_a_sentence_with_direction_marks_comes_in(tmp_path, which):
    """The marks a sentence is drawn with never stay in what the page keeps (a hint or a title is saved): api.ts takes them off by the
    keys that hold sentences - a new key with such a sentence must be among them."""
    from fastapi.testclient import TestClient
    from app.main import app
    api = open(os.path.join(ROOT, "frontend", "src", "api.ts"), encoding="utf-8").read()
    known = set(re.findall(r'"(\w+)"', re.search(r"const SENTENCES = new Set\(\[(.*?)\]\)", api, re.S)[1]))
    f = tmp_path / "rec.csv"
    frame(which).to_csv(f, index=False)
    client, found = TestClient(app), {}

    def walk(x, key):
        if isinstance(x, str):
            if re.search("[\u2066-\u2069]", x):
                found.setdefault(key, x)
        elif isinstance(x, dict):
            for k, v in x.items():
                walk(v, k)
        elif isinstance(x, list):
            for v in x:
                walk(v, key)

    got = client.post("/api/files/open", json={"paths": [str(f)]}).json()
    rid = (got if isinstance(got, list) else got.get("runs") or got["opened"])[-1]["id"]
    try:
        for lang in ("he", "en"):
            walk(client.get("/api/runs/%s/line?lang=%s" % (rid, lang)).json(), "")
            walk(client.post("/api/chain", json={"runId": rid, "lang": lang}).json(), "")
    finally:
        client.delete("/api/runs/%s" % rid)
    assert found and not set(found) - known, {k: v for k, v in found.items() if k not in known}


def test_what_is_written_in_a_hebrew_page_keeps_its_names_numbers_and_ranges():
    from app.report import names_ltr, page_ltr
    held = lambda s: names_ltr(s, True).replace("\u2066", "<").replace("\u2069", ">")                  # noqa: E731
    assert held("נתונים: טיסה_7.csv – CSV, 230.7 ש'") == "נתונים: <טיסה_7.csv> – <CSV>, 230.7 ש'"       # (was read 230.7_טיסה)
    assert held("שגיאת RMS 1.152. 11 מדרגות") == "שגיאת <RMS 1.152>. 11 מדרגות"
    assert held("ctrlSpeed: 11 מדרגות, RMS 11.5 מ׳") == "<ctrlSpeed>: 11 מדרגות, <RMS> 11.5 מ׳"          # (the number is the word's)
    assert held("באוויר\u00a03.2\u00a0–\u2060\u00a0130\u00a0ש'") == "באוויר\u00a0<3.2\u00a0–\u2060\u00a0130>\u00a0ש'"
    assert held("נשאר (50.8 – 55.8)") == "נשאר (<50.8 – 55.8>)" and held("5 – 6") == "<5 – 6>"
    assert names_ltr("5 – 6 GPS") == "5 – 6 GPS"                                                          # an English line: as it is
    page = page_ltr("<p title='a > b GPS'>ש&#x27; GPS &lt;x&gt;</p><code>ב GPS</code><script>'ב GPS'</script>")
    assert page == "<p title='a > b GPS'>ש' \u2066GPS\u2069 &lt;\u2066x\u2069&gt;</p><code>ב GPS</code><script>'ב GPS'</script>"


def test_a_hebrew_reports_headings_stand_on_one_side():
    from app.reportdoc import _hebrew_dirs
    assert _hebrew_dirs('<h2 dir="auto" id="x">logger.h5</h2>') == '<h2 dir="rtl" id="x"><bdi>logger.h5</bdi></h2>'
    assert _hebrew_dirs('<p dir="auto">An English line.</p>') == '<p dir="auto">An English line.</p>'
