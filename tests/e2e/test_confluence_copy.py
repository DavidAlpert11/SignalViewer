"""CP1 (owner, 2026-11-18): Copy for Confluence. The plot's menu saves the page with every sample (attached to the
Confluence page) and puts two flavours on the clipboard: text/plain is the HTML macro's few lines that show that
attachment, text/html the picture + statistics + notes for a straight paste. Confluence is stood in for by a page
(its <meta name="ajs-page-id">) that holds the copied lines as the macro renders them, its attachment served at
/download/attachments/<page>/<name>: the plot is drawn in its frame, zooms, its lines go on and off - twice on one
page without the two meeting; not yet attached, the macro says what to do. A straight paste into an editor
(contenteditable) gets the picture and the table, no script."""
import json
import os
import re

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import settings_section  # noqa: E402
from test_features import menu_item, env, open_files, pg, save_as, sig  # noqa: E402,F401

CONF = "http://confluence.test"


def _copy(pg, name, label="Copy for Confluence"):
    pg.locator(".plot-more").first.click()
    menu_item(pg, label)                                    # (DS2: in Save / export / share ▸)
    save_as(pg, name)
    pg.wait_for_selector(f".toast:has-text('Saved {name}')", timeout=30000)


def _confluence(ctx, body, attachment=None):
    """A Confluence page (id 4711) with `body` in it; its attachment plot.html is `attachment` (else 404)."""
    page = ctx.new_page()
    page.route(CONF + "/download/attachments/4711/plot.html", lambda r: r.fulfill(status=200, body=attachment, content_type="text/html; charset=utf-8")
               if attachment else r.fulfill(status=404, body="no"))
    page.route(CONF + "/pages/viewpage.action", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8",
               body='<html><head><meta name="ajs-page-id" content="4711"><meta name="ajs-context-path" content=""></head>'
                    '<body><h1 id="own">Confluence page</h1>%s</body></html>' % body))
    page.goto(CONF + "/pages/viewpage.action")
    return page


