"""IV7b: investigation cases in the report - a case goes in FROZEN (its part built once now, its picture kept in the
session) or LIVE (its part's marker, computed again each time the report is built), with its name as the heading, its
status, how it is there and the user's conclusion. On the example pair (examples/param_change): a report with one
frozen and one live case, in HTML and Word, in English and Hebrew; after file B changes, the live case follows it and
the frozen one does not.

    python -m pytest tests/e2e/test_cases_report.py -q
"""
import os
import shutil
import zipfile

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg, save_as  # noqa: E402,F401

PAIR = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "param_change")
FILES = ("pump_kt050.csv", "pump_kt055.csv")
OUT = "/tmp/iv7b"


@pytest.fixture(autouse=True)
def _pair(pg):
    for f in FILES:
        shutil.copy(os.path.join(PAIR, f), os.path.join(pg.env["data"], f))
    yield


def _answered(pg, timeout=60000):
    pg.wait_for_function("""(() => { const s = document.querySelector('.pv-section');
      return s && s.dataset.busy === '0' && s.dataset.n !== '' && window.__sv.state().busy === 0; })()""", timeout=timeout)


def _case(pg):
    """The pair's case: Where they parted, with a status and a conclusion."""
    open_files(pg, *FILES)
    pg.evaluate("window.__sv.setState({ panel: 'investigate', panelChosen: true })")
    pg.click(".investigate .inv-wc")
    _answered(pg)
    pg.wait_for_function("(window.__sv.state().ws.cases || []).length === 1", timeout=30000)
    cid = S(pg, "s.ws.cases[0].id")
    row = pg.locator(f".cs-row[data-id='{cid}']")
    row.locator(".cs-conclusion").fill("the torque parted first; kt is the cause we changed")
    row.locator(".cs-conclusion").press("Enter")
    row.locator(".cs-status").select_option("explained")
    pg.wait_for_function("window.__sv.state().ws.cases[0].status === 'explained' && !!window.__sv.state().ws.cases[0].conclusion")
    return cid


def _add(pg, cid, item):
    pg.evaluate("window.__sv.setState({ panel: 'investigate', toasts: [] })")
    pg.click(f".cs-row[data-id='{cid}'] .cs-more")
    pg.locator(".menu.ctx button", has_text="Add to the report").hover()
    n = S(pg, "(s.ws.report && s.ws.report.doc ? s.ws.report.doc.text : '').length")
    pg.locator(".menu.ctx.sub button", has_text=item).first.click()
    pg.wait_for_function(f"(window.__sv.state().ws.report?.doc?.text || '').length > {n}", timeout=60000)


def _export(pg, name):
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_selector(".rd .rd-text")
    for item, ext in ((None, "html"), ("Word", "docx")):
        if item is None:
            pg.locator(".replay-make").click()
        else:
            pg.locator(".rd-export").click()
            pg.locator(".menu.ctx button", has_text=item).first.click()
        save_as(pg, f"{name}.{ext}")
        pg.wait_for_function(f"[...document.querySelectorAll('.toast')].some(t => t.innerText.includes('{name}.{ext}'))", timeout=90000)
    pg.locator(".areas button[data-area=report]").click()          # back to the area it was opened from
    os.makedirs(OUT, exist_ok=True)
    html = open(os.path.join(pg.env["out"], f"{name}.html"), encoding="utf-8").read()
    with zipfile.ZipFile(os.path.join(pg.env["out"], f"{name}.docx")) as z:
        word = z.read("word/document.xml").decode("utf-8")
    for ext in ("html", "docx"):
        shutil.copy(os.path.join(pg.env["out"], f"{name}.{ext}"), os.path.join(OUT, f"{name}.{ext}"))
    return html, word


def test_one_frozen_and_one_live_case_in_html_and_word_and_the_live_one_follows_its_files(pg):
    cid = _case(pg)
    _add(pg, cid, "As it is now (frozen)")
    _add(pg, cid, "Computed again each time (live)")
    text = S(pg, "s.ws.report.doc.text")
    assert "[[parted A B]]" in text                                     # the first two recordings: by tag
    assert text.count("**Conclusion:** the torque parted first") == 2 and text.count("*Status: Explained*") == 2
    assert "Frozen on" in text and "pump_kt050.csv, pump_kt055.csv" in text and "(asset:" in text
    assert len(S(pg, "Object.keys(s.ws.report.assets || {})")) == 1   # the frozen heat map kept in the session
    html, word = _export(pg, "cases_en")
    for doc in (html, word):
        assert doc.count("the torque parted first") == 2 and doc.count("Explained") >= 2
        assert doc.count("0.055") >= 2                                  # what differs in the inputs, in both cases
    # file B becomes A: the live case follows (nothing differs now), the frozen one keeps what it said
    shutil.copy(os.path.join(PAIR, FILES[0]), os.path.join(pg.env["data"], FILES[1]))
    os.utime(os.path.join(pg.env["data"], FILES[1]), None)
    pg.evaluate("window.__sv.setState({ toasts: [] })")
    pg.locator(".area-tools .refresh-btn").click()
    pg.wait_for_selector(".toast:has-text('pump_kt055')", timeout=30000)
    html2, word2 = _export(pg, "cases_en_after")
    for before, after in ((html, html2), (word, word2)):
        assert after.count("0.055") == before.count("0.055") - 1        # only the frozen one still says it
        assert after.count("the torque parted first") == 2


def test_hebrew_report_with_a_frozen_and_a_live_case(pg):
    cid = _case(pg)
    pg.evaluate("() => window.__sv.state().commit(ws => { delete ws.report; return ws; })")
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    pg.wait_for_function("document.documentElement.dir === 'rtl'")
    pg.wait_for_function("/[\\u0590-\\u05FF]/.test(document.querySelector('.cs-list h3')?.innerText || '')")
    pg.click(f".cs-row[data-id='{cid}'] .cs-more")
    pg.locator(".menu.ctx button", has_text="להוסיף לדוח").hover()
    pg.locator(".menu.ctx.sub button", has_text="מוקפא").first.click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('הוקפא')", timeout=60000)
    pg.click(f".cs-row[data-id='{cid}'] .cs-more")
    pg.locator(".menu.ctx button", has_text="להוסיף לדוח").hover()
    pg.locator(".menu.ctx.sub button", has_text="(חי)").first.click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('[[parted A B]]')", timeout=30000)
    text = S(pg, "s.ws.report.doc.text")
    assert S(pg, "s.ws.report.lang") == "he" and text.count("**מסקנה:**") == 2 and text.count("*מצב: הוסבר*") == 2
    html, word = _export(pg, "cases_he")
    for doc in (html, word):
        assert doc.count("the torque parted first") == 2 and doc.count("הוסבר") >= 2
        assert doc.count("0.055") >= 2
    assert 'dir="rtl"' in html or "rtl" in html
