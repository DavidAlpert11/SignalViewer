"""A navigation engineer working in Hebrew (2026-12-25): the line accused INS2 and the screen under it drew INS1; one event had
three sizes; the map's ground was -2.65 km by a coast; the files' list ran from left to right, a menu covered its own button.

    python -m pytest tests/e2e/test_nav_hebrew.py -q
"""
import os
import re
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from test_features import S, env, open_files, pg  # noqa: E402,F401
from test_open_drawn import _drawn  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend", "tests"))
LEFT, SECOND = "nav_compare.csv", "ניסוי_3.csv"


@pytest.fixture
def drawn(pg):
    from test_hebrew_whole import three_solutions
    d = three_solutions()
    d.iloc[::2].to_csv(os.path.join(pg.env["data"], LEFT), index=False, float_format="%.7f")
    d[["time"] + [c for c in d.columns if c.startswith(("ins1.", "ins3."))]].iloc[::2].rename(columns=lambda c: c.replace("ins1", "ניווט").replace("ins3", "אמת")).to_csv(
        os.path.join(pg.env["data"], SECOND), index=False, float_format="%.7f", encoding="utf-8")
    _drawn(pg, "short")
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    pg.wait_for_function("document.documentElement.dir === 'rtl' && window.__sv.state().heLoaded", timeout=20000)
    return pg


def _answered(pg, name):
    pg.wait_for_function("(n) => { const s = window.__sv.state(), id = s.runs.find(r => r.name === n)?.id; return id && s.chainOf[id] && document.querySelector('.run-answer'); }", arg=name, timeout=120000)
    pg.wait_for_function("document.querySelectorAll('.job').length === 0 && window.__sv.state().busy === 0", timeout=60000)


def test_the_screen_shows_what_the_line_accuses(drawn):
    pg = drawn
    # the files' list follows the page: the tick on the right, the name after it, the size on the left
    pg.keyboard.press("Control+o")
    from test_features import goto_folder
    goto_folder(pg, pg.env["data"])
    row = pg.locator(".fs-item", has_text=LEFT).first
    row.wait_for()
    tick, name, size = (row.locator(q).first.bounding_box() for q in (".fs-tick", ".fs-row bdi", ".size"))
    assert tick["x"] > name["x"] > size["x"], (tick, name, size)
    pg.keyboard.press("Escape")

    open_files(pg, LEFT, clear=False)
    _answered(pg, LEFT)
    line = plain(pg.locator(".run-answer").inner_text())
    size_ = float(re.search(r"עד ([\d.]+) מ׳ אופקית מהאמצע", line).group(1))
    assert "ins2" in line and "הושוו רק הפתרונות זה לזה" in line, line
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.check === 'navigation')", timeout=60000)
    pg.evaluate("(() => { const s = window.__sv.state(); window.__sv.setState({ ws: { ...s.ws, activeTab: s.ws.tabs.find(t => t.check === 'navigation').id } }); })()")
    first = S(pg, "s.ws.tabs.find(t => t.check === 'navigation').plots[0]")
    top = pg.evaluate("async (id) => (await (await fetch('/api/stats', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ signals: [id], t0: null, t1: null }) })).json()).stats[id].max", first["signals"][0]["sig"])
    assert "ins2" in first["title"] and top == pytest.approx(size_, abs=0.06), (first["title"], top, size_)      # the plot's peak is the line's number
    assert all("ins1" not in s["sig"] for p in S(pg, "s.ws.tabs.find(t => t.check === 'navigation').plots") for s in p["signals"])

    # a second file: the signal list stands on it, its name read from left to right
    open_files(pg, SECOND, clear=False)
    _answered(pg, SECOND)
    pg.wait_for_function("(n) => { const el = document.querySelector('.run-head .run-name'); return el && el.innerText.includes(n); }", arg=SECOND, timeout=30000)