def test_copy_for_confluence_is_interactive_in_the_macro_and_static_when_pasted(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.evaluate("window.__sv.setState(s => ({ ws: { ...s.ws, notes: [{ id: 'n1', t: 5, text: 'gear change' }] } }))")
    _copy(pg, "plot.html")
    saved = open(os.path.join(pg.env["out"], "plot.html"), encoding="utf-8").read()
    data = json.loads(re.search(r'id="sv-data">(.*?)</script>', saved, re.S).group(1).replace("<\\/", "</"))
    assert data["tabs"][0]["plots"][0]["signals"][0]["levels"][-1]["n"] == 3000      # every sample of the recording
    text = pg.evaluate("navigator.clipboard.readText()")
    rich = pg.evaluate("""async () => { const it = (await navigator.clipboard.read())[0];
        return await (await it.getType('text/html')).text(); }""")
    assert len(text) < 4000 and "<iframe" in text and "plot.html" in text      # the macro: a few lines, never the data
    assert "<script" not in rich and "data:image/png;base64," in rich and "gear change" in rich and "Speed" in rich

    # not attached yet: the macro says so
    ctx = pg.context
    page = _confluence(ctx, text)
    page.wait_for_selector("text=is not attached to this page")
    page.close()
    # attached: the HTML macro's lines twice on one page among the page's own content
    page = _confluence(ctx, '<div class="m1">%s</div><p>between</p><div class="m2">%s</div>' % (text, text), saved)
    frames = page.locator("iframe")
    assert frames.count() == 2
    page.wait_for_function("""() => [...document.querySelectorAll('iframe')].every(f => f.contentDocument
        && f.contentDocument.querySelector('.canvas canvas') && f.getBoundingClientRect().height > 300)""", timeout=15000)
    assert page.evaluate("getComputedStyle(document.getElementById('own')).fontSize") == "32px"   # the page's own styles untouched
    f1 = page.frame_locator(".m1 iframe")
    assert "gear change" in f1.locator("body").inner_text() and "Max" in f1.locator("table").inner_text()
    # lines on and off: the legend chip in the first copy only
    chip = f1.locator(".legend .chip").first
    chip.click()
    assert "off" in (chip.get_attribute("class") or "")
    assert "off" not in (page.frame_locator(".m2 iframe").locator(".legend .chip").first.get_attribute("class") or "")
    # zoom: a drag across the plot redraws it on the narrower range; a double-click leaves the zoom
    canvas = f1.locator(".canvas canvas").first
    page.mouse.move(0, 0)
    whole = canvas.screenshot()
    box = f1.locator(".canvas .u-over").bounding_box()
    page.mouse.move(box["x"] + box["width"] * 0.3, box["y"] + box["height"] / 2)
    page.mouse.down(); page.mouse.move(box["x"] + box["width"] * 0.5, box["y"] + box["height"] / 2, steps=8); page.mouse.up()
    page.mouse.move(0, 0)
    page.wait_for_timeout(400)
    zoomed = canvas.screenshot()
    assert zoomed != whole
    page.mouse.dblclick(box["x"] + box["width"] * 0.4, box["y"] + box["height"] / 2)
    page.mouse.move(0, 0)
    page.wait_for_timeout(400)
    assert canvas.screenshot() != zoomed                          # (a click also places the cursor: not == whole)
    # cursor: the value under the pointer shows in the legend
    page.mouse.move(box["x"] + box["width"] * 0.4, box["y"] + box["height"] / 2)
    page.wait_for_timeout(200)
    assert f1.locator(".legend .chip .val").first.inner_text().strip() != ""

    # a straight paste (Ctrl+V into an editor): the static flavour - picture and table, no script
    page.set_content('<div id="ed" contenteditable="true" style="min-height:50px"></div>')
    page.click("#ed")
    page.keyboard.press("Control+v")
    page.wait_for_selector("#ed img")
    assert page.locator("#ed table").count() >= 1 and page.locator("#ed script").count() == 0
    page.close()


def _render_user_macro(template, markup):
    """Confluence's part, stood in for: the user macro's Velocity with the parameters of `markup` and page 4711."""
    m = re.fullmatch(r"\{signalviewer:file=([^|}]+)\|height=(\d+)\}", markup)
    assert m, markup
    import html as H
    body = "\n".join(ln for ln in template.splitlines() if not ln.startswith("##"))
    return (body.replace("$!generalUtil.htmlEncode($!paramfile)", H.escape(m.group(1)))
            .replace("$!generalUtil.htmlEncode($!paramheight)", m.group(2))
            .replace("$!content.id", "4711").replace("$!req.contextPath", ""))


def test_copy_for_confluence_with_the_signal_viewer_user_macro(pg):
    """CP3 (owner, 2026-11-22): Settings -> Copy for Confluence: Signal Viewer macro. The copy is the macro's markup;
    the template (saved from Settings for the administrator) renders the plot live in a page - one without the
    meta tags too: Confluence gives the user macro the page itself."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.evaluate("window.__sv.setState({ confluenceMacro: 'user' })")
    _copy(pg, "plot.html")
    pg.wait_for_selector(".toast:has-text('Insert > Markup')")
    text = pg.evaluate("navigator.clipboard.readText()")
    assert text.startswith("{signalviewer:file=plot.html|height=")
    saved = open(os.path.join(pg.env["out"], "plot.html"), encoding="utf-8").read()
    # the template, as the Settings button saves it
    pg.evaluate("window.__sv.setState({ settingsOpen: true })")
    settings_section(pg, "confluence")
    pg.locator(".set-confluence .seg button", has_text="Signal Viewer macro").wait_for()
    assert (pg.locator(".set-confluence .seg button.on").text_content() or "").strip() == "Signal Viewer macro"     # off screen: innerText is empty
    pg.locator(".set-confluence-save").click()
    save_as(pg, "macro.txt")
    pg.wait_for_selector(".toast:has-text('User Macros')", timeout=15000)
    tpl = open(os.path.join(pg.env["out"], "macro.txt"), encoding="utf-8").read()
    page = pg.context.new_page()
    page.route(CONF + "/download/attachments/4711/plot.html", lambda r: r.fulfill(status=200, body=saved, content_type="text/html; charset=utf-8"))
    page.route(CONF + "/display/X", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8",
               body="<html><body><h1>Page</h1>%s</body></html>" % _render_user_macro(tpl, text)))
    page.goto(CONF + "/display/X")
    page.wait_for_function("""() => { const f = document.querySelector('.sv-clip iframe');
        return f && f.contentDocument && f.contentDocument.querySelector('.canvas canvas') && f.getBoundingClientRect().height > 300; }""", timeout=15000)
    page.close()


def test_send_to_confluence_from_the_app(pg):
    """CP4 (owner, 2026-11-22: "the most important: a good way to throw an interactive plot from the app straight to
    Confluence, the easiest way"): Settings -> Confluence once (address, token, Save and test: who you are); then the
    plot's menu -> Send to Confluence…, the page's link, OK - the page has the attachment and the macro, nothing saved,
    dragged or pasted. Against a stand-in for Confluence's REST API."""
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend", "tests"))
    from fake_confluence import TOKEN, Fake
    conf = Fake()
    conf.page["body"] = "<p>The bench run.</p><h2>Results</h2><p>r</p><h2>Notes</h2><p>n</p>"
    try:
        open_files(pg, "run_a.csv")
        sig(pg, "Speed").click()
        # not set up: the toast says where
        pg.locator(".plot-more").first.click()
        menu_item(pg, "Send to Confluence")
        pg.locator(".toast", has_text="not set up yet").wait_for(timeout=15000)
        pg.locator(".toast button", has_text="Open Settings").click()
        settings_section(pg, "confluence")
        pg.locator(".set-cf-url").fill(conf.url + "/display/ENG/Bench+run+7")     # a page's link: its server is kept
        pg.locator(".set-cf-token").fill(TOKEN)
        pg.locator(".set-cf-test").click()
        pg.locator(".set-cf-state.ok", has_text="Connected as Dana Tester").wait_for(timeout=15000)
        assert pg.locator(".set-cf-url").input_value() == conf.url
        if os.environ.get("SV_SHOTS"):
            pg.locator(".set-confluence-conn").scroll_into_view_if_needed()
            pg.screenshot(path=os.path.join(os.environ["SV_SHOTS"], "cf_settings.png"))
        assert pg.locator(".set-cf-token").input_value() == "" and "kept" in pg.locator(".set-cf-token").get_attribute("placeholder")
        pg.keyboard.press("Escape")
        # the plot -> the page
        pg.locator(".plot-more").first.click()
        menu_item(pg, "Send to Confluence")
        box = pg.locator(".dialog.small input")
        box.wait_for()
        box.fill(conf.url + "/pages/viewpage.action?pageId=4711")
        if os.environ.get("SV_SHOTS"):
            pg.screenshot(path=os.path.join(os.environ["SV_SHOTS"], "cf_send.png"))
        pg.locator(".dialog.small .btn.primary").click()
        # CP6: where on the page - its headings offered (the stand-in's page: one heading in it now)
        choice = pg.locator(".dialog.small .prompt-choice")
        choice.wait_for(timeout=15000)
        assert "Under" in " ".join(choice.locator("option").all_inner_texts())
        if os.environ.get("SV_SHOTS"):
            pg.screenshot(path=os.path.join(os.environ["SV_SHOTS"], "cf_where.png"))
        choice.select_option("after:0")
        pg.locator(".dialog.small .btn.primary").click()
        pg.locator(".toast", has_text="Sent:").wait_for(timeout=30000)
        assert "Bench run 7" in pg.locator(".toast", has_text="Sent:").inner_text()
        names = list(conf.attachments)
        assert len(names) == 1 and names[0].endswith(".html") and b'id="sv-data"' in conf.attachments[names[0]]["data"]
        assert conf.page["version"] == 4 and 'data-name="%s"' % names[0] in conf.page["body"]
        assert conf.page["body"].index("<h2>Results</h2>") < conf.page["body"].index('data-name=') < conf.page["body"].index("<h2>Notes</h2>")
        # again: the link offered is the last page; the attachment gets a new version, the page is left as it is
        pg.locator(".plot-more").first.click()
        menu_item(pg, "Send to Confluence")
        assert box.input_value().endswith("pageId=4711")
        pg.locator(".dialog.small .btn.primary").click()
        pg.locator(".toast", has_text="Sent again").wait_for(timeout=30000)
        assert conf.attachments[names[0]]["versions"] == 2 and conf.page["version"] == 4
        # the page in a browser (tools/try_confluence.py shows it the same way): the plot drawn, live, in its frame
        view = pg.context.new_page()
        view.goto(conf.url + "/display/ENG/Bench+run+7")
        view.wait_for_function("""() => { const f = document.querySelector('.sv-clip iframe');
            return f && f.contentDocument && f.contentDocument.querySelector('.canvas canvas') && f.getBoundingClientRect().height > 300; }""", timeout=20000)
        if os.environ.get("SV_SHOTS"):
            view.screenshot(path=os.path.join(os.environ["SV_SHOTS"], "cf_page.png"))
        view.close()
    finally:
        conf.close()


def test_drag_a_plot_or_a_tab_out_of_the_window(pg):
    """CP5 (owner, 2026-11-22: "hold the plot or the tab by its grip and drag it - HTML by default, else ask how"): the
    drag carries the interactive page as a file (DownloadURL - a folder or the desktop), its picture (text/html - Word,
    an e-mail, an editor) and its title; dropped outside the app, a toast offers Send to Confluence and Copy for
    Confluence. (A real drop onto the desktop is the system's: here the drag's data and the link are checked.)"""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_selector(".plot canvas")
    got = pg.evaluate("""async () => {
        const grip = document.querySelector('.plot-grip');
        const dt = new DataTransfer();
        grip.dispatchEvent(new DragEvent('dragstart', { dataTransfer: dt, bubbles: true }));
        const url = dt.getData('DownloadURL'), html = dt.getData('text/html'), text = dt.getData('text/plain'), uri = dt.getData('text/uri-list');
        await new Promise(r => setTimeout(r, 300));
        const href = url.split(':').slice(2).join(':');
        const page = await (await fetch(href)).text();
        const shown = await fetch(uri);                        // dropped on a browser: opened, not downloaded
        Object.defineProperty(dt, 'dropEffect', { value: 'copy' });   // a synthetic drag's dropEffect stays 'none' otherwise
        grip.dispatchEvent(new DragEvent('dragend', { dataTransfer: dt, bubbles: true }));
        return { uri, inline: (shown.headers.get('content-disposition') || '').startsWith('inline'), url, html: html.slice(0, 200), hasImg: html.includes('data:image/png;base64,'), text, page: page.slice(0, 4000), full: page.includes('id="sv-data"') };
    }""")
    assert got["url"].startswith("text/html:Plot 1.html:http://127.0.0.1:") and "/api/export/drag/" in got["url"]
    assert got["hasImg"] and "<h3>Plot 1</h3>" in got["html"] and got["text"] == "Plot 1"
    assert got["full"] and "<title>Plot 1</title>" in got["page"]
    assert got["uri"].endswith("Plot%201.html?view=1") and got["inline"]
    pg.locator(".toast", has_text="Dragged out").wait_for(timeout=10000)
    assert pg.locator(".toast", has_text="Dragged out").locator("button", has_text="Send to Confluence").count() == 1
    # a tab: its plots, the same way
    tabs = pg.evaluate("""() => { const t = document.querySelector('.tabs [role=tab]'); const dt = new DataTransfer();
        t.dispatchEvent(new DragEvent('dragstart', { dataTransfer: dt, bubbles: true }));
        return [dt.getData('application/x-sv-tab') !== '', dt.getData('DownloadURL')]; }""")
    assert tabs[0] and tabs[1].startswith("text/html:Tab 1.html:")
    # a drag that stays in the app (onto another tab) is a move, no toast
    n = pg.locator(".toast", has_text="Dragged out").count()
    pg.evaluate("""() => { const grip = document.querySelector('.plot-grip'); const dt = new DataTransfer();
        grip.dispatchEvent(new DragEvent('dragstart', { dataTransfer: dt, bubbles: true }));
        window.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true }));
        Object.defineProperty(dt, 'dropEffect', { value: 'move' }); grip.dispatchEvent(new DragEvent('dragend', { dataTransfer: dt, bubbles: true })); }""")
    pg.wait_for_timeout(300)
    assert pg.locator(".toast", has_text="Dragged out").count() == n


def _fake_confluence(pg):
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend", "tests"))
    from fake_confluence import TOKEN, Fake
    conf = Fake()
    conf.page["body"] = "<p>The bench run.</p><h2>Results</h2><p>r</p>"
    pg.evaluate("([u, t]) => fetch('/api/confluence', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({url: u, token: t})})",
                [conf.url, TOKEN])
    return conf


def _send_to_page(pg, conf):
    box = pg.locator(".dialog.small input")
    box.wait_for(timeout=15000)
    assert "[[signalviewer]]" in pg.locator(".dialog.small .prompt-note").inner_text()   # TB1: how to choose the spot
    box.fill(conf.url + "/pages/viewpage.action?pageId=4711")
    pg.locator(".dialog.small .btn.primary").click()
    pg.locator(".dialog.small .prompt-choice").wait_for(timeout=15000)
    pg.locator(".dialog.small .btn.primary").click()                                  # at the end of the page
    pg.locator(".toast", has_text="Sent:").wait_for(timeout=60000)


def _page_draws(pg, conf):
    view = pg.context.new_page()
    view.goto(conf.url + "/display/ENG/Bench+run+7")
    view.wait_for_function("""() => { const f = document.querySelector('.sv-clip iframe');
        return f && f.contentDocument && f.contentDocument.querySelector('canvas, img, .svl svg') && f.getBoundingClientRect().height > 300; }""", timeout=20000)   # R48-C3: Sweeps' charts live (SVG)
    view.close()


def test_send_the_whole_report_to_confluence(pg):
    """TB2: Report -> Export ▾ -> Send the whole report to Confluence…: the written report's live page on the page."""
    conf = _fake_confluence(pg)
    try:
        open_files(pg, "run_a.csv")
        sig(pg, "Speed").click()
        pg.locator(".areas button[data-area=report]").click()
        pg.locator(".rd-export").wait_for()
        pg.locator(".rd-export").click()
        pg.locator(".menu.ctx button", has_text="Send the whole report to Confluence").click()
        _send_to_page(pg, conf)
        names = [n for n in conf.attachments if n.endswith(".html")]
        assert len(names) == 1 and b'id="sv-data"' in conf.attachments[names[0]]["data"]
        assert 'data-name="%s"' % names[0] in conf.page["body"]
        _page_draws(pg, conf)
    finally:
        conf.close()


def test_send_a_sweeps_study_to_confluence(pg):
    """TB5: Sweeps File ▾ Export… -> the study's report to Confluence (its answer and charts), alone."""
    from test_sweeps_charts import _charts
    conf = _fake_confluence(pg)
    try:
        _charts(pg)
        pg.locator(".topbar .file-menu-btn").click()
        pg.locator(".menu.ctx button", has_text="Export…").first.click()
        dlg = pg.locator(".sw-export-dialog")
        for kind in ("table", "answer"):
            dlg.locator(f".sw-exp-row[data-kind='{kind}'] input").uncheck()
        dlg.locator(".sw-exp-row[data-kind='confluence'] input").check()
        dlg.locator(".sw-exp-go").click()                                         # no file: no folder asked
        _send_to_page(pg, conf)
        names = [n for n in conf.attachments if n.endswith(".html")]
        assert len(names) == 1
        _page_draws(pg, conf)
    finally:
        conf.close()
