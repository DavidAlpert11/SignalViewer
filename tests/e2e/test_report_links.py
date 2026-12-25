"""A link in a report goes to its place in it, or - an address outside - to a tab of its own; it never puts another page (the app
itself: "Starting...") in the report's place. Every kind of link a report can hold, in the app's preview and in the saved page.

    python -m pytest tests/e2e/test_report_links.py -q
"""
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, open_files, pg, save_as  # noqa: E402,F401
from test_report_doc import preview_has, write  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))
OUT = {"web": "https://example.invalid/a", "mail": "mailto:lab@example.invalid", "made": "https://github.com/DavidAlpert11/SignalViewer"}      # made: the page's own footer
TEXT = """# Links

[to beta](#h-beta) · [nested](#h-inside) · [nowhere](#no-such-place) · [percent](#100%) · [bare](#) · [web](https://example.invalid/a) · [mail](mailto:lab@example.invalid)
· [a file](runs/a.csv) · [root](/) · [script](javascript:document.title='x')

[[toc]]

[[bottomline | of dip.csv]]

## Alpha

""" + "filler\n\n" * 60 + """## Beta

beta text

### Inside

inside text

## Departures

[[gaps]]

## עברית

סוף
"""
# in the page: is the element of an id on screen, and its folded sections open
AT = """(id) => { const e = document.getElementById(id); if (!e) return false; for (let d = e.closest('details'); d; d = d.parentElement.closest('details')) if (!d.open) return false;
  const r = e.getBoundingClientRect(); return r.top >= -2 && r.top < innerHeight; }"""


def every_link(page, frame, alive, opened):
    """Presses each link of the page; `opened`: the outside addresses opened so far."""
    links = frame.evaluate("[...document.querySelectorAll('main a[href]')].map((a) => a.getAttribute('href'))")
    assert {"#h-beta", "#h-inside", "#no-such-place", "#100%", "#h-departures"} <= set(links) and any(x.startswith("#dep-") for x in links), links
    assert not any(x == "#" or x.startswith(("/", "runs", "javascript")) for x in links), links          # words, no links
    for n, href in enumerate(links):
        frame.evaluate("() => { document.querySelectorAll('details.sec').forEach((d) => { d.open = false; }); scrollTo(0, 0); }")
        before = opened()
        frame.evaluate("""(n) => { const a = [...document.querySelectorAll('main a[href]')][n]; for (let d = a.closest('details'); d; d = d.parentElement.closest('details')) d.open = true; }""", n)
        frame.locator("main a[href]").nth(n).click()
        if href[0] == "#":
            there = frame.evaluate("(h) => { try { h = decodeURIComponent(h); } catch { /* as it is */ } return document.getElementById(h) ? h : null; }", href[1:])
            if there:
                frame.wait_for_function(AT, arg=there, timeout=5000)
            assert opened() == before, href
        else:
            for _ in range(50):
                if len(opened()) > len(before):
                    break
                page.wait_for_timeout(100)
            assert [x for x in opened() if x not in before] == [href]
        page.wait_for_timeout(60)
        alive()


def test_every_link_of_a_report_in_the_preview_and_in_the_saved_page(pg):
    open_files(pg, "run_a.csv")
    here = pg.env["data"]
    import numpy as np
    t = np.arange(0, 120, 0.02)
    r = np.random.default_rng(3)
    y = 7 + r.normal(0, 0.02, t.size)
    y[(t > 70) & (t < 72)] -= 2
    np.savetxt(os.path.join(here, "dip.csv"), np.c_[t, y, r.normal(0, 1, t.size)], delimiter=",", header="time,p_out,x", comments="", fmt="%.4f")
    open_files(pg, "dip.csv", clear=True)
    pg.evaluate("() => { window.__opened = []; window.open = (u) => { window.__opened.push(u); return null; }; }")
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_selector(".rd .rd-text")
    write(pg, TEXT)
    preview_has(pg, "inside text", 'href="#dep-', "h-departures")
    page_of = lambda: next(f for f in pg.frames if f.parent_frame == pg.main_frame and f.evaluate("!!document.querySelector('main')"))       # noqa: E731
    pg.wait_for_function("document.querySelector('iframe.rd-frame')")
    pg.wait_for_timeout(1500)
    frame = page_of()

    def alive():
        assert frame.url == "about:srcdoc" and frame.evaluate("document.querySelector('h1')?.textContent").startswith("Links"), frame.url
    every_link(pg, frame, alive, lambda: pg.evaluate("window.__opened"))
    assert pg.evaluate("window.__opened") == list(OUT.values())
    # by the keyboard, and with the wheel pressed
    frame.evaluate("() => { document.querySelector('a[href=\"#h-beta\"]').focus(); }")
    pg.keyboard.press("Enter")
    frame.wait_for_function(AT, arg="h-beta")
    frame.locator(f"a[href='{OUT['web']}']").click(button="middle")
    pg.wait_for_function("window.__opened.length === 4")
    alive()

    # the same report as a file of its own
    pg.locator(".replay-make").click()
    save_as(pg, "links.html")
    path = os.path.join(pg.env["out"], "links.html")
    pg.wait_for_function("window.__sv.state().toasts.length > 0", timeout=60000)
    for _ in range(100):
        if os.path.isfile(path) and os.path.getsize(path):
            break
        pg.wait_for_timeout(200)
    ctx = pg.context.browser.new_context(viewport={"width": 1200, "height": 800})
    ctx.route(lambda u: u.startswith("http"), lambda r: r.fulfill(body="outside", content_type="text/html"))
    page = ctx.new_page()
    url = "file://" + path
    page.goto(url)
    page.wait_for_function("window.__svSections")
    # (a mail address is the mail program's: only that it does not leave the page)
    page.evaluate("() => { window.__mail = []; document.addEventListener('click', (e) => { const a = e.target.closest('a[href^=mailto]'); if (a) { e.preventDefault(); window.__mail.push(a.getAttribute('href')); } }); }")

    def outside():
        return [p.url for p in ctx.pages if p is not page and p.url.startswith("http")] + page.evaluate("window.__mail")

    def stays():
        assert page.url.split("#")[0] == url and page.locator("h1").first.inner_text().startswith("Links")
    every_link(page, page.main_frame, stays, outside)
    assert sorted(outside()) == sorted(OUT.values())
    ctx.close()
