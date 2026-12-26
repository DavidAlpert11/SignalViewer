"""T18 / F28 / F30: Settings (theme, text size, how the timeline writes time), kept in the app folder -
not in the browser, whose storage is lost when the app starts on another port - and not changed by
opening a session; the timeline writes time like the axes by default."""
import json
import os
import urllib.request

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import settings_section  # noqa: E402
from test_features import S, env, open_files, pg, sig  # noqa: E402,F401


def _settings_file_when(pg, ok, timeout=10.0):
    """W11: the settings file is written 300 ms after a change (prefs.ts) - poll it, not a sleep."""
    import time
    path = os.path.join(pg.env["home"], ".signalviewer", "ui_settings.json")
    end = time.monotonic() + timeout
    d: dict = {}
    while time.monotonic() < end:
        try:
            d = json.load(open(path, encoding="utf-8"))
            if ok(d):
                return d
        except (OSError, ValueError):
            pass
        pg.wait_for_timeout(50)
    return d


def test_settings_kept_and_one_time_format(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.keyboard.press("c")                                   # the cursor on
    pg.wait_for_function("window.__sv.state().cursor.t1 !== null")
    t1 = S(pg, "s.cursor.t1")
    clock = pg.locator(".tl-clock").inner_text()
    assert abs(float(clock.split("/")[0]) - t1) < 0.006, (clock, t1)   # seconds, as the cursor (run_a: 30 s)

    pg.click(".topbar [aria-label='Settings']")
    settings_section(pg, "time")
    pg.locator(".dialog.settings button[role=radio]", has_text="Clock from the start").click()
    settings_section(pg, "look")
    pg.locator(".dialog.settings button[role=radio]", has_text="Dark").click()
    pg.locator(".dialog.settings button[role=radio]", has_text="112%").click()
    pg.keyboard.press("Escape")
    assert pg.locator(".tl-clock").inner_text().split("/")[1].strip() == "29.99"   # under a minute: s.ss from the start
    pg.wait_for_timeout(800)                                      # written to the app folder
    saved = json.load(open(os.path.join(pg.env["home"], ".signalviewer", "ui_settings.json")))
    assert saved["timeFormat"] == "clock" and saved["theme"] == "dark" and saved["uiScale"] == 1.12

    # a reload (a new start) keeps them, also the Inspector's state and the panel width (F30)
    pg.reload(); pg.wait_for_selector(".app")
    assert S(pg, "[s.theme, s.uiScale, s.timeFormat]") == ["dark", 1.12, "clock"]

    # a session saved with other choices does not change them (opened from outside, T54)
    state = pg.evaluate("fetch('/api/autosave').then(r => r.json()).then(j => j.state)")
    state["ui"].update({"theme": "light", "uiScale": 1.25})
    path = os.path.join(pg.env["out"], "other.svsession")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"format": "signalviewer-session", "version": 3, **state}, f)
    tok = json.load(open(os.path.join(pg.env["home"], ".signalviewer", "push.json")))["token"]
    req = urllib.request.Request(pg.env["url"] + "/api/open-external", data=json.dumps({"paths": [path]}).encode(),
                                 headers={"Content-Type": "application/json", "X-SV-Token": tok}, method="POST")
    urllib.request.urlopen(req).read()
    pg.locator(".dialog .btn", has_text="Open anyway").click()   # the work on screen has unsaved changes: asked first
    # the session was really opened (runs > 0 held already from the restored autosave: the test could end
    # before the page took the session, and the next test's page opened it instead)
    pg.wait_for_selector(".toast:has-text('Session opened')", timeout=30000)
    pg.wait_for_function("window.__sv.state().runs.length > 0")
    pg.wait_for_function("window.__sv.state().theme === 'dark' && window.__sv.state().uiScale === 1.12")   # (T2) the page took the session
    assert S(pg, "[s.theme, s.uiScale]") == ["dark", 1.12]