def test_the_ground_under_the_mouse_is_the_elevation_datas(drawn):
    pg = drawn
    open_files(pg, LEFT, clear=False)
    pg.wait_for_selector(".globe3d", timeout=120000)
    pg.wait_for_function("(() => { const r = document.querySelector('.globe3d')?.getBoundingClientRect(); return !!r && r.width > 100 && r.height > 100; })()", timeout=60000)
    b = pg.evaluate("(() => { const r = document.querySelector('.globe3d').getBoundingClientRect(); return { x: r.x, y: r.y, width: r.width, height: r.height }; })()")
    seen = []

    def ground():                                        # one read: the box may go between a count and a read of it
        m = re.search(r"קרקע (?:≈ )?(-?[\d.,]+) (מ׳|ק״מ)", plain(pg.evaluate("document.querySelector('.g3-readout')?.innerText || ''")))
        if m:
            seen.append(float(m.group(1).replace(",", "")) * (1000 if m.group(2) == "ק״מ" else 1))

    for k in range(40):                                  # from the first frame on: the whole world's one tile stands in for the ground
        pg.mouse.move(b["x"] + b["width"] * (0.3 + 0.01 * (k % 20)), b["y"] + b["height"] * 0.65)
        pg.wait_for_timeout(150)
        if k % 4 == 3:                                   # it answers where the mouse rests
            pg.wait_for_timeout(500)
            ground()
    # the ground is the server's answer, later than any fixed rest on a busy machine: the mouse rests until it is said
    pg.wait_for_function("(document.querySelector('.g3-readout')?.innerText || '').includes('קרקע')", timeout=30000)
    ground()
    assert seen and min(seen) > -430 and max(seen) < 1500, seen
    text = plain(pg.locator(".g3-readout").inner_text())
    assert re.search(r"קרקע (≈ )?-?[\d.,]+ (מ׳|ק״מ)", text) and not re.search(r"\d (m|km)\b", text), text


def test_a_buttons_menu_opens_under_it(drawn):
    pg = drawn
    open_files(pg, SECOND, clear=False)
    btn = pg.locator(".stage-more")
    btn.wait_for()
    btn.click()
    menu = pg.locator("[role=menu]").first
    menu.wait_for()
    b, m = btn.bounding_box(), menu.bounding_box()
    assert m["y"] >= b["y"] + b["height"], (b, m)


def test_what_is_saved_in_hebrew_holds_no_direction_mark_and_what_is_drawn_does(drawn):
    pg = drawn
    marks = re.compile("[\u200e\u200f\u2066-\u2069]")
    sent = []
    pg.on("request", lambda r: sent.append((r.url, r.post_data)) if r.method in ("POST", "PUT") and r.post_data and "/api/" in r.url else None)
    open_files(pg, LEFT, clear=False)
    _answered(pg, LEFT)
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.check === 'navigation')", timeout=60000)
    pg.evaluate("(() => { const s = window.__sv.state(); window.__sv.setState({ ws: { ...s.ws, activeTab: s.ws.tabs.find(t => t.check === 'navigation').id } }); })()")
    pg.wait_for_selector("button.plot-title")
    made = S(pg, "s.runs.find(r => r.format === 'derived').signals.map(x => [x.name, x.params])")
    assert made and not marks.search(str(made)), made
    titles = S(pg, "s.ws.tabs.flatMap(t => [t.name, ...t.plots.map(p => p.title)])")
    assert any("ins2" in t for t in titles) and not any(marks.search(t) for t in titles), titles
    assert "\u2068ins2\u2069" in pg.locator("button.plot-title").first.text_content()              # on the screen the name is held
    pg.locator(".areas button[data-area=report]").click()
    pg.locator("button.rd-auto, .rd-start button, .rd-empty button").first.click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('[[')", timeout=60000)
    text = S(pg, "s.ws.report.doc.text")
    assert not marks.search(text), text
    pg.wait_for_timeout(4000)                                                                     # (the session is kept by itself)
    assert any("/autosave" in u for u, _b in sent)
    import json
    for url, body in sent:
        assert not marks.search(json.dumps(json.loads(body), ensure_ascii=False)) if body.startswith("{") else True, url


def test_text_copied_off_the_page_and_pasted_into_the_report_brings_no_mark_with_it(drawn):
    """What the page draws round a name stays on the page; a mark that is a person's own stays in their text."""
    pg = drawn
    open_files(pg, LEFT, clear=False)
    _answered(pg, LEFT)
    line = pg.locator(".run-answer")
    line.wait_for()
    assert re.search("[\u2066-\u2069]", line.text_content())
    pg.evaluate("() => { const r = document.createRange(); r.selectNodeContents(document.querySelector('.run-answer')); const s = getSelection(); s.removeAllRanges(); s.addRange(r); }")
    pg.keyboard.press("Control+c")
    pg.locator(".areas button[data-area=report]").click()
    box = pg.locator("textarea.rd-text")
    box.click()
    pg.keyboard.press("Control+End")
    pg.keyboard.press("Control+v")
    pg.wait_for_function("document.querySelector('textarea.rd-text').value.toLowerCase().includes('ins2')", timeout=10000)
    assert not re.search("[\u200e\u2066-\u2069]", box.input_value()), ascii(box.input_value())
    pg.evaluate("""() => { const d = new DataTransfer(); d.setData('text/plain', ' a\\u2068mine\\u2069 '); const e = new ClipboardEvent('paste', { clipboardData: d, bubbles: true, cancelable: true });
      window.__stopped = !document.querySelector('textarea.rd-text').dispatchEvent(e); }""")
    assert pg.evaluate("window.__stopped") is False                              # (not touched: the browser pastes it as it is)