def test_line_defaults_and_apply_to_all(pg):
    """N3: Settings → New lines: the width and style of the lines added from now on (kept in the app
    folder); *Restyle all lines* (the plots' ⋯, UR14) gives them to the lines already drawn - one Undo."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    pg.click(".topbar [aria-label='Settings']")
    pg.locator(".set-line-width").fill("3")
    pg.locator(".set-line-style").select_option("dot")
    pg.keyboard.press("Escape")
    assert S(pg, "s.ws.tabs[0].plots[0].signals[0].width") == 2            # not restyled silently (MR4: the default is 2)
    sig(pg, "RPM").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots.some((p) => p.signals.some((s) => s.sig.endsWith('/RPM')))")
    rpm = S(pg, "s.ws.tabs[0].plots.flatMap((p) => p.signals).find((s) => s.sig.endsWith('/RPM'))")
    assert rpm["width"] == 3 and rpm["lineStyle"] == "dot"
    pg.wait_for_selector(".legend .sw.ls-dot")                              # the legend shows it dotted (W11: waited for)
    saved = _settings_file_when(pg, lambda d: d.get("lineWidth") == 3 and d.get("lineStyle") == "dot")
    assert saved["lineWidth"] == 3 and saved["lineStyle"] == "dot"
    # UR14: an action, not a setting - the plots' ⋯ (and Ctrl+K), no longer in Settings
    pg.click(".topbar [aria-label='Settings']")
    assert pg.locator(".set-lines-apply").count() == 0
    pg.keyboard.press("Escape")
    pg.click(".stage-bar .stage-more")
    pg.locator(".menu.ctx button", has_text="Restyle all lines").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots.flatMap((p) => p.signals).every((s) => s.width === 3 && s.lineStyle === 'dot')")
    pg.wait_for_selector(".toast:has-text('restyled')")
    pg.keyboard.press("Control+z")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots.flatMap((p) => p.signals).find((s) => s.sig.endsWith('/Speed')).width === 2")


def test_settings_filter_and_sections(pg):
    """UR22: a filter field finds a setting by its words (the rest hidden, an empty heading too; nothing found is
    said), and the sections are a list to jump to."""
    open_files(pg, "run_a.csv")
    pg.click(".topbar [aria-label='Settings']")
    pg.wait_for_selector(".dialog.settings .set-filter-q")
    assert pg.locator(".set-sections .set-section").count() >= 5
    pg.fill(".set-filter-q", "line width")
    pg.wait_for_function("(() => { const r = [...document.querySelectorAll('.settings-body .set-row')].filter((x) => !x.hidden && x.offsetParent); return r.length >= 1 && r.every((x) => /line/i.test(x.textContent)); })()")
    assert pg.locator(".set-line-width").is_visible()
    assert not pg.locator(".set-filter-none").is_visible()
    pg.fill(".set-filter-q", "zzqqxx")
    pg.wait_for_selector(".set-filter-none", state="visible")
    pg.keyboard.press("Escape")                                   # the first Escape clears the field, not the dialog
    pg.wait_for_function("document.querySelector('.set-filter-q').value === ''")
    assert pg.locator(".dialog.settings").count() == 1
    assert pg.locator(".set-line-width").is_visible()
    # as VS Code: a section at the side is the one shown, the limits in closed groups; the search opens the group it finds in
    pg.locator(".set-sections .set-section", has_text="Events found by themselves").click()
    assert not pg.locator(".set-line-width").is_visible() and pg.locator("details.set-sub").first.is_visible()
    assert pg.evaluate("[...document.querySelectorAll('details.set-sub')].every((d) => !d.open)")
    pg.fill(".set-filter-q", "6-dof: roll")
    pg.wait_for_function("document.querySelectorAll('details.set-sub[open]').length === 1")
    pg.fill(".set-filter-q", "")
    pg.wait_for_function("document.querySelectorAll('details.set-sub[open]').length === 0")
    # a file of them: saved, another choice made, taken back from it
    pg.locator(".set-sections .set-section").last.click()
    assert pg.locator(".set-file-save").is_visible()
    pg.locator(".set-file input[type=file]").set_input_files({"name": "mine.json", "mimeType": "application/json", "buffer": b'{"lineWidth": 4, "nothing": 1}'})
    toast = pg.locator(".toast", has_text="1 setting")
    toast.wait_for()
    assert "nothing" in toast.inner_text() and pg.evaluate("window.__sv.state().lineWidth") == 4
    toast.locator("button", has_text="Undo").click()
    pg.wait_for_function("window.__sv.state().lineWidth !== 4")
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".dialog.settings", state="detached")
